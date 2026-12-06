// ---------- View › Show › Shadows (the Creation Kit's 5; CK parity, 4 Dec 2026). Off by default: shadows cost speed ----------
// Outdoors the sun casts them, its shadow map (2048 across) following the camera over about 6,000 units. Not yet
// indoors (the game's lights). Things and ground cast and take them as they load; effects and markers don't cast.
const SHD = {on: localStorage.getItem('skyforge-shadows') === '1', timer: 0, seen: new WeakSet()};
function shadowsFlag(){
  const flag = o => {
    if (!o.isMesh || SHD.seen.has(o)) return;
    SHD.seen.add(o);
    let p = o; while (p && !(p.userData && p.userData.thing)) p = p.parent;
    const t = p && p.userData.thing;
    o.castShadow = !(t && (t.marker || t.fx)) && !(o.material && o.material.transparent);
    o.receiveShadow = true;
  };
  if (W.group) W.group.traverse(flag);
  if (W.lands) for (const l of W.lands) l.traverse(o => { if (o.isMesh){ o.receiveShadow = true; o.castShadow = true; } });
}
function shadowsFollow(){
  if (!SHD.on || !W.sun) return;
  const cam = W.cam.position, ahead = cam.clone().addScaledVector(dir(), W.outdoors ? 1500 : 400);
  if (W.outdoors){
    // (Sky and time and others set the sun as a short direction from the origin: that is read as its direction)
    if (W.sun.position.length() < 10 || !SHD.dir) SHD.dir = W.sun.position.clone().sub(W.sun.position.length() < 10 ? new T.Vector3() : W.sun.target.position).normalize();
    const d = SHD.dir;
    // the shadow's square steps a whole map texel at a time (6000 / 2048 across): following the camera smoothly made
    // every shadow edge shimmer as you moved (a tester's "flickering")
    const up = Math.abs(d.z) > 0.99 ? new T.Vector3(0, 1, 0) : new T.Vector3(0, 0, 1);
    const a = new T.Vector3().crossVectors(up, d).normalize(), b = new T.Vector3().crossVectors(d, a);
    const tx = 6000 / 2048, pa = Math.round(ahead.dot(a) / tx) * tx, pb = Math.round(ahead.dot(b) / tx) * tx, pd = ahead.dot(d);
    ahead.copy(a).multiplyScalar(pa).addScaledVector(b, pb).addScaledVector(d, pd);
    W.sun.target.position.copy(ahead);
    W.sun.position.copy(ahead).addScaledVector(d, 8000);
    W.sun.updateMatrixWorld(true); W.sun.target.updateMatrixWorld(true);   // (the scene doesn't do it for the sun by itself)
  }
  // (game lights don't cast: tried on 4 Dec 2026, the two nearest casting darkened the whole room (a light sits inside
  // its own lamp or candle mesh, which then shadows everything); indoor light shadows are still to do)
  W.sun.castShadow = !!W.outdoors;
}
function shadowsSet(on){
  SHD.on = on; localStorage.setItem('skyforge-shadows', on ? '1' : '0');
  if (!W.ren || !W.ren.shadowMap || W.noGL) return;
  W.ren.shadowMap.enabled = on;
  W.ren.shadowMap.type = T.PCFSoftShadowMap;
  if (W.sun){
    W.sun.castShadow = on && !!W.outdoors;
    W.sun.shadow.mapSize.set(2048, 2048);
    const c = W.sun.shadow.camera; c.left = c.bottom = -3000; c.right = c.top = 3000; c.near = 100; c.far = 20000; c.updateProjectionMatrix();
    W.sun.shadow.bias = -0.0005; W.sun.shadow.normalBias = 3;   // (normalBias: ground and walls shading themselves in stripes)
    if (!W.sun.target.parent) W.scene.add(W.sun.target);
  }
  if (!on){
    for (const l of W.pool || []) l.castShadow = false;
    // (the sun back as the rest of Skyforge keeps it: a short direction from the origin, aimed at the origin)
    if (W.sun){
      const d = SHD.dir || (W.sun.position.length() < 10 ? W.sun.position.clone().normalize() : new T.Vector3(0.4, -0.6, 1).normalize());
      W.sun.target.position.set(0, 0, 0); W.sun.position.copy(d);
      W.sun.updateMatrixWorld(true); W.sun.target.updateMatrixWorld(true);
    }
  }
  // (materials are built again for the change)
  W.scene.traverse(o => { if (o.material) for (const m of [].concat(o.material)) m.needsUpdate = true; });
  clearInterval(SHD.timer);
  if (on){ shadowsFlag(); shadowsFollow(); SHD.timer = setInterval(shadowsFlag, 300); }
  // the sun is laid right before every frame: assignLights (every 300 ms) and the sky put it back to a short direction
  // from the origin while its target stayed by the camera, so for a few frames in each 300 ms the shadows fell from the
  // wrong side (the owner and a tester: flickering)
  if (!W.ren._shdWrapped){
    const _render = W.ren.render.bind(W.ren);
    W.ren.render = function(scene, cam){ if (SHD.on && scene === W.scene) shadowsFollow(); return _render(scene, cam); };
    W.ren._shdWrapped = true;
  }
}
(() => {
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'Shadows', key: '5', checked: () => SHD.on, run: () => { shadowsSet(!SHD.on); toast(SHD.on ? 'Shadows: on, outdoors (the sun; they cost speed)' : 'Shadows: off', 'info', 2200); }});
  const _entries = viewEntries;
  viewEntries = (key, point) => { const E = _entries(key, point); E.push({label: 'Shadows', icon: 'sun', group: 'View', key: '5', run: () => shadowsSet(!SHD.on)}); return E; };
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Showing');
  if (sheet) sheet[1].push(['5', 'Shadows']);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || W.placing || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
    if (e.code === 'Digit5'){ e.preventDefault(); e.stopPropagation(); shadowsSet(!SHD.on); toast(SHD.on ? 'Shadows: on (they cost speed)' : 'Shadows: off', 'info', 1800); }
  }, true);
  if (SHD.on) addEventListener('load', () => setTimeout(() => shadowsSet(true), 500));
})();
