"""Updates a copy of the tools that came from a zip: downloads the same kind of zip, checks it, and swaps the new files in.

It only touches files the zip brings; your own files are never in it. While it works everything is in tools/roms/.update: the
download, the new files, and the old ones. plan.json is there while files are being swapped: when that is cut off (a power cut),
the next start puts the old files back (recover). It uses nothing else of the tools, as those may be half swapped by then."""

import filecmp
import hashlib
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
API = 'https://api.github.com/repos/StoryTyme/Big-Time-Phun/releases/tags/roms-v'
FROM = 'https://github.com/StoryTyme/Big-Time-Phun/releases/download/'
TOP = 'Kid-Boffos-ROM-Utilities/'


class Problem(Exception):
    """Why there is no update, in words for the user."""


class Cancelled(Exception):
    pass


def kind(root=ROOT):
    """Which of the zips this copy came from: '-windows', '-linux', '' (with the databases) or '-lite'."""
    if os.path.isdir(os.path.join(root, 'runtime', 'python', 'bin')):
        return '-linux'
    if os.path.isdir(os.path.join(root, 'runtime', 'python')):
        return '-windows'
    return '' if os.path.isdir(os.path.join(root, 'dat-seed')) else '-lite'


def from_git(root=ROOT):
    """A copy made with git (git updates that one, also where git isn't installed now)."""
    while True:
        if os.path.exists(os.path.join(root, '.git')):
            return True
        up = os.path.dirname(root)
        if up == root:
            return False
        root = up


def rest(e):
    """GitHub answers a limited number of questions an hour from one address. When that is what went wrong: the time to ask again, else 0."""
    if not isinstance(e, urllib.error.HTTPError) or e.code not in (403, 429):
        return 0
    try:
        if e.headers.get('Retry-After'):
            return time.time() + float(e.headers['Retry-After'])
        return float(e.headers.get('X-RateLimit-Reset') or 0) or time.time() + 3600
    except (AttributeError, TypeError, ValueError):
        return time.time() + 3600


def rest_text(until):
    return f"GitHub needs a break: it answers a limited number of questions an hour. Try again after {time.strftime('%I:%M %p', time.localtime(until + 60)).lstrip('0')}"


def package(version, which):
    """(address, size, sha256) of the zip of that version."""
    name = f'Kid-Boffos-ROM-Utilities-{version}{which}.zip'
    try:
        q = urllib.request.Request(API + version, headers={'User-Agent': 'romtools', 'Accept': 'application/vnd.github+json'})
        with urllib.request.urlopen(q, timeout=15) as f:
            a = next((a for a in json.load(f)['assets'] if a['name'] == name), None)
        if a is None:
            raise Problem(f'{name} is not on the download page')
        url, size, digest = a['browser_download_url'], int(a['size']), str(a.get('digest') or '')
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Problem(rest_text(rest(e)) if rest(e) else 'GitHub did not answer') from None
    if not url.startswith(FROM) or not re.fullmatch('sha256:[0-9a-f]{64}', digest):
        raise Problem('GitHub gives no checksum for the download, so it can\'t be checked')
    return url, size, digest[7:]


def clear(folder):
    """Deletes it, read-only files too; what is in use stays."""
    for b, _, fs in os.walk(folder):
        for f in fs:
            try:
                os.chmod(os.path.join(b, f), 0o666)
            except OSError:
                pass
    shutil.rmtree(folder, ignore_errors=True)


def work_folder(root):
    """An empty .update folder. Another window that is updating right now keeps its own."""
    work = os.path.join(root, '.update')
    if os.path.isdir(work):
        busy = os.path.join(work, 'package.zip')
        if os.path.exists(busy) and time.time() - os.path.getmtime(busy) < 120:
            raise Problem('another window is updating these tools')
        clear(work)
    try:
        os.makedirs(work, exist_ok=True)
    except OSError as e:
        raise Problem(f"the tools' folder can't be written to ({e.strerror})") from None
    if os.listdir(work):
        raise Problem('files of the last update are still in use. Close the other windows of these tools first')
    return work


