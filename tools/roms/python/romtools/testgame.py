"""Trying a game out: starts it in the emulator you have (RetroArch, or another program you chose for a system). Nothing of yours is changed
by it: the game is unpacked into a folder for trying out, and RetroArch gets a copy of its own settings there, with every save, screenshot and
setting going into that folder. These tools have no emulators with them. A missing core is only fetched when you press Get it (getcore.py).
"""
import collections
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import zipfile

from . import common as C

I = re.I
FRAMES = 900                # how far the check goes: 15 seconds of the game
PATIENCE = 90               # seconds it gets for that
FOLDER = 'try a game'       # in the workspace
MOST_SYSTEM = 300 << 20     # RetroArch's folder with BIOS files is copied too, when it is no bigger than this
# the cores that can play a system, the one to prefer first (RetroArch's names for them, without _libretro)
_SEGA8 = ('genesis_plus_gx', 'gearsystem', 'smsplus', 'picodrive')
_PS1 = ('swanstation', 'mednafen_psx_hw', 'mednafen_psx', 'pcsx_rearmed')
_GB = ('gambatte', 'sameboy', 'mgba', 'gearboy', 'vbam')
CORES = {
    'NES': ('mesen', 'fceumm', 'nestopia', 'quicknes'), 'GB': _GB, 'GBC': _GB, 'GBA': ('mgba', 'vbam', 'gpsp'),
    'SNES': ('snes9x', 'bsnes', 'bsnes_hd_beta', 'mesen-s', 'bsnes_mercury_balanced', 'bsnes_mercury_accuracy', 'bsnes_mercury_performance', 'snes9x2010'),
    'VB': ('mednafen_vb',), 'N64': ('mupen64plus_next', 'parallel_n64'), 'GC': ('dolphin',), 'POKEMINI': ('pokemini',), 'NDS': ('melondsds', 'melonds', 'desmume'),
    '3DS': ('azahar', 'citra', 'panda3ds', 'citra2018'), 'SG1000': ('genesis_plus_gx', 'gearsystem', 'smsplus'), 'SMS': _SEGA8, 'GG': _SEGA8,
    'MD': ('genesis_plus_gx', 'genesis_plus_gx_wide', 'picodrive', 'blastem', 'clownmdemu'), '32X': ('picodrive',),
    'SCD': ('genesis_plus_gx', 'picodrive', 'clownmdemu'), 'SAT': ('mednafen_saturn', 'kronos', 'yabasanshiro', 'yabause'), 'DC': ('flycast',),
    'PS1': _PS1, 'PS2': ('pcsx2', 'play'), 'PSP': ('ppsspp',), 'A2600': ('stella', 'stella2014'), 'A5200': ('a5200', 'atari800'), 'A7800': ('prosystem',),
    'LYNX': ('handy', 'mednafen_lynx'), 'JAGUAR': ('virtualjaguar',), 'PCE': ('mednafen_pce', 'mednafen_pce_fast', 'geargrafx'),
    'SGX': ('mednafen_supergrafx', 'mednafen_pce', 'geargrafx'), 'PCECD': ('mednafen_pce', 'mednafen_pce_fast', 'geargrafx'), 'NGCD': ('neocd',),
    'NGP': ('mednafen_ngp', 'race'), 'CHANF': ('freechaf',), 'INTV': ('freeintv',), 'COLECO': ('gearcoleco', 'bluemsx', 'smsplus'), 'VECTREX': ('vecx',),
    '3DO': ('opera',), 'WSC': ('mednafen_wswan',), 'C64': ('vice_x64', 'vice_x64sc'), 'MSX': ('bluemsx', 'fmsx'), 'MSX2': ('bluemsx', 'fmsx'),
    'AMIGA': ('puae', 'puae2021'), 'PICO8': ('fake08', 'retro8'), 'TIC80': ('tic80',), 'FBNEO': ('fbneo',), 'MAME': ('mame2003_plus',),
    'NAOMI': ('flycast',), 'NAOMI2': ('flycast',), 'ATOMISWAVE': ('flycast',)}
