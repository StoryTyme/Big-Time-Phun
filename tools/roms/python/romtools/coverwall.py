"""The cover wall: your collection by its box art. Shelves as in a video shop, one for each system or genre, and a wall of boxes for one of
them. It only reads. Pictures are loaded as they come into view, and their sizes are remembered, as opening thousands of files is slow."""

import collections
import concurrent.futures
import json
import math
import os
import struct
import threading
import time

from . import altnames as AN
from . import common as C
from . import coverart_view as CV
from . import known as K
from . import look as L
from . import nextup as N
from . import picklists as P

TITLE = 'Cover wall'
BY_SYSTEM, BY_GENRE, WALL = 'Shelves by system', 'Shelves by genre', 'Wall of boxes'
RATED, NAME, YEAR = 'Best rated first', 'By name', 'Oldest first'
GENRES, NO_GENRE = 'All genres', 'Genre not known'
SIZES = (84, 100, 118, 140, 166, 196)      # how high a box is on a shelf
WIDEST = 1.45                              # a box that is wider than this for its height is made lower
CART = .8                                  # the shape of the cartridge for a game without box art
SHADES = ('############', '#o###..#o###', '#####..#####', '.###....###.')     # the sunglasses on it (o: where they shine)
STRIPES = {'Chameleon': ('#ffd23f', '#ff9a2e', '#e8452c')}   # the stripes on its label; another look has them in its own gold
SEEN = 'cover-sizes.json'                  # {picture: [changed, bytes, wide, high]}
SNAPSHOT = 'ROMGUI_SNAPSHOT'               # (set while pictures of the windows are taken: nothing moves then)
KEEP = 400                                 # pictures kept in memory
SIDE = 200                                 # how wide the choices for a game are, under the shelves
PANEL, BESIDE = 132, 262                   # the part with what is known of a game: how high below the shelves, how wide beside the wall
LIGHT, WOOD, LABEL, LETTERS = '#a8683a', '#6b3f20', '#3a2212', '#ffd9a8'


# ------------------------------------------------------------------ the games and their pictures
def pictures(folder):
    """{its path from the system's folder, lower case, with /: (path, changed, bytes)} of the box art of a system."""
    out, places = {}, ['']
    try:
        with os.scandir(folder) as it:
            places += [e.name for e in it if e.is_dir() and e.name.lower() != 'cover art' and e.name[:1] not in '._']
    except OSError:
        return out
    todo = [os.path.join(p, 'Cover Art') for p in places]
    while todo:
        d = todo.pop()
        try:
            with os.scandir(os.path.join(folder, d)) as it:
                for e in it:
                    if e.name.lower().endswith('.png'):
                        s = e.stat()
                        out[f'{d}/{e.name}'.replace(os.sep, '/').lower()] = e.path, int(s.st_mtime), s.st_size
                    elif e.is_dir():
                        todo.append(os.path.join(d, e.name))
        except OSError:
            continue
    return out


def art_of(rel, have):
    """Which of those belongs to a game (the same places as coverart_view.find)."""
    rel = rel.replace('\\', '/').lower()
    body, (place, _, leaf) = K.stem(rel), rel.rpartition('/')
    return next((have[p] for p in (f'cover art/{body}.png', f'cover art/{K.stem(leaf)}.png', f'{place}/cover art/{K.stem(leaf)}.png') if p in have), None)


def shape(path):
    """(wide, high) of a PNG, from its first bytes; None when it is no PNG."""
    try:
        with open(path, 'rb') as f:
            b = f.read(24)
        w, h = struct.unpack('>II', b[16:24])
        return (w, h) if b[:8] == b'\x89PNG\r\n\x1a\n' and 0 < w < 20000 and 0 < h < 20000 else None
    except (OSError, struct.error):
        return None


class Sizes:
    """The shapes of pictures, kept between times."""
    def __init__(self):
        self.path, self.known, self.now, self.new = os.path.join(C.USER_DIR, SEEN), {}, {}, False
        try:
            with open(self.path, encoding='utf-8') as f:
                x = json.load(f)
            self.known = {k: v for k, v in x.items() if isinstance(v, list) and len(v) == 4 and all(isinstance(n, int) for n in v) and v[2] > 0 and v[3] > 0}
        except (OSError, ValueError, AttributeError):
            pass

    def get(self, art):
        """Wide for its height, or None when it wasn't looked at yet."""
        v = self.now.get(art[0])
        if v is None:
            v = self.known.get(art[0])
            if not v or v[:2] != [art[1], art[2]]:
                return None
            self.now[art[0]] = v
        return max(.3, min(3, v[2] / v[3]))

    def look(self, art):
        if self.get(art) is None:
            self.now[art[0]] = [art[1], art[2], *(shape(art[0]) or (72, 100))]
            self.new = True

    def save(self, all_of_them):
        if not self.new:
            return
        keep = {p: v for p, v in ((p, self.now.get(p) or self.known.get(p)) for p in all_of_them) if v}
        try:
            C.mkdir(C.USER_DIR)
            with open(self.path + '.part', 'w', encoding='utf-8') as f:
                json.dump(keep, f, separators=(',', ':'))
            C.replace(self.path + '.part', self.path)
        except OSError:
            pass   # (looked at again next time)


def games(target, folder):
    """The games of a system, each with its facts and Art: (path, changed, bytes) or None."""
    have, out = pictures(os.path.join(target, folder)), N.owned(target, folder)
    for r in out:
        try:
            N.details(r)
            e = N._entry(r)
        except (Exception, SystemExit):   # (no lists to look it up in)
            e = None
            r.setdefault('Rating', '')
        r['Score'] = N.score(e) if e and r['Rating'] else 0
        r['Art'] = art_of(r['Path'], have)
    return out


def in_order(rows, by):
    rows = sorted(rows, key=lambda r: (r['Game'].lower(), r['System']))
    if by == RATED:
        rows.sort(key=lambda r: -r['Score'])
    elif by == YEAR:
        rows.sort(key=lambda r: r['Year'] or '9999')
    return rows


def size_of(ratio, high):
    """(wide, high) of a box on a shelf."""
    w = high * ratio
    return (round(w), high) if w <= high * WIDEST else (round(high * WIDEST), round(high * WIDEST / ratio))


