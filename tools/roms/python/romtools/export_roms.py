"""export: copies the collection to a handheld's SD card in the layout its firmware expects
(the Python port of Export-Roms.ps1).

  Onion  (Miyoo Mini, OnionOS): zipped ROMs to Roms/<system>, box art to Roms/<system>/Imgs,
         PlayStation as .chd (with chdman) or .cue/.bin folders
  Pocket (Analogue Pocket, openFPGA): unzipped ROMs to Assets/<core>/common, Mega Drive as plain .bin,
         PC Engine without copier headers (SuperGrafx as .sgx). The WonderSwan core also needs the BIOS
         files bw.rom and color.rom in Assets/wonderswan/common (you supply them).
Nintendo DS goes to Onion's Roms/NDS (DraStic); neither device runs PSP, PS2, Dreamcast or (Onion) N64.
Files already on the card are skipped, so running it again only copies what is new. --plan shows the counts.
"""

import argparse
import os
import re
import shutil
import subprocess
import tempfile
import uuid
import zipfile

from . import common as C
from .common import say, warn
from .clean_roms import ext_of, leaf

LAYOUT = [
    {'Name': 'NES', 'Source': 'NES', 'Onion': 'Roms/FC', 'Pocket': 'Assets/nes/common'},
    {'Name': 'SNES', 'Source': 'SNES', 'Onion': 'Roms/SFC', 'Pocket': 'Assets/snes/common'},
    {'Name': 'GB', 'Source': 'Game Boy', 'Onion': 'Roms/GB', 'Pocket': 'Assets/gb/common'},
    {'Name': 'GBC', 'Source': 'Game Boy Color', 'Onion': 'Roms/GBC', 'Pocket': 'Assets/gbc/common'},
    {'Name': 'GBA', 'Source': 'Game Boy Advance', 'Onion': 'Roms/GBA', 'Pocket': 'Assets/gba/common'},
    {'Name': 'MD', 'Source': 'Mega Drive', 'Onion': 'Roms/MD', 'Pocket': 'Assets/genesis/common', 'Filter': lambda n: not re.search(r'\(32X\)', n, re.I)},
    {'Name': '32X', 'Source': 'Mega Drive', 'Onion': 'Roms/THIRTYTWOX', 'Pocket': None, 'Filter': lambda n: bool(re.search(r'\(32X\)', n, re.I))},
    {'Name': 'N64', 'Source': 'Nintendo 64', 'Onion': None, 'Pocket': None},
    {'Name': 'PCE', 'Source': 'TurboGrafx-16', 'Onion': 'Roms/PCE', 'Pocket': 'Assets/pce/common', 'Filter': lambda n: not re.search(r'\(SuperGrafx\)', n, re.I)},
    {'Name': 'SGX', 'Source': 'TurboGrafx-16', 'Onion': 'Roms/SGFX', 'Pocket': 'Assets/pce/common', 'Filter': lambda n: bool(re.search(r'\(SuperGrafx\)', n, re.I))},
    {'Name': 'WSC', 'Source': 'WonderSwan Color', 'Onion': 'Roms/WS', 'Pocket': 'Assets/wonderswan/common'},
    {'Name': 'NDS', 'Source': 'Nintendo DS', 'Onion': 'Roms/NDS', 'Pocket': None},
    {'Name': 'PS1', 'Source': 'PlayStation', 'Onion': 'Roms/PS', 'Pocket': None},
    {'Name': 'PS2', 'Source': 'PlayStation 2', 'Onion': None, 'Pocket': None},
    {'Name': 'PSP', 'Source': 'PlayStation Portable', 'Onion': None, 'Pocket': None},
    {'Name': 'DC', 'Source': 'Dreamcast', 'Onion': None, 'Pocket': None},
]
ROM_EXT = re.compile(r'\.(nes|fds|sfc|smc|gb|gbc|gba|bin|md|smd|gen|32x|z64|v64|n64|pce|sgx|ws|wsc|nds)$', re.I)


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


