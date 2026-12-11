"""The server's side of New town (townlearn.py learns, town.py lays out) and Populate (populate.py): learning as its
own low-priority process, once a load order (cache/townlearn-<hash>.json); the kits a town can be built from; a
layout worked out outside the server's lock (preview: nothing changes); Make: the ground, the buildings, their doors
linked both ways to new interiors (each a copy of the look and the walls of one of the game's interiors behind that
building, furnished with Furnish this room), the yards and streets, the land's trees taken away, optionally a navmesh,
all as one Undo. Routes are added to landserve's (GET in the lock, FREE before it)."""
import json
import math
import os
import struct
import subprocess
import sys

import home
import hostos
import landlearn
import landserve
import town
import townkit
import townlearn

S = None
_LEARN = {'proc': None, 'data': None, 'name': None, 'last': None}
_SHAPES = {'gd': None, 'cache': {}}
RADIUS = {'hamlet': 2, 'village': 2, 'town': 3}     # (cells round the middle a town's area takes)


def bind(server):
    global S
    S = server
    landserve.GET.update(GET)
    landserve.FREE.update(FREE)


def _skip():
    return S.ACTIVE or S.NEW_NAME


def _files():
    folder = os.path.join(home.HOME, 'cache')
    return folder, os.path.join(folder, 'townlearn-job.json'), os.path.join(folder, 'townlearn-status.json')


def learn_status(q=None):
    folder, _job, status = _files()
    if os.path.isfile(os.path.join(folder, townlearn.cache_name(S.GD, _skip()))):
        return {'state': 'ready'}
    p = _LEARN['proc']
    if p is None:
        return {'state': 'none'}
    try:
        with open(status, encoding='utf-8') as fh:
            st = json.load(fh)
    except (OSError, ValueError):
        st = dict(_LEARN.get('last') or {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'})
    _LEARN['last'] = st
    if p.poll() is not None and st.get('state') == 'running':
        st = {'state': 'error', 'error': 'Learning stopped (code %s).' % p.returncode}
    return st


def learn_start(body=None):
    st = learn_status()
    if st['state'] == 'ready' or (st['state'] == 'running' and _LEARN['proc'] is not None and _LEARN['proc'].poll() is None):
        return st
    hostos.need_memory('towns', "Learning the game's towns")         # (measured needs: hostos.NEEDS_MB)
    folder, job, status = _files()
    os.makedirs(folder, exist_ok=True)
    lo = getattr(S, 'LOADOUT', None)
    home.write_json(job, {'data': S.GD.data_dir, 'plugins': [x.path for x in S.GD.plugins], 'skip': _skip(),
                          'mo2': lo.spec() if lo else None, 'out': folder, 'status': status,
                          'limit': (body or {}).get('limit')})
    if os.path.isfile(status):
        os.remove(status)
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
    _LEARN['last'] = None
    _LEARN['proc'] = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'townlearn.py'), job],
                                      creationflags=flags, stdout=subprocess.DEVNULL,
                                      stderr=open(os.path.join(folder, 'townlearn-log.txt'), 'w'))
    return {'state': 'running', 'done': 0, 'total': 0, 'what': 'Starting'}


def learnt():
    """What was learnt (read once a load order), or None."""
    name = townlearn.cache_name(S.GD, _skip())
    if _LEARN['name'] != name:
        _LEARN['data'] = townlearn.cached(S.GD, os.path.join(home.HOME, 'cache'), _skip())
        _LEARN['name'] = name if _LEARN['data'] is not None else None
    return _LEARN['data']


# ---------- town kits of one's own (townkit.py) ----------
_OWN = {'gd': None, 'files': None, 'kits': {}}


def own_kits():
    """{kit id: learnt-shaped kit} of every kit file found (read again when a file changes)."""
    gd = S.GD
    files = townkit.find(gd.data_dir, getattr(gd, 'view', None), home.HOME)
    stamp = {k: (p, os.path.getmtime(p)) for k, p in files.items() if os.path.isfile(p)}
    if _OWN['gd'] is not gd or _OWN['files'] != stamp:
        kits = {}
        for kid, (path, _t) in stamp.items():
            try:
                kits[kid] = dict(townkit.learnt_of(kid, townkit.load(path), S.layoutserve._record, S._obnd), path=path)
            except (ValueError, OSError) as e:
                kits[kid] = {'models': {}, 'towns': [], 'streets': {}, 'label': kid, 'missing': [], 'error': str(e),
                             'path': path}
        _OWN.update(gd=gd, files=stamp, kits=kits)
    return _OWN['kits']


