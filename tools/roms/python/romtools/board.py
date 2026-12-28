"""Being connected to one of your own servers, and the message board your devices share there.

  remote connect NAME       stays connected until you stop it: shows which of your devices are connected and the messages they
                            leave; a line you type is left as a message
  remote message NAME --text "..."   leaves one message
  host message --text "..."          the same, on the computer that hosts
  --log last (or a .log file)        with either: sends the log of a run with it (logshare.py)
  --to DEVICE                        with either: a direct message, shown only to that device and the one that wrote it
                                     (in remote connect: @DEVICE: text)

The host keeps the board: it shows it to every device that logs in as 'board', in a folder of that device's own, and picks
up what the device leaves there. A direct message is put only in the folders of the two devices it is between; the host's files
hold it, as they hold all messages. Messages are plain text between your own devices; nothing else travels this way.
The window (boardwin.py) reads and writes the same small files, on the host and on a device alike:
  board.json   {Host, Version, Boffo, You, Direct, Devices: [{Name, Now, Seen, Version, Boffo}], Messages: [{Id, Time, At, From, Text}]}
               Direct: this host knows direct messages (an older one would show them to everybody). Those have To as well, and
               Failed when there is no such device
  <id>.json    a message to leave: {Id, Text}, a direct one with To: a name of the board, or its server's
               Max: the letters a message can have (an older host: 1000); Logs: this host takes logs. A message with one has
               Log: {Name, Size}, and it lies beside the board as <id>.log
  me.json      a connected device is still here, every few seconds: {Computer, Version, Boffo} (with Once: only for these two)"""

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
from .logshare import PACKED, find, prune, safe, take

HOST_DIR = os.path.join(C.USER_DIR, 'host')
BOXES = os.path.join(HOST_DIR, 'board')     # a folder per device, and HERE for this computer's own window
HERE = '.host'                              # (no device's folder can start with a dot)
SEEN = os.path.join(HOST_DIR, 'seen')       # written by the login check: which device each folder belongs to
VERSIONS = os.path.join(HOST_DIR, 'versions.json')   # the version each device had when it was last here
CROWNS = os.path.join(HOST_DIR, 'crowns.json')       # the devices whose trophy case was full when they were last here (badges.py): {folder: true}
OLD = 'old version'                         # of a device that doesn't tell: 2.2.1 or older
MESSAGES = os.path.join(HOST_DIR, 'messages.json')
BOARD, ME, BYE = 'board.json', 'me.json', 'bye.json'
KEEP, MAX_TEXT, SHOWN = 500, 4000, 300_000  # messages kept; letters in one, and in all a board shows (it is fetched every few seconds)
BURST, EVERY, WAITING = 10, float(os.environ.get('ROM_BOARD_EVERY') or 3), 100   # each computer: messages at once; seconds for each after that; how many can wait for their turn
LOGS = os.path.join(HOST_DIR, 'logs')       # the logs that came with messages
AWAY = 25                                   # seconds without a look before a device counts as gone
OPEN_FOR = 150                              # seconds a device's hello counts: its window is open (awake.py)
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
    """A message as plain text: no control characters."""
    t = re.sub(r'[\x00-\x09\x0b-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]', ' ', str(text or '').replace('\r\n', '\n'))
    return re.sub(r'\n{3,}', '\n\n', t).strip()


def known_versions():
    """{a device's folder: the version of its ROM tools when it was last here}."""
    from .remote import clean_version
    return {k: v if v == OLD else clean_version(v) for k, v in read(VERSIONS).items()}


def crown_level(x):
    """The crown of a device or a server: 0 none, 1, or 2 with jewels. x: what is known of it, or its line in CROWNS."""
    if isinstance(x, dict):
        return 0 if x.get('Boffo') is not True else 2 if x.get('Jewels') is True else 1
    return 1 if x is True else 2 if x == 2 else 0


def wears(level):
    """The same, as it is told to others (an older version only knows Boffo)."""
    return dict({'Boffo': level > 0}, **({'Jewels': True} if level == 2 else {}))


def boffo(level):
    return ('', 'totally Boffo', 'legendary Boffo')[level]


