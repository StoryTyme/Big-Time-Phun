"""clean-roms: builds a curated folder per cartridge system.

One copy of each game, the best region and version, named cleanly and zipped. Identifies
ROMs by CRC against the No-Intro databases; reads GoodTools-style names for the rest.

  plan  (default) writes romtools/reports/<system>.csv only: what would be kept or dropped and why
  copy  builds <target>/<system folder> from that plan (the folder must not exist yet)
  add   adds the games marked X in '_missing games.csv' (and what is in the acquired folder)
        to a folder built before
"""

import functools
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import time
import zipfile
import zlib

from . import cia_files as CIA
from . import apart as AP
from . import common as C
from . import slow as SL
from . import strays as ST
from . import rewind as RW
from . import rollup as RO
from . import runlog
from . import swap as SW
from . import tally as TL
from . import whdload as W
from . import carts as K
from . import famidisk as FD
from .common import I, say, warn


def _win(*paths):
    """Default source folders, in the main folder to build from (common.SETS_ROOT)."""
    return C.sets_paths(*paths)


# Every system: its databases, folder name, genre lists and default sources. The default sources
# are where the sets live on the machine this was written for (Windows); elsewhere list yours in
# tools/roms/sources.txt ("GBA /home/me/roms/gba") or pass --source.
SYSTEMS = [
    {'Name': 'GBA', 'Kind': 'plain', 'Dats': ['Game Boy Advance (Parent'], 'Folder': 'Game Boy Advance', 'Genres': ['Nintendo - Game Boy Advance'],
     'Sources': _win(r'GAMEBOY ADVANCE COMPLETE (U) [!] ROMSET', r'Homebrew Downloads\GBA')},
    {'Name': 'GBC', 'Kind': 'plain', 'Dats': ['Game Boy Color (Parent', 'Game Boy (Parent'], 'Folder': 'Game Boy Color', 'Genres': ['Nintendo - Game Boy Color', 'Nintendo - Game Boy'],
     'Sources': _win(r'GAMEBOY COLOR COMPLETE (U) [!] ROMSET', r'Homebrew Downloads\GBC')},
    {'Name': 'GB', 'Kind': 'plain', 'Dats': ['Game Boy (Parent', 'Game Boy Color (Parent'], 'Folder': 'Game Boy', 'Genres': ['Nintendo - Game Boy', 'Nintendo - Game Boy Color'],
     'Sources': _win(r'GAMEBOY COMPLETE (U) [!] ROMSET', r'Homebrew Downloads\GB')},
    {'Name': 'NES', 'Kind': 'nes', 'Dats': ['Nintendo Entertainment System (Headerless)', 'Nintendo - Family Computer Disk System (libretro)'], 'Folder': 'NES', 'Genres': ['Nintendo - Nintendo Entertainment System', 'Nintendo - Family Computer Disk System'],
     'Sources': _win(r'NES COMPLETE (U) [!] ROMSET', r'NES ROMs', r'Homebrew Downloads\NES')},
    {'Name': 'SNES', 'Kind': 'snes', 'Dats': ['Super Nintendo Entertainment System (Parent'], 'Folder': 'SNES', 'Genres': ['Nintendo - Super Nintendo Entertainment System'],
     'Sources': _win(r'snes9x_SNes_Complete.zip')},
    {'Name': 'MD', 'Kind': 'md', 'Dats': ['Mega Drive - Genesis (Parent', '32X (Parent'], 'Folder': 'Mega Drive', 'Genres': ['Sega - Mega Drive - Genesis', 'Sega - 32X'],
     'Sources': _win(r'MEGADRIVE_ROMS_FULL_COLLECTION\MEGADRIVE_ROMS_FULL_COLLECTION.part01.rar', r'MEGADRIVE_ROMS_FULL_COLLECTION\md_20240311\MD.zip')},
    # .z64, .v64 and .n64 byte orders are all recognised; copied as they are
    {'Name': 'N64', 'Kind': 'n64', 'Dats': ['Nintendo 64 (BigEndian) (Parent'], 'Folder': 'Nintendo 64', 'Genres': ['Nintendo - Nintendo 64'],
     'Sources': _win(r'ALL N64 ROMS and EMUs\n64\ROMS.7z')},
    # HuCards, SuperGrafx included (tagged "(SuperGrafx)"); copier headers recognised
    {'Name': 'PCE', 'Kind': 'pce', 'Dats': ['PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent'], 'Folder': 'TurboGrafx-16',
     'Genres': ['NEC - PC Engine - TurboGrafx 16', 'NEC - PC Engine SuperGrafx'],
     'Sources': _win(r'PCERen\USA.rar', r'PCERen\Japan.rar', r'PCERen\Hacks.rar', r'PCERen\NewestTranslations.rar',
                     r'PCERen\OlderTranslations.rar', r'PCERen\PD.rar')},
    # WonderSwan Color, original WonderSwan games included (the Color plays them)
    {'Name': 'WSC', 'Kind': 'plain', 'Ext': '.wsc', 'Dats': ['WonderSwan Color (Parent', 'WonderSwan (Parent'], 'Folder': 'WonderSwan Color',
     'Genres': ['Bandai - WonderSwan Color', 'Bandai - WonderSwan'], 'Sources': _win(r'Bandai - WonderSwan Color [95 ROMs]')},
    # Nintendo DS: No-Intro's decrypted set, the usual dump format
    {'Name': 'NDS', 'Kind': 'plain', 'Ext': '.nds', 'Dats': ['Nintendo DS (Decrypted) (Parent'], 'Folder': 'Nintendo DS',
     'Genres': ['Nintendo - Nintendo DS'], 'Sources': []},
    # Nintendo 3DS: No-Intro's decrypted cartridge set (.3ds / .cci), then the New 3DS's. Kept unzipped (NoZip): 3DS
    # emulators can't open zips, and a game is up to 4 GB. Encrypted dumps (straight off a cartridge) are recognised
    # by the encrypted sets and left out, as no emulator plays them until they are decrypted. .cia files (installable
    # titles) are not handled yet.
    {'Name': '3DS', 'Kind': '3ds', 'Ext': '.3ds', 'Dats': ['Nintendo - Nintendo 3DS (Decrypted) (Parent', 'Nintendo - New Nintendo 3DS (Decrypted) (Parent'],
     'Encrypted': ['Nintendo - Nintendo 3DS (Encrypted) (Parent', 'Nintendo - New Nintendo 3DS (Encrypted) (Parent'],
     'Folder': 'Nintendo 3DS', 'Genres': ['Nintendo - Nintendo 3DS'], 'Sources': _win(r'Nintendo 3DS'), 'NoZip': True},
    # Atari Lynx: No-Intro's headerless .lyx set (the commercial games), then its .lnx set (mostly aftermarket);
    # a .lnx file is also checked without its 64-byte LYNX header. Files keep their extension (.lnx or .lyx)
    {'Name': 'LYNX', 'Kind': 'lynx', 'Dats': ['Atari Lynx (LYX) (Parent', 'Atari Lynx (LNX) (Parent'], 'Folder': 'Atari Lynx', 'Genres': ['Atari - Lynx'], 'Sources': []},
    # Atari 2600: No-Intro's set, as .a26 (no header: emulators such as Stella detect the bank switching)
    # (DropDemos: a file No-Intro doesn't know with "demo" in its title is a homebrew developer's demo, not a game)
    {'Name': 'A2600', 'Kind': 'plain', 'Ext': '.a26', 'Dats': ['Atari - Atari 2600 (Parent'], 'Folder': 'Atari 2600', 'Genres': ['Atari - 2600'],
     'Sources': [], 'DropDemos': True},
    # Atari 5200: No-Intro's set (.a52)
    {'Name': 'A5200', 'Kind': 'plain', 'Ext': '.a52', 'Dats': ['Atari - Atari 5200 (Parent'], 'Folder': 'Atari 5200',
     'Genres': ['Atari - 5200'], 'Sources': []},
    # Game Gear: No-Intro's set (.gg); Master System games made for the Game Gear's SMS mode are in it too
    {'Name': 'GG', 'Kind': 'plain', 'Ext': '.gg', 'Dats': ['Sega - Game Gear (Parent'], 'Folder': 'Game Gear', 'Genres': ['Sega - Game Gear'],
     'Sources': _win(r'gg_20240312\GG.zip')},
    # Master System: No-Intro's Master System / Mark III set (.sms)
    {'Name': 'SMS', 'Kind': 'plain', 'Ext': '.sms', 'Dats': ['Sega - Master System - Mark III (Parent'], 'Folder': 'Master System',
     'Genres': ['Sega - Master System - Mark III'], 'Sources': []},
    # SG-1000: No-Intro's SG-1000 / SC-3000 set; files keep their extension (.sg, or .sc for the SC-3000 computer's games)
    {'Name': 'SG1000', 'Kind': 'plain', 'Ext': '.sg', 'Dats': ['Sega - SG-1000 - SC-3000 (Parent'], 'Folder': 'SG-1000',
     'Genres': ['Sega - SG-1000'], 'Sources': []},
    # Atari 7800: No-Intro's headerless set (.bin, all the games), then its headered .a78 set; a file with the 128-byte
    # ATARI7800 header is also checked without it, so both match. Files keep their extension (Onion's emulator wants .a78)
    {'Name': 'A7800', 'Kind': 'a7800', 'Dats': ['Atari - Atari 7800 (BIN) (Parent', 'Atari - Atari 7800 (A78) (Parent'], 'Folder': 'Atari 7800',
     'Genres': ['Atari - 7800'], 'Sources': []},
    # ColecoVision: No-Intro's set (.col)
    {'Name': 'COLECO', 'Kind': 'plain', 'Ext': '.col', 'Dats': ['Coleco - ColecoVision (Parent'], 'Folder': 'ColecoVision',
     'Genres': ['Coleco - ColecoVision'], 'Sources': []},
    # Intellivision: No-Intro's set (.int, some .bin or .rom); files keep their extension
    {'Name': 'INTV', 'Kind': 'plain', 'Ext': '.int', 'Dats': ['Mattel - Intellivision (Parent'], 'Folder': 'Intellivision',
     'Genres': ['Mattel - Intellivision'], 'Sources': []},
    # Vectrex: No-Intro's set (.vec)
    {'Name': 'VECTREX', 'Kind': 'plain', 'Ext': '.vec', 'Dats': ['GCE - Vectrex (Parent'], 'Folder': 'Vectrex',
     'Genres': ['GCE - Vectrex'], 'Sources': []},
    # Channel F: No-Intro's set (.bin)
    {'Name': 'CHANF', 'Kind': 'plain', 'Ext': '.bin', 'Dats': ['Fairchild - Channel F (Parent'], 'Folder': 'Channel F',
     'Genres': ['Fairchild - Channel F'], 'Sources': []},
    # Pokemon Mini: No-Intro's set (.min). No genre list exists for it
    {'Name': 'POKEMINI', 'Kind': 'plain', 'Ext': '.min', 'Dats': ['Nintendo - Pokemon Mini (Parent'], 'Folder': 'Pokemon Mini',
     'Genres': [], 'Sources': []},
    # Commodore 64: No-Intro's cartridge set, as .crt (the cartridge header tells the emulator its type). No genre list
    # exists for it, so the genre rules only catch it by title words. Disks and tapes (.d64, .t64) are other sets.
    {'Name': 'C64', 'Kind': 'plain', 'Ext': '.crt', 'Dats': ['Commodore - Commodore 64 (Parent'], 'Folder': 'Commodore 64', 'Genres': [],
     'Sources': _win(r'commodore-64-romset-us')},
    # MSX: No-Intro's cartridge sets, MSX2 included (tagged "(MSX2)"). Disks and tapes (.dsk, .cas) are other sets
    {'Name': 'MSX', 'Kind': 'plain', 'Ext': '.rom', 'Dats': ['Microsoft - MSX (Parent', 'Microsoft - MSX2 (Parent'], 'Folder': 'MSX',
     'Genres': ['Microsoft - MSX', 'Microsoft - MSX2'], 'Sources': []},
    # Atari Jaguar: No-Intro's .j64 set (every game), then the same without the 8 KB header (.rom), and homebrew in the formats of its own tools
    {'Name': 'JAGUAR', 'Kind': 'jaguar', 'Ext': '.j64', 'Dats': [f'Atari - Atari Jaguar ({x}) (Parent' for x in ('J64', 'ROM', 'JAG', 'COF', 'ABS')],
     'Folder': 'Atari Jaguar', 'Genres': ['Atari - Jaguar'], 'Sources': []},
    # Amiga: the WHDLoad archives (whdload.py), one .lha per game. Kept as they are (NoZip): an .lha is packed already, and emulators
    # open it, not a zip around it. Floppies (.adf, .ipf) and hard disks (.hdf) are not read yet
    {'Name': 'AMIGA', 'Kind': 'whdload', 'Ext': '.lha', 'Dats': ['Commodore - Amiga (WHDLoad)'], 'Folder': 'Amiga', 'Genres': [], 'Sources': [], 'NoZip': True},
    # Virtual Boy: No-Intro's set (.vb)
    # PICO-8 and TIC-80 (carts.py): kept as they are, each game one small file. No list has them all, so any cart that is one is a game
    {'Name': 'PICO8', 'Kind': 'cart', 'Ext': '.p8', 'Dats': [K.DATS['PICO8']], 'Folder': 'PICO-8', 'Genres': [], 'Sources': [], 'NoZip': True},
    {'Name': 'TIC80', 'Kind': 'cart', 'Ext': '.tic', 'Dats': [K.DATS['TIC80']], 'Folder': 'TIC-80', 'Genres': [], 'Sources': [], 'NoZip': True},
    {'Name': 'VB', 'Kind': 'plain', 'Ext': '.vb', 'Dats': ['Nintendo - Virtual Boy (Parent'], 'Folder': 'Virtual Boy', 'Genres': ['Nintendo - Virtual Boy'],
     'Sources': []},
    # Neo Geo Pocket: No-Intro's Color set, then the original's (.ngc / .ngp); the Color plays both
    {'Name': 'NGP', 'Kind': 'plain', 'Ext': '.ngc', 'Dats': ['SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent'], 'Folder': 'Neo Geo Pocket',
     'Genres': ['SNK - Neo Geo Pocket Color', 'SNK - Neo Geo Pocket'], 'Sources': []},
]
SYSTEMS.sort(key=lambda s: C.system_rank(s['Name']))

ZIP_EXT = re.compile(r'\.(nes|fds|gb|gbc|gba|sfc|smc|md|smd|gen|bin|32x|z64|v64|n64|pce|sgx|ws|wsc|nds|lnx|lyx|a26|a52|gg|sms|sg|sc|a78|col|int|itv|vec|gam|rom|min|chf|crt|vb|ngp|ngc|npc|mx1|mx2|j64|jag|cof|abs|3ds|cci|lha)$', I)
# Never a cartridge game, whatever its name: a manual or a picture named after a game on the always-keep list is still not one
NOT_A_ROM = re.compile(r'^\.(pdf|docx?|rtf|epub|cbz|cbr|jpe?g|gif|bmp|webp|svg|xml|json|csv|log|mp3|mp4|avi|mkv|ogg|wav|srm|sav|state\d*)$', I)
TEXT_EXT = re.compile(r'^\.(txt|nfo|diz|sfv|png|jpg|htm|html|url|exe|dll|hlp|ini|cfg|conf|bml|ext|done)$', I)
DEFAULT_EXT = {'snes': '.sfc', 'nes': '.nes', 'md': '.bin', 'n64': '.z64', 'pce': '.pce', 'lynx': '', 'a7800': '', 'plain': '', '3ds': '.3ds', 'jaguar': '.j64', 'whdload': '.lha', 'cart': ''}
PD_NOT_A_GAME = re.compile(r'\b(demo|test|samples?|slide ?show|artshow|sound|rips?|music|mml|player|generator|adjuster|viewer|pal edit|paint|logo|intro|'
                           r'tutorial|plotter|print(ing)?|scroll(ing)?|collision|fade-in|fibonacci|fractal|echo|resolution|palette|pixel|speech|procedures|'
                           r'clear water|rotating|remix|clock|display|kernel)\b', I)
# One chip of a cartridge dumped in pieces ("128-in-1 Junior Console (Chip 1 of 4)"): not playable on its own
CHIP_PIECE = re.compile(r'\(Chip \d+ o[fr] \d+\)', I)


# ------------------------------------------------------------------ small helpers matching .NET
def ext_of(name):
    """Like [IO.Path]::GetExtension: the last '.something' of the last path part, or ''."""
    leaf = re.split(r'[\\/]', name)[-1]
    i = leaf.rfind('.')
    return '' if i < 0 or i == len(leaf) - 1 else leaf[i:]


def stem(name):
    """Like [IO.Path]::GetFileNameWithoutExtension."""
    leaf = re.split(r'[\\/]', name)[-1]
    e = ext_of(leaf)
    return leaf[:-len(e)] if e else leaf


