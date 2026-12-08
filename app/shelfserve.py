"""The shelf (View › Shelf, I): things to place, grouped by what they're for, with pictures.

"Here" is what places like the open one hold, learnt from the load order itself (no learning step first, after
Morrowind Workshop's palette, mapdata.palette): an interior's similar cells are the ones built from the same
architecture pieces (the more pieces shared, the more they count); outside, the cells round the open one (seven
by seven). What stands in them is counted once a cell, weighted, most first, sorted into groups by what it's for
(Furniture, Wall, Rugs, Containers, Lights, Food, Plants, Books, Weapons and armour, Clutter, Doors, People,
Pieces; outside Trees, Rocks, Plants…), and records that share a mesh fold under the most used of them. People
only when the game stands them in more than one cell (a named person placed once would be a second of them).

"Everything" is one kind of record at a time, the most placed first, with a search.

Both rest on one index made once a load in the background (~5 s over the game and DLC's 930,000 placed things):
which cells each base stands in, how often. The pictures are drawn in the page from the real meshes and kept here
(cache/thumbs/<load order>/), so a shelf opens with them the second time.

Part of the server (bound like the others: `S` is server.py as it runs)."""
import base64
import hashlib
import math
import os
import re
import struct
import threading
import time

import home
import nif
import survey

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- the index: which cells each base stands in ----------
_IX = {'gd': None, 'state': 'none', 'base_cells': None, 'cell_bases': None, 'uses': None, 'grid': None,
       'seconds': 0.0, 'error': ''}
_IX_LOCK = threading.Lock()


def _build(gd):
    import time
    t0 = time.time()
    base_cells, cell_bases, uses = {}, {}, {}
    grid = {}
    try:
        for cell, entries in list(gd.cell_refs.items()):
            here = {}
            for _rfid, entry in entries.items():
                if entry[1].tag == 'NAVM' or entry[1].flags & 0x20:     # (navmeshes; deleted references)
                    continue
                i, f = gd.ref_fields(entry)
                nm = f.get('NAME')
                if not nm or len(nm) < 4:
                    continue
                b = gd.to_global(i, struct.unpack_from('<I', nm)[0])
                here[b] = here.get(b, 0) + 1
            if not here:
                continue
            cell_bases[cell] = here
            for b, n in here.items():
                base_cells.setdefault(b, {})[cell] = n
                uses[b] = uses.get(b, 0) + n
        for c, w in gd.ext_cells.items():
            xy = gd.cell_grid(c)
            if xy:
                grid[(w, xy[0], xy[1])] = c
    except Exception as e:                  # (said on the shelf, and tried again at most every 20 s: never "Learning…"
        import traceback                    # for ever with the cause swallowed)
        traceback.print_exc()
        with _IX_LOCK:
            if _IX['gd'] is gd:
                _IX.update(state='failed', error='%s: %s' % (type(e).__name__, e), failed_at=time.time())
        return
    with _IX_LOCK:
        if _IX['gd'] is gd:
            _IX.update(state='ready', base_cells=base_cells, cell_bases=cell_bases, uses=uses, grid=grid,
                       seconds=round(time.time() - t0, 1), error='')


def waiting():
    """What the shelf says while there's no index: learning, or why it couldn't."""
    if _IX.get('state') == 'failed':
        return {'building': True, 'what': 'Could not learn what stands where (%s): trying again shortly.' % _IX['error']}
    return {'building': True, 'what': 'Learning what stands where in the game (a few seconds, once a load)…'}


def index():
    """The index for the game as loaded now, or None while it's being made (started on the first ask)."""
    gd = S.GD
    with _IX_LOCK:
        if _IX['gd'] is not gd:
            _IX.update(gd=gd, state='none', base_cells=None, cell_bases=None, uses=None, grid=None)
        if _IX['state'] == 'ready':
            return _IX
        if _IX['state'] == 'failed' and time.time() - _IX.get('failed_at', 0) > 20:
            _IX['state'] = 'none'
        if _IX['state'] == 'none':
            _IX['state'] = 'building'
            threading.Thread(target=_build, args=(gd,), daemon=True).start()
    return None


# ---------- what a thing is for ----------
GROUPS_IN = ['Furniture', 'Wall', 'Rugs', 'Containers', 'Lights', 'Food', 'Plants', 'Books', 'Weapons and armour',
             'Clutter', 'Doors', 'People', 'Things that work', 'Pieces', 'Effects']
GROUPS_OUT = ['Trees', 'Rocks', 'Plants', 'Fences and walls', 'Furniture', 'Containers', 'Lights', 'Clutter', 'Doors',
              'People', 'Things that work', 'Buildings', 'Pieces', 'Effects']
_WALL = re.compile(r'tapestr|banner|painting|plaque|trophy|mounted|wallshelf|wall_?shelf|weaponrack|weapon_?rack|'
                   r'shieldrack|shield_?plaque|mapwall|wallmap|wallhang|hanging|clothesline|antler|skull_?wall')
