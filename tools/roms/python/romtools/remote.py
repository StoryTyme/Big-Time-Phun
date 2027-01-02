"""remote: your own collection on your own server or handheld, over SFTP.

  remote get-rclone   download rclone (rclone.org, checked against its published SHA-256 sums) into your own folder;
                      an rclone already installed (on the PATH) is used as well, and the Windows and Linux packages bring one
  remote add NAME     save a remote: --host, --user, --path (the folder there), and how to log in: --key FILE (an SSH
                      key, recommended), --agent (keys held by ssh-agent) or neither (a password, asked for each run or
                      read from ROM_SFTP_PASSWORD; never saved). --auto-push: offer to push to it after every update run.
                      --only: just these systems. --nickname "Living room NAS": a name to show for it (commands take
                      either). Adding a remote that exists changes it.
  remote list         the saved remotes
  remote remove NAME  forget one
  remote test NAME    connect, show the server's key fingerprint and, once you confirm it (or with --trust), remember
                      it: later connections stop if the server's key ever changes
  remote push NAME    send the collection's games the server doesn't have yet into their system folders; the ones it
                      has are listed as "already on the server" and left as they are. A push never deletes or overwrites
                      anything there: removing games from the server is done on the server itself. --plan lists
                      what it would send. --mirror (run by hand, never saved or automatic): afterwards also delete
                      there the games the collection no longer has, in the systems pushed; it lists them and asks
                      for your mirror password first (or reads ROM_MIRROR_PASSWORD).
                      On a ROM tools host (another computer running "host start") the host's delete password is asked
                      instead (or read from ROM_DELETE_PASSWORD); the host checks it and moves the games to its trash
  remote missing NAME   the games that server doesn't have: what your collection has and it lacks, and what its own
                      missing-games lists say. Written to a CSV file (server-missing in your own folder); --only as in push
  remote pull NAME    fetch the games on that server your collection is missing, as this computer's own rules, regions and
                      exceptions want them, and add them. --plan only lists them. --pick FILE: exactly the games in that
                      file (System/Name.zip, one a line) whatever the rules say; they go on your exceptions
  remote push --all, remote pull --all   every saved server that can be reached, one after the other; one that is off, not set
                      up yet or refuses is skipped, and the others go on. --except NAME leaves one out. No --mirror, no --pick
  remote pull ... --split   (experimental) with any pull: looks which of your other servers have the same games, and fetches
                      different ones from each at the same time. A server that needs a password it wasn't given
                      (ROM_SFTP_PASSWORD_NAME) or is off stays out; on any trouble the pull goes on the usual way
  remote games NAME   every game on that server, with its genre and what your rules say of it, in a CSV file (server-games
                      in your own folder)
  remote connect NAME   stay connected to a ROM tools host (until Ctrl+C): which of your devices are there, and the message
                      board they share; type a line to leave a message
  remote message NAME --text "..."   leave one message on that board
  remote make-key     make an SSH key for your remotes (romtools_ed25519 in your .ssh folder; an existing one is kept)
                      and show how to add it to your server as an authorized key
  remote send-key NAME  add your key to a remote you log into with a password (its ~/.ssh/authorized_keys; an older
                      copy is kept as authorized_keys.romtools-bak), then switch the remote to the key and test it.
                      --key FILE: another key than romtools_ed25519
  remote pair NAME    let this computer into a ROM tools host without copying keys by hand: on the host press Pair a device
                      (or: host pair) and type its one-time code here (or ROM_PAIR_CODE). Sends your public key only;
                      once it is approved there, the remote logs in with your key, from anywhere
  remote mirror-password   set or change the mirror password deletes need (only a salted hash is kept, in
                      mirror-password.json in your own folder; changing it asks for the old one). It guards against deleting
                      by accident from this computer; the server doesn't know it, so it doesn't protect the server

The remotes are kept in remotes.json in your own folder, the servers' keys in known_hosts next to it. These features
are for your own copies only: your server, your handhelds, your other computers.
"""

import argparse
import base64
import getpass
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from . import common as C
from .common import say, warn

REMOTES_FILE = os.path.join(C.USER_DIR, 'remotes.json')
KNOWN_HOSTS = os.path.join(C.USER_DIR, 'known_hosts')
BIN_DIR = os.path.join(C.USER_DIR, 'bin')
MIRROR_PW_FILE = os.path.join(C.USER_DIR, 'mirror-password.json')
PW_ITERATIONS = 200000
BUNDLED = os.path.join(C.TOOLS_DIR, 'runtime', 'rclone')
RCLONE_SITE = 'https://downloads.rclone.org/'
REMOTE_KEYS = ['Name', 'Host', 'Port', 'User', 'Key', 'Agent', 'Path', 'AutoPush', 'Systems', 'ToolsHost', 'Nickname', 'Device', 'AddedBy']   # (Device: a handheld, by the kinds of the Devices tab: handhelds.py)


# ------------------------------------------------------------------ rclone
def rclone_exe():
    """rclone: the copy in your own folder (remote get-rclone), one in tools/roms/bin, the one the Windows and Linux packages bring, else one on
    the PATH. (Your own first: Windows' firewall allows a program by its place, so a host that works keeps the one it has.)"""
    name = 'rclone.exe' if C.IS_WINDOWS else 'rclone'
    for d in (BIN_DIR, os.path.join(C.TOOLS_DIR, 'bin')) + (BUNDLED,):
        p = os.path.join(d, name)
        if os.path.isfile(p) and (d != BUNDLED or os.access(p, os.X_OK)):
            return p
    return shutil.which('rclone')


def brings_rclone():
    """This copy of the tools came with an rclone."""
    p = os.path.join(BUNDLED, 'rclone.exe' if C.IS_WINDOWS else 'rclone')
    return os.path.isfile(p) and os.access(p, os.X_OK)


def need_rclone():
    p = rclone_exe()
    if not p:
        raise SystemExit('rclone is needed for remotes. Get it with: romtools remote get-rclone (or the window\'s "Get rclone" '
                         'button), or install it from https://rclone.org/downloads/')
    return p


def _platform():
    osname = {'Windows': 'windows', 'Darwin': 'osx', 'Linux': 'linux'}.get(platform.system())
    m = platform.machine().lower()
    arch = 'amd64' if m in ('amd64', 'x86_64') else 'arm64' if m in ('arm64', 'aarch64') else 'arm-v7' if m.startswith('armv7') else None
    if not osname or not arch:
        raise SystemExit(f'No rclone build is picked for {platform.system()} {platform.machine()}: install it from https://rclone.org/downloads/')
    return osname, arch


