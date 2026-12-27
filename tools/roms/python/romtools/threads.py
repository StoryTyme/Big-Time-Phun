"""A colour for each thread of direct messages (two computers, on the board of one server), so that threads that run through each other
on a board can be told apart. The colour comes from their names, so both computers mostly show the same one; when another thread has it
already, the next one that is free. It is remembered, so a thread never changes colour. The names always stay with it."""

import os
import zlib

from . import board as B
from . import common as C

# readable on the dark backgrounds of both looks; no gold (for everybody), no red (errors), not the light blue of a board's name, no lilac (the times)
COLORS = ('#ff8cf0', '#5ff0b0', '#f4ee62', '#6fa8ff', '#b4ec4e', '#ffb7a0', '#2fd0c8')
KEPT = os.path.join(C.USER_DIR, 'thread-colours.json')


def key(host, a, b):
    return '|'.join([host or ''] + sorted((a, b))).upper()


def pick(k, had):
    """The number of the colour for a new thread. had: {thread: number}."""
    first, n = zlib.crc32(k.encode('utf-8')) % len(COLORS), [0] * len(COLORS)
    for i in had.values():
        n[i] += 1
    return min(((first + i) % len(COLORS) for i in range(len(COLORS))), key=n.__getitem__)


def color(app, board, other):
    """The colour of the thread between this computer and other, on that board."""
    same = (board.get('Same') or {}).get(other)   # (computers that host for each other have one thread: twoway.py)
    k = key(*same) if same else key(board.get('Host'), board.get('You') or B.server_name(board.get('Host')), other)
    if app.thread_colors is None:
        app.thread_colors = {a: i for a, i in B.read(KEPT).items() if isinstance(i, int) and 0 <= i < len(COLORS)}
    if k not in app.thread_colors:
        app.thread_colors[k] = pick(k, app.thread_colors)
        try:
            B.write(KEPT, app.thread_colors)
        except OSError:
            pass   # (a colour is not worth a message)
    return COLORS[app.thread_colors[k]]


def tags(app, box, board, other):
    """The tags for the names and the text of a message of that thread, in a list of messages."""
    c = color(app, board, other)
    box.tag_configure('direct_who_' + c, foreground=c, font=app.bold)
    box.tag_configure('direct_' + c, foreground=c)
    return 'direct_who_' + c, 'direct_' + c


def show_to(app, pick_box, to, board, everyone):
    """The box beside To: has the colour of the thread that is written in."""
    c = app.theme['Text'] if to == everyone or not board else color(app, board, to)
    if str(pick_box.cget('fg')) != c:
        pick_box.configure(fg=c, activeforeground=c)
