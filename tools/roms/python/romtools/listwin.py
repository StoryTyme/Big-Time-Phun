"""The GUI's list window: tick games in a system's missing list (to add them from your acquired folders)
or in its skipped games (to make them exceptions), with a search that narrows the list as you type.
"""

import os
import re

from . import common as C
from . import coverart_view as CV
from . import altnames as AN
from . import apart as AP
from . import genres as G
from . import genrewin
from . import picklists as P
from . import strays as ST

MODES = {
    'missing': {
        'title': 'Missing here: your own collection',
        'head': 'YOUR missing games, on this computer',   # (its folder follows)
        'help': ("Tick the games you want added. A ticked game is marked X in the system's missing list. When its file is in one of the folders with games you got "
                 "(or, with the option on the Add games tab, in the folders you build from), 'Add these games' adds it. Where: 'In your "
                 "folders' when the last search of the folders you build from found a version of it; 'Get a copy first' when you need to find one."),
        'filters': ['All types', 'Licensed', 'Unlicensed', 'Homebrew'],
        'info': 'No-Intro name',
        'none': "No missing lists in this collection yet: run with List missing games ticked first.",
    },
    'skipped': {
        'title': 'Left-out games: choose what to keep after all',
        'head': 'Tick the games you want after all',
        'help': ("Games left out for their kind (board, puzzle, quiz, racing, learning, sports, multi-pack). A ticked "
                 "game goes on your always-keep list, which applies to every system, and is kept from the next run: "
                 "added to the folder if it is in your folders, listed as missing if not."),
        'filters': ['Everything', 'In your folders', 'Get a copy first'],
        'info': 'Why it was skipped',
        'none': "No collection there yet: press Make it Boffo! first.",
    },
    'versions': {
        'title': 'Other versions: keep both',
        'head': 'Tick the games you want beside the one you have',
        'help': ("You get one version of each game, and the game databases say what belongs together. Now and then that is really another game, or the same one with another look. "
                 "These are in your folders, and were left out for a game you have by another name. Ticked ones are added the next time you add games."),
        'filters': ['Everything', 'Different look', 'Another name'],
        'info': 'The one you have',
        'none': "No collection there yet: press Make it Boffo! first.",
    },
    'export': {
        'title': 'Games to export: choose what goes on the device',
        'head': 'Tick the games you want on your device',
        'help': "Your collection stays as it is: this only decides what an export copies. A saved device (Devices tab) has its own picks; "
                 "the others share one list. To pick from nothing, clear the search and press Untick shown; ticking everything again "
                 "goes back to exporting all.",
        'filters': ['All kinds', 'Game', 'Hack', '32X', 'SuperGrafx', 'MSX2'],
        'info': 'File',
        'none': "No collection there yet: press Make it Boffo! first.",
    },
}
MODES['server'] = {   # a server's missing games (remote missing NAME): only to look at
    'title': 'Missing on the server',
    'head': "THE SERVER'S missing games, not yours",   # (its name follows)
    'help': ("Your own list is behind Missing here... Where: 'In your collection' (Push sends it), 'Sent, waiting there' (that computer has yet to add it), 'In your folders' or 'Get a "
             "copy first' (from the server's own missing-games lists)."),
    'filters': ['All types', 'Licensed', 'Unlicensed', 'Homebrew', 'Hack'],
    'info': 'No-Intro name or file',
    'none': "Nothing is missing there: that server has every game in your collection.",
}
MODES['games'] = {    # every game of a server (remote games NAME): tick the ones to get
    'title': 'Games on a server',
    'head': 'Tick the games you want from this server',
    'help': ('Everything it has, whatever your rules say. Ticked games are fetched and added, and go on your always-keep list, so your rules keep '
             'them from then on. The grey ones are in your collection already.'),
    'filters': ['All types', 'Licensed', 'Unlicensed', 'Homebrew', 'Hack', 'Arcade'],
    'info': 'Your rules',
    'none': 'No games found on that server.',
}
MODES['device'] = {   # every game for a device (export --games-list): what is on it, and what it doesn't get
    'title': 'On this device',
    'head': 'What is on this device, and what it does not get',
    'help': ("Tick a game that was left out, and the next export copies it: only on this device, and until you untick it. Untick a game, and exports "
             "skip it from then on; if it is on the device already, it stays there until you use Remove games... Grey games can't be ticked."),
    'filters': ['Everything', 'On the device', 'Not copied yet', 'Left out', 'Only on the device'],
    'info': 'Why',
    'none': 'No games found: neither in your collection for this device, nor on it.',
}
MODES['remove'] = {   # games on a device that no longer go there (export --exact), to take off it
    'title': 'Remove games from this device',
    'head': 'These games are on the device, but no longer go there',
    'help': ("Ticked games are removed from the device, with their cover art; saves stay. Your collection is not changed. Not ticked to begin with: "
             "games only the device has, and files that differ from your copy."),
    'filters': ['Everything', 'In your collection', 'Only on the device'],
    'info': 'Why',
    'none': 'Nothing to remove: every game on this device goes there.',
}
MODES['strays'] = {   # files of your own collection that don't belong there (the command strays), to move out of it
    'title': 'Strays in your collection',
    'head': 'Files that may not belong in your collection',
    'help': ("No game database knows these. Ticked ones move to a folder next to your collection, to look through or delete yourself; Rewind puts them back. "
             "Not ticked to begin with: whatever needs a look first, and homebrew, unless your rules leave that out."),
    'filters': ['Everything'] + list(ST.TYPES),
    'info': 'Why',
    'none': 'No strays: everything in your collection looks like it belongs there.',
}
NOW_HELP = ("Ticked games go along in this export. Left out: by the device's rules, or unticked by you before; tick it to send it after all. "
            'Games you untick are not removed from the device. OK takes you back to the systems.')
ALL_REASONS = 'Any reason'
ALL_SYSTEMS, ALL_GENRES, ALL_REGIONS = 'All systems', 'All genres', 'All regions'
MY_REGIONS = 'Your regions'
ARCADE_FOLDERS = tuple(C.ARCADE_PARTS.values())   # (what an arcade set shows as its region)
LATER_CHOICES = ['Go to the device too', 'Stay off the device']
RULE_FILTERS = ['Whatever your rules say', 'Your rules take it', 'Your rules leave it out']
WHERE_FILTERS = ['Anywhere', C.WHERE_SETS, C.WHERE_GET]


