"""Exporting to a handheld or computer over Wi-Fi: a destination written server:NAME (or server:NAME/folder), NAME being one of
your saved servers (remote add). The files are made here, in a temporary folder, and sent over SFTP with rclone, a few GB at a
time; every file gets its own name only once it is whole. Nothing there is ever deleted."""

import json
import os
import re
import shutil
import subprocess
import tempfile

from . import common as C
from . import remote as RM
from .common import say, warn

PREFIX = 'server:'
BATCH = 2 * 1024 ** 3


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
            raise SystemExit(f"The server's key is not trusted yet: run romtools remote test {self.r['Name']} first (or the Test button on the Servers tab).")
        if not RM.trust(self.r, accept=False):
            raise SystemExit(f'{self.label}: not connected.')
        self.env = dict(RM.rclone_env(self.r, self.rclone), RCLONE_SFTP_SET_MODTIME='false')
        self.stage = tempfile.mkdtemp(prefix='romtools-send-')
        self.have, self.waiting, self.sent = {}, 0, 0   # {path there, lower case: size}; bytes waiting in stage; files sent

    def _at(self, sub=''):
        return RM.remote_path(dict(self.r, Path=self.path), sub)

    def look(self, folders=None):
        """Reads what is there: in these folders (/-separated), or with None everywhere, five folders deep."""
        args = ['lsf', self._at(), '-R', '--files-only', '--format', 'sp', '--separator', '\t']
        filters = None
        if folders is None:
            args += ['--max-depth', '5']
        else:
            fd, filters = tempfile.mkstemp(suffix='.txt')
            with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
                for d in sorted(set(folders)):
                    f.write('+ /' + re.sub(r'([*?\[\]{}\\])', r'\\\1', d.strip('/')) + '/**\n')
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

    def skeleton(self):
        """The folders and (empty) files there, as a local folder, for finding out how they are laid out."""
        self.paths = list(self.look())   # (first: when that fails, nothing is left behind)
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

    def send(self, last=False):
        """Sends what is in the stage, once enough waits there (or at the end), and empties it."""
        if self.waiting < BATCH and not last:   # (what the caller added up: no look at the disk after every file)
            return
        files = self._staged()
        self.waiting = sum(os.path.getsize(f) for f in files)
        if not files or (self.waiting < BATCH and not last):
            return
        say(f'  Sending {len(files)} files ({self.waiting / 2**30:,.2f} GB) to {RM.title(self.r)}...')
        for attempt in (1, 2):
            code, hint = RM.run_rclone(self.rclone, ['copy', self.stage, self._at(), '--ignore-times', '--exclude', '*.part', '--transfers', '2',
                                                     '--stats', '20s', '--stats-one-line', '--stats-log-level', 'NOTICE'], self.env)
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
        self.waiting = 0

    def close(self):
        shutil.rmtree(self.stage, ignore_errors=True)
