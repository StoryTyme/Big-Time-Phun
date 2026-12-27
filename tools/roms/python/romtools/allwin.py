"""Push to all... and Pull from all...: which servers, then one after the other, or a pull split between them (everywhere.py)."""

import threading

from . import everywhere, gems, genrewin, remote as RM

TEXT = {'push': ('Push to all', 'Sends each ticked server the games it doesn\'t have yet, one server after the other. Nothing there is overwritten or deleted, '
                 'and each host decides what it takes: one that is pull only for this computer is skipped.', 'Push now', 'Only show what would be sent'),
        'pull': ('Pull from all', 'Fetches the games your collection is missing, for the systems ticked on the Collection tab and as your own rules and regions want them, from each ticked server in turn. '
                 'A game that came from the first one is not fetched again from the next.', 'Pull now', 'Only show what would be fetched')}


class AllServers:
    def __init__(self, app, action):
        self.app, self.action = app, action
        self.title, about, go, plan = TEXT[action]
        self.remotes, self.found = RM.read_remotes(), None
        app.all_untick = getattr(app, 'all_untick', set())   # (kept while the program is open)
        tk, T = app.tk, app.theme
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.title(self.title)
        w.transient(app.root)
        w.geometry(f"520x{(415 if len(self.remotes) > 1 else 391) if action == 'pull' else 356}+{app.panel.winfo_rootx() + 20}+{app.panel.winfo_rooty() + 90}")
        w.minsize(470, 260)
        tk.Label(w, text=about, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left', wraplength=490).pack(fill='x', padx=14, pady=(12, 8))
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=14, pady=(8, 12))
        self.go = app.button(foot, go, 0, 0, 90, 28, 'primary', command=lambda: self.start(False))
        self.plan = app.button(foot, plan, 0, 0, 90, 28, command=lambda: self.start(True))
        cancel = app.button(foot, 'Cancel', 0, 0, 90, 28, command=w.destroy)
        for b, side in ((self.go, 'left'), (self.plan, 'left'), (cancel, 'right')):
            b.pack(side=side, padx=(0, 8) if side == 'left' else 0, ipadx=10, ipady=3)
        if action == 'pull':
            self.genres = genrewin.GenreLine(app, w, w)
            self.split = genrewin.split_box(app, w)
            if self.split:
                self.split.f.pack(side='bottom', anchor='w', padx=10, pady=(6, 0))
            self.genres.f.pack(side='bottom', fill='x', padx=14, pady=(8, 0))
        self.every = tk.BooleanVar(value=False)
        self.every_box = tk.Checkbutton(w, text='Try all servers', variable=self.every, font=app.font, anchor='w', fg=T['Text'], bg=T['Surface'], activebackground=T['Surface'],
                                        activeforeground=T['Text'], disabledforeground=T['Muted'], selectcolor=T['Input'], bd=0, highlightthickness=0, command=self.all_or_none)
        self.every_box.pack(anchor='w', padx=10, pady=(0, 4))
        mid = tk.Frame(w, bg=T['Surface'])
        mid.pack(fill='both', expand=True, padx=14)
        self.list = tk.Listbox(mid, font=app.font, bg=T['Input'], fg=T['Text'], selectbackground=T['Border'], relief='flat', highlightthickness=1,
                               highlightbackground=T['Border'], activestyle='none')
        sb = app.ttk.Scrollbar(mid)
        sb.pack(side='right', fill='y')
        self.list.pack(side='left', fill='both', expand=True)
        self.ticks = gems.GemColumn(app, self.list, mark=gems.tick, high=13, click=self.toggle)
        self.ticks.scrolled = sb.set
        sb.configure(command=self.list.yview)
        self.list.bind('<ButtonRelease-1>', lambda e: self.list.size() and self.toggle(self.list.nearest(e.y)))
        self.list.bind('<space>', lambda e: self.list.curselection() and self.toggle(self.list.curselection()[0]))
        w.bind('<Escape>', lambda e: w.destroy())
        self.show()
        threading.Thread(target=self.look, daemon=True).start()
        self.wait()
        w.grab_set()

    def look(self):
        found = everywhere.look(self.remotes)
        self.why = {r['Name']: everywhere.not_ready(r, found[r['Name']][1]) or ('' if found[r['Name']][0] else 'does not answer: off, or out of reach') for r in self.remotes}
        self.found = found

    def wait(self):
        if self.w.winfo_exists():
            if self.found is None:
                self.w.after(100, self.wait)
            else:
                self.show()

    def ready(self, r):
        return self.found is not None and not self.why[r['Name']]

    def ticked(self):
        return [r for r in self.remotes if self.ready(r) and r['Name'] not in self.app.all_untick]

    def toggle(self, i):
        r = self.remotes[i]
        if self.ready(r):
            self.app.all_untick ^= {r['Name']}
            self.show()

    def all_or_none(self):
        """Try all servers: ticks every one that is ready, or none."""
        names = {r['Name'] for r in self.remotes if self.ready(r)}
        self.app.all_untick = self.app.all_untick - names if self.every.get() else self.app.all_untick | names
        self.show()

    def show(self):
        top = self.list.yview()[0]
        self.list.delete(0, 'end')
        for r in self.remotes:
            self.list.insert('end', f"{RM.title(r)}{RM.shown_version(RM.version_of(r))}   " + ('looking...' if self.found is None else self.why[r['Name']] or
                                                           ('ready' + (f", only {', '.join(r['Systems'])}" if r.get('Systems') else ''))))
            if not self.ready(r):
                self.list.itemconfigure('end', foreground=self.app.theme['Muted'])
        self.list.yview_moveto(top)
        on = self.ticked()
        self.ticks.set([r in on for r in self.remotes])
        able = [r for r in self.remotes if self.ready(r)]
        self.every.set(bool(able) and len(on) == len(able))
        self.every_box.configure(state='normal' if able else 'disabled')
        for b in (self.go, self.plan):
            self.app.enable(b, bool(on))

    def start(self, plan):
        on = self.ticked()
        if not on:
            return
        some = self.app.pull_systems() if self.action == 'pull' else []
        if some is None:
            return
        env = self.app.remote_env(on, {n for n, x in self.found.items() if x[1]})
        if env is None or self.app.busy:
            return
        args = ['remote', self.action, '--all']
        for r in self.remotes:
            if self.ready(r) and r not in on:   # (the others are looked at again, and the summary says why they are skipped)
                args += ['--except', r['Name']]
        args += self.app.target_arg()
        if self.action == 'pull':
            env = dict(genrewin.split_env(self.app), **env)
            args += ['--only', ','.join(some)] + self.app.rule_args(True) + genrewin.args(self.app) + genrewin.split_args(self.app) + ([] if self.app.step_art.get() else ['--no-art'])
        self.w.destroy()
        self.app.start(args + (['--plan'] if plan else []), ('Plan: ' if plan else '') + self.title, env)
