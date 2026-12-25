"""Hosts your own collection for your own devices, over SFTP: this computer is the server, nothing to install or set up on it.

  host password       set the home password: devices on your own network can log in with it (only a salted hash is kept);
                      with --remove, no password works any more, only the devices' keys
  host add-key NAME KEY   let a device in with its SSH key, from anywhere: KEY is its public key line, or its .pub file
  host pair           let a new device in without copying its key by hand, while hosting is on: shows a one-time code for ten
                      minutes; type it on the device (remote pair NAME). You then see its name, address and key fingerprint,
                      and approve it or not (elsewhere: host approve [NAME], host deny)
  host list           the devices with a key, and whether a home password is set
  host revoke NAME    take a device's key away; a running host closes its connections at once
  host delete-password   set the delete password: a device that gives it (push --mirror) can have this computer delete games;
                      with --remove, nobody can. This computer checks it and moves the games to a trash folder next to the
                      collection, where they stay until you empty it. Without one, deletes are off
  host start          start hosting, until you stop it (Ctrl+C). It is never started by itself

Devices see the collection read only. What they send waits in an arrivals folder, one per device, next to the collection:
nobody can change or overwrite a game on this computer, or delete one without the delete password. rclone does the serving (remote get-rclone).
For your own copies and your own devices only."""

import argparse
import base64
import getpass
import hashlib
import hmac
import json
import os
import platform
import re
import shutil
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
PAIRING = os.path.join(HOST_DIR, 'pairing.json')            # the one-time code (salted hash) and until when it works
PAIR_ASK = os.path.join(HOST_DIR, 'pairing-request.json')   # the device waiting for a yes or no
PAIR_BOX = os.path.join(HOST_DIR, 'pairing')                # what new devices leave, a folder per address
PAIR_MINUTES = 10
REQUESTS = os.path.join(HOST_DIR, 'requests')   # what devices ask to delete, a folder each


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
    return {'Port': int(s.get('Port') or PORT), 'HomePassword': s.get('HomePassword') or None, 'DeletePassword': s.get('DeletePassword') or None, 'Devices': s.get('Devices') or []}


# ------------------------------------------------------------------ who may log in
NAMES = {'HomePassword': 'home password', 'DeletePassword': 'delete password'}


def set_password(new, which='HomePassword'):
    """Sets the home password, or the delete password. They must differ: whoever can log in could delete otherwise."""
    if not new or len(new) < 8:
        raise SystemExit(f'The {NAMES[which]} needs at least 8 characters.')
    if L.check_password(read_settings()['DeletePassword' if which == 'HomePassword' else 'HomePassword'], new):
        raise SystemExit('The home password and the delete password must be different.')
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac('sha256', new.encode('utf-8'), salt, RM.PW_ITERATIONS)
    _write(SETTINGS, dict(read_settings(), **{which: {'Algorithm': 'PBKDF2-SHA256', 'Iterations': RM.PW_ITERATIONS,
                                                      'Salt': base64.b64encode(salt).decode(), 'Hash': base64.b64encode(h).decode()}}))


def remove_password(which='HomePassword'):
    _write(SETTINGS, dict(read_settings(), **{which: None}))
    say('Home password removed: only devices with a key can log in now.' if which == 'HomePassword' else
        'Delete password removed: no device can have games deleted here now.')
    return 0


def password_cmd(which='HomePassword'):
    var = 'ROM_HOST_PASSWORD_NEW' if which == 'HomePassword' else 'ROM_HOST_DELETE_PASSWORD_NEW'
    new = os.environ.get(var)
    if not new:
        if not RM.can_ask():
            raise SystemExit(f'Set the {NAMES[which]} at a terminal (or give {var}).')
        new = getpass.getpass(f'  New {NAMES[which]} (at least 8 characters): ')
        if getpass.getpass('  Again: ') != new:
            raise SystemExit('The two did not match; nothing was changed.')
    set_password(new, which)
    if which == 'HomePassword':
        say(f'Home password set (only a salted hash is kept, in {SETTINGS}). It works on your own network only.')
    else:
        say(f'Delete password set (only a salted hash is kept, in {SETTINGS}). A device that gives it can have games moved to the trash here.')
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


