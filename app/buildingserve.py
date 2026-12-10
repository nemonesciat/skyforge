"""The game's buildings as prefabs (the Prefabs window's Buildings tab; docs/building-builder.md part 1).

Measured 10 Dec 2026 over Skyrim and its DLC: most town buildings outside are ONE model each (Whiterun's, Riften's,
Solitude's, Windhelm's, Markarth's houses; the farmhouses), 370 building-sized ones, 205 of them with a load door at
them. catalogue() lists them once a load (in a thread, ~5 s): every exterior placement of a STAT or SCOL under
architecture\\ at least 200 x 200 x 250 (townlearn's house size; walls, roads, platforms and clutter left out by
their editor IDs), by style (the folder under architecture\\), with how often the game places it, whether a load
door stands at it (within DOOR_REACH of its box) and the interiors that door leads to.

A building is placed as the game has it: the building and what the game built onto it (porch, stairs, chimney: the
same choice build_outside makes, exteriorserve._attached), and its door, unlinked. Its items are in the building's
own frame, x, y round the middle, z over the ground at its door (the game's foundations go below the ground).

GET /api/buildings                      {state, styles, buildings}: state 'learning' while being listed
GET /api/building?key=&only=            the items to place (only: the building alone, no door or attached pieces)
GET /api/buildstyles                    the kit styles learnt from the game (buildlearn.py, part 2)
POST /api/building/inside {door, inside?, name?, furnish?, merge?}
                                        a new interior from the game interior the building's door leads to (inside:
                                        another one), its door and the placed one linked; merge: into the Undo step
                                        before (the placing), so place + inside is one Undo
build_outside (POST /api/exterior) takes building= too: exteriorserve asks outside(key) here."""
import struct
import threading

import exteriorserve as XS
from dressserve import turned, _local

S = None
_CAT = {'gd': None, 'cat': None, 'state': 'none', 'error': ''}
_LOCK = threading.Lock()

MIN_W, MIN_H = 200, 250
DOOR_REACH = 80.0
SKIP = ('wall', 'road', 'street', 'plat', 'base', 'ground', 'terrain', 'land', 'cliff', 'rock', 'bridge', 'dock',
        'stair', 'step', 'gate', 'fence', 'scaffold', 'clutter', 'lod', 'canal', 'pier', 'walkway', 'rubble', 'ruin',
        'cloud', 'byoh', 'destroyed', 'debris', 'marker')
LABELS = {'whiterun': 'Whiterun', 'riften': 'Riften', 'solitude': 'Solitude', 'windhelm': 'Windhelm',
          'markarth': 'Markarth', 'farmhouse': 'Farmhouse', 'winterhold': 'Winterhold', 'orclonghouse': 'Orc longhouse',
          'ravenrock': 'Raven Rock', 'skaalvillage': 'Skaal village', 'telvannitower': 'Telvanni',
          'dawnguard': 'Dawnguard castle', 'shackkit': 'Shack', 'highhrothgar': 'High Hrothgar',
          'falmerhuts': 'Falmer huts', 'falmer hut': 'Falmer huts', 'riekling': 'Riekling', 'tents': 'Tents',
          'sovengarde': 'Sovngarde', 'skyhaventemple': 'Sky Haven', 'thirsk': 'Thirsk', 'snowelfruins': 'Snow elf ruins'}
ORDER = ('whiterun', 'riften', 'solitude', 'windhelm', 'markarth', 'farmhouse', 'winterhold', 'orclonghouse',
         'ravenrock', 'skaalvillage', 'telvannitower', 'dawnguard')
SIZES = (('small', 900), ('medium', 1600), ('large', 10 ** 9))      # (by the longer side)


def bind(server):
    global S
    S = server


