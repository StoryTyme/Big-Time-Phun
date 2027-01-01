"""Cold storage in a .boffo file (boffo.py says what that is): packing, adding, checking, and getting files out again."""
import json
import os
import re
import shutil
import subprocess
import tempfile

from . import boffo as B
from . import common as C
from . import cold_storage as CS
from .common import I, say, warn

OWN = '_boffo/'   # our own folder in the archive: slimmed parts, the recipe, the unpacker
OPENED = re.compile(r'\.(7z|zip|rar)$', I)
SPARE = 1 << 30
README = """This is a .boffo file: a 7z in which the disc images were slimmed first.
The easy way to get your files out: the window of Kid-Boffo's ROM Utilities, Add games tab, Cold storage..., Get games out of a .boffo...

Without them:
 1. Unpack all of it with 7-Zip (7-zip.org). If it doesn't know the name, rename Games.boffo to Games.7z first.
 2. Install Python (python.org), and run this in the folder it was unpacked to:   python _boffo/unboffo.py
That puts every disc image together again and checks it. How it works is written at the top of unboffo.py.
"""


def is_boffo(path):
    return bool(re.search(r'\.boffo(\.new|\.part)?$', path, I))


def lp(p):
    from .tidy import lp as long
    return long(p)


def recipe(archive, seven, real=None):
    """{'Files', 'Opened'} of an archive."""
    if real is not None and B.RECIPE not in real:
        return {'Files': [], 'Opened': []}
    r = subprocess.run([seven, 'x', '-so', '-spd', '-p-', archive, B.RECIPE.replace('/', os.sep)], stdin=subprocess.DEVNULL, capture_output=True, creationflags=0x08000000 if C.IS_WINDOWS else 0)
    try:
        d = json.loads(r.stdout.decode('utf-8'))
        if d['Version'] > 1:
            raise RuntimeError(f'{archive} was made by a newer version of these tools: update them first')
        return {'Files': d['Files'], 'Opened': d.get('Opened') or []}
    except (ValueError, KeyError, TypeError) as e:
        raise RuntimeError(f'{archive}: its recipe could not be read ({e})')


def _key(name):
    return name.replace('\\', '/').lower()


def listing(archive, real, seven):
    """The files somebody gets out of it, as cold_storage.list_archive gives them. real: what the 7z itself holds."""
    out = {k: v for k, v in real.items() if not k.startswith(OWN)}
    for e in recipe(archive, seven, real)['Files']:
        out[_key(e['Name'])] = (e['Name'], e['CRC'], e['Size'])
    return out


def opened(archive, seven):
    """The packed games that were opened when they went in: {name in lower case: (name, crc, size)}."""
    return {_key(o['Name']): (o['Name'], o['CRC'], o['Size']) for o in recipe(archive, seven, CS.list_real(archive, seven))['Opened']}


# ------------------------------------------------------------------ packing
def workplace(need, beside):
    """Where to slim: the first of the usual places with enough room, else the one with the most."""
    best = (-1, '')
    for d in [C.WORK_ROOT, tempfile.gettempdir(), beside]:
        while d and not os.path.isdir(d) and os.path.dirname(d) != d:
            d = os.path.dirname(d)
        if d and os.path.isdir(d):
            free = shutil.disk_usage(d).free
            if free > need + SPARE:
                return d
            best = max(best, (free, d))
    return best[1]


def _guess(paths):
    """About how small these files get in the archive: some pieces of each are packed. On the safe side, as what repeats far apart isn't seen."""
    import lzma
    size = 0.0
    for p, sound in paths:
        n, piece = os.path.getsize(p), 1 << 20
        with open(p, 'rb') as f:
            at = range(0, n, piece * 24) if n > piece * 24 else range(0, n, piece)
            some = got = 0
            for x in at:
                f.seek(x)
                b = f.read(piece)
                some += len(b)
                got += len(lzma.compress(b, lzma.FORMAT_RAW, filters=[dict({'id': lzma.FILTER_LZMA2, 'preset': 6}, **({'lc': 0, 'lp': 0, 'pb': 0} if sound else {}))]))
        size += got * n / some if some else 0
    return size


