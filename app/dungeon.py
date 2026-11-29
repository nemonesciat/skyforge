"""New dungeon: put together from sections of the game's own dungeons (dunlearn.py learns them: rooms and passages
of every style, with their openings and what stood across each one), joined only where both sides are what the game
had there, so every joint is one of the game's own; every opening left at the end is closed with a section that ends
there (a dead end, a cap), or the branch is taken back. Nothing placed may cut into what's placed already.

Settings (plan()):
  size        how many rooms (passages aside): small 4, medium 8, large 14, huge 22
  sprawl      0 one long way through … 1 branching everywhere (which opening grows next)
  complexity  0 rooms with one way on … 1 rooms with many (more side branches and dead ends)
  climb       0 level … 1 up and down a lot (sections that rise or fall, shafts)
  loot        0 none … 1 as the game has it … 2 more treasure rooms
  danger      0 none … 1 as the game has it … 2 more traps and a boss chamber at the far end
  water       0 none … 1 the deepest parts flooded … 2 most of it
  contents    'game' (each section's own: furniture, containers, people), 'furnish' (left for Furnish this room,
              by the room's kind), 'empty' (the architecture, doors and lights only)
The result: items to place, rooms (each section that isn't a passage: its kind, outline and middle), the entrance,
the water height, joints (for the leak check), counts."""
import collections
import json
import math
import os
import random

import dunlearn

SIZES = {'small': 4, 'medium': 8, 'large': 14, 'huge': 22}
OVERLAP = -40.0             # (two sections' pieces may touch, or meet by up to this much, never more)
KIND_LABEL = dunlearn.KIND_LABEL


def _yaw(theta, v):
    """A vector turned theta the game's way (clockwise seen from above)."""
    c, s = math.cos(theta), math.sin(theta)
    return (c * v[0] + s * v[1], -s * v[0] + c * v[1], v[2])


