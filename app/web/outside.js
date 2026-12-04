// ---------- Outside: a worldspace's ground, water and things, loaded round the camera as you fly ----------
// (After FOLab's outside.js.) Opening an outside cell puts the Render Window outdoors in its worldspace: the cells
// within LAND_R squares of the camera get their ground (33 x 33 heights, the painted textures in four quarters, the
// colours baked into the ground) and water, those within THING_R their things; the far ones are let go. The cell
// under the camera is the open cell (what's placed goes there, and the overlay names it).
const OUT = {world: null, info: null, cells: new Map(), queue: [], busy: 0, token: 0, timer: null, borders: false, here: null};
const CELL = 4096, QUAD_UV = 2048 / 6;                   // (a ground texture repeats 6 times a quarter)
let LAND_R = 4, THING_R = 2;
const SKY = 0xa9b8c6;

function leaveOutside(){
  if (!OUT.world) return;
  OUT.world = null; OUT.token++;
  clearInterval(OUT.timer);
  for (const c of OUT.cells.values()) cellDrop(c);
  OUT.cells.clear(); OUT.queue = []; OUT.here = null;
  W.lands = null;
  W.scene.fog = null; W.scene.background = new T.Color(thView3d());
  W.outdoors = false; assignLights();
  W.cam.near = 4; W.cam.far = 60000; W.cam.updateProjectionMatrix();
}

// out into a worldspace, standing at `at` ({p: [x, y, z?, …, turn], facing}); with no z the camera settles on the ground
async function goOutside(worldKey, at){
  const fresh = OUT.world !== worldKey;
  if (fresh){
    leaveOutside();
    OUT.info = await get('/api/world?id=' + encodeURIComponent(worldKey));
  }
  W.token++;
  select([]);
  if (W.group) W.scene.remove(W.group);
  W.group = new T.Group(); W.scene.add(W.group);
  W.byKey = new Map(); W.hidden = new Set();
  if (W.grid){ W.scene.remove(W.grid); W.grid = null; }
  W.cell = {things: []};
  for (const c of OUT.cells.values()) cellDrop(c);
  OUT.cells.clear(); OUT.queue = [];
  OUT.world = worldKey; OUT.token++;
  W.lands = new Set();
  W.scene.background = new T.Color(SKY);
  W.scene.fog = new T.Fog(SKY, CELL * 3, CELL * (LAND_R + 1));
  W.outdoors = true; assignLights();
  W.cam.near = 16; W.cam.far = CELL * (LAND_R + 2); W.cam.updateProjectionMatrix();
  const p = at.p;
  W.cam.position.set(p[0], p[1], (p[2] !== undefined && p[2] !== null ? p[2] : 0) + 160);
  W.yaw = Math.PI / 2 - (at.facing ? p[5] || 0 : 0); W.pitch = -0.12;
  OUT.settle = p[2] === undefined || p[2] === null;
  OUT.clear = {until: performance.now() + 8000, at: W.cam.position.clone()};     // (lifted above what stands there)
  clearInterval(OUT.timer);
  OUT.timer = setInterval(outsideTick, 250);
  outsideTick();
}

