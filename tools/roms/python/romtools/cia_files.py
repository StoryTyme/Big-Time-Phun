"""Nintendo 3DS games as installable files (.cia) or bare programs (.cxi), turned into .3ds, which emulators open without installing.

A .cia is a header, certificates, a ticket, a list of contents (TMD) and the contents: the game, then maybe its manual and its
Download Play program. In a .3ds the same parts are the partitions of a cartridge, so nothing is lost: they are copied as they are, behind
a cartridge header. Such a .3ds is not a dump of the cartridge, so No-Intro does not know it.

Nothing is decrypted here: an encrypted file is refused, saying so. Everything is read front to back, so it works from inside a zip too.
"""

import re

FILE = re.compile(r'\.(cia|cxi)$', re.I)
UNIT = 0x200
FIRST = 0x4000   # where a cartridge's first partition starts
MOST = 8 << 30
KINDS = {0x0004000E: 'an update for a game, not a game by itself', 0x0004008C: 'extra content (DLC) for a game, not a game by itself',
         0x00040002: 'a demo', 0x00048004: 'a DSi game or program (DSiWare)'}
REGIONS = ((0x7FFFFFFF, 'World'), (1, 'Japan'), (2, 'USA'), (4, 'Europe'), (8, 'Australia'), (0x10, 'China'), (0x20, 'Korea'), (0x40, 'Taiwan'))


class CiaError(Exception):
    pass


class Encrypted(CiaError):
    pass


class _Reader:
    """A file read front to back, by place."""
    def __init__(self, f):
        self.f, self.at = f, 0

    def skip_to(self, at):
        if at < self.at:
            raise CiaError('damaged (its parts overlap)')
        while self.at < at:
            b = self.f.read(min(1 << 20, at - self.at))
            if not b:
                raise CiaError('cut short')
            self.at += len(b)

    def take(self, at, n):
        self.skip_to(at)
        out = b''
        while len(out) < n:
            b = self.f.read(n - len(out))
            if not b:
                raise CiaError('cut short')
            out += b
        self.at += n
        return out


def _le(b, at, n):
    return int.from_bytes(b[at:at + n], 'little')


def _be(b, at, n):
    return int.from_bytes(b[at:at + n], 'big')


def _up(n, to=64):
    return (n + to - 1) // to * to


