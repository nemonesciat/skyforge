"""World › Dress the whole world…: a height map world of one's own given its trees, plants and rocks, every cell, as the
game's regions have theirs (worlddress.py does the work and keeps the things in a file of their own).

POST /api/world/dress {world, bands: [{region, from, to, fade, density, wade, palette: {base key or editor ID: weight},
    palette_mode: replace | add}], keep_out: [[x0, y0, x1, y1]...] (game units: where towns will go), seed, preview,
    sample}: preview works out `sample` (12) pieces of 4 x 4 cells spread over the land and says what the whole world
    would get (by band and kind, how long, how big), making nothing; otherwise the job starts (GET says how far it
    is) and ends as one Undo.
GET /api/world/dress?world=  the job: {state: none | running | done | error, done, total, what, result}."""
import math
import re
import threading
import time

import relief
import worlddress

S = None
_JOB = {'state': 'none'}
_JOB_LOCK = threading.Lock()
REFR_BYTES = 73                 # (a saved REFR: 24-byte header, NAME 10, DATA 30, XSCL 10 when not 1: 72.6 measured)
DRESS_TYPES = ('TREE', 'STAT', 'FLOR', 'MSTT', 'SCOL', 'ACTI', 'LIGH', 'MISC')


def bind(server):
    global S
    S = server


def _world(key):
    pl = S.ED.places.get(key or '')
    if not pl or pl.get('kind') != 'world':
        raise ValueError('Give world: a worldspace of the plugin\'s own (its +C key; find_places).')
    if not pl.get('relief'):
        raise ValueError('Dressing a whole world is for worlds made from a height map (World › New worldspace from a '
                         'height map): a small world is dressed with Ground › Scatter, a few cells at a time.')
    return pl


def _base(want):
    """A palette's thing: a record key or an editor ID -> its key, if it's something that stands in the world."""
    GD = S.GD
    want = str(want).strip()
    if want.startswith('+R'):
        rec = S.ED.records.get('%' + want)
        if rec is None:
            raise ValueError('%s is gone (undone or deleted).' % want)
        return want
    if ':' in want:
        f = GD.from_key(want)
        if f not in GD.forms:
            raise ValueError('There is no record %s in the load order.' % want)
        return want
    low = want.lower()
    for k, rec in S.ED.records.items():
        if k.startswith('%+R') and str(rec.get('EDID', '')).lower() == low:
            return k[1:]
    f = next((f for f, (_i, r) in GD.forms.items() if r.tag in DRESS_TYPES and (GD.edid(f) or '').lower() == low), None)
    if f is None:
        raise ValueError('There is no tree, plant, rock or other standing thing with the editor ID %s.' % want)
    return GD.key(f)


def members(name):
    """A palette's name -> the base keys it stands for: one record, or a family given as a range of editor IDs
    (BMD_SwampCypress01-12: BMD_SwampCypress01 to BMD_SwampCypress12, numbered as the first is)."""
    m = re.match(r'^(.*?)(\d+)-(\d+)$', str(name).strip())
    if m and ':' not in name and not str(name).startswith('+R'):
        stem, a, z = m.group(1), m.group(2), int(m.group(3))
        if int(a) > z or z - int(a) > 200:
            raise ValueError('%s: a family is a range like BMD_SwampCypress01-12.' % name)
        return [_base('%s%0*d' % (stem, len(a), n)) for n in range(int(a), z + 1)]
    return [_base(name)]


def _things_of(shapes):
    import landlearn

    def of(key):
        GD = S.GD
        f = S._base_fid(key)
        btype, edid, _name, model = GD.describe(f)
        if btype not in DRESS_TYPES:
            raise ValueError('%s is a %s: only things that stand in the world (trees, plants, rocks, statics) dress it.'
                             % (key, btype))
        m = landlearn._norm(model)
        if not m:
            return None
        if key.startswith('+R'):
            edid = S.ED.records['%' + key].get('EDID', edid)
        return {'key': key, 'model': m, 'type': btype, 'edid': edid, 'family': landlearn.family(btype, m),
                'shape': landlearn.model_shape(GD, m, shapes)}
    return of


