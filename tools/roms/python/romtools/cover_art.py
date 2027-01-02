"""cover-art: downloads box art for the curated folders from libretro-thumbnails.

For each game a folder holds, finds the box art by its No-Intro name; when that has none, the game's
other regional versions, then any game with the same title. Saves it as 'Cover Art/<ROM name>.png'
in that system's folder and writes 'Cover Art/_cover art report.csv'. Pictures already there are
kept, so running it again only fetches what is missing. Art: https://github.com/libretro-thumbnails
"""

import argparse
import concurrent.futures
import json
import os
import re
import time
import urllib.parse
import urllib.error
import urllib.request

from . import common as C
from . import selfupdate as SU
from . import slow as SL
from .common import say, warn
from .clean_roms import sort_key, stem

SYSTEMS = [
    {'Name': 'NES', 'Folder': 'NES', 'Repos': ['Nintendo_-_Nintendo_Entertainment_System', 'Nintendo_-_Family_Computer_Disk_System'], 'Dats': ['Nintendo Entertainment System (Headerless)', 'Nintendo - Family Computer Disk System (libretro)']},
    {'Name': 'SNES', 'Folder': 'SNES', 'Repos': ['Nintendo_-_Super_Nintendo_Entertainment_System'], 'Dats': ['Super Nintendo Entertainment System (Parent']},
    {'Name': 'GB', 'Folder': 'Game Boy', 'Repos': ['Nintendo_-_Game_Boy', 'Nintendo_-_Game_Boy_Color'], 'Dats': ['Game Boy (Parent', 'Game Boy Color (Parent']},
    {'Name': 'GBC', 'Folder': 'Game Boy Color', 'Repos': ['Nintendo_-_Game_Boy_Color', 'Nintendo_-_Game_Boy'], 'Dats': ['Game Boy Color (Parent', 'Game Boy (Parent']},
    {'Name': 'GBA', 'Folder': 'Game Boy Advance', 'Repos': ['Nintendo_-_Game_Boy_Advance'], 'Dats': ['Game Boy Advance (Parent']},
    {'Name': 'MD', 'Folder': 'Mega Drive', 'Repos': ['Sega_-_Mega_Drive_-_Genesis', 'Sega_-_32X'], 'Dats': ['Mega Drive - Genesis (Parent', '32X (Parent']},
    {'Name': 'N64', 'Folder': 'Nintendo 64', 'Repos': ['Nintendo_-_Nintendo_64'], 'Dats': ['Nintendo 64 (BigEndian) (Parent']},
    {'Name': 'PCE', 'Folder': 'TurboGrafx-16', 'Repos': ['NEC_-_PC_Engine_-_TurboGrafx_16', 'NEC_-_PC_Engine_SuperGrafx'],
     'Dats': ['PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent']},
    {'Name': 'WSC', 'Folder': 'WonderSwan Color', 'Repos': ['Bandai_-_WonderSwan_Color', 'Bandai_-_WonderSwan'],
     'Dats': ['WonderSwan Color (Parent', 'WonderSwan (Parent']},
    {'Name': 'NDS', 'Folder': 'Nintendo DS', 'Repos': ['Nintendo_-_Nintendo_DS'], 'Dats': ['Nintendo DS (Decrypted) (Parent']},
    {'Name': '3DS', 'Folder': 'Nintendo 3DS', 'Repos': ['Nintendo_-_Nintendo_3DS'], 'Dats': ['Nintendo - Nintendo 3DS (Decrypted) (Parent', 'Nintendo - New Nintendo 3DS (Decrypted) (Parent']},
    {'Name': 'LYNX', 'Folder': 'Atari Lynx', 'Repos': ['Atari_-_Lynx'], 'Dats': ['Atari Lynx (LYX) (Parent', 'Atari Lynx (LNX) (Parent']},
    {'Name': 'A2600', 'Folder': 'Atari 2600', 'Repos': ['Atari_-_2600'], 'Dats': ['Atari - Atari 2600 (Parent']},
    {'Name': 'A5200', 'Folder': 'Atari 5200', 'Repos': ['Atari_-_5200'], 'Dats': ['Atari - Atari 5200 (Parent']},
    {'Name': 'GG', 'Folder': 'Game Gear', 'Repos': ['Sega_-_Game_Gear'], 'Dats': ['Sega - Game Gear (Parent']},
    {'Name': 'SMS', 'Folder': 'Master System', 'Repos': ['Sega_-_Master_System_-_Mark_III'], 'Dats': ['Sega - Master System - Mark III (Parent']},
    {'Name': 'SG1000', 'Folder': 'SG-1000', 'Repos': ['Sega_-_SG-1000'], 'Dats': ['Sega - SG-1000 - SC-3000 (Parent']},
    {'Name': 'A7800', 'Folder': 'Atari 7800', 'Repos': ['Atari_-_7800'], 'Dats': ['Atari - Atari 7800 (BIN) (Parent', 'Atari - Atari 7800 (A78) (Parent']},
    {'Name': 'COLECO', 'Folder': 'ColecoVision', 'Repos': ['Coleco_-_ColecoVision'], 'Dats': ['Coleco - ColecoVision (Parent']},
    {'Name': 'INTV', 'Folder': 'Intellivision', 'Repos': ['Mattel_-_Intellivision'], 'Dats': ['Mattel - Intellivision (Parent']},
    {'Name': 'VECTREX', 'Folder': 'Vectrex', 'Repos': ['GCE_-_Vectrex'], 'Dats': ['GCE - Vectrex (Parent']},
    {'Name': 'CHANF', 'Folder': 'Channel F', 'Repos': ['Fairchild_-_Channel_F'], 'Dats': ['Fairchild - Channel F (Parent']},
    {'Name': 'POKEMINI', 'Folder': 'Pokemon Mini', 'Repos': ['Nintendo_-_Pokemon_Mini'], 'Dats': ['Nintendo - Pokemon Mini (Parent']},
    {'Name': 'JAGUAR', 'Folder': 'Atari Jaguar', 'Repos': ['Atari_-_Jaguar'], 'Dats': [f'Atari - Atari Jaguar ({x}) (Parent' for x in ('J64', 'ROM', 'JAG', 'COF', 'ABS')]},
    # (a PICO-8 game brings its own picture: clean_roms.copy_cart)
    {'Name': 'PICO8', 'Folder': 'PICO-8', 'Repos': [], 'Dats': []},
    {'Name': 'TIC80', 'Folder': 'TIC-80', 'Repos': ['TIC-80'], 'Dats': ['TIC-80 (libretro)']},
    {'Name': 'AMIGA', 'Folder': 'Amiga', 'Repos': ['Commodore_-_Amiga'], 'Dats': ['Commodore - Amiga (WHDLoad)']},
    {'Name': 'VB', 'Folder': 'Virtual Boy', 'Repos': ['Nintendo_-_Virtual_Boy'], 'Dats': ['Nintendo - Virtual Boy (Parent']},
    {'Name': 'NGP', 'Folder': 'Neo Geo Pocket', 'Repos': ['SNK_-_Neo_Geo_Pocket_Color', 'SNK_-_Neo_Geo_Pocket'], 'Dats': ['SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent']},
    {'Name': 'C64', 'Folder': 'Commodore 64', 'Repos': ['Commodore_-_64'], 'Dats': ['Commodore - Commodore 64 (Parent']},
    {'Name': 'MSX', 'Folder': 'MSX', 'Repos': ['Microsoft_-_MSX', 'Microsoft_-_MSX2'], 'Dats': ['Microsoft - MSX (Parent', 'Microsoft - MSX2 (Parent']},
    {'Name': 'PS1', 'Folder': 'PlayStation', 'Repos': ['Sony_-_PlayStation'], 'Dats': ['PlayStation (Redump)'], 'Discs': True},
    {'Name': 'PS2', 'Folder': 'PlayStation 2', 'Repos': ['Sony_-_PlayStation_2'], 'Dats': ['PlayStation 2 (Redump)'], 'Discs': True},
    {'Name': 'PSP', 'Folder': 'PlayStation Portable', 'Repos': ['Sony_-_PlayStation_Portable'], 'Dats': ['PlayStation Portable (Redump)'], 'Discs': True},
    {'Name': 'SAT', 'Folder': 'Saturn', 'Repos': ['Sega_-_Saturn'], 'Dats': ['Saturn (Redump)'], 'Discs': True},
    {'Name': 'PCECD', 'Folder': 'TurboGrafx-CD', 'Repos': ['NEC_-_PC_Engine_CD_-_TurboGrafx-CD'], 'Dats': ['PC Engine CD & TurboGrafx CD (Redump)'], 'Discs': True},
    {'Name': 'SCD', 'Folder': 'Sega CD', 'Repos': ['Sega_-_Mega-CD_-_Sega_CD'], 'Dats': ['Mega CD & Sega CD (Redump)'], 'Discs': True},
    {'Name': '3DO', 'Folder': '3DO', 'Repos': ['The_3DO_Company_-_3DO'], 'Dats': ['3DO Interactive Multiplayer (Redump)'], 'Discs': True},
    {'Name': 'NGCD', 'Folder': 'Neo Geo CD', 'Repos': ['SNK_-_Neo_Geo_CD'], 'Dats': ['SNK - Neo Geo CD (Redump)'], 'Discs': True},
    {'Name': 'GC', 'Folder': 'GameCube', 'Repos': ['Nintendo_-_GameCube'], 'Dats': ['Nintendo - GameCube (Redump)'], 'Discs': True},
    {'Name': 'DC', 'Folder': 'Dreamcast', 'Repos': ['Sega_-_Dreamcast'], 'Dats': ['Dreamcast (Redump)'], 'Discs': True},
    # arcade: built by clean-arcade, one folder per emulator; art found by each game's full title
    {'Name': 'FBNEO', 'Folder': 'Arcade/FBNeo', 'Repos': ['FBNeo_-_Arcade_Games', 'MAME'], 'Dats': [], 'Arcade': 'FBNeo'},
    {'Name': 'MAME', 'Folder': 'Arcade/MAME 2003-Plus', 'Repos': ['MAME', 'FBNeo_-_Arcade_Games'], 'Dats': [], 'Arcade': 'MAME 2003-Plus'},
    {'Name': 'ATOMISWAVE', 'Folder': 'Arcade/Atomiswave', 'Repos': ['Atomiswave', 'MAME'], 'Dats': [], 'Arcade': 'Atomiswave'},
    {'Name': 'NAOMI', 'Folder': 'Arcade/Naomi', 'Repos': ['Sega_-_Naomi', 'MAME'], 'Dats': [], 'Arcade': 'Naomi'},
    {'Name': 'NAOMI2', 'Folder': 'Arcade/Naomi 2', 'Repos': ['Sega_-_Naomi_2', 'MAME'], 'Dats': [], 'Arcade': 'Naomi 2'},
]
SYSTEMS.sort(key=lambda s: C.system_rank(s['Name']))
UA = 'rom-cover-art/1.0'


