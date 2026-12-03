// ---------- the Minimap (the owner, 3 Dec 2026: "move around by clicking a minimap") ----------
// A panel (View › Minimap, Alt+M, right-click › View) like any other: docked, floated or popped out into a window of
// its own on another screen (popout.js). It follows the camera, north up. Outside: the world map's relief (the same
// picture as the World map), the cell grid, map markers and the cells loaded round you; inside: the place from above,
// each piece's outline (what hangs above the camera left out, so a floor below shows). The camera is the gold arrow,
// the selection gold dots. A click goes there (outside onto the ground, at the height you were above it; inside at the
// camera's height, as it looks); the wheel zooms; double-click puts the zoom back.
const MM = {z: null, img: null, imgWorld: null, boxes: new WeakMap(), plan: null, planAt: 0, hover: null};
const MM_PX = 16;                       // (the map picture's pixels a cell: worldmap.js's MAP_PX)
const mmBox = document.createElement('div');
mmBox.className = 'mm-pane';
mmBox.innerHTML = '<canvas class="mm-c"></canvas><div class="mm-note"></div>';
panel('minimap', 'Minimap', 'compass', mmBox, [['map', 'World map (Ctrl+M)', () => mapToggle()]]);
const mmCanvas = mmBox.querySelector('canvas');

// (units a canvas pixel: outside, a few cells across; inside, the place fits)
function mmScale(w, h){
  if (MM.z) return MM.z;
  if (W.outdoors) return Math.min(w, h) / (CELL * 3);
  const p = mmPlan();
  if (p && !p.box.isEmpty()){
    const s = p.box.getSize(new T.Vector3());
    return Math.min(w / (s.x + 400), h / (s.y + 400));
  }
  return Math.min(w, h) / 3000;
}
// the middle: outside the camera; inside the place's middle when it all fits, else the camera
function mmCentre(w, h, z){
  const c = W.cam.position;
  if (W.outdoors) return [c.x, c.y];
  const p = mmPlan();
  if (p && !p.box.isEmpty()){
    const s = p.box.getSize(new T.Vector3()), m = p.box.getCenter(new T.Vector3());
    if (s.x * z <= w * 0.95 && s.y * z <= h * 0.95) return [m.x, m.y];
  }
  return [c.x, c.y];
}

// ---------- inside: each piece's outline from above (boxes kept per thing until it moves) ----------
function mmThingBox(g){
  const k = g.position.x + ',' + g.position.y + ',' + g.position.z + ',' + g.rotation.z + ',' + g.scale.x + ',' + g.children.length;
  const got = MM.boxes.get(g);
  if (got && got.k === k) return got;
  g.updateMatrixWorld(true);
  const box = new T.Box3();
  // (the outline turned with the thing: its own box's corners, placed)
  let local = null;
  for (const m of g.children){
    if (!m.geometry || !m.geometry.boundingBox || m.userData.standin) continue;
    const b = m.geometry.boundingBox.clone().applyMatrix4(m.matrix);
    local = local ? local.union(b) : b;
  }
  let pts = null;
  if (local && !local.isEmpty()){
    const z = (local.min.z + local.max.z) / 2;
    pts = [[local.min.x, local.min.y], [local.max.x, local.min.y], [local.max.x, local.max.y], [local.min.x, local.max.y]]
      .map(([x, y]) => new T.Vector3(x, y, z).applyMatrix4(g.matrixWorld));
    box.setFromObject(g);
  }
  const out = {k, pts, box};
  MM.boxes.set(g, out);
  return out;
}
function mmPlan(){
  if (W.outdoors || !W.group) return null;
  const now = performance.now();
  if (MM.plan && now - MM.planAt < 1500 && MM.plan.n === W.group.children.length) return MM.plan;
  const items = [], box = new T.Box3();
  for (const g of W.group.children){
    const t = g.userData.thing;
    if (!t || t.marker || !g.visible || t.type === 'LIGH' && !t.model) continue;
    const b = mmThingBox(g);
    if (!b.pts) continue;
    items.push([g, b]);
    box.union(b.box);
  }
  // (big pieces first, so furniture is drawn over the floor it stands on)
  items.sort((a, b) => a[1].box.min.z - b[1].box.min.z);
  MM.plan = {n: W.group.children.length, items, box};
  MM.planAt = now;
  return MM.plan;
}
const MM_COL = {buildings: '#6e6a62', furniture: '#9b7a52', doors: '#e0b552', containers: '#a8875c', items: '#b9b29d',
                people: '#7fa7d6', creatures: '#c98f7f', scenery: '#5f7a4d', lights: '#f0d080', effects: '#555'};