def style_of(model):
    """(style id, label) of a model path under architecture\\ (the DLC's too), else None."""
    p = (model or '').lower().replace('/', '\\').lstrip('\\').split('\\')
    if p and p[0] == 'meshes':
        p = p[1:]
    if p and p[0] in ('dlc01', 'dlc02'):
        p = p[1:]
    if len(p) < 3 or p[0] != 'architecture':
        return None
    sid = 'falmerhuts' if p[1] == 'falmer hut' else p[1]
    return sid, LABELS.get(sid, p[1].replace('_', ' ').title())


def _size_class(w, d):
    m = max(w, d)
    return next(n for n, top in SIZES if m <= top)


def catalogue(gd):
    """Every building of the game outside: {key: entry} (entry's '_ex': the placement to copy, a door's first)."""
    seen = set()
    doors = {}              # cell -> [(door ref, pos)]
    cands = []
    desc = {}

    def info(fid):
        if fid not in desc:
            try:
                t, e, n, m = gd.describe(fid)
                ob = gd.fields(fid).get('OBND')
                box = struct.unpack('<6h', ob) if ob and len(ob) == 12 else None
            except (KeyError, ValueError, IndexError, struct.error):
                t, e, n, m, box = '', '', '', '', None
            desc[fid] = (t, e, n, m, box)
        return desc[fid]
    for cell, world in gd.ext_cells.items():
        for r in gd.refs(cell):
            if r['base'] is None or not r['pos'] or not r['rot'] or r['ref'] in seen:
                continue
            seen.add(r['ref'])
            t, e, n, m, box = info(r['base'])
            if t == 'DOOR' and r['leads']:
                doors.setdefault(cell, []).append((r['ref'], r['pos']))
                continue
            if t not in ('STAT', 'SCOL') or not box or not m:
                continue
            st = style_of(m)
            if not st:
                continue
            w, d, h = box[3] - box[0], box[4] - box[1], box[5] - box[2]
            low = e.lower()
            if w < MIN_W or d < MIN_H - 50 or h < MIN_H or any(x in low for x in SKIP):
                continue
            if r['parent'] and r['parent'][1]:
                continue                        # (shown only until something else goes)
            cands.append((cell, world, r, st))
    cat = {}
    for cell, world, r, st in cands:
        t, e, n, m, box = info(r['base'])
        key = gd.key(r['base'])
        ent = cat.get(key)
        if ent is None:
            w, d, h = box[3] - box[0], box[4] - box[1], box[5] - box[2]
            ent = cat[key] = {'key': key, 'edid': e, 'name': n or '', 'style': st[0], 'label': st[1],
                              'size': [w, d, h], 'cls': _size_class(w, d), 'placed': 0, 'door': False, 'inside': [],
                              'model': gd.model_path(t, m), 'plugin': gd.names[gd.forms[r['base']][0]], '_ex': None}
        ent['placed'] += 1
        s = r['scale'] or 1.0
        got = None
        for dref, dp in doors.get(cell, ()):
            if not (r['pos'][2] + box[2] * s - 200 <= dp[2] <= r['pos'][2] + box[5] * s + 200):
                continue
            if XS._dist_to_box(box, r['pos'], s, r['rot'][2], dp[0], dp[1]) <= DOOR_REACH:
                got = (dref, cell)
                break
        if got:
            ent['door'] = True
            inside = _leads_to(gd, got[1], got[0])
            if inside is not None and len(ent['inside']) < 4 and all(x['cell'] != gd.key(inside) for x in ent['inside']):
                ent['inside'].append({'cell': gd.key(inside), 'edid': gd.edid(inside), 'name': gd.name(inside) or ''})
        if ent['_ex'] is None or (got and ent['_ex'][3] is None):
            ent['_ex'] = (cell, world, r, got[0] if got else None)
    # (snow twins: the same editor ID with 'Snow' in it)
    by = {}
    for ent in cat.values():
        by.setdefault((ent['style'], ent['edid'].lower().replace('snow', '')), []).append(ent)
    for group in by.values():
        snow = [x for x in group if 'snow' in x['edid'].lower()]
        plain = [x for x in group if 'snow' not in x['edid'].lower()]
        if len(snow) == 1 and len(plain) == 1:
            plain[0]['snow'], snow[0]['plain'] = snow[0]['key'], plain[0]['key']
    return cat


