// ---------- snapping while moving: onto vertices, edges and surfaces (a tester, 29 Nov 2026: "snap to verts, snap to
// ground, snap to the edge ... to rearrange objects easier to the landscape or to another bigger mesh like rocks or
// cliff"; after Blender) ----------
// While something is moved (the handles, or G), held keys snap it:
//   V      its nearest corner (or its origin: O) jumps to the nearest vertex of another mesh near the mouse
//   E      ... onto the nearest point of the nearest edge
//   Shift  it sticks to the surface under the mouse (ground, rocks, cliffs, walls), resting on it at its lowest
//          point and turned so its up is the surface's (T: kept upright, only raised or lowered)
// The toolbar's buttons keep each on without holding; View › Snapping and right-click have them too. All off at first.
// A move kept to an axis or plane stays on it. One Undo a move, Esc puts it back, as ever.
// Hooks: world.js gizmoStart → W.snapStart, gizmoFollow → W.snapMove (true: it placed the selection), the drag's end →
// W.snapEnd; W.snapLast says a snap placed it, so "land after a move" leaves it where it snapped.
const SN = Object.assign({surf: false, tilt: true, vert: false, edge: false, origin: false},
                         JSON.parse(localStorage.getItem('skyforge-snap3d') || '{}'));
function snSave(){ localStorage.setItem('skyforge-snap3d', JSON.stringify(SN)); }
const SNH = {v: false, e: false, shift: false};        // (held now)
const SN_PX = 12;                                       // how near the mouse a vertex or edge must be, in pixels
const SN_POINTS = 120000;                               // (the selection's own points read at most: a stride past it)
let SNX = null;                                         // (this move: what's moved, where from, what's near)

function snOn(){ return {vert: SN.vert || SNH.v, edge: SN.edge || SNH.e, surf: SN.surf || SNH.shift}; }
function snMoving(){ return !!(SNX && W.dragging && W.mode === 'translate'); }

// ---------- a move starts and ends ----------
W.snapStart = () => {
  SNX = null; W.snapLast = null;
  if (W.mode !== 'translate' || !W.sel.length) return;
  const t = W.sel.length > 1 ? W.pivot : W.sel[0];
  t.updateMatrixWorld(true);
  SNX = {t, q0: t.quaternion.clone(), base: null, pts: null, cands: null};
  if (SNH.e && W.keys) W.keys.e = false;               // (E held before the move: snapping, not flying up)
};
W.snapEnd = () => { SNX = null; W.snapLast = null; snShow(null); };

// what the selection is made of, from the moved thing's origin (read once, the first time a snap is wanted; until
// then it hasn't turned, so its points now are its points as it started)
function snPrepare(){
  if (SNX.pts) return;
  const t = SNX.t, o = t.position, v = new T.Vector3(), all = [];
  let total = 0;
  for (const g of W.sel){ g.updateMatrixWorld(true); g.traverse(m => { if (m.isMesh && m.geometry && m.geometry.attributes.position) total += m.geometry.attributes.position.count; }); }
  const step = Math.max(1, Math.ceil(total / SN_POINTS));
  for (const g of W.sel) g.traverse(m => {
    if (!m.isMesh || !m.geometry || !m.geometry.attributes.position) return;
    const p = m.geometry.attributes.position;
    for (let i = 0; i < p.count; i += step){ v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld).sub(o); all.push(v.x, v.y, v.z); }
  });
  if (!all.length) for (const g of W.sel){ const b = new T.Box3().setFromObject(g); if (!b.isEmpty()) for (const p of [b.min, b.max]) all.push(p.x - o.x, p.y - o.y, p.z - o.z); }
  if (!all.length) all.push(0, 0, 0);
  SNX.pts = new Float32Array(all);
  const q = SNX.q0, qi = q.clone().invert();
  const rot = (qq) => p => { const w = new T.Vector3(p[0], p[1], p[2]).applyQuaternion(qq); return [w.x, w.y, w.z]; };
  SNX.corners = SNAPMATH.corners(SNX.pts, rot(qi), rot(q));
  SNX.up0 = (() => { const u = new T.Vector3(0, 0, 1).applyQuaternion(q); return [u.x, u.y, u.z]; })();
  SNX.bottom = SNAPMATH.contact(SNX.pts, SNX.up0);
  const lb = SNAPMATH.box(SNAPMATH.corners(SNX.pts, rot(qi), p => p).flat());
  SNX.reach = Math.max(4, Math.min(400, 0.35 * Math.min(lb.max[0] - lb.min[0], lb.max[1] - lb.min[1])));
  SNX.top = SNAPMATH.box(SNX.pts).max[2];
  // everything else that can be snapped to: shown things and the ground, each with its box (looked at by the ray
  // first, so a move only ever reads the meshes near the mouse)
  const mine = new Set(W.sel), cands = [];
  for (const g of visibleGroups()){
    if (mine.has(g) || g.userData.thing.state === 'removed') continue;
    const b = new T.Box3().setFromObject(g); if (b.isEmpty()) continue;
    cands.push({o: g, box: b, sph: b.getBoundingSphere(new T.Sphere())});
  }
  for (const l of W.lands || []){ const b = new T.Box3().setFromObject(l); if (!b.isEmpty()) cands.push({o: l, box: b, sph: b.getBoundingSphere(new T.Sphere()), land: true}); }
  SNX.cands = cands;
}

