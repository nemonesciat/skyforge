// ---------- Editor basics every 3D editor has (8 Dec 2026, the owner: "STOP MISSING SHIT"): Measure, an axes
// indicator, Lock, Invert selection, Undo history, field of view, a grid that follows the snap size ----------
const BAS = {measure: false, a: null, line: null, axes: localStorage.getItem('skyforge-axes') !== '0',
             locked: new Set()};

// ---- Measure (Shift+M): click two points; the distance shows in the status bar ----
function measureToggle(on){
  BAS.measure = on === undefined ? !BAS.measure : !!on;
  BAS.a = null;
  if (BAS.line){ W.scene.remove(BAS.line); BAS.line.geometry.dispose(); BAS.line = null; }
  measureSay(BAS.measure ? 'Measure: click two points' : '');
}
function measureSay(t){
  let el = $('st-measure');
  if (!el){ el = document.createElement('span'); el.id = 'st-measure'; el.style.color = 'var(--accent)'; const st = $('status'); if (st) st.insertBefore(el, st.firstChild); }
  el.textContent = t;
}
function measureClick(e){
  const h = hitThing(e);
  if (!h || !h.point) return;
  if (!BAS.a || BAS.line){
    if (BAS.line){ W.scene.remove(BAS.line); BAS.line.geometry.dispose(); BAS.line = null; }
    BAS.a = h.point.clone();
    return measureSay('Measure: click the second point');
  }
  const b = h.point.clone(), d = BAS.a.distanceTo(b);
  BAS.line = new T.Line(new T.BufferGeometry().setFromPoints([BAS.a, b]), new T.LineBasicMaterial({color: 0xffd400, depthTest: false}));
  BAS.line.renderOrder = 999;
  W.scene.add(BAS.line);
  const dz = b.z - BAS.a.z;
  measureSay('Distance ' + Math.round(d) + ' (' + (d * 0.01428).toFixed(2) + ' m)' + (Math.abs(dz) >= 1 ? ' · height ' + Math.round(dz) : ''));
}

// ---- Axes indicator: which way X, Y and Z point, in the view's corner ----
function axesDraw(){
  let cv = $('axes-ind');
  if (!cv){
    cv = document.createElement('canvas'); cv.id = 'axes-ind'; cv.width = 64; cv.height = 64;
    cv.style.cssText = 'position:absolute;right:10px;bottom:10px;width:64px;height:64px;pointer-events:none;z-index:2';
    cv.title = 'X red, Y green, Z blue';
    const host = $('view'); if (host) host.appendChild(cv);
  }
  cv.style.display = BAS.axes && !W.renderOff ? '' : 'none';
  if (!BAS.axes || !W.cam) return;
  const g = cv.getContext('2d'), m = W.cam.matrixWorldInverse;
  g.clearRect(0, 0, 64, 64);
  const ax = [[1, 0, 0, '#e0605a', 'X'], [0, 1, 0, '#7cc46a', 'Y'], [0, 0, 1, '#6aa0e8', 'Z']]
    .map(([x, y, z, c, l]) => { const v = new T.Vector3(x, y, z).transformDirection(m); return {v, c, l}; })
    .sort((p, q) => p.v.z - q.v.z);
  for (const {v, c, l} of ax){
    const ex = 32 + v.x * 22, ey = 32 - v.y * 22;
    g.strokeStyle = c; g.lineWidth = 2.5; g.beginPath(); g.moveTo(32, 32); g.lineTo(ex, ey); g.stroke();
    g.fillStyle = c; g.font = 'bold 11px sans-serif'; g.fillText(l, ex + (v.x >= 0 ? 2 : -9), ey + (v.y >= 0 ? -2 : 10));
  }
}
function axesToggle(){ BAS.axes = !BAS.axes; localStorage.setItem('skyforge-axes', BAS.axes ? '1' : '0'); axesDraw(); }

// ---- Lock: locked things can't be clicked or box-selected (kept per plugin, in this browser) ----
function lockKey(){ return 'skyforge-locked:' + ((S.state && (S.state.active || S.state.new_name)) || 'none'); }
function lockLoad(){ try { BAS.locked = new Set(JSON.parse(localStorage.getItem(lockKey()) || '[]')); } catch (e){ BAS.locked = new Set(); } }
function lockSave(){ localStorage.setItem(lockKey(), JSON.stringify([...BAS.locked])); }
function lockSel(){
  const keys = (W.sel || []).map(g => g.userData.thing.key);
  if (!keys.length) return toast('Select something to lock');
  for (const k of keys) BAS.locked.add(k);
  lockSave(); select([]);
  toast('Locked ' + keys.length, 'ok', 1500);
}
function unlockAll(){
  const n = BAS.locked.size;
  BAS.locked.clear(); lockSave();
  toast(n ? 'Unlocked ' + n : 'Nothing is locked', 'ok', 1500);
}

