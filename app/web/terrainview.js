// ---------- Terrain view (10 Dec 2026, the owner: "we dont really have a good view mode for terrain editing, or top
// down editing of any kind"): View › Terrain view (F8) turns the Render Window into a plan of the ground outside:
// an orthographic camera straight down (north up), ground drawn further out, placed things hidden unless asked, and
// overlays drawn over each cell's ground: shading, contour lines, slope colours (green flat … red past 35 degrees,
// where Cliffs goes), height bands, the cell grid. Perspective splits the view: the plan on the left, on the right the
// same spot seen at an angle (drag to turn round it, wheel to come closer). The Ground, Land and Road tools work in
// both panes (ray() asks the pane under the mouse). Right or middle drag pans the plan, the wheel zooms, WASD pans,
// Q / E zoom. Height and slope under the mouse in the status bar. ----------
const TERRV = Object.assign({shade: true, contours: true, step: 512, slope: true, height: false, cells: true, things: false, split: false},
  (() => { try { return JSON.parse(localStorage.getItem('skyforge-terrainview') || '{}'); } catch (e){ return {}; } })(),
  {on: false, span: 20000, cx: 0, cy: 0, cam: null, keys: {}, drag: null, landR: null, prev: null, yaw: -2.3, pitch: 0.55,
   dist: 9000, queue: new Set(), last: 0});
function tvSave(){
  const {shade, contours, step, slope, height, cells, things, split} = TERRV;
  localStorage.setItem('skyforge-terrainview', JSON.stringify({shade, contours, step, slope, height, cells, things, split}));
}
const TV_RANGE = 7;                     // (cells round the middle whose ground is drawn: 15 x 15)
const TV_PX = 256;                      // (an overlay's pixels across a cell: 16 units a pixel)

function tvToggle(){
  if (TERRV.on) return tvOff();
  if (!OUT.world) return toast('Terrain view is for the ground outside: open a place outside first');
  TERRV.on = true;
  TERRV.prev = {p: W.cam.position.clone(), yaw: W.yaw, pitch: W.pitch, aspect: W.cam.aspect};
  TERRV.cx = W.cam.position.x; TERRV.cy = W.cam.position.y;
  TERRV.cam = new T.OrthographicCamera(-1, 1, 1, -1, 1, 600000);
  TERRV.cam.up.set(0, 1, 0);
  TERRV.landR = LAND_R; LAND_R = Math.max(LAND_R, TV_RANGE);
  if (typeof outsideTick === 'function') outsideTick();
  for (const c of OUT.cells.values()) TERRV.queue.add(c);
  tvBar(); tvSay('');
  toast('Terrain view: right-drag pans, wheel zooms, F8 goes back.', 'info', 3000);
}
function tvOff(){
  TERRV.on = false;
  for (const c of OUT.cells.values()) tvOverlayDrop(c);
  if (TERRV.landR !== null){ LAND_R = TERRV.landR; TERRV.landR = null; }
  const p = TERRV.prev;
  if (p){
    // (back over the spot the plan was looking at, as high above its ground as the camera was above the old spot's)
    const gz = (x, y) => {
      const r = new T.Raycaster(new T.Vector3(x, y, 200000), new T.Vector3(0, 0, -1));
      const h = r.intersectObjects([...(W.lands || [])], true)[0]; return h ? h.point.z : null;
    };
    const was = gz(p.p.x, p.p.y), now = gz(TERRV.cx, TERRV.cy);
    const z = was !== null && now !== null ? now + Math.max(150, p.p.z - was) : p.p.z;
    W.cam.position.set(TERRV.cx, TERRV.cy, z);
    W.yaw = p.yaw; W.pitch = p.pitch;
  }
  const el = W.ren.domElement; W.cam.aspect = el.clientWidth / Math.max(1, el.clientHeight); W.cam.updateProjectionMatrix();
  if (W.group) W.group.visible = true;
  if (W.gizmo) W.gizmo.enabled = true;
  const b = $('tvbar'); if (b) b.remove();
  tvSay('');
}