def _turn(theta, rot):
    """A thing's turn (rx, ry, rz) after turning it theta more about the upright."""
    if abs(rot[0]) < 1e-6 and abs(rot[1]) < 1e-6:
        return (0.0, 0.0, rot[2] + theta)
    Z = dunlearn.rotm(0, 0, theta)
    R = dunlearn.rotm(*rot)
    M = tuple(tuple(sum(Z[i][k] * R[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return dunlearn.euler(M)


class Style:
    """A style's sections, with their openings filed by what they need across them."""

    def __init__(self, S):
        self.S = S
        self.sections = S['sections']
        self.boxes = S['pieces']
        self.local = {}                                 # (section: its piece boxes in its own frame)
        self.need = collections.defaultdict(list)       # (my base, base across, T): [(section, socket)]
        for si, sec in enumerate(self.sections):
            for k, (pi, other, lx, ly, dz, t, _w) in enumerate(sec['sockets']):
                self.need[(sec['parts'][pi][0], other, (lx, ly, dz, t))].append((si, k))

    def fits(self, si, k):
        """[(section, socket)] that can stand across a section's opening: their piece is what the game had across
        it, they had this one across theirs, at exactly the place."""
        sec = self.sections[si]
        pi, other, lx, ly, dz, t, _w = sec['sockets'][k]
        mine = sec['parts'][pi][0]
        return self.need.get((other, mine, dunlearn.inverse((lx, ly, dz, t))), [])


class Placed:
    __slots__ = ('si', 'theta', 't', 'open', 'joined', 'boxes', 'parent', 'kind', 'lo', 'hi')

    def __init__(self, si, theta, t):
        self.si, self.theta, self.t = si, theta, t
        self.open, self.joined, self.boxes, self.parent, self.kind = set(), {}, None, None, None
        self.lo = self.hi = None


class Build:
    def __init__(self, style, rng, opts):
        self.st, self.rng, self.o = style, rng, opts
        self.placed = []
        self.budget = 900                               # (joins tried, at most: then this build gives up)

    # ---- where things go ----
    def world(self, P, part):
        sec = self.st.sections[P.si]
        p = _yaw(P.theta, part[1:4])
        return ((p[0] + P.t[0], p[1] + P.t[1], p[2] + P.t[2]), _turn(P.theta, part[4:7]))

    def _boxes(self, si, theta, t):
        """The section's piece boxes, placed so (made once a section in its own frame, then turned and moved)."""
        local = self.st.local.get(si)
        if local is None:
            local = self.st.local[si] = [dunlearn.Box(self.st.boxes[p[0]], p[1:4], p[4:7], p[7])
                                         for p in self.st.sections[si]['parts']
                                         if p[8] in ('s', 'd') and p[0] in self.st.boxes]
        return [dunlearn.moved(b, theta, t) for b in local]

    def _bounds(self, si, theta, t):
        """The box round a section placed so (from its own box's corners)."""
        b = self.st.sections[si]['box']
        xs, ys = [], []
        for x in (b[0], b[3]):
            for y in (b[1], b[4]):
                p = _yaw(theta, (x, y, 0))
                xs.append(p[0] + t[0])
                ys.append(p[1] + t[1])
        return (min(xs), min(ys), b[2] + t[2]), (max(xs), max(ys), b[5] + t[2])

    def _boxes_of(self, idx):
        P = self.placed[idx]
        if P.boxes is None:
            P.boxes = self._boxes(P.si, P.theta, P.t)
        return P.boxes

    def _clear(self, si, theta, t, lo, hi, skip):
        """Does a section placed so cut into nothing placed (but skip)? Pieces are only looked at where the boxes
        round two sections meet."""
        mine = None
        for idx, Q in enumerate(self.placed):
            if Q is None or idx == skip:
                continue
            if any(lo[k] + 40 > Q.hi[k] or Q.lo[k] + 40 > hi[k] for k in range(3)):
                continue
            if mine is None:
                mine = self._boxes(si, theta, t)
            for b in mine:
                for o in self._boxes_of(idx):
                    if dunlearn.touch(b, o, OVERLAP):
                        return False
        return True

    def place(self, si, theta, t, parent=None):
        """Put a section down if it cuts into nothing placed (but the one it joins); its index, or None."""
        if self.budget <= 0:
            return None
        self.budget -= 1
        lo, hi = self._bounds(si, theta, t)
        if not self._clear(si, theta, t, lo, hi, parent[0] if parent else None):
            return None
        P = Placed(si, theta, t)
        P.lo, P.hi = lo, hi
        P.open = set(range(len(self.st.sections[si]['sockets'])))
        P.kind = self.st.sections[si]['kind']
        idx = len(self.placed)
        self.placed.append(P)
        if parent:
            pidx, pk, k = parent
            P.parent = (pidx, pk)
            P.open.discard(k)
            P.joined[k] = (pidx, pk)
            self.placed[pidx].open.discard(pk)
            self.placed[pidx].joined[pk] = (idx, k)
        return idx

    def attach(self, pidx, pk, si, k):
        """Section si joined by its opening k to placed pidx's opening pk, where the game had them (or None)."""
        A = self.placed[pidx]
        sa = self.st.sections[A.si]
        pi, _other, lx, ly, dz, turn, _w = sa['sockets'][pk]
        part = sa['parts'][pi]
        (wx, wy, wz), (_rx, _ry, wrz) = self.world(A, part)
        # (where the piece across stood: in the frame of this one)
        ox, oy, _ = _yaw(wrz, (lx, ly, 0))
        pos = (wx + ox, wy + oy, wz + dz)
        yaw = wrz + math.radians(turn)
        sb = self.st.sections[si]
        q = sb['parts'][sb['sockets'][k][0]]
        theta = yaw - q[6]
        qp = _yaw(theta, q[1:4])
        t = (pos[0] - qp[0], pos[1] - qp[1], pos[2] - qp[2])
        return self.place(si, theta, t, (pidx, pk, k))

    def remove(self, idx):
        """Take a placed section back (a leaf: joined to its parent only); its parent's opening opens again."""
        P = self.placed[idx]
        for k, (j, jk) in P.joined.items():
            self.placed[j].joined.pop(jk, None)
            self.placed[j].open.add(jk)
        self.placed[idx] = None

    # ---- choosing ----
    def weight(self, si):
        sec = self.st.sections[si]
        o = self.o
        n = len(sec['sockets'])
        w = 1.0
        w *= 1.0 + o['complexity'] * max(0, n - 2) * 0.8
        if n == 1:
            w *= 0.25 + 0.6 * o['complexity']
        span = sec['box'][5] - sec['box'][2]
        rise = max(abs(s[4]) for s in sec['sockets'])
        tall = min(1.0, (span - 300) / 900.0) if span > 300 else 0.0
        w *= (1.0 + 4.0 * o['climb'] * max(tall, min(1.0, rise / 256.0))) if o['climb'] > 0.05 else (1.0 - 0.8 * max(tall, min(1.0, rise / 256.0)))
        kinds = sec['kinds']
        if 'treasure' in kinds:
            w *= 0.3 + 0.7 * o['loot']
        if 'trap' in kinds:
            w *= 0.3 + 0.7 * o['danger']
        if 'boss' in kinds:
            w *= 0.05                                   # (one, at the end: placed by its own step)
        if 'entrance' in kinds:
            w *= 0.15                                   # (doors further in lead to other cells: few)
        return max(w, 1e-4)

    def rooms(self):
        return sum(1 for P in self.placed if P and P.kind not in ('passage', 'dead end'))

    def grow(self, target):
        st, rng = self.st, self.rng
        starts = [i for i, s in enumerate(st.sections) if 'entrance' in s['kinds'] and 1 <= len(s['sockets']) <= 2]
        if not starts:
            starts = [i for i, s in enumerate(st.sections) if len(s['sockets']) <= 2]
        self.place(rng.choice(starts), 0.0, (0.0, 0.0, 0.0))
        self.entrance = 0
        tries = 0
        while self.rooms() < target and tries < target * 40 and self.budget > 0:
            tries += 1
            opens = [(i, k) for i, P in enumerate(self.placed) if P for k in P.open]
            if not opens:
                break
            # (sprawl: a random opening, else the newest: one long way)
            if rng.random() < self.o['sprawl']:
                pidx, pk = rng.choice(opens)
            else:
                pidx, pk = max(opens)
            last = self.rooms() == target - 1
            cands = st.fits(self.placed[pidx].si, pk)
            if not cands:
                self._close(pidx, pk)
                continue
            if len(opens) <= 1:
                # (the only way on: never closed off before the dungeon is as big as asked)
                cands = [c for c in cands if len(st.sections[c[0]]['sockets']) > 1] or cands
            ws = []
            for si, k in cands:
                w = self.weight(si)
                if last and self.o['danger'] >= 1 and 'boss' in st.sections[si]['kinds']:
                    w *= 4000.0
                ws.append(w)
            for _ in range(6):
                si, k = cands[self._pick(ws)]
                if self.attach(pidx, pk, si, k) is not None:
                    break

    def _pick(self, ws):
        r = self.rng.random() * sum(ws)
        for i, w in enumerate(ws):
            r -= w
            if r <= 0:
                return i
        return len(ws) - 1

    def _close(self, pidx, pk, depth=2):
        """Close an opening with a section that ends there, or one more step and its end (depth); True when done."""
        st = self.st
        cands = st.fits(self.placed[pidx].si, pk)
        ends = [c for c in cands if len(st.sections[c[0]]['sockets']) == 1]
        self.rng.shuffle(ends)
        ends.sort(key=lambda c: st.sections[c[0]]['n'])
        for si, k in ends[:12]:
            if self.attach(pidx, pk, si, k) is not None:
                return True
        if depth <= 0:
            return False
        twos = [c for c in cands if len(st.sections[c[0]]['sockets']) == 2]
        self.rng.shuffle(twos)
        for si, k in twos[:6]:
            idx = self.attach(pidx, pk, si, k)
            if idx is None:
                continue
            other = next(iter(self.placed[idx].open))
            if self._close(idx, other, depth - 1):
                return True
            self.remove(idx)
        return False

    def close_all(self):
        """Every opening closed, pruning back a branch that can't be: True when nothing is left open."""
        for _ in range(400):
            if self.budget <= 0:
                return False
            opens = [(i, k) for i, P in enumerate(self.placed) if P for k in P.open]
            if not opens:
                return True
            pidx, pk = opens[0]
            if self._close(pidx, pk):
                continue
            P = self.placed[pidx]
            if pidx == self.entrance or len(P.joined) > 1:
                # (it leads on elsewhere: try its other way of closing, then give up on this build)
                return False
            self.remove(pidx)
        return False


def plan(data, style, size='medium', seed=0, sprawl=0.5, complexity=0.5, climb=0.3, loot=1.0, danger=1.0,
         water=0.0, contents='game'):
    S = data['styles'].get(style)
    if not S:
        raise ValueError('Skyforge has not learnt that style of dungeon.')
    st = _style(S)
    opts = {'sprawl': float(sprawl), 'complexity': float(complexity), 'climb': float(climb), 'loot': float(loot),
            'danger': float(danger)}
    target = SIZES.get(size, 8)
    best = None
    for k in range(30):
        B = Build(st, random.Random(seed * 1000 + k), opts)
        B.grow(target)
        if B.close_all():
            if best is None or abs(B.rooms() - target) < abs(best.rooms() - target):
                best = B
            if B.rooms() >= target * 0.75:
                break
    if best is None:
        raise ValueError('No layout closed up from that style\'s pieces: try another seed or fewer rooms.')
    return _result(best, st, opts, float(water), contents, seed)


_STYLE = {}


def _style(S):
    if _STYLE.get('S') is not S:
        _STYLE.clear()
        _STYLE.update(S=S, st=Style(S))
    return _STYLE['st']


def _result(B, st, opts, water, contents, seed):
    rng = random.Random(seed + 7)
    items, rooms, joints = [], [], []
    keep_c = min(1.0, opts['loot'])
    keep_a = min(1.0, opts['danger'])
    zs = []
    seam_seen = set()
    for idx, P in enumerate(B.placed):
        if P is None:
            continue
        sec = st.sections[P.si]
        B._boxes_of(idx)
        polys = []
        for part in sec['parts']:
            role = part[8]
            if role in ('f', 'c', 'a') and contents != 'game':
                continue
            if role == 'c' and rng.random() >= keep_c and 'boss' not in sec['kinds']:
                continue
            if role == 'a' and rng.random() >= keep_a and not ('boss' in sec['kinds'] and opts['danger'] > 0):
                continue
            pos, rot = B.world(P, part)
            what = {'s': 'piece', 'd': 'piece', 'e': 'door', 'door': 'door', 'l': 'light', 'c': 'container',
                    'a': 'actor', 'f': 'thing'}[role]
            if role == 'e' and idx != B.entrance:
                what = 'door'
            items.append({'base': part[0], 'p': [round(v, 3) for v in pos] + [round(v, 6) for v in rot],
                          's': part[7], 'what': what, 'entrance': role == 'e' and idx == B.entrance})
            if role == 's' and part[0] in st.boxes:
                bx = st.boxes[part[0]]
                b = dunlearn.Box(bx, pos, rot, part[7])
                polys.append([round(b.lo[0]), round(b.lo[1]), round(b.hi[0]), round(b.hi[1])])
                zs.append(b.lo[2])
        lo = [min(b.lo[q] for b in P.boxes) for q in range(3)] if P.boxes else list(P.t)
        hi = [max(b.hi[q] for b in P.boxes) for q in range(3)] if P.boxes else list(P.t)
        rooms.append({'id': 'r%d' % idx, 'kind': P.kind, 'label': KIND_LABEL.get(P.kind, P.kind), 'kinds': sec['kinds'],
                      'rects': polys, 'bounds': [round(v) for v in lo[:2] + hi[:2]], 'z': round(lo[2]),
                      'mid': [round((lo[0] + hi[0]) / 2), round((lo[1] + hi[1]) / 2), round(lo[2])],
                      'from': sec['id'], 'passage': P.kind in ('passage', 'dead end')})
        for k, (j, jk) in P.joined.items():
            # (what closed this seam in the game, from this side: a door in the opening, a rock over the join)
            for part in sec['sockets'][k][6]:
                pos, rot = B.world(P, part)
                key = (part[0], round(pos[0] / 8), round(pos[1] / 8), round(pos[2] / 8))
                if key in seam_seen:
                    continue
                seam_seen.add(key)
                items.append({'base': part[0], 'p': [round(v, 3) for v in pos] + [round(v, 6) for v in rot],
                              's': part[7], 'what': 'door' if part[8] in ('door', 'e') else 'piece', 'entrance': False})
            if idx < j:
                sk = sec['sockets'][k]
                part = sec['parts'][sk[0]]
                (wx, wy, wz), (_a, _b, wrz) = B.world(P, part)
                ox, oy, _ = _yaw(wrz, (sk[2], sk[3], 0))
                joints.append({'a': idx, 'b': j, 'at': [round(wx + ox / 2, 1), round(wy + oy / 2, 1), round(wz + sk[4] / 2, 1)],
                               'from': sec['id'], 'socket': k})
    ent = next((i for i in items if i.get('entrance')), None)
    e = B.placed[B.entrance]
    B._boxes_of(B.entrance)
    if ent:
        x, y, z = ent['p'][:3]
        # (a step in from the door, towards the middle of its section)
        sec = st.sections[e.si]
        cx = sum(b.c[0] for b in e.boxes) / max(1, len(e.boxes))
        cy = sum(b.c[1] for b in e.boxes) / max(1, len(e.boxes))
        d = math.hypot(cx - x, cy - y) or 1.0
        entrance = [x + (cx - x) / d * 160, y + (cy - y) / d * 160, z]
    else:
        entrance = list(e.t)
    wz = None
    if water > 0 and zs:
        z0, z1 = min(zs), max(zs)
        wz = round(z0 + min(1.0, water / 2.0) * (z1 - z0 + 1) + 60, 1)
    counts = collections.Counter(i['what'] for i in items)
    placed = {i: {'from': st.sections[P.si]['id'], 'theta': P.theta, 't': list(P.t)} for i, P in enumerate(B.placed) if P}
    return {'items': items, 'rooms': rooms, 'entrance': entrance, 'water': wz, 'joints': joints, 'placed': placed,
            'counts': dict(counts), 'sections': sum(1 for P in B.placed if P),
            'rooms_n': sum(1 for r in rooms if not r['passage'])}


def kits(data):
    """[{id, label, sections, cells, kinds}] of the styles a dungeon can be made from."""
    out = []
    for k, S in sorted(data.get('styles', {}).items(), key=lambda kv: -len(kv[1]['sections'])):
        kinds = collections.Counter(s['kind'] for s in S['sections'])
        out.append({'id': k, 'label': S.get('label', k), 'sections': len(S['sections']), 'cells': S['cells'],
                    'kinds': dict(kinds)})
    return out


def style_cell(data, style):
    """A game cell of the style to take the look from (lighting, sound): the one most of its sections came from."""
    S = data['styles'].get(style) or {}
    c = collections.Counter(s['cell'] for s in S.get('sections', []))
    return [k for k, _n in c.most_common(5)]


# ---------- the leak check at every joint (dunshell.py): nothing the game doesn't have ----------
def check_joints(gd, data, style, got, shapes=None, radius=420.0, reach=1100.0):
    """For each joint of a built dungeon: the walk round its seam (edges into nothing, nothing overhead), and the same
    walk in the game cells both its sections came from. A leak of the build is the game's own when the same spot (in
    that section's frame) leaks in its cell; any other is new. [{at, leaks, new: [(x, y, z, why)]}]."""
    import dunshell
    import survey
    shapes = shapes or dunshell.Shapes(gd)
    model = {}
    kinds = ('STAT', 'MSTT', 'SCOL', 'DOOR')

    def mdl(bkey):
        if bkey not in model:
            try:
                model[bkey] = survey._norm(gd.describe(gd.from_key(bkey))[3])
            except Exception:
                model[bkey] = ''
        return model[bkey]

    def walk(things, at):
        sh = dunshell.Shell()
        for b, pos, rot, s in things:
            if math.hypot(pos[0] - at[0], pos[1] - at[1]) < reach and mdl(b):
                sh.add(shapes.get(mdl(b)), pos, rot, s)
        start = dunshell.start_near(sh, at[0], at[1], at[2], 96)
        return dunshell.check(sh, start, radius=radius)['leaks'] if start else None
    S = data['styles'][style]
    secs = {s['id']: s for s in S['sections']}
    cells = {}

    def game_things(cell_key):
        if cell_key not in cells:
            cell = gd.from_key(cell_key)
            # (as the game starts: what's initially disabled isn't there yet, as it isn't in a build)
            cells[cell_key] = [(gd.key(r['base']), r['pos'], r['rot'], r['scale']) for r in gd.refs(cell)
                               if r['base'] in gd.forms and r['pos'] and r['rot'] and gd.describe(r['base'])[0] in kinds
                               and not gd.cell_refs[cell][r['ref']][1].flags & 0x800]
        return cells[cell_key]
    built = [(i['base'], i['p'][:3], i['p'][3:6], i['s']) for i in got['items']
             if gd.describe(gd.from_key(i['base']))[0] in kinds]
    out = []
    for j in got['joints']:
        leaks = walk(built, j['at'])
        if leaks is None:
            out.append({'at': j['at'], 'leaks': 0, 'new': []})
            continue
        # (each side's game cell, with the build's leak points brought into it)
        game = []
        for side in (j['a'], j['b']):
            P = got['placed'][side]
            sec = secs[P['from']]

            def to_game(p, P=P, sec=sec):
                q = _yaw(-P['theta'], (p[0] - P['t'][0], p[1] - P['t'][1], p[2] - P['t'][2]))
                return (q[0] + sec['o'][0], q[1] + sec['o'][1], q[2] + sec['o'][2])
            g_at = to_game(j['at'])
            g_leaks = walk(game_things(sec['cell']), g_at) or []
            game.append((to_game, g_leaks))
        new = []
        for x, y, z, why in leaks:
            if not any(any(math.hypot(gx - q[0], gy - q[1]) < 60 and abs(gz - q[2]) < 80 for gx, gy, gz, _w in gl)
                       for to_game, gl in game for q in (to_game((x, y, z)),)):
                new.append((x, y, z, why))
        out.append({'at': j['at'], 'leaks': len(leaks), 'new': new})
    return out
