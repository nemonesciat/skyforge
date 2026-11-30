"""Light plugins (ESL): whether the active plugin can be one, and compacting its form IDs so it fits, as xEdit's
"Compact FormIDs for ESL" does.

A light plugin loads in the FE xxx space: at most 4096 of them, each with room for 0x1000 form IDs of its own. The
game reads only 0x800-0xFFF of a plugin's own new forms (2048) when the header says 1.70; from header 1.71 (game
1.6.1130 and later) 0x001-0xFFF. Overrides of a master's forms don't count: they keep their master's numbers.

Compacting renumbers the plugin's own forms that sit outside 0x800-0xFFF into the free numbers there (the ones that
are in range keep theirs), and re-points every reference to them inside the plugin: each record's fields (fidmap's
layouts, plus land, navmeshes and the navmesh info map, read here), the groups named after a cell, world or topic,
the header's next form ID, and interior cells moved into the block their new number belongs in. Files named after a
form ID go with them: voice lines (Sound\\Voice\\<plugin>\\<voice>\\..._<form ID>_<n>.wav/.lip/.fuz/.xwm), FaceGen
heads and tints (FaceGeom\\<plugin>\\<form ID>.nif, FaceTint\\<plugin>\\<form ID>.dds) and the SEQ file.

Anything that stores this plugin's form IDs outside it (other plugins made with it as a master, saved games) still
holds the old numbers: compacting is only offered for a plugin no other plugin masters on, and the page says so.
A record Skyforge can't read field by field stops it before anything is written (a guess would break a link)."""
import home
import json
import os
import re
import shutil
import struct
import time

import fidmap
import gamedata
import navmesh
import plugintree
import tes4

LOW, HIGH = 0x800, 0xFFF                    # (header 1.70's range: what compacting fills)
SLOTS = HIGH - LOW + 1
HEADER_171 = 1.71

# record types read here rather than through fidmap (their form IDs sit inside packed data)
_OWN_READERS = ('LAND', 'NAVM', 'NAVI')
_NO_FIDS = ('GMST',)                        # (types with no form IDs in them at all: an editor ID and a value)
# groups whose label is a form ID
_FID_GROUPS = (tes4.G_WORLD_CHILDREN, tes4.G_CELL_CHILDREN, tes4.G_TOPIC_CHILDREN, tes4.G_CELL_PERSISTENT,
               tes4.G_CELL_TEMPORARY, tes4.G_CELL_VWD)
_TYPE_WORDS = {'CELL': 'cell', 'WRLD': 'worldspace'}


class CantCompact(ValueError):
    """Compacting would need something Skyforge can't do safely: nothing was written."""


def light_low(version):
    return 0x001 if version >= HEADER_171 - 0.001 else LOW


def _header(tree):
    """(version, flags, masters, HEDR bytes) of a plugintree.Plugin."""
    version, masters, hedr = 0.0, [], None
    for t, b in tes4.iter_subrecords(tree.header.data()):
        if t == 'HEDR' and len(b) >= 12:
            version, hedr = round(struct.unpack_from('<f', b)[0], 2), b
        elif t == 'MAST':
            masters.append(tes4.zstr(b))
    return version, tree.header.flags, masters, hedr


def _edid(rec):
    try:
        return next((tes4.zstr(b) for t, b in tes4.iter_subrecords(rec.data()) if t == 'EDID'), '')
    except Exception:
        return ''


