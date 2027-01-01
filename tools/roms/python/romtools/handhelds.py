"""What each handheld's firmware needs over Wi-Fi: the login it comes with, and the folder that holds its games. The guide (docs/devices.md)
says the same. Only what the makers publish: a login of your own always goes first."""
import ipaddress
import re
import socket
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor

# passwords: what it comes with (several: older installs); folders: the first card, then the second; on: where it is switched on
Firmware = namedtuple('Firmware', 'device port user passwords folders on')
DECK_ON = 'Desktop Mode: open Konsole, type passwd to choose a password, then sudo systemctl enable --now sshd'
ALL = [
    Firmware('Onion', 22, 'onion', ('onion',), ('/mnt/SDCARD',), 'Apps, Tweaks, Network, SSH'),
    Firmware('MustardOS', 2022, 'muos', ('muos',), ('/Primary Storage', '/Secondary Storage'), 'Configuration, Connectivity, Web Services, Secure File Transfer'),
    Firmware('BananaOS', 22, 'banana', ('linux',), ('/banana', '/sd2'), 'Settings, Network, File sharing'),
    Firmware('AmberELEC', 22, 'root', ('amberelec', '351elec'), ('/storage/roms',), 'its network settings (SSH)'),
    Firmware('Knulli', 22, 'root', ('linux',), ('/userdata',), 'System settings, Services, SSH'),
    Firmware('Batocera', 22, 'root', ('linux',), ('/userdata',), 'its network settings (SSH)'),
    # (a Steam Deck: its folder can be on the card too, so deck.py looks for it)
    Firmware('EmuDeck', 22, 'deck', (), ('/home/deck/Emulation',), DECK_ON),
    Firmware('RetroDECK', 22, 'deck', (), ('/home/deck/retrodeck',), DECK_ON),
    Firmware('Android', 1234, '', (), ('/storage/emulated/0',), 'an SFTP server app, such as Primitive FTPd: start it there'),
]


def of(device):
    """What is known about a kind of device (the names of export_roms.DEVICES), or None."""
    return next((f for f in ALL if f.device.lower() == str(device or '').lower()), None)


# ------------------------------------------------------------------ which of your servers is a handheld
def profile_of(r):
    """The saved device (Devices tab) that is copied to this server, or None."""
    from . import export_roms as E
    from .export_server import PREFIX
    for d in E.read_devices():
        to = str(d.get('Destination') or '')
        if to.lower().startswith(PREFIX) and re.split(r'[\\/]', to[len(PREFIX):], maxsplit=1)[0].strip().lower() == r['Name'].lower():
            return d
    return None


def kind_of(r):
    """The kind of device (Devices tab) a server is: 'Onion' and so on, or ''. It gets its games by an export, not by a push: a push makes the
    collection's own folders there, which its menu doesn't show."""
    if r.get('ToolsHost'):
        return ''
    if r.get('Device'):
        return r['Device']
    d = profile_of(r)
    if d:
        return d.get('Device') or ''
    path = '/' + str(r.get('Path') or '').strip('/').lower()
    if path.endswith(('/emulation', '/retrodeck')):   # (on a Steam Deck's card)
        return 'EmuDeck' if path.endswith('/emulation') else 'RetroDECK'
    return next((f.device for f in ALL if f.device != 'Batocera' and any(path == x.lower() or path.startswith(x.lower() + '/') for x in f.folders)), '')


# ------------------------------------------------------------------ finding them on your own network
PORTS = (22, 2022, 1234)   # where SSH and SFTP are on these
WAIT = 1.5                 # seconds: one that saves power answers late
# what a device calls itself, or the program that answers there, and what that says about it
NAMES = [(r'onion|miyoo', 'Onion'), (r'\bmuos|mustard', 'MustardOS'), (r'banana', 'BananaOS'), (r'amber|351elec', 'AmberELEC'), (r'knulli', 'Knulli'), (r'batocera', 'Batocera'), (r'retrodeck', 'RetroDECK'), (r'steam-?deck|emudeck', 'EmuDeck'),   # (which of the two a Deck has, it doesn't say)
         (r'android|primitive|pocket|retroid|odin', 'Android')]


def around(address):
    """The addresses next to this one (at most 254): a home network. None for an address that isn't on one."""
    from .host_login import is_home
    if not address or not is_home(address) or address.startswith(('127.', '169.254.')):
        return []
    net = ipaddress.ip_network(address + '/24', strict=False)
    return [str(x) for x in net.hosts() if str(x) != address]


def my_network():
    """(this computer's address on your own network, the router's). By way of the router, so never that of a VPN."""
    from . import netsetup
    net = netsetup.network()
    return net['Address'], net['Router']


