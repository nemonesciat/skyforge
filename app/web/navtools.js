// ---------- The Creation Kit's NavMesh menu and navmesh-mode keys (3 Dec 2026, CK parity) ----------
// While editing (Shift+N), with points (V): a click picks a corner, Shift+click adds, Ctrl+click takes away (a drag
// still moves one). Then, as the CK's A / Q / S / F, but on keys that leave W A S D Q E flying:
//   M  make a triangle on three picked points            J  join (merge) the picked points into one
//   X  swap the edge between two picked triangles        End  drop the picked points (or picked triangles' corners)
// NavMesh menu: Find cover edges and Clear cover (the picked triangles, else the whole navmesh: cover worked out from
// what stands beside each open edge, as generation does), Remove cell navmesh, Select triangle by number…, Pathing
// test (a click where it starts, a click where it ends: the way across the shown navmeshes, as people would take it;
// also Ctrl+right-click with the navmesh shown, from the picked triangle, as the CK's "walk the dog"). Each edit is
// one Undo on the server (navserve.navmesh_edit). Not done: Move Selection to Separate NavMesh (Skyforge keeps a
// cell's navmesh as one, as half the game's cells are).
const NT = {pts: new Set(), ptsCell: null, ptsObj: null, path: null, pathOn: false, from: null,
            large: localStorage.getItem('skyforge-path-large') === '1', rdown: null};

