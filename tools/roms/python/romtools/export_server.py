"""Exporting to a handheld or computer over Wi-Fi: a destination written server:NAME (or server:NAME/folder), NAME being one of
your saved servers (remote add). The files are made here, in a temporary folder, and sent over SFTP with rclone, a few GB at a
time; every file gets its own name only once it is whole. Nothing there is ever deleted."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import time

from . import common as C
from . import remote as RM
from .common import say, warn
from .overall import STATS, _mb

PREFIX = 'server:'
BATCH = 2 * 1024 ** 3


class Count:
    """One row that says how far the sending is, for all of an export: "Sending 59 of 484 MB (676 of 853 files), about 2 min left". It
    reads rclone's own rows. The window lets each row take the place of the one before it, and its bar goes by them (slow.LINE)."""
    EVERY = 2   # seconds

    def __init__(self, server, files, size, last):
        self.s, self.files, self.size, self.only, self.ends = server, files, size / 2 ** 20, last and not server.sent, last
        self.began, self.last, self.said, self.whole = time.monotonic(), 0.0, None, 0

    def line(self, text):
        m = STATS.match(text.strip())
        if not m:
            say('  ' + text)
            return
        now, done = time.monotonic(), min(self.size, _mb(m.group(1), m.group(2)))
        row = self.row(done, re.search(r'xfr#(\d+)/', text), now)
        if row != self.said and now - self.last >= self.EVERY * (1 if now - self.began < 300 else 5):   # (a long one fills the log file else)
            self.last, self.said = now, row
            say(row)

    def row(self, done, files, now):
        before, spent = self.s.sent_mb, self.s.spent + now - self.began
        all_ = before + self.size if self.ends else max(self.s.total / 2 ** 20, before + self.size)   # (the whole export's is a guess: disc games get smaller)
        self.whole = max(self.whole, int(files.group(1)) if files else 0)   # (not in every row of rclone's)
        there, n, left = before + done, self.s.sent + self.whole, ''
        if spent >= 5 and 0 < there < all_:
            m = spent / there * (all_ - there) / 60
            left = f', about {round(m)} min left' if 1.5 <= m < 2880 else '' if m >= 2880 else ', about a minute left' if m >= 0.5 else ''
        many = f'{n} of {self.files}' if self.only else str(n)   # (how many files there will be is only known when all go at once)
        return f'  Sending {int(there)} of {max(1, round(all_))} MB ({many} files){left}'


def is_server(dest):
    return str(dest or '').lower().startswith(PREFIX)


