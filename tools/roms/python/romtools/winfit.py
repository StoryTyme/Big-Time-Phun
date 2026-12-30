"""Makes a window whose parts have fixed places resizable.

Nothing gets smaller than it was made. When the window grows, its tallest list or text box takes the height and what is
below it moves down; in each row the widest box or text takes the width and what is right of it moves along. Buttons that stand
in line stay in line, and Close and Cancel keep to the right."""

EDGE = 40   # this close to the right edge counts as reaching it


def plan(parts, width, height):
    """parts: [(kind, x, y, w, h)] with kind 'text' (a list or text box of several lines), 'entry', 'label',
    'bar' (a scrollbar, or the strip of signs beside a list), 'under' (one along the bottom of a text box), 'button', 'close'
    (a button that closes the window) or 'other'.
    Returns for each (across, down): 'near' (stays), 'far' (moves with the edge) or 'both' (grows)."""
    tall = [i for i, p in enumerate(parts) if p[0] == 'text' and p[4] >= 80]
    grow = max(tall, key=lambda i: parts[i][4]) if tall else None
    if grow is None:   # the buttons at the bottom stay at the bottom
        low = max((p[2] + p[4] for p in parts), default=0)
    out = []
    for i, (kind, x, y, w, h) in enumerate(parts):
        if grow is not None:
            g = parts[grow]
            down = 'both' if i == grow or (kind == 'bar' and y >= g[2] and y + h <= g[2] + g[4]) else 'far' if y >= g[2] + g[4] - 3 else 'near'
        else:
            down = 'far' if kind in ('other', 'button', 'close') and y + h >= low - 4 and low > height - EDGE and y > 0 else 'near'
        row = sorted((j for j, p in enumerate(parts) if min(y + h, p[2] + p[4]) - max(y, p[2]) > min(h, p[4]) / 2), key=lambda j: parts[j][1])
        reaches = parts[row[-1]][1] + parts[row[-1]][3] >= width - EDGE
        across = 'near'
        if reaches:
            can = [j for j in row if parts[j][0] == 'text' or (parts[j][0] == 'entry' and parts[j][3] >= 100)] or \
                  [j for j in row if parts[j][0] == 'label' and parts[j][3] > 200]
            if can:
                o = max(can, key=lambda j: parts[j][3])
                across = 'both' if i == o else 'far' if x >= parts[o][1] + parts[o][3] - 2 else 'near'
            elif parts[row[0]][1] > width / 3 or i == row[-1] and kind == 'close':
                across = 'far'
            else:   # buttons at both ends: they part at the widest gap
                gaps = [(parts[b][1] - parts[a][1] - parts[a][3], parts[b][1]) for a, b in zip(row, row[1:])]
                if gaps and max(gaps)[0] > 20 and x >= max(gaps)[1]:
                    across = 'far'
        out.append((across, down))
    again = True
    while again:   # a button in line with ones that move, moves along, with what is right of it
        again = False
        for i, (kind, x, y, w, h) in enumerate(parts):
            if kind not in ('button', 'close') or out[i][0] != 'near' or x <= width / 3:
                continue
            if any(q[0] in ('button', 'close') and out[j][0] == 'far' and (q[1] == x or q[1] + q[3] == x + w) for j, q in enumerate(parts)):
                again = True
                for j, q in enumerate(parts):
                    if q[1] >= x and min(y + h, q[2] + q[4]) - max(y, q[2]) > min(h, q[4]) / 2 and out[j][0] == 'near':
                        out[j] = ('far', out[j][1])
    for i, p in enumerate(parts):   # a scrollbar under a text box goes where the box goes
        if p[0] == 'under':
            box = next((j for j, q in enumerate(parts) if q[0] == 'text' and q[1] == p[1] and abs(q[2] + q[4] - p[2]) < 2), None)
            if box is not None:
                out[i] = (out[box][0], 'far' if out[box][1] == 'both' else out[box][1])
    return out


