"""Past runs...: the logs of the last runs, by what they did and when, and how they ended. Each can be read short (its summary and what
went wrong), as the window showed it, or whole. And the colours of a log's lines, which the Log tab uses too."""
import datetime
import os
import re
import shlex

from . import common as C
from . import rollup, runlog

TITLE = 'Past runs'
WIDE, HIGH = 820, 640
VIEWS = ('Summary', 'Log', 'Everything')
STAMP = re.compile(r'^(\d{4}-\d\d-\d\d) (\d\d)(\d\d)(\d\d) (.+)\.log$')
END = re.compile(r'^===== [\d-]+ [\d:]+  exit code (-?\d+) \(took (\d+):(\d\d):(\d\d)\)')
START = re.compile(r'^===== [\d-]+ [\d:]+  (romtools .*)$')
COUNT = re.compile(r'^\s*([A-Z][a-z]+(?:ing|ed)) [\d.,]+ of [\d.,]+\b')
MOVED = re.compile(r'^\s*(?:Transferred:\s*)?[\d.]+ ?[KMGT]?i?B? / [\d.]+ ?[KMGT]?i?B?, \d+%')
FRIDGE = re.compile('^(  (?:[\u2554\u2551\u255f\u255a][^ ]?.{10,11}?[\u2557\u2551\u2562\u255d]))(.*)$')
TROUBLE = re.compile(r"^\s*(WARNING|ERROR|Traceback)\b|can't be opened:|^\s*\S.*\bfailed: ")


# ------------------------------------------------------------------ lines
def counting(line):
    """What a line counts ('Packing'), or '': of such lines only the latest one matters."""
    m = COUNT.match(line)
    what = m.group(1) if m else 'moved' if MOVED.match(line) else ''
    return 'Sending' if what == 'Preparing' else what   # (an export over Wi-Fi does these in turns: one line for both)


def latest(lines):
    """Without the counts that another one of the same follows."""
    out = []
    for x in lines:
        if out and counting(x) and counting(x) == counting(out[-1]):
            out[-1] = x
        else:
            out.append(x)
    return out


def kind(line):
    """Which colour a line has."""
    if line.startswith(('\u2605', '* |', '* +', '*  *')):
        return 'box'
    if re.match(r'\s*(ERROR|Traceback)\b', line):
        return 'bad'
    if re.match(r'\s*WARNING\b', line) or "can't be opened:" in line:
        return 'warn'
    if line.startswith('##### '):
        return 'step'
    if C.boxed(line) is not None:
        return 'system'
    if line.startswith('===== ') or counting(line):
        return 'quiet'
    if re.match(r'^\s*(Added [1-9]|Swapped in|Better version|[\d,]+  (added|swapped in))', line):
        return 'good'
    return ''


def colors(app, text):
    T = app.theme
    for name, c in (('box', T['Gold']), ('bad', T['Danger']), ('warn', T['Gold']), ('step', T['Blue']), ('system', T['Info']), ('quiet', T['Muted']), ('good', T['Good'])):
        text.tag_configure(name, foreground=c)
    text.tag_raise('sel')


def cells(line):
    """The pieces of a line of a table (export_roms.table) with the colour of each, or None for any other line: the frame is blue, the headings
    and the total gold, and of a system that gets something new its name and how much are green."""
    if re.match('[\u250c\u251c\u2514]\u2500.*[\u2510\u2524\u2518]$', line):
        return [(line, 'system')]
    m = FRIDGE.match(line)
    if m:   # (the fridge of cold storage: its snow is white, the first line beside it gold)
        out = [(x, '' if x == '*' else 'system') for x in re.split(r'(\*)', m.group(1)) if x]
        return out + [(m.group(2), 'box' if 'COLD STORAGE' in m.group(2) else 'quiet')]
    if line.startswith('\u2502 ') and line.endswith(' \u2502') and line.count('\u2502') == 6:   # (what cold storage packed)
        out, parts = [('\u2502', 'system')], line[1:-1].split('\u2502')
        for i, x in enumerate(parts):
            out += [(x, 'box' if parts[0].strip() in ('System', 'Archive', 'TOTAL') else 'quiet' if x.strip() == '-' else 'good' if i == 4 else 'bad' if x.strip() == 'not packed' else ''), ('\u2502', 'system')]
        return out
    if not (line.startswith('\u2502 ') and line.endswith(' \u2502') and line.count('\u2502') == 8):
        return None
    parts = line[1:-1].split('\u2502')
    whole = parts[0].strip() in ('System', 'TOTAL')
    new, out = any(x.strip() != '-' for x in (parts[2], parts[4])), [('\u2502', 'system')]
    for i, x in enumerate(parts):
        out += [(x, 'box' if whole else 'quiet' if x.strip() == '-' else 'good' if new and i in (0, 2, 4) else ''), ('\u2502', 'system')]
    return out


