"""Several cartridge systems built at once (update). Each system is a clean-roms run of its own anyway; on an SSD a few of them side
by side finish about 2.5 times sooner. On a hard drive they would only keep moving its heads, so there it stays one at a time.
Their output is shown one system after another, the first one live, and the log keeps that order too."""
import os
import queue
import subprocess
import sys
import threading

from . import common as C
from . import runlog
from . import slow
from .common import say, warn

ALONE = ('NDS', '3DS')   # games read whole, up to 512 MB each, or too big to gain anything


def is_ssd(path):
    """True only when the drive itself says it is an SSD, and it isn't a stick, a memory card or a network folder."""
    p = os.path.abspath(path)
    while not os.path.exists(p) and os.path.dirname(p) != p:
        p = os.path.dirname(p)
    try:
        if C.IS_WINDOWS:
            return _windows(p)
        if C.IS_MAC:
            import plistlib
            while not os.path.ismount(p):
                p = os.path.dirname(p)
            r = subprocess.run(['diskutil', 'info', '-plist', p], capture_output=True, timeout=15)
            d = plistlib.loads(r.stdout)
            return d.get('SolidState') is True and not d.get('RemovableMedia')
        return _linux(p)
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return False


def _windows(p):
    import ctypes
    from ctypes import wintypes as W
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.restype = W.HANDLE
    k.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, ctypes.c_void_p, W.DWORD, W.DWORD, W.HANDLE]
    k.DeviceIoControl.argtypes = [W.HANDLE, W.DWORD, ctypes.c_void_p, W.DWORD, ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD), ctypes.c_void_p]
    k.CloseHandle.argtypes = [W.HANDLE]
    root = ctypes.create_unicode_buffer(1024)
    if not k.GetVolumePathNameW(ctypes.c_wchar_p(p), root, 1024) or k.GetDriveTypeW(root) != 3:   # (3: not removable, not a network drive)
        return False
    volume = ctypes.create_unicode_buffer(1024)
    if not k.GetVolumeNameForVolumeMountPointW(root, volume, 1024):
        return False
    h = k.CreateFileW(volume.value.rstrip('\\'), 0, 3, None, 3, 0, None)   # (no rights asked for: only the drive's description)
    if h in (None, W.HANDLE(-1).value):
        return False
    try:
        ask, got, n = (W.DWORD * 3)(7, 0, 0), (ctypes.c_ubyte * 12)(), W.DWORD()   # StorageDeviceSeekPenaltyProperty
        ok = k.DeviceIoControl(h, 0x2D1400, ask, 12, got, 12, ctypes.byref(n), None)
        return bool(ok) and n.value >= 9 and got[8] == 0
    finally:
        k.CloseHandle(h)


def _linux(p):
    dev = os.stat(p).st_dev
    d = os.path.realpath(f'/sys/dev/block/{os.major(dev)}:{os.minor(dev)}')
    if os.path.exists(os.path.join(d, 'partition')):
        d = os.path.dirname(d)
    if os.path.basename(d).startswith('mmcblk'):
        return False
    def read(name):
        with open(os.path.join(d, name)) as f:
            return f.read().strip()
    return read('queue/rotational') == '0' and read('removable') == '0'


