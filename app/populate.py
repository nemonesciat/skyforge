"""Populate: people placed the way the game has them (townlearn.py measures it), all as one Undo.

  a house     its household: how many the game's houses hold (Dwelling+House: 0 to 4, median 2), a head, a spouse
              of the head's race and the other sex when there are two, then the jobs the game's houses have (farmers,
              lumberjacks, miners, children only with two grown-ups); a house faction of their own owns the beds,
              containers and furniture
  an inn      an innkeeper, a bard as often as the game's inns have one, patrons living there; the inn's own faction
              owns its things
  a town      every house and inn New town made there, and the people share a town faction and the hold's crime
              faction (those of the nearest of the game's towns)
  a dungeon   (New dungeon's rooms) the style's enemies as the game's dungeons have them: leveled actors, as many as
              the game's cells of the style hold for their pieces, spread over the rooms by size; the style's boss in
              the boss chamber

A new person is a Duplicate of one of the game's villagers who does that job (not templated, no voice of their own,
not essential), with a name and an editor ID of their own and that villager's voice and look (FaceGen is made at
Save). Their day is the game's own shared packages, as the game's town folk run them: sleep at home 0-8
(DefaultSleepEditorLoc24x8, the commonest), eat 8-9 and 18-19, out in the town 9-18 (the town's work package: a copy of
DefaultSandboxLinkCustom02512 kept to those hours, near a marker by their door through a linked reference), the rest
of the time about the house (DefaultSandboxEditorLocation512)."""
import math
import random
import re

S = None
HOW = {'fewer': 0.6, 'game': 1.0, 'more': 1.5}
MAX_HOUSE = 4
SPREAD = 110.0             # (people stand at least this far apart)
JOB_FACTION = re.compile(r'^Job(?!RentRoom)', re.I)
GENERIC = re.compile(r'^(Lvl|Enc)', re.I)

PK = {'sleep': 'DefaultSleepEditorLoc24x8', 'sleep_late': 'DefaultSleepEditorLoc0x7', 'eat_am': 'DefaultEatEditorLoc8x1',
      'eat_pm': 'DefaultEatEditorLoc18x1', 'home': 'DefaultSandboxEditorLocation512', 'work': 'DefaultSandboxLinkCustom02512',
      'keyword': 'LinkCustom02', 'marker': 'XMarker'}


_CACHE = {'gd': None}


def _forms():
    """The game's records Populate uses, found once a load: the shared packages, the work package's keyword, the
    marker, a house and an inn faction to copy, names by race and sex."""
    GD = S.GD
    if _CACHE['gd'] is GD:
        return _CACHE
    want = {v: k for k, v in PK.items()}
    got = {}
    house = inn = None
    names = {}
    for f, (i, r) in GD.forms.items():
        e = GD.edid(f)
        if e in want and r.tag in ('PACK', 'KYWD', 'STAT'):
            got[want[e]] = GD.key(f)
        elif r.tag == 'FACT' and house is None and e.endswith('HouseFaction') and e.startswith('Riverwood'):
            house = GD.key(f)
        elif r.tag == 'FACT' and inn is None and e.endswith('InnFaction') and e.startswith('Riverwood'):
            inn = GD.key(f)
    # (every name the load order's people have: a new one is never one of them)
    taken = {(GD.name(f) or '').lower() for f, (_i, r) in GD.forms.items() if r.tag == 'NPC_'}
    _CACHE.clear()
    _CACHE.update(gd=GD, keys=got, house=house, inn=inn, names=names, taken=taken)
    return _CACHE


def _names(pool):
    """{(race, female): [first names]} of the game's people who could stand in (and all named villagers)."""
    out = {}
    for role, ps in pool.items():
        for p in ps:
            n = (p.get('name') or '').split(' ')[0]
            if len(n) >= 3 and n.isalpha():
                out.setdefault((p['race'], p['female']), set()).add(n)
                out.setdefault((None, p['female']), set()).add(n)
    return {k: sorted(v) for k, v in out.items()}


