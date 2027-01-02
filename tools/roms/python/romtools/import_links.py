"""import-links: downloads games from links you give and adds them to the collection.

Only for files you may download (your own uploads, free homebrew, public domain). Each download is
unpacked if needed, each game's system worked out (by checksum, else file type), and moved to
<acquired folder>/<system>/Links <date>/, then added to the curated folder (clean-roms / clean-discs
in add mode), with cover art and the missing list updated. Links already imported are skipped
(log: romtools/reports/link-imports.csv) unless --force.
"""

import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
import uuid
import zlib

from . import common as C
from . import slow as SL
from .common import say, warn
from .clean_roms import ext_of, leaf, zip_entries
from .slow import file_crc  # noqa: F401

SYSTEMS = {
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
}
# Disc systems: a download is kept whole (an archive, or a .chd/.iso/.gdi) and added by clean-discs
DISC_SYSTEMS = {
    'PS1': {'Folder': 'PlayStation', 'Dat': 'Sony - PlayStation (Redump)'},
    'PS2': {'Folder': 'PlayStation 2', 'Dat': 'Sony - PlayStation 2 (Redump)'},
    'PSP': {'Folder': 'PlayStation Portable', 'Dat': 'Sony - PlayStation Portable (Redump)'},
    'SAT': {'Folder': 'Saturn', 'Dat': 'Sega - Saturn (Redump)'},
    'PCECD': {'Folder': 'TurboGrafx-CD', 'Dat': 'NEC - PC Engine CD & TurboGrafx CD (Redump)'},
    'SCD': {'Folder': 'Sega CD', 'Dat': 'Sega - Mega CD & Sega CD (Redump)'},
    '3DO': {'Folder': '3DO', 'Dat': 'Panasonic - 3DO Interactive Multiplayer (Redump)'},
    'NGCD': {'Folder': 'Neo Geo CD', 'Dat': 'SNK - Neo Geo CD (Redump)'},
    'GC': {'Folder': 'GameCube', 'Dat': 'Nintendo - GameCube (Redump)'},
    'DC': {'Folder': 'Dreamcast', 'Dat': 'Sega - Dreamcast (Redump)'},
}
DISC_EXT = re.compile(r'^\.(cue|gdi|iso|gcm|rvz|wia|gcz|ciso|chd|cso|cdi|pbp)$', re.I)
TEXT_EXT = re.compile(r'^\.(txt|nfo|diz|sfv|md5|sha1|png|jpg|jpeg|gif|htm|html|url|pdf|exe|dll|ini|cfg)$', re.I)
LOG_COLUMNS = ['Url', 'Time', 'File', 'System', 'Result']


def crc(data):
    return format(zlib.crc32(data) & 0xFFFFFFFF, '08x')


def archive_list(path):
    """{name: (crc, size)} of the files in an archive."""
    if path.lower().endswith('.zip'):
        return {n: (c, s) for n, s, c in zip_entries(path)}
    seven = C.seven_zip()
    if not seven:
        raise RuntimeError(f'7-Zip (7z) is needed to look inside {leaf(path)}')
    out, name, size = {}, None, 0
    r = subprocess.run([seven, 'l', '-slt', '-ba', path], capture_output=True, text=True, errors='replace')
    for line in r.stdout.splitlines():
        m = re.match(r'^Path = (.+)$', line)
        if m:
            name, size = m.group(1), 0
        elif re.match(r'^Size = (\d+)$', line):
            size = int(line[7:])
        elif re.match(r'^CRC = (\w+)$', line) and name:
            out[name] = (line[6:].strip().lower(), size)
    return out


def safe_file_name(name):
    n = re.sub(r'[\\/:*?"<>|]', '_', name).strip().rstrip('.')
    return n or 'download.bin'


def download_name(resp, link):
    """A file name for a download: from the server, else from the link."""
    cd = resp.headers.get('Content-Disposition') or ''
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd, re.I)
    if m:
        return urllib.parse.unquote(m.group(1))
    m = re.search(r'filename="?([^";]+)"?', cd, re.I)
    if m:
        return m.group(1)
    path = urllib.parse.urlparse(resp.geturl() or link).path
    return urllib.parse.unquote(path.split('/')[-1]) or 'download.bin'


