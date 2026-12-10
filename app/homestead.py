"""Homesteads as Hearthfire builds them (docs/building-builder.md, Hearthfire): the game's own rules, read from its data,
replayed for the rooms asked for.

Measured 10 Dec 2026 (HearthFires.esm): each homestead's outside is one cell holding every piece of every room, all
initially disabled, all modelled in place round one point (the pieces share a position and turn; only doors stand
apart). A quest per homestead (BYOHHousePale, ...Falkreath, ...Hjaalmarch) carries BYOHHouseScript, whose parallel
arrays EnableList, EnableList2..4, DisableList, DisableList2 (224 entries) say what each building step turns on and
off; a step is a drafting-table recipe. Rooms: 01 the small house, 02 the main hall, then three wings round the hall,
each a porch, a longhouse or a tower: 03-05 west (L), 06-08 north (K, behind), 09-11 east (R). Copies A/B/C of each
room are the house styles (iStyleIndex 0/1/2: same models, same places); copy A is used here. A wing's first step
swaps the hall's wall on its side for the version with a doorway (a longhouse the ground floor only; a porch and a
tower both floors). When a room is finished its outer shell (an EXT model) is enabled and its own
DLCHouseExteriorFinishRoomScript disables, on load, the construction pieces in its DisableList. Porches: the source
(BYOHHouseScript.FinishPorchRoom) enables each built porch's rails, and when the north porch stands beside the west or
east one, a bridge joins their decks and the rails on that side come off.

learn(gd) -> {'id': 'homestead', 'kind': 'sections', 'pieces': {key: {base, edid, type, p (round the homestead's
point), off (initially disabled), parent, opp}}, 'steps': [[enables], [disables]] by step, 'rooms': {room: [steps]},
'finish': {key: [keys]}, 'porch': {...}, 'example': cell}
build(style, hall, wings={'west'|'north'|'east': 'porch'|'longhouse'|'tower'}) -> items as prefab items."""
import math
import re
import struct
from collections import Counter

SIDES = {'west': 3, 'north': 6, 'east': 9}          # (each side's first room: porch, then longhouse, then tower)
KINDS = ('porch', 'longhouse', 'tower')
QUEST_SCRIPT = 'byohhousescript'
FINISH_SCRIPT = 'dlchouseexteriorfinishroomscript'
INITIALLY_DISABLED = 0x800     # (a placed reference's record flag)
PERSISTENT = 0x400
LISTS = ('EnableList', 'EnableList2', 'EnableList3', 'EnableList4', 'DisableList', 'DisableList2')


def _vmad(gd, i, raw, rtype=None):
    import vmad
    try:
        return vmad.decode(raw, lambda x, i=i: gd.key(gd.to_global(i, x)), lambda k: '', rtype)
    except Exception:          # (a VMAD of a kind not read: not this one)
        return None


def _props(v, script):
    for s in (v or {}).get('scripts', ()):
        if (s.get('name') or '').lower() == script:
            return {p['name']: p.get('value') for p in s.get('props', s.get('properties', ()))}
    return None


def _key(x):
    return x[0] if isinstance(x, (list, tuple)) and x and isinstance(x[0], str) else None


def _ref_entry(gd, fid):
    cell = gd.ref_cell.get(fid)
    return cell, (gd.cell_refs.get(cell) or {}).get(fid)


def _mat(rz):
    return math.cos(rz), math.sin(rz)


