"""What Boffo Will Watcho did: what he moved and where, newest first, to put back; what he waits for, and what he left alone."""
import os

from . import common as C
from . import watcho as W


class Did:
    COLS = (('When', 120), ('What', 110), ('Name', 330), ('Where it is, or why', 380))

    def __init__(self, watcho):
        from . import gridlines, winfit
        self.watcho, self.app = watcho, watcho.app
        app, tk, ttk, T = self.app, self.app.tk, self.app.ttk, self.app.theme
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.title('What Boffo Will Watcho did')
        winfit.soon(w)
        w.transient(app.root)
        wide, high = min(1000, w.winfo_screenwidth() - 40), min(500, w.winfo_screenheight() - 100)
        w.geometry(f'{wide}x{high}+{max(0, app.root.winfo_rootx() + 30)}+{max(0, app.root.winfo_rooty() + 40)}')
        w.minsize(640, 300)
        tk.Label(w, text='What he put in its place', font=app.look.big(12), fg=T['Gold'], bg=T['Surface'], anchor='w').pack(fill='x', padx=14, pady=(10, 0))
        tk.Label(w, text='Put back moves a file to where it was downloaded (or takes the copy away, when it was copied). A game that was added stays in your collection: Rewind takes that back.', font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w',
                 justify='left', wraplength=wide - 30).pack(fill='x', padx=14, pady=(2, 0))
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=14, pady=(8, 12))
        app.button(foot, 'Close', 0, 0, 90, 28, command=w.destroy).pack(side='right', ipadx=14, ipady=3)
        self.back = app.button(foot, 'Put back', 0, 0, 100, 28, command=self.put_back)
        self.back.pack(side='right', padx=6, ipadx=10, ipady=3)
        self.say = tk.Label(foot, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w')
        self.say.pack(side='left', fill='x', expand=True)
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
        self.tree = tv = ttk.Treeview(mid, columns=[c for c, _ in self.COLS], show='headings', style='Pick.Treeview', selectmode='extended')
        for c, x in self.COLS:
            tv.heading(c, text=c, anchor='w')
            tv.column(c, width=x, minwidth=70, anchor='w', stretch=c in ('Name', 'Where it is, or why'))
        for tag, color in (('odd', 'Gold'), ('left', 'Muted')):
            tv.tag_configure(tag, foreground=T[color])
        bar = ttk.Scrollbar(mid, orient='vertical', command=tv.yview, style='Pick.Vertical.TScrollbar')
        tv.grid_lines = gridlines.Grid(app, tv, bar.set)
        bar.pack(side='right', fill='y')
        tv.pack(side='left', fill='both', expand=True)
        tv.bind('<<TreeviewSelect>>', lambda e: app.enable(self.back, bool(self.picked())))
        w.bind('<Escape>', lambda e: w.destroy())
        self.trouble = list(watcho.trouble)   # (told once: the eyes are green again after this)
        self.fill()

    def fill(self):
        tv, self.rows = self.tree, {}
        tv.delete(*tv.get_children())
        for x in self.trouble:
            name, _, why = x.partition(': ')
            tv.insert('', 'end', values=('', 'Needs you', name if why else x, why), tags=('odd',))
        for p, why in self.watcho.waiting.items():
            tv.insert('', 'end', values=('', 'Not whole yet', C.readable(os.path.basename(p)), why), tags=('left',))
        for name, why in self.watcho.left[-50:]:
            tv.insert('', 'end', values=('', 'Left alone', name, why), tags=('left',))
        for x in reversed(W.record()):
            first = x['Files'][0]
            name = x['Games'][0] if len(x.get('Games') or []) == 1 else os.path.basename(first[0])
            i = tv.insert('', 'end', values=(x.get('When', ''), 'Patch' if x.get('What') == W.PATCH else x.get('System') or 'Game', C.readable(name), C.readable(first[1])))
            self.rows[i] = x
        n = len(self.rows)
        self.say.configure(text=f"{C.many(n, 'download')} put in place." if n else 'Nothing yet.')
        self.app.enable(self.back, False)

    def picked(self):
        return [self.rows[i] for i in self.tree.selection() if i in self.rows]

    def put_back(self):
        some = self.picked()
        if not some:
            return
        watch = self.watcho.watch
        n, bad = W.put_back(some)
        if watch:   # (what comes back is not new: he would take it straight away again)
            watch.not_new([f for x in some for f, _ in x['Files']])
        self.fill()
        self.say.configure(text=f"{C.many(n, 'download')} put back." + (f' Not: {bad[0]}' + (f' (and {len(bad) - 1} more)' if len(bad) > 1 else '') if bad else ''))
