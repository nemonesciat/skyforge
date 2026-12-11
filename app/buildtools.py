"""Agent tools for new buildings (building builder part 4, docs/building-builder.md): what the Prefabs window's
Buildings › New makes, for a coding agent or Agent chat's local model, placed where it says.

new_building: a shack of rows x columns frames in the style learnt from the game, with an optional wing (an L) and
walls chosen one by one (plain, window, doorway); sizes the game has no closed example of are refused in a sentence,
the same rule the window's grid uses. build_homestead: Hearthfire's homestead by the game's own building rules (the
hall, a porch, longhouse or tower on each side, its inside, cellar and outside extras), its doors leading in.

Both stand the building on the ground at (x, y), its front facing `facing` (degrees: 0 north, 90 east, 180 south, as
build_outside); one Undo each, inside and all. Registered by agenttools (TOOLS, NOLOCK, FUNCS)."""
import json
import math

S_ = {'type': 'string'}
N_ = {'type': 'number'}
B_ = {'type': 'boolean'}


def _turn(items, x, y, z, facing):
    """Items in the building's own frame (front -y) to the world: turned so the front faces `facing`, at x, y, z."""
    a = math.radians((float(facing) - 180.0) % 360.0)
    c, s = math.cos(a), math.sin(a)
    out = []
    for it in items:
        lx, ly = it['p'][0], it['p'][1]
        # (the game turns clockwise seen from above: a positive turn takes +y towards +x)
        wx, wy = x + lx * c + ly * s, y - lx * s + ly * c
        p = [round(wx, 2), round(wy, 2), round(z + it['p'][2], 2), it['p'][3], it['p'][4],
             round((it['p'][5] + a) % (2 * math.pi), 4)]
        out.append(dict(it, p=p))
    return out


def _where(place, world, x, y):
    import exteriorserve as XS
    w, cell_at = XS._place_world({'place': place, 'world': world})
    g = XS._ground(w, x, y)
    if g is None:
        raise ValueError('There is no ground at %d, %d: choose a spot on land outside (find_places, ground_at).' % (x, y))
    return w, cell_at, g


def _low_ground(w, items, g0):
    """The lowest ground under a building's outline (its pieces' plan boxes, already turned into the world): a building
    set at the ground under its middle floats on a slope's low side (a shack measured 110 over the ground there, 10 Dec
    2026); the game's own houses stand with their high side sunk instead. Pieces with 'gz' (extras) don't count."""
    import builder
    import struct
    import exteriorserve as XS
    gd = XS.S.GD
    pts = []
    for it in items:
        if it.get('gz') is not None:
            continue
        try:
            ob = gd.fields(gd.from_key(it['base'])).get('OBND')
            b = struct.unpack('<6h', ob) if ob and len(ob) == 12 else None
        except (KeyError, ValueError, struct.error):
            b = None
        if b:
            pts += builder._corners(b, it['p'])
    if not pts:
        return g0
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    low = g0
    n = 6
    for i in range(n + 1):
        for j in range(n + 1):
            gg = XS._ground(w, x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * j / n)
            if gg is not None:
                low = min(low, gg)
    return low


def _level(agent, w, x, y, items, g, allow_road):
    """The ground levelled under the building to the height at its middle, the rim blended back (flatten_ground, as
    build_outside does; Hearthfire's own sites are levelled so): a house set at the ground under its middle floated on
    a slope's low side, at the lowest it sank on the high side (the owner, 10 Dec 2026: "a little sunken"). A road in
    that ground is refused before anything changes. Returns notes."""
    import builder
    import struct
    import agenttools
    import exteriorserve as XS
    gd = XS.S.GD
    r = 0.0
    for it in items:
        if it.get('gz') is not None:
            continue
        try:
            ob = gd.fields(gd.from_key(it['base'])).get('OBND')
            b = struct.unpack('<6h', ob) if ob and len(ob) == 12 else None
        except (KeyError, ValueError, struct.error):
            b = None
        for px, py in (builder._corners(b, it['p']) if b else ()):
            r = max(r, math.hypot(px - x, py - y))
    r = min(4096.0, max(256.0, r + 96.0))
    if not allow_road:
        roads = XS._roads_near(w, x, y, min(4096.0, r * 1.35))
        if roads:
            raise ValueError('A road runs through the ground this building would level (%s, %d away): choose a spot '
                             'further from roads, or pass allow_road: true (or level: false) to build anyway.'
                             % (roads[0][1], roads[0][0]))
    # (flat all the way out to the outline, the rim's blending beyond it)
    fl = agenttools.x_flatten_ground(agent, x, y, min(4096.0, r / 0.7), level=g, edge=0.3, world=w)
    return [fl['warning']] if fl.get('warning') else []


