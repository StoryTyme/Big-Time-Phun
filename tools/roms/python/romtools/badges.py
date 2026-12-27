"""The badges of the trophy case ("How Boffo are you?"): what they are, and which ones this computer has.

Each earned badge is a small file of its own in the settings folder (badges/<name>.txt, with the day it was earned), so the window, a run
and the host can all note one at the same moment. A badge is never worth an error: what can't be written down is left for the next time.

Some are noted where the thing happens (earn). The others are read from what is there (look): the collection, the paired devices.
The first 28 fill the case; the last shelf is a bonus. A computer with a full case wears the crown on the message boards."""
import os
import re
import time

from . import common as C
from .common import say

HOME = os.path.join(C.USER_DIR, 'badges')
CORE = 28                                    # so many fill the case; the rest is a bonus
SHELVES = ['Your collection', 'Sharp eyes', 'Your way', 'Together', 'For show-offs']
SECRET = ('kid', 'code')                     # what these are for is only told afterwards
RANKS = ((28, 'Totally Boffo'), (21, 'Very Boffo'), (14, 'Pretty Boffo'), (7, 'Kinda Boffo'), (1, 'A little Boffo'), (0, 'Not Boffo yet'))
DAYS = 7
TOLD = 'ROM_BADGES_TOLD'                     # set for the steps a run starts: the run itself tells what was earned
# the colours of the pictures, and the crown of a full case (11 by 11)
PALETTE = {'w': '#ffffff', 'y': '#ffd23f', 'o': '#ff8a1c', 'r': '#ff5470', 'g': '#7de84a', 'd': '#2f9d4a', 'b': '#3c7dff', 'c': '#4de8ff', 'p': '#ff8cf0',
           'v': '#9a5cff', 's': '#c9d2e8', 'm': '#7a83a8', 'n': '#a8683a', 't': '#ffd9a8', 'k': '#0b0415'}
