"""rewind: takes back what a run did to the collection, and puts it back again (redo).

Every run that changes the collection (a build, a pull, added games, hacks, homebrew, a wipe) is recorded by itself: which files
were there before and after it. What it deletes is moved aside instead, next to the collection in "<collection> rewind", and the
reports and lists are kept as they were. Rewinding a run takes away the games it added, puts back the ones it deleted or
replaced, and puts the reports and lists back with them. Runs are taken back newest first, so going back to one also takes back
the ones after it. Nothing is deleted by a rewind either: what it takes away is moved aside, for --redo.

A file that was changed or moved since is left alone, and named. There is a limit to the room this takes (--space, 10% of the free
space on the collection's drive unless you choose otherwise): the oldest runs make room for new ones, and runs older than 30 days
go. A file that doesn't fit is really deleted, and the run says so. A new run ends the chance to redo what was rewound before it.
"""
# <collection> rewind/
#   files/<key>                 the reports and lists as they were, one copy of each version
#   <when>/point.json           {Version, Id, Title, Group, Started, Ended, State, Computer, Pid, Pinned, New: [[file, size, time, (where it goes back to)]],
#                                Gone: [[file, size, time, where]], Left: [[file, why]], Turns}
#   <when>/before.gz            the files there were, until the run has ended: size, time (ns) and path on each line
#   <when>/moved-<pid>.txt      what is moved aside, written before it is done: path, tab, where
#   <when>/aside<n>/...         the files moved aside
# File names are relative to the collection, with /. "where" is relative to the folder the collection is in, or '' when it was not kept.
import argparse
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import sys
import threading
import time

from . import common as C
from . import slow as SL
from .common import I, say, warn

SPACE_FILE = os.path.join(C.USER_DIR, 'rewind.json')
DEFAULT_SPACE = '10%'
DAYS = 30
OPEN, DONE, UNDONE, TURNING = 'running', 'done', 'undone', 'turning'
SMALL = 64 * 1024 ** 2   # a report or list bigger than this is not one of ours
_lock = threading.Lock()
_room = {}   # {point folder: bytes this process may still move aside}


# ------------------------------------------------------------------ where things are, and how much room they may take
def home(root):
    from .host import beside
    return beside(root, 'rewind')


def _abs(root, where):
    return os.path.join(os.path.dirname(home(root)), *where.split('/'))


def _where(root, path):
    return os.path.relpath(path, os.path.dirname(home(root))).replace(os.sep, '/')


def read_space():
    try:
        with open(SPACE_FILE, encoding='utf-8-sig') as f:
            return str(json.load(f)['Space'])
    except (OSError, ValueError, KeyError, TypeError):
        return DEFAULT_SPACE


def space_arg(v):
    """'10%', '50 GB' or '50': as it is saved."""
    m = re.fullmatch(r'\s*(\d+(?:[.,]\d+)?)\s*(%|GB|TB|)\s*', str(v), I)
    n = float(m.group(1).replace(',', '.')) if m else -1
    if not m or m.group(2) == '%' and n > 90:
        raise argparse.ArgumentTypeError('use a share of the free space, such as 10% (90% at most), or a size, such as 50 GB')
    return f"{n:g}{'%' if m.group(2) == '%' else ' ' + (m.group(2) or 'GB').upper()}"


def save_space(v):
    v = space_arg(v)
    C.mkdir(C.USER_DIR)
    with open(SPACE_FILE + '.part', 'w', encoding='utf-8') as f:
        json.dump({'Space': v}, f)
    C.replace(SPACE_FILE + '.part', SPACE_FILE)
    return v


def _used(folder, skip=()):
    n = 0
    for base, dirs, files in os.walk(folder):
        if base == folder:
            dirs[:] = [d for d in dirs if d not in skip]
        for f in files:
            try:
                n += os.path.getsize(os.path.join(base, f))
            except OSError:
                pass
    return n


