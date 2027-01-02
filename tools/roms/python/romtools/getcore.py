"""Getting a core for RetroArch when it has none for a system: the button Get it, in the big window of a game (Try it out).

RetroArch plays nothing by itself: every system needs a core, and it gets those from its makers' own server. This fetches the same file from
there and puts it in the same folder, as its own menu would. Only when you press the button, one core at a time, and never over one that is there."""
import io
import os
import platform
import re
import sys
import urllib.error
import urllib.request
import zipfile
import zlib

from . import common as C
from . import testgame as TG

SERVER = 'https://buildbot.libretro.com/nightly/'
MOST = 400 << 20   # no core is bigger
# their licences don't allow selling them (said before fetching one)
NOT_SOLD = {'snes9x', 'snes9x2010', 'genesis_plus_gx', 'genesis_plus_gx_wide', 'picodrive', 'opera', 'mame2003_plus', 'fbneo'}


def address():
    """Where the cores for this kind of computer are, or ''."""
    chip = platform.machine().lower()
    x64, arm = chip in ('amd64', 'x86_64'), chip in ('arm64', 'aarch64')
    part = 'windows/x86_64' if sys.platform == 'win32' and x64 else 'linux/x86_64' if sys.platform.startswith('linux') and x64 else \
        'apple/osx/x86_64' if sys.platform == 'darwin' and x64 else 'apple/osx/arm64' if sys.platform == 'darwin' and arm else ''
    return (os.environ.get('ROM_CORES_URL') or SERVER) + part + '/latest/' if part else ''


def can(ra, system):
    """The core to offer for a system, or ''. Steam's RetroArch gets its cores in Steam, and a Linux system its own with its packages."""
    if not ra or not address() or not TG.CORES.get(system) or 'steamapps' in re.split(r'[\\/]', ra.cores.lower()) or not os.path.isdir(ra.cores) or not os.access(ra.cores, os.W_OK):
        return ''
    return TG.CORES[system][0]


def _open(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'rom-tools/1.0'}), timeout=60)


def _sums():
    """{file on the server: the checksum of the core in it}"""
    with _open(address() + '.index-extended') as r:
        text = r.read(4 << 20).decode('utf-8', 'replace')
    return {m[2]: int(m[1], 16) for m in re.finditer(r'^\S+ ([0-9a-f]{8}) (\S+)\s*$', text, re.M | re.I)}


def get(ra, core, step=lambda done, size: None, stop=lambda: False):
    """Puts a core in RetroArch's folder. Returns its path; raises testgame.NotNow with what went wrong."""
    name = core + '_libretro' + TG.DLL
    to = os.path.join(ra.cores, name)
    if os.path.exists(to):
        return to
    try:
        want = _sums().get(name + '.zip')
        if want is None:
            raise TG.NotNow(f"RetroArch's server has no {TG.name_of(ra, core)} for this kind of computer now.")
        data = io.BytesIO()
        with _open(address() + name + '.zip') as r:
            size = int(r.headers.get('Content-Length') or 0)
            while True:
                block = r.read(256 << 10)
                if not block:
                    break
                data.write(block)
                if stop():
                    raise TG.NotNow('')
                if data.tell() > MOST:
                    raise TG.NotNow('What came is too big to be a core. Nothing was changed.')
                step(data.tell(), size)
        with zipfile.ZipFile(data) as z:
            inside = next((i for i in z.infolist() if i.filename == name), None)
            if not inside or inside.file_size > MOST:
                raise TG.NotNow('The core was not in the file that came. Nothing was changed.')
            part, body = to + '.part', z.read(inside)
            if zlib.crc32(body) != want:   # (the list has the checksum of the core itself, not of its zip)
                raise TG.NotNow('The file did not come through whole. Nothing was changed: try it again.')
            try:
                with open(part, 'wb') as b:
                    b.write(body)
                C.replace(part, to)
            finally:
                if os.path.exists(part):
                    os.remove(part)
    except (urllib.error.URLError, OSError, zipfile.BadZipFile, ValueError) as e:
        raise TG.NotNow(f"{TG.name_of(ra, core)} could not be fetched from RetroArch's server: {getattr(e, 'reason', None) or e}") from None
    return to