def limits(wanted=None):
    """(systems at once, threads for each). wanted: a number, or None for automatic, which is 1 on a small processor. The number of
    games worked on at once (--threads) is shared out among them."""
    cpus = os.cpu_count() or 2
    v = (os.environ.get('ROM_THREADS') or '').strip().lower()
    total = int(v) if v.isdigit() and int(v) > 0 else cpus if v == 'max' else max(1, cpus - 1)
    n = wanted or (4 if cpus >= 12 else 2 if cpus >= 6 else 1)
    n = max(1, min(n, total))
    return n, max(1, -(-total // n))


def candidates(systems, wanted=None):
    """The systems of a build that can go side by side: their games, the collection and the temporary folder are on an SSD (not looked
    at when a number was asked for), and none is one big archive to unpack first (that keeps the drive and processor busy by itself)."""
    from .clean_roms import SYSTEMS
    fast = {}

    def ssd(p):
        k = os.path.splitdrive(os.path.abspath(p))[0] if C.IS_WINDOWS else p
        if k not in fast:
            fast[k] = is_ssd(p)
        return fast[k]
    if not wanted and not (ssd(C.CURATED_ROOT) and ssd(C.WORK_ROOT)):
        return []
    out, taken = [], []
    for s in SYSTEMS:
        if s['Name'] not in systems or s['Name'] in ALONE:
            continue
        src = [x for x in list(s['Sources']) + C.acquired_folders(s['Folder']) + C.extra_sources(s['Name']) if os.path.exists(x)]
        if not src or any(not os.path.isdir(x) for x in src) or not wanted and not all(ssd(x) for x in src):
            continue
        # sets kept unpacked are shared in the temporary folder: two systems reading one folder would unpack the same files
        if C.KEEP_UNPACKED and any(C.under(x, y) or C.under(y, x) for x in src for y in taken):
            continue
        taken += src
        out.append(s['Name'])
    return [s for s in systems if s in out]


def _show(text):
    """To the screen or window only: the log gets each run's own log, once it ends."""
    stream = getattr(sys.stdout, 'stream', sys.stdout)
    if not stream:
        return
    with C._print_lock:
        try:
            stream.write(text)
        except UnicodeEncodeError:
            enc = getattr(stream, 'encoding', None) or 'ascii'
            stream.write(text.encode(enc, 'replace').decode(enc))
        stream.flush()


class _Job:
    def __init__(self, title, args, env, log):
        self.title, self.log, self.lines = title, log, queue.Queue()
        self.p = subprocess.Popen(C.tool_command(args), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding='utf-8', errors='replace', bufsize=1)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.lines.put(line)
        self.lines.put(None)


def run_together(jobs, n, threads):
    """jobs: (system, title, arguments). Runs up to n at a time and gives [(title, exit code)] in the same order."""
    say(f'\nBuilding up to {n} systems at once ({len(jobs)} in all). Each is shown when the one before it is done.')
    started, slots, stop, codes = [queue.Queue(1) for _ in jobs], threading.Semaphore(n), threading.Event(), []
    live, lock = [], threading.Lock()

    def start_all():
        for (name, title, args), box in zip(jobs, started):
            slots.acquire()
            log = os.path.splitext(runlog.path())[0] + f' - {name}.log' if runlog.path() else ''
            env = C.tool_environment()
            env.update(PYTHONIOENCODING='utf-8:replace', ROM_THREADS=str(threads))
            if log:
                env['ROM_LOG_FILE'] = log
            if not C.KEEP_UNPACKED:   # a folder of its own: what one run cleans up is never in use by another
                env['ROM_WORKSPACE'] = os.path.join(C.WORK_ROOT, f'build-{name}')
            with lock:
                if stop.is_set():
                    return
                try:
                    j = _Job(title, args, env, log)
                except OSError as e:
                    box.put(e)
                    slots.release()
                    continue
                live.append(j)
            box.put(j)
            threading.Thread(target=lambda j=j: (j.p.wait(), slots.release()), daemon=True).start()
    threading.Thread(target=start_all, daemon=True).start()
    try:
        for (name, title, args), box in zip(jobs, started):
            j = _wait(box)
            say(f'\n##### {title}')
            if isinstance(j, OSError):
                warn(f'It could not be started: {j}')
                codes.append((title, 1))
                continue
            while True:
                line = _wait(j.lines)
                if line is None:
                    break
                if not (slow.LINE.match(line.rstrip()) and not j.lines.empty()):   # (how far something was before its turn came: old news)
                    _show(line)
            codes.append((title, j.p.wait()))
            runlog.take_in(j.log)
            try:
                os.rmdir(os.path.join(C.WORK_ROOT, f'build-{name}'))   # (only when empty)
            except OSError:
                pass
    finally:
        stop.set()
        with lock:
            for j in live:   # stopped or failed here: none goes on by itself
                if j.p.poll() is None:
                    j.p.terminate()
    return codes


def _wait(q):
    """get() that Ctrl+C can interrupt, on Windows too."""
    while True:
        try:
            return q.get(timeout=0.5)
        except queue.Empty:
            pass