# what to call the first ones when RetroArch isn't there to ask
NAMES = {'mesen': 'Mesen', 'snes9x': 'Snes9x', 'gambatte': 'Gambatte', 'mgba': 'mGBA', 'mednafen_vb': 'Beetle VB', 'mupen64plus_next': 'Mupen64Plus-Next', 'dolphin': 'Dolphin',
         'pokemini': 'PokeMini', 'melondsds': 'melonDS DS', 'azahar': 'Azahar', 'genesis_plus_gx': 'Genesis Plus GX', 'picodrive': 'PicoDrive', 'mednafen_saturn': 'Beetle Saturn',
         'flycast': 'Flycast', 'swanstation': 'SwanStation', 'pcsx2': 'LRPS2', 'ppsspp': 'PPSSPP', 'stella': 'Stella', 'a5200': 'a5200', 'prosystem': 'ProSystem', 'handy': 'Handy',
         'virtualjaguar': 'Virtual Jaguar', 'mednafen_pce': 'Beetle PCE', 'mednafen_supergrafx': 'Beetle SuperGrafx', 'neocd': 'NeoCD', 'mednafen_ngp': 'Beetle NeoPop', 'freechaf': 'FreeChaF',
         'freeintv': 'FreeIntv', 'gearcoleco': 'Gearcoleco', 'vecx': 'vecx', 'opera': 'Opera', 'mednafen_wswan': 'Beetle WonderSwan', 'vice_x64': 'VICE x64', 'bluemsx': 'blueMSX',
         'puae': 'PUAE', 'fake08': 'FAKE-08', 'tic80': 'TIC-80', 'fbneo': 'FinalBurn Neo', 'mame2003_plus': 'MAME 2003-Plus'}
AS_ZIP = {'FBNEO', 'MAME', 'NAOMI', 'NAOMI2', 'ATOMISWAVE'}   # their emulators take the zip as it is, with the BIOS zips beside it
DISCS = ('.m3u', '.cue', '.gdi', '.ccd', '.chd', '.rvz', '.iso', '.cso', '.pbp', '.cdi', '.img')   # what to start of a disc game, the first there is
NOT_GAMES = {'.txt', '.nfo', '.pdf', '.png', '.jpg', '.xml', '.dat', '.sbi', '.sav', '.srm', '.diz', '.htm', '.html', '.url'}
DLL = {'win32': '.dll', 'darwin': '.dylib'}.get(sys.platform, '.so')
FLATPAK = 'org.libretro.RetroArch'
HELP = 'https://www.retroarch.com/?page=platforms'

RetroArch = collections.namedtuple('RetroArch', 'command config cores info system menus home')   # menus: where its settings for a core or a game are; home: what ':' means


class NotNow(Exception):
    """Why a game can't be tried, in words for the person. what: 'program', 'core' or ''."""
    def __init__(self, text, what=''):
        super().__init__(text)
        self.what = what


# ------------------------------------------------------------------ the emulators there are
def _places():
    """Where RetroArch usually is."""
    e, home = os.environ.get, os.path.expanduser('~')
    if sys.platform == 'win32':
        try:
            import winreg
            for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                for key, name in ((r'Software\Microsoft\Windows\CurrentVersion\App Paths\retroarch.exe', ''), (r'Software\Valve\Steam', 'SteamPath')):
                    try:
                        with winreg.OpenKey(root, key) as k:
                            p = winreg.QueryValueEx(k, name)[0]
                    except OSError:
                        continue
                    yield p if name == '' else os.path.join(p, 'steamapps', 'common', 'RetroArch', 'retroarch.exe')
        except ImportError:
            pass
        for d in (r'C:\RetroArch-Win64', r'C:\RetroArch', *(os.path.join(e(x) or r'C:\none', 'RetroArch') for x in ('APPDATA', 'ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA')),
                  os.path.join(e('ProgramFiles(x86)') or r'C:\none', r'Steam\steamapps\common\RetroArch'), os.path.join(home, r'emudeck\EmulationStation-DE\Emulators\RetroArch'),
                  os.path.join(e('APPDATA') or r'C:\none', r'EmuDeck\Emulators\RetroArch')):
            yield os.path.join(d, 'retroarch.exe')
    elif sys.platform == 'darwin':
        for d in ('/Applications', os.path.join(home, 'Applications')):
            yield d + '/RetroArch.app/Contents/MacOS/RetroArch'
    else:
        for d in (os.path.join(home, x) for x in ('Applications', 'AppImages', '.local/bin', 'bin')):
            try:
                yield from sorted(os.path.join(d, f) for f in os.listdir(d) if re.match(r'retroarch.*\.appimage$', f, I))
            except OSError:
                pass
        for d in ('.local/share/Steam', '.steam/steam'):
            yield os.path.join(home, d, 'steamapps/common/RetroArch/retroarch')
    p = shutil.which('retroarch')
    if p:
        yield p


