"""The window's messages and questions, in its own colours and letters, in the place of the plain ones of the system.

The names and answers are those of tkinter's messagebox and simpledialog. Those are still used when there is no window yet to be in style with."""
import re

from . import look

app = None   # (the window, once it knows its look)
WIDE, LEAST = 540, 270   # the text, across
HIGH = 400               # a longer one scrolls
NAMED = re.compile(r'\w\.[A-Za-z][A-Za-z0-9]{1,4}(?=[\s,;:)\'"]|$)')   # a file's name: plain letters, as for folders
# 9 by 9, drawn in the colour of what it is
SIGNS = {'info': ('....#....', '....#....', '.........', '...##....', '....#....', '....#....', '....#....', '...###...', '.........'),
         'question': ('...###...', '..#...#..', '......#..', '.....#...', '....#....', '....#....', '.........', '....#....', '.........'),
         'warning': ('....#....', '....#....', '....#....', '....#....', '....#....', '.........', '....#....', '....#....', '.........'),
         'error': ('.........', '..#...#..', '..##.##..', '...###...', '....#....', '...###...', '..##.##..', '..#...#..', '.........')}
COLOR = {'info': 'Info', 'question': 'Good', 'warning': 'Gold', 'error': 'Danger'}


def sign(a, kind):
    """The picture beside the text: a block with its corners off, and the sign in it."""
    made = a.__dict__.setdefault('ask_signs', {})
    if kind not in made:
        z, n, color = 3, 13, a.theme[COLOR[kind]]
        made[kind] = p = a.tk.PhotoImage(master=a.root, width=n * z, height=n * z)
        for j in range(n):
            for i in range(n):
                edge = min(i, n - 1 - i) + min(j, n - 1 - j)
                if edge < 2:
                    continue
                inside = 2 <= i < 11 and 2 <= j < 11 and SIGNS[kind][j - 2][i - 2] == '#'
                rim = edge == 2 or i in (0, n - 1) or j in (0, n - 1)
                p.put(color if rim or inside else a.theme['Input'], to=(i * z, j * z, i * z + z, j * z + z))
    return made[kind]


PLACE = re.compile(r'(?:\\\\[\w.-]+\\|(?<![\w])[A-Za-z]:\\|(?<![\w/:.])(?:/home|/Users|/media|/mnt|/run|/Volumes)/)')
PLACE_ENDS = re.compile(r'\.(?=\s+[A-Z])|,(?= (?:and|or|but|which|where)\b)|;(?= )|:(?= )|\?(?=\s|$)| (?=\()|\.$')


def apart(line):
    """A sentence with a folder in it in two or three lines, so that the folder has one of its own: the window talks in pixel letters, and shows
    folders in the plain ones. Returns [line] when there is nothing to take apart."""
    m = PLACE.search(line)
    if not m or len(line[:m.start()].split()) < 3:
        return [line]
    rest = line[m.start():]
    e = PLACE_ENDS.search(rest)
    place, after = (rest, '') if not e else (rest[:e.start()], rest[e.end():] if e.group() != '?' else '?')
    before = line[:m.start()].rstrip().rstrip('("\'')
    after = after.strip()
    if after == '?':
        before, after = before + '?', ''
    elif not before.endswith((':', '?')):
        before += ':'
    return [before, place.strip().rstrip('"\'')] + ([after[0].upper() + after[1:]] if re.search(r'\w', after) else [])


