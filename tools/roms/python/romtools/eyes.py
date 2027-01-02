"""The eyes of Boffo Will Watcho: a pair like those of the head on the poster, drawn in our own pixels. Closed: he is off. Open: he watches, looks
about now and then, and blinks slowly and slyly. Looking down: something came. Gold: something needs you."""
import random

SIDE, GAP = 11, 2      # one eye, and the room between them, in big pixels
GREEN = dict(rim='#06341a', dk='#0d5c2a', md='#1c8c3c', lt='#4ac454', hi='#a0f078', pu='#03100a', wh='#f4fff4')
GOLD = dict(rim='#5c3006', dk='#a0580a', md='#e28a1a', lt='#ffb83c', hi='#ffe88c', pu='#1c0c02', wh='#fffff4')
SKIN = dict(d='#783e24', m='#c47648', l='#e8a26c', line='#542816')
OFF, ON, CAME, NEEDS = 'off', 'on', 'came', 'needs'
TOLD = {OFF: 'Watcho is off.', ON: 'Watcho is watching your Downloads folder.', CAME: 'Something came.', NEEDS: 'Something needs you: click the eyes.'}
# a slow blink: how far the lids are down (0: open, 9: shut), and how long each stays (ms)
BLINK = ((1, 90), (3, 420), (5, 110), (9, 170), (5, 110), (3, 300), (1, 90), (0, 0))


def ball(look, pal, small=False):
    """A glassy ball: a dark rim, a bright crescent low on the right, a dark pupil, a glint. look: where to, (-1..1, -1..1). {(x, y): color}"""
    n, c, r, out = SIDE, (SIDE - 1) / 2, SIDE / 2, {}
    px, py, pr = c + look[0] * n * .17, c + look[1] * n * .17, .30 if small else .36
    for y in range(n):
        for x in range(n):
            d = ((x - c) ** 2 + (y - c) ** 2) ** .5 / r
            if d > 1:
                continue
            p, s = ((x - px) ** 2 + (y - py) ** 2) ** .5 / r, ((x - c) + (y - c)) / (2 * r)
            out[x, y] = pal['rim' if d > .84 else 'pu' if p < pr else 'lt' if p < pr + .34 and s > .12 else 'md' if p < pr + .34 or s > .42 else 'dk']
    gx, gy = round(c - n * .2 + look[0]), round(c - n * .24 + look[1])
    for at in ((gx, gy), (gx + 1, gy), (gx, gy + 1)):
        out[at] = pal['wh']
    for at in ((round(c + n * .25), round(c + n * .22)), (round(c + n * .16), round(c + n * .3))):
        out[at] = pal['hi']
    return out


def shut():
    """A closed lid, with one dark line of lashes that hangs low like a smile."""
    n, c, r, out = SIDE, (SIDE - 1) / 2, SIDE / 2, {}
    for x in range(n):
        line = round(c + .56 * c * (1 - ((x - c) / c) ** 2))
        for y in range(n):
            d = ((x - c) ** 2 + (y - c) ** 2) ** .5 / r
            if d <= 1:
                out[x, y] = SKIN['line' if y == line else 'd' if d > .9 and y > c else 'l' if y < c and d < .72 and x <= c + 1 else 'm']
    return out


def lid(eye, left, down):
    """A lid over the top of an eye, lower toward the nose: sly."""
    out = dict(eye)
    for x, y in eye:
        t = down + (x if left else SIDE - 1 - x) / (SIDE - 1) * 2.4
        if y < t - 1:
            out[x, y] = SKIN['l' if y > t - 3 else 'm']
        elif y < t:
            out[x, y] = SKIN['d']
    return out


def pair(state, look=(0, 0), down=0):
    """Both eyes: {(x, y): color}, 2 * SIDE + GAP wide and SIDE high."""
    if state == OFF or down >= 9:
        a = b = shut()
    else:
        a = b = ball((0, 1) if state == CAME else look, GOLD if state == NEEDS else GREEN, state == CAME)
        if down:
            a, b = lid(a, True, down), lid(b, False, down)
    return {**a, **{(x + SIDE + GAP, y): v for (x, y), v in b.items()}}


class Eyes:
    """The pair on a window. size: screen pixels for each of its own."""
    def __init__(self, app, parent, bg, size=2, command=None, moves=lambda: True):
        self.app, self.bg, self.size, self.moves, self.state, self.look, self.down, self.job, self.kept = app, bg, size, moves, OFF, (0, 0), 0, None, {}
        self.label = app.tk.Label(parent, bg=bg, bd=0, highlightthickness=0, cursor='hand2' if command else '')
        if command:
            self.label.bind('<Button-1>', lambda e: command())
        self.label.bind('<Destroy>', lambda e: self.stop(), add='+')
        self.draw()

    def picture(self):
        key = self.state, self.look, self.down
        if key not in self.kept:
            im = self.app.tk.PhotoImage(master=self.label, width=2 * SIDE + GAP, height=SIDE)
            for (x, y), color in pair(*key).items():
                im.put(color, to=(x, y))
            self.kept[key] = im.zoom(self.size) if self.size > 1 else im
        return self.kept[key]

    def draw(self):
        self.label.configure(image=self.picture())

    def set(self, state):
        if state != self.state:
            self.state, self.look, self.down = state, (0, 0), 0
            self.stop()
            self.draw()
            if state != OFF:
                self.later(2500)

    def stop(self):
        if self.job:
            try:
                self.label.after_cancel(self.job)
            except Exception:   # (the window is going)
                pass
        self.job = None

    def later(self, ms, f=None):
        self.job = self.label.after(ms, f or self.act)

    def act(self):
        """Now and then: a blink, or a look to the side and back."""
        self.job = None
        if not self.moves() or not self.label.winfo_viewable():
            return self.later(3000)
        if self.look != (0, 0):
            self.look = 0, 0
            self.draw()
            return self.later(random.randint(2500, 6000))
        if self.state == ON and random.random() < .4:
            self.look = random.choice((-1, 1)), 0
            self.draw()
            return self.later(random.randint(700, 1500))
        return self.blink(0)

    def blink(self, i):
        self.job = None
        self.down, ms = BLINK[i]
        self.draw()
        self.later(ms, lambda: self.blink(i + 1)) if i + 1 < len(BLINK) else self.later(random.randint(3500, 8000))
