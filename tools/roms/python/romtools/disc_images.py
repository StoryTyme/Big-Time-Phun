"""Disc images emulators don't read, turned into a .cue with one .bin per track.

  .nrg          Nero Burning ROM (version 1 and 2, disc-at-once and track-at-once)
  .mds + .mdf   Alcohol 120%
  .ccd + .img   CloneCD (its .sub, the subchannel data, is not needed)

Tracks are written as stored: a data track kept as 2048-byte sectors becomes MODE1/2048 (emulators and
chdman read it; the image never held the raw sector headers), raw 2352-byte sectors stay raw, and
subchannel data (2448-byte sectors) is dropped. Each track's file starts at its pregap (INDEX 00), as on
Redump, except the first track's, which is never stored. CD audio in the wrong byte order is put right.

A .cdi (DiscJuggler) of a Dreamcast game is not converted: it is a disc in two sessions, which a .cue can't hold
properly, and the Dreamcast emulators read it as it is. It is only checked (cdi_problem).
"""

import array
import os
import re
import struct

IMAGE_EXT = re.compile(r'\.(nrg|mds|ccd)$', re.I)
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
    if len(sinf) > 1:
        raise ImageError('a multi-session Nero image (not a game disc)')
    tracks = []
    dao = chunks.get(b'DAOX' if v2 else b'DAOI')
    if dao:
        d = dao[0]
        q = 8 if v2 else 4
        entry = 12 + 2 + 1 + 3 + 3 * q
        # control bits (data or audio) per track, from the cue sheet chunk
        ctl = {}
        cue = (chunks.get(b'CUEX') or chunks.get(b'CUES') or [b''])[0]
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
    else:
        etn = chunks.get(b'ETN2' if v2 else b'ETNF')
        if not etn:
            raise ImageError('a Nero image without a track list this tool reads')
        d = etn[0]
        q = 8 if v2 else 4
        entry = 2 * q + 12
        for i in range(len(d) // entry):
            r = d[entry * i:entry * (i + 1)]
            start, ln = struct.unpack('>QQ' if v2 else '>II', r[:2 * q])
            mode = struct.unpack('>I', r[2 * q:2 * q + 4])[0]
            ss = {0: 2048, 3: 2336, 6: 2352, 7: 2352, 16: 2448, 17: 2448}.get(mode)
            if not ss:
                raise ImageError(f'a Nero track mode this tool does not know ({mode})')
            tracks.append({'Number': i + 1, 'Audio': mode in (7, 16), 'Size': ss, 'Pregap': 0, 'Start': start,
                           'Sectors': ln // ss, 'File': path, 'Mode': mode})
    for t in tracks:
        if t['Size'] not in (2048, 2336, 2352, 2448):
            raise ImageError(f"track {t['Number']}: {t['Size']}-byte sectors are not supported")
    # the first track's stored pregap (silence before INDEX 01) is not part of a cue/bin
    if tracks and tracks[0]['Pregap']:
        t = tracks[0]
        t['Start'] += t['Pregap'] * t['Size']
        t['Sectors'] -= t['Pregap']
        t['Pregap'] = 0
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
    if sessions != 1:
        raise ImageError('a multi-session Alcohol image (not a game disc)')
    mdf = companions(path)
    if not mdf:
        raise ImageError(f'{os.path.basename(path)}: its .mdf is missing')
    blocks, toff = struct.unpack_from('<B', d, off + 10)[0], struct.unpack_from('<I', d, off + 20)[0]
    tracks = []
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
                       'Sectors': length, 'File': mdf[0], 'Mode': mode, 'Index1': start_sector})
    tracks.sort(key=lambda t: t['Number'])
    # The .mdf holds the disc as one stream: each track's pregap sits just before its INDEX 01 (the first
    # track's is not stored). Track lengths in the descriptor leave the next track's pregap out.
    for n, t in enumerate(tracks):
        if n and t['Pregap']:
            t['Start'] -= t['Pregap'] * t['Size']
            t['Sectors'] += t['Pregap']
        elif not n:
            t['Pregap'] = 0
    total = os.path.getsize(mdf[0])
    for n, t in enumerate(tracks):
        nxt = tracks[n + 1]['Start'] if n + 1 < len(tracks) else total
        t['Sectors'] = (nxt - t['Start']) // t['Size']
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
    tracks = []
    for n, t in enumerate(found):
        begin = t['I1'] if n == 0 else t['I0']
        end = found[n + 1]['I0'] if n + 1 < len(found) else sectors
        tracks.append({'Number': t['Number'], 'Audio': t['Audio'], 'Size': 2352, 'Pregap': t['I1'] - begin,
                       'Start': begin * 2352, 'Sectors': end - begin, 'File': img[0], 'Mode': None})
    return tracks


def tracks_of(path):
    e = os.path.splitext(path)[1].lower()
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
def _swapped(path, t):
    """True when a CD audio track is stored byte-swapped (big-endian): it sounds smoother swapped."""
    with open(path, 'rb') as f:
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


def convert(path, dest, base, log=None):
    """Writes base.cue and base (Track NN).bin (base.bin for one track) into dest. Returns the .cue's name."""
    tracks = tracks_of(path)
    if not tracks:
        raise ImageError('no tracks found')
    swap = None
    lines = []
    for t in tracks:
        name = f'{base}.bin' if len(tracks) == 1 else f"{base} (Track {t['Number']:02d}).bin"
        with open(t['File'], 'rb') as f:
            f.seek(t['Start'] + t['Pregap'] * t['Size'])
            head = f.read(16)
        mode, keep = _cue_mode(t, head)
        if t['Audio'] and swap is None:
            swap = _swapped(t['File'], t)
            if swap and log:
                log(f'  {os.path.basename(path)}: CD audio is byte-swapped; putting it right')
        out = os.path.join(dest, name)
        with open(t['File'], 'rb') as src, open(out + '.part', 'wb') as dst:
            src.seek(t['Start'])
            left = t['Sectors'] * t['Size']
            per = max(1, CHUNK // t['Size'])
            while left > 0:
                b = src.read(min(left, per * t['Size']))
                if not b:
                    raise ImageError(f"{os.path.basename(t['File'])} ends early (track {t['Number']})")
                left -= len(b)
                if t['Size'] != keep:
                    s = t['Size']
                    b = b''.join(b[i:i + keep] for i in range(0, len(b), s))
                if t['Audio'] and swap:
                    sw = bytearray(len(b))
                    sw[0::2], sw[1::2] = b[1::2], b[0::2]
                    b = bytes(sw)
                dst.write(b)
        os.replace(out + '.part', out)
        lines.append(f'FILE "{name}" BINARY')
        lines.append(f"  TRACK {t['Number']:02d} {mode}")
        if t['Pregap']:
            lines.append('    INDEX 00 00:00:00')
        lines.append(f"    INDEX 01 {_msf(t['Pregap'])}")
    cue = f'{base}.cue'
    with open(os.path.join(dest, cue), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    return cue
