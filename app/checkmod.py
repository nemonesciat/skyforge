"""Check my mod: what would be wrong in the plugin as Save would write it, said plainly, each finding with what it's
about to open. After xEdit's Check for Errors and MWWS's mod check; graded like the Health panel (health.py):
'fix' (Needs fixing: the game crashes, or the thing doesn't work), 'look' (Worth a look) or 'info' (Good to know).

The plugin is built the way Save builds it (espwrite.Writer.build: nothing is written into Data), read back from a
temporary file in Skyforge's own folder, and checked record by record against the load order:

- dead form links: a field pointing at a form that isn't in the load order (or at a deleted one);
- scripts: a script with no compiled .pex anywhere, a property pointing nowhere or at the wrong kind of thing (the
  property's type read from the compiled scripts, up their extends chain), a property the script hasn't got;
- editor IDs used twice in the plugin, or used by another form of the load order;
- the light-plugin limit (own form IDs in 0x800-0xFFF, at most 2,048);
- a new item, person or leveled list nothing in the plugin uses (no container, leveled list, recipe, placed
  reference, outfit, script property...);
- load doors whose other side doesn't lead back; navmesh door triangles without a load door;
- quest aliases that can't fill (a unique actor that isn't unique or is placed nowhere, a forced reference that
  isn't a placed thing);
- meshes and textures a record of the plugin names that aren't in Data or an archive.

The same check runs over any loaded plugin as it is (check_plugin), which is how it was measured: over the game's
own masters, which should come out nearly clean.

Also here: overridden(), the later plugins that change a form after the active file (the 'Overridden by' badges)."""
import json
import os
import gamedata
import struct
import tempfile
import time

import espwrite
import fidmap
import home
import navmesh
import schema
import tes4
import vmad

S = None            # server.py, as it runs

DELETED = 0x20
REF_TYPES = ('REFR', 'ACHR', 'PGRE', 'PMIS', 'PARW', 'PBAR', 'PBEA', 'PCON', 'PFLA', 'PHZD')
# what a new record should be used by something: things one carries, people, leveled lists
REACH_TYPES = {'WEAP': 'weapon', 'ARMO': 'armour', 'AMMO': 'ammunition', 'BOOK': 'book', 'KEYM': 'key',
               'MISC': 'item', 'SLGM': 'soul gem', 'ALCH': 'potion or food', 'INGR': 'ingredient', 'SCRL': 'scroll',
               'NPC_': 'person', 'LVLI': 'leveled item list', 'LVLN': 'leveled character list'}
# model fields: (record types or None for any, field, folder): paths under Data the game loads
MODEL_FIELDS = ('MODL', 'MOD2', 'MOD3', 'MOD4', 'MOD5')
TEXTURE_FIELDS = ('TX00', 'TX01', 'TX02', 'TX03', 'TX04', 'TX05', 'TX06', 'TX07')
LIGHT_FIRST, LIGHT_LAST = 0x800, 0xFFF
ENGINE_LAST = 0x7FF         # (Skyrim.esm's form IDs below 0x800 are the engine's own: some aren't in the file)
LIMIT_ROWS = 40             # (rows a finding lists; its count says how many there are)

# Papyrus's native scripts and the records each may hold (a script extending one of these holds the same)
_REFS = set(REF_TYPES)
NATIVE = {
    'form': None, 'objectreference': _REFS, 'actor': {'ACHR'}, 'actorbase': {'NPC_'}, 'quest': {'QUST'},
    'weapon': {'WEAP'}, 'armor': {'ARMO'}, 'ammo': {'AMMO'}, 'book': {'BOOK'}, 'key': {'KEYM'},
    'miscobject': {'MISC', 'KEYM', 'SLGM'}, 'soulgem': {'SLGM'}, 'potion': {'ALCH'}, 'ingredient': {'INGR'},
    'scroll': {'SCRL'}, 'spell': {'SPEL'}, 'enchantment': {'ENCH'}, 'magiceffect': {'MGEF'},
    'keyword': {'KYWD', 'LCRT'}, 'locationreftype': {'LCRT'}, 'globalvariable': {'GLOB'}, 'formlist': {'FLST'},
    'leveleditem': {'LVLI'}, 'leveledactor': {'LVLN'}, 'leveledspell': {'LVSP'}, 'outfit': {'OTFT'},
    'faction': {'FACT'}, 'message': {'MESG'}, 'sound': {'SOUN'}, 'soundcategory': {'SNCT'}, 'static': {'STAT'},
    'door': {'DOOR'}, 'container': {'CONT'}, 'activator': {'ACTI', 'FURN', 'FLOR', 'TACT'}, 'furniture': {'FURN'},
    'flora': {'FLOR'}, 'talkingactivator': {'TACT'}, 'light': {'LIGH'}, 'location': {'LCTN'}, 'cell': {'CELL'},
    'worldspace': {'WRLD'}, 'topic': {'DIAL'}, 'topicinfo': {'INFO'}, 'scene': {'SCEN'}, 'package': {'PACK'},
    'idle': {'IDLE'}, 'imagespacemodifier': {'IMAD'}, 'impactdataset': {'IPDS'}, 'explosion': {'EXPL'},
    'projectile': {'PROJ'}, 'hazard': {'HAZD'}, 'race': {'RACE'}, 'class': {'CLAS'}, 'combatstyle': {'CSTY'},
    'encounterzone': {'ECZN'}, 'effectshader': {'EFSH'}, 'visualeffect': {'RFCT'}, 'weather': {'WTHR'},
    'perk': {'PERK'}, 'shout': {'SHOU'}, 'wordofpower': {'WOOP'}, 'voicetype': {'VTYP'},
    'shaderparticlegeometry': {'SPGD'}, 'art': {'ARTO'}, 'associationtype': {'ASTP'}, 'colorform': {'CLFM'},
    'action': {'AACT'}, 'headpart': {'HDPT'}, 'musictype': {'MUSC'}, 'tree': {'TREE'}, 'textureset': {'TXST'},
    'apparatus': {'APPA'}, 'constructibleobject': {'COBJ'}, 'equipslot': {'EQUP'}, 'lightingtemplate': {'LGTM'},
    'imagespace': {'IMGS'}, 'outputmodel': {'SOPM'}, 'referencealias': {'QUST'}, 'locationalias': {'QUST'},
    'alias': {'QUST'}, 'activemagiceffect': None, 'utility': None, 'game': None, 'debug': None, 'math': None,
}