def limit(root, used=None):
    """How many bytes may be kept in all."""
    v = os.environ.get('ROM_REWIND_SPACE') or read_space()
    try:
        v = space_arg(v)
    except argparse.ArgumentTypeError:
        v = DEFAULT_SPACE
    if v.endswith('%'):
        d = os.path.abspath(root)
        while not os.path.isdir(d) and os.path.dirname(d) != d:
            d = os.path.dirname(d)
        try:
            free = shutil.disk_usage(d).free
        except OSError:
            return 0
        return int((free + (_used(home(root)) if used is None else used)) * float(v[:-1]) / 100)
    n, unit = v.split()
    return int(float(n) * 1024 ** (4 if unit == 'TB' else 3))


def size_text(n):
    return f'{n / 1024 ** 3:,.1f} GB' if n >= 1024 ** 3 else f'{n / 1024 ** 2:,.1f} MB' if n >= 1024 ** 2 / 10 else f'{n / 1024:,.0f} KB'


# ------------------------------------------------------------------ the files of the collection
def listing(root):
    """{path with /: (size, time)} of every file in the system folders."""
    from .remove_collection import FOLDERS
    out, stack = {}, [f for f in dict.fromkeys(FOLDERS.values()) if os.path.isdir(os.path.join(root, f))]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(os.path.join(root, *d.split('/'))) as it:
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        stack.append(f'{d}/{e.name}')
                    elif not e.name.endswith(('.part', '.tmp')):
                        s = e.stat()
                        out[f'{d}/{e.name}'] = (s.st_size, s.st_mtime_ns)
        except OSError:
            pass
    return out


def _is_list(rel):
    """Reports, lists and playlists: rewritten in place, so a copy of each version is kept."""
    n = rel.rsplit('/', 1)[-1].lower()
    return n.startswith('_') or n.endswith('.m3u')


def _key(rel, st):
    return hashlib.sha1(f'{rel.lower()}|{st[0]}|{st[1]}'.encode('utf-8', 'surrogatepass')).hexdigest()[:24]


def _stat(path):
    try:
        s = os.stat(path)
        return s.st_size, s.st_mtime_ns
    except OSError:
        return None


# ------------------------------------------------------------------ the runs recorded
def _write(p):
    path = os.path.join(p['_dir'], 'point.json')
    with open(path + '.part', 'w', encoding='utf-8', errors='surrogatepass') as f:   # (Linux: a file's name need not be proper text)
        json.dump({k: v for k, v in p.items() if not k.startswith('_')}, f, ensure_ascii=False)
    for n in range(20):
        try:
            return os.replace(path + '.part', path)
        except PermissionError:   # (being read by the window this moment)
            if n == 19:
                raise
            time.sleep(0.1)


def points(root):
    """The recorded runs, oldest first."""
    h, out = home(root), []
    for n in os.listdir(h) if os.path.isdir(h) else []:
        try:
            with open(os.path.join(h, n, 'point.json'), encoding='utf-8', errors='surrogatepass') as f:
                p = json.load(f)
            p['_dir'] = os.path.join(h, n)
            p['New'], p['Gone'], p['Left'] = p.get('New') or [], p.get('Gone') or [], p.get('Left') or []
            out.append(p)
        except (OSError, ValueError, AttributeError, TypeError):
            pass
    return sorted(out, key=lambda p: (p.get('Started') or 0, p['Id']))


def _alive(pid):
    try:
        if C.IS_WINDOWS:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.OpenProcess(0x1000, False, int(pid))
            if not h:
                return False
            code = ctypes.c_ulong()
            k.GetExitCodeProcess(h, ctypes.byref(code))
            k.CloseHandle(h)
            return code.value == 259
        os.kill(int(pid), 0)
        return True
    except PermissionError:
        return True
    except (OSError, ValueError, TypeError):
        return False


def going_on(p):
    """Its run is still busy (a run on another computer counts as busy while it holds the collection)."""
    if p['State'] != OPEN:
        return False
    if p.get('Computer') == platform.node():
        return _alive(p.get('Pid'))
    return os.path.exists(os.path.join(p.get('Root') or '', C.IN_USE))