def _leads_to(gd, cell, dref):
    """The interior a load door leads to, or None."""
    entry = gd.cell_refs.get(cell, {}).get(dref)
    if entry is None:
        pc = gd.world_persistent.get(gd.ext_cells.get(cell))
        entry = gd.cell_refs.get(pc, {}).get(dref)
    if entry is None:
        return None
    i, f = gd.ref_fields(entry)
    x = f.get('XTEL')
    if not x or len(x) < 4:
        return None
    other = gd.to_global(i, struct.unpack_from('<I', x)[0])
    oc = gd.ref_cell.get(other)
    return oc if oc is not None and oc in gd.interiors else None


def _catalogue(wait=False):
    """The buildings for the load order now; None while they're being listed (started here if need be)."""
    gd = S.GD
    with _LOCK:
        if _CAT['gd'] is gd and (_CAT['cat'] is not None or _CAT['state'] == 'learning'):
            started = None
        else:
            _CAT.update(gd=gd, cat=None, state='learning', error='')
            started = threading.Event()
    if started is not None:
        def work():
            try:
                cat = catalogue(gd)
                with _LOCK:
                    if _CAT['gd'] is gd:
                        _CAT.update(cat=cat, state='ready')
            except Exception as e:      # noqa: BLE001  (said on the tab, asked again on the next visit)
                with _LOCK:
                    if _CAT['gd'] is gd:
                        _CAT.update(state='error', error=str(e) or type(e).__name__, gd=None)
            started.set()
        th = threading.Thread(target=work, daemon=True, name='buildings')
        th.start()
        if wait:
            th.join()
    elif wait:
        while _CAT['state'] == 'learning' and _CAT['gd'] is gd:
            threading.Event().wait(0.1)
    return _CAT['cat'] if _CAT['gd'] is gd else None


def _public(ent):
    return {k: v for k, v in ent.items() if not k.startswith('_')}


def listing(q=None):
    """GET /api/buildings: {state, styles: [{id, label, n, doors}], buildings}, the styles in ORDER then by count."""
    q = q or {}
    cat = _catalogue(wait=bool(q.get('wait')))
    if cat is None:
        if _CAT['state'] == 'error':
            return {'state': 'error', 'error': "Listing the game's buildings failed: " + _CAT['error']}
        return {'state': 'learning'}
    blds = sorted(cat.values(), key=lambda e: (e['style'], not e['door'], -e['placed'], e['edid'].lower()))
    styles = {}
    for e in blds:
        st = styles.setdefault(e['style'], {'id': e['style'], 'label': e['label'], 'n': 0, 'doors': 0})
        st['n'] += 1
        st['doors'] += e['door']
    order = sorted(styles.values(), key=lambda s: (ORDER.index(s['id']) if s['id'] in ORDER else len(ORDER),
                                                   -s['doors'], s['label']))
    return {'state': 'ready', 'styles': order, 'buildings': [_public(e) for e in blds]}


def find(key):
    """A building's entry by its record key or editor ID."""
    cat = _catalogue(wait=True)
    if not cat:
        raise ValueError("The game's buildings couldn't be listed: " + (_CAT['error'] or 'nothing loaded'))
    k = str(key or '').strip()
    ent = cat.get(k) or next((e for e in cat.values() if e['edid'].lower() == k.lower()), None)
    if ent is None:
        raise ValueError('%s is none of the game\'s buildings: list_buildings (or the Prefabs window\'s Buildings tab) '
                         'gives their keys.' % k)
    return ent


