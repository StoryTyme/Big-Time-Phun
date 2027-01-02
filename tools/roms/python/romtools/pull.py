"""Getting games from your own server (romtools remote games / remote pull).

  games   every game the server has, whether this collection has it, its genre and which rule here would leave it out
  pull    fetches the games this collection is missing, following this computer's rules; with --pick, exactly the ones
          picked, whatever the rules say: those go on this computer's exceptions, so they stay from then on.
          --genre narrows it to the games of these genres

What is fetched is added like any other game (take-in): identified, cleaned, named and put in its system's folder.
Nothing on the server changes.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import time

from . import common as C
from . import foldernames as FN
from . import genres as G
from . import remote as RM
from . import slow as SL
from . import takein as TI
from .common import I, say, warn

REPORT = '_cleanup report.csv'
GAMES_DIR = os.path.join(C.USER_DIR, 'server-games')
GAMES_COLS = ['System', 'Game', 'Region', 'Type', 'Genre', 'Here', 'Rule', 'Size', 'Name', 'Files']
HERE, NOT_HERE = 'In your collection', 'Not in your collection'
UNSURE = 'not in the game databases by its name'   # (only in folders that aren't a collection's)
SMALL = RM.SMALL
BATCH = 20 * 1024 ** 3   # fetched and added at a time, so a big pull needs little spare room and can be picked up where it stopped


def _safe(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .')


def games_file(r):
    return os.path.join(GAMES_DIR, _safe(r['Name']) + '.csv')


def refused_file(r):
    """Games fetched before that this computer's rules or clean-up then left out: {system/file: [size, why]}."""
    return os.path.join(GAMES_DIR, _safe(r['Name']) + ' left out.json')


def _refused(r):
    try:
        with open(refused_file(r), encoding='utf-8') as f:
            x = json.load(f)
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        return {}


def _title(name):
    return re.sub(r'\s*[(\[].*$', '', name).strip()


def parents_of(sys_):
    """{No-Intro name in lower case: its game (all its versions share it)} of one system."""
    from . import find_missing as F
    out = {}
    for d in next((s['Dats'] for s in F.SYSTEMS if s['Name'] == sys_), []):
        try:
            out.update({g['Name'].lower(): f"{d}|{g['Parent']}".lower() for g in C.read_dat_games(d)})
        except RuntimeError as e:
            warn(str(e))
    return out


