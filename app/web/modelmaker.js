// ---------- Model Maker (Tools › Model Maker…): a model made in Skyforge from a kind and its sliders ----------
// (the owner, 6 Dec 2026: "make it a Skyforge tool". modelserve.py builds it with nifmake: the same Skyrim SE mesh and
// collision the game reads, checked before it's kept.) Pick a kind (a round hut, lily pads, a post, a plank platform),
// drag its sliders and watch it change beside a 128-unit person; its collision shows on request. Make it keeps the
// mesh with the plugin (Save copies it beside it) and makes a Static record; Place it then puts it in the open place.
// What was made here opens again from the list, to change and make again under the same name.
const MODM = {open: false, kinds: [], recipes: [], kind: null, params: {}, textures: {}, name: '', record: true, seq: 0,
            last: null, hull: false, made: null, timer: null, orbit: {yaw: -1.25, pitch: 0.3, dist: 900, target: [0, 0, 100]}};

function modmKind(){ return MODM.kinds.find(k => k.id === MODM.kind) || MODM.kinds[0]; }

function modmCard(){
  let box = $('mmk');
  if (!box){
    // (over the whole page, not only the Render Window: the sliders and the view need the room)
    box = document.createElement('div'); box.id = 'mmk';
    document.body.appendChild(box);
  }
  if (!CARDWIN.mmk) cardWindow(box, 'mmk', 'Model Maker', 'cube', modmClose);
  const k = modmKind();
  const opts = MODM.kinds.map(x => `<option value="${x.id}"${x.id === k.id ? ' selected' : ''}>${esc(x.label)}</option>`).join('');
  const again = MODM.recipes.length ? `<label class="gb-row"><span>Made here</span><select data-mm="recipe"><option value="">Open one to change…</option>` +
    MODM.recipes.map((r, i) => `<option value="${i}">${esc(r.name)} (${esc((MODM.kinds.find(x => x.id === r.kind) || {}).label || r.kind)})</option>`).join('') + `</select></label>` : '';
  const sliders = k.params.map(p => `<label class="gb-row" title="${esc(p.tip || '')}"><span>${esc(p.label)}</span>` +
    `<input type="range" min="${p.min}" max="${p.max}" step="${p.step}" value="${MODM.params[p.id]}" data-p="${p.id}">` +
    `<output>${modmNum(MODM.params[p.id], p.step)}</output></label>`).join('');
  const texs = k.textures.map(t => `<label class="gb-row mm-tex" title="${esc(t.tip || 'A texture the game or your plugin has (textures\\…)')}"><span>${esc(t.label)}</span>` +
    `<input class="mono" spellcheck="false" data-t="${t.id}" value="${esc(MODM.textures[t.id])}"></label>`).join('');
  box.innerHTML = `<div class="gb-h">${icon('cube')}<b>Model Maker</b><span class="sp"></span>${cardDockBtn('mmk')}<button class="ib" data-mm="close" title="Close">${icon('x')}</button></div>` +
    `<div class="mm-body"><div class="mm-side">` +
    `<label class="gb-row"><span>Kind</span><select data-mm="kind">${opts}</select></label><p class="note">${esc(k.for)}</p>${again}` +
    `<div class="mm-h">Shape</div>${sliders}<div class="mm-h">Textures <small>(“painted”: Skyforge paints it)</small></div>${texs}` +
    `<div class="mm-h">Keep it</div>` +
    `<label class="gb-row"><span>Name</span><input class="mono" spellcheck="false" data-mm="name" value="${esc(MODM.name)}" placeholder="MarshHut01"></label>` +
    `<label class="gb-row mm-chk"><input type="checkbox" data-mm="record"${MODM.record ? ' checked' : ''}><span>Make a Static record for it</span></label>` +
    `<div class="mm-acts"><button class="primary" data-mm="make" title="Keep the mesh with your plugin (Save copies it beside it): one Undo">Make it</button>` +
    `<button data-mm="place"${MODM.made && MODM.made.key ? '' : ' disabled'} title="Place the model you made in the open place">Place it</button></div>` +
    `<p class="note mm-made">${MODM.made ? esc(modmMadeNote(MODM.made)) : ''}</p>` +
    `</div><div class="mm-view"><canvas></canvas><div class="mm-info"></div>` +
    `<label class="mm-hull"><input type="checkbox" data-mm="hull"${MODM.hull ? ' checked' : ''}> Collision</label>` +
    `<p class="mm-tip">Drag to turn · wheel to zoom · the figure is 128 (a person) · squares 64</p></div></div>`;
  box.querySelector('[data-mm=close]').onclick = modmClose;
  box.querySelector('[data-mm=kind]').onchange = e => { modmSetKind(e.target.value); modmCard(); modmAsk(true); };
  const rs = box.querySelector('[data-mm=recipe]');
  if (rs) rs.onchange = () => { const r = MODM.recipes[+rs.value]; if (r){ modmOpenRecipe(r); modmCard(); modmAsk(true); } };
  for (const i of box.querySelectorAll('input[data-p]')) i.oninput = () => {
    const p = k.params.find(x => x.id === i.dataset.p);
    MODM.params[p.id] = +i.value; i.nextElementSibling.textContent = modmNum(+i.value, p.step); modmAsk();
  };
  for (const i of box.querySelectorAll('input[data-t]')) i.onchange = () => { MODM.textures[i.dataset.t] = i.value.trim() || 'painted'; modmAsk(true); };
  for (const i of box.querySelectorAll('input')) i.addEventListener('keydown', e => e.stopPropagation());
  box.querySelector('[data-mm=name]').oninput = e => { MODM.name = e.target.value.trim(); };
  box.querySelector('[data-mm=record]').onchange = e => { MODM.record = e.target.checked; };
  box.querySelector('[data-mm=hull]').onchange = e => { MODM.hull = e.target.checked; modmScene(); };
  box.querySelector('[data-mm=make]').onclick = () => modmMake().catch(fail);
  box.querySelector('[data-mm=place]').onclick = () => { if (MODM.made && MODM.made.key) startPlace(MODM.made.key); };
  box.classList.add('on');
  modmViewInit(box.querySelector('.mm-view canvas'));
  modmScene();
}

