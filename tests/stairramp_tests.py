"""Stairs that climb (stairramp.py; 11 Dec 2026, Black Marsh's Xi-Tsei Deep: made stairs collided step by step and
stopped the player). Imported by tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _stair(n=6, rise=24.0, run=32.0, width=128.0, axis=0, d=1):
    import nifmake
    shapes, solids = [], []
    for k in range(n):
        a0, a1 = k * run * d, (k + 1) * run * d
        lo, hi = min(a0, a1), max(a0, a1)
        z1 = (k + 1) * rise
        box = (lo, 0, 0, hi, width, z1) if axis == 0 else (0, lo, 0, width, hi, z1)
        shapes.append(nifmake.box(*box, 'textures\\architecture\\whiterun\\wrstone01.dds'))
        solids.append(nifmake.box_solid(*box, material='stone'))
    return shapes, solids


def test_made_stairs_climb():
    """A flight of six boxed steps, either way along x or y, is found and its six step solids become one slope from
    the floor at its foot to its top; the written mesh's collision reads back as that and checks clean. A plain box,
    a shelf of stacked boards and steps too tall to climb are left as they were."""
    import havok
    import nifmake
    import stairramp
    for axis in (0, 1):
        for d in (1, -1):
            shapes, solids = _stair(axis=axis, d=d)
            fl = stairramp.flights(shapes)
            assert len(fl) == 1 and len(fl[0]['steps']) == 6 and fl[0]['axis'] == axis and fl[0]['dir'] == d, fl
            got, said = stairramp.ramps(shapes, solids)
            assert len(got) == 1 and said[0]['solids_taken'] == 6, (len(got), said)
            pts = got[0]['points']
            zs = sorted({round(p[2]) for p in pts})
            assert zs == [0, 144], zs                                  # (floor at the foot to the top tread)
            assert said[0]['slope'] <= 45.01, said
            data = nifmake.build('Stair', shapes, solids)
            assert nifmake.LAST_RAMPS and nifmake.LAST_RAMPS[0]['steps'] == 6
            assert nifmake.check(data, shapes, solids) == [], nifmake.check(data, shapes, solids)
            assert len(havok.collision(data)['bodies'][0]['shapes']) == 1
    # (not stairs: one box; boards stacked straight up; steps 100 high)
    one = [nifmake.box(0, 0, 0, 100, 100, 50, 'textures\\x.dds')]
    assert stairramp.flights(one) == []
    shelf = [nifmake.box(0, 0, z, 100, 30, z + 2, 'textures\\x.dds') for z in (0, 30, 60, 90)]
    assert stairramp.flights(shelf) == []
    tall, tall_solids = _stair(rise=100.0)
    assert stairramp.flights(tall) == []
    data = nifmake.build('Box', one, [nifmake.box_solid(0, 0, 0, 100, 100, 50)])
    assert not nifmake.LAST_RAMPS


if __name__ == '__main__':
    test_made_stairs_climb()
    print('ok')
