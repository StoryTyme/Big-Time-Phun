"""Adding games you got, a system at a time: when nothing changed since the last time, there is nothing to look at.

After a system was done, what decided it is noted (reports/added/SNES.json): the files for it (size and date of each), your rules and
regions, the databases, this version, and what is in the collection. The next time the same system is skipped when all of that is
still so; files may have gone (into cold storage), but none may be new or changed. Anything else, and all of it is judged again.
--full-scan looks at everything, whatever was noted."""
import datetime as dt
import hashlib
import json
import os

from . import __version__
from . import common as C
from . import packs as PK


def _stat(path):
    try:
        s = os.stat(path)
        return [s.st_size, s.st_mtime_ns]
    except OSError:
        return None


def _text(path):
    """(a list the window writes anew for each run: what is in it counts, not its date)"""
    try:
        with open(path, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ''


def _under(folder, skip=()):
    """{path: [size, date]} of every file in a folder."""
    out = {}
    todo = [folder]
    while todo:
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        if e.name not in skip:
                            todo.append(e.path)
                    else:
                        s = e.stat()   # (on Windows the folder's own list has it: fast, also for a card with 80,000 files)
                        out[e.path] = [s.st_size, s.st_mtime_ns]
        except OSError:
            continue
    return out


class Look:
    """What decides one system: take it before (same) and note it after (save)."""

    def __init__(self, name, folder, args, dats=()):
        self.name, self.folder, self.args, self.dats = name, folder, args, dats
        self.path = os.path.join(C.REPORT_DIR, 'added', f'{name}.json')
        self.files = {}
        for d in C.acquired_folders(folder):
            self.files.update(_under(d))
        for p in C.loose_acquired(folder) + C.acquired_strays(folder)[1]:
            self.files[p] = PK.stat(p) or _stat(p)
        self.files = {os.path.normcase(os.path.abspath(p)): s for p, s in self.files.items()}

    def _key(self):
        """All the rest: the rules, the databases, and the collection as it is now."""
        out = os.path.join(C.CURATED_ROOT, self.folder)
        have = {os.path.relpath(p, out): s[0] for p, s in _under(out, skip=('Cover Art',)).items() if not os.path.basename(p).startswith('_')}
        dats = [C.find_dat(d) for d in self.dats]
        lists = {**_under(os.path.join(C.O.dat_dir, 'genre')), **(_under(os.path.join(C.O.dat_dir, 'arcade')) if self.name == 'ARCADE' else {})}
        mine = [x for x in self.args if os.path.isabs(x) and os.path.isfile(x)]
        from . import apart
        what = [__version__, self.args, _text(apart.path()), C.CURATED_ROOT, [(x, _text(x)) for x in mine], [(d, _stat(d) if d else None) for d in dats], sorted(lists.items()), sorted(have.items()),
                _stat(os.path.join(out, '_cleanup report.csv')), _stat(self._report())]
        return hashlib.sha256(json.dumps(what, default=str).encode('utf-8')).hexdigest()

    def _report(self):
        from .clean_arcade import ACQUIRED_REPORT
        return os.path.join(C.REPORT_DIR, ACQUIRED_REPORT if self.name == 'ARCADE' else f'{self.name}.csv')   # (cold storage reads it: a preview writes another one)

    def same(self):
        """'' or what to say: nothing changed since."""
        try:
            with open(self.path, encoding='utf-8') as f:
                was = json.load(f)
            if any(was['Files'].get(p) != s for p, s in self.files.items()) or was['Key'] != self._key():
                return ''
            day = dt.datetime.fromisoformat(was['Date'])
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError):
            return ''
        n = len(self.files)
        return (f"Skipped: nothing changed since {day:%b} {day.day}, when {'this file was' if n == 1 else f'these {n:,} files were'} looked at (a full scan looks again)")

    def save(self):
        """After it went well. Not when something in it couldn't be read: that is looked at, and said, each time."""
        try:
            rows = C.read_csv(self._report()) if os.path.isfile(self._report()) else []
            if any((r.get('Reason') or '').startswith((C.CANT_OPEN, 'unreadable')) for r in rows):
                return self.forget()
            C.mkdir(os.path.dirname(self.path))
            with open(self.path + '.part', 'w', encoding='utf-8') as f:
                json.dump({'Date': dt.datetime.now().isoformat(timespec='seconds'), 'Key': self._key(), 'Files': self.files}, f)
            os.replace(self.path + '.part', self.path)
        except (OSError, RuntimeError, ValueError):
            self.forget()   # (it only saves time)

    def forget(self):
        try:
            os.remove(self.path)
        except OSError:
            pass
