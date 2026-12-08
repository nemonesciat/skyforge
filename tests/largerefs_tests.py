"""Large references (largerefs.py, largerefserve.py, espwrite Writer._large_refs): the world record's RNAM list of big
placed things the game keeps in full detail out to 11 x 11 cells."""
import os
import struct

from group2_tests import _server, _key  # noqa: F401


def test_large_refs_format_lays_back():
    """Skyrim.esm's Tamriel RNAM read and written again gives the same bytes (cells sorted y then x, as the game's)."""
    import largerefs as LR
    import tes4
    server, g, out = _server()
    tam = g.from_key(_key(g, 'WRLD', 'Tamriel'))
    i, rec = (g.versions.get(tam) or [g.forms[tam]])[0]          # (Skyrim.esm's: the DLC's lists are short)
    rn = [d for t, d in tes4.iter_subrecords(g.plugins[i].data(rec)) if t == 'RNAM']
    assert len(rn) > 8000, len(rn)
    # each header's own order kept: decode a few and encode them back one by one
    for d in rn[:300]:
        hy, hx, n = struct.unpack_from('<hhI', d)
        ents = [struct.unpack_from('<Ihh', d, 8 + 8 * k) for k in range(n)]
        back = LR.encode([(f, (x, y), [(hx, hy)]) for f, y, x in ents])
        assert back == [d], (hx, hy)


def test_large_refs_mark_save_read_back():
    """Tamriel changed by the plugin; a big thing and a small one placed in Whiterun's fields; marking by size takes
    the big one only (and none of the masters' things); its own right-click state says so; one Undo takes it back and
    Redo brings it; Save writes RNAM with only it (each file lists its own), under every cell its reach covers."""
    import edits
    import espwrite
    import gamedata
    import largerefs as LR
    import tes4
    server, g, out = _server()
    tam = _key(g, 'WRLD', 'Tamriel')
    server.world_props_set({'id': tam, 'props': {'no_grass': True}})          # (so the plugin carries Tamriel)
    cell = server.GD.key(server.GD.grid(server.GD.from_key(tam))[(3, -3)])
    big = _key(g, 'STAT', 'MountainCliff01')
    small = _key(g, 'STAT', 'RockPileL01')
    got = server.place({'cell': cell, 'items': [{'base': big, 'p': [3 * 4096 + 2000, -3 * 4096 + 2000, -4000, 0, 0, 0.3]},
                                                {'base': small, 'p': [3 * 4096 + 1000, -3 * 4096 + 1000, -4000, 0, 0, 0]}]})
    kb, ks = got['keys']
    st = server.largerefserve.state({'world': tam, 'min': 1500})
    assert st['marked'] > 30000 and st['would'] == 1, st             # (the masters' listed; of ours, the big one)
    before = len(server.ED.undo)
    server.largerefserve.apply_auto({'world': tam, 'min': 1500, 'mode': 'add'})
    assert len(server.ED.undo) == before + 1
    assert server.largerefserve.ref_state({'key': kb})['large'] is True
    assert server.largerefserve.ref_state({'key': ks})['large'] is False
    server.undo_redo('undo')
    assert server.largerefserve.ref_state({'key': kb})['large'] is False
    server.undo_redo('redo')
    server.largerefserve.mark({'keys': [ks], 'on': False})
    plans = server.largerefserve.for_save()
    assert tam in plans and any(e[0] == kb for e in plans[tam]) and not any(e[0] == ks for e in plans[tam])
    w = espwrite.Writer(g, server.ED, 'LargeRefs.esp', out)
    w.largerefs = plans
    made = w.write()
    path = os.path.join(out, 'LargeRefs.esp')
    g2 = gamedata.GameData(g.data_dir, [x.path for x in g.plugins] + [path])
    i, rec = g2.forms[g2.from_key(tam)]
    assert g2.plugins[i].path == path
    rn = [d for t, d in tes4.iter_subrecords(g2.plugins[i].data(rec)) if t == 'RNAM']
    listed, own = LR.decode(rn)
    fb = w.made[kb]
    assert fb in listed, 'the big one is listed'
    assert own[fb] == (3, -3), own[fb]
    assert (3, -3) in listed[fb] and len(listed[fb]) >= 4, listed[fb]          # (a mountain cliff reaches several cells)
    assert set(listed) == {fb}, len(listed)                                    # (only the plugin's own: masters' lists stay theirs)
    assert len(server.largerefserve.listed(tam)) > 30000
    assert all(len(d) <= 8 + 8 * LR.MAX_PER_CELL for d in rn)