def held(p):
    """Bytes a run keeps aside (without the reports and lists)."""
    return sum(g[1] for g in p['Gone'] if f"/{p['Id']}/" in g[3])


def lost(p):
    """The files a rewind of this run can't bring back: they didn't fit."""
    return [g for g in p['Gone'] if not g[3]]


def games(files):
    return [f for f in files if not _is_list(f[0]) and '/Cover Art/' not in f[0]]


# ------------------------------------------------------------------ recording a run
def begin(root, title, group='', pinned=False):
    """Called when a run has the collection for itself, before it changes anything. Returns the point, or None (no place for it)."""
    root = os.path.abspath(root)
    h = home(root)
    try:
        for p in points(root):   # one that was cut short
            if p['State'] == OPEN:
                finish(root, p)
            elif p['State'] == TURNING:
                turn(root, p)
        now = time.time()
        before = listing(root)
        used = _tidy(root, before)
        from .swap import let_go
        gone, size = let_go(root, {g[3] for p in points(root) for g in p['Gone'] if g[3]})
        if gone:
            say(f"  {C.many(gone, 'old version')} that a better one replaced more than {DAYS} days ago {'is' if gone == 1 else 'are'} deleted now ({size_text(size)})")
        name = time.strftime('%Y-%m-%d %H%M%S', time.localtime(now))
        n = 1
        while os.path.exists(os.path.join(h, name + (f' {n}' if n > 1 else ''))):
            n += 1
        p = {'Version': 1, 'Id': name + (f' {n}' if n > 1 else ''), 'Title': title, 'Group': group, 'Started': now, 'Ended': 0, 'State': OPEN, 'Root': root,
             'Computer': platform.node(), 'Pid': os.getpid(), 'Pinned': pinned, 'New': [], 'Gone': [], 'Left': [], 'Turns': 0}
        p['_dir'] = os.path.join(h, p['Id'])
        C.mkdir(p['_dir'])
        C.mkdir(os.path.join(h, 'files'))
        for rel, st in before.items():
            if _is_list(rel) and st[0] <= SMALL:
                to = os.path.join(h, 'files', _key(rel, st))
                if not os.path.exists(to):
                    shutil.copy2(os.path.join(root, *rel.split('/')), to + '.part')
                    C.replace(to + '.part', to)
        with gzip.open(os.path.join(p['_dir'], 'before.gz'), 'wt', encoding='utf-8', errors='surrogatepass', newline='\n', compresslevel=3) as f:
            f.writelines(f'{s}\t{t}\t{rel}\n' for rel, (s, t) in before.items())
        with open(os.path.join(p['_dir'], 'room.txt'), 'w', encoding='ascii') as f:
            f.write(str(-1 if pinned else max(0, limit(root, used) - used)))
        _write(p)
    except OSError as e:
        warn(f'Rewind: this run is not recorded, so it cannot be taken back ({e})')
        return None
    p['_before'] = before
    os.environ['ROM_REWIND'], os.environ['ROM_REWIND_ROOT'] = p['_dir'], root
    return p


