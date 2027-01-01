"""The themes you downloaded, sent along with an export: looks for a device's own menu. Each is known by what is inside it, goes where that device keeps
its themes, and never replaces one that is there. Nothing is downloaded, and no device's settings are changed: you pick the theme on the device."""
import copy
import json
import os
import posixpath
import re
import shutil
import stat
import tempfile
import zipfile

from . import common as C
from . import deck as DK
from . import remote as RM
from . import slow as SL
from .common import say, warn

# What each device takes: the sort of theme, its folder (from the destination; None: looked up), and where to pick one
TAKES = {'Onion': ('onion', 'Themes', 'in the Themes app'),
         'MustardOS': ('muos', 'ARCHIVE', 'after Archive Manager has installed it, in Theme Picker'),
         'BananaOS': ('banana', 'banana/themes', 'in Settings > Look & sound > Theme'),
         'AmberELEC': ('es', None, 'in Main menu > UI settings, after a restart'),
         'Knulli': ('es', 'themes', 'in Main menu > User interface settings, after a restart'),
         'Batocera': ('es', 'themes', 'in Main menu > User interface settings, after a restart'),
         'EmuDeck': ('es-de', None, 'in ES-DE, Main menu > UI settings, after ES-DE is started again'),
         'RetroDECK': ('es-de', None, 'in ES-DE, Main menu > UI settings, after ES-DE is started again')}
MADE_FOR = {'onion': 'Onion', 'muos': 'MustardOS', 'banana': 'BananaOS', 'es': 'Knulli, Batocera or AmberELEC', 'es-de': 'ES-DE on a Steam Deck'}
# A folder with one of these names in your themes folder: what is in it goes only to that device
FOLDERS = {'onion': {'Onion'}, 'onionos': {'Onion'}, 'mustardos': {'MustardOS'}, 'muos': {'MustardOS'}, 'bananaos': {'BananaOS'}, 'amberelec': {'AmberELEC'}, 'knulli': {'Knulli'},
           'batocera': {'Batocera'}, 'emudeck': {'EmuDeck'}, 'retrodeck': {'RetroDECK'}, 'es-de': {'EmuDeck', 'RetroDECK'}, 'steam deck': {'EmuDeck', 'RetroDECK'}}
AMBER = '/storage/.config/emulationstation'
JUNK = re.compile(r'(^|/)(\.git[^/]*|__MACOSX|\.DS_Store|\._[^/]*|Thumbs\.db|desktop\.ini)(/|$)', re.I)
NONE = 'no theme found in it'
PACKED = ('.7z', '.rar', '.tar', '.gz', '.xz')


class Theme:
    """kind: what it is for. tops: what it is made of there, in the order it is sent: [(name, [(where from, path in it ('': a file itself), size)])]. The last one
    shows that it is there. only: the devices it is for, when its folder says so."""

    def __init__(self, path, kind, name, tops, only=None):
        self.path, self.kind, self.name, self.tops, self.only = path, kind, name, tops, only
        self.size = sum(size for _, files in tops for _, _, size in files)


def plain_name(name):
    """GitHub's downloads are named after their branch."""
    return re.sub(r'-(main|master)$', '', name, flags=re.I).strip(' .') or name


def read_json(data):
    """A theme's JSON, which may hold comments and commas too many; None when it is no such thing."""
    text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda m: m[1] or '', data.decode('utf-8-sig', 'replace'), flags=re.S)
    text = re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])', lambda m: m[1] or '', text)
    try:
        d = json.loads(text)
    except (ValueError, RecursionError):
        return None
    return d if isinstance(d, dict) else None


def is_onion(d):
    return bool(d) and 'launch' not in d and bool({'title', 'hint', 'list', 'grid', 'batteryPercentage', 'hideLabels', 'currentpage', 'total'} & set(d))   # (an app has a config.json too)


def is_banana(d):
    return bool(d) and bool({'accent', 'colors', 'screens', 'background', 'icons', 'fonts'} & set(d)) and not is_onion(d)


