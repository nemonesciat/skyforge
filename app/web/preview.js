// ---------- Preview (the CK's Preview window): the picked record's model turning slowly in a small box ----------
// Under the Object Window's list, and beside a record field's search box (the row under the mouse or arrow keys).
// Drawn with world.js's own loader (model / actorModel: a mesh is fetched once and shared with the Render Window) by
// one small renderer of its own; the still from the first turn is kept, so going back to a record shows it at once.
// Nothing is asked for until a row has been picked for a moment, so the list never waits on it.
const PVW = {ren: null, scene: null, cam: null, info: {}, shots: {}, want: null, live: null, seq: 0, t0: 0,
            on: localStorage.getItem('skyforge-preview') !== 'off'};
const PVW_PX = 160;

function pvInit(){
  if (PVW.ren) return true;
  try {
    PVW.ren = new T.WebGLRenderer({antialias: true, alpha: true, preserveDrawingBuffer: true});
  } catch (e){ return false; }
  PVW.ren.setPixelRatio(1); PVW.ren.setSize(PVW_PX, PVW_PX); PVW.ren.setClearColor(0x000000, 0);
  PVW.scene = new T.Scene();
  PVW.scene.add(new T.AmbientLight(0xffffff, 0.62));
  const sun = new T.DirectionalLight(0xffffff, 0.75); sun.position.set(1, -1.5, 2); PVW.scene.add(sun);
  PVW.cam = new T.PerspectiveCamera(32, 1, 1, 100000); PVW.cam.up.set(0, 0, 1);
  return true;
}

async function pvInfo(key){
  if (!PVW.info[key]) PVW.info[key] = get('/api/views/preview?key=' + encodeURIComponent(key)).catch(() => ({}));
  return PVW.info[key];
}

// show a record in a canvas: the kept still at once, then the turntable once its meshes are in
function previewShow(cv, key, label){
  PVW.want = {cv, key, label};
  const g = cv.getContext('2d');
  g.clearRect(0, 0, cv.width, cv.height);
  if (PVW.shots[key]){ const im = new Image(); im.onload = () => { if (PVW.want && PVW.want.key === key) g.drawImage(im, 0, 0, cv.width, cv.height); }; im.src = PVW.shots[key]; }
  pvNote(cv, key && !PVW.shots[key] ? '…' : '');
  clearTimeout(PVW.timer);
  PVW.timer = setTimeout(() => pvLoad(cv, key), PVW.shots[key] ? 30 : 140);
}
function pvNote(cv, text){
  const n = cv.parentElement && cv.parentElement.querySelector('.pv-note');
  if (n) n.textContent = text;
}

// (whatever model was shown goes: a record with nothing to draw (a keyword) had left it in the scene, and the next
// model was drawn over it (the owner, 6 Dec 2026: two bookshelves in one preview))
function pvClear(){
  if (PVW.pivot && PVW.scene) PVW.scene.remove(PVW.pivot);
  PVW.pivot = null; PVW.live = null;
}

async function pvLoad(cv, key){
  const seq = ++PVW.seq;
  const d = await pvInfo(key);
  if (seq !== PVW.seq || !cv.isConnected) return;
  if (!d.model && !d.actor && d.type !== 'LIGH'){ pvClear(); pvNote(cv, d.type ? 'Nothing to draw' : ''); return; }
  if (!pvInit()){ pvNote(cv, 'No 3D here'); return; }
  const {parts} = await thingParts({type: d.type, model: d.model, actor: d.actor, key: d.bkey, bkey: d.bkey});
  if (seq !== PVW.seq || !cv.isConnected) return;
  pvClear();
  const group = new T.Group(), box = new T.Box3();
  for (const [geo, mat] of parts){ group.add(new T.Mesh(geo, mat)); if (geo.boundingBox) box.union(geo.boundingBox); }
  if (box.isEmpty()){ pvNote(cv, 'Nothing to draw'); return; }
  const c = box.getCenter(new T.Vector3()), s = box.getSize(new T.Vector3());
  const pivot = new T.Group(); pivot.add(group); group.position.set(-c.x, -c.y, -c.z);
  PVW.scene.add(pivot); PVW.pivot = pivot;
  const r = Math.max(Math.hypot(s.x, s.y), s.z) * 0.5;     // (what it sweeps through as it turns)
  const dist = r / Math.sin(T.MathUtils.degToRad(PVW.cam.fov / 2)) * 0.92;
  PVW.cam.position.set(0, -dist * Math.cos(0.38), dist * Math.sin(0.38)); PVW.cam.lookAt(0, 0, 0);
  PVW.cam.near = Math.max(0.5, dist / 100); PVW.cam.far = dist * 4; PVW.cam.updateProjectionMatrix();
  PVW.live = {cv, key, group: pivot, t0: performance.now(), shot: false};
  pvNote(cv, '');
  pvFrame();
}

