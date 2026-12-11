"""The navmesh maker reads an interior's water with unsaved Cell properties laid over (11 Dec 2026, Black Marsh: a
copied cell's water was switched off, and Generate navmesh still marked the whole floor as water). Imported by
tests/run.py."""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_navmesh_water_follows_unsaved_cell_properties():
    import edits
    import server
    from run import game
    g = game()
    keep = (server.GD, server.ED)
    try:
        server.GD, server.ED = g, edits.Edits()
        wet = None
        for c in g.interiors:
            f = g.fields(c)
            d, w = f.get('DATA', b'\0'), f.get('XCLW')
            if d and d[0] & 0x2 and w and len(w) >= 4 and abs(struct.unpack_from('<f', w)[0]) < 1e5:
                wet = c
                break
        assert wet is not None, 'an interior with water'
        key = g.key(wet)
        assert server._nav_water_inside(key) is not None
        server.cell_props_set({'id': key, 'props': {'has_water': False}})
        assert server._nav_water_inside(key) is None, 'water switched off since Save'
        server.cell_props_set({'id': key, 'props': {'has_water': True, 'water': 123.0}})
        assert abs(server._nav_water_inside(key) - 123.0) < 0.01, 'water moved since Save'
    finally:
        server.GD, server.ED = keep


if __name__ == '__main__':
    test_navmesh_water_follows_unsaved_cell_properties()
    print('ok')
