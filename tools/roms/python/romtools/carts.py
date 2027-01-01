"""Games for the two "fantasy consoles", PICO-8 (.p8, .p8.png) and TIC-80 (.tic): small games by their own players, for a console that never
existed.

The databases are libretro's lists (names and checksums), turned into the form the other databases have. Most of these games are made anew by
their makers whenever they like, and no list has them all, so a cart that isn't in the list is a game all the same: it is told by what is in
it, and named by its file, or by the title its maker wrote in it.

A .p8.png is a picture of a cartridge with the game hidden in it. Nearly every tool and emulator menu takes it for a picture, so the
collection keeps the game as a .p8, and the picture as its cover art. (Packs of these games often shorten the name to .p8, which makes a
file that says .p8 and is a picture: told by what is in it.)"""

import os
import re
import struct
import zipfile
import zlib
from xml.sax.saxutils import quoteattr

I = re.I
DATS = {'PICO8': 'PICO-8 (libretro)', 'TIC80': 'TIC-80 (libretro)'}
URL = 'https://raw.githubusercontent.com/libretro/libretro-database/master/dat/{}.dat'
FILE = re.compile(r'\.(p8|p8\.png|tic)$', I)
BIG = 4 << 20   # no cart comes near this size
MULTI = 'one of several carts that need each other, which is not supported yet: copy that game to your device yourself, all its files together'
_GAME = re.compile(r'^game \((.*?)^\)', re.M | re.S)
_ROM = re.compile(r'rom \( name (?:"([^"]*)"|(\S+)) size "?(\d+)"?(?: md5 "?\w+"?)? crc "?(\w+)')
# what follows a name and only says which version of the game it is
ONLY_VERSION = re.compile(r'^(v\.? ?\d.*|update .*|rev\.? ?\d.*|wip|demo|beta.*|alpha.*|(free|minimal|new|jam|old) version|endjamversion)$', I)


def kind_of(name):
    """'PICO8' or 'TIC80' by a file's name, or ''."""
    m = FILE.search(name)
    return '' if not m else 'TIC80' if m[1].lower() == 'tic' else 'PICO8'


def stem(name):
    """A cart's name without .p8, .p8.png or .tic."""
    return FILE.sub('', re.split(r'[\\/]', name)[-1])


# ------------------------------------------------------------------ the databases
def convert(text, system):
    """libretro's list as an XML database: (how many games, the text)."""
    games, groups = [], {}
    for body in _GAME.findall(text):
        m = _ROM.search(body)
        if not m:
            continue
        file, size, crc = m[1] or m[2], m[3], m[4]
        name = stem(file)
        bare = re.sub(r'^\s*([(\[])\s*(.*?)\s*[)\]]', r'\2', name)   # "(Don't Fear The) WORMHOLE!" starts with its brackets
        bare = re.sub(r'\[([^\]]*)\]', r'(\1)', bare)
        title = re.sub(r'\s*\(.*$', '', bare).strip() or name
        tags = [t.strip() for t in re.findall(r'\(([^()]*)\)', bare) if t.strip()]
        own = title + ''.join(f' ({t})' for t in tags)
        games.append((own, file, size, crc.zfill(8)))
        groups.setdefault((title.lower(), tuple(t.lower() for t in tags if not ONLY_VERSION.match(t))), []).append(own)
    parent = {n: min(ns, key=lambda n: (len(n), n)) for ns in groups.values() for n in ns}
    out = ['<?xml version="1.0"?>', '<datafile>', '\t<header>', f'\t\t<name>{DATS[system]}</name>',
           '\t\t<homepage>https://github.com/libretro/libretro-database</homepage>', '\t</header>']
    seen = {}
    for name, file, size, crc in games:
        seen[name] = seen.get(name, 0) + 1
        own = name if seen[name] == 1 else f'{name} (Alt {seen[name] - 1})'
        of = '' if parent[name] == own else f' cloneof={quoteattr(parent[name])}'
        out += [f'\t<game name={quoteattr(own)}{of}>', f'\t\t<rom name={quoteattr(file)} size="{size}" crc="{crc.lower()}"/>', '\t</game>']
    return len(games), '\n'.join(out + ['</datafile>', ''])


