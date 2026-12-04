// Update lighting and effects (World menu; CK parity, 4 Dec 2026: the CK's World › Update Lighting and Effects): with
// it on, the Render Window moves as the game does: effect textures scroll at their meshes' own speeds (smoke, foam,
// falls: nif.py _uv_scroll reads the effect shader's U / V offset controllers) and lights flicker or pulse as their
// records say (flags flicker / pulse, slow, the period, intensity amplitude and movement amplitude). Off (the
// default), nothing moves. Remembered in localStorage.
const AFX = {on: localStorage.getItem('skyforge-animfx') === '1', t0: performance.now()};

// (an effect mesh's own copy of its material and texture, so scrolling it moves only it, not every user of the texture)
function afxOwn(m){
  if (m.userData.afxOwn || !m.material || !m.material.map) return m.userData.afxOwn;
  const mat = m.material.clone();
  mat.map = m.material.map.clone();
  mat.map.needsUpdate = true;
  m.material = mat;
  m.userData.afxOwn = true;
  return true;
}

// (smooth wandering 0..1 for a flicker: three waves that never line up, so it doesn't look like a pulse)
function afxNoise(x){ return 0.5 + 0.25 * Math.sin(x * 6.1) + 0.15 * Math.sin(x * 11.7 + 1.3) + 0.1 * Math.sin(x * 23.3 + 2.1); }

function afxStep(){
  const t = (performance.now() - AFX.t0) / 1000;
  const scroll = m => {
    const uvs = m.geometry && m.geometry.userData.uvs;
    if (!uvs || !afxOwn(m)) return;
    const map = m.material.map;
    map.offset.set(((uvs[0] * t) % 1 + 1) % 1, ((-uvs[1] * t) % 1 + 1) % 1);   // (three's v runs the other way)
  };
  // (the scrolling meshes, looked for again once a second: inside and outside things live in different groups)
  if (!AFX.list || performance.now() - AFX.listAt > 1000){
    AFX.list = []; AFX.listAt = performance.now();
    W.scene.traverse(o => { if (o.isMesh && o.geometry && o.geometry.userData.uvs) AFX.list.push(o); });
  }
  for (const m of AFX.list) scroll(m);
  for (const l of W.pool || []){
    const L = l.userData.L, f = L && L.flicker;
    if (!f || !l.userData.base) continue;
    const period = Math.max(0.05, f.period || 1) * (f.slow ? 2 : 1);
    const amp = Math.max(0, Math.min(1, f.amp || 0));
    const k = f.kind === 'pulse' ? 0.5 + 0.5 * Math.sin(2 * Math.PI * t / period) : afxNoise(t / period);
    l.intensity = l.userData.base * (1 - amp + amp * 2 * k);
    if (f.move && l.userData.at){
      const mv = Math.min(50, f.move);
      l.position.set(l.userData.at.x + mv * (afxNoise(t / period + 7) - 0.5), l.userData.at.y + mv * (afxNoise(t / period + 13) - 0.5), l.userData.at.z);
    }
  }
}
// (off: every scrolled texture back where it was; lights come back to steady at the next assignLights)
function afxReset(){
  W.scene.traverse(o => { if (o.isMesh && o.userData.afxOwn && o.material.map) o.material.map.offset.set(0, 0); });
  AFX.list = null;
  if (typeof assignLights === 'function') assignLights();
}
function afxToggle(on){
  AFX.on = on === undefined ? !AFX.on : !!on;
  localStorage.setItem('skyforge-animfx', AFX.on ? '1' : '0');
  if (!AFX.on) afxReset();
  toast(AFX.on ? 'Lights flicker and effects move, as in the game' : 'Lights and effects still', 'ok', 2000);
}

(() => {
  const loop = () => { if (AFX.on && W.ren && !W.paused) afxStep(); requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
  const world = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (world) world.push({label: 'Update lighting and effects', checked: () => AFX.on, run: () => afxToggle()});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Update lighting and effects', icon: 'bulb', group: 'View', checked: AFX.on, run: () => afxToggle()});
    return E;
  };
})();
