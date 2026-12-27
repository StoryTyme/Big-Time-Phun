"""clean-arcade: builds the arcade games (MAME and FinalBurn Neo sets) into <target>/Arcade.

Arcade ROMs only run on the emulator version they were made for, so games are rebuilt by checksum
from whatever MAME sets you have (any version), for two emulators handhelds and RetroArch use:

  FinalBurn Neo     <target>/Arcade/FBNeo
  MAME 2003-Plus    <target>/Arcade/MAME 2003-Plus (sound samples in its samples folder)

Each game goes to one of them, never both: FinalBurn Neo when it runs the game and every file it
needs was found, else MAME 2003-Plus (vector games, and FBNeo games marked imperfect or without
sound, prefer MAME 2003-Plus). One version of each game: the official one in your best region.
BIOS sets (neogeo.zip, pgm.zip...) are built next to the games that need them. Zips keep MAME's
short names (sf2.zip): the emulators and front ends need them.

Left out: games neither emulator runs well, games missing files, BIOS-only and non-game machines
(utilities, electromechanical, print club), games needing a CHD disk image, and what your rules
leave out (bootlegs with --drop-unlicensed, --drop-hacks, --drop-prototypes, and the categories:
casino and mahjong are Board, light gun, whac-a-mole and dance or drum cabinets are Hardware).

Sources: lines starting ARCADE in your sources file (folders of zips, or .rar/.7z archives of
them, unpacked to the workspace once), and the Arcade folder in your acquired folders.

  plan  (default) writes romtools/reports/ARCADE.csv only: what would be built and why
  copy  builds <target>/Arcade from that plan (the folder must not exist yet)
  add   writes the games not in <target>/Arcade yet (new sets you added); nothing is removed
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
from . import rewind as RW
from .clean_roms import zip_entries
from .common import I, say, warn

FOLDER = 'Arcade'
EMULATORS = {'FBNeo': 'FBNeo', 'MAME': 'MAME 2003-Plus'}
MAME_REPO = 'libretro/mame2003-plus-libretro'
MAME_PATH = 'metadata/mame2003-plus.xml'
MAME_URL = f'https://raw.githubusercontent.com/{MAME_REPO}/{{ref}}/{MAME_PATH}'
CATVER_URL = f'https://raw.githubusercontent.com/{MAME_REPO}/master/metadata/catver.ini'
FBNEO_URL = 'https://raw.githubusercontent.com/libretro/FBNeo/master/dats/FinalBurn%20Neo%20(ClrMame%20Pro%20XML,%20Arcade%20only).dat'

# catver.ini genres -> the rule categories (by the genre names common.CATEGORIES knows)
_GENRES = [
    (r'^(Casino|Tabletop|Slot Machine|Medal Game)\b|^Sports / Cards', 'Board'),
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
# Anti-virus software may flag old builds; the tools never run anything from your sets either way.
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


def mame_xml(folder):
    """MAME 2003-Plus's own game list. Some uploads of it are cut short: then the newest complete one in its history."""
    to = os.path.join(folder, 'mame2003-plus.xml')
    if os.path.exists(to) and _complete_xml(to) and not C.stale(to, C.O.max_age_days) and not C.O.refresh_dats:
        return to
    say('  Downloading the MAME 2003-Plus game list')
    try:
        refs = ['master']
        req = urllib.request.Request(f'https://api.github.com/repos/{MAME_REPO}/commits?path={MAME_PATH}&per_page=15',
                                     headers={'User-Agent': 'rom-tools/1.0'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                refs += [c['sha'] for c in json.load(r)][1:]
        except (OSError, ValueError):
            pass
        for ref in refs:
            C.download(MAME_URL.format(ref=ref), to + '.part')
            if _complete_xml(to + '.part'):
                os.replace(to + '.part', to)
                if ref != 'master':
                    say(f'    (the newest upload is cut short; using the complete one from commit {ref[:10]})')
                return to
        os.remove(to + '.part')
        raise OSError('every recent copy is cut short')
    except OSError as e:
        if os.path.exists(to) and _complete_xml(to):
            warn(f'  Could not download the MAME 2003-Plus game list ({e}); using the copy from before')
            return to
        raise RuntimeError(f'No MAME 2003-Plus game list: {e}')


class Game:
    __slots__ = ('emu', 'name', 'desc', 'year', 'maker', 'cloneof', 'romof', 'sampleof', 'bios', 'status', 'comment',
                 'vector', 'disk', 'roms', 'order')

    def __init__(self, emu, order):
        self.emu, self.order = emu, order
        self.cloneof = self.romof = self.sampleof = self.comment = ''
        self.bios = self.vector = self.disk = False
        self.status = 'good'
        self.roms = []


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


def read_catver(path):
    out = {}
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

    def add(self, crc, size, where):
        self.by_crc.setdefault((crc, size), where)
        self.files += 1

    def find(self, crc, size):
        return self.by_crc.get((crc, size))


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


def _unpack(seven, src):
    """A .rar/.iso of zips, unpacked to the workspace once (zips and 7z files only); kept for the next run."""
    name = re.sub(r'\.part\d+$', '', os.path.splitext(os.path.basename(src))[0], flags=I)
    ident = __import__('hashlib').md5(src.lower().encode('utf-8')).hexdigest()[:6]
    dest = os.path.join(C.WORK_ROOT, 'arcade', f'{name}-{ident}')   # told apart by path: two sets may share a name
    marker = os.path.join(dest, '.done')
    stamp = f'{os.path.getsize(src)} {int(os.path.getmtime(src))}'
    try:
        with open(marker, encoding='utf-8') as f:
            if f.read().strip() == stamp:
                return dest
    except OSError:
        pass
    say(f'  Unpacking {src} (this can take a while)')
    shutil.rmtree(dest, ignore_errors=True)
    r = subprocess.run([seven, 'x', src, f'-o{dest}', '-y', '-bso0', '-bsp0', '-r', '-i!*.zip', '-i!*.7z']
                       + [f'-xr!{p}' for p in PROGRAMS])
    if r.returncode not in (0, 1):
        raise RuntimeError(f'7-Zip could not unpack {src}')
    with open(marker, 'w', encoding='utf-8') as f:
        f.write(stamp)
    return dest


def read_sources(roots, needed_sizes):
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

    zips = 0
    for path, entries, got in C.pmap(look, items):
        if entries is not None:
            zips += _add_container(idx, path, entries)
        elif isinstance(got, OSError):
            warn(f'  {path}: {got}')
        else:
            idx.add(got, os.path.getsize(path), (path, None))
    say(f'  {zips} zips read, {idx.files} files indexed')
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


class Plan:
    def __init__(self, a):
        self.a = a
        self.rows = []

    def run(self, mame, fbneo, catver, idx):
        a = self.a
        dbs = {'FBNeo': fbneo, 'MAME': mame}
        # one group per game: a parent and its clones, joined across both lists by shared set names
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
        genres = rule_genres(catver)
        self.bios_needed = {'FBNeo': {}, 'MAME': {}}
        self.samples_needed = set()
        for members in sorted(groups.values(), key=lambda m: min(g.name for g in m)):
            self.choose(members, dbs, catver, genres, idx)
        if C.top_ranks('ARCADE') is not None:
            self.keep_top()
        return self

    def keep_top(self):
        """A top-games run (experimental): only the best-rated games are kept; BIOS sets and samples only for those."""
        def names(r):
            g = r['_game']
            if r.get('_bios') is not None and r['_bios'].name in C.MULTI_MACHINES:
                return []   # a console game on an arcade board (PlayChoice-10 and the like): rated as the console game
            return [f'set:{g.name}', f'set:{g.cloneof}' if g.cloneof else '', r['Game']]

        def drop(r, why):
            r.update({'Action': 'left out', 'Reason': why, 'Output': '', 'Sources': '', 'Emulator': '', 'Set': ''})
            r['_game'] = None

        kept = C.top_pick('ARCADE', [r for r in self.rows if r['Action'] == 'kept' and r.get('_game')], names, drop)
        self.bios_needed = {'FBNeo': {}, 'MAME': {}}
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
               'Year': main.year, 'Maker': main.maker, 'Output': '', 'Sources': ''}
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
            missing = [r for r in own if not idx.find(r[2], r[1])]
            if missing:
                names = ', '.join(r[0] for r in missing[:3]) + (', ...' if len(missing) > 3 else '')
                near.append((len(missing), g.order, f'{g.name} ({EMULATORS[g.emu]}) is missing {len(missing)} of {len(own)} files: {names}'))
                continue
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
                row['Reason'] = 'files missing: ' + near[0][2]
            else:
                row['Reason'] = '; '.join(reasons[:3]) + ('...' if len(reasons) > 3 else '') if reasons else 'no version found'
            return
        _, g, own, bios = best
        folder = os.path.join(C.CURATED_ROOT, FOLDER, EMULATORS[g.emu])
        row.update({'Set': g.name, 'Emulator': EMULATORS[g.emu], 'Action': 'kept', 'Game': _title(g.desc), 'Title': g.desc,
                    'Reason': g.desc + (f' [{g.comment}]' if g.comment else ''),
                    'Output': os.path.join(folder, g.name + '.zip'),
                    'Sources': '; '.join(sorted({idx.find(r[2], r[1])[0] for r in own}))})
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


def left_out_now(target, rows):
    """Games in the Arcade folder this run no longer keeps there: [(file, why)]. A game counts when this run left it out
    by the rules, or keeps it as another set or with the other emulator; a game whose files are now missing is left alone."""
    now = {}
    for r in rows:
        if r['Genre'] not in ('BIOS', 'Samples'):
            now.setdefault((r['Game'], str(r['Year']), r['Maker']), []).append(r)
    gone = []
    for old in C.read_csv(os.path.join(target, '_cleanup report.csv')):
        if old.get('Action') != 'kept' or old.get('Genre') in ('BIOS', 'Samples') or not old.get('Output'):
            continue
        path = os.path.join(target, *re.split(r'[\\/]', old['Output'])[-2:])
        if not os.path.isfile(path):
            continue
        new = now.get((old['Game'], str(old.get('Year', '')), old.get('Maker', '')), [])
        if not new:
            continue
        r = new[0]
        if r['Action'] == 'kept':
            if os.path.normcase(os.path.join(target, *re.split(r'[\\/]', r['Output'])[-2:])) != os.path.normcase(path):
                gone.append((path, f"now {r['Set']} for {r['Emulator']}"))
        elif r['Action'] == 'left out' and r['Reason'] and not r['Reason'].startswith('files missing'):
            gone.append((path, r['Reason']))
    return gone


# ------------------------------------------------------------------ the command
COLUMNS = ['Game', 'Set', 'Emulator', 'Action', 'Reason', 'Title', 'Genre', 'Year', 'Maker', 'Output', 'Sources']


def add_parser(sub):
    p = sub.add_parser('clean-arcade', help='Build the arcade games for FinalBurn Neo and MAME 2003-Plus (dry run by default).',
                       description=__doc__, formatter_class=__import__('argparse').RawDescriptionHelpFormatter)
    p.add_argument('--mode', default='plan', type=str.lower, choices=['plan', 'copy', 'add'])
    p.add_argument('--source', action='append', default=[], help='Another folder or archive of MAME sets to read.')
    p.add_argument('--acquired-path', action='append', help='Where you put games you acquire. Remembered.')
    p.add_argument('--drop-hacks', action='store_true', help='Leave out hacks.')
    p.add_argument('--drop-translations', action='store_true', help=__import__('argparse').SUPPRESS)
    p.add_argument('--drop-prototypes', action='store_true', help='Leave out prototypes.')
    p.add_argument('--drop-unlicensed', action='store_true', help='Leave out bootlegs (always skipped when the real game is there).')
    p.add_argument('--drop-homebrew', action='store_true', help='Leave out homebrew.')
    C.add_keep_args(p)
    C.add_region_args(p)
    p.add_argument('--report-dir', help='Where to write the plan report (default romtools/reports).')
    p.add_argument('--delete-left-out', action='store_true', help='With --mode add: also delete games in the folder that the rules now leave out, '
                   'or that moved to the other emulator. With --mode plan: list them.')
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
    say('=== ARCADE')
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
    catver = read_catver(cat_path)
    say(f'  MAME 2003-Plus lists {len(mame)} sets, FinalBurn Neo {len(fbneo)}')

    roots = C.extra_sources('ARCADE') + [p for p in C.acquired_folders(FOLDER) if os.path.isdir(p)] + list(a.source)
    for s in a.source:
        if not os.path.exists(s):
            raise SystemExit(f'--source not found: {s}')
    if not roots:
        raise SystemExit('No arcade sources: add a line such as "ARCADE E:\\MAME" to your sources file, or use --source.')
    sizes = {r[1] for games in (mame, fbneo) for g in games.values() for r in g.roms}
    idx = read_sources(roots, sizes)
    plan = Plan(a).run(mame, fbneo, catver, idx)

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
    out_dir = a.report_dir or C.REPORT_DIR
    C.mkdir(out_dir)
    report = os.path.join(out_dir, 'ARCADE.csv')
    C.write_csv(report, [{k: r.get(k, '') for k in COLUMNS} for r in plan.rows], COLUMNS)
    left = sum(1 for r in plan.rows if r['Action'] == 'left out')
    say(f'  Kept {len(kept)} games ({by_emu["FBNeo"]} FBNeo, {by_emu["MAME"]} MAME 2003-Plus), left out {left}; report: {report}')

    target = os.path.join(C.CURATED_ROOT, FOLDER)
    if a.delete_left_out and a.mode in ('plan', 'add') and os.path.exists(os.path.join(target, '_cleanup report.csv')):
        gone = left_out_now(target, plan.rows)
        for path, why in gone:
            if a.mode == 'add':
                RW.remove(path)
                pic = os.path.join(os.path.dirname(path), 'Cover Art', os.path.splitext(os.path.basename(path))[0] + '.png')
                if os.path.isfile(pic):
                    RW.remove(pic)
            say(f"  {'Deleted' if a.mode == 'add' else 'Would delete'} {os.path.relpath(path, target)} ({why})")
        say(f"  --delete-left-out: {len(gone)} game(s) {'deleted' if a.mode == 'add' else 'would be deleted' + RW.size_note([p for p, _ in gone])}")
    if a.mode in ('copy', 'add'):
        if a.mode == 'copy' and os.path.exists(target):
            raise SystemExit(f'{target} already exists: use --mode add for new games, or wipe it first (romtools wipe --only ARCADE).')
        done = {'copied': 0, 'rebuilt': 0}
        todo = [r for r in plan.rows if r.get('_game') is not None and r['Action'] == 'kept' and not os.path.exists(r['Output'])]
        seen = set()
        todo = [r for r in todo if not (os.path.normcase(r['Output']) in seen or seen.add(os.path.normcase(r['Output'])))]   # each zip made once

        def make(r):
            C.mkdir(os.path.dirname(r['Output']))
            files = [(n, s, c) for n, s, c, _ in r['_own']]
            try:
                return r, build_zip(r['Output'], files, idx, seven), None
            except (OSError, zipfile.BadZipFile) as e:
                return r, None, e

        # a few zips at a time (each made on its own, so they are the same as one at a time)
        for i, (r, how, e) in enumerate(C.pmap(make, todo), 1):
            if i % 200 == 0:
                say(f'  {i} of {len(todo)}...')
            if e:
                warn(f"  {r['Set']}: {e}")
            else:
                done[how] += 1
        for r in plan.rows:
            if r['Genre'] == 'Samples' and r['Action'] == 'kept' and not os.path.exists(r['Output']):
                C.mkdir(os.path.dirname(r['Output']))
                shutil.copy2(r['Sources'], r['Output'])
        C.write_csv(os.path.join(target, '_cleanup report.csv'), [{k: r.get(k, '') for k in COLUMNS} for r in plan.rows], COLUMNS)
        say(f"  Wrote {done['copied'] + done['rebuilt']} zips ({done['copied']} copied as they were, {done['rebuilt']} rebuilt) to {target}")
    say(f'  Took {time.time() - start:.0f} s')
    return 0
