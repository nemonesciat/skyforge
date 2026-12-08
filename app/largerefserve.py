"""Large references in the editor (largerefs.py has the format and the reach): which placed things a world keeps in
full detail out to 11 x 11 cells. World > Large references... marks them by size; a placed thing's right-click marks or
unmarks it alone; Save writes the world's RNAM list (espwrite Writer._large_refs).

The marks: ED.meta '$largerefs|<world key>' = {reference key: True / False}, over what the world record lists already
(one Undo a change, kept in recovery and work in progress like any edit). Nothing is written to the placed things
themselves: a master's placement marked never becomes an override of it.

Routes: GET /api/largerefs?world=&min= (the state and what a threshold would mark), POST /api/largerefs {world, min,
mode add | exact | clear}, POST /api/largerefs/mark {keys, on}, GET /api/largerefs/ref?key= (one thing's state)."""
import struct

import largerefs as LR

S = None


def bind(server):
    global S
    S = server


def _mkey(world):
    return '$largerefs|' + world


def _world_of_cell(cell_key):
    """The world key a cell key's cell lies in, or None (an interior)."""
    try:
        w = S.GD.ext_cells.get(S.GD.from_key(cell_key))
    except Exception:
        return None
    return S.GD.key(w) if w is not None else None


def _obnd(base):
    """(x0, y0, z0, x1, y1, z1) of a base record (a new '+R' one: its own bounds if set, else the record it copies)."""
    try:
        if base.startswith('+R'):
            e = S.ED.records.get('%' + base) or {}
            v = e.get('OBND')
            if isinstance(v, (list, tuple)) and len(v) == 6:
                return tuple(v)
            base = e.get('_from') or base
        i, rec = S.GD.forms[S.GD.from_key(base)]
        b = S.GD.plugins[i].fields(rec).get('OBND')
        return struct.unpack('<6h', b) if b and len(b) == 12 else None
    except (KeyError, ValueError, TypeError):
        return None


def things(world):
    """Every placed thing standing in a world now (the load order's, the unsaved edits laid over, and the ones placed
    since): [(key, base key, pose [x y z rx ry rz], scale)]."""
    gd, ed = S.GD, S.ED
    wfid = gd.from_key(world)
    out = []
    seen = set()
    for (_x, _y), cell in gd.grid(wfid).items():
        for r in gd.refs(cell):
            if r['pos'] is None or r['base'] is None:
                continue
            k = gd.key(r['ref'])
            if k in seen:
                continue
            seen.add(k)
            st = ed.refs.get(k)
            if st and st.get('removed'):
                continue
            base = (st or {}).get('base') or gd.key(r['base'])
            p = list(st['p']) if st else list(r['pos']) + list(r['rot'])
            s = st.get('s', 1.0) if st else r['scale']
            out.append((k, base, p, s))
    for k, e in ed.new.items():
        if not isinstance(e, dict) or e.get('removed') or not e.get('cell'):
            continue
        if _world_of_cell(e['cell']) != world:
            continue
        out.append((k, e['base'], list(e['p']), e.get('s', 1.0)))
    return out


def listed(world):
    """The references listed as large for a world, every file's list together (each file lists only the references it
    adds or changes itself, measured on the DLC: Dawnguard's 284 are 265 of its own and 19 it overrides; the game
    puts the lists together)."""
    gd = S.GD
    try:
        w = gd.from_key(world)
        vers = gd.versions.get(w) or [gd.forms[w]]
    except (KeyError, ValueError):
        return set()
    out = set()
    for i, rec in vers:
        got, _own = LR.decode([d for t, d in _subs(gd.plugins[i], rec) if t == 'RNAM'])
        for f in got:
            try:
                out.add(gd.key(gd.to_global(i, f)))
            except Exception:
                pass
    return out


def _mine(k):
    """Whether this plugin will carry the placed thing: placed in these edits, changed in them, or the active file's."""
    if k.startswith('+') or k in S.ED.refs:
        return True
    try:
        i, _rec = S.GD.forms[S.GD.from_key(k)]
        return bool(S.ACTIVE) and S.GD.names[i] == S.ACTIVE.lower()
    except (KeyError, ValueError):
        return False


def _carry(keys, ch):
    """Marking a master's placement makes the plugin carry it (an override, unchanged), as Dawnguard does for its 19:
    only a file's own placements and overrides go in its list."""
    for k in keys:
        if not _mine(k):
            try:
                ch[k] = S._game_state(k)
            except Exception:
                pass


def _subs(plugin, rec):
    import tes4
    return list(tes4.iter_subrecords(plugin.data(rec)))


def marks(world):
    return dict(S.ED.meta.get(_mkey(world)) or {})


def large_set(world, things_=None):
    base = listed(world)
    m = marks(world)
    return {k for k in base | set(m) if m.get(k, k in base)}


