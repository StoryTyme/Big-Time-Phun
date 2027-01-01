"""files: does what the Files window asks for: copy, move, rename, delete, a new folder. A program of its own, so that the window goes on.

The rules: nothing is overwritten that wasn't agreed to; what is deleted or replaced goes to the Recycle Bin (the trash), and really goes only where there is
none and that was agreed to; what changes in the collection is recorded as a run is, so Rewind can take it back; and never while a run has the collection.

  files --job FOLDER    FOLDER has job.json: {What: copy, move, rename, delete or folder, Items: [path], To, Name, Same: both, replace or skip, Forever, Target}.
                        state.json there says how far it is, and a file named stop ends it."""

import errno
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time

from . import common as C
from . import known as K
from . import rewind as RW

CHUNK = 4 << 20
PART = '.copying.part'
BIG = 4 * 1024 ** 3 - 1   # the largest file a FAT32 card takes
RESERVED = re.compile(r'^(con|prn|aux|nul|com\d|lpt\d)(\..*)?$', re.I)
BIN = 'Recycle Bin' if C.IS_WINDOWS else 'Trash'


class Left(Exception):
    """Why one thing was left as it is."""


def discs_beside(p):
    """The disc of a Naomi game in the collection, in the folder with its zip's name."""
    if not p.lower().endswith('.zip') or os.path.basename(os.path.dirname(os.path.dirname(p))).lower() != 'arcade':
        return []
    from .clean_arcade import discs_of
    return discs_of(p)


class Stopped(Exception):
    pass


def name_of(p):
    return os.path.basename(p.rstrip('\\/')) or p


def bad_name(n):
    """Why something can't be called this, or ''."""
    if not n.strip() or n in ('.', '..'):
        return 'Type a name first.'
    if re.search(r'[<>:"/\\|?*\x00-\x1f]' if C.IS_WINDOWS else r'[/\x00]', n):
        return 'A name can not have any of these in it: < > : " / \\ | ? *' if C.IS_WINDOWS else 'A name can not have a / in it.'
    if C.IS_WINDOWS and (RESERVED.match(n) or n != n.rstrip('. ')):
        return 'Windows keeps that name for itself.' if RESERVED.match(n) else 'A name can not end with a dot or a space.'
    return ''


def size_of(p):
    """(files, bytes) of a file or folder."""
    if not os.path.isdir(p) or os.path.islink(p):
        return 1, os.lstat(p).st_size
    n = b = 0
    for base, _, files in os.walk(p):
        for f in files:
            try:
                b += os.lstat(os.path.join(base, f)).st_size
                n += 1
            except OSError:
                pass
    return n, b


def unused(p):
    """A name that is free: 'Ristar.zip' -> 'Ristar (2).zip'."""
    folder = os.path.isdir(p)
    base, ext = (p, '') if folder else os.path.splitext(p)
    n = 2
    while os.path.lexists(p):
        p, n = f'{base} ({n}){ext}', n + 1
    return p


