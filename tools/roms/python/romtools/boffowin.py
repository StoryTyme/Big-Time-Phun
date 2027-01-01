"""Get games out of a .boffo...: which one, which games, where to. cold-storage --unpack does the work."""
import os

from . import askwin as messagebox
from . import boffo_cold as BC
from . import cold_storage as CS
from . import common as C
from . import winfit


def show(app):
    from . import pickwin as filedialog

    from .gui import THEME
    tk = app.tk
    w = tk.Toplevel(app.root, bg=THEME['Surface'])
    w.title('Get games out of a .boffo')
    winfit.soon(w)
    w.transient(app.root)
    w.geometry(f'600x330+{app.panel.winfo_rootx() - 13}+{app.panel.winfo_rooty() + 90}')
    app.label(w, 'Puts your files back just as they were, and checks every one. The .boffo itself stays as it is.', 12, 10, 576)
    app.label(w, 'The .boffo', 12, 40, 300, bold=True)
    last = app.cold.get('Archive') or ''
    if os.path.isdir(last):   # (an archive for each system: the one packed last)
        last = max((p for p in CS.by_system(last).values() if BC.is_boffo(p)), key=os.path.getmtime, default='')
    path = app.entry(w, last if BC.is_boffo(last) and os.path.isfile(last) else '', 12, 62, 470)
    app.label(w, 'Only games with this in their name (empty: all of them)', 12, 96, 470, bold=True)
    find = app.entry(w, '', 12, 118, 470)
    app.label(w, 'Where to (a folder; nothing there is replaced)', 12, 152, 470, bold=True)
    to = app.entry(w, '', 12, 174, 470)
    told = app.label(w, '', 12, 210, 576)
    told.configure(wraplength=572, justify='left', anchor='nw')
    told.place(height=54)
    state = {'Path': None, 'List': None, 'To': '', 'Job': None}

    def tell(text, bad=False):
        told.configure(text=text, fg=THEME['Gold' if bad else 'Text'])

    def look(*_):
        """Reads its list when another one was chosen, and tells how much comes out."""
        state['Job'] = None
        p = os.path.normpath(path.get().strip()) if path.get().strip() else ''
        if p != state['Path']:
            state.update(Path=p, List=None)
            if p and BC.is_boffo(p) and os.path.isfile(p):
                try:
                    state['List'] = CS.list_archive(p, C.seven_zip())
                except (RuntimeError, OSError) as e:
                    tell(str(e), True)
                    return
                if to.get().strip() == state['To']:
                    state['To'] = os.path.splitext(p)[0]
                    to.set(state['To'])
        if not p:
            tell('Choose one: this then tells what is in it.')
        elif state['List'] is None:
            tell(f'Not a .boffo that is there: {p}', True)
        else:
            some = BC.pick(state['List'], find.get().strip())
            size = sum(v[2] for v in some)
            tell(f"{len(some):,} of {len(state['List']):,} files come out: {CS.size(size)}. While it works it needs about twice that." if some else
                 f'Nothing in it has "{find.get().strip()}" in its name.', not some)

    def soon(*_):
        if state['Job']:
            w.after_cancel(state['Job'])
        state['Job'] = w.after(300, look)

    def pick():
        p = path.get().strip()
        f = filedialog.askopenfilename(parent=w, title='The .boffo', initialdir=os.path.dirname(p) if os.path.isdir(os.path.dirname(p)) else None, filetypes=[('.boffo files', '*.boffo')])
        if f:
            path.set(os.path.normpath(f))

    def where():
        d = app.pick_folder('Where to', to.get().strip())
        if d:
            to.set(os.path.normpath(d))

    def go():
        look()
        some = BC.pick(state['List'] or {}, find.get().strip())
        if not some or not os.path.isabs(to.get().strip()):
            messagebox.showerror('Get games out', 'Choose a .boffo, and a folder to put the games in.' if state['List'] is None or some else told.cget('text'), parent=w)
            return
        args = ['cold-storage', '--unpack', state['Path'], '--to', to.get().strip()] + (['--find', find.get().strip()] if find.get().strip() else [])
        w.destroy()
        app.start(args, 'Get games out')
    app.button(w, 'Browse...', 488, 60, 100, 26, command=pick)
    app.button(w, 'Browse...', 488, 172, 100, 26, command=where)
    app.button(w, 'Cancel', 498, 286, 90, 32, command=w.destroy)
    app.button(w, 'Get them out', 372, 286, 120, 32, 'primary', command=go)
    for v in (path, find):
        v.trace_add('write', soon)
    look()
    w.bind('<Escape>', lambda e: w.destroy())
    w.grab_set()
    if not C.seven_zip():
        tell('This needs 7-Zip, and it is not installed (www.7-zip.org).', True)
    return w
