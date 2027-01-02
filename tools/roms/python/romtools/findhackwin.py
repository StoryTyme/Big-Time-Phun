"""The GUI's "Find hacks" window: the ROM hacks made for games you have, with their pages. Nothing is downloaded but the list itself."""
import os
import threading
import webbrowser

from . import common as C
from . import coverart_view as CV
from . import hackfind as H
from .listwin import ListWindow

ALL_SYSTEMS, ALL_KINDS = 'All systems', 'All kinds'
FOR = {'For games I have': (H.FITS, H.HAVE), 'Also for other versions': (H.FITS, H.HAVE, H.OTHER), 'Every hack': (H.FITS, H.HAVE, H.OTHER, H.NOT_HERE)}
HELP = ("ROM hacks, translations and improvements made for the exact version you have. Open page shows one in your browser: get the patch there, "
        "then Patch my games... makes the game. Nothing is downloaded here but this list, at most once a day.")
MOST = 1500   # rows at once: more than anyone scrolls through


def look_menu(app, w, b, some, game):
    """Under this button: the searches of other hack sites (hackfind.look_on), each opened in the browser. game: (title, system, file) for the patches that come."""
    from .patchcatch import Catcher

    def go(page):
        Catcher.of(app).start(*game)   # (before the browser: what is there now is not new)
        webbrowser.open(page)

    def turn():
        app.settings['CatchPatches'] = on.get()
        app.save_settings()
        if not on.get():
            Catcher.of(app).stop()

    T = app.theme
    m = app.tk.Menu(w, tearoff=0, font=app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'])
    for text, page in some:
        m.add_command(label=text, command=lambda page=page: go(page))
    on = m.catch = app.tk.BooleanVar(value=bool(app.settings.get('CatchPatches', True)))   # (kept with the menu)
    m.add_separator()
    m.add_checkbutton(label='Offer to take in the patches I download', variable=on, command=turn, selectcolor=T['Gold'])
    try:
        m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())
    finally:
        m.grab_release()
    return m


