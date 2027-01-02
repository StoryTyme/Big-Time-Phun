"""find-hacks: ROM hacks, translations and improvements that fit the games you have.

The list is romhack-catalogue (github.com/adamPlusPlus/romhack-catalogue, CC BY-SA 4.0): for each hack its name, makers and page,
and the checksum of the game it is made for. It covers SNES, Nintendo 64 and Game Boy Advance. It is asked for at most once a day,
and only what changed is fetched; without internet the copy from before is used.

A hack fits when the exact game it is made for is in your collection, told by checksum. Nothing is patched and no hack is downloaded:
you get its page. Patch it with add-hacks (Patch my games... in the window) once you have it.
"""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib

from . import common as C
from .clean_roms import to_z64
from .common import I, say, warn

HOME = 'https://github.com/adamPlusPlus/romhack-catalogue'
LIST = 'https://raw.githubusercontent.com/adamPlusPlus/romhack-catalogue/main/v1/'
CREDIT = 'romhack-catalogue, with data of SMW Central, Romhacking.com, RetroAchievements and libretro'
DAY = 24 * 3600
FORMAT, BIGGEST = 1, 40 << 20
BIG = 80 << 20   # (a bigger file is no cartridge game)
# the list's names for systems -> the collection's folders (more than it has today: it may grow)
FOLDERS = {'snes': 'SNES', 'n64': 'Nintendo 64', 'gba': 'Game Boy Advance', 'nes': 'NES', 'gb': 'Game Boy', 'gbc': 'Game Boy Color', 'md': 'Mega Drive', 'genesis': 'Mega Drive', 'nds': 'Nintendo DS'}
FITS, OTHER, NOT_HERE, HAVE = 'Fits your game', 'Needs another version', 'Game not here', 'In your collection'
KINDS = {'hack': 'Hack', 'translation': 'Translation', 'improvement': 'Improvement'}
ROM = re.compile(r'\.(sfc|smc|z64|n64|v64|gba|nes|gb|gbc|md|gen|nds)$', I)


class NoList(Exception):
    """There is no list to show, and why."""


def folder():
    return os.path.join(C.O.dat_dir, 'hacks')


def _get(path):
    req = urllib.request.Request(LIST + path, headers={'User-Agent': 'rom-tools/1.0'})
    with urllib.request.urlopen(req, timeout=40) as r:
        data = r.read(BIGGEST + 1)
    if len(data) > BIGGEST:
        raise ValueError('the list is far bigger than it should be')
    return data


def _keep(name, data):
    C.mkdir(folder())
    to = os.path.join(folder(), name)
    with open(to + '.part', 'wb') as f:
        f.write(data)
    C.replace(to + '.part', to)


def _read(name):
    try:
        with open(os.path.join(folder(), name), encoding='utf-8') as f:
            x = json.load(f)
        return x if isinstance(x, dict) else None
    except (OSError, ValueError):
        return None


def _index(data):
    x = json.loads(data)
    if not isinstance(x, dict) or not isinstance(x.get('files'), dict):
        raise ValueError('it is not the list that was expected')
    if x.get('format') != FORMAT:
        raise NoList('The list of hacks has a new form, which needs a newer version of these tools.')
    return x


def refresh(force=False):
    """Fetches what is new, at most once a day. Returns what to say when that did not work ('' when all is well)."""
    mine, at = _read('index.json'), os.path.join(folder(), 'index.json')
    if mine and not force and 0 <= time.time() - os.path.getmtime(at) < DAY:
        return ''
    try:
        data = _get('index.json')
        x = _index(data)
        for system, f in x['files'].items():
            if system not in FOLDERS or not isinstance(f, dict) or not re.fullmatch(r'hacks/[a-z0-9]+\.json', str(f.get('path'))):
                continue
            to = os.path.join(folder(), system + '.json')
            if os.path.exists(to) and mine and mine['files'].get(system, {}).get('sha256') == f.get('sha256'):
                continue
            say(f'  Fetching the list of {FOLDERS[system]} hacks')
            d = _get(f['path'])
            if hashlib.sha256(d).hexdigest() != f.get('sha256'):
                raise ValueError(f'the list of {FOLDERS[system]} hacks did not arrive whole')
            _keep(system + '.json', d)
        _keep('index.json', data)   # (last: what is named there is there)
        return ''
    except NoList:
        if mine:
            return 'There is a newer list, for which these tools need an update.'
        raise
    except (OSError, ValueError) as e:
        why = str(getattr(e, 'reason', '') or e)
        if not mine:
            raise NoList(f'The list of hacks could not be fetched: {why}') from e
        return f"The list could not be looked at again ({why}): this is the one of {time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(at)))}."


