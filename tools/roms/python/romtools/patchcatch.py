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
LOADING = re.compile(r'\.(crdownload|part|partial|download|opdownload|aria2|tmp)$', re.I)   # a download that is not done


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


class Watch:
    """What came into a folder since now. look() gives the patches that are whole: the same size twice, and not still being written."""
    def __init__(self, folder, wanted=None):
        """wanted: whether a file is looked at, by its name; then look() gives all of those, patch or not."""
        self.folder, self.last, self.wanted = folder, {}, wanted
        self.known = self.files()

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

    def look(self):
        now, out = self.files(), []
        for name, how in now.items():
            if self.known.get(name) == how:
                continue
            p = os.path.join(self.folder, name)
            if how[0] and self.last.get(name) == how and not os.path.exists(p + '.part'):   # (Firefox: an empty file beside its .part)
                self.known[name] = how
                if self.wanted or is_patch(p):
                    out.append(p)
        self.last = now
        return out

    def loading(self):
        """Is a browser still fetching something here? (Its files of a download that stopped long ago don't count.)"""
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


def put_away(path, folder, system, title):
    """Moves a patch to <patches folder>/<system>/<game>/, never over another; its new path."""
    if C.under(path, folder):
        return path   # (your patches folder is the Downloads folder: it is there)
    at = os.path.join(folder, *[K.R.safe_name(x) for x in (system, title) if x and K.R.safe_name(x)])
    C.mkdir(at)
    stem, ext = os.path.splitext(os.path.basename(path))
    to, n = os.path.join(at, stem + ext), 1
    while os.path.exists(to):
        n += 1
        to = os.path.join(at, f'{stem} ({n}){ext}')
    shutil.move(path, to)
    return to
