"""Choosing a folder or a file, in the window's own look, in the place of the system's own windows.

The names and answers are those of tkinter's filedialog: askdirectory, askopenfilename, askopenfilenames, asksaveasfilename ('' or () when
nothing was chosen). Nothing on the disk is changed here, except that New folder makes one. The system's own window is a button away."""

import fnmatch
import json
import os
import re
import stat
import sys
import threading
import time

from . import altnames as AN
from . import askwin
from . import common as C

KEPT = os.path.join(C.USER_DIR, 'places.json')   # {Pinned: [folder...], Last: folder}
WIDE, HIGH, SIDE = 760, 500, 190
AT_ONCE = 400        # rows put in the table in one go, so that a folder with 30,000 files doesn't hold up the window
COMPUTER = ''        # the place above the drives
SYSTEM = "Windows' own..." if C.IS_WINDOWS else "System's own..."
FOLDER = ('.gggg.......', 'gggggggggggg', 'glllllllllgg', 'gllllllllllg', 'gllllllllllg', 'gllllllllllg', 'gllllllllllg', 'gllllllllllg', 'gggggggggggg')
DISK = ('............', '.pppppppppp.', 'pwwwwwwwwwwp', 'pwwwwwwwwwwp', 'pppppppppppp', 'pbbbbbbbbgbp', 'pbbbbbbbbbbp', 'pppppppppppp', '............')
PAPER = ('.pppppppp...', '.pwwwwwwpp..', '.pwwwwwwppp.', '.pwwwwwwwwp.', '.pwbbbbbbwp.', '.pwwwwwwwwp.', '.pwbbbbbbwp.', '.pwwwwwwwwp.', '.pppppppppp.')


# ------------------------------------------------------------------ what is there
def kept():
    try:
        with open(KEPT, encoding='utf-8') as f:
            x = json.load(f)
        x = x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        x = {}
    return {'Pinned': [p for p in x.get('Pinned') or [] if isinstance(p, str)] if isinstance(x.get('Pinned'), list) else [], 'Last': x['Last'] if isinstance(x.get('Last'), str) else ''}


def keep(**new):
    x = dict(kept(), **new)
    try:
        C.mkdir(os.path.dirname(KEPT))
        with open(KEPT + '.part', 'w', encoding='utf-8') as f:
            json.dump(x, f, indent=2)
        C.replace(KEPT + '.part', KEPT)
    except OSError:
        pass   # (only a convenience)


def size_text(n):
    for unit, by in (('GB', 1e9), ('MB', 1e6), ('KB', 1e3)):
        if n >= by:
            return f'{n / by:,.1f} {unit}' if n < 10 * by else f'{n / by:,.0f} {unit}'
    return f'{n} B'


def free_text(path):
    import shutil
    try:
        return size_text(shutil.disk_usage(path).free) + ' free'
    except (OSError, ValueError):
        return ''


def near_home():
    """[(name, folder)] of Home, Desktop and Downloads, where this system really keeps them (OneDrive moves the Desktop, and Linux gives it a name in your language)."""
    home = os.path.expanduser('~')
    at = {n: os.path.join(home, n) for n in ('Desktop', 'Downloads')}
    try:
        if C.IS_WINDOWS:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
                for n, v in (('Desktop', 'Desktop'), ('Downloads', '{374DE290-123F-4565-9164-39C4925E467B}')):
                    try:
                        at[n] = os.path.normpath(os.path.expandvars(winreg.QueryValueEx(k, v)[0]))
                    except OSError:
                        pass
        elif sys.platform != 'darwin':
            with open(os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.join(home, '.config'), 'user-dirs.dirs'), encoding='utf-8') as f:
                for n, p in re.findall(r'^XDG_(DESKTOP|DOWNLOAD)_DIR="(.+)"', f.read(), re.M):
                    at['Desktop' if n == 'DESKTOP' else 'Downloads'] = p.replace('$HOME', home)
    except (OSError, ValueError):
        pass
    return [('Home', home)] + [(n, p) for n, p in at.items() if not C.same_path(p, home) and os.path.isdir(p)]


def drives(tell=None):
    """[(folder, its name, room)] of the drives and cards that are there now. Not for the window's own thread: a network drive that is
    off takes ten seconds to say so. tell(list) gets what is known before that."""
    out = []
    if C.IS_WINDOWS:
        import ctypes
        k = ctypes.windll.kernel32
        old = k.SetErrorMode(1)   # (no "insert a disk" box for an empty card reader)
        try:
            bits = k.GetLogicalDrives()
            ds = [f'{chr(65 + i)}:\\' for i in range(26) if bits >> i & 1]
            far = [d for d in ds if k.GetDriveTypeW(ctypes.c_wchar_p(d)) == 4]   # (4: a network drive, which may be asleep)
            for d in [d for d in ds if d not in far] + far:
                name = ctypes.create_unicode_buffer(261)
                if d in far and tell:
                    tell(sorted(out + [(x, f'{x[:2]} network drive', '') for x in far if x not in [o[0] for o in out]]))
                if k.GetVolumeInformationW(ctypes.c_wchar_p(d), name, 261, None, None, None, None, 0):
                    out.append((d, f'{d[:2]} {name.value}'.strip(), free_text(d)))
                elif d in far:
                    out.append((d, f'{d[:2]} network drive', 'not connected'))
            out.sort()
        finally:
            k.SetErrorMode(old)
        return out
    user = os.path.basename(os.path.expanduser('~'))
    roots = ['/Volumes'] if sys.platform == 'darwin' else [f'/run/media/{user}', f'/media/{user}', '/media', '/mnt']
    for r in roots:
        try:
            for n in sorted(os.listdir(r), key=str.lower):
                p = os.path.join(r, n)
                if os.path.ismount(p) and p not in [x[0] for x in out]:
                    out.append((p, n, free_text(p)))
        except OSError:
            pass
    return [('/', 'This computer (/)', free_text('/'))] + out