# ------------------------------------------------------------------ your games
def _crc(data):
    return format(zlib.crc32(data), '08x')


def _crcs(path, system):
    """The checksums a file's games go by: as they are, and as the list has them when yours are kept another way (an N64 game in another
    byte order, an SNES game with a copier's 512 bytes in front)."""
    def bare(head, size, read):
        if system == 'Nintendo 64' and head[:1] in (b'\x37', b'\x40'):
            return [_crc(to_z64(read()))]
        return [_crc(read()[512:])] if system == 'SNES' and size % 1024 == 512 and size > 512 else []
    if path.lower().endswith('.zip'):
        out = []
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                if i.file_size:
                    out.append(format(i.CRC, '08x'))
                    if i.file_size <= BIG and (system == 'Nintendo 64' or system == 'SNES' and i.file_size % 1024 == 512):
                        with z.open(i) as f:
                            head = f.read(4)
                        out += bare(head, i.file_size, lambda: z.read(i))
        return out
    if ROM.search(path) and os.path.getsize(path) <= BIG:
        with open(path, 'rb') as f:
            data = f.read()
        return [_crc(data)] + bare(data[:4], len(data), lambda: data)
    return []


def owned(target, system):
    """{checksum: the game's path in the system's folder}. What a file holds is noted, and read again only when it changed."""
    top, book = os.path.join(target, system), os.path.join(folder(), 'mine.json')
    known = _read('mine.json') or {}
    key = os.path.normcase(os.path.abspath(top))
    old, new, out = known.get(key) or {}, {}, {}
    todo = []
    for d, dirs, fs in os.walk(top):
        dirs[:] = sorted(x for x in dirs if x not in ('Cover Art', 'Manuals'))
        for f in sorted(fs):
            if f.startswith('_') or not (f.lower().endswith('.zip') or ROM.search(f)):
                continue
            p = os.path.join(d, f)
            rel = os.path.relpath(p, top).replace(os.sep, '/')
            try:
                s = os.stat(p)
            except OSError:
                continue
            was = old.get(rel)
            if was and was[:2] == [s.st_size, s.st_mtime_ns]:
                new[rel] = was
            else:
                todo.append((rel, p, s))

    def look(x):
        try:
            return x, _crcs(x[1], system)
        except (OSError, zipfile.BadZipFile, zlib.error, EOFError, ValueError, NotImplementedError, RuntimeError):
            return x, []
    for (rel, _, s), crcs in C.pmap(look, todo):
        new[rel] = [s.st_size, s.st_mtime_ns, crcs]
    for rel in sorted(new, key=lambda r: (r.startswith('Hacks/'), r.upper())):   # (a game beside the hacks comes first)
        for c in new[rel][2]:
            out.setdefault(c, rel)
    if new != old:
        known[key] = new
        try:
            C.mkdir(folder())
            with open(book + '.part', 'w', encoding='utf-8') as f:
                json.dump(known, f, ensure_ascii=False)
            C.replace(book + '.part', book)
        except OSError:
            pass   # (only slower the next time)
    return out


# ------------------------------------------------------------------ the two together
def _words(x, most=200):
    """Text from the list, as it can be shown: one line, not endless."""
    return ' '.join(re.sub(r'[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]', ' ', str(x if x is not None else '')).split())[:most]


def _name(x, most):
    """A title as it is read: Legend of Zelda, The - A Link to the Past -> The Legend of Zelda - A Link to the Past."""
    return re.sub(r'^([^-:]+?), (The|A|An)(?=$| - |: )', r'\2 \1', _words(x, most))


def _page(u):
    """A web address as it can be opened; '' for anything else."""
    u = str(u or '')
    try:
        p = urllib.parse.urlsplit(u)
        return u if p.scheme in ('https', 'http') and p.hostname and '@' not in p.netloc and not re.search(r'[\s\x00-\x1f"\'<>\\^`{|}]', u) and len(u) < 1000 else ''
    except ValueError:
        return ''