def bind(server):
    global S
    S = server


def _finding(level, kind, title, detail, rows=(), count=None):
    rows = list(rows)
    return {'level': level, 'kind': kind, 'title': title, 'detail': detail, 'rows': rows[:LIMIT_ROWS],
            'count': count if count is not None else len(rows)}


def _plural(n, one, many=None):
    return '%s %s' % ('{:,}'.format(n), one if n == 1 else (many or one + 's'))


# ---------- compiled scripts: what each property holds, up the extends chain ----------

class _Pex:
    """The parts of a compiled Papyrus script (.pex, big-endian) the check needs: what it extends, its properties'
    types. Layout after the Papyrus compiler's output as the community documents it (UESP's PEX file format)."""
    OPS = {0: 0, 1: 3, 2: 3, 3: 3, 4: 3, 5: 3, 6: 3, 7: 3, 8: 3, 9: 3, 10: 2, 11: 2, 12: 2, 13: 2, 14: 2, 15: 3,
           16: 3, 17: 3, 18: 3, 19: 3, 20: 1, 21: 2, 22: 2, 23: 3, 24: 2, 25: 3, 26: 1, 27: 3, 28: 3, 29: 3, 30: 2,
           31: 2, 32: 3, 33: 3, 34: 4, 35: 4}
    VAR_OPS = {23, 24, 25}          # (calls: a count of arguments follows the fixed ones)

    def __init__(self, b):
        self.b, self.p = b, 0
        if self.u32() != 0xFA57C0DE:
            raise ValueError('not a compiled script')
        self.p += 2 + 2 + 8
        for _ in range(3):
            self.wstr()
        self.strings = [self.wstr() for _ in range(self.u16())]
        if self.u8():
            self.p += 8
            for _ in range(self.u16()):
                self.p += 2 + 2 + 2 + 1
                n = self.u16()
                self.p += 2 * n
        for _ in range(self.u16()):
            self.p += 3
        self.parent, self.props = '', {}
        for _ in range(self.u16()):
            self.s()                            # (its name)
            self.p += 4
            parent = self.s()
            self.s()
            self.p += 4
            self.s()
            for _ in range(self.u16()):         # variables
                self.s(), self.s()
                self.p += 4
                self.value()
            props = {}
            for _ in range(self.u16()):
                name, ptype = self.s(), self.s()
                self.s()
                self.p += 4
                flags = self.u8()
                if flags & 4:
                    self.s()
                else:
                    if flags & 1:
                        self.function()
                    if flags & 2:
                        self.function()
                props[name.lower()] = ptype
            self.parent, self.props = parent, props
            break                               # (one object a script)

    def u8(self):
        self.p += 1
        return self.b[self.p - 1]

    def u16(self):
        self.p += 2
        return struct.unpack_from('>H', self.b, self.p - 2)[0]

    def u32(self):
        self.p += 4
        return struct.unpack_from('>I', self.b, self.p - 4)[0]

    def wstr(self):
        n = self.u16()
        self.p += n
        return self.b[self.p - n:self.p].decode('latin-1')

    def s(self):
        return self.strings[self.u16()]

    def value(self):
        t = self.u8()
        if t in (1, 2):
            self.p += 2
        elif t in (3, 4):
            self.p += 4
        elif t == 5:
            self.p += 1
        elif t != 0:
            raise ValueError('value of type %d' % t)
        return t

    def int_value(self):
        t = self.u8()
        if t != 3:
            raise ValueError('argument count of type %d' % t)
        self.p += 4
        return struct.unpack_from('>i', self.b, self.p - 4)[0]

    def function(self):
        self.p += 2 + 2 + 4 + 1
        n = self.u16()
        self.p += 4 * n                         # parameters (name, type)
        n = self.u16()
        self.p += 4 * n                         # locals
        for _ in range(self.u16()):
            op = self.u8()
            for _ in range(self.OPS[op]):
                self.value()
            if op in self.VAR_OPS:
                for _ in range(self.int_value()):
                    self.value()


class Scripts:
    """Compiled scripts of the load order, read when first asked: {name: _Pex or None}."""

    def __init__(self, gd):
        self.gd, self.got, self.unreadable = gd, {}, set()

    def get(self, name):
        low = name.lower()
        if low not in self.got:
            try:
                self.got[low] = _Pex(self.gd.read_file('scripts\\%s.pex' % low))
            except FileNotFoundError:
                self.got[low] = None
            except (ValueError, IndexError, struct.error, KeyError):
                self.got[low] = None            # (there, but Skyforge couldn't read it: not said to be missing)
                self.unreadable.add(low)
        return self.got[low]

    def missing(self, name):
        return self.get(name) is None and name.lower() not in self.unreadable

    def chain(self, name, depth=12):
        """[script, its parent, ...] as far as the compiled files go."""
        out = []
        while name and depth and name.lower() not in (x.lower() for x in out):
            out.append(name)
            p = self.get(name)
            if p is None:
                break
            name = p.parent
            depth -= 1
        return out

    def prop_type(self, script, prop):
        """(type of the property up the chain, or None when no script there has it; whether every script of the
        chain could be read)."""
        whole = True
        for s in self.chain(script):
            p = self.get(s)
            if p is None:
                whole = s.lower() in NATIVE
                break
            t = p.props.get(prop.lower())
            if t is not None:
                return t, True
        return None, whole

    def holds(self, ptype):
        """The record types a property of this type may hold, or None for any / unknown."""
        for s in self.chain(ptype.rstrip('[]')):
            if s.lower() in NATIVE:
                return NATIVE[s.lower()]
        return None


