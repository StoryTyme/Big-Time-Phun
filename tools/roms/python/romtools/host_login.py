"""Decides each login to your hosted collection: rclone serve sftp runs this file (--auth-proxy) with the login on its input,
and serves what it answers. It stands alone (no imports from the tools), so a login takes a moment, not seconds.

  collection   your collection, read only (nothing can be added, changed or deleted through it)
  send         the device's own arrivals folder: new games wait there until this computer adds them
  board        the device's own folder of the message board: the host puts the board in it and picks up messages (board.py)
  remove       the device's own requests folder: what it asks this computer to delete, checked against the delete password
               by the host itself (host.py); this login can't delete anything either
  pair         with the one-time code the host shows for ten minutes (Pair a device): a folder where a new device leaves
               its public key and a name. Nothing is let in by that: whoever sits at the host approves it, or not

  gate         where a device from outside your network shows it knows the internet password (host.py checks it). It gets a
               secret for that connection only, which its other logins must carry: collection.<secret>, send.<secret>...
  notice       only read: why a device that was let in before is turned away for the moment (host kick)

A device's key (host add-key) works on your own network. From outside it the internet password is needed too, unless you turned
that off; the home password works only on your own network. With the host set to your own network only, nothing from outside it gets in."""
import hashlib
import hmac
import ipaddress
import json
import os
import re
import sys
import time

HOME_NETS = [ipaddress.ip_network(n) for n in ('127.0.0.0/8', '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '169.254.0.0/16',
                                               '::1/128', 'fc00::/7', 'fe80::/10')]
MAX_TRIES, TRY_MINUTES = 10, 10   # wrong passwords from one address before it is refused for a while
STALE = 60                        # seconds without a sign of life from the host before every login is refused


def is_home(ip, gateways=()):
    """An address on your own network. Not the router's own: some routers put their address on what comes from the internet."""
    try:
        a = ipaddress.ip_address((ip or '').split('%')[0])
    except ValueError:
        return False
    a = getattr(a, 'ipv4_mapped', None) or a
    return str(a) not in gateways and any(a.version == n.version and a in n for n in HOME_NETS)


def local_only(s):
    """Whether only your own network is let in. Until it is chosen: yes, unless the internet was set up already."""
    v = s.get('LocalOnly')
    return v if isinstance(v, bool) else not s.get('OutsidePassword') and s.get('OutsideKeyOnly') is not True


def check_password(rec, pw):
    if not rec or not pw:
        return False
    import base64
    got = hashlib.pbkdf2_hmac('sha256', pw.encode('utf-8'), base64.b64decode(rec['Salt']), int(rec['Iterations']))
    return hmac.compare_digest(got, base64.b64decode(rec['Hash']))


def tries_file(d, ip):
    return os.path.join(d, 'tries', re.sub(r'[^0-9a-zA-Z.]', '_', ip or 'unknown') + '.txt')


def add_try(path):
    """Notes a failed try. Only the last ones count, so the file stays small however often somebody tries."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, encoding='ascii') as f:
            last = f.read().split()[-(MAX_TRIES * 2):]
    except (OSError, ValueError):
        last = []
    with open(path, 'w', encoding='ascii') as f:
        f.write('\n'.join(last + [f'{time.time():.0f}']) + '\n')


def stranger(d, q, ip, why):
    """Refuses a login without a key that is known here. An address outside your network that keeps trying is blocked until it has been
    quiet for a while: then nothing is looked at any more, and it is said once."""
    tries = tries_file(d, 'out-' + ip)
    was = recent_tries(tries)
    add_try(tries)
    if was >= MAX_TRIES:
        q['quiet'] = True
        return None, 'too many refused logins from this address'
    return None, why + (f'. That was {MAX_TRIES} refused logins: this address is blocked until it stops trying for {TRY_MINUTES} minutes' if was == MAX_TRIES - 1 else '')


def kicked_until(d, who):
    """Until when a device the host disconnected (host kick) is turned away, or 0."""
    for n in range(10):   # (it may be being saved right now)
        try:
            with open(os.path.join(d, 'kicked.json'), encoding='utf-8') as f:
                until = float(json.load(f).get(who) or 0)
            return until if until > time.time() else 0
        except FileNotFoundError:
            return 0
        except (OSError, ValueError, AttributeError, TypeError):
            time.sleep(.05)
    return 0


def recent_tries(path):
    try:
        with open(path, encoding='ascii') as f:
            return sum(1 for x in f.read().split() if float(x) > time.time() - TRY_MINUTES * 60)
    except (OSError, ValueError):
        return 0


def clean_code(code):
    return re.sub(r'[^A-Z0-9]', '', (code or '').upper())


def pair(d, q, ip):
    """A new device with the one-time code: its own folder, named after its address, which is all it can reach."""
    try:
        with open(os.path.join(d, 'pairing.json'), encoding='utf-8-sig') as f:
            p = json.load(f)
    except (OSError, ValueError):
        p = {}
    if time.time() > float(p.get('Until') or 0):
        return None, 'nobody is pairing a device here now (Pair a device, on the host)'
    tries = tries_file(d, 'pair')   # all addresses together: a code is guessed at ten times at most
    if recent_tries(tries) >= MAX_TRIES:
        return None, 'too many wrong pairing codes; start pairing again on the host'
    if q.get('public_key') or not check_password(p, clean_code(q.get('pass'))):
        os.makedirs(os.path.dirname(tries), exist_ok=True)
        with open(tries, 'a', encoding='ascii') as f:
            f.write(f'{time.time():.0f}\n')
        return None, 'a wrong pairing code'
    box = os.path.join(d, 'pairing', re.sub(r'[^0-9a-zA-Z.]', '_', ip.split('%')[0]) or 'unknown')
    os.makedirs(box, exist_ok=True)
    return {'type': 'local', '_root': box}, 'A new device'


def safe_name(who):
    """A device's folder: on the board, in the arrivals."""
    return re.sub(r'[^\w .()-]', '_', who).strip(' .') or 'device'