CROWN = ('...........', 'y....y....y', 'yy..yyy..yy', 'yyyyyyyyyyy', 'yyryybyyryy', 'yyyyyyyyyyy', 'ooooooooooo', 'yyyyyyyyyyy', '...........')
# (its file, its name, how to earn it, its picture row by row)
BADGES = [
    ('first', 'First Boffo', 'Build your first system: add a folder, press Run',
     '........... ..sssssss.. ..smmmmms.. ..sbbybbs.. ..sbyyybs.. ..syyyyys.. ..sbyyybs.. ..sbybybs.. ..sssssss.. ..s.s.s.s.. ...........'),
    ('ten', 'Ten of a Kind', 'Have 10 systems in your collection',
     '........... ....rrrrr.. ....rwwwr.. ....rrrrr.. ..bbbbbbb.. ..bwwwwwb.. ..bbbbbbb.. ggggggggg.. gwwwwwwwg.. ggggggggg.. ...........'),
    ('thousand', 'Four Figures', 'Have 1,000 games in your collection',
     '........... ......yyyy. .....yoooyy ......yyyy. .yyyy.oooo. yoooyyyyyy. .yyyy.oooo. .oooo.yyyy. .yyyy.oooo. ..oooo..... ...........'),
    ('regular', 'Regular', 'Use the tools on 7 different days',
     '........... .m..m..m... rrrrrrrrrr. rrrrrrrrrr. wwwwwwwwww. wmwmwmwmww. wwwwwwwwww. wmwmwwwggw. wwwwwwggww. wwwwwwwwww. ...........'),
    ('arcade', 'Insert Coin', 'Have an arcade game in your collection',
     '..rrrrrrr.. ..ryyyyyr.. ..vvvvvvv.. ..vcccccv.. ..vcwcccv.. ..vcccccv.. .vvrvvyvvv. .vvvvvvvvv. ..vvkykvv.. ..vvvvvvv.. ...........'),
    ('disc', 'Disc Jockey', 'Have a disc game in your collection',
     '........... ...sssss... ..swwcccs.. .swwsccpps. .swssssspp. .ccss.ssvv. .ccsssssvs. .sbbssvvws. ..sbbvvws.. ...sssss... ...........'),
    ('homebrew', 'Home Cooking', 'Add free homebrew (Collection tab)',
     '........... ...w..w.... ....w..w... ...w..w.... ........... .rrrrrrrrr. yrrrrrrrrry .rrrrrrrrr. .rrrrrrrrr. ..rrrrrrr.. ...........'),
    ('found', 'Found It!', 'Add a game that was on your missing list',
     '..ssss..... .sccwcs.... sccccwcs... scccccws... sccccccs... .sccccs.... ..ssssnn... ......nnn.. .......nnn. ........nn. ...........'),
    ('upgrade', 'Upgrade', 'Let a run swap in a better version of a game',
     '.....g..... ....ggg.... ...ggggg... ..ggggggg.. .ggggggggg. ....ggg.... ....ggg.... ....ddd.... ....ggg.... ....ddd.... ...........'),
    ('art', 'Picture Perfect', 'Have cover art for 500 games',
     '........... yyyyyyyyyyy ycccccccwyy yccccccwwwy yccgccccccy ycgggccgccy ygggggggggy ydddddddddy yyyyyyyyyyy ........... ...........'),
    ('remix', 'Remix', 'Have a ROM hack in your collection',
     '........... ..vvvv..p.. .v....vpp.. v......ppp. v.....pppp. ........... .vvvv.....p .vvv......p ..vv.....p. ..v.ppppp.. ...........'),
    ('rewind', 'Time Traveler', 'Take a run back with Rewind (Collection tab)',
     '........... .....o....o ....oo...oo ...ooo..ooo ..oyyo.oyyo .oyyyyoyyyy ..oyyo.oyyo ...ooo..ooo ....oo...oo .....o....o ...........'),
    ('cold', 'Brrr!', 'Pack games into cold storage (Add games tab)',
     '.....c..... .c..ccc..c. ..c..c..c.. ...c.c.c... .c..cwc..c. cccccwccccc .c..cwc..c. ...c.c.c... ..c..c..c.. .c..ccc..c. .....c.....'),
    ('plan', 'Look Before You Leap', 'Press Plan before you Run',
     '........... ........... ...wwwww... .wwwbbbwww. wwwbbkbbwww wwwbkkkbwww wwwbbkbbwww .wwwbbbwww. ...wwwww... ........... ...........'),
    ('rules', 'House Rules', 'Run with rules of your own (Rules tab)',
     '........... .tttttttt.. ttwwwwwwtt. .tgwmmmwt.. .tgwwwwwt.. .trwmmmwt.. .twwwwwwt.. .tgwmmmwt.. .tgwwwwwtt. ..tttttttt. ...........'),
    ('picky', 'Picky', 'Tick or untick a game in a list and save it',
     '........... ......dd... .....d.ggg. ....d..ggg. ...d.d..... ..d...d.... .rrr..rrr.. rrwrrrrwrr. rrrrrrrrrr. .rrr..rrr.. ...........'),
    ('top', 'Greatest Hits', 'Build a Top games set (Top games tab)',
     '.bb.....rr. ..bb...rr.. ...bb.rr... ....yyy.... ..yyoooyy.. ..yoowooy.. ..yooowoy.. ..yooowoy.. ..yyoooyy.. ....yyy.... ...........'),
    ('export', 'Pocket Rocket', 'Export your games to a device (Devices tab)',
     '.....r..... ....rrr.... ....www.... ...wwbww... ...wbcbw... ...wwbww... ..rwwwwwr.. .rr.www.rr. .r...o...r. ....oyo.... .....o.....'),
    ('handpicked', 'Handpicked', 'Choose the games for a saved device',
     '..sssssss.. ..sdddds... ..sdggdds.. ..sdgggds.. ..sddddds.. ..sssssss.. ..smssrss.. .smmmssrs.. ..smsssss.. ..sssssss.. ...........'),
    ('poster', 'Poster Child', 'Put up your own picture (the pencil on the poster)',
     '........... ....r...... nnnnnnnnnnn nvvvvvvvyvn nvvrrrvvvvn nvrtttrvvvn nvrkktrvvvn nvvtttvvvvn nvbbbbbvvvn nnnnnnnnnnn ...........'),
    ('update', 'Fresh Paint', 'Press Check for updates (top right)',
     '........... .......nn.. ......nnn.. .....nnn... ....ss..... ...sss..... ..ppps..... .pppp...... .ppp....... pp......... ...........'),
    ('host', 'Acting Boffo', 'Host your collection: press Act Boffo',
     '...ooooo... ..otttttoo. .otttttttt. .ttttttttt. kkkkkkkkkkk .kkwktkkwk. .tkkttttkk. .tttttttrt. ..ttrrrrt.. ...ttttt... ...........'),
    ('pair', 'Shake on It', 'Pair two computers (Servers tab)',
     '........... .yyyy...... yo..oy..... y...yyyy... y..yoyo.y.. yo.yoy..y.. .yyyy...y.. ...yo..oy.. ....yyyy... ........... ...........'),
    ('pull', 'Gimme!', 'Pull a game from a server (Servers tab)',
     '........... ....ccc.... ....ccc.... ....ccc.... ..ccccccc.. ...ccccc... ....ccc.... s....c....s s.........s sssssssssss ...........'),
    ('push', 'Here, Have This', 'Push a game to a server (Servers tab)',
     '..yy...yy.. .y..y.y..y. ..yyyyyyy.. rrrryyyrrrr rrrryyyrrrr ........... rrrryyyrrr. rrrryyyrrr. rrrryyyrrr. rrrryyyrrr. ...........'),
    ('board', 'Hello, Computer', 'Leave a message on a message board',
     'sssssssssss skkkkkkkkks skgkkkgkkks skkkkkkkkks skgkkkgkkks skkgggkkkks skkkkkkkkks sssssssssss ....mmm.... ..mmmmmmm.. ...........'),
    ('direct', 'Cupid', 'Send a direct message to one computer',
     '........yyy .rr..rr..yy rrwrrrrry.y rwrrrrrw... rrrrrrwr... .rrrrwrr... ..rrwrr.... ...wrr..... ..w.r...... yy......... yy.........'),
    ('twoway', 'Twice the Boffo', 'Have two computers host for each other',
     '.......b... .......bb.. .bbbbbbbbb. .bbbbbbbbbb .......bb.. ..r....b... .rr........ rrrrrrrrrr. .rrrrrrrrr. .rr........ ..r........'),
    ('perfect', 'Perfect Set', 'Miss nothing on a whole system',
     '........... ........... ..ccwwcc... .ccwwcccb.. cccccccccb. .bbcccbbb.. ..bbccbb... ...bbbb.... ....bb..... ........... ...........'),
    ('split', 'Lightning Round', 'Pull from several servers at the same time',
     '....yyyyy.. ...ywwyo... ...ywyo.... ..ywwyo.... ..ywyyyy... .ywwyyyo... ....ywyo... ...ywyo.... ...yyo..... ..yyo...... ..yo.......'),
    ('wifi', 'Look, No Cables', 'Export to a device over Wi-Fi',
     '........... ...ccccc... .cc.....cc. c..ccccc..c ..c.....c.. ....ccc.... ...c...c... .....w..... ....www.... .....w..... ...........'),
    ('globe', 'Globetrotter', 'Connect to a server outside your network',
     '....bbbb... ..bbggbbb.. .bggggbbgb. .bbgggbbgg. bbbbggbbbgb bbbbbgggbbb .bbbbggggb. .bbbbbggbb. ..bbbbgbb.. ....bbb.... ...........'),
    ('tenthousand', 'Five Figures', 'Have 10,000 games in your collection',
     '........... yyyyyyyyyyy y.yywyyyy.y y.yywyyyy.y .yyywyyyyy. ...yyyyy... ....yyy.... .....y..... ....ooo.... ..nnnnnnn.. ...........'),
    ('kid', 'The Kid Himself', 'Kid Chameleon is in your collection',
     '....ggg.... ..ggggggg.. .gggggwwwg. .ggggwwkwgg ggggggwwwgg gggggggggg. dgggggrrrrr dggdggg.... d.dd.dg.... dd...d..... ...........'),
    ('code', 'Up Up Down Down', 'You know the old code',
     '........... ....mmm.... ....mwm.... ....mmm.... .mmmmmmmmm. .mwmmkmmwm. .mmmmmmmmm. ....mmm.... ....mwm.... ....mmm.... ...........'),
]
NAMES = {b[0]: b[1] for b in BADGES}
ORDER = [b[0] for b in BADGES]
NOT_GAMES = ('Cover Art', 'samples')
DISC = {'PlayStation', 'PlayStation 2', 'PlayStation Portable', 'Saturn', 'Dreamcast', 'TurboGrafx-CD', 'Sega CD', '3DO', 'Neo Geo CD', 'GameCube'}


