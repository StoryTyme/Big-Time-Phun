"""strays: looks through your collection for files that don't belong in it, and moves the ones you tick to a folder beside it.

No game database knows every file. One that it doesn't know can't be told by its contents, so now and then something slips in:
  Same game twice       a file the databases don't know, while a good copy of that game is there under its real name
  Maybe the same game   the same, but look first: the one you have is from a region you like less, a prototype, or has another name
  Homebrew              made by fans, long after the console was sold
  Not a game            pictures, sound tests, diagnostic cartridges
  Changed by somebody   a cracker's intro or cheats added, and the only copy you have

  romtools strays                       only looks, and says what there is
  romtools strays --move-all --type "Same game twice"
Nothing is deleted: files go to "<collection> to review", with a list of where they were, and a rewind puts them back."""
import csv
import json
import os
import re
import zipfile

from . import common as C
from . import rewind as RW
from . import slow as SL
from .common import I, say, warn

LIST = os.path.join(C.REPORT_DIR, 'strays.csv')
COLUMNS = ['System', 'File', 'Type', 'Same', 'Why', 'Source', 'Region', 'Size', 'Ticked']
TWICE, MAYBE, HOMEBREW, NO_GAME, CHANGED = TYPES = ('Same game twice', 'Maybe the same game', 'Homebrew', 'Not a game', 'Changed by somebody')

# ------------------------------------------------------------------ what a name gives away
# (the last year games were sold for a system; a later one in a name was put there by a fan)
LAST = {'GBA': 2008, 'GBC': 2003, 'WSC': 2004, 'N64': 2002, 'NGP': 2002, 'MSX': 1999, 'NDS': 2014, '3DS': 2020, 'DC': 2007, 'PS1': 2006, 'PS2': 2014, 'PSP': 2016, 'GC': 2007, 'SAT': 2000}
SAYS = re.compile(r'\((?:indie|home ?brew|pd|public domain|aftermarket)\b[^)]*\)|\bhome ?brew\b|\(devkit\)', I)
MAKERS = re.compile(r'\b(?:Zavagli|Hozer|Eckhard Stolberg)\b', I)   # (known for their Atari 2600 games and tools)
DATED = re.compile(r'\((?:\d\d[-.]\d\d[-.])?((?:19|20)\d\d)\)')
COMPANY = re.compile(r'\((?:unl|pirate|ch|wxn|proto[^)]*|prototype|beta[^)]*)\)|\[p\d*\]', I)   # (made to be sold, late or not)
NOT_GAME = re.compile(r'^Image - |\bslide ?show\b|\btest (?:rom|cart(?:ridge)?|program|tape)\b|\bdiagnostics?\b|\bdemo v?\d|\bIPL\b'
                      r'|\b(?:sound|music|memory|ram|colou?r|sprite|controller|joystick)\b.{0,12}\b(?:test|demo)\b', I)
TOUCHED = re.compile(r'\[h\w*\]|\[t\d\w*\]|\[Cracked\]', I)
SCENE = re.compile(r'^\d{4} - (?=\S)')   # "0031 - Konami Krazy Racers": the number release groups gave it
MANY = re.compile(r'\b\d+ ?-?in ?-?1\b', I)


def homebrew(name, system):
    """A file name that says so. Only for files no database knows."""
    if SAYS.search(name) or system == 'A2600' and MAKERS.search(name):
        return True
    m = DATED.search(name)
    return bool(m and int(m[1]) > LAST.get(system, 1999) and not COMPANY.search(name))


