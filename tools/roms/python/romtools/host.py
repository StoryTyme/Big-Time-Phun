"""Hosts your own collection for your own devices, over SFTP: this computer is the server, nothing to install or set up on it.

  host password       set the home password: devices on your own network can log in with it (only a salted hash is kept);
                      with --remove, no password works any more, only the devices' keys
  host add-key NAME KEY   let a device in with its SSH key, from anywhere: KEY is its public key line, or its .pub file
  host pair           let a new device in without copying its key by hand, while hosting is on: shows a one-time code for ten
                      minutes; type it on the device (remote pair NAME). You then see its name, address and key fingerprint,
                      and approve it or not (elsewhere: host approve [NAME], host deny)
  host internet-password   set the internet password: devices outside your network need it besides their key; --required off:
                      their key is enough
  host internet --allow on|off   let devices in from the internet too, or only from your own network (off until you turn it on)
  host internet       how to reach this host from the internet, with your network's details; --open on: the port is opened on
                      your router by itself while you host
  host service        what starts the host with this computer, without a window or anyone logged in (systemd, launchd or Task
                      Scheduler), ready to install with your paths filled in
  host list           the devices with a key, and whether a home password is set
  host revoke NAME    take a device's key away; a running host closes its connections at once
  host kick NAME      disconnect a device now, without taking its key away: it is turned away for five minutes, and can then
                      connect again by itself (to keep it out: host revoke)
  host delete-password   set the delete password: a device that gives it (push --mirror) can have this computer delete games;
                      with --remove, nobody can. This computer checks it and moves the games to a trash folder next to the
                      collection, where they stay until you empty it. Without one, deletes are off
  host message --text "..."   leave a message on the board all your connected devices see (they: remote connect);
                             --to DEVICE: only that one sees it
  host accept         what devices may send to your collection (what they copy from it follows their own rules),
                      each on or off (shown when nothing is given; a running host follows at once):
                      --any-region      also regions that are not in the region order (off: they are rejected)
                      --other-versions  also a game the collection has in another version or region, kept beside it (off:
                                        rejected)
                      --my-rules        this computer's other rules (hacks, prototypes, genres...) apply too (off: only the
                                        two above count)
  host start          start hosting, until you stop it (Ctrl+C). It is never started by itself

Devices see the collection read only. A game they send is added when the collection is missing it, as host accept says;
what is rejected is told to the device, with the reason. Nobody can change or overwrite a game on this computer, or delete one without the delete password. rclone does the serving (remote get-rclone).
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
from . import netsetup as N
from . import remote as RM
from . import takein as TI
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
GATE = os.path.join(HOST_DIR, 'gate')           # where devices outside your network give the internet password, a folder each
SESSIONS = os.path.join(HOST_DIR, 'sessions.json')
SESSION_HOURS = 24
KICKED = os.path.join(HOST_DIR, 'kicked.json')  # {device: until when it is turned away}
NOTICE = os.path.join(HOST_DIR, 'notice')       # what a device that is turned away can read: why, a folder each
KICK_MINUTES = 5


def _write(path, data):
    C.mkdir(os.path.dirname(path))
    with open(path + '.part', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    for n in range(20):   # (a device logging in right now may have it open for a moment, which Windows minds)
        try:
            os.replace(path + '.part', path)
            return
        except PermissionError:
            if n == 19:
                raise
            time.sleep(.05)


ACCEPT = {'AnyRegion': 'any region', 'OtherVersions': 'other versions of a game', 'MyRules': 'my other rules'}


def accept_text(s, regions=None):
    """What devices may send here, in words."""
    x = s['Accept']
    if s['NoPushes']:
        return 'nothing, all pushes are refused'
    return ', '.join([('games of any region' if x['AnyRegion'] else 'only regions ticked here' + (f" ({', '.join(regions)})" if regions else '')),
                      'other versions of a game are kept too' if x['OtherVersions'] else 'one version of a game',
                      'your other rules apply' if x['MyRules'] else 'your other rules do not count'])


def set_accept(**new):
    s = read_settings()
    s['Accept'].update({k: bool(v) for k, v in new.items() if v is not None})
    _write(SETTINGS, s)
    return s


def set_pull_only(name, on):
    """Whether one device may only copy from here: its pushes and deletes are refused, those of the others are not."""
    s = read_settings()
    dev = next((d for d in s['Devices'] if d['Name'].lower() == name.lower()), None)
    if not dev:
        raise SystemExit(f'No device named {name} (romtools host list).')
    dev['PullOnly'] = bool(on)
    _write(SETTINGS, s)
    return dev['Name']


def set_may_vouch(name, on):
    """Whether one device may let others in here (vouch.py)."""
    s = read_settings()
    dev = next((d for d in s['Devices'] if d['Name'].lower() == name.lower()), None)
    if not dev:
        raise SystemExit(f'No device named {name} (romtools host list).')
    dev['MayVouch'] = bool(on)
    if not on:
        dev.pop('MayAddServers', None)   # (which means nothing without it, and must not come back by itself)
    _write(SETTINGS, s)
    return dev['Name']


def set_may_add(name, on):
    """Whether one device that may vouch may also link this host with another one (link.py): it puts a server on this computer's list."""
    s = read_settings()
    dev = next((d for d in s['Devices'] if d['Name'].lower() == name.lower()), None)
    if not dev:
        raise SystemExit(f'No device named {name} (romtools host list).')
    if on and not dev.get('MayVouch'):
        raise SystemExit(f"{dev['Name']} has to be allowed to vouch here first (romtools host vouch).")
    dev['MayAddServers'] = bool(on)
    _write(SETTINGS, s)
    return dev['Name']


def free_name(name, devices):
    """A name for a new device that none has yet."""
    first, n, names = device_name(name), 2, {d['Name'].lower() for d in devices}
    name = first
    while name.lower() in names:
        name, n = f'{first[:36]} {n}', n + 1
    return name