# ------------------------------------------------------------------ having them
def _path(name):
    return os.path.join(HOME, name + '.txt')


def _note(name, text):
    """Makes a file once. True when it was not there yet."""
    try:
        C.mkdir(HOME)
        with open(_path(name), 'x', encoding='utf-8') as f:
            f.write(text)
        return True
    except OSError:   # (there already, or it can't be written)
        return False


def earn(*names):
    """Notes that these are earned. Returns those that are new."""
    return [n for n in names if n in NAMES and _note(n, time.strftime('%Y-%m-%d'))]


def earned():
    """{badge: the day it was earned, as 2026-12-27}, in the order of the case."""
    try:
        there = set(os.listdir(HOME))
    except OSError:
        return {}
    out = {}
    for n in ORDER:
        if n + '.txt' in there:
            try:
                with open(_path(n), encoding='utf-8') as f:
                    day = f.read(10)
            except (OSError, UnicodeError):
                day = ''
            out[n] = day if re.fullmatch(r'\d{4}-\d\d-\d\d', day) else ''
    return out


def count(have=None):
    """How many of the 28 that fill the case."""
    have = earned() if have is None else have
    return sum(n in have for n in ORDER[:CORE])


def full():
    """The case is complete: this computer wears the crown."""
    return count() == CORE


