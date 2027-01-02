"""Patches you download while you look for hacks: seen as they arrive in your Downloads folder, and offered a place in your patches folder,
with the game they are probably for. It only looks after you opened a hack page or a search here, for half an hour, at files that came after
that; nothing moves before you say so, and a file that is no patch is left alone."""
import json
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile

from . import common as C
from . import hacks as K

KEPT = os.path.join(C.USER_DIR, 'patch-games.json')   # {a patch or archive: the game it was downloaded for}
LONG = 30 * 60    # seconds it looks, after the last page you opened or the last patch that came
EVERY = 2000      # ms
SHOWN = 4         # names in the note


def downloads():
    from . import pickwin
    return dict(pickwin.near_home()).get('Downloads', '')


def is_patch(path):
    """A patch, or an archive with one in it. By its first bytes too: a page saved as hack.ips is none."""
    try:
        if K.PATCH_EXT.search(path):
            with open(path, 'rb') as f:
                return K.patch_format(f.read(16)) is not None
        if path.lower().endswith('.zip'):
            with zipfile.ZipFile(path) as z:
                return any(K.PATCH_EXT.search(n) for n in z.namelist())
        seven = C.seven_zip() if K.ARCHIVE_EXT.search(path) else None
        if seven:
            r = subprocess.run([seven, 'l', '-slt', '-ba', '-sccUTF-8', '-p-', path], stdin=subprocess.DEVNULL, capture_output=True, timeout=60, creationflags=0x08000000 if C.IS_WINDOWS else 0)
            return any(K.PATCH_EXT.search(x.strip()) for x in r.stdout.decode('utf-8', 'replace').splitlines() if x.startswith('Path = '))
    except (OSError, ValueError, RuntimeError, NotImplementedError, zipfile.BadZipFile, subprocess.SubprocessError):
        pass
    return False


class Watch:
    """What came into a folder since now. look() gives the patches that are whole: the same size twice, and not still being written."""
    def __init__(self, folder):
        self.folder, self.last = folder, {}
        self.known = self.files()

    def files(self):
        out = {}
        try:
            with os.scandir(self.folder) as some:
                for e in some:
                    if (K.PATCH_EXT.search(e.name) or K.ARCHIVE_EXT.search(e.name)) and e.is_file():
                        s = e.stat()
                        out[e.name] = s.st_size, s.st_mtime_ns
        except OSError:
            return dict(getattr(self, 'known', {}))   # (not there for a moment: nothing new)
        return out

    def look(self):
        now, out = self.files(), []
        for name, how in now.items():
            if self.known.get(name) == how:
                continue
            p = os.path.join(self.folder, name)
            if how[0] and self.last.get(name) == how and not os.path.exists(p + '.part'):   # (Firefox: an empty file beside its .part)
                self.known[name] = how
                if is_patch(p):
                    out.append(p)
        self.last = now
        return out


# ------------------------------------------------------------------ which game a patch came for
def _book():
    try:
        with open(KEPT, encoding='utf-8') as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(some):
    """some: {path of a patch: {'Title', 'Base' (the file of the game, or '')}}"""
    book = {k: v for k, v in _book().items() if os.path.exists(k)}
    book.update({os.path.normcase(os.path.abspath(p)): v for p, v in some.items()})
    try:
        C.mkdir(os.path.dirname(KEPT))
        with open(KEPT + '.part', 'w', encoding='utf-8') as f:
            json.dump(book, f, ensure_ascii=False, indent=1)
        os.replace(KEPT + '.part', KEPT)
    except OSError:
        pass   # (only a help: the patch can still be given its game by hand)


def came_for(shown):
    """The game this patch was downloaded for, {'Title', 'Base'}, when it was and its file is still there; else None. shown: 'file' or 'archive|name in it'."""
    got = _book().get(os.path.normcase(os.path.abspath(shown.split('|')[0])))
    return got if got and got.get('Base') and os.path.isfile(got['Base']) else None


