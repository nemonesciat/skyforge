// Water flow (World › Water flow…, Alt+W; CK parity, 4 Dec 2026: the Creation Kit's landscape Water Flow Mode with its
// Adjust Flow Direction / Speed / Scale brushes). Outdoors, the flow maps of the cells round the camera are drawn as
// arrows on the water (waterflow.py: one 64 x 64 picture a cell, R / G the direction (east, north), A the speed, B the
// pattern's size; first row north). With the card open, dragging over the water paints: Direction turns the flow the way
// the brush moves, Speed and Scale bring A / B toward the card's value; strength and size as the Ground card's. A stroke
// is one Undo; Save writes the painted cells' maps beside the plugin. Water types without Enable Flowmap don't use them.
const WF = {open: false, mode: 'dir', size: 512, strength: 0.5, speed: 255, scale: 255, cells: new Map(), group: null,
  ring: null, stroke: null, drawAt: 0, token: 0};
const WF_SIDE = 64, WF_PX = 4096 / 64;

function wfKey(x, y){ return x + ',' + y; }
function wfWaterCells(){
  if (!W.outdoors || typeof OUT === 'undefined' || !OUT.world) return [];
  const [cx, cy] = camCell();
  return [...OUT.cells.values()].filter(c => c.data && c.water && Math.abs(c.x - cx) <= 1 && Math.abs(c.y - cy) <= 1);
}
async function wfFetch(cells){
  const want = cells.filter(c => !WF.cells.has(wfKey(c.x, c.y)));
  if (!want.length) return;
  const token = WF.token;
  let r;
  try { r = await get('/api/waterflow?world=' + encodeURIComponent(OUT.world) + '&cells=' + want.map(c => wfKey(c.x, c.y)).join(';')); } catch (e) { return; }
  if (token !== WF.token) return;
  for (const [k, v] of Object.entries(r.cells || {})){
    const bin = atob(v.px), px = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) px[i] = bin.charCodeAt(i);
    WF.cells.set(k, {px, game: v.game, edited: v.edited, water: v.water || null});
  }
}
// (the card's line about the water under the camera: its water type, and whether that type uses flow maps at all;
// a click opens the type, whose Enable flowmap is in its Record panel)
function wfWaterNote(){
  const el = $('wf-water'); if (!el) return;
  const [cx, cy] = W.outdoors ? camCell() : [0, 0];
  const m = WF.cells.get(wfKey(cx, cy)), w = m && m.water;
  const sig = w ? w.key + (w.flowmap ? 1 : 0) : '-';
  if (el.dataset.sig === sig) return;
  el.dataset.sig = sig;
  el.innerHTML = !w ? 'No water here' : `Water here: <a class="fl" data-go="${esc(w.key)}" title="Open the water type">${esc(w.name)}</a> · ` +
    (w.flowmap ? 'uses flow maps' : '<b>Enable flowmap is off</b>: the game ignores its flow map');
  const a = el.querySelector('[data-go]');
  if (a) a.onclick = () => { openPanel('record'); showRecord(a.dataset.go); };
}
// (arrows every 4 points: from the point the way the water moves, as long as it's fast; a little head at the tip)
function wfDraw(){
  if (WF.group){ W.scene.remove(WF.group); WF.group.traverse(o => { if (o.geometry) o.geometry.dispose(); }); WF.group = null; }
  if (!WF.open) return;
  const pos = [], col = [];
  for (const c of wfWaterCells()){
    const m = WF.cells.get(wfKey(c.x, c.y)); if (!m) continue;
    const z = c.data.water + 6;
    for (let row = 2; row < WF_SIDE; row += 4) for (let cl = 2; cl < WF_SIDE; cl += 4){
      const i = (row * WF_SIDE + cl) * 4;
      let dx = m.px[i] / 127.5 - 1, dy = m.px[i + 1] / 127.5 - 1;
      const L = Math.hypot(dx, dy) || 1; dx /= L; dy /= L;
      const sp = m.px[i + 3] / 255, len = 40 + 140 * sp;
      const x = c.x * 4096 + (cl + 0.5) * WF_PX, y = c.y * 4096 + (WF_SIDE - row - 0.5) * WF_PX;
      const tx = x + dx * len, ty = y + dy * len;
      pos.push(x, y, z, tx, ty, z,
        tx, ty, z, tx - dx * 30 + dy * 18, ty - dy * 30 - dx * 18, z,
        tx, ty, z, tx - dx * 30 - dy * 18, ty - dy * 30 + dx * 18, z);
      const k = 0.35 + 0.65 * sp, edited = m.edited ? 1 : 0;
      for (let n = 0; n < 6; n++) col.push(k * (edited ? 1 : 0.55), k * (edited ? 0.8 : 0.85), k);
    }
  }
  if (!pos.length) return;
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  geo.setAttribute('color', new T.Float32BufferAttribute(col, 3));
  WF.group = new T.LineSegments(geo, new T.LineBasicMaterial({vertexColors: true, depthTest: false, transparent: true}));
  WF.group.renderOrder = 30;
  W.scene.add(WF.group);
}
async function wfRefresh(){
  if (!WF.open) return;
  await wfFetch(wfWaterCells());
  wfDraw();
  wfWaterNote();
}

