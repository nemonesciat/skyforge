"""Merchants: right-click a person › Merchant… (web/merchant.js) makes them a vendor the way the game's own are made,
or shows and changes the setup of one of the game's vendors. Measured from the game's 190 vendor factions (Skyrim,
Update and the DLC, 30 Nov 2026):

- the vendor faction (FACT): DATA flag 0x4000 Vendor (0x8000 Can be an owner on most shops); VENC = the merchant chest
  (a placed CONT reference, ALWAYS persistent); VEND = the buy list (a FLST of VendorItem* keywords, shared: the game
  has ~20); VENV = open hour u16 @0, close hour u16 @2, radius u32 @4, only buys stolen u8 @8 (fences), buys all but
  the list u8 @9 (VendorItemsMisc = VendorNoSale + VendorItemKey, i.e. buys everything else); PLVD = where they sell:
  1 in a cell (98 of them: shops, 0-24), 12 near self (40: caravans, travellers), 0 near a reference (46: stalls and
  forges, 8-20, radius 256-1024).
- the chest: a CONT (Merchant*Chest: a leveled list a kind of goods, VendorGold* for their gold, PerkMasterTraderGold;
  DATA 0x02 respawns, on every one) placed persistent: 141 in the vendor's own shop interior (at or under the floor,
  out of reach), 39 outside in the world's persistent cell under the ground by the stall, only 8 in holding cells
  (the Thieves Guild's fences, the war's quartermasters, random encounters: people who move about). So the chest
  goes in the person's own cell, under their feet.
- the person: in the vendor faction, JobMerchantFaction and a job faction. The barter line is DialogueGeneric's
  OfferServicesTopic ("What have you got for sale?"): every response asks GetInFaction(JobMerchantFaction) and
  GetOffersServicesNow (the vendor faction's hours and place), most also a job faction (JobBlacksmithFaction,
  JobApothecaryFaction, JobInnkeeperFaction, JobMiscFaction, JobSpellFaction or JobCourtWizardFaction, JobFenceFaction,
  JobStreetVendorFaction, JobJewelerFaction, JobFletcherFaction, JobTailorFaction, JobInnServer); no voice-type check.
  Renting a room is JobRentRoomFaction + a quest of the inn's own: not made here.

GET /api/merchant?key=<placed person or NPC_>  the card: who, the kinds, the one that fits and why, their setup if
they're a vendor already, the game's vendors to copy from. GET /api/merchant/setup?fact=  a vendor faction's setup.
POST /api/merchant {key, kind, open, close, radius, where, stolen, inverted, vend, buys, gold, stock, respawn}: one
Undo. bind(server) is called once by server.py."""
import re
import struct

import schema
import tes4

S = None
REF_TOP = 0xFD          # (a thing placed since Save as a stand-in form ID, as server.NEW_TOP is for new records)
CELL_TOP = 0xFC         # (an interior of one's own, '+C…')
VENDOR = 0x4000
RESPAWN = 0x02

# (kind, label, job factions it adds, the game's vendor factions to start from (the first one loaded without
# conditions of its own), what it's for)
KINDS = [
    ('general', 'General goods', ['JobMiscFaction'], ['ServicesWhiterunBelethorsGoods', 'ServicesRiverwoodRiverwoodTrader'],
     'Buys and sells most things (Belethor, the Riverwood Trader)'),
    ('blacksmith', 'Blacksmith', ['JobBlacksmithFaction'], ['ServicesWhiterunWarmaidens', 'ServicesRiftenTheScorchedHammer'],
     'Weapons, armour, ore and ingots, leather (Adrianne, Balimund)'),
    ('apothecary', 'Apothecary', ['JobApothecaryFaction'], ['ServicesWhiterunArcadiasCauldtron', 'ServicesRiftenElgrimsElixirs'],
     'Potions, poisons, ingredients, recipes (Arcadia, Elgrim)'),
    ('inn', 'Innkeeper', ['JobInnkeeperFaction'], ['ServicesWhiterunBanneredMare', 'ServicesRiverwoodSleepingGiantInn'],
     'Food and drink (Hulda, Orgnar). Renting a room needs a quest of the inn\'s own: not made here'),
    ('spells', 'Spells', ['JobSpellFaction'], ['ServicesWhiterunFarengar', 'ServicesWinterholdNelacar'],
     'Spell tomes, scrolls, soul gems, staves, robes, jewellery (Farengar)'),
    ('street', 'Food stall', ['JobStreetVendorFaction'], ['ServicesWhiterunCarlotta', 'ServicesRiftenPlazaMarise'],
     'Fruit, vegetables, meat at a market stall (Carlotta)'),
    ('jeweller', 'Jeweller', ['JobJewelerFaction'], ['ServicesRiftenPlazaMadesi', 'ServicesMarkarthJewelryVendor'],
     'Rings, necklaces, gems, ingots (Madesi)'),
    ('fletcher', 'Fletcher', ['JobFletcherFaction'], ['ServicesWhiterunDrunkenHuntsman'],
     'Bows and arrows, hides (Elrindir)'),
    ('tailor', 'Tailor', ['JobTailorFaction'], ['ServicesSolitudeRadiantRaiments'],
     'Clothes and jewellery (Radiant Raiment)'),
    ('fence', 'Fence', ['JobFenceFaction', 'JobMiscFaction'], ['ServicesWindhelmNiranye', 'ServicesWinterholdCollegeEnthir',
                                                               'ServicesThievesGuildTonilia'],
     'Buys stolen goods (Niranye, Tonilia)'),
    ('caravan', 'Caravan', [], ['CaravanALeader', 'CaravanBLeader'],
     'Travelling trader: sells wherever they are (the Khajiit caravans)'),
]
KIND = {k[0]: k for k in KINDS}
JOB_KIND = {'JobFenceFaction': 'fence', 'JobBlacksmithFaction': 'blacksmith', 'JobApothecaryFaction': 'apothecary',
            'JobInnkeeperFaction': 'inn', 'JobInnServer': 'inn', 'JobSpellFaction': 'spells',
            'JobCourtWizardFaction': 'spells', 'JobStreetVendorFaction': 'street', 'JobJewelerFaction': 'jeweller',
            'JobFletcherFaction': 'fletcher', 'JobTailorFaction': 'tailor', 'JobMiscFaction': 'general'}
