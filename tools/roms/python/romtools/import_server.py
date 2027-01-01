"""Adding the games of a device over Wi-Fi: --from-device server:NAME (or server:NAME/folder), NAME being one of your saved servers. The
device is only read. A game your collection has under the same name is not fetched; the others are copied to the temporary folder, and
from there they are added like the games on a card, checked and named by your rules (so one you have under another name is seen then)."""

import atexit
import os
import platform
import re
import shutil
import tempfile

from . import common as C
from . import remote as RM
from .common import say, warn
from .export_server import Server

# what lies beside games on a device and is no game
NO_GAME = re.compile(r'\.(png|jpe?g|gif|bmp|webp|svg|bin\.xml|xml|txt|cfg|ini|json|dat|db|db3|nfo|md|pdf|csv|log|bak|lpl|sav|srm|sram|rtc|mcr|mcd|state\w*|st\d|auto|eep|fla|mpk|cht|mp3|mp4|avi|m4a|tmp|part)$', re.I)
NO_FOLDER = {'imgs', 'images', 'media', 'boxart', 'covers', 'box2dfront', 'videos', 'manuals', 'saves', 'states', 'screenshots', 'cover art', 'downloaded_images', 'downloaded_media'}
PREFIX = f"from-device-{re.sub(r'[^A-Za-z0-9]', '', platform.node())}-"   # the temporary folder: whose it is
SPARE = 1024 ** 3   # stays free in the temporary folder


def _key(name):
    """A game's name to compare by: without what tells its tracks and discs apart."""
    return re.sub(r'\s+', ' ', re.sub(r'\s*\((track|disc|disk|cd)\s*\w+(\s+of\s+\w+)?\)', '', name, flags=re.I)).strip().lower()


def owned(folder):
    """The names of the games the collection has in a system's folder, its hacks included."""
    out, root = set(), os.path.join(C.CURATED_ROOT, folder)
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d.lower() != 'cover art']
        out |= {_key(os.path.splitext(f)[0]) for f in files if not f.startswith('_')}
    return out


def new_files(names, folders, only=None):
    """{system folder: [paths on the device]} of the files that may be games the collection doesn't have. names: every path there
    (/-separated); folders: {system folder: [folders on the device]}."""
    out = {}
    for system, places in folders.items():
        if only is not None and system not in only:
            continue
        have = owned(system)
        for place in places:
            head = place.strip('/').lower() + '/'
            for p in names:
                if not p.lower().startswith(head):
                    continue
                parts = p[len(head):].split('/')
                if NO_GAME.search(parts[-1]) or any(x.startswith('.') or x.lower() in NO_FOLDER for x in parts):
                    continue
                if _key(os.path.splitext(parts[-1])[0]) in have or any(_key(re.sub(r'\.m3u$', '', d, flags=re.I)) in have for d in parts[:-1]):
                    continue
                out.setdefault(system, [])
                if p not in out[system]:
                    out[system].append(p)
    return out


def read(dest, device, only=None, plan=False):
    """(where the games are now, the device, {system folder: [folders]}). plan: only says what would be fetched, and gives None first."""
    from . import deck
    from .export_roms import LAYOUT, device_folders, looks_like
    s = Server(dest)
    looked = None
    try:
        say(f'Looking at {s.label} (it is only read)...')
        kind = deck.of_server(s.r) or deck.of_server(s.r, device)
        if kind:   # (its folder holds far more than games: only those are looked at)
            if device != kind:
                say(f'It is a Steam Deck with {kind}, so it is read as that')
            device = kind
            s.settle(kind)
        looked = s.skeleton(deck.folders(LAYOUT, kind) if kind else None)
        names = list(s.paths)
        like = None if kind else looks_like(looked)
        if like and like != device:
            say(f'It looks like {like}, so it is read as that' + (f' (not {device})' if device else ''))
            device = like
        if not device:
            raise SystemExit('Which device is it? --device Onion, Pocket, MustardOS, BananaOS, AmberELEC, Knulli, Android, EmuDeck, RetroDECK, RetroArch, RetroPie, Batocera or Generic')
        folders = {k: [os.path.relpath(p, looked).replace(os.sep, '/') for p in v] for k, v in device_folders(looked, device).items()}
        if not folders:
            raise SystemExit(f'No {device} game folders found at {s.label}. The folder of the server must be the card itself, not a folder on it: '
                             'check it (Servers tab, Edit), and the kind of device.')
        # (as with a card: arcade games are added by a normal run, and only systems the collection has are added to)
        built = {k for k in folders if k != 'Arcade' and os.path.exists(os.path.join(C.CURATED_ROOT, k, '_cleanup report.csv'))}
        skipped = [k for k in sorted(folders, key=C.system_rank) if k not in built and (only is None or k in only)]
        folders = {k: v for k, v in folders.items() if k in built}
        got = new_files(names, folders, only)
        size = {k: sum(max(0, s.have.get(p.lower(), 0)) for p in v) for k, v in got.items()}
        total, count = sum(size.values()), sum(map(len, got.values()))
        if plan:
            return None, device, [f'{k}: {len(got[k])} file{"" if len(got[k]) == 1 else "s"} your collection does not have by name ({_size(size[k])})' for k in sorted(got)] + [
                f"{k}: skipped: {'arcade games are added by a normal run' if k == 'Arcade' else 'not in your collection yet, build it with a normal run first'}" for k in skipped] if got else []
        C.mkdir(C.WORK_ROOT)
        _clear_old()
        root = tempfile.mkdtemp(prefix=f'{PREFIX}{os.getpid()}-', dir=C.WORK_ROOT)
        atexit.register(shutil.rmtree, root, ignore_errors=True)
        here = {k: [os.path.join(root, *p.split('/')) for p in v] for k, v in folders.items() if only is None or k in only}
        if not count:
            say('Nothing new there: your collection has every game on it, by name.')
            return root, device, here
        free = shutil.disk_usage(root).free
        if total + SPARE > free:
            raise SystemExit(f'The new games on it are {_size(total)}, and the temporary folder ({C.WORK_ROOT}) has {_size(free)} free. Do fewer systems at a time, '
                             'or choose another temporary folder (Settings tab, or --workspace).')
        say(f'Fetching {count} new file{"" if count == 1 else "s"} ({_size(total)}) from {RM.title(s.r)}...')
        wanted = os.path.join(s.stage, 'wanted.txt')
        with open(wanted, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(p for v in got.values() for p in v) + '\n')
        for attempt in (1, 2):
            code, hint = RM.run_rclone(s.rclone, ['copy', s._at(), root, '--files-from-raw', wanted, '--no-traverse', '--transfers', '4', '--stats', '20s', '--stats-one-line',
                                                  '--stats-log-level', 'NOTICE'], s.env)
            if not code:
                break
            if attempt == 1:
                warn('  The connection failed; trying once more')
        if code:   # (half a disc would be taken for a bad one)
            raise SystemExit(f"Fetching from {s.label} failed.{' ' + hint if hint else ''} Nothing was added; try again.")
        return root, device, here
    finally:
        s.close()
        if looked:
            shutil.rmtree(looked, ignore_errors=True)


def _clear_old():
    """What a run that was stopped left behind on this computer."""
    from .rewind import _alive
    for d in os.listdir(C.WORK_ROOT):
        m = re.match(re.escape(PREFIX) + r'(\d+)-', d)
        if m and not _alive(int(m.group(1))):
            shutil.rmtree(os.path.join(C.WORK_ROOT, d), ignore_errors=True)


def _size(n):
    return f'{n / 2**30:,.1f} GB' if n >= 2 ** 30 else f'{max(1, round(n / 2**20))} MB'
