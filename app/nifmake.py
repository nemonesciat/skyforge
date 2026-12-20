"""Writes a Skyrim SE static mesh from nothing: triangle shapes with textures, and collision the game reads. Made so
new shapes (a reed hut, a lily pad) can be built from code, repeatably, without Blender. After FOLab's nifmake.py
(New Vegas), retargeted to Special Edition's blocks.

The file is laid out as the game's own plain statics with convex collision are (measured 6 Dec 2026 over 119 of them
in Skyrim - Meshes0/1.bsa: clutter, rubble, mounted heads, rolled rugs; and every shape under meshes\\plants and
meshes\\clutter for the shaders):

  BSFadeNode                    the model: flags 0x8000E, one extra (BSXFlags) when it has collision
  BSXFlags                      'BSX' = 130 (Havok + articulated: what 99 of 105 such statics carry); none without
                                collision (as the game's 86 plain plants and cloths)
  bhkConvexVerticesShape ...    a solid part each: its material (a hash: MATERIALS), radius 0.05 (Havok units: every
                                such static has it), two empty properties, the corners of its core (Havok units = game
                                units / 69.99125, w 0) and its faces' planes (normal, d). Measured: the planes are the
                                OUTER surface (n.p + d = 0 there) and every core corner lies exactly `radius` inside
                                them; Havok puts the radius back round the core
  bhkListShape                  the parts together (left out when there is only one, as the game does): count, parts,
                                material, two empty properties, a zero filter a part
  bhkRigidBody                  250 bytes: layer 1 (static), motion 5 (fixed), mass 0, friction 0.5, the rest the
                                game's statics' own bytes (_BODY; the stray pointer fields they hold are zeroed)
  bhkCollisionObject            ties the body to the root: flags 0x81 (all 105)
  then for each shape:
  BSTriShape                    flags 0x8000E, its bounding sphere, vertex descriptor 0x0001B00000650407 (position
                                full float + bitangent x, uv half floats, normal + bitangent y, tangent + bitangent z:
                                28 bytes) or 0x0003B00007650408 with a colour at each corner (32 bytes); u16 triangles
  BSLightingShaderProperty      no name (-1, as the game's), type 0 (2 with a glow map), flags 0x82400301 / 0x8001 (specular, shadows; zbuffer
                                write, env light fade), +0x20 with vertex colours, +0x10 drawn both sides; cut-out
                                leaves 0x82400300 (no specular) as the game's plants. Then uv 0,0 1,1, emissive 0
                                (white with a glow map), clamp 3 (wrap), alpha 1, glossiness 80, specular 1,1,1 x 1,
                                lighting 0.3 / 2.0: the game's statics' numbers
  BSShaderTextureSet            nine paths: colour, normal map, glow, six unused
  NiAlphaProperty               only on a cut-out shape: flags 0x12EC, threshold 128 (most of the game's plants)

The two directions across the surface: the field the format calls the tangent runs the way the picture's v grows
(down the picture), the bitangent the way u grows (measured on 100,000 of the game's triangles: 89% exactly so, the
rest sheared). A front face's corners go anticlockwise seen from outside.

`build(name, shapes, solids)` makes the bytes; `check(data, shapes, solids)` reads them back with Skyforge's own readers
(nif.mesh_from_nif, havok.collision, nifwrite) and says what's wrong. `lathe`, `box`, `join` and the solid makers
(`box_solid`, `prism_solid`, `ring_solids`, `cone_solid`) make common parts."""
import math
import struct

import havok
import nif

HAVOK = havok.HAVOK                 # game units per Havok unit
HULL_RADIUS = 0.05                  # Havok units (3.5 game units): every convex static of the game has it
# Havok materials (SkyrimHavokMaterial: a hash each), the ones seen on the game's convex statics
MATERIALS = {
    'stone': 0xDF02F237, 'broken stone': 0x07D13747, 'heavy stone': 0x5DA0D740, 'wood': 0x1DD9C611,
    'heavy wood': 0xB7087047, 'cloth': 0xE4D39CA3, 'carpet': 0x4CB1913F, 'metal': 0x4CCACC3B,
    'heavy metal': 0x84E226A3, 'organic': 0xB151ADDB, 'grass': 0x6E2F68EE, 'mud': 0x58987081, 'dirt': 0xB9233EAA,
    'snow': 0x17C77AAF, 'ice': 0x340E5D1C, 'ceramic': 0x2E97335B, 'coin': 0xD5ED543E}
BSX_COLLISION = 130
COLLISION_FLAGS = 0x81
NODE_FLAGS = 0x8000E
DESC_PLAIN = 0x0001B00000650407
DESC_COLOURS = 0x0003B00007650408
SLSF1, SLSF1_CUT = 0x82400301, 0x82400300
SLSF2 = 0x8001
SLSF2_DOUBLE, SLSF2_COLOURS, SLSF2_GLOW = 0x10, 0x20, 0x40
ALPHA_TEST, ALPHA_CUT = 0x12EC, 128
ALPHA_BLEND = 0x12ED                            # (the same with blending on: glass, crystal)
DEFAULT_NORMAL = 'textures\\default_n.dds'      # (the game's flat normal map)
_PROPERTY = struct.pack('<3I', 0, 0, 0x80000000)    # an empty Havok property, as the game's are
_HEADER = b'Gamebryo File Format, Version 20.2.0.7\n'
I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
# The 246 bytes after a static's rigid body's shape reference, as the game's statics have them (the commonest of 119:
# filter layer 1; translation 0, turn (0, 0, 0, 1); inertia, centre and mass 0; damping 0.1 / 0.05, friction 0.5,
# restitution 0.4, max speeds; motion 5 fixed, deactivator 1, quality 1; no constraints, no flags)
_BODY = bytes.fromhex(
    '0100000000000000010000000000000000000000000000800100ffff000000800100000000000000000000000100ffff'
    '000000000000000000000000000000000000000000000000000000000000803f00000000000000000000000000000000'
    '000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000'
    '0000000000000000000000000000000000000000000000000000000000000000000000000000cc3d00004c3d0000803f'
    '0000803f0000003f00000000cdcccc3ecdccd0425c8ffc419a99193e0501010000000300000000000000000000000000'
    '000000000000')