def _open_up(f, stage, seven, used):
    """Opens a packed disc game: its files, as files of ours in stage, or None when it is better left as it is."""
    from . import tidy
    inside = tidy.Look(stage, seven).listing(f['Path'])
    if not inside or not any(n >= B.LEAST and B.IMAGES.search(name) for name, _, n in inside) or not all(B.safe(x[0]) for x in inside) or any(x[1] == -1 and x[2] for x in inside):
        return None
    total = sum(x[2] for x in inside)
    if shutil.disk_usage(stage).free < total * 2 + SPARE:
        return 'room'
    name = f['Name'].replace('\\', '/')
    base = OPENED.sub('', name)
    tops = {x[0].replace('\\', '/').split('/')[0].lower() for x in inside}
    strip = len(tops) == 1 and tops == {base.rsplit('/', 1)[-1].lower()} and all('/' in x[0].replace('\\', '/') for x in inside)   # (it has its own folder already)
    folder, k = base, 1
    while any(u == folder.lower() or u.startswith(folder.lower() + '/') for u in used):
        k += 1
        folder = f'{base} ({k})'
    tmp = os.path.join(stage, '_boffo-open', str(len(os.listdir(os.path.join(stage, '_boffo-open')))))
    said = tidy.unpack(f['Path'], tmp, seven)
    out = []
    for n, crc, size in inside:
        p = lp(os.path.join(tmp, n.replace('/', os.sep)))
        rel = n.replace('\\', '/')
        if said or not os.path.isfile(p) or os.path.getsize(p) != size or CS._crc(p) != crc:
            shutil.rmtree(lp(tmp), ignore_errors=True)
            return None
        out.append({'Path': p, 'Name': folder + '/' + (rel.split('/', 1)[1] if strip else rel), 'Size': size, 'Crc': crc, 'Mine': True})
    if len({x['Name'].lower() for x in out}) < len(out):
        shutil.rmtree(lp(tmp), ignore_errors=True)
        return None
    return out, tmp


def prepare(files, stage, seven, used, ours=False):
    """Slims what can be slimmed, into stage/_boffo. files: [{'Path', 'Name', 'Size', 'Crc'}], used: names in the archive, in lower case.
    ours: the files are in our own work folder, so an image that was slimmed can go. Returns (the files that go in as they are, the lines
    for the recipe, the packed games that were opened)."""
    from . import tidy
    used = set(used) | {_key(f['Name']) for f in files}
    plain, lines, opens, tight, before, after = [], [], [], 0, 0, 0
    images = [f for f in files if f['Size'] >= B.LEAST and B.IMAGES.search(f['Name']) or OPENED.search(f['Name']) and not tidy.VOLUME.match(f['Name'])]
    prog = CS.Progress('Slimming', sum(f['Size'] for f in images))
    os.makedirs(os.path.join(stage, '_boffo-open'), exist_ok=True)

    def one(f):
        """The line for the recipe, or None."""
        nonlocal tight, before, after
        if not B.IMAGES.search(f['Name']) or f['Size'] < B.LEAST:
            return None
        if shutil.disk_usage(stage).free < f['Size'] + SPARE:
            tight += 1
            return None
        name = f['Name'].replace('\\', '/')
        parts = {'Slim': OWN + 'slim/' + name, 'Sound': OWN + 'sound/' + name}
        at = {k: lp(os.path.join(stage, *v.split('/'))) for k, v in parts.items()}
        for p in at.values():
            os.makedirs(os.path.dirname(p), exist_ok=True)
        e = B.slim(f['Path'], at['Slim'], at['Sound'])
        if e and e['CRC'] == f['Crc'] and e['Size'] == f['Size']:
            e = dict({'Name': name}, **e)
            for k, p in at.items():
                size = os.path.getsize(p)
                e[k], e[k + 'CRC'] = (parts[k], CS._crc(p)) if size else ('', 0)
            if B.rebuild(e, stage):   # (put together again and compared, before anything counts on it)
                before += f['Size']
                after += sum(map(os.path.getsize, at.values()))
                for k, p in at.items():
                    if not e[k]:
                        os.remove(p)
                if ours or f.get('Mine'):
                    os.remove(f['Path'])
                return e
            warn(f'{name} did not come back the same, so it is packed as it is')
        for p in at.values():
            if os.path.exists(p):
                os.remove(p)
        return None
    look_at = {id(f) for f in images}
    for f in files:
        if id(f) in look_at and OPENED.search(f['Name']):
            got = _open_up(f, stage, seven, used)
            if got == 'room':
                tight += 1
            elif got:
                inner, tmp = got
                was = before, after
                mine = [(x, one(x)) for x in inner]
                made = [(lp(os.path.join(stage, *e[k].split('/'))), k == 'Sound') for _, e in mine if e for k in ('Slim', 'Sound') if e[k]]
                try:
                    less = bool(made) and _guess(made + [(x['Path'], False) for x, e in mine if not e]) < f['Size'] * 0.98
                except ImportError:   # (a Python without lzma)
                    less = bool(made)
                if less:
                    used |= {_key(x['Name']) for x in inner}
                    lines += [e for _, e in mine if e]
                    plain += [x for x, e in mine if not e]
                    opens.append({'Name': f['Name'].replace('\\', '/'), 'Size': f['Size'], 'CRC': f['Crc'], 'Files': [x['Name'] for x in inner]})
                    if ours:
                        os.remove(f['Path'])
                    prog.add(f['Size'])
                    continue
                for p, _ in made:   # (nothing to gain: the game stays packed, as it is)
                    os.remove(p)
                before, after = was
                shutil.rmtree(lp(tmp), ignore_errors=True)
            plain.append(f)
        else:
            e = one(f)
            if e:
                lines.append(e)
            else:
                plain.append(f)
        if id(f) in look_at:
            prog.add(f['Size'])
    if lines:
        say(f'  Slimmed {len(lines):,} disc images: {CS.size(before)} became {CS.size(after)} before packing' + (f'; {len(opens):,} packed games were opened for it' if opens else ''))
    if tight:
        warn(f'{tight:,} are packed without slimming: there is not enough free space to work in {stage}')
    return plain, lines, opens