// ---- the overlay over one cell's ground ----
function tvOverlayDrop(c){
  const o = c.land && c.land.userData.tvOv;
  if (o){
    for (const k of o.children){ k.geometry.dispose(); k.material.dispose(); }
    c.land.remove(o); o.geometry.dispose(); o.material.map.dispose(); o.material.dispose(); c.land.userData.tvOv = null;
  }
}
const TV_SLOPE = [[12, [151, 196, 89]], [25, [250, 199, 117]], [35, [240, 149, 123]], [90, [226, 75, 74]]];
function tvOverlay(c){
  tvOverlayDrop(c);
  if (!TERRV.on || !c.land || !c.data || !c.data.land) return;
  const H = c.data.land.h, N = TV_PX, per = 4096 / (N - 1);
  const coloured = TERRV.slope || TERRV.height;
  if (!coloured && !TERRV.shade && !TERRV.contours && !TERRV.cells) return;
  const hAt = (fx, fy) => {
    const k = Math.min(31, Math.floor(fx)), r = Math.min(31, Math.floor(fy)), tx = fx - k, ty = fy - r;
    const p = (rr, kk) => H[rr * 33 + kk];
    return (p(r, k) * (1 - tx) + p(r, k + 1) * tx) * (1 - ty) + (p(r + 1, k) * (1 - tx) + p(r + 1, k + 1) * tx) * ty;
  };
  const hs = new Float32Array(N * N);
  for (let py = 0; py < N; py++) for (let px = 0; px < N; px++) hs[py * N + px] = hAt(px / (N - 1) * 32, (N - 1 - py) / (N - 1) * 32);
  const cv = document.createElement('canvas'); cv.width = cv.height = N;
  const g = cv.getContext('2d'), img = g.createImageData(N, N), d = img.data;
  const lo = TERRV.hlo, hi = TERRV.hhi;
  const wl = c.data.water !== undefined && c.data.water !== null ? c.data.water : null;
  const L = [-0.5, 0.5, 0.7071];                       // (light from the north-west, as maps shade)
  for (let py = 0; py < N; py++) for (let px = 0; px < N; px++){
    const n = py * N + px, h = hs[n];
    const hx = (hs[py * N + Math.min(N - 1, px + 1)] - hs[py * N + Math.max(0, px - 1)]) / (2 * per);
    const hy = (hs[Math.max(0, py - 1) * N + px] - hs[Math.min(N - 1, py + 1) * N + px]) / (2 * per);
    let r = 0, gg = 0, b = 0, a = 0;
    if (TERRV.slope){
      const deg = Math.atan(Math.hypot(hx, hy)) * 180 / Math.PI;
      const col = (TV_SLOPE.find(s => deg < s[0]) || TV_SLOPE[3])[1];
      [r, gg, b] = col; a = 0.55;
    } else if (TERRV.height){
      // (low blue-green through yellow to high red-brown over what's in view; every other step a little lighter)
      const t = Math.max(0, Math.min(1, (h - lo) / Math.max(1, hi - lo)));
      const R = [[40, 120, 140], [110, 170, 90], [230, 210, 110], [200, 120, 70], [140, 80, 70]];
      const f = t * (R.length - 1), i = Math.min(R.length - 2, Math.floor(f)), u = f - i;
      const lit = Math.floor(h / TERRV.step) % 2 ? 1.12 : 0.92;
      r = (R[i][0] * (1 - u) + R[i + 1][0] * u) * lit; gg = (R[i][1] * (1 - u) + R[i + 1][1] * u) * lit;
      b = (R[i][2] * (1 - u) + R[i + 1][2] * u) * lit; a = 0.6;
    }
    if (TERRV.shade){
      const nl = Math.hypot(hx, hy, 1), sh = Math.max(0, (-hx * L[0] - hy * L[1] + L[2]) / nl);
      const dark = (1 - sh) * 0.55;
      // (black over what's there, by how much the slope faces away from the light)
      r *= (1 - dark); gg *= (1 - dark); b *= (1 - dark); a = a + dark * (1 - a);
    }
    if (TERRV.contours){
      // (a smooth line: how many pixels this point lies from the nearest contour height, by the slope here)
      const st = TERRV.step, near = Math.round(h / st), off = Math.abs(h - near * st);
      // (dead-flat ground lying at a contour's height has no line through it: it had come out a dark patch)
      const rise = Math.hypot(hx, hy) * per, px1 = rise < 0.05 ? 99 : off / rise;
      const major = near % 4 === 0, w = major ? 1.4 : 0.9, k = Math.max(0, Math.min(1, w + 0.5 - px1));
      if (k > 0){
        const la = (major ? 0.9 : 0.6) * k;
        r = r * (1 - la) + 25 * la; gg = gg * (1 - la) + 25 * la; b = b * (1 - la) + 25 * la; a = a + la * (1 - a);
      }
    }
    if (wl !== null && h < wl){                         // (under the cell's water: blue, deeper darker)
      const t = Math.min(1, (wl - h) / 600);
      r = 70 - 40 * t; gg = 140 - 60 * t; b = 220 - 60 * t; a = 0.8;
    }
    d[n * 4] = r; d[n * 4 + 1] = gg; d[n * 4 + 2] = b; d[n * 4 + 3] = Math.round(a * 255);
  }
  g.putImageData(img, 0, 0);
  const tex = new T.CanvasTexture(cv);
  tex.magFilter = T.LinearFilter; tex.minFilter = T.LinearFilter;
  const pos = [], uv = [], idx = [];
  const x0 = c.x * CELL, y0 = c.y * CELL;
  for (let r = 0; r < 33; r++) for (let k = 0; k < 33; k++){ pos.push(x0 + k * 128, y0 + r * 128, H[r * 33 + k] + 2); uv.push(k / 32, r / 32); }
  for (let r = 0; r < 32; r++) for (let k = 0; k < 32; k++){ const a0 = r * 33 + k; idx.push(a0, a0 + 1, a0 + 34, a0, a0 + 34, a0 + 33); }
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx);
  const m = new T.Mesh(geo, new T.MeshBasicMaterial({map: tex, transparent: true, depthWrite: false, polygonOffset: true,
                                                     polygonOffsetFactor: -4, polygonOffsetUnits: -4, fog: false}));
  m.renderOrder = 30;
  m.raycast = () => {};                                  // (picking reads the ground under it)
  if (TERRV.cells){                                      // (the cell's edges as lines: sharp at any zoom)
    const e = [], at = (r, k) => [x0 + k * 128, y0 + r * 128, H[r * 33 + k] + 6];
    for (let i = 0; i < 32; i++){
      e.push(...at(0, i), ...at(0, i + 1), ...at(32, i), ...at(32, i + 1), ...at(i, 0), ...at(i + 1, 0), ...at(i, 32), ...at(i + 1, 32));
    }
    const lg = new T.BufferGeometry(); lg.setAttribute('position', new T.Float32BufferAttribute(e, 3));
    const ln = new T.LineSegments(lg, new T.LineBasicMaterial({color: 0xffdc78, transparent: true, opacity: 0.85, depthWrite: false, fog: false}));
    ln.renderOrder = 31; ln.raycast = () => {};
    m.add(ln);
  }
  c.land.add(m);
  c.land.userData.tvOv = m;
}
function tvRedrawAll(){
  if (!TERRV.on) return;
  tvHeights();
  for (const c of OUT.cells.values()) TERRV.queue.add(c);
}
// (height bands spread over what's on show)
// (over the cells in view, so the ground looked at uses the whole range; 2nd and 98th of every hundred heights, so one peak
// at the edge doesn't flatten the rest)
function tvHeights(){
  const half = Math.max(CELL, TERRV.span || 20000) * 0.6, xs = [];
  for (const c of OUT.cells.values()){
    const h = c.data && c.data.land && c.data.land.h; if (!h) continue;
    const mx = (c.x + 0.5) * CELL, my = (c.y + 0.5) * CELL;
    if (Math.abs(mx - TERRV.cx) > half + CELL / 2 || Math.abs(my - TERRV.cy) > half + CELL / 2) continue;
    for (let i = 0; i < h.length; i += 5) xs.push(h[i]);
  }
  if (!xs.length){ TERRV.hlo = 0; TERRV.hhi = 1; return; }
  xs.sort((a, b) => a - b);
  TERRV.hlo = xs[Math.floor(xs.length * 0.02)]; TERRV.hhi = xs[Math.floor(xs.length * 0.98)];
  if (TERRV.hhi - TERRV.hlo < 64) TERRV.hhi = TERRV.hlo + 64;
}
// (Heights: once the plan rests after a pan or zoom that changes what's in view, the bands are spread again)
function tvHeightsSettle(){
  if (!TERRV.on || !TERRV.height) return;
  clearTimeout(TERRV.hTimer);
  TERRV.hTimer = setTimeout(() => {
    const lo = TERRV.hlo, hi = TERRV.hhi; tvHeights();
    if (Math.abs(TERRV.hlo - lo) + Math.abs(TERRV.hhi - hi) > (hi - lo) * 0.15) for (const c of OUT.cells.values()) TERRV.queue.add(c);
  }, 600);
}