class Tree:
    """A folder or a zip, read the same way. names: {path in it: size}."""

    def __init__(self, path):
        self.path, self.zip, self.names = path, None, {}
        if os.path.isdir(path):
            for d, dirs, files in os.walk(path):
                dirs[:] = [x for x in dirs if not JUNK.search(x) and not os.path.islink(os.path.join(d, x))]
                for f in files:
                    p = os.path.join(d, f)
                    rel = os.path.relpath(p, path).replace(os.sep, '/')
                    if not JUNK.search(rel) and not os.path.islink(p):
                        self.names[rel] = os.path.getsize(p)
            return
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                n = i.filename.replace('\\', '/')
                if n.endswith('/') or JUNK.search(n):
                    continue
                if n.startswith('/') or ':' in n or '..' in n.split('/') or '\0' in n:
                    raise ValueError('has file names that point outside it, so it is not used')
                if stat.S_ISLNK(i.external_attr >> 16):
                    continue
                if i.flag_bits & 1:
                    raise ValueError('is locked with a password')
                self.names[n] = i.file_size
                self.zip = self.zip or {}
                self.zip[n] = i.filename

    def read(self, name):
        if self.names[name] > 4 << 20:
            return b''
        if self.zip is None:
            with open(os.path.join(self.path, *name.split('/')), 'rb') as f:
                return f.read()
        with zipfile.ZipFile(self.path) as z:
            return z.read(self.zip[name])

    def at(self, name):
        return (self.path, self.zip[name]) if self.zip else os.path.join(self.path, *name.split('/'))

    def below(self, folder):
        """The files in one of its folders ('': all)."""
        pre = folder + '/' if folder else ''
        return [(self.at(n), n[len(pre):], size) for n, size in self.names.items() if n.startswith(pre)]


def in_tree(path, only):
    """The themes in a folder or zip, at most two folders down (a download's own folder, or one you sort them in)."""
    t, out, taken = Tree(path), [], []
    own = plain_name(os.path.basename(path) if t.zip is None else os.path.splitext(os.path.basename(path))[0])
    for n in sorted(t.names, key=lambda n: (n.count('/'), n.lower())):
        d, _, f = n.rpartition('/')
        if d.count('/') + bool(d) > 2 or any(d == x or x == '' or d.startswith(x + '/') for x in taken):
            continue
        low, name = f.lower(), plain_name(d.rpartition('/')[2]) if d else own
        if low in ('capabilities.xml', 'theme.xml'):
            if low == 'theme.xml' and (d + '/' if d else '') + 'capabilities.xml' in t.names:
                continue
            kind = 'es-de' if low == 'capabilities.xml' else 'es'
        elif low == 'config.json' and is_onion(read_json(t.read(n))):
            kind = 'onion'
            if t.zip is not None:   # (Onion takes them zipped, several in one too)
                f = os.path.basename(path)
                return [Theme(path, kind, os.path.splitext(f)[0], [(f, [(path, '', os.path.getsize(path))])], only)]
        elif low.endswith('.json') and low != 'config.json' and is_banana(read_json(t.read(n))):
            stem = f[:-5]
            beside = (d + '/' if d else '') + stem
            files = t.below(beside) or (t.below(d) if name.lower() == stem.lower() else [])   # (its pictures: in a folder of its name beside it, or it lies in that folder itself)
            out.append(Theme(path, 'banana', stem, [(stem, files)] * bool(files) + [(f, [(t.at(n), '', t.names[n])])], only))
            taken += [beside]
            continue
        else:
            continue
        taken.append(d)
        out.append(Theme(path, kind, name, [(name, t.below(d))], only))
    return out