// ---------- picked points ----------
function ntVert(cell, vi){
  for (const nm of NAV.views.get(cell) || []){
    const n = nm.verts.length / 3;
    if (vi >= nm.voff && vi < nm.voff + n){ const i = vi - nm.voff; return [nm.verts[i * 3], nm.verts[i * 3 + 1], nm.verts[i * 3 + 2]]; }
  }
  return null;
}
function ntPtsDraw(){
  if (NT.ptsObj){ W.scene.remove(NT.ptsObj); NT.ptsObj.geometry.dispose(); NT.ptsObj.material.dispose(); NT.ptsObj = null; }
  if (!NT.pts.size || !NT.ptsCell) return;
  const pos = [];
  for (const vi of NT.pts){ const p = ntVert(NT.ptsCell, vi); if (p) pos.push(p[0], p[1], p[2] + 9); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  NT.ptsObj = new THREE.Points(g, new THREE.PointsMaterial({color: 0xffd27a, size: 10, sizeAttenuation: false, depthTest: false}));
  NT.ptsObj.renderOrder = 9; W.scene.add(NT.ptsObj);
}
function ntPick(cell, vi, add, take){
  if (cell !== NT.ptsCell){ NT.pts.clear(); NT.ptsCell = cell; }
  if (take) NT.pts.delete(vi);
  else if (add){ if (NT.pts.has(vi)) NT.pts.delete(vi); else NT.pts.add(vi); }
  else { NT.pts.clear(); NT.pts.add(vi); }
  ntPtsDraw(); navCard();
}
function ntClearPts(){ NT.pts.clear(); NT.ptsCell = null; ntPtsDraw(); }
{
  // (a click on a corner without moving it picks it; Shift adds, Ctrl takes away)
  const _down = NAV_TOOL.down, _up = NAV_TOOL.up;
  NAV_TOOL.down = function(e){
    if (NT.pathOn) return ntPathClick(e);
    const r = _down.apply(this, arguments);
    if (NAV.drag && NAV.drag.kind === 'point'){ NAV.drag.add = e.shiftKey; NAV.drag.take = e.ctrlKey || e.metaKey; }
    return r;
  };
  NAV_TOOL.up = function(e){
    const d = NAV.drag;
    if (NT.pathOn){ NAV.drag = null; return; }
    if (d && d.kind === 'point' && !d.moved){ NAV.drag = null; navMarker(null); ntPick(d.cell, d.vi, d.add, d.take); return; }
    return _up.apply(this, arguments);
  };
}

// ---------- edits ----------
async function ntEdit(op, extra, cell, keepPts){
  cell = cell || NT.ptsCell || NAV.selCell || navCellUnderCamera() || S.openCell;
  if (!cell) return toast('Open a place first');
  const r = await post('/api/navmesh/edit', Object.assign({cell, op, tris: cell === NAV.selCell ? [...NAV.sel] : []}, extra || {}));
  if (r.error) return fail(r.error);
  if (r.edits) showEdits(r.edits);
  navShow();
  navPut(cell, r.navmeshes || (r.navmesh ? [r.navmesh] : []));
  if (!keepPts) ntClearPts(); else ntPtsDraw();
  if (op === 'swap' || op === 'remove' || op === 'merge' || op === 'separate') navSelect([], null); else { navHighlight(); navCard(); }
  toast(r.label, 'ok');
  return r;
}
function ntMake(){
  if (NT.pts.size !== 3) return toast('Pick three points first: V, then click one and Shift+click two more');
  ntEdit('make', {points: [...NT.pts]}, NT.ptsCell, true);
}
function ntMerge(){
  if (NT.pts.size < 2) return toast('Pick two or more points first: V, then Shift+click each');
  ntEdit('merge', {points: [...NT.pts]}, NT.ptsCell);
}
function ntSwap(){
  if (NAV.sel.size !== 2) return toast('Pick the two triangles either side of the edge first (T, click one, Shift+click the other)');
  ntEdit('swap', {}, NAV.selCell);
}
function ntDrop(){
  let pts = [...NT.pts], cell = NT.ptsCell;
  if (!pts.length && NAV.sel.size){
    cell = NAV.selCell;
    pts = [...new Set([...NAV.sel].flatMap(ti => { const x = navTri(cell, ti); return x ? x.corners.map(c => c.vi) : []; }))];
  }
  if (!pts.length) return toast('Pick points (V) or triangles (T) first');
  ntEdit('drop', {points: pts}, cell, true);
}
function ntCover(find){
  const cell = NAV.selCell || navCellUnderCamera() || S.openCell;
  if (!cell) return toast('Open a place first');
  return busy(find ? 'Finding cover along the navmesh\'s open edges' : 'Clearing cover', () => ntEdit(find ? 'findcover' : 'clearcover', {}, cell, true));
}
// (NavMesh › Finalize cell navmeshes, the CK's: door triangles tied to where the doors stand now; doors with no navmesh
// by them listed, a row flies there. Links to the navmeshes round it are made at Save)
async function ntFinalize(){
  const cell = NAV.selCell || navCellUnderCamera() || S.openCell;
  if (!cell) return toast('Open a place first');
  const r = await busy('Finalizing this cell\'s navmesh', () => post('/api/navmesh/finalize', {cell}));
  if (!r || r.error) return r && fail(r.error);
  if (r.edits) showEdits(r.edits);
  if (r.navmesh){ navShow(); navPut(cell, r.navmeshes || [r.navmesh]); navHighlight(); navCard(); }
  const doors = r.doors + ' door' + (r.doors === 1 ? '' : 's');
  if (!r.missing.length) return toast(r.changed ? 'Finalized: ' + doors + ' tied to the navmesh (one Undo)' : 'Already finalized: ' + doors + ' tied to the navmesh', 'ok');
  const box = document.createElement('div');
  box.innerHTML = `<p class="note">${esc(doors)} tied to the navmesh${r.changed ? ' (one Undo)' : ''}. These doors have no navmesh by them, so people can't walk to them: ` +
    `move the door onto the navmesh or make the navmesh reach it, then Finalize again.</p><div class="list">` +
    r.missing.map((m, i) => `<div class="row" data-i="${i}" title="Go there and select it">${esc(m.name)} <em>${m.at.map(v => Math.round(v)).join(', ')}</em></div>`).join('') + '</div>';
  for (const row of box.querySelectorAll('.row')) row.onclick = () => {
    const k = r.missing[+row.dataset.i].key;
    const shut = row.closest('.dlg') && row.closest('.dlg').querySelector('.dlg-f button'); if (shut) shut.click();
    if (W.byKey.has(k)){ select([k]); focusSel(); } else if (typeof loadSelCell === 'function'){ LCELL.last = k; loadSelCell(); }
  };
  dialog({title: 'Finalize navmesh', body: box, buttons: [['Close', null, true]]});
}
// (the CK's Move Selection To Separate NavMesh: the picked triangles become a navmesh of their own in the cell, joined
// to the rest at Save; one Undo. Mods often keep what they add apart, so they touch less of the game's navmesh)
function ntSeparate(){
  if (!NAV.selCell || !NAV.sel.size) return toast('Pick the triangles to move first (Edit navmesh, T, click or drag a box)');
  return ntEdit('separate', {}, NAV.selCell);
}
async function ntRemove(){
  const cell = navCellUnderCamera() || S.openCell;
  if (!cell) return toast('Open a place first');
  const yes = await ask('Remove this cell\'s navmesh?', 'People won\'t walk here until it\'s made again. An unsaved navmesh is dropped; the game\'s ' +
    'is replaced by one sunk out of the way (deleting it would break the navmeshes and doors that point at it). Undo brings it back.', 'Remove');
  if (yes) ntEdit('remove', {}, cell);
}
async function ntByNumber(){
  const cell = NAV.selCell || navCellUnderCamera() || S.openCell;
  if (!cell) return toast('Open a place first');
  navShow(); navSync();
  for (let k = 0; k < 40 && !NAV.views.get(cell); k++) await new Promise(r => setTimeout(r, 100));
  const total = (NAV.views.get(cell) || []).reduce((n, nm) => n + nm.tris.length, 0);
  if (!total) return toast('This cell has no navmesh');
  const v = await askText('Select triangle by number', 'Triangle (0 to ' + (total - 1) + ')', '', 'Numbered as Check navmesh and the Creation Kit number them: the cell\'s navmeshes one after another.');
  if (v === null || v === undefined) return;
  const n = parseInt(v, 10);
  if (!(n >= 0 && n < total)) return toast('No triangle ' + v + ' here (0 to ' + (total - 1) + ')', 'warn');
  if (!NAV.edit) navEditOn();
  NAV.pick = 'tris';
  navSelect([n], cell);
  const x = navTri(cell, n);
  if (x){
    const c = x.corners.reduce((a, k) => [a[0] + k.p[0] / 3, a[1] + k.p[1] / 3, a[2] + k.p[2] / 3], [0, 0, 0]);
    W.pitch = -0.95; W.cam.position.set(c[0], c[1], c[2]).addScaledVector(dir(), -260);
  }
}

// ---------- the pathing test: the way across the shown navmeshes ----------
// (triangles joined where they share an edge, across navmeshes too, by where the edge's ends are; A* from the
// triangle under the start to the one under the end, then the corridor pulled straight (the funnel))
function ntGraph(){
  const nodes = [], byEdge = new Map(), at = new Map();
  const key = p => Math.round(p[0] / 4) + ',' + Math.round(p[1] / 4) + ',' + Math.round(p[2] / 8);
  for (const [cell, list] of NAV.views) for (const nm of list){
    const P = i => [nm.verts[i * 3], nm.verts[i * 3 + 1], nm.verts[i * 3 + 2]];
    nm.tris.forEach((t, ti) => {
      if (t[3] & 0x0008 || P(t[0])[2] < -20000) return;
      const ps = [P(t[0]), P(t[1]), P(t[2])], id = nodes.length;
      nodes.push({ps, c: [0, 1, 2].map(k => (ps[0][k] + ps[1][k] + ps[2][k]) / 3), nb: [], nolarge: !!(t[3] & 0x0010)});
      at.set(cell + '|' + (ti + nm.toff), id);
      for (let k = 0; k < 3; k++){
        const a = key(ps[k]), b = key(ps[(k + 1) % 3]), ek = a < b ? a + '|' + b : b + '|' + a;
        if (!byEdge.has(ek)) byEdge.set(ek, []);
        byEdge.get(ek).push([id, ps[k], ps[(k + 1) % 3]]);
      }
    });
  }
  for (const list of byEdge.values()) for (const [i, p, q] of list) for (const [j] of list) if (i !== j) nodes[i].nb.push([j, p, q]);
  return {nodes, at};
}
function ntRoute(G, s, t){
  const d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  const g = new Map([[s, 0]]), from = new Map(), open = [[d(G.nodes[s].c, G.nodes[t].c), s]], done = new Set();
  while (open.length){
    let bi = 0; for (let i = 1; i < open.length; i++) if (open[i][0] < open[bi][0]) bi = i;
    const [, u] = open.splice(bi, 1)[0];
    if (u === t) break;
    if (done.has(u)) continue;
    done.add(u);
    for (const [v, p, q] of G.nodes[u].nb){
      if (NT.large && G.nodes[v].nolarge) continue;     // (a large creature's walk: not where they're barred)
      const m = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2];
      const c = g.get(u) + d(G.nodes[u].c, m) + d(m, G.nodes[v].c);
      if (!g.has(v) || c < g.get(v)){ g.set(v, c); from.set(v, [u, p, q]); open.push([c + d(G.nodes[v].c, G.nodes[t].c), v]); }
    }
  }
  if (s !== t && !from.has(t)) return null;
  const portals = [];
  for (let v = t; v !== s; ){ const [u, p, q] = from.get(v); portals.unshift([u, v, p, q]); v = u; }
  return portals;
}
// (the funnel: the shortest line through the shared edges, in plan; heights along the edges it passes)
function ntFunnel(A, B, G, portals){
  // (Mikko Mononen's "simple stupid funnel": triarea2 > 0 when c is to the right of a -> b, seen from above)
  const tri2 = (a, b, c) => (c[0] - a[0]) * (b[1] - a[1]) - (b[0] - a[0]) * (c[1] - a[1]);
  const same = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < 0.01;
  const L = [A], R = [A];
  for (const [u, , p, q] of portals){
    const c = G.nodes[u].c;
    // (going from u's middle through the edge: p on the right when q lies anticlockwise of it)
    const cr = (p[0] - c[0]) * (q[1] - c[1]) - (p[1] - c[1]) * (q[0] - c[0]);
    if (cr > 0){ R.push(p); L.push(q); } else { R.push(q); L.push(p); }
  }
  L.push(B); R.push(B);
  const out = [A];
  let apex = A, left = L[0], right = R[0], ai = 0, li = 0, ri = 0;
  for (let i = 1; i < L.length; i++){
    const l = L[i], r = R[i];
    if (tri2(apex, right, r) <= 0){
      if (same(apex, right) || tri2(apex, left, r) > 0){ right = r; ri = i; }
      else { out.push(left); apex = left; ai = li; left = right = apex; li = ri = ai; i = ai; continue; }
    }
    if (tri2(apex, left, l) >= 0){
      if (same(apex, left) || tri2(apex, right, l) < 0){ left = l; li = i; }
      else { out.push(right); apex = right; ai = ri; left = right = apex; li = ri = ai; i = ai; continue; }
    }
  }
  if (!same(out[out.length - 1], B)) out.push(B);
  return out.filter((p, i) => !i || !same(p, out[i - 1]) || Math.abs(p[2] - out[i - 1][2]) > 1);
}
function ntPathDraw(pts){
  if (NT.path){ W.scene.remove(NT.path); NT.path.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); NT.path = null; }
  if (!pts) return;
  const T = THREE, g = new T.Group();
  const lg = new T.BufferGeometry().setFromPoints(pts.map(p => new T.Vector3(p[0], p[1], p[2] + 14)));
  const line = new T.Line(lg, new T.LineBasicMaterial({color: 0xffc04a, depthTest: false, transparent: true}));
  line.renderOrder = 30; g.add(line);
  const ends = new T.BufferGeometry().setFromPoints([pts[0], pts[pts.length - 1]].map(p => new T.Vector3(p[0], p[1], p[2] + 14)));
  const dots = new T.Points(ends, new T.PointsMaterial({color: 0xffe2a0, size: 12, sizeAttenuation: false, depthTest: false}));
  dots.renderOrder = 31; g.add(dots);
  NT.path = g; W.scene.add(g);
}
function ntPathFind(a, b){
  const G = ntGraph();
  const s = G.at.get(a.cell + '|' + a.tri), t = G.at.get(b.cell + '|' + b.tri);
  if (s === undefined || t === undefined) return toast('Start and end on the navmesh (green)', 'warn');
  const portals = ntRoute(G, s, t);
  if (!portals){ ntPathDraw([a.p, b.p]); NT.path.children[0].material.color.set(0xff5050); return toast('No way there on the navmesh: people couldn\'t walk it', 'warn', 6000); }
  const pts = ntFunnel(a.p, b.p, G, portals);
  let len = 0; for (let i = 1; i < pts.length; i++) len += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1], pts[i][2] - pts[i - 1][2]);
  ntPathDraw(pts);
  toast(`The way there: ${Math.round(len).toLocaleString()} units through ${portals.length + 1} triangles`, 'ok', 6000);
}
function ntPathClick(e){
  if (e.button !== 0 && e.button !== 2) return false;
  const h = navHit(e);
  if (!h) return true;
  const here = {cell: h.cell, tri: h.tri, p: [h.point.x, h.point.y, h.point.z]};
  if (!NT.from){ NT.from = here; ntPathDraw([here.p, here.p]); toast('Start set: now click where the way ends', 'info'); }
  else { ntPathFind(NT.from, here); NT.from = null; }
  return true;
}
function ntPathToggle(on){
  NT.pathOn = on === undefined ? !NT.pathOn : !!on;
  NT.from = null;
  if (NT.pathOn){
    navShow(); navSync();
    if (!NAV.edit) navEditOn();
    toast('Pathing test: click where the way starts, then where it ends (Esc stops)', 'info', 6000);
  } else ntPathDraw(null);
  navCard();
}

