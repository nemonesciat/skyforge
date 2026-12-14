"""Save: the edits made in the Render Window written into the active file, as the Creation Kit writes it.

What gets written:
- a reference that a master placed and you moved, turned, rescaled or removed: an override, a copy of the
  reference as the load order has it with every form ID re-pointed at this plugin's masters (fidmap.py), under a
  copy of its cell (and, outside, its worldspace), in the groups the game expects: top CELL group, interior block
  and sub-block by the cell's object ID's last digits, or top WRLD group, the world's children, exterior block and
  sub-block by grid (32 and 8 cells across), then the cell's persistent or temporary children.
  Removing a master's reference writes it initially disabled and sunk out of sight (z -30000) without its enable
  parent, as modders do instead of the CK's Delete: a deleted reference crashes the game when something else still
  points at it.
- a reference the active file already has (its own, or its override): changed where it is; removed outright if
  it's the file's own new one.
- a new reference: a REFR (an ACHR for an actor) with its base, position, turn and scale.

The active file, when it already exists, is read as a tree (plugintree.py) and only what changed is touched: the
rest keeps its exact bytes. Its masters can't change yet (that needs every record in it re-pointed), so an edit
that needs a master it doesn't have is refused with the name of that master.

Writing: to a temporary file beside the plugin, then swapped in; the old plugin is first copied to backups/."""
import json
import math
import copy
import os
import shutil
import re
import struct
import time

import cellprops
import worldprops
import fidmap
import gamedata
import home
import hostos
import land
import localize
import mergein
import navmesh
import navgame
import navjob
import plugintree
import refprops
import relief
import rooms
import schema
import vmad
import worlddress
import voice as _voice
import sound as _sound
import tes4


NONE_FID = 0xFFFFFFFF   # (the game's 'no form' in some fields: never re-based)
_RECORD_KEY = re.compile(r'^(\+R[0-9A-F]{6}|[^:/\\]+\.es[mpl]:[0-9A-F]{6})$', re.I)    # (a record key, not text)


def voice_only(e):
    """A change that only gives a response a voice ('_voice', '_voice_text'): nothing of the record is written."""
    return isinstance(e, dict) and bool(e) and all(k.startswith('_voice') for k in e)


def _keys_in(v):
    """Record keys inside a changed value (a form field, a keyword list, a list's item column)."""
    if isinstance(v, str):
        return [v] if _RECORD_KEY.match(v) and not v.startswith('+R') else []
    if isinstance(v, list):
        return [k for x in v for k in _keys_in(x)]
    if isinstance(v, dict):
        return [k for x in v.values() for k in _keys_in(x)]
    return []

# The top groups in the order the game's own files keep them
ORDER = ('GMST KYWD LCRT AACT TXST GLOB CLAS FACT HDPT HAIR EYES RACE SOUN ASPC MGEF SCPT LTEX ENCH SPEL SCRL ACTI '
         'TACT ARMO BOOK CONT DOOR INGR LIGH MISC APPA STAT SCOL MSTT PWAT GRAS TREE CLDC FLOR FURN WEAP AMMO NPC_ '
         'LVLN KEYM ALCH IDLM COBJ PROJ HAZD SLGM LVLI WTHR CLMT SPGD RFCT REGN NAVI CELL WRLD DIAL QUST IDLE PACK '
         'CSTY LSCR LVSP ANIO WATR EFSH EXPL DEBR IMGS IMAD FLST PERK BPTD ADDN AVIF CAMS CPTH VTYP MATT IPCT IPDS '
         'ARMA ECZN LCTN MESG RGDL DOBJ LGTM MUSC FSTP FSTS SMBN SMQN SMEN DLBR MUST DLVW WOOP SHOU EQUP RELA SCEN '
         'ASTP OTFT ARTO MATO MOVT SNDR DUAL SNCT SOPM COLL CLFM REVB').split()
INITIALLY_DISABLED = 0x800
SUNK_Z = -30000.0
HEADER_VERSION = 1.71
LIGHT_FIRST, LIGHT_LAST = 0x800, 0xFFF
NAVI_FORM = 0x00012FB4          # (Skyrim.esm's navmesh info map: every plugin with navmeshes overrides it)
DOOR_CRC = 0xE48B73F3           # (the same in every door entry of the game's navmeshes and NAVI)



