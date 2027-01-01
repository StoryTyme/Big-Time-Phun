"""What a device is given of the collection: its own leave-out rules and "only the best-rated games" (export --leave-out,
--top; kept with a saved device). They decide only what an export copies: the collection never changes."""

import os
import re
import tempfile
from types import SimpleNamespace

from . import common as C
from .common import I, say, warn

# --leave-out's names, and the option of the build tools each one stands for
KINDS = {**{c.lower(): f'drop_{c.lower()}' for c in C.CATEGORIES}, 'multipacks': 'drop_multipacks', 'translations': 'drop_translations',
         'prototypes': 'drop_prototypes', 'unlicensed': 'drop_unlicensed', 'homebrew': 'drop_homebrew',
         'regions': 'only_regions'}   # regions: games of none of the regions in the order (--region-order)
# a system of the export's list -> the collection's system it is part of
PART_OF = {'32X': 'MD', 'SGX': 'PCE', 'MSX2': 'MSX', **dict.fromkeys(C.ARCADE_PARTS, 'ARCADE')}
RATINGS_DAYS = 30
DISCS = ['PS1', 'PS2', 'PSP', 'SAT', 'DC', 'PCECD', 'SCD', '3DO', 'NGCD', 'GC']


class Top:
    """How many of its best-rated games a device gets: base of every system, by of some systems (0: all of them)."""

    def __init__(self, base=0, by=None):
        self.base = max(0, int(base or 0))
        self.by = {k: int(n) for k, n in (by or {}).items() if int(n) != self.base}

    def of(self, sys_):
        return 0 if sys_ in C.NO_RATINGS else self.by.get(sys_, self.base)

    def __bool__(self):
        return bool(self.base or any(self.by.values()))

    def __str__(self):
        """As --top takes it."""
        return ','.join([str(self.base)] + [f'{k}={n}' for k, n in self.by.items()])

    def words(self):
        """'the best 50 games of each'; 'the best 50 of PS1 and PS2, 100 of SAT, every game of the rest'."""
        if not self.by:
            return f'the best {self.base} games of each' if self.base else 'every game you picked'
        num = {}
        for k, n in self.by.items():
            num.setdefault(n, []).append(k)
        some = [f"{n} of {' and '.join(filter(None, [', '.join(s[:-1]), s[-1]]))}" for n, s in sorted(num.items()) if n]
        whole = f"all of {', '.join(num[0])}" if 0 in num else ''
        rest = f'{self.base} of the rest' if self.base else 'every game of the rest'
        return 'the best ' + ', '.join(some + [rest] + [whole] * bool(whole)) if some or self.base else 'every game you picked'


def parse_top(value):
    """--top's value: 50 (of each system), PS1=50,SAT=25 (of those; the rest whole), discs=50 (every disc system), or both: 200,discs=50."""
    from .export_roms import LAYOUT
    known = {PART_OF.get(s['Name'], s['Name']) for s in LAYOUT}
    base, by = 0, {}
    for x in C.split_list([str(value if value is not None else '')]):
        k, eq, n = x.replace(':', '=').partition('=')
        k, n = (k.strip().upper(), n.strip()) if eq else ('', k.strip())
        k = PART_OF.get(k, k)
        if not n.isdigit():
            raise SystemExit(f"--top: '{x}' is not a number of games. Give one for every system (50; 0: all), or per system (PS1=50,SAT=25, or discs=50).")
        if k and k != 'DISCS' and k not in known:
            raise SystemExit(f"--top: unknown system '{k}'. Use: discs, {', '.join(sorted(known))}")
        if not k:
            base = int(n)
        elif k == 'DISCS':
            by.update((d, int(n)) for d in DISCS if d not in by)
        else:
            by.pop(k, None)
            by[k] = int(n)
    return Top(base, by)


def parse(values):
    """--leave-out's values as a list of KINDS names, in KINDS' order."""
    out = {str(v).strip().lower().replace('-', '') for v in C.split_list(values or [])} - {'', 'none'}
    if 'all' in out:
        out = {c.lower() for c in C.CATEGORIES} | {'multipacks'} | (out - {'all'})
    bad = sorted(out - set(KINDS))
    if bad:
        raise SystemExit(f"--leave-out: unknown kind '{bad[0]}'. Use: {', '.join(KINDS)}, all (every category) or none")
    return [k for k in KINDS if k in out]


def _report(source, sys_):
    """The build report's rows of a system's kept files: {file name in lower case (arcade: folder/file): row}."""
    from .update import folder
    d = os.path.join(source, os.path.basename(folder(sys_)))
    p, out = os.path.join(d, '_cleanup report.csv'), {}
    for x in C.read_csv(p) if os.path.exists(p) else []:
        if x.get('Output') and (x.get('Action') or '').startswith('kept'):
            parts = re.split(r'[\\/]', x['Output'])
            out['/'.join(parts[-2:]).lower() if sys_ == 'ARCADE' else parts[-1].lower()] = x
    return out


