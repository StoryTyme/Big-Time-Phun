"""The question before games you got are added: what was found, as a table with a row for each system."""
import re

from . import askwin
from . import common as C
from . import gems

WIDE, ROW, MOST, BAR = 690, 24, 14, 17   # across, a row, rows in sight (more scroll)
NAME, FILES, OUTSIDE, NOTE, SHOW = 28, 220, 290, 402, 578   # where each column starts (the name: after its tick)
LINE = re.compile(r'^(?P<name>[^:]+): (?P<files>\d+) files?(?: \((?P<out>\d+) outside its folder\))?(?: - (?P<note>.+))?$')
SHORT = {'a new system in your collection': 'New in your collection', 'skipped: this system is not ticked': 'Left out: not ticked',
         'skipped: arcade games are not added from a device': 'Left out on a device', 'skipped: not in your collection yet, build it with a normal run first': 'Left out: build it first'}


def parts(lines):
    """What common.acquired_lines says, taken apart: ([(system, files, outside its folder, note)], the other lines)."""
    names, rows, rest = {x[1] for x in C.ACQUIRED_NAMES}, [], []
    for l in lines:
        m = LINE.match(l)
        if m and m['name'] in names:
            note = m['note'] or ''
            rows.append((m['name'], int(m['files']), int(m['out'] or 0), SHORT.get(note, note[:1].upper() + note[1:])))
        else:
            rest.append(l)
    return sorted(rows, key=lambda r: C.system_rank(r[0])), rest


def ask(app, title, where, rows, rest, question, then=(), games=None):
    """False when it was No, True when it was Yes, or the systems that were unticked: Yes, without those."""
    return AddWindow(app, title, where, rows, rest, question, then, games).ask()