def _clear(agent, cell_at, items, label):
    """Trees, bushes, rocks and the like standing inside the building's footprint (its pieces' plan boxes, 64 round)
    taken away, as build_outside does: a fallen tree lay across a levelled shack's front (10 Dec 2026). Things beside
    it stay. Returns the editor IDs taken away."""
    import builder
    import struct
    import exteriorserve as XS
    S = XS.S
    gd = S.GD
    boxes = []
    for it in items:
        try:
            ob = gd.fields(gd.from_key(it['base'])).get('OBND')
            b = struct.unpack('<6h', ob) if ob and len(ob) == 12 else None
        except (KeyError, ValueError, struct.error):
            b = None
        if b and max(b[3] - b[0], b[4] - b[1]) > 40:        # (small things (a door's latch) don't clear ground)
            boxes.append((b, it['p']))
    if not boxes:
        return []
    xs = [it['p'][0] for it in items]
    ys = [it['p'][1] for it in items]
    size = gd.CELL_SIZE
    cells = set()
    for ax in range(int(math.floor((min(xs) - 1500) / size)), int(math.floor((max(xs) + 1500) / size)) + 1):
        for ay in range(int(math.floor((min(ys) - 1500) / size)), int(math.floor((max(ys) + 1500) / size)) + 1):
            try:
                cells.add(cell_at(ax * size + 1, ay * size + 1))
            except ValueError:
                pass
    changes, gone = {}, []
    with S._lock:
        for ck in cells:
            for t in S.cell(ck)['things']:
                tp = t.get('p') or [0, 0, 0]
                low = str(t.get('base') or '').lower()
                if t.get('state') == 'removed' or not (t.get('type') in ('TREE', 'FLOR', 'GRAS') or (
                        t.get('type') == 'STAT' and any(w in low for w in XS.CLEAR_WORDS))):
                    continue
                # (in plan only: inside the walls only the roof's box is overhead, its foot 200 above the ground)
                if not any(builder._covers(b, p, tp[0], tp[1], p[2] + (b[2] + b[5]) / 2.0, 64.0) for b, p in boxes):
                    continue
                k = t['key']
                changes[k] = None if k.startswith('+') else dict(S.ED.get(k) or S._game_state(k), removed=True)
                gone.append(t.get('base'))
        if changes:
            S.ED.apply('Clear the ground for %s' % label, changes)
    return gone


def _sink(items, by):
    for it in items:
        if it.get('gz') is None:
            it['p'][2] = round(it['p'][2] - by, 2)


def _put(agent, cell, label, items):
    srv = agent.srv
    got = srv.place({'cell': cell, 'label': label, 'items': [{'base': i['base'], 'p': i['p'], 's': i.get('s', 1.0)}
                                                             for i in items]})
    return got['keys'] if isinstance(got, dict) else got


def _style(kind):
    import buildingserve
    got = buildingserve.styles(wait=True) or {}
    for sid, st in got.items():
        if (st.get('kind') == 'sections') == (kind == 'sections'):
            return sid, st
    raise ValueError("That kind of building can't be made with this load order (Hearthfire isn't loaded)."
                     if kind == 'sections' else "No building style could be learnt from this load order.")