JOB_ORDER = ['JobFenceFaction', 'JobBlacksmithFaction', 'JobApothecaryFaction', 'JobInnkeeperFaction', 'JobInnServer',
             'JobSpellFaction', 'JobCourtWizardFaction', 'JobJewelerFaction', 'JobFletcherFaction', 'JobTailorFaction',
             'JobStreetVendorFaction', 'JobMiscFaction']
ALL_JOBS = sorted(set(JOB_KIND) | {'JobMerchantFaction'})
# (classes the game gives its vendors, measured over their members)
CLASS_KIND = [(r'Blacksmith|Smithing|HeavyArmor', 'blacksmith'), (r'Apothecary|Alchemy', 'apothecary'),
              (r'Fletcher', 'fletcher'), (r'Tailor', 'tailor'), (r'VendorFood', 'inn'), (r'Pawnbroker', 'general'),
              (r'Thief', 'fence'), (r'Mage|Sorcerer|Conjur|Destruction|Alteration|Illusion|Restoration|Wizard', 'spells')]
# (workbenches: FURN WBDT bench type)
BENCH_KIND = {2: 'blacksmith', 7: 'blacksmith', 5: 'apothecary', 6: 'apothecary', 3: 'spells', 4: 'spells'}
WHERE = {1: 'cell', 12: 'self', 0: 'near'}
WHERE_CODE = {'cell': 1, 'self': 12, 'near': 0}
STOCK_TYPES = ['LVLI', 'MISC', 'WEAP', 'ARMO', 'AMMO', 'ALCH', 'INGR', 'BOOK', 'SCRL', 'SLGM', 'KEYM', 'LIGH', 'APPA']

_idx = {}


def bind(server):
    global S
    S = server
    # (a record field may point at a thing placed since Save (a vendor's chest) or an interior of one's own (where
    # they sell): stand-in form IDs for them, as new records have)
    rfid, rkey, rname = server._rfid, server._rkey, server._rec_name

    def _rfid(key):
        if isinstance(key, str) and key.startswith('+C') and '|' not in key:
            return (CELL_TOP << 24) | int(key[2:], 16)
        if isinstance(key, str) and re.fullmatch(r'\+[0-9A-F]{6}', key):
            return (REF_TOP << 24) | int(key[1:], 16)
        return rfid(key)

    def _rkey(v):
        if v >> 24 == REF_TOP:
            return '+%06X' % (v & 0xFFFFFF)
        if v >> 24 == CELL_TOP:
            return '+C%06X' % (v & 0xFFFFFF)
        return rkey(v)

    def _rec_name(v):
        if v >> 24 == REF_TOP:
            e = S.ED.new.get('+%06X' % (v & 0xFFFFFF))
            return '%s (placed)' % _name(e['base']) if e else '? (gone)'
        if v >> 24 == CELL_TOP:
            pl = S.ED.places.get('+C%06X' % (v & 0xFFFFFF))
            return pl['name'] if pl else '? (gone)'
        return rname(v)
    server._rfid, server._rkey, server._rec_name = _rfid, _rkey, _rec_name


# ---------- what the game has ----------

def _u32(b, at=0):
    return struct.unpack_from('<I', b, at)[0]


