"""World > Swap ground texture (groundserve.ground_swap, espwrite._swap_ground_textures): a saved world of the plugin's
own painted with one landscape texture names another after the next Save; textures not swapped stay; one Undo; the
Changes panel lists it and takes it back. Temp folders only. Imported by tests/run.py."""
import os
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _ltex_used(plugin):
    import tes4
    got = {}
    for rec, _path in plugin.walk():
        if rec.tag != 'LAND':
            continue
        for t, b in tes4.iter_subrecords(plugin.data(rec)):
            if t in ('BTXT', 'ATXT'):
                f = struct.unpack_from('<I', b)[0]
                got[f] = got.get(f, 0) + 1
    return got


def test_swap_ground_texture():
    import edits
    import espwrite
    import fileserve
    import gamedata
    import home
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-swap-')
    keep = (home.BACKUPS, server.GD, server.ED)
    home.BACKUPS = os.path.join(out, 'backups')
    try:
        tam = next(w for w in g.worlds() if g.edid(w) == 'Tamriel')
        dirt = next(f for f, (_i, r) in g.forms.items() if r.tag == 'LTEX' and g.edid(f) == 'LReachDirt01')
        rocks = next(f for f, (_i, r) in g.forms.items() if r.tag == 'LTEX' and g.edid(f) == 'LRocks01')
        ed = edits.Edits()
        wk = ed.new_place_key()
        ed.apply('World', {wk: {'kind': 'world', 'edid': 'SkyforgeSwapLand', 'name': 'Swap Land', 'size': 2, 'height': 512.0,
                                'water': 0.0, 'like': g.key(tam), 'ltex': g.key(dirt)}})
        espwrite.Writer(g, ed, 'Swap.esp', out).write()
        path = os.path.join(out, 'Swap.esp')
        g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
        me = len(g2.plugins) - 1
        before = _ltex_used(g2.plugins[me])
        assert before == {dirt: 16}, before          # (2 x 2 cells, four quarters each, the world's one texture)
        w = next(x for x in g2.worlds() if g2.edid(x) == 'SkyforgeSwapLand')
        server.GD, server.ED = g2, edits.Edits()
        d = server.ground_swap({'world': g2.key(w), 'from': g2.key(dirt), 'to': g2.key(rocks)})
        assert d['swaps'] == [{'from': g2.key(dirt), 'from_edid': 'LReachDirt01', 'to': g2.key(rocks), 'to_edid': 'LRocks01'}], d
        assert server.ED.undo[-1][0] == 'Swap ground texture LReachDirt01 -> LRocks01'
        rows = [r for grp in fileserve.changes_list()['groups'] if grp['group'] == 'Ground' for r in grp['rows']]
        assert rows and rows[0]['key'] == '$ltexswap|%s|%s' % (g2.key(w), g2.key(dirt)), rows
        try:
            server.ground_swap({'world': g2.key(w), 'from': g2.key(dirt), 'to': g2.key(tam)})
            raise AssertionError('a worldspace taken as a landscape texture')
        except ValueError:
            pass
        espwrite.Writer(g2, server.ED, 'Swap.esp', out).write()
        g3 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
        after = _ltex_used(g3.plugins[-1])
        assert after == {rocks: 16}, after
        # taken back from the Changes panel: the next Save leaves the ground as it is
        fileserve.changes_drop({'keys': [rows[0]['key']]})
        assert not server.ED.meta.get('$ltexswap')
        for p in g2.plugins + g3.plugins:
            p.close()
    finally:
        home.BACKUPS, server.GD, server.ED = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_swap_ground_texture()
    print('ok')