def find(folder):
    """(the themes in this folder, [(a file or folder there, why it is none)])."""
    out, odd = [], []

    def entries(d):
        return [os.path.join(d, n) for n in sorted(os.listdir(d), key=str.upper) if not JUNK.search(n) and not n.startswith('.')]

    def look(p, only):
        n = os.path.basename(p)
        low = n.lower()
        try:
            if os.path.isdir(p):
                got = in_tree(p, only)
                if not got:   # (a folder you keep your downloads in)
                    got = [t for x in entries(p) if not os.path.isdir(x) and x.lower().endswith(('.zip', '.muxthm')) for t in one(x, only)]
            else:
                got = one(p, only)
        except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as e:
            odd.append((n, str(e) if isinstance(e, ValueError) else 'could not be read; is the download whole?'))
            return
        out.extend(got)
        if not got and (os.path.isdir(p) or low.endswith(('.zip',) + PACKED)):
            odd.append((n, 'unpack it first, only .zip is read' if low.endswith(PACKED) else NONE))

    def one(p, only):
        low = os.path.basename(p).lower()
        if low.endswith('.muxthm'):
            if not zipfile.is_zipfile(p):
                raise ValueError('could not be read; is the download whole?')
            f = os.path.basename(p)
            return [Theme(p, 'muos', f[:-7], [(f, [(p, '', os.path.getsize(p))])], only)]
        return in_tree(p, only) if low.endswith('.zip') else []

    def loose(d, only):
        """BananaOS's .json files that lie in the folder itself, and the folders that belong to them."""
        own = set()
        for p in entries(d):
            f = os.path.basename(p)
            if f.lower().endswith('.json') and os.path.isfile(p) and os.path.getsize(p) < 4 << 20:
                with open(p, 'rb') as h:
                    if not is_banana(read_json(h.read())):
                        continue
                beside = os.path.join(d, f[:-5])
                files = Tree(beside).below('') if os.path.isdir(beside) else []
                out.append(Theme(p, 'banana', f[:-5], [(f[:-5], files)] * bool(files) + [(f, [(p, '', os.path.getsize(p))])], only))
                own.add(f[:-5].lower())
        return own

    def whole(d, only):
        own = loose(d, only)
        for p in entries(d):
            n = os.path.basename(p).lower()
            if os.path.isdir(p) and n in own:
                continue
            if only is None and n in FOLDERS and os.path.isdir(p):
                whole(p, FOLDERS[n])
            else:
                look(p, only)
    whole(folder, None)
    return out, odd


class Here:
    """A themes folder this computer can write to."""

    def __init__(self, path, same):
        self.path, self.same = path, same   # (same: on the card the games go to)

    def names(self):
        return {n.lower() for n in os.listdir(self.path)} if os.path.isdir(self.path) else set()

    def free(self):
        p = self.path
        while not os.path.isdir(p):
            p = os.path.dirname(p)
        return shutil.disk_usage(p).free

    def put(self, name, files):
        part = os.path.join(self.path, name + '.part')
        size = sum(s for _, _, s in files)
        whole = SL.Slow('Copying', size, name=name)
        fill(part, files, whole)
        os.replace(part, os.path.join(self.path, name))   # (only now under its own name: one that stopped halfway doesn't count as there)


