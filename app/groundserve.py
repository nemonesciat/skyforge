"""The ground: edits to a cell's land, its textures, and height maps out and back in.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import json
import os

import assets
import land
import outside
import pngio

S = None            # (server.py)


def bind(server):
    global S
    S = server


# ---------- height maps: the ground of a square of cells as a 16-bit greyscale PNG, out and back in ----------
HM_PX = 32                  # (pixels a cell: its 33 grid points, the edge one shared with the next cell)


def _hm_area(world, x0, y0, n):
    n = max(1, min(64, n))
    xys = [(x, y) for y in range(y0, y0 + n) for x in range(x0, x0 + n)]
    cells = {}
    for i in range(0, len(xys), 64):
        for c in S.world_cells(world, xys[i:i + 64], things=False):
            if c.get('cell') and c.get('land'):
                cells[(c['x'], c['y'])] = c
    return n, cells


def heightmap_export(world, x0, y0, n):
    """(PNG bytes, file name): cells x0..x0+n-1, y0.. as one image, north at the top, (n*32+1) pixels a side; the
    height range and where it came from are in its text, so importing it puts it back exactly."""
    n, cells = S._hm_area(world, x0, y0, n)
    if not cells:
        raise ValueError('There\'s no ground in those cells.')
    side = n * S.HM_PX + 1
    grid = [None] * (side * side)
    for (x, y), c in cells.items():
        h = c['land']['h']
        for r in range(33):
            for k in range(33):
                gx, gy = (x - x0) * S.HM_PX + k, (y - y0) * S.HM_PX + r
                grid[(side - 1 - gy) * side + gx] = h[r * 33 + k]
    known = [v for v in grid if v is not None]
    lo, hi = min(known), max(known)
    if hi - lo < 1:
        hi = lo + 1
    vals = [0 if v is None else int(round((v - lo) / (hi - lo) * 65535)) for v in grid]
    info = {'world': world, 'x0': x0, 'y0': y0, 'n': n, 'min': lo, 'max': hi}
    name = 'heightmap %s %d,%d x%d.png' % ((S.GD.edid(S.GD.from_key(world)) if not world.startswith('+C') else
                                             S.own_world(world).get('edid', 'world')), x0, y0, n)
    return pngio.write_gray16(side, side, vals, {'skyforge': json.dumps(info)}), name


def heightmap_import(body):
    """A height map onto the ground (one Undo). A map Skyforge made goes back where it came from, with its heights;
    another tool's covers the square of n cells from x0, y0 (the page sends the cells round the camera) between
    body's low and high heights. Things standing on the ground are left where they are."""
    import base64
    w, h, vals, text = pngio.read(base64.b64decode(body['png']))
    info = {}
    try:
        info = json.loads(text.get('skyforge', '{}'))
    except ValueError:
        pass
    world = body['world']
    if info and info.get('world') == world and not body.get('here'):
        x0, y0, n, lo, hi = info['x0'], info['y0'], info['n'], info['min'], info['max']
    else:
        x0, y0, n = int(body['x0']), int(body['y0']), int(body.get('n', 9))
        lo = float(body['min']) if body.get('min') not in (None, '') else info.get('min')
        hi = float(body['max']) if body.get('max') not in (None, '') else info.get('max')
        if lo is None or hi is None:
            raise ValueError('Give the lowest and highest heights the image stands for.')
    n, cells = S._hm_area(world, x0, y0, n)
    side = n * S.HM_PX + 1

    def sample(gx, gy):                 # (the image stretched over the square, north at its top)
        fx = gx / (side - 1) * (w - 1)
        fy = (side - 1 - gy) / (side - 1) * (h - 1)
        c0, r0 = min(w - 2, int(fx)) if w > 1 else 0, min(h - 2, int(fy)) if h > 1 else 0
        tx, ty = fx - c0, fy - r0
        p = lambda r, c: vals[min(h - 1, r) * w + min(w - 1, c)]
        v = (p(r0, c0) * (1 - tx) + p(r0, c0 + 1) * tx) * (1 - ty) + (p(r0 + 1, c0) * (1 - tx) + p(r0 + 1, c0 + 1) * tx) * ty
        return lo + v * (hi - lo)
    changes = {}
    for (x, y), c in cells.items():
        L = c['land']
        hs = [round(sample((x - x0) * S.HM_PX + k, (y - y0) * S.HM_PX + r), 2) for r in range(33) for k in range(33)]
        changes['#' + c['cell']] = {'h': hs, 'c': L.get('c'), 'q': L['q'], 'hide': int(L.get('hide') or 0)}
    if not changes:
        raise ValueError('There\'s no ground in those cells.')
    S.ED.apply('Import height map', changes)
    return {'edits': S.ED.summary(), 'cells': len(changes), 'x0': x0, 'y0': y0, 'n': n}


