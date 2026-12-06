"""FaceGen for characters, as the Creation Kit's Export FaceGen (Ctrl+F4) makes it: the head mesh the game draws
(meshes\\actors\\character\\facegendata\\facegeom\\<plugin that made the form>\\<form ID>.nif) and its face tint
(textures\\...\\facetint\\<plugin>\\<form ID>.dds). Without them a character whose race, sex, head parts, hair colour
or face changed keeps the old baked head in game (eyes and teeth that don't fit, a face of another colour).

Measured from the game's own files (28 Nov 2026; nifwrite.py says how the mesh is laid out):
- The head parts: the race's defaults for the sex (RACE head data after NAM0: MNAM / FNAM, then INDX + HEAD), each
  type (HDPT PNAM: 0 misc, 1 face, 2 eyes, 3 hair, 4 facial hair, 5 scar, 6 brows) replaced by the character's own
  PNAM of that type; each part's extra parts (HNAM) come along. Parts without a mesh (scars) draw nothing.
- Each part's shapes are its mesh's, renamed to the part's editor ID, its positions morphed (BSDynamicTriShape keeps
  them in its own array; the skin partition holds no positions): the race morph (NAM0 0's .tri: the morph named for
  the race) at 1, 'SkinnyMorph' of the expressions .tri (NAM0 1) at 1 - weight (NAM7) / 100 (the neck fits the
  body), then the chargen morphs (NAM0 2's .tri): NAMA presets (nose, -, eyes, lips: 'NoseType<n>',
  'EyesType<n>', 'LipType<n>') at 1 and NAM9's sliders, each a pair (the first morph for a negative value, the second
  for a positive one). Lydia's head fits the game's baked one to 0.008 units with these, her eyes to 1e-6.
- Texture sets: a part's TNAM (TXST) always gives its diffuse (TX00, slot 0), and (not for eyes) its other textures
  (TX01 normal 1, TX02 mask 5, TX03 glow 2, TX04 height 3, TX05 environment 4, TX06 6, TX07 7) where the mesh names
  another file. The face takes the race's default set (DFTM / DFTF: a complexion), then the character's FTST over it:
  each always gives normal, skin and detail (TX01 slot 1, TX03 slot 2, TX04 slot 3), its others where the mesh
  differs; slot 6 names the tint: 'data\\Textures\\...\\FaceTint\\<plugin>\\<id>.dds'. Paths go in as the TXST has them.
- Each shape keeps its part's bounding sphere, morphed or not (so do the game's: Lydia's eyes carry it exactly).
- Hair colour: every hair-tint shader (type 6: hair, hairline, brows) gets HCLF's colour (CLFM CNAM) x 2 / 255; every
  skin-tint shader (type 5: scars) the skin colour (QNAM). With no HCLF the race's for the sex (RACE HCLF male,
  female: Hathrasil 01339C's HairColor09DarkBrown), with neither black (the Dremora): 1,501 of the game's heads, all
  agree (hair_color).
- The tint: the character's tint layers (TINI = the race's layer index, TINC colour, TINV 0-100) laid in order over
  its skin colour (QNAM), each where the race's mask for it shows (mask x TINV / 100). Lydia's baked tint agrees within a
  few levels; written 256 across (the game's are 512), DXT1 with mipmaps.

Checked over 80 of Skyrim.esm's characters with Update and the DLC loaded: every one gets the baked head's shapes;
vertices within 0.004 (median), 0.036 (90%), 0.37 units at most.

Not done (yet): normals and tangents stay the part's own (morphed shapes light as the unmorphed one did), the race's
morph presets (MPAV), 'VampireMorph', BSTriShape parts kept as they are, characters taking their traits from a template."""
import os
import struct

import dds
import nifwrite
import tes4

FACEGEOM = 'Meshes\\Actors\\Character\\FaceGenData\\FaceGeom\\%s\\%08X.nif'
FACETINT = 'Textures\\Actors\\Character\\FaceGenData\\FaceTint\\%s\\%08X.dds'


# ---------- a face's sculpting, kept once it's saved ----------
# The Face window's brush strokes live beside the record's unsaved changes ('_sculpt') and are baked into the head at
# Save; the changes are then cleared. A later Save that makes the head again (a head part, the weight, a flag of the
# character's own) made it without them: the sculpting was lost (the save-twice sweep, 5 Dec 2026). So Save keeps each
# face's sculpting here, by its head's path, and uses it whenever the edits don't say otherwise.
def _sculpts_file():
    import home
    return os.path.join(home.HOME, 'cache', 'sculpts.json')


def kept_sculpt(rel):
    """The sculpting last saved with this head (FACEGEOM path), or None."""
    import json
    try:
        return json.load(open(_sculpts_file(), encoding='utf-8')).get(rel.lower())
    except (OSError, ValueError):
        return None


