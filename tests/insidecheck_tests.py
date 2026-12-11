"""Check this interior (insidecheck.py; 11 Dec 2026, from Black Marsh's interiors). Temp folders only. Imported by
tests/run.py."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_check_this_interior():
    """The game's Breezehome has nothing to fix; a copy of it with no navmesh, its water over the floor and a door
    whose arrival is out in the void has each named, with a place to go to."""
    import edits
    import home
    import server
    from run import game
    g = game()
    out = tempfile.mkdtemp(prefix='skyforge-inside-')
    keep = (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY)
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    try:
        server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, 'Inside.esp'
        bh = g.key(next(c for c in g.interiors if g.edid(c) == 'WhiterunBreezehome'))
        r = server.insidecheck.check(bh)
        assert r['walked'] > 100 and r['navmesh_share'] > 0.9, r
        assert not [f for f in r['findings'] if f['level'] == 'fix'], r['findings']

        copy = server.duplicate_place({'id': bh, 'name': 'Inside Test'})['key']
        doors = [t for t in server.cell(copy)['things'] if t['type'] == 'DOOR']
        assert doors, 'no door in the copy'
        d1 = doors[0]
        d2 = server.place({'cell': copy, 'items': [{'base': d1['bkey'], 'p': [d1['p'][0] + 300] + d1['p'][1:], 's': 1.0}]})['keys'][0]
        server.link_doors({'a': d1['key'], 'b': {'key': d2, 'arrive': [99999.0, 99999.0, -5000.0, 0, 0, 0]}})
        server.cell_props_set({'id': copy, 'props': {'has_water': True, 'water': 50000.0}})
        r = server.insidecheck.check(copy, holes=False)
        kinds = {(f['kind'], f['level']) for f in r['findings']}
        assert ('navmesh', 'fix') in kinds, r['findings']
        assert ('water', 'fix') in kinds, r['findings']
        door = [f for f in r['findings'] if f['kind'] == 'door']
        assert door and (d2 in door[0]['keys'] or d1['key'] in door[0]['keys']), r['findings']
        assert all(f['at'] for f in r['findings'] if f['kind'] in ('water', 'door')), r['findings']
    finally:
        (home.BACKUPS, server.GD, server.ED, server.ACTIVE, server.NEW_NAME, server.RECOVERY) = keep
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    test_check_this_interior()
    print('ok')
