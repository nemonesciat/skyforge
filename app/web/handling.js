// ---------- handling things in the Render Window ----------
// The conveniences Morrowind Workshop and FOLab hammered out, for Skyforge:
//   Arrow keys        nudge along the ground as you look (Page Up/Down: up and down; Ctrl+←/→: turn). Shift: ×16
//                     (turn 15°). A step is 1 unit, or the grid step while grid snap is on. A run of presses = one Undo.
//   G / R             pick up and move / turn with the mouse. X Y Z keep to an axis (Shift: the other two), type a
//                     number for an exact amount, click or Enter sets it down, Esc or right-click puts it back.
//   Pivot             what several selected things turn about: the middle of the group, each its own, or the active one.
//   Mouse             Skyforge (right-drag looks, drag draws a box), Creation Kit (drag a thing to slide it, Z+drag
//                     raises it, right-drag a thing turns it), Blender (middle-drag circles; G and R as above).
//   Align, space, settle, groups (Ctrl+G), land after a move, stamp placing: in the right-click menu and the toolbar.
const HP = Object.assign({pivot: 'group', mouse: 'skyforge', land: false, speed: 1, stamp: false},
                         JSON.parse(localStorage.getItem('skyforge-handling') || '{}'));
function hpSave(){ localStorage.setItem('skyforge-handling', JSON.stringify(HP)); }

// ---------- a hint at the bottom of the view, for what keys are doing (never in the way) ----------
function viewHint(html, ms){
  const h = $('hint');
  h.innerHTML = html; h.classList.add('on');
  clearTimeout(viewHint.t);
  if (ms !== 0) viewHint.t = setTimeout(() => h.classList.remove('on'), ms || 2400);
}
function viewHintOff(){ $('hint').classList.remove('on'); }

// ---------- pivot ----------
const PIVOTS = [['group', 'Median point', 'About the middle of the group, at its lowest: they keep their places to each other'],
  ['each', 'Individual origins', 'Each turns where it stands: nothing swings round'],
  ['active', 'Active element', 'About the one clicked last: it stays and the others go round it']];
const PV = {active: null};
W.pivotEach = () => HP.pivot === 'each';
W.blenderMouse = () => HP.mouse === 'blender';
W.pivotAt = () => {
  if (HP.pivot === 'active' && PV.active){
    const g = W.sel.find(x => x.userData.thing.key === PV.active);
    if (g) return g.position.clone();
  }
  const b = new T.Box3();
  for (const g of W.sel){ g.updateMatrixWorld(true); b.expandByObject(g); }
  if (b.isEmpty()) for (const g of W.sel) b.expandByPoint(g.position);
  const c = b.getCenter(new T.Vector3());
  return HP.pivot === 'group' ? new T.Vector3(c.x, c.y, b.min.z) : c;
};
// (the active one: the thing a click added last, or the only one; groups bring their other members along)
(() => {
  const _select = select;
  select = keys => {
    const before = new Set(W.sel.map(g => g.userData.thing.key));
    let list = Array.isArray(keys) ? keys : keys ? [keys] : [];
    const added = list.filter(k => !before.has(k));
    if (added.length === 1 || list.length === 1) PV.active = added.length === 1 ? added[0] : list[0];
    else if (!list.includes(PV.active)) PV.active = list[list.length - 1] || null;
    // (one piece of a group picked on its own (Groups tab, Select just this piece) stays on its own until something
    // else is chosen: a move redraws the cell and selects what moved again, and that brought the whole group back, so
    // the piece had to be picked again after every move (a tester, 2 Dec 2026). Nothing selected keeps the choice.)
    if (GROUPS.opening) GROUPS.solo = new Set(list);
    else if (list.length && !(GROUPS.solo && list.length === GROUPS.solo.size && list.every(k => GROUPS.solo.has(k)))) GROUPS.solo = null;
    if (list.length && !GROUPS.opening && !GROUPS.solo){
      const more = groupsOf(list).flatMap(g => g.keys).filter(k => W.byKey.has(k) && !list.includes(k));
      if (more.length) list = list.concat(more);
    }
    return _select(list);
  };
})();
function setPivot(m){
  HP.pivot = m; hpSave();
  if (W.sel.length > 1){ W.pivot.position.copy(W.pivotAt()); W.pivot.rotation.set(0, 0, 0); W.pivot.updateMatrixWorld(true); }
  $('t-pivot').value = m;
}

