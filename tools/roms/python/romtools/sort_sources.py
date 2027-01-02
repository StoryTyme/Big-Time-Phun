"""sort-sources: sorts any folder of games into one folder per system, so the other commands can use it
as a source. Your files are never moved or changed.

For every file and archive it works out the system: by checksum against the No-Intro and Redump
databases, else by file type, else (for .bin) by the Mega Drive "SEGA" header. It then builds a sorted
view, <folder>/_rom-workspace/<system>/..., of hard links to your files (copies on drives without hard
links, such as exFAT), and records each system folder in your sources file (tools/roms/sources.txt),
which clean-roms and clean-discs read on every run. Running it again brings the workspace up to date.

The workspace is worth keeping: it holds the games unpacked from multi-game packs, so rebuilding it means sorting
everything again. It explains itself in _READ ME.txt and keeps a copy of its lines of the sources file in
_sources.txt. After moving it (another drive) or installing a fresh copy of these tools, --reconnect records it again
in seconds, without sorting anything.
"""

import argparse
import os
import re
import shutil
import subprocess
import uuid
import zipfile
import zlib

from . import common as C
from . import gc_files as GC
from . import slow as SL
from .common import say
from .clean_roms import ext_of, leaf, zip_entries
from . import carts as K
from .clean_discs import descriptor_files
from .slow import file_crc  # noqa: F401