def _tidy(root, now_there=None, all_=False):
    """Lets go of what is not kept any longer. Returns the bytes still in use."""
    h, now = home(root), time.time()
    lst = points(root)
    for p in list(lst):
        if all_ or p['State'] == UNDONE or now - (p.get('Ended') or p['Started']) > DAYS * 86400:
            shutil.rmtree(p['_dir'], ignore_errors=True)
            lst.remove(p)
    if not os.path.isdir(h):
        return 0
    known, now_there = {os.path.basename(p['_dir']) for p in lst}, now_there or listing(root)
    for n in os.listdir(h):   # a folder without its record
        if n != 'files' and n not in known and os.path.isdir(os.path.join(h, n)):
            shutil.rmtree(os.path.join(h, n), ignore_errors=True)
    used = _used(h)
    top = limit(root, used)
    while used > top and lst and not lst[0].get('Pinned'):
        used -= _used(lst[0]['_dir'])
        shutil.rmtree(lst.pop(0)['_dir'], ignore_errors=True)
    keep = {g[3].rsplit('/', 1)[-1] for p in lst for g in p['Gone'] if '/files/' in g[3]} | {_key(r, s) for r, s in now_there.items() if _is_list(r)}
    d = os.path.join(h, 'files')
    for n in os.listdir(d) if os.path.isdir(d) else []:
        if all_ or n not in keep:
            try:
                os.remove(os.path.join(d, n))
            except OSError:
                pass
    for x in (d, h):
        try:
            os.rmdir(x)   # (only when empty)
        except OSError:
            pass
    return _used(h) if os.path.isdir(h) else 0


def _note(point, rel, where):
    with open(os.path.join(point, f'moved-{os.getpid()}.txt'), 'a', encoding='utf-8', errors='surrogatepass', newline='\n') as f:
        f.write(f'{rel}\t{where}\n')


def moved(src, dst):
    """A file of the collection is about to be moved out of it, to a place where it stays (the replaced folder)."""
    point, root = os.environ.get('ROM_REWIND'), os.environ.get('ROM_REWIND_ROOT')
    if point and C.under(src, root):
        with _lock:
            _note(point, os.path.relpath(src, root).replace(os.sep, '/'), _where(root, dst))


def renamed(src, dst):
    """A file of the collection is about to get another name, or another place in it."""
    point, root = os.environ.get('ROM_REWIND'), os.environ.get('ROM_REWIND_ROOT')
    if point and C.under(src, root) and C.under(dst, root):
        with _lock:
            _note(point, os.path.relpath(src, root).replace(os.sep, '/'), '>' + os.path.relpath(dst, root).replace(os.sep, '/'))


def remove(path, other=os.remove):
    """Instead of os.remove, for a file of the collection: moved aside while the run is recorded and there is room, else deleted (by other)."""
    point, root = os.environ.get('ROM_REWIND'), os.environ.get('ROM_REWIND_ROOT')
    if not point or not C.under(path, root) or not os.path.isfile(path):
        return other(path)
    rel = os.path.relpath(path, root).replace(os.sep, '/')
    dst, size = os.path.join(point, 'aside0', *rel.split('/')), os.path.getsize(path)
    with _lock:
        if point not in _room:
            try:
                with open(os.path.join(point, 'room.txt'), encoding='ascii') as f:
                    n = int(f.read())
            except (OSError, ValueError):
                n = 0
            _room[point] = float('inf') if n < 0 else n - _used(os.path.join(point, 'aside0'))
        if os.path.exists(dst):   # (what was there before the run is kept already)
            return other(path)
        fits = size <= _room[point] or _is_list(rel)
        if fits:
            _room[point] -= size
            _note(point, rel, _where(root, dst))
        elif not _room.get('said'):
            _room['said'] = 1
            warn(f'Rewind has no room left for everything this run deletes (the limit is {os.environ.get("ROM_REWIND_SPACE") or read_space()}): what does not fit is really deleted.')
    if not fits:
        return other(path)
    try:
        C.mkdir(os.path.dirname(dst))
        os.rename(path, dst)
    except OSError:
        other(path)


def remove_tree(folder):
    """Instead of shutil.rmtree, for a folder in the collection."""
    for base, _, files in os.walk(folder, topdown=False):
        for f in files:
            remove(os.path.join(base, f))
    shutil.rmtree(folder)


