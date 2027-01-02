"""romtools <command> [options]   (python -m romtools, or ./romtools.py; 'romtools gui' opens the window)"""

import argparse
import os
import sys
import traceback

from . import common as C
from . import (__version__, apart, badges, chdman, clean_arcade, clean_discs, clean_roms, cold_storage, cover_art, dat_seed, export_roms, fastzip, filework, find_missing, free_homebrew, gui, hackfind, manuals,
               hacks, host, import_links, nextup, remote, remove_collection, rewind, rollup, runlog, sort_sources, strays, takein, top_games, update, vouch, watcho)

# in the order they are usually wanted
COMMANDS = [update, clean_roms, clean_discs, clean_arcade, find_missing, apart, strays, cover_art, free_homebrew, sort_sources, import_links, watcho, hacks, hackfind,
            cold_storage, export_roms, remote, host, vouch, takein, top_games, nextup, rewind, remove_collection, chdman, manuals, fastzip, dat_seed, badges, filework, gui]
# those that write to the collection's folders and reports
CHANGES = {'update', 'clean-roms', 'clean-discs', 'clean-arcade', 'find-missing', 'free-homebrew', 'import-links', 'add-hacks', 'top-games',
           'remove-collection', 'wipe', 'take-in', 'cold-storage', 'cover-art', 'strays'}
# those of them that can be taken back (rewind.py); top-games writes a folder of its own, cold-storage only your acquired folder
RECORDED = CHANGES - {'top-games', 'cold-storage'}


def build_parser():
    p = argparse.ArgumentParser(prog='romtools', description="Kid-Boffo's ROM Utilities: build and keep a curated ROM collection. "
                                "'romtools <command> --help' explains each command.")
    p.add_argument('--version', action='version', version=f'romtools {__version__}')
    sub = p.add_subparsers(dest='command', metavar='<command>')
    for m in COMMANDS:
        m.add_parser(sub)
    for sp in sub.choices.values():
        sp.add_argument('--threads', type=C.threads_arg, metavar='N|max|auto',
                        help='How many things to work on at once (zipping, reading files): a number, max (one per '
                             'processor; disc games stay at 4) or auto (the default: up to 8). Also ROM_THREADS.')
    return p


def ended(point):
    """The run is over: what it changed is written down, so it can be taken back."""
    if not point or not point[1]:
        return None
    try:
        p = rewind.finish(*point)
        rollup.changed(p)
        if p:
            print(f"Rewind: this run can be taken back ({rewind.summary(p)})." + (f" {C.many(len(rewind.lost(p)), 'deleted file')} did not fit and can't be." if rewind.lost(p) else ''), flush=True)
        return p
    except OSError as e:
        C.warn(f'Rewind: what this run changed could not be written down ({e})')
    return True


def main(argv=None):
    p = build_parser()
    a = p.parse_args(argv)
    if not a.command:
        p.print_help()
        return 0
    if getattr(a, 'threads', None):
        if a.threads == 'auto':
            os.environ.pop('ROM_THREADS', None)
        else:
            os.environ['ROM_THREADS'] = a.threads   # the steps a command starts use it too
    if a.command == 'files':   # (a small job of the Files window: no log, and nothing to celebrate)
        return a.func(a)
    runlog.start(sys.argv[1:] if argv is None else list(argv), a.command)
    code, point, tells = 1, None, rollup.begin(a)
    only = ', '.join(C.split_list(getattr(a, 'only', None) or [])[:3]) if isinstance(getattr(a, 'only', None), list) else ''
    badges.today()
    had = None if os.environ.get(badges.TOLD) else badges.earned()
    if a.command != 'gui':
        os.environ[badges.TOLD] = '1'   # (the steps a run starts leave the telling to it)
    try:
        if a.command in CHANGES and not getattr(a, 'plan', False) and getattr(a, 'mode', 'add') != 'plan' and not (a.command == 'strays' and not (a.move or a.move_all)):
            # (one at a time: a host adds what devices send while the window works, so that waits its turn)
            # (the steps a run starts are part of it; a pull holds the collection but is not recorded itself: its take-in is)
            first = not os.environ.get('ROM_HOLDS_COLLECTION') or a.command == 'take-in' and not os.environ.get('ROM_REWIND')
            C.hold_collection(getattr(a, 'target', None), wait=a.command == 'take-in')
            root = (getattr(a, 'target', None) or C.CURATED_ROOT or '').strip()
            if first and a.command in RECORDED and root and not C.is_drive_root(root) and not getattr(a, 'no_rewind', False):
                point = root, rewind.begin(root, rewind.title_of(a), os.environ.get('ROM_REWIND_GROUP', ''), pinned=a.command == 'wipe')
        code = a.func(a) or 0
    except KeyboardInterrupt:
        print('\nStopped.', file=sys.stderr)
        code = 130
    except (RuntimeError, OSError) as e:
        print(f'ERROR: {e}', file=sys.stderr)
        runlog.error(e)
        rollup.error(a.command, e, only)
        code = 1
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if not isinstance(e.code, int) and e.code is not None:
            print(e.code, file=sys.stderr)
            rollup.error(a.command, e.code, only)
    except BaseException as e:
        traceback.print_exc()
        rollup.error(a.command, f'{type(e).__name__}: {e}', only)
        ended(point)
        runlog.where(1)
        if tells:
            rollup.tell(1, point[0] if point else C.CURATED_ROOT)
        runlog.end(1)
        raise SystemExit(1) from e
    made = ended(point)
    badges.after(a, code, had is not None, rewind.changed_games(made) if point and point[1] else None)
    if had is not None and a.command not in ('gui', 'host', 'vouch', 'badges') and getattr(a, 'action', '') != 'connect':
        badges.tell(had)
    runlog.where(code)
    if tells:
        rollup.tell(code, point[0] if point else C.CURATED_ROOT)   # (the last thing anybody reads)
    runlog.end(code)
    return code


if __name__ == '__main__':
    sys.exit(main())
