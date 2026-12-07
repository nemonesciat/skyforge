"""A worldspace of one's own from a height map, and the checklist a new world needs before it's handed over.

POST /api/world/heightmap {file, px_per_cell, crop?, turn?, sea?, vscale?, sea_z?, name, edid?, like?, ltex?, preview?,
    curve?, detail?, seed?, paint?, swap?}: paint [{region, from, to, fade, drop: [words], swap: {edid: edid}}] paints the ground as those
    regions of the game do, by bands of height over the sea; swap {editor ID: editor ID} replaces a texture.
    preview: only says how big it would be (cells, heights), nothing made. Otherwise the relief file is made (relief.make,
    outside the lock: a ~100 x 120 cell world takes seconds with numpy, much longer without) and the world added as one
    Undo, its ground drawn from the file.
GET /api/world/checklist?world=  what a new world still lacks, each with the tool or menu entry that makes it (FOLab's
    Waikiki: a blank map, barren far hills, water over beaches and no border were found by the owner, in the game).
"""
import math
import os
import time

import relief

S = None


def bind(server):
    global S
    S = server


def _numbers(body):
    k = float(body.get('px_per_cell') or 32)
    crop = body.get('crop')
    return k, (tuple(float(v) for v in crop) if crop else None)


OCTAVES = [256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536]


def _detail(detail):
    """Detail layers as relief.shape takes them; a layer may name a region of the game instead of amps ({region:
    'Marsh', upto: 1024, scale: 0.85}: that region's own roughness, learnt by World > Land, at wavelengths up to
    `upto`, the larger ones being the picture's own)."""
    out = []
    for d in detail or []:
        d = dict(d)
        if d.get('region') and not d.get('amps'):
            import landserve
            got = landserve.learnt()
            if not got:
                raise ValueError('Skyforge hasn\'t learnt the game\'s land yet (World > Land..., about 3 minutes once): '
                                 'start it (POST /api/landgen/learn), or give amps instead of a region.')
            want = str(d['region']).lower()
            reg = next((r for k, r in got['regions'].items() if want in (str(r.get('label') or r.get('name') or '').lower(),
                                                                          k.lower())), None)
            if reg is None:
                raise ValueError('No region "%s"; the regions: %s.' % (d['region'], ', '.join(
                    str(r.get('label') or r.get('name')) for r in got['regions'].values())))
            upto, sc = float(d.get('upto') or 1024), float(d.get('scale') or 1.0)
            d['amps'] = {str(o): round(a * sc, 1) for o, a in zip(OCTAVES, reg['noise']['amps']) if o <= upto}
        out.append(d)
    return out


def _region(name):
    import landserve
    got = landserve.learnt()
    if not got:
        raise ValueError('Skyforge hasn\'t learnt the game\'s land yet (World > Land..., about 3 minutes once): start it '
                         '(POST /api/landgen/learn), then make the world again.')
    want = str(name).lower()
    reg = next((r for k, r in got['regions'].items() if want in (str(r.get('label') or r.get('name') or '').lower(),
                                                                  k.lower())), None)
    if reg is None:
        raise ValueError('No region "%s"; the regions: %s.' % (name, ', '.join(
            str(r.get('label') or r.get('name')) for r in got['regions'].values())))
    return reg


def _ltex(edid):
    if ':' in str(edid):
        return str(edid)
    low = str(edid).lower()
    f = next((f for f, (_i, r) in S.GD.forms.items() if r.tag == 'LTEX' and (S.GD.edid(f) or '').lower() == low), None)
    if f is None:
        raise ValueError('There is no landscape texture %s.' % edid)
    return S.GD.key(f)


