"""Find handhelds...: looks on your own network for devices that let games in over Wi-Fi, and adds the picked one to your servers (handhelds.py)."""
import queue
import threading

from . import askwin as messagebox
from . import deck as DK
from . import handhelds as H
from . import remote as RM
from . import winfit

OTHER = 'Something else (a NAS, a computer...)'


def free_name(name):
    taken = {x.lower() for r in RM.read_remotes() for x in (r['Name'], r.get('Nickname') or '')}
    return next(n for n in [name] + [f'{name} {i}' for i in range(2, 999)] if n.lower() not in taken)


def line(x):
    """One that was found, as the list shows it."""
    what = x['Saved'] and f"your server {title(x['Saved'])}" or x['Moved'] and f"your server {title(x['Moved'])}, which has another address now" or x['Device'] \
        or ('a computer that acts Boffo' if x['Boffo'] else 'your router' if x['Router'] else 'a handheld, by the look of it: which kind?' if x.get('Small') else 'not known: what is it?')
    return f"{x['Host']}{'' if x['Port'] == 22 else ':' + str(x['Port'])}  {x['Name'] + ': ' if x['Name'] else ''}{what}"


def title(name):
    return next((RM.title(r) for r in RM.read_remotes() if r['Name'] == name), name)


def show(app, parent, done):
    """done: called with the server that was added, or given its new address."""
    from .gui import THEME
    tk = app.tk
    w = tk.Toplevel(parent, bg=THEME['Surface'])
    w.title('Find handhelds')
    winfit.soon(w)
    w.transient(parent)
    w.geometry(f'560x430+{app.panel.winfo_rootx() + 7}+{app.panel.winfo_rooty() + 60}')
    about = app.label(w, 'Looks on your own network, and nowhere else, for devices that let games in over Wi-Fi. It only sees who answers: it never logs in.', 16, 12, 528)
    about.configure(wraplength=524, justify='left')
    about.place(height=36)
    told = app.label(w, '', 16, 54, 400, bold=True)
    lst = tk.Listbox(w, font=app.font, bg=THEME['Input'], fg=THEME['Text'], selectbackground=THEME['Border'], selectforeground=THEME['Text'], relief='flat',
                     highlightthickness=1, highlightbackground=THEME['Border'], activestyle='none', exportselection=False)
    lst.place(x=16, y=84, width=528, height=108)
    app.label(w, 'What is it?', 16, 206, 90, bold=True)
    kind = tk.StringVar(value=OTHER)
    menu = app.option_menu(w, kind, 120, 202, 300)
    menu['menu'].delete(0, 'end')
    for k in [f.device for f in H.ALL] + [OTHER]:
        menu['menu'].add_command(label=k, command=lambda k=k: choose(k))
    app.label(w, 'Name', 16, 240, 90, bold=True)
    name = app.entry(w, '', 120, 238, 300)
    app.label(w, 'User there', 16, 272, 90, bold=True)
    user = app.entry(w, '', 120, 270, 300)
    hint = app.label(w, '', 16, 304, 528)
    hint.configure(wraplength=524, justify='left', anchor='nw')
    hint.place(height=66)
    state = {'Found': None, 'Stop': False, 'Turn': 0, 'Name': '', 'Chosen': {}}
    heard = queue.Queue()

    def picked():
        at = lst.curselection()
        return state['Found'][at[0]] if at and state['Found'] else None

    def filled(*_):
        """The rows for the kind that is chosen."""
        x, f = picked(), H.of(kind.get())
        known = bool(x and (x['Saved'] or x['Moved']))
        if name.get() == state['Name']:
            state['Name'] = '' if not x else title(x['Saved'] or x['Moved']) if known else free_name(f.device if f else x['Name'] or 'Server')
            name.set(state['Name'])
        user.set('' if known else f.user if f else '')
        if x and x['Saved']:
            say = 'You have this one already, and it answers.'
        elif x and x['Moved']:
            say = f"It has the key of {title(x['Moved'])}, so it is the same device: your router gave it another address. Use it saves the new one."
        elif x and x['Boffo']:
            say = 'This is a computer with these tools that lets others in. Add it on the Servers tab (Add..., tick "Is it Boffo?"), then press Pair...'
        elif not x:
            say = 'Not there? Wake it up and keep its screen on, and switch SSH (or its file sharing) on: where that is differs, see "What is it?". It has to be on the same Wi-Fi as this computer, not on a guest network.'
            if f:
                say = f'On {f.device} it is switched on in: {f.on}. Then press Look again.'
        elif f and f.user and f.passwords:
            say = f"It comes with the user {f.user} and the password {' or '.join(f.passwords)}, unless you chose your own. The password is asked when something is copied, and never saved. Games go in {f.folders[0]}."
        elif f and f.device in DK.KINDS:
            say = f'A Steam Deck. The user is deck, the password the one you chose there with passwd; no password yet, or SSH not on? In {f.on}. The {DK.ROOT[f.device]} folder is looked up, also on the card.'
        elif f:
            say = f"The user and the password are the ones you chose in {f.on}. Games go in {f.folders[0]}."
        else:
            say = 'It does not say what it is. Choose it under "What is it?": that fills in the user and the folder for games. For a NAS or a computer, type the user; Edit... on the Servers tab has the rest.'
        hint.configure(text=say)
        go.configure(text='Use it' if known else 'Add it')

    def pick(*_):
        x = picked()
        if x:
            told_so = state['Chosen'].get(x['Host']) or ('' if x['Device'] or x['Saved'] or x['Boffo'] or x['Router'] else state['Chosen'].get(''))
            kind.set(told_so or (x['Device'] if H.of(x['Device']) else OTHER))
        filled()

    def choose(k):
        """What it is, said by you: that counts from now on, also after Look again. Before anything was found: for what has no name."""
        x = picked()
        state['Chosen'][x['Host'] if x else ''] = k
        kind.set(k)

    def look():
        state.update(Found=None, Turn=state['Turn'] + 1)
        lst.delete(0, 'end')
        told.configure(text='Looking...')
        again.configure(state='disabled')
        turn = state['Turn']
        gone = lambda: state['Stop'] or state['Turn'] != turn

        def search():
            try:
                heard.put((turn, 'found', H.find(lambda part: heard.put((turn, 'part', part)), gone)))
            except (RuntimeError, OSError) as e:
                heard.put((turn, 'error', str(e)))
        threading.Thread(target=search, daemon=True).start()
        w.after(100, listen)

    def listen():
        while True:
            try:
                turn, what, x = heard.get_nowait()
            except queue.Empty:
                break
            if turn != state['Turn']:
                continue
            if what == 'part':
                told.configure(text=f'Looking... {min(99, int(x * 100))}%')
                continue
            again.configure(state='normal')
            state['Found'] = x if what == 'found' else []
            if what == 'error':
                told.configure(text='Could not look')
                hint.configure(text=x)
                return
            for f in x:
                lst.insert('end', line(f))
            told.configure(text=f"{len(x)} {'answers' if len(x) == 1 else 'answer'}:" if x else 'Nothing answers')
            if x and not x[0]['Router']:
                lst.selection_set(0)
            pick()
            return
        w.after(100, listen)

    def use():
        x = picked()
        if not x:
            messagebox.showinfo('Find handhelds', 'Pick one in the list first.' if state['Found'] else 'Nothing was found yet.', parent=w)
            return
        if x['Boffo'] and not x['Saved']:
            messagebox.showinfo('Find handhelds', hint.cget('text'), parent=w)
            return
        try:
            if x['Saved']:
                r = RM.get_remote(x['Saved'])
            elif x['Moved']:
                r = H.moved(x)
            else:
                n, u = name.get().strip(), user.get().strip()
                if not n or not u or any(c in n for c in '/\\:;,'):
                    messagebox.showinfo('Find handhelds', 'It needs a name (without / \\ : ; ,) and the user to log in with there.', parent=w)
                    return
                if any(s['Name'].lower() == n.lower() for s in RM.read_remotes()):
                    messagebox.showinfo('Find handhelds', f'You have a server called {n} already. Choose another name.', parent=w)
                    return
                r = H.add(x, kind.get(), n, u)
        except SystemExit as e:
            messagebox.showinfo('Find handhelds', str(e), parent=w)
            return
        close()
        done(r)

    def close():
        state['Stop'] = True
        w.destroy()
    again = app.button(w, 'Look again', 434, 48, 110, 28, command=look)
    go = app.button(w, 'Add it', 344, 386, 100, 30, 'primary', command=use)
    app.button(w, 'Cancel', 454, 386, 90, 30, command=close)
    lst.bind('<<ListboxSelect>>', pick)
    lst.bind('<Double-Button-1>', lambda e: use())
    kind.trace_add('write', filled)
    w.bind('<Escape>', lambda e: close())
    w.protocol('WM_DELETE_WINDOW', close)
    w.kinds = menu
    look()
    w.grab_set()
    return w