// ---------- nudge ----------
const NUDGE = {timer: null};
function nudgeStep(shift){ const s = SNAPS.grid ? SNAPS.gstep : 1; return shift ? s * 16 : s; }
function nudgeTurn(shift){ const s = SNAPS.angle ? SNAPS.astep : 1; return shift ? Math.max(15, s) : s; }
function nudgeAxes(){
  const d = new T.Vector3(); W.cam.getWorldDirection(d);
  const fwd = Math.abs(d.x) > Math.abs(d.y) ? new T.Vector3(Math.sign(d.x), 0, 0) : new T.Vector3(0, Math.sign(d.y) || 1, 0);
  return {fwd, right: new T.Vector3(fwd.y, -fwd.x, 0)};
}
function nudgeKeep(){
  clearTimeout(NUDGE.timer);
  NUDGE.timer = setTimeout(() => {
    NUDGE.timer = null;
    const mode = W.mode; W.mode = 'translate';
    try { commitSelected('Nudge'); } finally { W.mode = mode; }
  }, 450);
}
function nudgeKey(e){
  if (typing(e) || !W.sel.length || W.placing || W.dragging || GRB.on || document.querySelector('.dlg-back') || CM.el) return false;
  const k = e.key;
  if (!['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown'].includes(k) || e.altKey || e.metaKey) return false;
  if (e.ctrlKey){
    if (k !== 'ArrowLeft' && k !== 'ArrowRight') return false;
    const deg = nudgeTurn(e.shiftKey) * (k === 'ArrowLeft' ? 1 : -1);
    // (several: round the pivot, as the handles turn them; Individual origins: each where it stands)
    const up = new T.Vector3(0, 0, 1), rad = deg * Math.PI / 180, c = W.pivot.position;
    for (const g of W.sel){
      g.rotateOnWorldAxis(up, rad);
      if (W.sel.length > 1 && !W.pivotEach()) g.position.sub(c).applyAxisAngle(up, rad).add(c);
    }
    refreshSel(); nudgeKeep();
    viewHint(`Turned ${Math.abs(deg)}° ${deg > 0 ? 'left' : 'right'} · <kbd>Ctrl+←</kbd><kbd>Ctrl+→</kbd> turn · <kbd>Shift</kbd> more`);
    return true;
  }
  const s = nudgeStep(e.shiftKey), {fwd, right} = nudgeAxes(), v = new T.Vector3();
  if (k === 'ArrowUp') v.copy(fwd); else if (k === 'ArrowDown') v.copy(fwd).negate();
  else if (k === 'ArrowRight') v.copy(right); else if (k === 'ArrowLeft') v.copy(right).negate();
  else v.set(0, 0, k === 'PageUp' ? 1 : -1);
  v.multiplyScalar(s);
  for (const g of W.sel) g.position.add(v);
  if (W.sel.length > 1) W.pivot.position.add(v);
  refreshSel(); nudgeKeep();
  viewHint(`Moved ${s} ${({ArrowUp: 'away', ArrowDown: 'nearer', ArrowLeft: 'left', ArrowRight: 'right', PageUp: 'up', PageDown: 'down'})[k]} · ` +
           `<kbd>←</kbd><kbd>→</kbd><kbd>↑</kbd><kbd>↓</kbd> move · <kbd>PgUp</kbd><kbd>PgDn</kbd> up, down · <kbd>Shift</kbd> ×16`);
  return true;
}
addEventListener('keydown', e => { if (nudgeKey(e)){ e.preventDefault(); e.stopPropagation(); } }, true);

