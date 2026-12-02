"""Havok collision read from the game's meshes (app/havok.py, for Run Havok Sim): layouts that end exactly at their blocks'
sizes, the game's numbering of how bodies move, the convex radius, hung things, and collision where the drawn model is.
Reads the game's files (Skyrim.esm's archives). Imported by tests/run.py."""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _mesh(gd, edid):
    import tes4
    fid = next(f for f in gd.forms if gd.edid(f) == edid)
    i, rec = gd.forms[fid]
    return gd.read_file('meshes' + chr(92) + tes4.zstr(gd.plugins[i].fields(rec)['MODL']))


def test_havok_collision():
    import havok
    import nif
    from run import game
    gd = game()
    plate = havok.collision(_mesh(gd, 'BasicPlate01'))
    b = plate['bodies'][0]
    assert b['layer_name'] == 'clutter' and b['dynamic'] and abs(b['mass'] - 0.8) < 1e-4 and 'hull' in b['shapes'][0]
    bowl = havok.collision(_mesh(gd, 'GlazedBowl01'))
    assert len(bowl['bodies'][0]['shapes']) == 8 and all('box' in s for s in bowl['bodies'][0]['shapes'])
    # (a potion's hull is a thin core with Havok's convex radius round it, a few game units thick)
    pot = havok.collision(_mesh(gd, 'RestoreHealth01'))
    assert any(s.get('radius', 0) > 1 for s in pot['bodies'][0]['shapes']), pot['bodies'][0]['shapes'][0].get('radius')
    # (hanging food: moving parts hinged to a fixed hook stay where they hang)
    rabbit = havok.collision(_mesh(gd, 'HangingRabbit01'))
    assert rabbit['hung'] and not plate['hung']
    # a sample of the game's meshes: every one reads, statics are fixed with no mass, collision sits on the model
    paths = sorted(p for a in gd.archives() for p in a.files if p.endswith('.nif') and 'architecture' in p)
    random.Random(7).shuffle(paths)
    n = fixed = 0
    off = []
    for p in paths[:400]:
        d = gd.read_file(p)
        c = havok.collision(d)
        for body in c['bodies']:
            if body['layer'] == 1:
                n += 1
                fixed += body['motion'] == havok.MO_FIXED and body['mass'] == 0 and not body['dynamic']
        pts = [v for body in c['bodies'] for s in body['shapes'] if 'mesh' in s for v in [s['mesh']['v']]]
        m = nif.mesh_from_nif(d)
        if pts and m:
            cz = [z for v in pts for z in v[2::3]]
            mz = [z for sh in m for z in sh['p'][2::3]]
            h = max(mz) - min(mz)
            if h > 50:
                off.append(abs((max(cz) - min(cz)) / h - 1))
    assert n > 100 and fixed / n > 0.98, (fixed, n)
    off.sort()
    assert off and off[len(off) // 2] < 0.02, off[len(off) // 2]