def crowns(board):
    """{name on this board: its crown} of the computers with a full trophy case."""
    out = {d['Name']: crown_level(d) for d in board.get('Devices') or [] if crown_level(d)}
    if crown_level(board):
        out.update({n: crown_level(board) for n in (server_name(board.get('Host')), board.get('Host'))})
    if board.get('You') in out:
        out['You'] = out[board['You']]
    return out


def crowned_part(board, text):
    """Where the crowns go in the names above a message: {the place of a name: its crown}."""
    have = crowns(board) if board else ()
    if not have:
        return {}
    sign = next((s for s in (OUT, BACK) if f' {s} ' in text), None)
    if not sign:
        return {0: have[text]} if text in have else {}
    at = text.find(f' {sign} ') + len(sign) + 2
    rest = text[at:].split(' (not delivered')[0]
    rest = rest[:-len(DIRECT)] if rest.endswith(DIRECT) else rest
    return {i: have[n] for i, n in ((0, text[:at - len(sign) - 2]), (at, rest)) if n in have}


def limit(board):
    """How long a message can be there: an older host cuts off what is over 1000 letters."""
    return board.get('Max') or 1000


def too_long(text, most):
    return f'This message has {len(clean(text)):,} letters, and the board takes {most:,}. Make it shorter, or send it in parts.'


def leave(folder, text, to='', most=MAX_TEXT, log=None):
    """Puts a message in the folder it is picked up from, for everybody or for one device; returns its id. log: a log's file, to go with it."""
    text = clean(text)
    if not text:
        raise SystemExit('There is no message to leave.')
    if len(text) > most:   # (never cut off without a word)
        raise SystemExit(too_long(text, most))
    if log:
        from .logshare import pack
        log = pack(log)
    rid = os.urandom(16).hex()
    write(os.path.join(folder, rid + '.json'), dict({'Id': rid, 'Text': text}, **({'To': to} if to else {}), **({'Log': log} if log else {})))
    from .badges import earn
    earn('direct' if to else 'board', *(['postman'] if log else []))
    return rid


def server_name(host):
    """How the server is called among the devices of its board."""
    return f'{host} (server)'


def others(board):
    """Whom a direct message can go to, as this board (of a device, or of the host's own window) shows them."""
    me = board.get('You') or ''
    return ([server_name(board.get('Host'))] if me else []) + [d['Name'] for d in board.get('Devices') or [] if d['Name'] != me]


def find_other(board, to):
    """The name of the board that is meant by 'to'; stops when a direct message can't go there."""
    if not board.get('Direct'):
        raise SystemExit('That server does not know direct messages yet (everybody would see it), so nothing was sent. Update its ROM tools.')
    names = others(board)
    low = to.strip().lower()
    for n in names:
        if low in (n.lower(), 'server' if n == server_name(board.get('Host')) else n.lower()):
            return n
    raise SystemExit(f"There is no other device named '{to.strip()}' on the board, so nothing was sent. " + (f"There are: {', '.join(names)}" if names else 'There is no other device yet.'))


def exact(m):
    """When a message reached its host, to sort by: At has parts of a second (an older host only gives Time, in whole ones)."""
    return m.get('At') or m['Time']


def clock(t):
    """A time as the board shows it: 9:07pm, with the day before it when that isn't today."""
    t = time.localtime(t)
    return ('' if t[:3] == time.localtime()[:3] else time.strftime('%d %b ', t)) + f"{t.tm_hour % 12 or 12}:{t.tm_min:02}{'am' if t.tm_hour < 12 else 'pm'}"


def arrived(st):
    """When a file was made here, by this computer's clock (its change time comes from the device that sent it)."""
    now = time.time()
    at = getattr(st, 'st_birthtime', st.st_ctime)
    return at if now - 60 < at <= now else now


DIRECT = " (Thinks you're cute)"   # after the names of a direct message


OUT, BACK = '\u2665\u2500\u25ba', '\u25c4\u2500\u2665'   # the arrow with a heart: from you, and to you


