"""How the window looks: its colours and lettering. Chameleon (with its own pixel letters) or Original, chosen on the Settings tab.

The letters are in assets/fonts (free: SIL Open Font License, OFL.txt there). They are lent to this program only, never installed. They are
sharp at 11 pixels and at whole times that, so those are the only sizes used. Where they can't be loaded, the plain letters are used."""

import ctypes
import ctypes.util
import os
import sys

from . import common as C

FONTS = os.path.join(C.TOOLS_DIR, 'assets', 'fonts')
SMALL, LARGE = ('Kid Pixel Bold', -11), ('Kid Pixel', -22)
NAMES = ['Chameleon', 'Original']   # (the first one is what you get unless you choose)
COLORS = {
    'Chameleon': {'Back': '#12081f', 'Surface': '#1e1033', 'Input': '#2c1a4a', 'Border': '#5a3a8c', 'Text': '#f4ecff', 'Muted': '#b9a4dc', 'Gold': '#ff9d2e',
                  'Blue': '#7de84a', 'Info': '#6fd8ff', 'Good': '#7de84a', 'Danger': '#ff5470', 'Direct': '#ff8cf0', 'Log': '#0b0415', 'LogText': '#e2d4fa'},
    'Original': {'Back': '#0e111e', 'Surface': '#161b2d', 'Input': '#1e253c', 'Border': '#3a4262', 'Text': '#e8eaf2', 'Muted': '#a0a8c3', 'Gold': '#d6b26a',
                 'Blue': '#54b4ff', 'Info': '#78c4ff', 'Good': '#8cdc96', 'Danger': '#ff786e', 'Direct': '#cda0ff', 'Log': '#080a12', 'LogText': '#cdd6eb'}}


def chosen(settings):
    v = settings.get('Look')
    return v if v in NAMES else NAMES[0]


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
        fc = ctypes.CDLL(ctypes.util.find_library('fontconfig') or 'libfontconfig.so.1')
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile(None, os.fsencode(path))


def lend_fonts():
    for f in ('KidPixel.ttf', 'KidPixelBold.ttf'):
        try:
            _lend(os.path.join(FONTS, f))
        except (OSError, AttributeError, TypeError):
            pass


class Look:
    """The fonts of a look. head: headings, tabs and buttons. big(size): a window's own title."""
    def __init__(self, name, root, plain):
        from tkinter import font
        self.name = name
        self.plain = plain
        self.pixels = name == 'Chameleon' and {SMALL[0], LARGE[0]} <= set(font.families(root))
        self.head = SMALL if self.pixels else (plain, 9, 'bold')
        self.press = SMALL if self.pixels else (plain, 9)   # (buttons)
        self.title = {'bd': 0, 'padx': 0} if self.pixels else {}   # (the main window's own: it just fits)
        # buttons stand out a little in Chameleon, and are flat in Original
        self.edge = {'relief': 'raised', 'bd': 2, 'highlightthickness': 0} if name == 'Chameleon' else {'relief': 'flat', 'bd': 0, 'highlightthickness': 1}

    def big(self, size):
        return (LARGE if size >= 12 else SMALL) if self.pixels else (self.plain, size, 'bold')

    def tab(self, on):
        return SMALL if self.pixels else (self.plain, 9, 'bold' if on else 'normal')


def style_bars(ttk, root, theme):
    """The scroll bars of every window, in its colours."""
    s = ttk.Style(root)
    if 'clam' in s.theme_names():
        s.theme_use('clam')
    for n in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
        s.configure(n, background=theme['Border'], troughcolor=theme['Back'], bordercolor=theme['Border'], lightcolor=theme['Border'], darkcolor=theme['Border'],
                    arrowcolor=theme['Text'], arrowsize=12, gripcount=0)
        s.map(n, background=[('disabled', theme['Surface']), ('active', theme['Muted'])], arrowcolor=[('disabled', theme['Border'])])