class Importer:
    def __init__(self, a):
        self.a = a
        self.only = (a.only or '').upper()
        self._crc = self._disc = None

    def crc_index(self):
        if self._crc is None:
            C.update_dats()
            idx = {}
            for name, s in SYSTEMS.items():
                for f in [x for x in (C.find_dat(d) for d in s['Dats']) if x] + C.extra_dat_files(name):
                    for g in C.parse_dat(f).findall('game'):
                        for rom in g.findall('rom'):
                            if rom.get('crc'):
                                idx[f"{rom.get('crc').lower()}:{rom.get('size')}"] = name
            self._crc = idx
        return self._crc

    def disc_index(self):
        if self._disc is None:
            C.update_dats()
            idx = {}
            for name, s in DISC_SYSTEMS.items():
                for f in [x for x in [C.find_dat(s['Dat'])] if x] + C.extra_dat_files(name):
                    for g in C.parse_dat(f).findall('game'):
                        for rom in g.findall('rom'):
                            if rom.get('crc') and not re.search(r'\.(cue|gdi)$', rom.get('name', ''), re.I):
                                idx[f"{rom.get('crc').lower()}:{rom.get('size')}"] = name
            self._disc = idx
        return self._disc

    def disc_system(self, path):
        """For a disc download: (system, how); None when it is not one."""
        if self.only and self.only not in DISC_SYSTEMS:
            return None
        ext = ext_of(path).lower()
        if re.match(r'^\.(zip|7z|rar)$', ext):
            lst = archive_list(path)
            exts = [ext_of(n).lower() for n in lst]
            if not any(DISC_EXT.match(e) for e in exts):
                return None
            sums = [f'{c}:{s}' for c, s in lst.values()]
        elif DISC_EXT.match(ext):
            exts = [ext]
            sums = [f'{file_crc(path)}:{os.path.getsize(path)}'] if ext in ('.iso', '.gcm') else []
        else:
            return None
        if self.only:
            return self.only, '--only'
        idx = self.disc_index()
        for c in sums:
            if c in idx:
                return idx[c], 'checksum'
        for x in ('.gdi', '.cdi'):
            if x in exts:
                return 'DC', f'extension {x}'
        if ext == '.pbp':
            from .acquired import is_ps1_pbp
            return ('PS1', 'a PlayStation game in it') if is_ps1_pbp(path) else (None, 'a PSP program, not a game this tool sorts')
        if '.cso' in exts:
            return 'PSP', 'extension .cso'
        from . import gc_files as GC
        if GC.PACKED.search(path):
            info = GC.look(path) or {}
            return ('GC', 'disc header') if info.get('Id') else (None, 'a Wii game, which these tools don\'t sort' if info else 'a disc image that can\'t be read')
        if re.match(r'^\.(zip|7z|rar)$', ext):
            if any((GC.look_in(path, n) or {}).get('Id') for n in lst if re.search(r'\.(iso|gcm|rvz|wia|gcz|ciso)$', n, re.I)):
                return 'GC', 'disc header'
        if ext in ('.iso', '.gcm', '.chd'):
            from .acquired import disc_header
            s = disc_header(path) if ext == '.chd' else C.iso_system(path)
            if s:
                return s, 'disc header'
        return None, 'disc image of unknown system (use --only PS2, --only PSP, --only SAT, --only DC, --only PCECD, --only SCD, --only 3DO, --only NGCD or --only GC)'

    def rom_system(self, path):
        """The system a ROM file belongs to, and how that was decided."""
        if self.only:
            return self.only, '--only'
        idx = self.crc_index()
        ext = ext_of(path).lower()
        inner, crcs = path, []
        if ext == '.zip':
            lst = archive_list(path)
            roms = sorted([n for n in lst if not TEXT_EXT.match(ext_of(n).lower())], key=lambda n: -lst[n][1])
            if roms:
                inner = roms[0]
                crcs.append(f'{lst[inner][0]}:{lst[inner][1]}')
        elif os.path.getsize(path) > 128 * 2**20:
            crcs.append(f'{file_crc(path)}:{os.path.getsize(path)}')   # a big game (3DS: up to 4 GB), read a piece at a time
        else:
            with open(path, 'rb') as f:
                b = f.read()
            crcs.append(f'{crc(b)}:{len(b)}')
            if len(b) > 16 and b[:4] == b'NES\x1a':
                crcs.append(f'{crc(memoryview(b)[16:])}:{len(b) - 16}')
            if len(b) % 1024 == 512:
                crcs.append(f'{crc(memoryview(b)[512:])}:{len(b) - 512}')
        for c in crcs:
            if c in idx:
                return idx[c], 'checksum'
        ie = ext_of(inner).lower()
        for name, s in SYSTEMS.items():
            if re.match(s['Ext'], ie, re.I):
                return name, f'extension {ie}'
        if ie == '.bin' and ext != '.zip':
            with open(path, 'rb') as f:
                b = f.read(0x110)
            if len(b) > 0x104 and b[0x100:0x104] == b'SEGA':
                return 'MD', 'Sega header'
        return None, 'unknown'

    def expand(self, path, work, depth=0):
        """The games in a download: the file itself, or what it unpacks to."""
        ext = ext_of(path).lower()
        if not re.match(r'^\.(zip|7z|rar)$', ext):
            return [] if TEXT_EXT.match(ext) else [path]
        lst = archive_list(path)
        roms = [n for n in lst if not TEXT_EXT.match(ext_of(n).lower())]
        if ext == '.zip' and len(roms) == 1 and not re.match(r'^\.(zip|7z|rar)$', ext_of(roms[0]), re.I):
            return [path]
        out = os.path.join(work, f'x{depth}-' + os.path.splitext(leaf(path))[0])
        seven = C.seven_zip()
        if not seven:
            raise RuntimeError(f'7-Zip (7z) is needed to unpack {path}')
        if not SL.unpack(seven, path, out):
            raise RuntimeError(f'7-Zip could not unpack {leaf(path)}')
        found = []
        for r, _, fs in os.walk(out):
            for f in sorted(fs):
                full = os.path.join(r, f)
                if depth < 2:
                    found += self.expand(full, work, depth + 1)
                elif not TEXT_EXT.match(ext_of(f).lower()):
                    found.append(full)
        return found


