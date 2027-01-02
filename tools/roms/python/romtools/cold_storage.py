"""Cold storage: packs the games you acquired into a zip or 7z once they are in your collection, checks every file in it, and
then deletes the unpacked originals.

  cold-storage --archive "D:\\Cold storage\\2026-12" --delete-originals    a folder: one archive for each system in it, SNES.7z and so on
  cold-storage --archive "D:\\Cold storage\\N64.zip" --plan               what would go in, and what would stay (and why)
  cold-storage --archive "D:\\Cold storage\\N64.zip" --delete-originals   pack, read everything back, compare, then delete
  cold-storage --tidy --archive "D:\\Cold storage\\All.7z" --plan          what tidying up an old, messy archive takes (time and room)
  cold-storage --tidy --archive "D:\\Cold storage\\All.7z" --merge "D:\\Cold storage\\Cold storage 2027-01-05.7z"
                                                                       everything once, in a folder for each system, others merged in
  cold-storage --tidy --archive "D:\\Old mess.7z" --into "D:\\Cold storage\\2026-12"     sorted into one archive for each system
  cold-storage --wrap-up "D:\\Cold-Storage\\Cold-Storage-2026"          the months of a year together, one archive for each system
  cold-storage --make-boffo "D:\\Cold storage\\Discs.7z"                     a .boffo of an archive you have, beside it (or a whole folder)
  cold-storage --unpack "D:\\Cold storage\\Discs.boffo" --to "D:\\Games" --find "Shenmue"     games out of a .boffo again
  cold-storage --tidy --archive "D:\\Old mess.7z" --into "D:\\Cold storage\\All.zip"   tidied up, and added to one you have

A new archive is made, or files are added to one you have. Nothing in it is ever changed or taken out. Originals are deleted
only when every file of this run has been read back from the archive and matches, and a file changed meanwhile is never deleted.
zip needs nothing installed; 7z needs 7-Zip. So does .boffo, the smallest for disc games: a 7z whose disc images were slimmed first (boffo.py).

Tidying up a big archive can take hours, and needs as much free space as everything in it unpacked, plus room for the new
archive beside the old one. The old one is kept, unless --delete-old is given.
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import time
import zipfile
import zlib

from . import common as C
from .common import I, say, warn

HOME = 'Acquired ROMs'
MARK = 'cold-storage.json'   # what an unfinished run was doing, so that the next one can clean up after it
STORED = re.compile(r'\.(zip|7z|rar|gz|xz|chd|cso|rvz|wbfs|png|jpe?g|mp3|ogg|flac)$', I)   # packed already
SKIP = re.compile(r'^(thumbs\.db|desktop\.ini|\.ds_store)$|\.(part|partial|crdownload|tmp)$', I)
IN_MEMORY = 256 << 20

# our own measurements, shown to help choose (docs/building.md has the same table)
NOTE = """# In short
7z is smaller, and fine for what we offer: each month a folder with an archive for each system, so none gets very big. Zip opens anywhere and is quicker to add to: choose it for one big archive that you add to again and again. .boffo is the smallest for disc games; for cartridge games it is the same as 7z.

# How small they get, both at their highest setting (our own tests)
Games\tSize\tZip\t7z
45 N64 games, each there 2 to 4 times\t2.1 GB\t76%\t32%
The same, identical files stored once\t2.1 GB\t29%\t25%
N64, each game once\t0.6 GB\t65%\t60%
Game Boy Advance\t0.5 GB\t51%\t44%
SNES\t0.2 GB\t59%\t53%
PlayStation discs\t1.3 GB\t69%\t60%
The percentage is what is left: smaller is better.

# Make it Boffo? Disc games in a .boffo
Our test: nine real disc games, against the 7z or rar they came in. Dreamcast 18% smaller, PlayStation 11%, Saturn 4%.
It leaves out the bytes of a disc image that can be worked out again, and puts them back when you get the game out (Cold storage... > Get games out of a .boffo...). Every file comes back just as it was. It needs nothing more than a 7z does.
A packed disc game is opened first, where that makes it smaller: in the .boffo it is a folder with the same files.

# How long they take
Packing 2.1 GB of N64 games, identical files once\t\t3 s\t45 s
Adding 50 MB to an archive of 2 GB\t\t0.1 s\t10 s

# Adding to a big archive
A zip gets the new games at its end; what is in it isn't touched. A 7z or .boffo is written anew as a whole each time: for one of 400 GB, that is 400 GB read and written again, with 400 GB of free space needed meanwhile. That can take hours. For a big 7z, make a new archive beside it instead.

