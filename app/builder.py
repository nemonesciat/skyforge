"""New building from a learnt kit style (buildlearn.py): rows x columns of the kit's frames, each frame place laid with
a content the game itself used for that role, and checks that what's built is closed (docs/building-builder.md
parts 2-3). Pure: a style in, pieces out (in the building's own frame: x along its columns, y across its rows, z 0 the
frames' foot; turns in radians as the game's rz).

build(style, rows, cols, seed, door, snow) -> {'pieces': [{base, p: [x, y, z, rx, ry, rz], s, cls}], 'size', ...}
check(style, pieces, boxes) -> problems (an empty list: closed walls at standing height, roof over every frame)"""
import math
import random


def _gap(style, a, b):
    """The game's commonest gap between frame rows of ranks a and b (e.g. 'a' to 'm')."""
    best = None
    for k, n in style['gaps']['rows'].items():
        pair, d = k.rsplit(' ', 1)
        if pair == '%s>%s' % (a, b) and (best is None or n > best[1]):
            best = (int(d), n)
    if best is None:
        raise ValueError('The game has no %s building that wide.' % style['label'].lower())
    return best[0]


def _rank(i, n):
    return 'ab' if n == 1 else ('a2' if i == 0 else 'b2') if n == 2 else 'a' if i == 0 else 'b' if i == n - 1 else 'm'


def _crank(i, n):
    return 'se' if n == 1 else 's' if i == 0 else 'e' if i == n - 1 else 'm'


def layout(style, rows, cols):
    """(ys, xs): where the frame rows and columns stand."""
    ys = [0]
    for i in range(rows - 1):
        ys.append(ys[-1] + _gap(style, _rank(i, rows), _rank(i + 1, rows)))
    col = max(style['gaps']['cols'].items(), key=lambda kv: kv[1])[0] if style['gaps']['cols'] else 256
    xs = [i * int(col) for i in range(cols)]
    return ys, xs


def _pick(rnd, weighted):
    tot = sum(n for _v, n in weighted)
    r = rnd.random() * tot
    for v, n in weighted:
        r -= n
        if r <= 0:
            return v
    return weighted[-1][0]


def limits(style):
    """Rows and columns the game's buildings of the style have: (most rows, most columns)."""
    rs = [int(k.split('x')[0]) for k in style['sizes']]
    cs = [int(k.split('x')[1]) for k in style['sizes']]
    return (max(rs) if rs else 1, max(cs) if cs else 1)


def shapes(style):
    """Which sizes the style can build, as [rows, cols] with 3 standing for 3 or more (a frame place's role depends
    only on whether it's first, middle or last, so one build of each kind says it for every size): ~0.5 s."""
    ok = []
    for r in (1, 2, 3):
        for c in (1, 2, 3):
            try:
                build(style, r, c, 0)
                ok.append([r, c])
            except ValueError:
                pass
    return ok


def can(style, rows, cols, ok=None):
    """Whether rows x cols can be built (shapes() asked once; pass it in when known)."""
    return [min(rows, 3), min(cols, 3)] in (ok if ok is not None else shapes(style))


STARTS = 4          # (fresh starts when repairs get stuck)
REPAIRS = 200       # (re-choices of the frame places next to a problem before giving up)
REACH = 300.0       # (a problem point belongs to the frame places this near it)