def art_name(name):
    """File names in libretro-thumbnails replace these characters with _."""
    return re.sub(r'[&*/:`<>?\\|"]', '_', name)


def region_order(name):
    if re.search(r'\((USA|World)[,)]|, USA[,)]', name, re.I):
        return 0
    if re.search(r'\(Europe[,)]|, Europe[,)]', name, re.I):
        return 1
    if re.search(r'\(Japan[,)]', name, re.I):
        return 2
    return 3


def is_image(b):
    return len(b) >= 4 and (b[:4] == b'\x89PNG' or b[:2] == b'\xff\xd8')


def is_image_file(path):
    with open(path, 'rb') as f:
        return is_image(f.read(4))


def get(url, timeout=60, tries=3):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:   # GitHub's passing server errors: wait and ask again
            if e.code < 500 or i == tries - 1:
                raise
            time.sleep(3 * (i + 1))
        except (urllib.error.URLError, OSError):   # a dropped or reset connection, a timeout: the same
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


LISTS = 'cover-lists'   # {what each repository of pictures has}: in your own files, for a day, as GitHub answers 60 questions an hour
DAY = 86400
_again = 0   # GitHub said: not before this time


def _pictures(repo):
    """The names of the box art a repository has. Asked once a day; when GitHub can't be asked now, an older list does too."""
    global _again
    path = os.path.join(C.USER_DIR, LISTS, repo + '.txt')
    try:
        age = time.time() - os.path.getmtime(path)
        with open(path, encoding='utf-8') as f:
            kept = f.read().splitlines()
    except (OSError, ValueError):
        age, kept = None, []
    if kept and 0 <= age < DAY:
        return kept
    try:
        if time.time() < _again:
            raise RuntimeError(SU.rest_text(_again))
        tree = json.loads(get(f'https://api.github.com/repos/libretro-thumbnails/{repo}/git/trees/HEAD?recursive=1'))
    except (OSError, ValueError, RuntimeError) as e:
        if SU.rest(e):   # (not "forbidden": too many questions from this address)
            _again = SU.rest(e)
            e = RuntimeError(SU.rest_text(_again))
        if kept:
            say(f'  The list of pictures is from {time.strftime("%Y-%m-%d", time.localtime(time.time() - age))}: {e}')
            return kept
        raise e
    names = [m.group(1) for m in (re.match(r'^Named_Boxarts/(.+)\.png$', x.get('path', '')) for x in tree.get('tree', [])) if m]
    if names:
        try:
            C.mkdir(os.path.dirname(path))
            part = f'{path}.{os.getpid()}.part'
            with open(part, 'w', encoding='utf-8', newline='\n') as f:
                f.write('\n'.join(names) + '\n')
            C.replace(part, path)
        except (OSError, ValueError):
            pass   # (it is only asked again next time)
    return names


