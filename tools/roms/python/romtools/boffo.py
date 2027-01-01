"""The .boffo file: a 7z whose disc images were slimmed first. This file is in every one of them, and needs nothing but Python 3.8 or newer.

To get your files out without the ROM utilities: rename Games.boffo to Games.7z, unpack it with 7-Zip (7-zip.org), and run

    python _boffo/unboffo.py

in the folder it was unpacked to. It puts every disc image together again, checks it, and removes the slimmed parts.

How it works. A CD sector in a raw image has 2352 bytes, and up to 304 of them follow from the others: the sync mark, the address, the error
detection code (EDC) and the error correction code (ECC). They look like noise, so no packer can shrink them. Here they are left out, but only
where working them out again gives the very same bytes. Music (16 bit, stereo) is kept as the difference between each value and what the values
before it suggest: small numbers, which pack much better. Everything else is kept as it is.

  _boffo/recipe.json   {"Version": 1, "Files": [{"Name", "Size", "CRC", "SHA1", "Slim", "Sound", "Parts"}]}
  Slim, Sound          the names of the slimmed parts in the archive ("" for none)
  Parts                what the image is made of, in order:
    ["raw", n]                      n bytes from Slim
    ["cd", stride, address, kinds]  sectors, stride bytes apart, the first with this address (in sectors, 150 = 00:02:00); kinds: [[kind, how many], ...]
    ["xa", 0, 0, kinds]             the same for sectors of mode 2 without their first 16 bytes, so 2336 apart (.cdi and .nrg files have them)
    ["sound", [[bytes, side, a, b], ...]]   blocks of music from Sound
  Sectors go in groups of 4096. For each group, Slim has: what is left of each sector (KEEP below); then 4 bytes of subheader for each sector of
  mode 2; then the bytes past 2352 of each sector, when stride is more.
    kind 0: kept whole   1: mode 1   2: mode 2 form 1   3: mode 2 form 2   4: the same with an EDC of zero
  A block of music has n values for left and n for right (side 1: right minus left instead), each a or b times the difference from the value
  before it. Sound has the high bytes of left, those of right, the low bytes of left, those of right.
"""
import array
import hashlib
import json
import math
import os
import re
import sys
import zlib
from itertools import accumulate

RAW, BARE, GROUP, BLOCK = 2352, 2336, 4096, 1 << 20
SYNC = b'\0' + b'\xff' * 10 + b'\0'
RECIPE = '_boffo/recipe.json'
IMAGES = re.compile(r'\.(bin|img|iso|raw|mdf|nrg|cdi|sub|wav)$', re.I)
LEAST = 1 << 20   # smaller files are left as they are
KEEP = {0: (0, RAW), 1: (16, 2064), 2: (24, 2072), 3: (24, 2348), 4: (24, 2348)}   # the bytes of a sector that stay

# ------------------------------------------------------------------ the sums of a CD sector
# Done for thousands of sectors at a time: the same byte of each sector side by side (a column), as one big number for xor, and
# through bytes.translate for the tables.
_TWICE = bytes((i << 1 ^ (0x11d if i & 0x80 else 0)) & 255 for i in range(256))
_BACK = bytearray(256)
for _i in range(256):
    _BACK[_i ^ _TWICE[_i]] = _i
_BACK = bytes(_BACK)


def _edc_tables():
    t = []
    for i in range(256):
        for _ in range(8):
            i = i >> 1 ^ (0xD8018001 if i & 1 else 0)
        t.append(i)
    return [bytes(c >> 8 * k & 255 for c in t) for k in range(4)]


