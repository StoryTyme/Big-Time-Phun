"""The other names of games: what Lolo no Daibouken is called elsewhere (Adventures of Lolo). Out of the game databases, which say what
versions belong together; nothing is looked up online. For the notes under the mouse in every list of games, the sign after a game whose
name here is not its English one, and for searches, which find a game by all of its names."""
import json
import os
import re
import subprocess
import sys
import threading

from . import common as C

SIGN = ' \u2248'   # after the name of a game with an English name elsewhere
MOST = 4           # names in a note
KEPT = os.path.join(C.USER_DIR, 'other-names.json')
FORM = 3           # of that file
ENGLISH = re.compile(r'^(USA|World|Europe|UK|Canada|Australia|New Zealand|United Kingdom|Ireland)$', re.I)
# a name only a prototype, a copy without a licence and the like has is no name of the game
NOT_ONE = re.compile(r'\((Proto|Possible Proto|Beta|Demo|Sample|Unl|Pirate|Aftermarket|Program|Test Program|Promo)\b|^\[BIOS\]', re.I)
NO_ENGLISH = re.compile(r'\((?!(?:[A-Z][a-z][,+-])*En[),+-])[A-Z][a-z](?:[,+][A-Z][a-z])*\)')   # (its languages, without English)
# sold again much later, for another machine or by collectors' shops
LATER = re.compile(r'\([^)]*(Collection|Museum|Archives|Virtual Console|Switch Online|Classic Mini|GameCube|Wii|3DS|Evercade|Retro-Bit|Mini|Steam|Limited Run|iam8bit|Strictly Limited|Anniversary|LodgeNet|e-Reader)\b[^)]*\)', re.I)
_index, _lock = {}, threading.Lock()


def _regions(name):
    m = re.match(r'^[^(]*\(([^)]+)\)', name)
    return re.split(r',\s*', m.group(1)) if m else []


def _titles(name):
    """The titles in a database name: 'Combat ~ Tank-Plus (USA)' has two."""
    return [C.format_title(t.strip()) for t in re.sub(r'\s*\(.*$', '', name).split(' ~ ') if t.strip()]


def _foreign(regions):
    """Not from a place where games are in English."""
    return bool(regions) and not any(ENGLISH.match(r) for r in regions)


def _plain(name):
    return re.sub(r'\.\w{1,4}$', '', name.replace('\\', '/').split('/')[-1]) if re.search(r'\.(zip|7z|\w{2,3})$', name, re.I) else name


def _build(dats):
    """{'names': {database name: [other titles, English ones first]}, 'titles': {'key|j': the same, for a name without its database's}}"""
    names, titles, clash = {}, {}, set()
    for path in dats:
        family = {}
        for g in C.parse_dat(path, apart=False).iter('game'):
            n = g.get('name') or ''
            family.setdefault(g.get('cloneof') or n, []).append(n)
        for some in family.values():
            known = {}   # {key: (title, from an English region, how many versions have it, and that was when it was new)}
            for n in some:
                if NOT_ONE.search(n):
                    continue
                english = not _foreign(_regions(n)) and not NO_ENGLISH.search(n)
                for t in _titles(n):
                    k = C.to_key(t)
                    was = known.get(k, (t, False, 0, False))
                    known[k] = (t if english and not was[1] else was[0], was[1] or english, was[2] + 1, was[3] or english and not LATER.search(n))
            for n in some:
                own = {C.to_key(t) for t in _titles(n)}
                rest = [x for k, x in known.items() if k not in own]
                rest = [t for t, *_ in sorted(rest, key=lambda x: (not x[1], -x[2], x[0].lower()))]
                foreign = _foreign(_regions(n))
                # (the sign is for a game without an English name of its own: Dr. Mario (Japan, USA) needs none; that Rockman X came out
                # under that name in a collection for a later console doesn't count)
                sign = foreign and not any(known[k][3] for k in own if k in known) and any(known[k][1] for k in known if k not in own)
                if rest:
                    names[n] = [int(sign)] + rest[:MOST]
                for k in own:
                    k = f"{k}|{'j' if foreign else ''}"
                    got = [int(sign)] + rest[:MOST]
                    if k in titles and titles[k] != got:
                        clash.add(k)   # (two games with this name: which one it is can't be told)
                    titles.setdefault(k, got)
    return {'names': names, 'titles': {k: v for k, v in titles.items() if len(v) > 1 and k not in clash}}


def _systems():
    from .clean_roms import SYSTEMS
    return {s['Folder']: s['Dats'] for s in SYSTEMS}


def _stamp(used):
    """What the names were made of: new databases, new names."""
    return [FORM] + sorted([os.path.basename(f), os.path.getsize(f), os.stat(f).st_mtime_ns] for fs in used.values() for f in fs)


def _kept(stamp):
    """The names as they were kept, or None when they are of other databases."""
    try:
        with open(KEPT, encoding='utf-8') as f:
            x = json.load(f)
        return x['Names'] if x['Of'] == stamp and isinstance(x['Names'], dict) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def make():
    """Reads the databases and keeps the names for the next time. Returns them."""
    used, out = _used(), {}
    for folder, fs in used.items():
        try:
            out[folder] = _build(fs)
        except Exception:   # (a database that can't be read: its games have no other names now)
            continue
    try:
        C.mkdir(os.path.dirname(KEPT))
        part = f'{KEPT}.{os.getpid()}.part'
        with open(part, 'w', encoding='utf-8') as f:
            json.dump({'Of': _stamp(used), 'Names': out}, f, ensure_ascii=False, separators=(',', ':'))
        C.replace(part, KEPT)
    except OSError:
        pass   # (only to be quicker the next time)
    return out