def _index():
    """Made once a load: the game's vendor factions (FACT with a chest), who's in them, its job factions by editor
    ID, the buy lists and gold lists vendors use."""
    GD = S.GD
    if _idx.get('gd') is GD:
        return _idx
    fact_by, vendors, vend_lists, gold = {}, {}, set(), []
    for f, (i, rec) in GD.forms.items():
        if rec.tag == 'FACT':
            d = GD.plugins[i].fields(rec)
            e = tes4.zstr(d.get('EDID', b''))
            fact_by[e] = f
            if 'VENC' in d and _u32(d['VENC']):
                vendors[f] = {'chest': GD.to_global(i, _u32(d['VENC'])), 'members': [], 'conds': 'CTDA' in d}
                if 'VEND' in d and _u32(d['VEND']):
                    vend_lists.add(GD.to_global(i, _u32(d['VEND'])))
        elif rec.tag == 'LVLI':
            e = tes4.zstr(GD.plugins[i].fields(rec).get('EDID', b''))
            if e.startswith('VendorGold'):
                gold.append(f)
    by_npc = {}
    jobs = {fact_by[j]: j for j in ALL_JOBS if j in fact_by}
    npc_jobs = {}
    for f, (i, rec) in GD.forms.items():
        if rec.tag != 'NPC_':
            continue
        for t, b in tes4.iter_subrecords(GD.plugins[i].data(rec)):
            if t == 'SNAM' and len(b) >= 5:
                x = GD.to_global(i, _u32(b))
                if x in vendors:
                    vendors[x]['members'].append(f)
                    by_npc.setdefault(f, []).append(x)
                if x in jobs and struct.unpack_from('<b', b, 4)[0] >= -1:
                    npc_jobs.setdefault(f, set()).add(jobs[x])
    templates = {}
    for k, _label, job, prefer, _why in KINDS:
        cands = [fact_by[e] for e in prefer if fact_by.get(e) in vendors]
        if not cands:               # (none of those loaded: a vendor faction whose people have the job)
            cands = [v for v, x in vendors.items() if any(job[:1] and job[0] in npc_jobs.get(m, ()) for m in x['members'])]
        ok = [c for c in cands if not vendors[c]['conds'] and vendors[c]['chest'] in GD.forms]
        if ok or cands:
            templates[k] = (ok or cands)[0]
    _idx.clear()
    _idx.update(gd=GD, fact=fact_by, vendors=vendors, by_npc=by_npc, vend=sorted(vend_lists), gold=gold,
                npc_jobs=npc_jobs, templates=templates)
    return _idx


def _kind_of_jobs(jobs):
    for j in JOB_ORDER:
        if j in jobs:
            return JOB_KIND[j]
    return None


def _name(key):
    try:
        return S._rec_name(S._rfid(key)) if key else ''
    except (KeyError, ValueError):
        return '?'


def _edid_of(key):
    if key.startswith('+R'):
        return (S.ED.records.get('%' + key) or {}).get('EDID', '')
    try:
        return S.GD.edid(S.GD.from_key(key))
    except (KeyError, ValueError):
        return ''


def _rec(key):
    """(type, fields with global form IDs (stand-ins for new things), the record's own changes) of a record as the
    edits have it."""
    GD = S.GD
    if key.startswith('+R'):
        ch = S._new_rec(key)
        src = GD.from_key(ch['_from'])
    else:
        src = GD.from_key(key)
        ch = S.ED.records.get('%' + key, {})
    i, rec = GD.forms[src]
    fields = S._global_fields(src)
    if ch:
        fields = schema.apply(rec.tag, fields, ch, lambda k: S._rfid(k) if k else 0, lambda t: t.encode('utf-8') + b'\0')
    return rec.tag, fields, ch


def _first(fields, tag):
    return next((b for t, b in fields if t == tag), None)


def _factions(fields):
    """[[faction key, rank]] of an NPC_'s SNAM."""
    return [[S._rkey(_u32(b)), struct.unpack_from('<b', b, 4)[0]] for t, b in fields if t == 'SNAM' and len(b) >= 5]


def _is_vendor_fact(key):
    try:
        tag, f, _ch = _rec(key)
    except (KeyError, ValueError):
        return False
    if tag != 'FACT':
        return False
    c = _first(f, 'VENC')
    return bool(c and _u32(c))


# ---------- who ----------

