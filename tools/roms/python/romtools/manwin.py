"""The window that asks which game a manual is for, when its name fits several or none exactly. What you answer is remembered (manuals.json)."""
import os

from . import manuals as M

WIDE, ROW, MOST = 760, 30, 200
LATER, NONE = 'Ask me later', 'None of my games'


def shown(game):
    """NES/Contra (USA).zip as the menu says it."""
    top, _, rel = game.partition('/')
    return f"{os.path.splitext(rel.rsplit('/', 1)[-1])[0]}  [{top}]"


class ManualWindow:
    def __init__(self, app, ask, parent, then):
        """ask: [(file, its key for the answers, [games])]; then: called when something was answered"""
        tk, ttk, T = app.tk, app.ttk, app.theme
        self.app, self.parent, self.then, self.ask = app, parent, then, ask[:MOST]
        self.w = w = tk.Toplevel(app.root, bg=T['Surface'])
        w.withdraw()
        w.title('Which game is it for?')
        w.transient(parent)
        high = min(150 + ROW * len(self.ask), w.winfo_screenheight() - 120, 640)
        x = max(0, min(parent.winfo_rootx() + (parent.winfo_width() - WIDE) // 2, w.winfo_screenwidth() - WIDE - 10))
        w.geometry(f'{WIDE}x{high}+{x}+{max(0, min(parent.winfo_rooty() + 30, w.winfo_screenheight() - high - 80))}')
        w.resizable(False, False)
        tk.Label(w, text='Choose the game each manual is for. Click a manual to open it. Your answers are remembered, and your files stay as they are.'
                 + (f' The first {MOST} of {len(ask):,}.' if len(ask) > MOST else ''), font=app.font, fg=T['Muted'], bg=T['Surface'], anchor='w', justify='left',
                 wraplength=WIDE - 32).pack(fill='x', padx=16, pady=(12, 8))
        foot = tk.Frame(w, bg=T['Surface'])
        foot.pack(side='bottom', fill='x', padx=16, pady=12)
        for label, cmd, kind, wide in (('Cancel', self.close, '', 96), ('Save', self.save, 'primary', 110)):
            self.btn = app.button(foot, label, 0, 0, wide, 30, kind, command=cmd)
            self.btn.pack(side='right', padx=(8, 0), ipadx=12, ipady=4)
        mid = tk.Frame(w, bg=T['Surface'], highlightthickness=1, highlightbackground=T['Border'])
        mid.pack(fill='both', expand=True, padx=16)
        self.canvas = cv = tk.Canvas(mid, bg=T['Surface'], highlightthickness=0, bd=0, yscrollincrement=ROW)
        style = ttk.Style(w)
        style.configure('Pick.Vertical.TScrollbar', background=T['Surface'], troughcolor=T['Back'], bordercolor=T['Border'], arrowcolor=T['Muted'])
        bar = ttk.Scrollbar(mid, orient='vertical', command=cv.yview, style='Pick.Vertical.TScrollbar')
        bar.pack(side='right', fill='y')
        cv.pack(side='left', fill='both', expand=True)
        cv.configure(yscrollcommand=bar.set, scrollregion=(0, 0, WIDE - 52, ROW * len(self.ask)))
        self.body = tk.Frame(cv, bg=T['Surface'], width=WIDE - 52, height=ROW * len(self.ask))
        cv.create_window(0, 0, anchor='nw', window=self.body)
        self.rows = []
        for i, (path, key, games) in enumerate(self.ask):
            lb = tk.Label(self.body, text=os.path.basename(path), font=app.font, fg=T['Text'], bg=T['Surface'], anchor='w', cursor='hand2')
            lb.place(x=8, y=i * ROW + 3, width=330, height=24)
            lb.bind('<Button-1>', lambda e, p=path: self.look(p))
            app.hover_tip(lb, f'{path}\nClick to open it.')
            says = {}
            for g in games:
                says.setdefault(shown(g), g)
            var = tk.StringVar(value=LATER)
            om = app.option_menu(self.body, var, 346, i * ROW + 3, WIDE - 52 - 346 - 8)
            om['menu'].delete(0, 'end')
            for s in [*says, NONE, LATER]:
                om['menu'].add_command(label=s, command=tk._setit(var, s))
            self.rows.append((key, var, {**says, NONE: '', LATER: None}))
        for e, n in (('<MouseWheel>', 0), ('<Button-4>', -2), ('<Button-5>', 2)):
            w.bind(e, lambda ev, n=n: cv.yview_scroll(n or (-2 if ev.delta > 0 else 2), 'units') if self.body.winfo_height() > cv.winfo_height() else None)
        w.bind('<Escape>', lambda e: self.close())
        w.protocol('WM_DELETE_WINDOW', self.close)
        w.deiconify()
        w.lift()
        w.grab_set()
        self.btn.focus_set()

    def look(self, path):
        from .gui import open_path
        open_path(path)

    def save(self):
        said = {key: games[var.get()] for key, var, games in self.rows if games[var.get()] is not None}
        if said:
            M.save_answers(said)
        self.close()
        if said:
            self.then()

    def close(self):
        if self.w.winfo_exists():
            self.w.grab_release()
            self.w.destroy()
            if self.parent.winfo_exists():
                self.parent.grab_set()
                self.parent.focus_set()
