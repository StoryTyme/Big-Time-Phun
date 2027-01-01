"""The Rewind window (Collection tab, Rewind...): the runs that changed the collection, and taking them back. The work itself is
done by romtools rewind (rewind.py), in a run of its own like any other. Also the red ?! box: what Rewind could not put back."""
import argparse
import os
import time

from . import common as C
from . import rewind as RW
from . import winfit

TITLE = 'Rewind'
HOW = 'Pick a run to go back to before it. The runs after it are taken back too, newest first.'


def rows(root):
    """What the list shows, newest first: a run each, the parts of one pull together."""
    out = []
    for p in RW.points(root):
        if out and p.get('Group') and out[-1]['Points'][-1].get('Group') == p['Group'] and out[-1]['State'] == p['State']:
            out[-1]['Points'].append(p)
        else:
            out.append({'Id': p['Id'], 'State': p['State'], 'Points': [p]})
    for r in out:
        ps = r['Points']
        whole = {'New': [x for p in ps for x in p['New']], 'Gone': [x for p in ps for x in p['Gone']]}
        r.update(Title=ps[0]['Title'], When=ps[0]['Started'], Held=sum(RW.held(p) for p in ps), Lost=[g for p in ps for g in RW.lost(p)], Busy=RW.going_on(ps[-1]),
                 What='running now' if RW.going_on(ps[-1]) else 'stopped partway' if r['State'] == RW.OPEN else 'its rewind was cut short' if r['State'] == RW.TURNING
                 else ('rewound: ' if r['State'] == RW.UNDONE else '') + RW.summary(whole), Whole=whole)
    return out[::-1]