function camCell(){ return [Math.floor(W.cam.position.x / CELL), Math.floor(W.cam.position.y / CELL)]; }
// (the audit's L4: a cell opened with the camera inside a thatched roof. While the opened spot's things arrive, the
// camera is lifted above anything over it, until it's moved or for 6 s; only ever up)
function outsideClear(){
  const c = OUT.clear;
  if (!c) return;
  if (performance.now() > c.until || W.cam.position.distanceToSquared(c.at) > 1){ OUT.clear = null; return; }
  // (inside, or within 60 of, a nearby thing's box (a house round a roof's slope; a straight-down ray missed it
  // beside the roof): above the highest such box. Markers and what's hidden don't count)
  const cam = W.cam.position, near = new T.Box3(), b = new T.Box3();
  let top = -Infinity;
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (!t || t.marker || !g.visible || Math.abs(g.position.x - cam.x) > 3000 || Math.abs(g.position.y - cam.y) > 3000) continue;
    b.setFromObject(g);
    if (b.isEmpty() || b.max.z - b.min.z < 120 || b.max.z - b.min.z > 2500) continue;   // (not clutter, not a mountainside)
    near.copy(b).expandByScalar(60);
    if (near.containsPoint(cam)) top = Math.max(top, b.max.z);
  }
  if (top > -Infinity){
    cam.z = top + 200;
    c.at = cam.clone();
  }
}
function outsideTick(){
  if (!OUT.world) return;
  outsideClear();
  const [cx, cy] = camCell();
  const want = [];
  for (let dy = -LAND_R; dy <= LAND_R; dy++) for (let dx = -LAND_R; dx <= LAND_R; dx++) want.push([cx + dx, cy + dy, Math.max(Math.abs(dx), Math.abs(dy))]);
  want.sort((a, b) => a[2] - b[2]);
  OUT.queue = want.filter(([x, y]) => !OUT.cells.has(x + ',' + y)).map(([x, y]) => [x, y]);
  for (const [k, c] of OUT.cells){
    const d = Math.max(Math.abs(c.x - cx), Math.abs(c.y - cy));
    if (d > LAND_R + 1){ cellDrop(c); OUT.cells.delete(k); continue; }
    if (c.data && d <= THING_R && !c.shown && !landPending(cx, cy)) cellThings(c);
    if (c.shown && d > THING_R + 1) cellThingsOff(c);
  }
  while (OUT.busy < 3 && OUT.queue.length) cellLoad(OUT.queue.splice(0, 6));
  // (the cell under the camera is the open one: what's placed goes there)
  const here = OUT.cells.get(cx + ',' + cy);
  const id = here && here.data && here.data.cell;
  if (id && id !== OUT.here){
    OUT.here = id; S.openCell = id;
    $('ov-t').textContent = (OUT.info.name || OUT.info.edid);
    $('ov-s').textContent = (here.data.name || 'cell ' + cx + ', ' + cy) + ' · ' + id;
  }
  if (OUT.busy) $('st-load').textContent = 'Loading the ground round you…';
}

function landPending(cx, cy){
  for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++){
    const c = OUT.cells.get((cx + dx) + ',' + (cy + dy));
    if (!c || !c.data) return true;
  }
  return false;
}

async function cellLoad(list){
  const token = OUT.token, cells = list.map(([x, y]) => ({x, y, data: null, land: null, water: null, border: null, shown: false, keys: []}));
  for (const c of cells) OUT.cells.set(c.x + ',' + c.y, c);
  OUT.busy++;
  let got;
  try { got = await get(`/api/outside?world=${encodeURIComponent(OUT.world)}&xy=${list.map(xy => xy.join(',')).join(';')}`); }
  catch (e){ got = []; }
  OUT.busy--;
  if (token !== OUT.token) return;
  cells.forEach((c, n) => {
    if (OUT.cells.get(c.x + ',' + c.y) !== c) return;
    c.data = got[n] || {land: null, things: []};
    if (c.data.land){ c.land = landMesh(c.data.land, c.x, c.y); c.land.userData.cell = c; W.scene.add(c.land); W.lands.add(c.land); }
    waterRebuild(c); borderRebuild(c);
    if (OUT.settle && c.data.land){
      const [cx, cy] = camCell();
      if (cx === c.x && cy === c.y){
        W.cam.position.z = groundAt(c.data.land, c.x, c.y, W.cam.position.x, W.cam.position.y) + 320; OUT.settle = false;
        OUT.clear = {until: performance.now() + 6000, at: W.cam.position.clone()};      // (then above what stands there)
      }
    }
  });
  if (!OUT.busy) $('st-load').textContent = OUT.cells.size + ' cells round you';
  outsideTick();
}

function cellThings(c){
  c.shown = true;
  for (const t of c.data.things){
    if (W.byKey.has(t.key)) continue;
    c.keys.push(t.key);
    addThing(t, W.token);
  }
}
function cellThingsOff(c){
  c.shown = false;
  for (const k of c.keys){ const g = W.byKey.get(k); if (g && W.sel.includes(g)) select(W.sel.filter(x => x !== g).map(x => x.userData.thing.key)); dropThing(k); }
  c.keys = [];
}
function cellDrop(c){
  if (c.shown) cellThingsOff(c);
  for (const part of ['water', 'border']) if (c[part]){ W.scene.remove(c[part]); c[part] = null; }
  if (c.land){
    if (W.lands) W.lands.delete(c.land);
    W.scene.remove(c.land);
    c.land.traverse(m => { if (m.isMesh) m.geometry.dispose(); });
    c.land = null;
  }
}

