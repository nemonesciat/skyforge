"""Split plugin: one saved plugin written as a Core master and modules, for a FOMOD installer (a tester's idea, 6 Dec
2026: "Modular Save ... you finish a mod that adds objects to multiple cities like Solitude and Whiterun ... export each
city separately ... so users can pick and choose which modules they want in a FOMOD installer"; the owner: build it).

What goes where: each cell, world, topic or record the user names goes to its module, with everything it holds (a
cell's things, a world's cells, a topic's responses); everything not named goes to Core. A record of the plugin's own
that a module uses but that lives in another module moves to Core (a module can't master another), and so does
anything Core uses from a module, until nothing points across; each move is reported. Records a module needs round
what it holds (the world over its outdoor cells, the cell over its things, the topic over its responses) are copied into
it as well, as the Creation Kit writes them (for a record of the plugin's own: an override of Core's).

Each file keeps the original's masters in their order, Core after them for the modules; every form ID is re-pointed at
its file's own numbering (the original's own forms keep their object IDs: Core's and each module's are all different
records). Core is a master (ESM flag; light too when the original was light), modules are plugins (light when the
original was). The original plugin isn't touched; the files go to a folder of Skyforge's own (never Data), each read
back before it's kept. A localized plugin is refused (its text lives in its strings files), so is a plugin with a
record Skyforge can't re-point field by field."""
import os
import struct

import esl
import fidmap
import plugintree
import tes4

CORE = None                                 # (the assignment of everything not named)


class CantSplit(ValueError):
    """Splitting would need something Skyforge can't do safely: nothing was written."""


def _parents(path):
    """The form IDs a record sits under, innermost first: its cell, then its world; or its topic."""
    return [g.label for g in reversed(path) if g.gtype in esl._FID_GROUPS]


def plan(path, picks):
    """picks: {module name: [form ID as the plugin writes it]}. Returns (tree, header info, {form ID: module or CORE},
    moved: [(form ID, tag, editor ID, from module)])."""
    tree = plugintree.Plugin.read(path)
    _v, flags, masters, _h = esl._header(tree)
    if flags & tes4.LOCALIZED:
        raise CantSplit('%s is localized (its text is in strings files): turn that off first (File › Plugin details '
                        'or the Translate window), then split it.' % os.path.basename(path))
    own = len(masters)
    named = {}
    for mod, fids in picks.items():
        for f in fids:
            if f in named and named[f] != mod:
                raise CantSplit('%08X is in two modules (%s and %s).' % (f, named[f], mod))
            named[f] = mod
    recs = tree.records()
    by = {r.formid: (r, p) for r, _g, p in recs}
    forced = set()                          # (own forms moved to Core)

    def owner(r, p):
        if r.formid in forced:
            return CORE
        for f in [r.formid] + _parents(p):
            if f in forced:
                return CORE
            if f in named:
                return named[f]
        return CORE

    # what each record points at (its own forms only: a master's stay the master's)
    uses = {}
    for r, _g, p in recs:
        got = []

        def note(v, got=got):
            if v and v != 0xFFFFFFFF and v >> 24 == own:
                got.append(v)
            return v
        try:
            esl._fields(r, note)
        except esl.CantCompact as e:
            raise CantSplit('%s %08X has %s, which Skyforge can\'t re-point safely yet: nothing was written.'
                            % (r.tag, r.formid, e))
        uses[r.formid] = set(got) - {r.formid}
    moved = []
    while True:
        where = {r.formid: owner(r, p) for r, _g, p in recs}
        more = set()
        for f, mod in where.items():
            for u in uses.get(f, ()):
                um = where.get(u, CORE)
                if u in by and um is not CORE and um != mod:
                    more.add(u)             # (used from Core or another module: it has to be in Core)
        more -= forced
        if not more:
            break
        for u in sorted(more):
            r, _p = by[u]
            moved.append((u, r.tag, _edid(r), where[u]))
        forced |= more
    return tree, (flags, masters, own), where, moved


def _edid(r):
    for t, b in tes4.iter_subrecords(r.data()):
        if t == 'EDID':
            return b.split(b'\0')[0].decode('latin-1')
    return ''


