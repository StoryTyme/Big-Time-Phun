"""How far a whole run is, and about how long it still takes: for the window's progress bar.

It only reads the lines a run prints anyway, so it costs the run nothing. A run is cut into parts (a step for one system: "Missing
games|NES", or a part of a pull), and how long each part took is kept in run-times.json for the next time. A part that has never run
here counts with a rough guess, and then no time is given: a guess is good enough for a bar, not for "about 5 min left"."""

import json
import os
import re
import time

from . import common as C
from . import slow

FILE = 'run-times.json'   # {part: seconds}, and for pulls {rate: seconds for each MB or game}
GUESS = {'Build': 40, 'Build disc': 300, 'Build ARCADE': 300, 'Add new discs': 5, 'Add new arcade games': 20, 'Add scanned games': 30, 'Delete games now left out': 10, 'Preview': 8,
         'Free homebrew': 5, 'Cover art': 4, 'Missing games': 2, 'Games you got and missing games': 3, 'Export': 180, 'Push': 60, 'Cold storage': 60, 'Sort': 120}
RATES = {'fetch': 0.1, 'pictures': 0.02, 'add': 0.04}   # seconds for each MB, picture and game of a pull, before the first one here
VARIES = ('run export ', 'run remote push', 'run cold-storage', 'Export', 'Push', 'Cold storage')   # as long as what there is to copy this time: the last time says nothing
STEP = re.compile(r'^#####\s+(.+)$')
LIST = re.compile(r'^(.+?): ([A-Z0-9]+(?:, [A-Z0-9]+)*)$')
STATS = re.compile(r'^([\d.]+) ([KMGT]?i?B) / ([\d.]+) ([KMGT]?i?B), (?:\d+%|-),')
FETCH = re.compile(r'^(?:Together: )?(\d+) game(?:s|\(s\))? to fetch \(([\d.,]+) ([KMGT]?B)\)')
PART = re.compile(r'^Part (\d+) of (\d+): (\d+) game(?:s|\(s\))?, ([\d.,]+) ([KMGT]?B)$')
SERVER = re.compile(r'^(?:Push to|Pull from|Mirror to|.+?) .+ \((\d+) of (\d+)\)$')
# a count of the whole part takes this much of what is left of it: after identifying, the games are still to be added
SHARE = {'identified': 0.6, 'Reading': 0.3, 'Packing': 0.8, 'Checking': 0.9, 'transfer': 1, 'Fetching MB': 1, 'Copying': 1, 'Sending': 1, 'Fetching pictures': 1, 'Downloading': 1}


def _mb(n, unit):
    return float(str(n).replace(',', '')) * 1024 ** ('BKMGT'.index(unit[0]) - 2)


def read_times():
    try:
        with open(C.user_file(FILE), encoding='utf-8') as f:
            d = json.load(f)
        return {k: float(v) for k, v in d.items() if isinstance(v, (int, float)) and v >= 0} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _values(args, flag):
    return [args[i + 1] for i, a in enumerate(args[:-1]) if a == flag]


def _only(args):
    from .update import ALL
    some = [x.strip().upper() for v in _values(args, '--only') for x in v.split(',') if x.strip()]
    return [s for s in ALL if s in some] if some else list(ALL)


def _of_update(args):
    """The parts of an update, in its own order (update.run)."""
    from . import update as U
    has, sys_ = (lambda f: f in args), _only(args)
    out = []
    if _values(args, '--scan'):
        out.append('Sort')
    there = {s: U.built(s) for s in sys_}
    if not has('--no-build'):
        carts, discs = [s for s in sys_ if s in U.CART], [s for s in sys_ if s in U.DISC]
        if has('--plan'):
            out += [f'Preview|{s}' for s in carts + discs]
        else:
            new = [s for s in carts if not there[s] and not os.path.exists(U.folder(s))]
            for s in new + [x for x in carts if x not in new] + discs:   # (new ones are built side by side, before the others)
                if there[s]:
                    if s in discs:
                        out.append(f'Add new discs|{s}')
                    elif _values(args, '--scan') and not has('--delete-left-out'):
                        out.append(f'Add scanned games|{s}')
                    elif has('--delete-left-out'):
                        out.append(f'Delete games now left out|{s}')
                else:
                    out.append(f'Build|{s}')
        if 'ARCADE' in sys_:
            out.append('Preview|ARCADE' if has('--plan') else 'Add new arcade games' if there['ARCADE'] else 'Build|ARCADE')
    if not has('--no-homebrew') and not has('--drop-homebrew') and not has('--drop-all'):
        out += [f'Free homebrew|{s}' for s in sys_ if s in ('GB', 'GBC', 'GBA', 'NES')]
    if not has('--plan'):
        done = [s for s in sys_ if there[s] or not has('--no-build') or has('--add-acquired')]
        if not has('--no-art'):
            out += [f'Cover art|{s}' for s in done]
        if not has('--no-missing'):
            kind = 'Games you got and missing games' if has('--add-acquired') else 'Missing games'
            out += [f'{kind}|{s}' for s in done if s != 'ARCADE' or has('--add-acquired')]
    if has('--export-to') or has('--device-profile'):
        out.append('Export')
    if has('--then-archive'):
        out.append('Cold storage')
    return out


