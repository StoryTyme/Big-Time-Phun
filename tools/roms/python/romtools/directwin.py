"""The direct messages between this computer and one other in a window of their own, which opens by itself when there is a new one. They
stay on the board too; this only shows them apart. It reads the boards through the All boards tab (allboards.py) of the window it was
opened from, and closes with that one."""

import os

from . import board as B, gems, logshare, threads


def between(m, me, other):
    """Is it a direct message between these two?"""
    return bool(m.get('To')) and {m['From'], m['To']} == {me, other}


def other_end(m, me):
    return m['To'] if m['From'] == me else m['From']


def plain(name):
    return name[:-9] if name.endswith(' (server)') else name


def partners(board, me):
    """The devices a window can be opened for: those a message can go to, and those there are messages with."""
    out = B.others(board) if board.get('Direct') else []
    for m in board.get('Messages') or []:
        if m.get('To') and me in (m['From'], m['To']):
            other = other_end(m, me)
            if other not in out and other != me:
                out.append(other)
    return out


def waiting(app):
    """How many direct messages came that were not looked at in their own window yet."""
    return sum(map(len, app.direct_new.values()))


def choose(hub, button, key):
    """The Direct... button: a list of the devices, with how many new messages each has. key: the board, None for all of them."""
    T, any_ = hub.app.theme, False
    menu = hub.app.tk.Menu(button, tearoff=0, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], font=hub.app.font)
    for s in hub.src:
        if key is not None and s['Key'] != key:
            continue
        for n in partners(s['Board'], hub.me(s['Board'])) if s['Board'] else []:
            if key is None and hub.same(s['Key'], n) != (s['Key'], n):
                continue   # (this computer's own board lists it)
            new = len(hub.app.direct_new.get(hub.same(s['Key'], n)) or ())
            menu.add_command(label=n + (f' ({new})' if new else '') + ('' if key is not None else f"  [{s['Name']}]"), foreground=threads.color(hub.app, s['Board'], n), command=lambda k=s['Key'], n=n: hub.open_direct(k, n))
            any_ = True
    if not any_:
        menu.add_command(label='No other devices on the board yet', state='disabled')
    menu.add_separator()
    menu.add_checkbutton(label='Open a window for new ones', variable=hub.app.direct_open, command=hub.app.save_settings, selectcolor=T['Text'])
    menu.tk_popup(button.winfo_rootx(), max(0, button.winfo_rooty() - menu.winfo_reqheight()))
    return menu


