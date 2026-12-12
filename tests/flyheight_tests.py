"""A world's max height data (flyheight.py): what dragons fly by. Everything goes into a temp folder; nothing is written
to the game's Data. Imported by tests/run.py."""
import base64
import os
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_max_heights_as_the_games():
    """Every MHDT the game's files hold reads and packs back byte for byte, its corners the world's bounds; Tamriel's
    never says less than its own ground (to a step), and where it says more something stands there."""
    import flyheight
    import land
    import tes4
    from worldmap_tests import _game
    g = _game()
    n = 0
    tam = None
    for w in g.worlds():
        for i, rec in g.versions.get(w) or [g.forms[w]]:
            f = dict(tes4.iter_subrecords(g.plugins[i].data(rec)))
            b = f.get('MHDT')
            if not b:
                continue
            box, got = flyheight.unpack(b)
            assert len(b) == 8 + 4 * (box[2] - box[0] + 1) * (box[3] - box[1] + 1) == 8 + len(got), (g.edid(w), box, len(b))
            assert flyheight.pack(box, {k: flyheight.height(v) for k, v in got.items()}) == b, g.edid(w)
            n += 1
            if g.edid(w) == 'Tamriel':
                tam = (w, box, got)
    assert n >= 12 and tam, n
    w, box, got = tam
    assert box == (-57, -43, 62, 51), box
    low = same = every = 0
    for x in range(-40, 50, 5):
        for y in range(-35, 40, 5):
            e = g.land_at(w, x, y)
            v = g.plugins[e[0]].fields(e[1]).get('VHGT') if e else None
            if not v:
                continue
            h = land.heights_of(v)
            for q in range(4):
                r, c = (q >> 1) * 16, (q & 1) * 16
                top = flyheight.code(max(max(h[k * 33 + c:k * 33 + c + 17]) for k in range(r, r + 17)))
                b = got[x * 2 + (q & 1), y * 2 + (q >> 1)]
                every += 1
                low += b < top - 1
                same += abs(b - top) <= 1
    assert every > 800 and low <= every * 0.01 and same > every * 0.3, (every, low, same)


def test_max_heights_for_own_world():
    """A 4 x 4 world of one's own with a solid rock placed in one quarter and a thing without collision in another: made
    (one Undo), the rock's quarter raised to its top, the other left; saved into a temp plugin, read back the same, made
    again from the saved world the same; the game's worlds refused; undone, gone."""
    import edits
    import espwrite
    import flyheight
    import gamedata
    import havok
    import home
    import server
    import tes4
    import worldprops
    from worldmap_tests import _Kept, _game
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    kept = _Kept((server, 'GD'), (server, 'ED'), (server, 'ACTIVE'), (server, 'NEW_NAME'), (server, 'LOADOUT'),
                 (server, 'RECOVERY'), (home, 'HOME'), (home, 'BACKUPS'))
    g2 = None
    try:
        home.HOME, home.BACKUPS = out, os.path.join(out, 'backups')
        server.RECOVERY = os.path.join(out, 'recovery.json')
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.LOADOUT = g, edits.Edits(), None, 'OwnFly.esp', None
        wk = server.new_world({'name': 'Own Fly Land', 'size': 4, 'height': 300, 'water': 0})['key']
        edid = server.ED.places[wk]['edid']
        by = {g.edid(f): f for f, (_i, r) in g.forms.items() if r.tag == 'STAT' and g.edid(f) in ('RockCliff01', 'FXMistLow01')}
        rock = g.key(by['RockCliff01'])
        server.place({'cell': wk + '|0,0', 'items': [{'base': rock, 'p': [1000, 1000, 300, 0, 0, 0]}] +
                      ([{'base': g.key(by['FXMistLow01']), 'p': [-1000, -1000, 5000, 0, 0, 0]}] if 'FXMistLow01' in by else [])})
        tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
        try:
            flyheight.generate({'id': g.key(tam)})
            raise AssertionError('made for the game\'s Tamriel')
        except ValueError:
            pass
        undo = len(server.ED.undo)
        assert flyheight.generate({'id': wk, 'check': True})['things'] == 1 and len(server.ED.undo) == undo
        got = flyheight.generate({'id': wk})
        assert got['things'] == 1 and not got['missing'] and len(server.ED.undo) == undo + 1, got
        assert got['world']['max_heights'] is True and 'max_heights' not in got['world']['props']
        b = base64.b64decode(server.ED.places[wk]['wprops']['max_heights'])
        box, q = flyheight.unpack(b)
        assert box == (-2, -2, 2, 2), box
        i, r = g.forms[by['RockCliff01']]
        m = g.plugins[i].fields(r)['MODL'].split(b'\0')[0].decode()
        import numpy as np
        top = 300 + max(float(t[:, :, 2].max()) for bd in havok.collision(g.read_file('meshes\\' + m))['bodies'] if bd['solid']
                        for s in bd['shapes'] for t in [flyheight._shape_tris(np, s)] if t is not None)
        flat = flyheight.code(300)
        assert q[0, 0] == flyheight.code(top) > flat and q[-1, -1] == flat and q[-4, 3] == flat, (q[0, 0], top, q[-1, -1], flat)
        espwrite.Writer(g, server.ED, 'OwnFly.esp', out).write()
        mine = os.path.join(out, 'OwnFly.esp')
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [mine])
        w2 = next(w for w in g2.worlds() if g2.edid(w) == edid)
        fields = list(tes4.iter_subrecords(g2.plugins[-1].data(g2.forms[w2][1])))
        assert dict(fields)['MHDT'] == b
        tags = [t for t, _x in fields]
        order = [worldprops.ORDER.index(t) for t in tags if t in worldprops.ORDER]
        assert order.index(worldprops.ORDER.index('MHDT')) < order.index(worldprops.ORDER.index('DNAM')), tags
        server.undo_redo('undo')
        assert not worldprops.stored(server.ED, wk).get('max_heights')
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g2, edits.Edits(), 'OwnFly.esp', None
        again = flyheight.generate({'id': g2.key(w2)})
        assert base64.b64decode(server.ED.cellinfo['@' + g2.key(w2)]['wprops']['max_heights']) == b, again
        assert struct.unpack_from('<4h', b) == (-2, -2, 2, 2)
    finally:
        kept.back()
        if g2:
            g2.plugins[-1].close()
        shutil.rmtree(out, ignore_errors=True)
