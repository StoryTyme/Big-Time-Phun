"""The Vouch window (vouch.py): a code for a new computer, made here for the hosts that trust this one; and, on the new computer, the place to
type it. Door asks "Let it in?" when somebody knocks, also when the Vouch window is closed. Link (link.py): two hosts that are to pull from each other.
May: what a device may do at this host."""
import threading
import time

from . import gems, link as LK, marquee, remote as RM, vouch as V, winfit

WIDE, HIGH, EVERY = 600, 640, 10   # EVERY: seconds between two looks while a code is out


def address(h, p):
    return (f'[{h}]' if ':' in h else h) + ('' if int(p) == 2022 else f':{p}')


class Door:
    """Looks how it stands with the codes made here, as long as one of them is out, and rings when somebody is at the door."""
    def __init__(self, app):
        self.app, self.next, self.busy, self.rung, self.bell, self.changed = app, 0, False, set(), None, 0
        self.visitor = None   # this computer knocking elsewhere (Visitor)
        self.links_next = 0   # (when hosts that were off are tried again)
        RM.given, RM.in_window = app.internet, True   # (the same passwords, in memory only)
        app.root.after(5000, self.tick)

    def tick(self):
        try:
            if not self.busy and time.time() >= self.next and (any(not V.over(v) for v in V.mine()) or time.time() >= self.links_next and any(LK.waiting(x) for x in LK.mine())):
                self.look()
            self.ring()
        finally:
            self.app.root.after(1000, self.tick)

    def look(self):
        self.busy = True
        threading.Thread(target=self._look, daemon=True).start()

    def _look(self):
        try:
            for v in V.mine():
                if not V.over(v):
                    V.look(v)
            if time.time() >= self.links_next:
                self.links_next = time.time() + 60
                LK.work()
        except (Exception, SystemExit):
            pass   # (looked at again)
        self.next, self.busy = time.time() + EVERY, False
        self.changed += 1

    def ring(self, v=None):
        """The question, once for each that knocks; again when it is asked for (v)."""
        if self.bell and self.bell.w.winfo_exists():
            return
        for x in [v] if v else V.mine():
            k = V.knocker(x)
            if k and (v or (x['Id'], k['Key'], k['Two']) not in self.rung):
                self.rung.add((x['Id'], k['Key'], k['Two']))
                self.bell = Bell(self.app, x, k)
                return


class Bell:
    """Somebody is at the door."""
    def __init__(self, app, v, k):
        self.app, self.v = app, v
        tk, T = app.tk, app.theme
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.title('Somebody is at the door')
        w.resizable(False, False)
        room, wide, high = marquee.around(app, w, 540, 306, 'KNOCK KNOCK')
        w.geometry(f'{wide}x{high}+{max(0, app.panel.winfo_rootx() - 5)}+{max(0, app.panel.winfo_rooty() + 110)}')

        def lab(text, y, h, color='Muted', font=None):
            lb = tk.Label(room, text=text, font=font or app.look.voice(text, app.font), fg=T[color], bg=T['Surface'], justify='left', anchor='nw', wraplength=508)
            lb.place(x=16, y=y, width=508, height=h)
            return lb
        hosts = ', '.join(h['Title'] for h in v['Hosts'].values())
        lab(f"{k['Computer'] or 'A computer'} is at the door", 12, 22, 'Gold', app.head)
        lab(f"It used the code you made for {v['Name']}. If you let it in, it can log in from now on at: {hosts}.", 40, 52, 'Text')
        lab(f"From: {k['Ip']}, {'the network of that host' if k['Home'] else 'the internet'}\nIts key: {k['Fingerprint']}", 98, 38)
        self.said = lab('Two different computers used this code, so one of them is not yours. Say no, and make a new code.' if k['Two'] else
                        'The new computer shows the same key. If they differ, it is not yours: say no.', 142, 38, 'Danger' if k['Two'] else 'Muted')
        app.label(room, 'Name for it', 16, 195, 80)
        self.name = app.entry(room, v['Name'], 100, 194, 424)
        self.pull = app.check(room, 'Pull only: it can copy games from there, and send or delete nothing', 96, 224, False, 428)
        self.yes = app.button(room, 'Let them in', 232, 262, 100, 28, 'primary', command=lambda: self.answer('yes'))
        self.no = app.button(room, 'No', 338, 262, 90, 28, 'danger', command=lambda: self.answer('no'))
        app.button(room, 'Later', 434, 262, 90, 28, command=w.destroy)
        if k['Two']:
            app.enable(self.yes, False)
        w.lift()
        w.bell()

    def answer(self, what):
        name, pull, out = self.name.get(), self.pull.get(), {}
        for b in (self.yes, self.no):
            self.app.enable(b, False)
        self.said.configure(text='Telling the hosts...', fg=self.app.theme['Text'])

        def go():
            try:
                out['v'] = V.answer(self.v, what, name, pull)
            except (Exception, SystemExit) as e:
                out['why'] = str(e)
            out['done'] = True

        def wait():
            if not self.w.winfo_exists():
                return
            if not out.get('done'):
                self.w.after(100, wait)
                return
            self.app.door.changed += 1
            self.w.destroy()
            v = out.get('v')
            self.app.message(out['why'] if out.get('why') else 'That code ran out in the meantime.' if not v else
                             f"{v['Name']}: {V.stands(v)}." + (' It is told by itself as soon as it can be reached, while the code lasts and this window is open.' if 'still' in V.stands(v) else ''), 'Vouch')
        threading.Thread(target=go, daemon=True).start()
        wait()