def same_file(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


# ------------------------------------------------------------------ what is in the collection, and what stays as it is
def covered(p, target):
    """In one of the collection's system folders: what Rewind looks after."""
    from .remove_collection import FOLDERS
    if not target or C.is_drive_root(target) or not C.under(p, target) or C.same_path(p, target):
        return False
    return os.path.relpath(p, target).split(os.sep)[0].lower() in {f.lower() for f in FOLDERS.values()}


def stays(p, target):
    """Why this can't be moved, renamed or deleted from here, or ''."""
    from .gui import HERE
    if not p or os.path.ismount(p) or os.path.dirname(p.rstrip('\\/')) in ('', p.rstrip('\\/')):
        return 'That is a whole drive.'
    if target and C.same_path(p, target):
        return 'That is your collection as a whole. To clear it: Wipe collection..., on the Settings tab.'
    for q, why in ((target, 'Your collection is in there.'), (os.path.expanduser('~'), 'That is your own folder on this computer.'), (C.USER_DIR, 'These tools keep their settings in there.'),
                   (HERE, 'These tools are in there.'), (C.WORK_ROOT, 'These tools use that folder for their work.')):
        if q and C.under(q, p):
            return why
    if C.IS_WINDOWS and any(q and (C.under(p, q) or C.under(q, p)) for q in map(os.environ.get, ('SystemRoot', 'ProgramFiles', 'ProgramFiles(x86)', 'ProgramData'))):
        return 'Windows or its programs need that.'
    if target:
        if C.under(p, RW.home(target)) or C.under(RW.home(target), p):
            return 'Rewind keeps that, to take runs back. To clear it: Rewind..., on the Collection tab.'
        if covered(p, target):
            if len(os.path.relpath(p, target).split(os.sep)) == 1:
                return 'That is a whole system of your collection. To clear it: Wipe collection..., on the Settings tab.'
            if K.made_by_us(os.path.basename(p)):
                return 'These tools need that list.'
        if os.path.basename(p) == C.IN_USE:
            return 'A run is busy with your collection.'
    return ''


def art_of(p, target):
    """The box art that belongs to a game of the collection and to no other, or ''."""
    parts = os.path.relpath(p, target).split(os.sep)
    if len(parts) < 2 or 'cover art' in [x.lower() for x in parts] or os.path.isdir(p):
        return ''
    base = os.path.splitext(parts[-1])[0]
    pic = os.path.join(target, parts[0], 'Cover Art', *parts[1:-1], base + '.png')
    if not os.path.isfile(pic):
        return ''
    others = [x for x in os.listdir(os.path.dirname(p)) if os.path.splitext(x)[0].lower() == base.lower() and x.lower() != parts[-1].lower()]
    return '' if others else pic


# ------------------------------------------------------------------ the Recycle Bin
def _volume(p):
    """(its drive, such as C:\\, its kind, the file system) on Windows."""
    import ctypes
    k, root, fs = ctypes.windll.kernel32, ctypes.create_unicode_buffer(1024), ctypes.create_unicode_buffer(64)
    if not k.GetVolumePathNameW(ctypes.c_wchar_p(os.path.abspath(p)), root, 1024):
        return '', 0, ''
    k.GetVolumeInformationW(root, None, 0, None, None, None, fs, 64)
    return root.value, k.GetDriveTypeW(root), fs.value


def _bin_room(root):
    """How many bytes one file may have for this drive's Recycle Bin; 0: it has none."""
    import ctypes
    import winreg
    b = ctypes.create_unicode_buffer(64)
    total = shutil.disk_usage(root).total
    if not ctypes.windll.kernel32.GetVolumeNameForVolumeMountPointW(ctypes.c_wchar_p(root), b, 64):
        return 0
    guid = b.value[b.value.find('{'):].rstrip('\\')
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket\Volume' + '\\' + guid) as k:
            v = {}
            for n in ('NukeOnDelete', 'MaxCapacity'):
                try:
                    v[n] = winreg.QueryValueEx(k, n)[0]
                except OSError:
                    pass
        return 0 if v.get('NukeOnDelete') else int(v['MaxCapacity']) << 20 if 'MaxCapacity' in v else total // 20
    except OSError:
        return total // 20


def _trash_of(p):
    """The trash folder for a file (Linux, Mac), or '' when there is none."""
    home = os.path.expanduser('~')
    dev = os.lstat(p).st_dev
    if dev == os.stat(home).st_dev:
        return os.path.join(home, '.Trash') if sys.platform == 'darwin' else os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(home, '.local', 'share'), 'Trash')
    top = os.path.dirname(os.path.abspath(p))
    while not os.path.ismount(top):
        top = os.path.dirname(top)
    t = os.path.join(top, '.Trashes', str(os.getuid())) if sys.platform == 'darwin' else os.path.join(top, f'.Trash-{os.getuid()}')
    try:
        os.makedirs(t, mode=0o700, exist_ok=True)
        return t
    except OSError:
        return ''


def has_bin(p, size=0):
    """Whether this file or folder can go to the Recycle Bin. A card, a stick and a network folder have none."""
    try:
        if not C.IS_WINDOWS:
            return bool(_trash_of(p))
        root, kind, _ = _volume(p)
        return kind == 3 and len(os.path.abspath(p)) < 250 and size < _bin_room(root)
    except (OSError, ValueError):
        return False


