"""Games the databases file as versions of one game, while there is more to it. A collection has one version of each game, so without this
Osu! Tatakae! Ouendan would be left out for Elite Beat Agents, which has other songs, characters and stories.

Three ways a title stands apart from the others it is filed with:
  DIFFERENT   really another game: for everyone
  LOOKS       the same game with other characters or another licence (Panel de Pon, Tetris Attack): only when you ask for those
  your own    the ones you ticked with Keep both, by their name in the database

Yours are in keep-both.txt in your settings folder: one on a line, with its system ("Nintendo - Nintendo DS: Osu! Tatakae! Ouendan (Japan)").
All of it takes effect where a database is read (common.parse_dat), so adding games, missing games and pulls follow it alike."""
import functools
import os
import re

from . import common as C
from .common import say

# (the system, a title of the game it is filed with, the titles that stand apart)
DIFFERENT = (
    ('Microsoft - MSX2', 'Ouke no Tani - El Giza no Fuuin', 'Ouke no Tani - El Giza no Fuuin - Edit Contest Yuushuu Sakuhinshuu'),
    ('Nintendo - Game Boy', 'Game Boy Wars Turbo', 'Game Boy Wars Turbo - Famitsu Version'),
    ('Nintendo - Nintendo DS', "Dora's Cooking Club", "Dora's Big Birthday Adventure"),
    ('Nintendo - Nintendo DS', 'Elite Beat Agents', 'Osu! Tatakae! Ouendan'),
    ('Nintendo - Nintendo DS', 'Jam Sessions - Sing & Play Guitar', "Hiite Utaeru DS Guitar 'M-06'"),
    ('Nintendo - Nintendo DS', 'Jam with the Band', 'Daigassou! Band-Brothers DX'),
    ('Nintendo - Nintendo DS', 'MLB Power Pros 2008', 'Power Pro Kun Pocket 10'),
    ('Nintendo - Super Nintendo Entertainment System', 'Jetsons, The - Invasion of the Planet Pirates', 'Youkai Buster - Ruka no Daibouken'),
)
LOOKS = (
    ('NEC - PC Engine - TurboGrafx-16', 'Cratermaze', 'Doraemon - Meikyuu Daisakusen'),
    ('NEC - PC Engine - TurboGrafx-16', 'J.J. & Jeff', 'Kato-chan Ken-chan'),
    ('NEC - PC Engine - TurboGrafx-16', 'Keith Courage in Alpha Zones', 'Mashin Eiyuuden Wataru'),
    ('Nintendo - Game Boy', 'Bugs Bunny Crazy Castle, The', 'Mickey Mouse'),
    ('Nintendo - Game Boy', 'Castelian', 'Kyoro-chan Land'),
    ('Nintendo - Game Boy', 'Garfield Labyrinth', 'Mickey Mouse IV - Mahou no Labyrinth'),
    ('Nintendo - Game Boy', 'Garfield Labyrinth', 'Real Ghostbusters, The'),
    ('Nintendo - Game Boy', "Kwirk - He's A-maze-ing!", 'Puzzle Boy'),
    ('Nintendo - Game Boy', 'McDonaldland', 'Spot - Cool Adventure', 'Spot - The Cool Adventure'),
    ('Nintendo - Game Boy', 'Wario Blast Featuring Bomberman!', 'Bomberman GB'),
    ('Nintendo - Game Boy', "We're Back! - A Dinosaur's Story", 'Agro Soar'),
    ('Nintendo - Game Boy', "We're Back! - A Dinosaur's Story", 'Baby T-Rex'),
    ('Nintendo - Game Boy', "We're Back! - A Dinosaur's Story", 'Bamse'),
    ('Nintendo - Game Boy Advance', 'Gem Smashers', 'Pazuninn - Umininn no Puzzle de Nimu'),
    ('Nintendo - Game Boy Advance', 'Pop Idol', 'American Idol'),
    ('Nintendo - Game Boy Advance', 'Pop Idol', 'Deutschland Sucht den Superstar'),
    ('Nintendo - Game Boy Color', 'European Super League', 'Mia Hamm Soccer Shootout'),
    ('Nintendo - Game Boy Color', 'F.A. Premier League Stars 2001, The', 'Bundesliga Stars 2001'),
    ('Nintendo - Game Boy Color', 'F.A. Premier League Stars 2001, The', 'LNF Stars 2001'),
    ('Nintendo - Game Boy Color', 'Monster Rancher Explorer', 'Solomon'),
    ('Nintendo - Game Boy Color', "Pop'n Pop", 'Yogi Bear - Great Balloon Blast'),
    ('Nintendo - Nintendo 64', 'Beetle Adventure Racing!', 'HSV Adventure Racing!'),
    ('Nintendo - Nintendo 64', 'International Superstar Soccer 2000', 'Jikkyou J.League 1999 - Perfect Striker 2'),
    ('Nintendo - Nintendo DS', "America's Next Top Model", "Germany's Next Topmodel - Das Offizielle Spiel zur Show", 'Mission Runway'),
    ('Nintendo - Nintendo DS', 'Winx Club - Secret Diary 2009', 'Diary Girl'),
    ('Nintendo - Nintendo Entertainment System', 'Adventure Island Classic', 'Sun Xiaomao Qihuan Dao - Kiddy Sun in Fantasia'),
    ('Nintendo - Nintendo Entertainment System', 'Castelian', 'Kyoro-chan Land'),
    ('Nintendo - Nintendo Entertainment System', 'Chubby Cherub', 'Obake no Q Tarou - Wanwan Panic'),
    ('Nintendo - Nintendo Entertainment System', 'Circus Caper', 'Moeru! Oniisan'),
    ('Nintendo - Nintendo Entertainment System', 'Dragon Power', 'Dragon Ball - Le Secret du Dragon', 'Dragon Ball - Shen Long no Nazo'),
    ('Nintendo - Nintendo Entertainment System', 'Kid Klown in Night Mayor World', 'Mickey Mouse III - Yume Fuusen'),
    ('Nintendo - Nintendo Entertainment System', 'Ninja Kid', 'Gegege no Kitarou - Youkai Daimakyou'),
    ('Nintendo - Nintendo Entertainment System', 'R.B.I. Baseball', 'Pro Yakyuu - Family Stadium'),
    ('Nintendo - Nintendo Entertainment System', 'Renegade', 'Nekketsu Kouha Kunio-kun'),
    ('Nintendo - Nintendo Entertainment System', 'Shatterhand', 'Tokkyuu Shirei Solbrain'),
    ('Nintendo - Nintendo Entertainment System', "Snoopy's Silly Sports Spectacular!", 'Donald Duck'),
    ('Nintendo - Nintendo Entertainment System', 'Tecmo Cup - Football Game', 'Captain Tsubasa'),
    ('Nintendo - Nintendo Entertainment System', 'Totally Rad', 'Magic John'),
    ('Nintendo - Nintendo Entertainment System', 'Trolls in Crazyland, The', 'Doki! Doki! Yuuenchi - Crazy Land Daisakusen'),
    ('Nintendo - Nintendo Entertainment System', 'WCW World Championship Wrestling', 'Superstar Pro Wrestling'),
    ('Nintendo - Nintendo Entertainment System', "Whomp 'Em", 'Saiyuuki World 2 - Tenjoukai no Majin'),
    ('Nintendo - Nintendo Entertainment System', 'Wrath of the Black Manta', 'Ninja Cop Saizou'),
    ('Nintendo - Nintendo Entertainment System', 'Yo! Noid', 'Kamen no Ninja - Hanamaru'),
    ('Nintendo - Super Nintendo Entertainment System', '90 Minutes - European Prime Goal', 'J.League Soccer - Prime Goal 3'),
    ('Nintendo - Super Nintendo Entertainment System', 'Cyber Spin', 'Shinseiki GPX - Cyber Formula'),
    ('Nintendo - Super Nintendo Entertainment System', "Kirby's Ghost Trap", 'Super Puyo Puyo'),
    ('Nintendo - Super Nintendo Entertainment System', 'Mecarobot Golf', 'Serizawa Nobuo no Birdie Try'),
    ('Nintendo - Super Nintendo Entertainment System', 'Natsume Championship Wrestling', "Zen-Nihon Pro Wres' - Sekai Saikyou Tag"),
    ('Nintendo - Super Nintendo Entertainment System', 'Soccer Shootout', "J.League Excite Stage '94"),
    ('Nintendo - Super Nintendo Entertainment System', 'Street Combat', 'Ranma 1-2 - Chounai Gekitou Hen'),
    ('Nintendo - Super Nintendo Entertainment System', 'Super Batter Up', 'Super Famista'),
    ('Nintendo - Super Nintendo Entertainment System', 'Tetris Attack', 'Panel de Pon'),
    ('Nintendo - Super Nintendo Entertainment System', 'Virtual Soccer', 'J.League Super Soccer'),
    ('Nintendo - Super Nintendo Entertainment System', 'World League Basketball', 'NCAA Basketball'),
    ('Nintendo - Super Nintendo Entertainment System', 'World League Basketball', 'Super Dunk Shot'),
    ('Sega - Game Gear', 'Factory Panic', 'Ganbare Gorby!'),
    ('Sega - Master System - Mark III', 'Alex Kidd - High-Tech World', 'Anmitsu Hime'),
    ('Sega - Master System - Mark III', 'Asterix and the Secret Mission', 'Aventuras da TV Colosso, As'),
    ('Sega - Master System - Mark III', 'Astro Warrior', 'Sapo Xule - S.O.S. Lagoa Poluida'),
    ('Sega - Master System - Mark III', 'Black Belt', 'Hokuto no Ken'),
    ('Sega - Master System - Mark III', 'Cyborg Hunter', 'Chouon Senshi Borgman'),
    ('Sega - Master System - Mark III', 'Ghost House', 'Chapolim x Dracula - Um Duelo Assustador'),
    ('Sega - Master System - Mark III', 'Kung Fu Kid', 'Sapo Xule - O Mestre do Kung Fu'),
    ('Sega - Master System - Mark III', 'Pro Wrestling', 'Gokuaku Doumei Dump Matsumoto'),
    ('Sega - Master System - Mark III', 'Psycho Fox', 'Sapo Xule vs. Os Invasores do Brejo'),
    ('Sega - Master System - Mark III', 'Secret Command', 'Rambo - First Blood Part II'),
    ('Sega - Master System - Mark III', 'SpellCaster', 'Kujaku Ou'),
    ('Sega - Master System - Mark III', 'Teddy Boy', 'Geraldinho'),
    ('Sega - Master System - Mark III', "Wonder Boy III - The Dragon's Trap", 'Turma da Monica em - O Resgate'),
    ('Sega - Master System - Mark III', 'Wonder Boy in Monster Land', 'Monica no Castelo do Dragao'),
    ('Sega - Mega Drive - Genesis', 'European Club Soccer', 'J. League Champion Soccer'),
    ('Sega - Mega Drive - Genesis', 'European Club Soccer', 'World Trophy Soccer'),
    ('Sega - Mega Drive - Genesis', 'NHL 95', 'Elitserien 95'),
    ('Sega - Mega Drive - Genesis', 'NHL 96', 'Elitserien 96'),
    ('Sega - Mega Drive - Genesis', 'Wonder Boy in Monster World', 'Turma da Monica na Terra dos Monstros'),
)