def fit(w, width=0, height=0):
    """Lets the window w be resized; what it shows now is its smallest size (width and height, if it is not on the screen
    yet: tkinter only knows the size of a window that is)."""
    if not w.winfo_exists() or getattr(w, 'fitted', False):
        return
    if not width:
        w.update_idletasks()
        if not w.winfo_ismapped():
            w.after(20, lambda: fit(w))
            return
        width, height = w.winfo_width(), w.winfo_height()
    w.fitted = True
    kids = [c for c in w.winfo_children() if c.winfo_manager() == 'place']
    info = [{k: int(float(v)) for k, v in c.place_info().items() if k in ('x', 'y', 'width', 'height') and v not in ('', None)} for c in kids]
    size = [(p.get('x', 0), p.get('y', 0), p.get('width') or c.winfo_reqwidth(), p.get('height') or c.winfo_reqheight()) for c, p in zip(kids, info)]
    kinds = {'Listbox': 'text', 'Text': 'text', 'Treeview': 'text', 'Frame': 'text', 'Entry': 'entry', 'Label': 'label', 'Scrollbar': 'bar', 'TScrollbar': 'bar', 'Canvas': 'bar', 'Button': 'button'}
    kind = lambda c: 'close' if c.winfo_class() == 'Button' and c.cget('text') in ('Close', 'Cancel', 'Not now') else kinds.get(c.winfo_class(), 'other')
    parts = [('under' if c.winfo_class() in ('Scrollbar', 'TScrollbar') and str(c.cget('orient')) == 'horizontal' else kind(c),) + s for c, s in zip(kids, size)]
    for c, (_, x, y, wd, h), (across, down) in zip(kids, parts, plan(parts, width, height)):
        new = {}
        if across == 'far':
            new.update(relx=1, x=x - width)
        elif across == 'both':
            new.update(relwidth=1, width=wd - width)
            if c.winfo_class() == 'Label' and str(c.cget('anchor')) == 'center':
                c.configure(anchor='nw')   # (its text stays where it was)
            if c.winfo_class() == 'Label' and int(str(c.cget('wraplength')) or 0):
                c.bind('<Configure>', lambda e, c=c: c.configure(wraplength=max(e.width - 4, 50)))
        if down == 'far':
            new.update(rely=1, y=y - height)
        elif down == 'both':
            new.update(relheight=1, height=h - height)
        if new:
            c.place_configure(**new)
    for col in range(w.grid_size()[0]):   # (a table: its first column takes the width)
        w.grid_columnconfigure(col, weight=1 if col == 0 else 0)
    w.minsize(width, height)
    w.resizable(True, True)


def soon(w):
    """fit, once the window has all its parts and is on the screen."""
    w.resizable(False, False)
    w.after(1, lambda: fit(w))


def share_grabs(tk, root):
    """While the main window is minimized no other window may hold on to the mouse and keyboard (a grab): Tk would then ignore the
    click in the taskbar that brings the main window back. The grab waits, and is taken once the main window is there again."""
    held, take = [], tk.Toplevel.grab_set

    def hidden():
        try:
            return root.state() == 'iconic'
        except tk.TclError:
            return False

    def grab_set(w):
        if hidden():
            held.append(w)
        else:
            take(w)

    def away(e):
        w = root.grab_current() if e.widget is root and hidden() else None
        if w is not None:
            w.grab_release()
            held.append(w)

    def back(e):
        if e.widget is root and held:
            root.after(50, again)

    def again():
        if hidden():
            return
        there = [w for w in held if w.winfo_exists()]
        held.clear()
        if there:   # (the newest: the others wait for it, as always)
            w = there[-1]
            w.deiconify()
            w.lift()
            w.update_idletasks()
            if w.winfo_viewable():
                take(w)
            else:
                w.after(100, lambda: w.winfo_exists() and grab_set(w))
    tk.Toplevel.grab_set = grab_set
    root.bind('<Unmap>', away, add='+')
    root.bind('<Map>', back, add='+')
