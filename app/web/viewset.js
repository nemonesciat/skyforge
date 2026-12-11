// ---------- View › View settings… : the grid and the camera in one card (8 Dec 2026, the owner: "not one setting for
// the grid ... is there even an FOV slider?"). After Morrowind Workshop's View panel: the grid at the move step, size,
// colour, see-through, placed at the selection / turned to it / on a wall, and it stays where it's put; field of view,
// move, look and wheel speeds. Grid key: ' (G is Grab). ----------
const VS = Object.assign({spacing: 'snap', size: 16384, color: '#7fd8ff', strength: 0.75, through: false, cells: true},
  (() => { try { return JSON.parse(localStorage.getItem('skyforge-viewset') || '{}'); } catch (e){ return {}; } })());
VS.open = false; VS.ctx = null; VS.place = null; VS.at = null;
function vsSave(){
  const {spacing, size, color, strength, through, cells, fogx} = VS;
  localStorage.setItem('skyforge-viewset', JSON.stringify({spacing, size, color, strength, through, cells, fogx}));
}
function vsStep(){
  if (VS.spacing !== 'snap') return +VS.spacing || 128;
  return typeof SNAPS !== 'undefined' && SNAPS.grid && SNAPS.gstep ? SNAPS.gstep : 128;
}
function vsPlaceKey(){ return (typeof OUT !== 'undefined' && OUT.world ? OUT.world : '') + '|' + (S.openCell || ''); }
// (the floor under the camera: ground outside, else the first level face below it; a hair above, so lines don't flicker)
function vsFloorZ(){
  const c = W.cam ? W.cam.position : new T.Vector3();
  const r = new T.Raycaster(c.clone(), new T.Vector3(0, 0, -1), 0, 20000);
  const objs = pickable().concat(W.lands ? [...W.lands] : []);
  for (const h of r.intersectObjects(objs, true)){
    const n = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : null;
    if (!n || Math.abs(n.z) > 0.7) return h.point.z + 0.5;
  }
  return (W.floorZ || 0) + 0.5;
}

// (the grid: level on the floor round the camera, or where it was put; lines on the world's own multiples of the step)
gridDraw = function(){
  if (W.grid){ W.scene.remove(W.grid); W.grid.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); W.grid = null; }
  const on = W.gridMode === 'on' || (W.gridMode === 'auto' && W.fewThings);
  if (!on || !W.scene) return;
  if (VS.at && VS.at.place !== vsPlaceKey()) VS.at = null;
  const step = vsStep(), size = Math.max(step * 4, +VS.size || 16384);
  const g = new T.Group();
  const lines = (spacing, op) => {
    const n = Math.min(2048, Math.max(2, Math.round(size / spacing)));
    const h = new T.GridHelper(n * spacing, n, VS.color, VS.color);
    for (const m of [].concat(h.material)){ m.transparent = true; m.opacity = op; m.depthTest = !VS.through; m.depthWrite = false; }
    h.renderOrder = VS.through ? 5 : 1;
    return h;
  };
  const inner = new T.Group();
  inner.add(lines(step, VS.strength));
  if (VS.cells && step < 4096 && size > 4096) inner.add(lines(4096, Math.min(1, VS.strength * 2)));
  if (!VS.at || !VS.at.wall) inner.rotation.x = Math.PI / 2;            // (GridHelper lies in three's x-z; our up is z)
  g.add(inner);
  if (VS.at){
    g.position.set(VS.at.x, VS.at.y, VS.at.z); g.rotation.z = VS.at.yaw || 0;
  } else {
    const c = W.cam ? W.cam.position : new T.Vector3();
    const x = Math.round(c.x / 4096) * 4096, y = Math.round(c.y / 4096) * 4096;
    g.position.set(x, y, vsFloorZ()); VS.from = c.clone();
  }
  W.grid = g;
  W.scene.add(g);
};
function gridShow(on){
  W.gridMode = on ? 'on' : 'off';
  localStorage.setItem('skyforge-grid', W.gridMode);
  gridDraw(); vsCard();
}
gridToggle = function(){ gridShow(!W.grid); toast(W.grid ? 'Grid on' : 'Grid off', 'ok', 1200); };