# ---------- the load order, gathered once a load ----------

_CACHE = {}


def _cached(gd, what, make):
    key = (id(gd), what)
    if key not in _CACHE:
        for k in [k for k in _CACHE if k[0] != id(gd)]:
            del _CACHE[k]
        _CACHE[key] = make()
    return _CACHE[key]


EDID_VERSION = 1


def _plugin_edids(p):
    """{editor ID lowercased: [form ID as the file writes it]} of one plugin's records that aren't placed things,
    kept in cache/edids by the file's name, size and time: read once a file, not once a load (6.5 s for the game
    and its Creation Club, so a minute or more at 2,000 plugins, every time)."""
    try:
        st = os.stat(p.path)
        name = '%s-%d-%d-v%d.json' % (os.path.basename(p.path).lower(), st.st_size, int(st.st_mtime), EDID_VERSION)
    except OSError:
        name = None
    folder = os.path.join(home.HOME, 'cache', 'edids')
    if name:
        try:
            with open(os.path.join(folder, name), encoding='utf-8') as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass
    out = {}
    for rec, _path in p.walk():
        if rec.tag in REF_TYPES or rec.tag in ('NAVM', 'LAND', 'INFO') or rec.flags & DELETED:
            continue
        try:
            e = p.fields(rec).get('EDID')
        except Exception:
            continue
        if e:
            out.setdefault(tes4.zstr(e).lower(), []).append(rec.formid)
    if name:
        try:
            os.makedirs(folder, exist_ok=True)
            stem = os.path.basename(p.path).lower() + '-'
            for old in os.listdir(folder):          # (an older copy of the same file's: gone)
                if old.startswith(stem) and old != name and old[len(stem):].split('-')[0].isdigit():
                    os.remove(os.path.join(folder, old))
            home.write_json(os.path.join(folder, name), out, indent=None)
        except (OSError, AttributeError):
            pass
    return out


def _edids(gd, skip=None):
    """{editor ID lowercased: [global form]} over the load order's records that aren't placed things (plugin
    `skip`, the one being checked, left out: its own come from the file being checked)."""
    def make():
        out = {}
        for i, p in enumerate(gd.plugins):
            if i == skip:
                continue
            tab = gd._table(i)
            for e, fids in _plugin_edids(p).items():
                lst = out.setdefault(e, [])
                for f in fids:
                    g = tab[f >> 24] | (f & 0xFFFFFF)
                    if g not in lst:
                        lst.append(g)
        return out
    return _cached(gd, ('edids', skip), make)


def _placed_bases(gd):
    """{global base form: placed people of it} over the load order's ACHR records (their winning versions)."""
    def make():
        out = {}
        for g, (i, rec) in gd.forms.items():
            if rec.tag != 'ACHR' or rec.flags & DELETED:
                continue
            try:
                b = gd.plugins[i].fields(rec).get('NAME')
            except Exception:
                continue
            if b and len(b) >= 4:
                base = gd.to_global(i, struct.unpack_from('<I', b)[0])
                out[base] = out.get(base, 0) + 1
        return out
    return _cached(gd, 'placed', make)


# ---------- the check ----------

class _Plugin:
    """The plugin being checked, read from a file: its records by form, its numbering against the load order."""

    def __init__(self, gd, pf, name, self_index, keys=None):
        self.gd, self.pf, self.name, self.self_index = gd, pf, name, self_index
        self.masters = list(pf.header.get('masters', []))
        self.nm = len(self.masters)
        self.own_top = self_index if self_index is not None else len(gd.plugins)
        self.master_at = []
        for m in self.masters:
            low = m.lower()
            self.master_at.append(gd.names.index(low) if low in gd.names else None)
        self.keys = keys or {}              # {own local form ID: the key the page knows it by ('+R…', '+…', '+C…')}
        self.recs = {}                      # {canonical form: (Record, path)}
        for rec, path in pf.walk():
            self.recs[self.canon(rec.formid)] = (rec, path)

    def canon(self, v):
        b = v >> 24
        if b < self.nm:
            j = self.master_at[b]
            return (j << 24) | (v & 0xFFFFFF) if j is not None else ('missing', b, v & 0xFFFFFF)
        return (self.own_top << 24) | (v & 0xFFFFFF)

    def own(self, rec):
        return (rec.formid >> 24) >= self.nm

    def key(self, c):
        """The page's key for a canonical form."""
        if isinstance(c, tuple):
            return '%s:%06X' % (self.masters[c[1]], c[2])
        low = c & 0xFFFFFF
        if (c >> 24) == self.own_top:
            return self.keys.get(low) or '%s:%06X' % (self.name, low)
        return self.gd.key(c)

    def find(self, c):
        """(where, Record, fields getter) of a form as the game would have it with this plugin in place: this
        plugin's own version, else the load order's winner among the other files; None when there's none."""
        got = self.recs.get(c)
        if got is not None:
            return 'here', got[0], (lambda r=got[0]: self.pf.fields(r))
        if isinstance(c, tuple):
            return None
        gd = self.gd
        e = gd.forms.get(c)
        if e is None:
            return None
        if e[0] == self.self_index:         # (the active file's old version: the others' then, if any has it)
            others = [x for x in gd.versions.get(c, ()) if x[0] != self.self_index]
            if not others:
                return None
            e = others[-1]
        i, rec = e
        return i, rec, (lambda: gd.plugins[i].fields(rec))

    def tag(self, c):
        f = self.find(c)
        return f[1].tag if f else None

    def global_of(self, where, v):
        """A form ID as file `where` wrote it ('here' or a load-order index), made canonical."""
        if where == 'here':
            return self.canon(v)
        g = self.gd.to_global(where, v)
        if self.self_index is not None and (g >> 24) == self.self_index:
            return (self.own_top << 24) | (g & 0xFFFFFF)
        return g

    def is_engine(self, c):
        if isinstance(c, tuple):
            return False
        return (c & 0xFFFFFF) <= ENGINE_LAST and (c >> 24) < len(self.gd.names) and \
            self.gd.names[c >> 24] == 'skyrim.esm' or (c & 0xFFFFFF) <= ENGINE_LAST and self.nm == 0