assert len(_BODY) == 246


class MakeError(ValueError):
    pass


def _sized(s):
    b = s.encode('cp1252')
    return struct.pack('<I', len(b)) + b


def _short(s):
    b = s.encode('cp1252') + b'\0'
    return bytes((len(b),)) + b


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _unit(v, else_=(0.0, 0.0, 1.0)):
    n = math.sqrt(_dot(v, v))
    return (v[0] / n, v[1] / n, v[2] / n) if n > 1e-12 else else_


def tex_path(p):
    """A texture path as the game stores it: backslashes, starting at textures\\."""
    p = (p or '').replace('/', '\\')
    if p and not p.lower().startswith('textures\\'):
        p = 'textures\\' + p
    return p


# ---------- shapes ----------

def normals(shape):
    """Smooth normals for a shape that has none: each corner's faces' normals summed (by area)."""
    P, T = shape['p'], shape['i']
    acc = [[0.0, 0.0, 0.0] for _ in range(len(P) // 3)]
    for k in range(0, len(T), 3):
        a, b, c = T[k:k + 3]
        nm = _cross(_sub(P[3 * b:3 * b + 3], P[3 * a:3 * a + 3]), _sub(P[3 * c:3 * c + 3], P[3 * a:3 * a + 3]))
        for i in (a, b, c):
            for x in range(3):
                acc[i][x] += nm[x]
    return [x for v in acc for x in _unit(v)]


def _directions(pos, uv, tris, nm):
    """Per corner, the unit directions in which the picture's v and u grow across the surface (what the file calls the
    tangent and the bitangent), each square to the corner's normal."""
    n = len(pos) // 3
    dv = [[0.0, 0.0, 0.0] for _ in range(n)]
    du = [[0.0, 0.0, 0.0] for _ in range(n)]
    P = lambda i: pos[3 * i:3 * i + 3]
    for k in range(0, len(tris), 3):
        a, b, c = tris[k:k + 3]
        e1, e2 = _sub(P(b), P(a)), _sub(P(c), P(a))
        u1, v1 = uv[2 * b] - uv[2 * a], uv[2 * b + 1] - uv[2 * a + 1]
        u2, v2 = uv[2 * c] - uv[2 * a], uv[2 * c + 1] - uv[2 * a + 1]
        det = u1 * v2 - u2 * v1
        if abs(det) < 1e-12:
            continue
        for x in range(3):
            pu = (e1[x] * v2 - e2[x] * v1) / det
            pv = (e2[x] * u1 - e1[x] * u2) / det
            for i in (a, b, c):
                du[i][x] += pu
                dv[i][x] += pv
    out_t, out_b = [], []
    for i in range(n):
        N = nm[3 * i:3 * i + 3]
        side = _unit(_cross(N, (1.0, 0.0, 0.0) if abs(N[0]) < 0.9 else (0.0, 1.0, 0.0)))
        for src, out in ((dv[i], out_t), (du[i], out_b)):
            d = _dot(src, N)
            out.append(_unit((src[0] - d * N[0], src[1] - d * N[1], src[2] - d * N[2]), side))
    return out_t, out_b


def _byte(v):
    return max(0, min(255, int(round((v + 1.0) * 127.5))))


def _check_shape(k, s):
    n = len(s.get('p', ())) // 3
    if not n or not s.get('i'):
        raise MakeError('shape %d has nothing in it' % k)
    if n > 65535 or len(s['i']) // 3 > 65535:
        raise MakeError('shape %d has %d corners and %d triangles: one shape holds 65,535 of each at most'
                        % (k, n, len(s['i']) // 3))
    if len(s['p']) % 3 or len(s['i']) % 3 or len(s.get('uv', ())) != 2 * n or max(s['i']) >= n or min(s['i']) < 0:
        raise MakeError('shape %d: its corners, triangles and texture coordinates don\'t go together' % k)
    if s.get('n') and len(s['n']) != 3 * n or s.get('c') and len(s['c']) != 4 * n:
        raise MakeError('shape %d: its normals or colours don\'t match its corners' % k)
    if not s.get('tex'):
        raise MakeError('shape %d has no texture' % k)
    for v in s['p'] + s['uv']:
        if not math.isfinite(v):
            raise MakeError('shape %d holds a number that isn\'t one (NaN or infinity)' % k)


def _tri_shape(name_ix, s, shader, alpha):
    pos, uv, tris = s['p'], s['uv'], s['i']
    nm = s.get('n') or normals(s)
    tg, bt = _directions(pos, uv, tris, nm)
    col = s.get('c')
    desc = DESC_COLOURS if col else DESC_PLAIN
    n = len(pos) // 3
    vb = bytearray()
    for k in range(n):
        N, T, B = nm[3 * k:3 * k + 3], tg[k], bt[k]
        vb += struct.pack('<4f', pos[3 * k], pos[3 * k + 1], pos[3 * k + 2], B[0])
        vb += struct.pack('<2e', *(max(-65000.0, min(65000.0, u)) for u in uv[2 * k:2 * k + 2]))
        vb += bytes((_byte(N[0]), _byte(N[1]), _byte(N[2]), _byte(B[1])))
        vb += bytes((_byte(T[0]), _byte(T[1]), _byte(T[2]), _byte(B[2])))
        if col:
            vb += bytes(max(0, min(255, int(round(c * 255)))) for c in col[4 * k:4 * k + 4])
    lo = [min(pos[a::3]) for a in range(3)]
    hi = [max(pos[a::3]) for a in range(3)]
    mid = [(lo[a] + hi[a]) / 2 for a in range(3)]
    rad = max(math.dist(pos[3 * k:3 * k + 3], mid) for k in range(n))
    return (struct.pack('<iIiI', name_ix, 0, -1, NODE_FLAGS) + struct.pack('<3f9ff', 0, 0, 0, *I3[0], *I3[1], *I3[2], 1.0)
            + struct.pack('<i', -1) + struct.pack('<4f', *mid, rad) + struct.pack('<iii', -1, shader, alpha)
            + struct.pack('<QHHI', desc, len(tris) // 3, n, len(vb) + 2 * len(tris)) + bytes(vb)
            + struct.pack('<%dH' % len(tris), *tris) + struct.pack('<I', 0))


def _shader(name_ix, s, texset, controller=-1):
    cut = bool(s.get('alpha'))
    glow = bool(s.get('glow'))
    f1 = SLSF1_CUT if cut or s.get('specular') is False else SLSF1
    f2 = SLSF2 | (SLSF2_COLOURS if s.get('c') else 0) | (SLSF2_DOUBLE if s.get('double') else 0) | (SLSF2_GLOW if glow else 0)
    e = 1.0 if glow else 0.0
    return (struct.pack('<I', 2 if glow else 0) + struct.pack('<iIi', name_ix, 0, controller) + struct.pack('<II', f1, f2)
            + struct.pack('<4f', 0.0, 0.0, 1.0, 1.0) + struct.pack('<i', texset)
            + struct.pack('<3ff', e, e, e, float(s.get('glow_mult', 1.0)) if glow else 1.0) + struct.pack('<I', 3)
            + struct.pack('<9f', float(s.get('see', 1.0)), 0.0, float(s.get('gloss', 80.0)), 1.0, 1.0, 1.0, float(s.get('spec', 1.0)), 0.3, 2.0))


# ---------- collision ----------

def _solve3(rows, rhs):
    """The point nearest to meeting every plane row . p = rhs (least squares; exact for three planes that meet)."""
    A = [[sum(r[i] * r[j] for r in rows) for j in range(3)] for i in range(3)]
    b = [sum(r[i] * v for r, v in zip(rows, rhs)) for i in range(3)]
    d3 = lambda M: (M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1]) - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
                    + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0]))
    det = d3(A)
    if abs(det) < 1e-12:
        return None
    col = lambda k: [[b[i] if j == k else A[i][j] for j in range(3)] for i in range(3)]
    return tuple(d3(col(k)) / det for k in range(3))


def convex_planes(points, eps=1e-6):
    """The faces of the convex hull of points (game units): [(nx, ny, nz, d)] with n.p + d <= 0 inside, and the
    corners on the hull. Every plane through three of the points with all the others behind it (small solids: a few
    dozen corners at most)."""
    pts = []
    for p in points:
        p = tuple(float(c) for c in p)
        if all(math.dist(p, q) > 1e-4 for q in pts):
            pts.append(p)
    if len(pts) < 4:
        raise MakeError('a solid needs four corners at least, not all in one plane')
    if len(pts) > 96:
        raise MakeError('a solid has %d corners: split it, a convex part holds 96 at most here' % len(pts))
    size = max(math.dist(p, pts[0]) for p in pts)
    tol = eps * max(size, 1.0) * 10
    planes = []
    n = len(pts)
    for i in range(n):
        for j in range(i + 1, n):
            e1 = _sub(pts[j], pts[i])
            for k in range(j + 1, n):
                nm = _cross(e1, _sub(pts[k], pts[i]))
                ln = math.sqrt(_dot(nm, nm))
                if ln < 1e-9 * size * size:
                    continue
                nm = (nm[0] / ln, nm[1] / ln, nm[2] / ln)
                d = -_dot(nm, pts[i])
                side = [_dot(nm, p) + d for p in pts]
                if max(side) <= tol:
                    pl = (nm[0], nm[1], nm[2], d)
                elif min(side) >= -tol:
                    pl = (-nm[0], -nm[1], -nm[2], -d)
                else:
                    continue
                if not any(_dot(pl, q) > 1 - 1e-7 and abs(pl[3] - q[3]) < tol for q in planes):
                    planes.append(pl)
    if len(planes) < 4:
        raise MakeError('a solid is flat: its corners all lie in one plane')
    on = [[pl for pl in planes if abs(_dot(pl, p) + pl[3]) <= tol] for p in pts]
    corners = [(p, o) for p, o in zip(pts, on) if len(o) >= 3]
    return planes, corners


def hull(points):
    """A convex solid as Havok wants it: (core corners, planes, radius), Havok units. points: its corners in game units
    (any order: the hull round them is taken). The planes are the solid's own faces; the core is the solid drawn in by
    the radius, which Havok adds back all round (a thinner radius for a solid too thin to give 0.05)."""
    planes, corners = convex_planes(points)
    k = 1.0 / HAVOK
    planes = [(a, b, c, d * k) for a, b, c, d in planes]
    corners = [(tuple(x * k for x in p), [(a, b, c, d * k) for a, b, c, d in on]) for p, on in corners]
    thin = min(max(-(_dot(pl, p) + pl[3]) for p, _o in corners) for pl in planes)
    radius = min(HULL_RADIUS, thin / 4)

    def drawn_in(r):
        return [_solve3([pl[:3] for pl in on], [-pl[3] - r for pl in on]) or p for p, on in corners]
    moved = drawn_in(radius)
    # (a corner where faces meet at a sharp edge (a cone's tip) moves much further than the radius: draw in less)
    far = max(math.dist(q, p) for q, (p, _o) in zip(moved, corners))
    if far > 3 * HULL_RADIUS:
        radius *= 3 * HULL_RADIUS / far
        moved = drawn_in(radius)
    if not _closes(moved, planes, radius):
        # (a corner where more than three faces meet (a hull round a scanned or AI model has many) doesn't draw in to
        # one point: it splits into the points where each three of its faces, drawn in, meet inside all the others.
        # Done only when the plain way doesn't close, so the solids made before stay byte for byte as they were)
        for _try in range(6):
            got = _split_corners(corners, planes, radius)
            if got and _closes(got, planes, radius):
                return got, planes, radius
            radius /= 2
    return moved, planes, radius


def _closes(core, planes, r, tol=1e-4):
    """The test check() makes of a written solid: every core corner inside every face by r, each face touched by three
    corners, each corner on three faces."""
    if not all(_dot(pl, q) + pl[3] <= -r + tol for pl in planes for q in core):
        return False
    if any(sum(1 for q in core if abs(_dot(pl, q) + pl[3] + r) <= tol) < 3 for pl in planes):
        return False
    return all(sum(1 for pl in planes if abs(_dot(pl, q) + pl[3] + r) <= tol) >= 3 for q in core)


def _split_corners(corners, planes, r):
    import itertools
    out = []
    for p, on in corners:
        cand = []
        if len(on) == 3:
            q = _solve3([pl[:3] for pl in on], [-pl[3] - r for pl in on])
            cand = [q] if q else []
        else:
            for tri in itertools.combinations(on, 3):
                q = _solve3([pl[:3] for pl in tri], [-pl[3] - r for pl in tri])
                if q and all(_dot(pl, q) + pl[3] <= -r + 1e-7 for pl in on):
                    cand.append(q)
        for q in cand:
            if all(_dot(pl, q) + pl[3] <= -r + 1e-6 for pl in planes) and all(math.dist(q, o) > 1e-6 for o in out):
                out.append(q)
    return out


def _material(m):
    if isinstance(m, int):
        return m
    if m not in MATERIALS:
        raise MakeError('no Havok material called %r: one of %s' % (m, ', '.join(sorted(MATERIALS))))
    return MATERIALS[m]


def _convex(solid):
    pts, planes, radius = hull(solid_points(solid))
    return (struct.pack('<If', _material(solid.get('material', 'wood')), radius) + _PROPERTY * 2
            + struct.pack('<I', len(pts)) + b''.join(struct.pack('<4f', p[0], p[1], p[2], 0.0) for p in pts)
            + struct.pack('<I', len(planes)) + b''.join(struct.pack('<4f', *pl) for pl in planes))


def solid_points(solid):
    if 'box' in solid:
        x0, y0, z0, x1, y1, z1 = solid['box']
        return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    return [tuple(p) for p in solid['points']]


def box_solid(x0, y0, z0, x1, y1, z1, material='wood'):
    return {'box': (min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1)), 'material': material}