def _pack(archive, names, stage, seven, what, how):
    lst = os.path.join(stage, '.names')
    with open(lst, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(n.replace('/', os.sep) for n in names) + '\n')
    code, out = CS._run7(seven, ['a', '-t7z', '-mx=9'] + how + ['-bso0', '-bsp1', '-spd', '-y', '-scsUTF-8', archive, '@.names'], what, stage)
    if code:
        raise RuntimeError(f'7-Zip stopped with code {code}: {out[-600:]}')


def finish(archive, lines, opens, stage, seven, old):
    """Adds the slimmed parts, then the recipe: last, so that a run stopped half way leaves an archive that is as good as it was."""
    gb = CS._memory() >> 30
    size, cores = '256m' if gb >= 15 else '64m', '-mmt=4' if gb >= 15 else '-mmt=2'
    slims, sounds = ([e[k] for e in lines if e[k]] for k in ('Slim', 'Sound'))
    if slims:
        _pack(archive, sorted(slims, key=str.lower), stage, seven, 'Packing', [f'-md={size}', '-mfb=273', '-ms=on', cores])
    if sounds:   # (small numbers that say nothing about their neighbours: these settings suit them)
        _pack(archive, sorted(sounds, key=str.lower), stage, seven, 'Packing music', ['-m0=LZMA2:d=64m:fb=273:lc=0:lp=0:pb=0', '-ms=on', cores])
    new = {_key(x['Name']) for x in lines}
    d = {'Version': 1, 'Files': [e for e in old['Files'] if _key(e['Name']) not in new] + lines, 'Opened': old['Opened'] + opens}
    own = os.path.join(stage, '_boffo')
    os.makedirs(own, exist_ok=True)
    with open(os.path.join(own, 'recipe.json'), 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(own, 'READ ME.txt'), 'w', encoding='utf-8') as f:
        f.write(README)
    shutil.copyfile(B.__file__, os.path.join(own, 'unboffo.py'))
    _pack(archive, [OWN + x for x in ('recipe.json', 'READ ME.txt', 'unboffo.py')], stage, seven, '', ['-md=16m', '-ms=off'])