class Visitor:
    """This computer knocks at a host, and waits for the answer: also when the Vouch window is closed."""
    def __init__(self, address, code):
        self.k, self.state, self.text, self.stop = V.Knock(address, code), 'knocking', f'Knocking at {address}...', False
        threading.Thread(target=self.go, daemon=True).start()

    def go(self):
        k = self.k
        try:
            why = k.go()
            if why:
                self.state, self.text = 'over', why
                return
            self.state, self.text = 'wait', f"Knocked. Now press Let them in on {k.by or 'the computer that made the code'}. This computer's key, to compare:\n{k.print}"
            while not self.stop:
                s = k.look()
                if s == 'in':
                    kept = [n for n, why in k.saved if not why]
                    self.text = f"Let in{' as ' + k.name if k.name else ''}. Now among your servers: {', '.join(kept) or 'nothing new'}." + ''.join(f' {n}: {why}.' for n, why in k.saved if why)
                elif s != 'wait':
                    self.text = k.why or 'You were turned down. Nothing was changed.'
                if s != 'wait':
                    self.state = s
                    return
                time.sleep(3)
            self.state, self.text = 'over', 'Stopped waiting. The same code goes on where you left.'
        except (Exception, SystemExit) as e:
            self.state, self.text = 'over', str(e)
        finally:
            k.end()