SYS = {
    'NES': {'Folder': 'NES', 'Dats': ['Nintendo Entertainment System (Headerless)', 'Nintendo - Family Computer Disk System (libretro)'], 'Ext': r'^\.(nes|fds|unf|unif)$'},
    'SNES': {'Folder': 'SNES', 'Dats': ['Super Nintendo Entertainment System (Parent'], 'Ext': r'^\.(sfc|smc|fig|swc)$'},
    'GB': {'Folder': 'Game Boy', 'Dats': ['Game Boy (Parent'], 'Ext': r'^\.gb$'},
    'GBC': {'Folder': 'Game Boy Color', 'Dats': ['Game Boy Color (Parent'], 'Ext': r'^\.gbc$'},
    'GBA': {'Folder': 'Game Boy Advance', 'Dats': ['Game Boy Advance (Parent'], 'Ext': r'^\.(gba|agb)$'},
    'MD': {'Folder': 'Mega Drive', 'Dats': ['Mega Drive - Genesis (Parent', '32X (Parent'], 'Ext': r'^\.(md|gen|smd|32x)$'},
    'N64': {'Folder': 'Nintendo 64', 'Dats': ['Nintendo 64 (BigEndian) (Parent'], 'Ext': r'^\.(z64|v64|n64)$'},
    'PCE': {'Folder': 'TurboGrafx-16', 'Dats': ['PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent'], 'Ext': r'^\.(pce|sgx)$'},
    'WSC': {'Folder': 'WonderSwan Color', 'Dats': ['WonderSwan Color (Parent', 'WonderSwan (Parent'], 'Ext': r'^\.(ws|wsc)$'},
    'NDS': {'Folder': 'Nintendo DS', 'Dats': ['Nintendo DS (Decrypted) (Parent'], 'Ext': r'^\.nds$'},
    '3DS': {'Folder': 'Nintendo 3DS', 'Dats': ['Nintendo - Nintendo 3DS (Decrypted) (Parent', 'Nintendo - New Nintendo 3DS (Decrypted) (Parent'], 'Ext': r'^\.(3ds|cci|cia|cxi)$'},
    'LYNX': {'Folder': 'Atari Lynx', 'Dats': ['Atari Lynx (LYX) (Parent', 'Atari Lynx (LNX) (Parent'], 'Ext': r'^\.(lnx|lyx)$'},
    'A2600': {'Folder': 'Atari 2600', 'Dats': ['Atari - Atari 2600 (Parent'], 'Ext': r'^\.a26$'},
    'A5200': {'Folder': 'Atari 5200', 'Dats': ['Atari - Atari 5200 (Parent'], 'Ext': r'^\.a52$'},
    'GG': {'Folder': 'Game Gear', 'Dats': ['Sega - Game Gear (Parent'], 'Ext': r'^\.gg$'},
    'SMS': {'Folder': 'Master System', 'Dats': ['Sega - Master System - Mark III (Parent'], 'Ext': r'^\.sms$'},
    'SG1000': {'Folder': 'SG-1000', 'Dats': ['Sega - SG-1000 - SC-3000 (Parent'], 'Ext': r'^\.(sg|sc)$'},
    'A7800': {'Folder': 'Atari 7800', 'Dats': ['Atari - Atari 7800 (BIN) (Parent', 'Atari - Atari 7800 (A78) (Parent'], 'Ext': r'^\.a78$'},
    'COLECO': {'Folder': 'ColecoVision', 'Dats': ['Coleco - ColecoVision (Parent'], 'Ext': r'^\.col$'},
    'INTV': {'Folder': 'Intellivision', 'Dats': ['Mattel - Intellivision (Parent'], 'Ext': r'^\.(int|itv)$'},
    'VECTREX': {'Folder': 'Vectrex', 'Dats': ['GCE - Vectrex (Parent'], 'Ext': r'^\.(vec|gam)$'},
    'CHANF': {'Folder': 'Channel F', 'Dats': ['Fairchild - Channel F (Parent'], 'Ext': r'^\.chf$'},
    'POKEMINI': {'Folder': 'Pokemon Mini', 'Dats': ['Nintendo - Pokemon Mini (Parent'], 'Ext': r'^\.min$'},
    'JAGUAR': {'Folder': 'Atari Jaguar', 'Dats': [f'Atari - Atari Jaguar ({x}) (Parent' for x in ('J64', 'ROM', 'JAG', 'COF', 'ABS')], 'Ext': r'^\.(j64|jag|cof|abs)$'},
    'AMIGA': {'Folder': 'Amiga', 'Dats': ['Commodore - Amiga (WHDLoad)'], 'Ext': r'^\.lha$'},
    'PICO8': {'Folder': 'PICO-8', 'Dats': ['PICO-8 (libretro)'], 'Ext': r'^\.p8$'},
    'TIC80': {'Folder': 'TIC-80', 'Dats': ['TIC-80 (libretro)'], 'Ext': r'^\.tic$'},
    'VB': {'Folder': 'Virtual Boy', 'Dats': ['Nintendo - Virtual Boy (Parent'], 'Ext': r'^\.vb$'},
    'NGP': {'Folder': 'Neo Geo Pocket', 'Dats': ['SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent'], 'Ext': r'^\.(ngp|ngc|npc)$'},
    'C64': {'Folder': 'Commodore 64', 'Dats': ['Commodore - Commodore 64 (Parent'], 'Ext': r'^\.crt$'},
    'MSX': {'Folder': 'MSX', 'Dats': ['Microsoft - MSX (Parent', 'Microsoft - MSX2 (Parent'], 'Ext': r'^\.(mx1|mx2)$'},
    'PS1': {'Folder': 'PlayStation', 'Redump': 'Sony - PlayStation (Redump)'},
    'PS2': {'Folder': 'PlayStation 2', 'Redump': 'Sony - PlayStation 2 (Redump)'},
    'PSP': {'Folder': 'PlayStation Portable', 'Redump': 'Sony - PlayStation Portable (Redump)', 'Ext': r'^\.cso$'},
    'SAT': {'Folder': 'Saturn', 'Redump': 'Sega - Saturn (Redump)'},
    'PCECD': {'Folder': 'TurboGrafx-CD', 'Redump': 'NEC - PC Engine CD & TurboGrafx CD (Redump)'},
    'SCD': {'Folder': 'Sega CD', 'Redump': 'Sega - Mega CD & Sega CD (Redump)'},
    '3DO': {'Folder': '3DO', 'Redump': 'Panasonic - 3DO Interactive Multiplayer (Redump)'},
    'NGCD': {'Folder': 'Neo Geo CD', 'Redump': 'SNK - Neo Geo CD (Redump)'},
    'GC': {'Folder': 'GameCube', 'Redump': 'Nintendo - GameCube (Redump)'},
    'DC': {'Folder': 'Dreamcast', 'Redump': 'Sega - Dreamcast (Redump)', 'Ext': r'^\.(gdi|cdi)$'},
}
TEXT_EXT = re.compile(r'^\.(txt|nfo|diz|sfv|md5|sha1|png|jpg|jpeg|gif|bmp|htm|html|url|pdf|exe|dll|ini|cfg|csv|xml|dat|db|jsf|m3u|ccd|sub|mds|sav|srm|state)$', re.I)
DISC_EXT = re.compile(r'^\.(cue|gdi|iso|gcm|rvz|wia|gcz|ciso|chd|cso|cdi|pbp)$', re.I)
# Folders and archives of non-games in GoodTools sets: skipped
SKIP_NAMES = re.compile(r'^(bad ?dumps?|over ?dumps?|trained|sound ?rips?|emulators?)$', re.I)


