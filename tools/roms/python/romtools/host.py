"""Hosts your own collection for your own devices, over SFTP: this computer is the server, nothing to install or set up on it.

  host password       set the home password: devices on your own network can log in with it (only a salted hash is kept);
                      with --remove, no password works any more, only the devices' keys
  host add-key NAME KEY   let a device in with its SSH key, from anywhere: KEY is its public key line, or its .pub file
  host list           the devices with a key, and whether a home password is set
  host revoke NAME    take a device's key away; a running host closes its connections at once
  host start          start hosting, until you stop it (Ctrl+C). It is never started by itself

Devices see the collection read only. What they send waits in an arrivals folder, one per device, next to the collection:
nobody can change, overwrite or delete a game on this computer. rclone does the serving (remote get-rclone).
For your own copies and your own devices only."""

import argparse
import base64
import getpass
import hashlib
import json
import os
import platform
import re
import socket
import subprocess
import sys
import threading
import time

from . import common as C
from . import host_login as L
from . import remote as RM
from . import __version__
from .common import say, warn

HOST_DIR = os.path.join(C.USER_DIR, 'host')
SETTINGS = os.path.join(HOST_DIR, 'settings.json')
RUN_FILE = os.path.join(HOST_DIR, 'run.json')
SERVER_KEY = os.path.join(HOST_DIR, 'server_ed25519')
ABOUT = '_romtools-host.json'   # in the read-only view: tells a client this is a ROM tools host
PORT = 2022


