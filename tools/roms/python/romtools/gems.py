"""The small signs of the window: online/offline gems beside a list, a strip of them, and the spinner that turns while
something works."""

import socket
import threading
import time

ON, OFF, UNKNOWN = 1, 0, -1
AWAKE = 2   # a device that isn't connected, but whose window is open (awake.py)
# the gem: its edge, its body, its light top, its dark side. Offline ones are hollow and an open one is half lit, so the colour is not the only sign
COLORS = {ON: ('#1f9d57', '#3ccf7a', '#b4f7cf', '#239a58'), OFF: ('#e0605a', '#3a2430', '#5a2f3a', '#2c1c28'), UNKNOWN: ('#727b9e', '#2a3150', '#3a4368', '#222842'),
          AWAKE: ('#ffab2e', '#3d2c18', '#ffd23f', '#2e2012')}
TOLD = [(ON, 'Connected now.'), (AWAKE, 'Not connected, but its ROM Utilities is open.'), (OFF, 'Neither.')]   # (lines of a gui.Tooltip)
WIDE, HIGH = 13, 11
CROWN = 10   # added to the state of a computer whose trophy case is full (badges.py): a crown in the place of the gem. Twice: one with jewels


def crowned(state, level):
    """level: 0 (no crown), 1 or 2 (with jewels)."""
    return state + CROWN * int(level)


def of(d, *also):
    """The gem of a device on a message board."""
    return ON if d.get('Now') or any(also) else AWAKE if d.get('Open') else OFF


# sunglasses, for a server that is hosting now: it is Boffo. f: the frame, k: the glass, w: what shines in it
SHADES = ('fffffffffffff',
          'fkwkkkfkwkkkf',
          'fkkkkkfkkkkkf',
          '.fkkkf.fkkkf.',
          '..fff...fff..')


def boffo(canvas, x, y, state):
    """The gem of a server, and its shades. state: (its gem, whether it is hosting)."""
    draw(canvas, x, y, state[0])
    if state[1]:
        shades(canvas, x + 17, y + 3)


# a key with a gem for its head, for a device that may vouch here: it opens the door for others. e, l, b, d: the gem; g, h, o: the gold
KEY = ('..eee...........',
       '.elllbe.........',
       'ellbbbdegggggggg',
       'ebbbbbdehhhhhhhh',
       'ebbbbddeo.oogoog',
       '.ebbdde...gg..g.',
       '..eeee....gg..g.')
KEY_ON = {'e': '#d9a6ff', 'l': '#f3dcff', 'b': '#a24dff', 'd': '#6a1fc4', 'g': '#ffd23f', 'h': '#fff3b0', 'o': '#c98a12'}
KEY_OFF = {'e': '#e0605a', 'l': '#4a2a5e', 'b': '#332045', 'd': '#2a1a3a', 'g': '#8a6a3a', 'h': '#a88850', 'o': '#6a5028'}


def device(canvas, x, y, state):
    """The gem of a device that may log in here, and its key when it may vouch. state: (its gem, whether it may)."""
    draw(canvas, x, y, state[0])
    if state[1]:
        key(canvas, x + 16, y + 2, state[0] % CROWN != OFF)


def key(canvas, x, y, lit=True):
    fill = KEY_ON if lit else KEY_OFF
    for j, row in enumerate(KEY):
        for i, p in enumerate(row):
            if p != '.':
                canvas.create_rectangle(x + i, y + j, x + 1 + i, y + 1 + j, fill=fill[p], width=0)


def shades(canvas, x, y):
    for j, row in enumerate(SHADES):
        for i, p in enumerate(row):
            if p != '.':
                canvas.create_rectangle(x + i, y + j, x + 1 + i, y + 1 + j, fill={'f': '#ffd23f', 'k': '#0b0415', 'w': '#ffffff'}[p], width=0)


def sign(canvas, what, theme):
    """What stands before a line of a tooltip: a gem or crown (its state), 'shades', 'key', or a little square in a colour of the look."""
    if what == 'shades':
        shades(canvas, 0, 4)
    elif what == 'key':
        key(canvas, 0, 3)
    elif isinstance(what, str):
        canvas.create_rectangle(2, 2, 11, 11, fill=theme[what], outline=theme['Border'])
    else:
        draw(canvas, 0, 1, what)


