"""top-games (EXPERIMENTAL): builds a separate collection of only the best-rated games of each system, from your sets.

*** Experimental. Needs internet. Use it only on a folder you don't mind having cleared completely and built
*** again: never your main collection, and not a micro SD card or a collection you have put work into.

How it works:
  1. Ratings are downloaded (needs internet) and kept for --max-age-days:
       - LaunchBox Games Database community ratings: always, no key needed;
       - IGDB (critic and user ratings): when IGDB_CLIENT_ID and IGDB_CLIENT_SECRET are set;
       - RAWG (user ratings): when RAWG_API_KEY is set.
     The keys are optional: without them, LaunchBox alone is used. --keys-help says how to get them (free).
  2. Each system's games are ranked. Ratings are weighted by how many people voted, so a game rated 5 stars by
     ten people doesn't beat a classic rated 4.7 by a thousand; where several sources rate a game, they are pooled.
  3. The collection is built the usual way (clean-roms, clean-discs, clean-arcade: one version per game by your
     region order, plain names, zipped), keeping only the --top N best-rated games of each system that are in
     your sets, then cover art is fetched. Each system folder gets "_top games.csv": the ranking down to the last
     game kept, with each game's ratings and whether it is in the collection, not in your sets, or left out by a rule.

The rules: by default the rule switches you give apply (e.g. --drop-all leaves out sports games even when they are
top-rated). --ignore-rules leaves out the category, multi-pack and exception rules: the ratings alone decide.
Hacks are left out unless --include-hacks (a hack only counts when it is rated under its own name).

The folder (--target) must be new, empty, or one top-games made before: a rebuild deletes everything it wrote there
last time first. It is refused when it is (or is inside, or holds) your main collection, or a whole drive.
"""

import argparse
import json
import os
import re
import shutil
import time
import urllib.parse
import urllib.request
import zipfile

from . import common as C
from .common import say, warn
from .update import ALL, ARC, CART, DISC, Steps, rule_switches

MARKER = '_top games collection.txt'
SIZES = [25, 50, 100, 250, 500]   # the window's choices; the command line takes any number
PRIOR_VOTES = 25                  # how many votes of the system's average a rating is weighed against
USER_AGENT = 'rom-tools/1.0 (top-games)'

# Where each system's games are in each source. IGDB: platform ids; RAWG: platform names (looked up).
SOURCES = {
    'NES': (['Nintendo Entertainment System'], [18], ['NES']),
    'SNES': (['Super Nintendo Entertainment System'], [19], ['SNES']),
    'GB': (['Nintendo Game Boy'], [33], ['Game Boy']),
    'GBC': (['Nintendo Game Boy Color'], [22], ['Game Boy Color']),
    'GBA': (['Nintendo Game Boy Advance'], [24], ['Game Boy Advance']),
    'MD': (['Sega Genesis', 'Sega 32X'], [29, 30], ['Genesis', 'SEGA 32X']),
    'N64': (['Nintendo 64'], [4], ['Nintendo 64']),
    'PCE': (['NEC TurboGrafx-16', 'PC Engine SuperGrafx'], [86, 128], []),
    'WSC': (['WonderSwan Color', 'WonderSwan'], [123, 57], []),
    'NDS': (['Nintendo DS'], [20], ['Nintendo DS']),
    'LYNX': (['Atari Lynx'], [61], ['Atari Lynx']),
    'A2600': (['Atari 2600'], [59], ['Atari 2600']),
    'GG': (['Sega Game Gear'], [35], ['Game Gear']),
    'C64': (['Commodore 64'], [15], []),
    'VB': (['Nintendo Virtual Boy'], [87], []),
    'NGP': (['SNK Neo Geo Pocket Color', 'SNK Neo Geo Pocket'], [120, 119], []),
    'PS1': (['Sony Playstation'], [7], ['PlayStation']),
    'PS2': (['Sony Playstation 2'], [8], ['PlayStation 2']),
    'PSP': (['Sony PSP'], [38], ['PSP']),
    'SAT': (['Sega Saturn'], [32], ['SEGA Saturn']),
    'DC': (['Sega Dreamcast'], [23], ['Dreamcast']),
    'PCECD': (['NEC TurboGrafx-CD'], [150], []),
    'ARCADE': (['Arcade'], [52], []),
}

