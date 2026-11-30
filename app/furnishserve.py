"""Furnish this room (furnish.py, from what the survey learnt), as the server runs it.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import struct

import cellprops
import furnish
import survey

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- Furnish this room (furnish.py, from what the survey learnt) ----------
_FURN = {'geo': None, 'kinds': None}


def _obnd(bkey):
    """A base's footprint box (OBND: x1 y1 z1 x2 y2 z2), or None."""
    try:
        f = S.GD.fields(S._base_fid(bkey))
    except (KeyError, ValueError):
        return None
    b = f.get('OBND')
    return struct.unpack('<6h', b) if b and len(b) == 12 else None


def _cell_kind(cell_key, sv):
    """The kind of place a cell is (its location's LocType keywords), else the kind most built from its kit."""
    things = S.cell(cell_key)['things'] if cell_key.startswith('+C') else S.cell_things(S.GD.from_key(cell_key))
    if not cell_key.startswith('+C'):
        own = sv['places'].get(cell_key)
        if own and own['kind'] != 'none':
            return own['kind']
    kit = {}
    for t in things:
        m = survey._norm(t.get('model'))
        if t.get('type') in survey.ARCH_TYPES and m.startswith(survey.ARCH_FOLDERS):
            f = m.rsplit('\\', 1)[0]
            kit[f] = kit.get(f, 0) + 1
    best, score = None, 0
    for kind, cn in sv['contents'].items():
        if kind == 'none':
            continue
        sc = sum(n * cn['kits'].get(f, 0) / float(cn['cells']) for f, n in kit.items())
        if sc > score:
            best, score = kind, sc
    return best


def _furnish_cell_owner(cell_key):
    """The cell's owner ({key, name}) from its properties, or None."""
    try:
        o = cellprops.current(S.GD, S.ED, cell_key).get('owner')
    except (KeyError, ValueError):
        return None
    return {'key': o, 'name': S._label(o)} if o else None


def furnish_kinds(cell_key, at=None):
    """{ready, kinds: [{kind, label, cells, owned, rented}], suggested, owner, navmesh}: the kinds of place learnt,
    commonest first (owned: the game's places of the kind own things; rented: an innkeeper rents a bed out); the
    cell's owner (what Furnish offers to own things); whether the cell has a navmesh now ('game', 'yours' or None)."""
    sv = S.survey_data()
    if sv is None:
        return {'ready': False, 'kinds': [], 'suggested': None}
    kinds = sorted(((k, cn) for k, cn in sv['contents'].items() if cn['cells'] >= 2), key=lambda kv: -kv[1]['cells'])
    out = [{'kind': k, 'label': furnish.kind_label(k), 'cells': cn['cells'],
            'owned': cn.get('owner_cells', 0) >= 0.5 * cn['cells'],
            'rented': (cn.get('rented') or {}).get('n', 0) >= max(2, 0.3 * cn['cells'])} for k, cn in kinds]
    nav = None
    if cell_key:
        nav = 'yours' if ('~' + cell_key) in S.ED.nav else \
            'game' if not cell_key.startswith('+C') and S._nav_game(cell_key) else None
    suggested = S._cell_kind(cell_key, sv) if cell_key else None
    room = S.dungeon_room_at(cell_key, at) if cell_key and at else None
    if room and room.get('cell') and S._known_cell(room['cell']):
        # (a New dungeon's room: the kind of place its section came from in the game)
        suggested = S._cell_kind(room['cell'], sv) or suggested
    return {'ready': True, 'kinds': out, 'suggested': suggested, 'room': room and {'id': room['id'], 'label': room['label']},
            'owner': S._furnish_cell_owner(cell_key) if cell_key else None, 'navmesh': nav}


def furnish_room(body):
    """{cell, point: [x, y, z], kind, fullness: sparse | normal | full, seed, owner, navmesh}: the room round the point
    furnished as that kind of place is in the game, with its lights; what the game's places of the kind own owned by
    owner (a faction or a person's key; none: public), an inn's rented bed too; with navmesh, the cell's navmesh made
    again round what's placed (the game's own replaced). All one Undo. {keys, counts, area, covered, owned, rented
    (the rented bed's key), navmesh (stats, or why not), edits}."""
    sv = S.survey_data()
    if sv is None:
        raise ValueError('Skyforge hasn\'t learnt from the game yet (Tools \u203a Learn from the game).')
    ck = body['cell']
    if not ck.startswith('+C') and S.GD.from_key(ck) not in S.GD.interiors:
        raise ValueError('Furnish works inside: open an interior.')
    things = S.cell(ck)['things'] if ck.startswith('+C') else S.cell_things(S.GD.from_key(ck))
    if S._FURN['geo'] is None or S._FURN['geo'].gd is not S.GD:
        S._FURN['geo'] = survey.Geometry(S.GD)

    def type_of(b):
        try:
            return S.GD.describe(S._base_fid(b))[0]
        except (KeyError, ValueError):
            return ''

    def model_of(b):
        try:
            return S.GD.describe(S._base_fid(b))[3]
        except (KeyError, ValueError):
            return ''
    def edid_of(b):
        try:
            return S.GD.edid(S._base_fid(b))
        except (KeyError, ValueError):
            return ''
    owner = body.get('owner') or None
    if owner and S._rec_type(owner) not in ('FACT', 'NPC_'):
        raise ValueError('An owner is a faction or a person.')
    got = furnish.plan(things, body['point'], body['kind'], sv, S._FURN['geo'], S._obnd, type_of, model_of,
                       body.get('fullness', 'normal'), int(body.get('seed', 0)), edid_of)
    if not got['items']:
        raise ValueError('Nothing fitted in that room.')
    # (as the game does it: a cell with an owner owns what's in it, so when the owner picked is the cell's own, only
    # the exceptions get an owner of their own: the inn's rented bed. Another owner (or a cell without one): each
    # thing the game's places own gets it.)
    co = S._furnish_cell_owner(ck)
    by_cell = bool(owner and co and co['key'] == owner)
    items = []
    for it in got['items']:
        it = dict(it)
        if owner and it.get('owned') and (not by_cell or it.get('rented')):
            it['props'] = {'owner': {'owner': owner, 'rank': None}}
        items.append(it)
    label = 'Furnish (%s, %d things)' % (furnish.kind_label(body['kind']), len(items))
    placed = S.place({'cell': ck, 'items': items, 'label': label})
    out = dict(placed, counts=got['counts'], area=got['area'], covered=got['covered'],
               owned=got['owned'] if owner else 0, by_cell=by_cell,
               rented=placed['keys'][got['rented']] if owner and got['rented'] is not None else None)
    if body.get('navmesh'):
        # (the navmesh made again round what's now there, in the same Undo as the things)
        try:
            nav = S.navmesh_generate({'cell': ck, 'replace': True})
            if nav.get('edits'):
                S.ED.merge_last(2, label)
                out['navmesh'] = nav['stats']
                out['edits'] = S.ED.summary()
            else:
                out['navmesh'] = {'why': nav.get('why') or 'Only previewed.'}
        except (ValueError, KeyError) as e:
            out['navmesh'] = {'why': str(e)}
    return out
