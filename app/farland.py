"""Far land for the Render Window: a world's ground beyond the cells drawn round the camera, coarse, in one piece.

The Render Window draws the ground of the cells within LAND_R of the camera (outside.js); past them there was only
sky, so a 100 x 121 cell world's mountains vanished a few cells away (a height-map world, 6 Dec 2026). This makes the whole
world's ground once, coarse: a few heights a cell side (4, every 1,024 units; fewer for a very big world, at most
MAX_POINTS in all) with the colour of what's painted there (each landscape texture's average colour, as Generate LOD
colours its tiles), water flat where the ground lies under it. The page draws it as one mesh, one draw call, leaving
out the cells it has drawn itself.

Where the heights come from: a world of one's own not saved yet ('+C'): its height map (relief.py) or its level
ground, painted from its texture file; any other (saved own worlds, the game's): its cells' LAND, read without
keeping it. Unsaved ground edits are laid over either way. Made in a thread of its own (a game-sized world takes a few
seconds), kept for the last few worlds asked for; GET /api/farland answers {state: 'making'} until it's ready."""
import array
import base64
import json
import struct
import sys
import threading
import time

import tes4

S = None
POINTS = 4                  # (heights a cell side: every 1,024 units)
MAX_POINTS = 260000         # (fewer a side when a world is bigger than ~16,000 cells)
NONE = -32768               # (no ground there: the page leaves those squares out)
WATER_RGB = (58, 84, 98)
KEEP = 3                    # (worlds' far land kept made)
_MADE = {}                  # (world, stamp) -> answer
_JOBS = {}                  # (world, stamp) -> 'making' | {'error'}
_LOCK = threading.Lock()


def bind(srv):
    global S
    S = srv


def _edited(srv, wkey):
    """{(x, y): the cell's ground as edited} for the unsaved ground edits of this world (the edits' own objects)."""
    out = {}
    if wkey.startswith('+C'):
        pre = '#%s|' % wkey
        for k, e in srv.ED.land.items():
            if k.startswith(pre) and e:
                x, y = k[len(pre):].split(',')
                out[(int(x), int(y))] = e
    else:
        import lodserve
        world = srv.GD.from_key(wkey)
        for k, e in srv.ED.land.items():
            if k.startswith('#+C') or not e:
                continue
            w, xy = lodserve._cell_xy(srv.GD, k[1:])
            if xy is not None and (w == world or srv.GD.parent_world(w, 1) == world):
                out.setdefault(tuple(xy), e)
    return out


def snapshot(srv, wkey):
    """(stamp, read) under the server's lock: stamp tells this world's far land as it is now (an edited cell is a new
    object in the edits, so its id changes); read() copies what making it needs."""
    edited = _edited(srv, wkey)
    pl = None
    if wkey.startswith('+C'):
        pl = srv.ED.places.get(wkey)
        if not pl or pl.get('kind') != 'world':
            raise ValueError('That worldspace is gone (undone or deleted).')
        pl = {k: pl.get(k) for k in ('relief', 'size', 'height', 'water', 'ltex')}
    else:
        srv.GD.from_key(wkey)
    stamp = (id(srv.GD), json.dumps(pl, sort_keys=True), tuple(sorted((xy, id(e)) for xy, e in edited.items())))

    def read():
        return {'world': wkey, 'place': json.loads(json.dumps(pl)),
                'edited': {xy: json.loads(json.dumps({'h': e.get('h'), 'q': e.get('q'), 'c': e.get('c')}))
                           for xy, e in edited.items()}}
    return stamp, read


def ask(q):
    """GET /api/farland?world=: {state: 'ready', bounds, n, cols, rows, h, rgb} or {state: 'making' | 'error'}."""
    wkey = q.get('world') or ''
    stamp, read = snapshot(S, wkey)
    key = (wkey, stamp)
    with _LOCK:
        if key in _MADE:
            return _MADE[key]
        job = _JOBS.get(key)
        if job == 'making':
            return {'state': 'making'}
        if isinstance(job, dict):
            return job
        _JOBS[key] = 'making'
    gd, inputs = S.GD, read()

    def run():
        try:
            got = make(gd, inputs)
            got['state'] = 'ready'
            with _LOCK:
                _MADE[key] = got
                while len(_MADE) > KEEP:
                    del _MADE[next(iter(_MADE))]
                _JOBS.pop(key, None)
        except Exception as e:          # (a load or Save under it closes files: asked again, it starts anew)
            import traceback
            traceback.print_exc()
            with _LOCK:
                _JOBS[key] = {'state': 'error', 'error': '%s: %s' % (type(e).__name__, e)}
    threading.Thread(target=run, daemon=True).start()
    return {'state': 'making'}


# ---------- making it ----------

