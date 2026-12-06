"""Cleaning a plugin, as xEdit's Quick Auto Clean does, with a preview first: what health.py finds over the load order
(records identical to their master, references deleted outright, deleted navmeshes), fixed in a new copy of the
plugin.

- Identical to master (ITMs): taken out, judged field by field as health._same judges them. A cell, world or topic
  copied unchanged is kept while it carries references or responses; one whose children all went is taken out too
  (xEdit's second pass), and groups left empty go.
- Deleted references (UDRs): undeleted, initially disabled and sunk to z -30000 with no enable parent, as Save does
  when a master's reference is removed (espwrite.Writer._set_place). A deleted record stripped of its base or
  position gets them back from the master's version.
- Deleted navmeshes: only by choice. The safe treatment is to drop the deletion so the master's navmesh comes back as
  it was (nothing to re-point; the game crashes on a navmesh that's gone, not on one that's back). The plugin's own
  navmesh for that spot, if it made one, then overlaps it: check the cell in the Creation Kit.

The game's own files (Skyrim, its DLC, Creation Club) are never cleaned. The old file goes to backups/ and the new one
is read back (espwrite.Writer._check_written) before it takes the old one's place."""
import home
import os
import shutil
import struct
import time
import types

import espwrite
import fidmap
import gamedata
import health
import plugintree
import tes4

DELETED = health.DELETED
INITIALLY_DISABLED = espwrite.INITIALLY_DISABLED
SUNK_Z = espwrite.SUNK_Z
PARENTS = {'CELL': (tes4.G_CELL_CHILDREN,), 'WRLD': (tes4.G_WORLD_CHILDREN,), 'DIAL': (tes4.G_TOPIC_CHILDREN,)}


class CantClean(ValueError):
    pass


def refuse_official(gd, name):
    official = {n.lower() for n in gamedata.official_plugins(gd.data_dir)} | {n.lower() for n in gamedata.OFFICIAL}
    if name.lower() in official:
        raise CantClean('%s is one of the game\'s own files: it\'s never cleaned (it is as Bethesda ships it, and '
                        'other mods count on it being so).' % name)


def scan(gd, i):
    """What plugin i (loaded) carries that cleaning would fix, by its own form IDs: {'itm': {fid: tag},
    'itm_if_empty': {fid: tag} (a cell, world or topic identical to its master but for its children), 'udr': {fid:
    tag}, 'navm': {fid: tag}}."""
    p = gd.plugins[i]
    h = p.header
    masters = h.get('masters', [])
    own_index = len(masters)
    by_name = {n: k for k, n in enumerate(gd.names)}
    index = {}

    def index_of(j):
        if j not in index:
            index[j] = {rec.formid: rec for rec, _path in gd.plugins[j].walk()}
        return index[j]
    out = {'itm': {}, 'itm_if_empty': {}, 'udr': {}, 'navm': {}}
    for rec, _path in p.walk():
        if rec.flags & DELETED:
            if rec.tag in health.REF_TYPES:
                out['udr'][rec.formid] = rec.tag
            elif rec.tag == 'NAVM':
                out['navm'][rec.formid] = rec.tag
            continue
        mi = rec.formid >> 24
        if mi >= own_index or rec.tag in ('NAVM', 'LAND'):
            continue
        j = by_name.get(masters[mi].lower())
        if j is None:
            continue
        own_j = len(gd.plugins[j].header.get('masters', []))
        mrec = index_of(j).get((own_j << 24) | (rec.formid & 0xFFFFFF))
        if mrec is not None and mrec.tag == rec.tag and health._same(gd, i, rec, j, mrec):
            out['itm_if_empty' if rec.tag in PARENTS else 'itm'][rec.formid] = rec.tag
    return out


def _local_of(gd, i):
    """A load-order form ID -> how plugin i numbers it (raises fidmap.Unknown for a file it doesn't master)."""
    masters = [m.lower() for m in gd.plugins[i].header.get('masters', [])]

    def fn(g):
        if not g:
            return 0
        f = g >> 24
        if f == i:
            return (len(masters) << 24) | (g & 0xFFFFFF)
        try:
            return (masters.index(gd.names[f]) << 24) | (g & 0xFFFFFF)
        except ValueError:
            raise fidmap.Unknown('a form from %s, which %s doesn\'t master' % (gd.names[f], gd.names[i]))
    return fn


def _master_fields(gd, i, local):
    """The fields of the master's own version of a form plugin i overrides, numbered as plugin i numbers forms."""
    g = gd.to_global(i, local)
    j = g >> 24
    hit = next((rec for k, rec in gd.versions.get(g, ()) if k == j), None)
    if hit is None and g in gd.forms and gd.forms[g][0] == j:
        hit = gd.forms[g][1]
    if hit is None:
        raise fidmap.Unknown('the master\'s own version')
    to_i = _local_of(gd, i)
    loc_i, loc_j = gd.plugins[i].localized, gd.plugins[j].localized
    text = (lambda b, tag='FULL': b) if loc_i == loc_j else \
        (lambda b, tag='FULL': gd.text(j, hit.tag, tag, b).encode('utf-8') + b'\0')
    return [(t, fidmap.field(hit.tag, t, b, lambda v: to_i(gd.to_global(j, v)) if v and v != 0xFFFFFFFF else v, text))
            for t, b in tes4.iter_subrecords(gd.plugins[j].data(hit))]