// a cell's ground drawn again from its data (the Ground brush, an undo); water and borders follow it
function landRebuild(c){
  if (c.land){
    if (W.lands) W.lands.delete(c.land);
    W.scene.remove(c.land);
    c.land.traverse(m => { if (m.isMesh) m.geometry.dispose(); });
    c.land = null;
  }
  if (c.data && c.data.land){ c.land = landMesh(c.data.land, c.x, c.y); c.land.userData.cell = c; W.scene.add(c.land); if (W.lands) W.lands.add(c.land); }
  waterRebuild(c); borderRebuild(c);
}

// after an edit, an undo or a redo: the things (and ground) of the cells on show as the server now has them; cells
// further out are looked at too when their ground was changed here
async function outsideResync(selectKeys){
  const shown = [...OUT.cells.values()].filter(c => c.data && c.data.cell && (c.shown || c.data.changed_land || c.groundTouched));
  // (the cell under the camera first: what was just placed or moved goes there, so it shows before the rest is asked)
  shown.sort((a, b) => (b.data.cell === OUT.here) - (a.data.cell === OUT.here));
  const token = OUT.token;
  for (let i = 0, n = 1; i < shown.length; i += n, n = 8){
    const part = shown.slice(i, i + n);
    const got = await get(`/api/outside?world=${encodeURIComponent(OUT.world)}&xy=${part.map(c => c.x + ',' + c.y).join(';')}`);
    if (token !== OUT.token) return;
    part.forEach((c, n) => {
      if (JSON.stringify(got[n].land) !== JSON.stringify(c.data.land)){ c.data.land = got[n].land; landRebuild(c); }
      c.data.changed_land = got[n].changed_land;
      if (!c.shown){ c.data.things = got[n].things; return; }
      const fresh = got[n].things, keys = new Set(fresh.map(t => t.key));
      c.data.things = fresh;
      for (const k of c.keys) if (!keys.has(k)) dropThing(k);
      c.keys = [];
      for (const t of fresh){
        c.keys.push(t.key);
        const g = W.byKey.get(t.key);
        if (!g || JSON.stringify(Object.assign({}, g.userData.thing, {fx: undefined})) !== JSON.stringify(Object.assign({}, t, {fx: undefined}))) updateThing(t);
      }
    });
  }
  if (selectKeys) select(selectKeys.filter(k => W.byKey.has(k)));
}

// ---------- the ground ----------
function groundAt(d, x, y, px, py){
  const c = Math.min(32, Math.max(0, Math.round((px - x * CELL) / 128))), r = Math.min(32, Math.max(0, Math.round((py - y * CELL) / 128)));
  return d.h[r * 33 + c];
}
// the ground's height under a point, where its cell is loaded (null where it isn't)
function groundHeight(px, py){
  const x = Math.floor(px / CELL), y = Math.floor(py / CELL), c = OUT.cells.get(x + ',' + y);
  return c && c.data && c.data.land ? groundAt(c.data.land, x, y, px, py) : null;
}

const LAND_MATS = {};
function landMaterial(tex, layer){
  const k = tex + '|' + layer;
  if (LAND_MATS[k]) return LAND_MATS[k];
  const m = new T.MeshLambertMaterial({color: 0x8a8670, vertexColors: true});
  if (layer){
    m.transparent = true; m.depthWrite = false;
    m.polygonOffset = true; m.polygonOffsetFactor = -1 - layer; m.polygonOffsetUnits = -1 - layer;
  }
  texture(tex).then(t => {
    if (!t) return;
    t.wrapS = t.wrapT = T.RepeatWrapping; t.needsUpdate = true;
    m.map = t; m.color.set(0xffffff); m.needsUpdate = true;
  });
  return LAND_MATS[k] = m;
}