// what the move is kept to: G's X / Y / Z (Shift: the other two), or the handle held
function snConstraint(){
  const vec = a => new T.Vector3(a === 'x' ? 1 : 0, a === 'y' ? 1 : 0, a === 'z' ? 1 : 0);
  const arr = v => [v.x, v.y, v.z];
  if (typeof GRB !== 'undefined' && GRB.on){
    const G = GRB.on;
    if (!G.axis) return {kind: 'free', ground: true};
    return G.others ? {kind: 'plane', n: arr(vec(G.axis))} : {kind: 'line', a: arr(vec(G.axis))};
  }
  const ax = W.gizmo.axis || 'XYZ';
  if (ax === 'XYZ' || ax === 'XYZE' || ax === 'E') return {kind: 'free'};
  const local = W.gizmo.space === 'local' && W.sel.length === 1;
  const v = a => { const x = vec(a); if (local) x.applyQuaternion(SNX.q0); return arr(x); };
  if (ax.length === 1) return {kind: 'line', a: v(ax.toLowerCase())};
  const missing = ['x', 'y', 'z'].find(a => !ax.toLowerCase().includes(a));
  return {kind: 'plane', n: v(missing), level: missing === 'z' && !local};
}

// ---------- the ray at the mouse, against only what's near it ----------
function snMouse(){ return SN.mouse || W.mouse; }
// the nearest hit along rc, among the candidates whose box the ray goes through, nearest box first
function snHit(rc, keep){
  const list = [], at = new T.Vector3(), o = rc.ray.origin;
  for (const c of SNX.cands){
    if (!rc.ray.intersectBox(c.box, at)) continue;
    const d = at.distanceTo(o); if (d > rc.far) continue;
    list.push([d, c]);
  }
  list.sort((a, b) => a[0] - b[0]);
  let best = null;
  for (const [d, c] of list){
    if (best && d > best.distance) break;
    for (const h of rc.intersectObject(c.o, true)){
      if (keep && !keep(h)) continue;
      if (!best || h.distance < best.distance) best = h;
      break;
    }
  }
  return best;
}
function snNormal(h, toward){
  const n = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : new T.Vector3(0, 0, 1);
  if (toward && n.dot(toward) > 0) n.negate();          // (meshes wind faces either way: the side we came from)
  return n;
}