def put(text, lines):
    """Adds lines at the end of a (writable) text, in their colours."""
    for x in lines:
        for piece, colour in cells(x) or [(x, kind(x))]:
            text.insert('end', piece, colour)
        text.insert('end', '\n')


def add(text, lines):
    """New lines of a run: a count takes the place of the one before it."""
    lines = latest(lines)
    last = text.get('end-2l linestart', 'end-2l lineend')   # (the text ends with an empty line)
    if lines and counting(lines[0]) and counting(lines[0]) == counting(last):
        text.delete('end-2l linestart', 'end-1l linestart')
    put(text, lines)


# ------------------------------------------------------------------ the runs
def name_of(command):
    """(what a run did, in words; whether it was only a small check)"""
    try:
        a = shlex.split(command, posix=False)[1:]
    except ValueError:
        a = command.split()[1:]
    a = [x.strip('"') for x in a]
    c, more = (a[0] if a else ''), a[1:]
    who = lambda: next((x for x in more[1:] if not x.startswith('--')), '')
    plan = '--plan' in more
    if c == 'update':
        return ('Add games from a device' if '--from-device' in more else 'Add games I got' if '--add-acquired' in more else 'Preview' if plan else 'Make it Boffo!'), False
    if c == 'find-missing':
        return ('Look at the games I got', True) if '--list-acquired' in more else ('Missing lists', False)
    if c == 'cold-storage':
        return ('Look at what can be packed', True) if plan else ('Make an archive Boffo', False) if '--make-boffo' in more else ('Cold storage', False)
    if c == 'remote':
        act = more[0] if more else ''
        words = {'push': 'Push to', 'pull': 'Pull from', 'test': 'Test', 'connect': 'Connected to', 'pair': 'Pair with', 'missing': 'Missing on', 'games': 'Games on'}
        return (('Preview: ' if plan else '') + f'{words[act]} {who() or "all servers"}', act in ('missing', 'games')) if act in words else (f'Servers: {act}', True)
    if c == 'host':
        return ('Hosting', False) if more[:1] == ['start'] else ('Hosting: ' + ' '.join(more[:1]), True)
    words = {'export': 'Copy to a device', 'add-hacks': 'ROM hacks', 'top-games': 'Top games', 'wipe': 'Wipe collection', 'remove-collection': 'Wipe collection', 'rewind': 'Rewind', 'take-in': 'Games from a device',
             'cover-art': 'Cover art', 'clean-roms': 'Cartridge games', 'clean-discs': 'Disc games', 'clean-arcade': 'Arcade games', 'import-links': 'Import links', 'free-homebrew': 'Free homebrew',
             'sort-sources': 'Sort games', 'fast-zip': 'Faster zipping'}
    return (('Preview: ' if plan else '') + words.get(c, c or 'A run'), c not in words)


def when(stamp, now=None):
    """'today 17:40', 'yesterday 9:05', or the date."""
    days = ((now or datetime.datetime.now()).date() - stamp.date()).days
    day = 'today' if days == 0 else 'yesterday' if days == 1 else stamp.strftime('%b ') + f'{stamp.day}' + ('' if days < 300 else f', {stamp.year}')
    return f"{day} {stamp.strftime('%I').lstrip('0')}:{stamp:%M} {'am' if stamp.hour < 12 else 'pm'}"