def arrow(a, b, me=None):
    """The names of a direct message from a to b. me: who reads it. Their own name comes first, and the arrow points to who gets it."""
    if me is not None and b == me and a != me:
        first, sign, last = b, BACK, a
    else:
        first, sign, last = a, OUT, b
    x, y = (n[:-9] if n.endswith(' (server)') else n for n in (first, last))
    return f'{x} {sign} {y}' if x != y else f'{first} {sign} {last}'   # (a device can be called the same as its server)


def headline(m, me=None):
    """Who wrote a message, and to whom when it is a direct one."""
    if not m.get('To'):
        return m['From']
    return arrow(m['From'], m['To'], me) + (' (not delivered: no such device)' if m.get('Failed') else DIRECT)


# ------------------------------------------------------------------ on the host
class Board:
    def __init__(self):
        shutil.rmtree(BOXES, ignore_errors=True)
        shutil.rmtree(SEEN, ignore_errors=True)
        C.mkdir(os.path.join(BOXES, HERE))
        C.mkdir(SEEN)
        was = read(MESSAGES)
        self.messages = [m for m in was.get('Messages') or [] if isinstance(m, dict)]
        self.host = was.get('Host') or platform.node() or 'The server'
        self.rename()
        self.versions = known_versions()
        self.crowns = {b: crown_level(x) for b, x in read(CROWNS).items() if crown_level(x)}
        self.hosted = ''   # (the day, for a badge)
        self.room = {}   # by folder: [the messages it can leave at once, when that was counted]
        self.ids = 0, []   # of this computer's own keys (twoway.py)
        self.devices, self.shown, self.looked = {}, {}, 0   # {folder: {Name, Computer, Seen, Now}}

    def rename(self):
        """This computer goes by its chosen name; the messages it left under another one go along."""
        new, old = C.own_name(), self.host
        if new == old:
            return
        self.host = new
        for m in self.messages:
            for k in ('From', 'To'):
                if m.get(k) == server_name(old):
                    m[k] = server_name(new)
        write(MESSAGES, {'Host': new, 'Messages': self.messages})

    def name(self, box):
        """How a device is shown: its own name; one that used the home password by its computer's name and address."""
        d = self.devices.get(box) or {}
        who = d.get('Who') or box
        return f"{d['Computer']} ({who[5:]})" if who.startswith('Home ') and d.get('Computer') else who

    def told(self, box):
        v = self.versions.get(box) or OLD
        return (v if v == OLD else 'version ' + v) + (f', {boffo(self.crowns[box])}' if box in self.crowns else '')

    @staticmethod
    def open(d):
        """Its window is open: it said hello lately (awake.py)."""
        return time.time() - d.get('Open', 0) < OPEN_FOR

    def gone(self, box):
        """A device the host disconnected."""
        if box in self.devices:
            self.devices[box].update(Left=time.time(), Open=0)

    def work(self):
        if time.time() - self.looked < 1:
            return
        self.looked = now = time.time()
        self.rename()
        for f in os.listdir(SEEN):   # who looked, and when
            path = os.path.join(SEEN, f)
            try:
                at = os.path.getmtime(path)
            except OSError:
                continue
            box = os.path.splitext(f)[0]
            d = self.devices.setdefault(box, {'Who': read(path).get('Who') or box, 'Computer': '', 'Seen': 0, 'Here': 0, 'Now': False, 'Left': 0, 'Open': 0})
            d['Seen'] = max(at, d['Seen'])   # (rclone remembers a login for minutes, so this doesn't tell who is still here)
        for box in sorted(os.listdir(BOXES)):
            d = os.path.join(BOXES, box)
            if os.path.isdir(d):
                self.pick_up(box, d)
        for box, d in self.devices.items():
            on = now - d['Here'] < AWAY and d['Here'] > d['Left']
            if on != d['Now']:
                d['Now'] = on
                say(f"  {time.strftime('%H:%M:%S')}  {self.name(box)} {'is connected' if on else 'has left'}{f' ({self.told(box)})' if on else ''}")
        from . import __version__
        from .host_login import safe_name
        from .badges import day, level
        if self.hosted != time.strftime('%d'):
            self.hosted = time.strftime('%d')
            day('hours', 30)
        view = {'Host': self.host, 'Version': __version__, **wears(level()), 'Direct': True, 'Max': MAX_TEXT, 'Logs': True,
                'Devices': [{'Name': self.name(b), 'Now': d['Now'], 'Open': not d['Now'] and self.open(d), 'Seen': 0 if d['Now'] or self.open(d) else int(d['Seen']), 'Version': self.versions.get(b, ''), **wears(self.crowns.get(b, 0))}
                            for b, d in sorted(self.devices.items(), key=lambda x: (not x[1]['Now'], not self.open(x[1]), self.name(x[0]).upper()))]}
        names = {d['Name'].upper() for d in view['Devices']}   # and your devices that were not here since hosting started
        view['Devices'] += [{'Name': n, 'Now': False, 'Seen': 0, 'Version': self.versions.get(safe_name(n), ''), **wears(self.crowns.get(safe_name(n), 0))} for n in sorted(self.keyed(), key=str.upper) if n.upper() not in names]
        from .twoway import client_ids
        if now - self.ids[0] > 10:
            self.ids = now, client_ids()
        for box in os.listdir(BOXES):
            mine = dict(view, You='' if box == HERE else self.name(box), Ids=[] if box == HERE else self.ids[1], Messages=[
                {k: v for k, v in m.items() if k not in ('FromBox', 'ToBox')} for m in self.messages if not m.get('To') or box in (m.get('FromBox'), m.get('ToBox'))])
            mine['Messages'] = self.newest(mine['Messages'])
            if box != HERE:
                self.logs_for(box, mine['Messages'])
            path = os.path.join(BOXES, box, BOARD)
            if self.shown.get(box) != mine or not os.path.exists(path):
                try:
                    write(path, mine)
                    self.shown[box] = json.loads(json.dumps(mine))
                except OSError:
                    pass   # (being read: next time)

    def pick_up(self, box, d):
        """What a device left: its messages, oldest first, BURST at once and then one every EVERY seconds. The others wait in its
        folder, up to WAITING. So a script that uses the board as its log can't push out what others left."""
        def age(f):
            try:
                return os.path.getmtime(os.path.join(d, f))
            except OSError:
                return 0
        for f in (ME, BYE):
            if os.path.exists(os.path.join(d, f)):
                self.one(box, os.path.join(d, f), f)
        left = sorted((f for f in os.listdir(d) if re.fullmatch(r'[0-9a-f]{32}\.json', f)), key=age)
        now = time.time()
        room, at = self.room.get(box, (BURST, now))
        room = min(BURST, room + max(0, now - at) / EVERY)
        while left and room >= 1:
            room -= 1
            f = left.pop(0)
            self.one(box, os.path.join(d, f), f)
        self.room[box] = room, now
        for f in left[WAITING:]:
            try:
                os.remove(os.path.join(d, f))
            except OSError:
                pass   # (still being written)
        if left[WAITING:]:
            say(f"  {time.strftime('%H:%M:%S')}  Too many messages at once from {self.name(box) if box != HERE else 'this computer'}: {len(left) - WAITING} left out")

    def add(self, m):
        """Puts a message on the board. When it is full, the oldest of the device with the most goes, so that a busy one doesn't push out the others'."""
        self.messages = sorted(self.messages + [m], key=exact)
        while len(self.messages) > KEEP:
            n = {}
            for x in self.messages:
                n[x['From']] = n.get(x['From'], 0) + 1
            most = max(n, key=n.get)
            self.messages.remove(next(x for x in self.messages if x['From'] == most))
        prune(self.messages, LOGS)
        write(MESSAGES, {'Host': self.host, 'Messages': self.messages})

    @staticmethod
    def newest(messages):
        """The newest messages, as many as fit in what a board shows."""
        left, i = SHOWN, len(messages)
        while i and left >= len(messages[i - 1]['Text']):
            i -= 1
            left -= len(messages[i]['Text'])
        return messages[i:]

    @staticmethod
    def logs_for(box, messages):
        """The logs a device can open, in its folder."""
        d = os.path.join(BOXES, box)
        want = {m['Id'] + '.log' for m in messages if m.get('Log') and not m['Log'].get('Gone')}
        for f in {f for f in os.listdir(d) if f.endswith('.log')} ^ want:
            try:
                if f in want:
                    shutil.copyfile(os.path.join(LOGS, f), os.path.join(d, f + '.part'))
                    os.replace(os.path.join(d, f + '.part'), os.path.join(d, f))
                else:
                    os.remove(os.path.join(d, f))
            except OSError:
                pass   # (being read: next time)

    def box_of(self, to):
        """The folder of the device with that name, or None."""
        if to in (server_name(self.host), server_name(platform.node() or 'The server')):   # (a message on its way when the name changed)
            return HERE
        from .host_login import safe_name
        return next((b for b, d in self.devices.items() if to in (self.name(b), d['Who'])), None) or next((safe_name(n) for n in self.keyed() if n == to), None)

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
                q = read(path) if os.path.getsize(path) <= PACKED else {}
                at, came = os.path.getmtime(path), arrived(os.stat(path))
                os.remove(path)
            except OSError:
                return   # (still being written)
            if f == ME:
                from .host import device_name
                from .remote import clean_version
                if box in self.devices:
                    x = self.devices[box]
                    x['Computer'] = device_name(q.get('Computer'))
                    v = clean_version(q.get('Version')) or OLD
                    if self.versions.get(box) != v:
                        self.versions[box] = v
                        write(VERSIONS, self.versions)
                    if crown_level(q) != self.crowns.get(box, 0):
                        self.crowns = {b: x for b, x in dict(self.crowns, **{box: crown_level(q)}).items() if x}
                        write(CROWNS, {b: True if x == 1 else x for b, x in sorted(self.crowns.items())})
                    from . import twoway
                    ids, v = read(twoway.HOST_IDS), q.get('HostId') if twoway.is_id(q.get('HostId')) else None
                    if 'HostId' in q and ids.get(box) != v:
                        write(twoway.HOST_IDS, dict({k: i for k, i in ids.items() if k != box}, **({box: v} if v else {})))
                    if q.get('Open'):
                        x['Open'] = time.time()
                    if not q.get('Once'):
                        x['Here'] = x['Seen'] = time.time()
            elif f == BYE:
                if box in self.devices:
                    self.devices[box]['Left'] = max(time.time(), at)
            elif q.get('Id') == f[:32] and clean(q.get('Text')) and not any(m.get('Id') == f[:32] for m in self.messages):
                m = {'Id': f[:32], 'Time': int(came), 'At': round(came, 6), 'From': server_name(self.host) if box == HERE else self.name(box), 'Text': clean(q['Text'])[:MAX_TEXT]}
                log = take(m['Id'], q['Log'], LOGS) if isinstance(q.get('Log'), dict) else None
                if log:
                    m['Log'] = log
                if q.get('To'):
                    to = str(q['To'])[:100]
                    m.update(To=to, FromBox=box, ToBox=self.box_of(to))
                    if not m['ToBox']:
                        m['Failed'] = True
                self.add(m)
                if HERE in (m.get('ToBox'), m.get('FromBox')) or not m.get('To'):
                    say(f"  {time.strftime('%H:%M:%S')}  Message from {m['From']}{' to ' + m['To'] + ' only' if m.get('To') else ''}: {m['Text']}" + (f" (its log: {os.path.join(LOGS, m['Id'] + '.log')})" if log else ''))
                else:   # (between two devices: not for this log)
                    say(f"  {time.strftime('%H:%M:%S')}  {m['From']} left {m['To']} a {'log' if log else 'direct message'}{' (no such device)' if m.get('Failed') else ''}")