def art_index(repos):
    """What libretro-thumbnails has for a system: names by exact name and by title."""
    exact, by_key = {}, {}
    for repo in repos:
        tag = ' (msx2)' if repo.endswith('_MSX2') else ' (fds)' if repo.endswith('_Disk_System') else ''   # (as its games are called in the database: common.parse_dat)
        for name in _pictures(repo):
            ref = {'Repo': repo, 'Name': name}
            exact.setdefault(ref['Name'].lower() + tag, ref)
            by_key.setdefault(C.to_key(re.sub(r'\s*\(.*$', '', ref['Name'])), []).append(ref)
            if tag == ' (fds)':
                by_key.setdefault('fds|' + C.to_key(re.sub(r'\s*\(.*$', '', ref['Name'])), []).append(ref)
    return {'Exact': exact, 'ByKey': by_key}


def find_art(index, names, titles):
    for n in names:
        a = art_name(n).lower()
        if a in index['Exact']:
            return index['Exact'][a], 'exact' if n == names[0] else 'other version'
    for n in [n[:-7] for n in names if n.endswith(' (MSX2)')]:   # the MSX version's
        if art_name(n).lower() in index['Exact']:
            return index['Exact'][art_name(n).lower()], 'other version'
    for t in [t for t in titles for t in (['fds|' + C.to_key(t)] if any('(FDS)' in n for n in names) else []) + [C.to_key(t)]]:   # (a disk's own box first)
        key = t
        if key and key in index['ByKey']:
            best = sorted(index['ByKey'][key], key=lambda r: (region_order(r['Name']), len(r['Name'])))[0]
            return best, 'same title'
    return None, None


