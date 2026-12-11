"""Ease steep roads (World › Ease steep roads here…; agent tool ease_road; POST /api/road/ease).

Black Marsh, 11 Dec 2026: where its stone roads met the ground levelled for Archon's temple and Stormhold's fort, the
ground fell away too steeply for the road, so 1,265 stones were left out (95 spots too steep at Archon, 77 at
Stormhold); the showcase eased them with a script of its own. Here: along a road's line (a kept Road along a line, or
points), the ground sampled every 128; stretches steeper than max_deg, each widened to the good ground on either side,
get an even ramp from one to the other (slopeserve's bench: the road's width, eased into the ground either side, things
on moved ground moved with it). A stretch whose steep part runs longer than MAX_GAP is a cliff or a wall, not an edge:
said, not forced. One Undo for the whole road; preview: true changes nothing."""
import math

import roadserve as R
import slopeserve

S = None
STEP = 128.0
MAX_GAP = 1600.0        # (steep ground longer than this along the road: a cliff, left alone and said)
EDGE = 256.0            # (each eased stretch reaches this far onto good ground either side)


def bind(server):
    global S
    S = server


def _points(body):
    if body.get('line'):
        import lineserve
        ln = lineserve._lines().get(body['line'])
        if not ln:
            raise ValueError('No kept line %s here: World › Road along a line lists them (GET /api/lines).' % body['line'])
        return [p for p in ln['points'] if isinstance(p, list)], ln.get('world')
    pts = body.get('points') or []
    if len(pts) < 2:
        raise ValueError('Give the road: line (a kept line\'s id from GET /api/lines) or points [[x, y], ...].')
    return pts, None


def stretches(world, pts, max_deg):
    """([(i0, i1, z0, z1, worst degrees)], [cliffs: (x, y, length)], line, heights)"""
    g = R.Ground(world)
    line, length = R.resample([R._point_of(p) for p in pts], STEP)
    if length < STEP * 2:
        raise ValueError('That road is too short to ease (%.0f).' % length)
    zs = [g.at(x, y) for x, y in line]
    lim = math.tan(math.radians(max_deg))
    steep = [i for i in range(len(line) - 1) if zs[i] is not None and zs[i + 1] is not None
             and abs(zs[i + 1] - zs[i]) / STEP > lim]
    runs = []
    for i in steep:
        if runs and i - runs[-1][1] <= 2:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1])
    out, cliffs = [], []
    reach = int(EDGE // STEP)
    for a, b in runs:
        i0, i1 = max(0, a - reach), min(len(line) - 1, b + reach)
        if zs[i0] is None or zs[i1] is None:
            continue
        # (widened along the road until an even ramp fits under the limit: a step 600 high needs ~1,100 of road)
        while abs(zs[i1] - zs[i0]) / max(STEP, (i1 - i0) * STEP) > lim * 0.95 and (i1 - i0) * STEP < MAX_GAP:
            i0, i1 = max(0, i0 - 1), min(len(line) - 1, i1 + 1)
            if zs[i0] is None or zs[i1] is None or (i0 == 0 and i1 == len(line) - 1):
                break
        if None in (zs[i0], zs[i1]) or abs(zs[i1] - zs[i0]) / max(STEP, (i1 - i0) * STEP) > lim:
            mid = line[(a + b) // 2]
            cliffs.append((round(mid[0]), round(mid[1]), round(abs((zs[b] or 0) - (zs[a] or 0)))))
            continue
        worst = max(math.degrees(math.atan(abs(zs[k + 1] - zs[k]) / STEP)) for k in range(a, b))
        if out and i0 <= out[-1][1]:                 # (two stretches meeting: one ramp over both)
            p = out.pop()
            i0, worst = p[0], max(worst, p[4])
        out.append((i0, i1, zs[i0], zs[i1], worst))
    return out, cliffs, line, zs


def ease(body):
    world = body.get('world')
    pts, lw = _points(body)
    world = world or lw
    if not world:
        raise ValueError('Give world (its key, e.g. "Skyrim.esm:00003C").')
    max_deg = float(body.get('max_deg') or 28)
    if not 10 <= max_deg <= 45:
        raise ValueError('max_deg is the steepest the road may climb, 10 to 45 degrees (28 by default).')
    width = float(body.get('width') or 700)
    st, cliffs, line, zs = stretches(world, pts, max_deg)
    rep = {'world': world, 'eased': [], 'cliffs': [{'x': x, 'y': y, 'rise': n} for x, y, n in cliffs],
           'max_deg': max_deg}
    for i0, i1, z0, z1, worst in st:
        run = (i1 - i0) * STEP
        rep['eased'].append({'from': [round(line[i0][0]), round(line[i0][1]), round(z0)],
                             'to': [round(line[i1][0]), round(line[i1][1]), round(z1)], 'length': round(run),
                             'was_deg': round(worst, 1), 'now_deg': round(math.degrees(math.atan(abs(z1 - z0) / run)), 1)})
    if cliffs:
        rep['note'] = ('%d stretch%s rise%s more than a ramp under %.0f degrees can take within %.0f of road (a cliff or a '
                       'wall): left alone. Move the road round it, or ramp it by hand (Ground card › Ramp).'
                       % (len(cliffs), '' if len(cliffs) == 1 else 'es', 's' if len(cliffs) == 1 else '', max_deg, MAX_GAP))
    if body.get('preview') or not st:
        rep['preview'] = bool(body.get('preview'))
        if not st:
            rep['nothing'] = 'Nowhere along it is steeper than %.0f degrees%s.' % (max_deg, ' but the cliffs said' if cliffs else '')
        return rep
    n0 = len(S.ED.undo)
    for i0, i1, z0, z1, _w in st:
        sub = {'world': world, 'points': [[line[i0][0], line[i0][1], z0], [line[i1][0], line[i1][1], z1]],
               'width': width, 'walls': False, 'smooth': False}
        try:
            r, changes, placed = slopeserve.plan(sub)
            slopeserve.apply(r, changes, placed, 'Ease a road')
        except ValueError as e:
            rep.setdefault('skipped', []).append({'at': [round(line[i0][0]), round(line[i0][1])], 'why': str(e)})
            rep['eased'] = [x for x in rep['eased'] if x['from'][:2] != [round(line[i0][0]), round(line[i0][1])]]
    n = len(S.ED.undo) - n0
    if n > 1:
        S.ED.merge_last(n, 'Ease steep road (%d stretch%s)' % (n, '' if n == 1 else 'es'))
    rep['edits'] = S.ED.summary()
    return rep


POST = {'/api/road/ease': ease}
