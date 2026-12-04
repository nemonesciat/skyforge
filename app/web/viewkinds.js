// ---------- the Creation Kit's Show/Hide window, Orthographic (0) and drop-the-camera (Alt+Z) (CK parity, 4 Dec 2026) ----------
// Show by kind (Alt+V, View › Show › By kind…): which kinds of placed things are drawn, the same kinds as Picking (/)
// (W.show.kinds, which world.js thingVisible already honoured but nothing set); kept in localStorage. Markers keep
// their own switch (M). Orthographic (0): the view seen nearly flat, as the CK's orthographic camera, by narrowing the
// field of view to 3° and stepping back to keep the framing (every click and pick works as before); 0 again goes back.
// Drop the camera (Alt+Z): down to just above whatever is under it.
function vkLoad(){
  let off = [];
  try { off = JSON.parse(localStorage.getItem('skyforge-showkinds') || '[]'); } catch (e){ off = []; }
  W.show.kinds = {};
  for (const k of off){ W.show.kinds[k] = false; if (k === 'people') W.show.kinds.creatures = false; }
}
function vkSave(){
  localStorage.setItem('skyforge-showkinds', JSON.stringify(Object.keys(W.show.kinds || {}).filter(k => W.show.kinds[k] === false && k !== 'creatures')));
}
async function showKindsDialog(){
  const kinds = PICK_KINDS.filter(([k]) => k !== 'markers');
  const box = document.createElement('div');
  box.innerHTML = '<p class="note">Which kinds of placed things the Render Window draws (markers: M). Only Skyforge\'s view changes.</p>' +
    kinds.map(([k, label]) => `<label class="pkd-row"><input type="checkbox" data-k="${k}"${(W.show.kinds || {})[k] === false ? '' : ' checked'}> ${esc(label)}</label>`).join('') +
    '<p><button class="pkd-all">All</button> <button class="pkd-none">None</button></p>';
  const apply = () => {
    W.show.kinds = {};
    for (const c of box.querySelectorAll('input[data-k]')) if (!c.checked){ W.show.kinds[c.dataset.k] = false; if (c.dataset.k === 'people') W.show.kinds.creatures = false; }
    vkSave(); restyle();
    select(W.sel.filter(g => thingVisible(g.userData.thing)).map(g => g.userData.thing.key));
  };
  box.addEventListener('change', apply);
  box.querySelector('.pkd-all').onclick = () => { box.querySelectorAll('input[data-k]').forEach(c => { c.checked = true; }); apply(); };
  box.querySelector('.pkd-none').onclick = () => { box.querySelectorAll('input[data-k]').forEach(c => { c.checked = false; }); apply(); };
  await dialog({title: 'Show by kind', width: 340, body: box, buttons: [['Close', true, true]]});
}

const ORTHO = {on: false, fov: 0, near: 0, far: 0, back: 0};
function orthoToggle(){
  const cam = W.cam;
  if (!ORTHO.on){
    // (what the view looks at: the selection's middle, else what's straight ahead, else 1000 out)
    let d = 1000;
    if (W.sel.length){ const b = new T.Box3(); for (const g of W.sel) b.expandByObject(g); d = Math.max(50, b.getCenter(new T.Vector3()).distanceTo(cam.position)); }
    else { const h = new T.Raycaster(cam.position.clone(), dir()).intersectObjects(visibleGroups(), true)[0]; if (h) d = Math.max(50, h.distance); }
    const narrow = 3, k = Math.tan(T.MathUtils.degToRad(cam.fov / 2)) / Math.tan(T.MathUtils.degToRad(narrow / 2));
    ORTHO.fov = cam.fov; ORTHO.near = cam.near; ORTHO.far = cam.far; ORTHO.back = d * (k - 1);
    cam.position.addScaledVector(dir(), -ORTHO.back);
    cam.fov = narrow; cam.near = Math.max(cam.near, ORTHO.back * 0.5); cam.far = ORTHO.far + ORTHO.back * 2;
    // (the camera's lamp reaches 3,000: from this far it would leave the view dark; no falloff while seen flat)
    if (W.lamp){ ORTHO.lamp = W.lamp.distance; W.lamp.distance = 0; }
    ORTHO.on = true;
    toast('Orthographic: seen nearly flat (0 again goes back)', 'info', 2500);
  } else {
    cam.position.addScaledVector(dir(), ORTHO.back);
    cam.fov = ORTHO.fov; cam.near = ORTHO.near; cam.far = ORTHO.far;
    if (W.lamp && ORTHO.lamp !== undefined) W.lamp.distance = ORTHO.lamp;
    ORTHO.on = false;
    toast('Perspective', 'info', 1500);
  }
  cam.updateProjectionMatrix();
}
function dropCamera(){
  const from = W.cam.position.clone(); from.z += 20;
  const groups = visibleGroups().concat(W.lands ? [...W.lands] : []);
  const h = new T.Raycaster(from, new T.Vector3(0, 0, -1), 0, 100000).intersectObjects(groups, true)[0];
  if (!h) return toast('Nothing below the camera');
  W.cam.position.z = h.point.z + 120;
}

(() => {
  vkLoad();
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'Show by kind…', key: 'Alt+V', run: showKindsDialog},
    {label: 'Orthographic', key: '0', checked: () => ORTHO.on, run: orthoToggle},
    {label: 'Drop the camera', key: 'Alt+Z', run: dropCamera});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Show by kind…', icon: 'eye', group: 'View', key: 'Alt+V', run: showKindsDialog});
    E.push({label: 'Orthographic', icon: 'grid', group: 'View', key: '0', run: orthoToggle});
    E.push({label: 'Drop the camera', icon: 'down', group: 'View', key: 'Alt+Z', run: dropCamera});
    return E;
  };
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Showing');
  if (sheet) sheet[1].push(['Alt+V', 'Show by kind'], ['0', 'Orthographic (seen flat)'], ['Alt+Z', 'Drop the camera to the ground']);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || W.placing) return;
    const k = (e.key || '').toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
    const run = fn => { e.preventDefault(); e.stopPropagation(); fn(); };
    if (e.altKey && !ctrl && !e.shiftKey && k === 'v') run(showKindsDialog);
    else if (e.altKey && !ctrl && !e.shiftKey && k === 'z') run(dropCamera);
    else if (!e.altKey && !ctrl && !e.shiftKey && e.code === 'Digit0') run(orthoToggle);
  }, true);
})();