def host_message(text, to='', log=''):
    from .host import is_running
    if not is_running():
        raise SystemExit('Hosting is off: start it first (romtools host start).')
    if to:
        to = find_other(read(os.path.join(BOXES, HERE, BOARD)), to)
    leave(os.path.join(BOXES, HERE), text or (log and 'Here is a log.'), to, log=find(log) if log else None)
    say(f'Message left for {to}.' if to else 'Message left on the board.')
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


def wanted(d):
    """The logs the window asks for: empty files named after their messages."""
    w = os.path.join(d, 'want')
    return [f for f in os.listdir(w) if re.fullmatch('[0-9a-f]{32}', f)] if os.path.isdir(w) else []


def _fetch_logs(rclone, env, d):
    for rid in wanted(d):
        to = os.path.join(d, 'logs', rid + '.log')
        C.mkdir(os.path.dirname(to))
        res, _, err = _rclone(rclone, ['copyto', f':sftp:{rid}.log', to], env)
        if res:
            write(to + '.why', {'Why': 'It could not be fetched: ' + ('the server does not keep it any more.' if re.search(NOT_YET, err or '', re.I) else 'the connection was lost.')})
        os.remove(os.path.join(d, 'want', rid))


def log_here(d, rid):
    """For the window of a device: the file of a log, once it is here (asks for it the first time); SystemExit when it can't be had."""
    to, ask = os.path.join(d, 'logs', rid + '.log'), os.path.join(d, 'want', rid)
    if os.path.exists(ask):
        return None
    if os.path.exists(to + '.why'):
        why = read(to + '.why').get('Why') or 'It could not be fetched.'
        os.remove(to + '.why')
        raise SystemExit(why)
    if os.path.exists(to):
        return to
    C.mkdir(os.path.dirname(ask))
    open(ask, 'w').close()
    return None


