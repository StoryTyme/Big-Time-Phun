"""What should I play next, and what should I get next? The picking, without a window (nextwin.py has those): games from your own collection
to play, and games from its missing lists for the wish list. Everything is read from what is on this computer; nothing is downloaded."""

import datetime as dt
import json
import os
import random
import re

from . import common as C
from . import genres as G
from . import picklists as P
from .common import I, say

ALL = 'All systems'
BEST, CHANCE = 'Best rated', 'Pure chance'
MOST = 10                                  # games at a time, on the command line
KEEP = 60                                  # what was suggested lately, and isn't again for a while
MEMORY = 'next-games.json'                 # {'Play': [lately], 'Get': [lately], 'Never': [not to be suggested]}
WISHES = 'wish-list.csv'
WISH_COLUMNS = ['System', 'Game', 'Name', 'Region', 'Type', 'Added']
NOT_GAMES = re.compile(r'\.(txt|nfo|diz|pdf|html?|md|xml|json|dat|csv|png|jpe?g|gif|bmp|sav|srm|state\d*|rtc|cfg|ini|ips|bps|ups|xdelta|vcdiff|cue|m3u|sbi)$', I)


# ------------------------------------------------------------------ what it remembers
def _memory():
    try:
        with open(os.path.join(C.USER_DIR, MEMORY), encoding='utf-8') as f:
            x = json.load(f)
    except (OSError, ValueError):
        x = {}
    x = x if isinstance(x, dict) else {}
    return {k: [t for t in x.get(k) or [] if isinstance(t, str)] if isinstance(x.get(k), list) else [] for k in ('Play', 'Get', 'Never')}


def _remember(m):
    try:
        C.mkdir(C.USER_DIR)
        path = os.path.join(C.USER_DIR, MEMORY)
        with open(path + '.part', 'w', encoding='utf-8') as f:
            json.dump(m, f, indent=1)
        C.replace(path + '.part', path)
    except OSError:
        pass   # (then it may come up again)


def never(row, on=True):
    """Doesn't suggest this game to play any more (on False: it may again)."""
    m = _memory()
    m['Never'] = [k for k in m['Never'] if k != row['Key']] + ([row['Key']] if on else [])
    _remember(m)


# ------------------------------------------------------------------ the games
def system_of(folder):
    """'Game Boy' -> 'GB', or None."""
    from .update import ARC, CART, DISC
    return next((s for m in (CART, DISC, ARC) for s, f in m.items() if f.lower() == folder.lower()), None)


def folders(target, kind='play'):
    """The systems to choose from: those of the collection, or those with a list of missing games."""
    return P.systems(target, 'missing' if kind == 'get' else 'games')


def key_of(folder, title):
    return f'{folder}/{C.top_key(title)}'


def _row(folder, title, **more):
    return dict({'System': folder, 'Game': C.move_article(title), 'Key': key_of(folder, title), 'Name': '', 'Region': '', 'Type': 'Game', 'Path': '', 'Where': '', 'Year': '', 'Genre': ''}, **more)


def _arcade(target, folder):
    d = os.path.join(target, folder)
    have = {f.lower() for f in P.export_files(d)}
    out = {}
    for r in C.read_csv(os.path.join(d, P.REPORT_FILE)):
        rel = '/'.join(re.split(r'[\\/]', r.get('Output') or '')[-2:])
        if rel.lower() in have and (r.get('Action') or '').startswith('kept') and r.get('Genre') not in ('BIOS', 'Samples') and r.get('Game'):
            title = P.title_of(r['Game'] + '.x')
            out.setdefault(key_of(folder, title), _row(folder, title, Name=r.get('Set') or os.path.splitext(rel)[0].split('/')[-1], Path=rel, Year=r.get('Year') or '',
                                                       Said=r.get('Genre') or ''))
    return list(out.values())


def owned(target, only=ALL):
    """The games there are to play, one row for each (whatever its versions and discs)."""
    out = []
    for folder in folders(target) if only == ALL else [only]:
        try:
            if system_of(folder) == 'ARCADE':
                out += _arcade(target, folder)
                continue
            here = {}
            for rel in P.export_files(os.path.join(target, folder)):
                parts, hack = rel.split('/'), rel.startswith('Hacks/')
                if NOT_GAMES.search(rel) or '[BIOS]' in rel:
                    continue
                leaf = parts[1] if hack and len(parts) > 2 else os.path.splitext(parts[-1])[0]   # (a hack in a folder of its own is one game)
                title = P.title_of(leaf + '.x') or leaf
                r = _row(folder, title, Name=leaf, Path=rel, Type='Hack' if hack else 'Game')
                if r['Key'] not in here or here[r['Key']]['Type'] == 'Hack' and not hack:
                    here[r['Key']] = r
            out += here.values()
        except OSError:
            continue
    return out


