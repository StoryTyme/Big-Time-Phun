"""What became of the games you got for a system: "Found 412 games", how many were added, and why the others weren't.

One unit, games, and the numbers add up: every game found is in exactly one line under it. More copies or versions of a game, and files
that aren't games, are told apart from them. clean-roms, clean-discs and clean-arcade all tell it this way, and the box at the end of the
run adds the systems up."""
import re

from . import common as C
from . import rollup as RO
from .common import say

GROUPS = (('added', 'added'), ('swapped', 'swapped in: better than the version you had'), ('had', 'you have already'), ('rules', 'left out by your rules'),
          ('unknown', 'not in the game database'), ('cant', "can't be used"))
COPY, OTHER = 'copy', 'other'   # (not games of their own: another copy of one, and what isn't a game)
DISC = re.compile(r'\s*[\(\[]Dis[ck] \w+[^\)\]]*[\)\]]', re.I)

# the start of a reason in the reports -> its group, and the word for it
REASONS = [(re.compile(p, re.I), g, w) for p, g, w in (
    (r'(other version|identical copy|another copy) of |replaced by |multi-pack of ', COPY, ''),
    (r'another version of top game ', COPY, ''),
    (r'(you have it already|you have another version|better than |its game is in the collection)', 'had', ''),
    (r'Amiga floppy image', 'cant', 'Amiga floppy images'),
    (r'(not a game \()?BIOS', OTHER, 'BIOS files'),
    (r'not a (game|ROM)|no disc image inside', OTHER, ''),
    (r'(not in Redump, and|not in No-Intro|not in the arcade lists)', 'unknown', ''),
    (re.escape(C.CANT_OPEN) + r'|unreadable|not an \.lha', 'cant', 'damaged'),
    (r'part of a game of several carts', COPY, ''),
    (r'it needs .* not beside it', 'cant', 'files missing'),
    (r'bad dump|overdump', 'cant', 'bad dumps'),
    (r'unverified', 'cant', 'not verified'),
    (r'encrypted', 'cant', 'encrypted'),
    (r'one chip of ', 'cant', 'in pieces'),
    (r'.*files missing', 'cant', 'files missing'),
    (r'needs a CHD', 'cant', 'need a CHD disk image'),
    (r'.*read for |a Wii game|not a GameCube', 'cant', 'for another system'),
    (r'region not ticked', 'rules', 'other regions'),
    (r'unlicensed|left out \(unlicensed', 'rules', 'unlicensed'),
    (r'homebrew', 'rules', 'homebrew'),
    (r'hack', 'rules', 'hacks'),
    (r'translation', 'rules', 'translations'),
    (r'prototype', 'rules', 'prototypes'),
    (r'educational', 'rules', 'educational'),
    (r'not in the top |not a top game|not ranked', 'rules', 'not a top game'),
)]


def judge(reason):
    """(the group, a word for it) of a reason in the reports."""
    for p, group, word in REASONS:
        if p.match(reason):
            return group, word
    m = re.match(r'left out \(([^(:]+)', reason)   # ("left out (sports (title: Tennis))")
    return 'rules', m.group(1).strip().lower() if m else ''


def one(name):
    """The discs of a game are one game: what they are counted by."""
    return DISC.sub('', name).lower() if DISC.search(name) else ''


def count(items):
    """[(group, word, name)] -> {group: {word: how many games}}"""
    out, seen = {}, set()
    for group, word, name in items:
        key = group, one(name)
        if key[1]:
            if key in seen:
                continue
            seen.add(key)
        words = out.setdefault(group, {})
        words[word] = words.get(word, 0) + 1
    return out


def lines(n):
    """What it says, from count()'s numbers."""
    total = {g: sum(w.values()) for g, w in n.items()}
    found = sum(total.get(g, 0) for g, _ in GROUPS)
    copies, others = total.get(COPY, 0), total.get(OTHER, 0)
    out = []
    if found:
        out.append(f"  Found {RO.count(found, 'game')}" + (f" (and {copies:,} more {'copy or version' if copies == 1 else 'copies or versions'} of {'it' if found == 1 else 'them'})" if copies else ''))
    for g, text in GROUPS:
        if total.get(g):
            words = sorted((w for w in n[g].items() if w[0]), key=lambda w: (-w[1], w[0]))
            if words and words[0][1] == total[g]:
                more = words[0][0]   # (all of them for the same reason)
            else:
                rest = total[g] - sum(k for _, k in words)
                more = ', '.join([f'{k:,} {w}' for w, k in words] + ([f'{rest:,} other'] if rest and words else []))
            out.append(f'  {total[g]:>7,}  {text}' + (f' ({more})' if more else ''))
    if others:
        out.append(f"  {others:,} {'file that is not a game was' if others == 1 else 'files that are not games were'} left alone")
    if not found and not others and copies:
        out.append(f"  {RO.count(copies, 'copy', 'copies')} of games you have")
    return out


def tell(system, items, names=()):
    """Says it in the log, and leaves the numbers for the box at the end. names: of the games you have already."""
    n = count(items)
    for x in lines(n):
        say(x)
    had = sum(n.get('had', {}).values())
    if had:
        RO.note('had', N=had, Names=list(names)[:4])
    total = {g: sum(n[g].values()) for g, _ in GROUPS if n.get(g)}
    if total:
        RO.note('tally', System=system, Groups=total)


def summed(notes):
    """One sentence over all systems, for the box: '' when it says nothing new."""
    total = {}
    for t in notes:
        for g, k in t['Groups'].items():
            total[g] = total.get(g, 0) + k
    found = sum(total.values())
    if found < 4 and not set(total) - {'added', 'swapped', 'had'} or not set(total) - {'added'}:
        return ''
    return f"Found {RO.count(found, 'game')}: " + ', '.join(f"{total[g]:,} {text.split(':')[0]}" for g, text in GROUPS if total.get(g))


# ------------------------------------------------------------------ is it in the collection under another name?
class Inside:
    """Finds a game in a system's folder by what is in it, whatever it is called there. Only made when something wasn't recognised."""

    def __init__(self, folder, entries):
        """entries(path) -> [(name, size, crc)] of a zip."""
        import os
        self.files = []
        try:
            for f in os.listdir(folder):
                if f.lower().endswith('.zip'):
                    try:
                        self.files += [(os.path.join(folder, f), n, s, c) for n, s, c in entries(os.path.join(folder, f)) if s]
                    except OSError:
                        pass
        except OSError:
            pass
        self.read, self.exact = {}, {}
        for path, _, s, c in self.files:
            self.exact.setdefault((s, c.upper()), path)

    def find(self, crc, size):
        """The file that has it, or ''. crc and size: of the game without the header some copies have."""
        import zipfile
        import zlib
        if (size, crc.upper()) in self.exact:
            return self.exact[size, crc.upper()]
        for path, name, s, _ in self.files:
            if s - size in (16, 64, 128, 512):   # (a copy with a header in front)
                if (path, name) not in self.read:
                    try:
                        with zipfile.ZipFile(path) as z:
                            self.read[path, name] = z.read(name)
                    except (OSError, zipfile.BadZipFile, KeyError, RuntimeError, NotImplementedError, zlib.error):
                        self.read[path, name] = b''
                b = self.read[path, name]
                if b and f'{zlib.crc32(b[s - size:]):08X}' == crc.upper():
                    return path
        return ''