def vouched_by(name):
    """The names of the devices this one vouched for that are still let in."""
    ds = read_settings()['Devices']
    key = next((d['Key'] for d in ds if d['Name'].lower() == (name or '').lower()), None)
    return [d['Name'] for d in ds if key and d.get('VouchedKey') == key]


def device_notes(d):
    """What the list says of a device besides its name."""
    return [t for t in ('pull only' if d.get('PullOnly') else '', 'may vouch and add servers' if d.get('MayVouch') and d.get('MayAddServers') else 'may vouch' if d.get('MayVouch') else '', f"vouched for by {d['VouchedBy']}" if d.get('VouchedBy') else '') if t]


def set_name(name):
    """How this computer is called on message boards and when it pairs ('': its Windows or Linux name). A running host follows by itself."""
    new = C.clean_name(name)
    if (name or '').strip() and not new:
        raise SystemExit('That name has no letters or digits that can be used.')
    if new == platform.node():
        new = ''
    if new != read_settings()['Name']:
        _write(SETTINGS, dict(read_settings(), Name=new))
    return C.own_name()


def set_no_pushes(on):
    """Whether every push is refused: devices can copy from this collection, and send nothing to it."""
    s = dict(read_settings(), NoPushes=bool(on))
    _write(SETTINGS, s)
    return s


def read_settings():
    try:
        for n in range(20):   # (another program may be saving it this very moment, which Windows shows as not allowed)
            try:
                with open(SETTINGS, encoding='utf-8-sig') as f:
                    s = json.load(f)
                break
            except PermissionError:
                if n == 19:
                    raise
                time.sleep(.05)
    except FileNotFoundError:
        s = {}
    except ValueError:
        raise SystemExit(f'{SETTINGS} could not be read; move it away to start over.')
    return {'Name': C.clean_name(s.get('Name')), 'Port': int(s.get('Port') or PORT), 'HomePassword': s.get('HomePassword') or None, 'DeletePassword': s.get('DeletePassword') or None, 'Devices': s.get('Devices') or [],
            'OutsidePassword': s.get('OutsidePassword') or None, 'OutsideKeyOnly': s.get('OutsideKeyOnly') is True,   # (anything unclear: the password is needed)
            'LocalOnly': s.get('LocalOnly') if isinstance(s.get('LocalOnly'), bool) else None,   # (None: not chosen yet, see host_login.local_only)
            'OpenPort': s.get('OpenPort') is True, 'NoPushes': bool(s.get('NoPushes')),
            'Accept': {k: bool((s.get('Accept') or {}).get(k)) for k in ACCEPT}}


# ------------------------------------------------------------------ who may log in
NAMES = {'HomePassword': 'home password', 'DeletePassword': 'delete password', 'OutsidePassword': 'internet password'}


def set_password(new, which='HomePassword'):
    """Sets one of the passwords. The delete password must differ from the others: whoever can log in could delete otherwise."""
    if not new or len(new) < 8:
        raise SystemExit(f'The {NAMES[which]} needs at least 8 characters.')
    for other in ('HomePassword', 'OutsidePassword') if which == 'DeletePassword' else ('DeletePassword',):
        if L.check_password(read_settings()[other], new):
            raise SystemExit(f"The {NAMES[other if which == 'DeletePassword' else which]} and the delete password must be different.")
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac('sha256', new.encode('utf-8'), salt, RM.PW_ITERATIONS)
    _write(SETTINGS, dict(read_settings(), **{which: {'Algorithm': 'PBKDF2-SHA256', 'Iterations': RM.PW_ITERATIONS,
                                                      'Salt': base64.b64encode(salt).decode(), 'Hash': base64.b64encode(h).decode()}}))


def remove_password(which='HomePassword'):
    _write(SETTINGS, dict(read_settings(), **{which: None}))
    say('Internet password removed: ' + outside_text(read_settings()) + '.' if which == 'OutsidePassword' else
        'Home password removed: only devices with a key can log in now.' if which == 'HomePassword' else
        'Delete password removed: no device can have games deleted here now.')
    return 0


def outside_text(s):
    """Who gets in from outside your network, in words."""
    return ('nobody gets in from the internet: this host is for your own network only' if L.local_only(s) else
            'from the internet, a key is enough (the internet password is turned off)' if s['OutsideKeyOnly'] else
            'from the internet, a device needs its key and the internet password' if s['OutsidePassword'] else
            'nobody gets in from the internet until an internet password is set')


def set_local_only(on):
    """Whether the host is for your own network only, or devices can also come in from the internet."""
    s = dict(read_settings(), LocalOnly=bool(on))
    _write(SETTINGS, s)
    if on and not is_running() and N.read(HOST_DIR).get('Open'):   # left open by a run that was cut off
        N.Port(HOST_DIR, s['Port'], say).close()
    return s


def set_outside(needed):
    """Whether devices outside your network need the internet password besides their key."""
    s = dict(read_settings(), OutsideKeyOnly=not needed)
    _write(SETTINGS, s)
    return s


def open_port_ok(s):
    """The port is opened on the router only when that lets in just your own devices."""
    return not L.local_only(s) and (s['OutsideKeyOnly'] or bool(s['OutsidePassword']))


def set_open_port(on):
    """Whether the host opens its port on the router while it runs."""
    s = read_settings()
    if on and L.local_only(s):
        raise SystemExit('This host is for your own network only. First let devices in from the internet (How to act Boffo, or romtools host internet --allow on).')
    if on and not open_port_ok(s):
        raise SystemExit('Set an internet password first (How to act Boffo, or romtools host internet-password): without it nobody could get in anyway.')
    s['OpenPort'] = bool(on)
    _write(SETTINGS, s)
    if not on and not is_running() and N.read(HOST_DIR).get('Open'):   # left open by a run that was cut off
        N.Port(HOST_DIR, s['Port'], say).close()
    return s


def internet_guide(public=''):
    s = read_settings()
    return N.guide(N.network(), s['Port'], public, N.read(HOST_DIR), '' if s['OutsideKeyOnly'] else 'It asks for the internet password.')


