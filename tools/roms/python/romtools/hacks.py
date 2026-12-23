"""add-hacks: patches your own copies of games with ROM hacks and adds them to your collection
(the Python port of Add-RomHacks.ps1).

Point it at a patch (.ips, .bps, .ups, .xdelta, .aps, .ppf), an archive holding patches (.zip, .7z, .rar) or a folder of
them. For each patch it finds the game the hack was made for (its base) in your collection, your
acquired-games folders or your game sets, patches a copy (your files are never changed), checks the
result when the patch holds checksums, and puts it in that system's folder, named after the hack:
"<hack title> (v<version>) (Hack)". Each system folder's '_hacks.csv' lists the hacks added to it.

Formats: IPS (with IPS32 and EBP), UPS, BPS, xdelta (with xdelta3's LZMA compression), APS (GBA and
N64) and PPF. RUP and bsdiff patches, and xdelta patches compressed with DJW, are recognised and
listed, but not applied yet. Cartridge systems only.

  --plan                 only show what would be done (and write the plan file the window reads)
  --apply-plan <file>    do what a plan file says (the window writes one after you tick and edit)
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import zipfile
import zlib

from . import common as C
from . import clean_roms as R
from .common import I, say, warn

SUPPORTED = ('IPS', 'IPS32', 'UPS', 'BPS', 'xdelta', 'APS', 'APS-N64', 'PPF')
LATER = {'RUP': 'RUP (NINJA)', 'bsdiff': 'bsdiff'}
PATCH_EXT = re.compile(r'\.(ips|ips32|ebp|ups|bps|xdelta|vcdiff|xd|delta|ppf|aps|rup|bdf|bsdiff)$', I)
README_EXT = re.compile(r'\.(txt|nfo|md|diz)$', I)
ARCHIVE_EXT = re.compile(r'\.(zip|7z|rar)$', I)
HACKS_FILE = '_hacks.csv'
HACK_COLUMNS = ['File', 'Title', 'Version', 'Base', 'BaseCrc', 'Patch', 'Format', 'PatchCrc', 'Crc', 'Added']
PLAN_COLUMNS = ['Id', 'Use', 'Title', 'Version', 'System', 'Base', 'BaseName', 'Form', 'Format', 'Status', 'Output', 'Patch', 'PatchFile', 'Readme']
SYSTEMS = {s['Name']: s for s in R.SYSTEMS}
MAX_PATCH = 128 * 1024 * 1024


class PatchError(Exception):
    pass


def crc32(b):
    return zlib.crc32(b) & 0xFFFFFFFF


# ------------------------------------------------------------------ the patch formats
def patch_format(head):
    """The format a patch's first bytes say it is, or None."""
    for magic, fmt in ((b'IPS32', 'IPS32'), (b'PATCH', 'IPS'), (b'UPS1', 'UPS'), (b'BPS1', 'BPS'), (b'\xd6\xc3\xc4', 'xdelta'),
                       (b'PPF', 'PPF'), (b'APS10', 'APS-N64'), (b'APS1', 'APS'), (b'NINJA2', 'RUP'), (b'BSDIFF40', 'bsdiff')):
        if head.startswith(magic):
            return fmt
    return None


def _vlq(d, p):
    """A UPS / BPS number: (value, next position)."""
    value, shift = 0, 1
    while True:
        if p >= len(d):
            raise PatchError('the patch ends too early (damaged?)')
        x = d[p]
        p += 1
        value += (x & 0x7F) * shift
        if x & 0x80:
            return value, p
        shift <<= 7
        value += shift


def ips_records(d):
    """IPS / IPS32: ([(offset, bytes or (count, byte))], truncate size or None, EBP notes or None)."""
    big = d.startswith(b'IPS32')
    p, w = (5, 4) if big else (5, 3)
    end_mark = b'EEOF' if big else b'EOF'
    recs = []
    while True:
        if d[p:p + len(end_mark)] == end_mark:
            p += len(end_mark)
            break
        if p + w + 2 > len(d):
            raise PatchError('the patch ends too early (damaged?)')
        off = int.from_bytes(d[p:p + w], 'big')
        n = int.from_bytes(d[p + w:p + w + 2], 'big')
        p += w + 2
        if n:
            if p + n > len(d):
                raise PatchError('the patch ends too early (damaged?)')
            recs.append((off, d[p:p + n]))
            p += n
        else:
            if p + 3 > len(d):
                raise PatchError('the patch ends too early (damaged?)')
            recs.append((off, (int.from_bytes(d[p:p + 2], 'big'), d[p + 2])))
            p += 3
    truncate, notes = None, None
    rest = d[p:]
    if len(rest) == 3 and not big:
        truncate = int.from_bytes(rest, 'big')
    elif rest.lstrip()[:1] == b'{':
        try:   # EBP (EarthBound patches): IPS with JSON notes after the end
            notes = json.loads(rest.decode('utf-8', 'replace'))
        except ValueError:
            notes = None
    return recs, truncate, notes


def apply_ips(src, d):
    recs, truncate, _ = ips_records(d)
    out = bytearray(src)
    for off, data in recs:
        if isinstance(data, tuple):
            n, b = data
            data = bytes([b]) * n
        end = off + len(data)
        if end > len(out):
            out.extend(b'\0' * (end - len(out)))
        out[off:end] = data
    if truncate is not None and truncate < len(out):
        del out[truncate:]
    return bytes(out)


def ups_info(d):
    if len(d) < 18 or crc32(d[:-4]) != int.from_bytes(d[-4:], 'little'):
        raise PatchError('the patch is damaged (its own checksum is wrong)')
    a, p = _vlq(d, 4)
    b, p = _vlq(d, p)
    return {'SrcSize': a, 'DstSize': b, 'SrcCrc': int.from_bytes(d[-12:-8], 'little'), 'DstCrc': int.from_bytes(d[-8:-4], 'little'), 'Start': p}


def apply_ups(src, d):
    info = ups_info(d)
    if len(src) != info['SrcSize'] or crc32(src) != info['SrcCrc']:
        raise PatchError('this is not the game the patch was made for (checksum)')
    out = bytearray(src[:info['DstSize']].ljust(info['DstSize'], b'\0'))
    p, o, end = info['Start'], 0, len(d) - 12
    while p < end:
        skip, p = _vlq(d, p)
        o += skip
        while p < end:
            x = d[p]
            p += 1
            if x == 0:
                o += 1
                break
            if o < len(out):
                out[o] ^= x
            o += 1
    out = bytes(out)
    if crc32(out) != info['DstCrc']:
        raise PatchError('the patched game is not what the patch says it should be (checksum)')
    return out


def bps_info(d):
    if len(d) < 19 or crc32(d[:-4]) != int.from_bytes(d[-4:], 'little'):
        raise PatchError('the patch is damaged (its own checksum is wrong)')
    a, p = _vlq(d, 4)
    b, p = _vlq(d, p)
    m, p = _vlq(d, p)
    meta = d[p:p + m].decode('utf-8', 'replace')
    return {'SrcSize': a, 'DstSize': b, 'SrcCrc': int.from_bytes(d[-12:-8], 'little'), 'DstCrc': int.from_bytes(d[-8:-4], 'little'),
            'Meta': meta, 'Start': p + m}


def apply_bps(src, d):
    info = bps_info(d)
    if len(src) != info['SrcSize'] or crc32(src) != info['SrcCrc']:
        raise PatchError('this is not the game the patch was made for (checksum)')
    out = bytearray(info['DstSize'])
    p, o, end = info['Start'], 0, len(d) - 12
    s_rel = t_rel = 0
    while p < end:
        x, p = _vlq(d, p)
        cmd, n = x & 3, (x >> 2) + 1
        if o + n > len(out):
            raise PatchError('the patch writes past the end of the game (damaged?)')
        if cmd == 0:     # SourceRead
            out[o:o + n] = src[o:o + n]
        elif cmd == 1:   # TargetRead
            out[o:o + n] = d[p:p + n]
            p += n
        else:
            v, p = _vlq(d, p)
            delta = -(v >> 1) if v & 1 else v >> 1
            if cmd == 2:   # SourceCopy
                s_rel += delta
                out[o:o + n] = src[s_rel:s_rel + n]
                s_rel += n
            else:          # TargetCopy: may overlap what it writes (repeats), so byte by byte
                t_rel += delta
                for i in range(n):
                    out[o + i] = out[t_rel + i]
                t_rel += n
        o += n
    out = bytes(out)
    if crc32(out) != info['DstCrc']:
        raise PatchError('the patched game is not what the patch says it should be (checksum)')
    return out


