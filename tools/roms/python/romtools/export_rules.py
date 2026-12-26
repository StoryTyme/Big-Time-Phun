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
PART_OF = {'32X': 'MD', 'SGX': 'PCE', 'FBNEO': 'ARCADE', 'MAME': 'ARCADE'}
RATINGS_DAYS = 30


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


def choose(source, files, kinds, top, always=(), reasons=None, quiet=False):
    """files: {system of the export's list: (its folder, [files])}. Returns the same with only the files the device takes,
    saying what was left out. always: files that go along whatever the rules say; reasons: a dict that gets why the rules
    leave out each file (those in always too)."""
    if not kinds and not top:
        return files
    from .pull import Here
    C.CURATED_ROOT = source
    a = SimpleNamespace(**{opt: k in kinds for k, opt in KINDS.items()}, drop_all=False, drop_hacks=False, keep_title=[], keep_title_file=None)
    C.apply_keep_options(a)
    by_sys = {}
    for name in files:
        by_sys.setdefault(PART_OF.get(name, name), []).append(name)
    out, ranks, lb = {}, None, None
    for sys_, names in by_sys.items():
        rows = _report(source, sys_)
        games = {n: [_game(sys_, files[n][0], f, rows, 'regions' in kinds) for f in files[n][1]] for n in names}
        total = sum(map(len, games.values()))
        why = {}
        if kinds and total:
            here = Here(sys_, a)
            for g in (g for n in names for g in games[n] if g['Type'] not in ('BIOS', 'Samples')):
                r = here.rule(g)
                if r:
                    why[g['File']] = r
        ruled = len(why)
        rated = False
        if top and total:
            from . import top_games as T
            if ranks is None:
                say('  Ratings, for the best games of each system:')
                ranks, k, lb = tempfile.mkdtemp(prefix='romtools-ranks-'), T.keys(), T.launchbox(RATINGS_DAYS)
                os.environ['ROM_TOP_RANKS'] = ranks
            res = T.rank(sys_, lb, k, RATINGS_DAYS, min_votes=None, fill=True)
            rated = bool(res['Games'])
            if rated:
                T.write_ranks(ranks, sys_, top, res)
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
        if total and not quiet:
            say(f"  {sys_}: {total - len(why)} of {total} games for this device"
                + (f" ({ruled} left out by its rules" + (f', {len(why) - ruled} not in its top {top}' if rated else '') + ')' if why else '')
                + (f'; {len(ours)} kept as its exceptions' if ours else ''))
    if ranks:
        import shutil
        os.environ.pop('ROM_TOP_RANKS', None)
        shutil.rmtree(ranks, ignore_errors=True)
    return {n: out[n] for n in files}
