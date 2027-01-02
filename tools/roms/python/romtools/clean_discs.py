"""clean-discs: builds a curated folder per disc system: PlayStation, PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD, Sega CD, 3DO, Neo Geo CD, GameCube.

Identifies discs by track checksums against the Redump databases (by name when that fails), keeps
one version of each game (best region, latest revision, released before preproduction), and stores
each game as one zip holding all its discs, with the .cue/.gdi rewritten to the new track names and
an .m3u for multi-disc games. A game you only have as .chd (or, for PSP, .cso, and for GameCube .rvz, .gcz, .ciso or .wia) stays as it is.
Older .nrg / .mds / .ccd images, and PlayStation games packed for the PSP (.pbp), are converted to .cue/.bin (disc_images.py). A Dreamcast .cdi goes in the zip as
it is; it is never taken for the official release, so an official disc of the same game wins. An English fan
translation is kept when the game has no official English version. Emulator folders (holding an .exe/.dll), files
up to 2 MB, archives with no disc inside, BIOS packs and boot/swap discs are skipped.

  plan  (default) writes romtools/reports/<system>.csv only
  copy  builds <target>/<system folder> (it must not exist yet)
  add   adds discs not in an existing folder yet (a game you have in another version is not added)
"""

import argparse
import os
import re
import shutil
import threading
import subprocess
import time
import uuid
import zipfile

from . import common as C
from . import slow as SL
from . import disc_images as DI
from . import gc_files as GC
from . import rewind as RW
from . import rollup as RO
from . import swap as SW
from . import tally as TL
from .common import I, say, warn
from .clean_roms import COLUMNS, ext_of, leaf, left_out_now, rel_out, sort_key, stem, zip_entries
from .slow import file_crc  # noqa: F401


def _win(*paths):
    """Default source folders, in the main folder to build from (common.SETS_ROOT)."""
    return C.sets_paths(*paths)


SYSTEMS = [
    {'Name': 'PS1', 'Dat': 'Sony - PlayStation (Redump)', 'Folder': 'PlayStation', 'Sources': _win(r'Playstation')},
    {'Name': 'PS2', 'Dat': 'Sony - PlayStation 2 (Redump)', 'Folder': 'PlayStation 2', 'Sources': _win(r'PS2 ROMs')},
    {'Name': 'PSP', 'Dat': 'Sony - PlayStation Portable (Redump)', 'Folder': 'PlayStation Portable', 'Sources': []},
    {'Name': 'SAT', 'Dat': 'Sega - Saturn (Redump)', 'Folder': 'Saturn', 'Sources': []},
    {'Name': 'DC', 'Dat': 'Sega - Dreamcast (Redump)', 'Folder': 'Dreamcast', 'Sources': _win(r'Dreamcast ROMs')},
    {'Name': 'PCECD', 'Dat': 'NEC - PC Engine CD & TurboGrafx CD (Redump)', 'Folder': 'TurboGrafx-CD', 'Sources': []},
    {'Name': 'SCD', 'Dat': 'Sega - Mega CD & Sega CD (Redump)', 'Folder': 'Sega CD', 'Sources': []},
    {'Name': '3DO', 'Dat': 'Panasonic - 3DO Interactive Multiplayer (Redump)', 'Folder': '3DO', 'Sources': []},
    {'Name': 'NGCD', 'Dat': 'SNK - Neo Geo CD (Redump)', 'Folder': 'Neo Geo CD', 'Sources': []},
    {'Name': 'GC', 'Dat': 'Nintendo - GameCube (Redump)', 'Folder': 'GameCube', 'Sources': []},
]
SYSTEMS.sort(key=lambda s: C.system_rank(s['Name']))


def safe_name(name):
    n = re.sub(r'\s+', ' ', re.sub(r'[/\\]', '-', re.sub(r'[?*"<>|]', '', name.replace(':', ' -'))))
    return n.strip().rstrip('.')


def descriptor_files(path):
    """Files a .cue or .gdi refers to, as full paths."""
    d = os.path.dirname(path)
    names = []
    with open(path, encoding='utf-8', errors='surrogateescape') as f:
        for line in f:
            if path.lower().endswith('.cue'):
                m = re.match(r'^\s*FILE\s+"([^"]+)"', line, I) or re.match(r'^\s*FILE\s+(\S+)', line, I)
                if m:
                    names.append(m.group(1))
            else:
                m = re.match(r'^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"]+)"|(\S+))', line)
                if m:
                    names.append(m.group(1) or m.group(2))
    return [os.path.join(d, n) for n in names]


def walk(folder):
    out = []
    for d, dirs, files in os.walk(folder):
        dirs.sort(key=str.upper)
        out += [os.path.join(d, f) for f in sorted(files, key=str.upper)]
    return out


# A disc image is far bigger than this; .bin/.img/.iso files up to it are BIOS dumps, saves and the like
MIN_DISC = 2 << 20
# Archive members that make it a disc game (anything else, e.g. a video or a text guide, is not one)
DISC_MEMBER = re.compile(r'\.(cue|gdi|iso|gcm|bin|img|chd|cso|nrg|mds|mdf|ccd|cdi|pbp|rvz|wia|gcz|ciso)$', I)
DISC_DATA = re.compile(r'\.(iso|gcm|bin|img|chd|cso|nrg|mdf|cdi|raw|pbp|rvz|wia|gcz|ciso)$', I)   # those holding the disc's data


def emulator_dirs(files):
    """Folders holding a program (.exe/.dll): an emulator bundled with a set, with its BIOS, saves and states.
    {normcase(folder): folder as written}."""
    return {os.path.normcase(os.path.dirname(f)): os.path.dirname(f) for f in files if re.search(r'\.(exe|dll)$', f, I)}


def archive_discs(members):
    """What an archive's files (name, size, crc) say about it: ('', its .cdi images when those are its only discs),
    or (why it is not a disc game, [])."""
    if not any(DISC_MEMBER.search(n) for n, _, _ in members):
        if any(re.search(r'\.(zip|7z|rar)$', n, I) for n, _, _ in members):
            return 'no disc image inside, only other archives: unpack it first', []
        return 'no disc image inside (not a game)', []
    split = [(re.split(r'[\\/]', n.lower()), n, s) for n, s, _ in members]
    programs = {tuple(p[:-1]) for p, n, _ in split if re.search(r'\.(exe|dll)$', n, I)}
    data = [(p, n, s) for p, n, s in split if DISC_DATA.search(n) and (s > MIN_DISC or n.lower().endswith('.pbp'))]
    if not data:
        return 'no disc image inside, only small files (a BIOS, saves or a tool)', []
    data = [n for p, n, _ in data if not any(tuple(p[:len(e)]) == e for e in programs)]
    if not data:
        return 'not a game (an emulator or another program)', []
    if all(n.lower().endswith('.cdi') for n in data) and not any(re.search(r'\.(cue|gdi|mds|ccd)$', n, I) for _, n, _ in split):
        if len({re.sub(r'\d+', '#', leaf(n.replace('/', os.sep)).lower()) for n in data}) > 1:
            return 'several different .cdi images inside: unpack it first', []
        return '', data
    return '', []


def unit_name(unit):
    """The game's name as its file gives it. A .pbp named EBOOT, as the PSP wants, gives the title in it instead."""
    return unit.get('Name') or stem(unit['Path'])


def pbp_units(f):
    """A .pbp's units: one per disc in it. One that can't be read is one unit, with the reason in Problem."""
    unit = {'Kind': 'image', 'Path': f, 'Files': [f], 'Number': 1}
    try:
        with open(f, 'rb') as fh:
            info = DI.pbp_info(fh)
    except (DI.ImageError, OSError) as e:
        return [dict(unit, Problem=str(e))]
    name = stem(f)
    if re.match(r'^(eboot|pboot)$', name, I):
        name = re.sub(r'[\s\x00-\x1f]+', ' ', info['Title']).strip() or leaf(os.path.dirname(f))
    n = len(info['Discs'])
    if n < 2:
        return [dict(unit, Name=name)]
    base = DISC_TAG.sub('', name)
    return [dict(unit, Number=i, Name=f'{base} (Disc {i})') for i in range(1, n + 1)]