_LIGHT = re.compile(r'candle|lantern|brazier|torch|chandelier|firepit|fire_?pit|campfire|lamp|sconce|lightbeam')
_RUG = re.compile(r'rug|carpet|runner|peltfloor|pelt_?floor|linensheet|mat(_|\d|\.)|bearskin|hide_?rug')
_PLANT = re.compile(r'plants?\\|planter|flowerpot|pot_?plant|garden|herb|mushroom|vine|ivy|shrub|bush|fern|flower')
_FOOD = re.compile(r'food|bread|cheese|meat|fish|salmon|apple|cabbage|potato|leek|carrot|tomato|gourd|cake|'
                   r'wine|sweetroll|soup|stew|basket')    # (not 'pie', 'ale', 'mead': piece, scale, meadow)
_ROCK = re.compile(r'landscape\\(rocks|mountains|cliffs?|boulders?)\\|rock|boulder|cliff')
_FENCE = re.compile(r'fence|wall|palisade|railing|gate')
_TREEDIR = re.compile(r'landscape\\trees\\|\\trees?\\|tree')


def _box(fid):
    try:
        b = S.GD.fields(fid).get('OBND')
    except (KeyError, ValueError):
        return None
    return struct.unpack('<6h', b) if b and len(b) == 12 else None


def is_arch(btype, model):
    m = survey._norm(model)
    return btype in survey.ARCH_TYPES and m.startswith(survey.ARCH_FOLDERS)


def group_of(fid, outside):
    """The shelf group a base goes in, or None when it isn't one to offer (markers, sounds, navmesh)."""
    btype, edid, _name, model = S.GD.describe(fid)
    low = survey._norm(model)
    words = (low + ' ' + edid.lower())
    if btype in ('NAVM', 'IDLM', 'SOUN', 'ASPC', 'TXST', 'LVLN', 'LVLC', 'LVLI', 'HAZD', 'EXPL', 'PROJ', 'ARMA'):
        return None
    if btype not in ('LIGH',) and (S.is_marker(btype, edid, model) or 'marker' in edid.lower() or 'invisible' in words):
        return None
    if edid.lower().startswith('dummy'):
        return None                         # (the game's placeholders: DummyHelmet, DummyPotion…)
    if low.startswith('meshes\\effects\\') or (edid[:2].lower() == 'fx' and btype in ('STAT', 'MSTT', 'ACTI')):
        return 'Effects'                    # (mist, motes, splashes, birds: the game's effects, last)
    if btype in ('STAT', 'MSTT', 'SCOL', 'ACTI', 'FURN', 'DOOR', 'CONT', 'FLOR', 'TREE', 'MISC') and not model:
        return None
    if btype == 'NPC_':
        return 'People'
    if btype == 'DOOR':
        return 'Doors'
    if btype == 'CONT':
        return 'Containers'
    if btype == 'LIGH':
        return 'Lights'
    if btype == 'TREE' or (outside and _TREEDIR.search(low) and btype in ('STAT', 'MSTT')):
        return 'Trees' if outside else 'Plants'
    if btype == 'FLOR':                     # (in Skyrim: whatever is picked, herbs, but coin purses and fish too)
        if _FOOD.search(words) or 'deadanimals' in low or 'fish' in words:
            return 'Food' if not outside else 'Plants'
        return 'Clutter' if 'coin' in words else 'Plants'
    if btype == 'BOOK':
        return 'Books'
    if btype in ('WEAP', 'ARMO', 'AMMO'):
        return 'Weapons and armour'
    if btype in ('ALCH', 'INGR'):
        return 'Food' if _FOOD.search(words) and not outside else ('Plants' if _PLANT.search(words) else 'Clutter')
    if btype in ('MISC', 'SLGM', 'KEYM', 'SCRL'):
        return 'Food' if (_FOOD.search(words) and not outside) else 'Clutter'
    if btype == 'FURN':                     # (an ambush is furniture to the game: a spider's or a draugr's spot)
        return 'Things that work' if 'ambush' in words else 'Furniture'
    if btype in ('ACTI', 'TACT'):
        return 'Lights' if _LIGHT.search(words) else ('Things that work' if not low.startswith('meshes\\clutter') else 'Clutter')
    # (statics and movable statics)
    if is_arch(btype, model):
        if outside:
            if _ROCK.search(low):
                return 'Rocks'
            if _PLANT.search(low) or 'landscape\\grass' in low:
                return 'Plants'
            if _FENCE.search(low):
                return 'Fences and walls'
            return 'Buildings' if low.startswith('meshes\\architecture') else 'Pieces'
        return 'Pieces'
    if _LIGHT.search(words):
        return 'Lights'
    if _PLANT.search(words):
        return 'Plants'
    if outside and _ROCK.search(low):
        return 'Rocks'
    if outside and _FENCE.search(low):
        return 'Fences and walls'
    if not outside and _RUG.search(words):  # (by name: a flat box alone also caught a broken shelf lying down)
        return 'Rugs'
    if not outside and _WALL.search(words):
        return 'Wall'
    if 'meshes\\furniture' in low:
        return 'Furniture'
    if _FOOD.search(words) and not outside:
        return 'Food'
    return 'Clutter'


