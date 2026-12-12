// ---------- Navmesh: where people can walk, drawn over the Render Window (server navmesh_view, navmesh.py) ----------
// View › Navmesh (N), or right-click › View. Each open cell's navmeshes, see-through: walkable ground green, door
// triangles gold, water blue, preferred paths light green; edges as lines. Outside, the cells round the camera.
// NavMesh › Generate navmesh makes one (navgen.py); on a cell with the game's own navmesh it asks first, then replaces
// it (navgame.py: the same form ID, neighbours re-linked at Save). NavMesh › Edit navmesh (Shift+N): the hand tools.
const NAV = {on: localStorage.getItem('skyforge-navmesh') === '1', group: null, cells: new Map(), busy: new Set(),
             views: new Map(), edit: false, pick: 'tris', sel: new Set(), selCell: null, hl: null, drag: null, card: null};
const NAV_COL = {walk: [0.35, 0.85, 0.45], door: [0.95, 0.75, 0.3], water: [0.35, 0.6, 0.95], preferred: [0.7, 1, 0.55],
                 nolarge: [0.85, 0.55, 0.85]};
const NAV_BIT = {water: 0x0200, preferred: 0x0040, nolarge: 0x0010, door: 0x0400};

function navColour(flags){
  if (flags & 0x0400) return NAV_COL.door;
  if (flags & 0x0200) return NAV_COL.water;
  if (flags & 0x0040) return NAV_COL.preferred;
  if (flags & 0x0010) return NAV_COL.nolarge;
  return NAV_COL.walk;
}
// (a cell's views as one list of triangles, numbered as the server numbers them when it takes the cell's navmeshes
// over: each game navmesh after the ones before it, in form ID order)
function navLayout(list){
  let to = 0, vo = 0;
  for (const nm of list){ nm.toff = to; nm.voff = vo; to += nm.tris.length; vo += nm.verts.length / 3; }
  return list;
}
function navBuild(list){
  const T = THREE, g = new T.Group();
  navLayout(list);
  for (const nm of list){
    const v = nm.verts, pos = [], col = [], edges = [], faceTri = [];
    nm.tris.forEach(([a, b, c, flags], ti) => {
      if (flags & 0x0008) return;                             // (deleted triangles)
      const k = navColour(flags);
      for (const i of [a, b, c]){ pos.push(v[i * 3], v[i * 3 + 1], v[i * 3 + 2] + 4); col.push(...k); }
      for (const [p, q] of [[a, b], [b, c], [c, a]]) edges.push(v[p * 3], v[p * 3 + 1], v[p * 3 + 2] + 5, v[q * 3], v[q * 3 + 1], v[q * 3 + 2] + 5);
      faceTri.push(ti + nm.toff);
    });
    const geo = new T.BufferGeometry();
    geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
    geo.setAttribute('color', new T.Float32BufferAttribute(col, 3));
    const mesh = new T.Mesh(geo, new T.MeshBasicMaterial({vertexColors: true, transparent: true, opacity: 0.32, side: T.DoubleSide,
      depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2}));
    const lg = new T.BufferGeometry(); lg.setAttribute('position', new T.Float32BufferAttribute(edges, 3));
    const lines = new T.LineSegments(lg, new T.LineBasicMaterial({color: 0x9fe8b0, transparent: true, opacity: 0.55, depthWrite: false}));
    mesh.renderOrder = lines.renderOrder = 9;      // (over mist and cloud: FX_ORDER, world.js)
    mesh.userData.navmesh = nm.key; mesh.userData.navCell = nm.cell; mesh.userData.faceTri = faceTri;
    g.add(mesh, lines);
  }
  return g;
}
function navPut(cellKey, list){
  const old = NAV.cells.get(cellKey);
  if (old){ NAV.group.remove(old); old.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); }
  for (const nm of list) nm.cell = nm.cell || cellKey;
  const g = navBuild(list);
  NAV.cells.set(cellKey, g); NAV.views.set(cellKey, list); NAV.group.add(g);
}
async function navCell(cellKey){
  if (!cellKey || NAV.cells.has(cellKey) || NAV.busy.has(cellKey)) return;
  NAV.busy.add(cellKey);
  try {
    const list = await get('/api/navmesh?cell=' + encodeURIComponent(cellKey));
    if (!NAV.on || list.error) return;
    navPut(cellKey, list);
    if (cellKey === NAV.selCell) navHighlight();
  } catch (e) {} finally { NAV.busy.delete(cellKey); }
}
function navClear(){
  for (const g of NAV.cells.values()){ NAV.group.remove(g); g.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); }
  NAV.cells.clear(); NAV.views.clear();
  navSelect([], null);
}
// what should be shown: the open interior, or outside the cells round the camera
function navSync(){
  if (!NAV.group){ NAV.group = new THREE.Group(); W.scene.add(NAV.group); }
  NAV.group.visible = NAV.on;
  if (!NAV.on || !S.openCell) return;
  const want = new Set();
  if (typeof OUT !== 'undefined' && OUT.world && OUT.cells){
    const cx = Math.floor(W.cam.position.x / 4096), cy = Math.floor(W.cam.position.y / 4096);
    for (const c of OUT.cells.values()) if (c.data && c.data.cell && Math.abs(c.x - cx) <= 1 && Math.abs(c.y - cy) <= 1) want.add(c.data.cell);
  } else want.add(S.openCell);
  for (const [k, g] of NAV.cells) if (!want.has(k) && k !== NAV.selCell){ NAV.group.remove(g); NAV.cells.delete(k); NAV.views.delete(k); }
  for (const k of want) navCell(k);
}
// (after Undo or Redo: every shown navmesh asked for again, nothing picked: triangle numbers may have changed)
function navReload(){
  if (!NAV.on) return;
  navClear();
  navSync();
}
function navToggle(){
  NAV.on = !NAV.on; localStorage.setItem('skyforge-navmesh', NAV.on ? '1' : '0');
  if (!NAV.on){ if (NAV.edit) navEditOff(); navClear(); }
  navSync();
  toast(NAV.on ? 'Navmesh shown: green is walkable, gold leads through doors, blue is water' : 'Navmesh hidden');
}
function navShow(){
  if (!NAV.on){ NAV.on = true; localStorage.setItem('skyforge-navmesh', '1'); }
  if (!NAV.group){ NAV.group = new THREE.Group(); W.scene.add(NAV.group); }
  NAV.group.visible = true;
}

