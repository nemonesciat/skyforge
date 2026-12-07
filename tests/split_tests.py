"""Split plugin (splitplugin.py): a saved plugin written as Core + modules for a FOMOD installer. Imported by
tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_split_plugin():
    """A plugin with a thing placed outside in Whiterun (a new record of its own), a new room holding the same new
    record and a bucket, and an override of a sword, split into a Whiterun module and a Room module with the new record
    named into Room: it moves to Core (Whiterun uses it too) and is reported; the sword (named nowhere) is in Core.
    Core is a master; both modules master Core; loaded together the things stand where they stood, on the same bases,
    and the original plugin is untouched."""
    import hashlib
    import espwrite
    import gamedata
    import splitplugin
    import tes4
    from group2_tests import _server, _key
    server, g, out = _server()
    bucket, sword = _key(g, 'MISC', 'Bucket01'), _key(g, 'WEAP', 'IronSword')
    server.record_edit({'key': sword, 'set': {'FULL': 'Split Sword'}})
    newrec = server.record_new({'from': bucket})['key']
    room = server.new_place({'name': 'Split Room', 'like': _key(g, 'CELL', 'WhiterunBreezehome')})
    room_key = room.get('key') or next(k for k in server.ED.places)
    server.place({'cell': room_key, 'items': [{'base': newrec, 'p': [10, 20, 30, 0, 0, 0], 's': 1.0},
                                              {'base': bucket, 'p': [50, 0, 0, 0, 0, 1.0], 's': 1.0}]})
    outside = g.key(next(c for c, w in g.ext_cells.items() if g.edid(w) == 'WhiterunWorld' and g.cell_grid(c) == (5, -2)))
    server.place({'cell': outside, 'items': [{'base': newrec, 'p': [5 * 4096 + 100, -2 * 4096 + 100, 0, 0, 0, 0.5], 's': 1.0}]})
    w = espwrite.Writer(g, server.ED, 'SplitMe.esp', out)
    w.write()
    path = os.path.join(out, 'SplitMe.esp')
    before = hashlib.sha1(open(path, 'rb').read()).hexdigest()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [path])
    ai = len(g2.plugins) - 1
    local = lambda gf: (g2.forms[gf][1].formid)
    own = [(f, rec) for f, (i, rec) in g2.forms.items() if i == ai]
    cell_room = next(f for f, rec in own if rec.tag == 'CELL' and g2.edid(f).lower().startswith('split'))
    cell_out = g2.from_key(outside)
    made = next(f for f, rec in own if rec.tag == 'MISC')
    picks = {'Whiterun': [g2.forms[cell_out][1].formid], 'Room': [local(cell_room), local(made)]}
    want = {}
    for c in (cell_room, cell_out):
        for r in g2.refs(c):
            if g2.forms.get(r['ref'], (None,))[0] == ai:
                want[r['ref'] & 0xFFFFFF] = (g2.edid(r['base']), tuple(round(v, 3) for v in r['pos']))
    for p in g2.plugins:
        p.close()
    assert len(want) == 3, want
    dest = os.path.join(out, 'split')
    got = splitplugin.split(path, picks, dest)
    names = [f['name'] for f in got['files']]
    assert names == ['SplitMe - Core.esm', 'SplitMe - Whiterun.esp', 'SplitMe - Room.esp'], names
    assert [m['tag'] for m in got['moved']] == ['MISC'] and got['moved'][0]['from'] == 'Room', got['moved']
    assert hashlib.sha1(open(path, 'rb').read()).hexdigest() == before, 'the original untouched'
    import struct
    head = lambda n: open(os.path.join(dest, n), 'rb').read(4096)
    assert struct.unpack_from('<I', head(names[0]), 8)[0] & tes4.MASTER, 'Core is a master'
    for n in names[1:]:
        assert not struct.unpack_from('<I', head(n), 8)[0] & tes4.MASTER, n
        p = tes4.PluginFile(os.path.join(dest, n))
        try:
            assert p.header['masters'][-1] == 'SplitMe - Core.esm', (n, p.header['masters'])
        finally:
            p.close()
    g3 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [os.path.join(dest, n) for n in names])
    try:
        seen = {}
        cells = [g3.from_key(outside)] + [f for f, (i, rec) in g3.forms.items()
                                          if rec.tag == 'CELL' and (g3.edid(f) or '').lower().startswith('split')]
        if True:
            for cf in cells:
                for r in g3.refs(cf):
                    if r['ref'] & 0xFFFFFF in want and r['base'] in g3.forms:
                        seen[r['ref'] & 0xFFFFFF] = (g3.edid(r['base']), tuple(round(v, 3) for v in r['pos']))
        assert seen == want, (seen, want)
        sw = g3.from_key(sword)
        assert g3.name(sw) == 'Split Sword' and g3.names[g3.forms[sw][0]] == 'splitme - core.esm'
    finally:
        for p in g3.plugins:
            p.close()


def test_save_a_part_as_its_own_plugin():
    """A tester's idea (6 Dec 2026): a part of the plugin saved as a plugin of its own, for a FOMOD option that stands
    alone. The new room alone: the part holds the room and its two things, and the new record they use (needed, said
    so), but not the thing outside in Whiterun nor the sword's change; its masters are the original's only (no Core);
    loaded without the original, the things stand on their bases; preview writes nothing; the original is untouched."""
    import hashlib
    import espwrite
    import gamedata
    import splitplugin
    import tes4
    from group2_tests import _server, _key
    server, g, out = _server()
    bucket, sword = _key(g, 'MISC', 'Bucket01'), _key(g, 'WEAP', 'IronSword')
    server.record_edit({'key': sword, 'set': {'FULL': 'Part Sword'}})
    newrec = server.record_new({'from': bucket})['key']
    room = server.new_place({'name': 'Part Room', 'like': _key(g, 'CELL', 'WhiterunBreezehome')})
    room_key = room.get('key') or next(k for k in server.ED.places)
    server.place({'cell': room_key, 'items': [{'base': newrec, 'p': [10, 20, 30, 0, 0, 0], 's': 1.0},
                                              {'base': bucket, 'p': [50, 0, 0, 0, 0, 1.0], 's': 1.0}]})
    outside = g.key(next(c for c, w in g.ext_cells.items() if g.edid(w) == 'WhiterunWorld' and g.cell_grid(c) == (5, -2)))
    server.place({'cell': outside, 'items': [{'base': newrec, 'p': [5 * 4096 + 100, -2 * 4096 + 100, 0, 0, 0, 0.5], 's': 1.0}]})
    espwrite.Writer(g, server.ED, 'PartMe.esp', out).write()
    path = os.path.join(out, 'PartMe.esp')
    before = hashlib.sha1(open(path, 'rb').read()).hexdigest()
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [path])
    ai = len(g2.plugins) - 1
    own = [(f, rec) for f, (i, rec) in g2.forms.items() if i == ai]
    cell_room = next(f for f, rec in own if rec.tag == 'CELL' and g2.edid(f).lower().startswith('part'))
    local_room = g2.forms[cell_room][1].formid
    room_refs = {r['ref'] & 0xFFFFFF: g2.edid(r['base']) for r in g2.refs(cell_room) if g2.forms.get(r['ref'], (None,))[0] == ai}
    for p in g2.plugins:
        p.close()
    assert len(room_refs) == 2, room_refs
    dest = os.path.join(out, 'parts')
    pre = splitplugin.part(path, [local_room], dest, 'PartMe - Room.esp', preview=True)
    assert not os.path.exists(dest), 'preview writes nothing'
    assert [n['tag'] for n in pre['needed']] == ['MISC'], pre['needed']        # (the new record the room uses)
    got = splitplugin.part(path, [local_room], dest, 'PartMe - Room.esp')
    assert got['records'] == pre['records'] and hashlib.sha1(open(path, 'rb').read()).hexdigest() == before
    p = tes4.PluginFile(got['path'])
    try:
        o = tes4.PluginFile(path)
        try:
            assert p.header['masters'] == o.header['masters'], (p.header['masters'], o.header['masters'])
        finally:
            o.close()
        assert not any('partme' in m.lower() for m in p.header['masters']), 'stands alone: no Core'
        tags = sorted(r.tag for r, _g in p.walk())
        assert 'WEAP' not in tags and tags.count('MISC') == 1, tags          # (no sword; the needed record)
    finally:
        p.close()
    g3 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [got['path']])
    try:
        c3 = next(f for f, (i, rec) in g3.forms.items() if rec.tag == 'CELL' and (g3.edid(f) or '').lower().startswith('part'))
        seen = {r['ref'] & 0xFFFFFF: g3.edid(r['base']) for r in g3.refs(c3) if r['base'] in g3.forms}
        assert seen == room_refs, (seen, room_refs)
        # (the thing outside in Whiterun isn't in the part)
        assert not any(g3.forms[r['ref']][0] == len(g3.plugins) - 1 for r in g3.refs(g3.from_key(outside)) if r['ref'] in g3.forms)
    finally:
        for x in g3.plugins:
            x.close()