# ------------------------------------------------------------------ pairing: a one-time code, then your yes
def _read(path):
    try:
        with open(path, encoding='utf-8-sig') as f:
            x = json.load(f)
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        return {}


def is_running():
    try:
        return time.time() - os.path.getmtime(RUN_FILE) <= L.STALE
    except OSError:
        return False


def pair_open():
    """Starts pairing: returns the one-time code to type on the device. Only its salted hash is kept."""
    if not is_running():
        raise SystemExit('Start hosting first: the new device has to reach this computer.')
    pair_close()
    import secrets
    code = ''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(8))   # no 0/O or 1/I to mix up
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac('sha256', code.encode(), salt, RM.PW_ITERATIONS)
    _write(PAIRING, {'Until': int(time.time()) + PAIR_MINUTES * 60, 'Iterations': RM.PW_ITERATIONS, 'Salt': base64.b64encode(salt).decode(), 'Hash': base64.b64encode(h).decode()})
    return code[:4] + '-' + code[4:]


def pair_close():
    for f in (PAIRING, PAIR_ASK, L.tries_file(HOST_DIR, 'pair')):
        if os.path.exists(f):
            os.remove(f)
    shutil.rmtree(PAIR_BOX, ignore_errors=True)


def pair_left():
    """Seconds the code still works; 0 when nobody is pairing (or the device has its answer)."""
    p = _read(PAIRING)
    return 0 if p.get('Done') else max(0, int(p.get('Until') or 0) - int(time.time()))


def pair_waiting():
    """The device waiting for your yes: {Id, Box, Name, Computer, Key, Fingerprint, Ip, Where}, or None."""
    return (_read(PAIR_ASK) or None) if pair_left() else None


def device_name(text):
    """A device's own words made into a name that can be saved and shown."""
    n = re.sub(r'\s+', ' ', re.sub(r'[^\w .()-]', ' ', str(text or ''))).strip(' .()-')[:40].strip()
    return n if n and not n.lower().startswith('home ') else 'Device'


def pair_look(gateways_=()):
    """Run by the host: the first readable request becomes the one to answer. Returns a line to show, or None."""
    if not pair_left() or os.path.exists(PAIR_ASK) or not os.path.isdir(PAIR_BOX):
        return None
    found = []
    for box in os.listdir(PAIR_BOX):
        for name in os.listdir(os.path.join(PAIR_BOX, box))[:20]:
            path = os.path.join(PAIR_BOX, box, name)
            if re.fullmatch(r'[0-9a-f]{32}\.json', name) and os.path.getsize(path) <= 20000:
                found.append((os.path.getmtime(path), box, name[:32], path))
    for _, box, rid, path in sorted(found):
        q = _read(path)
        try:
            kind, blob = parse_key('' if q.get('Id') != rid else str(q.get('Key') or '').splitlines()[0])
        except (SystemExit, IndexError):
            continue
        ip = box.replace('_', ':')
        home = L.is_home(ip, gateways_)
        ask = {'Id': rid, 'Box': box, 'Name': device_name(q.get('Name')), 'Computer': device_name(q.get('Computer')), 'Key': f'{kind} {blob}',
               'Fingerprint': RM.fingerprint(blob), 'Ip': ip, 'Home': home, 'Where': 'your own network' if home else 'NOT your own network (the internet)'}
        _write(PAIR_ASK, ask)
        return (f"{ask['Name']} asks to be let in, from {ip} ({ask['Where']}).\n    Its key: {ask['Fingerprint']}\n"
                '    Let it in or not: Pair a device, or romtools host approve / host deny.')
    return None