def crc(data):
    return format(zlib.crc32(data) & 0xFFFFFFFF, '08x')


def to_z64(d):
    o = bytearray(d)
    if len(d) >= 4 and d[0] == 0x37:
        n = len(d) - len(d) % 2
        o[0:n:2], o[1:n:2] = d[1:n:2], d[0:n:2]
    elif len(d) >= 4 and d[0] == 0x40:
        n = len(d) - len(d) % 4
        o[0:n:4], o[1:n:4], o[2:n:4], o[3:n:4] = d[3:n:4], d[2:n:4], d[1:n:4], d[0:n:4]
    return bytes(o)


def packed_pbp_system(path, name):
    """PS1 when a .pbp in a zip holds a PlayStation game (its start is read, no more)."""
    from . import disc_images as DI
    try:
        with zipfile.ZipFile(path) as z, z.open(name) as f:
            DI.pbp_info(f)
        return 'PS1'
    except (DI.ImageError, OSError, KeyError, zipfile.BadZipFile, NotImplementedError, RuntimeError):
        return None


def sums_of(b):
    """The checksums a cartridge file may be known by: as it is, without the header some copies have, and in the usual byte order (N64). [checksum:size]"""
    sums = [f'{crc(b)}:{len(b)}']
    if len(b) > 16 and b[:4] in (b'NES\x1a', b'FDS\x1a'):
        sums.append(f'{crc(memoryview(b)[16:])}:{len(b) - 16}')
    if len(b) % 1024 == 512:
        sums.append(f'{crc(memoryview(b)[512:])}:{len(b) - 512}')
    if len(b) > 64 and b[:4] == b'LYNX':
        sums.append(f'{crc(memoryview(b)[64:])}:{len(b) - 64}')
    if len(b) > 128 and b[1:10] == b'ATARI7800':
        sums.append(f'{crc(memoryview(b)[128:])}:{len(b) - 128}')
    if len(b) >= 4 and b[0] in (0x37, 0x40):
        z = to_z64(b)
        sums.append(f'{crc(z)}:{len(z)}')
    return sums


