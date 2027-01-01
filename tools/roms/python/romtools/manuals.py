"""manuals: the instruction manuals you have, sent along with an export. You keep them in a folder of your own, in any order, best with a folder for each
system. Each is matched to your games by its name; one that could be several games is asked about, and your answer is remembered. Nothing is downloaded,
and your files stay as they are: only the copy on a device gets the game's name, which is how a device finds it."""
import difflib
import json
import os
import re

from . import common as C
from . import picklists as P
from .common import say

KINDS = ('.pdf', '.cbz', '.epub', '.txt')
# What each device opens, best first, and where its menu has it
TAKES = {'Onion': (('.pdf',), "in the menu of a game in the list (it needs Onion's PDF Reader)"),
         'MustardOS': (('.pdf', '.epub', '.cbz', '.txt'), 'in the menu while a game runs (from release 2612 on)'),
         'AmberELEC': (('.pdf',), "in a game's options, after a restart"),
         'Knulli': (('.pdf',), "in a game's options, after a restart"),
         'Batocera': (('.pdf', '.cbz'), "in a game's options, after a restart"),
         'Android': (('.pdf',), "in ES-DE's media viewer (the X button on a game)"),
         'EmuDeck': (('.pdf',), "in ES-DE's media viewer (the X button on a game)"),
         'RetroDECK': (('.pdf',), "in ES-DE's media viewer (the X button on a game)")}
ANSWERS = C.user_file('manuals.json')   # {system/file name, lower case: the game it is for (system/its path there), or '' for none}
WORDS = re.compile(r'[\s_.-]*[\[(]?\b(instructions?[\s_-]*)?(manual|booklet|instructions|anleitung|handbuch)\b[\])]?\s*$', re.I)
MORE = re.compile(r'[\s_.-]*[\[(]?\b(game|user|owner.?s)s?[\s_-]*$', re.I)   # (only when a game of that whole name isn't there: The Arcade Game-manual)
ROMAN = {'ii': 2, 'iii': 3, 'iv': 4, 'v': 5, 'vi': 6, 'vii': 7, 'viii': 8, 'ix': 9, 'x': 10}
ROMANS = re.compile(r'(?<![a-z\d])(?:viii|vii|vi|iv|ix|iii|ii|v|x)(?![a-z\d])', re.I)
MANY = 300   # with more files than this outside a system's folder, no likely games are looked up for them
NEAR = 0.84   # how much alike two names must be, to ask whether they are the same game


def numbers(name):
    """The numbers in a name (Sonic 2, Mega Man III): other numbers, another game."""
    return sorted(int(w) for w in re.findall(r'\d+', ROMANS.sub(lambda m: str(ROMAN[m[0].lower()]), name)))