def _label(P, c, rec=None):
    """'Name (EDID)' or the key, for a row."""
    try:
        f = P.find(c)
        if f is None:
            return P.key(c)
        fields = f[2]()
        e = tes4.zstr(fields.get('EDID', b''))
        return '%s %s' % (f[1].tag, e or P.key(c))
    except Exception:
        return P.key(c)


def _go(P, c, path=None):
    """Where a row goes in the page: {kind: record | thing | place, key, cell}."""
    key = P.key(c)
    f = P.find(c)
    tag = f[1].tag if f else ''
    if tag in REF_TYPES or (isinstance(key, str) and key.startswith('+') and not key.startswith(('+R', '+C'))):
        cell = None
        if path is None and c in P.recs:
            path = P.recs[c][1]
        if path:
            lab = next((lab for gt, lab, _o in reversed(path) if gt in (tes4.G_CELL_PERSISTENT, tes4.G_CELL_TEMPORARY,
                                                                          tes4.G_CELL_VWD)), None)
            if lab is not None:
                cell = P.key(P.canon(lab))
        elif not isinstance(c, tuple) and c in P.gd.ref_cell:
            cell = P.gd.key(P.gd.ref_cell[c])
        return {'kind': 'thing', 'key': key, 'cell': cell}
    if tag in ('CELL',) or (isinstance(key, str) and key.startswith('+C')):
        return {'kind': 'place', 'key': key}
    return {'kind': 'record', 'key': key}


def _row(P, c, text, path=None):
    return {'key': P.key(c), 'label': _label(P, c), 'text': text, 'go': _go(P, c, path)}


