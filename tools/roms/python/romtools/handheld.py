"""The little handheld a pull or an export ends with, with the numbers on its screen. Your own drawing instead: pull-art.txt or
export-art.txt in your settings folder, where {added}, {had} and {refused}, or {copied}, {there} and {games}, become the numbers
(kept in columns: use as many characters as the number may need)."""

import os
import re

from . import common as C

KINDS = {'pull': ('pull-art.txt', 'PULL COMPLETE!', ('added', 'had', 'refused')),
         'export': ('export-art.txt', 'EXPORT COMPLETE!', ('copied', 'there', 'games'))}
WIDE = 22   # the screen
LEFT = ['', '      _', '    _| |_', '   |_ + _|', '     |_|', '', '     ___', '    /   \\', '    \\___/']
RIGHT = ['', '', '     (X)', '  (Y)   (A)', '     (B)', '', '     .:.', '    :::::', "     ':'"]


def drawing(*numbers, kind='pull'):
    """The lines of our own one."""
    _, title, words = KINDS[kind]
    rows = [(f'{n:,}', x) for n, x in zip(numbers, words)]
    w = max(len(n) for n, _ in rows)
    rows = [f'{n:>{w}} {what:<7}' for n, what in rows]
    screen = ['', title, ''] + rows + ['', "It's Boffo!", '']
    side = 14   # (left and right of the screen's frame)
    whole = 2 * side + WIDE + 2
    out = ['  .--=[ L ]=' + '-' * (whole - 22) + '=[ R ]=--.',
           ' /' + ' ' * (side - 1) + '.' + '-' * WIDE + '.' + ' ' * (side - 1) + '\\']
    out += ['|' + l.ljust(side) + '|' + s.center(WIDE) + '|' + r.ljust(side) + '|' for l, s, r in zip(LEFT, screen, RIGHT)]
    return out + ['|' + ' ' * side + "'" + '-' * WIDE + "'" + ' ' * side + '|',
                  ' \\' + 'K I D   B O F F O'.center(whole - 2) + '/',
                  "  '" + '-' * (whole - 4) + "'"]


def own(*numbers, kind='pull'):
    """The lines of your own drawing, or None."""
    file, _, words = KINDS[kind]
    try:
        with open(C.user_file(file), encoding='utf-8-sig', errors='replace') as f:
            text = f.read(20000)
    except OSError:
        return None
    lines = [x.rstrip().expandtabs(4) for x in text.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    if not lines:
        return None
    num = {x: f'{n:,}' for n, x in zip(numbers, words)}
    # (a number ends where its {name} ended, so what is right of it stays in its column)
    return [re.sub(r'\{(' + '|'.join(words) + r')\}', lambda m: num[m.group(1)].rjust(len(m.group(0))), x) for x in lines[:80]]


def show(*numbers, kind='pull'):
    C.say('')
    for x in own(*numbers, kind=kind) or drawing(*numbers, kind=kind):
        C.say(('  ' + x).rstrip())
    C.say('')