def _gather(ent, only=False):
    """(building ref, its box, scale, world, chosen [(ref, box, model)], door ref fid or None) for an entry's example."""
    cell, world, r, dref = ent['_ex']
    box = XS._obnd(r['base'])
    s = r['scale'] or 1.0
    dp = r['pos']
    if dref is not None:
        dp = XS._ref_at(_cell_holding(cell, dref, world), dref)[1]
    if only:
        return r, box, s, world, [(r, box, XS._model(r['base']))], None
    cands = XS._cands(world, dp, dref)
    if not any(c[0]['ref'] == r['ref'] for c in cands):
        cands.append((r, box, XS._model(r['base'])))
    chosen = XS._attached(cands, r, box, s, dp)
    if not any(c[0]['ref'] == r['ref'] for c in chosen):
        chosen.insert(0, (r, box, XS._model(r['base'])))
    return r, box, s, world, chosen, dref


def _cell_holding(cell, ref, world):
    gd = S.GD
    if ref in gd.cell_refs.get(cell, {}):
        return cell
    return gd.world_persistent.get(world)


def items(key, only=False):
    """GET /api/building?key=&only=: {key, edid, label, items: [{base, edid, type, model, p, s, door?}], door: the
    door's index or None, inside}. Items in the building's frame (z 0 = the ground at its door)."""
    import prefabs
    gd = S.GD
    with S._lock:
        ent = find(key)
        r, box, s, world, chosen, dref = _gather(ent, only)
        rows = [(c[0]['base'], c[0]['pos'], c[0]['rot'], c[0]['scale'] or 1.0, False) for c in chosen]
        if dref is not None:
            dbase, dp, drot, ds = XS._ref_at(_cell_holding(ent['_ex'][0], dref, world), dref)
            rows.append((dbase, dp, drot, ds, True))
            g = XS._ground(gd.key(world), dp[0], dp[1])
            if g is None or abs(dp[2] - g) > 400:
                dbox = XS._obnd(dbase)
                g = dp[2] + (dbox[2] * ds if dbox else 0.0)
        else:
            g = XS._ground(gd.key(world), r['pos'][0], r['pos'][1])
            if g is None or abs(r['pos'][2] - g) > 2000:
                g = r['pos'][2]
        a = r['rot'][2]
        out = []
        xs, ys = [], []
        for base, p, rot, sc, is_door in rows:
            lx, ly = _local(p[0] - r['pos'][0], p[1] - r['pos'][1], a)
            ang = turned(list(rot), -a)
            it = prefabs._item(S, {'base': gd.key(base)}) or {}
            row = {'base': gd.key(base), 'edid': it.get('edid', ''), 'type': it.get('type', ''),
                   'model': it.get('model', ''), 'p': [lx, ly, p[2] - g] + [float(v) for v in ang], 's': sc}
            if is_door:
                row['door'] = True
            out.append(row)
            b = XS._obnd(base)
            if b:
                for cx, cy in XS._corners(b, (lx, ly), sc, ang[2]):
                    xs.append(cx)
                    ys.append(cy)
            else:
                xs.append(lx)
                ys.append(ly)
        mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        for row in out:
            row['p'] = [round(row['p'][0] - mx, 2), round(row['p'][1] - my, 2), round(row['p'][2], 2)] + \
                [round(v, 4) for v in row['p'][3:]]
        door = next((i for i, row in enumerate(out) if row.get('door')), None)
        return {'key': ent['key'], 'edid': ent['edid'], 'label': ent['label'], 'items': out, 'door': door,
                'inside': ent['inside'], 'across': [round(max(xs) - min(xs)), round(max(ys) - min(ys))]}


def outside(key):
    """The building as build_outside builds it (exteriorserve._shape's dict), for POST /api/exterior building=."""
    ent = find(key)
    if not ent['door']:
        raise ValueError('%s has no door in the game: choose one with a door (list_buildings door=true).' % ent['edid'])
    r, box, s, world, chosen, dref = _gather(ent)
    dbase, dp, drot, ds = XS._ref_at(_cell_holding(ent['_ex'][0], dref, world), dref)
    return XS._shape(chosen, (dbase, dp, drot, ds), world, r)


