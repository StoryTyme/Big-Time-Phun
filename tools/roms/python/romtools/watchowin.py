"""Boffo Will Watcho, in the window: when he looks at your Downloads folder and the others you gave him, what he does with what comes, and the
note that asks.

Switched on, he asks nothing: games and patches go to their places (watcho.py), and once your downloads have been quiet for a moment the games are
added to your collection, by your rules. At the end one small note says what came of it, and goes away by itself.
Switched off, he only looks for half an hour after you opened a page with hacks from the tools, and then asks. A tick on that note makes the
same answer count for the next minutes, as many as you like."""
import json
import os
import queue
import subprocess
import tempfile
import threading
import time

from . import badges as BD
from . import common as C
from . import eyes as E
from . import patchcatch as P
from . import watcho as W

TITLE = 'Boffo Will Watcho'
LONG = 30 * 60    # seconds he looks when he is off, after the last page with hacks you opened, or what came last
EVERY = 2000      # ms
QUIET = 45        # seconds without anything new before the games are added
SEEN = os.path.join(C.USER_DIR, 'watcho-seen.json')   # {folder: {'Names': what he has seen there, 'Found': when he last took something}}
STAYS = 20        # seconds the note with what he did stays
SHOWN = 4         # names in a note
TAKE, KEEP, LEAVE = 'take', 'keep', 'leave'


class Several:
    """All the folders he watches, as one."""
    def __init__(self, each):
        self.each = each
        self.folder = each[0].folder

    def look(self):
        return [p for w in self.each for p in w.look()]

    def loading(self):
        return any([w.loading() for w in self.each])

    def not_new(self, paths):
        for p in paths:
            for w in self.each:
                if C.under(p, w.folder):
                    w.not_new([p])