# ------------------------------------------------------------------ xdelta (VCDIFF, RFC 3284, with xdelta3's extensions)
def _vc_int(d, p):
    """A VCDIFF number: big-endian, 7 bits a byte, the top bit set on all but the last."""
    v = 0
    while True:
        if p >= len(d):
            raise PatchError('the patch ends too early (damaged?)')
        x = d[p]
        p += 1
        v = (v << 7) | (x & 0x7F)
        if not x & 0x80:
            return v, p


def _vc_table():
    """The default code table: 256 entries of two instructions (type, size, mode); type 0 NOOP, 1 ADD, 2 RUN, 3 COPY."""
    t = [((2, 0, 0), (0, 0, 0))]
    t += [((1, s, 0), (0, 0, 0)) for s in range(18)]
    for m in range(9):
        t += [((3, s, m), (0, 0, 0)) for s in [0] + list(range(4, 19))]
    for m in range(6):
        t += [((1, a, 0), (3, c, m)) for a in range(1, 5) for c in range(4, 7)]
    for m in range(6, 9):
        t += [((1, a, 0), (3, 4, m)) for a in range(1, 5)]
    t += [((3, 4, m), (1, 1, 0)) for m in range(9)]
    return t


VC_TABLE = _vc_table()
VC_SECONDARY = {1: 'DJW', 2: 'LZMA', 16: 'FGK'}


def _vc_header(d):
    """(header info, position of the first window)."""
    if len(d) < 5 or d[:3] != b'\xd6\xc3\xc4':
        raise PatchError('not an xdelta patch')
    ind, p = d[4], 5
    sec, app = None, b''
    if ind & 1:
        sec = d[p]
        p += 1
    if ind & 2:
        n, p = _vc_int(d, p)
        if n:
            raise PatchError('this xdelta patch has its own code table, which this tool does not read')
    if ind & 4:
        n, p = _vc_int(d, p)
        app = d[p:p + n]
        p += n
    return {'Secondary': sec, 'App': app}, p


def _vc_windows(d, p):
    """Each window's fields, without decoding it."""
    out = []
    while p < len(d):
        w = {'Ind': d[p]}
        p += 1
        if w['Ind'] & 3:
            w['SrcLen'], p = _vc_int(d, p)
            w['SrcPos'], p = _vc_int(d, p)
        else:
            w['SrcLen'] = w['SrcPos'] = 0
        enc_len, p = _vc_int(d, p)
        end = p + enc_len
        w['TgtLen'], p = _vc_int(d, p)
        w['Delta'] = d[p]
        p += 1
        dl, p = _vc_int(d, p)
        il, p = _vc_int(d, p)
        al, p = _vc_int(d, p)
        w['Adler'] = None
        if w['Ind'] & 4:
            w['Adler'] = int.from_bytes(d[p:p + 4], 'big')
            p += 4
        w['Data'], w['Inst'], w['Addr'] = d[p:p + dl], d[p + dl:p + dl + il], d[p + dl + il:p + dl + il + al]
        if p + dl + il + al != end or end > len(d):
            raise PatchError('the patch is damaged (a window does not add up)')
        p = end
        out.append(w)
    return out


def vcdiff_info(d):
    h, p = _vc_header(d)
    ws = _vc_windows(d, p)
    src_name = ''
    m = re.match(rb'^(.*)/(.?)/(.*)/(.?)$', h['App'], re.S)   # xdelta3: "target/compression/source/compression"
    if m:
        src_name = m.group(3).decode('utf-8', 'replace').split('#')[0]
    return {'Secondary': h['Secondary'], 'SrcName': os.path.basename(src_name.replace('\\', '/')),
            'SrcMin': max([w['SrcPos'] + w['SrcLen'] for w in ws if w['Ind'] & 1] or [0]),
            'DstSize': sum(w['TgtLen'] for w in ws), 'Checked': bool(ws) and all(w['Adler'] is not None for w in ws)}


def apply_vcdiff(src, d):
    import lzma
    h, p = _vc_header(d)
    sec = h['Secondary']
    if sec is not None and sec != 2:
        raise PatchError(f"this xdelta patch is compressed with {VC_SECONDARY.get(sec, f'method {sec}')}, which this tool does not read yet "
                         '(only LZMA, xdelta\'s usual one)')
    dec = {}   # one LZMA stream per section kind, carried from window to window

    def section(w, key, bit):
        b = w[key]
        if not w['Delta'] & bit:
            return b
        if sec is None:
            raise PatchError('the patch is damaged (a compressed part, but no compression named)')
        n, q = _vc_int(b, 0)
        z = dec.setdefault(key, lzma.LZMADecompressor(lzma.FORMAT_XZ))
        try:
            out = z.decompress(b[q:])
        except lzma.LZMAError as e:
            raise PatchError(f'the patch is damaged ({e})')
        if len(out) != n:
            raise PatchError('the patch is damaged (a compressed part is the wrong size)')
        return out

    out = bytearray()
    for w in _vc_windows(d, p):
        if w['Delta'] & ~7:
            raise PatchError('the patch is damaged (unknown window flags)')
        if w['Ind'] & 1:
            if w['SrcPos'] + w['SrcLen'] > len(src):
                raise PatchError('this is not the game the patch was made for (it is too small)')
            seg = src[w['SrcPos']:w['SrcPos'] + w['SrcLen']]
        elif w['Ind'] & 2:
            seg = bytes(out[w['SrcPos']:w['SrcPos'] + w['SrcLen']])
        else:
            seg = b''
        data, inst, addr = section(w, 'Data', 1), section(w, 'Inst', 2), section(w, 'Addr', 4)
        slen, start = len(seg), len(out)
        dp = ip = ap = 0
        near, nxt, same = [0] * 4, 0, [0] * 768
        while ip < len(inst):
            code = VC_TABLE[inst[ip]]
            ip += 1
            for typ, size, mode in code:
                if typ == 0:
                    continue
                if size == 0:
                    size, ip = _vc_int(inst, ip)
                if typ == 1:     # ADD
                    out += data[dp:dp + size]
                    dp += size
                elif typ == 2:   # RUN
                    out += data[dp:dp + 1] * size
                    dp += 1
                else:            # COPY
                    here = slen + len(out) - start
                    if mode == 0:
                        a, ap = _vc_int(addr, ap)
                    elif mode == 1:
                        v, ap = _vc_int(addr, ap)
                        a = here - v
                    elif mode < 6:
                        v, ap = _vc_int(addr, ap)
                        a = near[mode - 2] + v
                    else:
                        a = same[(mode - 6) * 256 + addr[ap]]
                        ap += 1
                    near[nxt] = a
                    nxt = (nxt + 1) % 4
                    same[a % 768] = a
                    if a + size <= slen:
                        out += seg[a:a + size]
                    else:
                        for i in range(size):   # from the window being written: may overlap what it writes
                            x = a + i
                            out.append(seg[x] if x < slen else out[start + x - slen])
        if len(out) - start != w['TgtLen']:
            raise PatchError('the patch is damaged (a window is the wrong size)')
        if w['Adler'] is not None and (zlib.adler32(bytes(out[start:])) & 0xFFFFFFFF) != w['Adler']:
            raise PatchError('this is not the game the patch was made for (checksum)')
    return bytes(out)


# ------------------------------------------------------------------ APS: Game Boy Advance ("APS1") and Nintendo 64 ("APS10")
APS_BLOCK = 0x10000


def crc16(b):
    """CRC-16/CCITT-FALSE (APS for the GBA)."""
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c


def aps_gba_info(d):
    if len(d) < 12 + APS_BLOCK + 8 or (len(d) - 12) % (APS_BLOCK + 8):
        raise PatchError('the patch is damaged (wrong size for an APS patch)')
    recs = [(int.from_bytes(d[p:p + 4], 'little'), int.from_bytes(d[p + 4:p + 6], 'little'), int.from_bytes(d[p + 6:p + 8], 'little'), p + 8)
            for p in range(12, len(d), APS_BLOCK + 8)]
    return {'SrcSize': int.from_bytes(d[4:8], 'little'), 'DstSize': int.from_bytes(d[8:12], 'little'), 'Records': recs}


