"""Better versions of games the collection already has, when acquired games are added (clean-roms and clean-discs --swap-better).

A copy is better when a full build would have picked it over the one in the collection: one the game database recognises over one
it doesn't, a released game over a prototype, your regions in their order, then the newest revision. The old file is never
deleted right away: it is moved to a folder next to the collection, "<collection> replaced", for 30 days (or for good: --keep-replaced).
"""
import json
import os
import re
import shutil
import time

from . import common as C
from . import rewind as RW
from .common import I


def replaced_folder():
    from .host import beside
    return beside(C.CURATED_ROOT, 'replaced')


# ------------------------------------------------------------------ how long the old ones stay
SEEN = '_when.json'   # in the replaced folder: {file: [size, time, the day it was first seen there]}
KEEP_FILE = os.path.join(C.USER_DIR, 'replaced.json')


def keeps_all():
    """Whether old versions stay for good (the Settings tab, rewind --keep-replaced)."""
    try:
        with open(KEEP_FILE, encoding='utf-8-sig') as f:
            return json.load(f).get('Keep') is True
    except FileNotFoundError:
        return False
    except (OSError, ValueError, AttributeError):
        return True   # (what was chosen can't be read: nothing goes)


def keep_all(on):
    C.mkdir(C.USER_DIR)
    with open(KEEP_FILE + '.part', 'w', encoding='utf-8') as f:
        json.dump({'Keep': bool(on)}, f)
    C.replace(KEEP_FILE + '.part', KEEP_FILE)


def _seen(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)}
    except (OSError, ValueError, AttributeError):
        return {}


def let_go(root, in_use=(), now=None):
    """Deletes what has been in the replaced folder for 30 days, counted from the first run that saw it there. in_use: files (within the
    folder the collection is in) that a run can still be taken back with. Returns (files, bytes) deleted."""
    from .host import beside
    top, now = beside(root, 'replaced'), time.time() if now is None else now
    if not os.path.isdir(top) or os.path.islink(top) or keeps_all():
        return 0, 0
    book = os.path.join(top, SEEN)
    old, new, gone, size, dirs = _seen(book), {}, 0, 0, []
    used = {x.lower() for x in in_use}
    for d, ds, fs in os.walk(top):
        ds[:] = [x for x in ds if not x.startswith('.new-') and os.path.realpath(os.path.join(d, x)) == os.path.join(os.path.realpath(d), x)]   # (never through a link)
        dirs += [os.path.join(d, x) for x in ds]
        for f in fs:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, top).replace(os.sep, '/')
            if rel == SEEN or rel == SEEN + '.part':
                continue
            try:
                st = os.stat(p)
                was = old.get(rel)
                first = was[2] if was and was[:2] == [st.st_size, st.st_mtime_ns] else now
                if first > now:   # (the clock was wrong then)
                    first = now
                new[rel] = [st.st_size, st.st_mtime_ns, first]
                if now - first > RW.DAYS * 86400 and os.path.relpath(p, os.path.dirname(top)).replace(os.sep, '/').lower() not in used:
                    os.remove(p)
                    del new[rel]
                    gone, size = gone + 1, size + st.st_size
            except OSError:
                continue
    for d in sorted(dirs, key=len, reverse=True) if gone else []:
        try:
            os.rmdir(d)   # (only when empty)
        except OSError:
            pass
    try:
        if new:
            with open(book + '.part', 'w', encoding='utf-8') as f:
                json.dump(new, f, ensure_ascii=False, indent=0)
            C.replace(book + '.part', book)
        elif os.path.exists(book):
            os.remove(book)
            os.rmdir(top)
    except OSError:
        pass
    return gone, size


def new_folder(out_dir):
    """Where a better version is made before the old one is touched: on the collection's drive, outside the collection."""
    d = os.path.join(replaced_folder(), f'.new-{os.getpid()}', os.path.basename(out_dir))
    C.mkdir(d)
    return d


def tidy():
    """Takes the folder for new files away, and the replaced folder itself when nothing was replaced."""
    top = replaced_folder()
    shutil.rmtree(os.path.join(top, f'.new-{os.getpid()}'), ignore_errors=True)
    try:
        os.rmdir(top)   # (only when empty)
    except OSError:
        pass


def exchange(out_dir, old_files, new_files):
    """Moves the old files (paths inside out_dir) to the replaced folder and puts the new ones [(made, final)] in their place.
    Undone completely when any step fails. Returns the folder the old files are in."""
    to = os.path.join(replaced_folder(), os.path.basename(out_dir))
    done = []
    try:
        for rel in old_files:
            src, dst = os.path.join(out_dir, rel), os.path.join(to, rel)
            if not os.path.isfile(src):
                continue
            base, ext = os.path.splitext(dst)
            n = 2
            while os.path.exists(dst):   # replaced before: every one is kept
                dst = f'{base} [{n}]{ext}'
                n += 1
            C.mkdir(os.path.dirname(dst))
            RW.moved(src, dst)
            os.rename(src, dst)
            done.append((src, dst))
        for made, final in new_files:
            if os.path.exists(final):
                raise FileExistsError(f'{final} is there already')
            os.rename(made, final)
            done.append((made, final))
    except OSError:
        for a, b in reversed(done):
            os.rename(b, a)
        raise
    from .badges import add, earn
    earn('upgrade')
    add('polish', 1, 50)
    return to