def _write(path, data):
    C.mkdir(os.path.dirname(path))
    with open(path + '.part', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    os.replace(path + '.part', path)


def read_settings():
    try:
        with open(SETTINGS, encoding='utf-8-sig') as f:
            s = json.load(f)
    except FileNotFoundError:
        s = {}
    except ValueError:
        raise SystemExit(f'{SETTINGS} could not be read; move it away to start over.')
    return {'Port': int(s.get('Port') or PORT), 'HomePassword': s.get('HomePassword') or None, 'Devices': s.get('Devices') or []}


# ------------------------------------------------------------------ who may log in
def set_password(new):
    if not new or len(new) < 8:
        raise SystemExit('The home password needs at least 8 characters.')
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac('sha256', new.encode('utf-8'), salt, RM.PW_ITERATIONS)
    _write(SETTINGS, dict(read_settings(), HomePassword={'Algorithm': 'PBKDF2-SHA256', 'Iterations': RM.PW_ITERATIONS,
                                                         'Salt': base64.b64encode(salt).decode(), 'Hash': base64.b64encode(h).decode()}))


def remove_password():
    _write(SETTINGS, dict(read_settings(), HomePassword=None))
    say('Home password removed: only devices with a key can log in now.')
    return 0


def password_cmd():
    new = os.environ.get('ROM_HOST_PASSWORD_NEW')
    if not new:
        if not RM.can_ask():
            raise SystemExit('Set the home password at a terminal (or give ROM_HOST_PASSWORD_NEW).')
        new = getpass.getpass('  New home password (at least 8 characters): ')
        if getpass.getpass('  Again: ') != new:
            raise SystemExit('The two did not match; nothing was changed.')
    set_password(new)
    say(f'Home password set (only a salted hash is kept, in {SETTINGS}). It works on your own network only.')
    return 0


def parse_key(text):
    """(type, key) from a public key line or a .pub file."""
    text = (text or '').strip()
    p = os.path.expanduser(text)
    if len(text) < 1000 and os.path.isfile(p):
        with open(p, encoding='utf-8', errors='replace') as f:
            text = f.read(20000)
    if 'PRIVATE KEY' in text:
        raise SystemExit('That is a private key: it stays on the device. Give its .pub file.')
    m = re.search(r'\b(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(?:256|384|521))\s+([A-Za-z0-9+/]+={0,2})', text)
    try:
        blob = base64.b64decode(m.group(2), validate=True)
        if not blob[4:].startswith(m.group(1).encode()):
            raise ValueError
    except (AttributeError, ValueError):
        raise SystemExit('That is not an SSH public key (a line that starts with ssh-ed25519, or a .pub file).')
    return m.group(1), m.group(2)


def add_device(name, key):
    name = re.sub(r'\s+', ' ', name or '').strip()
    if not re.fullmatch(r'[\w][\w .()-]{0,39}', name) or name.lower().startswith('home '):
        raise SystemExit('A device name has up to 40 letters, digits, spaces, dots, dashes or brackets (and does not start with "Home").')
    kind, blob = parse_key(key)
    s = read_settings()
    for d in s['Devices']:
        if d['Name'].lower() == name.lower():
            raise SystemExit(f"There is a device named {d['Name']} already; revoke it first, or pick another name.")
        if d['Key'] == blob:
            raise SystemExit(f"That key is already let in, as {d['Name']}.")
    s['Devices'].append({'Name': name, 'Type': kind, 'Key': blob, 'Added': time.strftime('%Y-%m-%d')})
    _write(SETTINGS, s)
    say(f'{name} can now log in with its key ({RM.fingerprint(blob)}).')
    return 0


def revoke(name):
    s = read_settings()
    rest = [d for d in s['Devices'] if d['Name'].lower() != (name or '').lower()]
    if len(rest) == len(s['Devices']):
        raise SystemExit(f"No device named '{name}'. Devices: {', '.join(d['Name'] for d in s['Devices']) or 'none yet'}")
    _write(SETTINGS, dict(s, Devices=rest))
    say(f'{name} can no longer log in.')
    return 0


def show():
    s = read_settings()
    say(f"Home password: {'set (your own network only)' if s['HomePassword'] else 'not set (romtools host password)'}")
    say('Devices with a key:' if s['Devices'] else 'Devices with a key: none yet (romtools host add-key NAME KEY)')
    for d in s['Devices']:
        say(f"  {d['Name']}  {RM.fingerprint(d['Key'])}  added {d.get('Added', '')}")
    return 0


# ------------------------------------------------------------------ this computer
def server_key():
    """The host's own key, made once: devices remember it, so it must stay the same."""
    if not os.path.isfile(SERVER_KEY) or not os.path.isfile(SERVER_KEY + '.pub'):
        exe = RM._ssh_tool('ssh-keygen')
        if not exe:
            raise SystemExit("ssh-keygen (part of OpenSSH) is needed once, to make this host's key. Windows: Settings > System > "
                             "Optional features > OpenSSH Client; Linux: install openssh-client.")
        if os.path.exists(SERVER_KEY):
            raise SystemExit(f'{SERVER_KEY} is there without its .pub file; move it away to make a new one.')
        C.mkdir(HOST_DIR)
        res = subprocess.run([exe, '-q', '-t', 'ed25519', '-N', '', '-C', 'romtools host', '-f', SERVER_KEY], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if res.returncode:
            raise SystemExit(f'ssh-keygen could not make the key: {(res.stderr or res.stdout).strip()}')
    with open(SERVER_KEY + '.pub', encoding='utf-8') as f:
        return f.read().split()[1]


def addresses():
    """This computer's addresses on your own network."""
    out = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1', 9))   # nothing is sent: it only picks the address in use
            out.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        out += [i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    return [a for a in dict.fromkeys(out) if L.is_home(a) and not a.startswith(('127.', '169.254.'))]


def gateways():
    """The router's addresses: a password from there is refused, as it can stand for anyone on the internet."""
    try:
        if C.IS_WINDOWS:
            text = subprocess.run(['route', 'print', '-4', '0.0.0.0'], capture_output=True, text=True, errors='replace', timeout=20).stdout
            return sorted(set(re.findall(r'^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)', text, re.M)))
        if os.path.exists('/proc/net/route'):
            with open('/proc/net/route', encoding='ascii') as f:
                rows = [x.split() for x in f.read().splitlines()[1:]]
            return sorted({'.'.join(str(b) for b in reversed(bytes.fromhex(r[2]))) for r in rows if r[1] == '00000000' and r[2] != '00000000'})
        text = subprocess.run(['netstat', '-rn', '-f', 'inet'], capture_output=True, text=True, errors='replace', timeout=20).stdout
        return sorted(set(re.findall(r'^default\s+(\d+\.\d+\.\d+\.\d+)', text, re.M)))
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return []


def arrivals_folder(root):
    """Next to the collection, on the same drive; inside it only when the collection is a whole drive."""
    root = os.path.abspath(root)
    parent = os.path.dirname(root.rstrip('\\/'))
    return os.path.join(root, '_arrivals') if not os.path.basename(root) or parent == root else os.path.join(parent, os.path.basename(root) + ' arrivals')


# ------------------------------------------------------------------ hosting
class Logins:
    """What the login check wrote since the last look, as lines to show (the same login again within a minute is not repeated)."""
    def __init__(self):
        self.path = os.path.join(HOST_DIR, 'logins.txt')
        self.pos = os.path.getsize(self.path) if os.path.exists(self.path) else 0
        self.seen = {}

    def new(self):
        try:
            with open(self.path, 'rb') as f:
                f.seek(self.pos)
                data = f.read()
        except OSError:
            return []
        data = data[:data.rfind(b'\n') + 1]
        self.pos += len(data)
        out = []
        for line in data.decode('utf-8', 'replace').splitlines():
            try:
                x = json.loads(line)
            except ValueError:
                continue
            what = (f"{x['Who']} connected ({'reading' if x['User'] == 'collection' else 'sending'})" + ('' if x['Who'].startswith('Home ') else f" from {x['Ip']}")
                    if x['Ok'] else f"Refused {x['Ip']}: {x['Why']}")
            if x['Time'] - self.seen.get(what, 0) >= 60:
                self.seen[what] = x['Time']
                out.append(f"  {time.strftime('%H:%M:%S', time.localtime(x['Time']))}  {what}")
        return out


def _tie(p):
    """Windows: ties the server program to this one, so it ends too however this one ends (a job object that is never
    closed by hand). Linux does it in _die_with_parent; elsewhere the login check refuses everyone once the host is gone."""
    import ctypes
    from ctypes import wintypes as W

    class Basic(ctypes.Structure):
        _fields_ = [('a', ctypes.c_int64), ('b', ctypes.c_int64), ('LimitFlags', W.DWORD), ('c', ctypes.c_size_t), ('d', ctypes.c_size_t),
                    ('e', W.DWORD), ('f', ctypes.c_size_t), ('g', W.DWORD), ('h', W.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [('Basic', Basic), ('Io', ctypes.c_uint64 * 6), ('Memory', ctypes.c_size_t * 4)]
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.restype = W.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, W.LPCWSTR]
    k.SetInformationJobObject.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]
    k.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
    if not hasattr(_tie, 'job'):
        job = k.CreateJobObjectW(None, None)
        x = Extended()
        x.Basic.LimitFlags = 0x2000   # KILL_ON_JOB_CLOSE
        if not job or not k.SetInformationJobObject(job, 9, ctypes.byref(x), ctypes.sizeof(x)):
            return False
        _tie.job = job
    return bool(k.AssignProcessToJobObject(_tie.job, int(p._handle)))


def _die_with_parent():
    import ctypes
    import signal
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)   # PR_SET_PDEATHSIG


def _serve(rclone, port):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('RCLONE_', 'ROM_SFTP_', 'ROM_HOST_'))}
    # rclone splits --auth-proxy at every space, quotes or not, and folder names have spaces: so Python is found on the
    # PATH, the login check in the current folder, and the host's folder is in the environment
    env['PATH'] = os.path.dirname(sys.executable) + os.pathsep + env.get('PATH', '')
    env['ROM_HOST_STATE'] = HOST_DIR
    hook = os.path.basename(sys.executable) + ' -I ' + os.path.basename(L.__file__)
    kw = {'creationflags': 0x08000000} if C.IS_WINDOWS else {'preexec_fn': _die_with_parent} if sys.platform.startswith('linux') else {}
    p = subprocess.Popen([rclone, 'serve', 'sftp', '--addr', f"{os.environ.get('ROM_HOST_BIND', '')}:{port}", '--key', SERVER_KEY, '--auth-proxy', hook, '--dir-cache-time', '15s',
                          '--log-level', 'INFO'] + RM.NO_CONFIG, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding='utf-8', errors='replace', cwd=os.path.dirname(os.path.abspath(L.__file__)), **kw)
    if C.IS_WINDOWS and not _tie(p):
        p.kill()
        raise SystemExit('Windows would not tie the server program to this one, so it was not started.')
    p.errors = []

    def read():
        for line in p.stdout:
            m = re.search(r'INFO  : (.*)\.[0-9a-z]{8}\.partial: Moved \(server-side\) to: ', line)
            if m:
                say(f"  {time.strftime('%H:%M:%S')}  Received {m.group(1)}")
            elif re.search(r'CRITICAL|Fatal|failed to listen|bind:', line, re.I):
                p.errors.append(re.sub(r'^\S+ \S+ ', '', line.strip()))
    threading.Thread(target=read, daemon=True).start()
    return p


