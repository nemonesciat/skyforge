"""Sloped paths, ramps and switchbacks: the ground shaped into a bench along a line at an even or given grade (POST
/api/ground/path), a ramp between two points (POST /api/ground/ramp), and the zigzag a road takes up a slope steeper
than it may climb (switchbacks, used by roadserve's lay when follow finds the way too steep). One Undo each.

Measured over Tamriel (6 Dec 2026, 1,672 road pieces, ~45,000 rocks, cliffs and mountain pieces):
- The game leaves no retaining walls along its roads: the banks beside them are covered by its rock, cliff and mountain
  meshes as they steepen. Ground 512..2,048 either side of a road is under one of them 35% of the time at 0-5 degrees
  (stray rocks), 55% at 15-20, 72% at 25-30, 88% at 35-40 and 93-98% from 40 to 70: past ~35 degrees the game leaves
  no bare ground (BARE). Side-hill road pieces (ground 300+ over them 1,536 to one side): 91% of those whose bank is 30
  degrees or more have rock on 3+ of 9 bank samples.
- The cliff pieces on road banks (RockCliff03, 06, MountainCliffSm01, MountainTrimSlab and their Snow, PineForest,
  Reach looks) stand nearly upright (tilt median 5-11 degrees; the slabs ~35, leaning with the slope), their +X (the
  cliff face) turned down the slope to the road, sunk deep (RockCliff03's origin a median 564 under the ground at it,
  311 under the road); the big ones' origins 500..1,100 off the road's middle.
- Hairpins: the game turns sharply with RoadCurve90R01, a rounded pad (the stone ~750 x 730) where a road meets it at
  right angles, and makes a U from two of them ~560-1,400 apart (Helgen's, the hill above Windhelm's stables); curves
  lie nearly level (|rx| median 2.1 degrees, p90 11) where straights climb to 0.2. Its roads seldom zigzag (the 7,000
  steps and Bleak Falls Barrow's path are stairs and paths over the land, not switchbacks): so a switchback here is
  legs at the grade asked, joined by level landings of radius HAIRPIN_R paved as a pad of straights turned round it.
"""
import math
import random

import roadserve as R

S = None

BARE = math.tan(math.radians(35))  # (a bank steeper than this gets rock: the game leaves none bare past ~35 degrees)
WALL_CUT = 160.0            # (and only where the cut or fill is this high at least)
SHOULDER = BARE * 0.9        # (a bench's faces kept under this where the hill allows: shoulders as wide as need be)
WALL_EVERY = 0.8            # (rocks along a face this share of their own length apart)
WALL_REACH = 2048.0         # (how far out from the path's edge a face is looked for: as far as it was shaped)
ROCKS = ('RockCliff03', 'RockCliff06')     # (the game's cliff pieces on road banks, when none are placed near)
HAIRPIN_R = 640.0           # (a switchback's landing: the road's middle this far round its centre)
LANDING = 0.0               # (and level: the game's curve pads lie nearly so, |rx| median 2-3 degrees)
LEG_MIN = 1024.0            # (a leg shorter than this isn't worth a hairpin)
LEG_MOST = 20480.0          # (nor longer than this: five cells across the slope)
PATH_W = 972.0              # (a bench as wide as a road piece by default)
GAP_MOST = 4096.0           # (switchback legs at most this far apart along the way up)
TURN_STEP = 420.0           # (a landing's straights this far apart round it: ~45 degrees at HAIRPIN_R)
BEHIND_MOST = 1600.0        # (traced switchbacks this far under the ground (a cut) and the hill is too steep)


def bind(server):
    global S
    S = server


class SlopeError(R.RoadError):
    pass


# ---------- switchbacks ----------

def _fillet(corners, r):
    """The polyline through `corners` with each inner corner rounded to radius r: [(x, y, on a turn?)] every <= 128,
    [(first, last, centre)] of the turns; None where a leg is too short for its turns."""
    tang = []
    for k in range(1, len(corners) - 1):
        p, c, q = corners[k - 1], corners[k], corners[k + 1]
        d1 = ((c[0] - p[0]) / math.dist(p, c), (c[1] - p[1]) / math.dist(p, c))
        d2 = ((q[0] - c[0]) / math.dist(c, q), (q[1] - c[1]) / math.dist(c, q))
        phi = math.acos(max(-1.0, min(1.0, -(d1[0] * d2[0] + d1[1] * d2[1]))))     # (the corner's inside angle)
        t = r / math.tan(phi / 2)
        side = 1.0 if d1[0] * d2[1] - d1[1] * d2[0] > 0 else -1.0                 # (left turn +)
        p1 = (c[0] - d1[0] * t, c[1] - d1[1] * t)
        o = (p1[0] - d1[1] * r * side, p1[1] + d1[0] * r * side)
        tang.append((t, p1, (c[0] + d2[0] * t, c[1] + d2[1] * t), o, math.pi - phi, side))
    for k in range(len(corners) - 1):
        need = (tang[k - 1][0] if k > 0 else 0.0) + (tang[k][0] if k < len(tang) else 0.0)
        if need > math.dist(corners[k], corners[k + 1]) - 64:
            return None
    pts, turns = [(corners[0][0], corners[0][1], False)], []
    step = 128.0

    def run(p, q):
        m = max(1, int(math.ceil(math.dist(p, q) / step)))
        for i in range(1, m + 1):
            pts.append((p[0] + (q[0] - p[0]) * i / m, p[1] + (q[1] - p[1]) * i / m, False))
    cur = corners[0]
    for t, p1, p2, o, sweep, side in tang:
        run(cur, p1)
        first = len(pts) - 1
        a0 = math.atan2(p1[1] - o[1], p1[0] - o[0])
        m = max(2, int(math.ceil(sweep * r / step)))
        for i in range(1, m + 1):
            ang = a0 + side * sweep * i / m
            pts.append((o[0] + r * math.cos(ang), o[1] + r * math.sin(ang), True))
        turns.append((first, len(pts) - 1, o))
        cur = p2
    run(cur, corners[-1])
    return pts, turns


