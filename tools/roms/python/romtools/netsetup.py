"""Reaching your host from the internet: asks the router to send the host's port to this computer (UPnP or NAT-PMP, which many
routers have), looks at what stands in the way, and writes the steps to do it by hand with this network's own details.

The port is open only while you host: the host opens it, renews it, and closes it when it stops."""
import ipaddress
import json
import os
import platform
import re
import socket
import struct
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit

LEASE = 3600                       # seconds the router keeps it open by itself; renewed at half time
SSDP = ('239.255.255.250', 1900)
PMP_PORT = 5351
WHO_AM_I = 'https://api.ipify.org'  # tells the caller its public address; asked only when you press the button
SHARED = ipaddress.ip_network('100.64.0.0/10')   # what providers use between them and customers who share an address
NAME = 'romtools host'


class NoRouter(Exception):
    pass


def lan_address(to):
    """This computer's address on the network that holds this address."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect((to, 9))   # (nothing is sent)
        return s.getsockname()[0]


def network():
    """{Router, Address, Name, Vpn}: this computer in its network. Vpn: what goes to the internet leaves by another way than the router."""
    from .host import gateways
    out = {'Router': '', 'Address': '', 'Name': platform.node(), 'Vpn': ''}
    for g in gateways():
        try:
            out.update(Router=g, Address=lan_address(g))
            break
        except OSError:
            continue
    try:
        way = lan_address('198.51.100.1')   # (an address nobody has)
        if out['Address'] and way != out['Address']:
            out['Vpn'] = way
    except OSError:
        pass
    return out


def is_public(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_global and a not in SHARED


# ------------------------------------------------------------------ UPnP
class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def _open(req, timeout=6):
    """The router itself, never through a proxy or to another address."""
    with urllib.request.build_opener(urllib.request.ProxyHandler({}), _Stay).open(req, timeout=timeout) as r:
        return r.read(300000).decode('utf-8', 'replace')


def _tag(text, name):
    m = re.search(r'<(?:\w+:)?' + name + r'\b[^>]*>\s*([^<]*?)\s*</', text, re.I)
    return m[1] if m else ''


class Upnp:
    how = 'UPnP'

    def __init__(self, router, address):
        self.address = address
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind((address, 0))
            s.settimeout(0.5)
            for kind in ('InternetGatewayDevice:1', 'InternetGatewayDevice:2'):
                ask = f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: urn:schemas-upnp-org:device:{kind}\r\n\r\n'.encode()
                for to in (SSDP, (router, SSDP[1])):
                    try:
                        s.sendto(ask, to)
                    except OSError:
                        pass
            end, seen = time.time() + 3.5, set()
            while time.time() < end:
                try:
                    data, who = s.recvfrom(4000)
                except (socket.timeout, OSError):
                    continue
                m = re.search(rb'^LOCATION:\s*(\S+)', data, re.I | re.M)
                url = m[1].decode('ascii', 'replace') if m else ''
                # only the router itself, at its own address
                if not url or url in seen or who[0] != router or urlsplit(url).hostname != router or urlsplit(url).scheme != 'http':
                    continue
                seen.add(url)
                if self.read(url):
                    return
        raise NoRouter('no answer')

    def read(self, url):
        try:
            text = _open(url)
        except (OSError, ValueError):
            return False
        for block in re.findall(r'<service>.*?</service>', text, re.S | re.I):
            kind = _tag(block, 'serviceType')
            if re.search(r':WAN(IP|PPP)Connection:\d$', kind):
                control = urljoin(_tag(text, 'URLBase') or url, _tag(block, 'controlURL'))
                if urlsplit(control).hostname == urlsplit(url).hostname and urlsplit(control).scheme == 'http':
                    self.control, self.kind = control, kind
                    self.model = ' '.join(x for x in (_tag(text, 'manufacturer'), _tag(text, 'modelName')) if x)[:80]
                    try:
                        if is_public(self.outside()):
                            return True
                    except (OSError, ValueError):
                        pass
        return hasattr(self, 'control')

    def call(self, action, **args):
        body = ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
                f'<s:Body><u:{action} xmlns:u="{self.kind}">' + ''.join(f'<{k}>{v}</{k}>' for k, v in args.items()) + f'</u:{action}></s:Body></s:Envelope>')
        try:
            return _open(urllib.request.Request(self.control, body.encode(), {'Content-Type': 'text/xml; charset="utf-8"', 'SOAPAction': f'"{self.kind}#{action}"'}))
        except urllib.error.HTTPError as e:
            text = e.read(20000).decode('utf-8', 'replace')
            err = ValueError(_tag(text, 'errorDescription') or f'error {e.code}')
            err.code = int(_tag(text, 'errorCode') or 0)
            raise err

    def outside(self):
        return _tag(self.call('GetExternalIPAddress'), 'NewExternalIPAddress')

    def holder(self, port):
        """The computer the port goes to now: (its address, what for), or None."""
        try:
            t = self.call('GetSpecificPortMappingEntry', NewRemoteHost='', NewExternalPort=port, NewProtocol='TCP')
            return _tag(t, 'NewInternalClient'), _tag(t, 'NewPortMappingDescription')
        except (OSError, ValueError):
            return None

    def open(self, port):
        """Opens or renews it; returns the seconds it lasts (0: until it is closed)."""
        has = self.holder(port)
        if has and has[0] and has[0] != self.address:
            raise ValueError(f'the router already sends port {port} to another device ({has[0]}{", " + has[1] if has[1] else ""}); pick another port')
        args = dict(NewRemoteHost='', NewExternalPort=port, NewProtocol='TCP', NewInternalPort=port, NewInternalClient=self.address, NewEnabled=1,
                    NewPortMappingDescription=NAME)
        try:
            self.call('AddPortMapping', **args, NewLeaseDuration=LEASE)
            return LEASE
        except ValueError as e:
            if getattr(e, 'code', 0) not in (402, 725):
                raise
            self.call('AddPortMapping', **args, NewLeaseDuration=0)   # (this router only knows "until closed")
            return 0

    def close(self, port):
        has = self.holder(port)
        if has and has[0] == self.address:   # never another device's
            self.call('DeletePortMapping', NewRemoteHost='', NewExternalPort=port, NewProtocol='TCP')


# ------------------------------------------------------------------ NAT-PMP
class Pmp:
    how = 'NAT-PMP'
    model = ''

    def __init__(self, router, address):
        self.router, self.address = router, address
        self.outside()

    def ask(self, data, size):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind((self.address, 0))
            s.connect((self.router, PMP_PORT))
            for wait in (.25, .5, 1, 1.5):
                try:
                    s.settimeout(wait)
                    s.send(data)
                    a = s.recv(64)
                except OSError:
                    continue
                if len(a) >= 4 and a[1] == data[1] + 128:
                    code = struct.unpack('>H', a[2:4])[0]
                    if code or len(a) < size:
                        raise ValueError({2: 'the router does not allow it', 3: 'the router has no internet connection', 4: 'the router has no room for more ports'}.get(code, f'the router said no ({code})'))
                    return a
        raise NoRouter('no answer')

    def outside(self):
        return socket.inet_ntoa(self.ask(b'\0\0', 12)[8:12])

    def holder(self, port):
        return None

    def open(self, port):
        a = self.ask(struct.pack('>BBHHHI', 0, 2, 0, port, port, LEASE), 16)
        got, lasts = struct.unpack('>HI', a[10:16])
        if got != port:
            self.close(port)
            raise ValueError(f'the router has port {port} in use already and offered {got}; pick another port')
        return lasts

    def close(self, port):
        self.ask(struct.pack('>BBHHHI', 0, 2, 0, port, 0, 0), 16)


def find_router(net=None):
    """The router, ready to be asked; raises NoRouter with why not, in words."""
    net = net or network()
    if not net['Router'] or not net['Address']:
        raise NoRouter('no router was found: is this computer connected to a network?')
    for way in (Upnp, Pmp):
        try:
            return way(net['Router'], net['Address'])
        except (NoRouter, OSError, ValueError):
            continue
    raise NoRouter("your router didn't answer. It may not be able to open ports by itself, or that is turned off (look for UPnP in its settings)")


def behind(ip):
    """What stands between the router and the internet, from the router's outside address, or ''."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return 'the router has no internet address right now'
    if a in SHARED:
        return (f"your provider shares one internet address between customers (the router's is {ip}), so no port can be opened from outside. "
                'Ask your provider for an address of your own, or use a private VPN')
    if not a.is_global:
        return (f"your router is behind another router (its own address is {ip}), so the port has to be opened on that one too: "
                "it may be your provider's box. Do it there by hand, or set that box to bridge mode")
    return ''


