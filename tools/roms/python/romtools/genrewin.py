"""The genres of a pull: the line that says which, the window to tick them, and the question of Pull new games..."""

from . import genres as G


class GenreLine:
    """Genres: all [Choose...]. The choice (app.pull_genres; empty: all) is kept while the program is open, for every pull."""
    def __init__(self, app, window, parent):
        tk, T = app.tk, app.theme
        self.app, self.window = app, window
        app.pull_genres = getattr(app, 'pull_genres', [])
        self.f = f = tk.Frame(parent, bg=T['Surface'])
        app.button(f, 'Choose...', 0, 0, 80, 24, command=lambda: GenrePicker(app, window, self.show)).pack(side='right', ipadx=10, ipady=2)
        tk.Label(f, text='Genres', font=app.head, fg=T['Gold'], bg=T['Surface']).pack(side='left', anchor='n', pady=3)
        self.lbl = tk.Label(f, font=app.font, bg=T['Surface'], anchor='w', justify='left', wraplength=330)
        self.lbl.pack(side='left', fill='x', expand=True, padx=8, pady=3)
        self.show()

    def show(self):
        some = self.app.pull_genres
        self.lbl.configure(text='only ' + shown(some) if some else 'all', fg=self.app.theme['Gold' if some else 'Text'])


def shown(some):
    return ', '.join(some) if len(some) < 8 else ', '.join(some[:6]) + f' and {len(some) - 6} more'


def args(app):
    some = getattr(app, 'pull_genres', [])
    return ['--genre', ','.join(some)] if some else []


class GenrePicker:
    def __init__(self, app, parent, done):
        tk, T = app.tk, app.theme
        self.app, self.done, self.parent = app, done, parent
        self.w = w = tk.Toplevel(parent, bg=T['Surface'])
        w.title('Genres to pull')
        w.transient(parent)
        w.resizable(False, False)
        w.geometry(f'+{parent.winfo_rootx() + 24}+{parent.winfo_rooty() + 24}')
        tk.Label(w, text="A game can have several genres: it is fetched when one of them is ticked. Unknown is for games whose genre isn't known. "
                         'Your rules, regions and systems count as well.', font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left',
                 wraplength=460).pack(fill='x', padx=14, pady=(12, 8))
        grid = tk.Frame(w, bg=T['Surface'])
        grid.pack(fill='x', padx=14)
        self.vars, rows = {}, -(-len(G.GENRES) // 3)
        for i, g in enumerate(G.GENRES):
            v = self.vars[g] = tk.BooleanVar(value=not app.pull_genres or g in app.pull_genres)
            tk.Checkbutton(grid, text=g, variable=v, font=app.font, anchor='w', fg=T['Text'], bg=T['Surface'], activebackground=T['Surface'], activeforeground=T['Text'],
                           selectcolor=T['Back'], bd=0, highlightthickness=0, command=self.check).grid(row=i % rows, column=i // rows, sticky='ew', pady=1)
        for c in range(3):
            grid.columnconfigure(c, weight=1, uniform='g')
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(fill='x', padx=14, pady=12)
        self.ok = app.button(foot, 'OK', 0, 0, 80, 28, 'primary', command=self.save)
        for b, side in ((self.ok, 'left'), (app.button(foot, 'All', 0, 0, 80, 28, command=lambda: self.every(True)), 'left'),
                        (app.button(foot, 'None', 0, 0, 80, 28, command=lambda: self.every(False)), 'left'), (app.button(foot, 'Cancel', 0, 0, 80, 28, command=self.close), 'right')):
            b.pack(side=side, padx=(0, 8) if side == 'left' else 0, ipadx=14, ipady=3)
        w.bind('<Escape>', lambda e: self.close())
        w.protocol('WM_DELETE_WINDOW', self.close)
        w.grab_set()

    def ticked(self):
        return [g for g in G.GENRES if self.vars[g].get()]

    def check(self):
        self.app.enable(self.ok, bool(self.ticked()))

    def every(self, on):
        for v in self.vars.values():
            v.set(on)
        self.check()

    def save(self):
        some = self.ticked()
        if some:
            self.app.pull_genres = [] if len(some) == len(G.GENRES) else some
            self.done()
            self.close()

    def close(self):
        self.w.destroy()
        if self.parent.winfo_exists():   # (the window under it takes the clicks again)
            self.parent.grab_set()


class PullWindow:
    """Pull new games...: what is fetched, the genres, then go or only list."""
    def __init__(self, app, title, rules, go):
        tk, T = app.tk, app.theme
        self.app, self.go = app, go
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.title('Pull new games')
        w.transient(app.root)
        w.resizable(False, False)
        w.geometry(f'+{app.panel.winfo_rootx() + 20}+{app.panel.winfo_rooty() + 110}')
        tk.Label(w, text=f'Fetch from {title} the games your collection is missing, and add them.', font=app.bold, fg=T['Text'], bg=T['Surface'], anchor='w', justify='left',
                 wraplength=490).pack(fill='x', padx=14, pady=(12, 8))
        tk.Label(w, text=rules, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left', wraplength=490).pack(fill='x', padx=14)
        self.genres = GenreLine(app, w, w)
        self.genres.f.pack(fill='x', padx=14, pady=(8, 0))
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(fill='x', padx=14, pady=12)
        self.now = app.button(foot, 'Pull now', 0, 0, 90, 28, 'primary', command=lambda: self.start(False))
        self.plan = app.button(foot, 'Only show what would be fetched', 0, 0, 90, 28, command=lambda: self.start(True))
        for b, side in ((self.now, 'left'), (self.plan, 'left'), (app.button(foot, 'Cancel', 0, 0, 90, 28, command=w.destroy), 'right')):
            b.pack(side=side, padx=(0, 8) if side == 'left' else (40, 0), ipadx=10, ipady=3)
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()

    def start(self, plan):
        self.w.destroy()
        self.go(plan)
