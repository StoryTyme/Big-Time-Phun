"""Files that arrive in your Downloads folder: when they are whole, whether they are patches, and which game a patch was downloaded for.
What is done with them is in watcho.py (what it is, where it goes) and watchowin.py (when it looks, and the note that asks)."""
import json
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile

from . import common as C
from . import hacks as K

KEPT = os.path.join(C.USER_DIR, 'patch-games.json')   # {a patch or archive: the game it was downloaded for}
LOADING = re.compile(r'\.(crdownload|part|partial|download|opdownload|aria2|tmp|!\w{2}|bc!|unfinished)$', re.I)   # a download that is not done


def downloads():
    from . import pickwin
    return dict(pickwin.near_home()).get('Downloads', '')


def is_patch(path):
    """A patch, or an archive with one in it. By its first bytes too: a page saved as hack.ips is none."""
    try:
        if K.PATCH_EXT.search(path):
            with open(path, 'rb') as f:
                return K.patch_format(f.read(16)) is not None
        if path.lower().endswith('.zip'):
            with zipfile.ZipFile(path) as z:
                return any(K.PATCH_EXT.search(n) for n in z.namelist())
        seven = C.seven_zip() if K.ARCHIVE_EXT.search(path) else None
        if seven:
            r = subprocess.run([seven, 'l', '-slt', '-ba', '-sccUTF-8', '-p-', path], stdin=subprocess.DEVNULL, capture_output=True, timeout=60, creationflags=0x08000000 if C.IS_WINDOWS else 0)
            return any(K.PATCH_EXT.search(x.strip()) for x in r.stdout.decode('utf-8', 'replace').splitlines() if x.startswith('Path = '))
    except (OSError, ValueError, RuntimeError, NotImplementedError, zipfile.BadZipFile, subprocess.SubprocessError):
        pass
    return False


def being_written(path):
    """Does another program have this file open to write in it? (A download can have its full size long before it is whole. Only Windows tells.)"""
    if not C.IS_WINDOWS:
        return False
    import ctypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    h = k.CreateFileW(ctypes.c_wchar_p(os.path.abspath(path)), ctypes.c_uint32(0x80000000), 1 | 4, None, 3, 0, None)   # (to read; others may read and delete, not write)
    if h in (None, ctypes.c_void_p(-1).value):
        return ctypes.get_last_error() == 32
    k.CloseHandle(ctypes.c_void_p(h))
    return False