def _make_name(rng, names, race, female, taken):
    """A name of their own: the start of one of the game's names of their race and sex and the end of another
    ('Al' + 'grid'), never one a game character or someone new already has."""
    lst = names.get((race, female)) or names.get((None, female)) or ['Hrod', 'Gerda']
    for _ in range(60):
        a, b = rng.choice(lst), rng.choice(lst)
        if a == b:
            continue
        ca = max(2, min(len(a) - 1, _cut(a)))
        cb = max(1, min(len(b) - 2, _cut(b)))
        n = a[:ca] + b[cb:]
        if 4 <= len(n) <= 9 and n.lower() not in taken and n not in lst:
            taken.add(n.lower())
            return n
    n = rng.choice(lst) + 'a'
    taken.add(n.lower())
    return n


def _cut(n):
    """Where a name breaks: after its first vowels."""
    v = 'aeiouyAEIOUY'
    k = 0
    while k < len(n) and n[k] not in v:
        k += 1
    while k < len(n) and n[k] in v:
        k += 1
    return k


# ---------- what's here ----------

def _place_kind(key):
    """('house' | 'inn' | 'store' | 'smith' | 'hall', town info) for a place New town made; ('dungeon', style) for New
    dungeon's; else the survey's kind of the cell."""
    pl = S.ED.places.get(key) if key.startswith('+C') else None
    if pl and pl.get('town'):
        return pl['town']['role'], pl['town']
    if pl and pl.get('rooms') and pl.get('dungeon'):
        return 'dungeon', pl['dungeon'].get('from') or pl['dungeon'].get('style')
    sv = S.survey_data()
    kind = None
    if sv:
        kind = (sv['places'].get(key) or {}).get('kind') or S._cell_kind(key, sv)
    if kind and 'Inn' in kind:
        return 'inn', None
    if kind and ('House' in kind or 'Farm' in kind):
        return 'house', None
    return None, kind


def status(q):
    """GET /api/populate?cell=&world=&x=&y=: {ready, kind, label, places (a town's), style}."""
    import townserve
    L = townserve.learnt()
    if L is None:
        return {'ready': False, 'learn': townserve.learn_status()}
    cell = q.get('cell') or ''
    out = {'ready': True}
    if cell and not cell.startswith('+C|') and _is_interior(cell):
        kind, info = _place_kind(cell)
        out.update(kind=kind, cell=cell)
        if kind == 'dungeon':
            out['style'] = info
            out['known'] = info in (L.get('enemies') or {})
        elif info and isinstance(info, dict):
            out['town'] = info['name']
        return out
    got = townserve.towns_here(q)
    out.update(kind='town' if got['towns'] else None, towns=got['towns'])
    return out


def _is_interior(cell):
    if cell.startswith('+C'):
        return '|' not in cell and (S.ED.places.get(cell) or {}).get('kind') == 'interior'
    try:
        return S.GD.from_key(cell) in S.GD.interiors
    except (KeyError, ValueError):
        return False


# ---------- making people ----------

