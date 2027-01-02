"""clean-arcade: builds the arcade games (MAME, FinalBurn Neo, Atomiswave and Naomi sets) into <target>/Arcade.

Arcade ROMs only run on the emulator version they were made for, so games are rebuilt by checksum
from whatever MAME sets you have (any version), for the emulators handhelds and RetroArch use:

  FinalBurn Neo     <target>/Arcade/FBNeo
  MAME 2003-Plus    <target>/Arcade/MAME 2003-Plus (sound samples in its samples folder)
  Flycast           <target>/Arcade/Atomiswave (Sammy's and Sega's Atomiswave, 2003 to 2009: Metal Slug 6...)
                    <target>/Arcade/Naomi and <target>/Arcade/Naomi 2 (Sega, 1998 to 2009: Marvel vs. Capcom 2, Ikaruga...)

Each game goes to one of them, never both: FinalBurn Neo when it runs the game and every file it
needs was found, else MAME 2003-Plus (vector games, and FBNeo games marked imperfect or without
sound, prefer MAME 2003-Plus). Atomiswave and Naomi games run on neither, only on Flycast. One version of each game: the official one in your best region.
BIOS sets (neogeo.zip, pgm.zip, awbios.zip, naomi.zip...) are built next to the games that need them. Zips keep MAME's
short names (sf2.zip): the emulators and front ends need them. A Naomi game that came on a GD-ROM is a small zip and its
disc, a .chd, in a folder with the zip's name (ikaruga.zip and ikaruga/gdl-0010.chd): the emulator looks for it there.

Left out: games none of these emulators runs well, games missing files, BIOS-only and non-game machines
(utilities, electromechanical, print club), games needing a CHD disk image (but for the Naomi's), and what your rules
leave out (bootlegs with --drop-unlicensed, --drop-hacks, --drop-prototypes, and the categories:
casino and mahjong are Board, light gun, whac-a-mole and dance or drum cabinets are Hardware).

Sources: lines starting ARCADE in your sources file (folders of zips, or .rar/.7z archives of
them, unpacked to the workspace once), and the arcade folders in your acquired folders (Arcade,
CPS1, NeoGeo, MAME...). The zips already in <target>/Arcade count too, so nothing is forgotten when
a set you added from is gone.

  plan  (default) writes romtools/reports/ARCADE.csv only: what would be built and why
  copy  builds <target>/Arcade from that plan (the folder must not exist yet)
  add   writes the games not in <target>/Arcade yet (new sets you added); nothing is removed.
        With --quick-add only your acquired folders are read (find-missing and the window use it)
"""

import json
import os
import re
import shutil
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import zlib

from . import common as C
from . import flycast_sets as FS
from . import naomi_sets as NS
from . import slow as SL
from . import rewind as RW
from . import rollup as RO
from . import swap as SW
from . import tally as TL
from .clean_roms import zip_entries
from .common import I, say, warn

FOLDER = 'Arcade'
EMULATORS = {'FBNeo': 'FBNeo', 'MAME': 'MAME 2003-Plus', 'AW': 'Atomiswave', 'NAOMI': 'Naomi', 'NAOMI2': 'Naomi 2'}   # (the folder of each in Arcade)
MAME_REPO = 'libretro/mame2003-plus-libretro'
MAME_PATH = 'metadata/mame2003-plus.xml'
MAME_ZIP_PATH = 'metadata/mame2003-plus-roms.zip'
MAME_URL = f'https://raw.githubusercontent.com/{MAME_REPO}/{{ref}}/{{path}}'
CATVER_URL = f'https://raw.githubusercontent.com/{MAME_REPO}/master/metadata/catver.ini'
FBNEO_URL = 'https://raw.githubusercontent.com/libretro/FBNeo/master/dats/FinalBurn%20Neo%20(ClrMame%20Pro%20XML,%20Arcade%20only).dat'

# catver.ini genres -> the rule categories (by the genre names common.CATEGORIES knows)
_GENRES = [
    (r'^(Casino|Gambling|Tabletop|Slot Machine|Medal Game)\b|^Sports / Cards', 'Board'),
    (r'^Puzzle\b', 'Puzzle'),
    (r'^Quiz\b', 'Quiz'),
    (r'^Driving\b', 'Racing'),
    (r'^Sports\b', 'Sports'),
    (r'^Shooter / Gun\b', 'Lightgun Shooter'),
    (r'^(Whac-A-Mole|Music Game / (Dance|Instruments))\b', 'Special Controls'),
]
# never games: left out whatever the rules
_NOT_GAMES = re.compile(r'^(System|Utilities|Electromechanical)\b|^Misc\. / (Print Club|Shoot Photos)', I)
_REGIONS = {'us': 'USA', 'usa': 'USA', 'america': 'USA', 'world': 'World', 'japan': 'Japan', 'jpn': 'Japan',
            'euro': 'Europe', 'europe': 'Europe', 'uk': 'Europe', 'germany': 'Europe', 'france': 'Europe', 'italy': 'Europe',
            'spain': 'Europe', 'asia': 'Asia', 'korea': 'Korea', 'taiwan': 'Taiwan', 'hispanic': 'Other', 'brazil': 'Other',
            'china': 'China', 'hong kong': 'Asia'}
ARCHIVES = re.compile(r'\.(rar|7z|iso)$', I)
# Program packages that come with some MAME packs (emulator builds, installers): never unpacked or read.
# Anti-virus software may flag old builds; the tools never run anything from your folders either way.
PROGRAMS = ['*Ejecutables*', '*Executables*', '*Emulator*', '*Binaries*', '*.exe*', '*_bin_*', '*bin_vc*', '*setup*', '*install*', '*.7z.zip']


# ------------------------------------------------------------------ databases
def _fetch(url, to, label):
    """Downloads a database when missing or older than --max-age-days. False when it could not be had."""
    if os.path.exists(to) and not C.stale(to, C.O.max_age_days) and not C.O.refresh_dats:
        return True
    say(f'  Downloading {label}')
    try:
        C.download(url, to + '.part')
        os.replace(to + '.part', to)
        return True
    except OSError as e:
        warn(f'  Could not download {label}: {e}' + (' (using the copy from before)' if os.path.exists(to) else ''))
        return os.path.exists(to)


def _complete_xml(path):
    with open(path, 'rb') as f:
        f.seek(max(0, os.path.getsize(path) - 64))
        return b'</mame>' in f.read()


