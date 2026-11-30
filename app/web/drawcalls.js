// ---------- Draw calls (a tester, 29 Nov 2026: "display the draw calls … to keep a location optimized … without
// launching the game") ----------
// About how many draw calls the game makes for what the Render Window shows: one a shape of everything in view, as the
// game draws a mesh shape by shape, effects included; markers and deleted references left out (the game doesn't draw
// them); things hidden in Skyforge still counted (the game draws them); outside, the ground four a cell (one a
// quarter, the ones the cell hides left out) and its water one. Not counted: shadows (they add: each shadow-casting
// light draws what it lights again), the game's room bounds and occlusion (they take away), distant land (LOD).
// The status bar shows the view's count; its tooltip the whole cell (outside: the cells loaded round the camera).
// View › Draw calls switches it off and on. Measured on the game's own places at their opening view (29 Nov 2026):
// Bannered Mare 597 (cell 1,447), Bee and Barb 658 (1,286), Dragonsreach 1,156 (2,658), Blue Palace 1,365 (4,146),
// Bleak Falls Barrow 3,023 (6,144), Dustman's Cairn 3,960 (5,319); outside Whiterun's walls 481 (4,579 loaded).
const DC = {on: localStorage.getItem('skyforge-drawcalls') !== '0', view: 0, all: 0};

function drawCalls(){
  const T = THREE;
  W.cam.updateMatrixWorld();
  const fr = new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(W.cam.projectionMatrix, W.cam.matrixWorldInverse));
  const sphere = new T.Sphere();
  let view = 0, all = 0;
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (!t || t.marker || t.state === 'removed') continue;
    g.updateMatrixWorld();
    for (const m of g.children){
      if (!m.isMesh || m.userData.standin || !m.geometry) continue;
      all++;
      if (!m.geometry.boundingSphere) m.geometry.computeBoundingSphere();
      sphere.copy(m.geometry.boundingSphere).applyMatrix4(m.matrixWorld);
      if (fr.intersectsSphere(sphere)) view++;
    }
  }
  // (outside: the ground, a draw a quarter of a cell the game shows, and the cell's water)
  // (the game draws full ground for the 5 x 5 cells round you, uGridsToLoad, and distant land beyond: Skyforge loads
  // 9 x 9, so only the nearest 5 x 5 count)
  const cx = Math.floor(W.cam.position.x / 4096), cy = Math.floor(W.cam.position.y / 4096);
  for (const land of W.lands || []){
    if (!land.parent) continue;
    const c = land.userData.cell || {};
    if (Math.abs((c.x || 0) - cx) > 2 || Math.abs((c.y || 0) - cy) > 2) continue;
    // (land.hide is a bit a quarter, as the cell's XCLC keeps it: 1 = quarter 0 hidden … 8 = quarter 3)
    const hide = (c.data && c.data.land && +c.data.land.hide) || 0;
    const quarters = 4 - [0, 1, 2, 3].filter(q => (hide >> q) & 1).length;
    const box = land.userData.dcBox || (land.userData.dcBox = new T.Box3().setFromObject(land));
    const water = c.water && c.water.parent ? 1 : 0;
    all += quarters + water;
    if (fr.intersectsBox(box)) view += quarters + water;
  }
  return {view, all};
}

function drawCallsShow(){
  const el = $('st-calls');
  if (!el) return;
  if (!DC.on || !S.openCell || W.paused || !W.cam){ el.textContent = ''; el.title = ''; return; }
  const n = drawCalls();
  DC.view = n.view; DC.all = n.all;
  const outside = typeof OUT !== 'undefined' && OUT.world;
  el.textContent = `${n.view.toLocaleString()} draw calls`;
  el.title = `About ${n.view.toLocaleString()} draw calls for this view: every shape the game draws of what's in view ` +
    `(markers and deleted references left out${outside ? '; the ground four a cell' : ''}). ` +
    `${outside ? 'The cells loaded round the camera' : 'The whole cell'}: ${n.all.toLocaleString()}. ` +
    `Not counted: shadows (they add), room bounds and occlusion (they take away), distant land. ` +
    `The game's own, from their doors (whole cell): Bannered Mare ~600 (1,450), Dragonsreach ~1,150 (2,650), ` +
    `Blue Palace ~1,350 (4,150), Bleak Falls Barrow ~3,000 (6,150), Dustman's Cairn ~4,000 (5,300). View › Draw calls switches it off.`;
}

function drawCallsToggle(){
  DC.on = !DC.on;
  localStorage.setItem('skyforge-drawcalls', DC.on ? '1' : '0');
  drawCallsShow();
  toast(DC.on ? 'Draw calls shown in the status bar' : 'Draw calls hidden');
}

{
  const st = $('status'), cam = $('st-cam');
  if (st && !$('st-calls')){
    const el = document.createElement('span');
    el.id = 'st-calls';
    st.insertBefore(el, cam || null);
  }
  const view = MENUS.find(m => m[0] === 'View');
  if (view){
    const at = view[1].findIndex(x => x && x.label === 'Show hidden things');
    view[1].splice(at >= 0 ? at + 1 : view[1].length, 0, {label: 'Draw calls', checked: () => DC.on, run: drawCallsToggle});
  }
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Draw calls', icon: 'grid', group: 'View', checked: DC.on, run: drawCallsToggle});
    return E;
  };
  setInterval(drawCallsShow, 500);
}