def _get(url, timeout=60):
    req = urllib.request.Request(url, headers={'User-Agent': 'rom-tools/1.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_rclone():
    """Downloads the current rclone for this computer into your own folder, checked against rclone's SHA-256 sums."""
    osname, arch = _platform()
    version = _get(RCLONE_SITE + 'version.txt').decode().split()[-1]   # "rclone v1.76.1"
    if not re.fullmatch(r'v\d+\.\d+\.\d+', version):
        raise SystemExit(f'Unexpected rclone version text: {version!r}')
    zipname = f'rclone-{version}-{osname}-{arch}.zip'
    sums = _get(f'{RCLONE_SITE}{version}/SHA256SUMS').decode('utf-8', 'replace')
    want = next((l.split()[0].lower() for l in sums.splitlines() if l.strip().endswith('  ' + zipname)), None)
    if not want:
        raise SystemExit(f'{zipname} is not in rclone\'s list of checksums; not downloaded.')
    C.mkdir(BIN_DIR)
    tmp = os.path.join(BIN_DIR, zipname + '.part')
    say(f'Downloading rclone {version} ({osname}, {arch}) from rclone.org...')
    C.download(f'{RCLONE_SITE}{version}/{zipname}', tmp, timeout=600)
    h = hashlib.sha256()
    with open(tmp, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    if h.hexdigest() != want:
        os.remove(tmp)
        raise SystemExit(f'The download does not match rclone\'s published checksum (got {h.hexdigest()}, expected {want}); deleted it.')
    exe = 'rclone.exe' if osname == 'windows' else 'rclone'
    to = os.path.join(BIN_DIR, exe)
    with zipfile.ZipFile(tmp) as z:
        entry = next((e for e in z.infolist() if e.filename.split('/')[-1] == exe), None)
        if not entry:
            raise SystemExit(f'No {exe} in {zipname}.')
        with z.open(entry) as src, open(to + '.new', 'wb') as dst:
            shutil.copyfileobj(src, dst)
    os.replace(to + '.new', to)
    os.remove(tmp)
    if not C.IS_WINDOWS:
        os.chmod(to, os.stat(to).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    out = subprocess.run([to, 'version'], capture_output=True, text=True).stdout.splitlines()
    say(f'rclone ready: {to} ({out[0] if out else version}; checksum verified)')
    return 0


# ------------------------------------------------------------------ saved remotes
def read_remotes():
    try:
        with open(REMOTES_FILE, encoding='utf-8-sig') as f:
            return [r for r in json.load(f).get('Remotes', []) if r.get('Name')]
    except (OSError, ValueError):
        return []


def _write_remotes(remotes):
    C.mkdir(os.path.dirname(REMOTES_FILE))
    with open(REMOTES_FILE + '.part', 'w', encoding='utf-8') as f:
        json.dump({'Remotes': remotes}, f, indent=2)
    C.replace(REMOTES_FILE + '.part', REMOTES_FILE)


def get_remote(name):
    n = (name or '').lower()
    r = next((r for r in read_remotes() if r['Name'].lower() == n), None) or next((r for r in read_remotes() if n and (r.get('Nickname') or '').lower() == n), None)
    if not r:
        names = ', '.join(x['Name'] for x in read_remotes()) or 'none yet (romtools remote add)'
        raise SystemExit(f"No remote named '{name}'. Saved: {names}")
    return r


def save_remote(r):
    r = {k: r.get(k) for k in REMOTE_KEYS}
    _write_remotes([x for x in read_remotes() if x['Name'].lower() != r['Name'].lower()] + [r])


def delete_remote(name):
    rest = [x for x in read_remotes() if x['Name'].lower() != name.lower()]
    if len(rest) == len(read_remotes()):
        return False
    _write_remotes(rest)
    return True


VERSIONS_FILE = os.path.join(os.path.dirname(REMOTES_FILE), 'server-versions.json')   # the version each host had when this computer last talked to it


def clean_version(v):
    """A version another computer gave, or ''."""
    return v if isinstance(v, str) and re.fullmatch(r'\d{1,4}(\.\d{1,4}){1,3}', v) else ''


def _versions():
    try:
        with open(VERSIONS_FILE, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _address(r):
    return f"{r.get('Host')}:{r.get('Port') or 22}"


def version_of(r):
    """The version of the ROM tools on a host when this computer last talked to it, or ''."""
    x = _versions().get(r['Name']) if r.get('ToolsHost') else None
    return clean_version(x.get('Version')) if isinstance(x, dict) and x.get('At') == _address(r) else ''


def crown_of(r):
    """The crown of that host when this computer last talked to it: 0 none, 1 a full trophy case, 2 both its pages (board.crown_level)."""
    from .board import crown_level
    x = _versions().get(r['Name']) if r.get('ToolsHost') else None
    return crown_level(x) if isinstance(x, dict) and x.get('At') == _address(r) else 0


def remember_version(r, v, crown=None):
    """crown: which crown it wears (None: it didn't tell)."""
    from .board import wears
    v, had = clean_version(v), crown_of(r)
    crown = had if crown is None else int(crown)
    if v and r.get('ToolsHost') and (version_of(r) != v or had != crown):
        part = f'{VERSIONS_FILE}.{os.getpid()}.part'
        try:
            with open(part, 'w', encoding='utf-8') as f:
                json.dump(dict(_versions(), **{r['Name']: dict({'Version': v, 'At': _address(r)}, **(wears(crown) if crown else {}))}), f, indent=2)
            C.replace(part, VERSIONS_FILE)
        except OSError:
            pass   # (only something to show)


def shown_version(v):
    """A version as it stands after a name: ' v2.2.1', or '' when it isn't known."""
    return '' if not v else f' v{v}' if v[0].isdigit() else f' ({v})'


def title(r):
    """What a remote is called on screen: its nickname, or its name."""
    return r.get('Nickname') or r['Name']


def clean_nickname(nick, name, old=None):
    """A nickname to save (spaces tidied), or raises when another remote goes by it."""
    nick = re.sub(r'\s+', ' ', nick or '').strip()
    if len(nick) > 60 or re.search(r'[\x00-\x1f]', nick):
        raise SystemExit('A nickname has up to 60 characters.')
    for r in read_remotes():
        if r['Name'].lower() not in (name.lower(), (old or '').lower()):
            if nick and nick.lower() in (r['Name'].lower(), (r.get('Nickname') or '').lower()):
                raise SystemExit(f"Another remote is called {nick} already ({describe(r)}).")
            if name.lower() == (r.get('Nickname') or '').lower():
                raise SystemExit(f"Another remote has the nickname {name} already ({describe(r)}).")
    return nick


def login_kind(r):
    return 'key ' + r['Key'] if r.get('Key') else 'ssh-agent' if r.get('Agent') else 'password'


RESULTS = {}   # {name: how the last push or pull went}, for the summary of --all


def finished(r, what, text):
    RESULTS[r['Name']] = text
    if what.startswith('Push'):
        from .rollup import note
        note('sent', Text=f'{title(r)}: {text}')
    say(f'{what} {title(r)} done: {text}')


SMALL = 16 * 1024 ** 2   # files up to this size: mostly waiting for the line and for virus scanners, so a ROM tools host sends and takes MANY at once
MANY = 16


def small_there(r, path):
    try:
        return bool(r.get('ToolsHost')) and os.path.getsize(path) <= SMALL
    except OSError:
        return False


def describe(r):
    """All about a saved server in one line, for the log and the command line. (Whether it hosts right now isn't looked at.)"""
    systems = ', '.join(r.get('Systems') or []) or 'all systems'
    called = f"{r['Nickname']} ({r['Name']})" if r.get('Nickname') else r['Name']
    if r.get('ToolsHost'):
        return (f"{called}{shown_version(version_of(r))} (runs these tools): {r['Host']}:{r.get('Port') or 22} ({login_kind(r)}; {systems}" + ('; auto-push' if r.get('AutoPush') else '') + ')')
    return (f"{called}: {r['User']}@{r['Host']}:{r.get('Port') or 22} {r.get('Path') or '.'} ({login_kind(r)}; {systems}"
            + ('; auto-push' if r.get('AutoPush') else '') + ')')


def address(r):
    return f"{r['Host']}:{r.get('Port') or 22}" if r.get('ToolsHost') else f"{r['User']}@{r['Host']}:{r.get('Port') or 22}"


def details(r):
    """[(what, its value)] of a saved server: what the Servers tab shows when it is folded open."""
    out = [('Address', address(r))]
    if r.get('Nickname'):
        out.append(('Saved as', r['Name']))
    if not r.get('ToolsHost'):
        out.append(('Folder', r.get('Path') or '.'))
    out += [('Login', login_kind(r)), ('Systems', ', '.join(r.get('Systems') or []) or 'all systems')]
    return out + ([('Auto-push', 'on')] if r.get('AutoPush') else []) + ([('Added by', r['AddedBy'])] if r.get('AddedBy') else [])


given = {}          # a remote's name in small letters -> its internet password: the window's own, in memory only
in_window = False   # (this program is the window: nothing is asked at the terminal it was started from)


def can_ask():
    """Someone at a terminal to answer (not the window, a pipe or ROM_NO_PROMPT; Windows' password prompt reads the
    console itself, so a redirected input alone doesn't stop it)."""
    try:
        return not in_window and not os.environ.get('ROM_NO_PROMPT') and sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


# ------------------------------------------------------------------ an SSH key of your own
KEY_NAME = 'romtools_ed25519'

KEY_GUIDE = r"""An SSH key logs you in without typing a password, from anywhere.

1. Make a key on this computer (once): "Make a key for me" (romtools make-key) makes {key}
   and {key}.pub. Or make one yourself: ssh-keygen -t ed25519
   The file without .pub is your private key: it stays on this computer, never give it to anyone.

2. Add the public key (the .pub file, one line) to the server, for the user you log in as:
   - Easiest, for a remote you can log into with its password: "Send my key to a server..."
     (romtools remote send-key NAME) adds it for you, limited to file transfer, then switches the remote
     to the key. Advanced: read the safety notes first.
   - Linux, a NAS, macOS, or a handheld with SSH turned on (muOS, Knulli, ROCKNIX, Batocera...):
     from macOS or Linux:   ssh-copy-id -i {key}.pub USER@SERVER
     from Windows (PowerShell):
       type "{key}.pub" | ssh USER@SERVER "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
     or paste the line yourself at the end of ~/.ssh/authorized_keys on the server.
     A NAS may need its SSH service (and user home folders) turned on first, in its settings.
     Advised: put this and a space in front of the key's line there, so the key can only transfer files:
       restrict,command="internal-sftp"        (or, to only read:  restrict,command="internal-sftp -R")
   - A Windows PC running OpenSSH Server: paste the line into C:\Users\USER\.ssh\authorized_keys.
     If that user is an administrator, Windows reads C:\ProgramData\ssh\administrators_authorized_keys
     instead; after pasting it there, run (as administrator):
       icacls C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"

3. In the remote, log in with "SSH key file" and pick {key} (the file without .pub), then Test."""


def key_file():
    return os.path.join(os.path.expanduser('~'), '.ssh', KEY_NAME)


def _ssh_tool(name):
    exe = shutil.which(name)
    if not exe and C.IS_WINDOWS:
        p = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'OpenSSH', name + '.exe')
        exe = p if os.path.exists(p) else None
    return exe


def make_key():
    """Makes ~/.ssh/romtools_ed25519 (no passphrase, so pushes can run unattended) unless it exists. Returns (path, made)."""
    key = key_file()
    if os.path.isfile(key) and os.path.isfile(key + '.pub'):
        return key, False
    exe = _ssh_tool('ssh-keygen')
    if not exe:
        raise SystemExit("ssh-keygen (part of OpenSSH) is needed to make a key. Windows: Settings > System > Optional features > "
                         "OpenSSH Client; Linux: install openssh-client.")
    C.mkdir(os.path.dirname(key))
    if os.path.exists(key):
        raise SystemExit(f'{key} exists without its .pub file; not overwritten. Move it away, or pick it as your key.')
    res = subprocess.run([exe, '-t', 'ed25519', '-f', key, '-N', '', '-C', 'romtools'], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if res.returncode or not os.path.isfile(key + '.pub'):
        raise SystemExit(f"ssh-keygen could not make the key: {(res.stderr or res.stdout).strip()}")
    return key, True


def public_key(key):
    try:
        with open(key + '.pub', encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


def _last_error(text):
    """rclone's last message, without its date and level."""
    lines = [l for l in (text or '').strip().splitlines() if l.strip()]
    return re.sub(r'^\d{4}/\d\d/\d\d \d\d:\d\d:\d\d [A-Z]+ *: *', '', lines[-1]) if lines else 'no message'


# What a key sent by the tools may do on the server, as options in its authorized_keys: [pull only, pull and push]. "restrict" turns off
# tunnels, terminals and forwarding (OpenSSH 7.2 and newer), and the command takes the place of whatever is asked for.
KEY_LIMITS = ['restrict,command="internal-sftp -R"', 'restrict,command="internal-sftp"']

KEY_NOTE = r"""Sending your key: advanced, use with care

It adds this computer's key to the account you log into on a server, so no password is needed any more. It is meant for a NAS, a Linux
server or a handheld. For a computer that hosts with these tools, use Pair instead: a paired client only ever reaches the games.

Nobody is asked on the server: the account's password is the approval, and the key works right away. (With Pair, you approve or deny it
on the host.)

What the tools do for you:
- The key is limited to file transfer: no command line, no programs, no tunnels to other computers.
- It is pull only unless you choose otherwise: the server then refuses every change made with it.
- If the server can't limit a key this way, the key is taken out again.

What that can't do:
- The key can read every file that account can read, not only your games.
- With pull and push it can also change or delete those files, even the one that holds its limits. Somebody with a copy of the key
  could lift them.
- The key has no passphrase: whoever copies the file romtools_ed25519 from this computer can use it.

To be safe:
- Use an account on the server that is only for this and only reaches the games folder; never an administrator.
- Choose pull only when you don't push to that server.
- A server you can reach from the internet should turn down passwords and take only keys. Send my key can't get in there then: send it
  from your home network if passwords still work there, or add the key by hand (Key help shows how).
- Changing the account's password does not stop a key. After a leaked password, also delete the keys you don't know from
  .ssh/authorized_keys there.
- Lost or sold this computer? On the server, delete its line from .ssh/authorized_keys. It ends with "romtools:", the remote's name and
  this computer's name.
- A key sent with version 1.22.0 or older has no limits. Send it again to replace it with a limited one.
"""


def sent_key(r, key=None):
    """Whether this remote logs in with the key the tools send (this one, or the one they made)."""
    same = lambda p: os.path.normcase(os.path.abspath(os.path.expanduser(p)))
    return bool(r.get('Key')) and not r.get('ToolsHost') and same(r['Key']) == same(key or key_file())


def _key_line(key, r, push=False):
    """The line for the server's authorized_keys, and the key in it: only file transfer (and only reading, unless push), labelled
    romtools: <remote name> from <this computer>, <date>."""
    import datetime
    import platform as _pf
    parts = public_key(key).split()
    if len(parts) < 2:
        raise SystemExit(f'No public key at {key}.pub: make one first (romtools remote make-key).')
    label = f"romtools: {r['Name']} from {_pf.node() or 'this computer'}, {datetime.date.today().isoformat()}"
    label = re.sub(r'[\r\n]', ' ', label)
    return f'{KEY_LIMITS[bool(push)]} {parts[0]} {parts[1]} {label}', parts[1]


def _with_key(old, line, blob):
    """authorized_keys with this line in it. A line this key already has is replaced when it has no limits, or the tools' own; one with
    other limits (yours) stays. Returns (text, what happened: 'added', 'replaced', 'same' or 'yours')."""
    out, done = [], ''
    limits = line[:line.index(' ssh-') if ' ssh-' in line else line.index(blob)].strip()
    for l in old.splitlines():
        m = None if l.lstrip().startswith('#') else re.search(r'(?:^|\s)\S+\s+' + re.escape(blob) + r'(?=\s|$)', l)
        if not m:
            out.append(l)
            continue
        has = l[:m.start()].strip()
        if has and has not in KEY_LIMITS:
            return old, 'yours'
        if not done:   # sshd goes by the first line that has the key; a second one is dropped
            done = 'same' if has == limits else 'replaced'
            out.append(l if done == 'same' else line)
    if not done:
        out.append(line)
    text = '\n'.join(out) + '\n'
    return (old, done) if text.splitlines() == old.splitlines() else (text, done or 'added')


def send_key(r, key=None, push=False):
    """Adds your public key, limited to file transfer (and to reading, unless push), to the authorized_keys of a remote you log into
    with a password, then moves the remote to the key and tests it. Sent again, it replaces the line. The server account is the one
    you already log into, so no other approval is needed."""
    if r.get('ToolsHost'):
        raise SystemExit(f"A ROM tools host lets keys in on its own side: pair with it instead (romtools remote pair {r['Name']}).")
    rclone = need_rclone()
    key = os.path.abspath(os.path.expanduser(key)) if key else key_file()
    line, blob = _key_line(key, r, push)
    if r.get('Agent') or r.get('Key') and not sent_key(r, key):
        raise SystemExit(f"{r['Name']} logs in with {login_kind(r)} already; send-key is for remotes that use a password.")
    say(KEY_NOTE.strip() + '\n')
    say(f"Sending your key to {describe(r)}")
    say(f'  Key: {key} ({fingerprint(blob)})')
    say('  It may: ' + ('pull and push (read and change files)' if push else 'pull only (read files); for pushing too: --allow-push'))
    if not known_keys(r):
        raise SystemExit(f"The server's key is not trusted yet: run romtools remote test {r['Name']} first (or the window's Test button).")
    if not trust(r, accept=False):
        return 1
    env = rclone_env(dict(r, Key='', Agent=False), rclone)   # always with the password: a pull only key couldn't change its own line
    ak = ':sftp:.ssh/authorized_keys'
    res = subprocess.run([rclone, 'cat', ak] + NO_CONFIG, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if res.returncode:
        text = (res.stderr or '').lower()
        if not ('not found' in text or 'does not exist' in text or "doesn't exist" in text):
            hint = next((h for pat, h in HINTS if re.search(pat, text)), None)
            warn(f"Could not read .ssh/authorized_keys there: {_last_error(res.stderr)}" + (f' {hint}' if hint else ''))
            return 1
        old = ''
    else:
        old = res.stdout

    def put(target, text):
        p = subprocess.run([rclone, 'rcat', target] + NO_CONFIG, env=env, input=text, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if p.returncode:
            hint = next((h for pat, h in HINTS if re.search(pat, (p.stderr or '').lower())), None)
            raise SystemExit(f"Could not write {target.split(':', 2)[-1]} there: {_last_error(p.stderr)}" + (f' {hint}' if hint else ''))

    new, how = _with_key(old, line, blob)
    if how == 'yours':
        say('  Your key is in .ssh/authorized_keys there with limits of your own; left as it is.')
    elif new == old:
        say('  Your key is in .ssh/authorized_keys there already, with these limits.')
    else:
        if old.strip():
            put(ak + '.romtools-bak', old)
            say('  Kept the old file as .ssh/authorized_keys.romtools-bak')
        else:
            subprocess.run([rclone, 'mkdir', ':sftp:.ssh'] + NO_CONFIG, env=env, capture_output=True)
        put(ak, new)
        say(f"  {'Added to' if how == 'added' else 'Replaced its line in'} .ssh/authorized_keys there: {line.split(blob, 1)[1].strip()}")
    # now log in with the key
    keyed = dict(r, Key=key, Agent=False)
    say('  Logging in with the key...')
    env2 = rclone_env(keyed, rclone)
    t = subprocess.run([rclone, 'lsf', remote_path(keyed), '--max-depth', '1', '--dirs-only'] + NO_CONFIG, env=env2, capture_output=True, text=True, encoding='utf-8', errors='replace')
    text = (t.stderr or '').lower()
    if t.returncode and not ('directory not found' in text or 'file does not exist' in text):
        why = f"Logging in with the key failed ({_last_error(t.stderr)})"
        if new != old:   # never left there without use, and never without its limits
            try:
                if old:
                    put(ak, old)
                elif subprocess.run([rclone, 'deletefile', ak] + NO_CONFIG, env=env, capture_output=True).returncode:
                    raise SystemExit('Could not delete .ssh/authorized_keys there.')
                why += '; .ssh/authorized_keys there is as it was before'
            except SystemExit as e:
                why += f'. {e} Take the line that ends with "{line.split(blob, 1)[1].strip()}" out of it yourself'
        warn(f"{why}. {title(r)} still logs in with {login_kind(r)}. The server may be too old for a key limited to file transfer (it "
             "needs OpenSSH 7.2 or newer; some handhelds use another program), or it may not read ~/.ssh/authorized_keys (a Windows "
             "administrator account uses C:\\ProgramData\\ssh\\administrators_authorized_keys: see romtools remote make-key).")
        return 1
    if not push and how != 'yours' and keyed.get('AutoPush'):
        keyed['AutoPush'] = False
        say('  Its auto-push is off now: this key can only pull.')
    save_remote(keyed)
    say(f"  It works: {title(r)} now logs in with your key (no password needed any more).")
    return 0


def pair(r, accept=None):
    """Asks a ROM tools host to let this computer in with its key: a one-time code opens the request, a yes there grants it."""
    import time
    if not r.get('ToolsHost'):
        raise SystemExit(f"{title(r)} is not a ROM tools host. For another server, send your key: romtools remote send-key {r['Name']}")
    rclone = need_rclone()
    say(f'Pairing with {describe(r)}')
    if not trust(r, accept):
        return 1
    key = os.path.expanduser(r['Key']) if r.get('Key') else make_key()[0]
    parts = public_key(key).split()
    if len(parts) < 2:
        raise SystemExit(f'No public key at {key}.pub: make one first (romtools remote make-key).')
    code = os.environ.get('ROM_PAIR_CODE')
    if not code and can_ask():
        try:
            code = input('  The code the host shows (Pair a device): ')
        except EOFError:
            code = ''
    code = re.sub(r'[^A-Z0-9]', '', (code or '').upper())
    if not code:
        raise SystemExit('No pairing code was given: press Pair a device on the host, and type its code here (or set ROM_PAIR_CODE).')
    from . import vouch
    if vouch.is_code(code):
        raise SystemExit(f"That code is from Vouch. Use it so: romtools vouch use {r['Host']}:{r.get('Port') or 22} {code}")
    asker = rclone_env(dict(r, Key='', Agent=False, User='pair'), rclone, code)
    rid = os.urandom(16).hex()
    me = C.own_name()
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump({'Id': rid, 'Name': me, 'Computer': me, 'Key': f'{parts[0]} {parts[1]}'}, f)
    try:
        res = subprocess.run([rclone, 'copyto', f.name, f':sftp:{rid}.json', '--retries', '1'] + NO_CONFIG, env=asker, capture_output=True, text=True, encoding='utf-8', errors='replace')
    finally:
        os.remove(f.name)
    if res.returncode:
        why = _last_error(res.stderr)
        warn('The host did not take the code: it may be mistyped, used already or older than ten minutes. Press Pair a device there for a new one.' + (' Or the host is for its own network only: tick Let devices in from the internet too there.' if is_outside(r) else '')
             if re.search(HINTS[0][0], (res.stderr or '').lower()) else f'The host could not be asked ({why}).')
        return 1
    say(f'  Asked. Now approve it on the host. It should show this key fingerprint:\n    {fingerprint(parts[1])}')
    end, a = time.time() + 600, None
    while not a and time.time() < end:
        time.sleep(2)
        res = subprocess.run([rclone, 'cat', f':sftp:{rid}.answer.json', '--retries', '1', '--low-level-retries', '1'] + NO_CONFIG, env=asker, capture_output=True, text=True, encoding='utf-8', errors='replace')
        try:
            a = json.loads(res.stdout) if not res.returncode else None
        except ValueError:
            a = None
        if not a and re.search(HINTS[0][0], (res.stderr or '').lower()):
            break   # the code is over: closed there, or run out
    if not a:
        warn('Nobody approved it on the host in time; nothing was changed.')
        return 1
    if not a.get('Ok'):
        warn('The host said no; nothing was changed.')
        return 1
    keyed = dict(r, Key=key, Agent=False)
    env = rclone_env(keyed, rclone, gate=False)
    for n in range(20):   # the host restarts its server to let the key in (the gate opens to every key it knows; older hosts have none)
        env['RCLONE_SFTP_USER'] = 'collection' if n % 2 else 'gate'
        res = subprocess.run([rclone, 'lsf', ':sftp:', '--max-depth', '1', '--dirs-only', '--retries', '1'] + NO_CONFIG, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if not res.returncode:
            break
        time.sleep(1)
    else:
        warn(f'It was approved, but logging in with the key failed ({_last_error(res.stderr)}). Edit the remote to use {key}, and test it.')
        return 1
    save_remote(keyed)
    from .badges import earn
    earn('pair', *(['globe'] if is_outside(keyed) else []))
    say(f"  Paired: the host knows this computer as {a.get('Name')}, and {title(r)} now logs in with your key (no home password needed any more).")
    if is_outside(keyed):
        say('  From outside its network, it also asks for its internet password, unless that is turned off there.')
    return 0


def make_key_cmd():
    key, made = make_key()
    say(('Made your key: ' if made else 'Your key is already there: ') + key)
    say(f'Its public key (the line to add on the server):\n  {public_key(key)}\n')
    say(KEY_GUIDE.format(key=key))
    return 0


# ------------------------------------------------------------------ the mirror password (for deletes)
def _mirror_pw():
    try:
        with open(MIRROR_PW_FILE, encoding='utf-8-sig') as f:
            a = json.load(f)
        return a if a.get('Hash') and a.get('Salt') else None
    except (OSError, ValueError):
        return None


def _derive(pw, salt, iterations):
    return hashlib.pbkdf2_hmac('sha256', pw.encode('utf-8'), salt, iterations)


def mirror_pw_set():
    return _mirror_pw() is not None


def check_mirror_pw(pw):
    a = _mirror_pw()
    if not a or not pw:
        return False
    import hmac
    got = _derive(pw, base64.b64decode(a['Salt']), int(a.get('Iterations') or PW_ITERATIONS))
    return hmac.compare_digest(got, base64.b64decode(a['Hash']))


def set_mirror_pw(new, old=None):
    """Sets the mirror password (changing one needs the old). Only a salted PBKDF2 hash is written."""
    if mirror_pw_set() and not check_mirror_pw(old):
        raise SystemExit('The old mirror password is not right; nothing was changed.')
    if not new or len(new) < 6:
        raise SystemExit('The mirror password needs at least 6 characters.')
    salt = os.urandom(16)
    C.mkdir(os.path.dirname(MIRROR_PW_FILE))
    with open(MIRROR_PW_FILE + '.part', 'w', encoding='utf-8') as f:
        json.dump({'Algorithm': 'PBKDF2-SHA256', 'Iterations': PW_ITERATIONS, 'Salt': base64.b64encode(salt).decode(),
                   'Hash': base64.b64encode(_derive(new, salt, PW_ITERATIONS)).decode()}, f, indent=2)
    C.replace(MIRROR_PW_FILE + '.part', MIRROR_PW_FILE)


def mirror_password_cmd():
    old = None
    if mirror_pw_set():
        old = os.environ.get('ROM_MIRROR_PASSWORD') or (getpass.getpass('  current mirror password: ') if can_ask() else '')
    new = os.environ.get('ROM_MIRROR_PASSWORD_NEW')
    if not new:
        if not can_ask():
            raise SystemExit('Set the mirror password at a terminal (or give ROM_MIRROR_PASSWORD_NEW).')
        new = getpass.getpass('  new mirror password: ')
        if getpass.getpass('  again: ') != new:
            raise SystemExit('The two did not match; nothing was changed.')
    set_mirror_pw(new, old)
    say(f'Mirror password {"changed" if old else "set"} (only a salted hash is kept, in {MIRROR_PW_FILE}). Deletes (push --mirror) from this computer need it; '
        'the server does not know it.')
    return 0


# ------------------------------------------------------------------ the server's key
def _host_token(r):
    port = int(r.get('Port') or 22)
    return r['Host'] if port == 22 else f"[{r['Host']}]:{port}"


def fingerprint(blob_b64):
    """SHA256:... as ssh-keygen -l shows it."""
    return 'SHA256:' + base64.b64encode(hashlib.sha256(base64.b64decode(blob_b64)).digest()).decode().rstrip('=')


def known_keys(r):
    tok = _host_token(r)
    out = []
    try:
        with open(KNOWN_HOSTS, encoding='utf-8') as f:
            for line in f:
                p = line.split()
                if len(p) >= 3 and tok in p[0].split(','):
                    out.append((p[1], p[2]))
    except OSError:
        pass
    return out


# Key exchanges every OpenSSH since 6.5 can do, and the kinds of server key to ask for, one at a time
SAFE_KEX = 'curve25519-sha256@libssh.org,ecdh-sha2-nistp256'
KEY_KINDS = {'ed25519': 'ssh-ed25519', 'ecdsa': 'ecdsa-sha2-nistp256,ecdsa-sha2-nistp384,ecdsa-sha2-nistp521',
             'rsa': 'rsa-sha2-512,rsa-sha2-256'}


def _keys_by_ssh(r, kinds):
    """The server's keys of these kinds, read with ssh itself: it notes them in a temporary file and stops before any login. For when
    ssh-keyscan can't: the one in Windows offers a key exchange it can't do (sntrup761), which newer servers pick."""
    exe = _ssh_tool('ssh')
    keys = []
    if not exe:
        return keys
    with tempfile.TemporaryDirectory() as d:
        for kind in kinds:
            kh = os.path.join(d, kind)
            opts = [f'KexAlgorithms={SAFE_KEX}', f'HostKeyAlgorithms={KEY_KINDS[kind]}', 'StrictHostKeyChecking=accept-new',
                    f'UserKnownHostsFile="{kh}"', f'GlobalKnownHostsFile={os.devnull}', 'HashKnownHosts=no', 'BatchMode=yes',
                    'PreferredAuthentications=none', 'ConnectTimeout=10']
            try:
                subprocess.run([exe, '-F', 'none', '-p', str(int(r.get('Port') or 22))] + [x for o in opts for x in ('-o', o)]
                               + ['-l', r.get('User') or 'keycheck', r['Host'], 'exit'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
                with open(kh, encoding='utf-8') as f:
                    keys += [tuple(line.split()[1:3]) for line in f if len(line.split()) >= 3]
            except (OSError, subprocess.TimeoutExpired):
                pass
    return keys


def scan_keys(r):
    """The server's keys, read with ssh-keyscan (part of OpenSSH, built into Windows 10 and later, macOS and Linux).
    With as few connections as possible, as servers block an address for a while after many short ones: only the kind
    of key remembered for this server, or, the first time, one kind and then the others."""
    exe = _ssh_tool('ssh-keyscan')
    if not exe:
        raise SystemExit("ssh-keyscan (part of OpenSSH) is needed to check the server's key. Windows: Settings > System > "
                         "Optional features > OpenSSH Client; Linux: install openssh-client.")

    def scan(kinds):
        res = subprocess.run([exe, '-T', '10', '-t', ','.join(kinds), '-p', str(int(r.get('Port') or 22)), r['Host']],
                             stdin=subprocess.DEVNULL, capture_output=True, text=True)
        keys = [tuple(line.split()[1:3]) for line in res.stdout.splitlines() if len(line.split()) >= 3 and not line.startswith('#')]
        why = [x.strip() for x in res.stderr.splitlines() if x.strip() and not x.startswith('#')]
        return keys, 'SSH-' in res.stdout + res.stderr, why[-1] if why else 'no answer'

    known = [k for k in KEY_KINDS if any(k in t for t, _ in known_keys(r))][:1]
    first = known or ['ed25519']
    others = [k for k in KEY_KINDS if k not in first]
    keys, answered, why = scan(first)
    if keys and not known:
        keys += scan(others)[0]
    elif not keys and answered:
        keys = _keys_by_ssh(r, first)
        if not known or not keys:
            keys += _keys_by_ssh(r, others)
    if not keys and answered:
        raise SystemExit(f"{r['Host']} port {r.get('Port') or 22} answered, but its key could not be read ({why}). "
                         "Wait a minute and try again; if it stays, a newer OpenSSH client on this computer may help.")
    if not keys:
        raise SystemExit(f"Could not reach {r['Host']} port {r.get('Port') or 22} to read its key ({why}). Is the server on, and the "
                         "address right? After several tries in a row a server can refuse for a minute; then wait and try again.")
    return keys


def trust(r, accept=None):
    """Checks the server's key against the one remembered; the first time, shows it and remembers it once confirmed
    (accept True; None asks when there is someone to ask). Returns True when the key is trusted."""
    scanned = scan_keys(r)
    known = known_keys(r)
    if known:
        if any(k in known for k in scanned):
            say(f"  Server key: {fingerprint(next(k for k in scanned if k in known)[1])} (as remembered)")
            return True
        warn(f"THE SERVER'S KEY HAS CHANGED for {r['Host']}. It may have been reinstalled, or someone may be in between. "
             f"Remembered: {', '.join(fingerprint(b) for _, b in known)}; now: {', '.join(fingerprint(b) for _, b in scanned)}. "
             f"Nothing was sent. If you know why it changed, remove its line from {KNOWN_HOSTS} and test again.")
        return False
    say(f"  {r['Host']} has not been seen before. Its key fingerprints:")
    for t, b in scanned:
        say(f'    {t}  {fingerprint(b)}')
    say('  Compare them with the server\'s own (on the server: ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub).')
    if accept is None and can_ask():
        try:
            accept = input('  Trust this server? [y/N] ').strip().lower() in ('y', 'yes')
        except EOFError:
            accept = False
    if not accept:
        say(f"  Not trusted; nothing was sent. To trust it: romtools remote test {r['Name']} --trust")
        return False
    remember_keys(r, scanned)
    say('  Trusted and remembered.')
    return True


def remember_keys(r, keys):
    """These are this server's keys from now on: somebody said yes to them."""
    C.mkdir(os.path.dirname(KNOWN_HOSTS))
    with open(KNOWN_HOSTS, 'a', encoding='utf-8', newline='\n') as f:
        for t, b in keys:
            f.write(f'{_host_token(r)} {t} {b}\n')


# ------------------------------------------------------------------ running rclone
def _password(r):
    """A remote's password: ROM_SFTP_PASSWORD_<NAME> or ROM_SFTP_PASSWORD, else asked for. Never saved."""
    env = 'ROM_SFTP_PASSWORD_' + re.sub(r'[^A-Z0-9]', '_', r['Name'].upper())
    pw = os.environ.get(env) or os.environ.get('ROM_SFTP_PASSWORD')
    if not pw and can_ask():
        try:
            pw = getpass.getpass(f"  password for {r['User']}@{r['Host']}: ")
        except EOFError:
            pw = ''
    if not pw:
        raise SystemExit(f"{r['Name']} logs in with a password, and none was given: set {env} (or ROM_SFTP_PASSWORD) for this run, "
                         f"or better, use an SSH key (romtools remote add {r['Name']} --key FILE ...), which also lets pushes run unattended.")
    return pw


def as_login(env, name):
    """The same login to a ROM tools host under another of its names (with the secret of this connection, when it has one)."""
    return dict(env, RCLONE_SFTP_USER='.'.join([name] + env['RCLONE_SFTP_USER'].split('.')[1:]))


def as_sender(env):
    """The same login to a ROM tools host, for sending: its 'collection' login only reads, 'send' reaches this device's arrivals."""
    return as_login(env, 'send')


# ---- a host outside your network: its key opens only the gate, until the internet password is given there
_secrets = {}   # remote -> the secret of this run's connection


def gate_proof(key, what, nonce, rid):
    import hmac
    return hmac.new(key, '\n'.join(['romtools gate', what, nonce, rid]).encode('utf-8'), 'sha256').hexdigest()


def is_outside(r):
    """The host is not on this computer's own network (then it may want the internet password)."""
    import socket
    from .host_login import is_home
    try:
        return not any(is_home(x[4][0]) for x in socket.getaddrinfo(r['Host'], None))
    except (OSError, UnicodeError):
        return False   # (not found: the login itself will say so)


def needs_pairing(r):
    """A ROM tools host this computer has no key for."""
    return bool(r.get('ToolsHost')) and not r.get('Key') and not r.get('Agent')


def _gate(rclone, args, env, wait=40):
    try:
        return subprocess.run([rclone] + args + ['--retries', '1', '--low-level-retries', '1', '--contimeout', '15s'] + NO_CONFIG, env=env,
                              capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=wait, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None


def kicked(r, rclone, env):
    """After a refused login: what to say when it was refused because the host disconnected this device (host kick), else ''."""
    import time
    if not r.get('ToolsHost'):
        return ''
    res = _gate(rclone, ['cat', ':sftp:why.json'], dict(env, RCLONE_SFTP_USER='notice'), 30)
    try:
        until = float(json.loads(res.stdout).get('Kicked') or 0) if res is not None and not res.returncode else 0
    except (ValueError, AttributeError, TypeError):
        until = 0
    left = until - time.time()
    return f"{title(r)} disconnected this computer. You can connect again in {C.many(max(1, round(left / 60)), 'minute', sep='')}." if left > 0 else ''


def _leave(rclone, env, rid, data, wait=40):
    """Puts a small request in the gate."""
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(data, f)
    try:
        res = _gate(rclone, ['copyto', f.name, f':sftp:{rid}.json'], env, wait)
        return res is not None and not res.returncode
    finally:
        os.remove(f.name)


def _internet_password(r):
    name = 'ROM_INTERNET_PASSWORD_' + re.sub(r'[^A-Z0-9]', '_', r['Name'].upper())
    pw = os.environ.get(name) or os.environ.get('ROM_INTERNET_PASSWORD') or given.get(r['Name'].lower())
    if not pw and can_ask():
        try:
            pw = getpass.getpass(f'  Internet password of {title(r)}: ')
        except EOFError:
            pw = ''
    if not pw:
        raise SystemExit(f'{title(r)} is outside your network and wants its internet password besides your key, and none was given: set {name} '
                         '(or ROM_INTERNET_PASSWORD) for this run. It is never saved.')
    return pw


def through_gate(r, rclone, env):
    """The secret for this connection, or '' when the host doesn't want the internet password here (or can't be asked: then the
    login after this says why). Raises SystemExit when the password is missing or wrong."""
    import random
    import time
    env = dict(env, RCLONE_SFTP_USER='gate')
    pw, unread, end_all = None, 0, time.time() + 90
    # (each question counts for one answer: with several programs of this device connecting at once, the others ask again)
    while time.time() < end_all:
        res = _gate(rclone, ['cat', ':sftp:gate.json'], env)
        try:
            q = json.loads(res.stdout) if res is not None and not res.returncode else None
        except ValueError:
            q = None
        if not q:
            unread += 1
            if res is None or unread > 10 or re.search('|'.join(h[0] for h in HINTS[:3]), (res.stderr or '').lower()):
                return ''   # an older host, a key it doesn't know, or not reached
            time.sleep(1)   # (just let in, or a new question is being put there: the host is getting ready)
            continue
        if not q.get('Need'):
            return ''
        if not q.get('Salt'):
            raise SystemExit(f'{title(r)} lets nobody in from outside its network yet: set an internet password there first (How to act Boffo, or romtools host internet-password).')
        pw = pw or _internet_password(r)
        rid = os.urandom(16).hex()
        key = _derive(pw, base64.b64decode(q['Salt']), int(q['Iterations']))
        if not _leave(rclone, env, rid, {'Id': rid, 'Nonce': q['Nonce'], 'Proof': gate_proof(key, 'proof', q['Nonce'], rid)}):
            raise SystemExit(f'The internet password could not be given to {title(r)}: the connection broke off. Try again.')
        a, end = None, time.time() + 30
        while not a and time.time() < end:
            time.sleep(.7)
            res = _gate(rclone, ['cat', f':sftp:{rid}.answer.json'], env)
            try:
                a = json.loads(res.stdout) if res is not None and not res.returncode else None
            except ValueError:
                a = None
        if not a:
            break
        if a.get('Ok'):
            secret = gate_proof(key, 'secret', q['Nonce'], rid)
            import atexit
            atexit.register(lambda: _leave(rclone, env, os.urandom(16).hex(), {'End': secret}, 10))   # done: the secret works no more
            return secret
        if not a.get('Again'):
            raise SystemExit(f"{title(r)} refused the login: {a.get('Why') or 'no reason given'}.")
        time.sleep(random.uniform(.1, 1.5))
    raise SystemExit(f'{title(r)} did not answer about the internet password. Is it still hosting? Try again.')




def rclone_env(r, rclone, password=None, gate=True):
    """rclone's settings for this remote, as environment variables, so no password is on a command line or in a file. A ROM tools
    host outside your network is given its internet password first (gate)."""
    if r.get('User') != 'pair' and needs_pairing(r) and is_outside(r):
        raise SystemExit(f"This computer is not paired with {title(r)} yet, and from outside its network a password alone doesn't get in. On the host: Act Boffo (start hosting), "
                         f"then How to act Boffo, Pair a device. Here: press Pair... and type the code it shows (or: romtools remote pair {r['Name']}).")
    env = {k: v for k, v in os.environ.items() if not k.startswith('RCLONE_')}
    env.update({'RCLONE_SFTP_HOST': r['Host'], 'RCLONE_SFTP_USER': r['User'], 'RCLONE_SFTP_PORT': str(int(r.get('Port') or 22)),
                'RCLONE_SFTP_KNOWN_HOSTS_FILE': KNOWN_HOSTS,
                # no shell commands on the server (handhelds often have no md5sum): sizes and dates decide what changed
                'RCLONE_SFTP_DISABLE_HASHCHECK': 'true'})
    if r.get('Key'):
        env['RCLONE_SFTP_KEY_FILE'] = os.path.expanduser(r['Key'])
    elif r.get('Agent'):
        env['RCLONE_SFTP_KEY_USE_AGENT'] = 'true'
    else:
        ob = subprocess.run([rclone, 'obscure', '-'] + NO_CONFIG, input=password or _password(r), capture_output=True, text=True)
        if ob.returncode:
            raise SystemExit(f'rclone could not take the password: {ob.stderr.strip()}')
        env['RCLONE_SFTP_PASS'] = ob.stdout.strip()
    if gate and r.get('ToolsHost') and (r.get('Key') or r.get('Agent')) and known_keys(r) and is_outside(r):
        if r['Name'] not in _secrets:
            _secrets[r['Name']] = through_gate(r, rclone, env)
        if _secrets[r['Name']]:
            env['RCLONE_SFTP_USER'] += '.' + _secrets[r['Name']]
    return env


def remote_path(r, sub=''):
    if r.get('Path') == '/':
        return ':sftp:/' + sub
    base = (r.get('Path') or '').rstrip('/')
    return ':sftp:' + (base + '/' + sub if base and sub else base or sub)


HINTS = [(r'unable to authenticate|permission denied \(publickey|ssh: handshake failed: .*auth', 'The server refused the login: check the user name and the key or password.'),
         (r'knownhosts: key mismatch|key is unknown', "The server's key is not the trusted one: run romtools remote test NAME."),
         (r'connection refused|actively refused|no route to host|i/o timeout|no such host', 'Could not reach the server: is it on, and are the address and port right?'),
         (r'permission denied', 'The server would not let this user write there: check the folder and its permissions. (A key sent as pull only never can: send it again for pull and push.)')]


NO_CONFIG = ['--config', '']   # in memory only: never the user's own rclone setup


def refused_hint(r, hint):
    """The hint, made more exact when a login that worked before is refused by a ROM tools host outside your network."""
    if hint == HINTS[0][1] and r.get('ToolsHost') and is_outside(r):
        return 'The host refused the login: its internet password was changed, or this computer is no longer let in there. Connect again with the password it has now.'
    return hint


def run_rclone(rclone, args, env, show=None):
    """Runs rclone, its messages shown as they come (or given to show); returns (exit code, a hint for a known failure). It is
    stopped when the server keeps refusing the login (the password was changed there, say): trying every file won't help."""
    tail, refused = [], 0
    p = subprocess.Popen([rclone] + args + NO_CONFIG, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    for line in p.stdout:
        line = re.sub(r'^\d{4}/\d\d/\d\d \d\d:\d\d:\d\d (NOTICE|INFO) *: +', '', line.rstrip())
        if 'directory modification time' in line:
            continue
        (show or (lambda x: say('  ' + x)))(line)
        tail = (tail + [line])[-60:]
        if re.search(HINTS[0][0], line.lower()):
            refused += 1
            if refused == 3:
                p.kill()
    code = p.wait()
    hint = None
    if code:
        text = '\n'.join(tail).lower()
        hint = next((h for pat, h in HINTS if re.search(pat, text)), None)
    return code, hint


def system_folders(systems):
    from .update import ALL, folder
    picked = [s.upper() for s in systems] if systems else ALL
    bad = [s for s in picked if s not in ALL]
    if bad:
        raise SystemExit(f"Unknown system(s): {', '.join(bad)}. Use: {' '.join(ALL)}")
    return [(s, folder(s)) for s in picked if os.path.isdir(folder(s))]


def local_files(d, sizes=True):
    """The files of a system folder, as paths inside it with / (not the reports these tools write: _*.csv), with their sizes."""
    out = {}
    for base, dirs, files in os.walk(d):
        for f in files:
            rel = os.path.relpath(os.path.join(base, f), d).replace(os.sep, '/')
            if f.endswith('.part') or (f.startswith('_') and f.endswith('.csv')):
                continue
            out[rel] = os.path.getsize(os.path.join(base, f)) if sizes else None
    return out


def server_files(rclone, r, folder, env):
    """What the server has in a system folder: {path inside it: size}; None when it could not be listed."""
    res = subprocess.run([rclone, 'lsf', remote_path(r, folder), '-R', '--files-only', '--format', 'sp', '--separator', '\t'] + NO_CONFIG,
                         env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if res.returncode:
        text = (res.stderr or '').lower()
        if 'directory not found' in text or 'file does not exist' in text:
            return {}
        hint = next((h for pat, h in HINTS if re.search(pat, text)), None)
        warn(f"Could not list {folder} there: {(res.stderr or '').strip().splitlines()[-1:]}" + (f' {hint}' if hint else ''))
        return None
    out = {}
    for line in res.stdout.splitlines():
        size, _, path = line.partition('\t')
        if path and not re.search(r'(^|/)_[^/]*\.csv$', path):
            out[path] = int(size) if size.isdigit() else -1
    return out


# ------------------------------------------------------------------ deletes on a ROM tools host
def delete_proof(key, nonce, rid, files):
    """Proof of the delete password for one request: an HMAC with the password's salted hash, so the password is never sent."""
    import hmac
    return base64.b64encode(hmac.new(key, '\n'.join([nonce, rid] + files).encode('utf-8'), 'sha256').digest()).decode()


def host_note(rclone, r, env):
    """What a ROM tools host says about itself: {Host, Version, Nonce, Delete}; None when it could not be read."""
    res = subprocess.run([rclone, 'cat', ':sftp:_romtools-host.json'] + NO_CONFIG, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    try:
        note = json.loads(res.stdout) if not res.returncode else None
    except ValueError:
        return None
    if isinstance(note, dict):
        remember_version(r, note.get('Version'))
    return note


def greet(r, rclone, env, note=None):
    """Beside a push or pull: remembers the version of the host, and tells it the one of this computer (an older host isn't told: it
    has no use for it). Nothing waits for this, and nothing fails by it."""
    if not r.get('ToolsHost'):
        return None

    def talk():
        from . import __version__
        from .badges import level
        from .board import wears
        n = note if note is not None else host_note(rclone, r, env)
        if isinstance(n, dict) and n.get('Versions'):
            with tempfile.TemporaryDirectory() as tmp:
                f = os.path.join(tmp, 'me.json')
                with open(f, 'w', encoding='utf-8') as out:
                    json.dump(dict({'Computer': C.own_name(), 'Version': __version__, 'Once': 1}, **wears(level())), out)
                _gate(rclone, ['copyto', f, ':sftp:me.json'], as_login(env, 'board'), 30)
    import threading
    t = threading.Thread(target=talk)
    t.start()
    return t


def arrivals_note(rclone, sender):
    """What a ROM tools host did with the files this device sent it: {path: {Size, Result, As, Why}}."""
    res = subprocess.run([rclone, 'cat', ':sftp:_romtools-arrivals.json'] + NO_CONFIG, env=sender, capture_output=True, text=True, encoding='utf-8', errors='replace')
    try:
        n = json.loads(res.stdout) if not res.returncode else {}
        return n if isinstance(n, dict) else {}
    except ValueError:
        return {}


def fate_there(note, have, name, rel, size):
    """What became of a file sent before, that isn't on the server under its own name: ('there', its name there), ('waiting', ''),
    ('rejected' or 'left out', why), or ('', '') when it is to be sent."""
    x = note.get(name + '/' + rel) or {}
    if x.get('Size') != size:
        return '', ''
    what, as_ = x.get('Result'), str(x.get('As') or '')
    if what in ('Added', 'Have') and (not as_ or as_.startswith(name + '/') and as_[len(name) + 1:] in have):
        return 'there', as_ or name + '/' + rel
    if what in ('Adding', 'Waiting'):
        return 'waiting', ''
    return ('rejected' if what == 'Rejected' else 'left out', str(x.get('Why') or 'not a game')) if what in ('Rejected', 'Left out') else ('', '')


def _stem(p):
    return re.sub(r'\s*\(Disc \d+[^)]*\)', '', os.path.splitext(p.split('/')[-1])[0], flags=re.I).lower()


def refusals(rclone, r, env, host, sysname, name, files, cache):
    """Which of these new games a ROM tools host would turn down, {path: why}: those of regions it hasn't ticked, and those
    it has in another version or region (unless it takes those too). Told from both collections' reports, so nothing is sent for nothing."""
    from . import pull as PL
    from .update import folder
    files = [f for f in files if not f.startswith('Hacks/')]
    report = os.path.join(folder(sysname), PL.REPORT)
    if sysname == 'ARCADE' or not files or not os.path.exists(report):
        return {}
    info = {}
    for x in C.read_csv(report):
        if x.get('Output') and (x.get('Action') or '').startswith('kept'):
            info[re.split(r'[\\/]', x['Output'])[-1].lower()] = x
    parents = PL.parents_of(sysname)
    theirs, titles, same = {}, {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        PL._reports(rclone, r, env, [name], tmp, quiet=True)
        got = os.path.join(tmp, 'got', name, PL.REPORT)
        for x in C.read_csv(got) if os.path.exists(got) else []:
            if x.get('Action') in ('kept', 'kept (translation)', 'kept (version)') and x.get('Output'):
                game = x.get('NoIntro') or os.path.splitext(re.split(r'[\\/]', x['Output'])[-1])[0]
                p = parents.get((x.get('NoIntro') or '').lower())
                if p:
                    theirs[p] = game
                    same.setdefault(p, set()).add(x['NoIntro'])
                titles.setdefault(C.to_key(PL._title(game)), game)
    out = {}
    for f in files:
        x = info.get(f.split('/')[-1].lower())
        if not x:
            continue
        why = '' if '(Translated)' in f or not host.get('Regions') else C.region_left_out(re.split(r',\s*', x.get('Region') or ''), host['Regions'])
        p = parents.get((x.get('NoIntro') or '').lower())
        has = theirs.get(p) if p else titles.get(C.to_key(PL._title(os.path.splitext(f.split('/')[-1])[0])))
        if host.get('OtherVersions'):
            has = ''
            if p and theirs.get(p) and (x.get('NoIntro') or '') in same.get(p, ()):
                has = x['NoIntro']
        if why or has:
            out[f] = why or f'the collection already has {has}'
    return out


def kept_there(rclone, r, env, sysname, name, turned, extra):
    """Which of these files only the host has are its own version of a game it turned down here (with their cover art). A
    mirror leaves those: the host would be left with no version of the game at all."""
    from . import pull as PL
    from .update import folder
    parents = PL.parents_of(sysname) if sysname != 'ARCADE' else {}

    def games(path):
        return {re.split(r'[\\/]', x['Output'])[-1].lower(): x.get('NoIntro') or '' for x in (C.read_csv(path) if os.path.exists(path) else []) if x.get('Output')}

    def keys(f, names):   # the game a file is: its family in the database, and its plain title
        leaf = f.split('/')[-1]
        known = names.get(leaf.lower()) or ''
        out = {C.to_key(PL._title(known or os.path.splitext(leaf)[0]))}
        if parents.get(known.lower()):
            out.add(('family', parents[known.lower()]))
        return out

    with tempfile.TemporaryDirectory() as tmp:
        PL._reports(rclone, r, env, [name], tmp, quiet=True)
        theirs = games(os.path.join(tmp, 'got', name, PL.REPORT))
    mine = games(os.path.join(folder(sysname), PL.REPORT))
    want = set()
    for f in turned:
        if 'Cover Art/' not in f:
            want |= keys(f, mine)
    keep = {f for f in extra if 'Cover Art/' not in f and keys(f, theirs) & want}
    stems = {(f.rpartition('/')[0], _stem(f)) for f in keep}
    return keep | {f for f in extra if 'Cover Art/' in f and (f.rpartition('Cover Art/')[0].rstrip('/'), _stem(f)) in stems}


def other_versions(rclone, r, env, sysname, name, files):
    """Which of these files, there under the same names, are another version of the game than the one there (by both reports)."""
    from . import pull as PL
    from .update import folder
    mine = os.path.join(folder(sysname), PL.REPORT)
    if not files or sysname == 'ARCADE' or not os.path.exists(mine):
        return set()
    names = lambda path: {re.split(r'[\\/]', x['Output'])[-1].lower(): x.get('NoIntro') or '' for x in C.read_csv(path)
                          if x.get('Output') and x.get('Action') in ('kept', 'kept (version)')}
    with tempfile.TemporaryDirectory() as tmp:
        PL._reports(rclone, r, env, [name], tmp, quiet=True)
        got = os.path.join(tmp, 'got', name, PL.REPORT)
        a, b = names(mine), names(got) if os.path.exists(got) else {}
    return {f for f in files if a.get(f.lower()) and b.get(f.lower()) and a[f.lower()] != b[f.lower()]}


def delete_on_host(rclone, r, env, files):
    """Asks a ROM tools host to delete these files. The host itself checks its delete password and moves them to its trash;
    this computer can't delete anything there. True when they are gone."""
    note = host_note(rclone, r, env)
    if not note or not note.get('Delete') or not note.get('Nonce'):
        warn('Nothing was deleted: ' + ('deletes are off on that host. To allow them, set a delete password there (How to act Boffo, or romtools host delete-password).'
                                        if note else 'the host could not be asked.'))
        return False
    pw = os.environ.get('ROM_DELETE_PASSWORD')
    if not pw and can_ask():
        try:
            pw = getpass.getpass(f'  Delete password of {title(r)}, to delete these {C.many(len(files), "file", sep="")} there: ')
        except EOFError:
            pw = ''
    if not pw:
        warn('Nothing was deleted: no delete password was given.')
        return False
    import time
    rid = os.urandom(16).hex()
    key = _derive(pw, base64.b64decode(note['Delete']['Salt']), int(note['Delete']['Iterations']))
    asker = as_login(env, 'remove')
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump({'Id': rid, 'Nonce': note['Nonce'], 'Files': files, 'Proof': delete_proof(key, note['Nonce'], rid, files)}, f)
    try:
        res = subprocess.run([rclone, 'copyto', f.name, f':sftp:{rid}.json'] + NO_CONFIG, env=asker, capture_output=True, text=True, encoding='utf-8', errors='replace')
    finally:
        os.remove(f.name)
    if res.returncode:
        warn(f'Nothing was deleted: the host did not take the request ({_last_error(res.stderr)}).')
        return False
    end = time.time() + 120 + len(files) / 50
    while time.time() < end:
        res = subprocess.run([rclone, 'cat', f':sftp:{rid}.answer.json', '--retries', '1'] + NO_CONFIG, env=asker, capture_output=True, text=True, encoding='utf-8', errors='replace')
        try:
            a = json.loads(res.stdout) if not res.returncode else None
        except ValueError:
            a = None
        if a:
            break
        time.sleep(1)
    else:
        warn('The host has not answered: look at its window to see what was deleted before trying again.')
        return False
    if not a.get('Ok'):
        warn(f"Nothing was deleted: the host says {a.get('Why') or 'no'}.")
        return False
    for x in a.get('Failed') or []:
        warn(f"Not deleted there: {x.get('File')} ({x.get('Why')})")
    say(f"  {C.many(a.get('Deleted'), 'file', sep='')} moved to the host's trash.")
    return not a.get('Failed')


# ------------------------------------------------------------------ the missing games of a server
MISSING_DIR = os.path.join(C.USER_DIR, 'server-missing')
MISSING_COLS = ['System', 'Game', 'Region', 'Type', 'Where', 'Name']
WHERE_MINE, WHERE_SENT = 'In your collection', 'Sent, waiting there'


def missing_file(r):
    return os.path.join(MISSING_DIR, re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', r['Name']).strip(' .') + '.csv')


def _kind(name):
    return 'Homebrew' if re.search(r'\((Aftermarket|WonderWitch)\)', name, re.I) else 'Unlicensed' if re.search(r'\(Unl\)', name, re.I) else 'Licensed'


def art_there(rclone, r, env, names):
    """{path in lower case: path} of the cover art in these folders on the server; None when it can't be listed."""
    args = ['lsf', remote_path(r), '-R', '--files-only']
    for n in names:
        args += ['--filter', f'+ /{n}/Cover Art/**', '--filter', f'+ /{n}/**/Cover Art/**']
    res = subprocess.run([rclone] + args + ['--filter', '- **', '--low-level-retries', '3'] + NO_CONFIG, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if res.returncode:
        text = (res.stderr or '').lower()
        if 'directory not found' in text or 'file does not exist' in text:
            return {}
        hint = refused_hint(r, next((h for pat, h in HINTS if re.search(pat, text)), None))
        warn(f'The cover art of {title(r)} could not be listed: {hint or _last_error(res.stderr)}')
        return None
    return {x.lower(): x for x in res.stdout.splitlines() if x}


def _listing(rclone, r, env, names):
    """{folder: {path inside it: size}} of these folders on the server (or folder/folder), reports included, in one go; None when it can't be listed."""
    args = ['lsf', remote_path(r), '-R', '--files-only', '--format', 'sp', '--separator', '\t', '--filter', '- /*/Cover Art/**']
    for n in names:
        args += ['--filter', '+ /' + re.sub(r'([\\\[\]*?{}])', r'\\\1', n) + '/**']
    res = subprocess.run([rclone] + args + ['--filter', '- **'] + NO_CONFIG, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if res.returncode:
        text = (res.stderr or '').lower()
        if 'directory not found' in text or 'file does not exist' in text:
            return {}
        hint = next((h for pat, h in HINTS if re.search(pat, text)), None)
        why = kicked(r, rclone, env) if hint == HINTS[0][1] else ''
        if why:
            warn(why)
            return None
        warn(f"Could not list the server's games: {_last_error(res.stderr)}" + (f' {hint}' if hint else ''))
        return None
    out = {}
    for line in res.stdout.splitlines():
        size, _, path = line.partition('\t')
        d, _, rel = path.partition('/')
        if d not in names:   # (a folder in a folder)
            d = f"{d}/{rel.partition('/')[0]}"
            rel = rel.partition('/')[2]
        if rel and d in names:
            out.setdefault(d, {})[rel] = int(size) if size.isdigit() else -1
    return out


def missing_there(r, systems=None):
    """The games a server doesn't have: what your collection has and it lacks, and, when it holds missing-games lists of its own
    (another computer with these tools), what those say. Written to a CSV file, which the window shows."""
    from . import picklists as P
    from .update import ALL, folder
    rclone = need_rclone()
    picked = [s.upper() for s in (systems or r.get('Systems') or ALL)]
    system_folders(picked)   # stops on an unknown system
    if not known_keys(r):
        raise SystemExit(f"The server's key is not trusted yet: run romtools remote test {r['Name']} first (or the window's Test button).")
    say(f'Missing games of {describe(r)}')
    if not trust(r, accept=False):
        return 1
    names = {os.path.basename(folder(s)): s for s in picked}
    env = rclone_env(r, rclone)
    there = _listing(rclone, r, env, names)
    if there is None:
        return 1
    box = (_listing(rclone, r, as_sender(env), names) or {}) if r.get('ToolsHost') and not (host_note(rclone, r, env) or {}).get('NoPushes') else {}
    rows, lists = [], [n for n in names if P.MISSING_FILE in there.get(n, {})]
    # its lists in full: what its own rules leave out is missing there all the same
    wanted = [f'{n}/{f}' for n in lists for f in (P.MISSING_FILE, P.SKIPPED_FILE) if f in there[n]]
    with tempfile.TemporaryDirectory() as tmp:
        if lists:
            want = os.path.join(tmp, 'want.txt')
            with open(want, 'w', encoding='utf-8', newline='\n') as f:
                f.write(''.join(x + '\n' for x in wanted))
            res = subprocess.run([rclone, 'copy', remote_path(r), os.path.join(tmp, 'got'), '--files-from-raw', want, '--no-traverse'] + NO_CONFIG,
                                 env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
            if res.returncode:
                warn(f"Could not read the server's missing-games lists: {_last_error(res.stderr)}")
        for n in sorted(names, key=str.upper):
            have, sent, seen = there.get(n, {}), box.get(n, {}), set()
            mine, info, own_where = folder(names[n]) if C.CURATED_ROOT else '', {}, {}
            if mine and os.path.isdir(mine):
                report = os.path.join(mine, P.REPORT_FILE)
                if os.path.exists(report):
                    for x in C.read_csv(report):
                        if x.get('Output'):
                            info[os.path.basename(x['Output'].replace('\\', '/')).lower()] = (x.get('NoIntro') or '', x.get('Region') or '')
                own = os.path.join(mine, P.MISSING_FILE)
                if os.path.exists(own):
                    own_where = {x['Key']: x['Where'] for x in P.load_missing(mine)}
                for rel, size in sorted(local_files(mine).items(), key=lambda x: x[0].upper()):
                    parts = rel.split('/')
                    if rel in have or parts[0] == 'Cover Art':
                        continue
                    if parts[0] == 'Hacks' and len(parts) > 2:   # a hack in a folder of its own is one game
                        rel = '/'.join(parts[:2])
                        if rel in seen:
                            continue
                        seen.add(rel)
                    nointro, region = info.get(parts[-1].lower(), ('', ''))
                    seen.add(nointro.lower())
                    rows.append({'System': n, 'Game': os.path.splitext(rel.split('/')[-1])[0] if len(rel.split('/')) == len(parts) else rel.split('/')[-1], 'Region': region,
                                 'Type': 'Hack' if parts[0] == 'Hacks' else _kind(nointro or parts[-1]),
                                 'Where': WHERE_SENT if sent.get(rel) == size else WHERE_MINE, 'Name': nointro or rel})
            got = os.path.join(tmp, 'got', n)
            if os.path.exists(os.path.join(got, P.MISSING_FILE)):
                have_names = {a.lower() for a, _ in info.values() if a}
                skipped = os.path.join(got, P.SKIPPED_FILE)
                for x in P.load_missing(got) + ([{'Key': (y.get('No-Intro name') or '').lower(), 'Game': y.get('Game') or '', 'Region': y.get('Region') or '', 'Type': y.get('Type') or '',
                                                  'Name': y.get('No-Intro name') or ''} for y in C.read_csv(skipped)] if os.path.exists(skipped) else []):
                    if x['Key'] in seen:
                        continue
                    seen.add(x['Key'])
                    where = WHERE_MINE if x['Key'] in have_names else own_where.get(x['Key'], C.WHERE_GET)
                    rows.append({'System': n, 'Game': x['Game'], 'Region': x['Region'], 'Type': x['Type'], 'Where': where, 'Name': x['Name']})
    C.mkdir(MISSING_DIR)
    out = missing_file(r)
    C.write_csv(out + '.part', rows, MISSING_COLS)
    C.replace(out + '.part', out)
    can = sum(1 for x in rows if x['Where'] == WHERE_MINE)
    say(f"  {len(rows)} missing there, {can} of them in your collection.")
    if not lists:
        say('  Note: that server has no missing-games lists of its own, so this is what your collection has and it lacks.')
    say(f'  List: {out}')
    return 0


SHOW_GOT = 20   # "already on the server" names shown per system (the count is always given)


def push(r, systems=None, plan=False, mirror=False):
    """Sends the games the server doesn't have; the ones it has are reported as already on the server. Never overwrites; deletes
    only with mirror, after the list is shown and confirmed."""
    rclone = need_rclone()
    root = C.CURATED_ROOT
    if not root or not os.path.isdir(root):
        raise SystemExit('No collection to push: choose the folder of your collection first (the window, --target or ROM_TARGET).')
    folders = system_folders(systems or r.get('Systems') or [])
    if not folders:
        say(f"Nothing to push to {title(r)}: none of those systems is built in {root}.")
        RESULTS[r['Name']] = 'nothing to push: none of its systems is in your collection.'
        return 0
    say(f"Push to {describe(r)}")
    from .handhelds import kind_of
    if kind_of(r) not in ('', 'Generic'):
        warn(f"{title(r)} is a handheld ({kind_of(r)}). A push makes your collection's own folders there, and its menu may not show those: an export puts the games where it looks for them "
             f"(the Devices tab, or romtools export --device {kind_of(r)} --destination server:{r['Name']}).")
    say(f"  From {root}: {', '.join(s for s, _ in folders)}")
    if not known_keys(r):
        raise SystemExit(f"The server's key is not trusted yet: run romtools remote test {r['Name']} first (or the window's Test button).")
    if not trust(r, accept=False):   # stops if the server's key has changed
        return 1
    env = rclone_env(r, rclone)
    sender = as_sender(env) if r.get('ToolsHost') else env
    host = (host_note(rclone, r, env) or {}) if r.get('ToolsHost') else {}
    greet(r, rclone, env, host)
    if host.get('NoPushes'):   # (the host refuses the login too; this says it plainly, before anything is compared)
        say(f'{title(r)} is pull only for this computer: it refuses every push. Nothing was sent.')
        RESULTS[r['Name']] = 'pull only for this computer: nothing was sent.'
        return 0
    note = arrivals_note(rclone, sender) if r.get('ToolsHost') else {}
    send, totals, failed, extra, waiting, rejected, tmp_have = [], [0, 0], [], [], 0, 0, {}
    for sysname, d in folders:
        name = os.path.basename(d)
        have = server_files(rclone, r, name, env)
        if have is None:
            failed.append(sysname)
            continue
        mine = local_files(d)
        box = server_files(rclone, r, name, sender) if r.get('ToolsHost') else {}
        if box is None:
            failed.append(sysname)
            continue
        fate = {p: fate_there(note, have, name, p, mine[p]) for p in mine if p not in have}
        there = sum(1 for p, (f, _) in fate.items() if f == 'waiting' or not f and box.get(p) == mine[p])   # sent before; the host has yet to add them
        waiting += there
        new = sorted(p for p, (f, _) in fate.items() if not f and box.get(p) != mine[p])
        clash = set()
        if host.get('OtherVersions'):   # a host that keeps other versions too: the same name there can be another version
            look = [p for p in mine if p in have and have[p] >= 0 and have[p] != mine[p] and 'Cover Art/' not in p and box.get(p) != mine[p]]
            look = {p: (note.get(name + '/' + p) or {}) for p in look}
            clash = other_versions(rclone, r, env, sysname, name, [p for p, x in look.items() if x.get('Size') != mine[p]]) if look else set()
            new = sorted(new + list(clash))
        got = sorted([p for p in mine if p in have and p not in clash] + [p for p, (f, _) in fate.items() if f == 'there'])
        turned = {p: why for p, (f, why) in fate.items() if f in ('rejected', 'left out')}
        if new and r.get('ToolsHost'):   # told before sending, where this computer can tell
            turned.update(refusals(rclone, r, env, host, sysname, name, [p for p in new if 'Cover Art/' not in p], tmp_have))
            no = {(p.rpartition('/')[0], _stem(p)) for p in turned}
            new = [p for p in new if p not in turned and not ('Cover Art/' in p and (p.rpartition('Cover Art/')[0].rstrip('/'), _stem(p)) in no)]
        totals[0] += len(new)
        totals[1] += len(got)
        say(f"  {sysname}: {len(new)} new, {len(got)} already on the server" + (f', {there} waiting there to be added' if there else ''))
        for p in got[:SHOW_GOT]:
            differs = have.get(p, -1) >= 0 and have[p] != mine[p]
            say(f"    Already on the server: {p}" + (f'  (as {fate[p][1]})' if p in fate else '  (a different size there; left as it is)' if differs else ''))
        if len(got) > SHOW_GOT:
            say(f"    ... and {len(got) - SHOW_GOT} more already on the server")
        for p in sorted(p for p in turned if 'Cover Art/' not in p):
            rejected += 1
            say(f'    Rejected: {p} ({turned[p]})')
        send += [name + '/' + p for p in new]
        known = {f[1] for f in fate.values() if f[0] == 'there'}   # (games of ours under the host's own names)
        only = [p for p in sorted(have) if p not in mine and name + '/' + p not in known]
        if mirror and only and turned:
            keep = kept_there(rclone, r, env, sysname, name, turned, only)
            for p in only:
                if p in keep and 'Cover Art/' not in p:
                    say(f'    Mirror leaves it there: {p} (your version of it was rejected)')
            only = [p for p in only if p not in keep]
        if mirror and only:   # a picture goes only with its game
            stays = {(p.rpartition('/')[0], _stem(p)) for p in set(have) - set(only) if 'Cover Art/' not in p}
            only = [p for p in only if 'Cover Art/' not in p or (p.rpartition('Cover Art/')[0].rstrip('/'), _stem(p)) not in stays]
        extra += [name + '/' + p for p in only]
    if send:
        with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(send) + '\n')
            listfile = f.name
        try:
            # copy, never sync (to a ROM tools host this is only the device's own arrivals folder); --ignore-existing: a file the server got meanwhile is not overwritten either
            args = ['copy', root, remote_path(r), '--files-from-raw', listfile, '--no-traverse'] + ([] if r.get('ToolsHost') else ['--ignore-existing']) + [
                    '--checkers', '8', '--stats', '30s', '--stats-one-line', '--stats-log-level', 'NOTICE',
                    '--log-level', 'INFO'] + (['--dry-run'] if plan else [])
            code, hint = 0, ''
            few, many = [p for p in send if not small_there(r, os.path.join(root, p))], [p for p in send if small_there(r, os.path.join(root, p))]
            for some, at_once in ((many, MANY), (few, 4)):
                if some and not code:
                    with open(listfile, 'w', encoding='utf-8', newline='\n') as f:
                        f.write('\n'.join(some) + '\n')
                    code, hint = run_rclone(rclone, args + ['--transfers', str(at_once)], sender)
        finally:
            os.remove(listfile)
        if code:
            warn(f"Push to {title(r)} failed (rclone exit code {code})." + (f' {hint}' if hint else ''))
            return 1
        if not plan:
            from .badges import add, earn
            earn('push', *(['globe'] if is_outside(r) else []))
            add('santa', len({p.rpartition('/')[0] + '/' + _stem(p) for p in send if 'Cover Art/' not in p}), 1000)
    if failed:
        warn(f"Push to {title(r)}: could not check {', '.join(failed)}; nothing was sent for them.")
        return 1
    refused = False
    if mirror and extra:
        say(f"  Mirror: {C.many(len(extra), 'file', sep='')} there that the collection no longer has:")
        for p in extra:
            say(f'    {"Would delete" if plan else "To delete"}: {p}')
        if not plan:
            ok = False
            if r.get('ToolsHost'):
                refused = not delete_on_host(rclone, r, env, extra)
            elif not mirror_pw_set():
                refused = True
                warn('Nothing was deleted: deletes need a mirror password, and none is set yet (romtools remote mirror-password, '
                     'or the window\'s Edit..., "Mirror password..." button).')
            else:
                pw = os.environ.get('ROM_MIRROR_PASSWORD')
                if not pw and can_ask():
                    try:
                        pw = getpass.getpass(f"  Mirror password to delete these {C.many(len(extra), 'file', sep='')} on {title(r)}: ")
                    except EOFError:
                        pw = ''
                ok = check_mirror_pw(pw)
                refused = not ok
                if not ok:
                    warn('Nothing was deleted: ' + ('the mirror password is not right.' if pw else 'no mirror password was given.'))
            if ok:
                with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8', newline='\n') as f:
                    f.write('\n'.join(extra) + '\n')
                    listfile = f.name
                try:
                    code, hint = run_rclone(rclone, ['delete', remote_path(r), '--files-from-raw', listfile, '--no-traverse', '--log-level', 'INFO'], env)
                finally:
                    os.remove(listfile)
                if code:
                    warn(f"Mirror on {title(r)}: deleting failed (rclone exit code {code})." + (f' {hint}' if hint else ''))
                    return 1
                say(f'  Deleted {C.many(len(extra), "file", sep="")} there.')
    elif mirror:
        say('  Mirror: the server has nothing the collection lacks.')
    finished(r, 'Push to', f"{totals[0]} {'would be sent' if plan else 'sent'}, {totals[1]} already on the server" + (f', {waiting} waiting there to be added' if waiting else '')
        + (f', {rejected} rejected' if rejected else '') + (' (preview only: nothing was sent).' if plan else '.'))
    return 1 if refused else 0


def test(r, accept=None):
    rclone = need_rclone()
    say(f'Testing {describe(r)}')
    if not trust(r, accept):
        return 1
    env = rclone_env(r, rclone)
    from . import deck
    kind = deck.of_server(r)
    if kind:   # a Steam Deck: where its games are is looked up, and saved
        try:
            r = dict(r, Path=deck.settle(r, kind, rclone, env))
        except SystemExit as e:
            warn(str(e))
            return 1
    res = subprocess.run([rclone, 'lsf', remote_path(r), '--max-depth', '1', '--dirs-only'] + NO_CONFIG, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if res.returncode:
        text = (res.stderr or '').lower()
        if 'directory not found' in text or 'file does not exist' in text:
            say(f"  Logged in; {r.get('Path') or '.'} does not exist yet there: the first push makes it.")
            return 0
        hint = next((h for pat, h in HINTS if re.search(pat, text)), None)
        why = kicked(r, rclone, env) if hint == HINTS[0][1] else ''
        if why:
            warn(why)
            return 1
        if hint == HINTS[0][1] and r.get('ToolsHost'):
            hint = ('The host refused the login: check its home password, or pair with it (Pair...).' if needs_pairing(r) else
                    'The host refused the login: its window says why. If this computer was removed there, pair again (Pair...).')
            if is_outside(r):
                hint += ' You are outside its network: it may be for its own network only (on the host: How to act Boffo, Let devices in from the internet too).'
        warn(f"Could not log in or list {r.get('Path') or '.'}: {(res.stderr or '').strip().splitlines()[-1:]}" + (f' {hint}' if hint else ''))
        return 1
    dirs = [d.rstrip('/') for d in res.stdout.splitlines() if d.strip()]
    talk = greet(r, rclone, env)
    if talk:
        talk.join()
        if version_of(r):
            say(f'  Its ROM tools: version {version_of(r)}.')
    say(f"  Logged in; {r.get('Path') or '.'} holds {C.many(len(dirs), 'folder', sep='')}" + (f": {', '.join(dirs[:12])}" + (' ...' if len(dirs) > 12 else '') if dirs else '') + '.')
    return 0


# ------------------------------------------------------------------ command line
def add_parser(sub):
    p = sub.add_parser('remote', help='Your own collection on your own server or handheld, over SFTP: save remotes, push to them.',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['get-rclone', 'add', 'list', 'remove', 'test', 'push', 'make-key', 'send-key', 'pair', 'mirror-password', 'missing', 'games', 'pull', 'connect', 'message'])
    p.add_argument('--text', help='message: what to say on the board of a ROM tools host.')
    p.add_argument('--all', action='store_true', help='push, pull: every saved server that can be reached, one after the other, instead of one NAME.')
    p.add_argument('--except', action='append', default=[], dest='leave_out', metavar='NAME', help='with --all: not this server (can be given more than once).')
    p.add_argument('--to', default='', metavar='DEVICE', help='message: only for this device of the board, or "server" (default: everybody).')
    p.add_argument('--log', default='', metavar='FILE', help='message: sends the log of a run too: "last" for the newest, or a .log file.')
    p.add_argument('--save-log', default='', metavar='ID', help='message: saves the log that came with a message here (connect names the ID), and leaves none.')
    p.add_argument('--stdin-guard', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('name', nargs='?', help='The remote (for add, remove, test and push).')
    p.add_argument('--nickname', help='add: a name to show for it, such as "Living room NAS" ("" for none).')
    p.add_argument('--host', help='add: the server or handheld (a name or address).')
    p.add_argument('--port', type=int, help='add: its SSH port (default 22; 2022 for a ROM tools host).')
    p.add_argument('--tools-host', action='store_true', help='add: the server is a computer hosting with these tools (romtools host start); no user or folder needed.')
    p.add_argument('--user', help='add: the user to log in as.')
    p.add_argument('--path', help='add: the folder there for the collection, e.g. /srv/roms or /mnt/SDCARD/Roms.')
    p.add_argument('--key', help='add: log in with this SSH private key file (recommended); send-key: the key to send.')
    p.add_argument('--allow-push', action='store_true', help='send-key: let the key change files there too (default: pull only, it can only read).')
    p.add_argument('--agent', action='store_true', help='add: log in with the keys ssh-agent holds.')
    p.add_argument('--password', action='store_true', help='add: log in with a password (asked for each run, or ROM_SFTP_PASSWORD; never saved).')
    p.add_argument('--auto-push', action='store_true', help='add: offer to push to it at the end of every update run (it asks first).')
    p.add_argument('--no-auto-push', action='store_true', help='add: stop offering that.')
    p.add_argument('--only', action='append', default=[], help='add: just these systems (saved); push, pull, games, missing: just these, this time.')
    p.add_argument('--trust', action='store_true', help="test, pair: trust the server's key without asking (check its fingerprint first).")
    p.add_argument('--mirror', action='store_true', help='push: afterwards also delete there what the collection no longer has (in the '
                   'systems pushed); lists it and asks for your mirror password. Never saved, never automatic.')
    p.add_argument('--plan', action='store_true', help='push, pull: list what would be sent or fetched; change nothing.')
    p.add_argument('--pick', metavar='FILE', help='pull: just the games in this list (one a line: <system folder>/<file>), whatever the rules say; they go on your always-keep list. With --all: from every server that has some of them.')
    p.add_argument('--genre', action='append', default=[], metavar='GENRE', help='pull: only games of these genres, such as Puzzle or "Role-playing,Racing" (see docs/servers.md; '
                   'Unknown: games whose genre is not known). Your rules count as well.')
    p.add_argument('--split', action='store_true', help='pull (experimental): fetch from your other servers at the same time, the ones that have the same games; with --all, from every server at once.')
    p.add_argument('--no-art', action='store_true', help='pull: no cover art.')
    from .takein import add_rules
    add_rules(p)   # pull and games follow this computer's rules
    p.add_argument('--target', help='Where the collection is (default: the one you chose).')
    p.set_defaults(func=run)
    return p


def _systems(values):
    return [s.strip().upper() for v in values for s in v.split(',') if s.strip()]


def _run_all(a):
    """push --all and pull --all."""
    from . import everywhere
    if a.action not in ('push', 'pull') or not a.all:
        raise SystemExit('--all is for remote push and remote pull; --except goes with it.')
    if a.name or a.mirror or a.pick and a.action != 'pull':
        raise SystemExit(f"--all is every server{', so leave out the name' if a.name else ''}." + (' Mirror one server at a time: it deletes.' if a.mirror else ' --pick is for remote pull.' if a.pick else ''))
    if a.target:
        C.require_target(a.target)
    only = _systems(a.only)
    system_folders(only)   # stops on an unknown system

    def one(r, what):
        """--only narrows each server's own systems here: it never adds one."""
        some = [s for s in only if not r.get('Systems') or s in r['Systems']]
        if only and not some:
            RESULTS[r['Name']] = f"nothing to do: it is only for {', '.join(r['Systems'])}."
            return 0
        return what(some)
    if a.action == 'push':
        return everywhere.run('push', a.leave_out, lambda r: one(r, lambda some: push(r, some, a.plan)))
    from . import pull as PL
    C.require_target()
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    C.apply_region_options(a)
    if not a.plan:
        C.hold_collection()

    def together(rs):
        from . import split as SP
        some = [(r, [s for s in only if not r.get('Systems') or s in r['Systems']]) for r in rs]
        for r, x in some:
            if only and not x:
                RESULTS[r['Name']] = f"nothing to do: it is only for {', '.join(r['Systems'])}."
        try:
            return PL.pull_all([(r, x) for r, x in some if x or not only], a)
        except Exception as e:   # (what was fetched already is added by the pull that follows)
            SP.trouble(f'{type(e).__name__}: {e}')
            return None
    split, a.split = a.split, False   # (when it does go one after the other, that is the usual way)
    return everywhere.run('pull', a.leave_out, lambda r: one(r, lambda some: PL.pull(r, some, a)), together if split else None)


def run(a):
    if a.split and a.action != 'pull':
        raise SystemExit('--split is for remote pull.')
    if a.genre and (a.action != 'pull' or a.pick):
        raise SystemExit('--genre is for remote pull' + (', without --pick: that fetches just the games you picked.' if a.pick else '.'))
    if a.action == 'get-rclone':
        return get_rclone()
    if a.action == 'mirror-password':
        return mirror_password_cmd()
    if a.action == 'make-key':
        return make_key_cmd()
    if a.action == 'list':
        rs = read_remotes()
        say('\n'.join(describe(r) for r in rs) if rs else 'No remotes saved yet: romtools remote add NAME --host ... --user ... --path ...')
        say(f'rclone: {rclone_exe() or "not found (romtools remote get-rclone)"}')
        return 0
    if a.all or a.leave_out:
        return _run_all(a)
    if not a.name:
        raise SystemExit(f'remote {a.action} needs the remote\'s name.')
    if a.action == 'remove':
        r = get_remote(a.name)
        delete_remote(r['Name'])
        say(f'Forgot {title(r)} (its server key stays in {KNOWN_HOSTS}).')
        return 0
    if a.action == 'add':
        old = next((r for r in read_remotes() if r['Name'].lower() == a.name.lower()), {})
        r = dict(old) or {'Name': a.name, 'Port': 22, 'Path': '', 'AutoPush': False, 'Systems': [], 'Key': '', 'Agent': False}
        for k, v in (('Host', a.host), ('Port', a.port), ('User', a.user), ('Path', a.path)):
            if v is not None:
                r[k] = v
        if a.tools_host:
            r.update(ToolsHost=True, User='collection', Path='', Port=a.port or (old.get('Port') if old.get('ToolsHost') else None) or 2022)
        elif a.user:
            r['ToolsHost'] = False
        r['Nickname'] = clean_nickname(r.get('Nickname') if a.nickname is None else a.nickname, a.name)
        if a.key:
            r['Key'], r['Agent'] = os.path.abspath(os.path.expanduser(a.key)), False
        elif a.agent:
            r['Key'], r['Agent'] = '', True
        elif a.password:
            r['Key'], r['Agent'] = '', False
        if a.auto_push or a.no_auto_push:
            r['AutoPush'] = bool(a.auto_push)
        if a.only:
            r['Systems'] = [] if _systems(a.only) == ['ALL'] else _systems(a.only)
            from .update import ALL
            bad = [s for s in r['Systems'] if s not in ALL]
            if bad:
                raise SystemExit(f"Unknown system(s): {', '.join(bad)}. Use: {' '.join(ALL)}")
        missing = [k for k in ('Host', 'User') if not r.get(k)]
        if missing:
            raise SystemExit(f"remote add {a.name} needs --{' and --'.join(m.lower() for m in missing)}.")
        if r.get('Key') and not os.path.isfile(r['Key']):
            raise SystemExit(f"No key file at {r['Key']}.")
        r['Name'] = old.get('Name', a.name)
        save_remote(r)
        say(('Changed ' if old else 'Saved ') + describe(r))
        if not known_keys(r):
            say(f"Next: romtools remote test {r['Name']} (checks the login and asks you to trust the server's key).")
        return 0
    if a.target:
        C.require_target(a.target)
    r = get_remote(a.name)
    if a.action == 'test':
        return test(r, True if a.trust else None)
    if a.action == 'send-key':
        return send_key(r, a.key, a.allow_push)
    if a.action == 'pair':
        return pair(r, True if a.trust else None)
    if a.action in ('connect', 'message'):
        from . import board as B
        return B.connect(r, a.stdin_guard) if a.action == 'connect' else B.message(r, a.text, a.to, a.log, a.save_log)
    if a.action == 'missing':
        return missing_there(r, _systems(a.only))
    if a.action in ('games', 'pull'):
        from . import pull as PL
        C.require_target()
        C.apply_keep_options(a)
        C.apply_dat_options(a)
        C.apply_region_options(a)
        if a.action == 'games':
            return PL.games(r, _systems(a.only), a)
        if not a.plan:
            C.hold_collection()
        return PL.pull(r, _systems(a.only), a)
    if a.action == 'push':
        return push(r, _systems(a.only), a.plan, a.mirror)
    return 1