def _mame_copies():
    """Where the MAME 2003-Plus list may be, newest first: (its address, the commit, or master). Since 2026-12-30 it is in a zip."""
    for path in (MAME_ZIP_PATH, MAME_PATH):
        yield MAME_URL.format(ref='master', path=path), 'master'
    for path in (MAME_ZIP_PATH, MAME_PATH):
        req = urllib.request.Request(f'https://api.github.com/repos/{MAME_REPO}/commits?path={path}&per_page=15', headers={'User-Agent': 'rom-tools/1.0'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                refs = [c['sha'] for c in json.load(r)][1:]   # (the first is what master has now, or the commit that took it away)
        except (OSError, ValueError):
            continue
        for ref in refs:
            yield MAME_URL.format(ref=ref, path=path), ref


def _unzip_list(path):
    """Puts the list inside a downloaded zip in the zip's place; False when the zip is damaged or holds no list."""
    try:
        with zipfile.ZipFile(path) as z:
            name = next((n for n in z.namelist() if n.lower().endswith('.xml')), None)
            if not name:
                return False
            with z.open(name) as src, open(path + '.xml', 'wb') as dst:
                shutil.copyfileobj(src, dst)
        os.replace(path + '.xml', path)
        return True
    except (zipfile.BadZipFile, EOFError, zlib.error):
        return False
    finally:
        if os.path.exists(path + '.xml'):
            os.remove(path + '.xml')


def mame_xml(folder):
    """MAME 2003-Plus's own game list. Some uploads of it are cut short, and it has moved before: then the newest complete one in
    its history."""
    to = os.path.join(folder, 'mame2003-plus.xml')
    if os.path.exists(to) and _complete_xml(to) and not C.stale(to, C.O.max_age_days) and not C.O.refresh_dats:
        return to
    say('  Downloading the MAME 2003-Plus game list')
    part = to + '.part'
    try:
        why = 'every recent copy is cut short'
        for url, ref in _mame_copies():
            try:
                C.download(url, part)
            except urllib.error.HTTPError as e:   # (not there any more: the next one may be)
                why = e
                continue
            if (not url.endswith('.zip') or _unzip_list(part)) and _complete_xml(part):
                os.replace(part, to)
                if ref != 'master':
                    say(f'    (the newest one could not be used; using the complete one from commit {ref[:10]})')
                return to
        raise OSError(why)
    except OSError as e:
        if os.path.exists(part):
            os.remove(part)
        if os.path.exists(to) and _complete_xml(to):
            warn(f'  Could not download the MAME 2003-Plus game list ({e}); using the copy from before')
            return to
        raise RuntimeError(f'No MAME 2003-Plus game list: {e}')


class Game:
    __slots__ = ('emu', 'name', 'desc', 'year', 'maker', 'cloneof', 'romof', 'sampleof', 'bios', 'status', 'comment',
                 'vector', 'disk', 'roms', 'order', 'disc', 'extra')

    def __init__(self, emu, order):
        self.emu, self.order = emu, order
        self.cloneof = self.romof = self.sampleof = self.comment = ''
        self.bios = self.vector = self.disk = False
        self.status = 'good'
        self.roms = []
        self.disc, self.extra = None, []   # a Naomi game's GD-ROM: (its name, SHA-1); files it starts without


def read_games(path, emu):
    """Games of a MAME-style XML list: name -> Game. Roms: (name, size, crc, bios-option)."""
    games = {}
    n = 0
    for _, el in ET.iterparse(path):
        if el.tag != 'game':
            continue
        g = Game(emu, n)
        n += 1
        g.name = el.get('name')
        g.cloneof, g.romof, g.sampleof = el.get('cloneof') or '', el.get('romof') or '', el.get('sampleof') or ''
        g.bios = el.get('isbios') == 'yes' or el.get('runnable') == 'no'
        g.desc = (el.findtext('description') or g.name).strip()
        g.year = (el.findtext('year') or '').strip()
        g.maker = (el.findtext('manufacturer') or '').strip()
        g.comment = (el.findtext('comment') or '').strip()
        d = el.find('driver')
        if d is not None:
            g.status = d.get('status') or 'good'
        v = el.find('video')
        g.vector = v is not None and (v.get('type') or v.get('screen')) == 'vector'
        g.disk = el.find('disk') is not None
        for r in el.findall('rom'):
            if r.get('status') == 'nodump' or not r.get('crc'):
                continue
            g.roms.append((r.get('name'), int(r.get('size') or 0), r.get('crc').lower(), r.get('bios') or ''))
        games[g.name] = g
        el.clear()
    return games


def atomiswave_games():
    """The Atomiswave's games and its BIOS set, as read_games gives them."""
    games = {}
    for n, (name, parent, desc, year, maker, _, roms) in enumerate([*FS.ATOMISWAVE, (FS.BIOS[0], '', FS.BIOS[1], '', '', '', FS.BIOS[2])]):
        g = games[name] = Game('AW', n)
        g.name, g.cloneof, g.desc, g.year, g.maker = name, parent, desc, year, maker
        g.bios = name == FS.BIOS[0]
        g.romof = '' if g.bios else parent or FS.BIOS[0]
        g.comment = 'prototype' if '(prototype)' in desc else ''
        g.roms = [(f, size, crc, '') for f, size, crc in roms]
    return games


def naomi_games(emu):
    """The games of the Naomi ('NAOMI') or the Naomi 2 ('NAOMI2') and their BIOS sets, as read_games gives them."""
    games = {}
    for n, (name, parent, desc, year, maker, _, bios, disc, roms) in enumerate(NS.NAOMI if emu == 'NAOMI' else NS.NAOMI2):
        g = games[name] = Game(emu, n)
        g.name, g.cloneof, g.romof, g.desc, g.year, g.maker, g.disc = name, parent, bios, desc, year, maker, disc
        g.roms = [(f[0], f[1], f[2], '') for f in roms if len(f) == 3]
        g.extra = [(f[0], f[1], f[2], '') for f in roms if len(f) > 3]
    for name in sorted({g.romof for g in games.values()}):
        g = games[name] = Game(emu, len(games))
        g.name, g.bios, g.desc, g.roms = name, True, NS.BIOS[name][0], [(*f, '') for f in NS.BIOS[name][1]]
    return games


def flycast_games():
    """{emulator: its games} for the three machines Flycast runs."""
    return {'AW': atomiswave_games(), 'NAOMI': naomi_games('NAOMI'), 'NAOMI2': naomi_games('NAOMI2')}


DISCS = {x[7][0]: x[7][1] for x in NS.NAOMI + NS.NAOMI2 if x[7]}   # a Naomi GD-ROM's name -> the SHA-1 in MAME's .chd of it


def naomi_disc(path):
    """The name of the Naomi GD-ROM a .chd is by its file name ('gdl-0010'), or ''."""
    base, ext = os.path.splitext(os.path.basename(path.replace('\\', '/')).lower())
    return base if ext == '.chd' and base in DISCS else ''


def chd_says(path):
    """The SHA-1 a .chd has in its header; '' for an old kind that has none there. None when it is no .chd, or cut short."""
    try:
        with open(path, 'rb') as f:
            h = f.read(124)
        if h[:8] != b'MComprHD' or len(h) < 124:
            return None
        version = int.from_bytes(h[12:16], 'big')
        if version == 5 and max(int.from_bytes(h[40:48], 'big'), int.from_bytes(h[48:56], 'big')) >= os.path.getsize(path):
            return None   # (its map is at the end: that part is missing)
        at = {3: 80, 4: 48, 5: 84}.get(version)
        return h[at:at + 20].hex() if at else ''
    except OSError:
        return None


def read_catver(path):
    out = {x[0]: x[5] for x in FS.ATOMISWAVE + NS.NAOMI + NS.NAOMI2}   # (that list knows none of these)
    if path and os.path.exists(path):
        with open(path, encoding='latin-1') as f:
            for line in f:
                if '=' in line and not line.startswith(('[', ';')):
                    k, v = line.split('=', 1)
                    out[k.strip().lower()] = v.replace('* Mature *', '').strip()
    return out


def rule_genres(catver):
    """catver.ini's {set: genre} as common.board_reason reads genres."""
    by_name = {}
    for name, cat in catver.items():
        ours = next((ours for pat, ours in _GENRES if re.search(pat, cat, I)), None)
        if ours:
            by_name[name] = ours
    return {'ByName': by_name, 'ByKey': {}}


def genre_list():
    """rule_genres of the arcade genre list, downloaded when this computer has none."""
    folder = os.path.join(C.O.dat_dir, 'arcade')
    C.mkdir(folder)
    path = os.path.join(folder, 'catver.ini')
    _fetch(CATVER_URL, path, 'the arcade genres (catver.ini)')
    return rule_genres(read_catver(path))


# ------------------------------------------------------------------ what we have
class Index:
    """Every file found in the sources, by (crc, size): where it is (container, member or None)."""

    def __init__(self):
        self.by_crc = {}
        self.samples = {}   # sample set name -> zip
        self.files = 0
        self.boxes = {}     # zip or 7z -> [(crc, size)]
        self.discs = {}     # a Naomi GD-ROM's name -> its .chd here, MAME's own first
        self.chds = []      # every such .chd

    def add(self, crc, size, where):
        self.by_crc.setdefault((crc, size), where)
        self.files += 1

    def add_disc(self, path):
        name, sha = naomi_disc(path), chd_says(path)
        if sha is None:
            warn(f'  {path}: not a complete .chd; skipped')
            return
        self.chds.append(path)
        if name not in self.discs or sha == DISCS[name] and chd_says(self.discs[name]) != sha:
            self.discs[name] = path

    def has(self, g):
        """Whether the disc of a game is here (or it needs none)."""
        return not g.disc or g.disc[0] in self.discs

    def find(self, crc, size):
        return self.by_crc.get((crc, size))

    def plus(self, other):
        """This one, with what only the other one has."""
        out = Index()
        out.by_crc, out.samples = {**other.by_crc, **self.by_crc}, {**other.samples, **self.samples}
        out.files, out.boxes = self.files + other.files, self.boxes
        out.discs, out.chds = {**other.discs, **self.discs}, self.chds
        return out


def _seven_list(seven, path):
    r = subprocess.run([seven, 'l', '-slt', '-ba', path], capture_output=True, text=True, encoding='utf-8', errors='replace')
    out, cur = [], {}
    for line in r.stdout.splitlines() + ['']:
        if not line.strip():
            if cur.get('Path') and cur.get('CRC') and cur.get('Folder') != '+':
                out.append((cur['Path'], int(cur.get('Size') or 0), cur['CRC'].lower()))
            cur = {}
        elif ' = ' in line:
            k, v = line.split(' = ', 1)
            cur[k] = v
    return out


OPENED = {}   # {a folder a set was unpacked to: the archive it came out of}


def came_from(path):
    """The archive a file was unpacked from in this run (the outermost one), else the file itself."""
    return next((src for d, src in OPENED.items() if C.under(path, d)), path)


def _unpack(seven, src):
    """A .rar/.iso of zips (or a .zip/.7z of them), unpacked to the workspace once (zips and 7z files only); kept for the next run."""
    name = re.sub(r'\.part\d+$', '', os.path.splitext(os.path.basename(src))[0], flags=I)
    ident = __import__('hashlib').md5(src.lower().encode('utf-8')).hexdigest()[:6]
    dest = os.path.join(C.WORK_ROOT, 'arcade', f'{name}-{ident}')   # told apart by path: two sets may share a name
    marker = os.path.join(dest, '.done')
    stamp = f'{os.path.getsize(src)} {int(os.path.getmtime(src))}'
    OPENED[dest] = came_from(src)
    try:
        with open(marker, encoding='utf-8') as f:
            if f.read().strip() == stamp:
                return dest
    except OSError:
        pass
    say(f'  Unpacking {src} (this can take a while)')
    shutil.rmtree(dest, ignore_errors=True)
    if not SL.unpack(seven, src, dest, '-r', '-i!*.zip', '-i!*.7z', *[f'-xr!{p}' for p in PROGRAMS], ok=(0, 1)):
        raise RuntimeError(f'7-Zip could not unpack {src}')
    with open(marker, 'w', encoding='utf-8') as f:
        f.write(stamp)
    return dest


def read_sources(roots, needed_sizes, mine=False):
    """Indexes the sources: zip contents by their own listing, 7z by 7-Zip's, loose files by reading those of a size we need."""
    seven = C.seven_zip()
    idx = Index()
    todo = []
    for root in roots:
        if os.path.isfile(root):
            todo.append(root)
            continue
        for d, dirs, files in os.walk(root):
            dirs.sort(key=str.upper)
            todo += [os.path.join(d, f) for f in sorted(files, key=str.upper)]
    # In order: zips and 7z files to list, loose files to read (unpacking a .rar/.iso of zips on the way)
    items = []
    for path in todo:
        low = path.lower()
        if ARCHIVES.search(low) and low.endswith(('.rar', '.iso')):   # (.iso: a ROM pack burned to disc)
            m = re.search(r'\.part0*(\d+)\.rar$', low)
            if m and m.group(1) != '1':
                continue
            if not seven:
                warn(f'  {path}: 7-Zip is needed to read it; skipped')
                continue
            sub = _unpack(seven, path)
            for d, dirs, files in os.walk(sub):
                for f in files:
                    if f.lower().endswith(('.zip', '.7z')):
                        items.append(os.path.join(d, f))
        elif low.endswith(('.zip', '.7z')):
            items.append(path)
        elif naomi_disc(path):
            idx.add_disc(path)
        elif os.path.getsize(path) in needed_sizes:
            items.append(path)

    def look(path):
        """What one file holds: a container's listing, or a loose file's checksum (read a few at a time)."""
        if path.lower().endswith(('.zip', '.7z')):
            try:
                return path, _list_container(seven, path), None
            except OSError as e:
                return path, None, e
        with open(path, 'rb') as f:
            return path, None, format(zlib.crc32(f.read()) & 0xFFFFFFFF, '08x')

    zips, deep = 0, 0
    while items:
        packs = []
        for path, entries, got in SL.each(C.pmap(look, items, C.readers(items)), len(items), 'Reading', 'files'):
            if entries is not None:
                if deep < 3 and seven and any(re.search(r'\.(zip|7z)$', n, I) and s for n, s, _ in entries):   # (sets packed together)
                    packs.append(path)
                else:
                    zips += _add_container(idx, path, entries)
            elif isinstance(got, OSError):
                warn(f'  {path}: {got}')
            else:
                idx.add(got, os.path.getsize(path), (path, None))
        items, deep = [], deep + 1
        for path in packs:
            try:
                sub = _unpack(seven, path)
            except RuntimeError as e:
                warn(f'  {e}')
                continue
            items += [os.path.join(d, f) for d, _, files in os.walk(sub) for f in sorted(files) if f.lower().endswith(('.zip', '.7z'))]
    say(f'  In your collection: {zips} zips' if mine else f'  {zips} zips read, {idx.files} files indexed')
    return idx


def _list_container(seven, path):
    return zip_entries(path) if path.lower().endswith('.zip') else (_seven_list(seven, path) if seven else [])


def _add_container(idx, path, entries):
    wavs = 0
    for name, size, crc in entries:
        if name.endswith('/'):
            continue
        if name.lower().endswith('.wav'):
            wavs += 1
        idx.add(crc, size, (path, name))
    idx.boxes[path] = [(crc, size) for name, size, crc in entries if not name.endswith('/')]
    if wavs and path.lower().endswith('.zip'):
        idx.samples.setdefault(os.path.splitext(os.path.basename(path))[0].lower(), path)
    return 1


# ------------------------------------------------------------------ choosing
def _bios_of(games, g):
    """The BIOS set a game runs on (neogeo, pgm...), or None."""
    seen = set()
    cur = g
    while cur and cur.name not in seen:
        seen.add(cur.name)
        nxt = games.get(cur.romof) if cur.romof else None
        if nxt and nxt.bios:
            return nxt
        cur = nxt
    return None


def _needs(games, g):
    """The files a game's zip must hold (non-merged: its parent's too), and the BIOS set it needs."""
    bios = _bios_of(games, g)
    bios_files = {(r[2], r[1]) for r in bios.roms} if bios else set()
    own = []
    seen = set()
    for r in g.roms:
        if r[3] or (r[2], r[1]) in bios_files or r[0].lower() in seen:
            continue
        seen.add(r[0].lower())
        own.append(r)
    return own, bios


def _region(desc):
    for grp in reversed(re.findall(r'\(([^)]*)\)', desc)):
        for word in re.split(r'[ ,/]+', grp.lower()):
            if word in _REGIONS:
                return _REGIONS[word]
        if 'hong kong' in grp.lower():
            return 'Asia'
    return ''


def _region_rank(region):
    order = C.O.region_order
    if region in order:
        return order.index(region)
    if region == 'World':
        english = [order.index(r) for r in ('USA', 'Europe') if r in order]
        return min(english) if english else len(order)
    return len(order) + (1 if region else 2)


def _kind(g):
    """unofficial versions: bootleg, hack, prototype, homebrew ('' for the real thing)"""
    text = f'{g.desc} {g.comment}'.lower()
    for k in ('homebrew', 'bootleg', 'hack', 'prototype'):
        if k in text:
            return k
    return ''


def _title(desc):
    """A game's name without its version notes: 'Street Fighter II - The World Warrior'."""
    return re.sub(r'\s*\([^)]*\)', '', desc).strip() or desc


# (what a name says of another board, other controls or another edition: the same game on those is a game of its own)
_BOARD = re.compile(r'mega-?tech|mega-?play|playchoice|jamma pcb|bubble system|deco cassette|trackball|mega drive version|vs\. version|ladies|\w+ hardware', I)
_NO_MAKER = {'inc', 'ltd', 'corp', 'corporation', 'company', 'license', 'licensed', 'bootleg', 'hack', 'from', 'the', 'games', 'game', 'unknown'}


def same_games(groups):
    """Games the lists have under names that share nothing (dynwar for FinalBurn Neo, dw for MAME: Dynasty Wars): [(group, group)]. The same
    title, and then most of the same files or the same maker and year. Never when the names speak of other boards or controls, and a game
    one emulator lists twice is two games, unless all of one is in the other (MAME's alienaru: FinalBurn Neo's alienar, file for file)."""
    titled, out = {}, []
    for k, games in groups.items():
        for g in games:
            titled.setdefault(C.to_key(_title(g.desc)), {}).setdefault(k, []).append(g)
    boards = lambda games: {' '.join(sorted({x.lower() for x in _BOARD.findall(g.desc)})) for g in games}
    makers = lambda g: {w for w in re.findall(r'[a-z0-9]{3,}', g.maker.lower())} - _NO_MAKER

    files = lambda g: {(r[2], r[1]) for r in g.roms}
    bare = lambda g: C.to_key(re.sub(r'\bv[\d.]+\w*', '', _title(g.desc), flags=I))

    def year(a, b):
        return a.year.isdigit() and b.year.isdigit() and abs(int(a.year) - int(b.year)) <= 1

    def share(g, h):
        p, q = files(g), files(h)
        return len(p & q) / min(len(p), len(q)) if p and q else 0

    def all_in(x, y):
        """Every version in x is for one emulator, and is there for another one in y, under a game of that name."""
        emu = {g.emu for g in x}
        return len(emu) == 1 and any(not h.cloneof and bare(h) == bare(x[0]) for h in y) and all(any(h.emu not in emu and share(g, h) >= .9 for h in y) for g in x)

    for title, there in titled.items():
        ks = sorted(there, key=lambda k: min(g.name for g in there[k]))
        for i, x in enumerate(ks if title else ()):
            for y in ks[i + 1:]:
                a, b = there[x], there[y]
                if boards(a) != boards(b) or len(boards(a)) > 1:
                    continue
                if {g.emu for g in groups[x]} & {g.emu for g in groups[y]}:
                    same = all_in(groups[x], groups[y]) or all_in(groups[y], groups[x])
                else:
                    same = any(share(g, h) >= .5 or year(g, h) and makers(g) & makers(h) for g in a for h in b)
                if same:
                    out.append((x, y))
    return out


class Plan:
    def __init__(self, a):
        self.a = a
        self.rows = []

    def run(self, mame, fbneo, flycast, catver, idx):
        a = self.a
        dbs = {'FBNeo': fbneo, 'MAME': mame, **flycast}
        # one group per game: a parent and its clones, joined across the lists by shared set names
        parent = {}

        def find(x):
            while parent.setdefault(x, x) != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(x, y):
            parent[find(x)] = find(y)

        for emu, games in dbs.items():
            for g in games.values():
                if g.bios:
                    continue
                root = g.cloneof if g.cloneof in games else g.name
                union(f'{emu}:{g.name}', f'set:{root}')
                union(f'set:{g.name}', f'set:{root}')
        groups = {}
        for emu, games in dbs.items():
            for g in games.values():
                if not g.bios:
                    groups.setdefault(find(f'{emu}:{g.name}'), []).append(g)
        for x, y in same_games(groups):   # (in the two lists under other names: one game all the same)
            x, y = find(x), find(y)
            if x != y:
                parent[x] = y
                groups[y] += groups.pop(x)
        genres = rule_genres(catver)
        self.bios_needed = {emu: {} for emu in EMULATORS}
        self.samples_needed = set()
        for members in sorted(groups.values(), key=lambda m: min(g.name for g in m)):
            self.choose(members, dbs, catver, genres, idx)
        if C.top_ranks('ARCADE') is not None:
            self.keep_top()
        return self

    def keep_top(self):
        """A top-games run: only the best-rated games are kept; BIOS sets and samples only for those."""
        def names(r):
            g = r['_game']
            if r.get('_bios') is not None and r['_bios'].name in C.MULTI_MACHINES:
                return []   # a console game on an arcade board (PlayChoice-10 and the like): rated as the console game
            return [f'set:{g.name}', f'set:{g.cloneof}' if g.cloneof else '', r['Game']]

        def drop(r, why):
            r.update({'Action': 'left out', 'Reason': why, 'Output': '', 'Sources': '', 'Emulator': '', 'Set': ''})
            r['_game'] = None

        kept = C.top_pick('ARCADE', [r for r in self.rows if r['Action'] == 'kept' and r.get('_game')], names, drop)
        self.bios_needed = {emu: {} for emu in EMULATORS}
        self.samples_needed = set()
        for r in kept:
            g = r['_game']
            if r.get('_bios'):
                self.bios_needed[g.emu][r['_bios'].name] = r['_bios']
            if g.emu == 'MAME' and g.sampleof:
                self.samples_needed.add(g.sampleof.lower())

    def choose(self, members, dbs, catver, genres, idx):
        a = self.a
        main = min(members, key=lambda g: (bool(g.cloneof), g.order, g.emu))
        title = _title(main.desc)
        cat = catver.get(main.name.lower(), '')
        row = {'Game': title, 'Set': '', 'Emulator': '', 'Action': 'left out', 'Reason': '', 'Genre': cat,
               'Year': main.year, 'Maker': main.maker, 'Output': '', 'Sources': '',
               '_members': members, '_main': (title, main.year, main.maker)}
        self.rows.append(row)
        if _NOT_GAMES.search(cat):
            row['Reason'] = f'not a game ({cat})'
            return
        if any(g.disk for g in members) and all(g.disk for g in members):
            row['Reason'] = 'needs a CHD disk image'
            return
        why = C.board_reason(genres, [g.name for g in members], title)
        if why:
            row['Reason'] = why
            return
        best, reasons, near = None, [], []
        for g in members:
            kind = _kind(g)
            if kind == 'homebrew' and a.drop_homebrew or kind == 'hack' and a.drop_hacks \
                    or kind == 'prototype' and a.drop_prototypes or kind == 'bootleg' and a.drop_unlicensed:
                reasons.append(f'{g.name}: {kind}')
                continue
            if g.status != 'good':
                reasons.append(f'{g.name} ({EMULATORS[g.emu]}): {g.status}')
                continue
            if g.disk:
                reasons.append(f'{g.name}: needs a CHD disk image')
                continue
            own, bios = _needs(dbs[g.emu], g)
            missing = [r[0] for r in own if not idx.find(r[2], r[1])]
            if not idx.has(g):
                missing.insert(0, f'{g.name}/{g.disc[0]}.chd (its disc)')
            if missing:
                names = ', '.join(missing[:3]) + (', ...' if len(missing) > 3 else '')
                near.append((len(missing), g.order, f'{g.name} ({EMULATORS[g.emu]}) is missing {len(missing)} of {len(own) + bool(g.disc)} files: {names}', missing))
                continue
            own = own + [r for r in g.extra if idx.find(r[2], r[1])]
            if not own:
                continue
            note = g.comment.lower()
            emu_rank = 0 if g.emu == 'FBNeo' else 1
            if g.emu == 'FBNeo' and (g.vector or 'no sound' in note or 'imperfect' in note):
                emu_rank = 2
            key = (1 if kind else 0, _region_rank(_region(g.desc)), emu_rank, bool(g.cloneof), g.order)
            if best is None or key < best[0]:
                best = (key, g, own, bios)
        if not best:
            if near:
                # the closest version, and what it lacks (a CPS2 game short only of its .key file says so)
                near.sort()
                row['Reason'], row['_lack'] = 'files missing: ' + near[0][2], near[0][3]
            else:
                row['Reason'] = '; '.join(reasons[:3]) + ('...' if len(reasons) > 3 else '') if reasons else 'no version found'
            return
        _, g, own, bios = best
        folder = os.path.join(C.CURATED_ROOT, FOLDER, EMULATORS[g.emu])
        row.update({'Set': g.name, 'Emulator': EMULATORS[g.emu], 'Action': 'kept', 'Game': _title(g.desc), 'Title': g.desc,
                    'Reason': g.desc + (f' [{g.comment}]' if g.comment else ''),
                    'Output': os.path.join(folder, g.name + '.zip'),
                    'Sources': '; '.join(sorted({idx.find(r[2], r[1])[0] for r in own} | ({idx.discs[g.disc[0]]} if g.disc else set())))})
        row['_game'], row['_own'], row['_bios'] = g, own, bios
        if bios:
            self.bios_needed[g.emu][bios.name] = bios
        if g.emu == 'MAME' and g.sampleof:
            self.samples_needed.add(g.sampleof.lower())


# ------------------------------------------------------------------ building
def _read_member(where, seven):
    path, member = where
    if member is None:
        with open(path, 'rb') as f:
            return f.read()
    if path.lower().endswith('.zip'):
        with zipfile.ZipFile(path) as z:
            return z.read(member)
    r = subprocess.run([seven, 'e', '-so', path, member], capture_output=True)
    if r.returncode != 0:
        raise OSError(f'7-Zip could not read {member} from {path}')
    return r.stdout


def build_zip(out, files, idx, seven):
    """Writes one set's zip: files = [(name, size, crc)]. A source zip holding exactly those files is copied as it is."""
    places = [idx.find(crc, size) for _, size, crc in files]
    srcs = {p[0] for p in places if p}
    if len(srcs) == 1 and None not in places:
        src = next(iter(srcs))
        if src.lower().endswith('.zip'):
            have = {(n.lower(), c) for n, s, c in zip_entries(src) if not n.endswith('/')}
            if have == {(n.lower(), c) for n, s, c in files}:
                shutil.copy2(src, out)
                return 'copied'
    part = out + '.part'
    with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        seen = set()
        for (name, size, crc), where in zip(files, places):
            if where and name.lower() not in seen:   # a BIOS can list a file twice
                seen.add(name.lower())
                z.writestr(name, _read_member(where, seven))
    os.replace(part, out)
    return 'rebuilt'


def disc_at(r):
    """Where a kept game's disc goes: in a folder with its zip's name. '' without one."""
    g = r.get('_game')
    return os.path.join(r['Output'][:-4], g.disc[0] + '.chd') if g is not None and g.disc else ''


def put_disc(src, to):
    C.mkdir(os.path.dirname(to))
    SL.copy(src, to + '.part')
    C.replace(to + '.part', to)


def discs_of(zip_path):
    """The .chd files in the folder with a zip's name: part of that game."""
    d = zip_path[:-4]
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith('.chd')] if os.path.isdir(d) else []


def _empty(folder):
    try:
        os.rmdir(folder)   # (only when nothing is in it)
    except OSError:
        pass


def no_bios(name, games):
    """A BIOS set that is in none of your folders: these games don't start without it."""
    warn(f"  {name}.zip is not in your folders. {games[0] if len(games) == 1 else f'{len(games):,} games ({games[0]}...)'} can't start without it: put it with the games you got")
    RO.look(f"{RO.count(len(games), 'arcade game')} can't start without {name}.zip, a BIOS file that is not in your folders")


def left_out_now(target, rows):
    """Games in the Arcade folder this run no longer keeps there: [(file, why)]. A game counts when this run left it out
    by the rules, or keeps it as another set or with the other emulator; a game whose files are now missing is left alone."""
    now, by_set = {}, {}
    for r in rows:
        if r['Genre'] not in ('BIOS', 'Samples'):
            now.setdefault((r['Game'], str(r['Year']), r['Maker']), []).append(r)
            for g in r.get('_members') or ():
                by_set[EMULATORS[g.emu], g.name.lower()] = r
    gone = []
    for old in C.read_csv(os.path.join(target, '_cleanup report.csv')):
        if old.get('Action') != 'kept' or old.get('Genre') in ('BIOS', 'Samples') or not old.get('Output'):
            continue
        path = os.path.join(target, *re.split(r'[\\/]', old['Output'])[-2:])
        if not os.path.isfile(path):
            continue
        new = now.get((old['Game'], str(old.get('Year', '')), old.get('Maker', '')), []) or [r for r in [by_set.get((old.get('Emulator'), (old.get('Set') or '').lower()))] if r]
        if not new:
            continue
        r = new[0]
        if r['Action'] == 'kept':
            if os.path.normcase(os.path.join(target, *re.split(r'[\\/]', r['Output'])[-2:])) != os.path.normcase(path):
                gone.append((path, f"now {r['Set']} for {r['Emulator']}"))
        elif r['Action'] == 'left out' and r['Reason'] and not r['Reason'].startswith('files missing'):
            gone.append((path, r['Reason']))
    return gone


def zips_here(target):
    """The arcade zips in the collection: {set name: [(emulator, path)]}, and those of the samples."""
    out, samples = {}, []
    for emu in EMULATORS.values():
        d = os.path.join(target, emu)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.lower().endswith('.zip'):
                out.setdefault(f[:-4].lower(), []).append((emu, os.path.join(d, f)))
    d = os.path.join(target, EMULATORS['MAME'], 'samples')
    if os.path.isdir(d):
        samples = [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith('.zip')]
    return out, samples


def only_keys(rows):
    """The games that lack nothing but the key file newer emulators need (CPS-2)."""
    return [r for r in rows if r.get('_lack') and all(n.lower().endswith('.key') for n in r['_lack'])]


def say_keys(rows, where):
    if rows:
        names = ', '.join(r['Game'] for r in rows[:4]) + (', ...' if len(rows) > 4 else '')
        say(f"  {len(rows)} CPS-2 game{'' if len(rows) == 1 else 's'} {where} only lack{'s' if len(rows) == 1 else ''} the small .key file: {names}")
        say('    The set is too old for the emulators of today. A CPS-2 set made for a current FinalBurn Neo has these files.')


def known_files(folder=None):
    """(crc, size) of every file the emulators' lists name, and the set names; for telling an arcade set by its files."""
    folder = folder or os.path.join(C.O.dat_dir, 'arcade')
    C.mkdir(folder)
    fb_path = os.path.join(folder, 'fbneo-arcade.dat')
    lists = [read_games(mame_xml(folder), 'MAME'), *flycast_games().values()]
    if _fetch(FBNEO_URL, fb_path, 'the FinalBurn Neo game list'):
        lists.append(read_games(fb_path, 'FBNeo'))
    return {(r[2], r[1]) for games in lists for g in games.values() for r in g.roms + g.extra}, {n.lower() for games in lists for n in games}


def is_arcade_set(path, known, names):
    """An arcade set: a quarter of its files or more are in the lists (sets for other emulators have some of the same), or one of them and
    its name is a set's."""
    entries = [(c, s) for n, s, c in _list_container(C.seven_zip(), path) if not n.endswith('/') and s]
    hits = sum(1 for e in entries if e in known)
    return bool(hits) and (hits * 4 >= len(entries) or os.path.splitext(os.path.basename(path))[0].lower() in names)


def add_new(a, plan, pack, mine, idx, target, seven, bios_sets):
    """--quick-add: adds the games of the acquired sets the collection doesn't have, and swaps in better versions. Returns how many."""
    have, _ = zips_here(target)
    pack_dirs = pack.boxes
    group_of, by_file = {}, {}
    games = [r for r in plan.rows if r.get('_members')]
    for i, r in enumerate(games):
        for g in r['_members']:
            group_of.setdefault(g.name.lower(), i)
            for f in g.roms:
                by_file.setdefault((f[2], f[1]), set()).add(i)
    # which game each acquired zip is: by its set name, else by most of its files
    box_of = {}
    for path, files in pack_dirs.items():
        name = os.path.splitext(os.path.basename(path))[0].lower()
        i = group_of.get(name)
        if i is None and name not in bios_sets:
            n = {}
            for f in files:
                for x in by_file.get(f, ()):
                    n[x] = n.get(x, 0) + 1
            i = max(n, key=n.get) if n else None
        box_of[path] = i
    disc_game = {g.disc[0]: i for i, r in enumerate(games) for g in r['_members'] if g.disc}
    disc_box = {p: disc_game.get(naomi_disc(p)) for p in pack.chds}
    offered = {i for i in [*box_of.values(), *disc_box.values()] if i is not None}

    new, better, had, not_swapped, cannot = [], [], [], [], []
    for i, r in enumerate(games):
        got = [(emu, p) for g in {g.name.lower() for g in r['_members']} for emu, p in have.get(g, [])]
        kept = r['Action'] == 'kept' and r.get('_game') is not None
        disc = r['_game'].disc if kept else None
        from_pack = kept and (any(pack.find(f[2], f[1]) for f in r['_own']) or bool(disc) and disc[0] in pack.discs)
        if got:
            newer = from_pack and len(got) == 1 and not any(os.path.normcase(p) == os.path.normcase(r['Output']) for _, p in got) \
                and not os.path.exists(r['Output']) and not (all(mine.find(f[2], f[1]) for f in r['_own']) and mine.has(r['_game']))
            if newer:
                (better if a.swap_better else not_swapped).append((r, got[0]))
            elif i in offered:
                had.append(r)
        elif from_pack:
            new.append(r)
        elif i in offered:
            cannot.append(r)

    done, failed = [], 0
    made_in = None

    def files_of(r):
        return [(n, s, c) for n, s, c, _ in r['_own']]

    def make(r):
        try:
            C.mkdir(os.path.dirname(r['Output']))
            if disc_at(r):   # (first: a zip that is there is a game that is there)
                put_disc(idx.discs[r['_game'].disc[0]], disc_at(r))
            build_zip(r['Output'], files_of(r), idx, seven)
            return r, None
        except (OSError, zipfile.BadZipFile) as e:
            return r, e

    for r, e in SL.each(C.pmap(make, new), len(new), 'Adding', 'games'):
        if e:
            failed += 1
            warn(f"  {r['Set']}: {e}")
        else:
            done.append(r)
            say(f"  Added {r['Title']} ({r['Emulator']}, {r['Set']}.zip)")
    try:
        for r, (emu, old) in better:
            try:
                made_in = made_in or SW.new_folder(target)
                made = os.path.join(made_in, f"{r['Emulator']} {r['Set']}.zip")
                build_zip(made, files_of(r), idx, seven)
                C.mkdir(os.path.dirname(r['Output']))
                fresh = [(made, r['Output'])]
                if disc_at(r):
                    fresh.append((made[:-4] + '.chd', disc_at(r)))
                    put_disc(idx.discs[r['_game'].disc[0]], fresh[-1][0])
                    C.mkdir(os.path.dirname(disc_at(r)))
                to = SW.exchange(target, [os.path.relpath(p, target) for p in [old, *discs_of(old)]], fresh)
                _empty(old[:-4])
            except (OSError, zipfile.BadZipFile) as e:
                failed += 1
                warn(f"  {r['Set']}: {e}")
                continue
            was = os.path.splitext(os.path.basename(old))[0]
            if emu == r['Emulator']:
                SW.move_art(os.path.join(target, emu), was, r['Set'])
            done.append(r)
            r['_was'] = old
            RO.note('swap', System=os.path.basename(target), Old=os.path.basename(old), New=r['Output'])
            say(f"  Better version: {r['Title']} ({r['Set']}.zip) in place of {was}.zip, which is in {to}")
    finally:
        if made_in:
            SW.tidy()

    # what the new games need beside them: their BIOS set, and sound samples
    extra, need = [], {}   # {(emulator, BIOS set): [BIOS, games that need it]}; the games that were there count too: a BIOS may come later than they did
    for r in games:
        if r.get('_bios') and (r in done or any(emu == r['Emulator'] for g in r['_members'] for emu, _ in have.get(g.name.lower(), []))):
            need.setdefault((r['_game'].emu, r['_bios'].name), [r['_bios'], []])[1].append(r)
    for (emu, name), (bios, rs) in sorted(need.items()):
        out = os.path.join(target, EMULATORS[emu], name + '.zip')
        if os.path.exists(out):
            continue
        own = list({f[0].lower(): f for f in reversed(bios.roms)}.values())
        files = [f for f in own if idx.find(f[2], f[1])]
        if files:
            build_zip(out, [(n, s, c) for n, s, c, _ in files], idx, seven)
            extra.append({'Game': bios.desc, 'Set': name, 'Emulator': EMULATORS[emu], 'Action': 'kept', 'Genre': 'BIOS', 'Output': out,
                          'Reason': f'BIOS: {len(files)} of {len(own)} files found'})
            say(f"  Added {name}.zip, the BIOS of {rs[0]['Title'] if len(rs) == 1 else C.many(len(rs), 'game')} ({len(files)} of {len(own)} files)")
        else:
            no_bios(name, [r['Title'] for r in rs])
    for r in done:
        g = r['_game']
        s = g.sampleof.lower() if g.emu == 'MAME' and g.sampleof else ''
        out = os.path.join(target, EMULATORS['MAME'], 'samples', s + '.zip')
        if s and s in idx.samples and not os.path.exists(out):
            C.mkdir(os.path.dirname(out))
            shutil.copy2(idx.samples[s], out)
            extra.append({'Game': f'sound samples: {s}', 'Set': s, 'Emulator': EMULATORS['MAME'], 'Action': 'kept', 'Reason': 'samples', 'Genre': 'Samples',
                          'Output': out, 'Sources': idx.samples[s]})

    # the collection's report: only the rows of these games change
    report = os.path.join(target, '_cleanup report.csv')
    if done or extra:
        mains = {r['_main'] for r in done}
        gone = {os.path.normcase(r['_was']) for r in done if r.get('_was')}

        def stays(o):
            if o.get('Action') == 'kept':
                return not (o.get('Output') and os.path.normcase(os.path.join(target, *re.split(r'[\\/]', o['Output'])[-2:])) in gone)
            return (o.get('Game'), str(o.get('Year') or ''), o.get('Maker') or '') not in mains
        rows = [o for o in (C.read_csv(report) if os.path.exists(report) else []) if stays(o)]
        C.write_csv(report, [{k: r.get(k, '') for k in COLUMNS} for r in rows + done + extra], COLUMNS)

    # what became of every acquired zip, for you and for cold storage
    have, _ = zips_here(target)
    found = []
    for path, i in sorted(box_of.items()):
        name = os.path.splitext(os.path.basename(path))[0].lower()
        row = {'Source': path, 'Action': 'left out', 'Reason': 'not in the arcade lists', 'Output': ''}
        if i is not None:
            r = games[i]
            here = [p for g in r['_members'] for _, p in have.get(g.name.lower(), [])]
            same = [p for p in here if os.path.basename(p).lower() == name + '.zip']
            row.update({'Action': 'kept', 'Reason': '' if same or not here else 'other version of ' + os.path.basename(here[0]), 'Output': (same or here)[0]} if here
                       else {'Reason': r['Reason'] if r['Action'] != 'kept' else 'could not be added'})
        elif name in bios_sets:
            row.update({'Action': 'kept', 'Reason': 'BIOS', 'Output': have[name][0][1]} if name in have else {'Reason': 'BIOS set no added game needs'})
        found.append(row)
    for path, i in sorted(disc_box.items()):   # (a Naomi game's disc goes where its game goes)
        r = games[i]
        here = [p for g in r['_members'] for _, z in have.get(g.name.lower(), []) for p in discs_of(z)]
        same = [p for p in here if naomi_disc(p) == naomi_disc(path)]
        found.append({'Source': path, **({'Action': 'kept', 'Reason': '' if same else 'other version of ' + os.path.basename(here[0]), 'Output': (same or here)[0]} if here else
                                         {'Action': 'left out', 'Reason': r['Reason'] if r['Action'] != 'kept' else 'could not be added', 'Output': ''})})
    C.mkdir(a.report_dir or C.REPORT_DIR)
    C.write_csv(os.path.join(a.report_dir or C.REPORT_DIR, 'ARCADE packs.csv'), [{'File': r['Source'], 'Pack': came_from(r['Source'])} for r in found if came_from(r['Source']) != r['Source']], ['File', 'Pack'])
    list_path = os.path.join(a.report_dir or C.REPORT_DIR, ACQUIRED_REPORT)
    C.write_csv(list_path, found, ['Source', 'Action', 'Reason', 'Output'])

    items = [('swapped' if r.get('_was') else 'added', '', '') for r in done] + [('had', '', '')] * (len(had) + len(not_swapped)) + [('cant', 'could not be written', '')] * failed
    items += [TL.judge(r['Reason']) + ('',) if r['Action'] != 'kept' else ('cant', 'files missing', '') for r in cannot]
    games_of = [i for i in box_of.values() if i is not None]
    items += [(TL.COPY, '', '')] * (len(games_of) - len(set(games_of)))
    items += [(TL.OTHER, '', '') if os.path.splitext(os.path.basename(p))[0].lower() in bios_sets else ('unknown', '', '') for p, i in box_of.items() if i is None]
    TL.tell('ARCADE', items, [r['Title'] for r in had])
    if cannot:
        RO.look(f"{RO.count(len(cannot), 'arcade game')} left out: {cannot[0].get('Title') or cannot[0]['Game']}{' and others' if len(cannot) > 1 else ''} (files missing, or for another emulator)")
    for r, (emu, old) in not_swapped:
        say(f"  {r['Title']} ({r['Set']}.zip) is better than {os.path.basename(old)}, but not swapped in")
    keys = only_keys(cannot)
    say_keys(keys, 'in them')
    rest = [r for r in cannot if r not in keys]
    for r in rest[:8]:
        say(f"  Not used: {r['Game']} ({r['Reason']})")
    if len(rest) > 8:
        say(f'  ... and {len(rest) - 8} more')
    say(f'  What became of each file: {list_path}')
    return len(done), failed


# ------------------------------------------------------------------ the command
ACQUIRED_REPORT = 'ARCADE acquired.csv'
COLUMNS = ['Game', 'Set', 'Emulator', 'Action', 'Reason', 'Title', 'Genre', 'Year', 'Maker', 'Output', 'Sources']


def add_parser(sub):
    p = sub.add_parser('clean-arcade', help='Build the arcade games for FinalBurn Neo, MAME 2003-Plus and Flycast (Atomiswave, Naomi) (dry run by default).',
                       description=__doc__, formatter_class=__import__('argparse').RawDescriptionHelpFormatter)
    p.add_argument('--mode', default='plan', type=str.lower, choices=['plan', 'copy', 'add'])
    p.add_argument('--source', action='append', default=[], help='Another folder or archive of MAME sets to read.')
    p.add_argument('--acquired-path', action='append', help='Where you put games you got. Remembered.')
    p.add_argument('--drop-hacks', action='store_true', help='Leave out hacks.')
    p.add_argument('--drop-translations', action='store_true', help=__import__('argparse').SUPPRESS)
    p.add_argument('--drop-prototypes', action='store_true', help='Leave out prototypes.')
    p.add_argument('--drop-unlicensed', action='store_true', help='Leave out bootlegs (always skipped when the real game is there).')
    p.add_argument('--drop-homebrew', action='store_true', help='Leave out homebrew.')
    C.add_keep_args(p)
    C.add_region_args(p)
    p.add_argument('--report-dir', help='Where to write the preview report (default romtools/reports).')
    p.add_argument('--delete-left-out', action='store_true', help='With --mode add: also delete games in the folder that the rules now leave out, '
                   'or that moved to the other emulator. With --mode plan: list them.')
    p.add_argument('--quick-add', action='store_true', help='With --mode add: read only the folders with games you got, not the folders you build from. Seconds instead of minutes.')
    p.add_argument('--swap-better', action='store_true', help='With --quick-add: a better version of a game you have takes its place; the old file is moved to "<collection> replaced".')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    C.require_target()
    C.apply_acquired_option(a)
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    C.apply_region_options(a)
    seven = C.seven_zip()
    start = time.time()
    quick = a.quick_add and a.mode == 'add'
    C.box('ARCADE')
    folder = os.path.join(C.O.dat_dir, 'arcade')
    C.mkdir(folder)
    mame_path = mame_xml(folder)
    fb_path = os.path.join(folder, 'fbneo-arcade.dat')
    if not _fetch(FBNEO_URL, fb_path, 'the FinalBurn Neo game list'):
        raise RuntimeError('No FinalBurn Neo game list')
    cat_path = os.path.join(folder, 'catver.ini')
    _fetch(CATVER_URL, cat_path, 'the arcade genres (catver.ini)')
    mame = read_games(mame_path, 'MAME')
    fbneo = read_games(fb_path, 'FBNeo')
    flycast = flycast_games()
    catver = read_catver(cat_path)
    aw, naomi = len(flycast['AW']), len(flycast['NAOMI']) + len(flycast['NAOMI2'])
    say(f'  MAME 2003-Plus lists {len(mame)} sets, FinalBurn Neo {len(fbneo)}, Flycast {aw} for the Atomiswave and {naomi} for the Naomi')

    roots = ([] if quick else C.extra_sources('ARCADE')) + [p for p in C.acquired_folders(FOLDER) if os.path.isdir(p)] + (C.loose_acquired(FOLDER) if quick else []) + list(a.source)
    for s in a.source:
        if not os.path.exists(s):
            raise SystemExit(f'--source not found: {s}')
    if not roots:
        raise SystemExit('No arcade games to build from: add a line such as "ARCADE E:\\MAME" to your list of folders (sources.txt; Edit list... in the window), or use --source.')
    lists = (mame, fbneo, *flycast.values())
    sizes = {r[1] for games in lists for g in games.values() for r in g.roms + g.extra}
    idx = pack = read_sources(roots, sizes)
    target = os.path.join(C.CURATED_ROOT, FOLDER)
    here, here_samples = zips_here(target)
    mine = Index()
    if a.mode != 'copy' and here:   # (what is in the collection counts too, whether or not its set is still there)
        mine = read_sources([p for ps in here.values() for _, z in ps for p in [z, *discs_of(z)]] + here_samples, sizes, mine=True)
        idx = pack.plus(mine)
    plan = Plan(a).run(mame, fbneo, flycast, catver, idx)
    if quick:
        failed = add_new(a, plan, pack, mine, idx, target, seven, {n.lower() for games in lists for n, g in games.items() if g.bios})[1]
        say(f'  Took {time.time() - start:.0f} s')
        return 1 if failed else 0

    kept = [r for r in plan.rows if r['Action'] == 'kept']
    by_emu = {e: sum(1 for r in kept if r['Emulator'] == EMULATORS[e]) for e in EMULATORS}
    for emu, need in plan.bios_needed.items():
        for name, bios in sorted(need.items()):
            own, seen = [], set()
            for r in bios.roms:   # a BIOS set may list two versions of a file under one name: the first counts
                if r[0].lower() not in seen:
                    seen.add(r[0].lower())
                    own.append(r)
            found = sum(1 for r in own if idx.find(r[2], r[1]))
            plan.rows.append({'Game': bios.desc, 'Set': name, 'Emulator': EMULATORS[emu], 'Action': 'kept' if found else 'missing',
                              'Reason': f'BIOS: {found} of {len(own)} files found', 'Genre': 'BIOS', 'Year': '', 'Maker': '',
                              'Output': os.path.join(C.CURATED_ROOT, FOLDER, EMULATORS[emu], name + '.zip'), 'Sources': '',
                              '_game': bios, '_own': [r for r in own if idx.find(r[2], r[1])]})
    for s in sorted(plan.samples_needed):
        src = idx.samples.get(s)
        plan.rows.append({'Game': f'sound samples: {s}', 'Set': s, 'Emulator': EMULATORS['MAME'], 'Action': 'kept' if src else 'missing',
                          'Reason': 'samples' + ('' if src else ' not found: the game plays without some sounds'), 'Genre': 'Samples',
                          'Year': '', 'Maker': '', 'Output': os.path.join(C.CURATED_ROOT, FOLDER, EMULATORS['MAME'], 'samples', s + '.zip') if src else '',
                          'Sources': src or ''})
    for r in [r for r in plan.rows if r['Genre'] == 'BIOS' and r['Action'] == 'missing']:
        no_bios(r['Set'], [x['Title'] for x in kept if x.get('_bios') is r['_game']])
    out_dir = a.report_dir or C.REPORT_DIR
    C.mkdir(out_dir)
    report = os.path.join(out_dir, 'ARCADE.csv')
    C.write_csv(report, [{k: r.get(k, '') for k in COLUMNS} for r in plan.rows], COLUMNS)
    left = sum(1 for r in plan.rows if r['Action'] == 'left out')
    shares = ', '.join(f'{n} {EMULATORS[e]}' for e, n in by_emu.items() if n or e not in flycast)
    say(f'  Kept {len(kept)} games ({shares}), left out {left}; report: {report}')
    say_keys(only_keys(plan.rows), 'in your folders')

    if a.delete_left_out and a.mode in ('plan', 'add') and os.path.exists(os.path.join(target, '_cleanup report.csv')):
        gone = left_out_now(target, plan.rows)
        for path, why in gone:
            if a.mode == 'add':
                for p in [path, *discs_of(path)]:
                    RW.remove(p)
                _empty(path[:-4])
                pic = os.path.join(os.path.dirname(path), 'Cover Art', os.path.splitext(os.path.basename(path))[0] + '.png')
                if os.path.isfile(pic):
                    RW.remove(pic)
            say(f"  {'Deleted' if a.mode == 'add' else 'Would delete'} {os.path.relpath(path, target)} ({why})")
        say(f"  --delete-left-out: {C.many(len(gone), 'game', sep='')} {'deleted' if a.mode == 'add' else 'would be deleted' + RW.size_note([x for p, _ in gone for x in [p, *discs_of(p)]])}")
    if a.mode in ('copy', 'add'):
        if a.mode == 'copy' and os.path.exists(target):
            raise SystemExit(f'{target} already exists: use --mode add for new games, or wipe it first (romtools wipe --only ARCADE).')
        done = {'copied': 0, 'rebuilt': 0}
        todo = [r for r in plan.rows if r.get('_game') is not None and r['Action'] == 'kept' and not (os.path.exists(r['Output']) and (not disc_at(r) or os.path.exists(disc_at(r))))]
        seen = set()
        todo = [r for r in todo if not (os.path.normcase(r['Output']) in seen or seen.add(os.path.normcase(r['Output'])))]   # each zip made once

        def make(r):
            C.mkdir(os.path.dirname(r['Output']))
            files = [(n, s, c) for n, s, c, _ in r['_own']]
            try:
                if disc_at(r) and not os.path.exists(disc_at(r)):   # (first: a zip that is there is a game that is there)
                    put_disc(idx.discs[r['_game'].disc[0]], disc_at(r))
                return r, build_zip(r['Output'], files, idx, seven), None
            except (OSError, zipfile.BadZipFile) as e:
                return r, None, e

        # a few zips at a time (each made on its own, so they are the same as one at a time)
        for r, how, e in SL.each(C.pmap(make, todo), len(todo), 'Adding', 'games'):
            if e:
                warn(f"  {r['Set']}: {e}")
            else:
                done[how] += 1
        for r in plan.rows:
            if r['Genre'] == 'Samples' and r['Action'] == 'kept' and not os.path.exists(r['Output']):
                C.mkdir(os.path.dirname(r['Output']))
                shutil.copy2(r['Sources'], r['Output'])
        was = {}   # (a game that was there already keeps the sources it was made from)
        if os.path.exists(os.path.join(target, '_cleanup report.csv')):
            was = {os.path.normcase(r['Output']): r.get('Sources') or '' for r in C.read_csv(os.path.join(target, '_cleanup report.csv')) if r.get('Output')}
        for r in plan.rows:
            if r.get('Output') and C.under((r.get('Sources') or '').split('; ')[0] or C.WORK_ROOT, target):
                r['Sources'] = was.get(os.path.normcase(r['Output'])) or r['Sources']
        C.write_csv(os.path.join(target, '_cleanup report.csv'), [{k: r.get(k, '') for k in COLUMNS} for r in plan.rows], COLUMNS)
        say(f"  Wrote {done['copied'] + done['rebuilt']} zips ({done['copied']} copied as they were, {done['rebuilt']} rebuilt) to {target}")
    say(f'  Took {time.time() - start:.0f} s')
    return 0