def own_world_png(key):
    import relief
    pl = S.own_world(key)
    px = outside.PX
    x0, y0, x1, y1 = relief.bounds(pl)
    nx, ny = x1 - x0 + 1, y1 - y0 + 1
    heights = [[None] * (nx * px) for _ in range(ny * px)]
    water = [[None] * (nx * px) for _ in range(ny * px)]
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            e = S.ED.land.get('#%s|%d,%d' % (key, x, y))          # (the ground as made or brushed, else the map's or level)
            outside.put_cell(heights, water, e['h'] if e and e.get('h') else relief.base_heights(pl, x, y),
                             (x - x0) * px, (y1 - y) * px, pl['water'])
    return outside.relief_png(nx * px, ny * px, heights, water)


# ---------- the ground: edits to a cell's land ----------

_landtex = []


def land_textures():
    """Every landscape texture (LTEX) the load order has: key, editor ID, picture."""
    if not S._landtex:
        cache = {}
        for f, (_i, r) in S.GD.forms.items():
            if r.tag == 'LTEX':
                tex = land.texture_of_fid(S.GD, f, cache)
                if tex:
                    S._landtex.append({'key': S.GD.key(f), 'edid': S.GD.edid(f), 'tex': tex})
        S._landtex.sort(key=lambda t: t['edid'].lower())
    return S._landtex


def _height_in(h, cx, cy, x, y):
    """The ground's height at (x, y) from a cell's 33 x 33 heights (rows from the south), the cell at grid cx, cy."""
    fx = min(32.0, max(0.0, (x - cx * 4096) / 128.0))
    fy = min(32.0, max(0.0, (y - cy * 4096) / 128.0))
    c0, r0 = min(31, int(fx)), min(31, int(fy))
    tx, ty = fx - c0, fy - r0
    p = lambda r, k: h[r * 33 + k]
    return (p(r0, c0) * (1 - tx) + p(r0, c0 + 1) * tx) * (1 - ty) + (p(r0 + 1, c0) * (1 - tx) + p(r0 + 1, c0 + 1) * tx) * ty


def _borrowed(c):
    """A city cell whose ground is its parent world's in the game: no LAND, or only one the active plugin gave it
    (espwrite.Writer._borrowed, the same rule)."""
    GD = S.GD
    if c not in GD.land:
        return True
    i, rec = GD.land[c]
    vs = GD.versions.get(GD.to_global(i, rec.formid))
    first = vs[0][0] if vs else i
    return bool(S.ACTIVE) and os.path.basename(GD.plugins[first].path).lower() == S.ACTIVE.lower()


def _parent_land_cell(c):
    GD = S.GD
    w = GD.ext_cells.get(c)
    pw = GD.parent_world(w, 1) if w is not None else None
    xy = GD.cell_grid(c)
    if pw is None or pw == w or not xy:
        return None
    pc = GD.land_cell(pw, *xy)
    return pc if pc is not None and pc != c and pc in GD.land else None