function pvFrame(){
  const L = PVW.live;
  if (!L || !L.cv.isConnected || !L.cv.offsetParent || PVW.want && PVW.want.key !== L.key){ PVW.raf = null; return; }
  const t = (performance.now() - L.t0) / 1000;
  L.group.rotation.z = -0.6 + t * 0.55;            // (three-quarters on first, then turning)
  PVW.ren.render(PVW.scene, PVW.cam);
  const g = L.cv.getContext('2d');
  g.clearRect(0, 0, L.cv.width, L.cv.height);
  g.drawImage(PVW.ren.domElement, 0, 0, L.cv.width, L.cv.height);
  // (the still is taken once the textures have had a moment, at the first angle)
  if (!L.shot && t > 1.2){ L.shot = true; const k = L.key, a = L.group.rotation.z; L.group.rotation.z = -0.6; PVW.ren.render(PVW.scene, PVW.cam);
    PVW.shots[k] = PVW.ren.domElement.toDataURL('image/png'); L.group.rotation.z = a; }
  PVW.raf = requestAnimationFrame(pvFrame);
}
// (the turntable restarts when its box is shown again)
function pvKick(){ if (PVW.live && !PVW.raf) PVW.raf = requestAnimationFrame(pvFrame); }

// ---------- under the Object Window's list ----------
{
  const list = $('obj-list');
  const box = document.createElement('div');
  box.className = 'pv-ow' + (PVW.on ? '' : ' off');
  box.innerHTML = `<div class="pv-pic"><canvas width="${PVW_PX}" height="${PVW_PX}"></canvas><span class="pv-note"></span></div>` +
    `<div class="pv-side"><div class="pv-h">${icon('cube')}<b>Preview</b><button class="ib" data-act="big" title="A bigger preview in a window of its own: drag to turn it, the wheel to come closer (double-click the small one too)">${icon('full')}</button><button class="ib" data-act="fold" title="Hide the preview">${icon('eyeoff')}</button></div><div class="pv-n">Pick a record</div><div class="pv-e"></div></div>` +
    `<button class="pv-show" title="Show the preview">${icon('cube')} Preview</button>`;
  list.insertAdjacentElement('afterend', box);
  const cv = box.querySelector('canvas');
  const fold = on => { PVW.on = on; localStorage.setItem('skyforge-preview', on ? 'on' : 'off'); box.classList.toggle('off', !on); if (on && PVW.owKey) owShow(PVW.owKey); };
  box.querySelector('[data-act=fold]').onclick = () => fold(false);
  box.querySelector('.pv-show').onclick = () => fold(true);
  box.querySelector('[data-act=big]').onclick = () => pvBigOpen();
  cv.addEventListener('dblclick', () => pvBigOpen());
  const owShow = key => {
    PVW.owKey = key;
    const tr = [...list.querySelectorAll('tr.row')].find(x => x.dataset.key === key);
    box.querySelector('.pv-n').textContent = tr ? ((tr.dataset.name !== undefined ? tr.dataset.name : tr.cells[1] && tr.cells[1].textContent) || tr.cells[0].textContent) : key;
    box.querySelector('.pv-e').textContent = tr ? tr.cells[0].textContent : '';
    if (PVW.on) previewShow(cv, key);
    if (PVB.open) pvBigLoad(key);
  };
  list.addEventListener('click', e => { const tr = e.target.closest('tr.row'); if (tr) owShow(tr.dataset.key); });
  new ResizeObserver(pvKick).observe(box);
}

