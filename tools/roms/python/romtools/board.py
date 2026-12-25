"""Being connected to one of your own servers, and the message board your devices share there.

  remote connect NAME       stays connected until you stop it: shows which of your devices are connected and the messages they
                            leave; a line you type is left as a message
  remote message NAME --text "..."   leaves one message
  host message --text "..."          the same, on the computer that hosts

The host keeps the board: it shows it to every device that logs in as 'board', in a folder of that device's own, and picks
up what the device leaves there. Messages are plain text between your own devices; nothing else travels this way.
The window (boardwin.py) reads and writes the same small files, on the host and on a device alike:
  board.json   {Host, Devices: [{Name, Now, Seen}], Messages: [{Id, Time, From, Text}]}
  <id>.json    a message to leave: {Id, Text}
  me.json      a connected device is still here, every few seconds: {Computer} (with Once: only for the name)"""

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time

from . import common as C
from .common import say, warn

HOST_DIR = os.path.join(C.USER_DIR, 'host')
BOXES = os.path.join(HOST_DIR, 'board')     # a folder per device, and HERE for this computer's own window
HERE = '.host'                              # (no device's folder can start with a dot)
SEEN = os.path.join(HOST_DIR, 'seen')       # written by the login check: which device each folder belongs to
MESSAGES = os.path.join(HOST_DIR, 'messages.json')
BOARD, ME, BYE = 'board.json', 'me.json', 'bye.json'
KEEP, MAX_TEXT = 500, 1000                  # messages kept; letters in one
AWAY = 25                                   # seconds without a look before a device counts as gone
LOOK = 4                                    # seconds between a device's looks
# the host has yet to make the board, or is just writing it
NOT_YET = r"not found|doesn't exist|does not exist|no such file|unexpected eof"
HERE_EVERY = 8                              # seconds between a device's notes that it is still here
CONNECT_DIR = os.path.join(C.USER_DIR, 'connect')


def write(path, data):
    C.mkdir(os.path.dirname(path))
    with open(path + '.part', 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    for i in range(20):   # (Windows: someone may be reading it just now)
        try:
            return os.replace(path + '.part', path)
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.05)


def read(path):
    try:
        with open(path, encoding='utf-8-sig') as f:
            x = json.load(f)
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        return {}


def clean(text):
    """A message as plain text: no control characters, not too long."""
    t = re.sub(r'[\x00-\x09\x0b-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]', ' ', str(text or '').replace('\r\n', '\n'))
    return re.sub(r'\n{3,}', '\n\n', t).strip()[:MAX_TEXT]


def leave(folder, text):
    """Puts a message in the folder it is picked up from; returns its id."""
    text = clean(text)
    if not text:
        raise SystemExit('There is no message to leave.')
    rid = os.urandom(16).hex()
    write(os.path.join(folder, rid + '.json'), {'Id': rid, 'Text': text})
    return rid