def check(path, mastered_by=()):
    """What the page shows: {name, light, version, own, out_of_range, fits, can_compact, cells, worlds, unknown,
    mastered_by, reasons, notes}. fits: it can be flagged light as it is. can_compact: compacting would make it fit."""
    name = os.path.basename(path)
    tree = plugintree.Plugin.read(path)
    version, flags, masters, _hedr = _header(tree)
    own_idx = len(masters)
    low = light_low(version)
    ids, cells, worlds, types = set(), [], [], set()
    for rec, _parent, _path in tree.records():
        types.add(rec.tag)
        if rec.formid >> 24 != own_idx:
            continue
        ids.add(rec.formid & 0xFFFFFF)
        if rec.tag == 'CELL':
            cells.append(_edid(rec) or '%06X' % (rec.formid & 0xFFFFFF))
        elif rec.tag == 'WRLD':
            worlds.append(_edid(rec) or '%06X' % (rec.formid & 0xFFFFFF))
    out = sorted(i for i in ids if not low <= i <= HIGH)
    unknown = sorted(t for t in types if t not in fidmap.LAYOUTS and t not in _OWN_READERS and t not in _NO_FIDS)
    reasons, notes = [], []
    if len(ids) > (HIGH - low + 1):
        reasons.append('It adds %d forms of its own; a light plugin holds at most %d.' % (len(ids), HIGH - low + 1))
    elif out and len(ids) > SLOTS:
        reasons.append('It adds %d forms of its own; compacting fits at most %d (0x800-0xFFF).' % (len(ids), SLOTS))
    if out and unknown:
        reasons.append('It has records Skyforge can\'t read field by field yet (%s), so their links to the moved forms '
                       'couldn\'t be re-pointed.' % ', '.join(unknown))
    if out and mastered_by:
        reasons.append('%s use%s it as a master: their links into it would break.'
                       % (', '.join(mastered_by), 's' if len(mastered_by) == 1 else ''))
    below = sum(1 for i in ids if i < LOW)
    if below and low < LOW:
        notes.append('%d of its own form IDs are below 800, which only header 1.71 allows: as a light plugin it needs '
                     'game version 1.6.1130 or later.' % below)
    if cells:
        notes.append('It adds %d cell%s (%s). New cells in a light plugin are a long-standing trouble spot: in game '
                     'versions before 1.6.1130 they can lose what was changed in them, or reset. Many authors keep '
                     'new cells in a full plugin.' % (len(cells), '' if len(cells) == 1 else 's', ', '.join(cells[:6]) +
                                                      (', …' if len(cells) > 6 else '')))
    if worlds:
        notes.append('It adds %d worldspace%s (%s). New worldspaces in a light plugin have the same trouble, worse: '
                     'their cells and land can fail to load. Keep a new worldspace in a full plugin unless you know '
                     'your players are on 1.6.1130 or later.' % (len(worlds), '' if len(worlds) == 1 else 's',
                                                                 ', '.join(worlds[:4])))
    if out and not reasons:                 # (a dry run: every record read and re-pointed, nothing written)
        try:
            compact_tree(tree)
        except CantCompact as e:
            reasons.append("Skyforge can't re-point %s yet, so compacting would break links." % e)
    fits = not out and len(ids) <= HIGH - low + 1
    return {'name': name, 'light': bool(flags & tes4.LIGHT) or name.lower().endswith('.esl'),
            'flagged': bool(flags & tes4.LIGHT), 'esl': name.lower().endswith('.esl'), 'version': version,
            'low': low, 'own': len(ids), 'out_of_range': len(out),
            'out_sample': ['%06X' % i for i in out[:8]], 'fits': fits,
            'can_compact': bool(out) and not reasons, 'cells': len(cells), 'worlds': len(worlds),
            'unknown': unknown, 'mastered_by': list(mastered_by), 'reasons': reasons, 'notes': notes}


# ---------- re-pointing inside records ----------

def _land(fields, fn):
    out = []
    for t, b in fields:
        if t in ('BTXT', 'ATXT') and len(b) >= 4:
            b = fidmap._fids_at(b, (0,), fn)
        elif t == 'VTEX':
            b = fidmap._fids_at(b, range(0, len(b) - 3, 4), fn)
        elif t not in ('DATA', 'VNML', 'VHGT', 'VCLR', 'VTXT'):
            raise CantCompact('the %s field of a LAND record' % t)
        out.append((t, b))
    return out