def keep_sculpt(rel, sculpt):
    """Remember (or, with None, forget) the sculpting saved with this head."""
    import json
    import home
    try:
        kept = json.load(open(_sculpts_file(), encoding='utf-8'))
    except (OSError, ValueError):
        kept = {}
    if sculpt:
        kept[rel.lower()] = sculpt
    elif rel.lower() in kept:
        kept.pop(rel.lower())
    else:
        return
    os.makedirs(os.path.dirname(_sculpts_file()), exist_ok=True)
    home.write_json(_sculpts_file(), kept, 0)
TINT_REF = 'data\\Textures\\Actors\\Character\\FaceGenData\\FaceTint\\%s\\%08X.dds'   # (how the CK names it in the mesh)
# (NAM7, weight: the expressions' SkinnyMorph is laid on at 1 - weight / 100, so a new weight is a new head; '_sculpt':
# the Face window's brush strokes, kept beside the record and baked in only here)
LOOK = {'RNAM', 'PNAM', 'HCLF', 'NAM9', 'NAMA', 'FTST', 'QNAM', 'TINI', 'TINC', 'TINV', 'TIAS', 'NAM7', '_sculpt'}
FEMALE = 0x1
USE_TRAITS = 0x1
TYPE_FACE = 1
TYPE_EYES = 2
HAIR_TINT = 6
TINT_SIZE = 256
# NAM9's sliders: (morph for a negative value, for a positive one); every sign learnt by fitting the game's baked heads
# (Lydia 0A2C8E, 01336B, 039D51: least squares over all chargen morphs gives back these, at the NPC's values)
SLIDERS = [('NoseShort', 'NoseLong'), ('NoseDown', 'NoseUp'), ('JawUp', 'JawDown'), ('JawNarrow', 'JawWide'),
           ('JawBack', 'JawForward'), ('CheeksDown', 'CheeksUp'), ('CheeksIn', 'CheeksOut'),
           ('EyesMoveDown', 'EyesMoveUp'), ('EyesMoveIn', 'EyesMoveOut'), ('BrowDown', 'BrowUp'), ('BrowIn', 'BrowOut'),
           ('BrowBack', 'BrowForward'), ('LipMoveDown', 'LipMoveUp'), ('LipMoveIn', 'LipMoveOut'),
           ('ChinThin', 'ChinWide'), ('ChinMoveUp', 'ChinMoveDown'), ('Overbite', 'Underbite'),
           ('EyesBack', 'EyesForward')]
PRESETS = ('NoseType%d', None, 'EyesType%d', 'LipType%d')
TXST_SLOT = {'TX00': 0, 'TX01': 1, 'TX02': 5, 'TX03': 2, 'TX04': 3, 'TX05': 4, 'TX06': 6, 'TX07': 7}
PART_SLOTS = (0,)                   # (what a part's TNAM always sets: the rest only where the mesh has another file)
FACE_SLOTS = (1, 2, 3)              # (what the face's set always sets)
SKIN_TINT = 5


class FaceGenError(Exception):
    pass


class Source:
    """What a head is made from, every form ID global (the load order's numbering). own(fid) -> (tag, subs, fn) or
    None is asked first: the plugin being saved, whose records may be newer than the load order's."""

    def __init__(self, gd, own=None):
        self.gd, self.own = gd, own
        self.masks = {}                 # (tint mask path, size) -> its red channel at that size: a race's masks repeat

    def get(self, fid):
        """(tag, [(field, bytes)], fn: a form ID as that record holds it -> global), or (None, [], None)."""
        if not fid:
            return None, [], None
        if self.own:
            got = self.own(fid)
            if got:
                return got
        hit = self.gd.forms.get(fid)
        if not hit:
            return None, [], None
        i, rec = hit
        try:
            data = self.gd.plugins[i].data(rec)
        except ValueError:                  # (the file being saved over, let go of already: Save closes it first)
            return None, [], None
        return rec.tag, list(tes4.iter_subrecords(data)), (lambda v, i=i: self.gd.to_global(i, v) if v else 0)

    def read(self, rel):
        return self.gd.read_file(rel)


def _u32(b, off=0):
    return struct.unpack_from('<I', b, off)[0] if b and len(b) >= off + 4 else 0


def _first(subs, tag):
    return next((b for t, b in subs if t == tag), None)


def _path(b):
    return tes4.zstr(b).replace('/', '\\') if b else ''


def looks_changed(changes, old_acbs=None):
    """Whether record changes (edits.records' {path: value}) touch what the face is made from."""
    for k, v in changes.items():
        tag = k.split('.')[0].lstrip('~')
        if tag in LOOK:
            return True
        if k == 'ACBS.flags':
            if old_acbs is None:
                return True                 # (what it was isn't known here: make the face to be sure)
            try:
                if (int(v) ^ _u32(old_acbs)) & FEMALE:
                    return True
            except (TypeError, ValueError):
                return True
    return False


# ---------- what the character is ----------

