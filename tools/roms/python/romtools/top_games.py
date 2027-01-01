"""top-games (EXPERIMENTAL): builds a separate collection of only the best-rated games of each system, from your folders.

*** Experimental. Needs internet. Use it only on a folder you don't mind having cleared completely and built
*** again: never your main collection, and not a micro SD card or a collection you have put work into.

How it works:
  1. Ratings are downloaded (needs internet) and kept for --max-age-days:
       - LaunchBox Games Database community ratings: always, no key needed;
       - IGDB (critic and user ratings): when IGDB_CLIENT_ID and IGDB_CLIENT_SECRET are set;
       - RAWG (user ratings): when RAWG_API_KEY is set;
       - arcade games: Progetto-SNAPS' bestgames.ini (AntoPISA's scores of about 3,500 arcade games, no key needed);
       - vouchers, for games rated by too few people: one many people play, speedrun or read about is ranked
         anyway (when rated above the quality cut). RetroAchievements (how many play it there; when RA_API_KEY is
         set), IGDB (its share of IGDB's "played" marks; with the IGDB keys), speedrun.com (how many speedrun it;
         no key) and Wikipedia (how many read its article a day; no key). Only those games are looked up.
     The keys are optional: without them, LaunchBox alone is used. --keys-help says how to get them (free).
  2. Each system's games are ranked. Ratings are weighted by how many people voted, so a game rated 5 stars by
     ten people doesn't beat a classic rated 4.7 by a thousand; where several sources rate a game, they are pooled.
  3. The collection is built the usual way (clean-roms, clean-discs, clean-arcade: one version per game by your
     region order, plain names, zipped), keeping only the --top N best-rated games of each system that are in
     your folders, then cover art is fetched. Each system folder gets "_top games.csv": the ranking down to the last
     game kept, with each game's ratings and whether it is in the collection, not in your folders, or left out by a rule.

The rules: by default the rule switches you give apply (e.g. --drop-all leaves out sports games even when they are
top-rated). --ignore-rules leaves out the category, multi-pack and exception rules and --leave-out: the ratings
alone decide. Hacks are left out unless --include-hacks (a hack only counts when it is rated under its own name).

Not ranked (so never kept):
  - packs and compilations (their games are ranked on their own), and the console games of multi-game arcade boards;
  - --leave-out kinds of games, by LaunchBox's genres (and for arcade games, catver.ini's): educational and casino
    games by default (quiz, board too);
  - with --drop-homebrew / --drop-unlicensed, homebrew / unlicensed games;
  - games rated by too few people: the bar is set per system (about 20 votes on big systems, 3 on small ones like
    the WonderSwan; 30 on the C64, whose ratings were stuffed, or 20 for games IGDB also knows), or --min-votes.
The bottom third of each system's ranked games is left out (the quality cut), so a system can get fewer than
--top; --fill fills up to --top anyway (still only ranked games). Each system's "_top games.csv" and the build reports say why
a game was left out.

The folder (--target) must be new, empty, or one top-games made before: a rebuild deletes everything it wrote there
last time first. It is refused when it is (or is inside, or holds) your main collection, or a whole drive.
"""

import argparse
import http.client
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from . import common as C
from .common import say, warn
from .slow import Slow
from .update import ALL, ARC, CART, DISC, Steps, rule_switches

MARKER = '_top games collection.txt'
PRIOR_VOTES = 25                  # how many votes of the system's average a rating is weighed against
# IGDB and RAWG rate a game, not one system's version of it: a game's rating counts on a system only when it came out
# there first (or within FIRST_GRACE of its first release). The Japanese twins of a system count as the same system.
FIRST_GRACE = 183 * 86400
IGDB_TWINS = {'NES': [99, 51], 'SNES': [58], 'N64': [416]}   # Famicom, Famicom Disk System, Super Famicom, 64DD
IGDB_NOT_GAMES = {1, 2, 3, 5, 6, 7, 13, 14}   # game types: DLC, expansion, bundle, mod, episode, season, pack, update
USER_AGENT = 'rom-tools/1.0 (top-games)'
# Kinds of games --leave-out can leave out (education and casino by default), by LaunchBox's genres.
# A compilation is never ranked (its games are, on their own), so that genre always counts.
KINDS = {'education': 'educational', 'casino': 'casino', 'quiz': 'quiz or trivia', 'board': 'board'}
KINDS_HELP = {'education': 'learning, typing, drawing', 'casino': 'pachinko, slots, poker, blackjack', 'quiz': 'quiz and trivia',
              'board': 'chess, mahjong, shogi, Monopoly'}
DEFAULT_LEAVE_OUT = ('education', 'casino')
GENRE_KINDS = {'Education': 'education', 'Casino': 'casino', 'Quiz': 'quiz', 'Board Game': 'board'}
# Games rated by too few people aren't ranked: a system's bar is the votes of its 300th most-voted game, at least
# MIN_VOTES_LOW and at most MIN_VOTES_HIGH (big systems need about 20 votes, small ones like the WonderSwan 3).
# The C64's LaunchBox ratings were stuffed (dozens of obscure games, most starting with a digit, rated near 5 by
# 20-29 people), so it needs 30; a game IGDB also lists on the C64 needs only MIN_VOTES_IGDB's 20 (IGDB knows the
# real classics with that few votes, Wizard of Wor or Defender of the Crown, and none of the stuffed ones). Without
# an IGDB key every C64 game needs 30.
MIN_VOTES_RANK, MIN_VOTES_LOW, MIN_VOTES_HIGH = 300, 3, 20
MIN_VOTES_SYSTEM = {'C64': 30}
MIN_VOTES_IGDB = {'C64': 20}
# Homebrew that stays even with --drop-homebrew (the user's choice: well-loved games made long after their system)
TOP_HOMEBREW_KEPT = ('Assembloids',)
# Arcade games: catver.ini's genres (the one clean-arcade uses) say what kind a set is, too
CATVER_KINDS = ((re.compile(r'^(Casino|Slot Machine|Gambling|Medal Game)\b'), 'casino'), (re.compile(r'^Quiz\b'), 'quiz'),
                (re.compile(r'^(Tabletop|Board Game)\b'), 'board'))
CATVER_PACK = re.compile(r'^MultiGame / Compilation\b')
# Progetto-SNAPS' bestgames.ini: AntoPISA's scores of arcade games (0 to 100, in bands of 10), refreshed with each
# MAME release. One person's opinion, so it weighs as SNAPS_VOTES votes in the score: a nudge. It doesn't count
# towards the votes a game needs to be ranked (MIN_VOTES_RANK): those are people's votes.
# No license is given for it, so it is downloaded to dat\ratings, never shipped.
SNAPS_URL = 'https://raw.githubusercontent.com/AntoPISA/MAME_SupportFiles/main/bestgames.ini/bestgames.ini'
SNAPS_VOTES = 10
SOURCE_NAMES = ('LaunchBox', 'IGDB', 'RAWG', 'SNAPS')
# RetroAchievements: how many people play a game there (with its achievements). A game rated by too few people, but
# rated above the system's quality cut, is ranked anyway when at least RA_MIN_PLAYERS play it there.
# RetroAchievements' own system numbers; the run checks them against its list of systems (the word given here must
# be in the name) and leaves out any that doesn't match.
RA_MIN_PLAYERS = 1000
RA_CONSOLES = {'NES': (7, 'NES'), 'SNES': (3, 'SNES'), 'GB': (4, 'Game Boy'), 'GBC': (6, 'Game Boy Color'),
               'GBA': (5, 'Game Boy Advance'), 'MD': (1, 'Genesis'), 'N64': (2, 'Nintendo 64'), 'PCE': (8, 'PC Engine'),
               'WSC': (53, 'WonderSwan'), 'NDS': (18, 'DS'), '3DS': (62, '3DS'), 'LYNX': (13, 'Lynx'), 'A2600': (25, '2600'), 'A5200': (50, '5200'),
               'GG': (15, 'Game Gear'), 'SMS': (11, 'Master System'), 'SG1000': (33, 'SG-1000'), 'A7800': (51, '7800'), 'COLECO': (44, 'ColecoVision'), 'INTV': (45, 'Intellivision'), 'VECTREX': (46, 'Vectrex'), 'CHANF': (57, 'Channel F'), 'POKEMINI': (24, 'Pokemon Mini'), 'MSX': (29, 'MSX'), 'JAGUAR': (17, 'Jaguar'), 'AMIGA': (35, 'Amiga'), 'VB': (28, 'Virtual Boy'), 'NGP': (14, 'Neo Geo Pocket'), 'PS1': (12, 'PlayStation'),
               'PS2': (21, 'PlayStation 2'), 'PSP': (41, 'PlayStation Portable'), 'SAT': (39, 'Saturn'), 'DC': (40, 'Dreamcast'),
               'PCECD': (76, 'PC Engine CD'), 'SCD': (9, 'Sega CD'), '3DO': (43, '3DO'), 'NGCD': (56, 'Neo Geo CD'), 'GC': (16, 'GameCube'), 'ARCADE': (27, 'Arcade')}
