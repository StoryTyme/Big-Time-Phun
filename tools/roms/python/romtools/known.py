"""What these tools know of a file that is looked at: which game it is, where else it is, and why it isn't in the collection. For the Files
window (fileswin.py). It only reads, and keeps what it read until the file it came from changes. Not for the window's own thread."""

import gzip
import json
import os
import re
import threading
import zipfile
import zlib

from . import common as C

I = re.I
INDEX = os.path.join(C.USER_DIR, 'cold storage index.json.gz')
NOT_A_GAME = re.compile(r'\.(png|jpe?g|gif|webp|bmp|xml|txt|csv|json|cfg|opt|ini|dat|db|srm|sav|sra|eep|fla|mpk|state\d*|auto|rtc|mcr|mcd|lpl|log|nfo|pdf|mp4|dll|exe)$', I)
MADE = {   # what these tools leave in a collection, by name
    '_cleanup report.csv': 'Every file that was looked at for this system, and what became of it.',
    '_missing games.csv': 'The games of this system that are not in your collection yet.',
    '_missing games (skipped).csv': 'Missing games that were left out on purpose.',
    '_missing games history.csv': 'What came off your missing list, and when.',
    '_acquired games.csv': 'The games that were added from your folder with games you got.',
    '_found games.csv': 'Missing games that were found in your folders.',
    '_hacks.csv': 'The ROM hacks of this system: where each came from and which game it was made for.',
    '_cover art report.csv': 'Which box art was found, and which was not.',
    '_top games.csv': 'The top games of this system.',
    '_unknown files.txt': 'Files that could not be recognised.',
    '_export picks.csv': 'The games you picked for your devices.',
    '_export always.csv': 'The games that always go along to your devices.'}


def remembered():
    """{archive: {Is: [size, changed], Files}} from last time: reading what is in all of them can take a minute."""
    try:
        with gzip.open(INDEX, 'rt', encoding='utf-8') as f:
            x = json.load(f)
        return {k: v for k, v in x.items() if isinstance(v, dict) and isinstance(v.get('Files'), list)}
    except (OSError, EOFError, ValueError, AttributeError, zlib.error):
        return {}


def remember(x):
    try:
        C.mkdir(os.path.dirname(INDEX))
        with gzip.open(INDEX + '.part', 'wt', encoding='utf-8', compresslevel=3) as f:
            json.dump(x, f)
        C.replace(INDEX + '.part', INDEX)
    except OSError:
        pass   # (read again next time)


def stem(name):
    return os.path.splitext(name)[0]


def key(name):
    """A game's name, whatever a device made of it: its dots, spaces and odd letters don't count."""
    return re.sub(r'[\W_]+', '', stem(name).lower())


def made_by_us(name):
    low = name.lower()
    return MADE.get(low) or ('Made by these tools.' if re.match(r'^_(export|cleanup|missing|romtools|acquired|boffo)', low) else '')


def arcade_title(row):
    """'Metal Slug 6', for a row of the arcade report."""
    from .picklists import title_of
    return C.move_article(title_of((row.get('Game') or '') + '.x'))


def regions(name):
    """The regions a file name tells: 'Ristar (USA, Europe).zip' -> 'USA, Europe'."""
    known = {r.lower(): r for r in C.KNOWN_REGIONS}
    for t in re.findall(r'\(([^()]*)\)', name):
        got = [known.get(x.strip().lower()) for x in t.split(',')]
        if got and all(got):
            return ', '.join(got)
    return ''


def inside(path, most=3):
    """What a zip holds: 'Ristar (USA, Europe).md, 2.1 MB', or ''."""
    from .pickwin import size_text
    if not path.lower().endswith('.zip'):
        return ''
    try:
        with zipfile.ZipFile(path) as z:
            have = [i for i in z.infolist() if not i.is_dir()]
    except (OSError, zipfile.BadZipFile, ValueError, NotImplementedError):
        return ''
    text = ', '.join(f'{os.path.basename(i.filename)} ({size_text(i.file_size)})' for i in have[:most])
    return text + (f' and {len(have) - most:,} more' if len(have) > most else '') if have else 'nothing'


