"""Splitting a pull between servers (remote pull --split; "Download from several servers" in the window). Experimental.

Several of your own servers have the same game: instead of getting everything from one, each fetches other games at the same time.
There is no fixed share. Every server takes the next games from one list when it is done with its last ones, so a fast one does more:
first those that fewest others have, then the biggest. A game always comes whole, from one server.

A server only helps with a game when it is surely the same one: the same game of the database (region and version included), or, without
a report there (a NAS), a file with the same name and size. What another server sent is tested before it counts.

Nothing here is allowed to stop a pull. A server that has trouble is left out and its games go to the others; what nobody could fetch is
fetched the usual way after it. What went wrong is in the log of the run."""

import os
import re
import shutil
import subprocess
import threading
import time
import traceback
import zipfile

from . import gems, remote as RM, runlog
from . import slow as SL
from .common import I, say, warn

PARTS = '.split'          # in the pull's folder: what each server is fetching now
LEAST = int(float(os.environ.get('ROM_SPLIT_LEAST') or 64) * 1024 ** 2)   # less than this to fetch: not worth asking the others
FIRST = 32 * 1024 ** 2    # the first load of a server, to see how fast it is
TURN = 15                 # seconds a load of small games should take
MOST, FILES = 512 * 1024 ** 2, 200   # and at most this much in one
SMALL = 16 * 1024 ** 2
STALL = float(os.environ.get('ROM_SPLIT_STALL') or 30)   # seconds without a byte: the others take over
UNITS = {'B': 1, 'KiB': 1024, 'MiB': 1024 ** 2, 'GiB': 1024 ** 3, 'TiB': 1024 ** 4}


def _safe(name):
    return re.sub(r'[^\w.-]', '_', name)


def log(text):
    """A line for the log only."""
    runlog.only(f'[split {time.strftime("%H:%M:%S")}] {text}')


def trouble(what):
    """An error of our own: a line that says so, the details in the log."""
    warn(f'Splitting between servers did not work ({what}). Going on the usual way; the details are in the log.')
    log(traceback.format_exc())


# ------------------------------------------------------------------ the same game on another server
def _known(g):
    return bool(g['Name']) and g['Name'] != g['Paths'][0]


def _by_path(g):
    return g['System'].lower(), tuple(p.lower() for p in g['Paths'])


def _by_name(g):
    return g['System'].lower(), g['Name'].lower(), len(g['Paths'])


def index(rows):
    """What a server has, to find games in: {key: row}."""
    out = {}
    for g in rows:
        out[_by_path(g)] = g
        if _known(g) and g['Type'] not in ('Hack', 'Arcade', 'BIOS', 'Samples'):
            out.setdefault(_by_name(g) + (_translated(g),), g)
    return out


def _translated(g):
    return bool(re.search(r'\(Translated\)', g['Game'], I))


def same(g, there):
    """The row of this very game on another server (there: its index), or None."""
    if _known(g) and g['Type'] not in ('Hack', 'Arcade', 'BIOS', 'Samples'):
        x = there.get(_by_name(g) + (_translated(g),))
        if x:
            return x
    x = there.get(_by_path(g))
    if not x or x['Sizes'] != g['Sizes']:
        return None
    # (the names are the same, but the two reports say these are different games)
    return None if _known(g) and _known(x) and x['Name'].lower() != g['Name'].lower() else x


# ------------------------------------------------------------------ who helps
class Member:
    def __init__(self, r, tools, rows):
        self.r, self.rclone, self.env = r, tools[0], tools[1]
        self.title, self.there = RM.title(r), index(rows)
        self.speed, self.fails, self.out = 0.0, 0, False
        self.games = self.bytes = self.busy = 0
        self.secs, self.load, self.since, self.now = 0.0, 0, 0.0, 0   # (now: bytes of the load that are there)

    def left(self):
        """Seconds until it is done with what it is fetching now."""
        return max(0.0, self.load / self.speed - (time.monotonic() - self.since)) if self.load and self.speed else 0.0


