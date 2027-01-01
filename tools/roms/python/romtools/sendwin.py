"""The window before an export: every system with its numbers, to tick or untick, and its games behind Show.... What is changed here counts for this
export only, unless it is also saved for the device. The export then copies exactly what this window showed (export --send-list)."""
import json
import os

from . import chdman
from . import common as C
from . import export_roms as E
from . import picklists as P

COLS = (('Had', 235, 60, 'Games of yours that are on the device already.'), ('New', 296, 60, 'Games that will be copied now.'),
        ('Total', 357, 62, 'Both together: what the device then has of your collection.'), ('Art', 420, 62, 'Pictures that will be copied now.'),
        ('Left', 483, 68, "Games that stay off: unticked by you, left out by the device's rules, or not for its emulator. Show... says why for each."),
        ('Room', 552, 92, 'About how much room the new games take there.'))
WIDE, ROW = 800, 27


def with_systems(args, systems):
    """An export's options, for these systems of its list ('all', or names with commas), whatever is ticked on the tabs."""
    out, skip = [], False
    for x in args:
        if skip:
            skip = False
        elif x in ('--only', '--device-only'):
            skip = True
        else:
            out.append(x)
    return out + ['--device-only', systems]


class Choice:
    """What goes: the rows of the device's list, which are ticked and which systems are on. (Apart from the window, so that it can be tested.)"""

    def __init__(self, rows, groups, on):
        """groups: {system of the window: [its names in an export]}; on: the names the device gets now."""
        self.rows = [dict(r, Key=f"{r['System']}/{r['File']}".lower()) for r in rows if r['Name']]   # (without those only on the device)
        self.ticks = {r['Key'] for r in self.rows if r['Ticked']}
        self.groups, self.on = groups, set(on)
        self.was, self.was_on = set(self.ticks), set(on)
        self.by = {}
        group = {n: g for g, names in groups.items() for n in names}
        for r in self.rows:
            self.by.setdefault(group[r['Name']], []).append(r)
        self.systems = [g for g in groups if g in self.by]

    def is_on(self, g):
        return any(n in self.on for n in self.groups[g])

    def turn(self, g, on):
        names = set(self.groups[g])
        if not on:
            self.on -= names
        elif not self.is_on(g):
            self.on |= (names & self.was_on) or names   # (only the half the device gets, when that is how it was)

    def of(self, g):
        """Its rows; when the device gets only a part of it (32X without Mega Drive), those of that part."""
        names = [n for n in self.groups[g] if n in self.on] or [n for n in self.groups[g] if n in self.was_on] or self.groups[g]
        return [r for r in self.by[g] if r['Name'] in names]

    def numbers(self, g):
        """What is there, new, both, pictures, left and bytes: as it is when the system is on."""
        had = new = art = left = room = 0
        for r in self.of(g):
            if r['Key'] in self.ticks:
                here = r['Status'] == E.ON
                had, new, art, room = had + here, new + (not here), art + bool(r['Art']), room + int(r['Room'] or 0)
            else:
                left += 1
        return had, new, had + new, art, left, room

    def total(self):
        rows = [self.numbers(g) for g in self.systems if self.is_on(g)]
        return tuple(sum(x[i] for x in rows) for i in range(6))

    def going(self):
        return [r for g in self.systems if self.is_on(g) for r in self.of(g) if r['Key'] in self.ticks]

    def files(self):
        return [f"{r['Folder']}/{r['File']}" for r in self.going()]

    def changed(self):
        """The games ticked or unticked here."""
        return [r for r in self.rows if (r['Key'] in self.ticks) != (r['Key'] in self.was)]

    def dirty(self):
        return self.on != self.was_on or bool(self.changed())

    def take(self, g, ticked, shown):
        """The ticks set in the list of a system's games. A game ticked in a system that is off turns it on: it is meant to go."""
        before = set(self.ticks)
        self.ticks = (self.ticks - shown) | (ticked & shown)
        if self.ticks != before and self.ticks & shown and not self.is_on(g):
            self.turn(g, True)

    def manuals(self):
        """How many manuals will be copied with the games that are ticked."""
        return sum(bool(r.get('Manual')) for r in self.going())

    def unpacked(self, about):
        """The disc games that go on unpacked for want of chdman: (bytes unpacked, bytes as .chd)."""
        rows = [r for r in self.going() if r['Name'] in about.get('Discs', ()) and r['Status'] != E.ON and r['File'].lower().endswith('.zip')]
        return sum(int(r['Room'] or 0) for r in rows), sum(int(r['Size'] or 0) for r in rows)


