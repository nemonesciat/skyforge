"""Places of the mod's own (interiors, worlds), door links and Door to…, the Cell properties card.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import math
import re
import struct
import threading

import cellprops
import worldprops
import land
import outside
import refinfo
import rooms

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- the Cell properties card (cellprops.py) and room bounds / portals / occlusion planes (rooms.py) ----------

def _label(k):
    try:
        return S._rec_name(S._rfid(k))
    except (KeyError, ValueError):
        return k


def cell_props(key):
    return cellprops.view(S.GD, S.ED, key, S._label)


def world_props(key):
    """The World properties card (worldprops.py): a worldspace of the load order or one of one's own."""
    return worldprops.view(S.GD, S.ED, key, S._label)


def world_props_set(body):
    worldprops.set_props(S.GD, S.ED, body, _edid_ok)
    return {'edits': S.ED.summary(), 'world': S.world_props(body['id'])}


def cell_props_set(body):
    cellprops.set_props(S.GD, S.ED, body, _edid_ok)
    return {'edits': S.ED.summary(), 'cell': S.cell_props(body['id'])}


def cells_region(body):
    """A region listed on many cells at once ({region, cells: [cell keys], remove?}): each cell's XCLR gets it (or
    loses it), one Undo. Regions reach the game through each cell's XCLR (6,999 of Tamriel's 11,187 cells carry one);
    the CK writes them from region areas. Cells of a world of one's own aren't listed this way yet. 11 Dec 2026:
    Black Marsh's swamp sounds needed 9,400 cells, one request each would have taken hours."""
    rkey = body['region']
    if rkey.startswith('+R'):
        if '%' + rkey not in S.ED.records or S.ED.records['%' + rkey].get('_type') != 'REGN':
            raise ValueError('%s isn\'t a region here.' % rkey)
    elif S.GD.forms[S.GD.from_key(rkey)][1].tag != 'REGN':
        raise ValueError('%s isn\'t a region.' % rkey)
    remove = bool(body.get('remove'))
    changes, n = {}, 0
    for ck in body.get('cells') or []:
        if '|' in ck or ck.startswith('+C'):
            raise ValueError('%s is a cell of a world of your own: list regions there in World properties.' % ck)
        now = cellprops.current(S.GD, S.ED, ck)
        have = list(now['regions'])
        if remove == (rkey not in have):
            continue
        ci = dict(S.ED.cellinfo.get('@' + ck) or {})
        props = dict(ci.get('props') or {})
        props['regions'] = [k for k in have if k != rkey] if remove else have + [rkey]
        ci['props'] = props
        changes['@' + ck] = ci
        n += 1
    if changes:
        S.ED.apply('%s %s on %d cells' % ('Region off' if remove else 'Region', S.GD.edid(S.GD.from_key(rkey))
                                          if not rkey.startswith('+R') else S.ED.records['%' + rkey].get('EDID', rkey), n),
                   changes)
        S.keep_recovery()
    return {'changed': n, 'edits': S.ED.summary()}


def _edid_ok(edid, key):
    """Whether a cell or world may take this editor ID (raises ValueError)."""
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', edid):
        raise ValueError('An editor ID is letters, digits and _ only, starting with a letter.')
    low = edid.lower()
    if not key.startswith('+C') and S.GD.edid(S.GD.from_key(key)).lower() == low:
        return                          # (its own editor ID back)
    if S._edid_taken(edid) or any(pl.get('edid', '').lower() == low for k, pl in S.ED.places.items() if k != key) or \
            any((ci.get('edid') or '').lower() == low for k, ci in S.ED.cellinfo.items() if k != '@' + key):
        raise ValueError('%s is taken.' % edid)


def _prim_kind(key):
    e = S.ED.get(key)
    if key.startswith('+'):
        return rooms.kind_of_base(S.GD.edid(S._base_fid(e['base']))) if e else None
    g = S.GD.from_key(key)
    if g not in S.GD.ref_cell:
        return None
    return rooms.kind_of_base(S.GD.edid(S._base_of(key)))


