"""update: does everything in one go.

In order, each step only when it applies:
  0. sort-sources   folders given with --scan, sorted into a workspace and recorded as sources
  1. import-links   links given with --url / --url-file
  2. clean-roms / clean-discs   builds systems not built yet; adds new discs and scanned games
  3. free-homebrew  free Homebrew Hub games for GB, GBC, GBA and NES
  4. cover-art      box art for every built folder
  5. find-missing   the missing-games lists (adding the games you marked or put in your acquired folder)
  6. export         copies the collection to a handheld's SD card, or for RetroArch / RetroPie / Batocera
                    (--export-to with --device, or --device-profile NAME for a saved device)
  7. remote push    sends new games to your own servers over SFTP (what they have is "already on the server"; nothing there
                    is deleted or overwritten): the ones given with --push NAME, and, once you say yes, the remotes saved with auto-push
                    (romtools remote --help)
A step that fails is reported at the end; the others still run.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys

from . import common as C, read_version
from .rollup import look
from . import together as TG
from .common import say, warn
from .export_roms import device_name

CART = {'NES': 'NES', 'SNES': 'SNES', 'GB': 'Game Boy', 'GBC': 'Game Boy Color', 'GBA': 'Game Boy Advance', 'MD': 'Mega Drive',
        'N64': 'Nintendo 64', 'PCE': 'TurboGrafx-16', 'WSC': 'WonderSwan Color', 'NDS': 'Nintendo DS', '3DS': 'Nintendo 3DS', 'LYNX': 'Atari Lynx', 'A2600': 'Atari 2600', 'A5200': 'Atari 5200',
        'GG': 'Game Gear', 'SMS': 'Master System', 'SG1000': 'SG-1000', 'A7800': 'Atari 7800', 'COLECO': 'ColecoVision', 'INTV': 'Intellivision', 'VECTREX': 'Vectrex', 'CHANF': 'Channel F', 'POKEMINI': 'Pokemon Mini', 'C64': 'Commodore 64', 'MSX': 'MSX', 'JAGUAR': 'Atari Jaguar', 'AMIGA': 'Amiga', 'PICO8': 'PICO-8', 'TIC80': 'TIC-80', 'VB': 'Virtual Boy', 'NGP': 'Neo Geo Pocket'}
DISC = {'PS1': 'PlayStation', 'PS2': 'PlayStation 2', 'PSP': 'PlayStation Portable', 'SAT': 'Saturn', 'DC': 'Dreamcast', 'PCECD': 'TurboGrafx-CD', 'SCD': 'Sega CD', '3DO': '3DO', 'NGCD': 'Neo Geo CD', 'GC': 'GameCube'}
ARC = {'ARCADE': 'Arcade'}   # built by clean-arcade: Arcade/FBNeo, Arcade/MAME 2003-Plus and Arcade/Atomiswave
CART, DISC = (dict(sorted(x.items(), key=lambda i: C.system_rank(i[0]))) for x in (CART, DISC))   # (the order they are built and told in)
ALL = list(CART) + list(DISC) + list(ARC)


def folder(sys_):
    return os.path.join(C.CURATED_ROOT, CART.get(sys_) or DISC.get(sys_) or ARC[sys_])


def built(sys_):
    return os.path.exists(os.path.join(folder(sys_), '_cleanup report.csv'))


def accepted_options(command):
    """The --options a romtools command takes, read from its own parser."""
    from .__main__ import build_parser
    p = build_parser()
    sub = next(a for a in p._actions if isinstance(a, argparse._SubParsersAction))
    sp = sub.choices.get(command)
    return set(sp._option_string_actions) if sp else set()


def rule_switches(a, order, categories=True):
    """The rule and database switches every step is given (the ones it takes). categories=False leaves out the
    category, multi-pack and exception rules (top-games --ignore-rules)."""
    common = []
    if categories:
        for c in C.CATEGORIES:
            if getattr(a, f'drop_{c.lower()}'):
                common.append(f'--drop-{c.lower()}')
        if a.drop_all:
            common.append('--drop-all')
        if a.drop_multipacks:
            common.append('--drop-multipacks')
        if getattr(a, 'only_regions', False):
            common.append('--only-regions')
        common += ['--keep-title-file', C.O.keep_title_file]
    common += ['--dat-path', C.O.dat_dir, '--max-age-days', str(C.O.max_age_days),
               '--extra-dat-file', C.O.extra_dat_file, '--region-order', ','.join(order)]
    for flag in ('drop_hacks', 'drop_translations', 'drop_prototypes', 'drop_unlicensed', 'drop_homebrew', 'no_zip'):
        if getattr(a, flag, False):
            common.append('--' + flag.replace('_', '-'))
    return common


def update_tools():
    """git pull in the folder these tools were opened from. Never fatal."""
    say('\n##### Checking for updates')
    git = shutil.which('git')
    if not git:
        warn('Could not check for updates: git is not installed (https://git-scm.com). Carrying on with the version you have.')
        return
    here = os.path.dirname(os.path.abspath(__file__))
    r = subprocess.run([git, '-C', here, 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    top = r.stdout.strip()
    if r.returncode or not top:
        warn(f'Could not check for updates: this copy ({read_version()}) came from a zip. Check for updates in the window '
             'updates it; every version is on https://github.com/StoryTyme/Big-Time-Phun/releases. Carrying on with the version you have.')
        return
    # no password prompts: a run must not hang waiting for a sign-in
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never')
    old = read_version()
    try:
        r = subprocess.run([git, '-C', top, 'pull', '--ff-only'], capture_output=True, text=True, env=env, timeout=90)
    except subprocess.TimeoutExpired:
        warn('Could not check for updates: git pull took too long (no network?). Carrying on with the version you have.')
        return
    out = (r.stdout + '\n' + r.stderr).strip()
    if r.returncode == 0:
        say('  ' + out.replace('\n', '\n  '))
        new = read_version()
        say(f'  You have the newest version ({old}).' if 'Already up to date' in out else
            f'  Updated from {old} to {new} (CHANGELOG.md says what is new).' if new != old else
            f'  Updated (still {new}: changes made since that version, not released yet).')
        return
    rules = [
        (r'Authentication failed|could not read Username|terminal prompts disabled|Permission denied|403|401',
         'you are not signed in to GitHub, or have no access to the repository'),
        (r'Could not resolve host|unable to access|Connection (timed out|refused)|Failed to connect', 'GitHub could not be reached (no network?)'),
        (r'no tracking information|No remote repository|does not appear to be a git repository|No such remote', 'this clone has no remote to pull from'),
        (r"no such ref was fetched|couldn't find remote ref", 'the branch you track does not exist on GitHub (nothing pushed yet?)'),
        (r'would be overwritten|local changes|Not possible to fast-forward|divergent',
         'you have local changes that conflict with the update (commit or stash them, then pull)'),
    ]
    why = next((w for pat, w in rules if re.search(pat, out, re.I)), 'git pull failed')
    warn(f'Could not update: {why}. Carrying on with the version you have.')
    first = ' / '.join([l for l in out.split('\n') if l.strip()][:2])
    if first:
        say(f'  Git said: {first}')


class Steps:
    def __init__(self, common, refresh):
        self.common = common
        self.refresh_pending = refresh
        self.failures = []
        self.cache = {}
        self.begun = set()   # the systems built side by side

    def run(self, title, command, args=()):
        """Runs one command with its own arguments plus the shared options it accepts."""
        say(f'\n##### {title}')
        self.ended(title, C.run_tool(self.arguments(command, args)))

    def ended(self, title, code):
        if code:
            self.failures.append(f'{title} (exit code {code})')
            warn(f'{title} failed; carrying on with the next step')

    def together(self, jobs, n, threads):
        """Several commands side by side: (system, title, command, arguments)."""
        for title, code in TG.run_together([(s, title, self.arguments(command, args)) for s, title, command, args in jobs], n, threads):
            self.ended(title, code)

    def arguments(self, command, args):
        if command not in self.cache:
            self.cache[command] = accepted_options(command)
        accepts = self.cache[command]
        lst = list(args)
        extra = list(self.common) + (['--refresh-dats'] if self.refresh_pending else [])
        i = 0
        while i < len(extra):
            name = extra[i]
            value = None
            if i + 1 < len(extra) and not str(extra[i + 1]).startswith('--'):
                i += 1
                value = extra[i]
            i += 1
            if name not in accepts or name in lst:
                continue
            lst.append(name)
            if value is not None:
                lst.append(value)
            if name == '--refresh-dats':
                self.refresh_pending = False
        return [command] + lst


def build_together(steps, systems, wanted=None):
    """Builds side by side those of these systems that can be; the rest are left for one at a time."""
    n, threads = TG.limits(wanted)
    if n < 2 or len(systems) < 2:
        return
    group = TG.candidates(systems, wanted)
    if len(group) < 2:
        return
    try:
        C.update_dats()   # once, here: the runs then find them up to date
    except (RuntimeError, OSError):
        return   # (one at a time then; the first one says what is wrong)
    steps.refresh_pending = False
    steps.begun.update(group)
    steps.together([(s, f'Build {s}', 'clean-roms', ['--mode', 'copy', '--only', s]) for s in group], min(n, len(group)), threads)


def systems_arg(v):
    if str(v).strip().lower() == 'auto':
        return None
    if str(v).isdigit() and int(v) > 0:
        return int(v)
    raise argparse.ArgumentTypeError('use a number (1 or more) or auto')


def add_parser(sub):
    p = sub.add_parser('update', help='Do everything in one go: build, homebrew, art, missing lists, export.',
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--only', action='append', default=[], help='Systems to do (default all): ' + ' '.join(ALL) + ' (MD = Mega Drive / Genesis)')
    p.add_argument('--plan', action='store_true', help='Preview only: write the reports, change nothing.')
    p.add_argument('--target', help='Where the collection is (a folder, not a whole drive). Needed until you choose one in the window or set ROM_TARGET.')
    p.add_argument('--workspace', help='Temporary folder for unpacking archives, this run.')
    p.add_argument('--scan', action='append', default=[], help='Folders of games to sort into the folders you build from first.')
    p.add_argument('--check-updates', action='store_true', help='Update these tools first (git pull), without asking.')
    p.add_argument('--no-update-check', action='store_true', help="Don't ask about updating these tools.")
    p.add_argument('--url', action='append', default=[], help='Links to games to download and add (yours to download).')
    p.add_argument('--url-file', help='A text file of such links, one per line.')
    p.add_argument('--export-to', help="A handheld's SD card (drive or folder) to copy the collection to.")
    p.add_argument('--device', default='', type=lambda s: s and device_name(s),
                   help='Onion, Pocket, MustardOS, BananaOS, AmberELEC, Knulli, Android, EmuDeck, RetroDECK, RetroArch, RetroPie, Batocera or Generic (fits the folders it finds there).')
    p.add_argument('--device-profile', metavar='NAME', help='Export to this saved device (its destination, kind, hacks and art settings, '
                   'and its own game picks); --export-to and --device are then not needed.')
    p.add_argument('--profile', '--profile-name', dest='profile', help='With --device Generic: use this saved export profile.')
    p.add_argument('--save-profile', metavar='NAME', help="With --device Generic: don't ask; save what it finds as a profile with this name.")
    p.add_argument('--no-prompt', action='store_true', help="With --device Generic: don't ask; go with the best guess (saved for next time).")
    p.add_argument('--retroarch-path', help='With --device RetroArch: where RetroArch sees --export-to, if not at the same path.')
    p.add_argument('--hacks', choices=('all', 'added', 'folder', 'none'), help='Export: the hacks that go along: added (the ROM hacks you added yourself), '
                   'folder (those in the Hacks folders), all or none.')
    p.add_argument('--no-hacks', dest='hacks', action='store_const', const='none', help='Export: leave out hacks (the same as --hacks none).')
    p.add_argument('--push', action='append', default=[], metavar='NAME', help='At the end, push the systems done to this saved remote '
                   '(romtools remote); remotes saved with auto-push are offered anyway, and wait for your yes.')
    p.add_argument('--no-push', action='store_true', help="Don't push to remotes this run, not even the auto-push ones.")
    p.add_argument('--device-themes', metavar='FOLDER', help='Export: also send the themes in this folder that fit the device (see export --themes; none: no themes).')
    p.add_argument('--device-manuals', metavar='FOLDER', help='Export: also send your own manuals in this folder, each with its game (see export --manuals; none: no manuals).')
    p.add_argument('--no-device-art', action='store_true', help='Export: copy no cover art to the device (it is still fetched for the collection).')
    p.add_argument('--device-only', action='append', metavar='SYSTEMS', help='Export: the systems the device gets (all: every one built).')
    p.add_argument('--device-leave-out', action='append', metavar='KINDS', help='Export: kinds of games the device does not get (see export --leave-out).')
    p.add_argument('--device-top', metavar='N', help='Export: only the best-rated N games of each system (0: all), or of some: PS1=50,SAT=25, or discs=50.')
    for step in ('build', 'homebrew', 'art', 'missing'):
        p.add_argument(f'--no-{step}', action='store_true', help='No cover art at all: not fetched (also for games you got), '
                       'not copied to a device. Saves space.' if step == 'art' else f'Skip the {step} step.')
    p.add_argument('--add-acquired', action='store_true', help='Only add the games you got, and update the missing lists.')
    p.add_argument('--then-archive', nargs='?', const='auto', metavar='FILE', help='With --add-acquired: then archive the games you got that are in the collection to cold storage, in this .zip, .7z or .boffo. '
                   'Without a name: the dated archive of the last month beside your last one, or a new one.')
    p.add_argument('--delete-originals', action='store_true', help='With --then-archive: delete the archived originals, once every file has been read back from the archive and matches.')
    p.add_argument('--acquired-path', action='append', help='The folder(s) where you put games you got: repeat it, or separate several with ; (remembered).')
    p.add_argument('--search-all-sources', action='store_true', help="Games marked X that aren't in the folder with games you got: search the folders you build from too.")
    p.add_argument('--from-device', metavar='CARD', help="Add the games on a device's card (with --device: Onion, Pocket...) that your collection doesn't have. server:NAME: a device over Wi-Fi, one of your saved servers. It is only read.")
    p.add_argument('--no-swap', action='store_true', help='Games you got that are better versions of games you have: leave yours as they are. Otherwise the '
                   'better one takes its place and the old file is moved to "<collection> replaced".')
    C.add_region_args(p)
    C.add_only_regions_arg(p)
    for flag in ('hacks', 'translations', 'prototypes', 'unlicensed', 'homebrew'):
        p.add_argument(f'--drop-{flag}', action='store_true', help=f'Leave out {flag}.')
    C.add_keep_args(p)
    p.add_argument('--no-zip', action='store_true', help='Copy ROM files as they are instead of zipping them.')
    p.add_argument('--full-scan', action='store_true', help='With --add-acquired: look at every file you got again, also where nothing changed since the last time.')
    p.add_argument('--fast-zip', action='store_true', help='Zip disc games faster (level 1 instead of 5): builds about 15%% quicker, zips about 13%% bigger.')
    p.add_argument('--keep-unpacked', action='store_true', help='Keep unpacked sets in the workspace after building, so the next build skips unpacking them (uses disk space).')
    p.add_argument('--systems-at-once', type=systems_arg, default=None, metavar='N|auto', help='How many cartridge systems to build side by side: a number, or auto '
                   '(the default: up to 4 when your games, the collection and the temporary folder are on an SSD, otherwise 1).')
    p.add_argument('--delete-left-out', action='store_true', help='Also delete games in the collection that the rules now leave out (exclusions, '
                   'categories, a better version found); a game replaced by a better version gets it. With --plan: list them.')
    C.add_dat_args(p)
    p.set_defaults(func=run)
    return p


def run(a):
    # For this run and every step it starts (the steps read these)
    C.require_target(a.target)   # stops when none is chosen; sets ROM_TARGET for the steps
    if a.fast_zip:
        os.environ['ROM_FAST_DISC_ZIP'] = '1'
        C.FAST_DISC_ZIP = True
    if a.keep_unpacked:
        os.environ['ROM_KEEP_UNPACKED'] = '1'
        C.KEEP_UNPACKED = True
    if a.workspace:
        os.environ['ROM_WORKSPACE'] = os.path.abspath(a.workspace)
        C.WORK_ROOT = os.environ['ROM_WORKSPACE'].rstrip('\\/')
    # Check the options once here (this also saves --keep-title and --extra-dat to their files)
    C.apply_keep_options(a)
    C.apply_dat_options(a)
    if (a.then_archive or a.delete_originals) and (a.from_device or not a.add_acquired):
        raise SystemExit('--then-archive goes with --add-acquired, for the folder with games you got (not for a device)')
    if a.delete_originals and not a.then_archive:
        raise SystemExit('--delete-originals goes with --then-archive')
    if a.then_archive and a.then_archive != 'auto' and not re.search(r'\.(zip|7z|boffo)$', a.then_archive, re.I) and re.search(r'\.[a-z0-9]{1,5}$', os.path.basename(a.then_archive), re.I):
        raise SystemExit('--then-archive: the archive has to be a .zip, a .7z or a .boffo, or a folder that gets one for each system')
    if a.from_device:
        from .export_roms import read_from
        a.device, a.add_acquired, a.acquired_path = read_from(a.from_device, a.device, C.split_list(a.only)), True, None
    C.apply_acquired_option(a)
    order = C.apply_region_options(a)
    scan, url, url_file, export_to, device = a.scan, a.url, a.url_file, a.export_to, a.device
    no_build, no_homebrew, no_art, no_missing = a.no_build, a.no_homebrew, a.no_art, a.no_missing
    if a.add_acquired:
        if a.plan:
            raise SystemExit('--add-acquired adds games; there is no preview of it (try find-missing --no-add to just see the lists)')
        no_build = no_homebrew = no_art = True
        no_missing = False
        scan, url, url_file, export_to, device = [], [], None, None, ''
        a.device_profile = None
        also = ' and, for games marked X, the folders you build from' if a.search_all_sources else ''
        say(f'Adding the games you got (from {C.acquired_where()}{also}) and updating the missing lists')
    if a.device_profile:
        from . import export_roms as E
        d = E.get_device(a.device_profile)
        if not d:
            names = ', '.join(x['Name'] for x in E.read_devices()) or 'none yet'
            raise SystemExit(f"--device-profile: no saved device named '{a.device_profile}'. Saved devices: {names}")
        a.device_profile = d['Name']
        export_to = export_to or d.get('Destination') or None
        device = device or (device_name(d['Device']) if d.get('Device') else '')
    if export_to and not device:
        raise SystemExit('--export-to needs --device (Onion, Pocket, MustardOS, BananaOS, AmberELEC, Knulli, Android, EmuDeck, RetroDECK, RetroArch, RetroPie, Batocera or Generic)')
    if device and not export_to:
        raise SystemExit('--device needs --export-to <drive or folder>')
    only = [x.upper() for x in C.split_list(a.only)]
    for o in only:
        if o not in ALL:
            raise SystemExit(f"--only: unknown system '{o}'. Use: {', '.join(ALL)}")
    selected = [s for s in ALL if s in only] if only else ALL

    steps = Steps(rule_switches(a, order), a.refresh_dats)
    plan = ['--plan'] if a.plan else []
    prune = ['--delete-left-out'] if a.delete_left_out else []

    do_update = a.check_updates
    if not do_update and not a.no_update_check and sys.stdin.isatty():
        try:
            do_update = input('Check for updates to these tools first (git pull)? [y/N] ').strip().lower().startswith('y')
        except EOFError:
            do_update = False
    if do_update:
        update_tools()

    # 0. Sort the folders given with --scan into a workspace, recorded as sources
    scan_dirs = {}
    if scan:
        paths = []
        for s in scan:
            paths += [s] if os.path.exists(s) else [x.strip() for x in re.split(r'[;,]', s) if x.strip()]
        args = ['--path', ';'.join(paths)] + (['--only', ','.join(only)] if only else [])
        steps.run(f"Sort {', '.join(paths)}", 'sort-sources', args + plan)
        ws = os.path.join(os.path.abspath(paths[0]).rstrip('\\/'), '_rom-workspace')
        for s in ALL:
            d = os.path.join(ws, CART.get(s) or DISC.get(s) or ARC[s])
            if os.path.exists(d):
                scan_dirs[s] = d

    # 1. Import
    if url or url_file:
        args = []
        if url:
            args += ['--url', ','.join(url)]
        if url_file:
            args += ['--url-file', url_file]
        if len(only) == 1:
            args += ['--only', only[0]]
        steps.run('Import links', 'import-links', args + plan)

    # 2. Build
    if not no_build:
        for kind, tool in ((CART, 'clean-roms'), (DISC, 'clean-discs')):
            systems = [s for s in selected if s in kind]
            if not systems:
                continue
            if a.plan:
                steps.run(f"Preview: {', '.join(systems)}", tool, ['--mode', 'plan', '--only', ','.join(systems)] + prune)
                continue
            if kind is CART:
                build_together(steps, [s for s in systems if not built(s) and not os.path.exists(folder(s))], a.systems_at_once)
            for s in systems:
                if s in steps.begun:
                    continue
                if built(s):
                    if kind is DISC:
                        steps.run(f'Add new discs: {s}', tool, ['--mode', 'add', '--only', s] + prune)
                    elif s in scan_dirs:
                        steps.run(f'Add scanned games: {s}', tool, ['--mode', 'add', '--only', s, '--add-source', scan_dirs[s]] + prune)
                    elif prune:
                        steps.run(f'Delete games now left out: {s}', tool, ['--mode', 'add', '--only', s] + prune)
                elif os.path.exists(folder(s)):
                    say(f'\n##### Build {s}')
                    warn(f'{folder(s)} exists but has no _cleanup report.csv, so it was not made by these tools. Rename it, then run again to build {s}.')
                    look(f'{s} not built: its folder was not made by these tools')
                else:
                    steps.run(f'Build {s}', tool, ['--mode', 'copy', '--only', s])
        if 'ARCADE' in selected:
            if a.plan:
                steps.run('Preview: ARCADE', 'clean-arcade', ['--mode', 'plan'] + prune)
            elif built('ARCADE'):
                steps.run('Add new arcade games', 'clean-arcade', ['--mode', 'add'] + prune)
            elif os.path.exists(folder('ARCADE')):
                say('\n##### Build ARCADE')
                warn(f"{folder('ARCADE')} exists but has no _cleanup report.csv, so it was not made by these tools. Rename it, then run again to build ARCADE.")
                look('ARCADE not built: its folder was not made by these tools')
            else:
                steps.run('Build ARCADE', 'clean-arcade', ['--mode', 'copy'])

    # 3. Homebrew
    hb = [s for s in selected if s in ('GB', 'GBC', 'GBA', 'NES')]
    if not no_homebrew and not a.drop_homebrew and hb:
        steps.run(f"Free homebrew: {', '.join(hb)}", 'free-homebrew', ['--only', ','.join(hb)] + plan)

    done = [s for s in selected if built(s) or (a.add_acquired and C.can_start(s, os.path.basename(folder(s))))]
    # 4. Art
    art = [x for s in done for x in (C.ARCADE_PARTS if s == 'ARCADE' else [s])]
    if not a.plan and not no_art and art and not (C.just_these() or {}).get(''):   # (for a pack: the systems it has games for get theirs when they are added)
        steps.run(f"Cover art: {', '.join(done)}", 'cover-art', ['--only', ','.join(art)])
    # 5. Missing lists (and games marked X). Arcade has none; its acquired games are added in this step too
    listed = [s for s in done if s != 'ARCADE' or a.add_acquired]
    if a.add_acquired:
        os.environ['ROM_MAY_START'] = ','.join(s for s in selected if s not in done)   # (a pack may have games for them: seen once it is open)
    if not a.plan and not no_missing and (listed or a.add_acquired and C.found_acquired()['Unknown']):
        steps.run(f"{'Games you got and missing games' if a.add_acquired else 'Missing games'}: {', '.join(listed)}", 'find-missing', ['--only', ','.join(listed or ['NONE'])] + (['--search-all-sources'] if a.search_all_sources else [])
                  + (['--no-art'] if a.no_art else []) + (['--no-swap'] if a.no_swap else []) + (['--full-scan'] if a.full_scan else []))
        done = [s for s in selected if s in done or built(s)]
    # 6. Export
    if export_to:
        ex = []
        for s in done:
            ex += {'MD': ['MD', '32X'], 'PCE': ['PCE', 'SGX'], 'MSX': ['MSX', 'MSX2'], 'ARCADE': list(C.ARCADE_PARTS)}.get(s, [s])
        if ex:
            args = ['--destination', export_to, '--device', device, '--only', ','.join(ex), '--region-order', ','.join(order)] \
                + (['--device-profile', a.device_profile] if a.device_profile else [])
            if device == 'RetroArch' and a.retroarch_path:
                args += ['--retroarch-path', a.retroarch_path]
            if a.hacks:
                args += ['--hacks', a.hacks]
            if no_art or a.no_device_art:
                args.append('--no-art')
            if a.device_themes:
                args += ['--themes', a.device_themes]
            if a.device_manuals:
                args += ['--manuals', a.device_manuals]
            for flag, v in (('--device-only', a.device_only), ('--leave-out', a.device_leave_out)):
                args += [flag, ','.join(C.split_list(v))] if v else []
            args += ['--top', a.device_top] if a.device_top is not None else []
            if device == 'Generic':
                args += (['--profile', a.profile] if a.profile else []) + (['--save-profile', a.save_profile] if a.save_profile else []) \
                    + (['--no-prompt'] if a.no_prompt else [])
            steps.run(f"Export to {export_to} ({a.device_profile + ', ' if a.device_profile else ''}{device})", 'export', args + plan)

    # 7. Push to your own remotes
    if not a.plan and not a.no_push and done:
        from .remote import can_ask, read_remotes, title
        named = [n.strip().lower() for v in a.push for n in v.split(',') if n.strip()]
        saved = read_remotes()
        unknown = [n for n in named if n not in {r['Name'].lower() for r in saved}]
        if unknown:
            warn(f"--push: no saved remote named {', '.join(unknown)} (romtools remote list)")
        for r in saved:
            if r.get('AutoPush') or r['Name'].lower() in named:
                systems = [x for x in done if not r.get('Systems') or x in r['Systems']]
                if systems and r['Name'].lower() not in named:   # saved with auto-push: never without a yes
                    if not can_ask():
                        say(f"\nAuto push to {title(r)} skipped: nobody to ask here (--push {r['Name']} pushes without asking).")
                        continue
                    try:
                        yes = input(f"\nProceed with auto push to {title(r)} ({', '.join(systems)})? [y/N] ").strip().lower() in ('y', 'yes')
                    except EOFError:
                        yes = False
                    if not yes:
                        say('  Not pushed.')
                        continue
                if systems:
                    steps.run(f"Push to {r['Name']} ({r['Host']})", 'remote', ['push', r['Name'], '--only', ','.join(systems)])

    # 8. The acquired games that are in the collection now: to cold storage
    if a.then_archive:
        if steps.failures:
            warn('Nothing was archived to cold storage, because a step before it failed.')
            from .rollup import note
            note('cold', Lines=['nothing packed, because a step before it failed'])
        else:
            from .cold_storage import offer
            where, kind = offer()
            steps.run('Cold storage', 'cold-storage', ['--archive', where if a.then_archive == 'auto' else a.then_archive, '--type', kind, '--repeats-once'] + (['--delete-originals'] if a.delete_originals else [])
                      + (['--only', ','.join(selected)] if C.split_list(a.only) else []))   # (a system that is left out keeps its files)

    say('\n##### Done')
    if steps.failures:
        warn('These steps failed (see their messages above):')
        for f in steps.failures:
            say(f'  - {f}')
        return 1
    say('All steps finished' + (' (preview only: nothing was changed).' if a.plan else '.'))
    return 0
