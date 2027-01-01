"""Makes a .boffo of an archive that is there already (cold-storage --make-boffo): beside it, with the same name and the same files in the same
folders. The old one stays, unless --delete-old is given and every file has been read back from the new one."""
import collections
import datetime as dt
import json
import os
import re
import stat
import time
import zipfile

from . import boffo_cold as BC
from . import cold_storage as CS
from . import common as C
from . import tidy as T
from .common import I, say, warn

OLD = re.compile(r'\.(zip|7z)$', I)
DISC = 20 * 10 ** 6   # a packed game of this size may have a disc in it
LESS = 0.99           # it has to save something
THERE, NOTHING = 'has a .boffo beside it already', 'nothing in it gets smaller in a .boffo (no disc images)'


def archives(paths):
    """The archives meant by these files and folders (and what is in their folders). Never any of the collection or of the games you got."""
    out = []
    for p in paths:
        p = os.path.abspath(p)
        for r in [C.CURATED_ROOT] + list(C.ACQUIRED_ROOTS):
            if r and (C.under(p, r) or C.same_path(p, r)):
                raise RuntimeError(f'{p} is in your collection or your folder with games you got. This is for cold storage: archives you put away.')
        if os.path.isdir(p):
            some = [os.path.join(d, f) for d, _, fs in os.walk(p) for f in fs if OLD.search(f)]
            out += sorted((x for x in some if not any(r and C.under(x, r) for r in [C.CURATED_ROOT] + list(C.ACQUIRED_ROOTS))), key=str.lower)
        elif os.path.isfile(p) and OLD.search(p):
            out.append(p)
        else:
            raise RuntimeError(f'Not a .zip or .7z that is there, and not a folder: {p}')
    return list(dict.fromkeys(out))


def look(path, seven, work=''):
    """What is known from its list: {'Path', 'To', 'Why' (not: why it is left alone), 'List', 'Size', 'Images', 'ImageSize', 'Packs', 'Need'}."""
    r = {'Path': path, 'To': os.path.splitext(path)[0] + '.boffo', 'Why': '', 'Size': os.path.getsize(path), 'Images': 0, 'ImageSize': 0, 'Packs': 0, 'List': {}, 'Need': None}
    if os.path.exists(r['To']):
        r['Why'] = THERE
        return r
    try:
        r['List'] = have = CS.list_archive(path, seven)
    except (RuntimeError, OSError, zipfile.BadZipFile) as e:
        r['Why'] = str(e).replace(path + ' ', '')
        return r
    loose = 0
    for name, _, n in have.values():
        if BC.B.IMAGES.search(name) and n >= BC.B.LEAST:
            r['Images'] += 1
            r['ImageSize'] += n
        elif BC.OPENED.search(name):
            r['Packs'] += n >= DISC
        elif not CS.STORED.search(name):
            loose += n
    if not (r['Images'] or r['Packs'] or path.lower().endswith('.zip') and loose > r['Size'] * 0.1):
        r['Why'] = NOTHING
        return r
    try:
        r['Need'] = T.outlook([path], work, r['To'])
    except (RuntimeError, OSError) as e:
        r['Why'] = str(e)
    return r


def words(rows):
    """What it comes to, in lines: for the log and the window."""
    go, out = [r for r in rows if not r['Why']], []
    if not rows:
        return ['There is no .zip or .7z there.']
    if go:
        discs, packs = sum(r['Images'] for r in go), sum(r['Packs'] for r in go)
        out.append(f"{C.many(len(go), 'archive', sep=',')} to make Boffo: {CS.size(sum(r['Size'] for r in go))}")
        if discs:
            out.append(f"Worth it: {C.many(discs, 'disc image', sep=',')} ({CS.size(sum(r['ImageSize'] for r in go))} unpacked) can be slimmed")
        if packs:
            out.append(f"{'And' if discs else 'Maybe worth it:'} {C.many(packs, 'big packed game', sep=',')} in {'it' if len(go) == 1 else 'them'}: opened if there is a disc inside and it gets smaller")
        if not discs and not packs:
            out.append('No disc images: it only gets packed tighter than in a zip, which saves a little')
        h = sum(r['Need']['Hours'] for r in go)
        out.append('Time: ' + (f'about {h:.0f} hours on a USB hard disk, less on an SSD' if h >= 1.5 else 'about an hour or two on a USB hard disk, less on an SSD' if h > 0.5 else 'minutes, not hours'))
        big = max(go, key=lambda r: r['Need']['Need'])
        out.append(f"Room, only while it works: {CS.size(big['Need']['Need'])} to unpack" + (f" (in {big['Need']['Work']})" if big['Need']['Work'] else '') + ', and the new one beside the old one')
        tight = [r for r in go if not r['Need']['Room']]
        if tight:
            out.append(f"NOT ENOUGH ROOM for {', '.join(os.path.basename(r['Path']) for r in tight[:3])}{' and more' if len(tight) > 3 else ''}: free some, or choose a work folder on another drive")
    why = {}
    for r in rows:
        if r['Why']:
            why.setdefault(r['Why'], []).append(os.path.basename(r['Path']))
    for w, names in why.items():
        out.append(f"Left alone: {', '.join(names[:3])}{f' and {len(names) - 3} more' if len(names) > 3 else ''}: {w}")
    return out