def _config_of(program):
    """The settings file of a RetroArch."""
    home, here = os.path.expanduser('~'), os.path.dirname(program)
    if sys.platform == 'win32':
        places = [here]
    elif sys.platform == 'darwin':
        places = [os.path.join(home, 'Library/Application Support/RetroArch/config'), os.path.join(home, 'Library/Application Support/RetroArch')]
    else:
        places = [here, os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.join(home, '.config'), 'retroarch'), '/etc']
    return next((p for p in (os.path.join(d, 'retroarch.cfg') for d in places) if os.path.isfile(p)), None)


def read_config(path):
    """{name: value} of a settings file of RetroArch."""
    out = {}
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                m = re.match(r'\s*([\w-]+)\s*=\s*"?(.*?)"?\s*$', line)
                if m:
                    out[m[1]] = m[2]
    except (OSError, TypeError):
        pass
    return out


def _about(command, config, home):
    c, base = read_config(config), os.path.dirname(config) if config else home
    if sys.platform.startswith('linux') and (not config or base == '/etc'):   # (never opened yet: the system's own settings)
        base = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'retroarch')

    def folder(name, usual):
        v = c.get(name) or ''
        if v[:1] == ':':   # (its own folder)
            v = os.path.join(home, v[1:].strip('\\/').replace('\\', os.sep))
        elif v[:1] == '~':
            v = os.path.expanduser(v)
        return v if v and v != 'default' and os.path.isabs(v) else os.path.join(base, usual)
    info = folder('libretro_info_path', 'info')
    if not os.path.isdir(info) and os.path.isdir('/usr/share/libretro/info'):
        info = '/usr/share/libretro/info'
    return RetroArch(command, config, folder('libretro_directory', 'cores'), info, folder('system_directory', 'system'), folder('rgui_config_directory', 'config'), home)


def find_retroarch(chosen=''):
    """The RetroArch you have (the one you chose first), or None."""
    for p in [chosen, *([] if chosen and os.path.isfile(chosen) else _places())]:
        if p and os.path.isfile(p):
            return _about([p], _config_of(p), os.path.dirname(p))
    if sys.platform.startswith('linux'):
        d = os.path.expanduser(f'~/.var/app/{FLATPAK}/config/retroarch')
        if os.path.isfile(d + '/retroarch.cfg') and shutil.which('flatpak'):
            return _about(['flatpak', 'run', FLATPAK], d + '/retroarch.cfg', d)
    return None


def info_of(ra, core):
    """{name: value} of what RetroArch knows of a core."""
    return read_config(os.path.join(ra.info, core + '_libretro.info')) if ra else {}


def name_of(ra, core):
    return info_of(ra, core).get('corename') or NAMES.get(core) or core


def core_file(ra, core):
    dirs = [ra.cores] + ([] if sys.platform in ('win32', 'darwin') else ['/usr/lib/libretro', '/usr/lib64/libretro', '/usr/lib/x86_64-linux-gnu/libretro'])
    return next((p for p in (os.path.join(d, core + '_libretro' + DLL) for d in dirs) if os.path.isfile(p)), None)


