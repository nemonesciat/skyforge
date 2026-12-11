"""Remove a building whole (buildremove.py; 11 Dec 2026, Black Marsh's towns). Temp folders only. Imported by
tests/run.py."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_remove_a_building_whole():
    """A farmhouse placed with its walkway on ground dug for it (unsaved), a rock 3,000 off: the building's pieces are
    the house and the walkway, not the rock; Remove takes both and puts the ground back as the load order has it, one
    Undo; Undo brings it all back."""
    import edits
    import home
    import mcpserver
    import roadserve
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-brm-')
    keep = (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY)
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    try:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Brm.esp'
        world = 'Skyrim.esm:00003C'
        key = lambda e: g.key(next(f for f in g.forms if g.forms[f][1].tag == 'STAT' and g.edid(f) == e))
        x, y = 14000.0, -16000.0
        z0 = roadserve.Ground(world).at(x, y)
        a = mcpserver.Agent(server, 't')
        a.call('flatten_ground', {'x': x, 'y': y, 'r': 800, 'level': z0 - 120, 'edge': 0.3, 'world': world})
        cell = next(c['cell'] for c in server.world_cells(world, [(int(x // 4096), int(y // 4096))], things=False))
        got = server.place({'cell': cell, 'items': [
            {'base': key('Farmhouse02'), 'p': [x, y, z0 - 120, 0, 0, 0.3], 's': 1.0},
            {'base': key('Farmhouse02Walkway'), 'p': [x, y, z0 - 120, 0, 0, 0.3], 's': 1.0},
            {'base': key('RockCliff01'), 'p': [x + 3000, y, z0, 0, 0, 0], 's': 1.0}]})['keys']
        house, walk, rock = got
        w = server.buildremove.building_whole({'key': house, 'world': world})
        assert house in w['keys'] and walk in w['keys'] and rock not in w['keys'], w
        assert w['ground'], w
        n = len(server.ED.undo)
        r = server.buildremove.building_remove({'key': house, 'world': world})
        assert set(r['removed']) >= {house, walk} and len(server.ED.undo) == n + 1, (r, server.ED.undo[-2:])
        back = roadserve.Ground(world).at(x, y)
        assert abs(back - z0) < 12, (back, z0)                 # (the ground as the game has it)
        assert (server.ED.get(rock) or {}).get('removed') is not True
        server.undo_redo('undo')
        assert abs(roadserve.Ground(world).at(x, y) - (z0 - 120)) < 12
        assert not (server.ED.get(house) or {}).get('removed')
    finally:
        (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY) = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_remove_a_building_whole()
    print('ok')