RA_API = 'https://retroachievements.org/API/'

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
    '3DS': (['Nintendo 3DS'], [37], ['Nintendo 3DS']),
    'LYNX': (['Atari Lynx'], [61], ['Atari Lynx']),
    'A2600': (['Atari 2600'], [59], ['Atari 2600']),
    'A5200': (['Atari 5200'], [66], ['Atari 5200']),
    'GG': (['Sega Game Gear'], [35], ['Game Gear']),
    'SMS': (['Sega Master System'], [64], ['SEGA Master System']),
    'SG1000': (['Sega SG-1000'], [84], []),
    'A7800': (['Atari 7800'], [60], ['Atari 7800']),
    'COLECO': (['ColecoVision'], [68], []),
    'INTV': (['Mattel Intellivision'], [67], []),
    'VECTREX': (['GCE Vectrex'], [70], []),
    'CHANF': (['Fairchild Channel F'], [127], []),
    'POKEMINI': (['Nintendo Pokemon Mini'], [166], []),
    'C64': (['Commodore 64'], [15], []),
    'MSX': (['Microsoft MSX', 'Microsoft MSX2', 'Microsoft MSX2+'], [27, 53], []),
    'JAGUAR': (['Atari Jaguar'], [62], ['Jaguar']),
    'AMIGA': (['Commodore Amiga', 'Commodore Amiga CD32', 'Commodore CDTV'], [16, 114, 158], ['Commodore / Amiga']),
    'VB': (['Nintendo Virtual Boy'], [87], []),
    'NGP': (['SNK Neo Geo Pocket Color', 'SNK Neo Geo Pocket'], [120, 119], []),
    'PS1': (['Sony Playstation'], [7], ['PlayStation']),
    'PS2': (['Sony Playstation 2'], [8], ['PlayStation 2']),
    'PSP': (['Sony PSP'], [38], ['PSP']),
    'SAT': (['Sega Saturn'], [32], ['SEGA Saturn']),
    'DC': (['Sega Dreamcast'], [23], ['Dreamcast']),
    'PCECD': (['NEC TurboGrafx-CD'], [150], []),
    'SCD': (['Sega CD', 'Sega CD 32X'], [78, 482], ['SEGA CD']),
    '3DO': (['3DO Interactive Multiplayer'], [50], ['3DO']),
    'NGCD': (['SNK Neo Geo CD'], [136], []),
    'GC': (['Nintendo GameCube'], [21], ['GameCube']),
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

RetroAchievements (how many people play a game; vouches for games rated by too few people):
  1. Make a free account at https://retroachievements.org ("Sign up"; confirm your email).
  2. Open your settings, https://retroachievements.org/settings (or the control panel,
     https://retroachievements.org/controlpanel.php): copy the "Web API Key".

No key is needed for speedrun.com and Wikipedia (they vouch for games rated by too few people, as does IGDB
with its key): they are always used.

Where to put them (they are personal: never put them in the tools folder or share them):
  - In the window: Top games tab, "Rating keys...": paste them and press Save.
  - Or as user environment variables (Windows: in a terminal, then open a new one):
        setx IGDB_CLIENT_ID "your client id"
        setx IGDB_CLIENT_SECRET "your client secret"
        setx RAWG_API_KEY "your key"
        setx RA_API_KEY "your web API key"
    Linux / macOS: export the same names in your shell profile (~/.bashrc, ~/.zshrc).