def aps_gba_test(info, data):
    """Is this the game the patch was made for: its size, and the checksum of its first block the patch changes."""
    if len(data) != info['SrcSize']:
        return False
    off, sc, _, _ = info['Records'][0]
    return crc16(data[off:off + APS_BLOCK]) == sc


def apply_aps_gba(src, d):
    info = aps_gba_info(d)
    if len(src) != info['SrcSize']:
        raise PatchError('this is not the game the patch was made for (size)')
    n = info['DstSize']
    out = bytearray(src[:n].ljust(n, b'\0'))
    for off, sc, tc, p in info['Records']:
        block = src[off:off + APS_BLOCK]
        if crc16(block) != sc:
            raise PatchError('this is not the game the patch was made for (checksum)')
        x = bytes(a ^ b for a, b in zip(block.ljust(APS_BLOCK, b'\0'), d[p:p + APS_BLOCK]))
        out[off:off + APS_BLOCK] = x[:max(0, min(APS_BLOCK, n - off))]
        if crc16(out[off:off + APS_BLOCK]) != tc:
            raise PatchError('the patched game is not what the patch says it should be (checksum)')
    return bytes(out)


def aps_n64_info(d):
    if len(d) < 61:
        raise PatchError('the patch ends too early (damaged?)')
    n64 = d[5] == 1
    p = 78 if n64 else 61
    info = {'N64': n64, 'Description': d[7:57].split(b'\0')[0].decode('latin-1').strip(), 'DstSize': int.from_bytes(d[p - 4:p], 'little'), 'Start': p}
    if n64:
        info.update(ByteOrder=d[57], CartId=d[58:61], HeadCrc=d[61:69])
    return info


def aps_n64_test(info, data):
    """The N64 patch names its game by the cartridge id (at 0x3C) and the header checksum (at 0x10)."""
    return info['N64'] and data[0x3C:0x3F] == info['CartId'] and data[0x10:0x18] == info['HeadCrc']


def apply_aps_n64(src, d):
    info = aps_n64_info(d)
    if info['N64'] and not aps_n64_test(info, src):
        raise PatchError('this is not the game the patch was made for (its header)')
    n = info['DstSize']
    out = bytearray(src[:n].ljust(n, b'\0'))
    p = info['Start']
    while p < len(d):
        if p + 5 > len(d):
            raise PatchError('the patch ends too early (damaged?)')
        off, ln = int.from_bytes(d[p:p + 4], 'little'), d[p + 4]
        p += 5
        if ln == 0:
            chunk = bytes([d[p]]) * d[p + 1]
            p += 2
        else:
            chunk = d[p:p + ln]
            p += ln
        if off + len(chunk) > len(out):
            out.extend(b'\0' * (off + len(chunk) - len(out)))
        out[off:off + len(chunk)] = chunk
    return bytes(out)


# ------------------------------------------------------------------ PPF (1.0, 2.0, 3.0)
def ppf_info(d):
    if len(d) < 56 or d[:3] != b'PPF' or d[3:5] not in (b'10', b'20', b'30'):
        raise PatchError('the patch is damaged (not a PPF header)')
    ver = int(d[3:4])
    info = {'Version': ver, 'Description': d[6:56].decode('latin-1').strip(), 'SrcSize': None, 'Block': None, 'BlockAt': 0x9320, 'Undo': False}
    p = 56
    if ver == 2:
        info['SrcSize'] = int.from_bytes(d[56:60], 'little')
        info['Block'] = d[60:1084]
        p = 1084
    elif ver == 3:
        info['BlockAt'] = 0x80A0 if d[56] == 1 else 0x9320   # GI images, else BIN
        info['Undo'] = bool(d[58])
        p = 60
        if d[57]:
            info['Block'] = d[60:1084]
            p = 1084
    info['Start'] = p
    return info


def ppf_records(d, info):
    w = 8 if info['Version'] == 3 else 4
    p, recs = info['Start'], []
    while p < len(d):
        if d[p:p + 4] == b'@BEG':   # the FILE_ID.DIZ text at the end
            break
        if p + w + 1 > len(d):
            raise PatchError('the patch ends too early (damaged?)')
        off, n = int.from_bytes(d[p:p + w], 'little'), d[p + w]
        p += w + 1
        recs.append((off, d[p:p + n]))
        p += n + (n if info['Undo'] else 0)
    return recs


def ppf_test(info, data, head=False):
    """The 1024 bytes PPF 2.0 / 3.0 keep from the game (at 0x9320; 0x80A0 for GI images), and PPF 2.0's size (not on a header read)."""
    if not head and info['SrcSize'] is not None and len(data) != info['SrcSize']:
        return False
    a = info['BlockAt']
    return info['Block'] is not None and data[a:a + 1024] == info['Block']


def apply_ppf(src, d):
    info = ppf_info(d)
    if info['Block'] is not None and not ppf_test(info, src):
        raise PatchError('this is not the game the patch was made for (checksum)')
    out = bytearray(src)
    for off, data in ppf_records(d, info):
        if off + len(data) > len(out):
            out.extend(b'\0' * (off + len(data) - len(out)))
        out[off:off + len(data)] = data
    return bytes(out)


def apply_patch(fmt, src, d):
    if fmt in ('IPS', 'IPS32'):
        return apply_ips(src, d)
    if fmt == 'UPS':
        return apply_ups(src, d)
    if fmt == 'BPS':
        return apply_bps(src, d)
    if fmt == 'xdelta':
        return apply_vcdiff(src, d)
    if fmt == 'APS':
        return apply_aps_gba(src, d)
    if fmt == 'APS-N64':
        return apply_aps_n64(src, d)
    if fmt == 'PPF':
        return apply_ppf(src, d)
    raise PatchError(f'{fmt} patches are not supported yet')


# ------------------------------------------------------------------ the base's data, as patches may expect it
def forms(kind, data):
    """[(form, data)]: the game as it is, and without or with the header a patch may expect."""
    n = len(data)
    out = [('as-is', data)]
    if kind == 'nes' and data[:4] == b'NES\x1a' and n > 16:
        out.append(('no-header', data[16:]))
    elif kind == 'lynx' and data[:4] == b'LYNX' and n > 64:
        out.append(('no-header', data[64:]))
    elif kind in ('snes', 'pce') and n % (1024 if kind == 'snes' else 8192) == 512:
        out.append(('no-header', data[512:]))
    elif kind == 'snes' and n % 1024 == 0:
        out.append(('header', b'\0' * 512 + data))
    elif kind == 'n64' and n >= 4096 and data[0] in (0x37, 0x40):
        out.append(('z64', R.to_z64(data)))
    elif kind == 'md' and n % 16384 == 512 and n > 512 and data[8] == 0xAA and data[9] == 0xBB:
        out.append(('bin', R.from_smd(data)))
    return out


def n64_forms(data):
    """An N64 game in each byte order an APS patch may expect: as it is, .z64 (big-endian) and .v64 (byte-swapped)."""
    out = [('as-is', data)]
    if data[:1] in (b'\x37', b'\x40'):
        out.append(('z64', R.to_z64(data)))
    elif data[:1] == b'\x80':
        n = len(data) - len(data) % 2
        v = bytearray(n)
        v[0::2], v[1::2] = data[1:n:2], data[0:n:2]
        out.append(('v64', bytes(v)))
    return out


def finish(kind, form, base, out, ext):
    """The patched data as the collection keeps it, and its extension."""
    if form == 'no-header' and kind == 'nes' and out[:4] != b'NES\x1a':
        out = base[:16] + out   # the base's own iNES header back
    elif form == 'no-header' and kind == 'lynx' and out[:4] != b'LYNX':
        out = base[:64] + out
    elif form == 'header' and len(out) % 1024 == 512:
        out = out[512:]
    if form == 'v64':
        out = R.to_z64(out)   # patched in the byte order the patch wanted; kept as .z64
    if form in ('z64', 'v64'):
        ext = '.z64'
    elif form == 'bin':
        ext = '.bin'
    return out, ext


