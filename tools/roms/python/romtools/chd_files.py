"""Reads the start of the disc inside a .chd (MAME's compressed disc image, version 5), to tell which system it is for.
Nothing is unpacked to disk, and chdman is not needed: Python has the two methods data tracks are nearly always packed with."""

import functools
import lzma
import re
import struct
import zlib

FRAME = 2448   # a CD sector (2352 bytes) and its subcode (96)
SYNC = b'\0' + b'\xff' * 10 + b'\0'
SHORT = ('MODE1', 'MODE2_FORM1')   # sectors of 2048 bytes; all others are 2352-byte ones


class ChdError(OSError):
    """Not a .chd this can read."""


class _Bits:
    def __init__(self, data):
        self.data, self.at, self.end = data + bytes(8), 0, len(data) * 8

    def peek(self, n):
        byte, bit = divmod(self.at, 8)
        return int.from_bytes(self.data[byte:byte + 8], 'big') >> (64 - bit - n) & ((1 << n) - 1)

    def skip(self, n):
        self.at += n
        if self.at > self.end:
            raise ChdError('its map is cut off')

    def read(self, n):
        v = self.peek(n)
        self.skip(n)
        return v


class Chd:
    """An open .chd, read and seek as for a file. tracks: [{'Type', 'Frames', 'Start'}] of a CD, or [] for a DVD. gd: a Dreamcast GD-ROM."""

    def __init__(self, path):
        self.f = open(path, 'rb')
        try:
            self._open()
        except (struct.error, IndexError, ValueError) as e:
            self.f.close()
            raise ChdError(f'damaged ({e})') from e
        except OSError:
            self.f.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.f.close()

    def _open(self):
        h = self.f.read(124)
        if h[:8] != b'MComprHD' or len(h) < 124 or struct.unpack('>I', h[12:16])[0] != 5:
            raise ChdError('not a .chd of version 5')
        self.codecs = [h[16 + i * 4:20 + i * 4] for i in range(4)]
        self.size, self.map_at, meta, self.hunk, self.unit = struct.unpack('>QQQII', h[32:64])
        if not 0 < self.hunk <= 1 << 24 or not self.unit:
            raise ChdError('damaged')
        self.hunks = (self.size + self.hunk - 1) // self.hunk
        if any(h[104:124]):
            raise ChdError('it needs another .chd (its parent)')
        self.tracks, self.gd, seen, start = [], False, set(), 0
        while meta and meta not in seen:
            seen.add(meta)
            self.f.seek(meta)
            m = self.f.read(16)
            text = self.f.read(int.from_bytes(m[5:8], 'big')).decode('ascii', 'replace')
            self.gd |= m[:4] == b'CHGD'
            t = re.match(r'TRACK:\d+ TYPE:(\S+) .*?FRAMES:(\d+)', text)
            gap = re.search(r' PREGAP:(\d+) PGTYPE:V', text)   # (a pause that is stored)
            if t and m[:4] in (b'CHTR', b'CHT2', b'CHGD'):
                self.tracks.append({'Type': t.group(1), 'Frames': int(t.group(2)), 'Start': start + (int(gap.group(1)) if gap else 0)})
                start += -(-int(t.group(2)) // 4) * 4   # (each track is filled up to 4 sectors)
            meta = int.from_bytes(m[8:16], 'big')
        self._read_map()
        t = next((t for t in self.tracks if t['Type'] != 'AUDIO'), None)
        if self.tracks and not t:
            raise ChdError('only music on it')
        self.step = FRAME if t else 2048
        self.sector = 2352 if t and t['Type'] not in SHORT else 2048
        self.base, self.at = t['Start'] * FRAME if t else 0, 0

    def _read_map(self):
        """Where the hunks are: [(kind, place, length)]. Kind 0-3: packed with that codec, 4: as it is, 5: the same as hunk 'place'."""
        self.f.seek(self.map_at)
        if not any(self.codecs[0]):   # not packed at all
            raw = self.f.read(4 * self.hunks)
            self.map = [(4, int.from_bytes(raw[i:i + 4], 'big') * self.hunk, self.hunk) for i in range(0, len(raw), 4)]
            return
        m = self.f.read(16)
        size, at = int.from_bytes(m[:4], 'big'), int.from_bytes(m[4:10], 'big')
        length_bits, self_bits, parent_bits = m[12], m[13], m[14]
        bits = _Bits(self.f.read(min(size, 64 << 20)))
        lengths = []
        while len(lengths) < 16:   # the Huffman code of the kinds
            n = bits.read(4)
            if n != 1:
                lengths.append(n)
                continue
            n = bits.read(4)
            lengths += [1] if n == 1 else [n] * (bits.read(4) + 3)
        table, code = {}, 0
        for n in range(8, 0, -1):
            for sym in [i for i, x in enumerate(lengths[:16]) if x == n]:
                table[n, code] = sym
                code += 1
            code >>= 1
        used = sorted({n for n, _ in table})

        def symbol():
            for n in used:
                s = table.get((n, bits.peek(n)))
                if s is not None:
                    bits.skip(n)
                    return s
            raise ChdError('its map is damaged')
        kinds, last, again = [], 0, 0
        while len(kinds) < self.hunks:
            if again:
                again -= 1
            else:
                s = symbol()
                if s == 7:
                    again = 2 + symbol()
                elif s == 8:
                    again = 2 + 16 + (symbol() << 4)
                    again += symbol()
                else:
                    last = s
            kinds.append(last)
        self.map, same = [], 0
        for kind in kinds[:self.hunks]:
            if kind < 5:
                n = bits.read(length_bits) if kind < 4 else self.hunk
                bits.skip(16)
                self.map.append((kind, at, n))
                at += n
                continue
            if kind == 5:
                same = bits.read(self_bits)
            elif kind == 10:
                same += 1
            elif kind != 9:
                raise ChdError('it needs another .chd (its parent)')
            self.map.append((5, same, 0))

    @functools.lru_cache(8)
    def _hunk(self, n):
        for _ in range(9):
            kind, at, size = self.map[n]
            if kind != 5:
                break
            n = at
        else:
            raise ChdError('its map is damaged')
        self.f.seek(at)
        data = self.f.read(size)
        if kind == 4:
            return data
        codec = self.codecs[kind]
        try:
            if codec in (b'cdlz', b'cdzl'):
                frames = self.hunk // FRAME
                ecc, wide = (frames + 7) // 8, 3 if self.hunk >= 65536 else 2
                n = int.from_bytes(data[ecc:ecc + wide], 'big')
                body = self._unpack(codec == b'cdlz', data[ecc + wide:ecc + wide + n], frames * 2352)
                out = b''
                for i in range(frames):   # (a sector whose sync bytes were left out gets them back)
                    s = body[i * 2352:(i + 1) * 2352]
                    out += (SYNC + s[12:] if data[i // 8] >> (i % 8) & 1 else s) + bytes(FRAME - 2352)
                return out
            if codec in (b'lzma', b'zlib'):
                return self._unpack(codec == b'lzma', data, self.hunk)
        except (lzma.LZMAError, zlib.error, EOFError) as e:
            raise ChdError(f'damaged ({e})') from e
        raise ChdError(f"packed in a way this can't read ({codec.decode('ascii', 'replace')})")

    @staticmethod
    def _unpack(is_lzma, data, size):
        if is_lzma:
            d = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=[{'id': lzma.FILTER_LZMA1, 'lc': 3, 'lp': 0, 'pb': 2, 'dict_size': 1 << 26}])
        else:
            d = zlib.decompressobj(-15)
        out = d.decompress(data, size)
        if len(out) != size:
            raise ChdError('damaged')
        return out

    def seek(self, at):
        self.at = at

    def read(self, size):
        """Bytes of the first data track, as its .iso or .bin has them."""
        out = b''
        while len(out) < size:
            n, skip = divmod(self.at, self.sector)
            h, off = divmod(self.base + n * self.step + skip, self.hunk)
            if h >= self.hunks:
                break
            part = self._hunk(h)[off:off + min(self.sector - skip, size - len(out))]
            if not part:
                break
            out += part
            self.at += len(part)
        return out


def open_disc(path):
    """A disc image to read from, as open(path, 'rb') gives it; of a .chd, its first data track."""
    return Chd(path) if path.lower().endswith('.chd') else open(path, 'rb')


def is_gd(path):
    """True for a Dreamcast GD-ROM in a .chd."""
    try:
        with Chd(path) as c:
            return c.gd
    except OSError:
        return False
