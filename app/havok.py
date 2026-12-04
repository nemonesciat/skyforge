"""Havok collision in Skyrim meshes: what the game itself collides with, read from the NIF's bhk blocks.

The game never collides with the drawn model: each mesh carries its own Havok shapes (boxes, capsules, convex hulls,
compressed triangle meshes) on a rigid body that says how it moves (fixed, keyframed or dynamic), its collision layer
(clutter, weapon, static...), mass, friction and bounciness. Physics in Skyforge (web/havok.js, "Run Havok Sim" as the
Creation Kit calls it) runs on these, so things set down in Skyforge rest on the game's own surfaces and don't spring
when the cell loads in the game.

Layouts are SE's (NIF 20.2.0.7, Bethesda version 100), checked block by block against every mesh of the game
(tests/havok_tests.py): each parser must end exactly at its block's size. Havok works in its own units: 1 = 69.99125
game units (HAVOK). Everything returned here is in game units, in the model's own space (node transforms applied),
so it places like the drawn mesh does.

collision(data) -> {'bodies': [{'layer', 'motion', 'dynamic', 'mass', 'friction', 'restitution', 'center',
    'shapes': [shape...]}]} where a shape is {'box': [hx, hy, hz]} | {'sphere': r} | {'capsule': [a, b, r]} |
    {'hull': [[x, y, z]...]} | {'mesh': {'v': [x, y, z...], 't': [i, j, k...]}}, each with 'R' (3x3 rows) and 't' (3)
    placing it in the model, and for a hull or a box 'radius': Havok's convex radius, a skin that thick all round it
    (a potion's hull is a thin core with 3.5 units of it; measured: without it small things' collision was a fifth of
    their size)."""
import struct

import nif as nifmod

HAVOK = 69.99125                # game units per Havok unit (Skyrim)

# motion systems, Havok 2010's numbering (as SE stores them; measured over the game's meshes, 2 Dec 2026: 8,659 of 8,671
# static-layer bodies are 5 with mass 0, animated statics 4, clutter 1-3 with mass): what moves under physics
MO_INVALID, MO_DYNAMIC, MO_SPHERE_INERTIA, MO_BOX_INERTIA, MO_KEYFRAMED, MO_FIXED, MO_THIN_BOX, MO_CHARACTER = range(8)
MOVING = {MO_DYNAMIC, MO_SPHERE_INERTIA, MO_BOX_INERTIA, MO_THIN_BOX}
# layers the game's physics moves when the motion says so: clutter, weapons, props, debris (bipeds are ragdolls)
LOOSE_LAYERS = {4, 5, 10, 19, 20}

# collision layers (SkyrimLayer), those that matter here
LAYERS = {1: 'static', 2: 'animstatic', 3: 'transparent', 4: 'clutter', 5: 'weapon', 6: 'projectile', 7: 'spell',
          8: 'biped', 9: 'trees', 10: 'props', 11: 'water', 12: 'trigger', 13: 'terrain', 14: 'trap',
          15: 'noncollidable', 16: 'cloud_trap', 17: 'ground', 18: 'portal', 19: 'debris_small', 20: 'debris_large',
          21: 'acoustic_space', 22: 'actorzone', 23: 'projectilezone', 24: 'gaszone', 25: 'shellcasing',
          26: 'transparent_small', 27: 'invisible_wall', 28: 'transparent_small_anim', 29: 'ward', 30: 'charcontroller',
          31: 'stairhelper', 32: 'deadbip', 33: 'biped_no_cc', 34: 'avoidbox', 35: 'collisionbox',
          36: 'camerasphere', 37: 'doordetection', 38: 'conecast', 39: 'cameraspherenocol', 40: 'item_picker',
          41: 'los', 42: 'pathingpick', 43: 'customspell', 44: 'spelexplosion', 45: 'droppingpick'}
# layers nothing solid stands on (triggers, zones, water, the player's own helpers)
NOT_SOLID = {3, 11, 12, 15, 18, 21, 22, 23, 24, 26, 28, 30, 31, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45}


class HavokError(ValueError):
    pass


def _f(d, p, n):
    return struct.unpack_from('<%df' % n, d, p)