// ---------- vertices and edges near the mouse ----------
function snProject(scr, pos, e, W2, H2){
  const a = pos.array, st = pos.itemSize || 3, n = pos.count, near = W.cam.near, il = pos.isInterleavedBufferAttribute;
  for (let i = 0; i < n; i++){
    let x, y, z;
    if (il){ x = pos.getX(i); y = pos.getY(i); z = pos.getZ(i); } else { const j = i * st; x = a[j]; y = a[j + 1]; z = a[j + 2]; }
    const w = e[3] * x + e[7] * y + e[11] * z + e[15], q = i * 3;
    if (w <= near){ scr[q + 2] = 0; continue; }
    scr[q] = ((e[0] * x + e[4] * y + e[8] * z + e[12]) / w + 1) / 2 * W2;
    scr[q + 1] = (1 - (e[1] * x + e[5] * y + e[9] * z + e[13]) / w) / 2 * H2;
    scr[q + 2] = w;
  }
}
function snPoint(m, want){
  const rc = ray(m), rect = W.ren.domElement.getBoundingClientRect();
  const mx = m.clientX - rect.left, my = m.clientY - rect.top, W2 = rect.width, H2 = rect.height;
  const o = rc.ray.origin, d = rc.ray.direction;
  const perPx = 2 * Math.tan(W.cam.fov * Math.PI / 360) / H2;        // (world units a pixel, a unit away)
  // (nothing hidden behind what the mouse is on: a vertex no deeper than that surface, give or take)
  const hit = snHit(rc), view = W.cam.matrixWorldInverse;
  const maxDepth = hit ? -hit.point.clone().applyMatrix4(view).z * 1.03 + 24 : Infinity;
  const maxRay = hit ? hit.distance * 1.03 + 24 : Infinity;
  // the things whose bounds pass within a few pixels of the mouse, in front of that surface, nearest first
  const near = [], c = new T.Vector3();
  const close = s => {                                  // (a sphere near the ray: how far along it, else -1)
    const t = c.copy(s.center).sub(o).dot(d);
    if (t < -s.radius || t - s.radius > maxRay) return -1;
    const off = c.copy(s.center).sub(o).addScaledVector(d, -t).length();
    return off <= s.radius + Math.max(t, 1) * perPx * SN_PX ? Math.max(0, t - s.radius) : -1;
  };
  for (const k of SNX.cands){ const t = close(k.sph); if (t >= 0) near.push([t, k]); }
  if (!near.length) return null;
  near.sort((a, b) => a[0] - b[0]);
  const pv = new T.Matrix4().multiplyMatrices(W.cam.projectionMatrix, view), M4 = new T.Matrix4(), ms = new T.Sphere();
  const sig = pv.elements.map(x => x.toFixed(5)).join() + W2 + 'x' + H2;
  SNX.proj = SNX.proj || new Map();
  let best = null, budget = 400000;
  for (const [, k] of near.slice(0, 24)){
    // (each mesh only when it too passes near; the ground's texture layers share one shape: read once)
    const meshes = [], seen = new Set();
    k.o.traverse(x => {
      if (!x.isMesh || !x.geometry || !x.geometry.attributes.position || seen.has(x.geometry)) return;
      seen.add(x.geometry);
      if (!x.geometry.boundingSphere) x.geometry.computeBoundingSphere();
      if (close(ms.copy(x.geometry.boundingSphere).applyMatrix4(x.matrixWorld)) >= 0) meshes.push(x);
    });
    for (const mesh of meshes){
      const pos = mesh.geometry.attributes.position, n = pos.count;
      if ((budget -= n) < 0) break;
      // (where its points fall on screen, kept for the move while the view stands still: the mouse mostly wanders
      // over the same few meshes)
      let got = SNX.proj.get(mesh);
      if (!got || got.view !== sig){
        if (SNX.proj.size > 400) SNX.proj.clear();
        got = {view: sig, scr: got && got.scr.length === n * 3 ? got.scr : new Float32Array(n * 3)};
        SNX.proj.set(mesh, got);
        snProject(got.scr, pos, M4.multiplyMatrices(pv, mesh.matrixWorld).elements, W2, H2);
      }
      const scr = got.scr;
      const world = i => new T.Vector3().fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
      if (want.vert){
        const i = SNAPMATH.nearestPoint(scr, n, mx, my, SN_PX, maxDepth);
        if (i >= 0){
          const dd = Math.hypot(scr[i * 3] - mx, scr[i * 3 + 1] - my);
          if (!best || best.kind !== 'vertex' || dd < best.px) best = {kind: 'vertex', px: dd, point: world(i)};
        }
      }
      if (want.edge && (!best || best.kind !== 'vertex')){
        const idx = mesh.geometry.index ? mesh.geometry.index.array : null;
        const ed = SNAPMATH.nearestEdge(scr, idx, n, mx, my, SN_PX, maxDepth);
        if (ed && (!best || ed.d < best.px)){
          const A = world(ed.a), B = world(ed.b);
          const p = SNAPMATH.raySegment([o.x, o.y, o.z], [d.x, d.y, d.z], [A.x, A.y, A.z], [B.x, B.y, B.z]);
          best = {kind: 'edge', px: ed.d, point: new T.Vector3(p[0], p[1], p[2]), seg: [A, B]};
        }
      }
    }
    if (budget < 0) break;
  }
  return best;
}

