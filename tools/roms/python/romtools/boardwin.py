"""The connection window: which of your devices are connected, and the message board they share. A window of its own: it can go
anywhere, and closing it disconnects (on the host it only closes). Reads and writes the files board.py describes."""

import os
import time

from . import board as B, gems

TITLE, EVERYONE = 'Message board', 'Everyone'


class BoardWindow:
    def __init__(self, app, remote=None, runner=None):
        """remote: the server this computer is connected to, through runner (remote connect); without: the host's own board."""
        from . import remote as RM
        from .gui import Tooltip
        self.app, self.remote, self.runner = app, remote, runner
        self.dir = B.folder(remote) if remote else os.path.join(B.BOXES, B.HERE)
        self.out = os.path.join(self.dir, 'out') if remote else self.dir
        self.has_board = bool(not remote or remote.get('ToolsHost'))
        self.title = f'Connected to {RM.title(remote)}' if remote else f'{TITLE} (this computer is the server)'
        self.name = RM.title(remote) if remote else ''
        self.shown, self.pending, self.known, self.unread, self.said_state = None, {}, None, 0, None
        tk, T = app.tk, app.theme
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])   # (not tied to the main window: it can go behind it, or to another screen)
        w.title(self.title)
        w.geometry(f'620x400+{app.root.winfo_rootx() + 60}+{max(0, app.root.winfo_rooty() + 60)}')
        w.minsize(480, 260)
        self.state = tk.Label(w, text='', font=app.bold, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left', wraplength=590)
        self.state.pack(fill='x', padx=12, pady=(10, 4))
        self.spinner = gems.Spinner(app, w, 12, 12, T['Surface'])
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=12, pady=(4, 10))
        self.push = None
        if remote:
            self.push = tk.Checkbutton(foot, text='Auto push to it when a run ends (asks first)', variable=app.auto_push, command=app.save_auto_push, font=app.font, anchor='w',
                                       fg=T['Text'], bg=T['Surface'], activebackground=T['Surface'], activeforeground=T['Text'], selectcolor=T['Input'], bd=0, highlightthickness=0)
            self.push.pack(side='left')
        b = app.button(foot, 'Disconnect' if remote else 'Close', 0, 0, 100, 28, command=self.close)
        b.pack(side='right', ipady=3, ipadx=8)
        if self.has_board:
            line = tk.Frame(w, bg=T['Surface'])
            line.pack(side='bottom', fill='x', padx=12, pady=4)
            self.text = tk.StringVar()
            tk.Label(line, text='To:', font=app.font, fg=T['Text'], bg=T['Surface']).pack(side='left')
            self.to = tk.StringVar(value=EVERYONE)   # (a device that is gone from the list stays picked: never everybody instead)
            self.pick = tk.OptionMenu(line, self.to, EVERYONE)
            self.pick.configure(font=app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], disabledforeground=T['Muted'], relief='flat', highlightthickness=0, bd=0, anchor='w', width=18)
            self.pick['menu'].configure(bg=T['Input'], fg=T['Text'])
            self.pick.pack(side='left', padx=(4, 8), ipady=1)
            Tooltip(self.pick, 'Everyone, or one device: a direct message, shown only there and here.\nDouble-click a device in the list to pick it.')
            self.box = tk.Entry(line, textvariable=self.text, font=app.font, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat',
                                highlightthickness=1, highlightbackground=T['Border'], highlightcolor=T['Gold'])
            self.go = app.button(line, 'Leave message', 0, 0, 110, 26, 'primary', command=self.send)
            self.go.pack(side='right', padx=(6, 0), ipadx=6, ipady=1)
            self.box.pack(side='left', fill='x', expand=True, ipady=4)
            self.box.bind('<Return>', lambda e: self.send())
            mid = tk.Frame(w, bg=T['Surface'])
            mid.pack(fill='both', expand=True, padx=12)
            left = tk.Frame(mid, bg=T['Surface'], width=200)
            left.pack(side='left', fill='y')
            left.pack_propagate(False)
            tk.Label(left, text='Your devices', font=app.bold, fg=T['Gold'], bg=T['Surface'], anchor='w').pack(fill='x')
            self.devices = tk.Listbox(left, font=app.font, bg=T['Input'], fg=T['Text'], selectbackground=T['Border'], relief='flat', highlightthickness=1,
                                      highlightbackground=T['Border'], activestyle='none')
            self.devices.pack(fill='both', expand=True)
            self.gems = gems.GemColumn(app, self.devices)
            self.devices.bind('<Double-Button-1>', self.pick_device)
            self.names, self.can = [], []
            right = tk.Frame(mid, bg=T['Surface'])
            right.pack(side='left', fill='both', expand=True, padx=(10, 0))
            tk.Label(right, text='Messages', font=app.bold, fg=T['Gold'], bg=T['Surface'], anchor='w').pack(fill='x')
            sb = tk.Scrollbar(right)
            sb.pack(side='right', fill='y')
            self.list = tk.Text(right, font=app.font, wrap='word', bg=T['Input'], fg=T['Text'], relief='flat', highlightthickness=1, highlightbackground=T['Border'],
                                state='disabled', padx=6, pady=4, yscrollcommand=sb.set)
            self.list.pack(fill='both', expand=True)
            sb.configure(command=self.list.yview)
            self.list.tag_configure('who', foreground=T['Gold'], font=app.bold)
            self.list.tag_configure('when', foreground=T['Muted'])
            self.box.focus_set()
        else:
            tk.Label(w, text='This server is not a ROM tools host, so it has no list of devices and no message board. You are connected to it: '
                             'push and pull from the Servers tab, or tick auto push here.', font=app.font, fg=T['Muted'], bg=T['Surface'],
                     anchor='nw', justify='left', wraplength=590).pack(fill='both', expand=True, padx=12)
        w.protocol('WM_DELETE_WINDOW', self.close)
        w.bind('<FocusIn>', lambda e: self.read_all())
        self.tick()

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
        s = B.read(os.path.join(self.dir, 'state.json'))
        if not self.runner.running and s.get('State') != 'refused':
            return 'off', 'Not connected any more.'
        what = s.get('State') or 'connecting'
        return what, {'on': f'Connected to {self.name}', 'connecting': f'Connecting to {self.name}...'}.get(what) or s.get('Why') or 'Not connected.'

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
        if self.has_board:
            b = B.read(os.path.join(self.dir, B.BOARD))
            if b:
                ids = {m['Id'] for m in b.get('Messages') or []}
                for i in [i for i in self.pending if i in ids]:
                    del self.pending[i]
                view = (b, dict(self.pending), what)
                if view != self.shown:
                    self.show(b, ids, what)
                    self.shown = view
        self.w.after(500, self.tick)

    def pick_device(self, e):
        i = self.devices.nearest(e.y)
        if 0 <= i < len(self.names) and self.names[i] in self.can:
            self.to.set(self.names[i])
            self.box.focus_set()

    def show(self, b, ids, what):
        self.names = [B.server_name(b.get('Host'))] + [d['Name'] for d in b.get('Devices') or []]
        self.can = B.others(b) if b.get('Direct') else []
        menu = self.pick['menu']
        menu.delete(0, 'end')
        for n in [EVERYONE] + self.can:
            menu.add_command(label=n, command=lambda n=n: self.to.set(n))
        self.devices.delete(0, 'end')
        self.devices.insert('end', f"{b.get('Host')} (server)" + ('' if self.remote else ', this computer'))
        for d in b.get('Devices') or []:
            self.devices.insert('end', d['Name'] + (', this computer' if self.remote and d['Name'] == b.get('You') else '') if d['Now'] and what == 'on' else
                                f"{d['Name']}: left {time.strftime('%H:%M', time.localtime(d['Seen']))}" if d.get('Seen') else d['Name'])
            if not (d['Now'] and what == 'on'):
                self.devices.itemconfigure('end', foreground=self.app.theme['Muted'])
        self.gems.set([gems.ON if what == 'on' else gems.OFF] + [gems.UNKNOWN if what != 'on' else gems.ON if d['Now'] else gems.OFF for d in b.get('Devices') or []])
        new = ids - self.known if self.known is not None else set()
        first, self.known = self.known is None, ids
        l = self.list
        end = first or l.yview()[1] >= 0.999   # reading back: stay there; at the newest message: follow
        top = l.index('@0,0')
        l.configure(state='normal')
        l.delete('1.0', 'end')
        for m in b.get('Messages') or []:
            t = time.localtime(m['Time'])
            l.insert('end', B.headline(m, b.get('You') or B.server_name(b.get('Host'))), 'who')
            l.insert('end', time.strftime('   %H:%M' if t[:3] == time.localtime()[:3] else '   %d %b %H:%M', t) + '\n', 'when')
            l.insert('end', m['Text'] + '\n\n')
        for text, to in self.pending.values():
            l.insert('end', f'You to {to}, only' if to else 'You', 'who')
            l.insert('end', '   Sending...\n', 'when')
            l.insert('end', text + '\n\n')
        if not b.get('Messages') and not self.pending:
            l.insert('end', 'No messages yet. What you leave here can be read from this server and all your devices, also later.', 'when')
        l.configure(state='disabled')
        if end or self.pending:
            l.see('end')
        else:
            l.yview(top)
        if new and self.w.focus_displayof() is None:
            self.unread += len(new)
            self.w.title(f'({self.unread}) {self.title}')

    def read_all(self):
        if self.unread:
            self.unread = 0
            self.w.title(self.title)

    def send(self):
        if not self.text.get().strip() or str(self.go.cget('state')) == 'disabled':
            return
        text = B.clean(self.text.get())
        to = '' if self.to.get() == EVERYONE else self.to.get()
        if to and not self.can:   # (it would show it to everybody)
            self.app.message('This server does not know direct messages. Update its ROM tools, or pick Everyone.', TITLE)
            return
        self.pending[B.leave(self.out, text, to)] = (text, to)
        self.text.set('')

    def close(self):
        """The X: only this window. A device is disconnected; the host goes on hosting."""
        if self.alive():
            self.w.destroy()
        if self.remote:
            self.app.disconnected(self)