// ---------- G and R: pick it up with the mouse ----------
const GRB = {on: null, over: false};
function grbTarget(){ return W.sel.length > 1 ? W.pivot : W.sel[0]; }
function grbAxisVec(a){ return new T.Vector3(a === 'x' ? 1 : 0, a === 'y' ? 1 : 0, a === 'z' ? 1 : 0); }
function grbOnPlane(m, n, p){
  const r = ray(m).ray, den = r.direction.dot(n);
  if (Math.abs(den) < 0.02) return null;
  const t = p.clone().sub(r.origin).dot(n) / den;
  if (t <= 0 || t > 60000) return null;
  return r.origin.clone().addScaledVector(r.direction, t);
}
function grbScreen(p){ return screenOf(p); }
// kind: 'move' or 'turn'; how: 'keys' (G/R: ends on a click) or 'drag' (Creation Kit mouse: ends when let go)
function grbStart(kind, how, m, axis){
  if (!W.sel.length || W.dragging || W.placing || GRB.on) return false;
  m = m || W.mouse; if (!m) return false;
  tool(kind === 'turn' ? 'rotate' : 'translate');
  W.dragging = true; W.grabbing = true;
  gizmoStart();
  const t = grbTarget();
  GRB.on = {kind, how, axis: axis || null, others: false, num: '', m0: {clientX: m.clientX, clientY: m.clientY}, p0: t.position.clone(), q0: t.quaternion.clone()};
  grbNote();
  return true;
}
function grbNote(){
  const G = GRB.on; if (!G) return;
  const ax = G.axis ? (G.others ? 'not ' : '') + G.axis.toUpperCase() : (G.kind === 'turn' ? 'about Z' : 'along the ground');
  viewHint(`<b>${G.kind === 'turn' ? 'Turning' : 'Moving'} ${ax}${G.num ? ': ' + esc(G.num) + (G.kind === 'turn' ? '°' : '') : ''}</b> · ` +
    (G.how === 'drag' ? 'let go to set it down · ' : 'click or <kbd>Enter</kbd> sets it · ') +
    '<kbd>Esc</kbd> puts it back · <kbd>X</kbd><kbd>Y</kbd><kbd>Z</kbd> keep to an axis · type a number' +
    (G.kind === 'move' && typeof snapHintKeys === 'function' ? snapHintKeys() : ''), 0);
}
function grbUpdate(){
  const G = GRB.on; if (!G) return;
  const t = grbTarget(), m = W.mouse || G.m0;
  const num = G.num && G.num !== '-' && G.num !== '.' ? parseFloat(G.num) : null;
  if (G.kind === 'move'){
    let d = new T.Vector3();
    if (num !== null && !isNaN(num)) d = grbAxisVec(G.axis && !G.others ? G.axis : 'x').multiplyScalar(num);
    else if (G.axis && !G.others){
      const a = grbAxisVec(G.axis), cd = dir(), n = cd.clone().sub(a.clone().multiplyScalar(cd.dot(a)));
      if (n.lengthSq() < 1e-6) return;
      n.normalize();
      const p1 = grbOnPlane(m, n, G.p0), p0 = grbOnPlane(G.m0, n, G.p0);
      if (!p1 || !p0) return;
      d = a.multiplyScalar(p1.sub(p0).dot(a));
    } else {
      const n = grbAxisVec(G.others ? G.axis : 'z');
      const p1 = grbOnPlane(m, n, G.p0), p0 = grbOnPlane(G.m0, n, G.p0);
      if (!p1 || !p0) return;
      d = p1.sub(p0);
    }
    const step = num === null && W.gridSnap > 0 ? W.gridSnap : 0;
    if (step) d.set(Math.round(d.x / step) * step, Math.round(d.y / step) * step, Math.round(d.z / step) * step);
    t.position.copy(G.p0).add(d);
    t.quaternion.copy(G.q0);
    W.dragAxis = G.axis === 'z' && !G.others ? 'Z' : null;
  } else {
    const a = grbAxisVec(G.axis || 'z');
    let ang;
    if (num !== null && !isNaN(num)) ang = num * Math.PI / 180;
    else if (G.how === 'drag') ang = (m.clientX - G.m0.clientX) * 0.012;     // (Creation Kit: sideways turns it)
    else {
      const c = grbScreen(G.p0);
      const a0 = Math.atan2(G.m0.clientY - c.y, G.m0.clientX - c.x), a1 = Math.atan2(m.clientY - c.y, m.clientX - c.x);
      ang = (a1 - a0) * (dir().dot(a) < 0 ? -1 : 1);
    }
    if (num === null && turnSnapNow()){ const s = turnSnapStep() * Math.PI / 180; ang = Math.round(ang / s) * s; }
    t.position.copy(G.p0);
    t.quaternion.copy(new T.Quaternion().setFromAxisAngle(a, ang)).multiply(G.q0);
  }
  t.updateMatrixWorld(true);
  gizmoFollow();
}
function grbEnd(keep){
  const G = GRB.on; if (!G) return;
  GRB.on = null; W.grabbing = false;
  viewHintOff();
  if (keep){
    if (G.kind === 'move' && W.landAfter && W.dragAxis !== 'Z' && !W.snapLast) landSelected();
    W.dragging = false;
    commitSelected(G.kind === 'turn' ? 'Turn' : 'Move');
  } else {
    const s = new T.Vector3();
    W.sel.forEach((g, i) => { if (W.dragFrom && W.dragFrom.each[i]) W.dragFrom.each[i].decompose(g.position, g.quaternion, s); });
    if (W.sel.length > 1 && W.dragFrom) W.dragFrom.pivot.decompose(W.pivot.position, W.pivot.quaternion, s);
    W.dragging = false;
    refreshSel();
    toast('Put back');
  }
  W.dragFrom = null; W.snapBoxes = null;
  if (W.snapEnd) W.snapEnd();
}
$('view').addEventListener('mouseenter', () => { GRB.over = true; });
$('view').addEventListener('mouseleave', () => { GRB.over = false; });
const CK_HELD = {};
addEventListener('keydown', e => {
  if (typing(e)) return;
  const k = (e.key || '').toLowerCase();
  if (['x', 'y', 'z'].includes(k) && !e.ctrlKey) CK_HELD[k] = true;
  const stop = () => { e.preventDefault(); e.stopImmediatePropagation(); };
  if (typeof snapKey === 'function' && snapKey(e)){ stop(); return; }     // (V, E, T, O while moving: snap.js)
  if (GRB.on){
    const G = GRB.on;
    if (e.key === 'Escape'){ stop(); grbEnd(false); return; }
    if (e.key === 'Enter'){ stop(); grbUpdate(); grbEnd(true); return; }
    if (k === 'x' || k === 'y' || k === 'z'){
      stop();
      if (G.axis === k && G.others === e.shiftKey){ G.axis = null; G.others = false; } else { G.axis = k; G.others = e.shiftKey; }
      grbNote(); grbUpdate(); return;
    }
    if (/^[0-9]$/.test(e.key) || e.key === '.' || (e.key === '-' && !G.num)){ stop(); G.num += e.key; grbNote(); grbUpdate(); return; }
    if (e.key === 'Backspace'){ stop(); G.num = G.num.slice(0, -1); grbNote(); grbUpdate(); return; }
    if (moveKey(e) || k === 'g' || k === 'r') stop();
    return;
  }
  if (e.ctrlKey || e.metaKey || e.altKey || !GRB.over || document.querySelector('.dlg-back') || CM.el) return;
  if (k === 'g' || k === 'r'){ if (grbStart(k === 'r' ? 'turn' : 'move', 'keys')) stop(); }
}, true);
addEventListener('keyup', e => { const k = (e.key || '').toLowerCase(); if (CK_HELD[k]) CK_HELD[k] = false; }, true);
addEventListener('blur', () => { for (const k in CK_HELD) CK_HELD[k] = false; });
addEventListener('pointermove', () => { if (GRB.on) grbUpdate(); });
addEventListener('pointerdown', e => {
  if (!GRB.on || GRB.on.how !== 'keys') return;
  e.preventDefault(); e.stopImmediatePropagation();
  if (e.button === 0){ grbUpdate(); grbEnd(true); } else grbEnd(false);
}, true);
addEventListener('pointerup', e => {
  if (!GRB.on || GRB.on.how !== 'drag') return;
  e.preventDefault(); e.stopImmediatePropagation();
  grbUpdate(); grbEnd(true);
}, true);

