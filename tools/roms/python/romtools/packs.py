"""Packs among the games you got: an archive with archives in it, with games of several systems, or with several disc games.

When games are added, such a pack is unpacked in the work folder (archives in archives too), and what is in it is looked at like any game
outside a system's folder: added when the databases know it, and only then (disc games out of a pack in their system's folder as any disc there). The pack itself stays as it is, and the work folder is emptied
at the end. What was found in it is noted (reports/packs), so that the next time it is only unpacked again when there is something to add
it to, and so that cold storage knows which games came out of it."""
import atexit
import hashlib
import json
import os
import re
import shutil

from . import common as C
from . import rollup as RO
from . import slow as SL
from .common import I, say

ARCHIVE = re.compile(r'\.(zip|7z|rar)$', I)
DEEPEST = 4
ROOM = 1 << 30   # kept free on the drive of the work folder
FORMAT = 1
_notes = {}


def _home():
    return os.path.join(C.REPORT_DIR, 'packs')


def _ident(pack):
    return hashlib.md5(os.path.normcase(os.path.abspath(pack)).encode('utf-8', 'surrogatepass')).hexdigest()[:10]


def _root():
    return os.path.join(C.WORK_ROOT, 'packs')


def _stamp(pack):
    """Size and date of the archive, each part of it."""
    out = []
    for n, p in sorted(C.archive_parts(pack).items()):
        s = os.stat(p)
        out.append([n, s.st_size, s.st_mtime_ns])
    return out


def _key():
    """The databases: with others, a file nobody knew may be a game."""
    some = [(os.path.basename(p), os.path.getsize(p)) for d in (C.O.dat_dir, getattr(C, 'SEED_DIR', '')) if d and os.path.isdir(d) for p in C._walk_files(d, r'\.(dat|xml)$')]
    return hashlib.md5(json.dumps([FORMAT, sorted(some)]).encode('utf-8')).hexdigest()


def _read(path):
    try:
        with open(path, encoding='utf-8', errors='surrogatepass') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path, d):
    C.mkdir(os.path.dirname(path))
    with open(path + '.part', 'w', encoding='utf-8', errors='surrogatepass') as f:
        json.dump(d, f)
    os.replace(path + '.part', path)


def notes():
    """{ident: what is noted of a pack}, read once a run."""
    if not _notes.get(C.REPORT_DIR):
        got = {}
        if os.path.isdir(_home()):
            for n in os.listdir(_home()):
                m = re.match(r'^(\w{10})\.json$', n)
                d = _read(os.path.join(_home(), n)) if m else None
                if d and d.get('Pack') and isinstance(d.get('Files'), dict) and isinstance(d.get('Own'), dict):
                    got[m.group(1)] = d
        _notes[C.REPORT_DIR] = (got,)
    return _notes[C.REPORT_DIR][0]


_IN = re.compile(r'[\\/]packs[\\/](\w{10})[\\/](.+)$')


def origin(path):
    """(the pack, the file's name in it) for a file unpacked from one, else None."""
    m = _IN.search(path or '')
    d = notes().get(m.group(1)) if m else None
    return (d['Pack'], m.group(2)) if d else None


def stat(path):
    """[size, date] of a file from a pack, as noted: also when it isn't unpacked now."""
    m = _IN.search(path)
    d = notes().get(m.group(1)) if m else None
    return d['Files'].get(m.group(2).replace('\\', '/')) if d else None


def names_in(path):
    """The names in an archive ([] when it can't be read)."""
    from .sort_sources import Sorter
    try:
        return [n for n, s, _ in Sorter.archive_list(None, path) if s > 0]
    except Exception:   # (said where the archive itself is read)
        return []


def packed(names):
    """Archives among these names (a split one is one)."""
    return [n for n in names if ARCHIVE.search(n) and C.rar_part(n) < 2]


_SHEET, _IMAGE = re.compile(r'\.(cue|gdi|ccd|mds)$', I), re.compile(r'\.(iso|gcm|chd|cso|cdi|nrg|pbp|rvz|wia|gcz|ciso)$', I)


def several_discs(names):
    """Whether disc images with these names are more than one game. The discs of one game aren't, nor its tracks, nor a game with a bonus
    disc that is named after it."""
    some = [n for n in names if _SHEET.search(n) or _IMAGE.search(n)]
    titles = set()
    for n in some:
        t = re.sub(r'\s*[(\[].*$', '', os.path.splitext(re.split(r'[\\/]', n)[-1])[0])
        titles.add(C.to_key(re.sub(r'[\s_-]*\b(disc|disk|cd|track|part)[\s_-]*([0-9]+|[a-d])\b.*$', '', t, flags=I)))
    titles = sorted(titles - {''}, key=len)
    apart = [t for i, t in enumerate(titles) if not any(t.startswith(x) for x in titles[:i])]
    return len(apart) > 1