def crown(canvas, x, y, state, jewels=False):
    """The crown, 11 by 9. Like a gem it is hollow, with a red edge, when that computer is offline."""
    from .badges import CROWN as plain, JEWELS, PALETTE
    rows = JEWELS if jewels else plain
    edge, body = COLORS[state][:2]
    for j, row in enumerate(rows):
        for i, p in enumerate(row):
            if p != '.':
                inside = 0 < i < 10 and 0 < j < 8 and '.' not in (rows[j][i - 1], rows[j][i + 1], rows[j - 1][i], rows[j + 1][i])
                canvas.create_rectangle(x + i, y + j, x + i + 1, y + j + 1, fill=PALETTE[p] if state == ON else body if inside else edge, width=0)


def draw(canvas, x, y, state):
    """One gem (or crown) on a canvas, its top left corner at x, y."""
    if state > CROWN - 2:
        jewels = state > 2 * CROWN - 2
        crown(canvas, x + 1, y + 1, state - CROWN * (1 + jewels), jewels)
        return
    edge, body, light, dark = COLORS[state]

    def shape(points, fill, outline=''):
        canvas.create_polygon([c + (x if i % 2 == 0 else y) for i, c in enumerate(points)], fill=fill, outline=outline)
    shape((3, 0, 9, 0, 12, 4, 6, 10, 0, 4), body)
    shape((3, 0, 9, 0, 12, 4, 0, 4), light)
    shape((8, 4, 12, 4, 6, 10), dark)
    shape((3, 0, 9, 0, 12, 4, 6, 10, 0, 4), '', edge)


TICK = {'edge': '#a0a8c3', 'box': '#0e111e', 'mark': '#e8eaf2'}   # (App puts the look's colours in it)


def tick(canvas, x, y, state):
    """A tick box, with or without its tick."""
    canvas.create_rectangle(x, y, x + 12, y + 12, outline=TICK['edge'], fill=TICK['box'])
    if state:
        canvas.create_line(x + 3, y + 6, x + 5, y + 9, x + 10, y + 3, fill=TICK['mark'], width=2)


# a lightning bolt, pixel by pixel. o: its edge, l: its lit side, g: its body
BOLT = ('....ooooo',
        '...ollgo.',
        '...olgo..',
        '..ollgo..',
        '..olgoooo',
        '.ollggggo',
        '.oooolgo.',
        '...olgo..',
        '...olgo..',
        '..olgo...',
        '..ogo....',
        '..oo.....',
        '..o......')


def bolt(canvas, x, y, state, theme, size=1, usable=True):
    """On: lit up. Off: grey, with a bright outline (or none of it bright, when it can't be used)."""
    fill = {'o': '#ff8a1c', 'l': '#fff3b0', 'g': '#ffd23f'} if state else {'o': '#ff8a1c' if usable else theme['Muted'], 'l': theme['Input'], 'g': theme['Input']}
    if state == 2:   # (the flash when it is switched on)
        fill = {'o': '#ffd23f', 'l': '#ffffff', 'g': '#ffffff'}
    for j, row in enumerate(BOLT):
        for i, p in enumerate(row):
            if p in fill:
                canvas.create_rectangle(x + size * i, y + size * j, x + size * (i + 1), y + size * (j + 1), fill=fill[p], outline='')


# a fireball, for what deletes games. o: its edge, r: red heat, y: yellow, w: white hot
FIRE = ('....o......',
        '....oo.....',
        '.o..oro....',
        '.oo.orro.o.',
        '.oroorrooo.',
        'oorrrryrroo',
        'orrryyyrrro',
        'orryywyyrro',
        'orryywwyrro',
        'orryywwyrro',
        '.orryyyrro.',
        '..oorrroo..',
        '....ooo....')


def fire(app, on=True):
    """The fireball as a picture with room for text after it; not on: burnt out, only its outline."""
    made = app.__dict__.setdefault('fires', {})
    if on not in made:
        t = app.theme
        fill = {'o': '#e0341c', 'r': '#ff6a1c', 'y': '#ffd23f', 'w': '#fff8d8'} if on else {'o': t['Muted'], 'r': t['Input'], 'y': t['Input'], 'w': t['Input']}
        made[on] = p = app.tk.PhotoImage(master=app.root, width=16, height=13)
        for j, row in enumerate(FIRE):
            for i, c in enumerate(row):
                if c in fill:
                    p.put(fill[c], (i, j))
    return made[on]


