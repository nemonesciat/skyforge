"""Door arrivals where a person fits (POST /api/doors/arrivals; link_doors and Door to… use arrival_spot).

Black Marsh, 12 Dec 2026: rebuilt xanmeers put the player inside or behind the wall coming through their doors (Zaw-Ja
Depths both doors, Sap Vault), because an arrival was "100 in front of the door, at the door's height", taken from the
door mesh's learnt facing: a door model of one's own has no learnt facing, so in front could be into the wall, and a
step down or up was never looked at.

An arrival spot is good when there is floor under it (a solid upward face within REACH_Z of the door's height) and a
person standing on it touches nothing solid from KNEE to HEAD within BODY round. Solid = what the navmesh generator
takes (navserve._nav_input / _nav_input_out: things' Havok collision, ground outside), doors left out.
arrival_spot tries the door's front first, then its sides, then behind, at growing distances; check_arrivals walks
every linked door of the active plugin (unsaved links and its saved XTEL) and, with fix, moves each bad arrival to
arrival_spot's: one Undo."""
import math
import struct

import tes4

S = None
REACH_Z = 120.0     # (floor at most this far below or above the door's own height)
BODY = 26.0         # (a person's half width)
KNEE = 30.0         # (steps lower than this are walked over)
HEAD = 115.0
DISTS = (90.0, 120.0, 150.0, 190.0, 240.0)


def bind(server):
    global S
    S = server


def _cell_of(key):
    st = S.ED.get(key) or {}
    if st.get('cell'):
        return st['cell']
    return S.ref_cell(key)['cell']


def _solid_near(key, x, y, r=400.0):
    """World triangles of what's solid round a point in a door's cell, each as (tri, (xmin, ymin, xmax, ymax))."""
    cell = _cell_of(key)
    where = S._nav_where(cell)
    if where:
        tris = S._nav_input_out(*where)[0]
    else:
        tris = S._nav_input(cell)[0]
    out = []
    for t in tris:
        xs, ys = (t[0][0], t[1][0], t[2][0]), (t[0][1], t[1][1], t[2][1])
        if min(xs) > x + r or max(xs) < x - r or min(ys) > y + r or max(ys) < y - r:
            continue
        out.append((t, (min(xs), min(ys), max(xs), max(ys))))
    return out


def _bary(px, py, a, b, c):
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-9:
        return None
    u = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / d
    v = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / d
    w = 1 - u - v
    return (u, v, w) if u >= -1e-6 and v >= -1e-6 and w >= -1e-6 else None


def _floor(near, x, y, z):
    """The highest solid upward face under (x, y) within REACH_Z of z, or None."""
    best = None
    for t, bb in near:
        if not (bb[0] <= x <= bb[2] and bb[1] <= y <= bb[3]):
            continue
        a, b, c = t
        ex, ey, ez = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        fx, fy, fz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = ey * fz - ez * fy, ez * fx - ex * fz, ex * fy - ey * fx
        n = math.sqrt(nx * nx + ny * ny + nz * nz)
        if n < 1e-9 or abs(nz) / n < 0.7:       # (steeper than about 45 degrees: not floor)
            continue
        w = _bary(x, y, a, b, c)
        if w is None:
            continue
        h = w[0] * a[2] + w[1] * b[2] + w[2] * c[2]
        if abs(h - z) <= REACH_Z and (best is None or h > best):
            best = h
    return best


def _clear(near, x, y, h):
    """Nothing solid between knee and head height within BODY of (x, y) standing at h."""
    lo, hi = h + KNEE, h + HEAD
    pts = [(x, y)] + [(x + BODY * math.cos(k * math.pi / 4), y + BODY * math.sin(k * math.pi / 4)) for k in range(8)]
    for t, bb in near:
        if bb[0] > x + BODY or bb[2] < x - BODY or bb[1] > y + BODY or bb[3] < y - BODY:
            continue
        zs = (t[0][2], t[1][2], t[2][2])
        if max(zs) < lo or min(zs) > hi:
            continue
        for px, py in pts:
            w = _bary(px, py, *t)
            if w is None:
                continue
            zz = w[0] * t[0][2] + w[1] * t[1][2] + w[2] * t[2][2]
            if lo < zz < hi:
                return False
        for v in t:     # (a thin post or wall edge standing inside the circle)
            if (v[0] - x) ** 2 + (v[1] - y) ** 2 <= BODY * BODY and lo < v[2] < hi:
                return False
    return True


