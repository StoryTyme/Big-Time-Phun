"""A log file for every run, kept in tools/roms/logs: everything the run prints, plus what helps find a problem
(versions, the command, the settings, and the full Python traceback when something goes wrong).

Steps a run starts (update starting clean-roms, ...) get ROM_LOG_FILE and write into the same file, so one run is one
log. The newest KEEP runs are kept. Rating keys are masked if they ever show up in the text.
"""
import datetime
import faulthandler
import glob
import os
import platform
import sys
import threading
import time
import traceback

from . import __version__
from . import common as C

LOG_DIR = C.LOG_DIR
KEEP = 30
SECRET_VARS = ('IGDB_CLIENT_ID', 'IGDB_CLIENT_SECRET', 'RAWG_API_KEY', 'RA_API_KEY', 'OCR_SPACE_API_KEY')

_file = None
_path = None
_started = None
_shared = False
_lock = threading.Lock()


def _secret_name(k):
    """A setting whose value is never written: the rating keys and any password (ROM_SFTP_PASSWORD...)."""
    return k in SECRET_VARS or 'PASSWORD' in k.upper()


def _secrets():
    return [v for k, v in os.environ.items() if _secret_name(k) and len(v) >= 4]


def _write(text):
    if _file is None or not text:
        return
    for s in _secrets():
        text = text.replace(s, '***')
    with _lock:
        try:
            _file.write(text)
            _file.flush()
        except (OSError, ValueError):
            pass


class _Tee:
    """sys.stdout / sys.stderr: to the screen as before, and to the log."""
    def __init__(self, stream):
        self.stream = stream

    def write(self, text):
        n = self.stream.write(text) if self.stream else len(text)
        _write(text)
        return n

    def flush(self):
        if self.stream:
            self.stream.flush()

    def __getattr__(self, name):
        return getattr(self.stream, name)


def only(text):
    """A line for the log alone, not shown."""
    _write(text.rstrip('\n') + '\n')


def path():
    return _path


def take_in(part):
    """Puts the log of a step that ran beside others into this one, and removes it."""
    if not part or _file is None:
        return
    try:
        with open(part, encoding='utf-8', errors='replace', newline='') as f:
            for text in iter(lambda: f.read(1 << 20), ''):
                _write(text)
        os.remove(part)
    except OSError:
        pass


def _prune():
    """Keeps the newest KEEP runs: a run is the files named with its start time (PowerShell steps log beside it)."""
    runs = {}
    for f in glob.glob(os.path.join(LOG_DIR, '*.log')):
        runs.setdefault(os.path.basename(f)[:17], []).append(f)
    for stamp in sorted(runs, reverse=True)[KEEP:]:
        for old in runs[stamp]:
            try:
                os.remove(old)
            except OSError:
                pass


def start(argv, command):
    """Opens the log (a new one, or the run's own when this is one of its steps) and copies the output into it."""
    global _file, _path, _started, _shared
    if command in ('gui', 'vouch', 'next') or (command == 'dat-seed' and '--check' in argv):
        return None
    _started = time.time()
    shared = os.environ.get('ROM_LOG_FILE', '')
    _shared = bool(shared)
    try:
        if shared:
            _path = shared
        else:
            os.makedirs(LOG_DIR, exist_ok=True)
            stamp = datetime.datetime.now().strftime('%Y-%m-%d %H%M%S')
            _path = os.path.join(LOG_DIR, f'{stamp} {command}.log')
            os.environ['ROM_LOG_FILE'] = _path   # the steps it starts write here too
            _prune()
        _file = open(_path, 'a', encoding='utf-8', errors='replace', newline='')
    except OSError:
        _file = _path = None
        return None
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    head = [f"===== {now}  romtools {' '.join(argv)}"]
    if not shared:
        head += [f"Kid-Boffo's ROM Utilities {__version__}, Python version",
                 f'System: {platform.platform()}; Python {platform.python_version()}; {os.cpu_count()} processors',
                 f'Folder: {os.getcwd()}']
        head += [f"{k}={'***' if _secret_name(k) else v}" for k, v in sorted(os.environ.items()) if k.startswith('ROM_') and k != 'ROM_LOG_FILE']
    _write('\n'.join(head) + '\n')
    try:
        faulthandler.enable(file=_file, all_threads=True)   # a crash of Python itself still leaves its traceback
    except (OSError, ValueError, AttributeError):
        pass
    sys.stdout = _Tee(sys.stdout)
    sys.stderr = _Tee(sys.stderr)
    if not shared:
        print(f'Log: {_path}', flush=True)
    return _path


def error(exc):
    """The full traceback of an error the run reports in one line."""
    _write('Traceback (in the log only):\n' + ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__)))


def where(code):
    """After a failure: where the log is."""
    if code and _file is not None and not _shared:
        print(f'The full log, with the details of what went wrong: {_path}', file=sys.stderr, flush=True)


def end(code):
    if _file is None:
        return
    took = int(time.time() - (_started or time.time()))
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    _write(f'===== {now}  exit code {code} (took {took // 3600}:{took // 60 % 60:02d}:{took % 60:02d})\n')
