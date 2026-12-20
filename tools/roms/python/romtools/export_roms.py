"""export: copies the collection to a handheld's SD card, or a RetroArch / RetroPie / Batocera
folder, in the layout it expects (the Python port of Export-Roms.ps1).

  Onion  (Miyoo Mini, OnionOS): zipped ROMs to Roms/<system>, box art to Roms/<system>/Imgs,
         PlayStation as .chd (with chdman) or .cue/.bin folders
  Pocket (Analogue Pocket, openFPGA): unzipped ROMs to Assets/<core>/common, Mega Drive as plain .bin,
         PC Engine without copier headers (SuperGrafx as .sgx). The WonderSwan core also needs the BIOS
         files bw.rom and color.rom in Assets/wonderswan/common (you supply them).
Nintendo DS goes to Onion's Roms/NDS (DraStic), Atari Lynx to Roms/LYNX and TurboGrafx-CD to Roms/PCECD; neither device
runs PSP, PS2, Saturn, Dreamcast or (Onion) N64, and the Pocket no Lynx or TurboGrafx-CD.
  RetroArch: games to roms/<system> (named as RetroArch names its playlists), a ready playlist per system in
         playlists/ (no scan needed; the core is picked on first launch) and box art in
         thumbnails/<system>/Named_Boxarts. --retroarch-path: where RetroArch sees the destination, if not
         at the same path (e.g. /storage/emulated/0/RetroArch on Android).
  RetroPie, Batocera: games to roms/<system> in their folder names (nes, snes, megadrive, psx...); they
         find the games themselves.
  Disc games for RetroArch, RetroPie and Batocera (and PlayStation for Onion) are unpacked: .chd per disc
  when chdman is installed, else a folder per game; PS2/PSP .iso files as they are. Multi-disc games get
  an .m3u.
Files already on the card are skipped, so running it again only copies what is new. --plan shows the counts.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
import zipfile

from . import common as C
from . import picklists as P
from .common import say, warn
from .clean_roms import ext_of, leaf

# Playlist: RetroArch's name for the system (its playlists, thumbnails and our roms/<name> folder).
LAYOUT = [
    {'Name': 'NES', 'Source': 'NES', 'Onion': 'Roms/FC', 'Pocket': 'Assets/nes/common',
     'Playlist': 'Nintendo - Nintendo Entertainment System', 'RetroPie': 'nes', 'Batocera': 'nes'},
    {'Name': 'SNES', 'Source': 'SNES', 'Onion': 'Roms/SFC', 'Pocket': 'Assets/snes/common',
     'Playlist': 'Nintendo - Super Nintendo Entertainment System', 'RetroPie': 'snes', 'Batocera': 'snes'},
    {'Name': 'GB', 'Source': 'Game Boy', 'Onion': 'Roms/GB', 'Pocket': 'Assets/gb/common',
     'Playlist': 'Nintendo - Game Boy', 'RetroPie': 'gb', 'Batocera': 'gb'},
    {'Name': 'GBC', 'Source': 'Game Boy Color', 'Onion': 'Roms/GBC', 'Pocket': 'Assets/gbc/common',
     'Playlist': 'Nintendo - Game Boy Color', 'RetroPie': 'gbc', 'Batocera': 'gbc'},
    {'Name': 'GBA', 'Source': 'Game Boy Advance', 'Onion': 'Roms/GBA', 'Pocket': 'Assets/gba/common',
     'Playlist': 'Nintendo - Game Boy Advance', 'RetroPie': 'gba', 'Batocera': 'gba'},
    {'Name': 'MD', 'Source': 'Mega Drive', 'Onion': 'Roms/MD', 'Pocket': 'Assets/genesis/common',
     'Playlist': 'Sega - Mega Drive - Genesis', 'RetroPie': 'megadrive', 'Batocera': 'megadrive',
     'Filter': lambda n: not re.search(r'\(32X\)', n, re.I)},
    {'Name': '32X', 'Source': 'Mega Drive', 'Onion': 'Roms/THIRTYTWOX', 'Pocket': None,
     'Playlist': 'Sega - 32X', 'RetroPie': 'sega32x', 'Batocera': 'sega32x', 'Filter': lambda n: bool(re.search(r'\(32X\)', n, re.I))},
    {'Name': 'N64', 'Source': 'Nintendo 64', 'Onion': None, 'Pocket': None,
     'Playlist': 'Nintendo - Nintendo 64', 'RetroPie': 'n64', 'Batocera': 'n64'},
    {'Name': 'PCE', 'Source': 'TurboGrafx-16', 'Onion': 'Roms/PCE', 'Pocket': 'Assets/pce/common',
     'Playlist': 'NEC - PC Engine - TurboGrafx 16', 'RetroPie': 'pcengine', 'Batocera': 'pcengine',
     'Filter': lambda n: not re.search(r'\(SuperGrafx\)', n, re.I)},
    {'Name': 'SGX', 'Source': 'TurboGrafx-16', 'Onion': 'Roms/SGFX', 'Pocket': 'Assets/pce/common',
     'Playlist': 'NEC - PC Engine SuperGrafx', 'RetroPie': 'pcengine', 'Batocera': 'supergrafx',
     'Filter': lambda n: bool(re.search(r'\(SuperGrafx\)', n, re.I))},
    {'Name': 'WSC', 'Source': 'WonderSwan Color', 'Onion': 'Roms/WS', 'Pocket': 'Assets/wonderswan/common',
     'Playlist': 'Bandai - WonderSwan Color', 'RetroPie': 'wonderswancolor', 'Batocera': 'wswanc'},
    {'Name': 'NDS', 'Source': 'Nintendo DS', 'Onion': 'Roms/NDS', 'Pocket': None,
     'Playlist': 'Nintendo - Nintendo DS', 'RetroPie': 'nds', 'Batocera': 'nds'},
    {'Name': 'LYNX', 'Source': 'Atari Lynx', 'Onion': 'Roms/LYNX', 'Pocket': None,
     'Playlist': 'Atari - Lynx', 'RetroPie': 'atarilynx', 'Batocera': 'lynx'},
    {'Name': 'PS1', 'Source': 'PlayStation', 'Onion': 'Roms/PS', 'Pocket': None, 'Disc': True,
     'Playlist': 'Sony - PlayStation', 'RetroPie': 'psx', 'Batocera': 'psx'},
    {'Name': 'PS2', 'Source': 'PlayStation 2', 'Onion': None, 'Pocket': None, 'Disc': True,
     'Playlist': 'Sony - PlayStation 2', 'RetroPie': 'ps2', 'Batocera': 'ps2'},
    {'Name': 'PSP', 'Source': 'PlayStation Portable', 'Onion': None, 'Pocket': None, 'Disc': True,
     'Playlist': 'Sony - PlayStation Portable', 'RetroPie': 'psp', 'Batocera': 'psp'},
    {'Name': 'SAT', 'Source': 'Saturn', 'Onion': None, 'Pocket': None, 'Disc': True,
     'Playlist': 'Sega - Saturn', 'RetroPie': 'saturn', 'Batocera': 'saturn'},
    {'Name': 'DC', 'Source': 'Dreamcast', 'Onion': None, 'Pocket': None, 'Disc': True,
     'Playlist': 'Sega - Dreamcast', 'RetroPie': 'dreamcast', 'Batocera': 'dreamcast'},    {'Name': 'PCECD', 'Source': 'TurboGrafx-CD', 'Onion': 'Roms/PCECD', 'Pocket': None, 'Disc': True,
     'Playlist': 'NEC - PC Engine CD - TurboGrafx-CD', 'RetroPie': 'pcengine', 'Batocera': 'pcenginecd'},

]
DEVICES = ['Onion', 'Pocket', 'RetroArch', 'RetroPie', 'Batocera']
ROM_EXT = re.compile(r'\.(nes|fds|sfc|smc|gb|gbc|gba|bin|md|smd|gen|32x|z64|v64|n64|pce|sgx|ws|wsc|nds|lnx|lyx)$', re.I)


def sega_at(b, at):
    return len(b) >= at + 4 and b[at:at + 4] == b'SEGA'


def from_smd(d):
    """.smd copier dump -> plain ROM: drop the 512-byte header, un-interleave each 16 KB block."""
    n = (len(d) - 512) // 16384
    if 0 < d[0] < n:
        n = d[0]   # the header's block count; anything after it is junk
    o = bytearray(n * 16384)
    for b in range(n):
        src, dst = 512 + b * 16384, b * 16384
        o[dst:dst + 16384:2] = d[src + 8192:src + 16384]
        o[dst + 1:dst + 16384:2] = d[src:src + 8192]
    return bytes(o)


def plain_md(b, ext):
    """A Mega Drive ROM as a plain .bin: un-interleave .smd copier dumps, drop copier headers."""
    if sega_at(b, 0x100) or sega_at(b, 0x101):
        return b
    if len(b) > 16896 and (ext == '.smd' or (b[8] == 0xAA and b[9] == 0xBB)):
        return from_smd(b)
    if len(b) % 16384 == 512:
        o = from_smd(b)
        if sega_at(o, 0x100):
            return o
        if sega_at(b, 0x300):
            return b[512:]
    return b


def device_name(s):
    """A --device value, any case, as its canonical name."""
    for d in DEVICES:
        if d.lower() == str(s).lower():
            return d
    raise argparse.ArgumentTypeError(f"use one of: {', '.join(DEVICES)}")


def target_of(s, device):
    """A system's folder on the destination for a device (/-separated), or None when it has none."""
    if device == 'RetroArch':
        return 'roms/' + s['Playlist']
    if device in ('RetroPie', 'Batocera'):
        return 'roms/' + s[device]
    return s[device]