def _mixed(sorter, path):
    try:
        return len([s for s in sorter.archive_systems(path, by_name=False) if s not in ('?', 'archive')]) > 1
    except Exception:
        return False


class _Seen:
    """The archives that are no packs, so that they aren't all listed each time."""

    def __init__(self, key):
        self.path, self.key = os.path.join(_home(), 'not.json'), key
        d = _read(self.path)
        self.was = d.get('Files', {}) if d.get('Key') == key else {}
        self.now = {}

    def known(self, p):
        s = os.stat(p)
        self.now[os.path.normcase(p)] = at = [s.st_size, s.st_mtime_ns]
        return self.was.get(os.path.normcase(p)) == at

    def save(self, but):
        for p in but:
            self.now.pop(os.path.normcase(p), None)
        if self.now != self.was:
            _write(self.path, {'Key': self.key, 'Files': self.now})


def _places(found):
    """The archives that may be packs: [(path, whether any archive in it makes it one, or only what the steps for its system don't open)]."""
    from . import clean_arcade, clean_discs
    discs = {s['Folder'] for s in clean_discs.SYSTEMS}
    out = [(p, True) for p in found['Unknown'] + [p for folder in discs for p in found['Own'].get(folder, ())] if ARCHIVE.search(p) and C.rar_part(p) < 2]
    for folder, ds in C.scan_acquired()['Folders'].items():
        if folder == clean_arcade.FOLDER:
            continue   # (clean-arcade opens these itself: all it needs is files)
        out += [(f, folder in discs) for d in ds for f in C._walk_files(d, r'\.(zip|7z|rar)$') if C.rar_part(f) < 2]
    return out


def waiting(unknown):
    """The archives among these that are packs, by their names: for what is said before games are added."""
    seen = _Seen(_read(os.path.join(_home(), 'not.json')).get('Key'))
    some = [p for p in unknown if ARCHIVE.search(p) and C.rar_part(p) < 2]
    return [p for p, names in zip(some, C.pmap(lambda p: () if seen.known(p) else names_in(p), some, C.readers(some))) if packed(names) or several_discs(names)]


def _free(path):
    while path and not os.path.isdir(path):
        path = os.path.dirname(path)
    return shutil.disk_usage(path or '.').free


def _unpack(path, dest, name):
    """'' or why it didn't work."""
    from .sort_sources import Sorter
    why = C.archive_trouble(path)
    if why:
        return why
    size = sum(s for _, s, _ in Sorter.archive_list(None, path))
    if size + ROOM > _free(_root()):
        return f'not opened: that takes {size / 1e9:,.1f} GB in the work folder, {C.WORK_ROOT}, and there is not enough room'
    return '' if SL.unpack(C.seven_zip(), path, dest, '-p-', name=name) else C.not_opened(path)


def _all(folder):
    return [os.path.join(d, f) for d, _, fs in os.walk(folder) for f in fs if not os.path.islink(os.path.join(d, f))]


def _open(pack, sorter=None, noted=None):
    """Unpacks a pack, and the archives in it that are packs themselves. noted: what it was the last time (then nothing is judged again).
    Returns '' or why not."""
    dest = os.path.join(_root(), _ident(pack))
    if (noted or {}).get('Why'):
        return noted['Why']
    if os.path.isfile(os.path.join(dest, '.done')):
        return ''
    shutil.rmtree(dest, ignore_errors=True)
    C.mkdir(dest)
    say(f'  Opening the pack {os.path.basename(pack)} (this can take a while)')
    why = _unpack(pack, dest, os.path.basename(pack))
    if why.startswith(C.CANT_OPEN) and _all(dest):   # (what did come out is checked against the databases all the same)
        say(f'  {os.path.basename(pack)}: some of it is damaged. The rest is used')
        RO.look(f'{os.path.basename(pack)}: some of it is damaged. The rest was used')
        why = ''
    if why:
        shutil.rmtree(dest, ignore_errors=True)
        return why
    again = set((noted or {}).get('Inner', ()))
    inner, level = [], [f for f in _all(dest) if ARCHIVE.search(f) and C.rar_part(f) < 2]
    for depth in range(DEEPEST):
        nxt = []
        for f in level:
            rel = os.path.relpath(f, dest).replace('\\', '/')
            if not (rel in again if noted else (lambda names: packed(names) or several_discs(names))(names_in(f)) or _mixed(sorter, f)):
                continue
            to = f + ' opened'
            why = _unpack(f, to, os.path.basename(f))
            if why and not (why.startswith(C.CANT_OPEN) and _all(to)):
                say(f'  {os.path.basename(pack)}: {os.path.basename(f)} in it {why}')
                shutil.rmtree(to, ignore_errors=True)
                continue
            inner.append(rel)
            for p in C.archive_parts(f).values():
                os.remove(p)
            nxt += [x for x in _all(to) if ARCHIVE.search(x) and C.rar_part(x) < 2]
        level = nxt
    with open(os.path.join(dest, '.done'), 'w', encoding='utf-8') as f:
        json.dump(inner, f)
    return ''


