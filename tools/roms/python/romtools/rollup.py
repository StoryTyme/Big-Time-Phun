"""The box at the end of a run's log: what was added and replaced, what needs a look, and what went to cold storage. Always the last thing.

What was added, replaced and taken out comes from Rewind's record of the run (the files that are there now and were not before), so it is
what really happened. The steps add what only they know (which game took the place of which, a download that isn't finished, a step that
failed) with note(); they are programs of their own, so it goes by small files in a folder the first of them makes (ROM_ROLLUP)."""
import glob
import json
import os
import re
import shutil
import sys
import time
import unicodedata

from . import common as C

VAR, OFF = 'ROM_ROLLUP', 'off'
TITLE = 'W H A T   C H A N G E D'   # (the run failed, or was stopped)
LOOK = 'L O O K   W H A T   B O F F O   D I D !'   # (it went well, and something needs a look)
CLEAR = 'S T A G E   C L E A R !'   # (when all went well and nothing needs a look)
TITLES = TITLE, LOOK, CLEAR
WIDE = 58   # between the bars, one space of it at each side. (3 * n - 2, so that the little stars above and under it come out even)
FIRST = 6   # so many names of a system, when there are many
NAMES = 24   # all of them, when there are no more than this
# the runs that end with it; a preview and what a host does by itself don't
ENDS = {'update', 'clean-roms', 'clean-discs', 'clean-arcade', 'find-missing', 'free-homebrew', 'import-links', 'add-hacks', 'remove-collection', 'wipe',
        'cold-storage', 'cover-art', 'export'}
STEPS = {'cold-storage': 'Cold storage', 'cover-art': 'Cover art', 'free-homebrew': 'Free homebrew', 'import-links': 'Importing links', 'export': 'The export',
         'remote': 'The server', 'add-hacks': 'ROM hacks', 'sort-sources': 'Sorting'}
DISC = re.compile(r'\s*\(Dis[ck] \d+\)', re.I)


def begin(a):
    """At the start of a command. True: this is the run that tells it all at its end."""
    now = os.environ.get(VAR)
    if now and (now == OFF or os.path.isdir(now)):
        return False
    ends = a.command in ENDS or a.command == 'remote' and getattr(a, 'action', '') in ('push', 'pull')
    if not ends or getattr(a, 'plan', False) or getattr(a, 'mode', '') == 'plan' or getattr(a, 'list_acquired', False):
        if a.command != 'gui':
            os.environ[VAR] = OFF
        return False
    top = os.path.join(C.USER_DIR, 'rollup')
    try:
        for d in glob.glob(os.path.join(top, '*')):   # (of a run that was cut short)
            if time.time() - os.path.getmtime(d) > 3 * 86400:
                shutil.rmtree(d, ignore_errors=True)
        d = os.path.join(top, f'{time.time_ns()}-{os.getpid()}')
        os.makedirs(d)
    except OSError:
        os.environ[VAR] = OFF
        return False
    os.environ[VAR] = d
    return True


def note(kind, **more):
    """Something for the box. Never in the way of a run."""
    d = os.environ.get(VAR, OFF)
    if d == OFF:
        return
    try:
        with open(os.path.join(d, f'{os.getpid()}.txt'), 'a', encoding='utf-8', errors='surrogatepass', newline='\n') as f:
            f.write(json.dumps(dict(more, Kind=kind)) + '\n')
    except (OSError, TypeError, ValueError):
        pass


def look(text):
    note('look', Text=text)


def error(command, e, only=''):
    """A step that failed: e is its exception, or what it said."""
    text = str(e)
    if isinstance(e, OSError) and e.filename:
        drive = os.path.splitdrive(str(e.filename))[0]
        text = f'drive {drive} is not there' if drive and not os.path.isdir(drive + os.sep) else f'{e.strerror or e}: {e.filename}'
    note('error', Command=command, Only=only, Text=text.strip().split('\n')[0])