def _quarter_colour(colour, q, i):
    """The colour at point i (of 17 x 17) of a quarter: its base texture's, each painted layer laid over by its
    strength there."""
    cr, cg, cb = colour(q.get('base'), q.get('bkey'))
    for l in q.get('layers') or ():
        t = l['a'][i] if i < len(l['a']) else 0.0
        if t > 0:
            t = min(1.0, t)
            lr, lg, lb = colour(l.get('tex'), l.get('key'))
            cr, cg, cb = cr + (lr - cr) * t, cg + (lg - cg) * t, cb + (lb - cb) * t
    return cr, cg, cb


def _looks_colour(colour, d, r, c):
    """The colour at point (r, c) of a cell's 33 x 33 from its looks (land.decode's shape)."""
    q = (1 if c >= 16 else 0) + (2 if r >= 16 else 0)
    qd = (d.get('q') or [None] * 4)[q]
    if not qd:
        return None
    cr, cg, cb = _quarter_colour(colour, qd, (r - 16 * (q >> 1)) * 17 + (c - 16 * (q & 1)))
    vc = d.get('c')
    if vc:
        o = (r * 33 + c) * 6
        cr, cg, cb = (cr * int(vc[o:o + 2], 16) / 255.0, cg * int(vc[o + 2:o + 4], 16) / 255.0,
                      cb * int(vc[o + 4:o + 6], 16) / 255.0)
    return cr, cg, cb


def _sampled_heights(vhgt, wanted):
    """{r * 33 + c: height} at the wanted points of a VHGT (each row's start runs down the first column; along the row
    only as far as needed)."""
    start = struct.unpack_from('<f', vhgt)[0]
    steps = vhgt[4:4 + 33 * 33]
    rows = sorted({r for r, _c in wanted})
    last = max(c for _r, c in wanted)
    want_c = {c for _r, c in wanted}
    out, row, r0 = {}, start, 0
    for r in rows:
        for k in range(r0, r + 1):
            b = steps[k * 33]
            row += b - 256 if b > 127 else b
        r0 = r + 1
        v = row
        if 0 in want_c:
            out[r * 33] = v * 8
        base = r * 33
        for c in range(1, last + 1):
            b = steps[base + c]
            v += b - 256 if b > 127 else b
            if c in want_c:
                out[base + c] = v * 8
    return out


def _water(gd, world, cell, default):
    """A cell's water level or None (outside.water_of, the world's default read once)."""
    f = gd.fields(cell)
    data = f.get('DATA', b'\0')
    if not (data[0] if data else 0) & 0x2:
        return None
    w = f.get('XCLW')
    if w and len(w) >= 4 and struct.unpack_from('<I', w)[0] != 0x7F7FFFFF:
        level = struct.unpack_from('<f', w)[0]
        return round(level, 2) if abs(level) < 1e6 else None
    return default


