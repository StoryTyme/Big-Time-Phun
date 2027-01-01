"""wipe: deletes the curated folders these tools made, to start again.

Deletes only what the tools wrote: the games listed in each folder's '_cleanup report.csv' (and the
ROM hacks add-hacks patched in, listed in its '_hacks.csv'), their cover art and .m3u files, and the
tools' own lists and reports. Anything else you put in a folder
is left, and so is the folder then. Asks you to type YES unless --force; --plan only shows the count.
"""

import argparse
import os
import re
import shutil

from . import common as C
from . import rewind as RW
from .common import say

FOLDERS = {'NES': 'NES', 'SNES': 'SNES', 'GB': 'Game Boy', 'GBC': 'Game Boy Color', 'GBA': 'Game Boy Advance', 'MD': 'Mega Drive',
           'N64': 'Nintendo 64', 'PCE': 'TurboGrafx-16', 'WSC': 'WonderSwan Color', 'NDS': 'Nintendo DS', '3DS': 'Nintendo 3DS', 'LYNX': 'Atari Lynx', 'A2600': 'Atari 2600', 'A5200': 'Atari 5200',
           'GG': 'Game Gear', 'SMS': 'Master System', 'SG1000': 'SG-1000', 'A7800': 'Atari 7800', 'COLECO': 'ColecoVision', 'INTV': 'Intellivision', 'VECTREX': 'Vectrex', 'CHANF': 'Channel F', 'POKEMINI': 'Pokemon Mini', 'C64': 'Commodore 64', 'MSX': 'MSX', 'JAGUAR': 'Atari Jaguar', 'AMIGA': 'Amiga', 'PICO8': 'PICO-8', 'TIC80': 'TIC-80', 'VB': 'Virtual Boy', 'NGP': 'Neo Geo Pocket',
           'PS1': 'PlayStation', 'PS2': 'PlayStation 2', 'PSP': 'PlayStation Portable', 'SAT': 'Saturn', 'DC': 'Dreamcast', 'PCECD': 'TurboGrafx-CD', 'SCD': 'Sega CD', '3DO': '3DO', 'NGCD': 'Neo Geo CD', 'GC': 'GameCube',
           'ARCADE': 'Arcade'}
OUR_FILES = ['_cleanup report.csv', '_missing games.csv', '_missing games (skipped).csv', '_missing games history.csv', '_acquired games.csv', '_export picks.csv', '_export always.csv',
             '_hacks.csv']


def hacks_in(folder):
    p = os.path.join(folder, '_hacks.csv')
    return [r['File'] for r in C.read_csv(p) if r.get('File')] if os.path.exists(p) else []