function vsGridAtSel(turned){
  if (!W.sel || !W.sel.length) return toast('Select something first');
  const b = new T.Box3(); for (const s of W.sel) b.expandByObject(s);
  const c = b.getCenter(new T.Vector3());
  VS.at = {x: c.x, y: c.y, z: b.min.z, yaw: turned ? W.sel[0].rotation.z : 0, wall: false, place: vsPlaceKey()};
  gridShow(true);
}
function vsGridHere(){
  const h = VS.ctx && hitThing(VS.ctx);
  if (!h || !h.point) return toast('Right-click a floor or wall');
  const n = h.normal || new T.Vector3(0, 0, 1), wall = Math.abs(n.z) < 0.5;
  VS.at = {x: h.point.x, y: h.point.y, z: h.point.z, wall, yaw: wall ? Math.atan2(n.y, n.x) - Math.PI / 2 : 0, place: vsPlaceKey()};
  gridShow(true);
}
function vsGridFloor(){ VS.at = null; gridShow(true); }

// (field of view: kept; Orthographic's narrow camera left alone)
function vsFov(n){
  W.fovPref = Math.max(30, Math.min(120, +n || 70));
  localStorage.setItem('skyforge-fov', String(W.fovPref));
  if (W.cam && W.cam.fov > 10){ W.cam.fov = W.fovPref; W.cam.updateProjectionMatrix(); }
}