def x_new_building(agent, place, x, y, facing=180, rows=3, cols=4, wing=None, walls=None, door='front', snow=False,
                   seed=0, world=None, level=True, allow_road=False, clear=True):
    import buildingserve
    import builder
    sid, st = _style('kit')
    q = {'style': sid, 'rows': str(int(rows)), 'cols': str(int(cols)), 'seed': str(int(seed or 0)),
         'door': door if door in ('front', 'back', 'left', 'right') else '', 'snow': '1' if snow else ''}
    if wing:
        wr = int(wing.get('rows') or 1)
        q.update(wrows=str(wr), wcols=str(int(wing.get('cols') or 2)), wat='end' if wing.get('at') == 'end' else 'start')
        if not builder.can_l(st, int(rows), int(cols), wr, int(q['wcols'])):
            ok = sorted({j['rows'] for j in builder.joins(st)})
            raise ValueError('No L-shaped shack of %s x %s with a wing %s x %s: wings are %s rows wide, at least as long '
                             'as a shack of that width can be, and the main part needs one more column than the wing is '
                             'wide. Example: rows 3, cols 4, wing {rows: 3, cols: 2, at: "start"}.'
                             % (rows, cols, wr, q['wcols'], ' or '.join(map(str, ok))))
    elif not builder.can(st, int(rows), int(cols)):
        raise ValueError('The game has no closed shack of %s x %s frames to learn from: try rows 1 with cols 1-2, or '
                         'rows 3-6 with cols 2-10.' % (rows, cols))
    if walls:
        q['walls'] = json.dumps(walls)
    got = buildingserve.new_building(q)
    w, cell_at, g = _where(place, world, float(x), float(y))
    items = _turn(got['items'], float(x), float(y), g, facing)
    ED = agent.srv.ED
    n0 = len(ED.undo)
    notes = []
    if level:
        notes = _level(agent, w, float(x), float(y), items, g, allow_road)
    else:
        _sink(items, g - _low_ground(w, items, g))
    title = 'New shack %s x %s' % (rows, cols)
    cleared = _clear(agent, cell_at, items, title) if clear else []
    keys = _put(agent, cell_at(float(x), float(y)), title, items)
    if len(ED.undo) - n0 > 1:
        ED.merge_last(len(ED.undo) - n0, title)
    agent.shown = list(keys)
    agent.cell = place
    doors = [keys[n] for n, it in enumerate(got['items']) if it.get('door')]
    if agent.srv is not None and hasattr(agent.srv, 'keep_recovery'):
        agent.srv.keep_recovery()
    return {'pieces': len(keys), 'size': got['size'], 'doorways': doors, 'wing': got.get('wing'), 'notes': notes,
            'cleared': len(cleared),
            'walls': {p['id']: p['kind'] for p in got['panels']},
            'hint': 'walls ids are "column,row,side" (side s front, n back, w left, e right; the wing\'s rows come after '
                    'the main ones): give walls {id: plain | window | door} to change them. A shack\'s door is an open '
                    'doorway. The ground under it was levelled (level: false keeps the ground and sets it lower).'}


def x_build_homestead(agent, place, x, y, facing=180, hall=True, west=None, north=None, east=None, inside=True,
                      furnished=True, cellar=True, extras=None, name=None, world=None, level=True, allow_road=False,
                      clear=True):
    import buildingserve
    import homestead
    sid, st = _style('sections')
    wings = {sd: v for sd, v in (('west', west), ('north', north), ('east', east)) if v}
    bad = [v for v in wings.values() if v not in homestead.KINDS]
    if bad:
        raise ValueError('A wing is a porch, a longhouse or a tower (not %s).' % bad[0])
    names = {e['label'].lower(): e['id'] for e in st.get('extras') or ()}
    ex_ids = []
    for e in extras or ():
        k = names.get(str(e).lower()) or next((v for n, v in names.items() if str(e).lower() in n), None)
        if not k:
            raise ValueError('No outside extra called %s. They are: %s.' % (e, ', '.join(sorted(names))))
        ex_ids.append(k)
    q = {'style': sid, 'hall': '1' if hall or wings else '0', 'extras': ','.join(ex_ids), **wings}
    got = buildingserve.new_building(q)
    w, cell_at, g = _where(place, world, float(x), float(y))
    items = _turn(got['items'], float(x), float(y), g, facing)
    ED = agent.srv.ED
    n0 = len(ED.undo)
    notes = []
    if level:
        notes = _level(agent, w, float(x), float(y), items, g, allow_road)
    else:
        _sink(items, g - _low_ground(w, items, g))
    import exteriorserve as XS
    for it in items:
        if it.get('gz') is not None:            # (an extra's piece: as high over the ground where it lands as in the game)
            gg = XS._ground(w, it['p'][0], it['p'][1])
            if gg is not None:
                it['p'][2] = round(gg + it['gz'], 2)
    label = name or 'Homestead'
    cleared = _clear(agent, cell_at, items, label) if clear else []
    keys = _put(agent, cell_at(float(x), float(y)), 'Place %s' % label, items)
    if len(ED.undo) - n0 > 1:
        ED.merge_last(len(ED.undo) - n0, 'Place %s' % label)
    out = {'pieces': len(keys), 'size': got['size'], 'rooms': got['rooms'], 'extras': [e for e in extras or ()],
           'notes': notes, 'cleared': len(cleared)}
    if inside:
        doors = {it['ref']: keys[n] for n, it in enumerate(got['items']) if it.get('door') and it.get('ref')}
        made = buildingserve.inside({'homestead': {'hall': bool(hall or wings), 'furnished': bool(furnished),
                                                   'cellar': bool(cellar), **wings},
                                     'doors': doors, 'name': label, 'merge': True})
        out.update(interior=made['key'], cellar=made.get('cellar'), inside_pieces=made['pieces'],
                   doors_linked='%d of %d' % (made['linked'], made['doors']))
    agent.shown = list(keys)[:80]
    agent.cell = place
    if agent.srv is not None and hasattr(agent.srv, 'keep_recovery'):
        agent.srv.keep_recovery()
    out['hint'] = 'One Undo for all of it. open_place the interior key to look inside.'
    return out


