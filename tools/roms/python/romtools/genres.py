"""One list of genres for every system, to filter the lists of games by and to pull by.

The sources name them each their own way: libretro's genre lists ("Shoot'em Up"), the LaunchBox ratings ("Shooter", several per
game) and the arcade list ("Shooter / Flying Vertical"). Nothing here is downloaded, and the rules (what a build leaves out) don't
use it: they have their own, common.board_reason."""

import os
import re

from . import common as C

UNKNOWN, OTHER, HACKS = 'Unknown', 'Other', 'Hacks'   # (a fan hack has its game's genres as well)
GENRES = ['Action', 'Adventure', "Beat 'em up", 'Board and card', 'Educational', 'Fighting', HACKS, 'Horror', 'Music', 'Party', 'Pinball', 'Platform', 'Puzzle',
          'Quiz', 'Racing', 'Role-playing', 'Shooter', 'Simulation', 'Sports', 'Strategy', 'Visual novel', OTHER, UNKNOWN]
_NAMES = {   # what the sources say, in letters only -> ours
    'Action': 'action stealth sandbox casualgame',
    "Beat 'em up": 'beatemup',
    'Board and card': 'board boardgame card casino gambling',
    'Educational': 'education',
    HACKS: 'hack romhack',
    'Music': 'musicdancing',
    'Puzzle': 'thinking',
    'Role-playing': 'roleplayingrpg mmo',
    'Shooter': 'shootemup lightgunshooter',
    'Simulation': 'lifesimulation constructionandmanagementsimulation flightsimulator vehiclesimulation',
    'Sports': 'huntingandfishing sportswithanimals',
    OTHER: 'various adult demo compilation',
}
# the arcade list, by how its genres begin
_ARCADE = [(r'Fighter / Versus', ['Fighting']), (r'Fighter\b', ["Beat 'em up"]), (r'Platform / Fighter', ['Platform', "Beat 'em up"]), (r'Platform / Shooter', ['Platform', 'Shooter']),
           (r'(Platform|Climbing)\b', ['Platform']), (r'Maze / Shooter|Shooter / Gun', ['Action', 'Shooter']), (r'Shooter\b', ['Shooter']), (r'(Maze|Ball & Paddle)\b', ['Action']),
           (r'Driving\b', ['Racing']), (r'(Tabletop|Casino|Slot Machine|Medal Game)\b', ['Board and card']), (r'Sports / Cards', ['Board and card']), (r'Sports\b', ['Sports']),
           (r'Puzzle\b', ['Puzzle']), (r'Quiz\b', ['Quiz']), (r'Music Game\b', ['Music']),
           (r'(MultiGame|Multiplay|Misc\.?|Arcade|Electromechanical|Whac-A-Mole|System|Utilities)(?=$| [/*])', [OTHER])]


def _letters(s):
    return re.sub(r'[^a-z]', '', s.lower())


_by_name = {}
for _g in GENRES:
    _by_name[_letters(_g)] = [_g]
for _g, _words in _NAMES.items():
    for _w in _words.split():
        _by_name.setdefault(_w, []).append(_g)


def standard(raw):
    """Our genres for what a source says ('Action, Role-Playing', 'Shooter / Gun'), in our order; [] for nothing it can tell."""
    raw = raw or ''
    out = next((ours for pat, ours in _ARCADE if re.match(pat, raw)), None) if ' / ' in raw else None
    if out is None:
        out = [g for x in raw.split(',') for g in _by_name.get(_letters(x), [])]
        if not out:
            out = next((ours for pat, ours in _ARCADE if re.match(pat, raw)), [])
    out = [g for g in GENRES if g in out and g != UNKNOWN]
    return [g for g in out if g != OTHER] or out   # (a compilation of puzzle games is a puzzle game)


def text(genres):
    return ', '.join(genres) or UNKNOWN


def with_hack(shown, kind):
    """A list's Genre field, with Hacks in it for a game of the type Hack."""
    return text([g for g in GENRES if g == HACKS or g in standard(shown) and g not in (OTHER, UNKNOWN)]) if kind == 'Hack' else shown


def split(shown):
    """A list's Genre field, also of a list written by an older version."""
    return standard(shown) or [UNKNOWN]