def _own_kit_list():
    out = []
    for kid, K in own_kits().items():
        got = town.kits(K, _have)
        if got:
            out += [dict(k, missing=K['missing'][:20]) for k in got]
        else:
            out.append({'id': kid, 'label': K['label'], 'models': 0, 'own': True, 'missing': K['missing'][:20],
                        'error': K.get('error') or 'none of its buildings is loaded'})
    return out


def _have(k):
    try:
        return S.GD.from_key(k) in S.GD.forms
    except (KeyError, ValueError):
        return False


def status(q=None):
    """GET /api/town: {state, kits, sizes, looks, snowy (the place looks like snow country)}."""
    st = learn_status()
    own = _own_kit_list()
    if st['state'] != 'ready' or learnt() is None:
        if own:             # (kits of one's own need no learning: offered while the game's are being learnt)
            return dict(st, kits=own, own_ready=True, sizes=list(town.SIZES), densities=list(town.DENSITY),
                        clutters=list(town.CLUTTER))
        return st
    out = {'state': 'ready', 'kits': own + town.kits(learnt(), _have), 'sizes': list(town.SIZES),
           'densities': list(town.DENSITY), 'clutters': list(town.CLUTTER)}
    if q and q.get('world') and q.get('x') is not None:
        out['snowy'] = _snowy(q['world'], float(q['x']), float(q['y']))
    return out


