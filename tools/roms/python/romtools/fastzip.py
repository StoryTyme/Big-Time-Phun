"""fast-zip: an optional add-on that zips disc games about 8 times faster, for zips 1 to 2% bigger.

  fast-zip get      fetch it (python-isal, about 300 KB, from pypi.org) into your own folder; checked against its checksum
  fast-zip status   whether it is in use
  fast-zip remove   take it away again

Nothing needs it: without it, Python's own zip library does the work. Nothing is installed into Python or the system, and the
zips are ordinary ones that everything reads. It is Intel's ISA-L (BSD licence), packaged for Python by its own project (PSF licence)."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import threading
import zipfile

from . import common as C
from .common import say

VERSION = '1.9.1'   # the one these tools were tested with
ABOUT = f'https://pypi.org/pypi/isal/{VERSION}/json'
ROOT = C.user_file('addons')
_state = {'Looked': False, 'Zlib': None}
_lock = threading.Lock()   # (several games are zipped at once)


def folder():
    """Its place for this Python: another version or kind of computer (a shared folder) needs a file of its own."""
    return os.path.join(ROOT, f'isal-{VERSION}-{sysconfig.get_config_var("SOABI") or sys.implementation.cache_tag}-{sysconfig.get_platform()}'.replace(':', '_'))


class Fast(int):
    """A zip level that means: with the add-on. An ordinary number to everything else."""


def library():
    """The add-on's zlib look-alike, or None. ROM_FAST_ZIP=0 leaves it unused."""
    with _lock:
        if not _state['Looked']:
            _look()
            _state['Looked'] = True
    return _state['Zlib']


def _look():
    if (os.environ.get('ROM_FAST_ZIP') or '').strip().lower() in ('0', 'no', 'false'):
        return
    where = folder()
    if os.path.isdir(os.path.join(where, 'isal')):
        sys.path.append(where)
        try:
            from isal import isal_zlib
            _state['Zlib'] = isal_zlib if _hook(isal_zlib) else None
        except Exception as e:   # (a file gone or damaged, a Python it doesn't fit: the usual library does it)
            C.warn(f'The faster zip add-on could not be used ({e}); zipping goes on without it. Fetch it again: romtools fast-zip get')
        finally:
            sys.path.remove(where)


def _hook(isal):
    """Lets zipfile compress with it, only where a Fast level asks for it."""
    usual = getattr(zipfile, '_get_compressor', None)
    if not usual:
        return False

    def compressor(kind, level=None):
        if kind == zipfile.ZIP_DEFLATED and isinstance(level, Fast):
            return isal.compressobj(int(level), isal.DEFLATED, -15)
        return usual(kind, level)
    zipfile._get_compressor = compressor
    return True


def level(otherwise):
    """The level to zip a disc with: the add-on's when it is there."""
    return Fast(1) if library() else otherwise


def wheel(files, tag=None, system=None, machine=None, musl=None):
    """The add-on's file for a Python and computer, from pypi's list; None when there is none."""
    tag = tag or f'cp{sys.version_info[0]}{sys.version_info[1]}' + ('t' if sysconfig.get_config_var('Py_GIL_DISABLED') else '')
    system, machine = system or platform.system(), (machine or platform.machine()).lower()
    arm = machine in ('arm64', 'aarch64')
    if sys.implementation.name != 'cpython' or not (arm or machine in ('amd64', 'x86_64')):
        return None
    if musl is None:
        musl = system == 'Linux' and 'musl' in (sysconfig.get_config_var('HOST_GNU_TYPE') or '')
    want = {'Windows': None if arm else r'win_amd64', 'Darwin': r'macosx_\d+_\d+_' + ('arm64' if arm else 'x86_64'),
            'Linux': ('musllinux' if musl else 'manylinux') + r'.*_' + ('aarch64' if arm else 'x86_64')}.get(system)
    if not want:
        return None
    return next((f for f in files if f['filename'].endswith('.whl') and f['filename'].split('-')[3] == tag and re.fullmatch(want, f['filename'][:-4].split('-')[4])), None)