// NavMesh › Generate navmesh: inside, the open cell; outside, the 3 x 3 cells round the camera (or this cell only),
// joined to each other and to the navmeshes round them at Save. A cell with the game's own navmesh is shown as a
// preview and asked about: Replace takes the game's place (the yes reuses the preview), Keep leaves the game's.
async function navGenerate(only){
  if (!S.openCell) return toast('Open a place first');
  const outside = typeof OUT !== 'undefined' && !!OUT.world, around = outside && !only;
  const cell = navCellUnderCamera() || S.openCell;
  const what = around ? 'Generating navmesh for the 3 × 3 cells round you' : 'Generating navmesh';
  let r = await busy(what, () => post('/api/navmesh/generate', {cell, around}));
  if (r.error) return fail(r.error);
  navShow();
  navDrawMade(r);
  if (r.ask){
    const n = r.ask.cells;
    const yes = await ask(n > 1 ? 'Replace the game\'s navmesh in ' + n + ' cells?' : 'Replace the game\'s navmesh?',
      (n > 1 ? n + ' of these cells have' : 'This cell has') + ' the game\'s own navmesh' + (r.ask.navmeshes > n ? ' (' + r.ask.navmeshes + ' navmeshes)' : '') + '. ' +
      'Replace it with the one shown? Save keeps the game\'s form ID, sinks the cell\'s other navmeshes out of the way and ' +
      're-links the navmeshes next door to it.', 'Replace', 'Keep the game\'s');
    if (!yes){ navReload(); return toast('The game\'s navmesh is kept'); }
    r = await busy('Replacing the game\'s navmesh', () => post('/api/navmesh/generate', {cell, around, replace: true}));
    if (r.error) return fail(r.error);
    navDrawMade(r);
  }
  if (r.edits) showEdits(r.edits);
  const st = r.stats, cells = st.cells > 1 ? st.cells + ' cells, ' : '';
  toast((r.preview ? 'Preview: ' : 'Navmesh made: ') + cells + st.triangles + ' triangles' +
    (st.doors_wanted ? ', ' + st.doors + ' of ' + st.doors_wanted + ' doors linked' : '') +
    (st.water ? ', ' + st.water + ' in water' : '') + ' in ' + st.seconds + ' s' +
    (r.preview ? '' : '. Save writes it into your plugin'), r.preview ? 'info' : 'ok', 9000);
}
function navDrawMade(r){
  for (const v of r.navmeshes || [r.navmesh]) navPut(v.cell || S.openCell, [v]);
  navSync();
}
function navCellUnderCamera(){
  if (typeof OUT === 'undefined' || !OUT.world || !OUT.cells) return null;
  const cx = Math.floor(W.cam.position.x / 4096), cy = Math.floor(W.cam.position.y / 4096);
  for (const c of OUT.cells.values()) if (c.x === cx && c.y === cy && c.data && c.data.cell) return c.data.cell;
  return null;
}