def check_plugin(gd, pf, name, self_index=None, keys=None, light=None, progress=None, files=True):
    """Findings for one plugin file read against the load order gd (it needn't be one of gd's files)."""
    t0 = time.time()
    P = _Plugin(gd, pf, name, self_index, keys)
    scripts = Scripts(gd)
    out = []
    light = pf.light if light is None else light

    # masters: all loaded (Skyforge loads them with the plugin; a plugin checked from elsewhere may lack one)
    missing_m = [m for m, j in zip(P.masters, P.master_at) if j is None]
    if missing_m:
        out.append(_finding('fix', 'masters', 'Masters not loaded', '%s needs %s, which %s loaded: the game won\'t '
                            'start with it.' % (name, ', '.join(missing_m), 'isn\'t' if len(missing_m) == 1 else 'aren\'t')))

    dead, to_deleted, past = [], [], []
    used = {}                       # {canonical target: first canonical record pointing at it} (not itself)
    unread_types, unread_fields = {}, {}
    edids = {}                      # {edid lower: [(canonical, EDID)]} of this plugin's records
    doors, navs, quests, vmads, models = [], [], [], [], []
    n_recs = 0
    total = max(1, len(P.recs))
    for n, (c, (rec, path)) in enumerate(P.recs.items()):
        if progress and n % 5000 == 0:
            progress(n / total, 'Reading %s' % name)
        n_recs += 1
        if rec.flags & DELETED:
            continue
        tag = rec.tag
        try:
            fields = list(tes4.iter_subrecords(pf.data(rec)))
        except Exception:
            unread_types[tag] = unread_types.get(tag, 0) + 1
            continue
        if tag == 'NAVM':
            navs.append((c, rec, path, fields))
            continue
        for t, b in fields:
            if t == 'EDID' and tag not in REF_TYPES:
                e = tes4.zstr(b)
                if e:
                    edids.setdefault(e.lower(), []).append((c, e))
            elif t == 'VMAD':
                vmads.append((c, rec, path, b))
            elif t in MODEL_FIELDS or (tag == 'TXST' and t in TEXTURE_FIELDS):
                models.append((c, rec, t, b))
            elif t == 'XTEL' and tag in REF_TYPES:
                doors.append((c, rec, path, b))
        if tag == 'QUST':
            quests.append((c, rec, fields))
        if tag not in fidmap.LAYOUTS:
            unread_types[tag] = unread_types.get(tag, 0) + 1
            continue
        found = []
        for t, b in fields:
            if tag == 'EXPL' and t == 'DATA' and len(b) < 48:
                continue            # (an older, shorter explosion DATA: floats where the newer one has form IDs)
            try:
                fidmap.field(tag, t, b, lambda v, t=t: (found.append((t, v)), v)[1])
            except (fidmap.Unknown, struct.error, IndexError, ValueError):
                unread_fields[(tag, t)] = unread_fields.get((tag, t), 0) + 1
        for t, v in found:
            if not v or v == 0xFFFFFFFF:
                continue
            if (v >> 24) > P.nm:
                past.append((c, path, t, v))
                continue
            tc = P.canon(v)
            if tc != c and tc not in used:
                used[tc] = c
            if P.is_engine(tc) or t == 'VMAD':      # (scripts' properties are said under scripts, below)
                continue
            f = P.find(tc)
            if f is None:
                dead.append((c, path, t, tc))
            elif f[1].flags & DELETED:
                to_deleted.append((c, path, t, tc))

    # dead links
    if dead:
        rows = [_row(P, c, '%s points at %s, which isn\'t in the load order' % (t, P.key(tc)), path) for c, path, t, tc in dead]
        out.append(_finding('fix', 'links', 'Links to nothing', '%s point at forms that aren\'t in the load order: '
                            'the game treats them as empty, and some (a missing race, a missing base) crash it. '
                            'Open each and pick what it should be, or take the link out.'
                            % _plural(len({d[0] for d in dead}), 'record'), rows, len(dead)))
    if past:
        rows = [_row(P, c, '%s holds %08X: its first two digits name no master of the plugin' % (t, v), path) for c, path, t, v in past]
        out.append(_finding('fix', 'links', 'Links past the masters', 'Form IDs whose file number is past the plugin\'s '
                            'own: the game can\'t tell what they mean.', rows))
    if to_deleted:
        rows = [_row(P, c, '%s points at %s, which is deleted' % (t, P.key(tc)), path) for c, path, t, tc in to_deleted]
        out.append(_finding('look', 'links', 'Links to deleted records', 'These point at records a plugin deletes: '
                            'the link leads to nothing in game.', rows))

    # scripts on records and references
    no_script, wrong, nowhere, no_prop = {}, [], [], []

    def check_scripts(c, path, lst, where):
        for s in lst or ():
            nm = s.get('name') or ''
            if not nm:
                continue
            if scripts.get(nm) is None:
                if nm.lower() not in NATIVE and scripts.missing(nm):
                    no_script.setdefault(nm.lower(), [nm, []])[1].append((c, path))
                continue
            for pr in s.get('props') or ():
                ptype, whole = scripts.prop_type(nm, pr['name'])
                if ptype is None:
                    if whole:
                        no_prop.append((c, path, '%s has no property %s (%s)' % (nm, pr['name'], where)))
                    continue
                if pr.get('type') not in (1, 11):
                    continue
                vals = pr['value'] if pr.get('type') == 11 else [pr['value']]
                holds = scripts.holds(ptype)
                for v in vals or ():
                    if not isinstance(v, (list, tuple)) or not v or not v[0]:
                        continue
                    fid = v[0]
                    alias = v[2] if len(v) > 2 else -1
                    if (fid >> 24) > P.nm:
                        continue
                    tc = P.canon(fid)
                    if P.is_engine(tc):
                        continue
                    ttag = P.tag(tc)
                    if ttag is None:
                        nowhere.append((c, path, '%s.%s points at %s, which isn\'t in the load order' % (nm, pr['name'], P.key(tc))))
                    elif holds is not None and alias in (-1, 0xFFFF) and ttag not in holds:
                        wrong.append((c, path, '%s.%s is a %s but holds %s, a %s: it will be None in game'
                                      % (nm, pr['name'], ptype, P.key(tc), ttag)))

    for c, rec, path, b in vmads:
        d = vmad.decode(b, lambda v: v, lambda v: '', rec.tag)
        if d is None:
            continue
        check_scripts(c, path, d.get('scripts'), 'on %s' % rec.tag)
        for a in (d.get('quest') or {}).get('aliases') or ():
            check_scripts(c, path, a.get('scripts'), 'on an alias')
    if nowhere:
        out.append(_finding('fix', 'scripts', 'Script properties pointing nowhere', 'A property set to a form that '
                            'isn\'t in the load order is None in game: the script fails where it uses it.',
                            [_row(P, c, t, path) for c, path, t in nowhere]))
    if wrong:
        out.append(_finding('fix', 'scripts', 'Script properties of the wrong kind', 'The property\'s type can\'t hold '
                            'what it\'s set to (a base object in an ObjectReference property, say): it will be None '
                            'in game.', [_row(P, c, t, path) for c, path, t in wrong]))
    if no_script:
        rows = [_row(P, c, '%s isn\'t in Data\\Scripts or an archive' % nm, path)
                for nm, lst in no_script.values() for c, path in lst]
        out.append(_finding('look', 'scripts', 'Scripts that aren\'t there', '%s attached here %s no compiled '
                            '.pex in the game\'s files: nothing runs, and the game logs an error each time. Compile '
                            'it (Gameplay › Scripts), or ship it with the mod.'
                            % (_plural(len(no_script), 'script'), 'has' if len(no_script) == 1 else 'have'), rows))
    if no_prop:
        out.append(_finding('info', 'scripts', 'Properties the script hasn\'t got', 'Set on the record, but the '
                            'script (as compiled) has no such property: the value is ignored, and the game logs it.',
                            [_row(P, c, t, path) for c, path, t in no_prop]))

    # editor IDs
    twice = [(e, lst) for e, lst in edids.items() if len({c for c, _e in lst}) > 1]
    if twice:
        rows = [_row(P, c, 'editor ID %s is used %d times in the plugin' % (lst[0][1], len(lst))) for _e, lst in twice for c, _x in lst]
        out.append(_finding('fix', 'edids', 'Editor IDs used twice', 'Two records of the plugin share an editor '
                            'ID: scripts, the console and the Creation Kit find only one of them. Rename one.', rows))
    new_ids = [(c, e) for low, lst in edids.items() for c, e in lst
               if (c >> 24) == P.own_top and len(lst) == 1]
    if new_ids:
        lo = _edids(gd, P.self_index)
        clash = []
        for c, e in new_ids:
            for g in lo.get(e.lower(), ()):
                if g != c:                      # (a later plugin's override of this same record carries its ID)
                    clash.append((c, e, g))
                    break
        if clash:
            out.append(_finding('look', 'edids', 'Editor IDs another plugin uses', 'A new record has the editor ID '
                                'of another form in the load order: the console, scripts that look it up and the '
                                'Creation Kit can find the wrong one.',
                                [_row(P, c, '%s is also %s' % (e, gd.key(g))) for c, e, g in clash]))

    # light plugin: own form IDs in range, at most 2,048 of them
    own_ids = [c & 0xFFFFFF for c in P.recs if not isinstance(c, tuple) and (c >> 24) == P.own_top]
    if light:
        low = 0x001 if pf.header.get('version', 0) >= 1.71 else LIGHT_FIRST
        out_of = [c for c in P.recs if not isinstance(c, tuple) and (c >> 24) == P.own_top
                  and not (low <= (c & 0xFFFFFF) <= LIGHT_LAST)]
        room = LIGHT_LAST - low + 1
        if out_of:
            out.append(_finding('fix', 'light', 'Too many records for a light plugin', '%s of the plugin\'s own records '
                                'have form IDs outside %03X–FFF: a light plugin holds at most %s new records, and the game '
                                'mixes the rest up. Save it as a regular .esp, or split it.'
                                % ('{:,}'.format(len(out_of)), low, '{:,}'.format(room)),
                                [_row(P, c, 'form ID %06X' % (c & 0xFFFFFF)) for c in out_of]))
        else:
            out.append(_finding('info' if len(own_ids) < room * 0.9 else 'look', 'light', 'Light plugin',
                                '%s of the %s new records a light plugin can hold.' % ('{:,}'.format(len(own_ids)),
                                                                                     '{:,}'.format(room))))

    # a name with more than one dot: the game finds its SEQ file by the name cut at the FIRST dot (docs/exe-research.md)
    if os.path.basename(name).count('.') > 1:
        out.append(_finding('look', 'name', 'A plugin name with more than one dot', 'The game looks for this plugin\'s '
                            'start-game quests in SEQ\\%s, the name cut at its first dot, so another plugin starting '
                            'with the same words could share it. Skyforge writes it there; a name with one dot is '
                            'safer.' % gamedata.seq_name(name)))

    # new things nothing uses
    lonely = []
    for c, (rec, path) in P.recs.items():
        if rec.tag in REACH_TYPES and not rec.flags & DELETED and not isinstance(c, tuple) and \
                (c >> 24) == P.own_top and c not in used:
            lonely.append(c)
    if lonely:
        out.append(_finding('look', 'unused', 'New things nothing uses', '%s of the plugin\'s own are in no '
                            'container, leveled list, recipe, outfit, quest, script property or placed reference of '
                            'the plugin: a player can\'t come across them (unless a script finds them another way).'
                            % _plural(len(lonely), 'record'),
                            [_row(P, c, 'a new %s nothing in the plugin points at' % REACH_TYPES[P.recs[c][0].tag]) for c in lonely]))

    # doors: the other side should lead back
    one_way, no_door = [], []
    for c, rec, path, b in doors:
        if len(b) < 4:
            continue
        v = struct.unpack_from('<I', b)[0]
        if not v:
            continue
        dc = P.canon(v)
        f = P.find(dc)
        if f is None:
            no_door.append((c, path, 'leads to %s, which isn\'t in the load order' % P.key(dc)))
            continue
        where, drec, dfields = f
        if drec.flags & DELETED:
            no_door.append((c, path, 'leads to %s, which is deleted' % P.key(dc)))
            continue
        x = dfields().get('XTEL')
        back = P.global_of(where, struct.unpack_from('<I', x)[0]) if x and len(x) >= 4 else None
        if back != c:
            one_way.append((c, path, 'its other side, %s, %s' % (P.key(dc), 'leads nowhere' if back is None or not x
                                                                   else 'leads to %s instead' % P.key(back))))
    if no_door:
        out.append(_finding('fix', 'doors', 'Doors to nowhere', 'A load door whose other side isn\'t there: using it '
                            'loads nothing, or crashes.', [_row(P, c, t, path) for c, path, t in no_door]))
    if one_way:
        out.append(_finding('look', 'doors', 'Doors with no way back', 'A load door whose other side doesn\'t lead '
                            'back to it: through it and back again, the player arrives somewhere else. Right-click the '
                            'door › Lead to… links both ways.', [_row(P, c, t, path) for c, path, t in one_way]))

    # navmesh doors: each door triangle names a load door
    nav_bad, nav_look = [], []
    for c, rec, path, fields in navs:
        b = next((x for t, x in fields if t == 'NVNM'), None)
        if not b:
            continue
        try:
            d = navmesh.decode(b)
        except (ValueError, struct.error):
            continue
        for tri, _crc, ref in d['doors']:
            if not ref:
                nav_bad.append((c, path, 'triangle %d is marked a door but names none' % tri))
                continue
            rc = P.canon(ref)
            f = P.find(rc)
            if f is None or f[1].flags & DELETED:
                nav_bad.append((c, path, 'triangle %d\'s door %s isn\'t there' % (tri, P.key(rc))))
            elif f[1].tag != 'REFR' or not f[2]().get('XTEL'):
                nav_look.append((c, path, 'triangle %d\'s door %s isn\'t a load door' % (tri, P.key(rc))))
    if nav_bad:
        out.append(_finding('fix', 'navmesh', 'Navmesh doors without a door', 'A navmesh door triangle whose door '
                            'isn\'t there: people walk to it and can\'t go through. Generate the navmesh again.',
                            [_row(P, c, t, path) for c, path, t in nav_bad]))
    if nav_look:
        out.append(_finding('look', 'navmesh', 'Navmesh doors at a door that leads nowhere', 'The triangle names a '
                            'door, but that door doesn\'t lead to another place.', [_row(P, c, t, path) for c, path, t in nav_look]))

    # quest aliases that can't fill
    cant = []
    placed = None
    for c, rec, fields in quests:
        blocks, _span = schema._alias_blocks(fields)
        for a in blocks:
            by = {}
            for t, b in a:
                by.setdefault(t, b)
            flags = struct.unpack_from('<I', by['FNAM'])[0] if len(by.get('FNAM', b'')) >= 4 else 0
            if flags & 0x2:                                 # (optional: the quest starts without it)
                continue
            alias = tes4.zstr(by.get('ALID', b'')) or 'alias'
            if 'ALUA' in by and len(by['ALUA']) >= 4:
                v = struct.unpack_from('<I', by['ALUA'])[0]
                ac = P.canon(v)
                if P.is_engine(ac):             # (the player: the engine's own)
                    continue
                f = P.find(ac)
                if f is None:
                    cant.append((c, '%s: its unique actor %s isn\'t in the load order' % (alias, P.key(ac))))
                    continue
                if f[1].tag != 'NPC_':
                    cant.append((c, '%s: its unique actor %s is a %s, not a person' % (alias, P.key(ac), f[1].tag)))
                    continue
                acbs = f[2]().get('ACBS', b'')
                if len(acbs) >= 4 and not struct.unpack_from('<I', acbs)[0] & 0x20:
                    cant.append((c, '%s: %s isn\'t marked Unique, so it can\'t fill a unique actor alias' % (alias, P.key(ac))))
                    continue
                if placed is None:
                    placed = dict(_placed_bases(gd))
                    for pc, (prec, _pp) in P.recs.items():
                        if prec.tag == 'ACHR' and not prec.flags & DELETED:
                            nb = P.pf.fields(prec).get('NAME')
                            if nb:
                                bc = P.canon(struct.unpack_from('<I', nb)[0])
                                placed[bc] = placed.get(bc, 0) + 1
                if not placed.get(ac):
                    cant.append((c, '%s: %s is placed nowhere in the load order' % (alias, P.key(ac))))
            elif 'ALFR' in by and len(by['ALFR']) >= 4:
                v = struct.unpack_from('<I', by['ALFR'])[0]
                if not v:
                    cant.append((c, '%s: forced to a reference, but none is chosen' % alias))
                    continue
                rc = P.canon(v)
                if P.is_engine(rc):
                    continue
                f = P.find(rc)
                if f is None or f[1].flags & DELETED:
                    cant.append((c, '%s: its reference %s isn\'t there' % (alias, P.key(rc))))
                elif f[1].tag not in REF_TYPES:
                    cant.append((c, '%s: forced to %s, a %s, not a placed thing' % (alias, P.key(rc), f[1].tag)))
    if cant:
        out.append(_finding('fix', 'quests', 'Quest aliases that can\'t fill', 'An alias that isn\'t optional and can\'t '
                            'be filled stops its quest from starting. Fix what it\'s filled with, or tick Optional.',
                            [_row(P, c, t) for c, t in cant]))

    # meshes and textures the plugin's records name
    if files:
        miss_mesh, miss_tex = [], []
        seen = {}

        def there(rel):
            if rel not in seen:
                try:
                    seen[rel] = gd.find_file(rel) is not None
                except Exception:
                    seen[rel] = True
            return seen[rel]
        for c, rec, t, b in models:
            if isinstance(c, tuple) or (c >> 24) != P.own_top and P.self_index is not None and \
                    _same_field_as_winner(P, c, t, b):
                continue
            p = tes4.zstr(b).strip().replace('/', '\\').lstrip('\\')
            if not p:
                continue
            if t in TEXTURE_FIELDS:
                rel = p if p.lower().startswith('textures\\') else 'textures\\' + p
                if not there(rel):
                    miss_tex.append((c, '%s names %s' % (t, rel)))
            else:
                if not p.lower().endswith('.nif'):
                    continue
                rel = p if p.lower().startswith('meshes\\') else 'meshes\\' + p
                if not there(rel):
                    miss_mesh.append((c, '%s names %s' % (t, rel)))
        if miss_mesh:
            out.append(_finding('fix', 'files', 'Meshes that aren\'t there', '%s named by the plugin\'s records '
                                'aren\'t in Data or an archive: the thing is invisible in game, and some (people, '
                                'creatures, things one picks up) crash it.' % _plural(len({r[1] for r in miss_mesh}), 'mesh', 'meshes'),
                                [_row(P, c, t) for c, t in miss_mesh]))
        if miss_tex:
            out.append(_finding('look', 'files', 'Textures that aren\'t there', 'Texture sets naming files that aren\'t '
                                'in Data or an archive: they draw purple in game.', [_row(P, c, t) for c, t in miss_tex]))

    # what wasn't looked at
    skip = sorted(unread_types.items(), key=lambda x: -x[1])
    if skip:
        out.append(_finding('info', 'unread', 'Not checked for links', '%s of kinds Skyforge can\'t read field by field '
                            'yet (%s).' % (_plural(sum(n for _t, n in skip), 'record'), ', '.join('%s %s' % (n, t) for t, n in skip[:8]))))
    rank = {'fix': 0, 'look': 1, 'info': 2}
    out.sort(key=lambda f: rank[f['level']])
    return {'findings': out, 'records': n_recs, 'seconds': round(time.time() - t0, 2), 'plugin': name,
            'unread_fields': {'%s %s' % k: n for k, n in sorted(unread_fields.items(), key=lambda x: -x[1])[:20]}}


