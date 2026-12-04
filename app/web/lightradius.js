// ---------- a light's radius in the Render Window (the Creation Kit's S+drag; 4 Dec 2026) ----------
// One light selected: its reach is drawn as a gold ring round it with a handle; drag the handle to make the light
// reach further or less (the reference's own Radius, XRDS, as the CK's S+drag sets it: the base light is left as it
// is). One Undo a drag. Shift = to the unit, else steps of 8. S flies backwards here, so the ring is the gesture;
// right-click › Light radius… types a number, … › Back to the base's radius takes the reference's own away.
// (viewserve gives each light 'radius' (its own when it has one), 'base' and 'own'.)
const LR = {ring: null, knob: null, key: null, drag: null};
const LR_MAT = new T.LineBasicMaterial({color: 0xffc040, transparent: true, opacity: 0.95, depthTest: false});
const LR_KNOB = new T.MeshBasicMaterial({color: 0xffc040, depthTest: false});

function lrLight(){
  if (W.sel.length !== 1) return null;
  const g = W.sel[0], t = g.userData.thing;
  return t && t.light && t.state !== 'removed' && !String(t.key).startsWith('+R') ? {g, t, L: t.light} : null;
}
function lrClear(){
  if (LR.ring){ W.scene.remove(LR.ring); LR.ring = null; }
  if (LR.knob){ W.scene.remove(LR.knob); LR.knob = null; }
  LR.key = null;
}
// the ring (level, at the light) and the handle on it, kept where the light is and as big as its radius
function lrSync(){
  if (LR.drag) return;
  const s = lrLight();
  if (!s || !s.L.radius){ lrClear(); return; }
  if (!LR.ring){
    const pts = [], N = 96;
    for (let i = 0; i < N; i++){ const a = i / N * Math.PI * 2, b = (i + 1) / N * Math.PI * 2; pts.push(Math.cos(a), Math.sin(a), 0, Math.cos(b), Math.sin(b), 0); }
    const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pts, 3));
    LR.ring = new T.LineSegments(geo, LR_MAT); LR.ring.renderOrder = 998;
    LR.knob = new T.Mesh(new T.SphereGeometry(1, 16, 12), LR_KNOB); LR.knob.renderOrder = 999;
    W.scene.add(LR.ring); W.scene.add(LR.knob);
  }
  LR.key = s.t.key;
  lrPlace(s.g, s.L.radius);
}
function lrPlace(g, radius){
  const c = g.getWorldPosition(new T.Vector3());
  LR.ring.position.copy(c); LR.ring.scale.setScalar(radius);
  // (the handle on the ring's side nearest the camera's right, so it's in view; as big on screen wherever it is)
  const right = new T.Vector3(1, 0, 0).applyQuaternion(W.cam.quaternion); right.z = 0;
  if (right.lengthSq() < 1e-6) right.set(1, 0, 0);
  right.normalize();
  LR.knob.position.copy(c).addScaledVector(right, radius);
  LR.knob.scale.setScalar(Math.max(2, LR.knob.position.distanceTo(W.cam.position) * 0.012));
  LR.ring.updateMatrixWorld(); LR.knob.updateMatrixWorld();
}
async function lrSet(key, radius, label){
  await send('/api/refprops', {keys: [key], set: {radius}, label: label || 'Light radius'});
  await refresh([key]);
}

(() => {
  setInterval(lrSync, 150);
  addEventListener('pointerdown', e => {
    if (e.button !== 0 || !LR.knob || !W.ren || e.target !== W.ren.domElement || W.placing) return;
    if (!ray(e).intersectObject(LR.knob).length) return;
    const s = lrLight(); if (!s) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    LR.drag = {s, from: s.L.radius, r: s.L.radius, z: s.g.getWorldPosition(new T.Vector3()).z};
    toast('Radius ' + Math.round(s.L.radius) + (s.L.own ? '' : ' (the base\'s)'), 'info', 1200);
  }, true);
  addEventListener('pointermove', e => {
    const d = LR.drag; if (!d) return;
    e.stopPropagation();
    const at = new T.Vector3();
    if (!ray(e).ray.intersectPlane(new T.Plane(new T.Vector3(0, 0, 1), -d.z), at)) return;
    const c = d.s.g.getWorldPosition(new T.Vector3());
    let r = Math.hypot(at.x - c.x, at.y - c.y);
    r = e.shiftKey ? Math.round(r) : Math.round(r / 8) * 8;
    d.r = Math.max(1, Math.min(65535, r));
    d.s.L.radius = d.r;                       // (lights and rings follow at once; the server's answer comes on letting go)
    lrPlace(d.s.g, d.r);
    if (typeof assignLights === 'function') assignLights();
    const st = document.getElementById('st-sel'); if (st) st.textContent = 'Radius ' + d.r + ' (was ' + Math.round(d.from) + ')';
  }, true);
  addEventListener('pointerup', e => {
    const d = LR.drag; if (!d) return;
    LR.drag = null; e.stopPropagation();
    if (d.r === Math.round(d.from)) { d.s.L.radius = d.from; return; }
    lrSet(d.s.t.key, d.r).then(() => toast('Radius ' + d.r)).catch(fail);
  }, true);
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && LR.drag){ const d = LR.drag; LR.drag = null; d.s.L.radius = d.from; lrPlace(d.s.g, d.from); e.stopPropagation(); }
  }, true);

  const ask1 = async () => {
    const s = lrLight(); if (!s) return toast('Select one light first');
    const v = await askText('Light radius', 'How far it reaches (game units)', String(Math.round(s.L.radius)),
      s.L.own ? 'This light\'s own; its base\'s is ' + Math.round(s.L.base) : 'Now the base\'s; a number here gives this light its own');
    if (v === null || v === undefined || v === '') return;
    const r = parseFloat(v);
    if (!isFinite(r) || r <= 0) return toast('A number above 0', 'warn');
    await lrSet(s.t.key, Math.round(r * 100) / 100);
  };
  const back = async () => { const s = lrLight(); if (s) await lrSet(s.t.key, null, 'Light radius: the base\'s'); };
  const edit = (MENUS.find(m => m[0] === 'Edit') || [])[1];
  if (edit) edit.push({label: 'Light radius…', run: ask1});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point), s = lrLight();
    if (s){
      E.push({label: 'Light radius…', icon: 'bulb', group: 'Transform', tip: 'Radius ' + Math.round(s.L.radius) + (s.L.own ? ' (its own)' : ' (the base\'s)') + ': type a new one, or drag the gold handle on its ring', run: ask1});
      if (s.L.own) E.push({label: 'Back to the base\'s radius', icon: 'revert', group: 'Transform', tip: 'The base light reaches ' + Math.round(s.L.base), run: back});
    }
    return E;
  };
})();