def get_units(roots, quiet=False):
    """The game units in a set of source files: archives, .cue/.gdi sets, .chd/.cso and packed GameCube discs (kept as they are), .iso, .cdi,
    and .nrg / .mds / .ccd / .pbp images (converted to .cue/.bin when the game is built)."""
    files = []
    for r in roots:
        if os.path.isdir(r):
            files += walk(r)
        elif os.path.exists(r):
            files.append(r)
    emus = emulator_dirs(files)
    if emus:
        inside = lambda f: any(os.path.normcase(f).startswith(e + os.sep) for e in emus)
        if not quiet:
            for e in sorted(emus):
                say(f'  Skipped {emus[e]}: an emulator (its BIOS, saves and states are not games)')
        files = [f for f in files if not inside(f)]
    used = set()
    units = []
    have = {os.path.normcase(f) for f in files}
    for f in files:
        if not re.search(r'\.(cue|gdi)$', f, I):
            continue
        tracks = descriptor_files(f)
        missing = [t for t in tracks if not os.path.exists(t)]
        if missing:
            # (a CloneCD image beside it, as often shipped with a .cue naming another file, is used instead)
            if os.path.normcase(os.path.splitext(f)[0] + '.ccd') not in have and not quiet:
                warn(f'  {leaf(f)}: missing {leaf(missing[0])}; skipped')
            continue
        used.add(os.path.normcase(f))
        used |= {os.path.normcase(t) for t in tracks}
        units.append({'Kind': 'set', 'Path': f, 'Files': [f] + tracks})
    for f in files:
        if f.lower().endswith('.pbp'):
            used.add(os.path.normcase(f))
            units += pbp_units(f)
        elif DI.IMAGE_EXT.search(f):
            comp = DI.companions(f)
            if any(os.path.normcase(x) in used for x in comp):
                used.add(os.path.normcase(f))   # the same disc, already read through its .cue
                continue
            used.add(os.path.normcase(f))
            used |= {os.path.normcase(x) for x in comp}
            units.append({'Kind': 'image', 'Path': f, 'Files': [f] + comp})
    for f in files:
        if os.path.normcase(f) in used:
            continue
        e = ext_of(f).lower()
        if re.match(r'^\.(zip|7z|rar)$', e):
            m = re.search(r'\.part0*(\d+)\.rar$', leaf(f), I)
            if m and int(m.group(1)) != 1:
                continue
            units.append({'Kind': 'archive', 'Path': f, 'Files': [f]})
        elif e in ('.chd', '.cso') or GC.PACKED.search(f):
            units.append({'Kind': 'chd', 'Path': f, 'Files': [f]})
        elif re.match(r'^\.(iso|gcm|bin|img)$', e):
            if os.path.getsize(f) <= MIN_DISC:
                if not quiet:
                    say(f'  Skipped {f}: too small for a disc (a BIOS or save file)')
                continue
            units.append({'Kind': 'single', 'Path': f, 'Files': [f]})
        elif e == '.cdi':
            units.append({'Kind': 'cdi', 'Path': f, 'Files': [f]})
    return units


# ------------------------------------------------------------------ looser name matching
# Old sets name games their own way: "Batman Forever" for Redump's "Batman Forever - The Arcade Game", "OutRun" for
# "Sega Ages - OutRun", "House of the Dead" for "House of the Dead, The", "Discworld 2" for "Discworld II - ...".
ROMAN = {'i': '1', 'ii': '2', 'iii': '3', 'iv': '4', 'v': '5', 'vi': '6', 'vii': '7', 'viii': '8', 'ix': '9', 'x': '10'}


def words_of(title):
    """A title's words in lower case: '&' as 'and', no leading or trailing 'the', Roman numerals as digits."""
    w = re.findall(r'[a-z0-9]+', re.sub(r"'", '', title.replace('&', ' and ').lower()))
    if w[:1] == ['the']:
        w = w[1:]
    if w[-1:] == ['the']:
        w = w[:-1]
    return [ROMAN.get(x, x) if n else x for n, x in enumerate(w)]   # (not the first word: "X-Men", "I.Q.")


def loose_keys(db):
    """Built once per database: each title's words, and the words of each part between ' - '."""
    if 'Loose' not in db:
        by_title = {}
        for e in db['All']:
            by_title.setdefault(e['Title'], []).append(e)
        db['Loose'] = [(t, words_of(t), [words_of(p) for p in re.split(r'\s+-\s+', t)], es) for t, es in by_title.items()]
    return db['Loose']


def loose_match(db, name, whole=False):
    """Redump entries for a set's own title when the exact title isn't there: a title differing only in 'The' and
    numerals, then one with the name as a part between ' - ', then the same with spaces ignored, then a single title
    starting with it (also a plural), then a single title holding all its words in order. None when it stays unclear.
    whole=True: only the first three (a whole title, or a whole part of one)."""
    want = words_of(name)
    if not want:
        return None
    rows = loose_keys(db)
    joined = ''.join(want)
    for test in (lambda r: r[1] == want, lambda r: want in r[2],
                 lambda r: ''.join(r[1]) == joined or any(''.join(p) == joined for p in r[2])):   # "Afterburner" / "After Burner"
        hit = [e for r in rows if test(r) for e in r[3]]
        if hit:
            return hit
    if whole or len(''.join(want)) < 6:
        return None

    def starts(words):
        return words[:len(want)] == want or (words[:len(want) - 1] == want[:-1] and len(words) >= len(want)
                                             and words[len(want) - 1] == want[-1] + 's')

    def in_order(words):
        i = 0
        for w in words:
            if i < len(want) and w == want[i]:
                i += 1
        return i == len(want) and words[:1] == want[:1]
    for test in (starts, in_order):
        titles = [r for r in rows if test(r[1])]
        if len(titles) == 1:
            return titles[0][3]
    return None


# Discs that aren't games: boot and swap discs for playing copies on a real console
BOOT_DISC = re.compile(r'(\bboot\b|system dis[ck]|swap ?(dis[ck]|trick)|\bswap\b)', I)

# A pack of BIOS files ("Dreamcast BIOS", "psx_bios_all")
BIOS_PACK = re.compile(r'(?<![a-z])bios(?![a-z])', I)

# What a set's own name says about a disc Redump doesn't list: (T), [T+Eng], (English v1.0), (Jul 13, 2001 Prototype)...
TRANSLATION = re.compile(r'[(\[](?:T|T[+-]?En[^)\]]*|English\s*(?:v\.?\s*\d|patch|trans|dub|sub)[^)\]]*|[^)\]]*\btranslat[^)\]]*)[)\]]', I)
OTHER_TRANSLATION = re.compile(r'[(\[]T[+-](?!En)([a-z]{2,})[^)\]]*[)\]]', I)
PROTO_NAME = re.compile(r'\([^)]*\b(?:proto(?:type)?|beta|alpha|preview)\b[^)]*\)', I)
HOMEBREW_NAME = re.compile(r'\((?:homebrew|indie|aftermarket|pd|public domain)\)', I)
DISC_TAG = re.compile(r'\s*[(\[](?:disc|disk|cd)\s*(\d+)[^)\]]*[)\]]', I)
SERIAL_TAG = re.compile(r'\s*\[[A-Z]{4}-\d+\]', I)
ENGLISH = re.compile(r'\([^)]*\b(?:USA|World|Europe|UK|United Kingdom|Australia|Canada|En)\b[^)]*\)')