HEADER = """# Games you keep beside another version of them: one on a line, by system and by name in the game database.
# The window writes this (Rules tab: Other versions...). A line "looks: on" also keeps games that got a different look elsewhere.
"""
OTHER = re.compile(r'(?:other version of|you have another version of it:|you have it already:) (.+)$')
ON = re.compile(r'^looks\s*:\s*on$', re.I)


def path():
    return os.environ.get('ROM_KEEP_BOTH') or os.path.join(C.USER_DIR, 'keep-both.txt')


def system_of(dat):
    """The system in the name of a database: 'pc - Nintendo - Nintendo DS (Decrypted) (Parent-Clone)...' -> 'Nintendo - Nintendo DS'."""
    return re.sub(r'\s*\(.*$', '', re.sub(r'^pc - ', '', os.path.basename(dat), flags=re.I)).strip()


def read():
    """(whether games with a different look stay too, {system: names you keep beside another version})"""
    looks, mine = False, {}
    try:
        with open(path(), encoding='utf-8-sig') as f:
            lines = f.read().splitlines()
    except (OSError, ValueError):
        return looks, mine
    for x in map(str.strip, lines):
        if ON.match(x):
            looks = True
        elif x and not x.startswith('#'):
            system, colon, name = x.partition(': ')
            if colon:
                mine.setdefault(system.strip(), set()).add(name.strip())
    return looks, mine