class ListWindow:
    def __init__(self, app, mode, server=None, note='', parent=None, copy=False, system='', now=None):
        """now: (the window before an export, one of its systems): only that system's games, and what is ticked counts for that export."""
        self.app, self.mode, self.m = app, mode, MODES[mode]
        self.server, self.parent, self.view_only = server, parent, mode == 'server'
        self.copy, self.now = copy, now   # (copy: with remove, the export follows)
        self.remote, self.ticks = mode in ('server', 'games', 'device', 'remove', 'strays'), set()   # (one list of every system, read from a file)
        # export picks: the saved device picked on the Devices tab has its own; else the shared ones
        self.device = app.device_profile() if mode in ('export', 'device', 'remove') and hasattr(app, 'device_profile') else None
        tk, ttk, T = app.tk, app.ttk, app.theme
        self.target = app.target.get().strip()
        if self.remote:
            from . import pull as PL
            from . import remote as RM
            from .export_roms import GAMES_LIST, left_there, ON
            self.all_rows = []
            for r in now[0].c.of(now[1]) if now else C.read_csv(ST.LIST if mode == 'strays' else GAMES_LIST if mode in ('device', 'remove') else PL.games_file(server) if mode == 'games' else RM.missing_file(server)):
                if mode == 'remove':
                    if not r['There'] or r['Ticked']:
                        continue
                    mine = r['Status'] == ON
                    r = dict(r, Name=r['File'], Kind=r['Type'], Type='In your collection' if mine else 'Only on the device', Checked=left_there(r),
                             Why=r['Why'] + ('' if left_there(r) or not mine else ' (this file differs from your copy)'), Key=f"{r['System']}/{r['File']}".lower())
                    self.all_rows.append(dict(r, Info=' '.join((r['System'], r['Type'], r['Why']))))
                    if r['Checked']:
                        self.ticks.add(r['Key'])
                elif mode == 'strays':
                    r = dict(r, Name=r['File'], Folder=r['System'], Kind='', Genre='', Game=os.path.splitext(os.path.basename(r['File']))[0], Checked=bool(r['Ticked']),
                             Info=' '.join((r['System'], r['Type'], r['Same'], r['Why'], r['Source'])), Key=f"{r['System']}/{r['File']}".lower())
                    self.all_rows.append(r)
                    if r['Checked']:
                        self.ticks.add(r['Key'])
                elif mode == 'device':
                    r = dict(r, Name=r['File'], Kind=r['Type'], Type=r['Status'], Info=' '.join((r['System'], r['Type'], r['Why'])), Checked=r['Key'] in now[0].c.ticks if now else bool(r['Ticked']),
                             Key=f"{r['System']}/{r['File']}".lower())
                    self.all_rows.append(r)
                    if r['Checked']:
                        self.ticks.add(r['Key'])
                elif mode == 'games':
                    r['Where'] = r['Here']
                    r['Genre'] = G.with_hack(G.text(G.split(r['Genre'])), r['Type'])   # (the list may be from an older version)
                    self.all_rows.append(dict(r, Info=' '.join((r['System'], r['Genre'], r['Rule'])), Key=f"{r['System']}/{r['Files']}".lower(), Checked=False))
                else:
                    self.all_rows.append(dict(r, Info=r['System'] + ' ' + r['Where'], Key=f"{r['System']}/{r['Name']}".lower(), Checked=False))
            if mode in ('server', 'device'):
                G.add_to(self.all_rows)
            names = sorted({r['System'] for r in self.all_rows}, key=C.system_rank)
            self.folders = names if now and len(names) == 1 else [ALL_SYSTEMS] + names if names else []
        else:
            self.folders = P.systems(self.target, mode)
        if not self.folders:
            app.message(self.m['none'], self.m['title'])
            return
        self.rows, self.state, self.orig, self.locked, self.sort = [], {}, {}, set(), ('', False)
        self.folder = None
        self.pending = None
        self.off = False   # the system shown is turned off for this device, and stays so
        self.by_hand, self.searched = False, []   # a heading was clicked; the words last searched for
        self.w = w = tk.Toplevel(app.root, bg=T['Back'])
        w.title(self.m['title'] if mode == 'strays' else self.m['title'] + (f': {self.device}' if self.device else '') if mode in ('device', 'remove') else
                f"{'Games on' if mode == 'games' else 'Missing on the server'} {RM.title(server)}" if self.remote else self.m['title'] + (f' ({self.device})' if self.device else ''))
        w.transient(parent if now else app.root)
        if now:
            w.title(f'{now[0].names.get(now[1], now[1])}: what goes to {now[0].who}')
        # (the lists of your own games show the cover of the one you click, where the screen has room for it)
        covers, wide = mode in ('export', 'device', 'remove', 'strays'), 980 if mode in ('device', 'remove', 'strays') else 900
        with_cover = wide + CV.Side.WIDE - 20
        w.geometry(f'{with_cover}x680' if covers and w.winfo_screenwidth() >= with_cover + 20 and w.winfo_screenheight() >= 760 else f'{wide}x620')
        w.minsize(700, 420)
        f = app.font
        tk.Label(w, text='Tick the games to send this time' if now else self.m['head'] + (f': {self.target}' if mode == 'missing' else f': {RM.title(server)}' if mode == 'server' else ''), font=app.look.big(11), fg=T['Gold'], bg=T['Back'], anchor='w').pack(fill='x', padx=12, pady=(10, 0))
        tk.Label(w, text=NOW_HELP if now else self.m['help'] + (f' {note}' if note else ''), font=f, fg=T['Muted'], bg=T['Back'], anchor='w', justify='left', wraplength=870).pack(fill='x', padx=12)
        self.later = tk.StringVar(value=LATER_CHOICES[0])
        self.later_orig = True
        if mode == 'export':
            row = tk.Frame(w, bg=T['Back'])
            row.pack(fill='x', padx=12, pady=(6, 0))
            tk.Label(row, text='Games added to the collection later:', font=f, fg=T['Text'], bg=T['Back']).pack(side='left')
            self.menu(row, self.later, LATER_CHOICES, lambda *_: self.update_status()).pack(side='left', padx=6)
            # the Devices tab's own switches, here where hacks are ticked: a ticked hack stays home while its switch is off
            self.hack_row = tk.Frame(w, bg=T['Back'])
            tk.Label(self.hack_row, text='Also send:', font=f, fg=T['Text'], bg=T['Back']).pack(side='left')
            self.hack_boxes = {}
            for k, v in (('added', app.send_added), ('folder', app.send_folder)):
                self.hack_boxes[k] = tk.Checkbutton(self.hack_row, text='', variable=v, font=f, fg=T['Text'], bg=T['Back'], selectcolor=T['Input'], activebackground=T['Back'],
                                                    activeforeground=T['Text'], bd=0, highlightthickness=0, command=self.on_hacks)
            self.hack_note = tk.Label(self.hack_row, text='', font=f, fg=T['Gold'], bg=T['Back'])
            app.look.talks(self.hack_note, wide=0)

        bar = tk.Frame(w, bg=T['Back'])
        bar.pack(fill='x', padx=12, pady=(8, 4))
        self.bar = bar
        tk.Label(bar, text='System', font=f, fg=T['Text'], bg=T['Back']).pack(side='left')
        last = app.get('ListSystem', '') if not self.remote else ALL_SYSTEMS
        self.sys_var = tk.StringVar(value=system if system in self.folders else last if last in self.folders else self.folders[0])
        self.menu(bar, self.sys_var, self.folders, self.on_system).pack(side='left', padx=(6, 16))
        tk.Label(bar, text='Search', font=f, fg=T['Text'], bg=T['Back']).pack(side='left')
        self.search = tk.StringVar()
        self.search_box = tk.Entry(bar, textvariable=self.search, font=f, bg=T['Input'], fg=T['Text'], insertbackground=T['Text'], relief='flat',
                                   highlightthickness=1, highlightbackground=T['Border'], highlightcolor=T['Gold'], width=34)
        self.search_box.pack(side='left', padx=(6, 2), ipady=3)
        app.button(bar, 'x', 0, 0, 24, 24, command=self.clear_search).pack(side='left', padx=(0, 16))
        self.kind = tk.StringVar(value=self.m['filters'][0])
        self.menu(bar, self.kind, self.m['filters'], lambda *_: self.refilter()).pack(side='left', padx=(0, 6))
        self.where = tk.StringVar(value=WHERE_FILTERS[0])
        self.genre, self.why = tk.StringVar(value=ALL_GENRES), tk.StringVar(value=ALL_REASONS)
        if self.view_only:
            self.menu(bar, self.where, WHERE_FILTERS[:1] + sorted({r['Where'] for r in self.all_rows}), lambda *_: self.refilter()).pack(side='left')
        if mode == 'missing':
            self.menu(bar, self.where, WHERE_FILTERS, lambda *_: self.refilter()).pack(side='left', padx=(0, 6))
        self.show = tk.StringVar(value='Ticked or not')
        if not self.view_only:
            self.menu(bar, self.show, ['Ticked or not', 'Ticked only', 'Not ticked'], lambda *_: self.refilter()).pack(side='left')

        style = ttk.Style(w)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        row = tk.Frame(w, bg=T['Back'])
        row.pack(fill='x', padx=12, pady=(0, 4))
        self.app.pick_style(w)
        self.region = tk.StringVar(value=ALL_REGIONS)
        tk.Label(row, text='Region', font=f, fg=T['Text'], bg=T['Back']).pack(side='left')
        self.region_box = ttk.Combobox(row, textvariable=self.region, state='readonly', style='Pick.TCombobox', font=f, width=16, height=20)
        self.region_box.pack(side='left', padx=(6, 16))
        self.region_box.bind('<<ComboboxSelected>>', lambda e: (self.region_box.selection_clear(), self.refilter()))
        if mode not in ('remove', 'strays'):
            tk.Label(row, text='Genre', font=f, fg=T['Text'], bg=T['Back']).pack(side='left')
            self.genre_box = ttk.Combobox(row, textvariable=self.genre, state='readonly', style='Pick.TCombobox', font=f, width=18, height=24)
            self.genre_box.pack(side='left', padx=(6, 16))
            self.genre_box.bind('<<ComboboxSelected>>', lambda e: (self.genre_box.selection_clear(), self.refilter()))
        if mode in ('device', 'remove'):
            tk.Label(row, text='Why', font=f, fg=T['Text'], bg=T['Back']).pack(side='left')
            self.why_box = ttk.Combobox(row, textvariable=self.why, state='readonly', style='Pick.TCombobox', font=f, width=30, height=20,
                                        values=[ALL_REASONS] + sorted({r['Reason'] for r in self.all_rows if r['Reason']}, key=str.upper))
            self.why_box.pack(side='left', padx=(6, 16))
            self.why_box.bind('<<ComboboxSelected>>', lambda e: (self.why_box.selection_clear(), self.refilter()))
        if mode == 'games':
            self.menu(row, self.where, WHERE_FILTERS[:1] + sorted({r['Where'] for r in self.all_rows}), lambda *_: self.refilter()).pack(side='left')
            self.rules = tk.StringVar(value='Any')
            self.menu(row, self.rules, RULE_FILTERS, lambda *_: self.refilter()).pack(side='left', padx=6)
            self.rules.set(RULE_FILTERS[0])
        style.configure('Pick.Treeview', background=T['Input'], fieldbackground=T['Input'], foreground=T['Text'], rowheight=22,
                        font=f, bordercolor=T['Border'], lightcolor=T['Border'], darkcolor=T['Border'], borderwidth=0)
        style.map('Pick.Treeview', background=[('selected', T['Border'])], foreground=[('selected', T['Text'])])
        style.configure('Pick.Treeview.Heading', background=T['Surface'], foreground=T['Gold'], font=app.head, relief='flat', bordercolor=T['Border'])
        style.map('Pick.Treeview.Heading', background=[('active', T['Border'])])
        style.configure('Pick.Vertical.TScrollbar', background=T['Surface'], troughcolor=T['Back'], bordercolor=T['Border'], arrowcolor=T['Muted'])

        mid = tk.Frame(w, bg=T['Back'])
        mid.pack(fill='both', expand=True, padx=12)
        self.cover = CV.Side(app, w, mid, with_cover - 60) if covers else None
        self.img_on, self.img_off = self.box(True), self.box(False)
        spec = [('game', 'Game', 280, True), ('region', 'Region', 100, False), ('genre', 'Genre', 165, False),
                ('type', 'You have it?' if mode == 'skipped' else 'Type', 100, False), ('info', self.m['info'], 220, True)]
        if mode == 'versions':
            spec = [(c, t, {'genre': 125, 'info': 290, 'game': 250}.get(c, width), grow) for c, t, width, grow in spec]
        if mode == 'missing':
            spec = [('game', 'Game', 210, True), ('region', 'Region', 76, False), ('genre', 'Genre', 130, False), ('year', 'Year', 48, False), ('rated', 'Rated', 58, False),
                    ('type', 'Type', 74, False), ('where', 'Where', 116, False), ('info', self.m['info'], 110, True)]
            self.server_button = app.button(row, 'Ask my servers', 0, 0, 180, 24, command=self.on_server)
            self.split = genrewin.split_icon(app, row, self.tell_servers)
            self.split.f.pack(side='right', fill='y', padx=(6, 0))
            self.server_button.pack(side='right', fill='y', ipadx=8)
            app.hover_tip(self.server_button, 'Whether one of your own servers has these games, so you can pull them from there.\nPick some in the list to ask for only those.')
            b = app.button(row, 'Add to wish list', 0, 0, 130, 24, command=self.on_wish)
            b.pack(side='right', fill='y', padx=6, ipadx=8)
            app.hover_tip(b, 'Puts the games you picked on your wish list, or takes them off again: a list of games you want to remember.\nNothing is downloaded, and a game goes off by itself once you have it.\nHold Ctrl or Shift to pick more than one. A star marks the games on it.')
        if self.view_only:
            spec = [('game', 'Game', 260, True), ('system', 'System', 110, False), ('region', 'Region', 80, False), ('genre', 'Genre', 110, False), ('type', 'Type', 75, False),
                    ('where', 'Where', 120, False), ('info', self.m['info'], 130, True)]
        if mode == 'games':
            spec = [('game', 'Game', 250, True), ('system', 'System', 120, False), ('region', 'Region', 80, False), ('genre', 'Genre', 155, False),
                    ('type', 'Type', 75, False), ('size', 'Size', 70, False), ('info', self.m['info'], 150, True)]
        if mode in ('device', 'remove'):
            spec = [('game', 'Game', 230, True), ('system', 'System', 115, False), ('region', 'Region', 80, False), ('kind', 'Type', 65, False),
                    ('size', 'Size', 65, False), ('type', 'On the device?' if mode == 'device' else 'Where else', 115, False), ('info', self.m['info'], 240, True)]
        if mode == 'strays':
            spec = [('game', 'Game', 230, True), ('system', 'System', 115, False), ('type', 'What it is', 145, False),
                    ('same', 'The one that stays', 180, True), ('info', self.m['info'], 240, True), ('size', 'Size', 60, False)]
            row.pack_forget()   # (regions: nobody knows them of such files)
        cols = tuple(s[0] for s in spec)
        self.tree = tv = ttk.Treeview(mid, columns=cols, show='headings' if self.view_only else 'tree headings', style='Pick.Treeview', selectmode='extended')
        tv.heading('#0', text='', command=lambda: self.sort_by('tick', True))
        tv.column('#0', width=36, minwidth=36, stretch=False)
        self.heads = {s[0]: s[1] for s in spec}
        for c, text, width, stretch in spec:
            tv.heading(c, text=text, anchor='w', command=lambda c=c: self.sort_by(c, True))
            tv.column(c, width=width, stretch=stretch, anchor='w')
        sb = ttk.Scrollbar(mid, orient='vertical', command=tv.yview, style='Pick.Vertical.TScrollbar')
        from .gridlines import Grid
        self.grid = Grid(app, tv, sb.set)
        sb.pack(side='right', fill='y')   # (first: the list must not push it out)
        tv.pack(side='left', fill='both', expand=True)
        tv.tag_configure('on', foreground=T['Good'])
        tv.tag_configure('locked', foreground=T['Muted'])

        foot = tk.Frame(w, bg=T['Back'])
        foot.pack(fill='x', padx=12, pady=10)
        self.status = tk.Label(foot, text='', font=f, fg=T['Muted'], bg=T['Back'], anchor='w')
        self.status.pack(side='left', fill='x', expand=True)
        app.look.talks(self.status)
        if now:
            buttons = (('Cancel', self.close, ''), ('OK', self.on_ok, 'primary'), ('Untick shown', lambda: self.set_shown(False), ''), ('Tick shown', lambda: self.set_shown(True), ''))
        if mode == 'remove':
            buttons = ((('Cancel', self.on_close, ''), ('Remove and copy', lambda: self.remove(True), 'primary'), ('Copy without removing', lambda: self.remove(False), '')) if copy else
                       (('Close', self.on_close, ''), ('Remove ticked', lambda: self.remove(True), 'primary')))
            buttons += (('Untick shown', lambda: self.set_shown(False), ''), ('Tick shown', lambda: self.set_shown(True), ''))
        if mode == 'strays':
            buttons = (('Close', self.on_close, ''), ('Move ticked out', self.move_strays, 'primary'), ('Untick shown', lambda: self.set_shown(False), ''), ('Tick shown', lambda: self.set_shown(True), ''))
        for text, cmd, kind in buttons if mode in ('remove', 'strays') or now else (('Close', self.on_close, ''), ('Get ticked games', self.get_ticked, 'primary'), ('Fetch again', self.fetch_again, ''), ('Untick shown', lambda: self.set_shown(False), ''),
                                ('Tick shown', lambda: self.set_shown(True), '')) if mode == 'games' else (('Close', self.on_close, ''), ('Fetch again', self.fetch_again, '')) if self.view_only else (('Close', self.on_close, ''), ('Save', self.on_save, 'primary'),
                                ('Untick shown', lambda: self.set_shown(False), ''), ('Tick shown', lambda: self.set_shown(True), ''), ('Remove games...', self.remove_games, ''), ('Look again', self.look_again, '')) if mode == 'device' else (('Close', self.on_close, ''), ('Save', self.on_save, 'primary'),
                                ('Untick shown', lambda: self.set_shown(False), ''), ('Tick shown', lambda: self.set_shown(True), '')):
            b = app.button(foot, text, 0, 0, 140 if text.startswith(('Get', 'Remove and', 'Copy')) else 100 if kind else 110, 28, kind=kind, command=cmd)
            b.pack(side='right', padx=(6, 0), ipady=3, ipadx=10)
            if text == 'Get ticked games':
                self.split = genrewin.split_icon(app, foot)
                self.split.f.pack(side='right', fill='y', padx=(6, 0))
            if text.startswith('Remove '):
                from . import gems
                gems.burning(app, b)

        tv.bind('<Button-1>', self.on_click)
        tv.bind('<Double-1>', lambda e: 'break')
        tv.bind('<space>', lambda e: (self.toggle(tv.selection()), 'break')[1])
        tv.bind('<Return>', lambda e: (self.toggle(tv.selection()), 'break')[1])
        self.search.trace_add('write', lambda *_: self.schedule())
        self.search_box.bind('<Down>', lambda e: self.into_list())
        self.search_box.bind('<Return>', lambda e: self.into_list())
        w.bind('<Control-f>', lambda e: self.search_box.focus_set())
        w.bind('<Escape>', lambda e: self.clear_search() if self.search.get() else self.on_close())
        w.protocol('WM_DELETE_WINDOW', self.on_close)
        self.load(self.sys_var.get())
        AN.RowTip(tv, lambda iid: iid in self.by_iid and AN.told(self.by_iid[iid].get('Also')))
        if not AN.ready():
            AN.start(w, self.named)
        if mode == 'missing':
            if system and any(r['Type'] == 'Licensed' for r in self.rows):
                self.kind.set('Licensed')   # (those are what the number in the table counts)
                if MY_REGIONS in self.region_box.cget('values'):
                    self.region.set(MY_REGIONS)
            self.sort_by('rated')
            tv.bind('<<TreeviewSelect>>', lambda e: self.tell_servers())
        if self.cover:
            tv.bind('<<TreeviewSelect>>', lambda e: self.show_cover())
        self.search_box.focus_set()
        w.grab_set()

    def also(self, r):
        """Its other names, and the sign when one of them is its English one (worked out once)."""
        if 'Also' not in r and AN.ready():
            got = [] if r['Type'] in ('Hack', 'Arcade') else AN.look(r.get('System') or os.path.basename(self.folder), r['Name'], r['Game'], region=r['Region'])
            r['Also'], r['Sign'] = ', '.join(got[1:]), AN.SIGN if got and got[0] else ''
        return r.get('Sign', '')

    def named(self):
        """The names are there now: they were still being read when the list was filled."""
        for iid, r in self.by_iid.items():
            r.pop('_hay', None)
            if self.also(r):
                self.tree.item(iid, values=self.values(r))
        if self.search.get():
            self.refilter()

    def show_cover(self):
        """The cover of the game that was picked last."""
        got, r = self.tree.selection(), self.by_iid.get(self.tree.focus())
        if not got or not r or self.tree.focus() not in got:
            return self.cover.clear()
        folder, rel = (r['Folder'], r['File']) if self.remote else (os.path.basename(self.folder), r['Name'])
        none = self.remote and not r.get('Folder')
        self.cover.show(lambda: '' if none else CV.find(self.target, folder, rel), r['Game'], r['Key'])

    # ------------------------------------------------------------------ widgets
    def menu(self, parent, var, values, command):
        T = self.app.theme
        m = self.app.tk.OptionMenu(parent, var, *values, command=command)
        m.configure(font=self.app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'], relief='flat',
                    highlightthickness=1, highlightbackground=T['Border'], bd=0)
        m['menu'].configure(font=self.app.font, bg=T['Input'], fg=T['Text'], activebackground=T['Border'], activeforeground=T['Text'])
        return m

    def box(self, on):
        """A 16x16 tick box: gold with a dark tick when ticked, an empty frame when not."""
        T = self.app.theme
        img = self.app.tk.PhotoImage(width=16, height=16)
        img.put(T['Input'], to=(0, 0, 16, 16))
        img.put(T['Gold'] if on else T['Muted'], to=(1, 1, 15, 15))
        img.put(T['Gold'] if on else T['Input'], to=(2, 2, 14, 14))
        if on:
            for x, y in ((3, 8), (4, 9), (5, 10), (6, 11), (7, 10), (8, 9), (9, 8), (10, 7), (11, 6), (12, 5)):
                img.put(T['Back'], to=(x, y - 1, x + 1, y + 1))
        return img

    # ------------------------------------------------------------------ data
    def load(self, name):
        if self.remote:
            self.folder = name
            self.rows = [dict(r, Checked=r['Key'] in self.ticks) for r in self.all_rows if name in (ALL_SYSTEMS, r['System'])]
            self.locked = {r['Key'] for r in self.rows if (r['Locked'] if self.mode == 'device' else self.mode == 'games' and r['Where'] == 'In your collection')}
            return self.fill()
        self.folder = os.path.join(self.target, name)
        self.exceptions = P.read_exceptions(C.O.keep_title_file)
        try:
            if self.mode == 'export':
                self.rows, self.later_orig = P.load_export(self.folder, self.device)
                self.later.set(LATER_CHOICES[0 if self.later_orig else 1])
            else:
                self.rows = P.load_missing(self.folder) if self.mode == 'missing' else AP.choices(self.folder) if self.mode == 'versions' else P.load_skipped(self.folder, self.exceptions)
        except (OSError, ValueError) as e:
            self.app.message(f'Could not read the list for {name}: {e}', self.m['title'], 'error')
            self.rows = []
        G.add_to(self.rows, name)
        if self.mode == 'missing':
            self.rate(name)
        lower = {e.lstrip('=').strip().lower() for e in self.exceptions}
        self.locked = {r['Key'] for r in self.rows if self.mode == 'skipped' and r['Checked'] and r['Key'] not in lower}
        self.fill()

    def fill(self):
        """Shows self.rows."""
        self.state = {r['Key']: r['Checked'] for r in self.rows}
        self.orig = dict(self.state)
        self.by_iid = {}
        there = {x for r in self.rows for x in self.regions_of(r)}
        order = self.region_order()
        mine = [MY_REGIONS] if self.mode == 'missing' and order and any(not self.my_region(r) for r in self.rows) else []   # (only when there are others too)
        self.region_box.configure(values=[ALL_REGIONS] + mine + sorted(there, key=lambda x: (order.index(x) if x in order else len(order), x.upper())))
        if self.region.get() not in there and self.region.get() not in mine:
            self.region.set(ALL_REGIONS)
        if self.mode not in ('remove', 'strays'):
            there = {g for r in self.rows for g in G.split(r['Genre'])}
            self.genre_box.configure(values=[ALL_GENRES] + [g for g in G.GENRES if g in there])
            if self.genre.get() not in there:
                self.genre.set(ALL_GENRES)
        self.show_sort()
        tv = self.tree
        tv.delete(*getattr(self, 'order', ()))
        for i, r in enumerate(self.rows):
            iid = str(i)
            self.by_iid[iid] = r
            tv.insert('', 'end', iid=iid, text='', image=self.img_on if self.state[r['Key']] else self.img_off, values=self.values(r), tags=self.tags(r))
        self.order = [str(i) for i in range(len(self.rows))]
        self.refilter()
        self.show_hacks()

    @staticmethod
    def regions_of(r):
        return [x for x in re.split(r',\s*', r['Region'] or '') if x and x not in ARCADE_FOLDERS]

    def my_region(self, r):
        """From one of your regions, or of no known region (as find_missing counts them)."""
        return not C.region_left_out(self.regions_of(r), self.region_order())

    def region_order(self):
        """Your regions, best first (Regions tab)."""
        return self.app.region_order() if hasattr(self.app, 'region_order') else []

    def values(self, r):
        v = self.columns_of(r)
        return (v[0] + self.also(r),) + v[1:]

    def columns_of(self, r):
        if self.view_only:
            return (r['Game'], r['System'], r['Region'], r['Genre'], r['Type'], r['Where'], r['Name'])
        if self.mode == 'strays':
            return (r['Game'], r['System'], r['Type'], os.path.splitext(r['Same'])[0], r['Why'], self.size(r['Size']))
        if self.mode == 'games':
            return (r['Game'], r['System'], r['Region'], r['Genre'], r['Type'], self.size(r['Size']), r['Rule'] or ('In your collection' if r['Key'] in self.locked else ''))
        if self.mode in ('device', 'remove'):
            return (r['Game'], r['System'], r['Region'], r['Kind'], self.size(r['Size']), r['Type'], r['Why'])
        if self.mode == 'missing':
            return (('\u2605 ' if r['Wish'] in self.wishes else '') + r['Game'], r['Region'], r['Genre'], r['Year'], r['Rated'], r['Type'],
                    f"{self.there[r['Wish']]} has it" if r['Wish'] in self.there else r['Where'], r['Name'] + (f" - a different game from your {r['Other']}" if r.get('Other') else ''))
        return (r['Game'], r['Region'], r['Genre'], r['Type'], r['Info'] if self.mode in ('skipped', 'versions') else r['Name'])

    # ------------------------------------------------------------------ missing games: how good they are, the wish list, your servers
    def rate(self, name):
        from . import nextup as N
        for r in self.rows:
            title = P.title_of((r['Game'] or r['Name']) + '.x') or r['Name']
            x = N._row(name, title, Name=r['Name'], Region=r['Region'], Type=r['Type'])
            e = N._entry(x)
            old = N._shipped_years(name).get(x['Key'].partition('/')[2]) if e and not e[6] else None
            r.update(Wish=x['Key'], Row=x, Year=(e[6] if e and e[6] else old[6] if old else '') or '', Rated=f'{e[1]:.1f}' if e and e[2] >= 3 else '', Score=N.score(e) if e and e[2] >= 3 else 0)
        self.find_wishes()

    def find_wishes(self):
        from . import nextup as N
        from . import remote as RM
        self.wishes, self.there = {N.key_of(x['System'], x['Game']) for x in N.read_wishes()}, {}
        for s, games in N.servers_with([r['Row'] for r in self.rows]):
            for g, _ in games:
                self.there.setdefault(g['Key'], RM.title(s))

    def picked(self):
        return [self.by_iid[i] for i in self.tree.selection() if i in self.by_iid]

    def show_again(self):
        self.find_wishes()
        for iid, r in self.by_iid.items():
            self.tree.item(iid, values=self.values(r))
        self.tell_servers()

    def on_wish(self):
        from . import nextup as N
        rows = {r['Wish']: r['Row'] for r in self.picked()}
        if not rows:
            self.status.configure(text='Pick a game in the list first.')
            return
        on = not all(k in self.wishes for k in rows)
        for k, x in rows.items():
            if on != (k in self.wishes):
                N.wish(x, on)
        self.show_again()
        n = len(rows)
        self.status.configure(text=(f"{'It is' if n == 1 else f'{n} games are'} on your wish list." if on else f"Off your wish list: {n} game{'' if n == 1 else 's'}."))

    def tell_servers(self):
        from . import nextup as N
        from . import remote as RM
        rows = self.picked() or [self.by_iid[i] for i in self.visible]
        self.has = N.servers_with(list({r['Wish']: r['Row'] for r in rows}.values()))
        self.server_button.configure(text=N.pull_text(self.has) if self.has else 'Ask my servers')
        self.app.enable(self.server_button, bool(self.has) or bool(RM.read_remotes()))

    def on_server(self):
        if not self.has:
            if self.app.ask_servers(self.w, self.m['title']):
                self.show_again()
                if not self.has:
                    self.status.configure(text='None of your servers has these.')
            return
        if self.app.busy:
            self.app.message('Something is running; wait for it to finish.', self.m['title'])
            return
        has = self.has
        self.on_close()
        if not self.w.winfo_exists():   # (unsaved ticks may have kept it open)
            self.app.get_from(has)

    # ------------------------------------------------------------------ games to export: the hacks
    def stays_home(self, r):
        """A hack of a kind this device doesn't get, ticked or not."""
        return self.mode == 'export' and bool(r['Hacks']) and not (self.app.send_added if r['Hacks'] == 'added' else self.app.send_folder).get()

    def show_hacks(self):
        """The row with the switches, in the systems that have hacks."""
        if self.mode != 'export':
            return
        n = {k: sum(1 for r in self.rows if r['Hacks'] == k) for k in self.hack_boxes}
        for k, c in self.hack_boxes.items():
            c.pack_forget()
            c.configure(text=f"Hacks I added ({n[k]})" if k == 'added' else f'The whole Hacks folder ({n[k]})')
            if n[k]:
                c.pack(side='left', padx=(8, 4))
        self.hack_note.pack_forget()
        self.hack_note.pack(side='left', padx=(10, 0))
        if any(n.values()):
            self.hack_row.pack(fill='x', padx=12, pady=(4, 0), before=self.bar)
        else:
            self.hack_row.pack_forget()
        self.say_hacks()

    def say_hacks(self):
        n = sum(1 for r in self.rows if self.state[r['Key']] and self.stays_home(r))
        self.hack_note.configure(text=f"{n} ticked hack{'s stay' if n != 1 else ' stays'} home" if n else '')

    def on_hacks(self):
        """A switch was clicked: it counts for the device at once, as on the Devices tab."""
        for iid, r in self.by_iid.items():
            if r['Hacks']:
                self.tree.item(iid, tags=self.tags(r))
        self.app.save_device_changes()
        self.app.save_settings()
        self.update_status()

    def tags(self, r):
        if self.mode == 'export' and self.stays_home(r):
            return ('locked',)   # (grey: it can be ticked, but doesn't go)
        return ('locked',) if r['Key'] in self.locked else ('on',) if self.state[r['Key']] else ()

    @staticmethod
    def size(n):
        n = int(n or 0)
        return f'{n / 1024 ** 3:.1f} GB' if n >= 1024 ** 3 else f'{max(n / 1024 ** 2, 0.1):.1f} MB'

    def later_on(self):
        return self.later.get() == LATER_CHOICES[0]

    def dirty(self):
        """How many changes are not saved yet."""
        if self.mode in ('games', 'remove', 'strays'):
            return 0   # (nothing to save: Get ticked games fetches them)
        if self.mode == 'device':
            return len(self.device_changes())
        return len(self.changes()) + (1 if self.mode == 'export' and self.later_on() != self.later_orig else 0)

    def on_ok(self):
        """Back to the window before an export, with these ticks."""
        self.now[0].take(self.now[1], self.ticks, {r['Key'] for r in self.all_rows})
        self.close()

    def device_changes(self):
        """The rows ticked or unticked, of every system."""
        return [r for r in self.all_rows if (r['Key'] in self.ticks) != r['Checked']]

    def changes(self):
        return [k for k, v in self.state.items() if v != self.orig.get(k)]

    # ------------------------------------------------------------------ filtering, keeping your place
    def schedule(self):
        if self.pending:
            self.w.after_cancel(self.pending)
        self.pending = self.w.after(90, self.refilter)

    def refilter(self):
        self.pending = None
        tv = self.tree
        keep = tv.focus() or (tv.selection()[0] if tv.selection() else '')
        terms = P.search_words(self.search.get())
        new, self.searched = terms != self.searched, terms
        kind = self.kind.get()
        where = self.where.get()
        show = self.show.get()
        region, genre = self.region.get(), self.genre.get()
        first = self.m['filters'][0]
        visible = []
        for iid in self.order:
            r = self.by_iid[iid]
            if kind != first and r['Type'] != kind:
                continue
            if genre != ALL_GENRES and genre not in G.split(r['Genre']):
                continue
            if self.mode == 'games' and self.rules.get() != RULE_FILTERS[0] and bool(r['Rule']) != (self.rules.get() == RULE_FILTERS[2]):
                continue
            if self.mode in ('device', 'remove') and self.why.get() not in (ALL_REASONS, r['Reason']):
                continue
            if region == MY_REGIONS:
                if not self.my_region(r):
                    continue
            elif region != ALL_REGIONS and region not in self.regions_of(r):
                continue
            if self.mode in ('missing', 'server', 'games') and where != WHERE_FILTERS[0] and r['Where'] != where:
                continue
            on = self.state[r['Key']]
            if (show == 'Ticked only' and not on) or (show == 'Not ticked' and on):
                continue
            if P.matches(r, terms):
                visible.append(iid)
        best = bool(terms) and not self.by_hand
        if best:   # (nearest to what was typed first; a heading clicked by hand decides instead)
            visible.sort(key=lambda iid: P.closeness(self.by_iid[iid], terms))
        self.show_sort(best)
        tv.set_children('', *visible)
        self.visible = visible
        if self.mode == 'missing':
            self.tell_servers()
        if keep and tv.exists(keep) and keep in set(visible) and not (new and terms):
            tv.see(keep)
        elif visible:
            tv.yview_moveto(0)
        if getattr(self, 'cover', None):
            self.show_cover()   # (the one that was picked may be hidden now)
        self.update_status()

    def clear_search(self):
        self.search.set('')
        self.refilter()
        self.search_box.focus_set()

    def into_list(self):
        tv = self.tree
        if self.visible:
            cur = tv.focus() if tv.focus() in set(self.visible) else self.visible[0]
            tv.focus_set()
            tv.focus(cur)
            tv.selection_set(cur)
            tv.see(cur)
        return 'break'

    def sort_by(self, col, by_hand=False):
        self.by_hand = by_hand
        if col == 'region':   # (your own regions first, in your order; the games of no known region last)
            order = [x.lower() for x in self.region_order()]

            def key(iid):
                r = self.by_iid[iid]
                mine = [order.index(x.lower()) for x in self.regions_of(r) if x.lower() in order]
                return (min(mine) if mine else len(order) if r['Region'] else len(order) + 1, r['Region'].upper(), r['Game'].upper())
        elif col == 'rated':   # (the best first, those nobody rated last)
            key = lambda iid: (-self.by_iid[iid]['Score'], self.by_iid[iid]['Game'].upper())
        elif col == 'tick':
            key = lambda iid: (not self.state[self.by_iid[iid]['Key']], self.by_iid[iid]['Game'].upper())
        else:
            field = {'game': 'Game', 'system': 'System', 'region': 'Region', 'type': 'Type', 'where': 'Where', 'genre': 'Genre', 'year': 'Year', 'size': 'Size', 'kind': 'Kind', 'same': 'Same',
                     'info': 'Info' if self.mode == 'skipped' else 'Rule' if self.mode == 'games' else 'Why' if self.mode in ('device', 'remove', 'strays') else 'Name'}[col]
            key = lambda iid: (int(self.by_iid[iid][field] or 0) if col == 'size' else C.system_rank(self.by_iid[iid][field]) if col == 'system' else self.by_iid[iid][field].upper(), self.by_iid[iid]['Game'].upper())
        rev = self.sort == (col, False)
        self.sort = (col, rev)
        self.order.sort(key=key, reverse=rev)
        self.show_sort()
        self.refilter()

    def show_sort(self, none=False):
        """An arrow on the heading the list is sorted by."""
        for c, text in self.heads.items():
            self.tree.heading(c, text=text + ((' \u25bc' if self.sort[1] else ' \u25b2') if c == self.sort[0] and not none else ''))

    # ------------------------------------------------------------------ ticking
    def on_click(self, e):
        tv = self.tree
        if tv.identify_region(e.x, e.y) not in ('cell', 'tree'):
            return None
        iid = tv.identify_row(e.y)
        if iid and tv.identify_column(e.x) == '#0':
            tv.focus(iid)
            tv.selection_set(iid)
            self.toggle([iid])
            return 'break'
        return None

    def toggle(self, iids):
        iids = [i for i in iids if i in self.by_iid]
        if not iids or self.view_only:
            return
        on = not all(self.state[self.by_iid[i]['Key']] for i in iids)
        self.set_rows(iids, on)

    def set_rows(self, iids, on):
        locked = 0
        for iid in iids:
            r = self.by_iid[iid]
            if r['Key'] in self.locked:
                locked += 1
                continue
            self.state[r['Key']] = on
            (self.ticks.add if on else self.ticks.discard)(r['Key'])
            self.tree.item(iid, image=self.img_on if on else self.img_off, tags=self.tags(r))
        self.update_status()
        if locked and self.mode == 'device' and locked == len(iids):
            self.status.configure(text=self.by_iid[iids[0]]['Why'] + ": can't be ticked")
        elif locked and self.mode not in ('games', 'device'):
            self.status.configure(text=self.status.cget('text') + f'   ({locked} kept by a wider name on your always-keep list: change it there)')
        elif self.mode == 'skipped' and on:
            # exceptions match whole words: ticking 'Baseball' keeps every game with Baseball in its name
            picked = [self.by_iid[i]['Game'] for i in iids]
            also = [r['Game'] for r in self.rows if not self.state[r['Key']] and P.covered_by(r['Game'], picked)]
            if also:
                more = f' and {len(also) - 3} more' if len(also) > 3 else ''
                self.status.configure(text=f"Note: this also keeps {', '.join(also[:3])}{more} (a name on the list keeps every game with those words)",
                                      fg=self.app.theme['Info'])
        if self.show.get() != 'Ticked or not':
            self.schedule()

    def set_shown(self, on):
        self.set_rows(list(self.visible), on)

    def update_status(self):
        if self.view_only:
            mine = sum(1 for i in self.visible if self.by_iid[i]['Where'] == 'In your collection')
            self.status.configure(text=f'Showing {len(self.visible)} of {len(self.rows)}   |   {mine} of them in your collection')
            return
        if self.mode in ('games', 'remove', 'strays'):
            size = sum(int(r['Size'] or 0) for r in self.all_rows if r['Key'] in self.ticks)
            self.status.configure(text=f'Showing {len(self.visible)} of {len(self.rows)}   |   {len(self.ticks)} ticked' + (f' ({self.size(size)})' if self.ticks else ''),
                                  fg=self.app.theme['Gold'] if self.ticks else self.app.theme['Muted'])
            return
        ticked = sum(1 for v in self.state.values() if v)
        changed = self.dirty()
        if self.mode == 'export':
            self.say_hacks()
        s = f'Showing {len(self.visible)} of {len(self.rows)}   |   {ticked} ticked'
        if self.mode == 'device':
            there = sum(1 for r in self.rows if r['Type'] == 'On the device')
            s = f'Showing {len(self.visible)} of {len(self.rows)}   |   {there} on the device'
        if changed:
            s += f'   |   {changed} change{"s" if changed != 1 else ""}' + ('' if self.now else ' not saved')
        self.status.configure(text=s, fg=self.app.theme['Gold'] if changed else self.app.theme['Muted'])

    # ------------------------------------------------------------------ saving
    def save(self):
        ch = self.changes()
        if not self.dirty():
            return True
        try:
            if self.mode == 'device':
                ch = self.device_changes()
                P.save_device_choices(self.target, self.device, [(r['Folder'], r['File'], r['Key'] in self.ticks, bool(r['Rule'])) for r in ch])
                for r in ch:
                    r['Checked'] = r['Key'] in self.ticks
            elif self.mode == 'export':
                P.save_picks(self.folder, [dict(r, Checked=self.state[r['Key']]) for r in self.rows], self.later_on(), self.device)
                self.later_orig = self.later_on()
            elif self.mode == 'missing':
                P.save_missing(self.folder, {k for k, v in self.state.items() if v})
            elif self.mode == 'versions':
                AP.save(self.rows, self.state)
            else:
                rows = {r['Key']: r for r in self.rows}
                add = [rows[k]['Game'] for k in ch if self.state[k]]
                remove = [rows[k]['Game'] for k in ch if not self.state[k]]
                P.save_exceptions(C.O.keep_title_file, add, remove)
        except PermissionError:
            self.app.message('The file is open in another program (a spreadsheet?). Close it there and save again.', self.m['title'], 'warning')
            return False
        except OSError as e:
            self.app.message(f'Could not save: {e}', self.m['title'], 'error')
            return False
        from .badges import add, earn
        add('curator', sum(self.state[k] != self.orig.get(k) for k in self.state), 100)
        earn('handpicked' if self.mode == 'device' or self.mode == 'export' and self.device else 'picky')
        self.orig = dict(self.state)
        self.update_status()
        if self.mode == 'export':
            self.ask_turn_on()
        return True

    def ask_turn_on(self):
        """Games were ticked of a system this device doesn't get (Device rules...): none of them would go. Turn it on?"""
        from . import export_roms as E
        from .gui import DEVICE_NAMES
        on, kind, folder = self.app.dev_choice['Systems'], self.app.device.get(), os.path.basename(self.folder)
        self.off = False
        if not on:   # (it gets the systems ticked for runs)
            return
        off = E.picked_but_off(self.target, self.device, on, lambda s: kind.startswith('Generic') or kind not in E.DEVICES or E.target_of(s, kind, None), folder,
                               [r['Name'] for r in self.rows if self.state[r['Key']]])
        if not off:
            return
        from . import askwin as messagebox
        n, who = sum(x for _, x in off), self.device or 'this device'
        if messagebox.askyesno(self.m['title'], f"{folder} is turned off for {who}, so {'the game' if n == 1 else f'none of the {n:,} games'} you ticked {'does not go' if n == 1 else 'go'} there.\n\n"
                               f'Turn {folder} on for {who}? (You find this under Device rules..., on the Devices tab.)', parent=self.w):
            add = {x for name, _ in off for x in next((g for g in DEVICE_NAMES.values() if name in g), [name])}
            self.app.turn_on_systems([s['Name'] for s in E.LAYOUT if s['Name'] in on or s['Name'] in add])
        else:
            self.off = True

    def ask_save(self):
        """True to go on (saved or not wanted), False to stay."""
        if not self.dirty():
            return True
        from . import askwin as messagebox
        if self.now:
            ans = messagebox.askyesnocancel(self.m['title'], 'Use the changes you made here for this export?', parent=self.w)
            if ans:
                self.on_ok()
                return False   # (closed already)
            return ans is not None
        ans = messagebox.askyesnocancel(self.m['title'], f"Save your changes to {(self.device or 'this device') if self.mode == 'device' else os.path.basename(self.folder)} first?", parent=self.w)
        if ans is None:
            return False
        return self.save() if ans else True

    def on_system(self, name):
        if self.folder and name == (self.folder if self.remote else os.path.basename(self.folder)):
            return
        if self.mode != 'device' and not self.ask_save():   # (the device's ticks are kept together, for every system)
            self.sys_var.set(os.path.basename(self.folder))
            return
        if not self.remote:
            self.app.settings['ListSystem'] = name
        self.sort, self.by_hand = ('', False), False
        self.load(name)

    def on_save(self):
        if self.mode == 'device':
            ch = self.device_changes()
            more, less = sum(1 for r in ch if not r['Checked']), sum(1 for r in ch if r['Checked'])
            if self.save():
                self.status.configure(text=f'Saved: {more} more and {less} fewer. Press Export now to copy them.' if ch else 'Nothing changed.', fg=self.app.theme['Good'])
            return
        newly = [k for k in self.changes() if self.state[k]]
        if not self.save():
            return
        ticked = sum(1 for v in self.state.values() if v)
        if self.mode == 'export':
            home = sum(1 for r in self.rows if self.state[r['Key']] and self.stays_home(r))
            msg = (f'Saved, but {os.path.basename(self.folder)} is off for this device, so none of it goes there.' if self.off else
                   f'Saved: all {ticked} games are exported.' if ticked == len(self.rows) and self.later_on() and not home
                   else f'Saved: {ticked - home} of {len(self.rows)} games go to the device.')
        else:
            msg = f"Saved: {ticked} ticked, {'marked X in the missing list' if self.mode == 'missing' else 'kept beside the one you have' if self.mode == 'versions' else 'on your always-keep list'}."
        self.status.configure(text=msg, fg=self.app.theme['Gold' if self.off else 'Good'])
        if self.mode in ('missing', 'versions') and newly and not (self.app.runner and self.app.runner.running) and self.app.acq.get().strip():
            from . import askwin as messagebox
            if messagebox.askyesno(self.m['title'], f'Add the games you ticked from the folders with games you got now?\n\n'
                                   'Only games whose files are there are added; the rest stay ticked for later.', parent=self.w):
                self.close()
                self.app.on_add_acquired()

    def on_close(self):
        if self.ask_save():
            self.close()

    def look_again(self):
        if self.ask_save():
            self.close()
            self.app.on_device_list()

    def remove_games(self):
        """Remove games...: those on the device that no longer go there."""
        changed = self.dirty()
        if self.ask_save():
            self.close()
            self.app.on_remove_games(look=bool(changed))

    def remove(self, them):
        """Remove ticked, Remove and copy; Copy without removing (them False)."""
        rows = [r for r in self.all_rows if r['Key'] in self.ticks] if them else []
        if them and not rows and not self.copy:
            self.app.message('Tick the games to remove first.', self.m['title'])
            return
        if rows:
            from . import askwin as messagebox
            only = sum(1 for r in rows if r['Type'] == 'Only on the device')
            one = len(rows) == 1
            text = f"Remove {'this game' if one else f'these {len(rows)} games'} from the device?\n\n"
            text += ('Your collection does not have ' + ('it' if one else 'any of them' if only == len(rows) else f'{only} of them') + ', so '
                     + ('that one is' if only == 1 else 'those are') + ' gone for good.') if only else 'Your collection keeps ' + ('it.' if one else 'them.')
            if not messagebox.askyesno(self.m['title'], text, parent=self.w, icon='warning' if only else 'question', default='no' if only else 'yes'):
                return
        self.close()
        self.app.remove_and_copy([[r['System'], r['File'], r['There']] for r in rows], self.copy)

    def move_strays(self):
        """Move ticked out: a run of its own, so Rewind can take it back."""
        rows = [r for r in self.all_rows if r['Key'] in self.ticks]
        if not rows:
            self.app.message('Tick the files to move out first.', self.m['title'])
            return
        self.close()
        self.app.move_strays([[r['System'], r['File']] for r in rows])

    def fetch_again(self):
        self.close()
        (self.app.server_games if self.mode == 'games' else self.app.server_missing)(self.server, self.parent)

    def get_ticked(self):
        files = [f"{r['System']}/{p}" for r in self.all_rows if r['Key'] in self.ticks for p in r['Files'].split('|')]
        if not files:
            self.app.message('Tick the games you want first.', self.m['title'])
            return
        self.close()
        if self.parent is not None and self.parent.winfo_exists():
            self.parent.destroy()   # the log shows what happens
        self.app.get_games(self.server, files)

    def close(self):
        if not self.remote:
            self.app.settings['ListSystem'] = self.sys_var.get()
        self.w.grab_release()
        self.w.destroy()
        if self.now and self.now[0].w.winfo_exists():
            self.now[0].w.grab_set()
            self.now[0].w.lift()
