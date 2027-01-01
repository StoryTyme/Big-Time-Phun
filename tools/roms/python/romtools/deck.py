"""The Steam Deck, as an export's destination: EmuDeck (its Emulation folder) and RetroDECK (its retrodeck folder). Both keep the games in
roms/<system>, in ES-DE's folder names. That folder can be on the Deck itself or on its card, and the card's own place differs from Deck to
Deck, so it is looked up: in the settings file of EmuDeck or RetroDECK first, as that says which one is used, then by its name."""
import json
import os
import posixpath
import re
import subprocess

from . import common as C
from . import remote as RM
from .common import say

KINDS = ('EmuDeck', 'RetroDECK')
ROOT = {'EmuDeck': 'Emulation', 'RetroDECK': 'retrodeck'}               # the folder that holds roms and bios
MEDIA = {'EmuDeck': 'tools/downloaded_media', 'RetroDECK': 'ES-DE/downloaded_media'}   # (in it) where ES-DE looks for box art
HOME = '/home/deck/'
# (from the folder the login starts in)
SETTINGS = {'EmuDeck': ('.config/EmuDeck/settings.sh', 'emudeck/settings.sh'),
            'RetroDECK': tuple('.var/app/net.retrodeck.retrodeck/config/retrodeck/retrodeck.' + x for x in ('json', 'cfg'))}
# Other folders ES-DE lists for a system. The export uses one when it holds your games and the first choice holds none, so a system isn't split in two
ALSO = {'NES': ('famicom',), 'SNES': ('sfc', 'snesna'), 'MD': ('genesis', 'megadrivejp'), '32X': ('sega32xna', 'sega32xjp'), 'PCE': ('tg16',), 'PCECD': ('tg-cd',),
        'SCD': ('megacd', 'megacdjp'), 'SAT': ('saturnjp',), 'NGCD': ('neogeocdjp',), 'MSX': ('msx1',), '3DS': ('3ds',)}
NO_GAME = re.compile(r'(^|/)(\.[^/]*|(metadata|systeminfo|readme)\.txt|[^/]*\.(txt|xml|cfg|png|jpe?g))$', re.I)   # what EmuDeck and ES-DE put in every folder
WINDOWS = ("Windows can't read a card that was formatted on the Deck, and may offer to format it: don't, that erases it. "
           'Leave the card in the Deck and use Over Wi-Fi... instead (server:NAME).')


def of_server(r, device=None):
    """EmuDeck or RetroDECK, when that is what this server (or the export to it) is; else ''."""
    if r.get('ToolsHost'):
        return ''
    from .handhelds import kind_of
    kind = device or kind_of(r)
    return kind if kind in KINDS else ''


def said_in(kind, text, home):
    """The folder a settings file names, or ''."""
    if kind == 'RetroDECK' and text.lstrip().startswith('{'):
        try:
            d = json.loads(text).get('paths') or {}
        except (ValueError, AttributeError):
            return ''
        roms, root = str(d.get('roms_path') or ''), str(d.get('rd_home_path') or '')
    else:
        got = {m[1].lower(): m[2].strip().strip('\'"') for m in re.finditer(r'^[ \t]*(?:export )?(\w+)=(.*?)\r?$', text, re.M)}
        roms, root = (got.get('romspath', ''), got.get('emulationpath', '')) if kind == 'EmuDeck' else (got.get('roms_folder', ''), got.get('rdhome', ''))
    roms = roms.rstrip('/')
    place = posixpath.dirname(roms) if posixpath.basename(roms) == 'roms' else root
    return re.sub(r'^(~|\$\{?HOME\}?)(?=/|$)', lambda m: home.rstrip('/'), place).rstrip('/')


