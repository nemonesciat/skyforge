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
of the time about the house (DefaultSandboxEditorLocation512).

A race of one's own (races: {race: weight}, one race or a mix): each household's head is drawn by weight, the spouse
and children are the head's race, an inn's people each drawn. A job's villager of that race is copied when the game
has one; else the job's villager is copied and given the race with the head, face, hair, complexion, skin and voice of
one of the load order's characters of that race and sex (FaceGen is made at Save from them). A child is a child of the
race's own child race (NordRaceChild...); races without one (Argonian, Khajiit) have no children, as in the game.
Interiors of one's own that Skyforge can't tell the kind of (cells, kind: house, inn, store or smith; name: the town's)
are populated as that kind, a town faction of the name shared; a room with a door to outside gets the day out too, its
marker a few steps out in front of that door (a room with none, and an inn's people, stay in).
Outfits (outfits: {job: outfit, or [[outfit or null, weight]...]}, '*' for every grown-up without one of its own): the
character's default outfit, so a town's guards, warriors and hunters wear what's given."""
import math
import random
import re

S = None
HOW = {'fewer': 0.6, 'game': 1.0, 'more': 1.5}
MAX_HOUSE = 4
KINDS = ('house', 'inn', 'store', 'smith')      # (what an interior of one's own may be populated as)
SPREAD = 110.0             # (people stand at least this far apart)
MIN_GAP = 64.0             # (and never nearer than this, when a small room has no room for SPREAD)
JOB_FACTION = re.compile(r'^Job(?!RentRoom)', re.I)
GENERIC = re.compile(r'^(Lvl|Enc)', re.I)

PK = {'sleep': 'DefaultSleepEditorLoc24x8', 'sleep_late': 'DefaultSleepEditorLoc0x7', 'eat_am': 'DefaultEatEditorLoc8x1',
      'eat_pm': 'DefaultEatEditorLoc18x1', 'home': 'DefaultSandboxEditorLocation512', 'work': 'DefaultSandboxLinkCustom02512',
      'keyword': 'LinkCustom02', 'marker': 'XMarker'}


_CACHE = {'gd': None}
_FACES = {'gd': None}
FEMALE = 0x1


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


# Argonian names as the lore has them (the game has too few one-word Argonian names to mix: Black Marsh's Helstrom,
# 11 Dec 2026, got "Keeravaa" three times and "Deejaa" seven): Jel names (Heelar, Teeba-Ei) and translated ones
# (Walks-In-Shadow).
JEL = (['Hee', 'Jee', 'Tee', 'Wee', 'Mee', 'Nee', 'Sei', 'Ja', 'Ka', 'Ta', 'Wu', 'Hul', 'Ree', 'Sak', 'Bun', 'Okee',
        'Ves', 'Dee', 'Ah', 'Raj', 'Nesh', 'Xil', 'Zee', 'Tsle', 'Haj', 'Ulu', 'Ush', 'Gih', 'Pacho', 'Neeti'],
       ['lar', 'tei', 'wan', 'meeus', 'zish', 'keeus', 'ras', 'dul', 'jat', 'taka', 'nur', 'leel', 'sha', 'ruus', 'ma',
        'xith', 'kaar', 'teeus', 'deeh', 'pa', 'lus', 'neeus', 'gah', 'eix', 'zeel'],
       ['Ei', 'Ja', 'Lah', 'Ra', 'Tul', 'Nur', 'Eeto', 'Wan', 'Taj', 'Deeka'])
TRANSLATED = (['Walks', 'Sees', 'Swims', 'Hides', 'Sleeps', 'Sings', 'Waits', 'Wades', 'Runs', 'Listens', 'Dreams',
               'Bites', 'Climbs', 'Hums', 'Counts', 'Mends', 'Catches', 'Weaves', 'Carries', 'Follows'],
              ['In', 'Under', 'Through', 'With', 'Among', 'Beyond', 'By', 'On'],
              ['Reeds', 'Mud', 'Shadow', 'Rain', 'Roots', 'Lanterns', 'Fog', 'Sap', 'Water', 'Stones', 'Moss', 'Tides',
               'Embers', 'Feathers', 'Shells', 'Vines', 'Ripples', 'Ferns', 'Smoke', 'Bones'])


def _argonian_name(rng):
    r = rng.random()
    if r < 0.35:
        return '-'.join(rng.choice(x) for x in TRANSLATED)
    a = rng.choice(JEL[0]) + rng.choice(JEL[1])
    a = a[0].upper() + a[1:]
    return a if r < 0.7 else '%s-%s' % (a, rng.choice(JEL[2]))


def _make_name(rng, names, race, female, taken, argonian=False):
    """A name of their own: the start of one of the game's names of their race and sex and the end of another
    ('Al' + 'grid'), never one a game character or someone new already has. Argonians: a Jel or a translated name."""
    if argonian:
        for _ in range(400):
            n = _argonian_name(rng)
            if n.lower() not in taken:
                taken.add(n.lower())
                return n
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
    for k in range(2, 10000):               # (never one already taken: "Deejaa" seven times, 11 Dec 2026)
        n = rng.choice(lst) + ('a' if k == 2 else 'a%s' % 'eiou'[k % 4] * (k // 4 + 1))
        if n.lower() not in taken:
            break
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


# ---------- races and faces ----------

def _faces():
    """The load order's characters who could lend a race's face, read once a load: {races: {race key: {edid, name,
    playable, is_child, child}}, by: {(race key, female): [npc fid]}, voices: {(race key, female): commonest voice
    key}, names: {(race key, female): [first names]}}. Not templated for their looks, with head parts of their own."""
    import struct
    import tes4
    GD = S.GD
    if _FACES['gd'] is GD:
        return _FACES
    races, by, voices, names = {}, {}, {}, {}
    for f, (i, r) in GD.forms.items():
        if r.tag == 'RACE':
            fl = 0
            for t, d in tes4.iter_subrecords(GD.plugins[i].data(r)):
                if t == 'DATA' and len(d) >= 36:
                    fl = struct.unpack_from('<I', d, 32)[0]
                    break
            races[GD.key(f)] = {'edid': GD.edid(f) or '', 'name': GD.name(f) or GD.edid(f) or '', 'playable': bool(fl & 1),
                                'is_child': bool(fl & 4)}
    for f, (i, r) in GD.forms.items():
        if r.tag != 'NPC_':
            continue
        race = tpl = flags = uses = voice = None
        parts = 0
        try:
            for t, d in tes4.iter_subrecords(GD.plugins[i].data(r)):
                if t == 'RNAM' and len(d) >= 4:
                    race = GD.to_global(i, struct.unpack_from('<I', d)[0])
                elif t == 'TPLT' and len(d) >= 4:
                    tpl = struct.unpack_from('<I', d)[0]
                elif t == 'ACBS' and len(d) >= 20:
                    flags, uses = struct.unpack_from('<I', d)[0], struct.unpack_from('<H', d, 18)[0]
                elif t == 'PNAM':
                    parts += 1
                elif t == 'VTCK' and len(d) >= 4:
                    voice = GD.to_global(i, struct.unpack_from('<I', d)[0])
        except (ValueError, struct.error):
            continue
        if race is None or flags is None or race not in GD.forms or (tpl and uses & 1) or not parts:
            continue
        rk, fem = GD.key(race), bool(flags & FEMALE)
        by.setdefault((rk, fem), []).append(f)
        if voice and voice in GD.forms:
            v = voices.setdefault((rk, fem), {})
            v[GD.key(voice)] = v.get(GD.key(voice), 0) + 1
        n = (GD.name(f) or '').split(' ')[0]
        if len(n) >= 3 and n.isalpha():
            names.setdefault((rk, fem), set()).add(n)
    for rk, e in races.items():
        e['child'] = next((k for k, x in races.items() if x['edid'].lower() == (e['edid'] + 'Child').lower()), None)
    _FACES.clear()
    _FACES.update(gd=GD, races=races, by={k: sorted(v) for k, v in by.items()},
                  voices={k: max(v, key=v.get) for k, v in voices.items()}, names={k: sorted(v) for k, v in names.items()})
    return _FACES


def race_key(v):
    """A race named by its key ('Skyrim.esm:013740'), its editor ID (ArgonianRace) or its name (Argonian)."""
    R = _faces()['races']
    if v in R:
        return v
    low = str(v or '').strip().lower()
    for k, e in R.items():
        if e['edid'].lower() == low:
            return k
    got = [k for k, e in R.items() if e['name'].lower() == low and not e['is_child']]
    got.sort(key=lambda k: (not R[k]['playable'], 'vampire' in R[k]['edid'].lower(), k))
    if got:
        return got[0]
    raise ValueError('No race %s in the loaded plugins.' % v)


def _mix(races):
    """[(race key, weight)] from {race: weight} or [[race, weight]] or one race."""
    if not races:
        return []
    if isinstance(races, str):
        races = {races: 1.0}
    rows = list(races.items()) if isinstance(races, dict) else \
        [tuple(x) if isinstance(x, (list, tuple)) else (x, 1.0) for x in races]
    out = {}
    for r, w in rows:
        w = float(w)
        if w < 0:
            raise ValueError("A race's share can't be below 0.")
        if w > 0:
            k = race_key(r)
            out[k] = out.get(k, 0.0) + w
    if not out:
        raise ValueError('Give at least one race a share above 0.')
    return list(out.items())


def _outfit_key(v):
    """An outfit (OTFT) by key or editor ID (the plugin's new ones too); None keeps the character's own."""
    if v in (None, '', 'own'):
        return None
    v = str(v)
    if v.startswith('+R'):
        e = S.ED.records.get('%' + v)
        if e and e.get('_type') == 'OTFT':
            return v
        raise ValueError("%s isn't an outfit." % v)
    GD = S.GD
    if ':' in v:
        try:
            f = GD.from_key(v)
        except (KeyError, ValueError):
            f = None
        if f in GD.forms and GD.forms[f][1].tag == 'OTFT':
            return v
        raise ValueError("%s isn't an outfit in the loaded plugins." % v)
    low = v.lower()
    for k, e in S.ED.records.items():
        if e.get('_type') == 'OTFT' and (e.get('EDID') or '').lower() == low:
            return k[1:]
    for f, (_i, r) in GD.forms.items():
        if r.tag == 'OTFT' and (GD.edid(f) or '').lower() == low:
            return GD.key(f)
    raise ValueError('No outfit %s in the loaded plugins.' % v)


def _outfits(m):
    """{job: [(outfit key or None, weight)]}."""
    out = {}
    for role, v in (m or {}).items():
        rows = v if isinstance(v, list) else [[v, 1.0]]
        out[role] = [(_outfit_key(o), float(w)) for o, w in rows if float(w) > 0]
    return out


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
    out = {'ready': True, 'jobs': sorted(set(L['pool']) | {'villager'})}
    if q.get('races'):
        F = _faces()
        out['races'] = sorted([[k, e['name'], sum(len(F['by'].get((k, x), [])) for x in (False, True))]
                               for k, e in F['races'].items() if e['playable'] and not e['is_child']], key=lambda x: x[1])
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
        self.races = []         # [(race key, weight)]: a race of one's own (none: the villagers' own)
        self.outfits = {}
        self.left = {}          # what couldn't be made as asked: {what: n}
        self.race_of = {}       # npc key -> its race

    def draw_race(self):
        return self.rng.choices([r for r, _w in self.races], [w for _r, w in self.races])[0] if self.races else None

    def draw_outfit(self, role):
        rows = self.outfits.get(role) or (self.outfits.get('*') if role != 'child' else None)
        if not rows:
            return None
        return self.rng.choices([o for o, _w in rows], [w for _o, w in rows])[0]

    def note(self, what):
        self.left[what] = self.left.get(what, 0) + 1

    def face(self, race, female):
        """The fields that make a copy of a villager one of the race: the head of one of the load order's characters
        of that race and sex (faceserve's Copy face, its race too) and the race's commonest voice for the sex."""
        import faceserve
        if faceserve.S is None:
            faceserve.S = S
        F = _faces()
        donor = self.rng.choice(F['by'][(race, female)])
        got = faceserve._face_of(S.GD.key(donor))
        v = dict(got['value'] or {})
        if v.get('presets') is None:
            v['presets'] = {'nose': 0, 'eyes': 0, 'lips': 0}
        sets = {'RNAM': race, 'PNAM': got['parts'], 'HCLF': got['hair'] or '', 'FTST': got['complexion'] or '', 'NAM9': v}
        if got.get('weight') is not None:
            sets['NAM7.weight'] = got['weight']
        voice = F['voices'].get((race, female))
        if voice:
            sets['VTCK'] = voice
        return sets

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

    def cast_for(self, role, female, race):
        """(villager to copy, the race to give it or None): one of the race when the game has one for the job."""
        src = self.pick(role, female, race)
        if src is None or not race or src['race'] == race:
            return src, None
        by = _faces()['by']
        if not by.get((race, src['female'])):
            if female is not None or not by.get((race, not src['female'])):
                self.note('no face of the race to give')
                return None, None
            src = self.pick(role, not src['female'], None) or src
            if not by.get((race, src['female'])):
                return None, None
        return src, race

    def person(self, role, src, factions, packages, prefix, race=None):
        GD = S.GD
        f = GD.from_key(src['npc'])
        female = src['female']
        extra = {}
        if race and race != src['race']:
            extra = self.face(race, female)
        else:
            race = src['race']
        names = self.names
        if len(names.get((race, female)) or []) < 6:
            more = _faces()['names'].get((race, female)) or []
            if more:
                names = dict(names)
                names[(race, female)] = sorted(set(names.get((race, female)) or []) | set(more))
        arg = 'argonian' in ((_faces()['races'].get(race) or {}).get('edid') or '').lower()
        name = _make_name(self.rng, names, race, female, self.taken, argonian=arg)
        keep = []
        for fk in _factions_of(f):
            e = GD.edid(GD.from_key(fk))
            if JOB_FACTION.search(e):
                keep.append({'faction': fk, 'rank': 0})
        fac = keep + [{'faction': k, 'rank': 0} for k in factions if k]
        sets = {'FULL': name, 'SNAM': fac, 'PKID': [p for p in packages if p], 'VMAD': None}
        sets.update(extra)
        outfit = self.draw_outfit(role)
        if outfit:
            sets['DOFT'] = outfit
        key = self.record(src['npc'], 'NPC_', prefix + name, sets)
        self.made.append((key, role, name))
        self.race_of[key] = race
        return key, name, race, female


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


WALL_STEPS = 2


def _floor_spots(cell, start, n, rng, near=None, margin=None, spread=SPREAD):
    """Up to n spots on the floor round start (the room's flood fill, as Furnish finds it), clear of furniture and
    clutter, of each other and of the people already in the room (spread apart); near [x, y]: the spots nearest it
    first."""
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
    # (the people already standing in the room count: a second Populate, or a house copied with its people, put a man
    # on top of a seated woman, the owner in Black Marsh, 11 Dec 2026)
    there = [(t['p'][0], t['p'][1]) for t in things if t.get('actor') and t.get('state') != 'removed']
    sq = list(fl.items())
    rng.shuffle(sq)
    if near:
        sq.sort(key=lambda kv: math.hypot(ox + kv[0][0] * furnish.STEP - near[0], oy + kv[0][1] * furnish.STEP - near[1]))
    out = []
    for (i, j), h in sq:
        x, y = ox + i * furnish.STEP, oy + j * furnish.STEP
        # (a step clear of the walls: every square WALL_STEPS round is floor too; a person on the floor's edge stood,
        # or sat, half in the wall: the owner in Lilmoth, 12 Dec 2026)
        m = WALL_STEPS if margin is None else margin
        if m and any((i + a, j + b) not in fl for a in range(-m, m + 1) for b in range(-m, m + 1)):
            continue
        me = [(x - 24, y - 24), (x + 24, y - 24), (x + 24, y + 24), (x - 24, y + 24)]
        if any(b and furnish._overlap(me, b) for b in P.taken):
            continue
        if any(math.hypot(x - a, y - b) < spread for a, b, _c in out) or \
                any(math.hypot(x - a, y - b) < spread for a, b in there):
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


def _way_out(cell):
    """(outside cell, x, y, z) a few steps out in front of the door that leads from an interior to the outside, or
    None: its doors' links as the edits have them, else as the load order has them."""
    import refinfo
    things = S.cell(cell)['things'] if cell.startswith('+C') else S.cell_things(S.GD.from_key(cell))
    for t in things or []:
        if not t.get('door') or t.get('state') == 'removed':
            continue
        k = t['key']
        cur = S.ED.get(k)
        if cur is not None and 'tel' in cur:
            tel = cur['tel']
        else:
            tel = (refinfo.card(S.GD, k) or {}).get('teleport') if not k.startswith('+') else None
        if not tel or not tel.get('door') or not tel.get('p'):
            continue
        other = tel['door']
        dest = tel.get('cell') or (S.ED.new.get(other) or {}).get('cell')
        if not dest:
            try:
                dest = S.GD.key(S.GD.ref_cell[S.GD.from_key(other)])
            except (KeyError, ValueError):
                continue
        if _is_interior(dest):
            continue
        try:
            op = S._ref_state(other)['p']
        except (KeyError, ValueError):
            op = tel['p']
        a = tel['p']                        # (where one arrives outside: in front of the outside door)
        dx, dy = a[0] - op[0], a[1] - op[1]
        ln = math.hypot(dx, dy) or 1.0
        x, y = a[0] + dx / ln * 200, a[1] + dy / ln * 200
        try:                                # (the grid cell it stands in, when that's another of the game's)
            fid = S.GD.from_key(dest)
            world = S.GD.ext_cells.get(fid)
            g = S.GD.grid(world).get((int(x // S.GD.CELL_SIZE), int(y // S.GD.CELL_SIZE))) if world is not None else None
            if g is not None:
                dest = S.GD.key(g)
        except (KeyError, ValueError, AttributeError):
            pass
        return (dest, x, y, a[2])
    return None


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
    head = None             # (the head's race and sex, as made)
    for k, r in enumerate(roles):
        female, race = None, None
        if k == 1 and head and r != 'child':
            female, race = not head[1], head[0]     # (the head's spouse: the other sex, one race)
        elif r == 'child' and head:
            race = head[0]
        elif cast.races:
            race = cast.draw_race() if (role == 'inn' or not head) else head[0]     # (an inn's patrons each their own)
        give = None
        if cast.races:
            if r == 'child':
                R = _faces()['races']
                race = race if (R.get(race) or {}).get('is_child') else (R.get(race) or {}).get('child')
                if not race:
                    cast.note('children left out (the race has none)')
                    continue
            src, give = cast.cast_for(r, female, race)
        else:
            src = cast.pick(r, female, race)
        if not src:
            continue
        pk = _packages(r, F, work_pk, role)
        key, name, made_race, made_female = cast.person(r, src, [own, town_fac, crime], pk, prefix, give)
        if head is None:
            head = (made_race, made_female)
            cast.head_name = name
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
    """POST /api/populate {cell | town | cells: [cell or {cell, kind}], kind (house | inn | store | smith, for a place
    Skyforge can't tell), name (of a town of cells), crime (faction key, '' for none), how: fewer | game | more, seed, races: {race: weight}, outfits: {job: outfit
    or [[outfit or null, weight]]}}: one Undo."""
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
    cast.races = _mix(body.get('races'))
    cast.outfits = _outfits(body.get('outfits'))
    ED = S.ED
    if True:
        if body.get('cell') and _is_interior(body['cell']) and _place_kind(body['cell'])[0] == 'dungeon':
            return _dungeon(cast, body['cell'], L)
        kinds = {}
        if body.get('town'):
            places = [k for k, pl in ED.places.items() if (pl.get('town') or {}).get('id') == body['town']]
            if not places:
                raise ValueError('That town is gone (undone or deleted).')
            info = ED.places[places[0]]['town']
        elif body.get('cells'):
            # (interiors of one's own Skyforge can't tell the kind of, as a town: {cell, kind} or a key with body.kind)
            places, info = [], None
            for c in body['cells']:
                c = {'cell': c} if isinstance(c, str) else c
                if not _is_interior(c.get('cell') or ''):
                    raise ValueError('%s isn\'t an interior.' % c.get('cell'))
                places.append(c['cell'])
                if c.get('kind'):
                    kinds[c['cell']] = (c['kind'], True)
                elif body.get('kind'):
                    kinds[c['cell']] = (body['kind'], False)
        elif body.get('cell') and _is_interior(body['cell']):
            places = [body['cell']]
            info = (ED.places.get(body['cell']) or {}).get('town')
            if body.get('kind'):
                kinds[body['cell']] = (body['kind'], False)
        else:
            raise ValueError('Open a town of your own (New town), a house, an inn or a New dungeon to populate.')
        F = cast.F
        for k, _own in kinds.values():
            if k not in KINDS:
                raise ValueError('A place is a %s.' % ', '.join(KINDS))
        name = (info or {}).get('name') or body.get('name') or 'Home'
        prefix = re.sub(r'[^A-Za-z0-9]', '', name) or 'Home'
        like = _like_town(L, info)
        facs = (L.get('factions') or {}).get(like) or {}
        town_fac = cast.record(facs['town'], 'FACT', 'Town%sFaction' % prefix, {'FULL': name}) if facs.get('town') else None
        crime = facs.get('crime')
        if 'crime' in body:                     # (a crime faction of one's own, or none: '' (a land with no hold))
            crime = body['crime'] or None
        work = None
        if F['keys'].get('work'):
            # (rooms of their own (cells) as well as New town's: a day out wherever a room has a door to outside)
            work = cast.record(F['keys']['work'], 'PACK', '%sWork9x9' % prefix, {'PSDT.hour': 9, 'PSDT.duration': 540})
        total = 0
        report = {'people': 0, 'houses': 0, 'inns': 0, 'beds_owned': 0, 'owned': 0, 'roles': {}}
        for pk in places:
            role, tinfo = _place_kind(pk)
            if pk in kinds and (kinds[pk][1] or role not in ('house', 'inn', 'store', 'smith', 'hall')):
                role, tinfo = kinds[pk][0], None        # (a cell's own kind wins; the call's only where Skyforge can't tell)
            if role is None:
                continue
            door = (tinfo or {}).get('door')
            spot = None                             # (where the day's work is: (cell, x, y, z) out in front of the door)
            if work and door and door in ED.new:
                dp = ED.new[door]['p']
                h = dp[5]
                spot = (ED.new[door]['cell'], dp[0] + 300 * math.sin(h + math.pi), dp[1] + 300 * math.cos(h + math.pi), dp[2])
            elif work and role != 'inn':
                spot = _way_out(pk)
            marker = None
            if spot and F['keys'].get('marker'):
                marker = ED.new_key()
                # (sandboxed round within 512 of it, 9 to 18, through a linked reference)
                cast.changes[marker] = {'base': F['keys']['marker'], 'cell': spot[0],
                                        'p': [round(spot[1], 2), round(spot[2], 2), round(spot[3], 2), 0.0, 0.0, 0.0],
                                        's': 1.0, 'props': {'persistent': True}}
            cast.head_name = None
            people, own = _household(cast, pk, role, tinfo or info, F, work if marker else None, town_fac, crime, prefix)
            if not people:
                if marker:
                    del cast.changes[marker]
                continue
            # (a town house New town named by its trade is named by its head now: "Heem-Teeus's House"; the owner,
            # 12 Dec 2026: every house had been "Lilmoth House 2")
            pl = ED.places.get(pk) if pk.startswith('+C') else None
            if (pl and role == 'house' and (pl.get('town') or {}).get('auto_name') and cast.head_name
                    and pk not in cast.changes):
                first = cast.head_name.split(' ')[0] if ' ' in cast.head_name and '-' not in cast.head_name else cast.head_name
                new_name = "%s's House" % first if not first.endswith('s') else "%s' House" % first
                if new_name.lower() not in {(q.get('name') or '').lower() for q in ED.places.values() if isinstance(q, dict)}:
                    cast.changes[pk] = dict(pl, name=new_name, edid=S.edid_from(new_name),
                                            town=dict(pl['town'], auto_name=False))
            arrive = _arrive(pk)
            beds = _beds(pk)
            spots = []
            for gap in (SPREAD, MIN_GAP):        # (clear of the walls, then nearer them, then closer together)
                for m in (WALL_STEPS, 1, 0):
                    if arrive and len(spots) < len(people):
                        spots = _floor_spots(pk, arrive, len(people), cast.rng, near=beds[0][1] if beds else None,
                                             margin=m, spread=gap)
            if len(spots) < len(people):
                # (never two on one spot: those the floor has no room for aren't made; until 11 Dec 2026 they all
                # stood on the way in, on top of each other, and the game pushed them onto the tables and beds)
                for key, _r in people[len(spots):]:
                    cast.changes.pop('%' + key, None)
                    cast.recs.pop(key, None)
                    cast.made = [m for m in cast.made if m[0] != key]
                    cast.note('people the room had no floor for')
                people = people[:len(spots)]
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
        if cast.races:
            R = _faces()['races']
            made = {}
            for k, _r, _n in cast.made:
                nm = (R.get(cast.race_of.get(k)) or {}).get('name') or str(cast.race_of.get(k))
                made[nm] = made.get(nm, 0) + 1
            report['races'] = made
        if cast.outfits:
            report['outfits'] = sum(1 for k, _r, _n in cast.made if cast.changes['%' + k].get('DOFT'))
        if cast.left:
            report['left'] = cast.left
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