class Server:
    def __init__(self, dest):
        name, _, sub = str(dest)[len(PREFIX):].replace('\\', '/').partition('/')
        self.r = RM.get_remote(name.strip())
        if self.r.get('ToolsHost'):
            raise SystemExit(f"{RM.title(self.r)} is a ROM tools host, not a device: send games to it with remote push (the Servers tab).")
        base = (self.r.get('Path') or '').strip()
        self.sub = '/'.join(p for p in sub.split('/') if p)
        if '..' in self.sub.split('/'):
            raise SystemExit(f'{dest}: .. is not allowed in the folder')
        self.path = (base.rstrip('/') + '/' + self.sub if base and self.sub else base or self.sub)   # (blank: where the login starts)
        self.label = f"{RM.title(self.r)} ({self.r['Host']}:{self.path or '~'})"
        self.rclone = RM.need_rclone()
        if not RM.known_keys(self.r):
            raise SystemExit(f"The server's key is not trusted yet: run romtools remote test {self.r['Name']} first (or press Test on the Servers tab).")
        if not RM.trust(self.r, accept=False):
            raise SystemExit(f'{self.label}: not connected.')
        self.env = dict(RM.rclone_env(self.r, self.rclone), RCLONE_SFTP_SET_MODTIME='false')
        self.stage = tempfile.mkdtemp(prefix='romtools-send-')
        self.have, self.waiting, self.sent = {}, 0, 0   # {path there, lower case: size}; bytes waiting in stage; files sent
        self.total, self.sent_mb, self.spent = 0, 0.0, 0.0   # bytes the whole export has; MB sent, and the seconds that took

    def settle(self, kind):
        """A Steam Deck: finds the folder that holds its games (deck.py), and uses that from here on."""
        from . import deck
        self.path = deck.settle(self.r, kind, self.rclone, self.env, self.path, save=not self.sub)
        self.label = f"{RM.title(self.r)} ({self.r['Host']}:{self.path})"

    def _at(self, sub=''):
        return RM.remote_path(dict(self.r, Path=self.path), sub)

    def look(self, folders=None, flat=()):
        """Reads what is there: in these folders (/-separated), or with None everywhere, five folders deep. flat: folders of which only the files in them
        themselves are read."""
        args = ['lsf', self._at(), '-R', '--files-only', '--format', 'sp', '--separator', '\t']
        filters = None
        if folders is None:
            args += ['--max-depth', '5']
        else:
            fd, filters = tempfile.mkstemp(suffix='.txt')
            with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
                for d in sorted(set(folders)):
                    f.write('+ /' + re.sub(r'([*?\[\]{}\\])', r'\\\1', d.strip('/')) + '/**\n')
                for d in flat:
                    f.write('+ /' + re.sub(r'([*?\[\]{}\\])', r'\\\1', d.strip('/')) + '/*\n')
                f.write('- *\n')
            args += ['--filter-from', filters]
        try:
            res = subprocess.run([self.rclone] + args + RM.NO_CONFIG, env=self.env, capture_output=True, text=True, encoding='utf-8', errors='replace')
        finally:
            if filters:
                os.remove(filters)
        if res.returncode:
            text = (res.stderr or '').lower()
            hint = next((h for pat, h in RM.HINTS if re.search(pat, text)), '')
            if 'directory not found' in text:
                hint = 'That folder is not there. Check the folder of this server (Servers tab, Edit).'
            raise SystemExit(f"Could not read {self.label}: {hint or RM._last_error(res.stderr)}")
        self.have = {}
        for line in res.stdout.splitlines():
            size, _, path = line.partition('\t')
            if path:
                self.have[path.lower()] = int(size) if size.isdigit() else -1
                yield path

    def skeleton(self, folders=None):
        """The folders and (empty) files there (folders: only in these), as a local folder, for finding out how they are laid out."""
        self.paths = list(self.look(folders))   # (first: when that fails, nothing is left behind)
        d = tempfile.mkdtemp(prefix='romtools-look-')
        for p in self.paths:
            q = os.path.join(d, *(re.sub(r'[<>:"\\|?*\x00-\x1f]', '_', x) for x in p.split('/')))
            try:
                os.makedirs(os.path.dirname(q), exist_ok=True)
                open(q, 'w').close()
            except OSError:
                pass
        return d

    def rel(self, path):
        return os.path.relpath(path, self.stage).replace(os.sep, '/')

    def size(self, path):
        """The size there of a file (named by its place in the stage), or None."""
        return self.have.get(self.rel(path).lower())

    def names(self, folder):
        """The file names there in a folder (named by its place in the stage)."""
        d = self.rel(folder).lower() + '/'
        return {p[len(d):] for p in self.have if p.startswith(d) and '/' not in p[len(d):]}

    def fetch(self, path):
        """A file from there into the stage, when it has one (a playlist to add to)."""
        if self.size(path) is not None:
            C.mkdir(os.path.dirname(path))
            res = subprocess.run([self.rclone, 'copyto', self._at(self.rel(path)), path] + RM.NO_CONFIG, env=self.env, capture_output=True, text=True,
                                 encoding='utf-8', errors='replace')
            if res.returncode:
                raise SystemExit(f'Could not read {self.rel(path)} from {self.label}: {RM._last_error(res.stderr)}')

    def free(self):
        """The free space there, or None when the server doesn't tell."""
        res = subprocess.run([self.rclone, 'about', self._at(), '--json'] + RM.NO_CONFIG, env=self.env, capture_output=True, text=True,
                             encoding='utf-8', errors='replace')
        try:
            return int(json.loads(res.stdout)['free'])
        except (ValueError, KeyError, TypeError):
            return None

    def _staged(self):
        return [os.path.join(b, f) for b, _, fs in os.walk(self.stage) for f in fs if not f.endswith('.part')]

    def send(self, last=False, now=False):
        """Sends what is in the stage, once enough waits there (or at the end; now: also before that), and empties it."""
        now = now or last
        if self.waiting < BATCH and not now:   # (what the caller added up: no look at the disk after every file)
            return
        files = self._staged()
        self.waiting = sum(os.path.getsize(f) for f in files)
        if not files or (self.waiting < BATCH and not now):
            return
        for attempt in (1, 2):
            count = Count(self, len(files), self.waiting, last)
            code, hint = RM.run_rclone(self.rclone, ['copy', self.stage, self._at(), '--ignore-times', '--exclude', '*.part', '--transfers', '2',
                                                     '--stats', '1s', '--stats-one-line', '--stats-log-level', 'NOTICE'], self.env, count.line)
            if not code:
                break
            if attempt == 1:
                warn('  The connection failed; trying once more')
        if code:
            raise SystemExit(f"Sending to {self.label} failed.{' ' + hint if hint else ''} What arrived whole is kept: export again to carry on from there.")
        for f in files:
            self.have[self.rel(f).lower()] = os.path.getsize(f)
            os.remove(f)
        self.sent += len(files)
        self.sent_mb += self.waiting / 2 ** 20
        self.spent += time.monotonic() - count.began
        self.waiting = 0

    def close(self):
        shutil.rmtree(self.stage, ignore_errors=True)