# ------------------------------------------------------------------ on the host
class Board:
    def __init__(self):
        shutil.rmtree(BOXES, ignore_errors=True)
        shutil.rmtree(SEEN, ignore_errors=True)
        C.mkdir(os.path.join(BOXES, HERE))
        C.mkdir(SEEN)
        self.messages = [m for m in read(MESSAGES).get('Messages') or [] if isinstance(m, dict)]
        self.devices, self.shown, self.looked = {}, {}, 0   # {folder: {Name, Computer, Seen, Now}}

    def name(self, box):
        """How a device is shown: its own name; one that used the home password by its computer's name and address."""
        d = self.devices.get(box) or {}
        who = d.get('Who') or box
        return f"{d['Computer']} ({who[5:]})" if who.startswith('Home ') and d.get('Computer') else who

    def work(self):
        if time.time() - self.looked < 1:
            return
        self.looked = now = time.time()
        for f in os.listdir(SEEN):   # who looked, and when
            path = os.path.join(SEEN, f)
            try:
                at = os.path.getmtime(path)
            except OSError:
                continue
            box = os.path.splitext(f)[0]
            d = self.devices.setdefault(box, {'Who': read(path).get('Who') or box, 'Computer': '', 'Seen': 0, 'Here': 0, 'Now': False, 'Left': 0})
            d['Seen'] = max(at, d['Seen'])   # (rclone remembers a login for minutes, so this doesn't tell who is still here)
        for box in sorted(os.listdir(BOXES)):
            d = os.path.join(BOXES, box)
            for f in sorted(os.listdir(d), key=lambda f: (f != ME, os.path.getmtime(os.path.join(d, f)) if os.path.exists(os.path.join(d, f)) else 0))[:50] if os.path.isdir(d) else []:
                self.one(box, os.path.join(d, f), f)
        for box, d in self.devices.items():
            on = now - d['Here'] < AWAY and d['Here'] > d['Left']
            if on != d['Now']:
                d['Now'] = on
                say(f"  {time.strftime('%H:%M:%S')}  {self.name(box)} {'is connected' if on else 'has left'}")
        view = {'Host': platform.node() or 'The server', 'Messages': self.messages,
                'Devices': [{'Name': self.name(b), 'Now': d['Now'], 'Seen': 0 if d['Now'] else int(d['Seen'])}
                            for b, d in sorted(self.devices.items(), key=lambda x: (not x[1]['Now'], self.name(x[0]).upper()))]}
        names = {d['Name'].upper() for d in view['Devices']}   # and your devices that were not here since hosting started
        view['Devices'] += [{'Name': n, 'Now': False, 'Seen': 0} for n in sorted(self.keyed(), key=str.upper) if n.upper() not in names]
        for box in os.listdir(BOXES):
            mine = dict(view, You='' if box == HERE else self.name(box))
            path = os.path.join(BOXES, box, BOARD)
            if self.shown.get(box) != mine or not os.path.exists(path):
                try:
                    write(path, mine)
                    self.shown[box] = json.loads(json.dumps(mine))
                except OSError:
                    pass   # (being read: next time)

    @staticmethod
    def keyed():
        """The names of the devices with a key."""
        from .host import read_settings
        try:
            return [d['Name'] for d in read_settings()['Devices'] if d.get('Name')]
        except (SystemExit, OSError, TypeError):
            return []

    def one(self, box, path, f):
        """One file a device left: a message, its computer's name, or a goodbye."""
        if f == ME or f == BYE or re.fullmatch(r'[0-9a-f]{32}\.json', f):
            try:
                q = read(path) if os.path.getsize(path) <= 20000 else {}
                at = os.path.getmtime(path)
                os.remove(path)
            except OSError:
                return   # (still being written)
            if f == ME:
                from .host import device_name
                if box in self.devices:
                    x = self.devices[box]
                    x['Computer'] = device_name(q.get('Computer'))
                    if not q.get('Once'):
                        x['Here'] = x['Seen'] = time.time()
            elif f == BYE:
                if box in self.devices:
                    self.devices[box]['Left'] = max(time.time(), at)
            elif q.get('Id') == f[:32] and clean(q.get('Text')) and not any(m.get('Id') == f[:32] for m in self.messages):
                m = {'Id': f[:32], 'Time': int(time.time()), 'From': (platform.node() or 'The server') + ' (server)' if box == HERE else self.name(box), 'Text': clean(q['Text'])}
                self.messages = (self.messages + [m])[-KEEP:]
                write(MESSAGES, {'Messages': self.messages})
                say(f"  {time.strftime('%H:%M:%S')}  Message from {m['From']}: {m['Text']}")


def host_message(text):
    from .host import is_running
    if not is_running():
        raise SystemExit('Hosting is off: start it first (romtools host start).')
    leave(os.path.join(BOXES, HERE), text)
    say('Message left on the board.')
    return 0


# ------------------------------------------------------------------ on a device
QUICK = ['--retries', '1', '--low-level-retries', '1', '--contimeout', '8s', '--timeout', '20s', '--config', '']