def _stop(p):
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


def start(port=None, stdin_guard=False):
    rclone = os.path.abspath(RM.need_rclone())
    root = C.CURATED_ROOT
    if not root or not os.path.isdir(root):
        raise SystemExit('No collection to host: choose your target first (the window, --target or ROM_TARGET).')
    s = read_settings()
    if not s['HomePassword'] and not s['Devices']:
        raise SystemExit('Nobody could log in yet: set a home password (romtools host password) or let a device in (romtools host add-key).')
    port = port or s['Port']
    if not 1 <= port <= 65535:
        raise SystemExit('The port is a number from 1 to 65535.')
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as t:
        if t.connect_ex(('127.0.0.1', port)) == 0:
            raise SystemExit(f'Port {port} is already in use: is a host running already? Otherwise pick another with --port.')
    if port != s['Port']:
        _write(SETTINGS, dict(s, Port=port))
    key = server_key()
    arrivals = arrivals_folder(root)
    C.mkdir(arrivals)
    C.mkdir(os.path.join(HOST_DIR, 'about'))
    _write(os.path.join(HOST_DIR, 'about', ABOUT), {'Host': platform.node(), 'Version': __version__})
    logins = Logins()
    _write(RUN_FILE, {'Collection': os.path.abspath(root), 'Arrivals': arrivals, 'Gateways': gateways(), 'Port': port})
    ended = threading.Event()
    if stdin_guard:   # started by the window: stops when the window goes away, however it goes
        threading.Thread(target=lambda: (sys.stdin.buffer.read(), ended.set()), daemon=True).start()
    p, code, stamp = None, 0, os.path.getmtime(SETTINGS)
    try:
        p = _serve(rclone, port)
        for _ in range(100):
            if p.poll() is not None:
                break
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as t:
                if t.connect_ex(('127.0.0.1', port)) == 0:
                    break
            time.sleep(0.1)
        if p.poll() is not None:
            raise SystemExit(f"The host could not start: {(p.errors or ['rclone stopped'])[-1]}")
        say(f'Hosting {root}')
        say(f"  Address: {' or '.join(addresses()) or socket.gethostname()}, port {port}")
        say(f'  Fingerprint: {RM.fingerprint(key)}')
        say(f"  Home password: {'on, for your own network only' if s['HomePassword'] else 'not set'}. Devices with a key: {len(s['Devices'])}.")
        say(f'  What devices send waits in {arrivals}')
        say('  Nobody can change or delete your games.' + ('' if stdin_guard else ' Stop: Ctrl+C.'))
        beat = time.time()
        while p.poll() is None and not ended.wait(0.5):
            for line in logins.new():
                say(line)
            if time.time() - beat >= 10:
                beat = time.time()
                os.utime(RUN_FILE)
            try:
                now = os.path.getmtime(SETTINGS)
            except OSError:
                now = stamp
            if now != stamp:
                stamp = now
                say('  Who may log in has changed: closing the open connections.')
                _stop(p)
                p = _serve(rclone, port)
        if p.poll() is not None and not ended.is_set():
            warn(f"The host stopped by itself: {(p.errors or ['no reason given'])[-1]}")
            code = 1
    except KeyboardInterrupt:
        pass
    finally:
        try:
            os.remove(RUN_FILE)
        except OSError:
            pass
        _stop(p)
        if p:
            say('Hosting stopped.')
    return code


