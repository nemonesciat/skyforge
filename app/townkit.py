"""Town kits of one's own: a mod's own buildings laid out by New town, as the game's kits are (Black Marsh, 10 Dec 2026:
its towns are mud nests, stilt huts and xanmeer temple houses, which no game town is built from).

New town learns the game's kits from the game's towns (townlearn.py): which buildings, where each one's door is, the
yards round them, the street things, the spacing. A kit of one's own says the same in a file, so New town (and its
drawn streets) lays them out with the same rules: doors to the street, pads levelled, yards, street things, checks.

A kit file (JSON) is found in Data\\Skyforge\\TownKits\\ (a mod can ship it beside its meshes) or in Skyforge's home
folder town-kits\\:

  {"label": "Swamp tribe village",       what New town calls it
   "spacing": 1400, "gap": 300,           centre to centre along a street, the least room between two buildings
   "setback": 120, "width": 320,          the door this far back from the street's edge; the street this wide
   "road_tex": ["MyMod_MudPath"],         landscape textures streets are painted with (first one loaded); none: unpainted
   "buildings": [
     {"base": "MyMod_Hut01",              editor ID or key of the building (any kind with a model)
      "door": "MyMod_HutDoor01",          the door placed with it (editor ID or key), linked to its inside
      "door_at": [0, -310, 0, 0],         where that door stands in the building's own frame: x, y, z, its turn in
                                          degrees (clockwise from above, as the game turns), added to the building's
      "front_dz": 0,                      the building's origin over the ground in front of its door (default: minus
                                          the door's z, so the door's foot is on the ground)
      "role": "house",                    house | hall | inn | store | smith | shrine (the first inn and smith stand
                                          nearest the middle)
      "stand": "land",                    land | water | either: "water" stands in water at least "depth" deep
                                          (stilt houses), its origin "water_dz" over the water's level, no pad levelled
      "weight": 1,                        how often it's picked among its role's buildings
      "yards": [[["MyMod_Barrel01", 120, -200, 0, 30, 1.0]]],
                                          one or more yards: [base, x, y, z (over the ground; or "on" the building
                                          when z > 20 and inside its box), turn degrees, scale], in its frame
      "inside": {"like": "Skyrim.esm:0165AB", "pieces": [["MyMod_Wall01", x, y, z, rx, ry, rz, s], ...],
                 "door": ["MyMod_HutDoorIn01", x, y, z, rz], "arrive": [x, y, z, rz]}
                                          its own inside (else none): a new interior with "like"'s look (lighting,
                                          sounds), these pieces, the door back out and where you arrive coming in.
                                          Houses are never copies of each other: "shell": n (default 1) = the first
                                          n pieces are the room, the rest its furnishing; "trades": {"fisher":
                                          [pieces], ...} = furnishing by trade, one trade a house (it names the house:
                                          "trade_names": {"fisher": "Fisher's House"}); without trades the furnishing
                                          is turned round the room's middle, a different way in each house, clear of
                                          the door; "likes": [cells] = more looks, one picked a house
     }, ...],
   "street": [{"base": "MyMod_Totem01", "rate": 0.5, "road": 200}, ...],
                                          things along the streets: rate = how many a building, road = distance;
                                          "water": "float" (on the water: boats) or "in" (standing in it: mooring
                                          posts) puts one only where there's water; the rest only on dry ground
   "walkway": {"base": "MyMod_Walkway01", "length": 256, "deck": 60}
                                          a walkway piece (running along +y, its deck at z 0) laid end to end along
                                          streets over water and from each house standing in water to its street, its
                                          deck this high over the water
  }

The kit's id is 'town:' + the file's name. A name that can't be found leaves that entry out (listed in 'missing')."""
import json
import math
import os

FOLDER = 'skyforge\\townkits'
PREFIX = 'town:'


def find(data_dir=None, view=None, home_dir=None, extra=()):
    """{kit id: path} of every kit file: Data\\Skyforge\\TownKits (through an MO2 view when there is one), then the
    home folder's town-kits (a home file of the same name wins), then extra folders."""
    out = {}

    def add(path):
        if path.lower().endswith('.json'):
            out[PREFIX + os.path.splitext(os.path.basename(path))[0].lower()] = path
    if view is not None:
        for _rel, p in view.under(FOLDER):
            add(p)
    elif data_dir:
        d = os.path.join(data_dir, 'Skyforge', 'TownKits')
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else ():
            add(os.path.join(d, n))
    for d in list(extra) + ([os.path.join(home_dir, 'town-kits')] if home_dir else []):
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else ():
            add(os.path.join(d, n))
    return out


def load(path):
    with open(path, encoding='utf-8') as fh:
        spec = json.load(fh)
    if not isinstance(spec, dict) or not isinstance(spec.get('buildings'), list) or not spec['buildings']:
        raise ValueError('%s is not a town kit: it needs a "buildings" list.' % os.path.basename(path))
    return spec