def inside(body):
    """POST /api/building/inside: the inside of a placed building (body door: the placed door's key), or of a
    placed homestead (body homestead: {hall, west, north, east, furnished}, doors: {its door's ref in the game: the
    placed door's key})."""
    import house
    GD, ED = S.GD, S.ED
    if body.get('homestead'):
        return _homestead_inside(body)
    with S._lock:
        door = body['door']
        st = ED.get(door) if hasattr(ED, 'get') else None
        st = st or ED.new.get(door)
        if not st:
            raise ValueError('%s isn\'t a door placed since Save.' % door)
        src_key = body.get('inside')
        if not src_key:
            got = [e for e in (_CAT['cat'] or {}).values() if e['inside'] and e['door']]
            ent = next((e for e in got if body.get('building') in (e['key'], e['edid'])), None)
            if ent is None:
                raise ValueError('Say which game interior to copy (inside: its key), or the building (building: its key).')
            src_key = ent['inside'][0]['cell']
        src = XS._game_cell(src_key)
        idoor_ref, _out, _oc = XS._door_out(src)
        ibase, ip, _irot, _is = XS._ref_at(src, idoor_ref)
        name = (body.get('name') or '').strip() or (GD.name(src) or GD.edid(src))
        n0 = len(ED.undo) - (1 if body.get('merge') else 0)
        key = ED.new_place_key()
        changes = {key: {'kind': 'interior', 'edid': S.edid_from(body.get('edid') or name), 'name': name,
                         'like': GD.key(src), 'house': {'from': GD.key(src)}}}
        idoor = None
        for it in house.pieces(GD, GD.key(src), contents=bool(body.get('furnish', True))):
            k = ED.new_key()
            changes[k] = {'base': it['base'], 'cell': key, 'p': [float(v) for v in it['p']], 's': float(it.get('s', 1.0))}
            if idoor is None and it['base'] == GD.key(ibase) and all(abs(it['p'][i] - ip[i]) < 2 for i in range(3)):
                idoor = k
        bld = next((e['edid'] for e in (_CAT['cat'] or {}).values() if body.get('building') in (e['key'], e['edid'])), '')
        title = ('Place %s with its inside (%s)' % (bld, GD.edid(src)) if bld and body.get('merge')
                 else 'Inside of the building: %s (from %s)' % (name, GD.edid(src)))
        ED.apply(title, changes)
        if idoor is not None:
            S.link_doors({'a': door, 'b': idoor})
        ED.merge_last(len(ED.undo) - n0, title)
        if hasattr(S, 'keep_recovery'):
            S.keep_recovery()
        return {'key': key, 'door': idoor, 'from': GD.edid(src), 'linked': idoor is not None, 'edits': ED.summary()}