def _bands(body):
    """The bands as worlddress.dress takes them: each region learnt, its palette laid in."""
    import landserve
    import reliefserve
    got = landserve.learnt()
    bands = body.get('bands') or []
    if not bands:
        raise ValueError('Give bands: [{region, from, to, fade, density, wade, palette}] (heights over the sea; e.g. '
                         '[{"region": "Marsh", "to": 600}, {"region": "Reach", "from": 600}]).')
    shapes = {}
    out = []
    for b in bands:
        reg = reliefserve._region(b['region'])
        pal, comps, hangs, spans, floats = {}, {}, {}, [], []
        of = _things_of(shapes)
        mode = b.get('palette_mode') or 'replace'

        def shape(k):
            t = of(k)
            if not t or not (t.get('shape') or {}).get('foot'):
                raise ValueError('%s has no model Skyforge can read.' % k)
            return t['shape']

        def targets(v):
            return [m for x in (v if isinstance(v, list) else [v]) for m in members(x)]

        def choices(k):
            return [(m, shape(m)) for m in members(k)]
        entries = b.get('palette') or {}
        for k, w in entries.items():
            worlddress.palette_entry(w)                 # (said before anything is read: a weight, or {weight, scale, family})
        wall = sum(worlddress.palette_entry(w)[0] for w in entries.values()
                   if not (isinstance(w, dict) and (w.get('with') or w.get('hang') or w.get('span')))) or 1.0
        everything = sum(t['per_cell'] for t in (reg.get('things') or {}).values()) or 1.0
        for k, w in entries.items():
            wt, sc, _f = worlddress.palette_entry(w)
            kind = worlddress.placing(w)
            if kind == 'with':
                # (placed with another, one each, not by share: a giant tree's roots at its foot)
                cs = choices(k)
                for target in targets(w['with']):
                    comps.setdefault(target, []).append((cs, sc))
            elif kind == 'hang':
                # (hung in another's crown, a few each: Spanish moss under the branches)
                cs = choices(k)
                for target in targets(w['hang']):
                    hangs.setdefault(target, []).append((cs, sc, worlddress.count_range(w.get('count'))))
            elif kind == 'span':
                # (strung from a tree to the next: lianas)
                spans.append((choices(k), sc, set(targets(w['span'])), float(w.get('chance', 0.3))))
            elif kind == 'water':
                # (on the water's face: lily pads; a share of the region's things a cell (palette_mode all), else so
                # many a cell of water)
                rate = everything * wt / wall if mode == 'all' else wt
                ms = members(k)
                for m in ms:
                    floats.append((m, shape(m), sc, rate / len(ms), worlddress.depth_range(w.get('depth'))))
            else:
                # (a family, BMD_SwampCypress01-12: one choice, its share split evenly among its members)
                ms = members(k)
                for m in ms:
                    pal[m] = wt / len(ms) if not isinstance(w, dict) else                         dict({x: v for x, v in w.items() if x != 'share'}, weight=wt / len(ms))
        region, models = worlddress.with_palette(reg, got['models'], pal, mode, of, wall=wall)
        GD = S.GD
        out.append({'name': b.get('name') or reg.get('name') or b['region'], 'region': region, 'models': models,
                    'from': float(b.get('from', -1e9)), 'to': float(b.get('to', 1e9)), 'fade': float(b.get('fade', 500)),
                    'density': float(b.get('density', 1.0)), 'wade': float(b.get('wade') or 0), 'companions': comps,
                    'hangs': hangs, 'spans': spans, 'floats': floats,
                    'have': lambda k: k.startswith('+R') or GD.from_key(k) in GD.forms})
    return out


def _snapshot(world, pl):
    """What the edits have in the world (under the lock): ground brushed by hand, things placed (to keep clear of)."""
    import landlearn
    import landserve
    land = {}
    pre = '#' + world + '|'
    for k, v in S.ED.land.items():
        if k.startswith(pre):
            x, y = (int(a) for a in k[len(pre):].split(','))
            land[(x, y)] = v
    things = {}
    for k, e in S.ED.new.items():
        c = str(e.get('cell') or '')
        if not c.startswith(world + '|') or not e.get('p'):
            continue
        try:
            btype, _edid, _n, model = S.GD.describe(S._base_fid(e['base']))
        except (KeyError, ValueError, TypeError):
            continue
        m = landlearn._norm(model)
        x, y = int(math.floor(e['p'][0] / 4096.0)), int(math.floor(e['p'][1] / 4096.0))
        things.setdefault((x, y), []).append({
            'key': k, 'p': list(e['p']), 's': e.get('s') or 1.0, 'state': None, 'actor': btype in ('NPC_', 'LVLN'),
            'grows': landlearn.grows(btype, m), 'model': m, 'road': m.startswith('landscape\\roads\\'), 'base': e['base'],
            'fx': m.startswith('effects\\') or S.GD.edid(S._base_fid(e['base'])) in ('MapMarker',)})
    road_keys = landserve._road_keys()
    road_tex = None
    t = relief.textures(pl['relief'])
    if t:
        keys, data, w, n = t
        ridx = [i for i, k in enumerate(keys) if k in road_keys]
        if ridx:
            road_tex = (keys, data, w, n, ridx)
    return {'land': land, 'things': things, 'road_keys': road_keys}, road_tex


