"""Use info: who points at a record (or a placed reference), over the whole load order.

The Creation Kit's Use Info lists every form whose fields hold a form's ID. Skyforge builds that index once after a
load, in the background (`start(gd)`), from what fidmap already knows about where form IDs sit in a record
(fidmap.LAYOUTS: placed references, cells, worldspaces, and every type schema.FIDS covers, conditions and scripts'
properties among them). Only the winning version of each form counts, as the game would load it.

The index keeps users only, compactly ({target: user} or {target: array of users}); which field names the target
is worked out again when asked, for the few users shown.

Read only: the server lays the unsaved edits over it when it answers (server_usage.py)."""
import struct
import threading
import time
from array import array

import fidmap
import gamedata
import tes4

# Types with form IDs fidmap doesn't copy (it never needs to), read here only (after UESP's record pages): static
# collections' statics, idles' parents and conditions, relationships' two people, load screens' statics and
# conditions, head parts' extra parts, texture set, colour and races list, idle markers' idles, landscape textures'
# texture set, material and grasses, music types' tracks, sound descriptors' conditions.
EXTRA = {
    'SCOL': {'ONAM': (0,)},
    'IDLE': {'CTDA': 'ctda', 'ANAM': (0, 4)},
    'RELA': {'DATA': (0, 4)},
    'LSCR': {'CTDA': 'ctda', 'NNAM': (0,)},
    'HDPT': {'HNAM': (0,), 'TNAM': (0,), 'CNAM': (0,), 'RNAM': (0,)},
    'IDLM': {'IDLA': 'array'},
    'LTEX': {'TNAM': (0,), 'MNAM': (0,), 'GNAM': (0,)},
    'MUSC': {'TNAM': 'array'},
    'SNDR': {'CTDA': 'ctda'},
}


def read_field(rtype, tag, b, fn, spec):
    """Pass every form ID of one field through fn (fidmap's reading, or the few EXTRA layouts read here)."""
    if type(spec) is tuple and spec and type(spec[0]) is int:
        for o in spec:
            if o + 4 <= len(b):
                v = struct.unpack_from('<I', b, o)[0]
                if v:
                    fn(v)
        return
    if rtype in fidmap.LAYOUTS:
        fidmap.field(rtype, tag, b, fn)
    elif spec == 'ctda':
        fidmap._schema._ctda(b, fn)
    elif spec == 'array':
        fidmap._fids_at(b, range(0, len(b) - 3, 4), fn)


def layout_of(rtype):
    return fidmap.LAYOUTS.get(rtype) or EXTRA.get(rtype)


_BAD = (fidmap.Unknown, struct.error, ValueError, IndexError, KeyError, TypeError, AttributeError)


def naming(rtype, fields, is_target):
    """The tags of fields ([(tag, bytes)]) with a form ID that is_target(raw value) says yes to, each once."""
    layout = layout_of(rtype) or {}
    out = []
    for tag, b in fields:
        spec = layout.get(tag)
        if spec is None or spec == 'lstring' or tag in out:
            continue
        hit = []

        def collect(v):
            if v and is_target(v):
                hit.append(1)
            return v
        try:
            read_field(rtype, tag, b, collect, spec)
        except _BAD:
            continue
        if hit:
            out.append(tag)
    return out

# What a field means, for the list ('leveled list entry', …): by (type, tag) where a tag means different things,
# else by tag; others show their tag.
FIELD_WORDS = {
    'NAME': 'placed', 'LVLO': 'leveled list entry', 'CNTO': 'contents', 'CTDA': 'condition', 'VMAD': 'script property',
    'KWDA': 'keyword', 'XLKR': 'linked reference', 'XESP': 'enable parent', 'XTEL': 'door link', 'XOWN': 'owner',
    'EITM': 'enchantment', 'EFID': 'effect', 'SPLO': 'spell', 'LNAM': 'form list entry', 'XLCN': 'location',
    'PKID': 'package', 'DOFT': 'outfit', 'SOFT': 'sleeping outfit', 'RNAM': 'race', 'ONAM': 'piece', 'TPLT': 'template',
    'ZNAM': 'combat style', 'ETYP': 'equip slot', 'YNAM': 'pick-up sound', 'XEZN': 'encounter zone',
    'LTMP': 'lighting template', 'SNAM': 'faction', 'INAM': 'item', 'ALFR': 'alias (forced)', 'ALUA': 'alias (unique)',
    'ALCO': 'alias (created)', 'PRKR': 'perk', 'VTCK': 'voice', 'HCLF': 'hair colour', 'WNAM': 'skin', 'QSTA': 'objective',
    'QNAM': 'quest', 'PNAM': 'parent'}