// ---- the bar of switches over the view ----
function tvBar(){
  let b = $('tvbar');
  if (!b){ b = document.createElement('div'); b.id = 'tvbar'; $('view').appendChild(b); }
  const chip = (k, l, t) => `<button class="${TERRV[k] ? 'on' : ''}" data-tv="${k}" title="${t}">${l}</button>`;
  b.innerHTML = `<b>Terrain</b>` + chip('shade', 'Shading', 'Hills shaded as if lit from the north-west.') +
    chip('contours', 'Contours', 'A line every step of height, chosen beside it; every fourth darker.') +
    `<select data-tv="step" title="Height between contour lines">${[128, 256, 512, 1024].map(v => `<option value="${v}" ${TERRV.step === v ? 'selected' : ''}>${v}</option>`).join('')}</select>` +
    chip('slope', 'Slope', 'Green flat, yellow walkable, red past 35 degrees.') +
    chip('height', 'Heights', 'Low to high in colour, spread over what is on screen.') + chip('cells', 'Cells', 'The cell grid.') +
    chip('things', 'Things', 'Show placed things and let them be clicked.') + chip('split', 'Perspective', 'Split the view: the map and the same spot at an angle.') +
    `<button class="ib" data-tv="close" title="Back to the usual view. F8.">${icon('x')}</button>`;
  b.onclick = e => {
    const k = e.target.closest('[data-tv]'); if (!k || k.tagName === 'SELECT') return;
    if (k.dataset.tv === 'close') return tvOff();
    if (k.dataset.tv === 'slope' && !TERRV.slope) TERRV.height = false;
    if (k.dataset.tv === 'height' && !TERRV.height) TERRV.slope = false;
    TERRV[k.dataset.tv] = !TERRV[k.dataset.tv]; tvSave(); tvBar();
    if (!['things', 'split'].includes(k.dataset.tv)) tvRedrawAll();
    if (k.dataset.tv === 'split' && !TERRV.split){ const el = W.ren.domElement; W.cam.aspect = el.clientWidth / Math.max(1, el.clientHeight); W.cam.updateProjectionMatrix(); }
  };
  b.querySelector('select').onchange = e => { TERRV.step = +e.target.value; tvSave(); tvRedrawAll(); };
}
function tvSay(t){
  let el = $('st-tv');
  if (!el){ el = document.createElement('span'); el.id = 'st-tv'; const st = $('status'); if (st) st.insertBefore(el, st.firstChild); }
  el.textContent = t;
}