def run(a):
    from .rollup import note
    seven = C.seven_zip()
    if not seven:
        raise SystemExit('A .boffo needs 7-Zip, and it is not installed (www.7-zip.org).')
    try:
        rows = [look(p, seven, a.work or '') for p in archives(a.make_boffo)]
    except RuntimeError as e:
        raise SystemExit(str(e))
    for l in words(rows):
        say('  ' + l)
    if a.plan:
        return 0
    go = [r for r in rows if not r['Why']]
    if not go:
        say('Nothing to do.')
        note('cold', Lines=['nothing to make Boffo'])
        return 0
    if not T.recover():
        raise SystemExit('Another cold storage is being worked on at the moment. Wait until that is done.')
    made, failed, same = [], [], []
    for i, r in enumerate(go):
        say(f"\n  ---- {os.path.basename(r['Path'])}" + (f' ({i + 1} of {len(go)})' if len(go) > 1 else ''))
        try:
            now = one(r, a, seven)
            (made if now else same).append((r, now))
        except (SystemExit, RuntimeError, OSError) as e:   # (the others go on)
            warn(f"{os.path.basename(r['Path'])}: {e}")
            failed.append(os.path.basename(r['Path']))
    say('')
    told = []
    if made:
        was, now = sum(r['Size'] for r, _ in made), sum(n for _, n in made)
        told += [f"{C.many(len(made), 'archive', sep=',')} made Boffo: {CS.size(was)} became {CS.size(now)}", 'the old ones deleted' if a.delete_old else 'the old ones kept']
    if same:
        told.append(f"{C.many(len(same), 'archive', sep=',')} left as {'it was' if len(same) == 1 else 'they were'}: a .boffo would not be smaller")
    if failed:
        told.append('NOT made Boffo: ' + ', '.join(failed))
    note('cold', Lines=told)
    if failed:
        raise SystemExit(f"Not made Boffo: {', '.join(failed)}. {'It is' if len(failed) == 1 else 'They are'} as {'it was' if len(failed) == 1 else 'they were'}.")
    say('Done: ' + '; '.join(told))
    return 0


def one(r, a, seven):
    """Makes one. Returns its size, or 0 when it would not be smaller (then it isn't kept)."""
    path, to, began = r['Path'], r['To'], time.time()
    need = T.outlook([path], a.work or '', to)   # (the one before may have taken room)
    if not need['Room']:
        raise RuntimeError('not enough free space')
    was = os.stat(path)
    work, fresh = os.path.join(need['Work'], 'tidy cold storage'), to + '.new'
    if os.path.exists(work) and not os.path.exists(os.path.join(work, T.MARK)):
        raise RuntimeError(f'{work} is there already and is not ours. Move it away, or choose another work folder (--work).')
    T.drop(work)
    os.makedirs(work)
    with open(os.path.join(work, T.MARK), 'w', encoding='utf-8') as f:
        f.write('A run that makes a .boffo works here. It can be removed when none is going on.\n')
    with open(C.user_file(T.GOING), 'w', encoding='utf-8') as f:
        json.dump({'Work': work, 'New': fresh, 'Into': '', 'Pid': os.getpid()}, f)
    done = False
    try:
        stage = os.path.join(work, 'in')
        said = T.unpack(path, stage, seven, 'Unpacking')
        prog = CS.Progress('Reading', sum(n for _, _, n in r['List'].values()))

        def read(q):
            p, rel = q
            os.chmod(p, stat.S_IREAD | stat.S_IWRITE)   # (one packed as read-only could not be cleared away)
            n = os.path.getsize(p)
            f = {'Path': p, 'Name': rel, 'Size': n, 'Crc': CS._crc(p)}
            prog.add(n)
            return f
        files = list(C.pmap(read, T.walk(stage), min(4, C.workers())))
        want, got = (collections.Counter(x) for x in ([v[1:] for v in r['List'].values()], [(f['Crc'], f['Size']) for f in files]))
        if want != got:   # (by content: an old zip's names can be read in two ways)
            n = max(1, sum((want - got).values()))
            raise RuntimeError(f"{C.many(n, 'file')} did not come out of it right{f' ({said})' if said else ''}, so it stays as it is")
        everything = sorted((f['Name'], f['Crc'], f['Size']) for f in files)
        T.write(fresh, files, stage, seven, None)
        now = os.path.getsize(fresh)
        if now > r['Size'] * LESS:
            say(f"  It would not get smaller ({CS.size(r['Size'])}, and {CS.size(now)} as a .boffo), so it stays as it is")
            return 0
        say('  Reading everything back from the .boffo')
        bad = BC.check(fresh, everything, seven)
        if bad:
            raise RuntimeError(f"{C.many(len(bad), 'file', sep=',')} did not come back right ({bad[0]}), so it stays as it is")
        os.rename(fresh, to)   # (never over one that came there meanwhile)
        done = True
    finally:
        if not done and os.path.exists(fresh):
            os.remove(fresh)
        T.recover()
    say(f"  All {len(files):,} files are in it and match. {CS.size(r['Size'])} became {CS.size(now)}, in {dt.timedelta(seconds=int(time.time() - began))}: {to}")
    if a.delete_old:
        st = os.stat(path)
        if (st.st_size, st.st_mtime_ns) != (was.st_size, was.st_mtime_ns):
            warn(f'{path} changed meanwhile, so it stays')
        else:
            os.remove(path)
            say('  Deleted the old one, as you asked')
    return now