def _feet(snap):
    import landserve
    landserve.footprints({'cells': {xy: {'things': ts} for xy, ts in snap['things'].items()}})


def _report(got, scale, r, bands):
    c = got['counts']
    k = scale
    GD = S.GD

    def name(key):
        try:
            return (S.ED.records['%' + key].get('EDID') if key.startswith('+R') else GD.edid(GD.from_key(key))) or key
        except (KeyError, ValueError):
            return key
    things = round(c['things'] * k)
    top = sorted(c['bases'].items(), key=lambda kv: -kv[1])[:15]
    return {'things': things, 'per_land_cell': None,
            'bands': [{'name': b['name'], 'things': round(x['things'] * k),
                       'families': {f: round(v * k) for f, v in x['families'].items()}} for b, x in zip(bands, c['bands'])],
            'kinds': [{'key': kk, 'edid': name(kk), 'things': round(v * k)} for kk, v in top],
            'file_mb': round((things * worlddress.REC.size) / 1048576.0, 3),
            'plugin_mb': round(things * REFR_BYTES / 1048576.0, 3)}


def dress_world(body):
    """Dress a whole height map world of one's own: trees, plants and rocks over every cell, as learnt regions of the
    game have theirs, by bands of height over the sea. Body {world, bands: [{region: 'Marsh', from, to, fade (500),
    density (1 = the game's), wade (how deep in water it may stand, 0), palette: {base key or editor ID: weight, or
    {weight, scale: [lo, hi], family: tree | rock | plant}}, palette_mode: 'replace' (that family of the region's
    things gives way: weights are shares) | 'all' (all the region's things give way: weights are shares of everything
    placed) | 'add' (weights are things a cell)}], keep_out: [[x0, y0, x1, y1]] in game units, seed, preview: true (a sample of the land worked
    out, counts by band and kind for the whole world, nothing made), sample: pieces to work out for the preview (12)}.
    The things go in a file of their own (home/worlds/<id>.things), the world keeps its id: one Undo. Each is a placed
    thing like any other (select, move, delete: kept in the edits over the file). Dressing again replaces the earlier
    dressing and its hand changes (Undo brings them back). Without preview the job starts; GET /api/world/dress says
    how far it is."""
    world = body.get('world')
    with S._lock:
        pl = dict(_world(world))
        bands = _bands(body)
        snap, road_tex = _snapshot(world, pl)
    r = relief.load(pl['relief'])
    keep_out = [[float(v) for v in k] for k in body.get('keep_out') or []]
    seed = int(body.get('seed') or 0)
    water = pl.get('water')
    if body.get('preview'):
        _feet(snap)
        lt = worlddress.land_tiles(r, water, max(b['wade'] for b in bands))
        n = max(1, min(len(lt), int(body.get('sample') or 12)))
        pick = [lt[int((i + 0.5) * len(lt) / n)] for i in range(n)] if lt else []
        got = worlddress.dress(r, water, bands, snap, keep_out, seed, tiles=pick, road_tex=road_tex)
        cells_in = lambda ts: sum((t[2] - t[0] + 1) * (t[3] - t[1] + 1) for t in ts)
        scale = cells_in(lt) / float(cells_in(pick) or 1)
        rep = _report(got, scale, r, bands)
        rep.update(preview=True, tiles=len(lt), sampled=len(pick), cells=cells_in(lt),
                   seconds=round(got['counts']['seconds'] * scale), sample_seconds=got['counts']['seconds'])
        rep['per_land_cell'] = round(rep['things'] / float(max(1, rep['cells'])), 1)
        return rep
    with _JOB_LOCK:
        if _JOB.get('state') == 'running':
            raise ValueError('A world is being dressed already (%s): wait for it.' % _JOB.get('what', ''))
        _JOB.clear()
        _JOB.update(state='running', world=world, done=0, total=0, what='Starting', started=time.time())
    th = threading.Thread(target=_run, args=(world, pl, bands, snap, road_tex, keep_out, seed, body), daemon=True)
    th.start()
    return dict(_JOB)


