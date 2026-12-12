"""World properties > Max height data (WRLD MHDT): how high the ground and what stands on it reach, four numbers a cell.
Dragons fly by it; a world without it has them fly through its mountains. The Creation Kit's World Spaces window makes
it at a button ("Generate Max Height Data"); so does this.

Read out of the game (12 Dec 2026; Black Marsh, a world made here, had none, its owner: "dragons fly through mountains
and terrain"): every world of the game's with flying dragons has it (Tamriel, Solstheim, Sovngarde, Skuldafn, Apocrypha,
the Soul Cairn, the Boneyard, the Forgotten Vale). Its shape:
  - 4 int16: the south-west cell x, y and the north-east cell x, y (NAM0 and NAM9 over 4096, both counted in);
  - then 4 bytes a cell, the cells column by column (x the outer loop, y the inner, from the south-west), the cell's
    quarters south-west, south-east, north-west, north-east;
  - a byte = ceil(height / 256 + 64.5): 256 units a step, sea at -14000 is 10, 48,768 the highest it can say (255).
Height = the highest of the quarter's ground, its water and the solid things over it (what has Havok collision, trees'
trunks too, leaves and mist not). Tamriel's own land gives the right correlation, 0.974, only that way round; on 1,760
quarters of mountain and forest 42% come within a step of the game's bytes from land and water alone, 97.3% with the
collision of what's placed (99.3% within two)."""
import base64
import math
import struct
import threading
import time

import havok
import jobs
import land
import outside
import worldprops

CELL = 4096.0
HALF = 2048.0
SMALL = 100.0                  # (things less across than this can't move a 256 step that matters)
KINDS = ('STAT', 'MSTT', 'TREE', 'ACTI', 'FURN', 'CONT', 'DOOR', 'FLOR')
_JOB = threading.Lock()


def bind(srv):
    global S
    S = srv


# ---------- the field ----------

def code(h):
    return max(0, min(255, int(math.ceil(h / 256.0 + 64.5))))


def height(b):
    """The highest a quarter's byte says there is."""
    return (b - 64.5) * 256.0


def pack(box, tops):
    """(x0, y0, x1, y1) and {(quarter x, quarter y): height} in world quarters (2048 units) -> MHDT's bytes."""
    x0, y0, x1, y1 = box
    out = bytearray(struct.pack('<4h', x0, y0, x1, y1))
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            for q in range(4):
                out.append(code(tops[x * 2 + (q & 1), y * 2 + (q >> 1)]))
    return bytes(out)


def unpack(b):
    """MHDT's bytes -> ((x0, y0, x1, y1), {(quarter x, quarter y): byte})."""
    x0, y0, x1, y1 = box = struct.unpack_from('<4h', b)
    got, p = {}, 8
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            for q in range(4):
                got[x * 2 + (q & 1), y * 2 + (q >> 1)] = b[p]
                p += 1
    return box, got


# ---------- what stands there ----------

def _shape_tris(np, s):
    """A collision shape as triangles (n, 3, 3) in the model's space; a round or box shape by its box."""
    R, t = np.array(s['R'], float), np.array(s['t'], float)
    if 'mesh' in s:
        v = np.array(s['mesh']['v'], float).reshape(-1, 3)
        i = np.array(s['mesh']['t'], int).reshape(-1, 3)
        return (v @ R.T + t)[i] if len(i) else None
    if 'hull' in s:
        v = np.array(s['hull'], float).reshape(-1, 3)
        lo, hi = None, None
    elif 'box' in s:
        lo, hi = [-c for c in s['box']], list(s['box'])
    elif 'sphere' in s:
        lo, hi = [-s['sphere']] * 3, [s['sphere']] * 3
    elif 'capsule' in s:
        a, b, r = s['capsule']
        lo, hi = [min(p, q) - r for p, q in zip(a, b)], [max(p, q) + r for p, q in zip(a, b)]
    else:
        return None
    if lo is not None:
        v = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
    v = v @ R.T + t
    # (its corners joined one to the next: points along them are all that's wanted of it)
    return np.stack([v, np.roll(v, 1, 0), np.roll(v, 2, 0)], 1) if len(v) else None