def _reports(rclone, r, env, names, tmp, quiet=False):
    """The server's own reports of these folders (which game each file is), fetched into tmp."""
    if not names:
        return
    want = os.path.join(tmp, 'want.txt')
    with open(want, 'w', encoding='utf-8', newline='\n') as f:
        f.write(''.join(f'{n}/{REPORT}\n' for n in names))
    res = subprocess.run([rclone, 'copy', RM.remote_path(r), os.path.join(tmp, 'got'), '--files-from-raw', want, '--no-traverse'] + RM.NO_CONFIG,
                         env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if res.returncode and not quiet:
        warn(f"Could not read the server's reports: {RM._last_error(res.stderr)}")


class Here:
    """What this collection has of one system, and what its rules say of a game."""
    def __init__(self, sys_, a):
        from . import find_missing as F
        from .update import folder
        self.sys, self.a, self.dir = sys_, a, folder(sys_)
        self.info = next((s for s in F.SYSTEMS if s['Name'] == sys_), None)
        self.parent, self.by_key, self.arcade = {}, {}, None
        for d in self.info['Dats'] if self.info else []:
            try:
                for g in C.read_dat_games(d):
                    p = f"{d}|{g['Parent']}".lower()
                    self.parent[g['Name'].lower()] = p
                    self.by_key.setdefault(C.to_key(g['Title']), p)
            except RuntimeError as e:
                warn(str(e))
        self.genres = C.disc_genres(sys_) if sys_ in C.DISC_PLATFORMS else C.read_genres(self.info['Genres']) if self.info else {'ByName': {}, 'ByKey': {}}
        self.files = {k.lower() for k in RM.local_files(self.dir, sizes=False)} if os.path.isdir(self.dir) else set()
        self.parents, self.keys = set(), set()
        names = {f.split('/')[-1] for f in self.files}   # (a game deleted by hand is still in the report)
        report = os.path.join(self.dir, REPORT)
        for x in C.read_csv(report) if os.path.exists(report) and sys_ != 'ARCADE' else []:
            if x.get('Action') in ('kept', 'kept (translation)') and x.get('Output') and re.split(r'[\\/]', x['Output'])[-1].lower() in names:
                p = self.parent.get((x.get('NoIntro') or '').lower())
                if p:
                    self.parents.add(p)
                self.keys.add(C.to_key(_title(os.path.splitext(re.split(r'[\\/]', x['Output'])[-1])[0])))

    def has(self, g):
        if any(f.lower() in self.files for f in g['Paths']):
            return True
        if self.sys == 'ARCADE' or g['Type'] == 'Hack':
            return False
        p = self.parent.get(g['Name'].lower())
        return p in self.parents if p else C.to_key(_title(g['Game'])) in self.keys

    def keys_of(self, g):
        """What says that a game of another server is this one, in some version (as has() tells it): a set."""
        out = {f.lower() for f in g['Paths']}
        if self.sys != 'ARCADE' and g['Type'] != 'Hack':
            out.add(self.parent.get(g['Name'].lower()) or '=' + C.to_key(_title(g['Game'])))
        return {(self.sys, x) for x in out}

    def genre(self, g):
        name = os.path.splitext(g['Paths'][0].split('/')[-1])[0] if self.sys == 'ARCADE' else g['Name'] if '/' not in g['Name'] else ''
        return G.with_hack(G.text(G.of_system(self.sys).of(name, g['Game'], g.get('Genre') or '')), g.get('Type'))

    def rule(self, g):
        """Which of this computer's rules leaves the game out, or ''. Exceptions come first, as everywhere."""
        from .clean_roms import read_good_name
        a, title = self.a, _title(g['Name']) if g['Name'] and '/' not in g['Name'] else _title(g['Game'])
        if g['Type'] == 'Hack':
            return 'hack (--drop-hacks)' if a.drop_hacks else ''
        translated = re.search(r'\(Translated\)', g['Game'], I)
        if a.drop_translations and translated:
            return 'translation (--drop-translations)'
        if self.sys != 'ARCADE' and not translated and C.region_left_out(re.split(r',\s*', g['Region'])) and not C.keep_title(title):
            return C.region_left_out(re.split(r',\s*', g['Region']))
        if not C.keep_title(title):
            if a.drop_unlicensed and g['Type'] == 'Unlicensed':
                return 'unlicensed (--drop-unlicensed)'
            if a.drop_homebrew and g['Type'] == 'Homebrew':
                return 'homebrew (--drop-homebrew)'
            if a.drop_prototypes and re.search(r'\((?:[^)]*\b)?(Proto(type)?|Beta|Demo|Sample)\b[^)]*\)', g['Game'] + g['Name'], I):
                return 'prototype (--drop-prototypes)'
        if self.sys == 'ARCADE':   # its genres go by the set's name
            if C.O.drop_categories and self.arcade is None:
                from .clean_arcade import genre_list
                self.arcade = genre_list()
            why = C.board_reason(self.arcade or self.genres, [os.path.splitext(g['Paths'][0].split('/')[-1])[0]], title)
        else:
            why = C.board_reason(self.genres, [g['Name']], title)
        if why:
            return why
        if C.O.drop_multipacks:
            file = os.path.splitext(g['Paths'][0].split('/')[-1])[0]
            if C.is_multicart(title, g['Name'] if g['Name'] != g['Paths'][0] else '', read_good_name(file, '')):   # (a game the database doesn't know has its file's name)
                return 'unlicensed multicart (N-in-1), or a game split out of one'
            parts = C.pack_contents(title)
            if len(parts) >= 2 and not [p for p in parts if self.by_key.get(C.to_key(p)) not in self.parents and not C.board_reason(self.genres, [], p)]:
                return 'multi-pack; you have ' + ', '.join(parts)
        return ''


def games_there(r, systems, a):
    """Every game on the server: [{System, Sys, Game, Region, Type, Genre, Here, Rule, Size, Name, Paths, Sizes, Keys}], or None."""
    rows, tools = listed(r, systems)
    here = {}
    for g in rows or []:
        h = here.get(g['Sys']) or here.setdefault(g['Sys'], Here(g['Sys'], a))
        g['Here'], g['Genre'], g['Rule'], g['Keys'] = HERE if h.has(g) else NOT_HERE, h.genre(g), h.rule(g) or (UNSURE if g.get('Unsure') else ''), h.keys_of(g)
    return rows, tools


def listed(r, systems, quiet=False):
    """The games on the server, before they are compared with this collection. quiet: for a server that only helps out."""
    from .update import ALL, folder
    rclone = RM.need_rclone()
    picked = [s.upper() for s in (systems or r.get('Systems') or ALL)]
    RM.system_folders(picked)   # stops on an unknown system
    if not RM.known_keys(r):
        raise SystemExit(f"The server's key is not trusted yet: run romtools remote test {r['Name']} first (or the window's Test button).")
    if not RM.trust(r, accept=False):
        return None, None
    names = {os.path.basename(folder(s)): s for s in picked}
    env = RM.rclone_env(r, rclone)
    if not quiet:
        RM.greet(r, rclone, env)
    found, arcade = ({}, []) if r.get('ToolsHost') else FN.find(rclone, r, env, names)
    there = RM._listing(rclone, r, env, [*names, *found])
    if there is None:
        return None, None
    if not quiet:
        FN.tell({p: f for p, f in found.items() if p in there}, arcade)
    theirs = {p: there.pop(p) for p in found if p in there}
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        _reports(rclone, r, env, [n for n in names if REPORT in there.get(n, {})], tmp, quiet)
        for n in sorted(there, key=C.system_rank):
            info = {}
            report = os.path.join(tmp, 'got', n, REPORT)
            for x in C.read_csv(report) if os.path.exists(report) else []:
                if x.get('Output') and (x.get('Action') or '').startswith('kept'):
                    parts = re.split(r'[\\/]', x['Output'])
                    info['/'.join(parts[-2:]).lower() if names[n] == 'ARCADE' else parts[-1].lower()] = x
            games = {}
            for rel, size in sorted(there[n].items(), key=lambda x: x[0].upper()):
                parts = rel.split('/')
                if len(parts) == 1 and parts[0].startswith('_') or 'Cover Art' in parts[:-1]:
                    continue
                hack = parts[0] == 'Hacks'
                if hack and len(parts) > 2:   # a hack in a folder of its own is one game
                    key, game = '/'.join(parts[:2]), parts[1]
                else:
                    game = re.sub(r'\s*\(Disc \d+[^)]*\)', '', os.path.splitext(parts[-1])[0], flags=I)
                    key = '/'.join(parts[:-1] + [game])
                    if names[n] == 'ARCADE' and len(parts) == 3 and rel.lower().endswith('.chd'):   # (a Naomi game's disc, in a folder with its zip's name)
                        game, key = parts[1], '/'.join(parts[:2])
                g = games.setdefault(key.lower(), {'System': n, 'Sys': names[n], 'Game': game, 'Region': '', 'Type': '', 'Name': '', 'Size': 0, 'Paths': [], 'Sizes': [], 'Genre': ''})
                g['Paths'].append(rel)
                g['Sizes'].append(max(size, 0))
                g['Size'] += max(size, 0)
                x = info.get('/'.join(parts[-2:]).lower() if names[n] == 'ARCADE' else parts[-1].lower())
                if names[n] == 'ARCADE':
                    if x and x.get('Game'):
                        g['Game'], g['Genre'] = x['Game'], x.get('Genre') or ''
                    g['Region'] = parts[0] if len(parts) > 1 else ''
                    g['Type'] = 'Arcade'
                    if x and x.get('Genre') in ('BIOS', 'Samples'):
                        g['Type'] = x['Genre']
                elif hack:
                    g['Type'] = 'Hack'
                elif x:
                    g['Name'], g['Region'] = x.get('NoIntro') or '', x.get('Region') or ''
            for g in games.values():
                g['Type'] = g['Type'] or RM._kind(g['Name'] or g['Game'])
                g['Name'] = g['Name'] or g['Paths'][0]
                if not g['Region']:
                    m = re.search(r'\(((?:USA|Japan|Europe|World)[^)]*)\)', g['Game'])
                    g['Region'] = m.group(1) if m else ''
                out.append(g)
    return out + _by_folder_name(theirs, found, names), (rclone, env)


def _by_folder_name(theirs, found, names):
    """The games in folders that go by another name than the collection's (foldernames.py). Real: where their files are on the server."""
    games, known = {}, {}
    for path in sorted(theirs, key=lambda p: (C.system_rank(found[p]), p)):
        folder = found[path]
        if folder not in known:
            known[folder] = FN.titles(folder)
        mine = {}   # (one game's files are all of one folder)
        for rel, size in sorted(theirs[path].items(), key=lambda x: x[0].upper()):
            if not FN.is_game(rel):
                continue
            parts = rel.split('/')
            game = re.sub(r'\s*\(Disc \d+[^)]*\)', '', os.path.splitext(parts[-1])[0], flags=I)
            system, sure = FN.sort_out(folder, _title(game), known[folder], rel)
            if system not in names:
                continue
            g = mine.setdefault((system + '/' + '/'.join(parts[:-1] + [game])).lower(), {
                'System': system, 'Sys': names[system], 'Game': game, 'Region': '', 'Type': RM._kind(game), 'Name': '', 'Size': 0, 'Paths': [], 'Sizes': [], 'Genre': '', 'Real': [], 'Unsure': not sure})
            g['Paths'].append(rel)
            g['Real'].append(f'{path}/{rel}')
            g['Sizes'].append(max(size, 0))
            g['Size'] += max(size, 0)
        for k, g in mine.items():
            m = re.search(r'\(((?:USA|Japan|Europe|World)[^)]*)\)', g['Game'])
            g['Region'], g['Name'] = m.group(1) if m else '', g['Paths'][0]
            games.setdefault(k, g)
    return sorted(games.values(), key=lambda g: (C.system_rank(g['System']), g['Game'].upper()))


def there_of(g):
    from .split import there_of as of
    return of(g)


def games(r, systems, a):
    """remote games NAME: the server's full list, written to a file the window shows."""
    say(f'Games on {RM.describe(r)}')
    rows, _ = games_there(r, systems, a)
    if rows is None:
        return 1
    C.mkdir(GAMES_DIR)
    out = games_file(r)
    C.write_csv(out + '.part', [dict(g, Files='|'.join(g['Paths'])) for g in rows], GAMES_COLS)
    C.replace(out + '.part', out)
    new = [g for g in rows if g['Here'] == NOT_HERE]
    say(f"  {len(rows)} games there, {len(new)} of them not in your collection" + (f" ({sum(1 for g in new if g['Rule'])} your rules leave out)" if any(g['Rule'] for g in new) else '') + '.')
    say(f'  List: {out}')
    return 0


def _size(n):
    return f'{n / 1024 ** 3:.1f} GB' if n >= 1024 ** 3 else f'{max(n / 1024 ** 2, 0.1):.1f} MB'


def _settings(r, systems, a, only):
    """Says which systems, regions, rules and genres this pull goes by."""
    if not a.pick:
        out = [c.lower() for c in C.O.drop_categories] + (['multi-packs'] if C.O.drop_multipacks else []) + [k for k in ('hacks', 'translations', 'prototypes', 'unlicensed', 'homebrew') if getattr(a, 'drop_' + k)]
        from .update import ALL
        some = systems or r.get('Systems') or ALL
        say(f"  Systems: {'all' if len(some) == len(ALL) else ', '.join(some)}. Regions: {', '.join(C.O.region_order)}. Left out by your rules: {', '.join(out) or 'nothing'}.")
        if only:
            say(f"  Only these genres: {', '.join(only)}.")


def _picks(a):
    """The games of --pick, or None."""
    if not a.pick:
        return None
    with open(a.pick, encoding='utf-8-sig') as f:
        return {x.strip().lower() for x in f if x.strip()}


def _keep(rows, picks, a):
    """Puts the picked games on the exceptions."""
    chosen = [g for g in rows if any(f"{g['System']}/{p}".lower() in picks for p in g['Paths'])]
    if not a.plan:
        C.add_exceptions([_title(g['Name']) if '/' not in g['Name'] else _title(g['Game']) for g in chosen if g['Type'] not in ('Hack', 'BIOS', 'Samples')])


def pull(r, systems, a):
    """remote pull NAME: the games this collection lacks and its rules want; or (--pick FILE) the picked ones."""
    say(f"Pull from {RM.describe(r)}")
    say(f'  To {C.CURATED_ROOT}')
    only = G.wanted(a.genre)
    _settings(r, systems, a, only)
    picks = _picks(a)
    rows, tools = games_there(r, systems, a)
    if rows is None:
        return 1
    todo, counts = _choose(r, rows, picks, only)
    if picks is not None:   # wanted from now on, whatever the rules say (also when it is here already)
        _keep(rows, picks, a)
    if a.plan:
        _plan(todo)
        RM.RESULTS[r['Name']] = f"{len(todo)} would be fetched, {counts['here']} already in your collection (preview only)."
        return 0
    if not todo:
        RM.RESULTS[r['Name']] = f"nothing new, {counts['here']} already in your collection."
        return 0
    members = []
    if getattr(a, 'split', False):
        members = _together(r, tools, rows, todo, systems)
    for g in todo:
        g['From'] = r['Name']
    return _bring({r['Name']: (r, tools)}, todo, {r['Name']: counts['here']}, a, picks, members)


def _together(r, tools, rows, todo, systems):
    """Who fetches the games of this pull: its server and the others that can help. [] when it is just that one."""
    from . import split as SP
    total = sum(g['Size'] for g in todo)
    if total < SP.LEAST or len(todo) < 2 and total < SP.PC.BIG:
        say(f'  Only from this server: with {_size(total)} to fetch, asking the others would take longer than it saves.')
        return []
    try:
        say('  Download from several servers (experimental): looking at what your other servers have...')
        own = SP.Member(r, tools, rows)
        found = SP.helpers(r, systems or r.get('Systems') or [])
        members = [own] + [m for m in found if any(SP.same(g, m.there) for g in todo)]
        for m in found:
            n = sum(1 for g in todo if SP.same(g, m.there))
            say(f"  {m.title} helps with {n} of the {len(todo)} games." if n else f'  {m.title} has none of these games.')
        if len(members) < 2:
            say(f'  No other server can help now, so everything comes from {RM.title(r)}.')
            return []
        return members
    except Exception as e:
        SP.trouble(f'{type(e).__name__}: {e}')
        return []


def pull_all(remotes, a):
    """remote pull --all --split: what every server has, in one list, fetched from all of them at the same time.
    remotes: [(server, systems)]. The results go in RM.RESULTS. Returns {name: exit code}; None: nothing was done, go the usual way."""
    from . import split as SP
    say('\nPull from all, split between servers (experimental): looking at what they have...')
    only, looks, picks = G.wanted(a.genre), {}, _picks(a)
    say(f'  To {C.CURATED_ROOT}')
    told = {}
    for r, systems in remotes:
        say(f'\n{RM.describe(r)}')
        _settings(r, systems, a, only)
        try:
            rows, tools = games_there(r, systems, a)
        except SystemExit as e:
            warn(f'{RM.title(r)}: {e.code}')
            rows = None
        if rows is None:
            told[r['Name']] = 1
            continue
        looks[r['Name']] = (r, rows, tools) + _choose(r, rows, picks, only)
        if picks is not None:
            _keep(rows, picks, a)
    if not looks:
        return told
    todo, seen = [], set()
    for r, rows, tools, some, counts in looks.values():
        new = [g for g in some if not g['Keys'] & seen]   # (as when they go in turn: a game the first one has is not wanted again from
        for g in new:                                     # the next, in whatever version)
            g['From'] = r['Name']
        todo += new
        counts['again'] = len(some) - len(new)
        seen.update(*(g['Keys'] for g in new))
    here = {n: x[4]['here'] for n, x in looks.items()}
    todo.sort(key=lambda g: C.system_rank(g['System']))
    total = _size(sum(g['Size'] for g in todo))
    say(f"\n  Together: {C.many(len(todo), 'game', sep='')} to fetch{f' ({total})' if todo else ''}.")
    for n, x in looks.items():
        mine = sum(1 for g in todo if g['From'] == n)
        RM.RESULTS[n] = (f"{mine} would be fetched, {here[n]} already in your collection (preview only)." if a.plan else f'nothing new, {here[n]} already in your collection.') + (
            f" {x[4]['again']} more also on another server." if x[4].get('again') else '')
    if a.plan:
        _plan(todo)
        return told
    if todo:
        members = [SP.Member(x[0], x[2], x[1]) for x in looks.values()]
        code = _bring({n: (x[0], x[2]) for n, x in looks.items()}, todo, here, a, picks, members)
        if code:
            told.update({n: told.get(n) or code for n in looks})
    return told


def _choose(r, rows, picks, only):
    """The games of these to fetch, and how many are not, by why."""
    left = _refused(r)
    todo, counts = [], {'here': 0, 'rule': 0, 'unsure': 0, 'genre': 0, 'before': 0}
    for g in rows:
        if picks is not None:
            if not any(f"{g['System']}/{p}".lower() in picks for p in g['Paths']):
                continue
            if g['Here'] == HERE:
                counts['here'] += 1
                continue
        elif g['Here'] == HERE:
            counts['here'] += 1
            continue
        elif g['Rule']:
            counts['unsure' if g['Rule'] == UNSURE else 'rule'] += 1
            continue
        elif only and g['Type'] not in ('BIOS', 'Samples') and not set(G.split(g['Genre'])) & set(only):
            counts['genre'] += 1
            continue
        elif all((left.get(f"{g['System']}/{p}") or [None])[0] == s for p, s in zip(g['Paths'], g['Sizes'])):
            counts['before'] += 1
            continue
        todo.append(g)
    if only and not any(g['Type'] == 'Arcade' for g in todo):   # (an arcade game may need them; on their own they are no use)
        todo = [g for g in todo if g['Type'] not in ('BIOS', 'Samples')]
    total = sum(g['Size'] for g in todo)
    say(f"  {C.many(len(todo), 'game', sep='')} to fetch{f' ({_size(total)})' if todo else ''}, {counts['here']} already in your collection" + (f", {counts['rule']} left out by your rules" if counts['rule'] else '')
        + (f", {counts['genre']} of other genres" if counts['genre'] else '')
        + (f", {counts['before']} left out when they were fetched before" if counts['before'] else '') + '.')
    if counts['unsure']:
        say(f"  {C.many(counts['unsure'], 'game', sep='')} there the databases don't know by name: hacks, homebrew or files with odd names. Pick them in the list of its games to get them.")
    return todo, counts


def _plan(todo):
    for g in todo:
        say(f"    Would fetch: {g['System']}/{g['Game']} ({_size(g['Size'])})")
    say('  Preview only: nothing was fetched.')


def _usual(r, tools, games, stage):
    """Fetches games from one server; returns rclone's exit code and a hint."""
    rclone, env = tools
    listfile = os.path.join(stage, '_romtools-list.txt')
    moves = [(x, f"{g['System']}/{p}", s) for g in games if g.get('Real') for x, p, s in zip(g['Real'], g['Paths'], g['Sizes'])]
    at = lambda p: os.path.join(stage, *p.split('/'))
    here = {x for x, p, s in moves if os.path.isfile(at(p)) and os.path.getsize(at(p)) == s}   # (came the last time)
    files = [(f'{x}\n', s <= SMALL and bool(r.get('ToolsHost'))) for g in games for x, s in zip(there_of(g), g['Sizes']) if x not in here]
    code, hint = 0, ''
    for small in (True, False):
        some = [p for p, x in files if x == small]
        if not some or code:
            continue
        with open(listfile, 'w', encoding='utf-8', newline='\n') as f:
            f.write(''.join(some))
        code, hint = RM.run_rclone(rclone, ['copy', RM.remote_path(r), stage, '--files-from-raw', listfile, '--no-traverse', '--transfers', str(RM.MANY) if small else '4', '--stats', '30s',
                                            '--stats-one-line', '--stats-log-level', 'NOTICE', '--log-level', 'INFO'], env)
    for x, p, _ in moves:   # (from the folder it is in there to our own)
        if x not in here and os.path.isfile(at(x)):
            C.mkdir(os.path.dirname(at(p)))
            os.replace(at(x), at(p))
    hint = RM.refused_hint(r, hint)
    if code:
        warn(f"Fetching from {RM.title(r)} failed (rclone exit code {code})." + (f' {hint}' if hint else '') + ' Run it again: what came through is kept.')
    return code


def _art(r, tools, rows, stage):
    """The cover art a server has for these games of it."""
    rows = [g for g in rows if not g.get('Real')]   # (only a collection has it in folders of ours; the rest is looked for online, as always)
    if not rows:
        return
    say(f'  Cover art: looking at what {RM.title(r)} has for {C.many(len(rows), "game", sep="")}...')
    there = RM.art_there(tools[0], r, tools[1], list(dict.fromkeys(g['System'] for g in rows)))
    if there is None:
        return
    want = {}
    for g in rows:
        d, _, _ = g['Paths'][0].rpartition('/')
        name = os.path.splitext(g['Paths'][0].split('/')[-1])[0]
        for n in (name, re.sub(r'\s*\(Disc \d+[^)]*\)', '', name, flags=I)):
            p = f"{g['System']}/{d + '/' if d else ''}Cover Art/{n}.png".lower()
            if p in there:
                want[p] = there[p]
    if not want:
        say('  Cover art: none there for these games.')
        return
    say(f'  Cover art: fetching {C.many(len(want), "picture", sep="")}')
    arts = os.path.join(stage, '_romtools-art.txt')
    with open(arts, 'w', encoding='utf-8', newline='\n') as f:
        f.write(''.join(p + '\n' for p in want.values()))
    count = SL.Slow('Fetching', len(want), 'pictures', eta=True)

    def seen(line):
        if re.search(r': Copied \(', line):
            count.add()
    code, hint = RM.run_rclone(tools[0], ['copy', RM.remote_path(r), stage, '--files-from-raw', arts, '--no-traverse', '--transfers', '8', '--retries', '1', '--low-level-retries', '3',
                                          '--stats', '0', '--log-level', 'INFO'], tools[1], seen)
    if code:
        warn(f'Only {count.done} of the {len(want)} pictures came from {RM.title(r)}.' + (f' {RM.refused_hint(r, hint)}' if hint else '') + ' The games are added all the same.')
    else:
        say(f'  Cover art: {C.many(count.done, "picture", sep="")} fetched')


def _bring(servers, todo, here, a, picks, members):
    """Fetches these games (g['From']: the server whose list it is on) and adds them to the collection.
    servers: {name: (r, tools)}; here: {name: how many it has that are here already}; members: who fetches them together, or []."""
    from . import split as SP
    from .host import beside
    root, total = C.CURATED_ROOT, sum(g['Size'] for g in todo)
    names = [n for n in servers if any(g['From'] == n for g in todo)]
    stage = beside(root, 'pulled')
    C.mkdir(stage)
    SP.sweep(stage)
    free = shutil.disk_usage(stage).free
    if free < total + 2 * min(total, BATCH):
        raise SystemExit(f'Not enough room in {root}: {_size(total)} to fetch, {_size(free)} free. Pull fewer systems (--only), or make room.')
    everyone = {**{n: servers[n][0] for n in servers}, **{m.r['Name']: m.r for m in members}}
    left = {n: _refused(x) for n, x in everyone.items()}
    added, failed, not_kept, waiting = {n: 0 for n in everyone}, 0, [], {}
    by_path = {f"{g['System']}/{p}".lower(): g for g in todo for p in g['Paths']}
    team = SP.Split(members, stage) if len(members) > 1 else None
    staged = team.staged if team else None
    batches, now = [], []
    for g in todo:   # (in system order: each batch is added before the next is fetched)
        if now and (sum(x['Size'] for x in now) + g['Size'] > BATCH):
            batches.append(now)
            now = []
        now.append(g)
    batches.append(now)
    from .update import rule_switches
    switches = rule_switches(a, C.O.region_order)
    os.environ['ROM_REWIND_TITLE'] = f"{'Games picked' if picks is not None else 'Pull'} from {' and '.join(RM.title(servers[n][0]) for n in names) if len(names) < 4 else f'{len(names)} servers'}"
    os.environ['ROM_REWIND_GROUP'] = f'pull {time.time():.3f}'   # (its parts are taken back together)
    for i, b in enumerate(batches, 1):
        if len(batches) > 1:
            say(f"  Part {i} of {len(batches)}: {C.many(len(b), 'game', sep='')}, {_size(sum(g['Size'] for g in b))}")
        rest, code = b, 0
        if team:
            try:
                own = {m.r['Name']: m for m in members}
                rest = team.fetch([(g, team.owners(g, own.get(g['From']))) for g in b])
                if rest:
                    say(f'  {C.many(len(rest), "game", sep="")} did not come that way: fetching them the usual way.')
            except Exception as e:
                SP.trouble(f'{type(e).__name__}: {e}')
                SP.sweep(stage)
                came = {id(g) for g, _ in team.staged.values()}
                rest, team = [g for g in b if id(g) not in came], None
        taken, clash = {p: g for p, (g, _) in (staged or {}).items()}, []
        for g in rest if len(everyone) > 1 else ():   # (two servers can have the same file name for different games: one of them comes the next time)
            keys = [f"{g['System']}/{p}".lower() for p in g['Paths']]
            if any(taken.get(k, g) is not g for k in keys):
                clash.append(g)
            else:
                taken.update({k: g for k in keys})
        if clash:
            warn(f"{C.many(len(clash), 'game', sep='')} have the same file name as another game of this pull ({', '.join(g['Game'] for g in clash[:5])}). Pull again to get them.")
            failed, rest = failed + 1, [g for g in rest if not any(g is x for x in clash)]
        for n in names:
            some = [g for g in rest if g['From'] == n]
            if some:
                c = _usual(*servers[n], some, stage)
                failed, code = failed + bool(c), code or c
        if not a.no_art and not code:
            came = {id(g): m for g, m in team.staged.values()} if team else {}   # (only from where the file has the name it has here)
            came = {id(g): came[id(g)] for g in b if id(g) in came and (came[id(g)].r['Name'] == g['From'] or SP.same(g, came[id(g)].there)['Paths'] == g['Paths'])}
            for n in servers:
                r, tools = servers[n]
                some = [g for g in b if id(g) not in came and g['From'] == n]
                _art(r, tools, some, stage) if some else None
            for m in members if team else ():
                some = [g if m.r['Name'] == g['From'] else SP.same(g, m.there) for g in b if came.get(id(g)) is m]
                _art(m.r, (m.rclone, m.env), [g for g in some if g], stage) if some else None
        results = os.path.join(C.USER_DIR, 'pull-result.json')
        if os.path.exists(results):
            os.remove(results)
        if TI.files_in(stage):
            C.run_tool(['take-in', '--box', stage, '--results', results] + (['--everything'] if picks is not None else ['--only-regions']) + (['--no-art'] if a.no_art else []) + switches)
        try:
            with open(results, encoding='utf-8') as f:
                res = json.load(f)
        except (OSError, ValueError):
            warn('Adding the games failed (see above). They stay in ' + stage + ' and are added by the next pull.')
            return 1
        for x in res:
            p = os.path.join(stage, *x['File'].split('/'))
            g, m = (team.staged.get(x['File'].lower()) if team else None) or (by_path.get(x['File'].lower()), None)
            owner = m.r['Name'] if m else g['From'] if g else names[0]
            if TI.ART in x['File'].lower() or TI.SIDE.search(x['File']):
                if os.path.isfile(p):
                    os.remove(p)
            elif x['Result'] == 'Added':
                added[owner] += 1
            elif x['Result'] in ('Left out', 'Rejected'):   # fetched for nothing: not again
                left[owner][x['File']] = [x['Size'], x['Why']]
                for o in members if g else ():   # (nor the same game from the others)
                    y = g if o.r['Name'] == g['From'] else SP.same(g, o.there)
                    if y:
                        left[o.r['Name']].update({f"{y['System']}/{q}": [s, x['Why']] for q, s in zip(y['Paths'], y['Sizes'])})
                not_kept.append(x)
                if os.path.isfile(p):
                    os.remove(p)
            elif x['Result'] == 'Waiting':
                failed += 1
                waiting[x['Why']] = waiting.get(x['Why'], 0) + 1
        C.mkdir(GAMES_DIR)
        for n in left:
            f = refused_file(everyone[n])
            with open(f + '.part', 'w', encoding='utf-8') as out:
                json.dump(left[n], out, ensure_ascii=False, indent=1)
            C.replace(f + '.part', f)
        if code:
            break
    for k in ('ROM_REWIND_TITLE', 'ROM_REWIND_GROUP'):
        os.environ.pop(k, None)
    for f in ('_romtools-list.txt', '_romtools-art.txt'):
        if os.path.exists(os.path.join(stage, f)):
            os.remove(os.path.join(stage, f))
    for base, _, _ in os.walk(stage, topdown=False):
        if not os.listdir(base):
            os.rmdir(base)
    if team:
        team.told()
    if len(servers) > 1:
        for n in servers:
            if added[n]:
                RM.RESULTS[n] = f'{added[n]} added, {here[n]} already in your collection.'
        say(f"Pull from all done: {sum(added.values())} added" + (f', {len(not_kept)} not added' if not_kept else '') + (f', {sum(waiting.values())} waiting' if waiting else '') + '.')
    else:
        r = servers[names[0]][0]
        RM.finished(r, 'Pull from', f"{sum(added.values())} added, {here[names[0]]} already in your collection" + (f', {len(not_kept)} not added' if not_kept else '') + (f', {sum(waiting.values())} waiting' if waiting else '') + '.')
    if waiting:   # (said last, where it is seen)
        warn(f'Fetched, but not in your collection yet: {C.many(sum(waiting.values()), "file")}, in {stage}:')
        for why, n in waiting.items():
            say(f'  {n}: {why}')
        say('  The next pull adds what is waiting there.')
    if sum(added.values()) and not failed:
        from . import handheld
        handheld.show(sum(added.values()), sum(here[n] for n in servers), len(not_kept))
    if sum(added.values()):
        from .badges import add, earn
        add('hungry', sum(added.values()), 1000)
        earn('pull', *(['cake'] if team and sum(m.parts > 0 for m in team.members) > 1 else []), *(['picky'] if a.pick else []), *(['split'] if team and sum(m.games + m.parts > 0 for m in team.members) > 1 else []),
             *(['globe'] if any(RM.is_outside(s[0]) for s in servers.values()) else []))
    return 1 if failed else 0