class Ask:
    """One message or question. buttons: [(text, answer, kind)]; out: the answer when it is closed; first: the answer Enter gives."""
    def __init__(self, a, title, text, kind, buttons, out, first, parent=None, typed=None, show='', tick=''):
        tk, T = a.tk, a.theme
        self.app, self.answer, self.out = a, out, out
        over = (parent or a.root).winfo_toplevel()
        self.w = w = tk.Toplevel(over, bg=T['Surface'])
        w.withdraw()
        w.title(title or 'ROM Utilities')
        w.resizable(False, False)
        if over.winfo_viewable():
            w.transient(over)
        top = tk.Frame(w, bg=T['Surface'])
        top.pack(fill='both', expand=True, padx=16, pady=(16, 10))
        tk.Label(top, image=sign(a, kind), bg=T['Surface'], bd=0).pack(side='left', anchor='n', padx=(0, 14))
        lines = [x for l in str(text).strip('\n').split('\n') for x in apart(l)]
        # a little larger than elsewhere. What it asks, or its first line, is in the colour of the sign; what it only shows (files, folders) in another
        plain = (a.look.plain, a.look.size(10))
        facts = [bool(NAMED.search(x) or look.FACTS.search(x)) for x in lines]
        fonts = [(look.SMALL[0], -14) if a.look.pixels and x.strip() and not shown else plain for x, shown in zip(lines, facts)]
        asks = [i for i, x in enumerate(lines) if x.rstrip().endswith('?')] or [i for i, x in enumerate(lines) if x.strip()][:1]
        colors = [T[COLOR[kind]] if i in asks else T['Info'] if shown else T['Text'] for i, shown in enumerate(facts)]
        # how large that is: a label tells it before the window is on the screen (and a Font would round the size first)
        one = tk.Label(w, bd=0, padx=0, pady=0, justify='left')

        def needs(x, f, wrap=0):
            one.configure(text=x or ' ', font=f, wraplength=wrap)
            return one.winfo_reqwidth(), one.winfo_reqheight()
        width = min(WIDE, max([LEAST] + [needs(x, f)[0] + 6 for x, f in zip(lines, fonts)]))
        high = 4
        for x, f in zip(lines, fonts):
            tall = needs(x, f, width - 2)[1]
            high += tall + 3 + 2 * (round(tall / needs('x', f)[1]) - 1)
        one.destroy()
        self.room = room = tk.Frame(top, bg=T['Surface'], width=width, height=20)
        room.pack(side='left', fill='both', expand=True)
        room.pack_propagate(False)
        # (a text box, so that it can be scrolled, and picked to copy)
        self.txt = t = tk.Text(room, bg=T['Surface'], fg=T['Text'], relief='flat', bd=0, highlightthickness=0, padx=0, pady=0, wrap='word', cursor='arrow', font=a.font,
                               height=1, width=1, takefocus=0, selectbackground=T['Border'], selectforeground=T['Text'])
        for i, (x, f) in enumerate(zip(lines, fonts)):
            t.tag_configure(f'l{i}', font=f, foreground=colors[i], spacing1=1, spacing2=2, spacing3=2)
            t.insert('end', x + ('\n' if i < len(lines) - 1 else ''), f'l{i}')
        t.configure(state='disabled')
        t.pack(side='left', fill='both', expand=True)
        most = max(120, min(HIGH, w.winfo_screenheight() - 260))
        if high > most:
            bar = a.ttk.Scrollbar(room, orient='vertical', command=t.yview)
            bar.pack(side='right', fill='y', before=t)
            t.configure(yscrollcommand=bar.set)
            room.configure(width=width + 22)
        room.configure(height=max(39, min(high, most)))
        self.entry = None
        if typed is not None:
            self.typed = tk.StringVar(w, typed)
            self.entry = e = tk.Entry(w, textvariable=self.typed, font=a.font, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat', show=show,
                                      highlightthickness=1, highlightbackground=T['Border'], highlightcolor=T['Gold'])
            e.pack(fill='x', padx=(69, 16), pady=(0, 6), ipady=3)
        self.ticked = tk.BooleanVar(w, False)
        if tick:
            tk.Checkbutton(w, text=tick, variable=self.ticked, font=a.look.press, anchor='w', fg=T['Text'], bg=T['Surface'], activebackground=T['Surface'], activeforeground=T['Text'],
                           selectcolor=T['Input'], bd=0, highlightthickness=0).pack(fill='x', padx=(66, 16), pady=(0, 6))
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(fill='x', padx=16, pady=(4, 14))
        self.buttons = {}
        for name, answer, look_of in reversed(buttons):
            b = self.buttons[answer] = a.button(foot, name, 0, 0, 90, 28, look_of, command=lambda x=answer: self.close(x))
            b.configure(width=8 if len(name) < 8 else 0)
            b.pack(side='right', padx=(8, 0), ipadx=6, ipady=3)
            if name in ('Yes', 'No') and self.entry is None:
                w.bind(name[0].lower(), lambda e, x=answer: self.close(x))
        w.bind('<Return>', lambda e: self.close(next((x for x, b in self.buttons.items() if b is w.focus_get()), first)))
        w.bind('<Escape>', lambda e: self.close(out))
        w.bind('<Control-c>', lambda e: self.copy())
        w.protocol('WM_DELETE_WINDOW', lambda: self.close(out))
        for keys, step in (('<Left>', 'tk_focusPrev'), ('<Right>', 'tk_focusNext')):
            if self.entry is None:
                w.bind(keys, lambda e, step=step: getattr(w.focus_get() or w, step)().focus_set())
        w.update_idletasks()
        wide, tall = w.winfo_reqwidth(), w.winfo_reqheight()
        if over.winfo_viewable():
            x, y = over.winfo_rootx() + (over.winfo_width() - wide) // 2, over.winfo_rooty() + (over.winfo_height() - tall) // 3
        else:
            x, y = (w.winfo_screenwidth() - wide) // 2, (w.winfo_screenheight() - tall) // 3
        left, up = w.winfo_vrootx(), w.winfo_vrooty()
        x = max(left, min(x, left + max(w.winfo_vrootwidth(), w.winfo_screenwidth()) - wide - 16))
        w.geometry(f'+{x}+{max(up, y)}')
        w.deiconify()
        w.lift()
        if self.entry is not None:
            self.entry.focus_set()
            self.entry.select_range(0, 'end')
        else:
            self.buttons[first].focus_set()
        if kind in ('warning', 'error'):
            w.bell()

    def copy(self):
        """Ctrl+C: what is picked, else all of it."""
        t = self.txt
        self.w.clipboard_clear()
        self.w.clipboard_append(t.get('sel.first', 'sel.last') if t.tag_ranges('sel') else t.get('1.0', 'end-1c'))

    def close(self, answer):
        self.answer = self.typed.get() if self.entry is not None and answer is not self.out else answer
        self.w.destroy()

    def ask(self):
        """Waits for the answer. The window that held the clicks before gets them back."""
        root = self.app.root
        before = root.grab_current()
        self.w.grab_set()
        root.wait_window(self.w)
        try:
            if before is not None and before.winfo_exists():
                before.grab_set()
                before.focus_set()
        except self.app.tk.TclError:
            pass
        return self.answer