def prism_solid(polygon, z0, z1, material='wood'):
    """A solid standing on a convex outline (x, y corners) from height z0 to z1."""
    return {'points': [(x, y, z) for x, y in polygon for z in (z0, z1)], 'material': material}


def ring_solids(r_in, r_out, z0, z1, a0=0.0, a1=360.0, pieces=None, material='wood'):
    """A round wall from angle a0 to a1 (degrees, anticlockwise from +x seen from above; leave a gap for a door) as
    convex pieces: each a sector between its inner and outer chords. pieces: how many (one a 30 degrees by default)."""
    span = a1 - a0
    pieces = pieces or max(1, int(math.ceil(abs(span) / 30.0)))
    out = []
    for k in range(pieces):
        b0, b1 = math.radians(a0 + span * k / pieces), math.radians(a0 + span * (k + 1) / pieces)
        poly = [(r * math.cos(b), r * math.sin(b)) for r, b in ((r_in, b0), (r_out, b0), (r_out, b1), (r_in, b1))]
        out.append(prism_solid(poly, z0, z1, material))
    return out


def cone_solid(radius, z0, z1, sides=12, material='wood'):
    """A cone (a roof): a ring of `sides` corners at height z0, its tip at z1."""
    ring = [(radius * math.cos(2 * math.pi * k / sides), radius * math.sin(2 * math.pi * k / sides), z0) for k in range(sides)]
    return {'points': ring + [(0.0, 0.0, z1)], 'material': material}