def _navm(fields, fn):
    out = []
    for t, b in fields:
        if t == 'NVNM':
            d = navmesh.decode(b)
            if navmesh.encode(d) != b:
                raise CantCompact('a navmesh Skyforge doesn\'t read back exactly')
            if d['world']:
                d['world'] = fn(d['world'])
            elif d.get('cell'):
                d['cell'] = fn(d['cell'])
            for l in d['links']:
                l[1] = fn(l[1]) if l[1] else 0
            for x in d['doors']:
                x[2] = fn(x[2]) if x[2] else 0
            b = navmesh.encode(d)
        elif t not in ('EDID',):
            raise CantCompact('the %s field of a NAVM record' % t)
        out.append((t, b))
    return out


def _nvmi(b, fn):
    """One NVMI (a navmesh's entry in the info map) with its form IDs re-pointed; layout as espwrite writes it and
    the game's NAVI has it: navmesh, unknown, centre, preferred, merged [], preferred merges [], doors [(crc, ref)],
    island flag (+ island data), magic, world, then grid y, x outside or the cell inside."""
    b = bytearray(b)
    g = lambda o: struct.pack_into('<I', b, o, fn(struct.unpack_from('<I', b, o)[0]) if struct.unpack_from('<I', b, o)[0] else 0)
    g(0)
    p = 24
    for _ in range(2):                          # (merged, then preferred merges: lists of navmeshes)
        n, = struct.unpack_from('<I', b, p)
        p += 4
        for k in range(n):
            g(p + 4 * k)
        p += 4 * n
    n, = struct.unpack_from('<I', b, p)
    p += 4
    for k in range(n):
        g(p + 8 * k + 4)
    p += 8 * n
    island = b[p]
    p += 1
    if island:
        p += 24
        nt, = struct.unpack_from('<I', b, p)
        p += 4 + 6 * nt
        nv, = struct.unpack_from('<I', b, p)
        p += 4 + 12 * nv
    p += 4                                      # (magic)
    world, = struct.unpack_from('<I', b, p)
    g(p)
    p += 4
    if not world:
        g(p)
    p += 4
    if p != len(b):
        raise CantCompact('a navmesh info entry with a layout Skyforge doesn\'t know')
    return bytes(b)


def _nvpp(b, fn):
    b = bytearray(b)
    g = lambda o: struct.pack_into('<I', b, o, fn(struct.unpack_from('<I', b, o)[0]) if struct.unpack_from('<I', b, o)[0] else 0)
    p = 0
    n, = struct.unpack_from('<I', b, p)
    p += 4
    for _ in range(n):
        k, = struct.unpack_from('<I', b, p)
        p += 4
        for j in range(k):
            g(p + 4 * j)
        p += 4 * k
    m, = struct.unpack_from('<I', b, p)
    p += 4
    for j in range(m):
        g(p + 8 * j)
    p += 8 * m
    if p != len(b):
        raise CantCompact('the navmesh info\'s preferred paths with a layout Skyforge doesn\'t know')
    return bytes(b)


def _navi(fields, fn):
    out = []
    for t, b in fields:
        if t == 'NVMI':
            b = _nvmi(b, fn)
        elif t == 'NVPP':
            b = _nvpp(b, fn)
        elif t == 'NVSI':
            b = fidmap._fids_at(b, range(0, len(b) - 3, 4), fn)
        elif t != 'NVER':
            raise CantCompact('the %s field of the navmesh info map' % t)
        out.append((t, b))
    return out


