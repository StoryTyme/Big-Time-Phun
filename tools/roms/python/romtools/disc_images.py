"""Disc images emulators don't read, turned into a .cue with one .bin per track.

  .nrg          Nero Burning ROM (version 1 and 2, disc-at-once and track-at-once)
  .mds + .mdf   Alcohol 120%
  .ccd + .img   CloneCD (its .sub, the subchannel data, is not needed)
  .pbp          a PlayStation disc (or several) packed for the PSP, as PSX2PSP and others make them

Tracks are written as stored: a data track kept as 2048-byte sectors becomes MODE1/2048 (emulators and
chdman read it; the image never held the raw sector headers), raw 2352-byte sectors stay raw, and
subchannel data (2448-byte sectors) is dropped. Each track's file starts at its pregap (INDEX 00), as on
Redump, except the first track's, which is never stored. CD audio in the wrong byte order is put right.

A disc in several sessions (Dreamcast games on a CD-R have two) keeps them: the .cue says where each starts (REM SESSION), which
chdman and the Dreamcast emulators read. The gap between two sessions is not stored, as on Redump.

A .cdi (DiscJuggler) of a Dreamcast game is not converted: the Dreamcast emulators read it as it is. It is only checked (cdi_problem).
"""

import array
import os
import re
import struct
import zlib

from . import slow as SL

IMAGE_EXT = re.compile(r'\.(nrg|mds|ccd|pbp)$', re.I)
COMPANIONS = {'.mds': ['.mdf'], '.ccd': ['.img', '.sub']}   # files a descriptor reads (same name)
CHUNK = 1 << 22


class ImageError(Exception):
    pass


def companions(path):
    """The files an image needs besides itself (.mdf for .mds, .img and .sub for .ccd), those that exist."""
    base, ext = os.path.splitext(path)
    out = []
    for e in COMPANIONS.get(ext.lower(), []):
        for cand in (base + e, base + e.upper()):
            if os.path.exists(cand):
                out.append(cand)
                break
    return out


def _msf(sectors):
    return f'{sectors // 4500:02d}:{sectors // 75 % 60:02d}:{sectors % 75:02d}'


# ------------------------------------------------------------------ the track list each format gives
# A track: Number, Audio (bool), Size (bytes per sector as stored), Keep (bytes of each sector to write: 2048,
# 2336 or 2352), Pregap (sectors stored before INDEX 01), Start (byte offset of the first stored sector, pregap
# included), Sectors (stored sectors, pregap included), File (where the bytes are).

def nrg_tracks(path):
    with open(path, 'rb') as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(-12, 2)
        tail = f.read(12)
        if tail[:4] == b'NER5':
            v2, off = True, struct.unpack('>Q', tail[4:])[0]
        elif tail[4:8] == b'NERO':
            v2, off = False, struct.unpack('>I', tail[8:])[0]
        else:
            raise ImageError('not a Nero image (no NERO/NER5 footer)')
        if not 0 < off < size:
            raise ImageError('damaged Nero image (bad footer)')
        f.seek(off)
        chunks = {}
        while f.tell() < size:
            head = f.read(8)
            if len(head) < 8:
                break
            cid, ln = head[:4], struct.unpack('>I', head[4:])[0]
            chunks.setdefault(cid, []).append(f.read(ln))
            if cid == b'END!':
                break
    sinf = chunks.get(b'SINF', [])
    tracks = []
    daos, cues, etns = chunks.get(b'DAOX' if v2 else b'DAOI') or [], chunks.get(b'CUEX') or chunks.get(b'CUES') or [], chunks.get(b'ETN2' if v2 else b'ETNF') or []
    many = max(1, len(sinf))   # (each session has a track list of its own, in order)
    if many > 1 and len(daos) != many and len(etns) != many:
        raise ImageError('a multi-session Nero image whose track lists are not all there')
    for n in range(many):
        if len(daos) == many or daos and many == 1:
            found = _nrg_dao(path, daos[n], cues[n] if n < len(cues) else b'', v2)
        elif etns:
            found = _nrg_tao(path, etns[n], v2, len(tracks))
        else:
            raise ImageError('a Nero image without a track list this tool reads')
        # a session's first track: its stored pregap (silence before INDEX 01) is not part of a cue/bin
        if found and found[0]['Pregap']:
            t = found[0]
            t['Start'] += t['Pregap'] * t['Size']
            t['Sectors'] -= t['Pregap']
            t['Pregap'] = 0
        for t in found:
            t['Session'] = n + 1
        tracks += found
    for t in tracks:
        if t['Size'] not in (2048, 2336, 2352, 2448):
            raise ImageError(f"track {t['Number']}: {t['Size']}-byte sectors are not supported")
    return tracks