def fetch_one(url, path):
    """Downloads one picture (3 tries). The art repos use git symlinks, which raw.githubusercontent
    serves as a short text file naming the target: those are followed. Returns '' or the error."""
    error = ''
    for attempt in range(1, 4):
        try:
            u = url
            data = get(u)
            hop = 0
            while hop < 4 and not is_image(data) and len(data) <= 512:
                target = data.decode('utf-8', 'replace').strip()
                u = urllib.parse.urljoin(u, '/'.join(urllib.parse.quote(s, safe='') for s in target.split('/')))
                data = get(u)
                hop += 1
            if not is_image(data):
                raise RuntimeError(f'not an image: {u}')
            C.mkdir(os.path.dirname(path))
            with open(path + '.part', 'wb') as f:
                f.write(data)
            C.replace(path + '.part', path)
            return ''
        except Exception as e:
            error = str(e)
            if attempt < 3:
                time.sleep(2 * attempt)
    return error


def system(sys_, parallel):
    folder = os.path.join(C.CURATED_ROOT, *sys_['Folder'].split('/'))
    C.box(sys_['Name'])
    if not os.path.isdir(folder):
        say(f"  Not built yet: run romtools {'clean-arcade' if sys_.get('Arcade') else 'clean-roms'} --mode copy"
            f"{'' if sys_.get('Arcade') else ' --only ' + sys_['Name']} first")
        return
    index = art_index(sys_['Repos'])
    if sys_['Repos']:
        say(f"  {len(index['Exact'])} pictures available")

    # Every name of each game, so a retitled version (Rockman / Mega Man) still finds art
    family, parent_of = {}, {}
    if sys_['Dats']:
        C.update_dats()
    for d in sys_['Dats']:
        try:
            games = C.read_dat_games(d)
        except RuntimeError:
            continue
        for g in games:
            parent_of[g['Name']] = g['Parent']
            family.setdefault(g['Parent'], []).append(g['Name'])

    # The games: from the cleanup report, or the files themselves
    report_path = os.path.join(folder, '_cleanup report.csv')
    if sys_.get('Arcade'):
        # the arcade report (in the Arcade folder) lists all emulators' games, with their full titles
        report_path = os.path.join(os.path.dirname(folder), '_cleanup report.csv')
        games = [{'Rom': r['Output'], 'NoIntro': r.get('Title', '')} for r in C.read_csv(report_path)
                 if r.get('Action') == 'kept' and r.get('Emulator') == sys_['Arcade'] and r.get('Genre') not in ('BIOS', 'Samples')] \
            if os.path.exists(report_path) else []
    elif os.path.exists(report_path):
        games = [{'Rom': r['Output'], 'NoIntro': r.get('NoIntro', '')} for r in C.read_csv(report_path) if r.get('Action', '').startswith('kept')]
    else:
        games = [{'Rom': os.path.join(folder, n), 'NoIntro': ''} for n in sorted(os.listdir(folder))
                 if os.path.isfile(os.path.join(folder, n)) and not n.lower().endswith('.csv')]

    # ROM hacks add-hacks patched in: their base game's art
    hp = os.path.join(folder, '_hacks.csv')
    if os.path.exists(hp) and not sys_.get('Arcade'):
        games += [{'Rom': os.path.join(folder, r['File']), 'NoIntro': r.get('Base', '')} for r in C.read_csv(hp) if r.get('File')]

    art_dir = os.path.join(folder, 'Cover Art')
    rows, jobs, seen = [], [], set()
    root = folder.rstrip('\\/') + os.sep
    for g in games:
        # Path inside the system folder. The report may hold paths from before the folder was moved
        # or renamed (or written on another computer), so fall back to "[Hacks/]name".
        rom = g['Rom']
        if rom.lower().startswith(root.lower()):
            rel = rom[len(root):]
        else:
            parts = re.split(r'[\\/]', rom)
            rel = parts[-1]
            if len(parts) > 1 and os.path.exists(os.path.join(root, parts[-2], rel)):
                rel = os.path.join(parts[-2], rel)
        # disc games: one picture per game, named after it without the disc number
        if sys_.get('Discs'):
            rel = re.sub(r'\s*\(Disc \d+\)', '', stem(rom)) + '.png'
            if rel.lower() in seen:
                continue
            seen.add(rel.lower())
        dest = os.path.join(art_dir, os.path.splitext(rel)[0] + '.png')
        names = []
        if g['NoIntro']:
            names.append(g['NoIntro'])
            parent = parent_of.get(g['NoIntro'])
            if parent and parent in family:
                names += sorted([n for n in family[parent] if n != g['NoIntro']],
                                key=lambda n: (region_order(n), bool(re.search(r'\((Proto|Beta|Demo|Sample)', n, re.I)), len(n)))
        plain = re.sub(r'\s*\(.*$', '', stem(rom)).strip()
        titles = ([re.sub(r'\s*\(.*$', '', g['NoIntro']).strip()] if g['NoIntro'] else []) + [plain]
        if sys_.get('Arcade'):   # (one game under two names: Samurai Shodown VI / Samurai Spirits Tenkaichi Kenkakuden)
            titles += [x for t in titles for x in t.split(' / ') if ' / ' in t]
        ref, how = find_art(index, names, titles)
        row = {'Game': rel, 'Art': '', 'How': '', 'Picture': ''}
        rows.append(row)
        if not ref:
            own = not sys_['Repos'] and os.path.exists(dest)
            row.update(How='its own' if own else 'not found', Picture=dest if own else '')
            continue
        row.update(Art=f"{ref['Repo']}/{ref['Name']}", How=how, Picture=dest)
        if os.path.exists(dest) and is_image_file(dest):
            continue
        jobs.append((f"https://raw.githubusercontent.com/libretro-thumbnails/{ref['Repo']}/HEAD/Named_Boxarts/"
                     f"{urllib.parse.quote(ref['Name'], safe='')}.png", dest, row))

    say(f"  {sum(1 for r in rows if r['Picture'])} of {len(rows)} games have art; downloading {len(jobs)}")
    if jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
            results = list(SL.each(pool.map(lambda j: fetch_one(j[0], j[1]), jobs), len(jobs), 'Downloading', 'pictures'))
        for (_, _, row), err in zip(jobs, results):
            if err:
                row['How'], row['Picture'] = f'download failed: {err}', ''
    C.mkdir(art_dir)
    C.write_csv(os.path.join(art_dir, '_cover art report.csv'), sorted(rows, key=lambda r: (sort_key(r['How']), sort_key(r['Game']))),
                ['Game', 'Art', 'How', 'Picture'])
    counts = {}
    for r in rows:
        k = re.sub(r':.*$', '', r['How'])
        counts[k] = counts.get(k, 0) + 1
    for k, n in counts.items():
        say(f'  {k:<16} {n}')