def add_parser(sub):
    p = sub.add_parser('wipe', help='Delete the curated folders these tools made (asks first).', description=__doc__,
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--target', help='The collection folder (default: the usual one).')
    p.add_argument('--only', action='append', default=[], help='Systems to wipe (default all): ' + ' '.join(FOLDERS) + ' (MD = Mega Drive / Genesis)')
    p.add_argument('--plan', action='store_true', help='Only show what would be deleted.')
    p.add_argument('--force', action='store_true', help="Don't ask; delete.")
    p.add_argument('--no-rewind', action='store_true', help='Really delete the files, to free their space. Otherwise they are moved aside, and romtools rewind puts them back.')
    p.add_argument('--workspaces', action='store_true', help='Also remove the _rom-workspace folders sort-sources made (links to your files).')
    p.set_defaults(func=run)
    return p


def run(a):
    target = C.require_target(a.target)
    only = [x.upper() for x in C.split_list(a.only)]
    for o in only:
        if o not in FOLDERS:
            raise SystemExit(f"--only: unknown system '{o}'. Use: {', '.join(FOLDERS)}")
    if not os.path.isdir(target):
        say(f'Nothing to wipe: {target} does not exist.')
        return 0
    delete, seen, systems = [], set(), []

    def add(path):
        if os.path.isfile(path) and os.path.normcase(path) not in seen:
            seen.add(os.path.normcase(path))
            delete.append(path)

    for name in sorted(os.listdir(target), key=C.system_rank):
        d = os.path.join(target, name)
        report = os.path.join(d, '_cleanup report.csv')
        if not os.path.isdir(d) or not os.path.exists(report):
            continue
        sys_ = next((k for k, v in FOLDERS.items() if v.lower() == name.lower()), None)
        if only and sys_ not in only:
            continue
        systems.append(d)
        root = d + os.sep
        for r in C.read_csv(report):
            out = r.get('Output') or ''
            if not r.get('Action', '').startswith('kept') or not out:
                continue
            # the report may hold paths from before the folder was moved: use the part inside the system folder
            if out.lower().startswith(root.lower()):
                rel = out[len(root):]
            else:
                parts = re.split(r'[\\/]', out)
                low = [x.lower() for x in parts]
                at = len(low) - 1 - low[::-1].index(name.lower()) if name.lower() in low else -1
                if 0 <= at < len(parts) - 1:
                    rel = os.path.join(*parts[at + 1:])   # e.g. Arcade/FBNeo/sf2.zip
                else:
                    rel = os.path.join('Hacks', parts[-1]) if len(parts) > 1 and parts[-2] == 'Hacks' else parts[-1]
            add(os.path.join(d, rel))
            base = os.path.splitext(os.path.basename(rel))[0]
            sub = os.path.dirname(rel)
            if name.lower() == 'arcade' and rel.lower().endswith('.zip') and os.path.isdir(os.path.join(d, rel[:-4])):   # (a Naomi game's disc)
                for f in os.listdir(os.path.join(d, rel[:-4])):
                    if f.lower().endswith('.chd'):
                        add(os.path.join(d, rel[:-4], f))
            for n in dict.fromkeys([base, re.sub(r'\s*\(Disc \d+\)', '', base)]):
                add(os.path.join(d, 'Cover Art', sub, n + '.png'))
                add(os.path.join(d, n + '.m3u'))
                add(os.path.join(d, sub, 'Cover Art', n + '.png'))   # the arcade's: Arcade/<emulator>/Cover Art
        # the ROM hacks add-hacks patched into the folder (listed in its _hacks.csv), and their cover art
        for f in hacks_in(d):
            if '/' in f:   # an MSU-1 hack's own folder: the game and its audio
                top = os.path.join(d, f.split('/')[0])
                for r, _, fs in os.walk(top):
                    for x in fs:
                        add(os.path.join(r, x))
            add(os.path.join(d, f))
            add(os.path.join(d, 'Cover Art', os.path.splitext(f)[0] + '.png'))
        for f in OUR_FILES + [f for f in os.listdir(d) if re.match(r'_export (picks|always) \(.+\)\.csv$', f, re.I)]:   # each device's picks too
            add(os.path.join(d, f))
        add(os.path.join(d, 'Cover Art', '_cover art report.csv'))
        for sub in C.ARCADE_PARTS.values():
            add(os.path.join(d, sub, 'Cover Art', '_cover art report.csv'))

    ws_dirs = []
    if a.workspaces:
        for _, where in C.source_list():
            m = re.match(r'^(.*[\\/]_rom-workspace)[\\/]', where)
            if m and os.path.isdir(m.group(1)) and m.group(1) not in ws_dirs:
                ws_dirs.append(m.group(1))
    if not systems and not ws_dirs:
        among = f" among {', '.join(only)}" if only else ''
        say(f'Nothing to wipe in {target} (no system folders made by these tools{among}).')
        return 0
    size = sum(os.path.getsize(f) for f in delete)
    say(f'Wipe of {target}')
    for d in systems:
        n = sum(1 for f in delete if f.lower().startswith((d + os.sep).lower()))
        other = [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs if os.path.normcase(os.path.join(r, f)) not in seen]
        left = f'; {len(other)} other files will be left' if other else ''
        say(f'  {os.path.basename(d):<18} {n:>6} files to delete{left}')
    say(f'  {size / 1048576:,.1f} MB in all')
    for w in ws_dirs:
        say(f'  Workspace (links to your files): {w}')
    if a.plan:
        say('\nPreview only: nothing was deleted.')
        return 0
    if not a.force:
        try:
            answer = input('Type YES to delete these files: ')
        except EOFError:
            answer = ''
        if answer != 'YES':
            say('Nothing was deleted.')
            return 0
    for f in delete:
        (os.remove if a.no_rewind else RW.remove)(f)
    for d in systems:
        # empty folders, deepest first
        subs = sorted((os.path.join(r, s) for r, ss, _ in os.walk(d) for s in ss), key=len, reverse=True)
        for s in subs:
            if not os.listdir(s):
                os.rmdir(s)
        if not os.listdir(d):
            os.rmdir(d)
        else:
            say(f'  {os.path.basename(d)} kept: it holds files these tools did not make:')
            shown = [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs][:10]
            for f in shown:
                say(f'    {f}')
    for w in ws_dirs:
        shutil.rmtree(w)
        say(f'  Removed workspace {w}')
    if ws_dirs:
        C.write_source_list([(s, w) for s, w in C.source_list() if not any(C.under(w, x) for x in ws_dirs)])
    say(f'Deleted {len(delete)} files.' if a.no_rewind else f'{len(delete)} files are gone from the collection. They are kept in {RW.home(target)}, so they take their space until you clear it (romtools rewind --clear).')
    return 0
