"""New dungeon: put together from sections of the game's own dungeons (dunlearn.py learns them: rooms and passages
of every style, with their openings and what stood across each one), joined only where both sides are what the game
had there, so every joint is one of the game's own; every opening left at the end is closed with a section that ends
there (a dead end, a cap), or the branch is taken back. Nothing placed may cut into what's placed already.

Settings (plan()):
  size        how many rooms (passages aside): small 4, medium 8, large 14, huge 22
  sprawl      0 one long way through … 1 branching everywhere (sections with three ways on or more, and which
              opening grows next)
  complexity  0 a few big halls … 1 many small rooms and passages
  climb       0 mostly level … 1 up and down a lot (how far the way climbs through a section)
  loot        0 no containers … 1 as the game has it … 2 more treasure rooms
  danger      0 nobody … 1 as the game has it, a boss chamber at the far end … 2 more traps and people
  (measured 29 Nov 2026 over 10 Nordic layouts each end: branches 0.9 -> 2.4, section 62 -> 47 pieces, height
  2,083 -> 3,459, containers 0 -> 45, people 0 -> 6 and a boss chamber in every layout)
  water       0 none … 1 the deepest parts flooded … 2 most of it
  contents    'game' (each section's own: furniture, containers, people), 'furnish' (left for Furnish this room,
              by the room's kind), 'empty' (the architecture, doors and lights only)
The result: items to place, rooms (each section that isn't a passage: its kind, outline and middle), the entrance,
the water height, joints (for the leak check), counts."""
import collections
import home
import json
import math
import os
import random
import time
import zlib

import dunlearn

SIZES = {'small': 4, 'medium': 8, 'large': 14, 'huge': 22}
OVERLAP = -40.0             # (two sections' pieces may touch, or meet by up to this much, never more)
GRID = 512.0
PROVEN = 3.0                # (a pair of sections already walked and sealed is this much likelier to be picked)
EXTRA_WALKS = 20            # (more pairs walked each time a build turns out one another seed gave: up to 3 times)
NEW_WALKS = 40              # (pairs walked for gaps at most while one layout is made; then only proven ones join)
CLIP = 1200.0               # (the leak walk round a joint sees faces this far from it: its spots and a vault overhead)
REPEAT = 3                  # (in a style of few cells: a room section used this often, or the one just placed, is
AGAIN = 0.01                # this much likelier picked again)
BORROW = 0.35               # (a section of the kit the game mixes in (dunlearn.companions): this much likelier picked,
BORROW_SHARE = 0.5          # and seldom once that share of the rooms asked is from it)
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
        self.avoid = set()                              # (pair_key()s found to leak)
        self.judge = None                               # (sealed(): walks a pair not seen before; True when it holds)
        self.rooms_now, self.target = 0, 0              # (how far the layout being made has got, for its bar)
        self.proven = None                              # (sealed(): pair_key -> True when walked and sealed)
        self.spent = 0.0                                # (seconds the judge took, not counted against a layout)
        for si, sec in enumerate(self.sections):
            for k, (pi, other, lx, ly, dz, t, _w) in enumerate(sec['sockets']):
                self.need[(sec['parts'][pi][0], other, (lx, ly, dz, t))].append((si, k))

    def fits(self, si, k):
        """[(section, socket)] that can stand across a section's opening: their piece is what the game had across
        it, they had this one across theirs, at exactly the place; a pair found to leak (avoid) is never offered."""
        sec = self.sections[si]
        pi, other, lx, ly, dz, t, _w = sec['sockets'][k]
        mine = sec['parts'][pi][0]
        got = self.need.get((other, mine, dunlearn.inverse((lx, ly, dz, t))), [])
        if self.avoid:
            got = [c for c in got if pair_key(self, si, k, c[0], c[1]) not in self.avoid]
        return got