def public_address():
    """This connection's address, as an outside website sees it."""
    with urllib.request.urlopen(urllib.request.Request(WHO_AM_I, headers={'User-Agent': 'romtools'}), timeout=10) as r:
        ip = r.read(100).decode('ascii', 'replace').strip()
    ipaddress.ip_address(ip)
    return ip


# ------------------------------------------------------------------ while hosting
class Port:
    """Keeps the port open while the host runs. What it did is in port.json, for the window."""
    def __init__(self, folder, port, tell):
        self.file, self.port, self.tell = os.path.join(folder, 'port.json'), port, tell
        self.router, self.renew, self.state = None, 0, {}

    def note(self, **new):
        self.state = dict({'Port': self.port, 'Time': int(time.time())}, **new)
        with open(self.file + '.part', 'w', encoding='utf-8') as f:
            json.dump(self.state, f)
        os.replace(self.file + '.part', self.file)

    def open(self):
        """Opens it, or renews it. Never raises."""
        first = not self.state.get('Open')
        try:
            net = network()
            self.router = find_router(net)
            lasts = self.router.open(self.port)
            ip = self.router.outside()
            why = behind(ip)
            self.note(Open=True, Reachable=not why, Outside=ip, Why=why, How=self.router.how, Address=net['Address'], Lasts=lasts)
            self.renew = time.time() + (lasts / 2 if lasts else LEASE)
            if first:
                self.tell(f'  Port {self.port} is open on your router ({self.router.how}).' + (f' But {why}.' if why else f" From outside, your devices use {ip}, port {self.port}."))
        except (NoRouter, OSError, ValueError) as e:
            why = str(e) or 'the router did not answer'
            if first and self.state.get('Why') != why:
                self.tell(f'  Port {self.port} could not be opened on your router: {why}. To do it by hand: Internet... in the window, or romtools host internet.')
            self.note(Open=False, Reachable=False, Outside='', Why=why, How='')
            self.renew = time.time() + 600
        return self.state

    def start(self):
        """Keeps it open in the background: a router can take its time to answer."""
        self.over = threading.Event()

        def keep():
            while not self.over.is_set():
                if time.time() >= self.renew:
                    self.open()
                self.over.wait(1)
        self.thread = threading.Thread(target=keep, daemon=True)
        self.thread.start()
        return self

    def stop(self):
        self.over.set()
        self.thread.join(20)
        self.close()

    def close(self):
        """Closes it again, also one an earlier run left open. Never raises."""
        try:
            old = self.state or read(os.path.dirname(self.file))
            if old.get('Open'):
                (self.router or find_router()).close(int(old['Port']))
                self.tell(f"  Port {old['Port']} is closed again on your router.")
        except (NoRouter, OSError, ValueError, KeyError) as e:
            self.tell(f'  The router was not reached to close the port again ({e})' + ('; it closes by itself within the hour.' if self.state.get('Lasts') else '.'))
        self.state = {}
        if os.path.exists(self.file):
            os.remove(self.file)