def add_parser(sub):
    p = sub.add_parser('cover-art', help='Download box art for the curated folders (libretro-thumbnails).',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--only', action='append', default=[], help='Systems to do (default all): ' + ' '.join(s['Name'] for s in SYSTEMS) + ' (MD = Mega Drive / Genesis)')
    p.add_argument('--parallel', type=int, default=8, help='How many pictures to download at once (default 8).')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    C.require_target()
    C.apply_dat_options(a)
    only = [n for x in C.split_list(a.only) for n in (C.ARCADE_PARTS if x.upper() == 'ARCADE' else [x.upper()])]
    wrong = [n for n in only if n not in {s['Name'] for s in SYSTEMS}]
    if wrong:
        raise SystemExit(f"--only: {', '.join(wrong)} unknown. Use ARCADE or {' '.join(s['Name'] for s in SYSTEMS)}")
    failed = []
    for s in SYSTEMS:
        if not only or s['Name'] in only:
            # one system's trouble (GitHub unreachable for a moment) never stops the others
            try:
                system(s, a.parallel)
            except Exception as e:
                warn(f"  {s['Name']}: no cover art this time ({e})")
                failed.append(s['Name'])
    if failed:
        warn(f"No cover art for {', '.join(failed)}: run cover-art again later (pictures you already have are kept).")
        return 1
    return 0
