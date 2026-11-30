"""What the game's own towns and settlements teach New town and Populate (after Morrowind Workshop's town and cast
surveys: counting and geometry, nothing online). Read once a load order as its own low-priority process, kept in
cache/townlearn-<load order>.json; the plugin being made is left out.

A town is the exterior cells of a location whose LocType keywords say Town, Settlement or City (Riverwood, Dragon
Bridge, Ivarstead, Rorikstead, Karthwasten, Shor's Stone, Kynesgrove…; the walled cities' own worlds too), the cells
within 3 of the location's middle. Measured there:

  buildings  every architecture static big enough to be a house (OBND at least 200 x 200 x 250) with a load door at
             it: per model the kit (its folder under architecture\\), the door (which, where in the building's frame,
             its turn), the interiors it leads to (and their kind of place), how high its origin and the door's sill
             stand over the ground in front of the door, and its yards: what stands round each one (within YARD of
             its box), in the building's frame, with the height over the ground or over the building
  streets    what stands in the town but in no yard (wells, market stalls, signs, lamps, carts…): per kit, how many a
             building, how far from the road
  figures    buildings a town, how far apart (centre to centre, box to box), the door's distance to the road, how
             wide the road is, which road textures, whether doors face the road
  people     the named people living there: how many a kind of building holds (houses, inns, smithies), their jobs,
             classes, the packages they run; who could stand in for new ones (not templated, no unique voice)
  enemies    the game's dungeons by style (dunlearn's styles: Nordic tomb, Imperial fort, Dwemer ruin, caves…):
             actors a cell and a hundred pieces, the leveled actors used, the bosses"""
import collections
import home
import json
import math
import os
import re
import struct
import sys
import time

if __name__ == '__main__':          # (run by the server as its own process: the bundled Python adds no script folder)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import land  # noqa: E402
import landlearn  # noqa: E402
import survey  # noqa: E402

VERSION = 2
BS = '\\'
YARD = 600.0                # (a building's yard: this far round its box)
BIG_AREA = 200.0 * 200.0
BIG_H = 250.0
DOOR_REACH = 80.0           # (a load door within this of a building's box is its door)
NEAR_TOWN = 3               # (cells from the location's middle)
TOWN_KINDS = ('Town', 'Settlement', 'City')
SKIP_MODEL = re.compile(r'^(landscape\\(trees|plants|rocks|grass|roads|mountains|cliffs)|plants\\|trees\\|marker|effects\\)|\\marker', re.I)
SKIP_STREET = re.compile(r'^(fx|critter|hhstep|wallleanmarker|raillean|invisible|sitcross)|marker|lod', re.I)
CORPSE = re.compile(r'corpse', re.I)
ROAD_TEX = re.compile(r'road|path|cobble', re.I)
JOBS = (('innkeeper', 'JobInnkeeperFaction'), ('bard', 'JobBardFaction'), ('smith', 'JobBlacksmithFaction'),
        ('merchant', 'JobMerchantFaction'), ('farmer', 'JobFarmerFaction'), ('miner', 'JobMinerFaction'),
        ('lumberjack', 'JobLumberjackFaction'), ('guard', 'IsGuardFaction'))
BOSS = re.compile(r'boss', re.I)


def _u32(b):
    return struct.unpack('<I', b[:4])[0] if b and len(b) >= 4 else 0


def _local(dx, dy, rz):
    """A world offset in the frame of a thing turned rz (the game turns clockwise)."""
    return dx * math.cos(rz) - dy * math.sin(rz), dx * math.sin(rz) + dy * math.cos(rz)