def read(folder):
    try:
        with open(os.path.join(folder, 'port.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# ------------------------------------------------------------------ by hand
def guide(net, port, public='', state=None, password=''):
    """The steps to do it yourself, with this network's details filled in."""
    me, router = net['Address'] or '(this computer\'s address: ipconfig, or ip addr)', net['Router'] or "(your router's address: the Default Gateway in ipconfig)"
    out = public or (state or {}).get('Outside') or ''
    lines = ['YOUR NETWORK',
             f"  This computer      {net['Name']}, {me}",
             f'  Router             {router}',
             f'  Port               {port} (TCP)',
             f"  Public address     {out or 'not looked up yet'}"]
    if net['Vpn']:
        lines += ['', f"  NOTE: a VPN seems to be on (this computer reaches the internet as {net['Vpn']}). The public address shown to websites is then",
                  '  the VPN\'s, not yours. Turn the VPN off to look yours up. Some VPNs also block devices from coming in.']
    why = (state or {}).get('Why')
    if why:
        lines += ['', f'  NOTE: {why}.']
    if public and state and state.get('Outside') and is_public(state['Outside']) and public != state['Outside'] and not net['Vpn']:
        lines += ['', f"  NOTE: the router says {state['Outside']}, websites see {public}. Your provider may be sharing addresses: then a port can't be opened."]
    lines += ['', 'OPEN THE PORT ON YOUR ROUTER',
              f'  1. In a browser, open http://{net["Router"] or "ROUTER"} and log in. The name and password are often on a sticker on the router.',
              '  2. Give this computer a fixed address, so the rule keeps working: look for "DHCP reservation", "Address reservation" or',
              f'     "Static lease", pick {net["Name"]} and keep {me}.',
              '  3. Look for "Port forwarding", "Virtual server" or "NAT" (often under Advanced, Firewall or Security). Add a rule:',
              f'       Name              {NAME}',
              '       Protocol          TCP',
              f'       External port     {port}',
              f'       Internal address  {me}',
              f'       Internal port     {port}',
              '  4. Save. Some routers restart. Never put this computer in the "DMZ": that opens every port.',
              '', 'LET IT THROUGH THIS COMPUTER\'S FIREWALL']
    if os.name == 'nt':
        lines += ['  Windows asks about rclone the first time you host: allow it. If you missed that, in PowerShell as administrator:',
                  f'    New-NetFirewallRule -DisplayName "{NAME}" -Direction Inbound -Protocol TCP -LocalPort {port} -Action Allow']
    elif platform.system() == 'Darwin':
        lines += ['  System Settings > Network > Firewall > Options: allow incoming connections for rclone.']
    else:
        lines += [f'  With ufw:        sudo ufw allow {port}/tcp', f'  With firewalld:  sudo firewall-cmd --permanent --add-port={port}/tcp && sudo firewall-cmd --reload']
    lines += ['', 'TRY IT',
              '  1. Keep hosting on. Use a device that is NOT on your network, such as a laptop on your phone\'s hotspot. From home it may fail',
              '     even when it works from outside.',
              f"  2. There, add this computer as a server: {out or 'your public address'}, port {port}, \"It is a ROM tools host\".",
              '     Paired already: press Test. Not yet: press Pair a device here and Pair... there.',
              f'  3. Compare the fingerprint with the one shown on this computer.{" " + password if password else ""}',
              '', 'IF YOUR ADDRESS CHANGES',
              '  Many providers change it now and then. Free "dynamic DNS" services (many routers have one built in) give it a name that',
              '  follows along; use that name on your devices.',
              '', 'NO PORT CAN BE OPENED, OR YOU WOULD RATHER NOT',
              '  A private VPN between your own devices works without opening anything, and is safer: nobody else can even try to log in.',
              '  Install Tailscale (tailscale.com) or WireGuard on this computer and your devices, and add this computer by its VPN address.',
              '  (With Tailscale they count as outside your network, so they are asked for the internet password too.)',
              '  Mobile and satellite connections often share one address between customers; then this is the way.']
    return '\n'.join(lines)
