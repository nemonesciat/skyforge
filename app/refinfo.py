"""Cards: what matters about a placed thing or a record, by its kind, for the Record panel and the right-click menu.

card(gd, key) reads the winning record (and, for a placed reference, its base) and returns plain values: names
rather than form IDs where a name helps, keys ('Skyrim.esm:01A26F') wherever the page may want to open or go to
the form. Layouts after UESP's Skyrim Mod File Format pages (names and layouts only)."""
import struct

import tes4

LOCK_LEVELS = {0: 'Novice', 1: 'Apprentice', 25: 'Apprentice', 2: 'Adept', 50: 'Adept', 3: 'Expert', 75: 'Expert',
               4: 'Master', 100: 'Master', 5: 'Requires key', 255: 'Requires key'}
BENCHES = {0: 'None', 1: 'Create object', 2: 'Smithing weapon', 3: 'Enchanting', 4: 'Enchanting experiment',
           5: 'Alchemy', 6: 'Alchemy experiment', 7: 'Smithing armour'}
DOOR_FLAGS = {0x2: 'Automatic', 0x4: 'Hidden', 0x8: 'Minimal use', 0x10: 'Sliding', 0x20: 'Do not open in combat search'}
ACBS_FLAGS = {0x1: 'Female', 0x2: 'Essential', 0x4: 'Is chargen face preset', 0x8: 'Respawn', 0x10: 'Auto calc stats',
              0x20: 'Unique', 0x40: 'Doesn\'t affect stealth meter', 0x80: 'PC level mult', 0x800: 'Protected',
              0x4000: 'Summonable', 0x10000: 'Doesn\'t bleed', 0x40000: 'Bleedout override', 0x100000: 'Simple actor',
              0x800000: 'Invulnerable'}


class Reader:
    def __init__(self, gd, fid):
        self.gd, self.fid = gd, fid
        self.i, self.rec = gd.forms[fid]
        self.subs = list(tes4.iter_subrecords(gd.plugins[self.i].data(self.rec)))

    def first(self, tag):
        return next((b for t, b in self.subs if t == tag), None)

    def all(self, tag):
        return [b for t, b in self.subs if t == tag]

    def g(self, v):
        """A form ID as this record's file wrote it, on the load order (None for none)."""
        return self.gd.to_global(self.i, v) if v else None

    def form(self, v, global_=False):
        """{key, edid, name, type} for a form ID as written here (or already global)."""
        fid = v if global_ else self.g(v)
        if fid is None or fid not in self.gd.forms:
            return None
        return {'key': self.gd.key(fid), 'edid': self.gd.edid(fid), 'name': self.gd.name(fid), 'type': self.gd.forms[fid][1].tag}

    def fid_at(self, tag, off=0):
        b = self.first(tag)
        return self.form(struct.unpack_from('<I', b, off)[0]) if b and len(b) >= off + 4 else None

    def text(self, tag):
        b = self.first(tag)
        return self.gd.text(self.i, self.rec.tag, tag, b, self.fid) if b else ''


def _flags(v, names):
    return [n for bit, n in names.items() if v & bit]


def scripts(r, vmad=None):
    """The scripts on a record (VMAD): each with its properties, objects as names."""
    b = vmad if vmad is not None else r.first('VMAD')
    if not b or len(b) < 6:
        return []
    out = []
    try:
        _ver, fmt, n = struct.unpack_from('<hhH', b, 0)
        p = 6

        def wstr(p):
            ln = struct.unpack_from('<H', b, p)[0]
            return bytes(b[p + 2:p + 2 + ln]).decode('cp1252', 'replace'), p + 2 + ln

        def obj(p):
            fid = struct.unpack_from('<I', b, p if fmt == 1 else p + 4)[0]
            f = r.form(fid)
            return (f['edid'] or f['key']) if f else ('none' if not fid else '%08X' % fid), p + 8

        for _ in range(n):
            name, p = wstr(p)
            p += 1                                  # status
            count = struct.unpack_from('<H', b, p)[0]
            p += 2
            props = []
            for _ in range(count):
                pname, p = wstr(p)
                ptype = b[p]
                p += 2
                if ptype == 1:
                    v, p = obj(p)
                elif ptype == 2:
                    v, p = wstr(p)
                elif ptype == 3:
                    v = struct.unpack_from('<i', b, p)[0]; p += 4
                elif ptype == 4:
                    v = round(struct.unpack_from('<f', b, p)[0], 3); p += 4
                elif ptype == 5:
                    v = bool(b[p]); p += 1
                elif ptype in (11, 12, 13, 14, 15):
                    cnt = struct.unpack_from('<I', b, p)[0]; p += 4
                    vals = []
                    for _ in range(cnt):
                        if ptype == 11:
                            x, p = obj(p)
                        elif ptype == 12:
                            x, p = wstr(p)
                        elif ptype in (13, 14):
                            x = struct.unpack_from('<i' if ptype == 13 else '<f', b, p)[0]; p += 4
                        else:
                            x = bool(b[p]); p += 1
                        vals.append(x)
                    v = vals
                else:
                    raise ValueError(ptype)
                props.append({'name': pname, 'value': v})
            out.append({'name': name, 'props': props})
    except (struct.error, ValueError, IndexError):
        out.append({'name': '(more that Skyforge can\'t read yet)', 'props': []})
    return out