def _game(sys_, src_dir, path, rows, regions=False):
    """A file of the collection, as the rules know games (pull.py)."""
    from .remote import _kind
    rel = os.path.relpath(path, src_dir).replace(os.sep, '/')
    parts = rel.split('/')
    if sys_ == 'ARCADE':
        rel = os.path.basename(src_dir) + '/' + rel
        x = rows.get('/'.join(rel.split('/')[-2:]).lower()) or {}
        g = {'Game': x.get('Game') or os.path.splitext(parts[-1])[0], 'Type': x['Genre'] if x.get('Genre') in ('BIOS', 'Samples') else 'Arcade',
             'Genre': x.get('Genre') or '', 'Name': rel}
    else:
        x = rows.get(parts[-1].lower()) or {}
        game = re.sub(r'\s*\(Disc \d+[^)]*\)', '', os.path.splitext(parts[-1])[0], flags=I)
        g = {'Game': game, 'Genre': '', 'Name': x.get('NoIntro') or rel}
        g['Type'] = 'Hack' if parts[0] == 'Hacks' else _kind(x.get('NoIntro') or game)
    # (no region unless the device leaves some out: it takes any region the collection holds)
    return dict(g, Sys=sys_, Region=(x.get('Region') or '') if regions else '', Paths=[rel], File=path)


def _names(g):
    """The names a rating can know a game by; none for what is never ranked (hacks, packs)."""
    if g['Sys'] == 'ARCADE':
        return ['set:' + os.path.splitext(g['Paths'][0].split('/')[-1])[0], re.sub(r'\s*\(.*$', '', g['Game'])]
    title = re.sub(r'\s*[(\[].*$', '', g['Game']).strip()
    if g['Type'] == 'Hack' or C.is_compilation(title):
        return []
    return [title, re.sub(r'\s*\(.*$', '', g['Name']) if '/' not in g['Name'] else '']


def choose(source, files, kinds, top, always=(), reasons=None, quiet=False, known=None, told=None):
    """files: {system of the export's list: (its folder, [files])}. Returns the same with only the files the device takes,
    saying what was left out. always: files that go along whatever the rules say; reasons: a dict that gets why the rules
    leave out each file (those in always too); known: a dict that keeps what was read of each system, for a second call.
    told: a dict that gets how many were left out by the rules and by the top N; then nothing is said about it here."""
    top = top if isinstance(top, Top) else Top(top)
    if not kinds and not top:
        return files
    from .pull import Here
    C.CURATED_ROOT = source
    a = SimpleNamespace(**{opt: k in kinds for k, opt in KINDS.items()}, drop_all=False, drop_hacks=False, keep_title=[], keep_title_file=None)
    C.apply_keep_options(a)
    by_sys, known = {}, {} if known is None else known
    for name in files:
        by_sys.setdefault(PART_OF.get(name, name), []).append(name)
    out, ranks, lb = {}, None, None
    for sys_, names in by_sys.items():
        if quiet and any(files[n][1] for n in names):
            say(f'  Step: your rules for {sys_}')
        if sys_ not in known:
            known[sys_] = {'Rows': _report(source, sys_)}
        rows = known[sys_]['Rows']
        games = {n: [_game(sys_, files[n][0], f, rows, 'regions' in kinds) for f in files[n][1]] for n in names}
        total = sum(map(len, games.values()))
        why = {}
        if kinds and total:
            here = known[sys_]['Here'] = known[sys_].get('Here') or Here(sys_, a)
            said = known[sys_].setdefault('Said', {})
            for g in (g for n in names for g in games[n] if g['Type'] not in ('BIOS', 'Samples')):
                r = said[g['File']] if g['File'] in said else said.setdefault(g['File'], here.rule(g))
                if r:
                    why[g['File']] = r
        ruled = len(why)
        rated = False
        n_top = top.of(sys_)
        if n_top and total:
            from . import top_games as T
            if ranks is None:
                say('  Ratings, for the best games of each system:' if told is None else '  Looking up the ratings, for the best games of a system')
                ranks, k, lb = tempfile.mkdtemp(prefix='romtools-ranks-'), T.keys(), T.launchbox(RATINGS_DAYS)
                os.environ['ROM_TOP_RANKS'] = ranks
                T.WAIT_MOST[0] = 60   # (a site that has had enough of us doesn't hold up an export: it goes on without it)
            res = T.rank(sys_, lb, k, RATINGS_DAYS, min_votes=None, fill=True)
            rated = bool(res['Games'])
            if rated:
                T.write_ranks(ranks, sys_, n_top, res)
                C.top_pick(sys_, [g for n in names for g in games[n] if g['File'] not in why and g['Type'] not in ('BIOS', 'Samples')],
                           _names, lambda g, r: why.__setitem__(g['File'], r))
            else:
                warn(f'{sys_}: no ratings found, so all its games go to the device')
        if reasons is not None:
            reasons.update(why)
        ours = [f for f in why if f in always]
        ruled -= sum(1 for f in list(why)[:ruled] if f in always)
        for f in ours:
            del why[f]
        for n in names:
            out[n] = (files[n][0], [g['File'] for g in games[n] if g['File'] not in why])
        if told is not None:
            told['Rules'], told['Top'] = told.get('Rules', 0) + ruled, told.get('Top', 0) + len(why) - ruled
            told['Always'] = told.get('Always', 0) + len(ours)
        elif total and not quiet:
            say(f"  {sys_}: {total - len(why)} of {total} games for this device"
                + (f" ({ruled} left out by its rules" + (f', {len(why) - ruled} not in its top {n_top}' if rated else '') + ')' if why else '')
                + (f'; {len(ours)} always kept' if ours else ''))
    if ranks:
        import shutil
        os.environ.pop('ROM_TOP_RANKS', None)
        shutil.rmtree(ranks, ignore_errors=True)
    return {n: out[n] for n in files}
