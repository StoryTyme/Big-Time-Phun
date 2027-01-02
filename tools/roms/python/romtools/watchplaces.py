"""The folders Boffo Will Watcho watches: your Downloads folder and others, and for each whether the games are moved out of it or copied."""
import os

from . import common as C
from . import gridlines, winfit

MOVE, COPY = 'Moves the games out', 'Copies them, leaves the originals'


class Places:
    COLS = (('Folder', 400), ('What he does', 240), ('Last found something', 170))

    def __init__(self, watcho):
        self.watcho, self.app = watcho, watcho.app
        app, tk, ttk, T = self.app, self.app.tk, self.app.ttk, self.app.theme
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.title('Folders he watches')
        winfit.soon(w)
        w.transient(app.root)
        wide, high = min(880, w.winfo_screenwidth() - 40), min(400, w.winfo_screenheight() - 100)
        w.geometry(f'{wide}x{high}+{max(0, app.root.winfo_rootx() + 30)}+{max(0, app.root.winfo_rooty() + 60)}')
        w.minsize(640, 300)
        tk.Label(w, text='Folders Boffo Will Watcho watches', font=app.look.big(12), fg=T['Gold'], bg=T['Surface'], anchor='w').pack(fill='x', padx=14, pady=(10, 0))
        tk.Label(w, text='New files in these folders, and new folders in them once nothing in them changes for a minute. What was there before stays as it is, and so does a folder '
                         'with a program in it.\nLet him copy where another program still needs the files.', font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left',
                 wraplength=wide - 30).pack(fill='x', padx=14, pady=(2, 0))
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=14, pady=(6, 12))
        self.add_b = app.button(foot, 'Add folder...', 0, 0, 110, 28, command=self.add)
        self.how_b = app.button(foot, 'Copy instead', 0, 0, 120, 28, command=self.turn)
        self.off_b = app.button(foot, 'Remove', 0, 0, 90, 28, command=self.remove)
        for b in (self.add_b, self.how_b, self.off_b):
            b.pack(side='left', padx=(0, 6), ipadx=10, ipady=3)
        app.hover_tip(self.off_b, 'He no longer watches this folder. Nothing in it changes.')
        app.button(foot, 'Close', 0, 0, 90, 28, command=w.destroy).pack(side='right', ipadx=14, ipady=3)
        self.say = tk.Label(w, font=app.font, fg=T['Gold'], bg=T['Surface'], anchor='w', justify='left', wraplength=wide - 30)
        self.say.pack(side='bottom', fill='x', padx=14, pady=(6, 0))
        mid = tk.Frame(w, bg=T['Surface'])
        mid.pack(fill='both', expand=True, padx=14, pady=(8, 0))
        style = ttk.Style(w)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Pick.Treeview', background=T['Input'], fieldbackground=T['Input'], foreground=T['Text'], rowheight=22, font=app.font, bordercolor=T['Border'], lightcolor=T['Border'], darkcolor=T['Border'],
                        borderwidth=0)
        style.map('Pick.Treeview', background=[('selected', T['Border'])], foreground=[('selected', T['Text'])])
        style.configure('Pick.Treeview.Heading', background=T['Surface'], foreground=T['Gold'], font=app.head, relief='flat', bordercolor=T['Border'])
        style.map('Pick.Treeview.Heading', background=[('active', T['Border'])])
        style.configure('Pick.Vertical.TScrollbar', background=T['Surface'], troughcolor=T['Back'], bordercolor=T['Border'], arrowcolor=T['Muted'])
        self.tree = tv = ttk.Treeview(mid, columns=[c for c, _ in self.COLS], show='headings', style='Pick.Treeview', selectmode='browse')
        for c, x in self.COLS:
            tv.heading(c, text=c, anchor='w')
            tv.column(c, width=x, minwidth=90, anchor='w', stretch=c == 'Folder')
        tv.tag_configure('gone', foreground=T['Gold'])
        bar = ttk.Scrollbar(mid, orient='vertical', command=tv.yview, style='Pick.Vertical.TScrollbar')
        tv.grid_lines = gridlines.Grid(app, tv, bar.set)
        bar.pack(side='right', fill='y')
        tv.pack(side='left', fill='both', expand=True)
        tv.bind('<<TreeviewSelect>>', lambda e: self.picked())
        tv.bind('<Double-1>', lambda e: self.turn() if tv.identify_row(e.y) else None)
        w.bind('<Escape>', lambda e: w.destroy())
        self.fill()

    def fill(self, pick=0):
        self.rows = self.watcho.places()
        tv = self.tree
        tv.delete(*tv.get_children())
        for i, x in enumerate(self.rows):
            there = os.path.isdir(x['Path'])
            found = self.watcho.seen.get(os.path.normcase(x['Path']), {}).get('Found', 'Nothing yet')
            tv.insert('', 'end', iid=str(i), values=(C.readable(x['Path']), COPY if x['Copy'] else MOVE, found if there else 'This folder is not there now'), tags=() if there else ('gone',))
        if self.rows:
            tv.selection_set(str(min(pick, len(self.rows) - 1)))
        self.picked()

    def at(self):
        return int(self.tree.selection()[0]) if self.tree.selection() else -1

    def picked(self):
        i = self.at()
        self.app.enable(self.how_b, i >= 0)
        self.app.enable(self.off_b, i >= 0 and len(self.rows) > 1)
        if i >= 0:
            self.how_b.configure(text='Move instead' if self.rows[i]['Copy'] else 'Copy instead')

    def keep(self, pick):
        self.watcho.keep_setting('WatchoFolders', self.rows)
        self.watcho.again()
        self.fill(pick)

    def why_not(self, d):
        """Why he can't watch this folder, or ''."""
        if C.is_drive_root(d):
            return 'Choose a folder, not a whole drive.'
        if any(C.same_path(d, x['Path']) for x in self.rows):
            return 'He watches that folder already.'
        mine = next((x for x in self.watcho.not_his() if C.under(d, x)), '')
        if mine:
            return f'That folder is part of {C.readable(mine)}, where your own games, patches or settings are. Choose one where downloads arrive.'
        return ''

    def add(self, d=None):
        d = d or self.app.pick_folder('A folder where downloads arrive', self.rows[0]['Path'] if self.rows else '')
        if not d:
            return
        d = os.path.normpath(d)
        why = self.why_not(d)
        self.say.configure(text=why)
        if not why:
            self.rows.append(dict(Path=d, Copy=False))
            self.keep(len(self.rows) - 1)

    def turn(self):
        i = self.at()
        if i >= 0:
            self.rows[i]['Copy'] = not self.rows[i]['Copy']
            self.say.configure(text='')
            self.keep(i)

    def remove(self):
        i = self.at()
        if i >= 0 and len(self.rows) > 1:
            del self.rows[i]
            self.say.configure(text='')
            self.keep(max(0, i - 1))
