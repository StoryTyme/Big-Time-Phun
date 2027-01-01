"""cold-storage --tidy: makes one tidy archive of a cold storage that grew messy, and of any others you want in it.

Everything is unpacked, every file is stored once, and what is left goes in a folder for each system. Nothing is lost by it: a
file is only left out when its exact content (SHA-256) is still there, loose or inside an archive that stays. A list in the archive
tells where everything went. The new archive is read back in full before it takes the old one's place, and the old one is kept.

What stays whole:
  - a disc game of several files (a .cue or .gdi and its tracks) and a program with its files: all of it goes, or none
  - an arcade zip: its name and make-up matter, so it only goes when the same zip is there
  - a set (a folder named so: "Complete", "1G1R", "[95 ROMs]"): no holes are made in it
  - what isn't a game goes in a folder of its own, "Not games", when that is certain (notgames.py)
  - an archive that can't be read, needs a password or doesn't unpack in full
"""
import collections
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile
import zlib

from . import boffo_cold as BC
from . import cold_storage as CS
from . import common as C
from . import notgames as NG
from .common import I, say, warn
from .rewind import _alive

PACKED = re.compile(r'\.(zip|7z|rar|gz|tgz|tar|bz2|xz|lzh|lha)$', I)
VOLUME = re.compile(r'^(.*)\.(?:part(\d+)\.rar|(r|s)(\d\d)|(7z|zip)\.(\d{3}))$', I)   # archives in several parts
SHEET = re.compile(r'\.(cue|gdi|ccd|mds)$', I)   # says which files a disc game is made of
WHOLE = re.compile(r'\.(cue|gdi|ccd|mds|exe|dll)$', I)   # in an archive: it only goes when one other place has all of it
PROGRAM = re.compile(r'\.(exe|dll)$', I)
ARCADE = re.compile(r'mame|fb ?neo|fb ?a(lpha)?\b|arcade|cps.?\d|neo.?geo(?!.*(pocket|cd))|darksoft|final ?burn|naomi|atomis ?wave|taito', I)
MIXED = re.compile(r'rom ?pack|emulator', I)
SET = re.compile(r'\bcomplete\b|\b1g1r\b|no-?intro|redump|\brom ?set\b|\[\d[\d,. ]* ?(roms?|games?|files)\]', I)
LEFT = re.compile(r'_unpacked|_rom-workspace|\b(copy|copies|duplicates?|unsorted|temp)\b', I)   # these copies go first
NOTE = re.compile(r'^_[^\\/]*\.txt$', I)   # our own lists, at the top of an archive
GAME = {'NES': 'nes unf unif fds', 'SNES': 'sfc smc swc fig', 'Game Boy': 'gb', 'Game Boy Color': 'gbc', 'Game Boy Advance': 'gba agb', 'Mega Drive': 'md gen smd 32x',
        'Nintendo 64': 'z64 v64 n64', 'TurboGrafx-16': 'pce sgx', 'WonderSwan Color': 'ws wsc', 'Nintendo DS': 'nds', 'Nintendo 3DS': '3ds cci cia cxi', 'Atari Lynx': 'lnx lyx',
        'Atari 2600': 'a26', 'Atari 5200': 'a52', 'Game Gear': 'gg', 'Master System': 'sms', 'SG-1000': 'sg', 'Atari 7800': 'a78', 'ColecoVision': 'col', 'Vectrex': 'vec',
        'Channel F': 'chf', 'Pokemon Mini': 'min', 'Commodore 64': 'd64 t64 prg crt', 'Atari Jaguar': 'j64', 'Amiga': 'adf', 'PICO-8': 'p8', 'TIC-80': 'tic', 'Virtual Boy': 'vb', 'Neo Geo Pocket': 'ngp ngc',
        'PlayStation Portable': 'cso', 'Dreamcast': 'gdi cdi', 'GameCube': 'gcm rvz gcz'}
SYSTEM_OF = {'.' + e: s for s, v in GAME.items() for e in v.split()}
OTHER = CS.OTHER
SORTING = '_being sorted'   # in the folder that gets an archive for each system, while it works
SPARE = 1 << 30   # free space that is left alone
MARK = 'romtools-tidy.txt'   # in our own work folder: it may be removed
INTO = '+\\'   # before the names of files that are in the cold storage that gets the result
GOING = 'tidy.json'   # what a run that is going on uses, so that the next one can clean up after it


def lp(p):
    """A path of any length, on Windows too."""
    p = os.path.abspath(p)
    return p if not C.IS_WINDOWS or p.startswith('\\\\') else '\\\\?\\' + p


def parts(name):
    return [x for x in re.split(r'[\\/]+', name) if x]


def digest(p):
    h, crc, n = hashlib.sha256(), 0, 0
    with open(lp(p), 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                return h.hexdigest(), crc, n
            h.update(b)
            crc, n = zlib.crc32(b, crc), n + len(b)


def walk(root):
    """[(path, path within root)] of all files below a folder."""
    top = lp(root)
    return [(os.path.join(d, f), os.path.relpath(os.path.join(d, f), top)) for d, _, fs in os.walk(top) for f in fs]


def drop(folder):
    """Removes a folder of ours (also files that were packed as read-only)."""
    def again(f, p, _):
        try:
            os.chmod(p, 0o700)
            f(p)
        except OSError:
            pass
    if os.path.isdir(lp(folder)):
        shutil.rmtree(lp(folder), onerror=again)


def recover():
    """Cleans up after a run that was stopped: what it unpacked, and its unfinished archive. False: one is still going on."""
    p = C.user_file(GOING)
    try:
        with open(p, encoding='utf-8') as f:
            d = json.load(f)
        work, fresh = d['Work'], d['New']
    except (OSError, ValueError, KeyError, TypeError):
        return True
    if d.get('Pid') != os.getpid() and _alive(d.get('Pid') or 0):
        return False
    if os.path.exists(os.path.join(work, MARK)):
        drop(work)
    for x in (fresh, fresh + '.part', fresh + '.tmp'):
        if x.endswith(('.new', '.new.part', '.new.tmp')) and os.path.isfile(x):
            os.remove(x)
    if d.get('Into'):   # (stopped while files were added to it)
        CS.recover()
    if os.path.isdir(os.path.dirname(work)) and not os.path.exists(work):   # (else its drive is not there now)
        os.remove(p)
    return True


def unpack(archive, folder, seven, what=''):
    """Returns '' or what 7-Zip said."""
    os.makedirs(lp(folder), exist_ok=True)
    if seven:
        code, out = CS._run7(seven, ['x', '-bso0', '-bsp1' if what else '-bsp0', '-aou', '-p-', '-o' + lp(folder), lp(archive)], what)
        if BC.is_boffo(archive) and os.path.isfile(lp(os.path.join(folder, *BC.B.RECIPE.split('/')))):
            say('  Putting the disc images together again')
            BC.B.restore(lp(folder), lambda l: None if l.startswith('ok') else warn(l))
            shutil.rmtree(lp(os.path.join(folder, '_boffo')), ignore_errors=True)
        return f'code {code}: {out[-300:]}' if code else ''
    try:
        with zipfile.ZipFile(lp(archive)) as z:
            for i in z.infolist():
                z.extract(i, lp(folder))
        return ''
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError, zlib.error, ValueError) as e:
        return str(e)