def header_hint(text):
    """'headered', 'unheadered' or '' from a patch's name and readme."""
    t = (text or '').lower()
    un = re.search(r"\b(un-?headered|headerless|no[- ]header|without (a |the )?header|non-?headered)\b", t)
    hd = re.search(r"\b(?<!un)(?<!un-)headered\b|\bwith (a |the )?(512[- ]byte |smc |copier )?header\b", t)
    if un and not hd:
        return 'unheadered'
    if hd and not un:
        return 'headered'
    return ''


def ips_form(kind, fs, hint):
    """Which form of the base an IPS patch (no checksums) is applied to."""
    names = dict(fs)
    if kind == 'snes':
        if hint == 'headered' and 'header' in names:
            return 'header'
        if hint == 'unheadered' and 'no-header' in names:
            return 'no-header'
        if 'no-header' in names and hint != 'headered':
            return 'no-header'   # No-Intro's copies have no copier header; nor do most patches today
        return 'as-is'
    if kind == 'nes' and hint == 'unheadered' and 'no-header' in names:
        return 'no-header'
    if kind in ('n64', 'md') and len(fs) > 1:
        return fs[1][0]   # .z64 byte order / un-interleaved
    return 'as-is'


# ------------------------------------------------------------------ reading what you point it at
def _text(path):
    with open(path, 'rb') as f:
        b = f.read(256 * 1024)
    for enc in ('utf-8-sig', 'cp1252'):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode('latin-1')


def _unpack(archive, dest):
    """Unpacks an archive's patches and text files (not the rest, which can be big: music packs...)."""
    C.mkdir(dest)
    if archive.lower().endswith('.zip'):
        try:
            with zipfile.ZipFile(archive) as z:
                for info in z.infolist():
                    n = info.filename
                    if info.is_dir() or not (PATCH_EXT.search(n) or README_EXT.search(n) or re.search(r'(^|/)readme[^/]*$', n, I)):
                        continue
                    parts = [p for p in re.split(r'[\\/]', n) if p not in ('', '.', '..')]
                    if not parts or info.file_size > MAX_PATCH:
                        continue
                    to = os.path.join(dest, *parts)
                    C.mkdir(os.path.dirname(to))
                    with z.open(info) as s, open(to, 'wb') as f:
                        shutil.copyfileobj(s, f)
            return True
        except (zipfile.BadZipFile, OSError) as e:
            warn(f'{archive}: could not read it ({e})')
            return False
    tool = C.seven_zip()
    if not tool:
        warn(f'{archive}: 7-Zip is needed to read .7z and .rar archives (https://www.7-zip.org)')
        return False
    pats = ['-ir!*.' + e for e in ('ips', 'ips32', 'ebp', 'ups', 'bps', 'xdelta', 'vcdiff', 'xd', 'delta', 'ppf', 'aps', 'rup', 'bdf', 'bsdiff',
                                   'txt', 'nfo', 'md', 'diz')] + ['-ir!readme*']
    r = subprocess.run([tool, 'x', '-y', '-bso0', '-bsp0', f'-o{dest}', archive] + pats, capture_output=True,
                       creationflags=0x08000000 if C.IS_WINDOWS else 0)
    if r.returncode not in (0, 1):
        warn(f'{archive}: could not unpack it (7-Zip exit code {r.returncode})')
        return False
    return True


def gather(inputs, unpack_dir):
    """The patches in what you point it at: [{'File', 'Show', 'Dir', 'Root', 'Container', 'Single'}]."""
    found, n = [], 0

    def walk(root, show_root, container, depth=0):
        nonlocal n
        for d, dirs, files in os.walk(root):
            dirs.sort(key=str.lower)
            for f in sorted(files, key=str.lower):
                p = os.path.join(d, f)
                rel = os.path.relpath(p, root)
                if PATCH_EXT.search(f):
                    found.append({'File': p, 'Show': os.path.join(show_root, rel) if not show_root.endswith('|') else show_root + rel.replace(os.sep, '/'),
                                  'Dir': d, 'Root': root, 'Container': container, 'Single': False})
                elif ARCHIVE_EXT.search(f) and depth == 0:
                    n += 1
                    dest = os.path.join(unpack_dir, str(n))
                    if _unpack(p, dest):
                        walk(dest, os.path.join(show_root, rel) + '|', R.stem(f), depth + 1)

    for item in inputs:
        p = os.path.abspath(item)
        if os.path.isdir(p):
            walk(p, p, R.leaf(p.rstrip('\\/')))
        elif os.path.isfile(p) and ARCHIVE_EXT.search(p):
            n += 1
            dest = os.path.join(unpack_dir, str(n))
            if _unpack(p, dest):
                walk(dest, p + '|', R.stem(p), 1)
        elif os.path.isfile(p):
            found.append({'File': p, 'Show': p, 'Dir': os.path.dirname(p), 'Root': os.path.dirname(p), 'Container': '', 'Single': True})
        else:
            warn(f'Not found: {item}')
    return found


def readmes(item):
    """The text of the readme files that go with a patch (in its folder, else the nearest folder above with some)."""
    d = item['Dir']
    while True:
        try:
            names = sorted(os.listdir(d), key=str.lower)
        except OSError:
            names = []
        texts = [n for n in names if os.path.isfile(os.path.join(d, n)) and (README_EXT.search(n) or re.match(r'^read\s?me', n, I))]
        # a readme named like the patch; else a "readme"; else, when the folder holds only this patch, any text file
        st = R.stem(R.leaf(item['File'])).lower()
        own = [n for n in texts if R.stem(n).lower() == st]
        generic = [n for n in texts if re.match(r'^(read\s?me|info|instructions|notes)', n, I)]
        alone = d == item['Dir'] and sum(1 for n in names if PATCH_EXT.search(n)) <= 1 and not item['Single']
        texts = own or generic or (texts if alone else [])
        if texts or item['Single'] or os.path.normcase(d) == os.path.normcase(item['Root']) or len(d) <= len(item['Root']):
            return '\n\n'.join(_text(os.path.join(d, n)) for n in texts[:4])
        d = os.path.dirname(d)


# ------------------------------------------------------------------ the hack's title and version
_GENERIC = re.compile(r'^(patch|hack|rom|game|main|readme|ips|bps|ups|fix|update|install|apply|file|data|\w{1,3})$', I)
_VERSION = re.compile(r'(?:^|[\s_\-(\[])(?:v|ver\.?|version\s?)(\d+(?:[._]\d+)*[a-z]?)\b|(?:^|[\s_\-(\[])(\d+\.\d+(?:\.\d+)*[a-z]?)(?=$|[\s_\-)\]])', I)
_NOISE = re.compile(r'\b(un-?headered|headered|headerless|no[- ]header|non-?headered|smc|sfc|ips|bps|ups|patch(ed)?|usa|japan|europe|world|eur|jpn|'
                    r'(?:rev|revision)\s*\w+|rom|final|full|for|hack|romhack)\b', I)


def clean_title(s):
    """A file or folder name as a hack title: no versions, header notes, regions or patch words."""
    s = re.sub(r'[_]+', ' ', s or '')
    s = re.sub(r'(?<=[a-z])\.(?=[A-Z])', ' ', s)
    # bracketed notes that are only noise: (Headered), [v1.2], (USA), (Patch)
    s = re.sub(r'[\(\[]([^\)\]]*)[\)\]]', lambda m: '' if _VERSION.search(' ' + m.group(1)) or not _NOISE.sub('', m.group(1)).strip(' ,.-+&')
               else m.group(0), s)
    s = _VERSION.sub(' ', s)
    s = re.sub(r'\b(un-?headered|headered|headerless|non-?headered|patch(ed)?|ips|bps|ups)\b', ' ', s, flags=I)
    s = re.sub(r'\s+', ' ', s).strip(' -.,+&')
    return s


def find_version(*texts):
    for t in texts:
        m = _VERSION.search(' ' + (t or '').replace('_', ' ') + ' ')
        if m:
            return (m.group(1) or m.group(2)).replace('_', '.')
    return ''


def readme_fields(text):
    """Title and version from a readme's 'Title:' / 'Version:' lines, if it has them."""
    title = version = ''
    for line in (text or '').splitlines()[:80]:
        m = re.match(r'^\s*(hack\s+(?:title|name)|title|version|ver)\s*[:=]\s*(.+?)\s*$', line, I)
        if not m:
            continue
        key, val = m.group(1).lower(), m.group(2)
        if key in ('version', 'ver'):
            version = version or find_version('v' + val.lstrip('vV'))
        elif not title and len(val) <= 80:
            title = val
    return title, version