def learnt_of(kit_id, spec, key_of, obnd_of):
    """The kit in the shape townlearn gives New town ({models, towns, streets}), every name made a key. key_of:
    editor ID or key -> key (ValueError when there's none); obnd_of: key -> [x0, y0, z0, x1, y1, z1] or None."""
    missing = []

    def k(n):
        try:
            return key_of(n)
        except (ValueError, KeyError):
            missing.append(str(n))
            return None
    models = {}
    for b in spec['buildings']:
        base, door = k(b.get('base')), k(b.get('door'))
        if not base or not door:
            continue
        ob = b.get('obnd') or obnd_of(base)
        if not ob:
            missing.append('%s (no bounds)' % b.get('base'))
            continue
        dx, dy, dz, drz = (list(b.get('door_at') or [0, ob[1], 0, 0]) + [0, 0, 0, 0])[:4]
        yards = []
        for yard in b.get('yards') or ():
            got = []
            for it in yard:
                yb = k(it[0])
                if not yb:
                    continue
                lx, ly, z, turn, s = (list(it[1:]) + [0, 0, 0, 0, 1.0])[:5]
                # (as townlearn's yard rows: base, x, y, dz over the building, gz over the ground, turn, rx, ry, s, on)
                got.append((yb, float(lx), float(ly), float(z), float(z), math.radians(float(turn)), 0.0, 0.0,
                            float(s), 'b' if float(z) > 20 else 'g'))
            if got:
                yards.append(got)
        inside = None
        if isinstance(b.get('inside'), dict) and b['inside'].get('door'):
            I = b['inside']
            pieces = []
            for p in I.get('pieces') or ():
                v = [float(x) for x in p[1:]] + [0.0] * 6
                pieces.append((k(p[0]), v[0], v[1], v[2], math.radians(v[3]), math.radians(v[4]), math.radians(v[5]),
                               float(p[7]) if len(p) > 7 else 1.0))
            ik = k(I['door'][0])
            like = k(I['like']) if I.get('like') else None
            if not like:
                missing.append('%s inside: no "like" cell for its look' % b.get('base'))
            if ik and like:
                inside = {'like': like, 'pieces': [p for p in pieces if p[0]],
                          'door': [ik] + [float(v) for v in I['door'][1:]], 'arrive': [float(v) for v in I.get('arrive') or I['door'][1:]],
                          # (how many of the pieces are the room itself: the rest is furnishing, varied house by house)
                          'shell': int(I.get('shell') or 1)}
                # (furnishing by trade: {trade: pieces} laid instead of the default furnishing; a house's trade names it)
                trades = {}
                for t, rows in (I.get('trades') or {}).items():
                    got = []
                    for p in rows:
                        v = [float(x) for x in p[1:]] + [0.0] * 6
                        kk = k(p[0])
                        if kk:
                            got.append((kk, v[0], v[1], v[2], math.radians(v[3]), math.radians(v[4]),
                                        math.radians(v[5]), float(p[7]) if len(p) > 7 else 1.0))
                    if got:
                        trades[str(t)] = got
                inside['trades'] = trades
                inside['names'] = {str(t): str(n) for t, n in (I.get('trade_names') or {}).items()}
                # (looks to choose among, house by house: lighting, sounds; the first is "like")
                inside['likes'] = [like] + [x for x in (k(c) for c in I.get('likes') or ()) if x and x != like]
        models[base] = {
            'kit': kit_id, 'own': True, 'edid': str(b.get('base')), 'role': b.get('role') or 'house',
            'obnd': [float(v) for v in ob], 'door': [float(dx), float(dy), float(dz), math.radians(float(drz))],
            'front_dz': float(b['front_dz']) if b.get('front_dz') is not None else -float(dz),
            'doors': {door: 1}, 'interiors': ['own'] if inside else [], 'inside': inside, 'yards': yards,
            'towns': [spec.get('label') or kit_id], 'kinds': {}, 'kit_label': spec.get('label') or kit_id, 'stand': b.get('stand') or 'land',
            'depth': float(b.get('depth') or 40.0), 'water_dz': float(b.get('water_dz') or 0.0),
            'weight': float(b.get('weight') or 1.0)}
    things = {}
    for s in spec.get('street') or ():
        sb = k(s.get('base'))
        if sb:
            things[sb] = {'n': float(s.get('rate') or 0.3), 'edid': str(s.get('base')), 'type': s.get('type') or 'STAT',
                          'gz': float(s.get('gz') or 0.0), 'road': float(s.get('road') or 150.0),
                          'water': s.get('water') if s.get('water') in ('float', 'in') else None}
    road_tex = []
    for t in spec.get('road_tex') or ():
        tk = k(t)
        if tk:
            road_tex.append(tk)
    towns = [{'name': spec.get('label') or kit_id, 'kit': kit_id, 'buildings': 99, 'city': False,
              'centre_gap': float(spec.get('spacing') or 1400.0), 'box_gap': float(spec.get('gap') or 300.0),
              'setback': float(spec.get('setback') or 120.0), 'road_width': float(spec.get('width') or 320.0),
              'road_tex': {t: 1 for t in road_tex}}]
    street = {'buildings': 1, 'things': things}
    W = spec.get('walkway')
    if isinstance(W, dict) and W.get('base'):
        wk = k(W['base'])
        if wk:
            street['walkway'] = {'key': wk, 'length': float(W.get('length') or 256.0), 'deck': float(W.get('deck') or 60.0)}
    return {'models': models, 'towns': towns, 'streets': {kit_id: street},
            'label': spec.get('label') or kit_id, 'missing': missing}