class Wifi:
    """A themes folder on a device over Wi-Fi."""

    def __init__(self, srv, path, same):
        self.s, self.same = copy.copy(srv), same
        self.s.path, self.s.sent, self.s.sent_mb, self.s.spent, self.s.total = path, 0, 0.0, 0.0, 0
        self.path = path

    def names(self):
        there = DK.There(self.s.r, self.s.rclone, self.s.env)
        res = there._run('lsf', self.s._at(), '--max-depth', '1')
        if res.returncode:
            if re.search(r'directory not found|no such file|does not exist', (res.stderr or '').lower()):
                return set()
            raise OSError(RM._last_error(res.stderr))
        return {x.rstrip('/').lower() for x in res.stdout.splitlines() if x.strip()}

    def free(self):
        p, here = self.s.path, self.s.free()
        while here is None and posixpath.dirname(self.s.path) not in ('', self.s.path):   # (not made yet: the folder it will be in)
            self.s.path = posixpath.dirname(self.s.path)
            here = self.s.free()
        self.s.path = p
        return here

    def put(self, name, files):
        from .export_server import Count
        stage = tempfile.mkdtemp(prefix='romtools-theme-')
        try:
            local, size = os.path.join(stage, 'x'), sum(s for _, _, s in files)
            fill(local, files, None)
            count = Count(self.s, len(files), max(1, size), True)
            to = self.s._at(name + '.part')
            code, hint = RM.run_rclone(self.s.rclone, ['copyto', local, to, '--ignore-times', '--transfers', '4', '--stats', '1s', '--stats-one-line',
                                                       '--stats-log-level', 'NOTICE'], self.s.env, count.line)
            if not code:
                code, hint = RM.run_rclone(self.s.rclone, ['moveto', to, self.s._at(name)], self.s.env, lambda t: None)
            if code:
                raise OSError(hint or 'the connection failed')
        finally:
            shutil.rmtree(stage, ignore_errors=True)


def fill(to, files, whole):
    """Copies or unpacks these files to a folder (or to a file, when it is one)."""
    opened, done = {}, 0
    try:
        for src, rel, size in files:
            p = os.path.join(to, *rel.split('/')) if rel else to
            if rel and not C.under(p, to):
                raise ValueError(f'{rel} points outside the theme')
            C.mkdir(os.path.dirname(p))
            if isinstance(src, tuple):
                z = opened.get(src[0]) or opened.setdefault(src[0], zipfile.ZipFile(src[0]))
                with z.open(src[1]) as i, open(p, 'wb') as o:
                    shutil.copyfileobj(i, o, 1 << 20)
            else:
                shutil.copyfile(src, p)
            done += size
            if whole:
                whole.at(done)
    finally:
        for z in opened.values():
            z.close()


def place(device, dest, srv):
    """Where this device keeps its themes: (a Here or Wifi, '') or (None, why not)."""
    sub = TAKES[device][1]
    if sub:
        if srv:
            return Wifi(srv, (srv.path.rstrip('/') + '/' if srv.path else '') + sub, True), ''
        for part in sub.split('/'):   # (as it is written there)
            have = next((n for n in (os.listdir(dest) if os.path.isdir(dest) else []) if n.lower() == part.lower()), part)
            dest = os.path.join(dest, have)
        return Here(dest, True), ''
    if device == 'AmberELEC':
        if not srv:
            return None, "AmberELEC keeps its themes on a part of its card that Windows can't see. With Over Wi-Fi... they can go along."
        there = DK.There(srv.r, srv.rclone, srv.env)
        return (Wifi(srv, AMBER + '/themes', False), '') if there.dirs(AMBER) is not None else (None, f'{AMBER} is not there.')
    if srv:
        there = DK.There(srv.r, srv.rclone, srv.env)
        home, is_dir, root = f"/home/{srv.r.get('User') or 'deck'}", lambda p: there.dirs(p) is not None, srv.path
        make = lambda p: Wifi(srv, p, p.startswith(root + '/'))
    else:
        home, is_dir, root = os.path.expanduser('~'), os.path.isdir, dest
        if C.IS_WINDOWS or not (C.under(dest, home) or any(os.path.exists(os.path.join(home, *f.split('/'))) for f in DK.SETTINGS[device])):
            return None, "ES-DE keeps its themes in the Deck's own storage, not on the card. With Over Wi-Fi... they can go along."
        make = lambda p: Here(p, C.under(p, root))
    if device == 'EmuDeck':
        tries = [home + '/ES-DE', home + '/.emulationstation/themes']
    else:
        tries = [root + '/ES-DE', home + '/retrodeck/ES-DE', root + '/themes', home + '/retrodeck/themes']
    found = next((p for p in tries if is_dir(p)), None)
    if not found:
        return None, 'ES-DE has not made its folder there yet. Start it once on the Deck, then export again.'
    return make(found if found.endswith('/themes') else found + '/themes'), ''