def whole_steps(w, h, most):
    """(bigger, smaller) for Tk, which scales by whole steps only: the largest that still fits."""
    return max(((z, max(1, -(-w * z // most[0]), -(-h * z // most[1]))) for z in (1, 2, 3)), key=lambda q: (q[0] / q[1], -q[0]))


# ------------------------------------------------------------------ the window
def wants_moves():
    """Does this computer want windows to move? (Windows: Settings > Accessibility > Visual effects > Animation effects)"""
    if C.IS_WINDOWS:
        try:
            import ctypes
            on = ctypes.c_int(1)
            if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0):
                return bool(on.value)
        except (OSError, AttributeError):
            pass
    return True


class Wall:
    WIDE, HIGH, LEAST = 1060, 760, (980, 560)

    def __init__(self, app):
        tk, T = app.tk, app.theme
        self.app, self.T, self.target = app, T, app.target.get().strip()
        self.by, self.sizes, self.stop, self.done, self.why = {}, Sizes(), False, False, ''
        self.pool = concurrent.futures.ThreadPoolExecutor(8)
        self.photos, self.asked, self.loaded, self.bad, self.words, self.shells = collections.OrderedDict(), set(), collections.deque(), set(), {}, {}
        self.fonts = {}   # {font: (it, how high a line is, how wide a space is)}
        self.y, self.at, self.sel, self.back, self.spots, self.plates, self.heads = 0, {}, None, None, [], [], []
        self.groups, self.rows, self.laid, self.job, self.news, self.dirty = [], [], 0, 0, collections.deque(), False
        self.asking, self.facts_in, self.size, self.later, self.cover = 0, {}, None, None, None
        self.box_, self.kept_by, self.more = None, '', None   # the window with one game, big; the wider name on the always-keep list that keeps the game picked
        s = app.settings
        self.high, self.count = 400, (0, 0)
        self.step = s.get('WallSize') if s.get('WallSize') in range(len(SIZES)) else 2
        self.off, self.slides, self.last, self.view, self.gliding, self.then, self.frames, self.mark, self.way = 0.0, {}, None, 0, False, 0, [], '', (0, 0)   # (gliding: see draw)
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.withdraw()
        w.title(TITLE)
        over = app.root
        W_, H_ = min(self.WIDE, w.winfo_screenwidth() - 20), min(self.HIGH, w.winfo_screenheight() - 90)
        x = max(w.winfo_vrootx(), min(over.winfo_rootx() + (over.winfo_width() - W_) // 2, w.winfo_screenwidth() - W_ - 16))
        w.geometry(f'{W_}x{H_}+{x}+{max(0, min(over.winfo_rooty() - 30, w.winfo_screenheight() - H_ - 80))}')
        w.minsize(min(self.LEAST[0], W_), min(self.LEAST[1], H_))
        self.system, self.genre = tk.StringVar(value=N.ALL), tk.StringVar(value=GENRES)
        self.layout = tk.StringVar(value=s.get('WallLayout') if s.get('WallLayout') in (BY_SYSTEM, BY_GENRE, WALL) else BY_SYSTEM)
        self.sort = tk.StringVar(value=s.get('WallSort') if s.get('WallSort') in (RATED, NAME, YEAR) else RATED)
        self.find = tk.StringVar()
        app.pick_style(w)
        self.systems_box = self.pick(self.system, [N.ALL], 12, 172, self.on_system, 'One system, or all of them.')
        self.genre_box = self.pick(self.genre, [GENRES], 192, 150, self.on_genre, 'Only the games of this kind.')
        self.pick(self.layout, [BY_SYSTEM, BY_GENRE, WALL], 350, 150, self.on_layout, 'Shelves: a row of boxes for each system, or for each genre. The wall: all boxes in one go.')
        self.pick(self.sort, [RATED, NAME, YEAR], 508, 142, self.on_sort, 'Games without a rating or a year come last.')
        tk.Label(w, text='Size', font=app.font, fg=T['Muted'], bg=T['Surface']).place(x=662, y=12, height=26)
        self.slide = tk.Canvas(w, bg=T['Surface'], highlightthickness=0, cursor='hand2')
        self.slide.place(x=694, y=12, width=112, height=26)
        for e in ('<Button-1>', '<B1-Motion>'):
            self.slide.bind(e, self.on_slide)
        app.hover_tip(self.slide, 'How big the boxes are. (Ctrl and the mouse wheel does the same.)')
        self.finder = tk.Entry(w, textvariable=self.find, font=app.font, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat', highlightthickness=1,
                               highlightbackground=T['Border'], highlightcolor=T['Gold'])
        self.hint = tk.Label(w, text='Find a game...', font=app.font, fg=T['Muted'], bg=T['Input'], cursor='xterm')
        self.hint.bind('<Button-1>', lambda e: self.finder.focus_set())
        self.c = c = tk.Canvas(w, bg=T['Back'], highlightthickness=1, highlightbackground=T['Border'], highlightcolor=T['Border'], takefocus=1, yscrollincrement=1)
        self.bar = app.ttk.Scrollbar(w, orient='vertical', command=self.on_bar)
        self.low = low = tk.Frame(w, bg=T['Input'], highlightthickness=1, highlightbackground=T['Border'])
        self.pic = tk.Label(low, bg=T['Input'], bd=0, fg=T['Muted'], font=app.font)
        self.name = tk.Label(low, bg=T['Input'], fg=T['Gold'], font=app.head, anchor='nw', justify='left')
        self.facts = f = tk.Text(low, font=app.font, bg=T['Input'], fg=T['Text'], relief='flat', bd=0, highlightthickness=0, wrap='word', padx=0, pady=0, spacing3=4, cursor='arrow')
        f.tag_configure('what', foreground=T['Muted'])
        f.bind('<Key>', lambda e: None if e.state & 4 and e.keysym.lower() in ('c', 'a') else self.escape() if e.keysym == 'Escape' else 'break')
        self.note = tk.Label(w, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w')
        b = app.button
        self.keep = app.check(low, 'Always keep', 0, 0, False, SIDE)
        self.keep_box = low.winfo_children()[-1]
        self.keep_box.configure(bg=T['Input'], activebackground=T['Input'], selectcolor=T['Surface'], disabledforeground=T['Muted'], command=self.on_keep)
        app.hover_tip(self.keep_box, 'Puts this title on your always-keep list (Rules tab): your rules never leave it out, whatever kind of game it is.\n'
                                     'Untick it to take it off again. Wipe collection still removes it with the rest.')
        self.send = b(low, 'Always send to...', 0, 0, 10, 26, command=self.on_send)
        app.hover_tip(self.send, 'Choose the saved devices that always get this game with an export, whatever their rules leave out.')
        self.return_ = b(w, 'Back to the shelves', 0, 0, 10, 28, command=self.to_shelves)
        self.return_.configure(fg=T['Blue'])
        self.lucky = b(w, 'Pick one for me', 0, 0, 10, 28, command=self.on_lucky)
        app.hover_tip(self.lucky, 'Takes one of the boxes that are here now, most likely one that is rated well.')
        self.boxed = app.check(w, 'Only with box art', 0, 0, False, 130)
        self.boxed_box = w.winfo_children()[-1]
        self.boxed.trace_add('write', lambda *_: self.refill())
        app.hover_tip(self.boxed_box, 'Leaves out the games that are shown as a cartridge, because there is no box art for them.')
        self.moves = app.check(w, 'Movement', 0, 0, s.get('WallMoves', wants_moves()), 90)
        self.moves_box = w.winfo_children()[-1]
        self.moves.trace_add('write', lambda *_: self.remember())
        app.hover_tip(self.moves_box, 'The boxes glide along instead of jumping. Untick it if that is slow on this computer, or if you would rather have it still.')
        self.file = b(w, 'Show the file', 0, 0, 10, 28, command=self.on_file)
        app.hover_tip(self.file, 'Opens its folder in the Files window, with this game picked.')
        self.shut = b(w, 'Close', 0, 0, 10, 28, command=self.close)
        app.enable(self.file, False)
        for e, f in (('<Left>', lambda: self.walk(-1, 0)), ('<Right>', lambda: self.walk(1, 0)), ('<Up>', lambda: self.walk(0, -1)), ('<Down>', lambda: self.walk(0, 1)),
                     ('<Prior>', lambda: self.scroll(-self.high * .9)), ('<Next>', lambda: self.scroll(self.high * .9)), ('<Home>', lambda: self.scroll(-10 ** 9)),
                     ('<End>', lambda: self.scroll(10 ** 9)), ('<Return>', self.on_big), ('<BackSpace>', self.to_shelves)):
            c.bind(e, lambda e, f=f: (f(), 'break')[1])
        c.bind('<Button-1>', self.on_press)
        c.bind('<Double-1>', lambda e: self.hit(e) and self.on_big())
        c.bind('<Motion>', self.on_move)
        c.bind('<Leave>', lambda e: (self.tip(), self.tell()))
        AN.start(w, self.named)
        for x in (c, self.bar):
            x.bind('<MouseWheel>', self.on_wheel)
            x.bind('<Shift-MouseWheel>', lambda e: self.slide_shelf(e, -1 if e.delta > 0 else 1))
            x.bind('<Control-MouseWheel>', lambda e: self.resize(self.step + (1 if e.delta > 0 else -1)))
            for n, d in (('<Button-4>', -1), ('<Button-5>', 1)):
                x.bind(n, lambda e, d=d: (self.slide_shelf(e, d) if e.state & 1 else self.resize(self.step - d) if e.state & 4 else self.scroll(90 * d)))
            for n, d in (('<Button-6>', -1), ('<Button-7>', 1)) if app.root.tk.call('tk', 'windowingsystem') == 'x11' else ():
                try:
                    x.bind(n, lambda e, d=d: self.slide_shelf(e, d))
                except tk.TclError:
                    pass   # (an older Tk knows five buttons)
        self.finder.bind('<Down>', lambda e: (c.focus_set(), self.walk(0, 0), 'break')[2])
        self.finder.bind('<Return>', lambda e: (c.focus_set(), self.walk(0, 0), 'break')[2])
        self.find.trace_add('write', lambda *_: self.on_find())
        w.bind('<Control-f>', lambda e: (self.finder.focus_set(), 'break')[1])
        w.bind('<Escape>', lambda e: self.escape())
        w.bind('<Configure>', lambda e: e.widget is w and self.place())
        w.bind('<Destroy>', lambda e: e.widget is w and self.gone())
        w.protocol('WM_DELETE_WINDOW', self.close)
        self.known = K.Known(self.target, self.devices(), '')
        self.draw_slide()
        self.clear()
        w.deiconify()
        w.lift()
        w.update_idletasks()
        self.place()
        c.focus_set()
        threading.Thread(target=self.read, daemon=True).start()
        self.tick()

    def devices(self):
        from .fileswin import Files
        try:
            return Files.devices(self.app)
        except (OSError, ValueError, KeyError):
            return []

    def pick(self, var, values, x, wide, then, tip):
        b = self.app.ttk.Combobox(self.w, textvariable=var, values=values, state='readonly', style='Pick.TCombobox', font=self.app.font, height=22)
        b.place(x=x, y=12, width=wide, height=26)
        b.bind('<<ComboboxSelected>>', lambda e: (b.selection_clear(), self.c.focus_set(), then()))
        self.app.hover_tip(b, tip)
        return b

    # -------------------------------------------------------------- reading, beside the window
    def read(self):
        try:
            for folder in N.folders(self.target):
                if self.stop:
                    return
                rows = games(self.target, folder)
                first = [r['Art'] for r in in_order(rows, self.sorted_by)[:14] if r['Art']]
                list(self.pool.map(self.sizes.look, first))   # (so that the first ones stand where they stay)
                self.news.append((folder, rows))
        except (Exception, SystemExit) as e:
            self.why = str(e) or type(e).__name__
        finally:
            self.done = True
            self.news.append(None)

    def look_at(self, arts, job):
        """The shapes of all pictures of the wall, in the order they are shown."""
        def one(a):
            if job == self.job and not self.stop:
                self.sizes.look(a)
        try:
            for i in range(0, len(arts), 64):
                if job != self.job or self.stop:
                    return
                list(self.pool.map(one, arts[i:i + 64]))
        except RuntimeError:
            pass   # (the window went away)

    def tick(self):
        if self.stop:
            return
        new = False
        while self.news:
            x = self.news.popleft()
            if x:
                self.by[x[0]] = x[1]
            new = True
        if new:
            self.systems_box.configure(values=[N.ALL] + [s for s in self.by if self.by[s]])
            self.genre_box.configure(values=[GENRES] + sorted({g for rows in self.by.values() for r in rows for g in self.kinds(r)}))
            self.refill(True)
        elif self.layout.get() == WALL and self.laid < len(self.wall) and self.lay():
            self.dirty = True
        elif self.layout.get() != WALL and self.waits and any(self.sizes.get(a) is not None for a in self.waits):
            self.dirty = True
        if self.dirty:
            self.draw()
        end = time.time() + .012
        while self.loaded and time.time() < end:
            self.show_photo(*self.loaded.popleft())
        if self.facts_in:
            n, got = self.facts_in.popitem()
            if n == self.asking:
                self.show_facts(got)
        self.w.after(25, self.tick)

    tipped = tip_job = tip_win = None
    waits, wall, sorted_by, soon, loaded_cover = (), (), RATED, None, None

    # -------------------------------------------------------------- what is shown
    @staticmethod
    def kinds(r):
        return [g for g in {r.get('Genre') or '', *(r.get('Genres') or ())} if g and g not in ('Other', 'Unknown', 'Genre not known')]

    def refill(self, stay=False):
        """Everything that fits what was chosen above, in order."""
        self.sorted_by = self.sort.get()
        only, genre, find, by = self.system.get(), self.genre.get(), self.find.get().strip().lower(), self.layout.get()
        boxed = self.boxed.get()
        rows = [r for s, rs in self.by.items() if only in (N.ALL, s) for r in rs if (genre == GENRES or genre in self.kinds(r)) and (not find or find in r['Game'].lower() or find in self.others(r).lower()) and (r['Art'] or not boxed)]
        self.count = len(rows), sum(bool(r['Art']) for r in rows)
        rows = in_order(rows, self.sorted_by)
        groups = {}
        if by != WALL:
            for r in rows:
                groups.setdefault(r['System'] if by == BY_SYSTEM else r['Genre'] or NO_GENRE, []).append(r)
        self.groups = sorted(groups.items(), key=lambda g: C.system_rank(g[0]) if by == BY_SYSTEM else (g[0] in (NO_GENRE, 'Hack'), g[0].lower()))
        self.wall = rows if by == WALL else ()
        self.again()
        if not stay:
            self.y, self.at = 0, {}
        if self.sel is not None and not any(r is self.sel for r in rows) and self.done:
            self.clear()
        self.place_back()
        self.tell()
        self.dirty = True

    def again(self):
        """The wall is laid out anew."""
        self.last = None   # (nothing to glide from)
        self.rows, self.laid, self.job = [], 0, self.job + 1
        arts = [r['Art'] for r in self.wall if r['Art'] and self.sizes.get(r['Art']) is None]
        if arts:
            threading.Thread(target=self.look_at, args=(arts, self.job), daemon=True).start()
        if self.wall:
            self.lay()

    def ratio(self, r):
        """Its shape, or None when that isn't known yet."""
        return CART if not r['Art'] or r['Art'][0] in self.bad else self.sizes.get(r['Art'])

    def lay(self):
        """Adds rows to the wall, as far as the shapes are known: each as wide as the window. True when there are more now."""
        room, high, before = self.wide - 12, SIZES[self.step] * 1.08, self.laid
        y = self.rows[-1][0] + self.rows[-1][1] + 6 if self.rows else 6
        while self.laid < len(self.wall):
            row, sum_ = [], 0
            for r in self.wall[self.laid:self.laid + 60]:
                k = self.ratio(r)
                if k is None:
                    return self.laid > before   # (the rest comes when its shape is known)
                row.append((r, k))
                sum_ += k
                if sum_ * high + 6 * (len(row) - 1) >= room:
                    break
            h = (room - 6 * (len(row) - 1)) / sum_
            full = sum_ * high + 6 * (len(row) - 1) >= room
            h = h if full else high   # (the last row keeps its size)
            x, out = 6.0, []
            for r, k in row:
                out.append((r, round(x), round(x + k * h) - round(x)))
                x += k * h + 6
            self.rows.append((y, round(h), out))
            y += round(h) + 6
            self.laid += len(row)
        return self.laid > before

    # -------------------------------------------------------------- where everything goes
    def place(self):
        w = self.w
        size = max(w.winfo_width(), 400), max(w.winfo_height(), 300), self.layout.get() == WALL
        if size == self.size:
            return
        W_, H_, wall = self.size = size
        foot, right = H_ - 38, W_ - 12
        self.finder.place(x=822, y=12, width=right - 822, height=26)
        if not self.find.get():
            self.hint.place(x=828, y=16, height=18)
        wide, end = (right - 12 - BESIDE - 12 if wall else right - 12), foot - 10 - (0 if wall else PANEL + 10)
        self.c.place(x=12, y=50, width=wide - 14, height=end - 50)
        self.bar.place(x=12 + wide - 14, y=50, width=14, height=end - 50)
        self.wide, self.high = wide - 14 - 2, end - 50 - 2
        if wall:
            self.low.place(x=right - BESIDE, y=50, width=BESIDE, height=end - 50)
            self.fit_cover = BESIDE - 30, min(250, (end - 50) // 2 - 40)
        else:
            self.low.place(x=12, y=end + 10, width=right - 12, height=PANEL)
            self.fit_cover = 170, PANEL - 20
        at = right
        for b, bw in ((self.shut, 90), (self.file, 120), (self.lucky, 130)):
            b.place(x=at - bw, y=foot, width=bw, height=28)
            at -= bw + 6
        self.boxed_box.place(x=at - 136, y=foot + 3, width=132, height=22)
        self.moves_box.place(x=at - 236, y=foot + 3, width=92, height=22)
        self.ends = at - 240
        self.place_back()
        self.again()
        self.show_cover(self.loaded_cover)
        self.dirty = True

    def place_back(self):
        if not self.size:
            return
        foot, on = self.size[1] - 38, bool(self.back) and self.layout.get() == WALL
        if on:
            self.return_.place(x=12, y=foot, width=150, height=28)
        else:
            self.return_.place_forget()
        x = 174 if on else 12
        self.note.place(x=x, y=foot, width=max(20, self.ends - x - 6), height=28)

    @property
    def block(self):
        """A shelf: its label, a box that is lifted, the boxes, the wood, and some room."""
        return 20 + 14 + SIZES[self.step] + 10 + 8

    def total(self):
        if self.layout.get() != WALL:
            return len(self.groups) * self.block + 6
        if not self.rows:
            return 0
        end = self.rows[-1][0] + self.rows[-1][1] + 6
        return end if self.laid >= len(self.wall) else max(end, end * len(self.wall) // max(1, self.laid))   # (guessed, until all shapes are known)

    def scroll(self, by):
        self.y += by
        self.draw()

    def on_bar(self, what, n, *unit):
        if what == 'moveto':
            self.y, self.last = float(n) * self.total(), None   # (it follows the mouse itself)
        else:
            self.y += int(n) * (self.high * .9 if unit and unit[0].startswith('page') else 60)
        self.draw()

    def on_wheel(self, e):
        self.scroll((-e.delta * .8) if abs(e.delta) >= 30 else -e.delta * 20)   # (a Mac gives small numbers)
        return 'break'

    # -------------------------------------------------------------- drawing
    def draw(self):
        """Draws what is in view: some dozens of boxes, whatever the size of the collection."""
        c, T = self.c, self.T
        self.dirty, self.spots, self.plates, self.heads, self.waits = False, [], [], [], []
        whole, high = self.total(), self.high
        self.y = max(0, min(self.y, whole - high))
        self.glide_from()
        low, end = min(self.y, self.y + self.off), max(self.y, self.y + self.off) + high   # (where it comes from is drawn too)
        c.delete('all')
        if self.layout.get() == WALL:
            self.mark = ''
            for y, h, row in self.in_view(low, end):
                for r, x, w in row:
                    self.box(r, x, y - self.y, w, h)
        else:
            for n in range(max(0, int(low // self.block)), min(len(self.groups), int(end // self.block) + 1)):
                self.shelf(n, 6 + n * self.block - self.y)
        c.tag_raise('top')
        if not self.spots:
            text = (f'Your collection could not be read: {self.why}' if self.why else 'Looking at your collection...' if not self.done or self.wall else
                    'Nothing here fits what you chose above.' if any(self.by.values()) else 'No games here yet. Choose your collection on the Collection tab, or build it first.')
            c.create_text(self.wide // 2, 60, text=text, font=self.app.look.voice(text, self.app.font, self.wide - 40), fill=T['Muted'], width=self.wide - 40, justify='center')
        self.show_at()
        self.then = time.perf_counter()
        if (self.off or self.slides) and not self.gliding:
            self.gliding, self.frames = True, []
            self.w.after(5, self.glide)

    # Gliding. What is drawn is always where it should be in the end (self.y, self.at): what a click hits and the arrow keys use. Until it is there, the
    # window only looks at it from aside: self.off is how far down, self.slides how far the boxes of a shelf are to the right of their places.
    def moving(self):
        return bool(self.moves.get()) and not getattr(self.app, 'slow_moves', False) and not os.environ.get(SNAPSHOT)

    def glide_from(self):
        """How far everything is from where it is seen now."""
        was, self.last = self.last, (self.y, dict(self.at))
        if not was or not self.moving():
            self.off, self.slides = 0.0, {}
            return
        self.off = max(-self.high, min(self.high, self.off + was[0] - self.y))   # (a long way: the last part of it)
        if self.layout.get() == WALL:
            self.slides = {}
            return
        H = SIZES[self.step]
        for name, rows in self.groups:
            a, b = was[1].get(name, 0), max(0, min(self.at.get(name, 0), len(rows) - 1))
            if a != b:
                far, part = 0, rows[min(a, b):max(a, b)]
                for r in part if b > a else reversed(part):
                    far += size_of(self.ratio(r) or .72, H)[0] + 10
                    if far > self.wide:
                        break
                self.slides[name] = max(-self.wide, min(self.wide, self.slides.get(name, 0) + (far if b > a else -far)))

    def show_at(self):
        """Looks at the drawing from where the gliding is now."""
        want, whole, y = round(self.off), self.total(), self.y + self.off
        if want != self.view:
            self.c.yview_scroll(want - self.view, 'units')
            self.view = want
        self.bar.set(y / whole if whole > self.high else 0, (y + self.high) / whole if whole > self.high else 1)

    def glide(self):
        """The next picture of it: the further it still has to go, the bigger the step."""
        if self.stop:
            return
        now = time.perf_counter()
        part = math.exp((self.then - now) / .07)
        self.frames.append(now - self.then)
        self.then = now
        self.off = self.off * part if abs(self.off * part) >= 1 else 0.0
        self.show_at()
        for n, (name, _) in enumerate(self.groups):
            if name in self.slides:
                old = self.slides[name]
                new = self.slides[name] = old * part if abs(old * part) >= 1 else 0
                self.c.move(f's{n}', round(new) - round(old), 0)
        self.slides = {k: v for k, v in self.slides.items() if v}
        if self.off or self.slides:
            self.w.after(5, self.glide)
            return
        self.gliding = False
        self.dirty = True   # (what was only drawn to come from goes)
        if len(self.frames) >= 5 and sorted(self.frames)[len(self.frames) // 2] > .07:   # (a slow computer: better no movement than a jerky one)
            self.app.slow_moves = True

    def in_view(self, low, end):
        import bisect
        i = max(0, bisect.bisect_right(self.rows, low, key=lambda r: r[0]) - 1) if self.rows else 0
        while i < len(self.rows) and self.rows[i][0] < end:
            yield self.rows[i]
            i += 1

    def shelf(self, n, y):
        c, T, X = self.c, self.T, self.wide - 6
        name, rows = self.groups[n]
        H, base = SIZES[self.step], y + 20 + 14 + SIZES[self.step]
        c.create_rectangle(6, y, X, base + 10, fill=T['Back'], outline=WOOD, width=3)
        glow, dark = (tuple(int(T[k][i:i + 2], 16) for i in (1, 3, 5)) for k in ('Border', 'Back'))
        for k in range(20):   # (it gets darker towards the shelf)
            f, h = k / 20, (H + 14) / 20
            c.create_rectangle(8, y + 20 + k * h, X - 1, y + 20 + (k + 1) * h, fill='#%02x%02x%02x' % tuple(int(a * .7 * (1 - f) + b * (.3 + .7 * f)) for a, b in zip(glow, dark)), width=0)
        c.create_rectangle(8, y + 2, X - 1, y + 20, fill=LABEL, width=0, tags='top')
        c.create_text(16, y + 11, text=name, font=self.app.head, fill=LETTERS, anchor='w', tags='top')
        t = c.create_text(X - 10, y + 11, text=f"{len(rows):,} game{'s' * (len(rows) != 1)}  \u203a", font=self.app.font, fill='#c9975f', anchor='e', tags='top')
        self.heads.append((8, y, X, y + 20, name, t))
        at = self.at[name] = max(0, min(self.at.get(name, 0), len(rows) - 1))
        self.mark, slide = f's{n}', round(self.slides.get(name, 0))
        x, i = 16, at
        while i > 0 and x + slide > 0:   # (those it glides away from)
            i -= 1
            x -= size_of(self.ratio(rows[i]) or .72, H)[0] + 10
        while i < len(rows) and x + min(0, slide) < X:
            r, k = rows[i], self.ratio(rows[i])
            if k is None:
                self.waits.append(r['Art'])
                self.pool.submit(self.sizes.look, r['Art'])
                k = .72
            w, h = size_of(k, H)
            lift = 8 if r is self.sel else 0
            c.create_rectangle(x + 3, base - h + 4 - lift, x + w + 3, base, fill='#08030f', width=0, tags=self.mark)
            self.box(r, x, base - h - lift, w, h, n, i)
            x += w + 10
            i += 1
        full = x
        if slide:
            c.move(self.mark, slide, 0)
        c.create_rectangle(0, y - 2, 4, base + 12, fill=T['Back'], width=0, tags='top')
        c.create_line(6, y - 1, 6, base + 11, fill=WOOD, width=3, tags='top')
        c.create_rectangle(8, base, X - 1, base + 5, fill=LIGHT, width=0, tags='top')
        c.create_rectangle(8, base + 5, X - 1, base + 10, fill=WOOD, width=0, tags='top')
        c.create_rectangle(X + 2, y - 2, X + 40, base + 12, fill=T['Back'], width=0, tags='top')
        c.create_line(X, y - 1, X, base + 11, fill=WOOD, width=3, tags='top')
        my = y + 20 + 14 + H // 2
        for on, px, sign, step in ((at > 0, 11, '\u2039', -1), (i < len(rows) or full > X, X - 27, '\u203a', 1)):
            if on:
                c.create_rectangle(px, my - 22, px + 22, my + 22, fill=T['Input'], outline=T['Gold'], tags='top')
                c.create_text(px + 11, my - 2, text=sign, font=self.app.look.big(14), fill=T['Gold'], tags='top')
                self.plates.append((px, my - 22, px + 22, my + 22, n, step))

    def box(self, r, x, y, w, h, n=-1, i=-1):
        c, T = self.c, self.T
        self.spots.append((x, y, x + w, y + h, r, n, i))
        art = r['Art']
        if not art or art[0] in self.bad:
            self.cartridge(r['Game'], x, y, w, h)
        else:
            k = art[0], w, h
            got = self.photos.get(k)
            if got:
                self.photos.move_to_end(k)
                c.create_image(x + w // 2, y + h // 2, image=got, tags=self.mark)
            else:
                c.create_rectangle(x, y, x + w - 1, y + h - 1, fill=T['Input'], outline=T['Border'], tags=('wait', f'w{len(self.spots)}', self.mark))
                if k not in self.asked:
                    self.asked.add(k)
                    self.pool.submit(self.fetch, k)
        if r is self.sel:
            c.create_rectangle(x - 2, y - 2, x + w + 1, y + h + 1, outline=T['Gold'], width=3, tags='top' if n < 0 else self.mark)

    def cartridge(self, title, x, y, w, h):
        """For a game without box art: a cartridge with its name on it."""
        c = self.c
        if (w, h) not in self.shells:
            self.shells[w, h] = self.shell(w, h)
        shell, (x0, y0, x1, y1) = self.shells[w, h]
        c.create_image(x, y, image=shell, anchor='nw', tags=self.mark)
        key = (title, w, h)
        if key not in self.words:
            fonts = [(self.app.font[0], self.app.look.size(n), 'bold') for n in (22, 20, 18, 16, 14, 13, 12, 11, 10, 9) if n <= h / 9] + [(self.app.font[0], self.app.look.size(n)) for n in (8, 7)]
            self.words[key] = None, self.biggest(C.readable(title), x1 - x0 - 4, y1 - y0, fonts)
        text, font = self.words[key]
        fits, font = bool(font), font or (self.app.font[0], self.app.look.size(8 if w < 110 else 9))
        t = c.create_text(x + (x0 + x1) / 2, y + (y0 + y1) / 2, text=text or C.readable(title), font=font, fill=self.T['Text'], width=max(20, x1 - x0 - 4), justify='center', tags=self.mark)
        if text is None and not fits:   # (too long even in the smallest letters)
            text = C.readable(title)
            while len(text) > 4:
                b = c.bbox(t)
                if b[3] - b[1] <= y1 - y0 + 2 and b[2] - b[0] <= x1 - x0:
                    break
                text = text.rstrip('.')[:-3].rstrip() + '...'
                c.itemconfigure(t, text=text)
            self.words[key] = text, font

    def line(self, f):
        """How high a line of a font is."""
        from tkinter import font
        if f not in self.fonts:
            new = font.Font(self.w, font=f)
            self.fonts[f] = new, new.metrics('linespace'), new.measure(' ')
        return self.fonts[f][1]

    def biggest(self, text, wide, high, fonts):
        """The first of these fonts in which a text fits, without a word cut in two; None when it fits in none."""
        for f in fonts:
            self.line(f)
            F, line, gap = self.fonts[f]
            sizes, lines, at = [F.measure(x) for x in text.split()], 1, 0
            if max(sizes, default=0) > wide:
                continue
            for s in sizes:
                if at and at + gap + s + gap > wide:   # (a window ends a line when the space after a word has no room any more)
                    lines, at = lines + 1, s
                else:
                    at += s + (gap if at else 0)
            if lines * line <= high:
                return f
        return None

    def shell(self, w, h):
        """The picture of an empty cartridge in the colours of the window, and where its label is. Drawn once for each size."""
        T, u = self.T, max(2, round(w / 32))   # (u: one of its big pixels)
        photo = self.app.tk.PhotoImage(master=self.w, width=w, height=h)
        body, gold, label = T['Border'], T['Gold'], T['Input']
        light, dark, deep = L.blend(body, '#ffffff', .28), L.blend(body, '#000000', .32), L.blend(body, '#000000', .6)

        def put(x0, y0, x1, y1, color):
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
            if x1 > x0 and y1 > y0:
                photo.put(color, to=(x0, y0, x1, y1))
        foot = h - 4 * u
        put(u, 0, w - u, foot, body)   # the shell, without its corners
        put(0, u, w, foot - u, body)
        put(u, 0, w - u, u, light)
        put(0, u, u, foot - u, light)
        put(w - u, u, w, foot - u, dark)
        put(u, foot - u, w - u, foot, dark)
        put(3 * u, foot, w - 3 * u, h, deep)   # the end that goes in the console, with its contacts
        for x in range(4 * u, w - 5 * u + 1, 2 * u):
            put(x, foot + u, x + u, h, gold)
        for y in (2 * u, 4 * u, 6 * u):   # the grip
            put(2 * u, y, 5 * u, y + u, dark)
            put(w - 5 * u, y, w - 2 * u, y + u, dark)
        put(6 * u, 2 * u, w - 6 * u, 6 * u, dark)   # the plate with the Kid's sunglasses
        put(6 * u, 6 * u, w - 6 * u, 7 * u, light)
        s = max(1, min(u, (w - 14 * u) // 12))
        left, top = (w - 12 * s) // 2, 2 * u + (4 * u - 4 * s) // 2
        for j, row in enumerate(SHADES):
            for i, x in enumerate(row):
                if x != '.':
                    put(left + i * s, top + j * s, left + i * s + s, top + j * s + s, '#ffffff' if x == 'o' else gold)
        x0, y0, x1, y1 = 2 * u, 8 * u, w - 2 * u, foot - 2 * u   # the label, with its three stripes
        put(x0, y0, x1, y1, deep)
        put(x0 + u, y0 + u, x1, y1, light)
        put(x0 + u, y0 + u, x1 - u, y1 - u, label)
        for j, color in enumerate(STRIPES.get(self.app.look.name, (gold, L.blend(gold, label, .35), L.blend(gold, label, .65)))):
            put(x0 + u, y1 - (4 - j) * u, x1 - u, y1 - (3 - j) * u, color)
        return photo, (x0 + u, y0 + u, x1 - u, y1 - 4 * u)

    # -------------------------------------------------------------- the pictures
    def fetch(self, k):
        """(beside the window)"""
        if self.stop:
            return
        if not any(s[4]['Art'] and s[4]['Art'][0] == k[0] for s in list(self.spots)):   # (scrolled past it meanwhile)
            self.loaded.append((k, 'late'))
            return
        try:
            if self.app.pillow()[0]:
                x = CV.load(self.app, k[0], (k[1], k[2]))
            else:
                with open(k[0], 'rb') as f:
                    x = f.read()
        except OSError:
            x = None
        self.loaded.append((k, x))

    def show_photo(self, k, x):
        self.asked.discard(k)
        if isinstance(x, str) and x == 'late':
            self.dirty = self.dirty or any(s[4]['Art'] and s[4]['Art'][0] == k[0] for s in self.spots)
            return
        try:
            if isinstance(x, bytes):
                p = self.app.tk.PhotoImage(master=self.w, data=x)
                z, s = whole_steps(p.width(), p.height(), k[1:])
                p = (p.zoom(z) if z > 1 else p).subsample(s)
            else:
                p = self.app.pillow()[1].PhotoImage(x, master=self.w) if x is not None else None
        except Exception:   # (not a picture after all)
            p = None
        if p is None:
            self.bad.add(k[0])
            self.again()
            self.dirty = True
            return
        self.photos[k] = p
        while len(self.photos) > KEEP:
            self.photos.popitem(last=False)
        for m, (x0, y0, x1, y1, r, n, i) in enumerate(self.spots, 1):
            if r['Art'] and r['Art'][0] == k[0] and (x1 - x0, y1 - y0) == k[1:]:
                self.c.delete(f'w{m}')
                self.c.create_image(x0 + k[1] // 2 + (round(self.slides.get(self.groups[n][0], 0)) if 0 <= n < len(self.groups) else 0), y0 + k[2] // 2, image=p, tags=f's{n}' if n >= 0 else '')
                if r is self.sel:
                    self.dirty = True   # (its border goes on top)
        self.c.tag_raise('top')

    # -------------------------------------------------------------- one game
    def hit(self, e):
        """What is under the mouse: a game's spot, or None."""
        y = e.y + self.view
        for s in self.spots:
            x = e.x - (round(self.slides.get(self.groups[s[5]][0], 0)) if self.slides and 0 <= s[5] < len(self.groups) else 0)
            if s[0] <= x <= s[2] and s[1] <= y <= s[3]:
                return s
        return None

    def among(self, e, them):
        return next((s for s in them if s[0] <= e.x <= s[2] and s[1] <= e.y + self.view <= s[3]), None)

    def on_press(self, e):
        self.c.focus_set()
        plate, head = self.among(e, self.plates), self.among(e, self.heads)
        if plate:
            return self.slide_by(plate[4], plate[5])
        if head:
            return self.open_shelf(head[4])
        s = self.hit(e)
        if s:
            self.choose(s[4])

    @staticmethod
    def others(r):
        """Its other names, for a search and the note under the mouse."""
        if 'Also' not in r:
            if not AN.ready():
                return ''
            r['Also'] = '' if r['Type'] == 'Hack' or N.system_of(r['System']) == 'ARCADE' else ', '.join(AN.others(r['System'], r['Name'], r['Game'], region=r['Region']))
        return r['Also']

    def tip(self, r=None, e=None):
        """A note with its other names, once the mouse rests on its box."""
        if r is self.tipped:
            return
        self.tipped = r
        if self.tip_job:
            self.w.after_cancel(self.tip_job)
        if self.tip_win:
            self.tip_win.destroy()
        self.tip_job = self.tip_win = None
        text = AN.told(self.others(r)) if r else ''

        def show():
            self.tip_job = None
            self.tip_win = AN.popup(self.c, text, x, y)
        if text:
            x, y = e.x_root, e.y_root
            self.tip_job = self.w.after(500, show)

    def on_move(self, e):
        plate, head = self.among(e, self.plates), self.among(e, self.heads)
        s = None if plate or head else self.hit(e)
        self.c.configure(cursor='hand2' if plate or head or s else '')
        self.tip(s[4] if s else None, e)
        self.tell(f"{s[4]['Game']}, {s[4]['System']}" if s else f'All of {head[4]}, as a wall' if head else '')

    def tell(self, text=''):
        n, art = self.count
        self.note.configure(text=C.readable(text) if text else (f"{n:,} game{'s' * (n != 1)}, {art:,} with box art" + ('' if self.done else '. Still looking...')) if n else '')

    def named(self):
        """The other names of games are there now: for what is looked for, and for the game that was picked before."""
        if self.find.get():
            self.refill(True)
        if self.sel is not None:
            r, self.sel = self.sel, None
            self.choose(r)

    def choose(self, r, show=False):
        from .gamewin import Box
        if r is self.sel and not show:
            return
        self.sel = r
        if show:
            self.bring(r)
        self.app.enable(self.file, True)
        self.asking += 1
        n, size = self.asking, self.fit_cover
        self.name.configure(text=C.readable(r['Game']))
        self.draw()
        self.show_choices()
        if self.big():
            self.big().show(r)
        if self.soon:
            self.w.after_cancel(self.soon)

        def work():
            p = self.path(r)
            try:
                rows = self.known.about(p)['Rows']
            except (Exception, SystemExit):   # (a report that can't be read)
                rows = [('System', r['System'], ''), ('Genre', ', '.join(x for x in (r['Genre'], r['Year']) if x), '')]
            try:
                more = Box.about(self, r, p, rows)
            except (Exception, SystemExit):   # (a device that was just taken out)
                more = None
            rows = [(a, t) for a, t, _ in rows if t and a in ('System', 'Made for', 'Also called', 'Region', 'Genre', 'Rated', 'On')]
            self.facts_in[n] = rows, self.cover_file(r), more
        # (going along the boxes with an arrow key: only where it stops)
        self.soon = self.w.after(90, lambda: threading.Thread(target=work, daemon=True).start())

    # -------------------------------------------------------------- what you can choose for it
    @staticmethod
    def title(r):
        """Its title as your rules know it ('Legend of Zelda, The'; an arcade game's own)."""
        return P.title_of(r['Name'] + '.x') if r['Name'] and N.system_of(r['System']) != 'ARCADE' else r['Game']

    def show_choices(self):
        """The tick and the button beside what is known of a game, as its lists say now."""
        r, wall = self.sel, self.layout.get() == WALL
        if r is None or not self.size:
            self.keep_box.place_forget()
            self.send.place_forget()
            return
        by = None
        try:
            mine = P.read_exceptions(C.O.keep_title_file)
            title = self.title(r)
            own = '=' + title.lower() in {e.lower() for e in mine}
            by = P.covered_by(title, [e for e in mine if e.lower() != '=' + title.lower()])
        except (OSError, ValueError):   # (the list can't be read)
            own = False
        self.kept_by, hack = (by or '').lstrip('='), r['Type'] == 'Hack'
        self.keep.set(bool(own or by) and not hack)
        text = 'Always keep' + (' (not for hacks)' if hack else f" (by '{by.lstrip('=')}')" if by else '')
        self.keep_box.configure(text=text if len(text) < 32 else text[:28] + "...')", state='disabled' if hack or by else 'normal')
        n = sum(self.goes(d) for d in self.saved())
        self.send.configure(text='Always send to...' + (f' ({n})' if n else ''))
        if self.big() and self.big().r is r:
            self.big().sync()
        if wall:
            high = self.size[1] - 98
            self.keep_box.place(x=12, y=high - 70, width=BESIDE - 26, height=22)
            self.send.place(x=14, y=high - 42, width=BESIDE - 30, height=28)
        else:
            x = self.size[0] - 24 - SIDE - 12
            self.keep_box.place(x=x - 2, y=12, width=SIDE, height=22)
            self.send.place(x=x, y=44, width=SIDE - 2, height=28)

    def on_keep(self):
        r = self.sel
        if r is None:
            return
        line = '=' + self.title(r)
        try:
            P.save_exceptions(C.O.keep_title_file, [line] if self.keep.get() else [], [] if self.keep.get() else [line])
            self.report(f"{r['Game']} is {'on' if self.keep.get() else 'no longer on'} your always-keep list.")
        except OSError as e:
            self.app.message(f'Your always-keep list could not be saved: {e}', TITLE, 'error')
        self.show_choices()

    def report(self, text):
        """Says what was done, here and beside the big box."""
        self.tell(text)
        if self.big():
            self.big().say(C.readable(text))

    @staticmethod
    def saved():
        from .export_roms import read_devices
        try:
            return sorted(read_devices(), key=lambda d: d['Name'].lower())
        except (OSError, ValueError):
            return []

    def files_of(self, r):
        """Its files in the system's folder (a hack in a folder of its own: all of that folder)."""
        parts = r['Path'].split('/')
        if r['Type'] != 'Hack' or len(parts) < 3:
            return [r['Path']]
        start = '/'.join(parts[:2]) + '/'
        return [start + f for f in P.export_files(os.path.join(self.target, r['System'], *parts[:2]))]

    def goes(self, d):
        """Does this device always get the game?"""
        try:
            return self.sel['Path'].lower() in P.read_always(os.path.join(self.target, self.sel['System']), d['Name'])
        except (OSError, ValueError):
            return False

    def places(self, r):
        """The export's systems its file belongs to (a folder can hold two: Mega Drive and 32X)."""
        from . import export_roms as E
        leaf = r['Path'].split('/')[-1]
        out = []
        for s in E.LAYOUT:
            folder, prefix = P.device_folder('', s['Source'])
            if folder.lower() == r['System'].lower() and r['Path'].lower().startswith(prefix.lower()) and (not s.get('Filter') or s['Filter'](leaf)):
                out.append(s)
        return out

    def on_send(self, at=None):
        """The saved devices, with a tick for those that always get it."""
        from . import export_roms as E
        r, T = self.sel, self.T
        if r is None:
            return
        m = self.app.tk.Menu(self.w, tearoff=0, font=self.app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], disabledforeground=T['Muted'],
                             selectcolor=T['Gold'])
        places, self.ticks = self.places(r), []
        for d in self.saved():
            kind = d.get('Device') or 'Generic'
            can = not places or kind not in E.DEVICES or kind == 'Generic' or any(E.target_of(s, kind, None) for s in places)
            v = self.app.tk.BooleanVar(value=self.goes(d))
            self.ticks.append(v)
            m.add_checkbutton(label=d['Name'] + ('' if can else f" (has no place for {r['System']})"), variable=v, command=lambda d=d, v=v: self.always(d, v.get()), state='normal' if can else 'disabled')
        if not self.ticks:
            m.add_command(label='No saved devices yet: save one on the Devices tab', state='disabled')
        self.last_menu = m
        try:
            at = at or self.send
            m.tk_popup(at.winfo_rootx(), at.winfo_rooty() + at.winfo_height())
        finally:
            m.grab_release()

    def always(self, d, on):
        """This device always gets the game from now on, or no longer."""
        r, who = self.sel, d['Name']
        try:
            P.save_device_choices(self.target, who, [(r['System'], f, on, True) for f in self.files_of(r)])
        except OSError as e:
            self.app.message(f'This could not be saved: {e}\n\nIs the list open in another program?', TITLE, 'error')
            return
        self.show_choices()
        off = on and self.turned_off(d, r)
        self.report(f"{r['Game']} {'stays home: ' + r['System'] + ' is turned off for ' + who if off else 'always goes to ' + who if on else 'goes to ' + who + ' only if its rules say so'}.")

    def turned_off(self, d, r):
        """Its system is off for this device, so it would not go: turn it on? True when it stays off."""
        from . import askwin
        from . import export_roms as E
        from .gui import DEVICE_NAMES
        on, names = d.get('Systems') or [], [s['Name'] for s in self.places(r)]
        if not on or not names or any(x in on for x in names):   # (none chosen: it gets the systems ticked for runs)
            return False
        if not askwin.askyesno(TITLE, f"{r['System']} is turned off for {d['Name']}, so this game does not go there.\n\n"
                               f"Turn {r['System']} on for {d['Name']}? (You find this under Device rules..., on the Devices tab.)", parent=self.big().w if self.big() else self.w):
            return True
        add = {x for x in next((g for g in DEVICE_NAMES.values() if names[0] in g), names)}
        new = [s['Name'] for s in E.LAYOUT if s['Name'] in on or s['Name'] in add]
        if (self.app.device_profile() or '').lower() == d['Name'].lower():
            self.app.turn_on_systems(new)
        else:
            E.save_device(dict(d, Systems=new))
        return False

    def big(self):
        """The window with this game, big, when it is open."""
        return self.box_ if self.box_ and self.box_.w.winfo_exists() else None

    def on_big(self):
        """Takes the box off the shelf: the game in a window of its own."""
        from .gamewin import Box
        if self.sel is None:
            return
        if not self.big():
            self.box_ = Box(self)
            self.box_.known(self.sel, self.more)
        self.box_.w.lift()
        self.box_.w.focus_set()

    def cover_file(self, r):
        if not r['Art'] or r['Art'][0] in self.bad:
            return None
        try:
            if self.app.pillow()[0]:
                return CV.load(self.app, r['Art'][0], (400, 400))
            with open(r['Art'][0], 'rb') as f:
                return f.read()
        except OSError:
            return None

    def path(self, r):
        return os.path.join(self.target, r['System'], *r['Path'].split('/'))

    def show_facts(self, got):
        rows, self.loaded_cover, self.more = got
        if self.big():
            self.big().known(self.sel, self.more)
        wall, f = self.layout.get() == WALL, self.facts
        f.configure(tabs=(64,) if wall else (64, 300, 364))
        f.tag_configure('row', lmargin2=64)
        f.delete('1.0', 'end')
        half = len(rows) if wall else -(-len(rows) // 2)
        for i in range(half):
            for j, (a, t) in enumerate(rows[i::half] if half else ()):
                f.insert('end', '\t' * bool(j) + a + '\t', 'what')
                f.insert('end', C.readable(t), 'row')
            f.insert('end', '\n')
        self.show_cover(self.loaded_cover)

    def show_cover(self, x):
        """The box in the part with the facts, and the facts beside or below it."""
        self.cover = None
        wide, high = getattr(self, 'fit_cover', (170, 112))
        try:
            if isinstance(x, bytes):
                p = self.app.tk.PhotoImage(master=self.w, data=x)
                z, s = whole_steps(p.width(), p.height(), (wide, high))
                self.cover = (p.zoom(z) if z > 1 else p).subsample(s)
            elif x is not None:
                x = x.copy()
                x.thumbnail((wide, high))
                self.cover = self.app.pillow()[1].PhotoImage(x, master=self.w)
        except Exception:
            pass
        W_, H_ = (self.cover.width(), self.cover.height()) if self.cover else (0, 0)
        self.pic.configure(image=self.cover or '', text='')
        if self.layout.get() == WALL:
            if self.cover:
                self.pic.place(x=(BESIDE - 2 - W_) // 2, y=14, width=W_, height=H_)
            else:
                self.pic.place_forget()
            y = H_ + 28 if H_ else 14
            self.name.configure(wraplength=BESIDE - 30)
            self.name.place(x=14, y=y, width=BESIDE - 28)
            self.name.update_idletasks()
            self.facts.place(x=14, y=y + self.name.winfo_reqheight() + 8, width=BESIDE - 28, height=max(20, min(230, (self.size[1] if self.size else 760) - 98 - 78 - y - self.name.winfo_reqheight() - 8)))
        else:
            if self.cover:
                self.pic.place(x=12, y=(PANEL - 2 - H_) // 2, width=W_, height=H_)
            else:
                self.pic.place_forget()
            x = W_ + 28 if W_ else 14
            self.name.configure(wraplength=0)
            wide = self.size[0] - 24 - x - 14 - (SIDE + 14 if self.sel else 0) if self.size else 500
            self.name.place(x=x, y=12, width=wide)
            self.facts.place(x=x, y=40, width=wide, height=PANEL - 50)
        self.show_choices()

    def clear(self):
        self.sel, self.loaded_cover = None, None
        self.asking += 1
        self.app.enable(self.file, False)
        self.name.configure(text='Press a box to see more about the game')
        self.facts.delete('1.0', 'end')
        self.facts.insert('end', 'The arrow keys walk along the boxes.\nPress a box twice, or press Enter, to take it off the shelf and see it big.', 'what')
        self.show_cover(None)

    def find_row(self, r):
        """(shelf, place on it), or (row, place in it) on the wall; None when it isn't there."""
        for n, them in enumerate([x[0] for x in row[2]] for row in self.rows) if self.layout.get() == WALL else enumerate(g[1] for g in self.groups):
            for i, x in enumerate(them):
                if x is r:
                    return n, i
        return None

    def bring(self, r):
        """Scrolls until a game is in view."""
        where = self.find_row(r)
        if not where:
            return
        n, i = where
        if self.layout.get() == WALL:
            y, h = self.rows[n][0], self.rows[n][1] + 6
        else:
            y, h = n * self.block, self.block + 6
            name, rows = self.groups[n]
            at = self.at.get(name, 0)
            if i < at:
                self.at[name] = i
            else:
                while at < i and sum(size_of(self.ratio(x) or .72, SIZES[self.step])[0] + 10 for x in rows[at:i + 1]) > self.wide - 60:
                    at += 1
                self.at[name] = at
        if y < self.y:
            self.y = y
        elif y + h > self.y + self.high:
            self.y = y + h - self.high

    def walk(self, across, down):
        """The arrow keys."""
        self.way = across, down
        where = self.find_row(self.sel) if self.sel is not None else None
        if not where:
            first = next((s for s in sorted(self.spots, key=lambda s: (s[5], s[6], s[1], s[0])) if s[1] >= -4 and s[0] >= 0), None)
            return self.choose(first[4], True) if first else None
        n, i = where
        lines = [[x[0] for x in row[2]] for row in self.rows[max(0, n - 1):n + 2]] if self.layout.get() == WALL else [g[1] for g in self.groups[max(0, n - 1):n + 2]]
        n -= max(0, n - 1)
        if across:
            i += across
            if self.layout.get() == WALL and not 0 <= i < len(lines[n]):
                n, i = n + across, 0 if across > 0 else -1
                if not 0 <= n < len(lines):
                    return
            if not -1 <= i < len(lines[n]) or i < 0 and self.layout.get() != WALL:
                return
            return self.choose(lines[n][i], True)
        if down and 0 <= n + down < len(lines):
            at = next((s for s in self.spots if s[4] is self.sel), None)
            there = lines[n + down]
            if self.layout.get() == WALL:
                row = self.rows[self.find_row(self.sel)[0] + down][2]
                mid = (at[0] + at[2]) / 2 if at else 0
                return self.choose(min(row, key=lambda x: abs(x[1] + x[2] / 2 - mid))[0], True)
            name = self.groups[self.find_row(self.sel)[0] + down][0]
            j, x, mid = self.at.get(name, 0), 16, (at[0] + at[2]) / 2 if at else 16
            while j < len(there) - 1:
                w = size_of(self.ratio(there[j]) or .72, SIZES[self.step])[0]
                if x + w + 5 > mid:
                    break
                x += w + 10
                j += 1
            self.choose(there[j], True)

    # -------------------------------------------------------------- the shelves
    def slide_by(self, n, step):
        """A shelf full of boxes further, or back."""
        name, rows = self.groups[n]
        at, room, x = self.at.get(name, 0), self.wide - 60, 0
        j = first = at if step > 0 else at - 1
        while 0 <= j < len(rows):
            x += size_of(self.ratio(rows[j]) or .72, SIZES[self.step])[0] + 10
            if x > room and j != first:
                break
            j += step
        self.at[name] = max(0, min(j if step > 0 else j + 1, len(rows) - 1))
        self.draw()

    def slide_shelf(self, e, step):
        if self.layout.get() != WALL:
            n = int((self.y + self.view + e.y - 6) // self.block)
            if 0 <= n < len(self.groups):
                name, rows = self.groups[n]
                self.at[name] = max(0, min(self.at.get(name, 0) + step, len(rows) - 1))
                self.draw()
        return 'break'

    def open_shelf(self, name):
        """All of a shelf, as a wall."""
        self.back = self.layout.get(), self.system.get(), self.genre.get(), self.y, dict(self.at)
        (self.system if self.layout.get() == BY_SYSTEM else self.genre).set(name if name != NO_GENRE else GENRES)
        if name == NO_GENRE:
            self.find.set('')
        self.layout.set(WALL)
        self.changed()

    def to_shelves(self):
        if not self.back or self.layout.get() != WALL:
            return
        layout, system, genre, y, at = self.back
        self.back = None
        self.layout.set(layout)
        self.system.set(system)
        self.genre.set(genre)
        self.changed()
        self.y, self.at, self.last = y, at, None
        self.dirty = True

    def changed(self, stay=False):
        self.place()
        self.refill(stay)
        if self.sel is not None:
            self.choose(self.sel, True)

    def on_system(self):
        if self.system.get() != N.ALL and self.layout.get() == BY_SYSTEM:
            self.back = BY_SYSTEM, N.ALL, self.genre.get(), self.y, dict(self.at)
            self.layout.set(WALL)
        elif self.system.get() == N.ALL and self.back and self.back[0] == BY_SYSTEM:
            return self.to_shelves()
        self.changed()

    def on_genre(self):
        if self.genre.get() != GENRES and self.layout.get() == BY_GENRE:
            self.back = BY_GENRE, self.system.get(), GENRES, self.y, dict(self.at)
            self.layout.set(WALL)
        elif self.genre.get() == GENRES and self.back and self.back[0] == BY_GENRE:
            return self.to_shelves()
        self.changed()

    def on_layout(self):
        self.back = None
        if self.layout.get() == BY_SYSTEM:
            self.system.set(N.ALL)
        elif self.layout.get() == BY_GENRE:
            self.genre.set(GENRES)
        self.remember()
        self.changed()

    def on_sort(self):
        self.remember()
        self.refill()

    def on_find(self):
        if self.find.get():
            self.hint.place_forget()
        else:
            self.hint.place(x=828, y=16, height=18)
        if self.later:
            self.w.after_cancel(self.later)
        self.later = self.w.after(150, self.refill)

    # -------------------------------------------------------------- how big
    def draw_slide(self):
        c, T, x = self.slide, self.T, 6 + self.step * 96 // (len(SIZES) - 1)
        c.delete('all')
        c.create_rectangle(4, 11, 108, 15, fill=T['Border'], width=0)
        c.create_rectangle(4, 11, x, 15, fill=T['Gold'], width=0)
        c.create_rectangle(x - 4, 5, x + 6, 21, fill=T['Gold'], width=0)

    def on_slide(self, e):
        self.resize(round((e.x - 6) * (len(SIZES) - 1) / 96))

    def resize(self, step):
        step = max(0, min(step, len(SIZES) - 1))
        if step != self.step:
            at = self.y / max(1, self.total())
            self.step = step
            self.draw_slide()
            self.again()
            self.y = at * self.total()
            if self.sel is not None and any(s[4] is self.sel for s in self.spots):
                self.bring(self.sel)
            self.remember()
            self.draw()
        return 'break'

    def remember(self):
        self.app.settings.update(WallLayout=self.layout.get(), WallSort=self.sort.get(), WallSize=self.step, WallMoves=bool(self.moves.get()))
        self.app.save_settings()

    # -------------------------------------------------------------- the buttons
    def on_lucky(self):
        rows = list(self.wall) or [r for _, g in self.groups for r in g]
        rows = [r for r in rows if r is not self.sel] or rows
        if self.layout.get() == WALL:
            rows = rows[:self.laid]   # (those that are on it already)
        if rows:
            self.choose(N.draw(rows, 1)[0], True)
            self.c.focus_set()

    def on_file(self):
        from . import gui
        if self.sel is not None:
            p = self.path(self.sel)
            gui.show_folder(self.app, os.path.dirname(p), os.path.basename(p))

    def escape(self):
        if self.find.get():
            self.find.set('')
            self.c.focus_set()
        elif self.back and self.layout.get() == WALL:
            self.to_shelves()
        else:
            self.close()
        return 'break'

    def close(self):
        self.w.destroy()

    def gone(self):
        if not self.stop:
            self.stop = True
            self.pool.shutdown(wait=False, cancel_futures=True)
            if self.done and not self.why:
                self.sizes.save([r['Art'][0] for rows in self.by.values() for r in rows if r['Art']])


def show(app):
    """Opens the wall, or brings it to the front."""
    old = getattr(app, 'cover_wall', None)
    if old and old.w.winfo_exists():
        old.w.deiconify()
        old.w.lift()
        return old
    app.cover_wall = Wall(app)
    return app.cover_wall