def _rigid_body(d, o, size):
    """bhkRigidBody / bhkRigidBodyT (SE, 250 bytes + 4 a constraint)."""
    shape = struct.unpack_from('<i', d, o)[0]
    layer = d[o + 4]
    t = _f(d, o + 52, 3)
    q = _f(d, o + 68, 4)                        # x, y, z, w
    center = _f(d, o + 164, 3)
    mass, = _f(d, o + 180, 1)
    friction, = _f(d, o + 200, 1)
    restitution, = _f(d, o + 208, 1)
    motion = d[o + 224]
    nc = struct.unpack_from('<I', d, o + 244)[0]
    if 250 + 4 * nc != size:
        raise HavokError('rigid body of %d bytes, %d constraints' % (size, nc))
    return {'shape': shape, 'layer': layer, 't': t, 'q': q, 'center': center, 'mass': mass, 'friction': friction,
            'restitution': restitution, 'motion': motion, 'constraints': nc}


def _quat(q):
    x, y, z, w = q
    return ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
            (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
            (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))


def _mul(A, B):
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _apply(R, v):
    return (R[0][0] * v[0] + R[0][1] * v[1] + R[0][2] * v[2], R[1][0] * v[0] + R[1][1] * v[1] + R[1][2] * v[2],
            R[2][0] * v[0] + R[2][1] * v[1] + R[2][2] * v[2])


I3 = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


class _Shapes:
    """Walks a body's shape tree into a flat list of primitive shapes, in Havok units, each with its place (R, t)."""

    def __init__(self, n):
        self.n, self.d = n, n.data

    def walk(self, i, R=I3, t=(0, 0, 0), out=None, depth=0):
        out = [] if out is None else out
        if depth > 16 or not 0 <= i < len(self.n.types):
            return out
        tp, o, size, d = self.n.types[i], self.n.offsets[i], self.n.sizes[i], self.d
        if tp == 'bhkBoxShape':
            if size != 32:
                raise HavokError('box of %d bytes' % size)
            out.append({'box': _f(d, o + 16, 3), 'radius': _f(d, o + 4, 1)[0], 'R': R, 't': t})
        elif tp == 'bhkSphereShape':
            if size != 8:
                raise HavokError('sphere of %d bytes' % size)
            out.append({'sphere': _f(d, o + 4, 1)[0], 'R': R, 't': t})
        elif tp == 'bhkCapsuleShape':
            if size != 48:
                raise HavokError('capsule of %d bytes' % size)
            a, r1, b, r2 = _f(d, o + 16, 3), _f(d, o + 28, 1)[0], _f(d, o + 32, 3), _f(d, o + 44, 1)[0]
            out.append({'capsule': [list(a), list(b), max(r1, r2)], 'R': R, 't': t})
        elif tp == 'bhkConvexVerticesShape':
            nv = struct.unpack_from('<I', d, o + 32)[0]
            nn = struct.unpack_from('<I', d, o + 36 + 16 * nv)[0]
            if 40 + 16 * (nv + nn) != size:
                raise HavokError('convex shape of %d bytes, %d points %d planes' % (size, nv, nn))
            pts = [_f(d, o + 36 + 16 * k, 3) for k in range(nv)]
            out.append({'hull': pts, 'radius': _f(d, o + 4, 1)[0], 'R': R, 't': t})
        elif tp in ('bhkConvexTransformShape', 'bhkTransformShape'):
            if size != 84:
                raise HavokError('%s of %d bytes' % (tp, size))
            child = struct.unpack_from('<i', d, o)[0]
            m = _f(d, o + 20, 16)               # column-major 4x4: columns are the axes, the 4th the place
            R2 = ((m[0], m[4], m[8]), (m[1], m[5], m[9]), (m[2], m[6], m[10]))
            t2 = (m[12], m[13], m[14])
            self.walk(child, _mul(R, R2), tuple(a + b for a, b in zip(_apply(R, t2), t)), out, depth + 1)
        elif tp == 'bhkListShape':
            n = struct.unpack_from('<I', d, o)[0]
            kids = struct.unpack_from('<%di' % n, d, o + 4)
            nf = struct.unpack_from('<I', d, o + 4 + 4 * n + 28)[0]
            if 4 + 4 * n + 32 + 4 * nf != size:
                raise HavokError('list of %d bytes, %d shapes' % (size, n))
            for k in kids:
                self.walk(k, R, t, out, depth + 1)
        elif tp == 'bhkMoppBvTreeShape':
            n = struct.unpack_from('<I', d, o + 20)[0]
            if 41 + n != size:
                raise HavokError('MOPP tree of %d bytes, data %d' % (size, n))
            self.walk(struct.unpack_from('<i', d, o)[0], R, t, out, depth + 1)
        elif tp == 'bhkCompressedMeshShape':
            if size != 56:
                raise HavokError('compressed mesh of %d bytes' % size)
            data = struct.unpack_from('<i', d, o + 52)[0]
            if 0 <= data < len(self.n.types) and self.n.types[data] == 'bhkCompressedMeshShapeData':
                v, tris = _cms_data(d, self.n.offsets[data], self.n.sizes[data])
                out.append({'mesh': {'v': v, 't': tris}, 'R': R, 't': t})
        elif tp == 'bhkNiTriStripsShape':
            # (the original Skyrim's triangle collision, left in 17 of SE's meshes (Windhelm pieces, ladders, levers,
            # weapon plaques, Blackreach's ceiling): material, radius, 20 unused, grow-by, scale (4 floats), the
            # NiTriStripsData blocks it uses, then a collision filter each. Measured on all 25 such shapes: every one
            # exactly that size, scale 1, its points in GAME units (the coffin's 0..35, Raven Rock's 984 as drawn))
            ns = struct.unpack_from('<I', d, o + 48)[0]
            kids = struct.unpack_from('<%di' % ns, d, o + 52)
            nl = struct.unpack_from('<I', d, o + 52 + 4 * ns)[0]
            if 56 + 4 * ns + 4 * nl != size:
                raise HavokError('tri-strips shape of %d bytes, %d strips %d layers' % (size, ns, nl))
            v, tris = [], []
            for k in kids:
                b = self.n.block(k) if 0 <= k < len(self.n.types) and self.n.types[k] == 'NiTriStripsData' else None
                if b and b.get('verts'):
                    base = len(v) // 3
                    v += [x / HAVOK for x in b['verts']]
                    tris += [base + j for j in b['tris']]
            if tris:
                out.append({'mesh': {'v': v, 't': tris}, 'R': R, 't': t})
        elif tp == 'bhkPackedNiTriStripsShape':
            out.append({'unread': tp, 'R': R, 't': t})          # (none of the game's SE meshes has one)
        else:
            out.append({'unread': tp, 'R': R, 't': t})
        return out