def finish(root, p):
    """Compares what is there now with what was there before the run. A run that changed nothing leaves no record."""
    root, d = os.path.abspath(root), p['_dir']
    for k in ('ROM_REWIND', 'ROM_REWIND_ROOT'):
        os.environ.pop(k, None)
    before = p.get('_before')
    if before is None:
        before = {}
        try:
            with gzip.open(os.path.join(d, 'before.gz'), 'rt', encoding='utf-8', errors='surrogatepass', newline='\n') as f:
                for line in f:
                    s, t, rel = line.rstrip('\n').split('\t', 2)
                    before[rel] = int(s), int(t)
        except (OSError, EOFError, ValueError):
            shutil.rmtree(d, ignore_errors=True)   # (cut short before it began: nothing was changed yet)
            return None
    now, places = listing(root), {}
    for n in sorted(os.listdir(d)):
        if n.startswith('moved-'):
            with open(os.path.join(d, n), encoding='utf-8', errors='surrogatepass', newline='\n') as f:
                for line in f:
                    rel, _, where = line.rstrip('\n').partition('\t')
                    if where and rel not in places or where and not os.path.isfile(_abs(root, places[rel])):
                        places[rel] = where
    new = [[rel, *st] for rel, st in now.items() if before.get(rel) != st]
    by_stat = {}
    for rel, s, t in new:
        by_stat.setdefault((s, t), []).append(rel)
    gone = []
    for rel, st in before.items():
        if now.get(rel) == st:
            continue
        where = places.get(rel, '')
        if where.startswith('>'):   # (named by what renamed it)
            if now.get(where[1:]) != st or before.get(where[1:]) == st:
                where = ''
        elif not where or _stat(_abs(root, where)) != st:
            where = ''
        if not where:
            if _is_list(rel) and os.path.isfile(os.path.join(home(root), 'files', _key(rel, st))):
                where = _where(root, os.path.join(home(root), 'files', _key(rel, st)))
            elif st in by_stat and len(by_stat[st]) == 1 and st[0] > 0:   # renamed: a rewind gives it its old name again
                where = '>' + by_stat[st][0]
        gone.append([rel, *st, where])
    same = {}
    for g in list(gone):   # a list written again as it was
        if '/files/' in g[3]:
            x = next((y for y in new if y[0] == g[0]), None) if g[0] not in same else None
            same[g[0]] = 1
            if x and x[1] == g[1] and C._same_bytes(_abs(root, g[3]), os.path.join(root, *g[0].split('/'))):
                gone.remove(g)
                new.remove(x)
    wanted = {g[3] for g in gone}
    for base, _, files in os.walk(os.path.join(d, 'aside0'), topdown=False):   # made and deleted again within the run
        for f in files:
            if _where(root, os.path.join(base, f)) not in wanted:
                os.remove(os.path.join(base, f))
    p.pop('_before', None)
    if not new and not gone:
        shutil.rmtree(d, ignore_errors=True)
        _tidy_empty(root)
        return None
    p.update(State=DONE, Ended=p.get('Ended') or time.time(), New=new, Gone=gone)
    _write(p)
    for n in os.listdir(d):
        if n in ('before.gz', 'room.txt') or n.startswith('moved-'):
            os.remove(os.path.join(d, n))
    return p


def _tidy_empty(root):
    h = home(root)
    if os.path.isdir(h) and os.listdir(h) == ['files'] and not points(root):
        shutil.rmtree(h, ignore_errors=True)


def changed_games(p):
    """Whether a run changed more than its reports and lists. p: what finish gave; None: nothing at all was changed."""
    return bool(p) and (p is True or bool(games(p['New']) or games(p['Gone'])))


def summary(p):
    """'12 games added, 3 set aside', for the log and the window."""
    new, gone = games(p['New']), games(p['Gone'])
    renamed = [g for g in gone if g[3].startswith('>')]
    gone = [g for g in gone if g not in renamed]
    n = len(new) - len(renamed)
    parts = [f'{n:,} added'] * bool(n) + [f'{len(gone):,} taken out'] * bool(gone) + [f'{len(renamed):,} renamed'] * bool(renamed)
    return ', '.join(parts) or 'reports, lists and cover art only'