class Cast:
    def __init__(self, L, seed, how):
        self.L = L
        self.rng = random.Random(seed * 104729 + 7)
        self.how = HOW.get(how, 1.0)
        self.F = _forms()
        self.names = _names(L['pool'])
        self.taken = set(self.F['taken']) | {(e.get('FULL') or '').lower() for e in S.ED.records.values()
                                             if e.get('_type') == 'NPC_'}
        self.changes = {}
        self.made = []          # (npc key, role, place)
        self.recs = {}

    def record(self, frm, rtype, edid, sets):
        key = S.ED.new_record_key()
        e = {'_from': frm, '_type': rtype, 'EDID': self.edid(edid)}
        e.update(sets)
        self.changes['%' + key] = e
        self.recs[key] = e
        return key

    def edid(self, base):
        base = re.sub(r'[^A-Za-z0-9_]', '', base) or 'New'
        if base[0].isdigit():
            base = 'N' + base
        e, n = base, 2
        while S._edid_taken(e) or any(r.get('EDID', '').lower() == e.lower() for r in self.recs.values()):
            e, n = '%s%d' % (base, n), n + 1
        return e

    def pick(self, role, female=None, race=None):
        """A villager to copy for a job (of that sex and race when asked, if there is one)."""
        pool = self.L['pool'].get(role) or self.L['pool'].get('villager') or []
        pool = [p for p in pool if S.GD.from_key(p['npc']) in S.GD.forms] if pool else []
        if not pool:
            return None
        for test in (lambda p: (female is None or p['female'] == female) and (race is None or p['race'] == race),
                     lambda p: female is None or p['female'] == female, lambda p: True):
            got = [p for p in pool if test(p)]
            if got:
                return self.rng.choice(got)
        return None

    def person(self, role, src, factions, packages, prefix):
        GD = S.GD
        f = GD.from_key(src['npc'])
        name = _make_name(self.rng, self.names, src['race'], src['female'], self.taken)
        keep = []
        for fk in _factions_of(f):
            e = GD.edid(GD.from_key(fk))
            if JOB_FACTION.search(e):
                keep.append({'faction': fk, 'rank': 0})
        fac = keep + [{'faction': k, 'rank': 0} for k in factions if k]
        sets = {'FULL': name, 'SNAM': fac, 'PKID': [p for p in packages if p], 'VMAD': None}
        key = self.record(src['npc'], 'NPC_', prefix + name, sets)
        self.made.append((key, role, name))
        return key, name


def _factions_of(f):
    import struct
    import tes4
    GD = S.GD
    i, rec = GD.forms[f]
    out = []
    for t, d in tes4.iter_subrecords(GD.plugins[i].data(rec)):
        if t == 'SNAM' and len(d) >= 5:
            out.append(GD.key(GD.to_global(i, struct.unpack_from('<I', d)[0])))
    return out


def _floor_spots(cell, start, n, rng, near=None):
    """Up to n spots on the floor round start (the room's flood fill, as Furnish finds it), clear of furniture and
    each other; near [x, y]: the spots nearest it first."""
    import furnish
    import survey
    if S._FURN['geo'] is None or S._FURN['geo'].gd is not S.GD:
        S._FURN['geo'] = survey.Geometry(S.GD)
    things = S.cell(cell)['things'] if cell.startswith('+C') else S.cell_things(S.GD.from_key(cell))
    P = furnish.Plan(things, S._obnd, lambda b: S.GD.describe(S._base_fid(b))[0], {'contents': {}, 'placement': {}},
                     S._FURN['geo'], 'none', 'normal', 0)
    try:
        fl = P.find_floor([start[0], start[1], start[2] + 40])
    except (ValueError, KeyError):
        return []
    ox, oy = P.origin
    sq = list(fl.items())
    rng.shuffle(sq)
    if near:
        sq.sort(key=lambda kv: math.hypot(ox + kv[0][0] * furnish.STEP - near[0], oy + kv[0][1] * furnish.STEP - near[1]))
    out = []
    for (i, j), h in sq:
        x, y = ox + i * furnish.STEP, oy + j * furnish.STEP
        me = [(x - 24, y - 24), (x + 24, y - 24), (x + 24, y + 24), (x - 24, y + 24)]
        if any(b and furnish._overlap(me, b) for b in P.taken):
            continue
        if any(math.hypot(x - a, y - b) < SPREAD for a, b, _c in out):
            continue
        out.append((x, y, h))
        if len(out) >= n:
            break
    return out


def _furniture_of(cell):
    """The beds and the owned furnishings of a place (new things and the game's): [(key, edid, type)]."""
    out = []
    things = S.cell(cell)['things'] if cell.startswith('+C') else S.cell_things(S.GD.from_key(cell))
    for t in things:
        if t.get('state') == 'removed':
            continue
        ty = t.get('type')
        if ty in ('FURN', 'CONT'):
            out.append((t['key'], (t.get('base') or ''), ty, t['p']))
    return out


def _owned(cast, cell, owner, also_beds_only=False):
    """What in the place the owner owns: its beds, containers and furniture (as the game's houses and inns have them)."""
    n = 0
    for key, edid, ty, _p in _furniture_of(cell):
        st = dict(S._ref_state(key)) if key not in cast.changes else dict(cast.changes[key])
        props = dict(st.get('props') or {})
        props['owner'] = {'owner': owner, 'rank': None}
        st['props'] = props
        cast.changes[key] = st
        n += 1
    return n


