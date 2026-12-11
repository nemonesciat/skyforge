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
    dress:  {'+D<file>|x,y#n': {'base', 'cell', 'p', 's', 'removed'?, 'props'?}}  a thing of a world's dressing file
            (worlddress.py) as it should be now, over the file's; removed = taken away
    land:   {'#' + cell key: {'h': [33*33 heights], 'c': colours or None, 'q': [4 quarters]}}  a cell's ground as it
            should be now (land.decode's shape, textures by key), for the game's cells and the mod's own worlds'

    'props': {name: value} a reference's properties changed in its Reference card (owner, lock, enable parent, linked
    refs…: refprops.py's names and shapes), on refs and new alike; a name missing keeps what the record has.

    link 'tel': {'door': door key (a game ref or a '+' one), 'p': [x, y, z, rx, ry, rz]} where it leads and where you
    arrive; None takes a link away.

A step of undo keeps each key's state before the step (None: it wasn't there). Save writes all of it into the active
file (espwrite.py), and after the game is loaded again with the new file the edits start empty."""
import copy
import threading
import time



# (where a new run of edits starts numbering its stand-in keys: the server sets it from savedkeys so numbers are never
# given out twice across Saves; 0x800 where nothing has)
START = lambda: 0x800

# Who makes a step (11 Dec 2026, Black Marsh: two agents at work in one Skyforge had their steps mixed: every Undo step
# made while an agent's long call ran was marked as that agent's, the user's and another agent's too, and one agent's
# "take back my last step" could take another's). The thread doing the change says who it is for (the server's handler
# from the request's X-Skyforge-Agent header, mcpserver around an agent's call), and the step is marked when made.
MARK = '\U0001F916 '
_WHO = threading.local()


def who_is(name):
    """This thread's changes are name's (an agent's) from now on; None: the user's."""
    _WHO.name = name or None


def who():
    return getattr(_WHO, 'name', None)


def _marked(label):
    w = who()
    return label if not w or label.startswith(MARK) else '%s%s: %s' % (MARK, w, label)

class Edits:
    def __init__(self):
        self.refs = {}
        self.new = {}
        self.places = {}
        self.cellinfo = {}
        self.land = {}
        self.records = {}
        self.meta = {}
        self.dress = {}             # {'+D…' key: state}: a dressed world's thing changed by hand (worlddress.py)
        self.nav = {}               # {'~' + cell key: {'nvnm': navmesh.decode's shape, 'doors': [door keys]}}: a
                                    # generated navmesh for a cell that has none, written as a new NAVM at Save
        self.next = max(0x800, START())  # (never a stand-in an earlier Save gave out: savedkeys.py)
        self.undo = []          # (label, {key: state before})
        self.redo = []          # (label, {key: state after undo, i.e. before redo})
        self.grp = None         # an open group (the toolbar's Group): {start, pre, since, name}

    def __bool__(self):
        return bool(self.refs or self.new or self.places or self.cellinfo or self.land or self.records or self.meta or self.nav or self.dress)

    def _where(self, key):
        if key.startswith('+C'):
            return self.places
        if key.startswith('+D'):
            return self.dress               # ('+D<file>|x,y#n': a thing of a world's dressing, changed by hand)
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
        self.undo.append((_marked(label), before))
        self.redo.clear()
        if self.grp:
            self.grp['pre'] = 0             # (steps from before the group that were undone can't come back now)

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
        self.undo.append((_marked(label), before))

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
        r = self._swap(self.undo, self.redo)
        g = self.grp
        if r and g and len(self.undo) < g['start']:
            g['start'] -= 1; g['pre'] += 1  # (a step from before the group: not the group's)
        return r

    def do_redo(self):
        r = self._swap(self.redo, self.undo)
        g = self.grp
        if r and g and g['pre']:
            g['start'] += 1; g['pre'] -= 1  # (redone in order: the earlier steps come back first, as their own)
        return r

    # Group (as Morrowind Workshop's, owner 2 Dec 2026): while open, changes are steps like any other (Undo works
    # inside it); closing makes what was done meanwhile one step. Its start stays below steps from before it, so
    # Undo past it and Redo don't fold them in (MWWS's two reported faults, 12 Nov 2026).
    def group_open(self, name=''):
        if not self.grp:
            self.grp = {'start': len(self.undo), 'pre': 0, 'since': time.time(), 'name': (name or '').strip()[:80]}
        elif name:
            self.grp['name'] = name.strip()[:80]
        return self.group_state()

    def group_close(self):
        g, self.grp = self.grp, None
        if not g:
            return None
        n = len(self.undo) - g['start']
        if n <= 0:
            return None
        # (a command's own group (Multibound, Havok sim…) is named by it alone; Edit › Group changes says how many and
        # when: "Multibound round 3 things: 3 changes, 07:05-07:05" read oddly in Undo; the 1.0 walk)
        label = g['name'] or 'Group: %d change%s, %s-%s' % (n, '' if n == 1 else 's',
                                                           time.strftime('%H:%M', time.localtime(g['since'])), time.strftime('%H:%M'))
        if n == 1:
            self.undo[-1] = (label, self.undo[-1][1])
        else:
            self.merge_last(n, label)
        return label

    def group_state(self):
        g = self.grp
        if not g:
            return None
        return {'name': g['name'], 'since': time.strftime('%H:%M', time.localtime(g['since'])),
                'n': max(0, len(self.undo) - g['start'])}

    def steps_json(self, limit=40, max_keys=50000):
        """The newest Undo steps, kept with a recovery copy or work in progress so they come back as steps, not one:
        [[label, {key: state before}]] oldest first, as many of the last `limit` as hold `max_keys` keys between them
        (the newest first; a step that doesn't fit ends the list). The showcase build, 7 Dec 2026: each session's
        Group came back merged into one 'Opened…' after a restart."""
        out, n = [], 0
        for label, before in reversed(self.undo[-limit:]):
            if n + len(before) > max_keys:
                break
            out.append([label, before])
            n += len(before)
        return out[::-1]

    def restore_steps(self, label, steps, drop=()):
        """After from_json: Undo = one step named label that takes everything back to the saved plugin, with the kept
        steps on top of it (their keys in `drop`, left out of the edits, left out of them too). Undoing the kept steps
        goes back through them; undoing the first takes the rest away."""
        drop = set(drop)
        kept = []
        for s in steps or []:
            if isinstance(s, (list, tuple)) and len(s) == 2 and isinstance(s[1], dict):
                kept.append((str(s[0]), {k: v for k, v in s[1].items() if k not in drop}))
        keys = set()
        for where in (self.refs, self.new, self.places, self.cellinfo, self.land, self.records, self.meta, self.nav,
                      self.dress):
            keys.update(where)
        for _l, before in kept:
            keys.update(before)
        self.undo = [(label, {k: None for k in keys})] + kept
        self.redo = []

    def to_json(self):
        return {'refs': self.refs, 'new': self.new, 'places': self.places, 'cellinfo': self.cellinfo, 'land': self.land,
                'records': self.records, 'meta': self.meta, 'nav': self.nav, 'dress': self.dress,
                'next': self.next}

    @classmethod
    def from_json(cls, d):
        e = cls()
        e.refs, e.new, e.next = d.get('refs', {}), d.get('new', {}), max(d.get('next', 0x800), START())
        e.places, e.cellinfo, e.land = d.get('places', {}), d.get('cellinfo', {}), d.get('land', {})
        e.records = d.get('records', {})
        e.meta = d.get('meta', {})
        e.nav = d.get('nav', {})
        e.dress = d.get('dress', {})
        return e

    def summary(self):
        return {'changed': len(self.refs) + len(self.cellinfo) + len(self.land) + len(self.records) + len(self.dress), 'new': len(self.new) + len(self.places) + len(self.nav),
                'places': len(self.places), 'dirty': bool(self),
                'undo': self.undo[-1][0] if self.undo else None, 'redo': self.redo[-1][0] if self.redo else None,
                'group': self.group_state()}