def _run(world, pl, bands, snap, road_tex, keep_out, seed, body):
    try:
        _feet(snap)
        r = relief.load(pl['relief'])

        def progress(done, total, what):
            _JOB.update(done=done, total=total, what=what)
        got = worlddress.dress(r, pl.get('water'), bands, snap, keep_out, seed, progress=progress, road_tex=road_tex)
        did = worlddress.new_id()
        made = {'bands': [{k: v for k, v in b.items() if k in ('name', 'from', 'to', 'fade', 'density', 'wade')}
                          for b in bands], 'palettes': [x.get('palette') for x in body.get('bands') or []],
                'keep_out': keep_out, 'seed': seed, 'when': time.strftime('%Y-%m-%d %H:%M'), 'world': world}
        path = worlddress.save(did, got['cells'], made)
        import os
        with S._lock:
            now = S.ED.places.get(world)
            if not now or now.get('relief') != pl.get('relief'):
                raise ValueError('The world changed while it was being dressed (undone, or made again): nothing was '
                                 'added. Dress it again.')
            n = got['counts']['things']
            label = 'Dress %s (%s things)' % (now.get('name') or now.get('edid'), format(n, ','))
            S.ED.apply(label, {world: dict(now, dress=did)})
            S.keep_recovery()
            res = _report(got, 1.0, r, bands)
            res.update(too_deep_left_out=got['counts']['too_deep'], companions_missed=got['counts']['companions_missed'])
            res.update(label=label, dress=did, file=path, file_bytes=os.path.getsize(path),
                       seconds=got['counts']['seconds'], tiles=got['counts']['tiles'], edits=S.ED.summary())
        _JOB.update(what='Checking what stands in water')
        wc = water_check({'world': world})
        res['water'] = {k: wc[k] for k in ('checked', 'in_water', 'too_deep')}
        _JOB.update(state='done', result=res, done=_JOB.get('total', 0))
    except Exception as e:          # (said in the job's state: the page and the agent read it there)
        import traceback
        _JOB.update(state='error', error=str(e) if isinstance(e, (ValueError, KeyError)) else
                    '%s: %s' % (type(e).__name__, e), trace=traceback.format_exc()[-2000:])


def job(q=None):
    """How far dressing a world has got: {state: none | running | done | error, done, total (pieces of 4 x 4 cells),
    what, result (when done: things, by band and kind, the file and its size, seconds), error}."""
    out = {k: v for k, v in _JOB.items() if k != 'trace'}
    if out.get('state') == 'running' and out.get('total'):
        took = time.time() - out.get('started', time.time())
        out['left_seconds'] = round(took / max(1, out['done']) * (out['total'] - out['done'])) if out['done'] else None
    return out


def wait(limit=3600, every=1.0):
    """The job waited for (an agent's call): its result, or the error as a ValueError."""
    t0 = time.time()
    while time.time() - t0 < limit:
        st = _JOB.get('state')
        if st == 'done':
            return dict(_JOB['result'])
        if st == 'error':
            raise ValueError(_JOB.get('error') or 'Dressing the world failed.')
        time.sleep(every)
    raise ValueError('Dressing the world is still running after %d s; GET /api/world/dress says how far.' % limit)


def water_check(q):
    """Dressed things standing in water (GET /api/world/dress/check?world=): {checked, in_water (no deeper than their
    band wades), too_deep (count), deepest: [{key, depth, allowed, at}] (the 30 deepest)}, on the ground as it is now
    (hand-brushed cells included)."""
    world = (q or {}).get('world')
    with S._lock:
        pl = dict(_world(world))
        if not pl.get('dress'):
            raise ValueError('That world isn\'t dressed (World › Dress the whole world…).')
        things = list(worlddress.every(S.ED, world, pl))
        land = {k: v['h'] for k, v in S.ED.land.items() if k.startswith('#' + world + '|') and v.get('h')}
    d = worlddress.load(pl['dress'])
    bands = (d.head.get('made') or {}).get('bands') or []
    r = relief.load(pl['relief'])
    cs = 4096.0

    def ground(x, y):
        cx, cy = int(math.floor(x / cs)), int(math.floor(y / cs))
        h = land.get('#%s|%d,%d' % (world, cx, cy))
        return worlddress.cell_ground(h, cx, cy, x, y) if h else r.at(x, y)
    of, los = _things_of({}), {}

    def lo_of(base):
        if base not in los:
            try:
                with S._lock:
                    t = of(base)
                los[base] = ((t or {}).get('shape') or {}).get('lo', 0.0)
            except Exception:
                los[base] = 0.0
        return los[base]
    got = worlddress.check(things, ground, pl.get('water'), bands, lo_of)
    deep = sorted(got['too_deep'], key=lambda t: -t[1])
    pos = {k: p for k, _b, p, _s in things}
    return {'world': world, 'checked': got['checked'], 'in_water': got['in_water'], 'too_deep': len(deep),
            'deepest': [{'key': k, 'depth': dp, 'allowed': al, 'at': [round(v) for v in pos[k][:3]]} for k, dp, al in deep[:30]]}


GET = {'/api/world/dress': job, '/api/world/dress/check': water_check}
POST = {'/api/world/dress': dress_world}