_EDC = _edc_tables()
_ROWS = [[((m >> 1) * 86 + (m & 1) + k * 88) % 2236 for m in range(52)] for k in range(43)]
_BCD = bytes(i // 10 * 16 + i % 10 for i in range(100))


def _num(b):
    return int.from_bytes(b, 'little')


def _edc(cols, n):
    t0, t1, t2, t3 = _EDC
    num = int.from_bytes
    a = b = c = d = 0
    for x in cols:
        i = (a ^ num(x, 'little')).to_bytes(n, 'little')
        a, b, c, d = (b ^ num(i.translate(t0), 'little'), c ^ num(i.translate(t1), 'little'), d ^ num(i.translate(t2), 'little'), num(i.translate(t3), 'little'))
    return [x.to_bytes(n, 'little') for x in (a, b, c, d)]


def _parity(rows, size):
    num = int.from_bytes
    a = b = 0
    for r in rows:
        x = num(r, 'little')
        b ^= x
        a = num((a ^ x).to_bytes(size, 'little').translate(_TWICE), 'little')
    p = num((num(a.to_bytes(size, 'little').translate(_TWICE), 'little') ^ b).to_bytes(size, 'little').translate(_BACK), 'little')
    return p.to_bytes(size, 'little') + (p ^ b).to_bytes(size, 'little')


def _ecc(cols, n):
    """The 276 columns after these 2064 (12 to 2075 of the sectors)."""
    p = _parity([b''.join(cols[86 * k:86 * k + 86]) for k in range(24)], 86 * n)
    cols = cols + [p[i * n:i * n + n] for i in range(172)]
    return p + _parity([b''.join([cols[i] for i in r]) for r in _ROWS], 52 * n)


def _ends(b, n, kind):
    """The columns at the end of the sectors in b that follow from the others, one after the other."""
    if kind == 1:
        c = [b[i::RAW] for i in range(2064)]
        e = _edc(c, n) + [bytes(n)] * 8
        return b''.join(e) + _ecc(c[12:] + e, n)
    c = [b[i::RAW] for i in range(16, 2072 if kind == 2 else 2348)]
    if kind == 3:
        return b''.join(_edc(c, n))
    if kind == 4:
        return bytes(4 * n)
    e = _edc(c, n)
    return b''.join(e) + _ecc([bytes(n)] * 4 + c + e, n)


def _address(lba):
    return bytes((_BCD[lba // 4500 % 100], _BCD[lba // 75 % 60], _BCD[lba % 75]))


def _lba(b):
    m, s, f = ((x >> 4) * 10 + (x & 15) for x in b[:3])
    return m * 4500 + s * 75 + f if s < 60 and f < 75 and all(x & 15 < 10 and x >> 4 < 10 for x in b[:3]) else -1


# ------------------------------------------------------------------ music
def _less(a, b, high, low, mask):
    """a - b, for many numbers of 16 bits side by side."""
    return ((a | high) - (b & low) ^ (a ^ b ^ high) & high) & mask


def _lanes(n):
    return _num(b'\0\x80' * n), _num(b'\xff\x7f' * n), (1 << 16 * n) - 1


def _bits(planes):
    """About how many bits these bytes need."""
    t = 0.0
    for p in planes:
        n = len(p)
        t += sum(-c * math.log2(c / n) for c in map(p.count, range(256)) if c)
    return t


def _steps(x, times, n, lanes):
    high, low, mask = lanes
    for _ in range(times):
        x = _less(x, x << 16 & mask, high, low, mask)
    return x


def _split(b):
    """Left, right, and right minus left, as numbers."""
    n = len(b) // 4
    v = memoryview(b).cast('H')
    left, right = _num(v[0::2].tobytes()), _num(v[1::2].tobytes())
    lanes = _lanes(n)
    return n, lanes, left, right, _less(right, left, *lanes)


def _choose(b):
    """The best choices for a piece of music, and how many bits it needs then, for each one it has now."""
    n, lanes, *three = _split(b)
    best = []
    for x in three:
        o = []
        for k in range(4):
            r = x.to_bytes(2 * n, 'little')
            o.append((_bits((r[1::2], r[0::2])), k))
            x = _steps(x, 1, n, lanes)
        best.append(min(o))
    side = best[2][0] < best[1][0]
    other = best[2 if side else 1]
    whole = _bits((b[0::2], b[1::2]))
    return (int(side), best[0][1], other[1]), (best[0][0] + other[0]) / whole if whole else 1


def _smaller(b):
    """(choice, how much of it is left compared with packing it as it is) for a piece of what may be music."""
    choice, gain = _choose(b)
    if gain >= 0.95:   # (no use to look further)
        return None, 1
    try:
        import lzma
        size = lambda x, **k: len(lzma.compress(x, lzma.FORMAT_RAW, filters=[dict({'id': lzma.FILTER_LZMA2, 'preset': 1}, **k)]))
        gain = size(_pack_sound(b, choice), lc=0, lp=0, pb=0) / size(b)
    except ImportError:
        gain = len(zlib.compress(_pack_sound(b, choice))) / len(zlib.compress(b))
    return (choice, gain) if gain < 0.95 else (None, 1)


def _pack_sound(b, choice):
    n, lanes, left, right, side = _split(b)
    x = _steps(left, choice[1], n, lanes).to_bytes(2 * n, 'little')
    y = _steps(side if choice[0] else right, choice[2], n, lanes).to_bytes(2 * n, 'little')
    return x[1::2] + y[1::2] + x[0::2] + y[0::2]


def _unpack_sound(b, choice):
    n = len(b) // 4
    out = []
    for j in (0, 1):
        r = bytearray(2 * n)
        r[1::2], r[0::2] = b[j * n:j * n + n], b[(j + 2) * n:(j + 3) * n]
        for _ in range(choice[1 + j]):
            v = array.array('h')
            v.frombytes(r)
            w = array.array('q', accumulate(v)).tobytes()
            r[0::2], r[1::2] = w[0::8], w[1::8]
        out.append(bytes(r))
    if choice[0]:
        high, low, _ = _lanes(n)
        a, s = _num(out[0]), _num(out[1])
        out[1] = ((a & low) + (s & low) ^ (a ^ s) & high).to_bytes(2 * n, 'little')
    z = bytearray(4 * n)
    for j in (0, 1):
        z[2 * j::4], z[2 * j + 1::4] = out[j][0::2], out[j][1::2]
    return bytes(z)


# ------------------------------------------------------------------ slimming
def _kinds(b, n, first, bare=False):
    """The kind of each sector of a group, once its sums were done and are the same."""
    kinds = bytearray(n)
    by = {}
    for i in range(n):
        s = i * RAW
        h = b[s:s + 24]
        if not bare and (h[:12] != SYNC or h[12:15] != _address(first + i)):
            continue
        k = 1 if h[15] == 1 and not bare else 0 if h[15] != 2 and not bare or h[16:20] != h[20:24] else 2 if not h[18] & 0x20 else 4 if b[s + 2348:s + 2352] == b'\0\0\0\0' else 3
        if k:
            by.setdefault(k, []).append(i)
    for k, idx in by.items():
        m = len(idx)
        c = b if m == n else b''.join([b[i * RAW:i * RAW + RAW] for i in idx])
        at = KEEP[k][1]
        want, there = _ends(c, m, k), b''.join([c[i::RAW] for i in range(at, RAW)])
        if want == there:
            wrong = b''
        else:
            wrong = (_num(want) ^ _num(there)).to_bytes(len(want), 'little')
        for j, i in enumerate(idx):
            if not wrong or not any(wrong[j::m]):
                kinds[i] = k
    return kinds


def _runs(kinds):
    out = []
    for k in kinds:
        if out and out[-1][0] == k:
            out[-1][1] += 1
        else:
            out.append([k, 1])
    return out


def _stride(b, p):
    """How far apart the sectors are from here on, or 0."""
    if b[p:p + 12] != SYNC or _lba(b[p + 12:p + 15]) < 0:
        return 0
    at = _lba(b[p + 12:p + 15])
    for s in (RAW, 2448, 2368):
        if b[p + s:p + s + 12] == SYNC and _lba(b[p + s + 12:p + s + 15]) == at + 1:
            return s
    return 0


def _find(b, p):
    """The next place from p on where sectors begin, or -1."""
    while True:
        p = b.find(SYNC, p)
        if p < 0 or _stride(b, p):
            return p
        p += 1


def _bare(b):
    """Where sectors of 2336 bytes begin in b, or -1: every 2336 bytes a subheader that is there twice, and the sums are right."""
    if len(b) < BARE * 12 or b.count(b[-1]) > len(b) * 0.9:
        return -1
    tries = 0
    for x in range(BARE):
        if b[x:x + 4] == b[x + 4:x + 8] and all(b[y:y + 4] == b[y + 4:y + 8] for y in range(x + BARE, x + BARE * 11, BARE)):
            tries += 1
            if tries > 5:   # (the same all over: no sectors)
                return -1
            some = [y for y in range(x, x + BARE * 11, BARE) if b.count(0, y, y + BARE) < 2000]   # (empty ones are right anywhere)
            if some and sum(map(bool, _kinds(b''.join([bytes(16) + b[y:y + BARE] for y in some]), len(some), 0, True))) * 2 > len(some):
                return x
    return -1


def slim(path, slim_to, sound_to):
    """Writes the slimmed parts of an image. Returns its line for the recipe, or None when there is nothing to gain."""
    size = os.path.getsize(path)
    if size < LEAST or not IMAGES.search(path):
        return None
    import mmap
    parts, saved, crc, sha = [], 0, 0, hashlib.sha1()
    with open(path, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m, open(slim_to, 'wb') as out, open(sound_to, 'wb') as snd:
        def bare(p, z):
            """Sectors of 2336 bytes from p on. Returns where they end."""
            nonlocal saved
            runs = []
            while z - p >= BARE:
                n = min(GROUP, (z - p) // BARE)
                b = b''.join([bytes(16) + m[p + i * BARE:p + i * BARE + BARE] for i in range(n)])
                kinds = _kinds(b, n, 0, True)
                more = len(kinds.rstrip(b'\0'))
                if more > n - 16:   # (a few that are different are part of it)
                    more = n
                if not more:
                    break
                kinds = kinds[:more]
                out.write(b''.join([b[i * RAW + (KEEP[k][0] if k else 16):i * RAW + KEEP[k][1]] for i, k in enumerate(kinds)]))
                out.write(b''.join([b[i * RAW + 16:i * RAW + 20] for i, k in enumerate(kinds) if k > 1]))
                saved += 280 * kinds.count(2)
                for r in _runs(kinds):
                    if runs and runs[-1][0] == r[0]:
                        runs[-1][1] += r[1]
                    else:
                        runs.append(r)
                p += more * BARE
                if more < GROUP:
                    break
            if runs:
                parts.append(['xa', 0, 0, runs])
            return p

        def keep(a, z):
            """Bytes between sectors: sectors without a sync mark, music where that helps, else as they are."""
            nonlocal saved
            blocks = []

            def close():
                if blocks:
                    parts.append(['sound', list(blocks)])
                    blocks.clear()
            while a < z:
                e = min(z, a + BLOCK)
                b = m[a:e]
                x = _bare(b[:BARE * 12]) if z - a >= LEAST else -1
                if x == 0:
                    close()
                    q = bare(a, z)
                    if q > a:
                        a = q
                        continue
                elif x > 0:
                    b = b[:x]
                whole = len(b) & ~3
                choice, gain = None, 1
                if whole >= 1 << 16 and b.count(0) < len(b) * 0.9:
                    q = whole // 2 & ~3
                    choice, gain = _smaller(b[q:q + (1 << 16)])   # (a piece from the middle says enough)
                if choice:
                    snd.write(_pack_sound(b[:whole], choice))
                    blocks.append([whole, *choice])
                    saved += whole * (1 - gain)
                    a += whole
                    if whole == len(b):
                        continue
                    b = b[whole:]
                close()
                out.write(b)
                if parts and parts[-1][0] == 'raw':
                    parts[-1][1] += len(b)
                else:
                    parts.append(['raw', len(b)])
                a += len(b)
            close()
        p = 0
        while p < size:
            q = _find(m, p)
            keep(p, size if q < 0 else q)
            if q < 0:
                break
            p, stride = q, _stride(m, q)
            first, runs, n = _lba(m[p + 12:p + 15]), [], 0
            while True:
                b = m[p:p + stride * GROUP]
                have = (len(b) + stride - RAW) // stride if len(b) >= RAW else 0
                more = 0   # (sectors that go on as they should; the last one may lack what is past 2352)
                while more < have and len(b) >= more * stride + stride and b[more * stride:more * stride + 12] == SYNC and b[more * stride + 12:more * stride + 15] == _address(first + n + more):
                    more += 1
                if not more:
                    break
                b = b[:more * stride]
                c = b if stride == RAW else b''.join([b[i * stride:i * stride + RAW] for i in range(more)])
                kinds = _kinds(c, more, first + n)
                out.write(b''.join([c[i * RAW + KEEP[k][0]:i * RAW + KEEP[k][1]] for i, k in enumerate(kinds)]))
                out.write(b''.join([c[i * RAW + 16:i * RAW + 20] for i, k in enumerate(kinds) if k > 1]))
                if stride > RAW:
                    out.write(b''.join([b[i * stride + RAW:i * stride + stride] for i in range(more)]))
                saved += sum(280 for k in kinds if k in (1, 2))
                for r in _runs(kinds):
                    if runs and runs[-1][0] == r[0]:
                        runs[-1][1] += r[1]
                    else:
                        runs.append(r)
                n += more
                p += more * stride
                if more < GROUP:
                    break
            if n:
                parts.append(['cd', stride, first, runs])
            else:   # (cannot happen: _find saw two of them)
                keep(p, p + 1)
                p += 1
        for a in range(0, size, BLOCK):
            b = m[a:a + BLOCK]
            crc = zlib.crc32(b, crc)
            sha.update(b)
    if saved < size / 100:
        return None
    return {'Size': size, 'CRC': crc, 'SHA1': sha.hexdigest(), 'Parts': parts}


# ------------------------------------------------------------------ and back
def pieces(entry, slim_file, sound_file):
    """The original bytes of an image, piece by piece."""
    def take(f, n):
        b = f.read(n)
        if len(b) != n:
            raise ValueError('a slimmed part is too short')
        return b
    for part in entry['Parts']:
        if part[0] == 'raw':
            n = part[1]
            while n:
                b = take(slim_file, min(n, BLOCK))
                n -= len(b)
                yield b
        elif part[0] == 'sound':
            for n, *choice in part[1]:
                yield _unpack_sound(take(sound_file, n), choice)
        elif part[0] in ('cd', 'xa'):
            what, stride, at, runs = part
            kinds = bytearray()
            for k, n in runs:
                kinds += bytes([k]) * n
            for g in range(0, len(kinds), GROUP):
                yield _group(kinds[g:g + GROUP], at + g, stride, lambda n: take(slim_file, n), what == 'xa')
        else:
            raise ValueError(f'this .boffo is from a newer version ({part[0]})')


def _group(kinds, at, stride, take, bare=False):
    n = len(kinds)
    sizes = [KEEP[k][1] - KEEP[k][0] if k or not bare else BARE for k in kinds]
    body = take(sum(sizes))
    subs = take(4 * sum(1 for k in kinds if k > 1))
    past = take((stride - RAW) * n if not bare else 0)
    sectors, p, s = [], 0, 0
    for i, k in enumerate(kinds):
        b = body[p:p + sizes[i]]
        p += sizes[i]
        if k:
            head = SYNC + _address(at + i) + (b'\1' if k == 1 else b'\2')
            if k > 1:
                head += subs[s:s + 4] * 2
                s += 4
            b = head + b + bytes(RAW - KEEP[k][1])
        elif bare:
            b = bytes(16) + b
        sectors.append(b)
    for k in set(kinds) - {0, 4}:
        idx = [i for i in range(n) if kinds[i] == k]
        m = len(idx)
        c = bytearray(b''.join([sectors[i] for i in idx]))
        e = _ends(bytes(c), m, k)
        for j, i in enumerate(range(KEEP[k][1], RAW)):
            c[i::RAW] = e[j * m:j * m + m]
        for j, i in enumerate(idx):
            sectors[i] = bytes(c[j * RAW:j * RAW + RAW])
    if bare:
        sectors = [b[16:] for b in sectors]
    elif stride > RAW:
        w = stride - RAW
        sectors = [b + past[i * w:i * w + w] for i, b in enumerate(sectors)]
    return b''.join(sectors)


def rebuild(entry, folder, to=None):
    """Puts an image together from its slimmed parts in folder: into the file to, or only to check it. True when it is the original."""
    crc, size, sha = 0, 0, hashlib.sha1()
    files = [open(os.path.join(folder, *entry[k].split('/')) if entry[k] else os.devnull, 'rb') for k in ('Slim', 'Sound')]
    out = open(to, 'wb') if to else None
    try:
        for b in pieces(entry, *files):
            crc = zlib.crc32(b, crc)
            sha.update(b)
            size += len(b)
            if out:
                out.write(b)
    finally:
        for f in files + [out] * bool(out):
            f.close()
    return (size, crc, sha.hexdigest()) == (entry['Size'], entry['CRC'], entry['SHA1'])


def safe(name):
    """A name in an archive that stays inside the folder it is unpacked to."""
    parts = name.replace('\\', '/').split('/')
    return bool(name) and not any(p in ('', '.', '..') or ':' in p for p in parts)


def restore(folder, say=print):
    """After a plain unpack with 7-Zip: puts every image in folder together, and removes the slimmed parts. Returns how many went wrong."""
    with open(os.path.join(folder, *RECIPE.split('/')), encoding='utf-8') as f:
        files = json.load(f)['Files']
    bad = 0
    for e in files:
        if not all(safe(x) for x in (e['Name'], e['Slim'], e['Sound']) if x):
            say(f"NOT RIGHT  {e['Name']}: its name leads out of this folder")
            bad += 1
            continue
        to = os.path.join(folder, *e['Name'].split('/'))
        parts = [os.path.join(folder, *e[k].split('/')) for k in ('Slim', 'Sound') if e[k]]
        if not any(map(os.path.exists, parts)) and os.path.exists(to):
            continue   # (done by an earlier run)
        try:
            os.makedirs(os.path.dirname(to), exist_ok=True)
            good = rebuild(e, folder, to + '.part')
        except (OSError, ValueError) as x:
            say(f"NOT RIGHT  {e['Name']}: {x}")
            good = False
        if good:
            os.replace(to + '.part', to)
            for p in parts:
                os.remove(p)
            say(f"ok  {e['Name']}")
        else:
            bad += 1
            say(f"NOT RIGHT  {e['Name']}: its slimmed parts were kept")
            if os.path.exists(to + '.part'):
                os.remove(to + '.part')
    return bad


if __name__ == '__main__':
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    wrong = restore(sys.argv[1] if len(sys.argv) > 1 else here)
    print('Done.' if not wrong else f"{wrong} file{'' if wrong == 1 else 's'} did not come back right.")
    sys.exit(1 if wrong else 0)