class Sorter:
    def __init__(self, a, workspace, only):
        self.a, self.workspace, self.only = a, workspace, only
        self.unpack_root = os.path.join(workspace, '_unpacked')
        self.placements, self.unknown, self.skipped = [], [], []
        self.crc_idx, self.name_idx = {}, {}

    def load(self):
        say('Loading the game databases...')
        C.update_dats()
        for name, s in SYS.items():
            files = [f for f in (C.find_dat(d) for d in s.get('Dats', []) + ([s['Redump']] if s.get('Redump') else [])) if f]
            files += C.extra_dat_files(name)
            for f in files:
                try:
                    root = C.parse_dat(f)
                except Exception:
                    continue
                for g in root.findall('game'):
                    if s.get('Redump'):
                        self.name_idx.setdefault(C.to_key(re.sub(r'\s*\(.*$', '', g.get('name', ''))), set()).add(name)
                    for rom in g.findall('rom'):
                        if rom.get('crc') and not re.search(r'\.(cue|gdi)$', rom.get('name', ''), re.I):
                            self.crc_idx[f"{rom.get('crc').lower()}:{rom.get('size')}"] = name

    @staticmethod
    def by_ext(ext):
        return next((n for n, s in SYS.items() if s.get('Ext') and re.match(s['Ext'], ext, re.I)), None)

    def file_system(self, path):
        """A loose cartridge file: (system, how)."""
        if K.kind_of(path):
            return K.kind_of(path), 'file type ' + C.game_ext(path).lower()
        ext = ext_of(path).lower()
        if os.path.getsize(path) <= 128 * 2**20:
            with open(path, 'rb') as f:
                b = f.read()
            sums = sums_of(b)
            for c in sums:
                if c in self.crc_idx:
                    return self.crc_idx[c], 'checksum'
            e = self.by_ext(ext)
            if e:
                return e, f'file type {ext}'
            if ext == '.bin' and len(b) > 0x104 and (b[0x100:0x104] == b'SEGA' or b[0x101:0x105] == b'SEGA'):
                return 'MD', 'Sega header'
            if ext == '.rom' and b[:2] == b'AB' and len(b) % 8192 == 0:
                return 'MSX', 'MSX header'
            return None, 'unknown'
        e = self.by_ext(ext)
        return (e, f'file type {ext}') if e else (None, 'unknown')

    def disc_system(self, path, tracks):
        """A disc image (.cue/.gdi with its tracks, .iso, .chd): (system, how)."""
        ext = ext_of(path).lower()
        sums = []
        if ext in ('.cue', '.gdi'):
            sums = [f'{file_crc(t)}:{os.path.getsize(t)}' for t in tracks]
        elif ext in ('.iso', '.gcm'):
            sums = [f'{file_crc(path)}:{os.path.getsize(path)}']
        for c in sums:
            if c in self.crc_idx:
                return self.crc_idx[c], 'checksum'
        if ext in ('.gdi', '.cdi'):
            return 'DC', f'file type {ext}'
        if ext == '.cso':
            return 'PSP', 'file type .cso'
        if ext == '.pbp':
            from .acquired import is_ps1_pbp
            return ('PS1', 'a PlayStation game in it') if is_ps1_pbp(path) else (None, 'a PSP program')
        if GC.PACKED.search(path):
            info = GC.look(path) or {}
            return ('GC', 'disc header') if info.get('Id') else (None, 'a Wii game' if info else 'unknown disc')
        if ext in ('.iso', '.gcm', '.chd'):
            from .acquired import disc_header
            s = disc_header(path) if ext == '.chd' else C.iso_system(path)
            if s:
                return s, 'disc header'
        if ext == '.cue':
            for t in tracks[:4]:   # a TurboGrafx-CD's data is on its second track, after an audio warning
                s = C.iso_system(t)
                if s:
                    return s, 'disc header'
        k = C.to_key(re.sub(r'\s*[\(\[].*$', '', os.path.splitext(leaf(path))[0]))
        if len(self.name_idx.get(k, ())) == 1:
            return next(iter(self.name_idx[k])), 'name'
        return None, 'unknown disc'

    def archive_list(self, path):
        if path.lower().endswith('.zip'):
            return zip_entries(path)
        seven = C.seven_zip()
        if not seven:
            raise RuntimeError('7-Zip (7z) is needed to look inside .7z and .rar archives')
        out, name, size = [], None, 0
        r = subprocess.run([seven, 'l', '-slt', '-ba', path], capture_output=True, text=True, errors='replace')
        for line in r.stdout.splitlines():
            m = re.match(r'^Path = (.+)$', line)
            if m:
                name, size = m.group(1), 0
            elif re.match(r'^Size = (\d+)$', line):
                size = int(line[7:])
            elif re.match(r'^CRC = (\w+)$', line) and name:
                out.append((name, size, line[6:].strip().lower()))
        return out

    def archive_systems(self, path, by_name=True):
        """An archive: the systems of its games by entry (checksum, else type); disc archives by their tracks (else the
        archive's name)."""
        found = {}
        entries = [e for e in self.archive_list(path) if not TEXT_EXT.match(ext_of(e[0]).lower()) and e[1] > 0]
        disc = any(DISC_EXT.match(ext_of(e[0]).lower()) for e in entries)
        for name, size, c in entries:
            ext = ext_of(name).lower()
            if re.match(r'^\.(zip|7z|rar)$', ext):
                found['archive'] = found.get('archive', 0) + 1
                continue
            s = self.crc_idx.get(f'{c}:{size}')
            if not s and not disc:
                s = self.by_ext(ext)
            if not s and disc and ext in ('.gdi', '.cdi'):
                s = 'DC'
            if not s and disc and ext == '.cso':
                s = 'PSP'
            if not s and ext == '.pbp' and path.lower().endswith('.zip'):
                s = packed_pbp_system(path, name)
            if not s and re.match(r'^\.(iso|gcm|rvz|wia|gcz|ciso)$', ext) and (GC.look_in(path, name) or {}).get('Id'):
                s = 'GC'
            if s:
                found[s] = found.get(s, 0) + 1
            elif not disc:
                found['?'] = found.get('?', 0) + 1
        if by_name and disc and not [k for k in found if k not in ('?', 'archive')]:
            k = C.to_key(re.sub(r'\s*[\(\[].*$', '', os.path.splitext(leaf(path))[0]))
            if len(self.name_idx.get(k, ())) == 1:
                found[next(iter(self.name_idx[k]))] = 1
        return found

    def place(self, system, path, rel, how):
        if self.only and system not in self.only:
            return
        self.placements.append({'System': system, 'File': path, 'Rel': rel, 'How': how})

    def folder(self, root, rel_base):
        files = []
        outside = not C.under(root, self.workspace)   # (an archive unpacked into the workspace is sorted from there)
        for r, dirs, fs in os.walk(root):
            dirs.sort(key=str.upper)
            if outside and C.under(r, self.workspace):
                dirs[:] = []
                continue
            files += [os.path.join(r, f) for f in sorted(fs, key=str.upper)]
        keep = []
        for f in files:
            parts = os.path.relpath(f, root).split(os.sep)
            if SKIP_NAMES.match(os.path.splitext(parts[-1])[0]) or any(SKIP_NAMES.match(p) for p in parts[:-1]):
                self.skipped.append(f)
            else:
                keep.append(f)
        files = keep
        used = set()
        # disc sets first, so their track files are not sorted on their own
        for f in files:
            if not re.search(r'\.(cue|gdi)$', f, re.I):
                continue
            tracks = descriptor_files(f)
            if any(not os.path.exists(t) for t in tracks):
                self.unknown.append(f'{f} (track files missing)')
                continue
            s, how = self.disc_system(f, tracks)
            used.add(os.path.normcase(f))
            used |= {os.path.normcase(t) for t in tracks}
            if not s:
                self.unknown.append(f)
                continue
            set_dir = os.path.join(rel_base, os.path.splitext(leaf(f))[0])
            for x in [f] + tracks:
                self.place(s, x, os.path.join(set_dir, leaf(x)), how)
        n = 0
        for f in files:
            if os.path.normcase(f) in used:
                continue
            n += 1
            if n % 200 == 0:
                say(f'  Looked at {n} files...')
            ext = ext_of(f).lower()
            if TEXT_EXT.match(ext):
                continue
            rel = os.path.join(rel_base, os.path.relpath(f, root))
            if re.match(r'^\.(zip|7z|rar)$', ext):
                m = re.search(r'\.part0*(\d+)\.rar$', leaf(f), re.I)
                if m and int(m.group(1)) != 1:
                    continue
                try:
                    found = self.archive_systems(f)
                except Exception as e:
                    self.unknown.append(f'{f} ({e})')
                    continue
                systems = [k for k in found if k not in ('?', 'archive')]
                # a zip holding many cartridge games is unpacked: the other commands read a zip as one game
                set_zip = ext == '.zip' and len(systems) == 1 and not SYS[systems[0]].get('Redump') and found[systems[0]] > 1
                if len(systems) == 1 and 'archive' not in found and not set_zip:
                    self.place(systems[0], f, rel, 'archive contents')
                    if re.search(r'\.part0*1\.rar$', leaf(f), re.I):   # the other parts of a split RAR go with it
                        stem_ = re.sub(r'\.part0*1\.rar$', '', leaf(f), flags=re.I)
                        for part in files:
                            if os.path.dirname(part) == os.path.dirname(f) and part != f and re.match('^' + re.escape(stem_) + r'\.part0*\d+\.rar$', leaf(part), re.I):
                                self.place(systems[0], part, os.path.join(os.path.dirname(rel), leaf(part)), 'archive part')
                elif len(systems) > 1 or 'archive' in found or set_zip:
                    self.unpack_and_sort(f, rel_base, systems + (['archives'] if 'archive' in found else []))
                else:
                    self.unknown.append(f)
                continue
            if DISC_EXT.match(ext) and ext not in ('.cue', '.gdi'):
                s, how = self.disc_system(f, [])
                if not s and ext == '.iso':
                    # a ROM pack burned to disc (folders of zipped games), not a game: unpacked and sorted like an archive
                    # (7-Zip lists no checksums inside an .iso: told by its archives' names)
                    packed = [x for x in self.iso_names(f) if re.search(r'\.(zip|7z|rar)$', x, re.I)]
                    if len(packed) >= 5:
                        self.unpack_and_sort(f, rel_base, [f'{len(packed)} archives'])
                        continue
            else:
                s, how = self.file_system(f)
            if s:
                self.place(s, f, rel, how)
            else:
                self.unknown.append(f)


    def iso_names(self, path):
        """The files in an .iso (names only), or [] when 7-Zip can't read it."""
        seven = C.seven_zip()
        if not seven:
            return []
        r = subprocess.run([seven, 'l', '-slt', '-ba', path], capture_output=True, text=True, errors='replace')
        out, name = [], None
        for line in r.stdout.splitlines():
            if line.startswith('Path = '):
                name = line[7:]
            elif line.startswith('Folder = ') and name:
                if line[9:].strip() != '+':
                    out.append(name)
                name = None
        return out

    def unpack_and_sort(self, f, rel_base, what):
        """An archive (or ROM pack .iso) holding several games or systems: unpacked to the workspace and sorted."""
        if self.a.plan:
            say(f"  {leaf(f)}: holds {', '.join(what)}; would be unpacked and sorted")
            return
        dest = os.path.join(self.unpack_root, uuid.uuid4().hex[:8])
        say(f'  Unpacking {leaf(f)} (it holds several games or systems)')
        seven = C.seven_zip()
        if not seven or not SL.unpack(seven, f, dest):
            self.unknown.append(f'{f} (could not unpack)')
            return
        self.folder(dest, os.path.join(rel_base, os.path.splitext(leaf(f))[0]))