"""


def keys():
    return {'igdb_id': C.setting('IGDB_CLIENT_ID', ''), 'igdb_secret': C.setting('IGDB_CLIENT_SECRET', ''),
            'rawg': C.setting('RAWG_API_KEY', ''), 'ra': C.setting('RA_API_KEY', '')}


def keys_blurb(k):
    """One line per source, for the start and end of a run: which are used, and how to add the others."""
    out = ['Ratings: LaunchBox Games Database (community ratings, no key needed)']
    out.append('         IGDB: used' if k['igdb_id'] and k['igdb_secret'] else
               '         IGDB: not used (no key: set IGDB_CLIENT_ID and IGDB_CLIENT_SECRET)')
    out.append('         RAWG: used' if k['rawg'] else '         RAWG: not used (no key: set RAWG_API_KEY)')
    out.append("         Arcade: Progetto-SNAPS' bestgames.ini too (no key needed)")
    out.append('         RetroAchievements: used (vouches for games rated by too few people)' if k.get('ra') else
               '         RetroAchievements: not used (no key: set RA_API_KEY)')
    out.append('         speedrun.com and Wikipedia: used (vouch for games rated by too few people; no key needed)')
    if not (k['igdb_id'] and k['igdb_secret'] and k['rawg'] and k.get('ra')):
        out.append('         Optional and free; more sources rank better. How: top-games --keys-help, or "Rating keys..." in the window.')
    for s, notes in LIMIT_NOTES.items():
        if notes:
            out.append(f'         {s} ran out of requests during this run, so these systems used what was there: {"; ".join(notes)}. '
                       'Run top-games again later to fill them in.')
    return '\n'.join(out)


# ------------------------------------------------------------------ ratings
def ratings_dir():
    return os.path.join(C.O.dat_dir, 'ratings')


class OutOfRequests(Exception):
    """A rating source says no more requests are allowed for now (too many a second, or the monthly allowance used)."""


# IGDB and RAWG: the sources out of requests this run, and what each system got instead (for the summary)
OUT_OF_REQUESTS = set()
UNREACHABLE = set()   # sources that could not be reached this run: not asked again
LIMIT_NOTES = {'IGDB': [], 'RAWG': [], 'RetroAchievements': [], 'speedrun.com': [], 'Wikipedia': []}


WAITED = {}   # site -> how many seconds this run has waited for it because it was asked too much
WAIT_MOST = [None]   # no more than this many seconds a site (None: as long as it takes); an export sets it


def _get_json(url, data=None, headers=None, timeout=60, patient=False):
    """JSON from a rating source. HTTP 429 (too many requests) is retried a few times after a short wait (patient: more
    times, waiting longer, as Wikipedia asks); when it persists, or the source says its allowance is used up,
    OutOfRequests is raised. An answer cut off on the way (the connection dropped mid-download) is asked again a few
    times; when it keeps happening, OSError is raised (a source "could not be read": the run carries on)."""
    req = urllib.request.Request(url, data=data, headers=dict({'User-Agent': USER_AGENT}, **(headers or {})))
    tries, longest = (6, 60) if patient else (4, 10)
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode('utf-8'))
        except http.client.HTTPException as e:   # IncompleteRead and the like: not an OSError
            if attempt < tries - 1:
                time.sleep(2 ** attempt)
                continue
            raise OSError(f'the answer was cut off ({type(e).__name__})') from e
        except urllib.error.HTTPError as e:
            try:
                body = e.read().decode('utf-8', 'replace')[:300]
            except Exception:
                body = ''
            if e.code == 429:
                try:
                    wait = float(e.headers.get('Retry-After') or 0)
                except ValueError:
                    wait = 0
                site = urllib.parse.urlsplit(url).hostname or url
                pause = max(wait, (5 if patient else 1) * 2 ** attempt)
                if attempt < tries - 1 and wait <= longest and (WAIT_MOST[0] is None or WAITED.get(site, 0) + pause <= WAIT_MOST[0]):
                    WAITED[site] = WAITED.get(site, 0) + pause
                    if pause >= 5:
                        say(f'  {site} is busy: asking again in {pause:.0f} seconds')
                    time.sleep(pause)
                    continue
                raise OutOfRequests(f'HTTP 429, too many requests{": " + body.strip() if body.strip() else ""}')
            if e.code in (401, 403) and re.search(r'limit|quota|exceed', body, re.I):
                raise OutOfRequests(f'HTTP {e.code}: {body.strip()}')
            raise


SEP = '\x1f'   # between other names in a ratings file


def _field(s):
    return re.sub('[\t\r\n\x1f]', ' ', str(s or ''))


def _num(x):
    """A rating as the PowerShell side writes it (shortest round-trip form)."""
    r = repr(float(x))
    return r[:-2] if r.endswith('.0') else r


def read_entries(path):
    """An IGDB or RAWG ratings file: "name<tab>rating<tab>votes<tab>other names<tab>tag" lines. The tag says whether the
    rating counts on this system: IGDB "first" (came out here first, and only here then), "shared" (came out on other
    systems at about the same time), "later" (a port or later release), "pack" (a bundle, add-on and the like); RAWG
    "one" (on one family of systems only) or "many"."""
    out = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\r\n').split('\t')
            if len(p) >= 3:
                out.append([p[0], round(float(p[1]), 4), int(p[2]), p[3].split(SEP) if len(p) > 3 and p[3] else [], p[4] if len(p) > 4 else ''])
    return out


def write_entries(path, entries):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        for e in entries:
            f.write(f"{_field(e[0])}\t{_num(e[1])}\t{int(e[2])}\t{SEP.join(_field(x) for x in e[3])}\t{e[4]}\n")


def read_launchbox(tpath):
    """The ratings file: "G<tab>platform<tab>name<tab>rating<tab>votes<tab>release type<tab>other names<tab>genres<tab>year" (one made
    before 2.20.0 has no year) and "M<tab>arcade set<tab>name" lines."""
    out = {'Platforms': {}, 'Mame': {}}
    with open(tpath, encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\r\n').split('\t')
            if p[0] == 'G' and len(p) >= 7:
                out['Platforms'].setdefault(p[1], []).append([p[2], float(p[3]), int(p[4]), p[6].split(SEP) if p[6] else [], p[5],
                                                              p[7].split(SEP) if len(p) > 7 and p[7] else [], p[8] if len(p) > 8 else ''])
            elif p[0] == 'M' and len(p) >= 3:
                out['Mame'][p[1]] = p[2]
    return out


LB_FILE = 'launchbox-ratings-5.tsv'
SEED_RATINGS = os.path.join('ratings', LB_FILE)   # shipped in tools/roms/dat-seed (dat-seed command)


def _drop_old(d, pattern):
    """Deletes the older versions of a ratings file (e.g. igdb-NES-2.tsv once igdb-NES-3.tsv is written)."""
    m = re.match(r'^(.*-)(\d+)(\.tsv)$', pattern)
    for n in os.listdir(d) if os.path.isdir(d) else []:
        mm = re.match('^' + re.escape(m.group(1)) + r'(\d+)' + re.escape(m.group(3)) + '$', n)
        if mm and int(mm.group(1)) < int(m.group(2)):
            try:
                os.remove(os.path.join(d, n))
            except OSError:
                pass


def _restore_seed_ratings(tpath):
    """No LaunchBox ratings yet: copy the ones shipped with the tools, dated as when they were packed, so a download
    replaces them once they are out of date and the internet works."""
    src = os.path.join(C.SEED_DIR, SEED_RATINGS)
    if os.path.exists(tpath) or not os.path.exists(src):
        return
    shutil.copyfile(src, tpath)
    when = C.seed_info().get(SEED_RATINGS)
    if when:
        os.utime(tpath, (when.timestamp(), when.timestamp()))
    say(f'  Using the LaunchBox ratings shipped with the tools (packed {C.file_date(tpath)}); newer ones are downloaded when '
        'they are out of date and the internet works.')


def _has_newest_system(jpath):
    """Whether a ratings file holds the GameCube, the system added last: one made before that (up to 2.5.0, or by the PowerShell
    version) has no ratings for it, and is made again."""
    with open(jpath, 'rb') as f:
        return b'\nG\tNintendo GameCube\t' in f.read()


def ratings_file():
    """The LaunchBox ratings to read when nothing may be downloaded: yours, or the shipped ones when yours are from before the newest
    systems; None when there are none."""
    have = [p for p in (os.path.join(ratings_dir(), LB_FILE), os.path.join(C.SEED_DIR, SEED_RATINGS)) if os.path.exists(p)]
    return next((p for p in have if _has_newest_system(p)), have[0] if have else None)


def _year(el):
    """The year a game came out. A date without a year of its own can be the day somebody typed it in."""
    y = el.findtext('ReleaseYear') or ''
    if not y:
        y = (el.findtext('ReleaseDate') or '')[:4]
        y = y if y < '2015' or el.findtext('ReleaseType') != 'Released' else ''
    return y if re.match(r'^(19[5-9]|20)\d+$', y) and len(y) == 4 else ''


def launchbox(days):
    """{'Platforms': {platform: [[name, rating 0-5, votes, [other names], release type, [genres], year]]}, 'Mame': {set: name}} from the LaunchBox
    Games Database: a 110 MB download, read once per download into a small ratings file (the one shipped with the
    tools when there is none yet). Without internet, the ratings already there are used."""
    d = ratings_dir()
    C.mkdir(d)
    zpath = os.path.join(d, 'launchbox-metadata.zip')
    jpath = os.path.join(d, LB_FILE)
    if os.path.exists(jpath) and not _has_newest_system(jpath):
        os.remove(jpath)
    _restore_seed_ratings(jpath)
    zip_newer = os.path.exists(zpath) and os.path.exists(jpath) and os.path.getmtime(zpath) > os.path.getmtime(jpath) + 1
    if os.path.exists(jpath) and not zip_newer and not C.stale(jpath, days):
        return read_launchbox(jpath)
    if C.stale(zpath, days):
        say('  Downloading the LaunchBox Games Database (about 110 MB)...')
        try:
            C.download('https://gamesdb.launchbox-app.com/Metadata.zip', zpath + '.part', USER_AGENT, timeout=600)
            C.replace(zpath + '.part', zpath)
        except OSError as e:
            if not os.path.exists(zpath) and not os.path.exists(jpath):
                raise RuntimeError(f'Could not download the LaunchBox ratings ({e}). top-games needs internet the first time.')
            have = zpath if os.path.exists(zpath) and (not os.path.exists(jpath) or os.path.getmtime(zpath) > os.path.getmtime(jpath)) else jpath
            warn(f'Could not refresh the LaunchBox ratings ({e}); using the ones from {C.file_date(have)}.')
    if not os.path.exists(zpath) or (os.path.exists(jpath) and os.path.getmtime(jpath) >= os.path.getmtime(zpath) - 1):
        return read_launchbox(jpath)
    say('  Reading the LaunchBox ratings (a minute or so, once per download)...')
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
                                                                      int(el.findtext('CommunityRatingCount') or 0), el.findtext('ReleaseType') or '',
                                                                      [x.strip() for x in (el.findtext('Genres') or '').split(';') if x.strip()], _year(el)]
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
        for gid, (p, name, rating, votes, kind, genres, year) in games.items():
            others = SEP.join(_field(a) for a in alts.get(gid, []) if a)
            f.write(f'G\t{_field(p)}\t{_field(name)}\t{_num(rating)}\t{votes}\t{_field(kind)}\t{others}\t{SEP.join(_field(x) for x in genres)}\t{year}\n')
        for s, name in mame.items():
            f.write(f'M\t{_field(s)}\t{_field(name)}\n')
    zt = os.path.getmtime(zpath)
    os.utime(jpath, (zt, zt))   # as old as the download it was read from
    _drop_old(d, LB_FILE)
    return read_launchbox(jpath)


def _out_of_requests(source, system, path, partial, why=''):
    """The ratings a system gets once a source is out of requests: what this run got before it stopped, else the
    last saved copy (even an old one), else none. Noted for the summary; a partial list is not saved."""
    if why:
        OUT_OF_REQUESTS.add(source)
        warn(f'{source} has no requests left for now ({why}). Carrying on with the ratings already fetched; '
             f'run top-games again later to fill in the rest.')
    old = read_entries(path) if os.path.exists(path) else []
    if partial and len(partial) >= len(old):
        LIMIT_NOTES[source].append(f'{system} (only the first {len(partial)} ratings)')
        return partial
    if old:
        LIMIT_NOTES[source].append(f'{system} (the saved copy from {C.file_date(path)})')
        return old
    LIMIT_NOTES[source].append(f'{system} (none)')
    return []


def igdb(system, k, days):
    """[[name, rating 0-5, votes, [other names], tag]] for a system from IGDB (cached), or [] without keys or on failure."""
    if not (k['igdb_id'] and k['igdb_secret']) or not SOURCES[system][1]:
        return []
    path = os.path.join(ratings_dir(), f'igdb-{system}-3.tsv')
    if not C.stale(path, days):
        return read_entries(path)
    if 'IGDB' in OUT_OF_REQUESTS:
        return _out_of_requests('IGDB', system, path, None)
    if 'IGDB' in UNREACHABLE:
        return read_entries(path) if os.path.exists(path) else []
    out = []
    try:
        if not igdb.token:
            t = _get_json('https://id.twitch.tv/oauth2/token', data=urllib.parse.urlencode(
                {'client_id': k['igdb_id'], 'client_secret': k['igdb_secret'], 'grant_type': 'client_credentials'}).encode())
            igdb.token = t['access_token']
        group = set(SOURCES[system][1]) | set(IGDB_TWINS.get(system, []))
        ids = ','.join(str(i) for i in SOURCES[system][1] + IGDB_TWINS.get(system, []))
        for page in range(6):   # the 3000 most-rated games
            body = (f'fields name,total_rating,total_rating_count,alternative_names.name,game_type,release_dates.platform,release_dates.date; '
                    f'where platforms = ({ids}) & total_rating_count > 0; sort total_rating_count desc; limit 500; offset {page * 500};')
            rows = _get_json('https://api.igdb.com/v4/games', data=body.encode(),
                             headers={'Client-ID': k['igdb_id'], 'Authorization': f'Bearer {igdb.token}', 'Accept': 'application/json'})
            for r in rows:
                if r.get('total_rating') is not None:
                    out.append([r.get('name', ''), round(r['total_rating'] / 20.0, 4), int(r.get('total_rating_count') or 0),
                                [x.get('name', '') for x in r.get('alternative_names') or []], igdb_tag(r, group)])
            time.sleep(0.3)   # IGDB allows 4 requests a second
            if len(rows) < 500:
                break
    except OutOfRequests as e:
        return _out_of_requests('IGDB', system, path, out, str(e))
    except (OSError, ValueError, KeyError) as e:
        old = os.path.exists(path)
        down = isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError)
        if down:
            UNREACHABLE.add('IGDB')
        warn(f'IGDB ratings for {system} could not be read ({e}); carrying on ' + (f'with the saved copy from {C.file_date(path)}.' if old else
             'without them.') + (' IGDB is not asked again in this run (saved copies are still used).' if down else
                                 ' Check the keys (top-games --keys-help).'))
        return read_entries(path) if old else []
    C.mkdir(ratings_dir())
    write_entries(path, out)
    _drop_old(ratings_dir(), os.path.basename(path))
    return read_entries(path)


igdb.token = None


def igdb_tag(r, group):
    """Whether an IGDB game's rating counts on the system with these platform ids: 'first' when it came out there first
    (or about then) and nowhere else then, 'shared' when it came out on other systems at about the same time too (the
    rating is of all of them: a handheld version of a console game is often another game), 'later' for a port or later
    release, 'pack' for a bundle, add-on and the like."""
    gt = r.get('game_type')
    if isinstance(gt, dict):
        gt = gt.get('id')
    if gt in IGDB_NOT_GAMES:
        return 'pack'
    dates = [(d.get('platform'), d['date']) for d in r.get('release_dates') or [] if d.get('date')]
    if not dates:
        return 'first'   # no dates: nothing says it came out elsewhere first
    here = [d for p, d in dates if p in group]
    if not here or min(here) > min(d for _, d in dates) + FIRST_GRACE:
        return 'later'
    return 'shared' if any(p not in group and d <= min(here) + FIRST_GRACE for p, d in dates) else 'first'


def rawg(system, k, days):
    """[[name, rating 0-5, votes, [], tag]] for a system from RAWG (cached), or [] without a key, platform or on failure."""
    if not k['rawg'] or not SOURCES[system][2]:
        return []
    path = os.path.join(ratings_dir(), f'rawg-{system}-2.tsv')
    if not C.stale(path, days):
        return read_entries(path)
    if 'RAWG' in OUT_OF_REQUESTS:
        return _out_of_requests('RAWG', system, path, None)
    if 'RAWG' in UNREACHABLE:
        return read_entries(path) if os.path.exists(path) else []
    key = urllib.parse.quote(k['rawg'])
    out = []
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
        for page in range(1, 16):   # the 600 most-added games
            d = _get_json(f"https://api.rawg.io/api/games?key={key}&platforms={','.join(ids)}&ordering=-added&page_size=40&page={page}")
            for r in d.get('results', []):
                if r.get('ratings_count'):
                    fams = {(x.get('platform') or {}).get('id') for x in r.get('parent_platforms') or []}
                    out.append([r.get('name', ''), float(r.get('rating') or 0), int(r['ratings_count']), [], 'one' if len(fams) <= 1 else 'many'])
            if not d.get('next'):
                break
    except OutOfRequests as e:
        return _out_of_requests('RAWG', system, path, out, str(e))
    except (OSError, ValueError, KeyError) as e:
        old = os.path.exists(path)
        down = isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError)
        if down:
            UNREACHABLE.add('RAWG')
        warn(f'RAWG ratings for {system} could not be read ({e}); carrying on ' + (f'with the saved copy from {C.file_date(path)}.' if old else
             'without them.') + (' RAWG is not asked again in this run (saved copies are still used).' if down else
                                 ' Check the key (top-games --keys-help).'))
        return read_entries(path) if old else []
    C.mkdir(ratings_dir())
    write_entries(path, out)
    _drop_old(ratings_dir(), os.path.basename(path))
    return read_entries(path)


rawg.platforms = None


def snaps(days):
    """{arcade set: rating 0-5} from Progetto-SNAPS' bestgames.ini (cached in dat\\ratings), or {} when it can't be had.
    A band "[80 to 90 (Very Good)]" rates its sets 4.25 (85 of 100)."""
    path = os.path.join(ratings_dir(), 'bestgames.ini')
    if C.stale(path, days) and 'SNAPS' not in UNREACHABLE:
        try:
            C.mkdir(ratings_dir())
            req = urllib.request.Request(SNAPS_URL, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if b'[90 to 100' not in data:
                raise ValueError('not a bestgames.ini')
            with open(path + '.part', 'wb') as f:
                f.write(data)
            C.replace(path + '.part', path)
        except (OSError, ValueError) as e:
            UNREACHABLE.add('SNAPS')
            warn(f"Progetto-SNAPS' bestgames.ini could not be downloaded ({e}); carrying on " +
                 (f'with the saved copy from {C.file_date(path)}.' if os.path.exists(path) else 'without it.'))
    out, band = {}, None
    if os.path.exists(path):
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                line = line.strip()
                m = re.match(r'^\[(\d+) to (\d+)\b', line)
                if m:
                    band = (int(m.group(1)) + 5) / 20
                elif line.startswith('['):
                    band = None
                elif band is not None and line and not line.startswith(';'):
                    out.setdefault(line.lower(), band)
    return out


def ra_players(system, k, days, wanted):
    """{title key: how many people play the game on RetroAchievements} for the title keys in wanted, or {} without a
    key or on failure. The system's game list (games with achievements) is kept in ra-<system>-1.tsv and each
    game's players in ra-players-1.tsv, both for --max-age-days: only games not asked about lately are asked."""
    if not k.get('ra') or system not in RA_CONSOLES or not wanted or 'RetroAchievements' in UNREACHABLE:
        return {}
    key = urllib.parse.quote(k['ra'])
    d = ratings_dir()
    C.mkdir(d)
    lpath = os.path.join(d, f'ra-{system}-1.tsv')
    ppath = os.path.join(d, 'ra-players-1.tsv')
    try:
        if C.stale(lpath, days) and 'RetroAchievements' not in OUT_OF_REQUESTS:
            if ra_players.consoles is None:
                ra_players.consoles = {int(c.get('ID') or 0): str(c.get('Name') or '') for c in _get_json(f'{RA_API}API_GetConsoleIDs.php?y={key}')}
            cid, word = RA_CONSOLES[system]
            name = ra_players.consoles.get(cid, '')
            if word.lower() not in name.lower():
                warn(f"RetroAchievements: its system {cid} is \"{name or 'not listed'}\", not {system}'s; {system} is done without it.")
                return {}
            rows = _get_json(f'{RA_API}API_GetGameList.php?y={key}&i={cid}&f=1')
            with open(lpath, 'w', encoding='utf-8', newline='\n') as f:
                for r in rows:
                    title = str(r.get('Title') or '')
                    if title and not title.startswith('~'):   # "~Hack~ ...", "~Homebrew~ ...": not the game itself
                        f.write(f"{_field(title)}\t{int(r.get('ID') or 0)}\n")
    except OutOfRequests as e:
        OUT_OF_REQUESTS.add('RetroAchievements')
        warn(f'RetroAchievements has no requests left for now ({e}). Carrying on with what is saved.')
    except (OSError, ValueError, KeyError, TypeError) as e:
        if isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError):
            UNREACHABLE.add('RetroAchievements')
        warn(f'RetroAchievements could not be read for {system} ({e}); carrying on ' +
             ('with the saved copy.' if os.path.exists(lpath) else 'without it. Check the key (top-games --keys-help).'))
    if not os.path.exists(lpath):
        return {}
    ids = {}
    with open(lpath, encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\r\n').split('\t')
            if len(p) == 2 and p[1].isdigit():
                ids.setdefault(C.top_key(p[0]), int(p[1]))
    known = {}   # game id -> (players, when asked)
    if os.path.exists(ppath):
        with open(ppath, encoding='utf-8') as f:
            for line in f:
                p = line.rstrip('\r\n').split('\t')
                if len(p) == 3 and p[0].isdigit() and p[1].isdigit() and p[2].isdigit():
                    known[int(p[0])] = (int(p[1]), int(p[2]))
    now = int(time.time())
    ask = sorted({ids[kk] for kk in wanted if kk in ids and (ids[kk] not in known or now - known[ids[kk]][1] > days * 86400)})
    asked = 0

    def save():
        with open(ppath + '.part', 'w', encoding='utf-8', newline='\n') as f:
            for gid in sorted(known):
                f.write(f'{gid}\t{known[gid][0]}\t{known[gid][1]}\n')
        C.replace(ppath + '.part', ppath)
    shown = Slow('Checking', len(ask), 'games', f'{system} ratings at RetroAchievements', eta=True)
    try:
        for gid in ask:
            if 'RetroAchievements' in OUT_OF_REQUESTS or 'RetroAchievements' in UNREACHABLE:
                break
            r = _get_json(f'{RA_API}API_GetGameExtended.php?y={key}&i={gid}')
            known[gid] = (int(r.get('NumDistinctPlayers') or 0), now)
            asked += 1
            shown.at(asked)
            if asked % SAVE_EVERY == 0:
                save()
            time.sleep(0.25)   # be gentle: their limit allows bursts, not floods
    except OutOfRequests as e:
        OUT_OF_REQUESTS.add('RetroAchievements')
        LIMIT_NOTES['RetroAchievements'].append(f'{system} ({asked} of {len(ask)} games asked)')
        warn(f'RetroAchievements has no requests left for now ({e}). Carrying on with what is saved.')
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        if isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError):
            UNREACHABLE.add('RetroAchievements')
        warn(f'RetroAchievements players could not be read for {system} ({e}); carrying on with what is saved.')
    if asked:
        save()
    return {kk: known[ids[kk]][0] for kk in wanted if kk in ids and ids[kk] in known}


