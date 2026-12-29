"""The connection window: which of your devices are connected, and the message board they share. Its second tab shows the boards of
all your servers together (allboards.py). A window of its own: it can go anywhere, and closing it disconnects (on the host it only closes).
On a computer that hosts and is connected too, the two look like one window: a tab for each, and only one is open (App.one_board). Reads and writes the files board.py describes."""

import os

from . import board as B, directwin, gems, logshare, threads
from .allboards import AllBoards, Follow, Writer, ask_log, wrap, connection_state, device_gem, device_line
from .remote import crown_of, shown_version, version_of

TITLE, EVERYONE = 'Message board', 'Everyone'


class BoardWindow:
    def __init__(self, app, remote=None, runner=None, hidden=False):
        """hidden: only for the windows with direct messages, until it is opened.
        remote: the server this computer is connected to, through runner (remote connect); without: the host's own board."""
        from . import remote as RM
        from .gui import Tooltip
        self.app, self.remote, self.runner = app, remote, runner
        self.dir = B.folder(remote) if remote else os.path.join(B.BOXES, B.HERE)
        self.out = os.path.join(self.dir, 'out') if remote else self.dir
        self.has_board = bool(not remote or remote.get('ToolsHost'))
        self.title = f'Connected to {RM.title(remote)}' if remote else f'{TITLE} (this computer is the server)'
        self.name = RM.title(remote) if remote else ''
        self.shown, self.pending, self.known, self.unread, self.said_state = None, {}, None, 0, None
        self.joined = set()
        tk, T = app.tk, app.theme
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])   # (not tied to the main window: it can go behind it, or to another screen)
        w.title(self.title)
        w.geometry(f'770x440+{app.root.winfo_rootx() + 60}+{max(0, app.root.winfo_rooty() + 60)}')
        w.minsize(600, 280)
        tabs = tk.Frame(w, bg=T['Surface'])
        tabs.pack(fill='x', padx=12, pady=(10, 0))
        self.tabs = [app.button(tabs, 'This server' if remote else 'This board', 0, 0, command=self.show_one), app.button(tabs, 'All boards', 0, 0, command=self.show_all)]
        for t in self.tabs:
            t.pack(side='left', padx=(0, 6), ipadx=10, ipady=1)
        self.beside = app.button(tabs, '', 0, 0, command=lambda: self.other().show_one() if self.other() else app.host_board())
        self.beside.configure(bg=T['Input'], fg=T['Text'])
        self.beside.place_forget()   # (shown when there is another board: name_tabs)
        self.hidden = hidden
        Tooltip(self.tabs[1], 'The message boards of all your servers together, by time.')
        self.one = one = tk.Frame(w, bg=T['Surface'])
        self.state = tk.Label(one, text='', font=app.bold, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left', wraplength=690)
        self.state.pack(fill='x', padx=12, pady=(8, 4))
        wrap(self.state)
        app.look.talks(self.state, 0)
        self.spinner = gems.Spinner(app, one, 12, 10, T['Surface'])
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=12, pady=(4, 10))
        self.push = None
        if remote:
            self.push = tk.Checkbutton(foot, text='Auto push to it when a run ends (asks first)', variable=app.auto_push, command=app.save_auto_push, font=app.font, anchor='w',
                                       fg=T['Text'], bg=T['Surface'], activebackground=T['Surface'], activeforeground=T['Text'], selectcolor=T['Input'], bd=0, highlightthickness=0)
            self.push.pack(side='left')
        else:
            self.push = app.button(foot, 'Kick...', 0, 0, 90, 28, command=self.kick)   # (shown on its own tab only, like the tick box)
            self.push.pack(side='left')
            Tooltip(self.push, 'Disconnects the device picked in the list, now. It keeps its key: after five minutes it can connect again.')
        b = app.button(foot, 'Disconnect' if remote else 'Close', 0, 0, 100, 28, command=self.close)
        b.pack(side='right', ipady=3, ipadx=8)
        self.leave = b
        self.log = app.button(foot, 'Send log...', 0, 0, 100, 28, command=lambda: self.all.send_log() if self.on_all else self.send_log())
        self.log.pack(side='right', ipady=3, ipadx=8, padx=(0, 8))
        Tooltip(self.log, 'Sends the log of a run to one of your devices, such as when something went wrong here.')
        self.direct_b = app.button(foot, 'Direct...', 0, 0, 90, 28, command=self.choose_direct)
        Tooltip(self.direct_b, 'The direct messages between this computer and one other, in a window of their own. They stay on the board too.\nOr double-click a direct message.')
        if self.has_board:
            line = tk.Frame(one, bg=T['Surface'])
            line.pack(side='bottom', fill='x', padx=12, pady=4)
            tk.Label(line, text='To:', font=app.font, fg=T['Text'], bg=T['Surface']).pack(side='left')
            self.to = tk.StringVar(value=EVERYONE)   # (a device that is gone from the list stays picked: never everybody instead)
            self.pick = tk.OptionMenu(line, self.to, EVERYONE)
            self.pick.configure(font=app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], disabledforeground=T['Muted'], relief='flat', highlightthickness=0, bd=0, anchor='w', width=18)
            self.pick['menu'].configure(bg=T['Input'], fg=T['Text'])
            self.pick.pack(side='left', padx=(4, 8), ipady=1)
            Tooltip(self.pick, 'Everyone, or one device: a direct message, shown only there and here.\nDouble-click a device in the list to pick it.')
            self.text = Writer(app, line, lambda: B.limit(B.read(os.path.join(self.dir, B.BOARD))), self.send)
            self.box = self.text.box
            Tooltip(self.box, 'Enter sends it, Shift+Enter starts a new line.')
            self.go = app.button(line, 'Leave message', 0, 0, 110, 26, 'primary', command=self.send)
            self.go.pack(side='right', padx=(6, 0), ipadx=6, ipady=1)
            self.box.pack(side='left', fill='x', expand=True)
            mid = tk.Frame(one, bg=T['Surface'])
            mid.pack(fill='both', expand=True, padx=12)
            left = tk.Frame(mid, bg=T['Surface'], width=250)
            left.pack(side='left', fill='y')
            left.pack_propagate(False)
            tk.Label(left, text='Your devices', font=app.head, fg=T['Gold'], bg=T['Surface'], anchor='w').pack(fill='x')
            self.devices = tk.Listbox(left, font=app.font, bg=T['Input'], fg=T['Text'], selectbackground=T['Border'], relief='flat', highlightthickness=1,
                                      highlightbackground=T['Border'], activestyle='none')
            self.devices.pack(fill='both', expand=True)
            self.gems = gems.GemColumn(app, self.devices)
            self.devices.bind('<Double-Button-1>', self.pick_device)
            self.names, self.can = [], []
            right = tk.Frame(mid, bg=T['Surface'])
            right.pack(side='left', fill='both', expand=True, padx=(10, 0))
            tk.Label(right, text='Messages', font=app.head, fg=T['Gold'], bg=T['Surface'], anchor='w').pack(fill='x')
            sb = app.ttk.Scrollbar(right)
            sb.pack(side='right', fill='y')
            self.list = tk.Text(right, font=app.font, wrap='word', bg=T['Input'], fg=T['Text'], relief='flat', highlightthickness=1, highlightbackground=T['Border'],
                                state='disabled', padx=6, pady=4, yscrollcommand=sb.set)
            self.list.pack(fill='both', expand=True)
            self.follow, self.lines = Follow(self.list, sb), []   # (the line each message starts at, the message)
            self.list.bind('<Double-Button-1>', self.pop_out)
            self.list.tag_configure('who', foreground=T['Gold'], font=app.bold)
            self.list.tag_configure('when', foreground=T['Muted'])
        else:
            note = tk.Label(one, text='This server is not a ROM tools host, so it has no list of devices and no message board. You are connected to it: '
                             'push and pull from the Servers tab, or tick auto push here.', font=app.font, fg=T['Muted'], bg=T['Surface'],
                     anchor='nw', justify='left', wraplength=690)
            note.pack(fill='both', expand=True, padx=12)
            wrap(note)
        self.all = AllBoards(app, w, remote['Name'] if remote else '')
        self.on_all = False
        self.show_one()
        if hidden:
            w.withdraw()
        w.protocol('WM_DELETE_WINDOW', self.close)
        w.bind('<FocusIn>', lambda e: self.read_all())
        self.tick()

    def show_one(self):
        self.turn(False)
        if self.has_board:
            self.box.focus_set()

    def show_all(self):
        self.turn(True)
        self.all.box.focus_set()

    def other(self):
        """The window behind this one: of the server this computer is connected to, or its own board."""
        o = self.app.board_win if self.remote else self.app.connection
        return o if o and o is not self and o.alive() else None

    def turn(self, on_all):
        """Shows one of the two tabs."""
        if not self.hidden:
            self.app.one_board(self)
        self.hidden = False
        self.on_all, T = on_all, self.app.theme
        for t, on in zip(self.tabs, (not on_all, on_all)):
            t.configure(bg=T['Border'] if on else T['Input'], fg=T['Gold'] if on else T['Text'])
        (self.one if on_all else self.all.frame).pack_forget()
        (self.all.frame if on_all else self.one).pack(fill='both', expand=True)
        if self.push:
            if on_all:
                self.push.pack_forget()
            else:
                self.push.pack(side='left')
        if self.has_board or on_all:
            for x in (self.log, self.direct_b):
                x.pack(side='right', ipady=3, ipadx=8, padx=(0, 8))
        else:
            self.log.pack_forget()
            self.direct_b.pack_forget()
        self.w.deiconify()
        self.w.lift()
        self.name_tabs()

    def name_tabs(self):
        n = self.all.unread
        text = f'All boards ({n})' if n else 'All boards'
        if self.tabs[1].cget('text') != text:
            self.tabs[1].configure(text=text)
        self.app.name_direct(self.direct_b)
        o = self.other()
        beside = 'This computer' if self.remote and self.app.host_on() else o.name if o and not self.remote else ''
        if self.beside.cget('text') != beside:
            self.beside.configure(text=beside)
            one = self.name if self.remote and beside else 'This server' if self.remote else 'This computer' if beside else 'This board'
            self.tabs[0].configure(text=one)
            self.beside.pack_forget()
            if beside:
                self.beside.pack(side='left', padx=(0, 6), ipadx=10, ipady=1, **{'before': self.tabs[0]} if self.remote else {'after': self.tabs[0]})
        here = self.remote or o
        leave = 'Disconnect all' if self.on_all and (here or self.app.links) else 'Disconnect' if here else 'Close'
        if self.leave.cget('text') != leave:
            self.leave.configure(text=leave)
        title = (f'({self.unread + n}) ' if self.unread + n else '') + self.title
        if self.w.title() != title:
            self.w.title(title)

    def alive(self):
        try:
            return bool(self.w.winfo_exists())
        except self.app.tk.TclError:
            return False

    def status(self):
        """('on', 'lost', 'connecting', 'refused' or 'off', what to show)."""
        if not self.remote:
            on = self.app.host_on()
            return ('on', 'Hosting is on. Every device that connects sees these messages.') if on else ('off', 'Hosting is off: start it to leave messages.')
        return connection_state(self.remote, self.runner)

    def here(self):
        """The other devices that are connected to that server now."""
        b = B.read(os.path.join(self.dir, B.BOARD)) if self.has_board else {}
        return [d['Name'] for d in b.get('Devices') or [] if d.get('Now') and d['Name'] != b.get('You')]

    def tick(self):
        if not self.alive():
            return
        T = self.app.theme
        what, text = self.status()
        if (what, text) != self.said_state:
            self.said_state = (what, text)
            wait = self.remote and what == 'connecting'
            self.spinner.show(wait)
            self.state.pack_configure(padx=(32 if wait else 12, 12))
            self.state.configure(text=text, fg=T['Good'] if what == 'on' else T['Danger'] if what == 'refused' else T['Muted'])
            if self.has_board:
                self.app.enable(self.go, what in ('on', 'connecting', 'lost'))
            if self.remote:
                self.app.show_connection()
        self.all.tick(self.on_all and self.w.focus_displayof() is not None)
        if self.has_board:
            b = self.all.view(self.key(), B.read(os.path.join(self.dir, B.BOARD)))
            if b:
                ids = {m['Id'] for m in b.get('Messages') or []}
                for i in [i for i in self.pending if i in ids]:
                    del self.pending[i]
                view = (b, dict(self.pending), what)
                if view != self.shown:
                    self.show(b, ids, what)
                    self.shown = view
                threads.show_to(self.app, self.pick, self.to.get(), b, EVERYONE)
        self.name_tabs()
        self.w.after(500, self.tick)

    def kick(self):
        i = self.devices.curselection()
        self.app.host_kick(self.names[i[0]] if i and 0 < i[0] < len(self.names) else '', self.w)

    def key(self):
        return self.remote['Name'] if self.remote else ''   # (as All boards names this board)

    def choose_direct(self):
        if self.on_all:
            return self.all.choose_direct(self.direct_b)
        return directwin.choose(self.all, self.direct_b, self.key())

    def pop_out(self, e):
        """A double click on a direct message: those with that device in a window of their own."""
        at = int(self.list.index(f'@{e.x},{e.y}').split('.')[0])
        m = next((m for n, m in reversed(self.lines) if n <= at), None)
        if m and m.get('To'):
            self.all.open_direct(self.key(), directwin.other_end(m, self.all.me(B.read(os.path.join(self.dir, B.BOARD)))))
            return 'break'
        return None

    def pick_device(self, e):
        i = self.devices.nearest(e.y)
        if 0 <= i < len(self.names) and self.names[i] in self.can:
            self.to.set(self.names[i])
            self.box.focus_set()

    def show(self, b, ids, what):
        i = self.devices.curselection()
        was = self.names[i[0]] if i and i[0] < len(self.names) else None
        self.names = [B.server_name(b.get('Host'))] + [d['Name'] for d in b.get('Devices') or []]
        self.can = B.others(b) if b.get('Direct') else []
        menu = self.pick['menu']
        menu.delete(0, 'end')
        for n in [EVERYONE] + self.can:
            menu.add_command(label=n, command=lambda n=n: self.to.set(n), foreground=self.app.theme['Text'] if n == EVERYONE else threads.color(self.app, b, n))
        self.devices.delete(0, 'end')
        host = b.get('Version') or (version_of(self.remote) if self.remote else '')
        self.devices.insert('end', f"{b.get('Host')}{shown_version(host)} (server)" + ('' if self.remote else ', this computer'))
        for d in b.get('Devices') or []:
            self.devices.insert('end', device_line(d, b.get('You') if self.remote else None, what == 'on', host))
            if not (d['Now'] and what == 'on'):
                self.devices.itemconfigure('end', foreground=self.app.theme['Muted'])
        if was in self.names:   # (what was picked stays picked)
            self.devices.selection_set(self.names.index(was))
        crown = B.crown_level(b) or (crown_of(self.remote) if self.remote else 0)
        self.gems.set([gems.crowned(gems.ON if what == 'on' else gems.OFF, crown)] + [device_gem(d, what == 'on') for d in b.get('Devices') or []])
        joined = {m['Src'] for m in b.get('Messages') or [] if 'Src' in m}   # (twoway.py; what was there before is not new)
        new = ids - self.known - {m['Id'] for m in b['Messages'] if 'Src' in m and m['Src'] not in self.joined} if self.known is not None else set()
        self.joined |= joined
        first, self.known = self.known is None, ids
        l = self.list
        top = l.index('@0,0')
        l.configure(state='normal')
        l.delete('1.0', 'end')
        self.lines = []
        for m in sorted(b.get('Messages') or [], key=B.exact):
            self.lines.append((int(l.index('end-1c').split('.')[0]), m))
            who, body = threads.tags(self.app, l, b, directwin.other_end(m, self.all.me(b))) if m.get('To') else ('who', '')
            gems.names(self.app, l, B.headline(m, self.all.me(b)), who, b)
            l.insert('end', '   ' + B.clock(m['Time']) + '\n', 'when')
            l.insert('end', m['Text'] + '\n', body)
            if m.get('Log'):
                logshare.link(self.app, l, m, m['From'], self.w, lambda i=m['Id']: self.all.log_of(self.key(), i))
            l.insert('end', '\n')
        for text, to in self.pending.values():
            who, body = threads.tags(self.app, l, b, to) if to else ('who', '')
            gems.names(self.app, l, f'{B.arrow(self.all.me(b), to)}{B.DIRECT}' if to else 'You', who, b)
            l.insert('end', '   Sending...\n', 'when')
            l.insert('end', text + '\n\n', body)
        if not b.get('Messages') and not self.pending:
            l.insert('end', 'No messages yet. What you leave here can be read from this server and all your devices, also later.', 'when')
        l.configure(state='disabled')
        self.follow.show(first or self.pending, top)
        if new and self.w.focus_displayof() is None:
            self.unread += len(new)
            self.name_tabs()

    def read_all(self):
        if self.unread:
            self.unread = 0
            self.name_tabs()

    def send(self):
        if not self.text.get().strip() or str(self.go.cget('state')) == 'disabled':
            return
        text = self.text.ready(TITLE)
        if not text:
            return
        to = '' if self.to.get() == EVERYONE else self.to.get()
        if to and not self.can:   # (it would show it to everybody)
            self.app.message('This server does not know direct messages. Update its ROM tools, or pick Everyone.', TITLE)
            return
        self.put(text, to)
        self.text.set('')

    def send_log(self):
        b = B.read(os.path.join(self.dir, B.BOARD)) if self.has_board else {}
        if not b or self.status()[0] != 'on':
            self.app.message('Not connected to a message board now.' if self.remote else 'Hosting is off: start it to send a log.', TITLE)
            return
        ask_log(self.app, self.w, b, self.to.get(), self.put)

    def put(self, text, to, log=None):
        out, name, board = self.all.route(self.key(), to) if to and self.all.source(self.key()) else (self.out, to, B.read(os.path.join(self.dir, B.BOARD)))
        self.pending[B.leave(out, text, name, B.limit(board), log)] = (text, to)

    def close(self):
        """The X: only this window, and the one behind it. A device is disconnected; the host goes on hosting. On the All boards tab, or when it was the last
        window that shows them, the other connections end too."""
        behind = None if self.remote else self.other()
        if self.alive():
            self.w.destroy()
        if self.remote:
            self.app.disconnected(self)
        elif behind:
            behind.close()
        self.app.boards_closed(self.on_all)