def name_facts(unit):
    """What the unit's file name says: Translated, OtherLanguage, Proto, Homebrew, Disc, Release (the name without its
    disc number) and Tags (how many tags it carries)."""
    n = unit_name(unit)
    d, other = DISC_TAG.search(n), OTHER_TRANSLATION.search(n)
    return {'Translated': bool(other or TRANSLATION.search(n)), 'OtherLanguage': other.group(1) if other else '',
            'Proto': bool(PROTO_NAME.search(n)), 'Homebrew': bool(HOMEBREW_NAME.search(n)), 'Disc': int(d.group(1)) if d else 0,
            'Release': SERIAL_TAG.sub('', DISC_TAG.sub('', n)).lower(), 'Tags': len(re.findall(r'[(\[]', n))}


# Region tags in set names that aren't No-Intro/Redump style: (US), (EUR), (JAP)...
SHORT_REGIONS = [(re.compile(r'\((?:US|USA|U|NTSC-U)\)', I), 'usa'), (re.compile(r'\((?:EUR?|E|PAL)\)', I), 'europe'),
                 (re.compile(r'\((?:JAP|JPN|JP|J|NTSC-J)\)', I), 'japan')]


def disc_parts(entry):
    """A Redump name around its disc number: (what every disc of the game shares, the tags after the number)."""
    base, _, rest = re.sub(r' \(Disc \d+\)', '\0', entry['Name'], count=1).partition('\0')
    return base.lower(), {t.lower() for t in re.findall(r'\([^)]*\)', rest)}


def other_discs(db, best, cands):
    """The other discs of a game whose discs have names of their own ("(Disc 1) (GDI)", "(Disc 2) (NOD)") or revisions of their own: for
    each disc number the best one's release doesn't have, the unit that fits it best."""
    if not best['Entry'] or not best['Entry']['Disc'] and '(Disc 0)' not in best['Entry']['Name']:
        return []
    base, tags = disc_parts(best['Entry'])
    same = lambda e: disc_parts(e)[0] == base and (e['Category'].lower() == 'preproduction') == (best['Entry']['Category'].lower() == 'preproduction')
    has = {e['Disc'] for e in db['ByKey'].get(C.to_key(best['Entry']['Title']), []) if e['Release'] == best['Entry']['Release']}
    out = {}
    for c in cands:
        e = c['Entry']
        if e and '(Disc ' in e['Name'] and e['Disc'] not in has and same(e):
            fit = (-len(tags & disc_parts(e)[1]), -e['Revision'], c['How'] != 'checksum', c['Unit']['Kind'] == 'chd', sort_key(c['Unit']['Path']))
            if e['Disc'] not in out or fit < out[e['Disc']][0]:
                out[e['Disc']] = (fit, c)
    return [c for _, c in out.values()]


def region_hint(name):
    """The region a set's own name gives, in lower case ('usa', 'europe', 'japan'), or ''."""
    for rx, r in SHORT_REGIONS:
        if rx.search(name):
            return r
    return ''


class BadArchive(Exception):
    pass