def _person(key, q=None):
    """{npc, ref, cell, p, name}: from a placed person or an NPC_ record (then where they're placed, if anywhere)."""
    GD, ED = S.GD, S.ED
    q = q or {}
    ref = None
    if key.startswith('+R'):
        npc = key
    elif key.startswith('+'):
        e = ED.new.get(key)
        if e is None:
            raise ValueError('That person is gone (undone or deleted).')
        ref, npc = key, e['base']
    else:
        f = GD.from_key(key)
        tag = GD.forms[f][1].tag
        if tag == 'ACHR':
            ref, npc = key, GD.key(S._base_of(key))
        elif tag == 'NPC_':
            npc = key
        else:
            raise ValueError('Only a person can be a merchant.')
    if npc.startswith('+R'):
        if S._new_rec(npc).get('_type') != 'NPC_':
            raise ValueError('Only a person can be a merchant.')
    elif GD.forms[GD.from_key(npc)][1].tag != 'NPC_':
        raise ValueError('%s is a leveled character: open one of the people it picks from instead.' % _name(npc))
    if ref is None:                         # (where they stand: placed in these edits, else in the game)
        ref = next((k for k, e in ED.new.items() if e.get('base') == npc and not e.get('removed')), None)
        if ref is None and not npc.startswith('+R'):
            got = S._placed_people().get(GD.from_key(npc))
            ref = GD.key(got[0]) if got else None
    cell = p = None
    if ref and ref.startswith('+'):
        e = ED.new[ref]
        cell, p = e['cell'], list(e['p'])
    elif ref:
        f = GD.from_key(ref)
        cell = GD.key(GD.ref_cell[f])
        p = list((ED.get(ref) or S._game_state(ref))['p'])
    elif q.get('cell') and q.get('p'):      # (not placed anywhere: the open cell, where the camera looks)
        cell, p = q['cell'], [float(v) for v in q['p']][:3] + [0.0, 0.0, 0.0]
    return {'npc': npc, 'ref': ref, 'cell': cell, 'p': p, 'name': _name(npc) or _edid_of(npc)}


def _ref_fid(key):
    try:
        return S.GD.from_key(key)
    except (KeyError, ValueError):
        return None


def _cell_fid(cell):
    try:
        return S.GD.from_key(cell) if cell and not cell.startswith('+') else None
    except (KeyError, ValueError):
        return None


def _interior(cell):
    if not cell:
        return False
    if cell.startswith('+C'):
        return '|' not in cell
    return _cell_fid(cell) in S.GD.interiors


