"""Snapping while moving (web/snap.js, web/snapmath.js): the arithmetic run through Node when it's installed, and the
wiring checked in the page's own files. Imported by tests/run.py."""
import os
import re
import shutil
import subprocess

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web')

SNAP_JS_TEST = r"""
const M = require(process.argv[2]);
const near = (a, b, e) => Math.abs(a - b) <= (e || 1e-6);
const same = (a, b, e) => a.length === b.length && a.every((v, i) => near(v, b[i], e));
const ok = (c, what) => { if (!c) { console.error('FAIL ' + what); process.exit(1); } };

// a move kept to an axis or a plane stays on it
ok(same(M.keep([3, 4, 5], {kind: 'free'}), [3, 4, 5]), 'free');
ok(same(M.keep([3, 4, 5], {kind: 'line', a: [1, 0, 0]}), [3, 0, 0]), 'line x');
ok(same(M.keep([3, 4, 5], {kind: 'plane', n: [0, 0, 1]}), [3, 4, 0]), 'plane xy');
const s = Math.SQRT1_2;
ok(same(M.keep([2, 0, 0], {kind: 'line', a: [s, s, 0]}), [1, 1, 0]), 'turned axis');

// a box 100 x 60 x 40 whose origin is 10 above its bottom, its middle off the origin
const pts = new Float32Array([-50, -30, -10,  50, 30, 30,  -50, 30, -10,  50, -30, 30,  20, 0, -10]);
ok(same(M.contact(pts, [0, 0, 1]), [0, 0, -10]), 'rests on its bottom');
ok(same(M.contact(pts, [1, 0, 0]), [-50, 0, 10]), 'against a wall on its side');
ok(same(M.contact(pts, [0, 0, -1]), [0, 0, 30]), 'hung from its top');
const up = M.norm([0, 1, 1]), c = M.contact(pts, up);
for (let i = 0; i < pts.length; i += 3) ok(M.dot([pts[i], pts[i + 1], pts[i + 2]], up) >= M.dot(c, up) - 1e-6, 'nothing below the contact');

// the nearest point of an edge to the mouse's ray
ok(same(M.raySegment([0, 0, 100], [0, 0, -1], [-10, 0, 0], [10, 0, 0]), [0, 0, 0]), 'edge under the ray');
ok(same(M.raySegment([30, 0, 100], [0, 0, -1], [-10, 0, 0], [10, 0, 0]), [10, 0, 0]), 'past its end: the end');
ok(same(M.raySegment([4, 5, 100], [0, 0, -1], [0, 0, 0], [10, 10, 0]), [4.5, 4.5, 0], 1e-6), 'slanted edge');

// vertices on screen: the nearest within the pixels, none deeper than the surface, none behind the camera
const scr = new Float32Array([100, 100, 50,  104, 100, 500,  108, 100, 50,  101, 101, 0,  300, 300, 10]);
ok(M.nearestPoint(scr, 5, 103, 100, 12, Infinity) === 1, 'nearest');
ok(M.nearestPoint(scr, 5, 103, 100, 12, 60) === 0, 'not behind the surface');
ok(M.nearestPoint(scr, 5, 200, 200, 12, Infinity) === -1, 'none near');
ok(M.nearestPoint(scr, 5, 101, 101, 0.5, Infinity) === -1, 'behind the camera never');

// edges on screen: a triangle's sides, indexed and not
const tri = new Float32Array([0, 0, 10,  100, 0, 10,  0, 100, 10]);
let e = M.nearestEdge(tri, [0, 1, 2], 3, 50, 4, 12, Infinity);
ok(e && ((e.a === 0 && e.b === 1) || (e.a === 1 && e.b === 0)) && near(e.d, 4), 'bottom side');
e = M.nearestEdge(tri, null, 3, 52, 52, 12, Infinity);
ok(e && [e.a, e.b].sort().join() === '1,2' && near(e.d, Math.hypot(2, 2), 1e-4), 'long side');
ok(M.nearestEdge(tri, [0, 1, 2], 3, 30, 30, 12, Infinity) === null, 'inside, far from the sides');
ok(M.nearestEdge(tri, [0, 1, 2], 3, 50, 4, 12, 5) === null, 'behind the surface');

// the ground's lie round a thing: four points on a 30 degree slope; a tilted plane far off is ignored
const t = Math.tan(Math.PI / 6), P = [[10, 0, 10 * t], [0, 10, 0], [-10, 0, -10 * t], [0, -10, 0]];
const n = M.fitNormal([0, 0, 1], P);
ok(near(Math.acos(n[2]) * 180 / Math.PI, 30, 1e-4) && n[0] < 0, 'slope');
ok(same(M.fitNormal([0, 0, 1], [P[0], null, P[2], P[3]]), [0, 0, 1]), 'a missed ray: as hit');
ok(same(M.fitNormal([1, 0, 0], P), [1, 0, 0]), 'far off: as hit');
ok(near(M.restLevel([0, 0, 1], [[0, 0, 1], [0, 0, 7], null, [0, 0, -3]]), 7), 'rests on the highest');

// a turned thing's own box: its corners, not the world's box round it
const q = 30 * Math.PI / 180, rot = a => p => [p[0] * Math.cos(a) - p[1] * Math.sin(a), p[0] * Math.sin(a) + p[1] * Math.cos(a), p[2]];
const local = [[-20, -5, 0], [20, -5, 0], [-20, 5, 0], [20, 5, 8]], world = new Float32Array(local.map(rot(q)).flat());
const cs = M.corners(world, rot(-q), rot(q));
ok(cs.length === 8 && cs.some(c => same(c, rot(q)([20, 5, 8]), 1e-4)) && cs.some(c => same(c, rot(q)([-20, -5, 0]), 1e-4)), 'own corners');
console.log('ok');
"""