def took(h, m, s):
    h, m, s = int(h), int(m), int(s)
    return f'{h} h {m} min' if h else f'{m} min {s} s' if m else f'{s} s'


def box_of(lines):
    """The lines of its summary box."""
    at = next((i for i in range(len(lines) - 1, -1, -1) if any(t in lines[i] for t in rollup.TITLES)), None)
    if at is None:
        return []
    top = at - 2
    end = next((i for i in range(at + 1, len(lines)) if not lines[i].startswith(lines[at][:1])), len(lines))
    return lines[max(0, top):end]


def runs(folder=None, live=''):
    """[{Path, Name, Small, When, State, Code, Head}] of the logs there are, newest first. live: the log that is being written now."""
    folder, out = folder or runlog.LOG_DIR, []
    for n in sorted(os.listdir(folder), reverse=True) if os.path.isdir(folder) else []:
        m = STAMP.match(n)
        if not m:
            continue
        p = os.path.join(folder, n)
        try:
            with open(p, 'rb') as f:
                start = f.readline(20000).decode('utf-8', 'replace').strip()
                f.seek(max(0, os.path.getsize(p) - 24000))
                tail = f.read().decode('utf-8', 'replace').splitlines()
        except OSError:
            continue
        s = START.match(start)
        name, small = name_of(s.group(1) if s else f'romtools {m.group(5)}')
        e = END.match(tail[-1]) if tail else None
        running = not e and live and C.same_path(p, live)
        head = next((x.strip('\u2605\u2551 *|') for x in box_of(tail)[4:5]), '')
        out.append({'Path': p, 'Name': name, 'Small': small, 'When': datetime.datetime.strptime(' '.join(m.group(1, 2, 3, 4)), '%Y-%m-%d %H %M %S'),
                    'Code': int(e.group(1)) if e else None, 'Head': head,
                    'State': 'running' if running else 'no end: stopped or cut short' if not e else ('OK' if e.group(1) == '0' else 'stopped' if e.group(1) == '130' else 'with problems') + ', ' + took(*e.group(2, 3, 4))})
    return out


def shown(lines, view):
    """A log's lines as a view has them."""
    if view == 'Everything':
        return lines
    plain = [x for x in lines if not re.match(r'^(===== |ROM_\w+=|  Details: |System: |Folder: |Log: |Kid-Boffo\'s ROM Utilities [\d.]+, Python version)', x)]
    if view == 'Log':
        return latest(plain)
    box, out, system = box_of(lines), [], ''
    for i, x in enumerate(plain):   # (what went wrong, under its system or step)
        m = re.match(r'^= +(\S.*\S) +=(  .*)?$', x) if C.boxed(x) else None
        if m:
            system = ''.join(w.replace(' ', '') + ' ' for w in re.split(r' {2,}', m.group(1))).strip()
        elif x.startswith('##### '):
            system = x[6:]
        elif TROUBLE.search(x) and kind(x) != 'box':
            out.append((system, x.strip()))
    lines_, was = [], None
    for s, x in dict.fromkeys(out):
        if s != was:
            lines_ += ([''] if lines_ else []) + [f'##### {s}'] if s else []
            was = s
        lines_.append('  ' + x)
    return (box or ['This run has no summary box. Its last lines:', ''] + latest([x for x in plain if x.strip()])[-12:]) + (['', 'What was reported along the way:', ''] + lines_ if lines_ else [])