def burning(app, b, var=None):
    """Puts the fireball before the text of a button, or of a tick box (var: its choice), where it only burns while it is ticked."""
    def show(*_):
        if b.winfo_exists():
            b.configure(image=fire(app, var is None or bool(var.get())), compound='left')
    show()
    if var is None:
        b.configure(padx=3)   # (Linux keeps this much between the two)
    else:
        var.trace_add('write', show)
    return b


def under(app, b, text):
    """A second, quieter line below the name of a button. It is a label on the button: it takes the button's colours, and its clicks."""
    from .look import blend
    l = app.tk.Label(b, text=text, font=app.look.press, bd=0, padx=0, pady=0, cursor='hand2')
    b.configure(text=b.cget('text') + '\n ', justify='center')   # (the empty line keeps the place)
    plain = b.configure

    def colours(*_):
        down = str(b.cget('state')) == 'active'
        off = str(b.cget('state')) == 'disabled'
        ground = b.cget('activebackground' if down else 'bg')
        l.configure(bg=ground, fg=b.cget('disabledforeground') if off else blend(b.cget('activeforeground' if down else 'fg'), ground, 0.32))

    def configure(cnf=None, **k):
        r = plain(cnf, **k)
        if cnf or k:
            colours()
        return r
    b.configure = b.config = configure

    def press(e):
        if str(b.cget('state')) != 'disabled':
            configure(state='active')

    def let_go(e):
        if str(b.cget('state')) == 'active':
            configure(state='normal')
            if 0 <= e.x_root - b.winfo_rootx() < b.winfo_width() and 0 <= e.y_root - b.winfo_rooty() < b.winfo_height():
                b.invoke()
    l.bind('<Button-1>', press)
    l.bind('<ButtonRelease-1>', let_go)
    for what in ('<Enter>', '<Leave>', '<ButtonPress-1>', '<ButtonRelease-1>'):
        b.bind(what, lambda e: b.after_idle(lambda: b.winfo_exists() and colours()), add='+')
    l.place(relx=0.5, rely=0.5, y=0, anchor='n')
    colours()
    b.below = l
    return b


def back(app, b):
    """Puts the sign for going back (two arrows to the left) before the text of a button."""
    app.back_sign = p = app.tk.PhotoImage(master=app.root, width=15, height=9)
    for i in range(12):
        for j in range(9):
            if abs(j - 4) <= i % 6 and i % 6 < 5:
                p.put(app.theme['Gold'], (i, j))
    b.configure(image=p, compound='left', padx=3)


# the arrow of a direct message. h: its heart, a: the arrow, both on the same line
CUPID = ('.hh.hh......a...',
         'hhhhhhh.....aa..',
         'hhhhhhh.....aaa.',
         'hhhhhhhaaaaaaaaa',
         '.hhhhh......aaa.',
         '..hhh.......aa..',
         '...h........a...')


def cupid(app, back, color):
    made = app.__dict__.setdefault('cupids', {})
    if (back, color) not in made:
        fill = {'h': color, 'a': color}
        made[back, color] = p = app.tk.PhotoImage(master=app.root, width=16, height=7)
        for j, row in enumerate(CUPID):
            for i, c in enumerate(row[::-1] if back else row):
                if c in fill:
                    p.put(fill[c], (i, j))
    return made[back, color]


def small_crown(app, level=1):
    made = app.__dict__.setdefault('crown_signs', {})
    if level not in made:
        from .badges import CROWN, JEWELS, PALETTE
        rows = JEWELS if level == 2 else CROWN
        made[level] = p = app.tk.PhotoImage(master=app.root, width=14, height=9)
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != '.':
                    p.put(PALETTE[c], (i, j))
    return made[level]