def move_art(out_dir, old, new):
    """The cover goes along when the game's name changes (names without their file type)."""
    a, b = (os.path.join(out_dir, 'Cover Art', x + '.png') for x in (old, new))
    if old.lower() != new.lower() and os.path.isfile(a) and not os.path.exists(b):
        try:
            os.rename(a, b)
        except OSError:
            pass


# ------------------------------------------------------------------ cartridges
def _old_candidate(r, by_name):
    """A folder report row as clean-roms sees a file: what its score is worked out from. None when it can't be told."""
    from . import clean_roms as R
    m = by_name.get(r.get('NoIntro') or '')
    if r.get('NoIntro') and not m:
        return None   # (renamed in a newer database)
    src = r.get('Source') or ''
    good = R.read_good_name(R.stem(R.leaf(src)), os.path.dirname(src))
    c = {'Source': src, 'Ext': '.zip', 'Match': m, 'Good': good}
    if m:
        c.update(Regions=m['Regions'], Proto=m['Proto'], Pirate=m['Pirate'], Revision=m['Revision'], Rerelease=m['Rerelease'])
    else:
        c.update(Regions=good['Regions'], Proto=good['Proto'], Pirate=good['Pirate'], Revision=0, Rerelease=False)
    c['Rank'], c['Class'] = C.region_index(c['Regions']), R.region_class(c['Regions'])
    return c


def _score(c):
    """clean-roms' score; the labels in a recognised file's own name count for nothing."""
    from . import clean_roms as R
    plain = {k: False for k in ('Patched', 'Pirate', 'Trained', 'Bad', 'Overdump', 'Alt', 'Verified')}
    return R.score(dict(c, Ext='.zip', Kind='', Good=plain if c['Match'] else c['Good']))


def why_better(new, old_row, by_name):
    """Why this run's pick is better than the collection's copy, in a few words; '' when it is not (or can't be told)."""
    from . import clean_roms as R
    old = _old_candidate(old_row, by_name)
    if not old:
        return ''
    was_translated = old_row.get('Action') == 'kept (translation)'
    if new.get('Translated'):
        t = new['Good']['Translation']
        if was_translated:
            o = old['Good'].get('Translation')
            if not o:
                return ''
            rank = lambda x: (bool(x['Complete']), R.trans_version(x['Text']))
            return 'a newer English translation' if rank(t) > rank(o) else ''
        return 'an English translation' if old['Match'] and old['Class'] not in ('USA', 'Europe') else ''
    m = new['Match']
    if not m or old['Match'] and old['Match']['Name'].lower() == m['Name'].lower():
        return ''
    if new['Proto'] and not old['Proto']:
        return ''
    if was_translated:
        return 'an official English version' if new['Class'] in ('USA', 'Europe') and R.in_english(new) and not new['Proto'] else ''
    if not old['Match']:
        if new['Pirate']:
            return ''
        bad = _score(old) >= 100000
        return 'the game database knows it; the old copy it does not' if bad or new['Rank'] <= old['Rank'] else ''
    if old['Proto'] and not new['Proto']:
        return 'the released game'
    if _score(new) >= _score(old):
        return ''
    if new['Rank'] < old['Rank']:
        return 'a region you prefer'
    return 'a newer revision' if new['Revision'] > old['Revision'] else 'the version your rules prefer'


# ------------------------------------------------------------------ discs
def why_better_disc(grp, old_rows, by_name, category_proto):
    """The same for a disc game: grp is all its discs here, old_rows the collection's rows for it."""
    from .clean_discs import region_hint
    from .clean_roms import leaf
    if any(c['How'] not in ('checksum', 'disc ID') for c in grp):
        return ''
    old = [by_name.get(r.get('NoIntro') or '') for r in old_rows]
    if any(r.get('NoIntro') and not e for r, e in zip(old_rows, old)) or any('(Translated)' in r['Output'] for r in old_rows):
        return ''
    known = [e for e in old if e]
    if len(grp) < len(old_rows) or not {e['Disc'] for e in known} <= {c['Disc'] for c in grp}:
        return ''   # (never fewer discs than there are now)
    new = min(grp, key=lambda c: c['Disc'])['Entry']
    if len(known) < len(old_rows):
        if category_proto(new):
            return ''
        hint = region_hint(leaf(old_rows[0].get('Source') or ''))
        order = C.region_index([{'usa': 'USA'}.get(hint, hint.title())]) if hint else 99
        return 'the game database knows it; the old copy it does not' if C.region_index(new['Regions']) <= order else ''
    was = min(known, key=lambda e: e['Disc'])
    by_name_only = any(re.match('identified by name', r.get('Reason') or '', I) for r in old_rows)
    a = (category_proto(new), C.region_index(new['Regions']), -new['Revision'], any(c['How'] != 'checksum' for c in grp))
    b = (category_proto(was), C.region_index(was['Regions']), -was['Revision'], by_name_only)
    if a >= b:
        return ''
    return 'the released game' if a[0] != b[0] else 'a region you prefer' if a[1] != b[1] else 'a newer revision' if a[2] != b[2] \
        else 'its checksum matches the game database; the old copy was only known by name'
