"""take-in: adds games that came from another of your devices to the collection (used by the host for what devices send,
and by 'remote pull' for what this computer fetches).

The games are in a folder laid out like a collection: <folder>/<system folder>/<game>. A game is added only when the
collection has no version of it (or, with --other-versions, not this very version), and then as in any build: identified, cleaned, named and put in its system's folder
(the same code as adding acquired games). What happened to every file goes to a results file (JSON):

  Added     it is in the collection now, as As
  Have      the collection has that very game file already, as As
  Rejected  the collection has the game in another version or region (As), its region isn't one of those chosen, or a rule
            leaves it out (Why)
  Left out  the clean-up leaves it out (Why)
  Waiting   it can't be added yet (Why)

With --other-versions a game the collection has in another version is kept beside it, under a name that tells them apart
("kept (version)" in the reports; --delete-left-out leaves those alone).

The files of the first three are removed from the folder: the device that sent them still has its own. The rest stays where it is.
"""

import argparse
import json
import os
import re
import shutil
import tempfile
import zipfile

from . import common as C
from . import slow as SL
from .common import I, say, warn

ART = 'cover art'
# why a rule left a game out (common.board_reason, the pack rules, and the --drop switches), not the clean-up
RULE = re.compile(r'\(-{1,2}drop|\((genre|title|tag): |^multi-pack|multicart', I)
SIDE = re.compile(r'\.(m3u|txt|nfo|png|jpe?g|csv|json)$', I)


def files_in(box):
    """{path inside it with /: size} of the whole files in a received folder (not half-sent ones or notes)."""
    out = {}
    for base, _, files in os.walk(box):
        for f in files:
            rel = os.path.relpath(os.path.join(base, f), box).replace(os.sep, '/')
            if not f.endswith(('.partial', '.part')) and not rel.startswith('_romtools-'):
                try:
                    out[rel] = os.path.getsize(os.path.join(base, f))
                except OSError:
                    pass
    return out


def _contents(path):
    """What makes two game files the same: the zip's files by size and checksum (names aside), else the bytes."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            return sorted((i.file_size, i.CRC) for i in z.infolist() if not i.is_dir() and not re.search(r'\.(cue|gdi|m3u)$', i.filename, I))
    from .clean_discs import file_crc
    return [(os.path.getsize(path), int(file_crc(path), 16))]


def same_game_file(a, b):
    try:
        return os.path.isfile(a) and os.path.isfile(b) and _contents(a) == _contents(b)
    except (OSError, zipfile.BadZipFile):
        return False


def _game(rel):
    """A file's game: its name without folder, extension and disc number."""
    return re.sub(r'\s*\(Disc \d+[^)]*\)', '', os.path.splitext(rel.split('/')[-1])[0], flags=I).lower()


def _add_report_rows(sys_dir, rows, columns):
    path = os.path.join(sys_dir, '_cleanup report.csv')
    old = C.read_csv(path) if os.path.exists(path) else []
    outs = {r['Output'].lower() for r in rows}
    C.write_csv(path + '.part', [r for r in old if (r.get('Output') or '').lower() not in outs] + rows, columns)
    C.replace(path + '.part', path)


