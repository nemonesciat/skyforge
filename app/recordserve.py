"""Records: the Object Window's lists and search, a record in plain fields, its versions, editing, new and deleted records, game settings, relationships, races' head parts and animations, perks, AI packages.

Part of the server (server.py binds it at start: `S` is server.py as it runs, and every name of the
server's own here is read through it, as a bare name in server.py was)."""
import re
import struct
import threading

import assets
import condfuncs
import fidmap
import gamedata
import schema
import tes4

S = None            # (server.py)


def bind(server):
    global S
    S = server


def cells(world=None):
    """The Cell View: interiors, or one worldspace's cells by grid."""
    out = []
    if world and world.startswith('+C'):
        info = S.own_world_info(world)
        x0, y0, x1, y1 = info['bounds']
        return [{'id': '%s|%d,%d' % (world, x, y), 'edid': '', 'name': '', 'x': x, 'y': y, 'plugin': 'yours, not saved yet'}
                for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    if world:
        w = S.GD.from_key(world)
        for (x, y), c in S.GD.grid(w).items():
            out.append({'id': S.GD.key(c), 'edid': S.GD.edid(c), 'name': S.GD.name(c), 'x': x, 'y': y,
                        'plugin': S.fname(S.GD.forms[c][0])})
        out.sort(key=lambda c: (c['x'], c['y']))
    else:
        for c in S.GD.interiors:
            ci = S.ED.cellinfo.get('@' + S.GD.key(c), {})
            out.append({'id': S.GD.key(c), 'edid': ci.get('edid', S.GD.edid(c)), 'name': ci.get('name', S.GD.name(c)),
                        'plugin': S.fname(S.GD.forms[c][0]), 'renamed': 'edid' in ci})
        out.sort(key=lambda c: c['edid'].lower())
        own = [{'id': k, 'edid': pl['edid'], 'name': pl.get('name', ''), 'plugin': 'yours, not saved yet', 'own': True}
               for k, pl in S.ED.places.items() if pl['kind'] == 'interior']
        out = sorted(own, key=lambda c: c['edid'].lower()) + out
    return out


def worlds():
    out = [{'id': k, 'edid': pl['edid'], 'name': pl.get('name', ''), 'cells': len(__import__('relief').cells(pl)), 'own': True}
           for k, pl in S.ED.places.items() if pl['kind'] == 'world']
    for w in S.GD.worlds():
        n = len(S.GD.grid(w))
        if n:
            out.append({'id': S.GD.key(w), 'edid': S.GD.edid(w), 'name': S.GD.name(w), 'cells': n})
    out.sort(key=lambda w: -w['cells'])
    return out


_MARKERS = {}       # ({(id(GD), world fid): [markers]}: a mod's world's map markers, read once a load)


def places_find(q):
    """GET /api/places/find?q=: worlds and the map markers of mods' own worlds (and unsaved ones) whose names match, for
    Open a place (Ctrl+K): an outdoor world of one's own has no named cells, so typing its name or a town's found
    nothing (the owner, 6 Dec 2026, a world made from a height map). [{kind 'world'|'marker', name, edid, world, p}]."""
    import outside
    text = str((q or {}).get('q') or '').strip().lower()
    if len(text) < 2:
        return []
    gd = S.GD
    official = {n.lower() for n in gamedata.OFFICIAL}
    out = []
    xy = re.match(r'^\s*(-?\d+)\s*[, ]\s*(-?\d+)\s*$', text)
    with S._lock:
        for w in gd.worlds():
            grid = gd.grid(w)
            if not grid:
                continue
            key, edid, name = gd.key(w), gd.edid(w) or '', gd.name(w) or ''
            if xy and (int(xy.group(1)), int(xy.group(2))) in grid:      # ('4, -2': that cell in every world that has it)
                cx, cy = int(xy.group(1)), int(xy.group(2))
                out.append({'kind': 'cell', 'name': '%s %d, %d' % (name or edid, cx, cy), 'edid': edid, 'world': key,
                            'p': [(cx + 0.5) * gd.CELL_SIZE, (cy + 0.5) * gd.CELL_SIZE], 'n': len(grid)})
            if text in (edid + ' ' + name).lower():
                xs = [x for x, _y in grid]
                ys = [y for _x, y in grid]
                out.append({'kind': 'world', 'name': name or edid, 'edid': edid, 'world': key,
                            'p': [(sum(xs) / len(xs) + 0.5) * gd.CELL_SIZE, (sum(ys) / len(ys) + 0.5) * gd.CELL_SIZE]})
            if key.split(':')[0].lower() in official or key.lower().startswith('cc'):
                continue
            if (id(gd), w) not in _MARKERS:
                if len(_MARKERS) > 64:
                    _MARKERS.clear()
                _MARKERS[(id(gd), w)] = outside.markers(gd, w)
            for m in _MARKERS[(id(gd), w)]:
                if text in m['name'].lower():
                    out.append({'kind': 'marker', 'name': m['name'], 'edid': edid, 'world': key, 'p': m['p']})
        for k, st in S.ED.new.items():          # (markers placed since Save)
            mk = ((st or {}).get('props') or {}).get('marker') if isinstance(st, dict) else None
            if mk and text in str(mk.get('name') or '').lower():
                cell = st.get('cell') or ''
                try:
                    w = gd.ext_cells.get(gd.from_key(cell)) if ':' in cell else None
                except (KeyError, ValueError):
                    w = None
                wk = gd.key(w) if w is not None else cell.split('|')[0]
                out.append({'kind': 'marker', 'name': mk['name'], 'edid': gd.edid(w) if w is not None else '', 'world': wk,
                            'p': [st['p'][0], st['p'][1], st['p'][2], st['p'][5] if len(st['p']) > 5 else 0]})
    active = str(getattr(S, 'ACTIVE', '') or '').lower()
    mine = lambda h: 0 if h['world'].split(':')[0].lower() == active else 1 if h['world'].split(':')[0].lower() not in         official else 2                     # (the plugin's own worlds first, then other mods', then the game's)
    out.sort(key=lambda h: (mine(h), h['kind'] == 'marker', -h.get('n', 0), not h['name'].lower().startswith(text),
                            h['name'].lower()))
    for h in out:
        h.pop('n', None)
    return out[:40]


_counted = {}       # (the load order's records by type, counted once a load: {id(GD): {type: n}})


def object_tree():
    if id(S.GD) not in S._counted:
        S._counted.clear()
        c = S._counted[id(S.GD)] = {}
        for _fid, (_i, rec) in S.GD.forms.items():
            c[rec.tag] = c.get(rec.tag, 0) + 1
    counts = dict(S._counted[id(S.GD)])
    for e in S.ED.records.values():
        if '_from' in e:
            counts[e['_type']] = counts.get(e['_type'], 0) + 1
    return [{'group': g, 'kinds': [{'label': lab, 'type': t, 'count': counts.get(t, 0)} for lab, t in kinds]}
            for g, kinds in S.OBJECT_TREE]


TYPE_INDEX = None
_TYPE_LOCK = threading.Lock()
_NOT_RECORDS = {'REFR', 'ACHR', 'NAVM', 'LAND', 'CELL', 'PGRE', 'PHZD', 'INFO', 'NAVI', 'WRLD', 'DIAL', 'PARW', 'PBAR',
                'PBEA', 'PCON', 'PFLA', 'PMIS', 'PHZD'}


def _types():
    """{type: [form IDs]} and [(editor ID lower case, form ID, type)] of every record but placed things: made once a
    load (a second or two), for the Object Window's lists and record search boxes."""
    with S._TYPE_LOCK:
        if S.TYPE_INDEX is None or S.TYPE_INDEX[0] is not S.GD:
            by, words = {}, []
            for fid, (i, rec) in S.GD.forms.items():
                by.setdefault(rec.tag, []).append(fid)
                if rec.tag not in S._NOT_RECORDS:
                    words.append((S.GD.edid(fid).lower(), fid, rec.tag))
            S.TYPE_INDEX = (S.GD, by, words)
        return S.TYPE_INDEX[1], S.TYPE_INDEX[2]


# Everyday words for what the game names otherwise (the owner, 6 Dec 2026: searching "bookshelf" found only Hearthfire's
# build-menu items; the game's 133 shelves are "Shelf"). Measured over the game's and DLC's placeable records: no
# "carpet", "couch", "sofa", "vase", "painting" or "cookpot" anywhere; rugs and pelts, benches, urns, cauldrons instead.
SEARCH_ALSO = {
    'bookshelf': ['shelf'], 'bookshelves': ['shelf'], 'bookcase': ['shelf'], 'shelves': ['shelf'],
    'carpet': ['rug', 'pelt'], 'couch': ['bench'], 'sofa': ['bench'], 'settee': ['bench'],
    'vase': ['urn'], 'pot': ['urn', 'cauldron'], 'cookpot': ['cauldron'], 'cooking': ['cauldron', 'spit'],
    'mug': ['tankard'], 'cup': ['goblet', 'tankard'], 'lamp': ['lantern', 'sconce', 'candle'],
    'fireplace': ['hearth', 'firepit'], 'campfire': ['firepit'], 'stairs': ['steps'], 'staircase': ['stairs', 'steps'],
    'column': ['pillar'], 'pillar': ['column'], 'cabinet': ['cupboard', 'wardrobe'], 'cupboard': ['wardrobe'],
    'wardrobe': ['cupboard'], 'closet': ['wardrobe', 'cupboard'], 'painting': ['tapestry', 'banner'],
    'picture': ['tapestry', 'banner'], 'flag': ['banner'], 'sack': ['bag'], 'bag': ['sack'], 'trunk': ['chest'],
    'box': ['crate', 'chest'], 'seat': ['chair', 'bench', 'stool'],
}


def search_words(q):
    """What a search also looks for: the words as typed first, then the game's own word for an everyday one (also
    while it's being typed: 'booksh' looks for 'shelf' too)."""
    q = (q or '').lower()
    out = [q]
    if not q or '*' in q:
        return out
    for k, also in SEARCH_ALSO.items():
        if k in q:
            out += [q.replace(k, a) for a in also]
        elif len(q) >= 4 and k.startswith(q):
            out += also
    return list(dict.fromkeys(x for x in out if x))


def _matcher(q):
    """The Object Window's filter: words found anywhere, or with * a wildcard over the whole editor ID or name, as the
    CK's (NorRmSm*Ex finds NorRmSmWallSideEx01); everyday words find the game's own (search_words)."""
    q = q.lower()
    if '*' in q:
        rx = re.compile('.*'.join(re.escape(part) for part in q.split('*')))     # (anywhere in it, as the CK's)
        return lambda *texts: any(rx.search(t.lower()) for t in texts if t)
    words = search_words(q)
    return lambda *texts: not q or any(w in (t or '').lower() for w in words for t in texts)


# the Object Window's columns for a kind, as the CK's (value, weight, damage…): (path, label, scale); read from the
# kind's own layout in schema.SHOW, the unsaved edits laid over (CK parity, 4 Dec 2026)
_VW = [('DATA.value', 'Value', 1), ('DATA.weight', 'Weight', 1)]
KIND_COLUMNS = {
    'WEAP': _VW + [('DATA.damage', 'Damage', 1), ('DNAM.speed', 'Speed', 1), ('DNAM.reach', 'Reach', 1)],
    'ARMO': _VW + [('DNAM.rating', 'Armour', 0.01)],
    'AMMO': _VW + [('DATA.damage', 'Damage', 1)],
    'ALCH': [('ENIT.value', 'Value', 1), ('DATA.weight', 'Weight', 1)],
    'INGR': _VW, 'MISC': _VW, 'BOOK': _VW, 'KEYM': _VW, 'SLGM': _VW, 'SCRL': _VW + [('SPIT.cost', 'Cost', 1)],
    'APPA': _VW, 'LIGH': _VW, 'SPEL': [('SPIT.cost', 'Cost', 1)],
    'NPC_': [('ACBS.level', 'Level', 1), ('ACBS.health', 'Health +', 1)],
}


def _kind_specs(rtype):
    """[(path, label, fmt, off, scale)] of KIND_COLUMNS that the kind's layout has."""
    out = []
    members = {}
    for sp in schema.SHOW.get(rtype, []):
        if isinstance(sp[1], list):
            for m in sp[1]:
                members[sp[0] + '.' + m[0]] = (m[1], m[2])
    for path, label, scale in KIND_COLUMNS.get(rtype, []):
        if path in members:
            out.append((path, label) + members[path] + (scale,))
    return out


def _kind_values(fid, rkey, specs):
    """{path: number} for one record (its edits laid over)."""
    vals = {}
    try:
        f = S.GD.fields(fid)
    except Exception:
        return vals
    ch = S.ED.records.get('%' + rkey) or {}
    for path, _label, fmt, off, scale in specs:
        if path in ch:
            try:
                vals[path] = round(float(ch[path]) * scale, 2)
                continue
            except (TypeError, ValueError):
                pass
        b = f.get(path.split('.')[0])
        if b is not None and off + struct.calcsize(fmt) <= len(b):
            v = struct.unpack_from(fmt, b, off)[0]
            vals[path] = round(v * scale, 2) if isinstance(v, float) or scale != 1 else v
    return vals


_GAME_FILES = {}


def _from_ok(src):
    """The Object Window's From filter (a tester, 7 Dec 2026: "show all items and only items added by a mod"): '' any,
    'game' = made by the game, its DLC or Creation Club content, 'mods' = made by any other plugin, else a plugin's
    name = made by it. A record's maker is the file its form ID comes from (an override of a game record is the
    game's), and the unsaved new records are the active plugin's."""
    if not src:
        return lambda fid: True
    n = len(S.GD.plugins)
    key = (id(S.GD), n)
    if key not in _GAME_FILES:
        import gamedata
        d = gamedata.find_data_dir()
        game = {x.lower() for x in (gamedata.official_plugins(d) if d else gamedata.OFFICIAL)} | {x.lower() for x in gamedata.OFFICIAL}
        _GAME_FILES.clear()
        _GAME_FILES[key] = [S.GD.names[i] in game for i in range(n)]
    game = _GAME_FILES[key]
    if src == 'game':
        return lambda fid: game[fid >> 24]
    if src == 'mods':
        return lambda fid: not game[fid >> 24]
    want = src.lower()
    return lambda fid: S.GD.names[fid >> 24] == want


def _new_from_ok(src):
    """Whether the unsaved new records pass the From filter: they'll be the active plugin's."""
    if not src or src == 'mods':
        return True
    if src == 'game':
        return False
    return bool(S.ACTIVE or S.NEW_NAME) and src.lower() == (S.ACTIVE or S.NEW_NAME).lower()


def records(rtype, q='', limit=3000, src=''):
    ok = _matcher(q)
    made = _from_ok(src)
    out = []
    for fid in S._types()[0].get(rtype, ()):
        i, rec = S.GD.forms[fid]
        if rec.tag != rtype or not made(fid):
            continue
        edid = S.GD.edid(fid)
        ch = S.ED.records.get('%' + S.GD.key(fid))
        if ch and ch.get('EDID'):
            edid = ch['EDID']                       # (renamed in these edits)
        name = S.GD.name(fid) if rtype not in ('GMST', 'KYWD', 'GLOB') else ''
        if not ok(edid, name):
            continue
        out.append({'key': S.GD.key(fid), 'edid': edid, 'name': name, 'plugin': S.fname(i), '_f': fid})
    out.sort(key=lambda r: r['edid'].lower())
    mine = [{'key': k[1:], 'edid': e['EDID'], 'name': S._rec_name(S._rfid(k[1:])), 'plugin': 'new'}
            for k, e in S.ED.records.items() if '_from' in e and e['_type'] == rtype and _new_from_ok(src)]
    mine = [r for r in mine if ok(r['edid'], r['name'] or '')]
    out = sorted(mine, key=lambda r: r['edid'].lower()) + out
    # (the CK's Count, how many are placed, and Users, how many records name it: from the shelf's and Use info's
    # indexes, made once a load in the background; 'counts' says whether they're in yet, so the page asks again)
    import shelfserve
    ix = shelfserve.index()
    import usage
    if usage.status(S.GD)['state'] == 'none':
        usage.start(S.GD)
    ux = usage.current(S.GD) if usage.status(S.GD)['state'] == 'ready' else None
    shown = out[:limit]
    specs = _kind_specs(rtype)
    for r in shown:
        f = r.pop('_f', None)
        if f is None:
            continue
        if specs:
            r['x'] = _kind_values(f, r['key'], specs)
        if ix:
            r['count'] = ix['uses'].get(f, 0)
        if ux:
            r['users'] = sum(1 for u in ux.of(f) if u not in S.GD.ref_cell)
    for r in out[limit:]:
        r.pop('_f', None)
    return {'total': len(out), 'records': shown, 'counts': bool(ix), 'users': bool(ux),
            'columns': [[p, lab] for p, lab, _f, _o, _s in specs]}


def find_records(q, types=None, limit=60, src=''):
    """Records by words in their editor ID or name, of these types (all but placed things when none): the search
    box of a record field (records.js pickRecord). New records of the edits first, then those starting with the words.
    With * a wildcard over the editor ID, as the Object Window's filter (a lone * = every record; a tester, 7 Dec 2026,
    got "No editor ID matches" for it with no kind chosen)."""
    q = (q or '').strip().lower()
    made = _from_ok(src)
    out = []
    if types:
        for t in types:
            out += [dict(r, type=t) for r in S.records(t, q, limit=limit * 3, src=src)['records']]
    else:
        rx = re.compile('.*'.join(re.escape(part) for part in q.split('*'))) if '*' in q else None
        for k, e in S.ED.records.items():
            if '_from' in e and _new_from_ok(src) and (not q or (rx.search((e.get('EDID') or '').lower()) if rx else q in (e.get('EDID') or '').lower())):
                out.append({'key': k[1:], 'edid': e.get('EDID'), 'name': S._rec_name(S._rfid(k[1:])), 'type': e['_type'], 'plugin': 'new'})
        # (by editor ID only here, best first; names are read for the ones kept)
        qq = q.replace(' ', '')             # (typed as words: "iron sword" finds IronSword)
        also = [w.replace(' ', '') for w in search_words(q)[1:]] if not rx else []    # (the game's own words for an everyday one)
        if rx:
            hits = sorted((h for h in S._types()[1] if rx.search(h[0]) and made(h[1])), key=lambda h: (len(h[0]), h[0]))
        else:
            hits = sorted((h for h in S._types()[1] if (qq in h[0] or any(w in h[0] for w in also)) and made(h[1])),
                          key=lambda h: (qq not in h[0], h[0] != qq, not h[0].startswith(qq), len(h[0])))
        for e, fid, tag in hits[:limit]:
            out.append({'key': S.GD.key(fid), 'edid': S.GD.edid(fid), 'name': S.GD.name(fid), 'type': tag,
                        'plugin': S.fname(S.GD.forms[fid][0])})
    out.sort(key=lambda r: (r.get('plugin') != 'new', not (r['edid'] or '').lower().startswith(q),
                            not (r['name'] or '').lower().startswith(q), len(r['edid'] or '')))
    return out[:limit]


PERK_POINTS = None


_TAB_BY_FUNCTION = {
    'EPMagic_SpellHasKeyword': 'Spell', 'SpellHasCastingPerk': 'Spell', 'EPMagic_SpellHasSkill': 'Spell',
    'IsWeaponSkillType': 'Weapon', 'GetLockLevel': 'Lock', 'IsPoison': 'Item', 'GetIsReference': 'Target',
    'IsUnlockedDoor': 'Target', 'IsUndead': 'Target', 'GetIsRace': 'Target', 'GetInFaction': 'Target',
    'GetDead': 'Target', 'HasBeenEaten': 'Target', 'GetPlayerTeammate': 'Target', 'IsEssential': 'Target',
    'IsBleedingOut': 'Target', 'GetIsSex': 'Target', 'GetLevel': 'Target', 'GetSleeping': 'Target',
    'IsPowerAttacking': 'Target', 'IsSneaking': 'Target', 'HasMagicEffect': 'Target'}
_TAB_BY_TYPE = {'WEAP': 'Weapon', 'AMMO': 'Weapon', 'ARMO': 'Armor', 'SPEL': 'Spell', 'SCRL': 'Spell', 'ENCH': 'Spell',
                'MGEF': 'Spell', 'ALCH': 'Item', 'INGR': 'Item', 'MISC': 'Item', 'NPC_': 'Target', 'RACE': 'Target',
                'FACT': 'Target', 'ACTI': 'Target', 'CONT': 'Target', 'FLOR': 'Target', 'DOOR': 'Target',
                'FURN': 'Target', 'REFR': 'Target', 'ACHR': 'Target'}
_TAB_BY_KEYWORD = (('weaptype', 'Weapon'), ('weapmaterial', 'Weapon'), ('weap', 'Weapon'), ('armor', 'Armor'),
                   ('clothing', 'Armor'), ('magic', 'Spell'), ('actortype', 'Target'), ('creature', 'Target'),
                   ('vampire', 'Target'), ('vendoritem', 'Item'))


def _tab_kind(i, b):
    """What a condition in a perk effect's tab (other than the first) tests, in a word: Weapon, Armor, Spell, Item,
    Lock, Target; None when it says nothing (the game's files don't name the tabs: this is how they're learned)."""
    fn = struct.unpack_from('<H', b, 8)[0]
    info = condfuncs.functions().get(fn) or {}
    name = info.get('name', '')
    if name in S._TAB_BY_FUNCTION:
        return S._TAB_BY_FUNCTION[name]
    if name not in ('HasKeyword', 'GetIsID'):
        return None
    v = struct.unpack_from('<I', b, 12)[0]
    g = S.GD.to_global(i, v) if v else 0
    if g not in S.GD.forms:
        return None
    tag = S.GD.forms[g][1].tag
    if tag == 'KYWD':
        e = (S.GD.edid(g) or '').lower()
        return next((k for p, k in S._TAB_BY_KEYWORD if e.startswith(p)), None)
    return S._TAB_BY_TYPE.get(tag)


HEAD_PARTS = None


def _head_part_info(fields, i=None):
    """(type, flags, race list) of a head part's fields: PNAM, DATA, RNAM (a form list; made global when i is given)."""
    f = {}
    for t, b in fields:
        f.setdefault(t, b)
    u = lambda t: struct.unpack('<I', f[t][:4])[0] if len(f.get(t, b'')) >= 4 else 0
    lst = u('RNAM')
    return u('PNAM'), (f.get('DATA') or b'\0')[0], (S.GD.to_global(i, lst) if i is not None and lst else lst)


def race_head_parts(race, female, have=()):
    """For a character's Looks: the head parts its race and sex may have, as the Creation Kit lists them (HDPT whose
    valid races (RNAM, a form list) hold the race, made for that sex, not an extra part), by type; the race's own
    (its head data, changes laid over); and the type of each part named in have. {types, defaults, choices, have}.
    Head parts and race lists changed or made in these edits count as they are now."""
    if S.HEAD_PARTS is None or S.HEAD_PARTS[0] is not S.GD:
        parts, lists = {}, {}
        for fid in S._types()[0].get('HDPT', ()):
            i, rec = S.GD.forms[fid]
            parts[fid] = S._head_part_info(tes4.iter_subrecords(S.GD.plugins[i].data(rec)), i)
        S.HEAD_PARTS = (S.GD, parts, lists)
    parts, lists, rid = dict(S.HEAD_PARTS[1]), S.HEAD_PARTS[2], S._rfid(race)
    mine_keys = {}
    for k, e in S.ED.records.items():
        if not k.startswith('%') or not isinstance(e, dict):
            continue
        key = k[1:]
        if key.startswith('+R'):
            typ = e.get('_type')
        else:
            try:
                f = S.GD.from_key(key)
            except (KeyError, ValueError):
                continue
            typ = S.GD.forms[f][1].tag if f in S.GD.forms else None
        if typ in ('HDPT', 'FLST'):
            mine_keys[S._rfid(key)] = (typ, key)
    for fid, (typ, key) in mine_keys.items():
        if typ == 'HDPT':
            fields = S._record_fields(key)
            if fields is not None:
                parts[fid] = S._head_part_info(fields)

    def races(lst):
        if lst in mine_keys:
            fields = S._record_fields(mine_keys[lst][1]) or []
            return {struct.unpack('<I', b)[0] for t, b in fields if t == 'LNAM' and len(b) == 4}
        if lst not in lists:
            got = set()
            if lst in S.GD.forms and S.GD.forms[lst][1].tag == 'FLST':
                j, rec = S.GD.forms[lst]
                got = {S.GD.to_global(j, struct.unpack('<I', b)[0]) for t, b in tes4.iter_subrecords(S.GD.plugins[j].data(rec))
                       if t == 'LNAM' and len(b) == 4}
            lists[lst] = got
        return lists[lst]
    sex = 4 if female else 2
    choices = {}
    for fid, (kind, flags, lst) in parts.items():
        # (0x08: an extra part, which comes with another; 0x10 is a solid tint, as the orc horns and war paint have)
        if flags & sex and not flags & 0x08 and rid in races(lst):
            key = S._rkey(fid)
            edid = (S.ED.records.get('%' + key) or {}).get('EDID') if key.startswith('+R') else S.GD.edid(fid)
            choices.setdefault(kind, []).append({'key': key, 'edid': edid or '', 'name': S._rec_name(fid)})
    for rows in choices.values():
        rows.sort(key=lambda x: x['edid'].lower())
    head = next((x['value'] for x in S.record_plain(race) if x['path'] == 'NAM0'), None) or {}
    mine = head.get('female' if female else 'male') or {}
    kind_of = lambda k: parts.get(S._rfid(k), (None,))[0] if k else None     # (parts: as they are now)

    def colour(link):
        # (a colour form's colour as '#rrggbb': the tint presets' and hair colours' swatches)
        k = link[0] if isinstance(link, list) else link
        try:
            fid = S._rfid(k) if k else None
        except (KeyError, ValueError):
            fid = None
        if fid not in S.GD.forms or S.GD.forms[fid][1].tag != 'CLFM':
            return ''
        cn = dict(S._global_fields(fid)).get('CNAM') or b''
        return '#%02x%02x%02x' % tuple(cn[:3]) if len(cn) >= 3 else ''
    tints = [{'index': t['index'], 'kind': schema.TINT_KINDS.get(t.get('kind'), 'Layer') if t.get('kind') is not None else 'Layer',
              'mask': t.get('mask') or '', 'color': colour(t.get('color')),
              'presets': [{'index': pr.get('index'), 'color': colour(pr.get('color')),
                           'name': (pr.get('color') or ['', ''])[1] if isinstance(pr.get('color'), list) else ''}
                          for pr in t.get('presets', [])]}
             for t in mine.get('tints', [])]
    return {'types': {0: 'Other', 1: 'Face', 2: 'Eyes', 3: 'Hair', 4: 'Facial hair', 5: 'Scar', 6: 'Eyebrows'},
            'defaults': [dict(key=p['part'][0], name=p['part'][1], type=kind_of(p['part'][0])) for p in mine.get('parts', []) if p.get('part')],
            'choices': choices, 'have': {k: kind_of(k) for k in have if k}, 'tints': tints}


IDLES = None        # (GameData, [(fid, edid, file, event, parent, {characters its conditions name with GetIsID})])
GET_IS_ID = 72


def _idles():
    if S.IDLES is None or S.IDLES[0] is not S.GD:
        rows = []
        for fid in S._types()[0].get('IDLE', ()):
            f = S._global_fields(fid)
            d = {}
            for t, b in f:
                d.setdefault(t, b)
            who = {struct.unpack_from('<I', b, 12)[0] for t, b in f
                   if t == 'CTDA' and len(b) >= 16 and struct.unpack_from('<H', b, 8)[0] == S.GET_IS_ID}
            an = d.get('ANAM') or b''
            rows.append((fid, S.GD.edid(fid), tes4.zstr(d.get('DNAM') or b''), tes4.zstr(d.get('ENAM') or b''),
                         struct.unpack_from('<I', an)[0] if len(an) >= 4 else 0, who))
        S.IDLES = (S.GD, rows)
    return S.IDLES[1]


def _race_anims(race):
    """{'skeleton': {sex: path}, 'behaviour': {sex: path}, 'attacks_from': race fid or 0} of a race: the skeleton
    is the ANAM after its first MNAM / FNAM, the behaviour graph the MODL after NAM3's MNAM / FNAM."""
    out = {'skeleton': {}, 'behaviour': {}, 'attacks_from': 0, 'attacks': 0}
    if race not in S.GD.forms or S.GD.forms[race][1].tag != 'RACE':
        return out
    section, sex = 'skeleton', None
    for t, b in S._global_fields(race):
        if t in ('MNAM', 'FNAM'):
            sex = 'male' if t == 'MNAM' else 'female'
        elif t in ('NAM1', 'NAM0', 'NAM4', 'NAM5', 'NAM7', 'NAM8'):
            section = 'other'
        elif t == 'NAM3':
            section = 'behaviour'
        elif t == 'ANAM' and section == 'skeleton' and sex:
            out['skeleton'][sex] = tes4.zstr(b)
        elif t == 'MODL' and section == 'behaviour' and sex:
            out['behaviour'][sex] = tes4.zstr(b)
        elif t == 'ATKR' and len(b) >= 4:
            out['attacks_from'] = struct.unpack('<I', b[:4])[0]
        elif t == 'ATKE':
            out['attacks'] += 1
    return out


def animations(key):
    """What a character (or a race) moves with, for the sheet's Animations tab: its race's skeleton and behaviour
    graph for its sex (and whether the files are there), the race whose attacks it uses, its AI packages' idles,
    the idles whose conditions name it, and the idle tree of its behaviour graph (IDLE whose file is in the graph's
    folder; the roots as the Creation Kit's Animations window lists them)."""
    fid = S.GD.from_key(S._new_rec(key)['_from']) if key.startswith('+R') else S._rfid(key)
    tag = S.GD.forms[fid][1].tag
    plain = {p['path']: p for p in S.record_plain(key)}
    val = lambda p, d=None: plain[p]['value'] if p in plain else d
    link = lambda v: {'key': S._rkey(v), 'name': S._rec_name(v), 'edid': S.GD.edid(v) if v in S.GD.forms else ''}
    if tag == 'NPC_':
        race = S._rfid(val('RNAM')) if val('RNAM') else 0
        sexes = ['female' if val('ACBS.flags', 0) & 1 else 'male']
    elif tag == 'RACE':
        race, sexes = fid, ['male', 'female']
    else:
        raise ValueError('Only characters and races have animations here.')
    ra = S._race_anims(race)
    files = lambda d: [{'sex': s, 'path': d.get(s, ''), 'found': bool(d.get(s)) and bool(S.GD.find_file('meshes\\' + d[s].lstrip('\\/')))}
                       for s in sexes if d.get(s)]
    out = {'type': tag, 'race': link(race) if race else None, 'skeleton': files(ra['skeleton']),
           'behaviour': files(ra['behaviour']), 'attacks': ra['attacks'],
           'attacks_from': link(ra['attacks_from']) if ra['attacks_from'] else None, 'packages': [], 'own': []}
    idles = S._idles()
    by_fid = {r[0]: r for r in idles}
    idle = lambda r: {'key': S.GD.key(r[0]), 'edid': r[1], 'event': r[3], 'file': r[2]}
    if tag == 'NPC_':
        own_atk = sum(1 for t, _b in (S._global_fields(fid) if not key.startswith('+R') else []) if t == 'ATKE')
        out['own_attacks'] = own_atk
        for k, _nm in val('PKID', []):
            try:
                pf = S._rfid(k)
            except (KeyError, ValueError):
                continue
            row = {'key': k, 'name': S._rec_name(pf), 'idles': []}
            if pf in S.GD.forms and S.GD.forms[pf][1].tag == 'PACK':
                for t, b in S._global_fields(pf):
                    if t == 'PKCU':
                        break
                    if t == 'IDLA':
                        row['idles'] += [idle(by_fid[v]) for v in struct.unpack('<%dI' % (len(b) // 4), b[:len(b) // 4 * 4]) if v in by_fid]
            out['packages'].append(row)
        out['own'] = [idle(r) for r in idles if fid in r[5]]
    graphs = {p.lower().rsplit('\\', 1)[0] for p in ra['behaviour'].values() if p}
    folder = lambda p: '\\'.join(p.lower().split('\\')[:2])
    want = {folder(g) for g in graphs}
    tree = [r for r in idles if r[2] and folder(r[2]) in want]
    out['graph'] = {'folder': sorted(want), 'count': len(tree),
                    'roots': sorted((idle(r) for r in tree if not r[4]), key=lambda x: x['edid'].lower())}
    return out


def perk_entry_points():
    """The perk entry points the game's perks use, learned from them (their names aren't in the game's files):
    [{entry, tabs (condition tabs it has), epft (the kind of value it takes, most often), functions, like: [perks]}]."""
    if S.PERK_POINTS is not None and S.PERK_POINTS[0] is S.GD:
        return S.PERK_POINTS[1]
    seen, tree = {}, set()
    for fid in S._types()[0].get('AVIF', ()):       # (the skill trees: the player's own perks name it best)
        i, rec = S.GD.forms[fid]
        for t, b in tes4.iter_subrecords(S.GD.plugins[i].data(rec)):
            if t == 'PNAM' and len(b) == 4:
                tree.add(S.GD.to_global(i, struct.unpack('<I', b)[0]))
    for fid in S._types()[0].get('PERK', ()):
        i, rec = S.GD.forms[fid]
        sec, playable = None, False
        for t, b in tes4.iter_subrecords(S.GD.plugins[i].data(rec)):
            if t == 'DATA' and len(b) == 5:
                playable = b[3] == 1 and b[4] == 0
            if t == 'PRKE':
                sec = {'type': b[0] if b else -1}
            elif sec is not None and t == 'DATA' and sec['type'] == 2 and len(b) == 3:
                sec.update(entry=b[0], function=b[1], tabs=b[2])
            elif sec is not None and t == 'EPFT' and b:
                sec['epft'] = b[0]
            elif sec is not None and t == 'PRKC' and b:
                sec['tab'] = b[0]
            elif sec is not None and t == 'CTDA' and len(b) >= 16 and 'tab' in sec:
                sec.setdefault('tested', []).append((sec['tab'], S._tab_kind(i, b)))
            elif t == 'PRKF' and sec and 'entry' in sec:
                e = seen.setdefault(sec['entry'], {'entry': sec['entry'], 'tabs': {}, 'epft': {}, 'functions': set(), 'like': [],
                                                   'tested': {}})
                for tab, kind in sec.get('tested', ()):
                    if kind:
                        votes = e['tested'].setdefault(tab, {})
                        votes[kind] = votes.get(kind, 0) + 1
                e['tabs'][sec['tabs']] = e['tabs'].get(sec['tabs'], 0) + 1
                e['epft'][sec.get('epft', 0)] = e['epft'].get(sec.get('epft', 0), 0) + 1
                e['functions'].add(sec['function'])
                name = S.GD.name(fid) or S.GD.edid(fid)
                # (the player's own perks name it best: Armsman, Haggling; a later rank shares the first's name)
                e['like'] = [(p or (x == name and fid in tree), x) for p, x in e['like']]
                if name not in [x for _p, x in e['like']]:
                    e['like'].append((fid in tree, name))
                sec = None
    def names(e):
        # (the first tab is always the perk's owner; the others by what the game's conditions in them test)
        n = max(max(e['tabs']), max(e['tested'], default=-1) + 1)
        return ['Perk owner' if t == 0 else max(e['tested'][t], key=e['tested'][t].get) if e['tested'].get(t)
                else 'Tab %d' % (t + 1) for t in range(n)]
    out = [{'entry': e['entry'], 'tabs': max(e['tabs'], key=e['tabs'].get), 'epft': max(e['epft'], key=e['epft'].get),
            'functions': sorted(e['functions']), 'tab_names': names(e),
            # (named after the skill trees' perks first, then names in words without numbers)
            'like': [n for _p, n in sorted(e['like'], key=lambda x: (not x[0], (' ' not in x[1]) + any(c.isdigit() for c in x[1])))][:4]}
           for e in sorted(seen.values(), key=lambda e: e['entry'])]
    S.PERK_POINTS = (S.GD, out)
    return out


# ---------- game settings, relationships, skill trees (schema GMST, RELA, AVIF) ----------
_official = {}      # {id(GD): the game's own plugins, lower case}


def _official_set():
    if id(S.GD) not in S._official:
        S._official.clear()
        S._official[id(S.GD)] = {n.lower() for n in gamedata.official_plugins(S.GD.data_dir)}
    return S._official[id(S.GD)]


def _gmst_value(i, rec, fid):
    fields = list(tes4.iter_subrecords(S.GD.plugins[i].data(rec)))
    kind = schema.gmst_kind(fields)
    b = next((b for t, b in fields if t == 'DATA'), b'')
    if kind == 'text':
        return kind, S.GD.text(i, 'GMST', 'DATA', b, fid)
    if len(b) != 4:
        return kind, None
    return kind, struct.unpack('<f' if kind == 'float' else '<I' if kind == 'bool' else '<i', b)[0]


def _same_value(kind, a, b):
    if kind == 'float' and a is not None and b is not None:     # (as the file holds it: 32-bit)
        return struct.pack('<f', float(a)) == struct.pack('<f', float(b))
    return a == b


def game_settings():
    """Every game setting of the load order (the CK's Gameplay > Settings): [{key, edid, kind (text, float, int,
    bool: the editor ID's first letter), value (unsaved changes laid in), game (the game's own files' value), plugin
    (the file it comes from), edited (changed since Save), changed (differs from the game's)}]."""
    off = S._official_set()
    out = []
    for fid in S._types()[0].get('GMST', ()):
        i, rec = S.GD.forms[fid]
        if rec.tag != 'GMST' or rec.flags & tes4.DELETED:
            continue
        key = S.GD.key(fid)
        kind, value = S._gmst_value(i, rec, fid)
        ch = S.ED.records.get('%' + key)
        if ch and 'DATA' in ch:
            value = ch['DATA']
        game = next(((j, r) for j, r in reversed(S.GD.versions.get(fid) or [(i, rec)]) if S.GD.names[j] in off), None)
        default = S._gmst_value(game[0], game[1], fid)[1] if game else None
        out.append({'key': key, 'edid': S.GD.edid(fid), 'kind': kind, 'value': value, 'game': default,
                    'plugin': S.fname(i), 'edited': bool(ch),
                    'changed': game is None or not S._same_value(kind, value, default)})
    out.sort(key=lambda r: r['edid'].lower())
    return {'settings': out}


def _npc_key(key):
    """A character record's key ('+R…' for a new one), or ValueError."""
    if key.startswith('+R'):
        if S._new_rec(key)['_type'] != 'NPC_':
            raise ValueError('Relationships are between characters.')
        return key
    fid = S.GD.from_key(key)
    if fid not in S.GD.forms or S.GD.forms[fid][1].tag != 'NPC_':
        raise ValueError('Relationships are between characters.')
    return key


def _rela_all():
    """Every relationship as it stands with these edits: [{key, edid, parent, child, rank, flags, assoc, new}],
    forms as keys; ones taken away left out."""
    rows = []
    for fid in S._types()[0].get('RELA', ()):
        i, rec = S.GD.forms[fid]
        key = S.GD.key(fid)
        ch = S.ED.records.get('%' + key)
        if rec.tag != 'RELA' or rec.flags & tes4.DELETED or (ch and ch.get('_deleted')):
            continue
        if ch:
            d = {p['path'].split('.')[1]: p['value'] for p in S.record_plain(fid) if p['path'].startswith('DATA.')}
        else:
            b = S.GD.plugins[i].fields(rec).get('DATA', b'')
            if len(b) != 16:
                continue
            par, chd, rank, _u, fl, ast = struct.unpack('<IIHBBI', b)
            k = lambda v: S._rkey(S.GD.to_global(i, v)) if v else ''
            d = {'parent': k(par), 'child': k(chd), 'rank': rank, 'flags': fl, 'assoc': k(ast)}
        rows.append(dict(d, key=key, edid=S.GD.edid(fid), new=False))
    for k, e in S.ED.records.items():
        if e.get('_type') == 'RELA' and '_from' in e:
            d = {p['path'].split('.')[1]: p['value'] for p in S.record_plain(k[1:]) if p['path'].startswith('DATA.')}
            rows.append(dict(d, key=k[1:], edid=e.get('EDID', ''), new=True))
    return rows


def relationships(npc):
    """Everyone a character is related to, from either side: [{key, edid, new, is ('parent' | 'child': which side
    this character is), other: [key, name], rank, rank_name, assoc: [key, name], secret}]."""
    npc = S._npc_key(npc)
    named = lambda k: [k, S._rec_name(S._rfid(k)) if k else '']
    out = []
    for r in S._rela_all():
        if npc not in (r.get('parent'), r.get('child')):
            continue
        side = 'parent' if r.get('parent') == npc else 'child'
        other = r.get('child') if side == 'parent' else r.get('parent')
        out.append({'key': r['key'], 'edid': r['edid'], 'new': r['new'], 'is': side, 'other': named(other or ''),
                    'rank': r.get('rank', 0), 'rank_name': schema.RELA_RANKS.get(r.get('rank'), str(r.get('rank'))),
                    'assoc': named(r.get('assoc') or ''), 'secret': bool((r.get('flags') or 0) & 0x80)})
    out.sort(key=lambda r: (r['rank'], r['other'][1].lower()))
    return {'relationships': out, 'ranks': [[k, v] for k, v in schema.RELA_RANKS.items()]}


def _edid_of(key):
    return (S._new_rec(key).get('EDID') or '') if key.startswith('+R') else S.GD.edid(S.GD.from_key(key))


def relationship_add(body):
    """A new relationship ({npc, other, is: 'parent' (default) | 'child', rank, assoc, secret}): a new RELA record,
    made as the CK makes one (a game relationship's fields replaced), one Undo."""
    npc, other = S._npc_key(body['npc']), S._npc_key(body['other'])
    if npc == other:
        raise ValueError('Someone can\'t be related to themselves.')
    parent, child = (other, npc) if body.get('is') == 'child' else (npc, other)
    rank = int(body.get('rank', 3))
    if rank not in schema.RELA_RANKS:
        raise ValueError('No such rank.')
    assoc = body.get('assoc') or ''
    if assoc:
        f = S._rfid(assoc)
        if f not in S.GD.forms or S.GD.forms[f][1].tag != 'ASTP':
            raise ValueError('An association is an Association Type record.')
    tpl = S._template('RELA', lambda f, i, rec: set(S.GD.plugins[i].fields(rec)) == {'EDID', 'DATA'})
    stem = lambda k: re.sub(r'\W', '', S._edid_of(k))[:24] or 'Someone'
    base = stem(parent) + stem(child)
    edid, n = base, 1
    while S._edid_taken(edid):
        n += 1
        edid = '%s%d' % (base, n)
    key = S.ED.new_record_key()
    e = {'_from': tpl, '_type': 'RELA', 'EDID': edid, '_only': ['EDID', 'DATA'], 'DATA.parent': parent,
         'DATA.child': child, 'DATA.rank': rank, 'DATA.flags': 0x80 if body.get('secret') else 0, 'DATA.assoc': assoc}
    S.ED.apply('Relationship: %s and %s' % (S._rec_name(S._rfid(parent)), S._rec_name(S._rfid(child))), {'%' + key: e})
    return {'edits': S.ED.summary(), 'key': key}


# ---------- conflicts: every version of a record side by side (xEdit's view, where you work) ----------
def _plain_text(f):
    """A plain field's value as short text, for comparing versions."""
    k, v = f['kind'], f['value']
    if k == 'fid':
        return f.get('name') or v or ''
    if k == 'enum':
        return next((l for c, l in f.get('choices', []) if c == v), str(v))
    if k == 'flags':
        return ', '.join(l for c, l in f.get('choices', []) if v & c) or '—'
    if k == 'fids':
        return ', '.join(n or k_ for k_, n in v)
    if k == 'float':
        return ('%.4f' % v).rstrip('0').rstrip('.')
    if k in ('list', 'responses'):
        cols = [c for c, _l, _k in f.get('columns', [])] if k == 'list' else ['text']
        return '; '.join(' '.join(str(r[c][1] or r[c][0]) if isinstance(r.get(c), list) else str(r.get(c, '')) for c in cols)
                         for r in v)
    if k == 'conds':
        return '; '.join(c['name'] for c in v)
    if k in ('stages', 'objectives', 'aliases', 'pktree'):
        return '%d' % len(v)
    if k == 'pkdata':                       # (a package's data values, the same however they were read)
        one = lambda x: (x[1] or x[0]) if isinstance(x, list) else str(x)
        return '; '.join(' '.join(one(r[x]) for x in ('value', 'how', 'form', 'num', 'radius', 'count', 'topic', 'subtype')
                                  if x in r) for r in v)
    return str(v)


def _default_objects_merged(src, shown):
    """The Default Objects as the game uses them: every file's DOBJ merged slot by slot in load order (each DLC's and
    Creation Club's override is the whole array zeroed but for its own slots, so the winning record alone is only the
    last file's few: 7 of Skyrim's 300+ with Survival Mode), the unsaved changes (shown: the winner's decode with them)
    on top. Each row says which file set it ('from')."""
    merged = {}
    for i, rec in S.GD.versions.get(src) or [S.GD.forms[src]]:
        b = S.GD.plugins[i].fields(rec).get('DNAM', b'')
        for k in range(0, len(b) - 7, 8):
            code = b[k:k + 4]
            if code == bytes(4):
                continue
            v = struct.unpack_from('<I', b, k + 4)[0]
            merged[code.decode('latin-1')] = (S.GD.to_global(i, v) if v else 0, S.fname(i))
    have = {p.get('code'): p for p in shown if p.get('code')}
    changes = S.ED.records.get('%' + S.GD.key(src), {})
    out = []
    for c, (v, plugin) in merged.items():
        p = have.get(c)
        if p is None or 'DNAM.' + c not in changes:
            key = S.GD.key(v) if v and v in S.GD.forms else ''
            p = {'path': 'DNAM.' + c, 'label': p['label'] if p else schema.defaultobjects.SLOTS.get(c, c), 'kind': 'fid',
                 'value': key, 'name': S._rec_name(v) if key else '', 'code': c}
        out.append(dict(p, **{'from': 'yours' if 'DNAM.' + c in changes else plugin}))
    out += [dict(p, **{'from': 'yours'}) for c, p in have.items() if c not in merged]
    return out


def record_versions(key):
    """Every file's version of a record, field by field: {'plugins': [...], 'rows': [{label, values, differs}]}, the
    last plugin the winner; the unsaved changes as one more column when there are any."""
    fid = S.GD.from_key(key)
    vers = S.GD.versions.get(fid) or [S.GD.forms[fid]]
    cols, names = [], []
    for i, rec in vers:
        names.append(S.fname(i))
        data = S.GD.plugins[i].data(rec)
        if schema.editable(rec.tag):
            to = lambda v, i=i: S.GD.to_global(i, v) if v else 0
            try:
                fields = [(t, fidmap.field(rec.tag, t, b, to, None)) for t, b in tes4.iter_subrecords(data)]
                text_of = lambda tag, b, i=i, rec=rec: S.GD.text(i, rec.tag, tag, b, fid)
                key_of = lambda v: S.GD.key(v) if v in S.GD.forms or (v >> 24) < len(S.GD.plugins) else ''
                col = {_l: S._plain_text(f) for f in schema.decode(rec.tag, fields, S._rec_name, key_of, text_of)
                       for _l in [f['label']]}
            except (fidmap.Unknown, ValueError, KeyError, struct.error):
                col = {}
        else:
            col = {}
        # (and every field raw, with the record's flags: a difference anywhere shows, plain or not)
        col['Record flags'] = '%08X' % (rec.flags & ~tes4.COMPRESSED)
        seen = {}
        for t, b in tes4.iter_subrecords(data):
            seen[t] = seen.get(t, 0) + 1
            col['· ' + (t if seen[t] == 1 else '%s %d' % (t, seen[t]))] = S._show(t, b, rec.tag, i)
        cols.append(col)
    if '%' + key in S.ED.records:
        names.append('your changes')
        cols.append({f['label']: S._plain_text(f) for f in S.record_plain(fid)})
    order = []
    for c in cols:
        for k in c:
            if k not in order:
                order.append(k)
    rows = []
    for k in order:
        vals = [c.get(k, '') for c in cols]
        rows.append({'label': k, 'values': vals, 'differs': len(set(vals)) > 1})
    return {'plugins': names, 'rows': rows}


def conditions():
    """What the page needs to show and edit conditions: the functions (the game's own table), which parameter kinds
    are forms, the comparisons and what a condition can run on."""
    fs = condfuncs.functions()
    return {'functions': sorted(({'i': i, 'name': f['name'], 'params': f['params'], 'pnames': f.get('pnames', []),
                                  'help': f.get('help', '')} for i, f in fs.items()),
                                key=lambda f: f['name'].lower()),
            'form': sorted(condfuncs.FORM), 'ops': schema.OPS, 'run': schema.RUN_ON}


def _show(tag, b, rtype, i):
    """A subrecord as text for the record view: text, a number, a form, or bytes."""
    if tag in ('FULL', 'DESC', 'NAM1', 'RNAM', 'ITXT', 'CNAM') and S.GD.plugins[i].localized and len(b) == 4:
        return S.GD.text(i, rtype, tag, b)
    if b and b[-1:] == b'\0' and all(32 <= c < 127 or c in (9, 10, 13) for c in b[:-1]):
        return b[:-1].decode('cp1252')
    if len(b) == 4 and tag not in ('DATA',):
        v = struct.unpack('<I', b)[0]
        fid = S.GD.to_global(i, v)
        if fid in S.GD.forms and v >= 0x800:
            return '%s [%s %s]' % (S.GD.edid(fid), S.GD.forms[fid][1].tag, S.GD.key(fid))
    return b[:64].hex(' ') + (' …' if len(b) > 64 else '')


def record(key):
    if key.startswith('+R'):
        e = S._new_rec(key)
        return {'key': key, 'type': e['_type'], 'edid': e['EDID'], 'name': e.get('FULL') or S.GD.name(S.GD.from_key(e['_from'])),
                'plugin': 'new, not saved yet', 'model': '', 'placed': False, 'flags': 0,
                'placeable': e['_type'] in gamedata.MODEL_TYPES or e['_type'] in S.ACTORS,
                'fields': [], 'plain': S.record_plain(key), 'changed': True, 'new': True, 'from': e['_from']}
    fid = S.GD.from_key(key)
    i, rec = S.GD.forms[fid]
    f = []
    for tag, b in tes4.iter_subrecords(S.GD.plugins[i].data(rec)):
        f.append({'tag': tag, 'size': len(b), 'value': S._show(tag, b, rec.tag, i)})
    model = S.GD.describe(fid)[3]
    placeable = rec.tag in gamedata.MODEL_TYPES or rec.tag in S.ACTORS
    out = {'key': key, 'type': rec.tag, 'edid': S.GD.edid(fid), 'name': S.GD.name(fid), 'plugin': S.fname(i),
           'versions': [S.fname(j) for j, _r in S.GD.versions.get(fid, [])],
           'model': S.GD.model_path(rec.tag, model) if model else '', 'placeable': placeable,
           'placed': fid in S.GD.ref_cell,
           'flags': rec.flags, 'fields': f}
    if schema.editable(rec.tag):
        out['plain'] = S.record_plain(fid)
        out['changed'] = '%' + key in S.ED.records
        out['deleted'] = bool((S.ED.records.get('%' + key) or {}).get('_deleted'))
        if out['changed']:
            name = S.ED.records['%' + key].get('FULL')
            if name is not None:
                out['name'] = name
    return out


def _global_fields(fid):
    """A record's fields with every form ID made global (the load order's numbering)."""
    i, rec = S.GD.forms[fid]
    fn = lambda v: S.GD.to_global(i, v) if v else 0
    return [(t, fidmap.field(rec.tag, t, b, fn, None)) for t, b in tes4.iter_subrecords(S.GD.plugins[i].data(rec))]


# New records (copies made in these edits, '+R000801') have a stand-in form ID until Save gives them their own: the
# top byte NEW_TOP, which no plugin of a load order reaches.
NEW_TOP = 0xFE


def _rfid(key):
    """A record key as a form ID: the load order's, or a new record's stand-in."""
    return (S.NEW_TOP << 24) | int(key[2:], 16) if key.startswith('+R') else S.GD.from_key(key)


def _rkey(v):
    return '+R%06X' % (v & 0xFFFFFF) if v >> 24 == S.NEW_TOP else S.GD.key(v)


def _new_rec(key):
    e = S.ED.records.get('%' + key)
    if e is None or '_from' not in e:
        raise ValueError('That new record is gone (undone or deleted).')
    return e


def _rec_name(v):
    if v >> 24 == S.NEW_TOP:
        e = S.ED.records.get('%' + S._rkey(v))
        return (e.get('FULL') or S.GD.name(S.GD.from_key(e['_from'])) or e.get('EDID')) if e else '?'
    if v not in S.GD.forms:
        return 'Player' if v == 0x14 else '?'          # (PlayerRef: made by the engine, in no plugin)
    if S.GD.forms[v][1].tag in ('REFR', 'ACHR'):         # (a reference, as conditions run on: its own ID, else its base)
        return S.GD.edid(v) or ('%s (placed)' % S._rec_name(S._base_of(S.GD.key(v))))
    name = (S.ED.records.get('%' + S.GD.key(v)) or {}).get('FULL')
    return name or S.GD.name(v) or S.GD.edid(v)


def record_plain(fid):
    """A record's plain fields (schema.py) as the load order has it, the unsaved changes laid over. fid: a form ID
    or a record key (a new record's '+R…' too, whose fields are its source's with its changes)."""
    key = fid if isinstance(fid, str) else S.GD.key(fid)
    changes = S.ED.records.get('%' + key, {})
    src = S.GD.from_key(changes['_from']) if key.startswith('+R') else S._rfid(key)
    if src not in S.GD.forms:
        # (a record another one names but the load order hasn't: a sentence, not a KeyError (a tester, 6 Dec 2026,
        # a topic's branch in a plugin that wasn't loaded))
        raise ValueError('%s isn\'t in the loaded plugins: a plugin that has it isn\'t loaded (File › Data), or it '
                         'was deleted.' % (changes.get('_from') if key.startswith('+R') else key))
    i, rec = S.GD.forms[src]
    fields = S._global_fields(src)
    if changes:
        fields = schema.apply(rec.tag, fields, changes, lambda k: S._rfid(k) if k else 0,
                              lambda t: t.encode('utf-8') + b'\0')

    def text_of(tag, b):
        if tag in changes or not S.GD.plugins[i].localized:
            return tes4.zstr(b)
        return S.GD.text(i, rec.tag, tag, b, src)
    key_of = lambda v: S._rkey(v) if v >> 24 == S.NEW_TOP or v in S.GD.forms or (v >> 24) < len(S.GD.plugins) else ''
    out = schema.decode(rec.tag, fields, S._rec_name, key_of, text_of)
    if rec.tag == 'DOBJ' and not key.startswith('+R'):
        out = S._default_objects_merged(src, out)
    if rec.tag == 'QUST':                   # (each log entry says which fragment runs with it)
        shape = S._vmad_of(fields, 'QUST') or {}
        runs = {(f['stage'], f['log']): f['function'] for f in (shape.get('quest') or {}).get('fragments', [])}
        for p in out:
            if p['kind'] == 'stages':
                for st in p['value']:
                    for k, lg in enumerate(st['logs']):
                        lg['fragment'] = runs.get((st['index'], k), '')
    if rec.tag == 'PACK':
        # (an edit is laid over the record as the game has it, so a branch or value keeps the place it had THERE
        # (_n, or _copy for a copy): read back from the edited record, row k is the change's row k)
        for p in out:
            was = changes.get(p['path'])
            if p['kind'] in ('pktree', 'pkdata') and isinstance(was, list) and len(was) == len(p['value']):
                for row, w in zip(p['value'], was):
                    row.pop('_n', None)
                    row.update({k: w[k] for k in ('_n', '_copy') if k in w and w[k] is not None})
        S._pack_words(out, key_of)
    if rec.tag == 'SCEN':
        S._scene_plain(out, changes.get('HNAM'), fields)
    if rec.tag == 'DOBJ':
        S._dobj_layered(out, src, key_of)
    if rec.tag == 'BOOK':                           # (teaches a skill or a spell: the same bytes, by its flags)
        fl = next((p['value'] for p in out if p['path'] == 'DATA.flags'), 0) or 0
        drop = 'DATA.skill' if fl & 4 else 'DATA.spell'
        out = [p for p in out if p['path'] != drop]
    # (the record header's flags its kind has, as the CK's windows show them: schema.BASE_FLAGS)
    if schema.BASE_FLAGS.get(rec.tag):
        hf = S.GD.forms[src][1].flags if src in S.GD.forms else 0
        if changes.get('_rflags') is not None:
            hf = schema.base_flags(rec.tag, hf, changes)
        out.insert(0, {'path': '_rflags', 'label': 'Flags', 'kind': 'rflags', 'value': hf,
                       'list': [[b, n, t] for b, n, t in schema.BASE_FLAGS[rec.tag]]})
    # (every record's editor ID, as the CK's windows have it at the top: a game record renamed is an override of it)
    if key.startswith('+R') or rec.tag not in EDID_KEEPS:     # (game settings are found by editor ID: not offered)
        out.insert(0, {'path': 'EDID', 'label': 'Editor ID', 'kind': 'text',
                       'value': changes.get('EDID', '') if key.startswith('+R') else changes.get('EDID') or S.GD.edid(src)})
    return out


def _dobj_layered(out, fid, key_of):
    """Default objects: an override holds only the slots it sets (Update.esm's 13 of its 366 pairs, the rest empty) and
    the game lays the versions over each other, so a slot only an earlier file sets is shown too, its value from the
    latest file that sets it (set_in names it); changing it adds it to this record."""
    have = {x.get('code') for x in out}
    for i, rec in reversed((S.GD.versions.get(fid) or [])[:-1]):
        to = lambda v, i=i: S.GD.to_global(i, v) if v else 0
        fields = [(t, fidmap.field('DOBJ', t, b, to, None)) for t, b in tes4.iter_subrecords(S.GD.plugins[i].data(rec))]
        for x in schema.decode('DOBJ', fields, S._rec_name, key_of, lambda t, b: ''):
            if x['code'] not in have:
                have.add(x['code'])
                out.append(dict(x, set_in=S.fname(i)))


def _scene_plain(out, was, fields):
    """A scene in the Record panel: rows keep the place they had in the record as the game has it (_n, as an edit is
    laid over that), actors are named by their quest's aliases, a line says what it says."""
    p = next((x for x in out if x['kind'] == 'scene'), None)
    if p is None:
        return
    sc = p['value']

    def same(rows, olds):
        if isinstance(olds, list) and len(olds) == len(rows):
            for row, w in zip(rows, olds):
                row.pop('_n', None)
                if isinstance(w, dict) and w.get('_n') is not None:
                    row['_n'] = w['_n']
    if isinstance(was, dict):
        for k in ('phases', 'actors', 'actions', 'conds'):
            same(sc[k], was.get(k))
        for ph, w in zip(sc['phases'], was.get('phases') or []):
            for k in ('start', 'done'):
                same(ph[k], w.get(k) if isinstance(w, dict) else None)
    # (where each phase stands now (_at, sent back: its fragments follow it, _scene_follow) and which fragments run)
    shape = S._vmad_of(fields, 'SCEN') or {}
    fr = shape.get('scene') or {}
    p['frags'] = {'begin': bool(fr.get('begin')), 'end': bool(fr.get('end')), 'phases': [[] for _ in sc['phases']]}
    for k, ph in enumerate(sc['phases']):
        ph['_at'] = k
    for f in fr.get('phases', []):
        if f['phase'] < len(sc['phases']) and f['flags'] in (1, 2):
            p['frags']['phases'][f['phase']].append('start' if f['flags'] == 1 else 'end')
    quest = 0
    for t, b in schema._scene_parts(fields)['tail']:
        if t == 'PNAM' and len(b) == 4:
            quest = struct.unpack('<I', b)[0]
    p['quest'] = [S.GD.key(quest), S._rec_name(quest)] if quest in S.GD.forms else ''
    p['aliases'] = []
    if quest in S.GD.forms and S.GD.forms[quest][1].tag == 'QUST':
        p['aliases'] = [[a['id'], a['name']] for a in
                        next((x['value'] for x in S.record_plain(quest) if x['kind'] == 'aliases'), [])]
    for a in sc['actions']:
        if a['type'] == 0 and a.get('topic'):
            try:
                topic = S._rfid(a['topic'][0])
            except (KeyError, ValueError):
                continue
            for info in list(S.GD.topic_infos.get(topic, {}))[:1]:
                rows = next((x['value'] for x in S.record_plain(S.GD.key(info)) if x['kind'] == 'responses'), [])
                a['says'] = next((r['text'] for r in rows if r.get('text')), '')


# ---------- AI packages: the procedure tree and its data in words ----------
def _record_fields(key):
    """A record's fields (form IDs global) with the unsaved changes laid over; None if it isn't there."""
    changes = S.ED.records.get('%' + key, {})
    try:
        src = S.GD.from_key(changes['_from']) if key.startswith('+R') else S._rfid(key)
    except (KeyError, ValueError):
        return None
    if src not in S.GD.forms:
        return None
    fields = S._global_fields(src)
    if changes:
        fields = schema.apply(S.GD.forms[src][1].tag, fields, changes, lambda k: S._rfid(k) if k else 0,
                              lambda t: t.encode('utf-8') + b'\0')
    return fields


def _pack_value_words(row, aliases):
    """A package data value in a few words: 'near Whiterun Bannered Mare (within 300)', 'yes', '2.5'."""
    nm = lambda v: (v[1] or v[0]) if isinstance(v, list) and v and v[0] else 'none'
    alias = lambda i: aliases.get(i) or 'alias %d' % i
    t = row['type']
    if t == 'ObjectList':
        return ''
    if 'value' in row:
        return ('yes' if row['value'] else 'no') if t == 'Bool' else ('%g' % row['value'] if t == 'Float' else str(row['value']))
    if 'how' in row and t == 'Location':
        how, num = row['how'], row.get('num', 0)
        s = {0: lambda: 'near ' + nm(row.get('form')), 1: lambda: 'in ' + nm(row.get('form')),
             4: lambda: 'near ' + nm(row.get('form')), 5: lambda: 'near ' + schema.PACK_OBJECT_TYPES.get(num, 'type %d' % num).lower(),
             6: lambda: 'near the linked reference' + (' (%s)' % nm(row['form']) if row.get('form') else ''),
             8: lambda: alias(num), 9: lambda: alias(num)}.get(how, lambda: schema.PACK_LOCATION.get(how, 'kind %d' % how).lower())()
        return s + (' (within %d)' % row['radius'] if row.get('radius') else '')
    if 'how' in row:
        how, num = row['how'], row.get('num', 0)
        s = {0: lambda: nm(row.get('form')), 1: lambda: nm(row.get('form')),
             2: lambda: schema.PACK_OBJECT_TYPES.get(num, 'type %d' % num).lower(),
             3: lambda: 'the linked reference' + (' (%s)' % nm(row['form']) if row.get('form') else ''),
             4: lambda: alias(num), 6: lambda: 'itself'}.get(how, lambda: schema.PACK_TARGET.get(how, 'kind %d' % how).lower())()
        return s + (' ×%d' % row['count'] if row.get('count') else '')
    if 'topic' in row:
        return nm(row['topic'])
    if 'subtype' in row:
        return row['subtype'].rstrip('\0')
    return ''


def _pack_words(out, key_of):
    """A package's data values named (by its own data inputs, else its template's) and in words; its tree's branches
    in words, or its template's tree (read only here: it's the template's) when it has none of its own."""
    by = {p['path']: p for p in out}
    data, tree = by.get('ANAM'), by.get('PRCB')
    if not data or not tree:
        return
    rows, inputs, tpl = tree['value'], tree.get('inputs') or [], (by.get('PKCU.template') or {}).get('value')
    if not rows and tpl:
        f = S._record_fields(tpl)
        if f is not None:
            branches, names, _b, _n = schema._pack_tree(f)
            rows = schema._pktree_decode(branches, key_of, S._rec_name)
            inputs = [{'index': i, 'name': n, 'public': bool(fl & 1)} for i, n, fl in names]
            tree['template'] = [tpl, by['PKCU.template'].get('name', '')]
            tree['shown'] = rows
    names = {x['index']: x['name'] for x in inputs}
    aliases = {}
    q = (by.get('QNAM') or {}).get('value')
    if q:
        qf = S._record_fields(q)
        aliases = {a['id']: a['name'] for a in schema._aliases(qf or [], key_of, S._rec_name)}
    words = {}
    for r in data['value']:
        r['name'] = names.get(r['index'], '')
        r['words'] = words[r['index']] = S._pack_value_words(r, aliases)
    tree['outline'] = schema.pack_outline(rows, words, names)
    tree['inputs'] = inputs
    # (the tree on one line: 'Sequence › Travel (in Four Shields Tavern) › UnlockDoors › Sandbox (…)', each procedure
    # with the first place or target it's given)
    types = {r['index']: r['type'] for r in data['value']}
    short = []
    for r in rows:
        if 'proc' not in r:
            short.append(r['type'])
            continue
        w = next((words[i] for i in r.get('inputs', []) if types.get(i) in ('Location', 'SingleRef', 'TargetSelector', 'Topic')
                  and words.get(i)), '')
        short.append(r['proc'] + (' (%s)' % w if w else ''))
    tree['line'] = ' › '.join(short)
    data['kinds'] = {'location': list(schema.PACK_LOCATION.items()), 'target': list(schema.PACK_TARGET.items()),
                     'objects': list(schema.PACK_OBJECT_TYPES.items())}


_edids = {}         # (the load order's editor IDs, lowercased, gathered once a load: {id(GD): set})


def _edid_taken(edid, but=None):
    low = edid.lower()
    if id(S.GD) not in S._edids:
        S._edids.clear()
        S._edids[id(S.GD)] = {S.GD.edid(f).lower() for f in S.GD.forms}
    if low in S._edids[id(S.GD)]:
        return True
    return any(k != '%' + str(but) and (e.get('EDID') or '').lower() == low for k, e in S.ED.records.items()
               if isinstance(e, dict) and e.get('EDID'))


# kinds the game finds by editor ID: renaming an existing one would cut it off (a game setting's first letter is also its
# value's type; the review of 3 Dec 2026)
EDID_KEEPS = ('GMST',)


def record_new(body):
    """A new record, a copy of {from: key} (a record of the load order or another new one): one Undo. Its editor
    ID is the source's with 'Copy' after it (a number when that's taken); it has a form ID of its own at Save."""
    frm = body['from']
    if frm.startswith('+R'):
        e = dict(S._new_rec(frm))
    else:
        fid = S.GD.from_key(frm)
        rec = S.GD.forms[fid][1]
        if not schema.editable(rec.tag):
            raise ValueError('%s records can\'t be made here yet.' % rec.tag)
        e = dict(S.ED.records.get('%' + frm, {}), _from=frm, _type=rec.tag, EDID=S.GD.edid(fid))
    if body.get('topic'):                   # (a response put under another topic: a key, or a new topic's '+R…')
        e['_topic'] = body['topic']
    if e['_type'] == 'INFO' and not e.get('EDID'):
        e['EDID'] = ''                      # (responses go without an editor ID, as the game's mostly do)
        label = 'New line'
    else:
        base = re.sub(r'(Copy\d*)+$', '', e.get('EDID') or e['_type']) + 'Copy'
        edid, n = base, 1
        while S._edid_taken(edid):
            n += 1
            edid = '%s%d' % (base, n)
        e['EDID'] = edid
        label = 'New %s' % edid
    if 'EDID' in (body.get('set') or {}):             # (a name given with it: the same checks as a rename)
        want = str(body['set']['EDID']).strip()
        if not re.fullmatch(r'[A-Za-z0-9_]{1,200}', want):
            raise ValueError('An editor ID is letters, digits and _ only.')
        if S._edid_taken(want):
            raise ValueError('%s is taken: editor IDs are one a record.' % want)
        body['set']['EDID'] = want
    for k, v in (body.get('set') or {}).items():        # (changes made with it, in the same Undo)
        e[k] = v
    # (a model given with it: the bounds from the mesh, as an edit of the Model field does. Black Marsh, 6 Dec 2026:
    # records made this way kept their source's bounds, a bamboo grove carried a bush's 114 high and got no far version)
    bf = schema.BOUNDS_FROM.get(e['_type'], 'MODL')
    v = (body.get('set') or {}).get(bf)
    spec = next((sp for sp in schema.SHOW.get(e['_type'], []) if sp[0] == bf), None)
    if spec and spec[2] == 'model' and isinstance(v, str) and v:
        try:
            data = S.model_bytes('meshes' + chr(92) + v)
        except (FileNotFoundError, OSError):
            data = None
        if data:
            e[bf] = body['set'][bf] = {'path': v, 'obnd': assets.bounds(data)}
    if body.get('set'):                                  # (checked as an edit is: a value the field can't hold refused now)
        src = S.GD.from_key(S._new_rec(frm)['_from']) if frm.startswith('+R') else S.GD.from_key(frm)
        e = _laid(e['_type'], src, e, body['set'])
    if (body.get('set') or {}).get('EDID'):
        label = 'New %s' % e['EDID']
    key = S.ED.new_record_key()
    S.ED.apply(label, {'%' + key: e})
    return {'edits': S.ED.summary(), 'key': key}


# New (the Object Window's New…, a tester, 2 Dec 2026: "how do I add a new record like on the Creation Kit"): a
# record of a kind made from scratch would have to guess which fields the game needs and in what shape. Instead the
# kind's most typical record in the game's own files is the start: one with the commonest set of fields the kind has,
# nearest the middle in size, no scripts, nothing marked deleted, not a test, marker, levelled, DLC or quest-named one
# (BLANK_SKIP); copied as Duplicate copies, with an editor ID of its own and "New <kind>" for a name. Always a record
# the game reads, as the CK's New gives defaults of its own.
BLANK_NOT = {'INFO': 'A response belongs to a topic: add it from a person\'s Dialogue, or a topic\'s Responses card.',
             'DIAL': 'A topic belongs to a branch and a quest: add it from a person\'s Dialogue or Tools › New quest….',
             'DLBR': 'A branch belongs to a quest: add it from a person\'s Dialogue or Tools › New quest….',
             'SCEN': 'A scene belongs to a quest: Duplicate one of the quest\'s scenes instead.',
             'QUST': 'Tools › New quest… makes a quest with its stages, objectives and lines.'}
BLANK_SKIP = re.compile(r'(?i)test|delete|dummy|unused|^aaa|^zz|^xx|template|^cut|marker|^lvl|^dlc|^cw|^ms\d|^mq\d|^da\d|fake|^fx|^ench|example|^ff')
_BLANK = {}
# (a new character came out a necromancer: a template, the Necromancer faction, warlock loot and spells, from the
# commonest-fields pick; a tester, 5 Dec 2026, "make an entirely new actor without it automatically picking from a
# template". The CK's New gives a plain actor. So: an ordinary person of the game's with no template and a face of their
# own, then their factions, inventory, spells, packages and template ticks emptied)
BLANK_NEED = {'NPC_': lambda tags: 'TPLT' not in tags and {'FULL', 'PNAM', 'NAM9', 'RNAM', 'DOFT'} <= tags}
BLANK_CLEAR = {'NPC_': {'SNAM': [], 'CNTO': [], 'SPLO': [], 'PKID': [], 'ACBS.uses': 0}}


def blank_template(rtype):
    """The form ID of the kind's plainest game record (made once a load, per kind), or None."""
    key = (id(S.GD), rtype)
    if key in _BLANK:
        return _BLANK[key]
    official = {n.lower() for n in gamedata.OFFICIAL}
    seen = []
    for fid in S._types()[0].get(rtype, ()):
        i, rec = S.GD.forms[fid]
        if rec.tag != rtype or S.fname(i).lower() not in official or rec.flags & 0x1020:
            continue                        # (deleted 0x20, ignored 0x1000)
        try:
            fields = list(tes4.iter_subrecords(S.GD.plugins[i].data(rec)))
        except Exception:
            continue
        seen.append((fid, {t for t, _b in fields}, sum(len(b) + 6 for _t, b in fields)))
    best = None
    seen = [x for x in seen if not BLANK_SKIP.search(S.GD.edid(x[0]) or '') and 'VMAD' not in x[1]
            and BLANK_NEED.get(rtype, lambda tags: True)(x[1])]
    if seen:
        # (the commonest set of fields the kind has: a typical one, not a stub; of those, the one nearest the middle
        # in size)
        sets = {}
        for fid, tags, n in seen:
            sets.setdefault(frozenset(tags), []).append((n, fid))
        group = max(sets.values(), key=len)
        group.sort()
        mid = group[len(group) // 2][0]
        best = min(group, key=lambda x: (abs(x[0] - mid), x[1]))[1]
    _BLANK[key] = best
    return best


def record_blank(body):
    """{type, edid?, name?}: a new record of a kind to start from (see above): one Undo, as Duplicate."""
    rtype = body['type']
    if rtype in BLANK_NOT:
        raise ValueError(BLANK_NOT[rtype])
    if not schema.editable(rtype):
        raise ValueError('%s records can\'t be made here yet.' % rtype)
    fid = blank_template(rtype)
    if fid is None:
        raise ValueError('The game has no %s record to start one from: Duplicate one of the load order\'s instead.' % rtype)
    edid = (body.get('edid') or '').strip()
    if edid:
        if not re.fullmatch(r'[A-Za-z0-9_]+', edid):
            raise ValueError('An editor ID is letters, digits and _ only (no spaces).')
        if S._edid_taken(edid):
            raise ValueError('%s is taken: editor IDs are one a record.' % edid)
    else:
        base, n = 'New' + re.sub(r'[^A-Za-z0-9]', '', rtype.title()), 1
        edid = base
        while S._edid_taken(edid):
            n += 1
            edid = '%s%d' % (base, n)
    i, rec = S.GD.forms[fid]
    e = {'_from': S.GD.key(fid), '_type': rtype, 'EDID': edid}
    name = (body.get('name') or '').strip()
    has_full = any(t == 'FULL' for t, _b in tes4.iter_subrecords(S.GD.plugins[i].data(rec)))
    if name and has_full and 'FULL' in [s[0] for s in schema.SHOW.get(rtype, [])]:
        e['FULL'] = name
    for path, v in BLANK_CLEAR.get(rtype, {}).items():
        e[path] = v
    key = S.ED.new_record_key()
    S.ED.apply('New %s' % edid, {'%' + key: e})
    return {'edits': S.ED.summary(), 'key': key, 'from': S.GD.key(fid), 'from_edid': S.GD.edid(fid)}


DELETE_NOT = {'CELL', 'WRLD', 'DIAL', 'INFO', 'NAVM', 'NAVI', 'LAND'}   # (places and dialogue go through their own tools)


def record_delete(body):
    """A new record taken away (one Undo), unless something in these edits points at it. A record of the load order
    is marked deleted in the plugin instead (the CK's Delete; CK parity, 4 Dec 2026): the override keeps its fields
    and gets the Deleted flag, as the game's own deleted records have it (all 9 in the DLC and Update.esm). Still
    placed or used: {'ask': sentence} first, as the CK warns; {sure: true} goes ahead. {back: true}: undeleted."""
    key = body['key']
    if not key.startswith('+R'):
        return _delete_loaded(key, body)
    e = S._new_rec(key)
    users = [S._rec_name(S._rfid(k[1:])) for k, v in S.ED.records.items() if k != '%' + key and key in S._keys_in(v)]
    placed = sum(1 for v in list(S.ED.new.values()) + list(S.ED.refs.values()) if v.get('base') == key)
    if placed:
        users.append('%d placed in the world' % placed)
    if users:
        raise ValueError('%s is still used by %s: take it out there first.' % (
            e['EDID'], ', '.join(users[:3]) + (' and others' if len(users) > 3 else '')))
    S.ED.apply('Delete %s' % e['EDID'], {'%' + key: None})
    return {'edits': S.ED.summary()}


def _delete_loaded(key, body):
    fid = S.GD.from_key(key)
    if fid not in S.GD.forms:
        raise ValueError('%s isn\'t loaded.' % key)
    i, rec = S.GD.forms[fid]
    edid = S.GD.edid(fid) or key
    have = dict(S.ED.records.get('%' + key) or {})
    if body.get('back'):
        if not have.get('_deleted'):
            return {'edits': S.ED.summary()}
        have.pop('_deleted')
        S.ED.apply('Undelete %s' % edid, {'%' + key: have or None})
        return {'edits': S.ED.summary()}
    if rec.tag in DELETE_NOT:
        raise ValueError('A %s isn\'t deleted here: %s' % (rec.tag, 'Cell View and places have their own Delete.' if rec.tag in ('CELL', 'WRLD')
                         else 'a topic or response is taken out in its quest.' if rec.tag in ('DIAL', 'INFO') else 'its own tools take it away.'))
    if not schema.editable(rec.tag) and not fidmap.LAYOUTS.get(rec.tag):
        raise ValueError('%s records can\'t be written by Skyforge yet, so it can\'t mark one deleted.' % rec.tag)
    if rec.flags & tes4.DELETED or have.get('_deleted'):
        raise ValueError('%s is deleted already.' % edid)
    if not body.get('sure'):
        import shelfserve, usage
        ix = shelfserve.index()
        placed = ix['uses'].get(fid, 0) if ix else 0
        placed += sum(1 for v in list(S.ED.new.values()) + list(S.ED.refs.values()) if v.get('base') == key)
        ux = usage.current(S.GD) if usage.status(S.GD)['state'] == 'ready' else None
        users = sum(1 for u in ux.of(fid) if u not in S.GD.ref_cell) if ux else 0
        users += sum(1 for k, v in S.ED.records.items() if k != '%' + key and key in S._keys_in(v))
        why = []
        if placed:
            why.append('placed %s time%s' % (format(placed, ','), '' if placed == 1 else 's'))
        if users:
            why.append('used by %s record%s' % (format(users, ','), '' if users == 1 else 's'))
        counting = not ix or not ux
        if why or counting:
            said = ('%s is %s.' % (edid, ' and '.join(why))) if why else '%s may be placed or used.' % edid
            if counting:
                said += ' (Skyforge is still counting where it is %s: a few seconds after loading.)' % (
                    'placed and used' if not ix and not ux else 'placed' if not ix else 'used')
            return {'ask': said + ' Deleting a record others still point at can crash the game where they meet it; '
                           'most mods change or disable a thing instead.', 'edid': edid, 'placed': placed, 'users': users}
    have['_deleted'] = True
    S.ED.apply('Delete %s' % edid, {'%' + key: have})
    return {'edits': S.ED.summary()}


def record_edit(body):
    """A record's plain fields changed ({key, set: {path: value}}): one Undo. Checked by laying them over the
    record first, so a value the field can't hold is refused here, not at Save."""
    key = body['key']
    new = key.startswith('+R')
    fid = S.GD.from_key(S._new_rec(key)['_from']) if new else S.GD.from_key(key)
    rec = S.GD.forms[fid][1]
    if not schema.editable(rec.tag):
        raise ValueError('%s records can\'t be changed here yet.' % rec.tag)
    for k in S._keys_in(body['set']):
        if k.startswith('+R'):
            ok = '%' + k in S.ED.records
        else:
            # (a record, a placed reference (conditions run on them), or one the engine makes, under 0x800: PlayerRef)
            try:
                f = S.GD.from_key(k)
            except ValueError:
                f = None
            ok = f is not None and (f in S.GD.forms or f in S.GD.ref_cell or (f & 0xFFFFFF) < 0x800)
        if not ok:
            raise ValueError('%s isn\'t loaded.' % k)
    if 'EDID' in body['set']:
        edid = str(body['set']['EDID']).strip()
        if rec.tag in EDID_KEEPS and not new:
            raise ValueError('A %s is found by its editor ID (and a game setting’s first letter says its type): it keeps it.' % rec.tag)
        if not new and edid == S.GD.edid(fid) and 'EDID' in S.ED.records.get('%' + key, {}):
            pass                                    # (back to its own name: allowed even though "taken" by itself)
        elif not re.fullmatch(r'[A-Za-z0-9_]{1,200}', edid):
            raise ValueError('An editor ID is letters, digits and _ only.')
        if (new or edid != S.GD.edid(fid)) and S._edid_taken(edid, but=key):
            raise ValueError('%s is taken: editor IDs are one a record.' % edid)
        body['set']['EDID'] = edid
    if '_rflags' in body['set']:                    # (the header's flags: only the bits the kind shows)
        body['set']['_rflags'] = int(body['set']['_rflags']) & schema.base_flags_mask(rec.tag)
        if not schema.BASE_FLAGS.get(rec.tag):
            raise ValueError('%s records have no flags to set here.' % rec.tag)
    if rec.tag == 'SCEN':
        S._scene_follow(key, body['set'])             # (phase fragments follow the phases)
    extra = {}
    if isinstance(body.get('extra'), dict) and isinstance(body['extra'].get('$assets'), dict):
        # (files staged with the change, as one Undo: farserve's far versions)
        extra['$assets'] = {k: True for k in body['extra']['$assets'] if assets.staged(k) is not None}
    for path, v in list(body['set'].items()):   # (a new model: the record's bounds from the mesh, as the CK does)
        spec = next((sp for sp in schema.SHOW.get(rec.tag, []) if sp[0] == path), None)
        if spec and spec[2] == 'model' and isinstance(v, str) and body.get('typed'):
            v = S._model_typed(v, body.get('was') or '', extra)
            body['set'][path] = v
        if spec and spec[2] == 'model' and isinstance(v, str) and path == schema.BOUNDS_FROM.get(rec.tag, 'MODL'):
            try:
                data = S.model_bytes('meshes' + chr(92) + v) if v else None
            except (FileNotFoundError, OSError):
                raise ValueError('There is no mesh at meshes' + chr(92) + '%s.' % v)
            body['set'][path] = {'path': v, 'obnd': assets.bounds(data)} if data else v
    now = dict(S.ED.records.get('%' + key, {}))
    now.update(body['set'])
    now = _laid(rec.tag, fid, now, body['set'])
    label = body.get('label') or 'Change %s' % (now.get('EDID') if new else S.GD.edid(fid) or key)
    S.ED.apply(label, dict({'%' + key: now}, **extra))
    if extra:
        assets._MESHES.clear()
    return {'edits': S.ED.summary(), 'plain': S.record_plain(key)}


def _model_typed(v, was, extra):
    """A model path typed by hand (a tester, 3 Dec 2026: "change the data path after importing the .nif so we could
    make the right path"). Cleaned to a path under meshes\\ ending .nif. When the record's model was one imported this
    session and nothing is at the typed path yet, the imported mesh moves there (its textures stay where the mesh names
    them): extra gets the new '$assets', applied with the record's change as one Undo. Otherwise the path must be a
    mesh the load order or an import already has."""
    p = v.strip().strip('"').replace('/', '\\').lstrip('\\')
    if p.lower().startswith('data\\'):
        p = p[5:]
    if p.lower().startswith('meshes\\'):
        p = p[7:]
    if not p:
        return ''
    if not p.lower().endswith('.nif'):
        p += '.nif'
    parts = p.split('\\')
    if any(x in ('', '.', '..') or not re.fullmatch(r'[A-Za-z0-9 _\-.()]+', x) for x in parts):
        raise ValueError('A model path is folders and a file name under meshes\\ (letters, digits, spaces, _ - . and brackets), like mymod\\books\\page.nif.')
    full = 'meshes\\' + p
    try:
        S.model_bytes(full)
        return p
    except (FileNotFoundError, OSError, KeyError):
        pass
    have = dict(S.ED.meta.get('$assets') or {})
    old = assets.norm('meshes\\' + was) if was else ''
    mine = next((k for k in have if assets.norm(k) == old), None) if old else None
    if mine and assets.staged(old) is not None:
        assets._stage(full, assets.staged(old))
        if old not in S._models_used(but=old):     # (another record still using the old path keeps it)
            have.pop(mine, None)
        have[assets.norm(full)] = True
        extra['$assets'] = have
        return p
    raise ValueError('There is no mesh at meshes\\%s. Type the path of one the game or Data has, or Import… one first and then type where it should go.' % p)


def _models_used(but=None):
    """Model paths ('meshes\\…', lower case) the edited records still name, the one being changed (but) left out once."""
    out = []
    for k, ch in S.ED.records.items():
        for v in (ch or {}).values():
            pv = v.get('path') if isinstance(v, dict) else v
            if isinstance(pv, str) and pv.lower().endswith('.nif'):
                out.append(assets.norm('meshes\\' + pv))
    if but in out:
        out.remove(but)
    return out


def record_revert(body):
    """A record's changes taken away (back to the load order's own): one Undo."""
    key = body['key']
    if key.startswith('+R'):
        raise ValueError('A new record has no game\'s own to go back to: delete it instead.')
    S.ED.apply('Revert %s' % (S.GD.edid(S.GD.from_key(key)) or key), {'%' + key: None})
    return {'edits': S.ED.summary(), 'plain': S.record_plain(S.GD.from_key(key))}


_RECORD_KEY = re.compile(r'^(\+R[0-9A-F]{6}|[^:/\\]+\.es[mpl]:[0-9A-F]{6})$', re.I)    # (a record key, not text)


def _unpair(v):
    """A value with every [key, name] pair (as the Record panel and get_record show form fields) turned into its key."""
    if isinstance(v, list):
        if len(v) == 2 and isinstance(v[0], str) and S._RECORD_KEY.match(v[0]) and (v[1] is None or isinstance(v[1], str)):
            return v[0]
        return [_unpair(x) for x in v]
    if isinstance(v, dict):
        return {k: _unpair(x) for k, x in v.items()}
    return v


def _laid(rtype, fid, now, changed):
    """now (a record's changes) laid over its source to prove the fields can hold them, form fields given as
    [key, name] pairs (what get_record shows; agents send it back, 4 Dec 2026) taken as their keys.
    A value no field takes raises a sentence, so nothing broken is stored."""
    def lay(d):
        schema.apply(rtype, S._global_fields(fid), d, lambda k: S._rfid(k) if k else 0,
                     lambda t: t.encode('utf-8') + bytes(1))
    # (keys first: a pair laid over without complaint was once stored and broke the record's reading; a field that
    # really holds pairs is tried as given after)
    fixed = dict(now)
    for k in changed:
        if k in fixed:
            fixed[k] = _unpair(fixed[k])
    first = None
    for d in ([fixed, now] if fixed != now else [now]):
        try:
            lay(d)
            return d
        except Exception as e:
            first = first or e
    if isinstance(first, ValueError):
        raise first
    raise ValueError('%s can\'t hold that: %s (form fields take a record key such as "Skyrim.esm:012EB7").'
                     % (', '.join(sorted(changed)) or 'The record', first))


def _keys_in(v):
    """The record keys inside a changed value (a form field, a keyword list, a list's item column)."""
    if isinstance(v, str):
        return [v] if S._RECORD_KEY.match(v) else []
    if isinstance(v, list):
        return [k for x in v for k in S._keys_in(x)]
    if isinstance(v, dict):
        return [k for x in v.values() for k in S._keys_in(x)]
    return []
