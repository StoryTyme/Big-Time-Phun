"""watcho: what the files you downloaded are, and putting the games where Add games looks (Boffo Will Watcho).

  romtools watcho "C:\\Users\\me\\Downloads\\Some Game.zip"          # only says what it is
  romtools watcho "C:\\Users\\me\\Downloads" --move                  # takes in the games and patches of a folder
  romtools watcho --put-back 3                                      # the last three go back where they were

Only what is surely a game moves: one the databases know by its contents, or a kind of file only that system has. A disc image goes by what
is in it. Anything else stays: a picture, a program, a .zip with other things in it. Games go to <your folder for games you got>/<system>/,
patches to your patches folder. Nothing is overwritten and nothing is deleted; what moved is kept in watcho.json."""
import argparse
import csv
import datetime as dt
import filecmp
import json
import os
import re
import shutil
import zipfile
import zlib

from . import badges as BD
from . import common as C
from .common import I, say

KEPT = os.path.join(C.USER_DIR, 'watcho.json')
MOST = 500   # so many moves are remembered
GAME, PATCH, PARTS, BROKEN, UNSURE, OTHER = 'game', 'patch', 'parts', 'broken', 'unsure', 'other'
# kinds of files only games have: others (.md, .bin, .vb, .col, .rom, .fig...) are something else as often, and need to be known by their contents
ONLY_GAMES = re.compile(r'\.(nes|fds|sfc|smc|gb|gbc|gba|nds|cia|z64|n64|v64|sms|gg|32x|pce|a26|a78|ngp|ngc|wsc|cso|cdi|gdi)$', I)
PROGRAM = re.compile(r'\.(exe|dll|msi|apk|dmg|deb|app|jar|sys|bat|ps1|py|js|so|appimage)$', I)
TAGGED = re.compile(r'\((USA|Europe|Japan|World|Korea|Germany|France|Spain|Italy|Australia|Asia)\b[^)]*\)', I)   # a name as the databases give them


def hollow(path):
    """Nothing but zeros where a game starts: room kept for a file that is still to come."""
    if not ONLY_GAMES.search(path) or re.search(r'\.(cso|cdi|gdi)$', path, I):
        return False
    with open(path, 'rb') as f:
        return not any(f.read(65536))


