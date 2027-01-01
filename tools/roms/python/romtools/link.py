"""Link: two hosts that don't have to know each other yet can pull from each other, set up by a computer both of them trust.

On each host, once:      romtools host vouch NAME  and  romtools host add-servers NAME   (--remove: no more)
On that computer (NAME): romtools vouch link HOST HOST     each gets the other among its servers, and is let in there, pull only
Also:                    romtools vouch links | unlink HOST HOST

Nothing is pulled by itself. A server that is on a host's list already is never changed, and only what a link added goes when it is taken back."""

# How it goes. A may vouch and add servers at X and at Y. In A's own box at each of them (the login 'vouch', see vouch.py):
#   X -> A   about.json         whether A may do this here, and the public key X logs in with elsewhere
#   A -> X   <id>.link.json     Y's name, address and host key (a server for X), and the key Y logs in with (a device for X)
#   A -> X   <id>.unlink.json   both go again
#   X -> A   <id>.linked.json   how it stands
# Each host keeps what it added itself (links.json), so that nothing else can be taken away through a link.
import json
import os
import re
import threading
import time

from . import common as C
from . import host_login as L
from . import vouch as V
from .common import say

MINE = os.path.join(C.USER_DIR, 'links.json')   # what this computer linked
MOST = 100     # links one computer can have at a host
SINCE = '2.29.0'
OFF_THERE = 'May add servers here is off for this computer on that host'


def client_key():
    """The public key this computer logs in with elsewhere ('kind blob'); it is made when there is none."""
    from . import remote as RM
    return ' '.join(RM.public_key(RM.make_key()[0]).split()[:2])


def good_key(key):
    """'kind blob' when it is a public key, else ''."""
    from .host import parse_key
    try:
        return ' '.join(parse_key(key)) if re.match(r'(ssh-|ecdsa-)', str(key or '')) else ''
    except SystemExit:
        return ''


