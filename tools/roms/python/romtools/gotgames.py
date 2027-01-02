"""What is in the folders with games you got, file by file: which game each one is and whether you have it, as far as the last look at them
told. For the window's table before games are added (addask.py), which opens this for a system."""
import json
import os
import re

from . import altnames as AN
from . import apart as AP
from . import common as C

NEW, HAVE, CHANGED = 'Not looked at yet', 'In your collection', 'Changed since the last look'
ADD = 'Not in your collection yet'
OTHER, BOTH = 'You have another version: ', 'Kept beside the one you have'


def listed():
    """{system's folder: [[file, game, what is known, bytes, folder]]}"""
    from . import cold_storage as CS
    from .clean_roms import leaf
    rows, names, when = CS._rows()
    packs, out = CS._packs(), {}
    for k in CS._opened():
        rows.pop(k, None)
    both = set().union(*AP.read()[1].values())

    def known(r):
        m = AP.OTHER.match(r.get('Reason') or '')
        if m and r.get('NoIntro') and not set(AP.titles(r['NoIntro'])) & set(AP.titles(os.path.splitext(m[1])[0])):
            return BOTH if r['NoIntro'] in both else OTHER + os.path.splitext(m[1])[0]
        why = CS._why_not(r, names)
        return HAVE if not why else ADD if why in (CS.ADD_FIRST, CS.LOST) else 'Left out: ' + re.sub(r' \(--[\w-]+\)$', '', why)
    for _, folder, _ in C.ACQUIRED_NAMES:
        for path in C.acquired_games(folder)[0]:
            k, name, where = os.path.normcase(path), os.path.basename(path), os.path.dirname(path)
            try:
                st = os.stat(path)
            except OSError:
                continue
            r, (pack, t) = rows.get(k), packs.get(k, ((), 0))
            at = when.get(k, 0) if r else t
            line = lambda game, what: [name, game, what, st.st_size, where]
            mine = out.setdefault(folder, [])
            if not r and not pack:
                mine.append(line('', NEW))
            elif st.st_mtime > at + 2:
                mine.append(line('', CHANGED))
            elif r:
                mine.append(line(r.get('NoIntro') or '', known(r)))
            else:   # (an archive with many games: a line for each)
                mine += [line(x.get('NoIntro') or re.sub(r'\.\w{1,4}$', '', leaf(x.get('Source') or '')), known(x)) for x in pack]
    return out


def write(path):
    with open(path, 'w', encoding='utf-8', errors='surrogatepass') as f:
        json.dump(listed(), f)


def sums(rows):
    """"1,390 in your collection, 12 not looked at yet" """
    n = [(sum(r[2] == what for r in rows), what[0].lower() + what[1:]) for what in (HAVE, ADD, BOTH, NEW, CHANGED)]
    n.append((sum(r[2].startswith(OTHER) for r in rows), 'left out for another version you have'))
    n.append((sum(r[2].startswith('Left out') for r in rows), 'left out by your rules, or no good'))
    return ', '.join(f'{x:,} {what}' for x, what in n if x)


