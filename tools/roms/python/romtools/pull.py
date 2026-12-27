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
from . import genres as G
from . import remote as RM
from . import takein as TI
from .common import I, say, warn

REPORT = '_cleanup report.csv'
GAMES_DIR = os.path.join(C.USER_DIR, 'server-games')
GAMES_COLS = ['System', 'Game', 'Region', 'Type', 'Genre', 'Here', 'Rule', 'Size', 'Name', 'Files']
HERE, NOT_HERE = 'In your collection', 'Not in your collection'
SMALL = 16 * 1024 ** 2   # files up to this size: mostly waiting for the line, so a ROM tools host sends more of them at once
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

    def genre(self, g):
        name = os.path.splitext(g['Paths'][0].split('/')[-1])[0] if self.sys == 'ARCADE' else g['Name'] if '/' not in g['Name'] else ''
        return G.text(G.of_system(self.sys).of(name, g['Game'], g.get('Genre') or ''))

    def rule(self, g):
        """Which of this computer's rules leaves the game out, or ''. Exceptions come first, as everywhere."""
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
            if C.is_multicart(title, g['Name']):
                return 'unlicensed multicart (N-in-1), or a game split out of one'
            parts = C.pack_contents(title)
            if len(parts) >= 2 and not [p for p in parts if self.by_key.get(C.to_key(p)) not in self.parents and not C.board_reason(self.genres, [], p)]:
                return 'multi-pack; you have ' + ', '.join(parts)
        return ''


def games_there(r, systems, a):
    """Every game on the server: [{System, Sys, Game, Region, Type, Genre, Here, Rule, Size, Name, Paths, Sizes}], or None."""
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
    RM.greet(r, rclone, env)
    there = RM._listing(rclone, r, env, names)
    if there is None:
        return None, None
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        _reports(rclone, r, env, [n for n in names if REPORT in there.get(n, {})], tmp)
        for n in sorted(there, key=str.upper):
            here, info = Here(names[n], a), {}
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
                g['Here'], g['Genre'], g['Rule'] = HERE if here.has(g) else NOT_HERE, here.genre(g), here.rule(g)
                out.append(g)
    return out, (rclone, env)


def games(r, systems, a):
    """remote games NAME: the server's full list, written to a file the window shows."""
    say(f'Games on {RM.describe(r)}')
    rows, _ = games_there(r, systems, a)
    if rows is None:
        return 1
    C.mkdir(GAMES_DIR)
    out = games_file(r)
    C.write_csv(out + '.part', [dict(g, Files='|'.join(g['Paths'])) for g in rows], GAMES_COLS)
    os.replace(out + '.part', out)
    new = [g for g in rows if g['Here'] == NOT_HERE]
    say(f"  {len(rows)} games there, {len(new)} of them not in your collection" + (f" ({sum(1 for g in new if g['Rule'])} your rules leave out)" if any(g['Rule'] for g in new) else '') + '.')
    say(f'  List: {out}')
    return 0


def _size(n):
    return f'{n / 1024 ** 3:.1f} GB' if n >= 1024 ** 3 else f'{max(n / 1024 ** 2, 0.1):.1f} MB'