function modmNum(v, step){ return step < 1 ? (+v).toFixed(step < 0.1 ? 2 : 1) : String(Math.round(v)); }
function modmMadeNote(m){
  return 'Kept as meshes\\' + m.model + (m.edid ? ', Static ' + m.edid : '') + (m.again ? ' (made again: what is placed shows the new one)' : '') +
    '. Save copies it beside your plugin.';
}

function modmSetKind(id){
  MODM.kind = id;
  const k = modmKind();
  MODM.params = {}; for (const p of k.params) MODM.params[p.id] = p.value;
  MODM.textures = {}; for (const t of k.textures) MODM.textures[t.id] = t.value;
  MODM.made = null;
  MODM.orbit.dist = 0;                           // (framed again on the new model)
}
function modmOpenRecipe(r){
  modmSetKind(r.kind);
  Object.assign(MODM.params, r.params || {});
  Object.assign(MODM.textures, r.textures || {});
  MODM.name = r.name;
}

// (sliders ask once they rest a moment; a texture or kind at once. An older answer arriving late is dropped)
function modmAsk(now){
  clearTimeout(MODM.timer);
  MODM.timer = setTimeout(modmPreview, now ? 0 : 140);
}
async function modmPreview(){
  const seq = ++MODM.seq;
  const info = document.querySelector('#mmk .mm-info');
  if (info) info.classList.add('busy');
  const d = await post('/api/modelmaker/preview', {kind: MODM.kind, params: MODM.params, textures: MODM.textures});
  if (seq !== MODM.seq) return;
  if (info) info.classList.remove('busy');
  if (d.error){ if (info) info.innerHTML = `<span class="mm-bad">${esc(d.error)}</span>`; return; }
  MODM.last = d;
  modmScene();
}