// ---------- Edit navmesh: the hand tools (each change one Undo, server navmesh_edit) ----------
// Triangles: click picks one, Shift adds, Ctrl takes away, a drag draws a box; then Delete (Del), Water, Preferred,
// No large creatures, Door, Cover (each turns off when every picked triangle has it). Points: drag a corner across
// the ground, Shift+drag up and down. A game navmesh edited the first time is taken over whole (replaced at Save).
const NAV_TOOL = {
  down(e){
    if (!NAV.edit) return false;
    const h = navHit(e);
    if (NAV.pick === 'points'){
      if (!h) return true;
      const v = navNearestCorner(h);
      NAV.drag = {kind: 'point', cell: h.cell, vi: v.vi, p: v.p.slice(), z0: v.p[2], y0: e.clientY, moved: false};
      navMarker(v.p);
      return true;
    }
    NAV.drag = {kind: 'pick', x0: e.clientX, y0: e.clientY, hit: h, add: e.shiftKey, take: e.ctrlKey || e.metaKey, boxed: false};
    return true;
  },
  move(e){
    const d = NAV.drag; if (!d) return;
    if (d.kind === 'point'){
      if (e.shiftKey) d.p[2] = d.z0 + (d.y0 - e.clientY) * 2;
      else {
        const at = new THREE.Vector3();
        if (ray(e).ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 0, 1), -d.p[2]), at)){ d.p[0] = at.x; d.p[1] = at.y; }
        d.y0 = e.clientY; d.z0 = d.p[2];
      }
      d.moved = true; navMarker(d.p);
      return;
    }
    if (Math.abs(e.clientX - d.x0) >= 5 && Math.abs(e.clientY - d.y0) >= 5) d.boxed = true;
    if (d.boxed){
      const r = W.box.getBoundingClientRect();
      Object.assign(W.boxEl.style, {display: 'block', left: Math.min(d.x0, e.clientX) - r.left + 'px', top: Math.min(d.y0, e.clientY) - r.top + 'px',
        width: Math.abs(e.clientX - d.x0) + 'px', height: Math.abs(e.clientY - d.y0) + 'px'});
    }
  },
  up(e){
    const d = NAV.drag; NAV.drag = null;
    W.boxEl.style.display = 'none';
    if (!d) return;
    if (d.kind === 'point'){
      navMarker(null);
      if (d.moved) navEdit('move', {verts: {[d.vi]: d.p.map(c => Math.round(c * 100) / 100)}}, d.cell);
      return;
    }
    let cell, got;
    if (d.boxed){ [cell, got] = navBoxPick(d.x0, d.y0, e.clientX, e.clientY, d.hit && d.hit.cell); }
    else if (d.hit){ cell = d.hit.cell; got = [d.hit.tri]; }
    else { if (!d.add) navSelect([], null); return; }
    if (!cell) return;
    const base = cell === NAV.selCell ? new Set(NAV.sel) : new Set();
    if (d.take) for (const t of got) base.delete(t);
    else if (d.add) for (const t of got) base.add(t);
    else { base.clear(); for (const t of got) base.add(t); }
    navSelect([...base], cell);
  },
};
function navMeshes(){ const out = []; for (const g of NAV.cells.values()) for (const o of g.children) if (o.isMesh) out.push(o); return out; }
function navHit(e){
  const hit = ray(e).intersectObjects(navMeshes(), false)[0];
  if (!hit) return null;
  const u = hit.object.userData;
  return {cell: u.navCell, tri: u.faceTri[hit.faceIndex], point: hit.point};
}
function navTri(cell, ti){
  for (const nm of NAV.views.get(cell) || []){
    if (ti >= nm.toff && ti < nm.toff + nm.tris.length){
      const t = nm.tris[ti - nm.toff], p = i => [nm.verts[i * 3], nm.verts[i * 3 + 1], nm.verts[i * 3 + 2]];
      return {t, nm, corners: [t[0], t[1], t[2]].map(i => ({vi: i + nm.voff, p: p(i)}))};
    }
  }
  return null;
}
function navNearestCorner(h){
  const x = navTri(h.cell, h.tri);
  return x.corners.reduce((a, b) => Math.hypot(a.p[0] - h.point.x, a.p[1] - h.point.y) <= Math.hypot(b.p[0] - h.point.x, b.p[1] - h.point.y) ? a : b);
}
function navBoxPick(x0, y0, x1, y1, cell){
  const r = W.ren.domElement.getBoundingClientRect(), v = new THREE.Vector3();
  const lo = [Math.min(x0, x1), Math.min(y0, y1)], hi = [Math.max(x0, x1), Math.max(y0, y1)];
  const cells = cell ? [cell] : NAV.selCell ? [NAV.selCell] : [...NAV.views.keys()];
  let best = [null, []];
  for (const c of cells){
    const got = [];
    for (const nm of NAV.views.get(c) || []){
      nm.tris.forEach((t, ti) => {
        v.set(0, 0, 0);
        for (const i of t.slice(0, 3)) v.x += nm.verts[i * 3] / 3, v.y += nm.verts[i * 3 + 1] / 3, v.z += nm.verts[i * 3 + 2] / 3;
        v.project(W.cam);
        if (v.z > 1) return;
        const sx = r.left + (v.x + 1) / 2 * r.width, sy = r.top + (1 - v.y) / 2 * r.height;
        if (sx >= lo[0] && sx <= hi[0] && sy >= lo[1] && sy <= hi[1]) got.push(ti + nm.toff);
      });
    }
    if (got.length > best[1].length) best = [c, got];
  }
  return best;
}
function navSelect(tris, cell){
  NAV.sel = new Set(tris); NAV.selCell = tris.length ? cell : null;
  navHighlight(); navCard();
}
function navHighlight(){
  if (NAV.hl){ W.scene.remove(NAV.hl); NAV.hl.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); NAV.hl = null; }
  if (!NAV.sel.size || !NAV.selCell) return;
  const pos = [], pts = [];
  for (const ti of NAV.sel){
    const x = navTri(NAV.selCell, ti); if (!x) continue;
    for (const c of x.corners){ pos.push(c.p[0], c.p[1], c.p[2] + 6); if (NAV.pick === 'points') pts.push(c.p[0], c.p[1], c.p[2] + 8); }
  }
  const T = THREE, g = new T.Group();
  const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  const m = new T.Mesh(geo, new T.MeshBasicMaterial({color: 0xffa040, transparent: true, opacity: 0.55, side: T.DoubleSide, depthWrite: false, depthTest: false,
    polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4}));
  m.renderOrder = 20; g.add(m);           // (seen through what stands in front: a picked or checked triangle is often under something)
  if (pts.length){
    const pg = new T.BufferGeometry(); pg.setAttribute('position', new T.Float32BufferAttribute(pts, 3));
    const p = new T.Points(pg, new T.PointsMaterial({color: 0xffe0a0, size: 7, sizeAttenuation: false, depthTest: false}));
    p.renderOrder = 7; g.add(p);
  }
  NAV.hl = g; W.scene.add(g);
}
function navMarker(p){
  if (NAV.mark){ W.scene.remove(NAV.mark); NAV.mark.geometry.dispose(); NAV.mark.material.dispose(); NAV.mark = null; }
  if (!p) return;
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([p[0], p[1], p[2] + 8], 3));
  NAV.mark = new THREE.Points(g, new THREE.PointsMaterial({color: 0xffffff, size: 11, sizeAttenuation: false, depthTest: false}));
  NAV.mark.renderOrder = 8; W.scene.add(NAV.mark);
}
async function navEdit(op, extra, cell){
  cell = cell || NAV.selCell;
  if (!cell) return toast('Pick triangles first');
  const r = await post('/api/navmesh/edit', Object.assign({cell, op, tris: [...NAV.sel]}, extra || {}));
  if (r.error) return fail(r.error);
  if (r.edits) showEdits(r.edits);
  navPut(cell, r.navmeshes || [r.navmesh]);
  if (op === 'delete') navSelect([], null); else { navHighlight(); navCard(); }
  toast(r.label.replace(/^Navmesh: /, 'Navmesh: '), 'ok');
}
// a flag's button: on for every picked triangle unless they all have it already, then off
function navAll(bit){ if (!NAV.sel.size) return false; for (const ti of NAV.sel){ const x = navTri(NAV.selCell, ti); if (!x || !(x.t[3] & bit)) return false; } return true; }
function navAllCover(){ if (!NAV.sel.size) return false; for (const ti of NAV.sel){ const x = navTri(NAV.selCell, ti); if (!x || !(x.t[4] & 0x0FFF)) return false; } return true; }
function navFlag(name){ navEdit('flag', {flag: name, on: !navAll(NAV_BIT[name])}); }
function navDoor(){ navEdit('door', {on: !navAll(NAV_BIT.door)}); }
function navCover(){ navEdit('cover', {on: !navAllCover()}); }
function navDelete(){ if (NAV.sel.size) navEdit('delete'); }
function navWaterHeight(){ const c = NAV.selCell || navCellUnderCamera() || S.openCell; navEdit('water', {}, c); }

