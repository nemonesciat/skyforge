"""New house: one of the game's own houses of a kit, kind and size, rebuilt as a new interior.

Why whole houses (30 Nov 2026): the first New house laid out tiles, each copied from any game tile with the same
neighbours; it passed its walk-for-gaps check and still came out a collage (gables, upper walkways and Dragonsreach's
pillars inside a two-room home, a jail's look). The game's houses share whole walls between rooms, so there are no
clean joints to cut them at as New dungeon cuts dungeons. A house the game made is right by construction: its walls,
floors, ceilings and stairs (upper floors come with them), its lights and its look.

catalogue(gd): every interior built mostly from one of the house kits (KITS), with its kind (the location's LocType
keywords, and what its editor ID says: a jail, a temple, a keep isn't a home), size (pieces of architecture), floors
and an outline for the preview. Seconds, made once a load. plan(): the houses of the kit and kind, in size order,
split into four sizes; the seed picks one. pieces(): what is copied (architecture, doors, lights and light effects;
with contents, its furniture and things too, but nothing persistent, linked, enabled by something, or a key: what a
quest or a script may use)."""
import collections
import re
import struct

import survey
from gamedata import OFFICIAL

_OFFICIAL = {n.lower() for n in OFFICIAL}

KITS = {'architecture\\whiterun\\wrinteriors': 'Whiterun (plains wood)',
        'architecture\\riften\\interior': 'Riften (wood)',
        'architecture\\windhelm\\interiorkits': 'Windhelm (Nordic stone)',
        'architecture\\solitude\\interiors': 'Solitude (Imperial)',
        'architecture\\farmhouse\\interior': 'Farmhouse',
        'dungeons\\dwemer': 'Markarth (Dwemer stone)',
        'architecture\\winterhold': 'Winterhold',
        'architecture\\shackkit': 'Shack',
        'architecture\\orclonghouse': 'Orc longhouse',
        'dlc02\\architecture\\ravenrock': 'Raven Rock',
        'dlc02\\architecture\\skaal': 'Skaal village'}
SIZES = {'small': 0, 'medium': 1, 'large': 2, 'huge': 3}
KINDS = {
    'home': {'label': 'Home', 'need': ('House', 'PlayerHouse')},
    'inn': {'label': 'Inn', 'need': ('Inn',)},
    'shop': {'label': 'Shop', 'need': ('Store',)},
    'farmhouse': {'label': 'Farmhouse', 'need': ('Dwelling', 'House', 'Farm')},
    'noble': {'label': 'Jarl’s or noble’s hall', 'need': ('Castle', 'Hold', 'StewardsDwelling')},
}
# (places a kit's pieces build that aren't a home of any kind; a noble's hall may be a keep or a palace)
NOT_HOME = re.compile(r'jail|prison|underforge|temple|guard|barracks|keep|palace|castle|dragonsreach|jorrvaskr|'
                      r'basement|cellar|meadery|stables|mine|warehouse|sewer|undercity|tunnel|cave|crypt|bathhouse|'
                      r'college|hall|test|qa|deletewhen', re.I)
NOT_NOBLE = re.compile(r'jail|prison|underforge|temple|guard|barracks|basement|cellar|sewer|tunnel|cave|crypt|test|'
                       r'qa|deletewhen|jorrvaskr|mine|warehouse|shack|embassy|headquarters|eyrie|tower', re.I)
DARK_LOOK = re.compile(r'dungeon|cave|barrow|crypt', re.I)       # (music or image space a home doesn't have)
ARCH_TYPES = ('STAT', 'MSTT', 'SCOL')
LIGHT_TYPES = ('LIGH',)
CONTENT_TYPES = ('FURN', 'CONT', 'STAT', 'MSTT', 'MISC', 'BOOK', 'ALCH', 'INGR', 'WEAP', 'ARMO', 'AMMO', 'SLGM',
                 'FLOR', 'ACTI', 'IDLM', 'SCRL', 'APPA', 'LIGH')
MIN_PIECES = 20
BS = '\\'


