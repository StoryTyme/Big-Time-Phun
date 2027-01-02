"""A game of the cover wall on its own, big: the box taken off the shelf. Its box art, what is known of it, which of your devices have it, and
the two choices of the wall (Always keep, Always send to...). You can try it out from here too (testgame.py). It always shows the game that is picked on the wall: Next picks the next one there.
"""
import io
import math
import os
import threading
import time
import webbrowser
import zipfile

from . import common as C
from . import coverwall as W
from . import known as K
from . import look as L
from . import nextup as N
from . import pickwin as PW
from . import getcore as GC
from . import testgame as TG

WIDE, HIGH, LEAST = 940, 670, (800, 624)
BIGGER = 1.5                # a picture is made bigger than it is by no more than this
CHOICES, TRY = 112, 106     # how high those parts are, above the buttons
STAR = ('.....#.....', '.....#.....', '....###....', '....###....', '###########', '.#########.', '..#######..', '..#######..', '.####.####.', '.##.....##.')
SHADOW = '#06020b'
SIZES = (19, 18, 17, 16, 15, 14, 13, 12, 11, 10, 9)   # of the facts: as big as there is room for


def steps(wall, r):
    """(which one it is, of how many, the name of its shelf; '' on the wall of boxes), or None when it isn't there now."""
    if wall.layout.get() == W.WALL:
        name, rows = '', wall.wall
    else:
        where = wall.find_row(r)
        if not where:
            return None
        name, rows = wall.groups[where[0]]
    i = next((i for i, x in enumerate(rows) if x is r), None)
    return None if i is None else (i + 1, len(rows), name)