def write(archive, files, notes, seven):
    """As cold_storage.write_7z. files have 'Root' and 'Top' too."""
    exists = os.path.exists(archive)
    real = CS.list_real(archive, seven) if exists else {}
    old = recipe(archive, seven, real) if exists else {'Files': [], 'Opened': []}
    need = sum(f['Size'] for f in files if B.IMAGES.search(f['Name']) or OPENED.search(f['Name']))
    stage = tempfile.mkdtemp(prefix='romtools-boffo-', dir=workplace(need, os.path.dirname(archive)))
    CS._mark({'Archive': archive, 'Stage': stage})
    target = archive if exists else archive + '.part'
    try:
        used = {k for k in real if not k.startswith(OWN)} | {_key(e['Name']) for e in old['Files']}
        plain, lines, opens = prepare(files, stage, seven, used)
        home = os.path.join(stage, 'plain')
        for f in plain:
            if f.get('Mine'):   # (out of an opened game: under its new name, in a folder of its own that takes the place of the acquired one)
                top, rest = f['Name'].split('/', 1)
                p = lp(os.path.join(home, top, rest.replace('/', os.sep)))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                os.replace(f['Path'], p)
                f.update(Path=p, Root=os.path.join(home, top), Top=top)
        if opens:
            notes = notes + [(f"_Opened {os.path.basename(stage)[-8:]}.txt", 'These packed disc games were opened, so that their images could be slimmed. What was in them is here, in a folder with the '
                              'same name;\nthe packed file itself is not.\n\n' + ''.join(o['Name'] + '\n' for o in opens))]
        if plain:
            CS.write_7z(target, plain, notes, seven)
        elif notes:
            for name, text in notes:
                with open(os.path.join(stage, name), 'w', encoding='utf-8') as f:
                    f.write(text)
            _pack(target, [x[0] for x in notes], stage, seven, '', [])
        finish(target, lines, opens, stage, seven, old)
        if not exists:
            os.replace(target, archive)
    finally:
        shutil.rmtree(lp(stage), ignore_errors=True)


def pack_stage(archive, files, stage, seven, used):
    """For tidying up: files are in stage, under their names. Slims them there. Returns the files that go in as they are, and what finish needs."""
    plain, lines, opens = prepare(files, stage, seven, used, ours=True)
    for f in plain:
        if f.get('Mine'):
            p = lp(os.path.join(stage, f['Name'].replace('/', os.sep)))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            os.replace(f['Path'], p)
            f.update(Path=p, Name=f['Name'].replace('/', os.sep))
    shutil.rmtree(lp(os.path.join(stage, '_boffo-open')), ignore_errors=True)
    return plain, lines, opens


# ------------------------------------------------------------------ checking, and getting out
def check(archive, wanted, seven):
    """As cold_storage.check. A slimmed image was put together and compared before it was packed; here its parts are read back."""
    real = CS.list_real(archive, seven)
    r = recipe(archive, seven, real)
    lines, opens = {_key(e['Name']): e for e in r['Files']}, {_key(o['Name']): o for o in r['Opened']}
    names = []

    def there(name, crc=None, size=None):
        k = _key(name)
        same = lambda c, z: crc is None or (c, z) == (crc, size)
        if k in lines and same(lines[k]['CRC'], lines[k]['Size']):
            e = lines[k]
            parts = [(e[p], e[p + 'CRC']) for p in ('Slim', 'Sound') if e[p]]
            names.extend(real[_key(p)][0] for p, _ in parts if _key(p) in real)
            return all((real.get(_key(p)) or (0, None))[1] == c for p, c in parts)
        if k in real and same(*real[k][1:]):
            names.append(real[k][0])
            return True
        return k in opens and same(opens[k]['CRC'], opens[k]['Size']) and all([there(x) for x in opens[k]['Files']])
    bad = [n for n, crc, size in wanted if not there(n, crc, size)]
    with tempfile.TemporaryDirectory(prefix='romtools-cold-') as d:
        lst = os.path.join(d, 'files')
        with open(lst, 'w', encoding='utf-8', newline='\n') as h:
            h.write('\n'.join(dict.fromkeys(names)) + '\n')
        code, out = CS._run7(seven, ['t', '-bso0', '-bsp1', '-spd', '-y', '-p-', '-scsUTF-8', archive, '@' + lst], 'Checking') if names else (0, '')
    if code:
        bad.append(f'7-Zip: {out[-400:]}')
    return bad