class RewindWindow:
    def __init__(self, app):
        self.app, self.T = app, app.theme
        self.root = os.path.abspath(app.target.get().strip())
        tk, ttk, T = app.tk, app.ttk, self.T
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.title(TITLE)
        winfit.soon(w)
        w.transient(app.root)
        w.geometry(f'680x456+{max(0, app.panel.winfo_rootx() - 60)}+{app.panel.winfo_rooty() + 60}')
        tk.Label(w, text='\u23ea Rewind' if C.IS_WINDOWS else 'Rewind', font=app.look.big(13), fg=T['Gold'], bg=T['Surface'], anchor='w').place(x=16, y=10, width=200)
        app.label(w, HOW, 16, 38, 648)
        style = ttk.Style(w)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Rewind.Treeview', background=T['Input'], fieldbackground=T['Input'], foreground=T['Text'], rowheight=22, font=app.font,
                        bordercolor=T['Border'], borderwidth=0)
        style.map('Rewind.Treeview', background=[('selected', T['Border'])], foreground=[('selected', T['Text'])])
        style.configure('Rewind.Treeview.Heading', background=T['Surface'], foreground=T['Gold'], font=app.head, relief='flat', bordercolor=T['Border'])
        style.map('Rewind.Treeview.Heading', background=[('active', T['Border'])])
        box = tk.Frame(w, bg=T['Input'], highlightthickness=1, highlightbackground=T['Border'])
        box.place(x=16, y=64, width=648, height=250)
        self.tree = ttk.Treeview(box, columns=('when', 'what', 'did', 'kept'), show='headings', style='Rewind.Treeview', selectmode='browse')
        for c, t, wide, a in (('when', 'When', 116, 'w'), ('what', 'Run', 208, 'w'), ('did', 'What it did', 222, 'w'), ('kept', 'Kept aside', 80, 'center')):
            self.tree.heading(c, text=t, anchor=a)
            self.tree.column(c, width=wide, minwidth=60, anchor=a)
        bar = ttk.Scrollbar(box, orient='vertical', command=self.tree.yview)
        from .gridlines import Grid
        self.grid = Grid(app, self.tree, bar.set)
        bar.pack(side='right', fill='y')
        self.tree.pack(side='left', fill='both', expand=True)
        self.tree.tag_configure('off', foreground=T['Muted'])
        self.tree.tag_configure('lost', foreground=T['Danger'])
        self.tree.bind('<<TreeviewSelect>>', lambda e: self.picked())
        self.note = app.label(w, '', 46, 324, 510)
        self.odd = odd_box(app, w, 16, 323, self.why)
        self.odd.place_forget()
        self.files = app.button(w, 'Files...', 576, 323, 88, 24, command=self.show_files)
        app.label(w, 'Keep up to', 16, 357, 66)
        self.space = app.entry(w, RW.read_space(), 84, 355, 70)
        app.button(w, 'Set', 160, 355, 50, 24, command=self.set_space)
        self.room = app.label(w, '', 220, 357, 444)
        self.go = app.button(w, 'Rewind to before this', 16, 408, 170, 30, 'primary', command=self.rewind)
        self.redo = app.button(w, 'Redo', 192, 408, 80, 30, command=self.put_back)
        self.clear = app.button(w, '', 356, 408, 214, 30, 'danger', command=self.clear_all)
        app.button(w, 'Close', 576, 408, 88, 30, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        self.show()
        w.grab_set()

    def show(self):
        self.rows = rows(self.root)
        self.used = RW._used(RW.home(self.root)) if os.path.isdir(RW.home(self.root)) else 0
        t = self.tree
        t.delete(*t.get_children())
        for i, r in enumerate(self.rows):
            when = time.localtime(r['When'])
            t.insert('', 'end', iid=str(i), values=(time.strftime('%d %b %H:%M' if when[0] == time.localtime()[0] else '%d %b %Y', when), r['Title'],
                                                    ('?!  ' if r['Lost'] else '') + r['What'], RW.size_text(r['Held']) if r['Held'] else ''),
                     tags=('off',) if r['State'] == RW.UNDONE or r['Busy'] else ('lost',) if r['Lost'] else ())
        first = next((i for i, r in enumerate(self.rows) if self.can(r)), None)
        if first is not None:
            t.selection_set(str(first))
        top = RW.limit(self.root, self.used)
        self.room.configure(text=f"(such as 10% of the free space, or 50 GB). In use now: {RW.size_text(self.used)} of {RW.size_text(top)}.")
        self.clear.configure(text=f'Clear rewind data ({RW.size_text(self.used)})' if self.used else 'Clear rewind data')
        self.app.enable(self.clear, bool(self.used))
        self.app.enable(self.redo, any(r['State'] == RW.UNDONE for r in self.rows))
        self.picked()

    @staticmethod
    def can(r):
        return r['State'] != RW.UNDONE and not r['Busy']

    def row(self):
        s = self.tree.selection()
        return self.rows[int(s[0])] if s else None

    def back(self):
        """The runs that go when the picked one does: itself and those after it."""
        r = self.row()
        return [x for x in self.rows[:self.rows.index(r) + 1] if x['State'] != RW.UNDONE] if r else []

    def picked(self):
        r, n = self.row(), 0
        self.odd.place_forget()
        if not self.rows:
            text = 'No run has changed this collection yet. From now on, each one that does is listed here.'
        elif not r:
            text = ''
        elif r['State'] == RW.UNDONE:
            text = 'Rewound. Redo puts it back, until the next run.'
        elif r['Busy']:
            text = 'Still running: it can be rewound when it has ended, or when you stop it.'
        else:
            n = len(self.back())
            lost = sum(len(x['Lost']) for x in self.back())
            text = f'Rewinding takes back {"this run" if n == 1 else f"these {n} runs"}.' + (f" {lost:,} deleted {'file was' if lost == 1 else 'files were'} not kept." if lost else '')
            if lost:
                self.odd.place(x=16, y=323, width=24, height=20)
        self.note.place(x=46 if self.odd.place_info() else 16)   # (beside the warning sign, when there is one)
        self.note.configure(text=text)
        self.app.enable(self.go, bool(n))
        self.app.enable(self.files, bool(r) and bool(r['Whole']['New'] or r['Whole']['Gone']))

    def set_space(self):
        try:
            self.space.set(RW.save_space(self.space.get()))
        except argparse.ArgumentTypeError as e:
            self.app.message(f'Please {e}.', TITLE)
            self.space.set(RW.read_space())
        except OSError as e:
            self.app.message(f'Could not save it: {e}', TITLE)
        self.show()

    def ask(self, text, title):
        from . import askwin as messagebox
        return messagebox.askyesno(title, text, parent=self.w, default='no', icon='warning')

    def start(self, args, what):
        self.w.destroy()
        self.app.start(['rewind', '--force', '--target', self.root] + args, what)

    def rewind(self):
        r, lst = self.row(), self.back()
        if not r or not lst or self.app.busy:
            return
        names = '\n'.join(f"  {x['Title']}: {x['What']}" for x in lst[:12]) + (f'\n  ... and {len(lst) - 12} more' if len(lst) > 12 else '')
        lost = sum(len(x['Lost']) for x in lst)
        if self.ask(f'Take back {"this run" if len(lst) == 1 else f"these {len(lst)} runs"}?\n\n{names}\n\nGames they added leave the collection, and games they deleted or replaced come back, '
                    'with the reports and lists as they were. Files you changed since are left alone.'
                    + (f"\n\n{lost:,} deleted {'file was' if lost == 1 else 'files were'} not kept, and can't come back." if lost else '')
                    + '\n\nRedo puts it all back, until the next run.', 'Rewind'):
            self.start(['--to', r['Id']], 'Rewind')

    def put_back(self):
        if not self.app.busy:
            self.start(['--redo'], 'Redo')

    def clear_all(self):
        n = sum(1 for r in self.rows)
        if not self.app.busy and self.ask(f'Delete the {RW.size_text(self.used)} kept for Rewind?\n\nYour collection stays as it is, but the {"run" if n == 1 else f"{n} runs"} listed here '
                                          "can't be taken back any more.", 'Clear rewind data'):
            self.start(['--clear'], 'Clear rewind data')

    def why(self):
        lost = [g for r in self.back() for g in r['Lost']]
        note(self.app, self.w, 'What Rewind can\'t put back',
             f"{len(lost):,} {'file' if len(lost) == 1 else 'files'} ({RW.size_text(sum(g[1] for g in lost))}) didn't fit in the space Rewind may use, so the run really deleted "
             f"{'it' if len(lost) == 1 else 'them'}. Everything else comes back.\n\nTo keep more next time, raise "
             '"Keep up to" in this window. A build from your own sets can also make these games again.\n\n' + '\n'.join(sorted(g[0] for g in lost)))

    def show_files(self):
        r = self.row()
        new, gone = r['Whole']['New'], r['Whole']['Gone']
        ren = {g[3][1:]: g[0] for g in gone if g[3].startswith('>')}
        part = lambda t, lst: [f'{t} ({len(lst):,})'] + ['  ' + x for x in sorted(lst, key=str.upper)] + [''] if lst else []
        both = {x[0] for x in new} & {g[0] for g in gone}
        off = r['State'] == RW.UNDONE   # (its record is turned round)
        a, b = [x[0] for x in new if x[0] not in both and x[0] not in ren], [g[0] for g in gone if g[0] not in both and not g[3].startswith('>')]
        note(self.app, self.w, r['Title'], '\n'.join(part('Added', b if off else a) + part('Taken out', a if off else b) + part('Changed or replaced', list(both))
                                                     + part('Renamed', [f'{old}  ->  {now}' if not off else f'{now}  ->  {old}' for now, old in ren.items()])))


def odd_box(app, parent, x, y, command):
    """The little red box with ?! in it."""
    b = app.button(parent, '?!', x, y, 24, 20, command=command)
    b.configure(bg=app.theme['Danger'], fg=app.theme['Back'], font=app.head, activebackground=app.theme['Text'], activeforeground=app.theme['Back'], highlightthickness=0)
    return b


def note(app, parent, title, text):
    tk, T = app.tk, app.theme
    w = tk.Toplevel(parent, bg=T['Surface'])
    w.title(title)
    winfit.soon(w)
    w.transient(parent)
    w.geometry(f'520x360+{parent.winfo_rootx() + 50}+{parent.winfo_rooty() + 50}')
    box = tk.Frame(w, bg=T['Surface'])
    box.place(x=16, y=14, width=488, height=294)
    t = tk.Text(box, font=app.font, wrap='word', bg=T['Input'], fg=T['Text'], relief='flat', highlightthickness=1, highlightbackground=T['Border'], padx=10, pady=8)
    bar = app.ttk.Scrollbar(box, orient='vertical', command=t.yview)
    t.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    t.pack(side='left', fill='both', expand=True)
    t.insert('1.0', text)
    t.configure(state='disabled')
    app.button(w, 'Close', 416, 318, 88, 28, command=w.destroy)
    w.bind('<Escape>', lambda e: w.destroy())
    w.grab_set()
    parent.wait_window(w)
    if parent.winfo_exists() and parent is not app.root:
        parent.grab_set()
    return w


# ------------------------------------------------------------------ before a run: will what it deletes fit?
def fits(app):
    """(whether everything the next run deletes can be kept, bytes the last plan said, bytes allowed); None for what isn't known."""
    need, top = app.rewind_need, None
    if need is not None:
        try:
            top = RW.limit(app.target.get().strip())
        except OSError:
            pass
    return (need <= top if need is not None and top is not None else None), need, top


def explain(app):
    ok, need, top = fits(app)
    text = ('"Also delete them if they are in my collection already" is ticked on the Rules tab, so the next run deletes the games your rules now leave out.\n\n'
            'Rewind keeps what a run deletes, next to your collection, so you can take the run back. But it only keeps as much as you allow it: '
            f'{RW.read_space()}{" of the free space on the drive" if RW.read_space().endswith("%") else ""}.\n\n')
    if ok is False:
        text += (f'Your last preview would delete {RW.size_text(need)}, and Rewind may keep {RW.size_text(top)}. The rest would be really deleted: rewinding this run would then bring back '
                 'everything except those games.\n\nTo be able to go all the way back, raise the limit (Collection tab, Rewind..., "Keep up to"), or untick the option.')
    else:
        text += ('How much this run would delete isn\'t known yet. Press Preview to find out: this box goes away when it all fits.\n\nIf it doesn\'t fit, the rest is really deleted, and rewinding '
                 'the run brings back everything except those games.')
    note(app, app.root, "What Rewind can't promise", text)
