"""Ragdolls: a character's saved ragdoll pose (XRGD on a placed character) and its skeleton's ragdoll.

What the game's data says (measured 4 Dec 2026 over Skyrim.esm's 1,097 placed characters with XRGD, 434 of them human,
and the human skeleton.nif):
- A skeleton's ragdoll is its bhkRigidBody's on bhkBlendCollisionObject's, one a bone node (the human one has 18:
  COM, thighs, calves, feet, spine x3, neck, head, upper arms, forearms, hands), joined by bhkRagdollConstraint /
  bhkLimitedHingeConstraint.
- XRGD is one 28-byte entry a ragdoll body, in that block order: a byte (the same pattern in 378 of the 434 human
  corpses: copied, not understood), 3 bytes left as they were (00 or ff), then the body's bone node's place under its
  REAL parent node (the thigh's under the pelvis, the upper arm's under the clavicle): 3 floats, its offset (the
  skeleton's own bone offsets, a little stretched: left thigh -6.65 vs -6.62, neck 21.98 vs 22.04), and 3 floats, its
  turn (radians, applied X then Y then Z, negated: the way the game turns placed things). Bones not saved (pelvis,
  clavicles, fingers...) stay at rest under them. Read this way, half the game's human corpses lie within 30 units of
  flat; the next-best reading leaves a fifth.
- The COM's offset is (0, 0, 0): the body's centre is the placed character's own position."""
import math
import struct

import nif as nifmod

I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
ENTRY = 28
_skeletons = {}


def _rot(ax, a):
    c, s = math.cos(a), math.sin(a)
    return {'x': ((1, 0, 0), (0, c, -s), (0, s, c)), 'y': ((c, 0, s), (0, 1, 0), (-s, 0, c)),
            'z': ((c, -s, 0), (s, c, 0), (0, 0, 1))}[ax]


def euler(r):
    """XRGD's turn (rx, ry, rz) as a rotation matrix: X then Y then Z, each negated."""
    M = I3
    for k, ax in enumerate('xyz'):
        M = nifmod._mul(M, _rot(ax, -r[k]))
    return M


def to_euler(M):
    """The inverse of euler(): (rx, ry, rz) for a rotation matrix (M = Rx(-a) Ry(-b) Rz(-c))."""
    # (M = Rx(-a) Ry(-b) Rz(-c): M[0][2] = sin(-b); M[1][2] = -sin(-a) cos(-b); M[2][2] = cos(-a) cos(-b);
    # M[0][0] = cos(-b) cos(-c); M[0][1] = -cos(-b) sin(-c))
    sb = max(-1.0, min(1.0, M[0][2]))
    b = math.asin(sb)
    if abs(math.cos(b)) > 1e-6:
        a = math.atan2(-M[1][2], M[2][2])
        c = math.atan2(-M[0][1], M[0][0])
    else:
        a = math.atan2(M[2][1], M[1][1])
        c = 0.0
    return -a, -b, -c