def _nrg_dao(path, d, cue, v2):
    """The tracks of a session written disc-at-once."""
    tracks = []
    q = 8 if v2 else 4
    entry = 12 + 2 + 1 + 3 + 3 * q
    # control bits (data or audio) per track, from the cue sheet chunk
    ctl = {}
    for i in range(0, len(cue) - 7, 8):
        mode, tno = cue[i], cue[i + 1]
        if 0 < _bcd(tno, v2) < 100:
            ctl[_bcd(tno, v2)] = mode
    first = d[20]
    for i in range((len(d) - 22) // entry):
        r = d[22 + entry * i:22 + entry * (i + 1)]
        ss, mode = struct.unpack('>HB', r[12:15])
        i0, i1, end = struct.unpack('>QQQ' if v2 else '>III', r[18:18 + 3 * q])
        num = first + i
        # Nero's mode codes: 0x07 / 0x10 audio (0x10 with subchannel); 0x00, 0x02, 0x03, 0x05, 0x06, 0x0F, 0x11 data
        audio = mode in (0x07, 0x10) if mode in (0x00, 0x02, 0x03, 0x05, 0x06, 0x07, 0x0F, 0x10, 0x11) \
            else (num in ctl and not ctl[num] & 0x40)
        tracks.append({'Number': num, 'Audio': audio, 'Size': ss, 'Pregap': (i1 - i0) // ss, 'Start': i0,
                       'Sectors': (end - i0) // ss, 'File': path, 'Mode': mode})
    return tracks


def _nrg_tao(path, d, v2, before):
    """The tracks of a session written track-at-once; before: how many tracks earlier sessions have."""
    tracks = []
    q = 8 if v2 else 4
    entry = 2 * q + 12
    for i in range(len(d) // entry):
        r = d[entry * i:entry * (i + 1)]
        start, ln = struct.unpack('>QQ' if v2 else '>II', r[:2 * q])
        mode = struct.unpack('>I', r[2 * q:2 * q + 4])[0]
        ss = {0: 2048, 3: 2336, 6: 2352, 7: 2352, 16: 2448, 17: 2448}.get(mode)
        if not ss:
            raise ImageError(f'a Nero track mode this tool does not know ({mode})')
        tracks.append({'Number': before + i + 1, 'Audio': mode in (7, 16), 'Size': ss, 'Pregap': 0, 'Start': start,
                       'Sectors': ln // ss, 'File': path, 'Mode': mode})
    return tracks


def _bcd(b, v2):
    """Track numbers in Nero's cue sheet: BCD in version 1, plain in version 2."""
    return b if v2 else (b >> 4) * 10 + (b & 15)


def mds_tracks(path):
    with open(path, 'rb') as f:
        d = f.read()
    if d[:16] != b'MEDIA DESCRIPTOR':
        raise ImageError('not an Alcohol 120% descriptor (.mds)')
    sessions, off = struct.unpack_from('<H', d, 0x14)[0], struct.unpack_from('<I', d, 0x50)[0]
    mdf = companions(path)
    if not mdf:
        raise ImageError(f'{os.path.basename(path)}: its .mdf is missing')
    tracks = []
    for n in range(max(1, sessions)):
        at = off + 24 * n
        blocks, toff = struct.unpack_from('<B', d, at + 10)[0], struct.unpack_from('<I', d, at + 20)[0]
        for i in range(blocks):
            b = toff + 80 * i
            mode, point = d[b], d[b + 4]
            if point == 0 or point >= 0xA0:
                continue
            extra, ss = struct.unpack_from('<IH', d, b + 12)
            start_sector, start_off = struct.unpack_from('<IQ', d, b + 36)
            pregap, length = struct.unpack_from('<II', d, extra) if extra else (0, 0)
            # the mode's low nibble: 9 audio, A mode 1, B mode 2, C/D mode 2 form 1/2
            tracks.append({'Number': point, 'Audio': mode & 0x0F == 9, 'Size': ss, 'Pregap': pregap, 'Start': start_off,
                           'Sectors': length, 'File': mdf[0], 'Mode': mode, 'Index1': start_sector, 'Session': n + 1})
    tracks.sort(key=lambda t: t['Number'])
    # The .mdf holds the disc as one stream: each track's pregap sits just before its INDEX 01 (that of a session's first
    # track is not stored). Track lengths in the descriptor leave the next track's pregap out.
    total = os.path.getsize(mdf[0])
    first = [not n or t['Session'] != tracks[n - 1]['Session'] for n, t in enumerate(tracks)]
    for n, t in enumerate(tracks):
        if first[n]:
            t['Pregap'] = 0
        elif t['Pregap']:
            t['Start'] -= t['Pregap'] * t['Size']
    for n, t in enumerate(tracks):
        nxt = tracks[n + 1]['Start'] if n + 1 < len(tracks) else total
        room = (nxt - t['Start']) // t['Size']
        last = n + 1 < len(tracks) and first[n + 1]   # (of its session: what may lie between two sessions is not the track's)
        t['Sectors'] = min(room, t['Pregap'] + t['Sectors']) if last and t['Sectors'] else room
    return tracks


def ccd_tracks(path):
    with open(path, encoding='latin-1') as f:
        text = f.read()
    img = [c for c in companions(path) if c.lower().endswith('.img')]
    if not img:
        raise ImageError(f'{os.path.basename(path)}: its .img is missing')
    found = []
    for m in re.finditer(r'^\[TRACK\s+(\d+)\]\s*$(.*?)(?=^\[|\Z)', text, re.M | re.S | re.I):
        body = m.group(2)
        mode = int((re.search(r'^MODE\s*=\s*(\d+)', body, re.M | re.I) or [0, 0])[1])
        i0 = re.search(r'^INDEX\s+0\s*=\s*(\d+)', body, re.M | re.I)
        i1 = int(re.search(r'^INDEX\s+1\s*=\s*(\d+)', body, re.M | re.I).group(1))
        found.append({'Number': int(m.group(1)), 'Audio': mode == 0, 'I0': int(i0.group(1)) if i0 else i1, 'I1': i1})
    if not found:
        raise ImageError('no tracks in the .ccd')
    sectors = os.path.getsize(img[0]) // 2352
    entries = [{k.upper(): v for k, v in re.findall(r'^(\w+)\s*=\s*(\S+)', m, re.M)} for m in re.findall(r'^\[Entry\s+\d+\]\s*$(.*?)(?=^\[|\Z)', text, re.M | re.S | re.I)]
    if len({e.get('SESSION') for e in entries}) > 1:
        return _ccd_sessions(found, entries, img[0], sectors)
    tracks = []
    for n, t in enumerate(found):
        begin = t['I1'] if n == 0 else t['I0']
        end = found[n + 1]['I0'] if n + 1 < len(found) else sectors
        tracks.append({'Number': t['Number'], 'Audio': t['Audio'], 'Size': 2352, 'Pregap': t['I1'] - begin,
                       'Start': begin * 2352, 'Sectors': end - begin, 'File': img[0], 'Mode': None})
    return tracks


def _ccd_sessions(found, entries, img, sectors):
    """The tracks of a CloneCD image with several sessions: they follow each other in the .img, without what lies between them on the
    disc, so their places come from the disc's own table of contents (the .ccd's entries)."""
    tracks, base, known = [], 0, {t['Number']: t for t in found}
    try:
        toc = [(int(e['SESSION'], 0), int(e['POINT'], 0), int(e['PLBA'], 0), int(e.get('CONTROL', '0'), 0)) for e in entries]
    except (KeyError, ValueError):
        raise ImageError('a damaged .ccd (its table of contents)')
    for s in sorted({x[0] for x in toc}):
        mine = sorted(x[1:] for x in toc if x[0] == s and 0 < x[1] < 100)
        end = next((x[2] for x in toc if x[0] == s and x[1] == 0xA2), None)
        if not mine or end is None:
            raise ImageError('a damaged .ccd (its table of contents)')
        begin = mine[0][1]
        gap = [known[p]['I1'] - known[p]['I0'] if i and p in known else 0 for i, (p, _, _) in enumerate(mine)]
        for i, (p, at, control) in enumerate(mine):
            a, b = at - gap[i], mine[i + 1][1] - gap[i + 1] if i + 1 < len(mine) else end
            if b <= a:
                raise ImageError('a damaged .ccd (its table of contents)')
            tracks.append({'Number': p, 'Audio': not control & 4, 'Size': 2352, 'Pregap': gap[i], 'Start': (base + a - begin) * 2352,
                           'Sectors': b - a, 'File': img, 'Mode': None, 'Session': s})
        base += end - begin
    if base != sectors:
        raise ImageError("a multi-session CloneCD image whose .img doesn't fit its .ccd")
    return tracks


# ------------------------------------------------------------------ .pbp: PlayStation discs packed for the PSP
# A .pbp is a header with the places of eight parts; PARAM.SFO (the title) is the first, DATA.PSAR the last. For a
# PlayStation game that one starts with PSISOIMG0000 (one disc) or PSTITLEIMG000000 (several: their places at 0x200).
# Of each disc: its ID at 0x400, its track list at 0x800, separately stored music at 0xC00, the places of its pieces
# (16 raw sectors each, deflated or as they are) at 0x4000, the pieces from 0x100000.
PBP_PIECE = 16 * 2352
SYNC = b'\0' + b'\xff' * 10 + b'\0'
_ENCRYPTED = "bought from Sony's store: it is encrypted for one console"
_SONY_AUDIO = "its CD music is stored apart, in Sony's own compressed format, so the disc's tracks can't be made again"
_SONY_PACKED = "packed in Sony's own format (only .pbp files packed the usual way are read)"


def _sfo(d):
    """PARAM.SFO's texts, as {name: text}."""
    out = {}
    if d[:4] != b'\0PSF' or len(d) < 20:
        return out
    try:
        keys, data, n = struct.unpack_from('<III', d, 8)
        for i in range(min(n, 64)):
            k, kind, size, _, at = struct.unpack_from('<HHIII', d, 20 + 16 * i)
            if kind in (0x0204, 0x0004):
                name = d[keys + k:d.index(b'\0', keys + k)].decode('latin-1')
                out[name] = d[data + at:data + at + size].split(b'\0')[0].decode('utf-8', 'replace').strip()
    except (struct.error, ValueError):
        pass
    return out


def pbp_info(f):
    """What a .pbp says about itself, from an open file or a stream that only reads forward: {'Title', 'Id', 'Discs': where each
    disc starts}. ImageError says why it is not a PlayStation game this tool reads."""
    at = [0]

    def skip_to(where):
        while at[0] < where:
            b = f.read(min(1 << 20, where - at[0]))
            if not b:
                raise ImageError('damaged .pbp (it ends early)')
            at[0] += len(b)

    def take(n):
        b = b''
        while len(b) < n:
            more = f.read(n - len(b))
            if not more:
                raise ImageError('damaged .pbp (it ends early)')
            b += more
        at[0] += n
        return b
    head = take(40)
    if head[:4] != b'\0PBP':
        raise ImageError('not a .pbp')
    parts = struct.unpack('<8I', head[8:])
    if not 40 <= parts[0] <= parts[1] <= parts[7]:
        raise ImageError('damaged .pbp (bad header)')
    skip_to(parts[0])
    sfo = _sfo(take(min(parts[1] - parts[0], 1 << 16)))
    skip_to(parts[7])
    psar = parts[7]
    try:
        magic = take(0x400)
    except ImageError:
        raise ImageError('a PSP program, not a PlayStation game')
    discs = [0]
    if magic[:16] == b'PSTITLEIMG000000':
        discs = [x for x in struct.unpack_from('<5I', magic, 0x200) if x]
        if not discs:
            raise ImageError(_ENCRYPTED)
        skip_to(psar + discs[0])
        magic = take(0x400)
    if magic[:12] != b'PSISOIMG0000':
        raise ImageError('a PSP program, not a PlayStation game')
    first = take(16)
    if first[:4] == b'\0PGD':
        raise ImageError(_ENCRYPTED)
    return {'Title': sfo.get('TITLE', ''), 'Id': first.strip(b'\0').decode('latin-1').strip('_').replace('_', '-'), 'Discs': [psar + x for x in discs]}


def pbp_problem(path):
    """Why a .pbp can't be used as a PlayStation game, or ''."""
    try:
        with open(path, 'rb') as f:
            n = len(pbp_info(f)['Discs'])
        for disc in range(1, n + 1):
            pbp_tracks(path, disc)
    except ImageError as e:
        return str(e)
    except OSError as e:
        return f'unreadable: {e}'
    return ''


class PbpDisc:
    """One disc of a .pbp, read as if it were its .bin."""
    def __init__(self, path, disc=1):
        self.f = open(path, 'rb')
        try:
            starts = pbp_info(self.f)['Discs']
            if not 1 <= disc <= len(starts):
                raise ImageError(f'no disc {disc} in it')
            self.at = starts[disc - 1]
            self.f.seek(self.at)
            self.head = self.f.read(0x4000)
            table = self.f.read(0x100000 - 0x4000)
        except BaseException:
            self.f.close()
            raise
        if self.head[0x400:0x404] == b'\0PGD':
            self.f.close()
            raise ImageError(_ENCRYPTED)
        self.pieces = []
        for i in range(0, len(table) - 31, 32):
            where, size = struct.unpack_from('<IH', table, i)
            if not size:
                break
            if size > PBP_PIECE:
                self.f.close()
                raise ImageError('damaged .pbp (bad list of pieces)')
            self.pieces.append((where, size))
        if not self.pieces:
            self.f.close()
            raise ImageError('damaged .pbp (no list of pieces)')
        self.pos, self.last = 0, (-1, b'')

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.f.close()

    def piece(self, n):
        if self.last[0] != n:
            where, size = self.pieces[n]
            self.f.seek(self.at + 0x100000 + where)
            b = self.f.read(size)
            if len(b) < size:
                raise ImageError('the .pbp ends early')
            if size < PBP_PIECE:
                try:
                    b = zlib.decompressobj(-15).decompress(b, PBP_PIECE)
                except zlib.error:
                    raise ImageError(_SONY_PACKED if n == 0 else 'damaged .pbp (a piece can\'t be unpacked)')
                if len(b) < PBP_PIECE and n < len(self.pieces) - 1:
                    raise ImageError('damaged .pbp (a piece is too short)')
            self.last = (n, b)
        return self.last[1]

    def seek(self, pos):
        self.pos = pos

    def read(self, n):
        out = []
        while n > 0 and self.pos // PBP_PIECE < len(self.pieces):
            i, skip = divmod(self.pos, PBP_PIECE)
            b = self.piece(i)[skip:skip + n]
            if not b:
                break
            out.append(b)
            self.pos += len(b)
            n -= len(b)
        return b''.join(out)


def pbp_tracks(path, disc=1):
    with PbpDisc(path, disc) as d:
        d.piece(0)   # (says it when its packing is not one this tool reads)
        toc = {}
        for i in range(0x800, 0x800 + 1020, 10):
            e = d.head[i:i + 10]
            if not any(e):
                break
            toc.setdefault(e[2], e)
        msf = lambda b: sum(((x >> 4) * 10 + (x & 15)) * n for x, n in zip(b, (4500, 75, 1)))
        numbers = sorted((x >> 4) * 10 + (x & 15) for x in toc if 1 <= x <= 0x99)
        entry = lambda n: toc[n // 10 * 16 + n % 10]
        if numbers[:1] != [1] or numbers != list(range(1, len(numbers) + 1)):
            numbers = [1]   # (no track list: one data track)
        lead = msf(entry(1)[7:]) if 1 in toc else 150
        lead = lead if lead in (0, 150) else 150
        audio = lambda n: n > 1 and not entry(n)[0] & 0x40
        starts = [0] + [msf(entry(n)[7:]) - lead for n in numbers[1:]]
        stored = (len(d.pieces) - 1) * 16 + len(d.piece(len(d.pieces) - 1)) // 2352
        if struct.unpack_from('<I', d.head, 0xC00)[0] and len(numbers) > 1 or starts[-1] >= stored:
            raise ImageError(_SONY_AUDIO)
        if starts != sorted(set(starts)):
            raise ImageError('damaged .pbp (bad track list)')
        # Where the disc ends: the track list's end, when it fits the last piece (some programs leave it wrong)
        end = msf(toc[0xA2][7:]) - lead if 0xA2 in toc else 0
        if not stored - 16 < end <= stored:
            end = stored

        def sector(n, size=2352):
            d.seek(n * 2352)
            return d.read(size)
        sector(0, 16)
        if not audio(numbers[-1]):   # the filling up of the last piece: a data track's sectors are never empty
            while end > stored - 16 and end > 1 and not any(sector(end - 1)):
                end -= 1
        tracks = []
        for i, n in enumerate(numbers):
            gap = 0
            if i:
                # The list has no pregaps: 2 seconds, unless the data track before it shows where it ends
                gap = min(150, starts[i] - starts[i - 1] - 1)
                if audio(n) and not audio(numbers[i - 1]):
                    for back in range(1, min(600, starts[i] - starts[i - 1])):
                        if sector(starts[i] - back, 12) == SYNC:
                            gap = back - 1
                            break
            tracks.append({'Number': n, 'Audio': audio(n), 'Size': 2352, 'Pregap': gap, 'Start': (starts[i] - gap) * 2352, 'Sectors': 0,
                           'File': path, 'Mode': None, 'Open': lambda: PbpDisc(path, disc)})
        for t, nxt in zip(tracks, tracks[1:] + [{'Start': end * 2352}]):
            t['Sectors'] = (nxt['Start'] - t['Start']) // 2352
        return tracks


def disc_count(path):
    """How many discs an image holds (a .pbp can hold up to five)."""
    if not path.lower().endswith('.pbp'):
        return 1
    with open(path, 'rb') as f:
        return len(pbp_info(f)['Discs'])


def disc_size(path, disc=1):
    """About how big the converted disc is."""
    if not path.lower().endswith('.pbp'):
        return os.path.getsize(path)
    with PbpDisc(path, disc) as d:
        return len(d.pieces) * PBP_PIECE


def checksums(path, disc=1):
    """[(crc, size)] of each track as convert() writes it, to find the disc in Redump."""
    out, tracks = [], tracks_of(path, disc)
    s = SL.Slow('Reading', sum(t['Sectors'] * t['Size'] for t in tracks), name=os.path.basename(path))
    for t in tracks:
        c, left = 0, t['Sectors'] * t['Size']
        with _open(t) as f:
            f.seek(t['Start'])
            while left > 0:
                b = f.read(min(left, CHUNK))
                if not b:
                    raise ImageError(f"{os.path.basename(path)} ends early (track {t['Number']})")
                c = zlib.crc32(b, c)
                left -= len(b)
                s.add(len(b))
        out.append((format(c, '08x'), t['Sectors'] * t['Size']))
    return out


def _open(t):
    """A track's file: a real one, or a disc read out of a .pbp."""
    return t['Open']() if t.get('Open') else open(t['File'], 'rb')


def tracks_of(path, disc=1):
    e = os.path.splitext(path)[1].lower()
    if e == '.pbp':
        return pbp_tracks(path, disc)
    return {'.nrg': nrg_tracks, '.mds': mds_tracks, '.ccd': ccd_tracks}[e](path)


# ------------------------------------------------------------------ .cdi (DiscJuggler): checked, never converted
CDI_SECTOR = {0: 2048, 1: 2336, 2: 2352, 3: 2368, 4: 2448}
CDI_MARK = bytes([0, 0, 1, 0, 0, 0, 255, 255, 255, 255])


def cdi_tracks(path):
    """A .cdi's tracks: Session, Size (bytes per sector), Pregap, Sectors (pregap included), Start (byte offset)."""
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        if size < 16:
            raise ImageError('the track list is missing')
        f.seek(-8, 2)
        version, where = struct.unpack('<II', f.read(8))
        if version not in (0x80000004, 0x80000005, 0x80000006):
            raise ImageError('the track list at its end is missing')
        at = size - where if version == 0x80000006 else where   # (3.5 counts from the end)
        if not 0 < at < size - 8:
            raise ImageError('the track list is not where it should be')
        f.seek(at)
        d = f.read(1 << 20)
    p, tracks, start = 2, [], 0
    try:
        for session in range(1, struct.unpack_from('<H', d, 0)[0] + 1):
            count = struct.unpack_from('<H', d, p)[0]
            p += 2
            for _ in range(count):
                p += 12 if struct.unpack_from('<I', d, p)[0] else 4
                if d[p:p + 10] != CDI_MARK or d[p + 10:p + 20] != CDI_MARK:
                    raise ImageError('the track list is damaged')
                p += 24
                p += 1 + d[p] + 19
                p += 12 if struct.unpack_from('<I', d, p)[0] == 0x80000000 else 4
                p += 2
                pregap, length = struct.unpack_from('<II', d, p)
                p += 8 + 6 + 4 + 12 + 4   # (6 unknown, the mode, 12 unknown, the disc address)
                total = struct.unpack_from('<I', d, p)[0]
                p += 4 + 16
                kind = struct.unpack_from('<I', d, p)[0]
                p += 4 + 29
                if version != 0x80000004:
                    p += 5
                    p += 4 + (78 if struct.unpack_from('<I', d, p)[0] == 0xFFFFFFFF else 0)
                if kind not in CDI_SECTOR:
                    raise ImageError('the track list is damaged')
                tracks.append({'Session': session, 'Size': CDI_SECTOR[kind], 'Pregap': pregap, 'Sectors': max(total, pregap + length), 'Start': start})
                start += tracks[-1]['Sectors'] * CDI_SECTOR[kind]
            p += 12 if version == 0x80000004 else 13
    except (struct.error, IndexError):
        raise ImageError('the track list is damaged')
    if not tracks:
        raise ImageError('no tracks in it')
    if start > at:
        raise ImageError('it is cut short (tracks are missing)')
    return tracks


def is_dreamcast(path):
    """True for an .nrg, .mds or .ccd of a Dreamcast game: its start sector is in the last session's data."""
    try:
        for t in reversed(tracks_of(path)):
            if not t['Audio']:
                with _open(t) as f:
                    f.seek(t['Start'] + t['Pregap'] * t['Size'])
                    return b'SEGA SEGAKATANA' in f.read(64)
    except (ImageError, OSError, struct.error, IndexError):
        pass
    return False


def cdi_problem(path):
    """Why a .cdi can't be used as a Dreamcast game, or '' when it is a whole Dreamcast disc."""
    try:
        tracks = cdi_tracks(path)
    except ImageError as e:
        return f'not a whole .cdi: {e}'
    with open(path, 'rb') as f:
        for t in reversed(tracks):   # (the game is in the last session)
            f.seek(t['Start'] + t['Pregap'] * t['Size'])
            if b'SEGA SEGAKATANA' in f.read(64):
                return ''
    return 'not a Dreamcast disc'


# ------------------------------------------------------------------ writing the .cue and .bin files
def _swapped(t):
    """True when a CD audio track is stored byte-swapped (big-endian): it sounds smoother swapped."""
    with _open(t) as f:
        f.seek(t['Start'] + t['Size'] * min(t['Sectors'] // 2, 3000))
        b = f.read(t['Size'] * 100)
    if t['Size'] == 2448:
        b = b''.join(b[i:i + 2352] for i in range(0, len(b), 2448))
    b = b[:len(b) // 4 * 4]
    if len(b) < 4000:
        return False

    def rough(x):
        a = array.array('h')
        a.frombytes(x)
        left = a[0::2]
        return sum(abs(left[i] - left[i - 1]) for i in range(1, len(left))) + 1
    sw = bytearray(len(b))
    sw[0::2], sw[1::2] = b[1::2], b[0::2]
    return rough(bytes(sw)) * 2 < rough(b)


def _cue_mode(t, first_bytes):
    if t['Audio']:
        return 'AUDIO', 2352
    keep = 2352 if t['Size'] in (2352, 2448) else t['Size']
    if keep == 2048:
        return 'MODE1/2048', 2048
    if keep == 2336:
        return 'MODE2/2336', 2336
    # raw: the mode byte after the sync and address
    return ('MODE2/2352' if len(first_bytes) > 15 and first_bytes[15] == 2 else 'MODE1/2352'), 2352


def convert(path, dest, base, log=None, disc=1):
    """Writes base.cue and base (Track NN).bin (base.bin for one track) into dest. Returns the .cue's name."""
    tracks = tracks_of(path, disc)
    if not tracks:
        raise ImageError('no tracks found')
    swap = None
    lines, session = [], 0
    several = tracks[-1].get('Session', 1) > 1   # (REM SESSION: how Redump, chdman and the emulators mark them)
    s_ = SL.Slow('Converting', sum(t['Sectors'] * t['Size'] for t in tracks), name=base)
    for t in tracks:
        name = f'{base}.bin' if len(tracks) == 1 else f"{base} (Track {t['Number']:02d}).bin"
        with _open(t) as f:
            f.seek(t['Start'] + t['Pregap'] * t['Size'])
            head = f.read(16)
        mode, keep = _cue_mode(t, head)
        if t['Audio'] and swap is None:
            swap = _swapped(t)
            if swap and log:
                log(f'  {os.path.basename(path)}: CD audio is byte-swapped; putting it right')
        out = os.path.join(dest, name)
        with _open(t) as src, open(out + '.part', 'wb') as dst:
            src.seek(t['Start'])
            left = t['Sectors'] * t['Size']
            per = max(1, CHUNK // t['Size'])
            while left > 0:
                b = src.read(min(left, per * t['Size']))
                if not b:
                    raise ImageError(f"{os.path.basename(t['File'])} ends early (track {t['Number']})")
                left -= len(b)
                s_.add(len(b))
                if t['Size'] != keep:
                    s = t['Size']
                    b = b''.join(b[i:i + keep] for i in range(0, len(b), s))
                if t['Audio'] and swap:
                    sw = bytearray(len(b))
                    sw[0::2], sw[1::2] = b[1::2], b[0::2]
                    b = bytes(sw)
                dst.write(b)
        os.replace(out + '.part', out)
        if several and t['Session'] != session:
            session = t['Session']
            lines.append(f'REM SESSION {session:02d}')
        lines.append(f'FILE "{name}" BINARY')
        lines.append(f"  TRACK {t['Number']:02d} {mode}")
        if t['Pregap']:
            lines.append('    INDEX 00 00:00:00')
        lines.append(f"    INDEX 01 {_msf(t['Pregap'])}")
    cue = f'{base}.cue'
    with open(os.path.join(dest, cue), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    return cue