def add_parser(sub):
    p = sub.add_parser('sort-sources', help='Sort any folder of games into one folder per system (links, not copies).',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--path', action='append', required=True, help='The folder(s) to sort (several: repeat, or separate with ;).')
    p.add_argument('--workspace', help='Where to build the sorted view (default: _rom-workspace in the first folder).')
    p.add_argument('--only', action='append', default=[], help='Sort only these systems: ' + ' '.join(SYS) + ' (MD = Mega Drive / Genesis)')
    p.add_argument('--plan', action='store_true', help='Show which system each file belongs to; change nothing.')
    p.add_argument('--forget', action='store_true', help="Remove this folder's folders from your list of folders to build from (sources.txt).")
    p.add_argument('--reconnect', action='store_true',
                   help='Record a workspace sorted before (after moving it, or with a fresh copy of these tools) without sorting '
                        'anything: its system folders go in your list of folders to build from (sources.txt), and entries that point to the old place of this '
                        'folder are moved to the new one.')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    C.apply_dat_options(a)
    paths = []
    for p in a.path:
        paths += [p] if os.path.exists(p) else [x.strip() for x in re.split(r'[;,]', p) if x.strip()]
    roots = []
    for p in paths:
        if not os.path.exists(p):
            raise SystemExit(f'Not found: {p}')
        roots.append(os.path.abspath(p).rstrip('\\/'))
    workspace = os.path.abspath(a.workspace or os.path.join(roots[0], '_rom-workspace')).rstrip('\\/')
    only = [x.upper() for x in C.split_list(a.only)]
    for o in only:
        if o not in SYS:
            raise SystemExit(f"--only: unknown system '{o}'. Use: {', '.join(SYS)}")
    if a.reconnect:
        return reconnect(roots, workspace, only)
    if a.forget:
        before = C.source_list()
        kept = [(s, w) for s, w in before if not C.under(w, workspace) or C.same_path(w, workspace)]
        C.write_source_list(kept)
        say(f'Removed {len(before) - len(kept)} workspace entries from {C.SOURCES_FILE}. The workspace {workspace} was left as it is.')
        return 0
    s = Sorter(a, workspace, only)
    s.load()
    for root in roots:
        say(f'Sorting {root}')
        s.folder(root, '')

    say('')
    for name in sorted({p['System'] for p in s.placements}, key=C.system_rank):
        g = [p for p in s.placements if p['System'] == name]
        hows = {}
        for p in g:
            hows[p['How']] = hows.get(p['How'], 0) + 1
        say(f"  {name:<8} {len(g):>6} files -> {os.path.join(workspace, SYS[name]['Folder'])}   ({', '.join(f'{n} by {h}' for h, n in hows.items())})")
    if s.skipped:
        say(f"  Skipped {len(s.skipped)} files of bad dumps, overdumps, trainers, sound rips or emulators: {', '.join(leaf(x) for x in s.skipped[:6])}")
    if s.unknown:
        say(f'  {len(s.unknown)} files of unknown system, left out:')
        for u in s.unknown[:15]:
            say(f'    {u}')
        if len(s.unknown) > 15:
            say(f"    ... and {len(s.unknown) - 15} more (see {os.path.join(workspace, '_unknown files.txt')})")
    if a.plan:
        say('\nPreview only: nothing was linked or recorded.')
        return 0

    C.mkdir(workspace)
    with open(os.path.join(workspace, '_unknown files.txt'), 'w', encoding='utf-8') as f:
        f.write(''.join(u + '\n' for u in s.unknown))
    copied = linked = already = 0
    wanted = set()
    for p in s.placements:
        dest = os.path.join(workspace, SYS[p['System']]['Folder'], p['Rel'])
        wanted.add(os.path.normcase(dest))
        if os.path.exists(dest):
            already += 1
            continue
        C.mkdir(os.path.dirname(dest))
        if C.under(p['File'], s.unpack_root):
            SL.move(p['File'], dest)
            copied += 1
            continue
        try:
            os.link(p['File'], dest)
            linked += 1
        except OSError:
            SL.copy(p['File'], dest, True)
            copied += 1
    # links to files that are gone, in the system folders this run looked at
    removed = 0
    for name in sorted({p['System'] for p in s.placements}, key=C.system_rank):
        d = os.path.join(workspace, SYS[name]['Folder'])
        for r, _, fs in os.walk(d):
            for f in fs:
                full = os.path.join(r, f)
                if os.path.normcase(full) not in wanted:
                    os.remove(full)
                    removed += 1
    shutil.rmtree(s.unpack_root, ignore_errors=True)
    say(f'\nWorkspace: {workspace}')
    say(f'  {linked} linked, {copied} copied (no hard links on this drive, or unpacked from a mixed archive), {already} already there, {removed} old links removed')
    # record the system folders as sources
    lst = C.source_list()
    for name in sorted({p['System'] for p in s.placements}, key=C.system_rank):
        d = os.path.join(workspace, SYS[name]['Folder'])
        if not any(sy == name and w == d for sy, w in lst):
            lst.append((name, d))
            say(f'  Recorded as a {name} source: {d}')
    C.write_source_list(lst)
    write_notes(workspace, roots[0])
    say('Next: romtools update (with your usual switches) builds or updates those systems.')
    say(keep_note(workspace, roots[0]))
    return 0


def keep_note(workspace, root):
    return (f'\nKeep {workspace}: it is your sorted games, including the ones unpacked from multi-game packs, so making it again '
            f'means sorting everything again. Your list of folders to build from ({C.SOURCES_FILE}) tells the builds where it is. '
            f'Moved it, or installed a fresh copy of these tools? Run: romtools sort-sources --path "{root}" --reconnect '
            f'(seconds, nothing is sorted again).')


def write_notes(workspace, root):
    """_READ ME.txt and _sources.txt in the workspace: what it is, and its lines of the sources file."""
    mine = [(sy, w) for sy, w in C.source_list() if C.under(w, workspace) and not C.same_path(w, workspace)]
    readme = f"""This folder was made by Kid-Boffo's ROM Utilities (sort-sources, or "Folders to build from" in the window).

What it is: your games from {root}, sorted into one folder per system. Most files are hard links to your
own files (on NTFS they take no extra space); games unpacked from multi-game packs are real files kept here.

Why keep it: the builds read your games from here. Making it again means sorting (and unpacking) everything
again, which for big packs can take hours. It is safe to back up or move with the folder above it.

How the builds find it: through your list of folders to build from, {C.SOURCES_FILE}
(_sources.txt here is a copy of this folder's lines in it).

Moved it to another drive or folder, or installed a fresh copy of the tools? Record it again in seconds,
without sorting anything:
    romtools sort-sources --path "<the folder above this one>" --reconnect
    (in the window: Reconnect, next to Folders to build from)

Want the space back? romtools sort-sources --path "<the folder above this one>" --forget, then delete
this folder. Your own files above it are never touched.
"""
    try:
        with open(os.path.join(workspace, '_READ ME.txt'), 'w', encoding='utf-8', newline='\r\n') as f:
            f.write(readme)
        with open(os.path.join(workspace, '_sources.txt'), 'w', encoding='utf-8', newline='\r\n') as f:
            f.write('# This workspace\'s lines of your list of folders to build from (a copy; the builds read ' + C.SOURCES_FILE + ').\n')
            f.write('# --reconnect writes them again from the folders here, wherever this folder now is.\n')
            f.write(''.join(f'{sy} {w}\n' for sy, w in mine))
    except OSError as e:
        C.warn(f'Could not write the notes in {workspace}: {e}')


def moved_to(old, root):
    """Where a recorded folder that isn't there any more would be if its sets folder moved to root: the part after
    the last folder named like root's, put under root (C:\\old\\ROM dump\\SNES -> F:\\ROM dump\\SNES)."""
    parts = re.split(r'[\\/]+', old)
    name = leaf(root).lower()
    for i in range(len(parts) - 1, -1, -1):
        if parts[i].lower() == name and i < len(parts) - 1:
            new = os.path.join(root, *parts[i + 1:])
            if os.path.exists(new):
                return new
    return None


def reconnect(roots, workspace, only):
    """--reconnect: records a workspace sorted before, and moves entries that point to this folder's old place."""
    if not os.path.isdir(workspace):
        raise SystemExit(f'No workspace at {workspace}: nothing was sorted there yet. Sort it first (without --reconnect).')
    lst = C.source_list()
    out, moved, added = [], 0, 0
    for sy, w in lst:
        if not os.path.exists(w):
            new = next((n for n in (moved_to(w, r) for r in roots) if n), None)
            if new and not any(sy == s2 and C.same_path(new, w2) for s2, w2 in lst + out):
                say(f'  Moved {sy}: {w} -> {new}')
                out.append((sy, new))
                moved += 1
                continue
        out.append((sy, w))
    for name, info in SYS.items():
        if only and name not in only:
            continue
        d = os.path.join(workspace, info['Folder'])
        if os.path.isdir(d) and not any(sy == name and C.same_path(w, d) for sy, w in out):
            out.append((name, d))
            say(f'  Recorded as a {name} source: {d}')
            added += 1
    gone = [(sy, w) for sy, w in out if not os.path.exists(w)]
    C.write_source_list(out)
    write_notes(workspace, roots[0])
    say(f'\nReconnected {workspace}: {C.many(added, "folder", sep="")} recorded, {moved} moved to their new place, nothing sorted again.')
    for sy, w in gone:
        C.warn(f'{sy} game set still not found: {w} (on a drive that is not plugged in? Else correct or remove it in {C.SOURCES_FILE})')
    say(keep_note(workspace, roots[0]))
    return 0