def _fields(rec, fn):
    """The record's subrecord bytes with fn applied to every form ID in it."""
    data = rec.data()
    fields = list(tes4.iter_subrecords(data))
    if rec.tag == 'LAND':
        fields = _land(fields, fn)
    elif rec.tag == 'NAVM':
        fields = _navm(fields, fn)
    elif rec.tag == 'NAVI':
        fields = _navi(fields, fn)
    elif rec.tag in _NO_FIDS:
        pass
    else:
        try:
            fields = [(t, fidmap.field(rec.tag, t, b, fn)) for t, b in fields]
        except fidmap.Unknown as e:
            raise CantCompact(str(e))
        except (struct.error, ValueError, IndexError) as e:
            raise CantCompact('a %s record Skyforge couldn\'t read (%s)' % (rec.tag, e))
    return data, fidmap.encode(fields)


# ---------- compacting ----------

def plan(tree):
    """{old object ID: new} for the plugin's own forms outside 0x800-0xFFF (in their order), filling the free numbers."""
    _v, _f, masters, _h = _header(tree)
    own_idx = len(masters)
    ids = sorted({r.formid & 0xFFFFFF for r, _p, _g in tree.records() if r.formid >> 24 == own_idx})
    keep = {i for i in ids if LOW <= i <= HIGH}
    move = [i for i in ids if i not in keep]
    if len(ids) > SLOTS:
        raise CantCompact('It adds %d forms of its own; a light plugin holds at most %d.' % (len(ids), SLOTS))
    free = (n for n in range(LOW, HIGH + 1) if n not in keep)
    return {old: next(free) for old in move}