# ------------------------------------------------------------------ a cart in a picture
class NotACart(ValueError):
    pass


def _pixels(data):
    """The rows of a .png of 160 by 205 dots, four bytes a dot."""
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise NotACart('not a picture')
    at, packed, size = 8, b'', None
    while at + 8 <= len(data):
        n, what = struct.unpack('>I4s', data[at:at + 8])
        part = data[at + 8:at + 8 + n]
        if what == b'IHDR':
            w, h, depth, colour, _, _, lace = struct.unpack('>IIBBBBB', part)
            size = (w, h, depth, colour, lace)
        elif what == b'IDAT':
            packed += part
        elif what == b'IEND':
            break
        at += 12 + n
    if size != (160, 205, 8, 6, 0):
        raise NotACart('a picture, not a cart')
    raw = zlib.decompressobj().decompress(packed, 205 * 641)
    if len(raw) != 205 * 641:
        raise NotACart('the picture is damaged')
    out, before = bytearray(), bytearray(640)
    for y in range(205):
        how, line = raw[y * 641], bytearray(raw[y * 641 + 1:(y + 1) * 641])
        for x in range(640):
            a, b, c = line[x - 4] if x > 3 else 0, before[x], before[x - 4] if x > 3 else 0
            if how == 1:
                add = a
            elif how == 2:
                add = b
            elif how == 3:
                add = (a + b) // 2
            elif how == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                add = a if pa <= pb and pa <= pc else b if pb <= pc else c
            else:
                add = 0
            line[x] = (line[x] + add) & 255
        out += line
        before = line
    return out


_OLD = '\n 0123456789abcdefghijklmnopqrstuvwxyz!#%(){}[]<>+=/*:;.,~_'.encode()


def _code(b):
    """The game's program, out of the last part of a cart: plain, or packed in one of PICO-8's two ways."""
    out = bytearray()
    if b[:4] == b':c:\0':
        length, at = b[4] << 8 | b[5], 8
        while len(out) < length and at < len(b):
            x = b[at]
            at += 1
            if x == 0:
                out.append(b[at])
                at += 1
            elif x < 0x3c:
                out.append(_OLD[x - 1])
            else:
                y = b[at]
                at += 1
                back = (x - 0x3c) * 16 + (y & 15)
                if not 0 < back <= len(out):
                    raise NotACart('its program is damaged')
                for _ in range((y >> 4) + 2):
                    out.append(out[-back])
        return bytes(out[:length])
    if b[:4] != b'\0pxa':
        return b.split(b'\0')[0]
    length, size = b[4] << 8 | b[5], b[6] << 8 | b[7]
    bits, left = int.from_bytes(b[8:size], 'little'), max(0, size - 8) * 8
    order, at = list(range(256)), 0

    def take(n):
        nonlocal at
        if at + n > left:
            raise NotACart('its program is damaged')
        at += n
        return bits >> (at - n) & ((1 << n) - 1)
    while len(out) < length:
        if take(1):
            more = 0
            while take(1):
                more += 1
            i = take(4 + more) + (((1 << more) - 1) << 4)
            if i > 255:
                raise NotACart('its program is damaged')
            c = order.pop(i)
            order.insert(0, c)
            out.append(c)
            continue
        wide = 15 if not take(1) else 10 if not take(1) else 5
        back = take(wide) + 1
        if wide == 10 and back == 1:   # a piece that isn't packed
            while True:
                c = take(8)
                if not c:
                    break
                out.append(c)
            continue
        n = 3
        while True:
            x = take(3)
            n += x
            if x != 7:
                break
        if back > len(out):
            raise NotACart('its program is damaged')
        for _ in range(n):
            out.append(out[-back])
    return bytes(out[:length])


