"""A world of one's own finished the way the game's are: its world map (WRLD map data) and its map markers.

The world map. Skyrim's map isn't a picture: the game draws the world's distant land (World › Generate LOD) from a
camera above it. What the WRLD tells it, measured over the game's worlds (6 Dec 2026):
  - Tamriel: MNAM usable size 0 x 0, north-west cell (-30, 15), south-east cell (40, -40), camera 50,000-80,000 high,
    pitch 50; ONAM scale 1, offset 0, 0, 0; DATA 0 (no Small world flag). Its land runs x -57..61, y -43..50: the
    two cells are where the camera's middle may go, inside the land (23% of the width in from the west, 18% from the
    east, 37% of the height down from the north, as it looks north, 3% up from the south).
  - Solstheim (Dragonborn): MNAM (0, 0, 8, 17, 17, 1, 31,000, 48,000, 70), ONAM 1, 0, 0, 0, DATA 0, and a cloud model.
  - The 6 other worlds with MNAM (test worlds) have the cells all 0; every world with Small world (Whiterun, Windhelm…:
    the walled cities) has none, and no map of its own.
fit() lays Tamriel's proportions over the world's own land and scales the camera by its size (Tamriel's at 119 cells
across, never under Solstheim-like heights for a small one). Untried in the game: the numbers are a start that the
World properties card's Map and LOD tab changes.

Map markers: a placed MapMarker (Skyrim.esm:000010) carrying XMRK (empty), FNAM (flags: 1 visible, 2 can travel to,
4 show all hidden), FULL (its name), TNAM (type u8, 0). Measured over Skyrim.esm's 397: every one persistent (in its
world's persistent cell), FNAM 0 on 377 (found by the player, then fast travel), 3 on 11, 1 on 9; every one has XLRT
MapMarkerRefType (Skyrim.esm:10F63C), which a location's map marker is found by. Placed through Skyforge's own place
route with refprops' marker properties, so the Reference window edits them as any other."""
import refprops
import worldprops

S = None
MARKER_REF_TYPE = 'Skyrim.esm:10F63C'          # (LCRT MapMarkerRefType: on all 397 of the game's markers)
TAMRIEL = {'w': 119, 'west': 0.23, 'east': 0.18, 'north': 0.37, 'south': 0.03, 'cam_min': 50000.0, 'cam_max': 80000.0,
           'pitch': 50.0}
SMALLEST = (31000.0, 48000.0)                  # (Solstheim's camera: the least a world gets)


def bind(srv):
    global S
    S = srv


def is_own(srv, key):
    """Whether a worldspace is the plugin's own: one not saved yet ('+C'), or one the active file itself made."""
    if not key:
        return False
    if key.startswith('+C'):
        return (srv.ED.places.get(key) or {}).get('kind') == 'world'
    try:
        g = srv.GD.from_key(key)
    except (KeyError, ValueError):
        return False
    act = (srv.ACTIVE or '').lower()
    return bool(act) and g in srv.GD.forms and srv.GD.forms[g][1].tag == 'WRLD' and srv.GD.names[g >> 24].lower() == act


def world_cells(srv, key):
    """The (x, y) of a world's land: its cells whose ground rises over the water (a height map world's sea round it is
    left out, so the map's camera stays over the land), else all its cells. Not yet saved: the height map or the
    world's level ground, hand edits winning (relief.py); saved: each cell's LAND (unsaved edits winning)."""
    import relief
    if key.startswith('+C'):
        pl = srv.ED.places[key]
        water = pl.get('water')
        every = relief.cells(pl)

        def hs(x, y):
            e = srv.ED.land.get('#%s|%d,%d' % (key, x, y))
            return e['h'] if e and e.get('h') else relief.base_heights(pl, x, y)
        dry = every if water is None else [(x, y) for x, y in every if max(hs(x, y)) > water]
        return dry or every
    import land
    import outside
    gd = srv.GD
    world = gd.from_key(key)
    grid = gd.grid(world)
    every = [xy for xy, c in grid.items() if c in gd.land] or list(grid)
    dry = []
    for xy in every:
        c = grid[xy]
        e = srv.ED.land.get('#' + gd.key(c))
        if e and e.get('h'):
            h = e['h']
        else:
            ent = gd.land.get(c)
            v = gd.plugins[ent[0]].fields(ent[1]).get('VHGT') if ent else None
            h = land.heights_of(v) if v else None
        w = outside.water_of(gd, world, c)
        if h and (w is None or max(h) > w):
            dry.append(xy)
    return dry or every


def fit(cells):
    """World map data for a world whose land is these cells: {name: value} as worldprops names them."""
    xs = [x for x, _y in cells]
    ys = [y for _x, y in cells]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    t = TAMRIEL
    nw_x, se_x = x0 + int(round(t['west'] * w)), x1 - int(round(t['east'] * w))
    nw_y, se_y = y1 - int(round(t['north'] * h)), y0 + int(round(t['south'] * h))
    if nw_x > se_x:
        nw_x = se_x = (x0 + x1) // 2
    if nw_y < se_y:
        nw_y = se_y = (y0 + y1) // 2
    k = max(w, h) / float(t['w'])
    lo = round(max(SMALLEST[0], min(t['cam_min'], t['cam_min'] * k)))
    hi = round(max(SMALLEST[1], min(t['cam_max'], t['cam_max'] * k)))
    return {'map_w': 0, 'map_h': 0, 'nw_x': nw_x, 'nw_y': nw_y, 'se_x': se_x, 'se_y': se_y, 'cam_min': float(lo),
            'cam_max': float(hi), 'cam_pitch': t['pitch'], 'map_scale': 1.0, 'map_x': 0.0, 'map_y': 0.0, 'map_z': 0.0,
            'small_world': False, 'use_map': False}