ra_players.consoles = None


# ------------------------------------------------------------------ vouchers: popular games rated by too few people
# Besides RetroAchievements, three sources say how popular a game is. Each is asked only about the games rated by too
# few people but rated above the system's quality cut; a game at or over a source's bar is ranked anyway.
#   IGDB: the share of IGDB's "played" marks the game has (needs the IGDB keys), in parts per billion;
#   speedrun.com: how many people have a verified speedrun of it (no key; its data is CC BY-NC);
#   Wikipedia: how many people a day read its English Wikipedia article, over 60 days (no key; found through Wikidata).
VOUCH_MIN = {'RetroAchievements': RA_MIN_PLAYERS, 'IGDB': 10000, 'speedrun.com': 10, 'Wikipedia': 20}
VOUCH_UNITS = {'RetroAchievements': 'players', 'IGDB': 'per million "played" marks', 'speedrun.com': 'speedrunners', 'Wikipedia': 'readers a day'}
SRC_API = 'https://www.speedrun.com/api/v1/'
SAVE_EVERY = 25   # games asked about
SRC_PLATFORMS = {'NES': ['jm95z9ol', 'gde3owek', 'mr6k409z'], 'SNES': ['83exk6l5', '31677k6q'], 'GB': ['n5683oev'], 'GBC': ['gde3g9k1'],
                 'GBA': ['3167d6q2'], 'MD': ['mr6k0ezw', 'kz9wrn6p'], 'N64': ['w89rwelk', '83ex5v6l'], 'PCE': ['5negxk6y'],
                 'WSC': ['n568kz6v', 'vm9v8n63'], 'NDS': ['7g6m8erk'], '3DS': ['gz9qx60q', 'kz9wqn9p'], 'LYNX': ['o0641163'],
                 'A2600': ['o0644863'], 'A5200': ['lq60ol64'], 'GG': ['w89r3w9l'], 'SMS': ['83exwk6l'], 'SG1000': ['83expv9l'], 'A7800': ['gde33gek'], 'COLECO': ['wxeo8d6r'], 'INTV': ['o0643893'], 'VECTREX': ['7g6m1m6r'], 'CHANF': ['gde31w9k'], 'POKEMINI': ['vm9vr1e3'], 'C64': ['gz9qox60'], 'MSX': ['jm950z6o', '83exkk6l'], 'JAGUAR': ['jm95oz6o'], 'AMIGA': ['gde32g6k', 'wxeo0der', 'p36n4x98'], 'VB': ['7g6mk8er'], 'NGP': ['7m6ydw6p'],
                 'PS1': ['wxeod9rn'], 'PS2': ['n5e17e27'], 'PSP': ['5negk9y7'], 'SAT': ['lq60l642'], 'DC': ['v06d394z'],
                 'PCECD': ['p36nlxe8'], 'SCD': ['31670d9q'], '3DO': ['8gejmne3'], 'NGCD': ['kz9w7mep'], 'GC': ['4p9z06rn'], 'ARCADE': ['vm9vn63k']}