def room_set(body):
    rooms.room_set(S.GD, S.ED, body, S._game_state, S._prim_kind)
    return {'edits': S.ED.summary()}



# ---------- places of the mod's own, renames and door links (edits.py: places, cellinfo, 'tel') ----------

# what a new interior looks and sounds like at first: the lighting, acoustics and music of one of the game's own
STYLES = [('house', 'A house', 'WhiterunBreezehome'), ('inn', 'An inn', 'RiverwoodSleepingGiantInn'),
          ('hall', 'A great hall', 'WhiterunDragonsreach'), ('palace', 'A palace', 'SolitudeBluePalace'),
          ('cave', 'A cave', 'StonyCreekCave01'), ('mine', 'A mine', 'EmbershardMine01'),
          ('nordic', 'A Nordic ruin', 'BleakFallsBarrow01'), ('dwemer', 'A Dwemer ruin', 'Mzinchaleft01'),
          ('fort', 'A fort', 'FortHraggstad01')]


def styles():
    have = {S.GD.edid(c).lower(): c for c in S.GD.interiors}
    return [{'id': k, 'label': lab, 'cell': S.GD.key(have[e.lower()])} for k, lab, e in S.STYLES if e.lower() in have]


def edid_from(name):
    """An editor ID from a name: its words run together, letters and digits only, made unique."""
    base = ''.join(w[:1].upper() + w[1:] for w in re.findall(r'[A-Za-z0-9]+', name)) or 'NewPlace'
    if base[0].isdigit():
        base = 'Cell' + base
    taken = {S.GD.edid(c).lower() for c in S.GD.interiors} | {S.GD.edid(c).lower() for c in S.GD.ext_cells}
    taken |= {pl['edid'].lower() for pl in S.ED.places.values()}
    taken |= {ci['edid'].lower() for ci in S.ED.cellinfo.values() if ci.get('edid')}
    e, n = base, 2
    while e.lower() in taken:
        e, n = '%s%d' % (base, n), n + 1
    return e


def place_info(key):
    """{edid, name, interior, world, own} for a cell key, one of the mod's own places included."""
    if key.startswith('+C') and '|' in key:
        wk, xy = key.split('|')
        S.own_world(wk)
        x, y = (int(n) for n in xy.split(','))
        return {'id': key, 'edid': '', 'name': '', 'interior': False, 'world': wk, 'x': x, 'y': y, 'own': True}
    if key.startswith('+C'):
        pl = S.ED.places.get(key)
        if pl is None:
            raise KeyError('%s is gone (undone or deleted)' % key)
        return {'id': key, 'edid': pl['edid'], 'name': pl.get('name', ''), 'interior': True, 'world': None, 'own': True}
    fid = S.GD.from_key(key)
    world = S.GD.ext_cells.get(fid)
    xy = S.GD.cell_grid(fid) if world is not None else None
    ci = S.ED.cellinfo.get('@' + key, {})
    return {'id': key, 'edid': ci.get('edid', S.GD.edid(fid)), 'name': ci.get('name', S.GD.name(fid)),
            'interior': fid in S.GD.interiors, 'world': S.GD.key(world) if world is not None else None,
            'x': xy[0] if xy else None, 'y': xy[1] if xy else None, 'own': False}


def _ref_state(key):
    """A reference's whole edit state (unsaved edits first, else as the load order has it)."""
    cur = S.ED.get(key)
    if cur is not None:
        return dict(cur)
    if key.startswith('+D'):                  # (a thing of a dressed world: as its file has it)
        import worlddress
        return worlddress.file_state(S.ED, key)
    if key.startswith('+'):
        raise KeyError(key)
    return S._game_state(key)


def new_entry(key):
    """A thing placed since Save as the edits have it ('+…'): placed by hand (ED.new), or of a dressed world (its file's,
    with the hand changes over it); None when there's none."""
    if key.startswith('+D'):
        try:
            return S._ref_state(key)
        except KeyError:
            return None
    return S.ED.new.get(key)