def up_from(d):
    """The folder above; COMPUTER above a drive."""
    above = os.path.dirname(d.rstrip('\\/') or d) if d else COMPUTER
    return COMPUTER if not d or C.same_path(above, d) or above == d or (C.IS_WINDOWS and (re.fullmatch(r'[A-Za-z]:\\?', d) or d.startswith('\\\\') and d.strip('\\').count('\\') < 2)) else above


def crumbs(d):
    """[(what it is called, its folder)] from the drive down to d."""
    out = []
    while d:
        above = up_from(d)
        out.append((os.path.basename(d.rstrip('\\/')) if above != COMPUTER else d.rstrip('\\') or d, d))
        d = above
    return [('This computer', COMPUTER)] + out[::-1] if out else [('This computer', COMPUTER)]


def typed_path(text, here):
    """What was typed or pasted as a folder or file: quotes, ~ and %NAMES% are fine, and one without a drive counts from here."""
    t = os.path.expandvars(os.path.expanduser((text or '').strip().strip('"').strip()))
    if not t:
        return ''
    if C.IS_WINDOWS and re.fullmatch(r'[A-Za-z]:', t):
        t += '\\'
    return os.path.normpath(t if os.path.isabs(t) else os.path.join(here or os.path.expanduser('~'), t))


def read(d):
    """[(is it a folder, name, size, changed, hidden)] of what is in d. Raises OSError."""
    out = []
    with os.scandir(d) as it:
        for e in it:
            try:
                folder = e.is_dir()
                s = e.stat(follow_symlinks=False)
                hidden = e.name.startswith('.') or bool(getattr(s, 'st_file_attributes', 0) & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM))
                out.append((folder, e.name, s.st_size, s.st_mtime, hidden))
            except OSError:   # (gone just now, or not ours to look at)
                out.append((False, e.name, 0, 0, True))
    return out


def natural(name):
    """Sorts 'Disc 2' before 'Disc 10'."""
    return [(0, int(x), '') if x.isdigit() else (1, 0, x) for x in re.split(r'([0-9]+)', name.lower()) if x]


def why_not(e, d):
    """Why a folder can't be shown, in plain words."""
    if isinstance(e, PermissionError):
        return 'This computer does not let you look in there.'
    if isinstance(e, FileNotFoundError) or not os.path.exists(d):
        return 'It is not there now. Is its drive or card plugged in?'
    return f'It can not be read: {e.strerror or e}.'


def about(d):
    """One line on a folder: what it is, as far as these tools know it, and the room there. Not for the window's own thread."""
    if not d:
        return '', False
    what = ''
    try:
        from .export_roms import looks_like
        kind = looks_like(d)
        if any(os.path.exists(os.path.join(d, n, '_cleanup report.csv')) for n in os.listdir(d)[:400]):
            what = "It's Boffo! (a collection made by these tools)"
        elif kind:
            what = f'This looks like {kind}' if kind in ('RetroArch',) else f'This looks like a {kind} device' if kind[0] not in 'AEO' else f'This looks like an {kind} device'
    except OSError:
        pass
    room = free_text(d)
    return '. '.join(x for x in (what, room[:1].upper() + room[1:] if room else '') if x) + ('.' if what or room else ''), bool(what)