def internet_cmd(turn=None, look_up=False, allow=None):
    if allow:
        s = set_local_only(allow == 'off')
        t = outside_text(s)
        say(t[0].upper() + t[1:] + '.')
        if not turn:
            return 0
    if turn:
        s = set_open_port(turn == 'on')
        say(('The port opens on your router while you host' + ('' if is_running() else ', from the next start') if s['OpenPort'] else 'The port is not opened on your router any more') + '.')
        return 0
    public = ''
    if look_up:
        try:
            public = N.public_address()
        except (OSError, ValueError) as e:
            warn(f'Your public address could not be looked up ({e}).')
    s, st = read_settings(), N.read(HOST_DIR)
    t = outside_text(s)
    say(t[0].upper() + t[1:] + '.')
    say('Opening the port by itself: ' + ('on' if s['OpenPort'] else 'off (romtools host internet --open on)') + (f"; open now, through {st['How']}" if st.get('Open') and is_running() else '') + '.\n')
    say(internet_guide(public))
    return 0


def password_cmd(which='HomePassword'):
    var = {'HomePassword': 'ROM_HOST_PASSWORD_NEW', 'DeletePassword': 'ROM_HOST_DELETE_PASSWORD_NEW', 'OutsidePassword': 'ROM_HOST_INTERNET_PASSWORD_NEW'}[which]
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
    elif which == 'OutsidePassword':
        say(f'Internet password set (only a salted hash is kept, in {SETTINGS}): {outside_text(read_settings())}.')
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


def add_device(name, key, more=None):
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
    s['Devices'].append({'Name': name, 'Type': kind, 'Key': blob, 'Added': time.strftime('%Y-%m-%d'), **(more or {})})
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
        raise SystemExit('Start hosting first (Act Boffo, or romtools host start): the new device has to reach this computer.')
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
    if yes:
        from .badges import earn
        earn('pair')
    if not yes:
        say(f"{ask['Name']} was not let in.")
    return known if yes else None


def pair_cmd():
    code = pair_open()
    say(f'Pairing code: {code}   (for one device; use it within {PAIR_MINUTES} minutes)')
    say('Once it is paired, the device stays paired: no time limit, and no code from then on.')
    say('On the new device: add this computer on the Servers tab, press Pair... and type the code (or: romtools remote pair NAME).')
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


def revoke(name, others=False):
    """others: the devices it vouched for go too."""
    s = read_settings()
    also = vouched_by(name)
    rest = [d for d in s['Devices'] if d['Name'].lower() != (name or '').lower() and not (others and d['Name'] in also)]
    if len(rest) == len(s['Devices']):
        raise SystemExit(f"No device named '{name}'. Devices: {', '.join(d['Name'] for d in s['Devices']) or 'none yet'}")
    _write(SETTINGS, dict(s, Devices=rest))
    say(f"{', '.join([name] + (also if others else []))} can no longer log in.")
    if also and not others:
        say(f"  Still let in, as {name} vouched for them: {', '.join(also)}. (host revoke --vouched takes those along.)")
    return 0


def kick(name):
    """Disconnects a device now. Its key stays: after a few minutes it can connect again. Returns its name."""
    if not is_running():
        raise SystemExit('Hosting is off, so nobody is connected.')
    low = (name or '').strip().lower()
    who = next((d['Name'] for d in read_settings()['Devices'] if d['Name'].lower() == low), None)
    if not who:   # one with the home password: the board shows it as COMPUTER (address), or Home address
        m = re.fullmatch(r'(?:home |.*\()([0-9a-f.:%]+)\)?', low)
        ok = m and any(low == str(d.get('Name', '')).lower() for d in _read(os.path.join(HOST_DIR, 'board', '.host', 'board.json')).get('Devices') or [])
        if not ok:
            raise SystemExit(f"No device named '{name}' (romtools host list).")
        who = 'Home ' + m.group(1)
    until = time.time() + float(os.environ.get('ROM_HOST_KICK') or KICK_MINUTES) * 60
    C.mkdir(os.path.join(NOTICE, L.safe_name(who)))
    _write(os.path.join(NOTICE, L.safe_name(who), 'why.json'), {'Kicked': until, 'Minutes': KICK_MINUTES})
    _write(KICKED, dict({k: x for k, x in _read(KICKED).items() if x > time.time()}, **{who: until}))   # (the running host does the rest)
    return who