def fetch(url, size, digest, path, step):
    """Downloads to path. step(bytes so far) is called along the way, and may raise Cancelled."""
    h, got = hashlib.sha256(), 0
    try:
        q = urllib.request.Request(url, headers={'User-Agent': 'romtools'})
        with urllib.request.urlopen(q, timeout=30) as f, open(path, 'wb') as out:
            while True:
                b = f.read(1 << 18)
                if not b:
                    break
                got += len(b)
                if got > size:
                    break
                h.update(b)
                out.write(b)
                step(got)
    except OSError as e:
        raise Problem(f'the download stopped ({getattr(e, "strerror", None) or e})') from None
    if got != size or h.hexdigest() != digest:
        raise Problem('the download arrived damaged')


def unpack(path, to, version):
    """The new files, in the folder to."""
    try:
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                rel = i.filename[len(TOP):]
                if not i.filename.startswith(TOP) or re.search(r'[\\:]|(^|/)\.\.?(/|$)|^/', rel):
                    raise Problem('the download is not a zip of these tools')
                if not rel or i.is_dir():
                    continue
                p = os.path.join(to, *rel.split('/'))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with z.open(i) as f, open(p, 'wb') as out:
                    shutil.copyfileobj(f, out)
                if os.name != 'nt' and i.external_attr >> 16 & 0o111:
                    os.chmod(p, 0o755)
        with open(os.path.join(to, 'VERSION'), encoding='utf-8-sig') as f:
            if f.readline().strip() != version:
                raise Problem('the download is another version')
        if not os.path.exists(os.path.join(to, 'python', 'romtools', 'gui.py')):
            raise Problem('the download is not complete')
    except (OSError, zipfile.BadZipFile, RuntimeError) as e:
        raise Problem(f'the download could not be unpacked ({e})') from None


def put(src, dst, work):
    """src becomes dst. A program that is running can't be replaced on Windows, but it can be moved out of the way."""
    for wait in (0, 0.2, 0.5):   # (a virus scanner may hold a new file for a moment)
        time.sleep(wait)
        try:
            return os.replace(src, dst)
        except OSError as e:
            why = e
        if os.path.exists(dst):
            used = os.path.join(work, 'used')
            os.makedirs(used, exist_ok=True)
            aside = os.path.join(used, f'{len(os.listdir(used))} {os.path.basename(dst)}')
            try:
                os.rename(dst, aside)
            except OSError as e:
                why = e
                continue
            try:
                return os.replace(src, dst)
            except OSError as e:
                why = e
                os.rename(aside, dst)
    raise why


def save(path, data):
    with open(path + '.new', 'w', encoding='utf-8') as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + '.new', path)


def files_in(folder):
    return sorted(os.path.relpath(os.path.join(b, f), folder) for b, _, fs in os.walk(folder) for f in fs)


def swap(root, work, old, new):
    """The files in .update/new take their places. All of them, or none: on an error the old ones come back."""
    src, keep = os.path.join(work, 'new'), os.path.join(work, 'old')
    todo = [r for r in files_in(src) if not (os.path.isfile(os.path.join(root, r)) and filecmp.cmp(os.path.join(src, r), os.path.join(root, r), False))]
    todo.sort(key=lambda r: r == 'VERSION')   # (the version last)
    had = [r for r in todo if os.path.lexists(os.path.join(root, r))]
    try:
        for r in had:
            os.makedirs(os.path.dirname(os.path.join(keep, r)), exist_ok=True)
            shutil.copy2(os.path.join(root, r), os.path.join(keep, r))
        save(os.path.join(work, 'plan.json'), {'Had': had, 'Added': [r for r in todo if r not in had]})
    except OSError as e:
        raise Problem(f'the old files could not be kept ({e.strerror or e})') from None
    try:
        for r in todo:
            dst = os.path.join(root, r)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if r in had and os.name != 'nt':
                shutil.copymode(dst, os.path.join(src, r))
            put(os.path.join(src, r), dst, work)
        save(os.path.join(work, 'done.json'), {'From': old, 'To': new})
        os.remove(os.path.join(work, 'plan.json'))
    except OSError as e:
        try:
            put_back(root, work)
        except OSError:
            raise Problem(f'a file could not be replaced ({e}), and not every old one could be put back. Start the tools again: '
                          'they try once more. If that fails, unzip the new version over this folder') from None
        raise Problem(f'a file could not be replaced ({e})') from None