def helpers(lead, systems, taken=()):
    """The other servers that can help now, as Members. Nothing is asked: one that needs a password it wasn't given stays out."""
    from . import everywhere
    from . import pull as PL
    from .update import ALL
    names = {lead['Name']} | set(taken)
    keys = {k for k in RM.known_keys(lead)}
    others = [r for r in RM.read_remotes() if r['Name'] not in names]
    found = everywhere.look(others)
    out, why, lock = [], {}, threading.Lock()

    def ask(r):
        answers, outside = found[r['Name']]
        no = everywhere.not_ready(r, outside) or ('' if answers else 'it does not answer')
        if not no and keys & set(RM.known_keys(r)):
            no = f'it is the same computer as {RM.title(lead)}'
        some = [s for s in systems or ALL if not r.get('Systems') or s in r['Systems']]
        if not no and not some:
            no = 'it is saved for other systems only'
        if not no:
            try:
                rows, tools = PL.listed(r, some, quiet=True)
                no = '' if rows else 'its games could not be listed' if rows is None else 'it has no games of these systems'
            except SystemExit as e:
                no = str(e.code)
            except Exception as e:   # (whatever it is: the pull goes on without this one)
                log(f'{RM.title(r)}:\n{traceback.format_exc()}')
                no = f'{type(e).__name__}: {e}'
        with lock:
            if no:
                why[r['Name']] = no
            else:
                out.append(Member(r, tools, rows))

    asked = os.environ.get('ROM_NO_PROMPT')
    os.environ['ROM_NO_PROMPT'] = '1'
    try:
        ts = [threading.Thread(target=ask, args=(r,), daemon=True) for r in others]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
    finally:
        if asked is None:
            os.environ.pop('ROM_NO_PROMPT', None)
        else:
            os.environ['ROM_NO_PROMPT'] = asked
    for r in others:
        if r['Name'] in why:
            say(f"  {RM.title(r)} does not help: {why[r['Name']]}" + ('' if why[r['Name']].endswith('.') else '.'))
    order = [r['Name'] for r in others]
    return sorted(out, key=lambda m: order.index(m.r['Name']))


# ------------------------------------------------------------------ fetching
class Item:
    def __init__(self, g, rows):
        self.g, self.rows, self.size = g, rows, g['Size']   # rows: {member: the game's row there}
        self.tries = {}

    def who(self):
        return [m for m in self.rows if not m.out]


