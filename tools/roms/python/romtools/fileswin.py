"""The Files window: your collection, cards, drives and folders in the window's own look, with what these tools know of each game. Every "Open
folder" opens it; the system's own is a button away.

It is the chooser (pickwin.py) with one more column and a part below for what is picked. known.py finds out what to say there; filework.py copies,
moves, renames and deletes, in a program of its own."""

import os
import re
import subprocess
import sys
import threading

from . import askwin
from . import common as C
from . import filework as W
from . import known as K
from . import pickwin as P

LOW = 206            # the part below the table
PICTURE = 132, 184
OWN = 'Open in Windows' if C.IS_WINDOWS else 'Open in Finder' if sys.platform == 'darwin' else "System's own..."
PROGRAM = re.compile(r'\.(exe|com|scr|pif|bat|cmd|ps1|psm1|vbs|vbe|js|jse|wsf|wsh|hta|msi|msp|cpl|lnk|url|reg|jar|sh|run|py|pyw|appimage|desktop|app|command|application|appref-ms|inf|dll)$', re.I)
COUNT = 400          # folders whose things are counted


def show(app, folder, pick=''):
    """Opens it, or takes the one that is open there."""
    old = getattr(app, 'files_win', None)
    if old and old.w.winfo_exists():
        old.pick = pick
        if C.same_path(folder, old.here or ''):
            old.again()
        else:
            old.go(os.path.normpath(folder))
        if old.w.state() == 'iconic':
            old.w.deiconify()
        old.w.lift()
        old.table.focus_set()
    else:
        app.files_win = Files(app, folder, pick)
    return app.files_win


