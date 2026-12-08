// View toggles the Creation Kit has (CK parity, 3 Dec 2026): collision geometry (F4, the CK's key: each thing's Havok
// shapes as the game has them, from /api/collision, the same reading Run Havok Sim uses: pink where it never moves,
// orange where it can), light radius (a wire sphere a light's reach), wireframe, and fog / land / water / placed
// things on and off. View › Show and right-click › View; what's on is remembered.
const VT = Object.assign({collision: false, radius: false, wire: false, fog: true, land: true, water: true, things: true, trees: true, cellOnly: false, grass: false},
  JSON.parse(localStorage.getItem('skyforge-view-toggles') || '{}'));
const VT_FIXED = new T.LineBasicMaterial({color: 0xff5fd2, transparent: true, opacity: 0.9, depthTest: true});
const VT_MOVES = new T.LineBasicMaterial({color: 0xffa040, transparent: true, opacity: 0.9, depthTest: true});
const VT_LIGHT = new T.LineBasicMaterial({color: 0xffe08a, transparent: true, opacity: 0.55});
const VT_REACH = 9000;                  // (collision drawn for things within this of the camera: the CK's loaded cells)
function vtSave(){ const {collision, radius, wire, fog, land, water, things, trees, cellOnly, grass} = VT; localStorage.setItem('skyforge-view-toggles', JSON.stringify({collision, radius, wire, fog, land, water, things, trees, cellOnly, grass})); }
// (Current cell only, the CK's: outside, only the cell under the camera's things and ground; the keys of its things,
// made again when the cell or its things change)
function vtHereKeys(){
  if (typeof OUT === 'undefined' || !OUT.world || !OUT.here) return null;
  const c = [...OUT.cells.values()].find(c => c.data && c.data.cell === OUT.here);
  if (!c) return null;
  const stamp = OUT.here + '|' + c.keys.length;
  if (VT._hereStamp !== stamp){ VT._hereStamp = stamp; VT._here = new Set(c.keys); }
  return VT._here;
}
// (Trees, the CK's: SpeedTree trees (and TREE records with a mesh) shown or not)
{
  const _visible = thingVisible;
  thingVisible = function(t){
    if (!_visible(t)) return false;
    if (!VT.trees && (t.tree || t.type === 'TREE')) return false;
    if (VT.cellOnly && W.outdoors){ const here = vtHereKeys(); if (here && !here.has(t.key)) return false; }
    return true;
  };
}

