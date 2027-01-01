"""What in a cold storage isn't a game (tidy.py): emulators and programs, manuals and pictures, lists and notes. They get a folder of their
own there, "Not games", so that the folders of the systems hold games.

When in doubt, a file stays where it is. What never moves: a program that isn't known to be an emulator or a tool (it may be the game itself), and all
that is below it; BIOS files, saves, patches and what lies with them; what belongs to a disc game's own folder; a set; anything of an arcade
set. An emulator moves with everything in its folder, or not at all.

Junk (only left out when asked): Thumbs.db and the like, links to web pages, temporary files. Each is looked at, not only its name."""
import collections
import os
import re

from . import cold_storage as CS
from .common import I

FOLDER = CS.APART
PROGRAMS, PICTURES, NOTES = 'Emulators and programs', 'Manuals and pictures', 'Lists and notes'

# (by the start of the program's name, or of its folder's name for the vaguest)
KNOWN = re.compile(r'''^(z?snes9x|zsnes|bsnes|higan|ares\b|nestopia|fceu|virtuanes|jnes|nesticle|rocknes|mesen|punes|visualboy|vba|gameboy\ advance\ visualboy|mgba|no\$gba|bgb|gambatte|sameboy|
    project64|pj64|1964|mupen|nemu64|ultrahle|supra(hle)?\b|corn[hl]?\b|apollo\b|daedalus|tr64|trwin|simple64|cen64|desmume|melonds|citra|lime3ds|azahar|dolphin(-emu|wx|qt2?)?\b|dolphin|
    epsxe|psxfin|pcsx|duckstation|xebra|mednafen|mednaffe|ppsspp|jpcsp|ssf\b|yabause|kronos|nulldc|demul|redream|reicast|flycast|makaron|elysianvmu|chankast|
    gens\b|gens32|kega|fusion\b|sega\ mega\ drive\ fusion|regen\b|blastem|genecyst|meka|emukon|dega\b|osmose|magicengine|magic\ engine|ootake|turboengine|hu-?go|
    stella|z26|prosystem|handy\b|bluemsx|openmsx|fmsx|winuae|fs-uae|ccs64|x64sc|winvice|vice\b|xqemu|cemu\b|freedo|4do|phoenix\b|o2em|virtualjaguar|neopop|oswan|racedrv|
    retroarch|emulationstation|bizhawk|emuhawk|openemu|mame(ui|p|w|d|pp)?(32|64)?\b|mameui|mamep|fbneo|fbalpha|fba\b|fba64|winkawaks|kawaks|nebula|neoragex|callus|calice|raine\b|zinc\b|model2|m2emulator|supermodel|
    chdman|clrmame|cmpro|romcenter|romvault|romulus|good(nes|snes|n64|gb|gba|gen|gbx|sms|gg|pce|tools|psx|lynx|7800|col|nds|msx)|n64\ ?rom ?renamer|n64romrenamer|lunar\ ?ips|flips\b|floating\ ?ips|xdelta|cdmage|
    isobuster|gdi-?utils|gditools|imgburn|daemon|padus|discjuggler|alcohol|psx2psp|popstation|ultraiso|bin2iso|cdztool|izarc|7-?zip|7z\d|winrar|ups\.exe|beat\b)''', I | re.X)
PROGRAM = re.compile(r'\.(exe|dll)$', I)
EMULATORS = re.compile(r'^\W*(\d+\W+)?(emu(lator)?s?|emulators? (and|&) (tools|programs)|tools (and|&) emulators)\W*$', I)   # a folder's whole name
MANUALS = re.compile(r'^\W*(\d+\W+)?(.* )?(manuals?|docs?|documents?|documentation|guides?|instructions?)\W*$', I)
SAVE = re.compile(r'\.(srm|sav|sra|eep|fla|mpk|mcr|mcd|mc|ss\d|st\d|state\d*|zs\d|sa1|rtc|vmu?s?|dsv|brm|000|bkr)$|\.state\.png$', I)
PATCH = re.compile(r'\.(ips|ips32|ebp|ups|bps|xdelta|vcdiff|xd|ppf|aps|rup|bdf|bsdiff)$', I)
DISC = re.compile(r'\.(cue|gdi|ccd|mds|mdf|img|iso|bin|chd|cdi|cso|pbp|sub|raw|nrg|rvz|gcz|gcm|wbfs|msu|pcm)$', I)
OTHER_GAME = re.compile(r'\.(rom|int|bs|st|nsf|spc|xex|atr|dsk|cas|tap|tzx|z80|sna|lha|hdf|ipf|wad|pak|nsp|xci|wua|swc)$', I)
STAY = re.compile(r'^\W*(\d+\W+)?(bios(es)?\b.*|firmware|ms-?dos|dos( games)?|dosbox|windows( games)?|pc( games)?|scummvm|ports|openbor|flash( games)?|rpg ?maker|pico-?8|tic-?80|'
                  r'saves?|save ?states?|save ?files|states|cheats?|(.*(?<![a-z]))?(hacks?|translations?|patch(es)?))\W*$', I)
