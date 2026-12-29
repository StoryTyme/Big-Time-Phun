"""How the window looks: its colours and lettering. Chameleon (with its own pixel letters) or Original, chosen on the Settings tab.

The letters are in assets/fonts (free: SIL Open Font License, OFL.txt there). Selawik is there for Linux and macOS: the plain letters, as
wide as those Windows has (Segoe UI), so that everything fits the same way. They are lent to this program only, never installed. They are
sharp at 11 pixels and at whole times that, so those are the only sizes used. Where they can't be loaded, the plain letters are used."""

import ctypes
import ctypes.util
import os
import re
import sys

from . import common as C

FONTS = os.path.join(C.TOOLS_DIR, 'assets', 'fonts')
SMALL, LARGE = ('Kid Pixel Bold', -11), ('Kid Pixel', -22)
NAMES = ['Chameleon', 'Original']   # (the first one is what you get unless you choose)
PRIZE = 'Royal velvet'              # for who has both pages of the trophy case full (badges.py)
# what is shown, rather than said: a path, a key, an address with its port, the clock of a run
FACTS = re.compile(r'[A-Za-z]:[\\/]|\\\\|(?:^|\s)~?/\w|SHA256:|^\[\d|\d+\.\d+\.\d+\.\d+|\w:\d{3,5}\b')
COLORS = {
    'Chameleon': {'Back': '#12081f', 'Surface': '#1e1033', 'Input': '#2c1a4a', 'Border': '#5a3a8c', 'Text': '#f4ecff', 'Muted': '#b9a4dc', 'Gold': '#ff9d2e',
                  'Blue': '#7de84a', 'Info': '#6fd8ff', 'Good': '#7de84a', 'Danger': '#ff5470', 'Direct': '#ff8cf0', 'Log': '#0b0415', 'LogText': '#e2d4fa'},
    'Original': {'Back': '#0e111e', 'Surface': '#161b2d', 'Input': '#1e253c', 'Border': '#3a4262', 'Text': '#e8eaf2', 'Muted': '#a0a8c3', 'Gold': '#d6b26a',
                 'Blue': '#54b4ff', 'Info': '#78c4ff', 'Good': '#8cdc96', 'Danger': '#ff786e', 'Direct': '#cda0ff', 'Log': '#080a12', 'LogText': '#cdd6eb'},
    PRIZE: {'Back': '#18060c', 'Surface': '#280a14', 'Input': '#3d1020', 'Border': '#a87c2c', 'Text': '#fff4e0', 'Muted': '#d8b090', 'Gold': '#ffc23c',
            'Blue': '#ffe27a', 'Info': '#8fdcf0', 'Good': '#a8e070', 'Danger': '#ff7a66', 'Direct': '#ffa6d2', 'Log': '#100307', 'LogText': '#f4dcc8'}}


def blend(a, b, part):
    """The colour that is this part of the way from a to b."""
    return '#' + ''.join('%02x' % round(int(a[i:i + 2], 16) * (1 - part) + int(b[i:i + 2], 16) * part) for i in (1, 3, 5))


def names():
    """The looks there are to choose from."""
    from .badges import level
    return NAMES + ([PRIZE] if level() == 2 else [])


def chosen(settings):
    v = settings.get('Look')
    return v if v in NAMES or v == PRIZE and v in names() else NAMES[0]


def _lend(path):
    """Lets this program use a font file, without installing it. Before the first window is made."""
    if C.IS_WINDOWS:
        ctypes.windll.gdi32.AddFontResourceExW(path, 0x10, 0)   # (FR_PRIVATE)
    elif sys.platform == 'darwin':
        cf, ct = (ctypes.CDLL(ctypes.util.find_library(n)) for n in ('CoreFoundation', 'CoreText'))
        cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
        cf.CFURLCreateFromFileSystemRepresentation.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_bool]
        ct.CTFontManagerRegisterFontsForURL.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
        b = os.fsencode(path)
        ct.CTFontManagerRegisterFontsForURL(cf.CFURLCreateFromFileSystemRepresentation(None, b, len(b), False), 1, None)   # (1: this process)
    else:
        _by_settings(os.path.dirname(path))
        fc = ctypes.CDLL(ctypes.util.find_library('fontconfig') or 'libfontconfig.so.1')
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile(None, os.fsencode(path))