def _undelete(gd, i, rec):
    """A deleted reference made initially disabled, sunk and without an enable parent (in place)."""
    fields = list(tes4.iter_subrecords(rec.data()))
    have = {t for t, _b in fields}
    if 'NAME' not in have or 'DATA' not in have:
        fields = _master_fields(gd, i, rec.formid)
    fields = [(t, b) for t, b in fields if t != 'XESP']
    out = []
    for t, b in fields:
        if t == 'DATA' and len(b) >= 24:
            pos = list(struct.unpack_from('<6f', b))
            pos[2] = SUNK_Z
            b = struct.pack('<6f', *pos) + b[24:]
        out.append((t, b))
    rec.set_data(fidmap.encode(out), (rec.flags & ~DELETED) | INITIALLY_DISABLED)


def _apply(gd, i, tree, found, what):
    """Change the tree as cleaning does; {'itm': [fid], 'udr': [fid], 'navm': [fid], 'skipped': [(fid, why)]}."""
    done = {'itm': [], 'udr': [], 'navm': [], 'skipped': []}
    itm, navm = found['itm'], found['navm']

    def sweep(kids):
        keep = []
        for k in kids:
            if k.__class__ is plugintree.Group:
                k.kids = sweep(k.kids)
                if k.kids:
                    keep.append(k)
                continue
            if 'itm' in what and itm.get(k.formid) == k.tag and not k.flags & DELETED:
                done['itm'].append(k.formid)
                continue
            if 'navm' in what and navm.get(k.formid) == k.tag and k.flags & DELETED:
                done['navm'].append(k.formid)
                continue
            if 'udr' in what and found['udr'].get(k.formid) == k.tag and k.flags & DELETED:
                try:
                    _undelete(gd, i, k)
                    done['udr'].append(k.formid)
                except (fidmap.Unknown, KeyError, ValueError, struct.error) as e:
                    done['skipped'].append((k.formid, 'left deleted: its base and place couldn\'t be read back (%s)' % e))
            keep.append(k)
        return keep

    tree.tops = sweep(tree.tops)
    if 'itm' in what and found['itm_if_empty']:
        # (xEdit's second pass: a cell, world or topic identical to its master with no children left is an ITM too)
        def second(kids):
            labels = {(k.gtype, k.label) for k in kids if k.__class__ is plugintree.Group}
            keep = []
            for k in kids:
                if k.__class__ is plugintree.Group:
                    k.kids = second(k.kids)
                    if k.kids:
                        keep.append(k)
                    continue
                tag = found['itm_if_empty'].get(k.formid)
                if tag == k.tag and not any((gt, k.formid) in labels for gt in PARENTS[tag]):
                    done['itm'].append(k.formid)
                    continue
                keep.append(k)
            return keep
        tree.tops = second(tree.tops)
    return done


def _row(gd, i, local, tag, note=''):
    """{key, tag, label} for one record of the preview: its editor ID, or what a reference places and where."""
    g = gd.to_global(i, local)
    p = gd.plugins[i]
    masters = p.header.get('masters', [])
    key = '%s:%06X' % (masters[local >> 24] if (local >> 24) < len(masters) else os.path.basename(p.path),
                       local & 0xFFFFFF)
    label = ''
    try:
        if tag in health.REF_TYPES or tag == 'NAVM':
            vs = gd.versions.get(g) or ([gd.forms[g]] if g in gd.forms else [])
            src = next(((k, r) for k, r in vs if k == g >> 24), vs[0] if vs else None)
            if src:
                f = gd.plugins[src[0]].fields(src[1])
                if 'NAME' in f:
                    base = gd.to_global(src[0], struct.unpack('<I', f['NAME'][:4])[0])
                    label = gd.edid(base) if base in gd.forms else ''
            cell = gd.ref_cell.get(g)
            if cell is not None and cell in gd.forms:
                where = gd.edid(cell) or gd.name(cell)
                if not where:
                    xc = gd.fields(cell).get('XCLC')
                    where = '%d, %d' % struct.unpack_from('<ii', xc) if xc else ''
                if where:
                    label = (label + ' in ' if label else 'in ') + where
        elif g in gd.forms:
            label = gd.edid(g) or gd.name(g)
    except (KeyError, ValueError, IndexError, struct.error):
        pass
    return {'key': key, 'tag': tag, 'label': label, 'note': note}


def _report(gd, i, path, found, done, before, after, what):
    other = lambda f: found['itm'].get(f) or found['itm_if_empty'].get(f, '')
    return {'plugin': os.path.basename(path), 'path': path, 'records': before, 'after': after,
            'itm': [_row(gd, i, f, other(f), 'nothing left in it' if f in found['itm_if_empty'] else '')
                    for f in done['itm']],
            'udr': [_row(gd, i, f, found['udr'][f]) for f in done['udr']],
            'navm': [_row(gd, i, f, 'NAVM') for f in (done['navm'] if 'navm' in what else found['navm'])],
            'navm_fixed': 'navm' in what,
            'skipped': [dict(_row(gd, i, f, found['udr'][f]), note=why) for f, why in done['skipped']]}