def pair_answer(yes, name=None):
    """Your yes or no to the device that waits. Returns the name it was let in under (None for no)."""
    ask = pair_waiting()
    if not ask:
        raise SystemExit('No device is waiting to be let in.')
    known = next((d['Name'] for d in read_settings()['Devices'] if d['Key'] == ask['Key'].split()[1]), None)
    if yes and not known:
        add_device(name or ask['Name'], ask['Key'])
        known = next(d['Name'] for d in read_settings()['Devices'] if d['Key'] == ask['Key'].split()[1])
    _write(os.path.join(PAIR_BOX, ask['Box'], ask['Id'] + '.answer.json'), {'Id': ask['Id'], 'Ok': bool(yes), 'Name': known if yes else ''})
    # the code is used up: it only lets the device read its answer, for a minute
    _write(PAIRING, dict(_read(PAIRING), Done=True, Until=int(time.time()) + 60))
    os.remove(PAIR_ASK)
    if not yes:
        say(f"{ask['Name']} was not let in.")
    return known if yes else None


def pair_cmd():
    code = pair_open()
    say(f'Pairing code: {code}   (works once, for {PAIR_MINUTES} minutes)')
    say('On the new device: add this computer under Your servers (SFTP), press Pair... and type the code (or: romtools remote pair NAME).')
    if not RM.can_ask():
        say('When it asks: romtools host approve [NAME], or romtools host deny.')
        return 0
    say('Waiting for the device... (Ctrl+C stops pairing)')
    try:
        while pair_left():
            ask = pair_waiting()
            if not ask:
                time.sleep(0.5)
                continue
            say(f"\n{ask['Name']} (computer: {ask['Computer']}) asks to be let in.\n  From: {ask['Ip']}, {ask['Where']}\n  Its key: {ask['Fingerprint']}")
            say('  The device shows the same fingerprint; if they differ, it is not your device.')
            if input('  Let it in? [y/N] ').strip().lower() not in ('y', 'yes'):
                pair_answer(False)
                return 1
            pair_answer(True, input(f"  Name for it [{ask['Name']}]: ").strip() or None)
            return 0
    except (KeyboardInterrupt, EOFError):
        pair_close()
        say('Pairing stopped.')
        return 1
    say('No device asked in time. The code no longer works.')
    return 1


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
    say(f"Delete password: {'set (deleted games go to the trash folder)' if s['DeletePassword'] else 'not set: no device can delete (romtools host delete-password)'}")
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


def beside(root, what):
    """The arrivals or trash folder: next to the collection, on the same drive; inside it only when the collection is a whole drive."""
    root = os.path.abspath(root)
    parent = os.path.dirname(root.rstrip('\\/'))
    return os.path.join(root, '_' + what) if not os.path.basename(root) or parent == root else os.path.join(parent, os.path.basename(root) + ' ' + what)


# ------------------------------------------------------------------ deletes a device asks for
def write_about(s, nonce):
    """The note devices can read: this is a ROM tools host, and what a delete request must be signed with. The delete password
    itself is never sent: a request carries proof of it (an HMAC with its salted hash) over this start's nonce and the list."""
    p = s['DeletePassword']
    _write(os.path.join(HOST_DIR, 'about', ABOUT), {'Host': platform.node(), 'Version': __version__, 'Nonce': nonce,
                                                    'Delete': {'Salt': p['Salt'], 'Iterations': p['Iterations']} if p else None})


def to_trash(root, trash, rel):
    """Moves one game of the collection to the trash; returns why not, or None. Only a file in a system folder: never a list
    or report of these tools, and never anything outside the collection."""
    parts = rel.split('/') if isinstance(rel, str) else []
    if len(parts) < 2 or any(x in ('', '.', '..') or re.search(r'[\\:*?"<>|\x00-\x1f]', x) or x[-1] in ' .' for x in parts):
        return 'not a game in a system folder'
    if parts[0].startswith('_') or (len(parts) == 2 and parts[1].startswith('_')):
        return 'not a game in a system folder'
    src = os.path.join(root, *parts)
    if os.path.islink(src) or not os.path.isfile(src):
        return 'not there'
    real, top = os.path.normcase(os.path.realpath(src)), os.path.normcase(os.path.realpath(root))
    if not real.startswith(top.rstrip(os.sep) + os.sep):
        return 'outside the collection'
    dst = os.path.join(trash, *parts)
    try:
        C.mkdir(os.path.dirname(dst))
        os.rename(src, dst)
    except OSError as e:
        return e.strerror or str(e)
    return None