// ---------- collision ----------
// (a convex hull's faces from its points: every plane through three points with all the rest on one side; the game's
// hulls have at most a few dozen points)
function vtHull(pts){
  const n = pts.length, faces = [], eps = 0.01;
  if (n < 4 || n > 64) return null;
  for (let a = 0; a < n; a++) for (let b = a + 1; b < n; b++) for (let c = b + 1; c < n; c++){
    const A = pts[a], nrm = new T.Vector3().subVectors(pts[b], A).cross(new T.Vector3().subVectors(pts[c], A));
    if (nrm.lengthSq() < 1e-8) continue;
    let pos = 0, neg = 0;
    for (let k = 0; k < n && !(pos && neg); k++){ const d = nrm.dot(new T.Vector3().subVectors(pts[k], A)); if (d > eps) pos++; else if (d < -eps) neg++; }
    if (!(pos && neg)) faces.push(a, b, c);
  }
  return faces.length ? faces : null;
}
function vtShape(sh, mat){
  const q = hvQ(sh.R), t = hvV(sh.t), r = sh.radius || 0;
  let geo = null;
  if (sh.box) geo = new T.EdgesGeometry(new T.BoxGeometry(2 * (sh.box[0] + r), 2 * (sh.box[1] + r), 2 * (sh.box[2] + r)));
  else if (sh.sphere) geo = new T.WireframeGeometry(new T.SphereGeometry(sh.sphere, 10, 6));
  else if (sh.capsule){
    const a = hvV(sh.capsule[0]), b = hvV(sh.capsule[1]), len = a.distanceTo(b), rad = sh.capsule[2];
    const g = new T.CylinderGeometry(rad, rad, Math.max(len, 0.01), 10, 1, true);
    const o = new T.LineSegments(new T.WireframeGeometry(g), mat);
    o.position.copy(a.clone().add(b).multiplyScalar(0.5).applyQuaternion(q).add(t));
    o.quaternion.copy(q).multiply(new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), b.clone().sub(a).normalize()));
    return o;
  } else if (sh.hull){
    const pts = sh.hull.map(p => new T.Vector3(p[0], p[1], p[2]));
    const f = vtHull(pts);
    const g = new T.BufferGeometry().setFromPoints(pts);
    if (f){ g.setIndex(f); geo = new T.WireframeGeometry(g); }
    else { const o = new T.Points(g, new T.PointsMaterial({color: mat.color, size: 3, sizeAttenuation: false})); o.position.copy(t); o.quaternion.copy(q); return o; }
  } else if (sh.mesh && sh.mesh.t.length >= 3){
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(sh.mesh.v, 3));
    g.setIndex(sh.mesh.t);
    geo = new T.WireframeGeometry(g);
  }
  if (!geo) return null;
  const o = new T.LineSegments(geo, mat);
  o.position.copy(t); o.quaternion.copy(q);
  return o;
}
async function vtCollision(){
  if (!VT.collision || typeof hvCollision !== 'function'){
    for (const g of W.byKey.values()){ const old = g.getObjectByName('__col'); if (old) g.remove(old); }
    return;
  }
  const cam = W.cam.position, todo = [];
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (!t || !t.model || t.marker || !g.visible || g.getObjectByName('__col') || g.position.distanceTo(cam) > VT_REACH) continue;
    todo.push(g);
  }
  const cols = await hvAll(todo.map(g => g.userData.thing.model));
  if (!VT.collision) return;
  for (const g of todo){
    const c = cols.get(g.userData.thing.model);
    if (!c || !c.bodies || !c.bodies.length || g.getObjectByName('__col')) continue;
    const grp = new T.Group(); grp.name = '__col';
    for (const b of c.bodies){
      const mat = b.dynamic ? VT_MOVES : VT_FIXED;
      for (const sh of b.shapes){ const o = vtShape(sh, mat); if (o) grp.add(o); }
    }
    // (the drawn model may sit scaled inside the thing: the collision is in the model's own units)
    if (g.userData.bodyScale) grp.scale.setScalar(1 / g.userData.bodyScale);
    g.add(grp);
  }
}

// ---------- light radius ----------
function vtRadius(){
  // (in a group of their own at each light: most lights have no lamp mesh and are hidden as markers, and a sphere
  // hung on a hidden thing would be hidden with it)
  if (VT.reach){ W.scene.remove(VT.reach); VT.reach = null; }
  if (!VT.radius) return;
  // (three rings: level, and two upright; a whole wire sphere was a starburst of lines)
  if (!VT.reachGeo){
    const pts = [], N = 64;
    for (let k = 0; k < 3; k++) for (let i = 0; i < N; i++){
      const a = i / N * Math.PI * 2, b = (i + 1) / N * Math.PI * 2;
      const P = x => k === 0 ? [Math.cos(x), Math.sin(x), 0] : k === 1 ? [Math.cos(x), 0, Math.sin(x)] : [0, Math.cos(x), Math.sin(x)];
      pts.push(...P(a), ...P(b));
    }
    VT.reachGeo = new T.BufferGeometry(); VT.reachGeo.setAttribute('position', new T.Float32BufferAttribute(pts, 3));
  }
  const geo = VT.reachGeo;
  const grp = VT.reach = new T.Group();
  for (const g of W.byKey.values()){
    const t = g.userData.thing, L = t && t.light;
    if (!L || !L.radius || L.off || t.state === 'removed') continue;
    const o = new T.LineSegments(geo, VT_LIGHT);
    g.getWorldPosition(o.position);
    o.scale.setScalar(L.radius);
    grp.add(o);
  }
  W.scene.add(grp);
}

