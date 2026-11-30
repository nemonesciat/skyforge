"""Merge another plugin in (File menu): every record and placed reference of another loaded plugin copied into the
active plugin, as xEdit's merge scripts and zMerge do. Its own forms get new form IDs of the active plugin's; every
link to them, in its records, in the active plugin's own and in the unsaved edits, is re-pointed (fidmap's layouts,
esl.py's readers for land, navmeshes and the navmesh info map); the masters it needs are added. Its records that
override a master's go in as overrides (the later of the two files wins where both change the same record).

It is an edit like the others (ED.meta['$merge'] = [plugin names], one Undo); Save does the work (espwrite.Writer
calls plan_need, allocate, write and copy_files here), then loads the game again without the merged plugin. Files
named after its form IDs are COPIED under the new names (FaceGen heads and tints under the active plugin's name, its
voice files); its start-game quests go into the active plugin's SEQ with the rest. Its scripts, archives and other
files are listed: they still have to come along. The merged plugin itself is never changed or deleted: once merged it
is not needed, and should be turned off (with both on, everything it adds is in the game twice).

Refused: the game's own files; plugins with records Skyforge can't read field by field; plugins whose scripts name
them by file (GetFormFromFile / IsPluginInstalled / GetModByName with its name: after a merge those find nothing);
merging into a localized plugin."""
import json
import os
import re
import struct

import bsa
import esl
import fidmap
import gamedata
import home
import hostos
import plugintree
import tes4
import vmad

KEY = '$merge'
NAVI_FORM = 0x00012FB4
NONE = 0xFFFFFFFF                   # ("none" where a field holds a form or a number: a book's skill -1; left as it is)
_KIDS = (tes4.G_WORLD_CHILDREN, tes4.G_CELL_CHILDREN, tes4.G_TOPIC_CHILDREN)


class CantMerge(ValueError):
    """Merging would need something that can't be done safely: nothing changed."""


def pending(edits):
    """The plugins waiting to be merged in at the next Save, in the order asked."""
    return list((getattr(edits, 'meta', None) or {}).get(KEY) or [])


def _index(gd, name):
    low = name.lower()
    if low not in gd.names:
        raise CantMerge('%s isn\'t loaded: tick it in File > Data first.' % name)
    return gd.names.index(low)


def _name(gd, i):
    return os.path.basename(gd.plugins[i].path)


# ---------- reading the merged plugin's records ----------

def _fields(gd, i, rec, fn):
    """A record of plugin i as [(tag, bytes)] with fn over every form ID (as the plugin wrote them); a localized
    plugin's text read out of its strings files."""
    fields = list(tes4.iter_subrecords(rec.data() if isinstance(rec, plugintree.Rec) else gd.plugins[i].data(rec)))
    try:
        if rec.tag == 'LAND':
            return esl._land(fields, fn)
        if rec.tag == 'NAVM':
            return esl._navm(fields, fn)
        if rec.tag == 'NAVI':
            return esl._navi(fields, fn)
        if rec.tag in esl._NO_FIDS:
            return fields
        g = gd.to_global(i, rec.formid)
        lstring = None
        if gd.plugins[i].localized:
            lstring = lambda b, tag='FULL': gd.text(i, rec.tag, tag, b, g).encode('cp1252', 'replace') + b'\0'
        out = []
        for t, b in fields:
            out.append((t, fidmap.field(rec.tag, t, b, fn, lstring)))
        return out
    except fidmap.Unknown as e:
        raise CantMerge('%s %s has %s, which Skyforge can\'t copy safely yet.' % (rec.tag, gd.key(gd.to_global(i, rec.formid)), e))
    except esl.CantCompact as e:
        raise CantMerge('%s %s: Skyforge can\'t read %s.' % (rec.tag, gd.key(gd.to_global(i, rec.formid)), e))
    except (struct.error, ValueError, IndexError) as e:
        raise CantMerge('%s %s couldn\'t be read (%s).' % (rec.tag, gd.key(gd.to_global(i, rec.formid)), e))


def _scripts_in(d, out):
    if isinstance(d, dict):
        for k, v in d.items():
            if k in ('file', 'script') and isinstance(v, str) and v:
                out.add(v)
            elif k == 'scripts' and isinstance(v, list):
                for s in v:
                    if isinstance(s, dict) and s.get('name'):
                        out.add(s['name'])
            _scripts_in(v, out)
    elif isinstance(d, list):
        for x in d:
            _scripts_in(x, out)