# ------------------------------------------------------------------ what it takes
def outlook(archives, work='', into='', kind=''):
    """What tidying these up takes, from their lists only: a dict. Raises RuntimeError or OSError when one can't be read.
    into: the cold storage that gets the result, or the name of a new archive; else it takes the place of the first archive."""
    seven = C.seven_zip()
    split = into if into and not CS.KINDS.search(into) else ''
    if split:
        into = os.path.join(split, SORTING, 'x.' + (kind or os.path.splitext(archives[0])[1][1:].lower()))
    fresh, into = (into, '') if into and not os.path.isfile(into) else ('', into)
    if fresh and not fresh.lower().endswith('.zip') and not seven:
        raise RuntimeError('A 7z needs 7-Zip, and it is not installed (www.7-zip.org). Choose a .zip.')
    seen, r = set(), {'Files': 0, 'Size': 0, 'Unpacked': 0, 'Same': 0, 'SameSize': 0, 'Lists': [], 'Split': split}
    for a in archives + [into] * bool(into):
        if not a.lower().endswith('.zip') and not seven:
            raise RuntimeError('A 7z needs 7-Zip, and it is not installed (www.7-zip.org).')
        have = CS.list_archive(a, seven)
        if a == into:
            r['IntoList'] = have
            continue
        r['Lists'].append(have)
        r['Size'] += os.path.getsize(a)
        r['Files'] += len(have)
        for _, crc, n in have.values():
            r['Unpacked'] += n
            if (crc, n) in seen and n:
                r['Same'] += 1
                r['SameSize'] += n
            seen.add((crc, n))
    home = os.path.dirname(os.path.abspath(fresh or into or archives[0]))
    while fresh and not os.path.isdir(home):   # (its folder is made when it is needed)
        if os.path.dirname(home) == home:
            raise RuntimeError(f'{home} is not there now. Plug the drive in, or choose another place.')
        home = os.path.dirname(home)
    r['Goal'] = fresh
    need, out = int(r['Unpacked'] * (2.2 if into else 1.1)) + SPARE, r['Size'] + SPARE   # (into: what is there already is taken out to compare)
    r['Into'], again = into, os.path.getsize(into) if into and not into.lower().endswith('.zip') else 0   # (7-Zip writes all of it anew)
    r['Again'], out = again, out + again
    r.update(Need=need, Out=out, Home=home, HomeFree=shutil.disk_usage(home).free, Work='')
    for w in [work] if work else [C.WORK_ROOT, tempfile.gettempdir(), home]:
        there = w
        while there and not os.path.isdir(there) and os.path.dirname(there) != there:
            there = os.path.dirname(there)
        if not os.path.isdir(there):
            continue
        free, same = shutil.disk_usage(there).free, os.stat(there).st_dev == os.stat(home).st_dev
        r.setdefault('WorkFree', free)
        if free >= need + (out if same else 0):
            r.update(Work=w, WorkFree=free)
            break
    r['Room'] = bool(r['Work']) and r['HomeFree'] >= out
    r['Hours'] = r['Size'] / 50e9 + again / 100e9   # (measured: 392 GB on a USB hard disk took 7.5 hours; the second is a guess)
    return r


def words(r):
    """The outlook in lines, for the log and the window."""
    h = r['Hours']
    out = [f"{r['Files']:,} files: {CS.size(r['Size'])} packed, {CS.size(r['Unpacked'])} unpacked",
           f"At least {r['Same']:,} are the same as another one ({CS.size(r['SameSize'])}); what is inside the archives in it is looked at too" if r['Same'] else
           'No two files are the same at first sight; what is inside the archives in it is looked at too',
           'Time: ' + (f'about {h:.0f} hours on a USB hard disk, less on an SSD' if h >= 1.5 else 'about an hour or two on a USB hard disk, less on an SSD' if h > 0.5 else 'minutes, not hours'),
           f"Room, only while it works: {CS.size(r['Need'])} to unpack" + (f" (in {r['Work']})" if r['Work'] else '') + (f", and up to {CS.size(r['Out'])} beside the cold storage" if r['Into'] else f", and up to {CS.size(r['Out'])} beside the archive for the new one")]
    if r['Into']:
        out.append(f"Goes into {os.path.basename(r['Into'])} ({len(r['IntoList']):,} files, {CS.size(os.path.getsize(r['Into']))}): only what isn't in it yet. " +
                   ('A 7z is written anew as a whole each time, so a big one takes long.' if r['Again'] else 'What is in it is not touched.'))
    if r['Goal']:
        out.append(f"Makes an archive for each system in {r['Split']}" if r['Split'] else f"Makes a new archive: {r['Goal']}")
        have = CS.by_system(r['Split']) if r['Split'] else ()
        if have:
            out.append(f"There already, and added to: {', '.join(have)}")
    if not r['Room']:
        out.append(f"NOT ENOUGH ROOM: {CS.size(r.get('WorkFree', 0))} is free for unpacking, {CS.size(r['HomeFree'])} beside the archive. Free some, or choose a work folder on another drive.")
    return out


