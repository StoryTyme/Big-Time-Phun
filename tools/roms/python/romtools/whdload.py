"""Amiga games as WHDLoad archives (.lha): one file per game, ready to start from a hard disk, without floppies to swap.

The database is libretro's list of the WHDLoad packs (names, regions and checksums), turned into the form the other databases have. The packs
are renewed all the time, so a game whose checksum isn't in the list is told by its file name, which follows one pattern:
Turrican2_v1.4_AGA_0123.lha is the game, the version of its installer, what it is for (AGA, CD32, NTSC, De...) and a number."""

import os
import re
from xml.sax.saxutils import quoteattr

URL = 'https://raw.githubusercontent.com/libretro/libretro-database/master/dat/Commodore%20-%20Amiga.dat'
DAT = 'Commodore - Amiga (WHDLoad)'
I = re.I
_GAME = re.compile(r'^game \(\s*\n\s*name "((?:[^"\\]|\\.)*)"\s*\n\s*rom \( name "([^"]*)" size (\d+) crc (\w+)(?: md5 \w+)?(?: sha1 (\w+))? *\)', re.M)
_FILE = re.compile(r'^(.+?)_v(\d+)[\d.]*(?:[a-z]|-[A-Z])?((?:_[^_]+)*)\.lha$', I)
# two makers' games of one name are two games; every other tag (AGA, CD32, Low Mem, Demo...) is an edition of one game
MAKERS = re.compile(r'\((Konami|Mindscape|Mirrorsoft|Infogrames|Psygnosis|Ocean|Kaiko|Acid|Cinemaware|Activision|Sega|Palace|Kingsoft|Oracle|Nomad|Paradox|'
                    r'Core|Scoopex|Crysys|Infacto|Defcom|Ratsoft|RMJ|Team 17|MicroValue)\)', I)
# the edition to have: the plain one, which every Amiga and handheld runs; then AGA (Amiga 1200), and those for a CD drive, less memory...
_LANGUAGES = re.compile(r'^(?:[A-Z][a-z](?:-[A-Z][a-z]+)?[,+]?)+$')
_TAGS = re.compile(r'\(([^)]*)\)')


def is_lha(start):
    """Whether a file's first bytes are those of an .lha archive."""
    return len(start) > 20 and re.match(rb'-l[hz][0-9sdx]-', start[2:7]) is not None


def is_floppy(start, size):
    """Whether a file is the image of an Amiga floppy disk, whatever it is called: by how it begins, or by its size (880 KB, or 1.76 MB)."""
    return start[:3] == b'DOS' or start[:4] in (b'CAPS', b'DMS!', b'UAE-') or size in (901120, 1802240)


def file_key(name):
    """((the game, what it is for), the main version of its installer) of a WHDLoad file name; None for other names."""
    m = _FILE.match(name)
    if not m:
        return None
    return (m[1].lower(), tuple(sorted(t.lower() for t in m[3].split('_') if t and not re.match(r'^\d{4}(&\d{4})*$', t)))), int(m[2])


def edition(name):
    """How far a game's name is from its plain edition: 0 for that; lower is better."""
    n = 0
    for t in _TAGS.findall(name)[1:]:
        if _LANGUAGES.match(t) or MAKERS.match(f'({t})'):
            continue
        n += 10 if t == 'AGA' else 30 if t in ('CD32', 'CDTV', 'CD') else 40
    return min(n, 190)


def convert(text):
    """libretro's list as an XML database: the editions of a game are clones of its plainest one."""
    games, groups = [], {}
    for name, file, size, crc, sha1 in _GAME.findall(text):
        if not file.lower().endswith('.lha'):   # (a few .lzx: no emulator reads them)
            continue
        name = re.sub(r' 9(Europe\))', r' (\1', name.replace('\\"', "'"))
        games.append((name, file, size, crc, sha1))
        maker = MAKERS.search(name)
        groups.setdefault((re.sub(r'\s*\(.*$', '', name).lower(), maker[1].lower() if maker else ''), []).append(name)
    parent = {n: min(ns, key=lambda n: (edition(n), len(n), n)) for ns in groups.values() for n in ns}
    out = ['<?xml version="1.0"?>', '<datafile>', '\t<header>', f'\t\t<name>{DAT}</name>',
           '\t\t<homepage>https://github.com/libretro/libretro-database</homepage>', '\t</header>']
    seen = {}
    for name, file, size, crc, sha1 in games:
        seen[name] = seen.get(name, 0) + 1
        own = name if seen[name] == 1 else f'{name} (Alt {seen[name] - 1})'
        of = '' if parent[name] == own else f' cloneof={quoteattr(parent[name])}'
        out += [f'\t<game name={quoteattr(own)}{of}>', f'\t\t<rom name={quoteattr(file)} size="{size}" crc="{crc.lower()}"' + (f' sha1="{sha1}"' if sha1 else '') + '/>', '\t</game>']
    return len(games), '\n'.join(out + ['</datafile>', ''])


def by_file(db, name):
    """The database's game for a WHDLoad file name whose checksum it doesn't know: (the entry or None, another edition of it or None)."""
    k = file_key(os.path.basename(name))
    if not k:
        return None, None
    if 'ByFile' not in db:
        db['ByFile'], db['BySlug'] = {}, {}
        for file, entry in db['Files']:
            x = file_key(file)
            if x:
                db['ByFile'].setdefault(x[0], []).append((x[1], entry))
                db['BySlug'].setdefault(x[0][0], entry)
    same = db['ByFile'].get(k[0], [])
    best = min(same, key=lambda x: (x[0] != k[1], edition(x[1]['Name'])), default=None)
    return best[1] if best else None, db['BySlug'].get(k[0][0])