def cores_for(ra, system, first=''):
    """The cores you have for a system: the one you chose first, then those to prefer."""
    have = [c for c in CORES.get(system, ()) if ra and core_file(ra, c)]
    return sorted(have, key=lambda c: c != first)


def missing_core(ra, system):
    """What to tell somebody whose RetroArch has nothing for a system."""
    if system not in CORES:
        return 'There is no emulator known here for this system.'
    names = [name_of(ra, c) for c in CORES[system][:2]]
    return (f"Your RetroArch has no core for this system yet. {' or '.join(names)} {'plays' if len(names) == 1 else 'play'} it.\n\n"
            'In RetroArch: Main Menu > Load Core > Download a Core. (The one from Steam gets its cores in Steam.)')


# ------------------------------------------------------------------ the folder for trying out
def _gone(path):
    shutil.rmtree(path, ignore_errors=True)
    return not os.path.exists(path)


OPEN = set()   # the folders of games that are running now


def clean_up(workspace=None):
    """Removes what earlier tries left (one that is still open can't be removed yet: the next time)."""
    top = os.path.join(workspace or C.WORK_ROOT, FOLDER)
    try:
        for name in os.listdir(top):
            if re.fullmatch(r'\d+', name) and os.path.join(top, name) not in OPEN:
                _gone(os.path.join(top, name))
        os.rmdir(top)
    except OSError:
        pass


def _new_folder(workspace=None):
    top = os.path.join(workspace or C.WORK_ROOT, FOLDER)
    C.mkdir(top)
    n = int(time.time() * 1000)
    while True:
        try:
            os.mkdir(os.path.join(top, str(n)))
            return os.path.join(top, str(n))
        except FileExistsError:
            n += 1


def unpack(path, system, folder, stop=lambda: False):
    """The file to start: of a zip what is in it, put in that folder; else the file itself."""
    if system in AS_ZIP or os.path.splitext(path)[1].lower() != '.zip':
        return path
    with zipfile.ZipFile(path) as z:
        inside = [i for i in z.infolist() if not i.is_dir()]
        free = shutil.disk_usage(folder).free
        need = sum(i.file_size for i in inside)
        if need + (200 << 20) > free:
            raise NotNow(f'Unpacking this game takes {need >> 20:,} MB, and there are only {free >> 20:,} MB free in the temporary folder.')
        for i in inside:
            out = os.path.join(folder, 'game', *(re.sub(r'[<>:"|?*\x00-\x1f]', '_', p).rstrip(' .') or '_' for p in i.filename.replace('\\', '/').split('/') if p not in ('', '.', '..')))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with z.open(i) as a, open(out, 'wb') as b:
                while True:
                    block = a.read(1 << 20)
                    if not block:
                        break
                    if stop():
                        raise NotNow('')
                    b.write(block)
    if system == 'PICO8':   # (a game of several carts)
        from .carts import first_of
        first = first_of(path)
        if first:
            return os.path.join(folder, 'game', *first.split('/'))
    files = [os.path.join(b, f) for b, _, fs in os.walk(os.path.join(folder, 'game')) for f in sorted(fs)]
    got = start_file(files)
    if not got:
        raise NotNow('There is no game inside this zip.')
    return got


def start_file(files):
    """Which of a game's files is the one to start."""
    by = lambda e: sorted((f for f in files if f.lower().endswith(e)), key=str.lower)
    for e in DISCS:
        if by(e):
            return by(e)[0]
    rest = [f for f in files if os.path.splitext(f)[1].lower() not in NOT_GAMES]
    return max(rest, key=os.path.getsize) if rest else None


def _copy_small(a, b, most):
    """Copies a folder when it is no bigger than that; the folder to use from now on."""
    try:
        size = 0
        for d, _, fs in os.walk(a):
            for f in fs:
                size += os.path.getsize(os.path.join(d, f))
                if size > most:
                    return a
        if os.path.isdir(a):
            shutil.copytree(a, b, dirs_exist_ok=True)
        else:
            os.makedirs(b, exist_ok=True)
        return b
    except OSError:
        return a


