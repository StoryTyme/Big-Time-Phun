"""Sending the log of a run to one of your own devices, over the message board (board.py): "Send log..." in the connection window,
remote message NAME --log, host message --log.

Only logs of these tools travel this way: a text file, at most MAX_LOG of it (its end, where an error is). It leaves inside the message,
packed; the host unpacks it, keeps the newest KEEP_LOGS, and puts each only in the folders of the devices that may see its message. The
folder of your user profile is written as ~ in it, so it doesn't show your user name."""

import base64
import os
import re
import time
import zlib

from . import common as C

MAX_LOG, KEEP_LOGS = 500_000, 30
PACKED = 900_000   # bytes of a message with a log in it


def _chat(path):
    """Whether it is the log of a connection or a message, not of something that was done."""
    with open(path, 'rb') as f:
        return bool(re.search(rb'romtools (remote|host) (.* )?(connect|message)\b', f.readline(400)))


def newest():
    """The logs of runs on this computer, newest first."""
    from . import runlog
    try:
        fs = [os.path.join(runlog.LOG_DIR, f) for f in os.listdir(runlog.LOG_DIR) if f.lower().endswith('.log')]
        fs = sorted((f for f in fs if os.path.getsize(f)), key=os.path.getmtime, reverse=True)
        return [f for f in fs if not _chat(f)]
    except OSError:
        return []


def find(what):
    """The log meant on the command line: a file, or the newest ('last')."""
    if what == 'last':
        logs = newest()
        if not logs:
            raise SystemExit('There is no log yet: they are saved from the next run on.')
        return logs[0]
    if not what.lower().endswith('.log') or not os.path.isfile(what):
        raise SystemExit(f'{what} is not a log (.log) of a run.')
    return what


def pack(path):
    """A log as it travels: {Name, Data}."""
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        f.seek(max(0, size - MAX_LOG + 200))
        text = f.read().decode('utf-8', 'replace')
    if size > MAX_LOG - 200:
        text = f'(Only the end of this log: the first {(size - MAX_LOG + 200) / 1000:.0f} KB are left out.)\n' + text.partition('\n')[2]
    home = os.path.expanduser('~')
    if len(home) > 3:
        for h in {home, home.replace('\\', '/'), home.replace('\\', '\\\\')}:
            text = re.sub(re.escape(h) + r'(?=[\\/\s"\':;,]|$)', '~', text, flags=re.I if C.IS_WINDOWS else 0)
    return {'Name': os.path.basename(path), 'Data': base64.b64encode(zlib.compress(text.encode('utf-8'), 9)).decode('ascii')}


def safe(name):
    """A log's name, from another computer, as a file name of our own."""
    n = re.sub(r'[^\w .()-]', '_', str(name or ''))[-80:].strip(' .')
    return n if n.lower().endswith('.log') else (n or 'run') + '.log'