// ---------- the brush ----------
// (where the mouse meets the water: the plane at the camera's cell's water level, then the level of the cell hit)
function wfHit(e){
  const r = ray(e), cells = wfWaterCells();
  if (!cells.length) return null;
  const [cx, cy] = camCell();
  let lvl = (cells.find(c => c.x === cx && c.y === cy) || cells[0]).data.water, p = null;
  for (let k = 0; k < 2; k++){
    p = r.ray.intersectPlane(new T.Plane(new T.Vector3(0, 0, 1), -lvl), new T.Vector3());
    if (!p) return null;
    const c = cells.find(c => c.x === Math.floor(p.x / 4096) && c.y === Math.floor(p.y / 4096));
    if (!c) return null;
    if (Math.abs(c.data.water - lvl) < 1) break;
    lvl = c.data.water;
  }
  return p;
}
function wfRing(p){
  if (!WF.ring){
    const pts = [];
    for (let i = 0; i <= 48; i++){ const a = i / 48 * Math.PI * 2; pts.push(new T.Vector3(Math.cos(a), Math.sin(a), 0)); }
    WF.ring = new T.Line(new T.BufferGeometry().setFromPoints(pts), new T.LineBasicMaterial({color: 0x7fd0ff, depthTest: false, transparent: true}));
    WF.ring.renderOrder = 31; W.scene.add(WF.ring);
  }
  WF.ring.visible = !!p;
  if (p){ WF.ring.position.set(p.x, p.y, p.z + 8); WF.ring.scale.setScalar(WF.size); }
}
function wfPaint(p, move){
  const r = WF.size, s = WF.strength;
  let tx = 0, ty = 0;
  if (WF.mode === 'dir'){
    const L = Math.hypot(move.x, move.y);
    if (L < 1) return;
    tx = move.x / L; ty = move.y / L;
  }
  for (let cy = Math.floor((p.y - r) / 4096); cy <= Math.floor((p.y + r) / 4096); cy++)
    for (let cx = Math.floor((p.x - r) / 4096); cx <= Math.floor((p.x + r) / 4096); cx++){
      const m = WF.cells.get(wfKey(cx, cy)); if (!m) continue;
      let touched = false;
      for (let row = 0; row < WF_SIDE; row++) for (let cl = 0; cl < WF_SIDE; cl++){
        const x = cx * 4096 + (cl + 0.5) * WF_PX, y = cy * 4096 + (WF_SIDE - row - 0.5) * WF_PX;
        const d = Math.hypot(x - p.x, y - p.y);
        if (d > r) continue;
        const w = s * (1 - d / r) * (1 - d / r) * 0.5 + s * 0.15 * (d < r ? 1 : 0);
        const i = (row * WF_SIDE + cl) * 4;
        if (WF.mode === 'dir'){
          let dx = m.px[i] / 127.5 - 1, dy = m.px[i + 1] / 127.5 - 1;
          dx += (tx - dx) * w; dy += (ty - dy) * w;
          const L = Math.hypot(dx, dy) || 1;
          m.px[i] = Math.round((dx / L + 1) * 127.5); m.px[i + 1] = Math.round((dy / L + 1) * 127.5);
        } else {
          const ch = WF.mode === 'speed' ? 3 : 2, want = WF.mode === 'speed' ? WF.speed : WF.scale;
          m.px[i + ch] = Math.round(m.px[i + ch] + (want - m.px[i + ch]) * Math.min(1, w * 2));
        }
        touched = true;
      }
      if (touched){ m.edited = true; WF.stroke.cells.add(wfKey(cx, cy)); }
    }
  const now = performance.now();
  if (now - WF.drawAt > 90){ WF.drawAt = now; wfDraw(); }
}
function wfB64(px){
  let s = '';
  for (let i = 0; i < px.length; i += 0x8000) s += String.fromCharCode.apply(null, px.subarray(i, i + 0x8000));
  return btoa(s);
}
async function wfStrokeEnd(){
  const st = WF.stroke; WF.stroke = null;
  if (!st || !st.cells.size) return;
  wfDraw();
  const cells = {};
  for (const k of st.cells) cells[k] = wfB64(WF.cells.get(k).px);
  const names = {dir: 'direction', speed: 'speed', scale: 'scale'};
  const r = await post('/api/waterflow', {world: OUT.world, cells, label: 'Water flow: ' + names[WF.mode] + ' (' + st.cells.size + ' cell' + (st.cells.size === 1 ? '' : 's') + ')'});
  if (r.error){ fail(r.error); WF.cells.clear(); WF.token++; return wfRefresh(); }
  if (r.edits) showEdits(r.edits);
}