// ---------- the Creation Kit's mouse: drag a thing to slide it, Z+drag raises it, right-drag a thing turns it ----------
$('view').addEventListener('pointerdown', e => {
  if (HP.mouse !== 'ck' || W.placing || GRB.on || e.altKey || (e.button !== 0 && e.button !== 2)) return;
  if (e.button === 0 && (W.dragging || W.gizmo.axis)) return;            // (the handles still work)
  const h = hitThing(e);
  if (!h || !h.group) return;
  const key = h.group.userData.thing.key;
  if (!W.sel.includes(h.group)){
    if (e.button === 2) return;                                         // (right on something unselected: the menu, as ever)
    select(e.shiftKey || e.ctrlKey ? W.sel.map(g => g.userData.thing.key).concat(key) : [key]);
  }
  const start = {clientX: e.clientX, clientY: e.clientY}, button = e.button;
  e.preventDefault(); e.stopPropagation();
  // (it becomes a drag once the mouse has gone 4 pixels: a plain click still just selects, a right-click still opens the menu)
  const mv = ev => {
    if (Math.hypot(ev.clientX - start.clientX, ev.clientY - start.clientY) < 4) return;
    removeEventListener('pointermove', mv, true); removeEventListener('pointerup', up, true);
    W.mouse = {clientX: ev.clientX, clientY: ev.clientY};
    const axis = CK_HELD.z ? 'z' : CK_HELD.x ? 'x' : CK_HELD.y ? 'y' : null;
    grbStart(button === 2 ? 'turn' : 'move', 'drag', start, button === 2 ? (CK_HELD.x ? 'x' : CK_HELD.y ? 'y' : null) : axis);
    grbUpdate();
  };
  const up = ev => {
    removeEventListener('pointermove', mv, true); removeEventListener('pointerup', up, true);
    if (button === 2) W.onContext(ev, key, h.point);
  };
  addEventListener('pointermove', mv, true); addEventListener('pointerup', up, true);
}, true);

// ---------- align, space, settle ----------
async function moveEach(label, fn){
  const ts = selThingsNow(); if (!ts.length) return;
  const changes = [];
  ts.forEach((t, i) => { const p = fn(t, i, ts); if (p) changes.push({key: t.key, p}); });
  if (!changes.length) return;
  await send('/api/edit', {label, changes});
  await refresh(ts.map(t => t.key));
}
function alignTo(axis){
  const ref = (W.sel.find(g => g.userData.thing.key === PV.active) || W.sel[0]).userData.thing;
  return moveEach('Align ' + 'XYZ'[axis], t => { const p = t.p.slice(); p[axis] = ref.p[axis]; return p; });
}
function spaceEvenly(axis){
  return moveEach('Space along ' + 'XY'[axis], (t, i, ts) => {
    const sorted = ts.slice().sort((a, b) => a.p[axis] - b.p[axis]);
    const lo = sorted[0].p[axis], hi = sorted[sorted.length - 1].p[axis], n = sorted.indexOf(t);
    const p = t.p.slice(); p[axis] = lo + (hi - lo) * n / Math.max(1, sorted.length - 1); return p;
  });
}
function alignTurns(){
  const ref = (W.sel.find(g => g.userData.thing.key === PV.active) || W.sel[0]).userData.thing;
  return moveEach('Align turns', t => t.p.slice(0, 3).concat(ref.p.slice(3)));
}
// each comes down (or up) onto what's below it, one by one: rocks and plants on uneven ground, books on a shelf
async function settleEach(){
  const moved = [];
  for (const g of W.sel){
    const z = dropDown(g, true);
    if (z === null || Math.abs(z - g.position.z) < 0.05) continue;
    const t = g.userData.thing, p = t.p.slice(); p[2] = Math.round(z * 100) / 100;
    moved.push({key: t.key, p});
  }
  if (!moved.length){ toast('Everything already rests on something'); return; }
  await send('/api/edit', {label: 'Settle ' + moved.length, changes: moved});
  await refresh(moved.map(m => m.key));
}

// ---------- groups: one click selects the whole group (kept in this browser, for the active file) ----------
const GROUPS = {opening: false};
function groupsKey(){ return 'skyforge-groups:' + ((S.state && S.state.active) || 'none'); }
function groupsAll(){ try { return JSON.parse(localStorage.getItem(groupsKey())) || []; } catch (e) { return []; } }
// (after Save: a thing placed since the last one has a lasting key now; groups kept under the old keys (and, for a
// first Save, under no plugin's name) follow it. map: {'+0008F8': 'MyMod.esp:0008F8'})
function groupsRemap(oldActive, newActive, map){
  const from = 'skyforge-groups:' + (oldActive || 'none'), to = 'skyforge-groups:' + (newActive || 'none');
  let all; try { all = JSON.parse(localStorage.getItem(from)) || []; } catch (e) { all = []; }
  if (!all.length) return;
  // (Save As: the plugin's own things are keyed by its new name too)
  const ren = k => map[k] || (oldActive && newActive && oldActive !== newActive && k.toLowerCase().startsWith(oldActive.toLowerCase() + ':')
    ? newActive + k.slice(oldActive.length) : k);
  const out = all.map(g => Object.assign({}, g, {keys: g.keys.map(ren).filter(k => !k.startsWith('+') || k.startsWith('+C'))}))
    .filter(g => g.keys.length > 1);
  localStorage.setItem(to, JSON.stringify(out));
  if (from !== to) localStorage.removeItem(from);
}
function groupsOf(keys){ return groupsAll().filter(g => g.keys.some(k => keys.includes(k))); }
function groupSel(){
  const keys = W.sel.map(g => g.userData.thing.key);
  if (keys.length < 2){ toast('Select two or more things to group'); return; }
  const all = groupsAll().filter(g => !g.keys.some(k => keys.includes(k)));
  all.push({keys}); localStorage.setItem(groupsKey(), JSON.stringify(all));
  toast('Grouped ' + keys.length + ': a click on one selects them all (Ctrl+Shift+G ungroups)');
}
function ungroupSel(){
  const keys = W.sel.map(g => g.userData.thing.key);
  const all = groupsAll(), left = all.filter(g => !g.keys.some(k => keys.includes(k)));
  localStorage.setItem(groupsKey(), JSON.stringify(left));
  toast(all.length - left.length ? 'Ungrouped' : 'Not in a group');
}
function selectOnly(keys){ GROUPS.opening = true; try { select(keys); } finally { GROUPS.opening = false; } }