def add_parser(sub):
    p = sub.add_parser('export', help="Copy the collection to a handheld's SD card (Onion or Pocket).",
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--destination', required=True, help='The SD card (drive or folder).')
    p.add_argument('--device', required=True, type=lambda s: s.capitalize(), choices=['Onion', 'Pocket'])
    p.add_argument('--source', help='The collection (default: the usual one).')
    p.add_argument('--only', action='append', default=[], help='Systems: ' + ' '.join(l['Name'] for l in LAYOUT) + ' (MD = Mega Drive / Genesis)')
    p.add_argument('--no-hacks', action='store_true', help='Leave out hacks.')
    p.add_argument('--no-art', action='store_true', help='Leave out box art (Onion).')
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

    # One job per file: Kind = copy | unzip | ps1 | art; From; To; Size (estimate)
    jobs = []
    for s in layout:
        target = s[a.device]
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
        for f in files:
            rel = os.path.relpath(f, src_dir)
            size = os.path.getsize(f)
            if s['Name'] == 'PS1':
                if a.device != 'Onion':
                    continue
                base = os.path.splitext(leaf(f))[0]
                jobs.append({'System': s['Name'], 'Kind': 'ps1', 'From': f, 'To': os.path.join(out_dir, base + '.chd' if chdman else base), 'Size': size * 3})
            elif a.device == 'Pocket':
                # name decided when unzipping; estimate size as twice the zip
                jobs.append({'System': s['Name'], 'Kind': 'unzip', 'From': f, 'To': os.path.join(out_dir, os.path.splitext(rel)[0]), 'Size': size * 2})
            else:
                jobs.append({'System': s['Name'], 'Kind': 'copy', 'From': f, 'To': os.path.join(out_dir, rel), 'Size': size})
            # Onion shows Roms/<system>/Imgs/<game>.png
            if a.device == 'Onion' and not a.no_art:
                pic = os.path.join(src_dir, 'Cover Art', os.path.splitext(rel)[0] + '.png')
                if os.path.exists(pic):
                    jobs.append({'System': s['Name'], 'Kind': 'art', 'From': pic, 'To': os.path.join(out_dir, 'Imgs', leaf(pic)), 'Size': os.path.getsize(pic)})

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
        if j['Kind'] == 'ps1':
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
        say(f"  {s['Name']:<5} {games:>5} games{pics}  -> {os.path.join(dest, *s[a.device].split('/'))}   to copy: {new}")
    say(f'  needs about {need / 2**30:,.1f} GB; {free / 2**30:,.1f} GB free')
    if any(j['Kind'] == 'ps1' for j in jobs) and not chdman:
        say('  PlayStation: chdman not found, so games are unpacked as .cue/.bin folders. For .chd, install chdman (mame-tools) or put it in tools/roms/bin.')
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
            elif j['Kind'] == 'ps1':
                tmp = os.path.join(tempfile.gettempdir(), 'export-ps1-' + uuid.uuid4().hex)
                try:
                    seven = C.seven_zip()
                    if j['From'].lower().endswith('.zip'):
                        with zipfile.ZipFile(j['From']) as z:
                            z.extractall(tmp)
                    elif not seven:
                        raise RuntimeError('7-Zip is needed to unpack the PlayStation archives')
                    elif subprocess.run([seven, 'x', j['From'], f'-o{tmp}', '-y', '-bso0', '-bsp0']).returncode:
                        raise RuntimeError('7-Zip could not unpack it')
                    cue = next((os.path.join(r, f) for r, _, fs in os.walk(tmp) for f in sorted(fs) if f.lower().endswith('.cue')), None)
                    if not cue:
                        raise RuntimeError('no .cue file inside')
                    if chdman:
                        if subprocess.run([chdman, 'createcd', '-i', cue, '-o', j['To'], '-f'], capture_output=True).returncode:
                            raise RuntimeError('chdman could not convert it')
                    else:
                        C.mkdir(j['To'])
                        d = os.path.dirname(cue)
                        for n in os.listdir(d):
                            if os.path.splitext(n)[1].lower() in ('.cue', '.bin'):
                                shutil.copyfile(os.path.join(d, n), os.path.join(j['To'], n))
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)
            ok += 1
        except Exception as e:
            failed += 1
            warn(f"{j['From']}: {e}")
    say(f'  copied {ok}, failed {failed}, already there {len(jobs) - len(todo)}')
    return 1 if failed else 0