FIELD_WORDS_BY = {
    ('COBJ', 'CNAM'): 'made item', ('COBJ', 'BNAM'): 'workbench', ('WEAP', 'CNAM'): 'template', ('ARMO', 'TNAM'): 'template',
    ('NPC_', 'CNAM'): 'class', ('NPC_', 'INAM'): 'death item', ('ARMO', 'MODL'): 'armor addon', ('ARMO', 'RNAM'): 'race',
    ('NPC_', 'SNAM'): 'faction', ('INFO', 'TPIC'): 'topic', ('CONT', 'SNAM'): 'open sound', ('DOOR', 'SNAM'): 'open sound'}


def word(rtype, tag):
    return FIELD_WORDS_BY.get((rtype, tag)) or FIELD_WORDS.get(tag, tag)


class Index:
    """{target global form ID: user global form ID, or array('I') of them}, for one GameData."""

    def __init__(self, gd):
        self.gd = gd
        self.users = {}
        self.done = False
        self.error = ''
        self.records = 0            # (how many were read so far, for the busy line)
        self.total = len(gd.forms)
        self.seconds = 0.0
        self.edges = 0
        self.bytes = 0

    def of(self, target):
        u = self.users.get(target)
        if u is None:
            return []
        return [u] if isinstance(u, int) else list(u)

    def build(self):
        gd = self.gd
        forms = gd.forms
        users = self.users
        layouts = fidmap.LAYOUTS
        extra = EXTRA
        read = read_field
        t0 = time.time()
        # (records grouped by the file that wins them, so each file's table is looked up once)
        by_file = {}
        for fid, (i, rec) in forms.items():
            by_file.setdefault(i, []).append((fid, rec))
        n = 0
        edges = 0
        unpack = struct.unpack_from
        for i, recs in by_file.items():
            p = gd.plugins[i]
            tab = gd._table(i)
            for fid, rec in recs:
                n += 1
                if not n & 0x3FFF:
                    self.records = n
                rtype = rec.tag
                layout = layouts.get(rtype) or extra.get(rtype)
                if layout is None or rec.flags & tes4.DELETED:
                    continue
                try:
                    data = p.data(rec)
                except (ValueError, OSError):
                    continue
                got = set()
                add = got.add

                def collect(v):
                    if v:
                        add(v)
                    return v
                for tag, b in tes4.iter_subrecords(data):
                    spec = layout.get(tag)
                    if spec is None or spec == 'lstring':
                        continue
                    if type(spec) is tuple and spec and type(spec[0]) is int:
                        for o in spec:
                            if o + 4 <= len(b):
                                v = unpack('<I', b, o)[0]
                                if v:
                                    add(v)
                        continue
                    try:
                        read(rtype, tag, b, collect, spec)
                    except _BAD:
                        pass
                for v in got:
                    g = tab[v >> 24] | (v & 0xFFFFFF)
                    if g == fid or g not in forms:
                        continue
                    u = users.get(g)
                    if u is None:
                        users[g] = fid
                    elif type(u) is int:
                        users[g] = array('I', (u, fid))
                    else:
                        u.append(fid)
                    edges += 1
        self.records = n
        self.edges = edges
        self.seconds = time.time() - t0
        self.bytes = _size(users)
        self.done = True


def _size(users):
    """About how much memory the index holds (the dict, its keys and the arrays)."""
    import sys
    total = sys.getsizeof(users)
    for k, u in users.items():
        total += 28 + (28 if type(u) is int else sys.getsizeof(u))
    return total


def fields_naming(gd, fid, target):
    """The fields of a record of the load order that hold `target` (a global form ID): their tags, each once."""
    i, rec = gd.forms[fid]
    tab = gd._table(i)
    return naming(rec.tag, tes4.iter_subrecords(gd.plugins[i].data(rec)),
                  lambda v: tab[v >> 24] | (v & 0xFFFFFF) == target)


# ---------- one index a load, built in the background ----------

_current = {'index': None}
_lock = threading.Lock()


def start(gd):
    """Build the index for this GameData in a thread of its own (the last load's is dropped)."""
    idx = Index(gd)
    with _lock:
        _current['index'] = idx

    def run():
        try:
            idx.build()
        except Exception as e:          # (a file closed under it by Save: the reload builds a new one)
            idx.error = str(e) or type(e).__name__
            idx.done = True
    threading.Thread(target=run, name='use-info', daemon=True).start()
    return idx


def current(gd):
    """The index for this GameData, or None when it was never started for it."""
    idx = _current['index']
    return idx if idx is not None and idx.gd is gd else None


def status(gd):
    idx = current(gd)
    if idx is None:
        return {'state': 'none'}
    if idx.error:
        return {'state': 'error', 'error': idx.error}
    if not idx.done:
        return {'state': 'building', 'read': idx.records, 'total': idx.total}
    return {'state': 'ready', 'seconds': round(idx.seconds, 1), 'edges': idx.edges, 'targets': len(idx.users),
            'mb': round(idx.bytes / 1048576, 1)}


def is_ref(gd, fid):
    e = gd.forms.get(fid)
    return e is not None and e[1].tag in gamedata.REF_TYPES
