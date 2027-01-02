"""The usual names of a system's folder, on a server or handheld that isn't laid out like a collection: gb is the Game Boy, sfc the Super Nintendo.

A pull looks for the collection's own folders first ("Game Boy"). A system that has none there is looked for under every name that the
handhelds, front ends and game sets these tools know have for it, in any case, in the folder of that server or in a "roms" folder there.
Several folders can be one system (megadrive and sega32x, nes and fds). A name that can mean more than one system isn't used.

Such a folder holds more than games, and nothing says what its files are. So only files that can be games count, arcade sets stay where
they are (nothing here could tell a good one from a bad one), and a game the databases don't know is only fetched when you pick it."""
import functools
import os
import re
import subprocess

from . import common as C
from .common import I, say

# names that say too little: a maker, or a word with other meanings
VAGUE = set('nintendo sega sony atari nec snk bandai commodore coleco mattel fairchild microsoft panasonic gce poke pm sg cv opera vice ports homebrew'.split()) - {'coleco'}
ONION = {'POKE': 'Pokemon Mini', 'ATARI': 'Atari 2600', 'FAIRCHILD': 'Channel F', 'PANASONIC': '3DO', 'COMMODORE': 'Commodore 64'}   # (OnionOS's own, beside its FC and SFC)
DISCS = re.compile(r'\.(chd|cue|ccd|iso|m3u)$', I)
HOLDERS = re.compile(r'^(roms?|games?)$', I)   # a folder that holds the systems' folders
ARCADE = 'Arcade'
# folders inside a system's that hold no games
ASIDE = re.compile(r'^(images?|imgs?|media|videos?|manuals?|music|snaps?|screenshots?|thumbnails|box(art|2dfront)|covers?|cover art|saves?|states?|savestates|bios|cheats?|themes?|downloaded_\w+|gamelists?)$', I)


@functools.lru_cache(maxsize=1)
def table():
    """{a folder's name in small letters and digits: the system folder of the collection}"""
    from . import export_roms as E
    means = {}

    def add(name, folder):
        k = E.key_of(name)
        if k and k not in VAGUE:
            means.setdefault(k, set()).add(folder)
    for s in E.LAYOUT:
        folder = re.split(r'[\\/]', s['Source'])[0]
        for d in E.DEVICES + ['Playlist']:
            v = s.get(d)
            if v and d != 'Pocket':
                add(v.split('/')[-1], folder)
            elif v:
                add(v.split('/')[1], folder)   # (Assets/gb/common)
        for n in E.ALIASES.get(s['Name'], []) + [s['Name']] + (E.MUOS[s['Name']][2].split() if s['Name'] in E.MUOS else []):
            add(n, folder)
    for types in E.BY_TYPE.values():
        for name, kinds in types.items():
            folder = next(re.split(r'[\\/]', s['Source'])[0] for s in E.LAYOUT if s['Name'] == name)
            for v in kinds.values():
                add(v.split('/')[-1], folder)
    for _, folder, names in C.ACQUIRED_NAMES:
        for n in names.split() + [folder]:
            add(n, folder)
    return {k: next(iter(v)) for k, v in means.items() if len(v) == 1}


def system(name, beside=()):
    """The system folder a folder's name stands for, or ''. beside: the folders next to it."""
    from .export_roms import key_of
    if name in ONION and {'FC', 'SFC'} <= set(beside):
        return ONION[name]
    if key_of(name) == 'segapico':   # (Sega's console for children, not PICO-8)
        return ''
    return table().get(key_of(name)) or ('' if key_of(name) in VAGUE else C.acquired_system(name))


def find(rclone, r, env, names):
    """{the folder's path on the server: the system folder it stands for}, and [the arcade folders there], for the systems of names that
    have no folder of their own name there."""
    from . import remote as RM

    def dirs(sub=''):
        res = subprocess.run([rclone, 'lsf', RM.remote_path(r, sub), '--max-depth', '1', '--dirs-only'] + RM.NO_CONFIG, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        return [d.rstrip('/') for d in res.stdout.splitlines() if d.strip('/ ')] if not res.returncode else []   # (what is wrong is said by the listing after this)
    top = dirs()
    own = {d for d in top if d in names}
    some = [(d, top) for d in top if d not in own]
    for holder in [d for d in top if HOLDERS.match(d)]:
        inside = dirs(holder)
        some += [(f'{holder}/{d}', inside) for d in inside]
    found, arcade = {}, []
    for path, beside in some:
        what = system(path.split('/')[-1], beside)
        if what == ARCADE:
            arcade += [path] if ARCADE in names and ARCADE not in own else []
        elif what in names and what not in own:
            found[path] = what
    return found, arcade


def tell(found, arcade):
    by = {}
    for path, folder in found.items():
        by.setdefault(folder, []).append(path.split('/')[-1])
    say('  By the names of its folders: ' + ', '.join(f"{' and '.join(by[f])} = {f}" for f in sorted(by, key=C.system_rank))) if by else None
    if arcade:
        say(f"  Not looked at: {', '.join(p.split('/')[-1] for p in arcade)}. Arcade games only come from a folder laid out like your collection.")


def is_game(rel):
    """Whether a file in such a folder can be a game."""
    *folders, name = rel.split('/')
    return bool(C._GAME_FILES.match(C.game_ext(name))) and not name.startswith('._') and not any(ASIDE.match(d) for d in folders)


def titles(folder):
    """{a title's key: the system folders it is a game of}; {} for a system that has no such database, of the systems whose folders get mixed up (Game Boy and Color share many), else of this one."""
    from .clean_roms import SYSTEMS
    pair = ('Game Boy', 'Game Boy Color')
    out = {}
    for s in SYSTEMS:
        if s['Folder'] == folder or folder in pair and s['Folder'] in pair:
            for d in s['Dats'][:1] if folder in pair else s['Dats']:   # (the first one is its own)
                try:
                    games = C.read_dat_games(d)
                except RuntimeError:
                    continue
                for g in games:
                    for t in re.sub(r'\s*\(.*$', '', g['Name']).split(' ~ '):
                        out.setdefault(C.to_key(t), set()).add(s['Folder'])
    return out


def sort_out(folder, title, known, name=''):
    """(the system folder this game belongs to, whether the databases know its title). name: its file"""
    if folder == 'TurboGrafx-16' and DISCS.search(name):   # (RetroPie has the CD games in the same folder)
        return 'TurboGrafx-CD', True
    of = known.get(C.to_key(title))
    return (folder if folder in of else next(iter(of)), True) if of else (folder, not known)