function navCard(){
  if (!NAV.card){
    const st = document.createElement('style');
    st.textContent = '#nvb{position:absolute;right:12px;top:44px;width:270px;display:none;flex-direction:column;gap:7px;z-index:7;background:var(--panel2);' +
      'border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:var(--shadow);font-size:12.5px}#nvb.on{display:flex}' +
      '#nvb .nv-h{display:flex;align-items:center;gap:7px}#nvb .nv-h .ico{color:var(--accent)}#nvb .sp{flex:1}' +
      '#nvb .nv-g{display:grid;grid-template-columns:repeat(4,1fr);gap:3px}#nvb .nv-g button{padding:3px 0;font-size:12px;white-space:nowrap}' +
      '#nvb .nv-g button.on{border-color:var(--accent);color:var(--accent);background:var(--hover)}#nvb .nv-pick{grid-template-columns:1fr 1fr}' +
      '#nvb .note{color:var(--muted);font-size:11.5px}#nvb .nv-n{color:var(--text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}';
    document.head.appendChild(st);
    NAV.card = document.createElement('div'); NAV.card.id = 'nvb';
    ($('gb') ? $('gb').parentNode : $('view')).appendChild(NAV.card);
    NAV.card.addEventListener('click', e => {
      const b = e.target.closest('[data-nv]'); if (!b || b.disabled) return;
      const k = b.dataset.nv;
      if (k === 'close') return navEditOff();
      if (k === 'tris' || k === 'points'){ NAV.pick = k; navHighlight(); return navCard(); }
      ({del: navDelete, water: () => navFlag('water'), preferred: () => navFlag('preferred'), nolarge: () => navFlag('nolarge'),
        door: navDoor, cover: navCover, height: navWaterHeight, none: () => navSelect([], null)})[k]();
    });
  }
  const box = NAV.card;
  box.classList.toggle('on', NAV.edit);
  if (!NAV.edit) return;
  const n = NAV.sel.size, dis = n ? '' : ' disabled';
  const views = NAV.views.get(NAV.selCell) || [], game = views.length && !String(views[0].key).startsWith('~');
  const btn = (k, label, tip, on) => `<button data-nv="${k}" class="${on ? 'on' : ''}" title="${esc(tip)}"${k === 'height' ? '' : dis}>${label}</button>`;
  box.innerHTML = `<div class="nv-h">${icon('layers')}<b>Navmesh</b><span class="sp"></span><button class="ib" data-nv="close" title="Close (Shift+N)">${icon('x')}</button></div>` +
    `<div class="nv-g nv-pick"><button data-nv="tris" class="${NAV.pick === 'tris' ? 'on' : ''}" title="Click, Shift+click, Ctrl+click or drag a box (T)">Triangles</button>` +
    `<button data-nv="points" class="${NAV.pick === 'points' ? 'on' : ''}" title="Drag a corner; Shift+drag raises or lowers it (V)">Points</button></div>` +
    `<div class="nv-n">${n ? n + ' triangle' + (n === 1 ? '' : 's') + (game ? ' · the game\'s' : '') : 'Nothing picked'}</div>` +
    `<div class="nv-g">${btn('del', 'Delete', 'Take the picked triangles out (Del)')}${btn('water', 'Water', 'Water triangles (swimming) (O)', navAll(NAV_BIT.water))}` +
    `${btn('preferred', 'Preferred', 'Paths people prefer (P)', navAll(NAV_BIT.preferred))}${btn('nolarge', 'No large', 'No large creatures', navAll(NAV_BIT.nolarge))}` +
    `${btn('door', 'Door', 'Door triangles: the nearest door that leads somewhere', navAll(NAV_BIT.door))}${btn('cover', 'Cover', 'Cover along their open edges', navAllCover())}` +
    `${btn('height', 'Water lvl', 'Water from the water height: triangles under the surface become water, the rest not')}${btn('none', 'None', 'Pick nothing')}</div>` +
    `<div class="note" title="${NAV.pick === 'points' ? 'Drag a corner across the ground; Shift+drag raises or lowers it' : 'Click picks a triangle, Shift+click adds, Ctrl+click takes away, a drag picks what is in the box'}` +
    `${game ? '. The first edit takes the game\'s navmesh over: Save writes it as a replacement' : ''}">${NAV.pick === 'points' ? 'Drag a corner · Shift: height' : 'Shift adds · Ctrl takes · drag a box'}</div>`;
}
function navEditOn(){
  if (!S.openCell) return toast('Open a place first');
  if (typeof groundOff === 'function' && typeof GB !== 'undefined' && GB.on) groundOff();
  NAV.edit = true; W.tool = NAV_TOOL;
  navShow(); navSync(); navCard();
}
function navEditOff(){
  NAV.edit = false; if (W.tool === NAV_TOOL) W.tool = null;
  NAV.drag = null; navMarker(null); navSelect([], null);
}
function navEditToggle(){ NAV.edit ? navEditOff() : navEditOn(); }