def _cms_data(d, o, size):
    """bhkCompressedMeshShapeData: big vertices and triangles, then chunks of quantized vertices (each chunk's
    translation + u16 x error), strips first then plain triangles, each chunk placed by its transform."""
    p = o
    u32 = lambda: struct.unpack_from('<I', d, p)[0]
    error, = _f(d, o + 16, 1)
    p = o + 20 + 32 + 2                         # bounds min/max, welding type, material type
    for _ in range(3):                          # materials 32 / 16 / 8 (unused)
        n = u32(); p += 4 + 4 * n
    n = u32(); p += 4 + 8 * n                   # chunk materials (material, filter)
    p += 4                                      # named materials
    n = u32(); p += 4
    transforms = []
    for _ in range(n):
        tr, q = _f(d, p, 3), _f(d, p + 16, 4)
        transforms.append((_quat(q), tr)); p += 32
    n = u32(); p += 4
    verts = []
    for _ in range(n):
        verts.extend(_f(d, p, 3)); p += 16
    n = u32(); p += 4
    tris = []
    for _ in range(n):
        tris.extend(struct.unpack_from('<3H', d, p)); p += 12
    nchunks = u32(); p += 4
    for _ in range(nchunks):
        tr = _f(d, p, 3); p += 16
        p += 4                                  # material index
        p += 2                                  # reference
        ti = struct.unpack_from('<H', d, p)[0]; p += 2
        nv = u32(); p += 4
        q = struct.unpack_from('<%dH' % nv, d, p); p += 2 * nv
        ni = u32(); p += 4
        idx = struct.unpack_from('<%dH' % ni, d, p); p += 2 * ni
        ns = u32(); p += 4
        strips = struct.unpack_from('<%dH' % ns, d, p); p += 2 * ns
        nw = u32(); p += 4 + 2 * nw             # welding info
        Rc, tc = transforms[ti] if ti < len(transforms) else (I3, (0, 0, 0))
        base = len(verts) // 3
        for k in range(0, nv - 2, 3):
            v = (tr[0] + q[k] * error, tr[1] + q[k + 1] * error, tr[2] + q[k + 2] * error)
            w = _apply(Rc, v)
            verts.extend((w[0] + tc[0], w[1] + tc[1], w[2] + tc[2]))
        at = 0
        for s in strips:                        # strips: alternate winding
            for k in range(s - 2):
                a, b, c = idx[at + k], idx[at + k + 1], idx[at + k + 2]
                if a != b and b != c and a != c:
                    tris.extend((base + a, base + b, base + c) if k % 2 == 0 else (base + b, base + a, base + c))
            at += s
        for k in range(at, ni - 2, 3):
            tris.extend((base + idx[k], base + idx[k + 1], base + idx[k + 2]))
    p += 4                                      # convex pieces
    if p != o + size:
        raise HavokError('compressed mesh data read %d bytes of %d' % (p - o, size))
    return list(verts), list(tris)