// ---------- the navmesh card's extra row, keys, menu ----------
{
  const _card = navCard;
  navCard = function(){
    const r = _card.apply(this, arguments);
    const box = NAV.card;
    if (!box || !NAV.edit) return r;
    const row = document.createElement('div');
    row.className = 'nv-g';
    const b = (k, label, tip, dis, on) => `<button data-nt="${k}" class="${on ? 'on' : ''}" title="${esc(tip)}"${dis ? ' disabled' : ''}>${label}</button>`;
    row.innerHTML = b('make', 'Make', 'A triangle on the three picked points (M; the Creation Kit\'s A)', NT.pts.size !== 3) +
      b('merge', 'Join', 'The picked points made one (J; the Creation Kit\'s Q)', NT.pts.size < 2) +
      b('swap', 'Swap', 'Turn the edge between the two picked triangles (X; the Creation Kit\'s S)', NAV.sel.size !== 2) +
      b('drop', 'Drop', 'The picked points (or picked triangles\' corners) down onto what\'s under them (End; the Creation Kit\'s F)', !NT.pts.size && !NAV.sel.size) +
      b('findcover', 'Find cover', 'Cover along open edges at the foot of walls: the picked triangles, else the whole navmesh') +
      b('clearcover', 'No cover', 'Cover taken off the picked triangles, else the whole navmesh') +
      b('path', 'Path test', 'Click (or right-click, as the Creation Kit) a start, then an end: the way people would walk. Ctrl+right-click goes from the picked triangle', false, NT.pathOn) +
      b('large', 'Large', 'The pathing test as a large creature walks: never over triangles marked No large creatures', false, NT.large) +
      b('num', 'Number…', 'Select a triangle by its number') +
      b('separate', 'Separate', 'The picked triangles moved to a navmesh of their own (the Creation Kit’s Move Selection To Separate NavMesh); joined to the rest at Save', !NAV.sel.size);
    const note = box.querySelector('.note');
    box.insertBefore(row, note);
    if (NT.pts.size){
      const n = document.createElement('div'); n.className = 'nv-n';
      n.textContent = NT.pts.size + ' point' + (NT.pts.size === 1 ? '' : 's') + ' picked';
      box.insertBefore(n, row);
    }
    return r;
  };
  addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-nt]'); if (!b || b.disabled) return;
    ({make: ntMake, merge: ntMerge, swap: ntSwap, drop: ntDrop, findcover: () => ntCover(true), clearcover: () => ntCover(false),
      path: () => ntPathToggle(), num: ntByNumber, separate: ntSeparate,
      large: () => { NT.large = !NT.large; localStorage.setItem('skyforge-path-large', NT.large ? '1' : '0'); navCard(); toast(NT.large ? 'Pathing test: as a large creature' : 'Pathing test: as a person'); }})[b.dataset.nt]();
  });
  addEventListener('keydown', e => {
    if (!NAV.edit || typing(e) || document.querySelector('.dlg-back') || e.ctrlKey || e.altKey || e.metaKey) return;
    if (e.key === 'Escape' && (NT.pathOn || NT.pts.size)){ e.stopImmediatePropagation(); if (NT.pathOn) ntPathToggle(false); else { ntClearPts(); navCard(); } return; }
    if (e.key === 'End'){ e.preventDefault(); e.stopImmediatePropagation(); ntDrop(); return; }
    if (e.shiftKey) return;
    const run = {m: ntMake, j: ntMerge, x: ntSwap}[(e.key || '').toLowerCase()];
    if (run){ e.preventDefault(); e.stopImmediatePropagation(); run(); }
  }, true);
  // (in the pathing test a right-click (not a right-drag, which looks round) sets the start or the end, as the CK's)
  addEventListener('pointerdown', e => { if (e.button === 2) NT.rdown = [e.clientX, e.clientY]; }, true);
  addEventListener('contextmenu', e => {
    if (!NT.pathOn || !W.ren || e.target !== W.ren.domElement || e.ctrlKey) return;
    e.preventDefault(); e.stopImmediatePropagation();
    if (NT.rdown && Math.hypot(e.clientX - NT.rdown[0], e.clientY - NT.rdown[1]) > 5) return;
    ntPathClick({button: 2, clientX: e.clientX, clientY: e.clientY});
  }, true);
  // (Ctrl+right-click with the navmesh shown: the way from the picked triangle there, as the CK's)
  addEventListener('contextmenu', e => {
    if (!e.ctrlKey || !NAV.on || !W.ren || e.target !== W.ren.domElement) return;
    const h = navHit(e);
    if (!h) return;
    e.preventDefault(); e.stopImmediatePropagation();
    const c = NAV.selCell && [...NAV.sel][0] !== undefined ? navTri(NAV.selCell, [...NAV.sel][0]) : null;
    if (!c) return toast('Pick the triangle the way starts from first (Shift+N, then click it)');
    const p = c.corners.reduce((a, k) => [a[0] + k.p[0] / 3, a[1] + k.p[1] / 3, a[2] + k.p[2] / 3], [0, 0, 0]);
    ntPathFind({cell: NAV.selCell, tri: [...NAV.sel][0], p}, {cell: h.cell, tri: h.tri, p: [h.point.x, h.point.y, h.point.z]});
  }, true);
  // (an edit, undo or another place: what was picked by number is gone)
  const _reload = navReload;
  navReload = function(){ ntClearPts(); ntPathDraw(null); return _reload.apply(this, arguments); };
  const _off = navEditOff;
  navEditOff = function(){ ntClearPts(); if (NT.pathOn) ntPathToggle(false); return _off.apply(this, arguments); };
  // (hide one navmesh, as the CK can: the picked triangles' cell, else the cell under the camera or the open one; a
  // hidden navmesh can't be picked either. Shown again by Show every navmesh, or when navmesh is switched off and on)
  NAV.hidden = new Set();
  const _put = navPut;
  navPut = function(cellKey){ const r = _put.apply(this, arguments); const g = NAV.cells.get(cellKey); if (g) g.visible = !NAV.hidden.has(cellKey); return r; };
  const _meshes = navMeshes;
  navMeshes = () => _meshes().filter(o => !NAV.hidden.has(o.userData.navCell));
  const _toggle = navToggle;
  navToggle = function(){ NAV.hidden.clear(); return _toggle.apply(this, arguments); };
  const ntHide = () => {
    const cell = NAV.selCell || navCellUnderCamera() || S.openCell;
    if (!cell || !NAV.cells.has(cell)) return toast('No navmesh shown here to hide');
    NAV.hidden.add(cell); NAV.cells.get(cell).visible = false;
    if (NAV.selCell === cell) navSelect([], null);
    toast('Navmesh hidden: NavMesh › Show every navmesh brings it back');
  };
  const ntShowAll = () => { for (const k of NAV.hidden){ const g = NAV.cells.get(k); if (g) g.visible = true; } NAV.hidden.clear(); };
  const menu = MENUS.find(m => m[0] === 'World')[1];
  menu.push({label: 'Hide this navmesh', run: ntHide},
            {label: 'Show every navmesh', run: ntShowAll},
            {label: 'Find cover edges', run: () => ntCover(true)},
            {label: 'Clear cover edges', run: () => ntCover(false)},
            {label: 'Remove cell navmesh…', run: ntRemove},
            {label: 'Finalize cell navmeshes', run: ntFinalize},
            {label: 'Move selection to separate navmesh', run: ntSeparate},
            {label: 'Select triangle by number…', run: ntByNumber},
            {label: 'Pathing test', checked: () => NT.pathOn, run: () => ntPathToggle()});
  const keys = KEY_SHEET.find(g => g[0] === 'Showing');
  if (keys) keys[1].push(['M / J / X / End', 'Editing the navmesh: make a triangle / join points / swap an edge / drop to the ground'],
                         ['Ctrl+right-click', 'Navmesh shown: the way from the picked triangle to there']);
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (NAV.on) E.push({label: 'Pathing test', icon: 'layers', group: 'Tools', checked: NT.pathOn, run: () => ntPathToggle()},
                       {label: 'Find cover edges', icon: 'layers', group: 'Tools', run: () => ntCover(true)});
    return E;
  };
}