class Vouch:
    def __init__(self, app):
        self.app, self.busy, self.at, self.out = app, False, {}, {}
        tk, T = app.tk, app.theme
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.title('Vouch for a new computer')
        winfit.soon(w)
        w.transient(app.root)
        y = max(0, min(app.panel.winfo_rooty(), w.winfo_screenheight() - HIGH - 80))
        w.geometry(f'{WIDE}x{HIGH}+{max(0, app.panel.winfo_rootx() - 13)}+{y}')
        self.remotes = [r for r in RM.read_remotes() if r.get('ToolsHost')]
        self.why = {r['Name']: V.cannot(r) or None for r in self.remotes}   # None: being looked at; '': it may
        self.untick = {r['Name'] for r in self.remotes}

        app.label(w, 'Let a new computer in, from here', 16, 10, 568, bold=True)
        about = app.label(w, 'For a new computer of yours, at hosts that trust this one. Tick them, make a code, and type it on the new computer. When it knocks, you are asked '
                             'here whether to let it in. Nobody has to be at the hosts.', 16, 30, 568)
        about.configure(wraplength=568)
        about.place(height=36)
        self.list = app.listbox(w, 16, 72, 568, 104)
        self.ticks = gems.GemColumn(app, self.list, mark=gems.tick, high=13, click=self.toggle)
        self.list.bind('<ButtonRelease-1>', lambda e: self.list.size() and self.toggle(self.list.nearest(e.y)))
        self.list.bind('<space>', lambda e: self.list.curselection() and self.toggle(self.list.curselection()[0]))
        app.label(w, 'Name for it:', 16, 187, 78)
        self.name = app.entry(w, 'New computer', 96, 186, 204)
        b = app.button(w, 'Address for it...', 308, 184, 132, 26, command=self.address)
        app.tip(b, 'Where the new computer finds the host picked in the list, when that is another address than this computer uses:\nfor example the one from the internet, instead of 192.168...')
        self.go = app.button(w, 'Make a code', 446, 184, 138, 26, 'primary', command=self.make)
        self.code = tk.Entry(w, font=(app.font[0], app.look.size(20), 'bold'), fg=T['Gold'], bg=T['Surface'], readonlybackground=T['Surface'], relief='flat', bd=0, highlightthickness=0, state='readonly')
        self.code.place(x=16, y=220, width=284, height=38)
        self.how = app.label(w, '', 308, 219, 276)
        self.how.configure(wraplength=276)
        self.how.place(height=52)

        app.label(w, 'Your codes of the last day', 16, 280, 280, bold=True)
        self.open = app.listbox(w, 16, 300, 446, 84)
        self.answer = app.button(w, 'Answer...', 470, 300, 114, 24, command=self.ask)
        self.back = app.button(w, 'Take back', 470, 330, 114, 24, 'danger', command=self.cancel)
        app.tip(self.back, 'The code picked in the list works no more. A computer that was let in already stays:\nrevoke it on the host for that.')
        self.now = app.button(w, 'Look now', 470, 360, 114, 24, command=self.look)

        app.label(w, 'This is the new computer: I have a code', 16, 402, 568, bold=True)
        app.label(w, 'Address of the host:', 16, 427, 124)
        self.host = app.entry(w, '', 142, 426, 158)
        app.label(w, 'Code:', 312, 427, 40)
        self.typed = app.entry(w, '', 354, 426, 124)
        self.knock = app.button(w, 'Knock', 486, 424, 98, 26, 'primary', command=self.knocks)
        self.said = app.label(w, 'One host is enough: the others come along with the yes. It is asked for on the computer that made the code.', 16, 460, 568)
        self.said.configure(wraplength=568, anchor='nw')
        self.said.place(height=70)
        app.label(w, 'Two hosts that should pull from each other', 16, HIGH - 98, 420, bold=True)
        app.label(w, 'Both trust this computer already? Then link them from here, without a code.', 16, HIGH - 76, 430)
        b = app.button(w, 'Link two hosts...', 446, HIGH - 92, 138, 28, command=lambda: Link(app, w))
        app.tip(b, 'Each gets the other among its servers, and may copy from it. Nothing is copied by itself.')
        app.button(w, 'Close', 494, HIGH - 42, 90, 28, command=w.destroy)
        app.label(w, 'A code works once, within 24 hours. Who was let in stays, until you revoke it.', 16, HIGH - 39, 470)
        w.bind('<Escape>', lambda e: w.destroy())
        self.show()
        self.seen = None
        threading.Thread(target=self.ready, daemon=True).start()
        self.tick()

    # ---- the hosts
    def ready(self):
        todo = [r for r in self.remotes if self.why[r['Name']] is None]
        self.out['ready'] = V._each(todo, V.may)

    def tick(self):
        if not self.w.winfo_exists():
            return
        if 'ready' in self.out:
            found = self.out.pop('ready')
            self.why.update(found)
            good = [n for n, why in found.items() if not why]
            if len(good) == 1:
                self.untick -= set(good)
            self.show()
        door, v = self.app.door, self.app.door.visitor
        if self.seen != (door.changed, len(V.mine()), int(time.time() // 60)):
            self.seen = door.changed, len(V.mine()), int(time.time() // 60)
            self.show_codes()
        self.app.enable(self.now, not door.busy)
        waits = bool(v and v.state in ('knocking', 'wait'))
        self.app.enable(self.knock, True)
        self.knock.configure(text='Stop' if waits else 'Knock')
        if v:
            self.said.configure(text=v.text, fg=self.app.theme['Good' if v.state == 'in' else 'Text' if waits else 'Danger'])
        self.w.after(300, self.tick)

    def ticked(self):
        return [r for r in self.remotes if self.why[r['Name']] == '' and r['Name'] not in self.untick]

    def toggle(self, i):
        if 0 <= i < len(self.remotes) and self.why[self.remotes[i]['Name']] == '':
            self.untick ^= {self.remotes[i]['Name']}
            self.show()

    def where(self, r):
        return self.at.get(r['Name']) or (r['Host'], int(r.get('Port') or 22))

    def show(self):
        at, top = self.list.curselection(), self.list.yview()[0]
        self.list.delete(0, 'end')
        for r in self.remotes:
            why = self.why[r['Name']]
            self.list.insert('end', f"{RM.title(r)}   " + ('looking...' if why is None else why or f'at {address(*self.where(r))}'))
            if why != '':
                self.list.itemconfigure('end', foreground=self.app.theme['Muted'])
        if not self.remotes:
            self.list.insert('end', 'No hosts among your servers yet. Is this the new computer? See below.')
        if at:
            self.list.selection_set(at[0])
        self.list.yview_moveto(top)
        on = self.ticked()
        self.ticks.set([r in on for r in self.remotes])
        self.app.enable(self.go, bool(on) and not self.busy)

    def address(self):
        from . import askwin as messagebox, askwin as simpledialog
        sel = self.list.curselection()
        r = self.remotes[sel[0]] if sel and sel[0] < len(self.remotes) else (self.ticked() or [None])[0]
        if not r:
            messagebox.showinfo('Vouch', 'Pick a host in the list first.', parent=self.w)
            return
        t = simpledialog.askstring('Vouch', f'Where does the new computer find {RM.title(r)}?\nAn address, with :port when it is not 2022:', initialvalue=address(*self.where(r)), parent=self.w)
        if (t or '').strip():
            try:
                self.at[r['Name']] = V.split_address(t)
            except SystemExit as e:
                messagebox.showerror('Vouch', str(e), parent=self.w)
            self.show()

    # ---- making a code
    def make(self):
        from . import askwin as messagebox
        on = self.ticked()
        if self.busy or not on or self.app.remote_env(on) is None:   # (asks for the internet passwords)
            return
        self.busy, got, name = True, {}, self.name.get()
        self.set_code('')
        self.how.configure(text='Asking the hosts...')
        self.show()

        def go():
            try:
                got['it'] = V.make(on, name, dict(self.at))
            except (Exception, SystemExit) as e:
                got['it'] = None, None, {'': str(e)}

        def wait():
            if not self.w.winfo_exists():
                return
            if 'it' not in got:
                self.w.after(100, wait)
                return
            self.busy = False
            code, v, bad = got['it']
            self.show()
            self.how.configure(text='')
            if code:
                h = next(iter(v['Hosts'].values()))
                self.set_code(code)
                near = V.L.is_home(h['Host'])
                self.how.configure(text=f"On the new computer: Servers tab, Vouch... Type the address {address(h['Host'], h['Port'])} and this code." + (' (That address only works on its own network.)' if near else ''))
                self.app.door.changed += 1
                self.app.door.next = time.time() + 3
            if bad:
                titles = {r['Name']: RM.title(r) for r in on}
                messagebox.showwarning('Vouch', ('Not for these: ' if code else 'No code was made.\n') + '\n'.join(f"{titles.get(n, n)}: {why}" for n, why in bad.items()), parent=self.w)
        threading.Thread(target=go, daemon=True).start()
        wait()

    def set_code(self, text):
        self.code.configure(state='normal')
        self.code.delete(0, 'end')
        self.code.insert(0, text)
        self.code.configure(state='readonly')

    # ---- the codes that are out
    def show_codes(self):
        at = self.open.curselection()
        self.vs = V.mine()[::-1]
        self.open.delete(0, 'end')
        for v in self.vs:
            self.open.insert('end', f"{v['Name']}: {V.stands(v)}")
            if V.knocker(v):
                self.open.itemconfigure('end', foreground=self.app.theme['Gold'])
        if not self.vs:
            self.open.insert('end', 'None.')
        elif at and at[0] < len(self.vs):
            self.open.selection_set(at[0])

    def picked(self, what):
        from . import askwin as messagebox
        sel = self.open.curselection()
        fit = [v for v in self.vs if what(v)]
        v = self.vs[sel[0]] if sel and sel[0] < len(self.vs) else fit[0] if len(fit) == 1 else None
        if not v:
            messagebox.showinfo('Vouch', 'Pick a code in the list first.' if fit else 'There is none waiting now.', parent=self.w)
        return v

    def ask(self):
        from . import askwin as messagebox
        v = self.picked(V.knocker)
        if v and V.knocker(v):
            self.app.door.ring(v)
        elif v:
            messagebox.showinfo('Vouch', f"{v['Name']}: {V.stands(v)}.\n\nNobody is at the door for it.", parent=self.w)

    def cancel(self):
        v = self.picked(lambda v: not v['Answer'] and not V.over(v))
        if not v or v['Answer'] or V.over(v):
            return
        door = self.app.door

        def go():
            try:
                V.answer(v, 'cancel')
            except (Exception, SystemExit):
                pass   # (brought again at the next look)
            door.changed += 1
        self.set_code('')
        self.how.configure(text='')
        threading.Thread(target=go, daemon=True).start()

    def look(self):
        rs = {r['Name']: r for r in RM.read_remotes()}
        names = {n for v in V.mine() for n, h in v['Hosts'].items() if h['State'] in ('open', 'knock')}
        if self.app.door.busy or self.app.remote_env([rs[n] for n in names if n in rs]) is None:   # (asks for a password that isn't known any more)
            return
        self.app.door.look()

    # ---- the new computer
    def knocks(self):
        from . import askwin as messagebox
        d = self.app.door
        if d.visitor and d.visitor.state in ('knocking', 'wait'):
            d.visitor.stop = True
            return
        if not RM.rclone_exe():
            messagebox.showinfo('Vouch', 'rclone is needed first: press Get rclone on the Servers tab.', parent=self.w)
            return
        try:
            d.visitor = Visitor(self.host.get(), self.typed.get())
        except SystemExit as e:
            messagebox.showinfo('Vouch', str(e), parent=self.w)
            return
        self.typed.set('')


class May:
    """What one device may do at this host, besides copying from it: let others in, and link the host with another one."""
    def __init__(self, app, parent, d, done):
        from . import askwin as messagebox, host as H
        tk, T = app.tk, app.theme
        self.w = w = tk.Toplevel(parent, bg=T['Surface'])
        w.title('May vouch')
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'520x274+{parent.winfo_rootx() + 30}+{parent.winfo_rooty() + 200}')

        def lab(text, y, h, color='Muted', x=36, font=None):
            tk.Label(w, text=text, font=font or app.look.voice(text, app.font), fg=T[color], bg=T['Surface'], justify='left', anchor='nw', wraplength=504 - x).place(x=x, y=y, width=504 - x, height=h)
        lab(f"What may {d['Name']} do here?", 12, 22, 'Gold', 16, app.head)
        self.vouch = app.check(w, 'May vouch: let new devices in', 16, 44, bool(d.get('MayVouch')), 480)
        lab('It can let others in here from wherever it is, without anybody at this computer.', 66, 36)
        self.add = app.check(w, 'May add servers here: link this host with another one', 16, 110, bool(d.get('MayVouch') and d.get('MayAddServers')), 480)
        box = w.winfo_children()[-1]
        box.configure(disabledforeground=T['Muted'])
        lab('It can put another host on the list of servers of this computer, and let that one copy from here. Nothing is copied by itself, and servers you added are never changed.', 132, 52)
        lab('Whoever uses that computer can do this, so give it only to one you trust.', 194, 20, 'Text', 16)

        def follow(*_):
            if not self.vouch.get():
                self.add.set(False)
            box.configure(state='normal' if self.vouch.get() else 'disabled')
        self.vouch.trace_add('write', follow)
        follow()

        def save():
            try:
                if bool(self.vouch.get()) != bool(d.get('MayVouch')):   # (a running host follows by itself)
                    H.set_may_vouch(d['Name'], bool(self.vouch.get()))
                if self.vouch.get() and bool(self.add.get()) != bool(d.get('MayAddServers')):
                    H.set_may_add(d['Name'], bool(self.add.get()))
            except (SystemExit, OSError) as e:
                messagebox.showerror('May vouch', str(e), parent=w)
            w.destroy()
            done()
        self.save = app.button(w, 'Save', 316, 232, 90, 28, 'primary', command=save)
        app.button(w, 'Cancel', 412, 232, 92, 28, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())


class Link:
    """Two hosts that this computer may vouch at are made to know each other (link.py)."""
    def __init__(self, app, parent):
        tk, T = app.tk, app.theme
        self.app, self.busy, self.at, self.on, self.out, self.ls = app, False, {}, [], {}, []
        self.w = w = tk.Toplevel(parent, bg=T['Surface'])
        w.title('Link two hosts')
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'{WIDE}x452+{parent.winfo_rootx() + 16}+{max(0, parent.winfo_rooty() + 40)}')
        self.remotes = [r for r in RM.read_remotes() if r.get('ToolsHost')]
        self.why = {r['Name']: V.cannot(r) or None for r in self.remotes}   # None: being looked at; '': it may
        app.label(w, 'Two hosts that pull from each other', 16, 10, 568, bold=True)
        about = app.label(w, 'Tick two. Each gets the other among its servers and may copy from it, no more than that. Nothing is copied by itself. On each host, this computer '
                             'needs both ticks under May vouch...', 16, 32, 568)
        about.configure(wraplength=568)
        about.place(height=52)
        self.list = app.listbox(w, 16, 90, 568, 120)
        self.ticks = gems.GemColumn(app, self.list, mark=gems.tick, high=13, click=self.toggle)
        self.list.bind('<ButtonRelease-1>', lambda e: self.list.size() and self.toggle(self.list.nearest(e.y)))
        self.list.bind('<space>', lambda e: self.list.curselection() and self.toggle(self.list.curselection()[0]))
        b = app.button(w, 'Address for it...', 308, 218, 132, 28, command=self.address)
        app.tip(b, 'Where the other host finds the one picked in the list, when that is another address than this computer uses:\nfor example the one from the internet, instead of 192.168...')
        self.go = app.button(w, 'Link them', 446, 218, 138, 28, 'primary', command=self.make)
        self.said = app.label(w, '', 16, 222, 284)
        app.label(w, 'Linked from this computer', 16, 262, 400, bold=True)
        self.open = app.listbox(w, 16, 284, 446, 84)
        self.more = app.button(w, 'Look again', 470, 284, 114, 24, command=self.again)
        app.tip(self.more, 'Asks both hosts how it stands, and whether they reach each other.')
        self.back = app.button(w, 'Take back', 470, 314, 114, 24, 'danger', command=self.take_back)
        app.tip(self.back, 'Each goes off the list of servers of the other, and can not log in there any more.\nOnly what the link added goes. A host that is off follows when it is back.')
        self.full = app.label(w, '', 16, 374, 568)
        self.full.configure(wraplength=568, anchor='nw')
        self.full.place(height=36)
        app.button(w, 'Close', 494, 412, 90, 28, command=w.destroy)
        self.open.bind('<<ListboxSelect>>', lambda e: self.tell())
        w.bind('<Escape>', lambda e: w.destroy())
        self.show()
        self.show_links()
        self.seen = app.door.changed
        threading.Thread(target=self.ready, daemon=True).start()
        self.tick()

    def ready(self):
        self.out['ready'] = V._each([r for r in self.remotes if self.why[r['Name']] is None], LK.may)

    def tick(self):
        if not self.w.winfo_exists():
            return
        if 'ready' in self.out:
            self.why.update(self.out.pop('ready'))
            good = [r['Name'] for r in self.remotes if self.why[r['Name']] == '']
            if len(good) == 2:
                self.on = good
            self.show()
        if 'it' in self.out:
            self.busy = False
            self.finished(self.out.pop('it'))
        if self.seen != self.app.door.changed:
            self.seen = self.app.door.changed
            self.show_links()
        self.w.after(200, self.tick)

    def where(self, r):
        return self.at.get(r['Name']) or (r['Host'], int(r.get('Port') or 22))

    def toggle(self, i):
        """Two at most: a third takes the place of the first."""
        if 0 <= i < len(self.remotes) and self.why[self.remotes[i]['Name']] == '' and not self.busy:
            n = self.remotes[i]['Name']
            self.on = [x for x in self.on if x != n] if n in self.on else (self.on + [n])[-2:]
            self.show()

    def show(self):
        at, top = self.list.curselection(), self.list.yview()[0]
        self.list.delete(0, 'end')
        for r in self.remotes:
            why = self.why[r['Name']]
            self.list.insert('end', f"{RM.title(r)}   " + ('looking...' if why is None else why or f'at {address(*self.where(r))}'))
            if why != '':
                self.list.itemconfigure('end', foreground=self.app.theme['Muted'])
        if not self.remotes:
            self.list.insert('end', 'No hosts among your servers yet.')
        if at:
            self.list.selection_set(at[0])
        self.list.yview_moveto(top)
        self.ticks.set([r['Name'] in self.on for r in self.remotes])
        for b, ok in ((self.go, len(self.on) == 2), (self.more, bool(self.ls)), (self.back, bool(self.ls))):
            self.app.enable(b, ok and not self.busy)
        self.said.configure(text='Asking the hosts...' if self.busy else '')

    def show_links(self):
        at = self.open.curselection()
        self.ls = LK.mine()
        self.open.delete(0, 'end')
        for x in self.ls:
            self.open.insert('end', f'{LK.title(x)}: {LK.stands(x)}')
        if not self.ls:
            self.open.insert('end', 'None yet.')
        elif at and at[0] < len(self.ls):
            self.open.selection_set(at[0])
        self.tell()
        self.show()

    def tell(self):
        """The line that is picked in full: it can be longer than the list is wide."""
        sel = self.open.curselection()
        self.full.configure(text=LK.stands(self.ls[sel[0]]).capitalize() + '.' if sel and sel[0] < len(self.ls) else '')

    def picked(self):
        from . import askwin as messagebox
        sel = self.open.curselection()
        x = self.ls[sel[0]] if sel and sel[0] < len(self.ls) else self.ls[0] if len(self.ls) == 1 else None
        if not x:
            messagebox.showinfo('Link', 'Pick a link in the list first.', parent=self.w)
        return x

    def address(self):
        from . import askwin as messagebox, askwin as simpledialog
        sel = self.list.curselection()
        r = self.remotes[sel[0]] if sel and sel[0] < len(self.remotes) else None
        if not r:
            messagebox.showinfo('Link', 'Pick a host in the list first.', parent=self.w)
            return
        t = simpledialog.askstring('Link', f'Where does the other host find {RM.title(r)}?\nAn address, with :port when it is not 2022:', initialvalue=address(*self.where(r)), parent=self.w)
        if (t or '').strip():
            try:
                self.at[r['Name']] = V.split_address(t)
            except SystemExit as e:
                messagebox.showerror('Link', str(e), parent=self.w)
            self.show()

    def work(self, names, act):
        """act() in the background, once the internet passwords are there that it needs."""
        rs = {r['Name']: r for r in RM.read_remotes()}
        if self.busy or self.app.remote_env([rs[n] for n in names if n in rs]) is None:
            return
        self.busy = True
        self.show()

        def go():
            try:
                self.out['it'] = act()
            except (Exception, SystemExit) as e:
                self.out['it'] = None, {'': str(e)}
        threading.Thread(target=go, daemon=True).start()

    def finished(self, it):
        from . import askwin as messagebox
        x, bad = it
        self.app.door.changed += 1
        self.show_links()
        titles = {r['Name']: RM.title(r) for r in self.remotes}
        if bad:
            messagebox.showwarning('Link', 'Nothing was linked.\n' + '\n'.join(f'{titles.get(n, n)}: {why}' if n else why for n, why in bad.items()), parent=self.w)
        elif x:
            messagebox.showinfo('Link', f'{LK.title(x)}: {LK.stands(x)}.', parent=self.w)

    def make(self):
        two = [next(r for r in self.remotes if r['Name'] == n) for n in self.on]
        self.work(self.on, lambda: LK.make(*two, dict(self.at)))

    def again(self):
        x = self.picked()
        if x:
            self.work(list(x['Sides']), lambda: (LK.look(x, True), {}))

    def take_back(self):
        from . import askwin as messagebox
        x = self.picked()
        if x and messagebox.askyesno('Link', f'Take the link between {LK.title(x)} back? They can not copy from each other any more.', parent=self.w):
            self.work(list(x['Sides']), lambda: (LK.take_back(x), {}))