def _beds(cell):
    return [(k, p) for k, e, ty, p in _furniture_of(cell) if ty == 'FURN' and 'bed' in e.lower() and 'roll' not in e.lower()]


def _arrive(cell):
    """Where you arrive in a place (from its door in, else its middle)."""
    for k, e in S.ED.new.items():
        if e['cell'] == cell and e.get('tel'):
            d = e['tel']['door']
            o = S.ED.new.get(d)
            if o and o.get('tel') and o['tel']['door'] == k:
                # (a step further in than where you arrive: Furnish keeps a door's way clear, and so do people)
                a, dp = o['tel']['p'], e['p']
                dx, dy = a[0] - dp[0], a[1] - dp[1]
                ln = math.hypot(dx, dy) or 1.0
                return [a[0] + dx / ln * 160, a[1] + dy / ln * 160, a[2]]
    things = S.cell(cell)['things'] if cell.startswith('+C') else S.cell_things(S.GD.from_key(cell))
    if not things:
        return None
    xs = [t['p'] for t in things]
    return [sum(p[0] for p in xs) / len(xs), sum(p[1] for p in xs) / len(xs), min(p[2] for p in xs) + 16]


def _sample(rng, lst, default):
    return rng.choice(lst) if lst else default


def _household(cast, cell, role, town, F, work_pk, town_fac, crime, prefix):
    """The people of one house or inn: [(npc key, spot hint)], and what they own."""
    L = cast.L
    rng = cast.rng
    kind = (town or {}).get('kind') or ''
    places = L['places']
    if role == 'inn':
        P = places.get('Dwelling+Inn') or {}
        n = max(2, min(6, round(_sample(rng, P.get('people'), 3) * cast.how)))
        roles = ['innkeeper']
        inns = max(1, P.get('cells', 1))
        if rng.random() < (P.get('roles') or {}).get('bard', 0) / float(inns) * 1.5:
            roles.append('bard')
        while len(roles) < n:
            roles.append('villager')
        own_src = F['inn']
    else:
        P = places.get(kind) or places.get('Dwelling+House') or {}
        n = max(1, min(MAX_HOUSE, round(_sample(rng, P.get('people'), 2) * cast.how)))
        dist = {r: c for r, c in (P.get('roles') or {}).items() if r not in ('innkeeper', 'bard', 'child')}
        head = 'smith' if role == 'smith' else 'merchant' if role == 'store' else \
            rng.choices(list(dist), [dist[r] for r in dist])[0] if dist else 'villager'
        roles = [head]
        for k in range(1, n):
            if k >= 2 and rng.random() < 0.5:
                roles.append('child')
            else:
                roles.append(rng.choices(list(dist), [dist[r] for r in dist])[0] if dist else 'villager')
        own_src = F['house']
    # (a faction of the household's own, copied from one of the game's: it owns what's in the place)
    own = None
    if own_src:
        own = cast.record(own_src, 'FACT', prefix + ('InnFaction' if role == 'inn' else 'HouseFaction'), {'FULL': ''})
    people = []
    head_src = None
    for k, r in enumerate(roles):
        female, race = None, None
        if k == 1 and head_src and r != 'child':
            female, race = not head_src['female'], head_src['race']     # (the head's spouse: the other sex, one race)
        elif r == 'child' and head_src:
            race = head_src['race']
        src = cast.pick(r, female, race)
        if not src:
            continue
        if k == 0:
            head_src = src
        pk = _packages(r, F, work_pk, role)
        key, name = cast.person(r, src, [own, town_fac, crime], pk, prefix)
        people.append((key, r))
    return people, own


def _packages(r, F, work_pk, place_role):
    k = F['keys']
    if place_role == 'inn' and r in ('innkeeper', 'villager', 'bard'):
        return [k.get('sleep_late') if r == 'innkeeper' else k.get('sleep'), k.get('home')]
    out = [k.get('sleep'), k.get('eat_am')]
    if work_pk:
        out.append(work_pk)
    return out + [k.get('eat_pm'), k.get('home')]