def _game(R, t, s, shape):
    """A Havok-unit shape placed by its node (R, t game units, s scale) into game units."""
    k = HAVOK * s
    Rs, ts = _mul(R, shape['R']), _apply(R, tuple(c * k for c in shape['t']))
    out = {'R': [list(r) for r in Rs], 't': [ts[i] + t[i] for i in range(3)]}
    if shape.get('radius'):
        out['radius'] = shape['radius'] * k     # (Havok's convex radius: a skin this thick round the hull or box)
    if 'box' in shape:
        out['box'] = [c * k for c in shape['box']]
    elif 'sphere' in shape:
        out['sphere'] = shape['sphere'] * k
    elif 'capsule' in shape:
        a, b, r = shape['capsule']
        out['capsule'] = [[c * k for c in a], [c * k for c in b], r * k]
    elif 'hull' in shape:
        out['hull'] = [[c * k for c in v] for v in shape['hull']]
    elif 'mesh' in shape:
        out['mesh'] = {'v': [c * k for c in shape['mesh']['v']], 't': shape['mesh']['t']}
    else:
        out['unread'] = shape['unread']
    return out


def collision(data):
    """Every rigid body in a mesh, with its shapes in game units in the model's space (see the module's note)."""
    n = nifmod.Nif(data)
    bodies = []
    shapes = _Shapes(n)
    seen = set()

    def visit(i, R, t, s, depth=0):
        b = n.block(i)
        if not b or depth > 40 or i in seen:
            return
        seen.add(i)
        # (hidden nodes as the drawn mesh skips them: a damage stage's later, broken stages; the first is the whole thing)
        if i and b.get('flags', 0) & nifmod.APP_CULLED and not (n.types[i] == 'BSDamageStage' and b.get('name', '').endswith('0')):
            return
        c = b.get('collision', -1)
        if 0 <= c < len(n.types) and n.types[c] in ('bhkCollisionObject', 'bhkBlendCollisionObject', 'bhkSPCollisionObject'):
            co = n.offsets[c]
            body = struct.unpack_from('<i', n.data, co + 6)[0]
            if 0 <= body < len(n.types) and n.types[body] in ('bhkRigidBody', 'bhkRigidBodyT'):
                rb = _rigid_body(n.data, n.offsets[body], n.sizes[body])
                Rb, tb = I3, (0, 0, 0)
                if n.types[body] == 'bhkRigidBodyT':        # (only the T body is moved by its own place)
                    Rb, tb = _quat(rb['q']), rb['t']
                prim = shapes.walk(rb['shape'], Rb, tb)
                k = HAVOK * s
                bodies.append({'layer': rb['layer'], 'layer_name': LAYERS.get(rb['layer'], str(rb['layer'])),
                               'motion': rb['motion'], 'dynamic': rb['motion'] in MOVING and rb['layer'] in LOOSE_LAYERS,
                               'solid': rb['layer'] not in NOT_SOLID, 'mass': rb['mass'], 'friction': rb['friction'],
                               'restitution': rb['restitution'], 'constraints': rb['constraints'],
                               'center': [x + y for x, y in zip(_apply(R, tuple(c * k for c in rb['center'])), t)],
                               'shapes': [_game(R, t, s, p) for p in prim]})
        for ch in b.get('children', ()):
            cb = n.block(ch)
            if not cb or 'R' not in cb:
                continue
            R2 = nifmod._mul(R, cb['R'])
            t2 = tuple(a + b2 for a, b2 in zip(nifmod._apply(R, tuple(x * s for x in cb['t'])), t))
            visit(ch, R2, t2, s * cb['s'], depth + 1)

    root = n.block(0)
    if root and 'R' in root:
        visit(0, I3, (0, 0, 0), 1.0)     # (the root's own place is the reference's; children carry theirs)
    # (hung: moving parts hinged to a fixed one, as the game's hanging rabbits, pheasants and fish on their hooks: the
    # mesh stays where it hangs; with only the moving parts taken, they fell 80 units in the Bannered Mare)
    hung = any(b['constraints'] for b in bodies) and any(b['motion'] in (MO_FIXED, MO_KEYFRAMED) for b in bodies)
    return {'bodies': bodies, 'hung': hung}