// ---- where things are on screen, by pane ----
function tvPaneAt(clientX){
  const r = W.ren.domElement.getBoundingClientRect();
  return TERRV.split && clientX - r.left > r.width / 2 ? 'persp' : 'plan';
}
function tvScreenOf(p, pane){
  const r = W.ren.domElement.getBoundingClientRect(), half = r.width / 2;
  pane = pane || TERRV.pane || 'plan';
  const persp = TERRV.split && pane === 'persp';
  const v = p.clone().project(persp ? W.cam : TERRV.cam);
  const left = persp ? r.left + half : r.left, width = TERRV.split ? half : r.width;
  return {x: left + (v.x + 1) / 2 * width, y: r.top + (1 - v.y) / 2 * r.height, behind: v.z > 1 || v.z < -1};
}
// ---- cameras: the plan, and the angled view round the same spot ----
function tvFrame(w, h){
  const K = TERRV.keys, now = performance.now(), dt = Math.min(0.1, (now - (TERRV.last || now)) / 1000);
  TERRV.last = now;
  const sp = TERRV.span * 0.8 * dt;
  if (K.w) TERRV.cy += sp; if (K.s) TERRV.cy -= sp; if (K.d) TERRV.cx += sp; if (K.a) TERRV.cx -= sp;
  if (K.q) TERRV.span = Math.min(200000, TERRV.span * (1 + dt)); if (K.e) TERRV.span = Math.max(1024, TERRV.span * (1 - dt * 0.8));
  if (K.w || K.s || K.a || K.d || K.q || K.e) tvHeightsSettle();
  const a = w / Math.max(1, h), s = TERRV.span / 2, cam = TERRV.cam;
  cam.left = -s * a; cam.right = s * a; cam.top = s; cam.bottom = -s;
  cam.position.set(TERRV.cx, TERRV.cy, 300000); cam.lookAt(TERRV.cx, TERRV.cy, 0);
  cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  // (the usual camera follows: the cells round the plan's middle are the ones loaded; split, it looks at that middle)
  const gz = (typeof groundHeight === 'function' && groundHeight(TERRV.cx, TERRV.cy)) || 0;
  if (TERRV.split){
    const cp = Math.cos(TERRV.pitch), d = TERRV.dist;
    W.cam.position.set(TERRV.cx + Math.cos(TERRV.yaw) * cp * d, TERRV.cy + Math.sin(TERRV.yaw) * cp * d, gz + Math.sin(TERRV.pitch) * d);
    W.yaw = TERRV.yaw + Math.PI; W.pitch = -TERRV.pitch;
    W.cam.lookAt(TERRV.cx, TERRV.cy, gz);
  } else {
    W.cam.position.set(TERRV.cx, TERRV.cy, gz + 3000); W.yaw = Math.PI / 2; W.pitch = -1.5;
  }
}