// ground the game hides, drawn faint so it can still be seen and shaped (one see-through copy per material)
const LAND_HIDDEN = new Map();
function landHiddenMaterial(m){
  if (!LAND_HIDDEN.has(m)){
    const h = m.clone();
    h.transparent = true; h.opacity = 0.28; h.depthWrite = false;
    h.color = new T.Color(0x9fb6ff);
    // (the texture arrives later on the original: follow it)
    const sync = () => { if (m.map && h.map !== m.map){ h.map = m.map; h.needsUpdate = true; } };
    sync(); setTimeout(sync, 1500); setTimeout(sync, 5000);
    LAND_HIDDEN.set(m, h);
  }
  return LAND_HIDDEN.get(m);
}

function landMesh(d, x, y){
  const grp = new T.Group(), x0 = x * CELL, y0 = y * CELL;
  const rgb = n => d.c ? [0, 1, 2].map(i => parseInt(d.c.substr((n * 3 + i) * 2, 2), 16) / 255) : [1, 1, 1];
  for (let q = 0; q < 4; q++){
    const qx = q & 1, qy = q >> 1, pos = [], uv = [], col = [], idx = [];
    for (let r = 0; r < 17; r++) for (let c = 0; c < 17; c++){
      const gr = qy * 16 + r, gc = qx * 16 + c, px = x0 + gc * 128, py = y0 + gr * 128;
      pos.push(px, py, d.h[gr * 33 + gc]);
      uv.push(px / QUAD_UV, py / QUAD_UV);
      col.push(...rgb(gr * 33 + gc));
    }
    for (let r = 0; r < 16; r++) for (let c = 0; c < 16; c++){
      const a = r * 17 + c, b = a + 1, e = a + 17, f = e + 1;
      idx.push(a, b, f, a, f, e);
    }
    const geo = new T.BufferGeometry();
    geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
    geo.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
    geo.setAttribute('color', new T.Float32BufferAttribute(col, 3));
    geo.setIndex(idx);
    geo.computeVertexNormals();
    const quarter = d.q[q];
    // (a quarter the game leaves undrawn: the walled cities' street meshes stand in for it, you still walk on it)
    const hidden = (d.hide >> q) & 1;
    const see = m => hidden ? landHiddenMaterial(m) : m;
    const base = new T.Mesh(geo, see(landMaterial(quarter.base, 0)));
    grp.add(base);
    if (hidden){ base.renderOrder = 8; continue; }       // (drawn see-through, its painted layers left out)
    quarter.layers.forEach((l, n) => {
      const g2 = new T.BufferGeometry();
      g2.setAttribute('position', geo.getAttribute('position'));
      g2.setAttribute('uv', geo.getAttribute('uv'));
      g2.setAttribute('normal', geo.getAttribute('normal'));
      const c4 = [];
      for (let v = 0; v < 289; v++) c4.push(col[v * 3], col[v * 3 + 1], col[v * 3 + 2], l.a[v]);
      g2.setAttribute('color', new T.Float32BufferAttribute(c4, 4));
      g2.setIndex(idx);
      const m = new T.Mesh(g2, landMaterial(l.tex, n + 1));
      m.renderOrder = n + 1;
      grp.add(m);
    });
  }
  grp.userData.land = true;
  return grp;
}

// ---------- water: one level a cell, drawn where it stands above the ground ----------
const WATER_MAT = new T.MeshLambertMaterial({color: 0x335a6c, transparent: true, opacity: 0.8, depthWrite: false,
                                             polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 8});
const WATER_GEO = new T.PlaneGeometry(CELL, CELL).translate(CELL / 2, CELL / 2, 0);
function waterRebuild(c){
  if (c.water){ W.scene.remove(c.water); c.water = null; }
  const d = c.data, h = d && d.water;
  if (h === null || h === undefined || (d.land && h <= Math.min(...d.land.h))) return;
  c.water = new T.Mesh(WATER_GEO, WATER_MAT);
  c.water.position.set(c.x * CELL, c.y * CELL, h);
  c.water.renderOrder = 2;
  W.scene.add(c.water);
}