def missing(target, only=ALL):
    """The games of the missing lists, one row for each title, without those you have in another version."""
    out = []
    for folder in folders(target, 'get') if only == ALL else [only]:
        here = {}
        try:
            rows = P.load_missing(os.path.join(target, folder))
        except (OSError, ValueError):
            continue
        for x in rows:
            title = P.title_of((x['Game'] or x['Name']) + '.x') or x['Name']
            r = _row(folder, title, Name=x['Name'], Region=x['Region'], Type=x['Type'], Where=x['Where'])
            if r['Key'] not in here or r['Where'] == C.WHERE_SETS != here[r['Key']]['Where']:
                here[r['Key']] = r
        have = {r['Key'] for r in owned(target, folder) if r['Type'] != 'Hack'} if here else ()
        out += (r for k, r in here.items() if k not in have)
    return out


# ------------------------------------------------------------------ how good they are
_rated, _years = {}, {}


def _index(platforms, names):
    out = {}
    for of in (lambda e: [e[0]], lambda e: e[3]):   # (its own name first: another game may have it as another name)
        for p in names:
            for e in platforms.get(p, []):
                for n in of(e):
                    out.setdefault(C.top_key(P.title_of(n + '.x')), e)
    out.pop('', None)
    return out


def ratings(folder):
    """{title key: its LaunchBox entry} of a system."""
    from . import top_games as T
    sys_ = system_of(folder)
    key = (sys_, C.O.dat_dir)
    if key not in _rated:
        _rated[key] = _index(G._platforms(), T.SOURCES[sys_][0]) if sys_ in T.SOURCES else {}
    return _rated[key]


def _shipped_years(folder):
    """The same from the ratings that came with the tools: the ones made here before 2.20.0 have no years."""
    from . import top_games as T
    if not _years:
        path = os.path.join(C.SEED_DIR, T.SEED_RATINGS)
        try:
            _years['*'] = T.read_launchbox(path)['Platforms'] if os.path.exists(path) and path != T.ratings_file() else {}
        except (OSError, ValueError, IndexError):
            _years['*'] = {}
    sys_ = system_of(folder)
    if sys_ not in _years:
        _years[sys_] = _index(_years['*'], T.SOURCES[sys_][0]) if sys_ in T.SOURCES else {}
    return _years[sys_]


def _entry(row):
    return ratings(row['System']).get(row['Key'].partition('/')[2]) if row['Type'] != 'Hack' else None


def score(entry):
    """A few high votes count for less than many."""
    return (entry[1] * entry[2] + 3.2 * 10) / (entry[2] + 10)


def draw(rows, count, lean=BEST, dice=random):
    """count of the rows. Best rated: the higher on the list of ratings, the likelier (mostly one of the first hundred);
    games nobody rated only when there are no others."""
    if lean != BEST:
        return dice.sample(rows, min(count, len(rows)))
    known, unknown = [], []
    for r in rows:
        e = _entry(r)
        if e and e[2] >= 3:
            known.append((-score(e), r['Key'], r))
        else:
            unknown.append(r)
    known = [r for _, _, r in sorted(known, key=lambda x: x[:2])]
    out = []
    while known and len(out) < count:
        out.append(known.pop(dice.choices(range(len(known)), [(i + 25) ** -2 for i in range(len(known))])[0]))
    return out + dice.sample(unknown, min(count - len(out), len(unknown)))


def details(row):
    """Gives a row its Genre, Year and Rating, as far as they are known."""
    sys_, e = system_of(row['System']), _entry(row)
    if row['Type'] == 'Hack':
        row['Genre'] = 'Hack'
    else:
        g = G.of_system(sys_).of(row['Name'], row['Game'], row.get('Said') or '') if sys_ else [G.UNKNOWN]
        telling = [x for x in g if x not in ('Action', G.UNKNOWN, G.OTHER)] or [x for x in g if x == 'Action']   # (nearly all are action games too)
        row['Genre'] = telling[0] if telling else ''
        row['Genres'] = g
    row['Rating'] = f'{e[1]:.1f}' if e and e[2] >= 3 else ''
    if not re.match(r'^(19|20)\d\d$', row['Year']):
        old = _shipped_years(row['System']).get(row['Key'].partition('/')[2]) if e and not e[6] else None
        row['Year'] = e[6] if e and e[6] else old[6] if old else ''
    return row