// ---------- beside a record field's search box (records.js pickRecord) ----------
{
  let pop = null;
  const show = (pk, el) => {
    if (!PVW.on || !el || !el.dataset.key) return;
    if (!pop){
      pop = document.createElement('div');
      pop.className = 'pv-pop';
      pop.innerHTML = `<canvas width="${PVW_PX}" height="${PVW_PX}"></canvas><span class="pv-note"></span>`;
    }
    if (pop.parentElement !== document.body) document.body.appendChild(pop);
    const r = pk.getBoundingClientRect();
    const left = r.left - PVW_PX - 14 >= 4 ? r.left - PVW_PX - 14 : r.right + 6;
    pop.style.left = left + 'px'; pop.style.top = Math.max(4, Math.min(innerHeight - PVW_PX - 12, el.getBoundingClientRect().top - 40)) + 'px';
    previewShow(pop.querySelector('canvas'), el.dataset.key);
    pvKick();
  };
  const hide = () => { if (pop) pop.remove(); };
  new MutationObserver(() => {
    const pk = document.querySelector('.pick-pop');
    if (!pk){ hide(); return; }
    if (pk.dataset.pv) return;
    pk.dataset.pv = '1';
    const list = pk.querySelector('.pk-list');
    list.addEventListener('mouseover', e => { const el = e.target.closest('.pk-r'); if (el) show(pk, el); });
    // (the arrow keys' row: the list is drawn again each time)
    new MutationObserver(() => { const on = list.querySelector('.pk-r.on'); if (on && on.dataset.key) show(pk, on); else hide(); }).observe(list, {childList: true});
  }).observe(document.body, {childList: true});
}

// ---------- the bigger preview (a tester, 11 Dec 2026: "the current preview feels too small … for browsing objects
// that we want to place"): a card window (move, resize, dock, close) following the Object Window's picked record.
// Drag turns it, the wheel comes closer or goes back, double-click puts the view back; untouched it turns slowly.
const PVB = {open: false, ren: null, scene: null, cam: null, pivot: null, key: null, seq: 0, yaw: -0.6, pitch: 0.38,
             dist: 1, base: 1, auto: true, raf: null};