def _script_names(gd, i):
    out = set()
    p = gd.plugins[i]
    for rec, _path in p.walk():
        b = p.fields(rec).get('VMAD')
        if not b:
            continue
        try:
            d = vmad.decode(b, lambda v: v, lambda v: '', rec.tag)
        except Exception:
            d = None
        if d:
            _scripts_in(d, out)
    return sorted(out, key=str.lower)


def _script_bytes(gd, name):
    for rel in ('scripts\\%s.pex' % name, 'scripts\\source\\%s.psc' % name, 'source\\scripts\\%s.psc' % name):
        try:
            yield rel, gd.read_file(rel)
        except (FileNotFoundError, OSError, KeyError):
            continue


def _loose_under(gd, top, extra=()):
    """[(rel, real path)] for loose files under a Data folder path (through MO2 / extra folders when loaded that way),
    and under the given plugin folders."""
    top = bsa.norm(top).rstrip('\\')
    found = {}
    if gd.view:
        for rel, p in gd.view.under(top):
            found[rel] = p
    roots = [] if gd.view else [gd.data_dir]
    roots += [d for d in extra if d]
    for root in dict.fromkeys(roots):
        base = os.path.join(root, *top.split('\\'))
        if not os.path.isdir(base):
            base = hostos.ci_join(root, top.replace('\\', '/'))
            if not base or not os.path.isdir(base):
                continue
        for d, _dirs, files in os.walk(base):
            for f in files:
                rel = bsa.norm(top + '\\' + os.path.relpath(os.path.join(d, f), base))
                found.setdefault(rel, os.path.join(d, f))
    return sorted(found.items())


def _archived_under(gd, top):
    pre = bsa.norm(top).rstrip('\\') + '\\'
    out = {}
    for a in gd.archives():
        for rel in a.files:
            if rel.startswith(pre):
                out.setdefault(rel, os.path.basename(a.path))
    return out


_VOICE = re.compile(r'^(.*_)([0-9A-Fa-f]{8})(_\d+\.(?:wav|lip|fuz|xwm))$', re.I)
_FACE = re.compile(r'^([0-9A-Fa-f]{8})(\.(?:nif|dds|tri))$', re.I)
FACEGEOM = 'meshes\\actors\\character\\facegendata\\facegeom\\'
FACETINT = 'textures\\actors\\character\\facegendata\\facetint\\'


def _named_files(gd, i):
    """{rel: where (the loose file's real path, or the archive's name)} of the files named after plugin i's form IDs:
    FaceGen and voices (loose ones beside the plugin too, wherever it was loaded from)."""
    name = gd.names[i]
    folder = os.path.dirname(gd.plugins[i].path)
    out = {}
    for top in (FACEGEOM + name, FACETINT + name, 'sound\\voice\\' + name):
        out.update(_archived_under(gd, top))
        for rel, real in _loose_under(gd, top, [folder]):
            out[rel] = real
    return out


# ---------- what the page shows first ----------

