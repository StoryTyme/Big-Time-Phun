"""Shared by the ROM tools.

Keeps a local copy of the game databases (No-Intro for cartridge systems,
Redump for disc systems, libretro genre lists), names games, ranks regions,
applies the category rules and reads the settings and lists. The PowerShell scripts
of the versions before 2.0.0 (retired) used the same files.

Text comparisons ignore case unless noted, as PowerShell's do.
"""

import csv
import datetime as _dt
import io
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

# tools/roms: the databases live here (your own files are in
# USER_DIR, below)
TOOLS_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IS_WINDOWS = os.name == 'nt'


def _no_console_windows():
    """Started without a console (from the window), every program with a console of its own would open one: 7-Zip, git, rclone...
    They get none, unless a call asks for a console window (creationflags)."""
    import ctypes
    import subprocess
    if ctypes.windll.kernel32.GetConsoleCP():
        return   # in a console: they share it
    start = subprocess.Popen.__init__

    def quietly(self, *a, creationflags=0, **k):
        # without a console, a program is not given this one's output by itself: its lines would be lost
        for name in ('stdout', 'stderr'):
            if len(a) < 2 and k.get(name) is None:
                try:
                    k[name] = getattr(sys, f'__{name}__').fileno()
                except (AttributeError, OSError, ValueError):   # (the window itself: it has none)
                    pass
        if not creationflags & (subprocess.CREATE_NEW_CONSOLE | subprocess.DETACHED_PROCESS):
            creationflags |= subprocess.CREATE_NO_WINDOW   # (also beside a priority: 7-Zip gets a lower one)
        start(self, *a, creationflags=creationflags, **k)
    subprocess.Popen.__init__ = quietly


if IS_WINDOWS:
    _no_console_windows()
IS_MAC = sys.platform == 'darwin'

I = re.IGNORECASE


# Game names hold characters the Windows code page lacks: printing one must never stop a run. Output that goes to
# a file or the GUI (not a console) is UTF-8, which the GUI reads.
for _s in (sys.stdout, sys.stderr):
    try:
        if _s.isatty():
            _s.reconfigure(errors='replace')
        else:
            _s.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError, OSError):
        pass


_print_lock = __import__('threading').Lock()   # several threads may report at once: one whole line each


def warn(msg):
    with _print_lock:
        print(f'WARNING: {msg}', file=sys.stderr, flush=True)
        if os.environ.get('ROM_ROLLUP'):   # (the box at the end of the run doesn't call that all clear)
            from .rollup import note
            note('warned')


def many(n, one, more='', sep=','):
    """"1 game", "3 games". sep='': the progress bar reads that number."""
    return f"{f'{n:,}' if sep else n} {one if n == 1 else more or one + 's'}"


def say(msg=''):
    with _print_lock:
        print(msg, flush=True)


def draws(text):
    """Can this screen show it? (Some only know plain letters.)"""
    try:
        text.encode(getattr(sys.stdout, 'encoding', None) or 'ascii')
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def box(name, freezer=False):
    """A system's heading in the log. Its letters are spaced out: that makes every name an odd length, so each sits exactly in the middle.
    A step that works under the same heading already (run_tool's under) doesn't write it again.
    freezer: its games go in cold storage, so a freezer stands beside it."""
    if os.environ.get('ROM_UNDER') == name:
        return
    side = '=' * 29
    for art, cold in zip(PICTURES[picture(name)], FREEZER):
        if freezer:
            art = [a + b for a, b in zip(art, cold)]
        text = f"\n{side}   {art[0]}\n={' '.join(name).center(27)}=   {art[1]}\n{side}   {art[2]}"
        if draws(text):
            break
    say(text)


# beside a system's heading: closed shapes, each three rows of nine; and in plain letters, for a screen that only knows those
PICTURES = {
    'cartridge': (('┌───────┐', '│ ┌───┐ │', '└─┴┴┴┴┴─┘'), ('+-------+', '| [===] |', '+-|||||-+')),
    'disc': (('╭───────╮', '│  (o)  │', '╰───────╯'), ('+-------+', '|  (o)  |', '+-------+')),
    'handheld': (('┌───────┐', '│+ ▐█▌ o│', '└───────┘'), ('+-------+', '|+[===]o|', '+-------+')),
    'arcade': (('┌───────┐', '│ ▐███▌ │', '├─o─┬─o─┤'), ('+-------+', '| [===] |', '+-o-+-o-+')),
    'computer': (('┌───────┐', '│ ▐███▌ │', '╘═══════╛'), ('+-------+', '| [===] |', '+:::::::+')),
}


FREEZER = (('       ╔═══╤═══╗', '  >>>  ║ * │ * ║', '       ╚═══╧═══╝'), ('       +===+===+', '  >>>  | * | * |', '       +===+===+'))
FRIDGE = (('╔═══════════╗', '║  *  *  *  ║', '╟───────────╢', '║▐ ┌─┐ ┌─┐  ║', '║▐ └┴┘ └┴┘  ║', '╚═══════════╝'),
          ('+===========+', '|  *  *  *  |', '+-----------+', '|[ +-+ +-+  |', '|[ |_| |_|  |', '+===========+'))


def fridge(*lines):
    """What opens the log of cold storage: a fridge, with up to four lines of text beside it."""
    for art in FRIDGE:
        text = '\n'.join(f'  {a}   {t}'.rstrip() for a, t in zip(art, ('',) + lines + ('',) * 5))
        if draws('\n'.join(art)):
            break
    say('\n' + text)


def grid(heads, rows, total=None):
    """A table for the log, as lines: a name, then numbers in the middle of their cells."""
    show = rows + ([total] if total else [])
    digits = [max(len(r[i]) for r in show) for i in range(len(heads))]
    wide = [max(d, len(h)) for d, h in zip(digits, heads)]
    wide = [wide[0]] + [w + (w - len(h)) % 2 for w, h in zip(wide[1:], heads[1:])]
    row = lambda r: '│ ' + ' │ '.join([r[0].ljust(wide[0])] + [x.rjust(d).center(w) for x, d, w in zip(r[1:], digits[1:], wide[1:])]) + ' │'
    edge = lambda x: x[0] + x[1].join('─' * (w + 2) for w in wide) + x[2]
    out = [edge('┌┬┐'), '│ ' + ' │ '.join([heads[0].ljust(wide[0])] + [h.center(w) for h, w in zip(heads[1:], wide[1:])]) + ' │', edge('├┼┤')] + [row(r) for r in rows]
    if total:
        out += [edge('├┼┤'), row(total)]
    out.append(edge('└┴┘'))
    return out if draws('\n'.join(out)) else [re.sub('[┌-┼]', '+', x.replace('─', '-').replace('│', '|')) for x in out]


# The parts of the Arcade folder: its name in an export and for cover art -> its folder there, one for each emulator
NO_RATINGS = ('PICO8', 'TIC80')   # nobody rates these games in numbers that say something: "only the top 50" leaves these systems whole
ARCADE_PARTS = {'FBNEO': 'FBNeo', 'MAME': 'MAME 2003-Plus', 'ATOMISWAVE': 'Atomiswave', 'NAOMI': 'Naomi', 'NAOMI2': 'Naomi 2'}


def picture(name):
    """Which picture goes with a system."""
    for kind, names in (('disc', 'PS1 PS2 SAT DC PCECD SCD 3DO NGCD GC'), ('handheld', 'GB GBC GBA WSC NDS 3DS LYNX GG POKEMINI NGP PSP'), ('computer', 'C64 MSX MSX2 AMIGA'),
                        ('arcade', 'ARCADE FBNEO MAME ATOMISWAVE NAOMI NAOMI2')):
        if name in names.split():
            return kind
    return 'cartridge'


def boxed(line):
    """The system a line of the log is the heading of ('' for the box's edges), or None for any other line."""
    t = line.strip()
    if len(t) > 29 and t[29:31] == '  ':   # (a picture stands beside it)
        t = t[:29]
    if len(t) == 29 and t[0] == t[-1] == '=':
        return '' if not t.strip('=') else t[1:-1].replace(' ', '')
    return None


# ------------------------------------------------------------------ your own files
# Your settings, sources file, exceptions, saved devices, export profiles, window picture and logs live in your user
# profile, so a new copy of the tools (a fresh zip, another folder) finds them. ROM_USER_DIR chooses another folder;
# a file named portable.txt in tools/roms keeps them in tools/roms (a copy on a USB stick).
PERSONAL_FILES = ('gui-settings.json', 'sources.txt', 'keep-titles.txt', 'extra-dats.txt', 'devices.json',
                  'export-profiles.json', 'custom-picture.png', 'pull-art.txt', 'export-art.txt')


def _user_dir():
    v = os.environ.get('ROM_USER_DIR', '').strip()
    if v:
        return os.path.abspath(os.path.expanduser(v))
    if os.path.exists(os.path.join(TOOLS_DIR, 'portable.txt')):
        return TOOLS_DIR
    return computer_dir()


def computer_dir():
    """Where a copy that isn't portable keeps them."""
    if IS_WINDOWS:
        return os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'romtools')
    if IS_MAC:
        return os.path.expanduser('~/Library/Application Support/romtools')
    return os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'romtools')


USER_DIR = _user_dir()
# logs: with the rest, except on Linux, where they go in the state folder as is usual there
LOG_DIR = os.path.join(USER_DIR, 'logs') if (IS_WINDOWS or IS_MAC or USER_DIR == TOOLS_DIR or os.environ.get('ROM_USER_DIR')) \
    else os.path.join(os.environ.get('XDG_STATE_HOME') or os.path.expanduser('~/.local/state'), 'romtools', 'logs')
_stuck = set()   # files that could not be moved: still read where they were


def user_file(name):
    """Where one of your own files is (PERSONAL_FILES)."""
    return os.path.join(TOOLS_DIR if name in _stuck else USER_DIR, name)


def _same_bytes(a, b):
    import filecmp
    return filecmp.cmp(a, b, shallow=False)


def move_personal_files():
    """Once: your own files from tools/roms (where versions before 1.14.0 kept them) to USER_DIR. Each is copied,
    checked, and only then removed from tools/roms. Returns what was moved."""
    import shutil
    if os.path.normcase(os.path.abspath(USER_DIR)) == os.path.normcase(os.path.abspath(TOOLS_DIR)):
        return []
    moved = []
    for name in PERSONAL_FILES:
        old, new = os.path.join(TOOLS_DIR, name), os.path.join(USER_DIR, name)
        if not os.path.isfile(old):
            continue
        try:
            if os.path.exists(new):
                if not _same_bytes(old, new):
                    # both: the one in your profile is used; the old one is renamed so it is not mistaken for it
                    os.replace(old, old + '.old')
                    warn(f'{name} is in {USER_DIR} already, which is the one used; the older copy in {TOOLS_DIR} '
                         f'was renamed {name}.old')
                else:
                    os.remove(old)
                continue
            os.makedirs(USER_DIR, exist_ok=True)
            shutil.copy2(old, new + '.part')
            if not _same_bytes(old, new + '.part'):
                raise OSError('the copy differs')
            os.replace(new + '.part', new)
            os.remove(old)
            moved.append(name)
        except OSError as e:
            _stuck.add(name)
            warn(f'Could not move {name} to {USER_DIR} ({e}); still using it in {TOOLS_DIR}')
    old_logs = os.path.join(TOOLS_DIR, 'logs')
    if os.path.isdir(old_logs) and os.path.normcase(old_logs) != os.path.normcase(LOG_DIR):
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
            for f in os.listdir(old_logs):
                if not os.path.exists(os.path.join(LOG_DIR, f)):
                    shutil.move(os.path.join(old_logs, f), os.path.join(LOG_DIR, f))
            os.rmdir(old_logs)
            moved.append('logs')
        except OSError:
            pass
    if moved:
        say(f"Your own files ({', '.join(moved)}) now live in {USER_DIR}, so new copies of the tools find them. "
            f"(They were in {TOOLS_DIR}.)")
    return moved


move_personal_files()
# The plan reports, saved checksums and import list: on this computer, beside the logs (the tools may be opened from another one)
REPORT_DIR = os.path.join(os.path.dirname(LOG_DIR), 'reports')


def copy_reports():
    """Once: the reports kept in tools/roms before 1.20.0. They are copied, not moved: each computer that opens these tools takes them."""
    import shutil
    old, part = os.path.join(TOOLS_DIR, 'reports'), f'{REPORT_DIR}.{os.getpid()}.part'
    if os.environ.get('ROM_USER_DIR', '').strip() or os.path.exists(REPORT_DIR) or not os.path.isdir(old):
        return
    try:
        shutil.copytree(old, part, ignore=shutil.ignore_patterns('hack-patches', '*.tmp'))
        os.rename(part, REPORT_DIR)
        say(f'Reports now live in {REPORT_DIR}, on this computer. (They were in {old}, and are copied from there.)')
    except (OSError, shutil.Error):
        shutil.rmtree(part, ignore_errors=True)   # (only plans and saved time: they are made again)


copy_reports()


# ------------------------------------------------------------------ doing several things at once
# Zipping, checksums and file reads let other threads run meanwhile, so a few at a time keep more of the
# computer busy (and hide the wait while a virus scanner checks each file opened). --threads / ROM_THREADS
# sets how many: 1 does one thing at a time.
def workers(heavy=False):
    """Threads for one step. Automatic: up to 8 (4 when each holds a big file or a disc's worth of space), never
    more than the computer's processors minus one. ROM_THREADS (--threads, the window's Settings tab) overrides it: a
    number is used as it is everywhere; max is one per processor (disc games stay at 4: each needs a disc's space)."""
    v = (os.environ.get('ROM_THREADS') or '').strip().lower()
    cpus = os.cpu_count() or 2
    if v == 'max':
        return max(1, min(4, cpus)) if heavy else max(1, cpus)
    if v.isdigit() and int(v) > 0:
        return int(v)
    return max(1, min(4 if heavy else 8, cpus - 1))