class Run:
    def __init__(self, a):
        self.a = a
        self.mode = a.mode.lower()
        self.staging = os.path.join(C.WORK_ROOT, f'discs-quick-add-{os.getpid()}' if a.quick_add else 'discs')
        self.report_dir = a.report_dir or C.REPORT_DIR
        self._seven = None

    def seven(self):
        if not self._seven:
            self._seven = C.seven_zip()
            if not self._seven:
                raise RuntimeError('7-Zip (7z) is needed for archives. Install it (p7zip-full or 7zip) and run this again.')
        return self._seven

    def archive_list(self, path):
        """(name, size, crc) of each file in an archive, without unpacking."""
        if path.lower().endswith('.zip'):
            return zip_entries(path)
        out, name, size = [], None, 0
        r = subprocess.run([self.seven(), 'l', '-slt', '-ba', '-p-', path], capture_output=True, text=True, errors='replace')
        if r.returncode > 1 and 'Path = ' not in r.stdout:
            raise BadArchive(C.not_opened(path))
        for line in r.stdout.splitlines():
            m = re.match(r'^Path = (.+)$', line)
            if m:
                name, size = m.group(1), 0
                continue
            m = re.match(r'^Size = (\d+)$', line)
            if m:
                size = int(m.group(1))
                continue
            m = re.match(r'^CRC = (\w+)$', line)
            if m and name:
                out.append((name, size, m.group(1).lower()))
        return out

    def read_db(self, system):
        """The Redump database (plus your extra ones): by CRC:size -> games, by title key -> games."""
        by_crc, by_key, everything = {}, {}, []
        files = []
        f = C.find_dat(system['Dat'])
        if f:
            files.append(f)
        files += C.extra_dat_files(system['Name'])
        for f in files:
            try:
                root = C.parse_dat(f)
            except Exception:
                warn(f'Could not read {leaf(f)}')
                continue
            for g in root.findall('game'):
                name = g.get('name', '')
                m = re.match(r'^[^(]*\(([^)]+)\)', name)
                cat = (g.findtext('category') or '').strip()
                md = re.search(r'\(Disc (\d+)\)', name)
                mr = re.search(r'\(Rev (\d+)\)', name)
                roms = g.findall('rom')
                e = {'Name': name, 'Title': re.sub(r'\s*\(.*$', '', name).strip(), 'Regions': re.split(r',\s*', m.group(1)) if m else [],
                     'Disc': int(md.group(1)) if md else 0, 'Release': re.sub(r'\s*\(Disc \d+\)', '', name),
                     'Category': cat or 'Games', 'Revision': int(mr.group(1)) if mr else 0,
                     'Tracks': sum(1 for r in roms if not re.search(r'\.(cue|gdi)$', r.get('name', ''), I))}
                everything.append(e)
                for rom in roms:
                    if rom.get('crc'):
                        by_crc.setdefault(f"{rom.get('crc').lower()}:{rom.get('size')}", []).append(e)
                by_key.setdefault(C.to_key(e['Title']), []).append(e)
        return {'ByCrc': by_crc, 'ByKey': by_key, 'All': everything}

    @staticmethod
    def only_pbp(unit):
        """True when an archive's only discs are .pbp files."""
        return not any(DISC_MEMBER.search(n) and not re.search(r'\.pbp$', n, I) and s > MIN_DISC for n, s, _ in unit['List'])

    def packed_pbp_problem(self, unit):
        """Why the first .pbp in an archive is not a PlayStation game this tool reads, or '' (its start is read, no more)."""
        name = next(n for n, _, _ in unit['List'] if re.search(r'\.pbp$', n, I))
        try:
            if unit['Path'].lower().endswith('.zip'):
                with zipfile.ZipFile(unit['Path']) as z:
                    with z.open(next(i for i in z.infolist() if i.filename.replace('\\', '/') == name.replace('\\', '/'))) as f:
                        DI.pbp_info(f)
            else:
                p = subprocess.Popen([self.seven(), 'x', unit['Path'], '-so', '-bso0', '-bsp0', '--', name], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                try:
                    DI.pbp_info(p.stdout)
                finally:
                    p.kill()
                    p.stdout.close()
                    p.wait()
        except DI.ImageError as e:
            return str(e)
        except (OSError, StopIteration, zipfile.BadZipFile, NotImplementedError, RuntimeError):
            pass
        return ''

    def gc_info(self, unit):
        """What a GameCube disc says of itself (gc_files.read), also inside an archive; None when it isn't one."""
        if unit['Kind'] != 'archive':
            return GC.look(unit['Path'])
        names = sorted(n for n, s, _ in unit.get('List') or [] if re.search(r'\.(iso|gcm|rvz|wia|gcz|ciso)$', n, I) and s > MIN_DISC)
        return GC.look_in(unit['Path'], names[0], None if unit['Path'].lower().endswith('.zip') else self.seven()) if names else None

    def find_entry(self, db, unit):
        """Which Redump entry a unit is: by track checksums (most matching tracks wins), else by name."""
        if unit['Kind'] == 'archive':
            sums = [f'{c}:{s}' for _, s, c in unit.get('List') or self.archive_list(unit['Path'])]
        elif unit.get('Number'):
            sums = [f'{c}:{s}' for c, s in DI.checksums(unit['Path'], unit['Number'])]
        elif unit['Kind'] in ('chd', 'image'):
            sums = []   # (an .nrg/.mds/.ccd is checked by name: its tracks are only known once converted)
        else:
            sums = [f'{file_crc(f)}:{os.path.getsize(f)}' for f in unit['Files']]
        translated = name_facts(unit)['Translated']   # (its audio tracks can still be the official disc's)
        score = {}
        for s in [] if translated else sums:
            for e in db['ByCrc'].get(s, []):
                score[e['Name']] = score.get(e['Name'], 0) + 1
        if score:
            best = sorted(score, key=lambda n: (-score[n], sort_key(n)))[0]
            return next(e for e in db['All'] if e['Name'] == best), 'checksum'
        if unit.get('Cdi') or translated:
            return None, 'unknown'   # (Redump has no .cdi: one is a remade disc, a translation, a prototype or homebrew)
        if unit.get('Gc'):
            e = GC.entry(unit['Gc'], db['ByCrc'], unit_name(unit))
            if e:
                return e, 'disc ID'
        # by name: same title, then the same region and disc
        base = unit_name(unit)
        cands = db['ByKey'].get(C.to_key(re.sub(r'\s*\(.*$', '', base))) or loose_match(db, re.sub(r'\s*\(.*$', '', base))
        if cands:
            md = re.search(r'\(Disc (\d+)\)', base)
            disc = int(md.group(1)) if md else 0
            hint = region_hint(base)
            fits = lambda e: (', '.join(e['Regions']).lower() in base.lower()) or (hint and hint in [r.lower() for r in e['Regions']])
            if hint and not any(fits(e) for e in cands):
                return None, 'unknown'   # (the set says another region than Redump has: not the release Redump lists)
            pick = sorted(cands, key=lambda e: (bool(C.CD_32X.search(e['Name'])) != bool(re.search(r'32X', base, I)), e['Disc'] != disc and not (disc == 0 and e['Disc'] == 1), not fits(e),
                                                e['Category'].lower() == 'preproduction', sort_key(e['Name'])))[0]
            return pick, 'name'
        return None, 'unknown'

    @staticmethod
    def region_tag(regions):
        """Region shown in a name: none for your first region choice."""
        if not regions or C.region_token(regions, C.O.region_order[0]):
            return ''
        pal = [r for r in regions if C._PAL_RE.match(r)]
        if len(pal) == len(regions):
            return 'Europe' if any(p.lower() == 'europe' for p in pal) else pal[0]
        if any(re.match(r'^(USA|World|Canada)$', r, I) for r in regions):
            return 'USA'
        return ', '.join(regions)

    def system(self, system):
        a = self.a
        out = system['Out']
        C.box(system['Name'])
        C.update_dats()
        db = self.read_db(system)
        if not db['All']:
            warn(f"No database for {system['Name']}")
            return
        roots = [s for s in system['Sources'] if os.path.exists(s)]
        units = get_units(roots)
        packs = {os.path.normcase(p) for p in C.opened_packs()}   # (archives with archives in them: packs.py)
        units = [u for u in units if os.path.normcase(u['Path']) not in packs]
        from .packs import origin   # (out of a pack in the system's folder: as if it lay there)
        at_home = lambda p: any(C.under(origin(p)[0], f) for f in C.acquired_folders(system['Folder'])) if origin(p) else C.just_these() is not None
        say(f'  {len(units)} games found in {C.many(len(roots), "source", sep="")}')
        cands, report = [], []
        loose = {os.path.normcase(f) for f in C.loose_acquired(system['Folder'])} if a.quick_add or C.adding_acquired() else set()
        tick = time.monotonic()
        for i, u in enumerate(units, 1):
            if i % 25 == 0 or time.monotonic() - tick >= 3:
                say(f'  Identifying {i} of {len(units)}...')
                tick = time.monotonic()
            why, u['Cdi'] = '', u['Kind'] == 'cdi'
            if u['Kind'] == 'archive':
                why = C.archive_trouble(u['Path'])
                try:
                    if not why:
                        u['List'] = self.archive_list(u['Path'])
                        if not u['List']:
                            raise BadArchive
                        why, cdis = archive_discs(u['List'])
                        u['Cdi'] = bool(cdis)
                except (BadArchive, zipfile.BadZipFile):
                    why = C.not_opened(u['Path'])
                except Exception:
                    pass
                if why.startswith(C.CANT_OPEN):
                    say(f"  {leaf(u['Path'])}: {why}")
                    RO.look(f"{leaf(u['Path'])}: {why}")
            pbp = u.get('Number') or any(re.search(r'\.pbp$', n, I) for n, _, _ in u.get('List') or []) and self.only_pbp(u)
            if pbp and not why:
                why = u.get('Problem') or ('a PlayStation game (.pbp): read for PlayStation only' if system['Name'] != 'PS1' else '')
                if not why:
                    why = DI.pbp_problem(u['Path']) if u.get('Number') else self.packed_pbp_problem(u)
            if u['Cdi'] and system['Name'] != 'DC':
                why = 'a .cdi image: read for Dreamcast only'
            elif u['Kind'] == 'cdi':
                why = DI.cdi_problem(u['Path'])
            elif u['Kind'] == 'chd' and GC.PACKED.search(u['Path']) and system['Name'] != 'GC':
                why = 'a GameCube or Wii image: read for GameCube only'
            elif system['Name'] == 'GC' and not why:
                u['Gc'] = self.gc_info(u)
                why = '' if u['Gc'] and not u['Gc'].get('Wii') else 'a Wii game, not a GameCube one' if u['Gc'] else 'not a GameCube disc'
            if why:
                report.append({'Join': '', 'Action': 'dropped', 'Reason': why, 'Source': u['Path'],
                               'Output': '', 'NoIntro': '', 'Region': '', 'Entry': ''})
                continue
            try:
                e, how = self.find_entry(db, u)
            except Exception as ex:
                warn(f"  {u['Path']}: {ex}")
                continue
            # (a like name alone could be another version. A .chd has no checksum to compare: its disc says the system, so its exact name will do)
            named = u['Kind'] == 'chd' and e and stem(u['Path']).lower() == e['Name'].lower()
            if how not in ('checksum', 'disc ID') and not named and os.path.normcase(u['Path']) in loose and not at_home(u['Path']):
                say(f"  {leaf(u['Path'])}: not in the game database; to add it anyway, put it in a folder named {system['Folder']}")
                report.append({'Join': '', 'Action': 'dropped', 'Reason': "not in Redump, and not in the system's folder", 'Source': u['Path'],
                               'Output': '', 'NoIntro': '', 'Region': '', 'Entry': ''})
                continue
            facts = name_facts(u)
            cands.append({'Unit': u, 'Entry': e, 'How': how, 'Facts': facts, 'Disc': e['Disc'] if e else facts['Disc']})

        def title_of(c):
            return c['Entry']['Title'] if c['Entry'] else re.sub(r'\s*[\(\[].*$', '', unit_name(c['Unit']))

        def drop(c, why):
            e = c['Entry']
            report.append({'Join': '', 'Action': 'dropped', 'Reason': why, 'Source': c['Unit']['Path'], 'Output': '',
                           'NoIntro': e['Name'] if e else '', 'Region': ', '.join(e['Regions']) if e else '', 'Entry': ''})

        # Unknown discs (not in Redump): kept under a cleaned file name
        groups = {}
        for c in cands:
            k = C.to_key(title_of(c))
            if c['Facts']['Translated'] and not c['Entry'] and k not in db['ByKey']:   # ("Segagaga (T)" with "SGGG - Segagaga")
                k = C.to_key((loose_match(db, title_of(c), whole=True) or [{'Title': title_of(c)}])[0]['Title'])
            if c['Entry'] and C.CD_32X.search(c['Entry']['Name']):
                k += '|32x'
            groups.setdefault(k, []).append(c)
        genres = C.disc_genres(system['Name']) if C.O.drop_categories else {'ByName': {}, 'ByKey': {}}
        kept = []
        for lst in groups.values():
            ok = []
            for c in lst:
                e, title = c['Entry'], title_of(c)
                spare = C.keep_title(title)
                if e and a.only_regions and not spare and C.region_left_out(e['Regions']):
                    drop(c, C.region_left_out(e['Regions']))
                    continue
                if not e and BOOT_DISC.search(c['Unit']['Path']):
                    drop(c, 'not a game (a boot or swap disc for a real console)')
                    continue
                if not e and BIOS_PACK.search(unit_name(c['Unit'])):
                    drop(c, 'not a game (BIOS files)')
                    continue
                if not e and c['Facts']['OtherLanguage']:
                    drop(c, f"translation to {c['Facts']['OtherLanguage']}, not English")
                    continue
                if not e and c['Facts']['Translated'] and a.drop_translations:
                    drop(c, 'translation (--drop-translations)')
                    continue
                if not e and c['Facts']['Homebrew'] and a.drop_homebrew and not spare:
                    drop(c, 'homebrew (--drop-homebrew)')
                    continue
                if not e and c['Facts']['Proto'] and a.drop_prototypes and not spare:
                    drop(c, 'prototype (--drop-prototypes)')
                    continue
                if e and e['Category'].lower() not in ('games', 'educational', 'preproduction'):
                    drop(c, f"not a game ({e['Category']})")
                    continue
                if e and a.drop_unlicensed and not spare and re.search(r'\(Unl\)', e['Name'], I):
                    drop(c, 'unlicensed (--drop-unlicensed)')
                    continue
                if e and e['Category'].lower() == 'preproduction' and a.drop_prototypes and not spare:
                    drop(c, 'prototype (--drop-prototypes)')
                    continue
                if e and e['Category'].lower() == 'educational' and 'Educational' in C.O.drop_categories and not C._not_board_re.search(title):
                    drop(c, 'educational (Redump category)')
                    continue
                why = C.board_reason(genres, [], title)
                if why:
                    drop(c, f'left out ({why})')
                    continue
                ok.append(c)
            if not ok:
                continue
            # an English translation, when the game has no official English version; then released before preproduction,
            # region, revision, checksum-identified, a full disc before a .cdi, the fewest tags, name
            english = any(c['Entry'] and ENGLISH.search(c['Entry']['Name']) for c in ok)
            whole = {c['Facts']['Release'] for c in ok if not c['Entry'] and c['Disc'] in (0, 1)}   # (not a disc 2 on its own)
            rank = lambda c: C.region_index(c['Entry']['Regions']) if c['Entry'] else 99
            first = lambda c: 0 if c['Facts']['Translated'] and not c['Entry'] and not english and c['Facts']['Release'] in whole else 1
            proto = lambda c: c['Entry']['Category'].lower() == 'preproduction' if c['Entry'] else c['Facts']['Proto']
            best = sorted(ok, key=lambda c: (first(c), bool(proto(c)), rank(c), -c['Entry']['Revision'] if c['Entry'] else 0, c['How'] != 'checksum',
                                             c['Unit']['Cdi'], c['Facts']['Tags'] if c['Unit']['Cdi'] else 0, sort_key(c['Unit']['Path'])))[0]
            release_of = lambda c: c['Entry']['Release'].lower() if c['Entry'] else c['Facts']['Release']
            seen_disc = {}
            more = other_discs(db, best, ok)
            for c in more:
                c['Like'] = best['Entry']
            for c in sorted(ok, key=lambda c: (c['How'] != 'checksum', c['Unit']['Kind'] == 'chd', sort_key(c['Unit']['Path']))):
                if bool(c['Entry']) != bool(best['Entry']) or release_of(c) != release_of(best) and not any(c is x for x in more):
                    drop(c, f"other version of {best['Entry']['Name'] if best['Entry'] else leaf(best['Unit']['Path'])}")
                    continue
                d = c['Disc']
                if d in seen_disc:
                    drop(c, f'another copy of {leaf(seen_disc[d])}')
                    continue
                seen_disc[d] = c['Unit']['Path']
                kept.append(c)

        # A top-games run: only the best-rated games are kept (all discs of a game together)
        if C.top_ranks(system['Name']) is not None:
            by_game = {}
            for c in kept:
                by_game.setdefault(C.to_key(title_of(c)), []).append(c)
            picked = C.top_pick(system['Name'], list(by_game.values()),
                                lambda g: [] if C.is_compilation(title_of(g[0])) else [title_of(g[0])],
                                lambda g, why: [drop(c, why) for c in g])
            kept = [c for g in picked for c in g]

        # Names: one zip per game, holding every disc
        for c in kept:
            e = c['Entry']
            if e:
                disc, e = e['Disc'], c.get('Like') or e   # (one zip, named after the disc that was chosen first)
                tags = ['32X'] if C.CD_32X.search(e['Name']) else []
                r = self.region_tag(e['Regions'])
                if r:
                    tags.append(r)
                if e['Category'].lower() == 'preproduction':
                    m = re.search(r'\((Beta|Demo|Sample)', e['Name'], I)
                    tags.append(m.group(1) if m else 'Prototype')
                if e['Revision']:
                    tags.append(f"Rev {e['Revision']}")
                c['Game'] = safe_name(C.format_title(e['Title']) + (' (' + ') ('.join(tags) + ')' if tags else ''))
                c['Base'] = c['Game'] + (f' (Disc {disc})' if disc else '')
            else:
                f = c['Facts']
                tag = ' (Translated)' if f['Translated'] else ' (Prototype)' if f['Proto'] and c['Unit']['Cdi'] else ''
                c['Game'] = safe_name(C.format_title(re.sub(r'\s*[\(\[].*$', '', unit_name(c['Unit']))) + tag)
                c['Base'] = c['Game'] + (f" (Disc {c['Disc']})" if c['Disc'] else '')
        games = {}
        for c in kept:
            games.setdefault(c['Game'].lower(), []).append(c)
        # A zip per game (preferred); a game you only have as .chd (or .cso) stays as it is, one file per disc
        for grp in games.values():
            chd = all(c['Unit']['Kind'] == 'chd' for c in grp)
            for c in grp:
                c['Output'] = os.path.join(out, c['Base'] + ext_of(c['Unit']['Path']).lower()) if chd else os.path.join(out, c['Game'] + '.zip')
        for c in kept:
            e = c['Entry']
            report.append({'Join': '', 'Action': 'kept', 'Reason': f"identified by {c['How']}" if c['How'] in ('name', 'disc ID') else '' if e else 'not in Redump',
                           'Source': c['Unit']['Path'], 'Output': c['Output'], 'NoIntro': e['Name'] if e else '',
                           'Region': ', '.join(e['Regions']) if e else '', 'Entry': ''})
        by_id = sum(c['How'] == 'disc ID' for c in cands)
        say('  Kept {0} games ({1} discs), dropped {2}; identified by checksum {3}, by name {4}, unknown {5}'.format(
            len(games), len(kept), sum(r['Action'] == 'dropped' for r in report), sum(c['How'] == 'checksum' for c in cands),
            sum(c['How'] == 'name' for c in cands), sum(c['How'] == 'unknown' for c in cands)) + (f', by disc ID {by_id}' if by_id else ''))

        C.mkdir(self.report_dir)
        order = lambda r: (sort_key(r['Action']), sort_key(r['Output']), sort_key(r['Source']))
        rows = sorted(report, key=order)
        plan_csv = os.path.join(self.report_dir, f"{system['Name']}.csv")
        C.write_csv(plan_csv, rows, COLUMNS)
        folder_report = os.path.join(out, '_cleanup report.csv')
        if a.delete_left_out and self.mode in ('plan', 'add') and os.path.exists(folder_report):
            self.delete_left_out(out, report, folder_report)
        if self.mode == 'plan':
            say(f'  Preview list: {plan_csv}')
            return
        if self.mode == 'copy' and not kept:
            say(f'  Nothing to copy: no games found for it in the folders you build from, so {out} was not created')
            return
        C.mkdir(out)
        todo = [(grp[0]['Game'], grp) for grp in games.values() if any(not os.path.exists(c['Output']) for c in grp)]
        swaps, off = {}, 0   # the game's name -> (the collection's rows for it, why ours is better)
        if self.mode == 'add' and os.path.exists(folder_report):
            # a game the collection already has in another version (region, revision) is not added again
            have_files, have_keys, had = set(), set(), {}
            key_of = lambda n: C.to_key(re.sub(r'\s*\(.*$', '', n)) + ('|32x' if '(32X)' in n else '')
            for r in C.read_csv(folder_report):
                if r.get('Action', '').startswith('kept') and r.get('Output') and not (a.only_missing and not os.path.exists(os.path.join(out, rel_out(r['Output'], out)))):
                    have_files.add(os.path.normcase(r['Output']))
                    have_keys.add(key_of(stem(r['Output'])))
                    had.setdefault(os.path.normcase(rel_out(r['Output'], out)), set()).add(r.get('NoIntro') or '')
            found = {} if a.only_missing else self.better_ones(out, folder_report, games, db, key_of, loose)
            if a.swap_better:
                swaps = found
            else:
                off = len(found)
            keep_todo = []
            for name, grp in todo:
                if name in swaps:
                    continue
                other = key_of(name) in have_keys and not any(os.path.normcase(c['Output']) in have_files for c in grp)
                if other:
                    outs = {c['Output'] for c in grp}
                    for r in rows:
                        if r['Output'] in outs:
                            r['Action'], r['Reason'] = 'dropped', 'you have another version of this game'
                else:
                    keep_todo.append((name, grp))
            todo = keep_todo + [(grp[0]['Game'], grp) for grp in games.values() if grp[0]['Game'] in swaps]
            # a game's zip with fewer discs than there are now (one turned up later): made again, when its other discs are here too
            for grp in games.values():
                if grp[0]['Game'] in swaps:
                    continue
                was = had.get(os.path.normcase(os.path.relpath(grp[0]['Output'], out)), set())
                now = {c['Entry']['Name'] if c['Entry'] else '' for c in grp}
                if '' in was | now or not was or not now - was or not grp[0]['Output'].lower().endswith('.zip') or not os.path.exists(grp[0]['Output']):
                    continue
                if was < now:
                    say(f"  {grp[0]['Game']}: more of its discs turned up, so its zip is made again with all {len(grp)}")
                    todo.append((grp[0]['Game'], grp))
                else:
                    outs = {(c['Output'], c['Entry']['Name']) for c in grp if c['Entry']['Name'] not in was}
                    for r in rows:
                        if (r['Output'], r['NoIntro']) in outs:
                            r['Action'], r['Reason'] = 'dropped', "its game is in the collection, but the files its other discs came from are gone"
                    warn(f"{grp[0]['Game']}: another disc of it is here ({', '.join(sorted(now - was))}), but not those it was made of. "
                         'Keep all its discs in the folders you build from, or in the folder with games you got, and add again.')
            if not a.only_missing:
                C.write_csv(plan_csv, sorted(rows, key=order), COLUMNS)   # (again, now with what became of each game)
            rows = [r for r in rows if not (r['Action'] == 'dropped' and r['Reason'] == 'you have another version of this game')]
        quick, left = None, [r for r in rows + report if r['Action'] == 'dropped']
        if self.mode == 'add' and (a.quick_add or C.adding_acquired()):
            doing = {name for name, _ in todo}
            own = [grp[0]['Game'] for grp in games.values() if grp[0]['Game'] not in doing]
            quick = own
        if self.mode == 'add':
            say(f'  Adding {len(todo) - len(swaps)} not in the folder yet' + (f', and swapping in {C.many(len(swaps), "better version")}' if swaps else ''))
            if off:
                say(f'  A better version of {C.many(off, "game")} you have was found, but not swapped in (that is turned off)')
        # several games at a time, biggest first (each unpacks to its own folder and zips on its own: the zips are the
        # same as one at a time), as many as fit in the space budget (see run_in_space)
        sizes = {name: self.space_of(grp) for name, grp in todo}
        todo.sort(key=lambda t: -sizes[t[0]])
        started = [0]
        lock = threading.Lock()
        # (a better version is made in a folder of its own first; the old one is moved away once it is finished)
        made_in = SW.new_folder(out) if swaps else ''
        place = lambda name, f: os.path.join(made_in, leaf(f)) if name in swaps else f
        gone, moved_to = {}, ''

        def build(item):
            name, grp = item
            with lock:
                started[0] += 1
                say(f'  [{started[0]}/{len(todo)}] {name}')
            discs = sorted(grp, key=lambda c: c['Disc'])
            try:
                if re.search(r'\.(chd|cso|rvz|wia|gcz|ciso)$', discs[0]['Output'], I):
                    for c in discs:
                        f = place(name, c['Output'])
                        if not os.path.exists(f):
                            SL.copy(c['Unit']['Path'], f + '.part')
                            os.replace(f + '.part', f)
                    if len(discs) > 1:
                        with open(place(name, os.path.join(out, f'{name}.m3u')), 'w', encoding='utf-8', newline='') as f:
                            f.write(''.join(leaf(c['Output']) + os.linesep for c in discs))
                else:
                    self.game_zip(place(name, discs[0]['Output']), discs)
            except Exception as ex:
                return name, discs, ex
            return name, discs, None

        for name, discs, ex in run_in_space(build, todo, [sizes[n] for n, _ in todo], C.workers(), self.space_budget()):
            if name in swaps and not ex:
                old, why = swaps[name]
                rels = list(dict.fromkeys(rel_out(r['Output'], out) for r in old))
                game = re.sub(r'\s*\(Disc \d+\)', '', stem(rels[0]))
                new = list(dict.fromkeys(c['Output'] for c in discs)) + ([os.path.join(out, name + '.m3u')] if os.path.exists(place(name, name + '.m3u')) else [])
                try:
                    moved_to = SW.exchange(out, rels + [game + '.m3u'], [(place(name, f), f) for f in new])
                except OSError as e:
                    ex = e
                else:
                    SW.move_art(out, game, name)
                    say(f'  Swapped in {name}: {why}' + (f' (was {game})' if game.lower() != name.lower() else ''))
                    RO.note('swap', System=os.path.basename(out), Old=rels[0], New=(new + [name])[0])
                    gone.update({(r['Source'], r['Output']): f'replaced by {name}: {why}' for r in old})
            if ex and name in swaps:
                warn(f'{name}: the better version could not be put in, so the old one stays ({ex})')
            elif ex:
                warn(f'  {name}: {ex}')
            if ex:
                outs = {c['Output'] for c in discs}
                for r in rows:
                    if r['Output'] in outs:
                        r['Action'], r['Reason'] = 'failed', str(ex)
        if quick is not None:
            bad = {os.path.normcase(r['Output']) for r in rows if r['Action'] == 'failed'}
            broken = {name for name, grp in todo if any(os.path.normcase(c['Output']) in bad for c in grp)}
            items = [('cant', 'could not be made', '') if name in broken else ('swapped' if name in swaps else 'added', '', '') for name, _ in todo] + [('had', '', '')] * len(quick)
            seen = set()
            for r in left:
                if id(r) not in seen:
                    seen.add(id(r))
                    items.append(TL.judge(r['Reason']) + (stem(r['NoIntro'] or leaf(r['Source'])) if TL.DISC.search(r['NoIntro'] or r['Source']) else '',))
            TL.tell(system['Name'], items, quick)
        if swaps:
            SW.tidy()
            if gone:
                say(f'  The old versions are in {moved_to}')
        if self.mode == 'add' and os.path.exists(folder_report):
            before = C.read_csv(folder_report)
            # (a file under a name that is taken already was not added: the row of the one that is there stays)
            built = {name for name, _ in todo}
            idle = {c['Output'] for grp in games.values() if grp[0]['Game'] not in built for c in grp}
            theirs = {}
            for r in before:
                if r.get('Action', '').startswith('kept') and r.get('Output'):
                    theirs.setdefault(rel_out(r['Output'], out).lower(), set()).add(r.get('Source'))
            rows = [r for r in rows if not (r['Output'] in idle and theirs.get(rel_out(r['Output'], out).lower())
                                            and r['Source'] not in theirs[rel_out(r['Output'], out).lower()])
                    and not (r['Action'] == 'failed' and any(c['Output'] == r['Output'] for n in swaps for c in games[n.lower()]))]
            before = [dict(r, Action='dropped', Reason=gone[(r['Source'], r['Output'])], Output='') if (r.get('Source'), r.get('Output')) in gone else r for r in before]
            srcs = {r['Source'] for r in rows}
            old = [{k: r.get(k, '') for k in COLUMNS} for r in before if r.get('Source') not in srcs]
            rows = sorted(old + rows, key=order)
        C.write_csv(folder_report, rows, COLUMNS)

    def better_ones(self, out, folder_report, games, db, key_of, loose):
        """Acquired games that are a better version of one in the collection: {the game's name: (the collection's rows for it, why)}."""
        by_name = {e['Name']: e for e in db['All']}
        proto = lambda e: e['Category'].lower() == 'preproduction'
        have = {}
        for r in C.read_csv(folder_report):
            if r.get('Action') == 'kept' and r.get('Output') and os.path.isfile(os.path.join(out, rel_out(r['Output'], out))):
                game = re.sub(r'\s*\(Disc \d+\)', '', stem(r['Output']))
                have.setdefault(key_of(game), {}).setdefault(game.lower(), []).append(r)
        found = {}
        for grp in games.values():
            name = grp[0]['Game']
            mine = all(os.path.normcase(c['Unit']['Path']) in loose or any(C.under(c['Unit']['Path'], f) for f in C.acquired_folders(leaf(out))) for c in grp)
            old = have.get(key_of(name), {})
            if not mine or len(old) != 1:   # (several games of that title: can't be told which one it would replace)
                continue
            rows = next(iter(old.values()))
            taken = {rel_out(r['Output'], out).lower() for r in rows}
            if any(os.path.exists(c['Output']) and rel_out(c['Output'], out).lower() not in taken for c in grp):
                continue
            why = SW.why_better_disc(grp, rows, by_name, proto)
            if why:
                found[name] = rows, why
        return found

    def delete_left_out(self, out, report, folder_report):
        """--delete-left-out: deletes the games in the folder that this run's rules leave out (with --mode plan, lists them)."""
        gone, _ = left_out_now(out, report)
        for old, now in gone:
            rel = rel_out(old['Output'], out)
            if self.mode == 'add':
                base = os.path.splitext(rel)[0]
                game = re.sub(r'\s*\(Disc \d+\)', '', base)
                for f in dict.fromkeys([rel, game + '.m3u', os.path.join('Cover Art', base + '.png'), os.path.join('Cover Art', game + '.png')]):
                    if os.path.isfile(os.path.join(out, f)):
                        RW.remove(os.path.join(out, f))
            say(f"  {'Deleted' if self.mode == 'add' else 'Would delete'} {rel} ({now['Reason']})")
        say(f"  --delete-left-out: {C.many(len(gone), 'disc', sep='')} {'deleted' if self.mode == 'add' else 'would be deleted' + RW.size_note([os.path.join(out, rel_out(o['Output'], out)) for o, _ in gone])}")
        if self.mode == 'add' and gone:
            deleted = {(old['Source'], old['Output']): now for old, now in gone}
            rows = [dict(deleted[(r.get('Source'), r.get('Output'))], Source=r['Source'], Output='') if (r.get('Source'), r.get('Output')) in deleted
                    else r for r in C.read_csv(folder_report)]
            C.write_csv(folder_report, [{k: r.get(k, '') for k in COLUMNS} for r in rows], COLUMNS)

    def disc_files(self, c, dest, work, links=None):
        """Puts a unit's discs in dest, named after the game (descriptors rewritten to match). Returns the files to load:
        one per disc (an archive can hold several, e.g. DISK1.nrg ... DISK4.nrg). With links (a dict), files used as
        they are (tracks, plain images) are not copied: links[name] = where they are, for the zip to read them there."""
        unit = c['Unit']
        units = [unit]
        if unit['Kind'] == 'archive':
            x = os.path.join(work, 'x' + uuid.uuid4().hex[:6])
            if unit['Path'].lower().endswith('.zip') and not C.seven_zip():
                SL.unzip(unit['Path'], x, c['Base'])
            elif not SL.unpack(self.seven(), unit['Path'], x, name=c['Base']):
                raise RuntimeError(f"7-Zip could not unpack {leaf(unit['Path'])}")
            inner = [u for u in get_units([x], quiet=True) if u['Kind'] != 'archive']
            bad = next((u['Problem'] for u in inner if u.get('Problem')), '')
            inner = [u for u in inner if not u.get('Problem')]
            if any(not u.get('Number') for u in inner):   # (a .pbp beside the same disc's own image)
                inner = [u for u in inner if not u.get('Number')]
            inner = [u for u in inner if u['Kind'] in ('set', 'image')] or [u for u in inner if u['Kind'] != 'cdi'] or inner
            if not inner:
                raise RuntimeError(f"{leaf(unit['Path'])}: {bad or 'no disc image inside'}")
            units = sorted(inner, key=lambda u: [int(p) if p.isdigit() else p.lower() for p in re.split(r'(\d+)', u['Path'])])
        if len(units) == 1:
            return [self.one_disc(units[0], c['Base'], dest, links)]
        return [self.one_disc(u, f"{c['Game']} (Disc {i})", dest, links) for i, u in enumerate(units, 1)]

    def one_disc(self, unit, base, dest, links=None):
        """One disc's files into dest as base.<ext> (a .cue/.gdi set's tracks renamed, an .nrg/.mds/.ccd/.pbp converted).
        With links, the tracks and plain images stay where they are (see disc_files)."""
        def put(src, name):
            if links is None:
                SL.copy(src, os.path.join(dest, name))
            else:
                links[name] = src
        if unit['Kind'] == 'image':
            return DI.convert(unit['Path'], dest, base, say, unit.get('Number', 1))
        first = unit['Files'][0]
        if unit['Kind'] == 'cdi':
            why = DI.cdi_problem(first)
            if why:
                raise RuntimeError(f'{leaf(first)}: {why}')
        if unit['Kind'] != 'set':
            name = base + ext_of(first).lower()
            put(first, name)
            return name
        tracks = unit['Files'][1:]
        mapping = {}
        for t, f in enumerate(tracks, 1):
            new = base + ext_of(f) if len(tracks) == 1 else f"{base} (Track {t:02d}){ext_of(f)}"
            mapping[leaf(f)] = new
            put(f, new)
        with open(first, encoding='utf-8-sig', errors='surrogateescape', newline='') as f:
            text = f.read()
        gdi = first.lower().endswith('.gdi')
        for old, new in mapping.items():
            lead = r'(^\s*\d+\s+\d+\s+\d+\s+\d+\s+)' if gdi else r'(^\s*FILE\s+)'
            pat = lead + '(?:"' + re.escape(old) + '"|' + re.escape(old) + r')(?=\s)'
            text = re.sub(pat, lambda m, new=new: m.group(1) + '"' + new + '"', text, flags=re.M | (0 if gdi else I))
        name = base + ext_of(first).lower()
        with open(os.path.join(dest, name), 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(text)
        return name

    def space_of(self, grp):
        """About how much temporary space building one game takes: an archive's contents once (unpacked; the zip
        reads the tracks there), a disc image converted (.nrg, .mds, .ccd) once; loose tracks and a .chd/.cso none, as
        they are read where they are."""
        total = 0
        for c in grp:
            u = c['Unit']
            try:
                if u['Kind'] == 'archive':
                    listed = sum(s for _, s, _ in u.get('List') or self.archive_list(u['Path']))
                    total += listed or 2 * os.path.getsize(u['Path'])
                elif u['Kind'] == 'image':
                    total += DI.disc_size(u['Path'], u.get('Number', 1))
            except (OSError, DI.ImageError):
                pass
        return total

    def space_budget(self):
        """Temporary space the games being built may take together: 16 GB, or half the free space if less."""
        where = self.staging
        while where and not os.path.isdir(where):
            where = os.path.dirname(where)
        try:
            free = shutil.disk_usage(where or '.').free
        except OSError:
            free = SPACE_BUDGET * 2
        return max(1, min(SPACE_BUDGET, free // 2))

    def game_zip(self, zip_path, discs):
        """One zip with all of a game's discs (and an .m3u when there are several), checked before it is kept."""
        work = os.path.join(self.staging, uuid.uuid4().hex[:8])
        pack = os.path.join(work, 'pack')
        C.mkdir(pack)
        try:
            # tracks are zipped from where they are, under their new names: no copy of the whole disc first
            links = {}
            load = [n for c in discs for n in self.disc_files(c, pack, work, links)]
            if len(load) > 1:
                with open(os.path.join(pack, stem(zip_path) + '.m3u'), 'w', encoding='utf-8', newline='') as f:
                    f.write(''.join(n + os.linesep for n in load))
            files = dict(links)
            files.update({n: os.path.join(pack, n) for n in os.listdir(pack)})
            part = zip_path + '.part'
            if os.path.exists(part):
                os.remove(part)
            with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED, compresslevel=C.disc_zip_level()) as z:
                SL.zip_files(z, files, stem(zip_path))
            with zipfile.ZipFile(part) as z:
                if SL.bad_in(z, stem(zip_path)) is not None:
                    raise RuntimeError('the new zip failed its test')
            os.replace(part, zip_path)
        except Exception:
            if os.path.exists(zip_path + '.part'):
                os.remove(zip_path + '.part')
            raise
        finally:
            shutil.rmtree(work, ignore_errors=True)


SPACE_BUDGET = 16 * 1024 ** 3


def run_in_space(fn, items, sizes, n, budget):
    """fn on each item, up to n at once, starting the next one that fits while the ones running take less than
    budget together (one too big for it runs on its own). Results in the items' order."""
    if n <= 1 or len(items) < 2:
        return [fn(x) for x in items]
    import concurrent.futures as cf
    results, running, used = {}, {}, 0
    waiting = list(range(len(items)))
    with cf.ThreadPoolExecutor(n) as pool:
        while waiting or running:
            while waiting and len(running) < n:
                i = next((i for i in waiting if used + sizes[i] <= budget), None)
                if i is None:
                    if running:
                        break
                    i = waiting[0]
                waiting.remove(i)
                used += sizes[i]
                running[pool.submit(fn, items[i])] = i
            done, _ = cf.wait(running, return_when=cf.FIRST_COMPLETED)
            for f in done:
                i = running.pop(f)
                used -= sizes[i]
                results[i] = f.result()
    return [results[i] for i in range(len(items))]


def add_parser(sub):
    p = sub.add_parser('clean-discs', help='Build a curated folder per disc system: PS1, PS2, PSP, SAT, DC, PCECD, SCD, 3DO, NGCD, GC (dry run by default).',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--mode', default='plan', type=str.lower, choices=['plan', 'copy', 'add'])
    p.add_argument('--only', action='append', default=[], help='PS1, PS2, PSP, SAT, DC, PCECD, SCD, 3DO, NGCD and/or GC (default all).')
    p.add_argument('--source', action='append', default=[], help='Another folder to read, this run only (with --only and one system).')
    p.add_argument('--acquired-path', action='append', help='The folder(s) where you put games you got: repeat it, or separate several with ; (remembered).')
    p.add_argument('--quick-add', action='store_true', help='With --mode add: read only the folder with games you got.')
    p.add_argument('--swap-better', action='store_true', help='With --mode add: a game you got that is a better version of one in the collection takes its place; the old file is moved to "<collection> replaced".')
    p.add_argument('--fast-zip', action='store_true', help='Zip discs faster (level 1 instead of 5): builds about 15%% quicker, zips about 13%% bigger. The window\'s Settings tab remembers this; ROM_FAST_DISC_ZIP=1 does the same.')
    p.add_argument('--delete-left-out', action='store_true', help='With --mode add: also delete games in the collection that the rules now leave out. '
                   'With --mode plan: list them.')
    p.add_argument('--drop-translations', action='store_true', help='Leave out fan translations.')
    p.add_argument('--drop-prototypes', action='store_true', help='Leave out preproduction discs.')
    p.add_argument('--drop-unlicensed', action='store_true', help='Leave out unlicensed discs.')
    p.add_argument('--drop-homebrew', action='store_true', help='Leave out discs whose name says homebrew: (Homebrew), (Indie), (Aftermarket), (PD).')
    p.add_argument('--no-zip', action='store_true', help=argparse.SUPPRESS)
    C.add_only_regions_arg(p)
    p.add_argument('--only-missing', action='store_true', help=argparse.SUPPRESS)   # accepted like clean-roms; always so for discs
    C.add_keep_args(p)
    C.add_region_args(p)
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
    if getattr(a, 'fast_zip', False):
        C.FAST_DISC_ZIP = True
    if a.mode.lower() != 'plan' and not a.quick_add:
        from . import fastzip
        fastzip.offer()
    r = Run(a)
    systems = [dict(s) for s in SYSTEMS]
    only = [x.upper() for x in C.split_list(a.only)]
    for s in systems:
        s['Out'] = os.path.join(C.CURATED_ROOT, s['Folder'])
        s['Sources'] = list(s['Sources']) + C.acquired_folders(s['Folder']) + ([] if a.quick_add or only and s['Name'] not in only else C.extra_sources(s['Name']))
    if only:
        systems = [s for s in systems if s['Name'] in only]
    if not systems:
        raise SystemExit('--only: use PS1, PS2, PSP, SAT, DC, PCECD, SCD, 3DO, NGCD and/or GC')
    if a.source:
        if len(systems) != 1:
            raise SystemExit('--source needs --only with one system')
        for src in a.source:
            if not os.path.exists(src):
                raise SystemExit(f'--source not found: {src}')
        systems[0]['Sources'] += a.source
    if a.delete_left_out and a.quick_add:
        raise SystemExit('--delete-left-out reads all the folders you build from, so it cannot go with --quick-add')
    if a.quick_add:
        if r.mode != 'add':
            raise SystemExit('--quick-add needs --mode add')
        for s in systems:
            s['Sources'] = C.acquired_folders(s['Folder']) + C.loose_acquired(s['Folder']) + a.source
    elif C.adding_acquired():
        for s in systems:
            s['Sources'] += C.loose_acquired(s['Folder'])
    if r.mode == 'copy':
        for s in systems:
            if os.path.exists(s['Out']):
                raise SystemExit(f"{s['Out']} already exists. Remove it first, or use --mode add.")
    if r.mode == 'add':
        systems = [s for s in systems if os.path.exists(os.path.join(s['Out'], '_cleanup report.csv'))]
    for s in systems:
        r.system(s)
    if r.mode != 'plan' and os.path.isdir(r.staging):
        shutil.rmtree(r.staging, ignore_errors=True)
    return 0