# PICO-8's own 256 letters, as a .p8 writes them
_LETTERS = (['\0', '¹', '²', '³', '⁴', '⁵', '⁶', '⁷', '⁸', '\t', '\n', 'ᵇ', 'ᶜ', '\r', 'ᵉ', 'ᶠ'] + list('▮■□⁙⁘‖◀▶「」¥•、。゛゜') + [chr(i) for i in range(32, 127)] + ['○'] +
            ['█', '▒', '🐱', '⬇️', '░', '✽', '●', '♥', '☉', '웃', '⌂', '⬅️', '😐', '♪', '🅾️', '◆', '…', '➡️', '★', '⧗', '⬆️', 'ˇ', '∧', '❎', '▤', '▥'] +
            list('あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんっゃゅょアイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンッャュョ◜◝'))
assert len(_LETTERS) == 256


def to_p8(data):
    """The .p8 that is in a .p8.png."""
    dots = _pixels(data)
    cart = bytes((dots[i + 3] & 3) << 6 | (dots[i] & 3) << 4 | (dots[i + 1] & 3) << 2 | dots[i + 2] & 3 for i in range(0, len(dots), 4))
    code = ''.join(_LETTERS[c] for c in _code(cart[0x4300:0x8000])).rstrip('\0')
    if not code.strip() and not any(cart[:0x4300]):
        raise NotACart('a picture without a game in it')
    swapped = lambda b: ''.join(f'{x & 15:x}{x >> 4:x}' for x in b)   # (dots: the left one first)
    plain = lambda b: b.hex()
    parts = []

    def part(name, lines, empty):
        while lines and lines[-1] == empty:   # (as PICO-8 does)
            lines.pop()
        if lines:
            parts.append(f'__{name}__\n' + '\n'.join(lines) + '\n')
    part('gfx', [swapped(cart[i:i + 64]) for i in range(0, 0x2000, 64)], '0' * 128)
    part('gff', [plain(cart[i:i + 128]) for i in range(0x3000, 0x3100, 128)], '0' * 256)
    part('map', [plain(cart[i:i + 128]) for i in range(0x2000, 0x3000, 128)], '0' * 256)
    sfx = []
    for i in range(0x3200, 0x4300, 68):
        notes = [cart[j] | cart[j + 1] << 8 for j in range(i, i + 64, 2)]
        sfx.append(cart[i + 64:i + 68].hex() + ''.join(f'{w & 63:02x}{(w >> 6 & 7) | (w >> 12 & 8):x}{w >> 9 & 7:x}{w >> 12 & 7:x}' for w in notes))
    part('sfx', sfx, None)
    music = [cart[i:i + 4] for i in range(0x3100, 0x3200, 4)]
    part('music', [f'{sum((b >> 7) << n for n, b in enumerate(m)):02x} ' + ''.join(f'{b & 127:02x}' for b in m) for m in music], None)
    return ('pico-8 cartridge // http://www.pico-8.com\n' + f'version {cart[0x8000]}\n__lua__\n' + code.rstrip('\n') + '\n' + ''.join(parts)).encode('utf-8')


# ------------------------------------------------------------------ what a cart says
_TIC_CODE = {5: False, 16: True}   # its program: as it is, or packed


def _tic_code(data):
    """The program of a TIC-80 cart, which is a row of parts, each with its size before it."""
    at, code, seen = 0, {}, 0
    while at + 4 <= len(data):
        what, n = data[at] & 31, data[at + 1] | data[at + 2] << 8
        bank = data[at] >> 5
        if what == 0 and n == 0 and not any(data[at:]):
            break   # (empty space at its end)
        if what in (5, 19) and n == 0:
            n = 65536   # (a full bank)
        if what > 20 or at + 4 + n > len(data):
            raise NotACart('not a TIC-80 cart, or not a whole one')
        if what in _TIC_CODE:
            code[bank] = (_TIC_CODE[what], data[at + 4:at + 4 + n])
        seen += 1
        at += 4 + n
    if not seen:
        raise NotACart('not a TIC-80 cart')
    out = b''
    for bank in sorted(code, reverse=True):
        packed, part = code[bank]
        if packed:
            try:
                part = zlib.decompressobj().decompress(part, 1 << 20)
            except zlib.error:
                part = b''
        out += part
    return out.decode('utf-8', 'replace')