def _land_cell(gd, entry, colour, wanted, tex_cache):
    """(33 x 33 heights, {(r, c): colour} at the wanted points) of a LAND record, read without decoding it all."""
    import land
    i, rec = entry
    heights, vclr, quarters, layer = None, None, [{'base': None, 'bkey': None, 'layers': []} for _ in range(4)], None
    key = lambda v: gd.key(gd.to_global(i, v)) if v else None
    for tag, d in tes4.iter_subrecords(gd.plugins[i].data(rec)):
        if tag == 'VHGT' and len(d) >= 4 + 33 * 33:
            heights = _sampled_heights(d, wanted)
        elif tag == 'VCLR' and len(d) >= 33 * 33 * 3:
            vclr = d
        elif tag == 'BTXT' and len(d) >= 5:
            tex, qd = struct.unpack_from('<IB', d)
            if qd < 4:
                quarters[qd]['base'] = land.texture_of(gd, i, tex, tex_cache)
                quarters[qd]['bkey'] = key(tex)
            layer = None
        elif tag == 'ATXT' and len(d) >= 5:
            tex, qd = struct.unpack_from('<IB', d)
            layer = None
            if qd < 4:
                layer = {'tex': land.texture_of(gd, i, tex, tex_cache), 'key': key(tex), 'a': {}}
                quarters[qd]['layers'].append(layer)
        elif tag == 'VTXT' and layer is not None:
            for pos, _pad, strength in struct.iter_unpack('<HHf', d[:len(d) // 8 * 8]):
                layer['a'][pos] = strength
    cols = {}
    for r, c in wanted:
        q = (1 if c >= 16 else 0) + (2 if r >= 16 else 0)
        qd = quarters[q]
        at = (r - 16 * (q >> 1)) * 17 + (c - 16 * (q & 1))
        cr, cg, cb = colour(qd['base'] or land.DEFAULT_TEXTURE, qd['bkey'])
        for l in qd['layers']:
            t = l['a'].get(at, 0.0)
            if t > 0 and l['tex']:
                t = min(1.0, t)
                lr, lg, lb = colour(l['tex'], l['key'])
                cr, cg, cb = cr + (lr - cr) * t, cg + (lg - cg) * t, cb + (lb - cb) * t
        if vclr:
            o = (r * 33 + c) * 3
            cr, cg, cb = cr * vclr[o] / 255.0, cg * vclr[o + 1] / 255.0, cb * vclr[o + 2] / 255.0
        cols[(r, c)] = (cr, cg, cb)
    return heights, cols


def make(gd, inputs):
    """{bounds, n, cols, rows, h: base64 int16 (height / 4, south row first, NONE where there's no ground),
    rgb: base64 bytes, seconds}."""
    import lodgen
    t0 = time.time()
    wkey, pl, edited = inputs['world'], inputs['place'], inputs['edited']
    colour = lodgen.texture_colours(gd)
    if pl is not None:
        import relief
        x0, y0, x1, y1 = relief.bounds(pl)
        world = None
    else:
        import outside
        world = gd.from_key(wkey)
        grid = gd.grid(world)
        parent = gd.parent_world(world, 1)
        xs = [x for x, _y in grid] + [x for x, _y in edited]
        ys = [y for _x, y in grid] + [y for _x, y in edited]
        if parent is not None and not xs:
            xs, ys = [x for x, _y in gd.grid(parent)], [y for _x, y in gd.grid(parent)]
        if not xs:
            raise ValueError('That worldspace has no cells.')
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    w_cells, h_cells = x1 - x0 + 1, y1 - y0 + 1
    n = POINTS
    while n > 1 and (w_cells * n + 1) * (h_cells * n + 1) > MAX_POINTS:
        n //= 2
    step = 32 // n
    cols, rows = w_cells * n + 1, h_cells * n + 1
    H = array.array('h', [NONE]) * (cols * rows)
    RGB = bytearray(cols * rows * 3)
    wanted = [(r * step, c * step) for r in range(n + 1) for c in range(n + 1)]

    def put(cx, cy, heights, col_at, water):
        i0, j0 = (cx - x0) * n, (cy - y0) * n
        for (r, c) in wanted:
            z = heights[r * 33 + c]
            rgb = col_at(r, c)
            if water is not None and z < water:
                z, rgb = water, WATER_RGB
            at = (j0 + r // step) * cols + i0 + c // step
            H[at] = max(-32767, min(32767, int(round(z / 4.0))))
            if rgb:
                RGB[at * 3:at * 3 + 3] = bytes(max(0, min(255, int(v))) for v in rgb)

    if pl is not None:
        import relief
        rid = pl.get('relief')
        r = relief.load(rid) if rid else None
        tex = relief.textures(rid) if rid else None
        flat = colour(None, pl.get('ltex')) if pl.get('ltex') else (90.0, 90.0, 90.0)
        water = pl.get('water')
        if tex:
            keys, data, tw, tn = tex
            kcol = [colour(None, k) for k in keys]
            plane = tw * tn
        for cy in range(y0, y1 + 1):
            for cx in range(x0, x1 + 1):
                e = edited.get((cx, cy))
                hts = (e.get('h') if e else None) or relief.base_heights(pl, cx, cy)
                if e and e.get('q'):
                    col_at = lambda rr, cc, e=e: _looks_colour(colour, e, rr, cc)
                elif tex:
                    pi, pj = (cx - r.x0) * 32, (cy - r.y0) * 32

                    def col_at(rr, cc, pi=pi, pj=pj):
                        at = (pj + rr) * tw + pi + cc
                        tot, cr, cg, cb = 0, 0.0, 0.0, 0.0
                        for ki, kc in enumerate(kcol):
                            v = data[ki * plane + at]
                            if v:
                                tot += v
                                cr, cg, cb = cr + kc[0] * v, cg + kc[1] * v, cb + kc[2] * v
                        return (cr / tot, cg / tot, cb / tot) if tot else flat
                else:
                    col_at = lambda rr, cc: flat
                put(cx, cy, hts, col_at, water)
    else:
        tex_cache = {}
        wdef = outside.world_water(gd, world)[1]
        for cy in range(y0, y1 + 1):
            for cx in range(x0, x1 + 1):
                e = edited.get((cx, cy))
                cell = grid.get((cx, cy))
                water = _water(gd, world, cell, wdef) if cell is not None else None
                if e and e.get('h'):
                    put(cx, cy, e['h'], lambda rr, cc, e=e: _looks_colour(colour, e, rr, cc), water)
                    continue
                entry = gd.land_at(world, cx, cy)
                if not entry:
                    continue
                hts, cmap = _land_cell(gd, entry, colour, wanted, tex_cache)
                if hts:
                    put(cx, cy, hts, lambda rr, cc, cmap=cmap: cmap.get((rr, cc)), water)
    if sys.byteorder != 'little':
        H.byteswap()
    return {'world': wkey, 'bounds': [x0, y0, x1, y1], 'n': n, 'cols': cols, 'rows': rows,
            'h': base64.b64encode(H.tobytes()).decode('ascii'), 'rgb': base64.b64encode(bytes(RGB)).decode('ascii'),
            'seconds': round(time.time() - t0, 2)}


GET = {'/api/farland': ask}