def device_id(key):
    return hashlib.sha256(key.encode('ascii', 'replace')).hexdigest()[:32]


def has_session(d, key, secret):
    """The device gave the internet password for this connection (host.py keeps the list, of hashes only)."""
    if not secret:
        return False
    mine = []
    for n in range(10):   # (it may be being saved right now)
        try:
            with open(os.path.join(d, 'sessions.json'), encoding='utf-8') as f:
                mine = json.load(f).get(device_id(key)) or []
            break
        except (OSError, ValueError, AttributeError):
            time.sleep(.05)
    h = hashlib.sha256(secret.encode('utf-8', 'replace')).hexdigest()
    return any(hmac.compare_digest(h, x['Hash']) and time.time() < x['Until'] for x in mine)


def knock(d, q, ip, i, home):
    """A new device with a code from a computer that may vouch here (vouch.py): a folder of its own, which is all it can reach."""
    tries = tries_file(d, 'knock-' + ip)
    if recent_tries(tries) >= MAX_TRIES:
        q['quiet'] = True
        return None, 'too many wrong codes from this address'
    x = {}
    for n in range(10):   # (it may be being saved right now)
        try:
            with open(os.path.join(d, 'invites.json'), encoding='utf-8') as f:
                x = json.load(f).get(i) or {}
            break
        except FileNotFoundError:
            break
        except (OSError, ValueError, AttributeError):
            time.sleep(.05)
    h = hashlib.sha256(str(q.get('pass') or '').encode('utf-8', 'replace')).hexdigest()
    if q.get('public_key') or not re.fullmatch(r'[0-9a-f]{32}', i) or time.time() > float(x.get('Until') or 0) or not hmac.compare_digest(h, str(x.get('Hash') or '')):
        add_try(tries)
        why = 'a wrong code, or one that ran out'
        return (None, why) if home else stranger(d, q, ip, why)
    box = os.path.join(d, 'knock', i, re.sub(r'[^0-9a-zA-Z.]', '_', ip.split('%')[0]) or 'unknown')
    os.makedirs(box, exist_ok=True)
    return {'type': 'local', '_root': box}, 'A new device'