def build(style, rows, cols, seed=0, door='front', snow=False, closed=True, wing=None, walls=None):
    """A building of rows x cols frame places, checked before it's given (the owner: "valid" means checked). Each
    frame place gets a content the game itself used for its role. Contents taken from different game buildings
    don't always meet (a side wall is one column's in one shack, the next column's in another; some shacks are
    mirrored), so it's repaired the constraint solver's way (min-conflicts): while check() finds a problem (closed:
    walls all round; else only the roof), the frame places next to it get another of their role's contents.
    door: front (-y side), back, left (-x), right, or None.
    wing: {'cols': its length in frame places, 'rows': 1 or 3 (its width), 'at': 'start' (-x end) or 'end'}: an L, the
    wing off the back (+y) of the main building, joined by one of the game's own corners (see joins()).
    walls: {panel id: 'plain' | 'window' | 'door'} (ids from panels(): a wall panel's grid cell and side), laid over
    what the roles chose; panels of one group are the same size, so the building stays closed (and is checked).
    ValueError when the game's buildings can't make one."""
    if rows < 1 or cols < 1:
        raise ValueError('A building needs at least one row and one column.')
    boxes = {k: tuple(v) for k, v in (style.get('boxes') or {}).items()}
    ys, xs = layout(style, rows, cols)
    alts = {('m',) + k: v for k, v in _alts(style, rows, cols).items()}
    pos = {n: (xs[n[1]], ys[n[2]]) for n in alts}
    join = None
    if wing:
        wr, wc = int(wing.get('rows') or 1), int(wing.get('cols') or 1)
        js = joins(style, wr)
        if not js:
            raise ValueError('The game has no L-shaped %s with a wing %d frame%s wide to learn the corner from.'
                             % (style['label'].lower(), wr, '' if wr == 1 else 's'))
        if not can_l(style, rows, cols, wr, wc):
            raise ValueError('No L-shaped %s of %d x %d with a wing of %d x %d can be made from the game\'s.'
                             % (style['label'].lower(), rows, cols, wr, wc))
        join = js[seed % len(js)]
        wys, wxs = layout(style, wr, wc)
        span = join['span']
        ox = xs[-1] if wing.get('at') == 'end' else xs[0] + span
        o = (ox, ys[-1] + join['gap'])
        join = dict(join, o=o, wxs=wxs, wys=wys)
        for k, v in _alts(style, wr, wc).items():
            alts[('w',) + k] = v
            pos[('w',) + k] = (o[0] - wys[k[1]], o[1] + wxs[k[0]])
    probs = None
    for start in range(STARTS):
        got = _solve(style, alts, pos, xs, ys, join, random.Random(seed * 7919 + start), door, snow, closed, boxes, walls)
        if 'pieces' in got:
            got.update(seed=seed, starts=start + 1)
            return got
        probs = got['problems']
    raise ValueError('No %s %d x %d%s that closes could be made from the game\'s (first problem: %s at %s).'
                     % (style['label'].lower(), rows, cols, ' with that wing' if wing else '', probs[0]['what'], probs[0]['at']))


def _alts(style, rows, cols):
    """{(ix, iy): [(content, n)]}: every content the game used for each frame place's role."""
    out = {}
    for iy in range(rows):
        for ix in range(cols):
            role = '%s|%s' % (_rank(iy, rows), _crank(ix, cols))
            a = style.get('roles_open', style['roles']).get(role)
            if not a:
                raise ValueError('The game has no %s of %d x %d frames to learn that from.'
                                 % (style['label'].lower(), rows, cols))
            out[(ix, iy)] = [(tuple(map(tuple, c)), n) for c, n in a]
    return out


def joins(style, rows=None):
    """The game's corners for L-shaped buildings of the style (buildlearn._join), those for a wing so wide if asked."""
    return [j for j in style.get('joins') or () if rows is None or j['rows'] == rows]


def can_l(style, rows, cols, wrows, wcols, ok=None):
    """Whether an L can be made: the main building and the wing each a size the style builds, a corner of the game's
    for that wing, and the main one long enough that the corner leaves it an end wall of its own (measured: a corner
    taking both ends of a main building left gaps every time)."""
    ok = ok if ok is not None else shapes(style)
    js = joins(style, wrows)
    if not js or not can(style, rows, cols, ok) or not can(style, wrows, wcols, ok):
        return False
    step = max((int(k) for k in (style['gaps'].get('cols') or {'256': 1})), key=lambda k: style['gaps']['cols'].get(str(k), 0))
    return cols >= js[0]['span'] // step + 2


def _solve(style, alts, pos, xs, ys, join, rnd, door, snow, closed, boxes, walls=None):
    choice = {n: _pick(rnd, alts[n]) for n in sorted(alts)}
    vseed = rnd.randrange(1 << 30)
    probs = None
    for t in range(REPAIRS + 1):
        got = _make(style, choice, xs, ys, join, vseed, door, snow, boxes, walls)
        probs = check(got['pieces'], boxes, rects=got.get('rects')) if boxes else []
        if not closed:
            probs = [p for p in probs if p['what'] != 'gap']
        if not probs:
            got.update(repairs=t)
            return got
        # (the frame places nearest a problem, one of them chosen again)
        p = probs[rnd.randrange(len(probs))]['at']
        near = [n for n in alts if len(alts[n]) > 1 and math.hypot(pos[n][0] - p[0], pos[n][1] - p[1]) <= REACH]
        if not near:
            near = [n for n in alts if len(alts[n]) > 1]
        if not near:
            break
        n = rnd.choice(near)
        choice[n] = _pick(rnd, alts[n])
    return {'problems': probs}