BIOS = re.compile(r'(?<![a-z])(bios|scph\d+|firmware|kickstart|syscard)|^(dc_boot|dc_flash|neogeo|qsound|awbios|naomi2?)\.', I)
PAPER = re.compile(r'\.(pdf|cbr|cbz|djvu|epub)$', I)
PICTURE = re.compile(r'(?<!\.p8)\.(png|jpe?g|gif|bmp|tiff?|webp)$', I)
NOTE = re.compile(r'\.(txt|nfo|diz|docx?|rtf|md5|sfv|html?|xlsx?|csv|odt)$', I)
OURS = re.compile(r'^_')   # our own lists (_hacks.csv, _missing games.csv)
JUNK_NAME = re.compile(r'^(thumbs\.db|ehthumbs(_vista)?\.db|desktop\.ini|\.ds_store|~\$.*)$', I)
JUNK_KIND = re.compile(r'\.(url|website|webloc|tmp)$', I)
SMALL = 1 << 20


def parts(rel):
    return [x for x in re.split(r'[\\/]+', rel) if x]


def junk(rel, size, path=''):
    """True for what nobody misses. A link and a temporary file are opened: another file may have such a name."""
    name = parts(rel)[-1]
    if JUNK_NAME.match(name):
        return size <= 64 * SMALL
    if not JUNK_KIND.search(name) or size > SMALL:
        return False
    if name.lower().endswith('.tmp'):
        return True
    if not path:
        return size < 4096
    try:
        with open(path, 'rb') as f:
            head = f.read(4096).replace(b'\0', b'').lower()   # (some are in UTF-16)
        return not head or b'[internetshortcut' in head or b'<plist' in head or b'bplist' in head
    except OSError:
        return False


def above(d):
    """A folder (a tuple) and those it is in, without the top one."""
    return [d[:i] for i in range(len(d), 0, -1)]