# ------------------------------------------------------------------ looking inside
class Look:
    """inside: {content of an archive: None (one thing) or [(name in it, content, size)]}. A content is a SHA-256, or 'crc:...' for
    what was seen in a list only (nothing else has that checksum and size, so it is the only one)."""

    def __init__(self, tmp, seven):
        self.tmp, self.seven, self.inside, self.lists, self.seen = tmp, seven, {}, {}, collections.Counter()
        self.lock, self.odd, self.shut = threading.Lock(), [], {}
        self.prog = CS.Progress('Opening', 1)

    def listing(self, p):
        """[(name, crc, size)], or None when it can't be read."""
        try:
            if p.lower().endswith('.zip'):
                with zipfile.ZipFile(lp(p)) as z:
                    if any(i.flag_bits & 1 for i in z.infolist()):
                        return None
                    return [(i.filename, i.CRC, i.file_size) for i in z.infolist() if not i.is_dir()]
        except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
            pass
        if not self.seven:
            return None
        try:
            r = subprocess.run([self.seven, 'l', '-slt', '-ba', '-sccUTF-8', '-p-', lp(p)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               creationflags=0x08000000 if C.IS_WINDOWS else 0)
        except OSError:
            return None
        if r.returncode:
            return None
        out = []
        for block in re.split(r'\r?\n\r?\n', r.stdout.decode('utf-8', 'replace')):
            v = dict(re.findall(r'^(\w[\w ]*) = ?(.*?)\r?$', block, re.M))
            if not v.get('Path') or v.get('Attributes', '').startswith('D') or v.get('Folder') == '+':
                continue
            if v.get('Encrypted') == '+':
                return None
            out.append((v['Path'], int(v['CRC'], 16) if v.get('CRC') else -1, int(v.get('Size') or 0)))
        return out

    def list_all(self, archives):
        """archives: [(path, content)]. Their lists come first, so that only those that share something are unpacked."""
        def one(x):
            return x[1], self.listing(x[0])
        for s, l in C.pmap(one, archives):
            self.lists[s] = l
            for _, crc, n in l or ():
                self.seen[crc, n] += 1

    def worth(self, l):
        return any(self.seen[crc, n] > 1 or crc < 0 or PACKED.search(name) for name, crc, n in l if n)

    def open(self, p, s, depth=0, threads=1):
        with self.lock:
            if s in self.inside:
                return
        l = self.lists[s] if s in self.lists else self.listing(p)
        if l is None or depth > 6:
            self.inside[s] = None
            return
        if not depth and not self.worth(l):   # (nothing in it is anywhere else)
            self.inside[s] = [(n, f'crc:{s}:{n}', z) for n, _, z in l]
            self.shut[s] = p
            self.prog.add(sum(z for _, _, z in l))
            return
        if shutil.disk_usage(self.tmp).free < sum(z for _, _, z in l) + (1 << 30):
            self.odd.append('no room to look inside ' + os.path.basename(p))
            self.inside[s] = None
            return
        d = tempfile.mkdtemp(dir=self.tmp)
        try:
            said = unpack(p, d, self.seven)
            fs = walk(d)
            if said or len(fs) != len(l):
                self.odd.append(f"{os.path.basename(p)} doesn't unpack in full ({len(fs):,} of {len(l):,} files came out{', with errors' if said else ''}); it is kept as it is")
                self.inside[s] = None
                return

            def one(x):
                q, rel = x
                try:
                    t, crc, n = digest(q)
                except OSError:
                    self.odd.append(f'{rel} in {os.path.basename(p)} could not be read (a virus scanner?)')
                    return rel, f'crc:{s}:{rel}', 1
                if depth:
                    with self.lock:
                        self.seen[crc, n] += 1
                if n and PACKED.search(q) and not VOLUME.match(q):
                    self.open(q, t, depth + 1)
                if not depth:
                    self.prog.add(n)
                return rel, t, n
            self.inside[s] = list(C.pmap(one, fs, threads))
        finally:
            drop(d)

    def again(self):
        """Those that were not worth opening, but share something with what was found deeper in the others since."""
        some = {s: p for s, p in self.shut.items() if self.worth(self.lists[s])}
        for s in some:
            del self.shut[s], self.inside[s]
        return some


# ------------------------------------------------------------------ what stays
class Unit:
    """Files that stay or go together: mostly one; a disc game's files; an archive's volumes."""
    __slots__ = ('files', 'need', 'has', 'strict', 'set', 'rank')


def one_thing(path):
    """An arcade zip, by the folders it is in."""
    q = parts(path)
    return q[-1].lower().endswith('.zip') and not re.search(r'pack|collection|complete|full|roms?\b', q[-1], I) and any(ARCADE.search(x) and not MIXED.search(x) for x in q[:-1])


def sheet_files(path):
    """The other files a disc sheet names."""
    base = os.path.splitext(path)[0]
    if re.search(r'\.(ccd|mds)$', path, I):
        return [base + x for x in ('.img', '.sub', '.mdf', '.cue')]
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            text = f.read(1 << 20)
    except OSError:
        return []
    names = re.findall(r'^\s*FILE\s+"?(.+?)"?\s+\w+\s*$', text, re.M | I) if path.lower().endswith('.cue') else \
        [a or b for a, b in re.findall(r'^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"]+)"|(\S+))\s+\d+\s*$', text, re.M)]
    return [os.path.join(os.path.dirname(path), n) for n in names]


def make_units(files, inside):
    """files: {name: (path, content, size)}. Which belong together, and what each of them holds."""
    up = {}

    def top(x):
        while up.get(x, x) != x:
            x = up[x]
        return x
    low = {os.path.normcase(n): n for n in files}
    by_path = {os.path.normcase(v[0]): n for n, v in files.items()}
    volumes, programs = collections.defaultdict(list), collections.defaultdict(list)
    for n, (p, _, _) in files.items():
        m = VOLUME.match(n)
        if m:
            volumes[m.group(1).lower()].append(n)
        if SHEET.search(n):
            for q in sheet_files(p):
                x = by_path.get(os.path.normcase(os.path.normpath(q)))
                if x:
                    up[top(x)] = top(n)
        if not PACKED.search(n) and os.path.splitext(n)[1].lower() not in SYSTEM_OF:
            programs[os.path.dirname(n)].append(n)
    firsts = set()
    for base, ns in volumes.items():
        first = low.get(os.path.normcase(base + '.rar')) if any(re.search(r'\.[rs]\d\d$', n, I) for n in ns) else None
        ns = ([first] if first else []) + sorted(ns, key=lambda n: (len(n), n.lower()))
        firsts.add(ns[0])
        for n in ns[1:]:
            up[top(n)] = top(ns[0])
    for d, ns in programs.items():
        exe = [n for n in ns if PROGRAM.search(n)]
        if exe and d:
            for n in ns:
                up[top(n)] = top(exe[0])
    groups = collections.defaultdict(list)
    for n in files:
        groups[top(n)].append(n)
    arcade = set()
    seen = set()

    def mark(where, s):
        if one_thing(where):
            arcade.add(s)
        if (s, os.path.dirname(where)) in seen:
            return
        seen.add((s, os.path.dirname(where)))
        for n, t, _ in inside.get(s) or ():
            if t in inside:
                mark(where + '/' + n, t)
    for n, v in files.items():
        if v[1] in inside:
            mark(n, v[1])
    needs, holds, sheets = {}, {}, {}

    def need(s):
        if s not in needs:
            needs[s] = frozenset([s])
            got = inside.get(s)
            if got and s not in arcade:
                needs[s] = frozenset().union(*(need(t) for _, t, z in got if z)) or frozenset([s])
        return needs[s]

    def hold(s):
        if s not in holds:
            holds[s] = frozenset([s])
            holds[s] = frozenset([s]).union(*(hold(t) for _, t, _ in inside.get(s) or ()))
        return holds[s]

    def strict(s):
        if s not in sheets:
            sheets[s] = False
            sheets[s] = any(WHOLE.search(n) or strict(t) for n, t, _ in inside.get(s) or ())
        return sheets[s]
    out = []
    for ns in groups.values():
        u = Unit()
        u.files = sorted(ns, key=lambda n: (n not in firsts, not SHEET.search(n), n.lower()))
        s = [files[n][1] for n in u.files]
        if u.files[0] in firsts and inside.get(s[0]) is not None:
            u.need, u.has = need(s[0]), hold(s[0]).union(s)
            u.strict = strict(s[0])
        else:
            u.need = frozenset().union(*(need(x) for x in s)) if len(s) == 1 else frozenset(s)
            u.has = frozenset().union(*(hold(x) for x in s))
            u.strict = len(s) > 1 or strict(s[0])
        q = parts(u.files[0])
        at = max((i for i, x in enumerate(q[:-1]) if SET.search(x)), default=-1)
        u.set = '\\'.join(q[:at + 1]) if at >= 0 and not any(LEFT.search(x) for x in q[:-1]) else ''
        packed = any(inside.get(x) is not None for x in s)
        u.rank = (not any(LEFT.search(x) for x in q[:-1]), packed, any(named(x)[1] for x in q[:-1]), -len(u.files[0]), u.files[0].lower())
        out.append(u)
    return out


def choose(units):
    """Returns (what stays, what goes). Whatever any of them needs is still held by one that stays. What is in the cold storage that
    gets the result (INTO) always stays."""
    wanted = frozenset().union(*(u.need for u in units)) if units else frozenset()
    count, holders = collections.Counter(), collections.defaultdict(set)
    for i, u in enumerate(units):
        u.has = u.has & wanted
        for x in u.has:
            count[x] += 1
            holders[x].add(i)
    gone = set()

    def attempt(some):
        ours = collections.Counter(x for i in some for x in units[i].has)
        if any(count[x] <= n for x, n in ours.items()):
            return False
        for i in some:
            if units[i].strict:   # (one other place has to have all of it, not a bit here and a bit there)
                need = sorted(units[i].need, key=lambda x: len(holders[x]))
                left = set(holders[need[0]]) - set(some)
                for x in need[1:]:
                    left &= holders[x]
                    if not left:
                        break
                if not left:
                    return False
        for i in some:
            gone.add(i)
            for x in units[i].has:
                holders[x].discard(i)
        count.subtract(ours)
        return True
    sets = collections.defaultdict(list)
    for i in sorted(range(len(units)), key=lambda i: units[i].rank):
        if units[i].files[0].startswith(INTO):
            continue
        if units[i].set:
            sets[units[i].set].append(i)
        else:
            attempt([i])
    for name in sorted(sets, key=lambda n: (-n.count('\\'), -len(n), n)):
        attempt(sets[name])
    if any(count[x] < 1 for x in wanted):
        raise RuntimeError('this would lose something; nothing was changed')
    return [u for i, u in enumerate(units) if i not in gone], [u for i, u in enumerate(units) if i in gone]


# ------------------------------------------------------------------ which folder
_ALIAS = {x: f for _, f, names in C.ACQUIRED_NAMES for x in names.split() if len(x) > 2 and x not in ('sat', 'fba', 'mvs', 'aes', 'pgm')}


def named(folder):
    """(system folder, True when the name says nothing more) of a folder's name, or ('', False)."""
    plain = re.sub(r'[^a-z0-9]', '', folder.lower())
    for _, f, names in C.ACQUIRED_NAMES:
        if plain == re.sub(r'[^a-z0-9]', '', f.lower()):
            return f, True
    s = C.acquired_system(folder)
    if s:
        return s, s != 'Arcade' and plain in ' '.join(n for _, f, n in C.ACQUIRED_NAMES if f == s).split()
    w = re.findall(r'[a-z0-9]+', re.sub(r'(?<=[a-z])(?=[A-Z][a-z])', ' ', folder).lower())
    found, i = [], 0
    while i < len(w):
        for n in range(min(4, len(w) - i), 0, -1):
            if ''.join(w[i:i + n]) in _ALIAS:
                found.append(_ALIAS[''.join(w[i:i + n])])
                i += n - 1
                break
        i += 1
    return (found[0], False) if len(set(found)) == 1 else ('', False)


def file_system(name, s, inside, depth=0):
    """A file's system by what it is, or ''."""
    e = os.path.splitext(name)[1].lower()
    if e in SYSTEM_OF:
        return SYSTEM_OF[e]
    if depth < 4 and inside.get(s):
        v = collections.Counter(x for x in (file_system(n, t, inside, depth + 1) for n, t, _ in inside[s][:4000]) if x)
        if v:
            f, n = v.most_common(1)[0]
            return f if n >= 0.9 * sum(v.values()) else ''
    return ''


def layout(names, system):
    """{name: its new path} of one archive's files. A folder that is all of one system stays together, under that system."""
    tops = {parts(v)[0] if len(parts(v)) > 1 else '' for v in names.values() if not NOTE.match(v)}
    t = next(iter(tops)) if len(tops) == 1 else ''
    if t and not named(t)[0] and t != OTHER and (t == CS.HOME or any(len(parts(v)) > 2 for v in names.values())):
        # (an outer folder that holds everything says nothing: "ROM dump", "Acquired ROMs")
        names = {n: v if NOTE.match(v) else os.path.join(*parts(v)[1:]) for n, v in names.items()}
    return _place(names, system)


VAGUE = set('stuff misc miscellaneous various other others random unsorted sorted sort new old older more temp tmp folder folders file files download downloads downloaded '
            'desktop backup backups bak dump dumps collection collections my rom roms game games set sets pack packs all everything archive archives copy of the from'.split())


def vague(folder):
    """A folder's name that says nothing about what is in it: "stuff", "New folder (2)", "my old roms"."""
    w = re.findall(r'[^\W\d_]+', folder.lower())
    return bool(w) and all(x in VAGUE for x in w)


def _place(names, system):
    out = {}

    def go(items, before):
        """items: [(name, the rest of its path)]."""
        folders = collections.defaultdict(list)
        for n, rest in items:
            if len(rest) == 1:
                out[n] = os.path.join(system(n) or OTHER, *before, *rest)
            else:
                folders[rest[0]].append((n, rest[1:]))
        for f, some in folders.items():
            if f == OTHER and not before:
                go(some, before)
                continue
            s, only = named(f)
            if not s:
                v = collections.Counter(x for x in (system(n) for n, _ in some) if x)
                inner = {x for x, plain in map(named, {d for _, r in some for d in r[:-1]}) if plain}   # ("NES" and "Virtual Boy" in it: not one thing)
                if v and v.most_common(1)[0][1] >= 0.9 * sum(v.values()) and inner <= {v.most_common(1)[0][0]}:
                    s = v.most_common(1)[0][0]
                elif not v and not any(len(r) > 1 for _, r in some):
                    s = OTHER
            if s:
                for n, rest in some:
                    out[n] = os.path.join(s, *before, *([] if only else [f]), *rest)
            else:   # (several systems in it: its own name goes along, unless it says nothing)
                go(some, before if vague(f) else before + [f])
    go([(n, parts(v)) for n, v in names.items() if not NOTE.match(v)], [])
    out.update({n: v for n, v in names.items() if NOTE.match(v)})
    return out


def placed(mine, files, units, inside):
    """{name: its new path} of one archive's files: what isn't a game in "Not games", the games sorted by system."""
    was = {n: NG.sorted_before(rel, CS.HOME) for n, rel in mine.items()}
    was = {n: w for n, w in was.items() if w}   # (there already, from the last time)
    rest = {n: rel for n, rel in mine.items() if n not in was and not NOTE.match(rel)}
    kinds = NG.sort({n: (rel, files[n][2]) for n, rel in rest.items()}, SYSTEM_OF, CS.HOME, lambda n: [x for x, _, _ in inside.get(files[n][1]) or ()] or None,
                    {n for u in units if u.set for n in u.files}, one_thing, lambda f: named(f)[1])
    for u in units:   # (files that belong together: all of them, or none)
        if len({kinds.get(n) for n in u.files}) > 1:
            for n in u.files:
                kinds.pop(n, None)
    out = layout({n: rel for n, rel in mine.items() if n not in was and n not in kinds}, lambda n: file_system(n, files[n][1], inside))
    out.update({n: NG.place(mine[n], k, CS.HOME) for n, k in kinds.items()})
    out.update(was)
    return out


# ------------------------------------------------------------------ the command
def write(archive, files, stage, seven, note, once=False):
    """files: [{'Path', 'Name', 'Size', 'Crc'}]; for a 7z they are in stage already, under their names. once: in one
    go, because each go writes a big 7z anew."""
    if archive.lower().endswith('.zip.new'):
        CS.write_zip(archive, files, [note])
        return
    if note:
        with open(os.path.join(stage, note[0]), 'w', encoding='utf-8') as f:
            f.write(note[1])
    gb = CS._memory() >> 30
    if BC.is_boffo(archive):
        old, used = {'Files': [], 'Opened': []}, set()
        if os.path.exists(archive):
            real = CS.list_real(archive, seven)
            old, used = BC.recipe(archive, seven, real), set(CS.list_archive(archive, seven))
        files, *new = BC.pack_stage(archive, files, stage, seven, used)
    soft = [f['Name'] for f in files if not CS.STORED.search(f['Name']) and not VOLUME.match(f['Name'])]
    hard = [f['Name'] for f in files if CS.STORED.search(f['Name']) or VOLUME.match(f['Name'])]
    if once:
        soft, hard = soft + hard, []
    for what, names, how in (('Packing', soft + ([note[0]] if note else []), ['-mx=9', f"-md={'256m' if gb >= 15 else '64m'}", '-ms=4g', '-mmt=4' if gb >= 15 else '-mmt=2']),
                             ('Storing', hard, ['-mx=0'])):   # (packed already: they don't get smaller)
        if not names:
            continue
        names.sort(key=lambda n: (os.path.splitext(n)[1].lower(), os.path.basename(n).lower()))
        lst = stage + '.txt'
        with open(lst, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(names) + '\n')
        code, out = CS._run7(seven, ['a', '-t7z'] + how + ['-bso0', '-bsp1', '-spd', '-y', '-scsUTF-8', archive, '@' + lst], what, stage)
        if code:
            raise RuntimeError(f'7-Zip stopped with code {code}: {out[-600:]}')
    if BC.is_boffo(archive):
        BC.finish(archive, *new, stage, seven, old)


def aside(archive):
    """The name an old archive gets when the new one takes its place."""
    base, ext = os.path.splitext(archive)
    for i in range(1, 1000):
        p = f"{base} (before tidying up {dt.date.today().isoformat()}{f' {i}' if i > 1 else ''}){ext}"
        if not os.path.exists(p):
            return p
    raise RuntimeError('too many old copies beside ' + archive)


def run(a):
    if not a.archive:
        raise SystemExit('Which archive? --archive "D:\\Cold storage\\My games.7z"')
    archives = list(dict.fromkeys(os.path.abspath(x) for x in [a.archive] + (a.merge or [])))
    for x in archives:
        if not CS.KINDS.search(x) or not os.path.isfile(x):
            raise SystemExit(f'Not a .zip, .7z or .boffo that is there: {x}')
    into = os.path.abspath(a.into) if a.into else ''
    if into and not CS.KINDS.search(into) and not getattr(a, 'split', False):
        if not CS.PLAIN.match(os.path.basename(into)) or os.path.isfile(into):
            raise SystemExit(f'It has to go into a .zip, a .7z or a .boffo, or a folder that gets one for each system: {into}')
        if a.keep_folders:
            raise SystemExit('--keep-folders does not go with a folder that gets an archive for each system')
        return run_split(a, archives, into)
    if into and any(C.same_path(into, x) for x in archives):
        raise SystemExit('The archive to tidy up and the cold storage it goes into are the same one. Leave out --into to tidy it up in its own place.')
    CS.recover(into if into and CS.KINDS.search(into) else archives[0])
    try:
        r = outlook(archives, a.work or '', into, a.type or '')
    except (RuntimeError, OSError) as e:
        raise SystemExit(str(e))
    for x in archives:
        say(f'  {x} ({CS.size(os.path.getsize(x))})')
    for l in words(r):
        say('  ' + l)
    if a.plan:
        return 0
    if not recover():
        raise SystemExit('Another cold storage is being tidied up at the moment. Wait until that is done.')
    if not r['Room']:
        r = outlook(archives, a.work or '', into, a.type or '')   # (a run that was stopped may have had it)
    if not r['Room']:
        raise SystemExit('Not enough free space. Nothing was changed.')
    if r['Hours'] > 1:
        say('  Keep the computer on and awake, and the drives plugged in. If it is stopped, your archives are as they were.')
    work = os.path.join(r['Work'], 'tidy cold storage')
    if os.path.exists(work) and not os.path.exists(os.path.join(work, MARK)):
        raise SystemExit(f'{work} is there already and is not ours. Move it away, or choose another work folder (--work).')
    drop(work)
    os.makedirs(work)
    with open(os.path.join(work, MARK), 'w', encoding='utf-8') as f:
        f.write('A run that tidies up a cold storage works here. It can be removed when none is going on.\n')
    with open(C.user_file(GOING), 'w', encoding='utf-8') as f:
        json.dump({'Work': work, 'New': (r['Goal'] or archives[0]) + '.new', 'Into': r['Into'], 'Pid': os.getpid()}, f)
    try:
        return tidy(a, archives, r, work)
    finally:
        recover()


def tidy(a, archives, r, work):
    seven, began = C.seven_zip(), time.time()
    files, unread, source, old, junk = {}, [], {}, {}, []
    for i, x in enumerate(archives):
        d = os.path.join(work, f'in{i}')
        said = unpack(x, d, seven, 'Unpacking')
        want = collections.Counter((crc, n) for _, crc, n in r['Lists'][i].values())
        got = walk(d)
        if said and len(got) < 0.99 * len(r['Lists'][i]):
            raise SystemExit(f'{x} does not unpack ({said}). Nothing was changed.')
        prog = CS.Progress('Reading', sum(n for _, _, n in r['Lists'][i].values()))

        def read(q):
            try:
                v = digest(q[0])
            except OSError:
                return q, None
            prog.add(v[2])
            return q, v
        for (p, rel), v in C.pmap(read, got):
            if v is None or want[v[1], v[2]] < 1:   # (not what the archive's list says)
                continue
            want[v[1], v[2]] -= 1
            if getattr(a, 'leave_junk', False) and NG.junk(rel, v[2], p):
                junk.append((i, rel))
                continue
            name = f'{i}\\{rel}'
            files[name], source[name], old[name] = (p, v[0], v[2]), rel, v
        missing = +want
        if missing:
            names = [n for n, crc, z in r['Lists'][i].values() if (crc, z) in missing]
            unread += [(x, n) for n in names[:sum(missing.values())]]
    if junk:
        say(f"  Junk, left out as you asked: {C.many(len(junk), 'file')} (each is named in the list of where everything went)")
    if not files:
        raise SystemExit('There is nothing in it.' if not junk else 'There is nothing but junk in it. Nothing was changed.')
    look = Look(os.path.join(work, 'inside'), seven)
    os.makedirs(look.tmp)
    for n, v in old.items():
        look.seen[v[1], v[2]] += 1
    into, theirs = r['Into'], r.get('IntoList') or {}
    for _, crc, n in theirs.values():
        look.seen[crc, n] += 1
    later = {n for n in files if VOLUME.match(n)}
    for n in sorted(later):   # (only the first part of an archive in several is opened)
        m = VOLUME.match(n)
        if int(m.group(2) or m.group(6) or 0) == 1 and not m.group(3):
            later.discard(n)
    todo = {}
    for n, (p, s, z) in files.items():
        if z and (PACKED.search(n) or VOLUME.match(n)) and n not in later:
            todo.setdefault(s, p)
    if todo:
        say(f'  Looking inside {len(todo):,} archives')
        look.list_all([(p, s) for s, p in todo.items()])
        big = [x for x in todo.items() if os.path.getsize(x[1]) >= 1 << 28]
        rest = [x for x in todo.items() if os.path.getsize(x[1]) < 1 << 28]
        while rest or big:
            look.prog = CS.Progress('Opening', sum(z for s, _ in rest + big for _, _, z in look.lists[s] or ()))
            for _ in C.pmap(lambda x: look.open(x[1], x[0]), rest):
                pass
            for s, p in big:   # (big ones one at a time: they need room)
                look.open(p, s, threads=C.workers())
            rest, big = [], list(look.again().items())
    drop(look.tmp)
    if into:
        some = {(v[1], v[2]) for v in old.values()} | {(crc, z) for l in look.lists.values() for _, crc, z in l or ()}
        for name, (p, v) in taken_out(into, [x for x in theirs.values() if x[1:] in some], os.path.join(work, 'into'), seven).items():
            n = INTO + name.replace('/', '\\')
            files[n], source[n], old[n] = (p, v[0], v[2]), name, v
    units = make_units(files, look.inside)
    keep, gone = choose(units)
    to, used = {n: n[len(INTO):] for n in files if n.startswith(INTO)}, {n.replace('/', '\\') for n in theirs}
    home = next((t for t in (parts(n[0])[0] for n in theirs.values()) if t.lower() == CS.HOME.lower()), CS.HOME)
    for i, x in enumerate(archives):
        mine = {n: source[n] for n in files if n.startswith(f'{i}\\')}
        where = placed(mine, files, [u for u in units if u.files[0] in mine], look.inside) if not a.keep_folders else dict(mine)
        stem = os.path.splitext(os.path.basename(x))[0]
        for u in (u for u in keep if u.files[0] in mine):
            first = parts(where[u.files[0]])[0]
            new = {n: os.path.join(first, *parts(where[n])[1:]) if len(u.files) > 1 and not a.keep_folders else where[n] for n in u.files}
            for k in range(1, 10000):
                put = {}
                for n, w in new.items():
                    q = parts(w)
                    if k > 1:   # (another file has that name: this one goes in a folder that says where it is from, all its files together)
                        at = 2 if q[0] == NG.FOLDER and len(q) > 2 else 1
                        q = q[:at] + [f"From {stem}{f' ({k - 1})' if k > 2 else ''}"] + q[at:] if len(q) > 1 else [f"{os.path.splitext(q[0])[0]} ({k}){os.path.splitext(q[0])[1]}"]
                    w = '\\'.join(q)
                    put[n] = w if a.keep_folders or NOTE.match(w) else home + '\\' + w
                if not any(w.lower() in used for w in put.values()):
                    break
            used.update(w.lower() for w in put.values())
            to.update(put)
    folders = {os.path.dirname(w) for w in used}
    if used & folders:
        raise SystemExit(f'{sorted(used & folders)[0]} would be a file and a folder. Nothing was changed.')
    title, k = f'_Where everything went {dt.datetime.now():%Y-%m-%d %H%M%S}', 1
    while f"{title}{f' ({k})' if k > 1 else ''}.txt".lower() in used:
        k += 1
    note = f"{title}{f' ({k})' if k > 1 else ''}.txt", went(archives, files, source, to, units, look.inside, junk)
    if into:
        return add_into(a, archives, r, work, files, to, old, units, look, note, unread, began)
    n_gone, z_gone = sum(len(u.files) for u in gone), sum(files[n][2] for u in gone for n in u.files)
    say(f'  {len(files):,} files: {len(to):,} stay, {n_gone:,} go because their content is there already ({CS.size(z_gone)} unpacked)')
    if not a.keep_folders:
        c = collections.Counter(parts(w)[1] if len(parts(w)) > 2 else '' for w in to.values())
        say('  In folders: ' + ', '.join(f'{k} {v:,}' for k, v in sorted(c.items()) if k))
    if r['Split']:
        return write_split(a, archives, r, work, files, to, old, units, look, note, unread)
    stage = os.path.join(work, 'new')
    os.makedirs(stage)
    target = r['Goal'] or archives[0]
    C.mkdir(os.path.dirname(target))
    zipped = target.lower().endswith('.zip')
    out = []
    for n, w in to.items():
        p = files[n][0]
        if not zipped:
            q = lp(os.path.join(stage, w.replace('\\', os.sep)))
            os.makedirs(os.path.dirname(q), exist_ok=True)
            os.replace(p, q)
            p = q
        out.append({'Path': p, 'Name': w.replace('\\', '/') if zipped else w.replace('\\', os.sep), 'Size': files[n][2], 'Crc': old[n][1]})
    fresh = target + '.new'
    for x in (fresh, fresh + '.part'):
        if os.path.exists(x):
            os.remove(x)
    done = False
    try:
        write(fresh, out, stage, seven, note)
        say('  Reading everything back from the new archive')
        bad = check(fresh, [(f['Name'], f['Crc'], f['Size']) for f in out], seven, zipped, work)
        lost = missing_now(files, to, look.inside, units)
        if bad or lost:
            for b in bad[:10]:
                warn(f'Not right in the new archive: {b}')
            raise SystemExit(f'{C.many(len(bad) + len(lost), "file", sep="")} did not come back right. Your archives are as they were.')
        if r['Goal']:
            os.rename(fresh, target)   # (never over one that came there meanwhile)
        else:
            was = aside(target)
            os.rename(target, was)
            try:
                os.rename(fresh, target)
            except OSError:
                os.rename(was, target)
                raise
        done = True
    finally:
        if not done and os.path.exists(fresh):
            os.remove(fresh)
    olds = archives if r['Goal'] else [was] + archives[1:]
    say(f'  All {len(files):,} files are accounted for. {CS.size(r["Size"])} became {CS.size(os.path.getsize(target))}, in {dt.timedelta(seconds=int(time.time() - began))}')
    C.mkdir(C.REPORT_DIR)
    with open(os.path.join(C.REPORT_DIR, 'cold storage - where everything went.txt'), 'w', encoding='utf-8') as f:
        f.write(note[1])
    say(f"  Where each file went: {os.path.join(C.REPORT_DIR, 'cold storage - where everything went.txt')} (also in the archive)")
    finish(a, olds, unread, look)
    say(f'Done: {target}')
    return 0


def run_split(a, archives, folder):
    """Sorts archives into a folder with an archive for each system. They are all made first, in a folder of their own beside where they
    go; then each takes its place, or is merged into the one that is there."""
    import argparse
    if any(C.same_path(os.path.dirname(x), folder) and x in CS.by_system(folder).values() for x in archives):
        raise SystemExit('One of these archives is in that folder already, as the one of its system. Choose another folder.')
    sorting = os.path.join(folder, SORTING)
    if os.path.exists(sorting) and not os.path.exists(os.path.join(sorting, MARK)):
        raise SystemExit(f'{sorting} is there already and is not ours. Move it away first.')
    one = argparse.Namespace(**{**vars(a), 'archive': archives[0], 'merge': archives[1:], 'into': folder, 'split': True, 'delete_old': False, 'unread': None})
    try:
        if run(one) or a.plan:
            return 0
        for s, p in sorted(CS.by_system(sorting).items(), key=lambda x: C.system_rank(x[0])):
            there = CS.by_system(folder).get(s)
            if not there:
                os.rename(p, os.path.join(folder, os.path.basename(p)))
                continue
            say(f'\n  ---- {s}: into the one that is there')
            run(argparse.Namespace(**{**vars(a), 'archive': p, 'merge': None, 'into': there, 'delete_old': True, 'plan': False}))
            if os.path.exists(p):
                raise SystemExit(f'Not everything in {p} could be read, so nothing was deleted.')
    finally:
        if os.path.exists(os.path.join(sorting, MARK)):
            drop(sorting)
    say('')
    if a.delete_old and not one.unread:
        for x in archives:
            os.remove(x)
        say(f"  Deleted the old archive{'s' if len(archives) > 1 else ''}, as you asked")
    else:
        say('  Kept: ' + '; '.join(archives))
        if a.delete_old:
            say('  They stay because not everything could be read out of them.')
    a.unread = one.unread
    say(f'Done: {folder}')
    return 0


def write_split(a, archives, r, work, files, to, old, units, look, note, unread):
    """An archive for each system, in the folder where they are being sorted. Only when all of them have been read back is it done."""
    seven, sorting, kind = C.seven_zip(), os.path.dirname(r['Goal']), os.path.splitext(r['Goal'])[1]
    lost = missing_now(files, to, look.inside, units)
    if lost:
        raise SystemExit(f'{C.many(len(lost), "file", sep="")} would be missing, such as {lost[0]}. Nothing was changed.')
    groups = collections.defaultdict(list)
    for n, w in to.items():
        groups[parts(w)[1] if len(parts(w)) > 2 else OTHER].append(n)
    drop(sorting)
    os.makedirs(sorting)
    with open(os.path.join(sorting, MARK), 'w', encoding='utf-8') as f:
        f.write('Cold storage is being sorted here. This folder can be removed when no run is going on.\n')
    known = {f for _, f, _ in C.ACQUIRED_NAMES} | {NG.FOLDER}
    for s in sorted(groups):   # (a name that is no system's: in Other)
        if s not in known and s != OTHER:
            groups[OTHER] += groups.pop(s)
    for i, (s, ns) in enumerate(sorted(groups.items(), key=lambda x: C.system_rank(x[0]))):
        fresh, stage, zipped, out = os.path.join(sorting, s + kind) + '.new', os.path.join(work, f'new{i}'), kind.lower() == '.zip', []
        say(f'\n  ---- {s}: {len(ns):,} files ({CS.size(sum(files[n][2] for n in ns))})')
        os.makedirs(stage)
        for n in ns:
            p, w = files[n][0], to[n]
            if not zipped:
                q = lp(os.path.join(stage, w.replace('\\', os.sep)))
                os.makedirs(os.path.dirname(q), exist_ok=True)
                os.replace(p, q)
                p = q
            out.append({'Path': p, 'Name': w.replace('\\', '/') if zipped else w.replace('\\', os.sep), 'Size': files[n][2], 'Crc': old[n][1]})
        write(fresh, out, stage, seven, note)
        say('  Reading everything back from the new archive')
        bad = check(fresh, [(f['Name'], f['Crc'], f['Size']) for f in out], seven, zipped, work)
        if bad:
            for b in bad[:10]:
                warn(f'Not right in the new archive: {b}')
            raise SystemExit(f'{C.many(len(bad), "file", sep="")} did not come back right. Your archives are as they were.')
        os.rename(fresh, fresh[:-4])
        drop(stage)
    a.unread = len(unread)
    say(f'\n  All {len(files):,} files are accounted for, in {len(groups):,} archives')
    for x in dict.fromkeys(look.odd):
        warn(x)
    for x, n in unread[:20]:
        warn(f'{n} could not be read out of {os.path.basename(x)} (damaged, or stopped by a virus scanner), so it is not in the new one')
    C.mkdir(C.REPORT_DIR)
    p = os.path.join(C.REPORT_DIR, 'cold storage - where everything went.txt')
    with open(p, 'w', encoding='utf-8') as f:
        f.write(note[1])
    say(f'  Where each file went: {p} (also in each archive)')
    return 0


def wrap_up(a):
    """The months of a year together: one archive for each system in the year's folder. Archives with everything mixed, from before 2.26.0, are
    sorted first."""
    import argparse
    year = os.path.abspath(a.wrap_up)
    mixed, folders = [p for _, _, p in CS.dated(year)], CS.months(year)
    if not mixed and not folders:
        raise SystemExit(f'There are no months to wrap up in {year}')
    options = lambda **k: argparse.Namespace(**{**vars(a), 'wrap_up': None, 'tidy': True, 'archive': '', 'merge': None, 'into': None, 'keep_folders': False, 'unread': None, **k})
    if mixed:
        say(f"Sorting {len(mixed):,} archive{'' if len(mixed) == 1 else 's'} with all systems together")
        run_split(options(archive=mixed[0]), mixed, year)
    by = collections.defaultdict(list)
    for d in folders:
        for s, p in CS.by_system(d).items():
            by[s].append(p)
    for s, some in sorted(by.items()):
        say(f"\n##### {s}: {len(some):,} month{'' if len(some) == 1 else 's'}")
        there = CS.by_system(year).get(s)
        if not there and len(some) == 1 and a.delete_old and not a.plan:   # (nothing to put together)
            os.rename(some[0], os.path.join(year, os.path.basename(some[0])))
            say(f'  {os.path.basename(some[0])} moved up: only one month has it')
            continue
        kind = f".{a.type}" if a.type else os.path.splitext(some[-1])[1]
        run(options(archive=some[0], merge=some[1:], into=there or os.path.join(year, s + kind)))
    for d in folders if not a.plan else ():
        try:
            os.rmdir(d)   # (only when empty)
        except OSError:
            pass
    say(f'\nDone: {year}')
    return 0


def taken_out(archive, some, folder, seven):
    """Takes these files [(name, crc, size)] out of an archive: {name: (path, digest)}. A checksum in a list is not enough to call two
    files the same when one of them is deleted for it."""
    if not some:
        return {}
    if shutil.disk_usage(os.path.dirname(folder)).free < sum(x[2] for x in some) + (SPARE >> 1):
        raise SystemExit(f'Not enough free space to compare with {archive}. Nothing was changed.')
    os.makedirs(lp(folder))
    say(f'  {len(some):,} files of {os.path.basename(archive)} look the same: taking them out to compare')
    at = {}
    if archive.lower().endswith('.zip'):
        prog = CS.Progress('Comparing', sum(x[2] for x in some))
        with zipfile.ZipFile(archive) as z:
            for name, _, n in some:
                try:
                    at[name] = z.extract(name, lp(folder))
                except (zipfile.BadZipFile, OSError, zlib.error, EOFError, KeyError, NotImplementedError):
                    warn(f'{name} in {archive} could not be read')
                prog.add(n)
    elif BC.is_boffo(archive):
        at = BC.take_out(archive, [x[0] for x in some], folder, seven, 'Comparing')
    else:
        with open(folder + '.txt', 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(x[0] for x in some) + '\n')
        code, said = CS._run7(seven, ['x', '-bso0', '-bsp1', '-spd', '-y', '-p-', '-scsUTF-8', '-o' + lp(folder), archive, '@' + folder + '.txt'], 'Comparing')
        if code:
            warn(f'Not everything could be taken out of {archive}: {said[-300:]}')
        at = {x[0]: lp(os.path.join(folder, x[0].replace('/', os.sep))) for x in some}

    def one(x):
        try:
            v = digest(at[x[0]]) if x[0] in at else None
        except OSError:
            v = None
        return x[0], v if v and v[1:] == x[1:] else None
    return {name: (at[name], v) for name, v in C.pmap(one, some) if v}


def add_into(a, archives, r, work, files, to, old, units, look, note, unread, began):
    """What isn't in the cold storage yet goes in; what is in it stays as it is."""
    target, seven = r['Into'], C.seven_zip()
    zipped = target.lower().endswith('.zip')
    mine = [n for n in files if not n.startswith(INTO)]
    new = [n for n in mine if n in to]
    size = sum(files[n][2] for n in new)
    say(f"  {len(mine):,} files: {len(new):,} are new ({CS.size(size)}), {len(mine) - len(new):,} are in {os.path.basename(target)} already, or there twice")
    if not a.keep_folders and new:
        c = collections.Counter(parts(to[n])[1] if len(parts(to[n])) > 2 else '' for n in new)
        say('  In folders: ' + ', '.join(f'{k} {v:,}' for k, v in sorted(c.items()) if k))
    lost = missing_now(files, to, look.inside, units)
    if lost:
        raise SystemExit(f'{C.many(len(lost), "file", sep="")} would be missing, such as {lost[0]}. Nothing was changed.')
    was, stage, out = os.path.getsize(target), os.path.join(work, 'new'), []
    if shutil.disk_usage(os.path.dirname(target)).free < r['Again'] + size * 0.2 + (SPARE >> 4):
        raise SystemExit(f'Not enough free space for {target}. Nothing was changed.')
    os.makedirs(stage)
    for n in new:
        p, w = files[n][0], to[n]
        if not zipped:
            q = lp(os.path.join(stage, w.replace('\\', os.sep)))
            os.makedirs(os.path.dirname(q), exist_ok=True)
            os.replace(p, q)
            p = q
        out.append({'Path': p, 'Name': w.replace('\\', '/') if zipped else w.replace('\\', os.sep), 'Size': files[n][2], 'Crc': old[n][1]})
    if out:
        CS._mark({'Archive': target})
        if zipped:
            CS.write_zip(target, out, [note])
        else:
            write(target, out, stage, seven, note, once=True)
    say('  Reading everything back from ' + os.path.basename(target))
    wanted = {(w.replace('\\', '/'), old[n][1], old[n][2]) for n, w in to.items()}
    bad = CS.check(target, sorted(wanted), seven)
    if not bad and not BC.is_boffo(target) and len(CS.list_archive(target, seven)) != len(r['IntoList']) + len(out) + bool(out):
        bad = ['it holds another number of files than it should']
    if bad:
        for b in bad[:10]:
            warn(f'Not right in {target}: {b}')
        if out and zipped:
            CS._put_back(target)
        CS.recover(target)
        raise SystemExit(f'{C.many(len(bad), "file", sep="")} did not come back right, so nothing was deleted.')
    if os.path.exists(target + '.restore'):
        os.remove(target + '.restore')   # (all of it was read back: this is the cold storage from now on)
    CS.recover(target)
    say(f'  All {len(mine):,} files are accounted for. {os.path.basename(target)}: {CS.size(was)} became {CS.size(os.path.getsize(target))}, '
        f'in {dt.timedelta(seconds=int(time.time() - began))}')
    C.mkdir(C.REPORT_DIR)
    p = os.path.join(C.REPORT_DIR, 'cold storage - where everything went.txt')
    with open(p, 'w', encoding='utf-8') as f:
        f.write(note[1])
    say(f'  Where each file went: {p}' + (' (also in the cold storage)' if out else ''))
    finish(a, archives, unread, look)
    say(f'Done: {target}')
    return 0


def finish(a, olds, unread, look):
    """Says what could not be read, and deletes the old archives when asked and nothing is missing."""
    for x in dict.fromkeys(look.odd):
        warn(x)
    for x, n in unread[:20]:
        warn(f'{n} could not be read out of {os.path.basename(x)} (damaged, or stopped by a virus scanner), so it is not in the new one')
    if a.delete_old and not unread:
        for x in olds:
            os.remove(x)
        say(f"  Deleted the old archive{'s' if len(olds) > 1 else ''}, as you asked")
    else:
        say('  Kept: ' + '; '.join(olds))
        say('  ' + ('They stay because not everything could be read out of them.' if a.delete_old else 'Look around in the new one first; then you can delete ' + ('them.' if len(olds) > 1 else 'it.')))


def check(archive, wanted, seven, zipped, work):
    """As cold_storage.check, for an archive whose name ends in .new."""
    if zipped:
        have = {}
        prog = CS.Progress('Checking', sum(n for _, _, n in wanted))
        bad = []
        with zipfile.ZipFile(archive) as z:
            for i in z.infolist():
                have[i.filename.lower()] = (i.CRC, i.file_size)
                try:
                    with z.open(i) as f:   # (its checksum is tested at the end)
                        while True:
                            b = f.read(1 << 20)
                            if not b:
                                break
                            prog.add(len(b))
                except (zipfile.BadZipFile, OSError, zlib.error, EOFError):
                    bad.append(i.filename)
        return bad + [n for n, crc, z in wanted if have.get(n.lower()) != (crc, z)]
    if BC.is_boffo(archive):
        return BC.check(archive, wanted, seven)
    have = CS.list_archive(archive, seven)
    bad = [n for n, crc, z in wanted if (have.get(n.replace('\\', '/').lower()) or ('', None, None))[1:] != (crc, z)]
    code, out = CS._run7(seven, ['t', '-bso0', '-bsp1', '-y', '-p-', archive], 'Checking')
    return bad + ([f'7-Zip: {out[-400:]}'] if code else [])


def held(to, files, inside):
    """Every content that can be got out of the new archive."""
    have, todo = set(), [files[n][1] for n in to]
    while todo:
        s = todo.pop()
        if s not in have:
            have.add(s)
            todo += [t for _, t, _ in inside.get(s) or ()]
    return have


def missing_now(files, to, inside, units):
    """A second look, apart from the plan: files whose content isn't in the new archive, nor all that is in them."""
    have, memo = held(to, files, inside), {}

    def there(s):
        if s in have:
            return True
        if s not in memo:
            memo[s] = False
            got = inside.get(s)
            memo[s] = bool(got) and all(there(t) for _, t, z in got if z)
        return memo[s]
    return [u.files[0] for u in units if not all(there(files[n][1]) for n in u.files) and not (VOLUME.match(u.files[0]) and there(files[u.files[0]][1]))]


def went(archives, files, source, to, units, inside, junk=()):
    """The list that tells where each file of the old archives is now."""
    at, queue = {}, collections.deque((files[n][1], w) for n, w in sorted(to.items(), key=lambda x: (PACKED.search(x[0]) is not None, x[1])))
    while queue:
        s, w = queue.popleft()
        if s not in at:
            at[s] = w
            queue.extend((t, w + ' > ' + n.replace('/', '\\')) for n, t, _ in inside.get(s) or ())
    lines = ['Where everything went, when this cold storage was tidied up on ' + dt.date.today().isoformat() + '.',
             'Left: where it was. Right: where it is now, or where the same content is. " > " is: inside that archive.', '']
    for i, x in enumerate(archives):
        lines.append(f'##### {os.path.basename(x)}')
        some = []
        for u in units:
            if not u.files[0].startswith(f'{i}\\'):
                continue
            for n in u.files:
                s = files[n][1]
                if n in to or s in at:
                    w = to.get(n) or at[s]
                else:
                    all_ = sorted({at[x].split(' > ')[0] for x in u.need if x in at})
                    w = 'all that is in it: ' + '; '.join(all_[:4]) + (f' and {len(all_) - 4} more' if len(all_) > 4 else '')
                some.append(f'{source[n]}\t{w}')
        some += [f'{rel}\tLEFT OUT: junk' for j, rel in junk if j == i]
        lines += sorted(some, key=str.lower) + ['']
    return '\n'.join(lines)


HABITS = """# How your cold storage is set up
One folder, with a folder for each year, one for each month in it, and in that an archive for each system:
Cold-Storage \\ Cold-Storage-2026 \\ 2026-12 \\ SNES.7z
Choose the folder once: Cold storage... > Choose the folder. What you archive goes in this month's folder; a new month gets a new one.
Small archives are quick to add to, a damaged one costs you one system of one month, and you find your SNES games without opening the rest.
An old archive with all systems together? Tidy up an archive... sorts it into one for each system.

# Once a year
Cold storage... > Wrap up a year puts the months of a year together: one archive for each system, in the year's folder. What is there twice is stored once.
Do it overnight. It works on one system at a time, and needs about its unpacked size in free space, and room for the new archive.
Keep the computer awake and the drives plugged in. If it is stopped, your archives are as they were.
Keep the months until you have looked around in the new ones.
Leave the yearly ones alone from then on: a 7z is written anew as a whole each time, so adding to a big one takes hours.

# Keep it safe
Keep a second copy on another drive. One hard disk is not a backup, and once the originals are deleted the archive is your only copy.
Let 7-Zip test a big archive once a year (right-click, 7-Zip, Test archive): a disk can go bad without telling.
A virus scanner may stop old emulators and tools in big packs. Don't run programs that came with a ROM pack.

# What to leave alone
Leave the files of a disc game together: the .cue or .gdi names its tracks.
Leave arcade zips zipped and with their own names: emulators know them by those.
Don't use a password: the tools can't add to such an archive.
"""