// ---------- what's on top: everything resting on the selected thing (a table's plates, a shelf's books) ----------
function selectOnTop(){
  if (W.sel.length !== 1) return;
  const base = W.sel[0], b = new T.Box3().setFromObject(base);
  const on = [...W.byKey.values()].filter(g => g !== base && g.visible).filter(g => {
    const o = new T.Box3().setFromObject(g); if (o.isEmpty()) return false;
    const c = o.getCenter(new T.Vector3());
    return c.x > b.min.x && c.x < b.max.x && c.y > b.min.y && c.y < b.max.y && o.min.z > b.min.z + 2 && o.min.z < b.max.z + 12;
  });
  selectOnly([base].concat(on).map(g => g.userData.thing.key));
  toast(on.length ? 'Selected it and ' + on.length + ' on it' : 'Nothing rests on it');
}

// ---------- the toolbar: pivot, land after a move ----------
(() => {
  const grp = document.querySelector('#toolbar .tgrp:nth-child(2)');
  grp.insertAdjacentHTML('beforeend', `<span class="tsep"></span><select id="t-pivot" title="Pivot: what several selected things turn about">` +
    PIVOTS.map(([k, l, tip]) => `<option value="${k}" title="${esc(tip)}">${l}</option>`).join('') + '</select>');
  $('t-pivot').value = HP.pivot;
  $('t-pivot').onchange = e => setPivot(e.target.value);
  const edit = $('t-drop').parentElement;
  edit.insertAdjacentHTML('afterbegin', `<button class="tb" id="t-land" title="Land on what's below after a move. Right-click › Transform: several each on its own, leaning with the ground">${icon('ground')}<i class="dot"></i></button>`);
  $('t-land').onclick = () => { HP.land = !HP.land; hpSave(); landSync(); toast(HP.land ? 'Moved things land on what\'s below' : 'Moved things stay where they\'re put'); };
})();
function landSync(){ W.landAfter = HP.land; $('t-land').classList.toggle('on', HP.land); }

