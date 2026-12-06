// ---------- the World Map: the whole worldspace from above, to find a place and go there ----------
// Over the Render Window (Ctrl+M, the toolbar's map button, View › World map). The worldspace's relief, its map
// markers (named as you zoom in), the cell grid when close, and where the camera is and looks. Drag to pan, wheel to
// zoom, search to find a marker; a click goes there (the camera comes down onto the ground); right-click for more.
const MAP = {on: false, world: null, info: null, img: null, cx: 0, cy: 0, z: 0.05, worlds: [], drag: null, hover: null};
const MAP_PX = 16;                 // (the picture's pixels a cell)

async function mapOpen(worldKey){
  if (!MAP.worlds.length) MAP.worlds = await get('/api/worlds');
  worldKey = worldKey || OUT.world || MAP.world || (MAP.worlds.find(w => w.edid === 'Tamriel') || MAP.worlds[0]).id;
  $('worldmap').classList.add('on'); MAP.on = true; W.paused = true;
  $('t-map').classList.add('on');
  const sel = $('wm-world');
  sel.innerHTML = MAP.worlds.map(w => `<option value="${esc(w.id)}">${esc(w.name || w.edid)} (${w.cells})</option>`).join('');
  sel.value = worldKey;
  // (loaded only if this world's picture and markers are here: Open a place sets MAP.world to go somewhere, which had
  // left the map an empty frame for a world never drawn; 6 Dec 2026)
  if (MAP.world !== worldKey || !MAP.info || !MAP.img) await mapWorld(worldKey);
  else mapDraw();
  $('wm-q').focus();
}
function mapClose(){
  $('worldmap').classList.remove('on'); MAP.on = false; W.paused = false;
  $('t-map').classList.remove('on');
}
function mapToggle(){ MAP.on ? mapClose() : mapOpen(); }

async function mapWorld(key){
  MAP.world = key; MAP.img = null;
  $('wm-busy').classList.add('on');
  MAP.info = await get('/api/world?id=' + encodeURIComponent(key));
  const img = new Image();
  img.onload = () => { MAP.img = img; $('wm-busy').classList.remove('on'); mapDraw(); };
  img.onerror = () => { $('wm-busy').classList.remove('on'); toast('The map picture couldn\'t be made', 'err'); };
  img.src = '/api/worldmap?id=' + encodeURIComponent(key) + '&v=' + encodeURIComponent((S.state && S.state.loaded.length) + '');
  // (centred on the camera when it's in this world, else on the middle, fitting the whole)
  const b = MAP.info.bounds, cv = $('wm-canvas');
  const fit = Math.min(cv.clientWidth / ((b[2] - b[0] + 1) * CELL), cv.clientHeight / ((b[3] - b[1] + 1) * CELL)) * 0.95;
  MAP.z = fit || 0.05;
  if (OUT.world === key){ MAP.cx = W.cam.position.x; MAP.cy = W.cam.position.y; MAP.z = Math.max(MAP.z, 0.04); }
  else [MAP.cx, MAP.cy] = MAP.info.middle;
  mapList();
  mapDraw();
}

// game units <-> canvas pixels (north up)
function m2s(x, y){ const cv = $('wm-canvas'); return [cv.width / 2 / devicePixelRatio + (x - MAP.cx) * MAP.z, cv.height / 2 / devicePixelRatio - (y - MAP.cy) * MAP.z]; }
function s2m(sx, sy){ const cv = $('wm-canvas'); return [MAP.cx + (sx - cv.width / 2 / devicePixelRatio) / MAP.z, MAP.cy - (sy - cv.height / 2 / devicePixelRatio) / MAP.z]; }