def spot_ok(near, x, y, z):
    """(good, floor height) for a person arriving at (x, y) about z."""
    h = _floor(near, x, y, z)
    if h is None:
        return False, None
    return _clear(near, x, y, h), h


def arrival_spot(key, near=None):
    """Where someone coming through door `key` should arrive: [x, y, z, 0, 0, facing away from the door], or None when
    no spot round it fits a person."""
    import placeserve
    st = S._ref_state(key)
    p = st['p']
    base = st.get('base') or S.GD.key(S._base_of(key))
    front = p[5] + placeserve.door_front(base)
    near = near if near is not None else _solid_near(key, p[0], p[1])
    for turn in (0.0, math.pi / 2, -math.pi / 2, math.pi):
        h = front + turn
        for d in DISTS:
            x, y = p[0] + d * math.sin(h), p[1] + d * math.cos(h)
            ok, fz = spot_ok(near, x, y, p[2])
            if ok:
                return [round(x, 2), round(y, 2), round(fz + 4.0, 2), 0.0, 0.0, round(h % (2 * math.pi), 4)]
    return None


def _linked_doors():
    """{door key: partner key} for every door the active plugin links (unsaved links laid over its saved XTEL)."""
    out = {}
    act = S.GD.names.index(S.ACTIVE.lower()) if S.ACTIVE and S.ACTIVE.lower() in S.GD.names else None
    if act is not None:
        pl = S.GD.plugins[act]
        for fid, (i, rec) in S.GD.forms.items():
            if i != act or rec.tag != 'REFR' or rec.flags & tes4.DELETED:
                continue
            try:
                raw = pl.data(rec)
            except Exception:
                continue
            if b'XTEL' not in raw:
                continue
            x = pl.fields(rec).get('XTEL')
            if x and len(x) >= 28:
                out[S.GD.key(fid)] = S.GD.key(S.GD.to_global(i, struct.unpack_from('<I', x)[0]))
    for k, st in S.ED.refs.items():
        if 'tel' in st:
            if st['tel'] and st['tel'].get('door'):
                out[k] = st['tel']['door']
            else:
                out.pop(k, None)
    for k, st in S.ED.new.items():
        if st.get('tel') and st['tel'].get('door'):
            out[k] = st['tel']['door']
    return out


def check_arrivals(body):
    """POST /api/doors/arrivals {fix?, doors?: [keys]}: {checked, bad: [{door, partner, at, why, to}], fixed, edits}.
    A door's arrival is the point in its partner's link (where you come out beside it). why: 'no floor' or 'in the
    way'. fix moves each bad one to arrival_spot (none found: left and said), one Undo."""
    links = _linked_doors()
    want = set(body.get('doors') or links)
    bad, changes, checked = [], {}, 0
    for door in sorted(want):
        partner = links.get(door)
        if not partner:
            continue
        tel = S._door_tel(partner)
        if not tel or tel.get('door') != door or not tel.get('p'):
            continue
        checked += 1
        try:
            near = _solid_near(door, tel['p'][0], tel['p'][1])
        except (ValueError, KeyError):
            continue
        ok, h = spot_ok(near, *tel['p'][:3])
        if ok:
            continue
        row = {'door': door, 'partner': partner, 'at': [round(v, 1) for v in tel['p'][:3]],
               'why': 'no floor' if h is None else 'in the way'}
        if body.get('fix'):
            to = arrival_spot(door)
            row['to'] = to
            if to:
                stp = dict(S._ref_state(partner))
                stp['tel'] = {'door': door, 'p': [float(v) for v in to]}
                changes[partner] = stp
        bad.append(row)
    if changes:
        S.ED.apply('Door arrivals where a person fits', changes)
    return {'checked': checked, 'bad': bad, 'fixed': len(changes), 'edits': S.ED.summary()}


POST = {'/api/doors/arrivals': check_arrivals}