def _fit_navmesh(v):
    """A cell's navmesh entry with any navmesh past the game's 16-bit counts (navgame.PIECE_MOST triangles) cut into
    separate ones (navgame.cut; Save joins them along the cuts). The edits keep theirs as they were. Black Marsh, 12 Dec
    2026: a rebuilt xanmeer's navmesh had 108,936 triangles and Save failed packing them."""
    if not isinstance(v, dict) or not v.get('nvnm'):
        return v
    pieces = [(v['nvnm'], v.get('doors') or [])] + [(x['nvnm'], x.get('doors') or []) for x in (v.get('extra') or [])]
    if all(len(nm['tris']) <= navgame.PIECE_MOST and len(nm['verts']) <= 32767 for nm, _d in pieces):
        return v
    out = []
    for nm, doors in pieces:
        # Disconnected surfaces can exceed the vertex limit even below the triangle cap.
        most = navgame.PIECE_MOST
        if len(nm['verts']) > 32767:
            most = min(most, 32767 // 3)
        if len(nm['verts']) > 32767 and len(nm['tris']) <= most:
            nm = json.loads(json.dumps(nm))
            doors = navgame.delete(nm, list(doors), [])
        first, fd, rest = navgame.cut(nm, doors, most)
        out.append((first, fd))
        out += rest
    w = dict(v, nvnm=out[0][0], doors=out[0][1])
    w['extra'] = [{'nvnm': nm, 'doors': d} for nm, d in out[1:]]
    return w

class CantSave(ValueError):
    pass


def _flags_version(gd, i, rec):
    """A record's version stamp bytes (16-24 of its header), kept when it's copied."""
    p = gd.plugins[i]
    return bytes(p.mm[rec.offset + 16:rec.offset + 24])


_GONE = ("The voice given to line %s of %s is gone from Skyforge's cache (it's kept there until Save): give it again. "
         "Whatever that line had before was left as it was.")


def _silent_wav(path):
    """True for one of Save's own silent stand-in voice files (nothing but zeros after the header), which may be made
    again; a voice someone gave the line is never written over by one."""
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError:
        return False
    return data[:4] == b'RIFF' and not any(data[44:])


class Writer:
    def __init__(self, gd, edits, name, data_dir, light=None, author='', description='', master=None):
        self.gd, self.edits, self.name, self.data_dir = gd, edits, name, data_dir
        self.largerefs = None       # ({world key: [(ref key, own cell, cells, size)]}: largerefserve.for_save)
        self.path = os.path.join(data_dir, name)
        self.ai = gd.names.index(name.lower()) if name.lower() in gd.names else None
        self.exists = os.path.isfile(self.path)
        self.light = name.lower().endswith('.esl') if light is None else light
        # (a master: an .esm, or asked for. a height-map world's assets go in a data master of their own, as Tamriel
        # Rebuilt's in Tamriel_Data (the owner, 6 Dec 2026); a light one too when it stays under 4,096 records)
        self.master = name.lower().endswith('.esm') if master is None else master
        self.author, self.description = author, description
        self.warnings = []
        self.rename_cells = {}      # {global CELL: editor ID} given to cells copied in (Play here names one for coc)
        self.retitle = {}           # {global CELL: name} likewise
        self.cell_props = {}        # {global CELL: cellprops changes} (the Cell properties card)
        self.loc = None             # (a localized active file: localize.Saving)
        # (File › Merge another plugin in: the plugins merged at this Save (load-order indexes), every form they have
        # a record for, and their own forms' new form IDs here: mergein.py)
        self.merging, self.merged_forms, self.merged_own, self.merge_map = [], set(), {}, {}

    def _new_flags(self):
        return (tes4.LIGHT if self.light else 0) | (tes4.MASTER if self.master else 0)

    # ---------- which files this plugin needs ----------

    def _owner(self, g):
        return g >> 24

    def _copy_fields(self, g, fn):
        """The record of global form g as the load order has it, its fields passed through fn (a form ID as its
        own file wrote it, re-based on the load order, to what this plugin should hold)."""
        gd = self.gd
        i, rec = gd.forms[g]
        src = gd.plugins[i]
        # (0xFFFFFFFF is the game's 'none' (a book that teaches nothing, an unset slot): kept as it is; re-based it
        # became Skyrim.esm:FFFFFF, a form that isn't there)
        local_fn = lambda v: fn(gd.to_global(i, v)) if v and v != NONE_FID else v
        ours_localized = False
        lstring = (lambda b, tag='FULL': tes4.text_bytes(gd.text(i, rec.tag, tag, b, g))) \
            if src.localized and not ours_localized else None
        out = []
        for tag, b in tes4.iter_subrecords(src.data(rec)):
            try:
                out.append((tag, fidmap.field(rec.tag, tag, b, local_fn, lstring)))
            except fidmap.Unknown as e:
                raise CantSave('Skyforge can\'t copy %s %s safely yet: it has %s.' % (rec.tag, gd.key(g), e))
        return i, rec, out

    def _cell_of(self, key):
        """A cell key: a place of the mod's own ('+C…') stays a key; a game cell becomes its global form ID."""
        return key if key.startswith('+C') else self.gd.from_key(key)

    def plan(self):
        """What to write: references to change, new references, places, renamed cells, cells and worlds, and the
        files needed as masters."""
        gd, ed = self.gd, self.edits
        changed = [(gd.from_key(key), entry) for key, entry in ed.refs.items()]
        new = list(ed.new.items())
        # (a dressed world's things (worlddress.py): those changed by hand go with the placed things, the files' own are
        # written cell by cell as the world is built; a change to a dressing the world no longer uses is left out)
        live = {pl['dress']: k for k, pl in ed.places.items() if pl.get('kind') == 'world' and pl.get('dress')}
        self.dress_files, self.dress_ids, self.dress_over = {}, {}, {}
        for did, wk in live.items():
            self.dress_files[wk], self.dress_ids[wk] = worlddress.load(did), did
        for k, e in sorted(getattr(ed, 'dress', {}).items()):
            got = worlddress.parse(k)
            if not got or got[0] not in live:
                continue
            self.dress_over.setdefault(live[got[0]], set()).add(got[1:])
            if not e.get('removed'):
                new.append((k, e))
        places = list(ed.places.items())
        renamed = [(gd.from_key(k[1:]), v) for k, v in ed.cellinfo.items()]
        # (a worldspace renamed or given other properties in the World properties card goes with the worlds)
        world_edits = [(g, v) for g, v in renamed if g in gd.forms and gd.forms[g][1].tag == 'WRLD']
        renamed = [(g, v) for g, v in renamed if not (g in gd.forms and gd.forms[g][1].tag == 'WRLD')]
        grounds = [(gd.from_key(k[1:]), v) for k, v in ed.land.items() if not k[1:].startswith('+C')]
        # A city cell that borrows its parent world's ground (Whiterun's, Tamriel's) gets ground of its own (a new
        # LAND, as the CK and Whiterun Expansion give it): the city draws its own cells' ground, not the parent's.
        # The parent's ground there is changed the same way, so the city looks the same from outside its walls
        # (unless that was edited itself).
        edited = set(c for c, _v in grounds)
        for c, v in list(grounds):
            if c in gd.ext_cells and self._borrowed(c):
                pc = self._parent_land_cell(c)
                if pc is not None and pc not in edited:
                    grounds.append((pc, {k: x for k, x in v.items() if k != 'hide'}))   # (Tamriel hides none)
                    edited.add(pc)
        # ... and the other way: a city cell's ground of this plugin's own (given it at an earlier Save) is kept the same
        # as its parent's, so an edit made in Tamriel reaches Whiterun's copy and copies that grew apart are brought
        # back to the parent's, what's seen from outside the walls (a tester, 6 Dec 2026: his plugin held Whiterun's
        # copy of six cells up to 600 units from Tamriel's; inside Whiterun's world the game showed the old one). A city
        # cell edited itself, with its parent edited too, keeps its own.
        by_cell = dict(grounds)
        for c, pc in self._city_copies():
            if c in edited:
                continue
            src = by_cell.get(pc)
            if src is None:
                src = land.decode(gd, gd.land[pc], {})
            if land.decode(gd, gd.land[c], {})['h'] == src['h']:
                continue
            grounds.append((c, {k: x for k, x in src.items() if k != 'hide'}))
            edited.add(c)
        cells = set(c for c, _v in grounds)
        # generated navmeshes ('~' + cell key): a new NAVM in the cell, listed in an override of the game's NAVI
        navs = sorted((k[1:], _fit_navmesh(v)) for k, v in getattr(ed, 'nav', {}).items())
        for ck, _v in navs:
            if not ck.startswith('+C'):
                cells.add(gd.from_key(ck))
        self.navplan = self._nav_plan(navs)
        cells.update(self.navplan['cells'])
        # (a world navmesh job's cells (navjob.py: kept in a store of their own, the edits point at it), where the
        # edits don't have a navmesh of their own for the cell)
        self.navfile = navjob.saved_cells(ed)
        for g, e in changed:
            cells.add(self._home_cell(gd.ref_cell[g], e, gd.forms[g][1].flags))
        for _k, e in new:
            c = self._cell_of(e['cell'])
            if not isinstance(c, str):
                cells.add(self._home_cell(c, e, 0))
        for g, _v in renamed:
            cells.add(g)
        worlds = set()
        persistent_of = {c: w for w, c in gd.world_persistent.items()}
        for c in cells:
            if c in gd.ext_cells:
                worlds.add(gd.ext_cells[c])
            elif c in persistent_of:
                worlds.add(persistent_of[c])
        for g, _v in world_edits:
            worlds.add(g)
        need = set()
        record = lambda g: need.add(self._owner(g)) or g
        for g in list(cells) + list(worlds):
            need.add(self._owner(g))
            if not self._ours(g):
                self._copy_fields(g, record)
        for g, _e in changed:
            need.add(self._owner(g))
            if not self._ours(g):
                self._copy_fields(g, record)
        for _k, e in new:
            if not e['base'].startswith('+R'):          # (a new record's masters are the record's own)
                need.add(self._owner(gd.from_key(e['base'])))
        for d in self.dress_files.values():
            for b in d.bases:
                if not b.startswith('+R'):
                    need.add(self._owner(gd.from_key(b)))
        for _k, e in ed.refs.items():
            if e.get('base') and not e['base'].startswith('+R'):     # (a reference given another base: Search and replace)
                need.add(self._owner(gd.from_key(e['base'])))
        for _k, e in list(ed.refs.items()) + new:
            for k in vmad.keys_in(e.get('vmad')) + rooms.keys_in(e):    # (what its scripts and room links point at)
                if not k.startswith('+'):
                    need.add(self._owner(gd.from_key(k)))
            tel = e.get('tel')
            if tel and not tel['door'].startswith('+'):
                need.add(self._owner(gd.from_key(tel['door'])))
            for k in refprops.keys_in(e.get('props')):  # (owner, lock key, enable parent, linked refs…)
                if not k.startswith('+'):
                    need.add(self._owner(gd.from_key(k)))
        for _k, entry in list(ed.land.items()):
            for q in entry['q']:
                for k in [q.get('bkey')] + [l.get('key') for l in q.get('layers', [])]:
                    if k and not k.startswith('+'):     # (a ground texture made since Save is this plugin's own)
                        need.add(self._owner(gd.from_key(k)))
        for c, _v in grounds:
            if c in gd.land and not self._ours(self._land_fid(c)):
                need.add(self._owner(self._land_fid(c)))
            elif c not in gd.land and c not in gd.ext_cells:
                raise CantSave('%s has no ground to change.' % gd.key(c))
        for _k, pl in places + renamed:          # (what a cell's properties point at: the Cell properties card)
            for k in cellprops.keys_in(pl.get('props') or {}):
                need.add(self._owner(gd.from_key(k)))
        for _k, pl in places + world_edits:      # (and a world's: the World properties card)
            for k in worldprops.keys_in(pl.get('wprops') or {}):
                need.add(self._owner(gd.from_key(k)))
        for _k, pl in places:
            if pl.get('ltex'):
                need.add(self._owner(gd.from_key(pl['ltex'])))
            like = pl.get('like')
            if like:
                need.add(self._owner(gd.from_key(like)))
                self._copy_fields(gd.from_key(like), record)
        # records changed in plain fields (items, leveled lists, recipes…): their masters, and those of what they
        # now point at
        # (a response given only a voice isn't copied in: its voice file goes where the game looks, that's all)
        records = [(gd.from_key(k[1:]), v) for k, v in ed.records.items() if not k.startswith('%+R') and not voice_only(v)]
        fresh = sorted(((k[1:], v) for k, v in ed.records.items() if k.startswith('%+R')),
                       key=lambda kv: (kv[1].get('_type') == 'INFO', kv[0]))       # (topics before responses)
        for _k, e in fresh:                 # (new records: their source's masters, and what they point at)
            src = gd.from_key(e['_from'])
            need.add(self._owner(src))
            self._copy_fields(src, record)
            for k in _keys_in(e):
                need.add(self._owner(gd.from_key(k)))
            if e.get('_type') == 'INFO':
                t = self._topic_of(src, e)
                if not isinstance(t, str):
                    need.add(self._owner(t))
                    self._copy_fields(t, record)
        self.fresh = fresh
        for g, changes in records:
            need.add(self._owner(g))
            if not self._ours(g):
                self._copy_fields(g, record)
            if g in gd.info_topic:          # (a response goes in its topic's group: the topic comes along)
                need.add(self._owner(gd.info_topic[g]))
                self._copy_fields(gd.info_topic[g], record)
            for k in _keys_in(changes):
                need.add(self._owner(gd.from_key(k)))
        self.records = records
        if self.navfile:
            need.add(self._owner(NAVI_FORM))
        for _ck, st, x, y in self.navfile:
            for k in (st.cell(x, y) or {}).get('doors') or []:
                if k and not k.startswith('+'):
                    need.add(self._owner(gd.from_key(k)))
        for _ck, v in navs:
            need.add(self._owner(NAVI_FORM))
            for k in v.get('doors', []):
                if k and not k.startswith('+'):
                    need.add(self._owner(gd.from_key(k)))
        np_ = self.navplan
        for g in list(np_['replaced']) + [f for f, _i, _r in np_['sunk']]:
            need.add(self._owner(g))
        for g, (_i, _rec, d, _w, _c) in np_['neighbours'].items():
            need.add(self._owner(g))
            for f in [l[1] for l in d['links']] + [x[2] for x in d['doors']] + [d['world'] or d['cell']]:
                if f:
                    need.add(self._owner(f))
        for g in np_['xndp']:
            need.add(self._owner(g))
            if not self._ours(g):
                self._copy_fields(g, record)
        self.navs = navs
        try:
            mergein.plan_need(self, need)
        except mergein.CantMerge as e:
            raise CantSave(str(e))
        need.discard(self.ai)
        self.changed, self.new, self.cells, self.worlds, self.persistent_of = changed, new, cells, worlds, persistent_of
        self.places, self.renamed, self.grounds = places, renamed, grounds
        self.world_edits = world_edits
        self._edited_h = None                       # (the edited ground by grid square, for the normals at edges)
        return need

    def _nav_plan(self, navs):
        """What taking over the game's navmeshes needs (navgame.py): {primary: {cell key: the game navmesh whose
        form ID it keeps}, replaced: {game navmesh: cell key}, sunk: [(navmesh, file, record)] the cell's others,
        neighbours: {navmesh: (file, record, decoded with global form IDs, (world, x, y), cell)} the game navmeshes in
        the cells next to an exterior one written here, xndp: {door reference: (file, record)} doors naming a
        replaced navmesh, cells: cells whose records these need}."""
        gd = self.gd
        out = {'primary': {}, 'replaced': {}, 'sunk': [], 'neighbours': {}, 'xndp': {}, 'cells': set()}
        mine = set(ck for ck, _v in navs)
        for ck, v in navs:
            game = {f: (i, r) for f, i, r in navgame.cell_navmeshes(gd, gd.from_key(ck))} if not ck.startswith('+C') else {}
            rep = [gd.from_key(k) for k in v.get('replace', []) if gd.from_key(k) in game]
            if not rep:
                continue
            out['primary'][ck] = rep[0]
            for f in rep:
                out['replaced'][f] = ck
            out['sunk'] += [(f,) + game[f] for f in rep[1:]]
        for ck, _v in navs:
            if ck.startswith('+C'):
                continue
            c = gd.from_key(ck)
            if c not in gd.ext_cells:
                continue
            w = gd.ext_cells[c]
            x, y = gd.cell_grid(c)
            for dx, dy in navgame.SIDES:
                oc = gd.grid(w).get((x + dx, y + dy))
                if oc is None or gd.key(oc) in mine:
                    continue
                for f, i, rec in navgame.cell_navmeshes(gd, oc):
                    if f in out['replaced'] or f in out['neighbours']:
                        continue
                    try:
                        d = navgame.decode_global(gd, i, rec)
                    except (ValueError, struct.error, KeyError):
                        continue
                    out['neighbours'][f] = (i, rec, d, (w, x + dx, y + dy), oc)
                    out['cells'].add(oc)
        # (doors naming a replaced navmesh and triangle: in the cell, or outside in its world's persistent cell)
        look = set()
        for ck in out['primary']:
            c = gd.from_key(ck)
            look.add(c)
            if c in gd.ext_cells and gd.ext_cells[c] in gd.world_persistent:
                look.add(gd.world_persistent[gd.ext_cells[c]])
        for c in look:
            for g, (i, rec) in gd.cell_refs.get(c, {}).items():
                if rec.tag != 'REFR' or rec.flags & tes4.DELETED:
                    continue
                b = gd.plugins[i].fields(rec).get('XNDP')
                if b and len(b) >= 6 and gd.to_global(i, struct.unpack_from('<I', b)[0]) in out['replaced']:
                    out['xndp'][g] = (i, rec)
                    out['cells'].add(self._home_cell(gd.ref_cell[g], {}, rec.flags))
        return out

    def _land_fid(self, cell):
        i, rec = self.gd.land[cell]
        return self.gd.to_global(i, rec.formid)

    def _tex_link(self, key):
        # (9 Dec 2026: ground painted with a landscape texture made since Save, '+R…', stopped Save with "not enough
        # values to unpack": it was read as 'plugin:formid')
        if key.startswith('+R'):
            if key not in self.new_records:
                raise CantSave('A ground texture used on the ground (%s) is gone: paint over it or Undo.' % key)
            return self.new_records[key]
        return self.local(self.gd.from_key(key))

    CITY_LAND = 0x400

    def _borrowed(self, c):
        """Whether a city cell's ground is its parent world's in the game: it has no LAND, or only the one this plugin
        gave it (a city cell edited at an earlier Save)."""
        gd = self.gd
        if c not in gd.land:
            return True
        i, rec = gd.land[c]
        vs = gd.versions.get(gd.to_global(i, rec.formid))
        first = vs[0][0] if vs else i
        return self.ai is not None and first == self.ai

    def _parent_land_cell(self, c):
        """The parent world's cell whose ground a city cell shows (Tamriel's under Whiterun's), or None."""
        gd = self.gd
        w = gd.ext_cells.get(c)
        pw = gd.parent_world(w, 1) if w is not None else None
        xy = gd.cell_grid(c)
        if pw is None or pw == w or not xy:
            return None
        pc = gd.land_cell(pw, *xy)
        return pc if pc is not None and pc != c and pc in gd.land else None

    def _city_copies(self):
        """[(city cell, parent cell)]: the city cells holding ground this plugin gave them over a parent's ground."""
        gd = self.gd
        if self.ai is None:
            return []
        out = []
        for c, (i, _rec) in list(gd.land.items()):
            if i != self.ai or c not in gd.ext_cells or not self._borrowed(c):
                continue
            pc = self._parent_land_cell(c)
            if pc is not None:
                out.append((c, pc))
        return out

    def _ground_data(self, cell, entry, original):
        """The LAND's subrecords for the edited ground. In a world that borrows its parent's ground (the walled cities)
        DATA carries 0x400, as every one of the game's own LAND there does (55 of 55; none of Tamriel's 11,186) and
        Whiterun Expansion's do: without it the game walks on the ground but doesn't draw it."""
        subs = land.encode(entry, original, self._tex_link, self._beyond(cell))
        w = self.gd.ext_cells.get(cell)
        if w is not None and self.gd.parent_world(w, 1) is not None:
            subs = [(t, struct.pack('<I', struct.unpack('<I', b)[0] | self.CITY_LAND) if t == 'DATA' and len(b) == 4 else b)
                    for t, b in subs]
        return fidmap.encode(subs)

    @staticmethod
    def _edge_reader(heights_of_next):
        """beyond(r, c) for land.encode_normals: a height just past a cell's edge, from the cell next door
        (heights_of_next(dx, dy) -> its 1,089 heights or None). Its edge point is this cell's, so row -1 is its row 31
        and row 33 its row 1. Without it the normals at the edge look only inward and the game's light shows a seam."""
        last = land.SIDE - 1

        def beyond(r, c):
            dx = -1 if c < 0 else 1 if c > last else 0
            dy = -1 if r < 0 else 1 if r > last else 0
            if dx and dy:
                return None
            h = heights_of_next(dx, dy)
            if not h:
                return None
            rr = last - 1 if r < 0 else 1 if r > last else r
            cc = last - 1 if c < 0 else 1 if c > last else c
            return h[rr * land.SIDE + cc]
        return beyond

    def _beyond(self, cell):
        """The edge reader for a cell of the game's worlds: the cell next door as this save writes it, else as the
        load order has it."""
        gd = self.gd
        w, xy = gd.ext_cells.get(cell), gd.cell_grid(cell)
        if w is None or not xy:
            return None
        if getattr(self, '_edited_h', None) is None:
            self._edited_h = {}
            for c, e in self.grounds:
                cw, cxy = gd.ext_cells.get(c), gd.cell_grid(c)
                if cw is not None and cxy and e.get('h'):
                    self._edited_h[(cw, cxy[0], cxy[1])] = e['h']
        seen = {}

        def heights(dx, dy):
            k = (w, xy[0] + dx, xy[1] + dy)
            if k not in seen:
                h = self._edited_h.get(k)
                if h is None:
                    try:
                        got = gd.land_at(*k)
                        v = gd.plugins[got[0]].fields(got[1]).get('VHGT') if got else None
                        h = land.heights_of(v) if v and len(v) >= 4 + land.SIDE * land.SIDE else None
                    except Exception:           # (a neighbour that can't be read: the edge looks inward)
                        h = None
                seen[k] = h
            return seen[k]
        return self._edge_reader(heights)

    def _set_hidden(self, cell, entry):
        """The cell's hidden ground quarters (XCLC land flags, low 4 bits) as the edit has them."""
        if 'hide' not in entry:
            return
        hit = self.byform.get(self.local(cell))
        if not hit:
            return
        r = hit[0]
        subs = list(tes4.iter_subrecords(r.data()))
        out, changed = [], False
        for t, b in subs:
            if t == 'XCLC' and len(b) >= 12:
                flags = struct.unpack_from('<I', b, 8)[0]
                new = (flags & ~0xF) | (int(entry['hide']) & 0xF)
                if new != flags:
                    b = b[:8] + struct.pack('<I', new) + b[12:]
                    changed = True
            out.append((t, b))
        if changed:
            r.set_data(fidmap.encode(out))

    def _write_ground(self, cell, entry):
        """A cell's ground as edited: its LAND (the game's, overridden, or the active file's own) laid out anew; a
        city cell that borrowed its parent's ground gets a new LAND of its own (form ID given in build)."""
        gd = self.gd
        if cell not in gd.land:
            xy = gd.cell_grid(cell)
            shown = gd.land_at(gd.ext_cells[cell], *xy) if xy else None
            original = []
            if shown:
                original = [(t, b) for t, b in tes4.iter_subrecords(gd.plugins[shown[0]].data(shown[1]))
                            if t not in ('BTXT', 'ATXT', 'VTXT')]
            fid = self.place_fid['#' + gd.key(cell)]
            r = plugintree.Rec.packed('LAND', 0, fid, self._ground_data(cell, entry, original))
            kids = self._cell_children(cell)
            self._sub(kids, tes4.G_CELL_TEMPORARY, self.local(cell), front=False).kids.insert(0, r)
            self.byform[fid] = (r, None)
            return
        lf = self._land_fid(cell)
        i, rec = gd.land[cell]
        if self._ours(lf):
            r, _holder = self.byform[self.local(lf)]
            r.set_packed(self._ground_data(cell, entry, list(tes4.iter_subrecords(r.data()))))
            return
        original = [(t, b) for t, b in tes4.iter_subrecords(gd.plugins[i].data(rec)) if t not in ('BTXT', 'ATXT', 'VTXT')]
        data = self._ground_data(cell, entry, original)
        head = struct.pack('<4sIII', b'LAND', 0, rec.flags & ~tes4.COMPRESSED, self.local(lf)) + _flags_version(gd, i, rec)
        # (stored compressed, as the game keeps all its ground)
        r = plugintree.Rec('LAND', (rec.flags & ~tes4.COMPRESSED) | tes4.COMPRESSED, self.local(lf), head, plugintree.pack(data))
        kids = self._cell_children(cell)
        self._sub(kids, tes4.G_CELL_TEMPORARY, self.local(cell), front=False).kids.insert(0, r)
        self.byform[self.local(lf)] = (r, None)

    def _home_cell(self, cell, entry, flags):
        """Where a reference is written: a linked door outside goes in its world's always-loaded cell, as the
        game keeps every persistent reference of a worldspace."""
        gd = self.gd
        persistent = self._persistent(flags, entry)
        if persistent and cell in gd.ext_cells:
            return gd.world_persistent.get(gd.ext_cells[cell], cell)
        if not persistent:              # (made not persistent: from the world's always-loaded cell to its grid cell)
            world = next((w for w, c in gd.world_persistent.items() if c == cell), None)
            if world is not None:
                p = entry.get('p') or [0, 0]
                return gd.grid(world).get((int(p[0] // gd.CELL_SIZE), int(p[1] // gd.CELL_SIZE)), cell)
            # (moved outside across a cell's border: filed in the grid cell it now stands in, or the game draws and
            # loads it with its old cell; Black Marsh, 12 Dec 2026: 417 things stood more than 64 outside their cell)
            if cell in gd.ext_cells and entry.get('p'):
                p = entry['p']
                at = gd.grid(gd.ext_cells[cell]).get((int(p[0] // gd.CELL_SIZE), int(p[1] // gd.CELL_SIZE)))
                if at is not None:
                    return at
        return cell

    def _persistent(self, flags, entry):
        """Whether a reference is written persistent: as its record was, or as its properties now say; a linked
        door always is."""
        props = entry.get('props') or {}
        was = bool(flags & tes4.PERSISTENT)
        return bool(entry.get('tel')) or (bool(props['persistent']) if 'persistent' in props else was)

    def _ours(self, g):
        """Whether the record that wins for form g is the active file's own copy (it's in the tree already), or a
        merged plugin's (copied into the tree before the edits are written)."""
        return (self.ai is not None and self.gd.forms[g][0] == self.ai) or g in self.merged_forms

    # ---------- form IDs as this plugin writes them ----------

    def local(self, g):
        m = self.merge_map.get(g)
        if m is not None:
            return m
        o = self._owner(g)
        if o in self.merging:
            raise CantSave('%s points at %s, which isn\'t in %s: merging can\'t give it a form ID.'
                           % (self.name, self.gd.key(g), os.path.basename(self.gd.plugins[o].path)))
        if o == self.ai:
            return (len(self.masters) << 24) | (g & 0xFFFFFF)
        name = self.gd.names[o]
        return (self.master_index[name] << 24) | (g & 0xFFFFFF)

    # ---------- the tree ----------

    def _header_data(self, count, next_id, old=None):
        out = [('HEDR', struct.pack('<fiI', HEADER_VERSION, count, next_id))]
        h = getattr(self.edits, 'meta', {}).get('$header')
        if h:                               # (Plugin details: author and description, as the CK's File > Data sets them)
            self.author, self.description = h.get('author', self.author), h.get('description', self.description)
            if old is not None:
                old = [(t, b) for t, b in old if t not in ('CNAM', 'SNAM')]
                at = next((n for n, (t, _b) in enumerate(old) if t not in ('HEDR', 'OFST', 'DELE')), len(old))
                extra = [('CNAM', tes4.text_bytes(self.author))]
                if self.description:
                    extra.append(('SNAM', tes4.text_bytes(self.description)))
                old[at:at] = extra
        if old is None:
            out.append(('CNAM', tes4.text_bytes(self.author)))
            if self.description:
                out.append(('SNAM', tes4.text_bytes(self.description)))
            for m in self.masters:
                out += [('MAST', tes4.name_bytes(m, 'master')), ('DATA', b'\0' * 8)]
        else:
            out += [(t, b) for t, b in old if t != 'HEDR']
        return fidmap.encode(out)

    def _find_kids_after(self, parent, rec, gtype, label):
        """The group of gtype/label just after rec in parent's kids, made if missing."""
        kids = parent.kids
        at = kids.index(rec)
        for k in kids[at + 1:]:
            if k.__class__ is plugintree.Group:
                if k.gtype == gtype and k.label == label:
                    return k
                if k.gtype not in (tes4.G_CELL_CHILDREN, tes4.G_WORLD_CHILDREN, tes4.G_TOPIC_CHILDREN):
                    break
            else:
                break
        g = plugintree.Group(label, gtype)
        kids.insert(at + 1, g)
        return g

    def _sub(self, parent, gtype, label, front=False):
        for k in parent.kids:
            if k.__class__ is plugintree.Group and k.gtype == gtype and k.label == label:
                return k
        g = plugintree.Group(label, gtype)
        if front:
            parent.kids.insert(0, g)
        else:
            parent.kids.append(g)
        return g

    _KEY_IN_TEXT = re.compile(r'"(\+[RC]?[0-9A-F]{6})"')

    def _keys_saved(self, changes):
        """changes with the unsaved keys ('+…' things, '+R…' records, '+C…' places) inside a script's text properties
        (the quest flow's Flow, Changes over time's Change: JSON the scripts carry) written as this Save names them.
        After Save the flow had still held '+' keys, so every step it named said "Save first" again (an agent's mod,
        4 Dec 2026)."""
        v = changes.get('VMAD') if isinstance(changes, dict) else None
        if not v or not any(p.get('type') == 2 and isinstance(p.get('value'), str) and '"+' in p['value']
                            for sc in v.get('scripts') or [] for p in sc.get('props') or []):
            return changes

        def saved(m):
            k = m.group(1)
            f = (self.new_records.get(k) if k.startswith('+R') else self.place_fid.get(k) if k.startswith('+C')
                 else (getattr(self, 'made', None) or {}).get(k))
            return '"%s:%06X"' % (self.name, f & 0xFFFFFF) if f else m.group(0)
        v = copy.deepcopy(v)
        for sc in v.get('scripts') or []:
            for p in sc.get('props') or []:
                if p.get('type') == 2 and isinstance(p.get('value'), str) and '"+' in p['value']:
                    p['value'] = self._KEY_IN_TEXT.sub(saved, p['value'])
        return dict(changes, VMAD=v)

    def _write_record(self, g, changes):
        """A record with its plain fields changed (schema.py): the load order's own copied in (or the active file's
        own changed in place), the changes laid over, in its type's top group."""
        gd = self.gd
        changes = self._keys_saved(changes)
        lf = self.local(g)
        text = tes4.text_bytes
        fid_of = self._rec_fid
        hit = self.byform.get(lf) if self._ours(g) else None
        if hit:
            r = hit[0]
            fields = schema.apply(r.tag, list(tes4.iter_subrecords(r.data())), changes, fid_of, text)
            nf = schema.base_flags(r.tag, r.flags, changes)
            r.set_data(fidmap.encode(fields), (nf | 0x20) if changes.get('_deleted') else (nf if nf != r.flags else None))
            return
        i, rec, fields = self._copy_fields(g, self.local)
        fields = schema.apply(rec.tag, fields, changes, fid_of, text)
        # (taken away: '_deleted' marks it deleted, as the CK deletes a record of a master; its fields kept)
        flags = schema.base_flags(rec.tag, rec.flags & ~tes4.COMPRESSED, changes) | (0x20 if changes.get('_deleted') else 0)
        head = struct.pack('<4sIII', rec.tag.encode(), 0, flags, lf) + _flags_version(gd, i, rec)
        r = plugintree.Rec(rec.tag, flags, lf, head, fidmap.encode(fields))
        holder = self._info_group(gd.info_topic[g]) if rec.tag == 'INFO' else self.tree.top(rec.tag, ORDER)
        holder.kids.append(r)
        self.byform[lf] = (r, holder)

    def _set_scripts(self, fields, entry):
        """A reference's VMAD as its entry has it ('vmad': vmad.py's shape; no scripts = no VMAD), right after its
        editor ID."""
        if 'vmad' not in entry:
            return fields
        fields = [(t, b) for t, b in fields if t != 'VMAD']
        v = entry['vmad']
        if v and v.get('scripts'):
            at = 1 if fields and fields[0][0] == 'EDID' else 0
            fields.insert(at, ('VMAD', vmad.encode(v, self._rec_fid)))
        return fields

    def _ref_fid(self, k):
        """A key a reference's properties hold, as this plugin writes it: a thing placed in these edits, a new
        record, or the load order's form."""
        if k.startswith('+R'):
            return self._rec_fid(k)
        if k.startswith('+'):
            if k not in self.made:
                raise CantSave('A reference points at %s, which is gone (undone or deleted).' % k)
            return self.made[k]
        return self.local(self.gd.from_key(k))

    def _set_props(self, fields, entry):
        """The reference's changed properties (owner, lock, enable parent, linked refs…: refprops.py) laid over."""
        return refprops.apply(fields, entry.get('props'), self._ref_fid,
                              tes4.text_bytes)

    def _rec_fid(self, k):
        """A record key in a changed field as this plugin writes it: a new record's own form ID, or the load order's."""
        if not k:
            return 0
        if k.startswith('+') and not k.startswith('+R'):    # (a thing placed since Save, or an interior of one's own:
            got = self.place_fid.get(k) if k.startswith('+C') else self.made.get(k)    # a vendor's chest and shop)
            if got is None:
                raise CantSave('A record points at %s, which is gone (undone or deleted).' % k)
            return got
        return self.new_records[k] if k.startswith('+R') else self.local(self.gd.from_key(k))

    def _write_new_record(self, key, e):
        """A new record: its source's fields (form IDs re-pointed), its changes and editor ID laid over, under a form
        ID of this plugin's own."""
        gd = self.gd
        e = self._keys_saved(e)
        src = gd.from_key(e['_from'])
        i, rec, fields = self._copy_fields(src, self.local)
        tag = rec.tag
        if e.get('_build'):                 # (made whole, not copied: a static collection, a merged static)
            import madeforms
            tag, fields = madeforms.build(e, self._rec_fid)
            flags = 0
        else:
            fields = schema.apply(rec.tag, fields, e, self._rec_fid, tes4.text_bytes)
            flags = schema.base_flags(rec.tag, rec.flags & ~(tes4.COMPRESSED | 0x20), e)       # (0x20: deleted)
        fid = self.new_records[key]
        head = struct.pack('<4sIII', tag.encode(), 0, flags, fid) + _flags_version(gd, i, rec)
        r = plugintree.Rec(tag, flags, fid, head, fidmap.encode(fields))
        holder = self._info_group(self._topic_of(src, e)) if tag == 'INFO' else self.tree.top(tag, ORDER)
        holder.kids.append(r)
        self.byform[fid] = (r, holder)

    def _topic_of(self, src, e):
        """A new response's topic: the one it was put under ('_topic': a key, '+R…' for a new topic), else its
        source's. A global form ID, or a new topic's key."""
        t = e.get('_topic')
        if t:
            return t if t.startswith('+R') else self.gd.from_key(t)
        return self.gd.info_topic[src]

    def _info_group(self, topic):
        """The group a topic's responses go in, in this plugin (right after the topic's record in the DIAL top group);
        the topic itself copied in first when the plugin hasn't got it."""
        gd = self.gd
        top = self.tree.top('DIAL', ORDER)
        tfid = self.new_records[topic] if isinstance(topic, str) else self.local(topic)
        hit = self.byform.get(tfid)
        if hit is None:
            i, rec, fields = self._copy_fields(topic, self.local)
            head = struct.pack('<4sIII', b'DIAL', 0, rec.flags & ~tes4.COMPRESSED, tfid) + _flags_version(gd, i, rec)
            hit = (plugintree.Rec('DIAL', rec.flags & ~tes4.COMPRESSED, tfid, head, fidmap.encode(fields)), top)
            top.kids.append(hit[0])
            self.byform[tfid] = hit
        rec, holder = hit
        kids = holder.kids if holder is not None else top.kids
        at = kids.index(rec)
        nxt = kids[at + 1] if at + 1 < len(kids) else None
        if nxt.__class__ is plugintree.Group and nxt.gtype == tes4.G_TOPIC_CHILDREN and nxt.label == tfid:
            return nxt
        g = plugintree.Group(tfid, tes4.G_TOPIC_CHILDREN)
        kids.insert(at + 1, g)
        return g

    def _topic_counts(self):
        """Every topic in this plugin gets TIFC = the responses it holds here (as the CK writes it)."""
        top = next((t for t in self.tree.tops if t.label == plugintree.type_label('DIAL')), None)
        if top is None:
            return
        for n, k in enumerate(top.kids):
            if k.__class__ is plugintree.Group or k.tag != 'DIAL':
                continue
            nxt = top.kids[n + 1] if n + 1 < len(top.kids) else None
            count = sum(1 for x in nxt.kids if x.__class__ is not plugintree.Group) \
                if nxt.__class__ is plugintree.Group and nxt.gtype == tes4.G_TOPIC_CHILDREN else 0
            fields = list(tes4.iter_subrecords(k.data()))
            want = struct.pack('<I', count)
            if next((b for t, b in fields if t == 'TIFC'), None) != want:
                fields = [(t, b) for t, b in fields if t != 'TIFC'] + [('TIFC', want)]
                k.set_data(fidmap.encode(fields))

    def _copy_rec(self, g):
        i, rec, fields = self._copy_fields(g, self.local)
        if rec.tag == 'WRLD':
            # (OFST: where the master's cells lie inside the master file; this file's own is worked out at the end,
            # _cell_tables)
            fields = [(t, b) for t, b in fields if t != 'OFST']
        if g in self.rename_cells:
            fields = [('EDID', self.rename_cells[g].encode('ascii') + b'\0')] + [(t, b) for t, b in fields if t != 'EDID']
        if g in self.retitle:
            fields = [(t, b) for t, b in fields if t != 'FULL']
            fields.insert(1 if fields and fields[0][0] == 'EDID' else 0, ('FULL', tes4.text_bytes(self.retitle[g])))
        if g in self.cell_props:                # (the Cell properties card's changes)
            fields = cellprops.apply(fields, self.cell_props[g], self._rec_fid)
        head = struct.pack('<4sIII', rec.tag.encode(), 0, rec.flags & ~tes4.COMPRESSED, self.local(g)) + \
            _flags_version(self.gd, i, rec)
        return plugintree.Rec(rec.tag, rec.flags & ~tes4.COMPRESSED, self.local(g), head, fidmap.encode(fields))

    def _place(self, g, make_parent):
        """The tree's record for global form g (a CELL or WRLD), copied in where make_parent() says when missing;
        returns (record, the group holding it)."""
        lf = self.local(g)
        hit = self.byform.get(lf)
        if hit:
            return hit
        parent = make_parent()
        rec = self._copy_rec(g)
        parent.kids.append(rec)
        self.byform[lf] = (rec, parent)
        return rec, parent

    def _world_children(self, w):
        top = self.tree.top('WRLD', ORDER)
        rec, parent = self._place(w, lambda: top)
        return self._find_kids_after(parent, rec, tes4.G_WORLD_CHILDREN, self.local(w))

    def _cell_children(self, c):
        gd = self.gd
        if c in gd.interiors:
            def parent():
                obj = self.local(c) & 0xFFFFFF
                block = self._sub(self.tree.top('CELL', ORDER), tes4.G_INT_BLOCK, obj % 10)
                return self._sub(block, tes4.G_INT_SUBBLOCK, (obj // 10) % 10)
        elif c in self.persistent_of:
            wkids = self._world_children(self.persistent_of[c])

            def parent():
                return wkids
        else:
            wkids = self._world_children(gd.ext_cells[c])
            x, y = gd.cell_grid(c)

            def parent():
                lab = lambda a, b: struct.unpack('<I', struct.pack('<hh', b, a))[0]
                block = self._sub(wkids, tes4.G_EXT_BLOCK, lab(x // 32, y // 32))
                return self._sub(block, tes4.G_EXT_SUBBLOCK, lab(x // 8, y // 8))
        rec, holder = self._place(c, parent)
        if c in self.persistent_of and holder.kids.index(rec) != 0:
            # (a world's persistent cell comes first in its children, before the blocks)
            kids_group = self._find_kids_after(holder, rec, tes4.G_CELL_CHILDREN, self.local(c))
            holder.kids.remove(rec)
            holder.kids.remove(kids_group)
            holder.kids[0:0] = [rec, kids_group]
            return kids_group
        return self._find_kids_after(holder, rec, tes4.G_CELL_CHILDREN, self.local(c))

    def _place_children(self, key):
        """The children group of a place of the mod's own (its CELL made on first need)."""
        fid = self.place_fid[key]
        hit = self.byform.get(fid)
        if hit:
            return self._find_kids_after(hit[1], hit[0], tes4.G_CELL_CHILDREN, fid)
        pl = self.edits.places[key]
        fields = []
        if pl.get('like'):
            _i, _rec, fields = self._copy_fields(self.gd.from_key(pl['like']), self.local)
            # (its look and sound; not whose it is, where it is or what it's part of)
            fields = [(t, b) for t, b in fields if t in ('DATA', 'XCLL', 'LTMP', 'LNAM', 'XCAS', 'XCMO', 'XCIM', 'XCWT', 'XCLW')]
        if not any(t == 'DATA' for t, _b in fields):
            fields.insert(0, ('DATA', struct.pack('<H', 0x1)))
        fields = [('EDID', pl['edid'].encode('ascii') + b'\0'), ('FULL', tes4.text_bytes(pl.get('name')))] + fields
        if pl.get('props'):                     # (the Cell properties card's changes)
            fields = cellprops.apply(fields, pl['props'], self._rec_fid)
        rec = plugintree.Rec.new('CELL', 0, fid, fidmap.encode(fields))
        obj = fid & 0xFFFFFF
        block = self._sub(self.tree.top('CELL', ORDER), tes4.G_INT_BLOCK, obj % 10)
        sub = self._sub(block, tes4.G_INT_SUBBLOCK, (obj // 10) % 10)
        sub.kids.append(rec)
        self.byform[fid] = (rec, sub)
        return self._find_kids_after(sub, rec, tes4.G_CELL_CHILDREN, fid)

    def _world_edit(self, g, v):
        """A worldspace of the load order renamed or given other properties: its record in this file (copied in on its
        own when nothing else brought it), the changes laid over."""
        rec, _holder = self._place(g, lambda: self.tree.top('WRLD', ORDER))
        fields = list(tes4.iter_subrecords(rec.data()))
        if v.get('edid'):
            fields = [('EDID', v['edid'].encode('ascii') + bytes(1))] + [(t, b) for t, b in fields if t != 'EDID']
        if 'name' in v:
            fields = [(t, b) for t, b in fields if t != 'FULL']
            at = next((n for n, (t, _b) in enumerate(fields) if t not in ('EDID', 'RNAM', 'MHDT')), len(fields))
            fields.insert(at, ('FULL', tes4.text_bytes(v['name'])))
        if v.get('wprops'):
            fields = worldprops.apply(fields, v['wprops'], self._rec_fid)
        rec.set_data(fidmap.encode(fields))

    WORLD_KEEP = ('CNAM', 'NAM2', 'NAM3', 'NAM4', 'ZNAM', 'NAMA', 'DATA', 'LTMP', 'INAM')

    def _world_build(self, key):
        """A new worldspace: its record (the climate, water and music of `like`'s; its own heights and bounds),
        its always-loaded cell, and size x size cells of flat land round the middle, each painted `ltex`."""
        import relief
        pl = self.edits.places[key]
        h = float(pl['height'])
        water = pl.get('water')
        x0, y0, x1, y1 = relief.bounds(pl)          # (a height map world's own size, else size x size)
        fields = []
        if pl.get('like'):
            _i, _rec, got = self._copy_fields(self.gd.from_key(pl['like']), self.local)
            fields = [(t, b) for t, b in got if t in self.WORLD_KEEP]
        if not pl.get('relief'):                    # (a small world: no distant map needed; a landmass keeps its model's)
            fields = [(t, b) for t, b in fields if t != 'DATA'] + [('DATA', b'\x01')]
        fields += [('DNAM', struct.pack('<2f', h - 2048, water if water is not None else -14000.0)),
                   ('NAM0', struct.pack('<2f', x0 * 4096.0, y0 * 4096.0)),
                   ('NAM9', struct.pack('<2f', (x1 + 1) * 4096.0, (y1 + 1) * 4096.0))]
        fields = [('EDID', pl['edid'].encode('ascii') + b'\0'), ('FULL', tes4.text_bytes(pl.get('name')))] + fields
        if pl.get('wprops'):                    # (the World properties card's changes)
            fields = worldprops.apply(fields, pl['wprops'], self._rec_fid)
        wfid = self.place_fid[key]
        top = self.tree.top('WRLD', ORDER)
        wrec = plugintree.Rec.new('WRLD', 0, wfid, fidmap.encode(fields))
        top.kids.append(wrec)
        self.byform[wfid] = (wrec, top)
        kids = self._find_kids_after(top, wrec, tes4.G_WORLD_CHILDREN, wfid)
        # the always-loaded cell first
        pfid = self.place_fid[key + '|persistent']
        prec = plugintree.Rec.new('CELL', tes4.PERSISTENT, pfid, fidmap.encode([('DATA', struct.pack('<H', 0x2)),
                                                                                   ('XCLC', struct.pack('<iiI', 0, 0, 0))]))
        kids.kids.insert(0, prec)
        self.byform[pfid] = (prec, kids)
        self.world_cell_kids[key + '|persistent'] = self._find_kids_after(kids, prec, tes4.G_CELL_CHILDREN, pfid)
        lab = lambda a, b: struct.unpack('<I', struct.pack('<hh', b, a))[0]
        ltex = self.local(self.gd.from_key(pl['ltex'])) if pl.get('ltex') else 0
        flat = {'h': [h] * 1089, 'c': None, 'q': [{'bkey': 'ltex' if ltex else None, 'layers': []} for _ in range(4)]}
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                ck = '%s|%d,%d' % (key, x, y)
                cfid, lfid = self.place_fid[ck], self.place_fid[ck + '|land']
                cf = [('DATA', struct.pack('<H', 0x2 if water is not None else 0x0)), ('XCLC', struct.pack('<iiI', x, y, 0))]
                if water is not None:
                    cf.append(('XCLW', struct.pack('<f', water)))
                crec = plugintree.Rec.new('CELL', 0, cfid, fidmap.encode(cf))
                block = self._sub(kids, tes4.G_EXT_BLOCK, lab(x // 32, y // 32))
                sub = self._sub(block, tes4.G_EXT_SUBBLOCK, lab(x // 8, y // 8))
                sub.kids.append(crec)
                self.byform[cfid] = (crec, sub)
                ckids = self._find_kids_after(sub, crec, tes4.G_CELL_CHILDREN, cfid)
                temp = self._sub(ckids, tes4.G_CELL_TEMPORARY, cfid)
                edited = self.edits.land.get('#' + ck)

                def next_door(dx, dy, x=x, y=y):
                    if not (x0 <= x + dx <= x1 and y0 <= y + dy <= y1):
                        return None
                    e = self.edits.land.get('#%s|%d,%d' % (key, x + dx, y + dy))
                    return e['h'] if e and e.get('h') else relief.base_heights(pl, x + dx, y + dy)
                beyond = self._edge_reader(next_door)
                painted = relief.quarters(pl, x, y, lambda _k: None) if pl.get('relief') else None
                base = dict(flat, h=relief.base_heights(pl, x, y), q=painted or flat['q']) if pl.get('relief') else flat
                ground = fidmap.encode(land.encode(edited, [], self._tex_link, beyond)) if edited else \
                    fidmap.encode(land.encode(base, [], self._tex_link if painted else (lambda _k: ltex), beyond))
                temp.kids.append(plugintree.Rec.packed('LAND', 0, lfid, ground))
                self.world_cell_kids[ck] = ckids
                if key in self.dress_files:
                    self._write_dress(key, x, y, temp)

    def _write_dress(self, key, x, y, temp):
        """A dressed world's things of one cell, as plain REFRs (NAME, XSCL when not 1, DATA) in its temporary group:
        straight from the file's records, no thing decoded into the edits' shape (300,000 of them)."""
        d = self.dress_files[key]
        got = d.index.get((x, y))
        if not got:
            return
        names = getattr(self, '_dress_names', {}).get(key)
        if names is None:
            names = [self.new_records[b] if b.startswith('+R') else self.local(self.gd.from_key(b)) for b in d.bases]
            self.__dict__.setdefault('_dress_names', {})[key] = names
        first, count = got
        over = {n for (ox, oy, n) in self.dress_over.get(key, ()) if (ox, oy) == (x, y)}
        fid0 = self.dress_fid[key] + first
        rec_ = worlddress.REC
        pk_i, pk_f, pk_6 = struct.Struct('<I').pack, struct.Struct('<f').pack, struct.Struct('<6f').pack
        kids = temp.kids
        for n in range(count):
            if n in over:
                continue
            r = rec_.unpack_from(d.data, (first + n) * rec_.size)
            body = b'NAME\x04\x00' + pk_i(names[r[0]])
            if r[7] != 1000:
                body += b'XSCL\x04\x00' + pk_f(r[7] / 1000.0)
            body += b'DATA\x18\x00' + pk_6(*worlddress.unpack_p(r))
            kids.append(plugintree.Rec.new('REFR', 0, fid0 + n, body))

    def _ref_group(self, c, persistent):
        if isinstance(c, str) and '|' in c:
            # (a cell of a worldspace of the mod's own; what's persistent goes in the world's always-loaded cell)
            world = c.split('|')[0]
            if persistent:
                c = world + '|persistent'
            kids = self.world_cell_kids[c]
            fid = self.place_fid[c]
            return self._sub(kids, tes4.G_CELL_PERSISTENT if persistent else tes4.G_CELL_TEMPORARY, fid, front=persistent)
        if isinstance(c, str):
            kids = self._place_children(c)
            return self._sub(kids, tes4.G_CELL_PERSISTENT if persistent else tes4.G_CELL_TEMPORARY, self.place_fid[c], front=persistent)
        kids = self._cell_children(c)
        return self._sub(kids, tes4.G_CELL_PERSISTENT if persistent else tes4.G_CELL_TEMPORARY,
                         self.local(c), front=persistent)

    def _door_fid(self, key):
        """A door's form ID as this plugin writes it: one placed in these edits, or one the load order has."""
        return self.made[key] if key.startswith('+') else self.local(self.gd.from_key(key))

    def _set_place(self, fields, entry):
        """DATA (position, turn) and XSCL (scale) as the entry has them; XSCL goes when the scale is 1. A link
        ('tel') sets XTEL (where it leads and where you arrive) or, None, takes it away."""
        if 'tel' in entry:
            fields = [(t, b) for t, b in fields if t != 'XTEL']
            tel = entry['tel']
            if tel:
                xtel = struct.pack('<I6fI', self._door_fid(tel['door']), *[float(v) for v in tel['p']], 0)
                at = next((n for n, (t, _b) in enumerate(fields) if t in ('XSCL', 'DATA')), len(fields))
                fields.insert(at, ('XTEL', xtel))
        p = [float(v) for v in entry['p']]
        if entry.get('removed'):
            p[2] = SUNK_Z
            fields = [(t, b) for t, b in fields if t != 'XESP']
        s = float(entry.get('s', 1.0))
        out = []
        for t, b in fields:
            if t in ('XSCL', 'DATA'):
                continue
            out.append((t, b))
        if abs(s - 1.0) > 1e-6:
            out.append(('XSCL', struct.pack('<f', s)))
        out.append(('DATA', struct.pack('<6f', *p)))
        b = entry.get('base')           # (rooms, portals and occlusion planes: rooms.py)
        kind = rooms.kind_of_base(self.gd.edid(self.gd.from_key(b))) if b and not b.startswith('+R') else None
        return rooms.apply(out, entry, self._door_fid, kind, new=bool(b))

    # ---------- writing ----------

    def build(self):
        try:
            return self._build()
        except tes4.CantName as e:          # (a name the format can't spell: a sentence, not a traceback)
            raise CantSave(str(e))

    def _build(self):
        gd = self.gd
        need = self.plan()
        if self.exists:
            self.tree = plugintree.Plugin.read(self.path)
            old_head = list(tes4.iter_subrecords(self.tree.header.raw))
            self.masters = [tes4.zstr(b) for t, b in old_head if t == 'MAST']
            have = {m.lower() for m in self.masters}
            missing = [gd.plugins[o].path for o in need if gd.names[o] not in have]
            hedr = next((b for t, b in old_head if t == 'HEDR'), b'')
            next_id = struct.unpack_from('<I', hedr, 8)[0] if len(hedr) >= 12 else 0x800
            if missing and self.ai is None:
                raise CantSave('%s would need %s as a master, and it isn\'t loaded to be given new ones: load it as '
                               'the active file first.' % (self.name, ', '.join(os.path.basename(m) for m in missing)))
            try:
                # (masters it needs now, less the plugins merged into it: every form ID in it re-pointed to match)
                now = mergein.masters_after(self, self.masters, need)
                if now is not None:
                    was, old_own = self.masters, len(self.masters)
                    self.masters = now
                    self.master_index = {m.lower(): n for n, m in enumerate(self.masters)}
                    ids = [r.formid & 0xFFFFFF for r, _p, _g in self.tree.records() if r.formid >> 24 == old_own]
                    next_id = max([next_id, LIGHT_FIRST] + [x + 1 for x in ids])
                    next_id = self._merge_next = mergein.allocate(self, len(self.masters) << 24, next_id)
                    old_head = mergein.remaster(self, old_head, was)
            except mergein.CantMerge as e:
                raise CantSave(str(e))
            flags = self.tree.header.flags
            if flags & tes4.LIGHT:
                self.light = True       # (a light .esp, ESP-FE, keeps the light plugin's limit at every Save, not only an .esl)
            if flags & tes4.LOCALIZED:
                # (its text comes back from its strings files into the tree, and goes out again at the end with its
                # string IDs kept: localize.Saving)
                self.loc = localize.Saving(self, gd.lang)
        else:
            old_head = None
            self.masters = [os.path.basename(gd.plugins[o].path) for o in sorted(need)]
            next_id = LIGHT_FIRST
            flags = self._new_flags()
            self.tree = plugintree.Plugin.empty(b'', flags)
        self.master_index = {m.lower(): n for n, m in enumerate(self.masters)}
        self.byform = self.tree.by_form()
        own = len(self.masters) << 24
        ids = [f & 0xFFFFFF for f in self.byform if f >> 24 == len(self.masters)]
        next_id = max([next_id, LIGHT_FIRST] + [x + 1 for x in ids])
        if getattr(self, '_merge_next', None) is None:
            next_id = mergein.allocate(self, own, next_id)

        # form IDs for what's new, first: links may point at a door placed in these same edits
        made, self.place_fid, self.world_cell_kids = {}, {}, {}
        for key, pl in sorted(self.places):
            self.place_fid[key] = own | next_id
            next_id += 1
            if pl['kind'] == 'world':
                self.place_fid[key + '|persistent'] = own | next_id
                next_id += 1
                for x, y in relief.cells(pl):           # (a height map world's own size, else size x size)
                    ck = '%s|%d,%d' % (key, x, y)
                    self.place_fid[ck] = own | next_id
                    self.place_fid[ck + '|land'] = own | (next_id + 1)
                    next_id += 2
        self.dress_fid = {}
        for key, d in sorted(self.dress_files.items()):     # (a dressed world's things: one block of form IDs, in file order)
            self.dress_fid[key] = own | next_id
            next_id += d.count
        for key, _e in sorted(self.new, key=lambda kv: kv[0]):
            made[key] = own | next_id
            next_id += 1
        self.new_records = {}
        for key, _e in self.fresh:                  # (new records: copies made in these edits)
            self.new_records[key] = own | next_id
            next_id += 1
        for cell, _entry in self.grounds:           # (city cells given ground of their own)
            if cell not in gd.land:
                self.place_fid['#' + gd.key(cell)] = own | next_id
                next_id += 1
        self.nav_fid = {}
        for ck, _v in self.navs:                    # (generated navmeshes; one taking the game's place keeps its form ID)
            if ck in self.navplan['primary']:
                self.nav_fid[ck] = self.local(self.navplan['primary'][ck])
                continue
            self.nav_fid[ck] = own | next_id
            next_id += 1
        for ck, v in self.navs:                     # (a cell's separate navmeshes: a form ID each)
            for j in range(len(v.get('extra') or [])):
                self.nav_fid[(ck, j + 1)] = own | next_id
                next_id += 1
        for ck, _st, _x, _y in self.navfile:        # (a world navmesh job's cells)
            self.nav_fid[ck] = own | next_id
            next_id += 1
        self.made = made
        try:
            mergein.write(self, ORDER)              # (the merged plugins' records, before edits that may change them)
        except mergein.CantMerge as e:
            raise CantSave(str(e))

        # renamed places of the load order: their record with the new editor ID and name
        for g, v in self.renamed:
            # (renamed, and/or its properties changed in the Cell properties card ('props'); a wilderness cell
            # keeps having no editor ID)
            if self._ours(g):
                r, _holder = self.byform[self.local(g)]
                fields = list(tes4.iter_subrecords(r.data()))
                if v.get('edid'):
                    fields = [('EDID', v['edid'].encode('ascii') + b'\0')] + [(t, b) for t, b in fields if t != 'EDID']
                if 'name' in v:
                    fields = [(t, b) for t, b in fields if t != 'FULL']
                    fields.insert(1 if fields and fields[0][0] == 'EDID' else 0,
                                  ('FULL', tes4.text_bytes(v['name'])))
                if v.get('props'):
                    fields = cellprops.apply(fields, v['props'], self._rec_fid)
                r.set_data(fidmap.encode(fields))
            else:
                if v.get('edid'):
                    self.rename_cells[g] = v['edid']
                if 'name' in v:
                    self.retitle[g] = v['name']
                if v.get('props'):
                    self.cell_props[g] = v['props']
                self._cell_children(g)
        for g, v in self.world_edits:           # (the World properties card's changes, and renamed worlds)
            self._world_edit(g, v)
        for key, pl in self.places:
            if pl['kind'] == 'world':
                self._world_build(key)
            else:
                self._place_children(key)
        for cell, entry in self.grounds:
            self._write_ground(cell, entry)
            self._set_hidden(cell, entry)
        for key, e in self.fresh:
            self._write_new_record(key, e)
        for g, changes in self.records:
            self._write_record(g, changes)

        # references the load order has: change, override or disable
        for g, entry in self.changed:
            i, rec = gd.forms[g]
            persistent = self._persistent(rec.flags, entry)
            # (moved to another cell (Move to another cell, the CK's way: the same form ID): its override goes in the
            # new cell's group, so the game finds it there)
            moved = entry.get('cell') and entry['cell'] != gd.key(gd.ref_cell[g])
            if moved and entry['cell'].startswith('+C') and entry['cell'].split('|')[0] not in self.edits.places:
                moved = False                   # (into a place of the mod's own that's gone: it stays where the game has it)
            if moved:
                mc = self._cell_of(entry['cell'])
                home = mc if isinstance(mc, str) else self._home_cell(mc, entry, rec.flags)
            else:
                home = self._home_cell(gd.ref_cell[g], entry, rec.flags)
                # (filed elsewhere than its record's cell: carried over a grid cell's border, or out of the world's
                # always-loaded cell: its own record moves with it)
                moved = home != gd.ref_cell[g]
            if self._ours(g):
                r, holder = self.byform[self.local(g)]
                own_new = (g >> 24) == self.ai
                if entry.get('removed') and own_new:
                    holder.kids.remove(r)
                    continue
                fields = list(tes4.iter_subrecords(r.data()))
                if moved and holder is not None:
                    holder.kids.remove(r)
                    self._ref_group(home, persistent).kids.append(r)
                    self.byform[self.local(g)] = (r, None)
            else:
                _i, _rec, fields = self._copy_fields(g, self.local)
                head = struct.pack('<4sIII', rec.tag.encode(), 0, rec.flags & ~tes4.COMPRESSED, self.local(g)) + \
                    _flags_version(gd, i, rec)
                r = plugintree.Rec(rec.tag, rec.flags & ~tes4.COMPRESSED, self.local(g), head, b'')
                self._ref_group(home, persistent).kids.append(r)
                self.byform[self.local(g)] = (r, None)
            if entry.get('base'):           # (another base put in its place: Search and replace)
                fields = [(t, struct.pack('<I', self._rec_fid(entry['base'])) if t == 'NAME' else b) for t, b in fields]
            rflags = refprops.record_flags(r.flags, entry.get('props'))
            if entry.get('removed'):
                rflags |= INITIALLY_DISABLED
            rflags = (rflags | tes4.PERSISTENT) if persistent else (rflags & ~tes4.PERSISTENT)
            r.set_data(fidmap.encode(self._set_place(self._set_props(self._set_scripts(fields, entry), entry), entry)), rflags)

        # new references
        for key, e in sorted(self.new, key=lambda kv: kv[0]):
            fid = made[key]
            if e['base'].startswith('+R'):      # (a new record made in these same edits)
                rec = self.edits.records['%' + e['base']]
                btype, name = rec['_type'], self.new_records[e['base']]
            else:
                base = gd.from_key(e['base'])
                btype, name = gd.forms[base][1].tag, self.local(base)
            tag = 'ACHR' if btype == 'NPC_' else 'REFR'
            data = fidmap.encode(self._set_place(self._set_props(self._set_scripts([('NAME', struct.pack('<I', name))], e), e), e))
            persistent = self._persistent(0, e)
            rflags = refprops.record_flags(0, e.get('props'))
            rflags = (rflags | tes4.PERSISTENT) if persistent else (rflags & ~tes4.PERSISTENT)
            r = plugintree.Rec.new(tag, rflags, fid, data)
            cell = self._cell_of(e['cell'])
            self._ref_group(cell if isinstance(cell, str) else self._home_cell(cell, e, 0), persistent).kids.append(r)
        self._write_navmeshes()
        self._swap_ground_textures()
        if self.light and next_id - 1 > LIGHT_LAST:
            raise CantSave('A light plugin (ESL) holds at most %d new records; this one would have %d.'
                           % (LIGHT_LAST - LIGHT_FIRST + 1, next_id - LIGHT_FIRST))
        if self.loc:
            self.loc.close()
        self._large_refs()
        self._cell_tables()
        self._topic_counts()
        self.tree.header.flags = flags if self.exists else self._new_flags()
        self.tree.header.raw = self._header_data(self.tree.count(), next_id, old_head)
        return made

    def _swap_ground_textures(self):
        """World > Swap ground texture (ED.meta['$ltexswap'] {world key: {from LTEX key: to LTEX key}}): every LAND of
        the plugin's own in that world that names 'from' in a BTXT / ATXT names 'to' instead (10 Dec 2026, Black Marsh:
        70% of its ground was painted with Skyrim's own dirt and rock textures, which grow no swamp grass; overriding
        those would have put swamp grass in Skyrim too). Only the records that change are rewritten."""
        sw = self.edits.meta.get('$ltexswap') or {}
        if not sw:
            return
        for wkey, pairs in sorted(sw.items()):
            if wkey.startswith('+C'):
                wfid = self.place_fid.get(wkey)
            else:
                wfid = self.local(self.gd.from_key(wkey))
            if wfid is None or not pairs:
                continue
            m = {struct.pack('<I', self._rec_fid(a)): struct.pack('<I', self._rec_fid(b)) for a, b in pairs.items()}
            top = self.tree.top('WRLD', ORDER)
            todo = [g for g in top.kids if g.__class__ is plugintree.Group and g.gtype == tes4.G_WORLD_CHILDREN
                    and g.label == wfid]
            while todo:
                g = todo.pop()
                for k in g.kids:
                    if k.__class__ is plugintree.Group:
                        todo.append(k)
                    elif k.tag == 'LAND':
                        data = k.data()
                        out, at, hit = bytearray(data), 0, False
                        while at + 6 <= len(data):
                            tag, size = data[at:at + 4], struct.unpack_from('<H', data, at + 4)[0]
                            if tag in (b'BTXT', b'ATXT') and size >= 4:
                                to = m.get(bytes(data[at + 6:at + 10]))
                                if to is not None:
                                    out[at + 6:at + 10] = to
                                    hit = True
                            at += 6 + size
                        if hit:
                            k.set_packed(bytes(out))

    def _write_navmeshes(self):
        """Each generated navmesh as a new NAVM (stored compressed, as the game keeps them) in its cell's temporary
        group, and the game's NAVI overridden with an NVMI for each (as the CK writes it: NVER, the plugin's own
        navmeshes' entries, NVPP copied from the masters' version). The game merges NAVI entry by entry."""
        if not self.navs and not self.navfile:
            return
        gd = self.gd
        plan = self.navplan
        made = []                                   # (ck, fid, nm, door refs, where): where = (world fid, x, y) outside
        # (a cell's navmesh and its separate pieces (the CK's Move Selection To Separate NavMesh): a NAVM each)
        for ck, v, pi in [(ck, piece, pi) for ck, top in self.navs
                          for pi, piece in enumerate([top] + list(top.get('extra') or []))]:
            fid = self.nav_fid[ck if pi == 0 else (ck, pi)]
            nm, refs, where, door_keys = self._nav_made(ck, v, fid)
            made.append((ck, fid, nm, refs, where, door_keys))
        # (a world navmesh job's cells: joined to each other in their store already; those beside a cell whose navmesh
        # the edits hold are joined to it below with the rest, the others written one at a time after)
        stores = []
        for _ck, st, _x, _y in self.navfile:
            if st not in stores:
                stores.append(st)
        for st in stores:
            st.lock.acquire()
        try:
            self._nav_file_cells(made)
            self._write_navmeshes_joined(made)
        finally:
            for st in stores:
                st.lock.release()

    def _nav_made(self, ck, v, fid, links=None):
        """A navmesh waiting for Save as this plugin writes it: (nm, door refs, where, door keys). Its links to other
        navmeshes are taken out (worked out again at Save), unless links maps them (a world navmesh job's cells: the
        other cell's name -> its form ID here, None = that edge opened)."""
        gd = self.gd
        nm = json.loads(json.dumps(v['nvnm']))
        where = None
        if ck.startswith('+C') and '|' in ck:
            w, xy = ck.split('|')[:2]
            x, y = (int(a) for a in xy.split(','))
            where = (self.place_fid[w], x, y)
        elif not ck.startswith('+C') and gd.from_key(ck) in gd.ext_cells:
            c = gd.from_key(ck)
            where = (self.local(gd.ext_cells[c]),) + tuple(gd.cell_grid(c))
        if where:
            # (outside: the world and the grid square, y then x, as the game's own exterior navmeshes have it)
            nm['world'], nm['cell'], nm['grid'] = where[0], None, (where[2], where[1])
        else:
            cell = self.place_fid[ck] if ck.startswith('+C') else self.local(gd.from_key(ck))
            nm['world'], nm['cell'], nm['grid'] = 0, cell, None
        doors = v.get('doors', [])
        refs = []
        for n, d in enumerate(nm['doors']):
            k = doors[n] if n < len(doors) else None
            # (a door of these edits taken away since: the triangle stays, unlinked)
            ref = (self.made.get(k, 0) if k.startswith('+') else self._door_fid(k)) if k else 0
            d[1], d[2] = DOOR_CRC, ref
            refs.append(ref)
        # (door triangles whose door is gone lose their door flag)
        keys = [doors[n] if n < len(doors) else None for n in range(len(nm['doors']))]
        nm['doors'], door_keys = [d for d in nm['doors'] if d[2]], [k for d, k in zip(nm['doors'], keys) if d[2]]
        linked = set(d[0] for d in nm['doors'])
        for ti, t in enumerate(nm['tris']):
            if t[6] & navmesh.TRI_DOOR and ti not in linked:
                t[6] &= ~navmesh.TRI_DOOR
        # (links to itself (ledges) stay; links to other navmeshes are worked out again below)
        for t in nm['tris']:
            for k in range(3):
                if t[6] & (1 << k) and nm['links'][t[3 + k]][1] != '' and (links is None or links.get(nm['links'][t[3 + k]][1]) is None):
                    t[6] &= ~(1 << k)
                    t[3 + k] = -1
        nm['links'] = [[typ, fid if o == '' else (links or {}).get(o, 0), tri] for typ, o, tri in nm.get('links', [])]
        navgame.compact(nm)
        return nm, refs, where, door_keys

    def _nav_file_cells(self, made):
        """A world navmesh job's cells: those beside a cell whose navmesh the edits hold go into `made` (joined with
        it below); the rest are written now, one at a time (8,000 cells' navmeshes never all held at once)."""
        if not self.navfile:
            self.nav_streamed = {}
            return
        edited = set(ck for ck, _v in self.navs)
        streamed = {}
        ours = set(ck for ck, _st, _x, _y in self.navfile)
        door_ref = lambda k: self.made.get(k, 0) if k.startswith('+') else self._door_fid(k)
        for ck, st, x, y in self.navfile:
            w = ck.split('|')[0]
            fid = self.nav_fid[ck]
            near = any('%s|%d,%d' % (w, x + dx, y + dy) in edited for dx, dy in navgame.SIDES)
            if not near:                            # (the quick way: the stored bytes patched, nothing decoded)
                raw = st.raw(x, y)
                fast = raw and navjob.save_bytes(raw[0], raw[1], self.place_fid[w], x, y, fid,
                                                 lambda o, w=w: self.nav_fid['%s|%s' % (w, o)] if '%s|%s' % (w, o) in ours else None,
                                                 door_ref)
                if fast:
                    b, centre, linked, refs = fast
                    self._put_navm(fid, 0, [('NVNM', b)], ck)
                    streamed[fid] = navgame.nvmi_encode({
                        'fid': fid, 'flags': 0, 'centre': centre, 'f': 0, 'merged': sorted(linked - {fid}), 'pref': [],
                        'doors': [[DOOR_CRC, r] for r in sorted(set(refs))], 'island': b'\0', 'magic': navmesh.MAGIC,
                        'world': self.place_fid[w], 'cell': None, 'grid': [y, x]})
                    continue
            v = st.get(x, y)
            if v is None:                           # (gone from the store since: written as nothing)
                continue
            # (links to the store's other cells written here; one to a cell whose navmesh the edits hold is opened)
            links = {o: self.nav_fid['%s|%s' % (w, o)] if '%s|%s' % (w, o) in ours else None
                     for _t, o, _tri in v['nvnm']['links'] if o != ''}
            nm, refs, where, door_keys = self._nav_made(ck, v, fid, links)
            if near:
                made.append((ck, fid, nm, refs, where, door_keys))
                continue
            self._put_navm(fid, 0, [('NVNM', navmesh.encode(nm))], ck)
            streamed[fid] = navgame.nvmi_encode(navgame.nvmi_new(fid, nm, set(l[1] for l in nm['links']), [r for r in refs if r]))
        self.nav_streamed = streamed

    def _write_navmeshes_joined(self, made):
        gd = self.gd
        plan = self.navplan
        # the game's navmeshes next door: their links into replaced navmeshes taken out, then joined again
        gone = set(self.local(f) for f in plan['replaced'])
        kept = []
        for g, (i, rec, d, w, c) in sorted(plan['neighbours'].items()):
            d = json.loads(json.dumps(d))
            d['links'] = [[t, self.local(f) if f else 0, tri] for t, f, tri in d['links']]
            released = navgame.release(d, gone)
            kept.append((g, i, rec, d, w, c, released))
        world_of = lambda wf: self.local(wf)
        # (a cell's pieces joined to each other along the cuts between them, before anything else: their NVMI name them)
        inside = {}
        by_cell = {}
        for ck, fid, nm, _r, _w, _k in made:
            by_cell.setdefault(ck, []).append((fid, nm))
        for ck, lst in by_cell.items():
            if len(lst) > 1:
                for f, js in navgame.join_pieces(lst).items():
                    inside.setdefault(f, set()).update(js)
        joined = navgame.join([(fid, nm, where, False) for _ck, fid, nm, _r, where, _k in made if where] +
                              [(self.local(g), d, (world_of(w[0]), w[1], w[2]), True) for g, _i, _rec, d, w, _c, _n in kept],
                              gd.CELL_SIZE)
        entries = dict(self.nav_streamed)
        for ck, fid, nm, refs, where, door_keys in made:
            self._put_navm(fid, 0, [('NVNM', navmesh.encode(nm))], ck if ck.startswith('+C') else gd.from_key(ck))
            targets = set(l[1] for l in nm['links']) | joined.get(fid, set()) | inside.get(fid, set())
            entries[fid] = navgame.nvmi_encode(navgame.nvmi_new(fid, nm, targets, [x for x in refs if x]))
            if ck in plan['primary'] and fid == self.nav_fid[ck]:
                self._nav_doors(ck, fid, nm, door_keys, [(f, n, k) for c, f, n, _r, _w, k in made if c == ck])
        for f, i, rec in plan['sunk']:              # (the cell's other game navmeshes: kept, out of the way)
            d = navgame.decode_global(gd, i, rec)
            local = self._nav_local(d)
            at = navgame.centre(d)
            nm = navgame.sunk(local, at[:2])
            lf = self.local(f)
            self._put_navm(lf, rec.flags, [('NVNM', navmesh.encode(nm))], gd.from_key(plan['replaced'][f]))
            entries[lf] = navgame.nvmi_encode(navgame.nvmi_new(lf, nm, [], []))
        for g, i, rec, d, w, c, released in kept:
            lf = self.local(g)
            if not released and lf not in joined:
                continue
            d['doors'] = [[tri, crc, self.local(ref) if ref else 0] for tri, crc, ref in d['doors']]
            d['world'], d['cell'] = (self.local(d['world']), None) if d['world'] else (0, self.local(d['cell']))
            fields = []
            for t, b in tes4.iter_subrecords(gd.plugins[i].data(rec)):
                if t == 'NVNM':
                    b = navmesh.encode(d)
                elif t == 'ONAM' and len(b) == 4:
                    o = struct.unpack('<I', b)[0]
                    b = struct.pack('<I', self.local(gd.to_global(i, o)) if o else 0)
                fields.append((t, b))
            self._put_navm(lf, rec.flags, fields, c)
            entries[lf] = self._nvmi_kept(g, d)
        ours = set(entries)
        entries = [entries[f] for f in sorted(entries)]
        lf = self.local(NAVI_FORM)
        hit = self.byform.get(lf)
        if hit:                                     # (the active file has its NAVI already: its other entries kept)
            r = hit[0]
            fields = [(t, b) for t, b in tes4.iter_subrecords(r.data())
                      if not (t == 'NVMI' and struct.unpack_from('<I', b)[0] in ours)]
            at = max([n + 1 for n, (t, _b) in enumerate(fields) if t in ('NVER', 'NVMI')] or [0])
            fields[at:at] = [('NVMI', e) for e in entries]
            r.set_data(fidmap.encode(fields))
            return
        i = NAVI_FORM >> 24
        rec = next((x for j, x in gd.versions.get(NAVI_FORM, [(i, gd.forms[NAVI_FORM][1])]) if j == i), None) \
            or gd.forms[NAVI_FORM][1]
        src = dict(tes4.iter_subrecords(gd.plugins[i].data(rec)))
        fields = [('NVER', struct.pack('<I', navmesh.VERSION))] + [('NVMI', e) for e in entries]
        if 'NVPP' in src:
            fields.append(('NVPP', self._nvpp(i, src['NVPP'])))
        head = struct.pack('<4sIII', b'NAVI', 0, 0, lf) + _flags_version(gd, i, rec)
        r = plugintree.Rec('NAVI', 0, lf, head, fidmap.encode(fields))
        holder = self.tree.top('NAVI', ORDER)
        holder.kids.append(r)
        self.byform[lf] = (r, holder)

    def _put_navm(self, lf, flags, fields, cell):
        """A navmesh record (stored compressed, as the game keeps them) in its cell's temporary group, or the active
        file's own copy of it changed in place."""
        hit = self.byform.get(lf)
        if hit:
            hit[0].set_packed(fidmap.encode(fields))
            return hit[0]
        r = plugintree.Rec.packed('NAVM', flags & ~tes4.COMPRESSED, lf, fidmap.encode(fields))
        self._ref_group(cell, False).kids.append(r)
        self.byform[lf] = (r, None)
        return r

    def _nav_local(self, d):
        """A navmesh decoded with global form IDs, as this plugin writes them."""
        d = dict(d)
        d['links'] = [[t, self.local(f) if f else 0, tri] for t, f, tri in d['links']]
        d['doors'] = [[tri, crc, self.local(r) if r else 0] for tri, crc, r in d['doors']]
        d['world'], d['cell'] = (self.local(d['world']), None) if d['world'] else (0, self.local(d['cell']))
        return d

    def _nvmi_kept(self, g, d):
        """A kept game navmesh's NVMI (the last one the load order has for it) with its lists brought up to date:
        merged + preferred = the navmeshes its links now name (preferred ones that are still joined stay so)."""
        gd = self.gd
        old = None
        for i, rec in reversed(gd.versions.get(NAVI_FORM, [gd.forms[NAVI_FORM]])):
            for t, b in tes4.iter_subrecords(gd.plugins[i].data(rec)):
                if t == 'NVMI' and gd.to_global(i, struct.unpack_from('<I', b)[0]) == g:
                    old = (i, navgame.nvmi_decode(b))
                    break
            if old:
                break
        lf = self.local(g)
        targets = set(l[1] for l in d['links']) - {lf}
        if not old:
            return navgame.nvmi_encode(navgame.nvmi_new(lf, d, targets, [x[2] for x in d['doors']]))
        i, o = old
        loc = lambda f: self.local(gd.to_global(i, f)) if f else 0
        pref = [loc(f) for f in o['pref'] if loc(f) in targets]
        o.update(fid=lf, pref=pref, merged=sorted(targets - set(pref)),
                 doors=[[crc, loc(r)] for crc, r in o['doors']], world=loc(o['world']) if o['world'] else 0,
                 cell=loc(o['cell']) if not o['world'] else None)
        return navgame.nvmi_encode(o)

    def _nav_doors(self, ck, fid, nm, door_keys, pieces=None):
        """Doors whose XNDP named a navmesh this one replaces: re-pointed to it and to their door triangle here (the
        nearest triangle when it has none), each reference overridden (or changed where it's written already)."""
        gd = self.gd
        tri_of = {}                                 # (door form ID: (the navmesh it's tied to, its triangle there))
        for pf, pnm, pkeys in pieces or [(fid, nm, door_keys)]:
            for (tri, _crc, _ref), k in zip(pnm['doors'], pkeys):
                if k and not k.startswith('+'):
                    tri_of[gd.from_key(k)] = (pf, tri)
        cell = gd.from_key(ck)
        for g, (i, rec) in sorted(self.navplan['xndp'].items()):
            if self.navplan['replaced'].get(gd.to_global(i, struct.unpack_from('<I', gd.plugins[i].fields(rec)['XNDP'])[0])) != ck:
                continue
            to, tri = tri_of.get(g, (fid, None))
            if tri is None:
                p = struct.unpack_from('<3f', gd.plugins[i].fields(rec)['DATA'])
                tri = min(range(len(nm['tris'])), key=lambda n: sum((navgame.tri_centre(nm, n)[k] - p[k]) ** 2 for k in range(3)))
            lf = self.local(g)
            hit = self.byform.get(lf)
            if hit:
                r = hit[0]
                fields = list(tes4.iter_subrecords(r.data()))
            else:
                _i, _rec, fields = self._copy_fields(g, self.local)
                head = struct.pack('<4sIII', rec.tag.encode(), 0, rec.flags & ~tes4.COMPRESSED, lf) + _flags_version(gd, i, rec)
                r = plugintree.Rec(rec.tag, rec.flags & ~tes4.COMPRESSED, lf, head, b'')
                self._ref_group(self._home_cell(gd.ref_cell[g], {}, rec.flags), bool(rec.flags & tes4.PERSISTENT)).kids.append(r)
                self.byform[lf] = (r, None)
            out = []
            for t, b in fields:
                if t == 'XNDP':
                    b = struct.pack('<IH', to, tri) + bytes(b[6:8]) if len(b) >= 8 else struct.pack('<IHH', to, tri, 0)
                out.append((t, b))
            r.set_data(fidmap.encode(out), r.flags)

    def _nvpp(self, i, b):
        """NVPP (preferred pathing: sets of navmeshes, then a tree of navmesh + index) with its form IDs re-pointed
        from file i to this plugin."""
        g = lambda f: self.local(self.gd.to_global(i, f)) if f else 0
        p, out = 0, []
        n, = struct.unpack_from('<I', b, p); p += 4
        out.append(struct.pack('<I', n))
        for _ in range(n):
            k, = struct.unpack_from('<I', b, p); p += 4
            ids = struct.unpack_from('<%dI' % k, b, p); p += 4 * k
            out.append(struct.pack('<I%dI' % k, k, *[g(f) for f in ids]))
        m, = struct.unpack_from('<I', b, p); p += 4
        out.append(struct.pack('<I', m))
        for _ in range(m):
            f, x = struct.unpack_from('<II', b, p); p += 8
            out.append(struct.pack('<II', g(f), x))
        if p != len(b):
            raise CantSave('The game\'s navmesh info (NAVI) has a layout Skyforge doesn\'t know yet.')
        return b''.join(out)

    def _large_refs(self):
        """Each world with large-reference marks gets its RNAM list worked out again (largerefs.py: a cell, then the large
        references reaching into it, each with its own cell), as the Creation Kit writes it; the rest of the record as
        it was. The world must be in this plugin (its own, or one it changes)."""
        plans = self.largerefs
        if not plans:
            return
        import largerefs
        top = next((t for t in self.tree.tops if t.label == plugintree.type_label('WRLD')), None)
        for world, ents in plans.items():
            g = self.gd.from_key(world)
            want = self.local(g)
            rec = None
            if top is not None:
                rec = next((k for k in top.kids if k.__class__ is plugintree.Rec and k.tag == 'WRLD' and k.formid == want),
                           None)
            if rec is None:
                raise CantSave("Large references are marked in %s, but %s doesn't change that world yet (change "
                               "something in its World properties first, or take the marks back)."
                               % (self.gd.describe(g)[1] or world, self.name))
            rn = largerefs.encode([(self._ref_fid(k), own, cells) for k, own, cells, _size in ents])
            subs = [(t, b) for t, b in tes4.iter_subrecords(rec.data()) if t != 'RNAM']
            at = 1 if subs and subs[0][0] == 'EDID' else 0
            subs[at:at] = [('RNAM', b) for b in rn]
            rec.set_data(fidmap.encode(subs))

    def _cell_tables(self):
        """Every world in this plugin gets its OFST worked out for this file, as the CK does: one entry a cell over the
        world's bounds (NAM0 to NAM9 in whole cells, rows from the south-west), each where that cell's record lies in
        this file counted from the world's record (0: not here; the persistent cell isn't in it). Small worlds such as
        Whiterun's are found through it in game; a copy of the master's points at nothing here."""
        top = next((t for t in self.tree.tops if t.label == plugintree.type_label('WRLD')), None)
        if top is None:
            return
        worlds = []
        for k in top.kids:
            if k.__class__ is plugintree.Rec and k.tag == 'WRLD':
                subs = [(t, b) for t, b in tes4.iter_subrecords(k.data()) if t != 'OFST']
                f = dict(subs)
                if 'NAM0' not in f or 'NAM9' not in f:
                    k.set_data(fidmap.encode(subs))
                    continue
                x0, y0 = [math.floor(v / 4096.0) for v in struct.unpack_from('<2f', f['NAM0'])]
                x1, y1 = [math.floor(v / 4096.0) for v in struct.unpack_from('<2f', f['NAM9'])]
                w, h = x1 - x0 + 1, y1 - y0 + 1
                if w <= 0 or h <= 0 or w * h > 1 << 20:
                    k.set_data(fidmap.encode(subs))
                    continue
                k.set_data(fidmap.encode(subs + [('OFST', bytes(4 * w * h))]))
                worlds.append((k, x0, y0, w, h))
        if not worlds:
            return
        # where each record lies, from the start of the WRLD group (sizes are final now: the tables are in)
        at, pos = {}, [0]

        def walk(kids, inside_block):
            for k in kids:
                if k.__class__ is plugintree.Group:
                    pos[0] += 24
                    walk(k.kids, k.gtype in (tes4.G_EXT_BLOCK, tes4.G_EXT_SUBBLOCK))
                else:
                    at[id(k)] = (pos[0], inside_block)
                    pos[0] += 24 + len(k.raw)
        walk(top.kids, False)
        kids_of = {}
        for n, k in enumerate(top.kids):
            if k.__class__ is plugintree.Rec and n + 1 < len(top.kids) and top.kids[n + 1].__class__ is plugintree.Group:
                kids_of[id(k)] = top.kids[n + 1]
        for wrec, x0, y0, w, h in worlds:
            table = [0] * (w * h)
            start = at[id(wrec)][0]
            group = kids_of.get(id(wrec))
            todo = list(group.kids) if group else []
            while todo:
                k = todo.pop()
                if k.__class__ is plugintree.Group:
                    todo.extend(k.kids)
                elif k.tag == 'CELL' and at[id(k)][1]:
                    xc = dict(tes4.iter_subrecords(k.data())).get('XCLC')
                    if xc and len(xc) >= 8:
                        x, y = struct.unpack_from('<ii', xc)
                        if x0 <= x < x0 + w and y0 <= y < y0 + h:
                            table[(y - y0) * w + (x - x0)] = at[id(k)][0] - start
            subs = [(t, b) for t, b in tes4.iter_subrecords(wrec.data()) if t != 'OFST']
            wrec.set_data(fidmap.encode(subs + [('OFST', struct.pack('<%dI' % len(table), *table))]))

    def write(self):
        self.build()
        return self.finish()

    def finish(self):
        """Write what build() made: the old plugin backed up first, the new one swapped in whole."""
        os.makedirs(home.BACKUPS, exist_ok=True)
        backup = None
        if self.exists:
            stem, ext = os.path.splitext(self.name)
            backup = os.path.join(home.BACKUPS, '%s %s%s' % (stem, time.strftime('%Y-%m-%d %H%M%S'), ext))
            shutil.copy2(self.path, backup)
            home.prune_backups(self.name)       # (the newest few kept: a big mod's copies had filled a drive)
        tmp = self.path + '.skyforge-tmp'
        with open(tmp, 'wb') as f:
            for chunk in self.tree.chunks():
                f.write(chunk)
        self._check_written(tmp)
        if self.loc:
            try:
                self.loc.prepare(os.path.join(home.BACKUPS, 'strings'))
            except Exception as e:
                if self.loc.pending:
                    self.loc.pending.drop()
                os.remove(tmp)
                raise CantSave('The strings files of %s could not be written (%s): nothing was changed.' % (self.name, e))
        # (xEdit, MO2 or an antivirus may hold the plugin a moment: tried again for ten seconds, as MWWS does, before
        # Save gives up with the old file untouched and the new one taken away)
        for k in range(50):
            try:
                os.replace(tmp, self.path)
                break
            except PermissionError:
                if k == 49:
                    if self.loc and self.loc.pending:
                        self.loc.pending.drop()
                    os.remove(tmp)
                    raise CantSave('%s is held open by another program: close it '
                                   'and Save again. Nothing was changed.' % self.name)
                time.sleep(0.2)
        strings_got = self.loc.commit() if self.loc else None
        seq = self._write_seq()
        voices = self._write_voices() + self._write_game_voices()
        faces = self._write_facegen()
        merged = mergein.copy_files(self) if self.merging else None
        # (sounds and music brought in from files: copied from the cache where their records name them)
        sounds = _sound.write_files(os.path.dirname(self.path), [e['_sound'] for e in self.edits.records.values()
                                                                 if isinstance(e, dict) and e.get('_sound')], self.warnings)
        flow = self._write_flow_scripts()
        return {'flow_scripts': flow, 'path': self.path, 'backup': backup, 'masters': self.masters, 'new': len(self.made),
                'changed': len(self.changed), 'warnings': self.warnings, 'seq': seq, 'voices': voices,
                'facegen': faces, 'faces': list(getattr(self, 'faces_made', [])), 'strings': strings_got,
                'sounds': sounds, 'merged': merged}

    def _write_flow_scripts(self):
        """Skyforge's quest-flow scripts (flowscripts.py), copied into Scripts beside the plugin when a record of these
        edits uses them: the same file in every mod, so one already there is left (a different one is said, never
        written over). Returns the names copied."""
        import flowscripts
        used = set()
        refs = [{'VMAD': st.get('vmad')} for st in list(self.edits.refs.values()) + list(self.edits.new.values())
                if isinstance(st, dict) and st.get('vmad') and not st.get('removed')]      # (on placed things too)
        for e in list(self.edits.records.values()) + refs:
            v = e.get('VMAD') if isinstance(e, dict) else None
            if not isinstance(v, dict):
                continue
            alias_scripts = [sc for a in ((v.get('quest') or {}).get('aliases') or []) for sc in a.get('scripts') or []]
            for sc in list(v.get('scripts', [])) + alias_scripts:     # (Blocks go on quest aliases too)
                if sc.get('name') in flowscripts.NAMES:
                    used.add(sc['name'])
        got = []
        have = flowscripts.shipped()
        out = os.path.join(os.path.dirname(self.path), 'Scripts')
        for n in sorted(used):
            if n not in have:
                self.warnings.append("%s.pex is missing from this copy of Skyforge: the quest won't run in the game." % n)
                continue
            dest = os.path.join(out, n + '.pex')
            src_bytes = open(have[n][0], 'rb').read()
            if os.path.isfile(dest):
                if open(dest, 'rb').read() != src_bytes:
                    self.warnings.append("Scripts\\%s.pex is there already and isn't Skyforge's: it was left as it is." % n)
                continue
            os.makedirs(out, exist_ok=True)
            tmp = dest + '.skyforge-tmp'
            with open(tmp, 'wb') as f:
                f.write(src_bytes)
            home.replace(tmp, dest)
            got.append(n)
        return got

    # ---------- FaceGen: the head the game draws for a character whose looks changed (the CK's Ctrl+F4) ----------
    facegen_play = False        # (Play here's plugin: what it writes over is kept to put back, nothing goes on the list)

    def _own_slot(self):
        return self.ai if self.ai is not None else 0xFF

    def _global(self, v):
        """A form ID as this plugin numbers it -> the load order's (its own forms: the active file's slot, or 0xFF)."""
        if not v:
            return 0
        idx = v >> 24
        if idx < len(self.masters):
            return (self.gd.names.index(self.masters[idx].lower()) << 24) | (v & 0xFFFFFF)
        return (self._own_slot() << 24) | (v & 0xFFFFFF)

    def _own_record(self, g):
        """(tag, fields, fn) of a form as this save writes it, when it's in the new file; else None."""
        top = g >> 24
        if top == self._own_slot():
            lf = (len(self.masters) << 24) | (g & 0xFFFFFF)
        elif top < len(self.gd.names) and self.gd.names[top] in self.master_index:
            lf = self.local(g)
        else:
            return None
        hit = self.byform.get(lf)
        if not hit or hit[0].__class__ is not plugintree.Rec:
            return None
        return hit[0].tag, list(tes4.iter_subrecords(hit[0].data())), self._global

    def _facegen_targets(self):
        """[(global form, local form)] of the characters whose face this save makes: new ones, and those changed in
        what the face is made from (race, sex, head parts, hair colour, face morphs, complexion, tint)."""
        import facegen
        out = []
        for g, changes in self.records:
            # (the active file's own copy can't be read here: Save has let go of it; its sex is taken as changed)
            old = None if self._ours(g) else self.gd.fields(g).get('ACBS')
            if self.gd.forms[g][1].tag == 'NPC_' and facegen.looks_changed(changes, old):
                out.append((g, self.local(g)))
        for key, e in self.fresh:
            if e.get('_type') == 'NPC_':
                lf = self.new_records[key]
                out.append((self._global(lf), lf))
        return out

    def _sculpt_of(self, g, lf, rel=None):
        """The Face window's sculpt of a character being saved ('_sculpt' beside its changes; None there = cleared on
        purpose), else the one kept from the last Save of this head (facegen.kept_sculpt by its path rel)."""
        import facegen
        for key, e in self.fresh:
            if self.new_records.get(key) == lf:
                return e.get('_sculpt')
        try:
            e = self.edits.records.get('%' + self.gd.key(g))
        except (KeyError, ValueError, IndexError):
            e = None
        if e and '_sculpt' in e:
            return e['_sculpt']
        return facegen.kept_sculpt(rel) if rel else None

    def _write_facegen(self):
        """Each target's head mesh and face tint where the game looks for them: Meshes\\...\\FaceGeom\\<the plugin
        that made the form>\\<form ID>.nif and Textures\\...\\FaceTint\\<plugin>\\<form ID>.dds, beside this plugin.
        A file Skyforge didn't make (its list: cache/facegen-made.json) is never written over; one it made is backed
        up first. A face that can't be made is a warning: the plugin is saved all the same."""
        import facegen
        import nifwrite
        self.facegen_files = []                         # [(path, its old copy or None)]
        self.faces_made = []                            # [the character's key]: the page draws their heads anew
        targets = self._facegen_targets()
        if not targets:
            return 0
        made_list = os.path.join(home.HOME, 'cache', 'facegen-made.json')
        try:
            made = set(json.load(open(made_list, encoding='utf-8')))
        except (OSError, ValueError):
            made = set()
        base = os.path.dirname(self.path)
        src = facegen.Source(self.gd, self._own_record)
        stamp = time.strftime('%Y-%m-%d %H%M%S')
        n_written = 0
        for g, lf in targets:
            hit = self.byform.get(lf)
            if not hit:
                continue
            fields = list(tes4.iter_subrecords(hit[0].data()))
            top = g >> 24
            plugin = self.name if top == self._own_slot() else os.path.basename(self.gd.plugins[top].path)
            who = tes4.zstr(dict(fields).get('EDID', b'')) or '%08X' % lf
            rels = [facegen.FACEGEOM % (plugin, g & 0xFFFFFF), facegen.FACETINT % (plugin, g & 0xFFFFFF)]
            paths = [os.path.join(base, r) for r in rels]
            theirs = [p for p in paths if os.path.exists(p) and p.lower() not in made]
            if theirs:
                self.warnings.append('%s\'s face wasn\'t made: %s is there and Skyforge didn\'t make it.' % (who, theirs[0]))
                continue
            acbs = dict(fields).get('ACBS', b'')
            if dict(fields).get('TPLT') and len(acbs) >= 24 and struct.unpack_from('<H', acbs, 22)[0] & facegen.USE_TRAITS:
                continue                                # (its looks are its template's: the game draws that face)
            report = {}
            sculpt = self._sculpt_of(g, lf, rels[0])
            try:
                got = facegen.build(src, g, fields, self._global, plugin, report, sculpt=sculpt)
            except (facegen.FaceGenError, nifwrite.NifError, FileNotFoundError, struct.error, KeyError, ValueError) as e:
                self.warnings.append('%s\'s face wasn\'t made: %s.' % (who, e))
                continue
            if report.get('sculpt') not in (None, 'ok'):
                self.warnings.append('%s\'s sculpting wasn\'t laid on: %s.' % (who, report['sculpt']))
            for p, rel, data in zip(paths, rels, got):
                old = None
                if os.path.exists(p):
                    old = os.path.join(home.BACKUPS, 'play' if self.facegen_play else '', 'facegen',
                                       '' if self.facegen_play else stamp, rel)
                    os.makedirs(os.path.dirname(old), exist_ok=True)
                    shutil.copy2(p, old)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p + '.skyforge-tmp', 'wb') as f:
                    f.write(data)
                home.replace(p + '.skyforge-tmp', p)
                self.facegen_files.append((p, old))
                if not self.facegen_play:
                    made.add(p.lower())
            if not self.facegen_play:
                facegen.keep_sculpt(rels[0], sculpt if report.get('sculpt') in (None, 'ok') else None)
            try:
                self.faces_made.append(self.gd.key(g))
            except (KeyError, ValueError, IndexError):
                pass                                    # (a character new in this Save: drawn fresh anyway)
            n_written += 1
        if not self.facegen_play and self.facegen_files:
            os.makedirs(os.path.dirname(made_list), exist_ok=True)
            home.write_json(made_list, sorted(made), 0)
        return n_written

    # ---------- silent voice files: a line with no sound passes in a blink in game ----------
    VOICE_RATE = 22050

    def _rec_of(self, local):
        """(tag, fields) of a form as this plugin numbers it: its own (in the tree) or a master's (the load order)."""
        hit = self.byform.get(local)
        if hit:
            return hit[0].tag, dict(tes4.iter_subrecords(hit[0].data()))
        idx = local >> 24
        if idx >= len(self.masters):
            return None, {}
        g = (self.gd.names.index(self.masters[idx].lower()) << 24) | (local & 0xFFFFFF)
        if g not in self.gd.forms:
            return None, {}
        i, rec = self.gd.forms[g]
        fn = lambda v: self.local(self.gd.to_global(i, v)) if v and v != NONE_FID else v
        out = {}
        for t, b in tes4.iter_subrecords(self.gd.plugins[i].data(rec)):
            if t in ('EDID', 'VTCK', 'TPLT', 'ACBS') and t not in out:
                out[t] = fidmap.field(rec.tag, t, b, fn) if t in ('VTCK', 'TPLT') else b
        return rec.tag, out

    def _voice_of(self, local, depth=4):
        """A person's voice type's editor ID (following a template that gives its traits), or None."""
        tag, f = self._rec_of(local)
        if tag != 'NPC_' or depth == 0:
            return None
        acbs = f.get('ACBS', b'')
        uses_traits = len(acbs) >= 20 and struct.unpack_from('<H', acbs, 18)[0] & 0x1
        if uses_traits and f.get('TPLT'):
            got = self._voice_of(struct.unpack('<I', f['TPLT'])[0], depth - 1)
            if got:
                return got
        if f.get('VTCK'):
            vt, vf = self._rec_of(struct.unpack('<I', f['VTCK'])[0])
            return tes4.zstr(vf.get('EDID', b'')) or None
        return None

    def _write_voices(self):
        """For every response of this plugin whose speaker is known (GetIsID <someone>, or its speaker), a silent
        .wav for each line where the game looks for it: Sound\\Voice\\<plugin>\\<voice type>\\<voice.line_name>.wav
        (quest and topic editor IDs cut as the CK cuts them), a little longer the more it says. A file
        Skyforge didn't make (its list: cache/voice-made.json) is never written over."""
        import json
        top = next((t for t in self.tree.tops if t.label == plugintree.type_label('DIAL')), None)
        if top is None:
            return 0
        own = len(self.masters) << 24
        made_list = os.path.join(home.HOME, 'cache', 'voice-made.json')
        try:
            made = set(json.load(open(made_list, encoding='utf-8')))
        except (OSError, ValueError):
            made = set()
        base = hostos.ci_join(os.path.dirname(self.path), os.path.join('Sound', 'Voice', self.name))
        n_written = 0
        dial = None
        # (a line given a voice (a recording, or Windows' speech) has it copied in, and its .lip made beside it)
        key_of = {fid: k for k, fid in self.new_records.items()}
        game_dir = os.path.dirname(self.gd.data_dir)

        def voiced(fid):
            k = key_of.get(fid)
            if k is None and self.ai is not None:
                k = self.gd.key((self.ai << 24) | (fid & 0xFFFFFF))
            return ((self.edits.records.get('%' + k) or {}).get('_voice') or {}) if k else {}
        for k in top.kids:
            if k.__class__ is not plugintree.Group:
                dial = k
                continue
            if k.gtype != tes4.G_TOPIC_CHILDREN or dial is None:
                continue
            df = dict(tes4.iter_subrecords(dial.data()))
            topic = tes4.zstr(df.get('EDID', b''))
            qn = struct.unpack('<I', df['QNAM'])[0] if len(df.get('QNAM', b'')) == 4 else 0
            quest = tes4.zstr(self._rec_of(qn)[1].get('EDID', b'')) if qn else ''
            for info in k.kids:
                if info.__class__ is plugintree.Group or info.formid & 0xFF000000 != own:
                    continue                    # (only this plugin's own responses get files)
                fields = list(tes4.iter_subrecords(info.data()))
                speakers = []
                for t, b in fields:
                    if t == 'CTDA' and len(b) >= 16 and struct.unpack_from('<H', b, 8)[0] == 72 and b[0] >> 5 == 0:
                        speakers.append(struct.unpack_from('<I', b, 12)[0])
                    elif t == 'ANAM' and len(b) == 4:
                        speakers.append(struct.unpack('<I', b)[0])
                voices = {v for v in (self._voice_of(s) for s in speakers) if v}
                lines = []
                for t, b in fields:
                    if t == 'TRDT' and len(b) >= 13:
                        lines.append([b[12], ''])
                    elif t == 'NAM1' and lines:
                        lines[-1][1] = tes4.zstr(b)
                sources = voiced(info.formid)
                for voice in voices:
                    folder = os.path.join(base, voice)
                    for num, text in lines:
                        path = os.path.join(folder, _voice.line_name(quest, topic, info.formid, num) + '.wav')
                        lip = path[:-4] + '.lip'
                        if os.path.exists(path) and path.lower() not in made:
                            continue
                        os.makedirs(folder, exist_ok=True)
                        src = sources.get(str(num or 1))
                        if src and not os.path.isfile(src):
                            self.warnings.append(_GONE % (num or 1, '%08X' % info.formid))
                            continue                        # (what was saved before stays)
                        if src and os.path.isfile(src):
                            shutil.copyfile(src, path)
                            made.add(path.lower())
                            n_written += 1
                            if os.path.exists(lip) and lip.lower() not in made:
                                continue
                            try:
                                own_lip = src + '.lip'      # (a .fuz given brought its own lip file)
                                data = open(own_lip, 'rb').read() if os.path.isfile(own_lip) else _voice.make_lip(game_dir, path, text)
                                with open(lip, 'wb') as f:
                                    f.write(data)
                                made.add(lip.lower())
                            except _voice.VoiceError as e:
                                self.warnings.append('No lip file for %s: %s' % (os.path.basename(path), e))
                            continue
                        if src is None and os.path.exists(path) and not _silent_wav(path):
                            continue    # (a voice saved before, with nothing new in hand: kept. Save clears the edits,
                            #  so every later Save wrote silence over it; the owner, 5 Dec 2026: "are they getting
                            #  lost?". '' = taken away on purpose: back to silence.)
                        if os.path.exists(lip) and lip.lower() in made:
                            os.remove(lip)                  # (back to silence: its old lip file goes too)
                        secs = min(20.0, 1.2 + len(text) / 14.0)
                        frames = int(self.VOICE_RATE * secs)
                        with open(path, 'wb') as f:
                            f.write(struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36 + frames * 2, b'WAVE', b'fmt ', 16, 1, 1,
                                                self.VOICE_RATE, self.VOICE_RATE * 2, 2, 16, b'data', frames * 2))
                            f.write(bytes(frames * 2))
                        made.add(path.lower())
                        n_written += 1
        if n_written:
            os.makedirs(os.path.dirname(made_list), exist_ok=True)
            home.write_json(made_list, sorted(made), 0)
        return n_written

    def _write_game_voices(self):
        """Voices given to responses of the game's (or another plugin's): the record isn't touched, the voice file
        goes where the game looks for that line, for each voice type it's said in (voice.game_line_files), beside this
        plugin: Sound\\Voice\\<the plugin that made it>\\<voice type>\\<the game's own file name>. A .fuz (its lip
        inside) when the CK's xWMAEncode is there, as the game's own are; else .wav + .lip, with a warning. '_voice'
        {'n' or 'n|<voice type>': path, or '' to take the file Skyforge made away}. Never over a file Skyforge didn't
        make; what it made for this plugin is listed in cache/voice-game.json (Get ready to share packs those).
        Not for Play here's plugin: they'd sit in the game's own folders with nothing to take them away after."""
        if self.facegen_play:
            return 0
        jobs = [(k[1:], e) for k, e in self.edits.records.items()
                if not k.startswith('%+R') and isinstance(e, dict) and e.get('_voice')]
        jobs = [(k, e) for k, e in jobs if self.ai is None or (self.gd.from_key(k) >> 24) != self.ai]
        if not jobs:
            return 0
        made_list = os.path.join(home.HOME, 'cache', 'voice-made.json')
        man_path = os.path.join(home.HOME, 'cache', 'voice-game.json')
        try:
            made = set(json.load(open(made_list, encoding='utf-8')))
        except (OSError, ValueError):
            made = set()
        try:
            manifest = json.load(open(man_path, encoding='utf-8'))
        except (OSError, ValueError):
            manifest = {}
        base = os.path.dirname(self.path)
        mine = set(manifest.get(self.name.lower(), []))
        game_dir = os.path.dirname(self.gd.data_dir)
        fuz = bool(_voice.xwma_tool(game_dir))
        if not fuz:
            self.warnings.append('The Creation Kit\'s xWMAEncode isn\'t installed (Tools\\Audio): the game\'s lines '
                                 'you voiced are saved as .wav + .lip, and the game\'s own .fuz may still be heard.')
        n_written = 0

        def drop(p):
            if os.path.exists(p) and p.lower() in made:
                os.remove(p)
                made.discard(p.lower())
            mine.discard(os.path.relpath(p, base).replace('\\', '/'))
        for key, e in jobs:
            voices = {str(k).lower(): v for k, v in e['_voice'].items()}
            texts = e.get('_voice_text') or {}
            try:
                files = _voice.with_lines(_voice.game_line_files(self.gd, self.gd.from_key(key)), e.get('TRDT'))
            except (KeyError, ValueError):
                files = {}
            if not files:
                self.warnings.append('No voice type says %s: its voice wasn\'t saved.' % key)
                continue
            lips = {}
            for n, vts in sorted(files.items()):
                for vt, stem in sorted(vts.items()):
                    src = voices.get('%d|%s' % (n, vt.lower()), voices.get(str(n)))
                    if src is None:
                        continue
                    at = hostos.ci_join(base, stem)
                    if not src:                              # (taken away: the game's own line is heard again)
                        for ext in ('.fuz', '.wav', '.lip', '.xwm'):
                            drop(at + ext)
                        continue
                    if not os.path.isfile(src):
                        self.warnings.append(_GONE % (n, key))
                        continue
                    target = at + ('.fuz' if fuz else '.wav')
                    if os.path.exists(target) and target.lower() not in made:
                        # (said as it is: Skyforge's list of files it made doesn't have it: another mod's, or made by
                        # a Skyforge whose list was lost (uninstalling removed it before test40); and what to do)
                        self.warnings.append('%s was already in %s and Skyforge has no note of making it (another '
                                             'mod\'s, or made before Skyforge was reinstalled): left as it was. To use '
                                             'your voice instead, delete that file and Save again.' % (
                                                 os.path.basename(target), os.path.dirname(target)))
                        continue
                    if (n, src) not in lips and os.path.isfile(src + '.lip'):
                        lips[(n, src)] = open(src + '.lip', 'rb').read()      # (a .fuz given brought its own)
                    if (n, src) not in lips:
                        try:
                            lips[(n, src)] = _voice.make_lip(game_dir, src, texts.get(str(n), ''))
                        except _voice.VoiceError as err:
                            lips[(n, src)] = b''
                            self.warnings.append('No lip file for %s: %s' % (os.path.basename(target), err))
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    try:
                        if fuz:
                            data = _voice.make_fuz(game_dir, src, lips[(n, src)])
                            with open(target, 'wb') as f:
                                f.write(data)
                            for ext in ('.wav', '.lip'):
                                drop(at + ext)
                        else:
                            shutil.copyfile(src, target)
                            drop(at + '.fuz')
                            if lips[(n, src)] and (not os.path.exists(at + '.lip') or (at + '.lip').lower() in made):
                                with open(at + '.lip', 'wb') as f:
                                    f.write(lips[(n, src)])
                                made.add((at + '.lip').lower())
                                mine.add(os.path.relpath(at + '.lip', base).replace('\\', '/'))
                    except _voice.VoiceError as err:
                        self.warnings.append('%s wasn\'t saved: %s' % (os.path.basename(target), err))
                        continue
                    made.add(target.lower())
                    mine.add(os.path.relpath(target, base).replace('\\', '/'))
                    n_written += 1
        os.makedirs(os.path.dirname(made_list), exist_ok=True)
        home.write_json(made_list, sorted(made), 0)
        manifest[self.name.lower()] = sorted(mine)
        home.write_json(man_path, manifest, 0)
        return n_written

    def _check_written(self, tmp):
        """The new file read back before it takes the old one's place (the community's rule for a safe save): it
        parses as a plugin, every record and group in it reads, and it holds as many as were meant to be written.
        Anything else and Save refuses, the old file untouched."""
        want = sum(1 for _r in self.tree.records())
        try:
            p = tes4.PluginFile(tmp)
            try:
                got = 0
                for rec, _path in p.walk():
                    p.data(rec)                 # (each record's data, decompressed where it is: it has to read)
                    got += 1
            finally:
                p.close()
        except Exception as e:
            os.remove(tmp)
            raise CantSave('The new %s didn\'t read back (%s): nothing was changed. Please report this.' % (self.name, e))
        if got != want:
            os.remove(tmp)
            raise CantSave('The new %s read back with %d records instead of %d: nothing was changed. Please report '
                           'this.' % (self.name, got, want))

    def _write_seq(self):
        """Data\\SEQ\\<plugin>.seq: the form IDs (as this plugin numbers them) of its quests that start with the game,
        as the CK's Generate SEQ makes it: without it a quest's dialogue may not start in a game already under way.
        An old one is backed up first; none is written when no quest needs it."""
        ids = []
        for r, _holder, _path in self.tree.records():
            if r.tag == 'QUST':
                d = next((b for t, b in tes4.iter_subrecords(r.data()) if t == 'DNAM'), b'')
                if len(d) >= 2 and struct.unpack_from('<H', d)[0] & 0x1:
                    ids.append(r.formid)
        if not ids:
            return None
        folder = hostos.ci_join(os.path.dirname(self.path), 'SEQ')
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, gamedata.seq_name(self.name))       # (cut at the first dot, as the game reads it)
        data = struct.pack('<%dI' % len(ids), *ids)
        if os.path.exists(path):
            if open(path, 'rb').read() == data:
                return path
            stem = os.path.splitext(self.name)[0]
            shutil.copy2(path, os.path.join(home.BACKUPS, '%s %s.seq' % (stem, time.strftime('%Y-%m-%d %H%M%S'))))
        with open(path, 'wb') as f:
            f.write(data)
        return path
