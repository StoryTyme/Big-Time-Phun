"""The little handheld a pull ends with, with the numbers on its screen. Your own drawing instead: pull-art.txt in your settings
folder, where {added}, {had} and {refused} become the numbers (kept in columns: use as many characters as the number may need)."""

import os
import re

from . import common as C

FILE = 'pull-art.txt'
WIDE = 22   # the screen
LEFT = ['', '      _', '    _| |_', '   |_ + _|', '     |_|', '', '     ___', '    /   \\', '    \\___/']
RIGHT = ['', '', '     (X)', '  (Y)   (A)', '     (B)', '', '     .:.', '    :::::', "     ':'"]


def drawing(added, had, refused):
    """The lines of our own one."""
    rows = [(f'{added:,}', 'added'), (f'{had:,}', 'had'), (f'{refused:,}', 'refused')]
    w = max(len(n) for n, _ in rows)
    rows = [f'{n:>{w}} {what:<7}' for n, what in rows]
    screen = ['', 'PULL COMPLETE!', ''] + rows + ['', "It's Boffo!", '']
    side = 14   # (left and right of the screen's frame)
    whole = 2 * side + WIDE + 2
    out = ['  .--=[ L ]=' + '-' * (whole - 22) + '=[ R ]=--.',
           ' /' + ' ' * (side - 1) + '.' + '-' * WIDE + '.' + ' ' * (side - 1) + '\\']
    out += ['|' + l.ljust(side) + '|' + s.center(WIDE) + '|' + r.ljust(side) + '|' for l, s, r in zip(LEFT, screen, RIGHT)]
    return out + ['|' + ' ' * side + "'" + '-' * WIDE + "'" + ' ' * side + '|',
                  ' \\' + 'K I D   B O F F O'.center(whole - 2) + '/',
                  "  '" + '-' * (whole - 4) + "'"]


def own(added, had, refused):
    """The lines of your own drawing, or None."""
    try:
        with open(C.user_file(FILE), encoding='utf-8-sig', errors='replace') as f:
            text = f.read(20000)
    except OSError:
        return None
    lines = [x.rstrip().expandtabs(4) for x in text.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    if not lines:
        return None
    num = {'added': f'{added:,}', 'had': f'{had:,}', 'refused': f'{refused:,}'}
    # (a number ends where its {name} ended, so what is right of it stays in its column)
    return [re.sub(r'\{(added|had|refused)\}', lambda m: num[m.group(1)].rjust(len(m.group(0))), x) for x in lines[:80]]


def show(added, had, refused):
    C.say('')
    for x in own(added, had, refused) or drawing(added, had, refused):
        C.say(('  ' + x).rstrip())
    C.say('')