# ------------------------------------------------------------------ the host's side (X)
class Links:
    """Run by the host: does what the computers ask that may vouch and add servers here."""
    def __init__(self, s):
        from . import host as H
        self.H, self.file, self.boxes = H, os.path.join(H.HOST_DIR, 'links.json'), os.path.join(H.HOST_DIR, 'vouch')
        d = V._json(self.file, 5000000) or {}
        self.all = {i: x for i, x in d.items() if re.fullmatch(V.ID, i) and isinstance(x, dict) and {'By', 'Host', 'Port', 'Key', 'Client', 'State'} <= set(x)}
        self.found, self.busy = {}, set()   # {id: what a look at the other host gave}, from a thread; those being looked at
        self.renew(s)

    def renew(self, s):
        """At the start, and when the devices change."""
        self.may, self.add = {}, set()
        for d in s['Devices']:
            if d.get('MayVouch'):
                i = L.device_id(d['Key'])
                self.may[i] = d['Name']
                about = {'Allowed': False}
                if d.get('MayAddServers'):
                    try:
                        about = {'Allowed': True, 'Client': client_key()}
                        self.add.add(i)
                    except (SystemExit, OSError) as e:
                        about['Why'] = str(e)
                p = os.path.join(self.boxes, i, 'about.json')
                if V._json(p) != about:
                    self.H._write(p, about)
        for i, x in self.all.items():
            if x['By'] in self.may:
                self.tell(i)

    def save(self):
        if self.all or os.path.exists(self.file):
            self.H._write(self.file, self.all)

    def tell(self, i, state=None):
        x = self.all.get(i) or state
        self.H._write(os.path.join(self.boxes, x['By'], i + '.linked.json'), {k: x[k] for k in ('State', 'Why', 'Reach', 'Outside', 'HadServer', 'HadDevice') if k in x})

    def work(self):
        for by in list(self.may):
            box = os.path.join(self.boxes, by)
            names = os.listdir(box) if os.path.isdir(box) else []
            for what in ('link', 'unlink'):   # (in this order, when they come together)
                for n in names:
                    m = re.fullmatch(f'({V.ID})\\.{what}\\.json', n)
                    q = V.Invites.take(os.path.join(box, n)) if m else None
                    if q is not None:
                        getattr(self, what)(by, m.group(1), q)
        for i in list(self.found):
            got = self.found.pop(i)
            self.busy.discard(i)
            if i in self.all:
                self.all[i].update(got)
                self.save()
                if self.all[i]['By'] in self.may:
                    self.tell(i)

    def refuse(self, by, i, why):
        self.tell(i, {'By': by, 'State': 'no', 'Why': why})

    def link(self, by, i, q):
        from . import remote as RM, twoway
        if i in self.all:
            if self.all[i]['By'] == by:   # (asked again: looked at again)
                self.look(i)
                self.tell(i)
            return
        if by not in self.add:
            return self.refuse(by, i, OFF_THERE)
        if sum(x['By'] == by for x in self.all.values()) >= MOST:
            return self.refuse(by, i, 'it has too many links already')
        h, client = (V.clean_hosts([q]) or [None])[0], good_key(q.get('Client'))
        if not h or not client:
            return self.refuse(by, i, 'it could not read what was asked')
        if L.device_id(h['Key']) == twoway.host_id() or client == client_key():
            return self.refuse(by, i, 'that is this host itself')
        s = self.H.read_settings()
        a = next((d for d in s['Devices'] if L.device_id(d['Key']) == by and d.get('MayVouch') and d.get('MayAddServers')), None)
        if not a:   # (taken back this very moment)
            return self.refuse(by, i, OFF_THERE)
        known = RM.known_keys(h)
        if known and h['Key'] not in [b for _, b in known]:
            return self.refuse(by, i, 'another key is remembered there for the address of the other host')
        x = {'By': by, 'Peer': h['Name'], 'Host': h['Host'], 'Port': h['Port'], 'Key': h['Key'], 'Client': client, 'State': 'on'}
        # the other one as a server of this computer. One that is there already stays as it is, whatever its address
        r = V.server_at(h) or next((r for r in RM.read_remotes() if r.get('ToolsHost') and h['Key'] in [b for _, b in RM.known_keys(r)]), None)
        if r and RM.needs_pairing(r):
            return self.refuse(by, i, f"{RM.title(r)} is on its list of servers already, but without a key: pair it there, or remove it")
        if r:
            x['HadServer'] = True
        else:
            V.trust_key(h, known)
            r = dict(V.new_server(h), Key=RM.key_file(), Agent=False, AddedBy=a['Name'])
            RM.save_remote(r)
            x['Server'] = r['Name']
        # and as a device of this host
        blob = client.split()[1]
        if any(d['Key'] == blob for d in s['Devices']):
            x['HadDevice'] = True
        else:
            name = self.H.free_name(h['Name'], s['Devices'])
            self.H.add_device(name, client, {'VouchedBy': a['Name'], 'VouchedKey': a['Key'], 'PullOnly': True, 'Link': i})
            x['Device'] = name
        self.all[i] = x
        self.save()
        V.Invites.line(f"{a['Name']} linked this host with {h['Name']}: {RM.title(r)} is {'on your list of servers already' if x.get('HadServer') else 'now on your list of servers'}, and "
                       f"{'could log in here already' if x.get('HadDevice') else 'may log in here, pull only'}. Nothing is copied by itself")
        self.look(i)
        self.tell(i)

    def look(self, i):
        """Can this host reach the other one at that address? Found out in the background."""
        x = dict(self.all[i])
        if i in self.busy:
            return
        self.busy.add(i)

        def go():
            from . import remote as RM
            r = {'Name': 'link', 'Host': x['Host'], 'Port': x['Port'], 'ToolsHost': True}
            end = time.time() + 6
            while True:
                try:
                    why = '' if x['Key'] in [b for _, b in RM.scan_keys(r)] else 'another computer answers at that address'
                except (Exception, SystemExit):
                    why = 'it does not answer there'
                    if time.time() < end:   # (it was linked this very moment too, and starts its connections again)
                        time.sleep(1)
                        continue
                break
            self.found[i] = {'Reach': why, 'Outside': RM.is_outside(r)}
        self.all[i].pop('Reach', None)
        threading.Thread(target=go, daemon=True).start()

    def unlink(self, by, i, q):
        from . import remote as RM
        x = self.all.get(i)
        if x and x['By'] != by:
            return
        if x:
            # only what the link added, as long as it is still that
            r = next((r for r in RM.read_remotes() if x.get('Server') and r.get('ToolsHost') and r.get('AddedBy') and
                      (r['Name'] == x['Server'] or (r['Host'], int(r.get('Port') or 22)) == (x['Host'], x['Port']))), None)
            if r:
                RM.delete_remote(r['Name'])
            d = next((d for d in self.H.read_settings()['Devices'] if d.get('Link') == i), None)
            if d:
                self.H.revoke(d['Name'])
            del self.all[i]
            self.save()
            V.Invites.line(f"{self.may[by]} took the link with {x['Peer']} back" + (f': {x["Peer"]} is off your list of servers' if r else '') + (', and can not log in here any more' if d else ''))
        self.tell(i, {'By': by, 'State': 'gone'})


# ------------------------------------------------------------------ A's side
def mine():
    """What this computer linked: [{Id, Made, Want: 'on' or 'off', Why, Sides: {remote: {Title, Host, Port, State, Why...}}}]."""
    return [x for x in (V._json(MINE, 5000000) or {}).get('Links') or [] if isinstance(x, dict) and len(x.get('Sides') or {}) == 2]