class Watch:
    """What came into a folder since now. look() gives the files that are whole: the same size twice, and not still being written.
    inside: what came in a new folder too, once nothing in it changed for a while. Folders that were there already stay as they are, and so
    do those with a program in them, and those apart() is true of (your collection, made in your Downloads folder)."""
    STILL = 60    # seconds a new folder must be quiet
    AGAIN = 20    # seconds between two looks in a folder that was looked through
    DEEPEST = 8

    def __init__(self, folder, wanted=None, inside=False, apart=None, program=None):
        """wanted: whether a file is looked at, by its name; then look() gives all of those, patch or not."""
        self.folder, self.last, self.wanted, self.inside = folder, {}, wanted, inside
        self.apart, self.program = apart or (lambda p: False), program or (lambda n: False)
        self.known, self.old, self.new, self.later, self.left = {}, set(), {}, {}, []   # old: folders left alone; new: {folder: [what is in it, since when, next look, given]}
        self.there = False
        self.start()

    def start(self):
        """What is there now is not new. (A drive that isn't plugged in yet: what is there when it is.)"""
        self.there = os.path.isdir(self.folder)
        if self.there:
            self.known = self.files()
            self.old = self.folders()
        return self.there

    def files(self):
        out = {}
        try:
            with os.scandir(self.folder) as some:
                for e in some:
                    if (self.wanted(e.name) if self.wanted else K.PATCH_EXT.search(e.name) or K.ARCHIVE_EXT.search(e.name)) and e.is_file():
                        s = e.stat()
                        out[e.name] = s.st_size, s.st_mtime_ns
        except OSError:
            return dict(getattr(self, 'known', {}))   # (not there for a moment: nothing new)
        return out

    def folders(self):
        if not self.inside:
            return set()
        try:
            with os.scandir(self.folder) as some:
                return {e.name for e in some if e.is_dir() and not e.is_symlink()}
        except OSError:
            return set(self.old)

    def inner(self, name):
        """{path: (size, date)} of all the files in a folder here."""
        out, top = {}, os.path.join(self.folder, name)
        for d, ds, fs in os.walk(top):
            if d[len(top):].count(os.sep) >= self.DEEPEST:
                ds[:] = []
            for f in fs:
                try:
                    s = os.stat(os.path.join(d, f))
                except OSError:
                    continue
                out[os.path.join(d, f)] = s.st_size, s.st_mtime_ns
        return out

    @staticmethod
    def unfinished(some):
        return any(LOADING.search(p) for p in some) or any(being_written(p) for p in some)

    def look(self):
        if not self.there and not self.start():
            return []
        now, out = self.files(), []
        for name, how in now.items():
            if self.known.get(name) == how:
                continue
            p = os.path.join(self.folder, name)
            if how[0] and self.last.get(name) == how and not os.path.exists(p + '.part') and not being_written(p):   # (Firefox: an empty file beside its .part)
                self.known[name] = how
                if self.wanted or is_patch(p):
                    out.append(p)
        self.last = now
        for name in sorted(self.folders() - self.old) if self.inside else ():
            out += self.look_in(name)
        for p in [p for p, t in self.later.items() if t < time.time()]:
            del self.later[p]
            if os.path.isfile(p):
                out.append(p)
        return out

    def look_in(self, name):
        """The files of a new folder, once it is quiet; later only what came in it since."""
        p, t = os.path.join(self.folder, name), time.time()
        if name in self.new and t < self.new[name][2]:
            return []
        if self.apart(p):
            self.old.add(name)
            return []
        some = self.inner(name)
        was = self.new.setdefault(name, [None, t, t, {}])
        if some != was[0]:
            was[:3] = some, t, t
            return []
        if not some or t - was[1] < self.STILL or self.unfinished(x for x in some if was[3].get(x) != some[x]):
            return []
        if any(self.program(x) for x in some):
            self.old.add(name)
            del self.new[name]
            self.left.append(name)
            return []
        out = [x for x, how in some.items() if how[0] and was[3].get(x) != how and (not self.wanted or self.wanted(os.path.basename(x)))]
        was[2], was[3] = t + self.AGAIN, dict(some)
        return sorted(out)

    def again(self, path, seconds=300):
        """This one was not whole yet: it is given once more after a while."""
        self.later[path] = time.time() + seconds

    def not_new(self, paths):
        """These were put back: he leaves them, and the folder they are in."""
        for p in paths:
            rel = os.path.relpath(p, self.folder)
            top = rel.split(os.sep)[0]
            if top in ('.', '..') or os.path.isabs(rel):
                continue
            if top != rel:
                self.old.add(top)
                self.new.pop(top, None)
            elif os.path.isfile(p):
                s = os.stat(p)
                self.known[rel] = s.st_size, s.st_mtime_ns

    def settled(self):
        """The names here he is done with: what is not among them the next time came while nobody looked."""
        now = self.files()
        return sorted({n for n, how in now.items() if self.known.get(n) == how} | (self.folders() & self.old) | {n for n, x in self.new.items() if x[3]})

    def since(self, names):
        """What came since these were all there was: [files]. What is still coming in stays new."""
        out, names = [], set(names)
        for n in sorted(set(self.known) - names):
            p = os.path.join(self.folder, n)
            if being_written(p) or os.path.exists(p + '.part'):
                del self.known[n]
            elif self.known[n][0]:
                out.append(p)
        for n in sorted(self.old - names):
            p = os.path.join(self.folder, n)
            if self.apart(p):
                continue
            some = self.inner(n)
            if self.unfinished(some):
                self.old.discard(n)
            elif not any(self.program(x) for x in some):
                out += sorted(x for x, how in some.items() if how[0] and (not self.wanted or self.wanted(os.path.basename(x))))
        return out

    def loading(self):
        """Is a browser still fetching something here? (Its files of a download that stopped long ago don't count.)"""
        if any(x[0] and not x[3] and time.time() - x[1] < 180 for x in self.new.values()):
            return True
        try:
            with os.scandir(self.folder) as some:
                return any(LOADING.search(e.name) and time.time() - e.stat().st_mtime < 180 for e in some)
        except OSError:
            return False


# ------------------------------------------------------------------ which game a patch came for
def _book():
    try:
        with open(KEPT, encoding='utf-8') as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(some):
    """some: {path of a patch: {'Title', 'Base' (the file of the game, or '')}}"""
    book = {k: v for k, v in _book().items() if os.path.exists(k)}
    book.update({os.path.normcase(os.path.abspath(p)): v for p, v in some.items()})
    try:
        C.mkdir(os.path.dirname(KEPT))
        with open(KEPT + '.part', 'w', encoding='utf-8') as f:
            json.dump(book, f, ensure_ascii=False, indent=1)
        os.replace(KEPT + '.part', KEPT)
    except OSError:
        pass   # (only a help: the patch can still be given its game by hand)


def came_for(shown):
    """The game this patch was downloaded for, {'Title', 'Base'}, when it was and its file is still there; else None. shown: 'file' or 'archive|name in it'."""
    got = _book().get(os.path.normcase(os.path.abspath(shown.split('|')[0])))
    return got if got and got.get('Base') and os.path.isfile(got['Base']) else None


def names_it(title, *texts):
    """Does any of these say the game's name (without its subtitle)?"""
    from .hackfind import look_for
    flat = lambda x: ' ' + ' '.join(re.findall(r'[^\W_]+', (x or '').lower().replace("'", ''))) + ' '
    return bool(flat(look_for(title)).strip()) and any(flat(look_for(title)) in flat(x) for x in texts)


def put_away(path, folder, system, title, copy=False):
    """Moves (or copies) a patch to <patches folder>/<system>/<game>/, never over another; its new path."""
    if C.under(path, folder):
        return path   # (your patches folder is the Downloads folder: it is there)
    at = os.path.join(folder, *[K.R.safe_name(x) for x in (system, title) if x and K.R.safe_name(x)])
    C.mkdir(at)
    stem, ext = os.path.splitext(os.path.basename(path))
    to, n = os.path.join(at, stem + ext), 1
    while os.path.exists(to):
        n += 1
        to = os.path.join(at, f'{stem} ({n}){ext}')
    (shutil.copy2 if copy else shutil.move)(path, to)
    return to