class Box:
    def __init__(self, wall):
        app, tk, T = wall.app, wall.app.tk, wall.T
        self.wall, self.app, self.T, self.r, self.raw, self.asking, self.shot, self.size, self.keeps = wall, app, T, None, None, 0, None, None, []
        self.busy, self.room = False, None
        self.letters, self.told = 11, None   # how big the facts are written, and what they are
        self.alive = True   # (asked beside the window too)
        self.w = w = tk.Toplevel(wall.w, bg=T['Surface'])
        w.bind('<Destroy>', lambda e: e.widget is w and setattr(self, 'alive', False))
        w.withdraw()
        over = wall.w
        W_, H_ = min(WIDE, w.winfo_screenwidth() - 20), min(HIGH, w.winfo_screenheight() - 90)
        x = max(w.winfo_vrootx(), over.winfo_rootx() + (over.winfo_width() - W_) // 2)
        w.geometry(f'{W_}x{H_}+{x}+{max(0, min(over.winfo_rooty() + 20, w.winfo_screenheight() - H_ - 80))}')
        w.minsize(min(LEAST[0], W_), min(LEAST[1], H_))
        w.transient(over)
        self.c = tk.Canvas(w, bg=T['Surface'], highlightthickness=0, bd=0, xscrollincrement=1, yscrollincrement=1)
        self.aside, self.seen, self.come = None, (0, 0), None   # (gliding in: how far it is from its place; what the canvas shows; the way the next one comes from)
        self.c.bind('<Button-1>', lambda e: self.shot is not None and self.picture(None))
        self.name = tk.Label(w, font=app.look.big(18), fg=T['Gold'], bg=T['Surface'], anchor='w', justify='left', bd=0, padx=0)
        self.facts = f = tk.Text(w, font=app.font, bg=T['Surface'], fg=T['Text'], relief='flat', bd=0, highlightthickness=0, wrap='word', padx=0, pady=0, spacing3=6, cursor='arrow',
                                 selectbackground=T['Border'], selectforeground=T['Text'], state='disabled')
        f.tag_configure('what', foreground=T['Muted'])
        f.tag_configure('head', foreground=T['Gold'], font=app.head, spacing1=8, spacing3=5)
        f.tag_configure('good', foreground=T['Good'])
        b = app.button
        self.try_head = tk.Label(w, text='Try it out', font=app.head, fg=T['Gold'], bg=T['Surface'], anchor='w', bd=0, padx=0)
        self.play = b(w, 'Test this game', 0, 0, 10, 28, command=self.on_play)
        app.hover_tip(self.play, 'Starts it right away, in a folder for trying out: your saves and settings are not used or changed.')
        self.check = b(w, 'Does it start?', 0, 0, 10, 28, command=self.on_check)
        app.hover_tip(self.check, 'Runs the first 15 seconds as fast as it goes, and shows you a picture of the screen.\nGood for a hack you just made: it says that it starts, not that all of it works.')
        self.with_ = b(w, 'With...', 0, 0, 10, 28, command=self.on_with)
        app.hover_tip(self.with_, 'What it is played with: the cores your RetroArch has for this system, or another program.')
        self.try_note = tk.Label(w, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='nw', justify='left', bd=0, padx=0, pady=0)
        self.head = tk.Label(w, text='Your choices for this game', font=app.head, fg=T['Gold'], bg=T['Surface'], anchor='w', bd=0, padx=0)
        self.keep = tk.Checkbutton(w, text='Always keep', variable=wall.keep, command=wall.on_keep, font=app.font, anchor='w', fg=T['Text'], bg=T['Surface'], activebackground=T['Surface'],
                                   activeforeground=T['Text'], selectcolor=T['Input'], disabledforeground=T['Muted'], bd=0, highlightthickness=0)
        self.keep_note = tk.Label(w, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w')
        self.send = b(w, 'Always send to...', 0, 0, 10, 28, command=lambda: wall.on_send(self.send))
        self.send_note = tk.Label(w, text='Devices that always get it.', font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w')
        self.back = b(w, '\u2039 Previous', 0, 0, 10, 28, command=lambda: wall.walk(-1, 0))
        self.next = b(w, 'Next \u203a', 0, 0, 10, 28, command=lambda: wall.walk(1, 0))
        self.where = tk.Label(w, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w')
        self.file = b(w, 'Show the file', 0, 0, 10, 28, command=wall.on_file)
        app.hover_tip(self.file, 'Opens its folder in the Files window, with this game picked.')
        self.hacks = b(w, 'Hacks...', 0, 0, 10, 28, command=self.on_hacks)
        app.hover_tip(self.hacks, 'Are there ROM hacks of this game? Searches for its name on a hack site, in your browser.')
        self.shut = b(w, 'Put it back', 0, 0, 10, 28, command=self.close)
        for e, k in (('<Left>', (-1, 0)), ('<Right>', (1, 0)), ('<Up>', (0, -1)), ('<Down>', (0, 1))):
            w.bind(e, lambda e, k=k: (wall.walk(*k), 'break')[1])
        w.bind('<Escape>', lambda e: (self.close(), 'break')[1])
        w.bind('<Configure>', lambda e: e.widget is w and self.place())
        w.protocol('WM_DELETE_WINDOW', self.close)
        self.show(wall.sel)
        w.deiconify()
        w.lift()
        w.update_idletasks()
        self.place()
        w.focus_set()

    def close(self):
        self.w.destroy()
        self.wall.c.focus_set()

    @property
    def closed(self):
        return not self.alive

    # ---- a game
    def show(self, r):
        """Another game: its name at once, its picture and facts when they are there (the wall gives those)."""
        if r is None or r is self.r:
            return
        self.r = r
        self.come, self.wall.way = self.wall.way if self.wall.moving() else None, (0, 0)
        self.asking += 1
        n, name = self.asking, C.readable(r['Game'])
        self.w.title(name)
        self.name.configure(text=name)
        self.write([('System', r['System'], ''), ('Region', r['Region'], ''), ('Genre', r['Genre'], ''), ('Rated', r['Rating'] and f"{r['Rating']} of 5", '')], None)
        at = steps(self.wall, r)
        self.app.enable(self.back, bool(at) and at[0] > 1)
        self.app.enable(self.next, bool(at) and at[0] < at[1])
        self.where_text = f'{at[0]:,} of {at[1]:,}' + (f' on the {at[2]} shelf' if at[2] else '') if at else ''
        self.say('')
        self.sync()
        self.shot = None
        self.c.configure(cursor='')
        self.show_try()
        art = r['Art'][0] if r['Art'] and r['Art'][0] not in self.wall.bad else None
        if not art:
            self.raw = None
            self.draw()
            self.place()
            return
        box = []

        def work():
            try:
                with open(art, 'rb') as f:
                    data = f.read()
                Image = self.app.pillow()[0]
                box.append(Image.open(io.BytesIO(data)).convert('RGBA') if Image else data)
            except Exception:   # (not a picture after all)
                box.append(None)

        def look():
            if n != self.asking or not self.w.winfo_exists():
                return
            if not box:
                self.w.after(15, look)
                return
            self.raw = box[0]
            self.draw()
        threading.Thread(target=work, daemon=True).start()
        self.w.after(5, look)
        self.place()

    @staticmethod
    def about(wall, r, path, rows):
        """(beside the window) What the wall found, and more: its file, and each device you have."""
        rows = [(a, t, how) for a, t, how in rows if t and a in ('System', 'Made for', 'Also called', 'Region', 'Genre', 'Rated', 'Cold storage')]
        if r['Genre'] and r['Year']:   # (the genre and the year on a line of their own)
            at = next((i for i, x in enumerate(rows) if x[0] == 'Genre'), None)
            if at is not None:
                rows[at:at + 1] = [('Genre', r['Genre'], ''), ('Year', r['Year'], '')]
        try:
            rows.append(('File', f'{os.path.basename(path)}, {PW.size_text(os.path.getsize(path))}', ''))
        except OSError:
            rows.append(('File', f'{os.path.basename(path)}: it is not there any more', ''))
        on, name = {dev for dev, games in wall.known.devices_with(r['System']) if K.key(os.path.basename(path)) in games}, []
        there = {dev: os.path.isdir(p) for dev, p, _ in wall.known.devices}
        for dev in sorted({*there, *(d['Name'] for d in wall.saved())}, key=str.lower):
            name.append((dev, 'on it' if dev in on else 'not on it' if there.get(dev) else 'not plugged in' if dev in there else 'over Wi-Fi: not looked at', dev in on))
        return rows, name

    def known(self, r, got):
        """What the wall found out for it."""
        if r is self.r and got:
            self.write(*got)

    def write(self, rows, devices):
        """The facts, as big as there is room for. Until its devices are known they stay as they were, so the letters don't jump."""
        self.told = rows, devices
        self.fit()

    def fit(self):
        if not self.told:
            return
        f, (rows, devices), room = self.facts, self.told, self.room
        if room and f.winfo_width() != room[0]:
            f.update_idletasks()

        def fits(n):
            self.put(rows, devices, n)
            return not room or int(f.tk.call(f._w, 'count', '-update', '-ypixels', '1.0', 'end')) <= room[1]   # (count() gives a number or a tuple, by the Python)
        i = SIZES.index(self.letters)
        if fits(SIZES[i]):
            while devices is not None and room and i and fits(SIZES[i - 1]):
                i -= 1
        else:
            while i < len(SIZES) - 1:
                i += 1
                if fits(SIZES[i]):
                    break
        if self.letters != SIZES[i] or self.put_at != SIZES[i]:
            self.letters = SIZES[i]
            self.put(rows, devices, SIZES[i])

    def put(self, rows, devices, n):
        """Writes the facts in letters of that size."""
        f, T, look, plain = self.facts, self.T, self.app.look, self.app.font[0]
        self.put_at, self.dot = n, 2 if n < 17 else 3
        f.configure(font=(plain, look.size(n)))
        f.tag_configure('row', lmargin2=n * 9, tabs=(n * 9,))
        f.tag_configure('device', font=(plain, look.size(max(9, n - 2))), lmargin2=n * 14, tabs=(n * 14,), spacing3=4)
        f.configure(state='normal')
        f.delete('1.0', 'end')
        for what, text, _ in rows:
            if not text:
                continue
            f.insert('end', what + '\t', ('what', 'row'))
            if what == 'Rated':
                f.window_create('end', window=self.stars(text), align='center')
                f.insert('end', '  ', 'row')
            f.insert('end', C.readable(text) + '\n', 'row')
        if devices:
            f.insert('end', 'On your devices\n', 'head')
            for name, text, on in devices:
                f.insert('end', f'{name}\t', 'device')
                f.insert('end', ('\u2713 ' if on else '') + text + '\n', ('device', 'good' if on else 'what'))
        f.configure(state='disabled')

    def stars(self, text):
        """Five stars, as far filled as the rating ('4.5 of 5')."""
        try:
            full = float(text.split()[0].replace(',', '.'))
        except ValueError:
            full = 0
        d = self.dot   # (one of its big pixels)
        c = self.app.tk.Canvas(self.facts, width=5 * 12 * d + 5, height=10 * d, bg=self.T['Surface'], highlightthickness=0, bd=0)
        for i in range(5):
            for y, row in enumerate(STAR):
                for x, k in enumerate(row):
                    if k == '#':
                        c.create_rectangle(i * 12 * d + x * d, y * d, i * 12 * d + x * d + d, y * d + d, width=0, fill=self.T['Gold'] if i * 11 + x < full * 11 else self.T['Border'])
        return c

    def sync(self):
        """The tick and the button, as the wall has them now."""
        r, w = self.r, self.wall
        by, hack = w.kept_by, r['Type'] == 'Hack'
        self.keep.configure(state=w.keep_box['state'])
        self.keep_note.configure(text='Not for hacks: your always-keep list is for games.' if hack else f"'{by}' on your always-keep list keeps it already." if by else
                                 'Your rules never leave it out, whatever kind of game it is.')
        self.send.configure(text=w.send['text'])

    def say(self, text):
        self.where.configure(text=text or self.where_text, fg=self.T['Good'] if text else self.T['Muted'])

    # ---- where everything goes
    def place(self):
        W_, H_ = max(self.w.winfo_width(), 400), max(self.w.winfo_height(), 300)
        foot, left = H_ - 40, round((W_ - 24) * .47)
        x, wide = 12 + left + 20, W_ - 12 - left - 20 - 14
        look, text = self.app.look, self.name.cget('text')
        fonts = [(look.big(12)[0], -33), look.big(18)] if look.pixels else [look.big(26), look.big(22), look.big(18)]
        self.name.configure(wraplength=wide, font=next((f for f in fonts[:-1] if self.wall.biggest(text, wide - 8, self.wall.line(f), [f])), fonts[-1]))   # (bigger when it stays on one line)
        self.name.place(x=x, y=14, width=wide)
        top = 14 + self.name.winfo_reqheight() + 10
        y = foot - 10 - CHOICES - TRY
        room = wide, max(40, y - top - 8)
        self.facts.place(x=x, y=top, width=room[0], height=room[1])
        if room != self.room:
            self.room = room
            self.fit()
        self.try_head.place(x=x, y=y, width=wide, height=20)
        each = min(150, (wide - 12) // 3)
        for i, b in enumerate((self.play, self.check, self.with_)):
            b.place(x=x + i * (each + 6), y=y + 26, width=each, height=28)
        self.try_note.place(x=x, y=y + 59, width=wide, height=38)
        self.try_note.configure(wraplength=wide)
        y += TRY
        self.head.place(x=x, y=y, width=wide, height=20)
        self.keep.place(x=x - 3, y=y + 24, width=wide, height=22)
        self.keep_note.place(x=x + 18, y=y + 45, width=wide - 18, height=20)
        self.send.place(x=x, y=y + 76, width=190, height=28)
        self.send_note.place(x=x + 200, y=y + 76, width=max(10, wide - 200), height=28)
        self.back.place(x=12, y=foot, width=100, height=28)
        self.next.place(x=118, y=foot, width=100, height=28)
        self.shut.place(x=W_ - 12 - 120, y=foot, width=120, height=28)
        self.file.place(x=W_ - 12 - 246, y=foot, width=120, height=28)
        self.hacks.place(x=W_ - 12 - 342, y=foot, width=90, height=28)
        self.where.place(x=230, y=foot, width=max(10, W_ - 12 - 342 - 8 - 230), height=28)
        size = left + 12, foot - 10
        if size != self.size:
            self.size = size
            self.c.place(x=0, y=0, width=size[0], height=size[1])
            self.draw()

    def draw(self):
        """Its box, or the picture of a try, with a soft shadow."""
        if not self.size:
            return
        c, T, (W_, H_) = self.c, self.T, self.size
        Image, ImageTk = self.app.pillow()
        c.delete('all')
        raw, low = (self.shot, 26) if self.shot is not None else (self.raw, 0)
        most, p, label, im = (W_ - 40, H_ - 44 - low), None, None, None
        try:
            if isinstance(raw, bytes):
                p = self.app.tk.PhotoImage(master=self.w, data=raw)
                z, s = W.whole_steps(p.width(), p.height(), most)
                p = (p.zoom(z) if z > 1 else p).subsample(s)
            elif raw is not None:
                s = min(most[0] / raw.width, most[1] / raw.height, 99 if self.shot is not None else BIGGER)
                im = raw.resize((max(1, round(raw.width * s)), max(1, round(raw.height * s))), Image.NEAREST if self.shot is not None else Image.LANCZOS)
                p = ImageTk.PhotoImage(im, master=self.w)
        except Exception:   # (a picture that can't be shown)
            p = None
        if p is None:
            h = min(most[1], round(most[0] / W.CART), 480)
            p, label = self.wall.shell(round(h * W.CART), h)
        wide, high = p.width(), p.height()
        x, y = (W_ - wide) // 2, (H_ - high - low) // 2
        u = max(2, round(wide / 32))   # (one of the big pixels of the cartridge: its end is narrower)
        parts = [(x, y, x + wide, y + high)] if not label else [(x, y, x + wide, y + high - 4 * u), (x + 3 * u, y, x + wide - 3 * u, y + high)]
        self.keeps = [p]
        if self.come and any(self.come):
            self.glide_in(*self.come)
        self.come = None
        if Image:
            from PIL import ImageFilter
            dark = Image.new('L', (W_, H_), 0)
            for a in parts:
                dark.paste(185, (a[0] + 4, a[1] + 11, a[2] + 4, a[3] + 11))
            back = Image.new('RGB', (W_, H_), T['Surface'])
            back.paste(Image.new('RGB', (W_, H_), SHADOW), (0, 0), dark.filter(ImageFilter.GaussianBlur(10)))
            self.keeps.append(ImageTk.PhotoImage(back, master=self.w))
            c.create_image(0, 0, image=self.keeps[1], anchor='nw')
        else:
            for a in parts:
                c.create_rectangle(a[0] + 6, a[1] + 8, a[2] + 6, a[3] + 8, fill=L.blend(T['Surface'], SHADOW, .7), width=0)
        c.create_image(x, y, image=p, anchor='nw')
        if low:
            c.create_text(W_ // 2, y + high + 24, text='Press the picture to see the box again', font=self.app.font, fill=T['Muted'])
        if label:
            x0, y0, x1, y1 = label
            look, text, room = self.app.look, C.readable(self.r['Game']), (x1 - x0 - 20, y1 - y0 - 12)
            fonts = [(look.big(12)[0], -n) for n in (55, 44, 33, 22)] if look.pixels else [look.big(n) for n in (40, 34, 28, 24, 20, 17)]   # (pixel letters: in whole steps)
            f = self.wall.biggest(text, *room, fonts) or look.big(10)
            c.create_text(x + (x0 + x1) / 2, y + (y0 + y1) / 2, text=text, font=f, fill=T['Text'], width=room[0], justify='center')

    def glide_in(self, across, down):
        """The next one on the shelf comes from that side."""
        new, self.aside = self.aside is None, [-90.0 * across, -60.0 * down, time.perf_counter()]
        self.look_at(*self.aside[:2])
        if new:
            self.w.after(5, self.glide)

    def look_at(self, x, y):
        x, y = round(x), round(y)
        self.c.xview_scroll(x - self.seen[0], 'units')
        self.c.yview_scroll(y - self.seen[1], 'units')
        self.seen = x, y

    def glide(self):
        if self.closed:
            return
        x, y, then = self.aside
        now = time.perf_counter()
        part = math.exp((then - now) / .06)
        x, y = x * part, y * part
        if max(abs(x), abs(y)) < 1:
            self.aside = None
            self.look_at(0, 0)
            return
        self.aside = [x, y, now]
        self.look_at(x, y)
        self.w.after(5, self.glide)

    # ---- trying it out
    def picture(self, got):
        """Shows the picture of a try instead of the box; None: the box again."""
        self.shot = got
        self.c.configure(cursor='hand2' if got is not None else '')
        self.draw()

    def system(self):
        """The system of this game, as the emulators are kept: 'MD', '32X', 'FBNEO'..."""
        places = self.wall.places(self.r)
        return places[0]['Name'] if places else N.system_of(self.r['System']) or ''

    def retro(self, again=False):
        """The RetroArch there is, looked for once."""
        if again or not hasattr(self.app, 'retroarch'):
            self.app.retroarch = TG.find_retroarch(self.app.settings.get('RetroArch') or '')
        return self.app.retroarch

    def player(self):
        """(the other program chosen for this system or '', the core to use or '')"""
        s, system = self.app.settings, self.system()
        other = (s.get('TryOther') or {}).get(system) or ''
        return (other, '') if other and os.path.exists(other) else ('', next(iter(TG.cores_for(self.retro(), system, (s.get('TryCore') or {}).get(system) or '')), ''))

    def show_try(self):
        other, core = self.player()
        name = self.program(other) if other else TG.name_of(self.retro(), core) if core else ''
        self.with_.configure(text=f'With: {name}' if name and len(name) < 15 else 'With...')
        for b in (self.play, self.check):
            self.app.enable(b, not self.busy and not (b is self.check and bool(other)))
        if not self.busy:
            self.say_try(f"With {name}{'' if other else ' in RetroArch'}. Your saves and settings stay as they are." if name else
                         'This needs RetroArch, a free program that plays games.' if not self.retro() else 'Your RetroArch has nothing for this system yet. Test this game tells you what it needs.')

    @staticmethod
    def program(path):
        return os.path.splitext(os.path.basename(path))[0]

    def say_try(self, text, how='Muted'):
        self.try_note.configure(text=text, fg=self.T[how])

    def on_hacks(self):
        """Its hacks on other sites: by its English name too, when it has another one here."""
        from . import altnames as AN
        from . import hackfind as H
        from .findhackwin import look_menu
        r = self.r
        got = AN.look(r['System'], r['Name'], r['Game'], region=r['Region'])
        self.last_menu = look_menu(self.app, self.w, self.hacks, H.look_on(*([got[1]] if got and got[0] and len(got) > 1 else []), r['Game']),
                                   (r['Game'], r['System'], '' if r['Type'] == 'Hack' else self.wall.path(r)))

    def on_with(self):
        """What it is played with."""
        s, T, system, ra = self.app.settings, self.T, self.system(), self.retro()
        other, core = self.player()
        m = self.app.tk.Menu(self.w, tearoff=0, font=self.app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], disabledforeground=T['Muted'],
                             selectcolor=T['Gold'])
        self.chosen = self.app.tk.StringVar(value=other or core)
        for c in TG.cores_for(ra, system):
            m.add_radiobutton(label=f'{TG.name_of(ra, c)} (RetroArch)', value=c, variable=self.chosen, command=lambda c=c: self.use(system, core=c))
        if other:
            m.add_radiobutton(label=self.program(other), value=other, variable=self.chosen, command=lambda: self.use(system, other=other))
        if other or core:
            m.add_separator()
        m.add_command(label='Another program...', command=lambda: self.pick_program(system))
        m.add_command(label='Choose RetroArch...' if not ra else 'Another RetroArch...', command=self.pick_retroarch)
        self.last_menu = m
        try:
            m.tk_popup(self.with_.winfo_rootx(), self.with_.winfo_rooty() + self.with_.winfo_height())
        finally:
            m.grab_release()

    def use(self, system, core='', other=''):
        """What this system is played with from now on."""
        s = self.app.settings
        for key, value in (('TryCore', core), ('TryOther', other)):
            new = {k: v for k, v in (s.get(key) or {}).items() if k != system or key == 'TryCore' and not value}
            s[key] = dict(new, **{system: value}) if value else new
        self.app.save_settings()
        self.show_try()

    def _browse(self, title):
        from . import pickwin
        kinds = [('Programs', '*.exe')] if C.IS_WINDOWS else []
        return pickwin.askopenfilename(parent=self.w, title=title, filetypes=kinds + [('All files', '*.*')], initialdir=os.environ.get('ProgramFiles', 'C:/') if C.IS_WINDOWS else '/Applications' if C.IS_MAC else '/usr/bin')

    def pick_program(self, system):
        p = self._browse('The program that plays these games')
        if p:
            self.use(system, other=p)

    def pick_retroarch(self):
        p = self._browse('Your RetroArch')
        if p:
            self.app.settings['RetroArch'] = p
            self.app.save_settings()
            self.retro(True)
            self.show_try()

    def missing(self, e):
        """Something is needed first: say what, and help with it."""
        from . import askwin
        if e.what == 'program':
            got = askwin.ask_which('Try it out', "These tools start games in RetroArch, a free program that plays games of nearly every system. It was not found on this computer.\n\n"
                                   'Have it already? Show where it is. Otherwise get it from its website, and come back here.', 'Choose RetroArch...', 'Open its website', parent=self.w)
            if got == 'Choose RetroArch...':
                self.pick_retroarch()
            elif got:
                webbrowser.open(TG.HELP)
        elif e.what == 'core' and GC.can(self.retro(), self.system()):
            ra, core = self.retro(), GC.can(self.retro(), self.system())
            name = TG.name_of(ra, core)
            got = askwin.ask_which('Try it out', f"Your RetroArch has no core for this system yet. {name} plays it.\n\nGet it now? It comes from RetroArch's own server (buildbot.libretro.com) "
                                   f"and goes in its folder for cores, as when you get it in RetroArch. It is their newest test build{', free for your own use only' if core in GC.NOT_SOLD else ''}.",
                                   'Get it', 'Another program...', parent=self.w)
            if got == 'Get it':
                self.get_core(ra, core, name)
            elif got:
                self.pick_program(self.system())
        elif e.what == 'core':
            if askwin.askyesno('Try it out', f'{e}\n\nDo you have another program for it? Press Yes to choose it.', parent=self.w):
                self.pick_program(self.system())
        elif str(e):
            self.app.message(str(e), 'Try it out', 'warning')

    def get_core(self, ra, core, name):
        """Fetches a core for RetroArch, beside the window."""
        out, at, self.busy = [], [0, 0], True
        self.show_try()

        def work():
            try:
                out.append(GC.get(ra, core, lambda done, size: at.__setitem__(slice(None), (done, size)), lambda: self.closed))
            except TG.NotNow as e:
                out.append(e)
            except Exception as e:
                out.append(TG.NotNow(f'{name} could not be fetched: {e}'))

        def look():
            if self.closed:
                return
            if not out:
                self.say_try(f'Getting {name}...' + (f' {100 * at[0] // at[1]}%' if at[1] else ''), 'Info')
                self.w.after(100, look)
                return
            self.ready()
            if isinstance(out[0], TG.NotNow):
                self.say_try(str(out[0]), 'Danger')
            else:
                self.say_try(f'{name} is there. Press Test this game.', 'Good')
        threading.Thread(target=work, daemon=True).start()
        look()

    def on_play(self):
        self.begin(False)

    def on_check(self):
        self.begin(True)

    def begin(self, check):
        """Starts it, or checks whether it starts; beside the window, as unpacking can take a while."""
        if self.busy:
            return
        system, (other, core), ra, r = self.system(), self.player(), self.retro(True), self.r
        path, out, n = self.wall.path(r), [], self.asking
        if not other and not (ra and core):
            self.missing(TG.NotNow('', 'program') if not ra else TG.NotNow(TG.missing_core(ra, system), 'core'))
            return
        self.busy = True
        self.show_try()
        self.say_try('Running the first 15 seconds...' if check else 'Getting it ready...', 'Info')
        gone = lambda: self.closed or check and n != self.asking

        def work():
            try:
                if check:
                    out.append(TG.check(path, system, ra, stop=gone, core='' if not (self.app.settings.get('TryCore') or {}).get(system) else core))
                else:
                    out.append(TG.start(path, system, ra, core, other, stop=gone))
            except TG.NotNow as e:
                out.append(e)
            except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as e:
                out.append(TG.NotNow(f'This game could not be started: {e}'))

        def look():
            if self.closed:
                return
            if not out:
                self.w.after(60, look)
                return
            got = out[0]
            if isinstance(got, TG.NotNow):
                self.ready()
                self.missing(got)
            elif check:
                self.ready()
                if n == self.asking:
                    self.checked(*got, ra)
            else:
                self.say_try('It runs in a window of its own. Close that one to go on here.', 'Good')
                quick, watch = [], None
                watch = TG.Watch(got, quick.append)

                def ends():
                    if self.closed:
                        return
                    if watch.is_alive():
                        self.w.after(200, ends)
                        return
                    self.ready()
                    if quick and n == self.asking:
                        self.say_try(f"It closed right away{': ' + quick[0] if quick[0] else ''}. Try it with something else: press With...", 'Danger')
                ends()
        threading.Thread(target=work, daemon=True).start()
        self.w.after(60, look)

    def ready(self):
        self.busy = False
        self.show_try()

    def checked(self, data, core, text, ra):
        """What came of the check."""
        if not data:
            if text:
                self.say_try(C.readable(text), 'Danger')
            return
        Image = self.app.pillow()[0]
        try:
            got = Image.open(io.BytesIO(data)).convert('RGB') if Image else data
        except Exception:
            self.say_try('It ran, but the picture of it could not be read.', 'Danger')
            return
        self.picture(got)
        name = TG.name_of(ra, core)
        if Image and TG.one_colour(got):
            self.say_try(f'It ran for 15 seconds, but the screen is empty. Look for yourself: Test this game. ({name})', 'Gold')
        else:
            self.say_try(f'It starts. This is what you see after 15 seconds, with {name}.', 'Good')
