"""The Story Manager as a tree, the way the Creation Kit's Story Manager window shows it: event nodes (SMEN) under the
root branch node, then their branch nodes (SMBN) and quest nodes (SMQN), each parent's children in order.

A node knows only its parent (PNAM) and the sibling before it (SNAM, 0 = first), so a parent's children are put in
order by following those links (measured over the game's 696 nodes: one root, 'Root' Skyrim.esm:00005B, with the 24
event nodes under it; 2 nodes name a sibling under another parent, so a child whose sibling isn't among its parent's
children starts a run of its own)."""
import struct

TYPES = ('SMBN', 'SMQN', 'SMEN')


def node(key, rtype, edid, fields, key_of, name_of):
    """One node from its fields ([(tag, bytes)], form IDs global) as the tree needs it."""
    by = {}
    for t, b in fields:
        by.setdefault(t, []).append(b)
    u32 = lambda t: struct.unpack('<I', by[t][0][:4])[0] if t in by and len(by[t][0]) >= 4 else 0
    out = {'key': key, 'type': rtype, 'edid': edid, 'parent': key_of(u32('PNAM')) if u32('PNAM') else '',
           'prev': key_of(u32('SNAM')) if u32('SNAM') else '', 'flags': u32('DNAM'),
           'conds': len(by.get('CTDA', []))}
    if rtype == 'SMEN':
        out['event'] = by.get('ENAM', [b''])[0][:4].decode('latin-1')
    if rtype == 'SMQN':
        out['quests'] = [[key_of(v), name_of(v)] for v in
                         (struct.unpack('<I', b)[0] for b in by.get('NNAM', []) if len(b) == 4) if v]
    return out


def order(children):
    """Siblings in their order: from each first one (no sibling before it among these) along the 'after' links; any
    left over (a loop) after, as they came."""
    keys = {c['key'] for c in children}
    after = {}
    for c in children:
        if c['prev'] in keys:
            after.setdefault(c['prev'], []).append(c)
    out, seen = [], set()

    def run(c):
        while c is not None and c['key'] not in seen:
            seen.add(c['key'])
            out.append(c)
            nxt = after.get(c['key'], [])
            for extra in nxt[1:]:           # (two naming the same sibling: the later ones follow on)
                run(extra)
            c = nxt[0] if nxt else None
    for c in children:
        if c['prev'] not in keys:
            run(c)
    for c in children:
        if c['key'] not in seen:
            run(c)
    return out


def tree(nodes):
    """{'top': [nodes with 'children', in order]}: the root's children (the event nodes) at the top; a node whose
    parent isn't loaded, or a second root, at the top too."""
    by = {n['key']: dict(n, children=[]) for n in nodes}
    kids = {}
    top = []
    for n in by.values():
        if n['parent'] in by:
            kids.setdefault(n['parent'], []).append(n)
        else:
            top.append(n)
    for k, cs in kids.items():
        by[k]['children'] = order(cs)
    roots = [n for n in top if n['type'] == 'SMBN' and not n['parent']]
    out = []
    for n in order(top):
        if n in roots and n['children']:
            out += n['children']            # (the root itself isn't shown, as in the CK: its events are the top)
        else:
            out.append(n)
    return {'top': out, 'root': roots[0]['key'] if roots else ''}