class Deletes:
    """Carries out the delete requests devices leave in their requests folder, once their proof of the delete password holds."""
    def __init__(self, root):
        self.root, self.trash, self.seen, self.nonce = root, beside(root, 'trash'), set(), ''
        shutil.rmtree(REQUESTS, ignore_errors=True)

    def renew(self, s):
        self.nonce = base64.b64encode(os.urandom(24)).decode()
        write_about(s, self.nonce)

    def check(self, who, q, s):
        """The files to delete, or raises ValueError with why not."""
        tries = L.tries_file(HOST_DIR, 'delete-' + who)
        if not s['DeletePassword']:
            raise ValueError('deletes are off here (no delete password is set)')
        if L.recent_tries(tries) >= L.MAX_TRIES:
            raise ValueError('too many wrong delete passwords; try again later')
        files = q.get('Files')
        if not isinstance(files, list) or not files or not all(isinstance(x, str) for x in files) or q['Id'] in self.seen:
            raise ValueError('the request could not be read')
        if q.get('Nonce') != self.nonce:   # not a wrong password: made for another start, or before a change of who may log in
            raise ValueError('the host has started again since; try again')
        want = RM.delete_proof(base64.b64decode(s['DeletePassword']['Hash']), self.nonce, q['Id'], files)
        if not hmac.compare_digest(want, str(q.get('Proof') or '')):
            C.mkdir(os.path.dirname(tries))
            with open(tries, 'a', encoding='ascii') as f:
                f.write(f'{time.time():.0f}\n')
            raise ValueError('the delete password is not right')
        self.seen.add(q['Id'])
        return files

    def work(self):
        for box in [os.path.join(REQUESTS, x) for x in (os.listdir(REQUESTS) if os.path.isdir(REQUESTS) else [])]:
            for name in sorted(os.listdir(box)) if os.path.isdir(box) else []:
                path = os.path.join(box, name)
                if name.endswith('.answer.json'):
                    if time.time() - os.path.getmtime(path) > 600:
                        os.remove(path)
                elif re.fullmatch(r'[0-9a-f]{32}\.json', name):
                    self.one(os.path.basename(box), path, name[:32])

    def one(self, who, path, rid):
        answer = {'Id': rid, 'Ok': False, 'Why': '', 'Deleted': 0, 'Failed': []}
        now = time.strftime('%H:%M:%S')
        try:
            if os.path.getsize(path) > 50_000_000:
                raise ValueError('the request is too long')
            with open(path, encoding='utf-8') as f:
                q = json.load(f)
            if not isinstance(q, dict) or q.get('Id') != rid:
                raise ValueError('the request could not be read')
            files = self.check(who, q, read_settings())
            trash = os.path.join(self.trash, time.strftime('%Y-%m-%d %H%M%S ') + who)
            say(f'  {now}  {who} asked to delete {len(files)} file(s), with the delete password:')
            for rel in files:
                why = to_trash(self.root, trash, rel)
                if why:
                    answer['Failed'].append({'File': rel, 'Why': why})
                    say(f'    Not deleted ({why}): {rel}')
                else:
                    answer['Deleted'] += 1
                    say(f'    To the trash: {rel}')
            answer['Ok'] = True
            if answer['Deleted']:
                say(f'    They stay in {trash} until you delete them there.')
        except (ValueError, OSError, KeyError) as e:
            answer['Why'] = str(e) if type(e) is ValueError else 'the request could not be read'
            say(f"  {now}  Refused {who}'s delete: {answer['Why']}")
        try:
            os.remove(path)
        except OSError:
            return   # still being written, or held: looked at again
        _write(path[:-5] + '.answer.json', answer)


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
            if x.get('User') == 'pair' and x.get('Ok'):   # the request itself is what gets shown
                continue
            what = (f"{x['Who']} connected ({'reading' if x['User'] == 'collection' else 'sending' if x['User'] == 'send' else 'asking to delete'})" + ('' if x['Who'].startswith('Home ') else f" from {x['Ip']}")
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
    p = subprocess.Popen([rclone, 'serve', 'sftp', '--addr', f"{os.environ.get('ROM_HOST_BIND', '')}:{port}", '--key', SERVER_KEY, '--auth-proxy', hook, '--dir-cache-time', '2s',
                          '--log-level', 'INFO'] + RM.NO_CONFIG, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding='utf-8', errors='replace', cwd=os.path.dirname(os.path.abspath(L.__file__)), **kw)
    if C.IS_WINDOWS and not _tie(p):
        p.kill()
        raise SystemExit('Windows would not tie the server program to this one, so it was not started.')
    p.errors = []

    def read():
        for line in p.stdout:
            m = re.search(r'INFO  : (.*)\.[0-9a-z]{8}\.partial: Moved \(server-side\) to: ', line)
            if m and not re.fullmatch(r'[0-9a-f]{32}\.json', m.group(1)):   # (a delete or pairing request is reported when it is dealt with)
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
    port = port or s['Port']
    if not 1 <= port <= 65535:
        raise SystemExit('The port is a number from 1 to 65535.')
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as t:
        if t.connect_ex(('127.0.0.1', port)) == 0:
            raise SystemExit(f'Port {port} is already in use: is a host running already? Otherwise pick another with --port.')
    if port != s['Port'] or not os.path.exists(SETTINGS):   # (the login check reads the settings, so they must be there)
        _write(SETTINGS, dict(s, Port=port))
    key = server_key()
    arrivals = beside(root, 'arrivals')
    C.mkdir(arrivals)
    deletes = Deletes(os.path.abspath(root))
    deletes.renew(s)
    pair_close()
    logins = Logins()
    home_gateways = gateways()
    _write(RUN_FILE, {'Collection': os.path.abspath(root), 'Arrivals': arrivals, 'Gateways': home_gateways, 'Port': port})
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
        if not s['HomePassword'] and not s['Devices']:
            say('  Nobody can log in yet: pair a device, set a home password, or add a device with its key.')
        say(f'  What devices send waits in {arrivals}')
        say('  Nobody can change your games. ' + (f'Deletes need the delete password, and go to {deletes.trash}' if s['DeletePassword'] else 'Nobody can delete them (no delete password is set).') + ('' if stdin_guard else '\n  Stop: Ctrl+C.'))
        beat = time.time()
        while p.poll() is None and not ended.wait(0.5):
            for line in logins.new():
                say(line)
            deletes.work()
            asks = pair_look(home_gateways)
            if asks:
                say(f"  {time.strftime('%H:%M:%S')}  {asks}")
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
                deletes.renew(read_settings())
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
        pair_close()
        if p:
            say('Hosting stopped.')
    return code


# ------------------------------------------------------------------ command line
def add_parser(sub):
    p = sub.add_parser('host', help='Host your own collection for your own devices, over SFTP: read only, with an arrivals folder.',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['start', 'password', 'delete-password', 'add-key', 'pair', 'approve', 'deny', 'list', 'revoke'])
    p.add_argument('name', nargs='?', help='The device (for add-key and revoke; approve: another name than its own).')
    p.add_argument('key', nargs='?', help='add-key: its public key line in quotes, or its .pub file.')
    p.add_argument('--remove', action='store_true', help='password, delete-password: turn it off.')
    p.add_argument('--port', type=int, help=f'start: the port to listen on (default {PORT}; remembered).')
    p.add_argument('--target', help='start: where the collection is (default: your chosen target).')
    p.add_argument('--stdin-guard', action='store_true', help=argparse.SUPPRESS)
    p.set_defaults(func=run)
    return p


def run(a):
    if a.action == 'password':
        return remove_password() if a.remove else password_cmd()
    if a.action == 'delete-password':
        return remove_password('DeletePassword') if a.remove else password_cmd('DeletePassword')
    if a.action == 'list':
        return show()
    if a.action == 'pair':
        return pair_cmd()
    if a.action in ('approve', 'deny'):
        pair_answer(a.action == 'approve', a.name)
        return 0
    if a.action in ('add-key', 'revoke') and not a.name:
        raise SystemExit(f"host {a.action} needs the device's name.")
    if a.action == 'add-key':
        return add_device(a.name, a.key)
    if a.action == 'revoke':
        return revoke(a.name)
    if a.target:
        C.require_target(a.target)
    return start(a.port, a.stdin_guard)