def names_it(title, *texts):
    """Does any of these say the game's name (without its subtitle)?"""
    from .hackfind import look_for
    flat = lambda x: ' ' + ' '.join(re.findall(r'[^\W_]+', (x or '').lower().replace("'", ''))) + ' '
    return bool(flat(look_for(title)).strip()) and any(flat(look_for(title)) in flat(x) for x in texts)


def put_away(path, folder, system, title):
    """Moves a patch to <patches folder>/<system>/<game>/, never over another; its new path."""
    if C.under(path, folder):
        return path   # (your patches folder is the Downloads folder: it is there)
    at = os.path.join(folder, *[K.R.safe_name(x) for x in (system, title) if x and K.R.safe_name(x)])
    C.mkdir(at)
    stem, ext = os.path.splitext(os.path.basename(path))
    to, n = os.path.join(at, stem + ext), 1
    while os.path.exists(to):
        n += 1
        to = os.path.join(at, f'{stem} ({n}){ext}')
    shutil.move(path, to)
    return to


# ------------------------------------------------------------------ beside the window
class Catcher:
    def __init__(self, app):
        self.app, self.watch, self.until, self.game, self.found, self.fresh = app, None, 0, {}, [], []
        self.job, self.busy, self.w = None, False, None

    @staticmethod
    def of(app):
        if not getattr(app, 'catcher', None):
            app.catcher = Catcher(app)
        return app.catcher

    def start(self, title='', system='', base=''):
        """A page with hacks was opened for this game."""
        if not self.app.settings.get('CatchPatches', True):
            return
        self.game = dict(Title=title, System=system, Base=base if base and os.path.isfile(base) else '')
        self.until = time.time() + LONG
        if not self.watch:
            d = downloads()
            if not d:
                return
            self.watch = Watch(d)
        if not self.job:
            self.job = self.app.root.after(EVERY, self.tick)

    def stop(self):
        self.until, self.watch = 0, None

    def tick(self):
        """The folder is read beside the window: it may be a slow one."""
        self.job = None
        if self.fresh:
            some, self.fresh = self.fresh, []
            have = {os.path.normcase(p) for p, _ in self.found}
            self.found += [x for x in some if os.path.normcase(x[0]) not in have]
            self.until = time.time() + LONG
            self.show()
        elif self.w:
            self.state()
        if time.time() > self.until and not self.busy:
            self.watch = None
        if self.watch and not self.busy:
            self.busy = True
            threading.Thread(target=self.look, args=(self.watch, dict(self.game)), daemon=True).start()
        if self.watch or self.w or self.busy:
            self.job = self.app.root.after(EVERY, self.tick)

    def look(self, watch, game):
        try:
            self.fresh = self.fresh + [(p, game) for p in watch.look()]
        finally:
            self.busy = False

    # ---- the note
    def folder(self):
        """Your patches folder, or the one it makes: beside the collection."""
        mine = self.app.hacks_from.get().strip()
        if mine and os.path.isdir(mine):
            return mine
        t = self.app.target.get().strip()
        return os.path.normpath(t) + ' patches' if t and not C.is_drive_root(t) else os.path.join(C.USER_DIR, 'patches')

    def words(self):
        n, games = len(self.found), list(dict.fromkeys(g['Title'] for _, g in self.found if g['Title']))
        who = f", probably for {games[0]}" if len(games) == 1 else f' for {len(games)} games' if games else ''
        return f"{C.many(n, 'new patch', 'new patches')} in your Downloads folder{who}."

    def show(self):
        app, tk, T = self.app, self.app.tk, self.app.theme
        if not (self.w and self.w.winfo_exists()):
            self.w = w = tk.Toplevel(app.root, bg=T['Surface'], highlightthickness=1, highlightbackground=T['Gold'])
            w.withdraw()
            w.title('Patches you downloaded')
            w.resizable(False, False)
            w.protocol('WM_DELETE_WINDOW', self.leave)
            w.bind('<Escape>', lambda e: self.leave())
            self.head = tk.Label(w, font=app.head, fg=T['Gold'], bg=T['Surface'], anchor='w', justify='left', wraplength=440)
            self.head.pack(fill='x', padx=14, pady=(12, 4))
            self.list = tk.Label(w, font=app.font, fg=T['Text'], bg=T['Surface'], anchor='w', justify='left')
            self.list.pack(fill='x', padx=14)
            self.where = tk.Label(w, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left', wraplength=440)
            self.where.pack(fill='x', padx=14, pady=(6, 8))
            row = tk.Frame(w, bg=T['Surface'])
            row.pack(fill='x', padx=14, pady=(0, 12))
            self.now = app.button(row, 'Patch now...', 0, 0, 120, 28, kind='primary', command=self.patch)
            self.later = app.button(row, 'Keep for later', 0, 0, 120, 28, command=self.keep)
            self.no = app.button(row, 'Leave them there', 0, 0, 130, 28, command=self.leave)
            for b, tip in ((self.now, 'Moves them to your patches folder, and shows which of your games they fit. You still choose what is made.'),
                           (self.later, 'Moves them to your patches folder. Patch my games... > My patches folder takes them all at once, when you are done looking.'),
                           (self.no, 'They stay where they are, and you are not asked about these again.')):
                b.pack(side='left', padx=(0, 6), ipady=3, ipadx=6)
                app.hover_tip(b, tip)
            w.attributes('-topmost', True)   # (you are in your browser)
        names = [C.readable(os.path.basename(p)) for p, _ in self.found]
        cut = lambda x: x if len(x) <= 62 else x[:40] + '...' + x[-19:]
        self.head.configure(text=self.words())
        self.list.configure(text='\n'.join([cut(x) for x in names[:SHOWN]] + ([f'and {len(names) - SHOWN:,} more'] if len(names) > SHOWN else [])))
        self.where.configure(text=f'Your patches folder: {self.folder()}')
        self.state()
        w = self.w
        w.update_idletasks()
        w.geometry(f'+{max(0, w.winfo_screenwidth() - w.winfo_reqwidth() - 24)}+{max(0, w.winfo_screenheight() - w.winfo_reqheight() - 96)}')
        if w.state() == 'withdrawn':
            w.deiconify()

    def running(self):
        """Is a run going? (The window keeps the last one, also when it is over.)"""
        return bool(self.app.runner and self.app.runner.running)

    def state(self):
        """Nothing can be patched while a run is going."""
        if self.w and self.w.winfo_exists():
            self.app.enable(self.now, not self.running())

    def shut(self):
        if self.w and self.w.winfo_exists():
            self.w.destroy()
        self.w, self.found = None, []

    def leave(self):
        self.shut()

    def moved(self):
        """All of them in the patches folder, each with its game remembered; their new paths."""
        folder, out, book, bad = self.folder(), [], {}, []
        for p, g in self.found:
            if not os.path.isfile(p):
                continue   # (moved or deleted by hand meanwhile)
            try:
                to = put_away(p, folder, g['System'], g['Title'])
            except OSError as e:
                bad.append(f'{os.path.basename(p)}: {e.strerror or e}')
                continue
            out.append(to)
            if g['Base']:
                book[to] = dict(Title=g['Title'], Base=g['Base'])
        if book:
            remember(book)
        if out and not C.same_path(self.app.hacks_from.get().strip() or '.', folder):
            self.app.hacks_from.set(folder)
            self.app.save_settings()
        self.shut()
        if bad:
            self.app.message('These could not be moved, and are still in your Downloads folder:\n\n' + '\n'.join(bad[:8]), 'Patches', 'warning')
        return out

    def keep(self):
        n = len(self.moved())
        if n and not self.running():
            self.app.status.configure(text=f"{C.many(n, 'patch', 'patches')} put in your patches folder. Patch my games... has them when you are ready.")

    def patch(self):
        if self.running():
            return
        some = self.moved()
        if some:
            self.app.plan_hacks(some)