def folder(r):
    """Where the window finds the board of this server, and leaves messages (in out)."""
    return os.path.join(CONNECT_DIR, re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', r['Name']).strip(' .'))


def _rclone(rclone, args, env, timeout=60):
    try:
        res = subprocess.run([rclone] + args + QUICK, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, stdin=subprocess.DEVNULL,
                             **({'creationflags': 0x08000000} if C.IS_WINDOWS else {}))
        return res.returncode, res.stdout, res.stderr
    except subprocess.TimeoutExpired:
        return 1, '', 'i/o timeout'


def _login(r):
    """(rclone, its settings) for the board, once the server's key is trusted; for a plain server, for its folder."""
    from . import remote as RM
    rclone = RM.need_rclone()
    if not RM.known_keys(r):
        raise SystemExit(f"The server's key is not trusted yet: run romtools remote test {r['Name']} first (or the window's Test button).")
    return rclone, RM.rclone_env(dict(r, User='board') if r.get('ToolsHost') else r, rclone)


def _when(t):
    return time.strftime('%d %b %H:%M', time.localtime(t))


def connect(r, guard=False):
    """Stays connected until stopped. With guard (the window), everything goes through the files; else through the terminal."""
    from . import remote as RM
    d, out = folder(r), os.path.join(folder(r), 'out')
    shutil.rmtree(d, ignore_errors=True)
    C.mkdir(out)
    ended = threading.Event()
    state = {}

    def tell(what, why=''):
        if state.get('State') == what and state.get('Why') == why:
            return
        state.update(State=what, Why=why)
        write(os.path.join(d, 'state.json'), state)
        if what == 'on':
            say(f'Connected to {RM.title(r)}.')
        elif why:
            say(why)
    tell('connecting')
    try:
        rclone, env = _login(r)
    except SystemExit as e:
        tell('refused', str(e))
        return 1
    if guard:
        threading.Thread(target=lambda: (C.wait_for_end(), ended.set()), daemon=True).start()
    elif RM.can_ask() and r.get('ToolsHost'):
        def typed():
            for line in sys.stdin:
                if line.strip():
                    leave(out, line)
        threading.Thread(target=typed, daemon=True).start()
    say(f'Connecting to {RM.describe(r)}' + ('' if guard else '\nType a message and press Enter to leave it on the board. Stop: Ctrl+C.' if r.get('ToolsHost') and RM.can_ask() else ''))
    old, devices, seen, code, missed = None, None, set(), 0, 0
    here = 0
    try:
        while not ended.is_set():
            wait = LOOK
            if r.get('ToolsHost'):
                err = ''
                if time.time() - here > HERE_EVERY:
                    write(os.path.join(out, ME), {'Computer': platform.node() or 'Device'})
                    here = time.time()
                if [f for f in os.listdir(out) if f.endswith('.json')]:
                    res, _, err = _rclone(rclone, ['move', out, ':sftp:', '--include', '*.json', '--no-traverse'], env)
                    if res:
                        here = 0
                    else:
                        time.sleep(1)   # the host looks every second: what was sent is on the board then
                res, text, err = _rclone(rclone, ['cat', ':sftp:' + BOARD], env)
                try:
                    board = json.loads(text) if not res and text.strip() else None
                except ValueError:
                    board = None
                if board:
                    tell('on')
                    missed = 0
                    if text != old:
                        old = text
                        write(os.path.join(d, BOARD), board)
                        if not guard:
                            now = [x['Name'] for x in board['Devices'] if x['Now']]
                            if now != devices:
                                devices = now
                                say(f"  Connected now: {', '.join(now)}")
                            for m in board['Messages']:
                                if m['Id'] not in seen:
                                    seen.add(m['Id'])
                                    say(f"  {_when(m['Time'])}  {m['From']}: {m['Text']}")
                elif not res or re.search(NOT_YET, err or '', re.I):
                    wait, missed = 1, missed + 1   # the host makes the board as soon as it sees the login
                    if missed == 15:
                        tell('lost', f'{RM.title(r)} has no message board: are its ROM tools up to date?')
            else:   # another server: it can only be seen to be there
                res, _, err = _rclone(rclone, ['lsf', RM.remote_path(r), '--max-depth', '1', '--dirs-only'], env)
                wait = 20
                if not res or 'directory not found' in err:
                    res = 0
                    tell('on')
            if res and not re.search(NOT_YET, err or '', re.I):
                hint = next((h for pat, h in RM.HINTS if re.search(pat, err.lower())), None) or RM._last_error(err)
                if re.search(RM.HINTS[0][0] + '|' + RM.HINTS[1][0], err.lower()):   # (not again and again: the server counts wrong logins)
                    tell('refused', hint)
                    code = 1
                    break
                tell('lost', f'{hint} Trying again...')
                wait = 8
            end = time.time() + wait
            while time.time() < end and not ended.wait(0.2):
                if state.get('State') == 'on' and any(f.endswith('.json') for f in os.listdir(out)):
                    break
    except KeyboardInterrupt:
        pass
    if r.get('ToolsHost') and state.get('State') == 'on':
        write(os.path.join(d, BYE), {'Bye': 1})
        _rclone(rclone, ['copyto', os.path.join(d, BYE), ':sftp:' + BYE], env, 6)
    if state.get('State') != 'refused':
        tell('off')
        say(f'Disconnected from {RM.title(r)}.')
    return code


def message(r, text):
    """remote message NAME --text: one message, without staying connected."""
    from . import remote as RM
    if not r.get('ToolsHost'):
        raise SystemExit(f'{RM.title(r)} is not a ROM tools host, so it has no message board.')
    rclone, env = _login(r)
    d = folder(r) + ' message'
    shutil.rmtree(d, ignore_errors=True)
    leave(d, text)
    write(os.path.join(d, ME), {'Computer': platform.node() or 'Device', 'Once': 1})
    res, _, err = _rclone(rclone, ['move', d, ':sftp:', '--include', '*.json', '--no-traverse'], env)
    shutil.rmtree(d, ignore_errors=True)
    if res:
        warn('The message was not left: ' + (next((h for pat, h in RM.HINTS if re.search(pat, err.lower())), None) or RM._last_error(err)))
        return 1
    say(f'Message left on the board of {RM.title(r)}.')
    return 0
