"""dat-seed: refreshes the copy of the game databases (and the LaunchBox ratings top-games uses) shipped with the tools (tools/roms/dat-seed), so a
first run works without internet (the Python port of Update-DatSeed.ps1).

  --check         exit 1 if dat-seed has changes git hasn't committed (for a pre-push hook)
  --install-hook  install that check as the repository's pre-push hook
"""

import argparse
import datetime as dt
import hashlib
import os
import re
import shutil
import subprocess

from . import common as C
from .common import say, warn
from .clean_roms import sort_key

MARK = '# installed by tools/roms/powershell/Update-DatSeed.ps1 -InstallHook'
# ours, also from before the scripts moved to tools/roms/powershell
OURS = re.compile(r'# installed by tools/roms/(powershell/)?Update-DatSeed\.ps1 -InstallHook')


def git(*args):
    # (in a hook git sets GIT_DIR, and in a second working copy that would point it at the wrong folder)
    env = {k: v for k, v in os.environ.items() if k not in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_PREFIX')}
    return subprocess.run(['git'] + list(args), capture_output=True, text=True, env=env)


def install_hook():
    here = os.path.dirname(os.path.abspath(__file__))
    r = git('-C', here, 'rev-parse', '--git-path', 'hooks')
    if r.returncode or not r.stdout.strip():
        raise SystemExit(f'{here} is not in a git clone.')
    hooks = r.stdout.strip()
    if not os.path.isabs(hooks):
        hooks = os.path.abspath(os.path.join(here, hooks))
    hook = os.path.join(hooks, 'pre-push')
    if os.path.exists(hook) and not OURS.search(open(hook, encoding='utf-8', errors='replace').read()):
        warn(f"{hook} exists and isn't ours; left alone. Add this line to it yourself:")
        say('  python3 tools/roms/python/romtools.py dat-seed --check || exit 1')
        return 1
    # the same check either way: Windows PowerShell where there is one, else Python
    text = f"""#!/bin/sh
{MARK}
# Before a push: make sure the databases shipped with the tools are current and committed.
ps="$SYSTEMROOT/System32/WindowsPowerShell/v1.0/powershell.exe"
if [ -x "$ps" ]; then
  "$ps" -NoProfile -ExecutionPolicy Bypass -File "tools/roms/powershell/Update-DatSeed.ps1" -Check || exit 1
else
  py=$(command -v python3 || command -v python) || exit 0
  "$py" tools/roms/python/romtools.py dat-seed --check || exit 1
fi
"""
    C.mkdir(hooks)
    with open(hook, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    try:
        os.chmod(hook, 0o755)
    except OSError:
        pass
    say(f'Installed {hook}. Every git push now checks tools/roms/dat-seed first.')
    return 0


def sha1(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def same_file(a, b):
    return os.path.exists(b) and os.path.getsize(a) == os.path.getsize(b) and sha1(a) == sha1(b)


def add_parser(sub):
    p = sub.add_parser('dat-seed', help='Refresh the databases shipped with the tools (for use without internet).',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--check', action='store_true', help="Exit 1 if dat-seed has uncommitted changes.")
    p.add_argument('--install-hook', action='store_true', help='Install the check as the pre-push hook.')
    p.add_argument('--dat-path', help='Where the downloaded databases are (default: the remembered folder).')
    p.set_defaults(func=run, max_age_days=30, refresh_dats=False, extra_dat=[], extra_dat_file=None)
    return p


def run(a):
    C.apply_dat_options(a)
    if a.install_hook:
        return install_hook()
    root = C.O.dat_dir.rstrip('\\/')
    if not os.path.isdir(root):
        raise SystemExit(f'No downloaded databases in {root}. Run any of the commands once (with internet) first.')
    # what is shipped: the No-Intro and Redump databases, and the genre lists (paths written as Windows writes them)
    src = {}
    for n in os.listdir(root):
        if n.lower().startswith('pc - ') and n.lower().endswith('.dat') and os.path.isfile(os.path.join(root, n)):
            src[n] = os.path.join(root, n)
    g = os.path.join(root, 'genre')
    if os.path.isdir(g):
        for n in os.listdir(g):
            if n.lower().endswith('.dat'):
                src['genre\\' + n] = os.path.join(g, n)
    # and the LaunchBox ratings top-games reads (the IGDB and RAWG ones are not shipped: their terms forbid passing them on)
    r = os.path.join(root, 'ratings', 'launchbox-ratings-5.tsv')
    if os.path.isfile(r):
        src['ratings\\launchbox-ratings-5.tsv'] = r
    if not src:
        raise SystemExit(f'No databases in {root}. Run any of the commands once (with internet) first.')
    seed = C.SEED_DIR
    C.mkdir(seed)
    # no line-ending conversion by git, so the shipped copy stays byte-for-byte the downloaded one
    attr = os.path.join(seed, '.gitattributes')
    if not os.path.exists(attr):
        with open(attr, 'w', newline='\n') as f:
            f.write('* -text\n')

    def local(rel):
        return os.path.join(seed, *rel.split('\\'))

    added = changed = removed = 0
    keys = {C.dat_key(rel).lower(): rel for rel in src}
    for rel in sorted(src, key=sort_key):
        to = local(rel)
        if same_file(src[rel], to):
            continue
        what = 'updated' if os.path.exists(to) else 'added'
        if what == 'updated':
            changed += 1
        else:
            added += 1
        C.mkdir(os.path.dirname(to))
        shutil.copyfile(src[rel], to)
        say(f'  {what}  {rel}')
    # a database replaced by a newer one: drop the old copy (others stay, even if you no longer have them)
    shipped = []
    for r_, _, fs in os.walk(seed):
        for n in fs:
            if n.lower().endswith(('.dat', '.tsv')):
                shipped.append('\\'.join(os.path.relpath(os.path.join(r_, n), seed).split(os.sep)))
    for rel in shipped:
        k = C.dat_key(rel).lower()
        if rel not in src and k in keys:
            os.remove(local(rel))
            removed += 1
            say(f'  Removed  {rel} (replaced by {keys[k]})')

    # the date of each shipped file (git does not keep file dates)
    old = {('\\'.join(k.split(os.sep))): v for k, v in C.seed_info().items()}
    lines = ['# Databases shipped with the tools, for use without internet; refreshed by Update-DatSeed.ps1.',
             '# <date of the file, UTC><TAB><path>']
    for rel in sorted([r for r in shipped if os.path.exists(local(r))], key=lambda r: sort_key(os.path.join(seed, r))):
        if rel in src:
            when = dt.datetime.fromtimestamp(os.path.getmtime(src[rel]), dt.timezone.utc)
        elif rel in old:
            when = old[rel].astimezone(dt.timezone.utc)
        else:
            when = dt.datetime.fromtimestamp(os.path.getmtime(local(rel)), dt.timezone.utc)
        lines.append(f"{when.strftime('%Y-%m-%dT%H:%M:%SZ')}\t{rel}")
    info = os.path.join(seed, 'seed-info.txt')
    text = '\n'.join(lines) + '\n'
    if not os.path.exists(info) or open(info, encoding='utf-8', newline='').read() != text:
        with open(info, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
    size = sum(os.path.getsize(os.path.join(r_, n)) for r_, _, fs in os.walk(seed) for n in fs) / 1048576
    if added + changed + removed:
        say(f'dat-seed: {added} added, {changed} updated, {removed} removed ({size:,.1f} MB in all).')
    else:
        say(f'dat-seed is up to date ({size:,.1f} MB).')
    if a.check:
        r = git('-C', seed, 'status', '--porcelain', '--', '.')
        if r.returncode:
            warn('Could not ask git about tools/roms/dat-seed; not checked.')
            return 0
        pending = [l for l in r.stdout.splitlines() if l.strip()]
        if pending:
            say('\nThe databases shipped with the tools (tools/roms/dat-seed) have changes that are not committed:')
            for l in pending[:10]:
                say(f'  {l}')
            if len(pending) > 10:
                say(f'  ... and {len(pending) - 10} more')
            say('Commit them, then push again:\n  git add tools/roms/dat-seed\n  git commit -m "Refresh the shipped game databases"\n'
                '(To push without them this once: git push --no-verify)')
            return 1
    return 0