def item(fid, uses=None):
    """A base as a shelf tile: what to draw it with (the same as the Render Window's: model, type, light, actor)."""
    key = S.GD.key(fid)
    t = S.thing(key, fid, [0, 0, 0, 0, 0, 0], 1.0)
    b = _box(fid)
    out = {k: t[k] for k in ('bkey', 'base', 'type', 'name', 'model', 'light', 'actor', 'prim', 'box', 'marker') if k in t}
    out['key'] = key
    if b:
        out['size'] = [abs(b[3] - b[0]), abs(b[4] - b[1]), abs(b[5] - b[2])]
        out['lo'] = [min(b[0], b[3]), min(b[1], b[4]), min(b[2], b[5])]     # (the box's low corner from the origin: Draw floor)
    if uses is not None:
        out['uses'] = uses
    return out


def _fold(fids, scores, limit):
    """[(fid, [variant fids])]: bases sharing a mesh folded under the one most used, in score order."""
    by_model, out = {}, []
    for f in sorted(fids, key=lambda f: -scores[f]):
        m = survey._norm(S.GD.describe(f)[3])
        if m and m in by_model:
            by_model[m][1].append(f)
            continue
        e = [f, []]
        out.append(e)
        if m:
            by_model[m] = e
        if len(out) >= limit:
            break
    return out


# ---------- Here ----------

def _cell_now(cell_key):
    """[(base fid, model, type)] of what stands in the open cell now (its unsaved changes too)."""
    if cell_key.startswith('+C'):
        things = S.cell(cell_key)['things']
    else:
        things = S.cell_things(S.GD.from_key(cell_key))
    out = []
    for t in things:
        if t.get('state') == 'removed':
            continue
        try:
            fid = S._base_fid(t['bkey'])
        except (KeyError, ValueError):
            continue
        out.append((fid, t.get('model') or '', t.get('type')))
    return out


def scores_here(cell_key, ix, now=None):
    """(weights {cell: weight}, scores {base: score}, outside) for the open cell: the cells like it (an interior: those
    built from its own pieces, the more shared the more they count; outside: the 7 x 7 cells round it), and how much
    each base stands in them. Used by the shelf's Here and by Scatter's What's on floors like this (inside)."""
    gd = S.GD
    now = _cell_now(cell_key) if now is None else now
    outside = False
    weights = {}
    own = {f for f, _m, _t in now}
    if cell_key.startswith('+C'):
        place = S.ED.places.get(cell_key) or {}
        like = place.get('like')
        if place.get('kind') == 'world' or '|' in cell_key:
            outside = True
        if like:
            try:
                weights[gd.from_key(like)] = 3.0     # (a new interior: the cell it copies its look from)
            except (KeyError, ValueError):
                pass
        seed = None
    else:
        seed = gd.from_key(cell_key)
        outside = seed in gd.ext_cells
    if outside and seed is not None:
        w, xy = gd.ext_cells[seed], gd.cell_grid(seed)
        if xy:
            for dx in range(-3, 4):
                for dy in range(-3, 4):
                    c = ix['grid'].get((w, xy[0] + dx, xy[1] + dy))
                    if c is not None:
                        weights[c] = 3.0 if (dx, dy) == (0, 0) else 1.0 + (1.0 if abs(dx) <= 1 and abs(dy) <= 1 else 0)
    elif not outside:
        # (an interior: the cells built from its own pieces, the more shared the more they count)
        arch = {f for f, m, t in now if is_arch(t, m)}
        overlap = {}
        for a in arch:
            for c in ix['base_cells'].get(a, ()):
                if c != seed and c not in gd.ext_cells:
                    overlap[c] = overlap.get(c, 0) + 1
        for c in sorted(overlap, key=overlap.get, reverse=True)[:30]:
            weights[c] = weights.get(c, 0) + overlap[c]
        if seed is not None:
            weights[seed] = max(len(arch), 1)
    scores = {}
    for c, wt in weights.items():
        for b in ix['cell_bases'].get(c, ()):
            scores[b] = scores.get(b, 0) + wt
    for f in own:                           # (what's here already counts as at home here too)
        scores[f] = scores.get(f, 0) + 1
    return weights, scores, outside


def here(cell_key, per_group=48):
    """The groups for the open cell: {groups: [{name, items}], similar, outside} or {building: true}."""
    ix = index()
    if ix is None:
        return waiting()
    gd = S.GD
    now = _cell_now(cell_key)
    weights, scores, outside = scores_here(cell_key, ix, now)
    groups = {}
    for b in scores:
        if b not in gd.forms:
            continue
        if gd.forms[b][1].tag == 'NPC_' and len(ix['base_cells'].get(b, ())) < 2:
            continue                        # (a person the game stands in one place only: a second of them)
        g = group_of(b, outside)
        if g:
            groups.setdefault(g, []).append(b)
    order = GROUPS_OUT if outside else GROUPS_IN
    out = []
    for name in order:
        fids = groups.get(name)
        if not fids:
            continue
        rows = []
        for f, var in _fold(fids, scores, per_group):
            it = item(f, ix['uses'].get(f, 0))
            if var:
                it['variants'] = [item(v, ix['uses'].get(v, 0)) for v in var[:30]]
            rows.append(it)
        out.append({'name': name, 'items': rows})
    return {'groups': out, 'similar': len(weights), 'outside': outside}