def wanted(values):
    """--genre's values ('puzzle', 'Role-playing,Racing') as our names; stops on one it doesn't know."""
    out = []
    for x in (x.strip() for v in values for x in v.split(',')):
        if not x:
            continue
        g = _by_name.get(_letters(x))
        if not g:
            raise SystemExit(f"No genre '{x}'. There are: {', '.join(GENRES)}.")
        out += g
    return [g for g in GENRES if g in out]


_ratings = {}


def _platforms():
    """The LaunchBox ratings, read once."""
    from . import top_games as T
    path = T.ratings_file()
    if path not in _ratings:
        try:
            _ratings[path] = T.read_launchbox(path)['Platforms'] if path else {}
        except (OSError, ValueError, IndexError):
            _ratings[path] = {}
    return _ratings[path]


def _list_file(name, folder):
    return next((p for p in (os.path.join(C.O.dat_dir, folder, name), os.path.join(C.SEED_DIR, folder, name)) if os.path.exists(p)), None)


def _key(title):
    return C.to_key(re.sub(r'\s*[\(\[].*$', '', title or ''))


class Lookup:
    """The genres of one system's games."""
    def __init__(self, sys_):
        from . import find_missing as F
        from . import top_games as T
        self.sys, self.by_name, self.lists, self.ratings = sys_, {}, {}, {}
        for f in next((s['Genres'] for s in F.SYSTEMS if s['Name'] == sys_), []):
            path = _list_file(f + '.dat', 'genre')
            if not path:
                continue
            with open(path, encoding='utf-8', errors='replace') as fh:
                for name, g in re.findall(r'comment "((?:[^"\\]|\\.)*)"\s*\r?\n\s*genre "([^"]*)"', fh.read()):
                    self.by_name[name.lower()] = g
                    self.lists.setdefault(_key(name), g)
        if sys_ == 'ARCADE':
            path = _list_file('catver.ini', 'arcade')
            if path:
                from .clean_arcade import read_catver
                self.by_name = {k.lower(): v for k, v in read_catver(path).items()}
        rated = _platforms()
        for names in (lambda e: [e[0]], lambda e: e[3]):   # (its own name first: another game may have it as another name)
            for p in T.SOURCES[sys_][0] if sys_ in T.SOURCES else []:
                for e in rated.get(p, []):
                    for n in names(e) if e[5] else []:
                        self.ratings.setdefault(_key(n), e[5])
        self.ratings.pop('', None)
        self.lists.pop('', None)

    def of(self, name, title='', said=''):
        """name: its database name (or arcade set); title: how it is shown; said: a genre that came with it."""
        keys = [k for k in dict.fromkeys((_key(name), _key(title))) if k]
        listed = said if said not in ('', 'Hack', HACKS, 'BIOS', 'Samples', UNKNOWN) else ''
        listed = listed or self.by_name.get((name or '').lower()) or next((self.lists[k] for k in keys if k in self.lists), '')
        out = standard(listed)
        if self.sys != 'ARCADE' or not out:   # (the arcade list is the better one there)
            out = out + standard(', '.join(next((self.ratings[k] for k in keys if k in self.ratings), [])))
        out = [g for g in GENRES if g in out]
        return [g for g in out if g != OTHER] or out or [UNKNOWN]


_lookups = {}


def of_system(sys_):
    key = (sys_, C.O.dat_dir)
    if key not in _lookups:
        _lookups[key] = Lookup(sys_)
    return _lookups[key]


def of_folder(folder):
    """The lookup of a system's folder ('Game Boy', 'Arcade'), or None."""
    from .update import ARC, CART, DISC
    name = next((s for m in (CART, DISC, ARC) for s, f in m.items() if os.path.basename(f).lower() == folder.lower()), None)
    return of_system(name) if name else None


def add_to(rows, folder=None):
    """Gives each row of a game list its Genre. folder: their system's, when the rows don't say (System)."""
    for r in rows:
        look = of_folder(folder or r['System'])
        leaf = re.split(r'[\\/]', r['Name'] or '')[-1]
        leaf = os.path.splitext(leaf)[0] if re.search(r'\.\w{1,4}$', leaf) else leaf
        r['Genre'] = with_hack(text(look.of(leaf, r['Game'], r.get('Genre') or '')) if look else UNKNOWN, r.get('Kind') or r.get('Type'))
    return rows
