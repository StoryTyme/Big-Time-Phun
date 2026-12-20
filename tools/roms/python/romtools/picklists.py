"""The game lists the GUI lets you tick: a system's missing games (tick = the X in 'Manually Acquired':
add it from your acquired folders) and its skipped games (tick = an exception: never leave it out).

Kept apart from the window so it can be tested on its own.
"""

import datetime as dt
import os
import re

from . import common as C
from .common import I

MISSING_FILE = '_missing games.csv'
SKIPPED_FILE = '_missing games (skipped).csv'
REPORT_FILE = '_cleanup report.csv'
MARKED_COLUMN = 'Marked on'
X = re.compile(r'^\s*x\s*$', I)
# skip reasons an exception overrides: the kinds of game (not bad dumps, other versions, -Drop switches...)
KIND = re.compile(r'^(left out \()?(board|puzzle|quiz|racing|educational|sports|multi-pack)', I)


def systems(target, kind):
    """The system folders in a collection that have a list of this kind ('missing' or 'skipped')."""
    if not target or not os.path.isdir(target):
        return []
    out = []
    for name in sorted(os.listdir(target), key=str.upper):
        d = os.path.join(target, name)
        if not os.path.exists(os.path.join(d, REPORT_FILE)):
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
    """The missing list as rows: Key (No-Intro name), Game, Region, Type, Checked (marked X)."""
    rows, _ = C.read_any_csv(os.path.join(folder, MISSING_FILE))
    out = []
    for r in rows:
        name = r.get('No-Intro name') or ''
        if not name:
            continue
        out.append({'Key': name.lower(), 'Game': r.get('Game', ''), 'Region': r.get('Region', ''), 'Type': r.get('Type', ''),
                    'Name': name, 'Info': '', 'Checked': bool(X.match(r.get(C.ACQUIRED_COLUMN) or ''))})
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
        if re.search(r'(?<![^\W_])' + re.escape(e) + r'(?![^\W_])', title, I):
            return e
    return None


def load_skipped(folder, exceptions):
    """One row per title left out for its kind: Key (lower-case title), Game, Region, Type (you have it or not),
    Info (why), Checked (on your exceptions list)."""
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
    lower = {e.lower() for e in exceptions}
    out = []
    for r in by.values():
        r['Region'] = ', '.join(r.pop('Regions'))
        r['Type'] = 'In your sets' if r.pop('Have') else 'Missing'
        r['Checked'] = r['Key'] in lower
        if not r['Checked']:
            e = covered_by(r['Game'], exceptions)
            if e:
                r['Checked'], r['Info'] = True, f"kept by your exception '{e}' from the next run"
        out.append(r)
    return sorted(out, key=lambda r: (r['Game'].upper(), r['Key']))


def save_exceptions(path, add, remove):
    """Adds titles to your exceptions file and takes others (exact lines, case ignored) out of it."""
    if not os.path.exists(path):
        C.mkdir(os.path.dirname(path))
        with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
            f.write(C.KEEP_TITLE_HEADER)
    with open(path, encoding='utf-8-sig') as f:
        lines = f.read().splitlines()
    gone = {t.lower() for t in remove}
    lines = [line for line in lines if line.strip().lower() not in gone or line.strip().startswith('#')]
    have = {line.strip().lower() for line in lines}
    lines += [t for t in add if t.lower() not in have]
    with open(path + '.part', 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    os.replace(path + '.part', path)


def matches(row, terms):
    """True when every search word is in the row's game, region, type, name or reason."""
    if not terms:
        return True
    hay = row.get('_hay')
    if hay is None:
        hay = row['_hay'] = ' '.join((row['Game'], row['Region'], row['Type'], row['Name'], row['Info'])).lower()
    return all(t in hay for t in terms)
