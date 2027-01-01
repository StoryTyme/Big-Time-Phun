"""Two computers that host for each other: this one is a client of that server, and that server is a client of this one. The windows show
such a computer once, connected when either connection is there, with one thread of direct messages, whichever board a message is on.

They are recognised by their keys, never by a name: a host tells its devices the ids (hashes) of its own client keys, and a device tells
a host the id of its host key. With an older version at the other end nothing is recognised, and both are shown, as before."""

import os
import re
import time

from . import board as B
from . import common as C

HOST_IDS = os.path.join(B.HOST_DIR, 'host-ids.json')   # {a device's folder: the id of its own host key}, from when it was last here
_kept = {}


def _key_id(path):
    from .host_login import device_id
    try:
        with open(os.path.expanduser(path), encoding='utf-8') as f:
            p = f.read().split()
        return device_id(p[1]) if len(p) > 1 else ''
    except (OSError, UnicodeError):
        return ''


def host_id():
    """The id of this computer's host key, or '' when it never hosted."""
    return _key_id(os.path.join(B.HOST_DIR, 'server_ed25519.pub'))


def client_ids():
    """The ids of the keys this computer logs in with elsewhere."""
    from . import remote as RM
    try:
        paths = [r['Key'] + '.pub' for r in RM.read_remotes() if r.get('ToolsHost') and r.get('Key')]
    except (SystemExit, OSError):
        paths = []
    return sorted({i for i in map(_key_id, paths) if i})


def is_id(x):
    return isinstance(x, str) and bool(re.fullmatch(r'[0-9a-f]{32}', x))


def links(remotes=None):
    """{the name of a saved server: the device here that is the same computer}. Looked up again every few seconds."""
    from . import remote as RM
    from .host import read_settings
    from .host_login import device_id, safe_name
    if time.time() - _kept.get('At', 0) < 3:
        return _kept['Links']
    out = {}
    try:
        devices = [d for d in read_settings()['Devices'] if d.get('Name') and d.get('Key')]
        by_key, ids = {device_id(d['Key']): d['Name'] for d in devices}, B.read(HOST_IDS)
        by_host = {ids[safe_name(d['Name'])]: d['Name'] for d in devices if is_id(ids.get(safe_name(d['Name'])))}
        for r in (RM.read_remotes() if devices else []) if remotes is None else remotes:
            if r.get('ToolsHost'):
                there = B.read(os.path.join(B.folder(r), B.BOARD)).get('Ids')
                name = next((by_key[i] for i in there if i in by_key), None) if isinstance(there, list) else None
                name = name or next((by_host[i] for i in (device_id(k) for _, k in RM.known_keys(r)) if i in by_host), None)
                if name:
                    out[r['Name']] = name
    except (SystemExit, OSError, TypeError, ValueError):
        pass   # (settings being written: next time)
    _kept.update(At=time.time(), Links=out)
    return out


def device_of(r):
    """What this computer's own board knows of a saved server that is one of its devices too ({} when it isn't): Now, Open, Version."""
    name = links().get(r['Name'])
    b = B.read(os.path.join(B.BOXES, B.HERE, B.BOARD)) if name else {}
    return next((d for d in b.get('Devices') or [] if d.get('Name') == name), {})


def newest_version(r, d):
    """The version of a server: as it said when this computer last talked to it, or as it said when it was last here (d: device_of)."""
    from .remote import version_of
    a, b = version_of(r), str(d.get('Version') or '')
    num = lambda v: [int(x) for x in re.findall(r'\d+', v)] if re.fullmatch(r'\d+(\.\d+)*', v) else []
    return b if num(b) > num(a) else a


def _between(m, a, b):
    return bool(m.get('To')) and a != b and {m['From'], m['To']} == {a, b}


def _renamed(board, a, b, to_a, to_b, src):
    """The direct messages between a and b on that board, with the names they have on the other one. Src: where they are."""
    return [dict(m, From=to_a if m['From'] == a else to_b, To=to_a if m['To'] == a else to_b, Src=src) for m in board.get('Messages') or [] if _between(m, a, b)]


def _plus(board, more):
    had = {m['Id'] for m in board.get('Messages') or []}
    return sorted((board.get('Messages') or []) + [m for m in more if m['Id'] not in had], key=B.exact)


def _ends(own, theirs):
    return B.server_name(own.get('Host')), theirs.get('You') or '', B.server_name(theirs.get('Host'))


def joined(own, key, theirs, device, on):
    """This computer's own board, with the thread it has with that device on the device's board. on: is it connected there?"""
    me, you, server = _ends(own, theirs)
    out = dict(own, Same=dict(own.get('Same') or {}, **{device: ['two', own.get('Host') or '', device]}),
               Devices=[dict(d, Now=bool(d.get('Now') or on)) if d['Name'] == device else d for d in own.get('Devices') or []])
    if you:
        out['Messages'] = _plus(own, _renamed(theirs, you, server, me, device, key))
    return out


def beside(theirs, own, device):
    """That computer's board as All boards shows it next to this one's: without what is shown there already."""
    _, you, server = _ends(own, theirs)
    return dict(theirs, Same={server: ['two', own.get('Host') or '', device]}, Devices=[d for d in theirs.get('Devices') or [] if d['Name'] != you],
                Messages=[m for m in theirs.get('Messages') or [] if not _between(m, you, server)])


def alone(theirs, own, device):
    """That computer's board in a window of its own: with the thread that is on this one's board."""
    me, you, server = _ends(own, theirs)
    out = dict(theirs, Same={server: ['two', own.get('Host') or '', device]})
    if you:
        out['Messages'] = _plus(theirs, _renamed(own, me, device, you, server, ''))
    return out


def reached(app):
    """The devices here that this computer is connected to as a client."""
    out = set()
    for key, device in links().items():
        c = app.connection_to(key)
        if c and c.status()[0] == 'on':
            out.add(device)
    return out