def leaf(name):
    return re.split(r'[\\/]', name)[-1]


@functools.lru_cache(200000)
def sort_key(s):
    """Close to how Windows sorts text (PowerShell's Sort-Object): case ignored, hyphens and
    apostrophes ignored, punctuation before digits before letters."""
    s = '' if s is None else str(s)
    out = []
    for ch in s:
        if ch in "-'":
            continue
        if ch.isalpha():
            out.append((2, ch.casefold()))
        elif ch.isdigit():
            out.append((1, ch))
        else:
            out.append((0, ch))
    return (tuple(out), s)


def ordinal_key(s):
    """The tie-break key: the text upper-cased, compared as UTF-16."""
    return ''.join(ch.upper() if len(ch.upper()) == 1 else ch for ch in s).encode('utf-16-be')


class CIDict(dict):
    """A dict whose string keys ignore case, like a PowerShell hashtable."""
    def __setitem__(self, k, v): super().__setitem__(k.lower(), v)
    def __getitem__(self, k): return super().__getitem__(k.lower())
    def __contains__(self, k): return super().__contains__(k.lower())
    def get(self, k, d=None): return super().get(k.lower(), d)
    def setdefault(self, k, d=None): return super().setdefault(k.lower(), d)


def title_case(s):
    """Like .NET TextInfo.ToTitleCase: each word capitalised, all-capital words left alone."""
    def fix(m):
        w = m.group(0)
        return w if w.isupper() else w[0].upper() + w[1:].lower()
    # a word starts with a letter; digits inside it don't start a new one ("ah8j" -> "Ah8j", as in .NET)
    return re.sub(r"[^\W\d_][^\W_]*(?:'[^\W_]+)*", fix, s)


def split_camel(t):
    """'GhengisKhan' -> 'Ghengis Khan' (a space between a small letter and a capital)."""
    out = []
    for i, ch in enumerate(t):
        if i and ch.isupper() and t[i - 1].islower():
            out.append(' ')
        out.append(ch)
    return ''.join(out)


def crc_hex(data):
    return format(zlib.crc32(data) & 0xFFFFFFFF, '08x')


# ------------------------------------------------------------------ the same game under another name
# (no X or I: Mega Man X is not Mega Man 10)
ROMAN = {'ii': '2', 'iii': '3', 'iv': '4', 'v': '5', 'vi': '6', 'vii': '7', 'viii': '8', 'ix': '9', 'xi': '11', 'xii': '12', 'xiii': '13'}


def title_words(name):
    """The words of a game's title, for comparing dumps by name only: without tags, articles and punctuation, and II is 2."""
    t = re.sub(r'\s*[(\[].*$', '', name.replace('_', ' ')).replace('&', ' and ')
    t = re.sub(r"['.\u2019]", '', C.move_article(t.strip(' ,'))).lower()
    return [ROMAN.get(w, w) for w in re.findall(r'\w+', t) if w not in ('the', 'a', 'an')]


def same_title(name):
    """title_words as one key; 32X and MSX2 games are games of their own."""
    return ('32x|' if '(32X)' in name else 'msx2|' if '(MSX2)' in name else FD.key(name)) + 'same|' + ''.join(title_words(name))


def maybe_same(new, old):
    """One title begins or ends with the other ('Moonwalker', 'Michael Jackson's Moonwalker'); not when a number is what is more: that is a
    sequel. A game of one word you have ('Tennis') says nothing about a new one that ends with it."""
    a, b = sorted((new, old), key=len)
    if len(old) == 1 and len(new) > 1 and new[0] != old[0]:
        return False
    if not a or len(a) == len(b) or len(''.join(a)) < 5:
        return False
    more = b[len(a):] if b[:len(a)] == a else b[:-len(a)] if b[-len(a):] == a else None
    return bool(more) and not more[0].isdigit() and not more[-1].isdigit()


# ------------------------------------------------------------------ zips
def zip_entries(path):
    """Entries of a zip from its central directory: (name, size, crc). No unpacking."""
    out = []
    with open(path, 'rb') as f:
        f.seek(0, 2)
        size = f.tell()
        tail = min(size, 65557)
        f.seek(size - tail)
        b = f.read(tail)
        e = b.rfind(b'PK\x05\x06', 0, max(0, len(b) - 18))
        if e < 0:
            return out
        count = struct.unpack_from('<H', b, e + 10)[0]
        cd_size = struct.unpack_from('<I', b, e + 12)[0]
        p = struct.unpack_from('<I', b, e + 16)[0]
        f.seek(p)
        d = f.read(cd_size if cd_size else size - p)
    p = 0
    for _ in range(count):
        if p + 46 > len(d) or struct.unpack_from('<I', d, p)[0] != 0x02014B50:
            break
        flags = struct.unpack_from('<H', d, p + 8)[0]
        crc, = struct.unpack_from('<I', d, p + 16)
        usize, = struct.unpack_from('<I', d, p + 24)
        nl, xl, cl = struct.unpack_from('<HHH', d, p + 28)
        raw = d[p + 46:p + 46 + nl]
        name = raw.decode('utf-8', 'replace') if flags & 0x800 else raw.decode('cp437')
        out.append((name, usize, format(crc, '08x')))
        p += 46 + nl + xl + cl
    return out


def read_entry(path, index):
    with zipfile.ZipFile(path) as z:
        return z.read(z.infolist()[index])


def entry_name(path, index):
    with zipfile.ZipFile(path) as z:
        return leaf(z.infolist()[index].filename)


def join_entries(path, order):
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        return b''.join(z.read(infos[i]) for i in order)


def copiers(rows, system):
    """Threads for putting these games in the collection: more of them when they are all copied as they are, as zipping keeps the processor busy."""
    heavy = system['Kind'] == 'nds'
    whole = all(not r['Join'] and r['Entry'] in ('', None) and re.search(r'\.zip$', r['Source'], I) for r in rows)
    return C.readers([r['Source'] for r in rows], heavy) if whole else C.workers(heavy)