def suggest(person, fields):
    """(kind, [why]) for this person: their job factions, class, the place's owners and kind, the workbenches near."""
    GD = S.GD
    I = _index()
    score, why = {}, {}

    def add(k, n, said):
        score[k] = score.get(k, 0) + n
        why.setdefault(k, []).append(said)
    jobs = {_edid_of(fk) for fk, rank in _factions(fields) if rank >= 0}
    j = _kind_of_jobs(jobs)
    if j:
        add(j, 10, 'in %s' % next(x for x in JOB_ORDER if x in jobs))   # (their own job weighs most)
    c = _first(fields, 'CNAM')
    if c and _u32(c):
        ce = _edid_of(S._rkey(_u32(c)))
        for pat, k in CLASS_KIND:
            if re.search(pat, ce):
                add(k, 3, 'class %s' % ce)
                break
    cf = _cell_fid(person['cell'])
    if cf is not None and cf in GD.forms:
        d = GD.fields(cf)
        own = d.get('XOWN')
        if own and len(own) >= 4:
            o = GD.to_global(GD.forms[cf][0], _u32(own))
            kinds = {}
            for npc, facs in I['by_npc'].items():       # (the shop's owners: what kind of vendors they are)
                if o in _npc_factions_game(npc):
                    k = _kind_of_jobs(I['npc_jobs'].get(npc, ()))
                    if k:
                        kinds[k] = kinds.get(k, 0) + 1
            if kinds:
                k = max(kinds, key=kinds.get)
                add(k, 3, 'the place\'s owners (%s) sell: %s' % (GD.edid(o), KIND[k][1].lower()))
        loc = d.get('XLCN')
        if loc and len(loc) >= 4:
            lf = GD.to_global(GD.forms[cf][0], _u32(loc))
            if lf in GD.forms:
                kws = {GD.edid(GD.to_global(GD.forms[lf][0], v)) for t, b in tes4.iter_subrecords(
                    GD.plugins[GD.forms[lf][0]].data(GD.forms[lf][1])) if t == 'KWDA'
                    for v in struct.unpack('<%dI' % (len(b) // 4), b)}
                if 'LocTypeInn' in kws:
                    add('inn', 3, 'the place is an inn (LocTypeInn)')
                elif 'LocTypeStore' in kws:
                    add('general', 2, 'the place is a store (LocTypeStore)')
    for k, n in _benches(person).items():
        add(k, 2, n)
    if not score:
        return 'general', ['nothing about them says otherwise']
    best = max(score, key=lambda k: (score[k], -[x[0] for x in KINDS].index(k)))
    return best, why[best]


def _npc_factions_game(npc):
    GD = S.GD
    i, rec = GD.forms[npc]
    return {GD.to_global(i, _u32(b)) for t, b in tes4.iter_subrecords(GD.plugins[i].data(rec)) if t == 'SNAM'}


def _benches(person):
    """{kind: why} from the workbenches within 1500 of where they stand."""
    GD = S.GD
    out = {}
    if not person['p'] or not person['cell']:
        return out
    x, y = person['p'][0], person['p'][1]
    bases = []
    cf = _cell_fid(person['cell'])
    for r, (i, rec) in (GD.cell_refs.get(cf, {}) if cf is not None else {}).items():
        if rec.tag != 'REFR':
            continue
        d = GD.plugins[i].fields(rec)
        if 'DATA' not in d or 'NAME' not in d:
            continue
        px, py = struct.unpack_from('<2f', d['DATA'])
        if (px - x) ** 2 + (py - y) ** 2 <= 1500 ** 2:
            bases.append(GD.to_global(i, _u32(d['NAME'])))
    for e in S.ED.new.values():
        if e.get('cell') == person['cell'] and not e.get('base', '').startswith('+') and \
                (e['p'][0] - x) ** 2 + (e['p'][1] - y) ** 2 <= 1500 ** 2:
            bases.append(GD.from_key(e['base']))
    for b in bases:
        if b not in GD.forms or GD.forms[b][1].tag != 'FURN':
            continue
        w = GD.fields(b).get('WBDT')
        k = BENCH_KIND.get(w[0]) if w else None
        if k and k not in out:
            out[k] = 'a %s stands near (%s)' % ({'blacksmith': 'forge', 'apothecary': 'alchemy lab',
                                                 'spells': 'arcane enchanter'}[k], GD.edid(b))
    return out


# ---------- a setup ----------

def setup(fact):
    """A vendor faction's setup as the edits have it: hours, place, buy list, the chest and what's in it."""
    tag, f, _ch = _rec(fact)
    if tag != 'FACT':
        raise ValueError('%s isn\'t a faction.' % fact)
    venv = _first(f, 'VENV') or bytes(12)
    venv = venv + bytes(max(0, 12 - len(venv)))
    o, c, rad = struct.unpack_from('<HHI', venv)
    plvd = _first(f, 'PLVD')
    where, target = (struct.unpack_from('<II', plvd) if plvd and len(plvd) >= 8 else (12, 0))
    vend = _first(f, 'VEND')
    vend_key = S._rkey(_u32(vend)) if vend and _u32(vend) else ''
    buys = []
    if vend_key:
        _t, lf, _c = _rec(vend_key)
        buys = [S._rkey(_u32(b)) for t, b in lf if t == 'LNAM']
    chest = _first(f, 'VENC')
    chest_key = S._rkey(_u32(chest)) if chest and _u32(chest) else ''
    out = {'fact': fact, 'edid': _edid_of(fact), 'open': o, 'close': c, 'radius': rad, 'stolen': bool(venv[8]),
           'inverted': bool(venv[9]), 'where': WHERE.get(where, 'near'), 'target': S._rkey(target) if target else '',
           'vend': vend_key, 'buys': [_item(k) for k in buys], 'chest': chest_key, 'base': '', 'stock': [], 'gold': '',
           'respawn': True, 'shared': 0, 'flags': struct.unpack_from('<I', _first(f, 'DATA') or bytes(4))[0]}
    out['target_name'] = _name(out['target']) if out['target'] else ''
    if chest_key:
        base = _chest_base(chest_key)
        if base:
            out['base'] = base
            _t, cf, _c = _rec(base)
            data = _first(cf, 'DATA')
            out['respawn'] = bool(data and data[0] & RESPAWN)
            for t, b in cf:
                if t == 'CNTO':
                    k, n = S._rkey(_u32(b)), struct.unpack_from('<i', b, 4)[0]
                    if not out['gold'] and _edid_of(k).startswith('VendorGold'):
                        out['gold'] = k
                    else:
                        out['stock'].append(dict(_item(k), count=n))
            out['shared'] = _chest_users(chest_key)
    return out


def _chest_base(chest):
    if chest.startswith('+'):
        e = S.ED.new.get(chest)
        return e['base'] if e else ''
    try:
        return S.GD.key(S._base_of(chest))
    except (KeyError, ValueError):
        return ''


def _chest_users(chest):
    """How many vendor factions (the game's, and new ones) use this chest."""
    I = _index()
    n = 0
    if not chest.startswith('+'):
        f = S.GD.from_key(chest)
        n = sum(1 for v in I['vendors'].values() if v['chest'] == f)
    n += sum(1 for k, e in S.ED.records.items() if e.get('_type') == 'FACT' and e.get('VENC') == chest)
    return n


def _item(key):
    return {'key': key, 'name': _name(key), 'edid': _edid_of(key)}


def _template_setup(kind):
    I = _index()
    t = I['templates'].get(kind)
    if t is None:
        return None
    got = setup(S.GD.key(t))
    got['stock'] = [x for x in got['stock'] if not x['edid'].startswith('PerkInvestor')]   # (the shop's own investor)
    return got


def _vendor_of(npc, fields):
    """The vendor faction this person sells for (a new one first), or None. Being in one isn't enough: Ysolda is in
    Belethor's (ServicesWhiterunBelethorsGoods) without selling; the game's sellers are in a job faction too (Belethor's
    and Hulda's JobMerchantFaction rank is -1, so any rank)."""
    facs = _factions(fields)
    for fk, rank in facs:
        if fk.startswith('+R') and _is_vendor_fact(fk):
            return fk
    if not {_edid_of(fk) for fk, _r in facs} & set(ALL_JOBS):
        return None
    I = _index()
    for fk, rank in facs:
        if not fk.startswith('+') and S.GD.from_key(fk) in I['vendors']:
            return fk
    return None


def card(q):
    """GET /api/merchant: the card."""
    I = _index()
    person = _person(q['key'], q)
    _t, nf, _c = _rec(person['npc'])
    kind, why = suggest(person, nf)
    mine = _vendor_of(person['npc'], nf)
    cur = setup(mine) if mine else None
    if cur:
        jobs = {_edid_of(fk) for fk, rank in _factions(nf)}
        cur['kind'] = _kind_of_jobs(jobs) or ('caravan' if cur['where'] == 'self' else kind)
    kinds = []
    for k, label, job, _prefer, said in KINDS:
        t = _template_setup(k)
        if t is None:
            continue
        kinds.append({'id': k, 'label': label, 'why': said, 'jobs': job, 'from': t['edid'], 'setup': t})
    uses = _first(nf, 'ACBS')
    templated = bool(uses and len(uses) >= 20 and struct.unpack_from('<H', uses, 18)[0] & 0x4 and _first(nf, 'TPLT')
                     and _u32(_first(nf, 'TPLT')))
    vendors = []
    for f, v in I['vendors'].items():
        if not v['members'] or v['chest'] not in S.GD.forms:
            continue
        m = v['members'][0]
        vendors.append({'fact': S.GD.key(f), 'edid': S.GD.edid(f), 'name': S.GD.name(m) or S.GD.edid(m),
                        'kind': _kind_of_jobs(I['npc_jobs'].get(m, ())) or ''})
    vendors.sort(key=lambda x: (x['name'].lower(), x['edid']))
    return {'person': dict(person, interior=_interior(person['cell']), cell_name=_cell_name(person['cell']),
                           templated=templated),
            'kind': kind, 'why': why, 'current': cur, 'kinds': kinds, 'vendors': vendors,
            'lists': [_buy_list(f) for f in I['vend']], 'gold': [_item(S.GD.key(f)) for f in I['gold']]}


def _buy_list(f):
    """One of the game's buy lists: its keywords, and whether the vendors who use it buy all BUT them (VENV @9)."""
    GD = S.GD
    k = GD.key(f)
    _t, lf, _c = _rec(k)
    users = [v for v, x in _index()['vendors'].items() if _u32(GD.fields(v).get('VEND', bytes(4))) and
             GD.to_global(GD.forms[v][0], _u32(GD.fields(v)['VEND'])) == f]
    inv = sum(1 for v in users if len(GD.fields(v).get('VENV') or b'') > 9 and GD.fields(v)['VENV'][9])
    return dict(_item(k), buys=[_item(S._rkey(_u32(b))) for t, b in lf if t == 'LNAM'], inverted=inv * 2 > len(users),
                used=len(users))


def _cell_name(cell):
    if not cell:
        return ''
    if cell.startswith('+C'):
        pl = S.ED.places.get(cell.split('|')[0])
        return pl['name'] if pl else cell
    f = _cell_fid(cell)
    if f is None or f not in S.GD.forms:
        return cell
    return S.GD.name(f) or S.GD.edid(f) or 'Wilderness'


def setup_get(q):
    """GET /api/merchant/setup?fact= (Use an existing vendor's setup)."""
    got = setup(q['fact'])
    I = _index()
    f = S.GD.from_key(q['fact']) if not q['fact'].startswith('+') else None
    v = I['vendors'].get(f)
    if v and v['members']:
        got['kind'] = _kind_of_jobs(I['npc_jobs'].get(v['members'][0], ())) or ''
    got['stock'] = [x for x in got['stock'] if not x['edid'].startswith('PerkInvestor')]
    return got


# ---------- making it ----------

def _hour(v, name):
    try:
        h = int(v)
    except (TypeError, ValueError):
        raise ValueError('%s is an hour, 0 to 24.' % name)
    if not 0 <= h <= 24:
        raise ValueError('%s is an hour, 0 to 24.' % name)
    return h


def _key_ok(k, types=None):
    if not k:
        return False
    if k.startswith('+R'):
        e = S.ED.records.get('%' + k)
        return bool(e) and (types is None or e.get('_type') in types)
    try:
        f = S.GD.from_key(k)
    except (KeyError, ValueError):
        return False
    return f in S.GD.forms and (types is None or S.GD.forms[f][1].tag in types)


def apply(body):
    """POST /api/merchant: the person made a vendor (or their setup changed), one Undo."""
    ED = S.ED
    person = _person(body['key'], body)
    npc = person['npc']
    _t, nf, nch = _rec(npc)
    kind = body.get('kind') or 'general'
    if kind not in KIND:
        raise ValueError('There\'s no kind of merchant called %s.' % kind)
    I = _index()
    o, c = _hour(body.get('open', 0), 'Opens'), _hour(body.get('close', 24), 'Closes')
    radius = max(0, int(body.get('radius') or 0))
    where = body.get('where') or ('cell' if _interior(person['cell']) else 'self')
    if where not in WHERE_CODE:
        raise ValueError('Where they sell: in this place, wherever they are, or near a thing.')
    target = ''
    if where == 'cell':
        target = person['cell']
        if not _interior(target):
            raise ValueError('"In this place" is for an interior: outside, choose wherever they are or near a thing.')
    elif where == 'near':
        target = body.get('target') or person['ref'] or ''
        if not target:
            raise ValueError('Near what? Place them first, or pick a thing to sell near.')
        if target.startswith('+') and target not in S.ED.new or not target.startswith('+') and                 _ref_fid(target) not in S.GD.ref_cell:
            raise ValueError('The thing they sell near is gone (undone or deleted).')
    stock = []
    for row in body.get('stock') or []:
        if not _key_ok(row.get('item'), STOCK_TYPES):
            raise ValueError('%s can\'t go in a merchant chest.' % (row.get('item') or 'That'))
        n = int(row.get('count') or 1)
        if n < 1:
            raise ValueError('A count is 1 or more.')
        stock.append({'item': row['item'], 'count': n})
    gold = body.get('gold') or ''
    if gold and not _key_ok(gold, ['LVLI', 'MISC']):
        raise ValueError('Gold is one of the game\'s VendorGold lists.')
    if gold:
        stock.insert(0, {'item': gold, 'count': 1})
    if len(stock) > 255:
        raise ValueError('A chest holds at most 255 kinds of things.')
    vend = body.get('vend') or ''
    if vend and not _key_ok(vend, ['FLST']):
        raise ValueError('The buy list is a form list of keywords.')
    buys = body.get('buys')
    if buys is not None:
        for k in buys:
            if not _key_ok(k, ['KYWD']):
                raise ValueError('%s isn\'t a keyword.' % k)

    changes, made = {}, []
    taken = set()

    def edid(base):
        base = re.sub(r'[^A-Za-z0-9_]', '', base) or 'Merchant'
        e, n = base, 2
        while S._edid_taken(e) or e.lower() in taken:
            e, n = '%s%d' % (base, n), n + 1
        taken.add(e.lower())
        return e
    stem = re.sub(r'[^A-Za-z0-9]', '', _edid_of(npc) or person['name']) or 'Merchant'
    fact = _vendor_of(npc, nf)
    tmpl = I['templates'].get(kind)
    if tmpl is None:
        raise ValueError('None of the game\'s %s vendors is loaded to start from.' % KIND[kind][1].lower())
    tkey = S.GD.key(tmpl)
    tset = setup(tkey)

    # (the buy list: one of the game's as it is, else a list of their own)
    if buys is not None:
        have = []
        if vend:
            _x, lf, _c = _rec(vend)
            have = [S._rkey(_u32(b)) for t, b in lf if t == 'LNAM']
        if not vend or list(buys) != have:
            if vend.startswith('+R'):
                changes['%' + vend] = dict(S.ED.records['%' + vend], LNAM=list(buys))
            else:
                src = vend or tset['vend']
                if not src:
                    raise ValueError('No buy list to start from.')
                key = ED.new_record_key()
                changes['%' + key] = {'_from': src, '_type': 'FLST', 'EDID': edid('VendorItems' + stem), 'LNAM': list(buys)}
                made.append(key)
                vend = key
    if not vend:
        vend = tset['vend']

    # (the chest: theirs, else a new one copied from the kind's, under their feet)
    chest, base = (None, None)
    if fact:
        cur = setup(fact)
        chest, base = cur['chest'] or None, cur['base'] or None
    if not base:
        base = ED.new_record_key()
        changes['%' + base] = {'_from': tset['base'], '_type': 'CONT', 'EDID': edid('Merchant' + stem + 'Chest')}
        made.append(base)
    if not chest:
        if not person['cell'] or not person['p']:
            raise ValueError('%s isn\'t placed anywhere: place them first (their chest goes where they are).' % person['name'])
        x, y, z = person['p'][:3]
        cell = person['cell']
        cf = _cell_fid(cell)
        world = next((w for w, pc in S.GD.world_persistent.items() if pc == cf), None) if cf is not None else None
        if world is not None:               # (a persistent person outside: the grid cell under them; Save writes the
            g = S.GD.grid(world).get((int(x // S.GD.CELL_SIZE), int(y // S.GD.CELL_SIZE)))   # chest, persistent, in
            if g is not None:                                                                   # the world's own)
                cell = S.GD.key(g)
        else:
            # (indoors: under the room's lowest floor, not under the person. A trader upstairs had their chest 300
            # under their feet, so it hung in the room below; Black Marsh, 19 Dec 2026)
            there = S.cell(cell)['things'] if cell.startswith('+C') else (S.cell_things(cf) if cf is not None else [])
            zs = [float(t['p'][2]) for t in there if t.get('p') and t.get('state') != 'removed']
            if zs:
                z = min([z] + zs)
        chest = ED.new_key()
        changes[chest] = {'base': base, 'cell': cell, 'p': [float(x), float(y), round(float(z) - 300.0, 2), 0.0, 0.0, 0.0],
                          's': 1.0, 'props': {'persistent': True}}
    cont = dict(changes.get('%' + base) or ED.records.get('%' + base, {}))
    _t, cf_, _c = _rec(changes['%' + base]['_from'] if '_from' in changes.get('%' + base, {}) else base)
    flags = (_first(cf_, 'DATA') or b'\0')[0]
    respawn = body.get('respawn', True)
    cont.update({'CNTO': stock, 'DATA.flags': (flags | RESPAWN) if respawn else (flags & ~RESPAWN)})
    changes['%' + base] = cont

    # (the vendor faction)
    sets = {'VENC': chest, 'VEND': vend, 'VENV.open': o, 'VENV.close': c, 'VENV.radius': radius,
            'VENV.stolen': 1 if body.get('stolen') else 0, 'VENV.inverted': 1 if body.get('inverted') else 0,
            'PLVD.where': WHERE_CODE[where], 'PLVD.target': target}
    if fact:
        e = dict(changes.get('%' + fact) or ED.records.get('%' + fact, {}))
        _t, ff, _c = _rec(fact)
        sets['DATA.flags'] = struct.unpack_from('<I', _first(ff, 'DATA') or bytes(4))[0] | VENDOR
        e.update(sets)
        changes['%' + fact] = e
        label = 'Merchant: %s' % person['name']
    else:
        fact = ED.new_record_key()
        e = {'_from': tkey, '_type': 'FACT', 'EDID': edid('Services' + stem), 'FULL': '%s (vendor)' % person['name']}
        sets['DATA.flags'] = tset['flags'] | VENDOR
        e.update(sets)
        changes['%' + fact] = e
        made.append(fact)
        label = 'Make %s a merchant' % person['name']

    # (the person: in the vendor faction, JobMerchantFaction and the kind's job faction; another kind's job let go)
    facs = _factions(nf)
    want = ['JobMerchantFaction'] + KIND[kind][2]
    other = {j for j in JOB_KIND if j not in want}
    keep = [[fk, r] for fk, r in facs if _edid_of(fk) not in other or fk.startswith('+')]
    have = {fk for fk, r in keep}
    for j in want:
        jf = I['fact'].get(j)
        if jf is None:
            raise ValueError('%s isn\'t loaded: the game\'s barter lines ask for it.' % j)
        jk = S.GD.key(jf)
        if jk not in have:
            keep.append([jk, 0])
        else:
            for row in keep:                # (a rank of -1 isn't in it)
                if row[0] == jk and row[1] < 0:
                    row[1] = 0
    if fact not in have:                    # (first: someone in another vendor faction as well (a shop's household)
        keep.insert(0, [fact, 0])           # sells for their own)
    npc_e = dict(changes.get('%' + npc) or (S._new_rec(npc) if npc.startswith('+R') else ED.records.get('%' + npc, {})))
    npc_e['SNAM'] = [{'faction': fk, 'rank': r} for fk, r in keep]
    changes['%' + npc] = npc_e

    # (checked: every record laid over as Save will, before anything changes)
    for k, v in changes.items():
        if not k.startswith('%'):
            continue
        rk = k[1:]
        src = S.GD.from_key(v['_from']) if '_from' in v else S.GD.from_key(rk)
        tag = S.GD.forms[src][1].tag
        schema.apply(tag, S._global_fields(src), v, lambda kk: S._rfid(kk) if kk else 0, lambda t: t.encode('utf-8') + b'\0')
    ED.apply(label, changes)
    return {'edits': ED.summary(), 'fact': fact, 'chest': chest, 'base': base, 'made': made,
            'setup': setup(fact)}


GET = {'/api/merchant': card, '/api/merchant/setup': setup_get, '/api/merchant/item': lambda q: _item(q['key'])}
POST = {'/api/merchant': apply}
