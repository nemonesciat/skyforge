"""Mist and cloud in the Render Window (12 Dec 2026, Black Marsh's cloud banks): drawn over the painted ground and the
water, not under them, and without the editor's marker box the game hides. Imported by tests/run.py."""
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'app'))
WEB = os.path.join(ROOT, 'app', 'web')


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _read(fn):
    with open(os.path.join(WEB, fn), encoding='utf-8') as f:
        return f.read()


def _order(src, what):
    return float(re.search(re.escape(what) + r'\.renderOrder = ([\d.]+);', src).group(1))


def test_effects_drawn_over_the_ground():
    """Outside, a thing's effects take a higher drawing order than the ground (its painted layers 1 to 8, a see-through
    quarter 8) and the water, and a lower one than the navmesh, region and cell borders and the handles. Inside, where
    no ground is drawn, they stay among the other see-through shapes. A thing in hand is drawn the same way."""
    world, out = _read('world.js'), _read('outside.js')
    fx = float(re.search(r'const FX_ORDER = ([\d.]+);', world).group(1))
    assert 'm.renderOrder = n + 1;' in out
    assert fx > max(8, _order(out, 'base'), _order(out, 'c.water')), fx
    for fn, what in (('outside.js', 'c.border'), ('navmesh.js', 'lines'), ('regions.js', 'REG.line'), ('basics.js', 'BAS.line')):
        assert fx < _order(_read(fn), what), (fn, what)
    assert world.count('partMesh(p)') == 3 and 'new T.Mesh(geo, mat))' not in world     # (placed, in hand, a prefab in hand)
    node = shutil.which('node')
    if not node:
        print('    (node not installed: the rest skipped)')
        return
    fn = re.search(r'const FX_ORDER.*?\n}\n', world, re.S).group(0)
    js = ('const T = {Mesh: class { constructor(g, m){ this.material = m; this.renderOrder = 0; } }}, W = {};' + fn +
          'const fx = {userData: {fx: true}}, glass = {userData: {}}, r = [];'
          'for (const o of [true, false]){ W.outdoors = o; for (const p of [[0, fx, true], [0, glass, true], [0, glass, false]]) r.push(partMesh(p).renderOrder); }'
          'console.log(JSON.stringify(r));')
    r = subprocess.run([node, '-e', js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [fx, 1, 0, 1, 1, 0], r.stdout


def test_editor_marker_box_left_out():
    """A model with shapes of its own comes without its EditorMarker box (a cloud bank, a mist, a door), and what's
    left can still be picked; a model that is nothing but the box keeps it (a road marker, the invisible chair), and so
    does a marker's mesh that has other shapes too."""
    import edits
    import nif
    import server
    g = _game()
    server.GD, server.ED = g, edits.Edits()

    def names(path):
        server._meshes.pop(path, None)
        got = server.mesh(path, g)
        assert not got.get('error'), (path, got['error'])
        n = nif.Nif(g.read_file(path))
        shapes = [n.block(i)['name'] for i, t in enumerate(n.types) if t in nif.SHAPE_TYPES]
        assert 'EditorMarker' in shapes, (path, shapes)
        return [shapes[s['k']] for s in got['shapes']], got['shapes']

    for p in (r'meshes\Sky\CloudShape01.nif', r'meshes\Effects\Ambient\FXMistLow01Long.nif',
              r'meshes\Architecture\OrcLonghouse\OrcDoor01.nif'):
        got, shapes = names(p)
        assert got and 'EditorMarker' not in got, (p, got)
        assert all(s['tex'] for s in shapes) and sum(len(s['i']) for s in shapes) >= 3, p
    for p in (r'meshes\MarkerRoad01.nif', r'meshes\Furniture\ChairInvisibleSingle.nif'):
        assert 'EditorMarker' in names(p)[0], p
    got, _ = names(r'meshes\Markers\CommentTrigger\CommentTrigger.nif')
    assert 'EditorMarker' in got and len(got) == 2, got
