"""Copying out of the lists: every table and list of the window has this, whichever window it is in. Ctrl+C or the right mouse button copies the
names or the whole rows that are picked; F2 opens the text of one cell, to pick letters in it."""
NAMES = ('game', 'name', 'title', 'file', 'what', 'set')


def install(app):
    r = app.root
    for cls in ('Treeview', 'Listbox'):
        r.bind_class(cls, '<Control-c>', lambda e: copy(app, e.widget, True), add='+')
        r.bind_class(cls, '<Button-2>' if r.tk.call('tk', 'windowingsystem') == 'aqua' else '<Button-3>', lambda e: menu(app, e), add='+')
    r.bind_class('Treeview', '<F2>', lambda e: letters(app, e.widget, *cell(e.widget, e.widget.focus())), add='+')


def columns(t):
    """The columns that are shown: [(its id, its heading)]."""
    shown = list(t['displaycolumns'])
    cols = list(t['columns']) if not shown or shown[0] == '#all' else shown
    first = [('#0', t.heading('#0')['text'])] if 'tree' in str(t['show']) else []
    return first + [(c, t.heading(c)['text']) for c in cols]


def value(t, row, col):
    if col == '#0':
        return str(t.item(row, 'text'))
    v = t.item(row, 'values')
    at = list(t['columns']).index(col)
    return str(v[at]) if at < len(v) else ''


def name_column(t):
    """The column with the name of what a row is about."""
    cols = columns(t)
    for n in NAMES:
        for c, head in cols:
            if str(c).lower() == n or n in str(head).lower().split():
                return c
    return next((c for c, head in cols if c != '#0'), '#0')


def picked(w, row=None):
    """The rows that are picked; the one under the mouse when it isn't one of them."""
    if w.winfo_class() == 'Listbox':
        some = list(w.curselection())
    else:
        some = list(w.selection())
    return some if row is None or row in some else [row]


def rows_text(w, rows, whole):
    if w.winfo_class() == 'Listbox':
        return '\n'.join(str(w.get(i)).strip() for i in rows)
    if whole:   # (a tab between the columns: it pastes into a spreadsheet)
        return '\n'.join('\t'.join(x.strip() for x in (value(w, r, c) for c, _ in columns(w)) if x.strip() not in ('\u2610', '\u2611')) for r in rows)
    c = name_column(w)
    return '\n'.join(value(w, r, c).strip() for r in rows)


def copy(app, w, whole, row=None):
    rows = picked(w, row)
    if rows:
        app.root.clipboard_clear()
        app.root.clipboard_append(rows_text(w, rows, whole))
    return 'break'


def cell(t, row, x=None):
    """(row, column) under the mouse; of the keyboard: the name's."""
    if x is not None:
        at = t.identify_column(x)
        cols = [c for c, _ in columns(t) if c != '#0']
        n = int(at[1:] or 0) if at else 0
        return row, '#0' if n == 0 else cols[n - 1] if n <= len(cols) else None
    return row, name_column(t)


def menu(app, e):
    w, T = e.widget, app.theme
    tree = w.winfo_class() == 'Treeview'
    row = w.identify_row(e.y) if tree else w.nearest(e.y) if w.size() else None
    if row in (None, '', -1):
        return None
    some = picked(w, row)
    m = app.tk.Menu(w, tearoff=0, font=app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'])
    many = f' ({len(some):,} rows)' if len(some) > 1 else ''
    if tree:
        m.add_command(label='Copy name' + ('s' + many if many else ''), command=lambda: copy(app, w, False, row))
        m.add_command(label='Copy whole row' + ('s' + many if many else ''), command=lambda: copy(app, w, True, row))
        at = cell(w, row, e.x)
        if at[1] and value(w, *at).strip():
            m.add_separator()
            m.add_command(label='Pick letters in this cell', command=lambda: letters(app, w, *at))
    else:
        m.add_command(label='Copy' + many, command=lambda: copy(app, w, True, row))
    w.copy_menu = m
    m.tk_popup(e.x_root, e.y_root)
    return 'break'


def letters(app, t, row, col):
    """The text of a cell in a box over it: pick letters, Ctrl+C. Esc, Enter or a click elsewhere closes it."""
    if not row or not col:
        return None
    t.see(row)
    box = t.bbox(row, col)
    if not box:
        return None
    T = app.theme
    e = app.tk.Entry(t, font=app.font, bg=T['Back'], fg=T['Text'], readonlybackground=T['Back'], selectbackground=T['Border'], selectforeground=T['Text'], relief='flat',
                     highlightthickness=1, highlightbackground=T['Gold'], highlightcolor=T['Gold'])
    e.insert(0, value(t, row, col))
    e.configure(state='readonly')
    e.place(x=box[0], y=box[1], width=max(box[2], 120), height=box[3])
    e.focus_set()
    e.select_range(0, 'end')

    def shut(_=None):
        if e.winfo_exists():
            e.destroy()
            if t.winfo_exists():
                t.focus_set()
        return 'break'
    for k in ('<Escape>', '<Return>', '<FocusOut>'):
        e.bind(k, shut)
    for k in ('<MouseWheel>', '<Configure>'):
        t.bind(k, shut, add='+')
    return 'break'
