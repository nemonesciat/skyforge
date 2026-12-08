// The Render Window's selection gaps against the Creation Kit (3 Dec 2026, docs/ck-audit.md):
// - Picking (View › Picking…, /, the CK's Picking Preferences): which kinds of thing a click or a box can pick
//   (world.js pickable() already leaves out W.locked kinds; nothing had set it). Remembered.
// - Ghost (Ctrl+Shift+H, right-click › View): the selection drawn see-through and passed through by clicks, the CK's
//   step before hiding. Shift+H (Show hidden things) brings ghosts back too.
// - Enable children (right-click, Edit menu, Ctrl+1): select the things whose enable parent this is, hide them, or go
//   to a thing's enable parent (the server's cell_things gives 'ep' and 'epo').
// - Reset rotation (Alt+R, right-click › Transform; the CK's Ctrl+K, which is Open a place here).
// (The status bar names the selection and "+N more", as the CK's: app.js W.onSelect.)
const PICK_KINDS = [['buildings', 'Buildings and other statics'], ['scenery', 'Rocks, plants and trees'],
  ['furniture', 'Furniture and activators'], ['doors', 'Doors'], ['containers', 'Containers'], ['items', 'Items'],
  ['lights', 'Lights'], ['people', 'People and creatures'], ['markers', 'Markers'], ['effects', 'Effects']];
const PK = {ghost: new Set()};

function pickLoad(){
  let off = [];
  try { off = JSON.parse(localStorage.getItem('skyforge-picking') || '[]'); } catch (e){ off = []; }
  W.locked = new Set(off.flatMap(k => k === 'people' ? ['people', 'creatures'] : [k]));
}
function pickSave(){
  localStorage.setItem('skyforge-picking', JSON.stringify(PICK_KINDS.map(([k]) => k).filter(k => W.locked.has(k))));
}
async function pickingDialog(){
  const box = document.createElement('div');
  box.innerHTML = '<p class="note">What a click or a box in the Render Window can pick. The rest stays drawn.</p>' +
    PICK_KINDS.map(([k, label]) => `<label class="pkd-row"><input type="checkbox" data-k="${k}"${W.locked.has(k) ? '' : ' checked'}> ${esc(label)}</label>`).join('') +
    '<p><button class="pkd-all">All</button> <button class="pkd-none">None</button></p>';
  const set = (k, on) => {
    for (const x of k === 'people' ? ['people', 'creatures'] : [k]){ if (on) W.locked.delete(x); else W.locked.add(x); }
  };
  const apply = () => {
    for (const c of box.querySelectorAll('input[data-k]')) set(c.dataset.k, c.checked);
    pickSave();
    const keep = W.sel.filter(g => !W.locked.has(thingKind(g.userData.thing)));
    if (keep.length !== W.sel.length) select(keep.map(g => g.userData.thing.key));
  };
  box.addEventListener('change', apply);
  box.querySelector('.pkd-all').onclick = () => { box.querySelectorAll('input[data-k]').forEach(c => { c.checked = true; }); apply(); };
  box.querySelector('.pkd-none').onclick = () => { box.querySelectorAll('input[data-k]').forEach(c => { c.checked = false; }); apply(); };
  await dialog({title: 'Picking', width: 340, body: box, buttons: [['Close', true, true]]});
}

// ---------- ghosts ----------
function ghostMat(m){
  const g = m.clone();
  g.transparent = true; g.opacity = 0.22; g.depthWrite = false;
  g.userData = Object.assign({}, m.userData, {ghost: true});
  return g;
}
function ghostMesh(o){
  const real = o.userData.realMat;
  if (o.userData.ghostMat && o.material === o.userData.ghostMat){
    // (a texture that arrived after the ghost was made goes on it too)
    const rs = [].concat(real), gs = [].concat(o.material);
    rs.forEach((r, i) => { if (gs[i] && r && gs[i].map !== r.map){ gs[i].map = r.map; gs[i].needsUpdate = true; } });
    return;
  }
  o.userData.realMat = o.material;                 // (first time, or the view gave the mesh a new material)
  o.userData.ghostMat = Array.isArray(o.material) ? o.material.map(ghostMat) : ghostMat(o.material);
  o.material = o.userData.ghostMat;
}
function unghostMesh(o){
  if (o.userData.ghostMat && o.material === o.userData.ghostMat) o.material = o.userData.realMat;
  delete o.userData.ghostMat; delete o.userData.realMat;
}
function ghostTick(){
  for (const k of PK.ghost){
    const g = W.byKey && W.byKey.get(k);
    if (g) g.traverse(o => { if (o.isMesh && o.material) ghostMesh(o); });
  }
}
function ghostSel(){
  const ts = selThings();
  if (!ts.length) return toast('Select what to ghost first');
  for (const t of ts) PK.ghost.add(t.key);
  select([]); ghostTick();
  toast(`${ts.length} ghosted: drawn see-through, clicks go through. Shift+H brings them back`);
}
function unghostAll(){
  for (const k of PK.ghost){
    const g = W.byKey && W.byKey.get(k);
    if (g) g.traverse(o => { if (o.isMesh) unghostMesh(o); });
  }
  PK.ghost.clear();
}