def connect(r, guard=False):
    """Stays connected until stopped. With guard (the window), everything goes through the files; else through the terminal."""
    from . import __version__, badges
    from . import remote as RM
    from .twoway import host_id
    d, out = folder(r), os.path.join(folder(r), 'out')
    if not guard:   # (the window has cleared it already, and may have left a message there by now)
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
            if RM.is_outside(r):
                badges.earn('globe')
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
                if not line.strip():
                    continue
                to, m = '', re.match(r'@([^:]+):(.*)', line.strip())
                try:
                    if m:
                        to, line = find_other(read(os.path.join(d, BOARD)), m[1]), m[2]
                    leave(out, line, to, limit(read(os.path.join(d, BOARD))))
                except SystemExit as e:
                    say(str(e))
        threading.Thread(target=typed, daemon=True).start()
    say(f'Connecting to {RM.describe(r)}' + ('' if guard else '\nType a message and press Enter to leave it on the board; @DEVICE: text is for that device only. Stop: Ctrl+C.' if r.get('ToolsHost') and RM.can_ask() else ''))
    old, devices, seen, code, missed = None, None, set(), 0, 0
    here = 0
    try:
        while not ended.is_set():
            wait = LOOK
            if r.get('ToolsHost'):
                err = ''
                if time.time() - here > HERE_EVERY:
                    write(os.path.join(out, ME), {'Computer': C.own_name(), 'Version': __version__, **wears(badges.level()), 'HostId': host_id()})
                    here = time.time()
                if [f for f in os.listdir(out) if f.endswith('.json')]:
                    res, _, err = _rclone(rclone, ['move', out, ':sftp:', '--include', '*.json', '--no-traverse'], env)
                    if res:
                        here = 0
                    else:
                        time.sleep(1)   # the host looks every second: what was sent is on the board then
                _fetch_logs(rclone, env, d)
                res, text, err = _rclone(rclone, ['cat', ':sftp:' + BOARD], env)
                try:
                    board = json.loads(text) if not res and text.strip() else None
                except ValueError:
                    board = None
                if board:
                    tell('on')
                    if board.get('Version'):
                        RM.remember_version(r, board['Version'], crown_level(board))
                    elif old is None:   # (an older host tells it elsewhere)
                        threading.Thread(target=RM.host_note, args=(rclone, r, RM.as_login(env, 'collection')), daemon=True).start()
                    missed = 0
                    if text != old:
                        old = text
                        write(os.path.join(d, BOARD), board)
                        if not guard:
                            now = [x['Name'] + RM.shown_version(x.get('Version')) + (f' ({boffo(crown_level(x))})' if crown_level(x) else '') for x in board['Devices'] if x['Now']]
                            if now != devices:
                                devices = now
                                say(f"  Connected now: {', '.join(now)}")
                            for m in board['Messages']:
                                if m['Id'] not in seen:
                                    seen.add(m['Id'])
                                    say(f"  {_when(m['Time'])}  {headline(m, board.get('You'))}: {m['Text']}" + (
                                        f" (a log, {m['Log']['Name']}: get it with remote message {r['Name']} --save-log {m['Id'][:8]})" if m.get('Log') and not m['Log'].get('Gone') else ''))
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
                    tell('refused', RM.kicked(r, rclone, env) or hint)
                    code = 1
                    break
                tell('lost', f'{hint} Trying again...')
                wait = 8
            end = time.time() + wait
            while time.time() < end and not ended.wait(0.2):
                if state.get('State') == 'on' and (any(f.endswith('.json') for f in os.listdir(out)) or wanted(d)):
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