def _look(pack, sorter):
    """Opens a pack and says what is in it; noted for the next time."""
    from .acquired import identify
    why = _open(pack, sorter)
    if why:
        say(f'  {os.path.basename(pack)}: {why}')
        RO.look(f'{os.path.basename(pack)}: {why}')
        if why.startswith(C.CANT_OPEN):   # (damaged: it isn't tried again until it is another file)
            _note(pack, {'Why': why, 'Inner': [], 'Files': {}, 'Own': {}, 'Unknown': 0})
        return None
    dest = os.path.join(_root(), _ident(pack))
    rel = lambda p: os.path.relpath(p, dest).replace('\\', '/')
    files = sorted((p for p in _all(dest) if os.path.basename(p) != '.done'), key=lambda p: p.lower())
    got = identify([p for p in files if C._GAME_FILES.match(C.game_ext(p))], sorter)
    with open(os.path.join(dest, '.done'), encoding='utf-8') as f:
        inner = json.load(f)
    return _note(pack, {'Inner': inner, 'Files': {rel(p): (lambda s: [s.st_size, s.st_mtime_ns])(os.stat(p)) for p in files},
         'Own': {folder: [rel(p) for p in ps] for folder, ps in got['Own'].items()}, 'Unknown': len(got['Unknown'])})


def _note(pack, d):
    d = dict({'Pack': os.path.abspath(pack), 'Stamp': _stamp(pack), 'Key': _key()}, **d)
    _write(os.path.join(_home(), _ident(pack) + '.json'), d)
    notes()[_ident(pack)] = d
    return d


def add_to(found, full=False):
    """Before games are added: the games in the packs join those outside a system's folder (found: C.found_acquired()). found['Packs']: the
    packs, which the steps for a system then leave alone. Returns those that were opened for the first time."""
    if os.environ.get('ROM_ACQUIRED_FOLDERS') or os.environ.get('ROM_ACQUIRED_EXACT') or not C.seven_zip():
        return []
    C.update_dats()
    key, sorter, packs = _key(), None, []
    seen = _Seen(key)
    places = []
    for p, any_ in _places(found):
        d = notes().get(_ident(p))
        if d and not full and d.get('Key') == key and d.get('Stamp') == _stamp(p):
            if d.get('Why'):
                say(f"  {os.path.basename(p)}: {d['Why']}")
                RO.look(f"{os.path.basename(p)}: {d['Why']}")
            else:
                packs.append((p, d))
        elif not seen.known(p) or d:
            places.append((p, any_))
    unknown, fresh = {os.path.normcase(p) for p in found['Unknown']}, []
    for (p, any_), names in zip(places, C.pmap(lambda x: names_in(x[0]), places, C.readers([p for p, _ in places]))):
        some = packed(names)
        if some or several_discs(names) if any_ else any(not n.lower().endswith('.zip') for n in some):
            fresh.append(p)
        elif os.path.normcase(p) in unknown and names:
            if sorter is None:
                sorter = _sorter()
            if _mixed(sorter, p):
                fresh.append(p)
    _clean_up()
    for p in fresh:
        sorter = sorter or _sorter()
        d = _look(p, sorter)
        if d:
            packs.append((p, d))
    if C.just_these() is None:
        seen.save([p for p, _ in packs] + fresh)
    mine = {os.path.normcase(p) for p, _ in packs}
    for some in [found['Unknown'], *found['Own'].values()]:
        some[:] = [p for p in some if os.path.normcase(p) not in mine]
    for p, d in packs:
        dest = os.path.join(_root(), _ident(p))
        for folder, rels in d['Own'].items():
            found['Own'].setdefault(folder, []).extend(os.path.join(dest, *r.split('/')) for r in rels)
        n = sum(len(x) for x in d['Own'].values())
        say(f"  {os.path.basename(p)}: a pack with {C.many(n, 'game file')} the tools recognize" + (f" ({', '.join(f'{folder} {len(x):,}' for folder, x in sorted(d['Own'].items()))})" if n else '')
            + (f", and {C.many(d['Unknown'], 'other')}" if d['Unknown'] else ''))
    found['Packs'] = [p for p, _ in packs]
    return fresh


def _sorter():
    from .sort_sources import Sorter
    s = Sorter(None, '', None)
    s.load()
    return s


def ready(folder):
    """Just before a system's games are added: the packs with games for it are unpacked, those that aren't yet."""
    for p in C.opened_packs():
        d = notes().get(_ident(p))
        if d and d['Own'].get(folder):
            why = _open(p, noted=d)
            if why:
                say(f'  {os.path.basename(p)}: {why}')
                RO.look(f'{os.path.basename(p)}: {why}')


_cleaning = []


def _clean_up():
    """The work folder of the packs goes at the end of the run."""
    if not _cleaning:
        _cleaning.append(1)
        root = _root()
        atexit.register(lambda: shutil.rmtree(root, ignore_errors=True))