// NavMesh › Check navmesh (CK parity, 3 Dec 2026: the Creation Kit's Check Navmeshes; navserve.navmesh_check): the open
// cell's navmesh problems as warnings; a row flies there with the triangles marked. The game's own interiors have some
// too (85 of 761 measured), so they are warnings, not faults.
async function navCheck(){
  if (!S.openCell) return toast('Open a place first');
  const cell = S.openCell;
  const d = await get('/api/navmesh/check?cell=' + encodeURIComponent(cell)).catch(e => ({error: String(e.message || e)}));
  if (d.error) return fail(d.error);
  if (!d.navmeshes) return toast('This cell has no navmesh: NavMesh › Generate navmesh makes one');
  if (!d.problems.length) return toast(`Navmesh checked: ${d.triangles.toLocaleString()} triangles, nothing wrong`, 'ok');
  const box = document.createElement('div');
  box.innerHTML = `<p class="note">${d.triangles.toLocaleString()} triangles in ${d.navmeshes} navmesh${d.navmeshes === 1 ? '' : 'es'}. The game's own have a few of these too; a click goes there (NavMesh › Check navmesh brings the list back).</p>` +
    `<div class="nck">${d.problems.map((p, i) => `<div class="nck-r" data-i="${i}" title="${p.at ? 'Go there' : ''}">${icon('warn')}<span>${esc(p.text)}</span></div>`).join('')}</div>`;
  for (const r of box.querySelectorAll('.nck-r')) r.onclick = async () => {
    const p = d.problems[+r.dataset.i];
    if (!p.at) return;
    const close = [...box.closest('.dlg').querySelectorAll('button')].find(b => b.textContent === 'Close'); if (close) close.click();
    navShow(); navSync();
    for (let k = 0; k < 30 && !NAV.views.get(cell); k++) await new Promise(res => setTimeout(res, 100));
    // (looking down at it from close by, facing the way the view already faces: rooms are low, pillars stand about)
    const at = new THREE.Vector3(...p.at);
    W.pitch = -0.95;
    W.cam.position.copy(at).addScaledVector(dir(), -190);
    const nm = (NAV.views.get(cell) || []).find(x => x.key === p.navmesh) || (NAV.views.get(cell) || [])[0];
    if (nm && p.tris.length){ NAV.pick = 'tris'; navSelect(p.tris.map(t => t + (nm.toff || 0)), cell); }
  };
  dialog({title: 'Check navmesh', body: box, width: 560, buttons: [['Close', null, true]]});
}
{
  const css = document.createElement('style');
  css.textContent = `.nck{max-height:50vh;overflow:auto;display:flex;flex-direction:column;gap:2px}
  .nck-r{display:flex;gap:8px;align-items:flex-start;padding:5px 6px;border-radius:5px;cursor:pointer}.nck-r:hover{background:var(--hover)}
  .nck-r svg{flex:0 0 auto;color:var(--gold);margin-top:2px}`;
  document.head.appendChild(css);
}
{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Generate navmesh', run: () => navGenerate(false)});
  world.push({label: 'Check navmesh', run: navCheck});
  world.push({label: 'Generate navmesh, this cell', run: () => navGenerate(true), off: () => !(typeof OUT !== 'undefined' && OUT.world)});
  world.push({label: 'Edit navmesh', key: 'Shift+N', checked: () => NAV.edit, run: navEditToggle});
  const view = MENUS.find(m => m[0] === 'View')[1];
  view.push({label: 'Navmesh', key: 'N', checked: () => NAV.on, run: navToggle});
  const _open = openCellView;
  openCellView = async (...a) => { navClear(); const r = await _open(...a); navSync(); return r; };
  const _undo = undoRedo;
  undoRedo = async (...a) => { const r = await _undo(...a); navReload(); return r; };
  setInterval(() => { if (NAV.on) navSync(); }, 1500);           // (outside: follows the camera from cell to cell)
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || e.ctrlKey || e.metaKey || e.altKey) return;
    if ((e.key || '').toLowerCase() === 'n' && !(typeof GRB !== 'undefined' && GRB.on)){ e.preventDefault(); e.shiftKey ? navEditToggle() : navToggle(); }
  });
  // (Del deletes picked triangles, not the selected things, while the navmesh is being edited)
  addEventListener('keydown', e => {
    if (!NAV.edit || typing(e) || document.querySelector('.dlg-back')) return;
    if (e.key === 'Delete' && NAV.sel.size){ e.preventDefault(); e.stopImmediatePropagation(); navDelete(); }
    else if (e.key === 'Escape' && NAV.sel.size){ e.stopImmediatePropagation(); navSelect([], null); }
    // (the Creation Kit's navmesh keys, where Skyforge does the same: T triangles, V points (vertices), O water,
    // P preferred; CK parity, 3 Dec 2026)
    else if (!e.ctrlKey && !e.altKey && !e.metaKey && !e.shiftKey){
      const k = (e.key || '').toLowerCase();
      const run = {t: () => { NAV.pick = 'tris'; navHighlight(); navCard(); }, v: () => { NAV.pick = 'points'; navHighlight(); navCard(); },
                   o: () => NAV.sel.size && navFlag('water'), p: () => NAV.sel.size && navFlag('preferred')}[k];
      if (run){ e.preventDefault(); e.stopImmediatePropagation(); run(); }
    }
  }, true);
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: NAV.on ? 'Hide navmesh' : 'Show navmesh', icon: 'layers', group: 'View', key: 'N', run: navToggle});
    E.push({label: 'Generate navmesh', icon: 'layers', group: 'Tools', run: () => navGenerate(false)});
    if (typeof OUT !== 'undefined' && OUT.world) E.push({label: 'Generate navmesh, this cell', icon: 'layers', group: 'Tools', run: () => navGenerate(true)});
    E.push({label: NAV.edit ? 'Stop editing the navmesh' : 'Edit navmesh', icon: 'layers', group: 'Tools', key: 'Shift+N', run: navEditToggle});
    if (NAV.edit && NAV.sel.size) E.push({label: 'Delete navmesh triangles', icon: 'trash', group: 'Edit', key: 'Del', danger: true, run: navDelete});
    return E;
  };
  const keys = KEY_SHEET.find(g => g[0] === 'Showing');
  if (keys) keys[1].push(['N', 'Navmesh: where people can walk'], ['Shift+N', 'Edit navmesh: pick triangles, move points'], ['T / V', 'Editing the navmesh: pick triangles / points'], ['O / P', 'Editing the navmesh: water / preferred']);
}