def _read(d):
    out = []
    for f in sorted(glob.glob(os.path.join(d, '*.txt')), key=os.path.getmtime):
        with open(f, encoding='utf-8', errors='surrogatepass') as x:
            for line in x:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


def changed(p):
    """Rewind's record of the run, as a note."""
    from . import rewind as RW
    if not p or p is True:
        return
    renamed = {g[3][1:] for g in p['Gone'] if g[3].startswith('>')}
    note('changed', New=[f[0] for f in RW.games(p['New']) if f[0] not in renamed], Gone=[g[0] for g in RW.games(p['Gone']) if not g[3].startswith('>')],
         Art=sum('/Cover Art/' in f[0] and not f[0].lower().endswith('.csv') for f in p['New']), Lost=len(RW.lost(p)))


# ------------------------------------------------------------------ what it says
def _titles(root):
    """{the name of an arcade set: the title of its game}"""
    try:
        return {r['Set'].lower(): '' if re.match('BIOS|samples', r.get('Reason') or '') else r['Title'] or r['Set'] for r in C.read_csv(os.path.join(root, 'Arcade', '_cleanup report.csv')) if r.get('Set')}
    except (OSError, KeyError, ValueError):
        return {}


def games(files, titles):
    """{system: [names]}: the discs of one game are one game."""
    out = {}
    for f in files:
        system, _, rest = f.partition('/')
        name = DISC.sub('', os.path.splitext(rest.rsplit('/', 1)[-1])[0])
        if system == 'Arcade':
            name = titles.get(name.lower(), name)
            if not name:   # (a BIOS or sound samples: needed by a game, not one itself)
                continue
        out.setdefault(system, {})[name] = 1
    return {s: sorted(ns, key=str.lower) for s, ns in sorted(out.items(), key=lambda x: C.system_rank(x[0]))}


