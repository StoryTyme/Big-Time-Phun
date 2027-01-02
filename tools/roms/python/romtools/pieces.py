"""One big game in pieces from several servers (part of splitting a pull: split.py). Experimental.

Only for a zip that is packed the same way on each of them. The list at the end of a zip has the name, sizes, checksum and place of every file
in it: when these are the same, so are the packed bytes, but for dates (as good as sure, so the finished zip is tested as well, and one that fails is
fetched whole after all). It takes nothing on the servers but reading a file from a given place, which every SFTP server can do.

The first server starts at the beginning and has it all to do. Each one that is free takes over the last part of what the slowest still has
to do, as much as fits their speeds. So nobody waits for a slow one, and there are few logins."""

import io
import os
import re
import subprocess
import threading
import time
import zipfile

from . import remote as RM
from .common import I, IS_WINDOWS

BIG = int(float(os.environ.get('ROM_SPLIT_PIECES') or 256) * 1024 ** 2)   # a zip smaller than this comes whole
LEAST = max(1024 ** 2, min(8 * 1024 ** 2, BIG // 16))   # less than this left to do: not worth taking a part of
SOON = 4          # nor when it is done within so many seconds
CHUNK = 256 * 1024
FLAGS = ['--retries', '1', '--low-level-retries', '1', '--contimeout', '20s', '--timeout', '1m', '--log-level', 'ERROR']


def _there(row):
    return (row.get('Real') or [f"{row['System']}/{row['Paths'][0]}"])[0]


def _cat(m, path, at, count):
    return [m.rclone, 'cat', RM.remote_path(m.r, path), '--offset', str(at), '--count', str(count)] + FLAGS + RM.NO_CONFIG


# ------------------------------------------------------------------ the same zip?
class _End(io.RawIOBase):
    """A file of which only the end is here."""
    def __init__(self, data, size):
        self.data, self.size, self.at = data, size, 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, to, how=0):
        self.at = to if how == 0 else self.at + to if how == 1 else self.size + to
        if self.at < 0:
            raise OSError('before the start')
        return self.at

    def read(self, n=-1):
        first = self.size - len(self.data)
        if self.at < first:
            raise EOFError(first - self.at)
        b = self.data[self.at - first:] if n is None or n < 0 else self.data[self.at - first:self.at - first + n]
        self.at += len(b)
        return b


def shape(m, path, size):
    """What the list at the end of a zip on that server says about each file in it, or None."""
    for most in (128 * 1024, 8 * 1024 ** 2):
        n = min(size, most)
        try:
            r = subprocess.run(_cat(m, path, size - n, n), env=m.env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
            if r.returncode or len(r.stdout) != n:
                return None
            with zipfile.ZipFile(_End(r.stdout, size)) as z:
                return [(i.header_offset, i.compress_type, i.compress_size, i.file_size, i.CRC, i.filename) for i in z.infolist()] or None
        except EOFError:
            continue   # (a longer list than that)
        except (OSError, subprocess.SubprocessError, zipfile.BadZipFile, ValueError, NotImplementedError, RuntimeError):
            return None
    return None


def big(x):
    """A big zip that several have."""
    p = x.g['Paths']
    return len(p) == 1 and p[0].lower().endswith('.zip') and x.size >= BIG and len(x.who()) > 1


def could(x):
    """The members that may have the very same zip of this game: by its size."""
    s = x.size
    who = [m for m in x.who() if len(x.rows[m]['Paths']) == 1 and x.rows[m]['Sizes'] == [s]]
    return who if len(who) > 1 else []


def alike(x, who):
    """Those of them whose zip is packed the same way: the biggest group of at least two, or []."""
    got = {}

    def ask(m):
        got[m] = shape(m, _there(x.rows[m]), x.size)
    ts = [threading.Thread(target=ask, args=(m,), daemon=True) for m in who]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    groups = [[o for o in who if got.get(o) and got[o] == got[m]] for m in who if got.get(m)]
    best = max(groups, key=len, default=[])
    return best if len(best) > 1 else []


# ------------------------------------------------------------------ one game
def _sparse(f):
    """Windows would first fill everything before a far piece with zeros."""
    if IS_WINDOWS:
        import ctypes
        import msvcrt
        k = ctypes.windll.kernel32
        k.DeviceIoControl.argtypes = [ctypes.c_void_p] + [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32] + [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
        k.DeviceIoControl(msvcrt.get_osfhandle(f.fileno()), 0x900C4, None, 0, None, 0, ctypes.byref(ctypes.c_uint32()), None)   # (where it can't, it only takes longer)


class Part:
    def __init__(self, at, end, m=None):
        self.at, self.end, self.m, self.first, self.since = at, end, m, at, time.monotonic()

    def speed(self):
        """Bytes a second of who fetches it, as far as that is known."""
        s = time.monotonic() - self.since
        return (self.at - self.first) / s if s > 1 and self.at - self.first > CHUNK else self.m.speed


class Job:
    """One zip that comes in pieces. The caller holds the lock for next(), back() and over()."""
    def __init__(self, x, who, path):
        self.x, self.who, self.path = x, list(who), path
        self.free, self.busy, self.gone, self.ended = [Part(0, x.size)], [], {}, False
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            _sparse(f)
            f.seek(x.size - 1)   # (not truncate: on Windows Python writes all of it then)
            f.write(b'\0')

    def live(self):
        return [m for m in self.who if not m.out]

    def next(self, m):
        """What this member can fetch of it now, or None."""
        if self.ended or m not in self.who or m.out:
            return None
        if self.free:
            p = self.free.pop(0)
            p = Part(p.at, p.end, m)
        else:
            def left(q):
                return (q.end - q.at) / (q.speed() or m.speed or 1)
            q = max((q for q in self.busy if q.end - q.at >= 2 * LEAST), key=left, default=None)
            if not q or q.speed() and left(q) < SOON:
                return None
            theirs = q.speed() or m.speed or 1
            mine = m.speed or theirs
            keep = int((q.end - q.at) * theirs / (theirs + mine))
            keep = max(LEAST, min(q.end - q.at - LEAST, keep))
            p = Part(q.at + keep, q.end, m)
            q.end = p.at
        self.busy.append(p)
        return p

    def back(self, p):
        """A part is over: done, or cut off (then the rest of it is for whoever is free). True when the whole zip is there."""
        self.busy.remove(p)
        if p.at < p.end:
            self.free.append(Part(p.at, p.end))
        if self.free or self.busy or self.ended:
            return False
        self.ended = True
        return True


def fetch(job, p, lock, stall):
    """Fetches one part into the file. Returns (bytes, what rclone said, why it was given up or '')."""
    m, x = p.m, job.x
    row, waits, ended, why = x.rows[m], [time.monotonic()], threading.Event(), []
    r = subprocess.Popen(_cat(m, _there(row), p.at, p.end - p.at), env=m.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    said = []

    def watch():
        while not ended.wait(1):   # (only the time spent waiting for the server counts, not that of a slow drive here)
            if waits[0] and time.monotonic() - waits[0] > stall and len(job.live()) > 1:
                why.append(f'nothing came from it for {stall:.0f} seconds.')
                r.kill()
                return
    ts = [threading.Thread(target=watch, daemon=True), threading.Thread(target=lambda: said.append(r.stderr.read()), daemon=True)]
    for t in ts:
        t.start()
    got = 0
    try:
        with open(job.path, 'r+b') as f:
            f.seek(p.at)
            while True:
                with lock:
                    most = min(CHUNK, p.end - p.at)   # (the end moves when another one takes over a part)
                if most <= 0:
                    break
                waits[0] = time.monotonic()
                b = r.stdout.read1(most)
                waits[0] = 0
                if not b:
                    break
                f.write(b)
                got += len(b)
                with lock:
                    p.at += len(b)
                    m.now += len(b)
    finally:
        ended.set()
        if r.poll() is None:
            try:
                r.wait(0.2)   # (it may just be done)
            except subprocess.TimeoutExpired:
                r.kill()
        r.wait()
        for t in ts:
            t.join(5)
        r.stdout.close()
        r.stderr.close()
    return got, b''.join(said).decode('utf-8', 'replace'), why[0] if why else ''


def missing(said):
    """The file isn't there (any more), rather than the server."""
    return bool(re.search(r'not found|no such file|object not found|directory not found', said, I))
