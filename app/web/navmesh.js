// ---------- Navmesh: where people can walk, drawn over the Render Window (server navmesh_view, navmesh.py) ----------
// View › Navmesh (N), or right-click › View. Each open cell's navmeshes, see-through: walkable ground green, door
// triangles gold, water blue, preferred paths light green; edges as lines. Outside, the cells round the camera.
// Read only for now; generating and editing come next (docs/roadmap.md 13).
const NAV = {on: localStorage.getItem('skyforge-navmesh') === '1', group: null, cells: new Map(), busy: new Set()};
const NAV_COL = {walk: [0.35, 0.85, 0.45], door: [0.95, 0.75, 0.3], water: [0.35, 0.6, 0.95], preferred: [0.7, 1, 0.55]};

function navColour(flags){
  if (flags & 0x0400) return NAV_COL.door;
  if (flags & 0x0200) return NAV_COL.water;
  if (flags & 0x0040) return NAV_COL.preferred;
  return NAV_COL.walk;
}
function navBuild(list){
  const T = THREE, g = new T.Group();
  for (const nm of list){
    const v = nm.verts, pos = [], col = [], edges = [];
    for (const [a, b, c, flags] of nm.tris){
      if (flags & 0x0008) continue;                           // (deleted triangles)
      const k = navColour(flags);
      for (const i of [a, b, c]){ pos.push(v[i * 3], v[i * 3 + 1], v[i * 3 + 2] + 4); col.push(...k); }
      for (const [p, q] of [[a, b], [b, c], [c, a]]) edges.push(v[p * 3], v[p * 3 + 1], v[p * 3 + 2] + 5, v[q * 3], v[q * 3 + 1], v[q * 3 + 2] + 5);
    }
    const geo = new T.BufferGeometry();
    geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
    geo.setAttribute('color', new T.Float32BufferAttribute(col, 3));
    const mesh = new T.Mesh(geo, new T.MeshBasicMaterial({vertexColors: true, transparent: true, opacity: 0.32, side: T.DoubleSide,
      depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2}));
    const lg = new T.BufferGeometry(); lg.setAttribute('position', new T.Float32BufferAttribute(edges, 3));
    const lines = new T.LineSegments(lg, new T.LineBasicMaterial({color: 0x9fe8b0, transparent: true, opacity: 0.55, depthWrite: false}));
    mesh.renderOrder = lines.renderOrder = 5;
    mesh.userData.navmesh = nm.key;
    g.add(mesh, lines);
  }
  return g;
}
async function navCell(cellKey){
  if (!cellKey || NAV.cells.has(cellKey) || NAV.busy.has(cellKey)) return;
  NAV.busy.add(cellKey);
  try {
    const list = await get('/api/navmesh?cell=' + encodeURIComponent(cellKey));
    if (!NAV.on || list.error) return;
    const g = navBuild(list);
    NAV.cells.set(cellKey, g); NAV.group.add(g);
  } catch (e) {} finally { NAV.busy.delete(cellKey); }
}
function navClear(){
  for (const g of NAV.cells.values()){ NAV.group.remove(g); g.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); }
  NAV.cells.clear();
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
  for (const [k, g] of NAV.cells) if (!want.has(k)){ NAV.group.remove(g); NAV.cells.delete(k); }
  for (const k of want) navCell(k);
}
function navToggle(){
  NAV.on = !NAV.on; localStorage.setItem('skyforge-navmesh', NAV.on ? '1' : '0');
  if (!NAV.on) navClear();
  navSync();
  toast(NAV.on ? 'Navmesh shown: green is walkable, gold leads through doors, blue is water' : 'Navmesh hidden');
}
// World › Generate navmesh: inside, the open cell; outside, the 3 x 3 cells round the camera (joined to each other
// across their edges at Save). A cell without a navmesh keeps it (one Undo, written at Save); one with the game's own
// shows it as a preview (replacing the game's navmeshes comes later)
async function navGenerate(){
  if (!S.openCell) return toast('Open a place first');
  const outside = typeof OUT !== 'undefined' && !!OUT.world;
  const r = await busy(outside ? 'Generating navmesh for the 3 × 3 cells round you' : 'Generating navmesh',
    () => post('/api/navmesh/generate', {cell: S.openCell, around: outside}));
  if (r.error) return fail(r.error);
  if (r.edits) showEdits(r.edits);
  if (!NAV.on){ NAV.on = true; localStorage.setItem('skyforge-navmesh', '1'); }
  if (!NAV.group){ NAV.group = new THREE.Group(); W.scene.add(NAV.group); }
  NAV.group.visible = true;
  for (const v of r.navmeshes || [r.navmesh]){
    const k = v.cell || S.openCell, old = NAV.cells.get(k);
    if (old){ NAV.group.remove(old); NAV.cells.delete(k); }
    const g = navBuild([v]); NAV.cells.set(k, g); NAV.group.add(g);
  }
  navSync();
  const st = r.stats, cells = st.cells > 1 ? st.cells + ' cells, ' : '';
  toast((r.preview ? 'Preview: ' : 'Navmesh made: ') + cells + st.triangles + ' triangles' +
    (st.doors_wanted ? ', ' + st.doors + ' of ' + st.doors_wanted + ' doors linked' : '') + ' in ' + st.seconds + ' s' +
    (r.why ? '. ' + r.why : '') + (r.preview ? '' : '. Save writes it into your plugin'), r.preview ? 'info' : 'ok', 9000);
}
{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Generate navmesh', run: navGenerate});
  const view = MENUS.find(m => m[0] === 'View')[1];
  view.push({label: 'Navmesh', key: 'N', checked: () => NAV.on, run: navToggle});
  const _open = openCellView;
  openCellView = async (...a) => { navClear(); const r = await _open(...a); navSync(); return r; };
  setInterval(() => { if (NAV.on) navSync(); }, 1500);           // (outside: follows the camera from cell to cell)
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || e.ctrlKey || e.metaKey || e.altKey) return;
    if ((e.key || '').toLowerCase() === 'n' && !(typeof GRB !== 'undefined' && GRB.on)){ e.preventDefault(); navToggle(); }
  });
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: NAV.on ? 'Hide navmesh' : 'Show navmesh', icon: 'layers', group: 'View', key: 'N', run: navToggle});
    E.push({label: 'Generate navmesh', icon: 'layers', group: 'Tools', run: navGenerate});
    return E;
  };
  const keys = KEY_SHEET.find(g => g[0] === 'Showing');
  if (keys) keys[1].push(['N', 'Navmesh: where people can walk']);
}