class FindHacks:
    TITLE = 'Find hacks for your games'

    def __init__(self, app):
        self.app, self.target, tk, ttk, T = app, app.target.get().strip(), app.tk, app.ttk, app.theme
        self.rows, self.shown, self.out, self.job, self.after, self.sort = [], {}, {}, None, None, ('', False)
        self.w = w = tk.Toplevel(app.root, bg=T['Back'])
        w.title(self.TITLE)
        w.transient(app.root)
        f = app.font
        wide = min(1120, w.winfo_screenwidth() - 20)
        w.geometry(f"{wide}x{680 if w.winfo_screenheight() >= 760 else 600}")
        w.minsize(860, 420)
        tk.Label(w, text='ROM hacks that fit your games', font=app.look.big(11), fg=T['Gold'], bg=T['Back'], anchor='w').pack(fill='x', padx=12, pady=(10, 0))
        t = tk.Label(w, text=HELP, font=f, fg=T['Muted'], bg=T['Back'], anchor='w', justify='left', wraplength=wide - 30)
        t.pack(fill='x', padx=12)
        t.bind('<Configure>', lambda e: t.configure(wraplength=max(300, e.width - 8)))

        bar = tk.Frame(w, bg=T['Back'])
        bar.pack(fill='x', padx=12, pady=(8, 4))
        self.system, self.fits, self.kind, self.search, self.other = tk.StringVar(value=ALL_SYSTEMS), tk.StringVar(value=list(FOR)[0]), tk.StringVar(value=ALL_KINDS), tk.StringVar(), tk.BooleanVar(value=False)
        tk.Label(bar, text='System', font=f, fg=T['Text'], bg=T['Back']).pack(side='left')
        for var, values, gap in ((self.system, [ALL_SYSTEMS, 'SNES', 'Nintendo 64', 'Game Boy Advance'], (6, 6)), (self.fits, list(FOR), (0, 6)), (self.kind, [ALL_KINDS] + list(H.KINDS.values()), (0, 16))):
            ListWindow.menu(self, bar, var, values, lambda *_: self.fill()).pack(side='left', padx=gap)
        tk.Label(bar, text='Search', font=f, fg=T['Text'], bg=T['Back']).pack(side='left')
        self.box = tk.Entry(bar, textvariable=self.search, font=f, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat', highlightthickness=1, highlightbackground=T['Border'],
                            highlightcolor=T['Gold'], width=26)
        self.box.pack(side='left', padx=(6, 2), ipady=3)
        app.button(bar, 'x', 0, 0, 24, 24, command=lambda: self.search.set('')).pack(side='left', padx=(0, 16))
        self.other_box = tk.Checkbutton(bar, text='Translations into other languages', variable=self.other, font=f, fg=T['Text'], bg=T['Back'], selectcolor=T['Input'], activebackground=T['Back'],
                                        activeforeground=T['Text'], bd=0, highlightthickness=0, command=self.fill)
        self.other_box.pack(side='left')

        style = ttk.Style(w)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Pick.Treeview', background=T['Input'], fieldbackground=T['Input'], foreground=T['Text'], rowheight=22, font=f, bordercolor=T['Border'], lightcolor=T['Border'],
                        darkcolor=T['Border'], borderwidth=0)
        style.map('Pick.Treeview', background=[('selected', T['Border'])], foreground=[('selected', T['Text'])])
        style.configure('Pick.Treeview.Heading', background=T['Surface'], foreground=T['Gold'], font=app.head, relief='flat', bordercolor=T['Border'])
        style.map('Pick.Treeview.Heading', background=[('active', T['Border'])])
        style.configure('Pick.Vertical.TScrollbar', background=T['Surface'], troughcolor=T['Back'], bordercolor=T['Border'], arrowcolor=T['Muted'])
        # (from the bottom up: the list gets what is left)
        foot = tk.Frame(w, bg=T['Back'])
        foot.pack(side='bottom', fill='x', padx=12, pady=(4, 10))
        credit = tk.Label(w, text=f'List: {H.CREDIT} (CC BY-SA 4.0)', font=f, fg=T['Muted'], bg=T['Back'], anchor='w', cursor='hand2')
        credit.pack(side='bottom', fill='x', padx=12)
        credit.bind('<Button-1>', lambda e: self.open(H.HOME))
        app.hover_tip(credit, 'Opens the page of that list. Thanks to everyone who keeps it.')
        self.detail = tk.Label(w, text='', font=f, fg=T['Text'], bg=T['Back'], anchor='nw', justify='left', height=3, wraplength=wide - 30)
        self.detail.pack(side='bottom', fill='x', padx=12, pady=(6, 2))
        self.detail.bind('<Configure>', lambda e: self.detail.configure(wraplength=max(300, e.width - 8)))
        mid = tk.Frame(w, bg=T['Back'])
        mid.pack(fill='both', expand=True, padx=12)
        self.cover = CV.Side(app, w, mid, 1040)
        self.cover.clear('Click a hack to see the game it is for.')
        spec = [('Title', 'Hack', 250, True), ('For', 'For', 190, True), ('System', 'System', 120, False), ('Kind', 'Kind', 90, False), ('Authors', 'By', 120, True)]
        self.heads = {s[0]: s[1] for s in spec}
        self.tree = tv = ttk.Treeview(mid, columns=tuple(self.heads), show='headings', style='Pick.Treeview', selectmode='browse')
        for c, text, width, stretch in spec:
            tv.heading(c, text=text, anchor='w', command=lambda c=c: self.sort_by(c))
            tv.column(c, width=width, stretch=stretch, anchor='w')
        sb = ttk.Scrollbar(mid, orient='vertical', command=tv.yview, style='Pick.Vertical.TScrollbar')
        from .gridlines import Grid
        self.grid = Grid(app, tv, sb.set)
        sb.pack(side='right', fill='y')
        tv.pack(side='left', fill='both', expand=True)
        tv.tag_configure('have', foreground=T['Good'])
        tv.tag_configure('not', foreground=T['Muted'])

        self.status = tk.Label(foot, text='Getting the list of hacks...', font=f, fg=T['Muted'], bg=T['Back'], anchor='w')
        for text, cmd, width, kind in (('Close', self.close, 90, ''), ('Patch my games...', self.on_add, 140, ''), ('Look on...', self.on_look, 90, ''), ('Open patch page', lambda: self.open(self.now('Patch')), 140, ''),
                                       ('Open page', lambda: self.open(self.now('Page')), 110, 'primary')):
            b = app.button(foot, text, 0, 0, width, 28, command=cmd, **({'kind': kind} if kind else {}))
            b.pack(side='right', padx=(6, 0), ipady=3, ipadx=6)
            if text == 'Open page':
                self.btn_page = b
                app.hover_tip(b, 'The page of this hack, in your browser. A double click in the list does the same.')
            elif text == 'Open patch page':
                self.btn_patch = b
                app.hover_tip(b, 'Where RetroAchievements keeps the patch of this hack, in your browser.\nNot every hack is there: then its own page has it.')
            elif text == 'Look on...':
                self.btn_look = b
                app.hover_tip(b, 'Searches other hack sites for the game you picked, in your browser: romhacking.net, and SMW Central for Mario games.\n'
                                 'For any other game, of any system, type its name in Search first.')
            elif text == 'Patch my games...':
                self.btn_add = b
                app.hover_tip(b, 'When you have a patch: makes the patched game from your own copy, and adds it to your collection.')
        self.status.pack(side='left', fill='x', expand=True)
        app.look.talks(self.status)
        tv.bind('<<TreeviewSelect>>', lambda e: self.picked())
        tv.bind('<Double-1>', lambda e: tv.identify_row(e.y) and self.open(self.now('Page')))
        tv.bind('<Return>', lambda e: self.open(self.now('Page')))
        self.search.trace_add('write', lambda *_: self.soon())
        from . import altnames as AN
        AN.RowTip(tv, lambda iid: AN.note(self.shown[iid]['System'], self.shown[iid]['For']))
        AN.start()
        w.bind('<Escape>', lambda e: self.close())
        w.protocol('WM_DELETE_WINDOW', self.close)
        self.picked()
        threading.Thread(target=self.load, daemon=True).start()
        self.wait()
        self.box.focus_set()

    # ------------------------------------------------------------------ the list
    def load(self):
        """Beside the window: the list may have to come from the internet, and the games be looked at for the first time."""
        try:
            self.out['said'] = H.refresh()
            self.out['rows'] = H.rows(self.target, tell=lambda s: self.out.update(now=f'Looking which hacks fit your {s} games...'))
        except H.NoList as e:
            self.out['error'] = str(e)
        except Exception as e:   # (a list in an unexpected form must not leave the window waiting)
            self.out['error'] = f'The list could not be read: {e}'

    def wait(self):
        if not self.w.winfo_exists():
            return
        if 'error' in self.out:
            return self.status.configure(text=self.out['error'], fg=self.app.theme['Gold'])
        if 'rows' not in self.out:
            if 'now' in self.out:
                self.status.configure(text=self.out['now'])
            self.job = self.w.after(60, self.wait)
            return
        self.job = None
        self.rows, _ = self.out['rows']
        for r in self.rows:
            r['Words'] = H.words_of(r)
        self.fill()

    def soon(self):
        if self.after:
            self.w.after_cancel(self.after)
        self.after = self.w.after(150, self.fill)

    def sort_by(self, c):
        self.sort = (c, self.sort[0] == c and not self.sort[1])
        for k, v in self.heads.items():
            self.tree.heading(k, text=v + ((' \u25bc' if self.sort[1] else ' \u25b2') if k == c else ''))
        self.fill()

    def fill(self):
        self.after = None
        if 'rows' not in self.out:
            return   # (still getting it: wait fills it)
        want, system, kind, words = FOR[self.fits.get()], self.system.get(), self.kind.get(), self.search.get().lower().split()
        got = [r for r in self.rows if r['Fits'] in want and system in (ALL_SYSTEMS, r['System']) and kind in (ALL_KINDS, r['Kind']) and (self.other.get() or H.in_english(r)) and all(x in r['Words'] for x in words)]
        if self.sort[0]:
            got.sort(key=lambda r: (C.system_rank(r['System']) if self.sort[0] == 'System' else r[self.sort[0]].upper(), r['Title'].upper()), reverse=self.sort[1])
        tv, was = self.tree, (self.now() or {}).get('Id')
        tv.delete(*tv.get_children())
        self.shown = {str(i): r for i, r in enumerate(got[:MOST])}
        for i, r in self.shown.items():
            tv.insert('', 'end', iid=i, values=(H.called(r), r['For'], r['System'], r['Kind'], r['Authors']), tags=('have',) if r['Fits'] == H.HAVE else () if r['Fits'] == H.FITS else ('not',))
        again = next((i for i, r in self.shown.items() if r['Id'] == was), None) if was else None
        if again:
            tv.focus(again)
            tv.selection_set(again)
            tv.see(again)
        T, many = self.app.theme, C.many(len(got), 'hack')
        text = f"{many}, the first {MOST:,} shown: search for more" if len(got) > MOST else many if got else 'Nothing found.' if self.rows else 'No hacks for the systems in your collection.'
        said = self.out.get('said')
        self.status.configure(text=f'{text}   {said}' if said else text, fg=T['Gold' if said else 'Muted'])
        self.picked()

    # ------------------------------------------------------------------ one of them
    def now(self, key=None):
        got = self.tree.selection()
        r = self.shown.get(got[0]) if got else None
        return r if key is None else (r or {}).get(key, '')

    def picked(self):
        r = self.now()
        self.app.enable(self.btn_page, bool(r and r['Page']))
        self.app.enable(self.btn_patch, bool(r and r['Patch']))
        self.app.enable(self.btn_look, bool(self.look()))
        if not r:
            self.detail.configure(text='')
            return self.cover.clear('Click a hack to see the game it is for.')
        first = 'You have this hack in your collection.' if r['Fits'] == H.HAVE else f"Fits your game {C.readable(os.path.splitext(os.path.basename(r['Base']))[0])}." if r['Fits'] == H.FITS else ''
        lines = ([first] if first else []) + H.about(r)
        self.detail.configure(text='\n'.join([lines[0], '   '.join(lines[1:])]) if first else '   '.join(lines))
        file = r['Base'] or r['File']
        self.cover.show(lambda: CV.find(self.target, r['System'], file) if file else '', r['For'] or r['Title'], r['Id'])

    def open(self, page):
        if page:
            if page != H.HOME:
                from .patchcatch import Catcher
                Catcher.of(self.app).start(*self.game())
            webbrowser.open(page)   # (only http and https get this far: hackfind._page)

    def game(self):
        """(title, system, its file) of the game of the hack that is picked, for the patches you download."""
        r = self.now()
        if not r:
            return H.look_for(self.search.get()), '', ''
        return r['For'] or r['Title'], r['System'], os.path.join(self.target, r['System'], *r['Base'].split('/')) if r['Base'] else ''

    def look(self):
        """The searches for the game of the hack that is picked, or else for what was typed in Search."""
        return H.look_on(self.now('For') or self.now('Title') or self.search.get())

    def on_look(self):
        self.last_menu = look_menu(self.app, self.w, self.btn_look, self.look(), self.game())

    def on_add(self):
        self.app.on_add_hacks(self.btn_add)

    def close(self):
        for j in (self.job, self.after):
            if j:
                self.w.after_cancel(j)
        self.w.destroy()