// ---------- enable children ----------
function enableChildren(key){
  return [...W.byKey.values()].filter(g => g.userData.thing.ep === key);
}
function selectEnableChildren(){
  const ts = selThings();
  if (!ts.length) return toast('Select an enable parent first');
  const keys = new Set(ts.map(t => t.key));
  const kids = [...W.byKey.values()].filter(g => keys.has(g.userData.thing.ep) && g.visible).map(g => g.userData.thing.key);
  if (!kids.length) return toast('Nothing here has ' + (ts.length === 1 ? 'it' : 'them') + ' as its enable parent');
  select(kids);
  toast(`${kids.length} enable ${kids.length === 1 ? 'child' : 'children'} selected`);
}
function hideEnableChildren(){
  const keys = new Set(selThings().map(t => t.key));
  const kids = [...W.byKey.values()].filter(g => keys.has(g.userData.thing.ep)).map(g => g.userData.thing.key);
  if (!kids.length) return toast('Nothing here has the selection as its enable parent');
  hideKeys(kids);
  toast(`${kids.length} hidden: Shift+H shows them again`);
}
function selectEnableParent(){
  const t = selThings()[0];
  if (!t || !t.ep) return toast('The selection has no enable parent');
  if (!W.byKey.has(t.ep)) return toast('Its enable parent stands in another cell: open its card (Enable parent) to go there');
  if (W.hidden.has(t.ep)){ W.hidden.delete(t.ep); restyle(); }
  select([t.ep]);
  if (!W.sel.length){
    const p = W.byKey.get(t.ep).userData.thing;
    return toast(p.marker ? 'Its enable parent is a marker: show markers (M) to select it' : 'Its enable parent isn\'t shown now (View › Show)');
  }
  focusSel();
}

async function resetRotation(){
  if (!W.sel.length) return toast('Select what to set straight first');
  await editSel(W.sel.length > 1 ? 'Reset rotation ' + W.sel.length : 'Reset rotation', t => ({p: t.p.slice(0, 3).concat([0, 0, 0]), s: t.s || 1}));
}

// Raise by 3 (the CK's Alt+G: lifts the selection 3 units, out of the floor it was set into) and Resnap to grid (the
// CK's Shift+K, Alt+K here: Shift+K is Sky and time): each selected thing's place onto the toolbar's grid size and its
// turn onto its angle step (or the snap-to-reference piece's grid, turned as it is). One Undo each.
async function raiseBy3(){
  if (!W.sel.length) return toast('Select what to raise first');
  await editSel(W.sel.length > 1 ? 'Raise by 3 (' + W.sel.length + ')' : 'Raise by 3', t => ({p: t.p.slice(0, 2).concat([t.p[2] + 3], t.p.slice(3)), s: t.s || 1}));
}
async function resnapToGrid(){
  if (!W.sel.length) return toast('Select what to put on the grid first');
  const step = SNAPS.gstep > 0 ? SNAPS.gstep : 64, turn = (SNAPS.astep > 0 ? SNAPS.astep : 45) * Math.PI / 180;
  const fr = W.gizmo && W.gizmo.snapFrame, inv = fr && fr.quaternion.clone().invert();
  const r4 = v => Math.round(v * 10000) / 10000;
  await editSel(W.sel.length > 1 ? 'Resnap to grid (' + W.sel.length + ')' : 'Resnap to grid', t => {
    const v = new T.Vector3(t.p[0], t.p[1], t.p[2]);
    if (fr) v.sub(fr.origin).applyQuaternion(inv);
    v.set(Math.round(v.x / step) * step, Math.round(v.y / step) * step, Math.round(v.z / step) * step);
    if (fr) v.applyQuaternion(fr.quaternion).add(fr.origin);
    const a = t.p.slice(3).map(x => r4(Math.round(x / turn) * turn));
    return {p: [r4(v.x), r4(v.y), r4(v.z)].concat(a), s: t.s || 1};
  });
  toast('On the ' + step + ' grid' + (fr ? ' of ' + snapRefName() : '') + ', turned to ' + Math.round(turn * 180 / Math.PI) + '° steps');
}

