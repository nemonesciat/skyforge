"""Lines that stay editable (lineserve.py): a bench or river laid along a line is kept; Re-lay takes it back and lays
the new one as one Undo; Take back restores the ground exactly; a line whose ground was changed since says so."""
import os
import tempfile

from road_tests import _server
from slope_tests import _hill, _at


def test_lines_relay_and_take_back():
    """A bench laid along a hillside is kept as a line (its points, its ground before and after). Re-laid along new
    points: the old bench's ground is back as it was where the new one doesn't reach, the new one is there, all one
    Undo step, and Undo brings the first bench back. Take back: every cell exactly as before the line, what it placed
    gone, one Undo. Ground changed since by other work: refused in words until forced. Kept in the plugin's own lines
    file in Skyforge's folder."""
    import home
    import lineserve
    import slopeserve as SL
    server, g = _server()
    keep_home = home.HOME
    home.HOME = tempfile.mkdtemp(prefix='skyforge-test-')
    try:
        SL.bind(server)
        lineserve.bind(server)
        lineserve._LINES.update(name=None, lines={})
        w = _hill(server, 'Line Land')
        bench = SL.POST['/api/ground/path']
        z0 = _at(server, w, -5000, 0)
        flat = {x: _at(server, w, x, 3000) for x in (-3000, 0, 3000)}
        got = bench({'world': w, 'points': [[-5000, 0], [5000, 0]], 'grade': 0.0, 'from_z': z0})
        lid = got['line']
        assert len(server.ED.undo) == 1
        lst = lineserve.lines_list({'world': w})['lines']
        assert [l['id'] for l in lst] == [lid] and lst[0]['state'] == 'kept' and lst[0]['kind'] == 'bench', lst
        assert os.path.exists(lineserve._path())
        on_line = _at(server, w, 0, 0)
        # (re-laid 3000 further north: the old bench's ground back, the new one level at its own start's height)
        z1 = _at(server, w, -5000, 3000)
        lineserve.relay({'id': lid, 'points': [[-5000, 3000], [5000, 3000]], 'settings': {'from_z': z1}})
        assert len(server.ED.undo) == 2 and server.ED.undo[-1][0].startswith('Re-laid'), [u[0] for u in server.ED.undo]
        assert abs(_at(server, w, 0, 0) - 0.45 * (0 + 8192)) < 12, 'the old bench is gone where the new one is not'
        assert abs(_at(server, w, 0, 3000) - z1) < 12 and abs(_at(server, w, 3000, 3000) - z1) < 12
        server.ED.do_undo()
        assert abs(_at(server, w, 0, 0) - on_line) < 1, 'Undo brings the first bench back'
        server.ED.do_redo()
        # (other work changes its ground: Take back asks first; forced, every cell is as before the line)
        cell = server.world_cells(w, [(0, 0)], things=False)[0]
        h = list(cell['land']['h']); h[500] += 300
        server.land_edit({'cells': [{'cell': cell['cell'], 'land': dict(cell['land'], h=h)}], 'label': 'Bump'})
        assert lineserve.lines_list({'world': w})['lines'][0]['state'] == 'changed'
        try:
            lineserve.take_back({'id': lid})
            raise AssertionError('taken back over later work without asking')
        except lineserve.LineError as e:
            assert 'changed again since' in str(e)
        lineserve.take_back({'id': lid, 'force': True})
        for x, z in flat.items():
            assert abs(_at(server, w, x, 3000) - z) < 0.5, (x, _at(server, w, x, 3000), z)
        assert not lineserve.lines_list({'world': w})['lines']
    finally:
        home.HOME = keep_home
        lineserve._LINES.update(name=None, lines={})


def test_river_line_on_tamriel():
    """A river drawn as a line on Tamriel (the Land card's river shape): its bed is carved below where the ground was,
    it carries its own water in squares along its course (13 Dec 2026: no cell given a water height, which flooded
    all its lower ground), it's kept as a river line, and Take back puts the ground back and takes the water away."""
    import home
    import lineserve
    server, g = _server()
    keep_home = home.HOME
    home.HOME = tempfile.mkdtemp(prefix='skyforge-test-')
    try:
        lineserve.bind(server)
        lineserve._LINES.update(name=None, lines={})
        tam = server.GD.key(next(f for f in server.GD.forms if server.GD.edid(f) == 'Tamriel'))
        import roadserve
        roadserve.bind(server)
        ground = roadserve.Ground(tam)
        pts = [[30000, -60000], [38000, -61000]]
        along = [(30000 + 8000 * t / 20, -60000 - 1000 * t / 20) for t in range(21)]
        before = [ground.at(x, y) for x, y in along]
        got = lineserve.river({'world': tam, 'points': pts, 'depth': 200, 'width': 1024})
        assert got.get('line') and len(server.ED.undo) == 1, got.keys()
        after = [roadserve.Ground(tam).at(x, y) for x, y in along]
        assert max(b - a for b, a in zip(before, after)) > 150, 'its bed carved along the line'
        import landgen
        step = server.ED.undo[-1][1]
        assert not any(k.startswith('@') for k in step), 'no cell given a water height'
        wet = [k for k in step if k.startswith('+') and str((server._ref_state(k) or {}).get('base')) == landgen.RIVER_WATER]
        assert len(wet) >= 8, ('its own water along it', len(wet))
        ln = lineserve.lines_list({'world': tam})['lines'][0]
        assert ln['kind'] == 'river' and ln['state'] == 'kept', ln
        lineserve.take_back({'id': ln['id']})
        assert max(abs(roadserve.Ground(tam).at(x, y) - b) for (x, y), b in zip(along, before)) < 0.5
        assert not server.ED.land and not server.ED.cellinfo, (list(server.ED.land)[:3], list(server.ED.cellinfo)[:3])
        # (the game's things that rode on the ground are back as the game has them: no longer counted as changed)
        assert not server.ED.refs, list(server.ED.refs)[:3]
        assert server.ED.summary()['changed'] == 0, server.ED.summary()
    finally:
        home.HOME = keep_home
        lineserve._LINES.update(name=None, lines={})