def _world(lx, ly, rz):
    return lx * math.cos(rz) + ly * math.sin(rz), -lx * math.sin(rz) + ly * math.cos(rz)


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _med(v):
    v = sorted(v)
    return v[len(v) // 2] if v else None


def _pct(v, ps):
    v = sorted(v)
    return [round(v[min(len(v) - 1, int(p * len(v)))], 1) for p in ps] if v else []


class _Look:
    """Records read once: types, editor IDs, models, bounds."""

    def __init__(self, gd):
        self.gd = gd
        self.d = {}
        self.ob = {}

    def __call__(self, b):
        if b not in self.d:
            try:
                t, e, _n, m = self.gd.describe(b)
            except Exception:
                t, e, m = '', '', ''
            self.d[b] = (t or '', e or '', landlearn._norm(m))
        return self.d[b]

    def obnd(self, b):
        if b not in self.ob:
            try:
                f = self.gd.fields(b).get('OBND')
                self.ob[b] = struct.unpack('<6h', f[:12]) if f and len(f) >= 12 else None
            except Exception:
                self.ob[b] = None
        return self.ob[b]


def town_locations(gd, kinds):
    """{location: kinds} for the locations that are towns, settlements or cities."""
    return {l: k for l, k in kinds.items() if k and any(n in TOWN_KINDS for n in k)}


def _cell_loc(gd, c):
    x = gd.fields(c).get('XLCN')
    return gd.to_global(gd.forms[c][0], _u32(x)) if x else None


def towns_of(gd, kinds):
    """[(location, world, [cells])]: each town's exterior cells, near its middle."""
    tl = town_locations(gd, kinds)
    groups = collections.defaultdict(list)
    for c, w in gd.ext_cells.items():
        l = _cell_loc(gd, c)
        if l in tl and gd.cell_grid(c):
            groups[(l, w)].append(c)
    out = []
    for (l, w), cs in groups.items():
        xy = [gd.cell_grid(c) for c in cs]
        mx = sorted(p[0] for p in xy)[len(xy) // 2]
        my = sorted(p[1] for p in xy)[len(xy) // 2]
        cs = [c for c in cs if abs(gd.cell_grid(c)[0] - mx) <= NEAR_TOWN and abs(gd.cell_grid(c)[1] - my) <= NEAR_TOWN]
        out.append((l, w, cs))
    out.sort(key=lambda t: (gd.key(t[1]), gd.key(t[0])))
    return out


def _ground(gd, world, cells, tex_cache):
    """A Ground with these cells and their neighbours, and {(x, y): land} of the cells themselves."""
    G = landlearn.Ground()
    lands = {}
    want = set()
    for c in cells:
        x, y = gd.cell_grid(c)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                want.add((x + dx, y + dy))
    for x, y in want:
        e = gd.land_at(world, x, y)
        if e is None:
            continue
        try:
            L = land.decode(gd, e, tex_cache)
        except Exception:
            continue
        if L.get('h'):
            G.cells[(x, y)] = L['h']
            lands[(x, y)] = L
    return G, lands


def _road_points(gd, lands, cells, road_keys):
    """[(x, y)] of the land points (128 apart) where a road texture shows on top, in the town's cells, and the
    textures seen there."""
    pts, seen = [], collections.Counter()
    for c in cells:
        x, y = gd.cell_grid(c)
        L = lands.get((x, y))
        if not L:
            continue
        for r in range(33):
            for k in range(33):
                t = landlearn.top_texture(L, r, k)
                if t in road_keys:
                    pts.append((x * 4096 + k * 128, y * 4096 + r * 128))
                    seen[t] += 1
    return pts, seen


def _top_at(lands, x, y):
    """The texture on top at the land point nearest (x, y), or None."""
    cx, cy = int(x // 4096), int(y // 4096)
    L = lands.get((cx, cy))
    if not L:
        return None
    k = min(32, int(round((x - cx * 4096) / 128.0)))
    r = min(32, int(round((y - cy * 4096) / 128.0)))
    return landlearn.top_texture(L, r, k)


class _Near:
    """Nearest point of a set, by a grid of buckets."""

    def __init__(self, pts, size=512.0):
        self.size = size
        self.b = collections.defaultdict(list)
        for p in pts:
            self.b[(int(p[0] // size), int(p[1] // size))].append(p)

    def nearest(self, x, y, reach=4):
        best = None
        gx, gy = int(x // self.size), int(y // self.size)
        for r in range(reach + 1):
            for i in range(gx - r, gx + r + 1):
                for j in range(gy - r, gy + r + 1):
                    if max(abs(i - gx), abs(j - gy)) != r:
                        continue
                    for p in self.b.get((i, j), ()):
                        d = math.hypot(p[0] - x, p[1] - y)
                        if best is None or d < best[0]:
                            best = (d, p)
            if best is not None and best[0] <= r * self.size:
                return best
        return best


def _dest_cell(gd, ref_fields):
    """The cell a load door leads to (its XTEL door's cell), or None."""
    i, f = ref_fields
    other = gd.to_global(i, _u32(f.get('XTEL')))
    return gd.ref_cell.get(other), other


def _xtel_pos(gd, ref):
    """Where a door's own XTEL puts you (x, y, z, rz), or None."""
    try:
        i, f = gd.ref_fields(gd.cell_refs[gd.ref_cell[ref]][ref])
        x, y, z, _rx, _ry, rz = struct.unpack_from('<I6f', f['XTEL'])[1:]
        return x, y, z, rz
    except Exception:
        return None


def _edids(gd, i, data, tag, size=4):
    out = []
    for k in range(0, len(data) - 3, size):
        out.append(gd.to_global(i, struct.unpack_from('<I', data, k)[0]))
    return out


def _npc_info(gd, f_npc, edid_of):
    """{sex, race, class, voice, factions, packages, templated, unique, scripted} of an NPC_."""
    import tes4
    i, rec = gd.forms[f_npc]
    fac, pk = [], []
    fs = {}
    for t, d in tes4.iter_subrecords(gd.plugins[i].data(rec)):
        if t == 'SNAM' and len(d) >= 5:
            fac.append(gd.to_global(i, struct.unpack_from('<I', d)[0]))
        elif t == 'PKID' and len(d) >= 4:
            pk.append(gd.to_global(i, struct.unpack_from('<I', d)[0]))
        elif t not in fs:
            fs[t] = d
    acbs = struct.unpack_from('<I', fs['ACBS'])[0] if 'ACBS' in fs else 0
    g = lambda t: gd.to_global(i, _u32(fs.get(t))) if fs.get(t) else None
    voice = g('VTCK')
    return {'female': bool(acbs & 1), 'unique': bool(acbs & 0x20), 'essential': bool(acbs & 0x2),
            'race': g('RNAM'), 'class': g('CNAM'), 'voice': voice, 'factions': fac, 'packages': pk,
            'templated': 'TPLT' in fs, 'scripted': 'VMAD' in fs,
            'own_voice': 'unique' in (edid_of(voice) or '').lower() if voice else False}


def _role(info, edid_of):
    fac = {edid_of(f) for f in info['factions']}
    for role, f in JOBS:
        if f in fac:
            return role
    cls = (edid_of(info['class']) or '').lower()
    if 'child' in cls:
        return 'child'
    for role in ('farmer', 'miner', 'lumberjack'):
        if role in cls:
            return role
    return 'villager'


def run(gd, skip_plugin=None, progress=None, limit=None):
    t0 = time.time()
    progress = progress or (lambda *a: None)
    skip = None
    if skip_plugin:
        names = [n.lower() for n in gd.names]
        skip = names.index(skip_plugin.lower()) if skip_plugin.lower() in names else None
    look = _Look(gd)
    kinds = survey.kinds_of(gd)
    edid_of = lambda f: gd.edid(f) if f in gd.forms else ''
    road_keys = {gd.key(f) for f, (_i, r) in gd.forms.items() if r.tag == 'LTEX' and ROAD_TEX.search(gd.edid(f) or '')}
    towns = towns_of(gd, kinds)
    if limit:
        towns = towns[:limit]
    tex_cache = {}
    models = {}             # building base key -> {...}
    streets = {}            # kit -> {base key: {n, towns, road}}
    figures = []
    homes = collections.defaultdict(list)        # interior cell -> [actors]
    town_people = []
    interiors_of = {}       # interior cell -> (town location, kit, building base)
    total = len(towns)
    for n_town, (loc, world, cells) in enumerate(towns):
        progress(n_town, total + 1, 'Towns: ' + (gd.name(loc) or edid_of(loc)))
        G, lands = _ground(gd, world, cells, tex_cache)
        refs, seen = [], set()
        for c in cells:
            for r in gd.refs(c):
                if r['ref'] in seen or not r['pos'] or r['base'] not in gd.forms:
                    continue
                seen.add(r['ref'])
                entry = gd.cell_refs[gd.ref_cell[r['ref']]][r['ref']]
                if skip is not None and entry[0] == skip:
                    continue
                r['_disabled'] = bool(entry[1].flags & 0x800)
                r['_f'] = gd.ref_fields(entry)
                refs.append(r)
        doors, big, rest = [], [], []
        for r in refs:
            t, e, m = look(r['base'])
            if t == 'DOOR' and r['leads']:
                doors.append(r)
                continue
            ob = look.obnd(r['base'])
            if t == 'STAT' and m.startswith('architecture' + BS) and ob:
                s = r['scale']
                w, d, h = (ob[3] - ob[0]) * s, (ob[4] - ob[1]) * s, (ob[5] - ob[2]) * s
                if w * d >= BIG_AREA and h >= BIG_H:
                    big.append(r)
                    continue
            rest.append(r)

        def inside(b, x, y, pad):
            ob = look.obnd(b['base'])
            s = b['scale']
            lx, ly = _local(x - b['pos'][0], y - b['pos'][1], b['rot'][2])
            return ob[0] * s - pad <= lx <= ob[3] * s + pad and ob[1] * s - pad <= ly <= ob[4] * s + pad
        # the town's streets: road textures, and the ground showing in front of its doors (Riverwood's LDirt02)
        fronts = collections.Counter()
        for dr in doors:
            a = _xtel_pos(gd, gd.to_global(dr['_f'][0], _u32(dr['_f'][1].get('XTEL'))))
            if a:
                fronts[_top_at(lands, a[0], a[1])] += 1
        street_keys = set(road_keys)
        if fronts:
            t, n = fronts.most_common(1)[0]
            if t and n >= 0.4 * sum(fronts.values()):
                street_keys.add(t)
        road_pts, road_seen = _road_points(gd, lands, cells, street_keys)
        roads = _Near(road_pts)
        blds = []
        for dr in doors:
            best = None
            for b in big:
                if inside(b, dr['pos'][0], dr['pos'][1], DOOR_REACH):
                    ob = look.obnd(b['base'])
                    a = (ob[3] - ob[0]) * (ob[4] - ob[1])
                    if best is None or a > best[0]:
                        best = (a, b)
            if best is None:
                continue
            b = best[1]
            if any(x['b'] is b for x in blds):
                continue
            blds.append({'b': b, 'door': dr})
        kit_count = collections.Counter(look(x['b']['base'])[2].split(BS)[1] for x in blds)
        kit = kit_count.most_common(1)[0][0] if kit_count else None
        # each building's door, front, interior and sill
        centres = []
        for x in blds:
            b, dr = x['b'], x['door']
            bx, by, bz = b['pos']
            rz = b['rot'][2]
            lx, ly = _local(dr['pos'][0] - bx, dr['pos'][1] - by, rz)
            dest, other = _dest_cell(gd, dr['_f'])
            arrive = _xtel_pos(gd, other) if other else None       # (where you come out of it: the partner's link)
            if arrive is None:
                fx, fy = _world(lx, ly - 150, rz)
                arrive = (bx + fx, by + fy, dr['pos'][2], 0.0)
            g_front = G.at(arrive[0], arrive[1])
            x.update(dest=dest, lx=lx, ly=ly, rz=rz, front=arrive, g=g_front)
            centres.append((bx, by))
        # what stands round each building: its yard (each thing goes with the nearest building whose yard has it)
        yards = [[] for _ in blds]
        street = []
        bigset = {id(x['b']) for x in blds}
        for r in rest + [b for b in big if id(b) not in bigset] + [x for x in doors if not any(y['door'] is x for y in blds)]:
            if r['_disabled'] or r['type'] in ('ACHR',):
                continue
            t, e, m = look(r['base'])
            if t in ('NPC_', 'LVLN', '') or (not m and t != 'LIGH') or SKIP_MODEL.search(m or '') or landlearn.grows(t, m):
                continue
            if t == 'DOOR':
                continue
            f = r['_f'][1]
            if any(k in f for k in ('XESP', 'XTEL', 'XPRD')):
                continue                        # (brought in by a quest or a trigger; travel)
            x, y, z = r['pos']
            best = None
            for k, B in enumerate(blds):
                b = B['b']
                if inside(b, x, y, YARD):
                    d = math.hypot(x - b['pos'][0], y - b['pos'][1])
                    if best is None or d < best[0]:
                        best = (d, k)
            gz = G.at(x, y)
            if best is None:
                if SKIP_STREET.search(e or ''):
                    continue
                rd = roads.nearest(x, y)
                street.append({'b': gd.key(r['base']), 'road': round(rd[0]) if rd else None, 'gz': round(z - gz, 1) if gz is not None else 0.0})
                continue
            B = blds[best[1]]
            b = B['b']
            lx, ly = _local(x - b['pos'][0], y - b['pos'][1], b['rot'][2])
            on = 'b' if inside(b, x, y, 16) or (m.startswith('architecture' + BS)) else 'g'
            yards[best[1]].append([gd.key(r['base']), round(lx, 1), round(ly, 1), round(z - b['pos'][2], 1),
                                   round(z - gz, 1) if gz is not None else 0.0, round(_wrap(r['rot'][2] - b['rot'][2]), 4),
                                   round(r['rot'][0], 4), round(r['rot'][1], 4), round(r['scale'], 3), on])
        # the figures of this town
        gaps, cc = [], []
        for k, B in enumerate(blds):
            b = B['b']
            best = None
            for j, C in enumerate(blds):
                if j == k:
                    continue
                d = math.hypot(C['b']['pos'][0] - b['pos'][0], C['b']['pos'][1] - b['pos'][1])
                if best is None or d < best[0]:
                    best = (d, C)
            if best:
                cc.append(best[0])
                ob1, ob2 = look.obnd(b['base']), look.obnd(best[1]['b']['base'])
                r1 = 0.5 * math.hypot(ob1[3] - ob1[0], ob1[4] - ob1[1]) * 0.75
                r2 = 0.5 * math.hypot(ob2[3] - ob2[0], ob2[4] - ob2[1]) * 0.75
                gaps.append(best[0] - r1 - r2)
        setback, faces = [], 0
        for B in blds:
            dr = B['door']
            rd = roads.nearest(dr['pos'][0], dr['pos'][1])
            if rd:
                setback.append(rd[0])
                ox, oy = _world(0.0, -1.0, B['rz'])        # (the building's front: its -y, where the doors are)
                vx, vy = rd[1][0] - dr['pos'][0], rd[1][1] - dr['pos'][1]
                ln = math.hypot(vx, vy) or 1.0
                faces += (ox * vx + oy * vy) / ln > 0.3
        width = []
        rp = set((int(round(x / 128)), int(round(y / 128))) for x, y in road_pts)
        for gx, gy in list(rp)[::7]:
            for ax, ay in ((1, 0), (0, 1), (1, 1), (1, -1)):
                k = 1
                while (gx + k * ax, gy + k * ay) in rp and k < 20:
                    k += 1
                j = 1
                while (gx - j * ax, gy - j * ay) in rp and j < 20:
                    j += 1
                width.append((k + j - 1) * 128 * (1.0 if ax == 0 or ay == 0 else 1.414))
        width = [min(width[i:i + 4]) for i in range(0, len(width) - 3, 4)]       # (across the road: its narrowest)
        fig = {'loc': gd.key(loc), 'name': gd.name(loc) or edid_of(loc), 'world': gd.key(world), 'kit': kit,
               'city': 'City' in kinds[loc], 'cells': len(cells), 'buildings': len(blds), 'big': len(big),
               'centre_gap': round(_med(cc), 1) if cc else None, 'box_gap': round(_med(gaps), 1) if gaps else None,
               'setback': round(_med(setback), 1) if setback else None, 'faces_road': faces, 'road_pts': len(road_pts),
               'road_width': round(_med(width), 1) if width else None, 'road_tex': dict(road_seen.most_common(4)),
               'street': len(street), 'yard_things': sum(len(y) for y in yards),
               'mid': [round(sum(c[0] for c in centres) / len(centres)), round(sum(c[1] for c in centres) / len(centres))] if centres else None}
        figures.append(fig)
        for B, yard in zip(blds, yards):
            b = B['b']
            key = gd.key(b['base'])
            t, e, m = look(b['base'])
            M = models.setdefault(key, {'edid': e, 'model': m, 'kit': m.split(BS)[1], 'n': 0, 'doors': collections.Counter(),
                                        'door_at': [], 'front_dz': [], 'sill': [], 'interiors': [], 'yards': [], 'towns': set(),
                                        'obnd': list(look.obnd(b['base']))})
            M['n'] += 1
            M['towns'].add(fig['name'])
            M['doors'][gd.key(B['door']['base'])] += 1
            M['door_at'].append([round(B['lx'], 1), round(B['ly'], 1), round(B['door']['pos'][2] - b['pos'][2], 1),
                                 round(_wrap(B['door']['rot'][2] - b['rot'][2]), 4)])
            if B['g'] is not None:
                M['front_dz'].append(round(b['pos'][2] - B['g'], 1))          # (origin over the ground in front)
                M['sill'].append(round(B['door']['pos'][2] - B['g'], 1))
            if B['dest'] is not None and B['dest'] in gd.interiors:
                M['interiors'].append(gd.key(B['dest']))
                interiors_of[B['dest']] = (loc, kit, key)
            if len(M['yards']) < 8:
                M['yards'].append(yard)
        if kit:
            S = streets.setdefault(kit, {'towns': 0, 'buildings': 0, 'things': {}})
            S['towns'] += 1
            S['buildings'] += len(blds)
            per = collections.Counter(s['b'] for s in street)
            for s in street:
                T = S['things'].setdefault(s['b'], {'n': 0, 'towns': set(), 'road': [], 'gz': []})
                T['n'] += 1
                T['towns'].add(fig['name'])
                if s['road'] is not None:
                    T['road'].append(s['road'])
                T['gz'].append(s['gz'])
        # the town's people standing outside
        for r in refs:
            if r['type'] == 'ACHR' and look(r['base'])[0] == 'NPC_':
                town_people.append((gd.key(loc), r['base']))
    # people at home: every actor in an interior a town's door leads to (or one of that town's locations)
    progress(total, total + 1, 'People')
    town_locs = {gd.key(l) for l, _w, _c in towns}
    for c in gd.interiors:
        l = _cell_loc(gd, c)
        if c not in interiors_of:
            continue
        for r in gd.refs(c):
            if r['type'] != 'ACHR' or r['base'] not in gd.forms:
                continue
            entry = gd.cell_refs[c][r['ref']]
            if entry[1].flags & 0x800:
                continue
            homes[c].append(r['base'])
    places = {}
    survey_kind = lambda c: '+'.join(kinds.get(_cell_loc(gd, c)) or []) or 'none'
    role_n = collections.Counter()
    pool = collections.defaultdict(list)
    infos = {}
    for c, (loc, kit, bkey) in interiors_of.items():
        people = [b for b in homes.get(c, []) if look(b)[0] == 'NPC_']
        roles = []
        for b in people:
            if b not in infos:
                infos[b] = _npc_info(gd, b, edid_of)
            roles.append(_role(infos[b], edid_of))
        k = survey_kind(c)
        P = places.setdefault(k, {'cells': 0, 'people': [], 'roles': collections.Counter(), 'leveled': 0})
        P['cells'] += 1
        P['people'].append(len(people))
        P['roles'].update(roles)
        P['leveled'] += sum(1 for b in homes.get(c, []) if look(b)[0] == 'LVLN')
        role_n.update(roles)
    for b, info in infos.items():
        ok = not info['templated'] and not info['own_voice'] and not info['essential']
        if ok:
            pool[_role(info, edid_of)].append({'npc': gd.key(b), 'female': info['female'], 'race': gd.key(info['race']) if info['race'] else None,
                                                'voice': gd.key(info['voice']) if info['voice'] else None,
                                                'scripted': info['scripted'], 'edid': edid_of(b), 'name': gd.name(b)})
    # the packages the town's people run: which of the game's shared (Default…) ones, and how often
    shared = collections.Counter()
    for b, info in infos.items():
        for p in info['packages']:
            e = edid_of(p)
            if e.lower().startswith('default'):
                shared[gd.key(p)] += 1
    # the town and crime factions of each town (the commonest of its people's)
    town_fac = {}
    for c, (loc, kit, bkey) in interiors_of.items():
        T = town_fac.setdefault(gd.key(loc), {'town': collections.Counter(), 'crime': collections.Counter()})
        for b in homes.get(c, []):
            if b not in infos:
                continue
            for f in infos[b]['factions']:
                e = edid_of(f)
                if e.startswith('Town') and e.endswith('Faction'):
                    T['town'][gd.key(f)] += 1
                elif e.startswith('CrimeFaction'):
                    T['crime'][gd.key(f)] += 1
    progress(total, total + 1, 'Dungeons')
    enemies = _enemies(gd, look, kinds, skip)
    out_models = {}
    for k, M in models.items():
        M = dict(M)
        M['doors'] = dict(M['doors'])
        M['towns'] = sorted(M['towns'])
        M['interiors'] = sorted(set(M['interiors']))
        da = M['door_at']
        M['door'] = [round(_med([d[q] for d in da]), 1) for q in range(4)] if da else None
        del M['door_at']
        M['front_dz'] = round(_med(M['front_dz']), 1) if M['front_dz'] else 0.0
        M['sill'] = round(_med(M['sill']), 1) if M['sill'] else 0.0
        M['kinds'] = dict(collections.Counter(survey_kind(gd.from_key(c)) for c in M['interiors']))
        out_models[k] = M
    out_streets = {}
    for kit, S in streets.items():
        th = {}
        for b, T in S['things'].items():
            if len(T['towns']) < 2 and T['n'] < 3:
                continue                         # (one town's own: a quest's, a landmark)
            th[b] = {'n': T['n'], 'towns': len(T['towns']), 'road': _med(T['road']), 'gz': _med(T['gz']),
                     'edid': look(gd.from_key(b))[1], 'type': look(gd.from_key(b))[0]}
        out_streets[kit] = {'towns': S['towns'], 'buildings': S['buildings'], 'things': th}
    out_places = {k: {'cells': P['cells'], 'people': P['people'], 'roles': dict(P['roles']), 'leveled': P['leveled']}
                  for k, P in places.items()}
    tf = {l: {'town': T['town'].most_common(1)[0][0] if T['town'] else None,
              'crime': T['crime'].most_common(1)[0][0] if T['crime'] else None} for l, T in town_fac.items()}
    return {'version': VERSION, 'seconds': round(time.time() - t0, 1), 'towns': figures, 'models': out_models,
            'streets': out_streets, 'places': out_places, 'pool': dict(pool), 'roles': dict(role_n),
            'packages': dict(shared.most_common(40)), 'factions': tf, 'enemies': enemies,
            'outside': dict(collections.Counter(l for l, _b in town_people))}


def _enemies(gd, look, kinds, skip):
    """The game's dungeons by style (dunlearn.style_of over a cell's pieces, the commonest): actors a cell and a hundred
    pieces, the leveled actors and people used (with how often), the bosses."""
    import dunlearn
    out = {}
    for c in gd.interiors:
        k = kinds.get(_cell_loc(gd, c)) or []
        if not any(n in ('Dungeon', 'Clearable') for n in k):
            continue
        styles = collections.Counter()
        actors = []
        pieces = 0
        for r in gd.refs(c):
            if r['base'] not in gd.forms:
                continue
            entry = gd.cell_refs[c][r['ref']]
            if skip is not None and entry[0] == skip:
                continue
            t, e, m = look(r['base'])
            if r['type'] == 'ACHR':
                if entry[1].flags & 0x800:
                    continue
                f = gd.ref_fields(entry)[1]
                if 'XESP' in f:
                    continue                    # (brought in by a quest)
                if CORPSE.search(e):
                    continue                    # (a dead body to loot, not an enemy)
                tp = t == 'LVLN' or (t == 'NPC_' and 'TPLT' in gd.fields(r['base']))
                actors.append((r['base'], 'LVLN' if tp else t, e, r['pos']))
                continue
            st, _fam = dunlearn.style_of(m)
            if st:
                styles[st] += 1
                pieces += 1
        if not styles or pieces < 40:
            continue
        st = styles.most_common(1)[0][0]
        S = out.setdefault(st, {'cells': 0, 'pieces': 0, 'actors': [], 'bases': collections.Counter(),
                                'bosses': collections.Counter(), 'leveled': 0, 'people': 0})
        S['cells'] += 1
        S['pieces'] += pieces
        S['actors'].append(len(actors))
        for b, t, e, _p in actors:
            if BOSS.search(e):
                S['bosses'][gd.key(b)] += 1
            else:
                S['bases'][gd.key(b)] += 1
            S['leveled' if t == 'LVLN' else 'people'] += 1
    res = {}
    for st, S in out.items():
        n = sum(S['actors'])
        res[st] = {'cells': S['cells'], 'actors': _pct(S['actors'], (0.1, 0.5, 0.9)),
                   'per100': round(100.0 * n / max(1, S['pieces']), 2), 'leveled': S['leveled'], 'people': S['people'],
                   'bases': dict(S['bases'].most_common(30)), 'bosses': dict(S['bosses'].most_common(12)),
                   'boss_cells': sum(S['bosses'].values())}
    return res


# ---------- the cache, and the process the server starts ----------

def cache_name(gd, skip_plugin=None):
    import hashlib
    h = hashlib.sha1()
    for name, p in zip(gd.names, gd.plugins):
        if skip_plugin and name.lower() == skip_plugin.lower():
            continue
        try:
            st = os.stat(p.path)
            h.update(('%s|%d|%d;' % (name.lower(), st.st_size, int(st.st_mtime))).encode('utf-8'))
        except OSError:
            h.update(name.lower().encode('utf-8'))
    h.update(b'v%d' % VERSION)
    return 'townlearn-%s.json' % h.hexdigest()[:16]


def cached(gd, folder, skip_plugin=None):
    try:
        with open(os.path.join(folder, cache_name(gd, skip_plugin)), encoding='utf-8') as fh:
            got = json.load(fh)
        return got if got.get('version') == VERSION else None
    except (OSError, ValueError):
        return None


def save(got, path):
    with open(path + '.part', 'w', encoding='utf-8') as fh:
        json.dump(got, fh, separators=(',', ':'))
    home.replace(path + '.part', path)


def main(job_path):
    with open(job_path, encoding='utf-8') as fh:
        job = json.load(fh)
    if hasattr(os, 'nice'):
        try:
            os.nice(10)
        except OSError:
            pass
    status = job['status']
    put = landlearn._put
    try:
        put(status, state='running', done=0, total=0, what='Reading the plugins')
        import gamedata
        gd = gamedata.GameData(job['data'], gamedata.job_plugins(job['plugins'], job.get('skip')))   # (never the one being made)
        if job.get('mo2'):
            import datafolders
            gd.view = datafolders.reopen(job['mo2'])
        last = [0.0]

        def progress(done, total, what):
            if time.time() - last[0] > 0.5 or done == total:
                last[0] = time.time()
                put(status, state='running', done=done, total=total, what=what)
        got = run(gd, job.get('skip'), progress, job.get('limit'))
        save(got, os.path.join(job['out'], cache_name(gd, job.get('skip'))))
        put(status, state='ready', done=1, total=1, what='', seconds=got['seconds'])
    except Exception as e:
        import traceback
        traceback.print_exc()
        put(status, state='error', error='%s: %s' % (type(e).__name__, e))


if __name__ == '__main__':
    main(sys.argv[1])