# ------------------------------------------------------------------ command line
def add_parser(sub):
    p = sub.add_parser('host', help='Host your own collection for your own devices, over SFTP: read only, with an arrivals folder.',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['start', 'password', 'add-key', 'list', 'revoke'])
    p.add_argument('name', nargs='?', help='The device (for add-key and revoke).')
    p.add_argument('key', nargs='?', help='add-key: its public key line in quotes, or its .pub file.')
    p.add_argument('--remove', action='store_true', help='password: turn the home password off.')
    p.add_argument('--port', type=int, help=f'start: the port to listen on (default {PORT}; remembered).')
    p.add_argument('--target', help='start: where the collection is (default: your chosen target).')
    p.add_argument('--stdin-guard', action='store_true', help=argparse.SUPPRESS)
    p.set_defaults(func=run)
    return p


def run(a):
    if a.action == 'password':
        return remove_password() if a.remove else password_cmd()
    if a.action == 'list':
        return show()
    if a.action in ('add-key', 'revoke') and not a.name:
        raise SystemExit(f"host {a.action} needs the device's name.")
    if a.action == 'add-key':
        return add_device(a.name, a.key)
    if a.action == 'revoke':
        return revoke(a.name)
    if a.target:
        C.require_target(a.target)
    return start(a.port, a.stdin_guard)