def _race_head(src, race, female):
    """(default head parts, default face TXST, {tint index: mask path}) of a race for a sex: its head data's MNAM or
    FNAM section (after the NAM0 that starts the head data)."""
    tag, subs, fn = src.get(race)
    if tag != 'RACE':
        raise FaceGenError('its race isn\'t loaded')
    want = 'FNAM' if female else 'MNAM'
    section, parts, face, masks, cur = None, [], 0, {}, None
    for t, b in subs:
        if t == 'NAM0':
            section = 'head'
        elif section and t in ('MNAM', 'FNAM'):
            section = t
        elif section == want:
            if t == 'HEAD':
                parts.append(fn(_u32(b)))
            elif t in ('DFTM', 'DFTF'):
                face = fn(_u32(b))
            elif t == 'TINI':
                cur = struct.unpack_from('<H', b)[0]
            elif t == 'TINT':
                masks[cur] = _path(b)
    return parts, face, masks


def _race_names(src, race):
    """The race's editor ID, then its morph race's (NAM8, a vampire race's living one): the morph to look for."""
    tag, subs, fn = src.get(race)
    names = [tes4.zstr(_first(subs, 'EDID') or b'')]
    nam8 = _first(subs, 'NAM8')
    if nam8:
        names.append(tes4.zstr(_first(src.get(fn(_u32(nam8)))[1], 'EDID') or b''))
    return [n for n in names if n]


def head_parts(src, race, female, own_parts):
    """The head parts drawn, in order: the race's defaults with each type the character has replaced by its own,
    each followed by its extra parts. [(form ID, edid, subs, fn)]."""
    defaults = _race_head(src, race, female)[0]

    def info(fid):
        tag, subs, fn = src.get(fid)
        if tag != 'HDPT':
            return None
        return fid, tes4.zstr(_first(subs, 'EDID') or b''), subs, fn, _u32(_first(subs, 'PNAM'))
    own = [x for x in (info(f) for f in own_parts) if x]
    types = {x[4] for x in own}
    chosen = [x for x in (info(f) for f in defaults) if x and x[4] not in types] + own
    out, seen = [], set()

    def add(x, depth=0):
        if x is None or x[0] in seen or depth > 4:
            return
        seen.add(x[0])
        out.append(x[:4])
        for t, b in x[2]:
            if t == 'HNAM':
                add(info(x[3](_u32(b))), depth + 1)
    for x in chosen:
        add(x)
    return out


# ---------- morphs ----------

def read_tri(data):
    """A FaceGen .tri (FRTRI003): (vertex count, {morph name: [dx, dy, dz, ...]}). Laid out as the game's own: a
    64-byte header, vertices, faces, UVs and their faces when flags & 1, then each morph (name, scale, int16 x3 a
    vertex); every one of the game's head .tri read here ends exactly at its end."""
    if data[:8] != b'FRTRI003':
        raise FaceGenError('not a FaceGen .tri')
    nv, nf, nq, _a, _b, nuv, flags, nm, _nmm, nadd = struct.unpack_from('<10I', data, 8)
    p = 64 + 12 * (nv + nadd) + 12 * nf + 16 * nq
    if flags & 1:
        p += 8 * nuv + 12 * nf + 16 * nq
    morphs = {}
    for _ in range(nm):
        ln = _u32(data, p)
        name = data[p + 4:p + 4 + ln].rstrip(b'\0').decode('ascii', 'replace')
        p += 4 + ln
        scale = struct.unpack_from('<f', data, p)[0]
        p += 4
        morphs[name] = (scale, struct.unpack_from('<%dh' % (3 * nv), data, p))
        p += 6 * nv
    return nv, morphs


def _morphs_for(src, subs, fn, race_names, nam9, nama, skinny, cache):
    """[(tri morphs, name, weight)] for one head part: race morph, thinness, presets, sliders."""
    out = []
    for n, (t, b) in enumerate(subs):
        if t != 'NAM0' or n + 1 >= len(subs) or subs[n + 1][0] != 'NAM1':
            continue
        kind, tri = _u32(b), _path(subs[n + 1][1])
        if kind not in (0, 1, 2) or not tri:
            continue
        key = tri.lower()
        if key not in cache:
            try:
                cache[key] = read_tri(src.read('meshes\\' + tri))
            except (FileNotFoundError, FaceGenError, struct.error):
                cache[key] = None
        got = cache[key]
        if not got:
            continue
        if kind == 0:
            name = next((r for r in race_names if r in got[1]), None)
            if name:
                out.append((got, name, 1.0))
            continue
        if kind == 1:
            if skinny > 0 and 'SkinnyMorph' in got[1]:
                out.append((got, 'SkinnyMorph', skinny))
            continue
        for slot, fmt in enumerate(PRESETS):
            if fmt and slot < len(nama) and nama[slot] >= 0 and (fmt % nama[slot]) in got[1]:
                out.append((got, fmt % nama[slot], 1.0))
        for slot, (neg, pos) in enumerate(SLIDERS):
            v = nam9[slot] if slot < len(nam9) else 0.0
            if v and abs(v) <= 10 and (pos if v > 0 else neg) in got[1]:
                out.append((got, pos if v > 0 else neg, abs(v)))
    return out