def take(rid, log, folder):
    """On the host: unpacks the log of a message into folder. {Name, Size}, or None when it is no log."""
    try:
        d = zlib.decompressobj()
        data = d.decompress(base64.b64decode(log['Data'], validate=True), MAX_LOG * 4)
        if d.unconsumed_tail or not data:
            return None
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200e\u200f\u202a-\u202e\u2066-\u2069]', ' ', data.decode('utf-8', 'replace'))
        C.mkdir(folder)
        with open(os.path.join(folder, rid + '.log'), 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        return {'Name': safe(log.get('Name')), 'Size': len(text.encode('utf-8'))}
    except (KeyError, TypeError, ValueError, zlib.error, OSError):
        return None


def prune(messages, folder):
    """Keeps the newest KEEP_LOGS logs; the messages of older ones say that theirs is gone."""
    have = [m for m in messages if m.get('Log') and not m['Log'].get('Gone')]
    for m in have[:-KEEP_LOGS]:
        m['Log'] = dict(m['Log'], Gone=True)
    keep = {m['Id'] + '.log' for m in have[-KEEP_LOGS:]}
    for f in os.listdir(folder) if os.path.isdir(folder) else []:
        if f not in keep:
            try:
                os.remove(os.path.join(folder, f))
            except OSError:
                pass


def size(n):
    return f'{max(1, round(n / 1000))} KB'


# ------------------------------------------------------------------ the window
class SendLog:
    """Which log, to whom, and a few words with it."""
    def __init__(self, app, parent, names, to, server, go):
        """names: whom it can go to; to: who is picked; go(text, to, path) sends it."""
        tk, T = app.tk, app.theme
        self.app, self.go, self.logs = app, go, newest()
        self.w = w = tk.Toplevel(parent, bg=T['Surface'])
        w.title('Send a log')
        w.transient(parent)
        w.geometry(f'520x400+{parent.winfo_rootx() + 40}+{parent.winfo_rooty() + 20}')
        w.minsize(460, 320)
        tk.Label(w, text='Pick a run, newest first. The device gets its log, and opens it from the message.', font=app.font, fg=T['Text'], bg=T['Surface'], anchor='w').pack(fill='x', padx=14, pady=(12, 6))
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=14, pady=(8, 12))
        self.ok = app.button(foot, 'Send', 0, 0, 90, 28, 'primary', command=self.send)
        self.ok.pack(side='left', ipadx=16, ipady=3)
        app.button(foot, 'Cancel', 0, 0, 90, 28, command=self.close).pack(side='right', ipadx=10, ipady=3)
        note = tk.Label(w, text=f"A log shows the names of your folders and games. Your user name is taken out, and passwords and keys are never in it. {server} "
                                f"keeps the newest {KEEP_LOGS} logs.", font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left', wraplength=490)
        note.pack(side='bottom', fill='x', padx=14)
        line = tk.Frame(w, bg=T['Surface'])
        line.pack(side='bottom', fill='x', padx=14, pady=8)
        tk.Label(line, text='To:', font=app.font, fg=T['Text'], bg=T['Surface']).pack(side='left')
        self.to = tk.StringVar(value=to if to in names else names[0])
        pick = tk.OptionMenu(line, self.to, *names)
        pick.configure(font=app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], relief='flat', highlightthickness=0, bd=0, anchor='w', width=18)
        pick['menu'].configure(bg=T['Input'], fg=T['Text'])
        pick.pack(side='left', padx=(4, 8), ipady=1)
        self.words = tk.StringVar(value='Here is a log.')
        tk.Entry(line, textvariable=self.words, font=app.font, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat', highlightthickness=1,
                 highlightbackground=T['Border'], highlightcolor=T['Gold']).pack(side='left', fill='x', expand=True, ipady=4)
        mid = tk.Frame(w, bg=T['Surface'])
        mid.pack(fill='both', expand=True, padx=14)
        sb = app.ttk.Scrollbar(mid)
        sb.pack(side='right', fill='y')
        self.list = tk.Listbox(mid, font=app.font, bg=T['Input'], fg=T['Text'], selectbackground=T['Border'], relief='flat', highlightthickness=1,
                               highlightbackground=T['Border'], activestyle='none', exportselection=False, yscrollcommand=sb.set)
        self.list.pack(side='left', fill='both', expand=True)
        sb.configure(command=self.list.yview)
        for f in self.logs:
            self.list.insert('end', f' {os.path.basename(f)[:-4]}   ({size(os.path.getsize(f))})')
        if self.logs:
            self.list.selection_set(0)
        else:
            self.list.insert('end', ' No logs yet: they are saved from the next run on.')
        app.enable(self.ok, bool(self.logs))
        self.list.bind('<Double-Button-1>', lambda e: self.send())
        w.bind('<Escape>', lambda e: self.close())
        w.grab_set()

    def send(self):
        i = self.list.curselection()
        if not self.logs or not i:
            return
        self.close()
        self.go(self.words.get().strip() or 'Here is a log.', self.to.get(), self.logs[i[0]])

    def close(self):
        self.w.destroy()


