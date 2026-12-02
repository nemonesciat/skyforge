"""Container contents, inventories and leveled lists keep each entry's COED (owner, global, rank, health %) when the list
is edited (schema list kind, COED_LISTS): every such record of the game lays back unchanged, and with its first entry
taken out the others keep theirs. Reads the game's files. Imported by tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_list_entries_keep_their_coed():
    import edits
    import schema
    import server
    from run import game
    g = game()
    server.GD, server.ED = g, edits.Edits()
    fid_of = lambda k: server._rfid(k) if k else 0
    text = lambda t: t.encode('utf-8') + b'\0'
    checked = removed = 0
    for fid, (i, rec) in list(g.forms.items()):
        if rec.tag not in ('CONT', 'NPC_', 'LVLI', 'LVLN') or not schema.editable(rec.tag):
            continue
        fields = server._global_fields(fid)
        tags = [t for t, _b in fields]
        if 'COED' not in tags:
            continue
        tag = 'LVLO' if rec.tag in ('LVLI', 'LVLN') else 'CNTO'
        plain = {p['path']: p for p in server.record_plain(fid)}
        if tag not in plain:
            continue
        rows = [dict(r, **{c: r[c][0] for c, _l, k in plain[tag]['columns'] if k == 'fid'}) for r in plain[tag]['value']]
        # unchanged: the same bytes
        back = schema.apply(rec.tag, fields, {tag: rows}, fid_of, text)
        assert back == fields, '%s %s changed when laid back' % (rec.tag, g.edid(fid))
        checked += 1
        # the first entry taken out: every other entry keeps its own COED, and only that one's goes
        pairs = [(fields[n][1], fields[n + 1][1] if n + 1 < len(fields) and fields[n + 1][0] == 'COED' else None)
                 for n, (t, _b) in enumerate(fields) if t == tag]
        if len(pairs) > 1:
            out = schema.apply(rec.tag, fields, {tag: rows[1:]}, fid_of, text)
            got = [(out[n][1], out[n + 1][1] if n + 1 < len(out) and out[n + 1][0] == 'COED' else None)
                   for n, (t, _b) in enumerate(out) if t == tag]
            assert got == pairs[1:], '%s %s lost entries\' owner data' % (rec.tag, g.edid(fid))
            removed += 1
    assert checked >= 1, checked                # (the game itself has few: 2 in Skyrim.esm and Update.esm; mods many)
    # a container made to have owner data on every entry (as mods' do): taken out, moved, added, edited
    import struct
    cont = next(f for f, (i, r) in g.forms.items() if r.tag == 'CONT' and
                sum(1 for t, _b in server._global_fields(f) if t == 'CNTO') >= 3)
    base = server._global_fields(cont)
    fields, k = [], 0
    for t, b in base:
        if t == 'COED':
            continue
        fields.append((t, b))
        if t == 'CNTO':
            fields.append(('COED', struct.pack('<IiI', 0x13, k, 0) + struct.pack('<f', 0.5 + k)))   # (owner, rank, -, health)
            k += 1
    rows0 = [{'item': server.GD.key(struct.unpack_from('<I', b, 0)[0]), 'count': struct.unpack_from('<i', b, 4)[0], '_n': n}
             for n, b in enumerate(b for t, b in fields if t == 'CNTO')]
    coed = [b for t, b in fields if t == 'COED']
    assert schema.apply('CONT', fields, {'CNTO': rows0}, fid_of, text) == fields
    moved = [rows0[2], rows0[0]] + rows0[3:] + [dict(rows0[1], count=7)]
    out = schema.apply('CONT', fields, {'CNTO': moved + [{'item': rows0[0]['item'], 'count': 1}]}, fid_of, text)
    got = [out[n + 1][1] if n + 1 < len(out) and out[n + 1][0] == 'COED' else None for n, (t, _b) in enumerate(out) if t == 'CNTO']
    assert got == [coed[2], coed[0]] + coed[3:] + [coed[1], None], 'owner data went with the wrong entries'
