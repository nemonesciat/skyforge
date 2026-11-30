"""Learn the game's house interiors as tiles, for New house (owner, 30 Nov 2026: "a new interior laid out as rooms from
a house kit, the way the game's own houses are built").

The game's houses are built on a 256-unit grid from a kit's pieces (Whiterun's wrinteriors, Riften's interior,
Windhelm's interiorkits, Solitude's interiors, the farmhouse's…), turned in quarters. For each house of a kit:

  the floor   walked from its load doors (dunshell's walk: standing height, steps, nothing in the way), so only floor
              a person reaches counts (not the top of a ceiling or a roof). The walked spots, filed by grid tile, give
              each tile's level (a flat floor; spots that climb are a stair);
  edges       each side of a floor tile, tested as the walk would cross it at knee and chest height, the kit's
              architecture alone: open (the room goes on), wall, doorway (open in the middle, wall at its ends), or
              part-open (left out); W / D when the tile's own pieces close it on their own, w / d when it takes a
              neighbour's (the wall belongs to the tile across);
  the tile's  context: its eight neighbours (floor at its level, a stair, nothing), its four sides, a floor above or
              below it. Its dressing: every piece of architecture, door, light and light effect whose origin it holds
              (the nearest floor tile under it), in the tile's own frame. A new house copies, tile by tile, what the
              game put on a tile of the same context (turned as needed), so a wall stands wherever the game had one
              against the same neighbourhood;
  houses      measured as New house's own are checked: tiles a floor, levels, rooms (tiles joined by open sides),
              the floor's share of the box round it, the walk's leaks (the game's own), the kind of place.

Runs as its own low-priority process (main(job)); cache/houselearn-<load order>.json."""
import collections
import hashlib
import home
import json
import math
import os
import struct
import sys
import time

if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dunshell  # noqa: E402
import survey  # noqa: E402

VERSION = 5
BS = '\\'
T = 256.0                   # (the kits' tile)
H = T / 2
DIRS = ((0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1))   # N NE E SE S SW W NW
SIDES = ((0, 1), (1, 0), (0, -1), (-1, 0))                                         # N E S W
MIN_SPOTS = 8               # (walked spots in a tile, at one height, for it to be floor)
FLAT = 24.0
UP_LO, UP_HI = 150.0, 800.0
SAMPLES = (-120, -96, -64, -32, 0, 32, 64, 96, 120)
TEST_Z = (60.0, 100.0)
HOUSE_KINDS = ('Dwelling', 'House', 'Inn', 'Store', 'Castle', 'Habitation', 'Farm', 'Guild', 'Barracks')
NOT_HOUSE = ('Dungeon', 'Clearable', 'Mine', 'Cemetery', 'Jail')
LABELS = {'architecture\\whiterun\\wrinteriors': 'Whiterun (plains wood)',
          'architecture\\riften\\interior': 'Riften (wood)',
          'architecture\\windhelm\\interiorkits': 'Windhelm (Nordic stone)',
          'architecture\\solitude\\interiors': 'Solitude (Imperial)',
          'architecture\\farmhouse\\interior': 'Farmhouse',
          'dungeons\\dwemer': 'Markarth (Dwemer stone)',
          'architecture\\shackkit': 'Shack',
          'architecture\\orclonghouse': 'Orc longhouse',
          'dlc02\\architecture\\ravenrock': 'Raven Rock'}
ARCH = survey.ARCH_FOLDERS + ('dlc01\\', 'dlc02\\')


def kit_of(m):
    """The kit a model belongs to: architecture\\<town>\\<folder> (three deep), dungeons\\<style> (two), the DLC's
    dlcNN\\architecture\\<town>; '' for anything else."""
    p = m.split(BS)
    if p[0] == 'architecture' and len(p) >= 3:
        return BS.join(p[:3]) if len(p) >= 4 else BS.join(p[:2])
    if p[0] == 'dungeons' and len(p) >= 3:
        return BS.join(p[:2])
    if p[0] in ('dlc01', 'dlc02') and len(p) >= 4 and p[1] in ('architecture', 'dungeons'):
        return BS.join(p[:3])
    return ''


