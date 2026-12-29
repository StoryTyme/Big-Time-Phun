"""The message boards of all your servers in one list: the All boards tab of the connection window, and a window with only that. Each
message stays on its own board; they are only shown together here, so no device sees a message from a server it isn't paired with."""

import bisect
import os

from . import board as B, directwin, everywhere, gems, logshare, threads, twoway
from .remote import shown_version

TITLE, EVERYONE, PICK = 'All boards', 'Everyone', 'Pick a board'
NEWEST = 1000   # messages shown
STATE = {'connecting': 'connecting...', 'lost': 'not reached, trying again', 'refused': 'login refused', 'off': 'not connected'}


def connection_state(remote, runner):
    """('on', 'lost', 'connecting', 'refused' or 'off', what to show) of a connection to a server."""
    from . import remote as RM
    s, name = B.read(os.path.join(B.folder(remote), 'state.json')), RM.title(remote)
    if not runner.running and s.get('State') != 'refused':
        return 'off', 'Not connected any more.'
    what = s.get('State') or 'connecting'
    return what, {'on': f'Connected to {name}', 'connecting': f'Connecting to {name}...'}.get(what) or s.get('Why') or 'Not connected.'


def device_line(d, me, on, host=''):
    """How a device is shown in a list, with its version: here, or since when it is gone. host: the version of the server."""
    from .news import number
    v = d.get('Version') or ''
    name = d['Name'] + shown_version(v)
    if d['Now'] and on:
        if host and v[:1].isdigit() and number(v) != number(host):
            name += ' (older)' if number(v) < number(host) else ' (newer)'
        return name + (', this computer' if d['Name'] == me else '')
    if d.get('Open') and on:
        return name + ': open, not connected'
    return f"{name}: left {B.clock(d['Seen'])}" if d.get('Seen') else name


def device_gem(d, on):
    return gems.crowned(gems.of(d) if on else gems.UNKNOWN, B.crown_level(d))


class Link:
    """A connection to a server without a window of its own (Connect to all)."""
    def __init__(self, remote, runner):
        self.remote, self.runner = remote, runner

    def status(self):
        return connection_state(self.remote, self.runner)


def wrap(label):
    """The text of a label wraps where its window ends, also after a resize."""
    label.bind('<Configure>', lambda e: label.configure(wraplength=max(100, e.width - 4)))


class Writer:
    """The box a message is typed in. It grows with the text; Enter sends, Shift+Enter starts a new line. Near the most a board takes, it
    counts the letters, and over it the message is not sent: nothing is ever cut off."""

    def __init__(self, app, line, most, send):
        """line: the row it is in (the count shows above it); most(): the letters that board takes."""
        T, self.app, self.line, self.most = app.theme, app, line, most
        self.box = b = app.tk.Text(line, height=1, width=8, wrap='word', undo=True, font=app.font, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat',
                                   highlightthickness=1, highlightbackground=T['Border'], highlightcolor=T['Gold'], padx=4, pady=4)
        self.note = app.tk.Label(line.master, text='', font=app.font, bg=T['Surface'], anchor='e')
        b.bind('<Return>', lambda e: (send(), 'break')[1])
        b.bind('<KP_Enter>', lambda e: (send(), 'break')[1])
        b.bind('<Shift-Return>', lambda e: None)   # (as Text does it: a new line)
        b.bind('<Tab>', lambda e: (e.widget.tk_focusNext().focus_set(), 'break')[1])
        b.bind('<<Modified>>', self.changed)
        b.bind('<Configure>', lambda e: b.after_idle(self.fit))

    def get(self):
        return self.box.get('1.0', 'end-1c')

    def set(self, text):
        self.box.delete('1.0', 'end')
        self.box.insert('1.0', text)
        self.count()

    def focus_set(self):
        self.box.focus_set()

    def changed(self, e=None):
        if self.box.edit_modified():
            self.box.edit_modified(False)
            self.fit()
            self.count()

    def fit(self):
        n = self.box.count('1.0', 'end', 'displaylines')
        n = min(max(1, n if isinstance(n, int) else (n or [1])[0]), 6 if self.box.winfo_toplevel().winfo_height() >= 400 else 3)
        if n != self.box.cget('height'):
            self.box.configure(height=n)
            self.box.see('insert')

    def count(self):
        n, most, T = len(B.clean(self.get())), self.most(), self.app.theme
        if n > most * 0.8:
            self.note.configure(text=f'{n:,} of {most:,} letters' + (': too long for this board' if n > most else ''), fg=T['Danger'] if n > most else T['Muted'])
            self.note.pack(side='bottom', fill='x', padx=12, after=self.line)
        else:
            self.note.pack_forget()

    def ready(self, title):
        """The text to send, or '' (and says so) when it is too long."""
        text, most = B.clean(self.get()), self.most()
        if len(text) > most:
            self.app.message(B.too_long(text, most), title)
            return ''
        return text