class AddWindow:
    def __init__(self, app, title, where, rows, rest, question, then=(), games=None):
        """games: {system: its files (gotgames.listed)}, for its Show..."""
        tk, ttk, T = app.tk, app.ttk, app.theme
        self.app, self.answer, self.rows, self.off, self.games = app, False, rows, set(), games or {}
        self.can = [r[0] for r in rows if not r[3].startswith('Left out')]   # (the others are left out anyway: no tick)
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.withdraw()
        w.title(title)
        w.transient(app.root)
        w.resizable(False, False)

        def text(s, color='Text', **k):
            lb = tk.Label(w, text=s, font=k.pop('font', app.font), fg=T[color], bg=T['Surface'], anchor='w', justify='left', wraplength=WIDE - 32)
            lb.pack(fill='x', padx=16, **k)
            return lb
        text('What was found', 'Gold', font=app.look.big(12), pady=(12, 2))
        text(where, 'Info')
        text('Untick a system to leave it out this time. Its files stay where they are.' + (' Click its name to see its games.' if self.games else ''), 'Muted')
        table = tk.Frame(w, bg=T['Surface'])
        table.pack(padx=16, pady=(10, 8))
        across, names = WIDE - 32, app.look.press
        inner = across - (BAR if len(rows) > MOST else 0)   # (the scrollbar stands inside the table's edge, under the headings and above the total)

        def band(n, back, across=across):
            c = tk.Canvas(table, width=across, height=n * ROW + 1, bg=back, highlightthickness=0, bd=0)
            for i in range(n + 1):
                c.create_line(0, i * ROW, across, i * ROW, fill=T['Border'], tags='grid')
            for x in (0, FILES, OUTSIDE, NOTE, SHOW, across - 1):
                c.create_line(x, 0, x, n * ROW + 1, fill=T['Border'], tags='grid')
            return c

        def row(c, i, cells, font, first, color='Text', note='Text', on=None):
            """on: its tick, or None for a row without one"""
            y = i * ROW + ROW // 2 + 1
            if on is not None:
                gems.tick(c, 8, y - 6, on)
            c.create_text(NAME, y, text=cells[0], anchor='w', font=first, fill=T[color])
            for a, b, s in ((FILES, OUTSIDE, cells[1]), (OUTSIDE, NOTE, cells[2])):
                c.create_text((a + b) // 2, y, text=s, font=font, fill=T[color])
            c.create_text(NOTE + 8, y, text=cells[3], anchor='w', font=font, fill=T[note])
            if c is self.body and cells[0] in self.games:
                c.create_text((SHOW + inner) // 2, y, text='Show...', font=font, fill=T['Info'])
        self.head = head = band(1, T['Input'])
        head.grid(row=0, column=0, columnspan=2, sticky='w')
        app.hover_tip(head, 'Outside its folder: files in a folder that says nothing about their system.\nWhat they are was found out from the files themselves.\nThe box at the left ticks all systems, or none.')
        self.body = body = band(len(rows), T['Surface'], inner)
        lines = lambda c: [c.delete(i) for i in c.find_all() if 'grid' not in c.gettags(i)]

        def fill():
            for c in (head, body, foot):
                lines(c)
            row(head, 0, ('System', 'Files', 'Outside its folder', 'Note'), app.bold, app.bold, 'Gold', 'Gold', on=not self.off if self.can else None)
            for i, (name, n, out, note) in enumerate(rows):
                can, on = name in self.can, name in self.can and name not in self.off
                row(body, i, (name, f'{n:,}', f'{out:,}' if out else '-', 'Left out this time' if can and not on else note), app.font, names, 'Text' if on else 'Muted',
                    'Good' if on and note.startswith('New') else 'Muted', on=on if can else None)
            some = [r for r in rows if r[0] in self.can and r[0] not in self.off]
            row(foot, 0, ('Total', f'{sum(r[1] for r in some):,}', f'{sum(r[2] for r in some):,}', f'{len(some)} of {C.many(len(rows), "system")}' if len(some) < len(rows) else C.many(len(rows), 'system')),
                app.bold, app.bold)
        self.fill = fill
        body.grid(row=1, column=0, sticky='w')
        if len(rows) > MOST:
            body.configure(height=MOST * ROW, scrollregion=(0, 0, inner, len(rows) * ROW), yscrollincrement=ROW)
            style = ttk.Style(w)
            if 'clam' in style.theme_names():
                style.theme_use('clam')
            style.configure('Pick.Vertical.TScrollbar', background=T['Surface'], troughcolor=T['Back'], bordercolor=T['Border'], arrowcolor=T['Muted'])
            hold = tk.Frame(table, width=BAR, height=MOST * ROW, bg=T['Border'])
            hold.grid(row=1, column=1, sticky='ns')
            self.bar = bar = ttk.Scrollbar(hold, orient='vertical', command=body.yview, style='Pick.Vertical.TScrollbar')
            bar.place(x=0, y=0, width=BAR, relheight=1)
            body.configure(yscrollcommand=bar.set)
            for e, n in (('<MouseWheel>', 0), ('<Button-4>', -2), ('<Button-5>', 2)):
                w.bind(e, lambda ev, n=n: body.yview_scroll(n or (-2 if ev.delta > 0 else 2), 'units'))
            for key, n, what in (('<Up>', -1, 'units'), ('<Down>', 1, 'units'), ('<Prior>', -1, 'pages'), ('<Next>', 1, 'pages')):
                w.bind(key, lambda ev, n=n, what=what: body.yview_scroll(n, what))
        self.foot = foot = band(1, T['Input'])
        foot.grid(row=2, column=0, columnspan=2, sticky='w')
        fill()
        head.bind('<Button-1>', lambda e: e.x < NAME - 4 and self.toggle_all())
        spot = lambda e: int(body.canvasy(e.y)) // ROW
        body.bind('<Button-1>', lambda e: self.toggle(spot(e)) if e.x < NAME - 4 or not self.games and e.x < FILES else self.show(spot(e)))
        body.bind('<Motion>', lambda e: body.configure(cursor='hand2' if (self.at(spot(e)) if e.x < NAME - 4 or not self.games and e.x < FILES else self.named(spot(e))) else ''))
        for l in rest:
            if l.strip():
                text(l, 'Muted', pady=(0, 3))
        for i, l in enumerate(x for x in then if x.strip()):
            text(l, 'Info' if i else 'Text', pady=(5 if not i else 0, 0))
        text(question, 'Good', font=app.look.press, pady=(8, 0))
        buttons = tk.Frame(w, bg=T['Surface'])
        buttons.pack(fill='x', padx=16, pady=(12, 14))
        self.buttons = {}
        for name, answer, kind in (('No', False, ''), ('Yes', True, 'primary')):
            b = self.buttons[answer] = app.button(buttons, name, 0, 0, 90, 28, kind, command=lambda x=answer: self.close(x))
            b.configure(width=8)
            b.pack(side='right', padx=(8, 0), ipadx=6, ipady=3)
            w.bind(name[0].lower(), lambda e, x=answer: self.close(x))
        w.bind('<Return>', lambda e: self.close(w.focus_get() is not self.buttons[False]))
        w.bind('<Escape>', lambda e: self.close(False))
        w.bind('<Left>', lambda e: self.buttons[True].focus_set())
        w.bind('<Right>', lambda e: self.buttons[False].focus_set())
        w.protocol('WM_DELETE_WINDOW', lambda: self.close(False))
        self.words = '\n'.join([where, ''] + ['\t'.join(map(str, r)) for r in rows] + list(rest))
        w.bind('<Control-c>', lambda e: (w.clipboard_clear(), w.clipboard_append(self.words)))
        w.update_idletasks()
        wide, tall = w.winfo_reqwidth(), w.winfo_reqheight()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - wide) // 2
        y = max(w.winfo_vrooty(), min(app.root.winfo_rooty() + (app.root.winfo_height() - tall) // 3, w.winfo_screenheight() - tall - 80))
        w.geometry(f'+{max(w.winfo_vrootx(), x)}+{y}')
        w.deiconify()
        w.lift()
        self.buttons[True].focus_set()

    def at(self, i):
        """The system of a row that has a tick, or ''."""
        return self.rows[i][0] if 0 <= i < len(self.rows) and self.rows[i][0] in self.can else ''

    def named(self, i):
        """The system of a row whose files can be shown, or ''."""
        return self.rows[i][0] if 0 <= i < len(self.rows) and self.rows[i][0] in self.games else ''

    def show(self, i):
        if self.named(i):
            from .gotgames import GamesWindow
            self.list = GamesWindow(self.app, self.w, self.named(i), self.games[self.named(i)])

    def toggle(self, i):
        if self.at(i):
            self.off ^= {self.at(i)}
            self.changed()

    def toggle_all(self):
        self.off = set() if self.off else set(self.can)
        self.changed()

    def changed(self):
        self.fill()
        self.app.enable(self.buttons[True], self.some())

    def some(self):
        return not self.can or len(self.off) < len(self.can)

    def close(self, answer):
        if answer and not self.some():   # (nothing is ticked: Yes does nothing)
            return
        self.answer = (set(self.off) or True) if answer else False
        self.w.destroy()

    def ask(self):
        self.w.grab_set()
        self.app.root.wait_window(self.w)
        return self.answer


def plain():
    """True when the window can't be shown (no window yet, or a test answers in its place)."""
    return askwin._system('askyesno') is not None
