"""What a character is drawn from, for the 3D view: body, clothes and face meshes.

A Skyrim character (NPC_) is:
- its skin: an armour (the NPC's WNAM, else its race's) whose armour addons (ARMA) hold the body, hands and feet
  meshes, one addon per race (RNAM, more races in MODL), male (MOD2) and female (MOD3) models;
- its default outfit (DOFT): an outfit (OTFT) listing armours or levelled lists (INAM); each armour's addons for
  its race go on, and the skin's pieces for the body slots they cover (BOD2) come off;
- its face: the FaceGen mesh the Creation Kit exported, meshes\\actors\\character\\facegendata\\facegeom\\
  <the plugin that made it>\\<its form ID>.nif (head, hair, eyes, brows, mouth together). A character that takes its
  looks from a template (TPLT, a character or a levelled list) is drawn as that template.
Drawn as it stands at rest; the placed reference's turn and position come from the view."""
import os
import struct

import tes4

FACEGEN = 'meshes\\actors\\character\\facegendata\\facegeom\\%s\\%08X.nif'
USE_TRAITS = 0x1            # template flags: looks come from the template
SHIELD = 0x200              # biped slot 41: a shield


class _R:
    def __init__(self, gd, fid):
        self.gd, self.form = gd, fid
        self.i, self.rec = gd.forms[fid]
        self.subs = list(tes4.iter_subrecords(gd.plugins[self.i].data(self.rec)))

    def first(self, tag):
        return next((b for t, b in self.subs if t == tag), None)

    def all(self, tag):
        return [b for t, b in self.subs if t == tag]

    def fid(self, tag, off=0):
        b = self.first(tag)
        if not b or len(b) < off + 4:
            return None
        v = struct.unpack_from('<I', b, off)[0]
        return self.gd.to_global(self.i, v) if v else None

    def fids(self, tag):
        out = []
        for b in self.all(tag):
            for k in range(len(b) // 4):
                v = struct.unpack_from('<I', b, 4 * k)[0]
                if v:
                    out.append(self.gd.to_global(self.i, v))
        return out


def _resolve(gd, fid, want, depth=0):
    """A levelled list's first entry, followed down until a record of a wanted type (or None)."""
    if fid is None or fid not in gd.forms or depth > 6:
        return None
    tag = gd.forms[fid][1].tag
    if tag in want:
        return fid
    if tag in ('LVLI', 'LVLN'):
        r = _R(gd, fid)
        for b in r.all('LVLO'):
            if len(b) >= 8:
                got = _resolve(gd, gd.to_global(r.i, struct.unpack_from('<I', b, 4)[0]), want, depth + 1)
                if got:
                    return got
    return None


def _slots(r):
    b = r.first('BOD2') or r.first('BODT')
    return struct.unpack_from('<I', b)[0] if b and len(b) >= 4 else 0


def _addon_for(gd, armo, race, female):
    """(model path, slots) of each of an armour's addons that fits the race (any, when none names it)."""
    out, first = [], []
    r = _R(gd, armo)
    for arma in r.fids('MODL'):
        if arma not in gd.forms or gd.forms[arma][1].tag != 'ARMA':
            continue
        a = _R(gd, arma)
        races = [a.fid('RNAM')] + a.fids('MODL')
        models = [a.first('MOD3'), a.first('MOD2')] if female else [a.first('MOD2'), a.first('MOD3')]
        model = next((tes4.zstr(m) for m in models if m and tes4.zstr(m)), '')
        if not model:
            continue
        if _slots(a) & SHIELD:
            continue                            # (a shield hangs from the arm's bone: without the skeleton it'd sit at the feet)
        item = ('meshes\\' + model.lstrip('\\/'), _slots(a))
        if race in races:
            out.append(item)
        elif not first:
            first.append(item)
    return out or first


def _facegen(gd, npc):
    """The FaceGen mesh for a character, if the game has one."""
    plugin = os.path.basename(gd.plugins[npc >> 24].path)
    path = FACEGEN % (plugin, npc & 0xFFFFFF)
    return path if gd.find_file(path) else None


def parts(gd, npc, depth=0):
    """{'parts': [{'model'}], 'scale'} for a character (NPC_), or a levelled character's first."""
    npc = _resolve(gd, npc, ('NPC_',))
    if npc is None:
        return {'parts': [], 'scale': 1.0}
    r = _R(gd, npc)
    acbs = r.first('ACBS') or b''
    female = bool(len(acbs) >= 4 and struct.unpack_from('<I', acbs)[0] & 0x1)
    template_flags = struct.unpack_from('<H', acbs, 22)[0] if len(acbs) >= 24 else 0
    tplt = r.fid('TPLT')
    if tplt and template_flags & USE_TRAITS and depth < 4:
        got = parts(gd, tplt, depth + 1)          # (its looks are its template's)
        if got['parts']:
            return got
    race = r.fid('RNAM')
    scale = 1.0
    h = r.first('NAM6')
    if h and len(h) >= 4:
        scale = struct.unpack_from('<f', h)[0] or 1.0
    out, covered = [], 0
    outfit = r.fid('DOFT')
    t, hops = tplt, 0
    while not outfit and t and hops < 4:            # (a guard's gear comes from its template)
        t = _resolve(gd, t, ('NPC_',))
        if not t:
            break
        tr = _R(gd, t)
        outfit, t, hops = tr.fid('DOFT'), tr.fid('TPLT'), hops + 1
    if outfit in gd.forms and gd.forms[outfit][1].tag == 'OTFT':
        for item in _R(gd, outfit).fids('INAM'):
            armo = _resolve(gd, item, ('ARMO',))
            if armo:
                for model, slots in _addon_for(gd, armo, race, female):
                    out.append({'model': model})
                    covered |= slots
    # (armour they carry they wear too, where the outfit left room: a guard's kit is all in the inventory)
    for b in r.all('CNTO'):
        if len(b) >= 4:
            armo = _resolve(gd, gd.to_global(r.i, struct.unpack_from('<I', b)[0]), ('ARMO',))
            if armo:
                for model, slots in _addon_for(gd, armo, race, female):
                    if slots & ~covered:                # (it adds a slot still bare: gauntlets and a cuirass share forearms)
                        out.append({'model': model})
                        covered |= slots
    skin = r.fid('WNAM')
    if not skin and race in gd.forms:
        skin = _R(gd, race).fid('WNAM')
    if skin in gd.forms:
        for model, slots in _addon_for(gd, skin, race, female):
            if not (slots & covered):
                out.append({'model': model})
    face = _facegen(gd, npc)
    if face:
        out.append({'model': face})
    return {'parts': out, 'scale': scale}