def _rigid_body(shape):
    return struct.pack('<i', shape) + _BODY


# ---------- the file ----------

def _marker(m):
    """One furniture spot: (x, y, z) where the actor's root goes, heading (radians; 0 = facing +y), the animation
    (1 sit, 2 sleep, 3 lean) and the sides it can be got into from (bits: 1 front, 2 behind, 4 right, 8 left, 16 up),
    as the game's BSFurnitureMarkerNode lays each out: 20 bytes."""
    x, y, z = m['p']
    return struct.pack('<4fHH', x, y, z, m.get('heading', 0.0), m.get('anim', 1), m.get('entry', 1))


LAST_RAMPS = []        # (the stair flights the last build gave a slope: stairramp.ramps' report)


def build(name, shapes, solids=(), root='BSFadeNode', markers=(), nodes=(), stairs=True):
    """The bytes of a static.

    shapes: [{'p': flat corners, 'uv': flat texture coordinates, 'i': flat triangles (anticlockwise seen from the front),
              'n': flat normals (worked out if left out), 'c': flat RGBA 0-1 a corner (optional: baked shade),
              'tex': colour texture ('textures\\...dds'), 'normal': normal map (default the game's flat one),
              'alpha': True (cut out where the picture's alpha is under 128: leaves; or a threshold 0-255),
              'double': True (drawn from both sides), 'gloss': 80, 'spec': 1.0, 'specular': False (no shine),
              'see': 0-1 under 1 (seen through: glass, crystal; blended by the picture's alpha times this),
              'glow': glow map path (it glows), 'glow_mult': how bright,
              'scroll': (u, v) how far the picture slides a second, in its own size (falling water: (0, -0.5))}]
    solids: [{'box': (x0, y0, z0, x1, y1, z1)} or {'points': [(x, y, z)...]} (the convex hull round them),
             'material': one of MATERIALS (default 'wood')]; box_solid, prism_solid, ring_solids, cone_solid make them.
    markers: furniture spots, for a FURN record's mesh: [{'p': (x, y, z), 'heading': radians, 'anim': 1 sit / 2 sleep
             / 3 lean, 'entry': sides bits}] (a 'FRN' BSFurnitureMarkerNode on the root, as every game chair and bed
             has; markers_of reads a game mesh's to copy). The record's own FNPR lists the same spots.
    nodes: empty named points, [{'name': 'AttachLight', 'p': (x, y, z)}]: where a light record's light sits (the
           game's lanterns and candles carry an 'AttachLight' node; without one the light is at the model's origin).
    stairs: a stair flight drawn in the shapes collides as one smooth slope, its own step solids taken out
    (stairramp.py: a step solid a riser stops the player, as Black Marsh's made stairs did); off: as given.
    Game units; z up; the model's origin is where it is placed."""
    if not shapes:
        raise MakeError('a model needs a shape')
    for k, s in enumerate(shapes):
        _check_shape(k, s)
    del LAST_RAMPS[:]
    if solids and stairs:
        import stairramp
        solids, said = stairramp.ramps(shapes, list(solids))
        LAST_RAMPS.extend(said)
    strings, blocks = [], []

    def text(s):
        if s not in strings:
            strings.append(s)
        return strings.index(s)

    def add(kind, data=b''):
        blocks.append([kind, data])
        return len(blocks) - 1

    root_name = text(name)
    if root not in ('BSFadeNode', 'BSLeafAnimNode'):
        raise MakeError("a model's root is BSFadeNode (a static) or BSLeafAnimNode (a tree record's mesh)")
    add(root)                       # (a TREE record's mesh needs BSLeafAnimNode: the game's tree code crashes on a static's)
    extras, collision = [], -1
    moving = any(s.get('scroll') for s in shapes)
    if solids or moving:                # (bit 0: it has controllers to run, as the game's waterfalls say)
        extras.append(add('BSXFlags', struct.pack('<iI', text('BSX'), (BSX_COLLISION if solids else 0) | (1 if moving else 0))))
    if markers:
        extras.append(add('BSFurnitureMarkerNode', struct.pack('<iI', text('FRN'), len(markers))
                          + b''.join(_marker(m) for m in markers)))
    if solids:
        parts = [add('bhkConvexVerticesShape', _convex(s)) for s in solids]
        top = parts[0]
        if len(parts) > 1:
            top = add('bhkListShape', struct.pack('<I%di' % len(parts), len(parts), *parts)
                      + struct.pack('<I', _material(solids[0].get('material', 'wood'))) + _PROPERTY * 2
                      + struct.pack('<I', len(parts)) + b'\0' * (4 * len(parts)))
        body = add('bhkRigidBody', _rigid_body(top))
        collision = add('bhkCollisionObject', struct.pack('<iHi', 0, COLLISION_FLAGS, body))
    children = []
    for k, s in enumerate(shapes):
        me = len(blocks)
        cut = s.get('alpha')
        children.append(me)
        add('BSTriShape')
        shader = add('BSLightingShaderProperty')
        add('BSShaderTextureSet', struct.pack('<i', 9) + _sized(tex_path(s['tex']))
            + _sized(tex_path(s.get('normal') or DEFAULT_NORMAL)) + _sized(tex_path(s.get('glow', ''))) + _sized('') * 6)
        alpha = -1
        if cut:
            thr = ALPHA_CUT if cut is True else max(0, min(255, int(cut)))
            alpha = add('NiAlphaProperty', struct.pack('<iIi', -1, 0, -1) + struct.pack('<HB', ALPHA_TEST, thr))
        elif float(s.get('see', 1.0)) < 1.0:                  # seen through: blended by the picture's alpha times 'see'
            alpha = add('NiAlphaProperty', struct.pack('<iIi', -1, 0, -1) + struct.pack('<HB', ALPHA_BLEND, 4))
        first = -1
        for var, speed in zip((22, 20), reversed(tuple(s.get('scroll') or (0.0, 0.0)))):      # V offset, then U offset
            if speed:                           # the picture slides by `speed` of its size a second, for ever
                period = 1.0 / abs(float(speed))
                ctrl = len(blocks)
                add('BSLightingShaderPropertyFloatController', struct.pack('<iH4f', first, 0x48, 1.0, 0.0, 0.0, period)
                    + struct.pack('<iiI', shader, ctrl + 1, var))
                add('NiFloatInterpolator', struct.pack('<fi', -3.4028234663852886e38, ctrl + 2))
                add('NiFloatData', struct.pack('<II4f', 2, 1, 0.0, 0.0, period, 1.0 if speed > 0 else -1.0))
                first = ctrl
        blocks[shader][1] = _shader(-1, s, me + 2, first)
        blocks[me][1] = _tri_shape(text(s.get('name') or '%s:%d' % (name, k)), s, shader, alpha)
    for nd in nodes:
        x, y, z = nd.get('p', (0.0, 0.0, 0.0))
        children.append(add('NiNode', struct.pack('<iIi', text(nd['name']), 0, -1)
                            + struct.pack('<I3f9ff', 14, x, y, z, *I3[0], *I3[1], *I3[2], 1.0)
                            + struct.pack('<iII', -1, 0, 0)))
    blocks[0][1] = (struct.pack('<iI%dii' % len(extras), root_name, len(extras), *extras, -1)
                    + struct.pack('<I3f9ff', NODE_FLAGS, 0, 0, 0, *I3[0], *I3[1], *I3[2], 1.0)
                    + struct.pack('<i', collision) + struct.pack('<I%di' % len(children), len(children), *children)
                    + struct.pack('<I', 0))
    types = []
    for kind, _d in blocks:
        if kind not in types:
            types.append(kind)
    head = _HEADER + struct.pack('<IBIII', nif.VERSION, 1, 12, len(blocks), 100)
    head += _short('Skyforge') + _short('nifmake') + _short('')
    head += struct.pack('<H', len(types)) + b''.join(_sized(t) for t in types)
    head += struct.pack('<%dH' % len(blocks), *(types.index(k) for k, _d in blocks))
    head += struct.pack('<%dI' % len(blocks), *(len(d) for _k, d in blocks))
    enc = [s.encode('cp1252') for s in strings]
    head += struct.pack('<II', len(enc), max(len(e) for e in enc)) + b''.join(_sized(s) for s in strings)
    head += struct.pack('<I', 0)
    return head + b''.join(d for _k, d in blocks) + struct.pack('<Ii', 1, 0)        # (one root: block 0)


