"""Stairs that climb: one smooth slope as a stair flight's collision (11 Dec 2026, Black Marsh's Xi-Tsei Deep: "its
still impossible to run up these steps"). The game's own stairs collide as a slope; a made model's collision followed
its steps (a box a step), so every riser caught the player: the worst step of 30 made models stood 264 units proud,
and a person steps up about 18.

flights(shapes): the drawn model's stair flights, found from its treads (faces looking up, one height each, joined when
they touch): three or more treads each 6-48 higher than the last and 12-96 further on the same way along x or y,
overlapping across. ramps(shapes, solids): the collision with, for each flight, the solids standing within it taken out
and one wedge put in: from the bottom step's front edge at the floor to the top tread's back edge at its height, the
flight's width, down to the floor; never steeper than MAX_SLOPE (the foot is drawn out). Standard library only; what's
drawn is never changed."""
import math

STEP_MIN, STEP_MAX = 6.0, 48.0           # (a riser's height)
RUN_MIN, RUN_MAX = 12.0, 96.0            # (a tread's depth, step to step)
MIN_STEPS = 3
MAX_SLOPE = 1.0                          # (45 degrees: a flight steeper than this gets a longer foot)
UP = 0.995                               # (a tread is level: its normal's z at least this; a roof's facets aren't)
EVEN = 0.3                               # (a flight's rises, runs and widths within this share of its first)


def _treads(shapes):
    """Up-facing faces as treads: [{z, box: [x0, y0, x1, y1]}], faces of one height (to 1 unit) joined when their boxes
    touch."""
    by_z = {}
    for s in shapes:
        p, ix = s['p'], s['i']
        for t in range(0, len(ix) - 2, 3):
            a, b, c = ([p[3 * ix[t + k]], p[3 * ix[t + k] + 1], p[3 * ix[t + k] + 2]] for k in range(3))
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            if ln < 1e-6 or abs(nz) / ln < UP:
                continue
            z = round((a[2] + b[2] + c[2]) / 3)
            if max(a[2], b[2], c[2]) - min(a[2], b[2], c[2]) > 2:
                continue
            box = [min(a[0], b[0], c[0]), min(a[1], b[1], c[1]), max(a[0], b[0], c[0]), max(a[1], b[1], c[1])]
            by_z.setdefault(z, []).append(box)
    out = []
    for z, boxes in by_z.items():
        merged = []
        for b in boxes:
            for m in merged:
                if b[0] <= m[2] + 1 and b[2] >= m[0] - 1 and b[1] <= m[3] + 1 and b[3] >= m[1] - 1:
                    m[0], m[1], m[2], m[3] = min(m[0], b[0]), min(m[1], b[1]), max(m[2], b[2]), max(m[3], b[3])
                    break
            else:
                merged.append(list(b))
        # (a second pass: boxes joined late may now touch each other)
        changed = True
        while changed:
            changed = False
            for i in range(len(merged)):
                for j in range(i + 1, len(merged)):
                    m, b = merged[i], merged[j]
                    if b[0] <= m[2] + 1 and b[2] >= m[0] - 1 and b[1] <= m[3] + 1 and b[3] >= m[1] - 1:
                        merged[i] = [min(m[0], b[0]), min(m[1], b[1]), max(m[2], b[2]), max(m[3], b[3])]
                        del merged[j]
                        changed = True
                        break
                if changed:
                    break
        out += [{'z': float(z), 'box': m} for m in merged if (m[2] - m[0]) >= 8 and (m[3] - m[1]) >= 8]
    return out


def _mid(b, a):
    return (b[a] + b[a + 2]) / 2