def count(n, one, many=''):
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def gather(notes, root, code=0):
    """Everything the box says: {'Head', 'Systems': [(system, [what])], 'Added', 'Replaced', 'Out', 'Look', 'Cold'}."""
    of = lambda kind: [n for n in notes if n['Kind'] == kind]
    titles = _titles(root) if root else {}
    swaps, swapped_in, swapped_out = {}, set(), set()
    new, gone = [f for n in of('changed') for f in n['New']], [f for n in of('changed') for f in n['Gone']]
    for n in of('swap'):
        was = lambda x: DISC.sub('', os.path.splitext(x.replace('\\', '/').rsplit('/', 1)[-1])[0])
        a, b, t = was(n['Old']), was(n['New']), titles if n['System'] == 'Arcade' else {}
        swaps.setdefault(n['System'], {})[(t.get(a.lower(), a), t.get(b.lower(), b))] = 1
        swapped_out.add((n['System'], a.lower()))
        swapped_in.add((n['System'], b.lower()))
    key = lambda f: (f.partition('/')[0], DISC.sub('', os.path.splitext(f.rsplit('/', 1)[-1])[0]).lower())
    added, out = games([f for f in new if key(f) not in swapped_in], titles), games([f for f in gone if key(f) not in swapped_out], titles)
    same = {(s, x) for s in added for x in added[s]} & {(s, x) for s in out for x in out[s]}   # (written again: packed anew, or another file type)
    for d in (added, out):
        for s in list(d):
            d[s] = [x for x in d[s] if (s, x) not in same]
            if not d[s]:
                del d[s]
    counts = lambda d: sum(map(len, d.values()))
    a, r, o, art = counts(added), counts(swaps), counts(out), sum(n['Art'] for n in of('changed'))
    head = ', '.join([f"Added {count(a, 'game')}"] * bool(a) + [f"{'replaced' if a else 'Replaced'} {count(r, 'game') if not a else f'{r:,}'}"] * bool(r)
                     + [f"{'took out' if a or r else 'Took out'} {count(o, 'game') if not a and not r else f'{o:,}'}"] * bool(o))
    lines = [head] if head else []
    had = sum(n['N'] for n in of('had'))
    names = [x for n in of('had') for x in n['Names']]
    from .tally import summed
    if had and len(names) == had and had <= 3:
        lines.append(f"Already in your collection: {', '.join(names)}")
    elif had and not of('tally'):
        lines.append(f"{count(had, 'file')} you got: in your collection already")
    sums = summed(of('tally'))
    if sums:
        lines.append(sums)
    if art:
        lines.append(f"Cover art: {count(art, 'new picture')}")
    lines += [n['Text'] for n in of('sent')]
    sent, went = {}, {}
    for n in of('sent'):
        sent.update(n.get('Systems') or {})
        went.update(n.get('Names') or {})
    if not lines and not of('cold') and not of('error') and not code:
        lines = ['Nothing new this time.']
    elif not head and not of('sent') and of('changed') + of('had') + of('tally'):
        lines.insert(0, 'No new games this time.')
    systems = [(s, [f'{len(d[s]):,} {w}' for d, w in ((added, 'added'), (swaps, 'replaced'), (out, 'taken out')) if d.get(s)])
               for s in sorted({*added, *swaps, *out}, key=C.system_rank)]
    looks, cold = [n['Text'] for n in of('look')], []
    for n in of('cold'):
        cold += n['Lines']
    for n in of('error'):
        if n['Command'] == 'cold-storage':
            cold = ['failed: ' + n['Text']]
        else:
            looks.append(f"{n['Only'] or STEPS.get(n['Command'], 'A step')} failed: {n['Text']}")
    lost = sum(n['Lost'] for n in of('changed'))
    if lost:
        looks.append(f"{count(lost, 'deleted file')} did not fit in Rewind's space, so {'it' if lost == 1 else 'they'} can't be brought back")
    if code == 130:
        looks.insert(0, 'Stopped before the end')
    elif code and not looks and not (cold and cold[0].startswith('failed')):
        looks.append('Something failed: see the messages above')
    warned = len(of('warned'))
    if warned and not looks:
        looks.append(f"{count(warned, 'warning')} on the way: see the messages above")
    return {'Head': lines, 'Sent': [(s, [f'{g:,} sent'] * bool(g) + [count(p, 'picture')] * bool(p)) for s, (g, p) in sorted(sent.items(), key=lambda x: C.system_rank(x[0]))],
            'Went': {s: sorted({DISC.sub('', x): 1 for x in went[s]}, key=str.lower) for s in sorted(went, key=C.system_rank) if went[s]}, 'Systems': systems, 'Added': added, 'Replaced': {s: [f'{x} -> {y}' if x != y else x for x, y in sorted(v)] for s, v in swaps.items()}, 'Out': out,
            'Look': list(dict.fromkeys(looks)), 'Cold': cold}


# ------------------------------------------------------------------ the box
def width(text):
    """How many letters wide it stands in a list of fixed letters: a Japanese one takes two, an accent of its own none."""
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in text)


def cut(text, wide):
    if width(text) <= wide:
        return text
    while width(text) > wide - 3:
        text = text[:-1]
    return text.rstrip() + '...'


def wrap(text, wide, more=2):
    """Lines of at most that width; the next ones start a little further on."""
    out, line = [], ''
    for word in text.split(' '):
        ahead = ' ' * more if out else ''
        if line and width(ahead + line + ' ' + word) > wide:
            out.append(ahead + line)
            line = word
        else:
            line = f'{line} {word}' if line else word
    return [cut(x, wide) for x in out + [(' ' * more if out else '') + line]]


def _listed(d, all_):
    """The names of each system under its own, and how many lines were left out."""
    out, left = [], 0
    for s, names in d.items():
        show = names if all_ or len(names) <= FIRST + 1 else names[:FIRST]
        out.append(f'  {s}')
        out += [cut(f'    {x}', WIDE - 4) for x in show]
        if len(show) < len(names):
            out.append(f'    ... and {len(names) - len(show):,} more')
            left += len(names) - len(show)
    return out, left