def _of_top(args):
    out, sys_ = ['Ratings'], _only(args)
    out += [f"{'Preview' if '--plan' in args else 'Build'}|{s}" for s in sys_]
    return out + ([f'Cover art|{s}' for s in sys_] if '--plan' not in args else [])


class Overall:
    def __init__(self, args, now=None):
        self.args, self.now = [str(a) for a in args], time.time() if now is None else now
        self.times, self.learned = read_times(), {}
        self.pull = self.args[:1] == ['remote'] and self.args[1:2] and self.args[1].startswith('pull') and '--plan' not in self.args
        self.server, self.servers, self.before, self.shown = 1, 1, [], 0.0
        parts = []
        try:
            parts = _of_update(self.args) if self.args[:1] == ['update'] else _of_top(self.args) if self.args[:1] == ['top-games'] else []
        except Exception:   # (never in the way of a run)
            pass
        self.planned = bool(parts)
        self.start(parts or [self.whole()])

    def whole(self):
        """What a run that is not cut into parts is remembered as."""
        out = []
        for a in self.args[:3]:
            if a.startswith('-'):
                break
            out.append(a)
        for f in ('--plan', '--mirror', '--exact', '--mode', '--games-list', '--copy', '--reconnect'):
            if f in self.args:
                out.append(f)
        return ' '.join(['run'] + out + _values(self.args, '--destination') + _values(self.args, '--device-profile') + sorted(_values(self.args, '--only')))

    # ---- the parts
    def part(self, key, secs=None, known=None):
        if secs is None:
            kind, _, s = key.partition('|')
            secs = self.times.get(key)
            known = secs is not None
            if not known:
                from .update import DISC
                secs = GUESS.get(f'{kind} ARCADE' if s == 'ARCADE' else f'{kind} disc' if s in DISC else kind) or GUESS.get(kind, 30)
            elif key.startswith(VARIES) or key.startswith('run ') and secs < 5:   # (over at once: there was nothing to do then)
                known = False
        return {'Key': key, 'Secs': max(0.05, secs), 'Known': bool(known), 'Done': None, 'Base': 0.0, 'What': ''}

    def start(self, keys):
        self.parts, self.i, self.since = [self.part(k) for k in keys], 0, self.now
        self.begun = self.now
        self.kind, self.sums, self.kept, self.seen = '', [0, 0], 0, 0

    def go(self, key):
        """On to this part; the ones before it are over (or had nothing to do). False: it is not one of those still to come."""
        i = next((i for i in range(self.i, len(self.parts)) if self.parts[i]['Key'] == key), None)
        if i is None:
            return False
        if i > self.i:
            self.over()
            self.i = i
        return True

    def over(self):
        p = self.parts[self.i]
        if self.i or self.planned or self.pull:
            self.learned[p['Key']] = self.now - self.since
        self.since, self.sums, self.kept, self.seen = self.now, [0, 0], 0, 0

    def count(self, what, done, total, share=None):
        p = self.parts[self.i]
        if total <= 0:
            return
        if p['What'] != what:
            p['What'], p['Base'] = what, p['Done'] or 0.0
            p['First'] = None
        far = p['Base'] + (1 - p['Base']) * (SHARE.get(what, 0.8) if share is None else share) * min(1.0, done / total)
        if far > (p['Done'] or 0.0):
            p['Done'], p['At'] = far, self.now - self.since
            if p.get('First') is None:
                p['First'] = p['At'], far

    # ---- what a run prints
    def line(self, line, now=None):
        self.now = time.time() if now is None else now
        t = line.strip()
        m = STEP.match(t)
        if m:
            x = SERVER.match(m.group(1))
            if x:   # (all servers, one after the other)
                if self.server < int(x.group(1)):
                    self.before.append(self.now - self.begun)
                    self.finish_parts()
                    self.start([self.whole()])
                self.server, self.servers = int(x.group(1)), int(x.group(2))
            elif self.pull:
                self.pull_step(m.group(1))
            elif self.planned:
                self.step(m.group(1))
            return
        name = C.boxed(t)
        if name is not None:
            if not name:
                return
            if self.planned and self.kind:
                s = 'ARCADE' if name in ('FBNEO', 'MAME') else name
                self.go(f'{self.kind}|{s}')
            elif self.pull and self.seen:   # (its lists and art: one system after the other)
                self.count('systems', self.kept, self.seen, 1)
                self.kept += 1
            return
        if self.pull and self.pulling(t):
            return
        m = STATS.match(t)
        if m:
            done, total = _mb(m.group(1), m.group(2)), _mb(m.group(3), m.group(4))
            if self.pull and self.kind == 'fetch':   # (small files and big ones are fetched one after the other)
                if done < self.sums[1]:
                    self.sums[0] += self.sums[1]
                self.sums[1] = done
                done, total = sum(self.sums), max(self.size, sum(self.sums))
            self.count('transfer', done, total)
            return
        m = slow.LINE.match(line)
        if m:
            what, done, total, unit, _, name = m.groups()
            if not name and what != 'Preparing' and not (self.pull and self.kind == 'add'):   # (with a name it is about that one game)
                self.count(f'{what} {unit}' if what == 'Fetching' else what, int(done), int(total))
            return
        if self.pull:
            return
        m = re.match(r'^\[(\d+)/(\d+)\] ', t)
        if m:
            self.count('games', int(m.group(1)) - 1, int(m.group(2)), 1)
            return
        m = re.match(r'^identified (\d+) of (\d+)$', t, re.I) or re.match(r'^identifying (\d+) of (\d+)\.\.\.$', t, re.I)
        if m:
            self.count('identified', int(m.group(1)), int(m.group(2)))

    def step(self, title):
        m = LIST.match(title) or re.match(r'^(Build) (\S+)$', title)
        self.kind = m.group(1) if m else re.split(r'[: ]', title)[0] if title.startswith(('Sort ', 'Export to ', 'Push to ')) else title
        if self.kind == 'Done':
            return
        some = m.group(2).split(', ') if m else []
        if any(self.go(f'{self.kind}|{s}') for s in some[:1]) or self.go(self.kind):
            return
        if not some and any(p['Key'].startswith(self.kind + '|') for p in self.parts[self.i:]):   # ("Cover art" on its own)
            return
        new = [self.part(f'{self.kind}|{s}' if len(some) > 1 or self.kind != 'Build' and some else ' '.join([self.kind] + some)) for s in some or ['']]
        self.over()
        self.parts[self.i + 1:self.i + 1] = new
        self.i += 1

    # ---- a pull: its parts are known once it says what it fetches
    def rate(self, what, n):
        key = f'pull {what}' + (f' {self.args[2]}' if what == 'fetch' and self.args[2:] and not self.args[2].startswith('-') else '')
        r = self.times.get(key)
        return self.part(key, 1 + n * (RATES[what] if r is None else r), r is not None)

    def pulling(self, t):
        m = FETCH.match(t)
        if m:
            self.batches = [(int(m.group(1)), _mb(m.group(2), m.group(3)))]
            self.plan_pull(1, 1)
            return True
        m = PART.match(t)
        if m:
            i, n, games, size = int(m.group(1)), int(m.group(2)), int(m.group(3)), _mb(m.group(4), m.group(5))
            if i == 1:
                self.whole_pull = self.batches[0]
                self.plan_pull(1, n)
            else:
                self.learn_pull()
                self.go(f'fetch{i}')
            self.kind, self.size, self.games = 'fetch', size, games
            return True
        if t.startswith('Cover art: looking at '):
            self.to('pictures')
            return True
        m = re.match(r'^Kept (\d+) ', t)
        if m and self.kind == 'add':
            self.kept += int(m.group(1))
            self.count('kept', self.kept, self.games, 1)
            return True
        return False

    def plan_pull(self, at, n):
        games, size = self.batches[0]
        self.size, self.games, self.kind, self.batch = size / n, games // n or 1, 'fetch', 0
        self.over()
        self.learned.clear()
        self.parts, self.i = [], 0
        for i in range(1, n + 1):
            for what, x in (('fetch', size / n), ('pictures', games / n), ('add', games / n)):
                if what == 'pictures' and '--no-art' in self.args:
                    continue
                p = self.rate(what, x)
                p['Rate'], p['Key'] = p['Key'], f'{what}{i}'
                self.parts.append(p)
            for what, x in (('lists', 15), ('art', 10)):
                if what == 'lists' or '--no-art' not in self.args:
                    r = self.times.get(f'pull {what}')
                    p = self.part(f'{what}{i}', x if r is None else r, r is not None)
                    p['Rate'] = f'pull {what}'
                    self.parts.append(p)

    def to(self, what):
        """On to this piece of the part of the pull that is going."""
        if not self.parts[self.i].get('Rate'):
            return
        n = re.sub(r'^\D+', '', self.parts[self.i]['Key'])
        if self.kind != what:
            self.learn_pull()
            if self.go(what + n):
                self.kind = what

    def learn_pull(self):
        """The piece that ends now: its speed, for the next pull."""
        p = self.parts[self.i]
        if not p.get('Rate'):
            return
        took, n = self.now - self.since, self.size if self.kind == 'fetch' else self.games
        if self.kind in ('lists', 'art'):
            self.learned[p['Rate']] = took
        elif self.kind != 'fetch' or n >= 5:   # (a few small games say little about a connection)
            self.learned[p['Rate']] = max(0.0, took - 1) / max(n, 0.01)

    def pull_step(self, title):
        m = LIST.match(title)
        if title.startswith('Missing games'):
            self.to('lists')
        elif title.startswith('Cover art'):
            self.to('art')
        elif title.startswith('Add '):
            self.to('add')
        if m:
            self.seen = len(m.group(2).split(', '))

    # ---- what it comes to
    def at(self, now=None):
        """(how far, 0 to 1; seconds left or None). None instead of how far: nothing to go by yet."""
        self.now = now = time.time() if now is None else now
        here, p, sure = now - self.since, self.parts[self.i], 0.0
        if p['Done']:
            all_ = p['At'] / p['Done']   # (by its last count, which can be a while ago)
            began, first = p.get('First') or (p['At'], p['Done'])   # (None: another count has just begun, at nothing done yet)
            if p['What'] in ('Copying', 'Sending', 'transfer') and p['At'] - began >= 20 and p['Done'] > first:
                # (by its own speed: what came before it, such as choosing the games, doesn't count)
                all_ = p['At'] + (p['At'] - began) / (p['Done'] - first) * (1 - p['Done'])
            left = max(all_ - here, 0.05 * all_)
            if p['Done'] < 0.05 and here < 2 * p['Secs'] and (p['Known'] or len(self.parts) > 1):   # (a few percent say little: with what is known, or was guessed)
                left = max(p['Secs'] - here, min(left, 3 * p['Secs']))
            sure = left if here >= 10 and (p['Known'] or p['Done'] >= 0.02) else 0
        elif p['Known']:
            left = max(p['Secs'] - here, 0.05 * p['Secs'])
            sure = left if here < 2 * p['Secs'] + 10 else 0
        elif len(self.parts) == 1 and self.servers == 1:
            return (self.shown or None), None
        else:
            left = p['Secs']
        rest = self.parts[self.i + 1:]
        left += sum(x['Secs'] for x in rest)
        sure += sum(x['Secs'] for x in rest if x['Known'])
        if self.server < self.servers:
            each = (sum(self.before) + now - self.begun + left) / self.server
            left += each * (self.servers - self.server)
            sure = 0
        gone = now - self.begun + sum(self.before)
        if gone > 0:
            far = min(0.99, gone / (gone + left))
            if self.servers == 1 and p['Done'] and here >= 10 and self.shown - far > 0.15 and not p.get('Back'):
                p['Back'], self.shown = True, far   # (far off: the count is right. Once for each part, so the bar doesn't swing)
            self.shown = max(self.shown, far)   # (else it never goes back)
        return self.shown, (left if gone >= 5 and sure >= 0.7 * left else None)

    def finish_parts(self):
        if self.pull:
            self.learn_pull()
            self.learned = {k: v for k, v in self.learned.items() if k.startswith('pull ')}
        else:
            self.learned[self.parts[self.i]['Key']] = self.now - self.since

    def ended(self, ok, now=None):
        """The run is over: what it learned is kept (of a run that was stopped, only the parts that were done)."""
        self.now = time.time() if now is None else now
        if ok:
            self.finish_parts()
        new = {k: round(v, 4) for k, v in self.learned.items() if not self.pull or k.startswith('pull ')}
        if not new:
            return
        d = read_times()
        d.pop('', None)
        for k, v in new.items():
            d.pop(k, None)
            d[k] = v
        d = dict(list(d.items())[-600:])
        f = C.user_file(FILE)
        try:
            C.mkdir(os.path.dirname(f))
            with open(f + '.part', 'w', encoding='utf-8') as out:
                json.dump(d, out, ensure_ascii=False, indent=1)
            C.replace(f + '.part', f)
        except OSError:
            pass


def words(left):
    """ "about 6 min left" """
    return 'under a minute left' if left < 50 else f'about {round(left / 60)} min left' if left < 5400 else f'about {left / 3600:.1f} hours left'
