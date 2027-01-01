"""get-chdman: fetches chdman, the small program that packs a disc game into one .chd file. It is part of MAME: this gets MAME's own download from
its releases on GitHub, checks it against the SHA-256 sums published there, and keeps only chdman of it, in your own folder."""
import hashlib
import os
import platform
import re
import shutil
import subprocess
import tempfile
import urllib.request

from . import common as C
from .common import say

RELEASES = 'https://github.com/mamedev/mame/releases/'
ABOUT = 88   # MB, the download
EXE = 'chdman.exe' if C.IS_WINDOWS else 'chdman'
BY_HAND = {'Linux': "Install it with your system's package manager: it is in the package mame-tools (Debian, Ubuntu, Fedora, Arch).",
           'Darwin': 'Install it with Homebrew: brew install rom-tools.'}


def find():
    """Where chdman is, or None."""
    for p in (os.path.join(C.USER_DIR, 'bin', EXE), os.path.join(C.TOOLS_DIR, 'bin', EXE)):
        if os.path.isfile(p):
            return p
    return shutil.which('chdman')


def can_get():
    """It can be fetched for this computer: '', or why not."""
    if not C.IS_WINDOWS:
        return BY_HAND.get(platform.system(), 'Install MAME: it comes with it.')
    return '' if C.seven_zip() else 'To unpack it, 7-Zip is needed (7-zip.org). Install that first.'


def _open(url, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'rom-tools/1.0'}), timeout=timeout)


def get():
    why = can_get()
    if why:
        raise SystemExit(why)
    with _open(RELEASES + 'latest') as r:
        tag = r.geturl().rstrip('/').rsplit('/', 1)[-1]
    if not re.fullmatch(r'mame\d{4,5}', tag):
        raise SystemExit(f"MAME's newest release could not be found (got {tag!r}).")
    name = f"{tag}b_{'arm64' if platform.machine().lower() in ('arm64', 'aarch64') else 'x64'}.exe"
    with _open(f'{RELEASES}download/{tag}/SHA256SUMS') as r:
        sums = r.read(1 << 20).decode('utf-8', 'replace')
    want = next((m[1].lower() for m in re.finditer(r'^([0-9a-fA-F]{64}) [ *](\S+)\s*$', sums, re.M) if m[2] == name), None)
    if not want:
        raise SystemExit(f"{name} is not in MAME's list of checksums; not downloaded.")
    to = os.path.join(C.USER_DIR, 'bin', EXE)
    C.mkdir(os.path.dirname(to))
    tmp = tempfile.mkdtemp(prefix='romtools-chdman-')
    try:
        file = os.path.join(tmp, name)
        say(f'Downloading MAME {tag[4:]} from its releases on GitHub, for chdman...')
        C.download(f'{RELEASES}download/{tag}/{name}', file, timeout=120)
        h = hashlib.sha256()
        with open(file, 'rb') as f:
            for block in iter(lambda: f.read(1 << 20), b''):
                h.update(block)
        if h.hexdigest() != want:
            raise SystemExit("The download does not match MAME's published checksum, so it was thrown away. Try again later.")
        # (the download is an archive that unpacks itself: it is only read here, not started)
        r = subprocess.run([C.seven_zip(), 'e', file, '-o' + os.path.join(tmp, 'x'), '-y', EXE], stdin=subprocess.DEVNULL, capture_output=True, creationflags=0x08000000 if C.IS_WINDOWS else 0)
        got = os.path.join(tmp, 'x', EXE)
        if r.returncode or not os.path.isfile(got):
            raise SystemExit('chdman could not be unpacked from the download.')
        shutil.copyfile(got, to + '.part')
        C.replace(to + '.part', to)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    say(f'chdman is ready: {to}')
    return 0


def add_parser(sub):
    p = sub.add_parser('get-chdman', help='Get chdman, which makes disc games smaller on a device (one .chd file per disc).', description=__doc__)
    p.set_defaults(func=run)


def run(a):
    have = find()
    if have:
        say(f'chdman is there already: {have}')
        return 0
    return get()