def readers(paths, heavy=False):
    """Threads for a step that mostly opens files. A virus scanner checks each new file the first time it is opened, some 10 ms in which
    this computer has little to do, so twice as many as workers(): only by itself (no number was asked for), from an SSD, and when what
    is in memory at once stays small."""
    n = workers(heavy)
    if heavy or n < 2 or len(paths) < 2 * n or (os.environ.get('ROM_THREADS') or 'auto').strip().lower() != 'auto':
        return n
    try:
        if sum(sorted((os.path.getsize(p) for p in paths), reverse=True)[:2 * n]) > 512 * 1024 ** 2:
            return n
        from .together import is_ssd
        return 2 * n if all(is_ssd(d) for d in {os.path.dirname(p) for p in (paths[0], paths[len(paths) // 2], paths[-1])}) else n
    except OSError:
        return n


def threads_arg(v):
    """--threads: a number of 1 or more, max (one per processor) or auto."""
    t = str(v).strip().lower()
    if t in ('max', 'auto') or (t.isdigit() and int(t) > 0):
        return t
    import argparse
    raise argparse.ArgumentTypeError("use a number (1 or more), max or auto")


def pmap(fn, items, n=None):
    """map(fn, items) on n threads (workers() by default), giving the results in order. Only a few items
    are started ahead of the one being handed back, so memory stays small."""
    n = workers() if n is None else n
    if n <= 1:
        for x in items:
            yield fn(x)
        return
    import collections
    import concurrent.futures
    pool = concurrent.futures.ThreadPoolExecutor(n)
    ahead = collections.deque()
    try:
        for x in items:
            ahead.append(pool.submit(fn, x))
            if len(ahead) >= n * 4:
                yield ahead.popleft().result()
        while ahead:
            yield ahead.popleft().result()
    finally:
        for f in ahead:
            f.cancel()
        pool.shutdown(wait=True)


# ------------------------------------------------------------------ remembered settings
# Choices (--dat-path, --keep-title-file...) are remembered on Windows as user environment
# variables; elsewhere they live in
# ~/.config/romtools/settings.json. A variable set in the environment wins.
PORTABLE = not os.environ.get('ROM_USER_DIR', '').strip() and os.path.exists(os.path.join(TOOLS_DIR, 'portable.txt'))


def _own_dir():
    """Windows, and ROM_USER_DIR was set just for this session (not for the whole account): what is remembered goes in that folder too, never into the
    account's settings, which the usual copy of these tools reads."""
    own = os.environ.get('ROM_USER_DIR', '').strip()
    if not own or not IS_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
            return os.path.normcase(os.path.expandvars(winreg.QueryValueEx(k, 'ROM_USER_DIR')[0]).strip()) != os.path.normcase(own)
    except OSError:
        return True


OWN_DIR = _own_dir()


def _config_file(account=False):
    if PORTABLE or OWN_DIR and not account:   # (what a copy on a drive remembers goes with it, not into the computer it is used on)
        return os.path.join(USER_DIR, 'settings.json')
    base = os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config')
    return os.path.join(base, 'romtools', 'settings.json')


def get_saved(name):
    if OWN_DIR:   # (its own first; not in there: what the account remembers, as from before the folder was chosen)
        import json
        try:
            with open(_config_file(), encoding='utf-8') as f:
                mine = json.load(f)
            if name in mine:
                return mine[name] or None
        except (OSError, ValueError, TypeError):
            pass
    return _account_saved(name)


def _account_saved(name):
    if IS_WINDOWS and not PORTABLE:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
                return winreg.QueryValueEx(k, name)[0] or None
        except OSError:
            return None
    import json
    try:
        with open(_config_file(True), encoding='utf-8') as f:
            return json.load(f).get(name) or None
    except (OSError, ValueError):
        return None


def set_saved(name, value):
    if IS_WINDOWS and not PORTABLE and not OWN_DIR:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment', 0, winreg.KEY_SET_VALUE) as k:
            if value is None:
                try:
                    winreg.DeleteValue(k, name)
                except OSError:
                    pass
            else:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
        return
    import json
    path = _config_file()
    data = {}
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        pass
    if value is None and not OWN_DIR:
        data.pop(name, None)
    else:
        data[name] = value   # (None in a folder of its own: forgotten there, whatever the account has)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def setting(name, default):
    """The process environment, else the remembered value, else the default."""
    v = os.environ.get(name) or get_saved(name)
    if OWN_DIR and v and v == _account_saved(name):   # (Windows gives every program the account's: the folder's own comes first)
        v = get_saved(name) or v
    return v.rstrip('\\/') if v else default


# ------------------------------------------------------------------ folders on a drive that has another letter now
PATH_SETTINGS = ('Target', 'HostTarget', 'Sources', 'Acquired', 'Workspace', 'SetsFolder', 'TopTarget', 'ThemesFrom', 'ManualsFrom')
_places = None


def drive_ids():
    """{'E:': the serial number of the volume there now} (Windows; elsewhere a drive keeps its name)."""
    out = {}
    if IS_WINDOWS:
        import ctypes
        k = ctypes.windll.kernel32
        old = k.SetErrorMode(1)   # (no "insert a disk" box for an empty card reader)
        try:
            bits = k.GetLogicalDrives()
            for i in range(26):
                d = f'{chr(65 + i)}:'
                n = ctypes.c_ulong()
                if bits >> i & 1 and k.GetDriveTypeW(ctypes.c_wchar_p(d + '\\')) in (2, 3) \
                        and k.GetVolumeInformationW(ctypes.c_wchar_p(d + '\\'), None, 0, ctypes.byref(n), None, None, None, 0) and n.value:
                    out[d] = n.value
        finally:
            k.SetErrorMode(old)
    return out


def drives_used(paths, before):
    """{letter: volume} of these folders, to find them again. A drive that isn't there now keeps what was known of it, also when
    another drive has its letter."""
    before, now, out = before if isinstance(before, dict) else {}, drive_ids(), {}
    for p in paths:
        p = str(p or '').strip()
        d = p[:2].upper()
        if now.get(d) and os.path.exists(p):
            out[d] = now[d]
        elif d in before:
            out.setdefault(d, before[d])
    return out


def same_path(a, b):
    return os.path.normcase(os.path.abspath(a)).rstrip('\\/') == os.path.normcase(os.path.abspath(b)).rstrip('\\/')


def found_again(path):
    """A saved folder that isn't there: where it is now, when its drive has another letter (told by the volume's serial number) or these
    tools moved along with it (a drive plugged into another computer). The path as it is when it can't be found."""
    global _places
    path = str(path or '')
    if _places is None:
        import json
        try:
            with open(user_file('gui-settings.json'), encoding='utf-8-sig') as f:
                s = json.load(f)
            _places = {'ToolsAt': str(s.get('ToolsAt') or ''), 'Drives': dict(s.get('Drives') or {}), 'Now': drive_ids()}
        except (OSError, ValueError, AttributeError, TypeError):
            _places = {'ToolsAt': '', 'Drives': {}, 'Now': {}}
    letter = path[:2].upper()
    serial = _places['Drives'].get(letter)
    other = serial and _places['Now'].get(letter) != serial
    moved = PORTABLE and _places['ToolsAt'] and not same_path(_places['ToolsAt'], TOOLS_DIR)
    if not path or not (other or moved) or os.path.exists(path):   # (only then looked at: a server that is off takes long to say so)
        return path
    if other:
        for d, n in _places['Now'].items():
            if n == serial and os.path.exists(d + path[2:]):
                return d + path[2:]
    if moved:
        was = _places['ToolsAt']
        import ntpath
        import posixpath
        m = ntpath if re.match(r'^[A-Za-z]:|^\\\\', was) else posixpath
        try:
            together = m.commonpath([m.normcase(was), m.normcase(path)])
            if m is ntpath or together.strip('/').count('/') >= 1:   # (/Volumes/STICK, /media/me/STICK: not the whole disk)
                new = os.path.normpath(os.path.join(TOOLS_DIR, *re.split(r'[\\/]', m.relpath(path, was))))
                if os.path.exists(new):
                    return new
        except ValueError:
            pass   # (on another drive)
    return path


def gui_saved(name):
    """A choice saved by the window (tools/roms/gui-settings.json), so the command line uses it too; else None."""
    import json
    try:
        with open(user_file('gui-settings.json'), encoding='utf-8-sig') as f:
            v = json.load(f).get(name)
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(v, str) or not v.strip():
        return None
    return ';'.join(found_again(p.strip()).rstrip('\\/') for p in v.split(';') if p.strip()) if name in PATH_SETTINGS else v.strip().rstrip('\\/')


def gui_regions():
    """The regions ticked in the window, best first; else the usual order."""
    import json
    try:
        with open(user_file('gui-settings.json'), encoding='utf-8-sig') as f:
            v = json.load(f).get('RegionOrder')
    except (OSError, ValueError, AttributeError):
        v = None
    return [x for x in v if x in KNOWN_REGIONS] if isinstance(v, list) else list(DEFAULT_REGION_ORDER)


# ------------------------------------------------------------------ paths
DEFAULT_DAT_DIR = os.path.join(TOOLS_DIR, 'dat')
SEED_DIR = os.path.join(TOOLS_DIR, 'dat-seed')
# Where the collection is written (ROM_TARGET, --target, or the window's choice). There is no default: no drive
# is assumed, and a command that needs one stops until you choose (require_target).
CURATED_ROOT = setting('ROM_TARGET', gui_saved('Target') or '')
# Temporary folder for unpacking archives (ROM_WORKSPACE, --workspace, or the window's choice): by default in your
# own app data folder, never on another drive
WORK_ROOT = setting('ROM_WORKSPACE', gui_saved('Workspace') or (
    os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'romtools', 'workspace') if IS_WINDOWS else
    os.path.join(os.path.expanduser('~'), '.cache', 'romtools', 'staging')))
# Keep unpacked sets in the workspace after a build (ROM_KEEP_UNPACKED=1, --keep-unpacked, or the window's
# Settings tab), so the next build skips unpacking them; they take as much space as the sets unpacked.
def _gui_flag(name):
    """A tick box saved by the window (gui-settings.json): True, else False."""
    import json
    try:
        with open(user_file('gui-settings.json'), encoding='utf-8-sig') as f:
            return json.load(f).get(name) is True
    except (OSError, ValueError, AttributeError):
        return False


# Faster disc zips (ROM_FAST_DISC_ZIP=1, --fast-zip, or the window's Settings tab): zip level 1 instead of 5
# (measured: disc builds about 15% quicker, zips about 13% bigger)
_fast = os.environ.get('ROM_FAST_DISC_ZIP')
FAST_DISC_ZIP = _fast.strip().lower() in ('1', 'true', 'yes') if _fast else _gui_flag('FastDiscZip')


def disc_zip_level():
    from . import fastzip   # (the optional add-on: faster than level 1, about as small as level 5)
    return fastzip.level(1 if FAST_DISC_ZIP else 5)


_keep = os.environ.get('ROM_KEEP_UNPACKED')
KEEP_UNPACKED = _keep.strip().lower() in ('1', 'true', 'yes') if _keep else _gui_flag('KeepUnpacked')
SOURCES_FILE = os.environ.get('ROM_SOURCES') or user_file('sources.txt')
# The main folder to build from (ROM_SETS; the window's Main folder to build from): the built-in source folders,
# Homebrew Downloads and the default Acquired ROMs are in it. No default: none until you choose one.
SETS_ROOT = setting('ROM_SETS', gui_saved('SetsFolder') or '')
if re.match(r'^[A-Za-z]:$', SETS_ROOT):
    SETS_ROOT += '\\'


def sets_paths(*names):
    """Folders in the main folder to build from (none when there is no sets folder)."""
    return [os.path.join(SETS_ROOT, n) for n in names] if SETS_ROOT else []


def split_paths(value):
    """Several folders in one setting or option: separated by ; (options may also be repeated)."""
    out, seen = [], set()
    for v in (value if isinstance(value, (list, tuple)) else [value]):
        for p in str(v or '').split(';'):
            p = p.strip().rstrip('\\/')
            if p and os.path.normcase(p) not in seen:
                seen.add(os.path.normcase(p))
                out.append(p)
    return out


# Where you put games you acquire, in any subfolders and under any names: one or more folders (the first gets new system folders and imported links)
# (only read, never made: none when there is no sets folder and none was chosen)
ACQUIRED_ROOTS = split_paths(setting('ROM_ACQUIRED', gui_saved('Acquired') or (os.path.join(SETS_ROOT, 'Acquired ROMs') if SETS_ROOT else '')))
ACQUIRED_ROOT = ACQUIRED_ROOTS[0] if ACQUIRED_ROOTS else ''
HOMEBREW_ROOT = os.path.join(SETS_ROOT, 'Homebrew Downloads') if SETS_ROOT else ''


def is_drive_root(path):
    """True for a whole drive or share (D:\\, E:, /, \\\\server\\share): never a collection folder."""
    p = str(path or '').strip()
    if re.match(r'^[A-Za-z]:[\\/]?$', p):
        return True
    a = os.path.abspath(p)
    return os.path.dirname(a.rstrip('\\/') or a) == a.rstrip('\\/') or os.path.dirname(a) == a


def drive_text(path):
    """Which drive a folder is on, for the run summary: "drive D: 'ROMS' (removable, 73 GB free of 120 GB)"."""
    a = os.path.abspath(path)
    probe = a
    while not os.path.exists(probe) and os.path.dirname(probe) != probe:
        probe = os.path.dirname(probe)
    anchor = os.path.splitdrive(a)[0] + os.sep if IS_WINDOWS else probe
    if not IS_WINDOWS:
        while anchor != os.path.dirname(anchor) and not os.path.ismount(anchor):
            anchor = os.path.dirname(anchor)
    kind, label = '', ''
    if IS_WINDOWS:
        try:
            import ctypes
            k32 = ctypes.windll.kernel32
            kind = {2: 'removable', 3: 'internal', 4: 'network', 5: 'CD/DVD', 6: 'RAM disk'}.get(k32.GetDriveTypeW(ctypes.c_wchar_p(anchor)), '')
            buf = ctypes.create_unicode_buffer(261)
            if k32.GetVolumeInformationW(ctypes.c_wchar_p(anchor), buf, 261, None, None, None, None, 0):
                label = buf.value
        except (OSError, AttributeError, ValueError):
            pass
    try:
        u = shutil.disk_usage(probe)
        space = f'{u.free / 1e9:,.0f} GB free of {u.total / 1e9:,.0f} GB'
    except OSError:
        space = ''
    name = f"drive {anchor.rstrip(chr(92))}" if IS_WINDOWS else anchor
    extra = ', '.join(x for x in (kind, space) if x)
    return name + (f" '{label}'" if label else '') + (f' ({extra})' if extra else '')


NO_TARGET = ("No collection folder chosen, so nothing was done. Choose one in the window (Collection tab: Your collection; it is "
             "remembered), or run update --target <folder>, or set ROM_TARGET. A folder, not a whole drive.")


def require_target(target=None, announce=True):
    """The collection folder, or stop: there is no default drive. A whole drive is refused. Says once per run where
    it is (\"Collection: D:\\Curated ROMs on drive D: 'ROMS' (removable, ...)\") so a wrong pick shows."""
    global CURATED_ROOT
    t = (target or CURATED_ROOT or '').strip()
    if not t:
        raise SystemExit(NO_TARGET)
    if is_drive_root(t):
        raise SystemExit(f"The collection folder can't be a whole drive ({t}): choose a folder on it, such as "
                         f"{os.path.join(t.rstrip(chr(92) + '/') + os.sep, 'Curated ROMs')}.")
    t = os.path.abspath(t).rstrip('\\/')
    CURATED_ROOT = t
    os.environ['ROM_TARGET'] = t
    if announce and not os.environ.get('ROMTOOLS_TARGET_SHOWN'):
        say(f'Collection: {t} on {drive_text(t)}')
        os.environ['ROMTOOLS_TARGET_SHOWN'] = '1'   # the steps a run starts don't say it again
    return t
ACQUIRED_COLUMN = 'Manually Acquired'


class Options:
    """What the shared code needs from a script's options (set by apply_* below)."""
    dat_dir = setting('ROM_DAT_PATH', DEFAULT_DAT_DIR)
    max_age_days = 30
    hub_max_age_days = 7
    refresh_dats = False
    extra_dat_file = setting('ROM_EXTRA_DATS', user_file('extra-dats.txt'))
    keep_title_file = setting('ROM_KEEP_TITLES', user_file('keep-titles.txt'))
    keep_titles = []
    drop_categories = []
    drop_multipacks = False
    region_order = ['USA', 'Japan', 'Europe']


O = Options
_refreshed = set()        # files already downloaded in this run
_down_hosts = set()       # sites that failed in this run: not asked again
_seed_restored = False


def genre_dir():
    return os.path.join(O.dat_dir, 'genre')


def replace(part, path):
    """os.replace, tried for two seconds: on Windows another program (a virus scanner, or these tools) may have the file open for a moment."""
    for i in range(40):
        try:
            return os.replace(part, path)
        except PermissionError:
            if i == 39 or not os.path.exists(part):
                raise
            time.sleep(0.05)


class only_one:
    """with only_one(path): one program at a time does what follows with that file. Waits 10 seconds at most, then goes on without."""
    def __init__(self, path, wait=10):
        import hashlib
        import tempfile
        self.wait, self.f = wait, None
        self.lock = os.path.join(tempfile.gettempdir(), 'romtools-' + hashlib.sha256(os.path.normcase(os.path.abspath(path)).encode('utf-8', 'replace')).hexdigest()[:16] + '.lock')

    def __enter__(self):
        end = time.time() + self.wait
        while True:
            try:
                self.f = self.f or open(self.lock, 'a+b')
                if IS_WINDOWS:
                    import msvcrt
                    self.f.seek(0)
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                if time.time() > end:
                    return self
                time.sleep(0.02)

    def __exit__(self, *_):
        if self.f:
            self.f.close()   # (which lets go of it)


def mkdir(path):
    if path:
        os.makedirs(path, exist_ok=True)


def under(path, root):
    """True when path is inside root (or is root), case ignored on Windows."""
    if not root or not path:
        return False   # no folder (e.g. no sets folder chosen) holds nothing
    p = os.path.normcase(os.path.abspath(path))
    r = os.path.normcase(os.path.abspath(root)).rstrip('\\/')
    return p == r or p.startswith(r + os.sep)


# ------------------------------------------------------------------ options shared by the scripts
def add_dat_args(p):
    p.add_argument('--dat-path', help='Where the downloaded game databases are kept. Remembered.')
    p.add_argument('--max-age-days', type=int, default=30, help='Download the databases again once older than this (default 30).')
    p.add_argument('--refresh-dats', action='store_true', help='Download all the databases again now.')
    p.add_argument('--extra-dat', action='append', default=[], metavar='SYS=LINK',
                   help='Another game database for a system, e.g. N64=https://example.com/n64.dat. Kept in your extra-databases file.')
    p.add_argument('--extra-dat-file', help='Your extra-databases file (default tools/roms/extra-dats.txt). Remembered.')


def add_keep_args(p):
    for cat in CATEGORIES:
        p.add_argument(f'--drop-{cat.lower()}', action='store_true', help=CATEGORY_HELP[cat])
    p.add_argument('--drop-multipacks', action='store_true', help='Leave out multi-packs ("2 Games in 1 - A + B") when you have A and B on their own, and unlicensed '
                        'N-in-1 multicarts ("52-in-1", and games split out of them); official compilations stay.')
    p.add_argument('--drop-all', action='store_true', help='All of the category switches above.')
    p.add_argument('--keep-title', action='append', default=[], metavar='TITLE',
                   help='Games to always keep, never left out for their kind. Added to your always-keep list.')
    p.add_argument('--keep-title-file', help='The file with your always-keep list (default tools/roms/keep-titles.txt). Remembered.')


def add_region_args(p):
    p.add_argument('--region', help='The region whose releases you want most (default USA). Any No-Intro region; PAL = Europe.')
    p.add_argument('--region-order', help='The whole order, best first, e.g. Europe,USA,Japan.')


def add_only_regions_arg(p):
    p.add_argument('--only-regions', action='store_true', help="Leave out games released in none of the regions of your order (without it, a game that exists "
                   'only elsewhere is kept). Your always-keep list stays, and so do translations into English, hacks and games of no known region.')


def split_list(values):
    out = []
    for v in values or []:
        out += [x.strip() for x in str(v).split(',') if x.strip()]
    return out


def apply_dat_options(a):
    O.max_age_days = a.max_age_days
    O.refresh_dats = bool(a.refresh_dats)
    if a.dat_path:
        new = os.path.abspath(a.dat_path).rstrip('\\/')
        mkdir(new)
        if not same_path(new, O.dat_dir) and os.path.isdir(O.dat_dir) and not any(n.startswith('pc - ') and n.endswith('.dat') for n in os.listdir(new)):
            say(f'Copying the databases from {O.dat_dir} to {new}')
            shutil.copytree(O.dat_dir, new, dirs_exist_ok=True)
        if not same_path(new, O.dat_dir):
            set_saved('ROM_DAT_PATH', new)
            say(f'Databases are kept in {new} from now on (saved as ROM_DAT_PATH)')
        O.dat_dir = new
    apply_extra_dats(a)


# ------------------------------------------------------------------ shipped databases (dat-seed)
def dat_key(rel):
    return re.sub(r' \(\d{8}-\d{6}\)\.dat$', '', rel, flags=I)


def seed_info():
    info = {}
    f = os.path.join(SEED_DIR, 'seed-info.txt')
    if os.path.exists(f):
        with open(f, encoding='utf-8') as fh:
            for line in fh:
                m = re.match(r'^(\d{4}-\d\d-\d\dT\S+)\t(.+)$', line.rstrip('\r\n'))
                if m:
                    t = m.group(1).replace('Z', '+00:00')
                    try:
                        info[m.group(2).replace('\\', os.sep)] = _dt.datetime.fromisoformat(t)
                    except ValueError:
                        pass
    return info


def _walk_files(root, pattern=None):
    for d, _, files in os.walk(root):
        for n in files:
            if pattern is None or re.search(pattern, n, I):
                yield os.path.join(d, n)


def restore_seed_dats():
    global _seed_restored
    if _seed_restored or not os.path.isdir(SEED_DIR):
        return
    _seed_restored = True
    root = O.dat_dir.rstrip('\\/')
    have = set()
    if os.path.isdir(root):
        have = {dat_key(os.path.relpath(f, root)).lower() for f in _walk_files(root, r'\.dat$')}
    info = seed_info()
    n = 0
    for f in _walk_files(SEED_DIR, r'\.dat$'):
        rel = os.path.relpath(f, SEED_DIR)
        if dat_key(rel).lower() in have:
            continue
        to = os.path.join(root, rel)
        mkdir(os.path.dirname(to))
        shutil.copyfile(f, to)
        if rel in info:
            ts = info[rel].timestamp()
            os.utime(to, (ts, ts))
        n += 1
    if n:
        when = max(info.values()) if info else None
        when = f' (packed {when.astimezone().strftime("%Y-%m-%d")})' if when else ''
        say(f'Using {many(n, "database")} shipped with the tools{when}; newer ones are downloaded when the internet works.')


def _host(url):
    try:
        return urllib.parse.urlparse(url).hostname or ''
    except ValueError:
        return ''


def set_host_down(url):
    _down_hosts.add(_host(url))


def host_down(url):
    return _host(url) in _down_hosts


def file_date(path):
    return _dt.datetime.fromtimestamp(os.path.getmtime(path)).strftime('%Y-%m-%d') if os.path.exists(path) else ''


def stale(path, days):
    if path in _refreshed:
        return False
    if O.refresh_dats:
        return True
    if not os.path.exists(path):
        return True
    return _dt.datetime.fromtimestamp(os.path.getmtime(path)) < _dt.datetime.now() - _dt.timedelta(days=days)


def download(url, to, user_agent='rom-tools/1.0', timeout=120):
    req = urllib.request.Request(url, headers={'User-Agent': user_agent})
    from . import slow
    with urllib.request.urlopen(req, timeout=timeout) as r, open(to, 'wb') as f:
        slow.pour(r, f, int(r.headers.get('Content-Length') or 0), 'Downloading', urllib.parse.unquote(url.split('?')[0].rstrip('/').rsplit('/', 1)[-1]), eta=True)


# ------------------------------------------------------------------ databases
DAT_SOURCE = 'https://github.com/dantob/auto-datfile-generator/releases/download/Daily_Rebuild/no-intro_parent-clone.zip'
DAT_NAMES = [
    'Nintendo - Nintendo Entertainment System (Headerless) (Parent',
    'Nintendo - Super Nintendo Entertainment System (Parent',
    'Nintendo - Game Boy (Parent',
    'Nintendo - Game Boy Color (Parent',
    'Nintendo - Game Boy Advance (Parent',
    'Sega - Mega Drive - Genesis (Parent',
    'Sega - 32X (Parent',
    'Nintendo - Nintendo 64 (BigEndian) (Parent',
    'NEC - PC Engine - TurboGrafx-16 (Parent',
    'NEC - PC Engine SuperGrafx (Parent',
    'Bandai - WonderSwan Color (Parent',
    'Bandai - WonderSwan (Parent',
    'Nintendo - Nintendo DS (Decrypted) (Parent',
    'Nintendo - Nintendo 3DS (Decrypted) (Parent',
    'Nintendo - New Nintendo 3DS (Decrypted) (Parent',
    'Nintendo - Nintendo 3DS (Encrypted) (Parent',
    'Nintendo - New Nintendo 3DS (Encrypted) (Parent',
    'Atari - Atari Lynx (LYX) (Parent',
    'Atari - Atari Lynx (LNX) (Parent',
    'Atari - Atari 2600 (Parent',
    'Atari - Atari 5200 (Parent',
    'Sega - Game Gear (Parent',
    'Sega - Master System - Mark III (Parent',
    'Sega - SG-1000 - SC-3000 (Parent',
    'Atari - Atari 7800 (BIN) (Parent',
    'Atari - Atari 7800 (A78) (Parent',
    'Coleco - ColecoVision (Parent',
    'Mattel - Intellivision (Parent',
    'GCE - Vectrex (Parent',
    'Fairchild - Channel F (Parent',
    'Nintendo - Pokemon Mini (Parent',
    'Commodore - Commodore 64 (Parent',
    'Microsoft - MSX (Parent',
    'Microsoft - MSX2 (Parent',
    'Atari - Atari Jaguar (J64) (Parent',
    'Atari - Atari Jaguar (ROM) (Parent',
    'Atari - Atari Jaguar (JAG) (Parent',
    'Atari - Atari Jaguar (COF) (Parent',
    'Atari - Atari Jaguar (ABS) (Parent',
    'Nintendo - Virtual Boy (Parent',
    'SNK - NeoGeo Pocket Color (Parent',
    'SNK - NeoGeo Pocket (Parent',
]
REDUMP_DATS = {
    'Sony - PlayStation': 'http://redump.org/datfile/psx/',
    'Sony - PlayStation 2': 'http://redump.org/datfile/ps2/',
    'Sega - Dreamcast': 'http://redump.org/datfile/dc/',
    'Sony - PlayStation Portable': 'http://redump.org/datfile/psp/',
    'Sega - Saturn': 'http://redump.org/datfile/ss/',
    'NEC - PC Engine CD & TurboGrafx CD': 'http://redump.org/datfile/pce/',
    'Sega - Mega CD & Sega CD': 'http://redump.org/datfile/mcd/',
    'Panasonic - 3DO Interactive Multiplayer': 'http://redump.org/datfile/3do/',
    'SNK - Neo Geo CD': 'http://redump.org/datfile/ngcd/',
    'Nintendo - GameCube': 'http://redump.org/datfile/gc/',
}
GENRE_URL = 'https://raw.githubusercontent.com/libretro/libretro-database/master/metadat/genre/'


def update_dats():
    """Downloads the databases when missing, out of date or --refresh-dats; never fatal when a copy exists."""
    mkdir(O.dat_dir)
    restore_seed_dats()
    update_redump_dats()
    update_whdload_dat()
    update_cart_dats()
    if 'nointro' in _refreshed:
        return
    have = [os.path.join(O.dat_dir, n) for n in os.listdir(O.dat_dir)
            if n.lower().startswith('pc - ') and n.lower().endswith('.dat') and not re.search(r'\((Redump|WHDLoad|libretro)\)\.dat$', n, I)]
    limit = _dt.datetime.now() - _dt.timedelta(days=O.max_age_days)
    fresh = (not O.refresh_dats and len(have) >= len(DAT_NAMES)
             and not [h for h in have if _dt.datetime.fromtimestamp(os.path.getmtime(h)) < limit])
    if fresh or (have and host_down(DAT_SOURCE)):
        return
    say('Downloading the No-Intro databases (about 100 MB)...')
    zpath = os.path.join(O.dat_dir, 'download.zip')
    try:
        download(DAT_SOURCE, zpath)
    except Exception as e:
        set_host_down(DAT_SOURCE)
        if os.path.exists(zpath):
            os.remove(zpath)
        if not have:
            raise RuntimeError(f'Could not download the No-Intro databases and there is no copy to fall back on (connect to the internet once): {e}')
        oldest = min(have, key=os.path.getmtime)
        warn(f'Could not download the No-Intro databases ({e}). Carrying on with the copies you have (oldest from {file_date(oldest)}).')
        _refreshed.add('nointro')
        return
    with zipfile.ZipFile(zpath) as z:
        for name in DAT_NAMES:
            entry = next((i for i in z.infolist() if os.path.basename(i.filename).startswith(name)), None)
            if not entry:
                warn(f'Not in the download: {name}')
                continue
            for old in os.listdir(O.dat_dir):
                if old.lower().startswith(f'pc - {name}'.lower()):
                    os.remove(os.path.join(O.dat_dir, old))
            with z.open(entry) as src, open(os.path.join(O.dat_dir, 'pc - ' + os.path.basename(entry.filename)), 'wb') as dst:
                shutil.copyfileobj(src, dst)
    os.remove(zpath)
    _refreshed.add('nointro')


def update_redump_dats():
    for name, url in REDUMP_DATS.items():
        path = os.path.join(O.dat_dir, f'pc - {name} (Redump).dat')
        if not stale(path, O.max_age_days):
            continue
        if host_down(url) and os.path.exists(path):
            continue
        say(f'Downloading the Redump database for {name}...')
        tmp = os.path.join(O.dat_dir, 'redump-download.zip')
        try:
            download(url, tmp)
            with zipfile.ZipFile(tmp) as z:
                e = next(i for i in z.infolist() if i.filename.lower().endswith('.dat'))
                text = z.read(e).decode('utf-8', 'replace')
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(re.sub(r'<!DOCTYPE[^>]*>', '', text, flags=I))
            _refreshed.add(path)
        except Exception as e:
            set_host_down(url)
            kept = f' Carrying on with the copy from {file_date(path)}.' if os.path.exists(path) else ''
            warn(f'Could not download the Redump database for {name}: {e}.{kept}')
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)


def update_whdload_dat():
    """The Amiga's games as WHDLoad archives (whdload.py)."""
    from . import whdload as W
    path = os.path.join(O.dat_dir, f'pc - {W.DAT}.dat')
    if not stale(path, O.max_age_days) or host_down(W.URL) and os.path.exists(path):
        return
    say('Downloading the WHDLoad database for the Amiga...')
    tmp = os.path.join(O.dat_dir, 'whdload-download.dat')
    try:
        download(W.URL, tmp)
        with open(tmp, encoding='utf-8', errors='replace') as f:
            n, text = W.convert(f.read())
        if n < 1000:
            raise ValueError('it is not the list it was')
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        _refreshed.add(path)
    except Exception as e:
        set_host_down(W.URL)
        kept = f' Carrying on with the copy from {file_date(path)}.' if os.path.exists(path) else ''
        warn(f'Could not download the WHDLoad database: {e}.{kept}')
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def update_cart_dats():
    """The games for PICO-8 and TIC-80 (carts.py), and those on disks for the Famicom (famidisk.py)."""
    from . import carts as K
    from . import famidisk as FD
    for system, name, url, least, convert in [(s, n, K.URL.format('PICO-8' if s == 'PICO8' else 'TIC-80'), 1000, lambda t, s=s: K.convert(t, s)) for s, n in K.DATS.items()] + [('FDS', FD.DAT, FD.URL, 300, FD.convert)]:
        path = os.path.join(O.dat_dir, f'pc - {name}.dat')
        if not stale(path, O.max_age_days) or host_down(url) and os.path.exists(path):
            continue
        say(f"Downloading the database for {name.split(' (')[0]}...")
        tmp = os.path.join(O.dat_dir, f'{system}-download.dat')
        try:
            download(url, tmp)
            with open(tmp, encoding='utf-8', errors='replace') as f:
                n, text = convert(f.read())
            if n < least:
                raise ValueError('it is not the list it was')
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(text)
            _refreshed.add(path)
        except Exception as e:
            set_host_down(url)
            kept = f' Carrying on with the copy from {file_date(path)}.' if os.path.exists(path) else ''
            warn(f"Could not download the database for {name.split(' (')[0]}: {e}.{kept}")
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)


def find_dat(name_start):
    restore_seed_dats()   # (a new copy of the tools has none unpacked yet)
    if os.path.isdir(O.dat_dir):
        for n in sorted(os.listdir(O.dat_dir)):
            if n.lower().startswith('pc - ') and name_start.lower() in n.lower():
                return os.path.join(O.dat_dir, n)
    return None


def parse_dat(path, apart=True):
    """The <game> elements of a Logiqx XML database. The MSX2's games get "(MSX2)" in their names: a dozen, such as Dragon Quest, have the very
    same name in the MSX database, and are other versions. apart: games filed together that you get both of are no versions of each other (apart.py)."""
    with open(path, 'rb') as f:
        data = f.read()
    data = re.sub(rb'<!DOCTYPE[^>]*>', b'', data, count=1)
    root = ET.fromstring(data)
    if MSX2_DAT.search(os.path.basename(path)):
        for g in root.findall('game'):
            for k in ('name', 'cloneof'):
                if g.get(k):
                    g.set(k, g.get(k) + ' (MSX2)')
    if apart:
        from . import apart as AP
        AP.split(root, path)
    return root


MSX2_DAT = re.compile(r'^pc - Microsoft - MSX2 \(Parent', I)
# A Sega CD game's version for the 32X (it needs both add-ons): a game of its own beside the plain one, as 32X cartridges are
CD_32X = re.compile(r'\((?:Sega|Mega)[- ]CD 32X\)', I)


def read_dat_games(name_start):
    """One database's games: dicts with Name, Parent, Title, Regions, Roms, Category."""
    file = find_dat(name_start)
    if not file:
        raise RuntimeError(f"No database for '{name_start}' in {O.dat_dir}")
    root = parse_dat(file)
    games = root.findall('game')
    clones = any(g.get('cloneof') for g in games)
    out = []
    for g in games:
        name = g.get('name', '')
        m = re.match(r'^[^(]*\(([^)]+)\)', name)
        regions = re.split(r',\s*', m.group(1)) if m else []
        title = re.sub(r'\s*\(.*$', '', name).strip()
        cat = g.findtext('category') or ''
        out.append({'Name': name, 'Parent': g.get('cloneof') or (name if clones else title + (' (32X)' if CD_32X.search(name) else '')), 'Title': title,
                    'Regions': regions, 'Roms': [r.attrib for r in g.findall('rom')], 'Category': cat})
    return out


def _has_ipl(f):
    """Whether an open disc image (its first track) has IPL.TXT in its top folder, which a Neo Geo CD starts from."""
    for size, skip in ((2048, 0), (2352, 16)):
        def sector(n, size=size, skip=skip):
            f.seek(n * size + skip)
            return f.read(2048)
        top = sector(16)
        if top[1:6] != b'CD001':
            continue
        at, left = int.from_bytes(top[158:162], 'little'), int.from_bytes(top[166:170], 'little')
        return any(re.search(rb'IPL\.TXT(;1)?', sector(at + i), I) for i in range(min(8, -(-left // 2048))))
    return False


def iso_system(path):
    """A disc image's (or a disc track's) system from its header, when it says: 'PSP' for a PSP UMD image,
    'SAT' for a Saturn disc (SEGA SEGASATURN at the start, in a 2048- or 2352-byte sector), 'PCECD' for a
    TurboGrafx-CD / PC Engine CD data track (PC Engine CD-ROM SYSTEM in its second sector), 'SCD' for a
    Sega CD / Mega-CD disc (SEGADISCSYSTEM at the start), '3DO' for a 3DO disc (its volume header at the start), 'NGCD' for a Neo Geo CD (its list of files to load, IPL.TXT), 'GC' for a GameCube disc, else None.
    A .chd is read too (chd_files.py)."""
    from .chd_files import open_disc
    from . import gc_files
    try:
        with open_disc(path) as f:
            start = f.read(0x8040)
            ngcd = _has_ipl(f)
    except OSError:
        return None
    first, head = start[:0x20], start[0x8000:0x8040]
    if gc_files.is_disc(first):
        return 'GC'
    if b'SEGA SEGASATURN' in (first[0:15], first[16:31]):
        return 'SAT'
    if re.match(rb'SEGA(DISC|BOOTDISC|DATADISC)', first) or re.match(rb'SEGA(DISC|BOOTDISC|DATADISC)', first[16:]):
        return 'SCD'
    if any(start[at:at + 7] == b'\x01ZZZZZ\x01' and start[at + 0x28:at + 0x2e].upper() == b'CD-ROM' for at in (0, 16)):
        return '3DO'
    if b'PC Engine CD-ROM SYSTEM' in start[:0x1400]:
        return 'PCECD'
    if head[1:6] == b'CD001' and head[8:16] == b'PSP GAME':
        return 'PSP'
    if ngcd:
        return 'NGCD'
    return None


# ------------------------------------------------------------------ your extra databases
EXTRA_SYSTEMS = ['NES', 'SNES', 'GB', 'GBC', 'GBA', 'MD', 'N64', 'PCE', 'WSC', 'NDS', '3DS', 'LYNX', 'A2600', 'A5200', 'GG', 'SMS', 'SG1000', 'A7800', 'COLECO', 'INTV', 'VECTREX', 'CHANF', 'POKEMINI', 'C64', 'MSX', 'JAGUAR', 'AMIGA', 'PICO8', 'TIC80', 'VB', 'NGP', 'PS1', 'PS2', 'PSP', 'SAT', 'DC', 'PCECD', 'SCD', '3DO', 'NGCD', 'GC']
EXTRA_DAT_HEADER = """# Your extra game databases, used besides No-Intro to identify and name games.
# One per line: <system> <link or path>. Systems: NES SNES GB GBC GBA MD N64 PCE WSC NDS 3DS LYNX A2600 A5200 GG SMS SG1000 A7800 COLECO INTV VECTREX CHANF POKEMINI C64 MSX JAGUAR AMIGA PICO8 TIC80 VB NGP PS1 PS2 PSP SAT DC PCECD SCD 3DO NGCD GC.
# Logiqx XML DATs (.dat or .xml, or a .zip holding them), e.g. from DAT-o-matic,
# Redump, TOSEC or a translation group. Links are downloaded to
# <DatPath>\\extra\\<system> and refreshed like the other databases (-MaxAgeDays).
#   N64 https://example.com/my-n64-homebrew.dat
#   SNES D:\\DATs\\SNES translations.xml
# Add lines here, or run a script with -ExtraDat "N64=https://...".
# This file is yours: it is listed in .gitignore and never committed.

"""


def apply_extra_dats(a):
    if getattr(a, 'extra_dat_file', None):
        new = os.path.abspath(a.extra_dat_file)
        if not same_path(new, O.extra_dat_file):
            set_saved('ROM_EXTRA_DATS', new)
            say(f'Extra databases are listed in {new} from now on (saved as ROM_EXTRA_DATS)')
        O.extra_dat_file = new
    if not os.path.exists(O.extra_dat_file):
        mkdir(os.path.dirname(O.extra_dat_file))
        with open(O.extra_dat_file, 'w', encoding='utf-8', newline='\r\n') as f:
            f.write(EXTRA_DAT_HEADER)
    have = extra_dat_list()
    for e in getattr(a, 'extra_dat', []) or []:
        m = re.match(r'^\s*(\w+)\s*[=\s]\s*(.+?)\s*$', e)
        if not m or m.group(1).upper() not in EXTRA_SYSTEMS:
            raise SystemExit(f'--extra-dat: use <system>=<link or path>, e.g. N64=https://example.com/n64.dat. Systems: {" ".join(EXTRA_SYSTEMS)}')
        sys_, where = m.group(1).upper(), m.group(2)
        if any(h[0] == sys_ and h[1] == where for h in have):
            continue
        with open(O.extra_dat_file, 'a', encoding='utf-8', newline='') as f:
            f.write(f'{sys_} {where}\r\n')
        say(f'Added to your extra databases: {sys_} {where}')


def extra_dat_list():
    out = []
    if not os.path.exists(O.extra_dat_file):
        return out
    with open(O.extra_dat_file, encoding='utf-8-sig') as f:
        for line in f:
            t = line.strip()
            if not t or t.startswith('#'):
                continue
            m = re.match(r'^(\w+)\s+(.+)$', t)
            if m and m.group(1).upper() in EXTRA_SYSTEMS:
                out.append((m.group(1).upper(), m.group(2).strip()))
            else:
                warn(f'extra-dats.txt: not understood: {t}')
    return out


def extra_dat_files(system):
    d = os.path.join(O.dat_dir, 'extra', system)
    files = []
    for sys_, where in extra_dat_list():
        if sys_ != system:
            continue
        if re.match(r'^https?://', where, I):
            leaf = re.sub(r'[\\/:*?"<>|]', '_', urllib.parse.unquote(urllib.parse.urlparse(where).path.split('/')[-1])) or 'database.dat'
            mkdir(d)
            marker = os.path.join(d, f'.from-{leaf}.txt')
            if stale(marker, O.max_age_days):
                try:
                    tmp = os.path.join(d, leaf + '.part')
                    download(where, tmp)
                    if leaf.lower().endswith('.zip'):
                        with zipfile.ZipFile(tmp) as z:
                            for en in z.infolist():
                                if re.search(r'\.(dat|xml)$', en.filename, I):
                                    with z.open(en) as s, open(os.path.join(d, os.path.basename(en.filename)), 'wb') as t:
                                        shutil.copyfileobj(s, t)
                        os.remove(tmp)
                    else:
                        os.replace(tmp, os.path.join(d, leaf))
                    with open(marker, 'w', encoding='utf-8') as f:
                        f.write(where)
                    _refreshed.add(marker)
                    say(f'Downloaded extra database for {system}: {leaf}')
                except Exception as e:
                    warn(f'Could not download extra database {where}: {e}')
        elif os.path.isdir(where):
            files += [os.path.join(where, n) for n in sorted(os.listdir(where)) if re.search(r'\.(dat|xml)$', n, I)]
        elif os.path.exists(where):
            files.append(where)
        else:
            warn(f'Extra database not found: {where}')
    if os.path.isdir(d):
        files += [os.path.join(d, n) for n in sorted(os.listdir(d)) if re.search(r'\.(dat|xml)$', n, I) and os.path.isfile(os.path.join(d, n))]
    return files


# ------------------------------------------------------------------ names
_ARTICLES = r'(The|A|An|Le|La|Les|Die|Der|Das|El|Los|Las|Il|De)'


def move_article(title):
    """'Legend of Zelda, The - X' and 'Legend of Zelda - X, The' -> 'The Legend of Zelda - X' (for matching)."""
    t = re.sub(r'\s+', ' ', title or '').strip()
    parts = t.split(' - ', 1)
    m = re.match(r'^(.*?)\s*,\s*' + _ARTICLES + r'$', parts[0], I)
    if m:
        parts[0] = f'{m.group(2)} {m.group(1)}'
        return ' - '.join(parts)
    if len(parts) > 1:
        m = re.match(r'^(.*?)\s*,\s*(The)$', t, I)
        if m:
            return f'{m.group(2)} {m.group(1)}'
    return t


# Spelling fixes for names that come out wrong (regex -> replacement), applied to every title
TITLE_FIXES = [
    (r'\bNight Mare Busters\b', 'Nightmare Busters'),
    (r'^007 - GoldenEye$', 'GoldenEye 007'),
    (r'^Timon and Pumbaa$', "Timon & Pumbaa's Jungle Games"),   # the internal title of a chip dump of it
]


def own_name():
    """What this computer is called on message boards, when it pairs, and on the servers' lists: the name chosen for it, else its own."""
    import json
    import platform
    try:
        with open(os.path.join(USER_DIR, 'host', 'settings.json'), encoding='utf-8-sig') as f:
            n = json.load(f).get('Name')
    except (OSError, ValueError, AttributeError):
        n = ''
    return clean_name(n) or platform.node() or 'This computer'


def readable(name):
    """A name as it can be shown: Linux also lets a file have one that isn't proper text (from an old zip, say)."""
    return name.encode('utf-8', 'surrogateescape').decode('utf-8', 'replace') if any('\ud800' <= c <= '\udfff' for c in name) and not IS_WINDOWS else name


def clean_name(n):
    """A name as it can be shown and used for a folder."""
    return ' '.join(re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*()]', ' ', str(n or '')).split())[:40].strip(' .')


def format_title(title):
    """Our names: the full title, with an article No-Intro moves to the end put back in front:
    'Legend of Zelda, The - A Link to the Past' -> 'The Legend of Zelda - A Link to the Past'."""
    t = move_article(title)
    for pat, rep in TITLE_FIXES:
        t = re.sub(pat, rep, t, flags=I)
    return t


def to_key(title):
    """A title reduced to letters and digits, for comparing names."""
    t = move_article(title)
    return re.sub(r'[\W_]', '', t.replace('&', 'and')).lower()



# ------------------------------------------------------------------ top games
# top-games writes one ranking per system to the folder in ROM_TOP_RANKS and runs the build steps with it: they then
# keep only the best-rated games they find (top_pick). Without ROM_TOP_RANKS nothing changes.
def top_key(title):
    """to_key, with accents dropped (Pok\u00e9mon and Pokemon are the same game)."""
    import unicodedata
    t = unicodedata.normalize('NFKD', str(title or ''))
    return to_key(''.join(ch for ch in t if not unicodedata.combining(ch)))


_top_cache = {}


def top_ranks(system):
    """The ranking top-games wrote for a system: {'N': how many to keep, 'Keys': {title key: rank}, 'Sets': {set: rank}},
    or None when this is not a top-games run."""
    d = os.environ.get('ROM_TOP_RANKS')
    if not d:
        return None
    if system not in _top_cache:
        # "N<tab>how many", "L<tab>last rank above the quality cut" (none: all count), then
        # "K<tab>title key<tab>rank", "S<tab>arcade set<tab>rank" and "X<tab>title key<tab>why it is not ranked" lines
        t = {'N': 0, 'Last': None, 'Keys': {}, 'Sets': {}, 'Out': {}}   # no ratings for this system: nothing is a top game
        try:
            with open(os.path.join(d, f'{system}.tsv'), encoding='utf-8') as f:
                for line in f:
                    p = line.rstrip('\r\n').split('\t')
                    if p[0] == 'N':
                        t['N'] = int(p[1])
                    elif p[0] == 'K' and len(p) > 2:
                        t['Keys'].setdefault(p[1], int(p[2]))
                    elif p[0] == 'S' and len(p) > 2:
                        t['Sets'].setdefault(p[1], int(p[2]))
                    elif p[0] == 'L':
                        t['Last'] = int(p[1])
                    elif p[0] == 'X' and len(p) > 2:
                        t['Out'].setdefault(p[1], p[2])
        except (OSError, ValueError):
            pass
        _top_cache[system] = t
    return _top_cache[system]


def top_rank(system, names):
    """The best rank of a game known by these names (titles; 'set:<name>' for arcade sets), or None."""
    t = top_ranks(system)
    best = None
    for n in names:
        if not n:
            continue
        r = t['Sets'].get(n[4:].lower()) if n.startswith('set:') else t['Keys'].get(top_key(n))
        if r is not None and (best is None or r < best):
            best = r
    return best


def top_pick(system, items, names_of, drop):
    """Keeps the N best-ranked items (a top-games run), dropping the others with the reason; returns the kept ones.
    Outside a top-games run, returns the items unchanged."""
    t = top_ranks(system)
    if t is None:
        return items
    ranked = []
    for it in items:
        names = names_of(it)
        r = top_rank(system, names)
        if r is None:
            why = next((t['Out'][top_key(n)] for n in names if n and not n.startswith('set:') and top_key(n) in t['Out']), None)
            drop(it, f'not ranked: {why}' if why else 'not a top game (no rating found for it)')
        elif t['Last'] is not None and r > t['Last']:
            drop(it, f"rated in this system's bottom third (#{r})")
        else:
            ranked.append((r, it))
    ranked.sort(key=lambda x: x[0])
    kept, used = [], set()
    for r, it in ranked:
        if r in used:
            drop(it, f'another version of top game #{r} is kept')
        elif len(kept) >= t['N']:
            drop(it, f"not in the top {t['N']} (rated #{r})")
        else:
            used.add(r)
            kept.append(it)
    try:   # what was kept: "rank<tab>a name" lines, for top-games' list
        with open(os.path.join(os.environ['ROM_TOP_RANKS'], f'{system}.picked.tsv'), 'w', encoding='utf-8', newline='\n') as f:
            ids = {id(x) for x in kept}
            for r, it in ranked:
                if id(it) in ids:
                    n = re.sub(r'[\t\r\n]', ' ', next((n for n in names_of(it) if n), ''))
                    f.write(f'{r}\t{n}\n')
    except OSError:
        pass
    return kept

# ------------------------------------------------------------------ regions
PAL_COUNTRIES = ('Europe|Australia|Germany|France|Spain|Italy|UK|United Kingdom|Sweden|Netherlands|Scandinavia|Denmark|Finland|'
                 'Norway|Portugal|Greece|Poland|Austria|Switzerland|Belgium|New Zealand')   # (not Russia: releases there are its own, in Russian)
KNOWN_REGIONS = list(dict.fromkeys(['USA', 'World', 'Canada', 'Japan', 'Asia', 'Korea', 'China', 'Taiwan', 'Hong Kong', 'Brazil', 'Mexico',
                                    'Latin America', 'Argentina', 'India', 'South Africa', 'Israel', 'Turkey', 'Russia'] + PAL_COUNTRIES.split('|')))
DEFAULT_REGION_ORDER = ['USA', 'Japan', 'Europe']
_PAL_RE = re.compile(r'^(' + PAL_COUNTRIES + r')$', I)


def _fix_region(r):
    r = str(r).strip()
    r = re.sub(r'^(PAL|EU|EUR)$', 'Europe', r, flags=I)
    r = re.sub(r'^(US|U\.S\.|U\.S\.A\.|America)$', 'USA', r, flags=I)
    r = re.sub(r'^(JP|JPN)$', 'Japan', r, flags=I)
    for k in KNOWN_REGIONS:
        if k.lower() == r.lower():
            return k
    raise SystemExit(f"Unknown region '{r}'. Use any of: {', '.join(KNOWN_REGIONS)} (PAL = Europe).")


def apply_region_options(a):
    order = [_fix_region(x) for x in split_list([a.region_order])] if getattr(a, 'region_order', None) else list(DEFAULT_REGION_ORDER)
    if getattr(a, 'region', None):
        first = _fix_region(a.region)
        if a.region_order:
            rest = order
        elif first != 'Europe' and _PAL_RE.match(first):
            rest = ['Europe', 'USA', 'Japan']
        else:
            rest = DEFAULT_REGION_ORDER
        order = [first] + [r for r in rest if r != first]
    O.region_order = list(dict.fromkeys(order))
    return O.region_order


def region_token(regions, token):
    if token == 'USA':
        return any(re.match(r'^(USA|World|Canada)$', r, I) for r in regions)
    if token == 'Europe':
        return any(_PAL_RE.match(r) for r in regions)
    return any(r.lower() == token.lower() for r in regions)


def region_index(regions):
    """Lower is better, following the region order; regions not in it come after, unknown last."""
    regions = list(regions or [])
    for i, tok in enumerate(O.region_order):
        if region_token(regions, tok):
            if tok == 'USA' and not any(re.match(r'^(USA|World)$', r, I) for r in regions):
                return i + 0.5   # Canada only
            return i
    return len(O.region_order) + (0 if regions else 1)


def region_left_out(regions, order=None):
    """Why a game of these regions isn't taken when only the regions chosen (ticked) are, or ''."""
    regions = [r for r in regions or [] if r]
    if not regions or any(region_token(regions, t) for t in (O.region_order if order is None else order)):
        return ''
    return f"region not ticked: {', '.join(regions)}"


# ------------------------------------------------------------------ categories (the -Drop switches)
_SPORTS_KEEP = [
    'Mario (Golf|Tennis|Power Tennis|Strikers|Hoops|Superstar Baseball|Sports Mix)', 'NFL Blitz', 'NBA Jam', 'Hang Time', 'NBA Hoopz', 'NBA Show ?Time', 'NHL Hitz', 'MLB SlugFest',
    'Arch Rivals', 'Barkley Shut Up', 'Bill Laimbeer', 'Pigskin Footbrawl', 'Mutant League', 'Speedball',
    'Cyberball', 'Base Wars', 'Super Baseball 2020', 'KlashBall', 'Space Football', 'Powerball',
    'Super High Impact', 'Hit the Ice', 'Punch-Out', 'Ready 2 Rumble', 'Punch King', 'Slam ?Masters',
    'WrestleMania - The Arcade Game', 'Kinnikuman', r'M\.U\.S\.C\.L\.E', 'Captain Tsubasa', 'Kunio', 'Nekketsu',
    "Crash 'n' the Boys", 'Nintendo World Cup', 'Dodge ?Ball', 'Dodge League', 'Dodge Danpei', 'Battle Soccer', 'Ultra League',
    'Kyuukai Douchuuki', r'Baseball Simulator 1\.000', 'Ultra Baseball', 'Mega Man Soccer', 'Looney Tunes B-Ball',
    'Tiny Toon', 'Snoopy', 'Disney Sports', 'Backyard', 'Sesame Street Sports', 'Rocket Power', 'Berenstain Bears',
    'Sanrio Cup', 'Heisei Inu Monogatari', 'Zany Golf', 'Itchy & Scratchy', "Kirby's Dream Course", 'Penguin',
    'Shufflepuck', 'Elf Bowling', 'Caveman Games', 'Alien Olympics', 'Aquatic Games', 'Quidditch',
    'American Gladiators', 'GUTS', 'SSX', "Skitchin'", 'Barbie',
    # disc games
    '(NBA|NFL|FIFA) Street', 'Blitz', 'Def Jam', 'Simpsons', 'Animaniacs', "Slammin' D-Ball", 'Klonoa', 'Hot Shots (Golf|Tennis)', r'Minna no (Golf|Tennis)',
    "Everybody's (Golf|Tennis)", 'Sega Superstars', 'Outlaw (Golf|Tennis|Volleyball)', 'Rumble Roses', 'Cosmic Smash', 'Bouncers', 'Cyber ?Tiger', 'Pangya', 'Extreme Skate Adventure',
    'Paperboy', "Toobin'", 'Pirates!', 'Jet Grind Radio', 'Over the Hedge', 'Metro-Cross', 'Rollergames',
]
# Games that need an accessory to play: light gun, Power Pad, R.O.B., microphone, camera, buzzers, piano, guitar grip
_HARDWARE = [
    'Duck Hunt', "Hogan's Alley", 'Wild Gunman', 'Gumshoe', 'Freedom Force', 'Mechanized Attack',
    'Shooting Range', 'To the Earth', 'Gotcha! - The Sport!', 'Baby Boomer', 'Space Shadow', 'Crime Busters',
    "Barker Bill's Trick Shooting", 'Super Scope 6', 'Battle Clash', 'Metal Combat', "Yoshi's Safari", 'X-Zone',
    'Bazooka Blitzkrieg', 'Menacer', 'Gyromite', 'Stack-Up', 'Robot Gyro', 'Robot Block',
    'Family Trainer', 'Dance Aerobics', 'Short Order', 'Street Cop', 'Athletic World', 'Stadium Events',
    'World Class Track Meet', 'Super Team Games', 'Miracle Piano', 'Karaoke Studio', 'Karaoke Revolution', 'SingStar',
    'EyeToy', 'Buzz!', 'Hey You, Pikachu!', 'Pikachu Genki Dechu', 'Guitar Hero - On Tour', 'Easy Piano',
    "Tony Hawk's Motion",
]
CATEGORIES = {
    'Board': {'Genres': ['Board', 'Card', 'Gambling'],
              'Tags': ['board', 'board game', 'card game', 'cards', 'chess', 'casino', 'gambling', 'mahjong', 'solitaire'],
              'Words': 'mah-?jongg?|shogi|chess|igo|othello|reversi|backgammon|checkers|draughts|solitaire|poker|blackjack|casino|bingo|monopoly|scrabble|boggle|yahtzee|battleship|cluedo|hanafuda|koi-?koi|pachinko|pachi-?slot|pachislot|slots?|dominoe?s|uno|parcheesi|ludo|connect four|sugoroku|renju|gomoku'},
    'Puzzle': {'Genres': ['Puzzle', 'Thinking'], 'Tags': ['puzzle', 'sudoku', 'word game'],
               'Words': 'sudoku|crosswords?|cross words?|picross|nonograms?|illust ?logic|word search|puzzles?|tangram|jigsaw|hangman|tower of hanoi'},
    'Quiz': {'Genres': ['Quiz'], 'Tags': ['quiz', 'trivia'], 'Words': 'trivial|trivia|quiz|jeopardy!?|wheel of fortune'},
    'Racing': {'Genres': ['Racing'], 'Tags': ['racing'], 'Words': 'racing|racer|rally|grand prix|nascar|motocross|drag race'},
    'Educational': {'Genres': ['Educational'], 'Tags': ['educational', 'education'],
                    'Words': 'learn|learning|alphabet|ABCs?|math|spelling|typing|phonics|preschool|educational|lessons?|tutor|flash ?cards?|vocabulary|geography'},
    'Sports': {'Genres': ['Sports', 'Hunting and Fishing', 'Sports with Animals'], 'Tags': ['sports', 'sport', 'fishing'],
               'Words': 'baseball|football|soccer|basketball|hoops|tennis|golf|hockey|bowling|boxing|wrestling|wrestle|volleyball|fishing|skateboard(ing)?|snowboard(ing)?|skiing|cricket|rugby|NBA|NFL|NHL|MLB|NCAA|FIFA|billiards|snooker|darts|olympics?|decathlon|track & field|surfing|BMX|yakyuu|oozumou|keiba|jockey',
               'Keep': r'\b(' + '|'.join(_SPORTS_KEEP) + ')'},
    # matched by title whatever the genre (Gyromite is filed under Action); light-gun games that play on a controller stay
    'Hardware': {'Genres': ['Lightgun Shooter', 'Special Controls'], 'Tags': ['zapper', 'light gun', 'lightgun', 'power pad'],
                 'Titles': r'(?<!\w)(' + '|'.join(re.escape(t) for t in _HARDWARE) + r')(?!\w)',
                 'Keep': r'\b(Operation Wolf|T2 - The Arcade Game|Terminator 2 - The Arcade Game|Super Mario Bros\. \+ Duck Hunt)'},
}
CATEGORY_HELP = {
    'Board': 'Leave out board, card and casino games (mahjong, chess, poker, pachinko...).',
    'Puzzle': 'Leave out puzzle games (Tetris-style, sudoku, picross, crosswords...).',
    'Quiz': 'Leave out quiz and trivia games (Jeopardy!, Wheel of Fortune...).',
    'Racing': 'Leave out racing games. Kart and combat racers (Mario Kart, F-Zero, Road Rash...) stay.',
    'Educational': 'Leave out learning games. Art tools (Mario Paint, Art Alive...), Rex Ronan and Bronkie stay.',
    'Sports': 'Leave out sports games, fishing and hunting included. Arcade, fantasy and character sports stay.',
    'Hardware': 'Leave out games that need an accessory to play: a light gun (Zapper, Super Scope, Menacer), Power Pad, R.O.B., microphone, camera, buzzers, piano keyboard or guitar grip. Light-gun games that also play with a controller (Operation Wolf, T2 - The Arcade Game) stay.',
}
# Kept anyway: action games filed under Puzzle, and kart and combat racers
_NOT_BOARD = [
    'Bomberman', 'Pac-Man 2', r'Mario vs\. Donkey Kong', 'Altered Space', 'Rally-X', 'Jackal', 'City Connection',
    'Oratorio Tangram', 'Happy Lesson', 'Typing of the Dead', 'Immortal Grand Prix',
    'Blast Corps', 'Duck Dodgers', 'Rampage', 'Shadowgate', r'S\.C\.A\.R\.S', 'South Park Rally',
    'New Ghostbusters', 'Vice - Project Doom', 'The Terminator', 'Terminator, The', 'Vortex', 'Grand Theft Auto', 'Driver', 'Driv3r',
    'Jungle Book', 'Defender', 'Frogger', 'Namco Museum', 'Bonkers', 'Combat Aces', 'Gunship', 'Madou Monogatari', 'Busytown',
    'Paint', 'Art Alive', 'Art Tool', 'Animation Factory', 'Creativity Studio', 'Color a Dinosaur', 'Videomation', 'Kid Pix', 'Doodle', 'Drawing',
    'Rex Ronan', 'Bronkie',
    'F-Zero', 'Kart', 'Krazy Racers', 'Sonic Drift', 'Biker Mice', "Rock ?'?N'? ?Roll Racing", 'Road Rash', 'Street Racer',
    'Death Race', 'Death Rally', 'Mad Max', r'R\.? ?C\.? Pro-Am', 'Championship Pro-Am', 'Wacky Races', 'Battle ?Cars',
    'Combat Cars', 'Battle Racers', 'Battle Cross', 'Battle Mobile', 'Spy Hunter', 'Outlander', 'Cyber-?Cross',
    'Chocobo Racing', 'Mashed', 'Knight Rider', 'Cobra Triangle', "Bump 'n' Jump", 'RoadBlasters', 'Mach Rider',
    'Super Cars', 'Galaxy ?5000', 'Hashire Hebereke', 'Top Gear 3000', r'Chase H\.?Q', 'Carmageddon', 'Vigilante 8',
    'Toy Story Racer', 'Nicktoons Racing', 'Looney Tunes Racing', 'Magical Racing Tour', 'Woody Woodpecker Racing',
    "Mickey's Speedway", "Mickey's Racing Adventure", 'LEGO Racers', 'Antz', 'Armada', 'Car Battler', 'Banjo-Pilot',
    'Cartoon Network Speedway', 'Digimon Racing', 'Gadget Racers', 'Demon Driver', 'Monster Jam', 'Starsky',
    # disc games
    'Crash Team Racing', 'Crash Tag Team', r'Wipe.?out', 'Destruction Derby', 'Demolition Racer', 'Jak X', r'Star Wars.*\bRacer', 'Micro Machines', 'Micro Maniacs', 'Rollcage',
    'Rumble Racing', 'NASCAR Rumble', r'Sonic R(?:iders)?', 'Space Race', 'Motor Toon', 'Speed (Punks|Freaks)', 'Battle & Chase', 'RaceMania', 'Pac-Man World Rally', 'Smurf Racer',
    'Pen Pen', 'Rayman Rush', 'Circuit Breakers', 'Crazy Taxi', 'Road Rage', r'Extreme-?G', 'XGIII', 'Arctic Thunder', 'Hydro Thunder', 'Cartoon Network Racing',
    'Racing Gears', 'Karnaaj', 'Velocity X', 'BC Racers', 'Metal Fangs', 'Bimini Run', 'Uchuu Race', 'Turbo Toons',
]
NOT_BOARD_WORDS = r'\b(' + '|'.join(_NOT_BOARD) + r')\b'
_not_board_re = re.compile(NOT_BOARD_WORDS, I)
_WORD = r'(?<![^\W_])'      # not after a letter or digit
_WORD_END = r'(?![^\W_])'   # not before one

KEEP_TITLE_HEADER = """# Your always-keep list: games the ROM tools never leave out for their kind (board,
# card, puzzle, quiz, racing, educational, sports, multi-pack).
#
# One title per line, case ignored, matched as whole words anywhere in a game's
# name: "Tetris" keeps Tetris, Tetris 2 and Tetris DX. With = in front it is the
# whole title only: "=Tetris" keeps just Tetris. They hold against leaving out
# prototypes, unlicensed games and homebrew too. Lines starting with # are
# notes. Add to it here, or on the Rules tab, or with --keep-title "Name".
#
# This file is yours: it is listed in .gitignore and never committed.

"""


def _exception(t):
    """One line of the exceptions as a pattern: anywhere in a title, or (=Title) the whole title, tags aside."""
    return r'^' + re.escape(t[1:].strip()) + r'\s*(?:[(\[].*)?$' if t.startswith('=') else _WORD + '(' + re.escape(t) + ')' + _WORD_END


def add_exceptions(titles):
    """Puts these titles on the exceptions list, each as a whole title (the ones already covered are not repeated)."""
    new = ['=' + t for t in dict.fromkeys(titles) if t and not keep_title(t)]
    if new:
        with open(O.keep_title_file, 'a', encoding='utf-8', newline='') as f:
            f.write(''.join(t + '\r\n' for t in new))
        O.keep_titles += new
        say(f"Added to your always-keep list: {', '.join(t[1:] for t in new)}")


def apply_keep_options(a):
    """--keep-title / --keep-title-file and the --drop-<category> switches."""
    global _not_board_re
    if getattr(a, 'keep_title_file', None):
        new = os.path.abspath(a.keep_title_file)
        if not same_path(new, O.keep_title_file):
            set_saved('ROM_KEEP_TITLES', new)
            say(f'Your always-keep list is in {new} from now on (saved as ROM_KEEP_TITLES)')
        O.keep_title_file = new
    if not os.path.exists(O.keep_title_file):
        mkdir(os.path.dirname(O.keep_title_file))
        with open(O.keep_title_file, 'w', encoding='utf-8', newline='\r\n') as f:
            f.write(KEEP_TITLE_HEADER)
        say(f'Made your always-keep list: {O.keep_title_file}')
    titles = []
    with open(O.keep_title_file, encoding='utf-8-sig') as f:
        for line in f:
            t = line.strip()
            if t and not t.startswith('#'):
                titles.append(t)
    for t in split_list(getattr(a, 'keep_title', [])):
        if t in titles:
            continue
        with open(O.keep_title_file, 'a', encoding='utf-8', newline='') as f:
            f.write(t + '\r\n')
        titles.append(t)
        say(f'Added to your always-keep list: {t}')
    O.keep_titles = titles
    pat = NOT_BOARD_WORDS
    if titles:
        pat += '|' + '|'.join(_exception(t) for t in titles)
    _not_board_re = re.compile(pat, I)
    drop_all = bool(getattr(a, 'drop_all', False))
    O.drop_categories = [c for c in CATEGORIES if drop_all or getattr(a, f'drop_{c.lower()}', False)]
    O.drop_multipacks = drop_all or bool(getattr(a, 'drop_multipacks', False))


_keep_re = ([], None)


def keep_title(title):
    """True when a title is on your exceptions list."""
    global _keep_re
    if _keep_re[0] != O.keep_titles:   # (all of them in one pattern: this is asked of every game)
        _keep_re = (list(O.keep_titles), re.compile('|'.join(f'(?:{_exception(t)})' for t in O.keep_titles), I) if O.keep_titles else None)
    return bool(_keep_re[1] and _keep_re[1].search(title or ''))


_MULTICART = re.compile(r'\b\d+\s*-?\s*in\s*-?\s*(1|one)\b', I)
# where official cartridges were sold: a dump No-Intro doesn't know from one of these is given the benefit of the doubt
OFFICIAL_REGIONS = {'USA', 'Japan', 'Europe', 'World', 'Australia', 'France', 'Germany', 'Spain', 'Italy', 'UK', 'Canada',
                    'Brazil', 'Sweden', 'Netherlands'}


def is_multicart(title, name, good=None):
    """An unlicensed or pirate N-in-1 multicart ('52-in-1', 'Super 11-In-1'), or a game split out of one ('PowerJoy
    84-in-1 Split Game 07'): --drop-multipacks leaves it out. name: its No-Intro name. A dump No-Intro doesn't know
    (name '') counts when its file name (good: read_good_name) marks it pirate or unlicensed, or gives no region
    official carts were sold in. Official compilations and homebrew (Aftermarket) ones are kept, and so is a title on
    your exceptions list."""
    if not _MULTICART.search(title or '') or keep_title(title):
        return False
    if name:
        return bool(re.search(r'\((Unl|Pirate)\)', name, I)) and not re.search(r'\(Aftermarket\)', name, I)
    good = good or {}
    return bool(good.get('Unl') or good.get('Pirate')) or not set(good.get('Regions') or []) & OFFICIAL_REGIONS


def read_genres(files):
    """{'ByName': name -> genre, 'ByKey': title key -> genre} from libretro's genre lists."""
    by_name, by_key = {}, {}
    restore_seed_dats()
    for f in files:
        path = os.path.join(genre_dir(), f + '.dat')
        if stale(path, O.max_age_days) and not (host_down(GENRE_URL) and os.path.exists(path)):
            mkdir(genre_dir())
            tmp = path + '.download'
            try:
                download(GENRE_URL + urllib.parse.quote(f) + '.dat', tmp)
                os.replace(tmp, path)
                _refreshed.add(path)
            except Exception as e:
                set_host_down(GENRE_URL)
                if os.path.exists(tmp):
                    os.remove(tmp)
                kept = f' Carrying on with the copy from {file_date(path)}.' if os.path.exists(path) else ''
                warn(f'Could not download genres for {f}: {e}.{kept}')
        if not os.path.exists(path):
            continue
        with open(path, encoding='utf-8', errors='replace') as fh:
            text = fh.read()
        for m in re.finditer(r'comment "((?:[^"\\]|\\.)*)"\s*\r?\n\s*genre "([^"]*)"', text):
            name, genre = m.group(1), m.group(2)
            by_name[name.lower()] = genre
            by_key.setdefault(to_key(re.sub(r'\s*[\(\[].*$', '', name)), genre)
    return {'ByName': by_name, 'ByKey': by_key}


# Disc games: Redump has no genres, so they come from the LaunchBox ratings (top_games.py), also shipped with the tools
DISC_PLATFORMS = {'PS1': ['Sony Playstation'], 'PS2': ['Sony Playstation 2'], 'PSP': ['Sony PSP'], 'SAT': ['Sega Saturn'], 'DC': ['Sega Dreamcast'],
                  'PCECD': ['NEC TurboGrafx-CD'], 'SCD': ['Sega CD', 'Sega CD 32X'], '3DO': ['3DO Interactive Multiplayer'], 'NGCD': ['SNK Neo Geo CD'], 'GC': ['Nintendo GameCube'],
                  'AMIGA': ['Commodore Amiga', 'Commodore Amiga CD32', 'Commodore CDTV']}   # (the Amiga has no genre list either)
DISC_GENRES = {'Board Game': 'Board', 'Casino': 'Board', 'Puzzle': 'Puzzle', 'Quiz': 'Quiz', 'Racing': 'Racing', 'Education': 'Educational', 'Sports': 'Sports'}
# LaunchBox gives a game several genres. It is of a kind when it has nothing else, or only these: Resident Evil (Action, Horror,
# Puzzle) and Twisted Metal (Racing, Shooter) are neither puzzle nor racing games, but wrestling (Fighting, Sports) is a sport
GENRES_WITH = {'Sports': {'Fighting', 'Construction and Management Simulation', 'Strategy'}, 'Racing': {'Vehicle Simulation'}, 'Board': {'Strategy', 'Party'}, 'Quiz': {'Party'}}


def disc_kinds(genres):
    """The kinds (CATEGORIES) a disc game with these LaunchBox genres is of; none when it is also something else."""
    rest = [g for g in genres if g != 'Compilation']
    kinds = {DISC_GENRES[g] for g in rest if g in DISC_GENRES}
    also = set().union(*[GENRES_WITH.get(k, set()) for k in kinds])
    return kinds if all(g in DISC_GENRES or g in also for g in rest) else set()


def disc_genres(sys_):
    """read_genres for a disc system: {'ByName', 'ByKey': title key -> 'Racing, Sports', 'Discs': title key -> [genres]}. Nothing is downloaded."""
    out = {'ByName': {}, 'ByKey': {}, 'Discs': {}}
    if sys_ not in DISC_PLATFORMS:
        return out
    from . import top_games as T
    path = T.ratings_file()
    if not path:
        return out
    platforms = T.read_launchbox(path)['Platforms']
    for names in (lambda e: [e[0]], lambda e: e[3]):   # (its own name first: another game may have it as another name)
        for p in DISC_PLATFORMS[sys_]:
            for e in platforms.get(p, []):
                for n in names(e) if e[5] else []:
                    out['Discs'].setdefault(to_key(re.sub(r'\s*[\(\[].*$', '', n)), e[5])
    out['Discs'].pop('', None)
    out['ByKey'] = {k: ', '.join(g) for k, g in out['Discs'].items()}
    return out


def pack_contents(title):
    """'2 Games in 1 - Sonic Advance + ChuChu Rocket!' -> its games; none if it doesn't say."""
    if not re.search(r' \+ ', title, I) or re.search(r'^Sonic (&|and) Knuckles \+', title, I):
        return []
    t = re.sub(r'^.*?\b(\d+|Two|Double|Twin|Combo|Dual|Mega|Super)\b[^-]*?\b(in ?1|in One!?|Pack|Games?)\b[^-]*? - ', '', title, flags=I)
    parts = [p.strip() for p in re.split(r' \+ ', t) if p.strip()]
    if keep_title(title) and not [p for p in parts if keep_title(p)]:
        return []
    return parts


# Arcade boards that play console games (PlayChoice-10, Mega-Tech, Mega Play, Nintendo Super System): their games
# are rated as the console games, so top-games doesn't rank them
MULTI_MACHINES = {'playch10', 'megatech', 'megaplay', 'nss'}
_compilation_re = re.compile(r'\b\d+\s*-?\s*in\s*-?\s*(1|one)\b|\b(collection|compilation|anthology)\b|'
                             r'\b(double|twin|combo|triple|dual|value|mega)\s*-?\s*pack\b|\b(\d+|two|three|four)\s+games?\b|\bgames?\s+pack\b|'
                             r'\b(\d+|two|three|four)\s*-?\s*paks?\b', I)
# One game each, though they look like (or a source files them as) packs, compilations or bundles: top-games ranks
# them like any other game
TOP_SINGLE_GAMES = ('Kirby Super Star', 'Super Mario Advance 4: Super Mario Bros. 3', 'Bubble Bobble also featuring Rainbow Islands',
                    'Sonic & Knuckles / Sonic the Hedgehog 3', 'Sonic & Knuckles / Sonic the Hedgehog 2', 'Sonic 3 & Knuckles')
_single_keys = set()


def top_single(title):
    """One of TOP_SINGLE_GAMES."""
    if not _single_keys:
        _single_keys.update(top_key(n) for n in TOP_SINGLE_GAMES)
    return top_key(title) in _single_keys


def is_compilation(title):
    """A pack or compilation of several games ('4-in-1 Funpak', 'Sonic Mega Collection', 'A + B', '2 Pak Special'):
    top-games doesn't rank them, nor use their ratings. Not the games of TOP_SINGLE_GAMES."""
    t = str(title or '')
    return (bool(_compilation_re.search(t)) or bool(pack_contents(t))) and not top_single(t)


def board_reason(genres, names, title):
    """Why a game is left out, e.g. 'racing (genre: Racing)', or None to keep it."""
    if _not_board_re.search(title or ''):
        return None
    genre = next((genres['ByName'].get(n.lower()) for n in names if n and genres['ByName'].get(n.lower())), None)
    if not genre:
        genre = genres['ByKey'].get(to_key(title))
    kinds = disc_kinds(genres['Discs'][to_key(title)]) if to_key(title) in genres.get('Discs', {}) else None
    if kinds and not kinds <= set(O.drop_categories):
        kinds = set()   # (a racing and sports game goes only when both kinds do)
    for cat in O.drop_categories:
        c = CATEGORIES[cat]
        if c.get('Keep') and re.search(c['Keep'], title, I):
            continue
        m = c.get('Titles') and re.search(c['Titles'], title, I)
        if m:
            return f'{cat.lower()} (title: {m.group(0)})'
        if kinds is not None:
            if cat in kinds:
                return f'{cat.lower()} (genre: {genre})'
        elif genre:
            if any(g.lower() == genre.lower() for g in c['Genres']):
                return f'{cat.lower()} (genre: {genre})'
        elif c.get('Words'):
            m = re.search(r'\b(' + c['Words'] + r')\b', title, I)
            if m:
                return f'{cat.lower()} (title: {m.group(0)})'
    return None


def tag_reason(tags, title):
    if _not_board_re.search(title or ''):
        return None
    for cat in O.drop_categories:
        c = CATEGORIES[cat]
        if c.get('Keep') and re.search(c['Keep'], title, I):
            continue
        t = [x for x in tags if x.lower() in c['Tags']]
        if t:
            return f'{cat.lower()} (tag: {t[0]})'
    return None


def wait_for_end():
    """Returns when the window that started this run closes its end of the input. (Read past sys.stdin: a thread waiting in
    that keeps Python from ending cleanly.)"""
    try:
        while os.read(0, 4096):
            pass
    except OSError:
        pass


# ------------------------------------------------------------------ sources and the acquired folder
def source_list():
    out = []
    if os.path.exists(SOURCES_FILE):
        with open(SOURCES_FILE, encoding='utf-8-sig') as f:
            for line in f:
                t = line.strip()
                m = re.match(r'^(\S+)\s+(.+)$', t)
                if t and not t.startswith('#') and m:
                    out.append((m.group(1).upper(), found_again(m.group(2).strip())))
    return out


def write_source_list(entries):
    lines = ['# Folders to build from, for the ROM tools, one per line: <system> <folder>',
             '# Systems: NES SNES GB GBC GBA MD N64 PCE WSC NDS 3DS LYNX A2600 A5200 GG SMS SG1000 A7800 COLECO INTV VECTREX CHANF POKEMINI C64 MSX JAGUAR AMIGA PICO8 TIC80 VB NGP PS1 PS2 PSP SAT DC PCECD SCD 3DO NGCD GC. sort-sources adds its workspaces here.']
    lines += [f'{s} {w}' for s, w in entries]
    with open(SOURCES_FILE, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')


_missing_warned = set()


def extra_sources(system):
    """The system's folders in your sources file. One that isn't there is skipped, with a warning (once a run): a
    moved folder or an unplugged drive would otherwise leave the build quietly short of those games."""
    out = []
    for s, w in source_list():
        if s != system:
            continue
        if os.path.exists(w):
            out.append(w)
        elif (s, w) not in _missing_warned:
            _missing_warned.add((s, w))
            warn(f'{s} folder not found, skipped: {w} (on a drive that is not plugged in? Moved it? '
                 f'romtools sort-sources --path "<their new folder>" --reconnect; else correct or remove it in {SOURCES_FILE})')
    return out


def apply_acquired_option(a):
    """--acquired-path: one or more folders (repeated, or separated by ;), remembered as ROM_ACQUIRED."""
    global ACQUIRED_ROOT, ACQUIRED_ROOTS
    new = [os.path.abspath(p).rstrip('\\/') for p in split_paths(getattr(a, 'acquired_path', None))]
    if not new:
        return
    for p in new:   # only read, never made: a missing one is usually a drive that isn't attached
        if not os.path.isdir(p):
            warn(f'Folder with games you got not found (is the drive attached?): {p}')
    saved = split_paths(get_saved('ROM_ACQUIRED'))
    if [os.path.normcase(p) for p in saved] != [os.path.normcase(p) for p in new]:
        set_saved('ROM_ACQUIRED', ';'.join(new))
        say(f"Games you got are read from {', '.join(new)} from now on (saved as ROM_ACQUIRED)")
    ACQUIRED_ROOTS, ACQUIRED_ROOT = new, new[0]
    os.environ['ROM_ACQUIRED'] = ';'.join(new)      # scripts run from this one use it too


ACQUIRED_NAMES = [   # system, its folder, and the other names its folder may have (small letters and digits only)
    ('NES', 'NES', 'nes famicom fc nintendoentertainmentsystem nesfamicom famicomnes fds famicomdisksystem'),
    ('SNES', 'SNES', 'snes superfamicom sfc supernintendo supernes supernintendoentertainmentsystem snessuperfamicom'),
    ('GB', 'Game Boy', 'gb gameboy'),
    ('GBC', 'Game Boy Color', 'gbc gameboycolor gameboycolour'),
    ('GBA', 'Game Boy Advance', 'gba gameboyadvance'),
    ('MD', 'Mega Drive', 'md megadrive genesis megadrivegenesis genesismegadrive 32x sega32x'),
    ('N64', 'Nintendo 64', 'n64 nintendo64'),
    ('PCE', 'TurboGrafx-16', 'pce tg16 turbografx turbografx16 pcengine pcengineturbografx16 turbografx16pcengine supergrafx pcenginesupergrafx sgx'),
    ('WSC', 'WonderSwan Color', 'ws wsc wswan wonderswan wonderswancolor wonderswancolour'),
    ('NDS', 'Nintendo DS', 'nds ds nintendods'),
    ('3DS', 'Nintendo 3DS', '3ds n3ds nintendo3ds new3ds newnintendo3ds'),
    ('LYNX', 'Atari Lynx', 'lynx atarilynx'),
    ('A2600', 'Atari 2600', 'a2600 atari2600 2600 twentysixhundred'),
    ('A5200', 'Atari 5200', 'a5200 atari5200 5200 fiftytwohundred'),
    ('GG', 'Game Gear', 'gg gamegear'),
    ('SMS', 'Master System', 'sms mastersystem mastersystemmarkiii markiii'),
    ('SG1000', 'SG-1000', 'sg1000 sg1000sc3000'),
    ('A7800', 'Atari 7800', 'a7800 atari7800 7800 seventyeighthundred'),
    ('COLECO', 'ColecoVision', 'coleco colecovision'),
    ('INTV', 'Intellivision', 'intv intellivision'),
    ('VECTREX', 'Vectrex', 'vectrex gcevectrex'),
    ('CHANF', 'Channel F', 'chanf channelf'),
    ('POKEMINI', 'Pokemon Mini', 'pokemini pokemonmini pokmonmini'),
    ('C64', 'Commodore 64', 'c64 commodore64'),
    ('MSX', 'MSX', 'msx msx1 msx2 msxmsx2 msxandmsx2'),
    ('JAGUAR', 'Atari Jaguar', 'jaguar atarijaguar jag'),
    ('AMIGA', 'Amiga', 'amiga commodoreamiga amigawhdload whdload amiga500 amiga1200'),
    ('PICO8', 'PICO-8', 'pico pico8 lexalofflepico8'),
    ('TIC80', 'TIC-80', 'tic tic80'),
    ('VB', 'Virtual Boy', 'vb virtualboy'),
    ('NGP', 'Neo Geo Pocket', 'ngp ngpc neogeopocket neogeopocketcolor neogeopocketcolour'),
    ('PS1', 'PlayStation', 'ps ps1 psx psone playstation playstation1'),
    ('PS2', 'PlayStation 2', 'ps2 playstation2'),
    ('PSP', 'PlayStation Portable', 'psp playstationportable'),
    ('SAT', 'Saturn', 'sat ss saturn segasaturn'),
    ('DC', 'Dreamcast', 'dc dreamcast'),
    ('PCECD', 'TurboGrafx-CD', 'pcecd tgcd tg16cd turbografxcd turbografx16cd pcenginecd pcenginecdturbografxcd pcenginecdandturbografxcd'),
    ('SCD', 'Sega CD', 'scd segacd megacd mcd mdcd genesiscd gencd megadrivecd mdsegacd megacdsegacd megacdandsegacd segamegacd segacdmegacd'),
    ('3DO', '3DO', '3do 3dointeractivemultiplayer the3docompany3do panasonic panasonic3do'),
    ('NGCD', 'Neo Geo CD', 'ngcd neogeocd neocd neocdz snkneogeocd'),
    ('GC', 'GameCube', 'gc gamecube ngc gcn nintendogc'),
    ('ARCADE', 'Arcade', 'arcade cps cps1 cps2 cps3 capcomcps1 capcomcps2 capcomcps3 capcomplaysystem capcomplaysystem1 capcomplaysystem2 capcomplaysystem3 cpsi cpsii cpsiii '
     'capcomplaysystemi capcomplaysystemii capcomplaysystemiii neogeo neogeomvs neogeoaes mvs aes fbneo finalburnneo fba fbalpha finalburnalpha mame mame2003 mame2003plus '
     'arcadefbneo arcademame atomiswave sammyatomiswave segaatomiswave naomi naomi1 naomi2 naomigd naomigdrom seganaomi seganaomi2 seganaomigd arcadenaomi arcadenaomi2 pgm igspgm polygamemaster'),
]

# How systems are listed, in every window and list: by who made them, the oldest first.
SYSTEM_ORDER = [
    ('Nintendo', ['NES', 'GB', 'SNES', 'VB', 'N64', 'GBC', 'GBA', 'GC', 'POKEMINI', 'NDS', '3DS']),   # 1983, 89, 90, 95, 96, 98, 2001, 01, 01, 04, 11
    ('Sega', ['SG1000', 'SMS', 'MD', 'GG', 'SCD', 'SAT', 'DC']),   # 1983, 85, 88, 90, 91, 94, 98
    ('Sony', ['PS1', 'PS2', 'PSP']),   # 1994, 2000, 04
    ('Atari', ['A2600', 'A5200', 'A7800', 'LYNX', 'JAGUAR']),   # 1977, 82, 86, 89, 93
    ('NEC', ['PCE', 'PCECD']),   # 1987, 88
    ('SNK', ['NGCD', 'NGP']),   # 1994, 98
    ('Other consoles', ['CHANF', 'INTV', 'COLECO', 'VECTREX', '3DO', 'WSC']),   # 1976, 79, 82, 82, 93, 99
    ('Computers', ['C64', 'MSX', 'AMIGA']),   # 1982, 83, 85
    ('Made up', ['PICO8', 'TIC80']),   # (consoles that never existed)
    ('Arcade', ['ARCADE', 'FBNEO', 'MAME', 'NAOMI', 'NAOMI2', 'ATOMISWAVE'])]
_RANK = {s: i for i, s in enumerate(s for _, them in SYSTEM_ORDER for s in them)}
_RANK.update({f.upper(): _RANK[s] for s, f, _ in ACQUIRED_NAMES})
_RANK.update({'32X': _RANK['MD'] + .5, 'SGX': _RANK['PCE'] + .5, 'MSX2': _RANK['MSX'] + .5})


def system_rank(name):
    """To sort systems by, whether they are called 'MD' or 'Mega Drive'. Any other name comes after them, by alphabet."""
    n = str(name).upper()
    return _RANK.get(n, len(_RANK)), n


_MAKER = re.compile(r'^(nintendo|sega|sony|atari|nec|snk|bandai|commodore|coleco|mattel|fairchild|microsoft|panasonic)[\s_-]+', I)
_EXTRA_WORD = re.compile(r'[\s_-]+(roms?|games?|isos?|romset|set|collection)$', I)
_NOT_GAME_FILES = re.compile(r'^\.(txt|nfo|csv|url|ini|jpe?g|png|pdf|html?|md)$', I)
_GAME_FILES = re.compile(r'^\.(nes|fds|unf|unif|sfc|smc|fig|swc|gb|gbc|gba|agb|md|gen|smd|32x|z64|v64|n64|pce|sgx|ws|wsc|nds|3ds|cci|cia|cxi|lnx|lyx|a26|a52|gg|sms|sg|sc|a78|col|int|itv|vec|gam|chf|min|vb|ngp|ngc|npc|crt|rom|mx1|mx2|j64|jag|cof|abs|lha|p8|p8\.png|tic|bin|zip|7z|rar|cue|pbp|gdi|iso|gcm|rvz|wia|gcz|ciso|img|chd|cso|cdi|nrg|mds|ccd)$', I)
_NOT_SEARCHED = re.compile(r'^([.$].*|_rom-workspace|System Volume Information)$', I)


def game_ext(name):
    """A file's type; for a PICO-8 game in a picture that is .p8.png, not .png."""
    return name[-7:] if name.lower().endswith('.p8.png') else os.path.splitext(name)[1]


def acquired_system(name):
    """The system folder a folder's name stands for ('PSX', 'Sega - Mega Drive - Genesis (Parent-Clone)', 'SNES ROMs'), or ''."""
    n = re.sub(r'\s*[(\[][^)\]]*[)\]]', '', name).strip()
    n = _EXTRA_WORD.sub('', n)
    if re.match(r'sega\W*pico$', n, I):   # (Sega's console for children, not PICO-8)
        return ''
    for x in (n, _MAKER.sub('', n)):
        x = re.sub(r'[^a-z0-9]', '', x.replace('&', 'and').lower())
        for _, folder, names in ACQUIRED_NAMES:
            if x and x in names.split():
                return folder
    return ''


def system_of(path):
    """acquired_system of a folder that is there: a "Neo Geo" folder with disc images holds Neo Geo CD games."""
    name = os.path.basename(path)
    system = acquired_system(name)
    return 'Neo Geo CD' if system == 'Arcade' and 'neo' in name.lower() and _has_discs(path) else system


def _has_discs(path):
    """Disc images in a folder or one below it."""
    for d, dirs, files in os.walk(path):
        if any(re.search(r'\.(cue|chd|iso|ccd|mds|nrg)$', f, I) for f in files):
            return True
        if d != path:
            dirs[:] = []
    return False


_acquired_scan = {}


def just_these():
    """{system folder: files}: the games a run is for, when it is not for all you got (Boffo Will Watcho adds what he moved); else None.
    Packs with games of any system are under ''."""
    path = os.environ.get('ROM_ACQUIRED_JUST')
    if not path:
        return None
    import json
    try:
        with open(path, encoding='utf-8', errors='surrogatepass') as f:
            return {k: [p for p in v if os.path.isfile(p)] for k, v in json.load(f).items()}
    except (OSError, ValueError, AttributeError):
        return {}   # (rather nothing than everything)


def scan_acquired():
    """What is in the acquired folders, looked through once a run: Folders (a system's folders, at any depth; inside one,
    everything is that system's), Files (possible games outside them), and Other (files of other kinds).
    An acquired folder named after a system is that system's. Of a whole drive only the top is read."""
    key = tuple(ACQUIRED_ROOTS)
    if key in _acquired_scan:
        return _acquired_scan[key]
    if just_these() is not None:
        return {'Folders': {}, 'Files': [], 'Other': []}
    if os.environ.get('ROM_ACQUIRED_FOLDERS'):   # a device's card: its own system folders (see export_roms.read_from)
        import json
        folders = json.loads(os.environ['ROM_ACQUIRED_FOLDERS'])
        return {'Folders': {f: [p for p in ps if os.path.isdir(p)] for f, ps in folders.items()}, 'Files': [], 'Other': []}
    if os.environ.get('ROM_ACQUIRED_EXACT'):   # take-in's folder: only <folder>/<system folder>
        return {'Folders': {f: [os.path.join(r, f) for r in ACQUIRED_ROOTS if os.path.isdir(os.path.join(r, f))] for _, f, _ in ACQUIRED_NAMES},
                'Files': [], 'Other': []}
    folders, files, other, seen = {}, [], [], set()
    not_here = {os.path.normcase(os.path.abspath(p)).rstrip('\\/') for p in (CURATED_ROOT, WORK_ROOT) if p}

    def add(system, path):
        if not any(under(path, p) for p in folders.get(system, [])):
            folders.setdefault(system, []).append(path)

    for root in ACQUIRED_ROOTS:
        if not os.path.isdir(root):
            continue
        root = root + os.sep if root.endswith(':') else root
        whole_drive = is_drive_root(root)
        own = '' if whole_drive else system_of(root)
        if own:
            add(own, root)
        todo = [root]
        while todo:
            d = todo.pop(0)
            try:
                with os.scandir(d) as it:
                    entries = sorted(it, key=lambda e: e.name.lower())
            except OSError:
                continue   # (no access)
            top = d == root
            for e in entries:
                p = os.path.join(d, e.name)
                norm = os.path.normcase(os.path.abspath(p))
                try:
                    if e.is_dir():
                        if _NOT_SEARCHED.match(e.name) or norm in not_here:
                            continue
                        system = system_of(p)
                        link = e.is_symlink() or getattr(e.stat(follow_symlinks=False), 'st_reparse_tag', 0) == 0xA0000003
                        if system and (top or not link):
                            add(system, p)
                        elif not link and not whole_drive:
                            todo.append(p)
                    elif not own and norm not in seen:
                        seen.add(norm)
                        ext = game_ext(e.name)
                        if _GAME_FILES.match(ext):
                            files.append(p)
                        elif not _NOT_GAME_FILES.match(ext):
                            other.append(p)
                except OSError:
                    continue
    # (one acquired folder inside another's system folder: that system's)
    mine = [p for ps in folders.values() for p in ps]
    out = {'Folders': folders, 'Files': [f for f in files if not any(under(f, p) for p in mine)], 'Other': other}
    _acquired_scan[key] = out
    return out


_strays = {}


def acquired_strays(folder_name=None):
    """Game Boy Color games in a Game Boy folder, and the other way round: (files in this system's folders that are the other one's, files
    of this system in the other one's folders). Without a system: {system folder: its games in the other's folders}."""
    import json
    key = tuple(ACQUIRED_ROOTS)
    if key not in _strays:
        got = None
        if os.environ.get('ROM_ACQUIRED_FOUND'):
            try:
                with open(os.environ['ROM_ACQUIRED_FOUND'], encoding='utf-8') as f:
                    got = json.load(f)
            except (OSError, ValueError):
                pass
        if not got or 'Strays' not in got or got.get('Roots') != list(key):
            from .acquired import strays
            got = {'Strays': strays(scan_acquired()['Folders'])}
        _strays[key] = got['Strays']
    all_ = _strays[key]
    if folder_name is None:
        return all_
    other = {'Game Boy': 'Game Boy Color', 'Game Boy Color': 'Game Boy'}.get(folder_name)
    mixed = set(all_.get('+', ()))   # (archives with games of both are read for both: clean_roms takes its own out of them)
    return {os.path.normcase(p) for p in all_.get(other, []) if p not in mixed}, list(all_.get(folder_name, []))


def acquired_folders(folder_name):
    """One system's folders in the acquired folders; where they would be when there are none."""
    return list(scan_acquired()['Folders'].get(folder_name) or ([] if just_these() is not None else [os.path.join(r, folder_name) for r in ACQUIRED_ROOTS]))


def acquired_where():
    return ', '.join(ACQUIRED_ROOTS) or 'your folder for games you got (none chosen yet: --acquired-path, or the window)'


_acquired_found = {}


def found_acquired():
    """The games outside a system's folder, by the system they are for: Own (its folder: files) and Unknown (files no
    system was found for). Worked out once by find-missing, which leaves it for the steps it starts (ROM_ACQUIRED_FOUND)."""
    import json
    key = tuple(ACQUIRED_ROOTS)
    if key not in _acquired_found:
        got = None
        if os.environ.get('ROM_ACQUIRED_FOUND'):
            try:
                with open(os.environ['ROM_ACQUIRED_FOUND'], encoding='utf-8') as f:
                    got = json.load(f)
            except (OSError, ValueError):
                pass
        if not got or got.get('Roots') != list(key):
            from .acquired import identify
            just = just_these()
            got = dict(identify(scan_acquired()['Files']) if just is None else {'Own': {k: v for k, v in just.items() if k}, 'Unknown': just.get('', [])}, Roots=list(key))
        _acquired_found[key] = got
    return _acquired_found[key]


def adding_acquired():
    """True in a step find-missing started to add acquired games."""
    return bool(os.environ.get('ROM_ACQUIRED_FOUND'))


def opened_packs():
    """The packs of this run (packs.py): their games are there one by one, so the packs themselves are left alone."""
    return found_acquired().get('Packs') or [] if adding_acquired() else []


def loose_acquired(folder_name):
    """A system's games in the acquired folders outside its own folder (added only when the databases know them)."""
    return list(found_acquired()['Own'].get(folder_name, []))


def has_acquired_files(folder_name, loose=True):
    not_mine, elsewhere = acquired_strays(folder_name)
    if elsewhere:
        return True
    for own in acquired_folders(folder_name):
        if os.path.isdir(own) and any(os.path.normcase(f) not in not_mine for f in _walk_files(own)):
            return True
    return loose and bool(loose_acquired(folder_name))


def can_start(system, folder):
    """Whether adding acquired games may start a system the collection doesn't have yet: there are games for it, and no sets are listed for it
    (with sets, a normal run builds it from them)."""
    from . import clean_discs, clean_roms
    if os.environ.get('ROM_ACQUIRED_FOLDERS') or os.path.exists(os.path.join(CURATED_ROOT, folder)):
        return False
    listed = [x for s in clean_roms.SYSTEMS + clean_discs.SYSTEMS if s['Name'] == system for x in s['Sources']] + list(extra_sources(system))
    return not any(os.path.exists(x) for x in listed) and has_acquired_files(folder)


_SIGNS = {'.zip': (b'PK',), '.7z': (b"7z\xbc\xaf'\x1c",), '.rar': (b'Rar!\x1a\x07',)}
_PART = re.compile(r'\.part0*(\d+)\.rar$', I)
CANT_OPEN = "can't be opened: "


def rar_part(path):
    """Which part of a split .rar a file is, by its name (1 for the one that is opened); 0 for anything else."""
    m = _PART.search(path)
    return int(m.group(1)) if m else 0


def archive_parts(path):
    """{number: file} of all the parts of a split .rar that are there, or {1: path} for an archive in one file."""
    if not rar_part(path):
        return {1: path}
    folder, start = os.path.dirname(path) or '.', os.path.basename(_PART.sub('', path)).lower()
    try:
        return {rar_part(n): os.path.join(folder, n) for n in os.listdir(folder) if rar_part(n) and _PART.sub('', n).lower() == start} or {1: path}
    except OSError:
        return {1: path}


def archive_trouble(path):
    """Why an archive can't be used, when its files show that by themselves: '' or a reason that starts with CANT_OPEN. A download that
    isn't finished often has its full size already, with nothing but zeros where pieces are still to come."""
    if os.path.splitext(path)[1].lower() not in _SIGNS:
        return ''
    parts, hollow = archive_parts(path), 0
    for p in parts.values():
        try:
            with open(p, 'rb') as f:
                hollow += not any(f.read(16))   # (an empty file too)
        except OSError:
            pass   # (what opens it says why)
    if hollow:
        what = 'the file starts empty' if len(parts) == 1 else f'{hollow} of its {len(parts)} parts start empty'
        return f"{CANT_OPEN}{what}, so the download probably didn't finish"
    gone = [str(n) for n in range(1, max(parts) + 1) if n not in parts]
    if gone:
        return f"{CANT_OPEN}part {', '.join(gone[:5])}{'...' if len(gone) > 5 else ''} of {max(parts)} is not there"
    return ''


def not_opened(path):
    """Why an archive couldn't be opened, for one that was tried."""
    return archive_trouble(path) or CANT_OPEN + "it is damaged, it didn't finish downloading, or it has a password"


DISK_IMAGE = re.compile(r'\.(dsk|d64|d71|d81|t64|tap|cas|adf|st|fdi|d88|hdm|xdf)$', I)


def is_disk_image(path):
    """A floppy disk or tape image of a computer, also in a .zip: none of the systems here reads them."""
    if DISK_IMAGE.search(path):
        return True
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if not n.endswith('/')]
        return any(DISK_IMAGE.search(n) for n in names) and all(DISK_IMAGE.search(n) or _NOT_GAME_FILES.match(os.path.splitext(n)[1]) for n in names)
    except (OSError, zipfile.BadZipFile, ValueError):
        return False


def acquired_games(folder):
    """A system's files with games in the acquired folders, as they are counted: (the files, those outside its folder first; how many
    are outside it; its split archives; other files in its folder)."""
    split, other = [], []

    def counts(f):   # (a split archive is one file to people)
        if rar_part(f) == 1:
            split.append(f)
        return rar_part(f) < 2
    not_mine, elsewhere = acquired_strays(folder)
    files = [f for f in found_acquired()['Own'].get(folder, []) if counts(f)] + elsewhere
    more = len(files)
    for f in (f for d in scan_acquired()['Folders'].get(folder, []) for f in _walk_files(d)):
        ext = game_ext(f)
        if os.path.normcase(f) in not_mine:
            continue
        if _GAME_FILES.match(ext):
            if counts(f):
                files.append(f)
        elif not _NOT_GAME_FILES.match(ext):
            other.append(f)
    return files, more, split, other


def acquired_lines(only=()):
    """What was found in the acquired folders, in words: for the log, and for the window to show before adding."""
    scan, found, out = scan_acquired(), found_acquired(), []
    other, split = list(scan['Other']), []

    def counts(f):   # (a split archive is one file to people)
        if rar_part(f) == 1:
            split.append(f)
        return rar_part(f) < 2

    def files(n):
        return f"{n} file{'' if n == 1 else 's'}"
    for system, folder, _ in ACQUIRED_NAMES:
        mine, more, parts, rest = acquired_games(folder)
        n = len(mine)
        split += parts
        other += rest
        if not n:
            continue
        why = ''
        if system == 'ARCADE' and os.environ.get('ROM_ACQUIRED_FOLDERS'):
            why = ' - skipped: arcade games are not added from a device'
        elif only and system not in only:
            why = ' - skipped: this system is not ticked'
        elif not os.path.exists(os.path.join(CURATED_ROOT, folder, '_cleanup report.csv')):
            why = ' - a new system in your collection' if can_start(system, folder) else ' - skipped: not in your collection yet, build it with a normal run first'
        out.append(f"{folder}: {files(n)}{f' ({more} outside its folder)' if more and more < n else ''}{why}")
    if not out:
        out.append('No games found')
    disks = [f for f in found['Unknown'] + other if is_disk_image(f)]
    if disks:
        out.append(f"Floppy disk or tape images: {files(len(disks))} - not supported (computer games are read from cartridge files only)")
        other = [f for f in other if f not in disks]
    unknown = [f for f in found['Unknown'] if f not in disks and counts(f)]
    from .packs import waiting
    packs = waiting(unknown)
    if packs:
        out.append(f"Packs, archives with archives or many games in them: {files(len(packs))} - opened when the games are added")
        unknown = [f for f in unknown if f not in packs]
    if unknown:
        where = list(dict.fromkeys(leaf_of(os.path.dirname(f)) for f in unknown))
        out.append(f"Not recognized: {files(len(unknown))}, in {', '.join(where[:4])}{' and more' if len(where) > 4 else ''} "
                   '(to add them anyway, put them in a folder named after their system)')
    for f in split:
        why = archive_trouble(f)
        if why:
            out.append(f"{leaf_of(f)}: {why}")
    if other:
        kinds = list(dict.fromkeys(os.path.splitext(f)[1].lower() or 'no file type' for f in other))
        out.append(f"Other kinds of files: {files(len(other))} ({', '.join(kinds[:5])}{'...' if len(kinds) > 5 else ''})")
    return out


def leaf_of(path):
    return os.path.basename(path.rstrip('\\/')) or path


_held = []


IN_USE = '_collection in use.lock'   # in the collection's folder while a run changes it, for runs on other computers


def _open_file(path, access, share, how, flags=0x80):
    """Windows' own way to open a file: (handle or None, error number)."""
    import ctypes
    from ctypes import wintypes as W
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.restype = W.HANDLE
    k.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, ctypes.c_void_p, W.DWORD, W.DWORD, W.HANDLE]
    h = k.CreateFileW(path, access, share, None, how, flags, None)
    return (None, ctypes.get_last_error()) if h in (None, W.HANDLE(-1).value) else (h, 0)


def _who_holds(path):
    """[computer, since] of the run that has the collection; None when that can't be read."""
    try:
        if IS_WINDOWS:   # (the run that holds it lets others read it, if they let it go on writing and deleting)
            import msvcrt
            h = _open_file(path, 0x80000000, 7, 3)[0]
            if not h:
                return None
            fd = msvcrt.open_osfhandle(h, os.O_RDONLY)
        else:
            fd = os.open(path, os.O_RDONLY)
        with os.fdopen(fd, 'rb') as f:
            p = f.read(500).decode('utf-8', 'replace').strip().split('\t')
        return p[:2] if len(p) > 1 and p[0] else None
    except OSError:
        return None


def _hold_folder(root, wait, now=False):
    """The same for other computers: a file in the collection's folder, gone when this program ends. A run on another computer has it:
    stops (wait: waits). A folder that takes no such file (read-only...) is used without."""
    import json
    import platform
    path, me, said, odd = os.path.join(root, IN_USE), platform.node() or 'this computer', False, 0
    note = f"{me}\t{time.strftime('%Y-%m-%d %H:%M')}\t{os.getpid()}\n".encode('utf-8')
    while os.path.isdir(root):
        busy = False
        if IS_WINDOWS:
            import ctypes
            from ctypes import wintypes as W
            h, err = _open_file(path, 0xC0000000, 1, 4, 0x04000080)   # others may only read it; deleted when closed
            if h:
                n = W.DWORD()
                k = ctypes.WinDLL('kernel32')
                k.WriteFile.argtypes = [W.HANDLE, ctypes.c_char_p, W.DWORD, ctypes.POINTER(W.DWORD), ctypes.c_void_p]
                k.WriteFile(h, note, len(note), ctypes.byref(n), None)
                _held.append(h)
                return
            busy = err in (32, 33)
        else:
            import atexit
            import fcntl
            try:
                f = open(path, 'a+b')
            except OSError:
                return
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if os.path.exists(path) and os.path.samestat(os.fstat(f.fileno()), os.stat(path)):
                    f.truncate(0)
                    f.write(note)
                    f.flush()
                    _held.append(f)
                    atexit.register(lambda p=os.getpid(): os.getpid() == p and os.path.exists(path) and os.remove(path))
                    return
                f.close()   # (deleted meanwhile by the run that had it: again)
                continue
            except OSError as e:
                f.close()
                import errno
                busy = e.errno in (errno.EAGAIN, errno.EACCES)
        if not busy:   # (being deleted this moment, or no such file possible here)
            odd += 1
            if odd > 10:
                return
            time.sleep(0.2)
            continue
        who = _who_holds(path)
        if now and not who:
            raise SystemExit('A run is busy with this collection, so nothing was changed. Try again when it has finished.')
        if who and (who[0].lower() != me.lower() or now) and not wait:
            raise SystemExit(f'{who[0]} is working on this collection now (since {who[1]}), so nothing was changed here. Run this again when it has finished.')
        if not said:
            said = True
            say(f"Waiting for {'the run on ' + who[0] if who and who[0].lower() != me.lower() else 'another run'} to finish with the collection...")
        time.sleep(1)


def hold_collection(target=None, wait=False, now=False):
    """Waits until no other run on this computer is changing the collection, then keeps others out until this program ends (however it
    ends). A run on another computer stops this one (wait: is waited for). The steps a run starts are part of it. now: never waits, but stops."""
    if os.environ.get('ROM_HOLDS_COLLECTION') or _held:
        return
    path = user_file('collection.lock')
    mkdir(os.path.dirname(path))
    said = False
    while True:
        try:
            if IS_WINDOWS:
                h, err = _open_file(path, 0xC0000000, 0, 4)   # shared with nobody, not passed on to other programs
                if not h:
                    if err not in (5, 32, 33):
                        break   # (no such file possible here: carry on without)
                    raise BlockingIOError
                _held.append(h)
            else:
                import fcntl
                f = open(path, 'a')
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    f.close()
                    raise BlockingIOError
                _held.append(f)
            break
        except BlockingIOError:
            if now:
                raise SystemExit('A run is busy with your collection, so nothing was changed. Try again when it has finished.')
            if not said:
                said = True
                say('Waiting for another run to finish with the collection...')
            time.sleep(1)
    root = (target or CURATED_ROOT or '').strip()
    if root:
        _hold_folder(os.path.abspath(root), wait, now)
    os.environ['ROM_HOLDS_COLLECTION'] = '1'


# ------------------------------------------------------------------ CSV files (as PowerShell writes them)
def read_any_csv(path):
    """A CSV that a spreadsheet may have re-saved with ; or tabs between fields: (rows, delimiter)."""
    with open(path, encoding='utf-8-sig', newline='') as f:
        text = f.read()
    first = text.split('\n', 1)[0]
    delim = ','
    for d in (';', '\t'):
        if len(first.split(d)) > len(first.split(delim)):
            delim = d
    return list(csv.DictReader(io.StringIO(text), delimiter=delim)), delim


def read_csv(path):
    return read_any_csv(path)[0]


def write_csv(path, rows, columns, delimiter=',', append=False):
    """Like Export-Csv: UTF-8 with BOM, every field quoted, CRLF."""
    exists = append and os.path.exists(path) and os.path.getsize(path) > 0
    mode = 'a' if exists else 'w'
    with open(path, mode, encoding='utf-8' if exists else 'utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=delimiter, quoting=csv.QUOTE_ALL, lineterminator='\r\n')
        if not exists:
            w.writerow(columns)
        for r in rows:
            w.writerow(['' if r.get(c) is None else r.get(c) for c in columns])


# Where a missing game can come from, shown in the missing list's Where column
FOUND_FILE = '_found games.csv'
WHERE_SETS, WHERE_GET = 'In your folders', 'Get a copy first'
NOT_YOURS = 'Not the same as'   # (in a missing list: the game of that name you do have)
WHERE_OLD = 'In your s' + 'ets'   # (what lists from before 2.26.0 say for the first)


def write_found(folder, names):
    """The games a search of the full sets found that the folder doesn't have (No-Intro names), for the missing list."""
    rows = [{'No-Intro name': n} for n in sorted(set(names), key=str.lower)]
    write_csv(os.path.join(folder, FOUND_FILE), rows, ['No-Intro name'])


def read_found(folder):
    """The No-Intro names in a folder's found list (lower case); empty before the first search of the full sets."""
    path = os.path.join(folder, FOUND_FILE)
    return {(r.get('No-Intro name') or '').lower() for r in read_csv(path)} if os.path.exists(path) else set()


def acquired_names(path):
    """No-Intro names of the rows marked acquired (X) in a '_missing games.csv'."""
    if not os.path.exists(path):
        return []
    return [r.get('No-Intro name', '') for r in read_any_csv(path)[0] if re.match(r'^\s*x\s*$', r.get(ACQUIRED_COLUMN) or '', I)]


# ------------------------------------------------------------------ 7-Zip
def seven_zip():
    own = os.path.join(TOOLS_DIR, 'runtime', '7-Zip', '7zz')   # (the Linux package brings one; an old p7zip there can't read every .rar)
    if sys.platform == 'linux' and os.access(own, os.X_OK):
        return own
    for c in ('7z', '7zz', '7za'):
        p = shutil.which(c)
        if p:
            return p
    if IS_WINDOWS:
        for p in (os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'), '7-Zip', '7z.exe'),
                  os.path.join(TOOLS_DIR, 'runtime', '7-Zip', '7z.exe')):   # (the Windows package brings one)
            if os.path.exists(p):
                return p
    return None


def run_tool(args, under=''):
    """Another romtools command, in a process of its own. under: the system whose heading is in the log already."""
    import subprocess
    return subprocess.run(tool_command(args), env=dict(tool_environment(), ROM_UNDER=under)).returncode


def tool_command(args):
    return [sys.executable, '-m', 'romtools'] + [str(x) for x in args]


def tool_environment():
    pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ)
    env['PYTHONPATH'] = pkg_parent + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    env['PYTHONUNBUFFERED'] = '1'
    return env
