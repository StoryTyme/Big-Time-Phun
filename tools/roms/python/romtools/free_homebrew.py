"""free-homebrew: downloads the free homebrew games on your missing lists from Homebrew Hub
(the Python port of Get-FreeHomebrew.ps1).

For GB, GBC, GBA and NES: each game of type Homebrew on '_missing games.csv' that Homebrew Hub
(https://hh.gbdev.io) shares for free is downloaded to the homebrew downloads folder and added to the
curated folder, zipped, and recorded in its '_cleanup report.csv'. The category switches apply (by
the hub's tags). --plan only lists what would be downloaded.
"""

import argparse
import json
import os
import re
import urllib.parse
import urllib.request
import zipfile
import zlib

from . import common as C
from .common import say, warn
from .clean_roms import COLUMNS, ext_of, sort_key

HUB_API = 'https://hh3.gbdev.io/api/search'
HUB_FILES = 'https://hh3.gbdev.io/static'
UA = 'rom-homebrew-fetch/1.0'
ROM_EXT = re.compile(r'\.(gb|gbc|gba|nes|zip)$', re.I)
SYSTEMS = [
    {'Name': 'GB', 'Folder': 'Game Boy', 'Platforms': ['GB', 'GBC'], 'Dats': ['Game Boy (Parent', 'Game Boy Color (Parent']},
    {'Name': 'GBC', 'Folder': 'Game Boy Color', 'Platforms': ['GBC', 'GB'], 'Dats': ['Game Boy Color (Parent', 'Game Boy (Parent']},
    {'Name': 'GBA', 'Folder': 'Game Boy Advance', 'Platforms': ['GBA'], 'Dats': ['Game Boy Advance (Parent']},
    {'Name': 'NES', 'Folder': 'NES', 'Platforms': ['NES'], 'Dats': ['Nintendo Entertainment System (Headerless)']},
]


def safe_hub_name(name):
    return re.sub(r'[<>:"/\\|?*]', '-', name).strip().rstrip('.')


def get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def hub_index():
    """The hub's index, refreshed weekly (shared with the PowerShell version: <dat folder>/homebrewhub.json)."""
    path = os.path.join(C.O.dat_dir, 'homebrewhub.json')
    if C.stale(path, C.O.hub_max_age_days):
        say('Downloading the Homebrew Hub index...')
        try:
            entries, page = [], 1
            while True:
                r = get_json(f'{HUB_API}?page={page}')
                entries += r.get('entries', [])
                if page >= int(r.get('page_total', 1)):
                    break
                page += 1
            C.mkdir(C.O.dat_dir)
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(entries, f, indent=1)
        except Exception as e:
            # homebrew comes from the internet anyway: without it, this step has nothing to do
            if not os.path.exists(path):
                warn(f'Could not reach Homebrew Hub ({e}); no homebrew this time.')
                return None
            warn(f'Could not refresh the Homebrew Hub index ({e}); using the one from {C.file_date(path)}.')
    with open(path, encoding='utf-8-sig') as f:
        data = json.load(f)
    return data if isinstance(data, list) else [data]


