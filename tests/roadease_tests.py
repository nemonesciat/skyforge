"""Ease steep roads (roadease.py; 11 Dec 2026, Black Marsh's roads at Archon and Stormhold). Temp folders only.
Imported by tests/run.py."""
import math
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_ease_a_steep_road():
    """A pad raised 600 with a sharp edge across a road's way: the road climbs far steeper than 28 degrees onto it;
    ease lays a ramp (one Undo) after which nothing along it is steeper than ~30; preview changes nothing; Undo puts
    the ground back."""
    import edits
    import home
    import mcpserver
    import roadease
    import roadserve
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-ease-')
    keep = (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY)
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    try:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Ease.esp'
        world = 'Skyrim.esm:00003C'
        a = mcpserver.Agent(server, 't')
        x, y = 14000.0, -16000.0                          # (the plain south of Whiterun)
        z = roadserve.Ground(world).at(x, y)
        a.call('flatten_ground', {'x': x, 'y': y, 'r': 900, 'level': z + 300, 'edge': 0.05, 'world': world})
        pts = [[x - 3000, y], [x, y]]

        def worst():
            st, cliffs, line, zs = roadease.stretches(world, pts, 89)
            return max(math.degrees(math.atan(abs(zs[k + 1] - zs[k]) / roadease.STEP)) for k in range(len(zs) - 1))
        before = worst()
        assert before > 35, before
        n = len(server.ED.undo)
        pv = roadease.ease({'points': pts, 'world': world, 'preview': True})
        assert pv['preview'] and pv['eased'] and len(server.ED.undo) == n, pv
        got = roadease.ease({'points': pts, 'world': world, 'max_deg': 28})
        assert got['eased'] and len(server.ED.undo) == n + 1, got
        after = worst()
        assert after < 32, (before, after, got)
        server.undo_redo('undo')
        assert abs(worst() - before) < 1, worst()
    finally:
        (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY) = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_ease_a_steep_road()
    print('ok')
