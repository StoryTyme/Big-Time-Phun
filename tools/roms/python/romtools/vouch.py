"""Vouch: a computer you trust lets new ones in at your hosts, from where it is.

On the host, once:       romtools host vouch NAME            NAME may vouch for new devices here (--remove: no more)
On that computer (NAME): romtools vouch make HOST [HOST...]  makes one code for these hosts, waits for the new device, and asks you
On the new device:       romtools vouch use ADDRESS CODE     knocks at one of them; once you say yes, it is let in at all of them
Also:                    romtools vouch list | yes NAME | no NAME | cancel NAME
Two hosts that should
pull from each other:    romtools vouch link HOST HOST   (also: links, unlink HOST HOST; each has to allow it: host add-servers NAME)

A code that isn't used runs out after 24 hours. That is no limit on a connection: a device that was let in stays, until you revoke it on the
host. Nobody gets in with the code alone: the computer that made it has to say yes. A device from outside a host's network still needs that
host's internet password when it connects, and a host for its own network only stays so. For your own devices."""

# How it goes. A may vouch at B; C is new.
#   A -> B   as 'vouch' (its key):   <id>.invite.json   what the code is checked with (never the code), and a name for C
#   C -> B   as 'knock.<id>':        knock.json         C's public key; the password is worked out from the code and B's own key
#   B -> A   <id>.state.json         who knocked        B -> C  state.json, with a proof only a host that A told about the code can give
#   A -> all <id>.answer.json        yes, with C's key and the other hosts; or no
# The password for one host is of no use at another, nor to somebody in between who shows a key of his own.
import argparse
import hashlib
import hmac
import json
import os
import re
import shutil
import tempfile
import threading
import time

from . import common as C
from . import host_login as L
from .common import say, warn

PULL_ONLY = 'PullOnly'   # what a host says it can do (from 2.18.0), the word for it in a yes, and in the device's entry
HOURS, MOST = 24, 20                 # how long a code works that wasn't used; how many one computer can have open at a host
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'   # no 0/O or 1/I to mix up
LONG = 12                            # (a normal pairing code has 8)
MINE = os.path.join(C.USER_DIR, 'vouches.json')   # what this computer vouched for, without the codes
ID = r'[0-9a-f]{32}'


# ------------------------------------------------------------------ the code
def new_code():
    import secrets
    c = ''.join(secrets.choice(LETTERS) for _ in range(LONG))
    return '-'.join(c[i:i + 4] for i in range(0, LONG, 4))


def is_code(code):
    return len(L.clean_code(code)) == LONG


def _work(code, what):
    return hmac.new(L.clean_code(code).encode(), ('romtools vouch\n' + what).encode(), 'sha256').hexdigest()


def code_id(code):
    return _work(code, 'id')[:32]


def secret(code, host_key):
    """What C logs in with at the host that has this key."""
    return _work(code, 'knock\n' + host_key)


def proof(code, host_key):
    """What only a host that was told about the code can answer."""
    return _work(code, 'host\n' + host_key)


def _json(path, most=20000):
    try:
        if os.path.getsize(path) > most:
            return {}
        with open(path, encoding='utf-8-sig') as f:
            x = json.load(f)
        return x if isinstance(x, dict) else {}
    except ValueError:
        return {}
    except OSError:
        return None


def good_host(h):
    """An address another computer gave, or '': never something a program could take for a switch."""
    h = str(h or '').strip()
    return h if re.fullmatch(r'[A-Za-z0-9\[:][A-Za-z0-9.:_%\]-]{0,252}', h) else ''


def good_port(p):
    try:
        return int(p) if 1 <= int(p) <= 65535 else 0
    except (TypeError, ValueError):
        return 0


def split_address(text, port=2022):
    """('den.example', 2022) from what was typed; an IPv6 address with a port is written [address]:port."""
    t = (text or '').strip()
    m = re.fullmatch(r'\[([^\]]+)\](?::(\d+))?', t) or (re.fullmatch(r'([^:]+):(\d+)', t))
    h, p = (m.group(1), good_port(m.group(2) or port)) if m else (t, port)
    if not good_host(h) or not p:
        raise SystemExit('That is not an address: type it like 192.168.1.20 or den.example:2022.')
    return h, p


def clean_hosts(hosts):
    """The list of hosts that comes with a yes, checked."""
    out = []
    for h in hosts if isinstance(hosts, list) else []:
        if isinstance(h, dict) and good_host(h.get('Host')) and good_port(h.get('Port')) and re.fullmatch(r'[A-Za-z0-9+/]{40,2000}={0,2}', str(h.get('Key') or '')):
            out.append({'Name': C.clean_name(h.get('Name')) or 'Host', 'Host': good_host(h['Host']), 'Port': good_port(h['Port']), 'Key': h['Key']})
    return out[:50]