def no_game(name):
    return bool(NOT_GAME.search(re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', name)))


def no_number(name, known=()):
    """A name without its release number, unless a game is called so ("1943 - The Battle of Midway"). known: keys of the titles there are"""
    return SCENE.sub('', name) if C.to_key(re.sub(r'\s*[(\[].*$', '', name)) not in known else name


# ------------------------------------------------------------------ looking
def _rows(folder):
    """The collection's own report of a system, and its rows that are files there."""
    from .clean_roms import rel_out
    path = os.path.join(folder, '_cleanup report.csv')
    rows = C.read_csv(path) if os.path.isfile(path) else []
    return rows, [r for r in rows if (r.get('Action') or '') == 'kept' and r.get('Output') and os.path.isfile(os.path.join(folder, rel_out(r['Output'], folder)))]


def _titles(name):
    return {C.to_key(t) for t in re.sub(r'\s*\(.*$', '', name).split(' ~ ')}


def _x32(*names):
    return any(re.search(r'\(32X\)|\.32x$', n or '', I) for n in names)


def judge(r, c, known, by_title, folder, system):
    """(type, the one that stays, why, ticked) of a file the databases don't know; None: nothing wrong with it. r: its row, c: what is in it"""
    from . import clean_roms as R
    out, src = R.leaf(r['Output']), R.stem(R.leaf(r['Source'] or r['Output']))
    good, m = c['Good'], c['Match']
    twins = known.get(c['Group'], []) if m else []
    surely = bool(twins)   # (by what is in it)
    other_name = False
    if not m and not MANY.search(src) and not _x32(src):
        names = {C.to_key(re.sub(r'\s*[(\[].*$', '', no_number(x))) for x in (src, R.stem(out))} - {''}
        twins = next((by_title[n] for n in names if n in by_title), [])
        if not twins and len(c['Group']) > 6 and not c['Group'].startswith('title|'):
            twins, other_name = known.get(c['Group'], []), True
    twins = [t for t in twins if t[0] is not r and _x32(t[0]['NoIntro'], t[0]['Output']) == _x32(out, c.get('Inner'))]
    if twins:
        t, e = twins[0]
        same = R.leaf(t['Output'])
        mine = m['Regions'] if m else good['Regions'] or c['Regions']
        better = bool(mine and e['Regions']) and C.region_index(mine) < C.region_index(e['Regions'])
        if surely and not (better or e['Proto'] and not m['Proto']):
            return TWICE, same, 'The same game, longer for nothing' if c.get('Long') else 'The same game', True
        if not m and re.search(r'\((Unl|Pirate)\)', src, I) and not (e['Unl'] or e['Pirate']):
            twins = []   # (a knock-off with the name of the real one)
        elif e['Proto'] and not good['Proto']:
            return MAYBE, same, 'The other one is a prototype', False
        elif better:
            return MAYBE, same, f"The other one is from {', '.join(e['Regions'])}", False
        elif other_name:
            return MAYBE, same, 'Known by that name elsewhere', False
        else:
            return TWICE, same, 'The databases know the other one', True
    if m or C.keep_title(R.stem(out)):
        return None
    if no_game(src):
        return NO_GAME, '', 'By its name', True
    if homebrew(src, system) or good['PD']:
        return HOMEBREW, '', 'By its name', None
    if TOUCHED.search(src) and not good['Translation']:
        return CHANGED, '', 'Only copy: with an intro or cheats', False
    return None


def look_system(system, root, drop_homebrew=False):
    """The strays of one cartridge system: rows for the list, and how many other files no database knows."""
    from . import clean_roms as R
    folder = os.path.join(root, system['Folder'])
    _, there = _rows(folder)
    odd = [r for r in there if not r.get('NoIntro')]
    if not odd:
        return [], 0
    db = R.read_dats(system['Dats'])
    known, by_title = {}, {}
    for r in there:
        e = db['ByName'].get(r.get('NoIntro') or '')
        if e:
            known.setdefault(e['Parent'], []).append((r, e))
            for t in _titles(e['Name']):
                by_title.setdefault(t, []).append((r, e))

    def one(r):
        try:
            return R.get_candidate(system, db, os.path.join(folder, R.rel_out(r['Output'], folder)))
        except (OSError, zipfile.BadZipFile, ValueError, EOFError, NotImplementedError, RuntimeError):
            return None
    out, rest, seen = [], 0, {}
    for r, c in zip(odd, SL.each(C.pmap(one, odd), len(odd), f"Looking at {system['Folder']}", 'files')):
        if not c:
            continue
        # (the name it came with says more than the one it has here)
        src = R.stem(R.leaf(r['Source'] or r['Output']))
        c['Good'] = R.read_good_name(src, os.path.dirname(r['Source'] or ''))
        first = seen.setdefault((c['Crc'], c['RawSize']), r)
        if first is not r and c['Crc']:
            got = TWICE, R.leaf(first['Output']), 'The very same file', True
        else:
            got = judge(r, c, known, by_title, folder, system['Name'])
        if not got:
            rest += not c['Match']
            continue
        out.append(_line(system['Folder'], folder, r, got, drop_homebrew))
    return out, rest


def look_discs(system, root, drop_homebrew=False):
    """Disc games by their names only: homebrew. (Their databases go by the contents of every track.)"""
    from . import clean_roms as R
    folder = os.path.join(root, system['Folder'])
    _, there = _rows(folder)
    return [_line(system['Folder'], folder, r, (HOMEBREW, '', 'By its name', None), drop_homebrew) for r in there
            if not r.get('NoIntro') and homebrew(R.stem(R.leaf(r['Source'] or r['Output'])), system['Name']) and not C.keep_title(R.stem(R.leaf(r['Output'])))], 0


def _line(name, folder, r, got, drop_homebrew):
    from . import clean_roms as R
    rel = R.rel_out(r['Output'], folder)
    return {'System': name, 'File': rel, 'Type': got[0], 'Same': got[1], 'Why': got[2], 'Source': R.leaf(r['Source'] or ''), 'Region': r.get('Region') or '',
            'Size': os.path.getsize(os.path.join(folder, rel)), 'Ticked': 'X' if (drop_homebrew if got[3] is None else got[3]) else ''}


def look(root, only=(), drop_homebrew=False, steps=False):
    from . import clean_discs as D
    from . import clean_roms as R
    R.FP = R.FP or R.Fingerprints(os.path.join(C.REPORT_DIR, 'fingerprints.tsv'))
    out, rest = [], 0
    for how, s in sorted([(look_system, s) for s in R.SYSTEMS if s['Kind'] not in ('cart', 'whdload')] + [(look_discs, s) for s in D.SYSTEMS], key=lambda x: C.system_rank(x[1]['Name'])):
        if only and s['Name'] not in only or not os.path.isfile(os.path.join(root, s['Folder'], '_cleanup report.csv')):
            continue
        if steps:
            say(f"  Step: {s['Folder']}")
        try:
            rows, more = how(s, root, drop_homebrew)
        except (RuntimeError, OSError) as e:   # (no database, a report that can't be read)
            warn(f"{s['Folder']}: {e}")
            continue
        out += rows
        rest += more
        if rows:
            say(f"  {s['Folder']}: " + ', '.join(f'{sum(r["Type"] == t for r in rows):,} {t.lower()}' for t in TYPES if any(r['Type'] == t for r in rows)))
    R.FP.save()
    return out, rest


# ------------------------------------------------------------------ moving
def review_folder(root):
    from .host import beside
    return beside(root, 'to review')


def move(root, rows):
    """Moves these files (rows of the list) out of the collection. Returns how many went."""
    from . import clean_roms as R
    top, went, book = review_folder(root), 0, []
    for name in dict.fromkeys(r['System'] for r in rows):
        folder = os.path.join(root, name)
        report, there = _rows(folder)
        here = {R.rel_out(r['Output'], folder).lower(): r for r in there}
        leaving = {r['File'].lower() for r in rows if r['System'] == name}
        gone = set()
        for r in (r for r in rows if r['System'] == name):
            row, same = here.get(r['File'].lower()), r.get('Same')
            if not row:
                continue   # (gone already)
            if same and (same.lower() in leaving or not os.path.isfile(os.path.join(folder, same))):
                warn(f"{r['File']} stays: {same} would not be there without it")
                continue
            src, to = os.path.join(folder, r['File']), os.path.join(top, r['Type'], name)
            dst, n = os.path.join(to, os.path.basename(r['File'])), 2
            while os.path.exists(dst):
                a, b = os.path.splitext(os.path.join(to, os.path.basename(r['File'])))
                dst, n = f'{a} [{n}]{b}', n + 1
            try:
                C.mkdir(to)
                RW.moved(src, dst)
                os.rename(src, dst)
            except OSError as e:
                warn(f"{r['File']} could not be moved: {e}")
                continue
            gone.add(id(row))
            went += 1
            book.append([r['Type'], name, r['File'], src, dst, same or ''])
            _art(folder, os.path.splitext(r['File'])[0], os.path.splitext(same)[0] if same else '', to)
        if gone:
            # (as in every run: the report says what is in the collection now)
            C.write_csv(os.path.join(folder, '_cleanup report.csv'), [x for x in report if id(x) not in gone], list(report[0]))
            say(f'  {name}: {C.many(len(gone), "file")} moved')
    if book:
        path = os.path.join(top, '_list.csv')
        new = not os.path.exists(path)
        with open(path, 'a', encoding='utf-8-sig' if new else 'utf-8', newline='') as f:
            w = csv.writer(f)
            if new:
                w.writerow(['Type', 'System', 'File', 'Was in', 'Is in now', 'Same as (stays)'])
            w.writerows(book)
    return went


def _art(folder, old, twin, to):
    """Its cover goes to the game that stays when that one has none, otherwise along."""
    art = os.path.join(folder, 'Cover Art')
    a = os.path.join(art, old + '.png')
    if not os.path.isfile(a):
        return
    b = os.path.join(art, twin + '.png') if twin else ''
    if b and not os.path.exists(b):
        RW.renamed(a, b)
    else:
        b = os.path.join(to, 'Cover Art', os.path.basename(old) + '.png')
        if os.path.exists(b):
            return
        C.mkdir(os.path.dirname(b))
        RW.moved(a, b)
    try:
        os.rename(a, b)
    except OSError:
        pass


def run(a):
    C.require_target()
    C.apply_dat_options(a)
    root = C.CURATED_ROOT
    if a.move:
        with open(a.move, encoding='utf-8') as f:
            want = {(s, n.lower()) for s, n in json.load(f)}
        rows = [r for r in (C.read_csv(LIST) if os.path.isfile(LIST) else []) if (r['System'], r['File'].lower()) in want]
        if not rows:
            raise SystemExit('None of those games are on the list any more: look for strays again.')
    else:
        rows, rest = look(root, [x.upper() for x in C.split_list(a.only)], a.drop_homebrew, a.steps)
        C.mkdir(C.REPORT_DIR)
        C.write_csv(LIST, rows, COLUMNS)
        say(f"{C.many(len(rows), 'stray')} in {root}" + (f'. The databases do not know {rest:,} other files either, and nothing is odd about those: they stay.' if rest else ''))
        if not a.move_all:
            if rows:
                say(f'The list: {LIST}')
            return 0
        kinds = [x.strip().lower() for t in a.type or () for x in t.split(',')]
        rows = [r for r in rows if (r['Type'].lower() in kinds if kinds else r['Ticked'])]
        if kinds and set(kinds) - {t.lower() for t in TYPES}:
            raise SystemExit('--type is one of: ' + ', '.join(TYPES))
    went = move(root, rows)
    say(f"{C.many(went, 'file')} moved to {review_folder(root)}" if went else 'Nothing was moved.')
    if went and any(r['Type'] == HOMEBREW for r in rows) and not a.drop_homebrew:
        say('  Homebrew can come back with the next games you add, unless you tick it under "Also leave out" (Rules tab).')
    return 0


def add_parser(sub):
    p = sub.add_parser('strays', help="Find files in the collection that don't belong there.", description=__doc__, formatter_class=__import__('argparse').RawDescriptionHelpFormatter)
    p.add_argument('--only', action='append', default=[], help='Only these systems, e.g. GB,GBA (default all).')
    p.add_argument('--move', metavar='LIST', help=__import__('argparse').SUPPRESS)   # (the window: a file with what was ticked)
    p.add_argument('--steps', action='store_true', help=__import__('argparse').SUPPRESS)
    p.add_argument('--move-all', action='store_true', help='Move them out as well: those the list has ticked (Same game twice and Not a game; Homebrew with --drop-homebrew), or every one of --type.')
    p.add_argument('--type', action='append', help='With --move-all: only this kind, e.g. "Same game twice" (repeat it for more).')
    p.add_argument('--drop-homebrew', action='store_true', help='You leave out homebrew: tick that too.')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p