class PastRuns:
    def __init__(self, app, path=''):
        from .gui import THEME, Tooltip, show_folder
        tk, T = app.tk, THEME
        self.app, self.lines, self.runs, self.at = app, [], [], ''
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.title(TITLE)
        wide, high = min(WIDE, w.winfo_screenwidth() - 20), min(HIGH, w.winfo_screenheight() - 90)
        w.geometry(f'{wide}x{high}+{max(0, min(app.panel.winfo_rootx() - 120, w.winfo_screenwidth() - wide - 10))}+{max(0, min(app.panel.winfo_rooty() - 10, w.winfo_screenheight() - high - 80))}')
        w.minsize(640, 420)
        bottom = tk.Frame(w, bg=T['Surface'])
        bottom.pack(side='bottom', fill='x', padx=12, pady=(6, 10))
        top = tk.Frame(w, bg=T['Input'], highlightthickness=1, highlightbackground=T['Border'])
        top.pack(side='top', fill='x', padx=12, pady=(12, 6))
        self.list = lb = tk.Listbox(top, font=app.font, height=8, bg=T['Input'], fg=T['Text'], selectbackground=T['Border'], relief='flat', highlightthickness=0, activestyle='none', exportselection=False)
        sb = app.ttk.Scrollbar(top, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        lb.pack(side='left', fill='both', expand=True, padx=(6, 0), pady=3)
        lb.bind('<<ListboxSelect>>', lambda e: self.pick())
        row = tk.Frame(w, bg=T['Surface'])
        row.pack(side='top', fill='x', padx=12)
        self.view, self.views = tk.StringVar(w, VIEWS[0]), []
        for v, tip in zip(VIEWS, ('What changed, and what went wrong.', 'As the Log tab showed it.', 'The whole file, with every command and setting: for a bug report.')):
            b = tk.Radiobutton(row, text=v, value=v, variable=self.view, indicatoron=False, command=self.show, font=app.look.press, bg=T['Input'], fg=T['Text'], selectcolor=T['Border'],
                               activebackground=T['Border'], activeforeground=T['Text'], relief='flat', offrelief='flat', bd=0, highlightthickness=1, highlightbackground=T['Border'], padx=12, pady=4)
            b.pack(side='left', padx=(0, 6))
            Tooltip(b, tip)
            self.views.append(b)
        self.small = tk.BooleanVar(w, False)
        c = tk.Checkbutton(row, text='Small checks too', variable=self.small, command=self.fill, font=app.font, bg=T['Surface'], fg=T['Text'], selectcolor=T['Input'], activebackground=T['Surface'],
                           activeforeground=T['Text'], highlightthickness=0, bd=0)
        c.pack(side='left', padx=(10, 0))
        Tooltip(c, 'Lists the small looks the window takes by itself as well, such as what is in your folder with games you got.')
        self.find = tk.StringVar(w)
        nxt = tk.Button(row, text='Next', command=self.next, **self.style(T, app))
        nxt.pack(side='right')
        self.entry = e = tk.Entry(row, textvariable=self.find, width=22, font=app.font, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat', highlightthickness=1,
                                  highlightbackground=T['Border'], highlightcolor=T['Gold'])
        e.pack(side='right', padx=6, ipady=3)
        e.bind('<Return>', lambda _: self.next())
        tk.Label(row, text='Find:', font=app.font, bg=T['Surface'], fg=T['Muted']).pack(side='right')
        for text, cmd, tip in (('Close', w.destroy, ''), ('Open folder', lambda: show_folder(app, runlog.LOG_DIR), 'The folder with these logs. The newest 30 runs are kept.'),
                               ('Copy', self.copy, 'Copies what is selected, or else all of the text above, to paste it somewhere.')):
            b = tk.Button(bottom, text=text, command=cmd, **self.style(T, app))
            b.pack(side='right', padx=(6, 0), ipadx=8)
            if tip:
                Tooltip(b, tip)
        self.said = tk.Label(bottom, text='', font=app.font, bg=T['Surface'], fg=T['Muted'], anchor='w')
        self.said.pack(side='left', fill='x', expand=True)
        body = tk.Frame(w, bg=T['Border'], padx=1, pady=1)
        body.pack(side='top', fill='both', expand=True, padx=12, pady=(8, 0))
        self.text = t = tk.Text(body, font=app.mono, wrap='none', bg=T['Log'], fg=T['LogText'], relief='flat', bd=0, padx=6, pady=4, state='disabled', width=10, height=5)
        y, x = app.ttk.Scrollbar(body, command=t.yview), app.ttk.Scrollbar(body, orient='horizontal', command=t.xview)
        t.configure(yscrollcommand=y.set, xscrollcommand=x.set)
        y.pack(side='right', fill='y')
        x.pack(side='bottom', fill='x')
        t.pack(side='left', fill='both', expand=True)
        colors(app, t)
        t.tag_configure('found', background=T['Gold'], foreground=T['Log'])
        w.bind('<Escape>', lambda _: w.destroy())
        w.bind('<Control-f>', lambda _: e.focus_set())
        self.fill(path)

    @staticmethod
    def style(T, app):
        return dict(font=app.look.press, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], relief='flat', bd=0, highlightthickness=1, highlightbackground=T['Border'], padx=8, pady=3)

    def fill(self, path=''):
        from tkinter import font
        from .gui import THEME
        path = path or self.at
        live = self.app.log_path if self.app.busy else ''
        self.runs = [r for r in runs(live=live) if self.small.get() or not r['Small'] or r['Path'] == path]
        f, lb = font.Font(font=self.app.font), self.list
        pad = lambda text, wide: text + ' ' * max(2, round((wide - f.measure(text)) / max(1, f.measure(' '))))
        lb.delete(0, 'end')
        for i, r in enumerate(self.runs):
            lb.insert('end', pad(r['Name'], 210) + pad(when(r['When']), 140) + pad(r['State'], 180) + r['Head'])
            if r['State'] != 'running' and r['Code'] != 0:
                lb.itemconfigure(i, foreground=THEME['Danger' if r['Code'] not in (None, 130) else 'Gold'])
        if not self.runs:
            self.put(['No runs yet.'])
            return
        i = next((i for i, r in enumerate(self.runs) if path and C.same_path(r['Path'], path)), 0)
        lb.selection_set(i)
        lb.see(i)
        self.pick()

    def pick(self):
        sel = self.list.curselection()
        if not sel:
            return
        self.at = self.runs[sel[0]]['Path']
        try:
            with open(self.at, encoding='utf-8', errors='replace') as f:
                self.lines = f.read().splitlines()
        except OSError as e:
            self.lines = [f'This log can not be read: {e.strerror or e}']
        self.show()

    def put(self, lines):
        t = self.text
        t.configure(state='normal')
        t.delete('1.0', 'end')
        put(t, lines)
        t.configure(state='disabled')
        t.yview_moveto(0)
        t.xview_moveto(0)

    def show(self):
        self.put(shown(self.lines, self.view.get()))
        self.said.configure(text=os.path.basename(self.at))

    def next(self):
        """The next place of what is typed, and round again."""
        t, what = self.text, self.find.get()
        t.tag_remove('found', '1.0', 'end')
        if not what:
            return
        start = f'{t.index("insert")}+1c'
        at = t.search(what, start, nocase=True) or t.search(what, '1.0', nocase=True)
        if not at:
            self.said.configure(text=f'"{what}" is not in this text' + ('' if self.view.get() == 'Everything' else ': try Everything'))
            return
        t.tag_add('found', at, f'{at}+{len(what)}c')
        t.tag_raise('found')
        t.mark_set('insert', at)
        t.see(at)
        self.said.configure(text=os.path.basename(self.at))

    def copy(self):
        t = self.text
        text = t.get('sel.first', 'sel.last') if t.tag_ranges('sel') else t.get('1.0', 'end-1c')
        self.app.root.clipboard_clear()
        self.app.root.clipboard_append(text)
        self.said.configure(text='Copied.')


def show(app, path=''):
    was = getattr(app, 'past_win', None)
    if was and was.w.winfo_exists():
        was.fill(path)
        was.w.deiconify()
        was.w.lift()
    else:
        app.past_win = PastRuns(app, path)
    return app.past_win