def _points(np, tris, step):
    """Points over triangles no further than step apart, thinned to the highest in each small cube."""
    out = [tris.reshape(-1, 3)]
    work = tris
    for _ in range(12):
        e = np.stack([work[:, 1] - work[:, 0], work[:, 2] - work[:, 1], work[:, 0] - work[:, 2]], 1)
        n = (e ** 2).sum(2)
        long_ = n.max(1) > step * step
        if not long_.any():
            break
        work, n = work[long_], n[long_]
        k = n.argmax(1)
        r = np.arange(len(work))
        a, b, c = work[r, k], work[r, (k + 1) % 3], work[r, (k + 2) % 3]
        m = (a + b) / 2
        out.append(m)
        work = np.concatenate([np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
    v = np.concatenate(out)
    if len(v) > 600:
        s = max(float((v.max(0) - v.min(0)).max()) / 32, 1e-3)
        o = np.argsort(-v[:, 2])
        k = np.floor((v[o] - v.min(0)) / s).astype(np.int64)
        _u, i = np.unique(k[:, 0] * 10000 + k[:, 1] * 100 + k[:, 2], return_index=True)
        v = v[o][i]
    return v


def model_points(np, data, step):
    """A model's points for the height it reaches, or None when nothing in it is solid."""
    tris = [_shape_tris(np, s) for b in havok.collision(data)['bodies'] if b['solid'] for s in b['shapes']]
    tris = [t for t in tris if t is not None and len(t)]
    if not tris:
        return None
    return _points(np, np.concatenate(tris), step)


def _turns(np, r):
    """(n, 3, 3) matrices for (n, 3) reference rotations, as the Render Window turns things (navserve._rot)."""
    cx, cy, cz = np.cos(r).T
    sx, sy, sz = np.sin(r).T
    o, i = np.zeros(len(r)), np.ones(len(r))
    X = np.array([[i, o, o], [o, cx, sx], [o, -sx, cx]]).transpose(2, 0, 1)
    Y = np.array([[cy, o, -sy], [o, i, o], [sy, o, cy]]).transpose(2, 0, 1)
    Z = np.array([[cz, sz, o], [-sz, cz, o], [o, o, i]]).transpose(2, 0, 1)
    return X @ Y @ Z


def raise_by(np, grid, box, pts, at, scale):
    """grid (quarters across, quarters up) raised to the tops of a model (its points) placed at (n, 6) with scales."""
    W, H = grid.shape
    many = max(1, 2000000 // len(pts))
    for k in range(0, len(at), many):
        a, s = at[k:k + many], scale[k:k + many]
        w = np.einsum('nij,pj->npi', _turns(np, a[:, 3:]), pts) * s[:, None, None] + a[:, None, :3]
        w = w.reshape(-1, 3)
        qx = np.floor(w[:, 0] / HALF).astype(np.int64) - box[0] * 2
        qy = np.floor(w[:, 1] / HALF).astype(np.int64) - box[1] * 2
        ok = (qx >= 0) & (qx < W) & (qy >= 0) & (qy < H)
        np.maximum.at(grid.reshape(-1), (qx * H + qy)[ok], w[:, 2][ok])


def ground_tops(np, box, heights, water, default):
    """Each quarter's highest ground, or its water where that is higher."""
    x0, y0, x1, y1 = box
    grid = np.full(((x1 - x0 + 1) * 2, (y1 - y0 + 1) * 2), float(default))
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            h, w = heights(x, y), water(x, y)
            g = np.array(h, float).reshape(33, 33) if h else None
            for q in range(4):
                r, c = (q >> 1) * 16, (q & 1) * 16
                z = g[r:r + 17, c:c + 17].max() if g is not None else default
                grid[(x - x0) * 2 + (q & 1), (y - y0) * 2 + (q >> 1)] = z if w is None else max(z, w)
    return grid


# ---------- the server's side ----------

def _box(cur, cells):
    if cur.get('min_x') is not None and cur.get('max_x') is not None and cur['max_x'] > cur['min_x']:
        return tuple(int(math.floor(cur[k] / CELL)) for k in ('min_x', 'min_y', 'max_x', 'max_y'))
    xs, ys = [x for x, _y in cells], [y for _x, y in cells]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def take(srv, key):
    """What making it needs, copied under the server's lock."""
    import lodserve
    import relief
    import worldmapserve
    gd, ed = srv.GD, srv.ED
    if not worldmapserve.is_own(srv, key):
        raise ValueError('Max height data is made for a worldspace of your plugin\'s own: the game\'s worlds have theirs.')
    cur = worldprops.current(gd, ed, key)
    own = key.startswith('+C')
    if own:
        pl = ed.places[key]
        cells = relief.cells(pl)
        edited = {c: list(e['h']) for c in cells for e in [ed.land.get('#%s|%d,%d' % (key, c[0], c[1]))] if e and e.get('h')}
        pl = {k: pl.get(k) for k in ('relief', 'size', 'height', 'water', 'ltex')}
        inside = set(cells)
        heights = lambda x, y: edited.get((x, y)) or (relief.base_heights(pl, x, y) if (x, y) in inside else None)
        water = lambda x, y: pl['water']            # (past its edge too: the world's own level, as once saved)
        default = float(pl['height']) - 2048.0
        world = None
    else:
        world = gd.from_key(key)
        grid = dict(gd.grid(world))
        cells = list(grid)
        edited = {c: list(e['h']) for c, k in grid.items() for e in [ed.land.get('#' + gd.key(k))] if e and e.get('h')}

        def heights(x, y):
            if (x, y) in edited:
                return edited[x, y]
            e = gd.land_at(world, x, y)
            v = gd.plugins[e[0]].fields(e[1]).get('VHGT') if e else None
            return land.heights_of(v) if v else None
        default, sea = outside.world_water(gd, world)[:2]
        water = lambda x, y: outside.water_of(gd, world, grid[x, y]) if (x, y) in grid else sea
    models, refs, skip = {}, {}, set()
    for _fid, base, p, sc in lodserve._own_refs(srv, key, world):
        if base in skip:
            continue
        if base not in models:
            m = None
            try:
                i, rec = gd.forms[base]
                if rec.tag in KINDS:
                    f = gd.plugins[i].fields(rec)
                    name = (f.get('MODL') or b'').split(b'\0')[0].decode('latin-1').strip()
                    b = struct.unpack_from('<6h', f['OBND']) if len(f.get('OBND') or b'') >= 12 else (0,) * 6
                    m = (name, max(b[3] - b[0], b[4] - b[1], b[5] - b[2])) if name else None
            except (KeyError, struct.error):
                m = None
            if m is None:
                skip.add(base)
                continue
            models[base] = m
        sc = sc or 1.0
        if models[base][1] and models[base][1] * sc < SMALL:
            continue
        refs.setdefault(base, []).append(tuple(p[:6]) + (sc,))
    return {'box': _box(cur, cells), 'heights': heights, 'water': water, 'default': default, 'models': models, 'refs': refs}


def make(got, read_model, progress=None):
    """(MHDT's bytes, what it counted)."""
    import numpy as np
    box = got['box']
    grid = ground_tops(np, box, got['heights'], got['water'], got['default'])
    ground = grid.copy()
    made, missing, things = {}, [], 0
    todo = sorted(got['refs'], key=lambda b: -len(got['refs'][b]))
    for n, base in enumerate(todo):
        name, _size = got['models'][base]
        if progress and n % 10 == 0:
            progress(n, len(todo), 'things placed')
        a = np.array(got['refs'][base], float)
        try:
            pts = model_points(np, read_model('meshes\\' + name if not name.lower().startswith('meshes\\') else name),
                               HALF / 3 / float(a[:, 6].max()))
        except (OSError, KeyError, ValueError, struct.error, IndexError):
            missing.append(name)
            continue
        if pts is None:
            continue
        raise_by(np, grid, box, pts, a[:, :6], a[:, 6])
        made[name] = len(a)
        things += len(a)
    b = pack(box, {(x + box[0] * 2, y + box[1] * 2): float(grid[x, y])
                   for x in range(grid.shape[0]) for y in range(grid.shape[1])})
    top = height(255)
    return b, {'cells': list(box), 'things': things, 'models': len(made), 'missing': sorted(missing),
               'raised': int((grid > ground + 256).sum()), 'quarters': int(grid.size), 'highest': round(float(grid.max())),
               'over_the_top': int((grid > top).sum())}


def generate(body):
    """POST /api/world/flyheight {id, check?}: the world's max height data made from its ground, water and everything
    solid in it as they stand now (unsaved too), one Undo; check only says what it would be. A minute or two for a big
    world, worked out outside the server's lock."""
    key = body.get('id') or body.get('world') or ''
    if not _JOB.acquire(blocking=False):
        raise ValueError('Max height data is already being made.')
    t = time.time()
    try:
        with S._lock:
            got = take(S, key)
            gd = S.GD
        jobs.start('flyheight', 'Max height data')
        b, info = make(got, lambda p: S.model_bytes(p, gd), lambda d, n, w: jobs.step('flyheight', d, n, w))
        info['seconds'] = round(time.time() - t, 1)
        if body.get('check'):
            return info
        with S._lock:
            worldprops.set_props(S.GD, S.ED, {'id': key, 'label': 'Max height data',
                                              'props': {'max_heights': base64.b64encode(b).decode('ascii')}}, S._edid_ok)
            return dict(info, edits=S.ED.summary(), world=S.world_props(key))
    finally:
        jobs.end('flyheight')
        _JOB.release()


POST = {'/api/world/flyheight': generate}