def games_in(folder, deep=2):
    """{key: name} of the games in a system's folder, and in the folders in it."""
    from .export_roms import ART_DIRS
    out, todo, skip = {}, [(folder, 0)], {x.lower() for x in ART_DIRS} | {'cover art', 'saves', 'states'}
    while todo:
        d, n = todo.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    if e.name[:1] in '._' or NOT_A_GAME.search(e.name):
                        continue
                    if not e.is_dir():
                        out.setdefault(key(e.name), e.name)
                    elif e.name.lower() not in skip:
                        out.setdefault(key(e.name + '.x'), e.name)   # (a disc game in a folder of its own)
                        if n + 1 < deep:
                            todo.append((os.path.join(d, e.name), n + 1))
        except OSError:
            continue
    return out


class Known:
    """target: the collection. devices: [(name, its folder, its kind)]. cold: the cold storage folder."""
    def __init__(self, target='', devices=(), cold=''):
        self.target, self.devices, self.cold = os.path.normpath(target) if target else '', [(n, os.path.normpath(p), k) for n, p, k in devices], cold
        self.kept, self.lock, self.stop, self.archives = {}, threading.RLock(), False, None   # (archives: None: not asked for yet; False: being read)

    def again(self):
        """Looks at everything anew (the reports stay: they are read again only when they changed)."""
        with self.lock:
            self.kept = {k: v for k, v in self.kept.items() if k[0] == 'report'}

    def once(self, k, f):
        with self.lock:
            if k not in self.kept:
                self.kept[k] = f()
            return self.kept[k]

    # ---- where something is
    def system(self, d):
        """('Mega Drive', what is below it) for a folder or file in the collection, or ('', '')."""
        if not self.target or not d or not C.under(d, self.target) or C.same_path(d, self.target):
            return '', ''
        parts = os.path.relpath(d, self.target).split(os.sep)
        return parts[0], os.sep.join(parts[1:])

    def folders_of(self, n):
        """Where a device has each system: {'Mega Drive': [folder...]}; {} when it is not there now."""
        from . import export_roms as E
        name, p, kind = self.devices[n]

        def find():
            try:
                return E.device_folders(p, kind) if os.path.isdir(p) else {}
            except (OSError, SystemExit, KeyError, ValueError):
                return {}
        return self.once(('folders', n), find)

    def on_device(self, d):
        """(the device's name, 'Mega Drive') for a folder or file on a saved device, or ('', '')."""
        for n, (name, p, _) in enumerate(self.devices):
            if C.same_path(d, p) or C.under(d, p):
                for system, fs in self.folders_of(n).items():
                    if any(C.same_path(d, f) or C.under(d, f) for f in fs):
                        return name, system
        return '', ''

    def have(self, system):
        """The games of a system in the collection: {key: name}."""
        return self.once(('have', system), lambda: games_in(os.path.join(self.target, system))) if self.target and system else {}

    def devices_with(self, system):
        """[(a device that is there now, its games of a system)]"""
        return [(name, self.once(('on', n, system), lambda n=n: {k: v for f in self.folders_of(n).get(system, []) for k, v in games_in(f).items()}))
                for n, (name, _, _) in enumerate(self.devices) if self.folders_of(n).get(system)]

    # ---- the reports
    def report(self, system):
        """{file in the system's folder, lower case: its row} of what was kept."""
        from .clean_roms import rel_out
        d = os.path.join(self.target, system)
        p = os.path.join(d, '_cleanup report.csv')
        try:
            t = os.path.getmtime(p)
        except OSError:
            return {}

        def read():
            out = {}
            for r in C.read_csv(p):
                o = r.get('Output') or ''
                if o and (r.get('Action') or '').startswith('kept'):
                    rel = os.sep.join(re.split(r'[\\/]', o)[-2:]) if 'Set' in r else rel_out(o, d)
                    out[rel.lower()] = r
            return out
        k = ('report', system, self.target)
        with self.lock:
            if self.kept.get(k, (0,))[0] != t:
                self.kept[k] = t, read()
            return self.kept[k][1]

    def hacks(self, system):
        """{file name in lower case: the game it was made for} of the hacks added to a system."""
        p = os.path.join(self.target, system, '_hacks.csv')
        return self.once(('hacks', system), lambda: {re.split(r'[\\/]', r.get('File') or '')[-1].lower(): r.get('Base') or '' for r in C.read_csv(p)} if os.path.isfile(p) else {})

    def became(self, path):
        """What the last runs did with a file you have: '' (never looked at), 'In your collection', or why not."""
        from . import cold_storage as S
        rows, names, _ = self.once(('rows',), S._rows)
        r = rows.get(os.path.normcase(path))
        if not r:
            return ''
        why = self.once(('why', os.path.normcase(path)), lambda: S._why_not(r, names, root=self.target))
        return 'Not added yet' if why == S.ADD_FIRST else 'Not in: ' + why if why else 'In your collection'

    def titles(self, d, names):
        """{name: the game's title} of the arcade games in a folder of the collection or a device: their files have short names ('mslug6.zip')."""
        system, rest = self.system(d)
        if system:
            rows = self.report(system)
            got = {n: rows.get(os.path.join(rest, n).lower()) for n in names}
        else:
            system = self.on_device(d)[1] if self.target else ''
            by = {os.path.basename(k): r for k, r in self.report(system).items()} if system else {}
            got = {n: by.get(n.lower()) for n in names}
        out = {n: arcade_title(r) for n, r in got.items() if r and 'Set' in r}
        return {n: t for n, t in out.items() if t and t.lower() != stem(n).lower()}

    # ---- for a whole list
    def where(self, d, names):
        """(what the column is called, {name: where else it is}) for the files and folders of one folder; ('', {}) when there is nothing to tell."""
        system, rest = self.system(d)
        if system:
            if 'cover art' in rest.lower().split(os.sep):
                return '', {}
            on = self.devices_with(system)
            out = {n: made_by_us(n) and 'made by these tools' or ', '.join(dev for dev, games in on if key(n) in games and not NOT_A_GAME.search(n)) for n in names}
            return ('On your devices' if on else 'Where else'), {n: t for n, t in out.items() if t}
        dev, system = self.on_device(d)
        if system and self.target:
            have = self.have(system)
            return 'In your collection', {n: 'Yes' if key(n) in have else 'No' for n in names if not NOT_A_GAME.search(n) and not n.startswith(('.', '_'))} if have else {}
        if dev or C.same_path(d, self.target or '-'):
            return '', {}
        out = {n: self.became(os.path.join(d, n)) for n in names}
        out = {n: t for n, t in out.items() if t}
        return ('Your collection', out) if out else ('', {})

    # ---- for one file
    def about(self, path):
        """{Title, Rows: [(what, text, 'good', 'bad' or '')], Picture} of a file."""
        name = os.path.basename(path)
        out = {'Title': name, 'Rows': [], 'Picture': ''}
        add = lambda what, text, how='': text and out['Rows'].append((what, text, how))
        if re.search(r'\.(png|gif|jpe?g|webp|bmp)$', name, I):
            out['Picture'] = path
            return out
        ours = made_by_us(name)
        if ours:
            out['Title'] = stem(name).lstrip('_')
            add('What it is', ours)
            return out
        system, rel = self.system(path)
        if system and rel:
            self.game(system, rel, path, out, add)
            return out
        dev, system = self.on_device(path)
        if system and not NOT_A_GAME.search(name):
            add('On', f'{dev}, {system}')
            add('Region', regions(name))
            same = self.have(system).get(key(name))
            add('Collection', 'You have it' if same else 'Not in your collection', 'good' if same else 'bad')
            out['Picture'] = self.art(system, same) if same else ''
        elif not dev:
            text = self.became(path)
            add('Collection', text, 'good' if text == 'In your collection' else 'bad' if text else '')
            add('Region', regions(name))
        add('Inside', inside(path))
        return out

    def art(self, system, rel):
        from .coverart_view import find
        return find(self.target, system, rel)

    def game(self, system, rel, path, out, add):
        from . import genres as G, nextup as N, picklists as P
        r, name, hack = self.report(system).get(rel.lower()) or {}, os.path.basename(rel), bool(re.search(r'(^hacks[\\/]|\(hack\))', rel, I))
        arcade = 'Set' in r
        title = P.title_of((r.get('Game') if arcade else name) + ('.x' if arcade else '')) or stem(name)
        out['Title'] = C.move_article(title)
        if NOT_A_GAME.search(name):
            out['Title'] = name
            return
        row = N._row(system, title, Name=r.get('Set') or stem(name), Type='Hack' if hack else 'Game', Year=r.get('Year') or '', Said=r.get('Genre') or '' if arcade else '')
        try:
            N.details(row)
        except (Exception, SystemExit):
            pass   # (no lists to look it up in: the rest is still worth showing)
        add('System', system + (f", {r['Emulator']}" if r.get('Emulator') else ''))
        if hack:
            add('Made for', self.hacks(system).get(name.lower(), ''))
        if not arcade and not hack:
            try:
                from . import altnames as AN   # (still being read: the windows ask again once they are there)
                add('Also called', ', '.join(AN.others(system, r.get('NoIntro') or '', name, region=r.get('Region') or '')))
            except Exception:   # (no databases to look in)
                pass
        add('Region', r.get('Region') or regions(name))
        add('Genre', ', '.join(x for x in (row['Genre'], row['Year']) if x))
        add('Rated', f"{row['Rating']} of 5" if row.get('Rating') else '')
        if not arcade and not hack and r:
            add('Database', f"Listed as {r['NoIntro']}" if r.get('NoIntro') else 'Not listed there', 'good' if r.get('NoIntro') else '')
        on = [dev for dev, games in self.devices_with(system) if key(name) in games]
        add('On', ', '.join(on), 'good')
        add('Cold storage', self.in_cold(system, [name] + [x for x in re.split(r'\s*;\s*', r.get('Source') or r.get('Sources') or '') if x]))
        add('Came from', r.get('Source') if r.get('Source') and not C.under(r['Source'], C.WORK_ROOT or '-') else '')
        add('Inside', inside(path))
        out['Picture'] = self.art(system, rel)

    # ---- cold storage
    def in_cold(self, system, files):
        """The archives in cold storage that have one of these files, or ''. Reading what is in them can take a while: that goes on beside it."""
        if self.archives is None and self.cold:
            self.archives = False
            threading.Thread(target=self.read_cold, daemon=True).start()
        if self.archives is False:
            return 'looking...'
        index = self.archives or {}
        got = []
        for f in files:
            for s, a in index.get(re.split(r'[\\/]', f)[-1].lower(), ()):
                if s in ('', system) and a not in got:
                    got.append(a)
        return ', '.join(got[:3]) + (f' and {len(got) - 3} more' if len(got) > 3 else '')

    def read_cold(self):
        out = {}
        try:
            self.look_in_cold(out)
        finally:
            self.archives = out

    def look_in_cold(self, out):
        """{file name in lower case: [(system or '', archive)]} of every archive in the cold storage folder."""
        from . import cold_storage as S
        root = self.cold
        if not os.path.isdir(root):
            return
        seven, were, now = C.seven_zip(), remembered(), {}
        for d, dirs, files in os.walk(root):
            for f in files:
                if self.stop:
                    return
                p = os.path.join(d, f)
                if not re.search(r'\.(zip|7z|boffo)$', f, I) or not f.lower().endswith('.zip') and not seven:
                    continue
                try:
                    st = os.stat(p)
                    old = were.get(p) or {}
                    if [st.st_size, st.st_mtime] == old.get('Is'):
                        now[p] = old
                    else:   # (new, or changed)
                        now[p] = {'Is': [st.st_size, st.st_mtime], 'Files': self.in_archive(S, p, seven)}
                except (OSError, RuntimeError, ValueError, zipfile.BadZipFile, NotImplementedError):
                    continue
                shown = os.path.relpath(p, root)
                for n, s in now[p]['Files']:
                    have = out.setdefault(n, [])
                    if (s, shown) not in have:
                        have.append((s, shown))
        if now != were:
            remember(now)

    @staticmethod
    def in_archive(S, p, seven):
        """[[file name in lower case, its system or '']] of one archive."""
        own, of, out = C.acquired_system(stem(os.path.basename(p))), {}, []
        for n in S.list_archive(p, seven):
            d, _, leaf = n.rpartition('/')
            if d not in of:
                of[d] = next((x for x in map(C.acquired_system, d.split('/')) if x), '') or own
            out.append([leaf, of[d]])
        return out