// ---------- the card ----------
function wfCard(){
  let box = $('wf');
  if (!box){
    box = document.createElement('div'); box.id = 'wf'; box.className = 'wf';
    (document.querySelector('#gb') || document.body).parentNode.appendChild(box);
  }
  if (!CARDWIN.wf) cardWindow(box, 'wf', 'Water flow', 'layers', wfClose);
  const modes = [['dir', 'Direction', 'Drag over the water the way it should flow'], ['speed', 'Speed', 'Brings the speed toward the value below'],
    ['scale', 'Scale', 'Brings the ripples\' size toward the value below (the game\'s are all 255)']];
  box.innerHTML = `<div class="gb-h">${icon('layers')}<b>Water flow</b><span class="sp"></span>${cardDockBtn('wf')}<button class="ib" data-wf="close" title="Close">${icon('x')}</button></div>` +
    `<div class="gb-tools">${modes.map(([k, l, t]) => `<button class="${WF.mode === k ? 'on' : ''}" data-mode="${k}" title="${esc(t)}">${l}</button>`).join('')}</div>` +
    `<label class="gb-row"><span>Size</span><input type="range" min="64" max="2048" step="32" value="${WF.size}" data-wf="size"><output>${WF.size}</output></label>` +
    `<label class="gb-row"><span>Strength</span><input type="range" min="0.05" max="1" step="0.05" value="${WF.strength}" data-wf="strength"><output>${WF.strength}</output></label>` +
    (WF.mode === 'speed' ? `<label class="gb-row"><span>Speed</span><input type="range" min="0" max="255" step="1" value="${WF.speed}" data-wf="speed"><output>${WF.speed}</output></label>` : '') +
    (WF.mode === 'scale' ? `<label class="gb-row"><span>Scale</span><input type="range" min="0" max="255" step="1" value="${WF.scale}" data-wf="scale"><output>${WF.scale}</output></label>` : '') +
    `<p class="note wf-water" id="wf-water"></p>` +
    `<p class="note">Drag over the water. Arrows: the way it moves, longer when faster.</p>`;
  for (const b of box.querySelectorAll('[data-mode]')) b.onclick = () => { WF.mode = b.dataset.mode; wfCard(); };
  for (const i of box.querySelectorAll('input[data-wf]')) i.oninput = () => {
    WF[i.dataset.wf] = +i.value; i.nextElementSibling.textContent = i.value;
  };
  box.querySelector('[data-wf=close]').onclick = wfClose;
  box.classList.add('on');
  wfWaterNote();
}
async function wfOpen(){
  if (!W.outdoors) return toast('Water flow is outside: open an exterior cell first');
  if (typeof GB !== 'undefined' && GB.on && typeof groundOff === 'function') groundOff();
  WF.open = true;
  wfCard();
  await wfRefresh();
  if (!wfWaterCells().length) toast('No water round the camera here');
}
function wfClose(){
  WF.open = false; WF.stroke = null;
  const box = $('wf'); if (box) box.classList.remove('on');
  wfRing(null); wfDraw();
}
function wfToggle(){ WF.open ? wfClose() : wfOpen(); }