def _make(style, choice, xs, ys, join, vseed, door, snow, boxes, walls=None):
    """The building's pieces: the main one's and, for an L, the wing's turned into place, the strip between them
    cleared and the game's corner laid there."""
    main = {n[1:]: c for n, c in choice.items() if n[0] == 'm'}
    got = _assemble(style, main, xs, ys, vseed, None, False)
    if not join:
        pieces = got['pieces']
    else:
        wchoice = {n[1:]: c for n, c in choice.items() if n[0] == 'w'}
        wp = _assemble(style, wchoice, join['wxs'], join['wys'], vseed + 1, None, False)['pieces']
        ox, oy = join['o']
        for pc in wp:                        # (the wing's frame turned 90 degrees: its columns run away from the main one)
            x, y = pc['p'][0], pc['p'][1]
            pc['p'] = [ox - y, oy + x, pc['p'][2], 0.0, 0.0, round((pc['p'][5] - math.pi / 2) % (2 * math.pi), 4)]
            pc['wing'] = True
        span = join['span']
        strip = (ox - span - 120.0, ys[-1] - 8.0, ox + 120.0, oy - 60.0)

        def in_strip(pc):
            b = boxes.get(pc['base'])
            if not b:
                return False
            cs = _corners(b, pc['p'])
            cx, cy = sum(q[0] for q in cs) / 4, sum(q[1] for q in cs) / 4
            return strip[0] <= cx <= strip[2] and strip[1] <= cy <= strip[3]
        pieces = [pc for pc in got['pieces'] + wp if not in_strip(pc)]
        for key, cls, dx, dy, dz, turn in join['pieces']:
            pieces.append({'cls': cls, 'base': key, 's': 1.0, 'join': True,
                           'p': [ox + dx, oy + dy, dz, 0.0, 0.0, round(math.radians(-turn) % (2 * math.pi), 4)]})
        got = dict(got, rects=[footprint([pc for pc in pieces if not pc.get('wing') and not pc.get('join')], boxes),
                               footprint([pc for pc in pieces if pc.get('wing') or pc.get('join')], boxes)],
                   wing={'rows': len(join['wys']), 'cols': len(join['wxs']), 'o': list(join['o']), 'example': join['example']})
    if door and not any(v == 'door' for v in (walls or {}).values()):     # (a doorway placed by hand replaces it)
        _put_door(style, pieces, door, xs, ys)
    got['panels'] = panels(style, pieces, boxes, xs, ys, join)
    if walls:
        _set_walls(style, got['panels'], walls, vseed)
    for pn in got['panels']:
        pn['kind'] = (style.get('kinds') or {}).get(pn['pc']['base'], 'plain')
    if snow:
        for pc in pieces:
            pc['base'] = style['snow'].get(pc['base'], pc['base'])
    got['pieces'] = pieces
    return got


def _panel_group(style):
    return next((g for c, g in (style.get('panels') or {}).items() if c in (style.get('doors') or ())), None)