def knock(host, port, wait=None):
    """What answers there: the line an SSH server starts with ('SSH-2.0-...'), or None. Nothing is sent, and nobody logs in."""
    try:
        with socket.create_connection((host, port), wait or WAIT) as s:
            s.settimeout(3)
            got = b''
            while b'SSH-' not in got or b'\n' not in got[got.index(b'SSH-'):]:
                b = s.recv(256)
                if not b or len(got) > 4000:
                    break
                got += b
    except OSError:
        return None
    m = re.search(rb'SSH-[\d.]+-([^\r\n]*)', got)
    return m[1].decode('ascii', 'replace') if m else None


def name_of(host):
    """What the device calls itself on the network, or ''."""
    try:
        n = socket.gethostbyaddr(host)[0]
        return '' if re.match(r'[\d.]+$', n) else n.split('.')[0]
    except OSError:
        return ''


def guess(name, says, port):
    """The kind of device, or '' when that can't be told."""
    for what, device in NAMES:
        if re.search(what, name + ' ' + says, re.I):
            return device
    return 'Android' if port == 1234 else 'MustardOS' if port == 2022 and 'sftpgo' in says.lower() else ''


def find(heard=None, stop=None, hosts=None, ports=PORTS):
    """Everything on your own network that answers as an SSH server: [{'Host', 'Port', 'Says', 'Name', 'Device', 'Router', 'Boffo', 'Small', 'Saved', 'Moved'}].
    Small: it runs the little SSH server most handhelds have (so do routers and some other small devices).
    Saved: the name of your server with that address; Moved: of the one that has this key, and had another address before."""
    from . import remote as RM
    router = ''
    if hosts is None:
        me, router = my_network()
        hosts = around(me)
        if not hosts:
            raise RuntimeError('This computer is not on a home network now: connect it to the same Wi-Fi or router as the handheld.')
    todo, out, left = [(h, p) for p in ports for h in hosts], [], [0]

    def one(x):
        if stop and stop():
            return None
        says = knock(*x)
        left[0] += 1
        if heard and left[0] % 25 == 0:
            heard(min(1, left[0] / (2 * len(todo))))
        return None if says is None else (x[0], x[1], says)
    with ThreadPoolExecutor(192) as pool:
        there = [x for x in pool.map(one, todo) if x]
        hit = {x[:2] for x in there}   # (one that saves power can miss the first knock, and be awake for the second)
        there += [x for x in pool.map(one, [x for x in todo if x not in hit]) if x]
    if stop and stop():
        return []
    with ThreadPoolExecutor(16) as pool:
        names = dict(zip([x[0] for x in there], pool.map(name_of, [x[0] for x in there])))
    saved = [r for r in RM.read_remotes() if not r.get('ToolsHost')]
    for host, port, says in there:
        r = next((r for r in saved if r['Host'].lower() in (host, names[host].lower(), names[host].lower() + '.local') and int(r.get('Port') or 22) == port), None)
        out.append({'Host': host, 'Port': port, 'Says': says, 'Name': names[host], 'Device': kind_of(r) if r else guess(names[host], says, port), 'Router': host == router,
                    'Boffo': 'rclone' in says.lower(), 'Small': 'dropbear' in says.lower(), 'Saved': r['Name'] if r else '', 'Moved': '', 'Keys': []})
    # one you have that answers at another address now: known by its key
    lost = {r['Name']: RM.known_keys(r) for r in saved if r['Name'] not in {x['Saved'] for x in out}}
    lost = {n: k for n, k in lost.items() if k}
    for x in out if lost else []:
        if x['Saved'] or x['Router'] or x['Boffo'] or stop and stop():
            continue
        try:
            keys = RM.scan_keys(x)
        except (SystemExit, OSError):
            continue
        x['Moved'] = next((n for n, known in lost.items() if any(k in known for k in keys)), '')
        x['Keys'] = [k for k in keys if k in lost.get(x['Moved'], [])]
        if x['Moved']:
            x['Device'] = kind_of(RM.get_remote(x['Moved'])) or x['Device']
    return sorted(out, key=lambda x: (x['Router'], x['Boffo'], not (x['Moved'] or x['Saved'] or x['Device']), not x['Small'], [int(n) for n in re.findall(r'\d+', x['Host'])]))


def moved(x):
    """Your server is at the address where its key was found now."""
    from . import remote as RM
    new = dict(RM.get_remote(x['Moved']), Host=x['Host'], Port=x['Port'])
    if not RM.known_keys(new):
        RM.remember_keys(new, x['Keys'])
    RM.save_remote(new)
    return new


def add(x, device, name, user):
    """Saves what was found as one of your servers, with what its firmware needs. Its password is asked when it is needed, never saved."""
    from . import remote as RM
    f = of(device)
    RM.clean_nickname('', name)
    r = {'Name': name, 'Nickname': '', 'Host': x['Host'], 'Port': x['Port'], 'User': user, 'Path': f.folders[0] if f else '', 'Key': '', 'Agent': False, 'AutoPush': False,
         'Systems': [], 'ToolsHost': False, 'Device': f.device if f else ''}
    RM.save_remote(r)
    return r
