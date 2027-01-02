"""Tells which system the games in your acquired folders are for, when they are not in a folder named after one: cartridge
games by checksum (else file type), discs by what their first sectors say, archives by the checksums in their listing.
Nothing big is read whole: the step that adds the games checks them fully."""

import os
import re

from . import carts as K
from . import chd_files as CHD
from . import common as C
from . import disc_images as DI
from . import gc_files as GC
from .clean_discs import MIN_DISC, descriptor_files
from .common import say


def disc_header(path):
    """A disc image's (or disc track's) system from its header: C.iso_system's, and DC, PS1 and PS2; else None."""
    if path.lower().endswith('.chd') and CHD.is_gd(path):
        return 'DC'
    s = C.iso_system(path)
    if s:
        return s
    try:
        with CHD.open_disc(path) as f:
            if b'SEGA SEGAKATANA' in f.read(0x20):
                return 'DC'
            for sector, skip in ((2048, 0), (2352, 16), (2352, 24)):
                def read(lba, size=2048):
                    f.seek(lba * sector + skip)
                    return f.read(size)
                pvd = read(16)
                if pvd[1:6] != b'CD001':
                    continue
                if not pvd[8:40].startswith(b'PLAYSTATION'):
                    return None
                # both PlayStations: a PS2 game's SYSTEM.CNF starts it with BOOT2
                lba, size = int.from_bytes(pvd[158:162], 'little'), int.from_bytes(pvd[166:170], 'little')
                for n in range(min(size, 64 * 2048) // 2048):
                    d = read(lba + n)
                    at = d.find(b'SYSTEM.CNF')
                    if at >= 33:
                        return 'PS2' if b'BOOT2' in read(int.from_bytes(d[at - 31:at - 27], 'little')) else 'PS1'
                return 'PS1'
    except OSError:
        pass
    return None


def is_ps1_pbp(path):
    """True for a .pbp that holds a PlayStation game (the PSP's own programs are .pbp files too)."""
    try:
        with open(path, 'rb') as f:
            DI.pbp_info(f)
        return True
    except DI.ImageError as e:
        return str(e).startswith('bought')   # (the step that adds games says why it can't be used)
    except OSError:
        return False


_GB = {}   # {checksum:size of a Game Boy or Game Boy Color game: GB or GBC}
MIXED = '+'   # in what strays gives back: archives with games of both


def _gb_known(key):
    from .sort_sources import SYS
    if not _GB:
        _GB[''] = None
        for name in ('GB', 'GBC'):
            for f in [x for x in map(C.find_dat, SYS[name]['Dats']) if x] + list(C.extra_dat_files(name)):
                try:
                    for rom in C.parse_dat(f).iter('rom'):
                        if rom.get('crc'):
                            _GB[f"{rom.get('crc').lower()}:{rom.get('size')}"] = name
                except Exception:   # (a list that can't be read: the step that adds the games says so)
                    continue
    return _GB.get(key)


def gb_side(path):
    """Whether a file out of an archive with games of both is for the Game Boy (GB) or the Color (GBC); None for anything else."""
    import zlib
    from .clean_roms import ext_of
    ext = ext_of(path).lower()
    if ext not in ('.gb', '.gbc'):
        return None
    with open(path, 'rb') as f:
        b = f.read()
    return _gb_known(f'{zlib.crc32(b):08x}:{len(b)}') or ('GBC' if ext == '.gbc' and len(b) > 0x143 and b[0x143] & 0x80 else 'GB')


def strays(folders):
    """{system folder: its games that lie in the other one's folder}, for the Game Boy and the Game Boy Color: a folder called GAMEBOY often
    holds games of both. A file's type makes it one to look at, and the databases tell; a .gbc they don't know by its header (in a .7z or .rar: by its type).
    Archives count when all in them is the other one's; those with games of both are in MIXED as well, and are sorted once unpacked."""
    import zipfile
    import zlib
    from .clean_roms import ext_of, zip_entries
    from .cold_storage import list_real
    from .sort_sources import TEXT_EXT
    out, known, mixed, seven = {}, _gb_known, [], C.seven_zip()

    def color(head):
        return len(head) > 0x143 and head[0x143] & 0x80

    for here, there, system, ext in (('Game Boy', 'Game Boy Color', 'GBC', '.gbc'), ('Game Boy Color', 'Game Boy', 'GB', '.gb')):
        def other(path):
            """Whether this file is a game of the other system."""
            try:
                kind = ext_of(path).lower()
                if kind == ext:
                    with open(path, 'rb') as f:
                        b = f.read()
                    s = known(f'{zlib.crc32(b):08x}:{len(b)}')
                    return s == system or not s and system == 'GBC' and bool(color(b))
                if kind in ('.7z', '.rar'):
                    if not seven or C.rar_part(path) > 1:
                        return False
                    sides = {known(f'{crc:08x}:{size}') or {'.gb': 'GB', '.gbc': 'GBC'}[ext_of(name).lower()] for name, crc, size in list_real(path, seven).values()
                             if ext_of(name).lower() in ('.gb', '.gbc')}
                    if len(sides) > 1:
                        mixed.append(path)
                    return system in sides
                if kind != '.zip':
                    return False
                games = [e for e in zip_entries(path) if e[1] > 0 and not TEXT_EXT.match(ext_of(e[0]).lower())]
                if not games or any(ext_of(e[0]).lower() != ext for e in games):
                    return False
                for name, size, crc in games:
                    s = known(f'{crc.lower()}:{size}')
                    if not s and system == 'GBC':
                        with zipfile.ZipFile(path) as z, z.open(name) as f:
                            s = 'GBC' if color(f.read(0x150)) else None
                    if s != system:
                        return False
                return True
            except (OSError, ValueError, KeyError, RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error):
                return False   # (unreadable: the folder's own system says what is wrong)
        files = [f for d in folders.get(here, []) for f in C._walk_files(d) if f.lower().endswith((ext, '.zip', '.7z', '.rar'))]
        mine = [f for f, yes in zip(files, C.pmap(other, files, C.readers(files))) if yes]
        if mine:
            out[there] = mine
    if mixed:
        out[MIXED] = mixed
    return out


def identify(files, sorter=None):
    """{'Own': {system folder: files}, 'Unknown': files} for the given files. sorter: one that has read its databases."""
    own, unknown = {}, []
    if not files:
        return {'Own': own, 'Unknown': unknown}
    from .sort_sources import SYS, Sorter
    s = sorter
    if not s:
        s = Sorter(None, '', None)
        s.load()
    arcade = []   # what the emulators' lists know, read once, and only when there is an archive nobody else knows
    used = set()   # the tracks and companions of a disc image: part of it

    def put(system, path):
        if system:
            own.setdefault(SYS[system]['Folder'], []).append(path)
        else:
            unknown.append(path)

    def first(paths):
        return next((x for x in map(disc_header, paths) if x), None)

    for f in files:
        try:
            if re.search(r'\.(cue|gdi)$', f, re.I):
                tracks = descriptor_files(f)
                if any(not os.path.exists(t) for t in tracks):
                    continue   # (its tracks are not there: a .ccd beside it may be the one to use)
                used |= {os.path.normcase(x) for x in [f] + tracks}
                put('DC' if f.lower().endswith('.gdi') else first(tracks[:4]), f)
        except OSError:
            put(None, f)
    for f in files:
        if DI.IMAGE_EXT.search(f) and os.path.normcase(f) not in used:
            parts = DI.companions(f)
            if any(os.path.normcase(x) in used for x in parts):
                used.add(os.path.normcase(f))   # the same disc, already read through its .cue
                continue
            used |= {os.path.normcase(x) for x in [f] + parts}
            put(('PS1' if is_ps1_pbp(f) else None) if f.lower().endswith('.pbp') else first(parts or [f]) or ('DC' if DI.is_dreamcast(f) else None), f)
    for n, f in enumerate(files, 1):
        if n % 200 == 0:
            say(f'  Looked at {n} files...')
        if os.path.normcase(f) in used:
            continue
        ext = os.path.splitext(f)[1].lower()
        try:
            if ext in ('.zip', '.7z', '.rar'):
                m = re.search(r'\.part0*(\d+)\.rar$', f, re.I)
                if m and int(m.group(1)) != 1:
                    continue
                carts = {K.kind_of(x[1]) for x in K.inside(f)} if ext == '.zip' else set()
                if len(carts) == 1:
                    put(carts.pop(), f)
                    continue
                found = s.archive_systems(f, by_name=False)
                system = next(iter(found)) if len(found) == 1 and '?' not in found and 'archive' not in found else None
                if not system and ext != '.rar' and found and 'archive' not in found:
                    from . import clean_arcade as CA
                    if not arcade:
                        try:
                            arcade.append(CA.known_files())
                        except (OSError, RuntimeError) as e:
                            say(f'  Arcade sets outside a folder named after one are not recognised now: {e}')
                            arcade.append((set(), set()))
                    if CA.is_arcade_set(f, *arcade[0]):
                        own.setdefault(CA.FOLDER, []).append(f)
                        continue
                put(system, f)
            elif ext == '.cdi':
                put('DC', f)
            elif ext == '.cso':
                put('PSP', f)
            elif GC.PACKED.search(f):
                put('GC' if (GC.look(f) or {}).get('Id') else None, f)
            elif ext == '.chd':
                from .clean_arcade import FOLDER, naomi_disc
                if naomi_disc(f):   # (its contents look like a Dreamcast's)
                    own.setdefault(FOLDER, []).append(f)
                else:
                    put(disc_header(f), f)
            elif ext in ('.cue', '.gdi', '.ccd', '.mds', '.nrg'):
                put(None, f)
            else:
                system = disc_header(f) if ext in ('.iso', '.gcm', '.bin', '.img') and os.path.getsize(f) > MIN_DISC else None
                put(system or (None if ext in ('.iso', '.gcm', '.img') else s.file_system(f)[0]), f)
        except Exception:   # (unreadable, or not really an archive)
            put(None, f)
    return {'Own': own, 'Unknown': unknown}