def hair_color(src, hclf, race, female):
    """The hair tint (0-2) the CK bakes: the character's colour form (CLFM CNAM x 2 / 255), else its race's for the
    sex, else black; None when the colour form can't be read (the mesh's own colour stays)."""
    if not hclf:
        _tag, rsubs, rfn = src.get(race)
        b = _first(rsubs, 'HCLF')
        hclf = rfn(_u32(b, 4 if female else 0)) if rfn and b else 0
    if not hclf:
        return [0.0, 0.0, 0.0]
    tag, csubs, _cfn = src.get(hclf)
    cnam = _first(csubs, 'CNAM') if tag == 'CLFM' else None
    return [2 * c / 255.0 for c in cnam[:3]] if cnam and len(cnam) >= 3 else None


# ---------- the mesh ----------

def _txst(src, fid):
    tag, subs, _fn = src.get(fid)
    if tag != 'TXST':
        return {}
    return {TXST_SLOT[t]: _path(b) for t, b in subs if t in TXST_SLOT and _path(b)}


def _same_tex(a, b):
    a, b = [p.replace('/', '\\').lower().lstrip('\\') for p in (a, b)]
    return (a[9:] if a.startswith('textures\\') else a) == (b[9:] if b.startswith('textures\\') else b)


def _apply_txst(textures, slots, always):
    textures = list(textures) + [''] * (9 - len(textures))
    for slot, path in slots.items():
        if slot in always or not _same_tex(textures[slot], path):
            textures[slot] = path
    return textures


class _Head:
    """The head mesh being put together: root, bones, the FaceGen node, then each shape's blocks."""

    def __init__(self, label):
        self.blocks = [nifwrite.Block('BSFadeNode', _node(label))]
        self.bones = {}                 # bone name -> block number
        self.shapes = []                # shape block numbers, in order
        self.face_node = None

    def bone(self, name, t, s):
        if name not in self.bones:
            f = _node(name)
            f['t'], f['s'] = list(t), s
            self.bones[name] = len(self.blocks)
            self.blocks.append(nifwrite.Block('NiNode', f))
        return self.bones[name]

    def finish(self):
        # (root's children: the bones, then BSFaceGenNiNodeSkinned holding the shapes, as the game's files have them)
        self.face_node = len(self.blocks)
        self.blocks.append(nifwrite.Block('NiNode', _node('BSFaceGenNiNodeSkinned')))
        return self.face_node


def _node(name):
    return {'name': name, 'extra': [], 'controller': -1, 'flags': 14, 't': [0.0, 0.0, 0.0],
            'R': [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], 's': 1.0, 'collision': -1, 'children': [], 'effects': []}


