"""romtools <command> [options]   (python -m romtools, or ./romtools.py; 'romtools gui' opens the window)"""

import argparse
import os
import sys
import traceback

from . import common as C
from . import (__version__, clean_arcade, clean_discs, clean_roms, cold_storage, cover_art, dat_seed, export_roms, fastzip, find_missing, free_homebrew, gui,
               hacks, host, import_links, remote, remove_collection, runlog, sort_sources, takein, top_games, update)

# in the order they are usually wanted
COMMANDS = [update, clean_roms, clean_discs, clean_arcade, find_missing, cover_art, free_homebrew, sort_sources, import_links, hacks,
            cold_storage, export_roms, remote, host, takein, top_games, remove_collection, fastzip, dat_seed, gui]
# those that write to the collection's folders and reports
CHANGES = {'update', 'clean-roms', 'clean-discs', 'clean-arcade', 'find-missing', 'free-homebrew', 'import-links', 'add-hacks', 'top-games',
           'remove-collection', 'wipe', 'take-in', 'cold-storage'}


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
    runlog.start(sys.argv[1:] if argv is None else list(argv), a.command)
    code = 1
    try:
        if a.command in CHANGES and not getattr(a, 'plan', False) and getattr(a, 'mode', 'add') != 'plan':
            # (one at a time: a host adds what devices send while the window works, so that waits its turn)
            C.hold_collection(getattr(a, 'target', None), wait=a.command == 'take-in')
        code = a.func(a) or 0
    except KeyboardInterrupt:
        print('\nStopped.', file=sys.stderr)
        code = 130
    except (RuntimeError, OSError) as e:
        print(f'ERROR: {e}', file=sys.stderr)
        runlog.error(e)
        code = 1
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if not isinstance(e.code, int) and e.code is not None:
            print(e.code, file=sys.stderr)
    except BaseException as e:
        traceback.print_exc()
        runlog.end(1)
        raise SystemExit(1) from e
    runlog.end(code)
    return code


if __name__ == '__main__':
    sys.exit(main())
