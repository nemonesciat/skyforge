// ---------- Free camera (a tester, 30 Nov 2026: "a fast, responsive Free Camera … with a fullscreen mode and an option
// to toggle collision/clipping") ----------
// C (View › Free camera, right-click › View): the mouse looks round with no button held, as the game's free camera;
// W A S D Q E fly with a short ease in and out; the wheel sets the speed as you go; Shift is faster; a click selects
// what's under the cross in the middle; C or Esc gives the mouse back. Through walls (View › Free camera through
// walls, or V while flying) switches clipping: off, the camera stops at walls, floors and the ground and slides along
// them. Full view (F11) is the fullscreen for it. The usual camera (right-drag, instant WASD) is left as it was.
const FCAM = {on: false, through: localStorage.getItem('skyforge-fc-through') !== '0', speed: +(localStorage.getItem('skyforge-fc-speed') || 1),
            vel: null, cross: null, note: null};
const FCAM_RADIUS = 18;           // (how near a wall the camera may come, with clipping on)

function freeCam(on){
  on = on === undefined ? !FCAM.on : !!on;
  if (on === FCAM.on) return;
  const el = W.ren && W.ren.domElement;
  if (!el) return;
  FCAM.on = on;
  if (on){
    FCAM.vel = new THREE.Vector3();
    if (!FCAM.cross){
      FCAM.cross = document.createElement('div');
      FCAM.cross.className = 'fc-cross';
      FCAM.note = document.createElement('div');
      FCAM.note.className = 'fc-note';
      W.box.appendChild(FCAM.cross); W.box.appendChild(FCAM.note);
    }
    FCAM.cross.style.display = FCAM.note.style.display = '';
    fcNote();
    try { const p = el.requestPointerLock(); if (p && p.catch) p.catch(() => {}); } catch (e) {}
  } else {
    if (document.pointerLockElement === el) document.exitPointerLock();
    if (FCAM.cross) FCAM.cross.style.display = FCAM.note.style.display = 'none';
    W.keys = {};
  }
}

function fcNote(){
  if (!FCAM.note) return;
  FCAM.note.textContent = `Free camera · speed ${FCAM.speed < 1 ? FCAM.speed.toFixed(2) : FCAM.speed.toFixed(1)}× (wheel) · ` +
    `${FCAM.through ? 'through walls' : 'stops at walls'} (V) · C or Esc to leave`;
}

function fcThrough(v){
  FCAM.through = v === undefined ? !FCAM.through : !!v;
  localStorage.setItem('skyforge-fc-through', FCAM.through ? '1' : '0');
  fcNote();
  if (!FCAM.on) toast(FCAM.through ? 'Free camera goes through walls' : 'Free camera stops at walls');
}

// (the camera moved by d, stopping FCAM_RADIUS short of what's in the way and sliding along it, up to twice)
function fcCollide(p, d){
  const groups = (typeof visibleGroups === 'function' ? visibleGroups() : []).concat(W.lands ? [...W.lands] : []);
  for (let n = 0; n < 2; n++){
    const len = d.length();
    if (len < 1e-4) return;
    const r = new THREE.Raycaster(p, d.clone().normalize(), 0, len + FCAM_RADIUS);
    const hit = r.intersectObjects(groups, true).find(h => h.face && !(h.object.material && (h.object.material.transparent || h.object.material.userData.fx)));
    if (!hit){ p.add(d); return; }
    const nrm = hit.face.normal.clone().transformDirection(hit.object.matrixWorld);
    if (nrm.dot(d) > 0) nrm.negate();
    const go = Math.max(0, hit.distance - FCAM_RADIUS);
    p.addScaledVector(d.clone().normalize(), go);
    // (what's left of the move, along the surface)
    const left = d.clone().multiplyScalar(1 - go / len);
    d = left.addScaledVector(nrm, -left.dot(nrm));
  }
}