def _change(i, fn):
    """fn(link) changes one of them; when it gives False it is over, and off the list. Returns it, or None when there is none."""
    with C.only_one(MINE):
        ls = mine()
        x = next((x for x in ls if x['Id'] == i), None)
        if x and fn(x) is False:
            ls.remove(x)
            x['Over'] = True
        V._write_mine(MINE, {'Links': ls})
    return x


def _about(r):
    """What a host says about linking: (its answer, why not). Asks nothing."""
    why = V.may(r)
    if why:
        return None, why
    from . import remote as RM
    rclone = RM.need_rclone()
    q, why, _ = V._again(r, rclone, lambda env: V._get(rclone, env, 'about.json'))
    if q is None:
        return None, f'its ROM tools are older than {SINCE}' if 'not found' in why or 'no such' in why.lower() else why
    if not q.get('Allowed'):
        return None, str(q.get('Why') or OFF_THERE)
    return (q, '') if good_key(q.get('Client')) else (None, 'it did not give its key')


def may(r):
    """'' when this computer may link that host; else why not."""
    return _about(r)[1]


def between(a, b):
    """The link between these two remotes (names), or None."""
    return next((x for x in mine() if set(x['Sides']) == {a, b}), None)


def make(r1, r2, at=None):
    """Links two hosts. at: {remote: (host, port)} where the OTHER one finds it, when that is not where this computer does.
    Returns (the link, {})  or (None, {remote: why not})."""
    from . import remote as RM
    import secrets
    if r1['Name'] == r2['Name'] or V.host_key(r1) and V.host_key(r1) == V.host_key(r2):
        raise SystemExit('Pick two different hosts.')
    old = between(r1['Name'], r2['Name'])
    if old and old['Want'] == 'off':
        raise SystemExit('The last link between these two is still being taken back: one of them was not reached yet.')
    if old:
        return look(old, True), {}
    got = V._each([r1, r2], _about)
    bad = {n: (x[1] if isinstance(x, tuple) else str(x)) for n, x in got.items()}
    bad = {n: w for n, w in bad.items() if w}
    if bad:
        return None, bad
    x = {'Id': secrets.token_hex(16), 'Made': int(time.time()), 'Want': 'on', 'Why': '', 'Sides': {}}
    for r in (r1, r2):
        h, p = (at or {}).get(r['Name']) or (r['Host'], r.get('Port') or 22)
        x['Sides'][r['Name']] = {'Title': RM.title(r), 'Host': h, 'Port': int(p), 'Key': V.host_key(r), 'Client': got[r['Name']][0]['Client'], 'State': 'wait', 'Why': ''}
    with C.only_one(MINE):
        V._write_mine(MINE, {'Links': mine() + [x]})
    return look(x), {}


def waiting(x):
    """The remotes that still have to be told."""
    return [n for n, s in x['Sides'].items() if (s['State'] not in ('on', 'no') if x['Want'] == 'on' else s['State'] != 'gone')]


def looking(s):
    """That host is linked, and still finds out whether it reaches the other one."""
    return s['State'] == 'on' and 'Reach' not in s


def look(x, again=False):
    """Tells the hosts what they don't know yet, and how it stands there. again: those that have it look once more whether they reach
    each other. Returns the link as it is now (Over: gone at both, and off the list)."""
    from . import remote as RM
    rclone, rs = RM.rclone_exe(), {r['Name']: r for r in RM.read_remotes()}
    if not rclone:
        return x
    on, names = x['Want'] == 'on', list(x['Sides'])
    todo = [n for n in names if n in waiting(x) or on and (again or looking(x['Sides'][n]))]

    def one(r):
        n = r['Name']
        other = x['Sides'][next(o for o in names if o != n)]
        tell = n in waiting(x) or again and not looking(x['Sides'][n])
        data = {'Name': other['Title'], 'Host': other['Host'], 'Port': other['Port'], 'Key': other['Key'], 'Client': other['Client']} if on else {'Off': True}

        def act(env):
            if tell:
                why, refused = V._put(rclone, env, f"{x['Id']}.{'link' if on else 'unlink'}.json", data)
                if why:
                    return None, why, refused
            q, why, refused = None, '', False
            for k in range(18):   # (the host starts its connections again when a device is added; and an address where nobody is takes it some 10 seconds)
                time.sleep(.7)
                q, why, refused = V._get(rclone, env, x['Id'] + '.linked.json')
                if refused or q and (q.get('State') in ('no', 'gone') or on and q.get('State') == 'on' and ('Reach' in q or k > 16)):
                    break
            return q, why, refused
        q, why, refused = V._again(r, rclone, act)
        if refused:   # (disconnected for some minutes, or is the right gone?)
            why = V.may(r) or why
            refused = why.startswith('not allowed')
        return q, why, refused
    res = V._each([rs[n] for n in todo if n in rs], one)

    def note(new):
        for n in todo:
            s, got = new['Sides'][n], res.get(n)
            q, why, refused = got if isinstance(got, tuple) else (None, str(got or 'it is not among your servers any more'), n not in rs)
            if q and q.get('State') in ('on', 'no', 'gone') and not (new['Want'] == 'on' and q['State'] == 'gone'):
                for k in ('Reach', 'Outside', 'HadServer', 'HadDevice'):
                    s.pop(k, None)
                s.update({k: q[k] for k in ('State', 'Reach', 'Outside', 'HadServer', 'HadDevice') if k in q}, Why=C.clean_name(q.get('Why')) if q.get('Why') else '')
            elif refused:   # (nothing can be told there any more)
                s.update(State='no' if new['Want'] == 'on' else 'gone', Kept=new['Want'] == 'off', Why='this computer may not vouch there any more' if n in rs else why)
            else:
                s['Why'] = '' if 'not found' in why or 'no such file' in why.lower() else why
        if new['Want'] == 'on' and any(s['State'] == 'no' for s in new['Sides'].values()):   # (both or neither)
            new['Want'] = 'off'
            new['Why'] = '; '.join(f"{s['Title']}: {s['Why']}" for s in new['Sides'].values() if s['State'] == 'no')
            for s in new['Sides'].values():
                if s['State'] == 'no':
                    s['State'] = 'gone'
        if new['Want'] == 'off' and not waiting(new):
            return False
    new = _change(x['Id'], note)
    if new and x['Want'] == 'on' and new['Want'] == 'off' and waiting(new):
        new = look(new)
    return new or x