def _homestead_inside(body):
    """A placed homestead's inside, as the game would show it with the same rooms built (homestead.build inside):
    a new interior like the homestead's own (its light and look), its pieces, and every placed outside door linked to
    the inside door it leads to in the game. One Undo, with the placing when merge."""
    import homestead
    GD, ED = S.GD, S.ED
    got = styles(wait=True) or {}
    st = next((v for v in got.values() if v.get('kind') == 'sections'), None)
    if not st or not st.get('inside'):
        raise ValueError("This load order has no homestead inside to copy (Hearthfire isn't loaded).")
    h = body['homestead']
    wings = {sd: h[sd] for sd in homestead.SIDES if h.get(sd) in homestead.KINDS}
    o = homestead.build(st, bool(h.get('hall', True)) or bool(wings), wings, inside=True,
                        furnished=h.get('furnished', True) not in (False, 0, '0'),
                        cellar=h.get('cellar') not in (None, False, 0, '0'))
    doors = body.get('doors') or {}
    with S._lock:
        for placed in doors.values():
            if not (ED.new.get(placed) if hasattr(ED, 'new') else None):
                raise ValueError('%s isn\'t a door placed since Save.' % placed)
        src = GD.from_key(st['inside'])
        name = (body.get('name') or '').strip() or 'Homestead'
        n0 = len(ED.undo) - (1 if body.get('merge') else 0)
        key = ED.new_place_key()
        changes = {key: {'kind': 'interior', 'edid': S.edid_from(body.get('edid') or name), 'name': name,
                         'like': st['inside'], 'house': {'from': st['inside']}}}
        made = {}
        for it in o['inside']:
            k = ED.new_key()
            changes[k] = {'base': it['base'], 'cell': key, 'p': [float(v) for v in it['p']], 's': float(it.get('s', 1.0))}
            made[it['ref']] = k
        cellar_key = None
        if o.get('cellar'):
            # (the cellar: an interior of its own, like the game's, reached by the hall's trapdoor)
            cellar_key = ED.new_place_key()
            changes[cellar_key] = {'kind': 'interior', 'edid': S.edid_from((body.get('edid') or name) + ' Cellar'),
                                   'name': name + ' cellar', 'like': st['cellar'], 'house': {'from': st['cellar']}}
            for it in o['cellar']:
                k = ED.new_key()
                changes[k] = {'base': it['base'], 'cell': cellar_key, 'p': [float(v) for v in it['p']],
                              's': float(it.get('s', 1.0))}
                made[it['ref']] = k
        title = 'Place %s with its inside' % name if body.get('merge') else 'Inside of %s' % name
        ED.apply(title, changes)
        tel = {it['ref']: it.get('tel') for it in o['items'] if it.get('door')}
        linked = 0
        for ref, placed in doors.items():
            other = made.get(tel.get(ref))
            if other:
                S.link_doors({'a': placed, 'b': other})
                linked += 1
        # (doors between the pieces made here: the hall's trapdoor and the cellar's, each pair once)
        inner_tel = {it['ref']: it.get('tel') for it in o['inside'] + (o.get('cellar') or []) if it.get('door') and it.get('tel')}
        for ref, to in inner_tel.items():
            if ref < to and ref in made and to in made and inner_tel.get(to) == ref:
                S.link_doors({'a': made[ref], 'b': made[to]})
        ED.merge_last(len(ED.undo) - n0, title)
        if hasattr(S, 'keep_recovery'):
            S.keep_recovery()
        return {'key': key, 'from': GD.edid(src), 'linked': linked, 'doors': len(doors), 'pieces': len(o['inside']),
                'cellar': cellar_key, 'cellar_pieces': len(o.get('cellar') or ()),
                'edits': ED.summary()}


# ---------- kit styles learnt from the game (buildlearn.py; part 2) ----------
_STY = {'gd': None, 'got': None, 'state': 'none', 'error': ''}


def styles(wait=False):
    """The learnt kit styles for the load order now ({kit id: style}), None while being learnt (in a thread, ~8 s,
    kept in cache/buildstyle-<load order>.json)."""
    import os
    import buildlearn
    import home
    gd = S.GD
    skip = S._survey_skip() if hasattr(S, '_survey_skip') else None
    with _LOCK:
        if _STY['gd'] is gd and (_STY['got'] is not None or _STY['state'] == 'learning'):
            th = None
        else:
            _STY.update(gd=gd, got=None, state='learning', error='')
            folder = os.path.join(home.HOME, 'cache')
            got = buildlearn.cached(gd, folder, skip)
            if got is not None:
                _STY.update(got=got['styles'], state='ready')
                th = None
            else:
                def work():
                    try:
                        got = buildlearn.learn(gd, skip_plugin=skip)
                        os.makedirs(folder, exist_ok=True)
                        home.write_json(os.path.join(folder, buildlearn.cache_name(gd, skip)), got)
                        with _LOCK:
                            if _STY['gd'] is gd:
                                _STY.update(got=got['styles'], state='ready')
                    except Exception as e:      # noqa: BLE001  (said where it's asked for; asked again next time)
                        with _LOCK:
                            if _STY['gd'] is gd:
                                _STY.update(state='error', error=str(e) or type(e).__name__, gd=None)
                th = threading.Thread(target=work, daemon=True, name='buildstyles')
                th.start()
    if wait:
        while _STY['state'] == 'learning' and _STY['gd'] is gd:
            threading.Event().wait(0.1)
    return _STY['got'] if _STY['gd'] is gd else None


