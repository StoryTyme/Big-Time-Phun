"""The GUI's ROM hacks window: the hacks a scan found (add-hacks --plan), to tick, retitle, give a base, and add."""

import os

from . import common as C
from .hacks import PLAN_COLUMNS, found

HELP = ("Each patch and the game it was made for (its base). A ticked hack is patched onto a copy of its base (your files are "
        "never changed) and put in that system's folder, named after the hack. Double-click a title or version to change it. "
        "A hack that needs a game you don't have, or an IPS patch whose base is unknown, can be given one: select it and press "
        "Choose base ROM (for a disc game, its zip in your collection). Most patches are checked against their base; the status "
        "says when one can't be (IPS, bsdiff, and some xdelta and PPF patches), so check those games play. Disc games are patched "
        "when added, into a new zip beside the base. An SNES hack with MSU-1 audio beside its patch goes in its own folder with "
        "its .msu and .pcm files.")


def tickable(r):
    """A hack with a base and a format this tool applies; another copy of the same hack, or one already added, starts unticked."""
    st = r.get('Status', '')
    return bool(r.get('Base')) and not st.startswith(('not supported', 'not used: another copy', 'not used: the patch'))


class HackWindow:
    def __init__(self, app, plan_file):
        self.app, self.plan_file = app, plan_file
        tk, ttk, T = app.tk, app.ttk, app.theme
        self.rows = [dict(r) for r in C.read_csv(plan_file)] if os.path.exists(plan_file) else []
        if not self.rows:
            app.message('No patches found there: ROM hacks come as .ips, .bps, .ups, .xdelta, .ppf, .aps, .rup or .bdf files, often inside a .zip or .7z.', 'ROM hacks')
            return
        # (what can be added comes first: a whole folder of patches is long)
        self.rows.sort(key=lambda r: 0 if r.get('Use') == '1' else 1 if r.get('Status', '').startswith(('ready', 'choose its base')) else 2 if r.get('Status', '').startswith('needs ') else
                       3 if r.get('Status', '').startswith('already') else 4)
        self.added = False
        self.w = w = tk.Toplevel(app.root, bg=T['Back'])
        w.title('ROM hacks: choose what to add')
        w.transient(app.root)
        w.geometry('1000x560')
        w.minsize(760, 380)
        f = app.font
        tk.Label(w, text='Tick the hacks you want added to your collection', font=app.look.big(11), fg=T['Gold'], bg=T['Back'],
                 anchor='w').pack(fill='x', padx=12, pady=(10, 0))
        self.sum = tk.Label(w, text=found(self.rows), font=f, fg=T['Text'], bg=T['Back'], anchor='w')
        self.sum.pack(fill='x', padx=12, pady=(2, 2))
        tk.Label(w, text=HELP, font=f, fg=T['Muted'], bg=T['Back'], anchor='w', justify='left', wraplength=970).pack(fill='x', padx=12)

        style = ttk.Style(w)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Pick.Treeview', background=T['Input'], fieldbackground=T['Input'], foreground=T['Text'], rowheight=22,
                        font=f, bordercolor=T['Border'], borderwidth=0)
        style.map('Pick.Treeview', background=[('selected', T['Border'])], foreground=[('selected', T['Text'])])
        style.configure('Pick.Treeview.Heading', background=T['Surface'], foreground=T['Gold'], font=app.head, relief='flat', bordercolor=T['Border'])
        style.map('Pick.Treeview.Heading', background=[('active', T['Border'])])
        style.configure('Pick.Vertical.TScrollbar', background=T['Surface'], troughcolor=T['Back'], bordercolor=T['Border'], arrowcolor=T['Muted'])

        mid = tk.Frame(w, bg=T['Back'])
        mid.pack(fill='both', expand=True, padx=12, pady=(8, 0))
        from .listwin import ListWindow
        self.img_on, self.img_off = ListWindow.box(self, True), ListWindow.box(self, False)
        spec = [('title', 'Title', 230, True), ('version', 'Version', 70, False), ('system', 'System', 60, False),
                ('base', 'Base', 240, True), ('status', 'Status', 330, True)]
        self.tree = tv = ttk.Treeview(mid, columns=tuple(s[0] for s in spec), show='tree headings', style='Pick.Treeview', selectmode='browse')
        tv.column('#0', width=36, minwidth=36, stretch=False)
        for c, text, width, stretch in spec:
            tv.heading(c, text=text, anchor='w')
            tv.column(c, width=width, stretch=stretch, anchor='w')
        sb = ttk.Scrollbar(mid, orient='vertical', command=tv.yview, style='Pick.Vertical.TScrollbar')
        from .gridlines import Grid
        self.grid = Grid(app, tv, sb.set)
        tv.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        tv.tag_configure('on', foreground=T['Good'])
        tv.tag_configure('locked', foreground=T['Muted'])

        # the selected hack in full (the table cuts long statuses short)
        self.detail = tk.Label(w, text='', font=f, fg=T['Text'], bg=T['Back'], anchor='w', justify='left', wraplength=970, height=2)
        self.detail.pack(fill='x', padx=12, pady=(6, 0))
        self.detail.bind('<Configure>', lambda e: self.detail.configure(wraplength=max(300, e.width - 8)))
        opts = tk.Frame(w, bg=T['Back'])
        opts.pack(fill='x', padx=12, pady=(4, 0))
        self.zip_it = tk.BooleanVar(value=True)
        self.replace = tk.BooleanVar(value=False)
        for text, var in (('Zip the patched games', self.zip_it), ('Make a hack again when it is already in the collection', self.replace)):
            tk.Checkbutton(opts, text=text, variable=var, font=f, fg=T['Text'], bg=T['Back'], selectcolor=T['Input'], activebackground=T['Back'],
                           activeforeground=T['Text'], command=self.update_status).pack(side='left', padx=(0, 16))

        foot = tk.Frame(w, bg=T['Back'])
        foot.pack(fill='x', padx=12, pady=10)
        for text, cmd in (('Choose base ROM...', self.on_base), ('Edit title...', lambda: self.on_edit('Title')),
                          ('Edit version...', lambda: self.on_edit('Version'))):
            app.button(foot, text, 0, 0, 130, 28, command=cmd).pack(side='left', padx=(0, 6), ipady=3, ipadx=6)
        self.status = tk.Label(foot, text='', font=f, fg=T['Muted'], bg=T['Back'], anchor='w')
        self.status.pack(side='left', fill='x', expand=True, padx=(8, 0))
        app.look.talks(self.status)
        app.button(foot, 'Close', 0, 0, 100, 28, command=self.close).pack(side='right', padx=(6, 0), ipady=3)
        self.btn_add = app.button(foot, 'Add ticked', 0, 0, 110, 28, kind='primary', command=self.on_add)
        self.btn_add.pack(side='right', padx=(6, 0), ipady=3)

        tv.bind('<Button-1>', self.on_click)
        tv.bind('<Double-1>', self.on_double)
        tv.bind('<<TreeviewSelect>>', lambda e: self.show_detail())
        tv.bind('<space>', lambda e: (self.toggle(tv.focus()), 'break')[1])
        w.bind('<Escape>', lambda e: self.close())
        w.protocol('WM_DELETE_WINDOW', self.close)
        self.fill()
        w.grab_set()

    # ------------------------------------------------------------------ rows
    def fill(self):
        tv = self.tree
        sel = tv.focus()
        tv.delete(*tv.get_children())
        for i, r in enumerate(self.rows):
            on = r.get('Use') == '1' and tickable(r)
            tv.insert('', 'end', iid=str(i), image=self.img_on if on else self.img_off,
                      values=(r.get('Title', ''), r.get('Version', ''), r.get('System', ''), r.get('BaseName', ''), r.get('Status', '')),
                      tags=('on',) if on else (() if tickable(r) else ('locked',)))
        if sel and tv.exists(sel):
            tv.focus(sel)
            tv.selection_set(sel)
        self.sum.configure(text=found(self.rows))
        self.update_status()
        self.show_detail()

    def show_detail(self):
        iid = self.tree.focus()
        if not iid:
            self.detail.configure(text='Select a hack to see its patch and status in full.', fg=self.app.theme['Muted'])
            return
        r = self.rows[int(iid)]
        self.detail.configure(text=f"{r.get('Patch', '')}\n{r.get('Status', '')}", fg=self.app.theme['Text'])

    def update_status(self):
        on = sum(1 for r in self.rows if r.get('Use') == '1' and tickable(r))
        self.status.configure(text=f'{on} of {len(self.rows)} ticked')
        self.app.enable(self.btn_add, on > 0)

    def current(self):
        iid = self.tree.focus()
        if not iid:
            self.app.message('Select a hack in the list first.', 'ROM hacks')
            return None
        return self.rows[int(iid)]

    def toggle(self, iid):
        if not iid:
            return
        r = self.rows[int(iid)]
        if not tickable(r):
            self.status.configure(text="That one can't be added: " + (r.get('Status') or 'it has no base') +
                                  ('' if r.get('Status', '').startswith('not supported') else ' (Choose base ROM gives it one)'))
            return
        r['Use'] = '0' if r.get('Use') == '1' else '1'
        again = r['Use'] == '1' and r.get('Status', '').startswith('already') and not self.replace.get()
        if again:   # (else it would be skipped: it is there)
            self.replace.set(True)
        self.fill()
        if again:
            self.status.configure(text=self.status.cget('text') + ' (that one is made again)')

    def on_click(self, e):
        tv = self.tree
        iid = tv.identify_row(e.y)
        if iid and tv.identify_column(e.x) == '#0':
            tv.focus(iid)
            tv.selection_set(iid)
            self.toggle(iid)
            return 'break'
        return None

    def on_double(self, e):
        tv = self.tree
        iid = tv.identify_row(e.y)
        col = tv.identify_column(e.x)
        if iid and col in ('#1', '#2'):
            tv.focus(iid)
            tv.selection_set(iid)
            self.on_edit('Title' if col == '#1' else 'Version')
        return 'break'

    def on_edit(self, field):
        r = self.current()
        if r is None:
            return
        prompt = ("The hack's title: its file is named \"<title> (v<version>) (Hack)\"." if field == 'Title' else
                  "The hack's version, such as 1.2 (leave it empty for none).")
        v = self.app.ask_text(f'Hack {field.lower()}', prompt, r.get(field, ''), allow_empty=field == 'Version')
        if v is None:
            return
        v = v.strip()
        if field == 'Version':
            v = v[1:] if v[:1] in 'vV' and v[1:2].isdigit() else v
        r[field] = v
        self.fill()

    def on_base(self):
        from . import pickwin as filedialog
        r = self.current()
        if r is None:
            return
        if r.get('Status', '').startswith('not supported'):
            self.app.message(f"{r.get('Patch', 'This patch')}: {r['Status']}. A base won't help: this tool can't apply that kind of patch.", 'ROM hacks')
            return
        start = os.path.dirname(r['Base'].split('|')[0]) if r.get('Base') else self.app.target.get().strip()
        f = filedialog.askopenfilename(title=f"The game {r.get('Title') or 'this hack'} was made for", parent=self.w,
                                       initialdir=start if start and os.path.isdir(start) else None,
                                       filetypes=[('Games (ROMs or zips)', '*.*')])
        if not f:
            return
        f = os.path.normpath(f)
        r.update(Base=f, BaseName=os.path.splitext(os.path.basename(f))[0], Form='', Use='1',
                 Status='base you chose: ' + ('checked against the patch when added' if r.get('Format') in ('UPS', 'BPS', 'RUP', 'APS', 'APS-N64') else
                                              f"{r.get('Format') or 'IPS'} patches hold no checksums, so check the game plays"
                                              if r.get('Format') in ('IPS', 'IPS32', 'bsdiff', '') else
                                              'checked against the patch when added, if the patch holds a checksum'))
        self.fill()

    # ------------------------------------------------------------------ done
    def on_add(self):
        out = os.path.join(os.path.dirname(self.plan_file), 'hacks-apply.csv')
        for i, r in enumerate(self.rows):
            if not tickable(r):
                r['Use'] = '0'
            r.setdefault('Id', str(i + 1))
        C.write_csv(out, self.rows, PLAN_COLUMNS)
        opts = ([] if self.zip_it.get() else ['--no-zip']) + (['--replace'] if self.replace.get() else [])
        self.added = True
        self.close()
        self.app.start_hacks(['--apply-plan', out] + opts, 'Patch my games')

    def close(self):
        try:
            self.w.grab_release()
        except Exception:
            pass
        self.w.destroy()