// ---------- the surface: under the mouse, or straight below while the move keeps to an axis ----------
function snSurface(con, base){
  const m = snMouse(); let h, from;
  const level = con.kind === 'line' ? Math.abs(con.a[2]) < 0.3 : con.kind === 'plane' ? Math.abs(con.n[2]) > 0.9 : true;
  if (!level) return null;                                       // (kept to up and down: nothing to follow)
  let follow = false;
  if ((con.kind === 'free' || con.level) && m){
    const rc = ray(m); rc.far = 60000;
    h = snHit(rc); from = rc.ray.direction.clone();
    // (the XY handle slides level: only floors and slopes, not walls; then straight down from where it is)
    if (h && con.level && snNormal(h, from).z < 0.35) h = null;
    follow = !!h;
  }
  if (!h){
    const b = SNX.bottom, start = new T.Vector3(base.x + b[0], base.y + b[1], base.z + SNX.top + 2);
    const rc = new T.Raycaster(start, new T.Vector3(0, 0, -1), 0, 20000);
    h = snHit(rc); from = new T.Vector3(0, 0, -1);
    if (!h) return null;
  }
  let n = snNormal(h, from);
  // the lie of the ground round it, by four rays a little way out each side (one triangle's slant set a rock
  // rocking as it crossed the next)
  const N = [n.x, n.y, n.z], P = h.point, r = SNX.reach;
  const u = new T.Vector3().crossVectors(n, Math.abs(n.z) < 0.9 ? new T.Vector3(0, 0, 1) : new T.Vector3(1, 0, 0)).normalize();
  const v = new T.Vector3().crossVectors(n, u);
  const pts = [0, 1, 2, 3].map(i => {
    const a = i * Math.PI / 2, s = P.clone().addScaledVector(u, Math.cos(a) * r).addScaledVector(v, Math.sin(a) * r).addScaledVector(n, r + 48);
    const hh = snHit(new T.Raycaster(s, n.clone().negate(), 0, 2 * r + 160));
    return hh ? [hh.point.x, hh.point.y, hh.point.z] : null;
  });
  const fit = SNAPMATH.fitNormal(N, pts), lvl = SNAPMATH.restLevel(fit, pts.concat([[P.x, P.y, P.z]]));
  n = new T.Vector3(fit[0], fit[1], fit[2]);
  const rest = P.clone().addScaledVector(n, lvl - n.dot(P));
  return {point: rest, n, hit: P, follow};
}