// ---------- the preview: its own small 3D view (the Render Window's materials, so it looks as it will there) ----------
const MODMV = {ren: null, scene: null, cam: null, model: null, extras: null, cv: null};
function modmViewInit(cv){
  if (MODMV.cv === cv && MODMV.ren) return;
  if (MODMV.ren){ MODMV.ren.dispose(); MODMV.ren = null; }
  MODMV.cv = cv;
  try { MODMV.ren = new T.WebGLRenderer({canvas: cv, antialias: true}); }
  catch (e){ MODMV.ren = null; return; }
  MODMV.ren.setPixelRatio(window.devicePixelRatio);
  MODMV.scene = new T.Scene();
  MODMV.scene.background = new T.Color(0x7d8a86);
  MODMV.cam = new T.PerspectiveCamera(40, 1, 2, 40000);
  MODMV.cam.up.set(0, 0, 1);
  MODMV.scene.add(new T.HemisphereLight(0xfff1dd, 0x3a3428, 0.95));
  const sun = new T.DirectionalLight(0xfff4e0, 0.75); sun.position.set(-0.5, -0.8, 1.1); MODMV.scene.add(sun);
  let drag = null;
  cv.onpointerdown = e => { drag = {x: e.clientX, y: e.clientY, yaw: MODM.orbit.yaw, pitch: MODM.orbit.pitch}; cv.setPointerCapture(e.pointerId); };
  cv.onpointermove = e => {
    if (!drag) return;
    MODM.orbit.yaw = drag.yaw - (e.clientX - drag.x) * 0.008;
    MODM.orbit.pitch = Math.max(-0.2, Math.min(1.45, drag.pitch + (e.clientY - drag.y) * 0.006));
    modmDraw();
  };
  cv.onpointerup = () => { drag = null; };
  cv.onwheel = e => { e.preventDefault(); MODM.orbit.dist = Math.max(60, Math.min(20000, MODM.orbit.dist * (e.deltaY > 0 ? 1.12 : 1 / 1.12))); modmDraw(); };
  new ResizeObserver(() => modmDraw()).observe(cv.parentNode);
}

function modmGeo(s){
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(s.p, 3));
  if (s.uv && s.uv.length === s.p.length / 3 * 2) g.setAttribute('uv', new T.Float32BufferAttribute(s.uv, 2));
  g.setIndex(s.i);
  g.computeVertexNormals();
  g.computeBoundingBox();
  return g;
}