def switchback_design(za, zb, a, b, grade, radius=HAIRPIN_R, room=None):
    """The zigzag from a to b (plan points) climbing from za to zb, or None when the straight way is gentle enough.
    Legs cut across the line a-b diagonally, so that on a hillside rising from a to b each climbs with the ground at
    about `grade`; they're spaced so the hill between one leg's bench and the next stays no steeper than BARE where
    the slope allows (room: the bench's width, a road's by default), and joined by turns of `radius` that climb
    LANDING at most (the game's turns are nearly level). {'points': [(x, y)], 'z': [z at each point], 'turns':
    [(first point, last point, centre, radius)], 'legs': n, 'across': half the zigzag's width, 'spacing': the legs'
    spacing along a-b, 'leg_grade'}."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    D = math.hypot(dx, dy)
    rise = zb - za
    if D < 1 or abs(rise) <= grade * D * 1.02:
        return None
    room = room or 2 * (R.HALF_W + R.FLAT)
    u = (dx / D, dy / D)
    v = (-u[1], u[0])
    slope = abs(rise) / D
    gap = room / (1 - slope / BARE) if slope < 0.85 * BARE else GAP_MOST
    m = max(1, int(round(D / min(GAP_MOST, max(2 * radius, gap)))))       # (corners: m + 1 legs, half ones at the ends)
    pt = lambda al, ac: (a[0] + u[0] * al + v[0] * ac, a[1] + u[1] * al + v[1] * ac)

    def build(m, w):
        sp = D / m
        corners = [tuple(a)] + [pt(sp * (k + 0.5), w if k % 2 == 0 else -w) for k in range(m)] + [tuple(b)]
        got = _fillet(corners, radius)
        if got is None:
            return None
        pts, turns = got
        legs_len = arcs_len = 0.0
        for p, q in zip(pts, pts[1:]):
            if q[2]:
                arcs_len += math.dist(p[:2], q[:2])
            else:
                legs_len += math.dist(p[:2], q[:2])
        gl = (abs(rise) - LANDING * arcs_len) / max(1.0, legs_len)
        return pts, turns, gl, sp
    best = None
    while m <= int(D / (radius * 1.32)) + 1:
        lo, hi = LEG_MIN / 2, LEG_MOST / 2
        top = build(m, hi)
        if top is not None and top[2] <= grade:
            for _ in range(30):                     # (the narrowest zigzag whose legs are no steeper than grade)
                mid = (lo + hi) / 2
                got = build(m, mid)
                if got is not None and got[2] <= grade:
                    hi, top = mid, got
                else:
                    lo = mid
            best = (top, hi)
            break
        m += 1
    if best is None:
        raise SlopeError('That climb is too steep for switchbacks: %.0f up in %.0f at a grade of %.2f doesn\'t fit '
                         'turns of %.0f. Give a higher max_grade, a smaller turn_radius, or start lower down.'
                         % (abs(rise), D, grade, radius))
    (pts, turns, gl, sp), w = best
    sgn = 1.0 if rise > 0 else -1.0
    zs, z = [za], za
    for p, q in zip(pts, pts[1:]):
        z += sgn * (LANDING if q[2] else gl) * math.dist(p[:2], q[:2])
        zs.append(z)
    zs[-1] = zb
    return {'points': [(x, y) for x, y, _t in pts], 'z': zs, 'turns': [(f, l, o, radius) for f, l, o in turns],
            'legs': m + 1, 'across': w, 'radius': radius, 'spacing': sp, 'leg_grade': gl}


def trace_switchbacks(g, a, b, grade, radius=HAIRPIN_R, across=None, step=128.0, landing=LANDING, za=None):
    """Switchbacks that follow the ground: from a, each leg runs across the hill where it rises at a little under
    `grade` (a grade line, as a road is set out on a real hillside), the road climbing at `grade` but never above the
    ground; a leg turns back at a hairpin of `radius` (toward the uphill side; level, or climbing `landing`: a
    track's may) when it strays `across` to one side of the line a-b or the ground ends; on ground gentler than the
    grade it heads straight for b. Downhill is
    traced from b and turned round. za: the height to start from (a's ground by default). {'points', 'z',
    'turns', 'legs', 'across'} as switchback_design, or None when the climb is gentle enough; refused in words when
    it can't get up."""
    zg = g.at(*a)
    za, zb = (zg if za is None else za), g.at(*b)
    if za is None or zb is None:
        raise SlopeError('There is no ground at one end.')
    D = math.dist(a, b)
    if D < 1 or abs(zb - za) <= grade * D * 1.02:
        return None
    if zb < za:
        d = trace_switchbacks(g, b, a, grade, radius, across, step, landing)
        d['z'][-1] = za
        d['points'].reverse()
        d['z'].reverse()
        n = len(d['points']) - 1
        d['turns'] = [(n - l, n - f, c, r) for f, l, c, r in reversed(d['turns'])]
        return d
    across = across or max(2048.0, min(LEG_MOST / 2, D * 0.6))
    u = ((b[0] - a[0]) / D, (b[1] - a[1]) / D)
    v = (-u[1], u[0])
    aim = grade * 0.8                                # (the ground along a leg: the road catches up with it)

    def grad(x, y, e=128.0):
        zx1, zx0, zy1, zy0 = g.at(x + e, y), g.at(x - e, y), g.at(x, y + e), g.at(x, y - e)
        if None in (zx1, zx0, zy1, zy0):
            return None
        return (zx1 - zx0) / (2 * e), (zy1 - zy0) / (2 * e)
    pts, zs, turns = [tuple(a)], [za], []
    p, z = tuple(a), za
    side = 1.0 if (b[0] - a[0]) * v[0] + (b[1] - a[1]) * v[1] >= 0 else 1.0
    # (the first leg goes the side whose way across rises toward b)
    G = grad(*p)
    if G and math.hypot(*G) > grade:
        s_ = math.hypot(*G)
        U = (G[0] / s_, G[1] / s_)
        phi = math.acos(min(1.0, aim / s_))
        dl = (U[0] * math.cos(phi) - U[1] * math.sin(phi), U[0] * math.sin(phi) + U[1] * math.cos(phi))
        side = 1.0 if dl[0] * v[0] + dl[1] * v[1] <= 0 else -1.0
    leg_len, legs, total, limit = 0.0, 1, 0.0, max(40 * D, 400000.0)
    def straight_on(p, z):
        # (b in reach: straight on at no more than the grade, over ground that lies near that straight)
        L = math.dist(p, b)
        if abs(zb - z) > grade * L:
            return False
        m = max(1, int(L / step))
        for i in range(1, m):
            gz = g.at(p[0] + (b[0] - p[0]) * i / m, p[1] + (b[1] - p[1]) * i / m)
            if gz is None or abs(gz - (z + (zb - z) * i / m)) > 160:
                return False
        return True
    while True:
        if math.dist(p, b) <= step * 1.5 or z >= zb - 1 or (len(pts) % 4 == 0 and straight_on(p, z)):
            # (there, or high enough: straight on to b over the ground, no steeper than the grade)
            if math.dist(p, b) > 1:
                m = max(1, int(math.ceil(math.dist(p, b) / step)))
                z0, left = z, math.dist(p, b)
                for i in range(1, m + 1):
                    q = (p[0] + (b[0] - p[0]) * i / m, p[1] + (b[1] - p[1]) * i / m)
                    # (evenly to b's height if the grade allows; else as near as it does)
                    z = z0 + max(-grade * left, min(grade * left, zb - z0)) * i / m
                    pts.append(q)
                    zs.append(z)
            break
        if total > limit:
            raise SlopeError('Switchbacks from %.0f, %.0f could not get up to %.0f, %.0f at a grade of %.2f: the hill '
                             'is too steep or too broken. Give a higher max_grade, or points nearer each other.'
                             % (a[0], a[1], b[0], b[1], grade))
        G = grad(*p)
        sl = math.hypot(*G) if G else 0.0
        tb = ((b[0] - p[0]) / math.dist(p, b), (b[1] - p[1]) / math.dist(p, b))
        if G is None or sl <= grade:
            d = tb                                   # (gentle here: on toward b)
        else:
            U = (G[0] / sl, G[1] / sl)
            # (under the ground (after a level hairpin): flatter across the hill, so the road catches up with it;
            # so far under that it never will, the hill is too steep for switchbacks at this grade)
            behind = (g.at(*p) or z) - z
            if behind > BEHIND_MOST:
                raise SlopeError('Switchbacks from %.0f, %.0f fall %.0f under the ground at %.0f, %.0f: the hill is too '
                                 'steep for them at a grade of %.2f. Give a higher max_grade, or another way up.'
                                 % (a[0], a[1], behind, p[0], p[1], grade))
            phi = math.acos(min(1.0, aim * max(0.25, 1 - behind / 400.0) / sl)) * side
            d = (U[0] * math.cos(phi) - U[1] * math.sin(phi), U[0] * math.sin(phi) + U[1] * math.cos(phi))
            lat = (p[0] - a[0]) * v[0] + (p[1] - a[1]) * v[1]
            going = d[0] * v[0] + d[1] * v[1]
            q = (p[0] + d[0] * step, p[1] + d[1] * step)
            if leg_len > 2 * radius and (abs(lat) > across and lat * going > 0 or g.at(*q) is None):
                # (the hairpin: level, round toward the uphill side, onto the other way across)
                d2 = (U[0] * math.cos(-phi) - U[1] * math.sin(-phi), U[0] * math.sin(-phi) + U[1] * math.cos(-phi))
                h = (pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]) if len(pts) > 1 else d
                hn = math.hypot(*h) or 1.0
                h = (h[0] / hn, h[1] / hn)
                turn = math.atan2(h[0] * d2[1] - h[1] * d2[0], h[0] * d2[0] + h[1] * d2[1])
                if abs(turn) < math.radians(60):
                    turn = math.copysign(math.pi, turn)
                perp = (-h[1], h[0]) if turn > 0 else (h[1], -h[0])
                c = (p[0] + perp[0] * radius, p[1] + perp[1] * radius)
                first = len(pts) - 1
                m = max(3, int(math.ceil(abs(turn) * radius / step)))
                a0 = math.atan2(p[1] - c[1], p[0] - c[0])
                for i in range(1, m + 1):
                    ang = a0 + turn * i / m
                    q = (c[0] + radius * math.cos(ang), c[1] + radius * math.sin(ang))
                    gz = g.at(*q)
                    if landing and gz is not None:
                        z = max(z - landing * abs(turn) * radius / m, min(z + landing * abs(turn) * radius / m, gz))
                    pts.append(q)
                    zs.append(z)
                turns.append((first, len(pts) - 1, c, radius))
                total += abs(turn) * radius
                p = pts[-1]
                side, leg_len, legs = -side, 0.0, legs + 1
                continue
        q = (p[0] + d[0] * step, p[1] + d[1] * step)
        gz = g.at(*q)
        if gz is None:
            raise SlopeError('Switchbacks from %.0f, %.0f ran off the ground at %.0f, %.0f.' % (a[0], a[1], q[0], q[1]))
        z = max(z - grade * step, min(z + grade * step, gz))
        pts.append(q)
        zs.append(z)
        p = q
        leg_len += step
        total += step
    pts[-1] = tuple(b)
    return {'points': pts, 'z': zs, 'turns': turns, 'legs': legs, 'across': across, 'radius': radius}