def panels(style, pieces, boxes, xs, ys, join=None):
    """The building's wall panels (the pieces of the door's panel group: plain, window or door, one size), each with
    the grid cell it stands on and its side, as the page's grid draws the building: {'id': 'c,r,side', 'c', 'r' (from
    the main part's first column and row; rows past the main part are the wing's, one a frame along it), 'side' (s n w
    e), 'pc'}. The same building of another seed has the same ids, so a choice made on one stays on the next."""
    grp = _panel_group(style)
    out = []
    if not grp:
        return out
    for pc in pieces:
        b = boxes.get(pc['base'])
        if pc['cls'] != grp or not b:
            continue
        cs = _corners(b, pc['p'])
        cx, cy = sum(q[0] for q in cs) / 4, sum(q[1] for q in cs) / 4
        wx = max(q[0] for q in cs) - min(q[0] for q in cs)
        wy = max(q[1] for q in cs) - min(q[1] for q in cs)
        if join and cy > ys[-1] + 140:
            # (the wing's: its columns are the main part's it stands over, its rows a frame along it each)
            ox, oy = join['o']
            ks = [i for i in range(len(xs)) if ox - join['span'] - 8 <= xs[i] <= ox + 8]
            mid = ox - join['span'] / 2
            c = ks[0] if cx <= mid else ks[-1]
            r = len(ys) + max(0, round((cy - oy) / 256.0))
            if wx >= wy:
                side = 's' if cy < oy + (r - len(ys)) * 256 else 'n'
            else:
                side = 'w' if cx < mid or (len(ks) > 1 and cx < xs[c]) else 'e'
        else:
            c = min(range(len(xs)), key=lambda i: abs(xs[i] - cx))
            r = min(range(len(ys)), key=lambda i: abs(ys[i] - cy))
            if wx >= wy:                # (runs along x: a front or back panel)
                side = 's' if cy < ys[r] else 'n'
            else:
                side = 'w' if cx < xs[c] else 'e'
        out.append({'id': '%d,%d,%s' % (c, r, side), 'c': c, 'r': r, 'side': side, 'pc': pc})
    # (two panels on one cell side, a wide gable: numbered along it)
    seen = {}
    for pn in sorted(out, key=lambda p: (p['id'], p['pc']['p'][0] + p['pc']['p'][1])):
        n = seen.get(pn['id'], 0)
        seen[pn['id']] = n + 1
        if n:
            pn['id'] += '#%d' % n
    return out


def _set_walls(style, pns, walls, vseed):
    """Each panel asked for to the kind asked: one of the game's pieces of that kind in the panel group, by the game's
    shares, chosen by its place so it stays when the rest changes."""
    grp = _panel_group(style)
    kinds = style.get('kinds') or {}
    vs = style['variants'].get(grp, {})
    for pn in pns:
        want = walls.get(pn['id'])
        if want not in ('plain', 'window', 'door') or kinds.get(pn['pc']['base']) == want:
            continue
        cand = [(k, n or 1) for k, n in vs.items() if kinds.get(k) == want]
        if not cand:
            continue
        pc = pn['pc']
        r = random.Random('%d|wall|%d|%d' % (vseed, round(pc['p'][0]), round(pc['p'][1])))
        pc['base'] = _pick(r, cand)
        pc['door'] = want == 'door'


def _assemble(style, choice, xs, ys, vseed, door, snow):
    """The pieces of the chosen contents: the same piece brought by two neighbours once; variants by the game's
    shares (a door only where asked), each piece's own pick seeded by its place so a repair elsewhere keeps it."""
    pieces = []
    seen = set()
    for (ix, iy), content in sorted(choice.items()):
        for g, dx, dy, dz, turn in content:
            p = [xs[ix] + dx, ys[iy] + dy, dz, 0.0, 0.0, round(math.radians(-turn) % (2 * math.pi), 4)]
            k = (g, round(p[0] / 8), round(p[1] / 8), round(p[2] / 8), round(turn) % 360)
            if k in seen:
                continue
            seen.add(k)
            pieces.append({'cls': g, 'p': p, 's': 1.0, 'node': (ix, iy)})
    doors = set(style.get('door_keys') or ())
    for pc in pieces:
        vs = [(k, n) for k, n in style['variants'].get(pc['cls'], {}).items() if k not in doors]
        r = random.Random('%d|%s|%d|%d|%d' % (vseed, pc['cls'], round(pc['p'][0]), round(pc['p'][1]), round(pc['p'][5] * 100)))
        pc['base'] = _pick(r, vs) if vs else None
    if door:
        _put_door(style, pieces, door, xs, ys)
    if snow:
        for pc in pieces:
            pc['base'] = style['snow'].get(pc['base'], pc['base'])
    return {'pieces': [pc for pc in pieces if pc['base']], 'rows': len(ys), 'cols': len(xs), 'xs': xs, 'ys': ys}