class There:
    """What the lookup asks of the device."""

    def __init__(self, r, rclone, env):
        self.r, self.rclone, self.env = r, rclone, env

    def _run(self, *args):
        return subprocess.run([self.rclone, *args] + RM.NO_CONFIG, env=self.env, capture_output=True, text=True, encoding='utf-8', errors='replace')

    def _at(self, path):
        return RM.remote_path({'Path': path})

    def dirs(self, path, deep=1):
        """The folders in a folder there ('': where the login starts), or None when it isn't there. Anything else that goes wrong is said."""
        res = self._run('lsf', self._at(path), '--dirs-only', '-R', '--max-depth', str(deep))
        text = (res.stderr or '').lower()
        if res.returncode and not re.search(r'directory not found|file does not exist|no such file', text):
            if not res.stdout.strip() or 'permission denied' not in text:   # (one folder in it that only its owner may open: the others count)
                if path and 'permission denied' in text and 'publickey' not in text:
                    return None
                hint = next((h for pat, h in RM.HINTS if re.search(pat, text)), '')
                raise SystemExit(f"Could not read {RM.title(self.r)}: {hint or RM._last_error(res.stderr)}")
        elif res.returncode:
            return None
        return [x.rstrip('/') for x in res.stdout.splitlines() if x.strip()]

    def text(self, path):
        res = self._run('cat', self._at(path))
        return '' if res.returncode else res.stdout


def places(there, kind, home):
    """Every folder of this kind on the device, the one in use first."""
    out = []

    def add(p):
        if p and p not in out and 'roms' in (there.dirs(p) or []):
            out.append(p)
    for f in SETTINGS[kind]:
        text = there.text(f)
        if text:
            add(said_in(kind, text, home))
            break
    name = ROOT[kind].lower()
    for p in sorted(there.dirs('/run/media', 3) or []):   # a card: /run/media/deck/<its name>, on older ones /run/media/mmcblk0p1
        if posixpath.basename(p).lower() == name:
            add('/run/media/' + p)
    for p in there.dirs('') or []:
        if p.lower() == name:
            add(home.rstrip('/') + '/' + p)
    return out


def settle(r, kind, rclone, env, path=None, save=True):
    """The folder on a Steam Deck that holds roms and bios. path: the one it has now. It is kept when it holds roms and isn't just the usual one; a new one is
    saved with the server."""
    there, home = There(r, rclone, env), f"/home/{r.get('User') or 'deck'}/"
    path = (r.get('Path') or '' if path is None else path).rstrip('/')
    usual = path.lower() in ('', (home + ROOT[kind]).lower(), (HOME + ROOT[kind]).lower(), home.rstrip('/').lower())
    there.dirs('')   # (first: a login that doesn't work is said as that)
    if not usual:
        if posixpath.basename(path).lower() == 'roms':
            path = posixpath.dirname(path)
        have = there.dirs(path) or []
        inside = next((d for d in have if d.lower() == ROOT[kind].lower()), None)
        new = path if 'roms' in have else path + '/' + inside if inside and 'roms' in (there.dirs(path + '/' + inside) or []) else None
        if new:
            return _keep(r, new, kind, save, quiet=True)
        if not save:   # (a folder typed for this copy only)
            raise SystemExit(f'{path} on {RM.title(r)} holds no roms folder. {kind}: give its {ROOT[kind]} folder, or none: then it is looked up.')
    found = places(there, kind, home)
    if not found:
        other = next(k for k in KINDS if k != kind)
        if places(there, other, home):
            raise SystemExit(f"{RM.title(r)} has {other}, not {kind}. Choose {other} as the kind of device (and in Edit... on the Servers tab, add it again with Find handhelds...).")
        raise SystemExit(f"No {ROOT[kind]} folder found on {RM.title(r)}, on its card or in its own storage. Is {kind} set up there, and is the card in?")
    if len(found) > 1:
        say(f"  {kind} has a folder in more than one place there. Used: {found[0]}. Also there: {', '.join(found[1:])}. To use another, set it as this server's folder (Servers tab, Edit...).")
    return _keep(r, found[0], kind, save)


def _keep(r, path, kind, save, quiet=False):
    if save and path != (r.get('Path') or '').rstrip('/'):
        if not quiet:
            say(f"  {kind}'s folder on {RM.title(r)}: {path} ({'on its card' if path.startswith('/run/media/') else 'in its own storage'}). Saved with the server.")
        now = RM.get_remote(r['Name'])
        RM.save_remote(dict(now, Path=path))
        r['Path'] = path
    return path