def show():
    s = read_settings()
    say(f"Home password: {'set (your own network only)' if s['HomePassword'] else 'not set (romtools host password)'}")
    say(f"Delete password: {'set (deleted games go to the trash folder)' if s['DeletePassword'] else 'not set: no device can delete (romtools host delete-password)'}")
    say(f"Internet password: {'set' if s['OutsidePassword'] else 'not set'}: {outside_text(s)} (romtools host internet-password)")
    say(f'Devices may send: {accept_text(s)} (romtools host accept)')
    say('Devices with a key:' if s['Devices'] else 'Devices with a key: none yet (romtools host add-key NAME KEY)')
    from .board import CROWNS, boffo, crown_level, known_versions, read
    had, crowns = known_versions(), read(CROWNS)
    for d in s['Devices']:
        crown = boffo(crown_level(crowns.get(L.safe_name(d['Name']))))
        say(f"  {d['Name']}{RM.shown_version(had.get(L.safe_name(d['Name'])))}{' (' + crown + ')' if crown else ''}  {RM.fingerprint(d['Key'])}  added {d.get('Added', '')}{''.join('  ' + t for t in device_notes(d))}")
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
    for folder, none in (('about', s['NoPushes']), ('about-pull-only', True)):   # (the login check picks the one a device gets to see)
        p = None if none else s['DeletePassword']
        _write(os.path.join(HOST_DIR, folder, ABOUT), {'Host': C.own_name(), 'Version': __version__, 'Versions': True, 'Nonce': nonce,
                                                    'Regions': [] if s['Accept']['AnyRegion'] else C.O.region_order,
                                                    'OtherVersions': s['Accept']['OtherVersions'], 'NoPushes': none,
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
            say(f'  {now}  {who} asked to delete {C.many(len(files), "file", sep="")}, with the delete password:')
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


# ------------------------------------------------------------------ devices outside your network
class Gate:
    """Checks the internet password for devices outside your network. Their key opens only the gate folder; what they leave there
    proves the password, without sending it. Both sides then work out the same secret, which that connection's logins carry."""
    def __init__(self):
        self.nonces, self.sessions = {}, {}
        shutil.rmtree(GATE, ignore_errors=True)

    def renew(self, s, was=None):
        """At the start, and when the devices or the password change. Only the devices that are still let in keep their connections."""
        ids = {L.device_id(d['Key']): d['Name'] for d in s['Devices']}
        same = was is not None and was['OutsidePassword'] == s['OutsidePassword']
        self.sessions = {i: x for i, x in self.sessions.items() if same and i in ids}
        self.names, self.s = ids, s
        self.vouch = {L.device_id(d['Key']): {'Vouch': True} for d in s['Devices'] if d.get('MayVouch')}
        for i in list(self.nonces):
            if i not in ids:
                shutil.rmtree(os.path.join(GATE, i), ignore_errors=True)
                del self.nonces[i]
        for i in ids:
            _write(os.path.join(GATE, i, 'open', 'gate.json'), dict({'Need': False}, **self.vouch.get(i, {})))
            self.ask(i)
        self.save()

    def ask(self, i):
        """A new question for this device: each answer counts once."""
        p = self.s['OutsidePassword']
        self.nonces[i] = base64.b64encode(os.urandom(24)).decode()
        _write(os.path.join(GATE, i, 'ask', 'gate.json'), dict({'Need': True, 'Nonce': self.nonces[i]}, **self.vouch.get(i, {}), **({'Salt': p['Salt'], 'Iterations': p['Iterations']} if p else {})))

    def save(self):
        now = time.time()
        self.sessions = {i: [x for x in v if x['Until'] > now] for i, v in self.sessions.items()}
        _write(SESSIONS, self.sessions)

    def work(self):
        for i in list(self.nonces):
            box = os.path.join(GATE, i, 'ask')
            for name in sorted(os.listdir(box)) if os.path.isdir(box) else []:
                path = os.path.join(box, name)
                try:
                    if name.endswith('.answer.json'):
                        if time.time() - os.path.getmtime(path) > 120:
                            os.remove(path)
                    elif re.fullmatch(r'[0-9a-f]{32}\.json', name):
                        self.one(i, path, name[:32])
                except OSError:
                    pass   # still being written, or held: looked at again

    def one(self, i, path, rid):
        q = {}
        try:
            if os.path.getsize(path) < 10000:
                with open(path, encoding='utf-8') as f:
                    q = json.load(f)
        except ValueError:
            pass
        os.remove(path)
        if not isinstance(q, dict):
            q = {}
        who, now = self.names[i], time.strftime('%H:%M:%S')
        if q.get('End'):   # the device is done: its secret works no more
            h = hashlib.sha256(str(q['End']).encode()).hexdigest()
            self.sessions[i] = [x for x in self.sessions.get(i, []) if x['Hash'] != h]
            self.save()
            return
        tries, p, a = L.tries_file(HOST_DIR, 'gate-' + i), self.s['OutsidePassword'], {'Id': rid, 'Ok': False, 'Again': False, 'Why': ''}
        if not p:
            a['Why'] = 'no internet password is set on the host'
        elif L.recent_tries(tries) >= L.MAX_TRIES:
            a['Why'] = f'too many wrong internet passwords; try again in {L.TRY_MINUTES} minutes'
        elif q.get('Nonce') != self.nonces[i]:   # not a wrong password: another program of this device answered first
            a.update(Again=True, Why='the host asks again')
        else:
            key, nonce = base64.b64decode(p['Hash']), self.nonces[i]
            if hmac.compare_digest(RM.gate_proof(key, 'proof', nonce, rid), str(q.get('Proof') or '')):
                a['Ok'] = True
                self.sessions.setdefault(i, []).append({'Hash': hashlib.sha256(RM.gate_proof(key, 'secret', nonce, rid).encode()).hexdigest(),
                                                        'Until': time.time() + SESSION_HOURS * 3600})
                self.save()
                say(f'  {now}  {who} gave the internet password')
            else:
                C.mkdir(os.path.dirname(tries))
                with open(tries, 'a', encoding='ascii') as f:
                    f.write(f'{time.time():.0f}\n')
                a['Why'] = 'the internet password is not right'
                say(f'  {now}  Refused {who}: a wrong internet password')
            self.ask(i)
        _write(path[:-5] + '.answer.json', a)


# ------------------------------------------------------------------ what devices send
NOTE = '_romtools-arrivals.json'   # what became of the files a device sent, for its next push: kept with the host's settings, and shown to the device among its own files
NOTES = os.path.join(HOST_DIR, 'arrivals-notes')
QUIET = 20                         # seconds without a change before a device's games are added


class Arrivals:
    """Adds the games devices send to the collection, when it is missing them, as any build would (take-in, in a process of
    its own). A device's games are first moved aside, so it can go on sending meanwhile."""
    def __init__(self, root, arrivals, switches):
        self.root, self.box, self.switches = root, arrivals, switches
        self.aside = os.path.join(arrivals, '.adding')
        self.cleaned = 0
        self.seen, self.looked, self.thread, self.proc, self.stopping = {}, 0, None, None, False
        self.quiet = float(os.environ.get('ROM_HOST_QUIET') or QUIET)
        for who in os.listdir(self.box) if os.path.isdir(self.box) else []:   # up to 1.22.0 (and the PowerShell host) the notes were among the games
            old = os.path.join(self.box, who, NOTE)
            if os.path.isfile(old):
                try:
                    if not os.path.exists(os.path.join(NOTES, who, NOTE)):
                        C.mkdir(os.path.join(NOTES, who))
                        shutil.copyfile(old, os.path.join(NOTES, who, NOTE))
                    os.remove(old)
                except OSError:
                    pass

    def accept(self, s):
        """What is taken from now on. When that is not what it was, files rejected before may be sent again."""
        self.how = s['Accept']
        now = [self.how, C.O.region_order, self.switches if self.how['MyRules'] else []]
        path = os.path.join(HOST_DIR, 'arrivals-rules.json')
        try:
            with open(path, encoding='utf-8') as f:
                if json.load(f) == now:
                    return
        except (OSError, ValueError):
            pass
        for who in os.listdir(NOTES) if os.path.isdir(NOTES) else []:
            n = self.note(who)
            if n:
                self.save_note(who, {k: x for k, x in n.items() if x.get('Result') not in ('Rejected', 'Left out')})
        _write(path, now)

    def note(self, who):
        try:
            with open(os.path.join(NOTES, who, NOTE), encoding='utf-8') as f:
                n = json.load(f)
            return n if isinstance(n, dict) else {}
        except (OSError, ValueError):
            return {}

    def save_note(self, who, n):
        C.mkdir(os.path.join(NOTES, who))
        _write(os.path.join(NOTES, who, NOTE), n)

    def write_note(self, who, rows):
        n = self.note(who)
        n.update({r['File']: {'Size': r['Size'], 'Result': r['Result'], 'As': r['As'], 'Why': r['Why']} for r in rows})
        self.save_note(who, n)

    def work(self):
        if (self.thread and self.thread.is_alive()) or time.time() - self.looked < 2 or self.stopping:
            return
        self.looked = time.time()
        left = sorted(os.listdir(self.aside)) if os.path.isdir(self.aside) else []
        if left:   # moved aside before the host was stopped
            return self.start(left[0])
        for who in sorted(os.listdir(self.box)) if os.path.isdir(self.box) else []:
            d = os.path.join(self.box, who)
            if who.startswith('.') or not os.path.isdir(d):
                continue
            files = TI.files_in(d)
            half = any(f.endswith('.partial') for _, _, fs in os.walk(d) for f in fs)
            note = self.note(who)
            hour = time.strftime('%Y%m%d%H')   # (one that could not be added yet is tried again every hour)
            new = {f: s for f, s in files.items() if not (note.get(f, {}).get('Size') == s and (note[f].get('Result') == 'Left out' or
                                                          note[f].get('Result') == 'Waiting' and note[f].get('Tried', hour) == hour))}
            state = (tuple(sorted(files.items())), half)
            if self.seen.get(who, (None, 0))[0] != state:
                self.seen[who] = (state, time.time())
            if new and not half and time.time() - self.seen[who][1] >= self.quiet:
                side = os.path.join(self.aside, who)
                self.write_note(who, [{'File': f, 'Size': s, 'Result': 'Adding', 'As': '', 'Why': ''} for f, s in new.items()])
                for f in new:
                    dst = os.path.join(side, *f.split('/'))
                    C.mkdir(os.path.dirname(dst))
                    try:
                        os.replace(os.path.join(d, *f.split('/')), dst)
                    except OSError:
                        pass   # (being written again: next time)
                return self.start(who)

    def start(self, who):
        self.thread = threading.Thread(target=self.add, args=(who,), daemon=True)
        self.thread.start()

    def add(self, who):
        side, now = os.path.join(self.aside, who), lambda: time.strftime('%H:%M:%S')
        results = os.path.join(HOST_DIR, 'arrivals-result.json')
        if os.path.exists(results):
            os.remove(results)
        files = TI.files_in(side)
        games = [f for f in files if TI.ART not in f.lower() and not TI.SIDE.search(f)]
        if games:
            say(f'  {now()}  Adding what {who} sent: {C.many(len(games), "game file", sep="")}...')
        rows, tail = [], []
        if files:
            env = dict(os.environ, PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), PYTHONUNBUFFERED='1', PYTHONIOENCODING='utf-8',
                       ROM_REWIND_TITLE=f'Games sent by {who}')
            self.proc = subprocess.Popen([sys.executable, '-m', 'romtools', 'take-in', '--box', side, '--results', results, '--target', self.root] +
                                         ([] if self.how['MyRules'] else ['--everything']) + ([] if self.how['AnyRegion'] else ['--only-regions']) +
                                         (['--other-versions'] if self.how['OtherVersions'] else []) + self.switches,
                                         env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace',
                                         **({'creationflags': 0x08000000} if C.IS_WINDOWS else {}))
            for line in self.proc.stdout:
                tail = (tail + [line.rstrip()])[-200:]
            code = self.proc.wait()
            if self.stopping:
                return   # (carried on at the next start)
            try:
                with open(results, encoding='utf-8') as f:
                    rows = json.load(f)
            except (OSError, ValueError):
                why = next((x for x in reversed(tail) if x.strip() and not x.startswith('The full log')), f'exit code {code}')
                say(f'  {now()}  Could not add what {who} sent: {why.strip()}')
                rows = [{'File': f, 'Size': s, 'Result': 'Waiting', 'As': '', 'Why': 'adding it failed'} for f, s in files.items()]
        for f in TI.files_in(side):   # what was not added goes back where it was, unless a newer one was sent meanwhile
            dst = os.path.join(self.box, who, *f.split('/'))
            C.mkdir(os.path.dirname(dst))
            if os.path.exists(dst):
                os.remove(os.path.join(side, *f.split('/')))
            else:
                os.replace(os.path.join(side, *f.split('/')), dst)
        shutil.rmtree(side, ignore_errors=True)
        self.write_note(who, rows)
        n = self.note(who)
        for r in rows:
            if r['Result'] == 'Waiting':
                n[r['File']]['Tried'] = time.strftime('%Y%m%d%H')
        self.save_note(who, n)
        shown = [r for r in rows if TI.ART not in r['File'].lower() and not TI.SIDE.search(r['File'])]
        for r in shown:
            if r['Result'] == 'Added':
                say(f"    Added {r['As']}")
        for what, text in (('Rejected', 'Rejected'), ('Left out', 'Left in the arrivals folder'), ('Waiting', 'Waiting in the arrivals folder')):
            for r in shown:
                if r['Result'] == what:
                    say(f"    {text} ({r['Why']}): {r['File']}")
        if shown:
            count = lambda w: sum(1 for r in shown if r['Result'] == w)
            say(f"  {now()}  From {who}: {count('Added')} added, {count('Have')} already in the collection"
                + (f", {count('Rejected')} rejected" if count('Rejected') else '')
                + (f", {count('Left out') + count('Waiting')} left there" if count('Left out') + count('Waiting') else '') + '.')

    def tidy(self, age):
        """Takes away the empty folders games leave behind, and the arrivals folder itself with the last of them: it is made when a
        device sends something. Only folders unchanged for so many seconds (a device may be about to put a game in a new one), and
        rmdir never takes one that holds anything."""
        for base, _, _ in os.walk(self.box, topdown=False):
            try:
                if not age or time.time() - os.path.getmtime(base) >= age:
                    os.rmdir(base)
            except OSError:
                pass

    def clean(self):
        """Every half minute, when nothing is being added."""
        if not (self.thread and self.thread.is_alive()) and time.time() - self.cleaned >= min(30, self.quiet):
            self.cleaned = time.time()
            self.tidy(max(60, self.quiet) if self.quiet >= QUIET else self.quiet * 2)

    def stop(self):
        """The host is ending: a game being added gets a moment to finish; the rest carries on at the next start."""
        t = self.thread
        if t and t.is_alive():
            say('  Finishing the games being added...')
            t.join(60)
            self.stopping = True
            if t.is_alive() and self.proc and self.proc.poll() is None:
                self.proc.terminate()
                t.join(10)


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
            if m and not re.fullmatch(r'([0-9a-f]{32}(\.(invite|answer|cancel|link|unlink))?|me|bye|knock)\.json', m.group(1)):   # (a delete or pairing request is reported when it is dealt with)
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


def start(port=None, stdin_guard=False, switches=()):
    rclone = os.path.abspath(RM.need_rclone())
    root = C.CURATED_ROOT
    if not root or not os.path.isdir(root):
        raise SystemExit('No collection to host: choose the folder of your collection first (the window, --target or ROM_TARGET).')
    s = read_settings()
    port = port or s['Port']
    if not 1 <= port <= 65535:
        raise SystemExit('The port is a number from 1 to 65535.')
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as t:
        if t.connect_ex(('127.0.0.1', port)) == 0:
            raise SystemExit(f'Port {port} is already in use: is a host running already? Otherwise pick another with --port.')
    if port != s['Port'] or not os.path.exists(SETTINGS):   # (the login check reads the settings, so they must be there)
        s = dict(read_settings(), Port=port)   # (read again: looking at the port takes seconds, and something may have been set meanwhile)
        _write(SETTINGS, s)
    key = server_key()
    arrivals = beside(root, 'arrivals')   # (made when a device sends something)
    deletes = Deletes(os.path.abspath(root))
    deletes.renew(s)
    gate = Gate()
    gate.renew(s)
    from .board import Board
    board = Board()
    adder = Arrivals(os.path.abspath(root), arrivals, list(switches))
    adder.accept(s)
    pair_close()
    kicks = {}
    if os.path.exists(KICKED):
        os.remove(KICKED)
    for f in os.listdir(os.path.join(HOST_DIR, 'tries')) if os.path.isdir(os.path.join(HOST_DIR, 'tries')) else []:   # (addresses that tried long ago)
        try:
            if time.time() - os.path.getmtime(os.path.join(HOST_DIR, 'tries', f)) > 86400:
                os.remove(os.path.join(HOST_DIR, 'tries', f))
        except OSError:
            pass
    logins = Logins()
    home_gateways = gateways()
    from .link import Links
    from .vouch import Invites
    invites = Invites(s, home_gateways)
    links = Links(s)
    _write(RUN_FILE, {'Collection': os.path.abspath(root), 'Arrivals': arrivals, 'Gateways': home_gateways, 'Port': port})
    ended = threading.Event()
    if stdin_guard:   # started by the window: stops when the window goes away, however it goes
        threading.Thread(target=lambda: (C.wait_for_end(), ended.set()), daemon=True).start()
    if threading.current_thread() is threading.main_thread():   # stopped as a service (systemd, launchd): in good order too
        import signal
        signal.signal(signal.SIGTERM, lambda *_: ended.set())
    p, code, stamp, opened = None, 0, os.path.getmtime(SETTINGS), None

    def router(s, now):
        """Opens the port on the router, or closes it, as the settings say."""
        want = s['OpenPort'] and open_port_ok(s)
        if want and not now:
            return N.Port(HOST_DIR, port, say).start()
        if not want and (now or N.read(HOST_DIR).get('Open')):
            now.stop() if now else N.Port(HOST_DIR, port, say).close()
            return None
        return now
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
        from .badges import earn
        earn('host')
        say(f"  Address: {' or '.join(addresses()) or socket.gethostname()}, port {port}")
        say(f'  Fingerprint: {RM.fingerprint(key)}')
        say(f"  Home password: {'on, for your own network only' if s['HomePassword'] else 'not set'}. Devices with a key: {len(s['Devices'])}.")
        say(f'  From outside your network: {outside_text(s)}.')
        if not s['HomePassword'] and not s['Devices']:
            say('  Nobody can log in yet: pair a device, set a home password, or add a device with its key.')
        say('  All pushes are refused: devices can copy games from here, and send or delete nothing.' if s['NoPushes'] else
            f"  Games devices send are added when the collection is missing them: {accept_text(s, C.O.region_order)}. They arrive in {arrivals}")
        say('  Nobody can change your games. ' + ('Nobody can delete them.' if s['NoPushes'] else f'Deletes need the delete password, and go to {deletes.trash}' if s['DeletePassword'] else 'Nobody can delete them (no delete password is set).') + ('' if stdin_guard else '\n  Stop: Ctrl+C.'))
        opened = router(s, opened)
        beat = time.time()
        while p.poll() is None and not ended.wait(0.5):
            for line in logins.new():
                say(line)
            deletes.work()
            gate.work()
            if not s['NoPushes']:   # (what came before pushes were refused waits)
                adder.work()
            adder.clean()
            board.work()
            invites.work()
            links.work()
            asks = pair_look(home_gateways)
            if asks:
                say(f"  {time.strftime('%H:%M:%S')}  {asks}")
            out = {k: x for k, x in _read(KICKED).items() if kicks.get(k) != x} if os.path.exists(KICKED) else {}
            if out:
                kicks.update(out)
                for who in out:
                    say(f"  {time.strftime('%H:%M:%S')}  Kicked {who}: disconnected, and turned away until {time.strftime('%H:%M', time.localtime(out[who]))}. The others connect again by themselves.")
                    board.gone(L.safe_name(who))
                _stop(p)   # (all connections go through one program: it starts again right away)
                p = _serve(rclone, port)
            if time.time() - beat >= 10:
                beat = time.time()
                os.utime(RUN_FILE)
            try:
                now = os.path.getmtime(SETTINGS)
            except OSError:
                now = stamp
            if now != stamp:
                stamp, was, s = now, s, read_settings()
                if s['Accept'] != was['Accept']:
                    say(f'  Devices may now send: {accept_text(s, C.O.region_order)}.')
                    adder.accept(s)
                    write_about(s, deletes.nonce)
                opened = router(s, opened)
                if s['Name'] != was['Name']:
                    say(f'  This computer is called {C.own_name()} from now on.')
                    write_about(s, deletes.nonce)
                if dict(s, Accept=0, OpenPort=0, Name='') != dict(was, Accept=0, OpenPort=0, Name=''):
                    if s['NoPushes'] != was['NoPushes']:
                        say('  All pushes are refused from now on.' if s['NoPushes'] else f'  Devices may push again: {accept_text(s, C.O.region_order)}.')
                    say('  Who may log in has changed: closing the open connections.')
                    _stop(p)
                    deletes.renew(s)
                    gate.renew(s, was)
                    invites.renew(s)
                    links.renew(s)
                    if outside_text(s) != outside_text(was):
                        say(f'  From outside your network now: {outside_text(s)}.')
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
        if opened:
            opened.stop()
        if os.path.exists(SESSIONS):
            os.remove(SESSIONS)
        adder.stop()
        if not (adder.thread and adder.thread.is_alive()):
            adder.tidy(0)
        pair_close()
        if p:
            say('Hosting stopped.')
    return code


# ------------------------------------------------------------------ without a window, from the moment the computer starts
def service_text(target):
    """What starts the host with this computer, ready to install, with the paths filled in. It changes nothing itself."""
    main = os.path.join(C.TOOLS_DIR, 'python', 'romtools.py')
    target, own = os.path.abspath(target), os.environ.get('ROM_USER_DIR', '').strip()
    me = getpass.getuser()
    if C.IS_WINDOWS:
        q = lambda x: "'" + x.replace("'", "''") + "'"
        exe = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
        args = f'"{main}" host start --target "{target}"'
        return f'''In PowerShell as administrator, paste:

$a = New-ScheduledTaskAction -Execute {q(exe)} -Argument {q(args)}
$t = New-ScheduledTaskTrigger -AtStartup
$p = New-ScheduledTaskPrincipal -UserId {q((os.environ.get('USERDOMAIN') or platform.node()) + chr(92) + me)} -LogonType S4U
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit 0
Register-ScheduledTask -TaskName 'romtools host' -Action $a -Trigger $t -Principal $p -Settings $s

Start it now:   Start-ScheduledTask -TaskName 'romtools host'
Stop it:        Stop-ScheduledTask -TaskName 'romtools host'
Take it away:   Unregister-ScheduledTask -TaskName 'romtools host'

It runs without anyone logged in. The collection must be on a drive of this computer: a network drive is not there then.
Allow it through the firewall once (no question comes up without a window):
New-NetFirewallRule -DisplayName 'romtools host' -Direction Inbound -Protocol TCP -LocalPort {read_settings()['Port']} -Action Allow''' + (
            '\n\nROM_USER_DIR is set here: set it for the whole account too, or the task uses other settings.' if own else '')
    if sys.platform == 'darwin':
        from xml.sax.saxutils import escape
        env = {'PYTHONUNBUFFERED': '1', **({'ROM_USER_DIR': own} if own else {})}
        path = '/Library/LaunchDaemons/romtools.host.plist'
        return f'''Save this as {path} (with sudo):

<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>romtools.host</string>
  <key>UserName</key><string>{escape(me)}</string>
  <key>ProgramArguments</key><array>
''' + ''.join(f'    <string>{escape(x)}</string>\n' for x in (sys.executable, main, 'host', 'start', '--target', target)) + '''  </array>
  <key>EnvironmentVariables</key><dict>''' + ''.join(f'<key>{k}</key><string>{escape(v)}</string>' for k, v in env.items()) + f'''</dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
</dict></plist>

Start it now:   sudo launchctl bootstrap system {path}
Stop it:        sudo launchctl bootout system/romtools.host'''
    q = lambda x: '"' + x.replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%').replace('$', '$$') + '"'
    unit = '/etc/systemd/system/romtools-host.service'
    return f'''Save this as {unit} (with sudo):

[Unit]
Description=ROM tools host
Wants=network-online.target
After=network-online.target

[Service]
User={me}
Environment=PYTHONUNBUFFERED=1''' + (f'\nEnvironment={q("ROM_USER_DIR=" + own).replace("$$", "$")}' if own else '') + f'''
ExecStart={q(sys.executable)} {q(main)} host start --target {q(target)}
KillMode=mixed
TimeoutStopSec=60
Restart=on-failure
RestartSec=30

[Install]
WantedBy=multi-user.target

Start it now, and with the computer:   sudo systemctl daemon-reload && sudo systemctl enable --now romtools-host
What it says:                          journalctl -u romtools-host -f
Stop it:                               sudo systemctl disable --now romtools-host'''


# ------------------------------------------------------------------ command line
def add_parser(sub):
    p = sub.add_parser('host', help='Host your own collection for your own devices, over SFTP: read only, with an arrivals folder.',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['start', 'name', 'password', 'delete-password', 'internet-password', 'internet', 'service', 'add-key', 'pair', 'approve', 'deny', 'list', 'revoke', 'kick', 'pull-only', 'vouch', 'add-servers', 'message', 'accept'])
    p.add_argument('--vouched', action='store_true', help='revoke: the devices it vouched for too.')
    for flag, text in (('any-region', 'take games of regions that are not in the region order too'),
                       ('other-versions', 'keep other versions of a game the collection has too'),
                       ('my-rules', "apply this computer's other rules to what devices send")):
        p.add_argument('--' + flag, choices=['on', 'off'], help=f'accept: {text}.')
    p.add_argument('--pushes', choices=['on', 'off'], help='accept: off refuses every push; devices can then only copy from here (default: on).')
    p.add_argument('--text', help='message: what to say.')
    p.add_argument('--log', default='', metavar='FILE', help='message: sends the log of a run too: "last" for the newest, or a .log file.')
    p.add_argument('--to', default='', metavar='DEVICE', help='message: only for this device (default: all of them).')
    p.add_argument('name', nargs='?', help='name: how this computer is called on message boards and when it pairs. Else the device (for add-key, revoke, kick, pull-only and vouch; approve: another name than its own).')
    p.add_argument('key', nargs='?', help='add-key: its public key line in quotes, or its .pub file.')
    p.add_argument('--remove', action='store_true', help='password, delete-password, internet-password, name: forget it. pull-only: let the device push again. vouch: it may not vouch any more. add-servers: it may not link this host any more.')
    p.add_argument('--required', choices=['on', 'off'], help='internet-password: whether devices outside your network need it besides their key (default: on).')
    p.add_argument('--allow', choices=['on', 'off'], help='internet: whether devices outside your network are let in at all; off: your own network only.')
    p.add_argument('--open', choices=['on', 'off'], help='internet: open the port on your router by itself while hosting (UPnP or NAT-PMP), and close it afterwards.')
    p.add_argument('--look-up', action='store_true', help='internet: also ask a website (api.ipify.org) for your public address.')
    p.add_argument('--port', type=int, help=f'start: the port to listen on (default {PORT}; remembered).')
    p.add_argument('--target', help='start, service: where the collection is (default: the one you chose).')
    p.add_argument('--stdin-guard', action='store_true', help=argparse.SUPPRESS)
    TI.add_rules(p)   # for the missing-games lists, renewed when games are added; what devices send is added whatever they say
    p.add_argument('--no-art', action='store_true', help='start: no cover art for the games devices send.')
    p.set_defaults(func=run)
    return p


def run(a):
    if a.action == 'password':
        return remove_password() if a.remove else password_cmd()
    if a.action == 'delete-password':
        return remove_password('DeletePassword') if a.remove else password_cmd('DeletePassword')
    if a.action == 'internet-password':
        if a.required:
            t = outside_text(set_outside(a.required == 'on'))
            say(t[0].upper() + t[1:] + '.')
            return 0
        return remove_password('OutsidePassword') if a.remove else password_cmd('OutsidePassword')
    if a.action == 'internet':
        return internet_cmd(a.open, a.look_up, a.allow)
    if a.action == 'name':
        say(f'This computer is called: {set_name("" if a.remove else a.name) if a.name or a.remove else C.own_name()}')
        return 0
    if a.action == 'list':
        return show()
    if a.action == 'accept':
        if a.pushes:
            set_no_pushes(a.pushes == 'off')
        new = {k: v and v == 'on' for k, v in (('AnyRegion', a.any_region), ('OtherVersions', a.other_versions), ('MyRules', a.my_rules))}
        say(f'Devices may send: {accept_text(set_accept(**new) if any(v is not None for v in new.values()) else read_settings())}.')
        return 0
    if a.action == 'message':
        from .board import host_message
        return host_message(a.text, a.to, a.log)
    if a.action == 'pair':
        return pair_cmd()
    if a.action in ('approve', 'deny'):
        pair_answer(a.action == 'approve', a.name)
        return 0
    if a.action in ('add-key', 'revoke', 'kick', 'pull-only', 'vouch', 'add-servers') and not a.name:
        raise SystemExit(f"host {a.action} needs the device's name.")
    if a.action == 'add-key':
        return add_device(a.name, a.key)
    if a.action == 'pull-only':
        name = set_pull_only(a.name, not a.remove)
        say(f'{name} may push again.' if a.remove else f'{name} is pull only: it can copy games from here, and send or delete nothing.')
        return 0
    if a.action == 'vouch':
        name = set_may_vouch(a.name, not a.remove)
        say(f'{name} may not vouch for others any more.' if a.remove else f'{name} may vouch for new devices here: it can let them in without anybody at this computer (romtools vouch).')
        return 0
    if a.action == 'add-servers':
        name = set_may_add(a.name, not a.remove)
        say(f'{name} may not add servers here any more. What it added stays.' if a.remove else
            f'{name} may link this host with another one: that one goes on the list of servers here, and may copy from here (romtools vouch link). Nothing is copied by itself.')
        return 0
    if a.action == 'revoke':
        return revoke(a.name, a.vouched)
    if a.action == 'kick':
        say(f'{kick(a.name)} is disconnected, and can connect again in {KICK_MINUTES} minutes. To keep it out: romtools host revoke.')
        return 0
    if a.action == 'service':
        say(service_text(C.require_target(a.target, announce=False)))
        return 0
    if a.target:
        C.require_target(a.target)
    from .update import rule_switches
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    return start(a.port, a.stdin_guard, rule_switches(a, C.apply_region_options(a)) + (['--no-art'] if a.no_art else []))
