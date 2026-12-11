"""A region listed on many cells in one Undo (11 Dec 2026, Black Marsh's swamp sounds: 9,400 cells). Added, listed
once only, taken off, and Undo brings the cells back as they were. Imported by tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_region_on_many_cells():
    import cellprops
    import edits
    import home
    import server
    import tempfile
    import shutil
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-cellsregion-')
    keep = (server.GD, server.ED, home.BACKUPS, server.RECOVERY)
    try:
        server.GD, server.ED = g, edits.Edits()
        home.BACKUPS, server.RECOVERY = os.path.join(out, 'backups'), os.path.join(out, 'recovery.json')
        tamriel = next(w for w in set(g.ext_cells.values()) if g.edid(w) == 'Tamriel')
        grid = g.grid(tamriel)
        cells = [g.key(grid[xy]) for xy in [(0, 0), (1, 0), (2, 0)] if xy in grid]
        assert len(cells) == 3
        region = next(f for f, (_i, r) in g.forms.items() if r.tag == 'REGN')
        rkey = g.key(region)
        before = {c: list(cellprops.current(g, server.ED, c)['regions']) for c in cells}
        got = server.cells_region({'region': rkey, 'cells': cells})
        assert got['changed'] == sum(1 for c in cells if rkey not in before[c])
        for c in cells:
            assert cellprops.current(g, server.ED, c)['regions'].count(rkey) == 1
        assert server.cells_region({'region': rkey, 'cells': cells})['changed'] == 0, 'listed once only'
        server.ED.do_undo()
        for c in cells:
            assert list(cellprops.current(g, server.ED, c)['regions']) == before[c], 'one Undo puts them back'
        server.cells_region({'region': rkey, 'cells': cells})
        server.cells_region({'region': rkey, 'cells': cells, 'remove': True})
        for c in cells:
            assert rkey not in cellprops.current(g, server.ED, c)['regions']
    finally:
        server.GD, server.ED, home.BACKUPS, server.RECOVERY = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_region_on_many_cells()
    print('ok')
