"""The edits made since the last Save, with undo and redo.

    refs: {ref key: {'p': [x, y, z, rx, ry, rz], 's': scale, 'removed': bool}}  a reference the load order has,
          as it should be now (whole, not just what changed)
    new:  {'+000800': {'base': base key, 'cell': cell key, 'p': [...], 's': scale}}  references placed since

A step of undo keeps each key's state before the step (None: it wasn't there). Save writes all of it into the active
file (espwrite.py), and after the game is loaded again with the new file the edits start empty."""
import copy


class Edits:
    def __init__(self):
        self.refs = {}
        self.new = {}
        self.next = 0x800
        self.undo = []          # (label, {key: state before})
        self.redo = []          # (label, {key: state after undo, i.e. before redo})

    def __bool__(self):
        return bool(self.refs or self.new)

    def get(self, key):
        return (self.new if key.startswith('+') else self.refs).get(key)

    def _put(self, key, state):
        where = self.new if key.startswith('+') else self.refs
        if state is None:
            where.pop(key, None)
        else:
            where[key] = state

    def new_key(self):
        k = '+%06X' % self.next
        self.next += 1
        return k

    def apply(self, label, changes):
        """changes: {key: new state or None}. One undo step."""
        before = {k: copy.deepcopy(self.get(k)) for k in changes}
        for k, v in changes.items():
            self._put(k, copy.deepcopy(v))
        self.undo.append((label, before))
        self.redo.clear()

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
        return {'refs': self.refs, 'new': self.new, 'next': self.next}

    @classmethod
    def from_json(cls, d):
        e = cls()
        e.refs, e.new, e.next = d.get('refs', {}), d.get('new', {}), d.get('next', 0x800)
        return e

    def summary(self):
        return {'changed': len(self.refs), 'new': len(self.new), 'dirty': bool(self),
                'undo': self.undo[-1][0] if self.undo else None, 'redo': self.redo[-1][0] if self.redo else None}
