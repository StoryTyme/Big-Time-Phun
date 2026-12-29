"""A copy of these tools that carries its settings along (a drive with the tools, the settings and the collection), and finding the
folders again when that drive has another letter or name. portable.txt in tools/roms turns it on (common.py reads it)."""
import json
import os
import shutil

from . import common as C

MARK = os.path.join(C.TOOLS_DIR, 'portable.txt')
NOTE = "Kid-Boffo's ROM Utilities keep your settings in this folder while this file is here. Delete it to go back to the settings of each computer.\r\n"
# what is yours, of all that is in the user folder; the rest is made again (logs, reports, the workspace, connections)
FILES = list(C.PERSONAL_FILES) + ['device games.csv', 'extra-dats.txt', 'remotes.json', 'known_hosts', 'mirror-password.json', 'rewind.json', 'next-games.json', 'wish-list.csv']
HOST = ['settings.json', 'server_ed25519', 'server_ed25519.pub', 'messages.json', 'crowns.json', 'logins.txt', 'arrivals-rules.json']
FOLDERS = ['bin', 'badges', 'server-games', 'server-missing', os.path.join('host', 'arrivals-notes')]


def is_on():
    return os.path.exists(MARK)


def can():
    """Why this copy can't carry its settings, or ''."""
    if os.environ.get('ROM_USER_DIR', '').strip():
        return 'ROM_USER_DIR says where your settings are kept.'
    probe = os.path.join(C.TOOLS_DIR, f'.write-{os.getpid()}')
    try:
        with open(probe, 'w'):
            pass
        os.remove(probe)
    except OSError as e:
        return f"This folder can't be written to: {C.TOOLS_DIR} ({e.strerror or e})."
    return ''


def _put(src, dst):
    """Copies a file; one that is there already and differs is kept as <name>.old."""
    if os.path.exists(dst):
        if C._same_bytes(src, dst):
            return
        os.replace(dst, dst + '.old')
    C.mkdir(os.path.dirname(dst))
    shutil.copy2(src, dst + '.part')
    os.replace(dst + '.part', dst)


def copy(src, dst):
    """Copies what is yours from one user folder to another. Returns how many files."""
    n = 0
    for rel in dict.fromkeys(FILES + [os.path.join('host', f) for f in HOST]):
        if os.path.isfile(os.path.join(src, rel)):
            _put(os.path.join(src, rel), os.path.join(dst, rel))
            n += 1
    for d in FOLDERS:
        for base, _, files in os.walk(os.path.join(src, d)):
            for f in files:
                p = os.path.join(base, f)
                _put(p, os.path.join(dst, os.path.relpath(p, src)))
                n += 1
    return n


def _remembered():
    """What this computer remembers for its user (common.set_saved) and is of use on another: rating keys, and files on this drive."""
    out = {}
    for name in ('IGDB_CLIENT_ID', 'IGDB_CLIENT_SECRET', 'RAWG_API_KEY', 'ROM_DAT_PATH', 'ROM_EXTRA_DATS', 'ROM_KEEP_TITLES'):
        v = C.get_saved(name)
        if v and (not name.startswith('ROM_') or os.path.splitdrive(v)[0].lower() == os.path.splitdrive(C.TOOLS_DIR)[0].lower() != '' and os.path.exists(v)):
            out[name] = v
    return out


def turn_on():
    """From now on (the next start), the settings are read and kept in tools/roms. The computer keeps its own copy."""
    keep = _remembered()
    n = copy(C.USER_DIR, C.TOOLS_DIR)
    if keep:
        with open(os.path.join(C.TOOLS_DIR, 'settings.json'), 'w', encoding='utf-8') as f:
            json.dump(keep, f, indent=2)
    with open(MARK, 'w', encoding='utf-8', newline='') as f:
        f.write(NOTE)
    return n


def turn_off():
    """From now on, the settings of this computer. It gets those of this copy when it has none."""
    here = C.computer_dir()
    n = 0 if os.path.exists(os.path.join(here, 'gui-settings.json')) else copy(C.TOOLS_DIR, here)
    os.remove(MARK)
    for rel in C.PERSONAL_FILES:   # (else the next start would take them for those of an old version, and move them)
        p = os.path.join(C.TOOLS_DIR, rel)
        if os.path.exists(p):
            os.replace(p, p + '.portable.old')
    return n
