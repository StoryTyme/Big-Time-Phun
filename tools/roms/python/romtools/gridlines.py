"""Lines around the cells of a table (ttk.Treeview has none of its own): thin strips laid over it, which follow when it scrolls, grows, or a column is made wider."""


class Grid:
    def __init__(self, app, tree, set_bar):
        """set_bar: what the table tells its scrollbar."""
        self.tv, self.tk, self.color, self.job, self.was = tree, app.tk, app.theme['Border'], None, None
        self.down, self.across = [], []   # the strips, used again
        tree.configure(yscrollcommand=lambda *a: (set_bar(*a), self.soon()))   # (also told when rows come or go)
        for e in ('<Configure>', '<B1-Motion>', '<ButtonRelease-1>', '<Map>'):
            tree.bind(e, lambda _: self.soon(), add='+')

    def soon(self):
        if not self.job:
            self.job = self.tv.after_idle(self.draw)

    def strips(self, some, n):
        while len(some) < n:
            f = self.tk.Frame(self.tv, bg=self.color, bd=0, highlightthickness=0)
            for what in ('<Motion>', '<ButtonPress-1>', '<ButtonRelease-1>', '<ButtonPress-3>', '<ButtonRelease-3>', '<MouseWheel>', '<Button-4>', '<Button-5>'):
                f.bind(what, lambda e, f=f, what=what: self.pass_on(what, f, e))
            some.append(f)
        for f in some[n:]:
            f.place_forget()
        return some[:n]

    def pass_on(self, what, strip, e):
        """The mouse is on a line: the table gets to know as if the line weren't there."""
        self.tv.event_generate(what, x=strip.winfo_x() + e.x, y=strip.winfo_y() + e.y, state=e.state if isinstance(e.state, int) else 0, **({'delta': e.delta} if what == '<MouseWheel>' else {}))

    def places(self):
        """Where the lines are: (x of each, y of each, where the rows end)."""
        tv = self.tv
        rows = tv.get_children()
        # (when it has scrolled, the row hidden behind the headings is found first: it has no place)
        first, box = next(((i, b) for i in [tv.identify_row(y) for y in range(12, 60, 6)] if i for b in [tv.bbox(i)] if b), ('', ''))
        if not rows or not box:
            return [], [], 0, 0
        x, y, _, high = box
        n = min(len(rows) - tv.index(first), (tv.winfo_height() - y) // high + 1)
        cols = (['#0'] if 'tree' in str(tv.cget('show')) else []) + list(tv.cget('displaycolumns') if tv.cget('displaycolumns') not in (('#all',), '#all') else tv.cget('columns'))
        xs = []
        for c in cols[:-1]:
            x += tv.column(c, 'width')
            xs.append(x - 1)
        return xs, [y - 1 + i * high for i in range(n + 1)], y + n * high, x + tv.column(cols[-1], 'width')

    def draw(self):
        self.job = None
        if not self.tv.winfo_exists():
            return
        now = self.places()
        if now == self.was:
            return
        self.was = now
        xs, ys, end, wide = now
        for f, x in zip(self.strips(self.down, len(xs)), xs):
            f.place(x=x, y=2, width=1, height=max(1, end - 2))
        for f, y in zip(self.strips(self.across, len(ys)), ys):
            f.place(x=1, y=y, width=max(1, wide - 1), height=1)