_FIELD = re.compile(r'^\s*(?:--|//|#|;+|%)\s*(title|author)\s*:\s*(.+?)\s*$', I | re.M)
_LOADS = re.compile(r'\b(?:load|reload|cstore)\s*(?:\([^()"\']*)?\s*["\']([^"\'#\n]+?\.p8(?:\.png)?)["\']', I)
_INCLUDES = re.compile(r'^[ \t]*#include[ \t]+(\S+)', I | re.M)
NAMELESS = re.compile(r'^(\d+|cart(ridge)?\d*|[0-9a-f]{32})$', I)   # (as the sites give them)


def look(data, name):
    """What is known of a cart from what is in it: {Title, Author, Needs: names of other files, P8: what to keep}. NotACart says why it isn't one."""
    if kind_of(name) == 'TIC80':
        code, found = _tic_code(data), {}
        for k, v in _FIELD.findall(code[:4000]):
            found.setdefault(k.lower(), v)
        title = found.get('title', '')
        return {'Title': '' if title.lower() in ('game title', 'title') else title[:60], 'Author': found.get('author', '')[:60], 'Needs': [], 'P8': data}
    p8 = to_p8(data) if data[:4] == b'\x89PNG' else data[3:] if data[:3] == b'\xef\xbb\xbf' else data   # (emulators want nothing before its first word)
    text = p8.decode('utf-8', 'replace')
    if not re.match(r'pico-8 cartridge\b', text, I):
        raise NotACart('not a PICO-8 cart')
    code = re.split(r'^__(?:gfx|gff|map|sfx|music|label|meta:\w+)__\s*$', text.split('__lua__', 1)[-1], maxsplit=1, flags=re.M)[0]
    told = []
    for line in code.strip().split('\n')[:2]:
        m = re.match(r'^\s*--\s*(?:\[\[)?\s*([^\s\-=].*?)\s*(?:\]\])?\s*$', line)
        if not m:
            break
        told.append(m[1])
    return {'Title': told[0] if told and len(told[0]) <= 40 else '', 'Author': re.sub(r'^by\s*:?\s+', '', told[1], flags=I)[:60] if len(told) > 1 else '',
            'Needs': list(dict.fromkeys(_LOADS.findall(code) + _INCLUDES.findall(code))), 'P8': p8}


def title_of(name, seen):
    """What to call a cart no list knows: by its file, or by the title in it when the file has only a number."""
    t = re.sub(r'_+', ' ', stem(name)).strip()
    if NAMELESS.match(t):
        t = seen['Title'] or t
    else:
        m = re.match(r'^(.*[a-z].*)-\d{1,2}$', t, I)   # "picohaven-3": the site's number of the version
        t = m[1] if m and m[1] == m[1].lower() else t
    if not re.search(r'\s', t) and t == t.lower():
        t = re.sub(r'[-]+', ' ', t)
    t = re.sub(r'\s+', ' ', re.sub(r'[\[\](){}]', ' ', t)).strip()
    return t if t != t.lower() else re.sub(r"(^|[\s\-/])([a-z])", lambda m: m[1] + m[2].upper(), t)


# ------------------------------------------------------------------ files
def inside(path):
    """The carts in a .zip: [(number, name, size, crc)]."""
    with zipfile.ZipFile(path) as z:
        return [(n, i.filename, i.file_size, f'{i.CRC:08x}') for n, i in enumerate(z.infolist()) if FILE.search(i.filename) and not i.is_dir()]


def read(path, index=None):
    if index is None:
        with open(path, 'rb') as f:
            return f.read(BIG + 1)
    with zipfile.ZipFile(path) as z:
        return z.read(z.infolist()[index])


def picture_for(path, data):
    """Cover art for a cart without any: the picture a .p8.png is, or the one someone put beside it (or in a folder Imgs there); None."""
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return data
    d = os.path.dirname(path)
    for folder in (d, os.path.join(d, 'Imgs'), os.path.join(d, 'images'), os.path.join(d, 'media', 'box')):
        p = os.path.join(folder, stem(path) + '.png')
        try:
            if 0 < os.path.getsize(p) <= BIG:
                with open(p, 'rb') as f:
                    b = f.read()
                if b[:8] == b'\x89PNG\r\n\x1a\n':
                    return b
        except OSError:
            continue
    return None