def _patch_page(versions):
    """Where RetroAchievements keeps the patch: its page on GitHub, not the file itself."""
    for v in versions:
        m = re.match(r'https://raw\.githubusercontent\.com/RetroAchievements/RAPatches/main/(.+)$', _page((v.get('patch') or {}).get('url')))
        if m:
            return 'https://github.com/RetroAchievements/RAPatches/blob/main/' + m[1]
    return ''


def _dicts(x):
    return [y for y in x if isinstance(y, dict)] if isinstance(x, list) else []


def _hashes(x):
    return [c.lower() for c in x if isinstance(c, str)] if isinstance(x, list) else []


def rows(target, only=None, tell=lambda system: None):
    """Every hack on the list for the systems of the collection (only: these folders), with what it means for your games; and how many
    for adults were left out."""
    out, adult = [], 0
    for system, where in FOLDERS.items():
        x = _read(system + '.json') if (not only or where in only) else None
        if not x or x.get('format') != FORMAT:
            continue
        tell(where)
        mine = owned(target, where) if os.path.isdir(os.path.join(target, where)) else {}
        releases = {}
        for title, rs in (x.get('games') or {}).items() if isinstance(x.get('games'), dict) else ():
            releases[title] = next((mine[c] for r in _dicts(rs) for c in _hashes([r.get('crc32')]) if c in mine), '')
        for r in _dicts(x.get('records')):
            if not isinstance(r.get('title'), str) or not _words(r['title']):
                continue
            if r.get('mature'):
                adult += 1
                continue
            versions = _dicts(r.get('versions'))
            base = r.get('base') if isinstance(r.get('base'), dict) else {}
            roms = _dicts(base.get('roms'))
            wants = [c for v in versions for c in _hashes(v.get('base'))] + _hashes([q.get('crc32') for q in roms])
            made = [c for v in versions if isinstance(v.get('result'), dict) for c in _hashes([v['result'].get('crc32')])]
            title = _name(base.get('title'), 120)
            got, fit, other = next((mine[c] for c in made if c in mine), ''), next((mine[c] for c in wants if c in mine), ''), releases.get(base.get('title'), '')
            needs = ', '.join(dict.fromkeys(_words(q.get('name'), 120) for q in roms if q.get('name')))
            page = _page(r.get('page')) or next((p for s in _dicts(r.get('sources')) for p in [_page(s.get('page'))] if p), '')
            out.append({'Id': _words(r.get('id')), 'Title': _name(r['title'], 140), 'System': where, 'Kind': KINDS.get(r.get('kind'), 'Hack'), 'Language': _words(r.get('language'), 30),
                        'Authors': _words(', '.join(map(str, r['authors'])) if isinstance(r.get('authors'), list) else ''), 'For': title, 'Needs': needs,
                        'Fits': HAVE if got else FITS if fit else OTHER if other else NOT_HERE, 'File': got or fit or other, 'Base': fit or other, 'Page': page, 'Patch': _patch_page(versions),
                        'Version': _words(versions[0].get('name'), 40) if versions else '', 'Tags': _words(', '.join(map(str, r['tags'])) if isinstance(r.get('tags'), list) else ''),
                        'Exits': r['exits'] if isinstance(r.get('exits'), int) else 0, 'Demo': bool(r.get('demo'))})
    order = {FITS: 0, HAVE: 1, OTHER: 2, NOT_HERE: 3}
    out.sort(key=lambda r: (order[r['Fits']], r['For'].upper(), r['Title'].upper()))
    return out, adult


def in_english(r):
    """Playable in English as far as the list tells: a translation into another language isn't."""
    return r['Kind'] != 'Translation' or r['Language'] in ('', 'English')


def words_of(r):
    return ' '.join((r['Title'], r['For'], r['Authors'], r['Tags'], r['Kind'], r['Language'])).lower()


def called(r):
    """Its title, with the language of a translation unless the title says it."""
    lang = r['Language'] if r['Kind'] == 'Translation' else ''
    return r['Title'] + (f' ({lang})' if lang and lang.lower() not in r['Title'].lower() else '')


def about(r):
    """What is worth knowing of one, in short lines."""
    out = []
    if r['Fits'] == OTHER:
        out.append(f"Made for: {r['Needs']}. You have another version." if r['Needs'] else 'Made for another version than yours.')
    elif r['Fits'] == NOT_HERE and r['Needs']:
        out.append(f"Made for: {r['Needs']}")
    for name, v in (('By', r['Authors']), ('Version', r['Version']), ('Language', r['Language']), ('Levels to finish', str(r['Exits'] or '')), ('More', r['Tags'])):
        if v:
            out.append(f'{name}: {v}')
    if r['Demo']:
        out.append('A demo: not the whole game.')
    return out