function mmDraw(){
  if (!mmCanvas.isConnected || !W.cam) return;
  const w = mmCanvas.clientWidth, h = mmCanvas.clientHeight;
  if (!w || !h) return;
  const win = mmCanvas.ownerDocument.defaultView || window, dpr = win.devicePixelRatio || 1;
  if (mmCanvas.width !== Math.round(w * dpr) || mmCanvas.height !== Math.round(h * dpr)){ mmCanvas.width = Math.round(w * dpr); mmCanvas.height = Math.round(h * dpr); }
  const g = mmCanvas.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.fillStyle = '#0e141a'; g.fillRect(0, 0, w, h);
  const note = mmBox.querySelector('.mm-note');
  if (!S.openCell){ note.textContent = 'Open a place: the map of it shows here.'; return; }
  const z = mmScale(w, h), [cx, cy] = mmCentre(w, h, z);
  MM.view = {w, h, z, cx, cy};
  const s = (x, y) => [w / 2 + (x - cx) * z, h / 2 - (y - cy) * z];
  const cam = W.cam.position;
  if (W.outdoors && OUT.world && OUT.info){
    // the world's relief picture, asked once a world
    if (MM.imgWorld !== OUT.world){
      MM.imgWorld = OUT.world; MM.img = null;
      const img = new Image();
      img.onload = () => { if (MM.imgWorld === OUT.world) MM.img = img; };
      img.src = '/api/worldmap?id=' + encodeURIComponent(OUT.world) + '&v=' + encodeURIComponent((S.state && S.state.loaded.length) + '');
    }
    const b = OUT.info.bounds;
    if (MM.img){
      const [x0, y0] = s(b[0] * CELL, (b[3] + 1) * CELL), sc = z * CELL / MM_PX;
      g.imageSmoothingEnabled = sc < 2;
      g.drawImage(MM.img, x0, y0, MM.img.width * sc, MM.img.height * sc);
    }
    // the cell grid, the loaded cells and the one under the camera
    if (z * CELL > 14){
      g.strokeStyle = 'rgba(255,255,255,0.12)'; g.lineWidth = 1; g.beginPath();
      const ax = cx - w / 2 / z, bx = cx + w / 2 / z, ay = cy + h / 2 / z, by = cy - h / 2 / z;
      for (let x = Math.floor(ax / CELL); x <= Math.ceil(bx / CELL); x++){ const [sx] = s(x * CELL, 0); g.moveTo(sx, 0); g.lineTo(sx, h); }
      for (let y = Math.floor(by / CELL); y <= Math.ceil(ay / CELL); y++){ const [, sy] = s(0, y * CELL); g.moveTo(0, sy); g.lineTo(w, sy); }
      g.stroke();
    }
    const [hx, hy] = camCell();
    const [qx, qy] = s(hx * CELL, (hy + 1) * CELL);
    g.strokeStyle = 'rgba(240,205,135,0.85)'; g.lineWidth = 1.5; g.strokeRect(qx, qy, CELL * z, CELL * z);
    // markers
    g.font = '11px Inter, sans-serif'; g.textBaseline = 'middle';
    for (const m of OUT.info.markers || []){
      const [sx, sy] = s(m.p[0], m.p[1]);
      if (sx < -40 || sy < -10 || sx > w + 40 || sy > h + 10) continue;
      g.fillStyle = '#e9c77c'; g.strokeStyle = '#000a'; g.lineWidth = 2;
      g.beginPath(); g.arc(sx, sy, 2.8, 0, Math.PI * 2); g.fill(); g.stroke();
      if (z * CELL > 40){ g.lineWidth = 3; g.strokeStyle = '#000c'; g.strokeText(m.name, sx + 6, sy); g.fillStyle = '#f2ead8'; g.fillText(m.name, sx + 6, sy); }
    }
    note.textContent = (OUT.info.name || OUT.info.edid) + ' · cell ' + hx + ', ' + hy;
  } else {
    const p = mmPlan();
    const top = cam.z + 64;
    let shown = 0;
    if (p) for (const [grp, b] of p.items){
      // (what's above the camera is left out: a room below a ceiling, a floor below the one above)
      if (b.box.min.z > top && !(cam.z > p.box.max.z)) continue;
      const pts = b.pts.map(v => s(v.x, v.y));
      g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < 4; i++) g.lineTo(pts[i][0], pts[i][1]);
      g.closePath();
      const kind = thingKind(grp.userData.thing);
      g.fillStyle = (MM_COL[kind] || '#777') + (kind === 'buildings' ? '99' : 'cc');
      g.fill();
      g.strokeStyle = 'rgba(0,0,0,0.35)'; g.lineWidth = 0.6; g.stroke();
      shown++;
    }
    note.textContent = (S.openName || '') + (p ? ' · ' + shown + ' pieces' : '');
  }
  // the selection
  g.fillStyle = '#ffd27a';
  for (const sg of W.sel || []){ const [sx, sy] = s(sg.position.x, sg.position.y); g.beginPath(); g.arc(sx, sy, 3.2, 0, Math.PI * 2); g.fill(); }
  // the camera: an arrow the way it looks, and the view's width
  const [px, py] = s(cam.x, cam.y), a = W.yaw;
  const half = T.MathUtils.degToRad(W.cam.fov / 2) * W.cam.aspect, len = 34;
  g.fillStyle = 'rgba(240,205,135,0.16)';
  g.beginPath(); g.moveTo(px, py);
  g.lineTo(px + Math.cos(a - half) * len * 2, py - Math.sin(a - half) * len * 2);
  g.lineTo(px + Math.cos(a + half) * len * 2, py - Math.sin(a + half) * len * 2);
  g.closePath(); g.fill();
  g.save(); g.translate(px, py); g.rotate(-a);
  g.fillStyle = '#f0cd87'; g.strokeStyle = '#000'; g.lineWidth = 1.5;
  g.beginPath(); g.moveTo(9, 0); g.lineTo(-6, 6); g.lineTo(-3, 0); g.lineTo(-6, -6); g.closePath(); g.stroke(); g.fill();
  g.restore();
  // north
  g.fillStyle = '#f2ead8'; g.font = '600 11px Inter, sans-serif'; g.textAlign = 'center'; g.fillText('N', w - 12, 12); g.textAlign = 'left';
}