(() => {
  const el = () => W.ren && W.ren.domElement;
  addEventListener('pointerdown', e => {
    if (!WF.open || e.button !== 0 || e.altKey || e.target !== el()) return;
    const p = wfHit(e); if (!p) return;
    e.preventDefault(); e.stopPropagation();
    WF.stroke = {cells: new Set(), last: p};
    if (WF.mode !== 'dir') wfPaint(p, {x: 0, y: 0});
  }, true);
  addEventListener('pointermove', e => {
    if (!WF.open || e.target !== el() && !WF.stroke) return;
    const p = wfHit(e);
    wfRing(p);
    if (!WF.stroke || !p) return;
    const mv = {x: p.x - WF.stroke.last.x, y: p.y - WF.stroke.last.y};
    if (Math.hypot(mv.x, mv.y) < 16) return;
    wfPaint(p, mv);
    WF.stroke.last = p;
  }, true);
  addEventListener('pointerup', () => { if (WF.stroke) wfStrokeEnd(); }, true);
  // (cells round the camera change as it moves; Undo / Redo / load ask the server again)
  setInterval(() => { if (WF.open && !WF.stroke) wfRefresh(); }, 1500);
  // (any change of the edits (Undo, Redo, the Changes panel's ×, a load) asks the server for the shown cells again)
  const _se = showEdits;
  showEdits = function(e){
    const r = _se.apply(this, arguments);
    const sig = e ? (e.undo || '') + '|' + (e.redo || '') + '|' + (e.dirty ? 1 : 0) : '';
    if (sig !== WF.sig){ WF.sig = sig; if (!WF.stroke){ WF.cells.clear(); WF.token++; wfRefresh(); } }
    return r;
  };
  const world = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (world) world.push({label: 'Water flow…', key: 'Alt+W', checked: () => WF.open, run: wfToggle});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (W.outdoors) E.push({label: 'Water flow…', icon: 'layers', group: 'Tools', key: 'Alt+W', checked: WF.open, run: wfToggle});
    return E;
  };
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Showing');
  if (sheet) sheet[1].push(['Alt+W', 'Water flow: see and paint which way the water moves (outside)']);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el) return;
    if (e.altKey && !e.ctrlKey && !e.shiftKey && !e.metaKey && (e.key || '').toLowerCase() === 'w'){ e.preventDefault(); e.stopPropagation(); wfToggle(); }
    else if (e.key === 'Escape' && WF.open && !WF.stroke) wfClose();
  }, true);
  const css = document.createElement('style');
  css.textContent = `#wf{position:absolute;right:12px;top:44px;width:270px;display:none;flex-direction:column;gap:7px;z-index:7;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:var(--shadow);font-size:12.5px}
  #wf.on{display:flex}#wf .gb-h{display:flex;align-items:center;gap:7px}#wf .gb-h .ico{color:var(--accent)}#wf .sp{flex:1}
  #wf .gb-tools{display:grid;grid-template-columns:repeat(3,1fr);gap:3px}#wf .gb-tools button{padding:3px 0;font-size:12px}
  #wf .gb-tools button.on{border-color:var(--accent);color:var(--accent);background:var(--hover)}
  #wf .gb-row{display:flex;align-items:center;gap:7px;color:var(--muted)}#wf .gb-row>span{width:64px;flex:none}
  #wf .gb-row input[type=range]{flex:1;min-width:0}#wf .gb-row output{width:40px;text-align:right}#wf .note{margin:0}`;
  document.head.appendChild(css);
})();