def make(body):
    """POST /api/populate {cell | town, how: fewer | game | more, seed}: one Undo."""
    import townserve
    L = townserve.learnt()
    if L is None:
        raise ValueError("Skyforge hasn't learnt the game's towns and people yet.")
    with S._lock:
        got = _make(L, body)
        S.keep_recovery()
        return got


def _make(L, body):
    seed = int(body.get('seed', 0))
    cast = Cast(L, seed, body.get('how', 'game'))
    ED = S.ED
    if True:
        if body.get('cell') and _is_interior(body['cell']) and _place_kind(body['cell'])[0] == 'dungeon':
            return _dungeon(cast, body['cell'], L)
        if body.get('town'):
            places = [k for k, pl in ED.places.items() if (pl.get('town') or {}).get('id') == body['town']]
            if not places:
                raise ValueError('That town is gone (undone or deleted).')
            info = ED.places[places[0]]['town']
        elif body.get('cell') and _is_interior(body['cell']):
            places = [body['cell']]
            info = (ED.places.get(body['cell']) or {}).get('town')
        else:
            raise ValueError('Open a town of your own (New town), a house, an inn or a New dungeon to populate.')
        F = cast.F
        name = (info or {}).get('name') or 'Home'
        prefix = re.sub(r'[^A-Za-z0-9]', '', name) or 'Home'
        like = _like_town(L, info)
        facs = (L.get('factions') or {}).get(like) or {}
        town_fac = cast.record(facs['town'], 'FACT', 'Town%sFaction' % prefix, {'FULL': name}) if facs.get('town') else None
        crime = facs.get('crime')
        work = None
        if info and F['keys'].get('work'):
            work = cast.record(F['keys']['work'], 'PACK', '%sWork9x9' % prefix, {'PSDT.hour': 9, 'PSDT.duration': 540})
        total = 0
        report = {'people': 0, 'houses': 0, 'inns': 0, 'beds_owned': 0, 'owned': 0, 'roles': {}}
        for pk in places:
            role, tinfo = _place_kind(pk)
            if role is None:
                continue
            people, own = _household(cast, pk, role, tinfo or info, F, work, town_fac, crime, prefix)
            if not people:
                continue
            arrive = _arrive(pk)
            beds = _beds(pk)
            spots = _floor_spots(pk, arrive, len(people), cast.rng, near=beds[0][1] if beds else None) if arrive else []
            if len(spots) < len(people):
                spots += [(arrive[0], arrive[1], arrive[2])] * (len(people) - len(spots))
            door = (tinfo or {}).get('door')
            marker = None
            if work and door and door in ED.new:
                dp = ED.new[door]['p']
                mk = F['keys'].get('marker')
                if mk:
                    marker = ED.new_key()
                    # (out in front of the door: where the day's work is, sandboxed round within 512)
                    h = dp[5]
                    x, y = dp[0] + 300 * math.sin(h + math.pi), dp[1] + 300 * math.cos(h + math.pi)
                    cast.changes[marker] = {'base': mk, 'cell': ED.new[door]['cell'], 'p': [x, y, dp[2], 0.0, 0.0, 0.0],
                                            's': 1.0, 'props': {'persistent': True}}
            for (key, r), sp in zip(people, spots):
                ak = ED.new_key()
                props = {'persistent': True}
                if marker and r != 'innkeeper' and role != 'inn':
                    props['linked'] = [{'keyword': F['keys'].get('keyword'), 'ref': marker}]
                cast.changes[ak] = {'base': key, 'cell': pk, 'p': [round(sp[0], 2), round(sp[1], 2), round(sp[2] + 2, 2),
                                                                   0.0, 0.0, round(cast.rng.uniform(0, 2 * math.pi), 4)],
                                    's': 1.0, 'props': props}
                report['roles'][r] = report['roles'].get(r, 0) + 1
                total += 1
            if own:
                report['owned'] += _owned(cast, pk, own)
                report['beds_owned'] += len(beds)
            report['inns' if role == 'inn' else 'houses'] += 1
        report['people'] = total
        if not total:
            raise ValueError('No one to place: no house or inn here that Populate knows.')
        label = 'Populate %s (%d people)' % (name, total)
        ED.apply(label, cast.changes)
        return {'report': report, 'label': label, 'edits': ED.summary(),
                'people': [{'key': k, 'role': r, 'name': n} for k, r, n in cast.made]}