def _by_settings(folder):
    """The Python of the Linux package draws letters with a fontconfig of its own, which can't be told about a font. It reads its settings
    after this, though: those of the computer, with our folder added."""
    if os.path.isdir(os.path.join(C.TOOLS_DIR, 'runtime', 'python', 'bin')) and 'FONTCONFIG_FILE' not in os.environ:
        from xml.sax.saxutils import escape
        f = os.path.join(C.USER_DIR, 'fonts.conf')
        C.mkdir(C.USER_DIR)
        with open(f, 'w', encoding='utf-8') as out:
            out.write('<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n<include ignore_missing="yes">/etc/fonts/fonts.conf</include>\n'
                      f'<dir>{escape(folder)}</dir>\n</fontconfig>\n')
        os.environ['FONTCONFIG_FILE'] = f


def lend_fonts():
    for f in ('KidPixel.ttf', 'KidPixelBold.ttf') + (() if C.IS_WINDOWS else ('selawk.ttf', 'selawkb.ttf')):
        try:
            _lend(os.path.join(FONTS, f))
        except (OSError, AttributeError, TypeError):
            pass


def size(points):
    """A font size: in points on Windows, elsewhere the pixels those are there, as the windows are laid out in pixels."""
    return points if C.IS_WINDOWS else -round(points * 4 / 3)


def plain_fonts(root):
    """The families of the plain letters and of those of equal width."""
    if C.IS_WINDOWS:
        return 'Segoe UI', 'Consolas'
    from tkinter import font
    have = set(font.families(root))
    same = next((f for f in ('DejaVu Sans Mono', 'Liberation Mono', 'Noto Sans Mono', 'Menlo') if f in have), None) or font.nametofont('TkFixedFont', root).actual('family')
    return 'Selawik' if 'Selawik' in have else font.nametofont('TkDefaultFont', root).actual('family'), same


class Look:
    size = staticmethod(size)

    """The fonts of a look. head: headings, tabs and buttons. big(size): a window's own title."""
    def __init__(self, name, root, plain):
        from tkinter import font
        self.name = name
        self.plain = plain
        self.pixels = name != 'Original' and {SMALL[0], LARGE[0]} <= set(font.families(root))
        self.head = SMALL if self.pixels else (plain, size(9), 'bold')
        self.press = SMALL if self.pixels else (plain, size(9))   # (buttons)
        self.title = {'bd': 0, 'padx': 0} if self.pixels else {}   # (the main window's own: it just fits)
        # buttons are flat in Original, and stand out a little in the others
        self.edge = {'relief': 'raised', 'bd': 2, 'highlightthickness': 0} if name != 'Original' else {'relief': 'flat', 'bd': 0, 'highlightthickness': 1}

    def big(self, points):
        return (LARGE if points >= 12 else SMALL) if self.pixels else (self.plain, size(points), 'bold')

    def voice(self, text, plain, wide=0):
        """The font for something the window says to you: pixels. What it only shows stays in the plain letters: folders, keys, addresses,
        the seconds that count during a run; and so does what would not fit in wide pixels."""
        if not self.pixels or not text or FACTS.search(text):
            return plain
        if wide:
            from tkinter import font
            if font.Font(font=SMALL).measure(text) > wide:
                return plain
        return SMALL

    def talks(self, label, wide=None):
        """Makes a label choose its letters by what it says, whenever that changes. wide: the room for its one line (0: it may wrap)."""
        plain, configure = label.cget('font'), label.configure

        def say(cnf=None, **k):
            if 'text' in k:
                room = (label.winfo_width() - 4 if label.winfo_width() > 30 else 0) if wide is None else wide
                k['font'] = self.voice(k['text'], plain, room)
            return configure(cnf, **k)
        label.configure = label.config = say
        say(text=label.cget('text'))
        return label

    def tab(self, on):
        return SMALL if self.pixels else (self.plain, size(9), 'bold' if on else 'normal')


def style_bars(ttk, root, theme):
    """The scroll bars of every window, in its colours."""
    s = ttk.Style(root)
    if 'clam' in s.theme_names():
        s.theme_use('clam')
    s.configure('Treeview', bordercolor=theme['Border'], lightcolor=theme['Border'], darkcolor=theme['Border'], focuscolor=theme['Border'], focussolid=False)
    for n in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
        s.configure(n, background=theme['Border'], troughcolor=theme['Back'], bordercolor=theme['Border'], lightcolor=theme['Border'], darkcolor=theme['Border'],
                    arrowcolor=theme['Text'], arrowsize=12, gripcount=0)
        s.map(n, background=[('disabled', theme['Surface']), ('active', theme['Muted'])], arrowcolor=[('disabled', theme['Border'])])