def names(app, box, text, tag, board=None):
    """The names above a message, with the arrow drawn. Its characters are there too, unseen, for when the text is copied.
    board: whose computers with a full trophy case get the crown before their name."""
    from .board import BACK, OUT, crowned_part
    crowns = crowned_part(board, text)

    def put_crown(at):
        box.image_create('end', image=small_crown(app, crowns[at]), align='center')
        box.tag_add(tag, 'end-2c')
    if 0 in crowns:
        put_crown(0)
    at = [(text.find(f' {s} '), s) for s in (OUT, BACK) if f' {s} ' in text]
    if not tag.startswith('direct_who') or not at:
        box.insert('end', text, tag)
        return
    i, sign = min(at)
    box.tag_configure('unseen', elide=True)
    box.insert('end', text[:i + 1], tag)
    box.insert('end', sign, (tag, 'unseen'))
    box.image_create('end', image=cupid(app, sign == BACK, str(box.tag_cget(tag, 'foreground'))), align='center')
    box.tag_add(tag, 'end-2c')
    box.insert('end', ' ', tag)
    if max(crowns, default=0) > 0:
        put_crown(max(crowns))
    box.insert('end', text[i + 2 + len(sign):], tag)


def tick_pictures(app, usable):
    """The tick box of a BoltBox, not ticked and ticked: its edge is bright once it is ticked."""
    T, n, out = app.theme, 14, []
    for on in (False, True):
        p = app.tk.PhotoImage(width=n, height=n, master=app.root)
        p.put(T['Good' if on and usable else 'Muted'], to=(0, 0, n, n))
        p.put(T['Input'], to=(1, 1, n - 1, n - 1))
        if on:
            for x, y in ((3, 6), (4, 7), (5, 8), (6, 9), (7, 8), (8, 7), (9, 6), (10, 5)):
                p.put('#ffffff', to=(x, y - 1, x + 1, y + 1))
        out.append(p)
    return out


class BoltBox:
    """A framed tick box with a lightning bolt, which lights up with it. f: its frame, tick: the box. The whole of it can be pressed.
    It is quiet until it is ticked: then its edge, its text and its bolt light up. why: the reason it can't be used, if it can't."""
    def __init__(self, app, parent, text, variable, bg, tip, why='', note='(experimental)'):
        tk, T = app.tk, app.theme
        self.theme, self.var, self.why = T, variable, why
        self.f = f = tk.Frame(parent, bg=T['Input'], highlightthickness=1, highlightbackground=T['Border'], highlightcolor=T['Border'])
        self.pictures = tick_pictures(app, not why)
        self.tick = tk.Checkbutton(f, variable=variable, image=self.pictures[0], selectimage=self.pictures[1], indicatoron=False, bg=T['Input'], activebackground=T['Input'],
                                   selectcolor=T['Input'], bd=0, highlightthickness=1, highlightbackground=T['Input'], highlightcolor=T['Text'], relief='flat', offrelief='flat', overrelief='flat')
        self.bolt = tk.Canvas(f, width=9, height=13, bg=T['Input'], highlightthickness=0, bd=0)
        self.text = tk.Label(f, text=text, font=app.look.press, fg=T['Muted'] if why else T['Text'], bg=T['Input'])
        self.note = tk.Label(f, text=why or note, font=app.font, fg=T['Muted'], bg=T['Input'])
        for w, pad in ((self.tick, (8, 6)), (self.bolt, (0, 7)), (self.text, 0), (self.note, (7, 10))):
            w.pack(side='left', padx=pad)
            tip(w)
        if why:
            self.tick.configure(state='disabled')
        for w in (f, self.bolt, self.text, self.note):
            w.bind('<Button-1>', lambda e: self.tick.invoke())   # (does nothing when it is disabled)
        name = variable.trace_add('write', lambda *_: self.show(True))
        self.bolt.bind('<Destroy>', lambda e: variable.trace_remove('write', name))
        self.show()

    def show(self, flash=False):
        if not self.bolt.winfo_exists():
            return
        on = bool(self.var.get())
        self.bolt.delete('all')
        self.f.configure(highlightbackground=self.theme['Good' if on else 'Border'])
        self.text.configure(fg=self.theme['Muted' if self.why else 'Good' if on else 'Text'])
        bolt(self.bolt, 0, 0, 2 if on and flash else on, self.theme, 1, not self.why)
        if on and flash:
            self.bolt.after(130, self.show)