def rank(n):
    return next(name for least, name in RANKS if n >= least)


def today():
    """The tools are used today."""
    if os.path.exists(_path('regular')):
        return
    _note('day ' + time.strftime('%Y-%m-%d'), '')
    try:
        if sum(f.startswith('day ') for f in os.listdir(HOME)) >= DAYS:
            earn('regular')
    except OSError:
        pass


# ------------------------------------------------------------------ what can be seen
def _names(folder):
    """(files, folders) in a folder, without the lists and reports of these tools."""
    files, folders = [], []
    try:
        with os.scandir(folder) as it:
            for e in it:
                if not e.name.startswith(('_', '.')):
                    (folders if e.is_dir() else files).append(e.name)
    except OSError:
        pass
    return files, folders


def _system(folder, arcade):
    """(the games, how many pictures) of one system's folder. An arcade game can be there for both emulators, and counts once."""
    files, folders = _names(folder)
    games, art = {os.path.splitext(f)[0].lower() for f in files}, 0
    if 'Cover Art' in folders:
        art += len(_names(os.path.join(folder, 'Cover Art'))[0])
    for f in folders:
        if f in NOT_GAMES:
            continue
        if arcade or f == 'Hacks':
            more, pictures = _system(os.path.join(folder, f), False)
            games |= more
            art += pictures
        else:
            games.add(f.lower())   # (a disc game in a folder of its own)
    return games, art


def _says(path, text):
    try:
        with open(path, encoding='utf-8-sig', errors='replace') as f:
            return any(text in line for line in f)
    except OSError:
        return False


