"""Hello: an open window tells the ROM tools hosts this computer is paired with that it is there, so they can show it half lit instead of
off (board.py: Open). A small file about once a minute, by key only. It never asks for a password and never connects: a host that wants
the internet password from here is left alone, and so is one that refuses. Nobody is ever disconnected by it."""
import json
import os
import tempfile
import threading
import time

from . import gems

EVERY, REFUSED = 60, 600   # seconds between two hellos to a host; and after one that didn't work


def hello(r):
    """True: said. False: not there. None: it can't be told from here."""
    from . import __version__, badges
    from . import common as C
    from . import remote as RM
    from .board import wears
    rclone = RM.rclone_exe()
    if not rclone or not r.get('ToolsHost') or RM.needs_pairing(r) or not RM.known_keys(r):
        return None
    if not gems.answers(r['Host'], r.get('Port') or 22):
        return False
    env = RM.rclone_env(dict(r, User='board'), rclone, gate=False)
    if RM.is_outside(r):
        res = RM._gate(rclone, ['cat', ':sftp:gate.json'], dict(env, RCLONE_SFTP_USER='gate'))
        try:
            if json.loads(res.stdout)['Need']:
                return None
        except (AttributeError, KeyError, TypeError, ValueError):
            return None
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, 'me.json')
        with open(f, 'w', encoding='utf-8') as out:   # (Once: older hosts don't take it for a connection)
            json.dump(dict({'Computer': C.own_name(), 'Version': __version__, 'Once': 1, 'Open': 1}, **wears(badges.level())), out)
        res = RM._gate(rclone, ['copyto', f, ':sftp:me.json'], env, 30)
    return True if res is not None and not res.returncode else None


class Hello:
    def __init__(self, app):
        self.app, self.next, self.busy = app, {}, set()
        app.root.after(4000, self.tick)

    def tick(self):
        a = self.app
        try:
            if a.say_hello.get() and not os.environ.get('ROMGUI_SNAPSHOT'):
                self.look(a.linked_names())
        finally:
            a.root.after(5000, self.tick)

    def look(self, linked=()):
        """linked: the servers it is connected to now, which know already."""
        from . import remote as RM
        for r in RM.read_remotes():
            k = r['Name'], r.get('Host'), r.get('Port'), r.get('Key')
            if r.get('ToolsHost') and r['Name'] not in linked and k not in self.busy and time.time() >= self.next.get(k, 0):
                self.busy.add(k)
                threading.Thread(target=self.say, args=(k, r), daemon=True).start()

    def say(self, k, r):
        said = None
        try:
            said = hello(r)
            if said is not None:
                self.app.watch.states[gems.Watch.key(r)] = gems.ON if said else gems.OFF
        except (Exception, SystemExit):
            pass   # (only something to show)
        self.next[k] = time.time() + (REFUSED if said is None else EVERY)
        self.busy.discard(k)