def _same_field_as_winner(P, c, t, b):
    """An override's model field left as the master has it: not this plugin's to answer for."""
    gd = P.gd
    e = gd.forms.get(c)
    if e is None:
        return False
    vs = [x for x in gd.versions.get(c, [e]) if x[0] != P.self_index]
    for i, rec in vs:
        try:
            if gd.plugins[i].fields(rec).get(t) == b:
                return True
        except Exception:
            pass
    return False


# ---------- the plugin as Save would write it ----------

def check_unsaved(progress=None):
    """Check my mod over the active (or new) plugin with the unsaved edits laid in, as Save would write it."""
    gd, ed = S.GD, S.ED
    name = S.ACTIVE or S.NEW_NAME
    if not name:
        if not ed:
            return {'findings': [], 'plugin': None, 'records': 0, 'nothing': True}
        name = 'Unsaved.esp'
    light = (bool(S.NEW_LIGHT) and not S.ACTIVE) or name.lower().endswith('.esl')
    ai = gd.names.index(name.lower()) if name.lower() in gd.names else None
    if not ed and ai is not None:
        got = check_plugin(gd, gd.plugins[ai], name, ai, light=gd.plugins[ai].light or light, progress=progress)
        got['saved'] = True
        return got
    try:
        data_dir, _new = S._save_dir(name)
    except espwrite.CantSave as e:
        return {'findings': [_finding('fix', 'save', 'Save would refuse', str(e))], 'plugin': name, 'records': 0}
    if ai is not None and S.plugin_path(name):
        data_dir = os.path.dirname(S.plugin_path(name))
    w = espwrite.Writer(gd, ed, name, data_dir, light=light or None)
    if w.exists and ai is not None:
        light = light or gd.plugins[ai].light
    try:
        w.build()
    except espwrite.CantSave as e:
        return {'findings': [_finding('fix', 'save', 'Save would refuse', str(e))], 'plugin': name, 'records': 0}
    # (the page's keys for what's new: placed things '+…', records '+R…', places '+C…')
    keys = {}
    for k, f in getattr(w, 'made', {}).items():
        keys[f & 0xFFFFFF] = k
    for k, f in getattr(w, 'new_records', {}).items():
        keys[f & 0xFFFFFF] = k
    for k, f in getattr(w, 'place_fid', {}).items():
        if k.startswith('+C') and '|' not in k:
            keys[f & 0xFFFFFF] = k
    folder = os.path.join(home.HOME, 'cache')
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='checkmod-', suffix='.esp', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as fh:
            for chunk in w.tree.chunks():
                fh.write(chunk)
        pf = tes4.PluginFile(tmp)
        try:
            got = check_plugin(gd, pf, name, ai, keys=keys, light=light, progress=progress)
        finally:
            pf.close()
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    got['saved'] = False
    if w.warnings:
        got['findings'].append(_finding('info', 'save', 'Save says', ' '.join(w.warnings)))
    return got


