"""Push to, or pull from, all of your own servers in one go (remote push --all, remote pull --all; the window's Push to all... and
Pull from all...).

One server after the other: a game pulled from the first is in your collection by the time the next one is looked at, so it is not
fetched twice (with --split they fetch at the same time: split.py). A server that is off, or not set up yet, is skipped, and one that has trouble doesn't stop the others. A push here never
deletes anything (--mirror works on one server at a time). A host decides itself what it takes, as always."""

import re
from concurrent.futures import ThreadPoolExecutor

from . import gems, remote as RM, rollup
from .common import many, say, warn


def not_ready(r, outside=None):
    """Why this server can't be used yet, or ''. outside: is it outside your network (looked up when not given)."""
    if RM.needs_pairing(r) and (not RM.known_keys(r) or (RM.is_outside(r) if outside is None else outside)):
        return 'not paired yet'
    from .handhelds import kind_of
    if kind_of(r) not in ('', 'Generic'):
        return 'a handheld: its games go by the Devices tab'
    return '' if RM.known_keys(r) else 'not tested yet'


def outside_ones(remotes):
    """The names of those outside your network."""
    with ThreadPoolExecutor(min(16, len(remotes) or 1)) as pool:
        return {r['Name'] for r, x in zip(remotes, pool.map(RM.is_outside, remotes)) if x}


def look(remotes):
    """{name: (does it answer, is it outside your network)}, all of them asked at the same time."""
    if not remotes:
        return {}
    with ThreadPoolExecutor(min(16, len(remotes))) as pool:
        found = pool.map(lambda r: (gems.answers(r['Host'], r.get('Port') or 22), RM.is_outside(r)), remotes)
        return {r['Name']: x for r, x in zip(remotes, found)}


def run(action, leave_out, one, together=None):
    """one(r) does it for one server and returns its exit code. leave_out: names or nicknames of servers to skip. together([servers]): does
    it for all of them at once, and returns {name: exit code of one that had trouble}, or None when they must go one after the other after all."""
    skip = {RM.get_remote(n)['Name'] for n in leave_out}
    remotes = RM.read_remotes()
    if not remotes:
        raise SystemExit('No servers saved yet (romtools remote add).')
    there = look([r for r in remotes if r['Name'] not in skip])
    told, todo, bad = {}, [], 0
    for r in remotes:
        if r['Name'] in skip:
            told[r['Name']] = 'left out, as you asked.'
            continue
        answers, outside = there[r['Name']]
        why = not_ready(r, outside)
        if why:
            told[r['Name']] = f"skipped: {why} ({'Pair...' if 'paired' in why else 'Test'} on the Servers tab, or romtools remote {'pair' if 'paired' in why else 'test'} {r['Name']})."
        elif not answers:
            told[r['Name']] = 'skipped: it does not answer (off, or out of reach).'
        else:
            todo.append(r)
    what = 'Push to' if action == 'push' else 'Pull from'
    codes = None
    if together and len(todo) > 1:
        for r in todo:
            RM.RESULTS.pop(r['Name'], None)
        codes = together(todo)
    if codes is not None:
        for r in todo:
            code, result = codes.get(r['Name']), RM.RESULTS.get(r['Name'])
            told[r['Name']] = ('not everything worked, see above. ' if code and result else '') + (result or ('failed, see above.' if code else 'nothing to do.'))
            bad += bool(code)
    for i, r in enumerate(todo if codes is None else [], 1):
        say(f'\n##### {what} {RM.title(r)} ({i} of {len(todo)})')
        RM.RESULTS.pop(r['Name'], None)
        try:
            code = one(r)
        except SystemExit as e:   # (its message; the others go on)
            code = e.code if isinstance(e.code, int) else 1
            if e.code and not isinstance(e.code, int):
                warn(f'{RM.title(r)}: {e.code}')
        result = RM.RESULTS.get(r['Name'])
        told[r['Name']] = ('not everything worked, see above. ' if code and result else '') + (result or ('failed, see above.' if code else 'nothing to do.'))
        bad += bool(code)
    say(f"\n{what} all: {len(todo) - bad} of {many(len(remotes), 'server', sep='')} done{f', {bad} with problems' if bad else ''}.")
    for r in remotes:
        say(f"  {RM.title(r)}: {told[r['Name']]}")
        if action == 'push' and re.match('skipped|pull only', told[r['Name']]):   # (the box at the end must not call that all clear)
            rollup.look(f"{RM.title(r)}: {told[r['Name']]}")
    return 1 if bad else 0
