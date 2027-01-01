"""The windows "What should I play next?" (cartridges roll by on a shelf, and a flying saucer beams one up) and "What should I get next?" (a
claw machine), with the wish list. They move once for each press of the button, and stand still after that. The picking is in nextup.py,
the sounds in nextsound.py."""
import math
import os
import random
import threading
import time

from . import common as C
from . import coverart_view as CV
from . import nextsound as S
from . import nextup as N
from . import genrewin, marquee, winfit

PLAY, GET = 'What should I play next?', 'What should I get next?'
PER, CATCH = S.PER, S.CATCH
UFO_END = 103            # the last picture of the saucer
COUNTS = ['1', '3', '5']
COVER = (150, 196)        # the most room for the box art of the game that was beamed up
PILOT = ('We come in peace. We brought you a game.', 'We come in peace. We brought you a game.', 'Take this to your leader. Then play it.', 'Our scanners say you will like this one.',
         'We borrowed it from your own shelf.')
SNAPSHOT = 'ROMGUI_SNAPSHOT'


def mix(a, b, part):
    """The colour between two others."""
    return '#%02x%02x%02x' % tuple(round(int(a[i:i + 2], 16) * (1 - part) + int(b[i:i + 2], 16) * part) for i in (1, 3, 5))


def dark(c):
    return mix('#000000', c, 0.6)


class Paint:
    """The colours of the art, from those of the look: letters, so a drawing stays short."""
    def __init__(self, t):
        self.back, self.room, self.box, self.line, self.white, self.grey = t['Back'], t['Surface'], t['Input'], t['Border'], t['Text'], t['Muted']
        self.gold, self.green, self.sky, self.red, self.pink = t['Gold'], t['Good'], t['Info'], t['Danger'], t['Direct']
        self.bright, self.pale = mix(self.line, self.grey, 0.5), mix(self.line, self.white, 0.55)
        self.mid, self.deep, self.brass, self.glass = mix(self.line, self.room, 0.55), mix(self.box, self.back, 0.45), mix(self.gold, '#000000', 0.3), mix(self.sky, '#000000', 0.45)
        self.beam, self.beam2, self.beam3 = mix(self.room, self.green, 0.3), mix(self.room, self.green, 0.24), mix(self.room, self.green, 0.6)
        self.black, self.light = '#0b0415', '#ffe27a'


KINDS = {'Shooter': 'ship', 'Role-playing': 'sword', 'Adventure': 'sword', 'Strategy': 'sword', 'Visual novel': 'sword', 'Platform': 'hill', 'Action': 'hill', 'Party': 'hill',
         'Racing': 'car', 'Simulation': 'car', 'Sports': 'ball', 'Puzzle': 'gem', 'Board and card': 'gem', 'Quiz': 'gem', 'Educational': 'gem', 'Music': 'gem', 'Pinball': 'ball',
         'Fighting': 'skull', "Beat 'em up": 'skull', 'Horror': 'skull'}
SKY = {'sword': '#2b4fae', 'ship': '#101a4a', 'hill': '#5aa8ff', 'car': '#d8a03a', 'gem': '#3a1c66', 'skull': '#6a1020', 'ball': '#2f7a3a'}
SHELF = (('#4a4a5a', 'car'), ('#6a6f7c', 'skull'), ('#d9d4ea', 'ship'), ('#6a6f7c', 'gem'), ('#5a5f6c', 'hill'), ('#8a8f9c', 'sword'))


def ease(t):
    return 1 - (1 - max(0, min(1, t))) ** 3