def _paint_layers(paint):
    """paint [{region, from, to, fade, drop: [words]}] as relief.paint takes them: the regions' learnt textures, the
    textures whose editor IDs hold a drop word left out (snow, ice: Skyrim's marsh is a frozen one)."""
    out = []
    for p in paint or []:
        reg = _region(p['region'])
        words = [str(w).lower() for w in (p.get('drop') or [])]
        drop = set()
        for got in reg.get('tex', {}).values():
            for k in got:
                e = (S.GD.edid(S.GD.from_key(k)) or '').lower()
                if any(w in e for w in words):
                    drop.add(k)
        out.append({'region': reg, 'from': p.get('from', -1e9), 'to': p.get('to', 1e9), 'fade': p.get('fade', 500),
                    'drop_keys': drop, 'swap_keys': {_ltex(a): _ltex(b) for a, b in (p.get('swap') or {}).items()}})
    return out


def heightmap_world(body):
    src = str(body.get('file') or '')
    if not src or not os.path.isfile(src):
        raise ValueError('Give file: a greyscale height picture on this PC (a 16-bit PNG is best).')
    k, crop = _numbers(body)
    name = (body.get('name') or 'New Land').strip()
    if body.get('preview'):
        w = h = None
        if crop:
            w, h = crop[2] - crop[0], crop[3] - crop[1]
        else:
            with open(src, 'rb') as f:
                head = f.read(32)
            if head[:8] == b'\x89PNG\r\n\x1a\n':
                import struct
                w, h = struct.unpack('>II', head[16:24])
        if w is None:
            raise ValueError('Give crop [left, top, right, bottom] for a picture that isn\'t a PNG.')
        cols, rows = round(w / k), round(h / k)
        return {'cells': [cols, rows], 'count': cols * rows, 'fits': cols <= relief.MAX_CELLS and rows <= relief.MAX_CELLS,
                'note': 'At most %d x %d cells. Skyrim\'s own worldspace is 119 x 94.' % (relief.MAX_CELLS, relief.MAX_CELLS)}
    rid = time.strftime('w%Y%m%d%H%M%S')
    t0 = time.time()
    head = relief.make(rid, src, k, crop=crop, turn=float(body.get('turn') or 0), sea=float(body.get('sea') or 0),
                       vscale=float(body.get('vscale') or 1), sea_z=float(body.get('sea_z') or 0),
                       made={'name': name}, curve=body.get('curve') or None, detail=_detail(body.get('detail')),
                       seed=int(body.get('seed') or 0))
    painted = None
    if body.get('paint'):
        with S._lock:
            layers = _paint_layers(body['paint'])
            swap = {_ltex(a): _ltex(b) for a, b in (body.get('swap') or {}).items()}
        try:
            painted = relief.paint(rid, layers, seed=int(body.get('seed') or 0), swap=swap)
        except ImportError:
            painted = {'note': 'Painting a whole world needs numpy (not fetched yet: World › New world from a picture offers to fetch it): the world has one texture.'}
    took = time.time() - t0
    rel = relief.load(rid)
    lo, hi = min(rel.h), max(rel.h)
    with S._lock:
        like = body.get('like') or next((S.GD.key(w) for w in S.GD.worlds() if S.GD.edid(w) == 'Tamriel'), None)
        key = S.ED.new_place_key()
        cols, rows = head['cols'], head['rows']
        S.ED.apply('New worldspace from a height map: ' + name, {key: {
            'kind': 'world', 'edid': S.edid_from(body.get('edid') or name), 'name': name, 'size': max(cols, rows),
            'height': 0.0, 'water': head['water'], 'like': like, 'ltex': body.get('ltex') or S.ground_ltex(),
            'relief': rid}})
        if hasattr(S, 'keep_recovery'):
            S.keep_recovery()
        land = sum(1 for x, y in relief.cells({'relief': rid})
                   if max(rel.cell(x, y)) > head['water'])
    return {'key': key, 'cells': [cols, rows], 'bounds': rel.bounds, 'land_cells': land, 'lowest': round(lo),
            'highest': round(hi), 'water': head['water'], 'seconds': round(took, 1), 'relief': rid,
            'middle_cell': '%s|0,0' % key, 'textures': painted and dict(painted, names=[
                S.GD.edid(S.GD.from_key(k)) for k in painted.get('keys', [])]), 'edits': S.ED.summary()}