def decide(d, q):
    """(the folder to serve as rclone's settings, None) or (None, why not)."""
    q['user'], _, secret = (q.get('user') or '').partition('.')   # (the secret is never written down)
    run_file = os.path.join(d, 'run.json')
    try:
        if time.time() - os.path.getmtime(run_file) > STALE:
            return None, 'the host is not running'
        with open(run_file, encoding='utf-8-sig') as f:
            run = json.load(f)
        for n in range(10):   # (it may be being saved right now)
            try:
                with open(os.path.join(d, 'settings.json'), encoding='utf-8-sig') as f:
                    s = json.load(f)
                break
            except PermissionError:
                if n == 9:
                    raise
                time.sleep(.05)
    except (OSError, ValueError):
        return None, 'the host is not running'
    user, ip, pull_only = q.get('user') or '', q.get('client_ip') or '', bool(s.get('NoPushes'))
    if local_only(s) and not is_home(ip, run.get('Gateways') or ()):   # (whatever it has to show)
        return stranger(d, q, ip, 'an address outside your network, and this host is for your own network only')
    if user == 'pair':
        return pair(d, q, ip)
    home = is_home(ip, run.get('Gateways') or ())
    if user == 'knock':
        return knock(d, q, ip, secret, home)
    refuse = (lambda why: (None, why)) if home else (lambda why: stranger(d, q, ip, why))
    if user not in ('collection', 'send', 'remove', 'board', 'gate', 'notice', 'vouch'):
        return refuse(f'no login named {user[:40]!r}')
    if q.get('public_key'):
        dev = next((x for x in s.get('Devices') or [] if x.get('Key') == q['public_key']), None)
        if not dev:
            return refuse('an unknown key')
        who = dev['Name']
        pull_only = pull_only or bool(dev.get('PullOnly'))
        free = home or s.get('OutsideKeyOnly') is True
        if user == 'gate':
            box = os.path.join(d, 'gate', device_id(dev['Key']), 'open' if free else 'ask')
            os.makedirs(box, exist_ok=True)
            return {'type': 'local', '_root': box}, who
        if not free and user != 'notice' and not has_session(d, dev['Key'], secret):
            return None, (f'{who} is outside your network and did not give the internet password this host has now (it was changed since, or its ROM tools are older than 1.21.0)' if s.get('OutsidePassword')
                          else f'{who} is outside your network, and no internet password is set here')
    elif user == 'gate':
        return None, 'the gate needs a key'
    elif user == 'vouch':
        return None, 'vouching needs a key'
    else:
        if not home:
            return refuse('a password from outside your network (a key is needed there)')
        tries = tries_file(d, ip)
        if recent_tries(tries) >= MAX_TRIES:
            return None, 'too many wrong passwords; try again later'
        if not check_password(s.get('HomePassword'), q.get('pass')):
            os.makedirs(os.path.dirname(tries), exist_ok=True)
            with open(tries, 'a', encoding='ascii') as f:
                f.write(f'{time.time():.0f}\n')
            return None, 'a wrong password'
        who = 'Home ' + ip
    if user == 'notice':
        box = os.path.join(d, 'notice', safe_name(who))
        os.makedirs(box, exist_ok=True)
        q['quiet'] = True
        return {'type': 'local', '_root': box}, who
    until = kicked_until(d, who)
    if until:
        return None, f"{who} was kicked, and can connect again at {time.strftime('%H:%M', time.localtime(until))}"
    if user == 'vouch':
        if not dev.get('MayVouch'):
            return None, f'{who} may not vouch for others here'
        box = os.path.join(d, 'vouch', device_id(dev['Key']))
        os.makedirs(box, exist_ok=True)
        return {'type': 'local', '_root': box}, who
    if user == 'collection':
        # two upstreams, both read only: a union needs two (the second holds just the note that says this is a ROM tools host)
        up = ' '.join('"' + p.replace('\\', '/').replace('"', '""') + ':ro"' for p in (run['Collection'], os.path.join(d, 'about-pull-only' if pull_only else 'about')))
        return {'type': 'union', '_root': '', 'upstreams': up, 'create_policy': 'ff', 'action_policy': 'all', 'search_policy': 'ff'}, who
    if user in ('send', 'remove') and pull_only:
        return None, f'{who} may only copy from here (' + ('all pushes are refused)' if s.get('NoPushes') else 'it is set to pull only)')
    if user == 'remove' and not s.get('DeletePassword'):
        return None, 'deletes are off here (no delete password is set)'
    safe = safe_name(who)
    if user == 'send':
        # its own arrivals folder, which its first game makes, with the note of what became of earlier ones (only read)
        notes = os.path.join(d, 'arrivals-notes', safe)
        os.makedirs(notes, exist_ok=True)
        up = ' '.join('"' + p.replace('\\', '/').replace('"', '""') + '"' for p in (os.path.join(run['Arrivals'], safe), notes + ':ro'))
        return {'type': 'union', '_root': '', 'upstreams': up, 'create_policy': 'ff', 'action_policy': 'epall', 'search_policy': 'ff'}, who
    box = os.path.join(d, 'board' if user == 'board' else 'requests', safe)
    os.makedirs(box, exist_ok=True)
    if user == 'board':   # a connected device looks every few seconds: noted here, not in the list of logins
        os.makedirs(os.path.join(d, 'seen'), exist_ok=True)
        with open(os.path.join(d, 'seen', safe + '.json'), 'w', encoding='utf-8') as f:
            json.dump({'Who': who}, f)
    return {'type': 'local', '_root': box}, who


def main():
    d = os.environ['ROM_HOST_STATE']
    q = json.loads(sys.stdin.buffer.read().decode('utf-8'))
    answer, who = decide(d, q)
    if answer and q.get('user') in ('board', 'gate', 'notice', 'vouch', 'knock'):
        print(json.dumps(answer))
        return 0
    if q.get('quiet'):   # (blocked: said already)
        print(who, file=sys.stderr)
        return 1
    try:
        with open(os.path.join(d, 'logins.txt'), 'a', encoding='utf-8') as f:
            f.write(json.dumps({'Time': int(time.time()), 'Ip': q.get('client_ip') or '', 'User': (q.get('user') or '')[:40],
                                'Ok': bool(answer), 'Who' if answer else 'Why': who}) + '\n')
    except OSError:
        pass
    if not answer:
        print(who, file=sys.stderr)
        return 1
    print(json.dumps(answer))
    return 0


if __name__ == '__main__':
    sys.exit(main())