_WARM = {'gd': None}


def warm():
    """Gather the load order's editor IDs in the background after a load, so the first check before Save doesn't
    wait for them (read once a file, then from cache/edids)."""
    import threading
    gd = S.GD
    if gd is None or S.STATE.get('loading') or _WARM['gd'] is gd:
        return {'warm': False}
    _WARM['gd'] = gd
    name = S.ACTIVE
    skip = gd.names.index(name.lower()) if name and name.lower() in gd.names else None

    def run():
        try:
            _edids(gd, skip)
        except Exception:
            pass                    # (a plugin let go of mid-way, at Save: the check gathers what it needs itself)
    threading.Thread(target=run, daemon=True).start()
    return {'warm': True}


def checkmod_get(q=None):
    try:
        return check_unsaved()
    except Exception as e:          # (a check that fails mustn't stop Save: the page says so and lets it go on)
        import traceback
        traceback.print_exc()
        return {'error': 'Check my mod couldn\'t finish (%s).' % e}


# ---------- overridden by a later plugin ----------

def overridden(keys):
    """{key: the last plugin after the active file that has that form} for the keys given that have one. With no
    active file (or a new one not saved yet, which loads last) nothing overrides."""
    gd = S.GD
    name = S.ACTIVE
    if not gd or not name or name.lower() not in gd.names:
        return {}
    ai = gd.names.index(name.lower())
    out = {}
    for k in keys or ():
        if not isinstance(k, str) or ':' not in k or k.startswith('+'):
            continue
        try:
            g = gd.from_key(k)
        except (ValueError, KeyError):
            continue
        vs = gd.versions.get(g)
        if not vs:
            continue
        last = vs[-1][0]
        if last > ai:
            out[k] = {'by': os.path.basename(gd.plugins[last].path),
                      'mine': any(i == ai for i, _r in vs),
                      'after': [os.path.basename(gd.plugins[i].path) for i, _r in vs if i > ai]}
    return out


def overridden_post(body):
    return {'overridden': overridden((body or {}).get('keys') or [])}


GET = {'/api/checkmod': checkmod_get}
POST = {'/api/overridden': overridden_post}