class Skeleton:
    """A skeleton.nif's nodes (name, parent, rest local transform) and its ragdoll bodies (their nodes, in block
    order: XRGD's order)."""

    def __init__(self, data):
        n = nifmod.Nif(data)
        self.local, self.parent, self.order = {}, {}, []
        index = {}
        for i, t in enumerate(n.types):
            b = n.block(i)
            if b and b.get('children') is not None and 'R' in b:
                index[i] = b.get('name') or 'node%d' % i
        for i, name in index.items():
            b = n.block(i)
            R, t, s = b['R'], b['t'], b['s']
            if i == 0:
                R, t, s = I3, (0.0, 0.0, 0.0), 1.0      # (the root's own place is the character's)
            self.local[name] = (R, tuple(t), s)
            for c in b['children']:
                if c in index:
                    self.parent[index[c]] = name
        self.root = index.get(0)
        # (depth order: parents before children)
        seen, self.order = set(), []

        def add(nm):
            if nm in seen:
                return
            p = self.parent.get(nm)
            if p is not None:
                add(p)
            seen.add(nm)
            self.order.append(nm)
        for nm in self.local:
            add(nm)
        owner = {}
        for i, name in index.items():
            c = n.block(i).get('collision', -1)
            if c >= 0:
                owner[c] = name
        self.bodies = [owner[i] for i, t in enumerate(n.types)
                       if t in ('bhkBlendCollisionObject', 'bhkCollisionObject') and i in owner]

    def world(self, local=None):
        """{name: (R, t, s)} of every node, each local transform from local (name: (R, t, s)) when it names it, else
        the rest one."""
        local = local or {}
        out = {}
        for nm in self.order:
            R, t, s = local.get(nm, self.local[nm])
            p = self.parent.get(nm)
            if p is None:
                out[nm] = (R, t, s)
                continue
            PR, Pt, Ps = out[p]
            out[nm] = (nifmod._mul(PR, R), tuple(Pt[a] + Ps * x for a, x in enumerate(nifmod._apply(PR, t))), Ps * s)
        return out

    def pose(self, xrgd):
        """{name: (R, t, s)} of every node with a saved ragdoll pose laid in; None when it doesn't fit the skeleton."""
        if not xrgd or len(xrgd) != ENTRY * len(self.bodies):
            return None
        local = {}
        for k, nm in enumerate(self.bodies):
            o = k * ENTRY
            pos = struct.unpack_from('<3f', xrgd, o + 4)
            rot = struct.unpack_from('<3f', xrgd, o + 16)
            local[nm] = (euler(rot), pos, self.local[nm][2])
        return self.world(local)

    def encode(self, world, keep=None):
        """XRGD bytes for a pose given as each ragdoll body's node's world place {name: (R, t)} (actor space): each
        entry its place under its parent node (the parent's world from the same pose where it's a ragdoll body, else
        at rest under its own parent's). keep: the old XRGD, whose leading bytes are kept; else the game's pattern."""
        local = {}
        rest = self.world()
        got = {}
        for nm in self.order:
            p = self.parent.get(nm)
            if nm in world:
                got[nm] = world[nm]
            elif p is None:
                got[nm] = rest[nm][:2]
            else:
                PR, Pt = got[p]
                R, t, _s = self.local[nm]
                got[nm] = (nifmod._mul(PR, R), tuple(Pt[a] + x for a, x in enumerate(nifmod._apply(PR, t))))
        out = bytearray()
        for k, nm in enumerate(self.bodies):
            p = self.parent.get(nm)
            R, t = got[nm]
            if p is None:
                lR, lt = R, t
            else:
                PR, Pt = got[p]
                PRt = tuple(zip(*PR))                   # (rotations: the inverse is the transpose)
                lR = nifmod._mul(PRt, R)
                lt = nifmod._apply(PRt, [t[a] - Pt[a] for a in range(3)])
            head = keep[k * ENTRY:k * ENTRY + 4] if keep and len(keep) == ENTRY * len(self.bodies) else \
                bytes([HUMAN_BYTES[k] if len(self.bodies) == 18 and k < 18 else k, 0, 0, 0])
            out += head + struct.pack('<3f', *lt) + struct.pack('<3f', *to_euler(lR))
        return bytes(out)


# (the leading bytes of a human corpse's 18 entries, as 378 of the game's 434 have them)
HUMAN_BYTES = (2, 8, 9, 10, 14, 15, 16, 2, 3, 4, 0, 1, 11, 12, 13, 5, 6, 7)


def skeleton(gd, path):
    """The Skeleton of a skeleton.nif (path under meshes), read once a load; None when it can't be read."""
    key = (id(gd), path.lower())
    if key not in _skeletons:
        try:
            _skeletons[key] = Skeleton(gd.read_file('meshes\\' + path if not path.lower().startswith('meshes') else path))
        except Exception:
            _skeletons[key] = None
    return _skeletons[key]