def sort(files, system_of, home, inside=lambda k: None, whole=(), arcade=lambda rel: False, plain=lambda name: False):
    """files: {key: (path in the archive, size)}. Returns {key: PROGRAMS, PICTURES or NOTES} for what isn't a game; the rest stays.
    system_of: the extensions of games; home: the archive's outer folder; inside(key): the names in an archive, None when it isn't one or can't be read;
    whole: keys of a set; arcade(rel): an arcade set; plain(name): the folder's name is only a system's."""
    dirs, at = collections.defaultdict(list), {}
    for k, (rel, _) in files.items():
        q = parts(rel)
        at[k] = tuple(q[:-1]), q[-1]
        dirs[at[k][0]].append(k)

    def ext(name):
        return os.path.splitext(name)[1].lower()

    def a_game(name):
        e = ext(name)
        return name.lower().endswith('.p8.png') or e in system_of or bool(DISC.search(name) or OTHER_GAME.search(name))

    def guarded(name):
        """What an emulator's folder may not hold, or it stays where it is."""
        return a_game(name) or bool(SAVE.search(name) or PATCH.search(name) or BIOS.search(name))
    packed, kind_in = {}, {}
    for k, (rel, _) in files.items():
        if re.search(r'\.(zip|7z|rar|gz|tgz|tar|bz2|xz)$', rel, I):
            packed[k] = names = inside(k)
            base = [parts(n)[-1] for n in names or () if parts(n)]
            if not base or any(guarded(n) for n in base) or any(re.search(r'\.(zip|7z|rar)$', n, I) for n in base):
                kind_in[k] = ''
            elif any(PROGRAM.search(n) for n in base):
                kind_in[k] = PROGRAMS if any(PROGRAM.search(n) and KNOWN.search(n) for n in base) else ''
            else:
                kind_in[k] = PICTURES if all(PAPER.search(n) or PICTURE.search(n) or NOTE.search(n) for n in base) and any(PAPER.search(n) or PICTURE.search(n) for n in base) else ''
    top = lambda d: not d or len(d) == 1 and d[0].lower() == home.lower()
    if any(DISC.search(at[k][1]) for d in dirs if top(d) for k in dirs[d]) and not any(plain(x) for d in dirs for x in d):
        return {}   # (the archive of one disc game: its covers and notes are part of it)
    keep, guard, programs = set(), set(), set()   # folders: nothing below moves; something in or below is guarded; with a program in them
    for d, ks in dirs.items():
        names = [at[k][1] for k in ks]
        for i, x in enumerate(d):
            if STAY.match(x):
                keep.add(d[:i + 1])
        if any(PROGRAM.search(n) for n in names) and not top(d):
            programs.add(d)
        if not top(d) and not (d and plain(d[-1])) and (any(DISC.search(n) for n in names) or any(PATCH.search(n) for n in names)):
            keep.add(d)
        if any(guarded(at[k][1]) or k in packed and kind_in[k] != PROGRAMS or k in whole for k in ks):
            guard.update(above(d))
    for d in list(dirs):   # (a folder that stays for its name holds something that is guarded, for those above it)
        if any(x in keep for x in above(d)):
            guard.update(above(d))
    out = {}
    # emulators and programs: whole folders
    roots = set()
    for d in dirs:
        e = next((i for i, x in enumerate(d) if EMULATORS.match(x)), None)
        if e is not None:
            roots.add(d[:e + 1] if d[:e + 1] not in guard else d[:e + 2])
    for d in programs:
        if any(PROGRAM.search(at[k][1]) and not at[k][1].lower().endswith('.dll') and KNOWN.search(at[k][1]) for k in dirs[d]):
            roots.add(d)
    roots = {d for d in roots if not top(d) and d not in guard and not any(x in keep for x in above(d))}
    left = {d for d in programs if not any(x in roots for x in above(d))}   # (programs that stay: nothing below them goes)
    roots = {d for d in roots if not any(x in left for x in above(d))}
    for d, ks in dirs.items():
        if any(x in roots for x in above(d)):
            out.update((k, PROGRAMS) for k in ks)
    # the rest: one file at a time
    for d, ks in dirs.items():
        ways = above(d)
        if any(x in roots or x in keep or x in programs for x in ways):
            continue
        names = {k: at[k][1] for k in ks}
        odd = not top(d) and not plain(d[-1]) and any(not (a_game(n) or k in packed or PAPER.search(n) or PICTURE.search(n) or NOTE.search(n) or JUNK_NAME.match(n) or JUNK_KIND.search(n))
                                                      for k, n in names.items())
        if odd or not d and any(PROGRAM.search(n) for n in names.values()):
            continue   # (files of a kind we don't know lie with them: they may belong together)
        paper = any(MANUALS.match(x) for x in d)
        for k, n in names.items():
            if k in whole or OURS.match(n) or BIOS.search(n) or SAVE.search(n) or arcade(files[k][0]):
                continue
            if k in packed:
                if kind_in[k]:
                    out[k] = kind_in[k]
            elif PAPER.search(n) or PICTURE.search(n) or paper and NOTE.search(n):
                out[k] = PICTURES
            elif NOTE.search(n):
                out[k] = NOTES
    return out


def place(rel, kind, home):
    """Where it goes: the path it had, below its part of the folder."""
    q = parts(rel)
    while len(q) > 1 and q[0].lower() in (home.lower(), 'other'):
        q = q[1:]
    return os.path.join(FOLDER, kind, *q)


def sorted_before(rel, home):
    """The path of a file that is in the folder already, from there on; else ''."""
    q = parts(rel)
    q = q[1:] if q and q[0].lower() == home.lower() else q
    return os.path.join(FOLDER, *q[1:]) if len(q) > 2 and q[0].lower() == FOLDER.lower() else ''