def new_place(body):
    """A new interior: empty, looking like a style or like another interior. With `door` (a door in the open
    place, and `arrive` in front of it): a door inside the new place too, the two linked both ways."""
    name = (body.get('name') or 'New Place').strip()
    like = body.get('like')
    if not like and body.get('style'):
        like = next((s['cell'] for s in S.styles() if s['id'] == body['style']), None)
    key = S.ED.new_place_key()
    changes = {key: {'kind': 'interior', 'edid': S.edid_from(body.get('edid') or name), 'name': name, 'like': like}}
    inner = None
    if body.get('door'):
        outer = body['door']
        o = S._ref_state(outer)
        base = (S.ED.new.get(outer) or {}).get('base') or S.GD.key(S._base_of(outer))
        inner = S.ED.new_key()
        # the door inside stands at the new room's middle, facing in; you arrive a step in front of it
        changes[inner] = {'base': base, 'cell': key, 'p': [0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 's': 1.0,
                          'tel': {'door': outer, 'p': [float(x) for x in body['arrive']]}}
        changes[outer] = dict(o, tel={'door': inner, 'p': [0.0, 96.0, 0.0, 0.0, 0.0, 0.0]})
        # (where `coc` puts the player: where the door brings them in; without one the game drops them anywhere)
        import house
        changes[S.ED.new_key()] = {'base': house.COC_BASE, 'cell': key, 'p': [0.0, 96.0, 0.0, 0.0, 0.0, 0.0], 's': 1.0}
    S.ED.apply('New interior: ' + name, changes)
    return {'key': key, 'door': inner, 'edits': S.ED.summary()}


def _base_of(key):
    fid = S.GD.from_key(key)
    i, rec = S.GD.forms[fid]
    return S.GD.to_global(i, struct.unpack_from('<I', S.GD.plugins[i].fields(rec)['NAME'])[0])


def rename_place(body):
    key, edid, name = body['id'], (body.get('edid') or '').strip(), body.get('name', '')
    if edid and not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', edid):
        raise ValueError('An editor ID is letters, digits and _ only, starting with a letter.')
    if key.startswith('+C'):
        pl = dict(S.ED.places[key])
        pl['name'] = name
        if edid and edid != pl['edid']:
            pl['edid'] = S.edid_from(edid)
        S.ED.apply('Rename ' + pl['edid'], {key: pl})
    else:
        info = S.place_info(key)
        S.ED.apply('Rename ' + (edid or info['edid']), {'@' + key: dict(S.ED.cellinfo.get('@' + key) or {}, edid=edid or info['edid'], name=name)})
    return {'edits': S.ED.summary()}


def delete_place(body):
    """A place of the mod's own goes, with what was placed in it; doors elsewhere that led into it lose the link."""
    key = body['id']
    if not key.startswith('+C'):
        raise ValueError('Only places of your own can be deleted: the game\'s are there for its quests and people.')
    inside = {k for k, e in S.ED.new.items() if e['cell'] == key or e['cell'].startswith(key + '|')}
    changes = {key: None}
    for k in inside:
        changes[k] = None
    for k in S.ED.nav:                        # (its generated navmeshes: a world's, every cell's)
        if k == '~' + key or k.startswith('~' + key + '|'):
            changes[k] = None
    if '$nav|' + key in S.ED.meta:           # (its world navmesh job's store: the edits stop pointing at it)
        changes['$nav|' + key] = None
    for k in S.ED.land:                       # (a world's shaped ground)
        if k.startswith('#' + key + '|'):
            changes[k] = None
    did = S.ED.places[key].get('dress')
    for k in getattr(S.ED, 'dress', {}):      # (its dressed things changed by hand)
        if did and k.startswith('+D%s|' % did):
            changes[k] = None
    for k, e in list(S.ED.refs.items()):
        c = e.get('cell') or ''
        if c == key or c.startswith(key + '|'):
            # (a game thing moved into it (Move to another cell): back where the game has it, its other changes kept)
            g = S._game_state(k)
            back = {x: y for x, y in e.items() if x != 'cell' and not (x == 'tel' and y and y.get('door') in inside)}
            back['p'] = g['p']
            changes[k] = None if back == g else back
    for k, e in list(S.ED.refs.items()) + list(S.ED.new.items()):
        if k in changes:
            continue
        if k not in inside and e.get('tel') and e['tel']['door'] in inside:
            # (back to where it led before: the game's own link, or none for a door of the mod's own)
            back = {x: y for x, y in e.items() if x != 'tel'}
            changes[k] = None if not k.startswith('+') and back == S._game_state(k) else back
    S.ED.apply('Delete ' + S.ED.places[key]['edid'], changes)
    return {'edits': S.ED.summary()}


def door_arrival(key):
    """Where one arrives through a door: the first spot in front of it (else beside, else behind) with floor under it
    and room for a person (arrivalserve.arrival_spot); when none fits, a step (100) in front of it, facing away."""
    import arrivalserve
    try:
        got = arrivalserve.arrival_spot(key)
    except (ValueError, KeyError):
        got = None
    if got:
        return got
    st = S._ref_state(key)
    base = st.get('base') or S.GD.key(S._base_of(key))
    p = st['p']
    h = p[5] + door_front(base)
    return [p[0] + 100 * math.sin(h), p[1] + 100 * math.cos(h), p[2], 0.0, 0.0, round(h % (2 * math.pi), 4)]


def link_doors(body):
    """Two doors leading to each other: a's link goes to b and arrives where b says, and back. a and b: {key,
    arrive} or a key alone (arriving a step in front of it)."""
    a, b = body['a'], body['b']
    a = {'key': a} if isinstance(a, str) else a
    b = {'key': b} if isinstance(b, str) else b
    if a['key'] == b['key']:
        raise ValueError('Pick a second door: a door can\'t lead to itself.')
    a = dict(a, arrive=a.get('arrive') or door_arrival(a['key']))
    b = dict(b, arrive=b.get('arrive') or door_arrival(b['key']))
    sa, sb = S._ref_state(a['key']), S._ref_state(b['key'])
    changes = {a['key']: dict(sa, tel={'door': b['key'], 'p': [float(x) for x in b['arrive']]}),
               b['key']: dict(sb, tel={'door': a['key'], 'p': [float(x) for x in a['arrive']]})}
    S.ED.apply('Link doors', changes)
    return {'edits': S.ED.summary()}


# ---------- Door to…: a door that suits the room, and its other side placed and linked in one go ----------
DOOR_DATA = None
_DOOR_LOCK = threading.Lock()
_FRONT = {'+y': 0.0, '+x': math.pi / 2, '-y': math.pi, '-x': -math.pi / 2}


def _door_data():
    """Learnt once from the game's interiors (a few seconds): which load doors each kit's cells use (the folders of
    their statics' meshes), and which way each door's mesh faces (where you arrive through it, in its own frame:
    -y for most)."""
    with S._DOOR_LOCK:
        if S.DOOR_DATA is not None:
            return S.DOOR_DATA
        model = {}

        def folder(b):
            if b not in model:
                try:
                    m = (S.GD.fields(b).get('MODL', b'') or b'').rstrip(b'\0').decode('cp1252', 'replace')
                except Exception:
                    m = ''
                model[b] = m.lower().replace('/', '\\').rsplit('\\', 1)[0] if m else ''
            return model[b]
        kit, cells_with, doors, front = {}, {}, {}, {}
        n = 0
        for c in S.GD.interiors:
            rs = S.GD.refs(c)
            loads = [r for r in rs if r['leads'] and r['base'] in S.GD.forms and S.GD.forms[r['base']][1].tag == 'DOOR']
            if not loads:
                continue
            n += 1
            fs = {}
            for r in rs:
                if r['base'] in S.GD.forms and S.GD.forms[r['base']][1].tag == 'STAT':
                    f = folder(r['base'])
                    if f:
                        fs[f] = fs.get(f, 0) + 1
            for f in fs:
                cells_with[f] = cells_with.get(f, 0) + 1
            for r in loads:
                d = r['base']
                doors[d] = doors.get(d, 0) + 1
                for f in fs:
                    kit.setdefault(f, {})
                    kit[f][d] = kit[f].get(d, 0) + 1
                # which way it faces: where you arrive coming through it (the other door's XTEL), in its own frame
                try:
                    other = S._door_partner_arrival(r['ref'])
                except Exception:
                    other = None
                if other and r['pos'] and r['rot']:
                    dx, dy, rz = other[0] - r['pos'][0], other[1] - r['pos'][1], r['rot'][2]
                    lx, ly = dx * math.cos(rz) - dy * math.sin(rz), dx * math.sin(rz) + dy * math.cos(rz)
                    k = max((('+x', lx), ('-x', -lx), ('+y', ly), ('-y', -ly)), key=lambda t: t[1])[0]
                    front.setdefault(d, {})
                    front[d][k] = front[d].get(k, 0) + 1
        S.DOOR_DATA = {'kit': kit, 'cells_with': cells_with, 'cells': n, 'doors': doors,
                     'front': {d: S._FRONT[max(v, key=v.get)] for d, v in front.items()}}
        return S.DOOR_DATA


def _door_partner_arrival(ref):
    """Where you arrive at this door coming from its partner: the partner's XTEL position (x, y), or None."""
    i, f = S.GD.ref_fields(S.GD.cell_refs[S.GD.ref_cell[ref]][ref])
    other = S.GD.to_global(i, struct.unpack_from('<I', f['XTEL'])[0])
    if other not in S.GD.ref_cell:
        return None
    j, g = S.GD.ref_fields(S.GD.cell_refs[S.GD.ref_cell[other]][other])
    if 'XTEL' not in g:
        return None
    x, y = struct.unpack_from('<I2f', g['XTEL'])[1:]
    return x, y


def door_front(base_key):
    """Which way a door's mesh faces, as a turn from its own north (radians; the game's: clockwise)."""
    if base_key.startswith('+R'):
        base_key = S.ED.records['%' + base_key]['_from']
    return S._door_data()['front'].get(S.GD.from_key(base_key), math.pi)


def door_suggest(cell_key):
    """Load doors that suit a place: the game's own choices in cells built from the same kits (scored by how much of
    the place is each kit, rarer kits counting more), then the most used ones. [{key, edid, name, front}]"""
    dd = S._door_data()
    things = S.cell(cell_key)['things'] if cell_key and cell_key.startswith('+C') else \
        (S.cell_things(S.GD.from_key(cell_key)) if cell_key else [])
    fs = {}
    for t in things:
        if t.get('type') == 'STAT' and t.get('model'):
            f = t['model'].lower().replace('/', '\\').rsplit('\\', 1)[0]
            if f.startswith('meshes\\'):
                f = f[7:]
            fs[f] = fs.get(f, 0) + 1
    score = {}
    for f, k in fs.items():
        doors = dd['kit'].get(f)
        if not doors:
            continue
        idf = math.log(dd['cells'] / dd['cells_with'][f]) + 0.1
        tot = sum(doors.values())
        for d, m in doors.items():
            score[d] = score.get(d, 0) + k * idf * m / tot
    ranked = sorted(score, key=lambda d: -score[d])
    for d in sorted(dd['doors'], key=lambda d: -dd['doors'][d]):
        if d not in ranked:
            ranked.append(d)
    out = []
    for d in ranked[:8]:
        out.append({'key': S.GD.key(d), 'edid': S.GD.edid(d), 'name': S.GD.name(d), 'front': dd['front'].get(d, math.pi)})
    return out


def door_pair(body):
    """The other side of a door: a door of `base` placed in `cell` at `p`, the two leading to each other (you arrive
    a step in front of each). One Undo."""
    a, cell_key, p = body['a'], body['cell'], [float(x) for x in body['p']]
    base = body.get('base') or (S.ED.new.get(a) or {}).get('base') or S.GD.key(S._base_of(a))
    f = S.door_front(base)
    h = p[5] + f                                    # (the way the new door faces, clockwise from north)
    arrive = [p[0] + 100 * math.sin(h), p[1] + 100 * math.cos(h), p[2], 0.0, 0.0, round(h % (2 * math.pi), 4)]
    b = S.ED.new_key()
    sa = S._ref_state(a)
    changes = {b: {'base': base, 'cell': cell_key, 'p': p, 's': 1.0, 'tel': {'door': a, 'p': [float(x) for x in body['arrive']]}},
               a: dict(sa, tel={'door': b, 'p': arrive})}
    S.ED.apply('Door to ' + (S._cell_label(cell_key) or cell_key), changes)
    return {'key': b, 'edits': S.ED.summary()}


def unlink_door(body):
    key = body['key']
    s = S._ref_state(key)
    tel = s.get('tel')
    if tel is None and 'tel' not in s:
        c = refinfo.card(S.GD, key) if not key.startswith('+') else {}
        tel = c.get('teleport') and {'door': c['teleport']['door']}
    changes = {key: dict(s, tel=None)}
    other = tel and tel.get('door')
    if other:
        try:
            so = S._ref_state(other)
            back = so.get('tel') if 'tel' in so else (refinfo.card(S.GD, other).get('teleport') if not other.startswith('+') else None)
            if back and back.get('door') == key:
                changes[other] = dict(so, tel=None)
        except (KeyError, ValueError):
            pass
    S.ED.apply('Unlink door', changes)
    return {'edits': S.ED.summary()}


# ---------- worldspaces of the mod's own: drawn before they're saved from their edit ----------

GROUND_LTEX = ['LFieldGrass01', 'LGrass01', 'LFallForestGrass01NoFern', 'LTundra01NoGrass']


def ground_ltex():
    by = {S.GD.edid(f).lower(): f for f, (_i, r) in S.GD.forms.items() if r.tag == 'LTEX'}
    return next((S.GD.key(by[e.lower()]) for e in S.GROUND_LTEX if e.lower() in by), None)


def new_world(body):
    """A new worldspace: size x size cells of flat land at a height, water at a level or none, the climate,
    weather and music of `like` (Tamriel unless said)."""
    name = (body.get('name') or 'New Land').strip()
    size = max(1, min(32, int(body.get('size', 8))))
    like = body.get('like') or next((S.GD.key(w) for w in S.GD.worlds() if S.GD.edid(w) == 'Tamriel'), None)
    water = body.get('water')
    key = S.ED.new_place_key()
    S.ED.apply('New worldspace: ' + name, {key: {
        'kind': 'world', 'edid': S.edid_from(body.get('edid') or name), 'name': name, 'size': size,
        'height': float(body.get('height', 0)), 'water': None if water in (None, '') else float(water),
        'like': like, 'ltex': body.get('ltex') or S.ground_ltex()}})
    return {'key': key, 'cell': key + '|0,0', 'edits': S.ED.summary()}


def own_world(key):
    pl = S.ED.places.get(key)
    if not pl or pl['kind'] != 'world':
        raise KeyError('%s is gone (undone or deleted)' % key)
    return pl


def own_world_info(key):
    import relief
    pl = S.own_world(key)
    x0, y0, x1, y1 = relief.bounds(pl)
    return {'id': key, 'edid': pl['edid'], 'name': pl.get('name', ''), 'bounds': [x0, y0, x1, y1],
            'water': pl['water'] if pl['water'] is not None else -14000.0, 'markers': [],
            'cells': (x1 - x0 + 1) * (y1 - y0 + 1), 'relief': bool(pl.get('relief')),
            'middle': [(x0 + x1 + 1) / 2 * S.GD.CELL_SIZE, (y0 + y1 + 1) / 2 * S.GD.CELL_SIZE], 'own': True}


def own_world_cells(key, xys, things=True):
    """An own world's cells as /api/outside draws them; things=False leaves its dressing out (ground only)."""
    import relief
    import worlddress
    pl = S.own_world(key)
    info = S.own_world_info(key)
    x0, y0, x1, y1 = info['bounds']
    tex = land.texture_of_fid(S.GD, S.GD.from_key(pl['ltex']), {}) if pl.get('ltex') else land.DEFAULT_TEXTURE
    seen = {}

    def tex_of(k):                          # (a height map world's painted textures: their pictures)
        try:
            return land.texture_of_fid(S.GD, S.GD.from_key(k), seen)
        except (KeyError, ValueError):
            return land.DEFAULT_TEXTURE
    out = []
    for x, y in xys:
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            out.append({'x': x, 'y': y, 'cell': None, 'land': None, 'water': None, 'things': []})
            continue
        ck = '%s|%d,%d' % (key, x, y)
        placed = [t for t in (S.new_thing(k, e, ck) for k, e in S.ED.new.items() if e['cell'] == ck) if t]
        if things and pl.get('dress'):      # (the world's dressing: its file, the hand changes over it)
            for k, e in worlddress.cell_things(S.ED, key, pl, x, y):
                t = S.new_thing(k, e, ck)
                if t:
                    placed.append(t)
        ground = S.ED.land.get('#' + ck) or {'h': relief.base_heights(pl, x, y), 'c': None,
                                           'q': relief.quarters(pl, x, y, tex_of) or
                                           [{'base': tex, 'bkey': pl.get('ltex'), 'layers': []} for _ in range(4)]}
        out.append({'x': x, 'y': y, 'cell': ck, 'land_cell': ck, 'name': 'cell %d, %d' % (x, y), 'land': ground,
                    'water': pl['water'], 'things': placed})
    return out


def world_cells(world, xys, things=True):
    """/api/outside's cells: the game's (or the mod's own world's), with the unsaved ground edits laid over."""
    if world.startswith('+C'):
        return S.own_world_cells(world, xys, things)
    got = outside.cells(S.GD, S.GD.from_key(world), xys, S.cell_things if things else (lambda c: []))
    wfid = None
    for c in got:
        # (water given to a cell since Save: the Land card's rivers and lakes, Cell properties; drawn before Save)
        ci = S.ED.cellinfo.get('@' + c['cell']) if c['cell'] else None
        props = (ci or {}).get('props') or {}
        if 'water' in props or 'has_water' in props:
            now = cellprops.current(S.GD, S.ED, c['cell'])
            if not now.get('has_water'):
                c['water'] = None
            elif now.get('water') is not None:
                c['water'] = round(now['water'], 2)
            else:
                wfid = wfid or S.GD.from_key(world)
                c['water'] = outside.world_water(S.GD, wfid)[1]
        e = S.ED.land.get('#' + c['cell']) if c['cell'] else None
        if e:
            # (an edit from before hidden quarters were kept: the cell's own)
            hide = e['hide'] if 'hide' in e else (c['land'] or {}).get('hide', 0)
            c['land'], c['changed_land'] = dict(e, hide=hide), True
    return got


# ---------- Move to another cell (the CK's Edit › Move to cell; CK parity, 3 Dec 2026) ----------
def move_to_cell(body):
    """{keys, cell}: the things moved into another cell, keeping how they stand to each other, their middle put at
    the middle of what's in that cell (an empty interior: its origin; outside: the middle of the cell). A game
    placement keeps its form ID (its override goes in the new cell at Save), so scripts and links still find it.
    One Undo. Returns {keys, cell}."""
    keys = [k for k in body['keys'] if S._ref_type(k)]
    cell = body['cell']
    if not keys:
        raise ValueError('Select the things to move first.')
    if cell.startswith('+C'):
        if cell not in S.ED.places or '|' in cell:
            raise ValueError('That place is gone, or is a world of its own (move things within it instead).')
    else:
        fid = S.GD.from_key(cell)
        if S.GD.forms.get(fid, (0, None))[1] is None or S.GD.forms[fid][1].tag != 'CELL':
            raise ValueError('That isn\u2019t a cell.')
        if fid in S.GD.world_persistent.values():
            raise ValueError('That\u2019s a world\u2019s persistent cell: choose a cell to stand in.')
    states = {k: S._ref_state(k) for k in keys}
    mid = [sum(st['p'][i] for st in states.values()) / len(states) for i in range(3)]
    there = [t for t in (S.cell(cell)['things'] if cell.startswith('+C') else S.cell_things(S.GD.from_key(cell)))
             if t.get('key') not in states and t.get('p')]
    if there:
        to = [sum(t['p'][i] for t in there) / len(there) for i in range(3)]
    elif not cell.startswith('+C') and S.GD.from_key(cell) in S.GD.ext_cells:
        x, y = S.GD.cell_grid(S.GD.from_key(cell))
        to = [x * S.GD.CELL_SIZE + S.GD.CELL_SIZE / 2, y * S.GD.CELL_SIZE + S.GD.CELL_SIZE / 2, mid[2]]
    else:
        to = [0.0, 0.0, 0.0]
    changes = {}
    for k, st in states.items():
        p = list(st['p'])
        p[:3] = [round(p[i] - mid[i] + to[i], 3) for i in range(3)]
        changes[k] = dict(st, p=p, cell=cell)
    S.ED.apply('Move %s to another cell' % ('%d things' % len(keys) if len(keys) > 1 else 'a thing'), changes)
    S.keep_recovery()
    return {'keys': keys, 'cell': cell, 'edits': S.ED.summary()}


def duplicate_place(body):
    """Cell View › Duplicate… (CK parity, 3 Dec 2026): an interior copied into a new one of your own ({id, name, people}):
    its look ('like' the cell), and every thing as the Render Window draws it (unsaved changes included), but not what
    shows only until an upgrade is bought or what a script turns on (house.pieces' reasons), and people only when asked
    (a unique person copied walks about twice). Doors come without their links: a load door leads nowhere until linked.
    One Undo. {key, placed, people, doors}."""
    import struct as _st
    src = body['id']
    if not src.startswith('+C') and S.GD.from_key(src) in S.GD.ext_cells:
        raise ValueError('Only interiors can be duplicated: outside, every cell is part of its world.')
    if src.startswith('+C') and (S.ED.places.get(src) or {}).get('kind') != 'interior':
        raise ValueError('Only interiors can be duplicated.')
    got = S.cell(src)
    name = (body.get('name') or '').strip() or (got.get('name') or got.get('edid') or 'Place') + ' copy'
    like = (S.ED.places.get(src) or {}).get('like') if src.startswith('+C') else src
    key = S.ED.new_place_key()
    changes = {key: {'kind': 'interior', 'edid': S.edid_from(body.get('edid') or name), 'name': name, 'like': like}}
    people = bool(body.get('people'))
    entries = {} if src.startswith('+C') else S.GD.cell_refs.get(S.GD.from_key(src), {})
    n = npeople = doors = 0
    for t in got['things']:
        if t.get('state') == 'removed' or not t.get('bkey'):
            continue
        if t.get('actor') and not people:
            npeople += 1
            continue
        if not t['key'].startswith('+'):
            entry = entries.get(S.GD.from_key(t['key']))
            if entry:
                _i, f = S.GD.ref_fields(entry)
                x = f.get('XESP')
                parent, opposite = (_st.unpack_from('<II', x) if x and len(x) >= 8 else ((_st.unpack_from('<I', x)[0], 0) if x and len(x) >= 4 else (0, 0)))
                if opposite & 1 or (not parent and entry[1].flags & 0x800):
                    continue
        p = t['p']
        changes[S.ED.new_key()] = {'base': t['bkey'], 'cell': key, 'p': [float(v) for v in p], 's': float(t.get('s') or 1.0)}
        n += 1
        doors += bool(t.get('door'))
    S.ED.apply('Duplicate %s' % (got.get('edid') or src), changes)
    return {'key': key, 'placed': n, 'people': npeople, 'doors': doors, 'edits': S.ED.summary()}