def parts(g):
    """(the blocks of lines between the dividers, were names left out?)"""
    room, blocks, left = WIDE - 4, [], 0
    first = [x for t in g['Head'] for x in wrap(t, room)]
    if g['Systems']:
        wide = max(16, max(width(s) for s, _ in g['Systems']) + 2)
        first += [''] + [f"{s}{' ' * (wide - width(s))}" + ''.join(f'{w:<15}' for w in ws).rstrip() for s, ws in g['Systems']]
    if first:
        blocks.append(first)
    if g['Sent']:
        wide = max(16, max(width(s) for s, _ in g['Sent']) + 2)
        blocks.append(['To the device'] + [f"  {s}{' ' * (wide - width(s))}" + ''.join(f'{w:<15}' for w in ws).rstrip() for s, ws in g['Sent']])
    for name, d in (('Sent', g['Went']), ('Added', g['Added']), ('Replaced', g['Replaced']), ('Taken out', g['Out'])):
        if d:
            lines, n = _listed(d, sum(map(len, d.values())) <= NAMES)
            blocks.append([name] + lines)
            left += n
    if g['Look']:
        shown = g['Look'] if len(g['Look']) <= 9 else g['Look'][:8]
        blocks.append(['Needs a look'] + ['  ' + x for t in shown for x in wrap(t, room - 2)] + ([f"  ... and {len(g['Look']) - 8} more: see above"] if len(shown) < len(g['Look']) else []))
    if g['Cold']:   # (always the last one)
        wide = 16
        lines = [x for t in g['Cold'] for x in wrap(t, room - wide, 0)]
        blocks.append([('Cold storage' if i == 0 else '').ljust(wide) + x for i, x in enumerate(lines)])
    return blocks, left


def draw(blocks, title=TITLE, plain=False):
    """The box. Every line has exactly two real stars, so a font that draws them wider shifts them all alike. plain: for a screen that
    only knows simple letters."""
    star, h, v, tl, tr, bl, br, l, r, dl, dr, d = '*=|++++++++-' if plain else '\u2605\u2550\u2551\u2554\u2557\u255a\u255d\u2560\u2563\u255f\u2562\u2500'
    edge = star + '  *' * ((WIDE + 2) // 3) + '  ' + star
    row = lambda text: f"{star} {v}  {text}{' ' * (WIDE - 2 - width(text))}{v} {star}"
    bar = lambda a, x, b: f'{star} {a}{x * WIDE}{b} {star}'
    out = [edge, bar(tl, h, tr), f"{star} {v}{title.center(WIDE)}{v} {star}", bar(l, h, r)]
    for i, b in enumerate(blocks):
        out += ([bar(dl, d, dr)] if i else []) + [row(x) for x in b]
    return out + [bar(bl, h, br), edge]


def tell(code, root=''):
    """The end of the run: the box, in the log and on the screen."""
    from . import runlog
    d = os.environ.pop(VAR, OFF)
    if d == OFF:
        return
    try:
        notes = _read(d)
        g = gather(notes, root, code)
        blocks, left = parts(g)
        if left:   # (every name, in the log file only)
            full = []
            for name, x in (('Added', g['Added']), ('Replaced', g['Replaced']), ('Taken out', g['Out'])):
                full += [f'{name}: {s}: {n}' for s, ns in x.items() for n in ns]
            runlog.only('\nEvery game this run added, replaced or took out:\n' + '\n'.join('  ' + x for x in full))
        title = TITLE if code or any(n['Kind'] == 'error' for n in notes) else LOOK if g['Look'] else CLEAR
        text = '\n'.join(draw(blocks, title))
        try:
            text.encode(getattr(sys.stdout, 'encoding', None) or 'ascii')
        except (UnicodeEncodeError, LookupError):
            text = '\n'.join(draw(blocks, title, plain=True)).encode('ascii', 'replace').decode()
        print('\n' + text, flush=True)
    except Exception as e:   # (a box is never worth a failed run)
        C.warn(f'The summary of this run could not be made ({e})')
    finally:
        shutil.rmtree(d, ignore_errors=True)