def _system(name, module='messagebox'):
    """The system's own one, when there is no window to be in style with, or when somebody put another in its place."""
    import importlib
    m = importlib.import_module('tkinter.' + module)
    f = getattr(m, name)
    try:
        there = app is not None and app.root.winfo_exists()
    except Exception:   # (the window is gone)
        there = False
    return None if there and getattr(f, '__module__', '') == m.__name__ else f


def _box(name, title, message, kind, buttons, out, first, options):
    f = _system(name)
    if f:
        return f(title, message, **options)
    kind, first = options.get('icon', kind), {'yes': True, 'no': False, 'ok': True, 'cancel': out}.get(options.get('default'), first)
    if first is False and kind == 'warning':   # (it takes something away: No is the one to press without thinking)
        buttons = [(t, x, 'danger' if x is True else 'primary' if x is False else '') for t, x, _ in buttons]
    return Ask(app, title, message or '', kind, buttons, out, first, options.get('parent')).ask()


def showinfo(title=None, message=None, **options):
    return _box('showinfo', title, message, 'info', [('OK', 'ok', 'primary')], 'ok', 'ok', options)


def showwarning(title=None, message=None, **options):
    return _box('showwarning', title, message, 'warning', [('OK', 'ok', 'primary')], 'ok', 'ok', options)


def showerror(title=None, message=None, **options):
    return _box('showerror', title, message, 'error', [('OK', 'ok', 'primary')], 'ok', 'ok', options)


def askyesno(title=None, message=None, **options):
    return _box('askyesno', title, message, 'question', [('Yes', True, 'primary'), ('No', False, '')], False, True, options)


def askokcancel(title=None, message=None, **options):
    return _box('askokcancel', title, message, 'question', [('OK', True, 'primary'), ('Cancel', False, '')], False, True, options)


def askyesnocancel(title=None, message=None, **options):
    return _box('askyesnocancel', title, message, 'question', [('Yes', True, 'primary'), ('No', False, ''), ('Cancel', None, '')], None, True, options)


def ask_which(title, message, *answers, **options):
    """The answer pressed, the first one being the likeliest, or None for Cancel."""
    f = _system('askyesnocancel')
    if f:
        return {True: answers[0], False: answers[1]}.get(f(title, message, **options))
    return Ask(app, title, message, 'question', [(t, t, '' if i else 'primary') for i, t in enumerate(answers)] + [('Cancel', None, '')], None, answers[0], options.get('parent')).ask()


def ask_tick(title, message, tick, *answers, **options):
    """(the answer pressed, or None for Cancel; whether the box below it was ticked)"""
    f = _system('askyesnocancel')
    if f:
        return {True: answers[0], False: answers[1]}.get(f(title, message, **options)), False
    q = Ask(app, title, message, 'info', [(t, t, '' if i else 'primary') for i, t in enumerate(answers)] + [('Cancel', None, '')], None, answers[0], options.get('parent'), tick=tick)
    said = q.ask()
    return said, q.ticked.get()


def askstring(title, prompt, **options):
    """What was typed, or None."""
    f = _system('askstring', 'simpledialog')
    if f:
        return f(title, prompt, **options)
    return Ask(app, title, prompt, 'question', [('OK', True, 'primary'), ('Cancel', None, '')], None, True, options.get('parent'),
               options.get('initialvalue') or '', options.get('show') or '').ask()
