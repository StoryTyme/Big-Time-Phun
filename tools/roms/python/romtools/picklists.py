"""The game lists the GUI lets you tick: a system's missing games (tick = the X in 'Manually Acquired':
add it from your acquired folders) and its skipped games (tick = an exception: never leave it out).

Kept apart from the window so it can be tested on its own.
"""

import datetime as dt
import os
import re
import unicodedata

from . import apart as AP
from . import common as C
from .common import I

MISSING_FILE = '_missing games.csv'
SKIPPED_FILE = '_missing games (skipped).csv'
REPORT_FILE = '_cleanup report.csv'
MARKED_COLUMN = 'Marked on'
X = re.compile(r'^\s*x\s*$', I)
# skip reasons an exception overrides: the kinds of game (not bad dumps, other versions, -Drop switches...)
KIND = re.compile(r'^(left out \()?(board|puzzle|quiz|racing|educational|sports|multi-pack|region not ticked)', I)


def systems(target, kind):
    """The system folders in a collection that have a list of this kind ('missing' or 'skipped')."""
    if not target or not os.path.isdir(target):
        return []
    out = []
    for name in sorted(os.listdir(target), key=C.system_rank):
        d = os.path.join(target, name)
        if not os.path.exists(os.path.join(d, REPORT_FILE)):
            continue
        if kind == 'versions' and name not in AP.folders():
            continue
        if kind == 'missing' and not os.path.exists(os.path.join(d, MISSING_FILE)):
            continue
        out.append(name)
    return out


def title_of(name):
    """'Tetris (World) (Rev 1)' -> 'Tetris'; also for file names with [!] and the like."""
    t = re.sub(r'\s*[\(\[].*$', '', os.path.splitext(name)[0] if re.search(r'\.\w{1,4}$', name) else name)
    return t.strip()


# ------------------------------------------------------------------ missing games
def load_missing(folder):
    """The missing list as rows: Key (No-Intro name), Game, Region, Type, Where (in your folders, or get a copy first),
    Checked (marked X)."""
    rows, _ = C.read_any_csv(os.path.join(folder, MISSING_FILE))
    out = []
    for r in rows:
        name = r.get('No-Intro name') or ''
        if not name:
            continue
        out.append({'Key': name.lower(), 'Game': r.get('Game', ''), 'Region': r.get('Region', ''), 'Type': r.get('Type', ''),
                    'Where': C.WHERE_SETS if r.get('Where') == C.WHERE_OLD else r.get('Where') or C.WHERE_GET, 'Name': name, 'Other': r.get(C.NOT_YOURS) or '', 'Info': '', 'Checked': bool(X.match(r.get(C.ACQUIRED_COLUMN) or ''))})
    return out


def save_missing(folder, checked):
    """Writes the X marks: a set of keys (lower-case No-Intro names). Keeps every other column as it was."""
    path = os.path.join(folder, MISSING_FILE)
    rows, delim = C.read_any_csv(path)
    cols = list(rows[0].keys()) if rows else ['Game', 'Region', 'Type', 'No-Intro name']
    for c in (C.ACQUIRED_COLUMN, MARKED_COLUMN):
        if c not in cols:
            cols.append(c)
    today = dt.date.today().isoformat()
    for r in rows:
        on = (r.get('No-Intro name') or '').lower() in checked
        was = bool(X.match(r.get(C.ACQUIRED_COLUMN) or ''))
        if on and not was:
            r[C.ACQUIRED_COLUMN], r[MARKED_COLUMN] = 'X', today
        elif not on and was:
            r[C.ACQUIRED_COLUMN], r[MARKED_COLUMN] = '', ''
    C.write_csv(path, rows, cols, delimiter=delim)


# ------------------------------------------------------------------ skipped games and exceptions
def read_exceptions(path):
    """The titles in your exceptions file."""
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8-sig') as f:
        return [t for t in (line.strip() for line in f) if t and not t.startswith('#')]


def covered_by(title, exceptions):
    """The exception that already keeps a title (whole words, case ignored), or None."""
    for e in exceptions:
        if re.search(C._exception(e), title, I):
            return e
    return None