def _shapes(kid, st):
    """builder.shapes for a style, worked out once a load."""
    import builder
    can = _STY.setdefault('can', {})
    if can.get(kid, (None,))[0] is not S.GD:
        can[kid] = (S.GD, builder.shapes(st))
    return can[kid][1]


def _wings(kid, st):
    """The wings an L can have: {rows, width (main columns it spans)} for each corner of the game's whose wing is a
    size the style builds at some length (a two-row wing has a corner in the game but no closed two-row shack)."""
    import builder
    ok = _shapes(kid, st)
    out = set()
    for j in builder.joins(st):
        if any(builder.can(st, j['rows'], c, ok) for c in (1, 2, 3)):
            out.add((j['rows'], j['span'] // _col_step(st) + 1))
    return [{'rows': r, 'width': w} for r, w in sorted(out)]


def _col_step(st):
    cols = st['gaps'].get('cols') or {'256': 1}
    return int(max(cols, key=lambda k: cols[k]))


def style_list(q=None):
    """GET /api/buildstyles: {state, styles: [{id, label, buildings, closed, sizes, most, check}]}."""
    import builder
    got = styles(wait=bool((q or {}).get('wait')))
    if got is None:
        if _STY['state'] == 'error':
            return {'state': 'error', 'error': 'Learning the building styles failed: ' + _STY['error']}
        return {'state': 'learning'}
    out = []
    for kid, st in got.items():
        if st.get('kind') == 'sections':
            import homestead
            out.append({'id': kid, 'label': st['label'], 'kind': 'sections', 'sides': list(homestead.SIDES),
                        'extras': [{'id': e['id'], 'label': e['label'], 'pieces': len(e['items'])} for e in st.get('extras') or ()],
                        'sections': list(homestead.KINDS), 'example': st.get('example'), 'quest': st.get('quest')})
            continue
        out.append({'id': kid, 'label': st['label'], 'buildings': st['check']['buildings'],
                    'closed': st['check']['closed'], 'sizes': st['sizes'], 'most': list(builder.limits(st)),
                    'check': st['check'], 'can': _shapes(kid, st),
                    'wings': _wings(kid, st)})
    return {'state': 'ready', 'styles': out}


def new_building(q):
    """GET /api/building/new?style=&rows=&cols=&seed=&door=&snow=&open=[&wrows=&wcols=&wat=start|end]: a new building
    of a learnt kit style as prefab items (the building's middle at 0, 0; z 0 its frames' foot), checked before it's
    given. wrows/wcols: an L, a wing that wide and long off the back (+y), at the start (-x) or end of it.
    walls: JSON {panel id: plain | window | door}; the answer's 'panels' lists every wall panel's id, grid cell, side
    and kind, for the page to draw and change."""
    import json
    import builder
    import prefabs
    got = styles(wait=True)
    if not got:
        raise ValueError("The building styles couldn't be learnt: " + (_STY['error'] or 'nothing loaded'))
    sid = q.get('style') or next(iter(got))
    st = got.get(sid) or next((v for v in got.values() if v['label'].lower() == str(sid).lower()), None)
    if st is None:
        raise ValueError('There is no building style %s. The styles: %s.' % (sid, ', '.join(v['label'] for v in got.values())))
    if st.get('kind') == 'sections':
        return _new_homestead(st, q)
    rows, cols = int(q.get('rows', 3)), int(q.get('cols', 3))
    if rows > 12 or cols > 24:
        raise ValueError('That\'s bigger than Skyforge builds (12 rows by 24 columns at most).')
    wing = None
    if q.get('wcols'):
        wing = {'rows': int(q.get('wrows') or 1), 'cols': int(q['wcols']), 'at': 'end' if q.get('wat') == 'end' else 'start'}
        if wing['cols'] > 12:
            raise ValueError('That wing is longer than Skyforge builds (12 at most).')
    walls = None
    if q.get('walls'):
        try:
            walls = json.loads(q['walls']) if isinstance(q['walls'], str) else dict(q['walls'])
        except ValueError:
            raise ValueError('The wall choices weren\'t readable.')
    o = builder.build(st, rows, cols, int(q.get('seed', 0) or 0), door=q.get('door', 'front') or None,
                      snow=q.get('snow') in ('1', 'true', True), closed=q.get('open') not in ('1', 'true', True), wing=wing,
                      walls=walls)
    boxes = {k: tuple(v) for k, v in st['boxes'].items()}
    x0, y0, x1, y1 = builder.footprint(o['pieces'], boxes)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    items = []
    for pc in o['pieces']:
        it = prefabs._item(S, {'base': pc['base']}) or {}
        row = {'base': pc['base'], 'edid': it.get('edid', ''), 'type': it.get('type', ''), 'model': it.get('model', ''),
               'p': [round(pc['p'][0] - mx, 2), round(pc['p'][1] - my, 2), round(pc['p'][2], 2), 0.0, 0.0, pc['p'][5]],
               's': 1.0}
        if pc.get('door'):
            row['door'] = True
        items.append(row)
    most = builder.limits(st)
    return {'style': st['id'], 'label': st['label'], 'rows': rows, 'cols': cols, 'seed': o['seed'], 'items': items,
            'size': [round(x1 - x0), round(y1 - y0)], 'repairs': o.get('repairs'), 'wing': o.get('wing'),
            'panels': [{k: pn[k] for k in ('id', 'c', 'r', 'side', 'kind')} for pn in o.get('panels') or ()],
            'bigger_than_the_game': rows > most[0] or cols > most[1]}


def _new_homestead(st, q):
    """A homestead (homestead.py) as prefab items round its main hall's point, with the rooms asked: hall=1 and
    west/north/east = porch | longhouse | tower."""
    import homestead
    import prefabs
    wings = {side: q[side] for side in homestead.SIDES if q.get(side) in homestead.KINDS}
    hall = q.get('hall') not in ('0', 'false', False) or bool(wings)
    extras = [x for x in str(q.get('extras') or '').split(',') if x]
    o = homestead.build(st, hall, wings, extras=extras)
    items, pts = [], []
    for it in o['items']:
        known = prefabs._item(S, {'base': it['base']}) or {}
        row = {'base': it['base'], 'edid': known.get('edid', it['edid']), 'type': known.get('type', it['type']),
               'model': known.get('model', it['model']), 'p': [round(v, 4) for v in it['p']], 's': it.get('s', 1.0)}
        if it.get('door'):
            row['door'] = True
            row['ref'] = it['ref']          # (which of the game's doors: for linking its inside)
        if it.get('gz') is not None:
            row['gz'] = it['gz']            # (an extra's piece: laid this high over the ground where it lands)
        items.append(row)
        try:
            ob = S.GD.fields(S.GD.from_key(it['base'])).get('OBND')
            b = struct.unpack('<6h', ob) if ob and len(ob) == 12 else None
        except (KeyError, ValueError, struct.error):
            b = None
        if b:
            import builder
            pts += builder._corners(b, it['p'])
    xs, ys = [p[0] for p in pts] or [0], [p[1] for p in pts] or [0]
    return {'style': st['id'], 'label': st['label'], 'kind': 'sections', 'hall': hall, 'wings': wings, 'seed': 0,
            'extras': extras,
            'rooms': o['rooms'], 'items': items, 'size': [round(max(xs) - min(xs)), round(max(ys) - min(ys))],
            'panels': [], 'example': st.get('example')}


GET = {'/api/buildstyles': style_list, '/api/building/new': new_building, '/api/buildings': listing, '/api/building': lambda q: items(q.get('key', ''), bool(q.get('only')))}
def _put(body):
    import buildtools
    return buildtools.put(body)


POST = {'/api/building/inside': inside, '/api/building/put': _put}