def look(gd, i, active=None, new_name=None, edits=None):
    """What merging plugin i into the active one (load-order index `active`, or a new plugin `new_name`) would do:
    {plugin, into, records {type: n}, own, overrides, placed, cells, worlds, masters_added, dependents, scripts
    [{name, where, names_it}], files {facegen, voices, archives, strings, seq}, refuse [reasons], notes}."""
    p = gd.plugins[i]
    name = _name(gd, i)
    into = _name(gd, active) if active is not None else new_name
    refuse, notes = [], []
    if name.lower() in (n.lower() for n in gamedata.OFFICIAL) or name.lower().startswith('cc') and name.lower() in \
            (n.lower() for n in gamedata.official_plugins(gd.data_dir)):
        refuse.append('%s is one of the game\'s own files: it stays as it is.' % name)
    if active is not None and active == i:
        refuse.append('%s is the active file: choose another plugin to merge into it.' % name)
    if active is not None and gd.plugins[active].localized:
        refuse.append('%s is localized (its text in strings files): merging into it isn\'t done yet. File › '
                      'Delocalize it first.' % into)
    if not into:
        refuse.append('There is no active file: make or choose the plugin to merge into first.')
    own_idx = len(p.header['masters'])
    by_type, own, over, placed, cells, worlds = {}, 0, 0, 0, 0, 0
    needed = set()
    bad = None
    for rec, _path in p.walk():
        by_type[rec.tag] = by_type.get(rec.tag, 0) + 1
        if rec.formid >> 24 >= own_idx:
            own += 1
        else:
            over += 1
        if rec.tag in gamedata.REF_TYPES and rec.tag != 'NAVM':
            placed += 1
        elif rec.tag == 'CELL':
            cells += 1
        elif rec.tag == 'WRLD':
            worlds += 1
        if bad is None:
            def fn(v):
                g = gd.to_global(i, v)
                needed.add(g >> 24)
                return v
            try:
                _fields(gd, i, rec, fn)
            except CantMerge as e:
                bad = str(e)
    if bad:
        refuse.append(bad)
    merging = set(pending(edits)) if edits else set()
    masters_now = set()
    if active is not None:
        masters_now = {m.lower() for m in gd.plugins[active].header['masters']}
    needed.discard(i)
    added = [_name(gd, o) for o in sorted(needed) if o < len(gd.plugins) and gd.names[o] not in masters_now
             and o != active and _name(gd, o) not in merging]
    dependents = [_name(gd, j) for j, q in enumerate(gd.plugins)
                  if j != active and name.lower() in (m.lower() for m in q.header['masters'])]
    scripts = []
    low = name.lower().encode('cp1252', 'replace')
    for s in _script_names(gd, i):
        where, names_it = None, False
        for rel, data in _script_bytes(gd, s):
            where = where or gd.find_file(rel)
            if low in data.lower():
                names_it = True
        scripts.append({'name': s, 'where': where or 'not found', 'names_it': names_it})
    naming = [s['name'] for s in scripts if s['names_it']]
    if naming:
        refuse.append('Script%s %s name%s %s by its file name (GetFormFromFile and the like): merged, %s would find '
                      'nothing. Merging is left alone.' % ('s' if len(naming) > 1 else '', ', '.join(naming[:6]) +
                                                           (' and %d more' % (len(naming) - 6) if len(naming) > 6 else ''),
                                                           '' if len(naming) > 1 else 's', name, 'they' if len(naming) > 1 else 'it'))
    named = _named_files(gd, i)
    stem = os.path.splitext(name)[0].lower()
    archives = [os.path.basename(a.path) for a in gd.archives()
                if os.path.basename(a.path).lower() in (stem + '.bsa',) or os.path.basename(a.path).lower().startswith(stem + ' - ')]
    strings_files = []
    if p.localized:
        strings_files = [rel for rel, _w in _archived_under(gd, 'strings').items() if os.path.basename(rel).startswith(stem + '_')]
        strings_files += [rel for rel, _p in _loose_under(gd, 'strings', [os.path.dirname(p.path)])
                          if os.path.basename(rel).startswith(stem + '_')]
    seq = gd.find_file('seq\\' + gamedata.seq_name(name).lower())     # (cut at the first dot, as the game reads it)
    if p.localized:
        notes.append('%s is localized: its text is copied in as plain text.' % name)
    if dependents:
        notes.append('%s list%s %s as a master: they still need it (Skyforge doesn\'t re-point other plugins).'
                     % (', '.join(dependents[:5]) + (' and %d more' % (len(dependents) - 5) if len(dependents) > 5 else ''),
                        '' if len(dependents) == 1 else '', name))
    if archives:
        notes.append('%s load only with %s: unpack them, or repack them under %s\'s name, before turning it off.'
                     % (', '.join(archives), name, into or 'the active plugin'))
    if scripts:
        notes.append('Its scripts aren\'t changed: they keep working as long as their .pex files come along (they '
                     'don\'t name the plugin).')
    notes.append('Scripts in OTHER plugins that look %s up by name (GetFormFromFile) can\'t be checked here.' % name)
    if active is not None and gd.plugins[active].header.get('flags', 0) & tes4.LIGHT:
        notes.append('%s is light: it holds at most 4,096 forms of its own; %d more are coming.' % (into, own))
    return {'plugin': name, 'into': into, 'records': dict(sorted(by_type.items())), 'own': own, 'overrides': over,
            'placed': placed, 'cells': cells, 'worlds': worlds, 'masters_added': added, 'dependents': dependents,
            'scripts': scripts, 'files': {'facegen': sorted(r for r in named if r.startswith('meshes') or r.startswith('textures')),
                                          'voices': len([r for r in named if r.startswith('sound')]),
                                          'archives': archives, 'strings': sorted(set(strings_files)), 'seq': seq},
            'refuse': refuse, 'notes': notes, 'pending': sorted(merging)}