// Landing (a tester, 2 Dec 2026: a prefab dragged over hills; "it should work regardless of single object, multiple
// objects, grouped objects or prefab objects"): HP.landEach = each piece comes down onto the ground under it (off: all
// by what the lowest needs, so a building in pieces keeps its shape); HP.landTilt = each leans with the slope under it.
// Works after a move or a grab (with Land after a move), and while placing: one thing leans in hand, a prefab's pieces
// each land and lean before it goes down. A piece resting on another piece of the same set (a plate on a table) isn't
// dropped through it: it rides with the one under it.
const LEAN_MAX = 35;       // degrees: steeper than this (a cliff, a wall) and it stays upright
const UP = new T.Vector3(0, 0, 1);
// the surface under the middle of world box b: {z, n} (n the face's normal, up when it has none) or null.
// (pieces being placed have raycast switched off, and except: things not to land on)
function surfaceBelow(b, except){
  const c = b.getCenter(new T.Vector3());
  const r = new T.Raycaster(new T.Vector3(c.x, c.y, b.max.z + 2), new T.Vector3(0, 0, -1), 0, 20000);
  const hit = r.intersectObjects(visibleGroups(except).concat(W.lands ? [...W.lands] : []), true)[0];
  if (!hit) return null;
  const n = hit.face ? hit.face.normal.clone().transformDirection(hit.object.matrixWorld) : UP.clone();
  if (n.z < 0) n.negate();
  return {z: hit.point.z, n};
}
// The slope under the whole of world box b, not one face under its middle (a tester, 6 Dec 2026: a long log dropped
// with Lean with the ground stayed level, one end in the hill: the face under its middle was nearly flat). Rays at 3 x 3
// points across its footprint (0.45 of each half-width out), a plane fitted through what they hit; its normal, or the
// middle face's when fewer than 3 hit or the points don't spread.
function slopeUnder(b, except, s0){
  const c = b.getCenter(new T.Vector3()), hx = (b.max.x - b.min.x) * 0.45, hy = (b.max.y - b.min.y) * 0.45;
  const targets = visibleGroups(except).concat(W.lands ? [...W.lands] : []), pts = [];
  for (const fx of [-1, 0, 1]) for (const fy of [-1, 0, 1]){
    const r = new T.Raycaster(new T.Vector3(c.x + fx * hx, c.y + fy * hy, b.max.z + 2), new T.Vector3(0, 0, -1), 0, 20000);
    const hit = r.intersectObjects(targets, true)[0];
    if (hit) pts.push(hit.point);
  }
  if (pts.length < 3 || (hx < 8 && hy < 8)) return s0 ? s0.n : UP.clone();
  // (least squares z = a x + b y + c, about the points' middle)
  const m = pts.reduce((a, p) => a.add(p), new T.Vector3()).divideScalar(pts.length);
  let xx = 0, xy = 0, yy = 0, xz = 0, yz = 0;
  for (const p of pts){ const dx = p.x - m.x, dy = p.y - m.y, dz = p.z - m.z; xx += dx * dx; xy += dx * dy; yy += dy * dy; xz += dx * dz; yz += dy * dz; }
  const det = xx * yy - xy * xy;
  if (Math.abs(det) < 1e-6) return s0 ? s0.n : UP.clone();
  const ga = (xz * yy - yz * xy) / det, gb = (yz * xx - xz * xy) / det;
  return new T.Vector3(-ga, -gb, 1).normalize();
}
// node's world turn made to stand on a face with normal n (its own heading kept), within LEAN_MAX
function leanTo(node, n){
  const to = n.angleTo(UP) > LEAN_MAX * Math.PI / 180 ? UP : n;
  node.updateMatrixWorld(true);
  const wq = node.getWorldQuaternion(new T.Quaternion());
  const now = UP.clone().applyQuaternion(wq);
  wq.premultiply(new T.Quaternion().setFromUnitVectors(now, to));
  const pq = node.parent ? node.parent.getWorldQuaternion(new T.Quaternion()) : new T.Quaternion();
  node.quaternion.copy(pq.invert().multiply(wq));
  node.updateMatrixWorld(true);
}
function raiseWorld(node, dz){
  const wp = node.getWorldPosition(new T.Vector3()); wp.z += dz;
  node.position.copy(node.parent ? node.parent.worldToLocal(wp) : wp);
  node.updateMatrixWorld(true);
}
// A decal (decals.js) lies on its face: it projects along its own +Y, so "upright" means nothing to it. Landed, it
// keeps its turn and moves along its own facing onto the nearest surface it faces (the tester, 6 Dec 2026: three
// blood decals stood up on end after a move, turned by Lean with the ground). false when there's nothing in reach.
function isDecal(node){ return !!(node.userData.thing && node.userData.thing.decal); }
function landDecal(node, except){
  node.updateMatrixWorld(true);
  const d = new T.Vector3(0, 1, 0).applyQuaternion(node.getWorldQuaternion(new T.Quaternion())).normalize();
  const p = node.getWorldPosition(new T.Vector3());
  const r = new T.Raycaster(p.clone().addScaledVector(d, -60), d, 0, 400);
  const skip = new Set((except || []).concat([node]));
  const hit = r.intersectObjects(visibleGroups([...skip]).concat(W.lands ? [...W.lands] : []), true)
    .find(h => { let o = h.object; while (o && !o.userData.thing) o = o.parent; return !o || !isDecal(o); });
  if (!hit) return false;
  const at = hit.point.clone().addScaledVector(d, -1.5);
  node.position.copy(node.parent ? node.parent.worldToLocal(at) : at);
  node.updateMatrixWorld(true);
  return true;
}
// each of nodes onto what's below it; lean: tilted to the slope too. except: what the rays go through.
function landEach(nodes, lean, except){
  for (const n of nodes) if (isDecal(n)) landDecal(n, except);
  nodes = nodes.filter(n => !isDecal(n));
  const box = n => { const b = meshBox(n); return b.isEmpty() ? null : b; };     // (by the mesh, not turned boxes)
  const all = nodes.map(n => ({n, b: box(n)})).filter(x => x.b).sort((a, c) => a.b.min.z - c.b.min.z);
  const lap = (a, c) => a.min.x < c.max.x && a.max.x > c.min.x && a.min.y < c.max.y && a.max.y > c.min.y;
  for (const x of all){
    // (resting on another of the set: its top within 12 of this one's bottom, under it)
    const on = all.filter(y => y !== x && y.done && lap(x.b, y.b) && Math.abs(y.b0.max.z - x.b.min.z) <= 12)
      .sort((a, c) => c.b0.max.z - a.b0.max.z)[0];
    x.b0 = x.b.clone();
    if (on){ raiseWorld(x.n, on.dz); x.dz = on.dz; x.done = true; continue; }
    const s0 = surfaceBelow(x.b, except);
    if (lean && s0) leanTo(x.n, slopeUnder(x.b, except, s0));
    const b = box(x.n), rise = b ? restRise(x.n, visibleGroups(except).concat(W.lands ? [...W.lands] : []), b, true) : null;
    x.dz = rise === null ? 0 : rise;                 // (by its own foot: world.js footPoints)
    if (rise !== null) raiseWorld(x.n, x.dz);
    x.done = true;
  }
}
(() => {
  const _land = landSelected;
  landSelected = () => {
    // (decals each onto the surface they face, turn kept; the rest as set)
    const dec = W.sel.filter(isDecal);
    if (dec.length){
      for (const g of dec) landDecal(g, W.sel);
      if (dec.length === W.sel.length){ refreshSel(); return; }
      const keep = W.sel; W.sel = W.sel.filter(g => !isDecal(g));
      try { if (!HP.landEach && !HP.landTilt) _land(); else landEach(W.sel, HP.landTilt, keep); }
      finally { W.sel = keep; }
      refreshSel();
      return;
    }
    if (!HP.landEach && !HP.landTilt) return _land();
    landEach(W.sel, HP.landTilt, W.sel);
    refreshSel();
  };
  // placing: one thing leans in hand; a prefab's pieces land each (as the ghost moves, a few times a second)
  const _ghost = placeGhost;
  let last = 0;
  placeGhost = function(e){
    _ghost(e);
    const g = W.ghost;
    if (!g || !g.visible || !W.placing || (!HP.landEach && !HP.landTilt)) return;
    if (W.placing.items){
      const now = performance.now(); if (now - last < 80) return; last = now;
      for (const c of g.children){ if (!c.userData.home) c.userData.home = [c.position.clone(), c.quaternion.clone()]; c.position.copy(c.userData.home[0]); c.quaternion.copy(c.userData.home[1]); }
      g.updateMatrixWorld(true);          // (where the ghost is now, before its pieces are measured)
      landEach(g.children, HP.landTilt, []);
    } else if (HP.landTilt){
      g.rotation.set(0, 0, -W.place.yaw);
      g.updateMatrixWorld(true);
      const b = new T.Box3().setFromObject(g); if (b.isEmpty()) return;
      const s = surfaceBelow(b, []); if (!s) return;
      leanTo(g, slopeUnder(b, [], s));
      const rise = restRise(g, visibleGroups([]).concat(W.lands ? [...W.lands] : []), null, true);   // (leaned: its foot back on the slope)
      if (rise !== null){ g.position.z += rise + W.place.raise; g.updateMatrixWorld(true); }
    }
  };
  const _at = placeAt;
  placeAt = function(e){
    if (!W.placing || (!HP.landEach && !HP.landTilt)) return _at(e);
    last = 0; placeGhost(e);
    const g = W.ghost; if (!g || !g.visible) return;
    const p = gameP(g);
    if (W.placing.items){
      // (the pieces as they now stand in the prefab's own frame; the prefab put down unturned at the ghost's turn)
      const items = W.placing.items.map((it, n) => { const c = g.children[n]; return c ? Object.assign({}, it, {p: gameP(c)}) : it; });
      W.onPlace(Object.assign({}, W.placing, {items}), [p[0], p[1], p[2], 0, 0, Math.round(W.place.yaw * 10000) / 10000].map(v => Math.round(v * 100) / 100), W.place.scale);
    } else W.onPlace(W.placing, [p[0], p[1], p[2], p[3], p[4], p[5]].map((v, i) => i < 3 ? Math.round(v * 100) / 100 : v), W.place.scale);
  };
})();
function setLandEach(on){
  HP.landEach = on; if (!on) HP.landTilt = false; else HP.land = true;
  hpSave(); landSync(); toast(on ? 'Each piece lands on its own: moved, grouped, placed or a prefab' : 'Several land together, keeping their shape');
}
function setLandTilt(on){
  HP.landTilt = on; if (on){ HP.landEach = true; HP.land = true; }
  hpSave(); landSync(); toast(on ? 'Landed and placed things lean with the ground (up to ' + LEAN_MAX + '°)' : 'Landed things stay upright');
}
landSync();
W.speed = HP.speed;