def test_snap_math():
    """The arithmetic behind snapping (axis kept, resting point, edge point, nearest on screen, the ground's lie,
    a turned thing's corners), run in Node; skipped where Node isn't installed (it's only for the tests)."""
    node = shutil.which('node')
    if not node:
        print('      (Node not installed: snapping arithmetic not run)')
        return
    import tempfile
    d = tempfile.mkdtemp()
    script = os.path.join(d, 'snap_test.js')
    with open(script, 'w', encoding='utf-8') as f:
        f.write(SNAP_JS_TEST)
    r = subprocess.run([node, script, os.path.join(WEB, 'snapmath.js')], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == 'ok', (r.stdout, r.stderr)


def _read(name):
    with open(os.path.join(WEB, name), encoding='utf-8') as f:
        return f.read()


def test_snap_wiring():
    """Snapping is wired where the moves happen and stays out of the way: scripts in order, the hooks in the drag and
    in G, 'land after a move' leaves a snapped thing where it snapped, V/E/T/O are taken only while moving, all off at
    first, and no name clashes with another script's."""
    html = _read('index.html')
    order = re.findall(r'<script src="/web/([\w/.]+)"', html)
    for a, b in (('handling.js', 'snapmath.js'), ('snapmath.js', 'snap.js'), ('snap.js', 'frame.js')):
        assert order.index(a) < order.index(b), order
    world, hand, snap = _read('world.js'), _read('handling.js'), _read('snap.js')
    assert 'if (W.snapStart) W.snapStart();' in world
    assert "W.mode === 'translate' && W.dragging && W.snapMove ? W.snapMove() : false" in world
    assert "W.dragAxis !== 'Z' && !snapped) landSelected()" in world and 'W.snapEnd()' in world
    assert "W.dragAxis !== 'Z' && !W.snapLast) landSelected()" in hand and 'if (W.snapEnd) W.snapEnd();' in hand
    # (G's key handler hands snap.js its keys before anything else of its own)
    grab = hand[hand.index("if (['x', 'y', 'z'].includes(k) && !e.ctrlKey) CK_HELD[k] = true;"):]
    assert grab.index('snapKey(e)') < grab.index('if (GRB.on)')
    # off at first (turned to the surface is how surface snapping behaves, not a snap of its own)
    defaults = re.search(r"const SN = Object.assign\((\{[^}]*\})", snap).group(1)
    assert defaults == '{surf: false, tilt: true, vert: false, edge: false, origin: false}', defaults
    key = snap[snap.index('function snapKey(e)'):snap.index("addEventListener('keyup'")]
    assert 'if (!snMoving()) return false;' in key and "snMoving() && (k === 't' || k === 'o')" in key
    # nobody else's names
    mine = set()
    for f in ('snap.js', 'snapmath.js'):
        mine |= set(re.findall(r'^(?:const|let|var|function)\s+([A-Za-z_$][\w$]*)', _read(f), re.M))
    for f in os.listdir(WEB):
        if f.endswith('.js') and f not in ('snap.js', 'snapmath.js'):
            theirs = set(re.findall(r'^(?:const|let|var|function|async function)\s+([A-Za-z_$][\w$]*)', _read(f), re.M))
            assert not (mine & theirs), (f, mine & theirs)