// ---------- wireframe, fog, land, water, placed things ----------
function vtApply(){
  W.scene.traverse(o => {
    if (o.isMesh && o.material){
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) if ('wireframe' in m) m.wireframe = VT.wire;
    }
    if (o.userData && o.userData.land) o.visible = VT.land && !(VT.cellOnly && o.userData.cell && o.userData.cell.data && OUT.here && o.userData.cell.data.cell !== OUT.here);
  });
  if (typeof WATER_MAT !== 'undefined') WATER_MAT.visible = VT.water;
  if (W.scene.fog || VT._fog){
    if (VT.fog){ if (VT._fog){ W.scene.fog = VT._fog; VT._fog = null; } }
    else if (W.scene.fog){ VT._fog = W.scene.fog; W.scene.fog = null; }
  }
  if (W.group) W.group.visible = VT.things;
}
function vtToggle(k){
  VT[k] = !VT[k]; vtSave();
  vtApply();
  if (k === 'trees' || k === 'cellOnly'){ VT._hereStamp = null; restyle(); }
  if (k === 'cellOnly' && VT.cellOnly && !W.outdoors) toast('Current cell only works outside: inside, the place is one cell already', 'info', 4000);
  if (k === 'collision') vtCollision();
  if (k === 'radius') vtRadius();
  const words = {collision: 'Collision geometry', radius: 'Light radius', wire: 'Wireframe', fog: 'Fog', land: 'Land', water: 'Water', things: 'Placed things', trees: 'Trees', cellOnly: 'Current cell only', grass: 'Grass'};
  if (k === 'grass' && VT.grass) toast(W.outdoors ? 'Grass: growing on the cells round you from their textures' : 'Grass grows outside, from the ground textures', 'info', 4000);
  else if (k === 'cellOnly') toast(VT.cellOnly ? 'Current cell only: the other cells hidden' : 'Every cell round you shown');
  else toast(words[k] + (VT[k] ? ' shown' : ' hidden'));
}
{
  const view = MENUS.find(m => m[0] === 'View')[1];
  for (const [k, l, key] of [['collision', 'Collision geometry', 'F4'], ['radius', 'Light radius'], ['wire', 'Wireframe'],
                              ['fog', 'Fog'], ['land', 'Land'], ['water', 'Water'], ['things', 'Placed things'], ['trees', 'Trees'], ['grass', 'Grass'],
                              ['cellOnly', 'Current cell only']])
    view.push({label: l, key, checked: () => !!VT[k], run: () => vtToggle(k)});
  view.push({label: 'Grid', key: "'", checked: () => !!W.grid, run: gridToggle});
  addEventListener('keydown', e => { if (e.key === 'F4' && !e.ctrlKey && !e.altKey && !typing(e)){ e.preventDefault(); vtToggle('collision'); } });
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Grid', icon: 'grid', group: 'View', checked: !!W.grid, run: gridToggle});
    E.push({label: 'Collision geometry', icon: 'cube', group: 'View', key: 'F4', checked: VT.collision, run: () => vtToggle('collision')});
    return E;
  };
  // (a redraw or another place: what's new gets the same view)
  const _refresh = refresh;
  refresh = async function(){ const r = await _refresh.apply(this, arguments); vtApply(); vtCollision(); vtRadius(); return r; };
  const _open = openCellView;
  openCellView = async function(){ const r = await _open.apply(this, arguments); setTimeout(() => { vtApply(); vtCollision(); vtRadius(); }, 1500); return r; };
  // (outside, things and ground stream in as the camera moves: kept up every few seconds while any of these is on)
  // (Current cell only: the camera crossed into another cell, or its things came in)
  setInterval(() => { if (VT.cellOnly && W.outdoors){ const was = VT._hereStamp; vtHereKeys(); if (VT._hereStamp !== was){ restyle(); vtApply(); } } }, 700);
  setInterval(() => { if (VT.wire || !VT.land || !VT.things || VT.cellOnly) vtApply(); if (VT.collision) vtCollision(); if (VT.radius) vtRadius(); }, 5000);
}