class Split:
    """One pull, split between these members. The first one whose game it is, is its own server: what it sends is not tested again."""
    def __init__(self, members, stage):
        self.members, self.stage = members, stage
        self.staged = {}   # {path in the stage, lower case: (game, member)}
        self.cond, self.queue, self.flying = threading.Condition(), [], []
        self.began = time.monotonic()
        self.secs = 0.0

    def owners(self, g, own=None):
        out = {}
        for m in self.members:
            x = g if m is own else same(g, m.there)
            if x:
                out[m] = x
        return out

    def _choose(self, m):
        """The next load of this member: games of the list, [] when others do better with all that is left."""
        mine = [x for x in self.queue if m in x.rows]
        if not mine:
            return []
        live = [o for o in self.members if not o.out]
        if not m.speed:   # not known yet how fast it is: something small first
            mine.sort(key=lambda x: (x.size > FIRST, len(x.who()) if x.size <= FIRST else 0, -x.size if x.size <= FIRST else x.size))
            most = FIRST
        else:
            waiting = sum(x.size for x in self.queue)
            total = sum(o.speed for o in live) or m.speed

            def worth(x):
                rest = [o.left() + (waiting - x.size) / total + x.size / o.speed for o in x.who() if o is not m and o.speed]
                return not rest or x.size / m.speed <= 1.3 * min(rest) + 5
            mine = sorted((x for x in mine if worth(x)), key=lambda x: (len(x.who()), -x.size))
            # (near the end smaller loads, so that nobody waits long for the last one)
            most = min(MOST, max(FIRST / 4, min(m.speed * TURN, waiting * m.speed / total / 2)))
        out, size, files = [], 0, 0
        for x in mine:
            n = len(x.rows[m]['Paths'])
            if out and (size + x.size > most or files + n > FILES):
                continue
            out.append(x)
            size += x.size
            files += n
            if size >= most:
                break
        return out

    def _fetch(self, m, load):
        """Fetches a load; returns ({item: True when it is all there}, rclone's exit code, what it said, why it was given up)."""
        home = os.path.join(self.stage, PARTS, _safe(m.r['Name']))
        os.makedirs(home, exist_ok=True)
        want = os.path.join(self.stage, PARTS, _safe(m.r['Name']) + '.txt')
        with open(want, 'w', encoding='utf-8', newline='\n') as f:
            f.write(''.join(f"{x.g['System']}/{p}\n" for x in load for p in x.rows[m]['Paths']))
        many = bool(m.r.get('ToolsHost')) and all(s <= SMALL for x in load for s in x.rows[m]['Sizes'])
        p = subprocess.Popen([m.rclone, 'copy', RM.remote_path(m.r), home, '--files-from-raw', want, '--no-traverse', '--transfers', '8' if many else '4', '--retries', '1',
                              '--low-level-retries', '3', '--contimeout', '20s', '--timeout', '1m', '--stats', '1s', '--stats-one-line', '--stats-log-level', 'NOTICE',
                              '--log-level', 'NOTICE'] + RM.NO_CONFIG,
                             env=m.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
        said, moved = [], [time.monotonic()]

        def read():
            for line in p.stdout:
                s = re.search(r'NOTICE:\s+([\d.]+) ([KMGT]?i?B) / [\d.]+ [KMGT]?i?B, ', line)
                if not s:
                    said.append(line)
                elif s.group(2) in UNITS and float(s.group(1)) * UNITS[s.group(2)] > m.now:
                    m.now, moved[0] = float(s.group(1)) * UNITS[s.group(2)], time.monotonic()
        t = threading.Thread(target=read, daemon=True)
        t.start()
        stalled = False
        try:
            while p.poll() is None:
                try:
                    p.wait(1)
                except subprocess.TimeoutExpired:
                    # (rclone goes on trying for minutes; here others can do it. Without others it may)
                    if time.monotonic() - moved[0] > STALL and any(o is not m and not o.out for o in self.members):
                        stalled = True
                        p.kill()
        finally:
            if p.poll() is None:
                p.kill()
            p.wait()
            t.join(5)
        done = {}
        for x in load:
            row, done[x] = x.rows[m], True
            for rel, size in zip(row['Paths'], row['Sizes']):
                f = os.path.join(home, x.g['System'], *rel.split('/'))
                if not os.path.isfile(f) or os.path.getsize(f) != size or row is not x.g and not whole(f):
                    done[x] = False
        return done, p.returncode, ''.join(said), f'nothing came from it for {STALL:.0f} seconds.' if stalled else ''

    def _names(self, m, x):
        """What its files are called in the pull's folder: as its own server calls them, so that two games of one pull never clash."""
        there, own = x.rows[m]['Paths'], x.g['Paths']
        if len(there) == len(own) == 1 and os.path.splitext(there[0])[1].lower() == os.path.splitext(own[0])[1].lower():
            return own
        return there

    def _take(self, m, x):
        """Moves a fetched game to the pull's folder. False: another game with the same file name is there (servers name files their own way)."""
        home, row = os.path.join(self.stage, PARTS, _safe(m.r['Name'])), x.rows[m]
        names = self._names(m, x)
        keys = [f"{x.g['System']}/{rel}".lower() for rel in names]
        with self.cond:
            if any(k in self.staged for k in keys):
                return False
            self.staged.update({k: (x.g, m) for k in keys})
        for rel, name in zip(row['Paths'], names):
            to = os.path.join(self.stage, x.g['System'], *name.split('/'))
            os.makedirs(os.path.dirname(to), exist_ok=True)
            os.replace(os.path.join(home, x.g['System'], *rel.split('/')), to)
        return True

    def _work(self, m):
        while True:
            with self.cond:
                while True:
                    if m.out or not any(m in x.rows for x in self.queue + self.flying):
                        return
                    load = self._choose(m)
                    if load:
                        break
                    self.cond.wait(1)   # (games another one is fetching may come back)
                for x in load:
                    self.queue.remove(x)
                self.flying += load
                m.load, m.since = sum(x.size for x in load), time.monotonic()
            done, code, said, error = {}, 1, '', ''
            try:
                done, code, said, error = self._fetch(m, load)
                for x in load:
                    if done[x] and not self._take(m, x):
                        done[x] = False
                        log(f"{m.title}: {x.g['Game']} has the file name of another game there")
            except Exception as e:   # (a full disk, say: this one stops, its games go to the others)
                error, code = f'{type(e).__name__}: {e}', 1
                log(f'{m.title}:\n{traceback.format_exc()}')
                with self.cond:   # (what was moved completely counts, the rest does not)
                    done = {x: all(os.path.isfile(os.path.join(self.stage, x.g['System'], *p.split('/'))) for p in self._names(m, x))
                            and self.staged.get(f"{x.g['System']}/{self._names(m, x)[0]}".lower(), (None,))[0] is x.g for x in load}
                    for k in [k for k, (g, by) in self.staged.items() if by is m and any(g is x.g and not done[x] for x in load)]:
                        del self.staged[k]
            took = max(time.monotonic() - m.since, 0.01)
            good = [x for x in load if done.get(x)]
            got = sum(x.size for x in good)
            log(f'{m.title}: {len(good)} of {len(load)} game(s), {got / 1024 ** 2:.1f} MB in {took:.1f} s, exit code {code}')
            if code or len(good) < len(load):
                log(said.strip()[-3000:] or 'rclone said nothing')
            with self.cond:
                m.secs, m.bytes, m.games, m.load = m.secs + took, m.bytes + got, m.games + len(good), 0
                m.now = 0
                if got:
                    now = got / took
                    m.speed = now if not m.speed else 0.5 * m.speed + 0.5 * now
                for x in load:
                    self.flying.remove(x)
                    if done.get(x):
                        continue
                    x.tries[m] = x.tries.get(m, 0) + 1
                    if x.tries[m] > 1 or not code:   # (not there after all, or damaged)
                        x.rows.pop(m, None)
                    self.queue.append(x)
                m.fails = 0 if good else m.fails + 1
                if error or m.fails > 1:
                    m.out = True
                    low = said.lower()
                    hint = error or next((h for pat, h in RM.HINTS if re.search(pat, low)), None) or RM._last_error(said)
                    warn(f'{m.title} stopped helping: {hint} The others take over its games.')
                self.cond.notify_all()

    def fetch(self, games):
        """Fetches these [(game, {member: row})]; returns the ones nobody could."""
        self.queue = [Item(g, dict(rows)) for g, rows in games]
        total, before = sum(x.size for x in self.queue), sum(m.bytes for m in self.members)
        began, line = time.monotonic(), SL.Slow('Fetching', total, eta=True)
        ts = [threading.Thread(target=self._work, args=(m,), daemon=True) for m in self.members if not m.out]
        for t in ts:
            t.start()
        most = 0
        while any(t.is_alive() for t in ts):
            for t in ts:
                t.join(0.5)
            most = max(most, min(total, sum(m.bytes + m.now for m in self.members) - before))
            line.at(most)
        self.secs += time.monotonic() - began
        shutil.rmtree(os.path.join(self.stage, PARTS), ignore_errors=True)
        return [x.g for x in self.queue]

    def told(self):
        """How it went: what came from whom, and how fast."""
        some = [m for m in self.members if m.games]
        if not some:
            return
        for m in some:
            say(f"  From {m.title}: {m.games} game(s), {m.bytes / 1024 ** 2:,.1f} MB, {m.bytes / 1024 ** 2 / max(m.secs, 0.01):.1f} MB/s")
        if len(some) > 1:
            say(f'  Together: {sum(m.bytes for m in some) / 1024 ** 2 / max(self.secs, 0.01):.1f} MB/s')


def whole(path):
    """A file another server sent is not damaged (a zip knows its checksums; the rest is checked when it is added)."""
    if not path.lower().endswith('.zip'):
        return True
    try:
        with zipfile.ZipFile(path) as z:
            return z.testzip() is None
    except (OSError, zipfile.BadZipFile, EOFError, ValueError, NotImplementedError, RuntimeError):
        return False
    except Exception:   # (zlib.error, or a kind of zip Python can't read)
        return False


def sweep(stage):
    """What a pull that was cut off was still fetching: the whole files are kept, the rest goes."""
    parts = os.path.join(stage, PARTS)
    if not os.path.isdir(parts):
        return
    for home in os.listdir(parts):
        d = os.path.join(parts, home)
        for base, _, files in os.walk(d) if os.path.isdir(d) else ():
            for f in files:
                p = os.path.join(base, f)
                to = os.path.join(stage, os.path.relpath(p, d))
                if not f.endswith(('.partial', '.part')) and not os.path.exists(to) and whole(p):
                    os.makedirs(os.path.dirname(to), exist_ok=True)
                    os.replace(p, to)
    shutil.rmtree(parts, ignore_errors=True)