# ------------------------------------------------------------------ the host's side (B)
class Invites:
    """Run by the host: takes invitations from the computers that may vouch, passes on who knocks, and does what they answer."""
    def __init__(self, s, gateways=()):
        from . import host as H
        self.H, self.gateways, self.file = H, gateways, os.path.join(H.HOST_DIR, 'invites.json')
        self.boxes, self.doors = os.path.join(H.HOST_DIR, 'vouch'), os.path.join(H.HOST_DIR, 'knock')
        d = _json(self.file, 5000000) or {}
        self.all = {i: x for i, x in d.items() if re.fullmatch(ID, i) and isinstance(x, dict) and {'By', 'Hash', 'Until', 'State', 'Name'} <= set(x)}
        self.renew(s)

    def renew(self, s):
        """At the start, and when the devices change: what somebody asked who may not vouch any more is over."""
        self.may = {L.device_id(d['Key']): d['Name'] for d in s['Devices'] if d.get('MayVouch')}
        for i in [i for i, x in self.all.items() if x['By'] not in self.may]:
            self.drop(i)
        for b in os.listdir(self.boxes) if os.path.isdir(self.boxes) else []:
            if b not in self.may:
                shutil.rmtree(os.path.join(self.boxes, b), ignore_errors=True)
        for i in os.listdir(self.doors) if os.path.isdir(self.doors) else []:
            if i not in self.all:
                shutil.rmtree(os.path.join(self.doors, i), ignore_errors=True)
        self.save()
        for i in self.all:
            self.tell(i)   # (by a host that was updated in the meantime: it can do more now)

    def save(self):
        if self.all or os.path.exists(self.file):
            self.H._write(self.file, self.all)

    def drop(self, i):
        x = self.all.pop(i, None)
        shutil.rmtree(os.path.join(self.doors, i), ignore_errors=True)
        if x:
            p = os.path.join(self.boxes, x['By'], i + '.state.json')
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass

    def tell(self, i):
        """What A sees of it."""
        x = self.all[i]
        self.H._write(os.path.join(self.boxes, x['By'], i + '.state.json'), dict({k: x[k] for k in ('State', 'Name', 'Key', 'Computer', 'Ip', 'Home', 'Others') if k in x}, Can=[PULL_ONLY]))

    def work(self):
        now, was = time.time(), json.dumps(self.all)
        for i in [i for i, x in self.all.items() if x['Until'] < now]:
            if self.all[i]['State'] in ('open', 'knock'):
                self.line(f"The code {self.may.get(self.all[i]['By'], 'somebody')} made for {self.all[i]['Name']} ran out")
            self.drop(i)
        for by in list(self.may):
            box = os.path.join(self.boxes, by)
            names = os.listdir(box) if os.path.isdir(box) else []
            for what in ('invite', 'answer', 'cancel'):   # (in this order, when they come together)
                for n in names:
                    m = re.fullmatch(f'({ID})\\.{what}\\.json', n)
                    if m:
                        q = self.take(os.path.join(box, n))
                        if q is not None:
                            getattr(self, what)(by, m.group(1), q)
        for i, x in list(self.all.items()):
            self.door(i, x)
        if json.dumps(self.all) != was:
            self.save()

    @staticmethod
    def take(path):
        """What a file says, and it is gone; None: still being written."""
        try:
            q, old = _json(path), time.time() - os.path.getmtime(path) > 10
            if q is None or not q and not old:
                return None
            os.remove(path)
            return q
        except OSError:
            return None

    @staticmethod
    def line(text):
        say(f"  {time.strftime('%H:%M:%S')}  {text}")

    def invite(self, by, i, q):
        if i in self.all or sum(x['By'] == by and x['State'] in ('open', 'knock') for x in self.all.values()) >= MOST:
            return
        if not re.fullmatch('[0-9a-f]{64}', str(q.get('Hash') or '')) or not re.fullmatch('[0-9a-f]{64}', str(q.get('Proof') or '')):
            return
        self.all[i] = {'By': by, 'Hash': q['Hash'], 'Proof': q['Proof'], 'Name': self.H.device_name(q.get('Name') or 'New device'), 'Until': time.time() + HOURS * 3600, 'State': 'open'}
        self.save()   # (the login check reads it)
        self.tell(i)
        self.line(f"{self.may[by]} vouches for {self.all[i]['Name']}: it can knock here with its code, within {HOURS} hours")

    def cancel(self, by, i, q):
        x = self.all.get(i)
        if x and x['By'] == by and x['State'] in ('open', 'knock'):
            self.line(f"{self.may[by]} took back the code for {x['Name']}")
            self.drop(i)

    def answer(self, by, i, q):
        """A's yes or no. Its yes brings the key, so it counts where C didn't knock as well."""
        x = self.all.get(i)
        if not x or x['By'] != by or x['State'] not in ('open', 'knock'):
            return
        H = self.H
        s = H.read_settings()
        a = next((d for d in s['Devices'] if L.device_id(d['Key']) == by and d.get('MayVouch')), None)
        if not a:   # (taken back this very moment)
            return
        if q.get('Ok') is not True:
            x['State'] = 'no'
            self.line(f"{a['Name']} said no to {x['Name']}: it was not let in")
        else:
            try:
                if not re.match(r'(ssh-|ecdsa-)', str(q.get('Key') or '')):
                    raise SystemExit
                kind, blob = H.parse_key(q['Key'])
            except SystemExit:
                return
            had = next((d['Name'] for d in s['Devices'] if d['Key'] == blob), None)
            name = H.free_name(q.get('Name') or x['Name'], s['Devices'])
            pull = bool(a.get('PullOnly') or q.get(PULL_ONLY))   # (one that may only pull can't bring in one that may push)
            if not had:
                H.add_device(name, f'{kind} {blob}', dict({'VouchedBy': a['Name'], 'VouchedKey': a['Key']}, **({'PullOnly': True} if pull else {})))
            x.update(State='in', Key=f'{kind} {blob}', As=had or name, Hosts=clean_hosts(q.get('Hosts')))
            self.line(f"{had or name} is let in{', pull only' if pull and not had else ''}: {a['Name']} vouched for it")
        self.save()
        self.tell(i)

    def door(self, i, x):
        """C's side of it: each address that gave the right code has a folder."""
        d = os.path.join(self.doors, i)
        for ip in os.listdir(d) if os.path.isdir(d) else []:
            box = os.path.join(d, ip)
            q = self.take(os.path.join(box, 'knock.json')) if os.path.exists(os.path.join(box, 'knock.json')) else None
            if q and x['State'] in ('open', 'knock'):
                try:
                    if not re.match(r'(ssh-|ecdsa-)', str(q.get('Key') or '')):
                        raise SystemExit
                    key = ' '.join(self.H.parse_key(q['Key']))
                except SystemExit:
                    key = None
                if key and x['State'] == 'open':
                    x.update(State='knock', Key=key, Computer=self.H.device_name(q.get('Computer')), Ip=ip.replace('_', ':'), Home=L.is_home(ip.replace('_', ':'), self.gateways))
                    self.line(f"{x['Computer']} knocks from {x['Ip']}, with the code for {x['Name']}. Waiting for {self.may[x['By']]} to answer")
                    self.tell(i)
                elif key and key != x['Key'] and not x.get('Others'):
                    x['Others'] = True
                    self.line(f"Somebody else knocks from {ip.replace('_', ':')} with the same code. {self.may[x['By']]} is told")
                    self.tell(i)
            now = {'State': x['State'], 'Proof': x['Proof'], 'By': self.may[x['By']]}
            if x['State'] == 'in':
                now.update(Name=x['As'], Key=x['Key'], Hosts=(x.get('Hosts') or []) if ip.replace('_', ':') == x.get('Ip') else [])   # (the others: only for the one that was let in)
            if _json(os.path.join(box, 'state.json')) != now:
                self.H._write(os.path.join(box, 'state.json'), now)