def line(row, rated='rated ', between='   \u00b7   '):
    """'TurboGrafx-16 · Shooter · 1988 · rated 4.4 of 5'"""
    return between.join(x for x in (row['System'], row['Genre'], row['Year'], f"{rated}{row['Rating']} of 5" if row['Rating'] else '') if x)


def suggest(target, kind='play', only=ALL, lean=BEST, count=1, dice=random):
    """kind play: a game you have; get: games missing here that aren't on your wish list yet. Not the ones it came up with lately,
    unless there is nothing else."""
    m, slot = _memory(), 'Get' if kind == 'get' else 'Play'
    out_of_it = {key_of(w['System'], w['Game']) for w in read_wishes()} if kind == 'get' else set(m['Never'])
    rows = [r for r in (missing if kind == 'get' else owned)(target, only) if r['Key'] not in out_of_it]
    late = m[slot][-min(KEEP, max(0, len(rows) - count)):] if len(rows) > count else []
    new = [r for r in rows if r['Key'] not in late]
    got = draw(new if len(new) >= count else rows, count, lean, dice)
    if got:
        keys = [r['Key'] for r in got]
        m[slot] = ([k for k in m[slot] if k not in keys] + keys)[-KEEP:]
        _remember(m)
    return [details(r) for r in got]


# ------------------------------------------------------------------ the wish list
def wish_file():
    return os.path.join(C.USER_DIR, WISHES)


def read_wishes():
    if not os.path.exists(wish_file()):
        return []
    try:
        return [{k: r.get(k) or '' for k in WISH_COLUMNS} for r in C.read_any_csv(wish_file())[0] if r.get('Game') and r.get('System')]
    except (OSError, ValueError):
        return []


def _write_wishes(rows):
    C.mkdir(C.USER_DIR)
    C.write_csv(wish_file() + '.part', rows, WISH_COLUMNS)
    C.replace(wish_file() + '.part', wish_file())


def wish(row, on=True):
    """Puts a game on the wish list, or takes it off."""
    rows = [w for w in read_wishes() if key_of(w['System'], w['Game']) != row['Key']]
    if on:
        rows.append(dict({k: row.get(k, '') for k in WISH_COLUMNS}, Added=dt.date.today().isoformat()))
    _write_wishes(rows)


def came_true(target):
    """Takes the wishes off the list that are in the collection now, and returns them."""
    rows = read_wishes()
    systems = {w['System'] for w in rows} & set(folders(target))
    have = {r['Key'] for s in systems for r in owned(target, s) if r['Type'] != 'Hack'}
    got = [w for w in rows if key_of(w['System'], w['Game']) in have]
    if got:
        _write_wishes([w for w in rows if w not in got])
    return got


_there = {}


def servers_with(rows, remotes=None):
    """[(server, [(row, [its files there])])] of your own servers that have some of these games, going by the last list fetched from each."""
    from . import pull as PL
    from . import remote as RM
    out = []
    for r in RM.read_remotes() if remotes is None else remotes:
        path = PL.games_file(r)
        try:
            when = os.path.getmtime(path)
        except OSError:
            continue
        if _there.get(path, (0,))[0] != when:
            found = {}
            try:
                for x in C.read_csv(path):
                    if x.get('Type') not in ('Hack', 'BIOS', 'Samples') and x.get('Files'):
                        found.setdefault(key_of(x['System'], P.title_of(x['Game'] + '.x')), [f"{x['System']}/{p}" for p in x['Files'].split('|')])
            except (OSError, ValueError, KeyError):
                found = {}
            _there[path] = (when, found)
        has = [(row, _there[path][1][row['Key']]) for row in rows if row['Key'] in _there[path][1]]
        if has:
            out.append((r, has))
    return sorted(out, key=lambda x: -len(x[1]))


def all_of(has):
    """The games in what servers_with gave, each once."""
    return list({row['Key']: row for _, games in has for row, _ in games}.values())


def fewest(has):
    """Of what servers_with gave: the servers needed to get all of those games, the one with the most first."""
    out, got = [], set()
    while True:
        left = [(len({g['Key'] for g, _ in games} - got), -i) for i, (_, games) in enumerate(has)]
        n, i = max(left, default=(0, 0))
        if not n:
            return out
        out.append(has[-i])
        got |= {g['Key'] for g, _ in has[-i][1]}


def pull_text(has):
    """What the button that pulls them says."""
    from . import remote as RM
    some = fewest(has)
    return f'Pull {len(all_of(has)):,} from ' + (RM.title(some[0][0])[:16] if len(some) == 1 else f'{len(some)} servers')