# ---------- Save: the Writer's side ----------

def _merging(w):
    names = pending(w.edits)
    return [w.gd.names.index(n.lower()) for n in names if n.lower() in w.gd.names]


def plan_need(w, need):
    """espwrite.Writer.plan: the masters the merged plugins' records need go into `need`; the merged plugins
    themselves never become masters. Sets w.merging (load-order indexes) and w.merged_forms (every form they have a
    record for)."""
    gd = w.gd
    w.merging = sorted(_merging(w))
    w.merged_forms = set()
    w.merged_own = {}
    if not w.merging:
        return
    if w.ai is not None and gd.plugins[w.ai].localized:
        raise CantMerge('%s is localized: merging into it isn\'t done yet.' % w.name)
    merging = set(w.merging)
    for i in w.merging:
        p = gd.plugins[i]
        for rec, _path in p.walk():
            g = gd.to_global(i, rec.formid)
            w.merged_forms.add(g)
            if g >> 24 in merging:
                w.merged_own[g] = rec.tag

            def fn(v):
                o = gd.to_global(i, v) >> 24
                if o not in merging:
                    need.add(o)
                return v
            _fields(gd, i, rec, fn)
    for i in w.merging:
        need.discard(i)


def allocate(w, own, next_id):
    """New form IDs (own | n) for the merged plugins' own forms, from next_id; returns the next free one."""
    w.merge_map = {}
    for g in sorted(getattr(w, 'merged_own', {}), key=lambda g: (g >> 24, g & 0xFFFFFF)):
        w.merge_map[g] = own | next_id
        next_id += 1
    return next_id


def masters_after(w, old_masters, need):
    """The master list an existing plugin needs now: its own (less the plugins merged into it) and what's needed,
    in load order. None when it stays as it is."""
    gd = w.gd
    merging = {gd.names[i] for i in getattr(w, 'merging', ())}
    have = {m.lower() for m in old_masters}
    missing = [gd.names[o] for o in need if o < len(gd.names) and gd.names[o] not in have]
    drop = have & merging
    if not missing and not drop:
        return None
    unloaded = [m for m in old_masters if m.lower() not in gd.names]
    if unloaded:
        raise CantMerge('%s lists %s as a master, which isn\'t loaded: it can\'t be given new masters.'
                        % (w.name, ', '.join(unloaded)))
    keep = [m for m in old_masters if m.lower() not in drop]
    keep += [_name(gd, gd.names.index(n)) for n in missing]
    return sorted(dict.fromkeys(keep), key=lambda m: gd.names.index(m.lower()))


def remaster(w, old_head, old_masters):
    """The active plugin's tree re-pointed after its master list changed (w.masters already the new one): every
    form ID through the load order (to_global) and back as the plugin now numbers it (w.local), so its own forms,
    the masters' and the merged plugins' all land right. Returns the header fields with the new master list."""
    gd = w.gd
    ai = w.ai
    fn = lambda v: w.local(gd.to_global(ai, v)) if v and v != NONE else v
    changes = []
    for rec, _parent, _path in w.tree.records():
        try:
            old, new = esl._fields(rec, fn)
        except esl.CantCompact as e:
            raise CantMerge('%s can\'t be given new masters: Skyforge can\'t read %s %s field by field (%s).'
                            % (w.name, rec.tag, '%08X' % rec.formid, e))
        changes.append((rec, new if new != old else None, fn(rec.formid)))
    for rec, data, nf in changes:
        rec.formid = nf
        if data is not None:
            if rec.flags & tes4.COMPRESSED:
                rec.set_packed(data)
            else:
                rec.set_data(data)
        rec.head = rec.head[:12] + struct.pack('<I', nf) + rec.head[16:]
    for g in w.tree.groups():
        if g.gtype in esl._FID_GROUPS:
            g.label = fn(g.label)
    head = [(t, fidmap._fids_at(b, range(0, len(b) - 3, 4), fn) if t == 'ONAM' else b)
            for t, b in old_head if t not in ('MAST', 'DATA')]
    at = next((n for n, (t, _b) in enumerate(head) if t not in ('HEDR', 'CNAM', 'SNAM', 'OFST', 'DELE')), len(head))
    head[at:at] = [x for m in w.masters for x in (('MAST', m.encode('cp1252') + b'\0'), ('DATA', b'\0' * 8))]
    return head