WIKIDATA_SPARQL = 'https://query.wikidata.org/sparql'
WIKI_API = 'https://en.wikipedia.org/w/api.php'
WIKIDATA_PLATFORMS = {'NES': ['Q172742'], 'SNES': ['Q183259'], 'GB': ['Q186437'], 'GBC': ['Q203992'], 'GBA': ['Q188642'],
                      'MD': ['Q10676', 'Q1063978'], 'N64': ['Q184839'], 'PCE': ['Q1057377', 'Q202375'], 'WSC': ['Q1065792', 'Q1048035'],
                      'NDS': ['Q170323'], '3DS': ['Q203597'], 'LYNX': ['Q753657'], 'A2600': ['Q206261'], 'A5200': ['Q743222'], 'GG': ['Q751719'], 'SMS': ['Q209868'], 'SG1000': ['Q1136956'], 'A7800': ['Q753600'], 'COLECO': ['Q1046862'], 'INTV': ['Q1061441'], 'VECTREX': ['Q767631'], 'CHANF': ['Q1053294'], 'POKEMINI': ['Q1759168'],
                      'C64': ['Q99775'], 'MSX': ['Q853547', 'Q11232203'], 'JAGUAR': ['Q650601'], 'AMIGA': ['Q100047', 'Q695161'], 'VB': ['Q164651'], 'NGP': ['Q1977455'], 'PS1': ['Q10677'], 'PS2': ['Q10680'],
                      'PSP': ['Q170325'], 'SAT': ['Q200912'], 'DC': ['Q184198'], 'PCECD': ['Q10854461'], 'SCD': ['Q1047516'], '3DO': ['Q229429'], 'NGCD': ['Q2703883'], 'GC': ['Q182172'], 'ARCADE': ['Q192851']}


def _igdb_headers(k):
    if not igdb.token:
        t = _get_json('https://id.twitch.tv/oauth2/token', data=urllib.parse.urlencode(
            {'client_id': k['igdb_id'], 'client_secret': k['igdb_secret'], 'grant_type': 'client_credentials'}).encode())
        igdb.token = t['access_token']
    return {'Client-ID': k['igdb_id'], 'Authorization': f'Bearer {igdb.token}', 'Accept': 'application/json'}


def _ordinal(s):
    """A sort key that orders text as PowerShell (.NET's ordinal comparison, by UTF-16 units) does."""
    return s.encode('utf-16-be')


def _vouch_list_igdb(system, k):
    ids = ','.join(str(i) for i in SOURCES[system][1] + IGDB_TWINS.get(system, []))
    for page in range(40):
        rows = _get_json('https://api.igdb.com/v4/games', headers=_igdb_headers(k), data=(
            f'fields id,name,alternative_names.name; where platforms = ({ids}); sort id asc; limit 500; offset {page * 500};').encode())
        for r in rows:
            for n in [r.get('name')] + [x.get('name') for x in r.get('alternative_names') or []]:
                if n:
                    yield n, str(r['id'])
        time.sleep(0.3)   # IGDB allows 4 requests a second
        if len(rows) < 500:
            break


def _vouch_counts_igdb(gids, k):
    """{IGDB game id: its share of IGDB's "played" marks, in parts per billion}, 400 games a request."""
    for i in range(0, len(gids), 400):
        part = gids[i:i + 400]
        rows = _get_json('https://api.igdb.com/v4/popularity_primitives', headers=_igdb_headers(k), data=(
            f"fields game_id,value; where popularity_type = 4 & game_id = ({','.join(part)}); limit 500;").encode())
        got = {str(r.get('game_id')): int(round(float(r.get('value') or 0) * 1e9)) for r in rows}
        yield {g: got.get(g, 0) for g in part}
        time.sleep(0.3)


def _vouch_list_src(system, k):
    for plat in SRC_PLATFORMS[system]:
        for page in range(20):
            rows = _get_json(f'{SRC_API}games?platform={plat}&_bulk=yes&max=1000&offset={page * 1000}')['data']
            for r in rows:
                names = r.get('names') or {}
                for n in (names.get('international'), names.get('twitch')):
                    if n:
                        yield n, str(r['id'])
            time.sleep(0.7)   # speedrun.com allows 100 requests a minute
            if len(rows) < 1000:
                break


_src_asked = [0.0]


def _vouch_counts_src(gids, k):
    """{speedrun.com game id: how many people have a verified run of it} (of its latest 200 runs: plenty for the bar)."""
    for g in gids:
        time.sleep(max(0, _src_asked[0] + 0.65 - time.monotonic()))   # (100 requests a minute; the time an answer takes counts)
        _src_asked[0] = time.monotonic()
        rows = _get_json(f'{SRC_API}runs?game={g}&status=verified&max=200')['data']
        people = {p.get('id') or 'guest:' + str(p.get('name') or '') for r in rows for p in r.get('players') or []}
        yield {g: len(people)}


def _vouch_list_wiki(system, k):
    vals = ' '.join('wd:' + q for q in WIKIDATA_PLATFORMS[system])
    q = ('SELECT ?title ?label ?alias WHERE { VALUES ?p { %s } ?g wdt:P400 ?p ; wdt:P31 wd:Q7889 . '
         '?a schema:about ?g ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?title . '
         'OPTIONAL { ?g rdfs:label ?label FILTER(lang(?label) = "en") } OPTIONAL { ?g skos:altLabel ?alias FILTER(lang(?alias) = "en") } }' % vals)
    rows = _get_json(f'{WIKIDATA_SPARQL}?' + urllib.parse.urlencode({'query': q, 'format': 'json'}), timeout=180)['results']['bindings']
    for r in rows:
        t = r['title']['value']
        for n in (t, re.sub(r' \([^()]*\)$', '', t), r.get('label', {}).get('value'), r.get('alias', {}).get('value')):
            if n:
                yield n, t


def _vouch_counts_wiki(titles, k):
    """{Wikipedia article: how many people a day read it, over the last 60 days}, 50 articles a request."""
    for i in range(0, len(titles), 50):
        part = titles[i:i + 50]
        back = {t: t for t in part}   # the title the answer uses -> the title asked for
        got = {}
        more = {}
        for _ in range(20):   # Wikipedia answers some of the articles at a time and says where to go on ("continue")
            r = _get_json(f'{WIKI_API}?' + urllib.parse.urlencode(dict({'action': 'query', 'format': 'json', 'prop': 'pageviews', 'pvipdays': 60,
                                                                         'redirects': 1, 'titles': '|'.join(part)}, **more)), patient=True)
            d = r.get('query') or {}
            for m in (d.get('normalized') or []) + (d.get('redirects') or []):
                if m.get('from') in back:
                    back[m.get('to')] = back[m['from']]
            for p in (d.get('pages') or {}).values():
                if 'pageviews' in p and p.get('title') in back:
                    v = [x for x in (p['pageviews'] or {}).values() if x is not None]
                    got[back[p['title']]] = sum(v) // len(v) if v else 0
            time.sleep(1.0)   # Wikipedia asks for one request at a time, unhurried
            more = {kk: str(vv) for kk, vv in (r.get('continue') or {}).items()}
            if not more:
                break
        yield {t: got.get(t, 0) for t in part}


VOUCHERS = {'IGDB': ('igdb-games', _vouch_list_igdb, 'igdb-played-1.tsv', _vouch_counts_igdb),
            'speedrun.com': ('src', _vouch_list_src, 'src-runners-1.tsv', _vouch_counts_src),
            'Wikipedia': ('wiki', _vouch_list_wiki, 'wiki-views-1.tsv', _vouch_counts_wiki)}