def hack_title(item, text, notes=None, meta=''):
    """(title, version) for a patch: from its notes, its readme, its own name, else its archive or folder."""
    stem = R.stem(R.leaf(item['File']))
    rt, rv = readme_fields(text)
    title = ''
    if notes and isinstance(notes, dict) and str(notes.get('title') or '').strip():
        title = str(notes['title']).strip()
    if not title and rt:
        title = rt
    if not title:
        m = re.search(r'<title>\s*([^<]+?)\s*</title>', meta or '', I)
        title = m.group(1) if m else ''
    if not title:
        t = clean_title(stem)
        if t and not _GENERIC.match(t):
            title = t
    if not title and item['Container']:
        title = clean_title(item['Container'])
    title = clean_title(title) or clean_title(stem) or stem
    version = rv or find_version(stem, item['Container'])
    return title, version


# ------------------------------------------------------------------ finding the base
def _hashes(text):
    t = text or ''
    crcs = {m.lower() for m in re.findall(r'crc[\s-]?(?:32)?[^0-9a-f\n]{0,12}([0-9a-f]{8})\b', t, I)}
    md5s = {m.lower() for m in re.findall(r'(?<![0-9a-f])([0-9a-f]{32})(?![0-9a-f])', t, I)}
    sha1s = {m.lower() for m in re.findall(r'(?<![0-9a-f])([0-9a-f]{40})(?![0-9a-f])', t, I)}
    return crcs, md5s, sha1s


class Finder:
    """Where base games are: your collection, then your acquired folders, then your game sets."""

    def __init__(self):
        self.systems = [s for s in R.SYSTEMS if os.path.isfile(os.path.join(C.CURATED_ROOT, s['Folder'], '_cleanup report.csv'))]
        self._coll, self._acq, self._sets, self._dat = None, None, {}, None

    @staticmethod
    def _entries(sysname, path, where, noi=''):
        """One file (a zip's biggest game file, or the file itself) as a candidate base."""
        try:
            if path.lower().endswith('.zip'):
                es = [(i, e) for i, e in enumerate(R.zip_entries(path)) if not e[0].endswith('/') and not R.TEXT_EXT.match(R.ext_of(e[0]).lower())]
                if not es:
                    return []
                i, (name, size, crc) = max(es, key=lambda x: x[1][1])
                if ARCHIVE_EXT.search(name):
                    return []
                return [{'System': sysname, 'Path': path, 'Entry': i, 'Inner': R.leaf(name), 'Size': size, 'Crc': crc, 'NoIntro': noi, 'Where': where}]
            return [{'System': sysname, 'Path': path, 'Entry': None, 'Inner': R.leaf(path), 'Size': os.path.getsize(path), 'Crc': '', 'NoIntro': noi,
                     'Where': where}]
        except (OSError, ValueError, IndexError):
            return []

    def collection(self):
        if self._coll is None:
            self._coll = []
            for s in self.systems:
                folder = os.path.join(C.CURATED_ROOT, s['Folder'])
                noi = {R.leaf(r.get('Output', '')).lower(): r.get('NoIntro', '') for r in C.read_csv(os.path.join(folder, '_cleanup report.csv'))
                       if r.get('Action', '').startswith('kept')}
                ours = {r.get('File', '').lower() for r in read_hacks(folder)}
                for n in sorted(os.listdir(folder)):
                    p = os.path.join(folder, n)
                    if n.startswith('_') or not os.path.isfile(p) or n.lower() in ours or not (n.lower().endswith('.zip') or R.ZIP_EXT.search(n)):
                        continue
                    self._coll += self._entries(s['Name'], p, 'your collection', noi.get(n.lower(), ''))
        return self._coll

    def acquired(self):
        if self._acq is None:
            self._acq = []
            for s in self.systems:
                for d in C.acquired_folders(s['Folder']):
                    for r, _, fs in os.walk(d):
                        for f in fs:
                            if f.lower().endswith('.zip') or R.ZIP_EXT.search(f):
                                self._acq += self._entries(s['Name'], os.path.join(r, f), 'your acquired games')
        return self._acq

    def sets(self, sysname):
        """Zips and ROM files in a system's sets folders (not .7z / .rar: those are unpacked only by a build)."""
        if sysname not in self._sets:
            out = []
            s = SYSTEMS[sysname]
            for src in list(s['Sources']) + C.extra_sources(sysname):
                if os.path.isdir(src):
                    for r, _, fs in os.walk(src):
                        for f in fs:
                            if f.lower().endswith('.zip') or R.ZIP_EXT.search(f):
                                out += self._entries(sysname, os.path.join(r, f), 'your game sets')
                elif os.path.isfile(src) and (R.ZIP_EXT.search(src)):
                    out += self._entries(sysname, src, 'your game sets')
            self._sets[sysname] = out
        return self._sets[sysname]

    def dats(self):
        """Every cartridge system's No-Intro games, by CRC32 / MD5 / SHA-1 and by name."""
        if self._dat is None:
            C.update_dats()
            by = {}
            for s in R.SYSTEMS:
                for n, pat in enumerate(s['Dats']):
                    f = C.find_dat(pat)
                    if not f:
                        continue
                    try:
                        root = C.parse_dat(f)
                    except Exception as e:
                        warn(f'Could not read database {f}: {e}')
                        continue
                    for g in root.findall('game'):
                        name = g.get('name', '')
                        for rom in g.findall('rom'):
                            # a game belongs to the system whose own (first) database lists it: a Game Boy game to GB,
                            # though the Game Boy Color reads that database too
                            e = {'System': s['Name'], 'Name': name, 'Crc': (rom.get('crc') or '').lower(), 'Size': int(rom.get('size') or 0), 'Primary': n == 0}
                            for k in [(rom.get(x) or '').lower() for x in ('crc', 'md5', 'sha1')] + ['name:' + name.lower()]:
                                if k and (k not in by or (e['Primary'] and not by[k]['Primary'])):
                                    by[k] = e
            self._dat = by
        return self._dat

    @staticmethod
    def read(c):
        if c['Entry'] is not None:
            return R.read_entry(c['Path'], c['Entry'])
        with open(c['Path'], 'rb') as f:
            return f.read()

    @staticmethod
    def read_head(c, n):
        """The first n bytes of a candidate (enough for a patch's header check), without unpacking the rest."""
        if c['Entry'] is not None:
            with zipfile.ZipFile(c['Path']) as z, z.open(z.infolist()[c['Entry']]) as f:
                return f.read(n)
        with open(c['Path'], 'rb') as f:
            return f.read(n)

    def find_test(self, systems, sizes, test, head=None, sets=True):
        """The first base (collection, acquired folders, then sets) one of whose forms passes a patch's own check:
        (candidate, form, data) or None. systems: the systems to look in (all when empty); sizes: the sizes it can be."""
        pools = [self.collection(), self.acquired()]
        if sets:
            for sysname in systems:
                pools.append(self.sets(sysname))
        for pool in pools:
            for c in pool:
                if (systems and c['System'] not in systems) or (sizes and c['Size'] not in sizes):
                    continue
                try:
                    data = self.read_head(c, head) if head else self.read(c)
                except (OSError, zipfile.BadZipFile, KeyError, IndexError):
                    continue
                kind = SYSTEMS[c['System']]['Kind']
                for form, fd in (n64_forms(data) if kind == 'n64' else forms(kind, data) if not head else [('as-is', data)]):
                    if test(fd):
                        return c, form, (self.read(c) if head else data)
        return None

    def find_name(self, fname):
        """A base by the file name a patch was made from (xdelta keeps it): (candidate, form, data, dat entry, how)."""
        how = 'the file name in the patch'
        if not fname:
            return None, '', None, None, how
        st = R.stem(fname)
        for c in self.collection() + self.acquired():
            if c['Inner'].lower() == fname.lower() or (c['NoIntro'] and c['NoIntro'].lower() == st.lower()):
                return c, '', self.read(c), self.dats().get(c['Crc'].lower()) if c['Crc'] else None, how
        e = self.dats().get('name:' + st.lower())
        if e:
            c = self.by_name(e['System'], e['Name'])
            if c:
                return c, '', self.read(c), e, how
            hit = self.match(self.acquired() + self.sets(e['System']), {'crc': {int(e['Crc'], 16)}} if e['Crc'] else {}, e['Size'])
            if hit:
                return hit[0], '', hit[2], e, how
        return None, '', None, e, how

    @staticmethod
    def sizes(size):
        return {size, size + 16, size + 64, size + 512, size - 512}

    def match(self, cands, want, size=None):
        """The first candidate one of whose forms has a wanted checksum: (candidate, form, data) or None.
        want: {'crc': set of ints} and/or {'md5': set, 'sha1': set}."""
        if not any(want.values()):
            return None
        sizes = self.sizes(size) if size is not None else None
        for c in cands:
            if sizes is not None and c['Size'] not in sizes:
                continue
            if c['Crc'] and want.get('crc') and int(c['Crc'], 16) in want['crc']:
                data = self.read(c)
                return c, 'as-is', data
            try:
                data = self.read(c)
            except (OSError, zipfile.BadZipFile, KeyError, IndexError):
                continue
            for form, fd in forms(SYSTEMS[c['System']]['Kind'], data):
                if want.get('crc') and crc32(fd) in want['crc']:
                    return c, form, data
                if want.get('md5') and hashlib.md5(fd).hexdigest() in want['md5']:
                    return c, form, data
                if want.get('sha1') and hashlib.sha1(fd).hexdigest() in want['sha1']:
                    return c, form, data
        return None

    def by_name(self, sysname, noi):
        """A No-Intro game in your collection (by the build's report), else your acquired folders or sets by its checksum."""
        for c in self.collection():
            if c['System'] == sysname and c['NoIntro'].lower() == noi.lower():
                return c
        return None

    def find_crc(self, crc, size):
        """A base with this CRC32 and size (as patches hold them): (candidate, form, data, dat entry) or (None, None, None, dat entry)."""
        want = {'crc': {crc}}
        hit = self.match(self.collection(), want, size) or self.match(self.acquired(), want, size)
        dat = self.dats().get(format(crc, '08x'))
        if not hit:
            # sets only for the systems whose databases hold a game of this size
            systems = [dat['System']] if dat else sorted({e['System'] for k, e in self.dats().items()
                                                          if not k.startswith('name:') and e['Size'] in self.sizes(size)})
            for sysname in systems:
                hit = self.match(self.sets(sysname), want, size)
                if hit:
                    break
        if hit:
            return hit + (dat,)
        return None, None, None, dat

    def find_readme(self, text):
        """A base from a readme's checksums or No-Intro names: (candidate, form or '', data, dat entry, how)."""
        crcs, md5s, sha1s = _hashes(text)
        want = {'crc': {int(x, 16) for x in crcs}, 'md5': md5s, 'sha1': sha1s}
        if crcs or md5s or sha1s:
            for c in self.collection() + self.acquired():
                if c['Crc'] and c['Crc'] in crcs:
                    return c, 'as-is', self.read(c), self.dats().get(c['Crc']), 'the checksum in its readme'
            dats = self.dats()
            for h in sorted(crcs) + sorted(md5s) + sorted(sha1s):
                e = dats.get(h)
                if e:
                    c = self.by_name(e['System'], e['Name'])
                    if c:
                        return c, '', self.read(c), e, 'the checksum in its readme'
                    hit = self.match(self.acquired() + self.sets(e['System']), want, e['Size'])
                    if hit:
                        return hit + (e, 'the checksum in its readme')
                    return None, '', None, e, 'the checksum in its readme'
        # names like "Super Mario World (USA)" in the readme
        dats = None
        for m in re.finditer(r'([^\n\r:"\t]{3,120}?\((?:USA|Japan|Europe|World|Germany|France|Spain|Italy|Korea|Brazil|Asia|Australia)[^)\n]*\)'
                             r'(?:\s*\([^)\n]*\))*)', text or '', I):
            name = re.sub(r'\.(sfc|smc|nes|gba|gbc|gb|z64|n64|v64|md|bin|gen|pce|ws|wsc|nds|gg|vb|ngc|ngp|a26|lnx|lyx|crt)$', '', m.group(1).strip(), flags=I)
            name = re.sub(r'^(rom|game|base|original|database match|file)\s*[:=\-]?\s*', '', name, flags=I).strip(' -')
            dats = dats or self.dats()
            words = name.split(' ')
            e = next((dats['name:' + ' '.join(words[i:]).lower()] for i in range(len(words)) if 'name:' + ' '.join(words[i:]).lower() in dats), None)
            if e:
                c = self.by_name(e['System'], e['Name'])
                if c:
                    return c, '', self.read(c), e, 'the game named in its readme'
                hit = self.match(self.acquired() + self.sets(e['System']), {'crc': {int(e['Crc'], 16)}} if e['Crc'] else {}, e['Size'])
                if hit:
                    return hit[0], '', hit[2], e, 'the game named in its readme'
                return None, '', None, e, 'the game named in its readme'
        return None, '', None, None, ''