class Follow:
    """Keeps a list of messages at the newest one while it is resized (narrower means more lines), until you scroll back."""

    def __init__(self, l, sb):
        self.l, self.on = l, True
        for e in ('<MouseWheel>', '<Button-4>', '<Button-5>', '<KeyRelease>', '<ButtonRelease-1>', '<B1-Motion>'):
            l.bind(e, lambda e: l.after_idle(self.look), add='+')
        sb.configure(command=self.scroll)
        l.bind('<Configure>', lambda e: l.after_idle(self.keep), add='+')

    def look(self):
        self.on = self.l.yview()[1] >= 0.999

    def scroll(self, *a):
        self.l.yview(*a)
        self.look()

    def keep(self):
        if self.on:
            self.l.see('end')

    def show(self, first, top):
        """After the messages were written again. top: what was at the top, to stay there when reading back."""
        if first:
            self.on = True
        if self.on:
            self.l.see('end')
        else:
            self.l.yview(top)


class AllBoards:
    """The tab: the servers and their devices, and every message, by time. own: the board the window shows on its other tab (the name
    of the server, '' for this computer's), whose new messages that one counts."""
    def __init__(self, app, parent, own=None):
        from .gui import Tooltip
        self.app, self.own = app, own
        self.shown, self.pending, self.known, self.unread = None, {}, {}, 0
        self.direct = app.directs   # the windows with the direct messages of one device
        self.linked = set()   # the servers whose threads were joined with this computer's own board already (twoway.py)
        self.at, self.cache, self.src, self.rows, self.lines = None, {}, [], [], []   # at: the board to write on
        tk, T = app.tk, app.theme
        self.frame = f = tk.Frame(parent, bg=T['Surface'])
        top = tk.Frame(f, bg=T['Surface'])
        top.pack(fill='x', padx=12, pady=(8, 4))
        self.join = app.button(top, 'Connect to all', 0, 0, 110, 26, command=app.connect_all)
        self.join.pack(side='right', ipadx=8, ipady=1)
        Tooltip(self.join, 'Connects to every ROM tools host this computer is paired with, without pushing or pulling anything.\n'
                           'One that is off is tried again until it answers. Closing the window disconnects.')
        self.state = tk.Label(top, text='', font=app.bold, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left', wraplength=460)
        self.state.pack(side='left', fill='x', expand=True)
        wrap(self.state)
        app.look.talks(self.state, 0)
        line = tk.Frame(f, bg=T['Surface'])
        line.pack(side='bottom', fill='x', padx=12, pady=4)
        tk.Label(line, text='To:', font=app.font, fg=T['Text'], bg=T['Surface']).pack(side='left')
        self.board, self.to, self.text = tk.StringVar(value=PICK), tk.StringVar(value=EVERYONE), None

        def menu(var, wide):
            m = tk.OptionMenu(line, var, var.get())
            m.configure(font=app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], relief='flat', highlightthickness=0, bd=0, anchor='w', width=wide)
            m['menu'].configure(bg=T['Input'], fg=T['Text'])
            m.pack(side='left', padx=(4, 0), ipady=1)
            return m
        self.pick_board, self.pick = menu(self.board, 14), menu(self.to, 14)
        Tooltip(self.pick_board, 'The board the message goes to. Click a message to answer on its board.')
        Tooltip(self.pick, 'Everyone on that board, or one device: a direct message, shown only there and here.\nDouble-click a device in the list to pick it.')
        self.go = app.button(line, 'Leave message', 0, 0, 110, 26, 'primary', command=self.send)
        self.go.pack(side='right', padx=(6, 0), ipadx=6, ipady=1)
        self.text = Writer(app, line, lambda: B.limit((self.source(self.at) or {}).get('Board') or {}), self.send)
        self.box = self.text.box
        self.box.pack(side='left', fill='x', expand=True, padx=(8, 0))
        Tooltip(self.box, 'Enter sends it, Shift+Enter starts a new line.')
        mid = tk.Frame(f, bg=T['Surface'])
        mid.pack(fill='both', expand=True, padx=12)
        left = tk.Frame(mid, bg=T['Surface'], width=250)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        tk.Label(left, text='Servers and devices', font=app.head, fg=T['Gold'], bg=T['Surface'], anchor='w').pack(fill='x')
        self.devices = tk.Listbox(left, font=app.font, bg=T['Input'], fg=T['Text'], selectbackground=T['Border'], relief='flat', highlightthickness=1,
                                  highlightbackground=T['Border'], activestyle='none')
        self.devices.pack(fill='both', expand=True)
        self.gems = gems.GemColumn(app, self.devices)
        self.devices.bind('<Double-Button-1>', self.pick_device)
        right = tk.Frame(mid, bg=T['Surface'])
        right.pack(side='left', fill='both', expand=True, padx=(10, 0))
        tk.Label(right, text='Messages of all boards', font=app.head, fg=T['Gold'], bg=T['Surface'], anchor='w').pack(fill='x')
        sb = app.ttk.Scrollbar(right)
        sb.pack(side='right', fill='y')
        self.list = l = tk.Text(right, font=app.font, wrap='word', bg=T['Input'], fg=T['Text'], relief='flat', highlightthickness=1, highlightbackground=T['Border'],
                                state='disabled', padx=6, pady=4, cursor='arrow', yscrollcommand=sb.set)
        l.pack(fill='both', expand=True)
        self.follow = Follow(l, sb)
        l.tag_configure('who', foreground=T['Gold'], font=app.bold)
        l.tag_configure('board', foreground=T['Info'], font=app.bold)
        l.tag_configure('when', foreground=T['Muted'])
        l.bind('<ButtonRelease-1>', self.answer)
        l.bind('<Double-Button-1>', self.pop_out)

    # -------------------------------------------------------------- what there is
    def read(self, folder):
        """A board's file, read again only when it changed."""
        path = os.path.join(folder, B.BOARD)
        try:
            s = os.stat(path)
        except OSError:
            return {}
        was = self.cache.get(path)
        if not was or was[0] != (s.st_mtime_ns, s.st_size):
            was = self.cache[path] = ((s.st_mtime_ns, s.st_size), B.read(path))
        return was[1]

    def sources(self):
        """The boards: [{Key, Name, State, Why, Board, Out}]. This computer's own first, while it hosts."""
        from . import remote as RM
        out = []
        if self.app.host_on():
            d = os.path.join(B.BOXES, B.HERE)
            b = self.read(d)
            out.append({'Key': '', 'Name': b.get('Host') or 'This computer', 'State': 'on', 'Why': '', 'Board': b, 'Out': d, 'Version': b.get('Version') or '', 'Boffo': B.crown_level(b)})
        for r in RM.read_remotes():
            if not r.get('ToolsHost'):
                continue
            c = self.app.connection_to(r['Name'])
            if c:
                d = B.folder(r)
                state, why = c.status()
                out.append({'Key': r['Name'], 'Name': RM.title(r), 'State': state, 'Why': why, 'Board': self.read(d), 'Out': os.path.join(d, 'out'), 'Version': RM.version_of(r), 'Boffo': RM.crown_of(r)})
            else:
                why = everywhere.not_ready(r, False) or ('not paired yet' if RM.needs_pairing(r) else '')
                out.append({'Key': r['Name'], 'Name': RM.title(r), 'State': 'off', 'Why': why, 'Board': {}, 'Out': '', 'Version': RM.version_of(r), 'Boffo': RM.crown_of(r)})
        names = [s['Name'] for s in out]
        for s in out:   # (two that are called the same)
            if names.count(s['Name']) > 1:
                s['Name'] += f" ({s['Key'] or 'this computer'})"
        for s in out:
            s.update(Raw=s['Board'], Up=s['State'] == 'on', Twin='', Links={})
        if out and not out[0]['Key'] and out[0]['Board']:   # (computers that host for each other are shown once)
            own, pairs = out[0], twoway.links()
            for r in RM.read_remotes() if pairs else []:
                s, device = next((s for s in out[1:] if s['Key'] == r['Name']), None), pairs.get(r['Name'])
                if not s or not device:
                    continue
                d = next((d for d in own['Raw'].get('Devices') or [] if d['Name'] == device), {})
                theirs = s['Raw'] or self.read(B.folder(r))   # (what was there last, when it is not connected)
                own['Board'] = twoway.joined(own['Board'], s['Key'], theirs, device, s['State'] == 'on')
                own['Links'].setdefault(device, []).append(s)
                s.update(Twin=device, Up=s['Up'] or bool(d.get('Now')), Board=twoway.beside(s['Raw'], own['Raw'], device) if s['Raw'] else {})
        return out

    def same(self, key, other):
        """(board, device) of a thread: with a computer that hosts for this one and the other way round, it is that of this computer's own board."""
        s = self.source(key)
        return ('', s['Twin']) if s and s['Twin'] and other == B.server_name(s['Raw'].get('Host')) else (key, other)

    def route(self, key, to):
        """Where a message is left: (folder, to whom, the board it is on). A computer that hosts for this one too gets it over the connection there is."""
        key, to = self.same(key, to)
        s = self.source(key)
        for x in s['Links'].get(to) or []:
            here = next((d for d in s['Raw'].get('Devices') or [] if d['Name'] == to), {}).get('Now')
            if not here and x['State'] == 'on' and x['Raw'].get('Direct'):
                return x['Out'], B.server_name(x['Raw'].get('Host')), x['Raw']
        return s['Out'], to, s['Raw']

    def leave(self, key, text, to='', log=None):
        out, name, board = self.route(key, to)
        self.pending[B.leave(out, text, name, B.limit(board), log)] = (*self.same(key, to), text)

    def view(self, key, raw):
        """A board as its own window shows it."""
        s, own = self.source(key), self.source('')
        if not raw or not s or not own or not own['Raw']:
            return raw
        return own['Board'] if not key else twoway.alone(raw, own['Raw'], s['Twin']) if s['Twin'] else raw

    def source(self, key):
        return next((s for s in self.src if s['Key'] == key), None) if key is not None else None

    @staticmethod
    def me(b):
        return b.get('You') or B.server_name(b.get('Host'))

    # -------------------------------------------------------------- showing it
    def tick(self, seen):
        """Looks for news. seen: this tab is what the user is looking at."""
        self.src, fresh = self.sources(), []
        src = self.src
        self.badges()
        for s in src:
            ids = {m['Id'] for b in (s['Board'], s['Raw']) for m in b.get('Messages') or []}
            for i in [i for i in self.pending if i in ids]:
                del self.pending[i]
            if s['Board']:
                if s['Key'] in self.known:   # (what was on a board before it was joined is not new)
                    self.known[s['Key']] |= {m['Id'] for m in s['Board'].get('Messages') or [] if m.get('Src') and m['Src'] not in self.linked}
                self.linked |= {m['Src'] for m in s['Board'].get('Messages') or [] if m.get('Src')} | {x['Key'] for v in s['Links'].values() for x in v if x['Raw']}
                if s['Key'] in self.known and s['Key'] != self.own:
                    self.unread += sum(1 for m in s['Board']['Messages'] if m['Id'] not in self.known[s['Key']] and m['From'] != self.me(s['Board']) and not self.reading(s['Key'], m))
                if s['Key'] in self.known:
                    me = self.me(s['Board'])
                    for m in s['Board'].get('Messages') or []:
                        if m['Id'] not in self.known[s['Key']] and m.get('To') and me in (m['From'], m['To']):
                            fresh.append((s['Key'], directwin.other_end(m, me)))
                            if m['From'] != me:
                                self.app.direct_new.setdefault(fresh[-1], set()).add(m['Id'])
                self.known[s['Key']] = ids
        if seen:
            self.unread = 0
        view = ([(s['Key'], s['Name'], s['State'], s['Why'], s['Board'], s['Version'], s['Up'], s['Twin'], s['Boffo']) for s in src], dict(self.pending), self.app.joining)
        if view != self.shown:
            first, self.shown = self.shown is None, view
            self.show(first)
        at = self.source(self.at)
        self.app.enable(self.go, bool(at and at['State'] in ('on', 'connecting', 'lost')))
        threads.show_to(self.app, self.pick, self.to.get(), at and at['Board'], EVERYONE)
        for k in dict.fromkeys(fresh) if self.app.direct_open.get() else ():
            if not (k in self.direct and self.direct[k].alive()):
                self.open_direct(*k, asked=False)
        for k, d in list(self.direct.items()):
            if d.alive():
                if d.hub is self:
                    d.tick()
            else:
                del self.direct[k]
        self.app.show_direct()

    def badges(self):
        """What these boards earn: two servers at once, and somebody else with a crown."""
        from .badges import earn
        told = self.app.__dict__.setdefault('boards_earned', set())
        if 'ring' not in told and sum(bool(s['Key']) and s['State'] == 'on' for s in self.src) > 1:
            told.add('ring')
            earn('ring')
        if 'royal' not in told and any(set(B.crowns(s['Raw'])) - {'You', self.me(s['Raw']), None if s['Key'] else s['Raw'].get('Host')} for s in self.src if s['Raw']):
            told.add('royal')
            earn('royal')

    # -------------------------------------------------------------- the direct messages of one device apart
    def open_direct(self, key, other, asked=True):
        key, other = self.same(key, other)
        if asked:
            self.app.direct_new.pop((key, other), None)
        d = self.direct.get((key, other))
        if d and d.alive():
            d.w.deiconify()
            d.w.lift()
            d.box.focus_set()
        else:
            d = self.direct[key, other] = directwin.DirectWindow(self, key, other, asked)
        return d

    def reading(self, key, m):
        """Is it a direct message in a window of its own that is being looked at?"""
        d = self.direct.get((key, m['From'])) if m.get('To') else None
        return bool(d and d.reading())

    def choose_direct(self, button):
        return directwin.choose(self, button, None)

    def pop_out(self, e):
        """A double click on a direct message."""
        i = bisect.bisect_right([x[0] for x in self.lines], int(self.list.index(f'@{e.x},{e.y}').split('.')[0])) - 1
        if i >= 0 and self.lines[i][2].get('To'):
            _, key, m = self.lines[i]
            s = self.source(key)
            if s:
                self.open_direct(key, directwin.other_end(m, self.me(s['Board'])))
                return 'break'
        return None

    def show(self, first=False):
        src, T = self.src, self.app.theme
        away = [s for s in src if s['Key']]
        on = [s for s in away if s['Up']]
        text = 'Connecting to your servers...' if self.app.joining else f"Connected to {len(on)} of {len(away)} server{'' if len(away) == 1 else 's'}" if away else \
            'No ROM tools hosts saved yet (Servers tab, Add...)'
        for s in away:
            if s['State'] == 'refused':
                text += f"\n{s['Name']}: {s['Why']}"
        self.state.configure(text=text, fg=T['Good'] if on else T['Muted'])
        self.app.enable(self.join, not self.app.joining and any(s['State'] in ('off', 'refused') and not s['Why'].startswith('not ') for s in away))
        if self.at is None and len([s for s in src if s['State'] == 'on']) == 1 and not self.app.joining and len(src) == 1:
            self.at = src[0]['Key']   # (the only board there is)
        self.menus()
        lb, states = self.devices, []
        top = lb.yview()[0]
        lb.delete(0, 'end')
        self.rows = []
        for s in src:
            up, b, twin = s['Up'], s['Board'], s['Twin']
            lb.insert('end', s['Name'] + shown_version(s['Version']) + (' (this computer)' if not s['Key'] else '' if up else f" ({s['Why'] if s['Why'].startswith('not ') else STATE[s['State']]})"))
            lb.itemconfigure('end', foreground=T['Gold'] if up else T['Muted'])
            states.append(gems.crowned(gems.ON if up else gems.UNKNOWN if s['State'] == 'connecting' or s['State'] == 'off' else gems.OFF, s['Boffo']))
            self.rows.append(('', twin) if twin and s['State'] != 'on' else (s['Key'], B.server_name(b.get('Host'))))
            for d in (b.get('Devices') or []) if up else []:
                if d['Name'] in s['Links']:   # (it has a line of its own, as a server)
                    continue
                lb.insert('end', device_line(d, b.get('You'), up, s['Version']))
                if not d['Now']:
                    lb.itemconfigure('end', foreground=T['Muted'])
                states.append(device_gem(d, up))
                self.rows.append((s['Key'], d['Name']))
        lb.yview_moveto(top)
        self.gems.set(states)
        self.show_messages(first)

    def show_messages(self, first):
        l = self.list
        every = [(B.exact(m), i, n, m, s) for i, s in enumerate(self.src) for n, m in enumerate(s['Board'].get('Messages') or [])]
        every = sorted(every, key=lambda x: x[:3])[-NEWEST:]
        top = l.index('@0,0')
        l.configure(state='normal')
        l.delete('1.0', 'end')
        self.lines = []   # (the line each message starts at, its board, the message)
        for _, _, _, m, s in every:
            self.lines.append((int(l.index('end-1c').split('.')[0]), s['Key'], m))
            l.insert('end', f"[{s['Name']}] ", 'board')
            who, body = threads.tags(self.app, l, s['Board'], directwin.other_end(m, self.me(s['Board']))) if m.get('To') else ('who', '')
            gems.names(self.app, l, B.headline(m, self.me(s['Board'])), who, s['Board'])
            l.insert('end', '   ' + B.clock(m['Time']) + '\n', 'when')
            l.insert('end', m['Text'] + '\n', body)
            if m.get('Log'):
                logshare.link(self.app, l, m, m['From'], l.winfo_toplevel(), lambda s=s, i=m['Id']: self.log_of(s['Key'], i))
            l.insert('end', '\n')
        for key, to, text in self.pending.values():
            s = self.source(key)
            l.insert('end', f"[{s['Name'] if s else key}] ", 'board')
            who, body = threads.tags(self.app, l, s['Board'] if s else {}, to) if to else ('who', '')
            gems.names(self.app, l, f"{B.arrow(self.me(s['Board']) if s and s['Board'] else 'You', to)}{B.DIRECT}" if to else 'You', who, s and s['Board'])
            l.insert('end', '   Sending...\n' if s and s['State'] == 'on' else '   Waiting for the connection...\n', 'when')
            l.insert('end', text + '\n\n', body)
        if not every and not self.pending:
            l.insert('end', 'No messages yet. The boards of all servers you are connected to are shown together here.', 'when')
        l.configure(state='disabled')
        self.follow.show(first or self.pending, top)

    # -------------------------------------------------------------- leaving a message
    def menus(self):
        at = self.source(self.at)
        if self.at is not None and not at:   # (hosting stopped, or the server was removed: never another board instead)
            self.at = None
            self.to.set(EVERYONE)
        self.board.set(at['Name'] if at else PICK)
        m = self.pick_board['menu']
        m.delete(0, 'end')
        for s in self.src:
            if s['State'] in ('on', 'lost', 'connecting'):
                m.add_command(label=s['Name'], command=lambda k=s['Key']: self.write_to(k))
        m = self.pick['menu']
        m.delete(0, 'end')
        for n in [EVERYONE] + self.can():
            m.add_command(label=n, command=lambda n=n: self.to.set(n), foreground=self.app.theme['Text'] if n == EVERYONE else threads.color(self.app, at['Board'], n))

    def can(self):
        """The devices a direct message can go to, on the board that is picked."""
        at = self.source(self.at)
        return B.others(at['Board']) if at and at['Board'].get('Direct') else []

    def write_to(self, key, to=''):
        self.at = key
        self.menus()
        self.to.set(to if to in self.can() else EVERYONE)
        at = self.source(self.at)
        self.app.enable(self.go, bool(at and at['State'] in ('on', 'connecting', 'lost')))
        self.box.focus_set()

    def pick_device(self, e):
        i = self.devices.nearest(e.y)
        if 0 <= i < len(self.rows):
            key, who = self.rows[i]
            head = i == 0 or self.rows[i - 1][0] != key   # a server's own line: its whole board
            self.write_to(key, '' if head else who)

    def answer(self, e):
        """A click on a message: what is written next goes to its board, and to the same device when it was a direct one."""
        l = self.list
        if l.tag_ranges('sel') or not self.lines:
            return
        i = bisect.bisect_right([x[0] for x in self.lines], int(l.index(f'@{e.x},{e.y}').split('.')[0])) - 1
        if i < 0:
            return
        _, key, m = self.lines[i]
        s = self.source(key)
        if not s:
            return
        other = '' if not m.get('To') else m['To'] if m['From'] == self.me(s['Board']) else m['From']
        self.write_to(key, other)
        if other and self.to.get() != other:   # (it was only between two: don't answer everybody by accident)
            self.to.set(other)

    def send(self):
        at = self.source(self.at)
        if not self.text.get().strip() or not at or str(self.go.cget('state')) == 'disabled':
            return
        text = self.text.ready(TITLE)
        if not text:
            return
        to = '' if self.to.get() == EVERYONE else self.to.get()
        if to and not at['Board'].get('Direct'):   # (it would show it to everybody)
            self.app.message('That server does not know direct messages. Update its ROM tools, or pick Everyone.', TITLE)
            return
        self.leave(self.at, text, to)
        self.text.set('')

    def log_of(self, key, rid):
        """The file of a log that came with a message, once it is here."""
        from . import remote as RM
        here = os.path.join(B.LOGS, rid + '.log')
        if not key:   # (a thread with a computer that hosts for this one: the log is where its message is)
            key = next((m.get('Src') for m in (self.source('') or {'Board': {}})['Board'].get('Messages') or [] if m['Id'] == rid), '')
        return here if not key or os.path.exists(here) else B.log_here(B.folder(RM.get_remote(key)), rid)

    def send_log(self):
        at = self.source(self.at)
        if not at or not at['Board'] or at['State'] != 'on':
            self.app.message('Pick a board you are connected to first, beside To:.', TITLE)
            return
        ask_log(self.app, self.list.winfo_toplevel(), at['Board'], self.to.get(), lambda text, to, log: self.leave(at['Key'], text, to, log))


