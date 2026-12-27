"""GameCube disc images: .iso / .gcm, and the packed kinds emulators read as they are (.rvz, .wia, .gcz, .ciso).

Every GameCube disc starts with its ID (GALE, the console's region its last letter), its disc number and its revision. The packed
kinds have no checksum of the whole disc, so those three tell which one in the Redump database it is (assets/gamecube-ids.txt).
Only the start of a file is read, front to back, so it works on a file inside an archive too."""

import os
import re
import subprocess
import zipfile
import zlib

from . import common as C

PACKED = re.compile(r'\.(rvz|wia|gcz|ciso)$', re.I)   # kept as they are
FULL = 1459978240   # every full disc's size
MAGIC, WII = b'\xc2\x33\x9f\x3d', b'\x5d\x1c\x9e\xa3'
HEAD = 0x80


def is_disc(start):
    """Whether these are the first bytes of a GameCube disc."""
    return start[0x1c:0x20] == MAGIC


def _exactly(f, n):
    out = b''
    while len(out) < n:
        b = f.read(n - len(out))
        if not b:
            break
        out += b
    return out


def _start(f):
    """The first bytes of the disc in an open image, or b'' when it can't be told."""
    b = _exactly(f, 0x220)
    if b[:4] in (b'RVZ\x01', b'WIA\x01'):   # (a copy of the disc's start is in its header)
        return b[0x58:0x58 + HEAD]
    if b[:4] == b'CISO':   # (a PSP game's .cso starts with the same letters: no disc comes out of it then)
        if b[8:9] != b'\x01':
            return b''
        _exactly(f, 0x8000 - len(b))
        return _exactly(f, 0x220)
    if b[:4] == b'\x01\xc0\x0b\xb1':
        blocks = int.from_bytes(b[28:32], 'little')
        table = 32 + 12 * blocks
        if not 0 < blocks < 1 << 21:
            return b''
        b += _exactly(f, max(0, table - len(b)))
        at = [int.from_bytes(b[32 + 8 * i:40 + 8 * i], 'little') for i in range(min(2, blocks))]
        first = at[0] & (1 << 63) - 1
        end = at[1] & (1 << 63) - 1 if blocks > 1 else int.from_bytes(b[8:16], 'little')
        if not 0 <= first < end or end - first > 1 << 24:
            return b''
        b += _exactly(f, max(0, table + end - len(b)))
        data = b[table + first:table + end]
        return data if at[0] >> 63 else zlib.decompressobj().decompress(data, 0x220)
    return b


def read(f):
    """What an open image (or a stream) says: {'Id', 'Disc' (from 1), 'Rev', 'Name', 'Crc' (of the whole disc, when a shrunken
    image names it)}; {'Wii': True} for a Wii disc; None when it is neither."""
    try:
        b = _start(f)
    except (zlib.error, OSError):
        return None
    if b[0x18:0x1c] == WII:
        return {'Wii': True}
    if len(b) < 0x40 or not is_disc(b):
        return None
    text = lambda x: re.sub(r'[\x00-\x1f]+', ' ', x.split(b'\0')[0].decode('shift_jis', 'replace')).strip()
    return {'Id': b[:4].decode('ascii', 'replace').upper(), 'Disc': b[6] + 1, 'Rev': b[7], 'Name': text(b[0x20:HEAD]),
            'Crc': b[0x208:0x20c].hex() if b[0x200:0x204] == b'NKIT' else ''}


def look(path):
    """read() of a file."""
    try:
        with open(path, 'rb') as f:
            return read(f)
    except OSError:
        return None


def look_in(path, name, seven=None):
    """read() of a file in an archive: its start is unpacked, no more."""
    try:
        if path.lower().endswith('.zip'):
            with zipfile.ZipFile(path) as z:
                with z.open(next(i for i in z.infolist() if i.filename.replace('\\', '/') == name.replace('\\', '/'))) as f:
                    return read(f)
        seven = seven or C.seven_zip()
        if not seven:
            return None
        p = subprocess.Popen([seven, 'x', path, '-so', '-bso0', '-bsp0', '--', name], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            return read(p.stdout)
        finally:
            p.kill()
            p.stdout.close()
            p.wait()
    except (OSError, StopIteration, zipfile.BadZipFile, NotImplementedError, RuntimeError):
        return None


_ids = {}


def crcs(id_):
    """The checksums of the discs with an ID."""
    if not _ids:
        with open(os.path.join(C.TOOLS_DIR, 'assets', 'gamecube-ids.txt'), encoding='ascii') as f:
            _ids.update((p[0], p[1:]) for p in (line.split() for line in f if not line.startswith('#')) if p)
    return _ids.get(id_, [])


def entry(info, by_crc, name):
    """The database entry a disc's own ID, number and revision stand for, or None. Korean discs share the American ones' IDs: the
    file's name decides, else it is the American one."""
    whole = by_crc.get(f"{info['Crc']}:{FULL}")
    if whole:
        return whole[0]
    found = [e for c in crcs(info['Id']) for e in by_crc.get(f'{c}:{FULL}', [])]
    found = [e for e in found if (e['Disc'] or 1) == info['Disc'] and e['Revision'] == info['Rev']]
    korea = re.search(r'\((Korea|KOR|K)\)', name, re.I)
    return min(found, key=lambda e: (('Korea' in e['Regions']) != bool(korea), 'Bonus Disc' in e['Name'], e['Name']), default=None)