class LogView:
    """A log somebody sent, to read, copy or save. fetch() gives its file once it is here, or raises SystemExit with the reason."""
    def __init__(self, app, parent, name, who, fetch):
        tk, T = app.tk, app.theme
        self.app, self.name, self.fetch, self.text = app, safe(name), fetch, ''
        self.w = w = tk.Toplevel(parent, bg=T['Surface'])
        w.title(f'{self.name} (from {who})')
        w.geometry(f'760x480+{parent.winfo_rootx() + 30}+{parent.winfo_rooty() + 30}')
        w.minsize(460, 260)
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=12, pady=(6, 10))
        self.save, self.copy = app.button(foot, 'Save as...', 0, 0, command=self.on_save), app.button(foot, 'Copy all', 0, 0, command=self.on_copy)
        for b in (self.save, self.copy):
            b.pack(side='left', padx=(0, 8), ipadx=10, ipady=3)
            app.enable(b, False)
        self.said = tk.Label(foot, text='', font=app.font, fg=T['Good'], bg=T['Surface'], anchor='w')
        self.said.pack(side='left', fill='x', expand=True)
        app.look.talks(self.said)
        app.button(foot, 'Close', 0, 0, command=w.destroy).pack(side='right', ipadx=12, ipady=3)
        mid = tk.Frame(w, bg=T['Surface'])
        mid.pack(fill='both', expand=True, padx=12, pady=(12, 0))
        sb = app.ttk.Scrollbar(mid)
        sb.pack(side='right', fill='y')
        self.list = tk.Text(mid, font=app.mono, wrap='word', bg=T['Log'], fg=T['LogText'], relief='flat', highlightthickness=1,
                            highlightbackground=T['Border'], padx=6, pady=4, yscrollcommand=sb.set)
        self.list.pack(fill='both', expand=True)
        sb.configure(command=self.list.yview)
        self.list.insert('end', 'Fetching it...')
        self.list.configure(state='disabled')
        w.bind('<Escape>', lambda e: w.destroy())
        self.ends = time.time() + 60
        self.look()

    def look(self):
        if not self.w.winfo_exists():
            return
        try:
            path = self.fetch()
            if not path:
                if time.time() > self.ends:
                    raise SystemExit('It did not arrive. Look whether you are still connected, and open it again.')
                self.w.after(300, self.look)
                return
            with open(path, encoding='utf-8', errors='replace') as f:
                self.text = f.read()
        except (SystemExit, OSError) as e:
            self.put(str(e))
            return
        self.put(self.text)
        self.list.see('end')
        for b in (self.save, self.copy):
            self.app.enable(b, True)

    def put(self, text):
        self.list.configure(state='normal')
        self.list.delete('1.0', 'end')
        self.list.insert('end', text)
        self.list.configure(state='disabled')

    def on_copy(self):
        self.w.clipboard_clear()
        self.w.clipboard_append(self.text)
        self.said.configure(text='It is on your clipboard.')

    def on_save(self):
        from . import pickwin as filedialog
        p = filedialog.asksaveasfilename(parent=self.w, title='Save the log', initialfile=self.name, defaultextension='.log', filetypes=[('Logs', '*.log'), ('All files', '*.*')])
        if p:
            try:
                with open(p, 'w', encoding='utf-8', newline='') as f:
                    f.write(self.text)
                self.said.configure(text='Saved.', fg=self.app.theme['Good'])
            except OSError as e:
                self.said.configure(text=f'Not saved: {e.strerror or e}', fg=self.app.theme['Danger'])


def link(app, l, m, who, parent, fetch):
    """The line under a message that opens its log."""
    log = m['Log']
    if log.get('Gone'):
        l.insert('end', f"{log['Name']} (not kept any more)\n", 'when')
        return
    tag = 'log-' + m['Id']
    l.tag_configure(tag, foreground=app.theme['Info'], underline=True)
    l.tag_bind(tag, '<Button-1>', lambda e: LogView(app, parent, log['Name'], who, fetch))
    l.tag_bind(tag, '<Enter>', lambda e: l.configure(cursor='hand2'))
    l.tag_bind(tag, '<Leave>', lambda e: l.configure(cursor='arrow'))
    l.insert('end', f"Open {log['Name']} ({size(log['Size'])})", tag)
    l.insert('end', '\n')