class TakeIn:
    def __init__(self, box, only_regions, steps, no_art, versions=False, rules=None):
        self.box, self.only_regions, self.steps, self.no_art = box, only_regions, steps, no_art
        self.versions, self.rules = versions, rules   # rules: the run's arguments when they apply, else None
        self.beside, self.genres = {}, None
        self.files = files_in(box)
        self.out = {}

    def path(self, rel):
        return os.path.join(self.box, *rel.split('/'))

    def result(self, rel, what, as_='', why=''):
        self.out[rel] = {'File': rel, 'Size': self.files[rel], 'Result': what, 'As': as_, 'Why': why}

    def done(self, rel, what, sys_dir, as_='', known=''):
        """Added, or there already: its file leaves the received folder."""
        p, why = self.path(rel), ''
        if what == 'Have' and not SIDE.search(rel) and not (as_ and same_game_file(p, os.path.join(sys_dir, *as_.split('/')[1:]))):
            what, why = 'Rejected', 'the collection already has ' + (known or os.path.splitext(as_.split('/')[-1])[0] if as_ else 'another version of it')
        self.result(rel, what, as_, why)
        os.remove(p)

    def reject(self, rel, why):
        self.result(rel, 'Rejected', why=why)
        os.remove(self.path(rel))

    def rule(self, rel, arcade):
        """The rule that leaves out an arcade set or a hack, or ''."""
        if not self.rules:
            return ''
        if not arcade:
            return 'hack (--drop-hacks)' if self.rules.drop_hacks else ''
        if not C.O.drop_categories:
            return ''
        if self.genres is None:
            from .clean_arcade import genre_list
            self.genres = genre_list()
        name = rel.split('/')[-2] if rel.lower().endswith('.chd') else os.path.splitext(rel.split('/')[-1])[0]   # (a disc goes by its game)
        return C.board_reason(self.genres, [name], name) or ''

    def another_version(self, rel, row, name, sys_dir):
        """Puts a version of a game the collection has beside the one there, under a name that tells them apart."""
        from .clean_roms import COLUMNS, safe_name
        leaf = rel.split('/')[-1]
        base, ext = os.path.splitext(leaf)
        m = re.search(r'\s*\(Disc \d+[^)]*\)', base, I)
        disc = m.group(0) if m else ''
        game = base.replace(disc, '') if disc else base
        k = _game(rel)
        if k not in self.beside:
            taken = {_game(x) for x in os.listdir(sys_dir)}
            region = row.get('Region') or ''
            tags = [t for t in re.findall(r'\(([^)]+)\)', row.get('NoIntro') or '') if t != region]
            tries = [game] + [f'{game} ({t})' for t in [region] + ([', '.join([x for x in [region] + tags if x])] if tags else []) if t and f'({t})' not in game]
            tries += [f'{game} (Version {n})' for n in range(2, 100)]
            self.beside[k] = safe_name(next(t for t in tries if safe_name(t).lower() not in taken)), []
        new, files = self.beside[k]
        dst = os.path.join(sys_dir, new + disc + ext.lower())
        SL.copy(self.path(rel), dst + '.part')
        C.replace(dst + '.part', dst)
        files.append(os.path.basename(dst))
        r = {'Action': 'kept (version)', 'Reason': 'another version, from another device', 'Source': self.path(rel), 'Output': dst,
             'NoIntro': row.get('NoIntro') or '', 'Region': row.get('Region') or ''}
        _add_report_rows(sys_dir, [r], COLUMNS)
        self.done(rel, 'Added', sys_dir, name + '/' + os.path.basename(dst))
        return r

    # Arcade sets go by their set names, and hacks were made and named by these tools: put in place as they are
    def as_they_are(self, name, sys_dir, rels, arcade):
        from .clean_arcade import COLUMNS as ARCADE_COLUMNS
        from .clean_roms import COLUMNS
        rows = []
        for rel in SL.each(rels, len(rels), 'Adding', 'files'):   # (thousands of hacks take minutes)
            inside = rel.split('/')[1:]
            dst = os.path.join(sys_dir, *inside)
            if os.path.exists(dst):
                self.done(rel, 'Have', sys_dir, rel)
                continue
            why = self.rule(rel, arcade)
            if why:
                self.reject(rel, why)
                continue
            if rel.lower().endswith('.zip'):
                try:
                    with zipfile.ZipFile(self.path(rel)) as z:
                        bad = SL.bad_in(z, os.path.basename(rel))
                except (OSError, zipfile.BadZipFile):
                    bad = 'it'
                if bad is not None:
                    self.result(rel, 'Left out', why='a damaged zip')
                    continue
            C.mkdir(os.path.dirname(dst))
            SL.copy(self.path(rel), dst + '.part')
            C.replace(dst + '.part', dst)
            if arcade and dst.lower().endswith('.zip'):
                rows.append({'Game': os.path.splitext(inside[-1])[0], 'Set': os.path.splitext(inside[-1])[0], 'Emulator': inside[0], 'Action': 'kept',
                             'Reason': 'from another device', 'Output': dst})
            elif not arcade and not SIDE.search(rel):
                rows.append({'Action': 'kept (hack)', 'Reason': 'from another device', 'Source': self.path(rel), 'Output': dst})
            self.done(rel, 'Added', sys_dir, '/'.join([name] + inside))
        if rows:
            _add_report_rows(sys_dir, rows, ARCADE_COLUMNS if arcade else COLUMNS)

    def system(self, name, sys_):
        from . import clean_discs, clean_roms
        from .update import DISC, folder
        sys_dir = folder(sys_)
        mine = [f for f in sorted(self.files) if f.split('/')[0].lower() == name.lower()]
        art = [f for f in mine if ART in f.lower().split('/')[1:-1]]
        games = [f for f in mine if f not in art]
        report = os.path.join(sys_dir, '_cleanup report.csv')
        if not os.path.exists(report):
            if sys_ != 'ARCADE':
                known = next((s for s in (clean_discs.SYSTEMS if sys_ in DISC else clean_roms.SYSTEMS) if s['Name'] == sys_), {})
                if os.path.isdir(sys_dir) and os.listdir(sys_dir) or [p for p in list(known.get('Sources', [])) + C.extra_sources(sys_) if os.path.exists(p)]:
                    for f in mine:   # (made now, it would never be built from the sets this computer has for it)
                        self.result(f, 'Waiting', why=f'{name} is not built here yet: build it, and these are added to it')
                    return False
            C.mkdir(sys_dir)
            if sys_ != 'ARCADE':
                C.write_csv(report, [], clean_roms.COLUMNS)
        if sys_ == 'ARCADE':
            from .clean_arcade import naomi_disc
            ok = [f for f in games if len(f.split('/')) > 2 and f.split('/')[1] in C.ARCADE_PARTS.values() and (f.lower().endswith('.zip') or naomi_disc(f) and len(f.split('/')) == 4)]
            for f in games:
                if f not in ok:
                    self.result(f, 'Left out', why='not an arcade set')
            self.as_they_are(name, sys_dir, ok, True)
        else:
            hacks = [f for f in games if len(f.split('/')) > 2 and f.split('/')[1].lower() == 'hacks']
            self.as_they_are(name, sys_dir, hacks, False)
            self.add([f for f in games if f not in hacks], name, sys_, sys_dir, report)
        self.art(art, name, sys_dir)
        return True

    def add(self, games, name, sys_, sys_dir, report):
        from .clean_roms import rel_out
        from .update import DISC
        real = [f for f in games if not SIDE.search(f)]
        before = {x.lower() for x in os.listdir(sys_dir)}
        if real:
            with tempfile.TemporaryDirectory() as tmp:
                code = self.steps.run_code(f'Add {name}', 'clean-discs' if sys_ in DISC else 'clean-roms',
                                           ['--mode', 'add', '--only', sys_, '--quick-add', '--only-missing', '--report-dir', tmp] + (['--only-regions'] if self.only_regions else []))
                plan_file = os.path.join(tmp, f'{sys_}.csv')
                plan = C.read_csv(plan_file) if os.path.exists(plan_file) else []
            if code or not plan:
                for f in real:
                    self.result(f, 'Waiting', why='adding it failed; see the log' if code else 'no game was found inside it')
                return
            key = lambda p: os.path.normcase(os.path.abspath(p))
            now, planned, by_leaf = {}, {}, {}
            for r in C.read_csv(report):
                if r.get('Action', '').startswith('kept') and r.get('Output'):
                    now[key(r['Source'])] = r
            for r in plan:
                planned.setdefault(key(r['Source']), []).append(r)
                by_leaf[os.path.basename(r['Source']).lower()] = r

            def there(r):
                return name + '/' + rel_out(r['Output'], sys_dir).replace(os.sep, '/')

            have = [r for r in now.values() if os.path.isfile(os.path.join(sys_dir, rel_out(r['Output'], sys_dir)))]
            for f in real:
                k = key(self.path(f))
                if k in now and os.path.isfile(os.path.join(sys_dir, rel_out(now[k]['Output'], sys_dir))) and os.path.basename(there(now[k])).lower() not in before:
                    self.done(f, 'Added', sys_dir, there(now[k]))
                    continue
                rows = planned.get(k, [])
                row = next((r for r in rows if r['Action'].startswith('kept')), rows[0] if rows else None)
                if not row:
                    self.result(f, 'Left out', why='not a game these tools know how to add')
                    continue
                if row['Reason'].startswith('region not ticked'):
                    self.reject(f, row['Reason'])
                    continue
                mine = row
                if not row['Action'].startswith('kept'):
                    m = re.match(r'^(?:other version of|identical copy of|another copy of) (.+)$', row['Reason'])
                    if row['Action'] == 'failed' or not (m or row['Reason'].startswith('you have another version')):
                        if self.rules and row['Action'] != 'failed' and RULE.search(row['Reason']):
                            self.reject(f, row['Reason'])
                        else:
                            self.result(f, 'Waiting' if row['Action'] == 'failed' else 'Left out', why=row['Reason'])
                        continue
                    row = by_leaf.get(m.group(1).lower(), row) if m else row
                # its own output, else the version of the game the collection has
                title = C.to_key(re.sub(r'\s*\(.*$', '', os.path.splitext(os.path.basename(row.get('Output') or f))[0]))
                own = [r for r in have if row.get('Output') and there(r).lower() == there(row).lower()]
                same = own or [r for r in have if C.to_key(re.sub(r'\s*\(.*$', '', os.path.splitext(os.path.basename(r['Output']))[0])) == title]
                if self.versions:   # (another version of it may go by a title of its own)
                    same += [r for r in have if r not in same and (C.to_key(_game(there(r)).split(' (')[0]) == C.to_key(_game(f).split(' (')[0]) or r.get('NoIntro') and r.get('NoIntro') == mine.get('NoIntro'))]
                exact = next((r for r in same if same_game_file(self.path(f), os.path.join(sys_dir, rel_out(r['Output'], sys_dir)))), None)
                if self.versions and same and not exact:
                    have.append(self.another_version(f, mine, name, sys_dir))
                    continue
                self.done(f, 'Have', sys_dir, there(exact or same[0]) if same else '', (same[0].get('NoIntro') or '') if same else '')
        settled = {_game(f) for f in real if self.out.get(f, {}).get('Result') in ('Added', 'Have', 'Rejected')}
        for f in games:
            if SIDE.search(f):
                new, discs = self.beside.get(_game(f), ('', []))
                if new and len(discs) > 1 and f.lower().endswith('.m3u'):
                    with open(os.path.join(sys_dir, new + '.m3u'), 'w', encoding='utf-8', newline='') as m3u:
                        m3u.write(''.join(x + os.linesep for x in sorted(discs)))
                if _game(f) in settled or not real:
                    self.done(f, 'Have', sys_dir)
                else:
                    self.result(f, 'Left out', why='not a game')

    def art(self, art, name, sys_dir):
        """Cover art that came along: put beside its game, under the game's name here, when there is none yet."""
        if self.no_art:
            for f in art:
                self.result(f, 'Left out', why='cover art is off')
                os.remove(self.path(f))
            return
        as_ = {}
        for r in self.out.values():
            if r['Result'] in ('Added', 'Have') and r['As'] and not SIDE.search(r['File']):
                as_.setdefault(('/'.join(r['File'].split('/')[:-1]).lower(), _game(r['File'])), r['As'])
        refused = {('/'.join(r['File'].split('/')[:-1]).lower(), _game(r['File'])): r['Why'] for r in self.out.values() if r['Result'] == 'Rejected'}
        for f in art:
            parts = f.split('/')
            if ('/'.join(parts[:-2]).lower(), _game(f)) in refused:
                self.result(f, 'Rejected', why=refused[('/'.join(parts[:-2]).lower(), _game(f))])
                os.remove(self.path(f))
                continue
            where = '/'.join(parts[:-2])   # (Cover Art is in the folder of its games)
            to = as_.get((where.lower(), _game(f)))
            folder_, game = (to.rsplit('/', 1)[0], re.sub(r'\s*\(Disc \d+[^)]*\)', '', os.path.splitext(to.rsplit('/', 1)[1])[0])) if to else (where, os.path.splitext(parts[-1])[0])
            inside = [x for x in folder_.split('/')[1:]]
            d = os.path.join(sys_dir, *inside)
            dst = os.path.join(d, 'Cover Art', game + '.png')
            there = to or any(os.path.isfile(os.path.join(d, game + e)) for e in ('.zip', '.chd', '.cso', '.rvz', '.wia', '.gcz', '.ciso', '.7z'))
            if not there:
                self.result(f, 'Left out', why='its game is not in the collection')
                continue
            if f.lower().endswith('.png') and not os.path.exists(dst):
                C.mkdir(os.path.dirname(dst))
                SL.copy(self.path(f), dst)
            self.result(f, 'Have', '/'.join([name] + inside + ['Cover Art', game + '.png']))
            os.remove(self.path(f))