def state(q):
    """GET /api/largerefs?world=&min=: what's marked now and what a size threshold would mark (counts a cell too)."""
    world = q.get('world') or ''
    if not world:
        raise ValueError('Which world? Open a place outside first.')
    mn = float(q.get('min') or LR.DEFAULT_MIN)
    cap = int(q.get('cap') or 0)
    th = things(world)
    now = large_set(world)
    per, per_now, would, sizes = {}, {}, 0, []
    for k, base, p, s in th:
        ob = _obnd(base)
        if not ob:
            continue
        cells, size = LR.footprint(ob, p, s)
        own = (int(p[0] // LR.CELL), int(p[1] // LR.CELL))
        if size >= mn and _mine(k):
            would += 1
            per[own] = per.get(own, 0) + 1
        if k in now:
            per_now[own] = per_now.get(own, 0) + 1
        sizes.append(size)
    if cap > 0:
        per = {c: min(n, cap) for c, n in per.items()}
        would = sum(per.values())
    ncells = max(1, len(S.GD.grid(S.GD.from_key(world))))
    return {'cap': cap, 'world': world, 'min': mn, 'things': len(th), 'marked': len(now), 'would': would,
            'per_cell': round(would / ncells, 2), 'per_cell_max': max(per.values()) if per else 0,
            'marked_per_cell': round(len(now) / ncells, 2), 'cells': ncells, 'game_rule': LR.DEFAULT_MIN,
            'game_per_cell': 3.0}


def apply_auto(body):
    """POST /api/largerefs {world, min, mode}: add = mark the plugin's own things at least min across (the rest as they
    are); exact = only those; clear = none of the plugin's own. One Undo. (The masters' large references are
    theirs: a master's placement is marked one at a time, which makes the plugin carry it.)"""
    world = body.get('world') or ''
    mode = body.get('mode') or 'add'
    mn = float(body.get('min') or LR.DEFAULT_MIN)
    base = listed(world)
    m = {}
    if mode == 'clear':
        m = {k: False for k in base if _mine(k)}
    else:
        cap = int(body.get('cap') or 0)
        cand = {}
        for k, b, p, s in things(world):
            if not _mine(k):
                continue            # (only the plugin's own: marking the masters' would override them all)
            ob = _obnd(b)
            if ob:
                size = LR.footprint(ob, p, s)[1]
                if size >= mn:
                    cand.setdefault((int(p[0] // LR.CELL), int(p[1] // LR.CELL)), []).append((size, k))
        big = set()
        for lst in cand.values():   # (at most cap a cell, the biggest: a dense mountain mustn't cost the frame rate)
            lst.sort(reverse=True)
            big.update(k for _s, k in (lst[:cap] if cap > 0 else lst))
        if mode == 'exact':
            m = {k: True for k in big - base}
            m.update({k: False for k in base - big if _mine(k)})
        else:
            m = dict(marks(world))
            for k in big:
                m[k] = True
    label = {'add': 'Large references: marked %d at least %d across' % (sum(1 for v in m.values() if v), mn),
             'exact': 'Large references: only things at least %d across' % mn,
             'clear': 'Large references: none'}.get(mode, 'Large references')
    ch = {_mkey(world): m or None}
    _carry([k for k, v in m.items() if v], ch)
    S.ED.apply(label, ch)
    return dict(state({'world': world, 'min': mn}), edits=S.ED.summary())


def mark(body):
    """POST /api/largerefs/mark {keys, on}: these placed things marked (on) or unmarked, each in its own world. One Undo."""
    on = bool(body.get('on'))
    ch = {}
    for k in body.get('keys') or []:
        cell = (S.ED.new.get(k) or {}).get('cell') if k.startswith('+') else None
        if cell is None:
            try:
                cell = S.GD.key(S.GD.ref_cell[S.GD.from_key(k)])
            except (KeyError, ValueError):
                continue
        w = _world_of_cell(cell)
        if not w:
            continue                        # (an interior has no large references)
        mk = _mkey(w)
        cur = ch.get(mk) or marks(w)
        cur[k] = on
        ch[mk] = cur
    if not ch:
        raise ValueError('Only things placed outside, in a world, can be large references.')
    if on:
        _carry(list(body.get('keys') or []), ch)
    S.ED.apply('Large reference' + (' on' if on else ' off'), ch)
    return {'edits': S.ED.summary()}


def ref_state(q):
    """GET /api/largerefs/ref?key=: {world, large, size} of one placed thing (for its right-click)."""
    k = q.get('key') or ''
    cell = (S.ED.new.get(k) or {}).get('cell') if k.startswith('+') else None
    if cell is None:
        try:
            cell = S.GD.key(S.GD.ref_cell[S.GD.from_key(k)])
        except (KeyError, ValueError):
            return {'world': None}
    w = _world_of_cell(cell)
    if not w:
        return {'world': None}
    m = marks(w)
    large = m[k] if k in m else (k in listed(w))
    return {'world': w, 'large': bool(large)}


def for_save():
    """{world key: [(reference key, own cell (x, y), [cells], size)]} for every world with marks, biggest first: what
    Save writes as the world's RNAM: this plugin's own large references only (the masters' lists stay theirs)."""
    out = {}
    for mk in list(S.ED.meta):
        if not mk.startswith('$largerefs|'):
            continue
        world = mk.split('|', 1)[1]
        now = large_set(world)
        ents = []
        for k, b, p, s in things(world):
            if k not in now or not _mine(k):
                continue
            ob = _obnd(b)
            if not ob:
                continue
            cells, size = LR.footprint(ob, p, s)
            ents.append((k, (int(p[0] // LR.CELL), int(p[1] // LR.CELL)), cells, size))
        ents.sort(key=lambda e: -e[3])
        out[world] = ents
    return out


GET = {'/api/largerefs': state, '/api/largerefs/ref': ref_state}
POST = {'/api/largerefs': apply_auto, '/api/largerefs/mark': mark}