def write(w, order):
    """The merged plugins' records into w.tree, each in the group the game looks in (records and placed things where
    the plugin had them; interior cells in the block their new number belongs in; a world's persistent cell first).
    A record both files have: the one that loads later wins. order: espwrite.ORDER."""
    gd = w.gd
    w.merge_report = []
    for i in getattr(w, 'merging', ()):
        tree = plugintree.Plugin.read(gd.plugins[i].path)
        fn = lambda v, i=i: w.local(gd.to_global(i, v)) if v and v != NONE else v
        wins = w.ai is None or i > w.ai
        got = {'plugin': _name(gd, i), 'records': 0, 'kept': 0, 'replaced': 0}
        for top in tree.tops:
            if top.__class__ is not plugintree.Group:
                continue
            tag = struct.pack('<I', top.label).decode('ascii', 'replace')
            dst = w.tree.top(tag, order)
            _merge_kids(w, i, dst, top.kids, fn, wins, got)
        w.merge_report.append(got)


def _new_rec(w, i, r, fn):
    gd = w.gd
    fields = _fields(gd, i, r, fn)
    flags = r.flags & ~tes4.COMPRESSED
    nf = fn(r.formid)
    head = struct.pack('<4sIII', r.tag.encode(), 0, flags, nf) + r.head[16:24]
    data = fidmap.encode(fields)
    rec = plugintree.Rec(r.tag, flags, nf, head, data)
    if r.flags & tes4.COMPRESSED:
        rec.set_packed(data)
    return rec


def _navi_merge(old, new):
    """Two navmesh info maps as one: every navmesh's entry (the later file's where both have one), the rest of the
    older one's fields kept."""
    of, nf = list(tes4.iter_subrecords(old.data())), list(tes4.iter_subrecords(new.data()))
    mine = {struct.unpack_from('<I', b)[0]: b for t, b in nf if t == 'NVMI'}
    out, seen = [], set()
    for t, b in of:
        if t == 'NVMI':
            k = struct.unpack_from('<I', b)[0]
            seen.add(k)
            out.append((t, mine.get(k, b)))
        else:
            out.append((t, b))
    extra = [('NVMI', b) for k, b in mine.items() if k not in seen]
    at = max([n + 1 for n, (t, _b) in enumerate(out) if t == 'NVMI'] or [1])
    out[at:at] = extra
    if not any(t == 'NVPP' for t, _b in out):
        out += [(t, b) for t, b in nf if t == 'NVPP']
    return fidmap.encode(out)