def has_map(srv, key):
    """Whether the world has map data set (its MNAM's cells or camera)."""
    p = worldprops.current(srv.GD, srv.ED, key)
    return bool(p.get('cam_max')) and (p.get('nw_x'), p.get('nw_y'), p.get('se_x'), p.get('se_y')) != (0, 0, 0, 0) \
        and not p.get('small_world')


def map_fit(body):
    """World map data fitted to a world of the plugin's own ({id, check?}): the world map's area and camera from its
    land (Tamriel's proportions), world map offset 1 / 0, Small world off; one Undo (World properties). check only says
    what it would set. The map itself is the world's distant land: World › Generate LOD."""
    key = body.get('id') or body.get('world') or ''
    if not is_own(S, key):
        raise ValueError('Only a worldspace of your plugin\'s own gets its world map fitted here (the game\'s worlds '
                         'keep theirs: change them in World properties).')
    props = fit(world_cells(S, key))
    if body.get('check'):
        return {'map': props}
    worldprops.set_props(S.GD, S.ED, {'id': key, 'props': props, 'label': 'World map'}, S._edid_ok)
    return {'map': props, 'edits': S.ED.summary(), 'world': S.world_props(key)}


def _type(v):
    if v is None or v == '':
        return 0
    if isinstance(v, str) and not v.strip().lstrip('-').isdigit():
        low = v.strip().lower()
        for n, name in enumerate(refprops.MARKER_TYPES):
            if name.lower() == low:
                return n
        raise ValueError('No map marker type %s: one of %s.' % (v, ', '.join(refprops.MARKER_TYPES)))
    t = int(v)
    if not 0 <= t < len(refprops.MARKER_TYPES):
        raise ValueError('A map marker type is 0 to %d.' % (len(refprops.MARKER_TYPES) - 1))
    return t


def _cell_for(world, p):
    """The cell a marker at p goes in, as the place route takes it."""
    x, y = int(p[0] // S.GD.CELL_SIZE), int(p[1] // S.GD.CELL_SIZE)
    if world.startswith('+C'):
        return '%s|%d,%d' % (world, x, y)
    c = S.GD.grid(S.GD.from_key(world)).get((x, y))
    if c is None:
        raise ValueError('There\'s no cell at %d, %d to put a map marker in.' % (x, y))
    return S.GD.key(c)


def _world_of(body):
    w = body.get('world') or ''
    if not w:
        c = body.get('cell') or ''
        if c.startswith('+C') and '|' in c:
            w = c.split('|')[0]
        elif c and not c.startswith('+'):
            owner = S.GD.ext_cells.get(S.GD.from_key(c))
            w = S.GD.key(owner) if owner is not None else ''
    if w.startswith('+C') and (S.ED.places.get(w) or {}).get('kind') == 'world':
        return w
    try:
        if w and S.GD.forms[S.GD.from_key(w)][1].tag == 'WRLD':
            return w
    except (KeyError, ValueError):
        pass
    raise ValueError('A map marker goes outside: give world (a worldspace key) or an outdoor cell.')


def map_marker(body):
    """A map marker placed outside ({world or cell, p: [x, y, z(, rz)], name, type: number or name ('Cave', 'Fort'…,
    refprops.MARKER_TYPES), visible?, travel?}): the game's MapMarker, persistent, with its name, type and flags
    (visible: shown on the map from the start; travel: fast travel to it from the start; neither = found by the player
    coming near, as most of the game's are) and MapMarkerRefType. One Undo; the Reference window edits it after."""
    world = _world_of(body)
    p = [float(v) for v in (body.get('p') or [])]
    if len(p) < 3:
        raise ValueError('Give p: [x, y, z] where the marker stands.')
    name = str(body.get('name') or '').strip()
    if not name:
        raise ValueError('A map marker needs a name (what the map shows).')
    flags = (1 if body.get('visible') else 0) | (2 if body.get('travel') else 0)
    props = {'marker': {'name': name, 'type': _type(body.get('type')), 'flags': flags}, 'persistent': True,
             'loctypes': [MARKER_REF_TYPE]}
    rz = p[3] if len(p) > 3 else 0.0
    got = S.place({'cell': _cell_for(world, p), 'label': 'Map marker %s' % name,
                   'items': [{'base': refprops.MAP_MARKER, 'p': [p[0], p[1], p[2], 0.0, 0.0, rz], 'props': props}]})
    return {'key': got['keys'][0], 'world': world, 'marker': props['marker'], 'edits': got['edits']}


POST = {'/api/world/mapfit': map_fit, '/api/mapmarker': map_marker}