class _Stub:
    """An agent's place for code that wants one (flatten_ground) when the window asks."""
    cell = None
    shown = []

    def __init__(self, srv):
        self.srv = srv


def put(body):
    """POST /api/building/put: what the Prefabs window's Buildings tab places, put down with the ground levelled under
    it to its foot and trees and rocks inside its footprint taken away (as the agent tools do), one Undo. body: cell,
    label, items [{base, p (in the world), s, gz?}], x, y, z (where it was put down: its foot), level, clear,
    allow_road. Outdoors only; indoors it's an ordinary placing."""
    import exteriorserve as XS
    S = XS.S
    items = [dict(it, p=list(it['p'])) for it in body['items']]
    label = body.get('label') or 'Place a building'
    cell = body['cell']
    with S._lock:
        c = str(cell)
        inside = ('|' not in c) if c.startswith('+') else (S.GD.from_key(c) in S.GD.interiors)
        if inside:              # (an interior has no ground to level)
            return S.place({'cell': cell, 'label': label, 'items': items})
        w, cell_at = XS._place_world({'place': cell})
        ED = S.ED
        n0 = len(ED.undo)
        notes, gone = [], []
        x, y, z = float(body['x']), float(body['y']), float(body['z'])
        if body.get('level', True):
            notes = _level(_Stub(S), w, x, y, items, z, bool(body.get('allow_road')))
        for it in items:
            if it.get('gz') is not None:
                gg = XS._ground(w, it['p'][0], it['p'][1])
                if gg is not None:
                    it['p'][2] = round(gg + it['gz'], 2)
        if body.get('clear', True):
            gone = _clear(_Stub(S), cell_at, items, label)
        got = S.place({'cell': cell, 'label': label, 'items': [{'base': i['base'], 'p': i['p'], 's': i.get('s', 1.0)}
                                                               for i in items]})
        if len(ED.undo) - n0 > 1:
            ED.merge_last(len(ED.undo) - n0, label)
        if hasattr(S, 'keep_recovery'):
            S.keep_recovery()
    out = dict(got) if isinstance(got, dict) else {'keys': got}
    out.update(notes=notes, cleared=len(gone), edits=S.ED.summary())
    return out


def x_build_temple(agent, place, x, y, pieces, facing=180, base=7, tiers=None, tile=256, tier=128, sink=16,
                   level=True, clear=True, world=None, preview=False):
    import templeserve
    body = {'place': place, 'world': world, 'x': x, 'y': y, 'facing': facing, 'base': base, 'tiers': tiers,
            'pieces': pieces, 'tile': tile, 'tier': tier, 'sink': sink, 'flatten': level, 'clear': clear,
            'preview': preview}
    return templeserve.build({k: v for k, v in body.items() if v is not None})