def _used():
    return {folder: [f for f in map(C.find_dat, dats) if f] for folder, dats in _systems().items()}


def load():
    """Reads what was kept of the databases, once. The first time, and after new databases, it is made in a program of its own: reading that much
    here would make the windows stand still for a moment."""
    with _lock:
        if _index:
            return _index
        stamp = _stamp(_used())
        out = _kept(stamp)
        if out is None:
            top = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            try:
                subprocess.run([sys.executable, '-c', 'from romtools import altnames; altnames.make()'], cwd=top, stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
                               env=dict(os.environ, PYTHONPATH=top, ROM_DAT_PATH=C.O.dat_dir, PYTHONDONTWRITEBYTECODE='1'), **({'creationflags': 0x08000000} if C.IS_WINDOWS else {}))
            except (OSError, subprocess.SubprocessError):
                pass
            out = _kept(stamp)
        _index.update((make() if out is None else out) or {'': {}})
        return _index


def ready():
    return bool(_index)


def start(widget=None, then=None):
    """Reads them in the background; then() is called in the window's own time when they are there."""
    if ready():
        return then and then()
    t = threading.Thread(target=lambda: _quiet(load), daemon=True)
    t.start()

    def look():
        try:
            if t.is_alive():
                widget.after(60, look)
            elif ready() and widget.winfo_exists():
                then()
        except Exception:   # (the window is gone)
            pass
    if widget is not None and then:
        widget.after(60, look)


def _quiet(f):
    try:
        f()
    except Exception:
        pass


def _folder(system):
    from .sort_sources import SYS
    return system if system in _index else (SYS.get(system) or {}).get('Folder', '')


def knows(folder):
    """Whether this is a system's folder there are names for."""
    return folder in _index


def look(system, *names, region=''):
    """[sign, names...] of the first of these names (a database's, a file's or only a title) that is known; [] for none."""
    d = _index.get(_folder(system))
    if not d:
        return []
    for n in names:
        n = _plain(n or '')
        if not n:
            continue
        if n in d['names']:
            return d['names'][n]
    for n in names:
        n = _plain(n or '')
        if not n or re.search(r'\((Translated|Hack)\b', n):
            continue
        places = [x for x in re.split(r',\s*', region or '') if x] or [x for x in _regions(n) if re.match(r'^(Japan|Korea|Taiwan|China|Asia|USA|World|Europe|Brazil|Germany|France|Spain|Italy|Netherlands|Sweden)$', x)]
        got = d['titles'].get(f"{C.to_key(re.sub(r'[ ]*[(].*$', '', n))}|{'j' if _foreign(places) else ''}")
        if got:
            return got
    return []


def others(system, *names, region=''):
    """A game's other names, English ones first."""
    return look(system, *names, region=region)[1:]


def sign(system, *names, region=''):
    """What goes after its name in a list: SIGN when it has an English name elsewhere, else ''."""
    got = look(system, *names, region=region)
    return SIGN if got and got[0] else ''


def told(names):
    return f'Also known as: {names}' if names else ''


def note(system, *names, region=''):
    return told(', '.join(others(system, *names, region=region)))


class RowTip:
    """Notes for the rows of a table: text(iid) -> what to say, or ''. Shown at the mouse once it rests on a row."""

    def __init__(self, tree, text, wait=450):
        self.tree, self.text, self.wait, self.row, self.job, self.win = tree, text, wait, None, None, None
        tree.row_tip = self
        tree.bind('<Motion>', self.moved, add='+')
        for e in ('<Leave>', '<ButtonPress>', '<MouseWheel>', '<Button-4>', '<Button-5>', '<KeyPress>', '<Destroy>'):
            tree.bind(e, self.hide, add='+')

    def moved(self, e):
        row = self.at(e.y)
        if row == self.row:
            return
        self.hide()
        self.row = row
        if row:
            self.job = self.tree.after(self.wait, lambda: self.show(row, e.x_root, e.y_root))

    def at(self, y):
        t = self.tree
        if t.winfo_class() != 'Listbox':
            return t.identify_row(y)
        n = t.nearest(y)
        box = t.bbox(n) if n >= 0 else None
        return str(n) if box and box[1] <= y < box[1] + box[3] else ''

    def show(self, row, x, y):
        self.job = None
        try:
            text = self.text(row)
        except Exception:   # (the list was filled anew meanwhile)
            text = ''
        if text:
            self.win = popup(self.tree, text, x, y)

    def hide(self, _=None):
        self.row = None
        try:
            if self.job:
                self.tree.after_cancel(self.job)
            if self.win:
                self.win.destroy()
        except Exception:   # (closing)
            pass
        self.job = self.win = None


def popup(widget, text, x, y):
    """A note by the mouse, in the look of the other notes (gui.Tooltip)."""
    import tkinter as tk
    from .gui import THEME, Tooltip
    w = tk.Toplevel(widget, bg=THEME['Border'])
    w.withdraw()
    w.wm_overrideredirect(True)
    tk.Label(w, text=text, font=Tooltip.font, justify='left', bg=THEME['Surface'], fg=THEME['Text'], bd=0, padx=7, pady=4, wraplength=520).pack(padx=1, pady=1)
    w.update_idletasks()
    wide, high = w.winfo_reqwidth(), w.winfo_reqheight()
    left, right = w.winfo_vrootx(), w.winfo_vrootx() + max(w.winfo_vrootwidth(), w.winfo_screenwidth())
    x = max(left, min(x + 12, right - wide - 4))
    below = y + 18
    if y < w.winfo_screenheight() < below + high:
        below = y - high - 8
    w.wm_geometry(f'+{x}+{below}')
    w.deiconify()
    return w