# ------------------------------------------------------------------ the command
def add_parser(sub):
    p = sub.add_parser('next', help='What should I play next, and what should I get next? Picks games from your collection, or from its missing lists for your wish list.')
    p.add_argument('action', choices=['play', 'get', 'wishes', 'never'],
                   help='play: a game you have. get: games missing from your collection. wishes: your wish list. never: the games play leaves out.')
    p.add_argument('--target', default=C.CURATED_ROOT, help='Your collection (default: ROM_TARGET).')
    p.add_argument('--only', default='', metavar='SYSTEM', help='Only this system (GB, or Game Boy).')
    p.add_argument('--chance', action='store_true', help='Pure chance, instead of leaning towards the best rated.')
    p.add_argument('--count', type=int, default=0, help='How many games: 1 for play and 3 for get, unless you say otherwise.')
    p.add_argument('--wish', action='store_true', help='get: put them on your wish list too.')
    p.add_argument('--remove', default='', metavar='GAME', help='wishes, never: take this game off the list (part of its name will do).')
    p.set_defaults(func=run)
    return p


def _systems(text, kind, target):
    if not text:
        return ALL
    from .update import ARC, CART, DISC
    name = {**CART, **DISC, **ARC}.get(text.upper(), text)
    found = next((f for f in folders(target, kind) if f.lower() == name.lower()), None)
    if not found:
        raise SystemExit(f"'{text}' " + ('has no list of missing games here. Run romtools find-missing first.' if kind == 'get' else 'is not in this collection.'))
    return found


def run(a):
    if a.action == 'never':
        m = _memory()
        gone = [k for k in m['Never'] if a.remove and C.top_key(a.remove) in k.partition('/')[2]]
        if gone:
            m['Never'] = [k for k in m['Never'] if k not in gone]
            _remember(m)
        titles = {r['Key']: r['Game'] for r in owned(a.target)} if m['Never'] or gone else {}
        for k in gone:
            say(f"  May come up again: {titles.get(k, k.partition('/')[2])} ({k.partition('/')[0]})")
        say(f"  {len(m['Never'])} games that are never suggested to play" + (':' if m['Never'] else '.'))
        for k in m['Never']:
            say(f"    {titles.get(k, k.partition('/')[2])} ({k.partition('/')[0]})")
        return 0
    if a.action == 'wishes':
        for w in came_true(a.target):
            say(f"  Came true: {w['Game']} ({w['System']}) is in your collection now.")
        for w in read_wishes():
            if a.remove and C.top_key(a.remove) in C.top_key(w['Game']):
                wish({'Key': key_of(w['System'], w['Game'])}, False)
                say(f"  Off the list: {w['Game']} ({w['System']})")
        rows = read_wishes()
        say(f'  Your wish list: {len(rows)} games.' + ('' if rows else ' Add some with: romtools next get --wish'))
        there = {w['Key']: r for r, has in servers_with([dict(w, Key=key_of(w['System'], w['Game'])) for w in rows]) for w, _ in has}
        for w in sorted(rows, key=lambda w: (C.system_rank(w['System']), w['Game'].upper())):
            r = there.get(key_of(w['System'], w['Game']))
            say(f"    {w['Game']} ({w['System']})" + (f" - {r.get('Nickname') or r['Name']} has it" if r else ''))
        return 0
    if not a.target or not os.path.isdir(a.target):
        raise SystemExit('No collection chosen: give its folder with --target, or set ROM_TARGET.')
    only = _systems(a.only, a.action, a.target)
    if a.action == 'get' and not folders(a.target, 'get'):
        raise SystemExit('No lists of missing games in this collection yet: run romtools find-missing first.')
    rows = suggest(a.target, a.action, only, CHANCE if a.chance else BEST, max(1, min(MOST, a.count or (3 if a.action == 'get' else 1))))
    if not rows:
        say('  Nothing to suggest: ' + ('nothing is missing here, or it is all on your wish list.' if a.action == 'get' else 'no games here yet.'))
        return 0
    say('  What should I ' + ('get' if a.action == 'get' else 'play') + ' next?')
    for r in rows:
        about = line(r, between=' \u00b7 ')
        say(f"    {r['Game']}   ({about})" + (' - in your folders' if r['Where'] == C.WHERE_SETS else ''))
        if a.wish and a.action == 'get':
            wish(r)
    if a.wish and a.action == 'get':
        say(f'  On your wish list now ({len(read_wishes())} games).')
    for r, has in servers_with(rows) if a.action == 'get' else []:
        say(f"  {r.get('Nickname') or r['Name']} has: " + ', '.join(x['Game'] for x, _ in has))
    return 0