def load_skipped(folder, exceptions):
    """One row per title left out for its kind: Key (lower-case title), Game, Region, Type (you have it or not),
    Info (why), Checked (on your exceptions list). A game your exceptions keep that you don't have yet is no longer
    skipped, so it is in the missing list instead: it is listed here too, so you can still untick it."""
    by = {}

    def add(title, region, have, why):
        if not title:
            return
        r = by.setdefault(title.lower(), {'Key': title.lower(), 'Game': title, 'Regions': [], 'Have': False, 'Info': why, 'Name': title})
        for g in (region or '').split(', '):
            if g and g not in r['Regions']:
                r['Regions'].append(g)
        r['Have'] = r['Have'] or have

    report = os.path.join(folder, REPORT_FILE)
    if os.path.exists(report):
        for r in C.read_csv(report):
            why = r.get('Reason') or ''
            if r.get('Action') != 'dropped' or not KIND.match(why):
                continue
            why = re.sub(r'^left out \((.*)\)$', r'\1', why)
            add(title_of(r.get('NoIntro') or os.path.basename(r.get('Source') or '')), r.get('Region'), True, why)
    skipped = os.path.join(folder, SKIPPED_FILE)
    if os.path.exists(skipped):
        for r in C.read_csv(skipped):
            why = r.get('Reason') or ''
            if KIND.match(why):
                add(title_of(r.get('No-Intro name') or r.get('Game') or ''), r.get('Region'), False, why)
    lower = {e.lstrip('=').strip().lower() for e in exceptions}
    out = []
    missing = os.path.join(folder, MISSING_FILE)
    if os.path.exists(missing):
        for r in C.read_any_csv(missing)[0]:
            name = r.get('No-Intro name') or ''
            title = title_of(name)
            if not title:
                continue
            if title.lower() in lower or covered_by(title, exceptions):
                add(title, r.get('Region'), False, 'on your always-keep list: get a copy to add it')
    for r in by.values():
        r['Region'] = ', '.join(r.pop('Regions'))
        r['Type'] = C.WHERE_SETS if r.pop('Have') else C.WHERE_GET
        r['Checked'] = r['Key'] in lower
        if not r['Checked']:
            e = covered_by(r['Game'], exceptions)
            if e:
                r['Checked'], r['Info'] = True, f"kept by '{e}' on your always-keep list from the next run"
        out.append(r)
    return sorted(out, key=lambda r: (r['Game'].upper(), r['Key']))