class Sending:
    """The themes of one export: what goes, what is there, what stays and why."""

    def __init__(self, folder, device, dest, srv):
        self.device, self.go, self.there, self.stay, self.why, self.at = device, [], [], [], '', None
        if device not in TAKES:
            self.why = f"themes can't be sent to {device}."
            return
        if not os.path.isdir(folder):
            self.why = f'the folder with your themes is not there ({folder}).'
            return
        self.at, self.why = place(device, dest, srv)
        if not self.at:
            return
        found, odd = find(folder)
        try:
            have = self.at.names()
            have |= Wifi(srv, srv._at('MUOS/theme')[len(':sftp:'):], True).names() if srv and device == 'MustardOS' else set()
        except OSError as e:
            self.at, self.why = None, f'its themes folder could not be read: {e}'
            return
        if device == 'MustardOS' and not srv:
            have |= Here(os.path.join(dest, 'MUOS', 'theme'), True).names()
        self.have, seen = have, set()
        wrong = {}
        for t in found:
            if t.kind != TAKES[device][0]:
                wrong.setdefault(t.kind, []).append(t.name)
            elif t.only and device not in t.only:
                wrong.setdefault(' or '.join(sorted(t.only)), []).append(t.name)
            elif t.name.lower() in seen:
                continue
            else:
                seen.add(t.name.lower())
                last = t.tops[-1][0].lower()
                is_there = last in have or (device in ('Onion', 'MustardOS') and have & {t.name.lower(), t.name.lower() + '.zip'})   # (installed, or the same one zipped)
                (self.there if is_there else self.go).append(t)
        none = [n for n, why in odd if why == NONE]
        self.stay = ['for other devices, so not sent: ' + '; '.join(f'{some(v, 3)} ({MADE_FOR.get(k, k)})' for k, v in wrong.items())] * bool(wrong) \
            + [f'no theme found in {some(none)}'] * bool(none) + [f'{n}: {why}' for n, why in odd if why != NONE]

    @property
    def need(self):
        return sum(t.size for t in self.go)

    def lines(self):
        """For the preview, and above the copying."""
        from .export_roms import in_words
        if self.why:
            return [f'  Themes: {self.why}']
        out = []
        if self.go:
            out.append(f"  Themes: {C.many(len(self.go), 'theme')} to send ({in_words(self.need)}): {some([t.name for t in self.go])}")
        if self.there:
            out.append(f"  Themes: {len(self.there)} there already" + (': ' if self.go else ', nothing new: ') + some([t.name for t in self.there]))
        if not out:
            out.append(f'  Themes: none for {self.device} in your themes folder')
        return out + [f'  Themes: {s}' for s in self.stay]

    def send(self):
        """(how many went, how many failed)"""
        if not self.go:
            return 0, 0
        from .export_roms import in_words
        C.box('Themes')
        free = self.at.free()
        if free is not None and self.need > free:
            warn(f'Themes: not enough room there, so none were sent: they need {in_words(self.need)}, {in_words(free)} is free')
            return 0, len(self.go)
        ok = failed = 0
        for t in self.go:
            try:
                if not isinstance(self.at, Wifi):
                    C.mkdir(self.at.path)
                for name, files in t.tops:
                    if name.lower() not in self.have:
                        self.at.put(name, files)
                        self.have.add(name.lower())
                say(f'  {t.name}')
                ok += 1
            except (OSError, ValueError, RuntimeError, NotImplementedError, zipfile.BadZipFile) as e:
                failed += 1
                warn(f'{t.name}: not sent: {e}')
        if ok:
            say(f"  Added {C.many(ok, 'theme')}. Pick one on the device, {TAKES[self.device][2]}.")
        return ok, failed


def some(names, most=6):
    return ', '.join(names[:most]) + (f' and {len(names) - most} more' if len(names) > most else '')