# ------------------------------------------------------------------ other sites, in your browser
def look_for(text):
    """What to search a hack site for: the game's name without its subtitle, article and region. 'The Legend of Zelda - A Link to the Past' -> 'Legend of Zelda'."""
    t = re.split(r' - |: |\(|\[', _name(text, 120).strip())[0].strip() or _words(text, 120)
    return re.sub(r'^(The|A|An)\s+(?=\S)', '', t, flags=I)


def look_on(*names):
    """[(what the menu says, address)] of the searches for hacks of this game, by each of these names of it. These sites turn programs away: an address is only ever
    opened in your browser, never read from here. Mario games have SMW Central first."""
    text = ' / '.join(x for x in names if x)
    wanted = {n.lower(): n for n in map(look_for, reversed([x for x in names if x])) if re.search(r'[^\W_]', n)}
    if not wanted:
        return []
    out = [(f'{n} on romhacking.net', f'https://www.romhacking.net/?page=hacks&title={urllib.parse.quote_plus(n)}&hacksearch=Go') for n in reversed(wanted.values())]
    if re.search(r"\bmario\b|\byoshi'?s island\b", text, I):
        what, part = (('Super Mario 64', 'sm64hacks') if re.search(r'\bmario 64\b', text, I) else ("Yoshi's Island", 'yihacks') if re.search(r"\byoshi'?s island\b", text, I)
                      else ('Super Mario World', 'smwhacks'))
        out.insert(0, (f'{what} hacks on SMW Central', 'https://www.smwcentral.net/?p=section&s=' + part))
    return out


# ------------------------------------------------------------------ the command
def add_parser(sub):
    p = sub.add_parser('find-hacks', help='List ROM hacks that fit the games you have (SNES, N64, GBA), with their pages.', description=__doc__,
                       formatter_class=__import__('argparse').RawDescriptionHelpFormatter)
    p.add_argument('words', nargs='*', help='Only hacks with these words in their name, game, makers or tags.')
    p.add_argument('--only', help='Only these systems: SNES, N64, GBA.')
    p.add_argument('--all', action='store_true', help='Also those for games or versions you do not have.')
    p.add_argument('--every-language', action='store_true', help='Also translations into other languages than English.')
    p.add_argument('--most', type=int, default=50, help='How many to show (default 50; 0: all).')
    p.add_argument('--fetch', action='store_true', help='Look for a newer list now, whatever the age of the one here.')
    p.add_argument('--target', help='Where the collection is (default: as chosen in the window, or ROM_TARGET).')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    C.apply_dat_options(a)
    target = a.target or C.CURATED_ROOT
    if not a.target:
        C.require_target()
    short = {'SNES': 'SNES', 'N64': 'Nintendo 64', 'GBA': 'Game Boy Advance'}
    only = [short.get(x.upper()) for x in C.split_list([a.only])] if a.only else []
    if None in only:
        raise SystemExit(f"--only: use {', '.join(short)}")
    try:
        said = refresh(a.fetch)
    except NoList as e:
        raise SystemExit(str(e))
    if said:
        warn('  ' + said)
    got, _ = rows(target, only)
    want = [w.lower() for w in a.words]
    got = [r for r in got if (a.all or r['Fits'] in (FITS, HAVE)) and (a.every_language or in_english(r)) and all(w in words_of(r) for w in want)]
    say(f"{C.many(len(got), 'hack')}{'' if a.all else ' for games you have'}")
    at = None
    for r in got[:a.most or None]:
        if at != (r['System'], r['For']):
            at = r['System'], r['For']
            say(f"\n{r['For'] or 'Game not known'} ({r['System']})")
        say(f"  {called(r)}" + (f" by {r['Authors']}" if r['Authors'] else '') +
            (f"  [{r['Fits']}]" if r['Fits'] != FITS else ''))
        if r['Page']:
            say(f"    {r['Page']}")
    if a.most and len(got) > a.most:
        say(f'\n... and {len(got) - a.most:,} more: add a word to search for, or --most 0')
    say(f'\nList: {CREDIT} ({HOME})')
    return 0