def _merge_kids(w, i, dst, kids, fn, wins, got):
    n = 0
    while n < len(kids):
        k = kids[n]
        if k.__class__ is plugintree.Group:
            if k.gtype in (tes4.G_INT_BLOCK, tes4.G_INT_SUBBLOCK):
                _merge_kids(w, i, dst, k.kids, fn, wins, got)     # (cells placed by their new number, below)
            else:
                label = fn(k.label) if k.gtype in esl._FID_GROUPS else k.label
                g = next((x for x in dst.kids if x.__class__ is plugintree.Group and x.gtype == k.gtype and x.label == label), None)
                if g is None:
                    g = plugintree.Group(label, k.gtype, k.tail)
                    dst.kids.append(g)
                _merge_kids(w, i, g, k.kids, fn, wins, got)
            n += 1
            continue
        kid_group = kids[n + 1] if n + 1 < len(kids) and kids[n + 1].__class__ is plugintree.Group and \
            kids[n + 1].gtype in _KIDS and kids[n + 1].label == k.formid else None
        rec = _new_rec(w, i, k, fn)
        holder = dst
        if k.tag == 'CELL' and dst.gtype == tes4.G_TOP:      # (an interior: its block and sub-block by its number)
            obj = rec.formid & 0xFFFFFF
            holder = w._sub(w._sub(dst, tes4.G_INT_BLOCK, obj % 10), tes4.G_INT_SUBBLOCK, (obj // 10) % 10)
        hit = w.byform.get(rec.formid)
        if hit:
            have, holder = hit
            if holder is None:
                holder = dst
            if k.tag == 'NAVI':
                have.set_data(_navi_merge(have, rec) if wins else _navi_merge(rec, have))
                got['replaced'] += 1
            elif wins:
                have.flags, have.head, have.raw = rec.flags, rec.head, rec.raw
                got['replaced'] += 1
            else:
                got['kept'] += 1
            rec = have
        else:
            if k.tag == 'CELL' and holder.gtype == tes4.G_WORLD_CHILDREN:
                holder.kids.insert(0, rec)                   # (a world's persistent cell comes first)
            else:
                holder.kids.append(rec)
            w.byform[rec.formid] = (rec, holder)
            got['records'] += 1
        if kid_group is not None:
            g = w._find_kids_after(holder, rec, kid_group.gtype, rec.formid)
            _merge_kids(w, i, g, kid_group.kids, fn, wins, got)
            n += 2
        else:
            n += 1


# ---------- after Save: files named after form IDs ----------

def _made_list():
    return os.path.join(home.HOME, 'cache', 'merge-made.json')


def copy_files(w):
    """FaceGen heads and tints and voice files of the merged plugins copied beside the active plugin under its name
    and their new form IDs (read loose or from archives; the merged plugin's own files untouched). A file already
    there that Skyforge didn't put there is left alone. Returns {copied: n, skipped: [rel], plugins: [...]}."""
    gd = w.gd
    out = {'copied': 0, 'skipped': [], 'plugins': [], 'report': getattr(w, 'merge_report', [])}
    if not getattr(w, 'merging', None):
        return out
    folder = os.path.dirname(w.path)
    try:
        made = set(json.load(open(_made_list(), encoding='utf-8')))
    except (OSError, ValueError):
        made = set()
    for i in w.merging:
        out['plugins'].append(_name(gd, i))

        def new_id(hexid):
            g = (i << 24) | (int(hexid, 16) & 0xFFFFFF)
            nf = w.merge_map.get(g)
            return None if nf is None else '%08X' % (nf & 0xFFFFFF)
        for rel, where in sorted(_named_files(gd, i).items()):
            loose = os.path.isabs(where)
            # (a loose file keeps its own spelling: its folders and name as they are on disk)
            spelt = os.path.normpath(where).split(os.sep)[-len(rel.split('\\')):] if loose else rel.split('\\')
            base = spelt[-1]
            if rel.startswith('sound\\voice\\'):
                m = _VOICE.match(base)
                if not m or not new_id(m.group(2)):
                    continue
                dest_rel = '\\'.join(['Sound', 'Voice', w.name] + spelt[3:-1] + [m.group(1) + new_id(m.group(2)) + m.group(3)])
            else:
                m = _FACE.match(base)
                if not m or not new_id(m.group(1)):
                    continue
                sub = 'Meshes\\Actors\\Character\\FaceGenData\\FaceGeom' if rel.startswith('meshes') else \
                    'Textures\\Actors\\Character\\FaceGenData\\FaceTint'
                dest_rel = '%s\\%s\\%s%s' % (sub, w.name, new_id(m.group(1)), m.group(2))
            dest = os.path.join(folder, *dest_rel.split('\\'))
            key = os.path.normcase(dest)
            if os.path.exists(dest) and key not in made:
                out['skipped'].append(dest_rel)
                continue
            try:
                if loose:
                    with open(where, 'rb') as fh:
                        data = fh.read()
                else:
                    data = gd.read_file(rel)
            except (FileNotFoundError, OSError):
                out['skipped'].append(dest_rel)
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest + '.skyforge-tmp', 'wb') as f:
                f.write(data)
            home.replace(dest + '.skyforge-tmp', dest)
            made.add(key)
            out['copied'] += 1
    os.makedirs(os.path.dirname(_made_list()), exist_ok=True)
    home.write_json(_made_list(), sorted(made))
    if out['skipped']:
        w.warnings.append('%d file%s named after merged forms weren\'t copied (already there, not made by Skyforge, '
                          'or unreadable): %s' % (len(out['skipped']), '' if len(out['skipped']) == 1 else 's',
                                                  ', '.join(out['skipped'][:3])))
    return out