// ---------- the right-click menu gains these ----------
(() => {
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point), n = W.sel.length;
    if (n){
      E.push({label: 'Grab and move', icon: 'move', group: 'Transform', key: 'G', run: () => grbStart('move', 'keys', S.mouse)});
      E.push({label: 'Grab and turn', icon: 'rotate', group: 'Transform', key: 'R', run: () => grbStart('turn', 'keys', S.mouse)});
      E.push({label: 'Settle each onto what\'s below', icon: 'ground', group: 'Transform', run: settleEach});
      E.push({label: 'Land after a move', icon: 'ground', group: 'Transform', checked: !!HP.land, run: () => $('t-land').click()});
      E.push({label: 'Land each piece on its own', icon: 'ground', group: 'Transform', checked: !!HP.landEach, run: () => setLandEach(!HP.landEach),
        hint: 'Each piece (several selected, a group, a prefab being placed) comes down onto the ground under it, instead of all by the same amount; one resting on another rides with it'});
      E.push({label: 'Lean with the ground', icon: 'ground', group: 'Transform', checked: !!HP.landTilt, run: () => setLandTilt(!HP.landTilt),
        hint: 'Landed and placed things tilt to the slope under them, one thing or a prefab’s pieces (up to ' + LEAN_MAX + '°; steeper stays upright)'});
      E.push({label: 'Select it and what\'s on it', icon: 'layers', group: 'Select', run: selectOnTop, disabled: n !== 1});
    }
    if (n > 1){
      for (const [i, a] of ['X', 'Y', 'Z'].entries()) E.push({label: 'Align ' + a + ' to the active one', icon: 'grid', group: 'Arrange', gicon: 'grid', run: () => alignTo(i)});
      E.push({label: 'Align turns to the active one', icon: 'turn', group: 'Arrange', run: alignTurns});
      E.push({label: 'Space evenly along X', icon: 'grid', group: 'Arrange', run: () => spaceEvenly(0)});
      E.push({label: 'Space evenly along Y', icon: 'grid', group: 'Arrange', run: () => spaceEvenly(1)});
      E.push({label: 'Group', icon: 'layers', group: 'Select', key: 'Ctrl+G', run: groupSel});
      for (const [k, l] of PIVOTS) if (k !== HP.pivot) E.push({label: 'Pivot: ' + l, icon: 'focus', group: 'Arrange', run: () => { setPivot(k); toast('Pivot: ' + l); }});
    }
    if (n && groupsOf(W.sel.map(g => g.userData.thing.key)).length) E.push({label: 'Ungroup', icon: 'layers', group: 'Select', key: 'Ctrl+Shift+G', run: ungroupSel});
    // (a click on a grouped piece selects the whole group: this one, to move, turn or scale it alone (a tester, 2 Dec 2026))
    if (key && n > 1 && W.byKey.has(key) && groupsOf([key]).length)
      E.unshift({label: 'Select just this piece', icon: 'cube', group: 'Select', quick: true, run: () => {
        selectOnly([key]); if (typeof showRecord === 'function') showRecord(key, W.byKey.get(key).userData.thing);
      }});
    return E;
  };
})();
CM_GROUP_ORDER.splice(2, 0, 'Arrange');
addEventListener('keydown', e => {
  if (typing(e) || document.querySelector('.dlg-back') || CM.el) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'g'){ e.preventDefault(); e.shiftKey ? ungroupSel() : groupSel(); }
});