def house_kind(kw):
    """Is a place of these LocType keywords a house (not a dungeon, a mine, a jail)?"""
    return any(k in kw for k in HOUSE_KINDS) and not any(k in kw for k in NOT_HOUSE)


def rot_ctx(ctx, q):
    """A context turned q quarters clockwise (the game's way): what was north is east."""
    n8, e4, ud = ctx.split('|')
    n8 = ''.join(n8[(k - 2 * q) % 8] for k in range(8))
    e4 = ''.join(e4[(k - q) % 4] for k in range(4))
    return n8 + '|' + e4 + '|' + ud


def yaw(q, x, y):
    """(x, y) turned q quarters clockwise."""
    for _ in range(q % 4):
        x, y = y, -x
    return x, y


def walk(shell, starts, limit=60000):
    """dunshell.check's walk, giving every spot walked: {(kx, ky): z} (None where there's no floor, False where
    there's no room to stand)."""
    S = dunshell.SPACE
    seen = {}
    todo = []
    for sx, sy, sz in starts:
        f = shell.floor_at(sx, sy, sz + 20)
        k = (int(round(sx / S)), int(round(sy / S)))
        if f is None or k in seen:
            continue
        seen[k] = f
        todo.append((k[0] * S, k[1] * S, f))
    leaks = 0
    while todo and len(seen) < limit:
        x, y, z = todo.pop()
        for dx, dy in ((S, 0), (-S, 0), (0, S), (0, -S)):
            nx, ny = x + dx, y + dy
            k = (int(round(nx / S)), int(round(ny / S)))
            if k in seen:
                continue
            if shell.blocked(x, y, nx, ny, z + 60) or shell.blocked(x, y, nx, ny, z + 120):
                continue
            g = shell.floor_at(nx, ny, z)
            if g is None or g < z - dunshell.DROP:
                seen[k] = None
                leaks += g is None
                continue
            hs = [h for h in shell.column(nx, ny) if h > g + 5]
            if hs and hs[0] < g + 150:          # (no room to stand: under a stair, a shelf; not a way out)
                seen[k] = False
                continue
            seen[k] = g
            todo.append((nx, ny, g))
    return seen, leaks


def edge_class(shell, cx, cy, L, side):
    """One side of a tile at level L, crossed as the walk crosses: 'w' wall, 'd' doorway, 'o' open, 'x' part-open."""
    dx, dy = SIDES[side]
    tx, ty = -dy, dx
    mx, my = cx + dx * H, cy + dy * H
    ok = []
    for u in SAMPLES:
        x0, y0 = mx - dx * 64 + tx * u, my - dy * 64 + ty * u
        x1, y1 = mx + dx * 64 + tx * u, my + dy * 64 + ty * u
        ok.append(not any(shell.blocked(x0, y0, x1, y1, L + z) for z in TEST_Z))
    n = sum(ok)
    if n == 0:
        return 'w'
    if ok[3] and ok[4] and ok[5] and not any(ok[k] for k in (0, 1, 7, 8)):
        return 'd'
    if n >= 6:
        return 'o'
    return 'x'