def size_note(paths):
    """For a plan that would delete these: how much room they need, for the window's ?! box."""
    n = 0
    for f in paths:
        try:
            n += os.path.getsize(f)
        except OSError:
            pass
    return f' ({n / 1024 ** 2:.1f} MB for Rewind to keep)' if n else ''


# ------------------------------------------------------------------ taking a run back (and putting it back again)
def turn(root, p):
    """Takes a run back, or puts it back when it was taken back: the files it added are moved aside, the ones it took out go
    back in their place, and the record is turned round. Can be cut short at any moment: the next time it goes on where it was."""
    root = os.path.abspath(root)
    if p['State'] != TURNING:
        p.update(Next=UNDONE if p['State'] == DONE else DONE, State=TURNING, Turns=p.get('Turns', 0) + 1, Left=[])
        _write(p)
    side = os.path.join(p['_dir'], f"aside{p['Turns']}")
    at = lambda rel: os.path.join(root, *rel.split('/'))
    renames = {g[3][1:]: g for g in p['Gone'] if g[3].startswith('>')}   # {name now: its row}
    new, gone, left, touched = [], [], [], set()
    for rel, s, t, *was in p['New']:   # (was: where it was before the last turn, when that is not here: the replaced folder)
        path, to = at(rel), _abs(root, was[0]) if was else os.path.join(side, *rel.split('/'))
        if was and os.path.exists(to) and _stat(to) != (s, t):
            to = os.path.join(side, *rel.split('/'))
        have = _stat(path)
        if rel in renames:
            old = renames[rel][0]
            if _stat(at(old)) == (s, t) and have is None:
                pass   # (done before it was cut short)
            elif have != (s, t) or os.path.exists(at(old)) and old.lower() != rel.lower():
                left.append([rel, 'changed or moved since'])
                continue
            else:
                C.mkdir(os.path.dirname(at(old)))
                os.rename(path, at(old))
            touched.add(os.path.dirname(rel))
            new.append([old, s, t])
            gone.append([rel, s, t, '>' + old])
            continue
        if _stat(to) != (s, t):
            if have is None:
                left.append([rel, 'not there any more'])
                continue
            if have != (s, t):
                left.append([rel, 'changed since'])
                continue
            C.mkdir(os.path.dirname(to))
            os.rename(path, to)
        touched.add(os.path.dirname(rel))
        gone.append([rel, s, t, _where(root, to)])
    for rel, s, t, where in p['Gone']:
        if where.startswith('>'):
            continue
        if not where:
            left.append([rel, 'it was not kept (no room), so it cannot be put back'])
            continue
        path, src, shared = at(rel), _abs(root, where), '/files/' in where
        if not (not shared and not os.path.exists(src) and _stat(path) == (s, t)):   # (else done before it was cut short)
            if os.path.exists(path) and not (shared and _stat(path) == (s, t)):
                left.append([rel, 'another file has that name now'])
                continue
            if not os.path.isfile(src):
                left.append([rel, 'its copy is not there any more'])
                continue
            C.mkdir(os.path.dirname(path))
            if shared:
                SL.copy(src, path + '.part', True)
                C.replace(path + '.part', path)
            else:
                os.rename(src, path)
        new.append([rel, *(_stat(path) or (s, t))] + ([] if shared or f"/{p['Id']}/" in where else [where]))
    for d in sorted(touched, key=len, reverse=True):   # folders with nothing left in them
        while d:
            try:
                os.rmdir(at(d))
            except OSError:
                break
            d = os.path.dirname(d)
    p.update(State=p.pop('Next'), New=new, Gone=gone, Left=left, Turned=time.time())
    _write(p)
    for n in os.listdir(p['_dir']):   # the emptied folders of the turn before
        if n.startswith('aside') and n != os.path.basename(side):
            for base, _, _ in os.walk(os.path.join(p['_dir'], n), topdown=False):
                try:
                    os.rmdir(base)
                except OSError:
                    pass
    return p