# ---------- Everything ----------
KINDS = [('STAT', 'Statics'), ('FURN', 'Furniture'), ('CONT', 'Containers'), ('LIGH', 'Lights'), ('MISC', 'Clutter'),
         ('MSTT', 'Movable'), ('SCOL', 'Collections'), ('ACTI', 'Activators'), ('DOOR', 'Doors'), ('FLOR', 'Flora'),
         ('TREE', 'Trees'), ('BOOK', 'Books'), ('ALCH', 'Potions and food'), ('INGR', 'Ingredients'),
         ('WEAP', 'Weapons'), ('ARMO', 'Armour'), ('AMMO', 'Ammunition'), ('SLGM', 'Soul gems'), ('KEYM', 'Keys'),
         ('NPC_', 'People'), ('TACT', 'Talking activators')]


def everything(rtype, q='', limit=240):
    ix = index()
    if ix is None:
        return waiting()
    by, _words = S._types()
    q = (q or '').strip().lower()
    uses = ix['uses']
    fids = by.get(rtype, [])
    if q:
        fids = [f for f in fids if q in S.GD.edid(f).lower() or q in (S.GD.name(f) or '').lower()]
    fids = [f for f in fids if (rtype == 'LIGH' or S.drawable(f)) and group_of(f, False)]
    total = len(fids)
    scores = {f: uses.get(f, 0) for f in fids}
    rows = []
    for f, var in _fold(fids, scores, limit):
        it = item(f, uses.get(f, 0))
        if var:
            it['variants'] = [item(v, uses.get(v, 0)) for v in var[:30]]
        rows.append(it)
    return {'items': rows, 'total': total, 'kinds': [{'type': t, 'label': l} for t, l in KINDS]}


# ---------- pictures ----------

def _thumb_dir():
    names = '|'.join(S.GD.names) if S.GD else ''
    d = os.path.join(home.HOME, 'cache', 'thumbs', hashlib.sha1(names.encode('utf-8')).hexdigest()[:12])
    return d


def _thumb_path(tid):
    return os.path.join(_thumb_dir(), hashlib.sha1((tid or '').encode('utf-8')).hexdigest() + '.png')


def thumb_get(q):
    """A kept picture's bytes, or None."""
    if not S.GD or not q.get('id'):
        return None
    try:
        with open(_thumb_path(q['id']), 'rb') as f:
            return f.read()
    except OSError:
        return None