# ------------------------------------------------------------------ the hacks record
def read_hacks(folder):
    p = os.path.join(folder, HACKS_FILE)
    return C.read_csv(p) if os.path.exists(p) else []


def write_hack(folder, row):
    rows = [r for r in read_hacks(folder) if r.get('File', '').lower() != row['File'].lower()] + [row]
    rows.sort(key=lambda r: r.get('File', '').lower())
    C.write_csv(os.path.join(folder, HACKS_FILE), rows, HACK_COLUMNS)


def hack_files(folder):
    """The file names (lower case) of the hacks this tool added to a system folder."""
    return {r.get('File', '').lower() for r in read_hacks(folder) if r.get('File')}


# ------------------------------------------------------------------ one patch
def read_patch(path):
    if os.path.getsize(path) > MAX_PATCH:
        raise PatchError('too big to be a patch')
    with open(path, 'rb') as f:
        d = f.read()
    fmt = patch_format(d[:8])
    if not fmt:
        raise PatchError('not a patch file this tool knows')
    info = {'Format': fmt, 'Data': d}
    if fmt in ('IPS', 'IPS32'):
        recs, _, notes = ips_records(d)
        info.update(Notes=notes, Records=len(recs))
    elif fmt == 'UPS':
        info.update(ups_info(d))
    elif fmt == 'BPS':
        info.update(bps_info(d))
    elif fmt == 'xdelta':
        info.update(vcdiff_info(d))
    elif fmt == 'APS':
        info.update(aps_gba_info(d))
        info['Test'] = lambda x, i=info: aps_gba_test(i, x)
    elif fmt == 'APS-N64':
        info.update(aps_n64_info(d))
        if info['N64']:
            info['Test'] = lambda x, i=info: aps_n64_test(i, x)
    elif fmt == 'PPF':
        info.update(ppf_info(d))
        if info['Block'] is not None:
            info['Test'] = lambda x, i=info: ppf_test(i, x)
    return info


def find_base(fmt, info, text, finder):
    """A base for the formats that hold no CRC32 of it (xdelta, APS, PPF): the readme first, then the file name in the
    patch (xdelta), then the patch's own check over your games. (candidate, form, data, dat entry, how, status when none)."""
    cand, form, data, dat, how = finder.find_readme(text)
    if cand:
        return cand, form, data, dat, how, ''
    named = dat
    if fmt == 'xdelta' and info.get('SrcName'):
        cand, form, data, dat, how = finder.find_name(info['SrcName'])
        if cand:
            return cand, form, data, dat, how, ''
        named = named or dat
    test = info.get('Test')
    hit = None
    if fmt == 'APS':
        hit = finder.find_test(['GBA'], {info['SrcSize']}, test)
    elif fmt == 'APS-N64' and test:
        hit = finder.find_test(['N64'], None, test, head=0x40)
    elif fmt == 'PPF' and test:
        size = info['SrcSize']
        systems = sorted({e['System'] for k, e in finder.dats().items() if not k.startswith('name:') and e['Size'] == size}) if size else []
        hit = finder.find_test(systems, {size} if size else None, lambda x: ppf_test(info, x, head=True), head=info['BlockAt'] + 1024,
                               sets=bool(size))
    if hit:
        return hit + (None, 'the check in the patch', '')
    if named:
        return None, '', None, named, how, f"needs {named['Name']} (named by {how}; not in your collection, acquired folders or sets)"
    if fmt == 'xdelta':
        st = (f"needs {info['SrcName']} (the file it was made from; no game of that name in your collection, acquired folders, sets or "
              'databases: choose its base)' if info.get('SrcName') else 'choose its base: this xdelta patch names no game this tool knows')
    elif fmt == 'APS':
        st = f"needs the game it was made for: a {info['SrcSize']:,}-byte Game Boy Advance game, which none of your folders has (choose its base)"
    elif fmt == 'APS-N64':
        st = (f"needs the Nintendo 64 game it was made for (cartridge {info['CartId'].decode('latin-1')}), which none of your folders has "
              '(choose its base)' if info['N64'] else 'choose its base: this APS patch names no game')
    else:
        st = ('choose its base: this PPF patch names no game this tool can find (PPF is mostly for disc games, which this tool does not '
              'patch yet)')
    return None, '', None, None, '', st