def take_back(x):
    """Both halves go; at a host that is off as soon as it is back."""
    def off(new):
        new['Want'] = 'off'
        for s in new['Sides'].values():
            s['State'] = 'wait'
    new = _change(x['Id'], off)
    return look(new) if new else None


def work():
    """Brings the hosts what they don't know yet (the window does this now and then)."""
    for x in mine():
        if waiting(x) or x['Want'] == 'on' and any(looking(s) for s in x['Sides'].values()):
            look(x)


def stands(x):
    """How it stands, in a few words."""
    late = [x['Sides'][n]['Title'] for n in waiting(x)]
    if x['Want'] == 'off':
        kept = [s['Title'] for s in x['Sides'].values() if s['State'] == 'gone' and s.get('Kept')]
        return (('not linked: ' + x['Why'] if x.get('Why') else 'taken back') + (f"; still to tell: {', '.join(late)}" if late else '')
                + (f"; not at {' and '.join(kept)}, which takes nothing from this computer any more: remove it there by hand" if kept else ''))
    if late:
        return f"still to tell: {', '.join(late)}"
    sides = list(x['Sides'].values())
    bad = [f"{a['Title']} can't reach {b['Title']}: {a['Reach']}" for a, b in (sides, sides[::-1]) if a.get('Reach')]
    pw = [f"{a['Title']} needs the internet password of {b['Title']}" for a, b in (sides, sides[::-1]) if a.get('Outside') and not a.get('Reach')]
    return 'linked' + (f"; {'; '.join(bad + pw)}" if bad + pw else ', and they reach each other' if all('Reach' in s for s in sides) else '; still looking whether they reach each other')


def title(x):
    return ' and '.join(s['Title'] for s in x['Sides'].values())


# ------------------------------------------------------------------ commands (romtools vouch link, links, unlink)
def run(a):
    from . import remote as RM
    if a.action == 'links':
        ls = mine()
        for x in ls:
            new = look(x, True) if x['Want'] == 'on' else look(x)
            say(f"{title(x)}: {stands(new or x)}")
        if not ls:
            say('No hosts are linked from this computer: romtools vouch link HOST HOST')
        return 0
    if len(a.names) != 2:
        raise SystemExit(f'Name two hosts: romtools vouch {a.action} HOST HOST')
    if a.action == 'unlink':
        names = [n.lower() for n in a.names]
        x = next((x for x in mine() if all(any(n in (k.lower(), s['Title'].lower()) for k, s in x['Sides'].items()) for n in names)), None)
        if not x:
            raise SystemExit('These two are not linked from this computer (romtools vouch links).')
        new = take_back(x)
        say(f"{title(x)}: {stands(new) if new else 'taken back'}")
        return 0
    rs, at = [RM.get_remote(n) for n in a.names], {}
    for t in a.at:
        n, _, where = t.partition('=')
        r = RM.get_remote(n)
        at[r['Name']] = V.split_address(where, r.get('Port') or 2022)
    x, bad = make(*rs, at)
    for n, why in bad.items():
        C.warn(f"{n}: {why.rstrip('.')}.")
    if not x:
        return 1
    say(f'{title(x)}: {stands(x)}')
    return 0 if x['Want'] == 'on' else 1