def learn(gd, quest_edid=None):
    """The homestead style from the first quest with BYOHHouseScript (or the one named), or None."""
    quest = None
    for fid, (i, rec) in gd.forms.items():
        if rec.tag != 'QUST' or (quest_edid and gd.edid(fid) != quest_edid):
            continue
        f = gd.fields(fid)
        if 'VMAD' not in f:
            continue
        props = _props(_vmad(gd, i, f['VMAD'], 'QUST'), QUEST_SCRIPT)
        if props and all(isinstance(props.get(n), list) for n in LISTS):
            quest = (fid, props)
            break
    if not quest:
        return None
    fid, props = quest
    n = len(props['EnableList'])
    steps = []
    keys = set()
    for s in range(n):
        en = [_key(props[l][s]) for l in LISTS[:4]]
        dis = [_key(props[l][s]) for l in LISTS[4:]]
        en, dis = [k for k in en if k], [k for k in dis if k]
        steps.append([en, dis])
        keys.update(en + dis)
    porch = {}
    for name in ('Room3Rail', 'Room9Rail', 'Room6RailLeft', 'Room6RailRight', 'Room6BridgeLeft', 'Room6BridgeRight'):
        v = props.get(name)
        porch[name] = _key(v[0]) if isinstance(v, list) and v else None
        if porch[name]:
            keys.add(porch[name])
    # (every ref the rules name, with its finish list; then their enable parents)
    pieces, finish, names = {}, {}, {}
    todo = list(keys)
    while todo:
        _take(gd, todo.pop(), pieces, finish, names, todo)
    # (and the pieces that only follow one of those by enable parent, as the small house's shell that shows once the
    # hall is built: no list names it)
    cells = {gd.from_key(p['cell']) for p in pieces.values()}
    world_of = {pc: w for w, pc in gd.world_persistent.items()}
    for p in list(pieces.values()):
        c = gd.from_key(p['cell'])
        w = gd.ext_cells.get(c) or world_of.get(c)
        if w:
            g = gd.grid(w)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    gc = g.get((int(p['at'][0] // 4096) + dx, int(p['at'][1] // 4096) + dy))
                    if gc:
                        cells.add(gc)
    added = True
    while added:
        added = False
        for cell in cells:
            for rf, ent in (gd.cell_refs.get(cell) or {}).items():
                k = gd.key(rf)
                if k in pieces:
                    continue
                i, f = gd.ref_fields(ent)
                es = f.get('XESP')
                if not es or len(es) < 5 or gd.key(gd.to_global(i, struct.unpack_from('<I', es)[0])) not in pieces:
                    continue
                todo.append(k)
                added = True
        while todo:
            _take(gd, todo.pop(), pieces, finish, names, todo)
    # (the inside: every reference of the interior the house's own interior pieces stand in (its walls follow the
    # outside's steps by enable parent), and each room's furniture lists: a piece crafted at a room's workbench
    # switches one entry on (BYOHHouseScript.BuildHouseInteriorPart))
    inner = Counter(p['cell'] for p in pieces.values() if not p['outside'])
    inside = inner.most_common(1)[0][0] if inner else None
    if inside:
        for rf in list((gd.cell_refs.get(gd.from_key(inside)) or {})):
            _take(gd, gd.key(rf), pieces, finish, names, todo)
        while todo:
            _take(gd, todo.pop(), pieces, finish, names, todo)
    # (the cellar: its own interior, reached by a trapdoor in the hall that one step switches on; its furniture is
    # list 12, every entry of it standing in that cell)
    cellar, cellar_step = None, None
    for s_i, (en, _dis) in enumerate(steps):
        for k in en:
            if 'basement' in names.get(k, '').lower() and pieces.get(k, {}).get('tel'):
                tgt = pieces[k]['tel']
                _take(gd, tgt, pieces, finish, names, todo)
                if tgt in pieces:
                    cellar, cellar_step = pieces[tgt]['cell'], s_i
    if cellar:
        for rf in list((gd.cell_refs.get(gd.from_key(cellar)) or {})):
            _take(gd, gd.key(rf), pieces, finish, names, todo)
        while todo:
            _take(gd, todo.pop(), pieces, finish, names, todo)
    furniture = {}
    for name, v in props.items():
        m = re.match(r'Room(\d\d)(A|B)?EnableList$', name)
        if m and isinstance(v, list):
            furniture[m.group(1) + (m.group(2) or '')] = [x for x in (_key(e) for e in v) if x]
            for x in furniture[m.group(1) + (m.group(2) or '')]:
                _take(gd, x, pieces, finish, names, todo)
    while todo:
        _take(gd, todo.pop(), pieces, finish, names, todo)
    # (the homestead's point: where its pieces stand, the commonest place among the modelled-in-place ones)
    at = Counter(tuple(round(v) for v in p['at'][:3]) + (round(p['at'][5], 3),) for p in pieces.values()
                 if '_byoh\\' in p['model'].lower()).most_common(1)[0][0]
    ox, oy, oz, orz = at
    c, s = _mat(orz)
    for p in pieces.values():
        if not p['outside']:
            p['p'] = [round(v, 4) for v in p['at']]        # (inside: the interior's own coordinates)
            continue
        dx, dy = p['at'][0] - ox, p['at'][1] - oy
        # (into the homestead's own frame: turned back by its turn; the game turns clockwise)
        p['p'] = [round(dx * c - dy * s, 2), round(dx * s + dy * c, 2), round(p['at'][2] - oz, 2),
                  p['at'][3], p['at'][4], round((p['at'][5] - orz) % (2 * math.pi), 4)]
    rooms = _rooms(steps, names)
    world = next((gd.ext_cells.get(gd.from_key(p['cell'])) or {v: w for w, v in gd.world_persistent.items()}.get(
        gd.from_key(p['cell'])) for p in pieces.values() if p['outside']), None)
    ground = _Ground(gd, world)
    g0 = ground.at(ox, oy)
    # (the extras the steward or the player adds outside: ExteriorEnableList's markers, each with the pieces that
    # follow it; those shown only while it's off (rocks a garden clears) belong to the site and are left out)
    extras = _extras(gd, props, (ox, oy, oz, orz), ground)
    return {'id': 'homestead', 'label': 'Homestead', 'kind': 'sections', 'quest': gd.edid(fid), 'pieces': pieces,
            'steps': steps, 'rooms': rooms, 'finish': finish, 'porch': porch, 'inside': inside, 'furniture': furniture,
            'cellar': cellar, 'cellar_step': cellar_step, 'extras': extras,
            'over_ground': round(oz - g0, 1) if g0 is not None else 0.0,
            'example': {'cell': next(iter(pieces.values()))['cell'], 'at': [ox, oy, oz]}}


class _Ground:
    """The game's ground heights in a world, by point (each cell's LAND read once)."""
    def __init__(self, gd, world):
        self.gd, self.world, self.cells = gd, world, {}

    def at(self, x, y):
        import land
        if self.world is None:
            return None
        cx, cy = int(math.floor(x / 4096.0)), int(math.floor(y / 4096.0))
        if (cx, cy) not in self.cells:
            c = self.gd.grid(self.world).get((cx, cy))
            e = self.gd.land.get(c) if c else None
            try:
                self.cells[(cx, cy)] = land.decode(self.gd, e, {})['h'] if e else None
            except Exception:               # (a cell's ground that can't be read: no height there)
                self.cells[(cx, cy)] = None
        h = self.cells[(cx, cy)]
        if not h:
            return None
        fx = min(32.0, max(0.0, (x - cx * 4096) / 128.0))
        fy = min(32.0, max(0.0, (y - cy * 4096) / 128.0))
        c0, r0 = min(31, int(fx)), min(31, int(fy))
        tx, ty = fx - c0, fy - r0
        p = lambda r, k: h[r * 33 + k]
        return (p(r0, c0) * (1 - tx) + p(r0, c0 + 1) * tx) * (1 - ty) + (p(r0 + 1, c0) * (1 - tx) + p(r0 + 1, c0 + 1) * tx) * ty


EXTRA_NAMES = (('stables', 'Stables'), ('garden', 'Garden'), ('animalpen', 'Animal pen'), ('mill', 'Grain mill'))


def _extras(gd, props, origin, ground):
    """[{id, label, items}] for ExteriorEnableList: each marker's pieces (and the marker itself when it's a thing
    to see) round the homestead's point, each with 'gz', its height over the game's ground where it stands."""
    ox, oy, oz, orz = origin
    c, s = _mat(orz)
    markers = [_key(v) for v in props.get('ExteriorEnableList') or ()]
    want = {k for k in markers if k}
    kids = {k: [] for k in want}
    for cell, es in gd.cell_refs.items():
        for rf, ent in es.items():
            i, f = gd.ref_fields(ent)
            x = f.get('XESP')
            if x and len(x) >= 5 and not (x[4] & 1):
                par = gd.key(gd.to_global(i, struct.unpack_from('<I', x)[0]))
                if par in want:
                    kids[par].append((i, f))
    out = []
    for n, k in enumerate(markers):
        if not k:
            continue
        rf = gd.from_key(k)
        cell = gd.ref_cell.get(rf)
        ent = (gd.cell_refs.get(cell) or {}).get(rf)
        if not ent:
            continue
        refs = [gd.ref_fields(ent)] + kids[k]
        name = (refs[0][1].get('EDID') or b'').rstrip(b'\0').decode('cp1252', 'replace')
        items = []
        for i, f in refs:
            if 'NAME' not in f or 'DATA' not in f:
                continue
            base = gd.to_global(i, struct.unpack_from('<I', f['NAME'])[0])
            try:
                t, e, nm, m = gd.describe(base)
            except (KeyError, ValueError):
                continue
            # (markers left out, but crafting furniture whose model is named ...Marker (the smelter, the tanning rack)
            # is the thing itself; a dragon's perch is only a spot for dragons to land)
            if not m or 'dragon' in m.lower() or ('marker' in m.lower() and not (t == 'FURN' and (e or '').startswith('Crafting'))) or \
                    (t in ('NPC_', 'ACTI') and 'marker' in (e or '').lower()):
                continue
            if t not in ('STAT', 'MSTT', 'FURN', 'CONT', 'ACTI', 'FLOR', 'TREE', 'SCOL', 'MISC', 'LIGH'):
                continue
            v = struct.unpack_from('<6f', f['DATA'])
            g = ground.at(v[0], v[1])
            dx, dy = v[0] - ox, v[1] - oy
            items.append({'base': gd.key(base), 'edid': e or '', 'type': t, 'model': m or '',
                          'p': [round(dx * c - dy * s, 2), round(dx * s + dy * c, 2), round(v[2] - oz, 2), v[3], v[4],
                                round((v[5] - orz) % (2 * math.pi), 4)],
                          's': struct.unpack_from('<f', f['XSCL'])[0] if 'XSCL' in f else 1.0,
                          'gz': round(v[2] - g, 1) if g is not None else None})
        if not items:
            continue
        low = name.lower().replace(' ', '')
        label = next((lb for w, lb in EXTRA_NAMES if w in low), None)
        if not label:
            label = gd.name(gd.to_global(refs[0][0], struct.unpack_from('<I', refs[0][1]['NAME'])[0])) or items[0]['edid']
        out.append({'id': 'x%d' % n, 'label': label, 'items': items})
    return out


def _take(gd, k, pieces, finish, names, todo):
    """One reference into pieces (its base, place, flags, enable parent; its finish list), its parent and the refs
    its finish list names queued."""
    if k in pieces:
        return
    rf = gd.from_key(k)
    cell, ent = _ref_entry(gd, rf)
    if not ent:
        return
    i, f = gd.ref_fields(ent)
    if 'NAME' not in f or 'DATA' not in f:
        return
    base = gd.to_global(i, struct.unpack_from('<I', f['NAME'])[0])
    try:
        t, e, _nm, m = gd.describe(base)
    except (KeyError, ValueError):
        return
    pos_rot = struct.unpack_from('<6f', f['DATA'])
    es = f.get('XESP')
    parent = gd.key(gd.to_global(i, struct.unpack_from('<I', es)[0])) if es and len(es) >= 5 else None
    names[k] = (f.get('EDID') or b'').rstrip(b'\0').decode('cp1252', 'replace')
    pieces[k] = {'base': gd.key(base), 'edid': e or '', 'type': t, 'model': m or '', 'at': list(pos_rot),
                 's': struct.unpack_from('<f', f['XSCL'])[0] if 'XSCL' in f else 1.0,
                 'off': bool(ent[1].flags & INITIALLY_DISABLED),
                 'parent': parent, 'opp': bool(es[4] & 1) if parent else False, 'cell': gd.key(cell),
                 'outside': cell in gd.ext_cells or cell in set(gd.world_persistent.values()),
                 'name': names[k], 'vmad': 'VMAD' in f, 'persistent': bool(ent[1].flags & PERSISTENT)}
    if 'XTEL' in f and len(f['XTEL']) >= 4:
        pieces[k]['tel'] = gd.key(gd.to_global(i, struct.unpack_from('<I', f['XTEL'])[0]))
    if parent:
        todo.append(parent)
    if 'VMAD' in f:
        fp = _props(_vmad(gd, i, f['VMAD']), FINISH_SCRIPT)
        if fp and isinstance(fp.get('DisableList'), list):
            finish[k] = [x for x in (_key(v) for v in fp['DisableList']) if x]
            todo.extend(finish[k])


def _rooms(steps, names):
    """{room id: [step]} for copy A: '01' the small house, '02' the hall, '03'..'11' the wings. A wing's steps include
    the hall-wall swap just before its foundation; layout steps (the stakes) are left out."""
    def nm(k):
        return names.get(k, '')
    out = {}
    for s, (en, _dis) in enumerate(steps):
        first = nm(en[0]) if en else ''
        if not first or 'Layout' in first or 'Workbench' in first or 'Basement' in first:
            continue
        m = re.search(r'Room(\d\d)([ABC]?)', first)
        if not m:
            continue
        room, copy = m.group(1), m.group(2)
        if copy and copy != 'A':
            continue
        if room == '02' and 'Door' in first and 'Part' not in first:
            # (a hall door swap: it belongs to the wing whose foundation comes next)
            nxt = nm(steps[s + 1][0][0]) if s + 1 < len(steps) and steps[s + 1][0] else ''
            m2 = re.search(r'Room(\d\d)A', nxt)
            if m2:
                out.setdefault(m2.group(1), []).append(s)
            continue
        out.setdefault(room, []).append(s)
    return out


def rooms_for(hall, wings):
    """The rooms to build: the small house, the hall if asked (wings need it), each wing's room by side and kind."""
    rs = ['01']
    if hall or wings:
        rs.append('02')
    for side, kind in (wings or {}).items():
        if side not in SIDES or kind not in KINDS:
            raise ValueError('A wing is west, north or east, and a porch, a longhouse or a tower.')
        rs.append('%02d' % (SIDES[side] + KINDS.index(kind)))
    return rs


def build(style, hall=True, wings=None, inside=False, furnished=True, cellar=False, extras=()):
    """The homestead's pieces when the rooms asked for are built, as the game would show it: prefab items round its
    point {base, p, s, type, edid, ref, door?, tel?}. inside: also 'inside', the interior's pieces in its own
    coordinates, with each built room's furniture when furnished (every entry of its list, as if all were crafted).
    cellar (with the hall and inside): the hall's trapdoor and 'cellar', the cellar's pieces (furnished: list 12).
    extras: ids of style['extras'] (stables, garden, ...) whose pieces join the outside, each with 'gz' (its height
    over the ground in the game: the page lays it on the ground where it lands). Outside z counts from the ground
    under the hall's point (the house stands as high over it as on its own site)."""
    rooms = rooms_for(hall, wings)
    cellar = bool(cellar and inside and '02' in rooms and style.get('cellar'))
    pieces, steps = style['pieces'], style['steps']
    on = {k: not p['off'] for k, p in pieces.items()}
    order = sorted(s for r in rooms for s in style['rooms'].get(r, ()))
    if cellar and style.get('cellar_step') is not None:
        order = sorted(order + [style['cellar_step']])

    def enable(k):
        on[k] = True
        # (a finished shell's script switches its construction pieces off when it loads, once: a later change to the
        # shell (the small house's, replaced when the hall is built) doesn't bring them back)
        for x in style['finish'].get(k, ()):
            on[x] = False
    for s in order:
        en, dis = steps[s]
        for k in en:
            enable(k)
        for k in dis:
            on[k] = False
    # (porches: BYOHHouseScript.FinishPorchRoom)
    pr = style['porch']
    built = set(rooms)
    w, nth, e = '03' in built, '06' in built, '09' in built
    for name, cond in (('Room3Rail', w), ('Room6RailLeft', nth), ('Room6RailRight', nth), ('Room9Rail', e)):
        if cond and pr.get(name):
            enable(pr[name])
    if nth and w and pr.get('Room6BridgeLeft'):
        enable(pr['Room6BridgeLeft'])
        for name in ('Room6RailLeft', 'Room3Rail'):
            if pr.get(name):
                on[pr[name]] = False
    if nth and e and pr.get('Room6BridgeRight'):
        enable(pr['Room6BridgeRight'])
        for name in ('Room6RailRight', 'Room9Rail'):
            if pr.get(name):
                on[pr[name]] = False
    if inside and furnished:
        for r in rooms + (['12'] if cellar else []):
            lst = style['furniture'].get(r + ('B' if hall else 'A') if r == '01' else r, ())
            for k in lst:
                enable(k)
    # (and once more at the end: a room's floor laid after its shell is still one of the pieces the shell hides)
    for k, lst in style['finish'].items():
        if on.get(k):
            for x in lst:
                on[x] = False

    def shown(k, depth=0):
        # (a reference with an enable parent follows the parent, the other way when it's the opposite; its own
        # "initially disabled" is the parent's state at the start)
        p = pieces.get(k)
        if p is None or depth > 8:
            return False
        if p['parent'] and p['parent'] in pieces:
            return shown(p['parent'], depth + 1) != p['opp']
        return bool(on.get(k))
    items, inner, below, seen = [], [], [], set()
    for k, p in pieces.items():
        where = inner if p['cell'] == style.get('inside') else below if cellar and p['cell'] == style.get('cellar') else None
        if inside and where is not None and not p.get('outside') and shown(k):
            it = _inner(p)
            if it:
                at = (p['cell'], it['base'], tuple(round(v) for v in it['p'][:3]))
                if at not in seen:                  # (two list entries for one spot: the first)
                    seen.add(at)
                    it['ref'] = k
                    where.append(it)
        if not p.get('outside') or not shown(k) or p['type'] not in ('STAT', 'DOOR', 'MSTT', 'ACTI', 'SCOL', 'FURN'):
            continue
        # (Hearthfire's own building pieces and the doors: the site's logs, rocks and snow drifts follow the same
        # markers but belong to the place, not the house)
        if p['type'] != 'DOOR' and '_byoh\\' not in p['model'].lower():
            continue
        it = {'base': p['base'], 'p': p['p'], 's': p['s'], 'type': p['type'], 'edid': p['edid'], 'model': p['model'],
              'ref': k}
        if p['type'] == 'DOOR':
            it['door'] = True
            if p.get('tel'):
                it['tel'] = p['tel']
        items.append(it)
    lift = style.get('over_ground') or 0.0
    for it in items:
        it['p'] = it['p'][:2] + [round(it['p'][2] + lift, 2)] + it['p'][3:]
    want = set(extras or ())
    for ex in style.get('extras') or ():
        if ex['id'] in want:
            for it in ex['items']:
                items.append(dict(it, p=it['p'][:2] + [round(it['p'][2] + lift, 2)] + it['p'][3:], extra=ex['id']))
    out = {'items': items, 'rooms': rooms}
    if inside:
        out['inside'] = inner
    if cellar:
        out['cellar'] = below
    return out


INNER_TYPES = ('STAT', 'MSTT', 'FURN', 'CONT', 'LIGH', 'DOOR', 'MISC', 'BOOK', 'ALCH', 'INGR', 'WEAP', 'ARMO', 'SCRL',
               'KEYM', 'SLGM', 'APPA', 'FLOR', 'TREE', 'SCOL')
INNER_SKIP = ('holdingchest', 'stewardchest', 'mannequin', 'workbench', 'trigger', 'navcut', 'collision', 'blocker')


def _inner(p):
    """An interior reference as a prefab item, or None for what only the game's scripts use (workbenches, triggers,
    holding chests, mannequins, markers, navmesh cuts)."""
    if p['type'] not in INNER_TYPES:
        return None
    words = (p['name'] + ' ' + p['edid']).lower()
    if any(w in words for w in INNER_SKIP) or 'marker' in p['model'].lower() or (p['type'] == 'CONT' and p['vmad']):
        return None
    if not p['model'] and p['type'] != 'LIGH':
        return None
    it = {'base': p['base'], 'p': p['p'], 's': p['s'], 'type': p['type'], 'edid': p['edid'], 'model': p['model']}
    if p['type'] == 'DOOR':
        it['door'] = True
        if p.get('tel'):
            it['tel'] = p['tel']
    return it
