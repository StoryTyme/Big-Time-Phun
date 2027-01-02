"""gui: the window for the ROM tools.

Pick the folders to scan, the target for the finished collection, every rule and step with check
boxes, then Preview (a dry run) or Make it Boffo! (the run). It runs 'romtools update' (and 'romtools wipe') and shows their
output; the Log tab shows the exact command. Your choices are saved in gui-settings.json, among
your own files.

  --create-shortcut   add a launcher (Linux: your applications menu; Windows: the desktop) and exit
"""

if __name__ == '__main__' and not __package__:
    # opened directly (double-clicked): load it as part of the romtools package
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    __package__ = 'romtools'
    import romtools  # noqa: F401

import argparse
import json
import os
import queue
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

from . import __version__, read_version
from . import askwin
from . import awake
from . import vouchwin
from . import wintips
from . import badges as BD
from . import common as C
from . import gems
from . import logwin
from . import look
from . import news
from . import overall
from . import winfit
from . import picklists as P
from . import portable as PT
from . import rewindwin as RWW
from . import apart as AP
from . import rollup
from . import selfupdate as SU
from . import slow
from . import coffee, eyes, watchowin
from . import copylist
from . import trophies
from .music import Music

TITLE = "Kid-Boffo's ROM Utilities"
RELEASES_URL = 'https://github.com/StoryTyme/Big-Time-Phun/releases'
RELEASES_API = 'https://api.github.com/repos/StoryTyme/Big-Time-Phun/releases?per_page=30'
HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = C.user_file('gui-settings.json')
NOT_SAVED = '(not saved)'   # the saved-devices list when none is picked
POSTER = os.path.join(C.TOOLS_DIR, 'assets', 'kc_1_gui.png')
ICON = os.path.join(C.TOOLS_DIR, 'assets', 'kc_1_icon.png')
CUSTOM_PICTURE = C.user_file('custom-picture.png')   # the picture you picked for the window (not in git)
PICTURE_MAX = (2000, 1200)   # a picked picture is stored no bigger than this
# what a run says when a server didn't take the password
REFUSED = re.compile('refused the login|wants its internet password')
SYSTEM_LIST = {'NES': 'NES / Famicom', 'SNES': 'Super Nintendo', 'GB': 'Game Boy', 'GBC': 'Game Boy Color',
               'GBA': 'Game Boy Advance', 'MD': 'Genesis / Mega Drive / 32X', 'N64': 'Nintendo 64', 'PCE': 'TurboGrafx-16',
               'WSC': 'WonderSwan (Color)', 'NDS': 'Nintendo DS', '3DS': 'Nintendo 3DS', 'LYNX': 'Atari Lynx', 'A2600': 'Atari 2600', 'A5200': 'Atari 5200', 'GG': 'Game Gear',
               'SMS': 'Master System', 'SG1000': 'SG-1000', 'A7800': 'Atari 7800', 'COLECO': 'ColecoVision', 'INTV': 'Intellivision', 'VECTREX': 'Vectrex', 'CHANF': 'Channel F', 'POKEMINI': 'Pokemon Mini',
               'C64': 'Commodore 64', 'MSX': 'MSX / MSX2', 'JAGUAR': 'Atari Jaguar', 'AMIGA': 'Amiga', 'PICO8': 'PICO-8', 'TIC80': 'TIC-80', 'VB': 'Virtual Boy', 'NGP': 'Neo Geo Pocket (Color)', 'PS1': 'PlayStation', 'PS2': 'PlayStation 2', 'PSP': 'PlayStation Portable', 'SAT': 'Saturn',
               'DC': 'Dreamcast', 'PCECD': 'TurboGrafx-CD', 'SCD': 'Sega CD / Mega-CD', '3DO': '3DO', 'NGCD': 'Neo Geo CD', 'GC': 'GameCube', 'ARCADE': 'Arcade (FBNeo / MAME)'}
SYSTEM_LIST = dict(sorted(SYSTEM_LIST.items(), key=lambda x: C.system_rank(x[0])))   # (by maker, the oldest first)
# a system's names in an export, where they are not its own (export_roms.LAYOUT)
EXPORT_NAMES = {'MD': ['MD', '32X'], 'PCE': ['PCE', 'SGX'], 'MSX': ['MSX', 'MSX2'], 'ARCADE': list(C.ARCADE_PARTS)}
# The same for a device, where the Atomiswave and the Naomi are systems of their own: small handhelds that run the other arcade games can't run it
RATED_LIST = {s: n for s, n in SYSTEM_LIST.items() if s not in C.NO_RATINGS}   # the systems that can have a top 50
DEVICE_LIST = {**SYSTEM_LIST, 'NAOMI': 'Naomi (arcade)', 'NAOMI2': 'Naomi 2 (arcade)', 'ATOMISWAVE': 'Atomiswave (arcade)'}
DEVICE_NAMES = {**EXPORT_NAMES, 'ARCADE': ['FBNEO', 'MAME'], 'ATOMISWAVE': ['ATOMISWAVE'], 'NAOMI': ['NAOMI'], 'NAOMI2': ['NAOMI2']}
# the kinds of games a device can be spared (export_rules.KINDS): name, tooltip
DEVICE_KINDS = {'board': ('Board, card, casino', 'Chess, mahjong, solitaire, slot machines and the like.'), 'puzzle': ('Puzzle games', 'Tetris and other block, match and logic games.'), 'quiz': ('Quiz and trivia', 'Question-and-answer games, and TV quizzes.'), 'racing': ('Racing games', 'Kart and combat racers stay.'),
                'educational': ('Learning games', 'Games made to teach: maths, typing, reading.'), 'sports': ('Sports games', 'Arcade and character sports stay.'),
                'hardware': ('Needs extra hardware', 'Light gun, Power Pad, R.O.B., microphone...'), 'multipacks': ('Multi-game carts', 'When you have each game, and bootleg N-in-1s.'),
                'translations': ('Fan translations', 'Japanese games that fans put into English.'), 'prototypes': ('Prototypes and betas', 'Unfinished versions, also of games that never came out.'), 'unlicensed': ('Unlicensed games', "Games sold without the console maker's approval."), 'homebrew': ('Homebrew', "New games made by fans and small makers, mostly long after the console's time."),
                'regions': ('Other regions', 'Games released in none of the regions ticked on the Regions tab.')}
# shorter names for the Collection tab's columns of systems
SYSTEM_SHORT = {'MD': 'Genesis / 32X', 'NGP': 'Neo Geo Pocket', 'PSP': 'PSP', 'ARCADE': 'Arcade', 'WSC': 'WonderSwan',
                'GBA': 'GB Advance', 'GBC': 'Game Boy Color', 'PS2': 'PlayStation 2', 'PCECD': 'TurboGrafx-CD', 'SCD': 'Sega CD'}
CATEGORY_SWITCHES = {'DropBoard': 'Board, card and casino games', 'DropPuzzle': 'Puzzle games', 'DropQuiz': 'Quiz and trivia games',
                     'DropRacing': 'Racing games (kart and combat racers stay)', 'DropEducational': 'Learning games',
                     'DropSports': 'Sports games (arcade and character sports stay)',
                     'DropHardware': 'Games that need extra hardware (light gun, Power Pad, R.O.B., mic...)', 'DropMultiPacks': 'Multi-game carts: when you have each game, and bootleg N-in-1s'}
OTHER_SWITCHES = {'DropHacks': 'Fan hacks', 'DropTranslations': 'Fan translations (keep the original game)',
                  'DropPrototypes': 'Prototypes, betas, preproduction discs', 'DropUnlicensed': 'Unlicensed games',
                  'DropHomebrew': 'Homebrew (also skips homebrew downloads)'}
RULE_TIPS = {'DropBoard': 'Chess, mahjong, solitaire, slot machines and the like.', 'DropPuzzle': 'Tetris and other block, match and logic games.',
             'DropQuiz': 'Question-and-answer games, and TV quizzes.', 'DropRacing': 'Car, bike and boat racing. Kart racers and those where you fight stay in.',
             'DropEducational': 'Games made to teach: maths, typing, reading.', 'DropSports': 'Football, golf, basketball and so on. Arcade-style and character sports stay in.',
             'DropHardware': 'Games you can\'t play with a normal controller alone.',
             'DropMultiPacks': 'Several games on one cartridge: left out when your collection has each of them on its own. Bootleg N-in-1 carts always.',
             'DropHacks': 'Released games that fans changed: new levels, new graphics. Unticked, they go in a Hacks folder of their own.',
             'DropTranslations': 'Japanese games that fans put into English. Ticked, you get the original instead.',
             'DropPrototypes': 'Unfinished versions, also of games that never came out.', 'DropUnlicensed': 'Games sold without the console maker\'s approval.',
             'DropHomebrew': 'New games made by fans and small makers, mostly long after the console\'s time.'}
# colours, to match the poster
# The music shipped with the tools (assets/music.mp3): credited on the music button's tooltip while it is the one there
MUSIC_SIZE = 3976404
MUSIC_CREDIT = 'Sabrepulse - Famicom Connection'


def music_tip():
    """The music button's tooltip: the track's credit (CC BY-NC 4.0) when the shipped music plays."""
    tip = 'Background music: click to turn it off or on. Remembered for next time.'
    try:
        if os.path.getsize(os.path.join(C.TOOLS_DIR, 'assets', 'music.mp3')) == MUSIC_SIZE:
            return f'{MUSIC_CREDIT}  (CC BY-NC 4.0)\n{tip}'
    except OSError:
        pass
    return tip


class Tooltip:
    """A small note shown while the mouse rests on a widget, in the colours of the window. text: a string, or a list of lines; a line can be
    (sign, text) with a gem's state, 'shades', or the name of a colour of the look, which is then drawn in front of it instead of named."""
    font = None   # (App gives it the look's)

    def __init__(self, widget, text, above=False, wait=500):
        self.widget, self.text, self.above, self.wait, self.win, self.job = widget, text, above, wait, None, None
        widget.has_tip = True   # (wintips.py leaves it alone)
        widget.bind('<Enter>', self.later, add='+')
        widget.bind('<Leave>', self.hide, add='+')
        widget.bind('<ButtonPress>', self.hide, add='+')
        widget.bind('<Destroy>', self.hide, add='+')

    def later(self, _=None):
        self.hide()
        self.job = self.widget.after(self.wait, self.show)

    def show(self):
        import tkinter as tk
        self.job = None
        if self.win or not self.text:
            return
        self.win = w = tk.Toplevel(self.widget, bg=THEME['Border'])
        w.withdraw()
        w.wm_overrideredirect(True)
        f = tk.Frame(w, bg=THEME['Surface'], padx=7, pady=4)
        f.pack(padx=1, pady=1)
        for line in [self.text] if isinstance(self.text, str) else self.text:
            sign, text = (None, line) if isinstance(line, str) else line
            row = tk.Frame(f, bg=THEME['Surface'])
            row.pack(anchor='w', fill='x')
            if sign is not None:
                c = tk.Canvas(row, width=20, height=13, bg=THEME['Surface'], bd=0, highlightthickness=0)
                c.pack(side='left', anchor='n', pady=(2, 0))
                gems.sign(c, sign, THEME)
            tk.Label(row, text=text, font=self.font, justify='left', bg=THEME['Surface'], fg=THEME['Text'], bd=0, padx=0, pady=0, wraplength=640).pack(side='left')
        w.update_idletasks()
        x, y, high = self.widget.winfo_rootx(), self.widget.winfo_rooty(), self.widget.winfo_height()
        below = y + high + 4
        if self.above or y < w.winfo_screenheight() < below + w.winfo_reqheight():   # (no room under it)
            below = y - w.winfo_reqheight() - 4
        x = max(w.winfo_vrootx(), min(x, w.winfo_vrootx() + max(w.winfo_vrootwidth(), w.winfo_screenwidth()) - w.winfo_reqwidth() - 4))
        w.wm_geometry(f'+{x}+{below}')
        w.deiconify()

    def hide(self, _=None):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.win:
            self.win.destroy()
            self.win = None


BUILD_TABS = ('Collection', 'Rules', 'Regions')   # those with Preview and Run
ROW = {'plan': (10, 521, 70, 40), 'run': (86, 521, 105, 40), 'stop': (197, 521, 51, 40), 'mine': (254, 521, 116, 40),
       'open': (376, 521, 111, 40), 'wipe': (493, 521, 137, 40)}   # their buttons: x, y, width, height (the same room beside every name)
PANEL, PAGE = 640, 620   # how wide the part beside the picture is, and a tab in it
DRAWN = 554   # the tabs are laid out for this width; App.widen spreads what is on them over PAGE
MINE_TIP = 'The games your own collection (this computer) is missing, by system. Tick the ones to add.'
THEME = dict(look.COLORS[look.NAMES[0]])   # (App puts the chosen look's colours in it, before anything is drawn)


def flag(name):
    """'DropMultiPacks' -> '--drop-multipacks' (the option of a switch as gui-settings.json names it)."""
    return '--' + re.sub(r'(?<=[a-z])(?=[A-Z])', '-', name).lower().replace('multi-packs', 'multipacks')


def romtools_cmd():
    return [sys.executable, '-u', '-m', 'romtools']


# The Settings tab's "Games worked on at once" choices (--threads)
THREADS_AUTO, THREADS_MAX = 'Automatic', 'As many as possible'
THREAD_CHOICES = [THREADS_AUTO, '1', '2', '4', '8', THREADS_MAX]


def tool_env():
    env = dict(os.environ)
    parent = os.path.dirname(HERE)
    env['PYTHONPATH'] = parent + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    env['PYTHONUNBUFFERED'] = '1'
    return env


def short_path(path, n=46):
    """A long path with its middle left out, for a label."""
    return path if len(path) <= n else path[:12] + '...' + path[15 - n:]


def open_path(path):
    if C.IS_WINDOWS:
        os.startfile(path)
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', path])
    else:
        subprocess.Popen(['xdg-open', path])


def show_folder(app, path, pick=''):
    """A folder in the Files window, with one thing in it picked out."""
    from . import fileswin
    fileswin.show(app, path, pick)


SHORTCUT = '' if sys.platform == 'darwin' else 'Add to desktop' if C.IS_WINDOWS else 'Add to menu'   # (its button; '': can't be made there)


def create_shortcut():
    """The command (--create-shortcut)."""
    print(add_shortcut())
    return 0


def shortcut_path():
    """Where add_shortcut puts it."""
    if not C.IS_WINDOWS:
        return os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'applications', 'kid-boffo-rom-utilities.desktop')
    import ctypes
    b = ctypes.create_unicode_buffer(300)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, b) or not b.value:   # (the desktop, also when OneDrive keeps it)
        raise OSError('Windows did not say where your desktop is')
    return os.path.join(b.value, f'{TITLE}.lnk')


def add_shortcut():
    """Windows: on the desktop. Linux: in the applications menu. Returns what was done, in words; raises OSError."""
    script = os.path.join(os.path.dirname(HERE), 'romtools.py')
    if C.IS_WINDOWS:
        pyw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
        exe = pyw if os.path.exists(pyw) else sys.executable
        ico = os.path.join(C.TOOLS_DIR, 'assets', 'kc_1.ico')
        there = shortcut_path()
        exe, script, ico, here, lnk = (x.replace("'", "''") for x in (exe, script, ico, C.TOOLS_DIR, there))
        ps = (f"$ErrorActionPreference = 'Stop'; $s = (New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}'); $s.TargetPath = '{exe}'; $s.Arguments = '\"{script}\" gui'; "
              f"$s.WorkingDirectory = '{here}'; " + (f"$s.IconLocation = '{ico},0'; " if os.path.exists(ico.replace("''", "'")) else '') + "$s.Save()")
        try:
            r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True, errors='replace', stdin=subprocess.DEVNULL, timeout=60)
        except subprocess.TimeoutExpired:
            raise OSError('Windows did not answer') from None
        if r.returncode:
            raise OSError((r.stderr.strip().splitlines() or ['Windows gave no reason'])[0])
        old = there[:-len('.lnk')] + ' (Python).lnk'   # (what the command made before 2.18.0)
        if os.path.exists(old):
            os.remove(old)
        return f'It is on your desktop: {TITLE}.'
    if sys.platform == 'darwin':
        return f'On macOS, run it with:  python3 "{script}" gui   (or make an Automator app that runs that).'
    path = shortcut_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)

    def quoted(p):   # (these files have rules of their own: double quotes, and two backslashes for one)
        return '"' + re.sub(r'(["`$\\])', r'\\\1', p).replace('\\', '\\\\').replace('%', '%%') + '"'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f'[Desktop Entry]\nType=Application\nName={TITLE}\nComment=Build and update your ROM collection\n'
                f'Exec={quoted(sys.executable)} {quoted(script)} gui\nIcon={ICON}\nTerminal=false\nCategories=Game;\n')
    os.chmod(path, 0o755)
    return f'It is in your applications menu now, under Games: {TITLE}. ({path})'


def version_number(v):
    return tuple(int(x) for x in re.findall(r'\d+', v)[:3])


release_rest = 0


def newest_release():
    """The newest published version of these tools (1.15.0), or '' when GitHub can't be asked (release_rest: when it is over its hourly limit,
    the time to ask again)."""
    global release_rest
    release_rest = 0
    try:
        q = urllib.request.Request(RELEASES_API, headers={'User-Agent': 'romtools', 'Accept': 'application/vnd.github+json'})
        with urllib.request.urlopen(q, timeout=15) as f:
            tags = [r['tag_name'][6:] for r in json.load(f) if r['tag_name'].startswith('roms-v') and not r['draft'] and not r['prerelease']]
        return max(tags, key=version_number, default='')
    except (OSError, ValueError, KeyError, TypeError) as e:
        release_rest = SU.rest(e)
        return ''


class Runner:
    """One romtools command in a process of its own; its output lines arrive in a queue."""
    def __init__(self, args, extra_env=None, guard=False):
        """guard: the command stops by itself when this window goes away, or when end() is called (host --stdin-guard)."""
        self.lines = queue.Queue()
        kw = {'stdin': subprocess.PIPE} if guard else {}
        if C.IS_WINDOWS:
            kw['creationflags'] = 0x08000000   # no console window
        else:
            kw['start_new_session'] = True     # so Stop can end the whole group
        env = tool_env()
        env.update(extra_env or {})
        self.p = subprocess.Popen(romtools_cmd() + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                                  text=True, encoding='utf-8', errors='replace', bufsize=1, **kw)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.lines.put(line.rstrip('\r\n'))

    @property
    def running(self):
        return self.p.poll() is None

    def end(self, wait=8):
        """Lets a guarded command stop in its own time; ends it when it does not."""
        try:
            self.p.stdin.close()
            self.p.wait(wait)
        except (OSError, subprocess.TimeoutExpired):
            self.kill()

    def kill(self):
        if not self.running:
            return
        if C.IS_WINDOWS:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(self.p.pid)], capture_output=True, creationflags=0x08000000)
        else:
            try:
                os.killpg(self.p.pid, signal.SIGTERM)
            except OSError:
                self.p.kill()


def arcade_count(folder):
    """How many arcade games are in the Arcade folder: its zips, without the files that only help others start."""
    try:
        helpers = {os.path.normcase(os.path.basename(r.get('Output') or '')) for r in C.read_csv(os.path.join(folder, '_cleanup report.csv')) if (r.get('Genre') or '').upper() == 'BIOS'}
        return sum(f.lower().endswith('.zip') and os.path.normcase(f) not in helpers for e in os.scandir(folder) if e.is_dir() for f in os.listdir(e.path))
    except (OSError, ValueError, KeyError):
        return 0


class App:
    def __init__(self):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.theme = THEME
        self.settings = {}
        try:
            with open(SETTINGS_PATH, encoding='utf-8-sig') as f:
                self.settings = json.load(f)
        except (OSError, ValueError):
            pass
        for k in C.PATH_SETTINGS:   # (on a drive that has another letter here)
            v = self.settings.get(k)
            if isinstance(v, str) and v:
                self.settings[k] = '; '.join(C.found_again(p.strip()) for p in v.split(';') if p.strip())
            elif isinstance(v, list):
                self.settings[k] = [C.found_again(p) for p in v if isinstance(p, str)]
        self.look_name = look.chosen(self.settings)
        THEME.update(look.COLORS[self.look_name])
        gems.TICK.update(edge=THEME['Muted'], box=THEME['Back'], mark=THEME['Text'])
        look.lend_fonts()
        self.root = root = tk.Tk()
        root.title(f'{TITLE} {__version__}')
        root.resizable(False, False)
        root.configure(bg=THEME['Back'])
        winfit.share_grabs(tk, root)
        wintips.watch(root)
        self.logs, self.wrap_log = [], tk.BooleanVar(root, bool(self.settings.get('WrapLog')))
        self.thread_colors = None   # (threads.py)
        self.seen_ids, self.unread = None, set()   # messages on the own board: seen here; not read yet (watch_unread)
        self.directs, self.direct_seen, self.direct_new = {}, None, {}   # direct messages (directwin.py): their windows; those looked through; those not read yet
        self.watch = gems.Watch()   # which servers answer
        self.folders_win = None
        plain, same = look.plain_fonts(root)
        self.font = Tooltip.font = (plain, look.size(9))
        self.bold = (plain, look.size(9), 'bold')
        self.look = look.Look(self.look_name, root, self.font[0])
        self.head = self.look.head
        copylist.install(self)
        askwin.app = self   # (messages and questions are in its style from here on)
        look.style_bars(ttk, root, THEME)
        self.mono = (same, 9) if C.IS_WINDOWS else (same, -11)   # (theirs are wider)
        if os.path.exists(ICON):
            try:
                self._icon = tk.PhotoImage(file=ICON)
                root.iconphoto(True, self._icon)
            except tk.TclError:
                pass
        self.poster = None
        if os.path.exists(POSTER):
            try:
                self.poster = tk.PhotoImage(file=POSTER)
            except tk.TclError:
                pass
        # the picture keeps Kid's poster space, so a picked picture never moves the menu
        self.pic_w = pic_w = self.poster.width() if self.poster else 396
        root.geometry(f'{pic_w + PANEL}x600')
        self.pic_label = tk.Label(root, bd=0, bg='black')
        self.pic_label.place(x=0, y=0, width=pic_w, height=600)
        self.custom_picture = bool(self.get('CustomPicture', False))
        self.pic_img = None
        self.show_picture()
        self.panel = panel = tk.Frame(root, bg=THEME['Back'])
        panel.place(x=pic_w, y=0, width=PANEL, height=600)
        tk.Label(panel, text=TITLE, font=self.look.big(14), fg=THEME['Blue'], bg=THEME['Back'], **self.look.title).place(x=12, y=11 if self.look.pixels else 8)
        self.runner = None
        self.connection, self.host_folder = None, ''   # the window of the server this computer is connected to; the folder being hosted
        self.links, self.ending, self.joining, self.boards_win, self.board_win = {}, {}, False, None, None   # Connect to all: the other connections; those saying goodbye; still starting; its own window; this computer's board
        self.host, self.host_log, self.host_win = None, [], None   # hosting: its process, what it said, its window's refresh
        self.busy = None
        self.no_save = False   # Reset window settings: closing doesn't save the old choices again
        self.progress = {}
        self.overall = overall.Overall([])
        self.run_what = ''
        self.log_path = ''
        self.split_big = None   # (its box on the Servers tab)
        self.split_pulls = tk.BooleanVar(value=bool(self.get('SplitPulls', False)))
        self.files_win, self.files_job, self.files_clip = None, None, None   # the Files window; what it is doing now; what was copied or cut there
        self.passwords, self.internet, self.run_servers, self.env_servers = {}, {}, [], []   # of your servers: only in memory, until you disconnect
        self.after_run = None   # called with the exit code when a run ends (the ROM hacks scan opens its window)
        self.syncing = False
        self.music = Music()
        self.muted = bool(self.get('MusicMuted', False))
        self.build()
        root.protocol('WM_DELETE_WINDOW', self.on_close)
        if not self.muted and not os.environ.get('ROMGUI_SNAPSHOT'):
            root.after(300, self.music.play)

    # ------------------------------------------------------------------ helpers
    def get(self, name, default):
        v = self.settings.get(name)
        return default if v is None else v

    def label(self, parent, text, x, y, w=520, bold=False, color=None):
        l = self.tk.Label(parent, text=text, font=self.head if bold else self.font, anchor='w', justify='left',
                          fg=color or (THEME['Gold'] if bold else THEME['Muted']), bg=THEME['Surface'] if parent is not self.panel else THEME['Back'])
        l.place(x=x, y=y, width=w)
        return l

    def button(self, parent, text, x, y, w=90, h=26, kind='', command=None):
        bg, fg = THEME['Input'], THEME['Text']
        if kind == 'primary':
            bg, fg = THEME['Gold'], THEME['Back']
        b = self.tk.Button(parent, text=text, font=self.head if kind == 'primary' else self.look.press, bg=bg, fg=THEME['Danger'] if kind == 'danger' else fg,
                           activebackground=THEME['Border'], activeforeground=THEME['Text'], highlightbackground=THEME['Border'], cursor='hand2', command=command,
                           **self.look.edge)
        b.place(x=x, y=y, width=w, height=h)
        b.primary = kind == 'primary'
        return b

    def enable(self, b, on):
        """Turn a button on or off; a gold button greys out too, so off looks off."""
        b.configure(state='normal' if on else 'disabled')
        if getattr(b, 'primary', False):
            b.configure(bg=THEME['Gold'] if on else THEME['Input'])

    def check(self, parent, text, x, y, value, w=500):
        v = self.tk.BooleanVar(value=bool(value))
        c = self.tk.Checkbutton(parent, text=text, variable=v, font=self.font, anchor='w', fg=THEME['Text'], bg=THEME['Surface'],
                                activebackground=THEME['Surface'], activeforeground=THEME['Text'], selectcolor=THEME['Input'], bd=0, highlightthickness=0)
        c.place(x=x, y=y, width=w, height=22)
        return v

    def entry(self, parent, text, x, y, w):
        v = self.tk.StringVar(value=text)
        e = self.tk.Entry(parent, textvariable=v, font=self.font, bg=THEME['Input'], fg=THEME['Text'], insertbackground=THEME['Text'],
                          relief='flat', highlightthickness=1, highlightbackground=THEME['Border'], highlightcolor=THEME['Gold'])
        e.place(x=x, y=y, width=w, height=23)
        return v

    def listbox(self, parent, x, y, w, h):
        lb = self.tk.Listbox(parent, font=self.font, bg=THEME['Input'], fg=THEME['Text'], selectbackground=THEME['Border'], relief='flat',
                             highlightthickness=1, highlightbackground=THEME['Border'], activestyle='none', exportselection=False)
        lb.place(x=x, y=y, width=w, height=h)
        return lb

    def text(self, parent, x, y, w, h, bg=None, fg=None):
        t = self.tk.Text(parent, font=self.mono, wrap='none', bg=bg or THEME['Input'], fg=fg or THEME['Text'], relief='flat',
                         highlightthickness=1, highlightbackground=THEME['Border'], state='disabled')
        sb = self.ttk.Scrollbar(parent, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        low = 14 if h >= 80 else 0   # (a box of a few lines has no room for the one along the bottom)
        t.place(x=x, y=y, width=w - 14, height=h - low)
        sb.place(x=x + w - 14, y=y, width=14, height=h - low)
        if low:
            side = self.ttk.Scrollbar(parent, orient='horizontal', command=t.xview)
            t.configure(xscrollcommand=side.set)
            side.place(x=x, y=y + h - low, width=w - 14, height=low)
        self.logs = [b for b in self.logs if b.winfo_exists()] + [t]
        t.configure(wrap='word' if self.wrap_log.get() else 'none')
        return t

    def wrap_check(self, parent, x, y, bg=None):
        """The tick box that folds long lines, for every log at once."""
        c = self.tk.Checkbutton(parent, text='Wrap lines', variable=self.wrap_log, command=self.wrap_changed, font=self.font, anchor='w', fg=THEME['Text'], bg=bg or THEME['Surface'],
                                activebackground=THEME['Surface'], activeforeground=THEME['Text'], selectcolor=THEME['Input'], bd=0, highlightthickness=0)
        c.place(x=x, y=y, width=100, height=20)
        Tooltip(c, 'Folds long lines to the width of the box, here and in the other logs.\nUnticked, scroll sideways with the bar below (or Shift and the mouse wheel).')

    def wrap_changed(self):
        self.logs = [b for b in self.logs if b.winfo_exists()]
        for b in self.logs:
            end = b.yview()[1] >= 0.999
            b.configure(wrap='word' if self.wrap_log.get() else 'none')
            if end:
                self.to_end(b)
        self.save_settings()

    def set_text(self, t, s, append=False):
        t.configure(state='normal')
        if not append:
            t.delete('1.0', 'end')
        t.insert('end', s)
        if append:
            self.to_end(t)
        t.configure(state='disabled')

    def add_lines(self, lines):
        """What a run says, on the Log tab. Lines that only count take the place of the one before."""
        self.log.configure(state='normal')
        try:
            logwin.add(self.log, lines)
        finally:
            self.to_end(self.log)
            self.log.configure(state='disabled')

    @staticmethod
    def to_end(t):
        """Shows the last line, without moving sideways."""
        x = t.xview()[0]
        t.see('end')
        t.xview_moveto(x)

    def pick_folder(self, title, start=''):
        from . import pickwin
        try:
            over = self.root.focus_get() or self.root   # (the window that asks)
        except KeyError:
            over = self.root
        return pickwin.askdirectory(title=title, initialdir=start if start and os.path.isdir(start) else None, parent=over.winfo_toplevel()) or None

    def message(self, text, title=TITLE, kind='info'):
        from . import askwin as messagebox
        {'info': messagebox.showinfo, 'warning': messagebox.showwarning, 'error': messagebox.showerror}[kind](title, text, parent=self.root)

    # ------------------------------------------------------------------ the window
    def build(self):
        tk, panel = self.tk, self.panel
        self.page_host = host = tk.Frame(panel, bg=THEME['Surface'])
        host.place(x=10, y=78, width=PAGE, height=438)
        self.pages, self.tab_buttons = {}, {}
        for i, name in enumerate(['Collection', 'Rules', 'Regions', 'Add games', 'Devices', 'Top games', 'Servers', 'Settings', 'Log']):
            f = tk.Frame(host, bg=THEME['Surface'])
            f.place(x=0, y=0, width=PAGE, relheight=1)
            self.pages[name] = f
            b = tk.Button(panel, text=name, relief='flat', bd=0, highlightthickness=0, cursor='hand2', command=lambda n=name: self.show(n))
            self.tab_buttons[name] = b
        from tkinter import font as tkfont
        m = tkfont.Font(font=self.look.tab(True))   # each tab as wide as its name needs
        names = list(self.pages)
        room, x = (PAGE - sum(m.measure(n) for n in names) - 2 * (len(names) - 1)) / len(names), 10.0
        for n in names:
            wd = m.measure(n) + room
            self.tab_buttons[n].place(x=round(x), y=44, width=round(x + wd + 2) - round(x) - 2, height=30)
            x += wd + 2
        self.build_collection(self.pages['Collection'])
        self.build_rules(self.pages['Rules'])
        self.build_regions(self.pages['Regions'])
        self.build_settings(self.pages['Settings'])
        self.build_devices(self.pages['Devices'])
        self.build_missing(self.pages['Add games'])
        self.build_top(self.pages['Top games'])
        self.build_servers(self.pages['Servers'])
        self.log = self.text(self.pages['Log'], 4, 4, 546, 442, THEME['Log'], THEME['LogText'])
        logwin.colors(self, self.log)
        self.wrap_check(self.pages['Log'], 4, 452)
        Tooltip(self.button(self.pages['Log'], 'Past runs...', 424, 450, 126, 26, command=lambda: logwin.show(self, self.log_path)),
                'The logs of your last 30 runs: what each did, when, and how it ended. Short, or with everything.')
        self.widen()
        self.btn_plan = self.button(panel, 'Preview', *ROW['plan'], command=self.on_plan)
        Tooltip(self.btn_plan, 'Shows what "Make it Boffo!" would do with these settings. Nothing is changed.')
        self.btn_run = gems.under(self, self.button(panel, 'Make it Boffo!', *ROW['run'], 'primary', command=self.on_run), '(run)')
        tip = Tooltip(self.btn_run, 'Builds your collection, or brings it up to date, as you chose on these three tabs.\nPreview shows first what it would do.')
        self.btn_run.below.bind('<Enter>', tip.later, add='+')
        self.btn_run.below.bind('<Leave>', tip.hide, add='+')
        self.btn_stop = self.button(panel, 'Stop', *ROW['stop'], command=self.on_stop)
        self.btn_stop.configure(state='disabled')
        Tooltip(self.btn_stop, 'Stops what is running now. What is finished already stays.')
        self.btn_mine = self.button(panel, 'Missing games...', *ROW['mine'], command=lambda: self.open_list('missing'))
        Tooltip(self.btn_mine, MINE_TIP)
        self.btn_wipe = gems.burning(self, self.button(panel, 'Wipe collection...', *ROW['wipe'], 'danger', command=self.on_wipe))
        Tooltip(self.btn_wipe, 'Deletes your collection, to start over: the systems ticked on the Collection tab. It shows what would go, and asks first.\nThe folders you build from, and files these tools did not make, are left alone.')
        self.btn_open = self.button(panel, 'Open collection', *ROW['open'], command=self.on_open_target)
        Tooltip(self.btn_open, f"Opens your collection's folder in {'File Explorer' if C.IS_WINDOWS else 'your file manager'}, to look at the games. Changes nothing.")
        self.btn_update = self.button(panel, 'Check for updates', PANEL - 136, 10, 126, 28, command=self.on_check_updates)
        self.btn_music = self.button(panel, '', PANEL - 228, 10, 86, 28, command=self.on_music)
        Tooltip(self.btn_music, music_tip())
        self.tips(panel, {'Check for updates': 'Looks for a newer version of these tools now, and offers to install it.'})
        Tooltip(self.button(panel, 'Report a bug', PANEL - 322, 10, 88, 28, command=self.on_bug), 'Something wrong, or an idea? Makes a report you can read before it is sent.')
        self.show_music()
        # the picture's own button, in its corner (right-clicking the picture opens the same menu)
        self.btn_picture = self.button(self.root, '\u270e', self.pic_w - 34, 566, 26, 26, command=self.picture_menu)
        self.btn_picture.configure(font=('Segoe UI Symbol', 10) if C.IS_WINDOWS else (self.font[0], look.size(11)))
        self.hover_tip(self.btn_picture, "Change the picture: your own, or Kid-Boffo's poster")
        self.pic_label.bind('<Button-3>', lambda e: self.picture_menu(e.x_root, e.y_root))
        self.badge_sound = tk.BooleanVar(self.root, bool(self.get('BadgeSound', True)))
        self.next_sound, self.next_moves = (tk.BooleanVar(self.root, bool(self.get(k, True))) for k in ('NextSound', 'NextMoves'))   # (nextwin.py)
        self.prog = tk.Frame(panel, bg=THEME['Border'])
        self.prog_fill = tk.Frame(self.prog, bg=THEME['Gold'])
        self.status = tk.Label(panel, text='Ready.', font=self.font, anchor='w', fg=THEME['Muted'], bg=THEME['Back'])
        self.look.talks(self.status, PANEL - 55)
        self.status.place(x=12, y=574, width=PANEL - 48)   # (the mug is at its right end)
        from tkinter import font as tkfont
        self.status_font = tkfont.Font(root=self.root, font=self.font)
        self.spinner = gems.Spinner(self, panel, 13, 577)
        done = SU.finished()
        BD.today()
        BD.used(self.look_name)
        if done:
            self.status.configure(text=f'Updated from {done[0]} to {done[1]}. See What\'s new on the Settings tab.')
        self.show('Collection')
        self.update_target_status()
        self.show_odd()
        self.case_button = trophies.CaseButton(self)
        self.mug = coffee.MugButton(self)
        self.hello = awake.Hello(self)
        self.door = vouchwin.Door(self)
        self.hover_tip(self.mug.canvas, coffee.TITLE)
        self.little_eyes = eyes.Eyes(self, self.panel, THEME['Back'], command=self.on_watcho, moves=self.may_move)   # (in the bar at the bottom while he is on, whatever tab is open)
        self.watcho.pairs = [self.watcho_eyes, self.little_eyes]
        self.watcho.placed = self.place_eyes
        self.watcho.eyes()
        if self.watcho.on:
            self.watcho.begin(opened=True)

    def widen(self):
        """Spreads what the tabs hold over their real width. What is placed on a tab later on goes through spread()."""
        for pg in self.pages.values():
            bars = {int(float(c.place_info()['x'])) for c in pg.winfo_children() if c.winfo_class() == 'TScrollbar' and c.place_info()}
            for c in pg.winfo_children():
                p = c.place_info()
                if p:
                    x, w = int(float(p['x'])), int(float(p['width'] or 0))
                    end = self.across(x + w) if x + w in bars else self.across(x + w + 6) - 6   # (buttons in a row stay 6 apart)
                    c.place(x=self.across(x), **({'width': end - self.across(x)} if w else {}))
                if c.winfo_class() == 'Label' and int(str(c.cget('wraplength')) or 0):
                    c.configure(wraplength=self.across(int(str(c.cget('wraplength')))))
        self.host_spinner.at['x'] = self.across(self.host_spinner.at['x'])
        self.host_gems.w = self.across(self.host_gems.w)
        self.widened = True

    @staticmethod
    def across(x):
        return round(x * PAGE / DRAWN)

    def spread(self, x):
        """For what may be placed both before and after widen: across, once the tabs are spread."""
        return self.across(x) if getattr(self, 'widened', False) else x

    def tips(self, parent, said):
        """A note for each button or box in there, by its text."""
        for c in parent.winfo_children():
            if c.winfo_class() in ('Button', 'Checkbutton') and c.cget('text') in said:
                Tooltip(c, said[c.cget('text')])

    def pick_style(self, w):
        """How a dropdown in one of the other windows looks (Pick.TCombobox)."""
        style, T = self.ttk.Style(w), THEME
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Pick.TCombobox', fieldbackground=T['Input'], background=T['Surface'], foreground=T['Text'], arrowcolor=T['Muted'], bordercolor=T['Border'],
                        selectbackground=T['Input'], selectforeground=T['Text'], lightcolor=T['Border'], darkcolor=T['Border'])
        style.map('Pick.TCombobox', bordercolor=[('focus', T['Gold'])], lightcolor=[('focus', T['Border'])], fieldbackground=[('readonly', T['Input'])], foreground=[('readonly', T['Text'])])
        for k, v in (('background', T['Input']), ('foreground', T['Text']), ('selectBackground', T['Border']), ('selectForeground', T['Text'])):
            w.option_add('*TCombobox*Listbox.' + k, v)

    def hover_tip(self, widget, text):
        """A note above the widget, right away."""
        Tooltip(widget, text, True, 1)

    # ------------------------------------------------------------------ the window's picture
    @staticmethod
    def pillow():
        try:
            from PIL import Image, ImageTk  # pyright: ignore[reportMissingImports]
            return Image, ImageTk
        except ImportError:
            return None, None

    def load_custom_picture(self):
        """The picked picture fitted into the poster's space (its own shape kept), or None."""
        w, h = self.pic_w, 600
        Image, ImageTk = self.pillow()
        try:
            if Image:
                with Image.open(CUSTOM_PICTURE) as im:
                    im = im.convert('RGB')
                    k = min(w / im.width, h / im.height)
                    return ImageTk.PhotoImage(im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS))
            # without Pillow: Tk reads PNG and GIF, and scales by whole steps only
            img = self.tk.PhotoImage(file=CUSTOM_PICTURE)
            shrink = max(1, int(max(-(-img.width() // w), -(-img.height() // h))))
            if shrink > 1:
                return img.subsample(shrink)
            grow = int(min(w // img.width(), h // img.height()))
            return img.zoom(grow) if grow > 1 else img
        except Exception:
            return None

    def show_picture(self):
        img = self.load_custom_picture() if self.custom_picture and os.path.exists(CUSTOM_PICTURE) else None
        self.pic_img = img or self.poster
        self.pic_label.configure(image=self.pic_img if self.pic_img else '')
        if getattr(self, 'case_button', None):
            self.case_button.draw()   # (its frame is part of the poster's)

    def picture_menu(self, x=None, y=None):
        m = self.tk.Menu(self.root, tearoff=0, bg=THEME['Surface'], fg=THEME['Text'], activebackground=THEME['Input'],
                         activeforeground=THEME['Gold'], disabledforeground=THEME['Muted'], font=self.font)
        m.add_command(label='Choose a picture...', command=self.on_choose_picture)
        m.add_command(label="Kid-Boffo's poster (default)", command=self.on_default_picture,
                      state='normal' if self.custom_picture else 'disabled')
        if x is None:
            b = self.btn_picture
            x, y = b.winfo_rootx() - 150, b.winfo_rooty() - 48
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def save_custom_picture(self, src):
        """Copies the picture to custom-picture.png (as PNG, no bigger than PICTURE_MAX). False if it can't be read."""
        tmp = CUSTOM_PICTURE + '.new'
        Image, _ = self.pillow()
        try:
            if Image:
                with Image.open(src) as im:
                    im = im.convert('RGBA' if 'A' in im.getbands() else 'RGB')
                    im.thumbnail(PICTURE_MAX, Image.LANCZOS)
                    im.save(tmp, 'PNG')
            else:
                try:
                    img = self.tk.PhotoImage(file=src)   # PNG and GIF
                    k = max(-(-img.width() // PICTURE_MAX[0]), -(-img.height() // PICTURE_MAX[1]))
                    (img.subsample(k) if k > 1 else img).write(tmp, format='png')
                except Exception:
                    if not C.IS_WINDOWS:
                        raise
                    # Windows reads JPG, BMP and more itself: convert with it
                    ps = ('Add-Type -AssemblyName System.Drawing; $i = [Drawing.Image]::FromFile($env:ROMPIC_IN); '
                          f'$k = [Math]::Min(1.0, [Math]::Min({PICTURE_MAX[1]}.0 / $i.Height, {PICTURE_MAX[0]}.0 / $i.Width)); '
                          '$b = New-Object Drawing.Bitmap($i, [int][Math]::Max(1, $i.Width * $k), [int][Math]::Max(1, $i.Height * $k)); '
                          '$b.Save($env:ROMPIC_OUT, [Drawing.Imaging.ImageFormat]::Png)')
                    r = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', ps], capture_output=True, timeout=60,
                                       env=dict(os.environ, ROMPIC_IN=src, ROMPIC_OUT=tmp), creationflags=0x08000000)
                    if r.returncode or not os.path.exists(tmp):
                        raise OSError('not a picture')
            os.replace(tmp, CUSTOM_PICTURE)
            BD.earn('poster')
            return True
        except Exception:
            try:
                os.remove(tmp)
            except OSError:
                pass
            return False

    def on_choose_picture(self):
        from . import pickwin as filedialog
        f = filedialog.askopenfilename(parent=self.root, title='A picture for the window',
                                       filetypes=[('Pictures', '*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tif *.tiff'), ('All files', '*.*')])
        if not f:
            return
        if not self.save_custom_picture(f):
            extra = '' if self.pillow()[0] or C.IS_WINDOWS else \
                '\n\nWithout Pillow this window reads PNG and GIF only. For JPG and others: pip install pillow'
            self.message(f'That file could not be read as a picture:\n{f}{extra}', 'Picture', 'warning')
            return
        self.custom_picture = True
        self.show_picture()
        self.save_settings()

    def on_default_picture(self):
        self.custom_picture = False
        try:
            os.remove(CUSTOM_PICTURE)
        except OSError:
            pass
        self.show_picture()
        self.save_settings()

    def on_bug(self):
        from . import bugreport
        return bugreport.show(self)

    def show_music(self):
        if not self.music.available:
            self.btn_music.configure(text='No music', state='disabled')
        else:
            # says whether the music plays: gold "Music: on" with a gold edge, grey "Music: off"
            on = not self.muted
            self.btn_music.configure(text=f"\u266a  Music: {'on' if on else 'off'}", fg=THEME['Gold'] if on else THEME['Muted'],
                                     highlightbackground=THEME['Gold'] if on else THEME['Border'])

    def on_music(self):
        self.muted = not self.muted
        if self.muted:
            self.music.stop()
        else:
            self.music.play()
        self.show_music()
        self.save_settings()

    def show(self, name):
        self.pages[name].tkraise()
        self.current = name
        for n, b in self.tab_buttons.items():
            on = n == name
            b.configure(bg=THEME['Input'] if on else THEME['Back'], fg=THEME['Gold'] if on else THEME['Muted'],
                        activebackground=THEME['Input'], activeforeground=THEME['Gold'], font=self.look.tab(on))
        # these build the collection: only on the tabs that say what a build does. The others get their row for themselves
        own = name not in BUILD_TABS
        self.page_host.place(height=480 if own else 438)
        for b, k in ((self.btn_plan, 'plan'), (self.btn_run, 'run'), (self.btn_mine, 'mine'), (self.btn_wipe, 'wipe'), (self.btn_open, 'open')):
            if own:
                b.place_forget()
            else:
                b.place(**dict(zip(('x', 'y', 'width', 'height'), ROW[k])))
        self.place_stop()
        if name == 'Collection':
            self.fill_sources()
        if name == 'Servers':
            self.refresh_servers()
        if name == 'Add games':
            self.update_missing_progress()
        if name == 'Top games':
            self.update_top_info()

    def place_stop(self):
        """Stop: beside Run; on the tabs without Run it shows at the bottom while something is running."""
        busy, own = getattr(self, 'busy', False), self.current not in BUILD_TABS
        if not own:
            self.btn_stop.place(**dict(zip(('x', 'y', 'width', 'height'), ROW['stop'])))
        elif busy:
            self.btn_stop.place(x=PANEL - 90, y=565, width=80, height=28)
        else:
            self.btn_stop.place_forget()
        room = 88 if own and busy else 0   # Stop is at the right end then: the text and the progress bar end before it
        self.status.place(x=32 if busy else 12, width=PANEL - 42 - room if busy else PANEL - 48)
        if getattr(self, 'mug', None):
            self.mug.show(not busy)
        if busy:
            self.prog.place(x=12, y=565, width=PANEL - 22 - room, height=6)

    def build_collection(self, pg):
        self.label(pg, 'Folders to build from', 8, 1, 130, bold=True)
        self.label(pg, 'The folders games come from, in any layout. Your files stay as they are.', 142, 1, 400)
        self.lst_src = self.listbox(pg, 8, 22, 420, 88)
        Tooltip(self.lst_src, [('Text', 'Folders you add here. The first one gets a _rom-workspace folder with links to the sorted games.'),
                               ('Muted', 'Folders from your list file (Edit list...), used by every run.'), ('Danger', 'Not there now.'),
                               'Also read: the known folders in your main folder to build from (Settings tab), and the folders with games you got (Add games tab).'])
        self.sources = [s for s in self.get('Sources', []) if s]
        self.button(pg, 'Add folder...', 436, 22, 106, 19, command=self.on_add_source)
        self.button(pg, 'Remove', 436, 45, 106, 19, command=self.on_remove_source)
        self.button(pg, 'Edit list...', 436, 68, 106, 19, command=self.on_sources_file)
        self.tips(pg, {'Add folder...': 'Choose a folder that holds games, in any layout. The games in it are not changed or moved.',
                       'Remove': 'Takes the folder picked in the list off it. The folder and its games stay where they are.',
                       'Edit list...': 'Opens sources.txt, your own list of folders, one per line: the dimmed ones. Handy for many folders at once.'})
        self.btn_reconnect = self.button(pg, 'Reconnect', 436, 91, 106, 19, command=self.on_reconnect)
        Tooltip(self.btn_reconnect, 'For a folder that was sorted before and has moved, or that a fresh copy of these tools doesn\'t know yet:\n'
                                    'takes it up again in seconds, without sorting it all again. Uses the folder picked in the list, else asks for one.')
        self.label(pg, 'Your collection (the finished games go here)', 8, 115, 420, bold=True)
        self.target = self.entry(pg, self.get('Target', C.CURATED_ROOT), 8, 134, 420)   # no default drive: empty until chosen
        self.target.trace_add('write', lambda *_: self.update_target_status())
        Tooltip(self.button(pg, 'Browse...', 436, 132, 106, command=lambda: self._browse(self.target, 'Where the finished collection goes')),
                'Chooses the folder your collection is in, or will be built in. To look inside it: Open collection, below.')
        self.lbl_target = self.label(pg, '', 8, 157, 534)
        self.lbl_target.configure(wraplength=520)
        self.look.talks(self.lbl_target, 0)
        self.label(pg, 'What a run does', 8, 191, 200, bold=True)
        self.btn_rewind = self.button(pg, '\u23ea Rewind...' if C.IS_WINDOWS else 'Rewind...', 436, 210, 106, 36, command=lambda: RWW.RewindWindow(self))
        if not C.IS_WINDOWS:
            gems.back(self, self.btn_rewind)   # (few fonts there have the sign)
        self.btn_rewind.configure(fg=THEME['Gold'], font=self.head)
        Tooltip(self.btn_rewind, 'A bad pull or a bad build? Take it back: the games it added go, the ones it deleted or\n'
                                 'replaced return, and so do the reports and lists. Every run is recorded by itself.')
        self.rewind_need, self.odd_boxes = None, []   # (what the last plan would delete, in bytes)
        self.odd_boxes.append((RWW.odd_box(self, pg, 520, 189, lambda: RWW.explain(self)), 520, 189))
        steps = self.get('Steps', ['Build', 'Homebrew', 'Art', 'Missing'])
        ticks = []
        for i, (key, text, tip) in enumerate((
                ('Build', 'Build systems, add new games', 'Builds the systems you don\'t have yet, and adds new games to the others.\nUnticked, your collection only gets the other things ticked here.'),
                ('Homebrew', 'Download free homebrew', 'New games their makers give away for free, from Homebrew Hub (GB, GBC, GBA, NES).'),
                ('Art', 'Get cover art', 'Downloads a box picture for each game. Untick to save space, or when your front end shows none:\nthen none is copied to devices either.'),
                ('Missing', 'List missing games, add those marked X', 'Works out which games each system is missing (Missing games... shows them), and adds the ones you ticked there\nas soon as their files are found.'))):
            ticks.append(self.check(pg, text, 8 + 189 * (i % 2), 210 + 19 * (i // 2), key in steps, 236 if i % 2 else 184))
            Tooltip(pg.winfo_children()[-1], tip)
        self.step_build, self.step_homebrew, self.step_art, self.step_missing = ticks
        self.label(pg, 'Systems', 8, 252, 52, bold=True)
        for text, kind, x, wide, tip in (('What should I play?', 'play', 66, 134, 'A game from your own collection, brought to you by a friendly flying saucer.'),
                                   ('What should I get?', 'get', 206, 128, 'A claw machine full of games your collection is missing.\nTick the ones you want: they go on your wish list, which remembers them for you. Nothing is downloaded.'),
                                   ('Cover wall...', 'wall', 340, 98, 'Your collection by its box art: shelves as in a video shop, and a wall of boxes for each system.')):
            b = self.button(pg, text, x, 252, wide, 20, command=lambda kind=kind: self.on_cover_wall() if kind == 'wall' else self.on_next(kind))
            b.configure(fg=THEME['Blue'])
            Tooltip(b, tip)
        saved = self.get('Systems', list(SYSTEM_LIST))
        known = self.get('SystemsKnown', [s for s in SYSTEM_LIST if s not in ('PICO8', 'TIC80')])   # (those were new in 2.30.0)
        if set(known) <= set(saved):   # every system was ticked: a new one is too
            saved = list(SYSTEM_LIST)
        self.sys_vars = {}
        box = self.tk.Frame(pg, bg=THEME['Input'], highlightthickness=1, highlightbackground=THEME['Border'])
        box.place(x=8, y=275, width=534, height=160)
        from tkinter import font
        wide = font.Font(root=self.root, font=self.font).measure
        for cols in (5, 4):   # five columns where the letters are narrow enough
            rows = -(-len(SYSTEM_LIST) // cols)
            names = [SYSTEM_SHORT.get(k, n) for k, n in SYSTEM_LIST.items()]
            need = [max(map(wide, names[i:i + rows])) + 22 for i in range(0, len(names), rows)]
            spare = (self.across(534) - 6 - sum(need)) // len(need)
            if spare >= 0:
                break
        across = [3 + sum(need[:i]) + spare * i for i in range(len(need))]
        step = min(19, 158 // rows)
        for i, (k, name) in enumerate(SYSTEM_LIST.items()):
            v = self.tk.BooleanVar(value=k in saved)
            self.tk.Checkbutton(box, text=SYSTEM_SHORT.get(k, name), variable=v, font=self.font, anchor='w', fg=THEME['Text'], bg=THEME['Input'],
                                activebackground=THEME['Input'], activeforeground=THEME['Text'], selectcolor=THEME['Back'], bd=0,
                                highlightthickness=0).place(x=across[i // rows], y=(158 - step * rows) // 2 + step * (i % rows), width=need[i // rows] + min(spare, 8), height=step - 1)
            self.sys_vars[k] = v
            v.trace_add('write', lambda *_: self.show_adds_to())
        self.button(pg, 'All', 444, 252, 46, 20, command=lambda: [v.set(True) for v in self.sys_vars.values()])
        self.button(pg, 'None', 496, 252, 46, 20, command=lambda: [v.set(False) for v in self.sys_vars.values()])
        self.tips(pg, {'All': 'Ticks every system. The ticked ones are what runs, pulls and exports work on.', 'None': 'Unticks every system, to tick just the few you want.'})

    def build_rules(self, pg):
        self.label(pg, 'Leave out these kinds of games (ticked: not in your collection)', 8, 8, bold=True)
        saved = self.get('Switches', list(CATEGORY_SWITCHES))
        self.cat_vars, self.other_vars = {}, {}
        self.all_var = self.check(pg, 'All categories', 8, 30, False, 300)
        Tooltip(pg.winfo_children()[-1], 'Ticks or unticks the eight kinds below at once.\nOn the command line: --drop-all')
        y = 52
        for k, text in CATEGORY_SWITCHES.items():
            self.cat_vars[k] = self.check(pg, text, 24, y, k in saved)
            Tooltip(pg.winfo_children()[-1], f'{RULE_TIPS[k]}\nOn the command line: {flag(k)}')
            self.cat_vars[k].trace_add('write', lambda *_: self._sync_all(False))
            y += 20
        self.label(pg, 'Also leave out', 8, y + 2, bold=True)
        y += 22
        for k, text in OTHER_SWITCHES.items():
            self.other_vars[k] = self.check(pg, text, 24, y, k in saved, 390)   # (not under the buttons on the right)
            Tooltip(pg.winfo_children()[-1], f'{RULE_TIPS[k]}\nOn the command line: {flag(k)}')
            y += 20
        self.looks = self.check(pg, 'Also keep games that got a different look elsewhere', 8, y + 2, AP.read()[0], 360)
        Tooltip(pg.winfo_children()[-1], 'The same game with other characters, such as Panel de Pon beside Tetris Attack, or Dragon Ball beside Dragon Power.\n'
                'Unticked: one of them is enough.\nOn the command line: keep-both --looks on')
        self.looks.trace_add('write', lambda *_: AP.set_looks(self.looks.get()))
        self.button(pg, 'Other versions...', 418, y, 124, command=lambda: self.open_list('versions'))
        self.tips(pg, {'Other versions...': 'Games in your folders that were left out because you have another version of them, by another name.\nTick the ones you want as well: Keep both.'})
        y += 20
        self.button(pg, 'Find strays...', 418, y + 10, 124, command=self.on_strays)
        self.tips(pg, {'Find strays...': "Looks through your collection for files that don't belong there: a game you have twice, homebrew, test pictures.\nShows a list first. Nothing is deleted: what you tick moves to a folder next to the collection."})
        # off unless ticked: deletes files from the collection
        self.delete_left_out = self.check(pg, 'Also delete them if they are in my collection already', 8, y + 12, 'DeleteLeftOut' in saved, 360)
        c = pg.winfo_children()[-1]
        self.odd_boxes.append((RWW.odd_box(self, pg, 372, y + 13, lambda: RWW.explain(self)), 372, y + 13))
        self.delete_left_out.trace_add('write', lambda *_: self.show_odd())
        c.configure(fg=THEME['Danger'], activeforeground=THEME['Danger'])
        gems.burning(self, c, self.delete_left_out)
        Tooltip(c, 'Ticked: a run deletes games from your collection that these rules leave out now (--delete-left-out).\n'
                   'Unticked: games already there stay, and the rules only count for new ones. Rewind keeps what a run deletes, up to the space you give it.')
        y += 38
        self.label(pg, 'Always keep these games, whatever is ticked above (names, with commas):', 8, y)
        self.keep = self.entry(pg, '', 8, y + 20, 274)
        Tooltip(pg.winfo_children()[-1], 'Part of a name is enough: Tetris keeps every Tetris. The next run adds them to your always-keep list.')
        self.button(pg, 'Left-out games...', 288, y + 18, 124, command=lambda: self.open_list('skipped'))
        self.button(pg, 'Always-keep list', 418, y + 18, 124, command=self.on_keep_file)
        self.tips(pg, {'Left-out games...': 'Shows the games these rules left out. Tick the ones you want after all: they go on your always-keep list.',
                       'Always-keep list': 'Opens the list itself (keep-titles.txt), one name per line, to change it by hand.'})
        self.all_var.set(all(v.get() for v in self.cat_vars.values()))
        self.all_var.trace_add('write', lambda *_: self._sync_all(True))

    def show_odd(self, *_):
        """The red ?! boxes: there while a run may delete more than Rewind can keep."""
        on = self.delete_left_out.get() and RWW.fits(self)[0] is not True
        for b, x, y in self.odd_boxes:
            b.place(x=self.spread(x), y=y, width=24, height=19) if on else b.place_forget()

    def _sync_all(self, from_all):
        if self.syncing:
            return
        self.syncing = True
        if from_all:
            for v in self.cat_vars.values():
                v.set(self.all_var.get())
        else:
            self.all_var.set(all(v.get() for v in self.cat_vars.values()))
        self.syncing = False

    def build_regions(self, pg):
        self.label(pg, 'Which release to keep when a game has several', 8, 8, bold=True)
        l = self.label(pg, 'Tick the regions you want, best first (Up/Down to reorder). They move to the top. '
                           'The first one is preferred and is not written in game names.', 8, 26)
        l.configure(wraplength=520)
        self.lst_reg = self.listbox(pg, 8, 62, 285, 350)
        self.reg_checked = {}
        self.reg_ticks = gems.GemColumn(self, self.lst_reg, gems.tick, 13, lambda i: self.toggle_region(i))
        self.reg_bar = self.ttk.Scrollbar(pg, orient='vertical', command=self.lst_reg.yview)
        self.reg_bar.place(x=293, y=62, width=15, height=350)
        self.reg_ticks.scrolled = self.reg_bar.set
        self.fill_regions(self.get('RegionOrder', C.DEFAULT_REGION_ORDER))
        self.lst_reg.bind('<Double-Button-1>', lambda e: self.toggle_region(self.lst_reg.nearest(e.y)))
        self.lst_reg.bind('<space>', lambda e: self.toggle_region(self.lst_reg.index('active')))
        self.button(pg, 'Up', 318, 62, command=lambda: self.move_region(-1))
        self.button(pg, 'Down', 318, 94, command=lambda: self.move_region(1))
        self.button(pg, 'Start over', 318, 140, command=lambda: self.fill_regions(C.DEFAULT_REGION_ORDER))
        self.tips(pg, {'Up': 'Moves the picked region up: its releases are preferred over those below it.', 'Down': 'Moves the picked region down.',
                       'Start over': 'Back to the order it came with: ' + ', '.join(C.DEFAULT_REGION_ORDER[:3]) + '.'})
        l = self.label(pg, 'USA includes World and Canada; Europe (PAL) includes the European countries, but not Russia.', 318, 180, 220)
        l.configure(wraplength=220)
        l = self.label(pg, 'Ticking says which release you prefer: a game that came out only elsewhere is still kept, unless you tick the box below the list.', 318, 250, 220)
        l.configure(wraplength=220)

        self.only_regions = self.check(pg, "Leave out games from regions I didn't tick", 8, 416, 'OnlyRegions' in self.get('Switches', []), 400)
        Tooltip(pg.winfo_children()[-1], 'Unticked, a game that came out in none of your regions is still kept.\nYour always-keep list, hacks and translations into English stay. '
                                         'On the command line: --only-regions.\nFor one device only: Device rules... on the Devices tab.')

    def fill_regions(self, order):
        self.lst_reg.delete(0, 'end')
        order = [r for r in order if r in C.KNOWN_REGIONS]
        items = order + [r for r in C.KNOWN_REGIONS if r not in order]
        self.reg_checked = {r: r in order for r in items}
        for r in items:
            self.lst_reg.insert('end', r)
        self.reg_ticks.set([int(self.reg_checked[r]) for r in items])

    def toggle_region(self, i):
        if i < 0 or i >= self.lst_reg.size():
            return
        r = self.lst_reg.get(i)
        order = self.region_order()
        self.fill_regions([x for x in order if x != r] if r in order else order + [r])   # (a new one comes last of the ticked)
        self.pick_region(r)

    def pick_region(self, r):
        i = self.lst_reg.get(0, 'end').index(r)
        self.lst_reg.selection_clear(0, 'end')
        self.lst_reg.selection_set(i)
        self.lst_reg.activate(i)
        self.lst_reg.see(i)

    def move_region(self, d):
        sel, order = self.lst_reg.curselection(), self.region_order()
        if not sel or sel[0] >= len(order) or not 0 <= sel[0] + d < len(order):
            return   # (only the ticked ones have an order)
        r = order.pop(sel[0])
        order.insert(sel[0] + d, r)
        self.fill_regions(order)
        self.pick_region(r)

    def region_order(self):
        return [r for r in self.lst_reg.get(0, 'end') if self.reg_checked[r]]

    def build_devices(self, pg):
        self.label(pg, 'Copy your collection to a device', 8, 8, bold=True)
        self.label(pg, "Puts the games of your collection on a handheld's card, or where an emulator looks for them, in the folders it expects. "
                       'Nothing on the device is deleted unless you choose to.', 8, 28, 534).configure(wraplength=530)
        # a saved device fills in the rows below, and has its own game picks
        self.label(pg, 'Saved device:', 8, 74, 110)
        self.saved_device = self.tk.StringVar(value=self.get('DeviceProfile', '') or NOT_SAVED)
        om = self.option_menu(pg, self.saved_device, 122, 74, 216)
        self.saved_menu = om['menu']
        Tooltip(om, 'Picking one fills in everything below. What you change is kept with it, and it has its own picked games.')
        b = self.button(pg, 'Save as...', 344, 72, 94, command=self.on_save_device)
        Tooltip(b, 'Remembers everything below as a device, under a name you choose.')
        Tooltip(self.button(pg, 'Forget', 444, 72, 98, command=self.on_delete_device), 'Forgets the saved device and the games picked for it. Nothing on the device itself is touched.')
        self.label(pg, 'Kind of device:', 8, 108, 110)
        self.device = self.tk.StringVar(value=self.get('Device', 'Onion') or 'Onion')
        om = self.option_menu(pg, self.device, 122, 108, 216)
        self.device_menu = om['menu']
        Tooltip(om, 'Onion: a Miyoo handheld with OnionOS. Pocket: Analogue Pocket. RetroArch, RetroPie, Batocera.\n'
                    'MustardOS: a handheld with muOS; pick the card itself, not its ROMS folder.\n'
                    'BananaOS: the card itself (BANANA), not its roms folder. AmberELEC: the STORAGE card, which holds the system folders.\n'
                    'Knulli: the SHARE drive (or the second card), not its roms folder.\n'
                    'Android: Retroid, Konkr, AYN, Anbernic... or a phone; pick the SD card itself, not its ROMs folder.\n'
                    'EmuDeck, RetroDECK: a Steam Deck. Easiest with Over Wi-Fi...: its folder is then found for you, also on the card.\n'
                    'Generic: any other card or front end; it fits the folders already there and shows you first where everything goes.')
        self.refresh_devices()
        self.dont_ask = self.check(pg, "Generic: don't ask first", 350, 108, self.get('GenericNoPrompt', False), 192)
        Tooltip(pg.winfo_children()[-1], 'Only for the kind of device Generic: these tools look which folders are there and work out where each system goes.\nUnticked, you see that and can stop. Ticked, it copies right away.')
        self.label(pg, 'Card or folder:', 8, 142, 110)
        self.export_to = self.entry(pg, self.get('ExportTo', ''), 122, 142, 216)
        Tooltip(self.button(pg, 'Browse...', 344, 140, 94, command=self.on_export_browse), 'Chooses the card, drive or folder the games are copied to.')
        b = self.button(pg, 'Over Wi-Fi...', 444, 140, 98, command=self.on_export_server)
        Tooltip(b, 'Instead of a card: copies over your network, to a handheld, a phone or a computer saved on the Servers tab.\nA handheld needs SSH turned on.')
        self.label(pg, 'Also send:', 8, 178, 110)
        from .export_roms import hacks_of
        hacks = hacks_of(self.settings) if 'Hacks' in self.settings or 'NoHacks' in self.settings else 'added'   # (never thousands nobody asked for)
        self.send_added = self.check(pg, 'Hacks I added', 122, 177, hacks in ('all', 'added'), 118)
        Tooltip(pg.winfo_children()[-1], 'The ROM hacks you patched yourself with Patch my games...')
        self.send_folder = self.check(pg, 'The whole Hacks folder', 264, 177, hacks in ('all', 'folder'), 138)
        Tooltip(pg.winfo_children()[-1], "The fan hacks that came in the folders you build from, in each system's Hacks folder. There can be thousands.")
        self.send_art = self.check(pg, 'Cover art', 406, 177, not self.get('NoDeviceArt', False), 136)
        Tooltip(pg.winfo_children()[-1], 'The box pictures, where the device shows them.')
        self.themes_from = self.tk.StringVar(value=self.get('ThemesFrom', '') or '')
        self.send_themes = self.check(pg, 'Themes', 122, 202, bool(self.get('SendThemes', False) and self.themes_from.get()), 118)
        pg.winfo_children()[-1].configure(command=self.on_send_themes)
        Tooltip(pg.winfo_children()[-1], "The looks you downloaded for the device's own menu: those in your themes folder that fit it. None there is replaced, and you pick one on the device.\n"
                                         'For Onion, MustardOS, BananaOS, AmberELEC, Knulli, Batocera and a Steam Deck. The folder can be changed in All folders... (Settings tab).')
        self.themes_from.trace_add('write', lambda *_: self.themes_from.get().strip() or self.send_themes.set(False))
        self.manuals_from = self.tk.StringVar(value=self.get('ManualsFrom', '') or '')
        self.send_manuals = self.check(pg, 'Manuals', 264, 202, bool(self.get('SendManuals', False) and self.manuals_from.get()), 138)
        pg.winfo_children()[-1].configure(command=self.on_send_manuals)
        Tooltip(pg.winfo_children()[-1], 'Your own instruction manuals (.pdf), each with the game it is for, so that you can read them on the device. Your files stay as they are; none there is replaced.\n'
                                         'For Onion, MustardOS, AmberELEC, Knulli, Batocera, Android with ES-DE, and a Steam Deck. The folder can be changed in All folders... (Settings tab).')
        self.manuals_from.trace_add('write', lambda *_: self.manuals_from.get().strip() or self.send_manuals.set(False))
        self.button(pg, 'Device rules...', 122, 236, 136, command=self.on_device_choices)
        Tooltip(pg.winfo_children()[-1], 'In broad strokes: which systems it gets, only the top 50 (or any number) of a system, and kinds of games it does not get.\nOnly for this device: your collection stays as it is.')
        self.button(pg, 'Pick games...', 264, 236, 136, command=lambda: self.open_list('export'))
        Tooltip(pg.winfo_children()[-1], 'Game by game: tick the ones that may go on it. What Device rules... leaves out stays off, ticked or not.\nOnly for this device: your collection stays as it is.')
        self.button(pg, 'On this device...', 406, 236, 136, command=self.on_device_list)
        Tooltip(pg.winfo_children()[-1], 'Looks at the device: what is on it, what is still to be copied, and what stays off and why.\nTick a game that stays off to send it anyway. Nothing is copied until you press Export now.')
        self.dest_env = {}   # the password of the server exported to, for one run
        self.dev_choice = {'Systems': list(self.get('DeviceSystems', []) or []), 'LeaveOut': list(self.get('DeviceLeaveOut', []) or []), 'Top': int(self.get('DeviceTop', 0) or 0),
                           'TopBy': dict(self.get('DeviceTopBy', {}) or {})}
        self.dev_says = self.label(pg, '', 122, 268, 420)
        self.dev_says.configure(wraplength=416, height=2, anchor='nw', justify='left')
        self.show_device_choices()
        self.btn_export_plan = self.button(pg, 'Preview export', 122, 312, 136, 34, command=lambda: self.on_export(True))
        self.btn_export = self.button(pg, 'Export now', 264, 312, 136, 34, 'primary', command=lambda: self.on_export(False))
        Tooltip(self.button(pg, 'Open device', 406, 312, 136, 34, command=self.on_open_export), 'Opens the card or folder above, to look at what is on it. Changes nothing.')
        Tooltip(self.btn_export_plan, 'Shows what would go, system by system. Change what you like there, and export from it. Nothing is copied before that.')
        Tooltip(self.btn_export, 'Copies the games the device does not have yet: of the systems in Device rules..., else of those ticked on the Collection tab.')
        self.export = self.check(pg, 'Also copy to this device at the end of every run', 122, 360, self.get('Export', False), 400)
        Tooltip(pg.winfo_children()[-1], 'Every "Make it Boffo!" then ends with an export to this device, when it is there. It only adds games.')
        self.exact = self.check(pg, 'Exact copy: Export now first offers to remove games it no longer gets', 122, 384, self.get('Exact', False), 420)
        gems.burning(self, pg.winfo_children()[-1], self.exact)
        Tooltip(pg.winfo_children()[-1], 'Unticked, an export only adds. Ticked, Export now first shows the games on the device that no longer go there,\n'
                                         'and you tick which to remove. Your collection keeps them.')
        self.btn_from_device = self.button(pg, 'Add games from this device...', 122, 422, 420, 30, command=self.on_from_device)
        Tooltip(self.btn_from_device, "The other way round: adds the games on the card (or on the device, over Wi-Fi) that your collection doesn't have, by your rules.\n"
                                      'The device is only read. Shows what is there and asks first.')
        self.refresh_saved_devices()
        self.saved_device.trace_add('write', lambda *_: self.on_pick_device())

    def build_settings(self, pg):
        self.label(pg, 'Folders', 8, 8, 420, bold=True)
        self.label(pg, 'Temporary folder for unpacking (blank = default):', 8, 28, 420)
        self.work = self.entry(pg, self.get('Workspace', ''), 8, 47, 420)
        Tooltip(self.button(pg, 'All folders...', 436, 6, 106, command=self.on_folders), 'Every folder these tools use, in one window.')
        Tooltip(self.button(pg, 'Browse...', 436, 45, 106, command=lambda: self._browse(self.work, 'Temporary folder for unpacking archives')),
                'Chooses where archives are unpacked while a run works on them. A fast drive with room is best.')
        # (--keep-unpacked: the next build skips unpacking; the sets take as much space there as unpacked)
        self.keep_unpacked = self.check(pg, 'Keep unpacked sets there (faster rebuilds)', 8, 74, self.get('KeepUnpacked', False), 256)
        Tooltip(pg.winfo_children()[-1], 'Unpacked sets stay in the temporary folder, so the next build skips unpacking them.\n'
                                         'They take as much disk space as your games unpacked (--keep-unpacked).')
        from . import swap
        self.keep_replaced = self.check(pg, 'Keep replaced versions for good', 270, 74, swap.keeps_all(), 272)
        Tooltip(pg.winfo_children()[-1], 'When a better version takes the place of a game of yours, the old one moves to a folder beside your collection,\n'
                                         'with "replaced" after its name. Unticked, it is deleted from there after 30 days.')
        self.keep_replaced.trace_add('write', lambda *_: swap.keep_all(self.keep_replaced.get()))
        self.label(pg, 'Main folder to build from (blank = ' + short_path(C.SETS_ROOT or 'none') + '):', 8, 102, 534)
        self.sets = self.entry(pg, self.get('SetsFolder', ''), 8, 121, 420)
        Tooltip(self.button(pg, 'Browse...', 436, 119, 106, command=lambda: self._browse(self.sets, 'Main folder to build from')),
                'Chooses one folder that holds sets these tools know by name: they are found there by themselves.\nOther folders with games go in the list on the Collection tab.')
        self.label(pg, 'Building', 8, 158, bold=True)
        self.no_zip = self.check(pg, "Don't zip cartridge ROMs", 8, 178, 'NoZip' in self.get('Switches', []), 250)
        Tooltip(pg.winfo_children()[-1], 'Copies unzipped ROMs as they are (--no-zip). Disc games are always zipped.')
        # (--fast-zip: disc zips at level 1 instead of 5)
        self.fast_zip = self.check(pg, 'Faster disc zips (bigger files)', 270, 178, self.get('FastDiscZip', False), 272)
        Tooltip(pg.winfo_children()[-1], 'Disc games are zipped with lighter compression (--fast-zip). The games inside are the same.\n'
                                         'Measured: disc builds about 15% quicker, zips about 13% bigger.')
        # (--threads: how many games are read and zipped at once)
        self.label(pg, 'Games worked on at once:', 8, 206, 160)
        saved = str(self.get('Threads', THREADS_AUTO) or THREADS_AUTO)
        self.threads = self.tk.StringVar(value=saved if saved in THREAD_CHOICES else THREADS_AUTO)
        om = self.tk.OptionMenu(pg, self.threads, *THREAD_CHOICES)
        om.configure(font=self.font, bg=THEME['Input'], fg=THEME['Text'], activebackground=THEME['Border'], relief='flat',
                     highlightthickness=0, bd=0, anchor='w')
        om['menu'].configure(bg=THEME['Input'], fg=THEME['Text'])
        om.place(x=170, y=204, width=160, height=23)
        Tooltip(om, 'How many games are read and zipped at the same time (--threads).\n'
                    'Automatic: up to 8, leaving one processor free. As many as possible: one per processor\n'
                    f'({os.cpu_count() or 1} on this computer); disc games stay at 4, as each needs room for a whole disc.')
        self.btn_zip = self.button(pg, '', 342, 203, 200, 25, command=self.on_fast_zip)
        Tooltip(self.btn_zip, 'An optional add-on (300 KB, from pypi.org, into your own folder) that zips disc games about 8 times\n'
                              'faster, for zips 1 to 2% bigger. Nothing needs it, and nothing is installed into Python or Windows.\n'
                              'With it, "Faster disc zips" above makes no difference.')
        self.show_fast_zip()
        self.label(pg, 'Game databases', 8, 242, 300, bold=True)
        self.label(pg, 'Download them again when older than (days):', 8, 264, 256)
        self.max_age = self.tk.Spinbox(pg, from_=1, to=365, font=self.font, bg=THEME['Input'], fg=THEME['Text'], buttonbackground=THEME['Input'],
                                       relief='flat', highlightthickness=1, highlightbackground=THEME['Border'])
        self.max_age.delete(0, 'end')
        self.max_age.insert(0, str(int(self.get('MaxAgeDays', 30))))
        self.max_age.place(x=270, y=262, width=60, height=23)
        self.refresh = self.check(pg, 'Download them all again on the next run', 8, 286, False, 400)
        Tooltip(pg.winfo_children()[-1], 'For that run only (--refresh-dats).')
        self.label(pg, 'Updates to these tools', 8, 322, bold=True)
        self.ask_updates = self.check(pg, 'Ask before a run (once a day at most)', 8, 342, self.get('AskUpdates', True), 400)
        Tooltip(pg.winfo_children()[-1], 'When a newer version is out, it asks whether you want it before a run starts. It never updates by itself.')
        self.update_asked = str(self.get('UpdateAsked', '') or '')   # the day a run last asked
        self.btn_news = self.button(pg, "What's new...", 422, 340, 120, 26, command=self.on_news)
        Tooltip(self.btn_news, 'What the last versions of these tools changed.')
        self.label(pg, 'This window', 8, 378, 170, bold=True)
        self.say_hello = self.check(pg, 'Tell my hosts when it is open', 8, 400, self.get('SayHello', True), 256)
        Tooltip(pg.winfo_children()[-1], 'The computers this one is paired with then show it half lit instead of off, also when you are not connected.\nA small sign about once a minute; nothing else is sent, and no password is asked.')
        b = self.button(pg, 'Reset window settings...', 272, 445, 144, 26, command=self.on_reset_settings)
        if SHORTCUT:
            Tooltip(self.button(pg, SHORTCUT, 422, 445, 120, 26, command=self.on_shortcut), 'A shortcut to this window, with the Kid on it. When you move the folder of these tools,\nadd it again.')
        self.portable = self.check(pg, 'Keep my settings with these tools (portable)', 8, 422, PT.is_on(), 400)
        Tooltip(pg.winfo_children()[-1], 'For a copy on a USB drive: your settings, saved devices, servers and lists go along in its folder,\n'
                                         'and nothing is left on the computers you use it on. Folders on that drive are found again when it has another letter.')
        self.portable.trace_add('write', lambda *_: self.on_portable())
        self.label(pg, 'Colours and lettering:', 8, 448, 130)
        self.direct_open = self.check(pg, 'Open a window for new direct messages', 270, 400, self.get('DirectOpen', True), 272)
        Tooltip(pg.winfo_children()[-1], 'Between this computer and one other on a message board. Unticked: Direct... on the message board\nshows how many are waiting, and opens them.')
        self.look_choice = choice = self.tk.StringVar(value=self.look_name)
        om = self.tk.OptionMenu(pg, choice, *look.names(), command=lambda _: self.on_look())
        self.look_box = om
        om.configure(font=self.font, bg=THEME['Input'], fg=THEME['Text'], activebackground=THEME['Border'], activeforeground=THEME['Text'], relief='flat', highlightthickness=0, bd=0, anchor='w')
        om['menu'].configure(bg=THEME['Input'], fg=THEME['Text'])
        om.place(x=142, y=446, width=124, height=24)
        Tooltip(om, "Chameleon: Kid's own colours, with 16-bit lettering.\nOriginal: the plain blue look of the versions before 2.0.0. Boring, but it's all yours.")
        Tooltip(b, 'Every choice in this window back to its default (a copy of your current ones is kept).\n'
                   'Your list of folders to build from, always-keep list and saved devices stay as they are.')

    # ------------------------------------------------------------------ your servers (remote)
    def remote_password(self, r):
        """A password remote's password: asked once, until you disconnect from it or close the program; kept in memory only (never saved)."""
        from . import askwin as simpledialog
        from . import remote as RM
        key = r['Name'].lower()
        if key not in self.passwords:
            pw = simpledialog.askstring('Password', (f"Home password of {RM.title(r)} ({r['Host']}).\n" if r.get('ToolsHost') else f"Password for {r['User']}@{r['Host']} ({RM.title(r)}).\n") +
                                        'Asked once, until you disconnect or close the program; never saved. An SSH key avoids this.', show='\u2022', parent=self.root)
            if not pw:
                return None
            self.passwords[key] = pw
        return self.passwords[key]

    def internet_password(self, r):
        """The internet password of a host outside your network: asked once, until you disconnect from it or close the program; never
        saved. '' when the host doesn't want one, None when it was cancelled."""
        from . import askwin as simpledialog
        from . import remote as RM
        key = r['Name'].lower()
        if key not in self.internet:
            pw = simpledialog.askstring('Internet password', f"{RM.title(r)} ({r['Host']}) is outside your network.\nIts internet password (set on the host; leave it empty if it has none "
                                        'turned on).\nAsked once, until you disconnect or close the program; never saved.', show='\u2022', parent=self.root)
            if pw is None:
                return None
            self.internet[key] = pw
        return self.internet[key]

    def forget_passwords(self, name):
        """The next time, that server's passwords are asked for again."""
        self.passwords.pop(name.lower(), None)
        self.internet.pop(name.lower(), None)

    def remote_env(self, remotes, outside=None):
        """Settings a run needs for these remotes (their passwords), or None if one was not given. outside: the names of those outside
        your network, when that was looked up already."""
        import re as _re
        from . import remote as RM
        env = {'ROM_NO_PROMPT': '1'}
        self.env_servers = list(remotes)   # (the run started next: when it says one of these refused the login, see password_refused)
        for r in remotes:
            if not r.get('Key') and not r.get('Agent'):
                pw = self.remote_password(r)
                if pw is None:
                    return None
                env['ROM_SFTP_PASSWORD_' + _re.sub(r'[^A-Z0-9]', '_', r['Name'].upper())] = pw
            elif r.get('ToolsHost') and (RM.is_outside(r) if outside is None else r['Name'] in outside):
                pw = self.internet_password(r)
                if pw is None:
                    return None
                if pw:
                    env['ROM_INTERNET_PASSWORD_' + _re.sub(r'[^A-Z0-9]', '_', r['Name'].upper())] = pw
        return env

    def target_arg(self):
        """The collection this window shows, said outright: a ROM_TARGET set elsewhere must never decide what a push or mirror works on."""
        t = self.target.get().strip()
        return ['--target', t] if t else []

    # being connected to a server: its own window (boardwin.py), with the devices, the messages and the auto-push tick box
    def linked_names(self):
        """The names of the servers this computer is connected to now."""
        on = self.connected()
        return {n for n, c in list(self.links.items()) if c.status()[0] == 'on'} | ({on['Name']} if on else set())

    def connected(self):
        """The server this computer is connected to now, or None."""
        c = self.connection
        return c.remote if c and c.status()[0] == 'on' else None

    def connect(self, r):
        from .allboards import Link
        from .boardwin import BoardWindow
        old = self.connection
        if old and old.remote['Name'] == r['Name'] and old.runner.running:
            old.show_one()
            return old
        link = self.links.get(r['Name'])   # (connected already, without a window)
        if not link or not link.runner.running:
            self.forget_refused(link or (old if old and old.remote['Name'] == r['Name'] else None))
            env = self.remote_env([r])
            if env is None:
                return None
            link = Link(r, self.start_connection(r, env))
        if old and self.links and old.runner.running and old.remote['Name'] != r['Name']:   # (connected to all: it stays connected, without its window)
            self.links[old.remote['Name']] = Link(old.remote, old.runner)
            old.w.destroy()
        elif old:
            old.w.destroy()
            self.end_connections([old])
        self.links.pop(r['Name'], None)
        self.auto_push.set(bool(r.get('AutoPush')))
        self.connection = BoardWindow(self, r, link.runner)
        self.show_connection()
        return self.connection

    def connection_to(self, name):
        """The connection to that server, with a window or without, or None."""
        c = self.connection
        return c if c and c.remote['Name'] == name else self.links.get(name)

    def start_connection(self, r, env):
        """Starts staying connected to a server. An earlier connection to it that is still saying goodbye ends first: they use the same files."""
        from . import board as B
        old = self.ending.pop(r['Name'], None)
        if old and old.running:
            old.kill()
            try:
                old.p.wait(5)
            except subprocess.TimeoutExpired:
                pass
        shutil.rmtree(B.folder(r), ignore_errors=True)
        return Runner(['remote', 'connect', r['Name'], '--stdin-guard'], env, guard=True)

    def end_connections(self, gone):
        for c in gone:
            self.ending[c.remote['Name']] = c.runner
            threading.Thread(target=c.runner.end, daemon=True).start()
            self.forget_refused(c)

    def forget_refused(self, c):
        """The password a server refused is asked for again the next time."""
        if c and c.status()[0] == 'refused':
            self.forget_passwords(c.remote['Name'])

    def board_windows(self):
        return [x for x in (self.connection, self.board_win, self.boards_win) if x and x.alive() and x.w.state() != 'withdrawn']

    def one_board(self, win):
        """Only one window with boards is open at a time: this one comes in the place of the other, which stays connected."""
        for o in self.board_windows():
            if o is win:
                continue
            win.w.geometry(o.w.geometry())
            if o.w.state() == 'zoomed':
                win.w.state('zoomed')
            win.all.unread = o.all.unread
            if o is self.boards_win:   # (what was being typed goes along)
                win.all.at = o.all.at
                win.all.text.set(o.all.text.get())
                o.w.destroy()
            else:
                o.w.withdraw()

    def boards_closed(self, end_all):
        """A window with the boards was closed. The connections without a window end with the last one, or when it showed all of them."""
        if self.links and (end_all or not self.board_windows()):
            gone, self.links = list(self.links.values()), {}
            self.end_connections(gone)
            for c in gone:
                self.forget_passwords(c.remote['Name'])

    def connect_all(self):
        """Connects to every paired ROM tools host, and shows their boards together."""
        from . import everywhere, remote as RM
        from .allboards import BoardsWindow, Link
        if self.joining:
            return
        hosts = [r for r in RM.read_remotes() if r.get('ToolsHost')]
        if not hosts:
            self.message('There is no computer to connect to yet: add one that hosts with these tools first (Add...).', 'Connect to all')
            return
        if not self.board_windows():
            if self.host_on():
                self.host_board()
            else:
                self.boards_win = BoardsWindow(self)
        self.board_windows()[0].show_all()
        have = self.passwords
        todo = [r for r in hosts if not everywhere.not_ready(r, False) and (not RM.needs_pairing(r) or r['Name'].lower() in have)
                and not (self.connection_to(r['Name']) and self.connection_to(r['Name']).runner.running)]
        if not todo:
            return
        self.joining, found = True, []

        def look():   # (a name that can't be found takes seconds)
            try:
                found.append(everywhere.outside_ones(todo))
            except Exception:
                found.append(set())

        def go():
            if not found:
                self.root.after(100, go)
                return
            try:
                for r in todo:
                    if not self.board_windows():   # (closed meanwhile)
                        break
                    if RM.needs_pairing(r) and r['Name'] in found[0]:
                        continue
                    c = self.connection_to(r['Name'])
                    if c and c.runner.running:
                        continue
                    self.forget_refused(c)
                    env = self.remote_env([r], found[0])
                    if env is None:   # (no password given: not this one)
                        continue
                    if c and c is self.connection:   # (the server of the open window, which had stopped)
                        c.runner = self.start_connection(r, env)
                        continue
                    self.links[r['Name']] = Link(r, self.start_connection(r, env))
            finally:
                self.joining = False
            self.boards_closed(False)
        threading.Thread(target=look, daemon=True).start()
        self.root.after(100, go)

    def disconnected(self, win):
        """The connection window was closed: only the connection ends."""
        self.end_connections([win])
        self.forget_passwords(win.remote['Name'])
        if self.connection is win:
            self.connection = None
            self.show_connection()

    def show_connection(self):
        from . import remote as RM
        r = self.connected() if self.connection else None
        self.auto_push_box.configure(state='normal' if r else 'disabled', text=f'Auto push to {RM.title(r)} when a run ends (asks first)' if r else
                                     'Auto push to a server when a run ends (connect to it first)')
        if not r:
            self.auto_push.set(False)
        elif not getattr(self, 'push_for', None):
            self.auto_push.set(bool(RM.get_remote(r['Name']).get('AutoPush')))
        self.push_for = r and r['Name']

    def save_auto_push(self):
        """Remembered with the server, for the next time this computer is connected to it."""
        from . import remote as RM
        r = self.connected()
        if r:
            RM.save_remote(dict(RM.get_remote(r['Name']), AutoPush=self.auto_push.get()))

    def offer_push(self, code, systems):
        """A run has ended: with auto push ticked, and still connected, pushes what it worked on; never without a yes."""
        from . import askwin as messagebox
        from . import remote as RM
        r = self.connected()
        if not r or not self.auto_push.get():
            return
        mine = [s for s in systems if not r.get('Systems') or s in r['Systems']]
        if not mine:
            return
        if not messagebox.askyesno('Auto push', ('The run is finished.' if code == 0 else 'The run finished with problems (see the log).') + f' Proceed with auto push to {RM.title(r)}?\n\n'
                                   f"It sends the games that server doesn't have yet ({', '.join(mine) if len(mine) < 12 else str(len(mine)) + ' systems'}).", parent=self.root):
            self.set_text(self.log, 'Auto push: not now.\n', append=True)
            return
        env = self.remote_env([r])
        if env is not None:
            self.start(['remote', 'push', r['Name'], '--only', ','.join(mine)] + self.target_arg(), f'Auto push to {RM.title(r)}', env)

    def build_servers(self, pg):
        """The Servers tab: your servers at the top, this computer as one below."""
        from tkinter import font as tkfont
        from . import askwin as messagebox
        from . import remote as RM
        from . import twoway
        tk, letters = self.tk, tkfont.Font(font=self.font)
        w = self.panel   # (what the boxes it opens belong to)
        self.label(pg, 'Your servers', 8, 4, 200, bold=True)
        lst = self.listbox(pg, 8, 26, 534, 76)
        column = gems.GemColumn(self, lst, gems.boffo, wide=36)
        Tooltip(column.canvas, [(gems.ON, 'It answers.'), (gems.AWAKE, 'It is not hosting, but it is connected to you, or its ROM Utilities is open.'),
                                (gems.OFF, 'It does not answer.'), (gems.UNKNOWN, 'Not looked at yet.'),
                                ('shades', 'It is acting Boffo: it hosts its collection right now.'),
                                'Looked at while this tab is open; nothing is logged in to for it.'])
        Tooltip(lst, 'The arrow (or a double click) shows the address, the login and the systems of a server, and hides them again.\nA right click copies its address.')
        opened = set(x for x in self.get('ServersOpen', []) or [] if isinstance(x, str))   # (the ones folded open)
        self.servers_open = opened
        shown = []   # for each line of the list: which server it is about
        said = self.label(pg, '', 212, 4, 330)
        said.configure(anchor='e')
        rclone_lbl = self.label(pg, '', 8, 316, 534)   # (or how a push is safe, when there is nothing to say about rclone)
        rclone_tip = Tooltip(rclone_lbl, '')
        picked_lbl = self.label(pg, '', 8, 104, 534)

        def acting(r):   # (it hosts right now)
            return bool(r.get('ToolsHost')) and (r['Name'] in self.linked_names() or self.watch.state(r) == gems.ON)

        def state_of(r):
            """(its gem, in a few words): is it there, and does it host?"""
            if r['Name'] in self.linked_names():
                return gems.ON, 'connected'
            s = self.watch.state(r)
            if s == gems.ON:
                return s, 'hosting now' if r.get('ToolsHost') else 'online'
            d = twoway.device_of(r) if r.get('ToolsHost') else {}
            if d.get('Now') and self.host_on():
                return gems.AWAKE, 'connected to you, not hosting'
            if d.get('Open') and self.host_on():
                return gems.AWAKE, 'open, but not hosting'
            return s, 'no answer' if s == gems.OFF else 'looking...'

        def filled(text, wide):
            """Spaces up to a width: the letters of this list are not all as wide."""
            return text + ' ' * max(2, round((wide - letters.measure(text)) / max(1, letters.measure(' '))))

        def lines(rs):
            """[(which server, the text)]"""
            out = []
            for i, r in enumerate(rs):
                v = twoway.newest_version(r, twoway.device_of(r)) if r.get('ToolsHost') else ''
                on = r['Name'] in opened
                out.append((i, filled(f"{chr(0x25bc if on else 0x25ba)} {RM.title(r)}{RM.shown_version(v)}", 260) + state_of(r)[1]))
                out += [(i, '      ' + filled(what, 62) + text) for what, text in RM.details(r)] if on else []
            return out

        def at_server():
            """Which server is picked (its place among the saved ones), or None."""
            sel = lst.curselection()
            return shown[sel[0]] if sel and sel[0] < len(shown) else None

        def pick_server(i):
            lst.selection_clear(0, 'end')
            if i in shown:
                lst.selection_set(shown.index(i))

        def fill(rs):
            now, top, rows = at_server(), lst.yview()[0], lines(rs)
            lst.delete(0, 'end')
            shown[:] = [i for i, _ in rows]
            for n, (i, text) in enumerate(rows):
                lst.insert('end', text)
                if n and shown[n - 1] == i:
                    lst.itemconfigure(n, foreground=THEME['Muted'])
            if rs:   # (the one picked stays picked; the first one to begin with)
                pick_server(min(now or 0, len(rs) - 1))
            lst.yview_moveto(top)

        def fold(i):
            rs = RM.read_remotes()
            if i is not None and i < len(rs):
                opened.symmetric_difference_update({rs[i]['Name']})
                fill(rs)
                pick_server(i)
                show_gems()
                if rs[i]['Name'] in opened:   # (its lines in sight)
                    lst.yview(shown.index(i))

        def line_at(e):
            n = lst.nearest(e.y)
            b = lst.bbox(n) if n >= 0 else None
            return n if b and b[1] <= e.y < b[1] + b[3] and n < len(shown) else None

        def clicked(e):
            n = line_at(e)
            if n is not None and shown.index(shown[n]) == n and e.x < letters.measure(chr(0x25ba) + ' ') + 6:
                fold(shown[n])
                return 'break'

        def twice(e):
            n = line_at(e)
            if n is not None:
                fold(shown[n])
            return 'break'

        def menu(e):
            n, rs = line_at(e), RM.read_remotes()
            if n is None or shown[n] >= len(rs):
                return
            i = shown[n]
            r = rs[i]
            pick_server(i)
            lst.event_generate('<<ListboxSelect>>')
            m = self.tk.Menu(lst, tearoff=0, font=self.font, bg=THEME['Input'], fg=THEME['Text'], activebackground=THEME['Border'], activeforeground=THEME['Text'])
            m.add_command(label='Hide details' if r['Name'] in opened else 'Show details', command=lambda: fold(i))
            m.add_command(label='Copy address', command=lambda: (self.root.clipboard_clear(), self.root.clipboard_append(RM.address(r))))
            m.tk_popup(e.x_root, e.y_root)

        def key(e):
            i, rs = at_server(), RM.read_remotes()
            if i is not None and i < len(rs) and (rs[i]['Name'] in opened) == (e.keysym == 'Left'):
                fold(i)
            return 'break'

        def step(e):
            """Up and down go from server to server, past the details."""
            i = at_server()
            if shown:
                pick_server(max(0, min(max(shown), (i or 0) + (1 if e.keysym == 'Down' else -1))))
                lst.see(lst.curselection()[0])
                lst.event_generate('<<ListboxSelect>>')
            return 'break'

        def picked_line(_=None):
            i = at_server()
            if i is not None:   # (a line of its details: the server itself)
                pick_server(i)
            show_gems()
        for what, do in (('<Button-1>', clicked), ('<Double-Button-1>', twice), ('<Button-3>', menu), ('<Left>', key), ('<Right>', key), ('<Up>', step), ('<Down>', step),
                         ('<<ListboxSelect>>', picked_line)):
            lst.bind(what, do)

        def refresh():
            rs = RM.read_remotes()
            fill(rs)
            exe = RM.rclone_exe()
            rclone_lbl.configure(text='A push never deletes or overwrites anything there; only Mirror... deletes, with a password.' if exe else 'rclone: not found yet (press Get rclone)')
            rclone_tip.text = '' if not exe else 'The copying is done by rclone, ' + ('which comes with these tools.' if os.path.dirname(exe) == RM.BUNDLED else f'here: {exe}')
            several = len(rs) > 1
            if self.split_big is None or self.split_big[0] != several:   # (it needs two servers)
                from . import genrewin
                if self.split_big:
                    self.split_big[1].f.destroy()
                self.split_big = (several, genrewin.split_box(self, pg))
                self.split_big[1].f.place(x=self.spread(8), y=283, height=26)
            show_gems()

        def show_gems():
            """The gems of the servers, and in a few words who is there."""
            rs, on = RM.read_remotes(), self.connected()
            if self.current == 'Servers' and str(self.root.state()) != 'iconic':
                self.watch.look(rs)
            linked = self.linked_names()
            at = at_server()
            name = RM.title(rs[at]) if at is not None and at < len(rs) else ''
            picked_lbl.configure(text=f'Picked: {name}. Test, Connect, Push, Mirror, Pull... below are for this one.' if name else 'No servers yet: press Add...' if not rs else 'Pick a server in the list.')
            states = [state_of(r)[0] for r in rs]
            first = [n == 0 or shown[n - 1] != i for n, i in enumerate(shown)]
            column.set([(gems.crowned(states[i], RM.crown_of(rs[i])), acting(rs[i])) if top and i < len(rs) else None for i, top in zip(shown, first)])
            text = f"{states.count(gems.ON) + states.count(gems.AWAKE)} of {len(rs)} online" if rs and gems.UNKNOWN not in states else 'Looking for your servers...' if rs else ''
            if on:
                here = self.connection.here()
                text = f"Connected to {RM.title(on)}" + (f", with {len(here)} other device{'' if len(here) == 1 else 's'}" if here else '')
            if len(linked) > 1 or linked and not on:
                text = f"Connected to {len(linked)} server{'' if len(linked) == 1 else 's'}"
            said.configure(text=text, fg=THEME['Good'] if linked else THEME['Muted'])

        def gem_tick():
            rs = RM.read_remotes()
            if list(lst.get(0, 'end')) != [t for _, t in lines(rs)]:   # (such as a version that was just learned, or one that started hosting)
                refresh()
            else:
                show_gems()
            self.root.after(1000, gem_tick)

        def picked(text='Pick a server in the list first.'):
            at, rs = at_server(), RM.read_remotes()
            if at is None or at >= len(rs):
                messagebox.showinfo('Your servers', text, parent=w)
                return None
            return rs[at]

        def need_rclone():
            if RM.rclone_exe():
                return True
            messagebox.showinfo('Your servers', 'rclone is needed first: press Get rclone (or install it from rclone.org).', parent=w)
            return False

        def run(args, what, r=None):
            if self.busy:
                messagebox.showinfo('Your servers', 'Something is running; wait for it to finish.', parent=w)
                return
            env = self.remote_env([r]) if r else {'ROM_NO_PROMPT': '1'}
            if env is None:
                return
            if '--split' in args:
                from . import genrewin
                env = dict(genrewin.split_env(self), **env)
            self.start(args, what, env)

        def ask_trust(r, what):
            """True: remembered already; '--trust': you just agreed to its key; None: no."""
            if not RM.known_keys(r):
                try:
                    keys = RM.scan_keys(r)
                except SystemExit as e:
                    messagebox.showerror(what, str(e), parent=w)
                    return None
                fps = '\n'.join(f'{t}  {RM.fingerprint(b)}' for t, b in keys)
                if not messagebox.askyesno('Trust this server?', f"{r['Host']} has not been seen before. Its key fingerprints:\n\n{fps}\n\n"
                                           + ('Compare them with the one the host shows in its window (How to act Boffo...). ' if r.get('ToolsHost') else
                                              'Compare them with the server\'s own (on the server: ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub). ') +
                                           'Trust it? Later connections stop if its key ever changes.', parent=w):
                    return None
                return '--trust'
            return True

        def pair_first(r, what):
            """A ROM tools host this computer has no key for: offers to pair now."""
            home = '' if RM.is_outside(r) else '\n\n(On your own network its home password works too, if it has one: press No, then Test.)'
            if messagebox.askyesno(what, f"This computer is not paired with {RM.title(r)} yet, so it can't log in there.\n\nOn that computer, press Act Boffo "
                                   f"(start hosting), then How to act Boffo..., Pair a device... It shows a one-time code to type here.\n\nPair now?{home}", parent=w):
                pair(r)

        def usable(r, what):
            """May this one be used yet? If not, says what comes first: pairing for a ROM tools host, a test for another server."""
            if RM.needs_pairing(r) and (RM.is_outside(r) or not RM.known_keys(r)):
                pair_first(r, what)
                return False
            if not RM.known_keys(r):
                messagebox.showinfo(what, 'Test it first, to check the login and trust the server\'s key.', parent=w)
                return False
            return True

        def test():
            r = picked()
            if r and need_rclone() and RM.needs_pairing(r) and RM.is_outside(r):   # (only a key gets in from outside)
                pair_first(r, 'Test')
                return
            trusted = ask_trust(r, 'Test') if r and need_rclone() else None
            if trusted:
                run(['remote', 'test', r['Name']] + (['--trust'] if trusted == '--trust' else []), f"Test {RM.title(r)}", r)

        def pair(r=None):
            from . import askwin as simpledialog
            r = r or picked('Pair... lets this computer in at another one: pick that one in the list first (Add... it if it is not there).\n\nTo let a device in here, press Act Boffo (start hosting), then How to act Boffo..., Pair a device...')
            if not r or not need_rclone():
                return
            if not r.get('ToolsHost'):
                messagebox.showinfo('Pair', f'{RM.title(r)} is not a ROM tools host. For another server, press Edit..., Key help..., Send my key.\n\nTo let a device in here, press Act Boffo (start hosting), then How to act Boffo..., Pair a device...', parent=w)
                return
            if self.busy:
                messagebox.showinfo('Your servers', 'Something is running; wait for it to finish.', parent=w)
                return
            trusted = ask_trust(r, 'Pair')
            if not trusted:
                return
            code = simpledialog.askstring('Pair', f'On {RM.title(r)}: How to act Boffo..., Pair a device... Type the code it shows. Only your public key is sent, and it is approved there:', parent=w)
            if not (code or '').strip():
                return
            from . import vouch
            if vouch.is_code(code):   # (one from Vouch...: its own way in, with the host's address filled in)
                self.on_vouch()
                self.vouch_win.host.set(vouchwin.address(r['Host'], r.get('Port') or 22))
                self.vouch_win.typed.set(code.strip())
                self.vouch_win.knocks()
                return
            self.start(['remote', 'pair', r['Name']] + (['--trust'] if trusted == '--trust' else []), f'Pair with {RM.title(r)}', {'ROM_NO_PROMPT': '1', 'ROM_PAIR_CODE': code.strip()})

        def push(plan):
            r = picked()
            if not r or not need_rclone():
                return
            if self.push_to_handheld(r, plan) or not usable(r, 'Push'):
                return
            run(['remote', 'push', r['Name']] + self.target_arg() + (['--plan'] if plan else []), f"{'Preview push' if plan else 'Push'} to {RM.title(r)}", r)

        def mirror():
            r = picked()
            if not r or not need_rclone():
                return
            if self.push_to_handheld(r, None) or not usable(r, 'Mirror'):
                return
            ans = messagebox.askyesnocancel('Mirror', f"Push to {RM.title(r)}, then DELETE there the games your collection no longer has "
                                            f"({', '.join(r.get('Systems') or []) or 'all systems'}).\n\n"
                                            'Yes: push and delete now (each file is listed in the log).\n'
                                            'No: only show what would be sent and deleted.\nCancel: nothing.', icon='warning', parent=w)
            if ans is None:
                return
            extra = {}
            if ans and r.get('ToolsHost'):   # the host checks it, and moves the games to its own trash
                from . import askwin as simpledialog
                pw = simpledialog.askstring('Delete password of the host', f"Delete password of {RM.title(r)}. It is set on that computer (How to act Boffo...), "
                                            'which checks it and moves the games to its trash folder:', show='\u2022', parent=w)
                if not pw:
                    return
                extra['ROM_DELETE_PASSWORD'] = pw
            elif ans:
                from . import askwin as simpledialog
                if not RM.mirror_pw_set():
                    messagebox.showinfo('Mirror', 'Deleting needs a mirror password, so that it never happens by accident. None is set yet: choose one now.', parent=w)
                    pw = mirror_pw()
                else:
                    pw = simpledialog.askstring('Mirror password (this computer)', f"Mirror password, to delete on {r['Name']}:", show='\u2022', parent=w)
                if not pw:
                    return
                if not RM.check_mirror_pw(pw):
                    messagebox.showerror('Mirror', 'That is not the mirror password; nothing was done.', parent=w)
                    return
                extra['ROM_MIRROR_PASSWORD'] = pw
            if self.busy:
                messagebox.showinfo('Your servers', 'Something is running; wait for it to finish.', parent=w)
                return
            env = self.remote_env([r])
            if env is None:
                return
            env.update(extra)
            self.start(['remote', 'push', r['Name'], '--mirror'] + self.target_arg() + ([] if ans else ['--plan']), f"{'Mirror' if ans else 'Preview mirror'} to {RM.title(r)}", env)

        def missing():
            r = picked()
            if not r or not need_rclone():
                return
            if not usable(r, 'Missing on the server'):
                return
            self.server_missing(r, None)

        def pull():
            r = ready('Pull new games')
            if not r:
                return
            some = self.pull_systems(r)
            if some is None:
                return
            from . import genrewin

            def go(plan):
                run(['remote', 'pull', r['Name'], '--only', ','.join(some)] + self.target_arg() + self.rule_args(True) + genrewin.args(self) + genrewin.split_args(self) + ([] if self.step_art.get() else ['--no-art'])
                    + (['--plan'] if plan else []), f"{'Preview pull' if plan else 'Pull'} from {RM.title(r)}", r)
            self.pull_win = genrewin.PullWindow(self, RM.title(r), self.pull_rules(some), go)

        def ready(what):
            r = picked()
            if not r or not need_rclone():
                return None
            if not self.target.get().strip():
                messagebox.showinfo(what, 'Choose the folder of your collection first (Collection tab): that is where the games go.', parent=w)
                return None
            if not usable(r, what):
                return None
            return r

        def choose():
            r = ready('Choose games')
            if r:
                self.server_games(r, None)

        def mirror_pw(w=w):
            from . import askwin as simpledialog
            at, rs = at_server(), RM.read_remotes()
            if at is not None and at < len(rs) and rs[at].get('ToolsHost'):   # (it has a password of its own)
                messagebox.showinfo('Mirror password', f"{RM.title(rs[at])} is a ROM tools host: its delete password is set on that computer. There: "
                                    'How to act Boffo..., then Set password... next to "Delete password".\n\nMirror asks you for that one. '
                                    'The mirror password here is only for other servers (a NAS...).', parent=w)
                return
            old = None
            if RM.mirror_pw_set():
                old = simpledialog.askstring('Mirror password (this computer)', 'Current mirror password:', show='\u2022', parent=w)
                if old is None:
                    return
                if not RM.check_mirror_pw(old):
                    messagebox.showerror('Mirror password (this computer)', 'That is not the current mirror password; nothing was changed.', parent=w)
                    return
            new = simpledialog.askstring('Mirror password (this computer)', 'New mirror password (at least 6 characters). Deletes (Mirror) from this computer need it; '
                                         'only a salted hash is kept:', show='\u2022', parent=w)
            if not new:
                return
            if simpledialog.askstring('Mirror password (this computer)', 'Once more:', show='\u2022', parent=w) != new:
                messagebox.showerror('Mirror password (this computer)', 'The two did not match; nothing was changed.', parent=w)
                return
            try:
                RM.set_mirror_pw(new, old)
            except SystemExit as e:
                messagebox.showerror('Mirror password (this computer)', str(e), parent=w)
                return
            messagebox.showinfo('Mirror password (this computer)', 'Mirror password ' + ('changed.' if old else 'set.'), parent=w)
            return new
        self.mirror_password = mirror_pw   # (Edit... has its button)

        def remove():
            r = picked()
            if r and messagebox.askyesno('Forget', f"Forget {RM.title(r)}? Nothing on it is touched.", parent=w):
                RM.delete_remote(r['Name'])
                self.forget_passwords(r['Name'])
                if r['Name'] in self.links:
                    self.end_connections([self.links.pop(r['Name'])])
                refresh()

        def get_rclone():
            if messagebox.askyesno('Get rclone', 'Download rclone (free, from rclone.org) for this computer into your own folder? '
                                   'It is checked against rclone\'s published checksums.', parent=w):
                run(['remote', 'get-rclone'], 'Get rclone')

        def connect():
            r = picked()
            if not r or not need_rclone():
                return
            if not usable(r, 'Connect'):
                return
            self.connect(r)

        def all_servers(action):
            if not need_rclone():
                return
            title = 'Push to all' if action == 'push' else 'Pull from all'
            if not RM.read_remotes():
                messagebox.showinfo(title, 'There are no servers yet: press Add... first.', parent=w)
            elif self.busy:
                messagebox.showinfo(title, 'Something is running; wait for it to finish.', parent=w)
            elif not self.target.get().strip():
                messagebox.showinfo(title, 'Choose the folder of your collection first (Collection tab).', parent=w)
            else:
                from .allwin import AllServers
                self.all_win = AllServers(self, action)

        def buttons(y, row, x=8):
            for text, wd, cmd, tip in row:
                b = self.button(pg, text, x, y, wd, 26, 'primary' if text == 'Connect' else '', command=cmd)
                if text == 'Mirror...':
                    gems.burning(self, b)
                if tip:
                    Tooltip(b, tip)
                x += wd + 6
        buttons(128, [
            ('Add...', 102, lambda: self.remote_form(w, None, refresh), 'An SFTP server, NAS or handheld, or a computer that acts Boffo (it hosts its collection with these tools).'),
            ('Edit...', 102, lambda: (lambda r: r and self.remote_form(w, r, refresh))(picked()), 'Changes how the picked server is reached: name, address, login and systems. Its mirror password is there too.'),
            ('Forget', 102, remove, 'Takes the picked server off this list. Nothing on the server is touched.'),
            ('Test', 102, test, 'Checks that the login works. The first time it also shows the fingerprint that tells the server is the real one.'),
            ('Pair...', 102, pair, 'For a computer that acts Boffo (hosts its collection): it lets this computer in with its key,\nso no password is needed any more. Type the one-time code it shows, and approve it there. No test is needed first.')])
        buttons(160, [
            ('Connect', 129, connect, 'Stay connected without pushing or pulling anything: opens a window of its own with your devices that are\n'
                                     'connected now, and a message board they all share. Close it to disconnect.'),
            ('Preview push', 129, lambda: push(True), 'Lists what Push new games would send. Nothing is sent.'),
            ('Push new games', 129, lambda: push(False), "Sends the picked server the games it doesn't have yet. Nothing there is overwritten or deleted."),
            ('Mirror...', 129, mirror, 'Makes the server the same as your collection: sends what it lacks, then DELETES there what you no longer have.\n'
                                       'It can show first what would go, and deletes only with a password. Never automatic.')])
        # (a package that brings rclone needs no button for it: the others share its place)
        brought = RM.brings_rclone()
        more = (19, 29, 35, 3) if brought else (0, 0, 0, 0)
        buttons(192, [
            ('Pull new games...', 110 + more[0], pull, 'Fetch the games your collection is missing, and add them: for the systems ticked on the Collection tab,\nas your own rules and regions want them. You can pull only the genres you like.'),
            ('Choose games...', 100 + more[1], choose, 'See every game on that server and tick the ones you want. Those are fetched whatever your rules say,\nand go on your always-keep list, so they stay from then on.'),
            ('Missing here...', 94 + more[2], lambda: self.open_list('missing'), MINE_TIP + '\nThe server picked above makes no difference to this list.'),
            ('Missing on server...', 126 + more[3], missing, "The games the server picked above doesn't have: what your collection has and it lacks,\n"
                                               'and, for a computer with these tools, what its own missing-games lists say.')] + ([] if brought else [
            ('Get rclone', 80, get_rclone, 'The free program that does the copying (rclone.org). For a Mac, or when these tools run on a Python of your own:\n'
                                           'the Windows and Linux packages bring it, and have no such button.')]))
        self.label(pg, 'All of your servers:', 8, 228, 118)
        buttons(226, [
            ('Connect to all', 98, lambda: need_rclone() and self.connect_all(), 'Stay connected to every ROM tools host this computer is paired with, and see their message boards together.\nNothing is pushed or pulled.'),
            ('Push to all...', 98, lambda: all_servers('push'), 'Send every server you tick the games it doesn\'t have yet, one after the other.\nServers that are off, or that refuse pushes from this computer, are skipped. Nothing is deleted.'),
            ('Pull from all...', 98, lambda: all_servers('pull'), 'Fetch the games your collection is missing from every server you tick, one after the other:\nfor the systems ticked on the Collection tab, as your own rules and regions want them.'),
            ('Vouch...', 98, self.on_vouch, 'Let a new computer of yours in at your hosts from here, with a code: nobody has to be at the hosts.\nThe new computer types its code here too.')], 132)
        self.auto_push = self.check(pg, '', 8, 256, False, 534)
        self.auto_push_box = pg.winfo_children()[-1]
        self.auto_push_box.configure(command=self.save_auto_push, disabledforeground=THEME['Muted'])
        Tooltip(self.auto_push_box, 'After a run, offers to push what it worked on to the server you are connected to.\nIt always asks first; untick it for a run that should stay on this computer.')

        # this computer as the server
        self.label(pg, 'This computer as the server', 8, 340, 220, bold=True)
        self.host_state = self.label(pg, '', 232, 340, 310)
        self.label(pg, 'Collection to host:', 8, 364, 110)
        self.host_target = self.entry(pg, self.get('HostTarget', ''), 122, 363, 238)
        self.host_target_box = pg.winfo_children()[-1]
        self.host_target_box.configure(disabledbackground=THEME['Surface'], disabledforeground=THEME['Muted'])
        Tooltip(self.host_target_box, 'Blank: your collection, as on the Collection tab. Another folder here is only for hosting: runs, pushes and pulls\n'
                                      'on this computer keep using the Collection tab. Games your devices send go into the hosted collection.')
        self.host_same = self.label(pg, '', 126, 364, 230)
        self.host_same.configure(bg=THEME['Input'])
        self.host_same.bind('<Button-1>', lambda e: self.host_target_box.focus_set())
        self.host_target_box.bind('<FocusIn>', lambda e: self.show_host_target())
        self.host_target_box.bind('<FocusOut>', lambda e: self.show_host_target())
        self.host_target.trace_add('write', lambda *_: self.show_host_target())
        self.host_browse = self.button(pg, 'Browse...', 366, 362, 84, command=lambda: self._browse(self.host_target, 'The collection to host'))
        Tooltip(self.host_browse, 'Chooses another collection to host than your own.')
        self.host_clear = self.button(pg, 'Use mine', 456, 362, 86, command=lambda: self.host_target.set(''))
        Tooltip(self.host_clear, 'Hosts your own collection again, the one on the Collection tab.')
        self.btn_go = self.button(pg, 'Act Boffo (start hosting)', 8, 396, 204, 28, 'primary', command=lambda: self.host_toggle(self.root))
        Tooltip(self.btn_go, 'Makes this computer a host: your devices can pull games from the collection above and push new ones to it,\nuntil you press Stop hosting or close this program.')
        self.btn_host = self.button(pg, 'How to act Boffo...', 218, 396, 158, 28, command=self.on_host)
        Tooltip(self.btn_host, 'The settings of the host: port, passwords, the devices that may log in, pairing a new one, what they may send you,\nand who connected.')
        b = self.btn_board = self.button(pg, 'Message board...', 382, 396, 160, 28, command=self.host_board)
        Tooltip(b, 'Your devices that are connected now, and the messages they and this computer leave for each other.\nA number: that many you have not read yet. It is a window of its own; closing it keeps hosting on.')
        self.host_gems = gems.GemStrip(self, pg, 8, 434, 534, 34, self.host_board)
        self.hover_tip(self.host_gems.canvas, ['Your devices:'] + gems.TOLD + [(gems.ON + gems.CROWN, 'A full trophy case.')])
        self.host_spinner = gems.Spinner(self, pg, 212, 343, THEME['Surface'])
        self.refresh_servers = refresh
        self.current = ''
        refresh()
        self.root.after(1000, gem_tick)
        self.root.after(1200, self.unread_tick)
        self.show_connection()
        self.show_host()

    def show_host_target(self):
        """Says 'Same as the Collection tab' in the empty box."""
        if self.host_target.get().strip() or self.root.focus_get() is self.host_target_box:
            self.host_same.place_forget()
        else:
            self.host_same.configure(text='Same as the Collection tab')
            self.host_same.place(x=self.spread(126), y=364, width=self.spread(230))

    def hosted(self):
        """The collection that is hosted, or would be: a folder of its own, else the target folder."""
        return (self.host_on() and self.host_folder) or self.host_target.get().strip() or self.target.get().strip()

    def pull_systems(self, r=None):
        """The systems a pull fetches: those ticked on the Collection tab (of them, the ones this server was saved for). None, and a
        message, when there are none, or no region is ticked."""
        ticked = self.selected_systems()
        some = [s for s in ticked if not r or not r.get('Systems') or s in r['Systems']]
        if some and self.region_order():
            return some
        self.message('Tick at least one system first (Collection tab): a pull fetches games for those.' if not ticked else
                     f"None of the systems ticked on the Collection tab are among this server's own ({', '.join(r['Systems'])}). Tick one of those, or change the server's (Edit...)." if not some else
                     'Tick at least one region first (Regions tab).', 'Pull')
        return None

    def pull_rules(self, some):
        """What a pull will and won't fetch, for its question."""
        cats = [CATEGORY_SWITCHES[k] for k, v in self.cat_vars.items() if v.get()] + [OTHER_SWITCHES[k] for k, v in self.other_vars.items() if v.get()]
        cats = [re.sub(r' \(.*|:.*', '', x) for x in cats]
        return (f"Systems (Collection tab): {'all' if len(some) == len(SYSTEM_LIST) else ', '.join(some)}\nRegions (Regions tab): {', '.join(self.region_order())}\n"
                f"Left out (Rules tab): {', '.join(cats) or 'nothing'}")

    def server_missing(self, r, parent):
        """Fetches the games a server doesn't have, and shows them."""
        return self.server_list(r, parent, 'missing', 'server', 'Missing on the server')

    def server_games(self, r, parent):
        """Fetches the list of every game on a server, to tick the ones to get."""
        return self.server_list(r, parent, 'games', 'games', 'Games on the server', self.rule_args(True))

    def get_games(self, r, files):
        """Fetches the games ticked in that list."""
        from . import genrewin, remote as RM
        env = self.remote_env([r])
        if env is None:
            return
        env = dict(genrewin.split_env(self), **env)
        path = C.user_file('picked-games.txt')
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(''.join(x + '\n' for x in files))
        self.start(['remote', 'pull', r['Name'], '--pick', path] + self.target_arg() + self.rule_args(True) + genrewin.split_args(self) + ([] if self.step_art.get() else ['--no-art']),
                   f'Get games from {RM.title(r)}', env)

    def get_from(self, has):
        """Fetches the games in what nextup.servers_with gave, from as many servers as it takes. Split between servers, every one that has some helps."""
        from . import genrewin, nextup as N, remote as RM
        some = N.fewest(has)
        if len(some) < 2:   # (others may still help with it)
            for r, games in some:
                self.get_games(r, [f for _, there in games for f in there])
            return
        split = genrewin.split_args(self)
        if split:
            some = has
        env = self.remote_env([r for r, _ in some])
        if env is None:
            return
        path = C.user_file('picked-games.txt')
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(''.join(x + '\n' for x in dict.fromkeys(x for _, games in some for _, there in games for x in there)))
        names = {r['Name'] for r, _ in some}
        args = ['remote', 'pull', '--all', '--pick', path]
        for r in RM.read_remotes():
            if r['Name'] not in names:
                args += ['--except', r['Name']]
        self.start(args + self.target_arg() + self.rule_args(True) + split + ([] if self.step_art.get() else ['--no-art']), f'Get games from {len(some)} servers', env)

    def on_cover_wall(self):
        from . import coverwall
        t = self.target.get().strip()
        if not t or not os.path.isdir(t):
            return self.message('Choose where your collection is first: it shows the boxes of your own games.', 'Cover wall')
        coverwall.show(self)

    def on_next(self, kind):
        """What should I play next, or get next?"""
        from . import nextwin
        from .picklists import systems
        title = nextwin.GET if kind == 'get' else nextwin.PLAY
        t = self.target.get().strip()
        if not systems(t, 'games'):
            self.message('No collection here yet: choose its folder on the Collection tab and press Make it Boffo! first.', title)
            return
        if kind == 'get' and not systems(t, 'missing'):
            self.message('There is no list of missing games in this collection yet: press Make it Boffo! with List missing games ticked first.', title)
            return
        old = getattr(self, 'next_win', None)
        if old and old.w.winfo_exists():
            if old.KIND == kind:
                old.w.lift()
                return
            old.close()
        self.sync_env()
        self.next_win = (nextwin.Get if kind == 'get' else nextwin.Play)(self)

    def ask_servers(self, parent, title):
        """Fetches the list of games of each of your servers. Whether any of them gave it."""
        from . import remote as RM
        return bool([r for r in RM.read_remotes() if self.ask_server(r, parent, 'games', title) is not None])

    def server_list(self, r, parent, action, mode, title, extra=()):
        from .listwin import ListWindow
        note = self.ask_server(r, parent, action, title, extra)
        return None if note is None else ListWindow(self, mode, server=r, note=note, parent=parent)

    def ask_server(self, r, parent, action, title, extra=()):
        """Runs remote games or remote missing for a server: its note ('' for none), or None when that did not work out."""
        from . import askwin as messagebox
        from . import remote as RM
        if self.busy:
            messagebox.showinfo(title, 'Something is running; wait for it to finish.', parent=parent)
            return None
        env = self.remote_env([r])
        if env is None:
            return None
        self.sync_env()
        env = dict(tool_env(), PYTHONIOENCODING='utf-8', **env)
        self.open_busy(f'Asking {RM.title(r)} what it has...')
        try:
            code, text = self.quiet(romtools_cmd() + ['remote', action, r['Name']] + self.target_arg() + list(extra), env=env, encoding='utf-8')
        finally:
            self.close_busy()
        if code:
            lines = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith(('Log: ', 'The full log', 'Collection: ', 'Target:', 'Missing games of', 'Games on '))]
            if REFUSED.search(text):
                self.forget_passwords(r['Name'])
            messagebox.showerror(title, '\n'.join(lines[-6:]) or 'The list could not be fetched.', parent=parent)
            return None
        return next((l.strip()[6:] for l in text.splitlines() if l.strip().startswith('Note: ')), '')

    def on_key_help(self, parent, key_var=None, login_var=None):
        """How to make an SSH key and add it to the server; can make one and copy its public key."""
        from . import askwin as messagebox
        from . import remote as RM
        tk = self.tk
        w = tk.Toplevel(parent, bg=THEME['Surface'])
        w.title('SSH key help')
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'720x560+{parent.winfo_rootx() + 10}+{max(0, parent.winfo_rooty() - 60)}')
        txt = tk.Text(w, font=self.font, bg=THEME['Input'], fg=THEME['Text'], relief='flat', wrap='word', padx=10, pady=8,
                      highlightthickness=1, highlightbackground=THEME['Border'])
        txt.place(x=12, y=12, width=696, height=464)
        tk.Label(w, text='Advanced: Send my key gives this computer a login on that server. Use it with care. For a ROM tools host, Pair... is safer.',
                 font=self.font, fg=THEME['Gold'], bg=THEME['Surface'], anchor='w').place(x=12, y=484, width=696)

        def fill():
            key = RM.key_file()
            pub = RM.public_key(key)
            body = RM.KEY_GUIDE.format(key=key)
            if pub:
                body = f'Your key: {key}\nIts public key (the line to add on the server):\n{pub}\n\n' + body
            txt.configure(state='normal')
            txt.delete('1.0', 'end')
            txt.insert('1.0', body)
            txt.configure(state='disabled')

        def make():
            try:
                key, made = RM.make_key()
            except SystemExit as e:
                messagebox.showerror('Make a key', str(e), parent=w)
                return
            if key_var is not None:
                key_var.set(key)
                if login_var is not None:
                    login_var.set('key')
            fill()
            messagebox.showinfo('Make a key', ('Made your key: ' if made else 'Your key is already there: ') + key +
                                '\n\nNext: add its public key to the server (step 2; Copy public key helps).', parent=w)

        def copy():
            pub = RM.public_key(RM.key_file())
            if not pub:
                messagebox.showinfo('Copy public key', 'Make a key first (or copy the .pub file of your own key).', parent=w)
                return
            w.clipboard_clear()
            w.clipboard_append(pub)
            messagebox.showinfo('Copy public key', 'The public key is on the clipboard: paste it on the server (step 2).', parent=w)

        def send(btn):
            if not self.settings.get('KeyNoteRead') and not self.key_note(w, True):
                return
            rs = [r for r in RM.read_remotes() if not r.get('ToolsHost') and (RM.sent_key(r) or not r.get('Key') and not r.get('Agent'))]
            if not rs:
                messagebox.showinfo('Send my key', 'None of your servers logs in with a password. Add the server first (with its password), '
                                    'press Test once, then send your key to it. (For a ROM tools host: press Pair... instead.)', parent=w)
                return
            menu = tk.Menu(w, tearoff=0, bg=THEME['Input'], fg=THEME['Text'])
            for r in rs:
                menu.add_command(label=RM.describe(r), command=lambda r=r: send_to(r))
            menu.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() - 22 * len(rs) - 6)

        def send_to(r):
            if not RM.public_key(RM.key_file()):
                if not messagebox.askyesno('Send my key', 'You have no key yet. Make one now?', parent=w):
                    return
                try:
                    RM.make_key()
                except SystemExit as e:
                    messagebox.showerror('Make a key', str(e), parent=w)
                    return
            if not RM.known_keys(r):
                messagebox.showinfo('Send my key', f"Test {RM.title(r)} first, to check the login and trust the server's key.", parent=w)
                return
            push = self.key_ask(w, r)
            if push is None:
                return
            if self.busy:
                messagebox.showinfo('Send my key', 'Something is running; wait for it to finish.', parent=w)
                return
            env = self.remote_env([dict(r, Key='')])   # the password, also when it logs in with the key already: a pull only key can't change its line
            if env is None:
                return
            top = w
            while top is not None and top is not self.root:   # close this and the dialogs under it: the log shows what happens
                nxt = top.master
                top.destroy()
                top = nxt
            self.start(['remote', 'send-key', r['Name']] + (['--allow-push'] if push else []), f"Send my key to {RM.title(r)}", env)

        self.button(w, 'Make a key for me', 12, 516, 154, 30, 'primary', command=make)
        self.button(w, 'Copy public key', 172, 516, 130, 30, command=copy)
        sb = self.button(w, 'Send my key to a server...', 308, 516, 194, 30)
        sb.configure(command=lambda: send(sb), fg=THEME['Gold'], highlightbackground=THEME['Gold'])
        Tooltip(sb, 'Advanced, use with care. For a server you log into with a password: adds your key to its ~/.ssh/authorized_keys,\n'
                    'limited to file transfer, then switches the server to the key. Send it again to change what it may do.')
        Tooltip(self.button(w, 'Safety notes...', 508, 516, 104, 30, command=lambda: self.key_note(w)), 'What sending your key means, and how to do it safely.')
        self.button(w, 'Close', 618, 516, 90, 30, command=w.destroy)
        fill()
        return w

    def key_note(self, parent, must=False):
        """What sending your key means. must: the first time, it has to be read before the key can be sent. Returns whether to go on."""
        from . import remote as RM
        tk = self.tk
        w = tk.Toplevel(parent, bg=THEME['Surface'])
        w.title('Before you send your key' if must else 'Safety notes: sending your key')
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'720x560+{parent.winfo_rootx() + 20}+{max(0, parent.winfo_rooty() - 40)}')
        head, body = RM.KEY_NOTE.strip().split('\n\n', 1)
        tk.Label(w, text=head, font=self.head, fg=THEME['Gold'], bg=THEME['Surface'], anchor='w').place(x=12, y=10, width=696)
        txt = tk.Text(w, font=self.font, bg=THEME['Input'], fg=THEME['Text'], relief='flat', wrap='word', padx=10, pady=8,
                      highlightthickness=1, highlightbackground=THEME['Border'])
        txt.place(x=12, y=36, width=696, height=466)
        txt.insert('1.0', re.sub(r'(?<!\n)\n(?![\n-])\s*', ' ', body))   # the window wraps the lines itself
        txt.configure(state='disabled')
        went = []

        def go():
            went.append(True)
            self.settings['KeyNoteRead'] = True
            self.save_settings()
            w.destroy()
        if must:
            seen = self.check(w, 'I have read this', 12, 520, False, 300)
            b = self.button(w, 'Continue', 508, 516, 100, 30, 'primary', command=go)
            self.enable(b, False)
            seen.trace_add('write', lambda *a: self.enable(b, seen.get()))
        self.button(w, 'Cancel' if must else 'Close', 618, 516, 90, 30, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        parent.wait_window(w)
        if parent.winfo_exists():
            parent.grab_set()
        return bool(went)

    def key_ask(self, parent, r):
        """Asks what the key may do on that server. True: pull and push; False: pull only; None: don't send it."""
        from . import remote as RM
        tk = self.tk
        w = tk.Toplevel(parent, bg=THEME['Surface'])
        w.title('Send my key')
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'560x300+{parent.winfo_rootx() + 60}+{parent.winfo_rooty() + 60}')
        tk.Label(w, text=f"{'Send your key again' if r.get('Key') else 'Add your key'} to {r['User']}@{r['Host']} ({RM.title(r)})?", font=self.bold, fg=THEME['Gold'],
                 bg=THEME['Surface'], anchor='w').place(x=16, y=12, width=528)
        tk.Label(w, text="It logs in with the password once more and puts the key's line in ~/.ssh/authorized_keys there, labelled with "
                         f"{r['Name']} and this computer's name (the old file is kept). The key can only transfer files.",
                 font=self.font, fg=THEME['Text'], bg=THEME['Surface'], anchor='nw', justify='left', wraplength=528).place(x=16, y=40, width=528, height=62)
        may, out = tk.StringVar(value='pull'), []
        for y, v, text, more in ((106, 'pull', 'Pull only (safest)', 'It can read files there, and change or delete nothing.'),
                                 (160, 'push', 'Pull and push', 'It can also change and delete whatever that account can.')):
            tk.Radiobutton(w, text=text, value=v, variable=may, font=self.font, anchor='w', fg=THEME['Text'], bg=THEME['Surface'], activebackground=THEME['Surface'],
                           activeforeground=THEME['Text'], selectcolor=THEME['Input'], bd=0, highlightthickness=0).place(x=16, y=y, width=528, height=22)
            tk.Label(w, text=more, font=self.font, fg=THEME['Muted'], bg=THEME['Surface'], anchor='w').place(x=36, y=y + 22, width=508)

        def go():
            out.append(may.get() == 'push')
            w.destroy()
        self.button(w, 'Safety notes...', 16, 254, 110, 30, command=lambda: self.key_note(w))
        self.button(w, 'Send my key', 340, 254, 110, 30, 'primary', command=go)
        self.button(w, 'Cancel', 456, 254, 90, 30, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        parent.wait_window(w)
        if parent.winfo_exists():
            parent.grab_set()
        return out[0] if out else None

    def remote_form(self, parent, r, done):
        """Add or change a remote."""
        from . import pickwin as filedialog
        from . import askwin as messagebox
        from . import remote as RM
        from .update import ALL
        tk = self.tk
        r = dict(r or {'Name': '', 'Host': '', 'Port': 22, 'User': '', 'Path': '', 'Key': '', 'Agent': False, 'AutoPush': False, 'Systems': []})
        w = tk.Toplevel(parent, bg=THEME['Surface'])
        w.title('Edit server' if r['Name'] else 'Add a server')
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'560x454+{parent.winfo_rootx() + 20}+{parent.winfo_rooty() + 20}')
        fields, boxes = {}, {}
        for i, (k, label) in enumerate((('Name', 'Name'), ('Nickname', 'Nickname (optional)'), ('Host', 'Server or handheld'), ('Port', 'SSH port'), ('User', 'User'),
                                        ('Path', 'Folder there'))):
            tk.Label(w, text=label, font=self.font, fg=THEME['Text'], bg=THEME['Surface'], anchor='w').place(x=16, y=16 + i * 30, width=130)
            fields[k] = self.entry(w, str(r.get(k) or ''), 150, 14 + i * 30, 394)
            boxes[k] = w.winfo_children()[-1]
        login = tk.StringVar(value='key' if r.get('Key') else 'agent' if r.get('Agent') else 'password')
        th = self.check(w, 'Is it Boffo? (it runs these tools and hosts its collection)', 146, 194, r.get('ToolsHost'), 400)

        Tooltip(w.winfo_children()[-1], 'Tick it for a computer with these ROM tools that acts Boffo (hosts its collection): you can then pair with it.\n'
                                        'Leave it off for a NAS, a handheld or any other SFTP server, also when a finished collection is on it.')

        def kind(*_):   # a ROM tools host needs no user and no folder
            on = th.get()
            for k in ('User', 'Path'):
                boxes[k].configure(state='disabled' if on else 'normal', disabledbackground=THEME['Surface'])
            if fields['Port'].get().strip() in ('', '22', '2022'):
                fields['Port'].set('2022' if on else '22')
        if r.get('ToolsHost'):
            fields['User'].set('')
            for k in ('User', 'Path'):
                boxes[k].configure(state='disabled', disabledbackground=THEME['Surface'])
        th.trace_add('write', kind)
        y = 224
        tk.Label(w, text='Log in with', font=self.font, fg=THEME['Text'], bg=THEME['Surface'], anchor='w').place(x=16, y=y + 2, width=130)
        for i, (v, t) in enumerate((('key', 'SSH key file'), ('agent', 'SSH agent'), ('password', 'Password (asked, never saved)'))):
            tk.Radiobutton(w, text=t, variable=login, value=v, font=self.font, fg=THEME['Text'], bg=THEME['Surface'], selectcolor=THEME['Input'],
                           activebackground=THEME['Surface'], activeforeground=THEME['Text'], anchor='w').place(x=150 + i * 100, y=y, width=194 if i == 2 else 98)
        key = self.entry(w, r.get('Key') or '', 150, y + 28, 300)
        b = self.button(w, 'Key help...', 16, y + 26, 100, 26, command=lambda: self.on_key_help(w, key, login))
        Tooltip(b, 'How to make an SSH key and add it to your server (can make one for you).')
        self.button(w, 'Browse...', 456, y + 26, 88, 26, command=lambda: key.set(filedialog.askopenfilename(parent=w, title='Your SSH private key', initialdir=next((p for p in (os.path.dirname(key.get().strip()), os.path.expanduser('~/.ssh')) if p and os.path.isdir(p)), None)) or key.get()))
        tk.Label(w, text='Systems (blank = all)', font=self.font, fg=THEME['Text'], bg=THEME['Surface'], anchor='w').place(x=16, y=y + 62, width=134)
        systems = self.entry(w, ','.join(r.get('Systems') or []), 150, y + 60, 394)
        tk.Label(w, text='A push never deletes or overwrites anything there (only Mirror... deletes, with a password).', font=self.font,
                 fg=THEME['Muted'], bg=THEME['Surface'], anchor='w').place(x=16, y=y + 96, width=528)

        def save():
            n = {k: v.get().strip() for k, v in fields.items()}
            if th.get():
                n.update(User='collection', Path='')
            if not n['Name'] or not n['Host'] or not n['User']:
                messagebox.showinfo('Server', 'Name, server and user are needed.', parent=w)
                return
            try:
                port = int(n['Port'] or (2022 if th.get() else 22))
            except ValueError:
                messagebox.showinfo('Server', 'The port is a number (usually 22).', parent=w)
                return
            sy = [x.strip().upper() for x in systems.get().split(',') if x.strip()]
            bad = [x for x in sy if x not in ALL]
            if bad:
                messagebox.showinfo('Server', f"Unknown system(s): {', '.join(bad)}.\nUse: {' '.join(ALL)}", parent=w)
                return
            k = key.get().strip() if login.get() == 'key' else ''
            if login.get() == 'key' and not os.path.isfile(k):
                messagebox.showinfo('Server', 'Pick your SSH private key file (Browse...).', parent=w)
                return
            try:
                nick = RM.clean_nickname(n['Nickname'], n['Name'], r['Name'])
            except SystemExit as e:
                messagebox.showinfo('Server', str(e), parent=w)
                return
            if r['Name'] and r['Name'].lower() != n['Name'].lower():
                RM.delete_remote(r['Name'])
            RM.save_remote({'Name': n['Name'], 'Nickname': nick, 'Host': n['Host'], 'Port': port, 'User': n['User'], 'Path': n['Path'], 'Key': k,
                            'Agent': login.get() == 'agent', 'AutoPush': bool(r.get('AutoPush')), 'Systems': sy, 'ToolsHost': th.get(), 'Device': '' if th.get() else r.get('Device') or '', 'AddedBy': r.get('AddedBy')})
            w.destroy()
            done()

        if r['Name'] and not r.get('ToolsHost'):
            Tooltip(self.button(w, 'Mirror password...', 16, 410, 144, 28, command=lambda: self.mirror_password(w)),
                    'Sets or changes the password Mirror... asks for before it deletes anything on a server like this one.\n'
                    'It guards against deleting by accident; the server itself does not know it. The same for all such servers.')
        if not r['Name']:
            def found(_):
                w.destroy()
                done()

            def find():
                from . import findwin
                self.find_win = findwin.show(self, w, found)
            Tooltip(self.button(w, 'Find handhelds...', 16, 410, 144, 28, command=find),
                    'Looks on your own network for handhelds that let games in over Wi-Fi, and fills all of this in for you.')
        self.button(w, 'Save', 358, 410, 90, 28, 'primary', command=save)
        self.button(w, 'Cancel', 454, 410, 90, 28, command=w.destroy)
        return w

    # ------------------------------------------------------------------ hosting (this computer as the server)
    def host_on(self):
        return bool(self.host and self.host.running)

    def host_toggle(self, w, port=None):
        """Starts or stops hosting; w: the window asking."""
        from . import askwin as messagebox
        from . import host as H
        from . import remote as RM
        title = 'How to act Boffo'
        if self.host_on():
            self.host.end()
            self.host_tick()
            return
        t = self.hosted()
        if not t or not os.path.isdir(t):
            messagebox.showinfo(title, f'The collection to host is not there: {t}' if t else 'Choose the folder of your collection first (Collection tab), or a collection to host (Servers tab).', parent=w)
            return
        if not RM.rclone_exe():
            messagebox.showinfo(title, 'rclone is needed first: press Get rclone on the Servers tab.', parent=w)
            return
        try:
            n = int(port if port is not None else H.read_settings()['Port'])
            if not 1 <= n <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showinfo(title, 'The port is a number from 1 to 65535.', parent=w)
            return
        except SystemExit as e:
            messagebox.showerror(title, str(e), parent=w)
            return
        self.host_folder = t
        self.host_start(n)

    def show_host(self):
        """The Servers tab, for hosting being on or off."""
        on = self.host_on()
        up = on and any(l.startswith('Hosting ') for l in self.host_log)
        at = next((l.strip()[9:] for l in self.host_log if l.startswith('  Address: ')), '') if on else ''
        self.host_state.configure(text=(f'Hosting is on: {at}' if at else 'Hosting is on') if up else 'Starting...' if on else 'Hosting is off', fg=THEME['Good'] if up else THEME['Muted'])
        self.btn_go.configure(text='Stop hosting' if on else 'Act Boffo (start hosting)')
        self.host_spinner.show(on and not up)
        devices = self.host_devices() if up else []
        self.host_gems.set(devices, 'No devices yet. Let one in with "How to act Boffo...", "Pair a device...".' if up else
                           'Clients can pull games from the collection and push new ones to it. Off until you start it; it stops when this program closes.')
        for b in (self.host_target_box, self.host_browse, self.host_clear):
            b.configure(state='disabled' if on else 'normal')
        self.show_host_target()

    def host_devices(self):
        """[(name, gem)] of the devices this computer hosts for, as the message board shows them; the connected ones first."""
        from . import board as B
        b = B.read(os.path.join(B.BOXES, B.HERE, B.BOARD))
        from . import twoway
        out = twoway.reached(self)   # (connected is connected, whoever started it)
        return [(d['Name'], gems.crowned(gems.of(d, d['Name'] in out), B.crown_level(d))) for d in b.get('Devices') or []]

    def host_kick(self, name, parent):
        """Kick: disconnects a device without taking its key away."""
        from . import askwin as messagebox
        from . import host as H
        if not name:
            messagebox.showinfo('Kick', 'Pick a device in the list first.', parent=parent)
        elif not self.host_on():
            messagebox.showinfo('Kick', 'Hosting is off, so nobody is connected.', parent=parent)
        elif messagebox.askyesno('Kick', f'Disconnect {name} now? What it is copying stops.\n\nIt can connect again after {H.KICK_MINUTES} minutes. To keep it out for good, use Revoke.', parent=parent):
            try:
                H.kick(name)
            except (SystemExit, OSError) as e:
                messagebox.showerror('Kick', str(e), parent=parent)

    def host_start(self, port):
        self.save_settings()
        self.sync_env()
        self.host_log = []
        self.host = Runner(['host', 'start', '--stdin-guard', '--port', str(port), '--target', self.host_folder] + self.rule_args(True)
                           + ([] if self.step_art.get() else ['--no-art']), guard=True)
        self.host_tick()

    def host_tick(self):
        """Collects what the host says, whether its window is open or not."""
        h, new = self.host, False
        going = h.running   # looked at before the last lines are read, so none are missed
        while not h.lines.empty():
            self.host_log.append(h.lines.get_nowait())
            new = True
        del self.host_log[:-500]
        self.watch_direct()
        self.show_host()
        if self.host_win:
            self.host_win()
        if going:
            self.root.after(300, self.host_tick)

    def focus(self):
        """The box that is typed in now, in any of these windows, or None."""
        try:
            return self.root.focus_get()
        except (KeyError, self.tk.TclError):   # (a menu)
            return None

    def focus_back(self, box, over):
        """A window opened by itself: what was typed in goes on, and the new window stays in sight."""
        try:
            if self.focus() is not None and box.winfo_exists():
                box.focus_force()
                over.lift()
        except self.tk.TclError:
            pass

    def name_direct(self, b):
        from . import directwin
        n = directwin.waiting(self)
        text = f'Direct ({n})...' if n else 'Direct...'
        if b.cget('text') != text:
            b.configure(text=text, fg=THEME['Direct'] if n else THEME['Text'])

    SEEN = 'board-seen.json'   # the messages on this computer's own board that were seen here, by id

    def watch_unread(self, board):
        """The messages on this computer's own board nobody has looked at here yet: kept over a restart. In sight is read."""
        from . import board as B
        path = os.path.join(B.HOST_DIR, self.SEEN)
        ids = {m['Id'] for m in board.get('Messages') or []}
        if self.seen_ids is None:
            try:
                with open(path, encoding='utf-8') as f:
                    self.seen_ids = {str(x) for x in json.load(f)}
            except (OSError, ValueError, TypeError):
                self.seen_ids = set(ids)   # (the first time: what is there already is not news)
        me, was = B.server_name(board.get('Host')), set(self.seen_ids)
        if any(w and w.alive() and w.w.winfo_viewable() and (w is not self.connection or w.on_all) for w in (self.board_win, self.connection, self.boards_win)):
            self.seen_ids |= ids
        self.seen_ids |= {m['Id'] for m in board.get('Messages') or [] if m['From'] == me}
        self.seen_ids &= ids
        self.unread = {m['Id'] for m in board.get('Messages') or [] if (m.get('To') or me) == me} - self.seen_ids
        if self.seen_ids != was or not os.path.exists(path):
            try:
                with open(path + '.part', 'w', encoding='utf-8') as f:
                    json.dump(sorted(self.seen_ids), f)
                C.replace(path + '.part', path)
            except OSError:
                pass   # (only a number on a button)

    def direct_read(self, key, other):
        """The direct messages with that one were looked at in their own window."""
        ids = self.direct_new.pop((key, other), set())
        if self.seen_ids is not None:
            self.seen_ids |= ids if not key else ids & self.unread   # (on the own board also one that came so lately that it was not counted yet)
            self.unread -= ids

    def unread_tick(self):
        from . import board as B
        try:
            path = os.path.join(B.BOXES, B.HERE, B.BOARD)
            if os.path.exists(path):
                self.watch_unread(B.read(path))
            self.show_direct()
        finally:
            self.root.after(1500, self.unread_tick)

    def show_direct(self):
        """How many messages wait, on the button of the message board: in the colour of direct messages when one of them is."""
        from . import directwin
        direct, n = directwin.waiting(self), len(self.unread)
        n += sum(len(ids - self.unread) for ids in self.direct_new.values())   # (also those on the board of another host)
        text = f'Message board ({n if n < 100 else "99+"})...' if n else 'Message board...'
        color = THEME['Direct' if direct else 'Gold' if n else 'Text']
        if self.btn_board.cget('text') != text or str(self.btn_board.cget('fg')) != color:
            self.btn_board.configure(text=text, fg=color)

    def watch_direct(self):
        """While hosting without the message board open: a new direct message is counted, or opens its own window all the same."""
        from . import board as B, directwin
        from .boardwin import BoardWindow
        path = os.path.join(B.BOXES, B.HERE, B.BOARD)
        try:
            at = os.stat(path).st_mtime_ns
        except OSError:
            return
        if self.direct_seen and self.direct_seen[0] == at:
            return
        b = B.read(path)
        if not b:
            return
        me, had = B.server_name(b.get('Host')), self.direct_seen
        ids = {m['Id'] for m in b.get('Messages') or []}
        self.direct_seen = (at, ids)
        if not had or not self.host_on() or any(w and w.alive() for w in (self.board_win, self.connection, self.boards_win)):
            return
        new = {}
        for m in b.get('Messages') or []:
            if m['Id'] not in had[1] and m.get('To') and me in (m['From'], m['To']):
                new[directwin.other_end(m, me)] = 1
                if m['From'] != me:
                    self.direct_new.setdefault(('', m['From']), set()).add(m['Id'])
        self.show_direct()
        if new and self.direct_open.get():
            self.board_win = BoardWindow(self, hidden=True)
            for other in new:
                self.board_win.all.open_direct('', other, asked=False)

    def host_board(self):
        """The message board, seen from the computer that hosts it."""
        from .boardwin import BoardWindow
        b, seen = self.board_win, self.board_windows()
        if seen and (b in seen or not self.host_on()):   # (open already, or there is only the board of a server to show)
            b = b if b in seen else seen[0]
            b.w.deiconify()
            b.w.lift()
            b.w.focus_set()
        elif b and b.alive():
            b.show_one()
        else:
            self.board_win = b = BoardWindow(self)
        return b

    def on_host(self):
        from . import askwin as messagebox, askwin as simpledialog
        from . import board as B
        from . import host as H
        from . import remote as RM
        tk, title = self.tk, 'How to act Boffo'
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title(title)
        winfit.soon(w)
        w.transient(self.root)
        w.geometry(f'600x750+{self.panel.winfo_rootx() - 20}+{max(0, self.panel.winfo_rooty() - 20)}')

        def lab(text, x, y, wd, h=20, color=None, bold=False):
            l = tk.Label(w, text=text, font=self.head if bold and color else self.bold if bold else self.font, fg=color or THEME['Muted'], bg=THEME['Surface'], justify='left', anchor='nw', wraplength=wd)
            l.place(x=x, y=y, width=wd, height=h)
            return l
        lab('This computer becomes the host. Clients can pull any game from your collection; games they push are added when it is missing '
            'them, as ticked below. Nobody can change a game, or delete one without the delete password. It stops when the main window closes.', 16, 8, 568, 52)
        state = lab('', 16, 66, 190, 20, bold=True)
        lab('Name:', 212, 66, 40)
        called = self.entry(w, C.own_name(), 252, 64, 96)
        name_box = w.winfo_children()[-1]
        Tooltip(name_box, 'What this computer is called on message boards, and when it asks to be paired. Enter saves it.\n'
                          'Leave it empty for the name it has in its own settings.')

        def rename(*_):
            try:
                now = H.set_name(called.get())   # (a running host follows by itself)
            except (SystemExit, OSError) as e:
                messagebox.showerror(title, str(e), parent=w)
                now = C.own_name()
            if called.get() != now:
                called.set(now)
        name_box.bind('<Return>', rename)
        name_box.bind('<FocusOut>', rename)
        lab('Port:', 356, 66, 34)
        port = self.entry(w, str(H.read_settings()['Port']), 392, 64, 56)
        port_box = w.winfo_children()[-1]
        go = self.button(w, 'Act Boffo', 460, 62, 124, 28, 'primary')
        info = self.text(w, 16, 96, 568, 40)
        pw_lbl = lab('', 16, 146, 330)
        del_lbl = lab('', 16, 176, 334)
        net_lbl = lab('', 16, 236, 334)
        inet = self.check(w, 'Let devices in from the internet too (unticked: my own network only)', 16, 206, not H.L.local_only(H.read_settings()), 446)
        inet_box = w.winfo_children()[-1]
        Tooltip(inet_box, 'Unticked: only devices on the network this computer is on. Everything else is refused, whatever password or key it has,\n'
                          'and the port on your router is not opened. A VPN such as Tailscale counts as the internet here.')
        need = self.check(w, 'Devices outside my network need the internet password too, besides their key', 16, 266, not H.read_settings()['OutsideKeyOnly'], 560)
        need_box = w.winfo_children()[-1]
        Tooltip(need_box, 'On (recommended): a key alone opens nothing from the internet, so a lost or stolen device can not get in.\n'
                                        'Off: a key is enough, from anywhere. On your own network a key is always enough.')
        lab('Devices with a key', 16, 412, 400, bold=True, color=THEME['Gold'])
        lst = self.listbox(w, 16, 432, 448, 140)
        column = gems.GemColumn(self, lst, gems.device, wide=43)
        Tooltip(column.canvas, gems.TOLD + [(gems.UNKNOWN, 'Hosting is off.'), (gems.ON + gems.CROWN, 'A full trophy case.'), ('key', 'It may vouch: let others in here.')])
        lab('Who connected, and what arrived', 16, 585, 220, bold=True, color=THEME['Gold'])
        self.wrap_check(w, 244, 585)
        act = self.text(w, 16, 612, 568, 88)
        shown, names, versions, voucher = {}, [], {}, set()
        net_only = []   # what only matters with the internet let in

        def settings():
            try:
                return H.read_settings()
            except SystemExit as e:
                messagebox.showerror(title, str(e), parent=w)
                return {'Name': '', 'Port': H.PORT, 'HomePassword': None, 'DeletePassword': None, 'OutsidePassword': None, 'OutsideKeyOnly': False, 'LocalOnly': True, 'OpenPort': False, 'NoPushes': False, 'Devices': [], 'Accept': {}}

        def refresh_who():
            s = settings()
            pw_lbl.configure(text='Home password: ' + ('set (works on your own network only)' if s['HomePassword'] else 'not set'))
            del_lbl.configure(text='Delete password: ' + ('set (games go to the trash folder)' if s['DeletePassword'] else 'not set (nobody can delete)'))
            net_lbl.configure(text='Internet password: ' + ('not used (own network only)' if H.L.local_only(s) else 'not needed (turned off below)' if s['OutsideKeyOnly'] else 'set' if s['OutsidePassword'] else 'not set (nobody gets in from outside)'))
            inet.set(not H.L.local_only(s))
            for c in net_only:
                c.configure(state='disabled' if H.L.local_only(s) else 'normal')
            at, top = lst.curselection(), lst.yview()[0]
            lst.delete(0, 'end')
            names[:] = [d['Name'] for d in s['Devices']]
            voucher.clear()
            voucher.update(d['Name'] for d in s['Devices'] if d.get('MayVouch'))
            versions.clear()
            versions.update(B.known_versions())
            for d in s['Devices']:
                lst.insert('end', f"{d['Name']}{RM.shown_version(versions.get(H.L.safe_name(d['Name'])))}   (added {d.get('Added', '')}){''.join('   ' + t for t in H.device_notes(d))}")
            if at and at[0] < len(names):   # (what was picked stays picked)
                lst.selection_set(at[0])
            lst.yview_moveto(top)

        def refresh():
            on = self.host_on()
            up = on and any(l.startswith('Hosting ') for l in self.host_log)
            state.configure(text=f'Hosting is on, version {__version__}' if up else 'Starting...' if on else 'Hosting is off', fg=THEME['Gold'] if on else THEME['Muted'])
            go.configure(text='Stop hosting' if on else 'Act Boffo')
            port_box.configure(state='disabled' if on else 'normal', disabledbackground=THEME['Surface'], disabledforeground=THEME['Muted'])
            top = [l.strip() for l in self.host_log if l.startswith(('  Address: ', '  Fingerprint: '))] if on else []
            rest = [l.strip() for l in self.host_log if l.strip() and not l.startswith(('  Address: ', '  Fingerprint: ', 'Log: '))]
            now = dict(self.host_devices()) if up else {}
            crowns = {} if up else B.read(B.CROWNS)
            column.set([(now.get(n, gems.OFF) if up else gems.crowned(gems.UNKNOWN, B.crown_level(crowns.get(H.L.safe_name(n)))), n in voucher) for n in names])
            if up and versions != B.known_versions():
                refresh_who()
            for box, lines in ((info, top or ['The address and key fingerprint for your devices show here once it is on.']), (act, rest)):
                if shown.get(box) != lines:
                    shown[box] = lines
                    self.set_text(box, '\n'.join(lines))
                    self.to_end(box)

        def toggle():
            self.host_toggle(w, port.get().strip())
            refresh()

        def password(which):
            had, name = settings()[which], H.NAMES[which].capitalize()
            what = ('Devices on your own network can log in with it' if which == 'HomePassword' else
                    'A device outside your network has to give it each time it connects, besides its key' if which == 'OutsidePassword' else
                    'A device that gives it (Mirror...) can have games here moved to the trash folder')
            new = simpledialog.askstring(name, f'New {name.lower()} (at least 8 characters). {what}; only a salted hash is kept:', show='\u2022', parent=w)
            if not new:
                return
            if simpledialog.askstring(name, 'Once more:', show='\u2022', parent=w) != new:
                messagebox.showerror(name, 'The two did not match; nothing was changed.', parent=w)
                return
            try:
                H.set_password(new, which)
            except SystemExit as e:
                messagebox.showerror(name, str(e), parent=w)
                return
            refresh_who()
            messagebox.showinfo(name, f"{name} {'changed' if had else 'set'}.", parent=w)

        def no_password(which):
            name = H.NAMES[which].capitalize()
            if settings()[which] and messagebox.askyesno(name, 'Turn the home password off? Only devices with a key can log in then.' if which == 'HomePassword' else
                                                         'Forget the internet password? No device gets in from outside your network then, unless you untick the box below it.' if which == 'OutsidePassword' else
                                                         'Turn the delete password off? No device can have games deleted here then.', parent=w):
                H.remove_password(which)
                refresh_who()

        def needed():
            if not need.get() and not messagebox.askyesno('Internet password', 'Let devices in from the internet with their key alone?\n\nWhoever gets hold of a device or its key '
                                                          'can then read your collection from anywhere, until you revoke it here.', icon='warning', parent=w):
                need.set(True)
                return
            try:
                H.set_outside(bool(need.get()))   # (a running host follows by itself)
            except (SystemExit, OSError) as e:
                messagebox.showerror(title, str(e), parent=w)
            refresh_who()
        need_box.configure(command=needed, disabledforeground=THEME['Muted'])
        net_only.append(need_box)

        def internet():
            on = bool(inet.get())
            try:
                H.set_local_only(not on)   # (a running host follows by itself)
                s = H.read_settings()
                if on and not s['OutsidePassword'] and not s['OutsideKeyOnly']:
                    password('OutsidePassword')
                    if not H.read_settings()['OutsidePassword']:
                        H.set_local_only(True)
                        messagebox.showinfo(title, 'Without an internet password this host stays on your own network only.', parent=w)
            except (SystemExit, OSError) as e:
                messagebox.showerror(title, str(e), parent=w)
            refresh_who()
        inet_box.configure(command=internet)

        b = self.button(w, 'Internet...', 470, 204, 114, 26, command=lambda: self.host_internet(w))
        net_only.append(b)
        Tooltip(b, 'Reach this computer from outside your home: open the port on your router by itself,\nor see how to do it by hand.')

        def accept(key, on):
            try:
                H.set_accept(**{key: on})   # (a running host follows by itself)
            except (SystemExit, OSError) as e:
                messagebox.showerror(title, str(e), parent=w)

        def pair():
            if not self.host_on() or not H.is_running():
                messagebox.showinfo(title, 'Press Act Boffo first (it starts hosting): the new device has to reach this computer.', parent=w)
                return
            self.host_pair_box(w, refresh_who)

        def show_folder(what):
            t = self.hosted()
            d = H.beside(t, what) if t else ''
            if d and os.path.isdir(d):
                show_folder(self, d)
            else:
                messagebox.showinfo(title, 'Nothing is waiting: the arrivals folder is made when a device sends a game, and goes once it is empty.'
                                    if what == 'arrivals' else f'There is no {what} folder yet.', parent=w)

        def revoke():
            sel, ds = lst.curselection(), settings()['Devices']
            if not sel or sel[0] >= len(ds):
                messagebox.showinfo('Revoke', 'Pick a device in the list first.', parent=w)
                return
            n = ds[sel[0]]['Name']
            if messagebox.askyesno('Revoke', f'Stop {n} from logging in with its key? Its open connection is closed at once.', parent=w):
                also = H.vouched_by(n)
                too = also and messagebox.askyesnocancel('Revoke', f"{n} vouched for: {', '.join(also)}.\n\nRevoke {'that one' if len(also) == 1 else 'those'} too?", parent=w)
                if too is None:
                    return
                try:
                    H.revoke(n, bool(too))
                except SystemExit as e:
                    messagebox.showerror('Revoke', str(e), parent=w)
                refresh_who()

        def pull_only():
            sel, ds = lst.curselection(), settings()['Devices']
            if not sel or sel[0] >= len(ds):
                messagebox.showinfo('Pull only', 'Pick a device in the list first.', parent=w)
                return
            d = ds[sel[0]]
            try:
                H.set_pull_only(d['Name'], not d.get('PullOnly'))   # (a running host follows by itself)
            except (SystemExit, OSError) as e:
                messagebox.showerror('Pull only', str(e), parent=w)
            refresh_who()
            lst.selection_set(sel[0])

        def may_vouch():
            sel, ds = lst.curselection(), settings()['Devices']
            if not sel or sel[0] >= len(ds):
                messagebox.showinfo('May vouch', 'Pick a device in the list first.', parent=w)
                return

            def done():
                refresh_who()
                lst.selection_set(sel[0])
            vouchwin.May(self, w, ds[sel[0]], done)

        def closed(e):
            if e.widget is w:
                self.host_win = None
        for y, which in ((144, 'HomePassword'), (174, 'DeletePassword'), (234, 'OutsidePassword')):
            b = self.button(w, 'Set password...', 354, y, 110, 26, command=lambda x=which: password(x))
            c = self.button(w, 'Remove password', 470, y, 114, 26, command=lambda x=which: no_password(x))
            Tooltip(b, {'HomePassword': 'A password that lets devices on your own network in without a key.',
                        'DeletePassword': 'The password a device needs to delete games here (Mirror). Without one, nobody can.',
                        'OutsidePassword': 'The password devices outside your network need, besides their key.'}[which] + ' Only a salted hash of it is kept.')
            Tooltip(c, {'HomePassword': 'Then only devices with a key get in.', 'DeletePassword': 'Then nobody can delete games here.',
                        'OutsidePassword': 'Then nobody gets in from the internet, unless a key alone is enough there (the tick below).'}[which])
            if which == 'OutsidePassword':
                net_only += [b, c]
        self.button(w, 'Open arrivals', 354, 583, 110, 24, command=lambda: show_folder('arrivals'))
        self.button(w, 'Open trash', 470, 583, 114, 24, command=lambda: show_folder('trash'))
        b = self.button(w, 'Pair a device...', 470, 432, 114, 24, command=pair)
        Tooltip(b, 'Let a new device in without copying its key by hand: a one-time code opens the request,\nand you approve it here.')
        self.button(w, 'Add device...', 470, 461, 114, 24, command=lambda: self.host_device_form(w, refresh_who))
        b = self.button(w, 'Pull only', 470, 490, 114, 24, command=pull_only)
        Tooltip(b, 'For the device picked in the list: it can copy games from here, and send or delete nothing.\nPress again to let it push. The other devices are not affected.')
        b = self.button(w, 'May vouch...', 470, 519, 114, 24, command=may_vouch)
        Tooltip(b, 'For the device picked in the list: whether it may let new devices of yours in here, from wherever it is (Vouch... on its Servers tab),\n'
                   'and link this host with another one. Give it to one or two computers you trust, not to all.')
        b = self.button(w, 'Kick', 470, 548, 50, 24, command=lambda: (lambda sel, ds: self.host_kick(ds[sel[0]]['Name'] if sel and sel[0] < len(ds) else '', w))(lst.curselection(), settings()['Devices']))
        Tooltip(b, 'Disconnects the device picked in the list, now. It keeps its key: after five minutes it can connect again.')
        b = self.button(w, 'Revoke', 526, 548, 58, 24, 'danger', command=revoke)
        Tooltip(b, 'Takes the key of the device picked in the list away, for good: it has to be paired again.')
        lab('What devices may send to my collection', 16, 300, 250, bold=True, color=THEME['Gold'])
        lab('What they copy from it follows their own rules.', 290, 300, 294)
        take, rules = settings()['Accept'], []
        none = self.check(w, 'Refuse all pushes, from every device (for one device: Pull only, below)', 16, 320, settings()['NoPushes'], 560)
        Tooltip(w.winfo_children()[-1], 'For pull-only clients: useful for shared computers and environments.\n'
                                        'This computer turns every push away, whatever the other one is set to. Pulls, messages and the lists of missing games keep working.')

        def refuse(*_):
            for b in rules:
                b.configure(state='disabled' if none.get() else 'normal', disabledforeground=THEME['Muted'])

        def refused():
            try:
                H.set_no_pushes(bool(none.get()))   # (a running host follows by itself)
            except (SystemExit, OSError) as e:
                messagebox.showerror(title, str(e), parent=w)
            refuse()
        w.winfo_children()[-1].configure(command=refused)
        # (the first two are shown as what is turned away: ticked is the usual)
        for y, key, turned, text, tip in (
                (340, 'AnyRegion', True, 'Accept only games from the regions I ticked (Regions tab)', 'A game sent from another region is rejected, and the device is told why.\nUntick to accept games from any region. This does not limit what devices copy from you.'),
                (360, 'OtherVersions', True, 'Reject games I already have in another version or region', 'Example: you have Super Mario Bros. 3 from the USA, and a device sends the Japanese one.\nUntick to keep both, side by side.'),
                (380, 'MyRules', False, 'Also check them against my Rules tab (hacks, prototypes, genres...)', 'Unticked, your Rules tab only shapes this computer\'s own builds.\nEither way it does not limit what devices copy from you.')):
            v = self.check(w, text, 16, y, take.get(key, False) != turned, 560)
            v.trace_add('write', lambda *_, v=v, key=key, turned=turned: accept(key, bool(v.get()) != turned))
            rules.append(w.winfo_children()[-1])
            Tooltip(rules[-1], tip)
        refuse()
        go.configure(command=toggle)
        b = self.button(w, 'Message board...', 354, 710, 134, 28, command=self.host_board)
        Tooltip(b, 'Your devices that are connected now, and the messages they and this computer leave for each other.\nA window of its own; closing it keeps hosting on.')
        self.button(w, 'Close', 494, 710, 90, 28, command=w.destroy)
        lab('Closing this box keeps hosting on. If Windows asks,\nlet rclone use private networks.', 16, 707, 330, 34)
        w.bind('<Destroy>', closed)
        refresh_who()
        refresh()
        self.host_win = refresh
        return w

    def host_internet(self, parent):
        """Reaching this host from the internet: the port opened on the router by itself, and how to do it by hand."""
        from . import askwin as messagebox
        from . import host as H
        from . import netsetup as N
        title = 'Reach this computer from the internet'
        w = self.tk.Toplevel(parent, bg=THEME['Surface'])
        w.title(title)
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'820x620+{max(0, parent.winfo_rootx() - 60)}+{parent.winfo_rooty() + 10}')
        self.label(w, 'Your devices can reach your collection from anywhere once your router lets them through to this computer. Many routers can be asked to.', 16, 10, 788)
        auto = self.check(w, 'Open the port on my router while I host, and close it afterwards', 16, 36, H.read_settings()['OpenPort'], 440)
        auto_box = w.winfo_children()[-1]
        Tooltip(auto_box, 'Uses UPnP or NAT-PMP. Only the port of the host, only to this computer.')
        state = self.label(w, '', 16, 62, 788, bold=True)
        why = self.tk.Label(w, font=self.font, fg=THEME['Muted'], bg=THEME['Surface'], justify='left', anchor='nw', wraplength=788)
        why.place(x=16, y=84, width=788, height=52)
        self.label(w, 'By hand, with the details of your network', 16, 146, 400, bold=True)
        box = self.text(w, 16, 170, 788, 402)
        box.configure(wrap='word')
        info = {'public': '', 'shown': None, 'busy': False}

        def fill():
            info['shown'] = N.read(H.HOST_DIR)
            self.set_text(box, H.internet_guide(info['public']))

        def look():
            if not w.winfo_exists():
                return
            if info.get('got'):
                done(*info.pop('got'))
            s, st, on = H.read_settings(), N.read(H.HOST_DIR), self.host_on()
            if not s['OpenPort']:
                head, text, color = 'Not opened by itself', '', 'Muted'
            elif not H.open_port_ok(s):
                head, text, color = 'Waiting for an internet password', 'Set one in How to act Boffo; the port is opened then.', 'Danger'
            elif not on:
                head, text, color = 'Opens when you start hosting', '', 'Muted'
            elif not st:
                head, text, color = 'Asking your router...', '', 'Muted'
            elif st.get('Open') and st.get('Reachable'):
                head, color = f"Open ({st['How']})", 'Gold'
                text = f"Your devices can now use {st['Outside']}, port {st['Port']}. Try it with a device that is not on your network; if it fails, see the firewall step below."
            elif st.get('Open'):
                head, text, color = f"Open on your router ({st['How']}), but not reachable yet", st['Why'][:1].upper() + st['Why'][1:] + '.', 'Danger'
            else:
                head, text, color = 'Your router could not be set up by itself', st['Why'][:1].upper() + st['Why'][1:] + '. The steps below do it by hand.', 'Danger'
            state.configure(text=head, fg=THEME[color])
            why.configure(text=text)
            if {k: v for k, v in st.items() if k != 'Time'} != {k: v for k, v in (info['shown'] or {}).items() if k != 'Time'}:
                fill()
            w.after(1000, look)

        def turn():
            try:
                H.set_open_port(bool(auto.get()))   # (a running host follows by itself)
            except (SystemExit, OSError) as e:
                auto.set(False)
                messagebox.showinfo(title, str(e), parent=w)

        def public():
            if info['busy'] or not messagebox.askokcancel(title, f'This asks the website {N.WHO_AM_I} which address you have on the internet. Nothing else is sent.', parent=w):
                return
            info['busy'] = True

            def ask():
                try:
                    info['got'] = N.public_address(), ''
                except (OSError, ValueError) as e:
                    info['got'] = '', str(e)
            threading.Thread(target=ask, daemon=True).start()

        def done(ip, err):
            info['busy'] = False
            if w.winfo_exists():
                if err:
                    messagebox.showinfo(title, f'The address could not be looked up ({err}).', parent=w)
                else:
                    info['public'] = ip
                    fill()

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(box.get('1.0', 'end').strip())
        auto_box.configure(command=turn)
        self.button(w, 'Look up my public address', 16, 580, 190, 28, command=public)
        self.button(w, 'Copy these steps', 212, 580, 130, 28, command=copy)
        self.button(w, 'Close', 714, 580, 90, 28, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        fill()
        look()
        return w

    def host_pair_box(self, parent, done):
        """Shows the one-time code, then the device that used it, for your yes or no."""
        from . import askwin as messagebox
        from . import host as H
        tk, title = self.tk, 'Pair a device'
        w = tk.Toplevel(parent, bg=THEME['Surface'])
        w.title(title)
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'540x300+{parent.winfo_rootx() + 30}+{parent.winfo_rooty() + 120}')

        def lab(text, x, y, wd, h, color=None, font=None):
            l = tk.Label(w, text=text, font=font or self.font, fg=color or THEME['Muted'], bg=THEME['Surface'], justify='left', anchor='nw', wraplength=wd)
            l.place(x=x, y=y, width=wd, height=h)
            return l
        lab('On the new device: Servers tab, Add... this computer (tick "Is it Boffo?"), then press Pair... and type this code:', 16, 10, 508, 36)
        lab(H.pair_open(), 16, 44, 250, 48, THEME['Gold'], (self.font[0], self.look.size(22), 'bold'))
        left = lab('', 280, 50, 244, 40)
        state = lab('Waiting for the device...', 16, 100, 508, 20, THEME['Text'], self.bold)
        info = lab('', 16, 124, 508, 76)
        nl = lab('Name for it', 16, 209, 80, 20, THEME['Text'])
        name = self.entry(w, '', 100, 208, 424)
        name_box = w.winfo_children()[-1]
        yes = self.button(w, 'Let it in', 242, 256, 90, 28, 'primary')
        no = self.button(w, 'Turn it down', 338, 256, 90, 28, 'danger')
        self.button(w, 'Close', 434, 256, 90, 28, command=w.destroy)
        asked = [nl, name_box, yes, no]
        winfit.fit(w, 540, 300)   # (before some are taken away)
        spots = [x.place_info() for x in asked]
        for x in asked:
            x.place_forget()
        seen = {'id': None, 'over': False}

        def answer(ok):
            try:
                n = H.pair_answer(ok, name.get().strip() or None)
            except SystemExit as e:
                messagebox.showerror(title, str(e), parent=w)
                return
            seen['over'] = True
            done()
            w.destroy()
            messagebox.showinfo(title, f'{n} is paired, and stays so until you revoke it. It needs no code from now on.' if ok else 'It was not let in.', parent=parent)

        def look():
            if seen['over'] or not w.winfo_exists():
                return
            ask, s = H.pair_waiting(), H.pair_left()
            if not s or not self.host_on():
                seen['over'] = True
                for x in asked:
                    x.place_forget()
                left.configure(text='')
                state.configure(text='Hosting has stopped.' if not self.host_on() else 'The code no longer works. Close this box and pair again for a new one.')
                info.configure(text='')
                return
            left.configure(text=f'Use this code within {s // 60}:{s % 60:02}\nOnce paired, a device stays paired.')
            if ask and seen['id'] != ask['Id']:
                seen['id'] = ask['Id']
                state.configure(text=f"{ask['Name']} asks to be let in")
                info.configure(text=f"From: {ask['Ip']}, {ask['Where']}\nIts key: {ask['Fingerprint']}\nThe device shows the same fingerprint; if they differ, it is not your device.",
                               fg=THEME['Muted'] if ask['Home'] else THEME['Danger'])
                name.set(ask['Name'])
                for x, sp in zip(asked, spots):
                    x.place(**{k: sp[k] for k in ('x', 'y', 'width', 'height', 'relx', 'rely', 'relwidth', 'relheight') if sp.get(k)})
                w.lift()
            w.after(300, look)

        def closed(e):
            if e.widget is w and not seen['over']:   # closed without an answer: the code ends with the box
                seen['over'] = True
                H.pair_close()
        yes.configure(command=lambda: answer(True))
        no.configure(command=lambda: answer(False))
        w.bind('<Destroy>', closed)
        look()
        return w

    def host_device_form(self, parent, done):
        """Let a device in with its public key."""
        from . import pickwin as filedialog
        from . import askwin as messagebox
        from . import host as H
        tk = self.tk
        w = tk.Toplevel(parent, bg=THEME['Surface'])
        w.title('Add a device')
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'540x190+{parent.winfo_rootx() + 30}+{parent.winfo_rooty() + 120}')
        tk.Label(w, text='On the device: Servers tab, Add..., Key help..., Copy public key. Paste that line here, or pick its .pub file. '
                         'Never a private key.', font=self.font, fg=THEME['Muted'], bg=THEME['Surface'], justify='left', anchor='nw',
                 wraplength=508).place(x=16, y=10, width=508, height=36)
        for i, t in enumerate(('Name', 'Public key')):
            tk.Label(w, text=t, font=self.font, fg=THEME['Text'], bg=THEME['Surface'], anchor='w').place(x=16, y=57 + i * 34, width=80)
        name = self.entry(w, '', 100, 56, 424)
        key = self.entry(w, '', 100, 90, 330)
        self.button(w, 'Browse...', 436, 88, 88, 26, command=lambda: key.set(filedialog.askopenfilename(
            parent=w, title="The device's public key (.pub)", filetypes=[('Public keys', '*.pub'), ('All files', '*')]) or key.get()))

        def add():
            try:
                H.add_device(name.get(), key.get())
            except SystemExit as e:
                messagebox.showerror('Add a device', str(e), parent=w)
                return
            w.destroy()
            done()
        self.button(w, 'Add', 338, 146, 90, 28, 'primary', command=add)
        self.button(w, 'Cancel', 434, 146, 90, 28, command=w.destroy)
        return w

    def on_portable(self):
        """The tick box: asks, moves the settings, and opens the window again (they are read when it starts)."""
        from . import askwin as messagebox
        on = self.portable.get()
        if on == PT.is_on():
            return
        why = PT.can()
        busy = self.runner and self.runner.running or self.host_on() or self.connection or self.links
        if why or busy:
            self.message(why or 'Not while a run is going, or while you host or are connected. Try again after that.', 'Portable')
        elif messagebox.askokcancel('Portable', (
                f'Keep your settings in this copy of the tools?\n\n{C.TOOLS_DIR}\n\nYour settings, saved devices, servers and lists are copied there, and used from there on every '
                'computer. This computer keeps its own copy, for other copies of the tools.\n\nLogin keys stay on each computer: pair or test a server once on a new one. '
                'Whoever has the drive can read these settings, with your rating keys and the identity of your hosting. Passwords of servers are not in them.') if on else (
                f'Use the settings of each computer again?\n\nWhat this copy holds stays in {C.TOOLS_DIR} (.portable.old). A computer that has no settings yet gets them.'), parent=self.root):
            self.save_settings()
            try:
                PT.turn_on() if on else PT.turn_off()
            except OSError as e:
                self.message(f'That did not work: {e}', 'Portable')
            else:
                self.no_save = True
                self.reopen()
                return
        self.portable.set(PT.is_on())

    def on_shortcut(self):
        from . import askwin as messagebox
        try:
            if os.path.lexists(shortcut_path()) and not messagebox.askyesno(SHORTCUT, 'There is one already. Replace it with one that opens this copy of the tools?\n\n' + C.TOOLS_DIR, parent=self.root):
                return
            self.message(add_shortcut(), SHORTCUT)
        except OSError as e:
            self.message(f'That did not work: {e}', SHORTCUT, 'error')

    def offer_shortcut(self):
        """Once, when this window opens for the very first time on this computer."""
        from . import askwin as messagebox
        try:
            if os.path.lexists(shortcut_path()):
                return
        except OSError:
            return
        if messagebox.askyesno('Welcome', f"Welcome! {'Put a shortcut to this window on your desktop' if C.IS_WINDOWS else 'Add this window to your applications menu'}?\n\n"
                               f'You can also do that later: Settings tab, {SHORTCUT}.', parent=self.root):
            self.on_shortcut()

    def reopen(self):
        """The window closes and opens again."""
        exe = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')   # (no console window)
        subprocess.Popen([exe if C.IS_WINDOWS and os.path.exists(exe) else sys.executable, '-m', 'romtools', 'gui'], env=tool_env())
        self.on_close()

    def more_looks(self):
        """The look that is a prize has just been earned."""
        m = self.look_box['menu']
        m.delete(0, 'end')
        for n in look.names():
            m.add_command(label=n, command=lambda n=n: (self.look_choice.set(n), self.on_look()))

    def on_look(self):
        """Another look: it is there when the window opens again, right away if you like."""
        from . import askwin as messagebox
        new = self.look_choice.get()
        self.save_settings()
        if new == self.look_name:
            return
        if self.runner and self.runner.running or self.busy or self.host_on() or self.connection or self.links:
            self.message(f'{new} is there the next time you open this window. (Not now: a run is going, or you host or are connected.)', 'Colours and lettering')
        elif messagebox.askyesno('Colours and lettering', f'Close this window and open it again in {new} now?\n\nNo = the next time you open it.', parent=self.root):
            self.reopen()

    def on_reset_settings(self):
        from . import askwin as messagebox
        if self.busy:
            return
        bak = os.path.join(os.path.dirname(SETTINGS_PATH), 'gui-settings.bak.json')
        if not messagebox.askyesno('Reset window settings',
                                   'Put every choice in this window back to its default: folders, systems, rules, regions, steps, '
                                   'settings and the rest?\n\nYour list of folders to build from, always-keep list and saved devices '
                                   f'stay as they are. Your current choices are kept as {bak}: to get them back, close the window and '
                                   'rename it gui-settings.json.\n\nThe window opens again with the defaults.', parent=self.root):
            return
        try:
            if os.path.exists(SETTINGS_PATH):
                os.replace(SETTINGS_PATH, bak)
        except OSError as e:
            self.message(f'Could not reset: {e}', 'Reset window settings', 'error')
            return
        exe = sys.executable
        if C.IS_WINDOWS and os.path.basename(exe).lower() == 'python.exe' and os.path.exists(os.path.join(os.path.dirname(exe), 'pythonw.exe')):
            exe = os.path.join(os.path.dirname(exe), 'pythonw.exe')   # no console window
        try:
            subprocess.Popen([exe, '-m', 'romtools', 'gui'], env=tool_env())
        except OSError:
            self.message('The settings were reset; open the window again to see them.', 'Reset window settings')
        self.no_save = True
        self.on_close()

    def option_menu(self, parent, var, x, y, w):
        om = self.tk.OptionMenu(parent, var, var.get())
        om.configure(font=self.font, bg=THEME['Input'], fg=THEME['Text'], activebackground=THEME['Border'], relief='flat', highlightthickness=0, bd=0,
                     anchor='w')
        om['menu'].configure(bg=THEME['Input'], fg=THEME['Text'])
        om.place(x=x, y=y, width=w, height=23)
        return om

    # ---------------------------------------------------------------- saved devices
    def device_profile(self):
        """The saved device picked on the Devices tab, or None."""
        n = self.saved_device.get()
        return None if n == NOT_SAVED else n

    def refresh_saved_devices(self):
        from . import export_roms as E
        names = [NOT_SAVED] + [d['Name'] for d in E.read_devices()]
        self.saved_menu.delete(0, 'end')
        for n in names:
            self.saved_menu.add_command(label=n, command=self.tk._setit(self.saved_device, n))
        if self.saved_device.get() not in names:
            self.saved_device.set(NOT_SAVED)

    def hacks_sent(self):
        """The Devices tab's two hack switches, as --hacks takes them."""
        return {(True, True): 'all', (True, False): 'added', (False, True): 'folder'}.get((bool(self.send_added.get()), bool(self.send_folder.get())), 'none')

    def on_send_themes(self):
        """Themes was clicked: the first time, it asks where yours are."""
        if self.send_themes.get() and not os.path.isdir(self.themes_from.get().strip()):
            d = self.pick_folder('Folder with the themes you downloaded', '')
            if d:
                self.themes_from.set(os.path.normpath(d))
            else:
                self.send_themes.set(False)

    def on_send_manuals(self):
        """Manuals was clicked: the first time, it asks where yours are."""
        if self.send_manuals.get() and not os.path.isdir(self.manuals_from.get().strip()):
            d = self.pick_folder('Folder with your manuals', '')
            if d:
                self.manuals_from.set(os.path.normpath(d))
            else:
                self.send_manuals.set(False)

    def device_fields(self, name):
        """The Devices tab's rows, as a saved device named name."""
        dev = self.device.get()
        return {'Name': name, 'Device': 'Generic' if dev.startswith('Generic') else dev,
                'Layout': dev[len('Generic: '):] if dev.startswith('Generic: ') else '', 'Destination': self.export_to.get().strip(),
                'RetroArchPath': '', 'NoHacks': self.hacks_sent() != 'all', 'Hacks': self.hacks_sent(), 'NoArt': not self.send_art.get(),
                'Themes': self.themes_from.get().strip() if self.send_themes.get() else '',
                'Manuals': self.manuals_from.get().strip() if self.send_manuals.get() else '', 'Exact': self.exact.get(), **self.dev_choice}

    def show_device_choices(self):
        """What the device gets, in words under its buttons."""
        from . import export_rules as R
        c = self.dev_choice
        n = sum(any(x in c['Systems'] for x in DEVICE_NAMES.get(s, [s])) for s in DEVICE_LIST)
        what = [f"{n} system{'s' if n != 1 else ''}" if c['Systems'] else 'The systems ticked on the Collection tab',
                R.Top(c['Top'], c['TopBy']).words()]
        self.dev_says.configure(text=', '.join(what) + (f"; without {', '.join(DEVICE_KINDS[k][0].lower() for k in c['LeaveOut'])}" if c['LeaveOut'] else '') + '.')

    def on_device_choices(self):
        """Device rules...: what this device gets of the collection."""
        from . import export_rules as R
        tk, c = self.tk, self.dev_choice
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title('Device rules' + (f': {self.device_profile()}' if self.device_profile() else ''))
        winfit.soon(w)
        w.transient(self.root)
        rows = -(-len(DEVICE_LIST) // 3)   # (three columns fit)
        y = 60 + 22 * rows + 8   # below them
        w.geometry(f'708x{y + 276}+{self.panel.winfo_rootx() + 7}+{max(0, self.panel.winfo_rooty() - 14)}')
        self.label(w, 'What this device gets. Your collection is not changed, and games already on the device stay there.', 16, 12, 640)
        self.label(w, 'Systems, and how many of their top games each gives (empty: every game)', 16, 34, 480, bold=True)
        ticks, best, had = {}, {}, R.Top(c['Top'], c['TopBy'])
        for i, (s, name) in enumerate(DEVICE_LIST.items()):
            on = not c['Systems'] or any(x in c['Systems'] for x in DEVICE_NAMES.get(s, [s]))
            ticks[s] = self.check(w, name, 16 + 226 * (i // rows), 60 + 22 * (i % rows), on, 172)
            if s in C.NO_RATINGS:
                Tooltip(w.winfo_children()[-1], 'These games have no ratings, so there is no top of them: the device gets them all.')
                continue
            if s not in SYSTEM_LIST:   # (its number is that of the whole Arcade folder)
                Tooltip(w.winfo_children()[-1], {'ATOMISWAVE': "The Atomiswave's games: Metal Slug 6, The King of Fighters XI... For devices strong enough for Dreamcast games.",
                                                 'NAOMI': "The games of Sega's Naomi: Marvel vs. Capcom 2, Ikaruga, Crazy Taxi... For devices strong enough for Dreamcast games.",
                                                 'NAOMI2': "The games of Sega's Naomi 2: Virtua Fighter 4, Initial D... They ask for a stronger device than the Naomi's do."}[s]
                        + '\nA number of top games at Arcade counts for these too.')
                continue
            best[s] = self.entry(w, str(had.of(s) or ''), 190 + 226 * (i // rows), 60 + 22 * (i % rows), 44)
        self.button(w, 'All', 506, 34, 88, 22, command=lambda: [v.set(True) for v in ticks.values()])
        self.button(w, 'None', 600, 34, 88, 22, command=lambda: [v.set(False) for v in ticks.values()])
        self.label(w, 'Only the top', 16, y + 2, 82)
        num = self.entry(w, str(next((n for n in map(had.of, R.DISCS + list(RATED_LIST)) if n), 50)), 100, y + 1, 44)
        self.label(w, 'of:', 150, y + 2, 20)

        def fill(which):
            for s, v in best.items():
                if which(s):
                    v.set(num.get().strip())
        self.button(w, 'Disc systems', 176, y, 100, 24, command=lambda: fill(lambda s: s in R.DISCS))
        self.button(w, 'Cartridge systems', 282, y, 130, 24, command=lambda: fill(lambda s: s not in R.DISCS and s != 'ARCADE'))
        self.button(w, 'Every system', 418, y, 100, 24, command=lambda: fill(lambda s: True))
        self.button(w, 'Every game', 588, y, 100, 24, command=lambda: [v.set('') for v in best.values()])
        self.label(w, 'Uses the ratings of the Top games tab (internet). Hacks and unrated games stay off systems with a number.', 16, y + 30, 672)
        self.label(w, 'Leave out these kinds of games', 16, y + 58, 400, bold=True)
        kinds = {}
        for i, (k, (name, tip)) in enumerate(DEVICE_KINDS.items()):
            kinds[k] = self.check(w, name, 16 + 226 * (i // 5), y + 80 + 20 * (i % 5), k in c['LeaveOut'], 188)
            if tip:
                Tooltip(w.winfo_children()[-1], tip)
        self.label(w, 'Also send:', 16, y + 188, 100, bold=True)   # (the two ticks of the Devices tab, and they mean the same here)
        hacks = [(v, self.check(w, name, x, y + 188, v.get(), wide)) for v, name, x, wide in
                 ((self.send_added, 'Hacks I added', 122, 116), (self.send_folder, 'The whole Hacks folder', 242, 188))]
        self.label(w, 'Games on your always-keep list (Rules tab) always go along.', 16, y + 236, 480)
        def ok():
            some = [s for s, v in ticks.items() if v.get()]
            if not some:
                self.message('Tick at least one system.', 'Device rules')
                return
            bad = next((s for s, v in best.items() if v.get().strip() and not v.get().strip().isdigit()), None)
            if bad:
                self.message(f'{SYSTEM_LIST[bad]}: give the number of games as a number, or leave it empty for every game.', 'Device rules')
                return
            nums = {s: int(v.get().strip() or 0) for s, v in best.items()}
            same = {nums[s] for s in some if s in nums}
            top = R.Top(same.pop()) if len(same) == 1 else R.Top(0, nums)
            self.dev_choice = {'Systems': [] if len(some) == len(ticks) else [x for s in some for x in DEVICE_NAMES.get(s, [s])],
                               'LeaveOut': [k for k in R.KINDS if kinds[k].get()], 'Top': top.base, 'TopBy': top.by}
            for v, sent in hacks:
                v.set(sent.get())
            w.destroy()
            self.show_device_choices()
            self.save_device_changes()
            self.save_settings()
        self.button(w, 'OK', 506, y + 230, 88, 30, 'primary', command=ok)
        self.button(w, 'Cancel', 600, y + 230, 88, 30, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        return w

    def turn_on_systems(self, names):
        """The device gets these systems from now on, as if they were ticked under Device rules..."""
        self.dev_choice = dict(self.dev_choice, Systems=names)
        self.show_device_choices()
        self.save_device_changes()
        self.save_settings()

    def save_device_changes(self):
        """The saved device picked keeps what its rows say now."""
        from . import export_roms as E
        old = E.get_device(self.device_profile()) if self.device_profile() else None
        if old:
            fields = dict(self.device_fields(self.device_profile()), RetroArchPath=old.get('RetroArchPath', ''))
            if self.device.get() == 'Generic':
                fields['Layout'] = old.get('Layout', '')
            if {k: old.get(k) for k in fields} != fields:
                E.save_device(fields)

    def on_export_server(self):
        """Over Wi-Fi...: one of the saved servers as the place to copy to."""
        from . import handhelds
        from . import remote as RM
        tk = self.tk
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title('Copy over Wi-Fi')
        winfit.soon(w)
        w.transient(self.root)
        w.geometry(f'520x330+{self.panel.winfo_rootx() + 27}+{self.panel.winfo_rooty() + 80}')
        self.label(w, 'Copies the games over SFTP to a device on your network, in the folders it expects. Nothing there is deleted unless you choose to.', 16, 12, 488).configure(wraplength=484)
        self.label(w, 'Your servers', 16, 52, 400, bold=True)
        lst = tk.Listbox(w, font=self.font, bg=THEME['Input'], fg=THEME['Text'], selectbackground=THEME['Border'], selectforeground=THEME['Text'], relief='flat',
                         highlightthickness=1, highlightbackground=THEME['Border'], activestyle='none', exportselection=False)
        lst.place(x=16, y=72, width=488, height=90)
        found = []
        now = self.export_to.get().strip()
        cur = re.split(r'[\\/]', now[7:], maxsplit=1) if now.lower().startswith('server:') else ['', '']

        def fill(name):
            found[:] = [r for r in RM.read_remotes() if not r.get('ToolsHost')]
            lst.delete(0, 'end')
            for r in found:
                lst.insert('end', f"{RM.title(r)}: {r['User']}@{r['Host']}, folder {r.get('Path') or '(where the login starts)'}")
            at = next((i for i, r in enumerate(found) if r['Name'].lower() == name.lower()), 0)
            if found:
                lst.selection_set(at)
                lst.see(at)
        fill(cur[0])
        self.label(w, 'Folder in it (blank: the server\'s own folder):', 16, 172, 300)
        sub = self.entry(w, cur[1] if len(cur) > 1 else '', 16, 192, 488)
        self.label(w, 'Not in the list, or does it not answer any more? Switch on SSH on the handheld, keep it awake, and press Find handhelds... '
                      'A NAS or another computer: add it on the Servers tab.', 16, 226, 488).configure(wraplength=484)

        def ok():
            sel = lst.curselection()
            if not sel:
                self.message('Pick a server first. Add one on the Servers tab.', 'Copy over Wi-Fi')
                return
            s = sub.get().strip().replace('\\', '/').strip('/')
            r = found[sel[0]]
            self.export_to.set('server:' + r['Name'] + ('/' + s if s else ''))
            kind = handhelds.kind_of(r)
            if handhelds.of(kind) and not self.device_profile():   # (a saved device says itself what it is)
                self.device.set(kind)
            w.destroy()

        def find():
            from . import findwin
            self.find_win = findwin.show(self, w, lambda r: (fill(r['Name']), sub.set('')))
        Tooltip(self.button(w, 'Find handhelds...', 16, 284, 140, 30, command=find), 'Looks on your own network for handhelds that let games in over Wi-Fi.\n'
                'Also finds one of yours that has another address now.')
        self.button(w, 'Servers tab', 162, 284, 100, 30, command=lambda: (w.destroy(), self.show('Servers')))
        self.button(w, 'OK', 322, 284, 88, 30, 'primary', command=ok)
        self.button(w, 'Cancel', 416, 284, 88, 30, command=w.destroy)
        lst.bind('<Double-Button-1>', lambda e: ok())
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        return w

    def export_env(self):
        """The password an export over Wi-Fi needs ({} for a folder), or None when it was not given."""
        from . import export_server as S
        from . import remote as RM
        dest = self.export_to.get().strip()
        if not S.is_server(dest):
            return {}
        try:
            r = RM.get_remote(re.split(r'[\\/]', dest[len(S.PREFIX):], maxsplit=1)[0].strip())
        except SystemExit as e:
            raise ValueError(str(e))
        if not self.first_time_there(r, re.split(r'[\\/]', dest[len(S.PREFIX):], maxsplit=1)[1:]):
            raise ValueError('')
        return self.remote_env([r])

    def push_to_handheld(self, r, plan):
        """Push new games, Preview push or Mirror... (plan None) for a handheld: it gets its games by the Devices tab, as its menu only shows
        what is in its own folders. True: that is dealt with; False: push to it as to any server."""
        from . import askwin as messagebox
        from . import handhelds
        from . import remote as RM
        kind = handhelds.kind_of(r)
        if kind in ('', 'Generic'):
            return False
        d = handhelds.profile_of(r)
        what = 'Mirror' if plan is None else 'Push'
        go = 'Go to Devices' if plan is None or not d else 'Preview export' if plan else 'Export now'
        said = messagebox.ask_which(what, f"{RM.title(r)} is a handheld ({kind}). It looks for games in folders of its own, so they go there from the Devices tab"
                                    + (f", with the rules of your saved device {d['Name']}" if d else '') + '.\n\nA push makes the folders of your collection there instead, and its menu may not show those.',
                                    go, f'{what} anyway', parent=self.root)
        if said != go:
            return not said
        if d:
            self.saved_device.set(d['Name'])   # (fills in the tab)
        else:
            self.saved_device.set(NOT_SAVED)
            self.device.set(kind)
            self.export_to.set('server:' + r['Name'])
        self.show('Devices')
        if go != 'Go to Devices':
            self.on_export(plan)
        return True

    def first_time_there(self, r, folder):
        """Before something goes to a device over Wi-Fi: its key is trusted, and the folder that holds its games is known. What is missing is
        asked here and now, so the copy can go on. False: no."""
        from . import handhelds
        from . import askwin as messagebox
        from . import remote as RM
        if r.get('ToolsHost'):
            return True   # (the export says what to do with one)
        if not RM.rclone_exe():
            self.message('rclone is needed to copy over Wi-Fi: press Get rclone on the Servers tab first.', 'Over Wi-Fi')
            return False
        if not RM.known_keys(r):
            self.open_busy(f"Looking for {RM.title(r)}...")
            try:
                keys = RM.scan_keys(r)
            except SystemExit as e:
                self.close_busy()
                self.message(f"{e}\n\nIs it switched on and awake, with Wi-Fi and SSH on?", 'Over Wi-Fi', 'error')
                return False
            finally:
                self.close_busy()
            fps = '\n'.join(f'{t}  {RM.fingerprint(b)}' for t, b in keys)
            if not messagebox.askyesno('Over Wi-Fi', f"This is the first time you copy to {RM.title(r)} ({r['Host']}). Is that your device, on your own network?\n\nIts key:\n{fps}\n\n"
                            'With Yes this key is remembered. If another device ever answers at that address, nothing is sent.', parent=self.root):
                return False
            RM.remember_keys(r, keys)
        f = handhelds.of(self.device.get())
        from .deck import KINDS as DECKS   # (their folder is looked up by the copy itself)
        if f and f.device not in DECKS and not r.get('Path') and not any(x.strip('\\/ ') for x in folder):
            if messagebox.askyesno('Over Wi-Fi', f"{RM.title(r)} has no folder yet. On {f.device} the games are in {f.folders[0]}. Use that one?\n\nIt is saved with the server. "
                        'To choose another, press No, then Edit... on the Servers tab.', parent=self.root):
                RM._write_remotes([dict(x, Path=f.folders[0]) if x['Name'] == r['Name'] else x for x in RM.read_remotes()])
            else:
                return False
        return True

    def on_pick_device(self):
        """A saved device was picked: fill in its kind, place and settings."""
        from . import export_roms as E
        d = E.get_device(self.device_profile())
        if not d:
            return
        self.device.set(f"Generic: {d['Layout']}" if d.get('Device') == 'Generic' and d.get('Layout') else d.get('Device') or 'Onion')
        self.refresh_devices()
        self.export_to.set(d.get('Destination', ''))
        hacks = E.hacks_of(d)
        self.send_added.set(hacks in ('all', 'added'))
        self.send_folder.set(hacks in ('all', 'folder'))
        self.send_art.set(not d.get('NoArt'))
        if d.get('Themes') and not os.path.isdir(self.themes_from.get().strip()):
            self.themes_from.set(d['Themes'])
        self.send_themes.set(bool(d.get('Themes')))
        if d.get('Manuals') and not os.path.isdir(self.manuals_from.get().strip()):
            self.manuals_from.set(d['Manuals'])
        self.send_manuals.set(bool(d.get('Manuals')))
        self.exact.set(bool(d.get('Exact')))
        self.dev_choice = {'Systems': list(d.get('Systems') or []), 'LeaveOut': list(d.get('LeaveOut') or []), 'Top': int(d.get('Top') or 0),
                           'TopBy': dict(d.get('TopBy') or {})}
        self.show_device_choices()

    def on_save_device(self):
        from . import export_roms as E
        if not self.export_to.get().strip():
            self.message('Choose where this device is first (Card or folder).', 'Save device', 'warning')
            return
        name = self.ask_text('Save device', 'A name for this device (for example "Handheld" or "Phone"). It keeps its kind, place, '
                             'hacks and cover art settings, its Device rules..., and its own game picks (Pick games...).', self.device_profile() or '')
        if not name:
            return
        old = E.get_device(name)
        keep = old.get('RetroArchPath', '') if old else ''
        E.save_device(dict(self.device_fields(name), RetroArchPath=keep))
        self.refresh_saved_devices()
        self.saved_device.set(next(d['Name'] for d in E.read_devices() if d['Name'].lower() == name.lower()))
        self.save_settings()

    def on_delete_device(self):
        from . import askwin as messagebox
        from . import export_roms as E
        name = self.device_profile()
        if not name:
            self.message('Pick a saved device in the list first.', 'Forget device', 'warning')
            return
        if not messagebox.askyesno('Forget device', f"Forget the device '{name}' and its game picks? The games on it and your "
                                   'collection stay as they are.', parent=self.root):
            return
        E.delete_device(name)
        P.remove_device_picks(self.target.get().strip(), name)
        self.saved_device.set(NOT_SAVED)
        self.refresh_saved_devices()
        self.save_settings()

    def ask_text(self, title, prompt, default='', allow_empty=False):
        """A small box asking for one line of text; None when cancelled (or left empty, unless allow_empty)."""
        tk = self.tk
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title(title)
        winfit.soon(w)
        w.transient(self.root)
        w.geometry(f'440x170+{self.panel.winfo_rootx() + 60}+{self.panel.winfo_rooty() + 120}')
        tk.Label(w, text=prompt, font=self.font, fg=THEME['Text'], bg=THEME['Surface'], justify='left', anchor='w',
                 wraplength=408).place(x=16, y=12, width=408)
        v = self.entry(w, default, 16, 86, 408)
        res = {}

        def ok(*_):
            res['v'] = v.get().strip()
            w.destroy()
        self.button(w, 'Save', 236, 126, 90, 28, 'primary', command=ok)
        self.button(w, 'Cancel', 334, 126, 90, 28, command=w.destroy)
        w.bind('<Return>', ok)
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        self.root.wait_window(w)
        return res['v'] if allow_empty and 'v' in res else (res.get('v') or None)

    def show_fast_zip(self):
        from . import fastzip
        self.has_fast_zip = os.path.isdir(fastzip.folder())
        self.btn_zip.configure(text='Faster zip add-on: in use' if self.has_fast_zip else 'Get faster zipping...')

    def on_fast_zip(self):
        """Fetches the faster zip add-on, or takes it away again."""
        from . import askwin as messagebox
        title = 'Faster zipping'
        if not messagebox.askyesno(title, 'The add-on is in use. Take it away again? Disc games are then zipped more slowly.' if self.has_fast_zip else
                                   'Fetch a small add-on (python-isal, free, 300 KB, from pypi.org) into your own folder? It zips disc games about 8 times '
                                   'faster, for zips 1 to 2% bigger. Its checksum is checked.', parent=self.root):
            return
        self.open_busy('Taking it away...' if self.has_fast_zip else 'Fetching the add-on...')
        try:
            code, out = self.quiet(romtools_cmd() + ['fast-zip', 'remove' if self.has_fast_zip else 'get'], 400, env=tool_env())
        finally:
            self.close_busy()
        self.show_fast_zip()
        last = [l for l in out.splitlines() if l.strip() and not l.startswith('Log: ')][-1:] or ['']
        (messagebox.showerror if code else messagebox.showinfo)(title, last[0], parent=self.root)

    def build_missing(self, pg):
        self.label(pg, 'Games your collection is missing', 8, 8, bold=True)
        self.tbl_progress = self.progress_table(pg, 8, 30, 535, 124)
        self.lbl_progress = self.label(pg, '', 8, 158, 538)
        self.lbl_progress.configure(wraplength=536, justify='left')
        Tooltip(self.button(pg, 'Missing games...', 8, 196, 170, 28, kind='primary', command=lambda: self.open_list('missing')), MINE_TIP)
        Tooltip(self.button(pg, 'Open as a spreadsheet...', 184, 196, 160, 28, command=self.on_open_list),
                "Opens a system's missing list (a .csv file) in the program you have for spreadsheets: to print, sort or share it.")
        Tooltip(self.button(pg, 'What should I get?', 350, 196, 192, 28, command=lambda: self.on_next('get')),
                'A claw machine full of games your collection is missing.\nTick the ones you want: they go on your wish list, which remembers them for you. Nothing is downloaded.')
        self.label(pg, 'Add games you got', 8, 234, bold=True)
        self.lbl_adds_to = self.label(pg, '', 8, 444, 534)
        self.lbl_adds_to.configure(wraplength=530)
        self.label(pg, 'Put new games in this folder (or several: separate with ;), in any subfolders and under any names: each game\'s system '
                       'is worked out from the file. Then press Add these games.', 8, 254, 534).configure(wraplength=530)
        self.acq = self.entry(pg, self.get('Acquired', '; '.join(C.ACQUIRED_ROOTS)), 8, 300, 340)
        self.acq_usual, self.acq_once = self.acq.get().strip(), ''   # (which_acquired)
        Tooltip(self.button(pg, 'Add folder...', 354, 298, command=self.on_add_acquired_folder), 'Chooses one more folder where you put games you got.')
        Tooltip(self.button(pg, 'Open folder', 450, 298, 92, command=self.on_open_acquired), 'Opens that folder, to drop games in. Changes nothing.')
        self.search_all = self.check(pg, 'Look in the folders I build from too (slow)', 8, 330, self.get('SearchAll', False), 300)
        Tooltip(pg.winfo_children()[-1], 'Searches all the folders on the Collection tab as well: adds the games you ticked in Missing games...,\nand marks which of the others your folders have.')
        self.watcho = watchowin.Watcho(self)
        self.watcho_eyes = eyes.Eyes(self, pg, THEME['Surface'], command=self.on_watcho, moves=self.may_move)
        self.watcho_eyes.label.place(x=318, y=330, width=50, height=22)
        self.watcho_on = self.check(pg, 'Boffo Will Watcho', 372, 330, self.get('Watcho', False), 170)
        Tooltip(pg.winfo_children()[-1], 'Ticked: while the tools are open, he watches your Downloads folder, and others if you like. A game that comes down whole goes to your folder for games you got and is added\n'
                                         'to your collection, by your rules; a patch goes to your patches folder. Nothing is asked, overwritten or deleted, and all of it can be put back.\n'
                                         'Anything that is not surely a game stays where it is. Click the eyes for what he did.')
        self.watcho_on.trace_add('write', lambda *_: self.watcho.turn(self.watcho_on.get()))
        self.full_scan = self.check(pg, 'Full scan', 262, 354, False, 280)   # (for one run: never saved)
        Tooltip(pg.winfo_children()[-1], 'Looks at every file again. Unticked, a system is skipped when nothing changed since the last time:\nno new or changed files, the same rules and databases, and the same games in your collection.')
        self.swap_better = self.check(pg, 'Swap in better versions of games I have', 8, 354, self.get('SwapBetter', True), 248)
        Tooltip(pg.winfo_children()[-1], 'When a file here is a better version (a good dump, a later revision, a region you prefer), it takes the place of yours.\nThe old file moves to a "replaced" folder, and is deleted there after 30 days (Settings tab: keep them for good).')
        self.btn_add_acq = self.button(pg, 'Add these games', 8, 408, 170, 30, command=self.on_add_acquired)
        Tooltip(self.btn_add_acq, 'Looks through the folder above and copies what your collection is missing into it, by your rules and regions.\nYour files stay in the folder.')
        self.btn_add_hacks = self.button(pg, 'Patch my games...', 184, 408, 160, 30, command=self.on_add_hacks)
        Tooltip(self.btn_add_hacks, 'ROM hacks and translations come as patch files (.ips, .bps, .xdelta...). This finds the game each is for, makes the patched game and adds it.\nYour own game stays as it is. It can also show you which hacks there are for your games.')
        saved = self.get('Cold', {})
        self.cold = saved if isinstance(saved, dict) else {}   # (the cold storage window's choices)
        self.hacks_from = self.tk.StringVar(value=self.get('HacksFrom', '') or '')   # (these two have no box on a tab, only in Folders...)
        self.cold_home = self.tk.StringVar(value=str(self.cold.get('Folder') or ''))
        self.cold_home.trace_add('write', lambda *_: self.cold.update(Folder=self.cold_home.get().strip()))
        self.then_archive = self.check(pg, 'Then pack them into cold storage', 8, 378, self.cold.get('Auto', False), 244)
        Tooltip(pg.winfo_children()[-1], 'Right after adding: the files you got whose game is in your collection now are packed, one archive for each system, in this month\'s folder,\n'
                                         'without asking. Unticked, a window asks about it afterwards.')
        self.then_delete = self.check(pg, 'and delete the originals that are in it', 262, 378, self.cold.get('AutoDelete', True), 280)
        chk_delete = pg.winfo_children()[-1]
        Tooltip(chk_delete, 'Only once every file has been read back from the archive and matches. Files whose game is not in your collection stay in the folder.')

        def archive_ticks(*_):
            self.cold.update(Auto=self.then_archive.get(), AutoDelete=self.then_delete.get())
            chk_delete.configure(state='normal' if self.then_archive.get() else 'disabled')
        for v in (self.then_archive, self.then_delete):
            v.trace_add('write', archive_ticks)
        archive_ticks()
        self.btn_cold = self.button(pg, 'Cold storage...', 350, 408, 192, 30, command=self.on_cold_menu)
        Tooltip(self.btn_cold, 'An archive for each system with the original files, once their games are in your collection: they take less room, and stay safe.\nAlso tidies up an archive you have.')

    # ------------------------------------------------------------------ state
    def selected_systems(self):
        return [k for k, v in self.sys_vars.items() if v.get()]

    def show_adds_to(self):
        """The Add games tab says where its games go, and for which systems: both are chosen on the Collection tab."""
        if hasattr(self, 'lbl_adds_to'):
            t, n = self.target.get().strip(), len(self.selected_systems())
            which = 'all systems' if n == len(SYSTEM_LIST) else f"only the {n} system{'' if n == 1 else 's'} ticked"
            text = 'Choose the folder of your collection first (Collection tab).' if not self.target_ok else 'Tick at least one system first (Collection tab: Systems).' if not n else \
                f'Added to {t}, by your rules and regions, for {which} (change these on the Collection tab).'
            self.lbl_adds_to.configure(text=text, fg=THEME['Info'] if self.target_ok and n else THEME['Danger'])

    def update_target_status(self):
        t = self.target.get().strip()
        ok = bool(t) and not C.is_drive_root(t)
        self.target_ok = ok
        self.show_adds_to()
        if not getattr(self, 'busy', False):
            for b in [getattr(self, n, None) for n in ('btn_plan', 'btn_run', 'btn_wipe', 'btn_rewind', 'btn_add_acq', 'btn_add_hacks', 'btn_export_plan', 'btn_export')]:
                if b is not None:
                    self.enable(b, ok)
        if not t:
            self.lbl_target.configure(text='Choose where your collection goes (Browse...): a folder on the drive or card you want. '
                                           'Preview and Make it Boffo! stay off until you do.', fg=THEME['Danger'])
            return
        if not ok:
            self.lbl_target.configure(text=f"Your collection can't be a whole drive: choose or make a folder on it, such as "
                                           f"{os.path.join(t.rstrip(chr(92) + '/') + os.sep, 'Curated ROMs')}.", fg=THEME['Danger'])
            return
        where = ''
        try:
            where = ' On ' + C.drive_text(t) + '.'
        except Exception:
            pass
        if not os.path.isdir(t):
            self.lbl_target.configure(text='New folder: a new collection will be built there.' + where, fg=THEME['Good'])
            return
        ours = sorted(n for n in os.listdir(t) if os.path.exists(os.path.join(t, n, '_cleanup report.csv')))
        if ours:
            from tkinter import font
            wide = font.Font(root=self.root, font=self.head if self.look.pixels else self.font).measure

            def text(n):
                names = ', '.join(ours[:n]) + (f' and {len(ours) - n} more' if n < len(ours) else '')
                return f"It's Boffo! (collection detected) {len(ours)} system{'' if len(ours) == 1 else 's'}{': ' + names if n else ''}. New games are added, missing systems built.{where}"
            # as many names as fit on the two lines (a line that breaks early leaves some room unused)
            self.lbl_target.configure(text=next((text(n) for n in range(len(ours), 0, -1) if wide(text(n)) < 2 * 520 - 90), text(0)), fg=THEME['Info'])
        else:
            self.lbl_target.configure(text='No collection made by these tools here yet: one will be built (other files are left alone).' + where, fg=THEME['Good'])

    PROGRESS_COLUMNS = (('System', 118, 'w'), ('Have', 92, 'center'), ('%', 36, 'center'), ('Missing', 76, 'center'), ('Gained', 60, 'center'),
                        ('Got', 50, 'center'), ('Marked X', 90, 'center'))

    def progress_table(self, parent, x, y, w, h):
        """The Add games tab's progress table: one row per system."""
        ttk = self.ttk
        style = ttk.Style(self.root)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Progress.Treeview', background=THEME['Input'], fieldbackground=THEME['Input'], foreground=THEME['Text'],
                        bordercolor=THEME['Border'], lightcolor=THEME['Input'], darkcolor=THEME['Input'], rowheight=20, font=self.font)
        style.map('Progress.Treeview', background=[('selected', THEME['Border'])], foreground=[('selected', THEME['Text'])])
        style.configure('Progress.Treeview.Heading', background=THEME['Surface'], foreground=THEME['Gold'], bordercolor=THEME['Border'],
                        lightcolor=THEME['Surface'], darkcolor=THEME['Surface'], relief='flat', font=self.head)
        style.map('Progress.Treeview.Heading', background=[('active', THEME['Surface'])])
        cols = [c[0] for c in self.PROGRESS_COLUMNS]
        tv = ttk.Treeview(parent, columns=cols, show='headings', style='Progress.Treeview', selectmode='none')
        for name, width, anchor in self.PROGRESS_COLUMNS:
            tv.heading(name, text=name, anchor=anchor)
            tv.column(name, width=width, minwidth=width, anchor=anchor, stretch=name == self.PROGRESS_COLUMNS[0][0])
        tv.tag_configure('odd', background=THEME['Surface'])
        tv.tag_configure('none', foreground=THEME['Muted'])
        tv.tag_configure('over', background=THEME['Border'], foreground=THEME['Gold'])
        # a system with a list of missing games opens it with a click; the row under the mouse lights up, and says what it is about
        tip, at = Tooltip(tv, ''), {'row': '', 'cell': None}

        def over(e=None):
            row = tv.identify_row(e.y) if e and tv.identify_region(e.x, e.y) == 'cell' else ''
            cell = (row, tv.identify_column(e.x) if row else '')
            if cell == at['cell']:
                return
            for r, on in ((at['row'], False), (row, True)):
                if r and tv.exists(r):
                    plain = self.row_tags.get(r, [])
                    tv.item(r, tags=['over'] if on and self.lists.get(r) else plain)
            at.update(row=row, cell=cell)
            crowns()
            tv.configure(cursor='hand2' if self.lists.get(row) else '')
            tip.hide()
            tip.text = self.progress_tip(row, cols[int(cell[1][1:]) - 1]) if row else ''
            if tip.text:
                tip.later()

        # a system with nothing missing gets the crown there: a table cell can't hold a picture, so it lies on top, and moves along
        from .trophies import crown
        on_top = {}

        def crowns(*_):
            for r in [r for r in on_top if r not in self.full or not tv.exists(r)]:
                on_top.pop(r).destroy()
            for r in self.full:
                box = tv.bbox(r, 'Missing') if tv.exists(r) else ''
                if not box:
                    if r in on_top:
                        on_top[r].place_forget()
                    continue
                if r not in on_top:
                    c = on_top[r] = self.tk.Label(tv, image=crown(self, 1, 1), bd=0, padx=0, pady=0)
                    for what in ('<Motion>', '<ButtonRelease-1>', '<MouseWheel>', '<Button-4>', '<Button-5>'):
                        c.bind(what, lambda e, c=c, what=what: tv.event_generate(what, x=c.winfo_x() + e.x, y=c.winfo_y() + e.y, **({'delta': e.delta} if what == '<MouseWheel>' else {})))
                tags = tv.item(r, 'tags')
                on_top[r].configure(bg=THEME['Border' if 'over' in tags else 'Surface' if 'odd' in tags else 'Input'])
                on_top[r].place(x=box[0] + (box[2] - on_top[r].winfo_reqwidth()) // 2, y=box[1] + (box[3] - on_top[r].winfo_reqheight()) // 2)
        self.show_crowns = crowns

        def click(e):
            row = tv.identify_row(e.y) if tv.identify_region(e.x, e.y) == 'cell' else ''
            if self.lists.get(row):
                over()
                self.open_list('missing', row)
        self.lists, self.first_list, self.row_tags, self.full = {}, {}, {}, set()
        tv.bind('<Configure>', crowns, add='+')
        tv.bind('<Map>', crowns, add='+')
        tv.bind('<Motion>', over)
        tv.bind('<Leave>', lambda e: over(), add='+')
        tv.bind('<MouseWheel>', lambda e: over(), add='+')
        tv.bind('<ButtonRelease-1>', click)
        sb = self.ttk.Scrollbar(parent, command=tv.yview)
        from .gridlines import Grid
        self.progress_grid = Grid(self, tv, lambda *a: (sb.set(*a), crowns()))
        tv.place(x=x, y=y, width=w - 14, height=h)
        sb.place(x=x + w - 14, y=y, width=14, height=h)
        return tv

    def progress_tip(self, name, column):
        if name in self.full and column == 'Missing':
            return f'Nothing is missing from {name}: you have every licensed game from your regions.'
        if name == 'Arcade' and not self.lists.get(name):
            return ('The arcade games you have.' if column == 'Have' else 'Not applicable: nobody keeps a list of every arcade game that was released, so there is nothing to compare yours with.')
        if not self.lists.get(name):
            return f'No list for {name} yet. Run with List missing games ticked, on the Collection tab.'
        if column == 'Gained' and self.first_list.get(name):
            return f'Since the first list, of {self.first_list[name]}.'
        if column == 'Got':
            return 'Games added from the folders with games you got.'
        if column == 'Marked X':
            return 'Games you ticked in the list, still to be added.'
        if str(self.tbl_progress.set(name, 'Missing')) == 'next run':
            return f'Click to see what is missing from {name}. The numbers come with the next run that lists missing games.'
        return f'Click to see what is missing from {name}.'

    def update_missing_progress(self):
        from .find_missing import progress
        t = self.target.get().strip()
        rows, notes = [], set()
        self.lists, self.first_list, self.row_tags, self.full = {}, {}, {}, set()
        found = False
        if t and os.path.isdir(t):
            for name in sorted(os.listdir(t), key=C.system_rank):
                d = os.path.join(t, name)
                if not os.path.exists(os.path.join(d, '_cleanup report.csv')):
                    continue
                found = True
                hp = os.path.join(d, '_missing games history.csv')
                if name == 'Arcade' and not os.path.exists(hp):   # (there is no list of all arcade games to compare with)
                    n = arcade_count(d)
                    if n:
                        rows.append((name, f'{n:,}', *['N/A'] * 5))
                        continue
                if not os.path.exists(hp):
                    self.lists[name] = has_list = os.path.exists(os.path.join(d, '_missing games.csv'))
                    rows.append((name, '-', '-', 'next run' if has_list else 'no list yet', '-', '-', '-'))
                    continue
                try:
                    h = C.read_csv(hp)
                    first, last = h[0], h[-1]
                    self.lists[name], self.first_list[name] = os.path.exists(os.path.join(d, '_missing games.csv')), first['Date'][:10]
                    p = progress(h)   # (none before the first run that counts this way)
                    have, part, gain = (f'{p[0]:,} of {p[1]:,}', '' if not p[1] else f'{100 * p[0] // p[1]}%', p[2]) if p else (f"{int(last['Have']):,}", '', int(last['Have']) - int(first['Have']))
                    ap = os.path.join(d, '_acquired games.csv')
                    got = len(C.read_csv(ap)) if os.path.exists(ap) else 0
                    mk = str(last.get('Marked', ''))
                    gone = p[1] - p[0] if p else int(last.get('Missing') or 0)
                    if p and p[1] and gone <= 0:
                        self.full.add(name)
                    rows.append((name, have, part, f'{gone:,} \u203a' if gone > 0 else '' if name in self.full else '0', f"{'+' if gain > 0 else ''}{gain:,}", f'{got:,}', mk or '0'))
                except Exception as e:
                    rows.append((name, '-', '-', 'unreadable', '-', '-', '-'))
                    notes.add(f'{name}: could not read its history ({e})')
        tv = self.tbl_progress
        tv.delete(*tv.get_children())
        for i, r in enumerate(rows):
            tags = self.row_tags[r[0]] = (['odd'] if i % 2 else []) + (['none'] if r[1] == '-' else [])
            tv.insert('', 'end', iid=r[0], values=r, tags=tags)
        if not found:
            text = 'No collection there yet.'
        else:
            text = 'Click a system to see what is missing there. Have and Missing count the licensed games from your regions.'
            text += ' ' + ' '.join(sorted(n + '.' for n in notes if ':' in n))
        self.show_crowns()
        self.lbl_progress.configure(text=text)

    # ------------------------------------------------------------------ top games
    def build_top(self, pg):
        from . import top_games as T
        self.label(pg, 'Top games  (needs internet)', 8, 6, 370, bold=True)

        def on_device():
            self.show('Devices')
            self.on_device_choices()
        b = self.button(pg, 'Top games for a device...', 386, 4, 156, 24, command=on_device)
        Tooltip(b, 'Puts the best-rated games of your collection on a handheld or card, next to what is there already.\nNo separate folder is built, and nothing is cleared.')
        self.label(pg, "Builds a separate collection of only the best-rated games of each system ticked on the Collection tab, "
                       "from your folders. Use it ONLY on a folder you don't mind having cleared completely and built again: "
                       "never your main collection, a micro SD card you use, or a collection you've put work into. "
                       "Every build deletes what the last one wrote.", 8, 30).configure(wraplength=512, justify='left')
        self.label(pg, 'Folder for the top games', 8, 104, bold=True)
        self.top_target = self.entry(pg, self.get('TopTarget', ''), 8, 124, 420)
        self.top_target.trace_add('write', lambda *_: self.update_top_info())
        Tooltip(self.button(pg, 'Browse...', 436, 122, 106, command=lambda: self._browse(self.top_target, 'A new or empty folder for the top games')),
                'Chooses the folder the top games are built in. Each build clears it first.')
        self.lbl_top_target = self.label(pg, '', 8, 150)
        self.lbl_top_target.configure(wraplength=512, justify='left')
        self.label(pg, 'How many games of each system', 8, 186, bold=True)
        saved = self.get('TopSizeBy', {})
        self.top_by = {s: int(n) for s, n in (saved if isinstance(saved, dict) else {}).items() if s in SYSTEM_LIST and str(n).isdigit() and int(n)}
        self.label(pg, 'The top', 8, 208, 48, color=THEME['Text'])
        self.top_size = self.entry(pg, str(self.get('TopSize', 50) or 50), 58, 206, 56)
        self.top_size.trace_add('write', lambda *_: self.update_top_info())
        self.lbl_top_by = self.label(pg, '', 122, 208, 414, color=THEME['Text'])
        # how many rated games each system has: a short hint here, the table in the "Per system..." window
        Tooltip(self.button(pg, 'Per system...', 8, 236, 120, command=self.on_top_known), 'A number of games for each system, next to how many rated games it has.')
        self.lbl_top_known = self.label(pg, '', 136, 238, 400)
        self.lbl_top_known.configure(wraplength=396, justify='left', fg=THEME['Muted'])
        self.top_rules = self.check(pg, 'Follow my Rules tab here too', 8, 290, self.get('TopRules', True), 536)
        Tooltip(pg.winfo_children()[-1], 'Kinds of games you leave out there stay out here, and your always-keep list counts. Unticked, the ratings alone decide.')
        self.top_hacks = self.check(pg, 'Hacks may be top games too', 8, 312, self.get('TopHacks', False), 300)
        Tooltip(pg.winfo_children()[-1], 'A hack then counts when it is rated under its own name.')
        # what is left out: chosen in the "Leave out..." window, summed up here
        kinds = self.get('TopLeaveOut', None)
        self.top_left = {'Kinds': set(T.DEFAULT_LEAVE_OUT if kinds is None else [x for x in str(kinds).split(',') if x in T.KINDS]),
                         'Homebrew': bool(self.get('TopHomebrew', False)), 'Unlicensed': bool(self.get('TopUnlicensed', False)),
                         'Fill': bool(self.get('TopFill', False)), 'MinVotes': str(self.get('TopMinVotes', '') or '')}
        Tooltip(self.button(pg, 'Leave out...', 436, 310, 106, command=self.on_top_left), 'Kinds of games that never count as top games, and how many votes a game needs.')
        self.lbl_top_left = self.label(pg, '', 8, 336, 420)
        self.lbl_top_left.configure(wraplength=416, justify='left', fg=THEME['Muted'])
        self.lbl_top_keys = self.label(pg, '', 8, 374, 420)
        self.lbl_top_keys.configure(wraplength=416, justify='left')
        Tooltip(self.button(pg, 'Rating keys...', 436, 372, 106, command=self.on_top_keys), 'Optional: free keys of three more rating sites, for better ratings. LaunchBox works without a key.')
        self.btn_top_plan = self.button(pg, 'Preview top games', 8, 404, 174, 30, command=lambda: self.on_top(True))
        self.btn_top_run = self.button(pg, 'Build top games', 188, 404, 174, 30, 'primary', command=lambda: self.on_top(False))
        Tooltip(self.btn_top_plan, 'Lists which games would be chosen. Nothing is built or cleared.')
        Tooltip(self.btn_top_run, 'CLEARS the folder above, then builds the top games in it.')
        Tooltip(self.button(pg, 'Open folder', 368, 404, 174, 30, command=self.on_top_open), 'Opens the folder with the top games. Changes nothing.')

    def top_problem(self, t):
        """Why the folder can't hold the top games, or ''."""
        from . import top_games as T
        if not t:
            return 'Choose a new or empty folder for the top games (Browse...).'
        if C.is_drive_root(t):
            return f"A whole drive can't be used: choose a new folder on it, such as {os.path.join(t.rstrip(chr(92) + '/') + os.sep, 'Top games')}."
        main = self.target.get().strip()
        if main and not C.is_drive_root(main) and (C.under(t, main) or C.under(main, t)):
            return 'This is (or is inside, or holds) your main collection (Collection tab). The top games need a folder of their own.'
        if os.path.isdir(t) and os.listdir(t) and not os.path.exists(os.path.join(t, T.MARKER)):
            return 'This folder is not empty and was not made by top games: choose a new or empty one (it is cleared on every build).'
        return ''

    def update_top_info(self):
        from . import top_games as T
        if not hasattr(self, 'lbl_top_known'):
            return
        t = self.top_target.get().strip()
        why = self.top_problem(t)
        if why:
            self.lbl_top_target.configure(text=why, fg=THEME['Danger'])
        else:
            made = os.path.exists(os.path.join(t, T.MARKER))
            where = ''
            try:
                where = ' On ' + C.drive_text(t) + '.'
            except Exception:
                pass
            self.lbl_top_target.configure(text=('Made by top games before: the next build clears it first.' if made else
                                                'New or empty: the top games will be built here.') + where, fg=THEME['Info'] if made else THEME['Good'])
        if not getattr(self, 'busy', False):
            for b in (self.btn_top_plan, self.btn_top_run):
                self.enable(b, not why)
        counts = T.rated_counts(include_hacks=self.top_hacks.get())
        top = self.top_numbers()
        k = len(top.by)
        own = ', '.join(f'{n} of {s}' for s, n in top.by.items()) if k < 4 else f'{k} systems with their own number'
        self.lbl_top_by.configure(text='games of each system' + (f', except {own}.' if k else '.'))
        if counts is None:
            self.lbl_top_known.configure(text='How many rated games each system has shows after the first preview or build '
                                              '(the ratings download is about 110 MB).')
        else:
            few = [s for s in self.selected_systems() if (self.top_known_row(s, counts)[3] or 0) < top.of(s) and self.top_known_row(s, counts)[3] is not None]
            self.lbl_top_known.configure(text=f"Some systems have fewer games that can be kept than you ask for: {', '.join(few)}." if few else
                                              "Your own number for each system, next to how many rated games it has.")
        k = T.keys()
        self.lbl_top_keys.configure(text='Ratings: LaunchBox.  IGDB: '
                                         + ('key set' if k['igdb_id'] and k['igdb_secret'] else 'no key') + '.  RAWG: '
                                         + ('key set' if k['rawg'] else 'no key') + '.  RetroAch.: '
                                         + ('key set' if k['ra'] else 'no key') + '.')
        self.lbl_top_left.configure(text=self.top_left_text())

    def top_ranks_dir(self):
        return os.path.join(self.work.get().strip() or C.WORK_ROOT, 'top-games', 'ranks')

    def top_known_row(self, sys_, counts):
        """(rated games, ranked by the last plan or build, above the quality cut there, how many can be kept) for a
        system; the last plan's numbers are None when it didn't do that system."""
        rated, ranked, above = (counts or {}).get(sys_, 0), None, None
        try:
            with open(os.path.join(self.top_ranks_dir(), f'{sys_}.tsv'), encoding='utf-8') as f:
                ranks = []
                for line in f:
                    p = line.rstrip('\r\n').split('\t')
                    if p[0] in ('K', 'S') and len(p) > 2 and p[2].isdigit():
                        ranks.append(int(p[2]))
                    elif p[0] == 'L' and len(p) > 1 and p[1].isdigit():
                        above = int(p[1])
                ranked = max(ranks or [0])
                if above is None:
                    above = ranked
        except OSError:
            pass
        return rated, ranked, above, above

    def top_numbers(self):
        """How many games of each system: an export_rules.Top. A box without a number in it counts as 50."""
        from . import export_rules as R
        v = self.top_size.get().strip()
        return R.Top(int(v) if v.isdigit() and int(v) else 50, self.top_by)

    def on_top_known(self):
        """How many games to ask of each system, next to its rated games (LaunchBox) and, from the last plan or build, how many were
        ranked and how many can be kept (above the quality cut: not in the bottom third)."""
        from . import export_rules as R, top_games as T
        tk = self.tk
        counts = T.rated_counts(include_hacks=self.top_hacks.get())
        top = self.top_numbers()
        picked = set(self.selected_systems())
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title('Top games: how many of each system')
        winfit.soon(w)
        w.transient(self.root)
        tk.Label(w, text='Type how many games you want of each system. A system with fewer gives all it can. '
                         'Systems not ticked on the Collection tab are greyed.', font=self.font, fg=THEME['Muted'],
                 bg=THEME['Surface'], justify='left', anchor='w', wraplength=560).grid(row=0, column=0, columnspan=6, sticky='w', padx=16, pady=(10, 6))
        heads = ('System', 'Rated games', 'Ranked', 'Can be kept', 'Keep the top', '')
        for c, h in enumerate(heads):
            tk.Label(w, text=h, font=self.head, fg=THEME['Gold'], bg=THEME['Input'], anchor='w' if c == 0 else 'e',
                     padx=8, pady=2).grid(row=1, column=c, sticky='we', padx=(16 if c == 0 else 0, 16 if c == len(heads) - 1 else 0))
        nums, says = {}, {}

        def judge(s, can):
            n = nums[s].get().strip()
            short = can is not None and n.isdigit() and int(n) > can
            says[s].configure(text='' if can is None or not n.isdigit() else f'only {can:,}' if short else 'full',
                              fg=THEME['Danger'] if short and s in picked else THEME['Muted'])
        for r, s in enumerate(RATED_LIST, 2):
            rated, ranked, above, can = self.top_known_row(s, counts)
            fg = THEME['Text'] if s in picked else THEME['Muted']
            vals = (f'{SYSTEM_LIST[s]} ({s})', f'{rated:,}' if counts is not None else '-', '-' if ranked is None else f'{ranked:,}',
                    '-' if above is None else f'{above:,}')
            bg = THEME['Surface'] if r % 2 else THEME['Back']
            for c, v in enumerate(vals):
                tk.Label(w, text=v, font=self.font, fg=fg, bg=bg, anchor='w' if c == 0 else 'e', padx=8, pady=0).grid(
                    row=r, column=c, sticky='nswe', padx=(16 if c == 0 else 0, 0))
            nums[s] = tk.StringVar(value=str(top.of(s)))
            tk.Frame(w, bg=bg).grid(row=r, column=4, sticky='nswe')
            tk.Entry(w, textvariable=nums[s], font=self.font, width=6, justify='right', bg=THEME['Input'], fg=fg, insertbackground=THEME['Text'], relief='flat', bd=0,
                     highlightthickness=1, highlightbackground=THEME['Border'], highlightcolor=THEME['Gold']).grid(row=r, column=4, sticky='e', padx=8)
            says[s] = tk.Label(w, font=self.font, bg=bg, anchor='e', padx=8, pady=0)
            says[s].grid(row=r, column=5, sticky='nswe', padx=(0, 16))
            nums[s].trace_add('write', lambda *_, s=s, can=can: judge(s, can))
            judge(s, can)
        last = len(RATED_LIST) + 2
        fill = tk.Frame(w, bg=THEME['Surface'])
        fill.grid(row=last, column=0, columnspan=6, sticky='w', padx=16, pady=(8, 0))
        num = tk.StringVar(value=str(top.base))

        def put(which):
            for s, v in nums.items():
                if which(s):
                    v.set(num.get().strip())
        look = dict(font=self.font, bg=THEME['Input'], fg=THEME['Text'], relief='flat', highlightthickness=1, highlightbackground=THEME['Border'])
        press = dict(look, font=self.look.press, activebackground=THEME['Border'], activeforeground=THEME['Text'], cursor='hand2', **self.look.edge)
        tk.Label(fill, text='Fill in the top', font=self.font, fg=THEME['Text'], bg=THEME['Surface']).pack(side='left')
        tk.Entry(fill, textvariable=num, width=6, justify='right', insertbackground=THEME['Text'], highlightcolor=THEME['Gold'], **look).pack(side='left', padx=6)
        tk.Label(fill, text='for:', font=self.font, fg=THEME['Text'], bg=THEME['Surface']).pack(side='left', padx=(0, 6))
        for text, which in (('Disc systems', lambda s: s in R.DISCS), ('Cartridge systems', lambda s: s not in R.DISCS and s != 'ARCADE'), ('Every system', lambda s: True)):
            tk.Button(fill, text=text, command=lambda which=which: put(which), padx=10, **press).pack(side='left', padx=(0, 6))
        tk.Label(w, text='Rated games: rated by the LaunchBox Games Database (hacks ' + ('included' if self.top_hacks.get() else 'not counted') +
                         '). Ranked and Can be kept come from the last preview or build ("-": not done yet): ranked games have enough '
                         'votes; all but the bottom-rated third can be kept (all of them with "Fill" in Leave out...).',
                 font=self.font, fg=THEME['Muted'], bg=THEME['Surface'],
                 justify='left', anchor='w', wraplength=580).grid(row=last + 1, column=0, columnspan=6, sticky='w', padx=16, pady=(6, 2))

        def ok():
            bad = next((s for s, v in nums.items() if not v.get().strip().isdigit() or not int(v.get())), None)
            if bad:
                self.message(f'{SYSTEM_LIST[bad]}: give the number of games as a number, 1 or more. To leave a system out, untick it on the Collection tab.', 'Top games')
                return
            n = {s: int(v.get()) for s, v in nums.items()}
            many = list(n.values())
            # the number most systems have goes in the box on the tab; the others are kept as their own
            base = top.base if top.base in many else max(many, key=many.count)
            self.top_by = {s: x for s, x in n.items() if x != base}
            self.top_size.set(str(base))
            w.destroy()
            self.update_top_info()
            self.save_settings()
        foot = tk.Frame(w, bg=THEME['Surface'])
        foot.grid(row=last + 2, column=0, columnspan=6, sticky='e', padx=16, pady=(2, 10))
        tk.Button(foot, text='OK', width=10, command=ok, **dict(press, font=self.head, bg=THEME['Gold'], fg=THEME['Back'])).pack(side='left', padx=(0, 6), ipady=2)
        tk.Button(foot, text='Cancel', width=10, command=w.destroy, **press).pack(side='left', ipady=2)
        for c, mw in enumerate((200, 90, 70, 90, 96, 80)):
            w.grid_columnconfigure(c, minsize=mw)
        w.bind('<Escape>', lambda e: w.destroy())
        w.update_idletasks()
        y = max(0, min(self.panel.winfo_rooty() - 40, w.winfo_screenheight() - w.winfo_reqheight() - 80))
        w.geometry(f'+{self.panel.winfo_rootx() - 40}+{y}')
        w.grab_set()
        return w

    def top_left_text(self):
        """The Leave out... choices in a sentence."""
        from . import top_games as T
        s = self.top_left
        kinds = [{'education': 'educational', 'casino': 'casino', 'quiz': 'quiz', 'board': 'board'}[x] for x in T.KINDS if x in s['Kinds']]
        parts = ['packs'] + ([', '.join(kinds) + ' games'] if kinds else []) + (['homebrew'] if s['Homebrew'] else []) \
            + (['unlicensed games'] if s['Unlicensed'] else [])
        mv = s['MinVotes'].strip()
        parts.append('games with too few votes' + ('' if not mv else f' (under {mv})') if mv != '0' else '')
        parts = [x for x in parts if x]
        return ('Left out: ' + ', '.join(parts[:-1]) + (' and ' if len(parts) > 1 else '') + parts[-1] + '. '
                + ('Fills up to the top N.' if s['Fill'] else "And each system's bottom-rated third."))

    def on_top_left(self):
        """What top games leaves out: kinds of games (by LaunchBox's genres), homebrew, unlicensed games, games with too
        few votes, and each system's bottom-rated third."""
        from . import top_games as T
        tk = self.tk
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title('Top games: what is left out')
        winfit.soon(w)
        w.transient(self.root)
        w.geometry(f'560x466+{self.panel.winfo_rootx() - 3}+{self.panel.winfo_rooty() + 20}')
        y = [12]

        def text(s, bold=False, fg=THEME['Text']):
            lb = tk.Label(w, text=s, font=self.head if bold else self.font, fg=THEME['Gold'] if bold else fg, bg=THEME['Surface'], justify='left', anchor='nw', wraplength=528)
            lb.place(x=16, y=y[0], width=528)
            w.update_idletasks()
            y[0] += lb.winfo_reqheight() + 4

        def box(label, value):
            v = self.check(w, label, 16, y[0], value, 528)
            y[0] += 24
            return v
        s = self.top_left
        text('Packs and compilations are never ranked: their games are, on their own.', fg=THEME['Muted'])
        text('Kinds of games (by the LaunchBox Games Database\'s genres)', bold=True)
        labels = {'education': 'Educational games (learning, typing, drawing...)', 'casino': 'Casino games (pachinko, slots, poker, blackjack...)',
                  'quiz': 'Quiz and trivia games', 'board': 'Board games (chess, mahjong, shogi, Monopoly...)'}
        kinds = {kk: box(labels[kk], kk in s['Kinds']) for kk in T.KINDS}
        text('Made outside the usual way', bold=True)
        homebrew = box('Homebrew (made by fans or small makers, often long after the system)', s['Homebrew'])
        unl = box('Unlicensed games (bootlegs, unofficial carts, arcade bootlegs)', s['Unlicensed'])
        text('Too few votes', bold=True)
        text(f'A game rated by only a few people is not ranked. Empty: the bar is set per system (about {T.MIN_VOTES_HIGH} votes on big '
             f'systems, {T.MIN_VOTES_LOW} on small ones like the WonderSwan; 30 on the C64, or 20 for games IGDB knows). 0: no minimum.', fg=THEME['Muted'])
        tk.Label(w, text='Minimum votes', font=self.font, fg=THEME['Text'], bg=THEME['Surface'], anchor='w').place(x=16, y=y[0] + 2, width=120)
        mv = self.entry(w, s['MinVotes'], 140, y[0], 80)
        y[0] += 32
        text('Quality cut', bold=True)
        fill = box("Fill up to the top N with each system's bottom-rated third too", s['Fill'])
        text('Off: the bottom-rated third of each system is left out (that is where the shovelware is), so a system can get fewer.',
             fg=THEME['Muted'])

        def save():
            m = mv.get().strip()
            if m and not m.isdigit():
                self.message('Minimum votes: a number (0 or more), or empty for the per-system bar.', 'Top games')
                return
            s['Kinds'] = {kk for kk, v in kinds.items() if v.get()}
            s['Homebrew'], s['Unlicensed'], s['Fill'], s['MinVotes'] = homebrew.get(), unl.get(), fill.get(), m
            w.destroy()
            self.update_top_info()
        self.button(w, 'OK', 360, y[0] + 8, 90, 28, 'primary', command=save)
        w.geometry(f'560x{y[0] + 50}')   # as high as its text turned out
        self.button(w, 'Cancel', 456, y[0] + 8, 90, 28, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        return w

    def key_tip(self):
        """Top games without the optional rating keys: says once what they would add. False: don't build now."""
        from . import askwin, top_games as T
        k = T.keys()
        none = [n for n, there in (('IGDB', k['igdb_id'] and k['igdb_secret']), ('RAWG', k['rawg']), ('RetroAchievements', k['ra'])) if not there]
        if not none or self.settings.get('KeyTipOff'):
            return True
        names = none[0] if len(none) == 1 else ', '.join(none[:-1]) + ' and ' + none[-1]
        said, off = askwin.ask_tick('Better top games', f"Top games works as it is. With {'a free key' if len(none) == 1 else 'free keys'} from {names} it ranks better, because more people's votes count.\n\n"
                                    f"It takes a few minutes, and a free account at {'it' if len(none) == 1 else 'each'}.", "Don't show this again", 'Go on without', 'Add keys...', parent=self.root)
        if off and said:
            self.settings['KeyTipOff'] = True
            self.save_settings()
        if said == 'Add keys...':
            self.on_top_keys()
        return said == 'Go on without'

    def on_top(self, plan):
        from . import top_games as T
        t = self.top_target.get().strip()
        why = self.top_problem(t)
        if why:
            self.message(why, 'Top games')
            return
        sys_ = self.selected_systems()
        if not sys_:
            self.message('Tick at least one system (Collection tab).', 'Top games')
            return
        if not self.top_size.get().strip().isdigit() or not int(self.top_size.get()):
            self.message('How many games of each system: give a number, 1 or more.', 'Top games')
            return
        from . import export_rules as R
        top = self.top_numbers()
        top = R.Top(top.base, {s: n for s, n in top.by.items() if s in sys_})
        if not plan:
            from . import askwin as messagebox
            if not self.key_tip():
                return
            if not messagebox.askokcancel('Build top games',
                                          f'Build a collection of {top.words()} in\n\n{t}\n\n'
                                          'Everything the last top-games build wrote there is deleted first. '
                                          'Use a folder you don\'t mind clearing.', parent=self.root):
                return
        a = ['top-games', '--target', t, '--top', str(top)]
        if len(sys_) < len(SYSTEM_LIST):
            a += ['--only', ','.join(sys_)]
        if plan:
            a.append('--plan')
        if self.top_rules.get():
            if all(v.get() for v in self.cat_vars.values()):
                a.append('--drop-all')
            else:
                a += [flag(k) for k, v in self.cat_vars.items() if v.get()]
            for kk in [x.strip() for x in self.keep.get().split(',') if x.strip()]:
                a += ['--keep-title', kk]
        else:
            a.append('--ignore-rules')
        a += [flag(k) for k, v in self.other_vars.items() if v.get() and k != 'DropHacks']
        if self.top_hacks.get():
            a.append('--include-hacks')
        s = self.top_left
        a += ['--leave-out', ','.join(kk for kk in T.KINDS if kk in s['Kinds']) or 'none']
        if s['Unlicensed'] and '--drop-unlicensed' not in a:
            a.append('--drop-unlicensed')
        if s['Homebrew'] and '--drop-homebrew' not in a:
            a.append('--drop-homebrew')
        if s['MinVotes'].strip():
            a += ['--min-votes', s['MinVotes'].strip()]
        if s['Fill']:
            a.append('--fill')
        if self.no_zip.get():
            a.append('--no-zip')
        if self.work.get().strip():
            a += ['--workspace', self.work.get().strip()]
        order = self.region_order()
        if order:
            a += ['--region-order', ','.join(order)] + (['--only-regions'] if self.only_regions.get() and self.top_rules.get() else [])
        self.start(a, 'Preview top games' if plan else 'Build top games')

    def on_top_open(self):
        self.open_folder(self.top_target.get().strip(), 'Choose a folder for the top games first (Browse...).')

    def on_top_keys(self):
        """How to get the IGDB and RAWG keys (links), and boxes to save them as user settings."""
        import webbrowser
        from . import top_games as T
        tk = self.tk
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title('Rating keys (optional)')
        winfit.soon(w)
        w.transient(self.root)
        w.geometry(f'600x690+{self.panel.winfo_rootx() - 20}+{max(0, self.panel.winfo_rooty() - 90)}')
        y = [12]

        def text(s, bold=False, fg='', h=None):
            lb = tk.Label(w, text=s, font=self.head if bold else self.look.voice(s, self.font), fg=fg or THEME['Gold' if bold else 'Text'], bg=THEME['Surface'], justify='left', anchor='nw', wraplength=568)
            lb.place(x=16, y=y[0], width=568)
            w.update_idletasks()
            y[0] += (h or lb.winfo_reqheight()) + 4
            return lb

        def link(label, url):
            lb = text(label + '  \u2197', fg=THEME['Info'])
            lb.configure(cursor='hand2')
            lb.bind('<Button-1>', lambda e: webbrowser.open(url))

        text('Top games works without these. With them more people\'s votes count, so it ranks better. Each key is free.', fg=THEME['Muted'])
        text('IGDB: ratings, and how many play a game (run by Twitch)', bold=True)
        text('1. Sign in to Twitch: a free account. It asks you to turn on two-factor sign-in first.')
        link('Twitch developer sign-in', 'https://dev.twitch.tv/login')
        text('2. Register an application: any name, category Application Integration, client type Confidential, and this OAuth Redirect URL:')
        text('http://localhost').configure(font=self.font)
        text('3. Open it (Manage). Copy the Client ID, then press New Secret and copy that.')
        link('Twitch developer console: your applications', 'https://dev.twitch.tv/console/apps')
        link('IGDB: getting started', 'https://api-docs.igdb.com/#account-creation')
        text('RAWG: ratings by players', bold=True)
        text('1. Make a free account. 2. Press Get API Key on the API page. What is it for? A personal collection.')
        link('RAWG sign-up', 'https://rawg.io/signup')
        link('RAWG API page', 'https://rawg.io/apidocs')
        text('RetroAchievements: how many people play a game', bold=True)
        text('1. Make a free account, and confirm your email. 2. Copy the Web API Key in your settings.')
        link('RetroAchievements', 'https://retroachievements.org')
        link('RetroAchievements settings (Web API Key)', 'https://retroachievements.org/controlpanel.php')
        text('Paste them here. They are kept in your own user settings, never in the tools folder. Keep them to yourself.', fg=THEME['Muted'])
        text('IGDB_CLIENT_ID, IGDB_CLIENT_SECRET, RAWG_API_KEY, RA_API_KEY', fg=THEME['Muted']).configure(font=self.font)
        k = T.keys()
        boxes = {}
        for name, label, val, secret in (('IGDB_CLIENT_ID', 'IGDB Client ID', k['igdb_id'], False),
                                         ('IGDB_CLIENT_SECRET', 'IGDB Client Secret', k['igdb_secret'], True),
                                         ('RAWG_API_KEY', 'RAWG key', k['rawg'], True),
                                         ('RA_API_KEY', 'RetroAchievements key', k['ra'], True)):
            tk.Label(w, text=label, font=self.look.press, fg=THEME['Text'], bg=THEME['Surface'], anchor='w').place(x=16, y=y[0] + 2, width=176)
            v = self.entry(w, val, 196, y[0], 388)
            if secret:
                w.winfo_children()[-1].configure(show='\u2022')
            boxes[name] = v
            y[0] += 30

        def save():
            for name, v in boxes.items():
                val = v.get().strip()
                if val != (C.get_saved(name) or ''):
                    C.set_saved(name, val)
                if val:
                    os.environ[name] = val
                else:
                    os.environ.pop(name, None)
            w.destroy()
            self.update_top_info()
        self.button(w, 'Save', 400, y[0] + 6, 90, 28, 'primary', command=save)
        self.button(w, 'Cancel', 496, y[0] + 6, 90, 28, command=w.destroy)
        w.geometry(f'600x{y[0] + 46}')   # as tall as what it holds
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        return w

    def save_settings(self):
        sw = [k for k, v in self.cat_vars.items() if v.get()] + [k for k, v in self.other_vars.items() if v.get()] + (['NoZip'] if self.no_zip.get() else []) \
            + (['DeleteLeftOut'] if self.delete_left_out.get() else []) + (['OnlyRegions'] if self.only_regions.get() else [])
        steps = [n for n, v in (('Build', self.step_build), ('Homebrew', self.step_homebrew), ('Art', self.step_art), ('Missing', self.step_missing)) if v.get()]
        try:
            max_age = int(self.max_age.get())
        except ValueError:
            max_age = 30
        o = {'Sources': list(self.sources), 'Target': self.target.get().strip(), 'HostTarget': self.host_target.get().strip(), 'Systems': self.selected_systems(), 'SystemsKnown': list(SYSTEM_LIST), 'Switches': sw,
             'RegionOrder': self.region_order(), 'Steps': steps, 'Export': self.export.get(), 'Device': self.device.get(),
             'ExportTo': self.export_to.get().strip(), 'NoHacks': self.hacks_sent() != 'all', 'Hacks': self.hacks_sent(), 'NoDeviceArt': not self.send_art.get(), 'SendThemes': self.send_themes.get(), 'ThemesFrom': self.themes_from.get().strip(), 'SendManuals': self.send_manuals.get(), 'ManualsFrom': self.manuals_from.get().strip(), 'Exact': self.exact.get(),
             'DeviceSystems': self.dev_choice['Systems'], 'DeviceLeaveOut': self.dev_choice['LeaveOut'], 'DeviceTop': self.dev_choice['Top'], 'DeviceTopBy': self.dev_choice['TopBy'],
             'DeviceProfile': self.device_profile() or '', 'GenericNoPrompt': self.dont_ask.get(), 'ExportWindow': bool(self.settings.get('ExportWindow', True)), 'MaxAgeDays': max_age, 'Workspace': self.work.get().strip(), 'KeepUnpacked': self.keep_unpacked.get(), 'FastDiscZip': self.fast_zip.get(), 'Threads': self.threads.get(), 'SetsFolder': self.sets.get().strip(),
             'Look': self.look_choice.get(), 'AskUpdates': self.ask_updates.get(), 'ServersOpen': sorted(self.servers_open), 'UpdateAsked': self.update_asked, 'Acquired': self.acq.get().strip(), 'SearchAll': self.search_all.get(), 'SwapBetter': self.swap_better.get(), 'SplitPulls': self.split_pulls.get(), 'Cold': self.cold,
             'WrapLog': self.wrap_log.get(), 'DirectOpen': self.direct_open.get(), 'SayHello': self.say_hello.get(), 'MusicMuted': self.muted, 'BadgeSound': self.badge_sound.get(), 'NextSound': self.next_sound.get(), 'NextMoves': self.next_moves.get(),
             'CatchPatches': self.settings.get('CatchPatches', True), 'Watcho': bool(self.settings.get('Watcho')), 'WatchoMinutes': self.settings.get('WatchoMinutes', 30), 'WatchoFrom': self.settings.get('WatchoFrom', ''), 'WatchoFolders': self.settings.get('WatchoFolders') or [], 'WatchoAway': self.settings.get('WatchoAway', True), 'WatchoQuiet': bool(self.settings.get('WatchoQuiet')), 'NextFrom': self.settings.get('NextFrom', 'All systems'), 'NextLean': self.settings.get('NextLean', 'Best rated'), 'NextCount': self.settings.get('NextCount', 3), 'CustomPicture': self.custom_picture, 'ListSystem': self.settings.get('ListSystem', ''), 'HacksFrom': self.hacks_from.get().strip(), 'KeyNoteRead': bool(self.settings.get('KeyNoteRead')), 'KeyTipOff': bool(self.settings.get('KeyTipOff')),
             'TopTarget': self.top_target.get().strip(), 'TopSize': self.top_numbers().base, 'TopSizeBy': self.top_by, 'TopRules': self.top_rules.get(),
             'TopHacks': self.top_hacks.get(), 'TopUnlicensed': self.top_left['Unlicensed'], 'TopHomebrew': self.top_left['Homebrew'],
             'TopLeaveOut': ','.join(kk for kk in ('education', 'casino', 'quiz', 'board') if kk in self.top_left['Kinds']),
             'TopFill': self.top_left['Fill'], 'TopMinVotes': self.top_left['MinVotes']}
        o.update({k: self.settings[k] for k in ('RetroArch', 'TryCore', 'TryOther') if self.settings.get(k)})   # (trying a game out: testgame.py)
        o.update({k: self.settings[k] for k in ('WallLayout', 'WallSort', 'WallSize', 'WallMoves') if k in self.settings})   # (the cover wall)
        o.update(ToolsAt=C.TOOLS_DIR, Drives=C.drives_used([p for k in C.PATH_SETTINGS if isinstance(o.get(k), str) for p in o[k].split(';')] + self.sources + [w for _, w in C.source_list()], self.settings.get('Drives')))
        try:
            with open(SETTINGS_PATH + '.part', 'w', encoding='utf-8') as f:
                json.dump(o, f, indent=4)
            C.replace(SETTINGS_PATH + '.part', SETTINGS_PATH)
        except OSError:
            pass

    def refresh_devices(self):
        """The device list: the built-in layouts, Generic, and your saved Generic profiles."""
        from . import export_roms as E
        names = E.DEVICES + [f"Generic: {p['Name']}" for p in E.read_profiles()]
        self.device_menu.delete(0, 'end')
        for n in names:
            self.device_menu.add_command(label=n, command=self.tk._setit(self.device, n))
        if self.device.get() not in names:
            self.device.set('Generic' if self.device.get().startswith('Generic') else 'Onion')

    def generic_ask(self, dest):
        """Generic export: shows what it will do and asks. The profile name to save; '' when a saved profile fits; None if cancelled."""
        tk = self.tk
        self.sync_env()
        self.open_busy(f'Looking at {dest}...')
        try:
            code, out = self.quiet(romtools_cmd() + ['export', '--device', 'Generic', '--destination', dest, '--detect-only',
                                                     '--source', self.target.get().strip()], 120, env=dict(tool_env(), **self.dest_env))
        finally:
            self.close_busy()
        line = next((l for l in out.splitlines() if l.startswith('PLAN-JSON ')), None)
        if code or not line:
            raise ValueError(f'Could not look at {dest}:\n\n{out[-1500:]}')
        prof = json.loads(line[len('PLAN-JSON '):])
        if prof.get('Saved'):
            return ''
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title('Export: Generic')
        winfit.soon(w)
        w.transient(self.root)
        w.geometry(f'560x470+{self.panel.winfo_rootx() + 7}+{self.panel.winfo_rooty() + 40}')
        tk.Label(w, text='This is what the export will do', font=self.look.big(12), fg=THEME['Gold'], bg=THEME['Surface']).place(x=16, y=12)
        tk.Label(w, text='It fits the folders it found on the destination. Go ahead, and these choices are saved under the name below: '
                 'later exports there use them without asking, and the name appears in the device list.',
                 font=self.font, fg=THEME['Text'], bg=THEME['Surface'], justify='left', anchor='w', wraplength=528).place(x=16, y=40, width=528)
        box = self.text(w, 16, 84, 528, 290)
        self.set_text(box, '\n'.join(prof['Lines']))
        self.label(w, 'Save as:', 16, 386, 60)
        name = self.entry(w, prof['Name'], 80, 385, 464)
        res = {}

        def go():
            res['name'] = name.get().strip() or prof['Name']
            w.destroy()
        self.button(w, 'Go ahead', 344, 426, 100, 30, 'primary', command=go)
        self.button(w, 'Cancel', 450, 426, 94, 30, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        if os.environ.get('ROMGUI_SNAPSHOT'):
            return w
        self.root.wait_window(w)
        return res.get('name')

    def rule_args(self, regions=False):
        """The Rules tab's switches (with regions, the Regions tab's order too)."""
        a = ['--drop-all'] if all(v.get() for v in self.cat_vars.values()) else [flag(k) for k, v in self.cat_vars.items() if v.get()]
        a += [flag(k) for k, v in self.other_vars.items() if v.get()]
        if regions and self.region_order():
            a += ['--region-order', ','.join(self.region_order())]
        return a

    def export_args(self, plan=False, ask=True):
        """The Devices tab's choices, as options of the update command."""
        if not self.export_to.get().strip():
            raise ValueError('Choose where to export to (Devices tab: Card or folder).')
        dest, dev = self.export_to.get().strip(), self.device.get()
        self.dest_env = self.export_env()
        if self.dest_env is None:
            raise ValueError('')
        a = ['--export-to', dest]
        if dev.startswith('Generic: '):
            a += ['--device', 'Generic', '--profile', dev[len('Generic: '):]]
        elif dev == 'Generic':
            a += ['--device', 'Generic']
            if plan or not ask or self.dont_ask.get():
                a.append('--no-prompt')
            else:
                name = self.generic_ask(dest)
                if name is None:
                    raise ValueError('')
                if name:
                    a += ['--save-profile', name]
        else:
            a += ['--device', dev]
        if self.hacks_sent() != 'all' or self.device_profile():
            a += ['--hacks', self.hacks_sent()]
        if not self.send_art.get():
            a.append('--no-device-art')
        if self.send_themes.get() or self.device_profile():
            a += ['--device-themes', self.themes_from.get().strip() if self.send_themes.get() else 'none']
        if self.send_manuals.get() or self.device_profile():
            a += ['--device-manuals', self.manuals_from.get().strip() if self.send_manuals.get() else 'none']
        from . import export_rules as R
        c = self.dev_choice
        top = R.Top(c['Top'], c['TopBy'])
        if c['Systems'] or c['LeaveOut'] or top or self.device_profile():
            a += ['--device-only', ','.join(c['Systems']) or 'all', '--device-leave-out', ','.join(c['LeaveOut']) or 'none', '--device-top', str(top)]
        if self.device_profile():
            # the saved device gets what is on the Devices tab now (picked, then changed), and brings its picks
            if not plan:
                self.save_device_changes()
            a += ['--device-profile', self.device_profile()]
        return a

    def run_args(self, plan=False, ask=True):
        a = ['update']
        sys_ = self.selected_systems()
        if not sys_:
            raise ValueError('Tick at least one system (Collection tab).')
        if len(sys_) < len(SYSTEM_LIST):
            a += ['--only', ','.join(sys_)]
        if plan:
            a.append('--plan')
        t = self.target.get().strip()
        if not t:
            raise ValueError('Choose where your collection goes (Collection tab).')
        if C.is_drive_root(t):
            raise ValueError(f"A whole drive ({t}) can't be your collection: choose a folder on it (Collection tab).")
        a += ['--target', t]
        if self.work.get().strip():
            a += ['--workspace', self.work.get().strip()]
        for s in self.sources:
            a += ['--scan', s]
        a += self.rule_args()
        if self.no_zip.get():
            a.append('--no-zip')
        if self.delete_left_out.get():
            a.append('--delete-left-out')
        for k in [x.strip() for x in self.keep.get().split(',') if x.strip()]:
            a += ['--keep-title', k]
        order = self.region_order()
        if not order:
            raise ValueError('Tick at least one region (Regions tab).')
        a += ['--region-order', ','.join(order)] + (['--only-regions'] if self.only_regions.get() else [])
        for name, v in (('build', self.step_build), ('homebrew', self.step_homebrew), ('art', self.step_art), ('missing', self.step_missing)):
            if not v.get():
                a.append(f'--no-{name}')
        if self.export.get():
            a += self.export_args(plan, ask)
        if self.refresh.get():
            a.append('--refresh-dats')
        a += ['--max-age-days', self.max_age.get().strip() or '30']
        if self.acq.get().strip():
            a += ['--acquired-path', self.acq.get().strip()]
        if self.search_all.get():
            a.append('--search-all-sources')
        if not self.swap_better.get():
            a.append('--no-swap')
        return a

    # ------------------------------------------------------------------ running
    def set_busy(self, busy):
        self.busy = busy
        for b in (self.btn_update, self.btn_add_acq, self.btn_add_hacks, self.btn_cold, self.btn_from_device, self.btn_plan, self.btn_run, self.btn_wipe, self.btn_rewind, self.btn_top_plan, self.btn_top_run, self.btn_export_plan, self.btn_export):
            self.enable(b, not busy)
        if not busy:
            self.update_target_status()   # Preview, Run, Wipe and Add stay off without a target
        self.btn_stop.configure(state='normal' if busy else 'disabled', fg=THEME['Danger'] if busy else THEME['Muted'])
        self.spinner.show(busy)
        self.place_stop()

    def sync_env(self):
        """The tools find the built-in source folders, Homebrew Downloads and Acquired ROMs in the main folder to build from."""
        v = self.sets.get().strip()
        if v:
            os.environ['ROM_SETS'] = v
        else:
            os.environ.pop('ROM_SETS', None)
        # and keep the unpacked sets (or not) as the Settings tab says
        os.environ['ROM_KEEP_UNPACKED'] = '1' if self.keep_unpacked.get() else '0'
        os.environ['ROM_FAST_DISC_ZIP'] = '1' if self.fast_zip.get() else '0'
        t = self.threads.get()
        if t == THREADS_AUTO:
            os.environ.pop('ROM_THREADS', None)
        else:
            os.environ['ROM_THREADS'] = 'max' if t == THREADS_MAX else t

    def start(self, args, what, extra_env=None):
        self.save_settings()
        self.sync_env()
        self.set_text(self.log, '> romtools ' + ' '.join(shlex.quote(x) for x in args) + '\n\n')
        self.show('Log')
        self.runner = Runner(args, extra_env)
        self.run_what, self.run_at = what, ''
        self.planned, self.stopped = 0, False
        self.run_servers, self.env_servers = self.env_servers, []
        self.log_path = ''
        self.progress = {'Start': time.time(), 'Last': time.time(), 'Step': 0, 'StepName': '', 'Sys': '', 'Detail': '', 'Total': 0, 'Done': -1, 'Phase': 0}
        self.overall = overall.Overall(args)
        self.prog_fill.place(x=0, y=0, width=0, height=6)   # (not where the run before ended)
        self.set_busy(True)   # (shows the progress bar too)
        self.status.configure(text=f'{what}...')
        self.root.after(200, self.tick)

    def read_progress(self, line):
        t = line.strip()
        if not t or t.startswith('> ') or t[0] in '\u2554\u2551\u255f\u255a\u250c\u2502\u251c\u2514':   # (a picture or a table)
            return
        if t.startswith('Log: ') and not self.log_path:
            self.log_path = t[5:].strip()
            return
        p = self.progress
        p['Last'] = time.time()
        m = re.search(r'would be deleted \(([\d.]+) MB for Rewind to keep\)$', t)
        if m:
            self.planned += float(m.group(1)) * 1024 ** 2
        m = slow.LINE.match(t)
        if m:   # (slow.py, cold_storage.py: something that takes a while; the count it interrupts goes on after it)
            what, done, total, unit, left, name = m.groups()
            if 'Held' not in p:
                p['Held'] = p['Total'], p['Done'], p['Detail']
            name = (name or '')[2:]
            p.update(Total=int(total), Done=int(done), Detail=f'{what.lower()}{" " + (name if len(name) <= 40 else name[:37] + "...") if name else ""}: {done} of {total} {unit}{left or ""}')
            return
        if 'Held' in p:
            p['Total'], p['Done'], p['Detail'] = p.pop('Held')
        m = re.match(r'^#####\s+(.+)$', t)
        if m:
            p.update(Step=p['Step'] + 1, StepName=m.group(1), Sys='', Detail='', Total=0, Done=-1)
            return
        name = C.boxed(t)
        if name is not None:
            if name:
                p.update(Sys=name, Detail='starting', Total=0, Done=-1)
            return
        m = re.match(r'^unpacking (.+?)(\s+\(.*\))?$', t, re.I)
        if m:
            p.update(Detail=f'unpacking {os.path.basename(m.group(1))} (big archives take minutes)', Total=0, Done=-1)
            return
        m = re.match(r'^\[(\d+)/(\d+)\] (.+)$', t)
        if m:   # (disc games being built: this one has just started)
            n, total, name = int(m.group(1)), int(m.group(2)), m.group(3)
            p.update(Total=total, Done=n - 1, Detail=f'game {n} of {total}: {name if len(name) <= 40 else name[:37] + "..."}')
            return
        m = overall.STATS.match(t)
        if m:   # (rclone, every half minute)
            speed = re.search(r'([\d.]+) ([KMGT]?)i?B/s', t)
            unit = lambda u: u.replace('i', '')
            p.update(Total=0, Done=-1, Detail=f'{m.group(1)} {unit(m.group(2))} of {m.group(3)} {unit(m.group(4))}' + (f' at {speed.group(1)} {speed.group(2)}B/s' if speed else ''))
            return
        m = re.match(r'^(\d+) files?$', t)
        if m:
            p.update(Total=int(m.group(1)), Done=0, Began=time.time(), Detail=f'identifying {m.group(1)} files')
            return
        m = re.match(r'^identified (\d+)(?: of (\d+))?$', t, re.I) or re.match(r'^identifying (\d+) of (\d+)\.\.\.$', t, re.I)
        if m and (m.group(2) or p['Total']):
            done, total = int(m.group(1)), int(m.group(2) or p['Total'])
            if p['Done'] < 0:
                p['Began'] = time.time()
            took = time.time() - p.get('Began', time.time())
            left = took / done * (total - done) if done and took >= 15 else 0   # (a guess, once there is something to go by)
            about = f', about {max(1, round(left / 60))} min left' if left >= 45 else ', under a minute left' if left else ''
            p.update(Total=total, Done=done, Detail=f'identified {done} of {total} files{about}')
            return
        if 0 <= p['Done'] < p['Total'] and not re.match(r'^(Kept|Added|Adding|Copied|Packing|Packed|Reading|All|\d+ (files known|discs?|games?))\b', t):
            return   # keep the count while identifying
        p.update(Total=0, Done=-1, Detail=t if len(t) <= 80 else t[:77] + '...')

    def update_progress(self):
        p = self.progress
        w = PANEL - 22 - (0 if self.current in BUILD_TABS else 88)   # (as in place_stop)
        far, left = self.overall.at()   # (the whole run; without anything to go by yet, the piece that is counted now)
        if far is None and p['Total'] > 0 and p['Done'] >= 0:
            far = min(1.0, p['Done'] / p['Total'])
        if far is not None:
            self.prog_fill.place(x=0, y=0, width=int(w * far), height=6)
        else:
            p['Phase'] = (p['Phase'] + 10) % (w + 120)
            self.prog_fill.place(x=p['Phase'] - 120, y=0, width=120, height=6)
        parts = [self.run_what]
        if p['StepName'] and not (p['Total'] > 0 and p['Done'] >= 0):   # (while counting, the room goes to the count and the time left)
            sn = p['StepName'] if len(p['StepName']) <= 34 else p['StepName'][:31] + '...'
            parts.append(f"step {p['Step']}: {sn}")
        d = f"{p['Sys']}: {p['Detail']}" if p['Sys'] else p['Detail']
        if d:
            if left is not None:   # (one time left is enough: the whole run's)
                d = re.sub(r', (about (?:\d+ min|a minute)|under a minute) left', '', d)
            parts.append(d)
        if self.overall.shown:
            parts.insert(1, f'{int(100 * self.overall.shown)} %' + (f', {overall.words(left)}' if left is not None else ''))
        el = int(time.time() - p['Start'])
        txt = f'[{el // 3600}:{el // 60 % 60:02d}:{el % 60:02d}] ' + ' - '.join(parts)
        quiet = int(time.time() - p['Last'])
        if quiet >= 20:
            txt += f' - still working ({quiet} s since its last message)'
        if self.status_font.measure(txt) > w - 30:
            while txt and self.status_font.measure(txt + '...') > w - 30:
                txt = txt[:-1]
            txt = txt.rstrip() + '...'
        self.status.configure(text=txt)

    def tick(self):
        lines = []
        try:
            while len(lines) < 500:
                lines.append(self.runner.lines.get_nowait())
        except queue.Empty:
            pass
        for l in lines:
            self.progress_step(self.read_progress, l)
            self.progress_step(self.overall.line, l)
            self.password_refused(l)
        if lines:
            self.add_lines(lines)
        if not self.runner.running and self.runner.lines.empty():
            self.set_busy(False)
            self.refresh_devices()   # a Generic export may have saved a profile
            self.prog.place_forget()
            el = int(time.time() - self.progress['Start'])
            took = f' (took {el // 3600}:{el // 60 % 60:02d}:{el % 60:02d})'
            code = self.runner.p.returncode
            self.overall.ended(code == 0)
            msg = f'{self.run_what}: finished{took}.' if code == 0 else f'{self.run_what}: finished with problems (exit code {code}){took}; see the log.'
            self.status.configure(text=msg)
            saved = f'\nThe log is saved in {self.log_path} (Report a bug can open its folder).' if self.log_path else ''
            box = next((at for at in (self.log.search(t, 'end', '1.0', backwards=True) for t in rollup.TITLES) if at), '')
            if box:   # (the summary stays the last thing)
                self.log.configure(state='normal')
                self.log.insert(f'{box} linestart -2l', f'[{msg}]{saved}\n\n')
                self.log.configure(state='disabled')
                self.to_end(self.log)
            else:
                self.set_text(self.log, f'\n[{msg}]{saved}\n', append=True)
            self.update_target_status()
            self.update_missing_progress()
            self.case_button.look()
            self.rewind_need = self.planned if self.run_what == 'Preview' and code == 0 and self.delete_left_out.get() else None
            self.show_odd()
            if self.stopped:   # (what it did until then is written down now, before anything else changes there)
                self.finish_rewind()
            after, self.after_run = self.after_run, None
            if after:
                after(code)
            return
        self.progress_step(self.update_progress)
        self.root.after(200, self.tick)

    def progress_step(self, f, *args):
        """The bar and the line under it only tell about a run: a mistake there must never keep the window from following it to its end."""
        try:
            f(*args)
        except Exception:
            if not self.progress.get('Odd'):   # (once in a run)
                self.progress['Odd'] = True
                import traceback
                self.set_text(self.log, '\n[The progress bar made a mistake; the run goes on. Please report this.]\n' + traceback.format_exc() + '\n', append=True)

    def password_refused(self, line):
        """A run's log says a server refused the login: its password is asked for again the next time."""
        from . import remote as RM
        m = re.match(r'##### (?:Push to|Pull from) (.+) \(\d+ of \d+\)$', line)   # (all servers, one after the other)
        if m:
            self.run_at = m.group(1)
        elif REFUSED.search(line):
            for r in self.run_servers:
                if self.run_at in ('', RM.title(r)):
                    self.forget_passwords(r['Name'])

    # a small "working" window for the few things the window itself waits on
    def open_busy(self, text, cancel=False):
        """The small "Working..." box. cancel: with a Cancel button, which ends what quiet() runs."""
        tk, ttk = self.tk, self.ttk
        self.cancelled = False
        if self.busy:
            self.busy[1].configure(text=text)
            self.root.update()
            return
        f = tk.Toplevel(self.root, bg=THEME['Gold'], padx=1, pady=1)
        f.overrideredirect(True)
        x = self.panel.winfo_rootx() + (PANEL - 380) // 2
        y = self.panel.winfo_rooty() + (600 - 92) // 2
        f.geometry(f'380x92+{x}+{y}')
        inner = tk.Frame(f, bg=THEME['Surface'])
        inner.pack(fill='both', expand=True)
        head = tk.Label(inner, text='Working', font=self.look.big(10), fg=THEME['Gold'], bg=THEME['Surface'], anchor='w')
        head.place(x=38, y=12, width=230)
        spin = gems.Spinner(self, inner, 16, 13, THEME['Surface'])
        spin.show(True)
        since = time.time()

        def alive(n=1):
            """Moving dots, and after a while how long it has been: it is busy, not frozen."""
            if head.winfo_exists():
                s = int(time.time() - since)
                head.configure(text='Working' + '.' * n + ' ' * (3 - n) + ('' if s < 5 else f'   {s} s' if s < 60 else f'   {s // 60}:{s % 60:02}'))
                head.after(400, alive, n % 3 + 1)
        alive()
        msg = tk.Label(inner, text=text, font=self.font, fg=THEME['Text'], bg=THEME['Surface'], anchor='w')
        self.look.talks(msg, 344)
        msg.place(x=16, y=36, width=346)
        style = ttk.Style(f)
        style.theme_use('clam') if 'clam' in style.theme_names() else None
        style.configure('Gold.Horizontal.TProgressbar', troughcolor=THEME['Border'], background=THEME['Gold'], bordercolor=THEME['Border'],
                        lightcolor=THEME['Gold'], darkcolor=THEME['Gold'])
        bar = ttk.Progressbar(inner, mode='indeterminate', style='Gold.Horizontal.TProgressbar')
        bar.place(x=16, y=62, width=346, height=8)
        bar.start(15)
        if cancel:
            self.button(inner, 'Cancel', 282, 8, 80, 24, command=lambda: setattr(self, 'cancelled', True)).configure(cursor='arrow')
        self.root.configure(cursor='watch')
        self.busy = (f, msg, bar)
        self.root.update()

    def close_busy(self):
        if self.busy:
            self.busy[2].stop()
            self.busy[0].destroy()
            self.busy = None
        self.root.configure(cursor='')

    def quiet(self, cmd, timeout=600, env=None, encoding=None, step=None):
        """Runs a program without freezing the window; returns (exit code, output). step: gets the text of each "Step:" line it prints
        (they are left out of the output). Cancel in the busy box ends it: (None, '')."""
        out = {}
        if step:
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding=encoding, errors='replace', env=env,
                                 creationflags=0x08000000 if C.IS_WINDOWS else 0)
            lines, new, end = [], [], time.time() + timeout

            def read():
                for line in p.stdout:
                    (new if line.startswith('  Step: ') else lines).append(line)
            th = threading.Thread(target=read, daemon=True)
            th.start()
            while th.is_alive() or p.poll() is None:
                if self.cancelled or time.time() > end:
                    p.kill()
                    p.wait()
                    return (None, '') if self.cancelled else (-1, 'timed out')
                if new:
                    step(new[-1].partition(':')[2].strip())
                    new.clear()
                self.root.update()
                time.sleep(0.04)
            return p.returncode, ''.join(lines).strip()

        def work():
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, encoding=encoding, errors='replace', timeout=timeout, env=env,
                                   creationflags=0x08000000 if C.IS_WINDOWS else 0)
                out['r'] = (r.returncode, (r.stdout + '\n' + r.stderr).strip())
            except subprocess.TimeoutExpired:
                out['r'] = (-1, 'timed out')
            except OSError as e:
                out['r'] = (-1, str(e))
        th = threading.Thread(target=work, daemon=True)
        th.start()
        while th.is_alive():
            self.root.update()
            time.sleep(0.04)
        return out['r']

    # ------------------------------------------------------------------ updates
    @staticmethod
    def git_problem(text):
        rules = [(r'timed out', 'GitHub did not answer in time (no network?)'),
                 (r'Authentication failed|could not read Username|terminal prompts disabled|Permission denied|Repository not found|403|401', 'signin'),
                 (r'Could not resolve host|unable to access|Connection (timed out|refused)|Failed to connect', 'GitHub could not be reached (no network?)'),
                 (r'no tracking information|No remote repository|does not appear to be a git repository|No such remote|no upstream',
                  'this copy of the tools has no GitHub remote to pull from'),
                 (r"no such ref was fetched|couldn't find remote ref", 'the branch you track does not exist on GitHub (nothing pushed yet?)'),
                 (r'would be overwritten|local changes|Not possible to fast-forward|divergent',
                  'you have local changes that conflict with the update (commit or stash them, then try again)')]
        return next((w for p, w in rules if re.search(p, text, re.I)), 'git could not update')

    def release_check(self, warn, after, for_run=False):
        """A copy from a zip: says whether there is a newer version, and installs it, or opens its page."""
        from . import askwin as messagebox
        self.open_busy('Looking for a newer version on GitHub...')
        got = {}
        have = read_version()

        def ask():
            got['new'] = newest_release()
            if got['new'] and version_number(got['new']) > version_number(have):
                got['text'] = news.fetch(got['new'])
        th = threading.Thread(target=ask, daemon=True)
        th.start()
        while th.is_alive():
            self.root.update()
            time.sleep(0.04)
        self.close_busy()
        new = got.get('new')
        if not new:
            return warn(f'{SU.rest_text(release_rest) if release_rest else "GitHub did not answer"}. You have {have}; every version is on {RELEASES_URL}')
        if version_number(new) <= version_number(have):
            self.status.configure(text='Up to date.')
            messagebox.showinfo('Check for updates', f'You already have the newest version ({have}).', parent=self.root)
            return True
        page = f'{RELEASES_URL}/tag/roms-v{new}'
        # (from git: it isn't installed here, or won't work in this folder)
        ans = self.offer_update(f'Version {new} is out; you have {have}.', news.sections(got.get('text', ''), have, new), for_run, page=True, install=not SU.from_git())
        if ans == 'page':
            webbrowser.open(page)
            return True
        if ans != 'yes':
            return ans == 'no'
        if self.runner and self.runner.running or self.host_on() or self.connection or self.links:
            self.message('Not while a run is going, or while you host or are connected. Stop that first, then check for updates again.', 'Check for updates')
            return False
        return self.self_update(have, new, page)

    def offer_update(self, head, notes, for_run, page=False, install=True):
        """What's new, and whether to install it: 'yes', 'page' (the download page), 'no' (the run carries on without it), or None: neither."""
        self.close_busy()
        buttons = [('Update now', 'yes')] * install + [('Download page', 'page')] * page + [('Run without updating', 'no') if for_run else ('Not now', None)]
        stay = 'Your settings, paired devices and collection stay as they are.'
        foot = (f'The window closes and opens again{", and then you can press Make it Boffo!" if for_run else ""}. {stay}' if install and page else
                f'{stay} Close and reopen this window afterwards.' if install else f'Unzip the new version over this folder. {stay}')
        ans = news.NewsWindow(self, 'Check for updates', head, notes, buttons, foot).ask()
        if ans in ('no', None):
            self.status.configure(text='Update skipped.' if ans else 'Cancelled.' if for_run else 'Not updated.')
        return ans

    def on_news(self):
        have = read_version()
        news.NewsWindow(self, "What's new", f'You have version {have}.', news.sections(news.own(), upto=have)[:10], [('Close', None)])

    def self_update(self, have, new, page):
        """Installs the new version. False: the window opens again, or it was cancelled or failed."""
        now = {'text': 'Looking up the download...'}

        def step(text):
            if self.cancelled:
                raise SU.Cancelled
            now['text'] = text

        def work():
            try:
                SU.update(have, new, step)
                now['ok'] = True
            except SU.Cancelled:
                now['cancelled'] = True
            except Exception as e:
                now['why'] = str(e) or type(e).__name__
        self.open_busy(now['text'], cancel=True)
        self.busy[0].grab_set()   # (nothing else can be started meanwhile)
        th = threading.Thread(target=work)
        th.start()
        try:
            while th.is_alive():
                self.busy[1].configure(text=now['text'])
                self.root.update()
                time.sleep(0.04)
        except self.tk.TclError:   # the window was closed
            self.cancelled = True
            th.join()
            raise
        self.close_busy()
        if now.get('ok'):
            self.root.after(50, self.reopen)
        elif now.get('cancelled'):
            self.status.configure(text=f'Cancelled. You still have {have}.')
        else:
            self.status.configure(text=f'Update failed. You still have {have}.')
            self.message(f'The update did not work: {now["why"]}.\n\nYou still have {have}. The download page opens now: unzip the new version '
                         'over this folder, and your settings stay.', 'Check for updates')
            webbrowser.open(page)
        return False

    def on_check_updates(self):
        BD.earn('update')   # (for asking yourself; the question before a run doesn't count)
        self.update_check()

    def update_check(self, for_run=False):
        """True to carry on, False if cancelled."""
        from . import askwin as messagebox
        after = '\n\nThe run carries on with the version you have.' if for_run else ''

        def warn(m):
            self.close_busy()
            messagebox.showwarning('Check for updates', f'Could not check for updates: {m}.{after}', parent=self.root)
            return True
        git = shutil.which('git')
        if not git:
            return self.release_check(warn, after, for_run)
        env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never')
        self.open_busy('Checking for updates on GitHub...')
        self.status.configure(text='Checking for updates...')
        try:
            code, top = self.quiet([git, '-C', HERE, 'rev-parse', '--show-toplevel'], 15, env)
            if code:
                return self.release_check(warn, after, for_run)
            root = top.split('\n')[0].strip()
            remote = self.quiet([git, '-C', root, 'config', '--get', 'remote.origin.url'], 15, env)[1].strip()
            if not remote:
                return warn('this copy of the tools has no GitHub remote to pull from')
            while True:
                code, text = self.quiet([git, '-C', root, 'ls-remote', '--heads', 'origin'], 45, env)
                if code == 0:
                    break
                why = self.git_problem(text)
                if why != 'signin':
                    return warn(why)
                self.close_busy()
                skip = 'No = skip the update and run with the version you have' if for_run else 'No = skip for now'
                ans = messagebox.askyesnocancel('Sign in to GitHub', f'You are not signed in to GitHub, or your account has no access to:\n{remote}\n\n'
                                                f'Sign in now?\n\nYes = sign in\n{skip}\nCancel = stop', parent=self.root)
                if ans is None:
                    self.status.configure(text='Cancelled.')
                    return False
                if not ans:
                    self.status.configure(text='Update skipped.')
                    return True
                self.status.configure(text='Waiting for the GitHub sign-in...')
                if C.IS_WINDOWS:
                    cmd = (f'/c echo Signing in to GitHub for {remote} ... & git -C "{root}" ls-remote --heads origin >nul && '
                           '(echo. & echo Signed in. This window closes in a moment. & timeout /t 3 >nul) || (echo. & echo Sign-in failed. & pause)')
                    p = subprocess.Popen('cmd.exe ' + cmd, creationflags=0x00000010)   # a console window the user can type into
                    while p.poll() is None:
                        self.root.update()
                        time.sleep(0.1)
                else:
                    messagebox.showinfo('Sign in to GitHub', f'Sign in from a terminal, then try again:\n\n  git -C "{root}" pull\n\n'
                                        '(git asks for your user name and a token, or uses your credential helper.)', parent=self.root)
                    return True
                self.open_busy('Checking the GitHub sign-in...')
            self.status.configure(text='Getting updates...')
            self.open_busy('Looking at the newest version (git fetch)...')
            old = read_version()
            code, text = self.quiet([git, '-C', root, 'fetch'], 120, env)
            if code == 0:
                code, text = self.quiet([git, '-C', root, 'rev-list', '--count', 'HEAD..@{u}'], 15, env)
            if code == 0 and text.strip() == '0':
                self.close_busy()
                messagebox.showinfo('Check for updates', f'You already have the newest version ({old}).', parent=self.root)
                self.status.configure(text='Up to date.')
                return True
            if code == 0:
                there = lambda name: self.quiet([git, '-C', C.TOOLS_DIR, 'show', '@{u}:./' + name], 15, env, 'utf-8')
                (bad, new), (none, log) = there('VERSION'), there('CHANGELOG.md')
                new = old if bad else new.strip()
                notes = [] if none else news.sections(log, old)
                if not notes:   # (changes made since that version)
                    subjects = self.quiet([git, '-C', root, 'log', '-30', '--no-merges', '--format=- %s', 'HEAD..@{u}'], 15, env, 'utf-8')[1]
                    notes = [('Changes', subjects.split('\n'))]
                ans = self.offer_update(f'Version {new} is out; you have {old}.' if new != old else f'There are changes since {old}, not in a release yet.', notes, for_run)
                if ans != 'yes':
                    return ans == 'no'
                self.open_busy('Updating...')
                code, text = self.quiet([git, '-C', root, 'merge', '--ff-only', '@{u}'], 120, env)
            self.close_busy()
            if code == 0:
                messagebox.showinfo('Check for updates', (f'Updated from {old} to {new}.' if new != old else f'Updated (still {new}).') +
                                    '\n\nClose and reopen this window to use the new version of the window itself.', parent=self.root)
                self.status.configure(text='Updated: close and reopen this window.')
            else:
                first = '\n'.join([l for l in text.split('\n') if l.strip()][:2])
                warn(f'{self.git_problem(text)}\n\ngit said: {first}')
                self.status.configure(text='Update failed; see the message.')
            return True
        finally:
            self.close_busy()

    # ------------------------------------------------------------------ buttons
    def _browse(self, var, title):
        f = self.pick_folder(title, var.get())
        if f:
            var.set(os.path.normpath(f))

    def on_export(self, plan):
        """Preview export, Export now: only the copy to the device, without a run."""
        if plan or self.get('ExportWindow', True):
            self.open_send()
            return
        if self.exact.get():
            self.on_exact()
            return
        a = self.export_command(plan)
        if a:
            self.start(a + (['--plan', '--exact'] if plan and self.exact.get() else ['--plan'] if plan else ['--no-exact']), 'Preview export' if plan else 'Export', self.dest_env)

    def open_send(self, before=None):
        """The window before an export. before: one that was open, whose choices are kept."""
        from . import export_roms as E
        from . import sendwin as W
        if not self.look_at_device('Export', every=True):
            return None
        with open(E.GAMES_ABOUT, encoding='utf-8') as f:
            about = json.load(f)
        groups = {s: DEVICE_NAMES.get(s, [s]) for s in DEVICE_LIST}
        on = self.dev_choice['Systems'] or [x for s in self.selected_systems() for x in EXPORT_NAMES.get(s, [s])]
        c = W.Choice(C.read_csv(E.GAMES_LIST), groups, on)
        if not c.systems:
            self.message('Your collection has no games this kind of device can take.', 'Export')
            return None
        if before:
            keys = {r['Key'] for r in c.rows}
            c.on, c.ticks = before.on, (before.ticks & keys) | (c.ticks - {r['Key'] for r in before.rows})
        picks = {}
        for name, n in E.picked_but_off(self.target.get().strip(), self.device_profile(), c.was_on):
            g = next((g for g in groups if name in groups[g]), name)
            picks[g] = picks.get(g, 0) + n
        self.send_window = W.SendWindow(self, c, about, DEVICE_LIST, picks)
        return self.send_window

    def look_again_send(self, window):
        """The same window once more, as something has changed that it goes by."""
        c, keep = window.c, window.keep.get()
        window.close()
        new = self.open_send(c)
        if new:
            new.keep.set(keep)

    def get_chdman(self):
        """Fetches chdman; True when it is there."""
        from . import chdman
        self.sync_env()
        self.open_busy('Getting chdman...', cancel=True)
        try:
            code, out = self.quiet(romtools_cmd() + ['get-chdman'], env=tool_env(), encoding='utf-8', timeout=1800, step=lambda t: None)
        finally:
            self.close_busy()
        if code:
            self.message('\n'.join([x for x in out.splitlines() if x.strip() and not x.startswith(('Log: ', 'The full log', 'Downloading'))][-3:]) or 'chdman could not be fetched.', 'Get chdman', 'error')
        return code == 0 and bool(chdman.find())

    def keep_send(self, c):
        """What was ticked in the window before an export, kept for this device: its systems (Device rules...) and games (Pick games...)."""
        from . import export_roms as E
        from . import picklists as P
        if c.on != c.was_on:
            self.turn_on_systems([s['Name'] for s in E.LAYOUT if s['Name'] in c.on])
        P.save_device_choices(self.target.get().strip(), self.device_profile(), [(r['Folder'], r['File'], r['Key'] in c.ticks, bool(r['Rule'])) for r in c.changed()])

    def send_now(self, c, plan):
        """The export of what the window before it showed."""
        from . import export_roms as E
        from . import sendwin as W
        a = self.export_command(False)
        if not a:
            return
        sent = ['--send-list', E.SEND_LIST]
        names = ','.join(s['Name'] for s in E.LAYOUT if s['Name'] in c.on)
        if plan or not self.exact.get():
            self.start(W.with_systems(a, names) + sent + (['--plan'] if plan else []) + ['--no-exact'], 'Preview export' if plan else 'Export', self.dest_env)
            return
        # an exact copy: what goes off the device is asked by its own rules, never for what was only unticked for now, nor for what is sent now
        mine = {s['Source'] for s in E.LAYOUT if s['Name'] in c.was_on}
        rows = [r for r in C.read_csv(E.GAMES_LIST) if r['System'] in mine and (not r['Name'] or r['Name'] in c.was_on and f"{r['System']}/{r['File']}".lower() not in c.ticks)]
        C.write_csv(E.GAMES_LIST, rows, E.LIST_COLUMNS)
        self.exact_args = W.with_systems(a, ','.join(s['Name'] for s in E.LAYOUT if s['Name'] in c.on | c.was_on)) + sent
        self.ask_exact()

    def on_exact(self):
        """Export now to an exact copy: first the games on the device that no longer go there, if any."""
        if self.runner and self.runner.running:
            self.message('Something is running; wait for it to finish.', 'Export')
            return
        self.exact_args = self.export_command(False)   # (settled now: a Generic card is asked about once)
        if not self.exact_args or not self.look_at_device('Export'):
            return
        self.ask_exact()

    def ask_exact(self):
        """Offers to remove what the device no longer gets, then copies."""
        from . import export_roms as E
        if any(r['There'] and not r['Ticked'] and E.left_there(r) for r in C.read_csv(E.GAMES_LIST)):
            from .listwin import ListWindow
            self.list_window = ListWindow(self, 'remove', copy=True)
        else:
            self.remove_and_copy([], True)

    def on_strays(self):
        """Find strays...: looks through the collection, and shows what may not belong there."""
        from .listwin import ListWindow
        title = 'Find strays'
        if self.busy:
            self.message('Something is running; wait for it to finish.', title)
            return
        if not os.path.isdir(self.target.get().strip()):
            self.message('No collection there yet: press Make it Boffo! first.', title)
            return
        self.sync_env()
        self.open_busy('Looking through your collection...', cancel=True)
        try:
            code, text = self.quiet(romtools_cmd() + ['strays', '--steps'] + (['--drop-homebrew'] if self.other_vars['DropHomebrew'].get() else []), env=dict(tool_env(), PYTHONIOENCODING='utf-8'),
                                    encoding='utf-8', timeout=7200, step=lambda t: self.busy and self.busy[1].configure(text=f'Looking through {t}...'))
        finally:
            self.close_busy()
        if code is None:
            return
        if code:
            self.message(f'That did not work:\n\n{text.strip()[-600:]}', title, 'error')
            return
        self.list_window = ListWindow(self, 'strays')

    def move_strays(self, files):
        path = C.user_file('strays to move.json')
        C.mkdir(os.path.dirname(path))
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(files, f, ensure_ascii=False)
        self.start(['strays', '--move', path] + (['--drop-homebrew'] if self.other_vars['DropHomebrew'].get() else []), 'Moving strays')

    def on_remove_games(self, look=False):
        """Remove games... of On this device...: takes games off it, without copying."""
        from .listwin import ListWindow
        if look and not self.look_at_device('On this device'):
            return
        self.exact_args = self.export_command(True)
        if self.exact_args:
            self.list_window = ListWindow(self, 'remove')

    def remove_and_copy(self, rows, copy):
        """Removes these games (rows of the games list) from the device, then copies what it doesn't have yet (copy)."""
        a = self.exact_args + ['--no-exact']
        if rows:
            path = C.user_file('device remove.json')
            C.mkdir(os.path.dirname(path))
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(rows, f, ensure_ascii=False)
            a += ['--remove-list', path]
        self.start(a + ([] if copy else ['--no-copy']), 'Export' if copy else 'Remove games', self.dest_env)

    def on_device_list(self):
        """On this device...: looks at the device, and shows its games and those it doesn't get."""
        from .listwin import ListWindow
        if self.look_at_device('On this device'):
            self.list_window = ListWindow(self, 'device', note='' if self.device_profile() else
                                          'No saved device is picked, so your ticks count for every device without picks of its own.')

    def look_at_device(self, title, every=False):
        """Writes the list of what is on the device and what it doesn't get (export --games-list); True when it is there.
        every: of all systems, also those the device doesn't get."""
        if self.busy:
            self.message('Something is running; wait for it to finish.', title)
            return False
        a = self.export_command(True)
        if not a:
            return False
        if every:
            from .sendwin import with_systems
            a = with_systems(a, 'all')
        self.sync_env()
        self.open_busy('Looking at your collection and the device...', cancel=True)
        try:
            code, text = self.quiet(romtools_cmd() + a + ['--games-list'], env=dict(tool_env(), PYTHONIOENCODING='utf-8', **(self.dest_env or {})), encoding='utf-8', timeout=3600,
                                    step=lambda t: self.busy and self.busy[1].configure(text=f'Looking at {t}...'))
        finally:
            self.close_busy()
        if code is None:   # cancelled
            return False
        if code or '  List: ' not in text:
            lines = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith(('Log: ', 'The full log', 'Collection: ', 'Target:', 'Device '))]
            self.message('\n'.join(lines[-6:]) or 'The device could not be read.', title, 'error')
            return False
        return True

    def export_command(self, plan):
        """The export the Devices tab stands for, as a command; None (having said why) when something is missing."""
        t = self.target.get().strip()
        if not os.path.isdir(t):
            self.message('There is no collection to copy yet: its folder (Collection tab) is not there.', 'Export')
            return None
        systems = self.selected_systems()
        if not systems:
            self.message('Tick at least one system (Collection tab).', 'Export')
            return None
        try:
            a = self.export_args(plan)
        except ValueError as e:
            if str(e):
                self.message(str(e), 'Export')
            return None
        if 'regions' in self.dev_choice['LeaveOut'] and self.region_order():
            a += ['--region-order', ','.join(self.region_order())]
        a = [{'--export-to': '--destination', '--no-device-art': '--no-art', '--device-themes': '--themes', '--device-manuals': '--manuals', '--device-leave-out': '--leave-out', '--device-top': '--top'}.get(x, x) for x in a]
        if not self.step_art.get() and '--no-art' not in a:
            a.append('--no-art')
        if len(systems) < len(SYSTEM_LIST) and not self.dev_choice['Systems']:   # (the device's own systems, whatever is ticked for runs)
            a += ['--only', ','.join(x for s in systems for x in EXPORT_NAMES.get(s, [s]))]
        return ['export', '--source', t] + a

    def on_open_export(self):
        t = self.export_to.get().strip()
        if t.lower().startswith('server:'):
            self.message('This device is on your network: there is no folder on this computer to open.', 'Open folder')
        elif t and os.path.isdir(t):
            show_folder(self, t)
        else:
            self.message('That folder is not there. Is the card or drive plugged in?' if t else 'Choose the card or folder first.', 'Open folder')

    def fill_sources(self):
        """The folders to scan, then those in the sources file."""
        sel = self.lst_src.curselection()
        self.src_rows = [('', s) for s in self.sources] + C.source_list()
        self.lst_src.delete(0, 'end')
        for system, w in self.src_rows:
            there = w.startswith('\\\\') or os.path.exists(w)   # (a network folder can take long to answer)
            self.lst_src.insert('end', (f'{system}: {w}' if system else w) + ('' if there else '   (not there now)'))
            self.lst_src.itemconfigure('end', foreground=THEME['Danger'] if not there else THEME['Muted'] if system else THEME['Text'])
        if sel and sel[0] < len(self.src_rows):
            self.lst_src.selection_set(sel[0])

    def on_sources_file(self):
        if not os.path.exists(C.SOURCES_FILE):
            C.write_source_list([])
        open_path(C.SOURCES_FILE)

    def on_add_source(self):
        f = self.pick_folder('A folder of games to scan (any systems, any layout)')
        if f and os.path.normpath(f) not in self.sources:
            self.sources.append(os.path.normpath(f))
            self.fill_sources()

    def on_remove_source(self):
        from . import askwin as messagebox
        sel = self.lst_src.curselection()
        if not sel:
            return
        if sel[0] < len(self.sources):
            del self.sources[sel[0]]
            self.fill_sources()
        elif messagebox.askyesno('Remove', 'That folder is in your list file (Edit list...). Open the file to take it out?', parent=self.root):
            self.on_sources_file()

    def on_reconnect(self):
        if self.busy:
            return
        sel = self.lst_src.curselection()
        f = self.src_rows[sel[0]][1] if sel else self.sources[0] if len(self.sources) == 1 else ''
        f = re.split(r'[\\/]_rom-workspace(?:[\\/]|$)', f)[0]   # (a line of the sources file points inside it)
        f = f or self.pick_folder('The folder you sorted before (the one holding _rom-workspace)')
        if not f:
            return
        f = os.path.normpath(f)
        if not os.path.isdir(os.path.join(f, '_rom-workspace')):
            self.message(f'{f} has no _rom-workspace folder, so there is nothing to reconnect.\n'
                         'Add it to Folders to build from and press Make it Boffo! to sort it.', 'Reconnect')
            return
        self.start(['sort-sources', '--path', f, '--reconnect'], 'Reconnect')

    def on_keep_file(self):
        if os.path.exists(C.O.keep_title_file):
            open_path(C.O.keep_title_file)
        else:
            self.message("There is no always-keep list yet. The first run makes it.", 'Always-keep list')

    def on_export_browse(self):
        from . import deck
        if C.IS_WINDOWS and self.device.get() in deck.KINDS:
            from . import askwin as messagebox
            said = messagebox.ask_which('A card of a Steam Deck', "Windows can't read a card that was formatted on the Deck. It may even offer to format it: don't, that erases it.\n\n"
                                        'Leave the card in the Deck and copy over Wi-Fi: the Deck then puts the games on it.', 'Over Wi-Fi...', 'Browse anyway', parent=self.root)
            if said is None:
                return
            if said == 'Over Wi-Fi...':
                self.on_export_server()
                return
        f = self.pick_folder('The SD card or drive to copy to', self.export_to.get())
        if f:
            self.export_to.set(os.path.normpath(f))

    def on_open_target(self):
        self.open_folder(self.target.get().strip(), 'Choose where your collection goes first (Browse... on the Collection tab).', 'Open collection')

    def open_folder(self, t, none, title='Open folder'):
        """Shows a folder, or says why it can't."""
        if t and os.path.isdir(t):
            show_folder(self, t)
        else:
            self.message(f'This folder is not there now:\n{t}\n\nIs its drive plugged in?' + (' A new collection gets its folder when it is built.' if title == 'Open collection' else '') if t else none, title)

    def on_add_acquired_folder(self):
        """Adds a folder to the acquired folders (they are separated by ;)."""
        have = C.split_paths(self.acq.get())
        f = self.pick_folder('A folder where you put games you got', have[0] if have else '')
        if f and os.path.normcase(os.path.normpath(f)) not in [os.path.normcase(p) for p in have]:
            self.acq.set('; '.join(have + [os.path.normpath(f)]))

    def on_open_acquired(self):
        paths = C.split_paths(self.acq.get())
        try:
            if paths:
                os.makedirs(paths[0], exist_ok=True)   # the first one is made if missing; the others must exist
        except OSError:
            pass   # (its drive is away)
        there = [f for f in paths if os.path.isdir(f)]
        if there:   # (the others are in the list on its left)
            show_folder(self, there[0])
        else:
            self.open_folder('; '.join(paths), 'Choose the folder where you put games you got first (Add folder...).')

    def on_open_list(self):
        from . import pickwin as filedialog
        t = self.target.get().strip()
        f = filedialog.askopenfilename(title='Open a missing-games list', initialdir=t if t and os.path.isdir(t) else None, parent=self.root,
                                       filetypes=[('Missing-games lists', '_missing games.csv'), ('All CSV files', '*.csv')])
        if f:
            open_path(f)

    def open_list(self, mode, system=''):
        from .listwin import ListWindow
        self.list_window = ListWindow(self, mode, system=system)
        if hasattr(self.list_window, 'w'):
            self.root.wait_window(self.list_window.w)
            self.update_missing_progress()

    def on_from_device(self):
        """Add games from this device...: its card read like an acquired folder; what the collection doesn't have is added."""
        try:
            card = self.export_to.get().strip()
            if not card:
                raise ValueError('Put the card in this computer and choose it at Card or folder, or press Over Wi-Fi... and choose the device.')
            env = self.export_env()
            if env is None:
                return
            if not env and not os.path.isdir(card):
                raise ValueError(f'{card} is not there. Is the card in?')
            systems = self.selected_systems()
            where = ['--from-device', card, '--device', self.device.get()]
            args = self.run_args(ask=False)
            if '--acquired-path' in args:
                i = args.index('--acquired-path')
                del args[i:i + 2]
            args = [x for x in args if x != '--search-all-sources']
            yes = self.acquired_ask(systems, where, env)
            if yes:
                if yes is not True:
                    args, systems = self.for_systems(args, yes), yes
                self.start(args + where + ['--no-update-check', '--no-push'], 'Add games from the device', env)
                self.after_run = lambda code: self.offer_push(code, systems)
        except ValueError as e:
            self.message(str(e), 'Add games from this device')

    def acquired_ask(self, systems, where=(), extra=None, then=()):
        """Shows what is in the acquired folders (or on a device's card), by system, and asks before adding it.
        False: no. True: yes. A list of systems: yes, for these only, this time."""
        from . import askwin as messagebox
        self.sync_env()
        import tempfile
        fd, details = tempfile.mkstemp('.json', 'romtools-got-')
        os.close(fd)
        self.open_busy('Looking at the device over Wi-Fi...' if extra else 'Looking at the card...' if where else 'Looking in the folders with games you got...')
        try:
            code, out = self.quiet(romtools_cmd() + ['find-missing', '--list-acquired', '--details', details, '--only', ','.join(systems)] + list(where), 600,
                                   env=dict(tool_env(), ROM_ACQUIRED=self.acq.get().strip(), ROM_TARGET=self.target.get().strip(), **(extra or {})))
            try:
                with open(details, encoding='utf-8', errors='surrogatepass') as f:
                    games = json.load(f)
            except (OSError, ValueError):   # (a device over Wi-Fi: only its names are known yet)
                games = {}
        finally:
            self.close_busy()
            try:
                os.remove(details)
            except OSError:
                pass
        lines = out.splitlines()
        at = next((i for i, l in enumerate(lines) if l.startswith('In ') and l.endswith(':')), None)
        if code or at is None:
            raise ValueError(f"Could not look {'at the device' if where else 'in the folders with games you got'}:\n\n{out[-1500:]}")
        found = [l.strip() for l in lines[at + 1:] if l.startswith('  ')]
        if extra and found and found[0].startswith('Nothing new'):
            self.message(found[0], 'Add games from this device')
            return False
        if extra:
            found += ['', 'These are fetched first, then checked: games you turn out to have already are not added again.']
        from . import addask
        title, question = 'Add games from this device' if where else 'Add games I got', 'Add the games your collection is missing, by your rules, and update the missing lists?'
        rows, rest = addask.parts(found)
        if rows and not addask.plain():
            answer = addask.ask(self, title, lines[at], rows, rest, question, then, games)
            if not isinstance(answer, set):
                return answer
            off = {x[0] for x in C.ACQUIRED_NAMES if x[1] in answer}
            return [s for s in systems if s not in off]
        return messagebox.askyesno(title, '\n'.join([lines[at], ''] + found + ['', question] + ([''] + list(then) if then else [])))

    @staticmethod
    def for_systems(args, systems):
        """A run's options, for these systems only. (Only for this run: the ticks on the Collection tab stay as they are.)"""
        args = list(args)
        if '--only' in args:
            i = args.index('--only')
            del args[i:i + 2]
        return args[:1] + ['--only', ','.join(systems)] + args[1:]

    def on_add_acquired(self):
        try:
            if not self.acq.get().strip():
                raise ValueError('Choose the folder with games you got first (Add games tab).')
            systems = self.selected_systems()
            args, then, archive = self.run_args(ask=False), [], ''
            if self.then_archive.get():
                archive = self.cold_offer()
                then = ['--then-archive', archive] + (['--delete-originals'] if self.then_delete.get() else [])
            yes = self.acquired_ask(systems, then=['Then those that are in your collection are archived, one archive for each system' + (', and the originals deleted once every file has been read back.' if self.then_delete.get()
                                                                                                                                 else '. The originals stay.') + ' They go in:', archive] if archive else [])
            if not yes:
                return
            if yes is not True:
                args = self.for_systems(args, yes)
            env = self.which_acquired()
            if env is None:
                return
            if env and '--acquired-path' in args:   # (that one would be remembered)
                i = args.index('--acquired-path')
                del args[i:i + 2]
            self.start(args + ['--add-acquired', '--no-update-check', '--no-push'] + (['--full-scan'] if self.full_scan.get() else []) + then, 'Add games I got', env)
            self.full_scan.set(False)
            self.after_run = lambda code: (self.cold_done(archive, code) if archive else None, self.offer_push(code, systems), None if archive else self.offer_cold(code))
        except ValueError as e:
            self.message(str(e), 'Add games I got')

    def which_acquired(self):
        """Another folder than last time: is it only for this run, or from now on? {}: from now on. {'ROM_ACQUIRED': ...}: only this time, and the
        box has the usual folder again. None: don't run."""
        from . import askwin
        now, usual = self.acq.get().strip(), self.acq_usual
        a, b = ({os.path.normcase(os.path.normpath(p)) for p in C.split_paths(x)} for x in (now, usual))
        self.acq_once = ''
        if b and not b <= a:   # (one more folder beside the usual ones is meant to stay)
            keep = askwin.ask_which('Add games I got', f'This is another folder than the one you usually use for games you got.\n\nThis time:\n{now}\n\nUsually:\n{usual}\n\n'
                                    'Use it only this time, or from now on?', 'Only this time', 'From now on', parent=self.root)
            if keep is None:
                return None
            if keep == 'Only this time':
                self.acq_once = now
                self.acq.set(usual)
                return {'ROM_ACQUIRED': now}
        self.acq_usual = now
        return {}

    def acq_now(self):
        """The folder(s) with games you got; right after a run with another one only for once: that one."""
        return self.acq_once or self.acq.get().strip()

    # ------------------------------------------------------------------ cold storage
    def cold_offer(self):
        """Where the next games go: this month's folder in the cold storage, with an archive for each system."""
        from . import cold_storage as CS
        first = (C.split_paths(self.acq_now()) or [os.path.join(os.path.expanduser('~'), 'Downloads', 'x')])[0]
        return CS.suggest(self.cold.get('Archive') or '', os.path.dirname(first.rstrip('\\/')) or first, folder=self.cold.get('Folder') or '')

    def cold_folder(self):
        """Choose the folder: where the years and months go from now on."""
        from . import cold_storage as CS
        now = self.cold.get('Folder') or ''
        d = self.pick_folder('Your cold storage folder (it gets a folder for each year)', now)
        if not d:
            return
        self.cold_home.set(os.path.normpath(d))
        self.tidy_cold_home()
        self.save_settings()
        self.message(f'From now on your cold storage is in\n{self.cold["Folder"]}\n\nThe next games go in\n{self.cold_offer()}', 'Cold storage')

    def tidy_cold_home(self):
        """One for a year was picked: the folder it is in is meant."""
        from . import cold_storage as CS
        d = self.cold_home.get().strip()
        if d and CS.YEAR.match(os.path.basename(d.rstrip('\\/'))):
            self.cold_home.set(os.path.dirname(d.rstrip('\\/')))

    @staticmethod
    def tip(widget, text):
        Tooltip(widget, text)

    def on_vouch(self):
        if getattr(self, 'vouch_win', None) and self.vouch_win.w.winfo_exists():
            self.vouch_win.w.lift()
        else:
            self.vouch_win = vouchwin.Vouch(self)

    def on_folders(self):
        from . import foldwin
        if self.folders_win and self.folders_win.w.winfo_exists():
            self.folders_win.w.lift()
        else:
            self.folders_win = foldwin.Folders(self)

    def offer_cold(self, code):
        """After adding acquired games: Archive to cold storage?, unless that was turned off or there is nothing to archive."""
        if code or self.cold.get('Ask') is False or self.runner.running:
            return
        self.on_cold(after=True)

    def on_cold_menu(self):
        from . import boffowin, makewin, tidywin
        m = self.tk.Menu(self.root, tearoff=0, font=self.font, bg=THEME['Input'], fg=THEME['Text'],
                         activebackground=THEME['Border'], activeforeground=THEME['Text'])
        m.add_command(label='Pack games I got...', command=self.on_cold)
        m.add_command(label='Tidy up an archive...', command=lambda: tidywin.show(self))
        m.add_command(label='Make an archive Boffo...', command=lambda: makewin.show(self))
        m.add_command(label='Wrap up a year...', command=lambda: tidywin.wrap(self))
        m.add_command(label='Get games out of a .boffo...', command=lambda: boffowin.show(self))
        m.add_separator()
        m.add_command(label='Choose the folder...', command=self.cold_folder)
        m.add_command(label='Good habits...', command=lambda: tidywin.habits(self, self.root))
        b = self.btn_cold
        m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def on_cold(self, after=False):
        """Looks at what could go in, then shows the window."""
        try:
            if not after:
                self.acq_once = ''
            if not self.acq_now():
                raise ValueError('Choose the folder with games you got first (Add games tab).')
            self.save_settings()
            self.sync_env()
            self.open_busy('Looking at the games you got...')
            try:
                code, out = self.quiet(romtools_cmd() + ['cold-storage', '--plan'], 600,
                                       env=dict(tool_env(), ROM_ACQUIRED=self.acq_now(), ROM_TARGET=self.target.get().strip()))
            finally:
                self.close_busy()
            lines = out.splitlines()
            at = next((i for i, l in enumerate(lines) if re.match(r'^In .*: [\d,]+ files?, ', l)), None)
            if code or at is None:
                raise ValueError(f'Could not look at the games you got:\n\n{out[-1200:]}')
            m = re.match(r'^\s*([\d,]+) are for games in your collection', lines[at + 1])
            ready, every = int(m.group(1).replace(',', '')) if m else 0, int(re.search(r': ([\d,]+) files?, ', lines[at]).group(1).replace(',', ''))
            every -= sum(int(x.group(1).replace(',', '')) for x in (re.match(r"^\s*([\d,]+) (?:isn't a game|aren't games) \(in", l) for l in lines[at:]) if x)   # (never packed)
            if after and not ready:
                return
            if not every:
                raise ValueError('There is nothing in the folder with games you got.')
            self.cold_box([l for l in lines[at:] if not l.startswith('Badge earned')], ready, every, after)
        except ValueError as e:
            self.message(str(e), 'Cold storage')

    def cold_note(self, parent):
        """Zip, 7z or .boffo: what differs, with our own measurements."""
        from . import cold_storage as CS
        self.cold['NoteRead'] = True
        self.save_settings()
        self.text_note(parent, 'Zip, 7z or .boffo?', CS.NOTE, 620)

    def text_note(self, parent, title, text, high=560):
        """A window with a text to read: lines that start with # are headings."""
        tk = self.tk
        w = tk.Toplevel(parent, bg=THEME['Surface'])
        w.title(title)
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'640x{high}+{parent.winfo_rootx() + 20}+{max(0, parent.winfo_rooty() - 40)}')
        txt = tk.Text(w, font=self.font, bg=THEME['Input'], fg=THEME['Text'], relief='flat', wrap='word', padx=12, pady=8, highlightthickness=1,
                      highlightbackground=THEME['Border'], tabs=(230, 330, 430, 530))
        txt.place(x=12, y=12, width=616, height=high - 64)
        txt.tag_configure('head', font=self.head, foreground=THEME['Gold'])
        for line in text.strip().split('\n'):
            txt.insert('end', line.lstrip('#').strip() + '\n', 'head' if line.startswith('#') else '')
        txt.configure(state='disabled')
        self.button(w, 'Close', 538, high - 42, 90, 30, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        parent.wait_window(w)
        if parent is not self.root and parent.winfo_exists():
            parent.grab_set()

    def cold_list(self, parent):
        """The acquired files whose games aren't in the collection, and why, as this look found them."""
        from . import cold_storage as CS
        tk, ttk = self.tk, self.ttk
        try:
            rows = C.read_csv(CS.not_in_file())
        except OSError as e:
            return self.message(f'The list could not be read: {e}', 'Cold storage')
        w = tk.Toplevel(parent, bg=THEME['Surface'])
        w.title('Not in your collection')
        winfit.soon(w)
        w.transient(parent)
        w.geometry(f'760x440+{max(0, parent.winfo_rootx() - 80)}+{parent.winfo_rooty() + 30}')
        w.minsize(480, 240)
        tk.Label(w, text=f"{len(rows):,} acquired {'file' if len(rows) == 1 else 'files'} whose games aren't in your collection. They stay in the folder unless you tick the box; what isn't a game always stays.",
                 font=self.font, fg=THEME['Text'], bg=THEME['Surface'], anchor='w').pack(fill='x', padx=12, pady=(10, 6))
        foot = tk.Frame(w, bg=THEME['Surface'])
        foot.pack(side='bottom', fill='x', padx=12, pady=(6, 10))
        b = self.button(foot, 'Close', 0, 0, 90, 30, command=w.destroy)
        b.place_forget()
        b.pack(side='right', ipadx=20, ipady=2)
        mid = tk.Frame(w, bg=THEME['Surface'])
        mid.pack(fill='both', expand=True, padx=12)
        style = ttk.Style(w)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Cold.Treeview', background=THEME['Input'], fieldbackground=THEME['Input'], foreground=THEME['Text'], rowheight=22, font=self.font,
                        bordercolor=THEME['Border'], borderwidth=0)
        style.map('Cold.Treeview', background=[('selected', THEME['Border'])], foreground=[('selected', THEME['Text'])])
        style.configure('Cold.Treeview.Heading', background=THEME['Surface'], foreground=THEME['Gold'], font=self.head, relief='flat', bordercolor=THEME['Border'])
        style.map('Cold.Treeview.Heading', background=[('active', THEME['Border'])])
        tree = ttk.Treeview(mid, columns=('file', 'why', 'where'), show='headings', style='Cold.Treeview', selectmode='browse')
        for c, t, wide in (('file', 'File', 300), ('why', 'Why', 230), ('where', 'Folder', 190)):
            tree.heading(c, text=t, anchor='w')
            tree.column(c, width=wide, minwidth=80, anchor='w')
        bar = ttk.Scrollbar(mid, orient='vertical', command=tree.yview)
        from .gridlines import Grid
        tree.grid_lines = Grid(self, tree, bar.set)
        bar.pack(side='right', fill='y')
        tree.pack(side='left', fill='both', expand=True)
        for r in sorted(rows, key=lambda r: (r['Why'].lower(), os.path.basename(r['File']).lower())):
            tree.insert('', 'end', values=(os.path.basename(r['File']), r['Why'], os.path.dirname(r['File'])))
        w.bind('<Escape>', lambda e: w.destroy())
        w.grab_set()
        tree.focus_set()
        parent.wait_window(w)
        if parent.winfo_exists():
            parent.grab_set()

    def cold_box(self, lines, ready, every, after=False):
        """The cold storage window: what goes in, zip, 7z or .boffo, which file, and whether the originals go."""
        from . import pickwin as filedialog
        from . import askwin as messagebox
        from . import cold_storage as CS
        tk = self.tk
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title('Archive to cold storage?' if after else 'Archive to cold storage')
        winfit.soon(w)
        w.transient(self.root)
        w.geometry(f'600x520+{self.panel.winfo_rootx() - 13}+{self.panel.winfo_rooty() + 30}')
        self.label(w, 'Packs the games you got, one archive for each system, checks all of it, then deletes the originals.', 12, 10, 576)
        txt = tk.Text(w, font=self.font, bg=THEME['Input'], fg=THEME['Text'], relief='flat', wrap='word', padx=8, pady=6, highlightthickness=1, highlightbackground=THEME['Border'])
        txt.place(x=12, y=34, width=576, height=122)
        txt.insert('1.0', '\n'.join(l.strip() for l in lines))
        txt.configure(state='disabled')
        have7 = bool(C.seven_zip())
        kind = tk.StringVar(value=CS.pick_kind(self.cold.get('Type'), have7))
        self.label(w, 'Archive type', 12, 166, 100, bold=True)
        radios = []
        for x, v, t in ((112, 'zip', 'Zip: quick to add to'), (246, '7z', '7z: smaller'), (330, 'boffo', 'Make it Boffo? (.boffo)')) if have7 else (
                (112, 'zip', 'Zip: quick to add to'), (252, '7z', '7z and .boffo: need 7-Zip installed')):
            r = tk.Radiobutton(w, text=t, value=v, variable=kind, font=self.font, anchor='w', fg=THEME['Text'], bg=THEME['Surface'], activebackground=THEME['Surface'],
                               activeforeground=THEME['Text'], selectcolor=THEME['Input'], bd=0, highlightthickness=0, state='normal' if v == 'zip' or have7 else 'disabled')
            r.place(x=x, y=166, height=22)
            radios.append(r)
            Tooltip(r, {'zip': 'Opens anywhere, and is quick to add games to later.',
                        '7z': 'Smaller than a zip. Adding to it later writes the whole archive anew.' if have7 else 'Both need 7-Zip on this computer (7-zip.org).',
                        'boffo': 'The smallest there is here, for disc games: about 18% smaller for Dreamcast in our test.\n'
                                 'It leaves out what can be worked out again, and puts it back when you get a game out: every file comes back just as it was.\n'
                                 'It takes longer to pack. For cartridge games it is the same as 7z. "Which one?..." tells more.'}[v])
        self.button(w, 'Which one?...', 478, 164, 110, 26, command=lambda: self.cold_note(w))
        self.label(w, 'Folder (it gets an archive for each system)', 12, 196, 340, bold=True)
        offer = self.cold_offer()
        path = self.entry(w, offer, 12, 224, 470)
        told = self.label(w, '', 12, 254, 576)
        told.configure(wraplength=572, justify='left', anchor='nw')
        told.place(height=54)

        def browse():
            p = path.get().strip()
            f = filedialog.asksaveasfilename(parent=w, title='A new archive, or one to add to', confirmoverwrite=False, initialdir=os.path.dirname(p) if os.path.isdir(os.path.dirname(p)) else None,
                                             initialfile=os.path.basename(p), defaultextension='.' + kind.get(), filetypes=[('Zip, 7z and .boffo archives', '*.zip *.7z *.boffo')])
            if f:
                path.set(os.path.normpath(f))

        def browse_folder():
            p = path.get().strip()
            d = self.pick_folder('A folder that gets an archive for each system', p if os.path.isdir(p) else os.path.dirname(p))
            if d:
                path.set(os.path.normpath(d))
        self.button(w, 'Browse...', 488, 222, 100, 26, command=browse_folder)
        Tooltip(self.button(w, 'One archive instead...', 408, 194, 180, 24, command=browse),
                'Puts all systems together in one archive: a new one, or one you have.\nAdding games to it later takes longer the bigger it gets.')

        def big():
            """The size of the 7z or .boffo that would be written anew, or 0."""
            p = path.get().strip()
            some = CS.by_system(p).values() if not CS.KINDS.search(p) else [p]   # (of a folder: its biggest)
            return max([os.path.getsize(x) for x in some if x.lower().endswith(('.7z', '.boffo')) and os.path.isfile(x)], default=0)

        def show(*_):
            p = path.get().strip()
            ext = os.path.splitext(p)[1].lower()
            if CS.KINDS.search(p) and ext[1:] != kind.get() and (have7 or ext == '.zip'):
                kind.set(ext[1:])
            if not CS.KINDS.search(p):
                there = CS.by_system(p)
                told.configure(fg=THEME['Text'], text=('Packed disc games are opened first where that makes them smaller. ' if kind.get() == 'boffo' else '') + ('Each system goes in an archive of its own, such as ' + os.path.basename(next(iter(there.values()), f'SNES.{kind.get()}')) + '. ' + (
                    f"There already, and added to: {', '.join(list(there)[:6])}{f' and {len(there) - 6} more' if len(there) > 6 else ''}." if there else 'Adding games later only touches the archives of their systems.')))
            elif big():
                n, name = big(), '.boffo' if ext == '.boffo' else '7z'
                told.configure(fg=THEME['Gold'], text=f'This {name} exists ({CS.size(n)}). Adding writes the whole archive anew: {CS.size(n)} is read and written again, and needs that much '
                               'free space.' + (' A new archive beside it is much quicker.' if n > CS.SLOW_7Z else '') if n > 1e9 else f'This {name} exists: the games are added to it.')
            elif os.path.isfile(p):
                told.configure(fg=THEME['Text'], text=f'This zip exists ({CS.size(os.path.getsize(p))}): the games are added at its end. What is in it is not touched.')
            else:
                told.configure(fg=THEME['Text'], text='A new archive is made.' + (' Packed disc games are opened first where that makes them smaller: in it they are a folder with the same files.' if ext == '.boffo' else ''))

        def switch():
            base, ext = os.path.splitext(path.get().strip())
            if CS.KINDS.search(ext):
                path.set(base + '.' + kind.get())
            show()
            if kind.get() != 'zip' and not self.cold.get('NoteRead'):
                self.cold_note(w)
        for r in radios:
            r.configure(command=switch)
        path.trace_add('write', show)
        show()
        others = self.check(w, f"Also pack the {every - ready:,} {'file whose game isn' if every - ready == 1 else 'files whose games aren'}'t in your collection", 12, 316, False, 464)
        Tooltip(w.winfo_children()[-1], 'Games your rules leave out, files that were not recognised, demos and tools. The box above says why.\n'
                                        'Unticked, they stay in the folder. Ticked, with the originals deleted below, the archive holds your only copy.')
        if every > ready:
            self.button(w, 'Show them...' if every - ready > 1 else 'Show it...', 478, 313, 110, 26, command=lambda: self.cold_list(w))
        else:
            w.winfo_children()[-1].configure(state='disabled')
        once = self.check(w, 'Store identical files once (a list in the archive tells their other names)', 12, 342, self.cold.get('Once', True), 576)
        delete = self.check(w, 'Delete the originals, once every file has been read back from the archive and matches', 12, 368, self.cold.get('Delete', True), 576)
        ask = self.check(w, 'Ask this every time I add games', 12, 394, self.cold.get('Ask', True), 576)
        self.label(w, 'You can stop at any time: nothing is deleted before its archive has been read back.', 12, 430, 576)

        def keep():
            self.cold.update(Type=kind.get(), Once=once.get(), Delete=delete.get(), Ask=ask.get())
            self.save_settings()

        def close():
            keep()
            w.destroy()

        def go():
            p = path.get().strip()
            if not (CS.KINDS.search(p) or CS.PLAIN.match(os.path.basename(p)) and not os.path.isfile(p)) or not os.path.isabs(p):
                messagebox.showerror('Cold storage', 'Choose a folder, or one archive: a .zip, .7z or .boffo file.', parent=w)
                return
            if not ready and not others.get():
                messagebox.showinfo('Cold storage', 'None of these games are in your collection yet. Add them first, or tick the box to archive them anyway.', parent=w)
                return
            if CS.KINDS.search(p) and big() > CS.SLOW_7Z and not messagebox.askyesno('A big archive', f'{os.path.basename(p)} is {CS.size(big())}. Adding to it writes the whole archive anew, which can take hours.\n\n'
                                                       'A new archive beside it is much quicker. Add to this one anyway?', default='no', icon='warning', parent=w):
                return
            self.cold['Archive'] = p   # (also a new one: the next is looked for in its folder)
            keep()
            w.destroy()
            args = ['cold-storage', '--archive', p] + ([] if CS.KINDS.search(p) else ['--type', kind.get()]) + [f for f, v in (('--everything', others), ('--repeats-once', once), ('--delete-originals', delete)) if v.get()]
            self.start(args, 'Cold storage', {'ROM_ACQUIRED': self.acq_now(), 'ROM_TARGET': self.target.get().strip()})
            self.after_run = lambda code: self.cold_done(p, code)
        self.button(w, 'Not now' if after else 'Cancel', 498, 476, 90, 32, command=close)
        self.button(w, 'Archive', 382, 476, 110, 32, 'primary', command=go)
        w.protocol('WM_DELETE_WINDOW', close)
        w.bind('<Escape>', lambda e: close())
        w.grab_set()
        return w

    def cold_done(self, path, code):
        """The run ended: remembers the archive for next time; after a stop, a zip is put back as it was."""
        from . import cold_storage as CS
        if code:
            try:
                CS.recover(path)
            except (OSError, RuntimeError) as e:
                self.message(str(e), 'Cold storage', 'error')
        elif os.path.exists(path):
            self.cold['Archive'] = path
            self.save_settings()

    # ------------------------------------------------------------------ Boffo Will Watcho
    def may_move(self):
        from .coverwall import wants_moves
        return bool(self.settings.get('WallMoves', wants_moves()))

    def place_eyes(self):
        """The pair at the bottom: there while he is on and no run has the bar."""
        if self.watcho.on and not self.busy:
            self.little_eyes.label.place(x=PANEL - 92, y=573, width=50, height=22)
            self.little_eyes.label.lift()
        else:
            self.little_eyes.label.place_forget()

    def on_watcho(self):
        """The eyes: what he did, and looking through what is there already."""
        if self.watcho.trouble:
            return self.watcho.history()
        m = self.watcho.last_menu = self.tk.Menu(self.root, tearoff=0, font=self.font, bg=THEME['Input'], fg=THEME['Text'], activebackground=THEME['Border'], activeforeground=THEME['Text'])
        m.add_command(label='What he did...', command=self.watcho.history)
        m.add_command(label='Look through my Downloads folder now' if len(self.watcho.places()) < 2 else 'Look through his folders now', command=self.watcho.look_now)
        m.add_command(label='Folders he watches...', command=self.on_watch_folders)
        m.add_separator()
        m.away = self.tk.BooleanVar(m, value=self.settings.get('WatchoAway', True))
        m.told, m.asks = self.tk.BooleanVar(m, value=not self.settings.get('WatchoQuiet')), self.tk.BooleanVar(m, value=self.settings.get('CatchPatches', True))
        m.add_checkbutton(label='Show a note when he is done', variable=m.told, selectcolor=THEME['Text'], command=lambda: self.watcho.keep_setting('WatchoQuiet', not m.told.get()))
        m.add_checkbutton(label='When the tools open: tell me what came while they were closed', variable=m.away, selectcolor=THEME['Text'], command=lambda: self.watcho.keep_setting('WatchoAway', m.away.get()))
        m.add_checkbutton(label='When he is off: ask about downloads after I open a page with hacks', variable=m.asks, selectcolor=THEME['Text'], command=lambda: self.watcho.ask_again(m.asks.get()))
        m.tk_popup(*self.root.winfo_pointerxy())

    def on_watch_folders(self):
        from .watchplaces import Places
        return Places(self.watcho)

    # ------------------------------------------------------------------ ROM hacks
    def on_find_hacks(self):
        t = self.target.get().strip()
        if not t or not os.path.isdir(t):
            return self.message('Choose where your collection is first (Collection tab): it shows the hacks made for your games.', 'Find hacks')
        from .findhackwin import FindHacks
        FindHacks(self)

    def on_add_hacks(self, under=None):
        """Patch my games...: a patch or archive, or a folder of them; scanned first (add-hacks --plan), then the hacks window. under: the button it was pressed on."""
        m = self.tk.Menu(self.root, tearoff=0, font=self.font, bg=THEME['Input'], fg=THEME['Text'],
                         activebackground=THEME['Border'], activeforeground=THEME['Text'])
        mine = self.hacks_from.get().strip()
        if mine and os.path.isdir(mine):   # (the one chosen the last time, or in Folders...)
            short = mine if len(mine) <= 44 else '...' + mine[-41:]
            m.add_command(label=f'My patches folder ({short})', command=lambda: self.scan_hacks(True, mine))
        m.add_command(label='A patch or archive...', command=lambda: self.scan_hacks(False))
        m.add_command(label='Another folder of patches...' if mine and os.path.isdir(mine) else 'A folder of patches...', command=lambda: self.scan_hacks(True))
        if not under:
            m.add_separator()
            m.add_command(label='Find hacks for my games...', command=self.on_find_hacks)
        b = under or self.btn_add_hacks
        m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def scan_hacks(self, folder, known=None):
        """known: this folder, without asking."""
        from . import pickwin as filedialog
        last = self.hacks_from.get().strip()
        start = last if last and os.path.isdir(last) else os.path.join(os.path.expanduser('~'), 'Downloads')
        if known:
            p = known
        elif folder:
            p = self.pick_folder('Your folder with patches: ROM hacks (patches, or archives holding them)', start)
        else:
            p = filedialog.askopenfilename(title='A ROM hack: its patch, or the archive it came in', parent=self.root,
                                           initialdir=start if os.path.isdir(start) else None,
                                           filetypes=[('ROM hacks', '*.ips *.bps *.ups *.ebp *.xdelta *.vcdiff *.aps *.ppf *.rup *.bdf *.bsdiff *.zip *.7z *.rar'), ('All files', '*.*')]) or None
        if not p:
            return
        p = os.path.normpath(p)
        if folder or not last:   # (one patch from somewhere else doesn't change which folder is yours)
            self.hacks_from.set(p if folder else os.path.dirname(p))
        self.plan_hacks([p])

    def plan_hacks(self, paths):
        """What these patches, archives and folders fit, and then the table to choose from."""
        plan = os.path.join(C.REPORT_DIR, 'hacks-plan.csv')
        if os.path.exists(plan):
            os.remove(plan)   # (a scan that finds nothing leaves none)

        def done(code):
            from .hackwin import HackWindow
            if os.path.exists(plan):
                HackWindow(self, plan)
            elif code == 0:
                self.message('No patches found there: ROM hacks come as .ips, .bps, .ups, .xdelta, .ppf, .aps, .rup or .bdf files, often inside a .zip or .7z.', 'ROM hacks')
        self.start_hacks([*paths, '--plan', '--plan-file', plan], 'Scan ROM hacks', done)

    def start_hacks(self, args, what, after=None):
        t = self.target.get().strip()
        if not t or C.is_drive_root(t):
            self.message('Choose where your collection is first (Collection tab).', what)
            return
        a = ['add-hacks'] + args + ['--target', t]
        if self.acq.get().strip():
            a += ['--acquired-path', self.acq.get().strip()]
        self.start(a, what)
        self.after_run = after

    def on_plan(self):
        try:
            self.start(self.run_args(plan=True) + ['--no-update-check'], 'Preview')
        except ValueError as e:
            self.message(str(e), 'Preview')

    def on_run(self):
        from . import askwin as messagebox
        try:
            args = self.run_args()
        except ValueError as e:
            if str(e):
                self.message(str(e), 'Run')
            return
        today = time.strftime('%Y-%m-%d')
        if self.ask_updates.get() and self.update_asked != today:
            ask = messagebox.askyesnocancel('Check for updates', 'Look for a newer version of these tools on GitHub first?\n\n'
                                            'You are asked once a day at most; the Settings tab can switch it off.', parent=self.root)
            if ask is None:
                return
            self.update_asked = today
            if ask and not self.update_check(for_run=True):
                return
        systems = self.selected_systems()
        self.start(args + ['--no-update-check', '--no-push'], 'Run', self.dest_env if self.export.get() else None)
        self.refresh.set(False)   # (for one run)
        self.after_run = lambda code: self.offer_push(code, systems)

    def on_stop(self):
        if self.runner:
            self.stopped = True
            self.runner.kill()
            self.set_text(self.log, '[stopped]\n', append=True)

    def finish_rewind(self):
        t = self.target.get().strip()
        if t and not C.is_drive_root(t) and any(p['State'] == 'running' for p in RWW.RW.points(t)):
            Runner(['rewind', '--finish', '--target', t])

    def on_wipe(self):
        from . import askwin as messagebox
        t = self.target.get().strip()
        if not t or not os.path.isdir(t):
            self.message('There is no collection there, so nothing to wipe.', 'Wipe')
            return
        sys_ = self.selected_systems()
        self.sync_env()
        self.wipe_box(t, ['--only', ','.join(sys_)] if len(sys_) < len(SYSTEM_LIST) else [])

    def wipe_box(self, t, only):
        """Shows what a wipe would delete, with or without the scan workspaces, and does it after a yes."""
        tk, cache = self.tk, {}

        def preview():
            on = ws.get()
            if on not in cache:
                self.open_busy(f'Looking at what a wipe of {t} would remove...')
                try:
                    _, text = self.quiet(romtools_cmd() + ['wipe', '--target', t, '--plan'] + only + (['--workspaces'] if on else []), env=tool_env())
                finally:
                    self.close_busy()
                cache[on] = re.sub(r'\r?\nPreview only: nothing was deleted\.|(?m:^(?:Log|Collection): .*\r?\n)', '', text)
            self.set_text(box, cache[on])
            self.enable(go, 'Nothing to wipe' not in cache[on])

        def wipe():
            w.destroy()
            self.start(['wipe', '--target', t, '--force'] + only + (['--workspaces'] if ws.get() else []) + ([] if keep.get() else ['--no-rewind']), 'Wipe')
        w = tk.Toplevel(self.root, bg=THEME['Surface'])
        w.title('Wipe the collection')
        winfit.soon(w)
        w.transient(self.root)
        w.geometry(f'560x424+{self.panel.winfo_rootx() + 7}+{self.panel.winfo_rooty() + 60}')
        tk.Label(w, text='This is what a wipe deletes', font=self.look.big(12), fg=THEME['Danger'], bg=THEME['Surface']).place(x=16, y=12)
        self.label(w, 'Only files these tools made; anything else stays.', 16, 40, 528)
        box = self.text(w, 16, 64, 528, 250)
        ws = self.check(w, 'Also remove the _rom-workspace folders in the folders I build from, and forget those folders', 16, 322, False, 528)
        Tooltip(w.winfo_children()[-1], 'The _rom-workspace folders: links to your files, not the files themselves.')
        ws.trace_add('write', lambda *_: preview())
        keep = self.check(w, 'Keep the games for Rewind, so this can be taken back (frees no space until you clear it)', 16, 344, True, 528)
        Tooltip(w.winfo_children()[-1], 'Unticked, the files are really deleted, and nothing brings them back.')
        go = gems.burning(self, self.button(w, 'Delete them', 326, 382, 124, 28, 'danger', command=wipe))
        self.button(w, 'Cancel', 456, 382, 88, 28, command=w.destroy)
        w.bind('<Escape>', lambda e: w.destroy())
        preview()
        w.grab_set()
        return w

    def on_close(self):
        from . import askwin as messagebox
        if self.runner and self.runner.running:
            if not messagebox.askyesno('Close', 'A run is still going. Stop it and close?', parent=self.root):
                return
            self.runner.kill()
        if self.files_job:
            if not messagebox.askyesno('Close', 'Files are still being copied or moved. Stop that and close?', parent=self.root):
                return
            if self.files_job:
                self.files_job.stop(8)
        if self.host_on():
            if not messagebox.askyesno('Close', 'Hosting is on. Stop it and close? Your devices are cut off.', parent=self.root):
                return
            self.host.end()
        ends = ([self.connection.runner] if self.connection else []) + [c.runner for c in self.links.values()] + [r for r in self.ending.values() if r.running]
        self.connection, self.links = None, {}
        ends = [threading.Thread(target=r.end, args=(3,), daemon=True) for r in ends]
        for t in ends:   # (all at once)
            t.start()
        for t in ends:
            t.join(6)
        if not self.no_save:
            self.save_settings()
        self.music.close()
        self.root.destroy()

    # For testing: ROMGUI_SNAPSHOT=<file.png>[|<tab name>[|list:<missing or skipped>[:<search>]|bug|generic:<folder>]] saves a picture of
    # the window (or of the list window, or of the Report a bug box) (Windows) and closes it
    def snapshot(self, spec):
        parts = spec.split('|')
        if len(parts) > 1:
            self.show(parts[1])
        win = self.root
        win.lift()
        win.attributes('-topmost', True)
        if len(parts) > 2 and parts[2].startswith('list:'):
            mode, _, search = parts[2][5:].partition(':')
            from .listwin import ListWindow
            lw = ListWindow(self, mode)
            win = lw.w
            win.lift()
            win.attributes('-topmost', True)
            if search:
                lw.search.set(search)
                lw.refilter()
                lw.into_list()
        elif len(parts) > 2 and parts[2] in ('servermissing', 'servergames'):   # the last list fetched for the first remote
            from . import remote as RM
            from .listwin import ListWindow
            win = ListWindow(self, 'games' if parts[2] == 'servergames' else 'server', server=RM.read_remotes()[0]).w
            win.lift()
            win.attributes('-topmost', True)
        elif len(parts) > 2 and parts[2].startswith('generic:'):
            win = self.generic_ask(parts[2][len('generic:'):])
            win.lift()
            win.attributes('-topmost', True)
        elif len(parts) > 2 and parts[2] == 'topleft':
            win = self.on_top_left()
            win.lift()
            win.attributes('-topmost', True)
        elif len(parts) > 2 and parts[2] == 'topknown':
            win = self.on_top_known()
            win.lift()
            win.attributes('-topmost', True)
        elif len(parts) > 2 and parts[2] == 'topkeys':
            win = self.on_top_keys()
            win.lift()
            win.attributes('-topmost', True)
        elif len(parts) > 2 and parts[2] == 'keyhelp':
            win = self.on_key_help(self.root)
            win.lift()
            win.attributes('-topmost', True)
        elif len(parts) > 2 and parts[2] in ('host', 'hostdevice', 'hostpair'):
            win = self.on_host()
            if parts[2] == 'hostdevice':
                win = self.host_device_form(win, lambda: None)
            if parts[2] == 'hostpair':   # with an example device asking, so the whole box shows
                from . import host as H
                H.pair_open, H.pair_left, H.pair_close, self.host_on = lambda: 'K7PM-3XQD', lambda: 541, lambda: None, lambda: True
                H.pair_waiting = lambda: {'Id': '1', 'Name': 'LAPTOP', 'Ip': '192.168.1.44', 'Where': 'your own network', 'Home': True, 'Fingerprint': 'SHA256:FPGulZjDt+GoaPgD2HiXXcldK47N7HUNVUlgC4y6Vko'}
                win = self.host_pair_box(win, lambda: None)
            win.lift()
            win.attributes('-topmost', True)
        elif len(parts) > 2 and parts[2] in ('remotes', 'remoteform'):
            self.show('Servers')
            win = self.root
            if parts[2] == 'remoteform':
                from . import remote as RM
                rs = RM.read_remotes()
                win = self.remote_form(win, rs[0] if rs else None, lambda: None)
            win.lift()
            win.attributes('-topmost', True)
        elif len(parts) > 2 and parts[2] == 'bug':
            win = self.on_bug()
            win.lift()
            win.attributes('-topmost', True)
        self.root.update()
        time.sleep(0.5)
        self.root.update()
        x, y, w, h = win.winfo_rootx(), win.winfo_rooty(), win.winfo_width(), win.winfo_height()
        ps = (f"Add-Type -AssemblyName System.Drawing; $b = New-Object Drawing.Bitmap({w}, {h}); $g = [Drawing.Graphics]::FromImage($b); "
              f"$g.CopyFromScreen({x}, {y}, 0, 0, $b.Size); $b.Save('{parts[0]}')")
        subprocess.run(['powershell', '-NoProfile', '-Command', ps])
        self.root.destroy()

    def run(self, first=False):
        spec = os.environ.get('ROMGUI_SNAPSHOT')
        if spec:
            self.root.after(800, lambda: self.snapshot(spec))
        elif first and SHORTCUT and not PT.is_on():
            self.save_settings()   # (so it is asked once, also when this window is cut off)
            self.root.after(800, self.offer_shortcut)
        self.root.mainloop()


def add_parser(sub):
    p = sub.add_parser('gui', help='Open the window.', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--create-shortcut', action='store_true', help='Add a launcher for the window, then exit.')
    p.set_defaults(func=run)
    return p


def run(a):
    if a.create_shortcut:
        return create_shortcut()
    try:
        import tkinter  # noqa: F401
    except ImportError:
        raise SystemExit('The window needs tkinter (Debian/Ubuntu: sudo apt install python3-tk; Fedora: sudo dnf install python3-tkinter).')
    first = not os.path.exists(SETTINGS_PATH)
    App().run(first)
    return 0


if __name__ == '__main__':
    sys.exit(run(argparse.Namespace(create_shortcut=False)))