def local(dest, kind):
    """The same for a folder of this computer: a card Windows or Linux can read, or the Deck itself when these tools run there."""
    dest = os.path.abspath(dest)
    name = lambda p: os.path.basename(p.rstrip('\\/')).lower()

    def sub(d, n):
        try:
            return next((os.path.join(d, x) for x in os.listdir(d) if x.lower() == n.lower() and os.path.isdir(os.path.join(d, x))), None)
        except OSError:
            return None
    if sub(dest, 'roms'):
        return dest
    if name(dest) == 'roms' and os.path.isdir(os.path.join(os.path.dirname(dest), 'bios')):
        dest = os.path.dirname(dest)
    else:
        dest = next((d for d in (sub(dest, ROOT[kind]),) if d and sub(d, 'roms')), None)
    if not dest:
        raise SystemExit(f"{kind}: give its {ROOT[kind]} folder as the destination, the one that holds roms and bios." + (' ' + WINDOWS if C.IS_WINDOWS else ''))
    say(f'  {kind} keeps its games in {dest}, so the export goes there')
    return dest


def folders(layout, kind):
    """Every folder in roms that can hold games of these systems."""
    from .export_roms import BY_TYPE
    out = {s[kind] for s in layout} | {'roms/' + n for s in layout for n in ALSO.get(s['Name'], ())}
    return out | {f for s in layout for f in BY_TYPE[kind].get(s['Name'], {}).values()}


def card(dest, srv, layout, kind):
    """(the layout, with the folders that are in use there; the files in its bios folder)."""
    ask = {s[kind] for s in layout} | {'roms/' + n for s in layout for n in ALSO.get(s['Name'], ())}
    if srv:
        paths = list(srv.look(ask, flat=('bios', 'bios/neocd')))
        used = {'/'.join(p.split('/')[:2]).lower() for p in paths if p.lower().startswith('roms/') and not NO_GAME.search(p)}
        bios = [x for p in paths if p.lower().startswith('bios/') for x in (p.split('/')[1], p[5:])]
    else:
        from .export_roms import bios_files
        used = {d.lower() for d in ask for b, _, fs in os.walk(os.path.join(dest, *d.split('/'))) if any(not NO_GAME.search(f) for f in fs)}
        bios = bios_files(os.path.join(dest, 'bios')) or []
    out = []
    for s in layout:
        other = next(('roms/' + n for n in ALSO.get(s['Name'], ()) if 'roms/' + n in used), None) if s[kind].lower() not in used else None
        if other:
            say(f"  {s['Name']}: your games there are in {other}, so these go there too")
            s = dict(s, **{kind: other})
        out.append(s)
    return out, bios


def notes(kind, layout, jobs, bios, split, tables):
    """What there is to do on the Deck after the export."""
    out, names = [], {j['System'] for j in jobs}
    need = [('Famicom Disk System', 'FDS')] if '.fds' in split else []
    for title, k in need + [(s['Source'], s['Name']) for s in layout if s['Name'] in names]:
        missing = [show for show, pat in tables.get(k, []) if not any(re.fullmatch(pat, n, re.I) for n in bios)]
        if missing:
            out.append(f"  {title}: its emulator also needs {', '.join(missing)} in {ROOT[kind]}/bios, from your own console. Not there yet.")
    if jobs:
        out.append('  New games and box art show after ES-DE is started again (or: Main menu > Utilities > Rescan ROM directory).')
        if kind == 'EmuDeck':
            out.append("  Do you start games from Steam's own library? Then also run Steam ROM Manager in EmuDeck, so it adds the new ones.")
    if 'MAME' in names:
        out.append('  MAME: these games are for MAME 2003-Plus. In ES-DE, choose it for this system under Other settings > Alternative emulators.')
    if any(j['Kind'] != 'art' and j['To'].lower().endswith('.m3u') for j in jobs):
        out.append('  Games on several discs are listed once for the whole game (the .m3u) and once per disc. Start the first to be able to swap discs.')
    return out