class Cell:
    """One house measured: tiles, edges, contexts, dressings."""

    def __init__(self, gd, c, kit, kind, refs, desc, shapes):
        self.gd, self.c, self.kit, self.kind = gd, c, kit, kind
        self.ok = False
        arch, doors, lights, fx = [], [], [], []
        for r in refs:
            t, e, m, ob = desc(r['base'])
            if t in survey.ARCH_TYPES and m.startswith(ARCH):
                arch.append((r, m))
            elif t == 'DOOR':
                doors.append((r, m))
            elif t == 'LIGH':
                lights.append((r, m))
            elif t in ('STAT', 'MSTT') and m.startswith('effects\\') and 'light' in m.rsplit('\\', 1)[-1]:
                fx.append((r, m))
        if len(arch) < 12:
            return
        sh = dunshell.Shell()
        for r, m in arch:
            sh.add(shapes.get(m), r['pos'], r['rot'], r['scale'])
        self.shell = sh
        # (the grid: where the kit's one-tile floor pieces are centred, modulo a tile; else where most of its
        # quarter-turned pieces stand. A 512 floor or a wall's own origin can sit half a tile off.)
        ph, fl = collections.Counter(), collections.Counter()
        sub = collections.Counter()
        for r, m in arch:
            if kit_of(m) == kit and _quarter(r['rot']) is not None:
                k = ((round(r['pos'][0]) + 2) % 256 // 4 * 4, (round(r['pos'][1]) + 2) % 256 // 4 * 4)
                ph[k] += 1
                ob = desc(r['base'])[3]
                if ob and ob[5] - ob[2] <= 16 and 248 <= ob[3] - ob[0] <= 260 and 248 <= ob[4] - ob[1] <= 260:
                    fl[k] += 1
            if kit_of(m) == kit:
                sub[BS.join(m.split(BS)[:4]) if m.count(BS) >= 4 else BS.join(m.split(BS)[:3])] += 1
        if not ph:
            return
        (px, py), n = (fl or ph).most_common(1)[0]
        self.phase = (px, py)
        self.on_grid = ph[(px, py)] / max(1, sum(ph.values()))
        self.sub = sub.most_common(1)[0][0] if sub else kit
        arch = [(r, m) for r, m in arch if 'clutter' not in m]       # (rugs and the like: Furnish's business)
        # (the floor: walked from the load doors, else any door)
        gdoor = [(r, m) for r, m in doors if r['leads']]
        starts = []
        for r, _m in gdoor or doors:
            st = dunshell.start_near(sh, r['pos'][0], r['pos'][1], r['pos'][2], 300)
            if st:
                starts.append(st)
        if not starts:
            return
        spots, self.leaks = walk(sh, starts)
        cols = collections.defaultdict(list)
        S = dunshell.SPACE
        for (kx, ky), z in spots.items():
            if z is None or z is False:
                continue
            cols[self.tile_of(kx * S, ky * S)].append(z)
        self.floor = {}                         # (i, j): [levels]
        self.stair = {}                         # (i, j): [(lo, hi)]
        for ij, zs in cols.items():
            zs.sort()
            groups, cur = [], [zs[0]]
            for z in zs[1:]:
                if z - cur[-1] <= 12:
                    cur.append(z)
                else:
                    groups.append(cur)
                    cur = [z]
            groups.append(cur)
            levels, rest = [], []
            for g in groups:
                if len(g) >= MIN_SPOTS and g[-1] - g[0] <= FLAT:
                    levels.append(round(g[len(g) // 2]))
                else:
                    rest += g
            if levels:
                self.floor[ij] = levels
            if len(rest) >= 5:
                self.stair[ij] = (min(rest), max(rest))
        if len(self.floor) < 4:
            return
        self.tiles = [(i, j, L) for (i, j), ls in self.floor.items() for L in ls]
        self.anchor(arch, doors, lights, fx)
        self.ok = True

    def tile_of(self, x, y):
        return (int(math.floor((x - self.phase[0] + H) / T)), int(math.floor((y - self.phase[1] + H) / T)))

    def centre(self, i, j):
        return self.phase[0] + i * T, self.phase[1] + j * T

    def has(self, i, j, L):
        return any(abs(l - L) <= FLAT for l in self.floor.get((i, j), ()))

    def n8(self, i, j, L):
        out = ''
        for dx, dy in DIRS:
            if self.has(i + dx, j + dy, L):
                out += '1'
            else:
                s = self.stair.get((i + dx, j + dy))
                out += 's' if s and s[0] - 60 <= L <= s[1] + 60 else '0'
        return out

    def updown(self, i, j, L):
        ls = self.floor.get((i, j), ())
        up = any(UP_LO <= l - L <= UP_HI for l in ls)
        down = any(UP_LO <= L - l <= UP_HI for l in ls)
        return ('1' if up else '0') + ('1' if down else '0')

    def anchor(self, arch, doors, lights, fx):
        """Every piece to the floor tile holding its origin (the nearest one round it, at the level under it)."""
        self.items = collections.defaultdict(list)       # (i, j, L): [(r, m, role)]
        self.lost = 0
        for group, role in ((arch, 's'), (doors, 'door'), (lights, 'l'), (fx, 'fx')):
            for r, m in group:
                x, y, z = r['pos']
                ti, tj = self.tile_of(x, y)
                best, bd = None, 1e18
                for di in (0, 1, -1):
                    for dj in (0, 1, -1):
                        for L in self.floor.get((ti + di, tj + dj), ()):
                            if L > z + 48 and role == 's' or L > z + 300:
                                continue
                            cx, cy = self.centre(ti + di, tj + dj)
                            dd = (max(0.0, abs(x - cx) - H) ** 2 + max(0.0, abs(y - cy) - H) ** 2) * 4 + \
                                (x - cx) ** 2 + (y - cy) ** 2 + (0 if L <= z + 48 else 1e7) + (z - L) * 0.01
                            if dd < bd:
                                best, bd = (ti + di, tj + dj, L), dd
                if best is None:
                    self.lost += 1
                    continue
                rl = role
                if role == 'door':
                    rl = 'e' if r['leads'] else 'door'
                self.items[best].append((r, m, rl))

    def own_shell(self, key, shapes):
        sh = dunshell.Shell()
        for r, m, role in self.items.get(key, ()):
            if role == 's':
                sh.add(shapes.get(m), r['pos'], r['rot'], r['scale'])
        return sh

    def contexts(self, shapes):
        """{(i, j, L): (context, edges)} for every floor tile."""
        out = {}
        for i, j, L in self.tiles:
            cx, cy = self.centre(i, j)
            own = None
            e4 = ''
            for s in range(4):
                c = edge_class(self.shell, cx, cy, L, s)
                if c in 'wd':
                    if own is None:
                        own = self.own_shell((i, j, L), shapes)
                    if edge_class(own, cx, cy, L, s) == c:
                        c = c.upper()
                e4 += c
            out[(i, j, L)] = self.n8(i, j, L) + '|' + e4 + '|' + self.updown(i, j, L)
        return out

    def self_made(self, key, shapes, desc):
        """[floor, cover, overhang]: does the tile's own architecture make its floor (all nine spots, out to 16 from its
        sides), cover it (of the middle and four spots 80 out, those with something over them), how far its low pieces (within 200 of the floor) reach past the tile."""
        import dunlearn
        i, j, L = key
        cx, cy = self.centre(i, j)
        sh = self.own_shell(key, shapes)
        pts = [(cx + a, cy + b) for a in (-112, 0, 112) for b in (-112, 0, 112)]
        floor = all((lambda h: h is not None and abs(h - L) <= FLAT)(sh.floor_at(x, y, L + 20)) for x, y in pts)
        inner = [(cx, cy)] + [(cx + a, cy + b) for a in (-80, 80) for b in (-80, 80)]
        cover = sum(1 for x, y in inner if any(h > L + 90 for h in sh.column(x, y)))
        over = 0.0
        for r, m, role in self.items.get(key, ()):
            ob = desc(r['base'])[3]
            if role != 's' or not ob:
                continue
            b = dunlearn.Box(ob, r['pos'], r['rot'], r['scale'])
            if b.lo[2] > L + 200:
                continue
            over = max(over, cx - H - b.lo[0], b.hi[0] - cx - H, cy - H - b.lo[1], b.hi[1] - cy - H)
        return [int(floor), cover, round(over)]


def _quarter(rot):
    """Quarter turns of a level piece (0..3), or None when it's tipped or turned between quarters."""
    if abs(rot[0]) > 1e-3 or abs(rot[1]) > 1e-3:
        return None
    q = rot[2] / (math.pi / 2)
    return int(round(q)) % 4 if abs(q - round(q)) < 0.01 else None


def rooms_of(tiles, ctx):
    """Rooms of a floor plan: tiles joined through open sides (at one level). [[tile]]."""
    at = {(i, j, L) for i, j, L in tiles}
    seen, out = set(), []
    for t in tiles:
        if t in seen:
            continue
        g, todo = [], [t]
        seen.add(t)
        while todo:
            u = todo.pop()
            g.append(u)
            e4 = ctx[u].split('|')[1]
            for s, (dx, dy) in enumerate(SIDES):
                if e4[s] != 'o':
                    continue
                for v in [w for w in at if w[0] == u[0] + dx and w[1] == u[1] + dy and abs(w[2] - u[2]) <= FLAT]:
                    if v not in seen:
                        seen.add(v)
                        todo.append(v)
        out.append(g)
    return out


def learn(gd, progress=None, skip_plugin=None, limit=None, only=None):
    """Every house of the load order (but the plugin skip_plugin's) measured; only: the kits to learn (all when None)."""
    t0 = time.time()
    skip = gd.names.index(skip_plugin.lower()) if skip_plugin and skip_plugin.lower() in gd.names else None
    loc_kinds = survey.kinds_of(gd)
    descs = {}

    def desc(b):
        if b not in descs:
            try:
                t, e, _n, m = gd.describe(b)
            except Exception:
                t, e, m = '', '', ''
            f = gd.fields(b).get('OBND') if b in gd.forms else None
            descs[b] = (t, e or '', survey._norm(m), struct.unpack('<6h', f) if f and len(f) == 12 else None)
        return descs[b]
    shapes = dunshell.Shapes(gd)
    # ---- which interiors are houses, and of which kit ----
    todo = []
    for c in sorted(gd.interiors):
        if skip is not None and gd.forms[c][0] == skip:
            continue
        f = gd.fields(c)
        loc = f.get('XLCN')
        i = gd.forms[c][0]
        lf = gd.to_global(i, struct.unpack('<I', loc)[0]) if loc and len(loc) == 4 else None
        kw = loc_kinds.get(lf) or []
        if not house_kind(kw):
            continue
        refs = []
        kits = collections.Counter()
        for r in gd.refs(c):
            if r['base'] not in gd.forms or not r['pos'] or not r['rot']:
                continue
            entry = gd.cell_refs[c][r['ref']]
            if skip is not None and entry[0] == skip:
                continue
            if entry[1].flags & 0x800:          # (initially disabled: brought in by a quest)
                continue
            refs.append(r)
            t, _e, m, _ob = desc(r['base'])
            if t in survey.ARCH_TYPES and m.startswith(ARCH):
                k = kit_of(m)
                if k:
                    kits[k] += 1
        if not kits:
            continue
        kit, n = kits.most_common(1)[0]
        if n < 12 or (only and kit not in only):
            continue
        todo.append((c, kit, '+'.join(kw), refs))
    todo = todo[:limit]
    kits_out = {}
    for n, (c, kit, kind, refs) in enumerate(todo):
        if progress:
            progress(n, len(todo), gd.edid(c) or '')
        try:
            C = Cell(gd, c, kit, kind, refs, desc, shapes)
        except Exception:
            continue
        K = kits_out.setdefault(kit, {'houses': [], 'tiles': [], 'pieces': {}, 'cells': [], 'subs': []})
        if not C.ok:
            K['houses'].append({'cell': gd.key(c), 'edid': gd.edid(c), 'kind': kind, 'ok': False})
            continue
        ctx = C.contexts(shapes)
        ci = len(K['cells'])
        K['cells'].append(gd.key(c))
        K['subs'].append(C.sub)
        for key, cx_ in ctx.items():
            i, j, L = key
            cx, cy = C.centre(i, j)
            items = []
            for r, m, role in C.items.get(key, ()):
                x, y, z = r['pos']
                bk = gd.key(r['base'])
                items.append([bk, round(x - cx, 2), round(y - cy, 2), round(z - L, 2)] +
                             [round(v, 5) for v in r['rot']] + [round(r['scale'], 4), role])
                if role == 's' and desc(r['base'])[3]:
                    K['pieces'][bk] = [list(desc(r['base'])[3]), m]
            K['tiles'].append({'c': ci, 'at': [i, j, L], 'ctx': cx_, 'items': items, 'own': C.self_made(key, shapes, desc)})
        rooms = rooms_of(C.tiles, ctx)
        levels = sorted({L for _i, _j, L in C.tiles})
        lv = collections.Counter(L for _i, _j, L in C.tiles)
        share = []
        for L in levels:
            ts = [(i, j) for i, j, l in C.tiles if l == L]
            if len(ts) < 4:
                continue
            w = max(i for i, _ in ts) - min(i for i, _ in ts) + 1
            h = max(j for _, j in ts) - min(j for _, j in ts) + 1
            share.append(round(len(ts) / float(w * h), 3))
        storeys = []
        for a in levels:
            for b in levels:
                if UP_LO <= b - a <= UP_HI and lv[a] >= 4 and lv[b] >= 4:
                    storeys.append(b - a)
        K['houses'].append({'cell': gd.key(c), 'edid': gd.edid(c), 'kind': kind, 'ok': True, 'tiles': len(C.tiles),
                            'levels': len([L for L in levels if lv[L] >= 4]), 'rooms': len([g for g in rooms if len(g) >= 2]),
                            'room_tiles': sorted((len(g) for g in rooms if len(g) >= 2), reverse=True),
                            'share': share, 'leaks': C.leaks, 'on_grid': round(C.on_grid, 3), 'lost': C.lost,
                            'stairs': len(C.stair), 'storey': min(storeys) if storeys else None,
                            'tile_n': dict(collections.Counter(len(C.items.get(t, ())) for t in C.tiles).most_common(3))})
    res = {'version': VERSION, 'seconds': round(time.time() - t0, 1), 'kits': {}}
    for kit, K in kits_out.items():
        good = [h for h in K['houses'] if h.get('ok')]
        if len(good) < 3 or len(K['tiles']) < 60:
            continue
        K['label'] = LABELS.get(kit, kit.split(BS)[-1].title())
        res['kits'][kit] = K
    if progress:
        progress(len(todo), len(todo), '')
    return res


def cache_name(gd, skip_plugin=None):
    h = hashlib.sha1()
    for p in gd.plugins:
        name = os.path.basename(p.path)
        if skip_plugin and name.lower() == skip_plugin.lower():
            continue
        try:
            st = os.stat(p.path)
            h.update(('%s|%d|%d;' % (name.lower(), st.st_size, int(st.st_mtime))).encode('utf-8'))
        except OSError:
            h.update(name.lower().encode('utf-8'))
    h.update(b'v%d' % VERSION)
    return 'houselearn-%s.json' % h.hexdigest()[:16]


def cached(gd, folder, skip_plugin=None):
    try:
        with open(os.path.join(folder, cache_name(gd, skip_plugin)), encoding='utf-8') as fh:
            got = json.load(fh)
        return got if got.get('version') == VERSION else None
    except (OSError, ValueError):
        return None


def main(job_path):
    """Learning as its own process (the server starts it at low priority, no window): the job file says which plugins
    to load, what to leave out, where to keep the result and where to say how far it has got."""
    with open(job_path, encoding='utf-8') as fh:
        job = json.load(fh)
    status = job['status']
    if hasattr(os, 'nice'):
        try:
            os.nice(10)
        except OSError:
            pass
    try:
        survey._put(status, state='running', done=0, total=0, what='Reading the plugins')
        gd = survey._load(job)
        last = [0.0]

        def progress(done, total, what):
            if time.time() - last[0] > 0.5 or done == total:
                last[0] = time.time()
                survey._put(status, state='running', done=done, total=total, what=what)
        got = learn(gd, progress, job.get('skip'), job.get('limit'))
        path = os.path.join(job['out'], cache_name(gd, job.get('skip')))
        with open(path + '.part', 'w', encoding='utf-8') as fh:
            json.dump(got, fh, separators=(',', ':'))
        home.replace(path + '.part', path)
        survey._put(status, state='ready', done=1, total=1, what='', seconds=got['seconds'])
    except Exception as e:
        import traceback
        traceback.print_exc()
        survey._put(status, state='error', error='%s: %s' % (type(e).__name__, e))


if __name__ == '__main__':
    main(sys.argv[1])