def write(looks, mine):
    lines = (['looks: on'] if looks else []) + [f'{s}: {n}' for s in sorted(mine) for n in sorted(mine[s], key=str.lower)]
    C.mkdir(os.path.dirname(path()))
    with open(path() + '.part', 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(HEADER + '\n'.join(lines) + ('\n' if lines else ''))
    C.replace(path() + '.part', path())


def set_looks(on):
    was, mine = read()
    if was != bool(on):
        write(on, mine)


def change(system, add=(), remove=()):
    """Keeps games beside their other versions from now on, or no longer."""
    looks, mine = read()
    got = (mine.get(system, set()) | set(add)) - set(remove)
    mine = {**mine, system: got} if got else {s: n for s, n in mine.items() if s != system}
    write(looks, mine)


def sides(system, looks):
    """{title's key: which of the games filed together it is}"""
    return {C.to_key(t): i for i, (s, _, *titles) in enumerate(DIFFERENT + (LOOKS if looks else ()), 1) if s == system for t in titles}


def titles(name):
    return [C.to_key(t) for t in re.sub(r'\s*\(.*$', '', name).split(' ~ ')]


def another_look(system, name):
    """The title it is filed with, when this is that game with a different look ('' when it isn't)."""
    ks = set(titles(name))
    for s, beside, *some in LOOKS:
        if s == system:
            if ks & {C.to_key(t) for t in some}:
                return beside
            if C.to_key(beside) in ks:
                return some[0]
    return ''


def left_out(rows, there=()):
    """The games of a report that were left out for one by quite another name: [(row, the other one's name)]. there: the collection's own report"""
    stem = lambda p: os.path.splitext(os.path.basename((p or '').replace('\\', '/')))[0]
    by_file = {}
    for r in [*there, *rows]:
        if r.get('NoIntro') and (r.get('Action') or '').startswith('kept'):
            by_file.update({stem(r.get(k)).lower(): r['NoIntro'] for k in ('Source', 'Output') if r.get(k)})
    out = []
    for r in rows:
        m = OTHER.match(r.get('Reason') or '') if r.get('NoIntro') else None
        if m:
            kept = os.path.splitext(m[1])[0]
            kept = by_file.get(kept.lower()) or kept
            if not set(titles(r['NoIntro'])) & set(titles(kept)):
                out.append((r, kept))
    return out


def tell(rows):
    """In the log of a run: games left out for another one. Many have only another name in another region: then just how many."""
    some = {r['NoIntro']: kept for r, kept in left_out(rows)}
    if not some:
        return
    if len(some) <= 3:
        for mine, yours in some.items():
            say(f'  Left out: {mine}. You have {yours}, and the game database files the two as one game.')
    else:
        say(f'  {len(some):,} games were left out for one you have by another name')
    say('  Want to keep both? Rules tab > Other versions...')


def folders():
    """{folder of the collection: its databases}, of the systems whose databases say which games are versions of one another"""
    from .clean_roms import SYSTEMS
    return {s['Folder']: s['Dats'] for s in SYSTEMS if s['Kind'] not in ('cart', 'whdload')}


def systems_of(folder):
    """The systems of the databases a folder of the collection goes by, with their files: [(system, file)]"""
    return [(system_of(f), f) for f in map(C.find_dat, folders().get(folder, ())) if f]


@functools.lru_cache(maxsize=8)
def _names(file, when):
    return frozenset(g.get('name') or '' for g in C.parse_dat(file, apart=False).iter('game'))


def system_with(folder, name):
    """The system whose database has a game of this name, of those a folder of the collection goes by ('' when none has)."""
    return next((s for s, f in systems_of(folder) if name in _names(f, os.path.getmtime(f))), '')


def choices(folder):
    """What the window lists for a system's folder: games in your folders that were left out for one you have by another name, and those
    you keep both of: Key and Name (in the database), System, Game, Region, Type, Info, Checked."""
    from .clean_roms import SYSTEMS
    name = os.path.basename(folder)
    of = {}   # {a name in the database: its system}
    for system, file in systems_of(name):
        for n in _names(file, os.path.getmtime(file)):
            of.setdefault(n, system)
    _, mine = read()
    short = next((s['Name'] for s in SYSTEMS if s['Folder'] == name), '')
    out, seen, there = {}, {}, []
    for path in (os.path.join(folder, '_cleanup report.csv'), os.path.join(C.REPORT_DIR, f'{short}.csv')):
        rows = C.read_csv(path) if os.path.isfile(path) else []
        before, there = there, rows
        for r, kept in left_out(rows, before):
            n = r['NoIntro']
            if n not in of or n in out or n in mine.get(of[n], ()):
                continue
            first = seen.get((of[n], titles(n)[0]))
            if first and C.region_index(out[first]['Region'].split(', ')) <= C.region_index((r.get('Region') or '').split(', ')):
                continue   # (one row for each title, its best version)
            out.pop(first, None)
            seen[of[n], titles(n)[0]] = n
            out[n] = {'Region': r.get('Region') or '', 'Info': kept, 'Checked': False, 'Type': 'Different look' if another_look(of[n], n) else 'Another name'}
    for system, names in mine.items():
        for n in names:
            if of.get(n) == system:
                m = re.match(r'^[^(]*\(([^)]+)\)', n)
                out[n] = {'Region': m[1] if m else '', 'Info': 'You keep both', 'Checked': True, 'Type': 'Different look' if another_look(system, n) else 'Another name'}
    got = [dict(r, Key=n.lower(), Name=n, System=of[n], Game=C.format_title(re.sub(r'\s*\(.*$', '', n).split(' ~ ')[0])) for n, r in out.items()]
    return sorted(got, key=lambda r: (r['Type'] != 'Different look', r['Game'].upper()))


def save(rows, state):
    """What was ticked in that window."""
    for system in {r['System'] for r in rows}:
        mine = [r for r in rows if r['System'] == system]
        change(system, [r['Name'] for r in mine if state[r['Key']]], [r['Name'] for r in mine if not state[r['Key']]])


def run(a):
    looks, mine = read()
    if a.looks:
        set_looks(a.looks == 'on')
    for name in a.add or ():
        found = {system_with(d, name) for d in folders()} - {''}
        if not found:
            raise SystemExit(f'No game database has "{name}": give its full name there, such as "Panel de Pon (Japan)".')
        for s in found:
            change(s, add=[name])
    for name in a.remove or ():
        if not any(name in n for n in mine.values()):
            raise SystemExit(f'"{name}" is not one of the games you keep both of.')
        for s in [s for s, n in mine.items() if name in n]:
            change(s, remove=[name])
    looks, mine = read()
    say(f"Games that got a different look elsewhere: {'kept too' if looks else 'left out, as you have them already'}")
    say('Games you keep beside another version:' + ('' if mine else ' none'))
    for s in sorted(mine):
        for n in sorted(mine[s], key=str.lower):
            say(f'  {n}  ({s})')
    return 0


def add_parser(sub):
    p = sub.add_parser('keep-both', help='Games the databases file as one: keep both.', description=__doc__.split('\n\n')[0])
    p.add_argument('--add', action='append', metavar='NAME', help='Keep this game beside its other versions (its name in the game database; may be repeated).')
    p.add_argument('--remove', action='append', metavar='NAME', help='No longer.')
    p.add_argument('--looks', choices=('on', 'off'), help='Also keep games that got a different look elsewhere, such as Panel de Pon beside Tetris Attack.')
    p.set_defaults(func=run)
    return p


def split(root, dat):
    """Gives the games of a database that stand apart a family of their own."""
    system = system_of(dat)
    looks, mine = read()
    by_title, by_name = sides(system, looks), mine.get(system, ())
    if not by_title and not by_name:
        return
    alone, along = set(by_name), {}   # (a name you keep takes its other regions and revisions along: the best of those is the one you get)
    families = {}
    for g in root.findall('game'):
        families.setdefault(g.get('cloneof') or g.get('name') or '', []).append(g)
    for parent, some in families.items():
        if len(some) < 2:
            continue
        groups = {}
        names = [g.get('name') or '' for g in some]
        for n in alone.intersection(names):
            if not all(set(titles(n)) & set(titles(x)) for x in names):
                along.update({k: n for k in titles(n)})
        for g, n in zip(some, names):
            side = ('name', n) if n in alone and titles(n)[0] not in along else next((('name', along[k]) for k in titles(n) if k in along), 0) or next((by_title[k] for k in titles(n) if k in by_title), 0)
            groups.setdefault(side, []).append(g)
        along.clear()
        if len(groups) < 2:
            continue
        for group in groups.values():
            names = [g.get('name') for g in group]
            first = parent if parent in names else names[0]
            for g in group:
                if g.get('name') == first:
                    g.attrib.pop('cloneof', None)
                else:
                    g.set('cloneof', first)