def to_undo(lst, id_):
    """The runs a rewind to before this one takes back, newest first (its whole group with it)."""
    done = [p for p in lst if p['State'] in (DONE, OPEN)]
    i = next((n for n, p in enumerate(done) if p['Id'] == id_), None)
    if i is None:
        return []
    while done[i].get('Group') and i and done[i - 1].get('Group') == done[i]['Group']:
        i -= 1
    return done[i:][::-1]


def to_redo(lst):
    """What --redo puts back: the run rewound last (its whole group), oldest first."""
    off = [p for p in lst if p['State'] == UNDONE]
    if not off:
        return []
    n = 1
    while n < len(off) and off[0].get('Group') and off[n].get('Group') == off[0]['Group']:
        n += 1
    return off[:n]


# ------------------------------------------------------------------ what a run is called
def title_of(a, argv=()):
    c = a.command
    named = os.environ.get('ROM_REWIND_TITLE')
    if named:
        return named
    only = [x.upper() for x in C.split_list(getattr(a, 'only', None) or [])]
    what = '' if not only else ': ' + (', '.join(only) if len(only) <= 6 else f'{len(only)} systems')
    if c == 'update':
        return ('Games added from a device' if getattr(a, 'from_device', None) else 'Games you got added' if a.add_acquired else 'Run') + what
    return {'clean-roms': 'Build', 'clean-discs': 'Build', 'clean-arcade': 'Build: ARCADE', 'find-missing': 'Missing games', 'free-homebrew': 'Free homebrew',
            'import-links': 'Imported links', 'add-hacks': 'Hacks added', 'take-in': 'Games added', 'strays': 'Strays moved out', 'wipe': 'Wipe', 'cover-art': 'Cover art'}.get(c, c) + ('' if c == 'clean-arcade' else what)