def out_name(title, version):
    return R.safe_name(f"{title}{f' (v{version})' if version else ''} (Hack)")


def plan_one(item, finder, base=None, system=None, title=None, version=None, form_wanted=''):
    """What to do with one patch: a plan row (see PLAN_COLUMNS) plus '_data' (the patched game) when it can be made."""
    row = {'Use': '0', 'Patch': item['Show'], 'PatchFile': item['File'], 'Format': '', 'Status': '', 'System': system or '', 'Base': '', 'BaseName': '',
           'Title': '', 'Version': '', 'Output': '', 'Readme': ''}
    text = item.get('Text')
    if text is None:
        text = readmes(item)
    row['Readme'] = 'yes' if text else ''
    try:
        info = read_patch(item['File'])
    except (PatchError, OSError) as e:
        row['Status'] = f'not used: {e}'
        return row
    fmt = info['Format']
    row['Format'] = fmt
    t, v = hack_title(item, text, info.get('Notes'), info.get('Meta', ''))
    row['Title'], row['Version'] = title or t, (version if version is not None else v)
    if fmt not in SUPPORTED:
        row['Status'] = f'not supported yet: {LATER.get(fmt, fmt)} patch'
        return row
    if fmt == 'xdelta' and info.get('Secondary') not in (None, 2):
        row['Status'] = f"not supported yet: xdelta patch compressed with {VC_SECONDARY.get(info['Secondary'], 'an unknown method')}"
        return row
    hint = header_hint(R.stem(R.leaf(item['File']))) or header_hint(item.get('Container', '')) or header_hint(text)

    # the base
    cand, form, data, dat, how = None, '', None, None, ''
    if base:
        try:
            cand = base_candidate(base, system, finder)
        except (PatchError, OSError) as e:   # (one hack's problem: the others still go)
            row['Status'] = f'not used: {e}'
            return row
        if not cand:
            row['Status'] = f'base not usable: {base}'
            return row
        data = finder.read(cand)
        form = form_wanted
        how = 'the base you chose'
    elif fmt in ('UPS', 'BPS'):
        cand, form, data, dat = finder.find_crc(info['SrcCrc'], info['SrcSize'])
        how = 'the checksum in the patch'
        if not cand:
            row['System'] = dat['System'] if dat else ''
            row['BaseName'] = dat['Name'] if dat else ''
            row['Status'] = (f"needs {dat['Name']} (not in your collection, acquired folders or sets)" if dat else
                             f"needs the game it was made for: a {info['SrcSize']:,}-byte ROM with CRC32 {info['SrcCrc']:08X}, which none of your "
                             "folders has (choose its base)")
            return row
    elif fmt not in ('IPS', 'IPS32'):
        cand, form, data, dat, how, st = find_base(fmt, info, text, finder)
        if not cand:
            row['System'] = dat['System'] if dat else ''
            row['BaseName'] = dat['Name'] if dat else ''
            row['Status'] = st
            return row
    else:
        cand, form, data, dat, how = finder.find_readme(text)
        if not cand:
            row['System'] = dat['System'] if dat else ''
            row['BaseName'] = dat['Name'] if dat else ''
            row['Status'] = (f"needs {dat['Name']} (named by {how}; not in your collection, acquired folders or sets)" if dat else
                             'choose its base: an IPS patch holds no checksums and its readme names no game this tool knows')
            return row
    sysname = cand['System']
    row['System'] = sysname
    row['Base'] = cand['Path'] + (f"|{cand['Entry']}" if cand['Entry'] is not None else '')
    row['BaseName'] = (dat['Name'] if dat and dat['System'] == sysname else '') or cand['NoIntro'] or R.stem(cand['Inner'])
    kind = SYSTEMS[sysname]['Kind']

    # apply
    fs = n64_forms(data) if kind == 'n64' and fmt == 'APS-N64' else forms(kind, data)
    test = info.get('Test')
    checked = fmt in ('UPS', 'BPS') or test is not None or (fmt == 'xdelta' and info.get('Checked'))
    wrong = f"{row['BaseName']} is not the game the patch was made for (checksum)"
    out = None
    try:
        if fmt in ('UPS', 'BPS'):
            pick = [(f, d) for f, d in fs if len(d) == info['SrcSize'] and crc32(d) == info['SrcCrc']]
            if not pick:
                raise PatchError(wrong)
            form, fd = pick[0]
        elif test:
            pick = sorted([(f, d) for f, d in fs if test(d)], key=lambda x: x[0] != form_wanted)
            if not pick:
                raise PatchError(wrong)
            form, fd = pick[0]
        elif fmt == 'xdelta' and checked:
            # xdelta checks what it writes: the form of the base that patches without a checksum error is the one
            for f, d in sorted(fs, key=lambda x: (x[0] != form_wanted, x[0] != 'as-is')):
                if len(d) < info['SrcMin']:
                    continue
                try:
                    out = apply_patch(fmt, d, info['Data'])
                    form, fd = f, d
                    break
                except PatchError:
                    continue
            if out is None:
                raise PatchError(wrong)
        else:
            if not form or form not in dict(fs):
                form = ips_form(kind, fs, hint) if fmt in ('IPS', 'IPS32') else next((f for f, d in fs if len(d) >= info.get('SrcMin', 0)), 'as-is')
            fd = dict(fs)[form]
        if out is None:
            out = apply_patch(fmt, fd, info['Data'])
    except PatchError as e:
        row['Status'] = f'not used: {e}'
        return row
    ext = R.ext_of(cand['Inner']).lower() or R.DEFAULT_EXT.get(kind) or SYSTEMS[sysname].get('Ext', '.bin')
    out, ext = finish(kind, form, data, out, ext)
    if fmt in ('IPS', 'IPS32') and kind == 'snes' and not R.rom_header('snes', out):
        row['Note'] = 'the patched game has no valid SNES header: check the base and header (see the readme)'
    row['Output'] = out_name(row['Title'], row['Version']) + ext
    row['Form'] = form
    row['_data'], row['_ext'], row['_crc'] = out, ext, crc32(out)
    row['_patchcrc'], row['_basecrc'] = crc32(info['Data']), crc32(data)
    nocheck = 'IPS patches hold no checksums' if fmt in ('IPS', 'IPS32') else f"this {fmt.replace('-N64', '')} patch holds no checksums"
    row['Status'] = ('ready' + ('' if checked else f' (base from {how}; {nocheck}, so check the game plays)')
                     + (f" ({form} copy of the base)" if form != 'as-is' else ''))
    if row.get('Note'):
        row['Status'] += f"; {row['Note']}"
    row['Use'] = '1'
    return row


def identify(data, finder):
    """The No-Intro entry a game's data is, trying it without a copier / iNES / Lynx header and in .z64 order too."""
    tries = [data]
    if data[:4] == b'NES\x1a':
        tries.append(data[16:])
    if data[:4] == b'LYNX':
        tries.append(data[64:])
    if len(data) % 1024 == 512:
        tries.append(data[512:])
    if len(data) >= 4096 and data[0] in (0x37, 0x40):
        tries.append(R.to_z64(data))
    for t in tries:
        e = finder.dats().get(format(crc32(t), '08x'))
        if e:
            return e
    return None