def vouch(source, system, k, days, wanted):
    """{title key: the source's number for the game} for the title keys in wanted, or {} when the source can't be used
    for the system. The system's game list is kept in <name>-<system>-1.tsv ("name<tab>id" lines, sorted) and each
    game's number in one file for all systems ("id<tab>number<tab>when asked"), both for --max-age-days: only games
    not asked about lately are asked."""
    prefix, get_list, counts_file, get_counts = VOUCHERS[source]
    if (not wanted or source in UNREACHABLE or
            (source == 'IGDB' and not (k['igdb_id'] and k['igdb_secret'] and SOURCES[system][1])) or
            (source == 'speedrun.com' and system not in SRC_PLATFORMS) or (source == 'Wikipedia' and system not in WIKIDATA_PLATFORMS)):
        return {}
    d = ratings_dir()
    C.mkdir(d)
    lpath = os.path.join(d, f'{prefix}-{system}-1.tsv')
    cpath = os.path.join(d, counts_file)

    def failed(e, what):
        if isinstance(e, OutOfRequests):
            OUT_OF_REQUESTS.add(source)
            warn(f'{source} has no requests left for now ({e}). Carrying on with what is saved.')
            return
        if isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError):
            UNREACHABLE.add(source)
        warn(f'{source}: {what} could not be read for {system} ({e}); carrying on ' +
             ('with the saved copy.' if os.path.exists(lpath) else 'without it.'))
    try:
        if C.stale(lpath, days) and source not in OUT_OF_REQUESTS:
            lines = sorted({f'{_field(n)}\t{_field(i)}' for n, i in get_list(system, k)}, key=_ordinal)
            with open(lpath + '.part', 'w', encoding='utf-8', newline='\n') as f:
                f.writelines(line + '\n' for line in lines)
            C.replace(lpath + '.part', lpath)
    except (OutOfRequests, OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        failed(e, 'the list of games')
    if not os.path.exists(lpath):
        return {}
    ids = {}
    with open(lpath, encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\r\n').split('\t')
            if len(p) == 2 and p[1]:
                kk = C.top_key(p[0])
                if kk:
                    ids.setdefault(kk, p[1])
    known = {}   # id -> (number, when asked)
    if os.path.exists(cpath):
        with open(cpath, encoding='utf-8') as f:
            for line in f:
                p = line.rstrip('\r\n').split('\t')
                if len(p) == 3 and p[0] and p[1].isdigit() and p[2].isdigit():
                    known[p[0]] = (int(p[1]), int(p[2]))
    now = int(time.time())
    ask = sorted({ids[kk] for kk in wanted if kk in ids and (ids[kk] not in known or now - known[ids[kk]][1] > days * 86400)}, key=_ordinal)
    asked = 0

    def save():
        with open(cpath + '.part', 'w', encoding='utf-8', newline='\n') as f:
            for i in sorted(known, key=_ordinal):
                f.write(f'{i}\t{known[i][0]}\t{known[i][1]}\n')
        C.replace(cpath + '.part', cpath)
    if ask and source not in OUT_OF_REQUESTS:
        shown, saved = Slow('Checking', len(ask), 'games', f'{system} ratings at {source}', eta=True), 0
        try:
            for got in get_counts(ask, k):
                for i, n in got.items():
                    known[i] = (n, now)
                asked += len(got)
                shown.at(asked)
                if asked - saved >= SAVE_EVERY:   # (a run that is stopped here goes on from there the next time)
                    save()
                    saved = asked
        except (OutOfRequests, OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            if isinstance(e, OutOfRequests):
                LIMIT_NOTES[source].append(f'{system} ({asked} of {len(ask)} games asked)')
            failed(e, 'the numbers')
    if asked:
        save()
    return {kk: known[ids[kk]][0] for kk in wanted if kk in ids and ids[kk] in known}


def catver(days):
    """{arcade set: catver.ini genre}: the file clean-arcade uses (downloaded when missing or old)."""
    from . import clean_arcade as A
    folder = os.path.join(C.O.dat_dir, 'arcade')
    C.mkdir(folder)
    path = os.path.join(folder, 'catver.ini')
    A._fetch(A.CATVER_URL, path, 'the arcade genres (catver.ini)')
    return A.read_catver(path)


def rank(system, lb, k, days, hacks=False, unlicensed=True, homebrew=True, leave_out=DEFAULT_LEAVE_OUT, min_votes=None, fill=False):
    """The ranking of a system: {'Games': [{'Title', 'Score', 'Votes', 'LaunchBox', 'IGDB', 'RAWG', 'Keys', 'Sets'}] best
    first, 'Out': {title key: why it is not ranked}, 'Last': the last rank above the quality cut (None with fill),
    'MinVotes': the votes a game needs, 'Cut': the lowest score kept (the system's bottom third is left out)}.
    Each source's entries are joined by title (other names too); a game's score is all its votes pooled with
    PRIOR_VOTES votes of the system's average, so a few enthusiastic votes don't outrank a well-loved classic.
    Entries of one source are never joined to each other (two games can share another name); a name a game is
    known by first (its own name before other names) stays with it."""
    games, own, other = [], {}, {}
    arcade = system == 'ARCADE'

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
                g = {'Title': name, 'LaunchBox': None, 'IGDB': None, 'RAWG': None, 'SNAPS': None, 'Keys': set(), 'Sets': set()}
                games.append(g)
            g[source] = (rating, votes)
            g['Keys'].add(kk)
            own.setdefault(kk, g)
            for o in okeys:
                if o:
                    g['Keys'].add(o)
                    other.setdefault(o, g)

    # Not ranked, from any source (a game left out by one source's data is left out whichever source rates it):
    #  - packs and compilations (by their names; the ones IGDB calls bundles or LaunchBox files as compilations,
    #    unless a real game has that name too; never C.TOP_SINGLE_GAMES), and in arcades the console games of
    #    multi-game boards (PlayChoice-10 and the like: sets pc_, nss_, mp_, mt_), rated as the console games;
    #  - the kinds of game in leave_out (educational, casino...), by LaunchBox's genres (IGDB's and RAWG's are too
    #    loose: IGDB calls Banjo-Kazooie a quiz and Final Fantasy VIII a card game), and for arcade sets catver.ini's
    #    (its "MultiGame / Compilation" sets are packs);
    #  - homebrew and unlicensed games when asked, by LaunchBox's release type on this system (unless another
    #    game of that name was released the usual way); hacks unless asked for, add-ons never.
    lbe = [e for p in SOURCES[system][0] for e in lb['Platforms'].get(p, [])]
    ig = [e[:4] + ['first'] if e[4] == 'pack' and C.top_single(e[0]) else e for e in igdb(system, k, days)]
    rw = rawg(system, k, days)
    out = {}
    packs = {C.top_key(e[0]) for e in ig if e[4] == 'pack'} - {C.top_key(e[0]) for e in ig if e[4] != 'pack'}
    packs |= {C.top_key(e[0]) for e in lbe if 'Compilation' in e[5]}
    cv = catver(days) if arcade else {}
    if arcade:
        multi = re.compile(r'^(pc|nss|mp|mt)_')
        packs |= ({C.top_key(n) for s, n in lb['Mame'].items() if multi.match(s) or CATVER_PACK.match(cv.get(s.lower(), ''))} -
                  {C.top_key(n) for s, n in lb['Mame'].items() if not (multi.match(s) or CATVER_PACK.match(cv.get(s.lower(), '')))})
    for e in lbe + ig + rw:
        kk = C.top_key(e[0])
        if kk and C.top_single(e[0]):
            packs.discard(kk)
            continue
        if kk and C.is_compilation(e[0]):
            out.setdefault(kk, 'a pack or compilation')
    for e in lbe:
        kk = C.top_key(e[0])
        for genre in e[5]:
            kind = GENRE_KINDS.get(genre)
            if kk and kind in leave_out and not C.top_single(e[0]):
                out.setdefault(kk, f'{KINDS[kind]} game (LaunchBox genre: {genre})')
    for s in sorted(lb['Mame']) if arcade else []:
        genre = cv.get(s.lower(), '')
        kind = next((kd for rx, kd in CATVER_KINDS if rx.match(genre)), None)
        kk = C.top_key(lb['Mame'][s])
        if kk and kind in leave_out and not C.top_single(lb['Mame'][s]):
            out.setdefault(kk, f'{KINDS[kind]} game (catver.ini: {genre})')
    for kk in sorted(packs):
        out.setdefault(kk, 'a pack or compilation')
    flagged = {t for t, on in (('Homebrew', not homebrew), ('Unlicensed', not unlicensed)) if on}
    kept_homebrew = {C.top_key(n) for n in TOP_HOMEBREW_KEPT}

    def is_flagged(e):
        return e[4] in flagged and not (e[4] == 'Homebrew' and C.top_key(e[0]) in kept_homebrew)
    plain = {C.top_key(e[0]) for e in lbe if e[4] not in flagged}
    for e in lbe:
        kk = C.top_key(e[0])
        if is_flagged(e) and kk and kk not in plain:
            out.setdefault(kk, e[4].lower())

    def ok(e):
        return C.top_key(e[0]) not in out and not C.is_compilation(e[0])
    add('LaunchBox', [e[:4] for e in lbe if e[4] != 'DLC' and (hacks or e[4] != 'ROM Hack') and not is_flagged(e) and ok(e)])
    rated_here = set(own) | set(other)   # the games LaunchBox rates on this system
    # IGDB and RAWG rate a game, not this system's version: only games that came out here first, and nowhere else then,
    # count. RAWG has one rating for all the systems a game is on, no dates per system, and lists some games on systems
    # they never came out on: it only counts for games on one family of systems (Nintendo, Sega, Sony...) that
    # LaunchBox or IGDB rate here, and not when IGDB lists a later or shared release of that name.
    first = {C.top_key(e[0]) for e in ig if e[4] == 'first'}
    later = {C.top_key(e[0]) for e in ig if e[4] != 'first'}
    add('IGDB', [e[:4] for e in ig if e[4] == 'first' and ok(e)])

    def rawg_counts(e):
        kk = C.top_key(e[0])
        return e[4] == 'one' and kk not in later and (kk in first or kk in rated_here)
    add('RAWG', [e[:4] for e in rw if ok(e) and rawg_counts(e)])
    # Progetto-SNAPS: by arcade set, named as LaunchBox names it (a set LaunchBox doesn't know is left out)
    if arcade:
        sn = snaps(days)
        add('SNAPS', [[lb['Mame'][s], sn[s.lower()], SNAPS_VOTES, []] for s in sorted(lb['Mame']) if s.lower() in sn and ok([lb['Mame'][s]])])
        for s, name in lb['Mame'].items():
            g = own.get(C.top_key(name)) or other.get(C.top_key(name))
            if g:
                g['Sets'].add(s)
    # added up one by one on purpose (sum() adds floats more exactly, so the PowerShell version would break ties
    # differently); ratings from IGDB and RAWG are kept to 4 decimals for the same reason
    total, rsum = 0, 0.0
    for g in games:
        for s in SOURCE_NAMES:
            if g[s]:
                rsum += g[s][0] * g[s][1]
                total += g[s][1]
    mean = rsum / total if total else 3.0
    for g in games:
        v, rv = 0, 0.0
        for s in SOURCE_NAMES:
            if g[s]:
                rv += g[s][0] * g[s][1]
                v += g[s][1]
        g['Votes'] = v
        g['People'] = v - (g['SNAPS'][1] if g['SNAPS'] else 0)   # the votes of people (not Progetto-SNAPS)
        g['Score'] = (rv + PRIOR_VOTES * mean) / (v + PRIOR_VOTES)
    games.sort(key=lambda g: (-g['Score'], -g['Votes'], g['Title'].lower()))
    # too few votes: not ranked (the bar depends on the system, see MIN_VOTES_RANK and MIN_VOTES_IGDB)
    igdb_bar = None
    if min_votes is None:
        votes = sorted((g['People'] for g in games), reverse=True)
        min_votes = MIN_VOTES_SYSTEM.get(system) or max(MIN_VOTES_LOW, min(MIN_VOTES_HIGH, votes[MIN_VOTES_RANK - 1] if len(votes) >= MIN_VOTES_RANK else 0))
        igdb_bar = MIN_VOTES_IGDB.get(system)
    ig_keys = set()
    if igdb_bar is not None:
        for e in ig:
            ig_keys.add(C.top_key(e[0]))
            ig_keys.update(C.top_key(o) for o in e[3])
        ig_keys.discard('')

    def bar(g):
        return igdb_bar if igdb_bar is not None and g['Keys'] & ig_keys else min_votes
    # the vouchers (RetroAchievements, IGDB, speedrun.com, Wikipedia) vouch for a game rated by too few people when
    # many play it, speedrun it or read about it: it is ranked anyway when rated above the quality cut of the others
    # (no use asking about games that could never be kept)
    scores = sorted(g['Score'] for g in games if g['People'] >= bar(g))
    first_cut = scores[len(scores) // 3] if scores else 0.0
    under = [g for g in games if g['People'] < bar(g) and g['Score'] >= first_cut]
    wanted = sorted({kk for g in under for kk in g['Keys']})
    for source in VOUCH_MIN:
        nums = ra_players(system, k, days, wanted) if source == 'RetroAchievements' else vouch(source, system, k, days, wanted)
        for g in under:
            n = max([nums[kk] for kk in g['Keys'] if kk in nums] or [0])
            if n >= VOUCH_MIN[source]:
                g.setdefault('Vouch', {})[source] = n
    ranked = [g for g in games if g['People'] >= bar(g) or g.get('Vouch')]
    for g in games:
        if g['People'] < bar(g) and not g.get('Vouch'):
            why = f"too few votes ({g['People']}; {system} needs {bar(g)}" + \
                (f", or {igdb_bar} for games IGDB knows)" if igdb_bar is not None and bar(g) != igdb_bar else ')')
            for kk in sorted(g['Keys']):
                out.setdefault(kk, why)
    # the quality cut: the bottom third of the ranked games is left out (the score a third of the way up is the
    # lowest kept), so the shovelware goes and the okay-to-good games stay
    scores = sorted(g['Score'] for g in ranked)
    cut = scores[len(scores) // 3] if scores else 0.0
    last = None if fill else sum(1 for g in ranked if g['Score'] >= cut)
    return {'Games': ranked, 'Out': out, 'Last': last, 'MinVotes': min_votes, 'MinVotesIgdb': igdb_bar, 'Cut': cut}


def rated_counts(include_hacks=False):
    """How many games LaunchBox rates for each system (for the window), or None before the first download."""
    p = os.path.join(C.O.dat_dir or C.DEFAULT_DAT_DIR, 'ratings', LB_FILE)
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
                   if e[4] != 'DLC' and (include_hacks or e[4] != 'ROM Hack') and not C.is_compilation(e[0])}) for s, v in SOURCES.items()}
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
    if os.path.isdir(t) and [n for n in os.listdir(t) if n != C.IN_USE] and not os.path.exists(os.path.join(t, MARKER)):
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
    say(f'  Cleared the last top-games build ({n} folders and files)')


def write_marker(t, names, top):
    """top: the numbers in words (export_rules.Top.words)."""
    C.mkdir(t)
    with open(os.path.join(t, MARKER), 'w', encoding='utf-8') as f:
        f.write('Made by top-games (EXPERIMENTAL) of Kid-Boffo\'s ROM Utilities: '
                f'{top}. Every top-games build deletes what is listed below first,\n'
                'so put nothing of your own in those folders.\n\nWritten here:\n')
        for n in names:
            f.write(f'  {n}\n')


def folder_of(sys_):
    return CART.get(sys_) or DISC.get(sys_) or ARC[sys_]


def vouched_by(g):
    """What vouched for a game rated by too few people, e.g. "RetroAchievements: 1,234 players; Wikipedia: 54 readers a day"."""
    out = []
    for s, n in (g.get('Vouch') or {}).items():
        out.append(f"{s}: {n // 1000 if s == 'IGDB' else n:,} {VOUCH_UNITS[s]}")
    return '; '.join(out)


def write_list(t, sys_, ranking, top, ranks_dir):
    """_top games.csv in a system folder: the ranking down to the last game kept, and what became of each.
    Returns (games kept, better-rated games not in your folders)."""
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
            st = 'in your folders, not kept (another version, or below the cut)'
        else:
            st = 'not in your folders'
        rows.append({'Rank': i, 'Game': g['Title'], 'Score': f"{g['Score']:.2f}",
                     'LaunchBox': f"{g['LaunchBox'][0]:.2f} ({g['LaunchBox'][1]} votes)" if g['LaunchBox'] else '',
                     'IGDB': f"{g['IGDB'][0]:.2f} ({g['IGDB'][1]} votes)" if g['IGDB'] else '',
                     'RAWG': f"{g['RAWG'][0]:.2f} ({g['RAWG'][1]} votes)" if g['RAWG'] else '',
                     'Progetto-SNAPS': f"{round(g['SNAPS'][0] * 20) - 5}-{round(g['SNAPS'][0] * 20) + 5} of 100" if g['SNAPS'] else '',
                     'Vouched by': vouched_by(g), 'Status': st})
        if have >= len(picked) and i >= max(picked or [0]):
            break
    cols = ['Rank', 'Game', 'Score', 'LaunchBox', 'IGDB', 'RAWG'] + (['Progetto-SNAPS'] if sys_ == 'ARCADE' else []) + ['Vouched by', 'Status']
    for r in rows:
        if sys_ != 'ARCADE':
            del r['Progetto-SNAPS']
    C.write_csv(os.path.join(d, '_top games.csv'), rows, cols)
    return have, sum(1 for r in rows if r['Status'] == 'not in your folders')


# ------------------------------------------------------------------ the command
def add_parser(sub):
    p = sub.add_parser('top-games', help='EXPERIMENTAL: a separate collection of the best-rated games (needs internet).',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--target', help='The folder for the top games: new, empty, or made by top-games before (it is cleared on every build). '
                   'Never your main collection. Default: the window\'s choice (ROM_TOP_TARGET).')
    p.add_argument('--top', default='50', metavar='N', help='How many games of each system (default 50), or a number per system: 50,PS1=25,SAT=10, or '
                   '50,discs=25 for every disc system. Systems without a number of their own get the first one.')
    p.add_argument('--only', action='append', default=[], help='Systems to do (default all): ' + ' '.join(ALL))
    p.add_argument('--plan', action='store_true', help='Show the rankings and what would be kept; write nothing in the folder.')
    p.add_argument('--ignore-rules', action='store_true', help='The ratings alone decide: your Rules tab and always-keep list do not count.')
    p.add_argument('--include-hacks', action='store_true', help='Hacks can make the list (only when rated under their own name).')
    p.add_argument('--no-art', action='store_true', help='No cover art.')
    p.add_argument('--keys-help', action='store_true', help='How to get the optional IGDB and RAWG keys (free), and where to put them.')
    p.add_argument('--workspace', help='Temporary folder for unpacking archives, this run.')
    p.add_argument('--leave-out', metavar='KINDS',
                   help='Kinds of games never ranked, by LaunchBox\'s genres: ' + ', '.join(f'{k} ({v})' for k, v in KINDS_HELP.items()) +
                   f'; or none. Default: {",".join(DEFAULT_LEAVE_OUT)}. Packs and compilations are never ranked.')
    p.add_argument('--min-votes', type=int, metavar='N', help='Games rated by fewer people are not ranked. Default: set per system '
                   f'(the votes of its {MIN_VOTES_RANK}th most-voted game, {MIN_VOTES_LOW} to {MIN_VOTES_HIGH}; C64 30, or 20 for games IGDB knows). 0: no minimum.')
    p.add_argument('--fill', action='store_true', help="Fill up to --top with games in the system's bottom third too "
                   '(by default the bottom third of each system is left out, so a system can get fewer).')
    C.add_region_args(p)
    C.add_only_regions_arg(p)
    for flag in ('translations', 'prototypes'):
        p.add_argument(f'--drop-{flag}', action='store_true', help=f'Leave out {flag}.')
    p.add_argument('--drop-homebrew', action='store_true',
                   help='Leave out homebrew (games made by fans or small makers, often long after the system); they are not ranked either.')
    p.add_argument('--drop-unlicensed', action='store_true',
                   help='Leave out unlicensed games (bootlegs, unofficial carts, arcade bootlegs); they are not ranked either.')
    C.add_keep_args(p)
    p.add_argument('--no-zip', action='store_true', help='Copy ROM files as they are instead of zipping them.')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def top_numbers(value):
    """--top as an export_rules.Top: a number for every system, and of some systems their own."""
    from . import export_rules as R
    value = str(value)
    if re.search(r'(^|[=:,\s])0+(?=[,\s]|$)', value):
        raise SystemExit('--top: give a number of games, 1 or more. To leave a system out, use --only with the systems you want.')
    top = R.parse_top(value)
    return top if top.base else R.Top(50, top.by)


def write_ranks(ranks_dir, system, top, res):
    """A system's ranking (rank) as the file common.top_pick reads."""
    keys_, sets = {}, {}
    with open(os.path.join(ranks_dir, f'{system}.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(f'N\t{top}\n')
        if res['Last'] is not None:
            f.write(f"L\t{res['Last']}\n")
        for i, g in enumerate(res['Games'], 1):
            for kk in sorted(g['Keys']):
                if kk not in keys_:
                    keys_[kk] = i
                    f.write(f'K\t{_field(kk)}\t{i}\n')
            for st in sorted(g['Sets']):
                if st not in sets:
                    sets[st] = i
                    f.write(f'S\t{_field(st)}\t{i}\n')
        for kk in sorted(res['Out']):
            if kk not in keys_:
                f.write(f"X\t{_field(kk)}\t{_field(res['Out'][kk])}\n")


def run(a):
    if a.keys_help:
        say(KEYS_HELP)
        return 0
    top = top_numbers(a.top)
    only = [x.upper() for x in C.split_list(a.only)]
    for o in only:
        if o not in ALL:
            raise SystemExit(f"--only: unknown system '{o}'. Use: {', '.join(ALL)}")
    selected = [s for s in ALL if (not only or s in only) and s not in C.NO_RATINGS]
    if not selected:
        raise SystemExit(f"{' and '.join(only)}: there are no ratings for these games, so there is no top of them.")
    if top.by:
        top.by = {s: n for s, n in top.by.items() if s in selected}
    leave_out = DEFAULT_LEAVE_OUT if a.leave_out is None else tuple(x.lower() for x in C.split_list([a.leave_out]) if x.lower() != 'none')
    for x in leave_out:
        if x not in KINDS:
            raise SystemExit(f"--leave-out: unknown kind '{x}'. Use: {', '.join(KINDS)}, or none")
    if a.ignore_rules:
        leave_out = ()
    if a.min_votes is not None and a.min_votes < 0:
        raise SystemExit('--min-votes: give 0 or more.')
    t = check_target(a.target or C.setting('ROM_TOP_TARGET', C.gui_saved('TopTarget') or ''))
    if a.workspace:
        os.environ['ROM_WORKSPACE'] = os.path.abspath(a.workspace)
        C.WORK_ROOT = os.environ['ROM_WORKSPACE'].rstrip('\\/')
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    order = C.apply_region_options(a)
    say('*** top-games is EXPERIMENTAL and needs internet. Use it only on a folder you don\'t mind having cleared and built again.')
    say(f'Top games: {t} on {C.drive_text(t)}; {top.words()}'
        + ('; ratings only (--ignore-rules)' if a.ignore_rules else '; your rules apply')
        + ('; hacks can make the list' if a.include_hacks else ''))
    left = [KINDS[x] for x in leave_out] + (['homebrew'] if a.drop_homebrew else []) + (['unlicensed'] if a.drop_unlicensed else [])
    say('Not ranked: packs and compilations' + ''.join(f', {x} games' for x in left)
        + (', games rated by too few people (the bar is set per system)' if a.min_votes is None else
           f', games rated by fewer than {a.min_votes} people' if a.min_votes else '')
        + ('.' if a.fill else ". Each system's bottom-rated third is left out too (--fill: fill up to the top N anyway)."))
    k = keys()
    say(keys_blurb(k))

    say('\n##### Ratings')
    lb = launchbox(a.max_age_days)
    ranks_dir = os.path.join(C.WORK_ROOT, 'top-games', 'ranks')
    shutil.rmtree(ranks_dir, ignore_errors=True)
    C.mkdir(ranks_dir)
    rankings = {}
    short = []   # systems that can't give --top games
    for s in selected:
        res = rank(s, lb, k, a.max_age_days, a.include_hacks, not a.drop_unlicensed, not a.drop_homebrew, leave_out, a.min_votes, a.fill)
        r = res['Games']
        rankings[s] = r
        n = top.of(s)
        write_ranks(ranks_dir, s, n, res)
        usable = len(r) if res['Last'] is None else res['Last']
        note = ''
        if n > usable:
            short.append(f'{s} {usable:,}' + (f' of {n:,}' if top.by else ''))
            note = (f' (fewer than {n}: the rest are in the bottom third; --fill adds them)' if usable < len(r) else
                    f' (fewer than {n}: only {usable:,} rated games with enough votes)')
        best = ', '.join(g['Title'] for g in r[:3])
        mv = f"at least {res['MinVotes']} votes" + (f", {res['MinVotesIgdb']} for games IGDB knows" if res.get('MinVotesIgdb') and k['igdb_id'] and k['igdb_secret'] else '')
        say(f"  {s}: {len(r):,} rated games ranked ({mv})"
            + ('' if res['Last'] is None else f", {usable:,} above the quality cut ({res['Cut']:.2f})") + note
            + (f'; best: {best}' if best else ''))
        if not r:
            warn(f'{s}: no ratings found, so no {s} games will be kept.')
    if short:
        say(f"  Fewer than {'you asked for' if top.by else str(top.base) + ' games'} can be kept on: {', '.join(short)}. The rest are rated too low or by too few people"
            + ('.' if a.fill else ' (--fill adds the low-rated ones).'))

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
                steps.run(f"Preview: {', '.join(systems)}", tool, ['--mode', 'plan', '--only', ','.join(systems), '--report-dir', rep])
        if 'ARCADE' in selected:
            steps.run('Preview: ARCADE', 'clean-arcade', ['--mode', 'plan', '--report-dir', rep])
        say(f'\nPreview only: nothing was written in {t}. The lists are in {rep} ("kept" rows are the top games you have).')
        say(keys_blurb(k))
        return 1 if steps.failures else 0

    say('\n##### Clearing the folder')
    clear_previous(t)
    write_marker(t, [folder_of(s) for s in selected] + ['_reports'], top.words())
    rep = os.path.join(t, '_reports')
    for kind, tool in ((CART, 'clean-roms'), (DISC, 'clean-discs')):
        systems = [s for s in selected if s in kind]
        if systems:
            steps.run(f"Build: {', '.join(systems)}", tool, ['--mode', 'copy', '--only', ','.join(systems), '--report-dir', rep])
    if 'ARCADE' in selected:
        steps.run('Build: ARCADE', 'clean-arcade', ['--mode', 'copy', '--report-dir', rep])
    if not a.no_art:
        art = [x for s in selected if os.path.isdir(os.path.join(t, folder_of(s))) for x in (C.ARCADE_PARTS if s == 'ARCADE' else [s])]
        if art:
            steps.run('Cover art', 'cover-art', ['--only', ','.join(art)])

    say('\n##### Top games')
    for s in selected:
        have, missing = write_list(t, s, rankings[s], top.of(s), ranks_dir)
        if os.path.isdir(os.path.join(t, folder_of(s))):
            extra = f'; {missing} better-rated games are not in your folders' if missing else ''
            say(f'  {s}: {have} of the top {top.of(s)} kept{extra} (see {folder_of(s)}\\_top games.csv)')
    say(f'\nTop games: {t}')
    say(keys_blurb(k))
    if steps.failures:
        warn('Some steps failed: ' + '; '.join(steps.failures))
        return 1
    from .badges import add, earn
    earn('top')
    add('gold', 1, 3)
    return 0