def _reblock_interiors(tree, moved_cells):
    """Interior cells sit in block (object ID % 10) and sub-block ((object ID // 10) % 10): the cells whose number
    changed are moved, with the group of things in them, into the ones their new number belongs in."""
    top = next((g for g in tree.tops if g.gtype == tes4.G_TOP and g.label == plugintree.type_label('CELL')), None)
    if top is None or not moved_cells:
        return
    blocks = [g for g in top.kids if g.__class__ is plugintree.Group and g.gtype == tes4.G_INT_BLOCK]
    if not blocks:
        return
    tail = blocks[0].tail
    pairs = []                                  # (cell rec, its children group or None) in file order
    for b in blocks:
        for s in b.kids:
            if s.__class__ is not plugintree.Group:
                raise CantCompact('an interior cell block with a record straight in it')
            kids = s.kids
            n = 0
            while n < len(kids):
                k = kids[n]
                if k.__class__ is plugintree.Group:
                    raise CantCompact('an interior cell sub-block with a group before its cell')
                ch = kids[n + 1] if n + 1 < len(kids) and kids[n + 1].__class__ is plugintree.Group else None
                pairs.append((k, ch))
                n += 2 if ch is not None else 1
    by = {}
    for rec, ch in pairs:
        obj = rec.formid & 0xFFFFFF
        by.setdefault((obj % 10, (obj // 10) % 10), []).append((rec, ch))
    old_tails = {(b.label, s.label): s.tail for b in blocks for s in b.kids}
    new_blocks = []
    for bn in sorted({k[0] for k in by}):
        bg = plugintree.Group(bn, tes4.G_INT_BLOCK, next((b.tail for b in blocks if b.label == bn), tail), [])
        for sn in sorted(k[1] for k in by if k[0] == bn):
            sg = plugintree.Group(sn, tes4.G_INT_SUBBLOCK, old_tails.get((bn, sn), tail), [])
            for rec, ch in by[(bn, sn)]:
                sg.kids.append(rec)
                if ch is not None:
                    sg.kids.append(ch)
            bg.kids.append(sg)
        new_blocks.append(bg)
    others = [k for k in top.kids if not (k.__class__ is plugintree.Group and k.gtype == tes4.G_INT_BLOCK)]
    top.kids = new_blocks + others


def compact_tree(tree):
    """Renumber in place; returns {old object ID: new}. Nothing in the tree changes if it raises."""
    _v, _f, masters, hedr = _header(tree)
    own_idx = len(masters)
    mp = plan(tree)
    if not mp:
        return mp
    own = own_idx << 24

    def fn(v):
        if v >> 24 == own_idx and (v & 0xFFFFFF) in mp:
            return own | mp[v & 0xFFFFFF]
        return v
    # (everything worked out first, applied only when every record read)
    changes = []
    moved_cells = False
    for rec, _parent, path in tree.records():
        old, new = _fields(rec, fn)
        nf = fn(rec.formid)
        if new != old or nf != rec.formid:
            changes.append((rec, new if new != old else None, nf))
            if rec.tag == 'CELL' and nf != rec.formid and any(g.gtype == tes4.G_INT_SUBBLOCK for g in path):
                moved_cells = True
    for rec, data, nf in changes:
        rec.formid = nf
        if data is not None:
            if rec.flags & tes4.COMPRESSED:
                rec.set_packed(data)
            else:
                rec.set_data(data)
    for g in tree.groups():
        if g.gtype in _FID_GROUPS:
            g.label = fn(g.label)
    _reblock_interiors(tree, moved_cells)
    # (the header's next form ID: one past the highest own number now)
    if hedr is not None:
        top_id = max([r.formid & 0xFFFFFF for r, _p, _g in tree.records() if r.formid >> 24 == own_idx] or [LOW - 1])
        h = bytearray(hedr)
        struct.pack_into('<I', h, 8, max(top_id + 1, LOW))
        fields = [(t, bytes(h) if t == 'HEDR' else b) for t, b in tes4.iter_subrecords(tree.header.data())]
        tree.header.set_data(fidmap.encode(fields))
    return mp


_VOICE = re.compile(r'^(.*_)([0-9A-Fa-f]{8})(_\d+\.(?:wav|lip|fuz|xwm))$', re.I)
_FACE = re.compile(r'^([0-9A-Fa-f]{8})(\.(?:nif|dds|tri))$', re.I)


def _rename_all(pairs):
    """Rename [(old path, new path)] even when a new name is another's old one (through a temporary name first)."""
    tmp = []
    for n, (a, b) in enumerate(pairs):
        t = a + '.skyforge-compact-%d' % n
        home.replace(a, t)
        tmp.append((t, b))
    for t, b in tmp:
        os.makedirs(os.path.dirname(b), exist_ok=True)
        home.replace(t, b)


def _asset_renames(folder, name, mp):
    """[(old, new)] for the voice and FaceGen files beside the plugin named after a moved form."""
    out = []
    voice = os.path.join(folder, 'Sound', 'Voice', name)
    if os.path.isdir(voice):
        for root, _dirs, files in os.walk(voice):
            for f in files:
                m = _VOICE.match(f)
                if m and (int(m.group(2), 16) & 0xFFFFFF) in mp:
                    new = '%s%08X%s' % (m.group(1), mp[int(m.group(2), 16) & 0xFFFFFF], m.group(3))
                    out.append((os.path.join(root, f), os.path.join(root, new)))
    for sub in (('Meshes', 'Actors', 'Character', 'FaceGenData', 'FaceGeom'),
                ('Textures', 'Actors', 'Character', 'FaceGenData', 'FaceTint')):
        d = os.path.join(folder, *sub, name)
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            m = _FACE.match(f)
            if m and (int(m.group(1), 16) & 0xFFFFFF) in mp:
                out.append((os.path.join(d, f), os.path.join(d, '%08X%s' % (mp[int(m.group(1), 16) & 0xFFFFFF], m.group(2)))))
    return out


def _fix_made_list(path, renames):
    """Skyforge's lists of files it made itself (cache/voice-made.json, facegen-made.json) follow the renames."""
    try:
        made = json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        return
    low = {a.lower(): b.lower() for a, b in renames}
    new = [low.get(x, x) for x in made]
    if new != made:
        with open(path, 'w') as f:
            json.dump(sorted(set(new)), f)


def compact_file(path, backups, cache_dir=None):
    """Compact the plugin at path where it is: the old one copied into backups first, its SEQ file and the voice and
    FaceGen files beside it renamed to match. {moved, backup, renamed, seq, map: {old hex: new hex}}."""
    tree = plugintree.Plugin.read(path)
    before = sum(1 for _r in tree.records())
    mp = compact_tree(tree)
    if not mp:
        return {'moved': 0, 'backup': None, 'renamed': 0, 'seq': None, 'map': {}}
    _v, _f, masters, _h = _header(tree)
    own_idx = len(masters)
    name = os.path.basename(path)
    folder = os.path.dirname(path)
    renames = _asset_renames(folder, name, mp)
    tmp = path + '.skyforge-tmp'
    with open(tmp, 'wb') as f:
        for chunk in tree.chunks():
            f.write(chunk)
    try:                                    # (read back before it takes the old one's place, as Save does)
        p = tes4.PluginFile(tmp)
        try:
            got = 0
            for rec, _g in p.walk():
                p.data(rec)
                got += 1
        finally:
            p.close()
        if got != before:
            raise CantCompact('the compacted plugin read back with %d records instead of %d' % (got, before))
    except Exception:
        os.remove(tmp)
        raise
    os.makedirs(backups, exist_ok=True)
    stem, ext = os.path.splitext(name)
    stamp = time.strftime('%Y-%m-%d %H%M%S')
    backup = os.path.join(backups, '%s %s before compacting%s' % (stem, stamp, ext))
    shutil.copy2(path, backup)
    home.replace(tmp, path)
    # SEQ: the start-game quests' form IDs, as this plugin numbers them
    seq = os.path.join(folder, 'SEQ', gamedata.seq_name(name))        # (cut at the first dot, as the game reads it)
    seq_done = None
    if os.path.isfile(seq):
        raw = open(seq, 'rb').read()
        ids = list(struct.unpack('<%dI' % (len(raw) // 4), raw[:len(raw) // 4 * 4]))
        fixed = [(own_idx << 24) | mp[i & 0xFFFFFF] if i >> 24 == own_idx and (i & 0xFFFFFF) in mp else i for i in ids]
        if fixed != ids:
            shutil.copy2(seq, os.path.join(backups, '%s %s before compacting.seq' % (stem, stamp)))
            with open(seq, 'wb') as f:
                f.write(struct.pack('<%dI' % len(fixed), *fixed) + raw[len(raw) // 4 * 4:])
            seq_done = seq
    if renames:
        _rename_all(renames)
        if cache_dir:
            for lst in ('voice-made.json', 'facegen-made.json'):
                _fix_made_list(os.path.join(cache_dir, lst), renames)
    return {'moved': len(mp), 'backup': backup, 'renamed': len(renames), 'seq': seq_done,
            'map': {'%06X' % a: '%06X' % b for a, b in mp.items()}}


def set_light(path, on, backups):
    """Set or clear the header's light flag (0x200) in place, the old file kept in backups. Clearing it on an .esl
    does nothing the game honours (the extension makes it light), so that's refused."""
    name = os.path.basename(path)
    if not on and name.lower().endswith('.esl'):
        raise CantCompact('%s is light by its .esl extension: only renaming it to .esp makes it full.' % name)
    with open(path, 'rb') as f:
        data = bytearray(f.read())
    if data[:4] != b'TES4':
        raise CantCompact('%s isn\'t a Skyrim plugin.' % name)
    flags, = struct.unpack_from('<I', data, 8)
    new = (flags | tes4.LIGHT) if on else (flags & ~tes4.LIGHT)
    if new == flags:
        return {'changed': False, 'backup': None}
    struct.pack_into('<I', data, 8, new)
    os.makedirs(backups, exist_ok=True)
    stem, ext = os.path.splitext(name)
    backup = os.path.join(backups, '%s %s%s' % (stem, time.strftime('%Y-%m-%d %H%M%S'), ext))
    shutil.copy2(path, backup)
    tmp = path + '.skyforge-tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    home.replace(tmp, path)
    return {'changed': True, 'backup': backup}