def ask_log(app, parent, board, to, leave):
    """Send log...: only one device gets it unless Everyone is picked. leave(text, to, file) sends it."""
    if not board.get('Logs'):
        app.message('That server does not take logs yet. Update its ROM tools.', 'Send a log')
        return None
    names = B.others(board)
    me = board.get('You')
    here = [d['Name'] for d in board.get('Devices') or [] if d.get('Now') and d['Name'] in names]
    first = to if to in names else names[0] if me and names else (here or names or [EVERYONE])[0]

    def go(text, to, log):
        try:
            leave(text, '' if to == EVERYONE else to, log)
        except (SystemExit, OSError) as e:
            app.message(str(e), 'Send a log')
    return logshare.SendLog(app, parent, names + [EVERYONE], first, board.get('Host') or 'The server', go)


class BoardsWindow:
    """All boards in a window of its own: when this computer is not connected through a window already, and doesn't host."""
    def __init__(self, app):
        from .gui import Tooltip
        self.app, T = app, app.theme
        self.w = w = app.tk.Toplevel(app.root, bg=T['Surface'])
        w.title(TITLE)
        w.geometry(f'720x440+{app.root.winfo_rootx() + 60}+{max(0, app.root.winfo_rooty() + 60)}')
        w.minsize(600, 280)
        foot = app.tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=12, pady=(4, 10))
        app.button(foot, 'Disconnect all', 0, 0, 100, 28, command=self.close).pack(side='right', ipady=3, ipadx=8)
        self.all = AllBoards(app, w)
        app.button(foot, 'Send log...', 0, 0, 100, 28, command=lambda: self.all.send_log()).pack(side='right', ipady=3, ipadx=8, padx=(0, 8))
        self.direct_b = app.button(foot, 'Direct...', 0, 0, 90, 28, command=lambda: self.all.choose_direct(self.direct_b))
        self.direct_b.pack(side='right', ipady=3, ipadx=8, padx=(0, 8))
        Tooltip(self.direct_b, 'The direct messages between this computer and one other, in a window of their own. They stay on the board too.\nOr double-click a direct message.')
        self.all.frame.pack(fill='both', expand=True)
        w.protocol('WM_DELETE_WINDOW', self.close)
        self.tick()

    def alive(self):
        try:
            return bool(self.w.winfo_exists())
        except self.app.tk.TclError:
            return False

    def show_all(self):
        self.w.deiconify()
        self.w.lift()

    def tick(self):
        if self.alive():
            self.all.tick(self.w.focus_displayof() is not None)
            self.app.name_direct(self.direct_b)
            self.w.title(f'({self.all.unread}) {TITLE}' if self.all.unread else TITLE)
            self.w.after(500, self.tick)

    def close(self):
        if self.alive():
            self.w.destroy()
        self.app.boards_closed(True)
