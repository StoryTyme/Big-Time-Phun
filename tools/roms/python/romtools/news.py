"""What's new: the notes in CHANGELOG.md, in a window of their own; before an update, with the choice to install it."""

import os
import re
import urllib.request

from . import common as C
from . import winfit

FROM = 'https://raw.githubusercontent.com/StoryTyme/Big-Time-Phun/roms-v{}/tools/roms/CHANGELOG.md'


def number(v):
    return tuple(int(x) for x in re.findall(r'\d+', v)[:3])


def sections(text, after='', upto=''):
    """[(heading, its lines)] of the changelog, newest first: the versions after one, up to another. What is not released yet counts as
    the newest of all: it is left out when there is an upto."""
    out = []
    for s in re.split(r'^## ', text.replace('\r\n', '\n'), flags=re.M)[1:]:
        head, _, body = s.partition('\n')
        n = number(head) if re.match(r'\d', head) else ()
        if n and (after and n <= number(after) or upto and n > number(upto)) or not n and upto:
            continue
        if body.strip():
            out.append((head.strip(), body.strip('\n').split('\n')))
    return out


def paragraphs(lines):
    """The lines of a section as (kind, text), each paragraph on one line again. kind: 'text', 'item', 'sub' (an item in an item) or 'title'."""
    out = []
    for line in lines:
        t = line.strip()
        m = re.match(r'^( *)[-*] +(.+)$', line)
        if m:
            out.append(['sub' if m.group(1) else 'item', m.group(2)])
        elif not t:
            out.append(['', ''])
        elif t.startswith('#'):
            out.append(['title', t.lstrip('# ')])
        elif out and out[-1][0] in ('text', 'item', 'sub'):
            out[-1][1] += ' ' + t
        else:
            out.append(['text', t])
    return [(k, re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', t)) for k, t in out if k]


def fetch(version):
    """The changelog as it came with that version, or '' when GitHub doesn't give it."""
    try:
        q = urllib.request.Request(FROM.format(version), headers={'User-Agent': 'romtools'})
        with urllib.request.urlopen(q, timeout=15) as f:
            return f.read(4 << 20).decode('utf-8', 'replace')
    except (OSError, ValueError):
        return ''


def own():
    """The changelog of this copy."""
    try:
        with open(os.path.join(C.TOOLS_DIR, 'CHANGELOG.md'), encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


class NewsWindow:
    """head: the line above the notes. buttons: [(text, what ask() gives)], the first one gold. Closing the window gives None."""
    def __init__(self, app, title, head, notes, buttons, foot=''):
        tk, T = app.tk, app.theme
        self.app, self.answer = app, None
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.title(title)
        w.transient(app.root)
        w.geometry(f'600x480+{max(0, app.panel.winfo_rootx() - 14)}+{app.panel.winfo_rooty() + 50}')
        tk.Label(w, text=head, font=app.look.voice(head, app.bold, 570), fg=T['Text'], bg=T['Surface'], anchor='w').place(x=12, y=10, width=576, height=22)
        tk.Label(w, text="What's new", font=app.head, fg=T['Gold'], bg=T['Surface'], anchor='w').place(x=12, y=36, width=300, height=20)
        self.txt = t = tk.Text(w, font=app.font, bg=T['Input'], fg=T['Text'], relief='flat', wrap='word', padx=12, pady=8, highlightthickness=1,
                               highlightbackground=T['Border'])
        t.place(x=12, y=60, width=560, height=330 if foot else 368)
        bar = app.ttk.Scrollbar(w, orient='vertical', command=t.yview)
        bar.place(x=572, y=60, width=16, height=330 if foot else 368)
        t.configure(yscrollcommand=bar.set)
        t.tag_configure('head', font=app.head, foreground=T['Gold'], spacing1=4, spacing3=4)
        t.tag_configure('title', font=app.bold, spacing1=6)
        t.tag_configure('bold', font=app.bold)
        for k, x in (('text', 0), ('item', 0), ('sub', 18)):
            t.tag_configure(k, lmargin1=x, lmargin2=x + (0 if k == 'text' else 9), spacing3=4)
        self.fill(notes)
        t.configure(state='disabled')
        if foot:
            tk.Label(w, text=foot, font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left', wraplength=570).place(x=12, y=394, width=576, height=36)
        x = 12
        self.buttons = {}
        for i, (text, answer) in enumerate(buttons):
            wide = 110 if len(text) < 15 else 170
            self.buttons[answer] = app.button(w, text, x if answer else 588 - wide, 440, wide, 28, *(['primary'] if not i and text != 'Close' else []), command=lambda a=answer: self.close(a))
            x += wide + 6
        winfit.soon(w)
        w.bind('<Escape>', lambda e: self.close(None))
        w.protocol('WM_DELETE_WINDOW', lambda: self.close(None))
        self.buttons[buttons[0][1]].focus_set()
        w.grab_set()

    def fill(self, notes):
        t = self.txt
        if not notes:
            t.insert('end', 'The notes could not be read. They are on the download page as well.')
        for i, (head, lines) in enumerate(notes):
            t.insert('end', ('\n' if i else '') + ('Not in a release yet' if not re.match(r'\d', head) else 'Version ' + head) + '\n', 'head')
            for kind, text in paragraphs(lines):
                if kind in ('item', 'sub'):
                    t.insert('end', '\u2022 ', kind)
                for n, bit in enumerate(re.split(r'\*\*(.+?)\*\*', re.sub(r'(?<!\*)\*([^*\n]+)\*(?!\*)', r'\1', text.replace('`', '')))):
                    t.insert('end', bit, (kind, 'bold') if n % 2 else kind)
                t.insert('end', '\n', kind)

    def close(self, answer):
        self.answer = answer
        self.w.destroy()

    def ask(self):
        self.app.root.wait_window(self.w)
        return self.answer