def add_parser(sub):
    p = sub.add_parser('free-homebrew', help='Download the free homebrew on your missing lists (Homebrew Hub).',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--only', action='append', default=[], help='GB, GBC, GBA and/or NES (default all).')
    p.add_argument('--plan', action='store_true', help='Only list what would be downloaded.')
    C.add_keep_args(p)
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    C.require_target()
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    if not C.SETS_ROOT or not os.path.isdir(C.SETS_ROOT):
        say('Free homebrew is saved in Homebrew Downloads in your game sets folder, and ' +
            (f'{C.SETS_ROOT} is not there (is the drive attached?)' if C.SETS_ROOT else 'none is chosen') +
            ': choose one in the window (or set ROM_SETS). Skipped.')
        return 0
    hub = hub_index()
    if hub is None:
        return 0
    no_genres = {'ByName': {}, 'ByKey': {}}
    by_key = {}
    for e in hub:
        if e.get('typetag') != 'game':
            continue
        title = e.get('title') or ''
        if C.tag_reason(list(e.get('tags') or []), title) or C.board_reason(no_genres, [], title):
            continue
        files = [f for f in (e.get('files') or []) if ROM_EXT.search(f.get('filename', ''))]
        files.sort(key=lambda f: not f.get('default'))
        if not files:
            continue
        by_key.setdefault(C.to_key(title), []).append({'Entry': e, 'File': files[0]})
    only = [x.upper() for x in C.split_list(a.only)]
    for s in SYSTEMS:
        if only and s['Name'] not in only:
            continue
        folder = os.path.join(C.CURATED_ROOT, s['Folder'])
        say(f"\n=== {s['Name']}")
        missing_path = os.path.join(folder, '_missing games.csv')
        report_path = os.path.join(folder, '_cleanup report.csv')
        if not os.path.exists(missing_path):
            warn('Run romtools find-missing first')
            continue
        # No-Intro names by CRC, to name what was downloaded
        crcs = {}
        for d in s['Dats']:
            for g in C.read_dat_games(d):
                for rom in g['Roms']:
                    if rom.get('crc'):
                        crcs[rom['crc'].lower()] = g['Name']
        report = C.read_csv(report_path)
        taken = {r['Output'].lower() for r in report if r.get('Output')}
        got = wanted = 0
        for g in C.read_any_csv(missing_path)[0]:
            if g.get('Type') != 'Homebrew':
                continue
            cands = None
            for k in (C.to_key(g['Game']), C.to_key(re.sub(r' - .*$', '', g['Game']))):
                if k in by_key:
                    cands = [c for c in by_key[k] if c['Entry'].get('platform') in s['Platforms']]
                    if cands:
                        break
            if not cands:
                continue
            c = cands[0]
            wanted += 1
            e, fname = c['Entry'], c['File']['filename']
            url = f"{HUB_FILES}/{e.get('basepath')}/entries/{e.get('slug')}/{urllib.parse.quote(fname, safe='')}"
            ext = ext_of(fname).lower()
            name = safe_hub_name(g['Game'])
            out = os.path.join(folder, name + '.zip')   # stored zipped, like the rest
            if out.lower() in taken:
                continue
            dev = (e.get('developer') or {}).get('name', '') if isinstance(e.get('developer'), dict) else ''
            say(f"  {g['Game']}  <- {e.get('title')} ({dev})")
            if a.plan:
                continue
            # saved under the game's title, so clean-roms names it the same way on a re-run
            src = os.path.join(C.HOMEBREW_ROOT, s['Name'], name + ext)
            C.mkdir(os.path.dirname(src))
            try:
                req = urllib.request.Request(url, headers={'User-Agent': UA})
                with urllib.request.urlopen(req, timeout=120) as r, open(src, 'wb') as f:
                    f.write(r.read())
            except Exception as ex:
                warn(f'  Download failed: {url} ({ex})')
                continue
            with open(src, 'rb') as f:
                data = f.read()
            if ext == '.zip':
                with open(out, 'xb') as f:
                    f.write(data)
            else:
                with zipfile.ZipFile(out, 'x', zipfile.ZIP_DEFLATED) as z:
                    z.writestr(name + ext, data)
            taken.add(out.lower())
            skip = 16 if ext == '.nes' and len(data) > 16 and data[:3] == b'NES' else 0
            crc = format(zlib.crc32(data[skip:]) & 0xFFFFFFFF, '08x')
            report.append({'Join': '', 'Action': 'kept', 'Reason': f"free homebrew from Homebrew Hub ({e.get('slug')})", 'Source': src,
                           'Output': out, 'NoIntro': crcs.get(crc, ''), 'Region': g.get('Region', ''), 'Entry': ''})
            got += 1
        if not a.plan and got:
            report.sort(key=lambda r: (sort_key(r.get('Action')), sort_key(r.get('Output')), sort_key(r.get('Source'))))
            C.write_csv(report_path, report, COLUMNS)
        say(f'  On Homebrew Hub: {wanted}; downloaded {got}')
    return 0