function pvBigInit(){
  if (PVB.ren) return true;
  try { PVB.ren = new T.WebGLRenderer({antialias: true, alpha: true}); } catch (e){ return false; }
  PVB.ren.setPixelRatio(Math.min(2, devicePixelRatio || 1)); PVB.ren.setClearColor(0x000000, 0);
  PVB.scene = new T.Scene();
  PVB.scene.add(new T.AmbientLight(0xffffff, 0.62));
  const sun = new T.DirectionalLight(0xffffff, 0.75); sun.position.set(1, -1.5, 2); PVB.scene.add(sun);
  PVB.cam = new T.PerspectiveCamera(32, 1, 1, 100000); PVB.cam.up.set(0, 0, 1);
  return true;
}
function pvBigOpen(){
  PVB.open = true;
  let box = $('pvbig');
  if (!box){
    box = document.createElement('div'); box.id = 'pvbig';
    box.innerHTML = `<div class="gb-h">${icon('cube')}<b>Preview</b><span class="pvb-n"></span><span class="sp"></span>` +
      `<button class="ib" data-v="pop" title="Into a window of its own: for another screen">${icon('full')}</button>${cardDockBtn('pvbig')}` +
      `<button class="ib" data-v="close" title="Close">${icon('x')}</button></div>` +
      `<div class="pvb-view"><span class="pv-note"></span></div><div class="note">Drag to turn it · wheel to come closer · double-click: back to the start</div>`;
    $('gb').parentNode.appendChild(box);                    // (beside the Ground card: over the Render Window)
    box.querySelector('[data-v=close]').onclick = pvBigClose;
    // (a tester, 13 Dec 2026: "Preview window can be pop out into a window of its own": docked, then popped out as
    // any panel is. Its picture is drawn by a renderer kept off the page and copied into the view each frame, because
    // a 3D drawing can't move between windows and a plain canvas can be made anew in whichever window the view is in)
    box.querySelector('[data-v=pop]').onclick = () => {
      if (!CARDWIN.pvbig.docked) cardDock('pvbig', true);
      if (!popOut('pvbig')) toast('The window didn\'t open: the browser stopped it. Allow pop-ups for Skyforge', 'warn', 8000);
      pvBigRun();
    };
    const view = box.querySelector('.pvb-view');
    pvBigInit();
    let d = null;
    view.addEventListener('pointerdown', e => { d = {x: e.clientX, y: e.clientY}; PVB.auto = false; view.setPointerCapture(e.pointerId); });
    view.addEventListener('pointermove', e => {
      if (!d) return;
      PVB.yaw += (e.clientX - d.x) * 0.01; PVB.pitch = Math.max(-1.4, Math.min(1.4, PVB.pitch + (e.clientY - d.y) * 0.01));
      d = {x: e.clientX, y: e.clientY}; pvBigCam();
    });
    view.addEventListener('pointerup', () => { d = null; });
    view.addEventListener('wheel', e => { e.preventDefault(); PVB.dist = Math.max(PVB.base * 0.08, Math.min(PVB.base * 4, PVB.dist * (e.deltaY > 0 ? 1.15 : 1 / 1.15))); pvBigCam(); }, {passive: false});
    view.addEventListener('dblclick', () => { PVB.yaw = -0.6; PVB.pitch = 0.38; PVB.dist = PVB.base; PVB.auto = true; pvBigCam(); });
  }
  box.classList.add('on'); box.style.display = '';
  if (!CARDWIN.pvbig) cardWindow(box, 'pvbig', 'Preview', 'cube', pvBigClose);
  pvBigSize();
  if (PVW.owKey) pvBigLoad(PVW.owKey); else pvBigNote('Pick a record in the Object Window');
  pvBigRun();
}
function pvBigClose(){ PVB.open = false; const b = $('pvbig'); if (b){ b.classList.remove('on'); b.style.display = 'none'; } }
function pvBigNote(t){ const n = $('pvbig') && $('pvbig').querySelector('.pv-note'); if (n) n.textContent = t; }
// (the view's own canvas, in the window the view is in now, the size of the view; null while it has no size)
function pvBigSize(){
  const v = $('pvbig') && $('pvbig').querySelector('.pvb-view');
  if (!v || !PVB.ren || !v.clientWidth || !v.clientHeight) return null;
  let cv = v.querySelector('canvas');
  if (!cv || cv.ownerDocument !== v.ownerDocument || cv.madeIn !== v.ownerDocument){
    if (cv) cv.remove();
    cv = v.ownerDocument.createElement('canvas'); cv.madeIn = v.ownerDocument;
    v.insertBefore(cv, v.firstChild); PVB.w = 0;
  }
  if (PVB.w !== v.clientWidth || PVB.h !== v.clientHeight){
    PVB.w = v.clientWidth; PVB.h = v.clientHeight;
    PVB.ren.setSize(PVB.w, PVB.h, false);
    cv.width = PVB.ren.domElement.width; cv.height = PVB.ren.domElement.height;
    PVB.cam.aspect = PVB.w / PVB.h; PVB.cam.updateProjectionMatrix();
  }
  return cv;
}
function pvBigCam(){
  if (!PVB.cam) return;
  PVB.cam.position.set(Math.sin(PVB.yaw) * Math.cos(PVB.pitch) * PVB.dist, -Math.cos(PVB.yaw) * Math.cos(PVB.pitch) * PVB.dist, Math.sin(PVB.pitch) * PVB.dist);
  PVB.cam.lookAt(0, 0, 0);
  PVB.cam.near = Math.max(0.5, PVB.dist / 200); PVB.cam.far = PVB.dist * 6; PVB.cam.updateProjectionMatrix();
}
async function pvBigLoad(key){
  if (!PVB.open || !pvBigInit()) return;
  const seq = ++PVB.seq;
  const nm = $('pvbig') && $('pvbig').querySelector('.pvb-n');
  const tr = [...$('obj-list').querySelectorAll('tr.row')].find(x => x.dataset.key === key);
  if (nm) nm.textContent = tr ? tr.cells[0].textContent : key;
  pvBigNote('…');
  const d = await pvInfo(key);
  if (seq !== PVB.seq) return;
  if (PVB.pivot){ PVB.scene.remove(PVB.pivot); PVB.pivot = null; }
  if (!d.model && !d.actor && d.type !== 'LIGH'){ pvBigNote(d.type ? 'Nothing to draw' : ''); return; }
  const {parts} = await thingParts({type: d.type, model: d.model, actor: d.actor, key: d.bkey, bkey: d.bkey});
  if (seq !== PVB.seq) return;
  const group = new T.Group(), box = new T.Box3();
  for (const [geo, mat] of parts){ group.add(new T.Mesh(geo, mat)); if (geo.boundingBox) box.union(geo.boundingBox); }
  if (box.isEmpty()){ pvBigNote('Nothing to draw'); return; }
  const c = box.getCenter(new T.Vector3()), sz = box.getSize(new T.Vector3());
  PVB.pivot = new T.Group(); PVB.pivot.add(group); group.position.set(-c.x, -c.y, -c.z);
  PVB.scene.add(PVB.pivot);
  const r = Math.max(Math.hypot(sz.x, sz.y), sz.z) * 0.5;
  PVB.base = PVB.dist = r / Math.sin(T.MathUtils.degToRad(PVB.cam.fov / 2)) * 0.95;
  PVB.yaw = -0.6; PVB.pitch = 0.38; PVB.auto = true; PVB.key = key;
  pvBigNote(''); pvBigCam(); pvBigRun();
}
function pvBigRun(){
  if (PVB.raf) return;
  let last = performance.now();
  const frame = now => {
    const b = $('pvbig');
    if (!PVB.open || !b){ PVB.raf = null; return; }
    if (!b.offsetParent){ last = now; PVB.raf = requestAnimationFrame(frame); return; }     // (hidden, or on its way to a window: wait)
    if (PVB.auto && PVB.pivot){ PVB.yaw += (now - last) / 1000 * 0.45; pvBigCam(); }
    last = now;
    const cv = pvBigSize();
    if (cv){
      PVB.ren.render(PVB.scene, PVB.cam);
      const g = cv.getContext('2d');
      g.clearRect(0, 0, cv.width, cv.height); g.drawImage(PVB.ren.domElement, 0, 0);
    }
    PVB.raf = requestAnimationFrame(frame);
  };
  PVB.raf = requestAnimationFrame(frame);
}
{
  const st = document.createElement('style');
  st.textContent = `#pvbig{position:absolute;right:16px;top:60px;width:480px;height:520px;min-width:240px;min-height:240px;z-index:7;display:flex;flex-direction:column;
background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:var(--shadow);font-size:12.5px;resize:both;overflow:hidden}
#pvbig .gb-h{display:flex;align-items:center;gap:7px;margin-bottom:6px;cursor:move}#pvbig .gb-h .ico{color:var(--accent)}#pvbig .sp{flex:1}
#pvbig .pvb-n{color:var(--accent);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
#pvbig .pvb-view{flex:1;min-height:0;position:relative;border:1px solid var(--line);border-radius:6px;background:var(--panel);cursor:grab}
#pvbig .pvb-view canvas{position:absolute;inset:0;width:100%!important;height:100%!important}
#pvbig .pv-note{position:absolute;left:0;right:0;top:45%;text-align:center;color:var(--muted);pointer-events:none}
#pvbig .note{margin-top:5px}
#pvbig.cw-docked{position:static;width:auto!important;height:100%!important;box-shadow:none;border:0;resize:none}`;
  document.head.appendChild(st);
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'Bigger preview', run: () => pvBigOpen()});
}