def to_bin(p):
    p = os.path.abspath(p)
    if C.IS_WINDOWS:
        import ctypes
        from ctypes import wintypes as W

        class Op(ctypes.Structure):
            _fields_ = [('hwnd', W.HWND), ('wFunc', W.UINT), ('pFrom', ctypes.c_void_p), ('pTo', ctypes.c_void_p), ('fFlags', ctypes.c_ushort), ('fAnyOperationsAborted', W.BOOL),
                        ('hNameMappings', ctypes.c_void_p), ('lpszProgressTitle', W.LPCWSTR)]
            _pack_ = 1 if ctypes.sizeof(ctypes.c_void_p) == 4 else 8
        names = ctypes.create_unicode_buffer(p + '\0')
        # undo, no questions, no progress; but Windows asks itself if it would have to delete for good after all
        op = Op(None, 3, ctypes.cast(names, ctypes.c_void_p), None, 0x0040 | 0x0010 | 0x0004 | 0x0400 | 0x4000, False, None, None)
        code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if code or op.fAnyOperationsAborted or os.path.lexists(p):
            raise Left('another program has it open' if code in (32, 33) else 'you may not delete it' if code in (5, 0x78) else f'the {BIN} did not take it (code {code})')
        return
    t = _trash_of(p)
    if not t:
        raise Left(f'there is no {BIN} for it')
    if sys.platform == 'darwin':
        os.makedirs(t, exist_ok=True)
        os.rename(p, unused(os.path.join(t, os.path.basename(p))))
        return
    from urllib.parse import quote
    home = os.path.dirname(os.path.dirname(t)) if os.path.basename(t) == 'Trash' else ''
    came = quote(os.fsencode(p if home else os.path.relpath(p, os.path.dirname(t))))   # (as the bytes they are: a name here need not be proper text)
    for d in ('files', 'info'):
        os.makedirs(os.path.join(t, d), mode=0o700, exist_ok=True)
    base, n = os.path.basename(p), 1
    while True:
        name = base if n == 1 else f'{os.path.splitext(base)[0]}.{n}{os.path.splitext(base)[1]}'
        try:
            fd = os.open(os.path.join(t, 'info', name + '.trashinfo'), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except FileExistsError:
            n += 1
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(f"[Trash Info]\nPath={came}\nDeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n")
    try:
        os.rename(p, os.path.join(t, 'files', name))
    except OSError:
        os.remove(os.path.join(t, 'info', name + '.trashinfo'))
        raise


def for_good(p):
    def again(f, q, _):   # (a file that is marked read-only)
        os.chmod(q, stat.S_IWRITE | stat.S_IREAD)
        f(q)
    if os.path.isdir(p) and not os.path.islink(p):
        shutil.rmtree(p, onerror=again)
    else:
        try:
            os.remove(p)
        except PermissionError:
            again(os.remove, p, None)


def rewind_room(target):
    h = RW.home(target)
    used = RW._used(h) if os.path.isdir(h) else 0
    return max(0, RW.limit(target, used) - used)


# ------------------------------------------------------------------ before it is done: what there is to ask
def look(job):
    """{Files, Bytes, Stays: [[name, why]], Same: [names that are there already], Rewind: how many things it keeps, Bin: how many go there, NoBin: [names], Problem} of a
    job, changing nothing. Not for the window's own thread."""
    what, target, out = job['What'], job.get('Target') or '', {'Files': 0, 'Bytes': 0, 'Stays': [], 'Same': [], 'Rewind': 0, 'Bin': 0, 'NoBin': [], 'Problem': ''}
    to = job.get('To') or ''
    room = rewind_room(target) if target and os.path.isdir(target) and any(covered(x, target) for x in job['Items'] + [to]) else 0

    def goes(p, size):
        """Where something that is deleted or replaced goes."""
        nonlocal room
        if covered(p, target) and size <= room:
            room -= size
            out['Rewind'] += 1
        elif has_bin(p, size):
            out['Bin'] += 1
        else:
            out['NoBin'].append(name_of(p))
    far = 0
    for p in job['Items']:
        why = stays(p, target) if what != 'copy' else ''
        if not os.path.lexists(p):
            why = 'It is not there any more.'
        elif to and os.path.isdir(p) and C.under(to, p):
            why = 'A folder can not go into itself.'
        if why:
            out['Stays'].append([name_of(p), why])
            continue
        n, b = size_of(p)
        out['Files'] += n
        out['Bytes'] += b
        if what == 'delete':
            goes(p, b)
        elif what in ('copy', 'move'):
            dst = os.path.join(to, name_of(p))
            if what == 'copy' or os.lstat(p).st_dev != os.stat(to).st_dev:
                far += b
            if os.path.lexists(dst) and not same_file(p, dst):
                both = os.path.isdir(p) and os.path.isdir(dst)
                there = [os.path.join(base, f) for base, _, fs in os.walk(p) for f in fs] if both else [p]
                for f in there:
                    d = os.path.join(to, os.path.relpath(f, os.path.dirname(p)))
                    if os.path.lexists(d):
                        out['Same'].append(os.path.relpath(d, to))
                        goes(d, os.lstat(d).st_size)
            if C.IS_WINDOWS and b > BIG:
                fs = _volume(to)[2]
                if fs.upper() == 'FAT32' and any(os.path.getsize(f) > BIG for f in ([p] if os.path.isfile(p) else [os.path.join(x, y) for x, _, z in os.walk(p) for y in z])):
                    out['Problem'] = f'{name_of(p)} has a file of more than 4 GB. This card can not hold that: it is FAT32.'
    if to and not os.path.isdir(to):
        out['Problem'] = 'The folder it should go to is not there now.'
    elif to and target and C.under(to, RW.home(target)):
        out['Problem'] = 'Rewind keeps its own things in that folder.'
    elif far:
        free = shutil.disk_usage(to).free
        if far > free:
            from .pickwin import size_text
            out['Problem'] = f'That takes {size_text(far)}, and there is {size_text(free)} free.'
    return out


# ------------------------------------------------------------------ doing it
class Work:
    def __init__(self, folder):
        self.folder = folder
        with open(os.path.join(folder, 'job.json'), encoding='utf-8') as f:
            self.job = j = json.load(f)
        self.what, self.target, self.to, self.same = j['What'], j.get('Target') or '', j.get('To') or '', j.get('Same') or 'skip'
        self.left, self.made, self.did, self.told = [], [], 0, 0
        self.total, self.done, self.now = 0, 0, ''
        self.kept = {'Rewind': 0, 'Bin': 0, 'Gone': 0}
        self.point = None

    def tell(self, state='going', force=False, **more):
        now = time.monotonic()
        if not force and now - self.told < 0.15:
            return
        self.told = now
        x = dict(self.kept, State=state, Total=self.total, Done=self.done, Now=self.now, Did=self.did, Left=self.left, Made=self.made, Recorded=False)
        x.update(more)
        p = os.path.join(self.folder, 'state.json')
        with open(p + '.part', 'w', encoding='utf-8', errors='surrogatepass') as f:
            json.dump(x, f)
        C.replace(p + '.part', p)

    def check(self):
        if os.path.exists(os.path.join(self.folder, 'stop')):
            raise Stopped

    def covered(self, p):
        return self.point is not None and covered(p, self.target)

    # ---- letting go of something
    def gone(self, p):
        n = size_of(p)[1]
        if has_bin(p, n):
            to_bin(p)
            self.kept['Bin'] += 1
        elif self.job.get('Forever'):
            for_good(p)
            self.kept['Gone'] += 1
        else:
            raise Left(f'there is no {BIN} for it, so it was not deleted')

    def away(self, p):
        """One file, out of the way: kept by Rewind, in the Recycle Bin, or (agreed to) gone."""
        if not self.covered(p):
            return self.gone(p)
        before = sum(self.kept.values())
        RW.remove(p, self.gone)
        if sum(self.kept.values()) == before:
            self.kept['Rewind'] += 1

    def delete(self, p):
        if os.path.isdir(p) and not os.path.islink(p) and self.covered(p):
            for base, _, files in os.walk(p, topdown=False):
                for f in files:
                    self.check()
                    self.away(os.path.join(base, f))
                os.rmdir(base)
            return
        more = [x for x in [art_of(p, self.target)] if x] + discs_beside(p) if self.covered(p) else []
        self.away(p)
        for x in more:
            self.away(x)
            self.kept['Rewind'] -= 1   # (the game counts, not its picture or disc)
        if any(x.lower().endswith('.chd') for x in more):
            try:
                os.rmdir(p[:-4])
            except OSError:
                pass

    # ---- copying and moving
    def copy_file(self, src, dst):
        part = dst + PART
        try:
            with open(src, 'rb') as i, open(part, 'wb') as o:
                while True:
                    self.check()
                    b = i.read(CHUNK)
                    if not b:
                        break
                    o.write(b)
                    self.done += len(b)
                    self.tell()
                o.flush()
                os.fsync(o.fileno())
            if os.path.getsize(part) != os.path.getsize(src):
                raise Left('it changed while it was copied')
            try:
                shutil.copystat(src, part)
            except OSError:
                pass   # (a card that keeps no such things)
            self.put(part, dst)
        finally:
            if os.path.lexists(part):
                os.remove(part)

    def put(self, part, dst):
        if os.path.lexists(dst):
            self.away(dst)
        C.replace(part, dst)

    def place(self, src, dst):
        """Where a file goes: its new path, or None when it is skipped."""
        if not os.path.lexists(dst):
            return dst
        if same_file(src, dst):
            if self.what == 'move':
                raise Left('it is there already')
            return unused(dst)
        if os.path.isdir(dst):
            raise Left('there is a folder of that name')
        return dst if self.same == 'replace' else unused(dst) if self.same == 'both' else None

    def one(self, src, dst):
        """One file, copied or moved."""
        self.check()
        self.now = os.path.basename(src)
        size = os.lstat(src).st_size
        if os.path.islink(src):
            raise Left('it is a link, not a file')
        dst = self.place(src, dst)
        if dst is None:
            self.done += size
            raise Left('there is one of that name already')
        C.mkdir(os.path.dirname(dst))
        if self.what == 'copy':
            self.copy_file(src, dst)
        else:
            self.move_file(src, dst)
        return dst

    def move_file(self, src, dst):
        size = os.path.getsize(src)
        mine, there = self.covered(src), self.covered(dst)
        pic = art_of(src, self.target) if mine and not there else ''
        # (Rewind knows a file by its size and date: one that takes the place of another that looks the same to it is copied)
        alike = mine and there and os.path.exists(dst) and RW._stat(src) == RW._stat(dst)
        if os.stat(src).st_dev == os.stat(os.path.dirname(dst)).st_dev and not alike:
            if os.path.lexists(dst):
                self.away(dst)
            if mine:
                RW.renamed(src, dst) if there else RW.moved(src, dst)
            os.rename(src, dst)
            self.done += size
        else:
            self.copy_file(src, dst)
            if mine:
                RW.remove(src)
            else:
                for_good(src)   # (it is where it should be now)
        if pic:
            RW.remove(pic)

    def carry(self, src):
        """One of the things that were picked: a file, or a folder with all that is in it."""
        dst = os.path.join(self.to, name_of(src))
        if not os.path.isdir(src) or os.path.islink(src):
            self.made.append(self.one(src, dst))
            self.did += 1
            return
        if C.under(self.to, src):
            raise Left('a folder can not go into itself')
        if os.path.lexists(dst):
            if same_file(src, dst):
                if self.what == 'move':
                    raise Left('it is there already')
                dst = unused(dst)
            elif self.same == 'both' or not os.path.isdir(dst):
                dst = unused(dst)
        whole = self.what == 'move' and not os.path.lexists(dst) and not self.covered(src) and not self.covered(dst) and os.stat(src).st_dev == os.stat(self.to).st_dev
        if whole:
            size = size_of(src)[1]
            os.rename(src, dst)
            self.done += size
        else:
            todo = [(base, list(files)) for base, _, files in os.walk(src)]
            for base, files in todo:
                to = os.path.normpath(os.path.join(dst, os.path.relpath(base, src)))
                C.mkdir(to)
                for f in files:
                    try:
                        self.one(os.path.join(base, f), os.path.join(to, f))
                    except (Left, OSError) as e:
                        self.say_left(os.path.join(name_of(src), os.path.relpath(os.path.join(base, f), src)), e)
            if self.what == 'move':
                for base, _ in reversed(todo):
                    try:
                        os.rmdir(base)
                    except OSError:
                        pass   # (something stayed in it)
        self.made.append(dst)
        self.did += 1

    def rename(self, src, name):
        why = bad_name(name)
        if why:
            raise Left(why)
        dst = os.path.join(os.path.dirname(src), name)
        if os.path.lexists(dst) and not same_file(src, dst):
            raise Left('there is one of that name already')
        pic = art_of(src, self.target) if self.covered(src) else ''
        files = [src] if os.path.isfile(src) else [os.path.join(b, f) for b, _, fs in os.walk(src) for f in fs]
        if self.covered(src):
            for f in files:
                RW.renamed(f, dst + f[len(src):])
        os.rename(src, dst)
        self.made.append(dst)
        self.did += 1
        if pic:
            to = os.path.join(os.path.dirname(pic), os.path.splitext(name)[0] + '.png')
            if not os.path.lexists(to):
                RW.renamed(pic, to)
                os.rename(pic, to)

    def say_left(self, name, e):
        if isinstance(e, Left):
            why = str(e)
        else:
            n = getattr(e, 'winerror', None) or 0
            why = ('another program has it open' if n in (32, 33) else 'there is no room left' if e.errno == errno.ENOSPC or n == 112 else 'the file is too big for this card' if e.errno == errno.EFBIG or n == 223
                   else 'this computer does not let you change it' if isinstance(e, PermissionError) else 'it is not there any more' if isinstance(e, FileNotFoundError) else f'{e.strerror or e}')
        self.left.append([name, why])

    def run(self):
        j, items = self.job, self.job['Items']
        touches = [x for x in items if self.what != 'copy'] + ([self.to] if self.to else [])
        mine = [x for x in touches if self.target and C.under(x, self.target)]
        try:
            if self.to and not os.path.isdir(self.to):
                raise SystemExit('The folder it should go to is not there now, so nothing was changed.')
            if mine:
                C.hold_collection(self.target, now=True)
                if any(covered(x, self.target) for x in mine) and self.what != 'folder':
                    self.point = RW.begin(self.target, title(j))
                    if self.point is None:
                        raise SystemExit('Rewind could not write down what there is now, so nothing was changed.')
            if self.what in ('copy', 'move'):
                self.total = sum(size_of(x)[1] for x in items if os.path.lexists(x))
            for p in items:
                self.now = name_of(p)
                self.tell()
                try:
                    self.check()
                    why = stays(p, self.target) if self.what not in ('copy', 'folder') else ''
                    if why:
                        raise Left(why)
                    if self.what == 'delete':
                        self.delete(p)
                        self.did += 1
                    elif self.what == 'rename':
                        self.rename(p, j['Name'])
                    elif self.what == 'folder':
                        os.mkdir(p)
                        self.made.append(p)
                        self.did += 1
                    else:
                        self.carry(p)
                except (Left, OSError) as e:
                    self.say_left(name_of(p), e)
            state = 'done'
        except Stopped:
            state = 'stopped'
        recorded = RW.finish(self.target, self.point) if self.point else None
        self.tell(state, True, Recorded=bool(recorded))
        return 0


def title(j):
    """What Rewind calls it."""
    n, word = len(j['Items']), {'copy': 'copied in', 'move': 'moved', 'rename': 'renamed', 'delete': 'deleted'}[j['What']]
    return f"Files: {C.readable(name_of(j['Items'][0])) if n == 1 else f'{n:,} things'} {word}"


def add_parser(sub):
    p = sub.add_parser('files', description=__doc__)   # (for the window: not in the list of commands)
    p.add_argument('--job', required=True)
    p.set_defaults(func=run)
    return p


def run(a):
    w = Work(a.job)
    try:
        return w.run()
    except SystemExit as e:
        w.tell('refused', True, Why=str(e.code))
        return 1


# ------------------------------------------------------------------ the window's side
class Job:
    """One that is going on, in a program of its own. done(state) is called in the window when it is over."""
    def __init__(self, app, job, done):
        import tempfile
        from .gui import romtools_cmd, tool_env
        self.app, self.job, self.done = app, job, done
        self.folder = tempfile.mkdtemp(prefix='romtools-files-')
        with open(os.path.join(self.folder, 'job.json'), 'w', encoding='utf-8', errors='surrogatepass') as f:
            json.dump(job, f)
        self.err = open(os.path.join(self.folder, 'err.txt'), 'wb')
        self.p = subprocess.Popen(romtools_cmd() + ['files', '--job', self.folder], env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=self.err,
                                  creationflags=0x08000000 if C.IS_WINDOWS else 0)
        self.state = {}
        self.look()

    def read(self):
        try:
            with open(os.path.join(self.folder, 'state.json'), encoding='utf-8', errors='surrogatepass') as f:
                self.state = json.load(f)
        except (OSError, ValueError):
            pass
        return self.state

    def look(self):
        over = self.p.poll() is not None
        self.read()
        if not over:
            return self.app.root.after(120, self.look)
        self.err.close()
        if self.state.get('State') in (None, 'going'):
            with open(os.path.join(self.folder, 'err.txt'), encoding='utf-8', errors='replace') as f:
                self.state = dict(self.state, State='broken', Why=f.read().strip()[-600:])
        self.app.files_job = None
        shutil.rmtree(self.folder, ignore_errors=True)
        self.done(self.state)

    def stop(self, wait=0):
        with open(os.path.join(self.folder, 'stop'), 'w'):
            pass
        if wait:
            try:
                self.p.wait(wait)
            except subprocess.TimeoutExpired:
                self.p.kill()