class GamesWindow:
    """The files of one system."""
    COLS = (('File', 270), ('Game', 250), ('What is known', 230), ('Size', 80), ('Folder', 210))

    def __init__(self, app, parent, system, rows):
        from . import cold_storage as CS
        from . import gridlines, winfit
        tk, ttk, T = app.tk, app.ttk, app.theme
        self.app, self.rows, self.parent, self.size, self.by, self.down = app, rows, parent, CS.size, 2, False
        self.system, self.also = system, {}
        self.w = w = tk.Toplevel(parent, bg=T['Surface'])
        w.title(f'{system}: what was found')
        winfit.soon(w)
        w.transient(parent)
        wide, high = min(1090, w.winfo_screenwidth() - 40), min(560, w.winfo_screenheight() - 100)
        w.geometry(f'{wide}x{high}+{max(0, min(parent.winfo_rootx() - 120, w.winfo_screenwidth() - wide - 20))}+{max(0, parent.winfo_rooty() + 20)}')
        w.minsize(600, 260)
        tk.Label(w, text=system, font=app.look.big(12), fg=T['Gold'], bg=T['Surface'], anchor='w').pack(fill='x', padx=14, pady=(10, 0))
        files = len({(r[0], r[4]) for r in rows})
        about = f"{C.many(files, 'file')}{f' with {len(rows):,} games' if len(rows) > files else ''}: {sums(rows)}."
        tk.Label(w, text=about, font=app.font, fg=T['Text'], bg=T['Surface'], anchor='w', justify='left', wraplength=wide - 28).pack(fill='x', padx=14, pady=(2, 0))
        if any(r[2] in (NEW, CHANGED) for r in rows):
            tk.Label(w, text='What is not looked at yet is identified when you press Yes.', font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w').pack(fill='x', padx=14)
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=14, pady=(8, 12))
        b = app.button(foot, 'Close', 0, 0, 90, 30, command=self.close)
        b.pack(side='right', ipadx=16, ipady=3)
        tk.Label(foot, text='Find:', font=app.font, fg=T['Muted'], bg=T['Surface']).pack(side='left')
        self.find = tk.StringVar(w)
        self.entry = e = tk.Entry(foot, textvariable=self.find, width=28, font=app.font, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat', highlightthickness=1,
                                  highlightbackground=T['Border'], highlightcolor=T['Gold'])
        e.pack(side='left', padx=8, ipady=3)
        self.shown = tk.Label(foot, font=app.font, fg=T['Muted'], bg=T['Surface'])
        self.shown.pack(side='left')
        self.both = app.button(foot, 'Keep both', 0, 0, 100, 30, command=self.on_both)
        self.both.pack(side='right', padx=(0, 8), ipadx=10, ipady=3)
        app.hover_tip(self.both, 'You have another version of this game, by another name. Press this to keep this one as well:\nit is added with the rest when you press Yes.')
        mid = tk.Frame(w, bg=T['Surface'])
        mid.pack(fill='both', expand=True, padx=14, pady=(10, 0))
        style = ttk.Style(w)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Pick.Treeview', background=T['Input'], fieldbackground=T['Input'], foreground=T['Text'], rowheight=22, font=app.font, bordercolor=T['Border'],
                        lightcolor=T['Border'], darkcolor=T['Border'], borderwidth=0)
        style.map('Pick.Treeview', background=[('selected', T['Border'])], foreground=[('selected', T['Text'])])
        style.configure('Pick.Treeview.Heading', background=T['Surface'], foreground=T['Gold'], font=app.head, relief='flat', bordercolor=T['Border'])
        style.map('Pick.Treeview.Heading', background=[('active', T['Border'])])
        style.configure('Pick.Vertical.TScrollbar', background=T['Surface'], troughcolor=T['Back'], bordercolor=T['Border'], arrowcolor=T['Muted'])
        self.tree = tv = ttk.Treeview(mid, columns=[c for c, _ in self.COLS], show='headings', style='Pick.Treeview', selectmode='browse')
        for i, (c, x) in enumerate(self.COLS):
            side = 'center' if c == 'Size' else 'w'
            tv.heading(c, text=c, anchor=side, command=lambda i=i: self.sort(i))
            tv.column(c, width=x, minwidth=60, anchor=side, stretch=c != 'Size')
        for tag, color in (('have', 'Muted'), ('new', 'Good'), ('out', 'Gold')):
            tv.tag_configure(tag, foreground=T[color])
        bar = ttk.Scrollbar(mid, orient='vertical', command=tv.yview, style='Pick.Vertical.TScrollbar')
        tv.grid_lines = gridlines.Grid(app, tv, bar.set)
        bar.pack(side='right', fill='y')
        tv.pack(side='left', fill='both', expand=True)
        self.find.trace_add('write', lambda *_: self.fill())
        tv.bind('<<TreeviewSelect>>', lambda e: app.enable(self.both, bool(self.other())))
        app.enable(self.both, False)
        AN.RowTip(tv, lambda iid: AN.told(', '.join(self.names(self.some[tv.index(iid)])[1:])))
        if not AN.ready():
            AN.start(w, self.fill)
        w.bind('<Escape>', lambda e: self.close())
        w.protocol('WM_DELETE_WINDOW', self.close)
        self.fill()
        w.grab_set()
        e.focus_set()

    def sort(self, by):
        self.by, self.down = by, by == self.by and not self.down
        self.fill()

    def other(self):
        """The picked game and its system in the database, when it is left out for one you have by another name."""
        at = self.tree.selection()
        r = self.some[self.tree.index(at[0])] if at else None
        if not r or not r[1] or not r[2].startswith(OTHER):
            return None
        system = AP.system_with(self.system, r[1])
        return (r, system) if system else None

    def on_both(self):
        got = self.other()
        if got:
            AP.change(got[1], add=[got[0][1]])
            got[0][2] = BOTH
            self.fill()
            self.app.enable(self.both, False)

    def names(self, r):
        """[whether it gets the sign, its other names...]"""
        k = r[1] or r[0]
        if k not in self.also and AN.ready():
            self.also[k] = AN.look(self.system, k)
        return self.also.get(k) or []

    def fill(self):
        words = self.find.get().lower().split()
        key = (lambda r: r[3]) if self.by == 3 else lambda r: str(r[self.by]).lower()
        some = sorted((r for r in self.rows if all(x in ' '.join(map(str, [*r, *(self.names(r)[1:] if words else ())])).lower() for x in words)), key=lambda r: str(r[1] or r[0]).lower())
        some.sort(key=key, reverse=self.down)
        at, top = self.tree.selection(), self.tree.yview()[0]
        kept = self.some[self.tree.index(at[0])] if at else None   # (the row picked stays picked)
        self.some = some
        self.tree.delete(*self.tree.get_children())
        for r in some:
            self.tree.insert('', 'end', values=(r[0], r[1] + (AN.SIGN if r[1] and (self.names(r) or [0])[0] else ''), r[2], self.size(r[3]) if r[3] >= 1e6 else f'{max(1, r[3] >> 10)} KB', r[4]), tags=('have' if r[2] == HAVE else 'out' if r[2].startswith(('Left out', OTHER)) else 'new',))
        self.shown.configure(text=f'{len(some):,} shown' if words else '')
        self.tree.yview_moveto(0)
        i = next((i for i, r in enumerate(some) if r is kept), None) if kept else None
        if i is not None:
            self.tree.yview_moveto(top)
            self.tree.selection_set(self.tree.get_children()[i])
            self.tree.see(self.tree.get_children()[i])
        self.tree.grid_lines.soon()

    def close(self):
        self.w.destroy()
        if self.parent.winfo_exists():
            self.parent.grab_set()
            self.parent.focus_set()
