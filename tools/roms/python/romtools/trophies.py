"""The trophy case: the button "How Boffo are you?" on the poster, which sparkles when there is something new behind it, and the window
it opens. What the badges are and which ones are earned is in badges.py."""
import os
import random
import re
import threading
import time

from . import badges as BD
from . import chime
from . import marquee

TITLE = 'How Boffo are you?'
SEEN = os.path.join(BD.HOME, 'seen.json')        # what the case looked like the last time it was opened
LIT, DIM, HOLLOW, EDGE = '#f4ecff', '#8a75b0', '#463066', '#0b0415'
SPARKS = ('#ffffff', '#ffd23f', '#4de8ff', '#ff8cf0', '#7de84a')
CODE = ['Up', 'Up', 'Down', 'Down', 'Left', 'Right', 'Left', 'Right', 'b', 'a']


def rows_of(text):
    return text.split() if isinstance(text, str) else list(text)


def picture(app, name, rows, zoom, dark=None):
    """A badge (or the crown) as a picture, each of its pixels zoom wide, with a dark edge around it. dark: all in that one colour."""
    made = app.__dict__.setdefault('badge_pictures', {})
    if (name, zoom, dark) not in made:
        rows = rows_of(rows)
        wide, high = len(rows[0]), len(rows)
        made[name, zoom, dark] = p = app.tk.PhotoImage(master=app.root, width=(wide + 2) * zoom, height=(high + 2) * zoom)

        def there(i, j):
            return 0 <= j < high and 0 <= i < wide and rows[j][i] != '.'
        for j in range(-1, high + 1):
            for i in range(-1, wide + 1):
                c = (dark or BD.PALETTE[rows[j][i]]) if there(i, j) else EDGE if any(there(i + a, j + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) else None
                if c:
                    p.put(c, to=((i + 1) * zoom, (j + 1) * zoom, (i + 2) * zoom, (j + 2) * zoom))
    return made[name, zoom, dark]


def crown(app, zoom, level):
    return picture(app, 'jewels', BD.JEWELS, zoom) if level == 2 else picture(app, 'crown', BD.CROWN, zoom)


def seen():
    from .board import read
    x = read(SEEN).get('Seen')
    return {n for n in x if isinstance(n, str)} if isinstance(x, list) else None


def words(names):
    names = [BD.NAMES[n] for n in names]
    if len(names) == 1:
        return f"Badge earned: {names[0]}{'' if names[0][-1] in '!?' else '!'}"
    return f"{len(names)} badges earned: " + (', '.join(names) if len(names) < 4 else ', '.join(names[:3]) + ' and more')


class CaseButton:
    """The button on the poster. It also keeps an eye on the badges: a new one gets a tune, a line at the bottom of the window, and
    sparks around the button until the case is opened. Never a window of its own accord."""
    X, Y, WIDE, HIGH = 13, 570, 149, 18          # inside the poster's border: left of it and below it that is the frame
    LINE, SOFT = '#d6ba93', '#8a775a'            # the gold of that border

    def __init__(self, app):
        self.app, self.known, self.seen, self.sparks, self.win, self.looking, self.over = app, set(BD.earned()), seen(), 0, None, False, False
        self.canvas = c = app.tk.Canvas(app.root, width=self.WIDE, height=self.HIGH, bg='#08090b', highlightthickness=0, bd=0, cursor='hand2')
        c.place(x=self.X, y=self.Y, width=self.WIDE, height=self.HIGH)
        c.bind('<Button-1>', lambda e: self.open())
        c.bind('<Enter>', lambda e: self.hover(True), add='+')
        c.bind('<Leave>', lambda e: self.hover(False), add='+')
        app.hover_tip(c, 'Your trophy case: the badges you have, and how to earn the others.')
        self.draw()
        app.root.after(1500, self.look)
        app.root.after(2000, self.watch)
        app.root.after(700, self.sparkle)

    def hover(self, on):
        self.over = on
        self.draw()

    def new(self):
        """There is something in the case that was not seen yet (or nobody ever opened it)."""
        return self.seen is None or bool(self.known - self.seen)

    def draw(self):
        c, t, new, W, H = self.canvas, self.app.theme, self.new(), self.WIDE, self.HIGH
        c.delete('all')
        line = '#ffe2b3' if self.over else self.LINE
        own = self.app.custom_picture or not self.app.poster
        middle = 9 if own else 11
        if own:   # (no border to be part of: a frame of its own)
            c.create_rectangle(0, 0, W - 1, H - 1, outline=line)
        else:   # the poster shows through, and its double line goes around the button
            c.create_image(-self.X, -self.Y, image=self.app.poster, anchor='nw')
            for x0, y0, x1, y1, color in ((0, 0, W, 1, self.SOFT), (W - 1, 0, W, H, self.SOFT), (0, 2, W - 2, 4, line), (W - 4, 2, W - 2, H, line)):
                c.create_rectangle(x0, y0, x1, y1, fill=color, width=0)
        c.create_image(3, middle, image=crown(self.app, 1, BD.level(self.known)), anchor='w')
        c.create_text((W + 11) // 2, middle - 1, text=TITLE, font=self.app.head, fill='#ffd23f' if self.over else t['Blue'])
        for _ in range(7 if self.sparks and new else 0):   # (little stars, along the frame)
            x, y = random.choice([(random.randrange(3, W - 3), 2), (random.randrange(3, W - 3), 2), (W - 3, random.randrange(3, H - 3))])
            r, color = random.choice((1, 2, 3)), random.choice(SPARKS)
            c.create_line(x - r, y, x + r + 1, y, fill=color)
            c.create_line(x, y - r, x, y + r + 1, fill=color)

    def sparkle(self):
        """A burst of sparks, then a rest: seen, but never in the way."""
        if not self.canvas.winfo_exists():
            return
        if not self.new():
            self.sparks = 0
            self.app.root.after(1000, self.sparkle)
            return
        self.sparks = self.sparks - 1 if self.sparks else 14
        self.draw()
        self.app.root.after(110 if self.sparks else 3500, self.sparkle)

    def look(self):
        """Reads the collection for badges, in the background."""
        if self.looking:
            return
        self.looking, target = True, self.app.target.get().strip()

        def work():
            try:
                BD.look(target)
            finally:
                self.looking = False
        threading.Thread(target=work, daemon=True).start()

    def watch(self):
        """Badges that came since: from this window, a run, or hosting."""
        if not self.canvas.winfo_exists():
            return
        self.check()
        self.app.root.after(1500, self.watch)

    def check(self):
        if self.looking:   # (all that a look finds is told together)
            return
        have = BD.earned()
        new = [n for n in have if n not in self.known]
        if not new:
            return
        first, was = not self.known, BD.level(self.known)
        self.known |= set(new)
        now = BD.level(have)
        full = now > was
        if self.app.badge_sound.get() and not os.environ.get('ROMGUI_SNAPSHOT'):
            chime.play('full' if full else 'first' if first else 'badge')
        self.tell(words(new) if not full else 'Your trophy case is full: you wear the crown now, and there is a second page!' if now == 1 else
                  'Both pages are full: your crown has jewels now, and there is a new look!')
        if full and now == 2:
            self.app.more_looks()
        self.sparks = 0
        self.draw()
        if self.win and self.win.w.winfo_exists():
            self.win.refresh(new)
            self.mark_seen()

    def tell(self, text):
        """At the bottom of the window, after what a run said there (while one is going it says so in its log)."""
        a = self.app
        if a.runner and a.runner.running:
            return
        now = a.status.cget('text')
        if now in ('', 'Ready.') or 'adge' in now or now.startswith(('Your trophy case', 'Both pages')):
            a.status.configure(text=text)
            return
        for t in (text, 'New badges!' if 'badges' in text else 'New badge!', ''):   # (how the run went stays readable)
            if a.status_font.measure(f'{now}  {t}') < 519 or not t:
                a.status.configure(text=f'{now}  {t}' if t else now)
                return

    def mark_seen(self):
        from .board import write
        self.seen = set(self.known)
        try:
            os.makedirs(BD.HOME, exist_ok=True)
            write(SEEN, {'Seen': sorted(self.seen)})
        except OSError:
            pass   # (then it sparkles again the next time)
        self.draw()

    def open(self):
        self.check()
        fresh = self.known - (self.seen or set())
        if self.win and self.win.w.winfo_exists():
            self.win.w.lift()
        else:
            self.win = Case(self.app, fresh)
        self.mark_seen()


class BigButton:
    """A button with large letters in a colour of its own, in the middle of its frame."""
    def __init__(self, app, parent, text, x, y, w, h, color, command):
        self.app, self.text, self.w, self.h, self.color, self.command, self.over = app, text, w, h, color, command, False
        self.c = c = app.tk.Canvas(parent, bg=app.theme['Back'], highlightthickness=0, bd=0, cursor='hand2', takefocus=1)
        c.place(x=x, y=y, width=w, height=h)
        c.bind('<Button-1>', lambda e: command())
        for key in ('<Return>', '<space>'):
            c.bind(key, lambda e: command())
        for event, on in (('<Enter>', True), ('<Leave>', False), ('<FocusIn>', True), ('<FocusOut>', False)):
            c.bind(event, lambda e, on=on: self.draw(on))
        self.draw()

    def draw(self, over=None, text=None):
        self.over = self.over if over is None else over
        self.text = text or self.text
        self.c.delete('all')
        self.c.configure(bg=self.app.theme['Input' if self.over else 'Back'])
        self.c.create_rectangle(1, 1, self.w - 1, self.h - 1, outline=self.color, width=2)
        self.c.create_text(self.w // 2, self.h // 2 + (1 if self.app.look.pixels else 0), text=self.text, font=self.app.look.big(13), fill=self.color)


class Case:
    WIDE, HIGH = 676, 686
    COL, ROW, TOP = 90, 100, 88

    def __init__(self, app, fresh=()):
        self.app, self.T, self.fresh, self.list, self.keys, self.at = app, app.theme, set(fresh), False, [], None
        self.page = 2 if BD.full() and not self.fresh & set(BD.ORDER + BD.DOOR) else 1
        self.side = int(bool(self.fresh & set(BD.DOOR)))   # which of the two bonus shelves of the first page is in front
        tk, T = app.tk, self.T
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.withdraw()
        w.title(TITLE)
        w.resizable(False, False)
        w.transient(app.root)
        room, wide, high = marquee.around(app, w, self.WIDE, self.HIGH, 'HALL OF FAME')
        x = max(0, min(app.root.winfo_rootx() + (app.root.winfo_width() - wide) // 2, w.winfo_screenwidth() - wide - 10))
        y = max(0, min(app.root.winfo_rooty() - 40, w.winfo_screenheight() - high - 80))
        w.geometry(f'{wide}x{high}+{x}+{y}')
        self.c = c = tk.Canvas(room, bg=T['Surface'], highlightthickness=0, bd=0)
        c.place(x=0, y=0, width=self.WIDE, height=self.HIGH)
        self.sound = tk.Checkbutton(room, text='Play a tune', variable=app.badge_sound, command=app.save_settings, font=app.font, anchor='e', fg=T['Text'], bg=T['Surface'],
                                    activebackground=T['Surface'], activeforeground=T['Text'], selectcolor=T['Input'], bd=0, highlightthickness=0)
        self.sound.place(x=self.WIDE - 118, y=59, width=100, height=20)
        app.hover_tip(self.sound, 'A short tune when you earn a badge.')
        self.how = BigButton(app, room, 'How to be Boffo', self.WIDE - 332, self.HIGH - 60, 214, 38, T['Blue'], self.turn)
        self.close = BigButton(app, room, 'Close', self.WIDE - 108, self.HIGH - 60, 80, 38, T['Gold'], w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        w.bind('<Key>', self.typed)
        c.bind('<Motion>', self.moved)
        c.bind('<Button-1>', self.pressed)
        w.bind('<Prior>', lambda e: self.go(1))
        w.bind('<Next>', lambda e: self.go(2))
        self.show()
        w.deiconify()
        w.focus_set()
        self.flash(8)

    # -------------------------------------------------------------- the parts
    def show(self):
        c, T = self.c, self.T
        self.have = BD.earned()
        self.level = BD.level(self.have)
        self.page = self.page if self.level else 1
        two = self.page == 2
        self.order = BD.ORDER_2 if two else BD.ORDER[:BD.CORE] + (BD.DOOR if self.side else BD.ORDER[BD.CORE:])
        self.tabs = []
        n = BD.count_2(self.have) if two else BD.count(self.have)
        c.delete('all')
        c.create_text(18, 26, text=TITLE, font=self.app.look.big(14), fill=T['Blue'], anchor='w')
        c.create_text(self.WIDE - 18, 26, text=BD.rank(n, self.page), font=self.app.look.big(14), fill='#ffd23f', anchor='e')
        if self.level:
            from tkinter import font
            wide = font.Font(root=self.app.root, font=self.app.look.big(14)).measure(BD.rank(n, self.page))
            c.create_image(self.WIDE - 32 - wide, 26, image=crown(self.app, 2, self.level), anchor='e')
        x0, x1, y = 18, self.WIDE - 18, 46
        c.create_rectangle(x0, y, x1, y + 10, fill=T['Border'], width=0)
        if n:
            c.create_rectangle(x0, y, x0 + (x1 - x0) * n // BD.CORE, y + 10, fill=T['Gold'], width=0)
        for k in range(1, BD.CORE):
            x = x0 + (x1 - x0) * k // BD.CORE
            c.create_line(x, y, x, y + 10, fill=T['Surface'])
        text = (
            f'All {BD.CORE} badges! You wear the crown on every message board.' if n == BD.CORE else f'{n} of {BD.CORE} badges. All {BD.CORE} earn you the crown on every message board.')
        if two:
            text = f'All {n} badges! Your crown has jewels now.' if n == BD.CORE else f'{n} of {BD.CORE} badges. All {BD.CORE} set jewels in your crown.'
        c.create_text(18, 69, anchor='w', font=self.app.look.voice(text, self.app.font, self.WIDE - (260 if self.level else 150)), fill=T['Muted'], text=text)
        self.pages = []
        for k in (1, 2) if self.level else ():   # (the second page is a surprise)
            x, on = self.WIDE - 212 + k * 30, k == self.page
            c.create_rectangle(x, 60, x + 26, 78, fill=T['Border' if on else 'Input'], outline=T['Gold' if on else 'Border'])
            c.create_text(x + 13, 70, text=str(k), font=self.app.head, fill=T['Gold' if on else 'Text'])
            self.pages.append((x, x + 26, k))
        if self.level:
            c.create_text(self.WIDE - 190, 69, text='Page', font=self.app.font, fill=T['Muted'], anchor='e')
        self.spots = []
        (self.todo if self.list else self.shelves)()
        c.create_rectangle(18, self.HIGH - 70, self.WIDE - 18, self.HIGH - 12, fill=T['Input'], outline=T['Border'])
        last = max((n for n in self.have if n in self.order), key=lambda n: (self.have[n], n in self.fresh), default=None)
        self.tell(self.at if self.at in self.order else last or self.order[0], True)

    def words(self, name):
        """(what it is called, how to earn it), as far as that is told yet."""
        _, title, how, _ = BD.ABOUT[name]
        return ('???', 'A secret. Look around.') if name in BD.SECRET and name not in self.have else (title, how)

    def shelves(self):
        c, app, X, Y, W = self.c, self.app, (self.WIDE - 7 * self.COL) // 2, self.TOP, 7 * self.COL
        c.create_rectangle(X - 8, Y - 6, X + W + 7, Y + 5 * self.ROW + 5, fill='#5b3520', outline='#2a1509')
        c.create_rectangle(X - 4, Y - 2, X + W + 3, Y + 5 * self.ROW + 1, fill='#1a0d2b', width=0)
        two, done = self.page == 2, self.level == 2
        if not two:
            c.create_text(self.WIDE // 2, (Y + 5 * self.ROW + 5 + self.HIGH - 70) // 2, text='The bottom shelf is a bonus: not needed for the crown.', font=app.look.voice('.', app.font), fill=self.T['Muted'])
        for r, shelf in enumerate(BD.SHELVES_2 + ['The prize'] if two else BD.SHELVES):
            y = Y + r * self.ROW
            for k in range(26):   # (it gets lighter towards the shelf)
                f = 1 - k / 26
                c.create_line(X - 3, y + k + 14, X + W + 3, y + k + 14, fill='#%02x%02x%02x' % tuple(int(a + (b - a) * f) for a, b in zip((26, 13, 43), (110, 78, 24) if done and two and r == 4 else (64, 38, 104))))
            c.create_rectangle(X - 3, y - 1, X + W + 3, y + 14, fill='#3a2212', width=0)
            if r == 4 and not two:   # (two shelves in one place: a click turns it)
                at = X
                for side, text in enumerate((shelf, BD.AT_THE_DOOR)):
                    t = c.create_text(at + 9, y + 6, text=text, font=app.head, fill='#ffd9a8' if side == self.side else '#c79a72', anchor='w')
                    x1 = c.bbox(t)[2] + 8
                    if side == self.side:
                        c.tag_lower(c.create_rectangle(at, y - 1, x1, y + 14, fill='#6b3f20', outline='#a8683a'), t)
                    else:
                        c.tag_lower(c.create_rectangle(at, y - 1, x1, y + 14, fill='#3a2212', outline='#6b3f20'), t)
                        if any(n in self.fresh for n in (BD.DOOR if side else BD.ORDER[BD.CORE:])):
                            c.itemconfigure(t, fill='#ffd23f')
                    self.tabs.append((at, y - 1, x1, y + 14, side))
                    at = x1 + 4
            else:
                c.create_text(X + 4, y + 6, text=shelf, font=app.head, fill='#ffd9a8', anchor='w')
            c.create_rectangle(X - 3, y + 62, X + W + 3, y + 67, fill='#a8683a', width=0)
            c.create_rectangle(X - 3, y + 67, X + W + 3, y + 71, fill='#6b3f20', width=0)
            if two and r == 4:
                self.prize(X + W // 2, y, done)
                break
            for i in range(r * 7, min(r * 7 + 7, len(self.order))):
                name, _, _, rows = BD.ABOUT[self.order[i]]
                rows, on, cx = rows_of(rows), name in self.have, X + (i % 7) * self.COL + self.COL // 2
                low = max(j for j in range(11) if rows[j].strip('.'))   # (each stands on the shelf)
                c.create_image(cx, y + 62 - 3 * (low + 2) + 1, image=picture(app, name, rows, 3, None if on else HOLLOW), anchor='n')
                if name in BD.SECRET and not on:
                    c.create_text(cx, y + 45, text='?', font=app.look.big(13), fill=LIT)
                c.create_text(cx, y + 72, text=self.words(name)[0], font=(app.font[0], app.look.size(8)), fill=LIT if on else DIM, width=self.COL - 4, justify='center', anchor='n')
                self.spots.append((cx - self.COL // 2, y + 14, cx + self.COL // 2, y + self.ROW - 2, name))

    def prize(self, x, y, done):
        """The last shelf of the second page: what it is all for, as shadows until it is earned."""
        c, app = self.c, self.app
        from .look import COLORS, PRIZE
        c.create_image(x - 110, y + 63, image=picture(app, 'jewels', BD.JEWELS, 4, None if done else HOLLOW), anchor='s')
        v, x1 = COLORS[PRIZE], x + 110   # (a small window in the colours of that look)
        c.create_rectangle(x1 - 32, y + 19, x1 + 32, y + 61, fill=v['Surface'] if done else '#22123a', outline=v['Gold'] if done else HOLLOW, width=2)
        c.create_rectangle(x1 - 27, y + 24, x1 - 10, y + 57, fill=v['Border'] if done else HOLLOW, width=0)
        for j, color in enumerate(('Blue', 'Gold', 'Text', 'Gold')):
            c.create_rectangle(x1 - 5, y + 24 + j * 9, x1 + (18, 27)[j % 2], y + 27 + j * 9, fill=v[color] if done else HOLLOW, width=0)
        for at, text in ((x - 110, 'Jewels in your crown'), (x1, 'A look of red velvet' + (': click to wear it' if done and app.look_name != PRIZE else ''))):
            c.create_text(at, y + 80, text=text, font=(app.font[0], app.look.size(8)), fill=LIT if done else DIM)
        self.wear = (x1 - 90, y + 14, x1 + 90, y + 90) if done else None

    def go(self, page):
        if self.level and page != self.page:
            self.page = page
            self.show()

    def pressed(self, e):
        for x0, x1, k in self.pages:
            if x0 <= e.x < x1 and 58 <= e.y < 80:
                return self.go(k)
        for x0, y0, x1, y1, side in self.tabs:
            if x0 <= e.x < x1 and y0 <= e.y < y1 and side != self.side:
                self.side = side
                self.at = (BD.DOOR if side else BD.ORDER[BD.CORE:])[0]
                return self.show()
        from .look import PRIZE
        if self.level == 2 and self.page == 2 and not self.list and self.wear[0] <= e.x < self.wear[2] and self.wear[1] <= e.y < self.wear[3] and self.app.look_name != PRIZE:
            self.app.look_choice.set(PRIZE)
            self.app.on_look()

    def todo(self):
        """What there is still to earn, and how."""
        c, app, T, Y = self.c, self.app, self.T, self.TOP
        c.create_rectangle(18, Y - 6, self.WIDE - 18, Y + 5 * self.ROW + 5, fill='#1a0d2b', outline=T['Border'])
        left = [n for n in self.order if n not in self.have]
        if not left:
            c.create_image(self.WIDE // 2, Y + 170, image=crown(app, 8, self.level))
            c.create_text(self.WIDE // 2, Y + 270, text='Nothing left to earn. Nobody is more Boffo than you.' if self.level == 2 else 'Nothing left on this page. On to the next!', font=app.look.big(10), fill='#ffd23f')
            return
        high = 28
        for k, n in enumerate(left):
            x, y = 26 + (k // 18) * 314, Y - 1 + (k % 18) * high
            title, how = self.words(n)
            c.create_image(x, y + high // 2, image=picture(app, n, BD.ABOUT[n][3], 2, HOLLOW if n in BD.SECRET else None), anchor='w')
            c.create_text(x + 32, y + 7, text=title + (' (bonus)' if n in BD.ORDER[BD.CORE:] + BD.DOOR else ''), font=app.head, fill=T['Gold'], anchor='w')
            c.create_text(x + 32, y + 20, text=how, font=(app.font[0], app.look.size(8)), fill=LIT, anchor='w', tags='how')
            self.spots.append((x, y, x + 310, y + high, n))

    def turn(self):
        self.list = not self.list
        self.how.draw(text='Back to the case' if self.list else 'How to be Boffo')
        self.show()

    def tell(self, name, again=False):
        """One badge, along the bottom."""
        if name == self.at and not again:
            return
        self.at = name
        c, T, y = self.c, self.T, self.HIGH - 70
        on, (title, how), day = name in self.have, self.words(name), self.have.get(name)
        c.delete('told')
        rows = BD.ABOUT[name][3]
        c.create_image(28, y + 29, image=picture(self.app, name, rows, 3, None if on else HOLLOW), anchor='w', tags='told')
        c.create_text(76, y + 14, text=title, font=self.app.head, fill=T['Gold'], anchor='w', tags='told')
        c.create_text(76, y + 23, text=how, font=self.app.font, fill=T['Text'], anchor='nw', width=258, tags='told')
        if on and day:
            when = time.strptime(day, '%Y-%m-%d') if re.fullmatch(r'\d{4}-[01]\d-[0-3]\d', day) else None
            c.create_text(330, y + 14, text=f"{when.tm_mday} {time.strftime('%b %Y', when)}" if when else day, font=(self.app.font[0], self.app.look.size(8)), fill=T['Muted'], anchor='e', tags='told')

    # -------------------------------------------------------------- what happens in it
    def moved(self, e):
        name = next((n for x0, y0, x1, y1, n in self.spots if x0 <= e.x < x1 and y0 <= e.y < y1), None)
        if name:
            self.tell(name)

    def typed(self, e):
        self.keys = (self.keys + [e.keysym if len(e.keysym) > 1 else e.keysym.lower()])[-len(CODE):]
        if self.keys == CODE:
            BD.earn('code')
            self.app.case_button.check()

    def refresh(self, new):
        self.fresh, self.at = set(new), new[-1]
        self.page = 1 if self.at in BD.ORDER + BD.DOOR else 2
        self.side = int(self.at in BD.DOOR) if self.at not in BD.ORDER[:BD.CORE] else self.side
        self.show()
        self.flash(8)

    def flash(self, n):
        """What is new sparkles for a moment."""
        if not self.w.winfo_exists():
            return
        self.c.delete('spark')
        if not n or self.list:
            return
        for x0, y0, x1, y1, name in self.spots:
            for _ in range(5 if name in self.fresh else 0):
                x, y, r, color = random.randrange(x0 + 14, x1 - 14), random.randrange(y0 + 4, y0 + 46), random.choice((2, 3, 4)), random.choice(SPARKS)
                self.c.create_line(x - r, y, x + r + 1, y, fill=color, tags='spark')
                self.c.create_line(x, y - r, x, y + r + 1, fill=color, tags='spark')
        self.w.after(140, self.flash, n - 1)
