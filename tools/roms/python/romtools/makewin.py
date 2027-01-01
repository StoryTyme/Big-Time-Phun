"""Make an archive Boffo...: a .boffo of cold storage that is there already. cold-storage --make-boffo does the work (make_boffo.py)."""
import os
import queue
import threading

from . import askwin as messagebox
from . import common as C
from . import make_boffo as MB
from . import tidy
from . import winfit


def show(app, some=()):
    """some: the archives or folders to begin with."""
    from . import pickwin as filedialog

    from .gui import THEME
    tk = app.tk
    w = tk.Toplevel(app.root, bg=THEME['Surface'])
    w.title('Make an archive Boffo')
    winfit.soon(w)
    w.transient(app.root)
    w.geometry(f'600x452+{app.panel.winfo_rootx() - 13}+{app.panel.winfo_rooty() + 60}')
    app.label(w, 'Makes a .boffo of an archive you have: the same files, with the disc images in it packed smaller.', 12, 10, 576)
    app.label(w, 'Archive, or a folder of them (more than one: separate with ;)', 12, 40, 470, bold=True)
    path = app.entry(w, '; '.join(some), 12, 62, 366)
    app.label(w, 'What it takes', 12, 96, 300, bold=True)
    txt = tk.Text(w, font=app.font, bg=THEME['Input'], fg=THEME['Text'], relief='flat', wrap='word', padx=8, pady=6, highlightthickness=1, highlightbackground=THEME['Border'])
    txt.place(x=12, y=118, width=576, height=142)
    txt.tag_configure('bad', foreground=THEME['Gold'])
    app.label(w, 'Unpack in (empty: a drive with enough room is chosen)', 12, 270, 460, bold=True)
    work = app.entry(w, '', 12, 292, 470)
    drop = app.check(w, 'Delete the old one, once every file has been read back from the .boffo', 12, 326, False, 576)
    app.label(w, 'You can stop at any time: your archives stay as they were until the new one is ready.', 12, 360, 576)
    state = {'Asked': None, 'Rows': None, 'Turn': 0, 'Job': None}
    answers = queue.Queue()

    def tell(lines, bad=False):
        txt.configure(state='normal')
        txt.delete('1.0', 'end')
        for i, l in enumerate(lines):
            txt.insert('end', l + ('\n' if i < len(lines) - 1 else ''), 'bad' if bad or l.startswith('NOT ENOUGH') else '')
        txt.configure(state='disabled')

    def chosen():
        return [os.path.normpath(x.strip()) for x in path.get().split(';') if x.strip()]

    def look(*_):
        """Reads the archives' lists, beside the window: a whole folder on a USB disk takes a while."""
        state['Job'] = None
        now = chosen(), work.get().strip()
        if now == state['Asked']:
            return
        state.update(Asked=now, Rows=None, Turn=state['Turn'] + 1)
        if not now[0]:
            tell(['Choose an archive: this then tells whether it is worth it, how long it takes and how much room it needs.'])
            return
        seven, turn = C.seven_zip(), state['Turn']
        if not seven:
            tell(['This needs 7-Zip, and it is not installed (www.7-zip.org).'], True)
            return
        tell(['Looking...'])

        def read():
            try:
                rows = []
                for p in MB.archives(now[0]):
                    if state['Turn'] != turn:
                        return
                    rows.append(MB.look(p, seven, now[1]))
                answers.put((turn, rows, MB.words(rows), False))
            except (RuntimeError, OSError) as e:
                answers.put((turn, None, [str(e)], True))
        threading.Thread(target=read, daemon=True).start()
        w.after(100, heard)

    def heard():
        try:
            turn, rows, lines, bad = answers.get_nowait()
        except queue.Empty:
            if state['Asked'] and state['Rows'] is None:
                state['Wait'] = w.after(100, heard)
            return
        if turn == state['Turn']:
            state['Rows'] = rows if rows is not None else []
            tell(lines, bad)
        else:
            w.after(100, heard)

    def soon(*_):
        if state['Job']:
            w.after_cancel(state['Job'])
        state['Job'] = w.after(400, look)

    def near():
        p = (chosen() or [''])[-1]
        for d in (p, os.path.dirname(p), app.cold.get('Folder') or '', os.path.dirname(app.cold.get('Archive') or '')):
            if d and os.path.isdir(d):
                return d
        return None

    def files():
        got = filedialog.askopenfilenames(parent=w, title='The archives to make Boffo', initialdir=near(), filetypes=[('Zip and 7z archives', '*.zip *.7z')])
        if got:
            path.set('; '.join(os.path.normpath(f) for f in got))

    def folder():
        d = app.pick_folder('A folder of archives, such as your cold storage', near() or '')
        if d:
            path.set(os.path.normpath(d))

    def room():
        d = app.pick_folder('Where to unpack', work.get().strip())
        if d:
            work.set(os.path.normpath(d))

    def go():
        if state['Job']:
            w.after_cancel(state['Job'])
            look()
        if state['Rows'] is None and state['Asked'] and state['Asked'][0] and C.seven_zip():
            messagebox.showinfo('Make an archive Boffo', 'Still looking at what is in there. The box says when it is ready.', parent=w)
            return
        able = [r for r in state['Rows'] or [] if not r['Why']]
        if not able:
            messagebox.showerror('Make an archive Boffo', 'There is nothing to make Boffo yet. The box says why.' if chosen() else 'Choose an archive first: a .zip or a .7z.', parent=w)
            return
        if not any(r['Need']['Room'] for r in able):
            messagebox.showerror('Make an archive Boffo', 'There is not enough free space for it. The box says how much it needs.', parent=w)
            return
        if sum(r['Need']['Hours'] for r in able) > 0.5 or drop.get():
            lines = MB.words(able) + (['Each old one is deleted once all of it has been read back from its .boffo.'] if drop.get() else []) + ['Start now?']
            if not messagebox.askyesno('Make an archive Boffo', '\n\n'.join(lines), icon='warning', parent=w):
                return
        args = ['cold-storage']
        for p in chosen():
            args += ['--make-boffo', p]
        args += (['--work', os.path.normpath(work.get().strip())] if work.get().strip() else []) + (['--delete-old'] if drop.get() else [])
        last = app.cold.get('Archive') or ''
        w.destroy()
        app.start(args, 'Make an archive Boffo')

        def after(code):
            new = os.path.splitext(last)[0] + '.boffo'
            if MB.OLD.search(last) and not os.path.exists(last) and os.path.isfile(new):   # (the one the next games go in)
                app.cold['Archive'] = new
                app.save_settings()
            if code:
                threading.Thread(target=tidy.recover, daemon=True).start()   # (stopped: what it unpacked goes)
        app.after_run = after
    app.button(w, 'Files...', 386, 60, 96, 26, command=files)
    app.button(w, 'Folder...', 488, 60, 100, 26, command=folder)
    app.button(w, 'Browse...', 488, 290, 100, 26, command=room)
    app.button(w, 'Cancel', 498, 408, 90, 32, command=w.destroy)
    app.button(w, 'Make it Boffo', 366, 408, 126, 32, 'primary', command=go)
    for v in (path, work):
        v.trace_add('write', soon)
    w.bind('<Escape>', lambda e: w.destroy())
    look()
    w.grab_set()
    return w