def build(src, npc, fields, fn, plugin, report=None, sculpt=None, tint_too=True):
    """(head .nif bytes, tint .dds bytes) for a character: npc its global form ID, fields its [(field, bytes)] as
    it will be saved, fn its form IDs -> global, plugin the file that made the form (named in the tint's path).
    sculpt: the Face window's brush strokes ({part, nv, i, d}: see apply_sculpt), laid on after every morph.
    tint_too False: no tint (None), for the Face window's preview (the tint takes seconds in pure Python)."""
    report = report if report is not None else {}
    f = {}
    for t, b in fields:
        f.setdefault(t, b)
    acbs = f.get('ACBS', b'')
    female = bool(_u32(acbs) & FEMALE)
    race = fn(_u32(f.get('RNAM')))
    if not race:
        raise FaceGenError('it has no race')
    own_parts = [fn(_u32(b)) for t, b in fields if t == 'PNAM']
    parts = head_parts(src, race, female, own_parts)
    _defaults, race_face, masks = _race_head(src, race, female)
    race_names = _race_names(src, race)
    nam9 = list(struct.unpack_from('<%df' % (len(f['NAM9']) // 4), f['NAM9'])) if f.get('NAM9') else []
    nama = list(struct.unpack_from('<%di' % (len(f['NAMA']) // 4), f['NAMA'])) if f.get('NAMA') else []
    weight = struct.unpack_from('<f', f['NAM7'])[0] if len(f.get('NAM7', b'')) >= 4 else 50.0
    skinny = 1.0 - min(100.0, max(0.0, weight)) / 100.0
    q = f.get('QNAM')
    skin_col = list(struct.unpack_from('<3f', q)) if q and len(q) >= 12 else None
    own_hair = _u32(f.get('HCLF'))
    hair = hair_color(src, fn(own_hair) if own_hair else 0, race, female)
    face_sets = [_txst(src, race_face)]             # (the race's default complexion, then the character's own over it)
    if f.get('FTST'):
        face_sets.append(_txst(src, fn(_u32(f['FTST']))))
    oid = npc & 0xFFFFFF
    head = _Head('%08X.NIF' % oid)
    cache = {}
    pending = []                    # (shape blocks from a part's mesh, part edid, morphs, type)
    psubs_of, pfn_of, parts_out = {}, {}, []      # (each part's record, for the Face window's preview)
    for pfid, edid, psubs, pfn in parts:
        model = _path(_first(psubs, 'MODL'))
        if not model:
            continue
        try:
            part = nifwrite.read(src.read('meshes\\' + model))
        except (FileNotFoundError, nifwrite.NifError, struct.error) as e:
            report.setdefault('skipped', []).append('%s (%s)' % (edid, e))
            continue
        ptype = _u32(_first(psubs, 'PNAM'))
        tex = _txst(src, pfn(_u32(_first(psubs, 'TNAM'))))
        morphs = _morphs_for(src, psubs, pfn, race_names, nam9, nama, skinny, cache)
        psubs_of[id(part)], pfn_of[id(part)] = psubs, pfn
        for k, b in enumerate(part.blocks):
            if b.type in ('BSDynamicTriShape', 'BSTriShape'):
                pending.append((part, k, edid, morphs, ptype, tex))
    # bones first (every shape's), in the order shapes first name them
    for part, k, edid, morphs, ptype, tex in pending:
        skin = part.blocks[part.blocks[k].f['skin']] if part.blocks[k].f['skin'] >= 0 else None
        for bi in (skin.f['bones'] if skin else []):
            bf = part.blocks[bi].f
            head.bone(bf['name'], bf['t'], bf['s'])
    node = head.finish()
    blocks = head.blocks
    for part, k, edid, morphs, ptype, tex in pending:
        # copy the shape and what hangs off it, numbered anew
        order, todo = [], [k]
        while todo:
            i = todo.pop(0)
            if i in order or i < 0:
                continue
            order.append(i)
            b = part.blocks[i]
            if b.type in ('BSDynamicTriShape', 'BSTriShape'):
                todo += [b.f['skin'], b.f['shader'], b.f['alpha']]
            elif b.type in ('NiSkinInstance', 'BSDismemberSkinInstance'):
                todo += [b.f['data'], b.f['partition']]
            elif b.type == 'BSLightingShaderProperty':
                todo.append(b.f['texset'])
        base = len(blocks)
        newnum = {old: base + n for n, old in enumerate(order)}
        for old in order:
            src_b = part.blocks[old]
            nb = nifwrite.Block(src_b.type, dict(src_b.f))
            if nb.type in ('NiSkinInstance', 'BSDismemberSkinInstance'):
                bone_names = [part.blocks[x].f['name'] for x in src_b.f['bones']]
                nb.f['data'], nb.f['partition'] = newnum.get(nb.f['data'], -1), newnum.get(nb.f['partition'], -1)
                nb.f['root'] = node
                nb.f['bones'] = [head.bones[n] for n in bone_names]
            else:
                nifwrite.remap(nb, lambda v: newnum.get(v, -1))
            blocks.append(nb)
        shape = blocks[newnum[k]]
        shape.f['name'] = edid
        if shape.type == 'BSDynamicTriShape' and morphs:
            pos = list(shape.f['dyn'])
            nv = len(pos) // 4
            for (tnv, tmorphs), name, w in morphs:
                if tnv != nv:
                    report.setdefault('skipped', []).append('%s morph %s (%d vertices, the mesh %d)' % (edid, name, tnv, nv))
                    continue
                scale, d = tmorphs[name]
                s = scale * w
                for i in range(nv):
                    pos[4 * i] += d[3 * i] * s
                    pos[4 * i + 1] += d[3 * i + 1] * s
                    pos[4 * i + 2] += d[3 * i + 2] * s
            shape.f['dyn'] = pos        # (its bounding sphere stays the part's own: so do the game's, morphed or not)
        sh = blocks[shape.f['shader']] if shape.f['shader'] >= 0 else None
        if sh is not None and sh.type == 'BSLightingShaderProperty':
            if hair and sh.f['shader_type'] == HAIR_TINT and len(sh.f['tail']) >= 3:
                sh.f['tail'] = hair + sh.f['tail'][3:]
            if skin_col and sh.f['shader_type'] == SKIN_TINT and len(sh.f['tail']) >= 3:
                sh.f['tail'] = skin_col + sh.f['tail'][3:]
            ts = blocks[sh.f['texset']] if sh.f['texset'] >= 0 else None
            if ts is not None:
                if ptype == TYPE_EYES:
                    tex = {k: v for k, v in tex.items() if k in PART_SLOTS}
                textures = _apply_txst(ts.f['textures'], tex, PART_SLOTS)
                if ptype == TYPE_FACE:
                    for face_tex in face_sets:
                        textures = _apply_txst(textures, face_tex, FACE_SLOTS)
                    textures[6] = TINT_REF % (plugin, oid)
                ts.f['textures'] = textures
        blocks[node].f['children'].append(newnum[k])
        head.shapes.append(edid)
        parts_out.append((newnum[k], edid, ptype, psubs_of[id(part)], pfn_of[id(part)]))
    blocks[0].f['children'] = list(range(1, node + 1))
    report['shapes'] = head.shapes
    report['_parts'] = parts_out
    report['_masks'] = masks
    report['_race_names'] = race_names
    if sculpt:
        apply_sculpt(blocks, [(b, e, t) for b, e, t, _s, _f in parts_out], sculpt, report)
    mesh = nifwrite.write(nifwrite.Nif(blocks, [0]))
    return mesh, (tint(src, fields, masks) if tint_too else None)


# ---------- sculpting (the Face window's brush): offsets of the face part's own vertices, kept with the character ----------
# Stored as {'part': the face part's editor ID, 'nv': its vertex count, 'i': [vertex], 'd': [dx, dy, dz, ...]} in the
# face shape's own coordinates (BSDynamicTriShape's positions, before its bone places it). Laid on after the race,
# thinness, preset and slider morphs. The parts lying on the face (brows, hairline, hair, beard, scars, mouth: every
# shape but the face and the eyes) follow it: each of their vertices takes the offset of the nearest face vertex within
# FOLLOW units, carried through the two shapes' bones (frame()). Measured on the game's heads, 30 Nov 2026: the CK
# changes only positions (every baked head's skin-partition vertex data is its parts' own, byte for byte), and the
# head shape has no vertex normals in SE (vertex format 0x462: UV, colours, skinned; its light comes from the
# model-space normal map), so a sculpt is baked just as the game's own sliders are.
FOLLOW = 3.0


HEAD_BONE = 'NPC Head [Head]'


def frame(blocks, shape):
    """(A 3x3, t) placing a skinned shape's own positions on the head: the head bone's skin transform, then that
    bone's node (another bone when it has no head bone: its first). Measured on the game's heads, 30 Nov 2026: every
    part's own positions are in one space (Lydia's brows lie within 0.01 of her face's), and the head bone places them
    all alike; the face and hair also name NPC Spine2 first, whose transforms put them 3-4 units off the brows."""
    skin = blocks[shape.f['skin']] if shape.f.get('skin', -1) >= 0 else None
    if skin is None or not skin.f.get('bones') or skin.f.get('data', -1) < 0:
        return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], [0.0, 0.0, 0.0]
    names = [blocks[b].f.get('name') for b in skin.f['bones']]
    k = names.index(HEAD_BONE) if HEAD_BONE in names else 0
    xf = blocks[skin.f['data']].f['bones'][k]['xf']
    bone = blocks[skin.f['bones'][k]].f
    bR, bt, bs = [xf[0:3], xf[3:6], xf[6:9]], xf[9:12], xf[12]
    wR, wt, ws = [bone['R'][0:3], bone['R'][3:6], bone['R'][6:9]], bone['t'], bone['s']
    A = [[ws * bs * sum(wR[i][k] * bR[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    t = [wt[i] + ws * sum(wR[i][k] * bt[k] for k in range(3)) for i in range(3)]
    return A, t


def _inv3(A):
    (a, b, c), (d, e, f), (g, h, i) = A
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-12:
        raise FaceGenError("a part's bone has no size")
    return [[(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
            [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]]


def _placed(A, t, dyn):
    return [[t[r] + A[r][0] * dyn[4 * v] + A[r][1] * dyn[4 * v + 1] + A[r][2] * dyn[4 * v + 2] for r in range(3)]
            for v in range(len(dyn) // 4)]


def follow_map(face_pts, pts, radius=FOLLOW):
    """For each point, the nearest of face_pts within radius (its index), else -1: a grid of radius-sized cells."""
    grid = {}
    for n, p in enumerate(face_pts):
        grid.setdefault((int(p[0] // radius), int(p[1] // radius), int(p[2] // radius)), []).append(n)
    out, r2 = [], radius * radius
    for p in pts:
        cx, cy, cz = int(p[0] // radius), int(p[1] // radius), int(p[2] // radius)
        best, bd = -1, r2
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for n in grid.get((cx + dx, cy + dy, cz + dz), ()):
                        q = face_pts[n]
                        d = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2
                        if d <= bd:
                            best, bd = n, d
        out.append(best)
    return out


def followers(blocks, shapes):
    """(the face's block, {block: [face vertex or -1, a vertex]}) for the shapes that follow the face's sculpt."""
    face = next((b for b, _e, t in shapes if t == TYPE_FACE and blocks[b].type == 'BSDynamicTriShape'), None)
    if face is None:
        return None, {}
    A, t = frame(blocks, blocks[face])
    face_pts = _placed(A, t, blocks[face].f['dyn'])
    out = {}
    for b, _e, ptype in shapes:
        if b == face or ptype == TYPE_EYES or blocks[b].type != 'BSDynamicTriShape':
            continue
        A2, t2 = frame(blocks, blocks[b])
        out[b] = follow_map(face_pts, _placed(A2, t2, blocks[b].f['dyn']))
    return face, out


def apply_sculpt(blocks, shapes, sculpt, report):
    """Lay a sculpt on the head's shapes (blocks changed in place). shapes: [(block, edid, type)]. A sculpt made on
    another face part (its head part changed since) isn't laid on: report['sculpt'] says why."""
    face, follow = followers(blocks, shapes)
    if face is None:
        report['sculpt'] = 'it has no face part to sculpt'
        return False
    fb = blocks[face]
    edid = next(e for b, e, _t in shapes if b == face)
    nv = len(fb.f['dyn']) // 4
    if sculpt.get('part') != edid or int(sculpt.get('nv', -1)) != nv:
        report['sculpt'] = 'it was sculpted on %s (%s vertices), its face is now %s (%d)' % (
            sculpt.get('part'), sculpt.get('nv'), edid, nv)
        return False
    idx, d = list(sculpt.get('i') or []), list(sculpt.get('d') or [])
    off = {}
    for n, v in enumerate(idx):
        v = int(v)
        if 0 <= v < nv and 3 * n + 2 < len(d):
            off[v] = (float(d[3 * n]), float(d[3 * n + 1]), float(d[3 * n + 2]))
    A, _t = frame(blocks, fb)
    pos = list(fb.f['dyn'])
    view = {}
    for v, (x, y, z) in off.items():
        pos[4 * v] += x
        pos[4 * v + 1] += y
        pos[4 * v + 2] += z
        view[v] = [A[r][0] * x + A[r][1] * y + A[r][2] * z for r in range(3)]
    fb.f['dyn'] = pos
    for b, near in follow.items():
        Ai = _inv3(frame(blocks, blocks[b])[0])
        p = list(blocks[b].f['dyn'])
        for k, v in enumerate(near):
            if v in view:
                q = view[v]
                for r in range(3):
                    p[4 * k + r] += Ai[r][0] * q[0] + Ai[r][1] * q[1] + Ai[r][2] * q[2]
        blocks[b].f['dyn'] = p
    report['sculpt'] = 'ok'
    return True


# ---------- the Face window's preview: the head as it stands, and what each slider moves ----------

def _sparse(scale, d):
    """A .tri morph as {i: [vertex], d: [dx, dy, dz, ...]}: only the vertices it moves."""
    i, out = [], []
    for v in range(len(d) // 3):
        x, y, z = d[3 * v], d[3 * v + 1], d[3 * v + 2]
        if x or y or z:
            i.append(v)
            out += [round(x * scale, 5), round(y * scale, 5), round(z * scale, 5)]
    return {'i': i, 'd': out}


def preview(src, npc, fields, fn, plugin='Skyrim.esm'):
    """What the Face window draws: the head made as Save makes it but with no sliders and no thinness (the page lays
    those on as they move): each shape's own positions, where its bone puts it (m, column-major 4x4), what each slider
    end ('<k>+' / '<k>-') and thinness ('skinny') move, which face vertex it follows when sculpted; the race's tint
    masks {layer index: path}; the preset numbers the parts' chargen .tri have."""
    import nif
    base = []
    for t, b in fields:
        if t == 'NAM9':
            b = bytes(4 * len(SLIDERS)) + b[4 * len(SLIDERS):]
        elif t == 'NAM7':
            b = struct.pack('<f', 100.0) + b[4:]
        base.append((t, b))
    report = {}
    mesh, _tint = build(src, npc, base, fn, plugin, report, tint_too=False)
    head = nifwrite.read(mesh)
    view = nif.mesh_from_nif(mesh)
    parts = report.get('_parts', [])
    face, follow = followers(head.blocks, [(b, e, t) for b, e, t, _s, _f in parts])
    cache, shapes, at = {}, [], 0
    presets = {'nose': set(), 'eyes': set(), 'lips': set()}
    for b, edid, ptype, psubs, pfn in parts:
        blk = head.blocks[b]
        nv = blk.f['nverts']
        while at < len(view) and len(view[at]['p']) // 3 != nv:
            at += 1                         # (a shape the view leaves out: refraction cards)
        if at >= len(view):
            break
        got = dict(view[at])
        at += 1
        A, t = frame(head.blocks, blk)
        dyn = blk.f.get('dyn') or []
        got.update({'name': edid, 'type': ptype, 'face': b == face,
                    'm': [A[0][0], A[1][0], A[2][0], 0, A[0][1], A[1][1], A[2][1], 0, A[0][2], A[1][2], A[2][2], 0,
                          t[0], t[1], t[2], 1],
                    'base': [round(dyn[4 * v + c], 5) for v in range(len(dyn) // 4) for c in range(3)] if dyn else None,
                    'follow': follow.get(b)})
        morphs = {}
        for vals, sign in (([1.0] * len(SLIDERS), 1), ([-1.0] * len(SLIDERS), -1)):
            for (tnv, tm), name, _w in _morphs_for(src, psubs, pfn, report.get('_race_names', []), vals, [], 1.0, cache):
                if tnv != nv:
                    continue
                if name == 'SkinnyMorph':
                    morphs['skinny'] = _sparse(*tm[name])
                for k, pair in enumerate(SLIDERS):
                    if name == pair[0 if sign < 0 else 1]:
                        morphs['%d%s' % (k, '+' if sign > 0 else '-')] = _sparse(*tm[name])
        got['morphs'] = morphs
        for n, (t2, b2) in enumerate(psubs):
            if t2 == 'NAM0' and _u32(b2) == 2 and n + 1 < len(psubs) and psubs[n + 1][0] == 'NAM1':
                tri = cache.get(_path(psubs[n + 1][1]).lower())
                for name in (tri[1] if tri else ()):
                    for key, word in (('nose', 'NoseType'), ('eyes', 'EyesType'), ('lips', 'LipType')):
                        if name.startswith(word) and name[len(word):].isdigit():
                            presets[key].add(int(name[len(word):]))
        shapes.append(got)
    return {'shapes': shapes, 'masks': {str(k): v for k, v in report.get('_masks', {}).items()},
            'presets': {k: sorted(v) for k, v in presets.items()}, 'skipped': report.get('skipped', [])}


def sculpt_from_head(src, npc, fields, fn, head_bytes, plugin='Skyrim.esm'):
    """A sculpt that makes the face part look as in another head mesh (a FaceGeom .nif made elsewhere): its shape named
    as the face part (else the one with as many vertices) minus the head made here from the record. ValueError when it
    can't fit (another face part, another vertex count)."""
    report = {}
    mesh, _t = build(src, npc, fields, fn, plugin, report, tint_too=False)
    mine = nifwrite.read(mesh)
    face = next(((b, e) for b, e, t, _s, _f in report.get('_parts', []) if t == TYPE_FACE), None)
    if face is None:
        raise ValueError('This character has no face part to fit.')
    want = mine.blocks[face[0]]
    try:
        other = nifwrite.read(head_bytes)
    except (nifwrite.NifError, struct.error, IndexError) as e:
        raise ValueError('That isn\'t a Skyrim SE head mesh (%s).' % e)
    nv = len(want.f['dyn']) // 4
    cand = [b for b in other.blocks if b.type == 'BSDynamicTriShape' and len(b.f.get('dyn') or []) // 4 == nv]
    got = next((b for b in cand if b.f.get('name') == face[1]), cand[0] if cand else None)
    if got is None:
        names = ', '.join('%s (%d)' % (b.f.get('name'), len(b.f.get('dyn') or []) // 4) for b in other.blocks
                          if b.type == 'BSDynamicTriShape')
        raise ValueError('No shape in it has the %d vertices of %s: it has %s.' % (nv, face[1], names or 'no head shapes'))
    # (both in the face shape's own coordinates; a different bone in the other file is carried over to this one's)
    A1, t1 = frame(other.blocks, got)
    A2, t2 = frame(mine.blocks, want)
    Ai = _inv3(A2)
    there = _placed(A1, t1, got.f['dyn'])
    here = want.f['dyn']
    idx, d = [], []
    for v in range(nv):
        q = [there[v][r] - t2[r] for r in range(3)]
        own = [Ai[r][0] * q[0] + Ai[r][1] * q[1] + Ai[r][2] * q[2] for r in range(3)]
        off = [own[r] - here[4 * v + r] for r in range(3)]
        if max(abs(x) for x in off) > 1e-4:
            idx.append(v)
            d += [round(x, 5) for x in off]
    return {'part': face[1], 'nv': nv, 'i': idx, 'd': d}


# ---------- the tint ----------

def _scaled(px, w, h, size):
    """RGBA bytes resampled (nearest) to size x size."""
    if w == size and h == size:
        return px
    out = bytearray(size * size * 4)
    for y in range(size):
        sy = y * h // size
        for x in range(size):
            o = (sy * w + x * w // size) * 4
            q = (y * size + x) * 4
            out[q:q + 4] = px[o:o + 4]
    return bytes(out)


def tint(src, fields, masks, size=TINT_SIZE):
    """The face tint DDS: skin colour, then each tint layer over it where the race's mask shows."""
    f = dict(fields)
    q = f.get('QNAM')
    skin = [min(255, max(0, int(round(c * 255)))) for c in struct.unpack_from('<3f', q)] if q and len(q) >= 12 else [128, 128, 128]
    layers, cur = [], None
    for t, b in fields:
        if t == 'TINI':
            cur = [struct.unpack_from('<H', b)[0], None, 0]
            layers.append(cur)
        elif t == 'TINC' and cur is not None:
            cur[1] = tuple(b[:3])
        elif t == 'TINV' and cur is not None:
            cur[2] = struct.unpack_from('<i', b)[0]
    n = size * size
    planes = [bytearray([skin[c]]) * n for c in range(3)]
    for idx, colour, value in layers:
        if not colour or value <= 0 or idx not in masks:
            continue
        key = (masks[idx].lower(), size)
        if key not in src.masks:
            try:
                got = dds.decode(src.read('textures\\' + masks[idx]), size)
            except FileNotFoundError:
                got = None
            src.masks[key] = _scaled(got[2], got[0], got[1], size)[0::4] if got else None
        m = src.masks[key]
        if m is None:
            continue
        k = min(100, value) / 100.0
        for c in range(3):
            plane, col = planes[c], colour[c]
            plane[:] = bytes(int(round(v + (col - v) * a * k / 255.0)) if a else v for v, a in zip(plane, m))
    rgba = bytearray(n * 4)
    rgba[0::4], rgba[1::4], rgba[2::4] = planes[0], planes[1], planes[2]
    rgba[3::4] = b'\xff' * n
    return dds.compress(dds.encode(size, size, bytes(rgba)))