// (a canvas point -> game units)
function mmAt(e){
  const r = mmCanvas.getBoundingClientRect(), v = MM.view;
  if (!v) return null;
  return [v.cx + (e.clientX - r.left - v.w / 2) / v.z, v.cy - (e.clientY - r.top - v.h / 2) / v.z];
}
mmCanvas.addEventListener('click', e => {
  const at = mmAt(e);
  if (!at || !W.cam) return;
  const cam = W.cam.position;
  if (W.outdoors){
    const g0 = groundHeight(cam.x, cam.y), g1 = groundHeight(at[0], at[1]);
    const above = g0 !== null ? Math.max(160, cam.z - g0) : 320;
    cam.set(at[0], at[1], g1 !== null ? g1 + above : cam.z);
    if (g1 === null) OUT.settle = true;               // (not loaded yet: it comes down onto the ground once it is)
    outsideTick();
  } else cam.set(at[0], at[1], cam.z);
  look();
  mmDraw();
});
mmCanvas.addEventListener('wheel', e => {
  e.preventDefault();
  const v = MM.view; if (!v) return;
  MM.z = Math.max(0.0008, Math.min(2, v.z * (e.deltaY < 0 ? 1.25 : 0.8)));
  mmDraw();
}, {passive: false});
mmCanvas.addEventListener('dblclick', e => { e.preventDefault(); MM.z = null; mmDraw(); });
mmCanvas.title = 'Click: go there · Wheel: zoom · Double-click: zoom back';

function mmOpen(){ openPanel('minimap'); setTimeout(mmDraw, 50); }
// (drawn four times a second while it shows: the camera moves, things come in)
setInterval(() => { if (mmCanvas.isConnected && mmCanvas.offsetParent !== null) mmDraw(); }, 250);
// (another place: its own zoom)
{
  const _open = openCellView;
  openCellView = async function(){ MM.z = null; MM.plan = null; const r = await _open.apply(this, arguments); return r; };
  const view = MENUS.find(m => m[0] === 'View')[1];
  const mmEntry = {label: 'Minimap', key: 'Alt+M', checked: () => !!DOCK.panels.minimap && !DOCK.layout.closed.includes('minimap') && (!!sideOf('minimap') || !!DOCK.layout.float.minimap || popped('minimap')),
             run: () => { const on = !DOCK.layout.closed.includes('minimap') && (sideOf('minimap') || DOCK.layout.float.minimap || popped('minimap')); on ? closePanel('minimap') : mmOpen(); }};
  view.push(mmEntry);
  addEventListener('keydown', e => {
    if (typing(e) || e.ctrlKey || e.metaKey || e.shiftKey || !e.altKey || document.querySelector('.dlg-back')) return;
    if ((e.key || '').toLowerCase() === 'm'){ e.preventDefault(); e.stopImmediatePropagation(); mmEntry.run(); }
  }, true);
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Minimap', icon: 'compass', group: 'View', key: 'Alt+M', run: mmOpen});
    return E;
  };
}