(() => {
  // (drawn: the plan alone, or the plan left and the angled view right; no fog in the plan, things as asked)
  const _render = W.ren.render.bind(W.ren);
  W.ren.render = function(scene, cam){
    if (!TERRV.on || scene !== W.scene || cam !== W.cam) return _render(scene, cam);
    const el = W.ren.domElement, w = el.clientWidth, h = el.clientHeight, fog = scene.fog;
    if (W.group) W.group.visible = !!TERRV.things;
    const gz = W.gizmo && W.gizmo.visible;
    if (W.gizmo) W.gizmo.visible = false;               // (its handles are sized and picked for the usual camera)
    if (!TERRV.split){
      tvFrame(w, h);
      scene.fog = null; _render(scene, TERRV.cam); scene.fog = fog;
      if (W.gizmo) W.gizmo.visible = gz;
      return;
    }
    const hw = Math.floor(w / 2);
    tvFrame(hw, h);
    W.ren.setScissorTest(true);
    W.ren.setViewport(0, 0, hw, h); W.ren.setScissor(0, 0, hw, h);
    scene.fog = null; _render(scene, TERRV.cam); scene.fog = fog;
    W.cam.aspect = (w - hw) / Math.max(1, h); W.cam.updateProjectionMatrix();
    W.ren.setViewport(hw, 0, w - hw, h); W.ren.setScissor(hw, 0, w - hw, h);
    if (W.gizmo) W.gizmo.visible = gz;
    _render(scene, W.cam);
    W.ren.setViewport(0, 0, w, h); W.ren.setScissorTest(false);
  };
  // ("round the camera" in the Terrain view = round the plan's middle: the Land card's area, ground streaming)
  const _cc = camCell;
  camCell = function(){ return TERRV.on ? [Math.floor(TERRV.cx / CELL), Math.floor(TERRV.cy / CELL)] : _cc(); };
  // (things hidden: none can be clicked or boxed either)
  const _pk = pickable;
  pickable = function(except){ return TERRV.on && !TERRV.things ? [] : _pk(except); };
  // (picking asks the pane under the mouse)
  const _ray = ray;
  ray = function(e){
    if (!TERRV.on || !TERRV.cam) return _ray(e);
    const rect = W.ren.domElement.getBoundingClientRect(), half = rect.width / 2;
    const right = TERRV.split && e.clientX - rect.left > half;
    const left = right ? rect.left + half : rect.left, width = TERRV.split ? half : rect.width;
    const r = new T.Raycaster();
    r.setFromCamera({x: (e.clientX - left) / width * 2 - 1, y: -(e.clientY - rect.top) / rect.height * 2 + 1}, right ? W.cam : TERRV.cam);
    return r;
  };
  const inPlan = e => { const r = W.ren.domElement.getBoundingClientRect(); return !TERRV.split || e.clientX - r.left <= r.width / 2; };
  const onView = e => W.ren && e.target === W.ren.domElement;
  addEventListener('wheel', e => {
    if (!TERRV.on || !onView(e) || e.ctrlKey || e.altKey || e.shiftKey) return;
    e.preventDefault(); e.stopImmediatePropagation();
    const f = e.deltaY > 0 ? 1.15 : 1 / 1.15;
    if (inPlan(e)){
      // (zoomed round the point under the mouse)
      const r = W.ren.domElement.getBoundingClientRect(), width = TERRV.split ? r.width / 2 : r.width;
      const ux = ((e.clientX - r.left) / width - 0.5) * TERRV.span * width / r.height, uy = (0.5 - (e.clientY - r.top) / r.height) * TERRV.span;
      const ns = Math.max(1024, Math.min(200000, TERRV.span * f)), k = 1 - ns / TERRV.span;
      TERRV.cx += ux * k; TERRV.cy += uy * k; TERRV.span = ns; tvHeightsSettle();
    } else TERRV.dist = Math.max(800, Math.min(120000, TERRV.dist * f));
  }, {capture: true, passive: false});
  addEventListener('pointerdown', e => {
    if (!TERRV.on || !onView(e) || (e.button !== 2 && e.button !== 1)) return;
    e.preventDefault(); e.stopImmediatePropagation();
    TERRV.drag = {x: e.clientX, y: e.clientY, plan: inPlan(e), moved: 0};
  }, true);
  addEventListener('pointermove', e => {
    if (!TERRV.on) return;
    const D = TERRV.drag;
    if (D){
      const dx = e.clientX - D.x, dy = e.clientY - D.y; D.x = e.clientX; D.y = e.clientY; D.moved += Math.abs(dx) + Math.abs(dy);
      if (D.plan){ const per = TERRV.span / W.ren.domElement.getBoundingClientRect().height; TERRV.cx -= dx * per; TERRV.cy += dy * per; tvHeightsSettle(); }
      else { TERRV.yaw -= dx * 0.008; TERRV.pitch = Math.max(0.08, Math.min(1.5, TERRV.pitch + dy * 0.006)); }
      e.stopImmediatePropagation();
      return;
    }
    if (!onView(e)) return;
    TERRV.pane = tvPaneAt(e.clientX);
    if (W.gizmo) W.gizmo.enabled = TERRV.pane === 'persp';
    const hit = ray(e).intersectObjects(W.lands ? [...W.lands] : [], true)[0];
    if (!hit){ tvSay(''); return; }
    const x = hit.point.x, y = hit.point.y, z = groundHeight(x, y);
    if (z === null){ tvSay(''); return; }
    const ex = groundHeight(x + 64, y), wx = groundHeight(x - 64, y), ny = groundHeight(x, y + 64), sy = groundHeight(x, y - 64);
    const deg = [ex, wx, ny, sy].includes(null) ? null : Math.atan(Math.hypot((ex - wx) / 128, (ny - sy) / 128)) * 180 / Math.PI;
    tvSay('Height ' + Math.round(z).toLocaleString() + (deg === null ? '' : ' · slope ' + Math.round(deg) + '°') +
      ' · cell ' + Math.floor(x / CELL) + ', ' + Math.floor(y / CELL));
  }, true);
  addEventListener('pointerup', e => { if (TERRV.drag){ TERRV.dragMoved = TERRV.drag.moved > 4; TERRV.drag = null; e.stopImmediatePropagation(); } }, true);
  addEventListener('contextmenu', e => { if (TERRV.on && TERRV.dragMoved){ TERRV.dragMoved = false; e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  const PAN = {w: 'w', a: 'a', s: 's', d: 'd', q: 'q', e: 'e'};
  addEventListener('keydown', e => {
    if (e.key === 'F8' && !e.ctrlKey && !e.altKey && !typing(e)){ e.preventDefault(); return tvToggle(); }
    if (!TERRV.on || typing(e) || e.ctrlKey || e.altKey || e.metaKey || document.querySelector('.dlg-back')) return;
    const k = PAN[(e.key || '').toLowerCase()];
    if (k){ TERRV.keys[k] = true; e.preventDefault(); e.stopImmediatePropagation(); }
    else if (e.key === 'Escape' && !W.sel.length) tvOff();
  }, true);
  addEventListener('keyup', e => { const k = PAN[(e.key || '').toLowerCase()]; if (k) TERRV.keys[k] = false; }, true);
  addEventListener('blur', () => { TERRV.keys = {}; });
  // (overlays follow the ground: a brush stroke, an Undo, a cell coming into reach)
  const _rebuild = landRebuild;
  landRebuild = function(c){ _rebuild(c); if (TERRV.on) tvOverlay(c); };
  setInterval(() => {
    if (!TERRV.on) return;
    if (!OUT.world){ tvOff(); return; }
    if (TERRV.hlo === undefined) tvHeights();
    for (const c of OUT.cells.values()) if (c.land && !c.land.userData.tvOv) TERRV.queue.add(c);
    let n = 0;
    for (const c of TERRV.queue){ TERRV.queue.delete(c); if (OUT.cells.has(c.x + ',' + c.y)) tvOverlay(c); if (++n >= 6) break; }
  }, 120);
  const st = document.createElement('style');
  st.textContent = `#tvbar{position:absolute;top:44px;left:8px;right:8px;margin:0 auto;width:max-content;max-width:calc(100% - 16px);z-index:4;
    display:flex;flex-wrap:wrap;justify-content:center;gap:4px;align-items:center;padding:4px 6px;background:var(--panel2);
    border:1px solid var(--line);border-radius:8px;font-size:12px;white-space:nowrap}
#tvbar b{margin:0 4px;color:var(--accent)}#tvbar button{padding:2px 8px}#tvbar button.on{border-color:var(--accent);color:var(--accent)}
#tvbar select{padding:1px 4px}#st-tv{color:var(--accent)}`;
  document.head.appendChild(st);
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'Terrain view', key: 'F8', checked: () => TERRV.on, run: tvToggle});
  const _ve = viewEntries;
  viewEntries = (key, point) => {
    const E = _ve(key, point);
    if (OUT.world) E.push({label: 'Terrain view', icon: 'map', group: 'View', key: 'F8', checked: TERRV.on, run: tvToggle});
    return E;
  };
  const ks = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Getting around');
  if (ks) ks[1].push(['F8', 'Terrain view: a plan of the ground, with overlays']);
})();