// ---- Invert selection (Ctrl+I) ----
function invertSel(){
  const now = new Set((W.sel || []).map(g => g.userData.thing.key));
  select(pickable().map(g => g.userData.thing.key).filter(k => !now.has(k)));
}

// ---- Undo history: every step, newest first; a click undoes back to it ----
async function undoHistory(){
  const r = await get('/api/undo/list');
  if (!r.undo.length) return toast('Nothing to undo');
  const body = document.createElement('div');
  body.innerHTML = '<div class="uh-list">' + r.undo.map((l, i) => `<div class="uh-row" data-n="${i + 1}">${esc(l)}</div>`).join('') + '</div>';
  let pick = 0;
  body.onclick = e => { const row = e.target.closest('.uh-row'); if (!row) return; pick = +row.dataset.n; body.closest('.dlg').querySelector('.dlg-f .primary').click(); };
  const go = await dialog({title: 'Undo history', width: 420, body, buttons: [['Close', null, true]]});
  if (!pick) return;
  for (let i = 0; i < pick; i++) await undoRedo('undo');
  toast('Undid ' + pick + ' step' + (pick === 1 ? '' : 's'), 'ok', 1500);
}

(() => {
  // (the field of view kept; left alone while Orthographic has the camera)
  W.fovPref = +localStorage.getItem('skyforge-fov') || 70;
  if (W.cam && W.cam.fov > 10 && W.fovPref !== 70){ W.cam.fov = W.fovPref; W.cam.updateProjectionMatrix(); }
  // (locked things left out of what can be picked)
  const _pickable = pickable;
  pickable = function(except){ const all = _pickable(except); return BAS.locked.size ? all.filter(g => !BAS.locked.has(g.userData.thing.key)) : all; };
  lockLoad();
  let lastKey = lockKey();
  setInterval(() => {
    const k = lockKey(); if (k !== lastKey){ lastKey = k; lockLoad(); }
  }, 1000);
  (function loop(){ axesDraw(); requestAnimationFrame(loop); })();
  // (Measure takes the clicks while it's on)
  addEventListener('pointerdown', e => {
    if (!BAS.measure || e.button !== 0 || !W.ren || e.target !== W.ren.domElement) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    measureClick(e);
  }, true);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    const k = (e.key || '').toLowerCase();
    if (e.shiftKey && !e.ctrlKey && !e.altKey && k === 'm'){ e.preventDefault(); e.stopImmediatePropagation(); measureToggle(); }
    else if (e.key === 'Escape' && BAS.measure) measureToggle(false);
    else if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && k === 'i'){ e.preventDefault(); invertSel(); }
  }, true);
  const menu = n => (MENUS.find(m => m[0] === n) || [])[1];
  const edit = menu('Edit'), view = menu('View');
  if (edit) edit.push({label: 'Invert selection', key: 'Ctrl+I', run: invertSel}, {label: 'Lock', run: lockSel},
    {label: 'Unlock all', run: unlockAll}, {label: 'Undo history…', run: () => undoHistory().catch(fail)});
  if (view) view.push({label: 'Measure', key: 'Shift+M', checked: () => BAS.measure, run: () => measureToggle()},
    {label: 'Axes', checked: () => BAS.axes, run: axesToggle});
  const _ve = viewEntries;
  viewEntries = (key, point) => {
    const E = _ve(key, point);
    if (W.sel && W.sel.length) E.push({label: 'Lock', icon: 'lock', group: 'Select', run: lockSel});
    E.push({label: 'Invert selection', icon: 'refresh', group: 'Select', key: 'Ctrl+I', run: invertSel},
      {label: 'Measure', icon: 'axes', group: 'View', key: 'Shift+M', checked: BAS.measure, run: () => measureToggle()});
    return E;
  };
  const ks = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Selecting and moving');
  if (ks) ks[1].push(['Ctrl+I', 'Invert selection'], ['Shift+M', 'Measure: click two points']);
  const st = document.createElement('style');
  st.textContent = '.uh-list{max-height:55vh;overflow:auto;border:1px solid var(--line2);border-radius:6px}' +
    '#render.shelfon #axes-ind{bottom:calc(var(--shelfh) + 10px)!important}' +
    '.uh-row{padding:5px 8px;border-bottom:1px solid var(--line);cursor:pointer}.uh-row:hover{background:var(--panel2)}';
  document.head.appendChild(st);
})();