def checklist(q):
    """What a world of the plugin's own (or a game world the plugin builds in) still needs."""
    world = (q or {}).get('world') or ''
    with S._lock:
        pl = S.ED.places.get(world)
        if not pl or pl.get('kind') != 'world':
            raise ValueError('Give world: a worldspace of the plugin\'s own (its +C key, find_places).')
        cells = relief.cells(pl)
        water = pl.get('water')
        rel = relief.load(pl['relief']) if pl.get('relief') else None
        landish = []
        for x, y in cells:
            e = S.ED.land.get('#%s|%d,%d' % (world, x, y))
            hs = e['h'] if e and e.get('h') else relief.base_heights(pl, x, y)
            if water is None or max(hs) > water:
                landish.append((x, y))
        navs = {k for k in S.ED.nav if k.startswith('~' + world + '|')}
        nav_cells = {k.split('#')[0][1:] for k in navs}
        import navjob
        jid = navjob.pointer(world)
        if jid:                                 # (the world navmesh job's cells)
            nav_cells |= {'%s|%d,%d' % (world, x, y) for x, y in navjob.store(jid).done()}
        no_nav = [c for c in landish if '%s|%d,%d' % (world, c[0], c[1]) not in nav_cells]
        things = [e for e in S.ED.new.values() if str(e.get('cell', '')).startswith(world + '|')]
        markers = []
        for e in things:
            try:
                if S.GD.edid(S._base_fid(e['base'])) == 'MapMarker':
                    markers.append(e)
            except Exception:
                pass
        per_cell = {}
        for e in things:
            per_cell[e['cell']] = per_cell.get(e['cell'], 0) + 1
        busy = sorted(per_cell.items(), key=lambda kv: -kv[1])[:5]
        has_map = S.worldmapserve.has_map(S, world)
    items = [
        {'item': 'ground', 'ok': True, 'what': '%d cells, %d of them land%s' % (len(cells), len(landish),
                                                                               ' (from a height map)' if rel else '')},
        {'item': 'things placed', 'ok': len(things) > 0, 'what': '%d placed; busiest cells %s' % (
            len(things), ', '.join('%s: %d' % (c.split('|')[1], n) for c, n in busy) or 'none'),
         'how': 'build_house / build_dungeon + build_outside, the town maker (skyforge_api_routes "town"), region '
                'scatter ("scatter"), lay_road when there'},
        {'item': 'navmesh', 'ok': not no_nav, 'what': '%d of %d land cells without one' % (len(no_nav), len(landish)),
         'how': 'navmesh_world {world, action: "start"} (the whole world in the background, kept as it goes; status, '
                'stop, start again carries on), or generate_navmesh {place: a cell, around: true} (3 x 3 cells a call)',
         'cells': [list(c) for c in no_nav[:20]]},
        {'item': 'map markers', 'ok': len(markers) > 0, 'what': '%d placed' % len(markers),
         'how': 'place_map_marker {name, x, y, type}'},
        {'item': 'world map', 'ok': has_map, 'what': 'its map area and camera are %s' % ('set' if has_map else 'not set'),
         'how': 'skyforge_api POST /api/world/mapfit {id: world} (World properties › Map and LOD › Fit to the land)'},
        {'item': 'distant land (LOD)', 'ok': None, 'what': 'not checked here', 'how': 'skyforge_api POST /api/lod/generate '
         '{world} (World > Generate LOD), after the ground and big things are final, and again after Save for the '
         'distant trees (they need form IDs); the game\'s map is drawn from it'},
        {'item': 'border', 'ok': None, 'what': 'not checked here', 'how': 'skyforge_api_routes "border": a border region '
         'round the land so the player can\'t walk off the edge'},
        {'item': 'a way in', 'ok': None, 'what': 'a door, ship or road from Skyrim into this world',
         'how': 'link_doors between a door in Skyrim and one here'},
        {'item': 'look at it', 'ok': None, 'what': 'plan_picture of the busiest cells, check_placed for floating things'},
    ]
    return {'world': world, 'items': items}


