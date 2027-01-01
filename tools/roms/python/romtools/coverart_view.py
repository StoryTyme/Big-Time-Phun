"""The box art of a game, shown in a window: found in the collection, made to fit, loaded beside the window's own work. Nothing is downloaded."""
import os
import threading

from . import common as C
from .known import stem


def find(target, folder, rel):
    """The picture of a game: folder is its system's in the collection, rel its path there. '' without one."""
    d, name = os.path.join(target, folder), stem(os.path.basename(rel))
    return next((p for p in (os.path.join(d, 'Cover Art', stem(rel) + '.png'), os.path.join(d, 'Cover Art', name + '.png'),
                             os.path.join(d, os.path.dirname(rel), 'Cover Art', name + '.png')) if os.path.isfile(p)), '')   # (the last: an arcade set's own folder)


def load(app, path, size):
    """The picture at the size there is, when Pillow is there; else its path, for Tk. None when it is no picture. (May run beside the window.)"""
    Image, _ = app.pillow()
    if not Image:
        return path
    try:
        with Image.open(path) as im:
            im.thumbnail((size[0] * 2, size[1] * 2))   # (a quick first step for big ones)
            im = im.convert('RGBA')
            im.thumbnail(size, Image.LANCZOS)
            return im
    except Exception:   # (not a picture after all)
        return None


def photo(app, master, loaded, size):
    """What load gave, as a picture for that window; None when there is none."""
    try:
        if isinstance(loaded, str):   # (Tk reads PNG and GIF, and makes them smaller by whole steps)
            x = app.tk.PhotoImage(master=master, file=loaded)
            return x.subsample(max(1, -(-x.width() // size[0]), -(-x.height() // size[1])))
        return app.pillow()[1].PhotoImage(loaded, master=master) if loaded is not None else None
    except Exception:
        return None


class Side:
    """Beside a list: the cover of the game that is picked there. Away while the window is too narrow for both."""
    SIZE, WIDE = (176, 246), 200

    def __init__(self, app, window, parent, needs):
        """needs: how wide the window must be for it."""
        tk, T = app.tk, app.theme
        self.app, self.w, self.needs = app, window, needs
        self.n, self.out, self.image, self.on, self.now, self.job = 0, {}, None, False, None, None
        self.f = f = tk.Frame(parent, bg=T['Back'], width=self.WIDE)
        f.pack_propagate(False)
        box = tk.Frame(f, bg=T['Input'], highlightthickness=1, highlightbackground=T['Border'], height=self.SIZE[1] + 14)
        box.pack_propagate(False)
        box.pack(side='top', fill='x', padx=(10, 0))
        self.pic = tk.Label(box, bg=T['Input'], fg=T['Muted'], font=app.font, bd=0, wraplength=self.SIZE[0] - 20)
        self.pic.pack(fill='both', expand=True)
        self.name = tk.Label(f, bg=T['Back'], fg=T['Text'], font=app.font, anchor='n', justify='center', wraplength=self.WIDE - 16)
        self.name.pack(side='top', fill='x', padx=(10, 0), pady=(8, 0))
        window.bind('<Configure>', lambda e: e.widget is window and self.fit(e.width), add='+')
        self.clear()

    def fit(self, wide):
        if (wide >= self.needs) != self.on:
            self.on = not self.on
            if self.on:
                first = self.f.master.pack_slaves()[:1]   # (before the list, which would leave no room)
                self.f.pack(side='right', fill='y', **({'before': first[0]} if first else {}))
            else:
                self.f.pack_forget()

    def clear(self, text='Click a game to see its box art.'):
        self.n += 1
        self.now = self.image = None
        self.pic.configure(image='', text=text)
        self.name.configure(text='')

    def show(self, path, title, key):
        """path: a function that finds the picture ('' for none): it may have to look on a slow drive."""
        if key == self.now:
            return
        self.n += 1
        n, self.now = self.n, key
        self.name.configure(text=C.readable(title))

        def work():
            p = path()
            self.out[n] = load(self.app, p, self.SIZE) if p else None
        if self.job:
            self.w.after_cancel(self.job)   # (going through the list with an arrow key: only where it stops)
        self.job = self.w.after(70, lambda: (threading.Thread(target=work, daemon=True).start(), self.wait(n)))

    def wait(self, n):
        self.job = None
        if n != self.n or not self.w.winfo_exists():
            self.out.pop(n, None)
            return
        if n not in self.out:
            self.job = self.w.after(25, self.wait, n)
            return
        self.image = photo(self.app, self.w, self.out.pop(n), self.SIZE)
        self.pic.configure(image=self.image or '', text='' if self.image else 'No box art')