def read_answers():
    try:
        with open(ANSWERS, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_answers(new):
    """new: {key: a game, '' for none, None to ask again}"""
    d = read_answers()
    for k, v in new.items():
        if v is None:
            d.pop(k, None)
        else:
            d[k] = v
    C.mkdir(os.path.dirname(ANSWERS))
    with open(ANSWERS + '.part', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    C.replace(ANSWERS + '.part', ANSWERS)


def title_key(name):
    """A game's or a manual's name as a key: without tags, without The, and with the spellings that differ most made the same."""
    t = C.move_article(re.sub(r'\s*[(\[].*$', '', name).strip() or name)
    t = re.sub(r'^(the|an?)\s+(?=\S{2})', '', t, flags=re.I)
    return C.top_key(ROMANS.sub(lambda m: str(ROMAN[m[0].lower()]), re.sub(r'\bv(ersu)?s\b\.?', 'vs', t, flags=re.I)))


class Library:
    """Your manuals, each with the games it is for. sure: {(system's folder, game's path there), lower case: [files]}; unsure: [(file, its key for the
    answers, [candidates])]; unknown: files no game was found for."""

    def __init__(self, folder, source):
        self.folder, self.source = folder, source
        self.sure, self.unsure, self.unknown, self.refused = {}, [], [], []
        self.files, self.loose = [], 0
        self._games()
        answers = read_answers()
        for path, top in self._found():
            self._place(path, top, answers)

    def _games(self):
        from . import export_roms as E
        self.tops, self.by, self.names = {}, {}, {}
        for s in E.LAYOUT:
            top = s['Source'].split('/')[0]
            if top not in self.by and os.path.isdir(os.path.join(self.source, top)):
                self.by[top], self.names[top] = {}, {}
        keys = E.system_keys()
        name_of = {s['Name']: s['Source'].split('/')[0] for s in E.LAYOUT}
        for k, names in keys.items():
            self.tops.setdefault(k, name_of[names[0]])
        for s in E.LAYOUT:   # (the collection's own names come first)
            self.tops[E.key_of(s['Source'].split('/')[0])] = s['Source'].split('/')[0]
        titles = E.arcade_titles(self.source)
        for top in self.by:
            for rel in P.export_files(os.path.join(self.source, top)):
                stem = os.path.splitext(rel.rsplit('/', 1)[-1])[0]
                self.names[top].setdefault(stem.lower(), []).append(rel)
                known = titles.get(stem.lower()) if top == 'Arcade' else None
                if known and known[1] == 'BIOS':
                    continue
                k = title_key(known[0] if known else stem)
                if k:
                    self.by[top].setdefault(k, []).append(rel)

    def _found(self):
        """Every manual in the folder, with the system its folders name (the nearest one), or None."""
        from .export_roms import key_of
        for d, dirs, files in os.walk(self.folder):
            dirs[:] = sorted((x for x in dirs if not x.startswith('.')), key=str.upper)
            rel = os.path.relpath(d, self.folder)
            parts = [] if rel == '.' else rel.split(os.sep)
            top = next((self.tops[key_of(p)] for p in reversed(parts) if key_of(p) in self.tops), None) or self.tops.get(key_of(os.path.basename(os.path.normpath(self.folder))))
            for f in sorted(files, key=str.upper):
                if f.lower().endswith(KINDS) and not f.startswith('.'):
                    self.files.append(os.path.join(d, f))
                    yield os.path.join(d, f), top

    def _place(self, path, top, answers):
        file = os.path.basename(path)
        stem, ext = os.path.splitext(file)
        name = WORDS.sub('', stem).strip(' -_.') or stem
        key = f"{top or ''}/{file}".lower()
        self.loose += not top
        tops = [top] if top in self.by else [] if top else list(self.by)
        if key in answers:
            game = answers[key]
            if not game:
                self.refused.append(path)
                return
            t, _, rel = game.partition('/')
            if t in self.by and os.path.exists(os.path.join(self.source, t, *rel.split('/'))):
                self._add(path, t, self._versions(t, rel), True)
                return
        hits = []
        for n in dict.fromkeys((name, MORE.sub('', name) or name)):
            for t in tops if not hits else ():
                exact = self.names[t].get(stem.lower()) or self.names[t].get(n.lower()) or []
                same = self.by[t].get(title_key(n), [])
                if exact or same:
                    hits.append((t, list(dict.fromkeys(exact + same)), bool(exact)))
        if len(hits) == 1:
            self._add(path, hits[0][0], hits[0][1], hits[0][2])
            return
        near = [(t, rels[0]) for t, rels, _ in hits] or (self._near(name, tops) if top or self.loose <= MANY else [])
        if ext.lower() == '.txt' and not hits:   # (any note is a .txt: only one named as a game is taken for a manual)
            return
        if near:
            self.unsure.append((path, key, [f'{t}/{rel}' for t, rel in near[:8]]))
        else:
            self.unknown.append(path)

    def _versions(self, top, rel):
        """A game and its other versions: they share a manual."""
        return next((rels for rels in self.by[top].values() if rel in rels), [rel])

    def _add(self, path, top, rels, first):
        for rel in rels:
            mine = self.sure.setdefault((top.lower(), rel.lower()), [])
            mine.insert(0, path) if first else mine.append(path)

    def _near(self, name, tops):
        """Games whose name looks like this one, the nearest first: [(system, path)]."""
        k, out = title_key(name), []
        if len(k) < 4:
            return []
        m, nr = difflib.SequenceMatcher(autojunk=False), numbers(name)
        m.set_seq2(k)
        for t in tops:
            for g, rels in self.by[t].items():
                inside = len(min(g, k, key=len)) >= 6 and (g in k or k in g)
                if not inside and (g[:2] != k[:2] or abs(len(g) - len(k)) > 4):
                    continue
                m.set_seq1(g)
                if inside or m.real_quick_ratio() >= NEAR and m.quick_ratio() >= NEAR:
                    r = m.ratio()
                    if r >= (0.6 if inside else NEAR) and '/hacks/' not in '/' + rels[0].lower() and numbers(re.sub(r'\s*[(\[].*$', '', os.path.splitext(rels[0].rsplit('/', 1)[-1])[0])) == nr:
                        out.append((-r, t, rels[0]))
        return [(t, rel) for _, t, rel in sorted(out)[:6]]

    def of(self, top, rel, device):
        """The manual this device gets with a game (its path in the system's folder), or None."""
        mine = self.sure.get((top.lower(), rel.replace(os.sep, '/').lower()), ())
        for ext in TAKES[device][0]:
            for p in mine:
                if p.lower().endswith(ext):
                    return p
        return None


def count(n):
    return C.many(n, 'manual')


class Going:
    """The manuals of one export: which game gets which, and what there is to say of it."""

    def __init__(self, folder, device, source):
        self.device, self.source, self.why, self.lib = device, source, '', None
        if device not in TAKES:
            self.why = f"these tools know no place for them on {device}."
        elif not os.path.isdir(folder):
            self.why = f'the folder with your manuals is not there ({folder}).'
        else:
            self.lib = Library(folder, source)
            if not self.lib.files:
                self.why = f'there are none in {folder} ({", ".join(KINDS)}).'

    def of(self, file):
        """The manual that goes along with a game (a file of the collection), or None."""
        if not self.lib:
            return None
        top, _, rel = os.path.relpath(file, self.source).replace(os.sep, '/').partition('/')
        return self.lib.of(top, rel, self.device)

    def about(self):
        """For the window before an export."""
        return {'Why': self.why, 'Files': len(self.lib.files) if self.lib else 0, 'Ask': self.lib.unsure if self.lib else []}

    def lines(self, jobs, todo):
        """For the preview, and above the copying. jobs: the manuals of the games that go or are there; todo: those to copy"""
        from .export_roms import in_words
        from .themes import some
        if self.why:
            return [f'  Manuals: {self.why}']
        out, had = [], len(jobs) - len(todo)
        if todo:
            out.append(f"  Manuals: {count(len(todo))} to send ({in_words(sum(j['Size'] for j in todo))})" + (f', {had:,} there already' if had else '') + f'. Read them {TAKES[self.device][1]}.')
        elif had:
            out.append(f'  Manuals: {had:,} there already, nothing new')
        else:
            out.append(f'  Manuals: none of the {len(self.lib.files):,} in your folder is for a game that goes there')
        if self.lib.unsure:
            out.append(f"  Manuals: not sure which game {'it is' if len(self.lib.unsure) == 1 else 'they are'} for: {some([os.path.basename(p) for p, _, _ in self.lib.unsure])}. "
                       'Choose in the window before an export (or: romtools manuals).')
        return out


def add_parser(sub):
    p = sub.add_parser('manuals', help='Show which of your games the manuals in a folder are for (they go along with an export).', description=__doc__)
    p.add_argument('--folder', required=True, help='Your folder with manuals (.pdf, .cbz, .epub, .txt), best with a folder for each system.')
    p.add_argument('--target', help='The collection (default: the usual one).')
    p.add_argument('--match', nargs=2, metavar=('FILE', 'GAME'), help='Say which game a manual is for: its file name, and SYSTEM/GAME, such as "NES/Contra (USA)". '
                   'none: for no game of yours; ask: forget what you said. Remembered.')
    p.set_defaults(func=run)


def run(a):
    source = C.require_target(a.target, announce=False)
    if not os.path.isdir(a.folder):
        raise SystemExit(f'Folder not found: {a.folder}')
    lib = Library(a.folder, source)
    if a.match:
        file, game = a.match
        hit = next(((p, t) for p, t in list(lib._found()) if os.path.basename(p).lower() == file.lower()), None)
        if not hit:
            raise SystemExit(f'{file} is not in {a.folder}')
        if game.lower() not in ('none', 'ask'):
            t, _, rel = game.replace('\\', '/').partition('/')
            t = lib.tops.get(re.sub(r'[^a-z0-9]', '', t.lower()), t)
            got = [r for r in P.export_files(os.path.join(source, t)) if rel.lower() in (r.lower(), os.path.splitext(r)[0].lower())] if t in lib.by else []
            if not got:
                raise SystemExit(f'{game} is not in your collection. Name it as SYSTEM/GAME, for example "NES/Contra (USA)".')
            game = f'{t}/{got[0]}'
        said = game.lower()
        save_answers({f"{hit[1] or ''}/{file}".lower(): {'none': '', 'ask': None}.get(said, game)})
        say(f"{file}: {'for no game of yours' if said == 'none' else 'your choice is forgotten' if said == 'ask' else 'for ' + game}.{'' if said == 'ask' else ' Remembered.'}")
        return 0
    got = {p for ps in lib.sure.values() for p in ps}
    say(f'{count(len(lib.files))} in {a.folder}: {len(got)} matched, {len(lib.unsure)} to choose, {len(lib.unknown) + len(lib.refused)} for no game of yours')
    for p, _, games in lib.unsure:
        say(f'  ? {os.path.basename(p)}: ' + '; '.join(games))
    for p in lib.unknown:
        say(f'  - {os.path.basename(p)}')
    if lib.unsure:
        say('  To choose: romtools manuals --folder ... --match "FILE" "SYSTEM/GAME" (or none), or the window before an export.')
    return 0