def _contents(r, size):
    """(title ID, [(partition, place, length)]) of a .cia."""
    h = r.take(0, 0x2020)
    if _le(h, 0, 4) != 0x2020:
        raise CiaError('not a .cia file')
    certs, ticket, tmd, meta, content = (_le(h, 8, 4), _le(h, 12, 4), _le(h, 16, 4), _le(h, 20, 4), _le(h, 24, 8))
    at = _up(_up(0x2020) + certs)
    at = _up(at + ticket)
    if not 0x200 < tmd <= 0x400000:
        raise CiaError('damaged (its list of contents)')
    t = r.take(at, tmd)
    body = {3: 0x240, 4: 0x140, 5: 0x80, 0: 0x240, 1: 0x140, 2: 0x80}.get(_be(t, 0, 4) & 0xFFFF)
    if body is None or len(t) < body + 0x9C4:
        raise CiaError('damaged (its list of contents)')
    title, count = _be(t, body + 0x4C, 8), _be(t, body + 0x9E, 2)
    at, end, out, secret = _up(at + tmd), _up(at + tmd) + content, [], False
    if end > size:
        raise CiaError('cut short')
    for i in range(count):
        c = t[body + 0x9C4 + 0x30 * i:body + 0x9C4 + 0x30 * (i + 1)]
        if len(c) < 0x30:
            raise CiaError('damaged (its list of contents)')
        index, length = _be(c, 4, 2), _be(c, 8, 8)
        if index >= 0x2000 * 8 or not h[0x20 + index // 8] & (0x80 >> index % 8):
            continue   # (listed, but not in this file)
        secret = secret or bool(_be(c, 6, 2) & 1)
        out.append((index, at, length))
        at = _up(at + length)
    if at > _up(end):
        raise CiaError('damaged (its contents are longer than it says)')
    return title, out, secret


def _program(head):
    """Checks a program's first 0x200 bytes: its length."""
    if head[0x100:0x104] != b'NCCH':
        raise CiaError('damaged, or not a 3DS program')
    if not head[0x18F] & 0x04:
        raise Encrypted('encrypted')
    return _le(head, 0x104, 4) * (UNIT << min(head[0x18E], 8))


def _parts(r, size, name):
    """(title ID, [(partition, place, length)], the game's first 0x200 bytes)."""
    if name.lower().endswith('.cxi'):
        head = r.take(0, UNIT)
        n = _program(head)
        if n > size:
            raise CiaError('cut short')
        return _le(head, 0x118, 8), [(0, 0, n)], head
    title, parts, secret = _contents(r, size)
    kind = title >> 32
    if kind != 0x00040000:
        raise CiaError(KINDS.get(kind, 'a part of the 3DS itself, not a game'))
    if secret:
        raise Encrypted('encrypted')
    if not parts or parts[0][0] != 0:
        raise CiaError('damaged (the game itself is missing)')
    head = r.take(parts[0][1], UNIT)
    if _program(head) > parts[0][2]:
        raise CiaError('cut short')
    return title, [p for p in parts if p[0] < 8], head


def info(f, size, name):
    """{'Code': product code, 'Title': 'Name (Region)' from its own icon, or ''} of a game; CiaError says why it can't be used."""
    r = _Reader(f)
    _, parts, head = _parts(r, size, name)
    code = re.sub(r'[^A-Z0-9-]', '', head[0x150:0x160].decode('latin-1'))
    return {'Code': code, 'Title': _icon_title(r, parts[0][1], head)}


def _icon_title(r, at, head):
    try:
        exefs, n = _le(head, 0x1A0, 4) * UNIT, _le(head, 0x1A4, 4) * UNIT
        if not n:
            return ''
        h = r.take(at + exefs, UNIT)
        for i in range(10):
            e = h[16 * i:16 * i + 16]
            if e[:8].rstrip(b'\0') == b'icon' and _le(e, 12, 4) >= 0x36C0:
                d = r.take(at + exefs + UNIT + _le(e, 8, 4), 0x36C0)
                break
        else:
            return ''
        if d[:4] != b'SMDH':
            return ''
        for lang in (1, 0, *range(2, 12)):   # English, Japanese, then the others
            t = d[8 + 0x200 * lang:8 + 0x200 * lang + 0x80].decode('utf-16-le', 'replace').split('\0')[0]
            t = re.sub(r'[\s\x00-\x1f\ufffd]+', ' ', t).strip()
            if t:
                break
        else:
            return ''
        lock = _le(d, 0x2018, 4)
        where = 'World' if lock & 0x7F == 0x7F else ', '.join(name for bit, name in REGIONS[1:] if lock & bit and not (bit == 8 and lock & 4))
        return re.sub(r'[<>"/\\|?*]', '', re.sub(r'\s*:\s*', ' - ', t)).strip() + (f' ({where})' if where else '')
    except CiaError:
        return ''


def needs_title(stem):
    """True for a file named after a number or code (0004000000123400, CTR-P-ABCE), which says nothing about the game."""
    return bool(re.fullmatch(r'[\s_.-]*(0004[0-9a-f]{12}|(CTR|KTR|TWL)[-_][A-Z0-9][-_][A-Z0-9]{4}|[0-9a-f]{8})([\s_.-].{0,12})?', stem, re.I))


def convert(f, size, name, out, tell=None):
    """Writes the game as a .3ds to the open file out."""
    r = _Reader(f)
    title, parts, head = _parts(r, size, name)
    at, table, ids = FIRST, bytearray(0x40), bytearray(0x40)
    for index, _, n in parts:
        table[8 * index:8 * index + 8] = (at // UNIT).to_bytes(4, 'little') + (_up(n, UNIT) // UNIT).to_bytes(4, 'little')
        ids[8 * index:8 * index + 8] = title.to_bytes(8, 'little')
        at += _up(n, UNIT)
    if at > MOST:
        raise CiaError('damaged (too big)')
    ncsd = bytearray(FIRST)
    ncsd[0x100:0x104] = b'NCSD'
    ncsd[0x104:0x108] = (at // UNIT).to_bytes(4, 'little')
    ncsd[0x108:0x110] = title.to_bytes(8, 'little')
    ncsd[0x120:0x160] = table
    ncsd[0x18C], ncsd[0x18D] = 1, 1   # (a 3DS game, on a cartridge without its own save memory)
    ncsd[0x190:0x1D0] = ids
    ncsd[0x1000:0x1008] = title.to_bytes(8, 'little')
    ncsd[0x1100:0x1200] = head[0x100:0x200]
    out.write(ncsd)
    for i, (_, start, n) in enumerate(parts):
        done = 0
        if i == 0:   # (its start was read already)
            out.write(head)
            done = UNIT
        while done < n:
            b = r.take(start + done, min(1 << 22, n - done))
            out.write(b)
            done += len(b)
            if tell:
                tell(len(b))
        out.write(b'\0' * (_up(n, UNIT) - n))
