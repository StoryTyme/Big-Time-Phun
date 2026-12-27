"""The small signs of the window: online/offline gems beside a list, a strip of them, and the spinner that turns while
something works (the twins of RomGemList, RomGemStrip and RomSpinner in Start-RomGui.ps1)."""

import socket
import threading
import time

ON, OFF, UNKNOWN = 1, 0, -1
# the gem: its edge, its body, its light top, its dark side. Offline ones are hollow, so the colour is not the only sign
COLORS = {ON: ('#1f9d57', '#3ccf7a', '#b4f7cf', '#239a58'), OFF: ('#e0605a', '#3a2430', '#5a2f3a', '#2c1c28'), UNKNOWN: ('#727b9e', '#2a3150', '#3a4368', '#222842')}
WIDE, HIGH = 13, 11


def draw(canvas, x, y, state):
    """One gem on a canvas, its top left corner at x, y."""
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


class GemColumn:
    """The gems beside a list box: one for each line, scrolling along with it. Placed lists make room for it themselves.
    mark draws something else than gems (high: its height); click gets the line that was clicked."""
    def __init__(self, app, lb, mark=draw, high=HIGH, click=None):
        self.lb, self.states, self.mark, self.high, self.click = lb, [], mark, high, click
        t = app.theme
        self.canvas = app.tk.Canvas(lb.master, width=18, bg=t['Input'], highlightthickness=1, highlightbackground=t['Border'], bd=0)
        if lb.winfo_manager() == 'place':
            p = {k: int(float(lb.place_info()[k])) for k in ('x', 'y', 'width', 'height')}
            self.canvas.place(x=p['x'], y=p['y'], width=20, height=p['height'])
            lb.place(x=p['x'] + 19, width=p['width'] - 19)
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
            b = self.lb.bbox(i)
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
            c.create_text(x + WIDE + 4, y, text=name, anchor='nw', font=self.app.font, fill=t['Text'] if state == ON else t['Muted'])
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