def thumb_put(body):
    """Keep a picture the page drew ({id, png: a data: URL}). Refused when it isn't a small PNG."""
    tid, data = body.get('id') or '', body.get('png') or ''
    if not tid or not data.startswith('data:image/png;base64,'):
        raise ValueError('Not a picture.')
    raw = base64.b64decode(data.split(',', 1)[1])
    if not raw.startswith(b'\x89PNG') or len(raw) > 400000:
        raise ValueError('Not a small PNG picture.')
    p = _thumb_path(tid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = '%s.%d.tmp' % (p, os.getpid())
    with open(tmp, 'wb') as f:
        f.write(raw)
    home.replace(tmp, p)
    return {'ok': True}


# ---------- Build: a kit's pieces by what they are (the owner, 7 Dec 2026: "are there no wall or floor options for
# here? building interiors by hand is too hard") ----------
# A kit = the folder its meshes are in, below meshes\ (dungeons\<kit>\<family> taken as the kit, architecture\<town>\
# <part>): the game builds each interior from one or two of them. Pieces are sorted by their names (file name and
# editor ID: the folder's own words, 'architecture', don't count), first match wins.
ROLES = [('Stairs', re.compile(r'stair|steps?\d|steps|ramp|ladder')),
         ('Doorways', re.compile(r'door|archway|arch\d|doorway|entr|gate|portcullis')),
         ('Windows', re.compile(r'window|wndw')),
         ('Corners', re.compile(r'corner|cor(in|out|ex)?\d|corin|corout|crn|incor|outcor')),
         ('Ceilings and roofs', re.compile(r'ceil|roof|rafter|top\d|dome')),
         ('Walls', re.compile(r'wall|side|exit|niche|alcove|panel')),
         ('Floors', re.compile(r'floor|flr|mid\d|mid$|midx|tile|plat|ground|base')),
         ('Halls', re.compile(r'hall|straight|str\d|end\d|endcap|jnc|junction|tee|xjoin|turn|bend|curve|tunnel')),
         ('Pillars and beams', re.compile(r'pillar|column|beam|post|support|brace|strut|pole')),
         ('Trim and details', re.compile(r'trim|cap|edge|lip|ledge|rail|banister|fence|molding|border'))]
ROLE_ORDER = ['Floors', 'Walls', 'Corners', 'Doorways', 'Stairs', 'Ceilings and roofs', 'Halls', 'Windows',
              'Pillars and beams', 'Trim and details', 'Other pieces']     # (shown in building order; matched in ROLES')
_KITS = {}


def _kit_of(model):
    m = survey._norm(model)
    parts = m.split('\\')[:-1]
    if not parts or parts[0] not in ('architecture', 'dungeons'):
        return None
    return '\\'.join(parts[:2] if parts[0] == 'dungeons' else parts[:3])


def _role(edid, model):
    words = (survey._norm(model).rsplit('\\', 1)[-1].rsplit('.', 1)[0] + ' ' + (edid or '')).lower()
    for name, rx in ROLES:
        if rx.search(words):
            return name
    return 'Other pieces'


def kits():
    """{kit: [base fids]} of the load order's building pieces (statics and movable statics with a model in a kit
    folder, drawable, not markers), made once a load."""
    key = (id(S.GD), len(S.GD.plugins))
    if key in _KITS:
        return _KITS[key]
    by, _w = S._types()
    out = {}
    for t in ('STAT', 'MSTT'):
        for f in by.get(t, ()):
            btype, edid, _n, model = S.GD.describe(f)
            k = _kit_of(model)
            if not k or 'marker' in edid.lower() or edid.lower().startswith('dummy') or not S.drawable(f):
                continue
            out.setdefault(k, []).append(f)
    out = {k: v for k, v in out.items() if len(v) >= 8}
    _KITS.clear()
    _KITS[key] = out
    return out


def _kit_label(k):
    parts = k.split('\\')[1:]
    return ' › '.join(p[:1].upper() + p[1:] for p in parts)


def build(cell_key='', kit='', q=''):
    """The Build tab: {kits: [{id, label, n}], kit, groups: [{name, items}]}. With no kit asked, the open place's own
    (the kit most of its building pieces come from, a new interior's 'like' cell's when it has none yet)."""
    ix = index()
    if ix is None:
        return waiting()
    K = kits()
    uses = ix['uses']
    totals = {k: sum(uses.get(f, 0) for f in v) for k, v in K.items()}
    if not kit or kit not in K:
        count = {}
        try:
            now = _cell_now(cell_key) if cell_key else []
        except (KeyError, ValueError):
            now = []
        for f, m, _t in now:
            k = _kit_of(m)
            if k in K:
                count[k] = count.get(k, 0) + 1
        if not count and cell_key.startswith('+C'):
            like = (S.ED.places.get(cell_key) or {}).get('like')
            if like:
                try:
                    for t in S.cell_things(S.GD.from_key(like)):
                        k = _kit_of(t.get('model'))
                        if k in K:
                            count[k] = count.get(k, 0) + 1
                except (KeyError, ValueError):
                    pass
        kit = max(count, key=count.get) if count else (max(totals, key=totals.get) if totals else '')
    fids = K.get(kit, [])
    q = (q or '').strip().lower()
    if q:
        fids = [f for f in fids if q in S.GD.edid(f).lower() or q in survey._norm(S.GD.describe(f)[3])]
    groups = {}
    for f in fids:
        btype, edid, _n, model = S.GD.describe(f)
        groups.setdefault(_role(edid, model), []).append(f)
    out = []
    for name in ROLE_ORDER:
        g = groups.get(name)
        if not g:
            continue
        scores = {f: uses.get(f, 0) for f in g}
        rows = []
        for f, var in _fold(g, scores, 200):
            it = item(f, uses.get(f, 0))
            if var:
                it['variants'] = [item(v, uses.get(v, 0)) for v in var[:30]]
            rows.append(it)
        out.append({'name': name, 'items': rows})
    order = sorted(K, key=lambda k: (k.split('\\')[0] != 'dungeons' and k.split('\\')[0] != 'architecture', -totals[k]))
    return {'kits': [{'id': k, 'label': _kit_label(k), 'n': len(K[k]), 'top': k.split('\\')[0]} for k in order],
            'kit': kit, 'groups': out}



# ---------- Walls round a drawn floor: where the game stands each wall and corner of a kit beside its floor ----------
# For every placement of a kit's wall or corner piece in the game's interiors, the nearest floor tile of the kit that
# is one square across (the drawn floor's size): where that tile's middle lies in the piece's own frame (turned back by
# the piece's turn) and how high its top is. A wall has one such tile beside it, a corner one in the room's corner;
# the commonest answer (to 16 units) is the piece's fit. The page then turns each piece so that tile is its drawn
# square, which puts it on the edge the game would, facing in (measured, not guessed from the mesh: Skyrim's pieces
# face every which way).
_FIT = {}


def _turn_back(dx, dy, rz):
    """A world offset in the frame of a thing turned rz (the game's: local -> world is (lx cos + ly sin,
    -lx sin + ly cos))."""
    c, s = math.cos(rz), math.sin(rz)
    return dx * c - dy * s, dx * s + dy * c


# (what a piece is, by where it stands over the nearest floor tile: its height over the tile's walking surface and how
# many of that tile's sides have no floor beyond (the room's edge))
SLOTS = {'wall': (('Walls',), 1, -128, 64), 'corner': (('Corners',), 2, -128, 64), 'doorway': (('Doorways',), 1, -128, 64),
         'roof': (('Ceilings and roofs',), 1, 128, 640), 'roofcorner': (('Ceilings and roofs', 'Corners'), 2, 128, 640),
         'ceiling': (('Ceilings and roofs',), 0, 128, 640)}


def kit_fit(kit, step, floor=''):
    """How the game stands the kit's pieces round floors `step` across, measured over its own interiors:
    {pieces: {key: {v: [lx, ly, dz], open: [[x, y]...], size, n, share, role, slot}}, step, storey, upper (the floor
    piece of the storeys above), wall, corner, doorway, roof, roofcorner, ceiling, stair (keys), items}. v is the
    floor tile's middle in the piece's own frame (dz its walking height under the piece's origin), open the tile's
    sides with no floor beyond, in the piece's frame. A stair is a piece about a storey tall standing on a tile of one
    storey and reaching the next. With `floor` (the floor piece being drawn with) only the game's rooms built with it
    are measured: one kit folder holds several families (Whiterun's has houses, Dragonsreach's cellars, shops, the
    temple) and a house floor should get a house's walls."""
    step = int(step)
    # (a floor named: its own kit, from its model's folder: the brush started from the shelf's Everything tab, or the
    # Build tab showing another kit, still gets that floor's walls; a tester, 8 Dec 2026)
    if floor:
        try:
            k2 = _kit_of(S.GD.describe(S.GD.from_key(floor))[3])
        except (KeyError, ValueError):
            k2 = None
        if k2 and k2 in kits():
            kit = k2
    ck = (id(S.GD), kit, step, floor)
    if ck in _FIT:
        return _FIT[ck]
    ix = index()
    if ix is None:
        return waiting()
    K = kits().get(kit, [])
    roles, floors = {}, set()
    for f in K:
        btype, edid, _n, model = S.GD.describe(f)
        r = _role(edid, model)
        b = _box(f)
        if not b:
            continue
        if r == 'Floors' and abs(abs(b[3] - b[0]) - step) <= 8 and abs(abs(b[4] - b[1]) - step) <= 8:
            floors.add(f)
        elif r != 'Floors':
            roles[f] = r
    cells = {}
    try:
        ff = S.GD.from_key(floor) if floor else None
    except (KeyError, ValueError):
        ff = None
    for f in [ff] if ff in floors else [f for f in roles if roles[f] in ('Walls', 'Corners')] or roles:
        for c in list(ix['base_cells'].get(f, ()))[:40 if ff is None else 80]:
            if c not in S.GD.ext_cells:
                cells[c] = cells.get(c, 0) + 1
    seen, storeys, uppers, climb = {}, {}, {}, {}
    for c in sorted(cells, key=cells.get, reverse=True)[:80]:
        try:
            refs = S.GD.refs(c)
        except (KeyError, ValueError):
            continue
        tiles = []
        for r in refs:
            if r['base'] in floors and r['pos'] is not None:
                b = _box(r['base'])
                rz = (r.get('rot') or (0, 0, 0))[2]
                cx, cy = (b[0] + b[3]) / 2, (b[1] + b[4]) / 2
                wx, wy = _turn_back(cx, cy, -rz)            # (the box's middle, turned with the tile)
                # (where one walks: a slab's top; a room module (floor and ceiling in one, Nordic tombs) its bottom)
                walk = max(b[2], b[5]) if abs(b[5] - b[2]) <= 64 else min(b[2], b[5])
                tiles.append((r['pos'][0] + wx, r['pos'][1] + wy, r['pos'][2] + walk, r['base']))
        if not tiles:
            continue
        # (storeys: tiles over tiles)
        for t0 in tiles:
            for t1 in tiles:
                dz = t1[2] - t0[2]
                if abs(t0[0] - t1[0]) < step / 4 and abs(t0[1] - t1[1]) < step / 4 and 128 <= dz <= 1024:
                    k = round(dz / 8) * 8
                    storeys[k] = storeys.get(k, 0) + 1
                    uppers[t1[3]] = uppers.get(t1[3], 0) + 1

        def floored(x, y, z):
            return any(abs(t[0] - x) < step / 4 and abs(t[1] - y) < step / 4 and abs(t[2] - z) < 64 for t in tiles)
        for r in refs:
            if r['base'] not in roles or r['pos'] is None:
                continue
            x, y, z = r['pos']
            b = _box(r['base'])
            # (the tile it belongs to: level with it or below it; nearest across, then in height)
            under = [t for t in tiles if -128 <= z + min(b[2], b[5]) - t[2] <= 700]
            if not under:
                continue
            near = min(under, key=lambda t: (t[0] - x) ** 2 + (t[1] - y) ** 2 + ((t[2] - z) * 2) ** 2)
            if (near[0] - x) ** 2 + (near[1] - y) ** 2 > (step * 1.2) ** 2:
                continue
            rz = (r.get('rot') or (0, 0, 0))[2]
            lx, ly = _turn_back(near[0] - x, near[1] - y, rz)
            v = (round(lx / 16) * 16, round(ly / 16) * 16, round((z - near[2]) / 4) * 4)
            open_ = []
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if not floored(near[0] + dx * step, near[1] + dy * step, near[2]):
                    ox, oy = _turn_back(dx, dy, rz)
                    open_.append((round(ox), round(oy)))
            if len(open_) <= 2:
                key = (v, tuple(sorted(open_)))
                d = seen.setdefault(r['base'], {})
                d[key] = d.get(key, 0) + 1
            # (a climb: about a storey tall, from this tile's level to a tile above it)
            h = abs(b[5] - b[2])
            if roles[r['base']] == 'Stairs' and min(abs(b[3] - b[0]), abs(b[4] - b[1])) >= 48 and 160 <= h <= 1100 and abs(z + min(b[2], b[5]) - near[2]) <= 64 and any(
                    abs(t[2] - near[2] - h) <= 96 and (t[0] - x) ** 2 + (t[1] - y) ** 2 <= (max(abs(b[3] - b[0]), abs(b[4] - b[1])) / 2 + step) ** 2
                    for t in tiles):
                d = climb.setdefault(r['base'], {})
                d[v] = d.get(v, 0) + 1
    storey = max(storeys, key=storeys.get) if sum(storeys.values()) >= 4 else None
    upper = max(uppers, key=uppers.get) if uppers and storey else None
    out = {}
    for f, d in seen.items():
        (v, m), n = max(d.items(), key=lambda kv: kv[1])
        if n < 2:
            continue
        b = _box(f)
        out[S.GD.key(f)] = {'v': list(v), 'open': [list(x) for x in m], 'size': [abs(b[3] - b[0]), abs(b[4] - b[1]), abs(b[5] - b[2])],
                            'n': sum(d.values()), 'share': round(n / sum(d.values()), 2), 'role': roles[f],
                            'bottom': v[2] + min(b[2], b[5])}     # (its box's foot over the tile: a roof's origin may be on the floor)

    def fits(e, slot):
        rs, n_open, z0, z1 = SLOTS[slot]
        if e['role'] not in rs or len(e['open']) != n_open or not z0 <= e['bottom'] <= z1 or e['share'] < 0.3:
            return False
        if max(abs(e['v'][0]), abs(e['v'][1])) > step / 2 + 16:
            return False                # (standing on a square of its own: a kit built of whole tiles, Nordic tombs')
        sx, sy = e['size'][0], e['size'][1]
        if n_open == 1:
            along = sy if e['open'][0][0] else sx     # (it runs across the side it stands on)
            return 0.85 * step <= along <= 1.15 * step
        if n_open == 0:
            return 0.85 * step <= min(sx, sy) and max(sx, sy) <= 1.15 * step
        return max(sx, sy) <= 1.15 * step
    best = {}
    for k, e in out.items():
        for slot in SLOTS:
            if fits(e, slot) and (slot not in best or e['n'] * e['share'] > out[best[slot]]['n'] * out[best[slot]]['share']):
                best[slot] = k
    for k, slot in [(k, sl) for sl, k in best.items()]:
        out[k]['slot'] = slot
    # (the stair: the commonest climb; where its foot tile lies in its frame)
    stair = None
    if storey and climb:
        f = max(climb, key=lambda f: sum(climb[f].values()))
        if sum(climb[f].values()) >= 2:
            v, n = max(climb[f].items(), key=lambda kv: kv[1])
            b = _box(f)
            stair = S.GD.key(f)
            out[stair] = {'v': list(v), 'open': [], 'size': [abs(b[3] - b[0]), abs(b[4] - b[1]), abs(b[5] - b[2])],
                          'box': list(b), 'n': sum(climb[f].values()), 'share': round(n / sum(climb[f].values()), 2),
                          'role': roles[f], 'slot': 'stair'}
    got = {'pieces': out, 'step': step, 'storey': storey, 'upper': S.GD.key(upper) if upper else None, 'stair': stair}
    got.update({slot: best.get(slot) for slot in SLOTS})
    got['items'] = {k: item(S.GD.from_key(k)) for k in [got[s] for s in list(SLOTS) + ['stair', 'upper']] if k}
    _FIT[ck] = got
    return got


_BEST = {}


def best_floor(kit, step=256):
    """The floor to start drawing a kit with: of its most used floors `step` across, the one whose rooms in the game give
    the fullest set to build with (a wall, a corner, a doorway, stairs, a storey above, a roof), so a new room starts as
    a house would and not as the cellar or the temple sharing the kit's folder (Whiterun's most used floor is
    Dragonsreach's stone, whose 'walls' are dungeon alcoves)."""
    step = int(step)
    ck = (id(S.GD), kit, step)
    if ck in _BEST:
        return _BEST[ck]
    ix = index()
    if ix is None:
        return waiting()
    uses = ix['uses']
    floors = []
    for f in kits().get(kit, []):
        btype, edid, _n, model = S.GD.describe(f)
        b = _box(f)
        if _role(edid, model) == 'Floors' and b and abs(abs(b[3] - b[0]) - step) <= 8 and abs(abs(b[4] - b[1]) - step) <= 8:
            floors.append(f)
    fits = {}
    for f in sorted(floors, key=lambda f: -uses.get(f, 0))[:6]:
        fit = kit_fit(kit, step, S.GD.key(f))
        if fit.get('building'):
            return fit
        fits[S.GD.key(f)] = fit
    # (a floor the game lays as another floor's upstairs (Whiterun's loft) isn't one to start a ground floor with)
    uppers = {fit.get('upper') for k, fit in fits.items() if fit.get('upper') and fit.get('upper') != k}
    best, score = None, -1
    for k, fit in fits.items():
        p = fit['pieces']
        s = sum(min(p[fit[x]]['n'], 40) * p[fit[x]]['share'] for x in ('wall', 'corner', 'doorway') if fit.get(x))
        s += 20 * bool(fit.get('stair')) + 20 * bool(fit.get('upper')) + 10 * bool(fit.get('roof'))
        if k in uppers:
            s -= 1000
        if s > score:
            best, score = k, s
    got = {'floor': best, 'item': item(S.GD.from_key(best)) if best else None}
    _BEST[ck] = got
    return got


_STEM = re.compile(r'(?:\d+[a-z]{0,4})+$', re.I)     # (01, 01ice, 01WinA: not '1wayStairs256' down to 'NorHallBg')


_TEX = {}       # (model path -> its colour textures, lower case; kept for the load)


def _textures(model):
    """The colour textures a model's shapes use (the first of each texture set), lower case; empty if unreadable."""
    m = survey._norm(model or '')
    if not m:
        return set()
    if m not in _TEX:
        out = set()
        try:
            n = nif.Nif(S.model_bytes('meshes\\' + m))
            for i, t in enumerate(n.types):
                if t == 'BSShaderTextureSet':
                    tx = (n.block(i) or {}).get('textures') or []
                    if tx and tx[0]:
                        out.add(tx[0].lower().replace('/', '\\'))
        except Exception:
            pass
        _TEX[m] = out
    return _TEX[m]


def similar(key, limit=60):
    """Records like this one, to swap a placed thing through in place (a tester, 8 Dec 2026, from a CK user's stream:
    a rock cycled through its kin in the Render Window): the same kind of record with its model in the same folder,
    of the same editor ID family (RockCliff01..09, WRIntWallStr01 and WRIntWallStr01WinA: trailing numbers and the
    letters after them dropped); when the family is the record alone, the rest of its folder. Each a shelf tile
    (model, size), in editor ID order, the record itself among them: {items, at}."""
    fid = S.GD.from_key(key)
    btype, edid, _n, model = S.GD.describe(fid)
    folder = survey._norm(model).rsplit('\\', 1)[0] if model else ''
    if not folder:
        return {'items': [item(fid)], 'at': 0}
    by, _w = S._types()
    stem = _STEM.sub('', edid or '').lower()
    same, near = [], []
    for f in by.get(btype, ()):
        t, e, _x, m = S.GD.describe(f)
        if not m or survey._norm(m).rsplit('\\', 1)[0] != folder:
            continue
        low = (e or '').lower()
        if 'marker' in low or low.startswith('dummy') or not S.drawable(f):
            continue
        (same if stem and low.startswith(stem) else near).append(f)
    # (the rest of the folder only when about the same size: a town folder holds chimneys, bowls and dock ramps alike;
    # a tester, 8 Dec 2026, swapped a chimney through all of them)
    def dims(f):
        b = _box(f)
        return sorted(abs(b[a + 3] - b[a]) for a in range(3)) if b else None
    mine = dims(fid)
    like = lambda d: mine and d and all(min(x, y) >= 0.6 * max(x, y) or max(x, y) < 8 for x, y in zip(mine, d))
    # (made of the same stuff first: the folder's things sharing a colour texture, whatever their size, as the CK
    # user's swap seemed to go (a tester, 8 Dec 2026); else those of about its size)
    sharing = []
    if len(same) < 2 and near:
        mine_t = _textures(model)
        sharing = [f for f in near if mine_t and _textures(S.GD.describe(f)[3]) & mine_t]
    near = sharing or [f for f in near if like(dims(f))]
    pick = same if len(same) >= 2 else same + near
    key_of = lambda f: [int(p) if p.isdigit() else p for p in re.split(r'(\d+)', (S.GD.edid(f) or '').lower())]
    pick = sorted(set(pick) | {fid}, key=key_of)
    if len(pick) > limit:
        i = pick.index(fid)
        lo = max(0, min(i - limit // 2, len(pick) - limit))
        pick = pick[lo:lo + limit]
    return {'items': [item(f) for f in pick], 'at': pick.index(fid)}


GET = {'/api/similar': lambda q: similar(q['key']),
       '/api/shelf/bestfloor': lambda q: best_floor(q['kit'], q.get('step') or 256),
       '/api/shelf': lambda q: here(q['cell']) if q.get('mode', 'here') == 'here'
       else build(q.get('cell', ''), q.get('kit', ''), q.get('q', '')) if q.get('mode') == 'build'
       else everything(q.get('type') or 'STAT', q.get('q', '')),
       '/api/shelf/fit': lambda q: kit_fit(q['kit'], q.get('step') or 256, q.get('floor', ''))}
