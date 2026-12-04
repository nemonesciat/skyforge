// ---------- a light's radius, intensity and FOV in the Render Window (the Creation Kit's S, Ctrl+Alt+S, Alt+S drags; 4 Dec 2026) ----------
// Ctrl+drag the handle = intensity (fade, up brighter), Alt+drag = FOV; both kept as the reference's XLIG offsets over
// its base (85% of the game's placed lights carry XLIG: measured over 600 interiors, fade offset median 0.93).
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
function lrNum(what, v){ return what === 'fade' ? String(Math.round((v || 0) * 100) / 100) : String(Math.round(v || 0)); }
function lrWords(what, v, L){
  return what === 'radius' ? 'Radius ' + lrNum(what, v) + (L.own ? '' : ' (the base\'s)') :
    what === 'fade' ? 'Intensity (fade) ' + lrNum(what, v) : 'FOV ' + lrNum(what, v) + '°' + (L.spot ? '' : ' (spotlights only)');
}
// a light's intensity (fade) or FOV, given as the total: kept as the reference's offset over its base (XLIG, as the CK
// does); what = null takes both offsets away (end cap and shadow bias stay)
async function lrSetLight(s, what, total){
  const L = s.L, x = Object.assign({fov: 0, fade: 0, cap: 0, bias: 1}, L.xlig || {});
  if (what === null){ x.fov = 0; x.fade = 0; }
  else x[what] = Math.round((total - (what === 'fade' ? L.fadeBase : L.fovBase)) * 1000) / 1000;
  const label = what === null ? 'Light: the base\'s intensity and FOV' : what === 'fade' ? 'Light intensity' : 'Light FOV';
  if (what === null && !L.xlig) return;
  await send('/api/refprops', {keys: [s.t.key], set: {light: x}, label});
  await refresh([s.t.key]);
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
    // (the CK's three drags: S radius, Ctrl+Alt+S intensity, Alt+S FOV; here the handle, with Ctrl or Alt)
    const what = (e.ctrlKey || e.metaKey) ? 'fade' : e.altKey ? 'fov' : 'radius';
    LR.drag = {s, what, y: e.clientY, from: s.L[what] || 0, v: s.L[what] || 0, z: s.g.getWorldPosition(new T.Vector3()).z};
    toast(lrWords(what, s.L[what], s.L), 'info', 1400);
  }, true);
  addEventListener('pointermove', e => {
    const d = LR.drag; if (!d) return;
    e.stopPropagation();
    if (d.what === 'radius'){
      const at = new T.Vector3();
      if (!ray(e).ray.intersectPlane(new T.Plane(new T.Vector3(0, 0, 1), -d.z), at)) return;
      const c = d.s.g.getWorldPosition(new T.Vector3());
      let r = Math.hypot(at.x - c.x, at.y - c.y);
      r = e.shiftKey ? Math.round(r) : Math.round(r / 8) * 8;
      d.v = Math.max(1, Math.min(65535, r));
      lrPlace(d.s.g, d.v);
    } else if (d.what === 'fade'){
      // (up brighter: 100 pixels = 1 fade; Shift finer)
      d.v = Math.max(0, Math.round((d.from + (d.y - e.clientY) / (e.shiftKey ? 1000 : 100)) * 100) / 100);
    } else {
      d.v = Math.max(1, Math.min(180, Math.round(d.from + (d.y - e.clientY) / (e.shiftKey ? 4 : 1))));
    }
    d.s.L[d.what] = d.v;                      // (lights and rings follow at once; the server's answer comes on letting go)
    if (typeof assignLights === 'function') assignLights();
    const st = document.getElementById('st-sel'); if (st) st.textContent = lrWords(d.what, d.v, d.s.L) + ' (was ' + lrNum(d.what, d.from) + ')';
  }, true);
  addEventListener('pointerup', e => {
    const d = LR.drag; if (!d) return;
    LR.drag = null; e.stopPropagation();
    if (lrNum(d.what, d.v) === lrNum(d.what, d.from)){ d.s.L[d.what] = d.from; return; }
    (d.what === 'radius' ? lrSet(d.s.t.key, d.v) : lrSetLight(d.s, d.what, d.v)).then(() => toast(lrWords(d.what, d.v, d.s.L))).catch(fail);
  }, true);
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && LR.drag){
      const d = LR.drag; LR.drag = null; d.s.L[d.what] = d.from;
      if (d.what === 'radius') lrPlace(d.s.g, d.from);
      if (typeof assignLights === 'function') assignLights();
      e.stopPropagation();
    }
  }, true);

  const askLight = async what => {
    const s = lrLight(); if (!s) return toast('Select one light first');
    const base = what === 'fade' ? s.L.fadeBase : s.L.fovBase, off = s.L.xlig ? s.L.xlig[what] : 0;
    const v = await askText(what === 'fade' ? 'Light intensity' : 'Light FOV', what === 'fade' ? 'Fade (how bright; the base\'s is ' + lrNum('fade', base) + ')' :
      'Field of view in degrees (a spotlight\'s cone; the base\'s is ' + lrNum('fov', base) + ')', lrNum(what, s.L[what]),
      off ? 'This light\'s own: ' + (off > 0 ? '+' : '') + lrNum(what, off) + ' over its base' : 'Now the base\'s; a number here gives this light its own');
    if (v === null || v === undefined || v === '') return;
    const n = parseFloat(v);
    if (!isFinite(n) || n < 0) return toast('A number, 0 or more', 'warn');
    await lrSetLight(s, what, n);
  };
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
  if (edit) edit.push({label: 'Light radius…', run: ask1}, {label: 'Light intensity…', run: () => askLight('fade')}, {label: 'Light FOV…', run: () => askLight('fov')});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point), s = lrLight();
    if (s){
      E.push({label: 'Light radius…', icon: 'bulb', group: 'Transform', tip: 'Radius ' + Math.round(s.L.radius) + (s.L.own ? ' (its own)' : ' (the base\'s)') + ': type a new one, or drag the gold handle on its ring', run: ask1});
      E.push({label: 'Light intensity…', icon: 'bulb', group: 'Transform', tip: 'Fade ' + lrNum('fade', s.L.fade) + ': type it, or Ctrl+drag the gold handle (up brighter)', run: () => askLight('fade')});
      E.push({label: 'Light FOV…', icon: 'bulb', group: 'Transform', tip: 'FOV ' + lrNum('fov', s.L.fov) + '°' + (s.L.spot ? '' : ' (matters for spotlights)') + ': type it, or Alt+drag the gold handle', run: () => askLight('fov')});
      if (s.L.xlig && (s.L.xlig.fade || s.L.xlig.fov)) E.push({label: 'Back to the base\'s intensity and FOV', icon: 'revert', group: 'Transform', tip: 'Fade ' + lrNum('fade', s.L.fadeBase) + ', FOV ' + lrNum('fov', s.L.fovBase), run: () => lrSetLight(s, null)});
      if (s.L.own) E.push({label: 'Back to the base\'s radius', icon: 'revert', group: 'Transform', tip: 'The base light reaches ' + Math.round(s.L.base), run: back});
    }
    return E;
  };
})();