def base_candidate(base, system, finder):
    """A base you named: 'file', 'file.zip|entry', or a game name in your collection."""
    path, _, entry = base.partition('|')
    if os.path.isfile(path):
        sysname = system
        for s in R.SYSTEMS:
            if not sysname and C.under(path, os.path.join(C.CURATED_ROOT, s['Folder'])):
                sysname = s['Name']
        cs = Finder._entries(sysname or 'NES', path, 'the base you chose')
        if not cs:
            return None
        c = cs[0]
        if entry and path.lower().endswith('.zip'):
            es = R.zip_entries(path)
            c.update(Entry=int(entry), Inner=R.leaf(es[int(entry)][0]), Size=es[int(entry)][1], Crc=es[int(entry)][2])
        if not sysname:
            e = identify(finder.read(c), finder)
            if not e:
                raise PatchError(f'which system is {R.leaf(path)} for? The databases do not know it (--system: one of {" ".join(sorted(SYSTEMS))})')
            sysname = e['System']
            c['NoIntro'] = e['Name']
        c['System'] = sysname
        for k in finder.collection():
            if os.path.normcase(k['Path']) == os.path.normcase(path) and k['NoIntro']:
                c['NoIntro'] = k['NoIntro']
        return c
    for c in finder.collection():
        if (c['NoIntro'].lower() == base.lower() or R.stem(R.leaf(c['Path'])).lower() == base.lower()) and (not system or c['System'] == system):
            return c
    return None


def place(row, zip_it, replace):
    """Writes a planned hack into its system folder and records it. Returns what happened."""
    folder = os.path.join(C.CURATED_ROOT, SYSTEMS[row['System']]['Folder'])
    stem = R.stem(row['Output'])
    path = os.path.join(folder, stem + ('.zip' if zip_it else row['_ext']))
    mine = hack_files(folder)
    if os.path.exists(path):
        if R.leaf(path).lower() not in mine:
            return f'skipped: {R.leaf(path)} is already in {folder} and is not a hack this tool added'
        if not replace:
            return f'already there: {R.leaf(path)} (--replace to make it again)'
    tmp = path + '.tmp'
    if os.path.exists(tmp):
        os.remove(tmp)
    if zip_it:
        R.write_zip(tmp, stem + row['_ext'], row['_data'])
    else:
        with open(tmp, 'wb') as f:
            f.write(row['_data'])
    os.replace(tmp, path)
    write_hack(folder, {'File': R.leaf(path), 'Title': row['Title'], 'Version': row['Version'], 'Base': row['BaseName'],
                        'BaseCrc': format(row['_basecrc'], '08x'), 'Patch': row['Patch'], 'Format': row['Format'],
                        'PatchCrc': format(row['_patchcrc'], '08x'), 'Crc': format(row['_crc'], '08x'), 'Added': time.strftime('%Y-%m-%d')})
    return f"added: {os.path.join(SYSTEMS[row['System']]['Folder'], R.leaf(path))}"


def dedupe(rows):
    """Patches in one download that are the same hack (headered and unheadered copies...): keep the best that works,
    a checked one (UPS, BPS) before an IPS, and one whose result has a valid header before one without."""
    groups = {}
    for r in rows:
        if r['Use'] == '1':
            groups.setdefault((r['System'], r['Output'].lower()), []).append(r)
    for same in groups.values():
        best = min(same, key=lambda r: (r['Format'] in ('IPS', 'IPS32'), bool(r.get('Note')), int(r.get('Id') or 0)))
        for r in same:
            if r is not best:
                r['Use'] = '0'
                r['Status'] = f"not used: another copy of {best['Patch']} (the same hack)"


# ------------------------------------------------------------------ the command
def add_parser(sub):
    p = sub.add_parser('add-hacks', help='Patch your own copies of games with ROM hacks (IPS, UPS, BPS) and add them to the collection.',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('path', nargs='*', help='Patches, archives holding them (.zip, .7z, .rar) or folders of them.')
    p.add_argument('--plan', action='store_true', help='Only show what would be done (and write the plan file).')
    p.add_argument('--plan-file', help='Where --plan writes its list (default tools/roms/reports/hacks-plan.csv).')
    p.add_argument('--apply-plan', metavar='FILE', help="Do what a plan file says: its ticked rows (Use = 1), with their titles and bases.")
    p.add_argument('--base', help='The game the hack is for: a file (zip or ROM), or a game name in your collection. For one patch.')
    p.add_argument('--system', type=str.upper, choices=sorted(SYSTEMS), help='The base\'s system, when --base is a file outside your collection.')
    p.add_argument('--title', help="The hack's title (default: from its notes, readme or file name). For one patch.")
    p.add_argument('--hack-version', dest='hack_version', help="The hack's version (default: from its readme or file name). For one patch.")
    p.add_argument('--no-zip', action='store_true', help='Write the patched game as it is instead of zipping it.')
    p.add_argument('--replace', action='store_true', help='Make a hack again when it is already in the collection.')
    p.add_argument('--acquired-path', action='append', help='Your acquired-games folders (default: as saved).')
    p.add_argument('--target', help='Where the collection is (default: as chosen in the window, or ROM_TARGET).')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def show(rows):
    for r in rows:
        where = f"{r['System']}: " if r.get('System') else ''
        say(f"  {r['Patch']}")
        say(f"    {r['Format'] or '?'} -> {where}{r['Output'] or r['Title']}" + (f"  [base: {r['BaseName']}]" if r.get('BaseName') else ''))
        say(f"    {r['Status']}")


def run(a):
    C.require_target(a.target)
    C.apply_acquired_option(a)
    C.apply_dat_options(a)
    plan_file = a.plan_file or os.path.join(C.REPORT_DIR, 'hacks-plan.csv')
    finder = Finder()
    if not finder.systems:
        raise SystemExit(f'No built system folders in {C.CURATED_ROOT}: build the collection first (a hack goes in its system\'s folder).')
    say('##### ROM hacks')
    if a.apply_plan:
        return apply_plan(a, finder)
    if not a.path:
        raise SystemExit('Name a patch, an archive or a folder (or --apply-plan FILE).')
    keep = os.path.join(C.REPORT_DIR, 'hack-patches')
    if os.path.isdir(keep):
        shutil.rmtree(keep, ignore_errors=True)
    unpack = os.path.join(keep, 'unpacked')
    C.mkdir(unpack)
    items = gather(a.path, unpack)
    if not items:
        say('No patches found (.ips, .bps, .ups...).')
        return 1
    if (a.base or a.title or a.hack_version) and len(items) > 1:
        raise SystemExit('--base, --title and --hack-version are for one patch; this found ' + str(len(items)))
    say(f'{len(items)} patch{"es" if len(items) != 1 else ""} found')
    rows = []
    for n, item in enumerate(items, 1):
        r = plan_one(item, finder, a.base, a.system, a.title, a.hack_version)
        r['Id'] = str(n)
        rows.append(r)
    dedupe(rows)
    C.mkdir(os.path.dirname(plan_file))
    C.write_csv(plan_file, rows, PLAN_COLUMNS)
    if a.plan:
        show(rows)
        say(f'\nPlan: {plan_file}' + ('' if any(r['Use'] == '1' for r in rows) else ''))
        say(f"{sum(r['Use'] == '1' for r in rows)} of {len(rows)} can be added. Nothing was changed (--plan).")
        return 0
    return finish_rows(rows, a)


def finish_rows(rows, a):
    added = 0
    for r in rows:
        if r['Use'] == '1' and '_data' in r:
            r['Status'] = place(r, not a.no_zip, a.replace)
            added += r['Status'].startswith('added')
    show(rows)
    say(f'\n{added} hack{"s" if added != 1 else ""} added.')
    return 0 if all(r['Use'] != '1' or r['Status'].startswith(('added', 'already')) for r in rows) else 1


def apply_plan(a, finder):
    rows_in = C.read_csv(a.apply_plan)
    rows = []
    for p in rows_in:
        if (p.get('Use') or '').strip() != '1':
            continue
        item = {'File': p['PatchFile'], 'Show': p['Patch'], 'Dir': os.path.dirname(p['PatchFile']), 'Root': os.path.dirname(p['PatchFile']),
                'Container': '', 'Single': True, 'Text': ''}
        if not os.path.isfile(item['File']):
            rows.append(dict(p, Status='not used: the patch is gone (scan again)', Use='0'))
            continue
        r = plan_one(item, finder, p.get('Base') or None, p.get('System') or None, p.get('Title') or None, p.get('Version') or '', p.get('Form') or '')
        r['Id'] = p.get('Id', '')
        rows.append(r)
    if not rows:
        say('Nothing ticked in the plan.')
        return 0
    dedupe(rows)
    return finish_rows(rows, a)