def settings(ra, folder, check=False):
    """A copy of RetroArch's own settings in the folder for trying out, where all it writes goes there too. Returns its path."""
    d = {x: os.path.join(folder, x) for x in ('saves', 'states', 'pictures', 'lists', 'logs', 'settings', 'bios', 'cache')}
    for x in d.values():
        os.makedirs(x, exist_ok=True)
    put = {'config_save_on_exit': 'false', 'savefile_directory': d['saves'], 'savestate_directory': d['states'], 'screenshot_directory': d['pictures'], 'recording_output_directory': d['pictures'],
           'playlist_directory': d['lists'], 'runtime_log_directory': d['logs'], 'log_dir': d['logs'], 'cache_directory': d['cache'],
           'content_history_path': os.path.join(d['lists'], 'history.lpl'), 'content_favorites_path': os.path.join(d['lists'], 'favorites.lpl'),
           'content_image_history_path': os.path.join(d['lists'], 'images.lpl'), 'content_music_history_path': os.path.join(d['lists'], 'music.lpl'),
           'content_video_history_path': os.path.join(d['lists'], 'videos.lpl'), 'history_list_enable': 'false', 'content_runtime_log': 'false', 'content_runtime_log_aggregate': 'false',
           'rgui_config_directory': _copy_small(ra.menus, d['settings'], 50 << 20), 'system_directory': _copy_small(ra.system, d['bios'], MOST_SYSTEM),
           'libretro_directory': ra.cores, 'libretro_info_path': ra.info, 'core_options_path': '', 'savefiles_in_content_dir': 'false', 'savestates_in_content_dir': 'false',
           'screenshots_in_content_dir': 'false', 'systemfiles_in_content_dir': 'false', 'savestate_auto_load': 'false', 'savestate_auto_save': 'false', 'cheevos_enable': 'false',
           'video_fullscreen': 'false', 'discord_allow': 'false'}
    if check:   # (nobody looks or listens: as fast as it goes, and nothing written over the picture)
        put.update({'audio_enable': 'false', 'video_vsync': 'false', 'video_font_enable': 'false', 'menu_show_load_content_animation': 'false', 'pause_nonactive': 'false',
                    'input_overlay_enable': 'false', 'video_shader_enable': 'false', 'auto_overrides_enable': 'false', 'video_gpu_screenshot': 'false', 'run_ahead_enabled': 'false'})
    lines = []
    if ra.config:
        with open(ra.config, encoding='utf-8', errors='replace') as f:
            lines = [x.rstrip('\r\n') for x in f if x.split('=')[0].strip() not in put and not re.match(r'\s*#include|\s*#reference', x)]
    own = ra.home.replace('\\', '/') if sys.platform == 'win32' else ra.home
    path = os.path.join(folder, 'retroarch.cfg')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join([*(re.sub(r'= ":[\\/]', lambda m: f'= "{own}/', x) if sys.platform == 'darwin' else x for x in lines), *(f'{k} = "{v}"' for k, v in put.items())]) + '\n')
    return path


# ------------------------------------------------------------------ trying it
Try = collections.namedtuple('Try', 'folder process core log')