def _snowy(world, x, y):
    try:
        r = landserve.region_here(world, int(x // 4096), int(y // 4096))
        got = landserve.learnt()
        return bool(r and got and 'snow' in got['regions'][r]['edid'].lower())
    except Exception:
        return False


# ---------- the layout ----------

def _helpers():
    GD = S.GD
    if _SHAPES['gd'] is not GD:
        _SHAPES.update(gd=GD, cache={})
    cache = _SHAPES['cache']

    def model(k):
        try:
            return GD.describe(S._base_fid(k))[3]
        except (KeyError, ValueError):
            return ''

    def shape(k):
        m = model(k)
        return landlearn.model_shape(GD, m, cache) if m else None

    def type_of(k):
        try:
            return GD.describe(S._base_fid(k))[0]
        except (KeyError, ValueError):
            return ''

    def edid_of(k):
        try:
            return GD.edid(S._base_fid(k))
        except (KeyError, ValueError):
            return ''
    def plan_of(k):
        # (the model's plan squares within landserve.FOOT_HIGH of its lowest point: walls and porch, not eaves)
        m = landlearn._norm(model(k))
        got = landserve._plan(m) if m else None
        if not got:
            return None
        lo = min(z for _x, _y, z, _h in got)
        return [(x, y) for x, y, z, _h in got if z <= lo + landserve.FOOT_HIGH]
    return S._obnd, shape, _have, type_of, edid_of, plan_of


def _rect(at, size, streets=None):
    if streets:
        # (drawn streets: the cells they cross and one more round them, for the buildings standing back from them)
        xs = [p[0] for line in streets for p in line]
        ys = [p[1] for line in streets for p in line]
        x0, y0, x1, y1 = int(min(xs) // 4096) - 1, int(min(ys) // 4096) - 1, int(max(xs) // 4096) + 1, int(max(ys) // 4096) + 1
        if x1 - x0 >= MAX_CELLS or y1 - y0 >= MAX_CELLS:
            raise ValueError('That street is too long for one town: keep it within %d cells (about %d metres).'
                             % (MAX_CELLS - 2, (MAX_CELLS - 2) * 4096 * 0.0142875))
        return x0, y0, x1, y1
    r = RADIUS.get(size, 2)
    cx, cy = int(at[0] // 4096), int(at[1] // 4096)
    return cx - r, cy - r, cx + r, cy + r


MAX_CELLS = 12      # (a drawn town's area at most this many cells across, the land card's limit)


def _obstacles(area):
    """What stands there already that a building mustn't stand on (not what grows, which is cleared)."""
    out = []
    for c in area['cells'].values():
        for t in c['things']:
            if t.get('grows') or t.get('state') == 'removed' or t.get('fx') or t.get('actor') or not t.get('model'):
                continue
            ob = S._obnd(t['base']) if t.get('base') else None
            r = 0.5 * math.hypot(ob[3] - ob[0], ob[4] - ob[1]) * (t.get('s') or 1.0) if ob else 64.0
            if t.get('road'):
                r *= 0.5
            out.append((t['p'][0], t['p'][1], min(r, 1200.0)))
    return out


def _opts(body):
    world = body.get('world')
    if not world:
        raise ValueError('New town works outside: open an exterior.')
    kit = body.get('kit') or 'farmhouse'
    if kit.startswith(townkit.PREFIX):
        learnt_ = own_kits().get(kit)
        if learnt_ is None:
            raise ValueError('There is no town kit %s (kit files: Data\\Skyforge\\TownKits\\*.json, or town-kits in '
                             "Skyforge's home folder)." % kit)
        if not town.kits(learnt_, _have):
            raise ValueError('None of the buildings of %s is in the files loaded%s.' % (
                learnt_['label'], (': ' + ', '.join(learnt_['missing'][:6])) if learnt_['missing'] else ''))
    else:
        learnt_ = learnt()
        if learnt_ is None:
            raise ValueError("Skyforge hasn't learnt the game's towns yet.")
        if not any(k['id'] == kit for k in town.kits(learnt_, _have)):
            raise ValueError('Skyforge has not learnt that kit of buildings.')
    opts = {k: body[k] for k in ('kit', 'size', 'density', 'clutter', 'fences', 'look', 'inn', 'smith', 'roads', 'seed')
            if k in body}
    opts['kit'] = kit
    streets = body.get('streets')
    if streets:
        streets = [[[float(p[0]), float(p[1])] for p in line] for line in streets if line and len(line) >= 2]
        if not streets:
            raise ValueError('Draw the street with at least two points.')
        opts['streets'] = streets
        first = town.Road([tuple(p) for p in streets[0]], 1.0)
        body = dict(body, at=list(first.at(first.length / 2)[:2]))
    if body.get('sides') in ('both', 'left', 'right'):
        opts['sides'] = body['sides']
    if isinstance(body.get('edits'), dict):
        opts['edits'] = {k: body['edits'][k] for k in ('drop', 'side', 'other') if k in body['edits']}
    opts['at'] = [float(body['at'][0]), float(body['at'][1])]
    opts['seed'] = int(opts.get('seed', 0))
    if opts.get('look') in (None, 'auto'):
        opts['look'] = 'snow' if _snowy(world, *opts['at']) else 'plain'
    return learnt_, world, opts


def _work(learnt_, world, opts):
    with S._lock:
        stamp = landserve._stamp()
        area = landserve._area(world, _rect(opts['at'], opts.get('size', 'village'), opts.get('streets')), None)
        area['obstacles'] = _obstacles(area)
    if not area['cells']:
        raise ValueError("There's no ground here to build on.")
    got = town.plan(learnt_, area, opts, *_helpers())
    return stamp, area, got


def plan(body):
    """POST /api/town/plan: the layout for a preview (nothing changes): buildings (boxes, doors, roles), roads, the
    things' positions and what they are, the report."""
    learnt_, world, opts = _opts(body)
    _stamp, area, got = _work(learnt_, world, opts)
    return {'buildings': [{k: b[k] for k in ('role', 'box', 'door', 'front', 'edid', 'p', 'n', 'side', 'road')} for b in got['buildings']],
            'roads': got['roads'], 'items': [{'p': it['p'][:2], 'what': it['what']} for it in got['items']],
            'report': got['report'], 'opts': opts,
            'rect': [area['x0'], area['y0'], area['x1'], area['y1']]}


def _cell_for(world, x, y):
    if world.startswith('+C'):
        return '%s|%d,%d' % (world, int(x // 4096), int(y // 4096))
    c = S.GD.grid(S.GD.from_key(world)).get((int(x // 4096), int(y // 4096)))
    return S.GD.key(c) if c is not None else None


def _xtel(fid):
    """A door ref's XTEL as (door form, [x, y, z, rx, ry, rz]) or None."""
    GD = S.GD
    try:
        i, f = GD.ref_fields(GD.cell_refs[GD.ref_cell[fid]][fid])
        v = struct.unpack_from('<I6f', f['XTEL'])
        return GD.to_global(i, v[0]), list(v[1:])
    except Exception:
        return None


def _shell(game_cell):
    """The walls of one of the game's interiors to copy: [(base key, p, s)] of its architecture, inner doors and
    lights; the load door back out (base key, p, the arrival inside as the game has it), and the furnishings'
    spots (where rooms are)."""
    import survey
    GD = S.GD
    fid = GD.from_key(game_cell)
    keep, spots, out_door = [], [], None
    for r in GD.refs(fid):
        if r['base'] not in GD.forms or not r['pos']:
            continue
        entry = GD.cell_refs[fid][r['ref']]
        if entry[1].flags & 0x800:
            continue
        t, _e, _n, m = GD.describe(r['base'])
        m = survey._norm(m)
        p = [float(v) for v in list(r['pos']) + list(r['rot'])]
        if t == 'DOOR':
            if r['leads']:
                x = _xtel(r['ref'])
                outside = x and x[0] in GD.ref_cell and (GD.ref_cell[x[0]] in GD.ext_cells or
                                                         GD.ref_cell[x[0]] in set(GD.world_persistent.values()))
                if outside and out_door is None:
                    back = _xtel(x[0])           # (the outside door's link: where you arrive in here)
                    out_door = (GD.key(r['base']), p, back[1] if back else None)
                continue
            keep.append((GD.key(r['base']), p, r['scale']))
        elif t in survey.ARCH_TYPES and m.startswith(survey.ARCH_FOLDERS):
            keep.append((GD.key(r['base']), p, r['scale']))
        elif t == 'LIGH':
            keep.append((GD.key(r['base']), p, r['scale']))
        elif t == 'FURN':
            spots.append(p[:3])
    return keep, out_door, spots


def _rooms_of(key, spots, arrive, kind, sv):
    """Points to furnish from, one a room: the arrival first, then furnishings' spots on floors not yet counted."""
    import furnish
    import survey
    if S._FURN['geo'] is None or S._FURN['geo'].gd is not S.GD:
        S._FURN['geo'] = survey.Geometry(S.GD)
    things = S.cell(key)['things']
    P = furnish.Plan(things, S._obnd, lambda b: S.GD.describe(S._base_fid(b))[0], sv, S._FURN['geo'], kind, 'normal', 0)
    seen, out = set(), []
    for pt in ([arrive[:3]] if arrive else []) + spots:
        try:
            fl = P.find_floor([pt[0], pt[1], pt[2] + 40])
        except (ValueError, KeyError):
            continue
        ox, oy = P.origin
        cells = {(round((ox + i * furnish.STEP) / 64), round((oy + j * furnish.STEP) / 64), round(h / 64))
                 for (i, j), h in fl.items()} if isinstance(fl, dict) else set()
        if len(cells) < 12 or len(cells & seen) > 0.2 * len(cells):
            continue
        seen |= cells
        out.append([pt[0], pt[1], pt[2] + 40])
        if len(out) >= 5:
            break
    return out


NAMES = {'inn': 'Inn', 'smith': 'Smithy', 'store': 'Store', 'hall': 'Hall', 'house': 'House'}
# A house's trade (12 Dec 2026, the owner in Lilmoth: every house was "Lilmoth House 2" and the same inside "down to
# the same sitting Argonian clipped into the wall"): each house of a town gets its own, which names it and, when the
# kit furnishes by trade, furnishes it.
TRADES = [('fisher', "Fisher's House"), ('netmender', "Net-Mender's House"), ('hunter', "Hunter's Lodge"),
          ('herbalist', "Herbalist's House"), ('elder', "Elder's House"), ('family', 'Family House'),
          ('weaver', "Weaver's House"), ('boatwright', "Boatwright's House"), ('carver', "Carver's House"),
          ('trapper', "Trapper's House"), ('farmer', "Farmer's House"), ('potter', "Potter's House"),
          ('smith', "Smith's House"), ('brewer', "Brewer's House"), ('guard', "Guard's House"),
          ('miner', "Miner's House")]
MORE = {'inn': ['Inn', 'Tavern', 'Rest', 'Alehouse'], 'store': ['Store', 'Trading Post', 'Goods', 'Market Hall'],
        'smith': ['Smithy', 'Forge', 'Anvil'], 'hall': ['Hall', 'Longhouse', 'Meeting Hall']}


def _taken_names():
    """Every interior's name in the load order and the edits (lowercase): a new one never repeats one."""
    GD, ED = S.GD, S.ED
    out = set()
    for c in GD.interiors:
        try:
            n = GD.name(c)
        except Exception:
            n = ''
        if n:
            out.add(n.lower())
    out |= {(pl.get('name') or '').lower() for pl in ED.places.values() if isinstance(pl, dict)}
    out |= {(ci.get('name') or '').lower() for ci in ED.cellinfo.values() if isinstance(ci, dict)}
    return out


def house_name(town_name, role, trade, taken, names=None):
    """A house's name of its own: a trade's ("The Fisher's House") for a house, the town's inn/store/smithy/hall
    ("Lilmoth Inn", then "Lilmoth Tavern"…) for the rest; never one in taken (lowercase names), which it joins."""
    if role in ('house', 'shrine', None) or role not in MORE:
        label = (names or {}).get(trade) or dict(TRADES).get(trade) or 'House'
        tries = ['The %s' % label, '%s %s' % (town_name, label)] + ['The %s %s' % (w, label) for w in
                                                                    ('Old', 'Low', 'High', 'Far', 'Little', 'East', 'West', 'North', 'South')]
    else:
        tries = ['%s %s' % (town_name, w) for w in MORE[role]] + ['The %s %s' % (w, MORE[role][0]) for w in
                                                                 ('Old', 'Low', 'High', 'Far', 'Little')]
    for n in tries:
        if n.lower() not in taken:
            taken.add(n.lower())
            return n
    n, i = tries[0], 2
    while ('%s %d' % (n, i)).lower() in taken:
        i += 1
    taken.add(('%s %d' % (n, i)).lower())
    return '%s %d' % (n, i)


def _turned_furnishing(pieces, shell, door_xy, arrive_xy, rng, box=None):
    """A kit inside's furnishing turned round the room's middle (0, 0) a different way for each house (seeded), each
    piece kept clear of the door and the way in (CLEAR); pieces the turn would put there are left out (one in five at
    most, else the next turn drawn). A room that
    isn't round (its box more than 15% longer one way) turns only by a half turn."""
    CLEAR = 170.0
    room, furn = list(pieces[:shell]), list(pieces[shell:])
    if not furn:
        return room
    round_ = True
    if box:
        w, h = box[1][0] - box[0][0], box[1][1] - box[0][1]
        round_ = abs(w - h) <= 0.15 * max(w, h, 1.0)
    angles = [0, 60, 120, 180, 240, 300] if round_ else [0, 180]
    rng.shuffle(angles)
    best = None
    for a in angles:
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        out, lost = [], 0
        for p in furn:
            base, x, y, z, rx, ry, rz, sc = p
            nx, ny = x * c + y * s, -x * s + y * c       # (turned clockwise seen from above, as the game turns)
            if min(math.hypot(nx - door_xy[0], ny - door_xy[1]), math.hypot(nx - arrive_xy[0], ny - arrive_xy[1])) < CLEAR \
                    and math.hypot(x, y) > 60:
                lost += 1
                continue
            out.append((base, nx, ny, z, rx, ry, rz + math.radians(a), sc))
        if best is None or lost < best[0]:
            best = (lost, out)
        if lost <= max(1, len(furn) // 5):     # (the first turn drawn that keeps most of it: houses differ)
            best = (lost, out)
            break
    return room + best[1]


def make(body):
    """POST /api/town: Make (one Undo). {name, inside: furnished | shells | none, navmesh, …the layout's options}."""
    learnt_, world, opts = _opts(body)
    stamp, area, got = _work(learnt_, world, opts)
    GD, ED = S.GD, S.ED
    name = (body.get('name') or '').strip() or 'New Town'
    inside = body.get('inside', 'furnished')
    with S._lock:
        if landserve._stamp() != stamp:             # (something changed while it was worked out: again, as it is now)
            area = landserve._area(world, _rect(opts['at'], opts.get('size', 'village'), opts.get('streets')), None)
            area['obstacles'] = _obstacles(area)
            got = town.plan(learnt_, area, opts, *_helpers())
        n0 = len(ED.undo)
        changes = {}
        for xy, L in got['cells'].items():
            changes['#' + area['cells'][xy]['cell']] = L
        for m in got['moves']:
            changes[m['key']] = dict(S._ref_state(m['key']), p=m['p'])
        for k in got['remove']:
            changes[k] = None if k.startswith('+') else dict(S._ref_state(k), removed=True)

        def put(base, p, s=1.0, cell=None):
            c = cell or _cell_for(world, p[0], p[1])
            if c is None:
                return None
            k = ED.new_key()
            changes[k] = {'base': base, 'cell': c, 'p': [float(v) for v in p], 's': float(s)}
            return k
        sv = S.survey_data()
        tid = None
        counts = {}
        interiors = []
        taken = _taken_names()
        trades_used = set()
        for B in got['buildings']:
            bk = put(B['base'], B['p'])
            dk = put(B['door']['base'], B['door']['p'])
            if bk is None or dk is None:
                continue
            counts[B['role']] = counts.get(B['role'], 0) + 1
            if inside == 'none' or not B['interiors']:
                continue
            rng = __import__('random').Random(opts['seed'] * 31 + len(interiors))
            game_cell = rng.choice(B['interiors'])
            own_in = (learnt_['models'].get(B['base']) or {}).get('inside') if game_cell == 'own' else None
            # (this house's trade: its own among the town's, which names it and may furnish it)
            kit_trades = (own_in or {}).get('trades') or {}
            pool = sorted(kit_trades) if kit_trades else [t for t, _n in TRADES]
            left = [t for t in pool if t not in trades_used] or pool
            trade = rng.choice(left)
            trades_used.add(trade)
            if own_in:
                # (a kit of one's own: its own inside, the look of its "like" cell; never a copy of the house before:
                # the trade's furnishing, else the kit's turned a different way; one of its looks)
                shell = int(own_in.get('shell') or 1)
                d = own_in['door']
                if trade in kit_trades:
                    pieces = list(own_in['pieces'][:shell]) + list(kit_trades[trade])
                else:
                    box = None
                    try:
                        ob = S._obnd(own_in['pieces'][0][0]) if own_in['pieces'] else None
                        box = ((ob[0], ob[1]), (ob[3], ob[4])) if ob else None
                    except Exception:
                        box = None
                    pieces = _turned_furnishing(own_in['pieces'], shell, (d[1], d[2]),
                                                (own_in['arrive'][0], own_in['arrive'][1]), rng, box)
                keep = [(p[0], list(p[1:7]), p[7] if len(p) > 7 else 1.0) for p in pieces]
                looks = own_in.get('likes') or [own_in['like']]
                own_in = dict(own_in, like=looks[len(interiors) % len(looks)])
                out_door = (d[0], [d[1], d[2], d[3], 0.0, 0.0, math.radians(d[4])],
                            [own_in['arrive'][0], own_in['arrive'][1], own_in['arrive'][2], 0.0, 0.0,
                             math.radians(own_in['arrive'][3] if len(own_in['arrive']) > 3 else 0.0)])
                spots = []
                game_cell = own_in['like'] or game_cell
            else:
                keep, out_door, spots = _shell(game_cell)
            if not out_door:
                continue
            pk = ED.new_place_key()
            tid = tid or 'T' + pk[2:]
            # (a name of its own: never one another interior has, in this town or the load order)
            pname = house_name(name, B['role'], trade, taken, (own_in or {}).get('names') if own_in else None)
            kind = ((sv or {}).get('places', {}).get(game_cell) or {}).get('kind') or (S._cell_kind(game_cell, sv) if sv else None)
            changes[pk] = {'kind': 'interior', 'edid': S.edid_from(pname), 'name': pname, 'like': game_cell,
                           'town': {'id': tid, 'name': name, 'role': B['role'], 'kind': kind, 'door': dk, 'trade': trade,
                                    'auto_name': True,
                                    'world': world, 'at': opts['at'], 'from': game_cell, 'building': B['base']}}
            # (edid_from looks at places already made: this one must count for the next)
            ED.places[pk] = changes[pk]
            for base, p, s in keep:
                if _have(base):
                    put(base, p, s, pk)
            ik = put(out_door[0], out_door[1], 1.0, pk)
            arrive_in = out_door[2] or [out_door[1][0], out_door[1][1], out_door[1][2], 0.0, 0.0, 0.0]
            fx, fy = B['front'][0], B['front'][1]
            heading = math.atan2(fx - B['door']['p'][0], fy - B['door']['p'][1]) % (2 * math.pi)
            changes[dk]['tel'] = {'door': ik, 'p': [float(v) for v in arrive_in]}
            changes[ik]['tel'] = {'door': dk, 'p': [fx, fy, B['front'][2], 0.0, 0.0, round(heading, 5)]}
            ox, oy = arrive_in[0] - out_door[1][0], arrive_in[1] - out_door[1][1]
            ln = math.hypot(ox, oy) or 1.0             # (a step further in: a door's way is kept clear)
            interiors.append((pk, spots, [arrive_in[0] + ox / ln * 160, arrive_in[1] + oy / ln * 160, arrive_in[2]], kind))
        for pk, _s, _a, _k in interiors:
            ED.places.pop(pk, None)         # (put back by apply, with its undo)
        for it in got['items']:
            put(it['base'], it['p'], it.get('s', 1.0))
        label = 'New town: %s (%d buildings)' % (name, len(got['buildings']))
        got['report']['navmesh_moved'] = S.nav_follow_ground(changes)
        ED.apply(label, changes)
        furnished, fails = 0, []
        if inside == 'furnished' and sv is not None:
            for pk, spots, arrive, kind in interiors:
                if not kind:
                    continue
                for pt in _rooms_of(pk, spots, arrive, kind, sv):
                    try:
                        S.furnish_room({'cell': pk, 'point': pt, 'kind': kind, 'fullness': 'normal',
                                        'seed': opts['seed'] + furnished})
                        furnished += 1
                    except (ValueError, KeyError) as e:
                        fails.append(str(e))
        nav = None
        if body.get('navmesh'):
            nav = {}
            try:
                c = _cell_for(world, *opts['at'])
                r = S.navmesh_generate({'cell': c, 'around': True, 'replace': True})
                nav['outside'] = r.get('stats') or r.get('why') or 'previewed'
            except (ValueError, KeyError) as e:
                nav['outside'] = str(e)
            for pk, _s, _a, _k in interiors:
                try:
                    S.navmesh_generate({'cell': pk})
                except (ValueError, KeyError):
                    pass
        ED.merge_last(len(ED.undo) - n0, label)
        S.keep_recovery()
        rep = dict(got['report'], interiors=len(interiors), rooms_furnished=furnished, navmesh=nav)
        return {'report': rep, 'label': label, 'edits': ED.summary(), 'town': tid,
                'interiors': [pk for pk, _s, _a, _k in interiors]}


def towns_here(q):
    """GET /api/town/here?world=&x=&y=: the towns made with New town whose middle is within 3 cells (for Populate)."""
    out = {}
    x, y = float(q.get('x', 0)), float(q.get('y', 0))
    for k, pl in S.ED.places.items():
        t = pl.get('town') if isinstance(pl, dict) else None
        if not t or (q.get('world') and t.get('world') != q['world']):
            continue
        if math.hypot(t['at'][0] - x, t['at'][1] - y) > 3 * 4096:
            continue
        T = out.setdefault(t['id'], {'id': t['id'], 'name': t['name'], 'places': []})
        T['places'].append(k)
    return {'towns': list(out.values())}


def _populate(fn):
    def run(body):
        import populate
        populate.S = S
        return getattr(populate, fn)(body)
    return run


def _populate_get(fn):
    def run(q):
        import populate
        populate.S = S
        return getattr(populate, fn)(q)
    return run


GET = {'/api/town': status, '/api/town/learn': learn_status, '/api/town/here': towns_here,
       '/api/populate': _populate_get('status')}
FREE = {'/api/town/learn': learn_start, '/api/town/plan': plan, '/api/town': make,
        '/api/populate': _populate('make')}