def _subset(kids, keep):
    """A copy of the groups and records under kids holding only the records keep(record) is true for (groups left
    empty dropped)."""
    out = []
    for k in kids:
        if k.__class__ is plugintree.Group:
            sub = _subset(k.kids, keep)
            if sub:
                out.append(plugintree.Group(k.label, k.gtype, k.tail, sub))
        elif keep(k):
            out.append(plugintree.Rec(k.tag, k.flags, k.formid, k.head, k.raw))
    return out


def _file_for(tree, info, where, target, core_name):
    """The plugin tree of one output file (target: a module name, or CORE)."""
    flags, masters, own = info
    mine = {f for f, m in where.items() if m == target}
    need = set(mine)
    for r, _g, p in tree.records():
        if r.formid in mine:
            need.update(_parents(p))        # (the cell over its things, the world over its cells, the topic)
    uses_core = target is not CORE and core_name is not None
    file_masters = list(masters) + ([core_name] if uses_core else [])
    me = len(file_masters)
    core_at = len(masters)

    def fn(v):
        if not v or v == 0xFFFFFFFF or v >> 24 != own:
            return v                        # (a master's form: the same master, the same number)
        dest = where.get(v, CORE)
        if dest == target:
            return (me << 24) | (v & 0xFFFFFF)
        if dest is CORE and uses_core:
            return (core_at << 24) | (v & 0xFFFFFF)
        raise CantSplit('%s would point at %08X, which is in %s: nothing was written.'
                        % (target or 'Core', v, dest or 'Core'))
    tops = _subset(tree.tops, lambda r: r.formid in need)
    out = plugintree.Plugin(plugintree.Rec(tree.header.tag, tree.header.flags, 0, tree.header.head, tree.header.raw), tops)
    for g in out.groups():
        if g.gtype in esl._FID_GROUPS:
            g.label = fn(g.label)
    for r, _g, _p in out.records():
        try:
            old, new = esl._fields(r, fn)
        except esl.CantCompact as e:
            raise CantSplit('%s %08X: %s.' % (r.tag, r.formid, e))
        nf = fn(r.formid)
        r.formid = nf
        if new != old:
            if r.flags & tes4.COMPRESSED:
                r.set_packed(new)
            else:
                r.set_data(new)
        r.head = r.head[:12] + struct.pack('<I', nf) + r.head[16:]
    # (the header: these masters, the count of what's in it, the master flag for Core; ONAM, which lists the masters'
    # references an ESM overrides, is left out: the Creation Kit writes it again)
    head = [(t, b) for t, b in tes4.iter_subrecords(tree.header.raw) if t not in ('MAST', 'DATA', 'ONAM')]
    head = [(t, b[:4] + struct.pack('<i', out.count()) + b[8:] if t == 'HEDR' and len(b) >= 12 else b) for t, b in head]
    at = next((n for n, (t, _b) in enumerate(head) if t not in ('HEDR', 'CNAM', 'SNAM', 'OFST', 'DELE')), len(head))
    head[at:at] = [x for m in file_masters for x in (('MAST', tes4.name_bytes(m) + b'\0'), ('DATA', b'\0' * 8))]
    hf = (flags & ~tes4.MASTER) | (tes4.MASTER if target is CORE else 0)
    out.header = plugintree.Rec.new('TES4', hf, 0, fidmap.encode(head), struct.unpack_from('<H', tree.header.head, 20)[0])
    return out