class Watcho:
    def __init__(self, app):
        self.app, self.watch, self.until, self.game = app, None, 0, {}
        self.found, self.waiting = [], {}          # (path, its game, what it is) of what the note asks about; what is not whole yet
        self.out, self.busy, self.moving = queue.Queue(), False, 0
        self.job, self.w, self.box = None, None, None
        self.auto = ('', 0)                        # (an answer that counts for a while, until when)
        self.to_add, self.to_patch, self.taken, self.last = {}, [], [], 0   # (to_add: {system folder: the files moved there})
        self.just = ''
        self.trouble, self.left, self.came, self.loading = [], [], 0, False
        self.pairs = []
        self.away, self.asked_away = False, False   # (the note asks about what came while the tools were closed)
        self.hurry = False
        self.seen = self.read_seen()
        self.mine, self.lacked = [], set()

    @staticmethod
    def of(app):
        if not getattr(app, 'watcho', None):
            app.watcho = Watcho(app)
        return app.watcho

    # ---- when he looks
    @property
    def on(self):
        return bool(self.app.settings.get('Watcho'))

    def places(self):
        """The folders he watches: [{'Path', 'Copy'}]. Your Downloads folder until you choose others."""
        mine = [dict(Path=x['Path'], Copy=bool(x.get('Copy'))) for x in self.app.settings.get('WatchoFolders') or [] if isinstance(x, dict) and x.get('Path')]
        if mine:
            return mine
        one = self.app.settings.get('WatchoFrom') or ''   # (before 2.40.0 it was one)
        d = one if one and os.path.isdir(one) else P.downloads()
        return [dict(Path=d, Copy=False)] if d else []

    def downloads(self):
        return next((x['Path'] for x in self.places()), '')

    def place_of(self, path):
        """The folder he watches that this is in: the innermost one."""
        return max((x for x in self.places() if C.under(path, x['Path'])), key=lambda x: len(x['Path']), default={})

    def place_words(self):
        some = self.places()
        return 'in your Downloads folder' if len(some) < 2 else 'in the folders he watches'

    def not_his(self):
        """Folders that are yours already, or that the tools made: a new folder with one of these in it is no download."""
        a = self.app
        some = [a.target.get(), a.host_target.get(), a.work.get(), a.sets.get(), a.export_to.get(), a.top_target.get(), a.hacks_from.get(), a.cold_home.get(), self.folder(), C.USER_DIR, C.TOOLS_DIR,
                *C.split_paths(a.acq.get()), *a.sources]
        t = a.target.get().strip()
        return [os.path.abspath(x.strip()) for x in some + ([os.path.normpath(t) + ' replaced'] if t else []) if x and x.strip() and not x.strip().startswith('server:')]

    # ---- what he saw there
    @staticmethod
    def read_seen():
        try:
            with open(SEEN, encoding='utf-8', errors='surrogatepass') as f:
                d = json.load(f)
            return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def write_seen(self, folder, **what):
        k = os.path.normcase(folder)
        was = self.seen.get(k, {})
        if all(was.get(x) == y for x, y in what.items()):
            return
        self.seen[k] = dict(was, **what)
        try:
            C.mkdir(os.path.dirname(SEEN))
            with open(SEEN + '.part', 'w', encoding='utf-8', errors='surrogatepass') as f:
                json.dump(self.seen, f, ensure_ascii=False)
            os.replace(SEEN + '.part', SEEN)
        except OSError:
            pass   # (then he can't say what came while the tools were closed)

    def turn(self, on):
        """The switch. What is in the folder already is not new: it can be looked through by hand."""
        self.app.settings['Watcho'] = bool(on)
        self.app.save_settings()
        self.until = 0
        self.watch = None
        if on:
            self.begin()
        self.eyes()

    def start(self, title='', system='', base=''):
        """A page with hacks was opened for this game: patches that come now are for it."""
        if not self.on and not self.app.settings.get('CatchPatches', True):
            return
        self.game = dict(Title=title, System=system, Base=base if base and os.path.isfile(base) else '')
        self.until = time.time() + LONG
        self.begin()

    def begin(self, opened=False):
        """opened: the tools were just started: what came since he last looked is told."""
        some = self.places()
        if some and not self.watch:
            self.mine = self.not_his()
            apart = lambda p: any(C.under(x, p) for x in self.mine)
            self.watch = Several([P.Watch(x['Path'], W.worth_a_look, inside=self.on, apart=apart, program=W.PROGRAM.search) for x in some])
            self.copying = [x['Path'] for x in some if x['Copy']]
            self.asked_away = not (opened and self.on and self.app.settings.get('WatchoAway', True))
        if self.watch and not self.job:
            self.job = self.app.root.after(EVERY, self.tick)

    def again(self):
        """His folders were changed: what is in them now is not new."""
        if self.watch:
            self.watch = None
            self.begin()

    def stop(self):
        """No more asking about patches; switched on he goes on looking."""
        self.until = 0
        if not self.on:
            self.watch = None

    def tick(self):
        """The folder is read beside the window: it may be a slow one."""
        self.job = None
        try:
            self.step()
        finally:
            if self.watch or self.w or self.busy or self.moving or self.to_add or self.to_patch:
                self.job = self.app.root.after(EVERY, self.tick)

    def step(self):
        while not self.out.empty():
            f, *args = self.out.get()
            f(*args)
        if self.w:
            self.state()
        self.mine = self.not_his()
        if not self.on and time.time() > self.until and not self.busy:
            self.watch = None
        if self.watch and not self.busy:
            self.busy = True
            threading.Thread(target=self.look, args=(self.watch, dict(self.game) if time.time() < self.until else {}), daemon=True).start()
        if (self.to_add or self.to_patch) and self.may_add():
            self.add()
        self.eyes()

    def look(self, watch, game):
        """Beside the window: what came, and what it is."""
        try:
            if not self.asked_away:
                self.asked_away = True
                done = W.copied()
                some = [p for w in watch.each for p in w.since(self.seen.get(os.path.normcase(w.folder), {}).get('Names', [])) if os.path.normcase(w.folder) in self.seen and os.path.normcase(p) not in done]
                if some:
                    self.out.put((self.while_away, self.judge(self.all_there(watch, some))))
            new = self.all_there(watch, watch.look())
            self.loading = watch.loading()
            if new:
                rows = self.judge(new + [p for p in list(self.waiting) if os.path.isfile(p) and p not in new])
                self.out.put((self.arrived, rows, game))
            if self.on:
                for w in watch.each:
                    if w.there:
                        self.write_seen(w.folder, Names=w.settled())
                    for n in w.left:
                        self.left.append((n, 'a folder with a program in it'))
                    w.left = []
        except Exception as e:   # (one odd file must not stop him)
            self.out.put((self.trouble.append, f'He could not look at what came: {e}'))
        finally:
            self.busy = False

    def all_there(self, watch, files):
        """Of a folder another program fills: only what is whole. The rest is looked at again later."""
        out = []
        for p in files:
            if any(C.under(p, x) for x in self.copying) and not P.LOADING.search(p) and not W.whole(p):
                self.waiting[p] = 'it is not whole yet'
                for w in watch.each:
                    if C.under(p, w.folder):
                        w.again(p)
                        break
                continue
            out.append(p)
        return out

    copying = ()

    def judge(self, files):
        """What these are. Patches are known at a glance; for the rest the databases are read, by a program of its own."""
        rows = [dict(Path=f, With=[], What=W.PATCH, System='', Games=[], Missing=[], Have=[], Why='') for f in files if P.is_patch(f)]
        rest = [f for f in files if not any(r['Path'] == f for r in rows)]
        if rest:
            from .gui import romtools_cmd, tool_env
            fd, out = tempfile.mkstemp('.json', 'romtools-watcho-')
            os.close(fd)
            try:
                subprocess.run(romtools_cmd() + ['watcho', *rest, '--results', out], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3600,
                               env=dict(tool_env(), ROM_ROLLUP='off', **{k: v for k, v in (('ROM_TARGET', self.app_target), ('ROM_ACQUIRED', self.app_acquired)) if v}),
                               creationflags=0x08000000 if C.IS_WINDOWS else 0)
                with open(out, encoding='utf-8', errors='surrogatepass') as f:
                    rows += json.load(f)
            except (OSError, ValueError, subprocess.SubprocessError):
                pass   # (they stay where they are)
            finally:
                try:
                    os.remove(out)
                except OSError:
                    pass
        return rows

    # ---- what came
    def while_away(self, rows):
        """The tools were closed when these came: he asks, once."""
        new = [(r['Path'], {}, r) for r in rows if r['What'] in (W.GAME, W.PATCH)]
        for r in rows:
            if r['What'] == W.PARTS:
                self.waiting[r['Path']] = r['Why']
        if new and not (self.w and self.w.winfo_exists()):
            self.away = True
            self.found += new
            self.show()

    def arrived(self, rows, game):
        for r in rows:
            r['Waited'] = bool(r['With']) and any(p in self.waiting for p in [r['Path']] + r['With'])   # (its parts came one by one)
            self.waiting.pop(r['Path'], None)
            for p in r['With']:
                self.waiting.pop(p, None)
            name = C.readable(os.path.basename(r['Path']))
            if r['What'] == W.PARTS:
                self.waiting[r['Path']] = r['Why']
            elif r['What'] == W.BROKEN and self.on:
                self.trouble.append(f"{name}: {r['Why']}. Download it again.")
            elif r['What'] == W.UNSURE:
                self.left.append((name, r['Why']))
        have = {os.path.normcase(p) for p, _, _ in self.found}
        new = [(r['Path'], game if r['What'] == W.PATCH else {}, r) for r in rows if r['What'] in (W.GAME, W.PATCH) and os.path.normcase(r['Path']) not in have]
        if not new:
            return
        self.came, self.last = time.time(), time.time()
        if self.until > time.time():
            self.until = time.time() + LONG
        answer = TAKE if self.on else self.auto[0] if self.auto[1] > time.time() else ''
        if answer:
            self.answer(answer, new)
        else:
            self.found += new
            self.show()

    def folder(self):
        """Your patches folder, or the one he makes: beside the collection."""
        mine = self.app.hacks_from.get().strip()
        if mine and os.path.isdir(mine):
            return mine
        t = self.app.target.get().strip()
        return os.path.normpath(t) + ' patches' if t and not C.is_drive_root(t) else os.path.join(C.USER_DIR, 'patches')

    def got_folder(self):
        return (C.split_paths(self.app.acq.get()) or [''])[0]

    @property
    def app_target(self):
        return self.paths[0]

    @property
    def app_acquired(self):
        return self.paths[1]

    def eyes(self):
        """What the eyes show, and the paths the thread beside the window needs (it may not ask the window itself)."""
        self.paths = self.app.target.get().strip(), self.app.acq.get().strip()
        state = E.NEEDS if self.trouble else E.OFF if not self.on and not self.watch else E.CAME if time.time() - self.came < 8 or self.moving else E.ON
        for x in self.pairs:
            x.set(state)
        self.placed()

    paths = '', ''

    def placed(self):
        """(The window puts its own here: the pair at the bottom comes and goes.)"""

    def answer(self, what, some):
        """take: to their places, and then added or patched. keep: only to their places. leave: nothing."""
        if what == LEAVE or not some:
            return
        patches, games = self.folder(), self.got_folder()
        rows = []
        for p, g, r in some:
            at = self.place_of(p)
            r['Copy'], r['Root'] = bool(at.get('Copy')), at.get('Path', '')
            if r['What'] == W.PATCH:
                r['For'] = (g.get('System', ''), g.get('Title', ''))
                r['Base'] = g.get('Base', '')
            rows.append(r)
        if any(r['What'] == W.GAME for r in rows) and not games:
            self.trouble.append('Games came, but there is no folder for games you got yet: choose one on the Add games tab.')
        self.moving += 1

        def go():
            try:
                W.take(rows, games, patches)
            except Exception as e:   # (what is not moved is still in Downloads)
                self.out.put((self.trouble.append, f'Something could not be put in its place: {e}'))
            self.out.put((self.moved, what, rows, patches))
        threading.Thread(target=go, daemon=True).start()
        if not self.job:
            self.job = self.app.root.after(EVERY, self.tick)

    def moved(self, what, rows, patches):
        self.moving -= 1
        there = [r for r in rows if r.get('To')]
        mine = [r for r in there if r['What'] == W.PATCH]
        for r in rows:
            if r['Why'] and not r.get('To'):
                name = C.readable(os.path.basename(r['Path']))
                if 'downloaded twice' in r['Why']:
                    self.left.append((name, r['Why']))
                else:
                    self.trouble.append(f"{name}: {r['Why']}")
        book = {r['To']: dict(Title=r['For'][1], Base=r['Base']) for r in mine if r.get('Base')}
        if book:
            P.remember(book)
        if mine and not C.same_path(self.app.hacks_from.get().strip() or '.', patches):
            self.app.hacks_from.set(patches)
            self.app.save_settings()
        for root in {r['Root'] for r in there if r.get('Root')}:
            self.write_seen(root, Found=time.strftime('%Y-%m-%d %H:%M'))
        if self.on:
            self.badges([r for r in there if r['What'] == W.GAME])
        self.taken += there
        self.last = time.time()
        if what == KEEP:
            if there and not self.running():
                self.app.status.configure(text=f"{C.many(len(there), 'patch', 'patches') if len(mine) == len(there) else C.many(len(there), 'file')} put in {'your patches folder' if len(mine) == len(there) else 'place'}. "
                                          + ('Patch my games... has them' if len(mine) == len(there) else 'Add these games and Patch my games... have them') + ' when you are ready.')
            self.taken = []
            return
        for r in there:
            if r['What'] == W.GAME:
                self.to_add.setdefault(r['System'], []).append(r['To'])
        self.to_patch += [r['To'] for r in mine]
        hurry, self.hurry = self.hurry, False
        if (hurry or not self.on) and (self.to_add or self.to_patch) and not self.auto[0]:
            self.last = 0   # (you pressed the button: no waiting)
            if self.may_add():
                self.add()

    @staticmethod
    def badges(games):
        """For what he took in by himself."""
        if games:
            BD.earn('behold', *(['night'] if time.localtime().tm_hour < 5 else []), *(['parts'] if any(r.get('Waited') for r in games) else []))
            BD.add('alleyes', sum(len(r['Games']) or 1 for r in games), 100)

    # ---- adding them
    def running(self):
        """Is a run going? (The window keeps the last one, also when it is over.)"""
        return bool(self.app.runner and self.app.runner.running)

    def may_add(self):
        a = self.app
        if self.running() or getattr(a, 'busy', False) or a.files_job or self.moving or time.time() - self.last < QUIET or self.loading and time.time() - self.last < 1800:
            return False
        try:
            return not a.root.grab_current()   # (not under a window that waits for your answer)
        except Exception:
            return False

    def add(self):
        """The games first, in a run like Add these games, but for what he moved only; then the patches."""
        a = self.app
        if self.to_add:
            folders, self.to_add = self.to_add, {}
            names = [n for n, folder, _ in C.ACQUIRED_NAMES if folder in folders]
            try:
                args = a.run_args(ask=False)
                args = (args if '' in folders else a.for_systems(args, names)) + ['--add-acquired', '--no-update-check', '--no-push']
            except ValueError as e:
                self.trouble.append(f'The games are in their folder, but could not be added: {e}')
                return
            tab = a.current
            mine = [f for f in folders if f] + ([f for _, f, _ in C.ACQUIRED_NAMES if f not in folders] if '' in folders else [])
            before = {f: W.Judge(self.app_target).there(f)[1] for f in mine}
            whole = {f: BD.complete(self.app_target, f) for f in mine}
            self.lacked = {g for f in mine for g in W.Judge(self.app_target).there(f)[0]} if '' in folders else set()
            fd, self.just = tempfile.mkstemp('.json', 'romtools-watcho-')
            with open(fd, 'w', encoding='utf-8', errors='surrogatepass') as f:
                json.dump(folders, f)
            a.start(args, TITLE, {'ROM_ACQUIRED_JUST': self.just})
            if self.on and tab != 'Log':
                a.show(tab)   # (you are doing something else)
            a.after_run = lambda code: self.added(code, before, whole)
        elif self.to_patch:
            some, self.to_patch = [p for p in self.to_patch if os.path.isfile(p)], []
            if not some:
                return
            if not self.on:
                a.plan_hacks(some)
                return
            if a.other_vars['DropHacks'].get():   # (your rules leave hacks out: they wait in the patches folder)
                self.done()
                return
            tab = a.current
            a.start_hacks([*some, '--sure'], TITLE)
            if tab != 'Log':
                a.show(tab)
            a.after_run = lambda code: self.done()

    def added(self, code, before, whole):
        try:
            os.remove(self.just)
        except OSError:
            pass
        if code:
            self.trouble.append('Adding the games did not go well: the log says why.')
        J = W.Judge(self.app_target)
        for f in sorted(before):
            if f in {r['System'] for r in self.taken} and not os.path.isfile(os.path.join(self.app_target, f, '_cleanup report.csv')):
                self.trouble.append(f'{f} is not built yet: its games wait in your folder for games you got. Build it once (Collection tab).')
        for r in self.taken:
            if r['What'] == W.GAME and r['System'] in before:
                now = J.there(r['System'])[1]
                r['Added'] = [g for g in r['Games'] if g in now and g not in before[r['System']]]
        packs = [r for r in self.taken if r.get('Pack') and 'Added' not in r]
        if packs:
            told = {g for r in self.taken for g in r.get('Added', [])}
            packs[0]['Added'] = sorted(g for f in before for g in J.there(f)[1] - before[f] if g not in told)
            packs[0]['Missing'] = [g for g in packs[0]['Added'] if g in self.lacked]
            for r in packs[1:]:
                r['Added'] = []
        if self.on:
            mine = [r for r in self.taken if r.get('Added')]
            BD.earn(*(['packrat'] if any(len(r['Added']) >= 10 for r in mine) else []),
                    *(['cleanplate'] if any(whole.get(f) is False and BD.complete(self.app_target, f) for r in mine for f in ([r['System']] if r['System'] else before)) else []))
        if not self.to_patch:
            self.done()

    def done(self):
        """All of it is in its place: say it once."""
        taken, self.taken = self.taken, []
        if taken or self.trouble:
            self.tell(taken)

    # ---- what the notes say
    @staticmethod
    def short(x):
        return x if len(x) <= 62 else x[:40] + '...' + x[-19:]

    def summary(self, taken):
        games, patches = [r for r in taken if r['What'] == W.GAME], [r for r in taken if r['What'] == W.PATCH]
        new, had = [g for r in games for g in r.get('Added', [])], sum(len(r['Have']) for r in games)
        rest = [r for r in games if not r.get('Added') and not r['Have'] and not any(x.startswith(f"{r['System']} is not built yet") for x in self.trouble)]
        head = ', '.join(x for x in (f"{C.many(len(new), 'game')} added" if new else '', f"{C.many(len(patches), 'patch', 'patches')} put away" if patches else '') if x) or 'Nothing new for your collection'
        lines = [self.short(C.readable(g)) + (' (you were missing it)' if any(g in r['Missing'] for r in games) else '') for g in new]
        lines = lines[:SHOWN] + ([f'and {len(lines) - SHOWN:,} more'] if len(lines) > SHOWN else [])
        if had:
            lines.append('1 you had already' if had == 1 else f'{had:,} you had already')
        if rest:
            lines.append(f"{C.many(len(rest), 'file')} looked at: your rules, or another version you have, kept {'it' if len(rest) == 1 else 'them'} out, or it has no name in the databases")
        return ('Behold! ' if new or patches else '') + f'{head}.', lines + self.trouble[:3]

    def window(self, title, close):
        app, tk, T = self.app, self.app.tk, self.app.theme
        w = tk.Toplevel(app.root, bg=T['Surface'], highlightthickness=1, highlightbackground=T['Gold'])
        w.withdraw()
        w.title(title)
        w.resizable(False, False)
        w.protocol('WM_DELETE_WINDOW', close)
        w.bind('<Escape>', lambda e: close())
        w.attributes('-topmost', True)   # (you are in your browser)
        head = tk.Label(w, font=app.head, fg=T['Gold'], bg=T['Surface'], anchor='w', justify='left', wraplength=440)
        head.pack(fill='x', padx=14, pady=(12, 4))
        names = tk.Label(w, font=app.font, fg=T['Text'], bg=T['Surface'], anchor='w', justify='left', wraplength=440)
        names.pack(fill='x', padx=14)
        return w, head, names

    def never(self, w):
        """The tick that ends a note for good. (The menu of the eyes brings it back.)"""
        app, tk, T = self.app, self.app.tk, self.app.theme
        v = tk.BooleanVar(w, value=False)
        b = tk.Checkbutton(w, text="Don't show this again", variable=v, font=app.font, fg=T['Muted'], bg=T['Surface'], selectcolor=T['Input'], activebackground=T['Surface'], activeforeground=T['Text'], bd=0,
                           highlightthickness=0, anchor='w')
        b.pack(fill='x', padx=12, pady=(8, 0))
        app.hover_tip(b, 'Click the eyes on the Add games tab to have it back.')
        return v

    def keep_setting(self, key, value):
        self.app.settings[key] = value
        self.app.save_settings()

    def ask_again(self, on):
        """Whether he asks about downloads after a page with hacks, when he is off."""
        self.keep_setting('CatchPatches', bool(on))
        if not on:
            self.stop()

    @staticmethod
    def corner(w):
        w.update_idletasks()
        w.geometry(f'+{max(0, w.winfo_screenwidth() - w.winfo_reqwidth() - 24)}+{max(0, w.winfo_screenheight() - w.winfo_reqheight() - 96)}')
        if w.state() == 'withdrawn':
            w.deiconify()

    def tell(self, taken):
        """What he did, for a moment. It stays while the mouse is on it. Not wanted: a line at the bottom, and the eyes say when he needs you."""
        self.hush()
        if self.app.settings.get('WatchoQuiet'):
            self.app.status.configure(text=self.summary(taken)[0])
            return
        self.box, head, names = self.window(TITLE, self.hush)
        w, (title, lines) = self.box, self.summary(taken)
        head.configure(text=title)
        names.configure(text='\n'.join(lines))
        self.quiet = self.never(w)
        row = self.app.tk.Frame(w, bg=self.app.theme['Surface'])
        row.pack(fill='x', padx=14, pady=(10, 12))
        self.app.button(row, 'What he did...', 0, 0, 120, 28, command=lambda: (self.hush(), self.history())).pack(side='left', ipady=3, ipadx=6)
        self.app.button(row, 'OK', 0, 0, 60, 28, command=self.hush).pack(side='left', padx=6, ipady=3, ipadx=12)
        self.corner(w)

        def away():
            if self.box is not w or not w.winfo_exists():
                return
            x, y = w.winfo_pointerxy()
            over = w.winfo_rootx() <= x < w.winfo_rootx() + w.winfo_width() and w.winfo_rooty() <= y < w.winfo_rooty() + w.winfo_height()
            w.after(1500, away) if over else self.hush()
        w.after(STAYS * 1000, away)

    def hush(self):
        if self.box and self.box.winfo_exists():
            if self.quiet.get():
                self.keep_setting('WatchoQuiet', True)
            self.box.destroy()
        self.box = None

    def history(self):
        from .watchlist import Did
        self.trouble, did = [], Did(self)
        self.eyes()
        return did

    # ---- the note that asks
    def words(self):
        games = sum(r['What'] == W.GAME for _, _, r in self.found)
        n, titles = len(self.found) - games, list(dict.fromkeys(g['Title'] for _, g, _ in self.found if g.get('Title')))
        who = f', probably for {titles[0]}' if len(titles) == 1 else f' for {len(titles)} games' if titles else ''
        what = [C.many(games, 'new game')] if games else []
        what = ' and '.join(what + ([C.many(n, 'new patch', 'new patches')] if n else []))
        return f'{what} came while the tools were closed.' if self.away else f'{what} {self.place_words()}{who}.'

    def minutes(self):
        try:
            return max(1, min(24 * 60, int(self.for_long.get())))
        except (ValueError, self.app.tk.TclError):
            return 30

    def show(self):
        app, tk, T = self.app, self.app.tk, self.app.theme
        if not (self.w and self.w.winfo_exists()):
            self.w, self.head, self.list = self.window('What you downloaded', self.leave)
            w = self.w
            self.where = tk.Label(w, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left', wraplength=440)
            self.where.pack(fill='x', padx=14, pady=(6, 6))
            tick = tk.Frame(w, bg=T['Surface'])
            if not self.away:
                tick.pack(fill='x', padx=12)
            self.same, self.for_long = tk.BooleanVar(w, value=False), tk.StringVar(w, value=str(app.settings.get('WatchoMinutes', 30)))
            tk.Checkbutton(tick, text='Do this for the next', variable=self.same, font=app.font, fg=T['Text'], bg=T['Surface'], selectcolor=T['Input'], activebackground=T['Surface'], activeforeground=T['Text'],
                           bd=0, highlightthickness=0).pack(side='left')
            self.long_box = tk.Entry(tick, textvariable=self.for_long, width=4, justify='center', font=app.font, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat', highlightthickness=1,
                                     highlightbackground=T['Border'], highlightcolor=T['Gold'])
            self.long_box.pack(side='left', padx=5, ipady=2)
            self.for_long.trace_add('write', lambda *_: self.same.set(True))   # (who sets the minutes wants them)
            tk.Label(tick, text='minutes, without asking', font=app.font, fg=T['Text'], bg=T['Surface']).pack(side='left')
            self.no_more = self.never(w)
            row = tk.Frame(w, bg=T['Surface'])
            row.pack(fill='x', padx=14, pady=(10, 12))
            self.now = app.button(row, 'Patch now...', 0, 0, 120, 28, kind='primary', command=self.take)
            self.later = app.button(row, 'Keep for later', 0, 0, 120, 28, command=self.keep)
            self.no = app.button(row, 'Leave them there', 0, 0, 130, 28, command=self.leave)
            for b, tip in ((self.now, 'Moves them to their folders. Patches: shows which of your games they fit, and you choose what is made.\nGames: adds what your collection is missing, by your rules.'),
                           (self.later, 'Moves them to their folders: patches to your patches folder, games to your folder for games you got.\nAdd these games and Patch my games... take them all at once, when you are done.'),
                           (self.no, 'They stay where they are, and you are not asked about these again.')):
                b.pack(side='left', padx=(0, 6), ipady=3, ipadx=6)
                app.hover_tip(b, tip)
        kinds = {r['What'] for _, _, r in self.found}
        names = [self.short(C.readable(os.path.basename(p)) if r['What'] == W.PATCH else W.told(r)) for p, _, r in self.found]
        self.head.configure(text=self.words())
        self.now.configure(text='Patch now...' if kinds == {W.PATCH} else 'Add them now' if kinds == {W.GAME} else 'Take them in now')
        self.list.configure(text='\n'.join(names[:SHOWN] + ([f'and {len(names) - SHOWN:,} more'] if len(names) > SHOWN else [])))
        self.where.configure(text='\n'.join([f'Your patches folder: {self.folder()}'] * (W.PATCH in kinds) + [f"Your folder for games you got: {self.got_folder() or 'none yet (Add games tab)'}"] * (W.GAME in kinds)))
        self.state()
        self.corner(self.w)

    def state(self):
        """Nothing can be added or patched while a run is going."""
        if self.w and self.w.winfo_exists():
            self.app.enable(self.now, not self.running())

    def pressed(self, what):
        some, self.found = self.found, []
        if self.w and self.w.winfo_exists():
            if self.no_more.get():
                self.keep_setting('WatchoAway', False) if self.away else self.ask_again(False)
            if self.same.get():
                n = self.minutes()
                self.app.settings['WatchoMinutes'] = n
                self.app.save_settings()
                self.auto = what, time.time() + n * 60
                self.until = max(self.until, self.auto[1])   # (he looks as long as you said)
                self.begin()
            else:
                self.auto = '', 0
            self.w.destroy()
        self.w, self.away = None, False
        self.hurry = what == TAKE
        self.answer(what, [x for x in some if os.path.isfile(x[0])])

    def take(self):
        if not self.running():
            self.pressed(TAKE)

    def keep(self):
        self.pressed(KEEP)

    def leave(self):
        self.pressed(LEAVE)

    # ---- by hand
    def look_now(self):
        """What is in Downloads (and his other folders) already: looked through once, and asked about."""
        folders = [x['Path'] for x in self.places() if os.path.isdir(x['Path'])]
        if not folders or self.busy:
            return
        self.busy = True
        self.app.status.configure(text=f"Looking through {', '.join(folders)}...")
        self.copying = [x['Path'] for x in self.places() if x['Copy']]

        def go():
            try:
                files, done = [], W.copied()
                for d in folders:
                    with os.scandir(d) as some:
                        files += sorted(e.path for e in some if e.is_file() and W.worth_a_look(e.name) and os.path.normcase(e.path) not in done)
                files = [p for p in files if not any(C.under(p, x) for x in self.copying) or W.whole(p)]
                self.out.put((self.looked, self.judge(files) if files else []))
            except OSError as e:
                self.out.put((self.trouble.append, str(e)))
            finally:
                self.busy = False
        threading.Thread(target=go, daemon=True).start()
        if not self.job:
            self.job = self.app.root.after(EVERY, self.tick)

    def looked(self, rows):
        have = {os.path.normcase(p) for p, _, _ in self.found}
        new = [(r['Path'], {}, r) for r in rows if r['What'] in (W.GAME, W.PATCH) and os.path.normcase(r['Path']) not in have]
        self.app.status.configure(text=f"{C.many(len(new), 'game or patch', 'games and patches')} {self.place_words()}." if new else f'No games or patches {self.place_words()}.')
        if new:
            self.found += new
            self.show()