def preview(gd, i, path, what=('itm', 'udr', 'navm')):
    """What cleaning plugin i would change, worked out on a copy in memory: counts and every record."""
    found = scan(gd, i)
    tree = plugintree.Plugin.read(path)
    before = sum(1 for _r in tree.records())
    done = _apply(gd, i, tree, found, set(what))
    return _report(gd, i, path, found, done, before, sum(1 for _r in tree.records()), set(what))


def fix(gd, i, path, backups, what=('itm', 'udr'), release=None):
    """Clean plugin i's file: the old one copied into backups/ first, the new one read back before it replaces it.
    release() is called just before writing (to let go of the open file: Windows won't replace it). Returns the
    preview's report plus {'backup'}."""
    name = os.path.basename(path)
    refuse_official(gd, name)
    what = set(what)
    found = scan(gd, i)
    tree = plugintree.Plugin.read(path)
    before = sum(1 for _r in tree.records())
    done = _apply(gd, i, tree, found, what)
    if not (done['itm'] or done['udr'] or (done['navm'] and 'navm' in what)):
        raise CantClean('%s has nothing to clean.' % name)
    got = _report(gd, i, path, found, done, before, sum(1 for _r in tree.records()), what)
    # (the header's count of records and groups, as the CK keeps it)
    head = list(tes4.iter_subrecords(tree.header.raw))
    head = [(t, b[:4] + struct.pack('<i', tree.count()) + b[8:] if t == 'HEDR' and len(b) >= 12 else b) for t, b in head]
    tree.header.raw = fidmap.encode(head)
    os.makedirs(backups, exist_ok=True)
    stem, ext = os.path.splitext(name)
    backup = os.path.join(backups, '%s %s before cleaning%s' % (stem, time.strftime('%Y-%m-%d %H%M%S'), ext))
    shutil.copy2(path, backup)
    if release:
        release()
    tmp = path + '.skyforge-tmp'
    with open(tmp, 'wb') as fh:
        for chunk in tree.chunks():
            fh.write(chunk)
    try:
        espwrite.Writer._check_written(types.SimpleNamespace(tree=tree, name=name), tmp)
    except espwrite.CantSave as e:
        raise CantClean(str(e))
    home.replace(tmp, path)
    got['backup'] = backup
    return got


def take_out(gd, i, path, backups, fids, release=None):
    """The Creation Kit's File Details › Ignore, by hand (CK parity, 3 Dec 2026): these records (load-order form IDs)
    taken out of plugin i's file. The same file step as cleaning: the old file into backups/ first, the new one read
    back before it replaces it. A cell, world or topic goes with everything it holds (its children group). Returns
    {'removed': [fid], 'backup'}."""
    name = os.path.basename(path)
    refuse_official(gd, name)
    local = _local_of(gd, i)
    want = {local(f): f for f in fids}
    tree = plugintree.Plugin.read(path)
    removed = []

    # (a cell, world or topic goes with what it holds: its children group right after it, labelled with its form ID.
    # Testers, 6 Dec 2026: "change records in the created esp, is there any way to delete the changes?": topics and
    # cells had no Take out at all)
    def sweep(kids):
        keep = []
        going = going_tag = None            # (the form ID whose children group comes next and goes too)
        for k in kids:
            if k.__class__ is plugintree.Group:
                if going is not None and k.label == going and k.gtype in PARENTS.get(going_tag, ()):
                    going = None
                    continue
                k.kids = sweep(k.kids)
                if k.kids:
                    keep.append(k)
                continue
            going = None
            if k.formid in want:
                removed.append(want[k.formid])
                if k.tag in PARENTS:
                    going, going_tag = k.formid, k.tag
                continue
            keep.append(k)
        return keep

    tree.tops = sweep(tree.tops)
    if not removed:
        raise CantClean('Those records aren’t in %s as saved.' % name)
    head = list(tes4.iter_subrecords(tree.header.raw))
    head = [(t, b[:4] + struct.pack('<i', tree.count()) + b[8:] if t == 'HEDR' and len(b) >= 12 else b) for t, b in head]
    tree.header.raw = fidmap.encode(head)
    os.makedirs(backups, exist_ok=True)
    stem, ext = os.path.splitext(name)
    backup = os.path.join(backups, '%s %s before taking out%s' % (stem, time.strftime('%Y-%m-%d %H%M%S'), ext))
    shutil.copy2(path, backup)
    if release:
        release()
    tmp = path + '.skyforge-tmp'
    with open(tmp, 'wb') as fh:
        for chunk in tree.chunks():
            fh.write(chunk)
    try:
        espwrite.Writer._check_written(types.SimpleNamespace(tree=tree, name=name), tmp)
    except espwrite.CantSave as e:
        raise CantClean(str(e))
    home.replace(tmp, path)
    return {'removed': removed, 'backup': backup}