def resample_design(d):
    """A switchback design's line every SAMPLE: (points, heights, turns [(first, last, centre, radius)], length)."""
    P, Z = d['points'], d['z']
    dist = [0.0]
    for p, q in zip(P, P[1:]):
        dist.append(dist[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    total = dist[-1]
    n = max(1, int(round(total / R.SAMPLE)))
    step = total / n
    pts, zs, k = [], [], 0
    for i in range(n + 1):
        s_ = total * i / n
        while k < len(dist) - 2 and dist[k + 1] < s_:
            k += 1
        t = (s_ - dist[k]) / (dist[k + 1] - dist[k]) if dist[k + 1] > dist[k] else 0.0
        pts.append((P[k][0] + (P[k + 1][0] - P[k][0]) * t, P[k][1] + (P[k + 1][1] - P[k][1]) * t))
        zs.append(Z[k] + (Z[k + 1] - Z[k]) * t)
    turns = [(int(round(dist[a] / step)), int(round(dist[b] / step)), c, r) for a, b, c, r in d['turns']]
    return pts, zs, turns, total


def split_run(i0, i1, turns):
    """A dry stretch's parts: [('leg', first, last, None) | ('turn', first, last, None)]."""
    out, cur = [], i0
    for j0, j1, c, _r in sorted(turns):
        if j1 <= i0 or j0 >= i1:
            continue
        j0, j1 = max(i0, j0), min(i1, j1)
        if j0 > cur:
            out.append(('leg', cur, j0, None))
        out.append(('turn', j0, j1, c))
        cur = j1
    if cur < i1 or not out:
        out.append(('leg', cur, i1, None))
    return out


def lay_turn(line, prof, j0, j1, K):
    """A landing paved along the turn: straights tangent to it every ~TURN_STEP, pitched with it (the game's turns are
    pads of stone, RoadCurve90R01, lying nearly level), all within the turn."""
    out = []
    L = (j1 - j0) * R.SAMPLE
    # (each straight's middle half its length in from the turn's ends: none reaches back over a leg, which climbs)
    m0, m1 = j0 + 512.0 / R.SAMPLE, j1 - 512.0 / R.SAMPLE
    if m1 <= m0:
        m0 = m1 = (j0 + j1) / 2.0
    n = max(1, int(math.ceil((m1 - m0) * R.SAMPLE / TURN_STEP)))
    for i in range(n + 1):
        k = int(round(m0 + (m1 - m0) * i / n))
        a, b = max(0, k - 2), min(len(line) - 1, k + 2)
        hx, hy, run = R._chord(line, a, b)
        pitch = (prof[b][0] - prof[a][0]) / max(1.0, run)
        x, y = line[k]
        out.append({'base': K['straight'], 'p': [x, y, prof[k][0] + R.SUNK] + list(R.road_turn(hx, hy, pitch)),
                    'len': 1024.0, 'kind': 'road', 'h': (hx, hy), 'pitch': pitch, 'turn': True})
    return out


# ---------- rock on steep faces ----------

_ROCKS = {'gd': None, 'by': {}}


def rock_records():
    """{editor ID lower: record key} of the land's rock and cliff pieces (landscape\\rocks, \\cliffs, \\mountains),
    the game's and any plugin's, and the active plugin's new records not yet saved whose editor ID says rock or cliff."""
    if _ROCKS['gd'] is not S.GD:
        by = {}
        for f, (_i, r) in S.GD.forms.items():
            if r.tag != 'STAT':
                continue
            e = (S.GD.edid(f) or '').lower()
            if not e or not ('rock' in e or 'cliff' in e or 'mountain' in e):
                continue
            by[e] = S.GD.key(f)
        _ROCKS.update(gd=S.GD, by=by)
    out = dict(_ROCKS['by'])
    for k, rec in (getattr(S.ED, 'records', None) or {}).items():
        e = str((rec or {}).get('EDID') or '').lower()
        if k.startswith('%+R') and ('rock' in e or 'cliff' in e):
            out[e] = k[1:]
    return out


def _bounds(key):
    import struct
    try:
        if str(key).startswith('+R'):
            rec = S.ED.records.get('%' + key) or {}
            ob = rec.get('OBND')
            if isinstance(ob, (list, tuple)) and len(ob) == 6:
                return tuple(float(v) for v in ob)
            src = rec.get('_copied_from') or rec.get('_from')
            key = src or key
        ob = S.GD.fields(S.GD.from_key(key)).get('OBND', b'')
        if len(ob) == 12:
            return tuple(float(v) for v in struct.unpack('<6h', ob))
    except (KeyError, ValueError, TypeError, AttributeError):
        pass
    return (-518.0, -638.0, -106.0, 782.0, 704.0, 725.0)   # (RockCliff03's)


def rock_kit(g, cells, want=None):
    """The cliff pieces a steep face gets: [(record key, bounds)]. want: a record key, or an editor ID or its start
    (RockCliff03, MyMod_RockCliff); else the RockCliff pieces most placed near (in their look: Snow, PineForest...);
    else the game's RockCliff03 and 06."""
    by = rock_records()
    keys = []
    if want:
        w = str(want)
        if ':' in w or w.startswith('+R'):
            keys = [w]
        else:
            lw = w.lower()
            keys = [by[lw]] if lw in by else [k for e, k in sorted(by.items()) if e.startswith(lw)][:4]
        if not keys:
            raise SlopeError('%s isn\'t a rock or cliff piece in the load order (give its key, or its editor ID).' % want)
    else:
        votes = {}
        for xy in cells:
            for t in (g.cells.get(xy) or {}).get('things') or []:
                e = str(t.get('base') or '').lower()
                if e.startswith('rockcliff') and t.get('bkey'):
                    votes[t['bkey']] = votes.get(t['bkey'], 0) + 1
        keys = [k for k, _n in sorted(votes.items(), key=lambda kv: -kv[1])[:2]]
        if not keys:
            keys = [by[e.lower()] for e in ROCKS if e.lower() in by]
    return [(k, _bounds(k)) for k in keys]


def _benches(line, half):
    """f(x, y, k, reach): whether a point within reach stands on the bench of the line away from point k (so a rock
    for one leg's face doesn't stand on the next leg)."""
    cell = 512.0
    grid = {}
    for i, (x, y) in enumerate(line):
        grid.setdefault((int(x // cell), int(y // cell)), []).append(i)
    far = int(2 * (half + 1024) / R.SAMPLE)

    def near(x, y, k, reach):
        lim = half + reach
        n = int(math.ceil(lim / cell))
        cx, cy = int(x // cell), int(y // cell)
        for i_ in range(cx - n, cx + n + 1):
            for j_ in range(cy - n, cy + n + 1):
                for i in grid.get((i_, j_), ()):
                    if abs(i - k) > far and math.hypot(line[i][0] - x, line[i][1] - y) < lim:
                        return True
        return False
    return near


def wall_pieces(g, line, zs, half, kit, rng, only=None):
    """Rock along the bench's faces where they're steeper than BARE and WALL_CUT high or more: the game's cliff pieces
    upright, their face (+X) turned to the path, sunk into the bank; rows up a tall cut. On a fill, under the edge,
    face out. [{base, p, s, kind: 'wall'}]. only: the line's indices to look along (all by default)."""
    out = []
    if not kit:
        return out
    idx = list(range(len(line))) if only is None else sorted(only)
    if not idx:
        return out
    pt = 128.0
    near = _benches(line, half)
    taken = {}                                       # (rocks placed, by the 512 square: one face seen from two legs)

    def crowded(px, py, gap):
        for i in range(int(px // 512) - 2, int(px // 512) + 3):
            for j in range(int(py // 512) - 2, int(py // 512) + 3):
                if any(math.hypot(qx - px, qy - py) < gap for qx, qy in taken.get((i, j), ())):
                    return True
        return False
    for side in (1.0, -1.0):
        carry = 1e9                                  # (how far along since the last rock on this side)
        prev = None
        for k in idx:
            x, y = line[k]
            if prev is not None:
                carry += math.hypot(x - prev[0], y - prev[1])
            prev = (x, y)
            j0, j1 = max(0, k - 1), min(len(line) - 1, k + 1)
            hx, hy = line[j1][0] - line[j0][0], line[j1][1] - line[j0][1]
            L = math.hypot(hx, hy) or 1.0
            hx, hy = hx / L, hy / L
            rx, ry = hy * side, -hx * side           # (out from the path, on this side)
            z0 = zs[k]
            # (the face: the ground shaped here, going out from the edge to where it lies as it was)
            prof = []
            d = half
            while d <= half + WALL_REACH:
                gz = g.at(x + rx * d, y + ry * d)
                was = g.at(x + rx * d, y + ry * d, new=False)
                if gz is None or was is None:
                    break
                prof.append((d, gz))
                if abs(gz - was) < 4 and d > half + pt:
                    break
                d += pt
            if len(prof) < 3:
                continue
            # (the steep stretch of it: where it's past BARE, and how high that stretch is)
            st = [i for i in range(len(prof) - 1) if abs(prof[i + 1][1] - prof[i][1]) / pt > BARE]
            if not st:
                continue
            i0, i1 = st[0], st[-1] + 1
            high = abs(prof[i1][1] - prof[i0][1])
            if high < WALL_CUT:
                continue
            cut = prof[i1][1] > prof[i0][1]          # (rising away from the path: a cut; falling: a bank of fill)
            base, ob = kit[rng.randrange(len(kit))]
            s = round(rng.uniform(0.85, 1.15), 2)
            along = (ob[4] - ob[1]) * s
            if carry < along * WALL_EVERY:
                continue
            carry = 0.0
            front, back, h = ob[3] * s, -ob[0] * s, (ob[5] - ob[2]) * s
            # (as the game's: upright, sunk ~0.55 of its height under the ground at its origin, its face down the
            # slope (to the path on a cut, away on a fill); one up the stretch for each ~0.7 of its height)
            n = max(1, min(4, int(round(high / (0.7 * h)))))
            rows = []
            for j in range(n):
                f = (j + 0.5) / n
                zt = prof[i0][1] + (prof[i1][1] - prof[i0][1]) * f
                dd = next((d for d, gz in prof[i0:i1 + 1] if (gz >= zt if cut else gz <= zt)), prof[i1][0])
                dd += back * 0.3 if cut else -back * 0.3
                rows.append((max(half + front * 0.5, dd), (g.at(x + rx * dd, y + ry * dd) or zt) - 0.55 * h))
            face = (-rx, -ry) if cut else (rx, ry)
            for dd, zz in rows:
                jit = rng.uniform(-0.25, 0.25)
                rz = math.atan2(-face[1], face[0]) + jit
                px, py = x + rx * dd + hx * rng.uniform(-64, 64), y + ry * dd + hy * rng.uniform(-64, 64)
                if near is not None and near(px, py, k, max(front, back) * 0.8):
                    break                           # (it would stand on a bench: the next leg's, a turn's)
                if crowded(px, py, along * 0.6):
                    continue
                taken.setdefault((int(px // 512), int(py // 512)), []).append((px, py))
                out.append({'base': base, 'p': [px, py, zz, 0.0, 0.0, rz % (2 * math.pi)], 's': s, 'len': along,
                            'kind': 'wall', 'h': (hx, hy), 'pitch': 0.0})
    return out


# ---------- things on moved ground ----------

def reseat(g, new, cells):
    """Things standing on ground that moved, moved with it: ([(thing, new p)], [road pieces moved])."""
    size = g.size
    moves, roads = [], []
    for xy in sorted(set(cells) | set(new)):
        c = g.cell(xy[0], xy[1], things=True) or {}
        for t in c.get('things') or []:
            p = t.get('p')
            if not p or t.get('state') == 'removed' or not t.get('key') or t.get('fx'):
                continue
            cx, cy = int(math.floor(p[0] / size)), int(math.floor(p[1] / size))
            if (cx, cy) != tuple(xy) or (cx, cy) not in new:
                continue
            was = g.at(p[0], p[1], new=False)
            now = g.at(p[0], p[1])
            if was is None or now is None or abs(p[2] - was) > 160 or abs(now - was) < 0.5:
                continue
            moves.append((t, [p[0], p[1], round(p[2] + now - was, 2)] + list(p[3:6])))
            model = (t.get('model') or '').lower()
            if 'landscape\\roads\\' in model or any(w in str(t.get('base') or '').lower() for w in ('road', 'bridge')):
                roads.append({'ref': t['key'], 'what': t.get('base') or t.get('bkey'), 'dz': round(now - was)})
    return moves, roads


# ---------- the bench ----------

def _world(body):
    GD = S.GD
    world = body.get('world')
    if not world:
        raise SlopeError('Give the world (its key, or an outdoor cell\'s key).')
    if str(world).startswith('+C'):
        return world.split('|')[0]
    fid = GD.from_key(world)
    if GD.forms.get(fid, (0, None))[1] is None:
        raise SlopeError('%s isn\'t in the load order.' % world)
    if GD.forms[fid][1].tag == 'CELL':
        w = GD.ext_cells.get(fid)
        if w is None:
            raise SlopeError('%s is an interior: the ground is outside.' % world)
        return GD.key(w)
    if GD.forms[fid][1].tag != 'WRLD':
        raise SlopeError('%s isn\'t a worldspace.' % world)
    return world


def _beds_along(line, zs, half):
    out = []
    for k in range(0, len(line) - 1, 2):
        j = min(len(line) - 1, k + 2)
        hx, hy, L = R._chord(line, k, j)
        mx, my = (line[k][0] + line[j][0]) / 2, (line[k][1] + line[j][1]) / 2
        out.append((mx, my, hx, hy, L / 2 + 8, half, (zs[k] + zs[j]) / 2, (zs[j] - zs[k]) / max(1.0, L)))
    return out


def plan(body):
    """The bench worked out, nothing changed: (report, changes, [(cell key, piece)] to place)."""
    world = _world(body)
    raw = body.get('points') or []
    pts = [R._point_of(p) for p in raw]
    if len(pts) < 2:
        raise SlopeError('Give at least two points: [[x, y], [x, y], ...].')
    width = float(body.get('width') or PATH_W)
    if not 64 <= width <= 4096:
        raise SlopeError('width is the bench\'s width in game units: 64 to 4096 (a road piece is 972).')
    half = width / 2
    g = R.Ground(world)
    line0 = R.smooth(pts, 2) if len(pts) > 2 and body.get('smooth', True) is not False else pts
    line, length = R.resample(line0)
    if length < 128:
        raise SlopeError('That\'s too short: the points are %.0f apart.' % length)
    zg = [g.at(x, y) for x, y in line]
    if any(z is None for z in zg):
        k = zg.index(None)
        raise SlopeError('The line runs off the ground at %.0f, %.0f.' % line[k])
    z0 = float(raw[0][2]) if isinstance(raw[0], (list, tuple)) and len(raw[0]) > 2 else zg[0]
    if body.get('from_z') is not None:
        z0 = float(body['from_z'])
    grade = body.get('grade')
    if grade is not None:
        grade = float(grade)
        if abs(grade) > 0.6:
            raise SlopeError('grade is rise over run along the line: -0.6 to 0.6 (0.2 is about 11 degrees; - goes down).')
        zs = [z0 + grade * length * i / max(1, len(line) - 1) for i in range(len(line))]
    else:
        z1 = float(raw[-1][2]) if isinstance(raw[-1], (list, tuple)) and len(raw[-1]) > 2 else zg[-1]
        if body.get('to_z') is not None:
            z1 = float(body['to_z'])
        zs = [z0 + (z1 - z0) * i / max(1, len(line) - 1) for i in range(len(line))]
        grade = (z1 - z0) / length
        if abs(grade) > 0.6:
            raise SlopeError('From %.0f to %.0f in %.0f is a grade of %.2f: at most 0.6 (31 degrees). Lengthen the '
                             'line, or give grade and let it end where it ends.' % (z0, z1, length, grade))
    size = g.size
    near = sorted({(int(math.floor((x + dx) / size)), int(math.floor((y + dy) / size)))
                   for x, y in line[::4] + line[-1:] for dx in (-2500, 0, 2500) for dy in (-2500, 0, 2500)})
    g.load(near, things=True)
    beds = _beds_along(line, zs, half - R.FLAT if half > R.FLAT + 64 else half * 0.5)
    new, cut, fill = R.bed_ground(g, beds, even=True, shoulder=SHOULDER)
    g.new = new
    rng = random.Random(int(body.get('seed') or 1))
    walls = []
    if body.get('walls', True) is not False:
        kit = rock_kit(g, near, body.get('wall'))
        walls = wall_pieces(g, line, zs, half, kit, rng)
    moves, roads = reseat(g, new, near)
    rep = {'world': world, 'length': round(length), 'grade': round(grade, 3), 'from_z': round(zs[0]),
           'to_z': round(zs[-1]), 'width': round(width), 'most_cut': round(cut), 'most_fill': round(fill),
           'cells': len(new), 'changed_cells': sorted([x, y] for x, y in new), 'moved': len(moves),
           'walls': len(walls), 'line': [[round(x), round(y), round(z)] for (x, y), z in zip(line[::8], zs[::8])]}
    if roads:
        rep['roads_moved'] = roads[:12]
        rep['warning'] = ('%d road or bridge pieces stand on ground this moves: they go up and down with it. '
                          'undo_last_change and go round them, or lay the road again over the bench.' % len(roads))
    rep['plan'] = [{'base': p['base'], 'edid': _edid(p['base']), 'kind': p['kind'], 's': p['s'],
                    'p': [round(v, 2) for v in p['p'][:3]] + [round(v, 4) for v in p['p'][3:]]} for p in walls]
    changes = changes_of(g, new, moves)
    placed = placed_of(g, walls)
    return rep, changes, placed


def _edid(key):
    try:
        return R._edid(key)
    except (KeyError, ValueError):
        return key


def changes_of(g, new, moves):
    changes = {}
    for (cx, cy), h in new.items():
        c = g.cells[(cx, cy)]
        L = c['land']
        changes['#' + c['cell']] = {'h': [round(float(v), 2) for v in h], 'c': L.get('c'), 'q': L['q'],
                                    'hide': int(L.get('hide') or 0) & 0xF}
    for t, p in moves:
        cur = S._ref_state(t['key'])
        changes[t['key']] = dict(cur, p=[float(v) for v in p])
    return changes


def placed_of(g, pieces):
    out = []
    size = g.size
    for p in pieces:
        cx, cy = int(math.floor(p['p'][0] / size)), int(math.floor(p['p'][1] / size))
        c = g.cell(cx, cy)
        if c and c.get('cell'):
            out.append((c['cell'], p))
    return out


def apply(report, changes, placed, label):
    keys = []
    for cell, p in placed:
        k = S.ED.new_key()
        changes[k] = {'base': p['base'], 'cell': cell, 'p': [round(float(v), 4) for v in p['p']],
                      's': float(p.get('s', 1.0))}
        keys.append(k)
    if not changes:
        raise SlopeError('Nothing to change there: the ground already lies so.')
    S.nav_follow_ground(changes)
    S.ED.apply(label, changes)
    report.pop('plan', None)
    report['keys'] = keys
    report['edits'] = S.ED.summary()
    return report


def shape(body):
    """POST /api/ground/path {world, points: [[x, y(, z)], ...], width (972), grade (rise over run from the first
    point: + up, - down; else even from the first point's height to the last's), from_z, to_z, walls (rock on faces
    steeper than the game leaves bare: true), wall (a rock piece's key or editor ID), seed, preview}: the ground cut
    and banked into a bench along the line, level across, its rims eased back; things on moved ground moved with it,
    road pieces on it warned about. One Undo; preview: true changes nothing."""
    report, changes, placed = plan(body)
    if body.get('preview'):
        report['preview'] = True
        return report
    return apply(report, changes, placed, body.get('label') or 'Sloped path (%.0f long, grade %.2f)' % (
        report['length'], report['grade']))


def ramp(body):
    """POST /api/ground/ramp {world, from: [x, y(, z)], to: [x, y(, z)], width (512), walls (false), preview}: the
    Ground card's Ramp: an even slope between two points (their ground's heights unless z is given), as wide as
    asked, eased into the ground either side. One Undo; preview: true changes nothing."""
    a, b = body.get('from'), body.get('to')
    if not (isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) >= 2 and len(b) >= 2):
        raise SlopeError('Give from and to: [x, y] or [x, y, z] each.')
    sub = {'world': body.get('world'), 'points': [list(a), list(b)], 'width': body.get('width') or 512.0,
           'walls': bool(body.get('walls', False)), 'wall': body.get('wall'), 'smooth': False}
    report, changes, placed = plan(sub)
    if body.get('preview'):
        report['preview'] = True
        return report
    return apply(report, changes, placed, body.get('label') or 'Ramp (%.0f long)' % report['length'])


def cliffs(body):
    """POST /api/ground/cliffs {world, at: [x, y], r (2048), steep (35: degrees from which ground gets rock), wall (a
    rock piece's key or editor ID start; else the cliff pieces placed near, else the game's RockCliff03/06), seed,
    preview}: the Ground card's Cliffs brush (10 Dec 2026, the owner: terrain tools after Gaea's cliffs). Every face
    inside the circle steeper than `steep` gets cliff pieces as the game stands them on its mountainsides: upright,
    their face (+X) down the slope, sunk ~0.55 of their height, steepest faces first, spaced by their own length, never
    over rock or buildings already there or on a road. One Undo; preview changes nothing."""
    world = _world(body)
    at = body.get('at')
    if not (isinstance(at, (list, tuple)) and len(at) >= 2):
        raise SlopeError('Give at: [x, y], the middle of the circle.')
    cx, cy = float(at[0]), float(at[1])
    r = max(256.0, min(8192.0, float(body.get('r') or 2048)))
    steep = math.tan(math.radians(max(20.0, min(80.0, float(body.get('steep') or 35)))))
    g = R.Ground(world)
    size = g.size
    near = sorted({(int(math.floor((cx + dx) / size)), int(math.floor((cy + dy) / size)))
                   for dx in (-r, 0, r) for dy in (-r, 0, r)})
    g.load(near, things=True)
    kit = rock_kit(g, near, body.get('wall'))
    rng = random.Random(int(body.get('seed') or 1))
    # (what's there already: rock, buildings and roads keep their room)
    taken = []
    for xy in near:
        for t in (g.cells.get(xy) or {}).get('things') or []:
            if t.get('marker') or t.get('state') == 'removed' or not t.get('p'):
                continue
            m = str(t.get('model') or '').lower()
            e = str(t.get('base') or '').lower()
            if 'rock' in e or 'cliff' in e or 'mountain' in e or m.startswith(('architecture', 'landscape\\roads', 'dungeons')):
                ob = _bounds(t['bkey']) if t.get('bkey') else None
                rad = 0.4 * math.hypot(ob[3] - ob[0], ob[4] - ob[1]) * (t.get('s') or 1.0) if ob else 256.0
                taken.append((t['p'][0], t['p'][1], rad))
    # (the steep places: every 192 inside the circle, steepest first)
    cand = []
    step = 192.0
    n = int(r // step)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x, y = cx + i * step, cy + j * step
            if math.hypot(x - cx, y - cy) > r:
                continue
            z = g.at(x, y)
            ex, wx, ny, sy = g.at(x + 128, y), g.at(x - 128, y), g.at(x, y + 128), g.at(x, y - 128)
            if None in (z, ex, wx, ny, sy):
                continue
            gx, gy = (ex - wx) / 256.0, (ny - sy) / 256.0
            sl = math.hypot(gx, gy)
            wl = g.water(x, y) if sl >= steep else None
            if sl >= steep and (wl is None or z > wl + 64):      # (not under water)
                cand.append((sl, x, y, z, -gx / sl, -gy / sl))
    cand.sort(key=lambda c: -c[0])
    pieces = []
    for sl, x, y, z, fx, fy in cand:
        base, ob = kit[rng.randrange(len(kit))]
        s = round(rng.uniform(0.85, 1.15), 2)
        along, h = (ob[4] - ob[1]) * s, (ob[5] - ob[2]) * s
        gap = along * 0.6
        if any(math.hypot(px - x, py - y) < max(gap, pr) for px, py, pr in taken):
            continue
        rz = math.atan2(-fy, fx) + rng.uniform(-0.25, 0.25)
        pieces.append({'base': base, 'p': [x, y, z - 0.55 * h, 0.0, 0.0, rz % (2 * math.pi)], 's': s, 'kind': 'wall'})
        taken.append((x, y, gap))
    rep = {'world': world, 'steep_spots': len(cand), 'walls': len(pieces), 'kit': [_edid(k) for k, _b in kit],
           'plan': [{'base': p['base'], 'edid': _edid(p['base']), 'kind': 'wall', 's': p['s'],
                     'p': [round(v, 2) for v in p['p'][:3]] + [round(v, 4) for v in p['p'][3:]]} for p in pieces]}
    if body.get('preview'):
        rep['preview'] = True
        return rep
    if not pieces:
        raise SlopeError('No ground there is steeper than %s degrees without rock on it already.' % (body.get('steep') or 35))
    return apply(rep, {}, placed_of(g, pieces), body.get('label') or 'Cliffs on steep ground (%d)' % len(pieces))


POST = {'/api/ground/path': shape, '/api/ground/ramp': ramp, '/api/ground/cliffs': cliffs}