def _put_door(style, pieces, side, xs, ys):
    """The panel nearest the middle of the asked side becomes a door (the game's commonest door)."""
    keys = style.get('door_keys') or []
    if not keys:
        return
    grp = next((g for c, g in (style.get('panels') or {}).items() if c in (style.get('doors') or ())), None)
    cx, cy = (xs[0] + xs[-1]) / 2, (ys[0] + ys[-1]) / 2
    want = {'front': (0, -1), 'back': (0, 1), 'left': (-1, 0), 'right': (1, 0)}.get(side, (0, -1))
    cands = [pc for pc in pieces if pc['cls'] == grp]
    if not cands:
        return

    boxes = style.get('boxes') or {}

    def score(pc):
        # (by where the panel's mesh stands, not its origin: a shack wall's origin is 128 off its mesh)
        b = boxes.get(pc['base'])
        mx, my = pc['p'][0], pc['p'][1]
        if b:
            cs = _corners(b, pc['p'])
            mx, my = sum(q[0] for q in cs) / 4, sum(q[1] for q in cs) / 4
        dx, dy = mx - cx, my - cy
        along = dx * want[0] + dy * want[1]
        across = abs(dx * want[1]) + abs(dy * want[0])
        return (-round(along / 64), across)
    best = min(cands, key=score)
    best['base'] = keys[0]
    best['door'] = True


# ---------- checks ----------

def footprint(pieces, boxes):
    """The building's outline in plan: the box round its frames' and roofs' plan boxes."""
    pts = []
    for pc in pieces:
        b = boxes.get(pc['base'])
        if not b or not any(w in pc['cls'].lower() for w in ('frame', 'roof')):
            continue
        pts += _corners(b, pc['p'])
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _corners(b, p):
    rz = p[5]
    c, s = math.cos(rz), math.sin(rz)
    out = []
    for lx in (b[0], b[3]):
        for ly in (b[1], b[4]):
            out.append((p[0] + lx * c + ly * s, p[1] - lx * s + ly * c))
    return out


def _covers(b, p, x, y, z, pad):
    rz = p[5]
    c, s = math.cos(rz), math.sin(rz)
    dx, dy = x - p[0], y - p[1]
    lx, ly = dx * c - dy * s, dx * s + dy * c
    return (b[0] - pad <= lx <= b[3] + pad and b[1] - pad <= ly <= b[4] + pad and
            b[2] - pad <= z - p[2] <= b[5] + pad)


def check(pieces, boxes, step=32.0, height=100.0, inset=24.0, pad=12.0, rects=None):
    """Problems with a building: a gap in its walls at standing height round its outline (a point on the outline,
    inset a little, that no wall or frame covers), or a stretch with no roof over it. [] when closed.
    rects: the outline as plan boxes that touch (an L: the main building's and the wing's); points of one box's edge
    that lie inside another are inside the building, not on its outline."""
    rs = [(a + inset, b + inset, c - inset, d - inset) for a, b, c, d in (rects or [footprint(pieces, boxes)])]
    # (walls only: a frame's box covers its whole square (posts and beams), so it would hide any gap)
    walls = [pc for pc in pieces if boxes.get(pc['base']) and not any(w in pc['cls'].lower() for w in ('roof', 'frame'))]
    roofs = [pc for pc in pieces if boxes.get(pc['base']) and any(w in pc['cls'].lower() for w in ('roof', 'frame'))]
    z = min(pc['p'][2] for pc in pieces) + height
    problems = []
    for r in rs:
        x0, y0, x1, y1 = r
        edges = (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))
        for (ax, ay), (bx, by) in edges:
            n = max(1, int(math.hypot(bx - ax, by - ay) // step))
            for k in range(n + 1):
                x, y = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
                if any(o is not r and o[0] - 1 < x < o[2] + 1 and o[1] - 1 < y < o[3] + 1 for o in rs):
                    continue
                if not any(_covers(boxes[pc['base']], pc['p'], x, y, z, pad) for pc in walls):
                    problems.append({'what': 'gap', 'at': [round(x), round(y), round(z)]})
    # (roof: the middle of every frame place covered from above by a roof or frame top)
    top = max(pc['p'][2] + boxes[pc['base']][5] for pc in roofs) if roofs else 0
    for x0, y0, x1, y1 in rs:
        for gx in range(int(x0) + 64, int(x1), 128):
            for gy in range(int(y0) + 64, int(y1), 128):
                if not any(_covers(boxes[pc['base']], pc['p'], gx, gy, boxes[pc['base']][5] + pc['p'][2] - 4, pad)
                           for pc in roofs if pc['p'][2] + boxes[pc['base']][5] > top - 200):
                    problems.append({'what': 'open roof', 'at': [gx, gy]})
    return problems