# ------------------------------------------------------------------ talking to a host
class NeedsPassword(Exception):
    """The host is outside this network and wants its internet password, which isn't known here now."""


def _put(rclone, env, name, data):
    """('' when it is there, else why not, refused?)."""
    from . import remote as RM
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(data, f)
    try:
        res = RM._gate(rclone, ['copyto', f.name, ':sftp:' + name], env)
    finally:
        os.remove(f.name)
    return _why(res)


def _get(rclone, env, name):
    """(what the file says or None, why, refused?)."""
    from . import remote as RM
    res = RM._gate(rclone, ['cat', ':sftp:' + name], env)
    try:
        if res is not None and not res.returncode:
            return json.loads(res.stdout), '', False
    except ValueError:
        pass
    return (None,) + _why(res)


def _why(res):
    from . import remote as RM
    if res is None:
        return 'it does not answer', False
    if not res.returncode:
        return '', False
    err = (res.stderr or '').lower()
    for n, (pat, _) in enumerate(RM.HINTS[:3]):
        if re.search(pat, err):
            return ('it refused the login', 'its key is not the one remembered for it', 'it does not answer')[n], n == 0
    return RM._last_error(res.stderr), False


def _login(r, rclone):
    """rclone's settings for A's own box at a host. Asks nothing in a window: raises NeedsPassword."""
    from . import remote as RM
    r = dict(r, User='vouch')
    if not RM.is_outside(r):
        return RM.rclone_env(r, rclone, gate=False)
    if r['Name'] not in RM._secrets:
        q, why, _ = _get(rclone, dict(RM.rclone_env(r, rclone, gate=False), RCLONE_SFTP_USER='gate'), 'gate.json')
        if q is None:
            raise SystemExit(why or 'it does not answer')
        if q.get('Need') and not RM.given.get(r['Name'].lower()) and not RM.can_ask() and not any(x and k.startswith('ROM_INTERNET_PASSWORD') for k, x in os.environ.items()):
            raise NeedsPassword(r['Name'])
    try:
        return RM.rclone_env(r, rclone)
    except SystemExit:
        RM.given.pop(r['Name'].lower(), None)   # (a wrong one is not tried again)
        raise