def art_label(name):
    """RetroArch's thumbnail file name for a playlist label: these characters become _."""
    return re.sub(r'[&*/:`<>?\\|"]', '_', name)


def disc_plan(f, out_dir, chdman):
    """How a curated disc game (one zip) is unpacked: (load file, mode). mode: chd | iso | folder."""
    game = os.path.splitext(leaf(f))[0]
    with zipfile.ZipFile(f) as z:
        names = [leaf(n) for n in z.namelist() if not n.endswith('/')]
    desc = [n for n in names if re.search(r'\.(cue|gdi)$', n, re.I)]
    isos = [n for n in names if re.search(r'\.iso$', n, re.I)]
    m3u = [n for n in names if n.lower().endswith('.m3u')]
    if desc and chdman:
        load = game + '.m3u' if len(desc) > 1 else os.path.splitext(desc[0])[0] + '.chd'
        return os.path.join(out_dir, load), 'chd'
    if isos and not desc and len(isos) == 1:
        return os.path.join(out_dir, isos[0]), 'iso'
    first = (m3u or desc or isos or names or [game])[0]
    return os.path.join(out_dir, game, first), 'folder'


def unpack_disc(j, chdman):
    """Unpacks one curated disc game (a zip) to its place: .chd per disc, the .iso, or a folder of its files."""
    out_dir = j['Out']
    tmp = os.path.join(tempfile.gettempdir(), 'export-disc-' + uuid.uuid4().hex)
    try:
        with zipfile.ZipFile(j['From']) as z:
            z.extractall(tmp)
        files = sorted((os.path.join(r, f) for r, _, fs in os.walk(tmp) for f in fs), key=lambda p: leaf(p).upper())
        C.mkdir(out_dir)
        if j['Mode'] == 'chd':
            desc = [p for p in files if re.search(r'\.(cue|gdi)$', p, re.I)]
            made = []
            for d in desc:
                chd = os.path.join(out_dir, os.path.splitext(leaf(d))[0] + '.chd')
                if subprocess.run([chdman, 'createcd', '-i', d, '-o', chd, '-f'], capture_output=True).returncode:
                    raise RuntimeError(f'chdman could not convert {leaf(d)}')
                made.append(leaf(chd))
            if len(made) > 1:
                with open(j['To'], 'w', encoding='utf-8', newline='\n') as f:
                    f.write('\n'.join(made) + '\n')
        elif j['Mode'] == 'iso':
            iso = next(p for p in files if p.lower().endswith('.iso'))
            shutil.copyfile(iso, j['To'] + '.part')
            os.replace(j['To'] + '.part', j['To'])
        else:
            game_dir = os.path.dirname(j['To'])
            C.mkdir(game_dir)
            for p in files:
                shutil.copyfile(p, os.path.join(game_dir, leaf(p)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def ra_path(root, rel):
    """A path as RetroArch will see it: root (the destination, or --retroarch-path) joined with rel."""
    if root.startswith('/'):
        return root.rstrip('/') + '/' + rel.replace('\\', '/')
    return root.rstrip('\\/') + '\\' + rel.replace('/', '\\')


def write_playlist(path, name, items, ours):
    """Writes a RetroArch playlist (JSON): our games, plus any entries already there that are not under ours."""
    keep = []
    if os.path.exists(path):
        try:
            with open(path, encoding='utf-8') as f:
                old = json.load(f)
            keep = [i for i in old.get('items', []) if not str(i.get('path', '')).lower().startswith(ours.lower())]
        except (OSError, ValueError):
            shutil.copyfile(path, path + '.old')
            warn(f'  {leaf(path)} could not be read as a playlist; saved as {leaf(path)}.old and replaced')
    data = {'version': '1.5', 'default_core_path': '', 'default_core_name': '', 'label_display_mode': 0,
            'right_thumbnail_mode': 0, 'left_thumbnail_mode': 0, 'sort_mode': 0,
            'items': keep + [{'path': p, 'label': label, 'core_path': 'DETECT', 'core_name': 'DETECT',
                              'crc32': 'DETECT', 'db_name': name + '.lpl'} for p, label in items]}
    C.mkdir(os.path.dirname(path))
    with open(path + '.part', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(path + '.part', path)


def add_parser(sub):
    p = sub.add_parser('export', help="Copy the collection to a handheld's SD card, or for RetroArch, RetroPie or Batocera.",
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--destination', required=True, help="The SD card (drive or folder); for RetroArch, its folder (where playlists/ is).")
    p.add_argument('--device', required=True, type=device_name, help='Onion, Pocket, RetroArch, RetroPie or Batocera.')
    p.add_argument('--retroarch-path', help='RetroArch: where it will see --destination, if not at the same path (paths in the playlists).')
    p.add_argument('--source', help='The collection (default: the usual one).')
    p.add_argument('--only', action='append', default=[], help='Systems: ' + ' '.join(l['Name'] for l in LAYOUT) + ' (MD = Mega Drive / Genesis)')
    p.add_argument('--no-hacks', action='store_true', help='Leave out hacks.')
    p.add_argument('--all-games', action='store_true', help="Copy every game, also where a system's _export picks.csv (the games you picked "
                   'in the window) leaves some out.')
    p.add_argument('--no-art', action='store_true', help='Leave out box art (Onion, RetroArch).')
    p.add_argument('--force', action='store_true', help='Copy everything again, even files already there.')
    p.add_argument('--plan', action='store_true', help='Only show what would be copied.')
    p.set_defaults(func=run)
    return p


def run(a):
    source = a.source or C.CURATED_ROOT
    layout = LAYOUT
    only = C.split_list(a.only)
    if only:
        names = [l['Name'] for l in LAYOUT]
        for o in only:
            if o.upper() not in names:
                raise SystemExit(f"--only: unknown system '{o}'. Use: {', '.join(names)}")
        layout = [l for l in LAYOUT if l['Name'] in [o.upper() for o in only]]
    if not os.path.isdir(source):
        raise SystemExit(f'Source not found: {source}')
    if not os.path.isdir(a.destination):
        raise SystemExit(f'Destination not found: {a.destination} (is the card attached?)')
    dest = os.path.abspath(a.destination)
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    chdman = shutil.which('chdman') or next((p for p in (os.path.join(here, 'bin', 'chdman.exe'), os.path.join(here, 'bin', 'chdman')) if os.path.exists(p)), None)

    # One job per file: Kind = copy | unzip | disc | art; From; To; Size (estimate)
    jobs = []
    for s in layout:
        target = target_of(s, a.device)
        src_dir = os.path.join(source, s['Source'])
        if not target:
            say(f"  {s['Name']}: skipped, {a.device} has no folder for it")
            continue
        if not os.path.isdir(src_dir):
            say(f"  {s['Name']}: no {src_dir}")
            continue
        out_dir = os.path.join(dest, *target.split('/'))
        files = []
        for r, dirs, fs in os.walk(src_dir):
            rel_dir = os.path.relpath(r, src_dir)
            top = rel_dir.split(os.sep)[0]
            if top == 'Cover Art' or (a.no_hacks and top == 'Hacks'):
                dirs[:] = []
                continue
            dirs.sort(key=str.upper)
            files += [os.path.join(r, f) for f in sorted(fs, key=str.upper) if not f.startswith('_')]
        if s.get('Filter'):
            files = [f for f in files if s['Filter'](leaf(f))]
        picks = None if a.all_games else P.read_picks(src_dir)
        if picks is not None:
            before = len(files)
            files = [f for f in files if P.picked(picks, os.path.relpath(f, src_dir))]
            say(f"  {s['Name']}: {len(files)} of {before} games picked ({P.PICKS_FILE}; --all-games ignores it)")
        for f in files:
            rel = os.path.relpath(f, src_dir)
            size = os.path.getsize(f)
            if s.get('Disc') and f.lower().endswith('.zip'):
                try:
                    to, mode = disc_plan(f, os.path.join(out_dir, os.path.dirname(rel)), chdman)
                except (OSError, zipfile.BadZipFile) as e:
                    warn(f'{f}: {e}')
                    continue
                jobs.append({'System': s['Name'], 'Kind': 'disc', 'From': f, 'To': to, 'Out': os.path.join(out_dir, os.path.dirname(rel)),
                             'Mode': mode, 'Size': size * 3})
            elif a.device == 'Pocket':
                # name decided when unzipping; estimate size as twice the zip
                jobs.append({'System': s['Name'], 'Kind': 'unzip', 'From': f, 'To': os.path.join(out_dir, os.path.splitext(rel)[0]), 'Size': size * 2})
            else:
                jobs.append({'System': s['Name'], 'Kind': 'copy', 'From': f, 'To': os.path.join(out_dir, rel), 'Size': size})
            # Onion shows Roms/<system>/Imgs/<game>.png; RetroArch thumbnails/<playlist>/Named_Boxarts/<label>.png
            if a.device in ('Onion', 'RetroArch') and not a.no_art:
                pic = os.path.join(src_dir, 'Cover Art', os.path.splitext(rel)[0] + '.png')
                if os.path.exists(pic):
                    to = (os.path.join(out_dir, 'Imgs', leaf(pic)) if a.device == 'Onion' else
                          os.path.join(dest, 'thumbnails', s['Playlist'], 'Named_Boxarts', art_label(os.path.splitext(leaf(f))[0]) + '.png'))
                    jobs.append({'System': s['Name'], 'Kind': 'art', 'From': pic, 'To': to, 'Size': os.path.getsize(pic)})

    # Already there? (for unzipped Pocket ROMs, any file with that name and a ROM extension)
    listed = {}

    def done(j):
        if a.force:
            return False
        if j['Kind'] == 'unzip':
            d = os.path.dirname(j['To'])
            if d not in listed:
                listed[d] = {os.path.splitext(n)[0].lower() for n in os.listdir(d) if ROM_EXT.search(n)} if os.path.isdir(d) else set()
            return leaf(j['To']).lower() in listed[d]
        if j['Kind'] == 'disc':
            return os.path.exists(j['To'])
        return os.path.exists(j['To']) and os.path.getsize(j['To']) == os.path.getsize(j['From'])

    todo = [j for j in jobs if not done(j)]
    need = sum(j['Size'] for j in todo)
    free = shutil.disk_usage(dest).free
    say(f'\n{a.device} layout on {dest} (from {source})')
    for s in layout:
        g = [j for j in jobs if j['System'] == s['Name']]
        if not g:
            continue
        new = sum(1 for j in todo if j['System'] == s['Name'])
        games = sum(1 for j in g if j['Kind'] != 'art')
        art = sum(1 for j in g if j['Kind'] == 'art')
        pics = f', {art} pictures' if art else ''
        say(f"  {s['Name']:<5} {games:>5} games{pics}  -> {os.path.join(dest, *target_of(s, a.device).split('/'))}   to copy: {new}")
    say(f'  needs about {need / 2**30:,.1f} GB; {free / 2**30:,.1f} GB free')
    if any(j['Kind'] == 'disc' and j['Mode'] == 'folder' for j in jobs) and not chdman:
        say('  Disc games: chdman not found, so they are unpacked as a folder per game. For .chd, install chdman (mame-tools) or put it in tools/roms/bin.')
    if a.device == 'RetroArch':
        say(f"  playlists: {os.path.join(dest, 'playlists')}, games listed as {ra_path(a.retroarch_path or dest, 'roms/...')}")
    if a.plan:
        say('  --plan: nothing copied.')
        return 0
    if need > free:
        raise SystemExit(f'Not enough space on {dest}: needs about {need / 2**30:,.1f} GB, {free / 2**30:,.1f} GB free. Use --only to copy fewer systems.')

    ok = failed = 0
    for i, j in enumerate(todo, 1):
        if i % 200 == 0:
            say(f'  {i} of {len(todo)}...')
        try:
            C.mkdir(os.path.dirname(j['To']))
            if j['Kind'] in ('copy', 'art'):
                shutil.copyfile(j['From'], j['To'])
            elif j['Kind'] == 'unzip':
                if not j['From'].lower().endswith('.zip'):
                    shutil.copyfile(j['From'], j['To'] + ext_of(j['From']).lower())
                else:
                    with zipfile.ZipFile(j['From']) as z:
                        roms = sorted([e for e in z.infolist() if ROM_EXT.search(leaf(e.filename))], key=lambda e: -e.file_size)
                        if not roms:
                            raise RuntimeError('no ROM inside')
                        data = z.read(roms[0])
                        ext = ext_of(roms[0].filename).lower()
                    if j['System'] == 'MD':
                        data, ext = plain_md(data, ext), '.bin'
                    if j['System'] in ('PCE', 'SGX'):
                        # no copier header; SuperGrafx games must be .sgx for the core to run them as such
                        if len(data) % 8192 == 512:
                            data = data[512:]
                        ext = '.sgx' if j['System'] == 'SGX' else '.pce'
                    # written under a temporary name first, so an interrupted run leaves no half file
                    part = j['To'] + ext + '.part'
                    with open(part, 'wb') as f:
                        f.write(data)
                    os.replace(part, j['To'] + ext)
            elif j['Kind'] == 'disc':
                unpack_disc(j, chdman)
            ok += 1
        except Exception as e:
            failed += 1
            warn(f"{j['From']}: {e}")
    say(f'  copied {ok}, failed {failed}, already there {len(jobs) - len(todo)}')
    if a.device == 'RetroArch':
        # one playlist per system: every game that is now on the destination
        root = a.retroarch_path or dest
        for s in layout:
            items = [(ra_path(root, os.path.relpath(j['To'], dest)), os.path.splitext(leaf(j['From']))[0])
                     for j in jobs if j['System'] == s['Name'] and j['Kind'] != 'art' and os.path.exists(j['To'])]
            if items:
                write_playlist(os.path.join(dest, 'playlists', s['Playlist'] + '.lpl'), s['Playlist'], sorted(items, key=lambda i: i[1].upper()),
                               ra_path(root, 'roms/' + s['Playlist']))
                say(f"  playlist: {s['Playlist']}.lpl ({len(items)} games)")
    return 1 if failed else 0