// ---------- each step of the move ----------
W.snapMove = () => {
  if (!SNX || W.mode !== 'translate') return false;
  const t = SNX.t;
  t.quaternion.copy(SNX.q0);
  SNX.base = t.position.clone(); SNX.stepped = true;
  const want = snOn();
  if (!want.vert && !want.edge && !want.surf){ W.snapLast = null; snShow(null); return false; }
  snPrepare();
  const con = snConstraint(), m = snMouse();
  // vertices and edges first (a held V or E means that spot), then the surface
  const p = (want.vert || want.edge) && m ? snPoint(m, want) : null;
  if (p){
    let from = SNX.base.clone();
    if (!SN.origin){
      let bd = Infinity;
      for (const c of SNX.corners){ const w = SNX.base.clone().add(new T.Vector3(c[0], c[1], c[2])), dd = w.distanceToSquared(p.point); if (dd < bd){ bd = dd; from = w; } }
    }
    const d = SNAPMATH.keep([p.point.x - from.x, p.point.y - from.y, p.point.z - from.z], con);
    t.position.add(new T.Vector3(d[0], d[1], d[2]));
    W.snapLast = p.kind;
    snShow(p.point, p.kind === 'vertex' ? (SN.origin ? 'Origin to vertex' : 'Vertex') : (SN.origin ? 'Origin to edge' : 'Edge'), p.seg);
    return true;
  }
  if (want.surf){
    const s = snSurface(con, SNX.base);
    if (s){
      const up0 = new T.Vector3(SNX.up0[0], SNX.up0[1], SNX.up0[2]);
      const R = SN.tilt ? new T.Quaternion().setFromUnitVectors(up0, s.n) : new T.Quaternion();
      const c = SN.tilt ? SNX.bottom : SNAPMATH.contact(SNX.pts, [s.n.x, s.n.y, s.n.z]);
      const off = new T.Vector3(c[0], c[1], c[2]).applyQuaternion(R);
      const to = s.point.clone().sub(off);
      // (kept to an axis, or nothing under the mouse to follow: across as moved, up or down onto what's below)
      if (!s.follow){ to.x = SNX.base.x; to.y = SNX.base.y; }
      t.position.copy(to);
      t.quaternion.copy(R).multiply(SNX.q0);
      W.snapLast = 'surface';
      snShow(s.hit, SN.tilt ? 'Surface' : 'Surface, upright', null, s.n);
      return true;
    }
  }
  // (snapping asked for, nothing to snap to here: it moves as it would, and pieces don't line up meanwhile)
  W.snapLast = null; snShow(null);
  return true;
};

// ---------- the mark at the spot it snaps to ----------
const SNV = {ring: null, line: null};
function snShow(p, label, seg, normal){
  if (!SNV.ring && W.box){
    SNV.ring = document.createElement('div'); SNV.ring.className = 'sn-ring';
    SNV.ring.innerHTML = '<i></i><span></span>';
    W.box.appendChild(SNV.ring);
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute([0, 0, 0, 0, 0, 0], 3));
    SNV.line = new T.LineSegments(g, new T.LineBasicMaterial({color: 0xf0cd87, depthTest: false, transparent: true}));
    SNV.line.renderOrder = 999; SNV.line.frustumCulled = false; SNV.line.visible = false; SNV.line.raycast = () => {};
    W.scene.add(SNV.line);
  }
  if (!SNV.ring) return;
  if (!p){ SNV.ring.style.display = 'none'; SNV.line.visible = false; return; }
  W.cam.updateMatrixWorld(); const v = p.clone().project(W.cam);
  if (v.z > 1){ SNV.ring.style.display = 'none'; SNV.line.visible = false; return; }
  const r = W.box.getBoundingClientRect(), cv = W.ren.domElement.getBoundingClientRect();
  SNV.ring.style.display = 'block';
  SNV.ring.style.left = (cv.left - r.left + (v.x + 1) / 2 * cv.width) + 'px';
  SNV.ring.style.top = (cv.top - r.top + (1 - v.y) / 2 * cv.height) + 'px';
  SNV.ring.classList.toggle('vertex', /ertex/.test(label));
  SNV.ring.querySelector('span').textContent = label;
  const a = SNV.line.geometry.attributes.position;
  if (seg){ a.setXYZ(0, seg[0].x, seg[0].y, seg[0].z); a.setXYZ(1, seg[1].x, seg[1].y, seg[1].z); }
  else if (normal){ const e = p.clone().addScaledVector(normal, 48); a.setXYZ(0, p.x, p.y, p.z); a.setXYZ(1, e.x, e.y, e.z); }
  a.needsUpdate = true; SNV.line.geometry.computeBoundingSphere();
  SNV.line.visible = !!(seg || normal);
}