def _again(r, rclone, act):
    """act(env); once more with a new session when the host refuses the old one (it was started again, say)."""
    from . import remote as RM
    out = act(_login(r, rclone))
    if out[-1] and RM._secrets.pop(r['Name'], None):
        out = act(_login(r, rclone))
    return out


# ------------------------------------------------------------------ A's side
def mine():
    """What this computer vouched for in the last day: [{Id, Name, Made, Until, Hosts: {remote: {...}}, Answer, Key}]."""
    return [v for v in (_json(MINE, 5000000) or {}).get('Vouches') or [] if isinstance(v, dict) and v.get('Until', 0) > time.time()]


def change(i, fn):
    """fn(v) changes one of them; it is saved. Returns it, or None when it is gone."""
    with C.only_one(MINE):
        vs = mine()
        v = next((v for v in vs if v['Id'] == i), None)
        if v:
            fn(v)
        _save(vs)
    return v


def _save(vs):
    _write_mine(MINE, {'Vouches': vs})


def _write_mine(path, data):
    C.mkdir(os.path.dirname(path))
    part = f'{path}.{os.getpid()}.part'
    with open(part, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    C.replace(part, path)


def host_key(r):
    """The host's own key as this computer remembers it, or ''."""
    from . import remote as RM
    ks = RM.known_keys(r)
    return next((b for t, b in ks if t == 'ssh-ed25519'), ks[0][1] if ks else '')


def cannot(r):
    """Why this computer can't vouch at a remote whatever it answers, or ''."""
    from . import remote as RM
    if not r.get('ToolsHost'):
        return 'not a ROM tools host'
    if RM.needs_pairing(r):
        return 'pair this computer with it first'
    return '' if host_key(r) else 'test it first, to trust its key'


def may(r):
    """'' when this computer may vouch there now; else why not."""
    from . import remote as RM
    why = cannot(r)
    if why:
        return why
    rclone = RM.need_rclone()
    q, why, refused = _get(rclone, dict(RM.rclone_env(r, rclone, gate=False), RCLONE_SFTP_USER='gate'), 'gate.json')
    if q is None:
        return why or 'it does not answer'
    if q.get('Vouch'):
        _trusted(r)
    return '' if q.get('Vouch') else 'not allowed there yet: on that host, tick May vouch for this computer (it needs version 2.17.0 or newer)'


def _trusted(r):
    """This computer may vouch at r; and may r's computer vouch here as well?"""
    from . import badges, twoway
    from .host import read_settings
    badges.earn('back')
    try:
        there = twoway.links().get(r['Name'])
        if there and any(d['Name'] == there and d.get('MayVouch') for d in read_settings()['Devices']):
            badges.earn('friends')
    except (Exception, SystemExit):
        pass   # (a badge is never worth an error)


def _each(items, fn):
    """fn on every item at once: {item's name: result}."""
    out = {}

    def one(r):
        try:
            out[r['Name']] = fn(r)
        except NeedsPassword:
            out[r['Name']] = 'its internet password is needed'
        except (Exception, SystemExit) as e:
            out[r['Name']] = str(e) or 'it does not answer'
    ts = [threading.Thread(target=one, args=(r,), daemon=True) for r in items]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return out


def make(remotes, name, at=None):
    """One code for these hosts. at: {remote: (host, port)} where the new device should look for them, when that is not where this
    computer finds them. Returns (code, the entry, {remote: why not})."""
    from . import remote as RM
    rclone, code, can = RM.need_rclone(), new_code(), {}
    i, name = code_id(code), (re.sub(r'\s+', ' ', name or '').strip() or 'New device')[:36]

    def one(r):
        why = may(r)
        if why:
            return why
        k = host_key(r)
        why, _ = _again(r, rclone, lambda env: _put(rclone, env, i + '.invite.json', {
            'Hash': hashlib.sha256(secret(code, k).encode()).hexdigest(), 'Proof': proof(code, k), 'Name': name}))
        end = time.time() + 20
        while not why and time.time() < end:
            q = _again(r, rclone, lambda env: _get(rclone, env, i + '.state.json'))[0]
            if q and q.get('State'):
                can[r['Name']] = q.get('Can') or []
                return ''
            time.sleep(.7)
        return why or 'it did not take the code (too many are open there already?)'
    res = _each(remotes, one)
    ok = [r for r in remotes if not res[r['Name']]]
    bad = {n: w for n, w in res.items() if w}
    if not ok:
        return None, None, bad
    v = {'Id': i, 'Name': name, 'Made': int(time.time()), 'Until': time.time() + HOURS * 3600, 'Answer': '', 'Key': '', 'Hosts': {}}
    for r in ok:
        h, p = (at or {}).get(r['Name']) or (r['Host'], r.get('Port') or 22)
        v['Hosts'][r['Name']] = {'Title': RM.title(r), 'Host': h, 'Port': int(p), 'State': 'open', 'Can': can.get(r['Name'], [])}
    with C.only_one(MINE):
        _save(mine() + [v])
    return code, v, bad


def look(v):
    """Asks the hosts how it stands, and brings them an answer they didn't have yet. Returns the entry as it is now."""
    from . import remote as RM
    rclone, rs = RM.rclone_exe(), {r['Name']: r for r in RM.read_remotes()}
    todo = [rs[n] for n, h in v['Hosts'].items() if n in rs and h['State'] in ('open', 'knock')]
    if not rclone or not todo:
        return v

    def one(r):
        def act(env):
            if v['Answer']:
                why, refused = _put(rclone, env, f"{v['Id']}.{'cancel' if v['Answer'] == 'cancel' else 'answer'}.json", answer_for(v))
                if why:
                    return None, why, refused
                if v['Answer'] == 'cancel':
                    return {'State': 'gone'}, '', False
            q, why, refused = None, '', False
            for _ in range(8 if v['Answer'] else 1):
                q, why, refused = _get(rclone, env, v['Id'] + '.state.json')
                if not v['Answer'] or refused or q and q.get('State') in ('in', 'no'):
                    break
                time.sleep(.7)
            return q, why, refused
        q, why, refused = _again(r, rclone, act)
        if refused:   # (disconnected for some minutes, or is the right gone?)
            why = may(r) or why
            refused = why.startswith('not allowed')
        return q, why, refused
    res = _each(todo, one)

    def note(new):
        for r in todo:
            h, x = new['Hosts'].get(r['Name']), res[r['Name']]
            if not h:
                continue
            q, why, refused = x if isinstance(x, tuple) else (None, str(x), False)
            if q and q.get('State') in ('open', 'knock', 'in', 'no', 'gone'):
                h.update({k: q.get(k) for k in ('State', 'Key', 'Computer', 'Ip', 'Home', 'Others', 'Can') if q.get(k) is not None}, Why='')
            elif refused:
                h.update(State='gone', Why='this computer may not vouch there any more')
            else:
                h['Why'] = '' if 'not found' in why or 'no such file' in why.lower() else why
    v = change(v['Id'], note) or v
    n = sum(h['State'] == 'in' for h in v['Hosts'].values()) if v['Answer'] == 'yes' else 0
    if n:
        from .badges import earn
        earn('who', *(['guests'] if n >= 3 else []), *(['distance'] if any(RM.is_outside(rs[n]) for n, h in v['Hosts'].items() if h['State'] == 'in' and n in rs) else []))
    return v


def answer_for(v):
    if v['Answer'] != 'yes':
        return {'Ok': False}
    return {'Ok': True, 'Key': v['Key'], 'Name': v['Name'], PULL_ONLY: bool(v.get(PULL_ONLY)), 'Hosts': [{'Name': h['Title'], 'Host': h['Host'], 'Port': h['Port'], 'Key': k} for h, k in ((h, _key_of(n)) for n, h in v['Hosts'].items()) if k]}


def _key_of(name):
    from . import remote as RM
    r = next((r for r in RM.read_remotes() if r['Name'] == name), None)
    return host_key(r) if r else ''


def knocker(v):
    """Who is at the door: {Key, Computer, Ip, Home, Fingerprint, Two}, or None. Two: the code was used by more than one computer."""
    from . import remote as RM
    at = [h for h in v['Hosts'].values() if h['State'] == 'knock' and h.get('Key')]
    if v['Answer'] or not at:
        return None
    return dict({k: at[0].get(k) for k in ('Key', 'Computer', 'Ip', 'Home')}, Fingerprint=RM.fingerprint(at[0]['Key'].split()[1]),
                Two=any(h.get('Others') for h in at) or len({h['Key'] for h in at}) > 1)


def answer(v, what, name=None, pull_only=False):
    """what: 'yes', 'no' or 'cancel'. Brings it to the hosts; one that is off gets it later, while the code lasts. pull_only: with a yes,
    the new device may copy from these hosts, and send or delete nothing."""
    k = knocker(v)
    if what == 'yes' and (not k or k['Two']):
        raise SystemExit('Nobody is at the door.' if not k else 'Two different computers used this code. Say no, and make a new one.')
    old = [h['Title'] for h in v['Hosts'].values() if h['State'] in ('open', 'knock') and PULL_ONLY not in (h.get('Can') or [])]
    if what == 'yes' and pull_only and old:   # (they would let it in with the right to push)
        raise SystemExit(f"Nobody was let in yet: the ROM tools of {', '.join(old)} are older than 2.18.0, and know no Pull only here. Update them there first, or let it in without Pull only.")

    def note(x):
        x['Answer'] = what
        if what == 'yes':
            x['Key'], x[PULL_ONLY] = k['Key'], bool(pull_only)
            x['Name'] = (re.sub(r'\s+', ' ', name or '').strip() or x['Name'])[:36]
    v = change(v['Id'], note)
    if v and k and what == 'no':
        from .badges import earn
        earn('bouncer')
    return look(v) if v else None


def over(v):
    """Nothing is left to do for it."""
    return all(h['State'] in ('in', 'no', 'gone') for h in v['Hosts'].values())


def stands(v):
    """How it stands, in a few words."""
    hs = list(v['Hosts'].values())
    n, late = sum(h['State'] == 'in' for h in hs), [h['Title'] for h in hs if h['State'] in ('open', 'knock')]
    if v['Answer'] == 'yes':
        return f'let in at {n} of {len(hs)}' + (f"; still to tell: {', '.join(late)}" if late else '')
    if v['Answer']:
        return ('taken back' if v['Answer'] == 'cancel' else 'turned down') + (f"; still to tell: {', '.join(late)}" if late else '')
    if knocker(v):
        return 'AT THE DOOR: ' + (knocker(v)['Computer'] or '')
    if not late:
        return 'over: ' + (next((h.get('Why') for h in hs if h.get('Why')), '') or 'the hosts let go of it')
    left = max(0, int(v['Until'] - time.time()))
    return f'waiting; the code works for another {left // 3600}:{left // 60 % 60:02} hours'


# ------------------------------------------------------------------ a host somebody trusted told about, among this computer's servers
def server_at(h):
    """The server this computer has at that address, or None."""
    from . import remote as RM
    return next((r for r in RM.read_remotes() if r.get('ToolsHost') and r['Host'].lower() == h['Host'].lower() and int(r.get('Port') or 22) == h['Port']), None)


def new_server(h):
    """A server to save for it, under a name that is still free."""
    from . import remote as RM
    base = re.sub(r'[^\w-]+', '-', h['Name']).strip('-').lower()[:30] or 'host'
    name, n, names = base, 2, {x for r in RM.read_remotes() for x in (r['Name'].lower(), (r.get('Nickname') or '').lower())}
    while name in names:
        name, n = f'{base}-{n}', n + 1
    nick = h['Name'] if h['Name'].lower() != name and h['Name'].lower() not in names else ''
    return {'Name': name, 'Nickname': nick, 'Host': h['Host'], 'Port': h['Port'], 'User': 'collection', 'Path': '', 'AutoPush': False, 'Systems': [], 'ToolsHost': True}


def trust_key(h, known):
    """Remembers its key, when none is known for it. False: that is no key."""
    import base64
    from . import remote as RM
    if known:
        return True
    b = base64.b64decode(h['Key'])
    kind = h.get('Kind') or b[4:4 + int.from_bytes(b[:4], 'big')].decode('ascii', 'replace')
    if not re.fullmatch(r'[a-z0-9-]+', kind):
        return False
    RM.remember_keys(h, [(kind, h['Key'])])
    return True


# ------------------------------------------------------------------ C's side
class Knock:
    """The new device: go() knocks, then look() until it returns something else than 'wait'."""
    def __init__(self, address, code, port=2022):
        if not is_code(code):
            raise SystemExit(f'That is not a code from Vouch: it has {LONG} letters and digits, such as K7QM-3XWP-9RTA.'
                             + (' This one is from Pair a device: add the host and press Pair... for that.' if len(L.clean_code(code)) == 8 else ''))
        self.host, self.port = split_address(address, port)
        self.code, self.why, self.saved, self.name, self.by, self.gone = code, '', [], '', '', 0

    def go(self):
        """'' when it knocked; else why not."""
        from . import remote as RM
        self.rclone = RM.need_rclone()
        r = {'Name': 'knock', 'Host': self.host, 'Port': self.port, 'User': 'knock.' + code_id(self.code)}
        self.d = tempfile.mkdtemp(prefix='romtools-knock')
        keys, known = RM.scan_keys(r), RM.known_keys(r)
        if known and not any(k in known for k in keys):
            return f"The key of {self.host} has changed since this computer last saw it. Nothing was sent. If you know why, remove its line from {RM.KNOWN_HOSTS}."
        # (it isn't trusted yet: that comes with its proof. A password for this key alone is all it gets)
        self.key = next((b for t, b in keys if t == 'ssh-ed25519'), keys[0][1])
        self.kind = next(t for t, b in keys if b == self.key)
        path, made = RM.make_key()
        self.mine, parts = path, RM.public_key(path).split()
        if len(parts) < 2:
            return f'No public key at {path}.pub.'
        self.print = RM.fingerprint(parts[1])
        kh = os.path.join(self.d, 'known')
        with open(kh, 'w', encoding='utf-8', newline='\n') as f:
            f.write(f'{RM._host_token(r)} {self.kind} {self.key}\n')
        env = {k: x for k, x in RM.rclone_env(dict(r, Key='', Agent=False), self.rclone, secret(self.code, self.key), gate=False).items()}
        self.env = dict(env, RCLONE_SFTP_KNOWN_HOSTS_FILE=kh)
        why, refused = _put(self.rclone, self.env, 'knock.json', {'Key': f'{parts[0]} {parts[1]}', 'Computer': C.own_name()})
        if refused:
            return ('The host did not take the code: it may be mistyped, used already, taken back, or older than 24 hours. Or the host is for its own network only, '
                    'or its ROM tools are older than 2.17.0.')
        if why:
            return f'{self.host} could not be reached: {why}.'
        for _ in range(12):
            q = _get(self.rclone, self.env, 'state.json')[0]
            if q:
                return self.proven(q)
            time.sleep(.7)
        return f'{self.host} did not answer. Is it still hosting? Try again.'

    def proven(self, q):
        if not hmac.compare_digest(str(q.get('Proof') or ''), proof(self.code, self.key)):
            return f'{self.host} could not prove that it is the host the code was made for. Somebody may be in between: nothing was saved.'
        self.by = C.clean_name(q.get('By'))
        return ''

    def look(self):
        """'wait', 'in', 'no' or 'over' (why says more)."""
        q, why, refused = _get(self.rclone, self.env, 'state.json')
        self.gone = 0 if q or 'not found' not in why else self.gone + 1   # (the host may know this login for some minutes after its folder went)
        if refused or self.gone > 1:
            self.why = 'The code was taken back, or ran out.'
            return 'over'
        if not q or self.proven(q):
            return 'wait'   # (not reached for a moment)
        if q.get('State') == 'no':
            return 'no'
        if q.get('State') != 'in':
            return 'wait'
        from . import remote as RM
        if str(q.get('Key') or '').split()[1:2] != RM.public_key(self.mine).split()[1:2]:
            self.why = 'Another computer was let in with this code.'
            return 'over'
        self.name = C.clean_name(q.get('Name'))
        hosts = clean_hosts(q.get('Hosts'))
        here = next((h for h in hosts if h['Key'] == self.key), None) or {'Name': self.host, 'Key': self.key}
        self.save([dict(here, Host=self.host, Port=self.port, Kind=self.kind)] + [h for h in hosts if h['Key'] != self.key])
        return 'in'

    def save(self, hosts):
        """Adds the hosts to this computer's servers. One it has already gets the key only."""
        from . import remote as RM
        for h in hosts:
            r = server_at(h)
            known = RM.known_keys(h)
            if known and h['Key'] not in [b for _, b in known]:
                self.saved.append((h['Name'], 'left alone: another key is remembered for its address'))
                continue
            r = r or new_server(h)
            if not trust_key(h, known):
                continue
            RM.save_remote(dict(r, Key=self.mine, Agent=False))
            self.saved.append((RM.title(r), ''))
        from .badges import earn
        earn('pair', 'fof')

    def end(self):
        shutil.rmtree(getattr(self, 'd', '') or 'no such folder', ignore_errors=True)


# ------------------------------------------------------------------ commands
def _named(name):
    vs = [v for v in mine() if (name or '').lower() in (v['Name'].lower(), v['Id'])] if name else [v for v in mine() if not v['Answer'] and not over(v)]
    if len(vs) != 1:
        raise SystemExit(('More than one fits; give' if vs else 'There is none like that. Give') + ' a name from: romtools vouch list')
    return vs[0]


def _tell(v):
    say(f"{v['Name']}: {stands(v)}")
    for h in v['Hosts'].values():
        say(f"  {h['Title']}: {dict(open='waiting', knock='it knocked', no='turned down', gone='over').get(h['State'], 'let in')}" + (f" ({h['Why']})" if h.get('Why') else ''))


def _ask(v, name=None, pull_only=False):
    k = knocker(v)
    say(f"\n{k['Computer']} is at the door, for {v['Name']}.\n  From: {k['Ip']}\n  Its key: {k['Fingerprint']}")
    if k['Two']:
        warn('Two different computers used this code. It was turned down; make a new one.')
        return answer(v, 'no')
    say('  The new device shows the same fingerprint; if they differ, it is not your device.')
    return answer(v, 'yes' if input(f"  Let it in{', pull only' if pull_only else ''}? [y/N] ").strip().lower() in ('y', 'yes') else 'no', name, pull_only)


def make_cmd(a):
    from . import remote as RM
    if not a.names:
        raise SystemExit('Name the hosts: romtools vouch make HOST [HOST...]')
    rs, at = [RM.get_remote(n) for n in a.names], {}
    for x in a.at:
        n, _, where = x.partition('=')
        r = RM.get_remote(n)
        at[r['Name']] = split_address(where, r.get('Port') or 2022)
    code, v, bad = make(rs, a.name, at)
    for n, why in bad.items():
        warn(f"{n}: {why.rstrip('.')}.")
    if not code:
        return 1
    h = next(iter(v['Hosts'].values()))
    say(f"Code: {code}   (for one new device, within {HOURS} hours; for {', '.join(x['Title'] for x in v['Hosts'].values())})")
    say(f"On the new device: Servers tab, Vouch..., I have a code. The host's address is {h['Host']}, port {h['Port']}.\n  Or: romtools vouch use {h['Host']}:{h['Port']} {code}")
    if any(x['Host'] and L.is_home(x['Host']) for x in v['Hosts'].values()):
        say('  An address of a home network, such as 192.168..., only works on that network. For a device elsewhere, give the one from outside: --at NAME=ADDRESS')
    if not RM.can_ask() or a.no_wait:
        say('Then say yes or no here: romtools vouch list, and romtools vouch yes.')
        return 0
    say('Waiting for it to knock... (Ctrl+C: later, with romtools vouch yes)')
    try:
        while not over(v):
            v = look(v)
            if knocker(v):
                v = _ask(v, None, a.pull_only)
                _tell(v)
                return 0
            time.sleep(4)
    except (KeyboardInterrupt, EOFError):
        say('\nThe code still works. Look again with: romtools vouch list')
        return 0
    _tell(v)
    return 1


def use_cmd(a):
    if len(a.names) != 2:
        raise SystemExit('Give the address of the host and the code: romtools vouch use den.example:2022 K7QM-3XWP-9RTA')
    k = Knock(*a.names)
    try:
        why = k.go()
        if why:
            warn(why)
            return 1
        say(f"Knocked at {k.host}. Now say yes on {k.by or 'the computer that made the code'}. It shows this key fingerprint:\n    {k.print}")
        while True:
            s = k.look()
            if s != 'wait':
                break
            time.sleep(3)
    except KeyboardInterrupt:
        say('\nStopped waiting. Do the same again with this code to go on.')
        return 1
    finally:
        k.end()
    if s != 'in':
        warn(k.why or 'It was turned down; nothing was changed.')
        return 1
    say(f'Let in{" as " + k.name if k.name else ""}. Saved to your servers:')
    for n, why in k.saved:
        say(f"  {n}{': ' + why if why else ''}")
    say('From outside a host\'s network, it also asks for its internet password, unless that is turned off there.')
    return 0


def add_parser(sub):
    p = sub.add_parser('vouch', help='Let a new device of yours in at your hosts, from a computer they trust.', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['make', 'use', 'list', 'yes', 'no', 'cancel', 'link', 'links', 'unlink'])
    p.add_argument('names', nargs='*', metavar='NAME', help='make: the hosts. use: the address and the code. yes, no, cancel: which one (none: the only one). link, unlink: two hosts.')
    p.add_argument('--name', default='', help='make, yes: what the hosts call the new device.')
    p.add_argument('--at', action='append', default=[], metavar='HOST=ADDRESS', help='make, link: where the new device (or the other host) finds this host, when it is not where this computer does (address or address:port).')
    p.add_argument('--pull-only', action='store_true', help='yes, and make when it waits: the new device may copy from these hosts, and send or delete nothing.')
    p.add_argument('--no-wait', action='store_true', help='make: only makes the code.')
    p.set_defaults(func=run)
    return p


def run(a):
    if a.action == 'make':
        return make_cmd(a)
    if a.action == 'use':
        return use_cmd(a)
    if a.action in ('link', 'links', 'unlink'):
        from .link import run as links
        return links(a)
    if a.action == 'list':
        vs = mine()
        for v in vs:
            _tell(look(v))
        if not vs:
            say('Nothing in the last 24 hours: romtools vouch make HOST')
        return 0
    v = look(_named(' '.join(a.names)))
    v = answer(v, a.action, a.name, a.pull_only)
    if v:
        _tell(v)
    return 0