# Getting one game out
From a zip, right away. From a 7z or .boffo, up to 4 GB or more may have to be unpacked first.
"""


# ------------------------------------------------------------------ which files
ADD_FIRST = 'not in the collection (add it first)'
LOST = 'its game was not found in the collection'
LEFT = 'its system is left out this time'
NOT_GAMES = ("isn't a game", "aren't games")
NO_GAME = 'not a game: it is left alone'
MAYBE = re.compile(r'\.(zip|7z|rar|[rs]\d\d|gz|tgz|tar|bz2|xz|lzh|lha|bin|rom|iso|img|sub|mds|mdf|ccd|cue|chd|nrg|pbp|cdi|gdi|raw|wav|ape|flac|ecm|int|itv|dsk|mx1|mx2|cas|tap|ipf|hdf|jag|abs|cof|xex|wbfs|wad|'
                   r'dax|jso|boffo|001|002|003|\d\d\d)$', I)   # what a game may be in, beside the systems' own kinds of files


def may_be_game(name):
    from .tidy import SYSTEM_OF
    return bool(MAYBE.search(name)) or os.path.splitext(name)[1].lower() in SYSTEM_OF


def _packs():
    """The archives with many games in them: {archive: ([report row of each game], the report's date)}. One with games of several systems
    is in the report of each."""
    from . import packs as PK
    from .clean_arcade import ACQUIRED_REPORT
    some, seen = {}, {}
    for system, folder, _ in C.ACQUIRED_NAMES:
        p, q = os.path.join(C.REPORT_DIR, system + ' packs.csv'), os.path.join(C.REPORT_DIR, ACQUIRED_REPORT if system == 'ARCADE' else system + '.csv')
        if not os.path.isfile(q) or not os.path.isfile(p) and not PK.notes():
            continue
        of = {os.path.normcase(r['File']): r['Pack'] for r in C.read_csv(p)} if os.path.isfile(p) else {}
        t = os.path.getmtime(q)
        for r in C.read_csv(q):
            src = r.get('Source') or ''
            at = of.get(os.path.normcase(src)) or src
            out_of = PK.origin(at)
            if out_of:
                seen.setdefault(os.path.normcase(out_of[0]), set()).add(os.path.normcase(out_of[1]))
            elif at is src:
                continue
            r['Folder'] = folder
            some.setdefault(os.path.normcase(out_of[0] if out_of else at), {}).setdefault(system, ([], t))[0].append(r)
    for d in PK.notes().values():   # (what was found in a pack and no step has looked at: still to be added)
        k = os.path.normcase(d['Pack'])
        for folder, files in d['Own'].items():
            left = [f for f in files if os.path.normcase(f.replace('/', os.sep)) not in seen.get(k, ())]
            if left:
                some.setdefault(k, {})['not yet ' + folder] = [{'Action': 'not added', 'Reason': '', 'Source': f, 'Folder': folder} for f in left], _noted(d)
    out = {}
    for k, by in some.items():
        try:
            at = os.path.getmtime(k)
        except OSError:
            at = 0
        # (a report from before the archive was changed tells nothing of it, when a later one does)
        fit = [x for x in by.values() if x[1] + 2 >= at] or [max(by.values(), key=lambda x: x[1])]
        out[k] = [r for rows, _ in fit for r in rows], min(t for _, t in fit)
    return out


def _opened():
    from . import packs as PK
    return {os.path.normcase(d['Pack']) for d in PK.notes().values() if not d.get('Why') and _noted(d)}


def _noted(d):
    """When a pack was last looked into: what is noted holds as long as the archive is still the same."""
    from . import packs as PK
    try:
        return time.time() if PK._stamp(d['Pack']) == d['Stamp'] else 0
    except (OSError, KeyError):
        return 0


def _why_not_pack(rows, names):
    """As _why_not for an archive with many games: it goes when some of them are in the collection, and none still has to be added. (What
    your rules leave out is no reason to stay: it is in the archive then.)"""
    whys = [_why_not(r, names) for r in rows]
    add = sum(w in (ADD_FIRST, LOST) for w in whys)
    if add:
        return f"{add:,} of the {len(rows):,} games in it {'is' if add == 1 else 'are'} not in the collection (add {'it' if add == 1 else 'them'} first)" if len(rows) > 1 else ADD_FIRST
    return '' if '' in whys else max(set(whys), key=whys.count)


def _rows():
    """The newest plan report of each system: {file: row}, {file name or game name: row}, and each report's date by file."""
    rows, names, when = {}, {}, {}
    from .clean_roms import leaf
    if not os.path.isdir(C.REPORT_DIR):
        return rows, names, when
    from .clean_arcade import ACQUIRED_REPORT
    for system, folder, _ in C.ACQUIRED_NAMES:
        p = os.path.join(C.REPORT_DIR, ACQUIRED_REPORT if system == 'ARCADE' else system + '.csv')
        if not os.path.isfile(p):
            continue
        t = os.path.getmtime(p)
        for r in C.read_csv(p):
            r['Folder'] = folder
            k = os.path.normcase(r.get('Source') or '')
            if t >= when.get(k, 0):
                rows[k], when[k] = r, t
            for n in (leaf(r.get('Source') or ''), r.get('NoIntro') or ''):
                if n and (not names.get((folder, n.lower())) or not r['Action'].startswith('dropped')):
                    names[folder, n.lower()] = r
    return rows, names, when


def _why_not(r, names, depth=0, root=''):
    """'' when the game of a report row is in the collection; else why not."""
    from .clean_roms import rel_out
    out = os.path.join(root or C.CURATED_ROOT, r['Folder'])
    there = lambda f: any(os.path.isfile(os.path.join(out, x)) for x in (f, os.path.join('Hacks', f)))
    action, reason = r.get('Action') or '', r.get('Reason') or ''
    if action.startswith('kept'):
        return '' if r.get('Output') and os.path.isfile(os.path.join(out, rel_out(r['Output'], out))) else ADD_FIRST
    if action == 'not added':
        m = re.match(r'^you have (?:it already|another version of it): (.+)$', reason) or re.match(r'^better than (.+\.\w+) \([^()]*\), but not swapped in$', reason)
        return '' if m and there(m.group(1)) else ADD_FIRST if m or not reason else reason
    m = re.match(r'^(?:other version of|identical copy of|another copy of) (.+)$', reason)
    if m and depth < 5:
        nxt = names.get((r['Folder'], m.group(1).lower()))
        return _why_not(nxt, names, depth + 1, root) if nxt and nxt is not r else LOST
    if reason == 'you have another version of this game':
        return ''
    return reason or 'not in the collection'


def _parts(path):
    """The other files of a disc image (its tracks) or of a split archive."""
    from . import disc_images as DI
    from .clean_discs import descriptor_files
    try:
        if re.search(r'\.(cue|gdi)$', path, I):
            return descriptor_files(path)
        if C.rar_part(path) == 1:   # (the rest of a split archive)
            return [p for n, p in C.archive_parts(path).items() if n > 1]
        if re.search(r'\.(mds|ccd)$', path, I):
            base = os.path.splitext(path)[0]
            return [base + x for x in ('.mdf', '.img', '.sub')]
    except OSError:
        pass
    return []


def look(archive=''):
    """Every file in the acquired folders: [{'Path', 'Name' (in the archive), 'Size', 'Mtime', 'Why' ('': its game is in the collection)}]."""
    rows, names, when = _rows()
    packs = _packs()
    for k in _opened():   # (an older report may still have the pack as a file nothing was found in)
        rows.pop(k, None)
    files, seen = [], set()
    not_here = [p for p in (C.CURATED_ROOT, C.WORK_ROOT) if p]
    for root in C.ACQUIRED_ROOTS:
        root = os.path.abspath(root)
        if not os.path.isdir(root):
            continue
        top = os.path.basename(root.rstrip('\\/')) or HOME   # (two folders with one name are one in the archive too: see tuck_in)
        for d, dirs, fs in os.walk(root):
            dirs[:] = sorted(x for x in dirs if not x.startswith('$') and x != 'System Volume Information' and not any(C.same_path(os.path.join(d, x), p) for p in not_here)
                             and not os.path.islink(os.path.join(d, x)) and not _is_junction(os.path.join(d, x)))
            for f in sorted(fs):
                p = os.path.join(d, f)
                k = os.path.normcase(p)
                if SKIP.search(f) or k in seen or os.path.islink(p) or archive and (any(C.same_path(p, archive + x) for x in ('', '.restore', '.part')) or not KINDS.search(archive) and C.under(p, archive)):
                    continue
                seen.add(k)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                r = rows.get(k)
                pack, t = packs.get(k, ((), 0)) if not r else ((), 0)
                why = _why_not(r, names) if r else _why_not_pack(pack, names) if pack else 'not looked at yet, or not a game' if may_be_game(f) else NO_GAME
                if (r or pack) and st.st_mtime > (when[k] if r else t) + 2:
                    why = 'changed since games were last added'
                elif r and why and not may_be_game(f):
                    why = NO_GAME
                files.append({'Path': p, 'Root': root, 'Top': top, 'Name': top + '/' + os.path.relpath(p, root).replace('\\', '/'), 'Size': st.st_size, 'Mtime': st.st_mtime_ns,
                              'Why': why, 'Row': bool(r or pack), 'System': r['Folder'] if r else pack[0]['Folder'] if pack else '',
                              'Systems': {x['Folder'] for x in pack}})
    by = {os.path.normcase(f['Path']): f for f in files}
    for f in files:
        if f['Row']:
            for p in _parts(f['Path']):   # a disc's tracks go where the disc goes
                t = by.get(os.path.normcase(os.path.abspath(p)))
                if t and not t['Row']:
                    t['Why'], t['System'] = f['Why'], f['System']
    for f in files:
        f['System'] = f['System'] or _system(f)
    return files


def _system(f):
    """The system of a file that no report names: by its kind, or the folder it is in."""
    from .tidy import SYSTEM_OF
    s = SYSTEM_OF.get(os.path.splitext(f['Path'])[1].lower())
    d = os.path.dirname(f['Path'])
    while not s and C.under(d, f['Root']):
        s = C.acquired_system(os.path.basename(d))
        if C.same_path(d, f['Root']) or os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
    return s or OTHER


def tuck_in(files, have):
    """Which folder of the archive each acquired folder goes in: the one with its name, else the Acquired ROMs folder that is there,
    else a new one with its name. Never a second one beside it, such as "Acquired ROMs (2)", as versions before 2.10.0 made.
    Returns the folders of that kind that are there: {folder in lower case: [its numbered ones]}."""
    tops = {}
    for name, _, _ in have.values():
        top, _, rest = name.replace('\\', '/').partition('/')
        if rest:
            tops.setdefault(top.lower(), top)
    first = {}
    for f in files:
        own = f['Top']
        top = tops.get(own.lower()) or tops.get(HOME.lower()) or first.setdefault(own.lower(), own)
        f['Top'], f['Name'] = top, top + f['Name'][len(own):]
    return {t: [x for x in tops.values() if re.match(re.escape(t) + r' \(\d+\)$', x, I)] for t in {f['Top'].lower() for f in files}}


def _is_junction(p):
    try:
        return getattr(os.lstat(p), 'st_reparse_tag', 0) == 0xA0000003
    except OSError:
        return False


DATED = re.compile(r'^(.*?)[ _-]*(\d{4}-\d\d-\d\d)$')
YEAR = re.compile(r'^(?:cold[ _-]*storage[ _-]*)?(\d{4})$', I)
MONTH = re.compile(r'^\d{4}-\d\d( .*)?$')   # a month's folder, with an archive for each system
OTHER = 'Other'
APART = 'Not games'   # (emulators, manuals, notes: notgames.py)
NAME = 'Cold-Storage'
KINDS = re.compile(r'\.(zip|7z|boffo)$', I)
PLAIN = re.compile(r'^(?!.*\.[a-z0-9]{1,5}$).+$', I | re.S)   # no name of a file: a folder that gets an archive for each system
SLOW_7Z = 50e9   # adding to a 7z of this size takes an hour or more on a USB hard disk


def _ours(base):
    """A name such as "Cold-Storage" or "Cold storage", or nothing before the date."""
    return re.sub('[^a-z]', '', base.lower()) in ('', 'coldstorage')


def home_of(folder, last, beside):
    """The cold storage folder, which holds a folder for each year: the chosen one, else the one the last archive is in, else a new
    one in beside."""
    if folder:
        return folder
    d = os.path.dirname(last)
    if last and YEAR.match(os.path.basename(d)):
        return os.path.dirname(d)
    if last and os.path.isdir(d):
        return d if os.path.basename(d) and _ours(os.path.basename(d)) else os.path.join(d, NAME)
    return os.path.join(beside, NAME)


def dated(folder, seven=True):
    """The archives with a date in their name in a folder: [(date, what is before the date, path)]."""
    out = []
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    for f in names:
        name, ext = os.path.splitext(f)
        m = DATED.match(name)
        if m and ext.lower() in (('.zip', '.7z', '.boffo') if seven else ('.zip',)) and os.path.isfile(os.path.join(folder, f)):
            try:
                out.append((dt.date(*map(int, m.group(2).split('-'))), m.group(1), os.path.join(folder, f)))
            except ValueError:
                pass
    return sorted(out, key=lambda x: (x[0], x[2].lower()))


def years(home):
    """The folders for a year in the cold storage folder: {year: path}."""
    out = {}
    try:
        for f in sorted(os.listdir(home), reverse=True):   # (a name in full goes before a bare year)
            m = YEAR.match(f)
            if m and os.path.isdir(os.path.join(home, f)):
                out.setdefault(int(m.group(1)), os.path.join(home, f))
    except OSError:
        pass
    return out


def suggest(last, beside, today=None, folder=''):
    """Where the next games go: this month's folder, as in Cold-Storage/Cold-Storage-2026/2026-12, which gets an archive for each system.
    last: the folder or archive used last; folder: the chosen cold storage folder."""
    today = today or dt.date.today()
    home = home_of(folder, last, beside)
    return os.path.join(years(home).get(today.year) or os.path.join(home, f'{NAME}-{today.year}'), f'{today:%Y-%m}')


def by_system(folder):
    """The archives in a folder that holds one for each system: {system: path}."""
    out, known = {}, {f.lower(): f for _, f, _ in C.ACQUIRED_NAMES}
    known[OTHER.lower()], known[APART.lower()] = OTHER, APART
    try:
        for f in sorted(os.listdir(folder), key=lambda f: (not f.lower().endswith('.boffo'), f)):   # (made Boffo, and the old one kept: the .boffo counts)
            base, ext = os.path.splitext(f)
            if base.lower() in known and KINDS.search(f) and os.path.isfile(os.path.join(folder, f)):
                out.setdefault(known[base.lower()], os.path.join(folder, f))
    except OSError:
        pass
    return out


def months(year):
    """The folders of the months in a year's folder that hold archives: [path]."""
    try:
        return [os.path.join(year, f) for f in sorted(os.listdir(year)) if MONTH.match(f) and by_system(os.path.join(year, f))]
    except OSError:
        return []


def goal(archives, month):
    """Where a tidy one goes: in this month's folder, an archive for each system. '': it is one of those already, so it stays in its own place."""
    return '' if not month or any(os.path.splitext(os.path.basename(x))[0] in by_system(os.path.dirname(x)) for x in archives) else month


def pick_kind(chosen, seven):
    return chosen if seven and chosen == 'boffo' else '7z' if seven and chosen != 'zip' else 'zip'


def offer():
    """The same for a run without the window: by the choices the window saved."""
    last = {}
    try:
        with open(C.user_file('gui-settings.json'), encoding='utf-8-sig') as f:
            last = json.load(f).get('Cold')
    except (OSError, ValueError, AttributeError):
        pass
    last = last if isinstance(last, dict) else {}
    if not C.ACQUIRED_ROOTS:
        raise SystemExit('No folder for games you got is chosen: --acquired-path, or the Add games tab')
    first = os.path.abspath(C.ACQUIRED_ROOTS[0])
    return suggest(last.get('Archive') or '', os.path.dirname(first), folder=last.get('Folder') or ''), pick_kind(last.get('Type'), bool(C.seven_zip()))


# ------------------------------------------------------------------ the archives
class Progress:
    def __init__(self, what, total):
        self.what, self.total, self.done, self.last = what, max(1, total >> 20), 0, time.monotonic()

    def add(self, n):
        self.done += n
        if time.monotonic() - self.last >= 3:
            self.last = time.monotonic()
            say(f'  {self.what} {min(self.total, self.done >> 20)} of {self.total} MB')


def _crc(path):
    crc = 0
    with open(path, 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                return crc
            crc = zlib.crc32(b, crc)


def _run7(seven, args, what='', cwd=None):
    """Runs 7-Zip, showing how far it is. Returns (exit code, the end of its output)."""
    p = subprocess.Popen([seven] + args + ['-sccUTF-8'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=cwd,
                         creationflags=0x08004000 if C.IS_WINDOWS else 0)   # (no window of its own; below normal: the computer stays usable)
    buf, last, said = b'', time.monotonic(), ''
    while True:
        b = p.stdout.read1(4096)
        if not b:
            break
        buf = (buf + b)[-6000:]
        m = re.findall(rb'(\d+)%', buf)
        if what and m and time.monotonic() - last >= 3 and m[-1].decode() != said:
            last, said = time.monotonic(), m[-1].decode()
            say(f'  {what} {said} of 100 %')
    return p.wait(), re.sub(r'[\x08\r]+', '\n', buf.decode('utf-8', 'replace'))[-1500:].strip()


def list_archive(path, seven):
    """What an archive holds: {name in lower case: (name, crc, size)}. For a .boffo: the files as you get them out of it."""
    from . import boffo_cold as BC
    real = list_real(path, seven)
    return BC.listing(path, real, seven) if BC.is_boffo(path) else real


def list_real(path, seven):
    out = {}
    if path.lower().endswith('.zip'):
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                if not i.is_dir():
                    if i.flag_bits & 1:
                        raise RuntimeError(f'{path} has a password; choose another archive')
                    n = i.filename.replace('\\', '/')
                    out[n.lower()] = (i.filename, i.CRC, i.file_size)
        return out
    r = subprocess.run([seven, 'l', '-slt', '-ba', '-sccUTF-8', '-p-', path], stdin=subprocess.DEVNULL, capture_output=True, creationflags=0x08000000 if C.IS_WINDOWS else 0)
    if r.returncode:
        raise RuntimeError(f"{path} can't be read as a 7z archive: {(r.stdout + r.stderr).decode('utf-8', 'replace').strip()[-300:]}")
    for block in re.split(r'\r?\n\r?\n', r.stdout.decode('utf-8', 'replace')):
        v = dict(re.findall(r'^(\w[\w ]*) = ?(.*?)\r?$', block, re.M))
        if not v.get('Path') or v.get('Attributes', '').startswith('D') or v.get('Folder') == '+':
            continue
        if v.get('Encrypted') == '+':
            raise RuntimeError(f'{path} has a password; choose another archive')
        out[v['Path'].replace('\\', '/').lower()] = (v['Path'], int(v.get('CRC') or '0', 16), int(v.get('Size') or 0))
    return out


def _memory():
    try:
        if C.IS_WINDOWS:
            import ctypes
            b = ctypes.create_string_buffer(64)
            struct.pack_into('<I', b, 0, 64)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(b)
            return struct.unpack_from('<Q', b, 8)[0]
        return os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES')
    except (OSError, ValueError, AttributeError):
        return 0


def _mark(d=None):
    p = C.user_file(MARK)
    if d is None:
        if os.path.exists(p):
            os.remove(p)
        return
    C.mkdir(os.path.dirname(p))
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f)


def _put_back(a):
    """Gives a zip the table of contents it had before files were added: what was added is gone, the rest was never touched."""
    with open(a + '.restore', 'rb') as f:
        at = struct.unpack('<Q', f.read(8))[0]
        tail = f.read()
    if not tail or os.path.getsize(a) < at:
        raise RuntimeError(f'{a} could not be put back as it was; {a}.restore is kept')
    with open(a, 'r+b') as f:
        f.seek(at)
        f.write(tail)
        f.truncate()
        f.flush()
        os.fsync(f.fileno())
    with zipfile.ZipFile(a):
        pass


def _whole(a):
    """True when a zip has a table of contents that names all it held before files were added. (A run stopped just after it
    stored a game's own zip leaves a file that ends like a zip: that inner one's table is not the archive's.)"""
    with open(a + '.restore', 'rb') as f:
        t = f.read()[8:]
    old, at = [], 0
    while t[at:at + 4] == b'PK\x01\x02':
        flags, (n, m, k) = struct.unpack_from('<H', t, at + 8)[0], struct.unpack_from('<3H', t, at + 28)
        old.append(t[at + 46:at + 46 + n].decode('utf-8' if flags & 0x800 else 'cp437', 'replace'))
        at += 46 + n + m + k
    try:
        with zipfile.ZipFile(a) as z:
            return bool(old) and set(old) <= {i.orig_filename for i in z.infolist()}
    except (zipfile.BadZipFile, OSError):
        return False


def recover(archive=''):
    """Cleans up after a run that was stopped half way: a zip gets its own table of contents back, a 7z loses its unfinished copy."""
    a = stage = ''
    try:
        with open(C.user_file(MARK), encoding='utf-8') as f:
            d = json.load(f)
        a, stage = d.get('Archive') or '', d.get('Stage') or ''
    except (OSError, ValueError):
        pass
    marked = bool(a) and os.path.isdir(os.path.dirname(a))   # (else its drive is not there now)
    if os.path.basename(stage).startswith('romtools-boffo-') and os.path.isdir(stage):
        shutil.rmtree(stage, ignore_errors=True)
    for x in dict.fromkeys([a] * marked + [archive] * bool(archive)):
        if x.lower().endswith('.zip') and os.path.exists(x + '.restore') and os.path.exists(x):
            if not _whole(x):
                _put_back(x)
                say(f'The last run was stopped half way: {x} is as it was before it.')
            os.remove(x + '.restore')
    if marked:
        for x in (a + '.part', a + '.tmp'):
            if os.path.exists(x):
                os.remove(x)
    if marked or not a:
        _mark()


def write_zip(archive, files, notes):
    """Adds files to a zip, or makes one. Adding is in place: what is in it stays where it is, and its table of contents is saved
    first, so that a run stopped half way is undone (recover)."""
    old = os.path.exists(archive)
    target = archive if old else archive + '.part'
    if old:
        with zipfile.ZipFile(archive) as z:
            at = z.start_dir
        with open(archive, 'rb') as f, open(archive + '.restore', 'wb') as g:
            f.seek(at)
            g.write(struct.pack('<Q', at) + f.read())
            g.flush()
            os.fsync(g.fileno())
    elif os.path.exists(target):
        os.remove(target)
    prog = Progress('Packing', sum(f['Size'] for f in files))

    def pack(f):
        """One file, compressed in memory (big ones are written straight into the zip instead)."""
        if f['Size'] > IN_MEMORY:
            return f, None, 0
        with open(f['Path'], 'rb') as h:
            data = h.read()
        if STORED.search(f['Name']):
            return f, data, zipfile.ZIP_STORED
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        out = c.compress(data) + c.flush()
        return (f, out, zipfile.ZIP_DEFLATED) if len(out) < len(data) else (f, data, zipfile.ZIP_STORED)

    ok = False
    try:
        with zipfile.ZipFile(target, 'a' if old else 'w', allowZip64=True) as z:
            for f, data, how in C.pmap(pack, files, min(8, C.workers())):
                i = zipfile.ZipInfo.from_file(f['Path'], f['Name'], strict_timestamps=False)
                if data is None:
                    i.compress_type = zipfile.ZIP_STORED if STORED.search(f['Name']) else zipfile.ZIP_DEFLATED
                    i._compresslevel = 9
                    with open(f['Path'], 'rb') as src, z.open(i, 'w', force_zip64=f['Size'] >= 1 << 31) as dst:
                        while True:
                            b = src.read(1 << 20)
                            if not b:
                                break
                            dst.write(b)
                            prog.add(len(b))
                    continue
                # (packed already, several at a time: written as it is)
                i.compress_type, i.CRC, i.file_size, i.compress_size, i.flag_bits = how, f['Crc'], f['Size'], len(data), 0
                z.fp.seek(z.start_dir)
                i.header_offset = z.fp.tell()
                z.fp.write(i.FileHeader(False))
                z.fp.write(data)
                z.start_dir = z.fp.tell()
                z.filelist.append(i)
                z.NameToInfo[i.filename] = i
                z._didModify = True
                prog.add(f['Size'])
            for name, text in notes:
                z.writestr(name, text)
        ok = True
    finally:
        if not ok:
            if not old and os.path.exists(target):
                os.remove(target)
            elif old:
                _put_back(archive)
    if not old:
        os.rename(target, archive)


def write_7z(archive, files, notes, seven):
    """The same with 7-Zip. Acquired folders that go in one folder of the archive are packed one after the other."""
    rounds = []   # [{folder in the archive: acquired folder}]
    for f in files:
        if not any(r.get(f['Top']) == f['Root'] for r in rounds):
            r = next((r for r in rounds if f['Top'] not in r), None)
            if r is None:
                r = {}
                rounds.append(r)
            r[f['Top']] = f['Root']
    for i, r in enumerate(rounds):
        _write_7z(archive, [f for f in files if r.get(f['Top']) == f['Root']], notes if i == len(rounds) - 1 else [], seven)


def _write_7z(archive, files, notes, seven):
    """It writes the whole archive anew beside the old one and swaps them at the end."""
    stage = tempfile.mkdtemp(prefix='romtools-cold-')
    links = []
    try:
        for f in files:   # each acquired folder is reached through a link here, so that all go in with one run
            link = os.path.join(stage, f['Top'])
            if link in links:
                continue
            try:
                if C.IS_WINDOWS:
                    import _winapi
                    _winapi.CreateJunction(f['Root'], link)
                else:
                    os.symlink(f['Root'], link)
            except OSError:
                os.symlink(f['Root'], link, target_is_directory=True)   # (a network folder)
            links.append(link)
        for name, text in notes:
            with open(os.path.join(stage, name), 'w', encoding='utf-8') as h:
                h.write(text)
        lst = os.path.join(stage, '.files')
        with open(lst, 'w', encoding='utf-8', newline='\n') as h:
            h.write('\n'.join([f['Name'].replace('/', os.sep) for f in files] + [n for n, _ in notes]) + '\n')
        gb = _memory() >> 30
        args = ['a', '-t7z', '-mx=9', f"-md={'256m' if gb >= 15 else '64m'}", '-ms=4g', '-mqs=on', '-mmt=4' if gb >= 15 else '-mmt=2', '-bso0', '-bsp1', '-spd', '-y',
                '-scsUTF-8', archive, '@.files']
        code, out = _run7(seven, args, 'Packing', stage)
        if code:
            raise RuntimeError(f'7-Zip stopped with code {code}: {out[-600:]}')
    finally:
        for link in links:   # (only the links: never what they lead to)
            try:
                os.rmdir(link) if C.IS_WINDOWS else os.unlink(link)
            except OSError as e:
                warn(f'{link} could not be removed: {e}')
        if not any(os.path.lexists(x) for x in links):
            shutil.rmtree(stage, ignore_errors=True)


def check(archive, wanted, seven):
    """Reads files back from the archive: [(name in the archive, crc, size)]. Returns those that are not there or not the same."""
    from . import boffo_cold as BC
    if BC.is_boffo(archive):
        return BC.check(archive, wanted, seven)
    have = list_archive(archive, seven)
    bad = [n for n, crc, size in wanted if (have.get(n.lower()) or ('', None, None))[1:] != (crc, size)]
    names = list(dict.fromkeys(have[n.lower()][0] for n, _, _ in wanted if n.lower() in have))
    if archive.lower().endswith('.zip'):
        prog = Progress('Checking', sum(have[n.replace('\\', '/').lower()][2] for n in names))

        def read(n):
            with z.open(n) as f:   # (its checksum is tested at the end)
                while True:
                    b = f.read(1 << 20)
                    if not b:
                        return ''
                    prog.add(len(b))

        def safe(n):
            try:
                return read(n)
            except (zipfile.BadZipFile, OSError, zlib.error, EOFError):
                return n
        with zipfile.ZipFile(archive) as z:
            bad += [n for n in C.pmap(safe, names, min(8, C.workers())) if n]
        return bad
    with tempfile.TemporaryDirectory(prefix='romtools-cold-') as d:
        lst = os.path.join(d, 'files')
        with open(lst, 'w', encoding='utf-8', newline='\n') as h:
            h.write('\n'.join(names) + '\n')
        code, out = _run7(seven, ['t', '-bso0', '-bsp1', '-spd', '-y', '-p-', '-scsUTF-8', archive, '@' + lst], 'Checking')
    if code:
        bad.append(f'7-Zip: {out[-400:]}')
    return bad


# ------------------------------------------------------------------ the command
def size(n):
    return f'{n / 1e9:,.1f} GB' if n >= 1e8 else f'{n / 1e6:,.1f} MB'


def not_in_file():
    """The list of acquired files whose games aren't in the collection, as the last look found them."""
    return os.path.join(C.REPORT_DIR, 'cold storage - not in the collection.csv')


def summary(files, everything=False):
    """Numbers for the plan: files and bytes that go in, and what stays, by reason."""
    go = [f for f in files if not f['Why'] or everything and f['Why'] != NO_GAME]
    stay = {}
    for f in files:
        if f['Why']:
            stay.setdefault(f['Why'], []).append(f)
    return go, stay


def run(a):
    from .rollup import note
    if a.wrap_up:
        from . import tidy
        return tidy.wrap_up(a)
    if a.tidy:
        from . import tidy
        return tidy.run(a)
    from . import boffo_cold as BC
    if a.make_boffo:
        from . import make_boffo
        C.apply_acquired_option(a)
        return make_boffo.run(a)
    if a.unpack:
        p = os.path.abspath(a.unpack)
        return BC.unpack(p, os.path.abspath(a.to or os.path.splitext(p)[0]), a.find or '')
    C.require_target()
    C.apply_acquired_option(a)
    if not C.ACQUIRED_ROOTS:
        raise SystemExit('No folder for games you got is chosen: --acquired-path, or the Add games tab')
    archive = os.path.abspath(a.archive) if a.archive else ''
    if not archive and not a.plan:
        raise SystemExit('Which archive? --archive "D:\\Cold storage\\My games.zip" (or .7z, or .boffo)')
    if archive and not KINDS.search(archive) and not (PLAIN.match(os.path.basename(archive)) and not os.path.isfile(archive)):
        raise SystemExit('The archive has to be a .zip, a .7z or a .boffo, or a folder that gets one for each system')
    if archive and any(C.under(archive, r) for r in (C.CURATED_ROOT,)):
        raise SystemExit('Keep the archive outside your collection')
    files = look(archive)
    only = {x.upper() for x in C.split_list(a.only)}
    if only:
        left = {folder for s, folder, _ in C.ACQUIRED_NAMES if s not in only}
        for f in files:
            if f['Why'] != NO_GAME and (f['Systems'] or {f['System']}) & left:
                f['Why'] = LEFT
    go, stay = summary(files, a.everything)
    none = stay.pop(NO_GAME, [])
    C.fridge('COLD STORAGE', 'Only a look: nothing is packed.' if a.plan else 'A game goes in once it is in your collection.', *([f'Packed in {archive}'] if archive else []))
    say('')
    stay = alike(stay)
    say(f"In {C.acquired_where()}: {C.many(len(files), 'file')}, {size(sum(f['Size'] for f in files))}")
    say(f"  {sum(1 for f in files if not f['Why']):,} are for games in your collection ({size(sum(f['Size'] for f in files if not f['Why']))})")
    for why, fs in sorted(stay.items(), key=lambda x: -len(x[1])):
        say(f"  {len(fs):,} {('goes in too' if a.everything else 'stays in the folder') if len(fs) == 1 else 'go in too' if a.everything else 'stay in the folder'}: {why}")
        if len(fs) <= 3:
            for f in fs:   # (a few: named here; the window has a list of them all)
                say(f"    {os.path.basename(f['Path'])}")
    if none:
        n = len({os.path.dirname(f['Path']) for f in none})
        say(f"  {len(none):,} {NOT_GAMES[len(none) != 1]} (in {n:,} folder{'' if n == 1 else 's'}): left alone, never packed or deleted")
    if stay or none:
        C.mkdir(C.REPORT_DIR)
        p = not_in_file()
        C.write_csv(p, [{'File': f['Path'], 'Why': f['Why']} for f in files if f['Why']], ['File', 'Why'])
        say(f'  Listed in {p}')
    if a.plan:
        return 0
    if not go:
        say('Nothing to pack.')
        note('cold', Lines=['nothing to pack'])
        return 0
    seven = C.seven_zip()
    each = not KINDS.search(archive)
    kind = (a.type or pick_kind('', bool(seven))) if each else os.path.splitext(archive)[1][1:].lower()
    is7, slim = kind != 'zip', kind == 'boffo'
    if is7 and not seven:
        raise SystemExit(f'A {".boffo" if slim else "7z"} needs 7-Zip, and it is not installed. A zip needs nothing: choose a .zip, or install 7-Zip (www.7-zip.org).')
    if not each:
        r = pack(a, archive, files, go, seven)
        saved([(archive, r)])
        done(a, [(archive, r)], os.path.basename(archive))
        say(f'Done: {archive}')
        return 0
    there, groups, went, failed = by_system(archive), {}, [], []
    short = {folder: x for x, folder, _ in C.ACQUIRED_NAMES}
    for f in go:
        groups.setdefault(f['System'], []).append(f)
    say(f"  One archive for each system: {', '.join(sorted(groups, key=C.system_rank))}")
    for s, some in sorted(groups.items(), key=lambda x: C.system_rank(x[0])):
        C.box(short.get(s, s.upper()), freezer=True)
        target = there.get(s) or os.path.join(archive, f'{s}.{kind}')
        try:
            if not target.lower().endswith('.zip') and not seven:
                raise SystemExit(f'{target} needs 7-Zip, and it is not installed (www.7-zip.org)')
            went.append((target, dict(pack(a, target, some, some, seven), Name=s)))
        except (SystemExit, RuntimeError, OSError) as e:   # (the other systems go on: each has an archive of its own)
            warn(f'{s}: {e}')
            failed.append(s)
    saved(went, failed)
    done(a, went, os.path.basename(archive), failed)
    if failed:
        raise SystemExit(f"Not packed: {', '.join(failed)}. Their originals are all there.")
    say(f'Done: {archive}')
    return 0


def alike(stay):
    """The same reasons, with what differs from game to game left out: 'translation to Por, not English' and so on. (The list names each.)"""
    out = {}
    for why, fs in stay.items():
        for short, like in (('files missing in the arcade set', r'files missing: '), ('translation, not to English', r'translation to .+, not English$'), ('not a game (a demo, video, program or the like)', r'not a game \('),
                            ('an archive with games that are not in the collection (add them first)', r'[\d,]+ of the [\d,]+ games in it ')):
            if re.match(like, why):
                why = short
        out.setdefault(why, []).extend(fs)
    return out


def saved(went, failed=()):
    """The table at the end: what went in each archive, and how small it became."""
    rows, all_ = [], [0, 0, 0]
    for path, r in went:
        n = r['New'], r['Size'], r['Grew']
        all_ = [x + y for x, y in zip(all_, n)]
        rows.append([r.get('Name') or os.path.basename(path)] + _cells(*n))
    rows += [[s] + ['not packed', '-', '-', '-'] for s in failed]
    say('')
    for line in C.grid(['System' if any('Name' in r for _, r in went) or failed else 'Archive', 'New files', 'Before', 'Packed', 'Smaller'], rows, ['TOTAL'] + _cells(*all_) if len(rows) > 1 else None):
        say(line)
    say('')


def _cells(n, before, after):
    return [f'{n:,}', size(before), size(after), f'{100 - 100 * after / before:.0f}%' if before * 0.995 > after > 0 else '-'] if n else ['-'] * 4


def pack(a, archive, files, go, seven):
    """Packs the files of go into one archive, reads them back, and deletes the originals when that was asked. Nothing is deleted unless all
    of them came back right. Returns what was done, in numbers."""
    from . import boffo_cold as BC
    is7, slim = not archive.lower().endswith('.zip'), BC.is_boffo(archive)
    recover(archive)
    C.mkdir(os.path.dirname(archive))
    exists = os.path.exists(archive)
    have = list_archive(archive, seven) if exists else {}
    if slim and exists:
        have = {**BC.opened(archive, seven), **have}   # (a packed game that was opened when it went in is in it too)
    numbered = tuck_in(files, have)
    old_size = os.path.getsize(archive) if exists else 0
    if exists:
        say(f'Adding to {archive} ({len(have):,} files, {size(old_size)})')
        if is7 and old_size > SLOW_7Z:
            warn(f'A {".boffo" if slim else "7z"} is written anew as a whole when files are added: {size(old_size)} is read and written again, and needs that much free space. A new archive beside it is much quicker.')
    else:
        say(f'Making {archive}')

    prog = Progress('Reading', sum(f['Size'] for f in go))

    def read(f):
        f['Crc'] = _crc(f['Path'])
        prog.add(f['Size'])
    n = C.readers([f['Path'] for f in go])   # (more than usual: small files, on an SSD)
    for _ in C.pmap(read, go, n if n > C.workers() else min(4, C.workers())):
        pass
    by_content = {}
    for name, crc, n in have.values():
        by_content.setdefault((crc, n), name.replace('\\', '/'))
    new, stored_as, taken, names, before = [], {}, [], {}, set()
    for f in go:
        k, content = f['Name'].lower(), (f['Crc'], f['Size'])
        there = have.get(k)
        older = next((x[0].replace('\\', '/') for t in numbered[f['Top'].lower()] for x in [have.get(t.lower() + k[len(f['Top']):])] if x and x[1:] == content), None)
        if there and there[1:] == content:
            stored_as[id(f)] = f['Name']
        elif k in names and (names[k]['Crc'], names[k]['Size']) == content:   # (the same file in two acquired folders)
            stored_as[id(f)] = f['Name']
        elif older:   # (in a numbered folder, from before)
            stored_as[id(f)] = older
            before.add(id(f))
        elif there or k in names:
            taken.append(f)   # another file has its name there: never replaced
        elif a.repeats_once and f['Size'] and content in by_content:
            stored_as[id(f)] = by_content[content]
        else:
            new.append(f)
            names[k] = f
            by_content.setdefault(content, f['Name'])
            stored_as[id(f)] = f['Name']
    fresh = {id(f) for f in new}
    repeats = [f for f in go if id(f) in stored_as and id(f) not in fresh and id(f) not in before and stored_as[id(f)] != f['Name']]
    same = len(before) + sum(1 for f in go if stored_as.get(id(f)) == f['Name'] and id(f) not in fresh)
    if same:
        say(f'  {same:,} are in the archive already')
    if repeats:
        say(f'  {len(repeats):,} are the same as another file, so they are stored once ({size(sum(f["Size"] for f in repeats))} saved)')
    if taken:
        warn(f"{len(taken):,} stay in the folder: the archive has another file under the same name (such as {taken[0]['Name']})")
    todo = sum(f['Size'] for f in new)
    where = shutil.disk_usage(os.path.dirname(archive)).free
    if where < (old_size if is7 else 0) + todo * 0.2:
        raise SystemExit(f'Not enough free space for {archive}: {size(where)} free. Nothing was changed.')
    if where < (old_size if is7 else 0) + todo:
        warn(f'{size(where)} is free there: enough only if the games get smaller, as they usually do. If it runs out, nothing is lost.')
    grew = 0
    if new:
        notes = []
        if repeats:
            notes.append((f"_Stored once {dt.datetime.now():%Y-%m-%d %H%M%S}.txt",
                          'These files are the same as another one, which is in this archive once.\n\n' + ''.join(f"{f['Name']}\n    is {stored_as[id(f)]}\n" for f in repeats)))
        say(f'  Packing {C.many(len(new), "file")} ({size(todo)})')
        _mark({'Archive': archive})
        t = time.time()
        BC.write(archive, new, notes, seven) if slim else write_7z(archive, new, notes, seven) if is7 else write_zip(archive, new, notes)
        grew = os.path.getsize(archive) - old_size
        say(f'  Packed: {size(todo)} became {size(grew)}, in {dt.timedelta(seconds=int(time.time() - t))}')
    say('  Reading everything back from the archive')
    wanted = {(stored_as[id(f)], f['Crc'], f['Size']) for f in go if id(f) in stored_as}
    bad = check(archive, sorted(wanted), seven)
    if bad:
        for b in bad[:10]:
            warn(f'Not right in the archive: {b}')
        if new and not is7:
            if exists:
                _put_back(archive)
            else:
                os.remove(archive)   # (made just now)
        recover(archive)
        raise SystemExit(f'{C.many(len(bad), "file", sep="")} did not come back right, so no original was deleted.')
    if os.path.exists(archive + '.restore'):
        os.remove(archive + '.restore')   # (all of it was read back: this is the archive from now on)
    recover(archive)
    say(f'  All {len(wanted):,} files are in the archive and match' if len(wanted) != 1 else '  The file is in the archive and matches')
    gone = changed = 0
    if a.delete_originals:
        dirs = set()
        for f in go:
            if id(f) not in stored_as:
                continue
            try:
                st = os.stat(f['Path'])
                if (st.st_size, st.st_mtime_ns) != (f['Size'], f['Mtime']):
                    warn(f"{f['Path']} changed meanwhile, so it stays")
                    changed += 1
                    continue
                os.remove(f['Path'])
                gone += 1
                d = os.path.dirname(f['Path'])
                while not C.same_path(d, f['Root']) and C.under(d, f['Root']):
                    dirs.add(d)
                    d = os.path.dirname(d)
            except OSError as e:
                warn(f"{f['Path']} could not be deleted: {e.strerror or e}")
                changed += 1
        for d in sorted(dirs, key=len, reverse=True):
            try:
                os.rmdir(d)   # (only when empty)
            except OSError:
                pass
        say(f"  Deleted {C.many(gone, 'original')} from your folder with games you got" + (f'; {changed} stay' if changed else ''))
    return {'Packed': len(wanted), 'Same': same, 'New': len(new), 'Size': todo, 'Grew': grew, 'Gone': gone, 'Stay': changed}


def done(a, went, where, failed=()):
    """Tells the box at the end of the run, and the badges, what was packed."""
    from .badges import add, earn
    from .rollup import count, note
    n = lambda k: sum(r[k] for _, r in went)
    told = [f"{count(n('Packed'), 'file')} packed" + (f" ({n('Same'):,} {'was' if n('Same') == 1 else 'were'} in it already)" if n('Same') else '')] if went else []
    if went:
        told.append(f"{count(n('Gone'), 'original')} deleted" + (f", {n('Stay')} could not be" if n('Stay') else '') if a.delete_originals else 'originals kept')
        told.append(f'in {where}' + (': ' + ', '.join(os.path.basename(p) for p, _ in went) if not KINDS.search(where) else ''))
    if failed:
        told.append('NOT packed: ' + ', '.join(failed))
    note('cold', Lines=told)
    if went:
        earn('cold')
        add('iceage', n('New'), 1000)


def add_parser(sub):
    p = sub.add_parser('cold-storage', help='Pack the games you got into a zip, 7z or .boffo once they are in your collection, then delete the originals.',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--archive', metavar='FILE', help='The .zip, .7z or .boffo: a new one, or one to add to. Or a folder: it gets an archive for each system (SNES.7z).')
    p.add_argument('--type', choices=('7z', 'zip', 'boffo'), help='With a folder: the kind of its new archives (otherwise 7z, or zip without 7-Zip).')
    p.add_argument('--wrap-up', metavar='FOLDER', help="The folder of a year (Cold-Storage-2026): its months are put together in one archive for each system. They are kept, unless --delete-old is given.")
    p.add_argument('--make-boffo', action='append', metavar='FILE', help='Make a .boffo of an archive you have (.zip or .7z), beside it, with the same name and the same files. Repeat it for more, '
                   'or give a folder: all archives in it. They are kept, unless --delete-old is given. --plan says what it would do.')
    p.add_argument('--unpack', metavar='FILE', help='Get the files out of a .boffo again, just as they were.')
    p.add_argument('--to', metavar='FOLDER', help='With --unpack: where to (otherwise a folder beside it, with its name). Nothing there is replaced.')
    p.add_argument('--find', metavar='TEXT', help='With --unpack: only the games with this in their name.')
    p.add_argument('--everything', action='store_true', help="Also files whose game isn't in your collection (otherwise they stay in the folder).")
    p.add_argument('--repeats-once', action='store_true', help='Store a file that is there under several names once; a list in the archive tells the other names.')
    p.add_argument('--delete-originals', action='store_true', help='Delete the packed files from the folder with games you got, once all of them have been read back and match.')
    p.add_argument('--only', action='append', default=[], help='Only the games of these systems, e.g. GB,GBA (default all). The files of the others stay where they are.')
    p.add_argument('--acquired-path', action='append', help='The folder(s) where you put games you got: repeat it, or separate several with ; (remembered).')
    p.add_argument('--plan', action='store_true', help='Only show what would go in and what would stay.')
    p.add_argument('--tidy', action='store_true', help='Tidy up an archive you have: everything is stored once and sorted into a folder for each system. Big ones take hours and a lot of free space: '
                   'look with --plan first.')
    p.add_argument('--merge', action='append', metavar='FILE', help='With --tidy: another .zip, .7z or .boffo whose games go in too (repeat it for more).')
    p.add_argument('--into', metavar='FILE', help="With --tidy: where the result goes. A cold storage that is there gets only what isn't in it yet; another name makes a new archive; a folder gets an archive for each system (otherwise the tidy one takes the old one's place).")
    p.add_argument('--leave-junk', action='store_true', help='With --tidy: leave out junk (Thumbs.db and the like, links to web pages, temporary files). The list of where everything went names each one.')
    p.add_argument('--keep-folders', action='store_true', help='With --tidy: leave the folders as they are.')
    p.add_argument('--work', metavar='FOLDER', help='With --tidy or --make-boffo: where to unpack (otherwise a drive with enough room is chosen).')
    p.add_argument('--delete-old', action='store_true', help='With --tidy or --make-boffo: delete the old archives once the new one has been read back and nothing is missing (otherwise they are kept).')
    p.set_defaults(func=run)
    return p