// ---------- again, without the mouse moving: a key pressed or let go ----------
function snRedo(){
  if (!snMoving()) return;
  if (typeof GRB !== 'undefined' && GRB.on){ grbUpdate(); return; }
  if (SNX.base){ SNX.t.position.copy(SNX.base); SNX.t.quaternion.copy(SNX.q0); SNX.t.updateMatrixWorld(true); }
  gizmoFollow();
}
// keys while moving: called first by handling.js's keys (true: it was ours)
function snapKey(e){
  if (e.ctrlKey || e.metaKey || e.altKey) return false;
  const k = (e.key || '').toLowerCase();
  if (e.key === 'Shift'){ if (!SNH.shift){ SNH.shift = true; snRedo(); } return false; }
  if (k === 'v' || k === 'e'){
    const was = SNH[k]; SNH[k] = true;
    if (!snMoving()) return false;
    if (!was) snRedo();
    return true;
  }
  if (snMoving() && (k === 't' || k === 'o')){
    if (!e.repeat){
      if (k === 't'){ SN.tilt = !SN.tilt; toast(SN.tilt ? 'Turned to the surface' : 'Kept upright on the surface'); }
      else { SN.origin = !SN.origin; toast(SN.origin ? 'The origin snaps' : 'The nearest corner snaps'); }
      snSave(); snSync(); snRedo();
    }
    return true;
  }
  return false;
}
addEventListener('keyup', e => {
  const k = (e.key || '').toLowerCase();
  if (e.key === 'Shift'){ SNH.shift = false; snRedo(); }
  if ((k === 'v' || k === 'e') && SNH[k]){ SNH[k] = false; snRedo(); }
}, true);
addEventListener('blur', () => { SNH.v = SNH.e = SNH.shift = false; });
// (heard before the handles: they're put back where the mouse alone would have them, so they work out the next step
// from there, not from where the last snap jumped)
addEventListener('pointermove', e => {
  SN.mouse = {clientX: e.clientX, clientY: e.clientY};
  if (SNH.shift !== e.shiftKey){ SNH.shift = e.shiftKey; }
  if (SNX && SNX.base && W.dragging && !W.grabbing && W.gizmo && W.gizmo.dragging){
    const t = SNX.t;
    SNX.held = {p: t.position.clone(), q: t.quaternion.clone()}; SNX.stepped = false;
    t.position.copy(SNX.base); t.quaternion.copy(SNX.q0); t.updateMatrixWorld(true); W.gizmo.updateMatrixWorld();
  }
}, true);
// (and if the handles made nothing of that move, it's left where it had snapped)
addEventListener('pointermove', () => {
  if (!SNX || !SNX.held) return;
  if (!SNX.stepped){ SNX.t.position.copy(SNX.held.p); SNX.t.quaternion.copy(SNX.held.q); SNX.t.updateMatrixWorld(true); }
  SNX.held = null;
});