def add_parser(sub):
    p = sub.add_parser('take-in', help='Add games that came from another of your devices (the host and remote pull use this).',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--box', required=True, help='The folder the games are in: <folder>/<system folder>/<game>.')
    p.add_argument('--results', help='Where to write what happened to each file (JSON).')
    p.add_argument('--everything', action='store_true', help='Add every game the collection is missing: the rules given only go to its missing-games lists.')
    p.add_argument('--only-regions', action='store_true', help='Turn down games of regions that are not in the region order.')
    p.add_argument('--other-versions', action='store_true', help='Keep a version of a game the collection has in another version or region too, beside it.')
    p.add_argument('--no-art', action='store_true', help='No cover art.')
    p.add_argument('--target', help='Where the collection is (default: the one you chose).')
    add_rules(p)
    p.set_defaults(func=run)
    return p


def add_rules(p):
    """The rule and database switches of a run."""
    C.add_region_args(p)
    for flag in ('hacks', 'translations', 'prototypes', 'unlicensed', 'homebrew'):
        p.add_argument(f'--drop-{flag}', action='store_true', help=f'Leave out {flag}.')
    C.add_keep_args(p)
    p.add_argument('--no-zip', action='store_true', help='Copy ROM files as they are instead of zipping them.')
    C.add_dat_args(p)


def run(a):
    from .update import ALL, Steps, folder, rule_switches
    C.require_target(a.target)
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    order = C.apply_region_options(a)
    box = os.path.abspath(a.box)
    if not os.path.isdir(box):
        raise SystemExit(f'No folder at {box}')
    os.environ['ROM_ACQUIRED'] = box   # what the add reads, this run only
    os.environ['ROM_ACQUIRED_EXACT'] = '1'   # (laid out like a collection: nothing else in it is searched)
    rules = rule_switches(a, order)
    plain = [x for x in rules if not x.startswith('--drop-')]

    class Quiet(Steps):
        def run_code(self, title, command, args):
            before = len(self.failures)
            self.run(title, command, args)
            return len(self.failures) > before
    t = TakeIn(box, a.only_regions, Quiet(plain if a.everything else rules, a.refresh_dats), a.no_art,
               a.other_versions, None if a.everything else a)
    names = {os.path.basename(folder(s)).lower(): s for s in ALL}
    present, added = [], []
    for n in dict.fromkeys(f.split('/')[0] for f in sorted(t.files) if '/' in f):
        s = names.get(n.lower())
        if s and s not in present:
            present.append(s)
            if t.system(os.path.basename(folder(s)), s) and any(r['Result'] == 'Added' and r['File'].split('/')[0].lower() == n.lower() for r in t.out.values()):
                added.append(s)
    for f in t.files:
        if f not in t.out:
            t.result(f, 'Left out', why='not in a system folder')
    for base, _, files in os.walk(box, topdown=False):   # empty folders left behind
        if base != box and not os.listdir(base):
            os.rmdir(base)
    lists = [s for s in added if s != 'ARCADE']
    if lists:
        Steps(rules, False).run('Missing games', 'find-missing', ['--only', ','.join(lists), '--no-add'])
    if added and not a.no_art:
        art = [x for s in added for x in (C.ARCADE_PARTS if s == 'ARCADE' else [s])]
        Steps(rules, False).run('Cover art', 'cover-art', ['--only', ','.join(art)])
    if a.results:
        with open(a.results + '.part', 'w', encoding='utf-8') as f:
            json.dump(list(t.out.values()), f, ensure_ascii=False, indent=1)
        C.replace(a.results + '.part', a.results)
    count = lambda w: sum(1 for r in t.out.values() if r['Result'] == w and ART not in r['File'].lower() and not SIDE.search(r['File']))
    say(f"Taken in: {count('Added')} added, {count('Have')} already in the collection, {count('Rejected')} rejected, {count('Left out')} left out, {count('Waiting')} waiting.")
    for r in t.out.values():
        if r['Result'] in ('Rejected', 'Left out', 'Waiting') and ART not in r['File'].lower():
            say(f"  {r['Result']}: {r['File']} ({r['Why']})")
    return 0