def save(path, name, shapes, solids=(), root='BSFadeNode', markers=(), nodes=()):
    """Builds, checks and writes the file; returns what check found ([] = all well). Nothing is written if the build
    fails or the check finds anything."""
    import os
    data = build(name, shapes, solids, root, markers, nodes)
    back = markers_of(data)
    if len(back) != len(markers) or any(
            max(abs(a - b) for a, b in zip(r['p'] + (r['heading'],), tuple(m['p']) + (m.get('heading', 0.0),))) > 1e-3
            or (r['anim'], r['entry']) != (m.get('anim', 1), m.get('entry', 1)) for r, m in zip(back, markers)):
        return ['the furniture spots did not read back as given']
    wrong = check(data, shapes, solids)
    if not wrong:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
    return wrong


# ---------- reading it back ----------

def markers_of(data):
    """A mesh's furniture spots, as build takes them ([] when it has none): copy a game chair's or bed's to a new
    model of the same shape, so the record copied from it sits and sleeps the same."""
    import nifwrite
    out = []
    for b in nifwrite.read(data).blocks:
        if b.type == 'BSFurnitureMarkerNode':
            raw = b.f['raw']
            for k in range(struct.unpack_from('<I', raw, 4)[0]):
                x, y, z, h, a, e = struct.unpack_from('<4fHH', raw, 8 + 20 * k)
                out.append({'p': (x, y, z), 'heading': h, 'anim': a, 'entry': e})
    return out