function modmScene(){
  if (!MODMV.ren || !MODM.last) return modmDraw();
  const d = MODM.last;
  for (const o of [MODMV.model, MODMV.extras]) if (o){ MODMV.scene.remove(o); o.traverse(x => { if (x.geometry) x.geometry.dispose(); }); }
  MODMV.model = new T.Group();
  const waits = [];
  for (const s of d.shapes){
    const m = material(s.tex, s.alpha, s.double, false, s.glow);
    if (m.userData && m.userData.ready) waits.push(m.userData.ready);
    MODMV.model.add(new T.Mesh(modmGeo(s), m));
  }
  if (MODM.hull){
    const hm = new T.MeshLambertMaterial({color: 0x7fb0ff, transparent: true, opacity: 0.42, depthWrite: false, side: T.DoubleSide});
    for (const h of d.hulls || []) MODMV.model.add(new T.Mesh(modmGeo({p: h.p, i: h.i}), hm));
  }
  MODMV.scene.add(MODMV.model);
  // (the ground or the water, a 64-unit grid on it, and a 128-unit person beside the model)
  const b = d.bounds, cx = (b[0] + b[3]) / 2, cy = (b[1] + b[4]) / 2, span = Math.max(b[3] - b[0], b[4] - b[1], 128);
  const size = Math.ceil((span * 2.2 + 512) / 128) * 128;
  MODMV.extras = new T.Group();
  const water = MODM.kind === 'lily_pads';
  const ground = new T.Mesh(new T.PlaneGeometry(size, size), new T.MeshLambertMaterial({color: water ? 0x2c4a44 : 0x4a4134,
    transparent: water, opacity: water ? 0.92 : 1}));
  ground.position.set(cx, cy, water ? -0.4 : -0.6);
  MODMV.extras.add(ground);
  const grid = new T.GridHelper(size, size / 64, 0x9a907c, 0x6b6456);
  grid.rotation.x = Math.PI / 2; grid.position.set(cx, cy, water ? -0.2 : 0.2);
  grid.material.transparent = true; grid.material.opacity = water ? 0.18 : 0.35;
  MODMV.extras.add(grid);
  const clay = new T.MeshLambertMaterial({color: 0xc99a74});
  const px = b[3] + 60, py = cy - span * 0.15;
  const add = (geo, x, y, z) => { const m = new T.Mesh(geo, clay); m.position.set(x, y, z); MODMV.extras.add(m); };
  const leg = new T.CylinderGeometry(6, 6, 58, 10).rotateX(Math.PI / 2);
  add(leg, px - 8, py, 29); add(leg.clone(), px + 8, py, 29);
  add(new T.CylinderGeometry(16, 16, 50, 12).rotateX(Math.PI / 2), px, py, 82);
  const arm = new T.CylinderGeometry(4.5, 4.5, 48, 8).rotateX(Math.PI / 2);
  add(arm, px - 21, py, 82); add(arm.clone(), px + 21, py, 82);
  add(new T.SphereGeometry(11, 14, 10), px, py, 117);
  MODMV.scene.add(MODMV.extras);
  if (!MODM.orbit.dist){
    // (framed on the model and the person beside it; a flat one (pads, a deck) from nearer, as it fills less of the view)
    const rad = Math.max(Math.hypot(b[3] - b[0] + 120, b[4] - b[1], b[5] - b[2]) / 2, 140);
    MODM.orbit.dist = rad / Math.sin(T.MathUtils.degToRad(20)) * (b[5] - b[2] < 60 ? 0.62 : 0.95);
    MODM.orbit.target = [cx + 30, cy, Math.max(20, (b[2] + b[5]) / 2)];
  }
  const info = document.querySelector('#mmk .mm-info');
  if (info){
    const w = Math.round(b[3] - b[0]), dd = Math.round(b[4] - b[1]), h = Math.round(b[5] - b[2]);
    info.innerHTML = `<b>${d.tris.toLocaleString()}</b> triangles · ${d.parts} part${d.parts === 1 ? '' : 's'} · ${w} × ${dd} × ${h} units · ` +
      (d.solids ? `collision: ${d.solids} solid${d.solids === 1 ? '' : 's'}` : 'no collision (walked through)') +
      (d.check && d.check.length ? `<div class="mm-bad">${d.check.map(esc).join('<br>')}</div>` : '') +
      (d.missing && d.missing.length ? `<div class="mm-bad">Not in the game or your plugin: ${d.missing.map(esc).join(', ')}</div>` : '');
  }
  modmDraw();
  Promise.all(waits).then(() => modmDraw());
}

function modmDraw(){
  if (!MODMV.ren || !MODMV.cv) return;
  const box = MODMV.cv.parentNode, w = Math.max(10, box.clientWidth), h = Math.max(10, box.clientHeight);
  if (MODMV.cv.width !== Math.round(w * devicePixelRatio) || MODMV.cv.height !== Math.round(h * devicePixelRatio)){
    MODMV.ren.setSize(w, h, false);
    MODMV.cv.style.width = w + 'px'; MODMV.cv.style.height = h + 'px';
  }
  const o = MODM.orbit, t = o.target;
  MODMV.cam.aspect = w / h;
  MODMV.cam.near = Math.max(1, o.dist / 200); MODMV.cam.far = o.dist * 20 + 5000;
  MODMV.cam.updateProjectionMatrix();
  MODMV.cam.position.set(t[0] + o.dist * Math.cos(o.pitch) * Math.cos(o.yaw), t[1] + o.dist * Math.cos(o.pitch) * Math.sin(o.yaw), t[2] + o.dist * Math.sin(o.pitch));
  MODMV.cam.lookAt(t[0], t[1], t[2]);
  MODMV.ren.render(MODMV.scene, MODMV.cam);
}