class SendWindow:
    def __init__(self, app, choice, about, names, picks=None):
        """names: {system: how it is shown}; picks: {system: how many games were picked for the device, by hand}, of those that are off"""
        self.app, self.c, self.about, self.names, self.picks = app, choice, about, names, picks or {}
        tk, ttk, T = app.tk, app.ttk, app.theme
        self.T, self.who = T, app.device_profile() or about.get('Shown') or 'the device'
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.withdraw()
        w.title(f'Before you export: {self.who}')
        w.transient(app.root)
        high = min(268 + ROW * len(choice.systems) + 26 * self.extra(), w.winfo_screenheight() - 90, 860)
        x = max(0, min(app.root.winfo_rootx() + (app.root.winfo_width() - WIDE) // 2, w.winfo_screenwidth() - WIDE - 10))
        w.geometry(f'{WIDE}x{high}+{x}+{max(0, min(app.root.winfo_rooty(), w.winfo_screenheight() - high - 80))}')
        w.minsize(WIDE, min(high, 420))
        w.resizable(False, True)
        text = lambda parent, s, color='Muted', **k: tk.Label(parent, text=s, font=k.pop('font', app.font), fg=T[color], bg=k.pop('bg', T['Surface']), anchor=k.pop('anchor', 'w'), justify='left', **k)
        text(w, f'What goes to {self.who}', 'Gold', font=app.look.big(12)).pack(fill='x', padx=16, pady=(12, 2))
        text(w, 'Untick a system to leave it out, or press Show... to choose its games. Nothing is copied until you press Export now.', wraplength=WIDE - 32).pack(fill='x', padx=16)

        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=16, pady=(4, 12))
        for label, cmd, kind, wide in (('Cancel', self.close, '', 96), ('Export now', lambda: self.go(False), 'primary', 130), ('Preview in the log', lambda: self.go(True), '', 160)):
            b = app.button(foot, label, 0, 0, wide, 30, kind, command=cmd)
            b.pack(side='right', padx=(8, 0), ipadx=12, ipady=4)
            if label == 'Export now':
                self.btn = b
            elif label.startswith('Preview'):
                app.hover_tip(b, 'Writes the whole plan in the log, with what the device still needs. Nothing is copied.')
        ticks = tk.Frame(w, bg=T['Surface'], height=50)
        ticks.pack(side='bottom', fill='x', padx=16, pady=(4, 0))
        saved = bool(app.device_profile())
        self.keep = app.check(ticks, f'Also save these choices for {self.who}' if saved else 'Also keep these choices for the next exports', 0, 0, False, WIDE - 40)
        self.keep_box = ticks.winfo_children()[-1]
        app.hover_tip(self.keep_box, 'Unticked, what you change here counts for this export only.\nTicked, later exports to it do the same: it changes Device rules... and Pick games...')
        self.always = app.check(ticks, 'Show this window every time (unticked: only with Preview export)', 0, 24, app.get('ExportWindow', True), WIDE - 40)
        self.notes = tk.Frame(w, bg=T['Surface'])
        self.notes.pack(side='bottom', fill='x', padx=16, pady=(6, 2))
        self.room = text(self.notes, '', 'Text')
        self.room.pack(fill='x')
        self.picked = text(self.notes, '', 'Gold', wraplength=WIDE - 40)   # (games picked for it, of a system that is off)
        for line in about.get('Themes', ()):
            text(self.notes, line.strip(), wraplength=WIDE - 40).pack(fill='x')
        self.books = about.get('Manuals')
        if self.books:
            row = tk.Frame(self.notes, bg=T['Surface'])
            row.pack(fill='x', pady=(2, 0) if self.books['Ask'] else 0)
            self.book_text = text(row, '', wraplength=WIDE - 190 if self.books['Ask'] else WIDE - 40)
            self.book_text.pack(side='left', fill='x', expand=True)
            if self.books['Ask']:
                b = app.button(row, 'Choose...', 0, 0, 120, 24, command=self.on_manuals)
                b.pack(side='right', ipadx=10, ipady=1)
                app.hover_tip(b, 'Say which game each of these manuals is for. Asked once: your answers are remembered.')
        self.disc_row = tk.Frame(self.notes, bg=T['Surface'])
        self.disc_text = text(self.disc_row, '', 'Info')
        self.disc_text.pack(side='left', fill='x', expand=True)
        b = app.button(self.disc_row, 'Get chdman...', 0, 0, 120, 24, command=self.on_chdman)
        b.pack(side='right', ipadx=10, ipady=1)
        app.hover_tip(b, 'A small free program that packs each disc into one .chd file. Asks first.')

        # one table with a line around every cell: the headings and the total stay in sight, the systems between them scroll
        self.table = tk.Frame(w, bg=T['Surface'])
        self.table.pack(fill='both', expand=True, padx=16, pady=(10, 0))
        self.head, self.total = self.line(self.table, 'Input'), self.line(self.table, 'Input')
        tk.Frame(self.head, bg=T['Border'], width=1, height=1).place(x=0, y=0, relwidth=1, height=1)
        for parent in (self.head, self.total):
            text(parent, 'System' if parent is self.head else 'Total', 'Gold', font=app.bold, bg=T['Input']).place(x=8, y=3, width=220, height=21)
        for name, x, wide, tip in COLS:
            lb = text(self.head, name, 'Gold', font=app.bold, anchor='center', bg=T['Input'])
            lb.place(x=x, y=3, width=wide, height=21)
            app.hover_tip(lb, tip)
        self.sums = [self.cell(self.total, x, wide, 'Text', app.bold) for _, x, wide, _ in COLS]
        self.canvas = cv = tk.Canvas(self.table, bg=T['Surface'], highlightthickness=0, bd=0, yscrollincrement=ROW)
        style = ttk.Style(w)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Pick.Vertical.TScrollbar', background=T['Surface'], troughcolor=T['Back'], bordercolor=T['Border'], arrowcolor=T['Muted'])
        self.bar = ttk.Scrollbar(self.table, orient='vertical', command=cv.yview, style='Pick.Vertical.TScrollbar')
        cv.configure(yscrollcommand=self.bar.set)
        self.body = tk.Frame(cv, bg=T['Surface'], width=WIDE - 32, height=ROW * len(choice.systems))
        cv.create_window(0, 0, anchor='nw', window=self.body)
        cv.configure(scrollregion=(0, 0, WIDE - 32, ROW * len(choice.systems)))
        self.table.bind('<Configure>', lambda e: self.lay(e.height))
        self.rows = {}
        for i, g in enumerate(choice.systems):
            f = self.line(self.body)
            f.place(x=0, y=i * ROW, width=WIDE - 32, height=ROW)
            on = app.check(f, names.get(g, g), 4, 2, choice.is_on(g), 228)
            box = f.winfo_children()[-1]
            box.configure(command=lambda g=g: self.toggle(g), font=app.look.press)   # (the names in the look's own letters, the rest of the table in plain ones)
            cells = [self.cell(f, x, wide, 'Text') for _, x, wide, _ in COLS]
            b = app.button(f, 'Show...', 657, 2, 84, 22, command=lambda g=g: self.show(g))
            b.configure(font=app.font)
            self.rows[g] = {'On': on, 'Box': box, 'Cells': cells, 'Show': b}
            self.fill(g)
        self.sum_up()
        for e, n in (('<MouseWheel>', 0), ('<Button-4>', -2), ('<Button-5>', 2)):
            w.bind(e, lambda ev, n=n: cv.yview_scroll(n or (-2 if ev.delta > 0 else 2), 'units') if self.body.winfo_height() > cv.winfo_height() else None)
        w.bind('<Escape>', lambda e: self.close())
        w.protocol('WM_DELETE_WINDOW', self.close)
        w.deiconify()
        w.lift()
        w.grab_set()
        self.btn.focus_set()

    def extra(self):
        """Lines of text above the buttons, beside the one on room."""
        return len(self.about.get('Themes', ())) + bool(self.about.get('Manuals')) + bool(self.picks) + bool(self.about.get('Discs') and not self.about.get('Chdman'))

    def line(self, parent, back='Surface'):
        """A row of the table, with the lines around its cells."""
        tk, T = self.app.tk, self.T
        f = tk.Frame(parent, bg=T[back])
        for x in [0] + [c[1] - 1 for c in COLS] + [COLS[-1][1] + COLS[-1][2], WIDE - 33]:
            tk.Frame(f, bg=T['Border'], width=1, height=1).place(x=x, y=0, width=1, relheight=1)
        tk.Frame(f, bg=T['Border'], width=1, height=1).place(x=0, rely=1, y=-1, relwidth=1, height=1)
        return f

    def lay(self, high):
        """The total right under the last system; when they don't all fit, they scroll."""
        all_ = ROW * len(self.c.systems)
        room = min(all_, max(ROW, high - 2 * ROW - 1))
        self.head.place(x=0, y=0, width=WIDE - 32, height=ROW + 1)
        self.canvas.place(x=0, y=ROW + 1, width=WIDE - 32, height=room)
        self.total.place(x=0, y=ROW + 1 + room, width=WIDE - 32, height=ROW)
        if room < all_:
            self.bar.place(x=WIDE - 32 - 17, y=ROW + 1, width=17, height=room)
        else:
            self.bar.place_forget()

    def cell(self, parent, x, wide, color, font=None):
        lb = self.app.tk.Label(parent, text='', font=font or self.app.font, fg=self.T[color], bg=parent.cget('bg'), anchor='center')
        lb.place(x=x, y=3, width=wide, height=21)
        return lb

    @staticmethod
    def shown(n):
        *counts, room = n
        return [f'{x:,}' if x else '-' for x in counts] + [E.in_words(room) if room else '-']

    def fill(self, g):
        r, on = self.rows[g], self.c.is_on(g)
        r['On'].set(on)
        r['Box'].configure(fg=self.T['Text' if on else 'Muted'])
        for lb, s in zip(r['Cells'], self.shown(self.c.numbers(g))):
            lb.configure(text=s, fg=self.T['Text' if on else 'Muted'])
        r['Cells'][1].configure(fg=self.T['Good' if on else 'Muted'])

    def sum_up(self):
        n, T, free = self.c.total(), self.T, self.about.get('Free')
        for lb, s in zip(self.sums, self.shown(n)):
            lb.configure(text=s)
        off = [f'{self.names.get(g, g)} ({C.many(self.picks[g], "game")})' for g in self.c.systems if self.picks.get(g) and not self.c.is_on(g)]
        self.picked.configure(text=f"Off, though you picked games there: {', '.join(off)}. Tick it to send them.")
        (self.picked.pack(fill='x', after=self.room) if off else self.picked.pack_forget())
        need = n[5] + self.about.get('ThemeRoom', 0)
        full = free is not None and need > free
        self.room.configure(text=f'Takes about {E.in_words(need) if need else "no room"}. ' + ("The device doesn't say how much is free." if free is None else f'{E.in_words(free)} is free there.')
                            + (' That does not fit: leave something out.' if full else ''), fg=T['Danger' if full else 'Text'])
        if self.books:
            n, ask = self.c.manuals(), len(self.books['Ask'])
            self.book_text.configure(text='Manuals: ' + (self.books['Why'] or (f'{C.many(n, "manual")} {"goes" if n == 1 else "go"} along.' if n else 'no new ones go along.')
                                                         + (f' For {ask:,}, these tools are not sure which game {"it is" if ask == 1 else "they are"} for.' if ask else '')))
        loose, packed = self.c.unpacked(self.about)
        if loose and not self.about.get('Chdman'):
            self.disc_text.configure(text=f'Disc games go on unpacked: {E.in_words(loose)}. As .chd files: about {E.in_words(packed)}.')
            self.disc_row.pack(fill='x', pady=(2, 0))
        else:
            self.disc_row.pack_forget()
        self.app.enable(self.btn, not full)

    def toggle(self, g):
        self.c.turn(g, bool(self.rows[g]['On'].get()))
        self.fill(g)
        self.sum_up()

    def show(self, g):
        from .listwin import ListWindow
        self.list = ListWindow(self.app, 'device', parent=self.w, now=(self, g))

    def take(self, g, ticked, shown):
        """From the list of its games: OK."""
        self.c.take(g, ticked, shown)
        self.fill(g)
        self.sum_up()

    def on_manuals(self):
        from .manwin import ManualWindow
        self.chooser = ManualWindow(self.app, self.books['Ask'], self.w, lambda: self.app.look_again_send(self))

    def on_chdman(self):
        from . import askwin as messagebox
        why = chdman.can_get()
        if why:
            messagebox.showinfo('Get chdman', f'chdman packs each disc into one .chd file.\n\n{why}', parent=self.w)
            return
        if not messagebox.askyesno('Get chdman', f'chdman is a small free program that packs each disc into one .chd file, which takes less room.\n\nIt is part of MAME. This downloads MAME from its '
                                   f'releases on GitHub ({chdman.ABOUT} MB), checks it, and keeps only chdman (3 MB). Packing takes about 10 seconds for a PlayStation disc, longer for larger ones.\n\nGet it now?', parent=self.w):
            return
        self.w.grab_release()
        if self.app.get_chdman():
            self.app.look_again_send(self)
        elif self.w.winfo_exists():
            self.w.grab_set()

    def go(self, plan):
        if not self.c.going() and not self.about.get('ThemeRoom'):
            self.app.message('Nothing is ticked, so there is nothing to copy.', 'Export')
            return
        always = bool(self.always.get())
        if self.keep.get():
            self.app.keep_send(self.c)
        self.app.settings['ExportWindow'] = always
        with open(E.SEND_LIST + '.part', 'w', encoding='utf-8') as f:
            json.dump({'Files': self.c.files()}, f, ensure_ascii=False)
        C.replace(E.SEND_LIST + '.part', E.SEND_LIST)
        self.close()
        self.app.send_now(self.c, plan)

    def close(self):
        if self.w.winfo_exists():
            self.app.settings['ExportWindow'] = bool(self.always.get())
            self.w.grab_release()
            self.w.destroy()