// ---------- local axes: the handles follow the selection's own turn (a tester, 28 Nov 2026: "rotating an object
// doesnt align the xyz axis to the new direction") ----------
// The toolbar's axes button, L, or right-click › Transform; remembered. Several selected: the handles sit in their
// middle, unturned, so it's the world's axes then. (G/R grab's X/Y/Z and the arrow-key nudge stay the world's.)
function setLocalAxes(on){
  HP.local = !!on; hpSave();
  if (W.gizmo) W.gizmo.setSpace(HP.local ? 'local' : 'world');
  const b = $('t-local');
  if (b){ b.classList.toggle('on', HP.local); b.title = 'Local axes (L): ' + (HP.local ? 'on, the handles follow the selection\'s own turn' : 'off, the handles follow the world\'s X, Y and Z'); }
}
$('t-local').onclick = () => { setLocalAxes(!HP.local); toast(HP.local ? 'Local axes: the handles follow the thing\'s own turn' : 'World axes'); };
addEventListener('keydown', e => {
  if (typing(e) || document.querySelector('.dlg-back') || CM.el || GRB.on || e.ctrlKey || e.metaKey || e.altKey) return;
  if ((e.key || '').toLowerCase() === 'l'){ e.preventDefault(); $('t-local').click(); }
});
(() => {
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (W.sel.length) E.push({label: HP.local ? 'World axes' : 'Local axes', icon: 'axes', group: 'Transform', key: 'L', run: () => $('t-local').click()});
    return E;
  };
})();
(function initLocal(){ if (W.gizmo) setLocalAxes(HP.local); else setTimeout(initLocal, 200); })();


// ---------- Select only my plugin's things (a tester, 30 Nov 2026: "a toggle select of only objects that we added or
// changed on plugin so it won't touch any objects that are not on plugin data") ----------
// P, View › Select only my plugin's things, right-click › Select. Clicks and box selection then pick only what the
// active plugin places or changes (saved or not); the rest stays drawn, and can't be picked or moved by accident.
function setMineOnly(on){
  W.mineOnly = !!on; HP.mineOnly = W.mineOnly; hpSave();
  const st = $('status');
  let el = $('st-mine');
  if (!el && st){ el = document.createElement('span'); el.id = 'st-mine'; el.style.color = 'var(--accent)'; st.insertBefore(el, st.firstChild); }
  if (el){ el.textContent = W.mineOnly ? "Selecting only your plugin's things (P)" : ''; el.title = "P or View › Select only my plugin's things switches it off"; }
  if (W.mineOnly && W.sel.length){ const keep = W.sel.filter(g => thingMine(g.userData.thing)).map(g => g.userData.thing.key); select(keep); }
}
(() => {
  const view = MENUS.find(m => m[0] === 'View');
  if (view) view[1].push({label: "Select only my plugin's things", key: 'P', checked: () => !!W.mineOnly, run: () => setMineOnly(!W.mineOnly)});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: "Select only my plugin's things", icon: 'lock', group: 'Select', key: 'P', checked: !!W.mineOnly, run: () => setMineOnly(!W.mineOnly)});
    return E;
  };
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Selecting and moving');
  if (sheet) sheet[1].push(['P', "Select only your plugin's things (placed or changed)"]);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
    if ((e.key || '').toLowerCase() === 'p'){ e.preventDefault(); setMineOnly(!W.mineOnly); toast(W.mineOnly ? "Selecting only your plugin's things" : 'Selecting everything'); }
  });
  if (HP.mineOnly) setTimeout(() => setMineOnly(true), 0);
})();

// ---------- hold Ctrl while turning: the turn step on (or off, when it's on) for as long as Ctrl is held ----------
// (a tester, 7 Dec 2026: "snappy by angle while holding a modifier key"; Blender's Ctrl does the same)
const TURN_CTRL = {on: false};
function turnSnapStep(){ return SNAPS.astep > 0 ? SNAPS.astep : 15; }
function turnSnapNow(){ return !!SNAPS.angle !== TURN_CTRL.on; }
function turnSnapApply(){
  if (!W.gizmo) return;
  W.gizmo.setRotationSnap(turnSnapNow() ? turnSnapStep() * Math.PI / 180 : null);
}
(() => {
  const set = on => {
    if (TURN_CTRL.on === on) return;
    TURN_CTRL.on = on; turnSnapApply();
    if (GRB.on) grbUpdate();
  };
  addEventListener('keydown', e => { if (e.key === 'Control') set(true); }, true);
  addEventListener('keyup', e => { if (e.key === 'Control') set(false); }, true);
  addEventListener('blur', () => set(false));
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Selecting and moving');
  if (sheet) sheet[1].push(['Hold Ctrl while turning', 'Turn in steps (the turn step; off if steps are on)']);
})();