class DirectWindow:
    def __init__(self, hub, key, other, asked=True):
        """hub: the AllBoards it reads through; key: the board (as there); other: the device or server the messages are with. Not asked: it
        opened by itself, and what was being typed in goes on."""
        from .allboards import Follow, Writer, ask_log, wrap
        from .gui import Tooltip
        self.hub, self.key, self.other, self.app = hub, key, other, hub.app
        self.src, self.shown, self.known, self.unread = {}, None, None, 0
        app, tk, T = self.app, self.app.tk, self.app.theme
        top = hub.frame.winfo_toplevel()
        was = None if asked else app.focus()
        self.w = w = tk.Toplevel(top, bg=T['Surface'])
        near = top if top.winfo_viewable() else app.root
        n = 24 * (sum(1 for d in hub.direct.values() if d.alive()) % 6)
        x = near.winfo_rootx() + near.winfo_width() + 12   # beside it, or over it when there is no room
        x = x if x + 460 <= near.winfo_screenwidth() else near.winfo_rootx() + 60
        w.geometry(f'460x380+{max(0, x) + n}+{max(0, near.winfo_rooty()) + n}')
        w.minsize(430, 260)
        self.state = tk.Label(w, text='', font=app.bold, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left')
        self.state.pack(fill='x', padx=12, pady=(10, 4))
        wrap(self.state)
        app.look.talks(self.state, 0)
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=12, pady=(4, 10))
        app.button(foot, 'Close', 0, 0, 100, 28, command=w.destroy).pack(side='right', ipady=3, ipadx=8)
        app.button(foot, 'Send log...', 0, 0, 100, 28, command=lambda: ask_log(app, w, self.board(), other, self.leave)).pack(side='right', ipady=3, ipadx=8, padx=(0, 8))
        self.auto = tk.Checkbutton(foot, text='Open for new ones', variable=app.direct_open, command=app.save_settings, font=app.font, anchor='w', fg=T['Text'], bg=T['Surface'],
                                   activebackground=T['Surface'], activeforeground=T['Text'], selectcolor=T['Input'], bd=0, highlightthickness=0)
        self.auto.pack(side='left')
        Tooltip(self.auto, 'Ticked: a new direct message, sent or received, opens this window for it again, also after you closed it.\nUnticked: Direct... on the message board shows how many are waiting.')
        line = tk.Frame(w, bg=T['Surface'])
        line.pack(side='bottom', fill='x', padx=12, pady=4)
        self.go = app.button(line, 'Send', 0, 0, 80, 26, 'primary', command=self.send)
        self.go.pack(side='right', padx=(6, 0), ipadx=12, ipady=1)
        self.text = Writer(app, line, lambda: B.limit(self.board()), self.send)
        self.box = self.text.box
        self.box.pack(side='left', fill='x', expand=True)
        mid = tk.Frame(w, bg=T['Surface'])
        mid.pack(fill='both', expand=True, padx=12)
        sb = app.ttk.Scrollbar(mid)
        sb.pack(side='right', fill='y')
        self.list = l = tk.Text(mid, font=app.font, wrap='word', bg=T['Input'], fg=T['Text'], relief='flat', highlightthickness=1, highlightbackground=T['Border'],
                                state='disabled', padx=6, pady=4, yscrollcommand=sb.set)
        l.pack(fill='both', expand=True)
        self.follow = Follow(l, sb)
        l.tag_configure('when', foreground=T['Muted'])
        w.bind('<FocusIn>', lambda e: self.read())
        w.bind('<Destroy>', lambda e: e.widget is w and app.direct_new.pop((key, other), None))   # (it was in sight)
        self.tick()
        if asked:
            self.box.focus_set()
        elif was:
            w.after(100, lambda: self.app.focus_back(was, w))

    def alive(self):
        try:
            return bool(self.w.winfo_exists())
        except self.app.tk.TclError:
            return False

    def reading(self):
        f = self.app.focus() if self.alive() else None
        return bool(f and f.winfo_toplevel() is self.w)

    def board(self):
        return self.src.get('Board') or {}

    def read(self):
        self.unread = 0
        self.app.direct_new.pop((self.key, self.other), None)
        self.app.show_direct()
        self.name()

    def name(self):
        b, s = self.board(), self.src.get('Name')
        me = self.hub.me(b) if b else 'This computer'
        title = (f'({self.unread}) ' if self.unread else '') + f'Direct messages: {plain(me)} and {plain(self.other)}'
        if s and B.server_name(b.get('Host')) not in (me, self.other):
            title += f' [{s}]'   # (on the board of a third one)
        if self.w.title() != title:
            self.w.title(title)

    def said(self, up):
        """Whether the other one is here."""
        b, T = self.board(), self.app.theme
        if not up:
            return ('This computer is not hosting now.' if not self.key else 'Not connected to that server now.'), T['Muted']
        if self.other == B.server_name(b.get('Host')):
            return f'{plain(self.other)} is on', T['Good']
        d = next((d for d in b.get('Devices') or [] if d['Name'] == self.other), None)
        if d and d.get('Now'):
            return f'{self.other} is connected', T['Good']
        return f"{self.other} is not connected" + (f" (left {B.clock(d['Seen'])}): it gets your message when it is back" if d and d.get('Seen') else ''), T['Muted']

    def tick(self):
        s = self.hub.source(self.key)
        if s and s['Board']:
            self.src = s   # (when it is gone, what was there stays readable)
        state = s['State'] if s else 'off'
        b, l = self.board(), self.list
        me = self.hub.me(b) if b else ''
        mine = sorted((m for m in b.get('Messages') or [] if between(m, me, self.other)), key=B.exact)
        waiting = [text for key, to, text in self.hub.pending.values() if key == self.key and to == self.other]
        said = self.said(state == 'on')
        self.app.enable(self.go, state in ('on', 'connecting', 'lost') and bool(b.get('Direct')) and self.other in B.others(b))
        if (mine, waiting, said) != self.shown:
            first, self.shown = self.shown is None, (mine, waiting, said)
            self.state.configure(text=said[0], fg=said[1])
            top = l.index('@0,0')
            l.configure(state='normal')
            l.delete('1.0', 'end')
            who = threads.tags(self.app, l, b, self.other)[0]
            for m in mine:
                gems.names(self.app, l, B.headline(m, me), who, b)
                l.insert('end', '   ' + B.clock(m['Time']) + '\n', 'when')
                l.insert('end', m['Text'] + '\n')
                if m.get('Log'):
                    logshare.link(self.app, l, m, m['From'], self.w, lambda i=m['Id']: self.hub.log_of(self.key, i))
                l.insert('end', '\n')
            for text in waiting:
                gems.names(self.app, l, B.arrow(me, self.other) + B.DIRECT, who, b)
                l.insert('end', '   Sending...\n' if state == 'on' else '   Waiting for the connection...\n', 'when')
                l.insert('end', text + '\n\n')
            if not mine and not waiting:
                l.insert('end', f'No direct messages with {plain(self.other)} yet. What is left here shows only on these two computers.', 'when')
            l.configure(state='disabled')
            self.follow.show(first or waiting, top)
            ids = {m['Id'] for m in mine if m['From'] != me}
            if self.known is not None and not self.reading():
                self.unread += len(ids - self.known)
            self.known = ids
        if self.reading():
            self.app.direct_new.pop((self.key, self.other), None)
        self.name()

    def leave(self, text, to, log=None):
        self.hub.leave(self.key, text, to, log)

    def send(self):
        if not self.text.get().strip() or str(self.go.cget('state')) == 'disabled':
            return
        text = self.text.ready('Direct messages')
        if text:
            self.leave(text, self.other)
            self.text.set('')
            self.tick()