function mapDraw(){
  if (!MAP.on) return;
  const cv = $('wm-canvas'), dpr = devicePixelRatio, w = cv.clientWidth, h = cv.clientHeight;
  if (cv.width !== w * dpr || cv.height !== h * dpr){ cv.width = w * dpr; cv.height = h * dpr; }
  const g = cv.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.fillStyle = '#0e141a'; g.fillRect(0, 0, w, h);
  if (MAP.img && MAP.info){
    const b = MAP.info.bounds;
    const [x0, y0] = m2s(b[0] * CELL, (b[3] + 1) * CELL);
    const scale = MAP.z * CELL / MAP_PX;
    g.imageSmoothingEnabled = scale < 2;
    g.drawImage(MAP.img, x0, y0, MAP.img.width * scale, MAP.img.height * scale);
    // the cell grid when close enough to read it
    if (MAP.z * CELL > 26){
      g.strokeStyle = 'rgba(255,255,255,0.13)'; g.lineWidth = 1; g.beginPath();
      const [ax, ay] = s2m(0, 0), [bx, by] = s2m(w, h);
      for (let x = Math.floor(ax / CELL); x <= Math.ceil(bx / CELL); x++){ const [sx] = m2s(x * CELL, 0); g.moveTo(sx, 0); g.lineTo(sx, h); }
      for (let y = Math.floor(by / CELL); y <= Math.ceil(ay / CELL); y++){ const [, sy] = m2s(0, y * CELL); g.moveTo(0, sy); g.lineTo(w, sy); }
      g.stroke();
    }
    // markers: a dot each, names once there's room
    const named = MAP.z * CELL > 9;
    g.font = '12px Inter, sans-serif'; g.textBaseline = 'middle';
    for (const m of MAP.info.markers){
      const [sx, sy] = m2s(m.p[0], m.p[1]);
      if (sx < -50 || sy < -20 || sx > w + 50 || sy > h + 20) continue;
      const hot = MAP.hover === m;
      g.fillStyle = hot ? '#ffe2a0' : '#e9c77c'; g.strokeStyle = '#000a'; g.lineWidth = 2;
      g.beginPath(); g.arc(sx, sy, hot ? 5 : 3.2, 0, Math.PI * 2); g.fill(); g.stroke();
      if (named || hot){
        g.lineWidth = 3; g.strokeStyle = '#000c'; g.strokeText(m.name, sx + 7, sy);
        g.fillStyle = hot ? '#fff' : '#f2ead8'; g.fillText(m.name, sx + 7, sy);
      }
    }
    // a quest's pins (quests.js: Show on the world map), in blue, named
    for (const pin of MAP.pins || []){
      if (pin.world !== MAP.world) continue;
      const [sx, sy] = m2s(pin.p[0], pin.p[1]);
      g.fillStyle = pin.objectives.length ? '#7fd1ff' : '#a9c4d8'; g.strokeStyle = '#000c'; g.lineWidth = 2;
      g.beginPath(); g.moveTo(sx, sy - 7); g.lineTo(sx + 6, sy); g.lineTo(sx, sy + 7); g.lineTo(sx - 6, sy); g.closePath(); g.fill(); g.stroke();
      const label = pin.label + (pin.objectives.length ? ' · ' + pin.objectives[0] : '');
      g.font = '600 12px Inter, sans-serif'; g.lineWidth = 3; g.strokeStyle = '#000d'; g.strokeText(label, sx + 9, sy);
      g.fillStyle = '#dff3ff'; g.fillText(label, sx + 9, sy); g.font = '12px Inter, sans-serif';
    }
    // the camera, when it's in this world
    if (OUT.world === MAP.world){
      const [sx, sy] = m2s(W.cam.position.x, W.cam.position.y);
      g.save(); g.translate(sx, sy); g.rotate(-W.yaw + Math.PI / 2);
      g.fillStyle = '#8ec0e4'; g.strokeStyle = '#000'; g.lineWidth = 1.5;
      g.beginPath(); g.moveTo(0, -11); g.lineTo(7, 8); g.lineTo(0, 4); g.lineTo(-7, 8); g.closePath(); g.fill(); g.stroke();
      g.restore();
    }
  }
  const [mx, my] = MAP.mouse ? s2m(MAP.mouse[0], MAP.mouse[1]) : [MAP.cx, MAP.cy];
  $('wm-at').textContent = `cell ${Math.floor(mx / CELL)}, ${Math.floor(my / CELL)}` + (MAP.hover ? ' · ' + MAP.hover.name : '');
}

function mapList(){
  const q = $('wm-q').value.toLowerCase();
  const list = (MAP.info ? MAP.info.markers : []).filter(m => !q || m.name.toLowerCase().includes(q)).slice(0, 200);
  $('wm-list').innerHTML = list.map(m => `<div class="wm-row" data-i="${MAP.info.markers.indexOf(m)}">${icon('marker')}<span>${esc(m.name)}</span></div>`).join('') ||
    '<div class="empty-note">No place called that</div>';
  for (const r of $('wm-list').querySelectorAll('.wm-row')){
    const m = MAP.info.markers[+r.dataset.i];
    r.onclick = () => { MAP.cx = m.p[0]; MAP.cy = m.p[1]; MAP.z = Math.max(MAP.z, 0.03); MAP.hover = m; mapDraw(); };
    r.ondblclick = () => mapGo(m.p[0], m.p[1], m);
  }
}

// go to a point of the map: the Render Window outside there, looking as the marker faces
async function mapGo(x, y, marker){
  const world = MAP.world;
  mapClose();
  // (at a marker: a few steps back from it, looking the way it faces, so it's in view rather than in your face)
  if (marker){ const yaw = Math.PI / 2 - marker.p[3]; x -= Math.cos(yaw) * 700; y -= Math.sin(yaw) * 700; }
  const at = {p: [x, y, null, 0, 0, marker ? marker.p[3] : 0], facing: !!marker};
  if (OUT.world === world){
    W.cam.position.set(x, y, (groundHeight(x, y) ?? W.cam.position.z) + 200);
    OUT.settle = groundHeight(x, y) === null;
    if (marker){ W.yaw = Math.PI / 2 - marker.p[3]; W.pitch = -0.22; }
    return;
  }
  await busy('Going there', async () => {
    const cells = await get('/api/cells?world=' + encodeURIComponent(world));
    const cx = Math.floor(x / CELL), cy = Math.floor(y / CELL);
    const c = cells.find(k => k.x === cx && k.y === cy) || cells[0];
    await openCellView(c.id, {at});
    W.pitch = -0.22;
  });
}

