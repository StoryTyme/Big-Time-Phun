"""Says how far a long job is, once it takes a while: "Unpacking 52 of 100 %: The Red Star (Europe)".

Quick work says nothing. After 10 seconds there is a line about every 10 seconds, after 5 minutes every 30. The window shows them
as its progress bar (gui.read_progress), so the wording is fixed: <what> <done> of <total> <unit>[, about N min left][: name]."""

import contextlib
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile
import zlib

from .common import IS_WINDOWS, say

LINE = re.compile(r'^\s*([A-Z][a-z]+ing) (\d+) of (\d+) (MB|%|files|games|pictures)(?: \([\d,]+(?: of [\d,]+)? files\))?(, about .+? left)?(: .+)?$')

FIRST = float(os.environ.get('ROM_SLOW_AFTER') or 10)   # (the tests don't wait that long)
BIG = 32 * 1024 ** 2   # smaller files are not worth watching
CHUNK = 1 << 20


class Slow:
    def __init__(self, what, total, unit='MB', name='', eta=False):
        """total and done are in bytes for MB. eta: also about how long it still takes (for work that goes at a steady speed)."""
        self.what, self.unit, self.name, self.eta, self.by = what, unit, name, eta, 1 << 20 if unit == 'MB' else 1
        self.total, self.done, self.said = total, 0, None
        self.began = self.last = time.monotonic()

    def add(self, n=1):
        self.at(self.done + n)

    def at(self, done):
        self.done, now = done, time.monotonic()
        took = now - self.began
        if now - self.last < (FIRST if took < 300 else 3 * FIRST):
            return
        total = max(1, -(-self.total // self.by))
        n = min(total, int(done // self.by))
        if n == self.said:
            return
        self.last, self.said, left = now, n, ''
        if self.eta and 0 < done < self.total:
            m = took / done * (self.total - done) / 60
            left = f', about {round(m)} min left' if m >= 1.5 else ', about a minute left' if m >= 0.5 else ''
        say(f'  {self.what} {n} of {total} {self.unit}{left}' + (f': {self.name}' if self.name else ''))


def each(items, total, what, unit, eta=True):
    """The items, counted as they come."""
    s = Slow(what, total, unit, eta=eta)
    for x in items:
        yield x
        s.add()


def _size(path):
    try:
        if os.path.isdir(path):
            return sum(_size(os.path.join(b, f)) for b, _, fs in os.walk(path) for f in fs)
        return os.stat(path).st_size
    except OSError:
        return 0


@contextlib.contextmanager
def watch(path, total, what='Copying', name='', into=None):
    """While the block writes path (a file, or a folder of files), says how much of total is there. into: part of a bigger job, that
    has a Slow of its own."""
    if total < BIG:
        yield
    else:
        s, start, over = into or Slow(what, total, name=name, eta=what == 'Copying'), into.done if into else 0, threading.Event()

        def look():
            while not over.wait(1 if FIRST >= 1 else FIRST):
                s.at(start + min(total, _size(path)))
        t = threading.Thread(target=look, daemon=True)
        t.start()
        try:
            yield
        finally:
            over.set()
            t.join()
            if into:
                into.done = start
    if into:
        into.add(total)


def copy(src, dst, keep_dates=False, into=None, size=None):
    """shutil.copyfile (or copy2)."""
    with watch(dst, os.path.getsize(src) if size is None else size, name=os.path.basename(src), into=into):
        (shutil.copy2 if keep_dates else shutil.copyfile)(src, dst)


def run(cmd, what, name=''):
    """Runs a program that prints its percentage (7-Zip, chdman). Returns (exit code, the rest of what it said)."""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=0x08000000 if IS_WINDOWS else 0)
    s, buf = Slow(what, 100, '%', name), b''
    try:
        while True:
            b = p.stdout.read1(4096)
            if not b:
                break
            buf = (buf + b)[-6000:]
            m = re.findall(rb'(\d+)(?:\.\d+)?%', buf[-300:])
            if m:
                s.at(int(m[-1]))
        code = p.wait()
    except BaseException:
        p.kill()
        raise
    finally:
        p.stdout.close()
    said = [x.strip() for x in re.split(r'[\x08\r\n]+', buf.decode('utf-8', 'replace'))]
    return code, '\n'.join(x for x in said if x and not re.search(r'\d%', x))[-1500:]


def unpack(seven, src, dest, *more, name='', ok=(0,)):
    """7-Zip unpacks src into dest. True when that worked; if not, what 7-Zip said is in the log."""
    code, said = run([seven, 'x', src, f'-o{dest}', '-y', '-bso0', '-bsp1', *more], 'Unpacking', name or os.path.basename(src))
    if code not in ok and said:
        say('  7-Zip said: ' + ' / '.join(said.split('\n')[:6]))
    return code in ok


def unzip(path, dest, name=''):
    with zipfile.ZipFile(path) as z:
        with watch(dest, sum(i.file_size for i in z.infolist()), 'Unpacking', name or os.path.basename(path)):
            z.extractall(dest)


def zip_files(z, files, name=''):
    """Adds {name in the zip: file} to z, as z.write does."""
    s = Slow('Packing', sum(os.path.getsize(f) for f in files.values()), name=name)
    for n in sorted(files):
        if os.path.getsize(files[n]) < BIG:
            z.write(files[n], n)
            s.add(os.path.getsize(files[n]))
            continue
        i = zipfile.ZipInfo.from_file(files[n], n)
        i.compress_type, i._compresslevel = z.compression, z.compresslevel
        with open(files[n], 'rb') as src, z.open(i, 'w') as out:
            for b in iter(lambda: src.read(8192), b''):   # (as z.write does: with other sizes the zip's bytes can differ)
                out.write(b)
                s.add(len(b))


def bad_in(z, name=''):
    """z.testzip(): the first damaged file in it, or None."""
    s = Slow('Checking', sum(i.file_size for i in z.infolist()), name=name)
    for i in z.infolist():
        try:
            with z.open(i) as f:
                for b in iter(lambda: f.read(CHUNK), b''):
                    s.add(len(b))
        except zipfile.BadZipFile:
            return i.filename
    return None


def move(src, dst):
    """shutil.move (from one drive to another it is a copy)."""
    with watch(dst, os.path.getsize(src), name=os.path.basename(src)):
        shutil.move(src, dst)


def pour(src, dst, total, what='Unpacking', name='', eta=False):
    """shutil.copyfileobj, for total bytes (0: not known, so nothing is said)."""
    s = Slow(what, total, name=name, eta=eta) if total else None
    for b in iter(lambda: src.read(CHUNK), b''):
        dst.write(b)
        if s:
            s.add(len(b))


def file_crc(path):
    s, r = Slow('Reading', os.path.getsize(path), name=os.path.basename(path)), 0
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(CHUNK), b''):
            r = zlib.crc32(b, r)
            s.add(len(b))
    return format(r & 0xFFFFFFFF, '08x')