def _works():
    """Whether it is there and loads: tried in a process of its own, as Windows locks a file that was loaded here."""
    env = dict(os.environ, PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    env.pop('ROM_FAST_ZIP', None)
    return os.path.isdir(folder()) and subprocess.run([sys.executable, '-c', 'import sys; from romtools import fastzip; sys.exit(0 if fastzip.library() else 1)'], env=env,
                                                      stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                                      **({'creationflags': 0x08000000} if C.IS_WINDOWS else {})).returncode == 0


def get():
    if _works():
        say('The faster zip add-on is already here and in use.')
        return 0
    if sys.platform == 'win32' and sys.maxsize < 2 ** 32:
        raise SystemExit('There is no faster zip add-on for a 32-bit Python. Nothing is missing: zipping works without it.')
    C.mkdir(ROOT)
    tmp = os.path.join(ROOT, f'download-{os.getpid()}')
    shutil.rmtree(tmp, ignore_errors=True)
    C.mkdir(tmp)
    try:
        say('Fetching the faster zip add-on (python-isal, about 300 KB) from pypi.org...')
        listing, whl = os.path.join(tmp, 'about.json'), os.path.join(tmp, 'isal.whl')
        try:
            C.download(ABOUT, listing, timeout=60)
            with open(listing, encoding='utf-8') as f:
                pick = wheel(json.load(f)['urls'])
            if not pick:
                raise SystemExit('There is no ready-made faster zip add-on for this Python and computer. Nothing is missing: zipping works without it.')
            if not pick['url'].startswith('https://files.pythonhosted.org/'):
                raise SystemExit(f"Unexpected download address: {pick['url']}; not downloaded.")
            C.download(pick['url'], whl, timeout=300)
        except (OSError, ValueError, KeyError) as e:
            raise SystemExit(f'Could not fetch it: {e}. Zipping works without it; try again later.')
        with open(whl, 'rb') as f:
            got = hashlib.sha256(f.read()).hexdigest()
        if got != pick['digests']['sha256']:
            raise SystemExit(f'The download does not match its published checksum (got {got}); deleted it.')
        with zipfile.ZipFile(whl) as z:
            z.extractall(os.path.join(tmp, 'x'))
        shutil.rmtree(folder(), ignore_errors=True)
        try:
            os.replace(os.path.join(tmp, 'x'), folder())
        except OSError:
            raise SystemExit('The old one is in use by another window or run: close those and try again.')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not _works():
        shutil.rmtree(folder(), ignore_errors=True)
        raise SystemExit('The add-on was fetched but does not work with this Python, so it was removed. Zipping works without it.')
    _state.update(Looked=False)
    say(f'Ready (checksum verified): disc games are zipped with it from now on. It is in {folder()}')
    return 0


def remove():
    if not os.path.isdir(ROOT) or not any(n.startswith('isal-') for n in os.listdir(ROOT)):
        say('The faster zip add-on is not here.')
        return 0
    left = []
    for n in os.listdir(ROOT):
        if n.startswith('isal-'):
            shutil.rmtree(os.path.join(ROOT, n), ignore_errors=True)
            left += [n] if os.path.exists(os.path.join(ROOT, n)) else []
    if left:
        raise SystemExit('It is in use by another window or run: close those and try again.')
    say('Removed. Disc games are zipped with Python\'s own library again.')
    return 0


def offer():
    """In a terminal, before a disc build: offers it once. Never when nobody is there to answer."""
    asked = os.path.join(ROOT, 'asked.txt')
    if (library() or os.path.exists(asked) or os.environ.get('ROM_NO_PROMPT') or os.environ.get('ROM_FAST_ZIP')
            or not sys.stdin or not sys.stdin.isatty() or not sys.stdout.isatty()):
        return
    try:
        yes = input('\nZip disc games about 8 times faster? This fetches a small add-on (300 KB, from pypi.org) into your own folder. [y/N] ').strip().lower() in ('y', 'yes')
    except EOFError:
        return
    C.mkdir(ROOT)
    with open(asked, 'w', encoding='ascii') as f:
        f.write('asked\n')
    if yes:
        try:
            get()
        except SystemExit as e:
            C.warn(str(e))
    else:
        say('Not now. Whenever you like: romtools fast-zip get')


def add_parser(sub):
    p = sub.add_parser('fast-zip', help='An optional add-on that zips disc games about 8 times faster (get, status, remove).',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['get', 'status', 'remove'])
    p.set_defaults(func=run)
    return p


def run(a):
    if a.action == 'status':
        say(f'The faster zip add-on is in use: {folder()}' if library() else 'The faster zip add-on is not here: disc games are zipped with Python\'s own library (romtools fast-zip get).')
        return 0
    return get() if a.action == 'get' else remove()