// ---------- switches: the toolbar, View › Snapping, right-click, Shift+Tab ----------
Object.assign(ICONS, {
  snapsurf: 'M2 21L22 12 M10 16.9L15.5 14.4 13 9 7.6 11.4z',
  snaptilt: 'M2 21L22 12 M12 16.5L8.8 9 M8.8 9L8 12.2 M8.8 9L11.6 10.6',
  snapvert: 'M4 19L12 14 20 19 M12 14V4 M9.5 14a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0',
  snapedge: 'M3 19L21 5 M9.5 12a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0',
});
const SN_TOGGLES = [
  ['surf', 't-sn-surf', 'snapsurf', 'Snap to surfaces', 'Snap to surfaces (hold Shift while moving; Shift+Tab keeps it on): it sticks to the ground, rocks, cliffs or walls under the mouse, resting on them'],
  ['tilt', 't-sn-tilt', 'snaptilt', 'Turn to the surface', 'Turn to the surface (T while moving): its up follows the slope or the wall; off, it stays upright and only rises or sinks'],
  ['vert', 't-sn-vert', 'snapvert', 'Snap to vertices', 'Snap to vertices (hold V while moving): its nearest corner jumps to the nearest vertex of another mesh near the mouse'],
  ['edge', 't-sn-edge', 'snapedge', 'Snap to edges', 'Snap to edges (hold E while moving): its nearest corner goes onto the nearest edge near the mouse'],
];
function snToggle(k){
  SN[k] = !SN[k]; snSave(); snSync();
  const say = {surf: ['Moved things stick to surfaces', 'Surface snapping off (Shift while moving still snaps)'],
    tilt: ['Things turn to the surface they stick to', 'Things stay upright on surfaces'],
    vert: ['Moved things snap to vertices', 'Vertex snapping off (V while moving still snaps)'],
    edge: ['Moved things snap to edges', 'Edge snapping off (E while moving still snaps)'],
    origin: ['The origin snaps to vertices and edges', 'The nearest corner snaps to vertices and edges']}[k];
  toast(SN[k] ? say[0] : say[1]);
  snRedo();
}
function snSync(){ for (const [k, id] of SN_TOGGLES){ const b = $(id); if (b) b.classList.toggle('on', !!SN[k]); } }
(() => {
  // (last of the editing groups, just before the view's own: on a narrow bar it goes into ⋯ before Drop, Duplicate and
  // Delete do; the held keys work either way)
  const before = $('t-map') && $('t-map').closest('.tgrp');
  const grp = document.createElement('div'); grp.className = 'tgrp'; grp.id = 'tg-snap';
  grp.innerHTML = SN_TOGGLES.map(([k, id, ic, , tip]) => `<button class="tb" id="${id}" title="${esc(tip)}">${icon(ic)}</button>`).join('');
  if (before) before.before(grp); else $('toolbar').appendChild(grp);
  for (const [k, id] of SN_TOGGLES) $(id).onclick = () => snToggle(k);
  snSync();
  const st = document.createElement('style');
  st.textContent = '.sn-ring{position:absolute;display:none;width:0;height:0;pointer-events:none;z-index:4}' +
    '.sn-ring i{position:absolute;left:-8px;top:-8px;width:16px;height:16px;box-sizing:border-box;border:2px solid #f0cd87;border-radius:50%;box-shadow:0 0 0 1px #0008}' +
    '.sn-ring.vertex i{border-radius:2px;transform:rotate(45deg)}' +
    '.sn-ring span{position:absolute;left:12px;top:-22px;white-space:nowrap;font-size:11.5px;padding:1px 6px;border-radius:3px;background:#000a;color:#f0cd87}';
  document.head.appendChild(st);
})();
// (keys: what does it while moving; Shift+Tab switches surfaces on and off any time)
function snEntries(){
  const E = SN_TOGGLES.map(([k, , ic, label]) => ({k, label, icon: ic, run: () => snToggle(k),
    key: {surf: 'Shift+Tab', tilt: 'T', vert: 'Hold V', edge: 'Hold E'}[k]}));
  E.push({k: 'origin', label: 'Snap the origin, not a corner', icon: 'focus', key: 'O', run: () => snToggle('origin')});
  return E;
}
(() => {
  const view = MENUS.find(m => m[0] === 'View');
  if (view){
    const at = view[1].findIndex(x => x && x.label === 'Mouse');
    view[1].splice(at >= 0 ? at + 1 : view[1].length, 0, {label: 'Snapping', sub: () => snEntries().map(x => ({label: x.label, key: x.key, checked: () => !!SN[x.k], run: x.run}))
      .concat([{sep: true}, {label: 'Snap moves to the grid', checked: () => !!SNAPS.grid, run: () => $('t-grid').click()},
        {label: 'Snap turns', checked: () => !!SNAPS.angle, run: () => $('t-angle').click()},
        {label: 'Snap scale', checked: () => !!SNAPS.scale, run: () => { SNAPS.scale = !SNAPS.scale; snapToggles(); }},
        {label: 'Line up with pieces', checked: () => !!SNAPS.pieces, run: () => $('t-pieces').click()}])});
  }
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    for (const x of snEntries()) E.push({label: x.label, icon: x.icon, key: x.key, checked: !!SN[x.k], run: x.run, group: 'Transform'});
    return E;
  };
  const sheet = KEY_SHEET.find(g => g[0] === 'Selecting and moving');
  if (sheet) sheet[1].push(['V / E, held while moving', 'Snap to a vertex / an edge near the mouse (O: the origin, not a corner)'],
    ['Shift, held while moving', 'Stick to the surface under the mouse (T: turned to it or upright)'], ['Shift+Tab', 'Snap to surfaces on or off']);
})();
addEventListener('keydown', e => {
  if (typing(e) || document.querySelector('.dlg-back') || CM.el || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === 'Tab' && e.shiftKey && GRB.over){ e.preventDefault(); snToggle('surf'); }
});
// the keys while moving, in G's hint
function snapHintKeys(){ return ' · <kbd>V</kbd><kbd>E</kbd><kbd>Shift</kbd> snap'; }