def inventory(r):
    out = []
    for b in r.all('CNTO'):
        if len(b) >= 8:
            fid, n = struct.unpack_from('<Ii', b)
            f = r.form(fid)
            if f:
                out.append(dict(f, count=n))
    return out


def base_card(gd, fid):
    """What matters about a base record, by its kind."""
    r = Reader(gd, fid)
    t = r.rec.tag
    c = {'type': t, 'edid': gd.edid(fid), 'name': gd.name(fid), 'key': gd.key(fid)}
    if t == 'NPC_':
        acbs = r.first('ACBS') or b''
        if len(acbs) >= 24:
            flags, _mag, _sta, level, lmin, lmax = struct.unpack_from('<IhhhHH', acbs)
            c['level'] = ('×%.2f of the player\'s' % (level / 1000.0)) if flags & 0x80 else level
            if flags & 0x80:
                c['level_range'] = [lmin, lmax]
            c['flags'] = _flags(flags, ACBS_FLAGS)
        c['race'] = r.fid_at('RNAM')
        c['class'] = r.fid_at('CNAM')
        c['voice'] = r.fid_at('VTCK')
        c['outfit'] = r.fid_at('DOFT')
        c['template'] = r.fid_at('TPLT')
        c['combat_style'] = r.fid_at('ZNAM')
        c['factions'] = []
        for b in r.all('SNAM'):
            if len(b) >= 5:
                f = r.form(struct.unpack_from('<I', b)[0])
                if f:
                    c['factions'].append(dict(f, rank=struct.unpack_from('<b', b, 4)[0]))
        c['inventory'] = inventory(r)
        c['packages'] = [f for f in (r.form(struct.unpack_from('<I', b)[0]) for b in r.all('PKID') if len(b) >= 4) if f]
        c['spells'] = [f for f in (r.form(struct.unpack_from('<I', b)[0]) for b in r.all('SPLO') if len(b) >= 4) if f]
        aidt = r.first('AIDT')
        if aidt and len(aidt) >= 6:
            c['ai'] = {'aggression': ['Unaggressive', 'Aggressive', 'Very aggressive', 'Frenzied'][min(aidt[0], 3)],
                       'confidence': ['Cowardly', 'Cautious', 'Average', 'Brave', 'Foolhardy'][min(aidt[1], 4)],
                       'morality': ['Any crime', 'Violence against enemies', 'Property crime only', 'No crime'][min(aidt[3], 3)],
                       'assistance': ['Helps nobody', 'Helps allies', 'Helps friends and allies'][min(aidt[5], 2)]}
        for tag, k in (('NAM6', 'height'), ('NAM7', 'weight')):
            b = r.first(tag)
            if b and len(b) >= 4:
                c[k] = round(struct.unpack_from('<f', b)[0], 3)
        c['short_name'] = r.text('SHRT')
    elif t == 'CONT':
        c['inventory'] = inventory(r)
        d = r.first('DATA')
        if d and len(d) >= 5:
            c['respawns'] = bool(d[0] & 0x2)
            c['weight'] = round(struct.unpack_from('<f', d, 1)[0], 2)
    elif t == 'DOOR':
        f = r.first('FNAM')
        c['flags'] = _flags(f[0], DOOR_FLAGS) if f else []
    elif t == 'LIGH':
        d = r.first('DATA') or b''
        if len(d) >= 32:
            _t, radius, cr, cg, cb, _x, flags, falloff, fov = struct.unpack_from('<iIBBBBIff', d)
            c['radius'], c['color'] = radius, [cr, cg, cb]
            c['flags'] = _flags(flags, {0x1: 'Dynamic', 0x2: 'Can be carried', 0x4: 'Negative', 0x8: 'Flicker',
                                        0x20: 'Off by default', 0x80: 'Pulse', 0x400: 'Shadow spotlight',
                                        0x800: 'Shadow hemisphere', 0x1000: 'Shadow omnidirectional'})
        fn = r.first('FNAM')
        if fn and len(fn) >= 4:
            c['fade'] = round(struct.unpack_from('<f', fn)[0], 2)
    elif t in ('WEAP', 'ARMO', 'MISC', 'KEYM', 'INGR', 'SLGM', 'BOOK', 'ALCH', 'AMMO', 'SCRL'):
        d = r.first('DATA') or b''
        try:
            if t == 'WEAP' and len(d) >= 10:
                c['value'], c['weight'], c['damage'] = struct.unpack_from('<IfH', d)
            elif t == 'ARMO' and len(d) >= 8:
                c['value'], c['weight'] = struct.unpack_from('<if', d)
                dn = r.first('DNAM')
                if dn and len(dn) >= 4:
                    c['armour'] = struct.unpack_from('<i', dn)[0] / 100.0
            elif t == 'BOOK' and len(d) >= 16:
                flags, kind = d[0], d[1]
                teach = struct.unpack_from('<I', d, 4)[0]
                c['value'], c['weight'] = struct.unpack_from('<If', d, 8)
                if flags & 0x1:
                    c['teaches_skill'] = teach
                if flags & 0x4:
                    c['teaches'] = r.form(teach)
                c['note'] = kind == 0xFF
                c['text_length'] = len(r.text('DESC') or '')
            elif t == 'ALCH':
                if len(d) >= 4:
                    c['weight'] = struct.unpack_from('<f', d)[0]
                en = r.first('ENIT')
                if en and len(en) >= 4:
                    c['value'] = struct.unpack_from('<i', en)[0]
            elif t == 'AMMO' and len(d) >= 16:
                c['damage'] = round(struct.unpack_from('<f', d, 8)[0], 2)
                c['value'] = struct.unpack_from('<I', d, 12)[0]
                if len(d) >= 20:
                    c['weight'] = struct.unpack_from('<f', d, 16)[0]
            elif len(d) >= 8:
                c['value'], c['weight'] = struct.unpack_from('<If', d)
        except struct.error:
            pass
        if 'weight' in c:
            c['weight'] = round(c['weight'], 2)
    elif t in ('FLOR', 'TREE'):
        c['gives'] = r.fid_at('PFIG')
    elif t == 'FURN':
        w = r.first('WBDT')
        if w and len(w) >= 1 and w[0]:
            c['bench'] = BENCHES.get(w[0], str(w[0]))
    c['scripts'] = scripts(r)
    c['keywords'] = []
    k = r.first('KWDA')
    if k:
        for n in range(len(k) // 4):
            f = r.form(struct.unpack_from('<I', k, 4 * n)[0])
            if f:
                c['keywords'].append(f['edid'])
    return c


def where_to_open(gd, cell, p=None):
    """The cell the Render Window should open for a cell a reference sits in: a world's always-loaded cell is the
    grid cell at the point (the arrival point, say)."""
    persistent_of = {c: w for w, c in gd.world_persistent.items()}
    if cell in persistent_of and p:
        grid = gd.grid(persistent_of[cell])
        return grid.get((int(p[0] // gd.CELL_SIZE), int(p[1] // gd.CELL_SIZE)), cell)
    return cell


def ref_card(gd, fid):
    """A placed reference: where it is, what links it, and its base's card."""
    r = Reader(gd, fid)
    name = r.fid_at('NAME')
    c = {'type': r.rec.tag, 'key': gd.key(fid), 'edid': gd.edid(fid), 'base': None,
         'disabled': bool(r.rec.flags & 0x800), 'persistent': bool(r.rec.flags & tes4.PERSISTENT)}
    if name:
        c['base'] = base_card(gd, gd.from_key(name['key']))
    xtel = r.first('XTEL')
    if xtel and len(xtel) >= 28:
        door = r.g(struct.unpack_from('<I', xtel)[0])
        p = list(struct.unpack_from('<6f', xtel, 4))
        if door in gd.forms:
            cell = gd.ref_cell.get(door)
            to = where_to_open(gd, cell, p) if cell is not None else None
            c['teleport'] = {'door': gd.key(door), 'p': p,
                             'cell': gd.key(to) if to is not None else None,
                             'cell_name': (gd.name(to) or gd.edid(to)) if to is not None else '',
                             'interior': to in gd.interiors}
    xloc = r.first('XLOC')
    if xloc and len(xloc) >= 8:
        c['lock'] = {'level': LOCK_LEVELS.get(xloc[0], str(xloc[0])), 'key': r.form(struct.unpack_from('<I', xloc, 4)[0])}
    c['owner'] = r.fid_at('XOWN')
    xesp = r.first('XESP')
    if xesp and len(xesp) >= 5:
        par = r.form(struct.unpack_from('<I', xesp)[0])
        if par:
            c['enable_parent'] = dict(par, opposite=bool(xesp[4] & 1))
    c['linked'] = []
    for b in r.all('XLKR'):
        if len(b) >= 8:
            kw, ref = struct.unpack_from('<II', b)
        elif len(b) >= 4:
            kw, ref = 0, struct.unpack_from('<I', b)[0]
        else:
            continue
        f = r.form(ref)
        if f:
            k = r.form(kw)
            c['linked'].append(dict(f, keyword=k['edid'] if k else ''))
    c['encounter_zone'] = r.fid_at('XEZN')
    c['location'] = r.fid_at('XLCN')
    cnt = r.first('XCNT')
    if cnt and len(cnt) >= 4:
        c['count'] = struct.unpack_from('<i', cnt)[0]
    c['scripts'] = scripts(r)
    c['cell'] = gd.key(gd.ref_cell[fid]) if fid in gd.ref_cell else None
    return c


def card(gd, key):
    fid = gd.from_key(key)
    return ref_card(gd, fid) if fid in gd.ref_cell else base_card(gd, fid)