def flights(shapes):
    """[{axis: 0 x | 1 y, dir: +1 | -1, steps: [tread…] bottom first}]"""
    tr = sorted(_treads(shapes), key=lambda t: t['z'])
    used = set()
    found = []
    for axis in (0, 1):
        across = 1 - axis
        for d in (1, -1):
            for i0 in range(len(tr)):
                if i0 in used:
                    continue
                chain = [i0]
                while True:
                    last = tr[chain[-1]]
                    nxt = None
                    for j in range(chain[-1] + 1, len(tr)):
                        if j in used or j in chain:
                            continue
                        t = tr[j]
                        dz = t['z'] - last['z']
                        if dz < STEP_MIN:
                            continue
                        if dz > STEP_MAX:
                            break
                        run = (_mid(t['box'], axis) - _mid(last['box'], axis)) * d
                        lo = max(t['box'][across], last['box'][across])
                        hi = min(t['box'][across + 2], last['box'][across + 2])
                        width = min(t['box'][across + 2] - t['box'][across], last['box'][across + 2] - last['box'][across])
                        wt = t['box'][across + 2] - t['box'][across]
                        wl = last['box'][across + 2] - last['box'][across]
                        depth = t['box'][axis + 2] - t['box'][axis]
                        ok = RUN_MIN <= run <= RUN_MAX and hi - lo >= 0.7 * max(wt, wl) and 0.4 * run <= depth <= 2.5 * run
                        if ok and len(chain) >= 2:
                            # (even steps: as high and as deep as the first, as wide)
                            r0 = tr[chain[1]]['z'] - tr[chain[0]]['z']
                            u0 = (_mid(tr[chain[1]]['box'], axis) - _mid(tr[chain[0]]['box'], axis)) * d
                            ok = abs(dz - r0) <= EVEN * r0 and abs(run - u0) <= EVEN * u0 and abs(wt - wl) <= EVEN * max(wt, wl)
                        if ok:
                            nxt = j
                            break
                    if nxt is None:
                        break
                    chain.append(nxt)
                if len(chain) >= MIN_STEPS:
                    used.update(chain)
                    found.append({'axis': axis, 'dir': d, 'steps': [tr[k] for k in chain]})
    return found


def wedge(fl, material='stone'):
    """The flight's slope as a convex solid ({points, material}) and its footprint [x0, y0, x1, y1, z0, z1]."""
    a, d, st = fl['axis'], fl['dir'], fl['steps']
    c = 1 - a
    rise0 = st[1]['z'] - st[0]['z']
    floor = st[0]['z'] - rise0
    top = st[-1]['z']
    lo = min(t['box'][c] for t in st)
    hi = max(t['box'][c + 2] for t in st)
    # (along: the bottom step's front edge to the top tread's back edge)
    front = st[0]['box'][a] if d > 0 else st[0]['box'][a + 2]
    back = st[-1]['box'][a + 2] if d > 0 else st[-1]['box'][a]
    length = abs(back - front)
    if length < 1:
        return None, None
    if (top - floor) / length > MAX_SLOPE:
        front = back - d * (top - floor) / MAX_SLOPE

    def pt(along, acr, z):
        return (along, acr, z) if a == 0 else (acr, along, z)
    pts = [pt(front, lo, floor), pt(front, hi, floor), pt(back, lo, top), pt(back, hi, top),
           pt(back, lo, floor), pt(back, hi, floor)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return {'points': pts, 'material': material}, [min(xs), min(ys), max(xs), max(ys), floor, top]


def _solid_box(s):
    pts = [(x, y, z) for x in (s['box'][0], s['box'][3]) for y in (s['box'][1], s['box'][4]) for z in (s['box'][2], s['box'][5])] \
        if 'box' in s else [tuple(p) for p in s['points']]
    return [min(p[0] for p in pts), min(p[1] for p in pts), min(p[2] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts), max(p[2] for p in pts)]


def ramps(shapes, solids, material=None):
    """(solids with each flight's own solids swapped for one slope, [{steps, slope, worst step before}])"""
    fl = flights(shapes)
    if not fl:
        return list(solids), []
    keep = list(solids)
    said = []
    for f in fl:
        mat = material or next((s.get('material') for s in solids if s.get('material')), 'stone')
        w, foot = wedge(f, mat)
        if not w:
            continue
        x0, y0, x1, y1, z0, z1 = foot
        inside = []
        for s in keep:
            b = _solid_box(s)
            # (a solid standing within the flight: its footprint mostly inside, below the top tread and above the floor
            # (a hull round a whole building is never taken))
            ox = max(0.0, min(b[3], x1 + 4) - max(b[0], x0 - 4))
            oy = max(0.0, min(b[4], y1 + 4) - max(b[1], y0 - 4))
            area = max(1e-6, (b[3] - b[0]) * (b[4] - b[1]))
            if ox * oy >= 0.8 * area and b[5] <= z1 + 8 and b[2] >= z0 - 8:
                inside.append(s)
        if not inside:
            continue                     # (no step solids there: its collision isn't steps, left as it is)
        keep = [s for s in keep if s not in inside] + [w]
        rises = [f['steps'][k + 1]['z'] - f['steps'][k]['z'] for k in range(len(f['steps']) - 1)]
        said.append({'steps': len(f['steps']), 'rise': round(z1 - z0, 1), 'slope': round(math.degrees(math.atan2(
            z1 - z0, max(1e-6, (x1 - x0) if f['axis'] == 0 else (y1 - y0)))), 1), 'worst_step': round(max(rises), 1),
            'solids_taken': len(inside)})
    return keep, said