# ------------------------------------------------------------------ the window
class Pick:
    """mode: 'folder', 'file', 'files' or 'save'. ask() gives what was chosen, or None. (mode 'look': the Files window, fileswin.py, is built on this.)"""
    wide, high, least = WIDE, HIGH, (640, 400)
    columns = (('#0', 'Name', 320, 'w'), ('Size', 'Size', 84, 'center'), ('Changed', 'Changed', 104, 'center'))

    def __init__(self, app, mode, title, start='', types=(), name='', ext='', parent=None, overwrite=True):
        from .gui import Tooltip
        tk, T = app.tk, app.theme
        self.app, self.mode, self.title, self.ext, self.overwrite, self.types = app, mode, title, ext, overwrite, [(n, p.split() if isinstance(p, str) else list(p)) for n, p in types]
        self.answer, self.here, self.behind, self.ahead, self.all, self.shown, self.job, self.out = None, None, [], [], [], [], 0, {}
        self.sort, self.down, self.system, self.sides, self.disks, self.later, self.pending = 'Name', False, False, [], [], None, None
        self.more, self.counts, self.called, self.titles = {}, {}, {}, {}   # (for the Files window: what its last column says, how many things are in a folder, and headings)
        over = (parent or app.root).winfo_toplevel()
        self.w = w = tk.Toplevel(over, bg=T['Surface'])
        w.withdraw()
        w.title({'folder': 'Choose a folder', 'save': 'Save as'}.get(mode, 'Choose a file' if mode == 'file' else 'Choose files'))
        if over.winfo_viewable() and mode != 'look':
            w.transient(over)
        b = app.button
        self.back = b(w, '<', 12, 10, 33, 26, command=self.go_back)
        self.fore = b(w, '>', 51, 10, 33, 26, command=self.go_forward)
        self.up = b(w, 'Up', 90, 10, 38, 26, command=lambda: self.go(up_from(self.here)))
        for x, t in ((self.back, 'Back (Alt+Left)'), (self.fore, 'Forward (Alt+Right)'), (self.up, 'The folder above (Backspace)')):
            Tooltip(x, t)
        self.path = tk.Canvas(w, bg=T['Input'], highlightthickness=1, highlightbackground=T['Border'], bd=0)
        Tooltip(self.path, 'Press a folder to go there. Press beside them to type or paste one (Ctrl+L).')
        self.typing = tk.StringVar(w)
        self.box = self.entry(self.typing)
        self.find = tk.StringVar(w)
        self.finder = self.entry(self.find)
        self.hint = tk.Label(w, text='Find...', font=app.font, fg=T['Muted'], bg=T['Input'], bd=0, padx=0, pady=0, cursor='xterm')
        self.says = tk.Label(w, text=title, font=app.look.voice(title, app.bold), fg=T['Gold'], bg=T['Surface'], anchor='w')
        self.side = tk.Canvas(w, bg=T['Input'], highlightthickness=1, highlightbackground=T['Border'], bd=0)
        self.icons = {k: self.icon(r, c) for k, r, c in (('folder', FOLDER, {'g': '#c98a12', 'l': '#ffd23f'}), ('dim', FOLDER, {'g': T['Border'], 'l': T['Muted']}),
                                                         ('drive', DISK, {'p': T['Muted'], 'w': T['Text'], 'b': T['Border'], 'g': T['Good']}),
                                                         ('file', PAPER, {'p': T['Muted'], 'w': T['Text'], 'b': '#a24dff'}), ('other', PAPER, {'p': T['Border'], 'w': T['Input'], 'b': T['Border']}))}
        self.table = tv = app.ttk.Treeview(w, columns=[c[0] for c in self.columns[1:]], show='tree headings', style='Progress.Treeview', selectmode='extended' if mode in ('files', 'look') else 'browse')
        for c, text, wide, side in self.columns:
            tv.heading(c, text=text, anchor=side, command=lambda n=c: self.sort_by('Name' if n == '#0' else n))
            tv.column(c, width=wide, minwidth=60, anchor=side, stretch=c == '#0')
        tv.tag_configure('other', foreground=T['Muted'])
        AN.RowTip(tv, lambda iid: AN.told(', '.join(self.others(self.shown[int(iid)]))) if iid.isdigit() and int(iid) < len(self.shown) else '')
        AN.start(w, self.named)
        self.bar = app.ttk.Scrollbar(w, orient='vertical', command=tv.yview)
        from .gridlines import Grid
        self.grid = Grid(app, tv, self.bar.set)
        self.empty = tk.Label(tv, font=app.font, fg=T['Muted'], bg=T['Input'], justify='left', anchor='nw')
        self.note = tk.Label(w, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w')
        self.name = tk.StringVar(w, name)
        self.named = tk.Label(w, text='Name:', font=app.font, fg=T['Text'], bg=T['Surface'], anchor='w')
        self.namer = self.entry(self.name)
        self.hidden = app.check(w, 'Hidden ones too', 0, 0, False, 130)
        self.hide_box = w.winfo_children()[-1]
        self.every = app.check(w, 'All files', 0, 0, False, 90)
        self.every_box = w.winfo_children()[-1]
        for v in (self.hidden, self.every):
            v.trace_add('write', lambda *_: self.fill())
        self.new = b(w, 'New folder', 12, 0, 98, 28, command=self.new_folder)
        self.pin = b(w, 'Pin', 114, 0, 70, 28, command=self.pin_it)
        Tooltip(self.pin, 'Keeps this folder in the list on the left, or takes it out again.')
        self.own = b(w, SYSTEM, 0, 0, 128, 28, command=self.to_system)
        Tooltip(self.own, 'The window other programs use for this. For a place that is not listed here, such as another computer on your network.')
        self.ok = b(w, {'folder': 'Use this folder', 'save': 'Save here'}.get(mode, 'Choose'), 0, 0, 128, 28, 'primary', command=self.take)
        self.no = b(w, 'Cancel', 0, 0, 90, 28, command=self.close)
        self.typing_now = False
        w.bind('<Configure>', lambda e: e.widget is w and self.place())
        for keys, f in (('<Escape>', self.escape), ('<Alt-Left>', self.go_back), ('<Alt-Right>', self.go_forward), ('<Alt-Up>', lambda: self.go(up_from(self.here))), ('<F5>', lambda: self.go(self.here, False)),
                        ('<Control-l>', self.type_it), ('<Control-f>', self.finder.focus_set), ('<Control-h>', lambda: self.hidden.set(not self.hidden.get()))):
            w.bind(keys, lambda e, f=f: (f(), 'break')[1])
        w.protocol('WM_DELETE_WINDOW', self.close)
        tv.bind('<Double-1>', lambda e: tv.identify_row(e.y) and tv.identify_region(e.x, e.y) in ('cell', 'tree') and self.open())
        tv.bind('<Return>', lambda e: self.open())
        tv.bind('<BackSpace>', lambda e: self.go(up_from(self.here)))
        tv.bind('<Key>', self.jump)
        tv.bind('<<TreeviewSelect>>', lambda e: self.picked())
        self.path.bind('<Button-1>', self.on_path)
        self.path.bind('<Motion>', lambda e: self.path.configure(cursor='hand2' if self.crumb_at(e.x) is not None else 'xterm'))
        self.box.bind('<Return>', lambda e: (self.typed(), 'break')[1])
        self.box.bind('<FocusOut>', lambda e: self.type_it(False))
        self.namer.bind('<Return>', lambda e: (self.take(), 'break')[1])
        self.finder.bind('<Return>', lambda e: self.first())
        self.finder.bind('<Down>', lambda e: self.first())
        self.find.trace_add('write', lambda *_: self.find_soon())
        self.hint.bind('<Button-1>', lambda e: self.finder.focus_set())
        self.side.bind('<Button-1>', lambda e: (lambda p: p is not None and self.go(p))(self.side_at(e.y)))
        self.side.bind('<Motion>', lambda e: self.side.configure(cursor='hand2' if self.side_at(e.y) is not None else ''))
        self.side.bind('<MouseWheel>', lambda e: self.side.yview_scroll(-1 if e.delta > 0 else 1, 'units'))
        self.side.bind('<Button-4>', lambda e: self.side.yview_scroll(-1, 'units'))
        self.side.bind('<Button-5>', lambda e: self.side.yview_scroll(1, 'units'))
        WIDE, HIGH = self.wide, self.high
        x = max(0, min(over.winfo_rootx() + (over.winfo_width() - WIDE) // 2, w.winfo_screenwidth() - WIDE - 16)) if over.winfo_viewable() else (w.winfo_screenwidth() - WIDE) // 2
        y = max(0, min(over.winfo_rooty() + 20, w.winfo_screenheight() - HIGH - 80)) if over.winfo_viewable() else (w.winfo_screenheight() - HIGH) // 3
        left = w.winfo_vrootx()
        if over.winfo_viewable() and left < 0:   # (a screen to the left of the main one)
            x = max(left, over.winfo_rootx() + (over.winfo_width() - WIDE) // 2)
        w.geometry(f'{WIDE}x{HIGH}+{x}+{y}')
        w.minsize(*self.least)
        self.mine, self.near, mine = [], near_home(), self.own_places()
        self.show_side()
        threading.Thread(target=self.look_for_mine, args=(mine,), daemon=True).start()
        threading.Thread(target=self.look_for_drives, daemon=True).start()
        first = self.start_at(start)
        self.place()
        w.deiconify()
        w.lift()
        self.go(first)
        (self.namer if mode == 'save' else tv).focus_set()
        if mode == 'save':
            self.namer.select_range(0, len(os.path.splitext(name)[0]))
        self.tick()

    def entry(self, v):
        T = self.app.theme
        return self.app.tk.Entry(self.w, textvariable=v, font=self.app.font, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat', highlightthickness=1, highlightbackground=T['Border'],
                                 highlightcolor=T['Gold'])

    def icon(self, rows, colors):
        p = self.app.tk.PhotoImage(master=self.w, width=14, height=9)
        for j, r in enumerate(rows):
            for i, c in enumerate(r):
                if c in colors:
                    p.put(colors[c], (i, j))
        return p

    def place(self):
        """Where everything goes, at the size the window has."""
        wide, high = max(self.w.winfo_width(), self.least[0]), max(self.w.winfo_height(), self.least[1])
        if self.w.winfo_width() < 50:   # (not on the screen yet)
            wide, high = self.wide, self.high
        if getattr(self, 'size', None) == (wide, high):
            return
        self.size = wide, high
        x, foot, right = SIDE + 20, high - 40, wide - 12
        self.path.place(x=134, y=10, width=right - 134 - 166, height=26)
        self.box.place_forget() if not self.typing_now else self.box.place(x=134, y=10, width=right - 134 - 166, height=26)
        self.finder.place(x=right - 160, y=10, width=160, height=26)
        self.hint.place(x=right - 154, y=14, height=18) if not self.find.get() else None
        self.side.place(x=12, y=46, width=SIDE, height=foot - 46 - 10)
        self.says.place(x=x, y=46, width=right - x, height=20)
        low = foot - 10 - 24 - (32 if self.mode == 'save' else 0)   # the table ends here
        self.table.place(x=x, y=70, width=right - x - 14, height=low - 70)
        self.bar.place(x=right - 14, y=70, width=14, height=low - 70)
        if self.mode == 'save':
            self.named.place(x=x, y=low + 7, width=44, height=22)
            self.namer.place(x=x + 48, y=low + 6, width=right - x - 48, height=24)
            low += 32
        boxes = 134 + (94 if len(self.types) > 1 else 0)
        self.note.place(x=x, y=low + 4, width=right - x - boxes, height=20)
        self.hide_box.place(x=right - 130, y=low + 3, width=130, height=22)
        if len(self.types) > 1:
            self.every_box.place(x=right - 228, y=low + 3, width=94, height=22)
        else:
            self.every_box.place_forget()
        for b, bx, bw in ((self.new, 12, 98), (self.pin, 116, 70), (self.own, right - 90 - 6 - 128 - 6 - 128, 128), (self.ok, right - 90 - 6 - 128, 128), (self.no, right - 90, 90)):
            b.place(x=bx, y=foot, width=bw, height=28)
        self.show_path()

    # ---- places
    def own_places(self):
        """[(heading, [(name, folder)])] of the folders these tools use; whether they are there is found out beside it (a drive may be asleep)."""
        from . import foldwin
        from .export_roms import read_devices
        seen, yours, devices = set(), [], []

        def add(to, name, p):
            p = os.path.normpath(p) if p else ''
            if p and os.path.isabs(p) and os.path.normcase(p) not in seen:
                seen.add(os.path.normcase(p))
                to.append((name, p))
        try:
            for name, _, var, _ in foldwin.rows(self.app):
                if name == 'Device':
                    continue
                ps = C.split_paths(var.get())
                for p in ps:
                    add(yours, name if len(ps) == 1 else os.path.basename(p.rstrip('\\/')) or p, p)
            for d in read_devices():
                add(devices, d['Name'], d.get('Destination') or '')
            add(devices, self.app.device.get() or 'Device', self.app.export_to.get().strip())
        except (Exception, SystemExit):
            pass   # (a list of shortcuts: never worth an error)
        return [('Yours', yours), ('Devices', devices)]

    def look_for_mine(self, mine):
        there = [(head, []) for head, _ in mine]
        for (_, to), (_, items) in zip(there, mine):
            for n, p in items:
                if os.path.isdir(p):
                    to.append((n, p))
                    self.out['mine'] = [(h, list(x)) for h, x in there]

    def look_for_drives(self):
        self.out['drives'] = drives(lambda x: self.out.update(drives=x))

    def show_side(self):
        from tkinter import font
        c, T, app = self.side, self.app.theme, self.app
        groups = self.mine + [('Pinned', [(os.path.basename(p.rstrip('\\/')) or p, p) for p in kept()['Pinned']]), ('This computer', self.near), ('Drives', [(n, p) for p, n, _ in self.disks])]
        m = font.Font(font=app.font)
        c.delete('all')
        self.sides, y = [], 8
        for head, items in groups:
            if not items:
                continue
            c.create_text(10, y, text=head, anchor='nw', font=app.head, fill=T['Gold'])
            y += 20
            for name, p in items:
                if self.here and C.same_path(p, self.here):
                    c.create_rectangle(2, y - 1, SIDE - 2, y + 18, fill=T['Border'], width=0)
                while m.measure(name) > SIDE - 42 and len(name) > 4:
                    name = name.rstrip('\u2026')[:-1] + '\u2026'
                c.create_image(10, y + 5, image=self.icons['drive' if head == 'Drives' else 'folder'], anchor='nw')
                c.create_text(30, y, text=name, anchor='nw', font=app.font, fill=T['Text'])
                self.sides.append((y - 1, y + 19, p))
                y += 20
            y += 8
        c.configure(scrollregion=(0, 0, SIDE, max(y, 10)), yscrollincrement=20)

    def side_at(self, y):
        y = self.side.canvasy(y)
        return next((p for a, b, p in self.sides if a <= y < b), None)

    def start_at(self, start):
        """The first folder there is: the one asked for (or the nearest above it), where you were last, home."""
        for p in (start, kept()['Last']):
            p = os.path.normpath(os.path.expanduser(p)) if p else ''
            while p and os.path.isabs(p):
                if os.path.isdir(p):
                    return p
                above = os.path.dirname(p)
                if above == p:
                    break
                p = above
        return os.path.expanduser('~')

    # ---- going somewhere
    def go(self, d, note=True):
        if d is None:
            return
        if note and self.here is not None and d != self.here:
            self.behind.append(self.here)
            self.ahead = []
        came, self.here = self.here, d
        self.pending = os.path.basename(came.rstrip('\\/')) or came if came and up_from(came) == d else None   # (coming from below: that one is picked)
        self.type_it(False)
        if self.find.get():
            self.find.set('')
        if self.later:   # (what was typed there counted for the folder before)
            self.w.after_cancel(self.later)
            self.later = None
        self.all, self.job = [], self.job + 1
        self.table.delete(*self.table.get_children())
        self.say('Reading...')
        self.note.configure(text='')
        self.show_path()
        self.show_side()
        self.state()

        if d == COMPUTER:   # (what is known is shown at once; what was put in since follows)
            self.show_drives()
            threading.Thread(target=self.look_for_drives, daemon=True).start()
            return

        def work(job=self.job):
            try:
                got, why = read(d), ''
            except OSError as e:
                got, why = [], why_not(e, d)
            if job != self.job:   # (somewhere else by now: a late answer must not take the place of the newer one)
                return
            self.out['list'] = job, got, why
            told = about(d if not why else '')
            if job == self.job:
                self.out['about'] = (job,) + told
        threading.Thread(target=work, daemon=True).start()

    def show_drives(self):
        if self.disks:
            self.all, self.why = [(True, p, 0, 0, False) for p, _, _ in self.disks], ''
            at = self.table.selection()
            self.pending = self.shown[int(at[0])][1] if at and int(at[0]) < len(self.shown) else self.pending
            self.fill()

    def go_back(self):
        if self.behind:
            self.ahead.append(self.here)
            self.go(self.behind.pop(), False)

    def go_forward(self):
        if self.ahead:
            self.behind.append(self.here)
            self.go(self.ahead.pop(), False)

    def tick(self):
        if not self.w.winfo_exists():
            return
        if 'mine' in self.out:
            self.mine = self.out.pop('mine')
            self.show_side()
        if 'drives' in self.out:
            self.disks = self.out.pop('drives')
            self.show_side()
            if self.here == COMPUTER:
                self.show_drives()
        if 'list' in self.out:
            job, got, why = self.out.pop('list')
            if job == self.job:
                self.all, self.why = got, why
                self.fill()
        if 'about' in self.out:
            job, text, known = self.out.pop('about')
            if job == self.job:
                self.note.configure(text=text, fg=self.app.theme['Good' if known else 'Muted'])
        self.w.after(40, self.tick)

    # ---- the table
    def fits(self, name):
        """A file of the kind that is looked for."""
        if not self.types:
            return True
        pats = self.types[-1 if self.every.get() else 0][1]
        return any(p in ('*', '*.*') or fnmatch.fnmatch(name.lower(), p.lower()) for p in pats)

    def fill(self):
        """Shows what is there, in order, with what was picked still picked. Files that can't be chosen are left out, except for a folder: there
        they show where you are."""
        at = self.chosen()
        if len(at) == 1 and not self.pending and self.here:
            self.pending = os.path.basename(at[0][1])
        find, hidden = self.find.get().strip().lower(), self.hidden.get()
        rows = [x for x in self.all if (hidden or not x[4]) and (not find or find in x[1].lower() or find in ', '.join(self.others(x)).lower() or find in self.titles.get(x[1], '').lower()) and (x[0] or self.mode == 'folder' or self.fits(x[1]))]
        rows.sort(key=lambda x: natural(x[1]))   # (those that are the same stay by name)
        rows.sort(key={'Name': lambda x: natural(self.titles.get(x[1]) or x[1]), 'Size': lambda x: 0 if x[0] else x[2], 'Changed': lambda x: x[3], 'Where': lambda x: self.more.get(x[1], '').lower()}[self.sort], reverse=self.down)
        rows.sort(key=lambda x: not x[0])
        for c, n, *_ in self.columns:
            self.table.heading(c, text=self.called.get(c, n) + ((' \u25be' if self.down else ' \u25b4') if c.replace('#0', 'Name') == self.sort else ''))
        self.shown = rows
        self.table.delete(*self.table.get_children())
        self.filling = self.job, id(rows)
        if not rows:
            left = sum(not x[0] for x in self.all)
            self.say(getattr(self, 'why', '') or ('Nothing here has that in its name.' if find else 'No file of this kind here.' + (' Tick All files to see the others.' if len(self.types) > 1 and not self.every.get() else '')
                     if left and self.mode != 'folder' else 'This folder is empty.'))
        else:
            self.say('')
        if self.pending and self.all and not any(x[1] == self.pending for x in rows):   # (the titles can be there before the files are)
            self.pending = None
        self.some(rows, 0, self.filling)
        self.state()

    def named(self):
        """The other names of games are there now."""
        if self.find.get():
            self.fill()

    def others(self, x):
        """The other names of a game in a system's folder."""
        system = os.path.basename((self.here or '').rstrip('\\/'))
        return [] if x[0] or not AN.knows(system) else AN.others(system, x[1])

    def some(self, rows, at, filling):
        if filling != self.filling or not self.w.winfo_exists():
            return
        drive = {p: (n, room) for p, n, room in self.disks} if self.here == COMPUTER else {}
        for i in range(at, min(at + AT_ONCE, len(rows))):
            folder, name, size, changed, _ = rows[i]
            when = time.strftime('%Y-%m-%d', time.localtime(changed)) if changed > 0 else ''
            text, room = drive.get(name, (name, ''))
            if name in self.titles:
                text = f'{self.titles[name]} ({name})'
            plain = folder or self.mode != 'folder'
            self.table.insert('', 'end', iid=str(i), text=' ' + C.readable(text), image=self.icons['drive' if self.here == COMPUTER else 'folder' if folder else 'file' if plain else 'other'],
                              values=(room if self.here == COMPUTER else self.counts.get(name, '') if folder else size_text(size), when, self.more.get(name, '')), tags=() if plain and not self.dull(name) else ('other',))
            if self.pending == name:
                self.pending = None
                self.table.selection_set(str(i))
                self.table.focus(str(i))
                self.table.see(str(i))
        if at + AT_ONCE < len(rows):
            self.w.after(1, lambda: self.some(rows, at + AT_ONCE, filling))

    def dull(self, name):
        return False

    def say(self, text):
        self.empty.configure(text=text)
        self.empty.place(x=10, y=30) if text else self.empty.place_forget()

    def sort_by(self, n):
        self.down = not self.down if n == self.sort else n != 'Name'
        self.sort = n
        self.fill()

    def find_soon(self):
        if self.find.get():
            self.hint.place_forget()
        else:
            self.size = None
            self.place()
        if self.later:
            self.w.after_cancel(self.later)
        self.later = self.w.after(120, self.fill)

    def first(self):
        """From the Find box into the list."""
        if self.table.get_children():
            i = self.table.get_children()[0]
            self.table.focus_set()
            self.table.selection_set(i)
            self.table.focus(i)
        return 'break'

    def jump(self, e):
        """Letters go to the next name that begins with them."""
        if not e.char or not e.char.isprintable() or e.state & 0x4:
            return
        now = time.time()
        self.letters = (self.letters if now - getattr(self, 'jumped', 0) < .8 else '') + e.char.lower()
        self.jumped = now
        have = self.table.get_children()
        at = next((i for i in have if (self.titles.get(self.shown[int(i)][1]) or self.shown[int(i)][1]).lower().startswith(self.letters)), None)
        if at:
            self.table.selection_set(at)
            self.table.focus(at)
            self.table.see(at)
        return 'break'

    def chosen(self):
        """What is picked in the table: [(is it a folder, its path)]."""
        rows = [self.shown[int(i)] for i in self.table.selection() if int(i) < len(self.shown)]
        return [(x[0], os.path.join(self.here, x[1]) if self.here else x[1]) for x in rows]

    def picked(self):
        got = self.chosen()
        if self.mode == 'save' and got and not got[0][0]:
            self.name.set(os.path.basename(got[0][1]))
        self.state()

    def state(self):
        """Which buttons work, and what the gold one does now."""
        got = self.chosen()
        folder = len(got) == 1 and got[0][0]
        if self.mode == 'folder':
            self.ok.configure(text='Use picked folder' if folder else 'Use this folder')
            on = folder or bool(self.here)
        elif self.mode == 'save':
            self.ok.configure(text='Open folder' if folder else 'Save here')
            on = folder or bool(self.here)
        else:
            self.ok.configure(text='Open folder' if folder else 'Choose')
            on = bool(got)
        self.app.enable(self.ok, on)
        for b, x in ((self.back, self.behind), (self.fore, self.ahead), (self.up, self.here), (self.new, self.here), (self.pin, self.here)):
            self.app.enable(b, bool(x))
        self.pin.configure(text='Unpin' if self.here and any(C.same_path(p, self.here) for p in kept()['Pinned']) else 'Pin')

    def open(self):
        """Enter, or two clicks: into a folder; a file is chosen."""
        got = self.chosen()
        if len(got) == 1 and got[0][0]:
            self.go(got[0][1])
        elif got and self.mode != 'folder':
            self.take()

    # ---- the path
    def show_path(self):
        from tkinter import font
        c, T, app = self.path, self.app.theme, self.app
        c.delete('all')
        self.at, parts = [], crumbs(self.here or COMPUTER)
        m, room = font.Font(font=app.font).measure, (self.size[0] if getattr(self, 'size', None) else self.wide) - 12 - 134 - 166 - 20
        if len(parts) > 1:
            parts = parts[1:]
        first = 0
        while first < len(parts) - 1 and sum(m(n) + 22 for n, _ in parts[first:]) + 20 > room:
            first += 1
        x = 8
        if first:
            c.create_text(x, 4, text='\u2026', anchor='nw', font=app.font, fill=T['Muted'])
            self.at.append((x - 4, x + 14, parts[first - 1][1]))
            x += 20
        for i, (n, p) in enumerate(parts[first:], first):
            while m(n) > room - 20 and len(n) > 4:
                n = n.rstrip('\u2026')[:-1] + '\u2026'
            c.create_text(x, 4, text=n, anchor='nw', font=app.font, fill=T['Gold' if i == len(parts) - 1 else 'Text'])
            self.at.append((x - 4, x + m(n) + 4, p))
            x += m(n) + 8
            if i < len(parts) - 1:
                c.create_text(x, 4, text='\u203a', anchor='nw', font=app.font, fill=T['Muted'])
                x += 14

    def crumb_at(self, x):
        return next((p for a, b, p in self.at if a <= x < b), None)

    def on_path(self, e):
        p = self.crumb_at(e.x)
        if p is None:
            self.type_it()
        elif p != self.here:
            self.go(p)

    def type_it(self, on=True):
        """The path as a box to type or paste in, in the place of its parts."""
        if on == self.typing_now:
            return
        self.typing_now = on
        if on:
            self.typing.set(self.here or '')
            self.box.place(x=134, y=10, width=self.size[0] - 12 - 134 - 166, height=26)
            self.box.focus_set()
            self.box.select_range(0, 'end')
        else:
            self.box.place_forget()
            if self.w.focus_get() is self.box:
                self.table.focus_set()

    def typed(self):
        p = typed_path(self.typing.get(), self.here)
        if p and os.path.isfile(p):
            if self.mode == 'save':
                self.name.set(os.path.basename(p))
            elif self.mode != 'folder':
                return self.done(p if self.mode == 'file' else (p,))
            p = os.path.dirname(p)
        if p:
            self.go(p)

    # ---- the buttons
    def new_folder(self):
        n = askwin.askstring('New folder', f'A new folder in {os.path.basename(self.here.rstrip(chr(92) + "/")) or self.here}. What is it called?', parent=self.w)
        n = (n or '').strip().rstrip('.')
        if not n:
            return
        from .filework import bad_name
        if bad_name(n):
            return askwin.showinfo('New folder', bad_name(n), parent=self.w)
        self.make(os.path.join(self.here, n))

    def make(self, p):
        try:
            if not os.path.isdir(p):
                os.mkdir(p)
        except OSError as e:
            return askwin.showerror('New folder', f'It could not be made: {e.strerror or e}.', parent=self.w)
        self.go(p)

    def pin_it(self):
        ps = kept()['Pinned']
        rest = [p for p in ps if not C.same_path(p, self.here)]
        keep(Pinned=rest if len(rest) < len(ps) else ps + [self.here])
        self.show_side()
        self.state()

    def to_system(self):
        self.system = True
        self.w.destroy()

    def take(self):
        got = self.chosen()
        folder = len(got) == 1 and got[0][0]
        if self.mode == 'folder':
            p = got[0][1] if folder else self.here
            if p:
                self.done(p)
        elif folder and not (self.mode == 'save' and self.w.focus_get() is self.namer):
            self.go(got[0][1])
        elif self.mode == 'save':
            self.save()
        else:
            files = [p for d, p in got if not d]
            if files:
                self.done(files[0] if self.mode == 'file' else tuple(files))

    def save(self):
        n = self.name.get().strip()
        if not n:
            return askwin.showinfo('Save as', 'Type a name for it first.', parent=self.w)
        p = typed_path(n, self.here)
        if os.path.isdir(p):
            self.name.set('')
            return self.go(p)
        if not os.path.isdir(os.path.dirname(p)):
            return askwin.showinfo('Save as', f'There is no such folder:\n{os.path.dirname(p)}', parent=self.w)
        if re.search(r'[<>:"|?*\x00-\x1f]' if C.IS_WINDOWS else r'\x00', os.path.basename(p)):
            return askwin.showinfo('Save as', 'A name can not have any of these in it: < > : " / \\ | ? *', parent=self.w)
        if self.ext and not os.path.splitext(p)[1]:
            p += self.ext if self.ext.startswith('.') else '.' + self.ext
        if self.overwrite and os.path.exists(p) and not askwin.askyesno('Save as', f'{os.path.basename(p)} is there already. Put the new one in its place?', icon='warning', parent=self.w):
            return
        self.done(p)

    def escape(self):
        """Out of the box that is typed in first, then out of the window."""
        if self.typing_now:
            self.type_it(False)
        elif self.find.get():
            self.find.set('')
            self.table.focus_set()
        else:
            self.close()

    def done(self, answer):
        self.answer = answer
        keep(Last=answer if self.mode == 'folder' else os.path.dirname(answer if isinstance(answer, str) else answer[0]))
        self.w.destroy()

    def close(self):
        self.w.destroy()

    def ask(self):
        """Waits for the answer. The window that held the clicks before gets them back."""
        root = self.app.root
        before = root.grab_current()
        self.w.grab_set()
        root.wait_window(self.w)
        try:
            if before is not None and before.winfo_exists():
                before.grab_set()
                before.focus_set()
        except self.app.tk.TclError:
            pass
        return self.answer


# ------------------------------------------------------------------ as tkinter's filedialog
def _ask(name, mode, none, o):
    from tkinter import filedialog
    f = askwin._system(name, 'filedialog')
    if not f:
        p = Pick(askwin.app, mode, o.get('title') or '', o.get('initialdir') or '', o.get('filetypes') or (), o.get('initialfile') or '', o.get('defaultextension') or '', o.get('parent'), o.get('confirmoverwrite', True))
        got = p.ask()
        if not p.system:
            return got or none
        f = getattr(filedialog, name)
        o = dict(o, initialdir=p.here or o.get('initialdir'))
    got = f(**{k: v for k, v in o.items() if v is not None})
    return (tuple(os.path.normpath(x) for x in got) if mode == 'files' else os.path.normpath(got)) if got else none


def askdirectory(**o):
    return _ask('askdirectory', 'folder', '', o)


def askopenfilename(**o):
    return _ask('askopenfilename', 'file', '', o)


def askopenfilenames(**o):
    return _ask('askopenfilenames', 'files', (), o)


def asksaveasfilename(**o):
    return _ask('asksaveasfilename', 'save', '', o)
