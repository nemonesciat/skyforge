"""The edits made since the last Save, with undo and redo.

    refs:   {ref key: {'p': [x, y, z, rx, ry, rz], 's': scale, 'removed': bool, 'tel'?: link}}  a reference the
            load order has, as it should be now (whole, not just what changed)
    new:    {'+000800': {'base': base key, 'cell': cell key, 'p': [...], 's': scale, 'tel'?: link}}  references placed
    places: {'+C000801': {'kind': 'interior', 'edid', 'name', 'like': cell key or None}}  places of the mod's own (a
            new interior, empty or a copy of `like`'s cell record: its light, sound, owner), or
            {'kind': 'world', 'edid', 'name', 'size': n, 'height': h, 'water': w}  a new worldspace of n x n cells
    cellinfo: {'@' + cell key: {'edid', 'name'}}  a place the load order has, renamed
    records: {'%' + record key: {path: value}}  a record (an item, a leveled list, a recipe…) with these of its
            plain fields changed (schema.py's paths: 'DATA.value', 'FULL', 'LVLO' [...]), over the load order's own;
            {'%+R000801': {'_from': record key, '_type': 'WEAP', 'EDID': editor ID, path: value…}}  a new record,
            a copy of _from with these changes (its form ID is given at Save)
    land:   {'#' + cell key: {'h': [33*33 heights], 'c': colours or None, 'q': [4 quarters]}}  a cell's ground as it
            should be now (land.decode's shape, textures by key), for the game's cells and the mod's own worlds'

    'props': {name: value} a reference's properties changed in its Reference card (owner, lock, enable parent, linked
    refs…: refprops.py's names and shapes), on refs and new alike; a name missing keeps what the record has.

    link 'tel': {'door': door key (a game ref or a '+' one), 'p': [x, y, z, rx, ry, rz]} where it leads and where you
    arrive; None takes a link away.

A step of undo keeps each key's state before the step (None: it wasn't there). Save writes all of it into the active
file (espwrite.py), and after the game is loaded again with the new file the edits start empty."""
import copy


class Edits:
    def __init__(self):
        self.refs = {}
        self.new = {}
        self.places = {}
        self.cellinfo = {}
        self.land = {}
        self.records = {}
        self.meta = {}
        self.nav = {}               # {'~' + cell key: {'nvnm': navmesh.decode's shape, 'doors': [door keys]}}: a
                                    # generated navmesh for a cell that has none, written as a new NAVM at Save
        self.next = 0x800
        self.undo = []          # (label, {key: state before})
        self.redo = []          # (label, {key: state after undo, i.e. before redo})

    def __bool__(self):
        return bool(self.refs or self.new or self.places or self.cellinfo or self.land or self.records or self.meta or self.nav)

    def _where(self, key):
        if key.startswith('+C'):
            return self.places
        if key.startswith('@'):
            return self.cellinfo
        if key.startswith('#'):
            return self.land
        if key.startswith('%'):
            return self.records
        if key.startswith('~'):
            return self.nav                 # ('~' + cell key: a generated navmesh)
        if key.startswith('$'):
            return self.meta                # ('$header': the plugin's author and description, written at Save)
        return self.new if key.startswith('+') else self.refs

    def get(self, key):
        return self._where(key).get(key)

    def _put(self, key, state):
        where = self._where(key)
        if state is None:
            where.pop(key, None)
        else:
            where[key] = state

    def new_key(self):
        k = '+%06X' % self.next
        self.next += 1
        return k

    def new_record_key(self):
        k = '+R%06X' % self.next
        self.next += 1
        return k

    def new_place_key(self):
        k = '+C%06X' % self.next
        self.next += 1
        return k

    def apply(self, label, changes):
        """changes: {key: new state or None}. One undo step."""
        before = {k: copy.deepcopy(self.get(k)) for k in changes}
        for k, v in changes.items():
            self._put(k, copy.deepcopy(v))
        self.undo.append((label, before))
        self.redo.clear()

    def merge_last(self, n, label):
        """The last n undo steps as one (what each key was before the first of them), named label."""
        if n < 2 or len(self.undo) < n:
            return
        steps = self.undo[-n:]
        del self.undo[-n:]
        before = {}
        for _label, states in steps:
            for k, v in states.items():
                before.setdefault(k, v)
        self.undo.append((label, before))

    def _swap(self, src, dst):
        if not src:
            return None
        label, states = src.pop()
        now = {k: copy.deepcopy(self.get(k)) for k in states}
        for k, v in states.items():
            self._put(k, v)
        dst.append((label, now))
        return label, list(states)

    def do_undo(self):
        return self._swap(self.undo, self.redo)

    def do_redo(self):
        return self._swap(self.redo, self.undo)

    def to_json(self):
        return {'refs': self.refs, 'new': self.new, 'places': self.places, 'cellinfo': self.cellinfo, 'land': self.land,
                'records': self.records, 'meta': self.meta, 'nav': self.nav, 'next': self.next}

    @classmethod
    def from_json(cls, d):
        e = cls()
        e.refs, e.new, e.next = d.get('refs', {}), d.get('new', {}), d.get('next', 0x800)
        e.places, e.cellinfo, e.land = d.get('places', {}), d.get('cellinfo', {}), d.get('land', {})
        e.records = d.get('records', {})
        e.meta = d.get('meta', {})
        e.nav = d.get('nav', {})
        return e

    def summary(self):
        return {'changed': len(self.refs) + len(self.cellinfo) + len(self.land) + len(self.records), 'new': len(self.new) + len(self.places) + len(self.nav),
                'places': len(self.places), 'dirty': bool(self),
                'undo': self.undo[-1][0] if self.undo else None, 'redo': self.redo[-1][0] if self.redo else None}