def slow(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


class Stage:
    """A canvas painted with squares of 2x2: every picture is made as one list of rectangles, which is quick."""
    def __init__(self, canvas):
        self.c, self.todo, self.tag = canvas, [], 'now'

    def r(self, x, y, w, h, c, edge=None):
        """A box of w by h; edge: the colour of its outer line."""
        if edge:
            self.r(x, y, w, h, edge)
            x, y, w, h = x + 1, y + 1, w - 2, h - 2
        x, y = int(x), int(y)
        self.todo.append(f'{self.c._w} create rectangle {2 * x} {2 * y} {2 * (x + int(w))} {2 * (y + int(h))} -fill {c} -width 0 -tags {self.tag}')

    def oval(self, cx, cy, rx, ry, c):
        for y in range(-ry, ry + 1):
            w = int(rx * math.sqrt(max(0, 1 - (y / (ry + 0.5)) ** 2)))
            self.r(cx - w, cy + y, 2 * w + 1, 1, c)

    def show(self, below=None):
        self.c.tk.eval('\n'.join(self.todo))
        self.todo = []


def label(s, x, y, kind, p):
    """The picture on a cartridge, 32x28."""
    r = s.r
    r(x, y, 32, 28, SKY[kind])
    if kind == 'ship':
        r(x + 14, y + 6, 4, 12, p.white), r(x + 10, y + 14, 12, 5, p.sky), r(x + 14, y + 20, 4, 4, p.gold)
        for a, b in ((3, 4), (27, 7), (6, 20), (25, 21), (22, 3)):
            r(x + a, y + b, 1, 1, p.white)
    elif kind == 'sword':
        r(x + 15, y + 3, 3, 16, p.white), r(x + 10, y + 17, 13, 3, p.gold), r(x + 15, y + 20, 3, 5, '#8a4b1e')
    elif kind == 'hill':
        r(x, y + 18, 32, 10, '#3fae3a'), r(x + 4, y + 13, 10, 5, '#3fae3a'), r(x + 21, y + 4, 6, 6, p.light), r(x + 16, y + 12, 4, 6, p.red)
    elif kind == 'car':
        r(x, y + 16, 32, 12, '#444444'), r(x + 7, y + 13, 18, 6, p.red), r(x + 11, y + 9, 10, 5, p.red), r(x + 9, y + 18, 4, 4, '#111111'), r(x + 20, y + 18, 4, 4, '#111111')
    elif kind == 'gem':
        for i, w in enumerate((4, 7, 9, 8, 6, 4, 3, 2, 1)):
            r(x + 16 - w, y + 5 + i * 2, w * 2, 2, p.pink)
    elif kind == 'ball':
        s.oval(x + 16, y + 14, 9, 9, p.white), r(x + 14, y + 12, 5, 5, '#222222'), r(x + 8, y + 10, 2, 4, '#222222'), r(x + 23, y + 10, 2, 4, '#222222'), r(x + 14, y + 21, 5, 2, '#222222')
    else:
        r(x + 9, y + 5, 14, 12, p.white), r(x + 12, y + 17, 8, 4, p.white), r(x + 12, y + 9, 3, 4, '#111111'), r(x + 18, y + 9, 3, 4, '#111111')


def cartridge(s, x, y, c, kind, p):
    """44x50."""
    r, d = s.r, dark(c)
    r(x, y + 4, 44, 46, c), r(x + 4, y, 36, 4, c), r(x, y + 46, 44, 4, d), r(x + 40, y + 4, 4, 46, d)
    for i in range(3):
        r(x + 3, y + 38 + i * 3, 3, 1, d), r(x + 37, y + 38 + i * 3, 3, 1, d)
    label(s, x + 6, y + 7, kind, p)
    r(x + 12, y + 40, 20, 6, d)


def small(s, x, y, c, tint):
    """A cartridge in the claw machine, 18x21."""
    d = dark(c)
    s.r(x, y + 1, 18, 20, c), s.r(x + 2, y, 14, 1, c), s.r(x + 16, y + 1, 2, 20, d), s.r(x + 3, y + 3, 11, 10, tint), s.r(x + 5, y + 16, 7, 2, d)


class Window:
    """What the two have in common: the canvas, the choices under it, the sound and the pictures one after the other."""
    WIDE, HIGH, ART = 640, 496, 392
    TITLE, KIND, AGAIN, PLATE = '', '', '', ''

    def __init__(self, app):
        self.app, self.T, self.p = app, app.theme, Paint(app.theme)
        tk, T = app.tk, self.T
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.withdraw()
        w.title(self.TITLE)
        w.resizable(False, False)
        w.transient(app.root)
        self.room, wide, high = marquee.around(app, w, self.WIDE, self.HIGH, self.PLATE)
        x = max(0, min(app.root.winfo_rootx() + (app.root.winfo_width() - wide) // 2, w.winfo_screenwidth() - wide - 10))
        y = max(0, min(app.root.winfo_rooty() + 30, w.winfo_screenheight() - high - 80))
        w.geometry(f'{wide}x{high}+{x}+{y}')
        self.c = c = tk.Canvas(self.room, bg=T['Surface'], highlightthickness=0, bd=0)
        c.place(x=0, y=0, width=self.WIDE, height=self.ART)
        self.stage, self.player = Stage(c), S.Player()
        self.rows, self.job, self.f, self.moving, self.loading, self.last = [], None, None, False, False, 0
        self.target = app.target.get().strip()
        style = app.ttk.Style(w)
        style.configure('Pick.TCombobox', fieldbackground=T['Input'], background=T['Surface'], foreground=T['Text'], arrowcolor=T['Muted'], bordercolor=T['Border'],
                        selectbackground=T['Input'], selectforeground=T['Text'], lightcolor=T['Border'], darkcolor=T['Border'])
        style.map('Pick.TCombobox', bordercolor=[('focus', T['Gold'])], lightcolor=[('focus', T['Border'])], fieldbackground=[('readonly', T['Input'])], foreground=[('readonly', T['Text'])])
        for k, v in (('background', T['Input']), ('foreground', T['Text']), ('selectBackground', T['Border']), ('selectForeground', T['Text'])):
            w.option_add('*TCombobox*Listbox.' + k, v)
        self.font = app.look.press if app.look.pixels else app.font   # (all of it in pixels, like the pictures)
        w.option_add('*TCombobox*Listbox.font', self.font)
        names = [N.ALL] + N.folders(self.target, self.KIND)
        self.only = tk.StringVar(w, app.get('NextFrom', N.ALL) if app.get('NextFrom', N.ALL) in names else N.ALL)
        self.lean = tk.StringVar(w, app.get('NextLean', N.BEST) if app.get('NextLean', N.BEST) in (N.BEST, N.CHANCE) else N.BEST)
        self.count = tk.StringVar(w, str(app.get('NextCount', 3)) if str(app.get('NextCount', 3)) in COUNTS else '3')
        self.choices(names)
        sound = tk.Checkbutton(self.room, text='Sound', variable=app.next_sound, command=self.on_sound)
        moves = tk.Checkbutton(self.room, text='Movement', variable=app.next_moves, command=self.on_moves)
        for b, x, wide in ((sound, 16, 150), (moves, 172, 100)):
            b.configure(font=self.font, anchor='w', fg=T['Text'], bg=T['Surface'], activebackground=T['Surface'], activeforeground=T['Text'], selectcolor=T['Input'], bd=0, highlightthickness=0)
            b.place(x=x, y=430, width=wide, height=20)
        app.hover_tip(sound, 'The sounds of this window. The music has its own button, in the main window.')
        app.hover_tip(moves, 'Untick to see the outcome right away, without the pictures moving.')
        self.buttons()
        app.button(self.room, 'Close', 374, 456, 78, 28, command=self.close)
        self.again = app.button(self.room, self.AGAIN, 458, 456, 166, 28, 'primary', command=self.press)
        w.bind('<Escape>', lambda e: self.close())
        w.bind('<Return>', lambda e: self.press() if e.widget.winfo_class() not in ('Button', 'TCombobox') else None)
        w.protocol('WM_DELETE_WINDOW', self.close)
        c.bind('<Destroy>', lambda e: self.quiet_now(), add='+')
        w.deiconify()
        w.focus_set()
        self.press()

    def pick(self, text, x, wide, var, values, box, tip=''):
        """A choice with its name in front; a new choice starts right away."""
        tk, T = self.app.tk, self.T
        tk.Label(self.room, text=text, font=self.font, fg=T['Muted'], bg=T['Surface'], anchor='w').place(x=x, y=400, width=wide, height=22)
        b = self.app.ttk.Combobox(self.room, textvariable=var, values=values, state='readonly', style='Pick.TCombobox', font=self.font, height=20)
        b.place(x=x + wide, y=400, width=box, height=22)
        b.bind('<<ComboboxSelected>>', lambda e: (b.selection_clear(), self.w.focus_set(), self.chosen()))
        if tip:
            self.app.hover_tip(b, tip)
        return b

    def chosen(self):
        self.app.settings.update(NextFrom=self.only.get(), NextLean=self.lean.get(), NextCount=int(self.count.get()))
        self.app.save_settings()
        self.halt()
        self.start()

    def on_sound(self):
        self.app.save_settings()
        if not self.app.next_sound.get():
            self.player.stop()

    def on_moves(self):
        self.app.save_settings()
        if not self.app.next_moves.get() and self.moving:
            self.press()

    # -------------------------------------------------------------- the show
    def press(self):
        """The large button: another one, or Skip while it moves."""
        if self.moving:
            self.halt()
            self.finish()
        elif not self.loading:
            self.start()

    def start(self):
        self.leave()
        self.turn = turn = object()   # (what an earlier press still looks for is not for this one)
        self.loading, self.rows, self.t0, box = True, [], time.perf_counter(), {}
        only, lean, count = self.only.get(), self.lean.get(), int(self.count.get()) if self.KIND == 'get' else 1
        self.app.enable(self.again, False)

        def work():
            try:
                box['rows'] = N.suggest(self.target, self.KIND, only, lean, count)
                if box['rows'] and self.KIND == 'play':
                    g = box['rows'][0]
                    p = CV.find(self.target, g['System'], g['Path'])
                    g['Cover'] = CV.load(self.app, p, COVER) if p else None
                if box['rows']:
                    box['wav'] = S.made('ufo' if self.KIND == 'play' else 'claw', len(box['rows']) if self.KIND == 'get' else 0, not self.moves())
            except Exception as e:   # (a drive that went away, a list that is being written: said, never a frozen window)
                box['error'] = str(e) or type(e).__name__
            box['done'] = True
        moves = self.app.next_moves.get() and not os.environ.get(SNAPSHOT)
        self.moves = lambda: moves
        threading.Thread(target=work, daemon=True).start()
        self.wait(turn, box, -1)

    def wait(self, turn, box, f):
        if turn is not self.turn or not self.c.winfo_exists():
            return
        if not box.get('done'):
            now = int((time.perf_counter() - self.t0) * PER)
            if now != f:
                self.paint(-1 - now if self.moves() else -1)
            self.job = self.w.after(15, self.wait, turn, box, now)
            return
        self.job, self.loading, self.rows, self.error = None, False, box.get('rows') or [], box.get('error')
        self.app.enable(self.again, True)
        self.found()
        if not self.rows:
            self.finish()
            return
        if self.app.next_sound.get() and not os.environ.get(SNAPSHOT) and box.get('wav'):
            self.player.play(box['wav'])
        if not self.moves():
            self.finish()
            return
        self.moving, self.t0, self.f = True, time.perf_counter(), None
        self.again.configure(text='Skip')
        self.step()

    def step(self):
        if not self.moving or not self.c.winfo_exists():
            return
        f = int((time.perf_counter() - self.t0) * PER)
        if f >= self.last:
            self.moving = False
            self.finish()
            return
        if f != self.f:
            self.f = f
            self.paint(f)
        self.job = self.w.after(12, self.step)

    def halt(self):
        """Stops what moves, and its sound."""
        self.moving = self.loading = False
        self.turn = None
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None
        self.player.stop()

    def finish(self):
        self.again.configure(text=self.AGAIN)
        self.paint(self.last)
        self.arrived()

    def paint(self, f):
        self.c.delete('now')
        self.picture(f)
        self.stage.show()
        self.words(f)

    def quiet_now(self):
        self.moving, self.turn = False, None
        self.player.stop()

    def close(self):
        self.halt()
        self.leave()
        self.w.destroy()

    def leave(self):
        """Before the next one, or before it closes."""

    def found(self):
        """The games are known, and the show is about to begin."""

    def arrived(self):
        """The show is over."""

    # -------------------------------------------------------------- words on the canvas
    def text(self, x, y, text, font=None, color=None, anchor='nw', wide=0, justify='left'):
        return self.c.create_text(x, y, text=text, font=font or self.font, fill=color or self.T['Text'], anchor=anchor, tags='now', width=wide, justify=justify)

    def say(self, x, y, text, color=None, anchor='nw', wide=0, justify='left'):
        """What the window has to say, in its own letters."""
        return self.text(x, y, text, self.font, color or self.T['Muted'], anchor, wide, justify)

    def measure(self, font, text):
        from tkinter import font as F
        return F.Font(root=self.app.root, font=font).measure(text)

    def cut(self, text, font, wide):
        if self.measure(font, text) <= wide:
            return text
        while text and self.measure(font, text + '...') > wide:
            text = text[:-1]
        return text.rstrip(' -\u00b7') + '...'

    def stars(self, count, high, wide=320):
        q, p = random.Random(4), self.p
        for _ in range(count):
            self.stage.r(q.randrange(4, wide - 4), q.randrange(4, high), 1, 1, q.choice((p.line, p.bright, p.grey)))


# ------------------------------------------------------------------ the flying saucer
class Play(Window):
    TITLE, KIND, AGAIN, PLATE = PLAY, 'play', 'Beam me another', 'NOW PLAYING'

    def __init__(self, app):
        self.never = False
        super().__init__(app)

    def choices(self, names):
        self.last = UFO_END
        self.pick('From:', 16, 40, self.only, names, 176)
        self.pick('Lean towards:', 240, 108, self.lean, [N.BEST, N.CHANCE], 112, 'Best rated: the better a game is rated, the likelier.\nPure chance: every game is as likely as any other.')

    def buttons(self):
        self.no = self.app.button(self.room, 'Never this one', 16, 456, 134, 28, command=self.on_never)
        self.app.hover_tip(self.no, 'It is not suggested again. It stays in your collection.')
        self.open = self.app.button(self.room, 'Open its folder', 156, 456, 140, 28, command=self.on_open)
        for b in (self.no, self.open):
            self.app.enable(b, False)

    def leave(self):
        self.never = False
        self.no.configure(text='Never this one')
        for b in (self.no, self.open):
            self.app.enable(b, False)

    def found(self):
        self.cover = None
        if self.rows:   # (found and read beside the window: see start)
            self.cover = CV.photo(self.app, self.w, self.rows[0].get('Cover'), COVER)
        self.pilot = random.choice(PILOT)
        self.kind = KINDS.get(self.rows[0]['Genre'], 'ship') if self.rows else 'ship'

    def arrived(self):
        for b in (self.no, self.open) if self.rows else ():
            self.app.enable(b, True)

    def on_never(self):
        if self.rows:
            self.never = not self.never
            N.never(self.rows[0], self.never)
            self.no.configure(text='Bring it back' if self.never else 'Never this one')
            self.paint(self.last)

    def on_open(self):
        if not self.rows:
            return
        path = os.path.join(self.target, self.rows[0]['System'], *self.rows[0]['Path'].split('/'))
        try:
            from .gui import show_folder
            show_folder(self.app, os.path.dirname(path), os.path.basename(path))   # the folder, with the game picked out
        except OSError as e:
            self.app.message(f'That folder could not be opened: {e}', self.TITLE, 'error')

    def picture(self, f):
        """f: the picture's number; below 0 it still looks for a game, and the shelf rolls on."""
        s, p, r = self.stage, self.p, self.stage.r
        wait, f = f < 0, max(f, 0)
        none = not wait and not self.rows
        roll, drift, beam, lift = ease(f / 44), slow((f - 14) / 30), slow((f - 46) / 7), slow((f - 54) / 22)
        if none:
            beam = lift = 0
        self.stars(64, 120)
        s.oval(280, 20, 9, 9, mix(p.grey, p.white, 0.6)), s.oval(276, 18, 2, 2, p.grey), s.oval(283, 24, 2, 1, p.grey)
        mid = 160
        x0, y0 = int(-60 + (mid + 60) * drift), int(math.sin(f / 5) * 2)
        end = 38 + int(90 * beam)
        if beam > 0:
            for y in range(38, end):
                w = 16 + (y - 38) * 34 // 90
                r(mid - w, y, 2 * w, 1, (p.beam, p.beam2)[(y // 3 + f) % 2]), r(mid - w, y, 2, 1, p.green), r(mid - 2 + w, y, 2, 1, p.green)
            for k in range(4):
                y = 38 + (k * 23 - f * 2) % 90
                if y < end:
                    w = 12 + (y - 38) * 34 // 90
                    r(mid - w, y, 2 * w, 1, p.beam3)
        off = int(52 * 6 * 2 * (1 - roll))   # the shelf rolls to the left and stops
        if wait:
            off = -13 * (-self.waiting(f)) % 312
        first = (-44 - mid + 22 + 312 - off) // 52 + 2
        for i in range(first, first + 8):
            x = mid - 22 + (i - 2) * 52 - 52 * 6 + off
            if i == 8 and f >= 54 and not none:   # (the one that is beamed up)
                continue
            c, kind = SHELF[i % 6]
            cartridge(s, x, 78, c, self.kind if i == 8 and not wait and not none else kind, p)
        if f >= 54 and not none:
            cartridge(s, mid - 22, int(78 - 20 * lift), SHELF[2][0], self.kind, p)
        if lift > 0:
            q = random.Random(5)
            for _ in range(9):
                r(q.randrange(mid - 34, mid + 34), 128 - (q.randrange(80) + f * 2) % 72, 2, 2, q.choice((p.green, p.white, p.light)))
        r(0, 128, 320, 8, p.line), r(0, 136, 320, 3, p.box)
        for i in range(15):
            r((i * 24 + 4 + off) % 360 - 20, 130, 14, 1, p.bright)
        if beam >= 1:
            r(mid - 18, 128, 36, 8, mix(p.line, p.white, 0.2)), r(mid - 16, 129, 32, 2, p.green)
        if wait:
            return
        s.oval(x0, 17 + y0, 17, 13, p.sky), s.oval(x0, 18 + y0, 14, 11, p.glass), r(x0 - 9, 9 + y0, 5, 3, p.white), s.oval(x0, 17 + y0, 6, 6, p.green)
        shut = f % 37 in (0, 1) and 0 < f < self.last
        for x in (-5, 2):
            r(x0 + x, 14 + y0 + shut * 2, 4, 1 if shut else 4, p.black)
        r(x0 - 2, 21 + y0, 5, 1, p.black)
        s.oval(x0, 29 + y0, 46, 8, p.bright), s.oval(x0, 27 + y0, 45, 5, p.pale), s.oval(x0, 36 + y0, 18, 3, p.line)
        for i in range(7):
            r(x0 - 40 + i * 13, 28 + y0, 4, 3, (p.gold, p.green, p.pink, p.sky)[(i + f // 3) % 4])

    def show_cover(self):
        """The box of the game, as a poster at the right of the saucer."""
        if self.cover:
            x, y, w, h = self.WIDE - 24 - COVER[0] // 2, 128, self.cover.width() // 2 + 5, self.cover.height() // 2 + 5
            self.c.create_rectangle(x - w - 2, y - h - 2, x + w + 2, y + h + 2, fill=self.p.back, outline=self.p.gold, width=2, tags='now')
            self.c.create_image(x, y, image=self.cover, tags='now')

    def waiting(self, f):
        return int((time.perf_counter() - self.t0) * PER)

    def words(self, f):
        mid, T = self.WIDE // 2, self.T
        if f < 0 or self.rows and f < 78:
            self.say(mid, 302, 'Scanning your collection' + '.' * (max(f, self.waiting(f) if f < 0 else f) // 5 % 4), anchor='n')
            return
        if not self.rows:
            self.text(mid, 296, 'Nothing to beam up', self.app.look.big(14), T['Gold'], 'n')
            self.say(mid, 334, self.error or 'No games there yet. Build your collection first, or choose another system.', anchor='n', wide=600, justify='center')
            return
        g = self.rows[0]
        look, name = self.app.look, g['Game']
        font = ('Kid Pixel', -33) if look.pixels else (look.plain, look.size(20), 'bold')
        if self.measure(font, name) > self.WIDE - 30:
            font = look.big(14)
        name = self.cut(name, font, self.WIDE - 30)
        self.text(mid, 290 if self.measure(font, 'X') > 14 else 296, name[:1 + (f - 78) // 2] if f < self.last else name, font, T['Good'], 'n')
        if f >= 92:
            self.text(mid, 336, N.line(g), anchor='n')
            self.show_cover()
        if f >= 98:
            self.say(mid, 360, 'Never again. Changed your mind? Bring it back.' if self.never else self.pilot, anchor='n')


# ------------------------------------------------------------------ the claw machine
PILE = ((22, 103, '#6a6f7c', 'pink'), (54, 99, '#5a5f6c', 'sky'), (86, 101, '#8a8f9c', 'red'), (110, 99, '#5a5f6c', 'pink'), (38, 107, '#8a8f9c', 'gold'), (70, 109, '#c9c9d6', 'pink'),
        (100, 109, '#6a6f7c', 'green'), (19, 110, '#5a5f6c', 'green'), (54, 111, '#6a6f7c', 'light'), (86, 111, '#8a8f9c', 'sky'), (114, 110, '#c9c9d6', 'gold'))
TAKES = (2, 1, 3, 0, 5)   # which of them it takes, in this order
HATCH = 41
TINT = {'ship': 'sky', 'sword': 'gold', 'hill': 'green', 'car': 'red', 'gem': 'pink', 'skull': 'red', 'ball': 'light'}


class Get(Window):
    TITLE, KIND, AGAIN, PLATE = GET, 'get', 'Grab again', 'INSERT COIN'
    LIST = 310               # where the list begins, across

    def __init__(self, app):
        self.boxes = []
        super().__init__(app)

    def choices(self, names):
        self.pick('From:', 16, 40, self.only, names, 176)
        self.pick('Lean towards:', 240, 108, self.lean, [N.BEST, N.CHANCE], 112, 'Best rated: the better a game is rated, the likelier.\nPure chance: every game is as likely as any other.')
        self.pick('How many:', 480, 70, self.count, COUNTS, 60)

    def buttons(self):
        self.wishes = self.app.button(self.room, 'Wish list...', 16, 456, 140, 28, command=self.on_wishes)
        self.app.hover_tip(self.wishes, 'The games you want. One you have by now goes off the list by itself.')
        self.server = self.app.button(self.room, 'Ask my servers', 162, 456, 172, 28, command=self.on_server)
        self.app.hover_tip(self.server, 'Whether one of your own servers has these games, so you can pull them from there.')
        self.split = genrewin.split_icon(self.app, self.room)
        self.split.f.place(x=340, y=456)
        self.has = []
        self.tell()
        self.app.enable(self.server, False)

    def tell(self):
        """What the two buttons say."""
        from . import remote as RM
        n = len(N.read_wishes())
        self.wishes.configure(text=f'Wish list ({n})...' if n else 'Wish list...')
        rows = [r for r, b in zip(self.rows, self.boxes) if b.on.get()] or self.rows
        self.has = N.servers_with(rows) if self.rows else []
        if self.has:
            self.server.configure(text=self.cut(N.pull_text(self.has), self.app.look.press, 156))
        else:
            self.server.configure(text='Ask my servers')
        self.app.enable(self.server, bool(self.rows) and not self.moving and (bool(self.has) or bool(RM.read_remotes())))

    def leave(self):
        for b in self.boxes:
            b.destroy()
        self.boxes, self.rows = [], []
        self.tell()

    def found(self):
        self.last = len(self.rows) * CATCH + 3
        self.app.enable(self.server, False)

    def arrived(self):
        self.moving = False
        while len(self.boxes) < len(self.rows):
            self.add_box(len(self.boxes))
        self.tell()
        self.paint(self.last)

    def add_box(self, i):
        """The tick box of a game that was just caught: ticked, it is on your wish list."""
        tk, T, g = self.app.tk, self.T, self.rows[i]
        on = tk.BooleanVar(self.w, False)
        font = self.font if self.app.look.pixels else (self.app.look.plain, self.app.look.size(9), 'bold')
        b = tk.Checkbutton(self.room, text=self.cut(g['Game'], font, self.WIDE - self.LIST - 44), variable=on, command=lambda: self.on_tick(i), font=font, anchor='w', fg=T['Text'], bg=T['Surface'],
                           activebackground=T['Surface'], activeforeground=T['Text'], selectcolor=T['Input'], bd=0, highlightthickness=0)
        b.on = on
        b.place(x=self.LIST - 4, y=60 + i * 44, width=self.WIDE - self.LIST - 12, height=22)
        self.app.hover_tip(b, f"{g['Game']}\nTick it to put it on your wish list.")
        self.boxes.append(b)

    def on_tick(self, i):
        try:
            N.wish(self.rows[i], self.boxes[i].on.get())
        except OSError as e:
            self.app.message(f'Your wish list could not be saved: {e}', self.TITLE, 'error')
        if not self.moving:
            self.tell()
            self.paint(self.last)

    def on_wishes(self):
        self.stop_show()
        WishList(self.app, self)

    def stop_show(self):
        if self.moving:
            self.press()

    def on_server(self):
        if self.has:
            if self.app.busy:
                self.app.message('Something is running; wait for it to finish.', self.TITLE)
                return
            for row in N.all_of(self.has):
                N.wish(row)   # (off it again as soon as it is there)
            has = self.has   # (closing forgets it)
            self.close()
            self.app.get_from(has)
        elif self.app.ask_servers(self.w, self.TITLE):
            self.tell()
            self.paint(self.last)

    def picture(self, f):
        s, p, r = self.stage, self.p, self.stage.r
        wait, f = f < 0, max(f, 0)
        k, t = divmod(f, CATCH)
        total = len(self.rows)
        done = wait or k >= total
        k = 0 if wait else min(k, total)
        lights = int((time.perf_counter() - self.t0) * 5) if wait else f // 4
        tint = lambda c: getattr(p, c)
        pile = [(x, y, c, TINT[KINDS.get(self.rows[TAKES.index(i)]['Genre'], 'ship')] if i in TAKES[:total] else d) for i, (x, y, c, d) in enumerate(PILE)]
        r(10, 8, 134, 186, p.mid, p.gold), r(12, 10, 130, 182, p.mid, p.bright), r(16, 14, 122, 16, p.back, p.gold)
        for i in range(15):
            r(20 + i * 8, 16, 2, 1, (p.gold, p.green, p.pink)[(i + lights) % 3]), r(20 + i * 8, 27, 2, 1, (p.green, p.pink, p.gold)[(i + lights) % 3])
        r(16, 34, 122, 98, p.back, p.bright)
        q = random.Random(3)
        for _ in range(22):
            r(q.randrange(20, 134), q.randrange(44, 92), 1, 1, q.choice((p.line, p.bright, p.grey)))
        r(18, 37, 118, 3, p.bright), r(18, 40, 118, 1, p.line), r(18, 122, 118, 9, p.box)
        held = fall = None
        shut = 0
        if done:
            cx, down = HATCH, 6
        else:
            g = pile[TAKES[k]]
            gx, deep = g[0] + 9, g[1] - 64
            if t < 12:
                cx, down = HATCH + (gx - HATCH) * slow(t / 12), 6
            elif t < 20:
                cx, down = gx, 6 + (deep - 6) * slow((t - 12) / 8)
            elif t < 22:
                cx, down, shut = gx, deep, 1
            elif t < 30:
                cx, down, shut, held = gx, deep + (6 - deep) * slow((t - 22) / 8), 1, g
            elif t < 38:
                cx, down, shut, held = gx + (HATCH - gx) * slow((t - 30) / 8), 6, 1, g
            else:
                cx, down, fall = HATCH, 6, (g, (t - 38) / 6)
        cx, cy = int(cx), 43 + int(down)
        r(cx - 11, 36, 22, 7, p.gold), r(cx - 9, 38, 18, 3, p.brass)
        for y in range(43, cy + 8, 2):
            r(cx - 1, y, 2, 2, p.grey if y % 4 else p.white)
        if held:
            small(s, cx - 9, cy + 18, held[2], tint(held[3]))
        r(cx - 10, cy + 10, 20, 5, p.gold), r(cx - 10, cy + 14, 20, 1, p.brass), r(cx - 3, cy + 7, 6, 3, p.gold)
        o = 0 if shut else 3
        r(cx - 14 - o, cy + 14, 4 + o, 3, p.white), r(cx - 16 - o, cy + 17, 3, 9, p.white), r(cx - 14 - o, cy + 26, 3, 3, p.white)
        r(cx + 10, cy + 14, 4 + o, 3, p.white), r(cx + 13 + o, cy + 17, 3, 9, p.white), r(cx + 11 + o, cy + 26, 3, 3, p.white)
        if fall and fall[1] < 1:
            small(s, HATCH - 9, int(64 + 60 * fall[1] ** 2), fall[0][2], tint(fall[0][3]))
        taken = set(TAKES[:k + (not done and t >= 22)])
        for i, g in enumerate(pile):
            if i not in taken:
                small(s, g[0], g[1], g[2], tint(g[3]))
        r(16, 132, 122, 3, p.bright), r(12, 135, 130, 1, p.gold), r(18, 41, 2, 81, p.deep), r(24, 44, 1, 30, p.box), r(27, 44, 1, 18, p.box), r(16, 138, 122, 16, p.line, p.bright)
        lean = 0 if done or t >= 38 or 12 <= t < 30 else 3 if t < 12 else -3
        r(34 + lean // 2, 132, 3, 14, p.white), r(31 + lean, 127, 9, 8, p.green), r(33 + lean, 128, 3, 2, p.white), r(29, 145, 13, 3, p.back)
        for i, (x, c) in enumerate(((88, p.gold), (102, p.pink), (116, p.green))):
            press = int(not done and 12 <= t < 16 and i == 0)
            s.oval(x, 146, 4, 4, p.back), s.oval(x, 145 + press, 4, 4, c), r(x - 2, 142 + press, 2, 1, p.white)
        r(22, 160, 62, 28, p.back, p.gold), r(26, 164, 54, 3, p.box), r(26, 168, 54, 3, p.box)
        self.out = 0 if wait else k + (not done and t >= 44)
        for i in range(self.out):
            g = pile[TAKES[i]]
            small(s, 25 + i * (19 if total <= 3 else 9), 166, g[2], tint(g[3]))
        r(96, 162, 34, 22, p.back, p.bright)

    def words(self, f):
        T, look, x = self.T, self.app.look, self.LIST
        total = len(self.rows)
        while self.rows and self.moving and len(self.boxes) < self.out:   # (a row for each, as it falls out)
            self.add_box(len(self.boxes))
        self.text(226, 346, str(total - self.out if self.rows else self.count.get() if f < 0 else 0), look.big(14), T['Good'], 'center')
        self.text(154, 44, 'GRAB BAG', look.head, T['Gold'], 'center')
        self.text(x, 14, 'Look what the claw dragged in' if self.rows or f < 0 else 'The claw came up empty', look.head, T['Gold'])
        if not self.rows and f >= 0:
            why = self.error or ('Nothing is missing there, or it is all on your wish list. Choose another system?' if self.only.get() != N.ALL or N.folders(self.target, 'get') else
                                 'There is no list of missing games yet. Run your collection with "List missing games" ticked first.')
            self.say(x, 38, why, wide=self.WIDE - x - 20)
            return
        self.say(x, 38, 'Not in your collection yet:')
        for i in range(self.out):
            g = self.rows[i]
            wide, sets = self.WIDE - x - 26, ' \u00b7 in your folders' if g['Where'] == C.WHERE_SETS else ''
            ways = [N.line(y, '', ' \u00b7 ') + sets for y in (g, dict(g, Year=''))]   # (the year goes when it is too much)
            self.text(x + 18, 81 + i * 44, next((t for t in ways if self.measure(self.font, t) <= wide), self.cut(ways[1], self.font, wide)), color=T['Muted'])
        if f < self.last:
            return
        if self.has:
            from . import remote as RM
            some = N.fewest(self.has)
            self.say(x, 298, self.cut(f"{' and '.join(RM.title(r) for r, _ in some)} {'has' if len(some) == 1 else 'have'}: " + ', '.join(g['Game'] for g in N.all_of(self.has)), look.press if look.pixels else self.app.font, self.WIDE - x - 16), T['Info'])
        self.say(x, 320, 'Ticked games go on your wish list.')
        self.say(x, 340, 'Nothing comes from the internet.')


# ------------------------------------------------------------------ the wish list
class WishList:
    TITLE = 'Your wish list'

    def __init__(self, app, parent=None):
        self.app, self.parent, tk, T = app, parent, app.tk, app.theme
        self.target = app.target.get().strip()
        try:
            true = N.came_true(self.target)
        except OSError:
            true = []
        over = parent.w if parent else app.root
        self.w = w = tk.Toplevel(over, bg=T['Surface'])
        w.title(self.TITLE)
        winfit.soon(w)
        w.transient(over)
        w.geometry(f'600x400+{over.winfo_rootx() + 20}+{max(0, over.winfo_rooty() + 30)}')
        text = 'Games you want. One that is in your collection goes off the list by itself.'
        if true:
            text = ('A wish came true: ' if len(true) == 1 else f'{len(true)} wishes came true: ') + ', '.join(x['Game'] for x in true[:3]) + (' and more' if len(true) > 3 else '') + '!'
        self.head = tk.Label(w, text=text, font=app.font, fg=T['Good' if true else 'Muted'], bg=T['Surface'], anchor='w')
        app.look.talks(self.head, 572)
        self.head.place(x=12, y=10, width=576, height=22)
        self.list = app.listbox(w, 12, 38, 576, 308)
        self.list.configure(selectmode='extended')
        for text, x, wide, cmd, tip in (('Remove', 12, 90, self.on_remove, 'Takes the picked games off the list.'), ('Copy list', 108, 100, self.on_copy, 'The whole list as text, to paste somewhere.'),
                                        ('Ask my servers', 214, 230, self.on_server, 'Whether one of your own servers has these games, so you can pull them from there.\nPick some to pull only those.')):
            b = app.button(w, text, x, 358, wide, 28, command=cmd)
            app.hover_tip(b, tip)
            if x == 214:
                self.server = b
        genrewin.split_icon(app, w).f.place(x=450, y=358)
        app.button(w, 'Close', 498, 358, 90, 28, command=self.close)
        self.list.bind('<<ListboxSelect>>', lambda e: self.tell())
        self.list.bind('<Delete>', lambda e: self.on_remove())
        w.bind('<Escape>', lambda e: self.close())
        w.protocol('WM_DELETE_WINDOW', self.close)
        self.fill()
        w.focus_set()

    def fill(self):
        from . import remote as RM
        self.rows = [dict(r, Key=N.key_of(r['System'], r['Game'])) for r in sorted(N.read_wishes(), key=lambda r: (r['System'].upper(), r['Game'].upper()))]
        self.there = {}
        for r, games in N.servers_with(self.rows):
            for g, _ in games:
                self.there.setdefault(g['Key'], RM.title(r))
        self.list.delete(0, 'end')
        for r in self.rows:
            self.list.insert('end', f" {r['Game']}   \u00b7   {r['System']}" + (f"   \u00b7   {self.there[r['Key']]} has it" if r['Key'] in self.there else ''))
        if not self.rows:
            self.list.insert('end', ' Nothing here yet: tick a game the claw brings up.')
        self.tell()

    def picked(self):
        return [self.rows[i] for i in self.list.curselection() if i < len(self.rows)]

    def tell(self):
        from . import remote as RM
        self.has = N.servers_with(self.picked() or self.rows) if self.rows else []
        self.server.configure(text=N.pull_text(self.has) if self.has else 'Ask my servers')
        self.app.enable(self.server, bool(self.rows) and (bool(self.has) or bool(RM.read_remotes())))

    def on_remove(self):
        for r in self.picked():
            N.wish(r, False)
        self.fill()

    def on_copy(self):
        self.w.clipboard_clear()
        self.w.clipboard_append('\n'.join(f"{r['Game']} ({r['System']})" for r in self.rows))
        self.head.configure(text=f'Copied: {len(self.rows)} games.' if self.rows else 'Nothing to copy yet.', fg=self.app.theme['Good'])

    def on_server(self):
        if not self.has:
            if self.app.ask_servers(self.w, self.TITLE):
                self.fill()
            return
        if self.app.busy:
            self.app.message('Something is running; wait for it to finish.', self.TITLE)
            return
        has = self.has
        self.close()
        if self.parent and self.parent.w.winfo_exists():
            self.parent.close()   # (the log shows what happens)
        self.app.get_from(has)

    def close(self):
        self.w.destroy()
        if self.parent and self.parent.w.winfo_exists():
            self.parent.tell()
            on = {N.key_of(x['System'], x['Game']) for x in N.read_wishes()}
            for g, b in zip(self.parent.rows, self.parent.boxes):
                b.on.set(g['Key'] in on)
