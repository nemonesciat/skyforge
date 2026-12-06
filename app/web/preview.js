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
    `<div class="pv-side"><div class="pv-h">${icon('cube')}<b>Preview</b><button class="ib" data-act="fold" title="Hide the preview">${icon('eyeoff')}</button></div><div class="pv-n">Pick a record</div><div class="pv-e"></div></div>` +
    `<button class="pv-show" title="Show the preview">${icon('cube')} Preview</button>`;
  list.insertAdjacentElement('afterend', box);
  const cv = box.querySelector('canvas');
  const fold = on => { PVW.on = on; localStorage.setItem('skyforge-preview', on ? 'on' : 'off'); box.classList.toggle('off', !on); if (on && PVW.owKey) owShow(PVW.owKey); };
  box.querySelector('[data-act=fold]').onclick = () => fold(false);
  box.querySelector('.pv-show').onclick = () => fold(true);
  const owShow = key => {
    PVW.owKey = key;
    const tr = [...list.querySelectorAll('tr.row')].find(x => x.dataset.key === key);
    box.querySelector('.pv-n').textContent = tr ? ((tr.dataset.name !== undefined ? tr.dataset.name : tr.cells[1] && tr.cells[1].textContent) || tr.cells[0].textContent) : key;
    box.querySelector('.pv-e').textContent = tr ? tr.cells[0].textContent : '';
    if (PVW.on) previewShow(cv, key);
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