// ---------- cell borders: lines along each cell's edges, on the ground ----------
const BORDER_MAT = new T.LineBasicMaterial({color: 0xffd27a, transparent: true, opacity: 0.85});
function borderRebuild(c){
  if (c.border){ W.scene.remove(c.border); c.border = null; }
  if (!OUT.borders || !c.data || !c.data.land) return;
  const h = c.data.land.h, x0 = c.x * CELL, y0 = c.y * CELL, pts = [];
  for (let k = 0; k < 32; k++){
    pts.push(x0 + k * 128, y0, h[k] + 12, x0 + (k + 1) * 128, y0, h[k + 1] + 12);                 // south edge
    pts.push(x0, y0 + k * 128, h[k * 33] + 12, x0, y0 + (k + 1) * 128, h[(k + 1) * 33] + 12);     // west edge
  }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pts, 3));
  c.border = new T.LineSegments(g, BORDER_MAT); c.border.renderOrder = 9;
  W.scene.add(c.border);
}
function toggleBorders(){
  OUT.borders = !OUT.borders;
  for (const c of OUT.cells.values()) borderRebuild(c);
  $('t-borders').classList.toggle('on', OUT.borders);
  if (OUT.borders && !OUT.world) toast('Cell borders show outside');
}

// ---------- inside and outside: how the Render Window opens a cell ----------
(() => {
  const _open = openCellView;
  openCellView = async (id, opts) => {
    opts = opts || {};
    // (a place opened now wins over the one a Save or File › Data said to reopen after loading: cancelled here, before
    // anything is waited for, or that reopen lands on top of it: the owner chose the check house in Open a place and
    // got Whiterun, 1 Dec 2026. afterLoad's own reopen comes through here too, after taking the value)
    if (S.state && !S.state.loading && S.state.forms) S.reopenAfterLoad = null;
    const info = await get('/api/cellinfo?id=' + encodeURIComponent(id));
    if (info.interior){ leaveOutside(); return _open(id, opts); }
    if (S.openCell && opts.back !== false && W.cam){
      (S.history = S.history || []).push({id: S.openCell, p: W.cam.position.toArray(), yaw: W.yaw, pitch: W.pitch});
      if (S.history.length > 30) S.history.shift();
    }
    showWelcome(false);
    S.openCell = id; OUT.here = null;
    recent(id, info.name || info.edid || 'cell ' + info.x + ', ' + info.y);
    const at = opts.view ? {p: opts.view.p} : opts.at ||
      {p: [(info.x + 0.5) * CELL, (info.y + 0.5) * CELL, null, 0, 0, 0]};
    await busy('Going outside', () => goOutside(info.world, at));
    if (opts.view){ W.yaw = opts.view.yaw; W.pitch = opts.view.pitch; }
    if (opts.select){
      const want = opts.select;
      const t0 = performance.now();
      const look = setInterval(() => { if (W.byKey.has(want) || performance.now() - t0 > 15000){ clearInterval(look); if (W.byKey.has(want)) select([want]); } }, 300);
    }
  };
  const _refresh = refresh;
  refresh = async selectKeys => {
    if (await ownPlaceGone()) return;
    return OUT.world ? outsideResync(selectKeys) : _refresh(selectKeys);
  };
})();

// (a place of the mod's own undone or deleted while it's open: out of it, to the start card. Left standing in it, the
// next tool asked the server for a world it no longer had: a tester's "'+C000802 is gone" on Generate navmesh.)
async function ownPlaceGone(){
  const id = S.openCell;
  if (!id || !id.startsWith('+C')) return false;
  try { await get('/api/cellinfo?id=' + encodeURIComponent(id)); return false; } catch (e) {}
  if (S.openCell !== id) return false;
  leaveOutside();
  select([]);
  if (W.group){ W.scene.remove(W.group); W.group = new T.Group(); W.scene.add(W.group); }
  W.byKey = new Map(); W.cell = {things: []};
  if (typeof navClear === 'function') navClear();
  S.openCell = null;
  if (typeof loadCells === 'function') loadCells();
  showWelcome(true);
  toast('That place is gone (undone or deleted): Redo brings it back', 'warn', 6000);
  return true;
}