class BoltIcon:
    """The small lightning bolt beside a button that pulls: the same choice as the BoltBox. A press switches it, and its note says what it is.
    f: its canvas. tip(widget): makes the note; says(on): its text. why: it can't be used."""
    SIZE = 28

    def __init__(self, app, parent, variable, tip, says, why='', after=None):
        T = self.theme = app.theme
        self.var, self.why, self.says, self.after = variable, why, says, after
        self.f = c = app.tk.Canvas(parent, width=self.SIZE - 2, height=self.SIZE - 2, bg=T['Input'], bd=0, highlightthickness=1, highlightbackground=T['Border'],
                                   highlightcolor=T['Border'] if why else T['Text'], takefocus=not why, cursor='' if why else 'hand2')
        self.tip = tip(c)
        c.bind('<ButtonRelease-1>', self.press)
        c.bind('<space>', self.press)
        c.bind('<Configure>', lambda e: self.show())   # (as high as the button it stands beside)
        name = variable.trace_add('write', lambda *_: self.show(True))
        c.bind('<Destroy>', lambda e: variable.trace_remove('write', name), add='+')
        self.show()

    def press(self, e=None):
        if not self.why:
            self.var.set(not self.var.get())
            self.tip.hide()
            self.tip.later()   # (it says what it is now)

    def show(self, flash=False):
        if not self.f.winfo_exists():
            return
        on = bool(self.var.get()) and not self.why
        self.f.delete('all')
        self.f.configure(highlightbackground=self.theme['Good' if on else 'Border'])
        wide, high = (max(n, self.SIZE) for n in (self.f.winfo_width(), self.f.winfo_height()))
        bolt(self.f, (wide - 9) // 2, (high - 13) // 2, 2 if on and flash else on, self.theme, 1, not self.why)
        self.tip.text = self.says(on)
        if on and flash:
            self.f.after(130, self.show)
        if flash and self.after:
            self.after()


class GemColumn:
    """The gems beside a list box: one for each line, scrolling along with it. Placed lists make room for it themselves.
    mark draws something else than gems (high: its height); click gets the line that was clicked."""
    def __init__(self, app, lb, mark=draw, high=HIGH, click=None, wide=18):
        self.lb, self.states, self.mark, self.high, self.click = lb, [], mark, high, click
        t = app.theme
        self.canvas = app.tk.Canvas(lb.master, width=wide, bg=t['Input'], highlightthickness=1, highlightbackground=t['Border'], bd=0)
        if lb.winfo_manager() == 'place':
            p = {k: int(float(lb.place_info()[k])) for k in ('x', 'y', 'width', 'height')}
            self.canvas.place(x=p['x'], y=p['y'], width=wide + 2, height=p['height'])
            lb.place(x=p['x'] + wide + 1, width=p['width'] - wide - 1)
        else:
            self.canvas.pack(side='left', fill='y', before=lb)
        self.scrolled = None   # (a scroll bar's set, when the list has one)
        lb.configure(yscrollcommand=self.on_scroll)
        lb.bind('<Configure>', lambda e: self.soon(), add='+')
        self.canvas.bind('<Button-1>', self.pick)
        self.waiting = False

    def on_scroll(self, first, last):
        if self.scrolled:
            self.scrolled(first, last)
        self.soon()

    def pick(self, e):
        """A click on a gem picks its line."""
        if self.lb.size() and self.click:
            self.click(self.lb.nearest(e.y))
        elif self.lb.size():
            self.lb.selection_clear(0, 'end')
            self.lb.selection_set(self.lb.nearest(e.y))
            self.lb.event_generate('<<ListboxSelect>>')

    def set(self, states):
        """A state for each line; None: nothing there."""
        if list(states) != self.states:
            self.states = list(states)
            self.soon()

    def soon(self):
        if not self.waiting:
            self.waiting = True
            self.canvas.after_idle(self.show)

    def show(self):
        self.waiting = False
        if not self.canvas.winfo_exists() or not self.lb.winfo_exists():
            return
        self.canvas.delete('all')
        for i, s in enumerate(self.states):
            b = self.lb.bbox(i) if s is not None else None
            if b:
                self.mark(self.canvas, 4, b[1] + (b[3] - self.high) // 2, s)


class GemStrip:
    """Names with their gems in a row (two rows at most), or a line of text when there are none."""
    def __init__(self, app, parent, x, y, w, h, click=None):
        self.app, self.w, self.h, self.said = app, w, h, None
        self.canvas = app.tk.Canvas(parent, bg=app.theme['Surface'], highlightthickness=0, bd=0)
        self.canvas.place(x=x, y=y, width=w, height=h)
        self.click = click
        self.canvas.bind('<Button-1>', lambda e: self.click and self.said and self.said[0] and self.click())

    def set(self, items, text=''):
        """items: [(name, state)]"""
        if self.said == (items, text):
            return
        from tkinter import font
        self.said = (items, text)
        c, t = self.canvas, self.app.theme
        c.delete('all')
        c.configure(cursor='hand2' if items and self.click else '')
        if not items:
            c.create_text(0, 0, text=text, anchor='nw', width=self.w - 4, font=self.app.font, fill=t['Muted'])
            return
        f = font.Font(font=self.app.font)
        row = f.metrics('linespace') + 1
        x = y = 0
        for i, (name, state) in enumerate(items):
            left = len(items) - i
            name = name if len(name) <= 28 else name[:27] + '\u2026'
            wide = WIDE + 4 + f.measure(name) + 14
            last = y + 2 * row > self.h
            if x and x + wide + (60 if last and left > 1 else 0) > self.w:
                if last:
                    c.create_text(x, y, text=f'+{left} more', anchor='nw', font=self.app.font, fill=t['Muted'])
                    return
                x, y = 0, y + row
            draw(c, x, y + (row - HIGH) // 2, state)
            c.create_text(x + WIDE + 4, y, text=name, anchor='nw', font=self.app.font, fill=t['Text'] if state in (ON, ON + CROWN, ON + 2 * CROWN) else t['Muted'])
            x += wide


class Spinner:
    """A small turning arc: there while something works. show(True/False)."""
    def __init__(self, app, parent, x, y, bg=None, size=14):
        self.canvas = c = app.tk.Canvas(parent, bg=bg or app.theme['Back'], highlightthickness=0, bd=0)
        self.at, self.on = dict(x=x, y=y, width=size, height=size), False
        c.create_oval(2, 2, size - 3, size - 3, outline=app.theme['Border'], width=2)
        self.arc = c.create_arc(2, 2, size - 3, size - 3, start=90, extent=100, style='arc', outline=app.theme['Gold'], width=2)
        self.angle = 90

    def show(self, on):
        if on and not self.on:
            self.on = True
            self.canvas.place(**self.at)
            self.canvas.tk.call('raise', self.canvas._w)
            self.turn()
        elif not on and self.on:
            self.on = False
            self.canvas.place_forget()

    def turn(self):
        if self.on and self.canvas.winfo_exists():
            self.angle = (self.angle - 24) % 360
            self.canvas.itemconfigure(self.arc, start=self.angle)
            self.canvas.after(60, self.turn)


# ------------------------------------------------------------------ is a server there?
def answers(host, port, wait=4):
    """True when an SSH server answers there. Nothing is logged in to: it only says hello."""
    try:
        with socket.create_connection((host, int(port)), wait) as s:
            s.settimeout(wait)
            return b'SSH-' in s.recv(255)
    except (OSError, ValueError, UnicodeError):
        return False


class Watch:
    """Which of your servers answer, looked at in the background and remembered."""
    def __init__(self):
        self.states, self.asked = {}, {}

    @staticmethod
    def key(r):
        return f"{r['Host']}:{r.get('Port') or 22}"

    def look(self, remotes):
        """Asks the servers that were not asked lately. A server that is not one of these tools' hosts is asked less often: some count
        connections without a login."""
        for r in remotes:
            k = self.key(r)
            if time.time() - self.asked.get(k, 0) >= (30 if r.get('ToolsHost') else 300):
                self.asked[k] = time.time()
                threading.Thread(target=self._ask, args=(k, r['Host'], r.get('Port') or 22), daemon=True).start()

    def _ask(self, k, host, port):
        self.states[k] = ON if answers(host, port) else OFF

    def state(self, r):
        return self.states.get(self.key(r), UNKNOWN)