def split(path, picks, out_dir, names=None):
    """Write Core and the modules of the plugin at path into out_dir. picks: {module: [form IDs as the plugin writes
    them]}; names: {module: file name} (default '<stem> - <module>.esp', Core '<stem> - Core.esm'). Returns
    {files: [{name, records, module}], moved: [...], core}."""
    stem = os.path.splitext(os.path.basename(path))[0]
    picks = {m: list(fs) for m, fs in picks.items() if fs}
    if not picks:
        raise CantSplit('Put something in a module first: everything left over goes to Core.')
    names = dict(names or {})
    tree, info, where, moved = plan(path, picks)
    core_name = names.get(None) or '%s - Core.esm' % stem
    has_core = any(m is CORE for m in where.values())
    files = []
    for target in ([CORE] if has_core else []) + list(picks):
        name = core_name if target is CORE else names.get(target) or '%s - %s.esp' % (stem, target)
        tes4.name_bytes(name)               # (refuses what the game can't spell)
        t = _file_for(tree, info, where, target, core_name if has_core else None)
        files.append((name, t, target))
    os.makedirs(out_dir, exist_ok=True)
    out = []
    import espwrite
    import home
    import types
    for name, t, target in files:
        dest = os.path.join(out_dir, name)
        tmp = dest + '.skyforge-tmp'
        with open(tmp, 'wb') as fh:
            for chunk in t.chunks():
                fh.write(chunk)
        try:
            espwrite.Writer._check_written(types.SimpleNamespace(tree=t, name=name), tmp)
        except espwrite.CantSave as e:
            os.remove(tmp)
            raise CantSplit('%s didn\'t read back as written (%s): nothing more was written.' % (name, e))
        home.replace(tmp, dest)
        n = sum(1 for _ in t.records())
        out.append({'name': name, 'records': n, 'module': target or 'Core', 'path': dest})
    return {'files': out, 'core': core_name if has_core else None,
            'moved': [{'formid': '%08X' % f, 'tag': tag, 'edid': ed, 'from': m} for f, tag, ed, m in moved]}


def _uses(recs, own):
    """{form ID: the plugin's own forms it points at}."""
    uses = {}
    for r, _g, _p in recs:
        got = []

        def note(v, got=got):
            if v and v != 0xFFFFFFFF and v >> 24 == own:
                got.append(v)
            return v
        try:
            esl._fields(r, note)
        except esl.CantCompact as e:
            raise CantSplit('%s %08X has %s, which Skyforge can\'t re-point safely yet: nothing was written.'
                            % (r.tag, r.formid, e))
        uses[r.formid] = set(got) - {r.formid}
    return uses


def part(path, fids, out_dir, name, preview=False):
    """A part of the plugin at path saved as a plugin of its own (a FOMOD option that stands alone): the forms in
    fids with everything they hold (a cell's things, a world's cells, a topic's responses), the cells and worlds they
    sit in, and every record of the plugin's own any of those point at, again and again until nothing more is needed.
    Its masters are the original's; no Core. Returns {name, records, picked, needed: [{formid, tag, edid}], path}."""
    tree = plugintree.Plugin.read(path)
    _v, flags, masters, _h = esl._header(tree)
    if flags & tes4.LOCALIZED:
        raise CantSplit('%s is localized (its text is in strings files): turn that off first (File › Plugin details '
                        'or the Translate window), then save a part of it.' % os.path.basename(path))
    own = len(masters)
    recs = tree.records()
    by = {r.formid: (r, p) for r, _g, p in recs}
    picked = set(fids)
    missing = [f for f in picked if f not in by]
    if missing:
        raise CantSplit('%08X isn\'t in %s.' % (missing[0], os.path.basename(path)))
    holds = {r.formid for r, _g, p in recs if r.formid in picked or any(f in picked for f in _parents(p))}
    uses = _uses(recs, own)
    keep = set(holds)
    while True:
        more = set()
        for f in keep:
            more.update(u for u in uses.get(f, ()) if u in by)
            _r, p = by[f]
            more.update(x for x in _parents(p) if x in by)      # (the cell over a thing, the world over a cell)
        more -= keep
        if not more:
            break
        keep |= more
    needed = sorted(keep - holds)
    where = {f: 'part' for f in keep}
    stem = os.path.splitext(name)[0]
    tes4.name_bytes(name)
    out = {'name': name, 'records': len(keep), 'picked': len(holds),
           'needed': [{'formid': '%08X' % f, 'tag': by[f][0].tag, 'edid': _edid(by[f][0])} for f in needed]}
    if preview:
        return out
    t = _file_for(tree, (flags, masters, own), where, 'part', None)
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, stem + os.path.splitext(name)[1])
    tmp = dest + '.skyforge-tmp'
    with open(tmp, 'wb') as fh:
        for chunk in t.chunks():
            fh.write(chunk)
    import espwrite
    import home
    import types
    try:
        espwrite.Writer._check_written(types.SimpleNamespace(tree=t, name=name), tmp)
    except espwrite.CantSave as e:
        os.remove(tmp)
        raise CantSplit('%s didn\'t read back as written (%s): nothing was written.' % (name, e))
    home.replace(tmp, dest)
    out['records'] = sum(1 for _ in t.records())
    out['path'] = dest
    return out
