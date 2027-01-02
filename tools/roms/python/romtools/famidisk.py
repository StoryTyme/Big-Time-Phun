"""Games on floppies for the Famicom Disk System (.fds). They live in the NES folder, as the Famicom plays them, but they are games of their
own: Metroid on a disk is not Metroid on a cartridge, and you get both. "(FDS)" in the name says which one it is.

The database is libretro's copy of No-Intro's list, turned into the form the other databases have. Some files have a header of 16 bytes
before the game; the list goes by what comes after it."""
import os
import re
import zipfile
from xml.sax.saxutils import quoteattr

I = re.I
DAT = 'Nintendo - Family Computer Disk System (libretro)'
URL = 'https://raw.githubusercontent.com/libretro/libretro-database/master/metadat/no-intro/Nintendo%20-%20Family%20Computer%20Disk%20System.dat'
GENRES = 'Nintendo - Family Computer Disk System'
TAG = '(FDS)'
FILE = re.compile(r'\.fds$', I)
SIDE = 65500   # bytes on a side of a disk, as they are kept in a file
_GAME = re.compile(r'^game \((.*?)^\)', re.M | re.S)
_NAME = re.compile(r'^\s*name "([^"]+)"', re.M)
_ROM = re.compile(r'rom \( name "([^"]+\.fds)" size (\d+) crc (\w{8})', I)   # (the same disks are in it as .qd too, which few emulators read)
_EARLY = re.compile(r'\((Possible Proto|Proto|Beta|Sample|Demo)\b', I)


def convert(text):
    """libretro's list as an XML database: (how many games, the text)."""
    games, groups, seen = [], {}, {}
    for body in _GAME.findall(text):
        n, m = _NAME.search(body), _ROM.search(body)
        if not n or not m:
            continue
        name = n[1].strip()
        seen[name] = seen.get(name, 0) + 1
        own = (name if seen[name] == 1 else f'{name} (Alt {seen[name] - 1})') + ' ' + TAG
        games.append((own, m[1], m[2], m[3].lower()))
        disk = re.search(r'\((Disk \w+)\)', name, I)   # (the first and the second disk are no versions of each other)
        groups.setdefault((re.sub(r'\s*\(.*$', '', name).lower(), disk[1].lower() if disk else ''), []).append(own)
    parent = {n: min(ns, key=lambda x: (bool(_EARLY.search(x)), len(x), x)) for ns in groups.values() for n in ns}
    out = ['<?xml version="1.0"?>', '<datafile>', '\t<header>', f'\t\t<name>{DAT}</name>', '\t\t<homepage>https://github.com/libretro/libretro-database</homepage>', '\t</header>']
    for own, file, size, crc in games:
        of = '' if parent[own] == own else f' cloneof={quoteattr(parent[own])}'
        out += [f'\t<game name={quoteattr(own)}{of}>', f'\t\t<rom name={quoteattr(file)} size="{size}" crc="{crc}"/>', '\t</game>']
    return len(games), '\n'.join(out + ['</datafile>', ''])


def is_disk(path):
    """Is this file, or the game in this .zip, a disk?"""
    if FILE.search(path):
        return True
    if not path.lower().endswith('.zip'):
        return False
    try:
        with zipfile.ZipFile(path) as z:
            return any(FILE.search(n) for n in z.namelist())
    except (OSError, zipfile.BadZipFile, ValueError):
        return False


def called(name, disk):
    """A game's name with (FDS) in it when it is a disk."""
    return f'{name} {TAG}' if disk and TAG not in name else name


def key(name):
    """What to put before a title's key, so that a disk and a cartridge of the same name stay apart."""
    return 'fds|' if TAG in name else ''


def ours(parents, disk):
    """Of the games with one title ('<database>|<name>'), those on a disk, or those that aren't."""
    return [p for p in parents if p.startswith(DAT + '|') == bool(disk)]


def named_by(out_dir, row, rel_out):
    """A row of the collection's report: its file name, with (FDS) when what it has no name for is a disk."""
    name = os.path.splitext(os.path.basename(row['Output'].replace('\\', '/')))[0]
    return name if row.get('NoIntro') or TAG in name else called(name, is_disk(os.path.join(out_dir, rel_out(row['Output'], out_dir))))