def _hull_block(data, n, i):
    o = n.offsets[i]
    nv = struct.unpack_from('<I', data, o + 32)[0]
    pts = [struct.unpack_from('<3f', data, o + 36 + 16 * k) for k in range(nv)]
    nn = struct.unpack_from('<I', data, o + 36 + 16 * nv)[0]
    planes = [struct.unpack_from('<4f', data, o + 40 + 16 * nv + 16 * k) for k in range(nn)]
    return pts, planes, struct.unpack_from('<f', data, o + 4)[0]


def check(data, shapes, solids=(), stairs=True):
    """What's wrong with a built file, as Skyforge's own readers see it: [] when the mesh and the collision both read
    back as what was asked for. Shapes: count, triangles, corners, facing, textures, cut-out. Solids: one fixed body on
    the static layer, a part each, each a closed convex solid (every core corner inside every face by the radius, each
    face touched by three corners, each corner on three faces) and where it was asked for (its faces those of the hull
    round the asked corners, within half a unit, its core inside them). Blocks: nifwrite reads every one it knows to
    exactly its size."""
    import nifwrite
    if solids and stairs:                       # (build gave stair flights a slope: checked against what it wrote)
        import stairramp
        solids, _said = stairramp.ramps(shapes, list(solids))
    wrong = []
    try:
        nifwrite.read(data)                     # (every block it knows ends exactly at its size)
    except (nifwrite.NifError, struct.error, IndexError) as e:
        wrong.append("nifwrite can't read it: %s" % e)
    back = nif.mesh_from_nif(data)
    if len(back) != len(shapes):
        return wrong + ['%d shapes read back of %d' % (len(back), len(shapes))]
    for k, (s, b) in enumerate(zip(shapes, back)):
        if len(b['i']) != len(s['i']):
            wrong.append('shape %d: %d triangles read back of %d' % (k, len(b['i']) // 3, len(s['i']) // 3))
        if b['tex'].lower() != nif.tex_path(tex_path(s['tex'])).lower():
            wrong.append('shape %d: texture %s read back as %s' % (k, s['tex'], b['tex']))
        if b['alpha'] != ('test' if s.get('alpha') else 'blend' if float(s.get('see', 1.0)) < 1.0 else ''):
            wrong.append('shape %d: cut-out read back as %r' % (k, b['alpha']))
        if bool(b['double']) != bool(s.get('double')):
            wrong.append('shape %d: both sides read back as %r' % (k, b['double']))
        if len(b['p']) != len(s['p']) or any(abs(x - y) > 0.01 for x, y in zip(b['p'], s['p'])):
            wrong.append('shape %d: its corners moved' % k)
        elif list(b['i']) != list(s['i']):
            wrong.append('shape %d: its triangles changed' % k)
        elif any(abs(x - y) > 2e-3 * max(1.0, abs(y)) for x, y in zip(b['uv'], s['uv'])):
            wrong.append('shape %d: its texture coordinates changed' % k)
    try:
        got = havok.collision(data)
    except (havok.HavokError, nif.NifError, struct.error, IndexError) as e:
        return wrong + ['its collision doesn\'t read: %s' % e]
    if not solids:
        if got['bodies']:
            wrong.append('collision read back where none was asked for')
        return wrong
    if len(got['bodies']) != 1:
        return wrong + ['%d collision bodies read back of 1' % len(got['bodies'])]
    body = got['bodies'][0]
    if body['layer'] != 1 or body['motion'] != havok.MO_FIXED or body['mass'] or body['dynamic']:
        wrong.append('the body isn\'t a fixed static (layer %d, motion %d)' % (body['layer'], body['motion']))
    parts = body['shapes']
    if len(parts) != len(solids) or any('hull' not in p for p in parts):
        return wrong + ['%d solid parts read back of %d' % (len(parts), len(solids))]
    n = nif.Nif(data)
    raw = [i for i, t in enumerate(n.types) if t == 'bhkConvexVerticesShape']
    for k, (s, p, i) in enumerate(zip(solids, parts, raw)):
        pts, planes, r = _hull_block(data, n, i)
        tol = 1e-4
        inside = all(_dot(pl, q) + pl[3] <= -r + tol for pl in planes for q in pts)
        faces_ok = all(sum(1 for q in pts if abs(_dot(pl, q) + pl[3] + r) <= tol) >= 3 for pl in planes)
        corners_ok = all(sum(1 for pl in planes if abs(_dot(pl, q) + pl[3] + r) <= tol) >= 3 for q in pts)
        if not (inside and faces_ok and corners_ok and len(planes) >= 4):
            wrong.append('solid %d doesn\'t close' % k)
        # (its faces are the asked solid's, and its core inside it)
        want, _c = convex_planes(solid_points(s))
        for pl in planes:
            if not any(_dot(pl, q) > 0.9999 and abs(pl[3] * HAVOK - q[3]) < 0.5 for q in want):
                wrong.append("solid %d isn't where it was asked for" % k)
                break
        else:
            if len(planes) != len(want) or any(_dot(q, pl[:3]) * HAVOK + pl[3] > 0.05 for q in pts for pl in want):
                wrong.append("solid %d isn't the shape asked for" % k)
    return wrong


# ---------- making shapes ----------

def lathe(profile, tex, sides=24, a0=0.0, a1=360.0, uv_size=128.0, planar=False, **look):
    """A shape turned round the z axis: profile [(r, z)...] swept from angle a0 to a1 (degrees, anticlockwise from +x
    seen from above). The surface faces the right of the profile as drawn with r across and z up: a wall drawn from
    the ground up faces out, a roof drawn from its eaves in to its tip faces up and out, a disc drawn from its rim in
    to the middle faces up. uv_size: units a picture's width covers (round and along); planar: the picture laid flat
    over the whole from above (a lily pad's). Each profile segment gets its own corners (a hard edge between them),
    smooth round the turn. look: the rest of the shape's fields (normal, alpha, double, ...)."""
    steps = max(1, int(sides * abs(a1 - a0) / 360.0 + 0.5))
    R = max(r for r, _z in profile) or 1.0
    P, N, UV, T = [], [], [], []
    run = 0.0
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        seg = math.hypot(r1 - r0, z1 - z0)
        if seg < 1e-9:
            continue
        dr, dz = (r1 - r0) / seg, (z1 - z0) / seg
        base = len(P) // 3
        for s in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * s / steps)
            ca, sa = math.cos(a), math.sin(a)
            for r, z, along in ((r0, z0, run), (r1, z1, run + seg)):
                P += [r * ca, r * sa, z]
                N += list(_unit((ca * dz, sa * dz, -dr)))
                if planar:
                    UV += [0.5 + r * ca / (2 * R), 0.5 - r * sa / (2 * R)]
                else:
                    UV += [math.radians(a1 - a0) * s / steps * max(r0, r1, 1.0) / uv_size, -along / uv_size]
        for s in range(steps):
            a, b, c, d = base + 2 * s, base + 2 * s + 2, base + 2 * s + 3, base + 2 * s + 1
            for t in ((a, b, c), (a, c, d)):
                pa, pb, pc = (P[3 * x:3 * x + 3] for x in t)
                if _dot(*(2 * [_cross(_sub(pb, pa), _sub(pc, pa))])) > 1e-12:
                    T += t
        run += seg
    if not T:
        raise MakeError('the profile turns into nothing')
    if not planar:                              # (the picture's top at the profile's end)
        UV = [x if k % 2 == 0 else x + run / uv_size for k, x in enumerate(UV)]
    shape = {'p': P, 'n': N, 'uv': UV, 'i': T, 'tex': tex}
    shape.update(look)
    return shape


def box(x0, y0, z0, x1, y1, z1, tex, uv_size=128.0, **look):
    """A box's six faces facing out, the picture repeating every uv_size units on each."""
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    faces = (((x1, y0, z0), (0, 1, 0), (0, 0, 1), (1, 0, 0), y1 - y0, z1 - z0),     # +x
             ((x0, y1, z0), (0, -1, 0), (0, 0, 1), (-1, 0, 0), y1 - y0, z1 - z0),   # -x
             ((x1, y1, z0), (-1, 0, 0), (0, 0, 1), (0, 1, 0), x1 - x0, z1 - z0),    # +y
             ((x0, y0, z0), (1, 0, 0), (0, 0, 1), (0, -1, 0), x1 - x0, z1 - z0),    # -y
             ((x0, y0, z1), (1, 0, 0), (0, 1, 0), (0, 0, 1), x1 - x0, y1 - y0),     # top
             ((x0, y1, z0), (1, 0, 0), (0, -1, 0), (0, 0, -1), x1 - x0, y1 - y0))   # bottom
    P, N, UV, T = [], [], [], []
    for o, u, v, nm, w, h in faces:
        base = len(P) // 3
        for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
            P += [o[k] + a * w * u[k] + b * h * v[k] for k in range(3)]
            N += nm
            UV += [a * w / uv_size, (h - b * h) / uv_size]
        T += [base, base + 1, base + 2, base, base + 2, base + 3]
    shape = {'p': P, 'n': N, 'uv': UV, 'i': T, 'tex': tex}
    shape.update(look)
    return shape


def flipped(shape):
    """The same surface facing the other way (an inside wall)."""
    s = dict(shape)
    T = shape['i']
    s['i'] = [x for k in range(0, len(T), 3) for x in (T[k], T[k + 2], T[k + 1])]
    if shape.get('n'):
        s['n'] = [-x for x in shape['n']]
    return s


def moved(shape, dx=0.0, dy=0.0, dz=0.0, rz=0.0, scale=1.0):
    """A shape turned rz degrees anticlockwise round z (seen from above), scaled, then moved."""
    c, s_ = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    out = dict(shape)
    P = shape['p']
    out['p'] = [v for k in range(0, len(P), 3) for v in
                (dx + scale * (c * P[k] - s_ * P[k + 1]), dy + scale * (s_ * P[k] + c * P[k + 1]), dz + scale * P[k + 2])]
    if shape.get('n'):
        N = shape['n']
        out['n'] = [v for k in range(0, len(N), 3) for v in (c * N[k] - s_ * N[k + 1], s_ * N[k] + c * N[k + 1], N[k + 2])]
    return out


def join(shapes):
    """Shapes of the same look made into one (fewer draw calls); all must share their texture and settings."""
    out = {k: v for k, v in shapes[0].items() if k not in ('p', 'n', 'uv', 'i', 'c')}
    P, N, UV, T, C = [], [], [], [], []
    for s in shapes:
        base = len(P) // 3
        P += s['p']
        N += s.get('n') or normals(s)
        UV += s['uv']
        T += [base + x for x in s['i']]
        C += s.get('c') or ([1.0] * (4 * (len(s['p']) // 3)) if any(x.get('c') for x in shapes) else [])
    out.update(p=P, n=N, uv=UV, i=T)
    if C:
        out['c'] = C
    return out


# (ready-made things to make, a hut, lily pads, a post, a platform: modelkinds.py, Tools › Model Maker)