def _collection(target, need):
    out, systems, games, art = set(), 0, 0, 0
    for name in _names(target)[1]:
        d = os.path.join(target, name)
        report = os.path.join(d, '_cleanup report.csv')
        if not os.path.exists(report):
            continue
        mine, pictures = _system(d, name == 'Arcade')
        if not mine:
            continue
        systems, games, art = systems + 1, games + len(mine), art + pictures
        if name == 'Arcade':
            out.add('arcade')
        if name in DISC:
            out.add('disc')
        if _names(os.path.join(d, 'Hacks'))[0]:
            out.add('remix')
        if any(g.startswith('kid chameleon') for g in mine):
            out.add('kid')
        if 'homebrew' in need and 'homebrew' not in out and _says(report, 'free homebrew from '):
            out.add('homebrew')
        try:
            if 'found' in need and 'found' not in out and C.read_csv(os.path.join(d, '_acquired games.csv')):
                out.add('found')
        except (OSError, ValueError):
            pass
        if 'perfect' in need and 'perfect' not in out:
            from .find_missing import progress
            try:
                p = progress(C.read_csv(os.path.join(d, '_missing games history.csv')))
                if p and p[1] and p[0] >= p[1]:
                    out.add('perfect')
            except (OSError, ValueError, KeyError):
                pass
    out |= {n for n, ok in (('first', systems), ('ten', systems >= 10), ('thousand', games >= 1000), ('tenthousand', games >= 10000), ('art', art >= 500)) if ok}
    return out


def _paired():
    from . import remote as RM
    from . import twoway
    from .host import read_settings
    out = set()
    if [d for d in read_settings()['Devices'] if d.get('Key')] or [r for r in RM.read_remotes() if r.get('ToolsHost') and r.get('Key')]:
        out.add('pair')
    if twoway.links():
        out.add('twoway')
    return out


def _replaced():
    from .swap import replaced_folder
    return {'upgrade'} if any(files for _, _, files in os.walk(replaced_folder())) else set()


def look(target=None):
    """Earns what the collection, the paired devices and the replaced games show. Returns what is new."""
    need, out = set(ORDER) - set(earned()), set()
    steps = [(('pair', 'twoway'), _paired), (('upgrade',), _replaced)]
    if target and os.path.isdir(target) and not C.is_drive_root(target):
        steps.append((('first', 'ten', 'thousand', 'tenthousand', 'arcade', 'disc', 'homebrew', 'found', 'art', 'remix', 'perfect', 'kid'), lambda: _collection(target, need)))
    for names, step in steps:
        if need & set(names):
            try:
                out |= step()
            except (Exception, SystemExit):   # (a damaged list is told where it is used)
                pass
    return earn(*[n for n in ORDER if n in out])


# ------------------------------------------------------------------ a command
def after(a, code):
    """What a command that went well earns by itself."""
    if code:
        return
    if getattr(a, 'plan', False) or getattr(a, 'mode', '') == 'plan':
        return earn('plan')
    if a.command in ('update', 'clean-roms', 'clean-discs', 'clean-arcade') and (
            any(v is True and k.startswith('drop_') for k, v in vars(a).items()) or
            getattr(a, 'region_order', None) and C.O.region_order != C.DEFAULT_REGION_ORDER):
        earn('rules')


def tell(before):
    """What was earned since, as the last lines of a run."""
    for n in earned():
        if n not in before:
            say(f'Badge earned: {NAMES[n]}! (How Boffo are you?)')


def add_parser(sub):
    p = sub.add_parser('badges', help='How Boffo are you? The badges this computer has, and how to earn the others.')
    p.add_argument('--target', default=C.CURATED_ROOT, help='Your collection (default: ROM_TARGET).')
    p.set_defaults(func=run)
    return p


def run(a):
    look(a.target)
    have = earned()
    n = count(have)
    say(f'How Boffo are you? {rank(n)}: {n} of {CORE} badges.' + (' You wear the crown on every message board.' if n == CORE else ''))
    for i, (name, title, how, _) in enumerate(BADGES):
        if i % 7 == 0:
            say(f'\n{SHELVES[i // 7]}' + (' (bonus)' if i >= CORE else ''))
        hidden = name in SECRET and name not in have
        say(f"  [{'X' if name in have else ' '}] {'???' if hidden else title:<21} {'A secret.' if hidden else how}" + (f' ({have[name]})' if have.get(name) else ''))
    return 0
