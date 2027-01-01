"""Folders...: every folder these tools use, in one window. The boxes are the same ones as on the tabs: what changes here changes there, and
the other way round."""
import os

from . import common as C

TITLE = 'All your folders'
WIDE, ROW = 640, 48


def rows(app):
    """[(its name, what it is for, its box, how to pick one)]"""
    return [('Your collection', 'the finished games (Collection tab)', app.target, 'Where the finished collection goes'),
            ('Build from', 'big folders of games you keep, only read', app.sets, 'Main folder to build from'),
            ('Games you got', 'new ones to add; several with ;', app.acq, 'Folder with the games you got'),
            ('Patches', 'ROM hacks and translations to patch games with', app.hacks_from, 'Folder with your patches'),
            ('Themes', 'looks you downloaded for your devices', app.themes_from, 'Folder with the themes you downloaded'),
            ('Manuals', 'your own, to send along with their games', app.manuals_from, 'Folder with your manuals'),
            ('Cold storage', 'it gets a folder for each year', app.cold_home, 'Your cold storage folder'),
            ('Device', 'the card, or server:NAME/folder (Devices tab)', app.export_to, 'The SD card or drive to copy to'),
            ('Top games', 'new or empty: it is cleared at every build', app.top_target, 'A new or empty folder for the top games'),
            ('To host', 'empty: your collection', app.host_target, 'The collection to host'),
            ('Temporary', 'for unpacking; empty: the usual place', app.work, 'Temporary folder for unpacking archives')]


def missing(text):
    """A folder is named that isn't there (now)."""
    return any(os.path.isabs(p) and not os.path.isdir(p) for p in C.split_paths(text))


class Folders:
    def __init__(self, app):
        from .gui import THEME, Tooltip, show_folder
        tk = app.tk
        self.app, self.open_path = app, lambda p: show_folder(app, p)
        self.w = w = tk.Toplevel(app.root, bg=THEME['Surface'])
        w.title(TITLE)
        w.transient(app.root)
        self.rows = rows(app)
        high = 44 + ROW * len(self.rows) + 48
        x = max(0, min(app.panel.winfo_rootx() - 40, w.winfo_screenwidth() - WIDE - 10))
        y = max(0, min(app.panel.winfo_rooty() + 20, w.winfo_screenheight() - high - 80))
        w.geometry(f'{WIDE}x{high}+{x}+{y}')
        w.resizable(False, False)
        app.label(w, 'The same boxes as on the tabs: a change here counts everywhere, right away. In red: not there now.', 16, 12, WIDE - 32)
        self.names, self.entries, self.opens, self.traces = [], [], [], []
        for i, (name, what, var, title) in enumerate(self.rows):
            y = 42 + i * ROW
            lb = app.label(w, name, 16, y, 150, bold=True)
            note = app.label(w, what, 170, y, WIDE - 360)
            e = tk.Entry(w, textvariable=var, font=app.font, bg=THEME['Input'], fg=THEME['Text'], insertbackground=THEME['Text'], disabledbackground=THEME['Surface'],
                         disabledforeground=THEME['Muted'], relief='flat', highlightthickness=1, highlightbackground=THEME['Border'], highlightcolor=THEME['Gold'])
            e.place(x=16, y=y + 19, width=WIDE - 32 - 178, height=23)
            b = app.button(w, 'Browse...', WIDE - 188, y + 18, 92, 25, command=lambda v=var, t=title: self.pick(v, t))
            o = app.button(w, 'Open', WIDE - 90, y + 18, 74, 25, command=lambda v=var: self.go(v))
            if var is app.host_target and app.host_on():
                e.configure(state='disabled')
                b.configure(state='disabled')
                note.configure(text='can be changed when hosting is off')
            self.names.append(lb)
            self.entries.append(e)
            self.opens.append(o)
            self.traces.append((var, var.trace_add('write', lambda *_, i=i: self.soon(i))))
            self.show(i)
        app.label(w, 'More folders to build from? They go in the list on the Collection tab.', 16, high - 38, WIDE - 140)
        self.close = app.button(w, 'Close', WIDE - 90, high - 42, 74, 28, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        w.bind('<Destroy>', self.gone)
        self.waiting = {}

    def pick(self, var, title):
        app = self.app
        have = C.split_paths(var.get())
        d = app.pick_folder(title, have[0] if have else '')
        if not d:
            return
        d = os.path.normpath(d)
        if var is app.acq and have and d not in have:   # (several can be named: added, as Add folder... does)
            d = '; '.join(have + [d])
        var.set(d)
        if var is app.cold_home:
            app.tidy_cold_home()

    def go(self, var):
        for p in C.split_paths(var.get() or (self.app.target.get() if var is self.app.host_target else '')):
            if os.path.isdir(p):
                self.open_path(p)
                return

    def soon(self, i):
        """While something is typed, the disk is asked only after a pause."""
        if self.waiting.get(i):
            self.w.after_cancel(self.waiting[i])
        self.waiting[i] = self.w.after(300, lambda: self.show(i))

    def show(self, i):
        from .gui import THEME
        text = self.rows[i][2].get()
        self.entries[i].configure(fg=THEME['Danger'] if missing(text) else THEME['Text'])
        there = [p for p in C.split_paths(text or (self.app.target.get() if self.rows[i][2] is self.app.host_target else '')) if os.path.isdir(p)]
        self.opens[i].configure(state='normal' if there else 'disabled')

    def gone(self, e):
        if e.widget is self.w:
            for var, t in self.traces:
                var.trace_remove('write', t)
            self.app.tidy_cold_home()
            self.app.save_settings()