function vsSteps(list, value, unit){
  const have = [...new Set(list.concat(value === 'off' ? [] : [+value]))].sort((a, b) => a - b);
  return `<option value="off" ${value === 'off' ? 'selected' : ''}>None</option>` +
    have.map(v => `<option value="${v}" ${String(v) === String(value) ? 'selected' : ''}>${v}${unit || ''}</option>`).join('');
}
// (fog further off: the cell's or the outdoors' own fog stretched; whoever sets the fog again gets stretched too)
function vsFogApply(){
  const f = W.scene && W.scene.fog, x = VS.fogx || 1;
  if (!f || !f.isFog) return;
  if (f._vsSet === undefined || Math.abs(f.far - f._vsSet) > 0.5) f._vsBase = [f.near, f.far];
  f.near = f._vsBase[0] * x; f.far = f._vsBase[1] * x; f._vsSet = f.far;
  if (W.cam && W.cam.far < f.far * 1.1 && !(typeof OUT !== 'undefined' && OUT.world)){ W.cam.far = f.far * 1.1; W.cam.updateProjectionMatrix(); }
}
function vsStyle(){
  if ($('vs-css')) return;
  const st = document.createElement('style'); st.id = 'vs-css';
  st.textContent = `#viewset{position:fixed;right:340px;top:110px;width:320px;z-index:7;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:var(--shadow);font-size:12.5px;overflow:auto;max-height:calc(100vh - 140px)}
#viewset .gb-h{display:flex;align-items:center;gap:7px;margin-bottom:4px}#viewset .gb-h .ico{color:var(--accent)}#viewset .sp{flex:1}
#viewset h5{margin:8px 0 3px;font-size:11.5px;color:var(--muted);text-transform:none;font-weight:600}
#viewset .vs-r{display:grid;grid-template-columns:96px 1fr 44px;gap:6px;align-items:center;margin:3px 0}
#viewset .vs-r>span:first-child{color:var(--muted)}#viewset .vs-r output{text-align:right;color:var(--text)}
#viewset .vs-r select,#viewset .vs-r input[type=range]{width:100%;min-width:0}
#viewset .vs-r input[type=color]{width:100%;height:22px;padding:0;border:1px solid var(--line);background:none}
#viewset .vs-b{display:flex;gap:5px;flex-wrap:wrap;margin:5px 0}
#viewset label.vs-t{display:flex;align-items:center;gap:6px;margin:3px 0}`;
  document.head.appendChild(st);
}
function vsClose(){ VS.open = false; const b = $('viewset'); if (b){ b.classList.remove('on'); b.style.display = 'none'; } }
function vsOpen(){ VS.open = true; vsCard(); }
function vsCard(){
  if (!VS.open) return;
  vsStyle();
  let box = $('viewset');
  if (!box){ box = document.createElement('div'); box.id = 'viewset'; box.className = 'on'; document.body.appendChild(box); }
  box.classList.add('on'); box.style.display = '';
  if (!CARDWIN.viewset) cardWindow(box, 'viewset', 'View settings', 'eye', vsClose);
  const on = !!W.grid, step = vsStep(), dis = on ? '' : 'disabled';
  const row = (lab, ctl, out) => `<div class="vs-r"><span>${lab}</span>${ctl}<output>${out == null ? '' : out}</output></div>`;
  const range = (id, min, max, st, v) => `<input type="range" id="${id}" min="${min}" max="${max}" step="${st}" value="${v}">`;
  box.innerHTML = `<div class="gb-h">${icon('eye')}<b>View settings</b><span class="sp"></span>${cardDockBtn('viewset')}<button class="ib" data-v="close" title="Close">${icon('x')}</button></div>
    <h5>Grid</h5>
    <label class="vs-t" title="Key '"><input type="checkbox" id="vs-on" ${on ? 'checked' : ''}> Show the grid</label>
    ${row('Spacing', `<select id="vs-sp" ${dis}><option value="snap" ${VS.spacing === 'snap' ? 'selected' : ''}>Snap size (${step})</option>${[16, 32, 64, 128, 256, 512, 1024, 4096].map(n => `<option value="${n}" ${String(VS.spacing) === String(n) ? 'selected' : ''}>${n}</option>`).join('')}</select>`)}
    ${row('Size', `<select id="vs-size" ${dis}>${[[4096, '1 cell'], [16384, '4 cells'], [32768, '8 cells'], [65536, '16 cells']].map(([n, l]) => `<option value="${n}" ${+VS.size === n ? 'selected' : ''}>${l}</option>`).join('')}</select>`)}
    ${row('Colour', `<input type="color" id="vs-col" value="${esc(VS.color)}" ${dis}>`)}
    ${row('Strength', range('vs-str', 0.1, 1, 0.05, VS.strength), Math.round(VS.strength * 100) + '%')}
    <label class="vs-t"><input type="checkbox" id="vs-thr" ${VS.through ? 'checked' : ''} ${dis}> Show through walls</label>
    <label class="vs-t"><input type="checkbox" id="vs-cells" ${VS.cells ? 'checked' : ''} ${dis}> Cell lines (every 4096)</label>
    <div class="vs-b"><button class="btn sm" data-vs="sel" ${dis}>At the selection</button><button class="btn sm" data-vs="turn" ${dis}>Turned to it</button><button class="btn sm" data-vs="floor" ${dis} ${VS.at ? '' : 'disabled'}>Back to the floor</button></div>
    <h5>Snapping</h5>
    ${row('Move step', `<select id="vs-sg">${vsSteps([8, 16, 32, 64, 128, 256, 512], SNAPS.grid ? SNAPS.gstep : 'off')}</select>`)}
    ${row('Turn step', `<select id="vs-sa">${vsSteps([1, 5, 15, 45, 90], SNAPS.angle ? SNAPS.astep : 'off', '°')}</select>`)}
    ${row('Scale step', `<select id="vs-ss">${vsSteps([0.05, 0.1, 0.25, 0.5], SNAPS.scale ? SNAPS.sstep : 'off')}</select>`)}
    <h5>Distance</h5>
    <label class="vs-t"><input type="checkbox" id="vs-fog" ${typeof VT === 'undefined' || VT.fog ? 'checked' : ''}> Fog</label>
    ${row('Fog distance', range('vs-fogx', 1, 10, 0.5, VS.fogx || 1), (VS.fogx || 1) + '×')}
    ${row('Outside', `<select id="vs-land">${[3, 4, 5, 6].map(n => `<option value="${n}" ${(HP.landR || 4) === n ? 'selected' : ''}>${n} cells</option>`).join('')}</select>`)}
    <h5>Camera</h5>
    ${row('Field of view', range('vs-fov', 30, 120, 1, Math.round(W.fovPref || 70)), Math.round(W.fovPref || 70) + '°')}
    ${row('Move speed', range('vs-spd', 0.05, 8, 0.05, HP.speed || 1), (HP.speed || 1) + '×')}
    ${row('Look speed', range('vs-look', 0.25, 3, 0.25, HP.look || 1), (HP.look || 1) + '×')}
    ${row('Wheel speed', range('vs-zoom', 0.25, 4, 0.25, HP.zoom || 1), (HP.zoom || 1) + '×')}
    <h5>Show</h5>
    <label class="vs-t"><input type="checkbox" id="vs-axes" ${BAS.axes ? 'checked' : ''}> Axes in the corner</label>`;
  const q = s => box.querySelector(s);
  const out = el => el.parentNode.querySelector('output');
  q('[data-v="close"]').onclick = vsClose;
  q('#vs-on').onchange = e => gridShow(e.target.checked);
  q('#vs-sp').onchange = e => { VS.spacing = e.target.value; vsSave(); gridDraw(); };
  q('#vs-size').onchange = e => { VS.size = +e.target.value; vsSave(); gridDraw(); };
  q('#vs-col').oninput = e => { VS.color = e.target.value; vsSave(); gridDraw(); };
  q('#vs-str').oninput = e => { VS.strength = +e.target.value; out(e.target).textContent = Math.round(VS.strength * 100) + '%'; vsSave(); gridDraw(); };
  q('#vs-thr').onchange = e => { VS.through = e.target.checked; vsSave(); gridDraw(); };
  q('#vs-cells').onchange = e => { VS.cells = e.target.checked; vsSave(); gridDraw(); };
  q('[data-vs="sel"]').onclick = () => vsGridAtSel(false);
  q('[data-vs="turn"]').onclick = () => vsGridAtSel(true);
  q('[data-vs="floor"]').onclick = vsGridFloor;
  const snapSel = (id, on, key) => { q(id).onchange = e => { const v = e.target.value; if (v === 'off') SNAPS[on] = false; else { SNAPS[key] = +v; SNAPS[on] = true; } snapToggles(); }; };
  snapSel('#vs-sg', 'grid', 'gstep'); snapSel('#vs-sa', 'angle', 'astep'); snapSel('#vs-ss', 'scale', 'sstep');
  q('#vs-fog').onchange = e => { if (typeof VT !== 'undefined' && VT.fog !== e.target.checked) vtToggle('fog'); };
  q('#vs-fogx').oninput = e => { VS.fogx = +e.target.value; out(e.target).textContent = VS.fogx + '×'; vsSave(); vsFogApply(); };
  q('#vs-land').onchange = e => { HP.landR = +e.target.value; hpSave(); prefLandApply(); };
  q('#vs-fov').oninput = e => { vsFov(e.target.value); out(e.target).textContent = W.fovPref + '°'; };
  q('#vs-spd').oninput = e => { HP.speed = W.speed = +e.target.value; out(e.target).textContent = e.target.value + '×'; hpSave(); };
  q('#vs-look').oninput = e => { HP.look = W.look = +e.target.value; out(e.target).textContent = e.target.value + '×'; hpSave(); };
  q('#vs-zoom').oninput = e => { HP.zoom = W.zoom = +e.target.value; out(e.target).textContent = e.target.value + '×'; hpSave(); };
  q('#vs-axes').onchange = () => axesToggle();
}

