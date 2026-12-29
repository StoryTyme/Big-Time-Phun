"""The border of the poster, around the windows that put on a show (not around lists and forms), with a small plate in its bottom line. It is
old, as that one is: cream where the light falls and tan at the far corner, dull in places, with a nick here and there. It is made here pixel
by pixel, so it is never stretched, and it comes around what a window has: nothing in it is covered or made smaller. On a screen that is too
low for it the window goes without."""
import random

EDGE = 5                                                      # the dark strip outside it
SHINE = (0.42, 1.0, 0.62, 0.08, 0.72, 1.0, 0.33)              # how bright each of its lines is, from the outside in, as on the poster
GROUND, PLATE, RIM, INNER, LETTERS = '#08090b', '#0c0a10', '#8a775a', '#3a3228', '#f0dfb8'
DARK, CREAM, TAN, RUST = (8, 7, 7), (255, 240, 194), (222, 188, 144), (92, 62, 34)
THICK = len(SHINE)
STRIP = EDGE + THICK + 1
PAD = EDGE + THICK + 3                                        # its width at the left, the top and the right
LOW = PAD + 6                                                 # and at the bottom, where the plate is
SPARE = 90                                                    # what a title bar and a task bar take of a screen


def _wear(around, dice):
    """How worn it is, for each step around the window (0 is as new), so that both lines are dull in the same places: long stretches, short
    ones, grain, and nicks."""
    out = [0.0] * around
    for step, much in ((52, 0.15), (13, 0.12), (4, 0.06)):
        n = max(2, around // step)
        at = [dice.random() for _ in range(n)]
        for i in range(around):
            k, part = divmod(i * n / around, 1)
            part = part * part * (3 - 2 * part)
            out[i] += much * (at[int(k)] * (1 - part) + at[(int(k) + 1) % n] * part)
    for i in range(around):
        out[i] += 0.05 * dice.random()
    for _ in range(around // 90):
        i, much, long = dice.randrange(around), dice.uniform(0.06, 0.24), dice.choice((1, 2, 4, 7))
        for j in range(long):
            out[(i + j) % around] += much * (1 - abs(2 * j - long + 1) / (long + 1))   # (deepest in the middle)
    return out


def pixels(wide, high, seed=''):
    """The four strips of it: {side: rows of colours}. Top and bottom are the whole width, left and right what is between those."""
    dice = random.Random(seed)
    around = 2 * (wide + high)
    worn, grain, ring = _wear(around, dice), [dice.uniform(-0.035, 0.035) for _ in range(997)], EDGE + THICK

    def color(x, y):
        a, b = min(x, wide - 1 - x), min(y, high - 1 - y)
        depth = min(a, b) - EDGE
        if a < ring and b < ring:   # (round corners, all around one point)
            depth = THICK - 0.5 - ((ring - a - 0.5) ** 2 + (ring - b - 0.5) ** 2) ** 0.5
        k = int(depth // 1)
        part = depth - k
        shine = (SHINE[k] if 0 <= k < THICK else 0) * (1 - part) + (SHINE[k + 1] if part and 0 <= k + 1 < THICK else 0) * part
        if shine <= 0.02:
            return GROUND
        if a == x and b == y:
            s = x - y if x < ring and y < ring else x if y < ring else -y
        elif b == y:
            s = x + y if a < ring and y < ring else x if y < ring else wide + y
        elif a == x:
            s = -y - x if x < ring and b < ring else 2 * wide + high - x if b < ring else -y
        else:
            s = 2 * wide - x + y if a < ring and b < ring else 2 * wide + high - x if b < ring else wide + y
        far = 0.3 * x / wide + 0.7 * y / high
        dull = min(0.75, max(0, worn[s % around] - 0.13 + 0.10 * far + grain[(x * 31 + y * 57) % 997]))
        out = []
        for d, c, t, r, warm in zip(DARK, CREAM, TAN, RUST, (0.95, 1.05, 1.25)):   # (the dimmer, the browner)
            v = c + (t - c) * far
            v += (r - v) * dull
            out.append(round(d + (v - d) * shine ** warm))
        return '#%02x%02x%02x' % tuple(out)
    return {'top': [[color(x, y) for x in range(wide)] for y in range(STRIP)], 'bottom': [[color(x, y) for x in range(wide)] for y in range(high - STRIP, high)],
            'left': [[color(x, y) for x in range(STRIP)] for y in range(STRIP, high - STRIP)], 'right': [[color(x, y) for x in range(wide - STRIP, wide)] for y in range(STRIP, high - STRIP)]}


def fits(w, high):
    return high + PAD + LOW + SPARE <= w.winfo_screenheight()


def around(app, w, wide, high, plate):
    """Puts the border in window w, around a place of wide by high. Returns that place (a frame, to put the parts in) and the size of it all."""
    tk = app.tk
    if not fits(w, high):
        f = tk.Frame(w, bg=app.theme['Surface'])
        f.place(x=0, y=0, width=wide, height=high)
        return f, wide, high
    from tkinter import font
    W, H = wide + 2 * PAD, high + PAD + LOW
    c = tk.Canvas(w, bg=GROUND, highlightthickness=0, bd=0)
    c.place(x=0, y=0, width=W, height=H)
    made = app.__dict__.setdefault('borders', {})   # (the same window has the same nicks every time)
    if (W, H, plate) not in made:
        made[W, H, plate] = {}
        for side, rows in pixels(W, H, plate).items():
            made[W, H, plate][side] = p = tk.PhotoImage(master=app.root, width=len(rows[0]), height=len(rows))
            p.put(' '.join('{' + ' '.join(r) + '}' for r in rows))
    for side, x, y in (('top', 0, 0), ('bottom', 0, H - STRIP), ('left', 0, STRIP), ('right', W - STRIP, STRIP)):
        c.create_image(x, y, image=made[W, H, plate][side], anchor='nw')
    half, middle = (font.Font(root=app.root, font=app.head).measure(plate) + 26) // 2, W // 2
    y = H - EDGE - THICK // 2 - 1
    for more, up, down, fill in ((5, 10, 10, GROUND), (0, 9, 10, RIM), (-1, 8, 9, PLATE), (-2, 7, 8, INNER), (-3, 6, 7, PLATE)):
        c.create_rectangle(middle - half - more, y - up, middle + half + more, y + down, fill=fill, width=0)
    c.create_text(middle, y + (1 if app.look.pixels else 0), text=plate, font=app.head, fill=LETTERS)
    f = tk.Frame(w, bg=app.theme['Surface'])
    f.place(x=PAD, y=PAD, width=wide, height=high)
    return f, W, H