def _parent_things_follow(changes):
    """A walled city's cell drawn on its parent world's ground (most of Whiterun's on Tamriel's): Save writes the edit
    to the parent's cell too, and the game draws THAT outside the walls, with the parent world's own copies of the
    road, rocks and walls standing on it. The brush only moved the city's copies (what it draws), so the parent's
    things are moved here by the same rule, in the same Undo (a tester, 6 Dec 2026: the road floated in the game over
    ground that sat flat under it in Skyforge). Not when the parent's cell has an edit of its own: Save keeps that one
    and the city's never reaches it."""
    GD, ED = S.GD, S.ED
    for key, L in list(changes.items()):
        if not key.startswith('#') or key[1:].startswith('+C') or not isinstance(L, dict) or not L.get('h'):
            continue
        try:
            c = GD.from_key(key[1:])
        except (KeyError, ValueError):
            continue
        if c not in GD.ext_cells or not _borrowed(c):
            continue
        xy = GD.cell_grid(c)
        pc = _parent_land_cell(c)
        if pc is None or '#' + GD.key(pc) in ED.land or '#' + GD.key(pc) in changes:
            continue
        was = (ED.land.get(key) or {}).get('h') or land.decode(GD, GD.land[pc], {})['h']
        now = L['h']
        pw = GD.ext_cells.get(pc)
        fids = list(GD.cell_refs.get(pc, {}))
        if pw is not None:
            fids += [f for f in GD.persistent_in(pw, *xy) if f not in fids]
        for rf in fids:
            rk = GD.key(rf)
            if rk in changes:
                continue
            try:
                cur = S._ref_state(rk)
            except Exception:
                continue
            if cur.get('removed') or not cur.get('p'):
                continue
            x, y, z = cur['p'][:3]
            if int(x // 4096) != xy[0] or int(y // 4096) != xy[1]:
                continue
            a, b = _height_in(was, xy[0], xy[1], x, y), _height_in(now, xy[0], xy[1], x, y)
            # (only what stands on the ground, as the page's brush: not a bird in the sky or a lantern on a pole)
            if abs(b - a) < 0.5 or abs(z - a) > 200:
                continue
            p = list(cur['p'])
            p[2] = round(z + b - a, 2)
            changes[rk] = dict(cur, p=p)


def land_edit(body):
    """One stroke of the Ground brush: the cells it touched, as they now are, and the things it moved: one Undo."""
    changes = {}
    for c in body['cells']:
        key = c['cell']
        if not key.startswith('+C'):
            fid = S.GD.from_key(key)
            if fid not in S.GD.land:
                # (a city cell that shows its parent world's ground, as most of Whiterun's do: it keeps the edit
                # and gets ground of its own on Save)
                xy, w = S.GD.cell_grid(fid), S.GD.ext_cells.get(fid)
                if not xy or w is None or S.GD.land_cell(w, *xy) is None:
                    raise ValueError('%s has no ground to change.' % key)
        L = c['land']
        if len(L['h']) != 1089 or len(L['q']) != 4:
            raise ValueError('That isn\'t a cell\'s ground.')
        changes['#' + key] = {'h': [round(float(x), 2) for x in L['h']], 'c': L.get('c'), 'q': L['q'],
                              'hide': int(L.get('hide') or 0) & 0xF}
    for m in body.get('moves', []):
        cur = S._ref_state(m['key'])
        changes[m['key']] = dict(cur, p=[float(x) for x in m['p']])
    if body.get('follow', True):          # (the Ground card's 'Things on the ground move with it', off = they stay)
        _parent_things_follow(changes)
    S.nav_follow_ground(changes)              # (the cells' navmeshes go up and down with the ground: the same Undo)
    S.ED.apply(body.get('label', 'Ground'), changes)
    return {'edits': S.ED.summary()}


# ---------- Scatter's footprints: how far apart its records' things stand, known before any is drawn ----------
def scatter_feet(keys):
    """{record key: footprint radius} from each record's OBND (0.4 of its widest side, as ground.js gbFoot measures a
    drawn one), so Full radius spaces its first stroke as it does the later ones (a tester, 3 Dec 2026: the first click
    filled thick with a guessed size, the next ones thin with the measured one). None where a record has no bounds."""
    import struct
    out = {}
    for k in keys:
        try:
            b = S.GD.fields(S._base_fid(k)).get('OBND')
        except (KeyError, ValueError):
            b = None
        w = 0
        if b and len(b) == 12:
            x1, y1, _z1, x2, y2, _z2 = struct.unpack('<6h', b)
            w = max(x2 - x1, y2 - y1)
        if w <= 0:
            # (empty bounds: 10 of the game's 33 grass records, FieldGrass02 among them, have all zeros. The page then
            # guessed 16 for the first stroke and measured the drawn clump for the next, so one patch came out thick
            # and the next thin with the same settings; a tester, 3 Dec 2026. The mesh's own box instead.)
            try:
                m = S.GD.fields(S._base_fid(k)).get('MODL')
                if m:
                    path = m.split(b'\0')[0].decode('latin-1')
                    path = path if path.lower().startswith('meshes\\') else 'meshes\\' + path
                    x1, y1, _z1, x2, y2, _z2 = assets.bounds(S.GD.read_file(path))
                    w = max(x2 - x1, y2 - y1)
            except Exception:
                w = 0
        out[k] = round(0.4 * w, 1) if w > 0 else None
    return out


# ---------- Scatter inside: what lies on the floors of interiors like this one ----------
# Interiors have no ground in Skyrim (no LAND: cave and room floors are meshes), so of the Ground card only Scatter
# works inside, on the floor pieces. What to scatter comes from the game's own interiors built of the same pieces as
# this one (the shelf's index: the cells sharing its architecture), kept to small loose floor dressing: rubble,
# stones, bones, mushrooms, roots, straw, leaves, scrap; weighted by how often it stands in those cells.
FLOOR_WORDS = ('rubble', 'debris', 'rock', 'stone', 'pebble', 'gravel', 'bone', 'skull', 'skeleton', 'ribcage',
               'mushroom', 'fungus', 'shroom', 'root', 'straw', 'hay', 'leaves', 'leaf', 'twig', 'branch', 'scrap',
               'dirt', 'ashpile', 'icechunk', 'ice_chunk', 'snowpile', 'dust', 'cinder', 'slag', 'orepile', 'gear')
FLOOR_NOT = ('marker', 'floor', 'pipe', 'wall', 'ceiling', 'pillar', 'column', 'door', 'gate', 'stairs', 'bridge', 'cobweb', 'web',
             'hanging', 'hang', 'icicle', 'stalactite', 'chain', 'banner', 'fx', 'light', 'torch', 'candle', 'brazier',
             'trap', 'lever', 'chest', 'urn', 'coffin', 'sarcophag', 'altar', 'shelf', 'table', 'chair', 'bed',
             'throne', 'statue', 'shrine', 'minecart', 'ladder', 'plank', 'scaffold')
PER_FOLDER = 3              # (most kept from one mesh folder)
FLOOR_MAX = 420             # (widest side, game units: a boulder bigger than this is a piece of the room, not dressing)
KIT_WORDS = (('cave', 'cave'), ('mine', 'mine'), ('nordic', 'Nordic ruin'), ('dwemer', 'Dwemer ruin'),
             ('imperial', 'fort'), ('fort', 'fort'), ('falmer', 'Falmer hive'), ('ice', 'ice cave'),
             ('sewer', 'sewer'), ('ratway', 'sewer'), ('riften', 'sewer'), ('castle', 'castle'), ('apocrypha', 'Apocrypha'),
             ('architecture', 'house'))


def _floor_dressing(fid):
    """Is this base small loose floor dressing (rubble, bones, mushrooms…)? By model path and editor ID, and size."""
    import struct
    import survey
    try:
        btype, edid, _name, model = S.GD.describe(fid)
    except (KeyError, ValueError):
        return False
    if btype not in ('STAT', 'MSTT', 'FLOR', 'MISC', 'INGR') or not model:
        return False
    words = survey._norm(model) + ' ' + edid.lower()
    if words.startswith('meshes\\effects\\') or S.is_marker(btype, edid, model):
        return False
    if not any(w in words for w in FLOOR_WORDS) or any(w in words for w in FLOOR_NOT):
        return False
    try:
        b = S.GD.fields(fid).get('OBND')
    except (KeyError, ValueError):
        b = None
    if b and len(b) == 12:
        x1, y1, _z1, x2, y2, _z2 = struct.unpack('<6h', b)
        if max(x2 - x1, y2 - y1) > FLOOR_MAX:
            return False
    return True


def _kind_inside(now):
    """A word for the interior's kind from its commonest architecture folder (dungeons\\caves -> cave), or ''."""
    import shelfserve
    import survey
    count = {}
    for _f, m, t in now:
        if shelfserve.is_arch(t, m):
            parts = survey._norm(m).split('\\')
            if parts and parts[0] == 'meshes':
                parts = parts[1:]
            k = '\\'.join(parts[:2])
            count[k] = count.get(k, 0) + 1
    if not count:
        return ''
    top = max(count, key=count.get)
    for w, said in KIT_WORDS:
        if w in top:
            return said
    return top.split('\\')[-1]


def scatter_inside(cell_key, limit=8):
    """{items: [{key, edid, w}], kind, similar} for Scatter inside the open interior: the floor dressing most often
    found in the game's interiors built of the same pieces (weighted by how much a cell is like this one and how many
    of it stand there), or {building: true, what} while the shelf's index is made (a few seconds, once a load)."""
    import shelfserve
    ix = shelfserve.index()
    if ix is None:
        return shelfserve.waiting()
    gd = S.GD
    now = shelfserve._cell_now(cell_key)
    weights, _scores, outside = shelfserve.scores_here(cell_key, ix, now)
    if outside:
        raise ValueError('That is an outside cell: What grows here reads the cells round you there')
    score = {}
    for c, wt in weights.items():
        for b, n in (ix['cell_bases'].get(c) or {}).items():
            score[b] = score.get(b, 0) + wt * min(n, 20)
    # (at most PER_FOLDER from one mesh folder, so rock piles don't crowd out the bones, mushrooms and rubble beside
    # them: Bleak Falls Barrow's like cells hold far more cave rock piles than anything else)
    import os.path
    import survey
    keep, per = [], {}
    for b in sorted(score, key=score.get, reverse=True):
        if len(keep) >= limit:
            break
        if b not in gd.forms or not _floor_dressing(b):
            continue
        folder = os.path.dirname(survey._norm(gd.describe(b)[3]))
        if per.get(folder, 0) >= PER_FOLDER:
            continue
        per[folder] = per.get(folder, 0) + 1
        keep.append(b)
    top = score[keep[0]] if keep else 1
    items = []
    for b in keep:
        _t, edid, _n, _m = gd.describe(b)
        items.append({'key': gd.key(b), 'edid': edid or gd.key(b), 'w': max(1, round(10 * score[b] / top))})
    return {'items': items, 'kind': _kind_inside(now), 'similar': len(weights)}


# ---------- ground your plugin changes that a later plugin changes too (the owner, 6 Dec 2026: a tester's reshaped
# ground round Whiterun didn't show in the game; the last plugin to change a cell's ground wins, and Skyforge hadn't said
# that another one loads after his) ----------
def ground_overridden(unsaved=True, limit=6):
    """[{plugin, cells: [labels], n}]: plugins loading after the active one that change the ground of cells this
    plugin changes (its saved ground, and with unsaved the edits not saved yet, written to the cell and, for a walled
    city's cell showing its parent's ground, to the parent's cell as Save does). Empty when the plugin isn't loaded yet
    (a new one is written last: nothing comes after it)."""
    GD, ED = S.GD, S.ED
    if not S.ACTIVE or S.ACTIVE.lower() not in GD.names:
        return []
    ai = GD.names.index(S.ACTIVE.lower())
    land_fid = {}                       # (cell -> its LAND's form ID, the winner's)
    for c, (i, rec) in GD.land.items():
        land_fid[c] = GD.to_global(i, rec.formid)
    mine = set()
    for c, lf in land_fid.items():
        files = [i for i, _r in GD.versions.get(lf, [GD.land[c]])]
        if ai in files:
            mine.add(c)
    if unsaved:
        for k in ED.land:
            if not k.startswith('#') or k[1:].startswith('+C'):
                continue
            try:
                c = GD.from_key(k[1:])
            except (KeyError, ValueError):
                continue
            mine.add(c)
            if c not in GD.land and c in GD.ext_cells:      # (a city cell on its parent's ground: that's changed too)
                xy = GD.cell_grid(c)
                pc = GD.land_cell(GD.ext_cells[c], *xy) if xy else None
                if pc is not None:
                    mine.add(pc)
    by = {}
    for c in mine:
        if c not in land_fid:
            continue
        files = [i for i, _r in GD.versions.get(land_fid[c], [GD.land[c]])]
        if GD.land[c][0] not in files:
            files.append(GD.land[c][0])
        for i in sorted(set(f for f in files if f > ai)):
            by.setdefault(i, []).append(c)
    out = []
    for i, cs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        labels = []
        for c in cs[:limit]:
            key = GD.key(c)
            lab = S._cell_label(key) if hasattr(S, '_cell_label') else None
            if not lab or lab == key:
                xy = GD.cell_grid(c)
                w = GD.ext_cells.get(c)
                lab = '%s %d, %d' % (GD.edid(w) or 'cell', xy[0], xy[1]) if xy else key
            labels.append(lab)
        out.append({'plugin': os.path.basename(GD.plugins[i].path), 'cells': labels, 'n': len(cs)})
    return out


def overridden_said(over, playing=False):
    """The warning in words, one sentence a plugin."""
    out = []
    for o in over:
        more = o['n'] - len(o['cells'])
        out.append('Ground you changed in %d cell%s (%s%s) is changed again by %s, which loads after yours: in the game '
                   'its ground wins there%s.' % (o['n'], '' if o['n'] == 1 else 's', ', '.join(o['cells']),
                                                 ' and %d more' % more if more > 0 else '', o['plugin'],
                                                 ' (move your plugin below it in the load order to see yours)'
                                                 if playing else ''))
    return out


# ---------- edges that don't meet: the plugin's ground beside a cell whose ground, as the game loads it, isn't level
# with it (a tester, 6 Dec 2026: ground shaped with only the game loaded showed cracks you could see through once his
# plugin loaded last, beside cells another mod had reshaped) ----------
GAP = 4                     # (units apart before an edge counts as open: heights are written on 8-unit steps)
BLEND = 4                   # (points in from the edge a join eases over)
SIDE = 33


def _vhgt_heights(c, first=False):
    """A cell's heights as the winning LAND has them (first: as the file that made the LAND has them)."""
    i, rec = S.GD.land[c]
    if first:
        vs = S.GD.versions.get(S.GD.to_global(i, rec.formid))
        if vs:
            i, rec = vs[0]
    import tes4
    for tag, d in tes4.iter_subrecords(S.GD.plugins[i].data(rec)):
        if tag == 'VHGT' and len(d) >= 4 + SIDE * SIDE:
            return land.heights_of(d)
    return None


def _made_here(c):
    """The active plugin made this cell's ground itself (a world of its own): its saved ground is no 'game's own' to
    leave a crack alone for (11 Dec 2026: a levelled pad's saved edge in Black Marsh could never be joined)."""
    GD = S.GD
    i, rec = GD.land[c]
    vs = GD.versions.get(GD.to_global(i, rec.formid))
    if vs:
        i = vs[0][0]
    return bool(S.ACTIVE) and os.path.basename(GD.plugins[i].path).lower() == S.ACTIVE.lower()


def _cell_lab(c):
    GD = S.GD
    key = GD.key(c)
    lab = S._cell_label(key) if hasattr(S, '_cell_label') else None
    if not lab or lab == key:
        xy = GD.cell_grid(c)
        w = GD.ext_cells.get(c)
        lab = '%s %d, %d' % (GD.edid(w) or 'cell', xy[0], xy[1]) if xy else key
    return lab


def _my_ground(unsaved):
    """{cell: heights} of the cells whose ground the active plugin gives the game (saved, and with unsaved the edits,
    a walled city's cell on its parent's ground counted on the parent's cell as Save writes it), and {cell: entry}
    for the unsaved ones."""
    GD, ED = S.GD, S.ED
    mine, entries = {}, {}
    if S.ACTIVE and S.ACTIVE.lower() in GD.names:
        ai = GD.names.index(S.ACTIVE.lower())
        for c, (i, rec) in GD.land.items():
            if i == ai or any(j == ai for j, _r in GD.versions.get(GD.to_global(i, rec.formid), [])):
                mine[c] = None
    if unsaved:
        later = []
        for k, e in ED.land.items():
            if not k.startswith('#') or k[1:].startswith('+C') or not e or not e.get('h'):
                continue
            try:
                c = GD.from_key(k[1:])
            except (KeyError, ValueError):
                continue
            if c in GD.land:
                mine[c], entries[c] = list(e['h']), e
            elif c in GD.ext_cells:
                xy = GD.cell_grid(c)
                pc = GD.land_cell(GD.ext_cells[c], *xy) if xy else None
                if pc is not None:
                    later.append((pc, e))
        for pc, e in later:                 # (the parent's own edit wins over the copy from the city)
            if pc not in entries:
                mine[pc], entries[pc] = list(e['h']), dict(e, hide=outside.hidden_quarters(S.GD, pc))
    return mine, entries


def _edge(h, side):
    """The 33 heights along one side of a cell: 'e' east, 'w' west, 'n' north, 's' south (rows from the south)."""
    if side == 'e':
        return [h[r * SIDE + SIDE - 1] for r in range(SIDE)]
    if side == 'w':
        return [h[r * SIDE] for r in range(SIDE)]
    if side == 'n':
        return h[(SIDE - 1) * SIDE:]
    return h[:SIDE]


_SIDES = (('e', 1, 0, 'w'), ('w', -1, 0, 'e'), ('n', 0, 1, 's'), ('s', 0, -1, 'n'))


def ground_gaps(unsaved=True, limit=6):
    """[{cell, other, side, plugin, most}]: edges of the plugin's ground that don't meet the neighbouring cell's ground
    as the game will load it (the last plugin to change a cell wins; unsaved edits count as the plugin's). Only
    neighbours Skyforge has loaded can be checked."""
    GD = S.GD
    mine, _e = _my_ground(unsaved)
    if not mine:
        return []
    heights = {}

    def hs(c):
        if c in mine and mine[c] is not None:
            return mine[c]
        if c not in heights:
            heights[c] = _vhgt_heights(c) if c in GD.land else None
        return heights[c]
    out, seen = [], set()
    for c in mine:
        xy, w = GD.cell_grid(c), GD.ext_cells.get(c)
        h = hs(c)
        if not xy or w is None or h is None:
            continue
        grid = GD.grid(w)
        for side, dx, dy, back in _SIDES:
            n = grid.get((xy[0] + dx, xy[1] + dy))
            if n is None or n not in GD.land or (n, c) in seen:
                continue
            nh = hs(n)
            if nh is None:
                continue
            # (inner points only: a corner is shared with two more cells, which may disagree among themselves)
            most = max(abs(a - b) for a, b in list(zip(_edge(h, side), _edge(nh, back)))[1:-1])
            if most > GAP:
                # (open in the game's own ground too: 1.5% of the game's cell edges are, mostly at world edges;
                # not this plugin's doing, and joining there isn't asked for)
                h0, n0 = _vhgt_heights(c, True), _vhgt_heights(n, True)
                if not (_made_here(c) and _made_here(n)) and h0 and n0 and max(abs(a - b) for a, b in list(zip(_edge(h0, side), _edge(n0, back)))[1:-1]) > GAP:
                    continue
                seen.add((c, n))
                by = ('your unsaved ground' if n in _e else
                      os.path.basename(GD.plugins[GD.land[n][0]].path))
                out.append({'cell': GD.key(c), 'other': GD.key(n), 'side': side, 'plugin': by,
                            'most': round(most), 'label': _cell_lab(c), 'other_label': _cell_lab(n),
                            'both': n in mine})
    out.sort(key=lambda g: -g['most'])
    return out


def gaps_said(gaps, limit=4):
    if not gaps:
        return []
    shown = ', '.join('%s by %s (%d apart, %s)' % (g['label'], g['other_label'], g['most'], g['plugin'])
                      for g in gaps[:limit])
    more = len(gaps) - limit
    return ['%d edge%s of your ground %s meet the cell beside %s in the game: %s%s. Cracks show there; Join the edges '
            'moves your edge onto theirs.' % (len(gaps), '' if len(gaps) == 1 else 's',
                                              "doesn't" if len(gaps) == 1 else "don't",
                                              'it' if len(gaps) == 1 else 'them', shown,
                                              ' and %d more' % more if more > 0 else '')]


def ground_join(body=None):
    """Join the edges: each open edge of the plugin's ground moved onto the neighbour's, eased over BLEND points
    inward (corners where two joins meet take both). One Undo. Where both cells are the plugin's own, the first
    joins to the second."""
    GD = S.GD
    gaps = ground_gaps(unsaved=True)
    if not gaps:
        return {'joined': 0, 'edits': S.ED.summary()}
    mine, entries = _my_ground(True)
    work = {}
    for g in gaps:
        c, n = GD.from_key(g['cell']), GD.from_key(g['other'])
        if c not in work:
            e = entries.get(c)
            if e is None:
                e = land.decode(GD, GD.land[c], {})
                e = {'h': e['h'], 'c': e.get('c'), 'q': e['q'], 'hide': outside.hidden_quarters(GD, c)}
            work[c] = {'h': list(e['h']), 'c': e.get('c'), 'q': e['q'], 'hide': int(e.get('hide') or 0) & 0xF}
        nh = (work[n]['h'] if n in work else mine.get(n)) or _vhgt_heights(n)
        h = work[c]['h']
        side = g['side']
        back = dict((s, b) for s, _x, _y, b in _SIDES)[side]
        target = _edge(nh, back)
        for k in range(1, SIDE - 1):    # (the two end rows are the next edges: shared with other cells, left alone)
            for j in range(BLEND):              # (j points in from the edge)
                if side == 'e':
                    i, e0 = k * SIDE + SIDE - 1 - j, k * SIDE + SIDE - 1
                elif side == 'w':
                    i, e0 = k * SIDE + j, k * SIDE
                elif side == 'n':
                    i, e0 = (SIDE - 1 - j) * SIDE + k, (SIDE - 1) * SIDE + k
                else:
                    i, e0 = j * SIDE + k, k
                d = target[k] - h[e0] if j == 0 else d0
                if j == 0:
                    d0 = d
                h[i] = round(h[i] + d * (1 - j / BLEND), 2)
    changes = {'#' + GD.key(c): v for c, v in work.items()}
    S.ED.apply('Join the edges (%d)' % len(gaps), changes)
    return {'joined': len(gaps), 'cells': len(work), 'edits': S.ED.summary()}


def ground_swaps(world):
    """World > Swap ground texture: the swaps waiting for Save in a world ({from key: to key}), with editor IDs."""
    got = (S.ED.meta.get('$ltexswap') or {}).get(world) or {}
    return {'world': world, 'swaps': [{'from': a, 'from_edid': S._edid_of(a), 'to': b, 'to_edid': S._edid_of(b)}
                                      for a, b in sorted(got.items())]}


def ground_swap(body):
    """{world, from, to}: every ground of the plugin's own in that world painted with landscape texture 'from' is
    painted with 'to' at Save (to None: that swap taken back). One Undo. For ground painted with a master's texture
    that should behave otherwise (grass, footsteps) without changing the master's record."""
    world, a, b = body['world'], body['from'], body.get('to')
    for k in (a, b):
        if k and _ltex_of(k) is None:
            raise ValueError('%s is not a landscape texture.' % k)
    if a == b:
        raise ValueError('Pick two different textures.')
    cur = {w: dict(v) for w, v in (S.ED.meta.get('$ltexswap') or {}).items()}
    mine = cur.setdefault(world, {})
    if b:
        mine[a] = b
    else:
        mine.pop(a, None)
    if not mine:
        cur.pop(world, None)
    label = 'Swap ground texture %s -> %s' % (S._edid_of(a), S._edid_of(b)) if b else 'Take back swap of %s' % S._edid_of(a)
    S.ED.apply(label, {'$ltexswap': cur or None})
    return dict(ground_swaps(world), edits=S.ED.summary())


def _ltex_of(key):
    """The LTEX's form ID (or a new one's stand-in), None when key isn't a landscape texture."""
    if key.startswith('+R'):
        e = S.ED.records.get('%' + key)
        return key if e and e.get('_type') == 'LTEX' else None
    try:
        fid = S.GD.from_key(key)
    except Exception:
        return None
    return fid if fid in S.GD.forms and S.GD.forms[fid][1].tag == 'LTEX' else None