# ------------------------------------------------------------------ the command
def add_parser(sub):
    p = sub.add_parser('rewind', help='Take back what a run did to the collection (a bad pull, a bad build), or redo it.', description=__doc__,
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--target', help='The collection folder (default: the usual one).')
    p.add_argument('--last', action='store_true', help='Take back the last run.')
    p.add_argument('--to', metavar='RUN', help='Go back to before this run (as named in the list): it and every run after it are taken back.')
    p.add_argument('--redo', action='store_true', help='Put back what the last rewind took back.')
    p.add_argument('--clear', action='store_true', help='Delete everything kept for a rewind: the runs so far can then no longer be taken back.')
    p.add_argument('--space', type=space_arg, metavar='SPACE', help='How much may be kept: a share of the free space on the drive (10%%) or a size (50GB). Remembered.')
    p.add_argument('--keep-replaced', choices=('yes', 'no'), help=f'Keep the old versions that better ones replaced (the folder "<collection> replaced") for good: yes, or no: {DAYS} days. Remembered.')
    p.add_argument('--plan', action='store_true', help='Only say what would be done.')
    p.add_argument('--force', action='store_true', help="Don't ask.")
    p.add_argument('--finish', action='store_true', help=argparse.SUPPRESS)   # the window: a run was stopped, so compare now
    p.set_defaults(func=run)
    return p


def _yes(a, what):
    if a.force:
        return True
    try:
        return input(what + ' [y/N] ').strip().lower() in ('y', 'yes')
    except EOFError:
        say('Nothing was done: there is nobody to ask here (--force does it without asking).')
        return False


def show(root):
    lst = points(root)
    if not lst:
        say('Nothing to rewind: no run that changed this collection is kept.')
    for p in reversed(lst):
        state = {UNDONE: '  (rewound; --redo puts it back)', TURNING: '  (a rewind of it was cut short: rewind again to finish)'}.get(p['State'], '')
        if p['State'] == OPEN:
            state = '  (running now)' if going_on(p) else '  (stopped partway)'
        say(f"  {p['Id']:<20} {p['Title']}: {summary(p) if p['State'] != OPEN else '...'}{state}")
        if lost(p):
            say(f"      {C.many(len(lost(p)), 'file')} it deleted did not fit and cannot be put back")
    used = _used(home(root)) if os.path.isdir(home(root)) else 0
    say(f"  Kept for this: {size_text(used)} of {size_text(limit(root, used))} at most ({os.environ.get('ROM_REWIND_SPACE') or read_space()}), in {home(root)}")


def run(a):
    if a.space:
        say(f'Rewind may now keep up to {save_space(a.space)}' + (' of the free space.' if a.space.endswith('%') else '.'))
        if not (a.last or a.to or a.redo or a.clear):
            return 0
    if a.keep_replaced:
        from .swap import keep_all
        keep_all(a.keep_replaced == 'yes')
        say('Old versions that better ones replaced ' + ('stay for good.' if a.keep_replaced == 'yes' else f'are deleted after {DAYS} days.'))
        if not (a.last or a.to or a.redo or a.clear):
            return 0
    root = C.require_target(a.target)
    change = not a.plan and (a.last or a.to or a.redo or a.clear or a.finish)
    if change:
        C.hold_collection(root)
        before = {p['Id'] for p in points(root) if p['State'] == TURNING}
        for p in points(root):
            if p['State'] == OPEN:
                finish(root, p)
            elif p['State'] == TURNING:
                say(f"  Finishing the rewind of {p['Title']} that was cut short...")
                _told(turn(root, p))
        if a.finish or before and (a.last or a.redo or a.to in before):
            return 0
    lst = points(root)
    if a.clear:
        used = _used(home(root)) if os.path.isdir(home(root)) else 0
        if a.plan or not used:
            say(f'{size_text(used)} would be deleted.' if used else 'There is nothing kept for a rewind.')
            return 0
        if not _yes(a, f'Delete the {size_text(used)} kept for a rewind? {C.many(len(lst), "run", sep="")} can then no longer be taken back.'):
            return 0
        _tidy(root, all_=True)
        say(f'Deleted {size_text(used)}. The collection itself was not touched.')
        return 0
    if a.redo:
        todo, word = to_redo(lst), 'Put back'
        if not todo:
            raise SystemExit('There is nothing to redo.')
    elif a.last or a.to:
        done = [p for p in lst if p['State'] in (DONE, OPEN)]
        todo, word = to_undo(lst, a.to or (done[-1]['Id'] if done else '')), 'Take back'
        if not todo:
            raise SystemExit(f"There is no run '{a.to}' to rewind (romtools rewind shows them)." if a.to else 'There is nothing to rewind.')
    else:
        show(root)
        return 0
    say(f'{word}, in this order:')
    for p in todo:
        say(f"  {p['Id']}  {p['Title']}: {summary(p)}")
    n = sum(len(lost(p)) for p in todo)
    if n:
        say(f'  {C.many(n, "file")} were not kept because there was no room, and cannot be put back.')
    if a.plan:
        say('Preview only: nothing was changed.')
        return 0
    if not _yes(a, 'Go on?'):
        return 0
    left = 0
    for p in todo:
        left += _told(turn(root, p))
    say('Done. ' + ('Rewound: ' if word == 'Take back' else 'Put back: ') + ', '.join(p['Title'] for p in todo) + '.')
    if word == 'Take back':
        from .badges import earn
        earn('rewind')
        say(f"  What was taken away ({size_text(sum(held(p) for p in todo))}) is kept for a redo until the next run, or until you clear it (rewind --clear).")
    return 0


def _told(p):
    took, put = len(games(p['Gone'])), len(games(p['New']))
    say(f"  {p['Title']}: {C.many(took, 'file')} taken away, {put:,} put back")
    out = [x for x in p['Left'] if not _is_list(x[0]) and '/Cover Art/' not in x[0]] or p['Left']
    for rel, why in out[:50]:
        say(f'    Left alone: {rel} ({why})')
    if len(out) > 50:
        say(f'    ... and {len(out) - 50:,} more')
    return len(out)
