"""The window that tidies up a cold storage (tidy.py), and the one with good habits."""
import os
import threading

from . import cold_storage as CS
from . import common as C
from . import tidy
from . import winfit


def habits(app, parent):
    app.text_note(parent, 'Cold storage: good habits', tidy.HABITS)


DELETE = ('Delete the old archives, once the new one has been read back and nothing is missing',
          'Delete what you tidied up, once all of it has been read back from the cold storage')


def wrap(app):
    """Wrap up a year: the tidy window with that year's months filled in. The oldest year that still has any."""
    home = CS.home_of(app.cold.get('Folder') or '', app.cold.get('Archive') or '', '')
    for y, d in sorted(CS.years(home).items()):
        if CS.dated(d) or CS.months(d):
            return ask_wrap(app, y, d)
    app.message(f'There is no year to wrap up in {home}.\n\nIt holds a folder for each year, such as {CS.NAME}-2026, with the archives of its months. '
                'Is yours somewhere else? Cold storage... > Choose the folder.' if os.path.isabs(home) else
                'Choose your cold storage folder first: Cold storage... > Choose the folder.', 'Wrap up a year')


def ask_wrap(app, year, d):
    from . import askwin
    mixed, folders = [p for _, _, p in CS.dated(d)], CS.months(d)
    some = mixed + [p for m in folders for p in CS.by_system(m).values()]
    size = sum(os.path.getsize(p) for p in some)
    text = [f"{year}: {len(some):,} archive{'' if len(some) == 1 else 's'} of its months, {CS.size(size)}.", f'They are put together in one archive for each system, with everything in it once. These go in:', d]
    if mixed:
        text.append(f"{len(mixed):,} of them {'has' if len(mixed) == 1 else 'have'} all systems together. {'It is' if len(mixed) == 1 else 'They are'} sorted first.")
    if size > 25e9:
        text.append(f'On a USB hard disk this can take {max(1, round(size / 50e9))} hours or more. Keep the computer awake. If you stop it, nothing is lost.')
    text.append('What should happen to the archives of the months, once all of it has been read back?')
    keep, drop = 'Keep them', 'Delete them'
    said = askwin.ask_which('Wrap up a year', '\n\n'.join(text), keep, drop, parent=app.root)
    if said:
        app.start(['cold-storage', '--wrap-up', d] + (['--delete-old'] if said == drop else []), 'Wrap up a year')
        app.after_run = lambda code: code and threading.Thread(target=tidy.recover, daemon=True).start()