def whole(path):
    """Is all of this file there? For folders another program is still filling: an archive is read from end to end."""
    try:
        if re.search(r'\.zip$', path, I):
            with zipfile.ZipFile(path) as z:
                return z.testzip() is None
        if re.search(r'\.(7z|rar)$', path, I) and C.seven_zip():
            import subprocess
            if len(C.archive_parts(path)) > 1 and C.archive_trouble(path):
                return True   # (judge says which parts it waits for)
            return subprocess.run([C.seven_zip(), 't', '-p-', '-bso0', '-bsp0', path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  creationflags=0x08000000 if C.IS_WINDOWS else 0).returncode == 0
        return not hollow(path)
    except (OSError, ValueError, RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error, EOFError):
        return False


def worth_a_look(name):
    """By its name alone: may this be something for the tools?"""
    from .cold_storage import may_be_game
    from .hacks import PATCH_EXT
    return bool(PATCH_EXT.search(name)) or may_be_game(name)


# ------------------------------------------------------------------ what it is
class Judge:
    def __init__(self, collection=None):
        self.root = collection or C.CURATED_ROOT
        self.s, self.names, self.lists = None, {}, {}

    def sorter(self):
        if not self.s:
            from .sort_sources import Sorter
            self.s = Sorter(None, '', None)
            self.s.load()
        return self.s

    def game_names(self, system):
        """{checksum:size: the game's name in its database}"""
        if system not in self.names:
            from .sort_sources import SYS
            s, out = SYS.get(system, {}), {}
            for f in [x for x in map(C.find_dat, s.get('Dats', []) + ([s['Redump']] if s.get('Redump') else [])) if x] + list(C.extra_dat_files(system)):
                try:
                    for g in C.parse_dat(f).findall('game'):
                        for r in g.findall('rom'):
                            if r.get('crc') and not re.search(r'\.(cue|gdi)$', r.get('name', ''), I):
                                out[f"{r.get('crc').lower()}:{r.get('size')}"] = g.get('name') or ''
                except Exception:   # (a list that can't be read: the name of the file will do)
                    continue
            self.names[system] = out
        return self.names[system]

    def there(self, folder):
        """(the names of its games the collection is missing, those it has), out of its own lists."""
        if folder not in self.lists:
            at = os.path.join(self.root, folder) if self.root else ''
            missing, have = set(), set()
            for name, column, out in (('_missing games.csv', 'No-Intro name', missing), ('_cleanup report.csv', 'NoIntro', have)):
                try:
                    with open(os.path.join(at, name), encoding='utf-8-sig', newline='') as f:
                        out.update(r.get(column) or '' for r in csv.DictReader(f) if name[1] == 'm' or r.get('Action') == 'kept')
                except (OSError, csv.Error):
                    pass
            self.lists[folder] = missing - {''}, have - {''}
        return self.lists[folder]

    def entries(self, path):
        """[(name, size, checksum)] of what is in an archive, without its texts and pictures."""
        from .clean_roms import ext_of
        from .sort_sources import TEXT_EXT
        return [e for e in self.sorter().archive_list(path) if e[1] > 0 and (PROGRAM.search(e[0]) or not TEXT_EXT.match(ext_of(e[0]).lower()))]

    def sure(self, path, system):
        """(whether this is certainly a game of the system, the names of the games in it)."""
        from . import carts as K
        from .sort_sources import SYS, sums_of
        names, disc = self.game_names(system), bool(SYS[system].get('Redump'))
        if re.search(r'\.(zip|7z|rar)$', path, I):
            some = self.entries(path)
            known = [names[f'{c.lower()}:{size}'] for _, size, c in some if f'{c.lower()}:{size}' in names]
            if any(PROGRAM.search(n) for n, _, _ in some):
                return False, []   # (a game in a program of its own)
            ok = bool(some) and (bool(known) if disc else all(f'{c.lower()}:{size}' in names or ONLY_GAMES.search(n) or K.kind_of(n) for n, size, c in some))
            return ok or disc and bool(some), list(dict.fromkeys(known))   # (a disc's system was read in it)
        if disc:
            return True, []
        if os.path.getsize(path) <= 128 * 2**20:
            with open(path, 'rb') as f:
                b = f.read()
            known = [names[x] for x in sums_of(b) if x in names]
            if known:
                return True, known[:1]
            if path.lower().endswith('.lnx'):
                return b[:4] == b'LYNX', []
            if path.lower().endswith('.3ds'):
                return b[0x100:0x104] == b'NCSD', []
        elif path.lower().endswith('.3ds'):
            with open(path, 'rb') as f:
                f.seek(0x100)
                return f.read(4) == b'NCSD', []
        return bool(ONLY_GAMES.search(path) or K.kind_of(path)) and not hollow(path), []

    def pack(self, path):
        """Is this surely a pack of games, an archive with archives in it or with games of several systems? By the names and checksums in it:
        it is opened when its games are added (packs.py)."""
        from . import packs as PK
        names = PK.names_in(path) if PK.ARCHIVE.search(path) and C.rar_part(path) < 2 else []
        if not names or any(PROGRAM.search(n) for n in names):
            return False
        inner = PK.packed(names)
        if inner:
            return 2 * sum(bool(TAGGED.search(os.path.basename(n))) for n in inner) >= len(inner)
        return PK.several_discs(names) and bool(TAGGED.search(' '.join(names))) or PK._mixed(self.sorter(), path)

    def parts_of(self, path):
        """All the files that belong to this one: the parts of a split archive, the tracks of a disc image; and those that are not there yet."""
        from . import disc_images as DI
        from .clean_discs import descriptor_files
        if C.rar_part(path):
            parts = C.archive_parts(path)
            return [parts[n] for n in sorted(parts)], [f'part {n}' for n in range(1, max(parts) + 1) if n not in parts]
        if re.search(r'\.(cue|gdi)$', path, I):
            try:
                tracks = list(dict.fromkeys(descriptor_files(path)))
            except OSError:
                return [path], []
            mine = [t for t in tracks if C.same_path(os.path.dirname(os.path.abspath(t)), os.path.dirname(os.path.abspath(path)))]   # (never a file from elsewhere)
            return [path] + [t for t in mine if os.path.exists(t)], [os.path.basename(t) for t in tracks if t not in mine or not os.path.exists(t)]
        if DI.IMAGE_EXT.search(path):
            some = DI.companions(path)
            return [path] + some, [os.path.basename(os.path.splitext(path)[0] + x) for x in DI.COMPANIONS.get(os.path.splitext(path)[1].lower(), [])[:1] if not some]
        return [path], []

    def judge(self, files):
        """[{'Path', 'With': its other files, 'What', 'System' (folder), 'Games': names, 'Missing', 'Have', 'Why'}] of these downloads."""
        from . import acquired
        from . import patchcatch as P
        out, taken, ask = [], set(), []
        key = lambda p: os.path.normcase(os.path.abspath(p))

        def put(path, what, why='', others=(), **more):
            out.append(dict(dict(Path=path, With=[p for p in others if key(p) != key(path)], What=what, System='', Games=[], Missing=[], Have=[], Why=why), **more))
        files = list(dict.fromkeys(os.path.abspath(f) for f in files if os.path.isfile(f)))
        # (what names other files first: a .bin is a track of the .cue beside it)
        for f in sorted(files, key=lambda p: 0 if re.search(r'\.(cue|gdi)$', p, I) else 1 if re.search(r'\.(mds|ccd|nrg)$', p, I) else 2):
            if key(f) in taken:
                continue
            others, gone = self.parts_of(f)
            first = others[0]
            taken |= {key(p) for p in others + [f]}
            if P.is_patch(f):
                put(f, PATCH)
                continue
            if gone:
                put(first, PARTS, 'waiting for ' + ', '.join(gone[:3]) + (f' and {len(gone) - 3} more' if len(gone) > 3 else ''), others)
                continue
            if re.search(r'\.md$', first, I) and os.path.getsize(first) < 32768:   # (a text: no Mega Drive game is that small)
                put(first, OTHER, '', others)
                continue
            why = C.archive_trouble(first)
            if not why and re.search(r'\.zip$', first, I) and not zipfile.is_zipfile(first):
                why = C.not_opened(first)
            if why:   # (only said of what looks like a game: other broken downloads are not for these tools)
                put(first, BROKEN if TAGGED.search(os.path.basename(first)) or C.rar_part(first) else OTHER, why, others)
                continue
            ask.append((first, others))
        if ask:
            got = acquired.identify([f for f, _ in ask], self.sorter())
            system = {key(f): folder for folder, some in got['Own'].items() for f in some}
            from .clean_arcade import FOLDER
            from .sort_sources import SYS
            name_of = {s['Folder']: n for n, s in SYS.items()}
            for f, others in ask:
                folder = system.get(key(f))
                if folder == FOLDER:
                    put(f, GAME, others=others, System=folder)
                    continue
                try:
                    if folder and re.search(r'\.(bin|img|raw|wav)$', f, I) and SYS[name_of[folder]].get('Redump'):
                        put(f, PARTS, 'it is a track of a disc, waiting for its .cue', others, System=folder)
                        continue
                    ok, games = self.sure(f, name_of[folder]) if folder else (False, [])
                except (OSError, ValueError, KeyError, RuntimeError, NotImplementedError, zipfile.BadZipFile) as e:
                    put(f, OTHER, str(e), others)
                    continue
                if not ok and self.pack(f):
                    put(f, GAME, others=others, Pack=True)
                    continue
                if not ok:
                    hint = folder or TAGGED.search(os.path.basename(f)) or re.search(r'\.(iso|chd|cue|gdi|ccd|mds|nrg|img)$', f, I)
                    put(f, UNSURE if hint else OTHER, 'it could be a game, but nothing in it says so for sure' if hint else '', others)
                    continue
                missing, have = self.there(folder)
                put(f, GAME, others=others, System=folder, Games=games, Missing=[g for g in games if g in missing], Have=[g for g in games if g in have and g not in missing])
        return out


# ------------------------------------------------------------------ and where it goes
def record():
    try:
        with open(KEPT, encoding='utf-8') as f:
            d = json.load(f)
        return [x for x in d if isinstance(x, dict) and isinstance(x.get('Files'), list)] if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def write(rows):
    C.mkdir(os.path.dirname(KEPT))
    with open(KEPT + '.part', 'w', encoding='utf-8') as f:
        json.dump(rows[-MOST:], f, ensure_ascii=False, indent=1)
    os.replace(KEPT + '.part', KEPT)


def room(files, folder):
    """Is there room for copies of these?"""
    while folder and not os.path.isdir(folder):
        folder = os.path.dirname(folder)
    return shutil.disk_usage(folder or '.').free > sum(os.path.getsize(f) for f in files) + (1 << 28)


def carry(files, folder, copy=False):
    """Moves (or copies) files that belong together into this folder; into a new one in it when one of the names is taken. [(from, to)]. All of them, or none."""
    C.mkdir(folder)
    at, n = folder, 1
    while any(os.path.exists(os.path.join(at, os.path.basename(f))) for f in files):
        n += 1
        at = os.path.join(folder, f'{os.path.splitext(os.path.basename(files[0]))[0].strip(" .")} ({n})')
    C.mkdir(at)
    done = []
    try:
        for f in files:
            to = os.path.join(at, os.path.basename(f))
            if copy:
                try:
                    shutil.copy2(f, to + '.part')
                    os.replace(to + '.part', to)
                finally:
                    if os.path.exists(to + '.part'):
                        os.remove(to + '.part')
            else:
                shutil.move(f, to)
            done.append((f, to))
    except OSError:
        for f, to in done:   # (a game with half its tracks is worth nothing)
            if copy:
                os.remove(to)
            elif not os.path.exists(f):
                shutil.move(to, f)
        raise
    return done


def same_there(files, folder):
    """Are these very files there already? (Downloaded twice.)"""
    try:
        return all(os.path.isfile(to) and filecmp.cmp(f, to, False) for f in files for to in [os.path.join(folder, os.path.basename(f))])
    except OSError:
        return False


def tidy_up(path, root):
    """The folder a game came down in, when it is empty now: up to the one that is watched."""
    d = os.path.dirname(path)
    while root and C.under(d, root) and not C.same_path(d, root):
        try:
            os.rmdir(d)   # (only when it is empty)
        except OSError:
            return
        d = os.path.dirname(d)


def copied():
    """The files that were copied: they are still where they were, and are not new."""
    return {os.path.normcase(f) for x in record() if x.get('Copied') for f, _ in x['Files']}


def _entry(r, done):
    return dict({'Copied': True} if r.get('Copy') else {}, When=dt.datetime.now().strftime('%Y-%m-%d %H:%M'), What=r['What'], System=r['System'] or ('Pack' if r.get('Pack') else ''), Games=r['Games'], Files=[list(x) for x in done])


def take(rows, games, patches):
    """Moves what was judged: games to <games>/<system>/, patches to the patches folder. Each row gets 'To' (or stays as it is, with why).
    A row with 'Copy' is copied. 'Root': the folder that is watched, where no empty folders are left behind."""
    from . import patchcatch as P
    book = record()
    for r in rows:
        if r['What'] not in (GAME, PATCH) or not (games if r['What'] == GAME else patches):
            continue
        if r['What'] == PATCH:
            try:
                to = P.put_away(r['Path'], patches, *(r.get('For') or ('', '')), copy=bool(r.get('Copy')))
            except OSError as e:
                r['Why'] = f'it could not be moved: {e.strerror or e}'
                continue
            if to != r['Path']:
                book.append(_entry(r, [(r['Path'], to)]))
                write(book)
                tidy_up(r['Path'], r.get('Root'))
            r['To'] = to
            continue
        files = [r['Path']] + r['With']
        folder = os.path.join(games, r['System'] or 'Packs')
        if C.under(r['Path'], games):
            r['To'] = r['Path']   # (it came down in the right place)
            continue
        try:
            if same_there(files, folder):
                r['Why'] = 'it is there already: downloaded twice'
                continue
            if r.get('Copy') and not room(files, folder):
                r['Why'] = f'there is not enough room in {games} for a copy'
                continue
            done = carry(files, folder, bool(r.get('Copy')))
        except OSError as e:
            r['Why'] = f'it could not be moved: {e.strerror or e}'
            continue
        r['To'] = done[0][1]
        book.append(_entry(r, done))
        write(book)   # (after each: a run that is stopped has lost nothing)
        tidy_up(r['Path'], r.get('Root'))
    return rows


def put_back(some):
    """These moves undone: each file goes back where it was downloaded. (how many, [what could not and why])"""
    book, n, bad = record(), 0, []
    for x in some:
        gone = [to for _, to in x['Files'] if not os.path.isfile(to)]
        there = [f for f, _ in x['Files'] if os.path.exists(f)]
        same = bool(x.get('Copied')) and not gone and len(there) == len(x['Files']) and all(filecmp.cmp(f, to, False) for f, to in x['Files'])
        name = os.path.basename(x['Files'][0][0])
        if (gone or there) and not same:
            bad.append(f"{name}: " + ('it is no longer where it was put' if gone else 'there is a file of that name in the old place'))
            continue
        try:
            for f, to in x['Files']:
                if same:   # (the file it was copied from is still there: the copy goes)
                    os.remove(to)
                    continue
                C.mkdir(os.path.dirname(f))
                shutil.move(to, f)
        except OSError as e:
            bad.append(f'{name}: {e.strerror or e}')
            continue
        try:
            os.rmdir(os.path.dirname(x['Files'][0][1]))   # (only when it is empty)
        except OSError:
            pass
        n += 1
        BD.earn('thoughts')
        book = [y for y in book if y != x]
        write(book)
    return n, bad


def told(r):
    """One of them, in a line."""
    name, games = C.readable(os.path.basename(r['Path'])), r['Games']
    if r['What'] == GAME:
        more = (f"{C.many(len(r['Missing']), 'game')} you were missing" if len(r['Missing']) > 1 else 'you were missing it' if r['Missing'] else
                ('you have them already' if len(games) > 1 else 'you have it already') if games and len(r['Have']) == len(games) else '')
        what = ('a pack of games: ' if r.get('Pack') else f"{r['System']}: ") + (games[0] if len(games) == 1 else f'{len(games)} games in {name}' if games else name) + (f' ({more})' if more else '')
    else:
        what = {PATCH: 'a patch: ', PARTS: 'not whole yet: ', BROKEN: 'broken: ', UNSURE: 'left alone: ', OTHER: 'not for these tools: '}[r['What']] + name
    return what + (f", {r['Why']}" if r['Why'] and r['What'] != OTHER else '')


# ------------------------------------------------------------------ the command
def add_parser(sub):
    p = sub.add_parser('watcho', help='Say what downloads are, and put the games and patches where the tools look (Boffo Will Watcho).', description=__doc__,
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('path', nargs='*', help='Files, or folders (only the files in the folder itself).')
    p.add_argument('--move', action='store_true', help='Move the games to your folder for games you got, and the patches to your patches folder.')
    p.add_argument('--copy', action='store_true', help='With --move: copy them, and leave the files where they are.')
    p.add_argument('--patches', help='Your patches folder (without it patches stay where they are).')
    p.add_argument('--for', dest='for_game', nargs=2, metavar=('SYSTEM', 'GAME'), help='The game the patches are for: they go in a folder of it.')
    p.add_argument('--put-back', type=int, metavar='N', help='Put the last N things back where they were downloaded.')
    p.add_argument('--results', help=argparse.SUPPRESS)
    p.add_argument('--target', help='Where the collection is (default: as chosen in the window, or ROM_TARGET).')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    if a.target:
        C.CURATED_ROOT = a.target
    C.apply_dat_options(a)
    if a.put_back:
        n, bad = put_back(record()[-a.put_back:][::-1])
        say(f"{C.many(n, 'thing')} put back." + ''.join(f'\n  {x}' for x in bad))
        return 1 if bad else 0
    files = []
    for p in a.path:
        if os.path.isdir(p):
            files += [e.path for e in os.scandir(p) if e.is_file() and worth_a_look(e.name)]
        elif os.path.isfile(p):
            files.append(p)
        else:
            say(f'Not found: {p}')
    if not files:
        raise SystemExit('Nothing to look at: name files you downloaded, or the folder they are in.')
    rows = Judge().judge(sorted(files, key=str.lower))
    for r in rows:
        if r['What'] == PATCH and a.for_game:
            r['For'] = a.for_game
    for r in rows:
        r['Copy'] = a.copy
    if a.move:
        if not C.ACQUIRED_ROOT and any(r['What'] == GAME for r in rows):
            say('There is no folder for games you got yet: choose one first (Add games tab, or --acquired-path of another command). The games stay where they are.')
        take(rows, C.ACQUIRED_ROOT, a.patches)
    for r in rows:
        say('  ' + told(r) + (f"\n      -> {r['To']}" if r.get('To') and r['To'] != r['Path'] else ''))
    if a.results:
        with open(a.results, 'w', encoding='utf-8', errors='surrogatepass') as f:
            json.dump(rows, f)
    return 0