async function modmMake(){
  if (!MODM.name || !/^[A-Za-z][A-Za-z0-9_]{0,59}$/.test(MODM.name)) return toast('Name it first: letters and digits, starting with a letter (MarshHut01)', 'err');
  const d = await busy('Making ' + MODM.name, () => post('/api/modelmaker/make', {kind: MODM.kind, params: MODM.params, textures: MODM.textures,
    name: MODM.name, record: MODM.record}));
  if (!d || d.error) return fail(d && d.error || 'Not made');
  if (d.edits) showEdits(d.edits);
  MODM.made = d;
  toast('Made ' + MODM.name + ': ' + d.tris.toLocaleString() + ' triangles' + (d.key ? ', Static ' + d.edid : '') + '. Save copies it beside your plugin.', 'ok');
  const k = await get('/api/modelmaker/kinds').catch(() => null);
  if (k) MODM.recipes = k.recipes;
  modmCard();
}

async function modmOpen(){
  if (!MODM.kinds.length){
    const d = await get('/api/modelmaker/kinds');
    MODM.kinds = d.kinds; MODM.recipes = d.recipes;
    modmSetKind(MODM.kinds[0].id);
  }
  MODM.open = true;
  modmCard();
  modmAsk(true);
}
function modmClose(){
  MODM.open = false;
  const box = $('mmk'); if (box) box.classList.remove('on');
}
function modmToggle(){ MODM.open ? modmClose() : modmOpen().catch(fail); }

(() => {
  const tools = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (tools) tools.push({label: 'Model Maker…', checked: () => MODM.open, run: modmToggle});
  const css = document.createElement('style');
  css.textContent = `#mmk{position:fixed;left:max(10px,min(250px,calc(100vw - 960px)));top:52px;width:min(940px,calc(100vw - 20px));height:min(700px,calc(100vh - 90px));display:none;flex-direction:column;gap:7px;z-index:7;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:var(--shadow);font-size:12.5px}
  #mmk.on{display:flex}#mmk .gb-h{display:flex;align-items:center;gap:7px}#mmk .gb-h .ico{color:var(--accent)}#mmk .sp{flex:1}
  #mmk .mm-body{flex:1;display:flex;gap:10px;min-height:0}
  #mmk .mm-side{width:300px;flex:none;overflow:auto;display:flex;flex-direction:column;gap:6px;padding-right:4px}
  #mmk .mm-h{margin-top:6px;font-weight:600;color:var(--text)}#mmk .mm-h small{font-weight:400;color:var(--muted)}
  #mmk .gb-row{display:flex;align-items:center;gap:7px;color:var(--muted)}#mmk .gb-row>span{width:96px;flex:none}
  #mmk .gb-row input[type=range]{flex:1;min-width:0}#mmk .gb-row output{width:40px;text-align:right;font-variant-numeric:tabular-nums}
  #mmk .gb-row select,#mmk .gb-row input:not([type]),#mmk .gb-row input.mono{flex:1;min-width:0}
  #mmk .mm-tex input{font-size:11.5px}#mmk .mm-chk span{width:auto}#mmk .note{margin:0}
  #mmk .mm-acts{display:flex;gap:6px}#mmk .mm-acts button{flex:1}
  #mmk .mm-view{flex:1;position:relative;min-width:0;border-radius:6px;overflow:hidden;background:#7d8a86}
  #mmk .mm-view canvas{position:absolute;inset:0;display:block;cursor:grab}
  #mmk .mm-info{position:absolute;left:8px;top:8px;right:120px;padding:4px 8px;border-radius:5px;background:rgba(20,18,16,.72);color:#eee;pointer-events:none}
  #mmk .mm-info.busy{opacity:.6}#mmk .mm-bad{color:#ffb38a}
  #mmk .mm-hull{position:absolute;right:8px;top:8px;padding:3px 8px;border-radius:5px;background:rgba(20,18,16,.72);color:#eee}
  #mmk .mm-tip{position:absolute;left:8px;bottom:4px;margin:0;color:rgba(255,255,255,.8);text-shadow:0 1px 2px #000;pointer-events:none}`;
  document.head.appendChild(css);
})();