def show(app, some=(), to=''):
    """some: the archives to begin with; to: where the tidy one goes."""
    from . import pickwin as filedialog
    from . import askwin as messagebox
    from .gui import THEME, Tooltip
    tk = app.tk
    w = tk.Toplevel(app.root, bg=THEME['Surface'])
    w.title('Tidy up a cold storage')
    winfit.soon(w)
    w.transient(app.root)
    w.geometry(f'600x646+{app.panel.winfo_rootx() - 13}+{app.panel.winfo_rooty() + 20}')
    app.label(w, 'Stores everything once and sorts it into a folder for each system. No game is lost by it.', 12, 10, 576)
    app.label(w, 'Archive to tidy up', 12, 38, 300, bold=True)
    last = app.cold.get('Tidy') or app.cold.get('Archive') or ''
    path = app.entry(w, some[0] if some else last if os.path.isfile(last) else '', 12, 60, 470)
    app.label(w, 'Merge these in too (if you like; separate with ;)', 12, 92, 400, bold=True)
    more = app.entry(w, '; '.join(some[1:]), 12, 114, 470)
    app.label(w, "Goes in: a folder (an archive for each system), or one archive (empty: in the old one's place)", 12, 146, 576, bold=True)
    into = app.entry(w, to, 12, 168, 470)
    app.label(w, 'What it takes', 12, 200, 300, bold=True)
    txt = tk.Text(w, font=app.font, bg=THEME['Input'], fg=THEME['Text'], relief='flat', wrap='word', padx=8, pady=6, highlightthickness=1, highlightbackground=THEME['Border'])
    txt.place(x=12, y=222, width=576, height=142)
    txt.tag_configure('bad', foreground=THEME['Gold'])
    app.label(w, 'Unpack in (empty: a drive with enough room is chosen)', 12, 374, 460, bold=True)
    work = app.entry(w, '', 12, 396, 470)
    sort = app.check(w, 'Sort it into a folder for each system', 12, 430, True, 576)
    Tooltip(w.winfo_children()[-1], 'A folder that is all of one system stays together, under that system. What belongs to none goes in "Other".\nEmulators, manuals, pictures and notes go in "Not games", when it is certain that they are no part of a game.')
    drop = app.check(w, DELETE[0], 12, 456, False, 576)
    drop_box = w.winfo_children()[-1]
    Tooltip(w.winfo_children()[-1], 'Unticked, they are kept (one that is tidied up in its own place gets "(before tidying up)" in its name). Better, when you have the room: look around in the new one first.')
    junk = app.check(w, 'Leave out junk: Thumbs.db and the like, web links, temporary files', 12, 482, False, 576)
    Tooltip(w.winfo_children()[-1], 'The list of where everything went names each file that was left out. Nothing else is ever left out, apart from second copies.')
    app.label(w, 'You can stop at any time: your archives stay as they were until the new one is ready.', 12, 516, 576)
    app.label(w, 'Keep the computer awake and the drives plugged in while it works.', 12, 536, 576)
    state = {'Asked': None, 'Outlook': None, 'Goal': to}

    def archives():
        return [os.path.normpath(x.strip()) for x in [path.get()] + more.get().split(';') if x.strip()]

    def tell(lines, bad=False):
        txt.configure(state='normal')
        txt.delete('1.0', 'end')
        for i, l in enumerate(lines):
            txt.insert('end', l + ('\n' if i < len(lines) - 1 else ''), 'bad' if bad or l.startswith('NOT ENOUGH') else '')
        txt.configure(state='disabled')

    def fill():
        """Suggests where it goes, unless something else was typed there."""
        if path.get().strip() and into.get().strip() == state['Goal'] and not to:
            state['Goal'] = CS.goal(archives(), app.cold_offer())
            into.set(state['Goal'])

    def look(*_):
        """Reads the archives' lists, when one was chosen since the last time."""
        goal = os.path.normpath(into.get().strip()) if into.get().strip() else ''
        drop_box.configure(text=DELETE[bool(goal)])
        now = archives(), work.get().strip(), goal
        if now == state['Asked']:
            return state['Outlook']
        state.update(Asked=now, Outlook=None)
        if not path.get().strip():
            tell(['Choose an archive: this then tells how long it takes and how much room it needs.'])
            return None
        wrong = [x for x in now[0] if not CS.KINDS.search(x) or not os.path.isfile(x)]
        if goal and not ((CS.KINDS.search(goal) or CS.PLAIN.match(os.path.basename(goal)) and not os.path.isfile(goal)) and os.path.isabs(goal)):
            tell([f'It has to go into a folder, or into a .zip, .7z or .boffo, with its whole path: {goal}'], True)
            return None
        if wrong:
            tell([f'Not a .zip, .7z or .boffo that is there: {wrong[0]}'], True)
            return None
        if goal and any(C.same_path(goal, x) for x in now[0]):
            tell(['That is the archive to tidy up itself. Leave the third box empty to tidy it up in its own place.'], True)
            return None
        tell(['Looking...'])
        w.update_idletasks()
        try:
            state['Outlook'] = tidy.outlook(now[0], now[1], goal)
            tell(tidy.words(state['Outlook']))
        except (RuntimeError, OSError) as e:
            tell([str(e)], True)
        return state['Outlook']

    def near():
        p = path.get().strip()
        d = os.path.dirname(p) or os.path.dirname(app.cold.get('Archive') or '')
        return d if os.path.isdir(d) else None
    kinds = [('Zip, 7z and .boffo archives', '*.zip *.7z *.boffo')]

    def pick():
        f = filedialog.askopenfilename(parent=w, title='The archive to tidy up', initialdir=near(), filetypes=kinds)
        if f:
            path.set(os.path.normpath(f))
            fill()
            look()

    def add():
        got = [os.path.normpath(f) for f in filedialog.askopenfilenames(parent=w, title='Archives to merge in', initialdir=near(), filetypes=kinds)]
        have = archives()
        got = [f for f in got if not any(C.same_path(f, x) for x in have)]
        if got:
            more.set('; '.join([x.strip() for x in more.get().split(';') if x.strip()] + got))
            fill()
            look()

    def where():
        p = into.get().strip()
        f = filedialog.asksaveasfilename(parent=w, title='A new archive, or one to add to', confirmoverwrite=False, initialfile=os.path.basename(p), defaultextension='.7z',
                                         initialdir=os.path.dirname(p) if os.path.isdir(os.path.dirname(p)) else near(), filetypes=kinds)
        if f:
            into.set(os.path.normpath(f))
            look()

    def room():
        d = app.pick_folder('Where to unpack', work.get().strip())
        if d:
            work.set(os.path.normpath(d))
            look()
    app.button(w, 'Browse...', 488, 58, 100, 26, command=pick)
    app.button(w, 'Add...', 488, 112, 100, 26, command=add)
    app.button(w, 'Browse...', 488, 166, 100, 26, command=where)
    app.button(w, 'Browse...', 488, 394, 100, 26, command=room)
    for e in [c for c in w.winfo_children() if c.winfo_class() == 'Entry']:
        e.bind('<FocusOut>', look)
        e.bind('<Return>', look)

    def go():
        r = look()
        if not r:
            messagebox.showerror('Tidy up', 'Choose the archives first: a .zip, .7z or .boffo that is there. The box says what is wrong.', parent=w)
            return
        if not r['Room']:
            messagebox.showerror('Tidy up', 'There is not enough free space for it. The box says how much it needs.', parent=w)
            return
        lines = tidy.words(r)
        if r['Hours'] > 0.5 or drop.get():
            if not messagebox.askyesno('Tidy up', '\n\n'.join(lines[2:] + (['What you tidied up is deleted at the end, once all of it has been read back from the cold storage.' if into.get().strip() else
                                                                              'Your old archives are deleted at the end, once the new one has been read back.'] if drop.get() else []) + ['Start now?']),
                                       icon='warning', parent=w):
                return
        all_ = archives()
        app.cold['Tidy'] = all_[0]
        app.save_settings()
        args = ['cold-storage', '--tidy', '--archive', all_[0]]
        for x in all_[1:]:
            args += ['--merge', x]
        if into.get().strip():
            args += ['--into', os.path.normpath(into.get().strip())]
        if work.get().strip():
            args += ['--work', os.path.normpath(work.get().strip())]
        if not sort.get() and into.get().strip() and not CS.KINDS.search(into.get().strip()):
            messagebox.showerror('Tidy up', 'For a folder with an archive for each system, tick "Sort it into a folder for each system" too.', parent=w)
            return
        args += ([] if sort.get() else ['--keep-folders']) + (['--delete-old'] if drop.get() else []) + (['--leave-junk'] if junk.get() else [])
        w.destroy()
        app.start(args, 'Tidy up')
        app.after_run = lambda code: code and threading.Thread(target=tidy.recover, daemon=True).start()   # (stopped: what it unpacked goes)
    app.button(w, 'Good habits...', 12, 602, 130, 32, command=lambda: habits(app, w))
    app.button(w, 'Cancel', 498, 602, 90, 32, command=w.destroy)
    app.button(w, 'Tidy up', 382, 602, 110, 32, 'primary', command=go)
    w.bind('<Escape>', lambda e: w.destroy())
    fill()
    look()
    w.grab_set()
    return w