def put_back(root, work):
    """The old files return, and the added ones go."""
    with open(os.path.join(work, 'plan.json'), encoding='utf-8') as f:
        plan = json.load(f)
    for r in plan['Had']:
        old, dst = os.path.join(work, 'old', r), os.path.join(root, r)
        if not (os.path.isfile(dst) and filecmp.cmp(old, dst, False)):
            shutil.copy2(old, old + '.back')
            put(old + '.back', dst, work)
    for r in plan['Added']:
        if os.path.exists(os.path.join(root, r)):
            os.chmod(os.path.join(root, r), 0o666)
            os.remove(os.path.join(root, r))
    for n in ('done.json', 'plan.json'):
        if os.path.exists(os.path.join(work, n)):
            os.remove(os.path.join(work, n))


def recover(root=ROOT):
    """At every start: finishes what a cut off update left."""
    work = os.path.join(root, '.update')
    plan = os.path.join(work, 'plan.json')
    try:
        while os.path.exists(plan) and 0 <= time.time() - os.path.getmtime(plan) < 20:
            time.sleep(0.3)   # another window is swapping them this moment
        if os.path.exists(plan):
            put_back(root, work)
            clear(work)
    except (OSError, ValueError, KeyError):
        return   # (the next start tries again)
    retire(root)


def retire(root=ROOT):
    """In a copy from a zip: the PowerShell scripts of the versions before 2.0.0 go, as an update only adds and replaces files. Only the
    ones that are just as they were shipped (retired.txt): a script you changed, or a file of your own, stays."""
    folder = os.path.join(root, 'powershell')
    if not os.path.isdir(folder) or os.path.islink(folder) or from_git(root):
        return
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'retired.txt'), encoding='ascii') as f:
            known = {n: sums.split() for n, _, sums in (line.strip().partition(' ') for line in f if not line.startswith('#'))}
        for n in os.listdir(folder):
            path = os.path.join(folder, n)
            if 'powershell/' + n in known and os.path.isfile(path) and not os.path.islink(path):
                with open(path, 'rb') as f:
                    same = hashlib.sha256(f.read().replace(b'\r\n', b'\n')).hexdigest()[:16] in known['powershell/' + n]
                if same:
                    os.chmod(path, 0o666)
                    os.remove(path)
        if not os.listdir(folder):
            os.rmdir(folder)
    except OSError:
        pass   # (in use, or not allowed: they do no harm)


def finished(root=ROOT):
    """After an update: (old version, new version), once. Also clears what it left, when no window uses that any more."""
    work = os.path.join(root, '.update')
    mark = os.path.join(work, 'done.json')
    try:
        if os.path.exists(os.path.join(work, 'plan.json')):
            return None
        with open(mark, encoding='utf-8') as f:
            d = json.load(f)
        told = d.get('Told')
        save(mark, dict(d, Told=True))
        for n in os.listdir(work):
            if n != 'done.json':
                clear(os.path.join(work, n))
        if os.listdir(work) == ['done.json']:
            clear(work)
        return None if told else (d['From'], d['To'])
    except (OSError, ValueError, KeyError):
        return None


def update(old, new, step, root=ROOT):
    """The whole update. step(text) says how far it is, and may raise Cancelled (not any more once files are swapped)."""
    step('Looking up the download...')
    url, size, digest = package(new, kind(root))
    work = work_folder(root)
    path = os.path.join(work, 'package.zip')
    try:
        fetch(url, size, digest, path, lambda n: step(f'Downloading version {new}: {n / 1e6:.0f} of {size / 1e6:.0f} MB'))
        step('Unpacking...')
        unpack(path, os.path.join(work, 'new'), new)
        step('Putting the new files in place...')
        os.remove(path)
        swap(root, work, old, new)
    except OSError as e:
        clear(work)
        raise Problem(str(e)) from None
    except (Problem, Cancelled):
        if not os.path.exists(os.path.join(work, 'plan.json')):
            clear(work)
        raise