{
  const _move = move;
  move = dt => {
    if (!FCAM.on) return _move(dt);
    const k = W.keys;
    const f = dir(), r = new THREE.Vector3(Math.sin(W.yaw), -Math.cos(W.yaw), 0);
    const want = new THREE.Vector3();
    if (k.w) want.add(f); if (k.s) want.sub(f);
    if (k.d) want.add(r); if (k.a) want.sub(r);
    if (k.e) want.z += 1; if (k.q) want.z -= 1;
    if (want.lengthSq()) want.normalize().multiplyScalar(900 * FCAM.speed * (k.shift ? 3.5 : 1) * (W.speed || 1));
    // (eased: up to speed in about a tenth of a second, and to a stop as quickly)
    FCAM.vel.lerp(want, 1 - Math.exp(-dt * 14));
    if (FCAM.vel.lengthSq() < 0.5 && !want.lengthSq()) FCAM.vel.set(0, 0, 0);
    const d = FCAM.vel.clone().multiplyScalar(dt);
    if (FCAM.through) W.cam.position.add(d); else fcCollide(W.cam.position, d);
    look();
  };
  const el = () => W.ren && W.ren.domElement;
  document.addEventListener('pointerlockchange', () => { if (FCAM.on && document.pointerLockElement !== el()) freeCam(false); });
  addEventListener('mousemove', e => {
    // (the mouse held by the view; if the browser wouldn't give it, it still looks while over the view)
    if (!FCAM.on || (document.pointerLockElement !== el() && !(W.box && W.box.contains(e.target)))) return;
    W.yaw -= e.movementX * 0.0022;
    W.pitch = Math.max(-1.55, Math.min(1.55, W.pitch - e.movementY * 0.0022));
  });
  // (the wheel: speed while flying, nothing else)
  addEventListener('wheel', e => {
    if (!FCAM.on) return;
    e.preventDefault(); e.stopPropagation();
    FCAM.speed = Math.max(0.05, Math.min(40, FCAM.speed * (e.deltaY < 0 ? 1.25 : 0.8)));
    localStorage.setItem('skyforge-fc-speed', String(FCAM.speed));
    fcNote();
  }, {capture: true, passive: false});
  // (a click: what's under the cross in the middle)
  addEventListener('pointerdown', e => {
    if (!FCAM.on || (document.pointerLockElement !== el() && !(W.box && W.box.contains(e.target)))) return;
    e.preventDefault(); e.stopPropagation();
    if (e.button !== 0) return;
    const rect = el().getBoundingClientRect();
    const hit = hitThing({clientX: rect.left + rect.width / 2, clientY: rect.top + rect.height / 2});
    const key = hit && hit.group ? hit.group.userData.thing.key : null;
    select(key ? (e.shiftKey ? W.sel.map(g => g.userData.thing.key).concat(key) : [key]) : []);
  }, true);
  addEventListener('keydown', e => {
    if (typing(e) || e.ctrlKey || e.altKey || e.metaKey || document.querySelector('.dlg-back')) return;
    const k = (e.key || '').toLowerCase();
    if (k === 'c' && !e.shiftKey && W.box && W.box.offsetParent){ e.preventDefault(); freeCam(); return; }
    if (!FCAM.on) return;
    if (k === 'v' && !e.repeat){ e.preventDefault(); e.stopPropagation(); fcThrough(); }
    if (e.key === 'Escape') freeCam(false);
  }, true);
  addEventListener('blur', () => freeCam(false));
  // (View menu, right-click › View, the keys sheet)
  const view = MENUS.find(m => m[0] === 'View')[1];
  const at = view.findIndex(x => x && x.label === 'Full view');
  view.splice(at >= 0 ? at + 1 : view.length, 0,
    {label: 'Free camera', key: 'C', checked: () => FCAM.on, run: () => freeCam()},
    {label: 'Free camera through walls', key: 'V while flying', checked: () => FCAM.through, run: () => fcThrough()});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Free camera', icon: 'eye', group: 'View', key: 'C', run: () => freeCam(true)});
    return E;
  };
  const keys = KEY_SHEET.find(g => g[0] === 'Getting around') || KEY_SHEET[0];
  if (keys) keys[1].splice(2, 0, ['C', 'Free camera: the mouse looks, the wheel sets speed, V through walls, C / Esc to leave']);
}