def pull(r, systems, a):
    """remote pull NAME: the games this collection lacks and its rules want; or (--pick FILE) the picked ones."""
    root = C.CURATED_ROOT
    say(f"Pull from {RM.describe(r)}")
    say(f'  To {root}')
    only = G.wanted(a.genre)
    if not a.pick:
        out = [c.lower() for c in C.O.drop_categories] + (['multi-packs'] if C.O.drop_multipacks else []) + [k for k in ('hacks', 'translations', 'prototypes', 'unlicensed', 'homebrew') if getattr(a, 'drop_' + k)]
        from .update import ALL
        some = systems or r.get('Systems') or ALL
        say(f"  Systems: {'all' if len(some) == len(ALL) else ', '.join(some)}. Regions: {', '.join(C.O.region_order)}. Left out by your rules: {', '.join(out) or 'nothing'}.")
        if only:
            say(f"  Only these genres: {', '.join(only)}.")
    picks = None
    if a.pick:
        with open(a.pick, encoding='utf-8-sig') as f:
            picks = {x.strip().lower() for x in f if x.strip()}
    rows, tools = games_there(r, systems, a)
    if rows is None:
        return 1
    rclone, env = tools
    left = _refused(r)
    todo, counts = [], {'here': 0, 'rule': 0, 'genre': 0, 'before': 0}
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
            counts['rule'] += 1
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
    say(f"  {len(todo)} game(s) to fetch{f' ({_size(total)})' if todo else ''}, {counts['here']} already in your collection" + (f", {counts['rule']} left out by your rules" if counts['rule'] else '')
        + (f", {counts['genre']} of other genres" if counts['genre'] else '')
        + (f", {counts['before']} left out when they were fetched before" if counts['before'] else '') + '.')
    if picks is not None:   # wanted from now on, whatever the rules say (also when it is here already)
        chosen = [g for g in rows if any(f"{g['System']}/{p}".lower() in picks for p in g['Paths'])]
        if not a.plan:
            C.add_exceptions([_title(g['Name']) if '/' not in g['Name'] else _title(g['Game']) for g in chosen if g['Type'] not in ('Hack', 'BIOS', 'Samples')])
    if a.plan:
        for g in todo:
            say(f"    Would fetch: {g['System']}/{g['Game']} ({_size(g['Size'])})")
        say('  Plan only: nothing was fetched.')
        RM.RESULTS[r['Name']] = f"{len(todo)} would be fetched, {counts['here']} already in your collection (plan only)."
        return 0
    if not todo:
        RM.RESULTS[r['Name']] = f"nothing new, {counts['here']} already in your collection."
        return 0
    from .host import beside
    stage = beside(root, 'pulled')
    C.mkdir(stage)
    free = shutil.disk_usage(stage).free
    if free < total + 2 * min(total, BATCH):
        raise SystemExit(f'Not enough room in {root}: {_size(total)} to fetch, {_size(free)} free. Pull fewer systems (--only), or make room.')
    added, failed, not_kept, waiting = 0, 0, [], {}
    batches, now = [], []
    for g in todo:   # (in system order: each batch is added before the next is fetched)
        if now and (sum(x['Size'] for x in now) + g['Size'] > BATCH):
            batches.append(now)
            now = []
        now.append(g)
    batches.append(now)
    from .update import rule_switches
    switches = rule_switches(a, C.O.region_order)
    os.environ['ROM_REWIND_TITLE'] = f"{'Games picked' if picks is not None else 'Pull'} from {RM.title(r)}"
    os.environ['ROM_REWIND_GROUP'] = f'pull {time.time():.3f}'   # (its parts are taken back together)
    for i, b in enumerate(batches, 1):
        if len(batches) > 1:
            say(f"  Part {i} of {len(batches)}: {len(b)} game(s), {_size(sum(g['Size'] for g in b))}")
        listfile = os.path.join(stage, '_romtools-list.txt')
        arts = os.path.join(stage, '_romtools-art.txt')
        files = [(f"{g['System']}/{p}\n", s <= SMALL and bool(r.get('ToolsHost'))) for g in b for p, s in zip(g['Paths'], g['Sizes'])]
        code, hint = 0, ''
        for small in (True, False):
            some = [p for p, x in files if x == small]
            if not some or code:
                continue
            with open(listfile, 'w', encoding='utf-8', newline='\n') as f:
                f.write(''.join(some))
            code, hint = RM.run_rclone(rclone, ['copy', RM.remote_path(r), stage, '--files-from-raw', listfile, '--no-traverse', '--transfers', '8' if small else '4', '--stats', '30s',
                                                '--stats-one-line', '--stats-log-level', 'NOTICE', '--log-level', 'INFO'], env)
        if code:
            warn(f"Fetching from {RM.title(r)} failed (rclone exit code {code})." + (f' {hint}' if hint else '') + ' Run it again: what came through is kept.')
            failed += 1
        elif not a.no_art:
            with open(arts, 'w', encoding='utf-8', newline='\n') as f:
                for g in b:
                    d, _, _ = g['Paths'][0].rpartition('/')
                    name = os.path.splitext(g['Paths'][0].split('/')[-1])[0]
                    for n in dict.fromkeys([name, re.sub(r'\s*\(Disc \d+[^)]*\)', '', name, flags=I)]):
                        f.write(f"{g['System']}/{d + '/' if d else ''}Cover Art/{n}.png\n")
            subprocess.run([rclone, 'copy', RM.remote_path(r), stage, '--files-from-raw', arts, '--no-traverse', '--retries', '1'] + RM.NO_CONFIG, env=env, capture_output=True)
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
            if TI.ART in x['File'].lower() or TI.SIDE.search(x['File']):
                if os.path.isfile(p):
                    os.remove(p)
            elif x['Result'] == 'Added':
                added += 1
            elif x['Result'] in ('Left out', 'Rejected'):   # fetched for nothing: not again
                left[x['File']] = [x['Size'], x['Why']]
                not_kept.append(x)
                if os.path.isfile(p):
                    os.remove(p)
            elif x['Result'] == 'Waiting':
                failed += 1
                waiting[x['Why']] = waiting.get(x['Why'], 0) + 1
        C.mkdir(GAMES_DIR)
        with open(refused_file(r) + '.part', 'w', encoding='utf-8') as f:
            json.dump(left, f, ensure_ascii=False, indent=1)
        os.replace(refused_file(r) + '.part', refused_file(r))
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
    RM.finished(r, 'Pull from', f"{added} added, {counts['here']} already in your collection" + (f', {len(not_kept)} not added' if not_kept else '') + (f', {sum(waiting.values())} waiting' if waiting else '') + '.')
    if waiting:   # (said last, where it is seen)
        warn(f'{sum(waiting.values())} file(s) you fetched are not in your collection yet. They wait in {stage}:')
        for why, n in waiting.items():
            say(f'  {n}: {why}')
        say('  The next pull adds what is waiting there.')
    return 1 if failed else 0