KEYS_HELP = """Rating keys for top-games (optional, free)
=========================================
Without keys, top-games uses the LaunchBox Games Database's community ratings (no key needed). Two more sources
make the ranking better; each needs a free key. Nothing stops without them.

IGDB (critic and user ratings; run by Twitch):
  1. Sign in at https://dev.twitch.tv/login (a free Twitch account; Twitch asks you to turn on two-factor
     authentication first: https://www.twitch.tv/settings/security).
  2. Open https://dev.twitch.tv/console/apps and press "Register Your Application":
       Name: anything (e.g. "my rom tools"), OAuth Redirect URLs: http://localhost,
       Category: Application Integration, Client Type: Confidential.
  3. Open the app ("Manage"): copy the Client ID, press "New Secret" and copy the Client Secret.
  More: https://api-docs.igdb.com/#account-creation

RAWG (user ratings):
  1. Make a free account at https://rawg.io/signup.
  2. Get your key at https://rawg.io/apidocs ("Get API Key"; it asks what it's for: e.g. "personal ROM
     collection tool").

Where to put them (they are personal: never put them in the tools folder or share them):
  - In the window: Top games tab, "Rating keys...": paste them and press Save.
  - Or as user environment variables (Windows: in a terminal, then open a new one):
        setx IGDB_CLIENT_ID "your client id"
        setx IGDB_CLIENT_SECRET "your client secret"
        setx RAWG_API_KEY "your key"
    Linux / macOS: export the same names in your shell profile (~/.bashrc, ~/.zshrc).
"""


def keys():
    return {'igdb_id': C.setting('IGDB_CLIENT_ID', ''), 'igdb_secret': C.setting('IGDB_CLIENT_SECRET', ''),
            'rawg': C.setting('RAWG_API_KEY', '')}


def keys_blurb(k):
    """One line per source, for the start and end of a run: which are used, and how to add the others."""
    out = ['Ratings: LaunchBox Games Database (community ratings, no key needed)']
    out.append('         IGDB: used' if k['igdb_id'] and k['igdb_secret'] else
               '         IGDB: not used (no key: set IGDB_CLIENT_ID and IGDB_CLIENT_SECRET)')
    out.append('         RAWG: used' if k['rawg'] else '         RAWG: not used (no key: set RAWG_API_KEY)')
    if not (k['igdb_id'] and k['igdb_secret'] and k['rawg']):
        out.append('         Optional and free; more sources rank better. How: top-games --keys-help, or "Rating keys..." in the window.')
    return '\n'.join(out)


# ------------------------------------------------------------------ ratings
def ratings_dir():
    return os.path.join(C.O.dat_dir, 'ratings')


def _get_json(url, data=None, headers=None, timeout=60):
    req = urllib.request.Request(url, data=data, headers=dict({'User-Agent': USER_AGENT}, **(headers or {})))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


SEP = '\x1f'   # between other names in a ratings file


def _field(s):
    return re.sub('[\t\r\n\x1f]', ' ', str(s or ''))


def _num(x):
    """A rating as the PowerShell side writes it (shortest round-trip form)."""
    r = repr(float(x))
    return r[:-2] if r.endswith('.0') else r


def read_entries(path):
    """An IGDB or RAWG ratings file: "name<tab>rating<tab>votes<tab>other names" lines."""
    out = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\r\n').split('\t')
            if len(p) >= 3:
                out.append([p[0], float(p[1]), int(p[2]), p[3].split(SEP) if len(p) > 3 and p[3] else []])
    return out