def take_out(archive, names, folder, seven, what='Unpacking'):
    """Gets files out of a .boffo into a folder of ours: {name: path}. What does not come back right is left out, with a warning."""
    real = CS.list_real(archive, seven)
    lines = {_key(e['Name']): e for e in recipe(archive, seven, real)['Files']}
    want = []
    for n in names:
        e = lines.get(_key(n))
        want += [real[_key(e[p])][0] for p in ('Slim', 'Sound') if e[p] and _key(e[p]) in real] if e else [real[_key(n)][0]] if _key(n) in real else []
    os.makedirs(lp(folder), exist_ok=True)
    lst = folder + '.txt'
    with open(lst, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(want) + '\n')
    try:
        code, out = CS._run7(seven, ['x', '-bso0', '-bsp1', '-spd', '-y', '-p-', '-scsUTF-8', '-o' + lp(folder), archive, '@' + lst], what)
    finally:
        os.remove(lst)
    if code:
        warn(f'Not everything could be taken out of {archive}: {out[-300:]}')
    at = {}
    prog = CS.Progress('Putting together', sum(lines[_key(n)]['Size'] for n in names if _key(n) in lines))
    for n in names:
        e = lines.get(_key(n))
        to = lp(os.path.join(folder, n.replace('\\', '/').replace('/', os.sep)))
        if e:
            try:
                if not B.safe(e['Name']):
                    raise ValueError('its name leads out of the folder')
                os.makedirs(os.path.dirname(to), exist_ok=True)
                if not B.rebuild(e, lp(folder), to):
                    raise ValueError('it is not the same as it was')
            except (OSError, ValueError, KeyError) as x:
                warn(f'{n} did not come back right: {x}')
                if os.path.exists(to):
                    os.remove(to)
                continue
            for p in ('Slim', 'Sound'):
                if e[p]:
                    os.remove(lp(os.path.join(folder, e[p].replace('/', os.sep))))
            prog.add(e['Size'])
        if os.path.exists(to):
            at[n] = to
    shutil.rmtree(lp(os.path.join(folder, '_boffo')), ignore_errors=True)
    return at


def pick(have, find):
    """The files with find in their name; of a disc game all that is in its folder."""
    some = {v for v in have.values() if find.lower() in _key(v[0])}
    if find:
        discs = [_key(v[0]) for v in some if B.IMAGES.search(v[0]) or re.search(r'\.(cue|gdi|ccd|mds)$', v[0], I)]
        folders = {d.rsplit('/', 1)[0] for d in discs if d.count('/') > 1 and find.lower() in d.rsplit('/', 2)[-2]}   # (a folder of its own: it has the name too)
        some |= {v for k, v in have.items() if k.rsplit('/', 1)[0] in folders}
    return sorted(some)


def unpack(archive, to, find=''):
    """The command: gets all files out, or those with find in their name, into the folder to. Nothing there is replaced."""
    seven = C.seven_zip()
    if not seven:
        raise SystemExit('This needs 7-Zip, and it is not installed (www.7-zip.org).')
    if not is_boffo(archive) or not os.path.isfile(archive):
        raise SystemExit(f'Not a .boffo that is there: {archive}')
    try:
        have = CS.list_archive(archive, seven)
    except RuntimeError as e:
        raise SystemExit(str(e))
    some = pick(have, find)
    if not some:
        raise SystemExit(f'Nothing in it has "{find}" in its name.' if find else 'There is nothing in it.')
    total = sum(v[2] for v in some)
    C.mkdir(to)
    if shutil.disk_usage(to).free < total * 2 + (SPARE >> 2):
        raise SystemExit(f'Not enough free space in {to}: {CS.size(total)} of files, and as much again while it works.')
    say(f'{len(some):,} files, {CS.size(total)}: from {archive} to {to}')
    work = tempfile.mkdtemp(prefix='romtools-boffo-', dir=to)
    try:
        at = take_out(archive, [v[0] for v in some], os.path.join(work, 'out'), seven)
        there = 0
        for n, p in at.items():
            q = lp(os.path.join(to, n.replace('\\', '/').replace('/', os.sep)))
            if os.path.exists(q):
                there += 1
                continue
            os.makedirs(os.path.dirname(q), exist_ok=True)
            os.rename(p, q)
    finally:
        shutil.rmtree(lp(work), ignore_errors=True)
    if there:
        warn(f'{there:,} were there already, so they were left alone')
    if len(at) < len(some):
        say(f'{C.many(len(some) - len(at), "file")} did not come out right (see above).')
        return 1
    say(f'Done: all {len(some):,} files are out and match.')
    return 0