(() => {
  { const _st = snapToggles; snapToggles = function(){ _st(); if (VS.open) vsCard(); }; }
  addEventListener('contextmenu', e => { if (W.ren && e.target === W.ren.domElement) VS.ctx = e; }, true);
  // (the grid comes back after a place opens, follows the camera outside, and follows the snap size)
  let seen = '';
  setInterval(() => {
    const want = W.gridMode === 'on' || (W.gridMode === 'auto' && W.fewThings);
    const c = W.cam ? W.cam.position : null;
    const sig = want + '|' + vsStep() + '|' + vsPlaceKey();
    let redo = sig !== seen || (want && !W.grid);
    if (!redo && want && W.grid && !VS.at && c && VS.from && c.distanceTo(VS.from) > 96) redo = true;
    if (redo){ seen = sig; gridDraw(); }
    vsFogApply();
  }, 700);
  addEventListener('keydown', e => {
    if (e.key !== "'" || e.ctrlKey || e.altKey || e.metaKey || typing(e) || document.querySelector('.dlg-back')) return;
    e.preventDefault(); gridToggle();
  });
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'View settings…', run: vsOpen});
  const _ve = viewEntries;
  viewEntries = (key, point) => {
    const E = _ve(key, point);
    E.push({label: 'Put the grid here', icon: 'grid', group: 'View', run: vsGridHere},
      {label: 'View settings…', icon: 'eye', group: 'View', run: vsOpen});
    return E;
  };
  const ks = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Selecting and moving');
  if (ks) ks[1].push(["'", 'Grid on / off']);
})();