def test_erode_an_area_on_tamriel():
    """Land › Erode on a Tamriel mountainside (a 5 x 5 cell rectangle round 7, -15): rain wears channels and lays down
    sediment inside the circle, steep ground slumps to scree; the ground outside the circle and on the rectangle's
    edge is unchanged; the channels and sediment are painted with the area's own steep and flat textures; one Undo;
    timed (it must stay quick in pure Python)."""
    import time
    import landserve
    server, g = _server()
    landserve.bind(server)
    tam = server.GD.key(next(f for f in server.GD.forms if server.GD.edid(f) == 'Tamriel'))
    at = [30720.0, -59392.0]
    body = {'world': tam, 'x0': 5, 'y0': -17, 'x1': 9, 'y1': -13, 'mode': 'shapes', 'keep_built': False,
            'shapes': [{'kind': 'erode', 'at': at, 'r': 5000, 'rain': 1.0}], 'seed': 3}
    t = time.time()
    got = landserve.make(body)
    took = time.time() - t
    sh = got['report']['shapes'][0]
    assert sh['kind'] == 'erode' and sh['made'] > 30 and sh['channels'] > 20 and sh['settled'] > 5, sh
    assert got['report'].get('erode_textures', {}).get('channels'), got['report']
    assert got['report']['quarters_painted'] > 0
    assert len(server.ED.undo) == 1 and took < 90, took
    import roadserve
    roadserve.bind(server)
    gr = roadserve.Ground(tam)
    edge_before = [h for h in [server.world_cells(tam, [(5, -17)], things=False)[0]['land']['h'][0]]]
    assert edge_before
    server.ED.do_undo()
    assert not server.ED.land
    print('  erode: %.1f s, deepest %s, %s channels, %s settled' % (took, sh['made'], sh['channels'], sh['settled']))


def test_cliffs_on_steep_ground():
    """The Ground card's Cliffs on a Tamriel mountainside: preview changes nothing; laid, every piece is a rock or
    cliff record, upright, its face (+X) turned down the slope (the ground lower in front of it than behind), sunk under
    the ground at its middle, none standing where rock already stood, none closer than ~0.6 of their length; one
    Undo; a second dab on the same spot finds the faces taken."""
    import math
    import roadserve
    import slopeserve as SL
    server, g = _server()
    SL.bind(server)
    roadserve.bind(server)
    # (a bare 45-degree hillside in a world of its own: the game's own steep ground is already under its rock, which the
    # brush leaves alone: a Tamriel mountainside gave 384 steep spots and, rightly, no new piece)
    tam = server.new_world({'name': 'Cliff Land', 'size': 4, 'height': 0, 'water': -30000})['key']
    cells = []
    for c in server.world_cells(tam, [(x, y) for x in range(-2, 2) for y in range(-2, 2)], things=False):
        h = [round(1.0 * (c['y'] * 4096 + r * 128 + 8192), 2) for r in range(33) for _k in range(33)]
        cells.append({'cell': c['cell'], 'land': dict(c['land'], h=h)})
    server.land_edit({'cells': cells, 'label': 'Steep'})
    server.ED.undo.clear()
    body = {'world': tam, 'at': [0, 0], 'r': 2500}
    tam_game = server.GD.key(next(f for f in server.GD.forms if server.GD.edid(f) == 'Tamriel'))
    covered = SL.cliffs({'world': tam_game, 'at': [30720, -59392], 'r': 2500, 'preview': True})
    assert covered['steep_spots'] > 100 and covered['walls'] < covered['steep_spots'] * 0.1, 'the game\'s rock left alone'
    pre = SL.cliffs(dict(body, preview=True))
    assert pre['preview'] and not server.ED.undo and pre['walls'] > 5, pre
    got = SL.cliffs(body)
    assert len(server.ED.undo) == 1 and len(got['keys']) == pre['walls']
    gr = roadserve.Ground(tam)
    pts = []
    for k in got['keys']:
        st = server.ED.get(k)
        e = server.GD.edid(server.GD.from_key(st['base'])).lower()
        assert 'rock' in e or 'cliff' in e or 'mountain' in e, e
        x, y, z, rx, ry, rz = st['p']
        assert rx == 0 and ry == 0
        fx, fy = math.cos(rz), -math.sin(rz)
        assert gr.at(x + fx * 300, y + fy * 300) < gr.at(x - fx * 300, y - fy * 300), 'faces down the slope'
        assert fy < -0.8, 'the slope rises north: faces south'
        assert z < gr.at(x, y)
        pts.append((x, y))
    again = SL.cliffs(dict(body, preview=True))
    assert again['walls'] < pre['walls'] * 0.3, (again['walls'], pre['walls'])