// ---------- the overlay's controls ----------
(() => {
  const cv = $('wm-canvas');
  cv.addEventListener('pointerdown', e => {
    MAP.drag = {x: e.clientX, y: e.clientY, cx: MAP.cx, cy: MAP.cy, moved: 0, b: e.button};
    cv.setPointerCapture(e.pointerId);
  });
  cv.addEventListener('pointermove', e => {
    const r = cv.getBoundingClientRect();
    MAP.mouse = [e.clientX - r.left, e.clientY - r.top];
    if (MAP.drag && MAP.drag.b === 0){
      const dx = e.clientX - MAP.drag.x, dy = e.clientY - MAP.drag.y;
      MAP.drag.moved = Math.max(MAP.drag.moved, Math.abs(dx) + Math.abs(dy));
      MAP.cx = MAP.drag.cx - dx / MAP.z; MAP.cy = MAP.drag.cy + dy / MAP.z;
    }
    // the marker under the mouse
    MAP.hover = null;
    if (MAP.info) for (const m of MAP.info.markers){
      const [sx, sy] = m2s(m.p[0], m.p[1]);
      if (Math.abs(sx - MAP.mouse[0]) < 7 && Math.abs(sy - MAP.mouse[1]) < 7){ MAP.hover = m; break; }
    }
    cv.style.cursor = MAP.hover ? 'pointer' : MAP.drag ? 'grabbing' : 'crosshair';
    mapDraw();
  });
  cv.addEventListener('pointerup', e => {
    const d = MAP.drag; MAP.drag = null;
    if (!d || d.moved > 5) return;
    const r = cv.getBoundingClientRect(), [x, y] = s2m(e.clientX - r.left, e.clientY - r.top);
    if (d.b === 0) mapGo(MAP.hover ? MAP.hover.p[0] : x, MAP.hover ? MAP.hover.p[1] : y, MAP.hover);
    else if (d.b === 2){
      const m = MAP.hover;
      cmShow(e, [
        {label: m ? 'Go to ' + m.name : 'Go here', icon: 'map', quick: true, run: () => mapGo(m ? m.p[0] : x, m ? m.p[1] : y, m)},
        {label: `Show cell ${Math.floor(x / CELL)}, ${Math.floor(y / CELL)} in the Cell View`, icon: 'map', quick: true, run: async () => {
          mapClose(); openPanel('cellview'); $('cell-world').value = MAP.world; S.worldKey = MAP.world; await loadCells();
          $('cell-filter').value = Math.floor(x / CELL) + ',' + Math.floor(y / CELL); drawCells();
        }},
        {label: 'Copy the console line (cow)', icon: 'copy', group: 'Copy', gicon: 'copy', run: () => copyText(`cow ${MAP.info.edid} ${Math.floor(x / CELL)} ${Math.floor(y / CELL)}`)},
      ]);
    }
  });
  cv.addEventListener('contextmenu', e => e.preventDefault());
  cv.addEventListener('wheel', e => {
    e.preventDefault();
    const r = cv.getBoundingClientRect(), sx = e.clientX - r.left, sy = e.clientY - r.top;
    const [ax, ay] = s2m(sx, sy);
    MAP.z = Math.max(0.004, Math.min(2, MAP.z * (e.deltaY < 0 ? 1.25 : 0.8)));
    const [bx, by] = s2m(sx, sy);
    MAP.cx += ax - bx; MAP.cy += ay - by;
    mapDraw();
  }, {passive: false});
  new ResizeObserver(mapDraw).observe(cv);
  $('wm-world').onchange = e => mapWorld(e.target.value);
  $('wm-q').oninput = mapList;
  $('wm-q').onkeydown = e => {
    if (e.key === 'Enter'){ const r = $('wm-list').querySelector('.wm-row'); if (r) r.ondblclick(); }
    if (e.key === 'Escape'){ e.stopPropagation(); mapClose(); }
  };
  $('wm-close').onclick = mapClose;
  $('t-map').onclick = mapToggle;
  $('t-borders').onclick = toggleBorders;
  addEventListener('keydown', e => {
    if (typing(e) && e.target !== $('wm-q')) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'm'){ e.preventDefault(); mapToggle(); }
    else if (e.key === 'Escape' && MAP.on && !CM.el){ mapClose(); }
  });
  setInterval(() => { if (MAP.on && OUT.world === MAP.world) mapDraw(); }, 500);
})();