def _like_town(L, info):
    """The game's town nearest a new one (same world), else the commonest with factions."""
    best = None
    if info:
        for t in L['towns']:
            if t.get('mid') and t['world'] == info.get('world') and t['loc'] in (L.get('factions') or {}) and \
                    (L['factions'][t['loc']].get('town')):
                d = math.hypot(t['mid'][0] - info['at'][0], t['mid'][1] - info['at'][1])
                if best is None or d < best[0]:
                    best = (d, t['loc'])
    if best:
        return best[1]
    for loc, f in (L.get('factions') or {}).items():
        if f.get('town'):
            return loc
    return None


# ---------- dungeons ----------

def _dungeon(cast, cell, L):
    import dunlearn
    pl = S.ED.places[cell]
    style = pl['dungeon'].get('from') or pl['dungeon'].get('style')     # (a style of one's own: the game's it twins)
    E = (L.get('enemies') or {}).get(style)
    if not E:
        raise ValueError("Skyforge hasn't seen who lives in the game's %s dungeons." % dunlearn.LABELS.get(style, style))
    GD = S.GD
    bases = {k: n for k, n in E['bases'].items() if GENERIC.search(GD.edid(GD.from_key(k)) or '') and GD.from_key(k) in GD.forms}
    bosses = {k: n for k, n in E['bosses'].items() if GENERIC.search(GD.edid(GD.from_key(k)) or '') and GD.from_key(k) in GD.forms}
    if not bases:
        raise ValueError('No leveled enemies learnt for that style.')
    pieces = sum(1 for e in S.ED.new.values() if e['cell'] == cell)
    lo, med, hi = (E['actors'] + [0, 0, 0])[:3]
    want = int(round(E['per100'] * pieces / 100.0 * cast.how))
    want = max(1, min(int(hi * cast.how) or want, want))
    rooms = [r for r in pl['rooms'] if not r.get('passage')]
    if not rooms:
        rooms = list(pl['rooms'])
    area = lambda r: sum((c - a) * (d - b) for a, b, c, d in r['rects']) or 1.0
    boss_room = next((r for r in rooms if r['kind'] == 'boss'), None)
    rng = cast.rng
    placed = {}
    for _ in range(want):
        r = rng.choices(rooms, [area(x) for x in rooms])[0]
        placed[r['id']] = placed.get(r['id'], 0) + 1
    out = 0
    boss = 0
    report = {'style': dunlearn.LABELS.get(style, style), 'wanted': want, 'game': E['actors'], 'rooms': {}}
    for r in rooms:
        n = placed.get(r['id'], 0)
        extra = []
        if r is boss_room and bosses:
            extra = [rng.choices(list(bosses), list(bosses.values()))[0]]
        if not n and not extra:
            continue
        spots = _floor_spots(cell, r['floor'], n + len(extra), rng, near=r['mid'] if extra else None)
        for k, sp in enumerate(spots):
            b = extra[k] if k < len(extra) else rng.choices(list(bases), list(bases.values()))[0]
            ak = S.ED.new_key()
            cast.changes[ak] = {'base': b, 'cell': cell, 'p': [round(sp[0], 2), round(sp[1], 2), round(sp[2] + 2, 2), 0.0, 0.0,
                                                              round(rng.uniform(0, 2 * math.pi), 4)], 's': 1.0}
            out += 1
            boss += k < len(extra)
        report['rooms'][r['id']] = len(spots)
    if not out:
        raise ValueError('No floor found in the rooms to stand anyone on.')
    report.update(placed=out, boss=boss)
    label = 'Populate %s (%d)' % (pl.get('name') or 'dungeon', out)
    S.ED.apply(label, cast.changes)
    return {'report': report, 'label': label, 'edits': S.ED.summary()}