def save_exceptions(path, add, remove):
    """Adds titles to your exceptions file and takes others (the whole line, case ignored, with or without its =) out of it."""
    if not os.path.exists(path):
        C.mkdir(os.path.dirname(path))
        with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
            f.write(C.KEEP_TITLE_HEADER)
    with open(path, encoding='utf-8-sig') as f:
        lines = f.read().splitlines()
    gone = {x for t in remove for x in (t.lower(), '=' + t.lower())}
    lines = [line for line in lines if line.strip().lower() not in gone or line.strip().startswith('#')]
    have = {line.strip().lower() for line in lines}
    lines += [t for t in add if t.lower() not in have]
    with open(path + '.part', 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    C.replace(path + '.part', path)


def plain(s):
    """Only its words, in lower case and without accents, with a space before and after each: for searching."""
    s = ''.join(c for c in unicodedata.normalize('NFKD', s.lower().replace('\u2019', "'").replace("'", '')) if not unicodedata.combining(c))
    return ' ' + ' '.join(re.findall(r'\w+', s)) + ' '


def search_words(text):
    """What was typed in a search box, ready for matches and closeness."""
    return plain(text).split()


def matches(row, terms):
    """True when every search word is in the row's game, region, type, name or reason. One or two letters are only a word's beginning,
    in the game's name or region: nearly everything has a c somewhere."""
    if not terms:
        return True
    if '_hay' not in row:
        row['_name'], row['_title'] = plain(row['Game']), plain(re.sub(r'[(\[].*', '', row['Game']) or row['Game'])
        row['_hay'] = row['_name'] + plain(' '.join((row['Region'], row['Type'], row['Name'], row['Info'])))
        row['_start'] = row['_name'] + plain(row['Region'])
        row['_also'] = plain(row.get('Also') or '')   # (its names elsewhere: altnames.py)
        row['_hay'] += row['_also']
    return all(t in row['_hay'] if len(t) > 2 else ' ' + t in row['_start'] for t in terms)


def closeness(row, terms):
    """How near a row that matches is to the search, nearest first: the very title, titles that start with it, those with it further on, all the rest."""
    said = ' ' + ' '.join(terms)
    title, name = row['_title'], row['_name']
    return (0 if title == said + ' ' else 1 if name.startswith(said + ' ') else 2 if name.startswith(said) else 3 if said + ' ' in name else 4 if said in name else
            3 if said in row['_also'] else 5 if all(t in name for t in terms) else 6)


# ------------------------------------------------------------------ games to export
# '<system folder>/_export picks.csv': which games an export copies to a device. One row per game (its path in
# the folder, with /), Export = X to copy it; the row '*' says what to do with games added later. No file: all.
# A saved device has its own, '_export picks (<device>).csv'; until it has one, it uses the shared file.
PICKS_FILE = '_export picks.csv'
LATER = '*'
_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def picks_file(device=None):
    """The picks file's name: the shared one, or a saved device's own."""
    return f"_export picks ({_BAD.sub('_', device).strip(' .')}).csv" if device else PICKS_FILE


def remove_device_picks(target, device):
    """Deletes a device's picks and exceptions in every system folder of a collection (when the device is deleted)."""
    names, n = (picks_file(device), always_file(device)), 0
    if device and target and os.path.isdir(target):
        for d, _, fs in os.walk(target):
            for name in names:
                if name in fs:
                    os.remove(os.path.join(d, name))
                    n += 1
    return n


# '<system folder>/_export always.csv': a device's exceptions, the games its own rules (kinds left out, top games, no hacks)
# never leave out. One row per game, by its path as in the picks. A saved device has its own, as with the picks.
ALWAYS_FILE = '_export always.csv'


def always_file(device=None):
    return picks_file(device).replace('_export picks', '_export always', 1)


def device_folder(target, source):
    """Where the picks of one of the export's systems are: (system folder, the start of its games' paths there). An arcade set's
    are in the Arcade folder, with the set's own folder in front."""
    parts = source.split('/')
    return os.path.join(target, parts[0]), ''.join(p + '/' for p in parts[1:])


def read_always(folder, device=None):
    """The games a device always gets, as lower-case paths (its own list, else the shared one)."""
    path = os.path.join(folder, always_file(device))
    if device and not os.path.exists(path):
        path = os.path.join(folder, ALWAYS_FILE)
    if not os.path.exists(path):
        return set()
    return {(r.get('File') or '').replace('\\', '/').strip().lower() for r in C.read_any_csv(path)[0]} - {''}


def save_always(folder, files, device=None):
    """Writes that list; without games it is removed (a device's stays, empty, while there is a shared one it would fall back to)."""
    path = os.path.join(folder, always_file(device))
    if not files and not (device and os.path.exists(os.path.join(folder, ALWAYS_FILE))):
        if os.path.exists(path):
            os.remove(path)
        return
    C.write_csv(path + '.part', [{'File': f} for f in sorted(files, key=str.lower)], ['File'])
    C.replace(path + '.part', path)


def save_device_choices(target, device, changes):
    """Saves ticks of the device's list: [(system folder, path in it, ticked, its rules leave it out)]. A ticked game its rules
    leave out becomes an exception of the device; unticked, it is one no longer. The others go in the picks."""
    by = {}
    for folder, rel, on, ruled in changes:
        by.setdefault(folder, []).append((rel, on, ruled))
    for name, ch in by.items():
        folder = os.path.join(target, name)
        rows, later = load_export(folder, device)
        by_key = {r['Key']: r for r in rows}
        always = {r: r for r in read_always(folder, device)}
        was, picks = set(always), False
        for rel, on, ruled in ch:
            k = rel.lower()
            if ruled:
                if on:
                    always[k] = by_key[k]['Name'] if k in by_key else rel
                else:
                    always.pop(k, None)
            if k in by_key and (on or not ruled) and by_key[k]['Checked'] != on:
                by_key[k]['Checked'], picks = on, True
        if picks:
            save_picks(folder, rows, later, device)
        if set(always) != was:
            names = {k: r['Name'] for k, r in by_key.items()}
            save_always(folder, [names.get(k, v) for k, v in always.items()], device)


def export_files(folder):
    """The games an export would copy from a system folder, as paths relative to it (with /)."""
    out = []
    for r, dirs, fs in os.walk(folder):
        rel_dir = os.path.relpath(r, folder)
        if 'Cover Art' in rel_dir.split(os.sep):   # (an arcade set's own folder has one too)
            dirs[:] = []
            continue
        dirs.sort(key=str.upper)
        out += [os.path.relpath(os.path.join(r, f), folder).replace(os.sep, '/') for f in sorted(fs, key=str.upper) if not f.startswith('_')]
    if os.path.basename(os.path.normpath(folder)).lower() == 'arcade':   # (a Naomi game's disc is part of its zip)
        out = [f for f in out if not f.lower().endswith('.chd')]
    return out


def read_picks(folder, device=None):
    """{lower-case path: True/False, '*': True/False} from a system's picks file (a device's own, else the shared
    one), or None when it has none."""
    path = os.path.join(folder, picks_file(device))
    if device and not os.path.exists(path):
        path = os.path.join(folder, PICKS_FILE)
    if not os.path.exists(path):
        return None
    rows, _ = C.read_any_csv(path)
    return {(r.get('File') or '').replace('\\', '/').strip().lower(): bool(X.match(r.get('Export') or '')) for r in rows if r.get('File')}


def picked(picks, rel):
    """True when a game (path relative to its system folder) is to be exported."""
    if picks is None:
        return True
    rel = rel.replace('\\', '/').lower()
    return picks[rel] if rel in picks else picks.get(LATER, True)


def ticked(folder, device=None):
    """The games ticked in a system's picks file, as paths there; only those that are still in the folder. Without the file: none."""
    path = os.path.join(folder, picks_file(device))
    if not os.path.exists(path):
        return []
    rows = [(r.get('File') or '').replace('\\', '/').strip() for r in C.read_any_csv(path)[0] if X.match(r.get('Export') or '')]
    return [f for f in rows if f and f != LATER and os.path.exists(os.path.join(folder, *f.split('/')))]


def load_export(folder, device=None):
    """The folder's games as rows: Key (lower-case path), Game, Region (from the build report), Type (Game, Hack,
    32X, SuperGrafx, MSX2), Name (the path), Checked (to be exported). Returns (rows, export games added later)."""
    regions = {}
    report = os.path.join(folder, REPORT_FILE)
    if os.path.exists(report):
        for r in C.read_csv(report):
            if r.get('Output'):
                regions[os.path.basename(r['Output'].replace('\\', '/')).lower()] = r.get('Region') or ''
    from .hacks import hack_files
    added = hack_files(folder)   # the ROM hacks you added yourself: they are beside the games, not in Hacks
    picks = read_picks(folder, device)
    out = []
    for rel in export_files(folder):
        leaf = rel.rsplit('/', 1)[-1]
        mine = rel.lower() in added
        kind = 'Hack' if rel.split('/')[0] == 'Hacks' or mine else '32X' if re.search(r'\(32X\)', leaf, I) else \
            'SuperGrafx' if re.search(r'\(SuperGrafx\)', leaf, I) else 'MSX2' if re.search(r'\(MSX2\)', leaf, I) else 'Game'
        out.append({'Key': rel.lower(), 'Game': os.path.splitext(leaf)[0], 'Region': regions.get(leaf.lower(), ''), 'Type': kind,
                    'Name': rel, 'Info': '', 'Checked': picked(picks, rel), 'Hacks': ('added' if mine else 'folder') if kind == 'Hack' else ''})
    return out, (picks.get(LATER, True) if picks is not None else True)


def save_picks(folder, rows, later, device=None):
    """Writes the picks file (a device's own, with device); with every game ticked and games added later exported,
    removes it (exports all). A device's file stays then, saying "all", while there is a shared file it would fall back to."""
    path = os.path.join(folder, picks_file(device))
    if later and all(r['Checked'] for r in rows):
        if device and os.path.exists(os.path.join(folder, PICKS_FILE)):
            rows = []
        else:
            if os.path.exists(path):
                os.remove(path)
            return
    data = [{'File': LATER, 'Export': 'X' if later else ''}] + [{'File': r['Name'], 'Export': 'X' if r['Checked'] else ''} for r in rows]
    C.write_csv(path + '.part', data, ['File', 'Export'])
    C.replace(path + '.part', path)