class Files(P.Pick):
    wide, high, least = 920, 620, (880, 500)
    columns = (('#0', 'Name', 330, 'w'), ('Size', 'Size', 84, 'e'), ('Changed', 'Changed', 104, 'center'), ('Where', 'Where else', 170, 'w'))

    def __init__(self, app, folder='', pick=''):
        from .gui import Tooltip
        tk, T = app.tk, app.theme
        self.pick, self.asked, self.wait, self.seen, self.image, self.looking = pick, 0, None, None, None, ''
        self.known = K.Known(app.target.get().strip(), self.devices(app), app.cold_home.get().strip())
        self.low = None
        over = app.root.grab_current()
        super().__init__(app, 'look', '', folder)
        w = self.w
        w.title('Files')
        self.ok.configure(text='Open')
        self.no.configure(text='Close')
        self.own.configure(text=OWN)
        self.find_note = 'Find in this folder...'
        self.hint.configure(text=self.find_note)
        b = app.button
        self.copies = b(w, 'Copy to...', 0, 0, 78, 28, command=lambda: self.to_folder('copy'))
        self.moves = b(w, 'Move to...', 0, 0, 80, 28, command=lambda: self.to_folder('move'))
        self.names = b(w, 'Rename...', 0, 0, 80, 28, command=self.rename)
        self.takes = b(w, 'Delete...', 0, 0, 72, 28, 'danger', command=self.delete)
        for x, t in ((self.copies, 'Puts a copy of what is picked in a folder you choose. (Ctrl+C here and Ctrl+V there does the same.)'), (self.moves, 'Moves what is picked to a folder you choose. (Or Ctrl+X here and Ctrl+V there.)'),
                     (self.names, 'Gives what is picked another name. (F2)'), (self.takes, f'Deletes what is picked, to the {W.BIN} where there is one. It asks first. (Del)'),
                     (self.own, 'Shows this folder in the window your system has for it.')):
            Tooltip(x, t)
        self.does = tk.Label(w, font=app.font, fg=T['Info'], bg=T['Surface'], anchor='w')
        self.halt = b(w, 'Stop', 0, 0, 70, 22, command=self.stop)
        self.low = low = tk.Frame(w, bg=T['Input'], highlightthickness=1, highlightbackground=T['Border'])
        self.pic = tk.Label(low, bg=T['Back'], bd=0, font=app.font, fg=T['Muted'])
        self.facts = f = tk.Text(low, font=app.font, bg=T['Input'], fg=T['Text'], relief='flat', bd=0, highlightthickness=0, wrap='word', padx=0, pady=0, spacing3=3, cursor='arrow', tabs=(104,))
        f.tag_configure('title', font=app.head, foreground=T['Gold'], spacing3=6)
        f.tag_configure('what', foreground=T['Muted'])
        f.tag_configure('row', lmargin2=104)
        f.tag_configure('good', foreground=T['Good'])
        f.tag_configure('bad', foreground=T['Gold'])
        f.tag_raise('sel')
        f.bind('<Key>', lambda e: None if e.state & 4 and e.keysym.lower() in ('c', 'a') or e.keysym in ('Left', 'Right', 'Up', 'Down', 'Prior', 'Next') else self.escape() or 'break' if e.keysym == 'Escape' else 'break')
        w.bind('<F5>', lambda e: (self.again(), 'break')[1])
        for keys, f in (('<Control-c>', lambda: self.take_up('copy')), ('<Control-x>', lambda: self.take_up('move')), ('<Control-v>', self.put_down), ('<Delete>', self.delete), ('<F2>', self.rename),
                        ('<Control-a>', lambda: self.table.selection_set(self.table.get_children()))):
            self.table.bind(keys, lambda e, f=f: (f(), 'break')[1])
        for n in ('<Button-3>',) + (('<Button-2>', '<Control-Button-1>') if sys.platform == 'darwin' else ()):
            self.table.bind(n, self.menu)
        w.bind('<FocusIn>', lambda e: e.widget is w and self.changed())
        w.bind('<Destroy>', lambda e: e.widget is w and setattr(self.known, 'stop', True))
        self.size = None
        self.place()
        self.tell()
        if over is not None:   # (opened from a window that holds the clicks: this one gets them while it is there)
            w.grab_set()
            w.bind('<Destroy>', lambda e: e.widget is w and self.give_back(over), add='+')

    def give_back(self, over):
        try:
            if over.winfo_exists():
                over.grab_set()
                over.focus_set()
        except self.app.tk.TclError:
            pass

    @staticmethod
    def devices(app):
        """The saved devices that are a folder or card on this computer, and the one on the Devices tab."""
        from .export_roms import read_devices
        out = []
        for name, p, kind in [(d['Name'], d.get('Destination') or '', d.get('Device') or 'Generic') for d in read_devices()] + [(app.device.get(), app.export_to.get().strip(), app.device.get())]:
            if p and os.path.isabs(p) and not any(C.same_path(p, x[1]) for x in out):
                out.append((name or 'Device', p, kind or 'Generic'))
        return out

    # ---- where everything goes
    def place(self):
        if self.low is None:
            return
        wide, high = max(self.w.winfo_width(), self.least[0]), max(self.w.winfo_height(), self.least[1])
        if self.w.winfo_width() < 50:
            wide, high = self.wide, self.high
        if self.size == (wide, high):
            return
        self.size = wide, high
        x, foot, right = P.SIDE + 20, high - 40, wide - 12
        self.path.place(x=134, y=10, width=right - 134 - 166, height=26)
        self.box.place_forget() if not self.typing_now else self.box.place(x=134, y=10, width=right - 134 - 166, height=26)
        self.finder.place(x=right - 160, y=10, width=160, height=26)
        self.hint.place(x=right - 154, y=14, height=18) if not self.find.get() else None
        self.side.place(x=12, y=46, width=P.SIDE, height=foot - 46 - 10)
        top = foot - 10 - LOW
        end = top - 30
        self.table.place(x=x, y=46, width=right - x - 14, height=end - 46)
        self.bar.place(x=right - 14, y=46, width=14, height=end - 46)
        self.note.place(x=x, y=end + 5, width=right - x - 134, height=20)
        self.hide_box.place(x=right - 130, y=end + 4, width=130, height=22)
        self.low.place(x=x, y=top, width=right - x, height=LOW)
        self.place_facts()
        at = 12
        for b, bw in ((self.copies, 84), (self.moves, 86), (self.names, 84), (self.new, 98), (self.takes, 78), (self.pin, 62)):
            b.place(x=at, y=foot, width=bw, height=28)
            at += bw + 6
        for b, bx, bw in ((self.own, right - 74 - 6 - 70 - 6 - 130, 130), (self.ok, right - 74 - 6 - 70, 70), (self.no, right - 74, 74)):
            b.place(x=bx, y=foot, width=bw, height=28)
        self.line = x, end + 5, right
        self.place_line()
        for b in (self.every_box, self.says):
            b.place_forget()
        self.show_path()

    def place_facts(self):
        """The text beside the picture, or at the left when there is none."""
        at = PICTURE[0] + 24 if self.framed else 12
        if self.framed:
            self.pic.place(x=10, y=10, width=PICTURE[0], height=PICTURE[1])
        else:
            self.pic.place_forget()
        self.facts.place(x=at, y=10, width=self.size[0] - 12 - P.SIDE - 20 - at - 10, height=PICTURE[1])

    # ---- going somewhere
    def go(self, d, note=True):
        if d is None:
            return
        if self.told and d != self.here:   # (what was done is said until you go on)
            self.say_done('')
        self.more, self.counts, self.called, self.seen = {}, {}, {}, None
        if self.sort == 'Where':
            self.sort, self.down = 'Name', False
        super().go(d, note)
        if self.pick:
            self.pending, self.pick = self.pick, ''
        self.tell()

    def again(self):
        """F5, and when it is opened anew: the disk is asked again."""
        at = self.chosen()
        self.known.again()
        self.pick = self.pick or (os.path.basename(at[0][1]) if at and self.here else '')
        self.go(self.here, False)

    def changed(self):
        """Back in this window: shows what was added or went meanwhile, as long as there is something."""
        d, job, before = self.here, self.job, self.seen
        if not d or before is None or self.looking == d:
            return
        self.looking = d

        def work():
            try:
                got = P.read(d)
            except OSError:
                got = None
            self.looking = ''
            if got is not None and job == self.job and self.sign(got) != before:
                self.out['anew'] = job
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def sign(rows):
        return {(x[1], x[2], x[3]) for x in rows}

    def tick(self):
        if not self.w.winfo_exists():
            return
        if self.low is None:   # (still being made)
            return self.w.after(40, self.tick)
        o = self.out
        if o:
            if 'list' in o and o['list'][0] == self.job and not o['list'][2]:
                self.seen = self.sign(o['list'][1])
                threading.Thread(target=self.look_more, args=(self.job, self.here, list(o['list'][1])), daemon=True).start()
            if 'anew' in o and o.pop('anew') == self.job:
                self.again()
            if 'more' in o:
                job, head, more = o.pop('more')
                if job == self.job:
                    self.more, self.called = more, {'Where': head} if head else {}
                    self.show_more()
            if 'counts' in o:
                job, counts = o.pop('counts')
                if job == self.job:
                    self.counts = counts
                    self.show_more()
            if 'facts' in o:
                n, facts = o.pop('facts')
                if n == self.asked:
                    self.show_facts(facts)
        if self.waits and self.known.archives is not False:   # (cold storage was read meanwhile)
            self.waits = False
            self.tell()
        super().tick()

    waits = framed = told = False
    doing = None

    def look_more(self, job, d, rows):
        """Beside the window: where else each game is, and how much is in each folder."""
        try:
            head, more = self.known.where(d, [x[1] for x in rows if not x[0] or d and self.known.system(d)[0]])
            if job == self.job:
                self.out['more'] = job, head, more
        except (Exception, SystemExit):   # (a report that can't be read: the list itself is fine)
            pass
        counts = {}
        for x in [x for x in rows if x[0]][:COUNT]:
            if job != self.job:
                return
            try:
                with os.scandir(os.path.join(d, x[1])) as it:
                    n = sum(1 for _ in it)
                counts[x[1]] = f'{n:,} item' + 's' * (n != 1)
            except OSError:
                pass
        if job == self.job:
            self.out['counts'] = job, counts

    def show_more(self):
        """What came in later, put in the rows that are there."""
        if self.sort == 'Where':
            return self.fill()
        self.table.heading('Where', text=self.called.get('Where', 'Where else'))
        for i in self.table.get_children():
            x = self.shown[int(i)]
            if x[1] in self.more:
                self.table.set(i, 'Where', self.more[x[1]])
            if x[0] and x[1] in self.counts:
                self.table.set(i, 'Size', self.counts[x[1]])

    def dull(self, name):
        return bool(K.made_by_us(name))

    # ---- what is picked
    def picked(self):
        self.state()
        if self.wait:
            self.w.after_cancel(self.wait)
        self.wait = self.w.after(100, self.tell)

    def tell(self):
        """The part below: of the file that is picked, of the folder, or of the folder you are in."""
        self.wait = None
        if self.low is None:
            return
        self.asked += 1
        n, got, here = self.asked, self.chosen(), self.here
        if len(got) > 1:
            size = sum(self.shown[int(i)][2] for i in self.table.selection() if not self.shown[int(i)][0])
            fs = sum(x[0] for x in got)
            return self.show_facts({'Title': f'{len(got):,} picked', 'Picture': '', 'Rows': [('Folders', f'{fs:,}', '')] * bool(fs) + [('Files', f'{len(got) - fs:,} ({P.size_text(size)})', '')] * (len(got) > fs)})
        if not got and not here:
            return self.show_facts({'Title': 'This computer', 'Rows': [('', 'Press a drive twice to look in it.', '')], 'Picture': ''})
        p, folder = (got[0][1], got[0][0]) if got else (here, True)

        def work():
            try:
                facts = self.about_folder(p) if folder else self.known.about(p)
            except (Exception, SystemExit) as e:
                facts = {'Title': os.path.basename(p), 'Rows': [('', f'Nothing more could be found out: {e}', '')], 'Picture': ''}
            facts['Loaded'] = self.load(facts['Picture']) if facts['Picture'] else None
            if n == self.asked:   # (a late answer must not take the place of the newer one)
                self.out['facts'] = n, facts
        threading.Thread(target=work, daemon=True).start()

    def about_folder(self, p):
        rows = []
        system, rest = self.known.system(p)
        dev, on = self.known.on_device(p)
        try:
            files = [x for x in P.read(p)]
        except OSError as e:
            return {'Title': os.path.basename(p) or p, 'Rows': [('', P.why_not(e, p), 'bad')], 'Picture': ''}
        if C.same_path(p, self.known.target or '-'):
            rows.append(('What it is', 'Your collection', 'good'))
        elif system and not rest:
            rows.append(('What it is', f'{system}, in your collection', 'good'))
            n = len(self.known.report(system))
            if n:
                rows.append(('Games', f'{n:,} in its report', ''))
            for name, games in self.known.devices_with(system):
                rows.append(('On ' + name, f'{len(games):,}', ''))
        elif dev:
            rows.append(('What it is', f'{dev}, {on}', 'good'))
        else:
            text, known = P.about(p)
            if known:
                rows.append(('What it is', text.split('. ')[0], 'good'))
        plain = [x for x in files if not x[0]]
        rows.append(('In it', ', '.join(x for x in (f'{len(files) - len(plain):,} folder' + 's' * (len(files) - len(plain) != 1) if len(files) > len(plain) else '',
                                                   f'{len(plain):,} file' + 's' * (len(plain) != 1) + f' ({P.size_text(sum(x[2] for x in plain))})' if plain else '') if x) or 'nothing', ''))
        return {'Title': os.path.basename(p.rstrip('\\/')) or p, 'Rows': rows, 'Picture': ''}

    def load(self, path):
        """The picture at the size there is, when Pillow is there; else its path, for Tk."""
        Image, _ = self.app.pillow()
        if not Image:
            return path
        try:
            with Image.open(path) as im:
                im.thumbnail((PICTURE[0] * 2, PICTURE[1] * 2))   # (a quick first step for big ones)
                im = im.convert('RGBA')
                im.thumbnail(PICTURE, Image.LANCZOS)
                return im
        except Exception:   # (not a picture after all)
            return None

    def show_facts(self, facts):
        T, f, im = self.app.theme, self.facts, facts.get('Loaded')
        self.image = None
        try:
            if isinstance(im, str):   # (Tk reads PNG and GIF, and makes them smaller by whole steps)
                x = self.app.tk.PhotoImage(master=self.w, file=im)
                self.image = x.subsample(max(1, -(-x.width() // PICTURE[0]), -(-x.height() // PICTURE[1])))
            elif im is not None:
                self.image = self.app.pillow()[1].PhotoImage(im, master=self.w)
        except Exception:
            pass
        got = self.chosen()
        none = bool(got and not got[0][0] and any(x[0] == 'System' for x in facts['Rows']))   # (a game without one: that is worth seeing)
        self.pic.configure(image=self.image or '', text='' if self.image else 'No box art')
        if self.framed != bool(self.image or none):
            self.framed = not self.framed
            self.place_facts()
        f.configure(state='normal')
        f.delete('1.0', 'end')
        f.insert('end', C.readable(facts['Title']) + '\n', 'title')
        for i, (what, text, how) in enumerate(facts['Rows']):
            f.insert('end', what + '\t' if what else '', ('what', 'row'))
            f.insert('end', text + ('\n' if i < len(facts['Rows']) - 1 else ''), ('row', how) if how else 'row')
        f.configure(state='disabled')
        self.waits = any(x[0] == 'Cold storage' and x[1] == 'looking...' for x in facts['Rows'])

    def state(self):
        super().state()
        self.ok.configure(text='Open')
        got = self.chosen()
        self.app.enable(self.ok, len(got) == 1)
        if self.low is not None:
            free = bool(got and self.here and not self.app.files_job)
            for b in (self.copies, self.moves, self.takes):
                self.app.enable(b, free)
            self.app.enable(self.names, free and len(got) == 1)
            self.app.enable(self.new, bool(self.here and not self.app.files_job))

    # ---- the buttons
    def open(self):
        got = self.chosen()
        if not got:
            return
        folder, p = got[0]
        if folder:
            return self.go(p)
        if PROGRAM.search(p):
            return askwin.showinfo('Files', f'{os.path.basename(p)} is a program or a shortcut. It is not started from here.\n\nIf you know what it is: {OWN} shows it there.', parent=self.w)
        from . import gui
        try:
            gui.open_path(p)
        except OSError:
            askwin.showinfo('Files', f'No program on this computer opens {os.path.basename(p)} by itself.', parent=self.w)

    take = open

    def typed(self):
        p = P.typed_path(self.typing.get(), self.here)
        if p and os.path.isfile(p):   # (a file: its folder, with the file picked)
            self.pick = os.path.basename(p)
            self.type_it(False)
            return self.go(os.path.dirname(p))
        super().typed()

    def to_system(self):
        got = self.chosen()
        from . import gui
        try:
            if got and self.here and C.IS_WINDOWS:   # (several: the first)
                subprocess.Popen(f'explorer /select,"{os.path.normpath(got[0][1])}"')   # the folder, with this one picked out
            elif got and self.here and sys.platform == 'darwin':
                subprocess.Popen(['open', '-R', got[0][1]])
            else:
                gui.open_path(got[0][1] if got and not self.here else self.here or os.path.expanduser('~'))
        except OSError as e:
            askwin.showerror('Files', f'It could not be opened: {e.strerror or e}.', parent=self.w)

    # ---- copying, moving, renaming, deleting
    def target(self):
        return self.app.target.get().strip()

    def busy(self):
        """One thing at a time."""
        if self.app.files_job or self.doing:
            askwin.showinfo('Files', 'Something is still being copied, moved or deleted. Wait until that is done, or press Stop.', parent=self.w)
            return True
        return False

    def take_up(self, what):
        got = self.chosen()
        if got and self.here:
            self.app.files_clip = what, [p for _, p in got]
            self.say_done(f"{self.things(len(got))} ready to {what}: go to the folder {'for the copy' if what == 'copy' else 'it should go to' if len(got) == 1 else 'they should go to'} and press Ctrl+V.")

    def put_down(self):
        clip = self.app.files_clip
        if clip and self.here and not self.busy():
            self.bring(clip[0], clip[1], self.here)

    def to_folder(self, what):
        got = self.chosen()
        if not got or not self.here or self.busy():
            return
        to = P.askdirectory(title=f"Where should {name_or_count([p for _, p in got])} go?", initialdir=self.here, parent=self.w)
        if to:
            self.bring(what, [p for _, p in got], os.path.normpath(to))

    @staticmethod
    def things(n):
        return '1 thing' if n == 1 else f'{n:,} things'

    def order(self, what, items, **more):
        return dict({'What': what, 'Items': items, 'To': '', 'Name': '', 'Same': 'skip', 'Forever': False, 'Target': self.target()}, **more)

    def in_run(self, paths):
        """A run has the collection: nothing in it is changed meanwhile."""
        r = self.app.runner
        if r and r.running and self.target() and any(C.under(p, self.target()) for p in paths):
            askwin.showinfo('Files', 'A run is going on. Your collection can be changed from here when it has finished.', parent=self.w)
            return True
        return False

    def find_out(self, job, then):
        """Finds out beside the window what there is to ask, and then asks it."""
        self.doing = job
        self.say_done('Looking at it...')
        self.state()
        got = {}

        def work():
            try:
                got['x'] = W.look(job)
            except (Exception, SystemExit) as e:
                got['x'] = {'Problem': f'It could not be looked at: {e}'}

        def wait():
            if not self.w.winfo_exists():
                return
            if 'x' not in got:
                return self.w.after(40, wait)
            self.doing = None
            self.say_done('')
            x = got['x']
            self.state()
            if x['Problem']:
                return askwin.showinfo('Files', x['Problem'], parent=self.w)
            if x['Stays']:
                lines = [f'{n}: {why}' for n, why in x['Stays'][:8]] + ([f"and {len(x['Stays']) - 8:,} more"] if len(x['Stays']) > 8 else [])
                askwin.showinfo('Files', ('This stays as it is:\n' if len(x['Stays']) > 1 or len(job['Items']) > 1 else '') + '\n'.join(lines), parent=self.w)
                no = {n for n, _ in x['Stays']}
                job['Items'] = [p for p in job['Items'] if W.name_of(p) not in no]
                if not job['Items']:
                    return
            then(job, x)
        threading.Thread(target=work, daemon=True).start()
        self.w.after(40, wait)

    def bring(self, what, items, to):
        if self.in_run(items + [to] if what == 'move' else [to]):
            return
        target = self.target()
        if W.covered(os.path.join(to, 'x'), target) and not all(W.covered(p, target) for p in items):
            if askwin.ask_which('Files', 'That is a folder of your collection. What is put there by hand is not checked, renamed or listed. Add games, on the Add games tab, does all that.\n\n'
                                f'{what.capitalize()} it there anyway?', f'{what.capitalize()} it there', parent=self.w) is None:
                return
        self.find_out(self.order(what, items, To=to), self.bring_now)

    def bring_now(self, job, x):
        if x['Same']:
            n, what = len(x['Same']), job['What']
            text = f"{'This is' if n == 1 else f'These {n:,} are'} there already:\n" + '\n'.join(x['Same'][:6]) + (f'\nand {n - 6:,} more' if n > 6 else '')
            text += '\n\nKeep both: the new one gets a number behind its name.\nReplace: ' + self.goes(x, n)
            said = askwin.ask_which('Files', text + '\nSkip: what is there stays, and this is left where it is.\n\nWhat should be done?', 'Keep both', 'Replace', 'Skip', parent=self.w)
            if said is None:
                return
            job.update(Same={'Keep both': 'both', 'Replace': 'replace', 'Skip': 'skip'}[said], Forever=said == 'Replace' and bool(x['NoBin']))
        self.start(job)

    @staticmethod
    def goes(x, n):
        """What becomes of what is deleted or replaced, in words."""
        one = n == 1
        out = []
        if x['Rewind']:
            out.append(('Rewind keeps it' if one else 'Rewind keeps them' if x['Rewind'] == n else f"Rewind keeps {x['Rewind']:,} of them") + ', so this can be taken back.')
        if x['Bin']:
            out.append((f'it goes to the {W.BIN}.' if one else f'they go to the {W.BIN}.' if x['Bin'] == n else f"{x['Bin']:,} of them go to the {W.BIN}."))
        if x['NoBin']:
            out.append((f'there is no {W.BIN} here, so it is gone for good.' if one else f'there is no {W.BIN} here, so they are gone for good.' if len(x['NoBin']) == n
                        else f"{len(x['NoBin']):,} of them are gone for good: there is no {W.BIN} for them."))
        return ' '.join(s if i == 0 else s[0].upper() + s[1:] for i, s in enumerate(out))

    def delete(self):
        got = self.chosen()
        if got and self.here and not self.busy() and not self.in_run([p for _, p in got]):
            self.find_out(self.order('delete', [p for _, p in got]), self.delete_now)

    def delete_now(self, job, x):
        ps, n = job['Items'], len(job['Items'])
        text = f'Delete {name_or_count(ps)}' + (f" ({x['Files']:,} files, {P.size_text(x['Bytes'])})" if x['Files'] != 1 else f" ({P.size_text(x['Bytes'])})") + '?\n'
        if n > 1:
            text += '\n'.join(W.name_of(p) for p in ps[:6]) + (f'\nand {n - 6:,} more' if n > 6 else '') + '\n'
        s = self.goes(x, n)
        text += '\n' + s[0].upper() + s[1:]
        if x['Rewind']:
            text += '\n\nA later run can add a game again if it is still in your sets.'
        if x['NoBin']:
            if not askwin.askyesno('Delete for good', text, icon='warning', default='no', parent=self.w):
                return
            job['Forever'] = True
        elif not askwin.askyesno('Delete', text, parent=self.w):
            return
        self.start(job)

    def rename(self):
        got = self.chosen()
        if len(got) != 1 or not self.here or self.busy() or self.in_run([got[0][1]]):
            return
        folder, p = got[0]
        old, why = os.path.basename(p), W.stays(p, self.target())
        if why:
            return askwin.showinfo('Rename', why, parent=self.w)
        known = not folder and W.covered(p, self.target()) and not K.NOT_A_GAME.search(old)
        new = askwin.askstring('Rename', f'A new name for {old}:' + ('\n\nThese tools know this game by its name. A later run may add it again under the old one.' if known else ''), initialvalue=old, parent=self.w)
        new = (new or '').strip()
        if not new or new == old:
            return
        why = W.bad_name(new) or ('There is one of that name already.' if os.path.lexists(os.path.join(self.here, new)) and new.lower() != old.lower() else '')
        if why:
            return askwin.showinfo('Rename', why, parent=self.w)
        a, b = os.path.splitext(old)[1], os.path.splitext(new)[1]
        if not folder and a.lower() != b.lower() and not askwin.askyesno('Rename', f"The ending changes from {a or 'none'} to {b or 'none'}. Programs may not know this file any more.\n\nRename it anyway?", icon='warning', default='no', parent=self.w):
            return
        self.start(self.order('rename', [p], Name=new))

    def make(self, p):
        """(New folder)"""
        if not self.busy() and not self.in_run([p]):
            if os.path.isdir(p):
                return self.go(p)
            self.start(self.order('folder', [p]))

    # ---- while it goes on
    def start(self, job):
        self.say_done('Starting...')
        app = self.app

        def done(state):
            win = app.files_win
            if win and win.w.winfo_exists():
                win.finished(job, state)
            elif state.get('Left') or state.get('State') not in ('done', 'stopped'):
                app.message(Files.what_was_done(job, state)[1] or 'It was not finished.', 'Files', 'warning')
        if job['What'] == 'move' and app.files_clip and app.files_clip[1] == job['Items']:
            app.files_clip = None
        try:
            app.files_job = W.Job(app, job, done)
        except OSError as e:
            self.say_done('')
            return askwin.showerror('Files', f'It could not be started: {e.strerror or e}.', parent=self.w)
        self.state()
        self.follow()

    def follow(self):
        j = self.app.files_job
        if not j or not self.w.winfo_exists():
            return
        s, what = j.state, {'copy': 'Copying', 'move': 'Moving', 'delete': 'Deleting', 'rename': 'Renaming', 'folder': 'Making'}[j.job['What']]
        if s:
            part = f" {100 * s['Done'] // s['Total']}% of {P.size_text(s['Total'])}:" if s.get('Total') else ''
            self.say_done(f"{what}{part} {s.get('Now') or ''}")
        self.w.after(150, self.follow)

    def stop(self):
        if self.app.files_job:
            self.app.files_job.stop()
            self.halt.configure(state='disabled')

    @staticmethod
    def what_was_done(job, s):
        """(the line below the list, what has to be read in a box of its own or '')"""
        n, what = s.get('Did') or 0, {'copy': 'copied', 'move': 'moved', 'delete': 'deleted', 'rename': 'renamed', 'folder': 'made'}[job['What']]
        if s.get('State') == 'refused':
            return '', s.get('Why') or 'Nothing was changed.'
        if s.get('State') == 'broken':
            return '', 'This went wrong, and may be done only partly:\n' + (s.get('Why') or 'it ended by itself.')
        left = s.get('Left') or []
        line = ('Stopped. ' if s.get('State') == 'stopped' else '') + (f"{W.name_of((s.get('Made') or job['Items'])[0])} " if n == 1 and (s.get('Made') or len(job['Items']) == 1) else f'{Files.things(n)} ') + what + '.'
        if s.get('Bin') and job['What'] == 'delete' and not s.get('Recorded'):
            line += f' In the {W.BIN}.'
        if s.get('Recorded'):
            line += ' To take it back: Rewind..., on the Collection tab.'
        text = ''
        if left:
            text = f"{'This was' if len(left) == 1 else f'These {len(left):,} were'} left as {'it was' if len(left) == 1 else 'they were'}:\n" + '\n'.join(f'{a}: {b}' for a, b in left[:12]) + (f'\nand {len(left) - 12:,} more' if len(left) > 12 else '')
        return line, text

    def finished(self, job, s):
        line, text = self.what_was_done(job, s)
        made = [p for p in s.get('Made') or [] if C.same_path(os.path.dirname(p), self.here or '')]
        self.known.again()
        self.say_done(line)
        if job['What'] == 'folder' and s.get('Made'):
            self.go(s['Made'][0])
        elif self.here is not None:
            self.pick = os.path.basename(made[0]) if made else self.pick
            self.again()
        self.told = bool(line)
        self.state()
        if text:
            askwin.showwarning('Files', text, parent=self.w)

    def say_done(self, text):
        """The line below the list, in the place of how much room there is."""
        self.does.configure(text=text)
        self.told = bool(text) and not self.app.files_job
        self.place_line()

    def place_line(self):
        x, y, right = self.line
        going = bool(self.app.files_job)
        if self.does.cget('text'):
            self.does.place(x=x, y=y, width=right - x - 134 - (76 if going else 0), height=20)
            self.does.lift()
        else:
            self.does.place_forget()
        if going:
            self.halt.configure(state='normal') if not self.halt.winfo_ismapped() else None
            self.halt.place(x=right - 134 - 70, y=y - 1, width=70, height=22)
            self.halt.lift()
        else:
            self.halt.place_forget()

    # ---- the menu of the right mouse button
    def menu(self, e):
        i = self.table.identify_row(e.y)
        if i and i not in self.table.selection():
            self.table.selection_set(i)
            self.table.focus(i)
        elif not i:
            self.table.selection_set(())
        self.table.focus_set()
        self.state()
        T, got, free = self.app.theme, self.chosen(), not self.app.files_job
        m = self.app.tk.Menu(self.w, tearoff=0, font=self.app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], disabledforeground=T['Muted'])
        some, here = bool(got and self.here), bool(self.here)
        for x in (('Open', '', self.open, len(got) == 1), (OWN, '', self.to_system, True), None, ('Copy', 'Ctrl+C', lambda: self.take_up('copy'), some), ('Cut', 'Ctrl+X', lambda: self.take_up('move'), some),
                  ('Paste', 'Ctrl+V', self.put_down, here and free and bool(self.app.files_clip)), ('Copy to...', '', lambda: self.to_folder('copy'), some and free),
                  ('Move to...', '', lambda: self.to_folder('move'), some and free), None, ('Rename...', 'F2', self.rename, here and free and len(got) == 1), ('Delete...', 'Del', self.delete, some and free),
                  ('New folder', '', self.new_folder, here and free)):
            if x is None:
                m.add_separator()
            else:
                m.add_command(label=x[0], accelerator=x[1], command=x[2], state='normal' if x[3] else 'disabled')
        self.last_menu = m
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()


def name_or_count(ps):
    return W.name_of(ps[0]) if len(ps) == 1 else f'these {len(ps):,} things'
