"""find-missing: lists the games each curated folder doesn't have yet.

For every built folder, writes '_missing games.csv': one row per game in the No-Intro (or Redump)
database that the folder has no version of, best region first. Mark a game you get with an X in its
'Manually Acquired' column (or put the file in your acquired folder) and run this again: it is added
to the folder, and the list, '_acquired games.csv' and '_missing games history.csv' keep track of how
far you've come. The Where column says 'In your folders' when the last search of your full sets
(--search-all-sources) found a version of the game (mark it and it comes in), else 'Get a copy first'.
"""

import atexit
import datetime as dt
import json
import os
import re

from . import common as C
from . import unchanged as UN
from .common import I, say, warn
from . import famidisk as FD
from .clean_roms import rel_out, sort_key, stem

FAILED = []   # the systems whose games could not be added in this run
MARKED_COLUMN = 'Marked on'
STANDARD = ['Game', 'Region', 'Type', 'No-Intro name']
WHERE = 'Where'   # 'In your folders' (a search of the full sets found it: tick it to add it) or 'Get a copy first'

SYSTEMS = [
    {'Name': 'NES', 'Folder': 'NES', 'Dats': ['Nintendo Entertainment System (Headerless)', 'Nintendo - Family Computer Disk System (libretro)'], 'Genres': ['Nintendo - Nintendo Entertainment System', 'Nintendo - Family Computer Disk System']},
    {'Name': 'SNES', 'Folder': 'SNES', 'Dats': ['Super Nintendo Entertainment System (Parent'], 'Genres': ['Nintendo - Super Nintendo Entertainment System']},
    {'Name': 'GB', 'Folder': 'Game Boy', 'Dats': ['Game Boy (Parent'], 'Genres': ['Nintendo - Game Boy']},
    {'Name': 'GBC', 'Folder': 'Game Boy Color', 'Dats': ['Game Boy Color (Parent'], 'Genres': ['Nintendo - Game Boy Color']},
    {'Name': 'GBA', 'Folder': 'Game Boy Advance', 'Dats': ['Game Boy Advance (Parent'], 'Genres': ['Nintendo - Game Boy Advance']},
    {'Name': 'MD', 'Folder': 'Mega Drive', 'Dats': ['Mega Drive - Genesis (Parent', '32X (Parent'], 'Genres': ['Sega - Mega Drive - Genesis', 'Sega - 32X']},
    {'Name': 'N64', 'Folder': 'Nintendo 64', 'Dats': ['Nintendo 64 (BigEndian) (Parent'], 'Genres': ['Nintendo - Nintendo 64']},
    {'Name': 'PCE', 'Folder': 'TurboGrafx-16', 'Dats': ['PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent'],
     'Genres': ['NEC - PC Engine - TurboGrafx 16', 'NEC - PC Engine SuperGrafx']},
    {'Name': 'WSC', 'Folder': 'WonderSwan Color', 'Dats': ['WonderSwan Color (Parent', 'WonderSwan (Parent'],
     'Genres': ['Bandai - WonderSwan Color', 'Bandai - WonderSwan']},
    {'Name': 'NDS', 'Folder': 'Nintendo DS', 'Dats': ['Nintendo DS (Decrypted) (Parent'], 'Genres': ['Nintendo - Nintendo DS']},
    {'Name': '3DS', 'Folder': 'Nintendo 3DS', 'Dats': ['Nintendo - Nintendo 3DS (Decrypted) (Parent', 'Nintendo - New Nintendo 3DS (Decrypted) (Parent'], 'Genres': ['Nintendo - Nintendo 3DS']},
    {'Name': 'LYNX', 'Folder': 'Atari Lynx', 'Dats': ['Atari Lynx (LYX) (Parent'], 'Genres': ['Atari - Lynx']},
    {'Name': 'A2600', 'Folder': 'Atari 2600', 'Dats': ['Atari - Atari 2600 (Parent'], 'Genres': ['Atari - 2600']},
    {'Name': 'A5200', 'Folder': 'Atari 5200', 'Dats': ['Atari - Atari 5200 (Parent'], 'Genres': ['Atari - 5200']},
    {'Name': 'GG', 'Folder': 'Game Gear', 'Dats': ['Sega - Game Gear (Parent'], 'Genres': ['Sega - Game Gear']},
    {'Name': 'SMS', 'Folder': 'Master System', 'Dats': ['Sega - Master System - Mark III (Parent'], 'Genres': ['Sega - Master System - Mark III']},
    {'Name': 'SG1000', 'Folder': 'SG-1000', 'Dats': ['Sega - SG-1000 - SC-3000 (Parent'], 'Genres': ['Sega - SG-1000']},
    {'Name': 'A7800', 'Folder': 'Atari 7800', 'Dats': ['Atari - Atari 7800 (BIN) (Parent'], 'Genres': ['Atari - 7800']},
    {'Name': 'COLECO', 'Folder': 'ColecoVision', 'Dats': ['Coleco - ColecoVision (Parent'], 'Genres': ['Coleco - ColecoVision']},
    {'Name': 'INTV', 'Folder': 'Intellivision', 'Dats': ['Mattel - Intellivision (Parent'], 'Genres': ['Mattel - Intellivision']},
    {'Name': 'VECTREX', 'Folder': 'Vectrex', 'Dats': ['GCE - Vectrex (Parent'], 'Genres': ['GCE - Vectrex']},
    {'Name': 'CHANF', 'Folder': 'Channel F', 'Dats': ['Fairchild - Channel F (Parent'], 'Genres': ['Fairchild - Channel F']},
    {'Name': 'POKEMINI', 'Folder': 'Pokemon Mini', 'Dats': ['Nintendo - Pokemon Mini (Parent'], 'Genres': []},
    {'Name': 'JAGUAR', 'Folder': 'Atari Jaguar', 'Dats': ['Atari - Atari Jaguar (J64) (Parent'], 'Genres': ['Atari - Jaguar']},
    {'Name': 'AMIGA', 'Folder': 'Amiga', 'Dats': ['Commodore - Amiga (WHDLoad)'], 'Genres': []},
    # (their lists are thousands of little things people made, demos too: nobody is missing those)
    {'Name': 'PICO8', 'Folder': 'PICO-8', 'Dats': ['PICO-8 (libretro)'], 'Genres': [], 'NoList': True},
    {'Name': 'TIC80', 'Folder': 'TIC-80', 'Dats': ['TIC-80 (libretro)'], 'Genres': [], 'NoList': True},
    {'Name': 'VB', 'Folder': 'Virtual Boy', 'Dats': ['Nintendo - Virtual Boy (Parent'], 'Genres': ['Nintendo - Virtual Boy']},
    {'Name': 'NGP', 'Folder': 'Neo Geo Pocket', 'Dats': ['SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent'], 'Genres': ['SNK - Neo Geo Pocket Color', 'SNK - Neo Geo Pocket']},
    {'Name': 'C64', 'Folder': 'Commodore 64', 'Dats': ['Commodore - Commodore 64 (Parent'], 'Genres': []},
    {'Name': 'MSX', 'Folder': 'MSX', 'Dats': ['Microsoft - MSX (Parent', 'Microsoft - MSX2 (Parent'], 'Genres': ['Microsoft - MSX', 'Microsoft - MSX2']},
    {'Name': 'PS1', 'Folder': 'PlayStation', 'Dats': ['PlayStation (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
    {'Name': 'PS2', 'Folder': 'PlayStation 2', 'Dats': ['PlayStation 2 (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
    {'Name': 'PSP', 'Folder': 'PlayStation Portable', 'Dats': ['PlayStation Portable (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
    {'Name': 'SAT', 'Folder': 'Saturn', 'Dats': ['Saturn (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
    {'Name': 'PCECD', 'Folder': 'TurboGrafx-CD', 'Dats': ['PC Engine CD & TurboGrafx CD (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
    {'Name': 'SCD', 'Folder': 'Sega CD', 'Dats': ['Mega CD & Sega CD (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
    {'Name': '3DO', 'Folder': '3DO', 'Dats': ['3DO Interactive Multiplayer (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
    {'Name': 'NGCD', 'Folder': 'Neo Geo CD', 'Dats': ['SNK - Neo Geo CD (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
    {'Name': 'GC', 'Folder': 'GameCube', 'Dats': ['Nintendo - GameCube (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
    {'Name': 'DC', 'Folder': 'Dreamcast', 'Dats': ['Dreamcast (Redump)'], 'Genres': [], 'Tool': 'clean-discs'},
]
SYSTEMS.sort(key=lambda s: C.system_rank(s['Name']))

NOT_A_GAME = re.compile(r'\((Proto|Beta|Demo|Sample|Possible Proto|Program|Test|Kiosk|Debug|Promo|Virtual Console|Switch Online|Classic Mini|GameCube|'
                        r'Wii|3DS|Evercade|Retro-Bit|Collection|Genesis Mini|Mega Drive Mini|Steam|LodgeNet|e-Reader|Enhancement Chip|Tech Demo|Auto Demo)'
                        r'[^)]*\)|\((Competition Cart|Menu Cart|Add-on|Mega Drive 4|Sega Gopher|Sega Reactor|Radica)[^)]*\)|^Wide-Boy64|^\[BIOS\]|\(Pirate\)|Controller Test|Control Deck Tester|Test Cartridge|Action Replay|Game Genie', I)
X = re.compile(r'^\s*x\s*$', I)


KINDS = ('Licensed', 'Other regions', 'Unlicensed', 'Homebrew')   # how games are counted; Licensed: from the regions chosen


def tally(rows):
    """What the counts say, as two lines: the licensed games of your regions, and the rest. rows: {kind: (have, of)}."""
    have, of = rows.get('Licensed') or (0, 0)
    first = f'{have:,} of {of:,}' + (': complete' if have == of else f' ({100 * have // of}%), {of - have:,} missing') if of else ''
    rest = ', '.join(f'{k.lower()} {rows[k][0]:,} of {rows[k][1]:,}' for k in ('Unlicensed', 'Homebrew', 'Other regions') if (rows.get(k) or (0, 0))[1])
    return first, rest


def progress(history):
    """(licensed games of your regions: have, of, gained since the first list) from a history file's rows, or None before the first run that counts
    them. Older lines only say how many were missing then, so what was there follows from that and the oldest count of all games: the list can have
    grown since (the Famicom Disk System came later)."""
    last = history[-1] if history else {}
    if not (last.get('Licensed of') or '').isdigit():
        return None
    have, of = int(last['Licensed have']), int(last['Licensed of'])
    first = next((h for h in history if (h.get('Licensed have') or '').isdigit() or (h.get('Licensed') or '').isdigit()), last)
    of_then = next(int(h['Licensed of']) for h in history if (h.get('Licensed of') or '').isdigit())
    then = int(first['Licensed have']) if (first.get('Licensed have') or '').isdigit() else min(have, max(0, of_then - int(first['Licensed'])))
    return have, of, have - then


def preference(name):
    """Lower is better, following the region order."""
    m = re.match(r'^[^(]*\(([^)]+)\)', name)
    return C.region_index(re.split(r',\s*', m.group(1)) if m else [])


def keep_args(a):
    """The switches to pass on to clean-roms / clean-discs when adding acquired games."""
    out = [f'--drop-{c.lower()}' for c in C.CATEGORIES if getattr(a, f'drop_{c.lower()}', False)]
    if a.drop_all:
        out.append('--drop-all')
    if a.drop_multipacks:
        out.append('--drop-multipacks')
    if a.only_regions:
        out.append('--only-regions')
    out += ['--keep-title-file', C.O.keep_title_file]
    return out


def dat_args():
    return ['--dat-path', C.O.dat_dir, '--max-age-days', str(C.O.max_age_days), '--extra-dat-file', C.O.extra_dat_file]


class Merged:
    """A run for some of the games you got writes its reports about those only: what was known of the others is put back in after it."""

    def __init__(self, *names):
        self.was = {}
        for n in names if C.just_these() is not None else ():
            p = os.path.join(C.REPORT_DIR, n)
            try:
                self.was[p] = os.path.getmtime(p), C.read_csv(p)
            except OSError:
                pass

    def done(self):
        for p, (t, old) in self.was.items():
            if not old or not os.path.isfile(p):
                continue
            col = 'File' if p.endswith(' packs.csv') else 'Source'
            now = C.read_csv(p)
            mine = {os.path.normcase(r.get(col) or '') for r in now}

            def still(f):   # (a file changed since is not known any more)
                try:
                    return os.path.getmtime(f) <= t + 2
                except OSError:
                    return True
            rest = [r for r in old if os.path.normcase(r.get(col) or '') not in mine and still(r.get(col) or '')]
            C.write_csv(p, now + rest, list(old[0]))


def system(sys_, a, add_args, today):
    folder = os.path.join(C.CURATED_ROOT, sys_['Folder'])
    C.box(sys_['Name'])
    report = os.path.join(folder, '_cleanup report.csv')
    added = lambda: any(r.get('Output') for r in C.read_csv(report))
    marks = os.path.join(folder, '_missing games.csv')
    plain = not a.no_add and not a.search_all_sources and bool(C.ACQUIRED_ROOTS) and not a.from_device and not os.environ.get('ROM_ACQUIRED_EXACT') and C.just_these() is None and not (os.path.exists(marks) and C.acquired_names(marks))
    look = UN.Look(sys_['Name'], sys_['Folder'], add_args, sys_['Dats']) if plain else None   # (nothing but the games you got)
    if look and not look.files:
        look = None
    same = look.same() if look and not a.full_scan else ''
    if same and not os.path.exists(report):
        say('  ' + same)
        return
    started = not os.path.exists(report) and not a.no_add and C.can_start(sys_['Name'], sys_['Folder'])
    if started:   # its first games: an empty collection to add them to
        from .clean_roms import COLUMNS as ROMS
        from .clean_discs import COLUMNS as DISCS
        C.mkdir(folder)
        C.write_csv(report, [], DISCS if sys_.get('Tool') else ROMS)
        say('  New in your collection: starting with the games you got')
    elif not os.path.exists(report):
        say(f"  Not built yet: run romtools {sys_.get('Tool', 'clean-roms')} --mode copy --only {sys_['Name']} first")
        return
    list_path = os.path.join(folder, '_missing games.csv')

    # What you wrote in the list's own columns, kept by No-Intro name
    delim, user_cols, user_values = ',', [C.ACQUIRED_COLUMN, MARKED_COLUMN], {}
    had_list = os.path.exists(list_path)
    if had_list:
        rows, delim = C.read_any_csv(list_path)
        if rows:
            user_cols = list(dict.fromkeys(user_cols + [k for k in rows[0].keys() if k not in STANDARD and k not in (WHERE, C.NOT_YOURS)]))
        for r in rows:
            user_values[(r.get('No-Intro name') or '').lower()] = r
    # Games you acquired (in the acquired folder, or marked X): add them to the folder
    marked = len(C.acquired_names(list_path)) if had_list else 0
    in_folder = C.has_acquired_files(sys_['Folder'], loose=True)
    # a search of the full sets also lists what they hold that the folder doesn't (cartridge systems: a disc
    # system's add takes every new disc, so nothing it finds is left over)
    listing = a.search_all_sources and not sys_.get('Tool') and not sys_.get('NoList')
    bad = 0
    if sys_.get('Tool'):
        add_args = [x for x in add_args if x != '--drop-hacks']   # (disc hacks aren't told apart)
    if same:
        say('  ' + same)
    elif not a.no_add and (marked or in_folder or listing):
        if look:
            look.forget()
        from .packs import ready
        ready(sys_['Folder'])
        reports = Merged(f"{sys_['Name']}.csv", f"{sys_['Name']} packs.csv")
        bad = C.run_tool([sys_.get('Tool', 'clean-roms'), '--mode', 'add', '--only', sys_['Name']] + add_args + (['--list-found'] if listing else []) + (['--no-cache'] if a.full_scan and not sys_.get('Tool') else []), under=sys_['Name'])
        reports.done()
        if bad:
            FAILED.append(sys_['Name'])
        if not a.no_art and (not started or added()):
            C.run_tool(['cover-art', '--only', sys_['Name']] + dat_args(), under=sys_['Name'])

    if started and not added():
        os.remove(report)
        if not os.listdir(folder):
            os.rmdir(folder)
        say('  None of them could be added, so it was not started')
        if look and not bad:
            look.save()
        return
    if look and not same and not bad:
        look.save()
    if sys_.get('NoList'):
        say('  No missing-games list: anyone can make games for it, so there is no list of all of them')
        return

    groups, parent_of, by_key = {}, {}, {}
    for d in sys_['Dats']:
        for g in C.read_dat_games(d):
            ident = f"{d}|{g['Parent']}".lower()
            parent_of[g['Name'].lower()] = ident
            groups.setdefault(ident, []).append(g)
            by_key.setdefault(C.to_key(g['Title']), set()).add(ident)

    if not sys_.get('Tool'):
        from .clean_roms import name_bad_ones
        name_bad_ones(sys_, folder)
    # Games you have: identified ones by name, the rest (translations etc.) by title
    have = set()
    mine = {}   # {the game: the name of the version you have}
    for r in C.read_csv(report):
        if r.get('Action') not in ('kept', 'kept (translation)'):
            continue
        n = (r.get('NoIntro') or '').lower()
        if n and n in parent_of:
            mine.setdefault(parent_of[n], r['NoIntro'])
            have.add(parent_of[n])
            continue
        key = C.to_key(re.sub(r'\s*\(.*$', '', stem(r.get('Output') or '')))
        some = by_key.get(key, set())
        if sys_['Name'] == 'NES' and some:   # (a disk is no version of the cartridge)
            disk = FD.is_disk(os.path.join(folder, rel_out(r.get('Output') or '', folder)))
            some = {i for i in some if i.startswith(FD.DAT.lower() + '|') == disk}
        have |= some

    genres = C.disc_genres(sys_['Name']) if sys_['Name'] in C.DISC_PLATFORMS else C.read_genres(sys_['Genres'])

    def have_title(t):
        return bool(by_key.get(C.to_key(t), set()) & have)

    missing, skipped, homebrew = [], [], {}
    count = {k: [0, 0] for k in KINDS}   # have, of
    for ident, games in groups.items():
        real = [g for g in games if not NOT_A_GAME.search(g['Name']) and (not g['Category'] or g['Category'].lower() in ('games', 'educational'))]
        if not real:
            continue
        licensed = [g for g in real if not re.search(r'\((Unl|Aftermarket|WonderWitch)\)', g['Name'], I)]   # (a later homebrew release of it doesn't make it homebrew)
        older = [g for g in real if not re.search(r'\((Aftermarket|WonderWitch)\)', g['Name'], I)]
        best = sorted(licensed or older or real, key=lambda g: (preference(g['Name']), bool(re.search(r'\(Unl\)|\(Aftermarket\)', g['Name'], I)),
                                           -len(g['Regions']), sort_key(g['Name'])))[0]
        kind = 'Homebrew' if re.search(r'\((Aftermarket|WonderWitch)\)', best['Name'], I) else 'Unlicensed' if re.search(r'\(Unl\)', best['Name'], I) else 'Licensed'
        group = 'Other regions' if kind == 'Licensed' and C.region_left_out(best['Regions']) else kind
        if kind == 'Homebrew':   # (each version is on its own in the database: one game, whichever of them you have)
            homebrew.setdefault(C.to_key(best['Title']), []).append(ident)
        elif ident in have:
            count[group][0] += 1
            count[group][1] += 1
        if ident in have:
            continue
        row = {'Ident': ident, 'Group': group, 'Game': C.format_title(best['Title']), 'Region': ', '.join(best['Regions']), 'Type': kind, 'No-Intro name': best['Name']}
        why = None
        spare = C.keep_title(best['Title'])
        if a.drop_unlicensed and kind == 'Unlicensed' and not spare:
            why = 'unlicensed (--drop-unlicensed)'
        elif a.drop_homebrew and kind == 'Homebrew' and not spare:
            why = 'homebrew (--drop-homebrew)'
        elif a.only_regions and not spare and C.region_left_out(best['Regions']):
            why = C.region_left_out(best['Regions'])
        else:
            why = C.board_reason(genres, [g['Name'] for g in games], best['Title'])
            parts = C.pack_contents(best['Title'])
            if not why and C.O.drop_multipacks and C.is_multicart(best['Title'], best['Name']):
                why = 'unlicensed multicart (N-in-1), or a game split out of one'
            elif not why and C.O.drop_multipacks and len(parts) >= 2 and not [p for p in parts if not have_title(p) and not C.board_reason(genres, [], p)]:
                why = 'multi-pack; you have ' + ', '.join(parts)
        if why:
            row['Reason'] = why
            skipped.append(row)
        else:
            missing.append(row)
    for k, idents in homebrew.items():
        got = any(i in have for i in idents)
        rows = sorted((r for r in missing if r['Ident'] in idents), key=lambda r: (preference(r['No-Intro name']), sort_key(r['No-Intro name'])))
        # (the version listed stays the same one when it was marked)
        keep = next((r for r in rows if X.match((user_values.get(r['No-Intro name'].lower()) or {}).get(C.ACQUIRED_COLUMN) or '')), rows[0] if rows else None)
        drop = {r['Ident'] for r in rows if got or r is not keep}
        missing = [r for r in missing if r['Ident'] not in drop]
        count['Homebrew'][0] += got
        count['Homebrew'][1] += got or bool(rows)
    for r in missing:
        if r['Type'] != 'Homebrew':
            count[r['Group']][1] += 1
    missing.sort(key=lambda r: (sort_key(r['Type']), sort_key(r['Game']), sort_key(r['No-Intro name'])))
    # Where: found in your folders by the last search of them (any version of the game), else you need a copy
    found = {parent_of[n] for n in C.read_found(folder) if n in parent_of}
    for row in missing:
        row[WHERE] = C.WHERE_SETS if parent_of.get(row['No-Intro name'].lower()) in found else C.WHERE_GET
        # (another game can have the same name: Bomberman 64 (Japan) isn't the Bomberman 64 of the USA)
        row[C.NOT_YOURS] = next((mine[i] for i in sorted(by_key.get(C.to_key(C.format_title(row['Game'])), set()) | by_key.get(C.to_key(re.sub(r'\s*\(.*$', '', row['No-Intro name'])), set()))
                                 if i in mine and i != row['Ident']), '')
    for row in missing:
        old = user_values.get(row['No-Intro name'].lower())
        for c in user_cols:
            row[c] = (old.get(c) or '') if old else ''
        # when the X was put there (kept while it stays; cleared with it)
        x = bool(X.match(row[C.ACQUIRED_COLUMN]))
        if x and not row[MARKED_COLUMN].strip():
            row[MARKED_COLUMN] = today
        elif not x:
            row[MARKED_COLUMN] = ''

    # Progress: the games that left the list since last time because you have them now
    listed = {r['No-Intro name'].lower() for r in missing + skipped}
    got_now = []
    for n, o in user_values.items():
        if n in listed or n not in parent_of or parent_of[n] not in have:
            continue
        got_now.append({'Date': today, 'Game': o.get('Game', ''), 'Region': o.get('Region', ''), 'Type': o.get('Type', ''),
                        'No-Intro name': o.get('No-Intro name', ''), 'How': 'marked X' if X.match(o.get(C.ACQUIRED_COLUMN) or '') else 'found'})
    acq_log = os.path.join(folder, '_acquired games.csv')
    if got_now:
        C.write_csv(acq_log, sorted(got_now, key=lambda r: (sort_key(r['Game']), sort_key(r['No-Intro name']))), ['Date', 'Game', 'Region', 'Type', 'No-Intro name', 'How'], append=True)
    C.write_csv(list_path, missing, STANDARD + [WHERE, C.NOT_YOURS] + user_cols, delimiter=delim)
    still = [r for r in missing if X.match(r[C.ACQUIRED_COLUMN])]
    if still:
        say(f'  {len(still)} marked to add but not in the folder yet (see the warnings above)')
    skip_path = os.path.join(folder, '_missing games (skipped).csv')
    if skipped:
        C.write_csv(skip_path, sorted(skipped, key=lambda r: (sort_key(r['Reason']), sort_key(r['Game']), sort_key(r['No-Intro name']))), STANDARD + ['Reason'])
    elif os.path.exists(skip_path):
        os.remove(skip_path)
    first, rest = tally({k: v for k, v in count.items() if not (a.drop_unlicensed and k == 'Unlicensed' or a.drop_homebrew and k == 'Homebrew')})
    if first:
        say(f'  Licensed games from your regions: {first}')
    if rest:
        say(f"  {'Also' if first else 'Games'}: {rest}")
    other = [r for r in missing if r[C.NOT_YOURS]]
    if other:
        say(f"  {len(other)} {'has' if len(other) == 1 else 'have'} the same name as a game you have, but {'is a different game' if len(other) == 1 else 'are different games'}: "
            + ', '.join(f"{r['No-Intro name']} (you have {r[C.NOT_YOURS]})" for r in other[:3]) + (f' and {len(other) - 3} more' if len(other) > 3 else ''))
    in_sets = sum(1 for r in missing if r[WHERE] == C.WHERE_SETS)
    if in_sets:
        say(f"  {in_sets} of them are in your folders: tick them (or mark X) to add them")
    if skipped:
        by = {}
        for r in skipped:
            label = 'multi-packs you have' if r['Reason'].startswith('multi-pack') else 'bootleg multicarts' if r['Reason'].startswith('unlicensed multicart') else 'by --drop switches' if '(--drop' in r['Reason'] or '(-Drop' in r['Reason'] else 'by your rules'
            by[label] = by.get(label, 0) + 1
        say('  Skipped ' + ', '.join(f'{n} {k}' for k, n in by.items()))
    say(f'  List saved to {list_path}')

    # one line per run, to see how far you've come and pick up where you left off
    hist_path = os.path.join(folder, '_missing games history.csv')
    number = lambda t: sum(1 for r in missing if r['Type'] == t)
    columns = ['Date', 'Have', 'Missing', 'Licensed', 'Unlicensed', 'Homebrew', 'Skipped', 'Marked', 'Acquired since last run'] + [f'{k} {x}' for k in KINDS for x in ('have', 'of')]
    old = C.read_csv(hist_path) if os.path.exists(hist_path) else []
    if old and 'Licensed of' not in old[0]:   # (a history from before 2.7.0 gets the new columns)
        C.write_csv(hist_path + '.part', old, columns)
        C.replace(hist_path + '.part', hist_path)
    C.write_csv(hist_path, [{'Date': dt.datetime.now().strftime('%Y-%m-%d %H:%M'), 'Have': len(have), 'Missing': len(missing),
                             'Licensed': number('Licensed'), 'Unlicensed': number('Unlicensed'), 'Homebrew': number('Homebrew'), 'Skipped': len(skipped),
                             'Marked': len(still), 'Acquired since last run': len(got_now),
                             **{f'{k} {x}': count[k][i] for k in KINDS for i, x in enumerate(('have', 'of'))}}], columns, append=True)
    hist = C.read_csv(hist_path)
    if len(hist) > 1:
        first = hist[0]
        now, _, gained = progress(hist)
        total = len(C.read_csv(acq_log)) if os.path.exists(acq_log) else 0
        sign = f'+{gained}' if gained > 0 else str(gained)
        say(f"  Progress: {sign} games since your first list on {first['Date'][:10]} ({now - gained:,} then, {now:,} now); "
            f'{total} added in all, {len(got_now)} this run')
        for g in got_now[:5]:
            say(f"    Got {g['Game']}")
        if len(got_now) > 5:
            say(f'    ... and {len(got_now) - 5} more (see _acquired games.csv)')
    else:
        say('  Progress is tracked from today: each run is added to _missing games history.csv')
    if still:
        dates = sorted(r[MARKED_COLUMN] for r in still if r[MARKED_COLUMN])
        if dates:
            say(f'  Still to find: {len(still)} marked X, the oldest since {dates[0]}')


def arcade(a, add_args):
    """The arcade games in the acquired folders; their sets go by files, so clean-arcade works out what is new."""
    from .clean_arcade import EMULATORS, FOLDER, zips_here
    from .update import accepted_options
    if os.environ.get('ROM_ACQUIRED_FOLDERS') or not C.has_acquired_files(FOLDER):
        return
    folder = os.path.join(C.CURATED_ROOT, FOLDER)
    if not os.path.exists(os.path.join(folder, '_cleanup report.csv')) and not C.can_start('ARCADE', FOLDER):
        C.box('ARCADE')
        say('  Not built yet: run romtools clean-arcade --mode copy first')
        return
    takes = accepted_options('clean-arcade')
    look = None if a.search_all_sources or C.just_these() is not None else UN.Look('ARCADE', FOLDER, add_args)
    same = look.same() if look and not a.full_scan else ''
    if same:
        C.box('ARCADE')
        say('  ' + same)
        return
    say('')
    from .packs import ready
    ready(FOLDER)
    before = zips_here(folder)[0]
    from .clean_arcade import ACQUIRED_REPORT
    reports = Merged(ACQUIRED_REPORT, 'ARCADE packs.csv')
    bad = C.run_tool(['clean-arcade', '--mode', 'add', '--quick-add'] + [x for x in add_args if x != '--quick-add' and (not x.startswith('--') or x in takes)])
    reports.done()
    if bad:
        FAILED.append('ARCADE')
        if look:
            look.forget()
    elif look:
        look.save()
    if not a.no_art and zips_here(folder)[0] != before:
        C.run_tool(['cover-art', '--only', ','.join(C.ARCADE_PARTS)] + dat_args())


def add_parser(sub):
    import argparse
    p = sub.add_parser('find-missing', help="List the games each curated folder doesn't have; add the ones you mark.",
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--only', action='append', default=[], help='Systems to do (default all): ' + ' '.join(s['Name'] for s in SYSTEMS) + ' (MD = Mega Drive / Genesis)')
    p.add_argument('--drop-unlicensed', action='store_true', help='Leave unlicensed games off the lists.')
    p.add_argument('--drop-homebrew', action='store_true', help='Leave homebrew off the lists.')
    for what in ('hacks', 'translations', 'prototypes'):
        p.add_argument(f'--drop-{what}', action='store_true', help=f'Leave out fan {what} among the games you got.' if what != 'prototypes' else 'Leave out prototypes among the games you got.')
    C.add_keep_args(p)
    C.add_region_args(p)
    C.add_only_regions_arg(p)
    p.add_argument('--no-add', action='store_true', help='Only rebuild the lists; do not add games marked X.')
    p.add_argument('--from-device', metavar='CARD', help="Read a device's card (or server:NAME, a device over Wi-Fi) instead of the folder with games you got (with --device). It is only read.")
    p.add_argument('--device', type=lambda s: __import__('romtools.export_roms', fromlist=['x']).device_name(s), help='The kind of device --from-device is.')
    p.add_argument('--no-swap', action='store_true', help='When a game you got is a better version of one you have (recognised, a region you prefer, a newer revision), leave '
                   'yours as it is. Otherwise the better one takes its place and the old file is moved to "<collection> replaced".')
    p.add_argument('--no-art', action='store_true', help="Don't fetch cover art for the games added (saves space).")
    p.add_argument('--full-scan', action='store_true', help='Look at every file you got again, also where nothing changed since the last time (such a system is skipped otherwise).')
    p.add_argument('--no-zip', action='store_true', help='When adding games, copy unzipped ROMs as they are.')
    p.add_argument('--acquired-path', action='append', help='The folder(s) where you put games you got: repeat it, or separate several with ; (remembered).')
    p.add_argument('--details', metavar='FILE', help='With --list-acquired: also write what is known of each file (.json).')
    p.add_argument('--list-acquired', action='store_true', help='Only show what is in the folder(s) with games you got, by system; nothing is added.')
    p.add_argument('--search-all-sources', action='store_true',
                   help="Games marked X that aren't in the folder with games you got: look for them in the folders you build from too (slow), and tag the "
                        "missing games your folders hold 'In your folders' (the tags stay until the next search).")
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    C.require_target()
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    if a.from_device:
        from .export_roms import read_from
        only = C.split_list(a.only)
        if a.list_acquired and str(a.from_device).lower().startswith('server:'):   # (by name, without fetching anything)
            _, lines = read_from(a.from_device, a.device, only, True)
            say(f'In {a.from_device}:')
            for line in lines or ['Nothing new: your collection has every game on it, by name.']:
                say(f'  {line}')
            return 0
        read_from(a.from_device, a.device, only)
        a.acquired_path = None
    C.apply_acquired_option(a)
    order = C.apply_region_options(a)
    # (the acquired folder reaches them through ROM_ACQUIRED; passing it would save it again)
    add_args = keep_args(a) + ['--region-order', ','.join(order)] + dat_args()
    for flag in ('drop_unlicensed', 'drop_homebrew', 'drop_hacks', 'drop_translations', 'drop_prototypes', 'no_zip'):
        if getattr(a, flag):
            add_args.append('--' + flag.replace('_', '-'))
    if not a.search_all_sources:
        add_args.append('--quick-add')
    if not a.no_swap:
        add_args.append('--swap-better')
    today = dt.date.today().isoformat()
    systems = SYSTEMS
    only = [x.upper() for x in C.split_list(a.only)]
    if only:
        systems = [s for s in SYSTEMS if s['Name'] in only]
    if a.list_acquired or (not a.no_add and C.ACQUIRED_ROOTS):
        lines = C.acquired_lines(only)
        say(f'In {C.acquired_where()}:')
        for line in lines:
            say(f'  {line}')
        if a.list_acquired:
            if a.details:
                from . import gotgames
                try:
                    gotgames.write(a.details)
                except Exception as e:   # (the list itself is there: only the window's Show... goes without)
                    say(f'  (No details: {e})')
            return 0
        from . import packs as PK
        got = C.found_acquired()
        fresh = {os.path.normcase(os.path.abspath(p)) for p in PK.add_to(got, a.full_scan)}
        may = os.environ.get('ROM_MAY_START', '').split(',')   # (ticked, but nothing was seen for them before the packs were opened)
        for name, folder, _ in C.ACQUIRED_NAMES if only and got.get('Packs') else ():
            n = [PK.origin(p)[0] for p in got['Own'].get(folder, ()) if PK.origin(p)]
            if not n or name in only:
                continue
            if name in may and C.can_start(name, folder):
                only.append(name)
                systems = [s for s in SYSTEMS if s['Name'] in only]
            elif any(os.path.normcase(p) in fresh for p in n):
                say(f'  Not added now: {C.many(sum(os.path.normcase(p) in fresh for p in n), "game file")} for {folder} in packs. Tick {folder}, or build it first, to add them')
        if got.get('Packs') and C.just_these() is not None:   # (only the systems the packs have games for)
            systems = [s for s in systems if got['Own'].get(s['Folder'])]
        # (the steps started for each system read this, so the files are identified once)
        found = os.path.join(C.WORK_ROOT, f'acquired-{os.getpid()}.json')
        C.mkdir(C.WORK_ROOT)
        with open(found, 'w', encoding='utf-8') as f:
            json.dump(dict(C.found_acquired(), Strays=C.acquired_strays()), f)
        os.environ['ROM_ACQUIRED_FOUND'] = found
        atexit.register(lambda: os.path.exists(found) and os.remove(found))
    C.update_dats()
    for s in systems:
        system(s, a, add_args, today)
    if not a.no_add and C.ACQUIRED_ROOTS and (not only or 'ARCADE' in only):
        arcade(a, add_args)
    if FAILED:
        say('')
        warn(f"Adding games failed for {', '.join(FAILED)}: see the message{'' if len(FAILED) == 1 else 's'} there. The other systems are done.")
        return 1
    return 0