def start(path, system, ra=None, core='', other='', workspace=None, check=None, stop=lambda: False):
    """Starts a game. ra, core: RetroArch and the core to use (else the first there is for the system); other: another program instead;
    check: the picture to take after FRAMES, and then it closes by itself."""
    if not os.path.isfile(path):
        raise NotNow('The file of this game is not there any more.')
    if not other:
        if not ra:
            raise NotNow('RetroArch was not found on this computer.', 'program')
        core = core or next(iter(cores_for(ra, system)), '')
        if not core or not core_file(ra, core):
            raise NotNow(missing_core(ra, system), 'core')
    clean_up(workspace)
    folder = _new_folder(workspace)
    try:
        game, log = unpack(path, system, folder, stop), os.path.join(folder, 'log.txt')
        if stop():
            raise NotNow('')
        if other:
            cmd, where = [other, game], os.path.dirname(other)
            if sys.platform == 'darwin' and other.endswith('.app'):
                cmd = ['open', '-W', '-a', other, game]
        else:
            cmd, where = [*ra.command, '-L', core_file(ra, core), '--config', settings(ra, folder, bool(check)), '--verbose', '--log-file', log], None if ra.command[0] == 'flatpak' else ra.home
            if check:
                cmd += [f'--max-frames={FRAMES}', '--max-frames-ss', f'--max-frames-ss-path={check}']
            cmd.append(game)
        p = subprocess.Popen(cmd, cwd=where or folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except BaseException:
        _gone(folder)
        raise
    OPEN.add(folder)
    return Try(folder, p, core, log)


def why(log):
    """What RetroArch's log says went wrong, in one line, or ''."""
    try:
        with open(log, encoding='utf-8', errors='replace') as f:
            lines = [re.sub(r'^\[\w+\]\s*(\[[^\]]*\]:?\s*)?', '', x).strip() for x in f if x.startswith('[ERROR]') and 'audio_driver' not in x]
    except OSError:
        return ''
    return lines[-1][:200] if lines else ''


def check(path, system, ra, core='', workspace=None, stop=lambda: False):
    """Does it start? Runs the first 15 seconds and takes a picture. Returns (the picture's bytes or None, the core's file name, what to say)."""
    tried = [core] if core else cores_for(ra, system)
    if not ra or not tried:
        start(path, system, ra, core, workspace=workspace)   # (says what is missing)
    said = []
    for c in tried[:3]:   # (a core can fall over a kind of file that another one reads)
        C.mkdir(os.path.join(workspace or C.WORK_ROOT, FOLDER))
        shot = os.path.join(workspace or C.WORK_ROOT, FOLDER, 'picture.png')
        if os.path.exists(shot):
            os.remove(shot)
        t = start(path, system, ra, c, workspace=workspace, check=shot, stop=stop)
        end, slow = time.time() + PATIENCE, False
        while t.process.poll() is None and not stop() and not slow:
            time.sleep(.1)
            slow = time.time() > end
        if t.process.poll() is None:
            t.process.kill()
            t.process.wait()
        text = why(t.log)
        OPEN.discard(t.folder)
        try:
            with open(shot, 'rb') as f:
                data = f.read()
            os.remove(shot)
        except OSError:
            data = None
        for _ in range(10):   # (Windows lets go of its files a moment later)
            if _gone(t.folder):
                break
            time.sleep(.2)
        clean_up(workspace)
        if stop():
            return None, c, ''
        if data:
            return data, c, ''
        said.append(f"{name_of(ra, c)} {'was not done after ' + str(PATIENCE) + ' seconds' if slow else 'could not start it'}{': ' + text if text and not slow else ''}")
    need = [v for k, v in info_of(ra, tried[0]).items() if re.fullmatch(r'firmware\d+_path', k) and info_of(ra, tried[0]).get(k.replace('_path', '_opt')) == 'false'
            and not os.path.exists(os.path.join(ra.system, *v.split('/')))]
    return None, tried[0], '. '.join(said) + '.' + (f' It may need a BIOS file, such as {need[0]}.' if need else '')


def one_colour(image):
    """Is a picture (of Pillow) just one colour? Then the game may not have started."""
    try:
        lo_hi = image.convert('RGB').getextrema()
        return all(b - a < 12 for a, b in lo_hi)
    except Exception:
        return False


class Watch(threading.Thread):
    """Waits beside the window until a game that was started is closed, then clears its folder. quick(text): called when it closed right away."""
    def __init__(self, t, quick=None):
        super().__init__(daemon=True)
        self.t, self.quick, self.began = t, quick, time.time()
        self.start()

    def run(self):
        code = self.t.process.wait()
        if self.quick and time.time() - self.began < 6 and code:
            self.quick(why(self.t.log))
        OPEN.discard(self.t.folder)
        for _ in range(10):
            if _gone(self.t.folder):
                break
            time.sleep(.3)
