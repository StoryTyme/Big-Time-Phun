"""The little gold mug at the bottom of the window, and the thank-you note behind it. The tools are free, all of them, always: the note says
so, nothing else in them ever asks, and nothing depends on it."""
import webbrowser

from . import marquee
from .trophies import BigButton, picture

LINK = 'https://buymeacoffee.com/kid.boffo'
TITLE = 'A coffee for the Kid?'
MUG = ('..w...w....',
       '...w...w...',
       '..w...w....',
       '...........',
       '.yyyyyyy...',
       'ynnnnnnny..',
       'yyyyyyyyyyy',
       'ywyyyyyoy.y',
       'ywyyyyyoy.y',
       'ywyyyyyoyyy',
       'yyyyyyyoy..',
       '.ooooooo...')
STEAM = 3   # (rows of it, at the top)
NOTE = (('head', "Glad you're here!"),
        ('text', 'If these tools saved you an evening, you can buy me a coffee.\nOnly if you feel like it.'),
        ('gold', 'It is not a payment for the software.'),
        ('text', 'The software is 100 percent free, and it always will be. No paywalls, and no special feature will ever require a payment of any kind.'),
        ('rule', ''),
        ('text', 'Just remember, whenever you are faced with a difficult decision or problem, ask yourself:'),
        ('sign', '"What would Kid-Boffo do?"'),
        ('name', '~KnB'))


def mug(app, zoom, puff=0):
    """The mug, its steam one pixel to the side in every other picture."""
    rows = [('.' + r[:-1] if puff and i < STEAM else r) for i, r in enumerate(MUG)]
    return picture(app, f'mug{puff}', rows, zoom)


class MugButton:
    """At the right end of the bottom line. It isn't there during a run: that line is the run's then."""
    X, Y, WIDE, HIGH = 542, 571, 22, 22

    def __init__(self, app):
        self.app, self.win = app, None
        self.canvas = c = app.tk.Canvas(app.panel, bg=app.theme['Back'], highlightthickness=0, bd=0, cursor='hand2')
        c.create_image(self.WIDE // 2, self.HIGH // 2, image=picture(app, 'mug-small', MUG, 1), tags='mug')
        c.bind('<Button-1>', lambda e: self.open())
        c.bind('<Enter>', lambda e: c.configure(bg=app.theme['Input']), add='+')
        c.bind('<Leave>', lambda e: c.configure(bg=app.theme['Back']), add='+')
        self.show(True)

    def show(self, on):
        if on:
            self.canvas.place(x=self.X, y=self.Y, width=self.WIDE, height=self.HIGH)
        else:
            self.canvas.place_forget()

    def open(self):
        if self.win and self.win.w.winfo_exists():
            self.win.w.lift()
        else:
            self.win = Thanks(self.app)


class Thanks:
    WIDE, EDGE = 460, 28

    def __init__(self, app):
        tk, T = app.tk, app.theme
        self.app = app
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.withdraw()
        w.title(TITLE)
        w.resizable(False, False)
        w.transient(app.root)
        self.c = c = tk.Canvas(w, bg=T['Surface'], highlightthickness=0, bd=0)   # (it goes in its border once it is known how high it is)
        self.cup, self.puff = c.create_image(self.WIDE // 2, 20, image=mug(app, 6), anchor='n'), 0
        y, middle = 20 + (len(MUG) + 2) * 6 + 12, self.WIDE // 2
        style = {'head': (app.look.big(15), T['Blue'], 10), 'text': (app.font, T['Text'], 10), 'gold': (app.head, T['Gold'], 6),
                 'sign': (app.head, T['Gold'], 8), 'name': ((app.look.plain, app.look.size(10), 'bold'), T['Muted'], 0)}
        for kind, words in NOTE:
            if kind == 'rule':
                c.create_line(middle - 60, y + 4, middle + 60, y + 4, fill=T['Border'])
                y += 18
                continue
            font, color, after = style[kind]
            font = app.look.voice(words, font) if kind == 'text' else font
            i = c.create_text(middle, y, text=words, font=font, fill=color, width=self.WIDE - 2 * self.EDGE, justify='center', anchor='n')
            y = c.bbox(i)[3] + after
        y += 18
        high = y + 38 + 22
        room, wide, tall = marquee.around(app, w, self.WIDE, high, 'THANK YOU')
        c.place(in_=room, x=0, y=0, width=self.WIDE, height=high)
        tk.Misc.lift(c)
        self.buy = BigButton(app, room, 'Buy me a coffee', middle - 158, y, 210, 38, T['Gold'], self.go)
        self.close = BigButton(app, room, 'Close', middle + 68, y, 90, 38, T['Blue'], w.destroy)
        app.hover_tip(self.buy.c, f'Opens {LINK[8:]} in your browser.')
        x = max(0, min(app.root.winfo_rootx() + (app.root.winfo_width() - wide) // 2, w.winfo_screenwidth() - wide - 10))
        top = max(0, min(app.root.winfo_rooty() + (app.root.winfo_height() - tall) // 2, w.winfo_screenheight() - tall - 80))
        w.geometry(f'{wide}x{tall}+{x}+{top}')
        w.bind('<Escape>', lambda e: w.destroy())
        w.deiconify()
        w.focus_set()
        w.after(700, self.steam)

    def go(self):
        webbrowser.open(LINK)
        self.w.destroy()

    def steam(self):
        if self.w.winfo_exists():
            self.puff = 1 - self.puff
            self.c.itemconfigure(self.cup, image=mug(self.app, 6, self.puff))
            self.w.after(700, self.steam)