def write_entries(path, entries):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        for e in entries:
            f.write(f"{_field(e[0])}\t{_num(e[1])}\t{int(e[2])}\t{SEP.join(_field(x) for x in e[3])}\n")


def read_launchbox(tpath):
    """The ratings file: "G<tab>platform<tab>name<tab>rating<tab>votes<tab>release type<tab>other names" and
    "M<tab>arcade set<tab>name" lines."""
    out = {'Platforms': {}, 'Mame': {}}
    with open(tpath, encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\r\n').split('\t')
            if p[0] == 'G' and len(p) >= 7:
                out['Platforms'].setdefault(p[1], []).append([p[2], float(p[3]), int(p[4]), p[6].split(SEP) if p[6] else [], p[5]])
            elif p[0] == 'M' and len(p) >= 3:
                out['Mame'][p[1]] = p[2]
    return out


def launchbox(days):
    """{'Platforms': {platform: [[name, rating 0-5, votes, [other names], release type]]}, 'Mame': {set: name}} from the LaunchBox
    Games Database (a 110 MB download, read once per refresh into a small file)."""
    d = ratings_dir()
    C.mkdir(d)
    zpath = os.path.join(d, 'launchbox-metadata.zip')
    jpath = os.path.join(d, 'launchbox-ratings-3.tsv')
    if C.stale(zpath, days):
        say('  downloading the LaunchBox Games Database (about 110 MB)...')
        try:
            C.download('https://gamesdb.launchbox-app.com/Metadata.zip', zpath + '.part', USER_AGENT, timeout=600)
            os.replace(zpath + '.part', zpath)
        except OSError as e:
            if not os.path.exists(zpath):
                raise RuntimeError(f'Could not download the LaunchBox ratings ({e}). top-games needs internet.')
            warn(f'Could not refresh the LaunchBox ratings ({e}); using the copy from {C.file_date(zpath)}')
    if os.path.exists(jpath) and os.path.getmtime(jpath) >= os.path.getmtime(zpath):
        return read_launchbox(jpath)
    say('  reading the LaunchBox ratings (a minute or so, once per download)...')
    import xml.etree.ElementTree as ET
    wanted = {p for v in SOURCES.values() for p in v[0]}
    games, alts = {}, {}
    with zipfile.ZipFile(zpath) as z:
        with z.open('Metadata.xml') as f:
            for _, el in ET.iterparse(f):
                if el.tag == 'Game':
                    p = el.findtext('Platform') or ''
                    if p in wanted and el.findtext('CommunityRating'):
                        try:
                            games[el.findtext('DatabaseID') or ''] = [p, el.findtext('Name') or '', float(el.findtext('CommunityRating')),
                                                                      int(el.findtext('CommunityRatingCount') or 0), el.findtext('ReleaseType') or '']
                        except ValueError:
                            pass
                    el.clear()
                elif el.tag == 'GameAlternateName':
                    alts.setdefault(el.findtext('DatabaseID') or '', []).append(el.findtext('AlternateName') or '')
                    el.clear()
                elif el.tag in ('GameImage', 'Emulator', 'EmulatorPlatform'):
                    el.clear()
        mame = {}
        with z.open('Mame.xml') as f:
            for _, el in ET.iterparse(f):
                if el.tag == 'MameFile':
                    mame[(el.findtext('FileName') or '').lower()] = el.findtext('Name') or ''
                    el.clear()
    with open(jpath, 'w', encoding='utf-8', newline='\n') as f:
        for gid, (p, name, rating, votes, kind) in games.items():
            others = SEP.join(_field(a) for a in alts.get(gid, []) if a)
            f.write(f'G\t{_field(p)}\t{_field(name)}\t{_num(rating)}\t{votes}\t{_field(kind)}\t{others}\n')
        for s, name in mame.items():
            f.write(f'M\t{_field(s)}\t{_field(name)}\n')
    return read_launchbox(jpath)


def igdb(system, k, days):
    """[[name, rating 0-5, votes, [other names]]] for a system from IGDB (cached), or [] without keys or on failure."""
    if not (k['igdb_id'] and k['igdb_secret']) or not SOURCES[system][1]:
        return []
    path = os.path.join(ratings_dir(), f'igdb-{system}.tsv')
    if not C.stale(path, days):
        return read_entries(path)
    try:
        if not igdb.token:
            t = _get_json('https://id.twitch.tv/oauth2/token', data=urllib.parse.urlencode(
                {'client_id': k['igdb_id'], 'client_secret': k['igdb_secret'], 'grant_type': 'client_credentials'}).encode())
            igdb.token = t['access_token']
        out = []
        ids = ','.join(str(i) for i in SOURCES[system][1])
        for page in range(6):   # the 3000 most-rated games
            body = (f'fields name,total_rating,total_rating_count,alternative_names.name; '
                    f'where platforms = ({ids}) & total_rating_count > 0; sort total_rating_count desc; limit 500; offset {page * 500};')
            rows = _get_json('https://api.igdb.com/v4/games', data=body.encode(),
                             headers={'Client-ID': k['igdb_id'], 'Authorization': f'Bearer {igdb.token}', 'Accept': 'application/json'})
            for r in rows:
                if r.get('total_rating') is not None:
                    out.append([r.get('name', ''), r['total_rating'] / 20.0, int(r.get('total_rating_count') or 0),
                                [x.get('name', '') for x in r.get('alternative_names') or []]])
            time.sleep(0.3)   # IGDB allows 4 requests a second
            if len(rows) < 500:
                break
    except (OSError, ValueError, KeyError) as e:
        warn(f'IGDB ratings for {system} could not be read ({e}); carrying on without them. Check the keys (top-games --keys-help).')
        return []
    C.mkdir(ratings_dir())
    write_entries(path, out)
    return read_entries(path)


igdb.token = None


def rawg(system, k, days):
    """[[name, rating 0-5, votes, []]] for a system from RAWG (cached), or [] without a key, platform or on failure."""
    if not k['rawg'] or not SOURCES[system][2]:
        return []
    path = os.path.join(ratings_dir(), f'rawg-{system}.tsv')
    if not C.stale(path, days):
        return read_entries(path)
    key = urllib.parse.quote(k['rawg'])
    try:
        if rawg.platforms is None:
            rawg.platforms, url = {}, f'https://api.rawg.io/api/platforms?key={key}&page_size=50'
            while url:
                d = _get_json(url)
                rawg.platforms.update({p['name'].lower(): p['id'] for p in d.get('results', [])})
                url = d.get('next')
        ids = [str(rawg.platforms[n.lower()]) for n in SOURCES[system][2] if n.lower() in rawg.platforms]
        if not ids:
            return []
        out = []
        for page in range(1, 16):   # the 600 most-added games
            d = _get_json(f"https://api.rawg.io/api/games?key={key}&platforms={','.join(ids)}&ordering=-added&page_size=40&page={page}")
            for r in d.get('results', []):
                if r.get('ratings_count'):
                    out.append([r.get('name', ''), float(r.get('rating') or 0), int(r['ratings_count']), []])
            if not d.get('next'):
                break
    except (OSError, ValueError, KeyError) as e:
        warn(f'RAWG ratings for {system} could not be read ({e}); carrying on without them. Check the key (top-games --keys-help).')
        return []
    C.mkdir(ratings_dir())
    write_entries(path, out)
    return read_entries(path)


rawg.platforms = None


def rank(system, lb, k, days, hacks=False):
    """The ranking of a system: [{'Title', 'Score', 'LaunchBox', 'IGDB', 'RAWG', 'Keys', 'Sets'}], best first.
    Each source's entries are joined by title (other names too); a game's score is all its votes pooled with
    PRIOR_VOTES votes of the system's average, so a few enthusiastic votes don't outrank a well-loved classic.
    Entries of one source are never joined to each other (two games can share another name); a name a game is
    known by first (its own name before other names) stays with it."""
    games, own, other = [], {}, {}

    def add(source, entries):
        best = {}
        for name, rating, votes, others in entries:   # one entry per title and source: the most-voted
            kk = C.top_key(name)
            if kk and (kk not in best or votes > best[kk][2]):
                best[kk] = (name, rating, votes, others)
        for kk, (name, rating, votes, others) in best.items():
            okeys = [C.top_key(o) for o in others]
            found = [own.get(kk), other.get(kk)] + [own.get(o) for o in okeys] + [other.get(o) for o in okeys]
            g = next((x for x in found if x is not None and x[source] is None), None)
            if g is None:
                g = {'Title': name, 'LaunchBox': None, 'IGDB': None, 'RAWG': None, 'Keys': set(), 'Sets': set()}
                games.append(g)
            g[source] = (rating, votes)
            g['Keys'].add(kk)
            own.setdefault(kk, g)
            for o in okeys:
                if o:
                    g['Keys'].add(o)
                    other.setdefault(o, g)

    # LaunchBox rates hacks and add-ons too: hacks only with --include-hacks, add-ons never
    lb_entries = [e[:4] for p in SOURCES[system][0] for e in lb['Platforms'].get(p, [])
                  if e[4] != 'DLC' and (hacks or e[4] != 'ROM Hack')]
    add('LaunchBox', lb_entries)
    add('IGDB', igdb(system, k, days))
    add('RAWG', rawg(system, k, days))
    if system == 'ARCADE':
        for s, name in lb['Mame'].items():
            g = own.get(C.top_key(name)) or other.get(C.top_key(name))
            if g:
                g['Sets'].add(s)
    votes = [(r, v) for g in games for r, v in (g[s] for s in ('LaunchBox', 'IGDB', 'RAWG') if g[s])]
    total = sum(v for _, v in votes)
    mean = sum(r * v for r, v in votes) / total if total else 3.0
    for g in games:
        got = [g[s] for s in ('LaunchBox', 'IGDB', 'RAWG') if g[s]]
        g['Votes'] = sum(v for _, v in got)
        g['Score'] = (sum(r * v for r, v in got) + PRIOR_VOTES * mean) / (g['Votes'] + PRIOR_VOTES)
    games.sort(key=lambda g: (-g['Score'], -g['Votes'], g['Title'].lower()))
    return games


def rated_counts(include_hacks=False):
    """How many games LaunchBox rates for each system (for the window), or None before the first download."""
    p = os.path.join(C.O.dat_dir or C.DEFAULT_DAT_DIR, 'ratings', 'launchbox-ratings-3.tsv')
    if not os.path.exists(p):
        return None
    key = (p, os.path.getmtime(p), include_hacks)
    if rated_counts.cache and rated_counts.cache[0] == key:
        return rated_counts.cache[1]
    try:
        lb = read_launchbox(p)
    except (OSError, ValueError):
        return None
    out = {s: len({C.top_key(e[0]) for pl in v[0] for e in lb['Platforms'].get(pl, [])
                   if e[4] != 'DLC' and (include_hacks or e[4] != 'ROM Hack')}) for s, v in SOURCES.items()}
    rated_counts.cache = (key, out)
    return out


rated_counts.cache = None


# ------------------------------------------------------------------ the folder
def check_target(t):
    """The top-games folder, refused when it could hold anything else: returns its full path."""
    if not t:
        raise SystemExit('Say where the top games go: --target <folder> (a new or empty folder, or one top-games made before). '
                         'Not your main collection: top-games clears the folder on every build.')
    if C.is_drive_root(t):
        raise SystemExit(f"top-games can't use a whole drive ({t}): give a new folder on it, such as {os.path.join(t.rstrip(chr(92) + '/') + os.sep, 'Top games')}.")
    t = os.path.abspath(t).rstrip('\\/')
    main = (C.CURATED_ROOT or '').strip()
    if main:
        main = os.path.abspath(main).rstrip('\\/')
        if C.under(t, main) or C.under(main, t):
            raise SystemExit(f'{t} is (or is inside, or holds) your main collection ({main}). top-games clears its folder on every build: '
                             'give it a folder of its own.')
    if os.path.isdir(t) and os.listdir(t) and not os.path.exists(os.path.join(t, MARKER)):
        raise SystemExit(f'{t} is not empty and was not made by top-games. Give it a new or empty folder: it is cleared on every build.')
    return t


def clear_previous(t):
    """Deletes what the last top-games build wrote in the folder (listed in its marker file)."""
    m = os.path.join(t, MARKER)
    if not os.path.exists(m):
        return
    with open(m, encoding='utf-8') as f:
        lines = [l.strip() for l in f if l.startswith('  ')]
    n = 0
    for name in lines:
        p = os.path.join(t, name)
        if not name or os.path.dirname(name) or not C.under(p, t) or C.same_path(p, t):
            continue   # only names directly in the folder
        if os.path.isdir(p):
            shutil.rmtree(p)
            n += 1
        elif os.path.exists(p):
            os.remove(p)
            n += 1
    os.remove(m)
    say(f'  cleared the last top-games build ({n} folders and files)')


def write_marker(t, names, top):
    C.mkdir(t)
    with open(os.path.join(t, MARKER), 'w', encoding='utf-8') as f:
        f.write('Made by top-games (EXPERIMENTAL) of Kid-Boffo\'s ROM Utilities: the best-rated '
                f'{top} games of each system. Every top-games build deletes what is listed below first,\n'
                'so put nothing of your own in those folders.\n\nWritten here:\n')
        for n in names:
            f.write(f'  {n}\n')


def folder_of(sys_):
    return CART.get(sys_) or DISC.get(sys_) or ARC[sys_]


def write_list(t, sys_, ranking, top, ranks_dir):
    """_top games.csv in a system folder: the ranking down to the last game kept, and what became of each.
    Returns (games kept, better-rated games not in your sets)."""
    d = os.path.join(t, folder_of(sys_))
    rep = os.path.join(d, '_cleanup report.csv')
    if not os.path.exists(rep):
        return 0, 0
    picked = {}   # what the build kept: rank -> name
    try:
        with open(os.path.join(ranks_dir, f'{sys_}.picked.tsv'), encoding='utf-8') as f:
            for line in f:
                p = line.rstrip('\r\n').split('\t')
                if p[0]:
                    picked[int(p[0])] = p[1] if len(p) > 1 else ''
    except (OSError, ValueError):
        pass
    # what the report says about each title: the file kept, or the rule that left it out (a rule's reason before
    # "another copy" and the like, which only say a better copy of the same game was found)
    status = {}
    minor = re.compile(r'^(identical copy|other version|another copy|another version|replaced by|not in the top|not a top game)', re.I)
    for r in C.read_csv(rep):
        names = [r.get('NoIntro', ''), r.get('Game', ''), r.get('Title', ''), r.get('Set', ''),
                 re.sub(r'\s*[\(\[].*$', '', os.path.splitext(os.path.basename(r.get('Output', '') or r.get('Source', '')))[0])]
        kept = r.get('Action') == 'kept' and r.get('Output')
        val = (0, f"in the collection: {os.path.basename(r['Output'])}") if kept else \
            (2 if minor.search(r.get('Reason', '')) else 1, 'left out: ' + re.sub(r'^left out \((.*)\)$', r'\1', r.get('Reason', '')))
        for n in names:
            kk = C.top_key(re.sub(r'\s*\(.*$', '', n)) if n else ''
            if kk and (kk not in status or val < status[kk]):
                status[kk] = val
    rows, have = [], 0
    for i, g in enumerate(ranking, 1):
        found = sorted(status[kk] for kk in g['Keys'] if kk in status)
        if i in picked:
            st = found[0][1] if found and found[0][0] == 0 else 'in the collection'
            have += 1
        elif found and found[0][0] == 1:
            st = found[0][1]
        elif found:
            st = 'in your sets, not kept (another version, or below the cut)'
        else:
            st = 'not in your sets'
        rows.append({'Rank': i, 'Game': g['Title'], 'Score': f"{g['Score']:.2f}",
                     'LaunchBox': f"{g['LaunchBox'][0]:.2f} ({g['LaunchBox'][1]} votes)" if g['LaunchBox'] else '',
                     'IGDB': f"{g['IGDB'][0]:.2f} ({g['IGDB'][1]} votes)" if g['IGDB'] else '',
                     'RAWG': f"{g['RAWG'][0]:.2f} ({g['RAWG'][1]} votes)" if g['RAWG'] else '', 'Status': st})
        if have >= len(picked) and i >= max(picked or [0]):
            break
    C.write_csv(os.path.join(d, '_top games.csv'), rows, ['Rank', 'Game', 'Score', 'LaunchBox', 'IGDB', 'RAWG', 'Status'])
    return have, sum(1 for r in rows if r['Status'] == 'not in your sets')


# ------------------------------------------------------------------ the command
def add_parser(sub):
    p = sub.add_parser('top-games', help='EXPERIMENTAL: a separate collection of the best-rated games (needs internet).',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--target', help='The folder for the top games: new, empty, or made by top-games before (it is cleared on every build). '
                   'Never your main collection. Default: the window\'s choice (ROM_TOP_TARGET).')
    p.add_argument('--top', type=int, default=50, metavar='N', help='How many games of each system (default 50; the window offers 25 to 500).')
    p.add_argument('--only', action='append', default=[], help='Systems to do (default all): ' + ' '.join(ALL))
    p.add_argument('--plan', action='store_true', help='Show the rankings and what would be kept; write nothing in the folder.')
    p.add_argument('--ignore-rules', action='store_true', help='The ratings alone decide: no category, multi-pack or exception rules.')
    p.add_argument('--include-hacks', action='store_true', help='Hacks can make the list (only when rated under their own name).')
    p.add_argument('--no-art', action='store_true', help='No cover art.')
    p.add_argument('--keys-help', action='store_true', help='How to get the optional IGDB and RAWG keys (free), and where to put them.')
    p.add_argument('--workspace', help='Temporary folder for unpacking archives, this run.')
    C.add_region_args(p)
    for flag in ('translations', 'prototypes', 'unlicensed', 'homebrew'):
        p.add_argument(f'--drop-{flag}', action='store_true', help=f'Leave out {flag}.')
    C.add_keep_args(p)
    p.add_argument('--no-zip', action='store_true', help='Copy ROM files as they are instead of zipping them.')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    if a.keys_help:
        say(KEYS_HELP)
        return 0
    if a.top < 1:
        raise SystemExit('--top: give a number of games, 1 or more.')
    only = [x.upper() for x in C.split_list(a.only)]
    for o in only:
        if o not in ALL:
            raise SystemExit(f"--only: unknown system '{o}'. Use: {', '.join(ALL)}")
    selected = [s for s in ALL if s in only] if only else ALL
    t = check_target(a.target or C.setting('ROM_TOP_TARGET', C.gui_saved('TopTarget') or ''))
    if a.workspace:
        os.environ['ROM_WORKSPACE'] = os.path.abspath(a.workspace)
        C.WORK_ROOT = os.environ['ROM_WORKSPACE'].rstrip('\\/')
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    order = C.apply_region_options(a)
    say('*** top-games is EXPERIMENTAL and needs internet. Use it only on a folder you don\'t mind having cleared and built again.')
    say(f'Top games: {t} on {C.drive_text(t)}; the best {a.top} of each system'
        + ('; ratings only (--ignore-rules)' if a.ignore_rules else '; your rules apply')
        + ('; hacks can make the list' if a.include_hacks else ''))
    k = keys()
    say(keys_blurb(k))

    say('\n##### Ratings')
    lb = launchbox(a.max_age_days)
    ranks_dir = os.path.join(C.WORK_ROOT, 'top-games', 'ranks')
    shutil.rmtree(ranks_dir, ignore_errors=True)
    C.mkdir(ranks_dir)
    rankings = {}
    for s in selected:
        r = rank(s, lb, k, a.max_age_days, a.include_hacks)
        rankings[s] = r
        keys_, sets = {}, {}
        with open(os.path.join(ranks_dir, f'{s}.tsv'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(f'N\t{a.top}\n')
            for i, g in enumerate(r, 1):
                for kk in sorted(g['Keys']):
                    if kk not in keys_:
                        keys_[kk] = i
                        f.write(f'K\t{_field(kk)}\t{i}\n')
                for st in sorted(g['Sets']):
                    if st not in sets:
                        sets[st] = i
                        f.write(f'S\t{_field(st)}\t{i}\n')
        note = f' (asked for {a.top}: every rated game you have is kept)' if a.top > len(r) else ''
        best = ', '.join(g['Title'] for g in r[:3])
        say(f'  {s}: {len(r):,} rated games known{note}' + (f'; best: {best}' if best else ''))
        if not r:
            warn(f'{s}: no ratings found, so no {s} games will be kept.')

    # the build steps keep only the ranked games (common.top_pick), in this folder
    os.environ['ROM_TOP_RANKS'] = ranks_dir
    os.environ['ROM_TARGET'] = t
    os.environ['ROMTOOLS_TARGET_SHOWN'] = '1'
    C.CURATED_ROOT = t
    common = rule_switches(a, order, categories=not a.ignore_rules)
    if not a.include_hacks:
        common.append('--drop-hacks')
    steps = Steps(common, False)
    if a.plan:
        rep = os.path.join(C.REPORT_DIR, 'top games plan')
        for kind, tool in ((CART, 'clean-roms'), (DISC, 'clean-discs')):
            systems = [s for s in selected if s in kind]
            if systems:
                steps.run(f"Plan: {', '.join(systems)}", tool, ['--mode', 'plan', '--only', ','.join(systems), '--report-dir', rep])
        if 'ARCADE' in selected:
            steps.run('Plan: ARCADE', 'clean-arcade', ['--mode', 'plan', '--report-dir', rep])
        say(f'\nPlan only: nothing was written in {t}. The plans are in {rep} ("kept" rows are the top games you have).')
        say(keys_blurb(k))
        return 1 if steps.failures else 0

    say('\n##### Clearing the folder')
    clear_previous(t)
    write_marker(t, [folder_of(s) for s in selected] + ['_reports'], a.top)
    rep = os.path.join(t, '_reports')
    for kind, tool in ((CART, 'clean-roms'), (DISC, 'clean-discs')):
        systems = [s for s in selected if s in kind]
        if systems:
            steps.run(f"Build: {', '.join(systems)}", tool, ['--mode', 'copy', '--only', ','.join(systems), '--report-dir', rep])
    if 'ARCADE' in selected:
        steps.run('Build: ARCADE', 'clean-arcade', ['--mode', 'copy', '--report-dir', rep])
    if not a.no_art:
        art = [x for s in selected if os.path.isdir(os.path.join(t, folder_of(s))) for x in (['FBNEO', 'MAME'] if s == 'ARCADE' else [s])]
        if art:
            steps.run('Cover art', 'cover-art', ['--only', ','.join(art)])

    say('\n##### Top games')
    for s in selected:
        have, missing = write_list(t, s, rankings[s], a.top, ranks_dir)
        if os.path.isdir(os.path.join(t, folder_of(s))):
            extra = f'; {missing} better-rated games are not in your sets' if missing else ''
            say(f'  {s}: {have} of the top {a.top} kept{extra} (see {folder_of(s)}\\_top games.csv)')
    say(f'\nTop games: {t}')
    say(keys_blurb(k))
    if steps.failures:
        warn('Some steps failed: ' + '; '.join(steps.failures))
        return 1
    return 0