def kit_of(model):
    """The house kit a model belongs to (a KITS key), or ''."""
    m = survey._norm(model)
    if m.startswith('meshes' + BS):
        m = m[7:]
    for k in KITS:
        if m.startswith(k + BS):
            return k
    return ''


def _u32(b):
    return struct.unpack_from('<I', b)[0] if b and len(b) >= 4 else None


def _leads_out(gd, cell, r):
    """Does this load door lead outside (its XTEL's door stands in a world's cell)?"""
    entry = gd.cell_refs.get(cell, {}).get(r['ref'])
    if not entry:
        return False
    i, f = gd.ref_fields(entry)
    x = _u32(f.get('XTEL'))
    if x is None:
        return False
    other = gd.ref_cell.get(gd.to_global(i, x))
    return other is not None and other not in gd.interiors


def catalogue(gd):
    """{kit: [house]} for the load order: house = {cell, edid, kind words, pieces, floors, outline, entrance}."""
    loc_kinds = survey.kinds_of(gd)
    desc = {}

    def d(b):
        if b not in desc:
            try:
                t, e, _n, m = gd.describe(b)
            except Exception:
                t, e, m = '', '', ''
            desc[b] = (t, e or '', m or '')
        return desc[b]

    def ref_edid(c, tag):
        f = gd.fields(c).get(tag)
        x = _u32(f)
        if x is None:
            return ''
        g = gd.to_global(gd.forms[c][0], x)
        return gd.edid(g) if g in gd.forms else ''

    out = collections.defaultdict(list)
    for c in sorted(gd.interiors):
        refs = gd.refs(c)
        kits = collections.Counter()
        arch = []
        for r in refs:
            if r['base'] not in gd.forms or not r['pos']:
                continue
            t, _e, m = d(r['base'])
            if t in ARCH_TYPES and m:
                k = kit_of(m)
                if k:
                    kits[k] += 1
                    arch.append(r)
        if not kits:
            continue
        kit, n = kits.most_common(1)[0]
        if n < MIN_PIECES or n < 0.5 * sum(kits.values()):
            continue
        loc = _u32(gd.fields(c).get('XLCN'))
        words = loc_kinds.get(gd.to_global(gd.forms[c][0], loc)) if loc is not None else None
        if gd.names[gd.forms[c][0]] not in _OFFICIAL:
            continue                      # (a Creation Club house (some are Update.esm's forms, the CC file's cell)
                                          # would make the plugin need that CC file)
        # (floors: heights where at least 6 pieces stand, a storey apart; the plains kit's walls are full height, so
        # Breezehome's upstairs is 8 pieces at 320 over 59 at 64)
        bins = collections.Counter(int(r['pos'][2] // 64) * 64 for r in arch)
        levels = []
        for z in sorted(z for z, k in bins.items() if k >= 6):
            if not levels or z - levels[-1] >= 192:
                levels.append(z)
        floors = len(levels)
        outline = []
        for r in arch:
            p = r['pos']
            outline.append([round(p[0]), round(p[1]), round(p[2])])
        doors = [r for r in refs if r['base'] in gd.forms and d(r['base'])[0] == 'DOOR' and r['leads']]
        doors.sort(key=lambda r: not _leads_out(gd, c, r))     # (the front door: the one that leads outside)
        out[kit].append({'cell': gd.key(c), 'edid': gd.edid(c) or gd.key(c), 'words': words or [],
                         'pieces': n, 'floors': max(1, min(floors, 4)), 'outline': outline, 'levels': levels or [0],
                         'entrance': list(doors[0]['pos']) + [doors[0]['rot'][2]] if doors else None,
                         'music': ref_edid(c, 'XCMO'), 'imagespace': ref_edid(c, 'XCIM')})
    return dict(out)


def fits(h, kind):
    """Is this house one to build the kind from? Its location's kind, its name, its look."""
    need = KINDS[kind]['need']
    words = h['words']
    name = h['edid']
    if kind == 'noble':
        return any(w in words for w in need) and not NOT_NOBLE.search(name)
    if NOT_HOME.search(name) or DARK_LOOK.search(h.get('music') or '') or re.search(r'barrow|cave', h.get('imagespace') or '', re.I):
        return False
    if kind == 'farmhouse':
        return 'farm' in name.lower() or (h.get('kit') == 'architecture\\farmhouse\\interior')
    if kind == 'home':
        return any(w in words for w in need) and 'Inn' not in words
    return any(w in words for w in need)


def kits(cat):
    """The kits that have a house of any kind: [{id, label, houses, tiles}], biggest first."""
    out = []
    for k, hs in cat.items():
        good = [h for h in hs if any(fits(dict(h, kit=k), kind) for kind in KINDS)]
        if good:
            out.append({'id': k, 'label': KITS[k], 'houses': len(good), 'tiles': sum(h['pieces'] for h in good)})
    return sorted(out, key=lambda x: -x['houses'])


def choices(cat, kit, kind):
    """The kit's houses of the kind, smallest first."""
    return sorted((h for h in cat.get(kit, []) if fits(dict(h, kit=kit), kind)), key=lambda h: h['pieces'])


def plan(cat, kit, size='medium', kind='home', seed=0):
    """The house to build: one of the kind's houses of the size (a quarter of them each, smallest to largest; the
    nearest size when that quarter is empty), the seed picking which. {source, edid, floors, pieces, outline,
    entrance, others: how many to choose from}."""
    hs = choices(cat, kit, kind)
    if not hs:
        raise ValueError('The game has no %s built from that style of pieces.' % KINDS[kind]['label'].lower())
    q = SIZES.get(size, 1)
    n = len(hs)
    bins = [hs[i * n // 4:(i + 1) * n // 4] for i in range(4)]
    pick_from = bins[q] or next(b for k in sorted(range(4), key=lambda k: abs(k - q)) for b in [bins[k]] if b)
    h = pick_from[seed % len(pick_from)]
    return dict(h, others=len(pick_from))


def pieces(gd, cell, contents=True):
    """What's copied from a game cell into the new house: [{base, p, s, type}]. Architecture, doors (their links
    left: a load door leads nowhere until linked), lights and light effects; with contents, its furniture and things,
    but nothing persistent, linked, enabled by something, owned by a quest's alias, a person, or a key."""
    import viewserve
    c = gd.from_key(cell)
    out = []
    for r in gd.refs(c):
        b = r['base']
        if b not in gd.forms or not r['pos'] or not r['rot']:
            continue
        t, edid, _n, model = gd.describe(b)
        m = survey._norm(model)
        if t in ('NPC_', 'LVLN', 'CREA', 'NAVM', 'KEYM', 'TXST', 'SOUN') or r['type'] != 'REFR':
            continue
        if t == 'IDLM' or (t != 'LIGH' and model and viewserve.S and viewserve.S.is_marker(t, edid, model)):
            continue
        arch = t in ARCH_TYPES and bool(kit_of(model) or m.startswith(survey.ARCH_FOLDERS))
        effect = m.startswith('meshes\\effects\\') or (edid[:2].lower() == 'fx' and t in ARCH_TYPES)
        keep = arch or t == 'DOOR' or t in LIGHT_TYPES or effect
        if not keep and contents and t in CONTENT_TYPES:
            keep = not r['persistent']
            if keep:
                # (scripted or activated by something: a quest's. Enabled by something: a player home's decoration
                # (Breezehome's furniture is enabled by markers when bought) is kept as it stands once bought; what
                # shows only until then (XESP's 'opposite' flag: the crates and junk) is left out. Ownership isn't
                # copied, so owned things stay.)
                _i, f = gd.ref_fields(gd.cell_refs[c][r['ref']]) if r['ref'] in gd.cell_refs.get(c, {}) else (None, {})
                if any(k in f for k in ('XAPR', 'VMAD', 'XLRT')):
                    keep = False
                elif 'XESP' in f and len(f['XESP']) >= 5 and f['XESP'][4] & 1:
                    keep = False
        if keep:
            out.append({'base': gd.key(b), 'p': [round(v, 3) for v in list(r['pos']) + list(r['rot'])],
                        's': r['scale'] or 1.0, 'type': t})
    return out