(() => {
  pickLoad(); pickSave();
  setInterval(ghostTick, 400);
  // (ghosts can't be clicked or boxed: pickable() is what both ask)
  const _pickable = pickable;
  pickable = except => _pickable(except).filter(g => !PK.ghost.has(g.userData.thing.key));
  const _showHidden = showHidden;
  showHidden = () => { unghostAll(); _showHidden(); };
  const menu = name => (MENUS.find(m => m[0] === name) || [])[1];
  const view = menu('View'), edit = menu('Edit');
  if (view){
    view.push({label: 'Picking…', key: '/', run: pickingDialog});
    view.push({label: 'Ghost', key: 'Ctrl+Shift+H', run: ghostSel});
  }
  if (edit){
    edit.push({label: 'Select enable children', key: 'Ctrl+1', run: selectEnableChildren});
    edit.push({label: 'Select enable parent', run: selectEnableParent});
    edit.push({label: 'Reset rotation', key: 'Alt+R', run: resetRotation});
    edit.push({label: 'Raise by 3', key: 'Alt+G', run: raiseBy3});
    edit.push({label: 'Resnap to grid', key: 'Alt+K', run: resnapToGrid});
  }
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const ts = selThings();
    if (ts.length){
      const keys = new Set(ts.map(t => t.key));
      const kids = [...W.byKey.values()].filter(g => keys.has(g.userData.thing.ep)).length;
      E.push({label: 'Ghost', icon: 'eyeoff', group: 'View', key: 'Ctrl+Shift+H', run: ghostSel});
      if (kids){
        E.push({label: 'Select enable children', tip: kids + (kids === 1 ? ' thing here has' : ' things here have') + ' the selection as enable parent', icon: 'layers', group: 'Select', key: 'Ctrl+1', run: selectEnableChildren});
        E.push({label: 'Hide enable children', icon: 'eyeoff', group: 'View', run: hideEnableChildren});
      }
      if (ts[0].ep) E.push({label: 'Select enable parent', icon: 'layers', group: 'Select', run: selectEnableParent});
      E.push({label: 'Reset rotation', icon: 'turn', group: 'Transform', key: 'Alt+R', run: resetRotation});
      E.push({label: 'Raise by 3', icon: 'move', group: 'Transform', key: 'Alt+G', run: raiseBy3});
      E.push({label: 'Resnap to grid', icon: 'grid', group: 'Transform', key: 'Alt+K', run: resnapToGrid});
    }
    E.push({label: 'Picking…', icon: 'lock', group: 'Select', key: '/', run: pickingDialog});
    return E;
  };
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Selecting and moving');
  if (sheet) sheet[1].push(['/', 'Picking: which kinds a click can pick'], ['Ctrl+Shift+H', 'Ghost: see-through, clicks go through (Shift+H back)'],
    ['Ctrl+1', 'Select the enable children'], ['Alt+R', 'Reset rotation'],
    ['Alt+G', 'Raise by 3'], ['Alt+K', 'Resnap to grid (the toolbar\'s grid and angle)']);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el) return;
    const k = (e.key || '').toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
    const run = fn => { e.preventDefault(); e.stopPropagation(); const p = fn(); if (p && p.catch) p.catch(fail); };
    if (!ctrl && !e.altKey && e.key === '/') run(pickingDialog);
    else if (ctrl && e.shiftKey && !e.altKey && k === 'h') run(ghostSel);
    else if (ctrl && !e.shiftKey && !e.altKey && e.code === 'Digit1') run(selectEnableChildren);
    else if (e.altKey && !ctrl && !e.shiftKey && k === 'r') run(resetRotation);
    else if (e.altKey && !ctrl && !e.shiftKey && k === 'g') run(raiseBy3);
    else if (e.altKey && !ctrl && !e.shiftKey && k === 'k') run(resnapToGrid);
  }, true);
})();

// ---------- Select only markers (Shift+P; a tester, 8 Dec 2026: "like what P does ... so we could select markers
// without selecting objects"): clicks and box selection pick only markers (XMarkers, idle and furniture markers,
// lights without a lamp, trigger boxes…); markers are shown with it, as they are hidden by default ----------
function setMarkersOnly(on){
  W.markersOnly = !!on;
  if (W.markersOnly && !W.show.markers && typeof setShow === 'function') setShow('markers', true);
  if (W.markersOnly && W.sel.length) select(W.sel.filter(g => g.userData.thing.marker).map(g => g.userData.thing.key));
  const st = $('status');
  let el = $('st-markonly');
  if (!el && st){ el = document.createElement('span'); el.id = 'st-markonly'; el.style.color = 'var(--accent)'; st.insertBefore(el, st.firstChild); }
  if (el){ el.textContent = W.markersOnly ? 'Selecting only markers (Shift+P)' : ''; el.title = 'Shift+P or View › Select only markers switches it off'; }
}
(() => {
  const _pickable = pickable;
  pickable = function(except){ const all = _pickable(except); return W.markersOnly ? all.filter(g => g.userData.thing && g.userData.thing.marker) : all; };
  const view = MENUS.find(m => m[0] === 'View');
  if (view) view[1].push({label: 'Select only markers', key: 'Shift+P', checked: () => !!W.markersOnly, run: () => setMarkersOnly(!W.markersOnly)});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Select only markers', icon: 'marker', group: 'Select', key: 'Shift+P', checked: !!W.markersOnly, run: () => setMarkersOnly(!W.markersOnly)});
    return E;
  };
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Selecting and moving');
  if (sheet) sheet[1].push(['Shift+P', 'Select only markers (they are shown with it)']);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || e.ctrlKey || e.metaKey || e.altKey || !e.shiftKey) return;
    if ((e.key || '').toLowerCase() === 'p'){ e.preventDefault(); setMarkersOnly(!W.markersOnly); toast(W.markersOnly ? 'Selecting only markers' : 'Selecting everything'); }
  });
})();