# ---------- World › New world from a picture… (the page's own way to it; the owner, 6 Dec 2026) ----------
# The picture is sent from the page and kept in Skyforge's pictures\heightmaps folder; Make runs as a job (a bar says
# which step): the ground made and painted by the regions' bands, the towns' map markers, the world map fitted (one
# Undo together), then the plants and trees grown in the background (World › Dress the whole world's job).
import re
import threading

_PIC_JOB = {}
_PIC_LOCK = threading.Lock()


def _pictures():
    import home
    d = os.path.join(home.HOME, 'pictures', 'heightmaps')
    os.makedirs(d, exist_ok=True)
    return d


def picture_upload(body):
    """POST /api/world/picture {name, data: base64 PNG}: kept as pictures\\heightmaps\\<name>; {path, name, w, h, lo, hi}
    (lo, hi: the picture's lowest and highest values, 0..1)."""
    import base64
    raw = base64.b64decode(body.get('data') or '')
    if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('That isn\'t a PNG picture: save the height map as a PNG (16-bit greyscale is best).')
    stem = re.sub(r'[^\w\- ]+', '', os.path.splitext(os.path.basename(str(body.get('name') or 'height map')))[0]).strip() or 'height map'
    path = os.path.join(_pictures(), stem + '.png')
    import home
    tmp = path + '.part'
    with open(tmp, 'wb') as f:
        f.write(raw)
    home.replace(tmp, path)
    W, H, get, A = relief._read_picture(path)
    if A is not None:
        lo, hi = float(A.min()), float(A.max())
    else:
        vals = [get(x, y) for y in range(0, H, max(1, H // 256)) for x in range(0, W, max(1, W // 256))]
        lo, hi = min(vals), max(vals)
    return {'path': path, 'name': os.path.basename(path), 'w': W, 'h': H, 'lo': round(lo / 65535.0, 5),
            'hi': round(hi / 65535.0, 5)}


def picture_to_world(head, px, py):
    """A point of the picture (pixels, the top row first) as a point of the world made from it (game units)."""
    made = head['made']
    l, t, r, b = made['crop']
    k = float(made['px_per_cell'])
    cx, cy = (l + r) / 2.0, (t + b) / 2.0
    a = math.radians(float(made.get('turn') or 0))
    ca, sa = math.cos(a), math.sin(a)
    u, v = px - cx, -(py - cy)
    dx, dy = u * ca + v * sa, -u * sa + v * ca                  # (pixels east and north of the middle, turned back)
    return (head['x0'] * 4096.0 + dx * 4096.0 / k + head['cols'] * 2048.0,
            head['y0'] * 4096.0 + dy * 4096.0 / k + head['rows'] * 2048.0)


def from_picture(body):
    """POST /api/world/frompicture {path, name, cells (across), turn, sea (0..1 of the picture's values), top (the
    highest point's height over the sea, game units), depth (the sea floor below the sea), bands [{region, from, to}],
    grow (plants and trees by the bands), towns [{name, type, at: [px, py]}]}: starts the job; GET says how far."""
    path = str(body.get('path') or '')
    if not os.path.isfile(path):
        raise ValueError('Choose the picture first.')
    with _PIC_LOCK:
        if _PIC_JOB.get('state') == 'running':
            raise ValueError('A world is being made from a picture already: wait for it.')
        _PIC_JOB.clear()
        _PIC_JOB.update(state='running', step='Reading the picture', started=time.time())
    threading.Thread(target=_from_picture_run, args=(dict(body),), daemon=True).start()
    return dict(_PIC_JOB)


def _step(what):
    with _PIC_LOCK:
        _PIC_JOB['step'] = what


def _from_picture_run(body):
    try:
        _PIC_JOB['result'] = _from_picture(body)
        _PIC_JOB['state'] = 'done'
    except Exception as e:              # (said in the window, not lost)
        import traceback
        traceback.print_exc()
        _PIC_JOB.update(state='error', error=str(e) if isinstance(e, (ValueError, KeyError)) else 'Making the world '
                        'stopped: %s' % e)


def _from_picture(body):
    path = body['path']
    W, H, _get, _A = relief._read_picture(path)
    cells = max(1, int(body.get('cells') or 32))
    turn = float(body.get('turn') or 0)                          # (a small turn: the land turned inside a world the picture's shape)
    k = W / float(cells)
    lo, hi = float(body.get('lo', 0)), float(body.get('hi', 1))
    sea = float(body.get('sea', 0.2)) * 65535.0
    top = max(100.0, float(body.get('top') or 20000))
    vscale = top / max(1.0, hi * 65535.0 - sea)
    bands = [b for b in body.get('bands') or [] if b.get('region')]
    req = {'file': path, 'px_per_cell': k, 'turn': turn, 'sea': sea, 'vscale': vscale, 'sea_z': 0,
           'depth': float(body.get('depth') or 3000), 'name': (body.get('name') or 'New Land').strip(),
           'seed': int(body.get('seed') or 0)}
    if bands:
        req['paint'] = [{'region': b['region'], 'from': b.get('from', -1e9), 'to': b.get('to', 1e9),
                         'fade': b.get('fade', 400)} for b in bands]
    _step('Making the ground' + (' and painting it' if bands else ''))
    with S._lock:
        n0 = len(S.ED.undo)
    got = heightmap_world(req)
    key = got['key']
    head = relief.load(got['relief']).head
    rel = relief.load(got['relief'])
    placed = []
    towns = [t for t in body.get('towns') or [] if str(t.get('name') or '').strip() and t.get('at')]
    if towns:
        _step('Placing the towns\' map markers')
        for t in towns:
            x, y = picture_to_world(head, float(t['at'][0]), float(t['at'][1]))
            z = rel.at(x, y)
            if z is None:
                continue
            z = max(z, got['water'])                             # (a pin in the sea stands on the water)
            with S._lock:
                r = S.worldmapserve.map_marker({'world': key, 'p': [x, y, z + 64.0], 'name': t['name'].strip(),
                                                'type': t.get('type') or 'Town'})
            placed.append({'name': t['name'].strip(), 'key': r['key'], 'p': [round(x), round(y), round(z)]})
    _step('Fitting the world map')
    with S._lock:
        S.worldmapserve.map_fit({'id': key})
        S.ED.merge_last(len(S.ED.undo) - n0, 'New world from a picture: ' + req['name'])
        S.keep_recovery()
    growing = None
    if body.get('grow') and bands:
        _step('Starting to grow plants and trees')
        try:
            import worlddressserve
            growing = worlddressserve.dress_world({'world': key, 'bands': [
                {'region': b['region'], 'from': b.get('from'), 'to': b.get('to')} for b in bands]})
        except ValueError as e:
            growing = {'error': str(e)}
    return dict(got, towns=placed, growing=growing, world=key)


def from_picture_job(q=None):
    """GET /api/world/frompicture: {state: running | done | error | none, step, result, error, seconds}."""
    with _PIC_LOCK:
        out = dict(_PIC_JOB) if _PIC_JOB else {'state': 'none'}
    if out.get('started'):
        out['seconds'] = round(time.time() - out['started'], 1)
    return out


GET = {'/api/world/checklist': checklist, '/api/world/frompicture': from_picture_job}
POST = {'/api/world/heightmap': heightmap_world, '/api/world/picture': picture_upload,
        '/api/world/frompicture': from_picture}