def pair_key(st, si, k, sj, kj):
    """The same for a joint either way round: 'section id/socket|section id/socket', the smaller first."""
    a = '%s/%d' % (st.sections[si]['id'], k)
    b = '%s/%d' % (st.sections[sj]['id'], kj)
    return a + '|' + b if a <= b else b + '|' + a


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
        self.grid = {}                                  # (grid square: [(placed index, piece box)])
        self.budget = 900                               # (joins tried, at most: then this build gives up)
        self.deadline = time.time() + opts.get('seconds', 4.0)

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
        """Does a section placed so cut into nothing placed (but skip)? Placed pieces are filed by grid square
        (GRID), so each of mine is only tried against the pieces in its own squares."""
        near = [idx for idx, Q in enumerate(self.placed) if Q is not None and idx != skip and
                not any(lo[k] + 40 > Q.hi[k] or Q.lo[k] + 40 > hi[k] for k in range(3))]
        if not near:
            return True
        near = set(near)
        for b in self._boxes(si, theta, t):
            seen = set()
            for gx in range(int(b.lo[0] // GRID), int(b.hi[0] // GRID) + 1):
                for gy in range(int(b.lo[1] // GRID), int(b.hi[1] // GRID) + 1):
                    for idx, o in self.grid.get((gx, gy), ()):
                        if idx in near and id(o) not in seen:
                            seen.add(id(o))
                            if dunlearn.touch(b, o, OVERLAP):
                                return False
        return True

    def _file(self, idx):
        for o in self._boxes_of(idx):
            for gx in range(int(o.lo[0] // GRID), int(o.hi[0] // GRID) + 1):
                for gy in range(int(o.lo[1] // GRID), int(o.hi[1] // GRID) + 1):
                    self.grid.setdefault((gx, gy), []).append((idx, o))

    def _unfile(self, idx):
        for k in list(self.grid):
            self.grid[k] = [e for e in self.grid[k] if e[0] != idx]

    def place(self, si, theta, t, parent=None):
        """Put a section down if it cuts into nothing placed (but the one it joins); its index, or None."""
        if self.budget <= 0 or time.time() > self.deadline:
            self.budget = 0
            return None
        self.budget -= 1
        lo, hi = self._bounds(si, theta, t)
        if not self._clear(si, theta, t, lo, hi, parent[0] if parent else None):
            return None
        if parent and self.st.judge:
            # (a pair of sections not walked before is walked now, the two on their own; the time it takes doesn't
            # count against this build's)
            pidx, pk, k = parent
            A = self.placed[pidx]
            t0 = time.time()
            ok = self.st.judge(A, pk, Placed(si, theta, t), k)
            self.deadline += time.time() - t0
            if not ok:
                return None
        P = Placed(si, theta, t)
        P.lo, P.hi = lo, hi
        P.open = set(range(len(self.st.sections[si]['sockets'])))
        P.kind = self.st.sections[si]['kind']
        idx = len(self.placed)
        self.placed.append(P)
        self._file(idx)
        if parent:
            pidx, pk, k = parent
            P.parent = (pidx, pk)
            P.open.discard(k)
            P.joined[k] = (pidx, pk)
            self.placed[pidx].open.discard(pk)
            self.placed[pidx].joined[pk] = (idx, k)
        self.st.rooms_now = max(self.st.rooms_now, self.rooms())
        return idx

    def across(self, A, pk, si, k):
        """(theta, t): where section si stands when its opening k meets placed A's opening pk as the game had it."""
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
        return theta, (pos[0] - qp[0], pos[1] - qp[1], pos[2] - qp[2])

    def attach(self, pidx, pk, si, k):
        """Section si joined by its opening k to placed pidx's opening pk, where the game had them (or None)."""
        theta, t = self.across(self.placed[pidx], pk, si, k)
        return self.place(si, theta, t, (pidx, pk, k))

    def remove(self, idx):
        """Take a placed section back (a leaf: joined to its parent only); its parent's opening opens again."""
        P = self.placed[idx]
        for k, (j, jk) in P.joined.items():
            self.placed[j].joined.pop(jk, None)
            self.placed[j].open.add(jk)
        self._unfile(idx)
        self.placed[idx] = None

    # ---- choosing ----
    def weight(self, si, k=None):
        sec = self.st.sections[si]
        o = self.o
        n = len(sec['sockets'])
        w = 1.0
        # (sprawl: sections that branch (three ways on or more) or plain ones (two): one long way at 0)
        if n >= 3:
            w *= (0.1 + 1.9 * o['sprawl']) ** (n - 2)
        # (complexity: how intricate: many small rooms and passages at 1, a few big halls at 0)
        w *= (40.0 / (40.0 + sec['n'])) ** (2.0 * o['complexity'] - 1.0)
        if sec['kind'] in ('passage', 'dead end'):
            w *= 0.3 + 1.4 * o['complexity']
        # (climb: how far the way goes up or down through it, from the opening it's joined by to its others (a
        # dead end: its own height): nearly never at 0, strongly at 1)
        zs = [sec['parts'][s[0]][3] + s[4] / 2.0 for s in sec['sockets']]
        if k is not None and len(zs) > 1:
            rise = max(abs(z - zs[k]) for j, z in enumerate(zs) if j != k)
        else:
            rise = (sec['box'][5] - sec['box'][2]) / 3.0
        r = min(1.0, rise / 384.0)
        w *= max(0.02, 1.0 - r + r * 6.0 * o['climb'])
        kinds = sec['kinds']
        if 'treasure' in kinds:
            w *= 0.3 + 0.7 * o['loot']
        if 'trap' in kinds:
            w *= 0.3 + 0.7 * o['danger']
        if 'boss' in kinds:
            w *= 0.05                                   # (one, at the end: placed by its own step)
        if 'entrance' in kinds:
            w *= 0.15                                   # (doors further in lead to other cells: few)
        if sec.get('kit'):
            # (the other kit the game builds these with: a share of the rooms, as the game's are)
            w *= BORROW
            if self.borrowed() >= BORROW_SHARE * max(1, self.st.target):
                w *= 0.02
        return max(w, 1e-4)

    def borrowed(self):
        return sum(1 for P in self.placed if P and self.st.sections[P.si].get('kit') and
                   P.kind not in ('passage', 'dead end'))

    def rooms(self):
        return sum(1 for P in self.placed if P and P.kind not in ('passage', 'dead end'))

    def grow(self, target):
        st, rng = self.st, self.rng
        starts = [i for i, s in enumerate(st.sections) if 'entrance' in s['kinds'] and 1 <= len(s['sockets']) <= 2
                  and not s.get('kit')]
        if not starts:
            starts = [i for i, s in enumerate(st.sections) if len(s['sockets']) <= 2 and not s.get('kit')]
        # (a way in whose openings take only ends would close the dungeon at its door: those that lead on first)
        starts = [i for i in starts if any(len(st.sections[c[0]]['sockets']) > 1 for k in
                                           range(len(st.sections[i]['sockets'])) for c in st.fits(i, k))] or starts
        self.place(rng.choice(starts), 0.0, (0.0, 0.0, 0.0))
        self.entrance = 0
        tries = 0
        # (passages don't count as rooms: without a cap a style short of rooms could run one corridor on and on)
        while self.rooms() < target and tries < target * 40 and self.budget > 0 and \
                sum(1 for P in self.placed if P) < target * 4:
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
            # (a section again in a row, or a room used REPEAT times already, only when nothing else leading on fits:
            # a style of few cells ran one on and on (Apocrypha 8 times). Not in the others: ice caves' 9 to 15 rooms
            # are one section over and over, and without it stop at 3)
            si0 = self.placed[pidx].si
            uses = collections.Counter(P.si for P in self.placed if P)
            again = lambda c: c[0] == si0 or (uses[c[0]] >= REPEAT and
                                               st.sections[c[0]]['kind'] not in ('passage', 'dead end'))
            if st.S.get('cells', 0) >= dunlearn.FEW_CELLS or \
                    not any(not again(c) and len(st.sections[c[0]]['sockets']) > 1 for c in cands):
                again = lambda c: False
            if len(opens) <= 1:
                # (the only way on: never closed off before the dungeon is as big as asked)
                cands = [c for c in cands if len(st.sections[c[0]]['sockets']) > 1] or cands
            ws = []
            for si, k in cands:
                w = self.weight(si, k)
                if st.proven and st.proven(pair_key(st, self.placed[pidx].si, pk, si, k)):
                    w *= PROVEN                         # (a pair walked before and found sealed: no wait for it)
                if last and self.o['danger'] >= 1 and 'boss' in st.sections[si]['kinds']:
                    w *= 4000.0
                if again((si, k)):
                    w *= AGAIN
                ws.append(w)
            for _ in range(6):
                si, k = cands[self._pick(ws)]
                if self.attach(pidx, pk, si, k) is not None:
                    break
        if self.o['danger'] >= 1 and not any(P and 'boss' in st.sections[P.si]['kinds'] for P in self.placed):
            self.add_boss()

    def add_boss(self):
        """A boss chamber at the opening farthest from the entrance that takes one (Danger 1 and up)."""
        st = self.st
        far = {0: 0}
        todo = [0]
        while todo:
            i = todo.pop(0)
            for j, _jk in self.placed[i].joined.values():
                if j not in far and self.placed[j]:
                    far[j] = far[i] + 1
                    todo.append(j)
        opens = sorted(((far.get(i, 0), i, k) for i, P in enumerate(self.placed) if P for k in P.open), reverse=True)
        # (the end of the line first, as the game's are: a boss chamber with no other way on, then with few)
        for most in (1, 2, 99):
            for _d, pidx, pk in opens:
                if not self.placed[pidx] or pk not in self.placed[pidx].open:
                    continue
                bosses = [c for c in st.fits(self.placed[pidx].si, pk) if 'boss' in st.sections[c[0]]['kinds'] and
                          len(st.sections[c[0]]['sockets']) <= most]
                self.rng.shuffle(bosses)
                for si, k in bosses[:8]:
                    if self.attach(pidx, pk, si, k) is not None:
                        return True
        return False

    def print(self):
        """The layout's fingerprint: which sections, joined by which openings (where they stand follows from that)."""
        st, keys = self.st, []
        for P in self.placed:
            if P:
                for k, (j, jk) in P.joined.items():
                    if self.placed[j]:
                        keys.append(pair_key(st, P.si, k, self.placed[j].si, jk))
        sections = sorted(st.sections[P.si]['id'] for P in self.placed if P)
        return '%08x' % (zlib.crc32(json.dumps([sections, sorted(keys)]).encode()) & 0xFFFFFFFF)

    def has_boss(self):
        return any(P and 'boss' in self.st.sections[P.si]['kinds'] for P in self.placed)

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
        si0 = self.placed[pidx].si
        ends.sort(key=lambda c: (not (st.proven and st.proven(pair_key(st, si0, pk, c[0], c[1]))), st.sections[c[0]]['n']))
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
         water=0.0, contents='game', avoid=(), seconds=12.0, judge=None, proven=None, made=None):
    """made: {layout fingerprint: seed} of layouts given before (in this style); a build another seed gave already is
    taken only when nothing else closes up (once only proven joints were left, seeds 12 and 31 gave one dungeon)."""
    S = style_data(data, style)
    if not S:
        raise ValueError('Skyforge has not learnt that style of dungeon.')
    st = _style(S)
    st.avoid = set(avoid)
    st.spent = 0.0
    st.extra = 0                                        # (more joints walked once a build turned out a repeat)
    st.judge = None
    st.proven = proven
    if judge:
        def timed(*a):
            t0 = time.time()
            try:
                return judge(st, *a)
            finally:
                st.spent += time.time() - t0
        st.judge = timed
    opts = {'sprawl': float(sprawl), 'complexity': float(complexity), 'climb': float(climb), 'loot': float(loot),
            'danger': float(danger)}
    target = SIZES.get(size, 8)
    st.rooms_now, st.target = 0, target
    best = None
    end = time.time() + seconds
    for k in range(30):
        if best is not None and time.time() - st.spent > end:
            break
        B = Build(st, random.Random(seed * 1000 + k), opts)
        B.grow(target)
        if B.close_all():
            # (near the size asked (within a quarter) first, then with Danger 1 and up one with its boss chamber,
            # then the closest: a style whose bosses seldom fit gave 2 rooms with a boss over 10 without)
            want_boss = opts['danger'] >= 1
            seen = made is not None and made.get(B.print()) not in (None, seed)
            if seen:
                st.extra = min(st.extra + EXTRA_WALKS, 3 * EXTRA_WALKS)
            score = lambda b: (made is not None and made.get(b.print()) not in (None, seed),
                               abs(b.rooms() - target) > target * 0.25, want_boss and not b.has_boss(),
                               abs(b.rooms() - target))
            if best is None or score(B) < score(best):
                best = B
            if not seen and B.rooms() >= target * 0.75 and (not want_boss or B.has_boss()):
                break
    if best is None:
        raise ValueError('No layout closed up from that style\'s pieces: try another seed or fewer rooms.')
    got = _result(best, st, opts, float(water), contents, seed)
    got['print'] = best.print()
    if made is not None:
        made.setdefault(got['print'], seed)
    return got


_STYLE = {}
_KITS = {}


def style_data(data, style):
    """A style's sections, with those of the kit the game builds its cells with too (S['with'], dunlearn.companions:
    the mainland's Dwemer pieces in Solstheim's ruins), each marked 'kit' (the style it is from); joined only where
    the game's pieces meet, as any."""
    S = data['styles'].get(style)
    if not S or not S.get('with'):
        return S
    got = _KITS.get(style)
    if got is None or got[0] is not S:
        secs, pieces = list(S['sections']), dict(S['pieces'])
        for o in S['with']:
            O = data['styles'].get(o)
            if not O:
                continue
            secs += [dict(sec, kit=o) for sec in O['sections']]
            for b, v in O['pieces'].items():
                pieces.setdefault(b, v)
        got = _KITS[style] = (S, dict(S, sections=secs, pieces=pieces))
    return got[1]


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
        big = (-1.0, None)
        for part in sec['parts']:
            role = part[8]
            if role in ('f', 'c', 'a') and contents != 'game':
                continue
            if role == 'c' and (opts['loot'] <= 0 or (rng.random() >= keep_c and 'boss' not in sec['kinds'])):
                continue                                # (Loot 0: no containers at all, the boss's neither)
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
                area = (b.hi[0] - b.lo[0]) * (b.hi[1] - b.lo[1])
                if area > big[0]:
                    big = (area, [round(b.c[0]), round(b.c[1]), round(b.lo[2] + 16)])
        lo = [min(b.lo[q] for b in P.boxes) for q in range(3)] if P.boxes else list(P.t)
        hi = [max(b.hi[q] for b in P.boxes) for q in range(3)] if P.boxes else list(P.t)
        kind = P.kind
        if kind == 'entrance' and idx != B.entrance:
            # (a room further in that was a way in in the game: named by what else it is; its door leads nowhere now)
            kind = next((k for k in sec['kinds'] if k != 'entrance'), 'chamber')
        rooms.append({'id': 'r%d' % idx, 'kind': kind, 'label': KIND_LABEL.get(kind, kind), 'kinds': sec['kinds'],
                      'rects': polys, 'bounds': [round(v) for v in lo[:2] + hi[:2]], 'z': round(lo[2]),
                      'mid': [round((lo[0] + hi[0]) / 2), round((lo[1] + hi[1]) / 2), round(lo[2])],
                      'from': sec['id'], 'cell': sec['cell'], 'passage': kind in ('passage', 'dead end'),
                      'floor': big[1] or [round((lo[0] + hi[0]) / 2), round((lo[1] + hi[1]) / 2), round(lo[2] + 16)]})
        for k, (j, jk) in P.joined.items():
            # (what closed this seam in the game, from this side: a door in the opening, a rock over the join)
            for part in sec['sockets'][k][6]:
                pos, rot = B.world(P, part)
                key = (part[0], round(pos[0] / 8), round(pos[1] / 8), round(pos[2] / 8))
                if key in seam_seen:
                    continue
                seam_seen.add(key)
                items.append({'base': part[0], 'p': [round(v, 3) for v in pos] + [round(v, 6) for v in rot],
                              's': part[7], 'what': 'door' if part[8] in ('door', 'e') else 'piece', 'entrance': False,
                              'seam': True})
            if idx < j:
                sk = sec['sockets'][k]
                part = sec['parts'][sk[0]]
                (wx, wy, wz), (_a, _b, wrz) = B.world(P, part)
                ox, oy, _ = _yaw(wrz, (sk[2], sk[3], 0))
                joints.append({'a': idx, 'b': j, 'at': [round(wx + ox / 2, 1), round(wy + oy / 2, 1), round(wz + sk[4] / 2, 1)],
                               'from': sec['id'], 'socket': k, 'bsocket': jk,
                               'pair': pair_key(st, P.si, k, B.placed[j].si, jk)})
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
        look = math.atan2(cy - y, cx - x)
    else:
        entrance, look = list(e.t), 0.0
    wz = None
    if water > 0 and zs:
        z0, z1 = min(zs), max(zs)
        wz = round(z0 + min(1.0, water / 2.0) * (z1 - z0 + 1) + 60, 1)
    counts = collections.Counter(i['what'] for i in items)
    placed = {i: {'from': st.sections[P.si]['id'], 'theta': P.theta, 't': list(P.t)} for i, P in enumerate(B.placed) if P}
    return {'items': items, 'rooms': rooms, 'entrance': entrance, 'look': round(look, 4), 'water': wz, 'joints': joints, 'placed': placed,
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
def read_verdicts(path):
    """({pair: sealed?}, {opening: the game's own leaks}) kept in a file; empty when there's none, it's unreadable or
    it was walked by an older rule (VERDICTS)."""
    try:
        with open(path, encoding='utf-8') as fh:
            kept = json.load(fh)
        pairs, game = kept['pairs'], kept['game']
        return (pairs if kept.get('version') == VERDICTS else {}), game
    except (OSError, ValueError, KeyError, TypeError):
        return {}, {}


def write_verdicts(path, pairs, game):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path + '.part', 'w', encoding='utf-8') as fh:
        json.dump({'version': VERDICTS, 'pairs': pairs, 'game': game}, fh, separators=(',', ':'))
    for n in range(20):                         # (Windows: a reader holding it a moment)
        try:
            home.replace(path + '.part', path)
            return
        except PermissionError:
            time.sleep(0.15)
    home.replace(path + '.part', path)


def prove_paths(path):
    """The provers' files: path with -0, -1, … before its extension, those that are there."""
    stem, ext = os.path.splitext(path)
    return [p for p in ('%s-%d%s' % (stem, i, ext) for i in range(8)) if os.path.isfile(p)]


def walk_pair(gd, data, style, st, A, pk, Bp, k, shapes, game):
    """Is the seam of two sections (placed A's opening pk against Bp's opening k) as sealed as the game's? The two
    on their own: what the walk finds at their other openings is left out (those are closed in a dungeon, and are
    their own pairs' business)."""
    two = Build(st, None, {'seconds': 1e9})
    P0, P1 = Placed(A.si, A.theta, A.t), Placed(Bp.si, Bp.theta, Bp.t)
    P0.kind, P1.kind = st.sections[A.si]['kind'], st.sections[Bp.si]['kind']
    P0.joined, P1.joined = {pk: (1, k)}, {k: (0, pk)}
    two.placed, two.entrance = [P0, P1], 0
    got = _result(two, st, {'loot': 0.0, 'danger': 0.0}, 0.0, 'empty', 0)
    others = [socket_at(two, P, kk) for P, j in ((P0, pk), (P1, k))
              for kk in range(len(st.sections[P.si]['sockets'])) if kk != j]
    r = check_joints(gd, data, style, got, shapes, only=[0], game_leaks=game, ignore=others)[0]
    return not r['new']


def prove_order(st):
    """Every pair of a style once, likeliest used first: sections that lead on (two or more openings) joined to each
    other, then the ends that close openings, smallest first (as Build._close tries them)."""
    out, seen = [], set()
    for si, sec in enumerate(st.sections):
        for k in range(len(sec['sockets'])):
            for sj, kj in st.fits(si, k):
                key = pair_key(st, si, k, sj, kj)
                if key in seen:
                    continue
                seen.add(key)
                a, b = len(sec['sockets']), len(st.sections[sj]['sockets'])
                ends = (a == 1) + (b == 1)
                rank = (ends, ('entrance' in sec['kinds']) + ('entrance' in st.sections[sj]['kinds']),
                        sec['n'] + st.sections[sj]['n'])
                out.append((rank, key, si, k, sj, kj))
    out.sort()
    return [x[1:] for x in out]


def prove(gd, data, path, progress=None, styles=None, stop=None, share=0, shares=1):
    """Walk the pairs no layout has needed yet, in the background (dunprove.py): each style's in prove_order, the
    verdicts written to path every few pairs (so it can stop and go on later). Returns (walked, sealed)."""
    import dunshell
    pairs, game = read_verdicts(path)
    shapes = dunshell.Shapes(gd)
    order = []
    seen = set()
    for style in styles or sorted(data['styles'], key=lambda s: -len(data['styles'][s]['sections'])):
        st = Style(style_data(data, style))
        # (a pair of the other kit's own sections is walked once, under its own style)
        po = prove_order(st)
        order += [(style, st) + p for p in po if p[0] not in seen]
        seen.update(p[0] for p in po)
    order = order[share::shares]                # (one of several processes: every shares-th pair, from share)
    # (what any prover walked before, when there were more or fewer of them, isn't walked again)
    stem, ext = os.path.splitext(path)
    others = set()
    for p in prove_paths(stem.rsplit('-', 1)[0] + ext):
        if os.path.normcase(p) != os.path.normcase(path):
            others.update(read_verdicts(p)[0])
    todo = [o for o in order if o[2] not in pairs and o[2] not in others]
    walked = ok = 0
    last = time.time()
    for n, (style, st, key, si, k, sj, kj) in enumerate(todo):
        if stop and stop():
            break
        B = Build(st, None, {'seconds': 1e9})
        A = Placed(si, 0.0, (0.0, 0.0, 0.0))
        theta, t = B.across(A, k, sj, kj)
        try:
            pairs[key] = walk_pair(gd, data, style, st, A, k, Placed(sj, theta, t), kj, shapes, game)
        except Exception:                   # (a mesh that won't read: that pair is left for a layout to walk)
            continue
        walked += 1
        ok += pairs[key]
        if progress:
            progress(len(order) - len(todo) + n + 1, len(order), style)
        if time.time() - last > 20:
            write_verdicts(path, pairs, game)
            last = time.time()
    write_verdicts(path, pairs, game)
    return walked, ok


def sealed(gd, data, style, verdict_path, progress=None, shapes=None, prove_path=None, **opts):
    """plan() with every joint walked for gaps as it's made: a pair of sections not seen before is walked the moment
    it would be joined, the two on their own (check_joints: their seam against both game cells); a pair that leaks
    where the game doesn't is refused there and another tried. What two sections do at their seam doesn't change with
    what else is built (more pieces can't open a gap), so each verdict is kept (verdict_path: {pairs: {pair: bool},
    game: {opening: the game's own leaks}}) and later layouts walk little or nothing. The result as plan()'s, with
    'checked' (pairs walked this time) and 'sealed' True."""
    verdict, game = read_verdicts(verdict_path)
    # (what the provers walked in the background counts too; this file stays the page's own)
    proven, pgame = {}, {}
    for p in prove_paths(prove_path) if prove_path else ():
        a, b = read_verdicts(p)
        proven.update(a)
        pgame.update(b)
    for k, v in proven.items():
        verdict.setdefault(k, v)
    for k, v in pgame.items():
        game.setdefault(k, v)
    walked = [0]

    def judge(st, A, pk, Bp, k):
        key = pair_key(st, A.si, pk, Bp.si, k)
        if key not in verdict:
            if walked[0] >= NEW_WALKS + getattr(st, 'extra', 0):
                return False                    # (enough waiting for this layout: only what's proven from here on)
            if progress:
                n = min(st.rooms_now, st.target)
                progress(n, st.target, 'Building: %d of %d rooms; checking new joints for gaps (%d so far)' % (
                    n, st.target, walked[0] + 1))
            verdict[key] = walk_pair(gd, data, style, st, A, pk, Bp, k, shapes, game)
            walked[0] += 1
        return verdict[key]
    avoid = {p for p, ok in verdict.items() if not ok}
    try:
        got = plan(data, style, avoid=avoid, judge=judge, proven=lambda key: verdict.get(key) is True, **opts)
    finally:
        if walked[0]:
            mine = {k: v for k, v in verdict.items() if k not in proven or proven[k] != v}
            write_verdicts(verdict_path, mine, game)
    assert all(verdict.get(j['pair']) for j in got['joints']), 'a joint not walked'
    got['checked'] = walked[0]
    got['sealed'] = True
    return got

VERDICTS = 2                # (the rule pairs are walked by: kept verdicts of another are walked again)
IGNORE_XY, IGNORE_Z = 240.0, 320.0


def socket_at(B, P, k):
    """Where a placed section's opening k is: half way from its piece to where the piece across stood."""
    sec = B.st.sections[P.si]
    sk = sec['sockets'][k]
    (wx, wy, wz), (_a, _b, wrz) = B.world(P, sec['parts'][sk[0]])
    ox, oy, _ = _yaw(wrz, (sk[2], sk[3], 0))
    return (wx + ox / 2, wy + oy / 2, wz + sk[4] / 2)


_GAME_THINGS = {}


def check_joints(gd, data, style, got, shapes=None, radius=420.0, reach=1100.0, only=None, game_leaks=None,
                 ignore=()):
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

    def shell(things, ats):
        """One shell of the things within reach of any of the points (made once, walked at each)."""
        sh = dunshell.Shell()
        for b, pos, rot, s in things:
            if mdl(b) and (ats is None or any(math.hypot(pos[0] - a[0], pos[1] - a[1]) < reach for a in ats)):
                if ats is not None and len(ats) == 1:
                    # (round one joint: only the faces within CLIP of it, from the model's filed cubes)
                    sh.place(shapes, mdl(b), pos, rot, s, ats[0], CLIP)
                else:
                    sh.add(shapes.get(mdl(b)), pos, rot, s)
        return sh

    def walk(sh, at):
        start = dunshell.start_near(sh, at[0], at[1], at[2], 96)
        return dunshell.check(sh, start, radius=radius)['leaks'] if start else None
    S = style_data(data, style)
    secs = {s['id']: s for s in S['sections']}
    game_leaks = {} if game_leaks is None else game_leaks

    def game_things(cell_key):
        key = (id(gd), cell_key)
        if key not in _GAME_THINGS:
            cell = gd.from_key(cell_key)
            # (as the game starts: what's initially disabled isn't there yet, as it isn't in a build)
            while len(_GAME_THINGS) >= 64:
                _GAME_THINGS.pop(next(iter(_GAME_THINGS)))
            _GAME_THINGS[key] = [(gd.key(r['base']), r['pos'], r['rot'], r['scale']) for r in gd.refs(cell)
                                 if r['base'] in gd.forms and r['pos'] and r['rot'] and gd.describe(r['base'])[0] in kinds
                                 and not gd.cell_refs[cell][r['ref']][1].flags & 0x800]
        return _GAME_THINGS[key]

    def game_walk(sec, socket, g_at):
        """The game's own leaks round one of a section's openings, in its cell (walked once: game_leaks)."""
        k = '%s/%d' % (sec['id'], socket)
        if k not in game_leaks:
            game_leaks[k] = [list(p[:3]) for p in walk(shell(game_things(sec['cell']), [g_at]), g_at) or []]
        return game_leaks[k]
    B = Build(_style(S), None, {'seconds': 1e9})
    idx = {s['id']: i for i, s in enumerate(S['sections'])}
    sec_boxes = {}

    def in_section(side, p):
        """Is a point in (or just over) one of a placed section's pieces? Either side when neither holds it."""
        if side not in sec_boxes:
            P = got['placed'][side]
            sec_boxes[side] = B._boxes(idx[P['from']], P['theta'], P['t'])
        mine = any(all(b.lo[k] - 24 <= p[k] + (20 if k == 2 else 0) <= b.hi[k] + 24 for k in range(3)) for b in sec_boxes[side])
        return mine or not any(in_section_only(s, p) for s in got['placed'] if s != side)

    def in_section_only(side, p):
        if side not in sec_boxes:
            P = got['placed'][side]
            sec_boxes[side] = B._boxes(idx[P['from']], P['theta'], P['t'])
        return any(all(b.lo[k] - 24 <= p[k] + (20 if k == 2 else 0) <= b.hi[k] + 24 for k in range(3)) for b in sec_boxes[side])

    spot_shells = []

    def own_spot(sec, gp, why):
        """Is the game cell the same at that spot: no floor to step to there, or nothing overhead? (One slice of the
        game cell serves every spot near where it was cut: spots cluster round a joint.)"""
        sh = next((s for c, at, s in spot_shells if c == sec['cell'] and math.dist(at, gp) < CLIP - 600), None)
        if sh is None:
            sh = shell(game_things(sec['cell']), [gp])
            spot_shells.append((sec['cell'], gp, sh))
        if why == 'open above':
            hs = [h for h in sh.column(gp[0], gp[1]) if h > gp[2] + 90]
            return not hs or hs[0] > gp[2] + dunshell.SKY
        f = sh.floor_at(gp[0], gp[1], gp[2])
        if f is not None and f >= gp[2] - dunshell.DROP:
            return False
        # (and the game lets you walk up to it: floor beside it and nothing in the way, as the walk steps)
        x, y, z = gp
        for dx, dy in ((dunshell.SPACE, 0), (-dunshell.SPACE, 0), (0, dunshell.SPACE), (0, -dunshell.SPACE)):
            g = sh.floor_at(x + dx, y + dy, z)
            if g is not None and abs(g - z) <= dunshell.STEP and not sh.blocked(x + dx, y + dy, x, y, g + 60) and \
                    not sh.blocked(x + dx, y + dy, x, y, g + 120):
                return True
        return False
    joints = got['joints'] if only is None else [got['joints'][i] for i in only]
    built = shell([(i['base'], i['p'][:3], i['p'][3:6], i['s']) for i in got['items']
                   if gd.describe(gd.from_key(i['base']))[0] in kinds], [j['at'] for j in joints])
    out = []
    for j in joints:
        leaks = walk(built, j['at'])
        if leaks is None:
            out.append({'at': j['at'], 'leaks': 0, 'new': []})
            continue
        def to_game_of(side, p):
            P = got['placed'][side]
            sec = secs[P['from']]
            q = _yaw(-P['theta'], (p[0] - P['t'][0], p[1] - P['t'][1], p[2] - P['t'][2]))
            return (q[0] + sec['o'][0], q[1] + sec['o'][1], q[2] + sec['o'][2])
        # (each side's game cell, with the build's leak points brought into it)
        game = []
        for side, socket in ((j['a'], j['socket']), (j['b'], j['bsocket'])):
            P = got['placed'][side]
            sec = secs[P['from']]

            def to_game(p, P=P, sec=sec):
                q = _yaw(-P['theta'], (p[0] - P['t'][0], p[1] - P['t'][1], p[2] - P['t'][2]))
                return (q[0] + sec['o'][0], q[1] + sec['o'][1], q[2] + sec['o'][2])
            game.append((to_game, game_walk(sec, socket, to_game(j['at'])), sec, side))
        new = []
        for x, y, z, why in leaks:
            if not any(any(math.hypot(gx - q[0], gy - q[1]) < 60 and abs(gz - q[2]) < 80 for gx, gy, gz in gl)
                       for to_game, gl, _s, _side in game for q in (to_game((x, y, z)),)):
                # (the game's walk didn't pass that spot, the build's came round another way: the spot itself is
                # asked of the game cell of the section it is in)
                if not any(own_spot(sec, to_game((x, y, z)), why) for to_game, _gl, sec, side in game
                           if in_section(side, (x, y, z))) and \
                        not any(own_spot(secs[got['placed'][side]['from']], to_game_of(side, (x, y, z)), why)
                                for side in got['placed'] if side not in (j['a'], j['b']) and
                                in_section_only(side, (x, y, z))):
                    # (… and when the walk came round into a third section, of that one's: the seam it found there
                    # is its own pair's, walked when it was joined)
                    new.append((x, y, z, why))
        if ignore:
            new = [q for q in new if not any(math.hypot(q[0] - p[0], q[1] - p[1]) < IGNORE_XY and
                                             abs(q[2] - p[2]) < IGNORE_Z for p in ignore)]
        out.append({'at': j['at'], 'leaks': len(leaks), 'new': new})
    return out
