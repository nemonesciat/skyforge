"""Find what crashes: the unsaved changes split into kinds, and the game loaded with fewer and fewer of them until the
one kind that makes it crash is left (the owner, 7 Dec 2026, after a night of doing this by hand, where single loads
read wrong pointed at the wrong mesh twice).

Kinds (groups): placed things, new or changed, by their base record's family (its editor ID without the trailing
number: MossRock01..05 are one kind), plus Ground and Navmesh. New records, places, cell and world changes always stay
in: things depend on them. A group is left out of a test copy by dropping its entries from a copy of the edits.

The search (Search) is apart from the game: ask(present) -> 'crash' | 'loads' is given to it, so the tests run it with a
pretend game. It checks first that everything crashes and nothing loads (else there's nothing to find among the unsaved
changes), tries a kind a crash log named first, then halves; a half that doesn't crash alone, with its other half not
either, means two kinds crash only together: it says so and names both halves. The kind found is loaded once more alone
to be sure.
"""
import copy
import re

ALWAYS = ('places', 'cellinfo', 'records', 'meta', 'dress')       # (kept whole in every test copy)


def family(edid):
    """MossRock01 and MossRock05 are one kind."""
    return re.sub(r'[_ ]?\d+$', '', edid or '') or (edid or '?')


def groups(ed, gd, name_of=None):
    """{group name: [entry ids]}: entry ids are ('new', key) / ('ref', key) / ('land', key) / ('nav', key).
    name_of(base key) -> editor ID (the server's: knows new records' own)."""
    out = {}

    def base_name(bkey):
        if name_of:
            try:
                return name_of(bkey) or bkey
            except Exception:
                return bkey
        try:
            return gd.edid(gd.from_key(bkey)) or bkey
        except Exception:
            return bkey
    for k, n in ed.new.items():
        if n.get('base'):
            out.setdefault(family(base_name(n['base'])), []).append(('new', k))
    for k, st in ed.refs.items():
        if st.get('base'):                          # (a game thing turned into another kind: that kind's)
            out.setdefault(family(base_name(st['base'])), []).append(('ref', k))
        else:
            out.setdefault('Game things moved or removed', []).append(('ref', k))
    for k in ed.land:
        out.setdefault('Ground', []).append(('land', k))
    for k in ed.nav:
        out.setdefault('Navmesh', []).append(('nav', k))
    return out


def keep_only(ed, gs, present):
    """A copy of the edits with only the groups in `present` (names), the rest of the placed things, ground and
    navmeshes left out; what's in ALWAYS kept."""
    import edits
    cp = edits.Edits.from_json(copy.deepcopy(ed.to_json()))
    for name, ids in gs.items():
        if name in present:
            continue
        for kind, key in ids:
            {'new': cp.new, 'ref': cp.refs, 'land': cp.land, 'nav': cp.nav}[kind].pop(key, None)
    return cp


class Search:
    """The search. ask(present names) -> 'crash' | 'loads'; say(text) tells the page how far it is. hint(): a group a
    crash log pointed at (or None), asked after each crash."""

    def __init__(self, names, ask, say=lambda t: None, hint=lambda: None, sizes=None):
        self.names = list(names)
        self.ask, self.say, self.hint = ask, say, hint
        self.sizes = sizes or {}
        self.steps = []

    def _try(self, present, why):
        present = list(present)
        self.say('%s: %s' % (why, ', '.join(present) if len(present) <= 4 else '%d kinds' % len(present)))
        got = self.ask(present)
        self.steps.append({'present': present, 'why': why, 'got': got})
        return got

    def _halves(self, cand):
        cand = sorted(cand, key=lambda n: -self.sizes.get(n, 1))
        a, b, wa, wb = [], [], 0, 0
        for n in cand:                              # (halves of about the same number of things)
            if wa <= wb:
                a.append(n)
                wa += self.sizes.get(n, 1)
            else:
                b.append(n)
                wb += self.sizes.get(n, 1)
        return a, b

    def run(self):
        """{'found': name | None, 'together': [names] (only crashes with all of these), 'why': sentence, 'steps'}."""
        if not self.names:
            return self._end(None, 'There are no unsaved placed things, ground or navmesh to leave out.')
        if self._try(self.names, 'Everything in') != 'crash':
            return self._end(None, 'Skyrim loaded with all your unsaved changes in: it didn\'t crash this time, so '
                                   'there was nothing to narrow down.')
        if self._try([], 'None of them') == 'crash':
            return self._end(None, 'Skyrim crashed with none of your unsaved changes in: the cause is in what\'s '
                                   'saved, in another mod, or in the spot itself.')
        cand = list(self.names)
        tried_hint = set()
        while len(cand) > 1:
            h = self.hint()
            if h in cand and h not in tried_hint:
                tried_hint.add(h)
                if self._try([h], 'The kind the crash log named') == 'crash':
                    cand = [h]
                    break
            a, b = self._halves(cand)
            if self._try(a, 'Half of what\'s left') == 'crash':
                cand = a
                continue
            if self._try(b, 'The other half') == 'crash':
                cand = b
                continue
            return self._end(None, 'Each half loaded alone; only together they crash. Load them a few at a time to '
                                   'look further.', together=cand)
        if self._try(cand, 'Once more, to be sure') != 'crash':
            return self._end(None, '%s crashed once and loaded the second time: the crash comes and goes, so it may '
                                   'not be that kind alone.' % cand[0], together=cand)
        return self._end(cand[0], '%s makes it crash: loaded alone it crashed twice, and with none of your changes in, the game loaded.'
                         % cand[0])

    def _end(self, found, why, together=()):
        return {'found': found, 'together': list(together), 'why': why, 'steps': self.steps}