def add_parser(sub):
    p = sub.add_parser('import-links', help='Download games from links you give and add them to the collection.',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--url', action='append', default=[], help='Links (several: repeat, or separate with commas or spaces).')
    p.add_argument('--url-file', help='A text file of links, one per line (# for notes).')
    p.add_argument('--only', default='', type=str.upper, choices=[''] + list(SYSTEMS) + list(DISC_SYSTEMS),
                   help='Every link is a game of this system (skips identifying). MD = Mega Drive / Genesis.')
    p.add_argument('--plan', action='store_true', help='Download and identify, but move and add nothing.')
    p.add_argument('--force', action='store_true', help='Import links again even if imported before.')
    C.add_region_args(p)
    for flag in ('hacks', 'translations', 'prototypes', 'unlicensed', 'homebrew'):
        p.add_argument(f'--drop-{flag}', action='store_true', help=f'Leave out {flag}.')
    C.add_keep_args(p)
    p.add_argument('--no-zip', action='store_true', help='Copy ROM files as they are instead of zipping them.')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    C.require_target()
    if not C.ACQUIRED_ROOT or not os.path.isdir(C.ACQUIRED_ROOT):
        raise SystemExit(f"Downloads are filed in your folder for games you got, and {C.acquired_where() if not C.ACQUIRED_ROOT else C.ACQUIRED_ROOT + ' is not there (is the drive attached?)'}. "
                         'Choose an existing one in the window (Add games tab), or set ROM_ACQUIRED.')
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    order = C.apply_region_options(a)
    staging = os.path.join(C.WORK_ROOT, 'links')
    log_path = os.path.join(C.REPORT_DIR, 'link-imports.csv')
    links = []
    for u in a.url:
        links += [x.strip() for x in re.split(r'[,\s]+', u) if x.strip()]
    if a.url_file:
        if not os.path.exists(a.url_file):
            raise SystemExit(f'--url-file not found: {a.url_file}')
        with open(a.url_file, encoding='utf-8-sig') as f:
            links += [l.strip() for l in f if l.strip() and not l.strip().startswith('#')]
    if not links:
        raise SystemExit('No links: give --url and/or --url-file.')
    for u in links:
        if not re.match(r'^https?://', u, re.I):
            raise SystemExit(f'Not a web link: {u}')
    log = C.read_csv(log_path) if os.path.exists(log_path) else []
    done = {r['Url'] for r in log if r.get('Result') == 'imported'}
    imp = Importer(a)
    batch = 'Links ' + dt.datetime.now().strftime('%Y-%m-%d %H%M%S')
    placed = {}
    for n, link in enumerate(links, 1):
        if not a.force and link in done:
            say(f'[{n}/{len(links)}] already imported: {link}')
            continue
        say(f'[{n}/{len(links)}] {link}')
        work = os.path.join(staging, uuid.uuid4().hex[:8])
        C.mkdir(work)
        entry = {'Url': link, 'Time': dt.datetime.now().strftime('%Y-%m-%dT%H:%M:%S'), 'File': '', 'System': '', 'Result': ''}
        try:
            tmp = os.path.join(work, 'download.part')
            req = urllib.request.Request(link, headers={'User-Agent': 'rom-tools/1.0'})
            with urllib.request.urlopen(req, timeout=300) as resp, open(tmp, 'wb') as f:
                SL.pour(resp, f, int(resp.headers.get('Content-Length') or 0), 'Downloading', eta=True)
                name = safe_file_name(download_name(resp, link))
                ctype = resp.headers.get('Content-Type') or ''
            with open(tmp, 'rb') as f:
                head = f.read(256)
            if 'text/html' in ctype.lower() and re.search(rb'<(!doctype|html)', head, re.I):
                raise RuntimeError('the link gave a web page, not a file (it may need a sign-in or a click-through)')
            file = os.path.join(work, name)
            os.replace(tmp, file)
            entry['File'] = name
            say(f'  Downloaded {name} ({os.path.getsize(file) / 1048576:.1f} MB)')
            disc = imp.disc_system(file)
            roms = [file] if disc else imp.expand(file, work)
            if not roms:
                raise RuntimeError('no ROM inside')
            here = []
            for rom in roms:
                sys_, how = disc if disc else imp.rom_system(rom)
                lf = leaf(rom)
                if not sys_:
                    dest = os.path.join(C.ACQUIRED_ROOT, '_unsorted')
                    say(f'  ? {lf} : could not tell which system; left in {dest}')
                else:
                    folder = (DISC_SYSTEMS.get(sys_) or SYSTEMS[sys_])['Folder']
                    dest = os.path.join(C.ACQUIRED_ROOT, folder, batch)
                    say(f'  {lf} -> {sys_} ({how})')
                    here.append(sys_)
                if a.plan:
                    continue
                C.mkdir(dest)
                target, k = os.path.join(dest, lf), 2
                while os.path.exists(target):
                    target = os.path.join(dest, f'{os.path.splitext(lf)[0]} ({k}){os.path.splitext(lf)[1]}')
                    k += 1
                SL.move(rom, target)
                if sys_:
                    placed[sys_] = dest
            entry['System'] = ' '.join(sorted(set(here)))
            entry['Result'] = 'planned' if a.plan else 'imported' if here else 'unsorted'
        except Exception as e:
            entry['Result'] = f'failed: {e}'
            warn(f'  {e}')
        finally:
            if not a.plan:
                shutil.rmtree(work, ignore_errors=True)
        log.append(entry)
    C.mkdir(os.path.dirname(log_path))
    C.write_csv(log_path, log, LOG_COLUMNS)
    if a.plan:
        say(f'\nPreview only: nothing was moved or added. Downloads are in {staging}')
        return 0

    passed = [f'--{f.replace("_", "-")}' for f in ('drop_hacks', 'drop_translations', 'drop_prototypes', 'drop_unlicensed', 'drop_homebrew', 'no_zip') if getattr(a, f)]
    passed += [f'--drop-{c.lower()}' for c in C.CATEGORIES if getattr(a, f'drop_{c.lower()}')]
    passed += (['--drop-all'] if a.drop_all else []) + (['--drop-multipacks'] if a.drop_multipacks else [])
    dat = ['--keep-title-file', C.O.keep_title_file, '--dat-path', C.O.dat_dir, '--max-age-days', str(C.O.max_age_days), '--extra-dat-file', C.O.extra_dat_file]
    passed += dat + ['--region-order', ','.join(order)]
    missing_args = [x for x in passed if x not in ('--drop-hacks', '--drop-translations', '--drop-prototypes', '--no-zip')]
    for sys_, where in placed.items():
        C.box(sys_)
        say('  Adding what was downloaded')
        is_disc = sys_ in DISC_SYSTEMS
        tool = 'clean-discs' if is_disc else 'clean-roms'
        curated = os.path.join(C.CURATED_ROOT, (DISC_SYSTEMS.get(sys_) or SYSTEMS[sys_])['Folder'])
        if not os.path.exists(os.path.join(curated, '_cleanup report.csv')):
            say(f'  {curated} is not built yet: run romtools {tool} --mode copy --only {sys_} (it reads {where} too)')
            continue
        if is_disc:
            # clean-discs reads <acquired>/<system> every time, so the batch folder is already a source
            C.run_tool(['clean-discs', '--mode', 'add', '--only', sys_] + [x for x in passed if x not in ('--drop-hacks', '--no-zip')], under=sys_)
        else:
            C.run_tool(['clean-roms', '--mode', 'add', '--only', sys_, '--add-source', where] + passed, under=sys_)
        C.run_tool(['cover-art', '--only', sys_] + dat[2:], under=sys_)
        C.run_tool(['find-missing', '--only', sys_, '--no-add'] + missing_args, under=sys_)
        say('  Cover art and missing list updated')
    say(f'\nLog: {log_path}')
    return 0