TOOLS = [
    ('build_temple', 'Build a stepped temple', {'readOnlyHint': False, 'openWorldHint': False},
     'A stepped temple (a pyramid of terraces: xanmeer, Maya, Aztec) from a kit\'s terrace blocks, each one tile '
     'square (tile, default 256) and one tier tall (tier, default 128), front toward -y: pieces {mid: an edge block, '
     'corner: an outer corner carved on its front and left, stair: a stair up its middle, top: what stands on the top '
     '(a shrine), fill: the top tier\'s middle (default mid)} by editor ID. base: tiles across the bottom tier (odd; '
     '7 a temple, 11-15 a great one); tiers: how many (default as many as fit). Each tier is a ring one tile in, so '
     'there is a walk round every tier; one flight of stairs up the front faces `facing` (0 north, 90 east, 180 '
     'south). Stands at x, y in an outdoor place, the ground levelled first (level), trees and rocks inside taken away '
     '(clear); sink: how far the bottom tier stands in the ground (16). preview: what it would be, nothing changed. '
     'One Undo.',
     {'place': S_, 'x': N_, 'y': N_, 'facing': N_, 'base': N_, 'tiers': N_, 'tile': N_, 'tier': N_, 'sink': N_,
      'pieces': {'type': 'object', 'description': '{mid, corner, stair, top?, fill?}: editor IDs'},
      'world': S_, 'level': B_, 'clear': B_, 'preview': B_},
     ['place', 'x', 'y', 'pieces']),
    ('new_building', 'Build a new shack', {'readOnlyHint': False, 'openWorldHint': False},
     'A new shack in the style learnt from the game\'s shacks (Skyforge\'s Prefabs › Buildings › New), checked closed '
     '(walls all round, roof over every frame) before it\'s placed, standing on the ground at x, y in an outdoor place '
     '(place: an outdoor cell\'s key from find_places), its front facing `facing` (0 north, 90 east, 180 south), the '
     'ground levelled under it first (refused where that would move a road) and trees and rocks inside its footprint '
     'taken away. rows: '
     'frames across (1, or 3 to 6), cols: frames along (1-2 for one row; 2-10 otherwise). wing (an L): {rows: 1 or 3, '
     'cols, at: "start" | "end"}, off the back. walls: {"column,row,side": "plain" | "window" | "door"} (the answer '
     'lists every wall\'s id and kind). door: front | back | left | right (an open doorway); snow; seed: another of the '
     'same size. One Undo.',
     {'place': S_, 'x': N_, 'y': N_, 'facing': N_, 'rows': N_, 'cols': N_,
      'wing': {'type': 'object', 'description': '{rows: 1 or 3, cols, at: "start" | "end"}'},
      'walls': {'type': 'object', 'description': '{wall id: plain | window | door}'},
      'door': S_, 'snow': B_, 'seed': N_, 'world': S_,
      'level': dict(B_, description='Level the ground under it first (default yes).'), 'allow_road': B_,
      'clear': dict(B_, description='Take away trees, bushes and rocks inside its footprint (default yes).')},
     ['place', 'x', 'y']),
    ('build_homestead', 'Build a Hearthfire homestead', {'readOnlyHint': False, 'openWorldHint': False},
     'Hearthfire\'s homestead as the game builds it (its own building rules): the small house, with hall: the '
     'two-storey main hall, and west / north / east: porch | longhouse | tower. Stands on the ground at x, y in an '
     'outdoor place, its front facing `facing` (0 north, 90 east, 180 south), the ground levelled under it and trees and '
     'rocks inside its footprint taken away first. inside (default yes): its interior, the '
     'doors leading in; furnished: every room\'s furniture; cellar (with the hall): the cellar under it. extras: names '
     'from Stables, Garden, Animal pen, Smelter, Workbench, Grindstone, Grain mill, each laid on the ground. One Undo. '
     'Needs Hearthfire in the load order.',
     {'place': S_, 'x': N_, 'y': N_, 'facing': N_, 'hall': B_, 'west': S_, 'north': S_, 'east': S_, 'inside': B_,
      'furnished': B_, 'cellar': B_, 'extras': {'type': 'array', 'items': S_}, 'name': S_, 'world': S_,
      'level': dict(B_, description='Level the ground under it first (default yes).'), 'allow_road': B_,
      'clear': dict(B_, description='Take away trees, bushes and rocks inside its footprint (default yes).')},
     ['place', 'x', 'y']),
]
NOLOCK = {'new_building', 'build_homestead', 'build_temple'}      # (they wait on the styles being learnt, and take the lock themselves)
FUNCS = {t[0]: globals()['x_' + t[0]] for t in TOOLS}