def write_zip(path, entry, data):
    with open(path, 'xb') as f, zipfile.ZipFile(f, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:   # (9: about 1% smaller for two to three times the work)
        z.writestr(entry, data)


def to_z64(d):
    """N64 .v64 (byte-swapped) and .n64 (little-endian) to the .z64 order No-Intro lists."""
    n = len(d) - len(d) % 4
    o = bytearray(n)
    if d[0] == 0x37:
        o[0::2] = d[1:n:2]
        o[1::2] = d[0:n:2]
    else:
        o[0::4] = d[3:n:4]
        o[1::4] = d[2:n:4]
        o[2::4] = d[1:n:4]
        o[3::4] = d[0:n:4]
    return bytes(o)


def from_smd(d):
    """Genesis .smd files are split into odd/even halves per 16 KB block."""
    n = (len(d) - 512) // 16384
    o = bytearray(n * 16384)
    for b in range(n):
        src, dst = 512 + b * 16384, b * 16384
        o[dst:dst + 16384:2] = d[src + 8192:src + 16384]
        o[dst + 1:dst + 16384:2] = d[src:src + 8192]
    return bytes(o)


# ------------------------------------------------------------------ names
def region_class(regions):
    """USA (with World and Canada), Japan, Europe (any PAL country), Other or None."""
    if any(re.match(r'^(USA|World|Canada)$', r, I) for r in regions):
        return 'USA'
    if any(r.lower() == 'japan' for r in regions):
        return 'Japan'
    if any(C._PAL_RE.match(r) for r in regions):
        return 'Europe'
    return 'Other' if regions else 'None'


GOOD_REGIONS = [('Unl', None), ('PD', None), ('Sw', 'Sweden'), ('Ch', 'China'), ('Nl', 'Netherlands'), ('HK', 'Hong Kong'),
                ('U', 'USA'), ('J', 'Japan'), ('E', 'Europe'), ('W', 'World'), ('A', 'Australia'), ('F', 'France'), ('G', 'Germany'),
                ('S', 'Spain'), ('I', 'Italy'), ('K', 'Korea'), ('B', 'Brazil'), ('C', 'China'), ('R', 'Russia'), ('Unk', None),
                ('1', 'Japan'), ('4', 'USA'), ('5', 'USA'), ('8', 'Europe')]


def good_regions(code):
    """Region codes in a GoodTools group such as (JUE) or (U); None when it isn't one."""
    out, rest = [], code
    while rest:
        for k, v in GOOD_REGIONS:
            if rest.startswith(k):
                if v:
                    out.append(v)
                rest = rest[len(k):]
                break
        else:
            return None
    return out


def revision(name):
    m = re.search(r'\((?:Rev|REV|PRG|V|v)\s?0*([0-9]+(?:\.[0-9]+)?|[A-Z])\)', name, I)
    if not m:
        return 0.0
    v = m.group(1)
    if re.match(r'^[A-Z]$', v, I):
        return float(ord(v) - 64)
    return float(v)


def safe_name(name):
    n = re.sub(r'\s+', ' ', name.replace(':', ' -').replace('/', '-').replace('\\', '-'))
    n = re.sub(r'[?*"<>|]', '', n)
    n = re.sub(r'\s+', ' ', n).strip().rstrip('.')
    if re.match(r'^(CON|PRN|AUX|NUL|COM\d|LPT\d)$', n, I):
        n = '_' + n
    return n


# A GoodTools NonGood set (NonGoodNES, NonGoodNES2...): the files GoodTools could not identify
NONGOOD = re.compile(r'[\\/]NonGood[^\\/]*[\\/]', I)

_BRACKET_RULES = [
    (r'^!', 'verified'), (r'^b\d*', 'bad'), (r'^o\d*', 'overdump'), (r'^x$', 'bad'),
    (r'^T([+-])\s?([A-Za-z]{2,4})', 'trans'), (r'^tr\s', 'tr'), (r'^h', 'patched'),
    (r'^p\d*$', 'pirate'), (r'^t\d*$', 'trained'), (r'^(a|f)\d*', 'alt'),
]


def read_good_name(base, folder):
    """What a GoodTools-style file name says about a ROM."""
    i = min([p for p in (base.find('('), base.find('[')) if p >= 0], default=-1)
    title = base[:i].strip() if i > 0 else base.strip()
    # Loose files such as "GhengisKhan.nes": put the spaces back (not for Homebrew Hub downloads,
    # which are already named by their real title, e.g. "GbBBS95")
    from_hub = bool(folder) and C.under(folder, C.HOMEBREW_ROOT)
    if not from_hub and not re.search(r'\s', title) and any(title[k].islower() and title[k + 1].isupper() for k in range(len(title) - 1)):
        title = split_camel(title)
    info = {'Title': title, 'Regions': [], 'Bad': False, 'Overdump': False, 'Hack': False, 'Translation': None, 'Proto': False,
            'Pirate': False, 'Trained': False, 'Alt': False, 'Verified': False, 'Unl': False, 'HackName': '', 'Patched': False, 'PD': False}
    for m in re.finditer(r'\[([^\]]+)\]', base):
        f = m.group(1)
        for pat, what in _BRACKET_RULES:
            mm = re.match(pat, f, I)
            if not mm:
                continue
            if what == 'verified': info['Verified'] = True
            elif what == 'bad': info['Bad'] = True
            elif what == 'overdump': info['Overdump'] = True
            elif what == 'trans': info['Translation'] = {'Lang': mm.group(2), 'Complete': mm.group(1) == '+', 'Text': f}
            elif what == 'tr': info['Translation'] = {'Lang': (re.split(r'\s', f) + [''])[1], 'Complete': False, 'Text': f}
            elif what == 'patched': info['Patched'] = True
            elif what == 'pirate': info['Pirate'] = True
            elif what == 'trained': info['Trained'] = True
            elif what == 'alt': info['Alt'] = True
            break
    for m in re.finditer(r'\(([^)]+)\)', base):
        g = m.group(1)
        if re.match(r'^(Hack|.*\bHack\b.*)$', g, I):
            info['Hack'] = True
            if g.lower() != 'hack':
                info['HackName'] = g
            continue
        if g.lower() == 'translated' and not info['Translation']:   # as these tools name one
            info['Translation'] = {'Lang': 'Eng', 'Complete': True, 'Text': 'T+Eng'}
            continue
        if re.match(r'^(beta|Beta|Prototype|Proto|Sample|Demo|Unreleased|Pre-Release)', g, I):
            info['Proto'] = True
            continue
        if g.lower() in ('unl', 'pd'):
            info['Unl'] = True
            if g.lower() == 'pd':
                info['PD'] = True
            continue
        r = good_regions(g)
        if r is not None and not info['Regions']:
            info['Regions'] = r
    folder = folder or ''
    if re.search(r'[\\/]Hacks([\\/]|$)', folder, I):
        info['Hack'] = True
    if re.search(r'[\\/]Translations([\\/]|$)', folder, I) and not info['Translation']:
        info['Translation'] = {'Lang': 'Eng', 'Complete': True, 'Text': 'T+Eng'}
    if re.search(r'[\\/]Unreleased([\\/]|$)', folder, I):
        info['Proto'] = True
    if re.search(r'[\\/](Homebrew & Unlicensed|Unlicensed)([\\/]|$)', folder, I):
        info['Unl'] = True
    return info


# ------------------------------------------------------------------ No-Intro data
_PROTO = re.compile(r'\((Proto|Beta|Demo|Sample|Possible Proto)[^)]*\)', I)
_RERELEASE = re.compile(r'\((Virtual Console|Switch Online|Classic Mini|GameCube|Wii|3DS|Evercade|Retro-Bit|Collection|Genesis Mini|'
                        r'Mega Drive Mini|Steam|Arcade|LodgeNet|e-Reader)[^)]*\)', I)


def read_dats(patterns, extra=()):
    """No-Intro first; then your extra databases, which only add games No-Intro lacks."""
    by_crc, by_key, sizes, by_name, files = {}, CIDict(), CIDict(), CIDict(), []
    srcs, bad = [], []
    for pat in patterns:
        f = C.find_dat(pat)
        if not f:
            raise RuntimeError(f'No database for {pat}')
        srcs.append((pat, f, False))
    srcs += [(f'extra:{stem(f)}', f, True) for f in extra]
    for pat, path, is_extra in srcs:
        try:
            root = C.parse_dat(path)
        except Exception as e:
            warn(f'Could not read database {path}: {e}')
            continue
        if root.tag != 'datafile':
            warn(f'Not a Logiqx XML database, skipped: {path}')
            continue
        if is_extra:
            say(f'  Extra database: {leaf(path)}')
        for g in root.findall('game'):
            name = g.get('name', '')
            if is_extra and name in by_name:
                continue
            parent = g.get('cloneof') or name
            m = re.match(r'^[^(]*\(([^)]+)\)', name)
            regions = re.split(r',\s*', m.group(1)) if m else []
            entry = {'Name': name, 'Parent': f'{pat}|{parent}', 'Regions': regions, 'ParentKey': C.to_key(re.sub(r'\s*\(.*$', '', parent)),
                     'Title': re.sub(r'\s*\(.*$', '', name).strip(), 'Proto': bool(_PROTO.search(name)),
                     'Pirate': bool(re.search(r'\(Pirate\)', name, I)), 'Rerelease': bool(_RERELEASE.search(name)),
                     'Unl': bool(re.search(r'\((Unl|Aftermarket)\)', name, I)), 'Revision': revision(name)}
            by_name[name] = entry
            for rom in g.findall('rom'):
                if rom.get('status') == 'baddump' or not rom.get('crc'):
                    if rom.get('crc') and not is_extra:
                        bad.append((f"{rom.get('crc').lower()}:{rom.get('size')}", entry))
                    continue
                ck = f"{rom.get('crc').lower()}:{rom.get('size')}"
                if is_extra and ck in by_crc:
                    continue
                by_crc[ck] = entry
                if W.DAT in pat:
                    files.append((rom.get('name') or '', entry))
                sizes.setdefault(entry['Parent'], set()).add(int(rom.get('size') or 0))
            by_key.setdefault(C.to_key(entry['Title']), {})[entry['Parent']] = True
    # A game of which only a bad dump is known: that one is the game, until there is a better one (else nobody could ever have it)
    only = {}
    for ck, entry in bad:
        if entry['Parent'] not in sizes and ck not in by_crc:
            only[ck] = by_crc[ck] = entry
    return {'ByCrc': by_crc, 'ByKey': by_key, 'Sizes': sizes, 'ByName': by_name, 'Files': files, 'OnlyBad': only}


def name_bad_ones(system, out_dir, db=None):
    """Games in the collection that are the only known dump of a game, a bad one: before 2.26.0 they were not recognised, so they have no
    name in the report and the game stayed on the missing list. They get it now."""
    path = os.path.join(out_dir, '_cleanup report.csv')
    rows = C.read_csv(path) if os.path.isfile(path) else []
    some = [r for r in rows if r.get('Action') in ('kept', 'kept (translation)') and not r.get('NoIntro') and r.get('Output', '').lower().endswith('.zip')]
    db = db or (read_dats(system['Dats']) if some else None)
    only = db['OnlyBad'] if some else {}
    found = name_long_ones(system, out_dir, db, some) if some and system['Name'] == 'GBA' else name_disks(system, out_dir, db, some) if some and system['Name'] == 'NES' else 0
    if not only and not found:
        return
    sizes = {int(ck.split(':')[1]) for ck in only}
    for r in some:
        try:
            with zipfile.ZipFile(os.path.join(out_dir, rel_out(r['Output'], out_dir))) as z:
                for i in z.infolist():
                    for head in (0, 16, 64, 128, 512):   # (without the header a copier put before it)
                        if i.file_size - head not in sizes:
                            continue
                        crc = i.CRC if not head else zlib.crc32(z.read(i)[head:])
                        entry = only.get(f'{crc:08x}:{i.file_size - head}')
                        if entry:
                            r['NoIntro'], r['Region'] = entry['Name'], ', '.join(entry['Regions'])
                            found += 1
                            say(f"  {leaf(r['Output'])} is {entry['Name']}: only a bad dump of it is known")
                            break
        except (OSError, zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError):
            continue
    if found:
        C.write_csv(path, rows, list(rows[0]))


def name_long_ones(system, out_dir, db, rows):
    """The same for Game Boy Advance games with leftovers behind their end (gba_starts): recognised since 2.36.0."""
    global FP
    FP = FP or Fingerprints(os.path.join(C.REPORT_DIR, 'fingerprints.tsv'))   # (find-missing has none: each file is read once, ever)
    system = next(s for s in SYSTEMS if s['Name'] == system['Name'])
    def one(r):
        try:
            c = get_candidate(system, db, os.path.join(out_dir, rel_out(r['Output'], out_dir)))
        except (OSError, zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError):
            return None
        return c['Match'] if c and c.get('Long') else None
    found = 0
    for r, m in zip(rows, C.pmap(one, rows)):
        if m:
            r['NoIntro'], r['Region'] = m['Name'], ', '.join(m['Regions'])
            found += 1
    if found:
        say(f"  {C.many(found, 'game')} the database did not know by {'its' if found == 1 else 'their'} whole file {'has' if found == 1 else 'have'} leftovers of another behind the end: known now")
    FP.save()
    return found


def name_disks(system, out_dir, db, rows):
    """The same for disks of the Famicom: there is a database for them since 2.40.0."""
    global FP
    FP = FP or Fingerprints(os.path.join(C.REPORT_DIR, 'fingerprints.tsv'))
    system = next(s for s in SYSTEMS if s['Name'] == system['Name'])
    at = lambda r: os.path.join(out_dir, rel_out(r['Output'], out_dir))
    rows = [r for r, yes in zip(rows, C.pmap(lambda r: FD.is_disk(at(r)), rows)) if yes]

    def one(r):
        try:
            c = get_candidate(system, db, at(r))
        except (OSError, zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError):
            return None
        return c['Match'] if c else None
    found = 0
    for r, m in zip(rows, C.pmap(one, rows)):
        if m:
            r['NoIntro'], r['Region'] = m['Name'], ', '.join(m['Regions'])
            found += 1
    if found:
        say(f"  {C.many(found, 'disk')} of the Famicom Disk System {'has' if found == 1 else 'have'} a name in the game database now")
    FP.save()
    return found


def find_match(db, crc, size):
    return db['ByCrc'].get(f'{crc}:{size}')


# ------------------------------------------------------------------ identifying one file
# ------------------------------------------------------------------ fingerprints
# What a file's contents say, saved so the next run needn't read it again (romtools/reports/fingerprints.tsv,
# the retired PowerShell scripts too). Only checksums are kept, never matches, so new databases still apply.
# One line per file, tab-separated: path, size, modified (UTC .NET ticks), system kind, then
# crc and length of the contents, crc and length without a header / in .z64 order / un-split from .smd,
# the ROM size used when nothing matches, crc and length of joined chip files, and the internal
# header ("V:<title>" when the data is a real ROM of its system, see rom_header).
FP_HEADER = '# romtools fingerprints v2'
FP_FIELDS = 12


def mtime_ticks(path):
    return os.stat(path).st_mtime_ns // 100 + 621355968000000000


class Fingerprints:
    def __init__(self, path, use=True):
        self.path, self.use = path, use
        self.items, self.new = self._load(), {}
        self.known = self.read = 0
        self.lock = __import__('threading').Lock()   # files are identified a few at a time

    def count(self, what):
        with self.lock:
            setattr(self, what, getattr(self, what) + 1)

    @staticmethod
    def key(path, kind):
        return os.path.normcase(path) + '\t' + kind

    def _load(self, must=False):
        items = {}
        try:
            with open(self.path, encoding='utf-8') as f:
                for line in f:
                    p = line.rstrip('\r\n').split('\t')
                    if not line.startswith('#') and len(p) == FP_FIELDS:
                        items[self.key(p[0], p[3])] = p
        except FileNotFoundError:
            pass
        except OSError:
            if must:
                raise
        return items

    def get(self, path, size, ticks, kind):
        p = self.items.get(self.key(path, kind)) if self.use else None
        return p if p and p[1] == str(size) and p[2] == str(ticks) else None

    def put(self, rec):
        if '\t' not in rec[0] and '\n' not in rec[0]:
            k = self.key(rec[0], rec[3])
            self.items[k] = self.new[k] = rec

    def save(self):
        """Merges into the file as it is now (another run may have saved since), dropping deleted files. Another run may be
        reading or saving it this moment: tried for 2 seconds, then left (it only saves time, and never stops a run)."""
        if not self.new:
            return
        tmp = f'{self.path}.{os.getpid()}.tmp'
        for n in range(20):
            try:
                with C.only_one(self.path):   # (several systems are built at once: one after the other)
                    self._save(tmp)
                break
            except OSError:
                time.sleep(0.1)
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        self.new = {}

    def _save(self, tmp):
        was = os.stat(self.path).st_mtime_ns if os.path.exists(self.path) else 0
        items = self._load(must=True)
        items.update(self.new)
        keep = [p for p in items.values() if os.path.exists(p[0]) or not os.path.isdir(os.path.dirname(p[0]))]
        C.mkdir(os.path.dirname(self.path))
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            f.write(FP_HEADER + '\n')
            for p in sorted(keep, key=lambda p: (p[0].lower(), p[3])):
                f.write('\t'.join(p) + '\n')
        if was != (os.stat(self.path).st_mtime_ns if os.path.exists(self.path) else 0):
            raise OSError('saved by another run meanwhile')   # (merged again)
        os.replace(tmp, self.path)


FP = None   # the run's Fingerprints, set by run()


def gba_starts(data):
    """Checksums of how a GBA file starts, at every size a cartridge has: many old dumps have leftovers of another game behind the
    end of theirs, and are only known by what comes before it. 'P:<size>=<crc>,...' ('P:' when there is nothing to try)."""
    out, crc, at, n = [], 0, 0, len(data)
    size = 1 << 20
    while size < n:
        crc = zlib.crc32(memoryview(data)[at:size], crc)
        at = size
        # (another game starts further on: a cartridge with several)
        if not any(data[i + 4:i + 0xA0] == data[4:0xA0] and data[i:i + 0xC0] != data[:0xC0] for i in range(size, n, 1 << 20)):
            out.append(f'{size}={crc & 0xFFFFFFFF:08x}')
        size *= 2
    return 'P:' + ','.join(out)


def fingerprint(kind, data, inner):
    """[crc, length, probe crc, probe length, rom size] of a file's contents."""
    n = len(data)
    probe, rom = None, n
    if kind == 'nes' and n > 16 and data[:4] in (b'NES\x1a', b'FDS\x1a'):
        rom = n - 16
        probe = memoryview(data)[16:]
    elif kind == 'lynx' and n > 64 and data[:4] == b'LYNX':
        rom = n - 64
        probe = memoryview(data)[64:]
    elif kind == 'a7800' and n > 128 and data[1:10] == b'ATARI7800':
        rom = n - 128
        probe = memoryview(data)[128:]
    elif kind in ('snes', 'pce') and n % (1024 if kind == 'snes' else 8192) == 512:
        rom = n - 512
        probe = memoryview(data)[512:]
    elif kind == 'n64' and n >= 4096 and data[0] in (0x37, 0x40):
        probe = to_z64(data)   # 37 80 = .v64, 40 12 = .n64; No-Intro lists the .z64 order (80 37)
    elif kind == 'md' and (re.search(r'\.smd$', inner, I) or (n % 16384 == 512 and data[8] == 0xAA and data[9] == 0xBB)):
        probe = from_smd(data)
    if probe is None:
        return [crc_hex(data), str(n), '', '', str(rom)]
    return [crc_hex(data), str(n), crc_hex(probe), str(len(probe)), str(rom)]


class _ZipEntry:
    """One entry of a zip, read as a stream; closing it closes the zip too."""
    def __init__(self, path, index):
        self.z = zipfile.ZipFile(path)
        self.f = self.z.open(self.z.infolist()[index])

    def read(self, n):
        return self.f.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.f.close()
        self.z.close()


def fingerprint_3ds(open_data, size):
    """[crc, length, probe crc, probe length, rom size] and the header ('V:<product code>', ' (encrypted)' when it is) of a
    3DS game, read a piece at a time (they are up to 4 GB). The probe is the game padded back to its full cartridge
    size: a trimmed dump (its unused end cut off) has the checksum No-Intro lists once padded with 0xFF again."""
    crc, head = 0, b''
    with open_data() as f:
        while True:
            b = f.read(1 << 22)
            if not b:
                break
            if len(head) < 0x4200:
                head += b[:0x4200 - len(head)]
            crc = zlib.crc32(b, crc)
    out = [format(crc & 0xFFFFFFFF, '08x'), str(size), '', '', str(size)]
    hdr = ''
    if head[0x100:0x104] == b'NCSD' and len(head) >= 0x4200:
        unit = 0x200 << head[0x188 + 6] if len(head) > 0x18E else 0x200
        full = int.from_bytes(head[0x104:0x108], 'little') * unit
        if size < full <= (8 << 30):
            pad, left = b'\xff' * (1 << 20), full - size
            pcrc = crc
            while left:
                k = min(left, len(pad))
                pcrc = zlib.crc32(pad[:k], pcrc)
                left -= k
            out[2:4] = [format(pcrc & 0xFFFFFFFF, '08x'), str(full)]
        p0 = int.from_bytes(head[0x120:0x124], 'little') * unit
        n = head[p0:p0 + 0x200] if p0 + 0x200 <= len(head) else b''
        if n[0x100:0x104] == b'NCCH':
            hdr = 'V:' + header_text(n[0x150:0x160]) + ('' if n[0x18F] & 0x04 else ' (encrypted)')
    return out, hdr


def installable_3ds(open_data, size, name):
    """What a .cia or .cxi is, for the fingerprints: 'V:<product code>|<its own title>', 'V: (encrypted)', or 'X:<why it can't be used>'."""
    try:
        with open_data() as f:
            i = CIA.info(f, size, name)
        return f"V:{i['Code']}|{i['Title']}"
    except CIA.Encrypted:
        return 'V: (encrypted)'
    except CIA.CiaError as e:
        return f'X:{e}'


def rom_ext(system, ext, data):
    """The extension a ROM is stored with. Atari Jaguar: a whole cartridge image is .j64, also when it came as .jag or .rom, as some
    emulators list nothing else (one without its 8 KB header, or in a homebrew format, keeps its own)."""
    if system['Kind'] == 'jaguar' and ext in ('.jag', '.rom', '.bin') and data and (data[0x400:0x404] == b'\x04' * 4 or len(data) % (1 << 20) == 0):
        return '.j64'
    return ext


def header_text(b):
    return re.sub(r'\s+', ' ', ''.join(chr(x) if 32 <= x < 127 else ' ' for x in b)).strip()


def music_file(c):
    """True for the music of a NES or TurboGrafx-16 game on its own (an NSF or HES file), which some sets name like a game."""
    if c['Match'] or not re.search(r'\.(nes|pce|sgx)$', c.get('Inner', c['Source']), I):
        return False
    try:
        with (_ZipEntry(c['Source'], c['Entry']) if 'Entry' in c else open(c['Source'], 'rb')) as f:
            return f.read(4) in (b'HESM', b'NESM')
    except (OSError, ValueError, zipfile.BadZipFile):
        return False


def rom_header(kind, data):
    """'V:<internal title>' when the data carries the header of a real ROM of this kind, else ''.
    Tells a usable dump stored under a chip name (.u1, 'binary') from junk. (Game Boy, GBA: not checked.)"""
    n = len(data)
    if kind == 'snes':
        # the checksum and its complement, in the LoROM, HiROM or ExHiROM header (after a copier header, if any)
        for skip in ((0, 512) if n % 1024 == 512 else (0,)):
            for base in (0x7FC0, 0xFFC0, 0x40FFC0):
                o = skip + base
                if n >= o + 0x40:
                    cc, cs = struct.unpack_from('<HH', data, o + 0x1C)
                    if cc ^ cs == 0xFFFF:
                        return 'V:' + header_text(data[o:o + 21])
    elif kind == 'nes':
        if data[:4] == b'NES\x1a':
            return 'V:'
    elif kind == 'md':
        d = from_smd(data) if n > 512 and n % 16384 == 512 and data[8] == 0xAA and data[9] == 0xBB else data
        if len(d) >= 0x180 and d[0x100:0x104] == b'SEGA':
            return 'V:' + (header_text(d[0x150:0x180]) or header_text(d[0x120:0x150]))
    elif kind == 'n64':
        if n >= 0x40 and data[:4] in (b'\x80\x37\x12\x40', b'\x37\x80\x40\x12', b'\x40\x12\x37\x80'):
            z = data[:0x40] if data[0] == 0x80 else to_z64(data[:0x40])
            return 'V:' + header_text(z[0x20:0x34])
    return ''


def known_entries(path, size, ticks):
    """zip_entries, from the fingerprints when an earlier run saw this zip: thousands of them on a card take minutes to open."""
    rec = FP.get(path, size, ticks, 'zip') if FP else None
    if rec:
        try:
            return [tuple(e) for e in json.loads(rec[4])]
        except ValueError:
            pass
    out = zip_entries(path)
    if FP and 0 < len(out) <= 12:   # (of a big one the list isn't kept)
        FP.put([path, str(size), str(ticks), 'zip', json.dumps(out)] + [''] * (FP_FIELDS - 5))
    return out


GAME_EXT = re.compile(r'\.(nes|fds|unf|unif|sfc|smc|fig|swc|gb|gbc|gba|nds|dsi|3ds|cci|cia|z64|n64|v64|sms|gg|sg|md|gen|smd|32x|pce|sgx|a26|a52|a78|lnx|lyx|j64|ws|wsc|ngp|ngc|vb|vec|int|col|min)$', I)


def several_games(db, path):
    """Whether a .zip holds more than one game: two or more files with a game's extension, or that the databases know. (One game kept as
    its chips, each a file, is not that; nor is a game with its texts and pictures.)"""
    try:
        entries = known_entries(path, os.path.getsize(path), mtime_ticks(path) if FP else 0)
    except (OSError, zipfile.BadZipFile, ValueError, struct.error):
        return False   # (said where it is read)
    some = [e for e in entries if e[1] > 0 and not e[0].endswith('/') and not TEXT_EXT.match(ext_of(e[0]).lower())]
    return len(some) > 1 and sum(1 for n, size, crc in some if GAME_EXT.search(n) or find_match(db, crc, size)) > 1


def cart_candidate(system, db, path):
    """get_candidate for PICO-8 and TIC-80: told by what is in the file, whatever the list knows."""
    name, index, inner = leaf(path), None, None
    size = os.path.getsize(path)
    c = {'Source': path, 'Ext': ext_of(name).lower(), 'Size': size, 'Folder': os.path.dirname(path), 'Match': None, 'Crc': '', 'Kind': 'cart', 'Probe': None,
         'Encrypted': False, 'Installable': False, 'Unusable': '', 'RomHeader': False, 'Regions': [], 'Proto': False, 'Pirate': False, 'Unl': False, 'Rerelease': False}
    if c['Ext'] == '.zip':
        have = [x for x in K.inside(path) if K.kind_of(x[1]) == system['Name']]
        if not have:
            return None
        ticks = mtime_ticks(path) if FP else 0
        rec = FP.get(path, c['Size'], ticks, 'carts') if FP else None
        try:
            several = json.loads(rec[4]) if rec else K.in_zip(path)
        except (ValueError, OSError, RuntimeError, zipfile.BadZipFile):
            several = None
        if FP and not rec:
            FP.put([path, str(c['Size']), str(ticks), 'carts', json.dumps(several)] + [''] * (FP_FIELDS - 5))
        index, inner, size, _ = next(x for x in have if not several or x[0] == several[0])
        c['Several'] = bool(several)
        c.update(Inner=inner, Entry=index, EntryCount=len(have))
    elif K.kind_of(name) != system['Name']:
        return None   # (pictures and notes beside the games)
    cart = inner or name
    ticks = mtime_ticks(path) if FP else 0
    rec = FP.get(path, c['Size'], ticks, 'cart 2') if FP else None
    try:
        crc, seen = rec[4], json.loads(rec[5])
    except (TypeError, IndexError, ValueError):
        data = K.read(path, index)
        crc = crc_hex(data)
        try:
            seen = {k: v for k, v in K.look(data, cart).items() if k != 'P8'} if len(data) <= K.BIG else {'Why': 'far too big for such a game'}
        except (K.NotACart, IndexError, ValueError, zlib.error) as e:
            seen = {'Why': str(e) if isinstance(e, K.NotACart) else 'damaged'}
        if FP:
            FP.put([path, str(c['Size']), str(ticks), 'cart 2', crc, json.dumps(seen)] + [''] * (FP_FIELDS - 6))
            FP.count('read')
    else:
        FP.count('known')
    m = c['Match'] = find_match(db, crc, size)
    if m and system['Name'] == 'TIC80':
        seen.pop('Why', '')   # (the console takes more than the checks here do)
    title = m['Title'] if m else K.title_of(cart, seen) if 'Title' in seen else K.stem(cart)
    if c.get('Several') and not m:   # (the cart to start is often called start, or has a number: the name of the .zip says more)
        title = K.title_of(stem(path), seen)
    c.update(Crc=crc, RawSize=size, Why=seen.get('Why', ''), Needs=seen.get('Needs', []), Asks=seen.get('Needs', []) + seen.get('May', []) + seen.get('Includes', []), Includes=seen.get('Includes', []), Sure=not seen.get('Why'), Title=title,
             Good=dict(read_good_name('x', ''), Title=title), Revision=m['Revision'] if m else revision(name) or float((re.search(r'-(\d{1,2})$', K.stem(cart)) or [0, 0])[1]))
    if m:
        c.update(Group=m['Parent'], Proto=m['Proto'])
    else:
        # (two makers' games of one name are two games)
        key = C.to_key(title)
        parents = list(db['ByKey'].get(key, {}))
        c['Group'] = parents[0] if len(parents) == 1 else f"title|{key}|{C.to_key(seen.get('Author', ''))}"
    c['Rank'], c['Class'] = C.region_index([]), region_class([])
    return c


def get_candidate(system, db, path):
    if system['Kind'] == 'cart':
        return cart_candidate(system, db, path)
    name = leaf(path)
    ext = ext_of(name).lower()
    if not ext or TEXT_EXT.match(ext):
        return None   # no extension: LICENSE, README...
    size = os.path.getsize(path)
    c = {'Source': path, 'Ext': ext, 'Size': size, 'Folder': os.path.dirname(path), 'Match': None, 'Crc': ''}
    raw_crc, index, entry_size, rom_size = None, -1, 0, 0
    joined, order = None, None
    kind = c['Kind'] = system['Kind']
    ticks = mtime_ticks(path) if FP else 0
    fp = FP.get(path, size, ticks, kind) if FP else None
    rec = list(fp) if fp else [path, str(size), str(ticks), kind] + [''] * (FP_FIELDS - 4)
    learned = False
    if ext == '.zip':
        entries = known_entries(path, size, ticks)
        best = -1
        for i, (en, es, _) in enumerate(entries):
            if TEXT_EXT.match(ext_of(en).lower()) or en.endswith('/'):
                continue
            if best < 0 or es > entries[best][1]:
                best = i
        if best < 0:
            return None
        index, raw_crc, entry_size = best, entries[best][2], entries[best][1]
        c['Inner'] = entries[best][0]
        c['Entry'] = best
        c['EntryCount'] = sum(1 for e in entries if e[1] > 0)
        # MAME-style sets keep a cartridge as separate chip files: join them
        chips = [i for i, (en, es, _) in enumerate(entries)
                 if not re.search(r'[\\/]', en) and es >= 65536 and re.search(r'(\.u\d+|\bp\d\b)', en, I)
                 and not re.match(r'^\.(sfc|smc|fig|swc|bin|nes|gb|gbc|gba|md|smd|gen)$', ext_of(en), I)]
        if len(chips) > 1 and system['Kind'] == 'snes':
            order = sorted(chips, key=lambda i: sort_key(entries[i][0]))
            if rec[9]:
                jcrc, jlen = rec[9], int(rec[10])
            else:
                joined = join_entries(path, order)
                jcrc, jlen = crc_hex(joined), len(joined)
                rec[9:11] = [jcrc, str(jlen)]
                learned = True
            c['Join'] = ' '.join(str(i) for i in order)
            c['Crc'] = jcrc
            c['Match'] = find_match(db, jcrc, jlen)
            raw_crc, entry_size = jcrc, jlen
            if not c['Match']:
                index = -1
    elif ext in ('.7z', '.rar'):
        return None
    else:
        entry_size = size
    if raw_crc and 'Join' not in c:
        c['Match'] = find_match(db, raw_crc, entry_size)
        c['Crc'] = raw_crc

    if not c['Match']:
        # Headers and formats No-Intro leaves out: unpack and check without them (or use what an earlier run saw)
        installable = kind == '3ds' and CIA.FILE.search(c.get('Inner', name))
        if kind == '3ds' and (not rec[4] or installable and not rec[11]):
            if index >= 0:
                rec[4:9], rec[11] = fingerprint_3ds(lambda: _ZipEntry(path, index), entry_size)
            else:
                rec[4:9], rec[11] = fingerprint_3ds(lambda: open(path, 'rb'), size)
            if installable:
                rec[11] = installable_3ds((lambda: _ZipEntry(path, index)) if index >= 0 else (lambda: open(path, 'rb')), entry_size, c.get('Inner', name))
            learned = True
            if FP:
                FP.count('read')
        elif not rec[4] or kind == 'nes' and not rec[6] and int(rec[5]) % FD.SIDE == 16 or system['Name'] == 'GBA' and not rec[11] and not find_match(db, rec[4], int(rec[5])):
            if order is not None:
                data = joined if joined is not None else join_entries(path, order)
            elif index >= 0:
                data = read_entry(path, index)
            else:
                with open(path, 'rb') as f:
                    data = f.read()
            rec[4:9] = fingerprint(kind, data, c.get('Inner', name))
            rec[11] = gba_starts(data) if system['Name'] == 'GBA' else rom_header(kind, data)
            learned = True
            if FP:
                FP.count('read')
        elif FP:
            FP.count('known')
        crc, n, pcrc, plen, rsize = rec[4:9]
        if not raw_crc:
            c['Crc'] = crc
            c['Match'] = find_match(db, crc, int(n))
        if not c['Match']:
            if pcrc:
                c['Match'] = find_match(db, pcrc, int(plen))
            if rec[11].startswith('P:') and not c['Match']:
                c['Match'] = next((m for m in (find_match(db, x.partition('=')[2], int(x.partition('=')[0])) for x in rec[11][2:].split(',') if x) if m), None)
                c['Long'] = bool(c['Match'])
            rom_size = int(rsize)
    if learned and FP:
        FP.put(rec)
    kin = None
    lha = re.search(r'\.lha$', c.get('Inner', name), I)
    if kind == 'whdload' and not c['Match'] and (lha or not FLOPPY.search(c.get('Inner', name)) and not NOT_A_ROM.match(ext_of(c.get('Inner', name)))):
        with (_ZipEntry(path, index) if index >= 0 else open(path, 'rb')) as f:
            start = f.read(32)
        whole = W.is_lha(start)
        c['NotLha'], c['Floppy'] = not whole, not whole and W.is_floppy(start, entry_size)
        if whole and lha:   # (another version of the installer than the list has)
            c['Match'], kin = W.by_file(db, c.get('Inner', name))
            c['Match'] = c['Match'] or db['ByName'].get(stem(c.get('Inner', name)))
    c['Disk'] = kind == 'nes' and bool(FD.FILE.search(c.get('Inner', name)))
    c['RawSize'] = entry_size if raw_crc else int(rec[5] or size)
    c['Probe'] = (rec[6], int(rec[7])) if rec[6] else None
    c['Encrypted'] = kind == '3ds' and rec[11].endswith('(encrypted)')
    c['Installable'] = kind == '3ds' and not c['Match'] and bool(CIA.FILE.search(c.get('Inner', name)))
    c['Unusable'] = rec[11][2:] if c['Installable'] and rec[11].startswith('X:') else ''

    # A dump under a chip name (.u1, 'binary') that has a real ROM header: named from another version in the
    # same zip that No-Intro knows, else from its header title (the No-Intro spelling when there is one)
    # (files named in your exceptions list keep their names and place as they are; joined chip sets are
    # left out: their extra chips can be a co-processor's program, which no emulator reads appended)
    c['RomHeader'] = kind != '3ds' and not c['Match'] and 'Join' not in c and not ZIP_EXT.search(c.get('Inner', name)) and rec[11].startswith('V:')
    chip = c['RomHeader'] and not C.keep_title(stem(path))
    sibling = None
    if chip and ext == '.zip':
        for i, (en, es, ecrc) in enumerate(entries):
            if i != c['Entry'] and es > 0 and not en.endswith('/') and not TEXT_EXT.match(ext_of(en).lower()):
                sibling = find_match(db, ecrc, es)
                if sibling:
                    break
    htitle = rec[11][2:] if chip else ''
    label = stem(name)
    if sibling:
        label = sibling['Title']
    elif kin and not c['Match']:   # (an edition the list doesn't have, of a game it has)
        label = kin['Title'] + ''.join(f' ({t})' for t in stem(c.get('Inner', name)).split('_')[2:] if not t.isdigit())
    elif kind == 'whdload' and not c['Match']:
        label = split_camel(re.sub(r'_v\d.*$', '', stem(c.get('Inner', name)))) if '_v' in stem(c.get('Inner', name)) else label
    elif chip and sum(ch.isalpha() for ch in htitle) >= 3 and not re.search(r'\s', label):
        ps = list(db['ByKey'].get(C.to_key(htitle), {}))
        label = re.sub(r'\s*\(.*$', '', ps[0].split('|', 1)[1]) if len(ps) == 1 else title_case(htitle.lower())
    elif not re.search(r'\s', label) and 'Inner' in c and re.search(r'\s', stem(c['Inner'])):
        label = title_case(stem(c['Inner']))
        # "(usa)" in these lower-case names is the GoodTools (U)
        label = re.sub(r'\((Usa|Jpn|Eur)\)', lambda m: '(' + m.group(1)[0].upper() + ')', label, flags=I)
    if c['Installable'] and '|' in rec[11] and CIA.needs_title(stem(c.get('Inner', name))) and (label == stem(name) and CIA.needs_title(label) or 'Inner' in c and CIA.needs_title(stem(name))):
        label = rec[11].split('|', 1)[1] or label   # (a file named after a number: by the title in the game itself)
    if not c['Match']:
        label = ST.no_number(label, db['ByKey'])
        c['Homebrew'] = ST.homebrew(stem(name), system['Name'])
    good = read_good_name(label, os.path.dirname(path))
    c['Good'] = good
    m = c['Match']
    if m:
        c.update(Title=m['Title'], Regions=m['Regions'], Proto=m['Proto'], Pirate=m['Pirate'], Unl=m['Unl'] or good['Unl'],
                 Revision=m['Revision'], Group=m['Parent'], Rerelease=m['Rerelease'])
        # No-Intro files unlicensed knock-offs under the game they copy. Under their own title they are games of their own.
        if (m['Unl'] or m['Pirate']) and C.to_key(m['Title']) != m['ParentKey']:
            c['Group'] = f"own|{m['Name']}"
    else:
        c.update(Title=good['Title'], Regions=good['Regions'], Proto=good['Proto'], Pirate=good['Pirate'], Unl=good['Unl'],
                 Revision=revision(name), Rerelease=False)
        key = C.to_key(good['Title'])
        parents = FD.ours(db['ByKey'].get(key, {}), c['Disk'])   # (a disk is no version of the cartridge)
        if len(parents) > 1:
            # Several games share this title: prefer licensed (or unlicensed, to match the file), then USA/World
            narrow = [p for p in parents if p in db['Sizes'] and rom_size in db['Sizes'][p]]
            if narrow:
                parents = narrow
            narrow = [p for p in parents if bool(re.search(r'\((Unl|Aftermarket)\)', p, I)) == bool(good['Unl'])]
            if narrow:
                parents = narrow
            usa = [p for p in parents if re.search(r'\((USA|World)[,)]', p, I)]
            if usa:
                parents = [usa[0]]
        c['Group'] = parents[0] if len(parents) == 1 else f"title|{'fds|' if c['Disk'] else ''}{key}"
    if sibling:
        c['Group'] = sibling['Parent']   # another version of the game the zip's other file is
    c['Rank'] = C.region_index(c['Regions'])
    c['Class'] = region_class(c['Regions'])
    return c


# ------------------------------------------------------------------ choosing
def is_homebrew(c):
    """An (Aftermarket) or WonderWitch No-Intro entry, a file it doesn't know whose name says so (strays.homebrew), or one from get-free-homebrew."""
    return bool(not c['Match'] and (c['Good']['PD'] or c.get('Homebrew')) or (c['Match'] and re.search(r'\((Aftermarket|WonderWitch)\)', c['Match']['Name'], I)) or C.under(c['Source'], C.HOMEBREW_ROOT) and not C.same_path(c['Source'], C.HOMEBREW_ROOT))


# where a game without a language in its No-Intro name is in English
ENGLISH_REGIONS = re.compile(r'^(USA|World|Canada|Europe|United Kingdom|Australia|New Zealand|Ireland|Asia|Unknown)$', I)


def in_english(c):
    """By its No-Intro name; True when that doesn't tell."""
    langs = re.search(r'\(((?:[A-Z][a-z](?:-[A-Z][a-z]+)?[,+])*[A-Z][a-z](?:-[A-Z][a-z]+)?)\)', c['Match']['Name']) if c['Match'] else None
    if langs:
        return 'En' in re.split(r'[,+-]', langs.group(1))
    return not c['Match'] or not c['Regions'] or any(ENGLISH_REGIONS.match(r) for r in c['Regions'])


def score(c):
    """Lower is better. Region first; then quality."""
    g = c['Good']
    s = c['Rank'] * 1000
    # a file No-Intro doesn't know that GoodTools marks as hacked, pirated, trained or bad ("(JUE) [h1]") loses to
    # any clean version, whatever its region: the region in its name is often the hack's own claim
    if not c['Match'] and (g['Patched'] or g['Pirate'] or g['Trained'] or g['Bad'] or g['Overdump']): s += 100000
    if c['Pirate']: s += 100000   # and a bootleg No-Intro lists as "(Pirate)"
    if c['Pirate'] or g['Pirate']: s += 300
    if g['Trained']: s += 300
    if g['Patched']: s += 500
    if c['Rerelease']: s += 100
    # none of your regions, or somewhere in Europe: the one in English, when there is one
    if (c['Rank'] >= len(C.O.region_order) or C.O.region_order[int(c['Rank'])] == 'Europe') and not in_english(c): s += 200
    if not c['Match']: s += 50
    if g['Alt']: s += 20
    if c.get('Long'): s += 15   # (the same game without leftovers behind its end is the better file)
    if not g['Verified'] and not c['Match']: s += 10
    s -= min(c['Revision'], 9)
    if c['Ext'] != '.zip': s += 1   # same ROM in both NES folders
    # Atari 7800: a headered .a78 beats a headerless copy of the same game; every 7800 emulator reads .a78, while
    # some (Onion's, an older Pocket core) list nothing else. It outweighs a revision, not an (Alt) or unknown dump.
    if c.get('Kind') == 'a7800' and ext_of(c.get('Inner') or c['Source']).lower() != '.a78': s += 10
    if c.get('Kind') == 'jaguar' and ext_of(c.get('Inner') or c['Source']).lower() != '.j64': s += 10   # (some emulators list only .j64)
    if c.get('Kind') == 'whdload' and c['Match']: s += W.edition(c['Match']['Name'])
    return s


def region_tag(c):
    """The region shown in a game's name: none for your first region choice."""
    regions = c['Regions']
    if regions and C.region_token(regions, C.O.region_order[0]):
        return ''
    cls = c['Class']
    if cls == 'USA':
        return 'USA' if regions else ''
    if cls == 'Japan':
        return 'Japan'
    if cls == 'Europe':
        r = [x for x in regions if C._PAL_RE.match(x)]
        return 'Europe' if any(x.lower() == 'europe' for x in r) else r[0]
    return ', '.join(regions) if regions else ''


def pd_key(title):
    """'Krunch V1.0 by Frank Caputo' -> 'krunch'; versions of one PD game are one game."""
    return C.to_key(re.sub(r'\s+V(\d|\.|x).*$', '', re.sub(r'\s+by\s+.*$', '', title, flags=I), flags=I))


def pd_version(title):
    m = re.search(r'\bV\.(\d+)', title, I)
    if m:
        return float('0.' + m.group(1))
    m = re.search(r'\bV(\d+(?:\.\d+)?)', title, I)
    if m:
        return float(m.group(1))
    if re.search(r'\bV\.?x', title, I):
        return -1.0
    return 0.0


def trans_version(text):
    t = re.sub(r'^[^\d]*([\d.]+).*$', r'\1', text, flags=re.S)
    t = re.sub(r'[^\d.]', '', t)
    t = re.sub(r'^(\d+\.\d+).*$', r'\1', t)
    try:
        return float('0' + t)
    except ValueError:
        return 0.0


# ------------------------------------------------------------------ the run
UNKNOWN = 'not in the game database (to add it anyway, put it in a folder named after its system)'


class CantUnpack(RuntimeError):
    pass


class Run:
    def __init__(self, a):
        self.a = a
        self.mode = a.mode.lower()
        self.staging = C.WORK_ROOT
        # a quick add unpacks into a folder of its own, so it never touches another run's files
        if a.quick_add:
            self.staging = os.path.join(C.WORK_ROOT, f'quick-add-{os.getpid()}')
        self.report_dir = a.report_dir or C.REPORT_DIR
        self.loose_marker = os.path.join(C.ACQUIRED_ROOT, '*')
        self.stray_marker = os.path.join(C.ACQUIRED_ROOT, '**')
        self.add_roots = []
        self.seven = None
        self.unpacked = set()   # the folders this run unpacked to (removed after a copy or add)
        self.per_game_of = {}   # a per-game unpack folder -> the archive it came from (for --add-source)

    # A folder of ROMs for a source: the folder itself, or an archive unpacked once
    def source_folder(self, src, per_game=False):
        if os.path.isdir(src):
            return src
        if not self.seven:
            self.seven = C.seven_zip()
            if not self.seven:
                raise RuntimeError(f'7-Zip (7z) is needed to unpack {src}. Install it (p7zip-full or 7zip) and run this again.')
        name = re.sub(r'\.part\d+$', '', stem(src), flags=I)
        ident = hashlib.md5(src.lower().encode('utf-8')).hexdigest()[:8]
        if per_game:
            # one game's .7z/.rar inside a source folder: its own folder, told apart by path
            dest = os.path.join(self.staging, 'per-game', ident)
            self.per_game_of[os.path.normcase(dest)] = src
            self.unpacked.add(os.path.join(self.staging, 'per-game'))
        else:
            # named after the archive, and told apart by its path: two sets may both be called ROMs.rar / ROMS.7z
            dest = os.path.join(self.staging, f'{name}-{ident[:6]}')
            self.unpacked.add(dest)
        # Unpacked folders are kept for the next run. .done records the archive's size and date and how many
        # files came out; if any of that no longer matches (a new archive, files gone), it is unpacked again.
        marker = os.path.join(dest, '.done')
        stamp = f'{os.path.getsize(src)} {mtime_ticks(src)}'
        try:
            with open(marker, encoding='utf-8') as f:
                ok = f.read().split() == f'{stamp} {self.count_files(dest)}'.split()
        except OSError:
            ok = False
        if not ok:
            if not per_game:
                say(f'  Unpacking {src} (this can take a while)')
            if os.path.isdir(dest):
                shutil.rmtree(dest, ignore_errors=True)
            if not SL.unpack(self.seven, src, dest):
                shutil.rmtree(dest, ignore_errors=True)
                why = C.archive_trouble(src)
                raise CantUnpack(f'7-Zip could not unpack {src}' + (f' ({why})' if why else ''))
            with open(marker, 'w', encoding='utf-8') as f:
                f.write(f'{stamp} {self.count_files(dest)}')
        return dest

    def taken_apart(self, path, pack):
        """The files of an archive that was in another one: for cold storage they come from that one."""
        folder = self.source_folder(path, per_game=True)
        self.per_game_of[os.path.normcase(folder)] = pack
        return self.walk(folder)

    @staticmethod
    def count_files(folder):
        """Files under an unpacked folder, not counting its .done marker."""
        n = 0
        for d, _, files in os.walk(folder):
            n += sum(1 for f in files if not (f == '.done' and d == folder))
        return n

    @staticmethod
    def walk(folder):
        """Every file under a folder, in the order PowerShell's Get-ChildItem -Recurse gives them."""
        out = []
        for d, dirs, files in os.walk(folder):
            dirs.sort(key=str.upper)
            out += [os.path.join(d, f) for f in sorted(files, key=str.upper)]
        return out

    def copy_kept(self, r, system):
        """Copies one kept game to its place in the curated folder."""
        C.mkdir(os.path.dirname(r['Output']))
        out_stem = stem(r['Output'])
        if system['Kind'] == 'cart':
            self.copy_cart(r)
            return
        if system.get('NoZip'):
            # kept unzipped (3DS): out of its zip a piece at a time, or copied
            if os.path.exists(r['Output']):
                raise FileExistsError(r['Output'])
            inner = entry_name(r['Source'], int(r['Entry'])) if str(r['Entry']) != '' else r['Source']
            if CIA.FILE.search(inner):   # an installable game: made into a .3ds
                tmp, zipped = r['Output'] + '.part', str(r['Entry']) != ''
                with (_ZipEntry(r['Source'], int(r['Entry'])) if zipped else open(r['Source'], 'rb')) as fi, open(tmp, 'wb') as fo:
                    n = fi.z.infolist()[int(r['Entry'])].file_size if zipped else os.path.getsize(r['Source'])
                    CIA.convert(fi, n, inner, fo, SL.Slow('Converting', n, name=out_stem).add)
                os.replace(tmp, r['Output'])
            elif str(r['Entry']) != '':
                tmp = r['Output'] + '.part'
                with zipfile.ZipFile(r['Source']) as z, z.open(z.infolist()[int(r['Entry'])]) as fi, open(tmp, 'wb') as fo:
                    SL.pour(fi, fo, z.infolist()[int(r['Entry'])].file_size, name=out_stem)
                os.replace(tmp, r['Output'])
            else:
                SL.copy(r['Source'], r['Output'], True)
            return
        if r['Join']:
            data = join_entries(r['Source'], [int(x) for x in r['Join'].split(' ')])
            write_zip(r['Output'], out_stem + '.sfc', data)
        elif str(r['Entry']) != '':
            # A zip holding other versions or chip-named files: keep only the game, as <name>.sfc etc.
            inner = entry_name(r['Source'], int(r['Entry']))
            ext = ext_of(inner).lower()
            if not ZIP_EXT.search(ext):
                ext = system.get('Ext') or DEFAULT_EXT[system['Kind']]
            data = read_entry(r['Source'], int(r['Entry']))
            write_zip(r['Output'], out_stem + rom_ext(system, ext, data), data)
        elif r['Output'].endswith('.zip') and ZIP_EXT.search(r['Source']):
            with open(r['Source'], 'rb') as f:
                data = f.read()
            write_zip(r['Output'], out_stem + rom_ext(system, ext_of(r['Source']).lower(), data), data)
        elif r['Output'].endswith('.zip') and not re.search(r'\.(zip|7z|rar)$', r['Source'], I):
            # a whole game under a chip name: zipped as <name>.sfc etc.
            with open(r['Source'], 'rb') as f:
                write_zip(r['Output'], out_stem + (system.get('Ext') or DEFAULT_EXT[system['Kind']]), f.read())
        else:
            if os.path.exists(r['Output']):
                raise FileExistsError(r['Output'])
            SL.copy(r['Source'], r['Output'], True)

    def carts_together(self, cands):
        """Which PICO-8 carts are parts of a game: {a part's file: the one to start}. The one to start gets Several, and Lacks: what isn't there."""
        folders, out = {}, {}
        for c in cands:
            if 'Entry' not in c and not c['Why']:
                folders.setdefault(c['Folder'], {})[leaf(c['Source'])] = c
        for folder, some in folders.items():
            if not any(c['Asks'] for c in some.values()):
                continue
            b = K.Beside(next(iter(some.values()))['Source'])
            asks = {n: [x for need in c['Asks'] for x in b.find(need.partition(':')[0])] for n, c in some.items()}
            parts = K.parts_in(asks)
            out.update({some[n]['Source']: some[m]['Source'] for n, m in parts.items()})
        for c in cands:
            if c['Source'] in out or c['Why'] or not c['Asks'] and not c.get('Several'):
                continue
            try:
                files, c['Lacks'] = K.whole(c['Source'], c.get('Entry'))
            except (OSError, ValueError, IndexError, zlib.error, zipfile.BadZipFile) as e:
                c['Why'] = f'damaged ({e})'
                continue
            several, c['Several'] = c.get('Several'), len(files) > 1
            if not c['Several'] or several or c['Match']:
                continue
            pack = next((p for d, p in self.per_game_of.items() if C.under(c['Source'], d)), None)
            if pack and all(x['Source'] == c['Source'] or out.get(x['Source']) == c['Source'] for x in cands if self.per_game_of and any(p == pack and C.under(x['Source'], d) for d, p in self.per_game_of.items())):
                name = re.sub(r'[ _-]+v?\d+(\.\d+)+$|[ _-]+v\d+$', '', stem(pack), flags=I)   # (all there is in an archive: its name says more, without the version)
            elif re.fullmatch(r'(start|main|title|menu|intro|boot|game|index|cart|\D*[_\- ]?0*[01])', K.stem(c['Source']), I):
                name = os.path.basename(c['Folder'])   # (in a folder of its own: that has the name of the game, unless it is the system's)
            else:
                continue
            if C.to_key(name) not in ('pico8', 'pico', 'carts', 'games', 'roms'):
                c['Title'] = K.title_of(name, {'Title': ''})
                c['Good'] = dict(c['Good'], Title=c['Title'])
                c['Group'] = f"title|{C.to_key(c['Title'])}|"
        return out

    @staticmethod
    def copy_cart(r):
        """A PICO-8 or TIC-80 game: a cart that is a picture becomes a plain .p8, and the picture its cover art."""
        if os.path.exists(r['Output']):
            raise FileExistsError(r['Output'])
        index = int(r['Entry']) if str(r['Entry']) != '' else None
        data, name = K.read(r['Source'], index), entry_name(r['Source'], index) if index is not None else leaf(r['Source'])
        if K.kind_of(name) == 'TIC80':
            files = [(name, data)]
        else:
            files = K.whole(r['Source'], index)[0]
        if r['Output'].lower().endswith('.zip'):
            K.write_whole(r['Output'] + '.part', files)
        else:
            with open(r['Output'] + '.part', 'wb') as f:
                f.write(files[0][1])
        os.replace(r['Output'] + '.part', r['Output'])
        art = os.path.join(os.path.dirname(r['Output']), 'Cover Art', stem(r['Output']) + '.png')
        try:
            picture = None if os.path.exists(art) else K.picture_for(r['Source'], data)
            if picture:
                C.mkdir(os.path.dirname(art))
                with open(art + '.part', 'wb') as f:
                    f.write(picture)
                os.replace(art + '.part', art)
        except OSError as e:
            warn(f'{leaf(art)}: the cover art could not be saved ({e})')

    def system(self, system):
        a = self.a
        out_dir = system['Out']
        C.box(system['Name'])
        wanted = []
        acq_folders = C.acquired_folders(system['Folder'])
        acq_folder = ', '.join(acq_folders) or C.acquired_where()
        if self.mode == 'add':
            wanted = C.acquired_names(os.path.join(out_dir, '_missing games.csv'))
            has_acq = C.has_acquired_files(system['Folder'], loose=a.quick_add or C.adding_acquired())   # (a build never reads loose files)
            if not wanted and not self.add_roots and not has_acq and not a.delete_left_out and not (a.list_found and not a.quick_add):
                say(f'  No games you got to add: none marked, nothing in {acq_folder}')
                return
            if a.quick_add:
                say(f'  Looking only in {C.acquired_where()} (not in the folders you build from)')
            if wanted:
                say(f'  {len(wanted)} marked to add; searching the folders you build from')
            if self.add_roots:
                say(f"  Adding what is in: {', '.join(a.add_source)}")
        db = read_dats(system['Dats'], C.extra_dat_files(system['Name']))
        # files from the acquired folder: its games are added without an X (loose ones only when identified)
        from_acq, from_loose = set(), set()
        files, closed = [], []
        # (Game Boy Color games in a Game Boy folder, and the other way round)
        not_mine, elsewhere = C.acquired_strays(system['Folder'])
        packs = {os.path.normcase(p) for p in C.opened_packs()}   # (archives with archives in them: packs.py)
        just = C.just_these() is not None and self.mode == 'add'
        mixed = {os.path.normcase(p) for p in C.acquired_strays().get('+', ())} if system['Name'] in ('GB', 'GBC') else ()
        got_folder = any(C.same_path(s, f) for s in system['Sources'] if s != self.loose_marker for f in acq_folders)
        for src in list(system['Sources']) + ([self.stray_marker] if elsewhere and got_folder else []):
            loose, stray = src == self.loose_marker, src == self.stray_marker
            if loose:
                lst = C.loose_acquired(system['Folder'])
            elif stray:
                lst = elsewhere
                say(f"  {C.many(len(lst), 'game')} for it in the folders of {'Game Boy' if system['Folder'] == 'Game Boy Color' else 'Game Boy Color'}")
            elif os.path.exists(src):
                lst = self.walk(self.source_folder(src)) if (os.path.isdir(src) or re.search(r'\.(7z|rar|zip)$', src, I)) else [src]
            else:
                continue
            in_got = not loose and not stray and any(C.same_path(src, f) for f in acq_folders)
            if in_got and not_mine:
                lst = [f for f in lst if os.path.normcase(f) not in not_mine]
            is_acq = (stray or in_got) and self.mode == 'add'
            if packs:
                lst = [f for f in lst if os.path.normcase(f) not in packs]
            for f in lst:
                # one archive per game (common for N64 sets): unpack each once; skip later parts of split RARs
                if re.search(r'\.(7z|rar)$', f, I) or system['Kind'] == 'cart' and f.lower().endswith('.zip') and zipfile.is_zipfile(f) and len(K.inside(f)) > 1 \
                        or (in_got or loose or stray) and system['Kind'] != 'cart' and f.lower().endswith('.zip') and several_games(db, f) and C.seven_zip():
                    m = re.search(r'\.part0*(\d+)\.rar$', leaf(f), I)
                    if m and int(m.group(1)) != 1:
                        continue
                    why = C.archive_trouble(f)
                    try:
                        got = [] if why else self.walk(self.source_folder(f, per_game=True))
                        if in_got or loose or stray:   # (a .zip in it with more than one game is taken apart too)
                            got = [y for x in got for y in (self.taken_apart(x, f) if x.lower().endswith('.zip') and system['Kind'] != 'cart' and several_games(db, x) else [x])]
                    except CantUnpack:   # (the other games go on without it, unless the drive is full: then it isn't the archive)
                        C.mkdir(self.staging)
                        if shutil.disk_usage(self.staging).free < 256 << 20:
                            raise
                        why = C.CANT_OPEN + 'see what 7-Zip said'
                    if why:
                        say(f'  {leaf(f)}: {why}')
                        RO.look(f'{leaf(f)}: {why}')
                        closed.append((f, why))
                        continue
                    if os.path.normcase(f) in mixed:
                        from .acquired import gb_side
                        got = [g for g in got if gb_side(g) in (None, system['Name'])]
                else:
                    got = [f]
                for g in got:
                    if is_acq or loose and just:   # (moved there by Watcho, who looked at them: as in the system's folder)
                        from_acq.add(os.path.normcase(g))
                    elif loose:
                        from_loose.add(os.path.normcase(g))
                files += got
        say(f"  {RO.count(len(files), 'file')}".replace(',', ''))
        report, cands = [], []

        def row(c, action, reason='', output='', entry='', join=''):
            return {'Join': join, 'Action': action, 'Reason': reason, 'Source': c['Source'] if isinstance(c, dict) else c, 'Output': output,
                    'NoIntro': c['Match']['Name'] if isinstance(c, dict) and c['Match'] else '',
                    'Region': ', '.join(c['Regions']) if isinstance(c, dict) else '', 'Entry': entry}

        report += [row(f, 'dropped', why) for f, why in closed]

        def identify(f):
            try:
                return f, get_candidate(system, db, f), None
            except Exception as e:
                return f, None, e

        # a few files at a time (Nintendo DS games are read whole, so fewer of those); results come back in order
        heavy = system['Kind'] == 'nds'
        tick = time.monotonic()
        for n, (f, c, err) in enumerate(C.pmap(identify, files, C.readers(files, heavy)), 1):
            # a count every 100 files or 3 seconds, so a window showing progress never looks stuck
            if n % 100 == 0 or time.monotonic() - tick >= 3:
                say(f'  Identified {n} of {len(files)}')
                tick = time.monotonic()
            if err:
                why = C.not_opened(f) if isinstance(err, zipfile.BadZipFile) else f'unreadable: {err}'
                if why.startswith(C.CANT_OPEN):
                    say(f'  {leaf(f)}: {why}')
                    RO.look(f'{leaf(f)}: {why}')
                report.append(row(f, 'dropped', why))
                continue
            if c:
                cands.append(c)
            elif f.lower().endswith('.zip') and not zipfile.is_zipfile(f):
                why = C.not_opened(f)
                say(f'  {leaf(f)}: {why}')
                RO.look(f'{leaf(f)}: {why}')
                report.append(row(f, 'dropped', why))
        if FP:
            if FP.known or FP.read:
                say(f'  {FP.known} files known from earlier runs, {FP.read} read')
            FP.known = FP.read = 0
            FP.save()

        self.more = {}   # (a better version's id -> the other copies of that game that go too)
        dropped, self.picks = set(), {}   # (picks: a kept row's id -> what it was made from, for --swap-better)

        def drop(c, why):
            dropped.add(c['Source'])
            report.append(row(c, 'dropped', why))

        # Files that are not ROMs; alternates and pirate copies whose GoodTools title is spelled differently from
        # No-Intro's (they join the game a matched copy of the same title belongs to); public domain demos and tools,
        # and versions of one PD game. (32X games never join a Mega Drive game of the same name, and the other way round.)
        def alias_key(c):
            inner = c.get('Inner', c['Source'])
            return ('32x|' if re.search(r'\.32x$', inner, I) else '') + C.to_key(C.format_title(c['Good']['Title']))
        alias, programs = {}, set()
        for c in cands:
            if c['Match']:
                alias.setdefault(alias_key(c), c['Group'])
                if re.search(r'\(Program\)', c['Match']['Name'], I):
                    programs.add(alias_key(c))
        enc_db = read_dats(system['Encrypted']) if system.get('Encrypted') else None
        kept_cands = []
        parts = self.carts_together(cands) if system['Kind'] == 'cart' else {}
        for c in cands:
            inner = c.get('Inner', c['Source'])
            g = c['Good']
            if system['Kind'] == 'cart':
                if c['Why']:
                    drop(c, c['Why'])
                elif c['Source'] in parts:
                    drop(c, f"part of a game of several carts: {leaf(parts[c['Source']])}")
                elif c.get('Lacks'):
                    drop(c, f"it needs {', '.join(c['Lacks'][:3])}{' and more' if len(c['Lacks']) > 3 else ''}, which {'is' if len(c['Lacks']) == 1 else 'are'} not beside it: get all files of this game together")
                else:
                    kept_cands.append(c)
                continue
            if system['Kind'] == '3ds' and not c['Match']:
                enc = find_match(enc_db, c['Crc'], c['RawSize']) if enc_db and c['Crc'] else None
                if not enc and enc_db and c.get('Probe'):
                    enc = find_match(enc_db, *c['Probe'])
                if enc or c.get('Encrypted'):
                    drop(c, f"encrypted{' dump of ' + enc['Name'] if enc else ' 3DS game'}: decrypt it first (no emulator plays "
                            'encrypted 3DS games; GodMode9 on a 3DS can decrypt it)')
                    continue
                if c.get('Unusable'):
                    drop(c, c['Unusable'])
                    continue
            if system['Kind'] == 'whdload' and not c['Match'] and (FLOPPY.search(inner) or c.get('Floppy')):
                drop(c, NO_FLOPPIES)
                continue
            if c.get('NotLha'):
                drop(c, 'not an .lha archive (damaged, or another kind of file)')
                continue
            if not c['Match'] and NOT_A_ROM.match(ext_of(inner)):
                drop(c, 'not a ROM file')
                continue
            # (kept anyway: a chip dump with a real ROM header, and a file named in your exceptions list)
            if not c['Match'] and not ZIP_EXT.search(inner) and not c.get('RomHeader') and not c.get('Installable') and not C.keep_title(stem(c['Source'])):
                drop(c, 'not a ROM file')
                continue
            if (c['Match'] and c['Match']['Name'].startswith('[BIOS]')) or (not c['Match'] and re.match(
                    r'^(\[BIOS\]|(Super )?CD-ROM2? System|Games Express CD Card|Arcade Card|syscard ?\d)', g['Title'], I)):
                drop(c, 'BIOS, not a game')
                continue
            if music_file(c):
                drop(c, 'not a game (only the music of one)')
                continue
            # (an unmatched dump with the title of a matched program, e.g. an older Game Genie, is one too)
            if (re.search(r'\(Program\)', c['Match']['Name'], I) if c['Match'] else bool(c.get('Good')) and alias_key(c) in programs) \
                    and not C.keep_title(stem(c['Source'])):
                drop(c, 'not a game (a program: cheat cartridge, utility or test)')
                continue
            if not c['Match'] and CHIP_PIECE.search(stem(inner)):
                drop(c, 'one chip of a cartridge dumped in pieces, not playable on its own')
                continue
            if not c['Match'] and system.get('DropDemos') and re.search(r'\bdemo\b', re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', stem(inner)), I):
                drop(c, 'not a game (a demo)')
                continue
            if not c['Match'] and ST.no_game(stem(c['Source'])) and C.to_key(g['Title']) not in db['ByKey'] and not C.keep_title(stem(c['Source'])):
                drop(c, 'not a game (a demo, picture or test)')
                continue
            if not c['Match'] and g['PD']:
                # the title, and the whole name without its (tags) and [flags]: "Airman (Megaman2) Sound Demo" is a demo, "Pong (MML Hack)" a game
                if PD_NOT_A_GAME.search(g['Title']) or PD_NOT_A_GAME.search(re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', stem(inner))):
                    drop(c, 'not a game (public domain demo, test or tool)')
                    continue
                c['Group'] = 'pd|' + pd_key(g['Title'])
                c['PdVersion'] = pd_version(g['Title'])
            elif not c['Match'] and str(c['Group']).lower().startswith('title|'):
                k = alias_key(c)
                if k in alias:
                    c['Group'] = alias[k]
            kept_cands.append(c)
        cands = kept_cands

        # Same ROM data twice (e.g. in both NES folders): keep one (a copy outside a NonGood set first: the NonGood
        # one may be left out as unverified)
        seen, unique = {}, []
        for c in sorted(cands, key=lambda c: (bool(NONGOOD.search(c['Source'])), score(c), ordinal_key(c['Source']))):
            ident = ('m:' + c['Match']['Name'] if c['Match'] else 'c:' + c['Crc']).lower()
            if ident in seen:
                drop(c, f'identical copy of {leaf(seen[ident])}')
                continue
            seen[ident] = c['Source']
            unique.append(c)

        groups = {}
        for c in unique:
            groups.setdefault(str(c['Group']).lower(), []).append(c)
        plan = []
        for members in groups.values():
            # (a loose file the databases don't know isn't added by itself, so it never takes the place of a version that can be)
            shy = [c for c in members if os.path.normcase(c['Source']) in from_loose and not c['Match'] and not c.get('Sure')] if from_loose else []
            if len(shy) < len(members):
                members = [c for c in members if not any(c is s for s in shy)]
            else:
                shy = []
            hacks, trans, retail, protos = [], [], [], []
            for c in members:
                g = c['Good']
                if not c['Match'] and (g['Bad'] or g['Overdump']):
                    drop(c, 'bad dump' if g['Bad'] else 'overdump')
                    continue
                if not c['Match'] and NONGOOD.search(c['Source']):
                    # GoodTools' NonGood sets are the files it could not identify: unlabelled hacks, translations,
                    # pirate carts and bad dumps. Only those No-Intro knows by checksum are kept.
                    drop(c, 'unverified: in a NonGood set, and not in No-Intro')
                    continue
                spare = C.keep_title(c['Title'])
                if a.only_regions and not spare and not g['Translation'] and not (g['Hack'] and not c['Match']) and C.region_left_out(c['Regions']):
                    drop(c, C.region_left_out(c['Regions']))
                    continue
                if a.drop_unlicensed and c['Unl'] and not is_homebrew(c) and not spare:
                    drop(c, 'unlicensed (--drop-unlicensed)')
                    continue
                if a.drop_homebrew and is_homebrew(c) and not spare:
                    drop(c, 'homebrew (--drop-homebrew)')
                    continue
                if not c['Match'] and g['Hack'] and not g['Translation']:
                    if a.drop_hacks:
                        drop(c, 'hack (--drop-hacks)')
                    else:
                        hacks.append(c)
                    continue
                if not c['Match'] and g['Translation']:
                    if a.drop_translations:
                        drop(c, 'translation (--drop-translations)')
                    elif re.match(r'^(Eng|En)$', g['Translation']['Lang'], I):
                        trans.append(c)
                    else:
                        drop(c, f"translation to {g['Translation']['Lang']}, not English")
                    continue
                if c['Proto']:
                    if a.drop_prototypes and not spare:
                        drop(c, 'prototype (--drop-prototypes)')
                    else:
                        protos.append(c)
                else:
                    retail.append(c)
            pick = None
            srt = sorted(retail, key=lambda c: (score(c), -float(c.get('PdVersion', 0)), ordinal_key(c['Source'])))
            if srt:
                pick = srt[0]
            best_trans = sorted(trans, key=lambda c: (0 if c['Good']['Translation']['Complete'] else 1,
                                                      -trans_version(c['Good']['Translation']['Text']), ordinal_key(c['Source'])))
            if best_trans and (not pick or pick['Class'] not in ('USA', 'Europe')):
                if pick:
                    drop(pick, 'replaced by an English translation')
                pick = best_trans[0]
                pick['Translated'] = True
            elif not pick and protos:
                pick = sorted(protos, key=lambda c: (score(c), ordinal_key(c['Source'])))[0]
            for c in members:
                if c is pick or any(c is h for h in hacks) or c['Source'] in dropped:
                    continue
                if pick:
                    drop(c, f"other version of {leaf(pick['Source'])}")
            for c in shy:
                drop(c, f"other version of {leaf((pick or members[0])['Source'])}")
            if pick:
                plan.append({'C': pick, 'Hack': False})
            plan += [{'C': h, 'Hack': True} for h in hacks]

        # Games left out by genre (the --drop switches), then multi-packs whose games are all kept on their own or left out
        genres = C.disc_genres(system['Name']) if system['Name'] in C.DISC_PLATFORMS else C.read_genres(system['Genres'])
        if C.O.drop_categories:
            left = []
            for item in plan:
                c = item['C']
                why = C.board_reason(genres, [c['Match']['Name']] if c['Match'] else [], c['Title'])
                if why:
                    drop(c, f'left out ({why})')
                else:
                    left.append(item)
            plan = left
        if C.O.drop_multipacks:
            kept_titles = {C.to_key(i['C']['Title']) for i in plan if not i['Hack']}
            left = []
            for item in plan:
                parts = C.pack_contents(item['C']['Title'])
                if C.is_multicart(item['C']['Title'], item['C']['Match']['Name'] if item['C']['Match'] else '', item['C'].get('Good')):
                    drop(item['C'], f'left out (unlicensed multicart (N-in-1), or a game split out of one)')
                elif len(parts) >= 2 and not [p for p in parts if C.to_key(p) not in kept_titles and not C.board_reason(genres, [], p)]:
                    drop(item['C'], f"multi-pack of games kept on their own or left out ({', '.join(parts)})")
                else:
                    left.append(item)
            plan = left

        # A top-games run: only the best-rated games are kept. A hack is known only by its own name.
        def top_names(item):
            c = item['C']
            if item['Hack']:
                h = c['Good']['HackName']
                return [f"{c['Title']}: {h}", f"{c['Title']} {h}"] if h else []
            if C.is_compilation(c['Title']):
                return []   # a pack of games is not ranked: its games are, on their own
            return [c['Title'], c['Good']['Title'] if c.get('Good') else '',
                    re.sub(r'\s*\(.*$', '', c['Match']['Name']) if c['Match'] else '']
        plan = C.top_pick(system['Name'], plan, top_names, lambda item, why: drop(item['C'], why))

        # Names
        taken = set()
        for item in sorted(plan, key=lambda i: (i['C']['Rank'], sort_key(i['C']['Source']))):
            c = item['C']
            title = C.format_title(c['Title'])
            tags = []
            if item['Hack']:
                if c['Good']['HackName']:
                    tags.append(c['Good']['HackName'])
                elif not re.search('hack', title, I):
                    tags.append('Hack')
            elif c.get('Translated'):
                tags.append('Translated')
            else:
                mp = c['Match']['Parent'] if c['Match'] else ''
                if str(c['Group']).lower().startswith('32x (parent|') or mp.lower().startswith('32x'):
                    tags.append('32X')
                if str(c['Group']).lower().startswith('pc engine supergrafx (parent|') or mp.lower().startswith('pc engine supergrafx'):
                    tags.append('SuperGrafx')
                if str(c['Group']).lower().startswith('microsoft - msx2 (parent|') or mp.lower().startswith('microsoft - msx2'):
                    tags.append('MSX2')
                r = region_tag(c)
                if r:
                    tags.append(r)
                if system['Kind'] == 'cart' and c['Match']:   # (which of several it is: a changed one, another maker's...)
                    tags += [t for t in re.findall(r'\(([^()]*)\)', c['Match']['Name']) if not K.ONLY_VERSION.match(t)]
                if system['Kind'] == 'whdload':   # (emulators read it: which Amiga to be)
                    tags += re.findall(r'\((AGA|CD32|CDTV)\)', c['Match']['Name'] if c['Match'] else title)[:1]
                if c['Proto']:
                    m = re.search(r'\((Beta|Demo|Sample)', c['Match']['Name'], I) if c['Match'] else None
                    tags.append(m.group(1) if m else 'Prototype')
            if c.get('Disk'):
                tags += [t for t in re.findall(r'\((Disk \w+)\)', c['Match']['Name'])] if c['Match'] else []
                tags.append('FDS')
            d = os.path.join(out_dir, 'Hacks') if item['Hack'] else out_dir
            base = safe_name(title + (' (' + ') ('.join(tags) + ')' if tags else ''))
            nm = base
            if f'{d}|{nm}'.lower() in taken:
                # Tell them apart with something from the original names, such as (VS) or (Tengen)
                names = [stem(c['Source'])] + ([c['Match']['Name']] if c['Match'] else [])
                extra = None
                for x in names:
                    for m in re.finditer(r'\(([^)]+)\)', x):
                        v = m.group(1)
                        if good_regions(v) is not None or re.search(r'^(USA|Japan|Europe|World|En|!|Rev |PRG|V\d)|,', v, I) or f'({v})' in base:
                            continue
                        extra = v
                        break
                    if extra:
                        break
                if extra:
                    nm = safe_name(f'{base} ({extra})')
                elif c['Unl']:
                    nm = f'{base} (Unl)'
                elif not c['Match']:
                    nm = f'{base} (Alternate)'
            k = 2
            while f'{d}|{nm}'.lower() in taken:
                nm = f'{base} ({k})'
                k += 1
            taken.add(f'{d}|{nm}'.lower())
            # Plain ROM files are stored zipped (every emulator these sets are for reads .zip)
            out_ext = '.zip' if not a.no_zip and ZIP_EXT.search(c['Ext']) else c['Ext']
            # a whole game in a loose file under a chip name (shvc-pt-0.u1): stored as <name>.sfc etc., zipped like the rest
            sys_ext = system.get('Ext') or DEFAULT_EXT[system['Kind']]
            if (sys_ext and 'Entry' not in c and 'Join' not in c and not ZIP_EXT.search(c['Ext'])
                    and not re.match(r'^\.(zip|7z|rar)$', c['Ext'], I) and (c['Match'] or c.get('RomHeader'))):
                out_ext = sys_ext if a.no_zip else '.zip'
            entry = ''
            if 'Entry' in c and 'Join' not in c and (c['EntryCount'] > 1 or not ZIP_EXT.search(ext_of(c['Inner']).lower())
                                                         or system['Kind'] == 'jaguar' and ext_of(c['Inner']).lower() != '.j64'):
                entry = str(c['Entry'])
            if system.get('NoZip'):
                # kept unzipped (out of its zip when it came in one): .lha, or always .3ds (a .cci is the same thing)
                out_ext = '.zip' if c.get('Several') else sys_ext
                entry = str(c['Entry']) if 'Entry' in c else ''
            action = 'kept (hack)' if item['Hack'] else 'kept (translation)' if c.get('Translated') else 'kept'
            report.append(row(c, action, output=os.path.join(d, nm + out_ext), entry=entry, join=c.get('Join', '')))
            self.picks[id(report[-1])] = c

        C.mkdir(self.report_dir)
        csv_path = os.path.join(self.report_dir, f"{system['Name']}.csv")
        report_sorted = sorted(report, key=lambda r: (sort_key(r['Action']), sort_key(r['Output']), sort_key(r['Source'])))
        C.write_csv(csv_path, report_sorted, COLUMNS)
        self.write_packs(system, report)
        kept = [r for r in report if r['Action'].startswith('kept')]
        (say if not a.quick_add else self.say_quick)('  Kept {0} ({1} hacks, {2} translations), dropped {3}, matched to No-Intro {4} of {5}'.format(
            len(kept), sum(r['Action'] == 'kept (hack)' for r in kept), sum(r['Action'] == 'kept (translation)' for r in kept),
            sum(r['Action'] == 'dropped' for r in report), sum(1 for c in cands if c['Match']), len(cands)))

        if self.mode == 'copy' and not kept:
            say(f'  Nothing to copy: no games found for it in the folders you build from, so {out_dir} was not created')
            return
        if self.mode == 'copy':
            # zipped a few at a time (each zip is made on its own, so the files are the same as one at a time)
            for _ in SL.each(C.pmap(lambda r: self.copy_kept(r, system), kept, copiers(kept, system)), len(kept), 'Adding', 'games'):
                pass
            shutil.copyfile(csv_path, os.path.join(out_dir, '_cleanup report.csv'))
            say(f'  Copied to {out_dir}')

        if self.mode == 'plan' and a.delete_left_out and os.path.exists(os.path.join(out_dir, '_cleanup report.csv')):
            gone, swaps = left_out_now(out_dir, report)
            gone = with_twice(gone, out_dir)
            for old, new_row in gone:
                say(f"  Would delete {rel_out(old['Output'], out_dir)} ({new_row['Reason']})"
                    + (f"; and add {leaf(swaps[id(old)]['Output'])} in its place" if id(old) in swaps else ''))
            say(f'  --delete-left-out: {C.many(len(gone), "game", sep="")} in {out_dir} would be deleted' + RW.size_note([os.path.join(out_dir, rel_out(o['Output'], out_dir)) for o, _ in gone]))
        if self.mode == 'add':
            self.add(system, db, report, kept, wanted, from_acq, from_loose, acq_folder)
            if (from_acq or from_loose) and not a.only_missing:
                # (the plan report again, now with what became of each file)
                C.write_csv(csv_path, sorted(report, key=lambda r: (sort_key(r['Action']), sort_key(r['Output']), sort_key(r['Source']))), COLUMNS)

    def write_packs(self, system, report):
        """Which archive the files unpacked for this run came out of (the report names them in the work folder). For cold storage."""
        root, rows = os.path.join(self.staging, 'per-game'), []
        for r in report:
            if C.under(r['Source'], root):
                top = os.path.join(root, os.path.relpath(r['Source'], root).split(os.sep)[0])
                pack = self.per_game_of.get(os.path.normcase(top))
                if pack:
                    rows.append({'File': r['Source'], 'Pack': pack})
        C.write_csv(os.path.join(self.report_dir, f"{system['Name']} packs.csv"), rows, ['File', 'Pack'])

    @staticmethod
    def say_quick(line):
        """Adding games you got: the numbers of the work itself are for the log file; what became of the games is told in tell_tally."""
        say('  Kept {0} to compare with your collection'.format(re.search(r'\d+', line).group(0)))   # (the progress bar reads "Kept")
        runlog.only('  Details: ' + line.strip())

    @staticmethod
    def tell_tally(system, rows, new, swapped):
        """What became of the games you got for a system."""
        added, better = {id(r) for r in new}, {id(r) for r, _, _ in swapped}
        items, had = [], []
        for r in rows:
            if id(r) in added:
                items.append(('swapped' if id(r) in better else 'added', '', ''))
            elif r['Action'] == 'not added':
                items.append(('had', '', ''))
                had.append(stem(leaf(r['Source'])))
            elif r['Action'].startswith('kept'):
                items.append(('had' if r['NoIntro'] else 'unknown', '', ''))
            else:
                items.append(TL.judge(r['Reason']) + ('',))
        TL.tell(system['Name'], items, had)

    def better_ones(self, out_dir, kept, mine, by_name):
        """Acquired games the collection has in another version: {id(row): (the collection's row, why ours is better or '')}."""
        olds = [r for r in C.read_csv(os.path.join(out_dir, '_cleanup report.csv')) if r.get('Output') and r.get('Action') in ('kept', 'kept (translation)')
                and os.path.isfile(os.path.join(out_dir, rel_out(r['Output'], out_dir)))]
        by_group, by_title, by_same = {}, {}, {}
        title = lambda name: ('32x|' if '(32X)' in name else 'msx2|' if '(MSX2)' in name else FD.key(name)) + C.to_key(re.sub(r'\s*\(.*$', '', ST.no_number(name)))
        called = lambda r: FD.named_by(out_dir, r, rel_out) if out_dir == self.nes_dir else stem(r['Output'])   # (one from before 2.40.0 does not say that it is a disk)
        for r in olds:
            by_same.setdefault(same_title(called(r)), r)
            m = by_name.get(r.get('NoIntro') or '')
            if m:
                own = (m['Unl'] or m['Pirate']) and C.to_key(m['Title']) != m['ParentKey']
                by_group.setdefault((f"own|{m['Name']}" if own else m['Parent']).lower(), []).append(r)
            elif not r.get('NoIntro'):
                by_title.setdefault(title(called(r)), []).append(r)
        out, inside = {}, None
        for r in kept:
            c = self.picks.get(id(r))
            if not c or r['Action'] == 'kept (hack)' or not mine(r):
                continue
            same = by_group.get(str(c['Group']).lower()) or by_title.get(title(stem(r['Output'])))
            if not same:
                # (a dump No-Intro doesn't know, told by its title only: 'Casino Kid 2' is the Casino Kid II you have)
                twin = by_same.get(same_title(stem(r['Output']))) if not c['Match'] and not c['Unl'] and not c['Good']['PD'] else None
                if not twin and not c['Match'] and c.get('Crc'):   # (the very same game under quite another name: told by what is in it)
                    inside = inside or TL.Inside(out_dir, zip_entries)
                    path = inside.find(c['Crc'], c.get('RawSize') or 0)
                    twin = path and next((o for o in olds if leaf(rel_out(o['Output'], out_dir)).lower() == leaf(path).lower()), {'Output': path})
                if twin:
                    out[id(r)] = (twin, '')
                continue
            whys = [SW.why_better(c, o, by_name) for o in same]
            # (better than every copy there: it takes the place of the one with its name, and the others go with that one)
            n = next((i for i, o in enumerate(same) if leaf(rel_out(o['Output'], out_dir)).lower() == leaf(r['Output']).lower()), 0)
            out[id(r)] = (same[n], whys[n] if all(whys) else '')
            self.more[id(r)] = [o for o in same if o is not same[n] and not o.get('NoIntro')] if all(whys) else []   # (a version the database knows may be there on purpose)
        return out

    def tell_twins(self, out_dir, new):
        """Names the games just added that No-Intro doesn't know and whose name is part of the name of a game you had: maybe the same one."""
        olds = [leaf(r['Output']) for r in C.read_csv(os.path.join(out_dir, '_cleanup report.csv')) if r.get('Output') and r.get('Action') in ('kept', 'kept (translation)')
                and os.path.isfile(os.path.join(out_dir, rel_out(r['Output'], out_dir)))] if new else []
        olds = [(title_words(os.path.splitext(n)[0]), n) for n in olds]
        maybe = []
        for r in new:
            if r['Action'] != 'kept' or r['NoIntro']:
                continue
            mine = title_words(stem(r['Output']))
            twin = min((x for x in olds if maybe_same(mine, x[0])), key=lambda x: abs(len(x[0]) - len(mine)), default=(0, None))[1]   # (the closest one)
            if twin:
                maybe.append((leaf(r['Output']), twin))
        if maybe:
            say(f"  {len(maybe)} of the games added {'is' if len(maybe) == 1 else 'are'} not in the game database, and may be {'one' if len(maybe) == 1 else 'games'} you have under another name:")
            for n, twin in maybe:
                say(f'    {n}: maybe {twin}')

    def swap_in(self, system, out_dir, todo):
        """Puts better versions in the place of the old ones: [(row, old row, why)]. Returns those that worked, and the rows that didn't."""
        done, failed, where = [], [], ''
        tmp = SW.new_folder(out_dir)

        def make(job):
            r = job[0]
            made = dict(r, Output=os.path.join(tmp, leaf(r['Output'])))
            try:
                self.copy_kept(made, system)
                if made['Output'].lower().endswith('.zip'):
                    with zipfile.ZipFile(made['Output']) as z:
                        if SL.bad_in(z, stem(made['Output'])) is not None:
                            raise RuntimeError('the new zip failed its test')
                return job, made['Output'], None
            except Exception as ex:
                return job, '', ex
        try:
            for (r, old, why), made, ex in SL.each(C.pmap(make, todo, C.workers(system['Kind'] == 'nds')), len(todo), 'Swapping', 'games'):
                rel = rel_out(old['Output'], out_dir)
                more = [x for x in (rel_out(o['Output'], out_dir) for o in self.more.get(id(r), ())) if os.path.isfile(os.path.join(out_dir, x))]
                if not ex:
                    try:
                        where = SW.exchange(out_dir, [rel, *more], [(made, r['Output'])])
                    except OSError as e:
                        ex = e
                if ex:
                    warn(f"{leaf(r['Output'])}: the better version could not be put in, so the old one stays ({ex})")
                    failed.append(r)
                    continue
                SW.move_art(out_dir, os.path.splitext(rel)[0], stem(r['Output']))
                say(f"  Swapped in {leaf(r['Output'])}: {why}" + (f' (was {leaf(rel)})' if leaf(rel).lower() != leaf(r['Output']).lower() else ''))
                for x in more:
                    say(f'    and {leaf(x)}, another copy of it, went too')
                done.append((r, old, why))
                RO.note('swap', System=os.path.basename(out_dir), Old=rel, New=r['Output'])
        finally:
            SW.tidy()
        if done:
            say(f'  {C.many(len(done), "old version")} moved to {where}')
        return done, failed

    def add(self, system, db, report, kept, wanted, from_acq, from_loose, acq_folder):
        a, by_name = self.a, db['ByName']
        out_dir = system['Out']
        name_bad_ones(system, out_dir, db)
        # The kept games that belong to a marked game (any version of it) and are not in the folder yet
        parents, keys = set(), set()
        self.nes_dir = out_dir if system['Name'] == 'NES' else None
        for n in wanted:
            if n in by_name:
                parents.add(by_name[n]['Parent'].lower())
            keys.add(FD.key(n) + C.to_key(re.sub(r'\s*\(.*$', '', n)))

        def parent_of(no_intro):
            return by_name[no_intro]['Parent'].lower() if no_intro and no_intro in by_name else None

        def out_key(r):
            return FD.key(r['Output']) + C.to_key(re.sub(r'\s*\(.*$', '', stem(r['Output'])))

        def is_wanted(r):
            p = parent_of(r['NoIntro'])
            if p:
                return p in parents
            return out_key(r) in keys

        # --add-source: everything kept from those files or folders, hacks included (an archive's files are read
        # from the folder it was unpacked to)
        add_dirs = [self.source_folder(x) if os.path.isfile(x) and re.search(r'\.(7z|rar|zip)$', x, I) else x for x in self.add_roots]

        per_game_root = os.path.join(self.staging, 'per-game')

        def is_added(r):
            src = r['Source']
            # a game unpacked from one .7z of a source folder (GoodNES's NESMerge): judged by that archive
            if C.under(src, per_game_root):
                pg = os.path.join(per_game_root, os.path.relpath(src, per_game_root).split(os.sep)[0])
                src = self.per_game_of.get(os.path.normcase(pg), src)
            return any(C.under(src, root) for root in self.add_roots + add_dirs)

        # the acquired folder: games the collection has no version of (any region) yet
        have_parents, have_keys, have_file = set(), set(), {}
        folder_rows = os.path.join(out_dir, '_cleanup report.csv')
        if os.path.exists(folder_rows):
            for r in C.read_csv(folder_rows):
                if a.only_missing and r.get('Output') and not os.path.exists(os.path.join(out_dir, rel_out(r['Output'], out_dir))):
                    continue   # (deleted by hand since: missing)
                if r.get('Action', '').startswith('kept') and r.get('NoIntro'):
                    p = parent_of(r['NoIntro'])
                    if p:
                        have_parents.add(p)
                        if r.get('Output') and os.path.exists(os.path.join(out_dir, rel_out(r['Output'], out_dir))):
                            have_file.setdefault(p, r['Output'])
                if a.only_missing and r.get('Action', '') in ('kept', 'kept (translation)') and r.get('Output'):
                    own = FD.named_by(out_dir, r, rel_out) if self.nes_dir else stem(r['Output'])
                    have_keys |= {FD.key(own) + C.to_key(re.sub(r'\s*\(.*$', '', own)), same_title(own)}

        def mine(r):
            src = os.path.normcase(r['Source'])
            return src in from_acq or (src in from_loose and bool(r['NoIntro'] or (self.picks.get(id(r)) or {}).get('Sure')))

        had = {} if a.only_missing or not os.path.exists(folder_rows) else self.better_ones(out_dir, kept, mine, by_name)
        to_swap = {k: v for k, v in had.items() if v[1]} if a.swap_better else {}

        def is_acquired(r):
            if not mine(r) or id(r) in had:
                return False
            p = parent_of(r['NoIntro'])
            if a.only_missing and not p and r['Action'] != 'kept (hack)' and (out_key(r) in have_keys or same_title(stem(r['Output'])) in have_keys):
                return False   # (not in No-Intro: told by its title)
            return not (p and p in have_parents)

        # --delete-left-out: games in the folder that the rules now leave out are deleted; a game replaced by a
        # better version of it gets that version
        gone, swaps = left_out_now(out_dir, report) if a.delete_left_out else ([], {})
        if a.delete_left_out:
            gone = with_twice(gone, out_dir)
        for old, new_row in gone:
            rel = rel_out(old['Output'], out_dir)
            for f in [os.path.join(out_dir, rel), os.path.join(out_dir, 'Cover Art', os.path.splitext(rel)[0] + '.png')]:
                if os.path.isfile(f):
                    RW.remove(f)
            say(f"  Deleted {rel} ({new_row['Reason']})")
        # (the same game may be in the folder under another name, and another game under this one: this run saw other files, so
        # it told the names apart differently)
        have_names, file_game = set(), {}
        for r in C.read_csv(folder_rows) if os.path.exists(folder_rows) else []:
            if r.get('NoIntro') and r.get('Output') and r.get('Action', '') in ('kept', 'kept (version)') and os.path.exists(os.path.join(out_dir, rel_out(r['Output'], out_dir))):
                have_names.add(r['NoIntro'].lower())
                file_game[rel_out(r['Output'], out_dir).lower()] = parent_of(r['NoIntro'])
        used = {r['Output'].lower() for r in kept}
        for r in kept:
            theirs, ours = file_game.get(rel_out(r['Output'], out_dir).lower()), parent_of(r['NoIntro'])
            if r['Action'] != 'kept' or not theirs or not ours or theirs == ours or r['NoIntro'].lower() in have_names or not (is_wanted(r) or is_added(r) or is_acquired(r) or id(r) in to_swap):
                continue
            base, ext = os.path.splitext(r['Output'])
            tags = [t for t in re.findall(r'\(([^)]+)\)', r['NoIntro'])[1:] if not re.match(r'^(([A-Z][a-z][,+-]?)+|Rev .*|V\d.*)$', t) and f'({t})' not in base]
            for name in [f'{base} ({safe_name(t)}){ext}' for t in tags] + [f'{base} ({n}){ext}' for n in range(2, 100)]:
                if name.lower() not in used and not os.path.exists(name):
                    r['Output'] = name
                    used.add(name.lower())
                    break
        new = [r for r in kept if ((r['Action'] != 'kept (hack)' and is_wanted(r)) or is_added(r) or is_acquired(r)) and not os.path.exists(r['Output'])
               and not (r['Action'] == 'kept' and r['NoIntro'] and r['NoIntro'].lower() in have_names) and id(r) not in to_swap]
        for s in swaps.values():
            if not os.path.exists(s['Output']) and not any(s is x for x in new):
                new.append(s)
        def add_one(r):
            self.copy_kept(r, system)
            return r
        for r in SL.each(C.pmap(add_one, new, copiers(new, system)), len(new), 'Adding', 'games'):
            say(f"  Added {r['Output']}")
        self.tell_twins(out_dir, new)
        swapped = []
        todo = []
        for r in kept:
            old, why = to_swap.get(id(r), (None, ''))
            if not old:
                continue
            now = os.path.join(out_dir, rel_out(old['Output'], out_dir))
            if os.path.exists(r['Output']) and not C.same_path(r['Output'], now) or any(C.same_path(r['Output'], t[0]['Output']) or t[1] is old for t in todo):
                warn(f"{leaf(r['Output'])}: a better version was found, but another game has its name, so nothing was changed")
                continue
            todo.append((r, old, why))
        if todo:
            swapped, _ = self.swap_in(system, out_dir, todo)
            new += [r for r, _, _ in swapped]
        elif not a.swap_better and any(why for _, why in had.values()):
            say(f"  A better version of {C.many(sum(1 for _, why in had.values() if why), 'game')} you have was found, but not swapped in (that is turned off)")
        reasons = {id(r): (old, why) for r, old, why in swapped}
        for r in kept:
            if any(r is x for x in new) or not mine(r) or a.only_missing:
                continue
            # (in this run's report: kept is what is in the collection)
            old, why = had.get(id(r), (None, ''))
            # (by quite another name: said, as it may be a game of its own)
            other = old and r['NoIntro'] and not set(AP.titles(r['NoIntro'])) & set(AP.titles(old.get('NoIntro') or stem(old['Output'])))
            r['Action'], r['Reason'] = 'not added', (f"better than {leaf(old['Output'])} ({why}), but not swapped in" if why else f"you have another version of it: {leaf(old['Output'])}" if other else
                                                     f"you have it already: {leaf(old['Output'] if old else r['Output'] if os.path.exists(r['Output']) else have_file.get(parent_of(r['NoIntro'])) or r['Output'])}")
        theirs = lambda r: os.path.normcase(r['Source']) in from_acq or os.path.normcase(r['Source']) in from_loose
        unknown = [r for r in report if os.path.normcase(r['Source']) in from_loose and not r['NoIntro'] and not any(r is x for x in new) and not (self.picks.get(id(r)) or {}).get('Sure')]
        inside = None
        for r in unknown:
            c = self.picks.get(id(r))
            if not r['Action'].startswith('kept') or not c:
                if TL.judge(r['Reason'])[0] not in (TL.COPY, TL.OTHER):
                    say(f"  {leaf(r['Source'])}: not added: {r['Reason']}")
                continue
            # (the same game may be there under another name: told by what is in it)
            inside = inside or TL.Inside(out_dir, zip_entries)
            twin = inside.find(c['Crc'], c.get('RawSize') or 0) if c.get('Crc') else ''
            if twin:
                r['Action'], r['Reason'] = 'not added', f'you have it already: {leaf(twin)}'
                say(f"  {leaf(r['Source'])}: you have it already, as {leaf(twin)}")
            else:
                say(f"  {leaf(r['Source'])}: not in the game database; to add it anyway, put it in a folder named {system['Folder']}")
        told = a.quick_add and any(map(theirs, report))
        if told:
            self.tell_tally(system, [r for r in report if theirs(r)], new, swapped)
            AP.tell([r for r in report if theirs(r) or r['Action'].startswith('kept')])
        for r in unknown:   # (in this run's report: kept is what is in the collection)
            if r['Action'].startswith('kept'):
                r['Action'], r['Reason'] = 'not added', UNKNOWN
        already = sum(1 for r in report if (os.path.normcase(r['Source']) in from_acq or os.path.normcase(r['Source']) in from_loose)
                      and not any(r is x for x in new)) - len(unknown)
        if already and not told:
            say(f'  Left where they are, in {C.acquired_where()}: {C.many(already, "file")} (games you have already, left out by your rules, or for another system)')
        for r in report:
            if is_added(r) and not any(r is x for x in new):
                f = leaf(r['Source'])
                if r['Action'].startswith('kept'):
                    say(f"  Already in the collection: {f} -> {leaf(r['Output'])}")
                else:
                    say(f"  Not added: {f} ({r['Reason']})")

        if gone:
            say(f'  Deleted {C.many(len(gone), "game", sep="")} the rules now leave out')
        if new or gone:
            sources = {r['Source'] for r in new}
            deleted = {(old['Source'], old['Output']): now for old, now in gone}
            deleted.update({(old['Source'], old['Output']): dict(old, Action='dropped', Reason=f"replaced by {leaf(r['Output'])}: {why}") for r, first, why in swapped for old in [first, *self.more.get(id(r), ())]})
            rows = []
            for r in C.read_csv(folder_rows):
                k = (r.get('Source'), r.get('Output'))
                if k in deleted:   # now a dropped row, with this run's reason
                    r = dict(deleted[k], Source=r['Source'], Output='')
                if r.get('Source') not in sources:
                    rows.append(r)
            rows += new
            rows = [{k: r.get(k, '') for k in COLUMNS} for r in rows]
            rows.sort(key=lambda r: (sort_key(r['Action']), sort_key(r['Output']), sort_key(r['Source'])))
            C.write_csv(folder_rows, rows, COLUMNS)
        if a.list_found and not a.quick_add:
            # what your full sets hold that the folder doesn't (for the missing list's Where column)
            C.write_found(out_dir, [r['NoIntro'] for r in kept if r['NoIntro'] and r['Action'] != 'kept (hack)' and not os.path.exists(r['Output'])])
        found = [r for r in kept if r['Action'] != 'kept (hack)' and os.path.exists(r['Output']) and is_wanted(r)]
        not_found = []
        for n in wanted:
            k = C.to_key(re.sub(r'\s*\(.*$', '', n))
            p = parent_of(n)
            if not [r for r in found if (p and parent_of(r['NoIntro']) == p) or out_key(r) == k]:
                not_found.append(n)
        if not told:
            say(f'  Added {len(new) - len(swapped)}' + (f', swapped {len(swapped)} for a better version' if swapped else ''))
        for n in not_found:
            pn = parent_of(n)
            why = next((r for r in report if pn and r['Action'] == 'dropped' and not r['Reason'].startswith('other version')
                        and not r['Reason'].startswith('identical copy') and parent_of(r['NoIntro']) == pn), None)
            if why:
                warn(f"Found but left out by the rules: {n} ({why['Reason']})")
            elif a.quick_add:
                warn(f'Not in {acq_folder} yet: {n}. Put it there (or loose in {C.acquired_where()}), or search the folders you build from with find-missing --search-all-sources.')
            else:
                warn(f'Not found in the folders you build from yet: {n}. Put the ROM in {acq_folder}')


FLOPPY = re.compile(r'\.(adf|adz|dms|ipf|fdi|hdf|scp)$', I)
NO_FLOPPIES = 'Amiga floppy image: not supported yet (WHDLoad games, .lha, are)'


def with_twice(gone, out_dir):
    """The games left out now, and the second copies of those that stay."""
    have = {old['Output'] for old, _ in gone}
    return gone + [x for x in same_twice(out_dir) if x[0]['Output'] not in have]


def rel_out(out, out_dir):
    """A report's Output path inside its system folder (reports may hold paths from before the folder moved)."""
    root = out_dir.rstrip('\\/') + os.sep
    if out.lower().startswith(root.lower()):
        return out[len(root):]
    parts = re.split(r'[\\/]', out)
    return os.path.join('Hacks', parts[-1]) if len(parts) > 1 and parts[-2] == 'Hacks' else parts[-1]


def same_twice(out_dir):
    """Games that are in a system folder twice, under two names (up to 1.17 adding a source folder could add one again):
    [(report row of the copy to delete, its row from now on)]. The shortest name stays."""
    same, gone = {}, []
    for r in C.read_csv(os.path.join(out_dir, '_cleanup report.csv')):
        if r.get('Action') == 'kept' and r.get('NoIntro') and r.get('Output') and os.path.isfile(os.path.join(out_dir, rel_out(r['Output'], out_dir))):
            same.setdefault(r['NoIntro'].lower(), []).append(r)
    for rows in same.values():
        rows.sort(key=lambda r: (len(leaf(r['Output'])), leaf(r['Output']).lower()))
        gone += [(r, dict(r, Action='dropped', Reason='identical copy of ' + leaf(rows[0]['Output']), Output='')) for r in rows[1:]
                 if leaf(r['Output']).lower() != leaf(rows[0]['Output']).lower()]
    return gone


def left_out_now(out_dir, report):
    """Games in a system folder that this run's rules leave out: [(old report row, this run's row for its file)], and
    {id(old row): the kept row that replaces it} when it was dropped for a better version of the same game.
    A game is only counted when this run read the same file (by name) and dropped it; files whose source is gone,
    or that are still kept under another name, are left alone."""
    old_rows = C.read_csv(os.path.join(out_dir, '_cleanup report.csv'))
    kept_rel = {rel_out(r['Output'], out_dir).lower(): r for r in report if r['Action'].startswith('kept')}
    by_leaf = {}
    for r in report:
        by_leaf.setdefault((leaf(r['Source']).lower(), str(r.get('Entry', ''))), []).append(r)
    kept_by_leaf = {leaf(r['Source']).lower(): r for r in report if r['Action'].startswith('kept')}
    row_by_leaf = {leaf(r['Source']).lower(): r for r in report}

    def final(row):
        """Follows "other version of X" to X's own row when X was left out too (the real reason)."""
        for _ in range(5):
            m = re.match(r'^(other version of|identical copy of) (.+)$', row['Reason'])
            nxt = row_by_leaf.get(m.group(2).lower()) if m else None
            if not nxt or nxt['Action'].startswith('kept'):
                break
            row = nxt
        return row

    gone, swaps = [], {}
    for old in old_rows:
        if not old.get('Action', '').startswith('kept') or not old.get('Output') or old['Action'] == 'kept (version)':
            continue   # (another version, kept on purpose: see takein.py)
        rel = rel_out(old['Output'], out_dir)
        same_name = kept_rel.get(rel.lower())
        if (same_name and leaf(same_name['Source']).lower() == leaf(old['Source']).lower()) or not os.path.isfile(os.path.join(out_dir, rel)):
            continue
        now = by_leaf.get((leaf(old['Source']).lower(), str(old.get('Entry', ''))), [])
        if not now or any(r['Action'].startswith('kept') for r in now):
            continue
        m = re.match(r'^(other version of|identical copy of) (.+)$', now[0]['Reason'])
        better = kept_by_leaf.get(m.group(2).lower()) if m else None
        if better and m.group(1) == 'identical copy of':
            continue   # the same game, byte for byte: only its source file changed
        gone.append((old, final(now[0])))
        if same_name or better:   # a better version, under the same name or its own
            swaps[id(old)] = same_name or better
    return gone, swaps


COLUMNS = ['Join', 'Action', 'Reason', 'Source', 'Output', 'NoIntro', 'Region', 'Entry']


def add_parser(sub):
    p = sub.add_parser('clean-roms', help='Build a curated folder per cartridge system (dry run by default).', description=__doc__,
                       formatter_class=__import__('argparse').RawDescriptionHelpFormatter)
    p.add_argument('--mode', default='plan', type=str.lower, choices=['plan', 'copy', 'add'])
    p.add_argument('--only', action='append', default=[], help='Systems to do, e.g. GB,GBA (default all): ' + ' '.join(s['Name'] for s in SYSTEMS) + ' (MD = Mega Drive / Genesis)')
    p.add_argument('--source', action='append', default=[], help='Another folder or archive to read (with --only and one system).')
    p.add_argument('--add-source', action='append', default=[], help='With --mode add: files or folders whose games are added whether marked or not.')
    p.add_argument('--acquired-path', action='append', help='Where you put games you got (default: the folder Acquired ROMs in your main folder to build from, ROM_SETS, if you have one; only read, never created); several: repeat it, or separate with ;. Remembered.')
    p.add_argument('--quick-add', action='store_true', help='With --mode add: read only the folder with games you got, not the folders you build from.')
    p.add_argument('--swap-better', action='store_true', help='With --mode add: a game you got that is a better version of one in the collection takes its place; the old file is moved to "<collection> replaced".')
    p.add_argument('--list-found', action='store_true', help="With --mode add (not --quick-add): list the games your folders have that the folder "
                   "doesn't, in its '_found games.csv', even when nothing is marked (find-missing shows them as 'In your folders').")
    p.add_argument('--delete-left-out', action='store_true', help="With --mode add: also delete games in the collection that the rules now leave out "
                   "(exclusions, categories, a better version found); a game replaced by a better version gets it. With --mode plan: list them.")
    p.add_argument('--drop-hacks', action='store_true', help='Leave out hacks.')
    p.add_argument('--drop-translations', action='store_true', help='Leave out fan translations.')
    C.add_only_regions_arg(p)
    p.add_argument('--only-missing', action='store_true', help=__import__('argparse').SUPPRESS)   # take-in: an unidentified game too only when no game has its title
    p.add_argument('--drop-prototypes', action='store_true', help='Leave out prototypes, betas and demos.')
    p.add_argument('--drop-unlicensed', action='store_true', help='Leave out unlicensed games (homebrew stays).')
    p.add_argument('--drop-homebrew', action='store_true', help='Leave out homebrew.')
    C.add_keep_args(p)
    C.add_region_args(p)
    p.add_argument('--no-zip', action='store_true', help='Copy ROM files as they are instead of zipping them.')
    p.add_argument('--keep-unpacked', action='store_true', help='Keep the unpacked sets in the workspace after a build, so the next build skips unpacking them (they take as much space as the sets unpacked). The window\'s Settings tab remembers this; ROM_KEEP_UNPACKED=1 does the same.')
    p.add_argument('--no-cache', action='store_true', help="Read every file again instead of using the fingerprints saved by earlier runs (they are saved afresh).")
    p.add_argument('--report-dir', help='Where to write the preview reports (default romtools/reports).')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    C.require_target()
    C.apply_acquired_option(a)
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    C.apply_region_options(a)
    r = Run(a)
    global FP
    FP = Fingerprints(os.path.join(C.REPORT_DIR, 'fingerprints.tsv'), use=not getattr(a, 'no_cache', False))
    systems = [dict(s) for s in SYSTEMS]
    only = [x.upper() for x in C.split_list(a.only)]
    for s in systems:
        s['Out'] = os.path.join(C.CURATED_ROOT, s['Folder'])
        # every system also reads <acquired>/<its folder name>, and the extra sources in your sources file
        s['Sources'] = list(s['Sources']) + C.acquired_folders(s['Folder']) + ([] if a.quick_add or only and s['Name'] not in only else C.extra_sources(s['Name']))
    if only:
        unknown = [x for x in only if x not in [s['Name'] for s in SYSTEMS]]
        if unknown:
            raise SystemExit(f"Unknown system: {', '.join(unknown)}. Use: {' '.join(s['Name'] for s in SYSTEMS)}")
        systems = [s for s in systems if s['Name'] in only]
    if a.source:
        if len(systems) != 1:
            raise SystemExit('--source needs --only with one system, e.g. --only N64 --source "/data/My N64 set"')
        for src in a.source:
            if not os.path.exists(src):
                raise SystemExit(f'--source not found: {src}')
        systems[0]['Sources'] += a.source
    r.add_roots = [os.path.abspath(x).rstrip('\\/') for x in a.add_source if x]
    if r.add_roots:
        if r.mode != 'add' or len(systems) != 1:
            raise SystemExit('--add-source needs --mode add and --only with one system')
        for root in r.add_roots:
            if not os.path.exists(root):
                raise SystemExit(f'--add-source not found: {root}')
            # read it too, unless a source folder already covers it
            if not any(C.under(root, s) for s in systems[0]['Sources']):
                systems[0]['Sources'].append(root)
    if a.delete_left_out and a.quick_add:
        raise SystemExit('--delete-left-out reads all the folders you build from, so it cannot go with --quick-add')
    if a.quick_add:
        if r.mode != 'add':
            raise SystemExit('--quick-add needs --mode add')
        for s in systems:
            s['Sources'] = C.acquired_folders(s['Folder']) + [r.loose_marker] + r.add_roots
    elif C.adding_acquired():
        for s in systems:
            s['Sources'].append(r.loose_marker)
    if r.mode == 'copy':
        for s in systems:
            if os.path.exists(s['Out']):
                raise SystemExit(f"{s['Out']} already exists. Remove it first.")
    if r.mode == 'add':
        systems = [s for s in systems if os.path.exists(os.path.join(s['Out'], '_cleanup report.csv'))]
    C.update_dats()
    for s in systems:
        r.system(s)
    # unpacked sets are removed after a copy or add (only this run's: the workspace also holds other tools' folders),
    # unless you keep them for the next build (--keep-unpacked; a quick add's own folder always goes)
    keep = (C.KEEP_UNPACKED or getattr(a, 'keep_unpacked', False)) and r.staging == C.WORK_ROOT
    if r.mode != 'plan' and keep and r.unpacked:
        say(f'\nUnpacked sets kept for the next build, in {C.WORK_ROOT}')
    elif r.mode != 'plan':
        for d in sorted(r.unpacked) + ([r.staging] if r.staging != C.WORK_ROOT else []):
            if os.path.isdir(d):
                shutil.rmtree(d, ignore_errors=True)
    return 0