def message(r, text, to='', log='', save=''):
    """remote message NAME --text: one message, for everybody or --to one device, without staying connected. log: with this log; save:
    fetches the log of that message instead."""
    from . import __version__
    from . import remote as RM
    from .badges import level
    if not r.get('ToolsHost'):
        raise SystemExit(f'{RM.title(r)} is not a ROM tools host, so it has no message board.')
    if log:
        log, text = find(log), text or 'Here is a log.'
    elif not save and not clean(text):
        raise SystemExit('Say something with --text, or send a log with --log.')
    rclone, env = _login(r)
    most, d = MAX_TEXT, folder(r) + ' message'
    shutil.rmtree(d, ignore_errors=True)
    if to or log or save or len(clean(text)) > 1000:
        for _ in range(15):   # (the host makes the board as soon as it sees the login)
            res, got, err = _rclone(rclone, ['cat', ':sftp:' + BOARD], env)
            if not res and got.strip() or not re.search(NOT_YET, err or 'not found', re.I):
                break
            time.sleep(1)
        try:
            board = json.loads(got) if not res else {}
        except ValueError:
            board = {}
        if not board:
            warn(('The log was not fetched: ' if save else 'The message was not left: ') + (next((h for pat, h in RM.HINTS if re.search(pat, err.lower())), None) or RM._last_error(err)))
            return 1
        if save:
            m = next((m for m in board['Messages'] if m.get('Log') and not m['Log'].get('Gone') and len(save) >= 4 and m['Id'].startswith(save.lower())), None)
            if not m:
                raise SystemExit(f"There is no message with a log named '{save}' on that board.")
            name = safe(m['Log']['Name'])
            while os.path.exists(name):   # (never over a file of yours)
                name = f"{name[:-4]} (from {RM.title(r)}) {time.strftime('%H%M%S')}.log" if '(from ' not in name else f'{name[:-4]}_.log'
            name = re.sub(r'[<>:"/\\|?*]', '_', name)
            res, _, err = _rclone(rclone, ['copyto', f":sftp:{m['Id']}.log", os.path.abspath(name)], env)
            if res:
                warn('The log was not fetched: ' + RM._last_error(err))
                return 1
            say(f'Saved {os.path.abspath(name)}')
            return 0
        if log and not board.get('Logs'):
            raise SystemExit('That server does not take logs yet, so nothing was sent. Update its ROM tools.')
        most = limit(board)
        to = find_other(board, to) if to else ''
    leave(d, text, to, most, log)
    write(os.path.join(d, ME), {'Computer': C.own_name(), 'Version': __version__, **wears(level()), 'Once': 1})
    res, _, err = _rclone(rclone, ['move', d, ':sftp:', '--include', '*.json', '--no-traverse'], env)
    shutil.rmtree(d, ignore_errors=True)
    if res:
        warn('The message was not left: ' + (next((h for pat, h in RM.HINTS if re.search(pat, err.lower())), None) or RM._last_error(err)))
        return 1
    say(f'Message left for {to} on {RM.title(r)}.' if to else f'Message left on the board of {RM.title(r)}.')
    return 0
