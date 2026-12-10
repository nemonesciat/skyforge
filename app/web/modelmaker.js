// ---------- Model Maker (Tools › Model Maker…): models made in Skyforge from kinds, parts, textures and sculpting ----------
// (the owner, 6 Dec 2026: "make it a Skyforge tool", then "textures, then parts and brushes". modelserve.py builds it with
// nifmake: the same Skyrim SE mesh and collision the game reads, checked before it's kept.)
// A model is a recipe: parts (each a kind - round hut, lily pads, post, plank platform - with its sliders, textures and
// their scale, placed, turned and scaled), dirt and damp at its foot, and sculpting steps done on the finished shape
// (push, pull, smooth, noise, droop, flatten, grab a corner). Drawn beside a 128-unit person as it changes; Make it keeps
// the mesh with the plugin (Save copies it beside it) and makes a Static; a set of parts can be kept as a kind of one's own.
const MODM = {open: false, kinds: [], own: [], recipes: [], brushes: [], recipe: null, sel: 0, name: '', record: true,
              seq: 0, last: null, hull: false, made: null, timer: null, pics: {}, tool: 'orbit',
              brush: {radius: 40, strength: 4}, orbit: {yaw: -1.25, pitch: 0.3, dist: 0, target: [0, 0, 100]}};

const MODM_TOOLS = [['orbit', 'Turn view', 'Drag turns the view'],
  ['move', 'Move part', 'Drag a part across the ground (Shift: up and down); click one to pick it'],
  ['push', 'Push', 'Drag over the model: its surface swells out'], ['pull', 'Pull', 'Drag over the model: its surface sinks in'],
  ['smooth', 'Smooth', 'Drag over the model: bumps even out'], ['noise', 'Noise', 'Drag over the model: it gets rough and uneven'],
  ['droop', 'Droop', 'Drag over the model: it sags down (eaves, a roof)'], ['flatten', 'Flatten', 'Drag over the model: it flattens'],
  ['grab', 'Grab', 'Drag a corner (Radius 0) or a soft patch round it (Radius more) to move it']];

function modmKindOf(id){ return MODM.kinds.find(k => k.id === id); }
function modmPart(){ return MODM.recipe.parts[Math.min(MODM.sel, MODM.recipe.parts.length - 1)]; }
function modmNewPart(id){
  const k = modmKindOf(id), p = {kind: id, params: {}, textures: {}, uv: {}, at: [0, 0, 0], rz: 0, scale: 1};
  for (const x of k.params) p.params[x.id] = x.value;
  for (const t of k.textures){ p.textures[t.id] = t.value; p.uv[t.id] = 1; }
  return p;
}
function modmFill(r){
  for (const p of r.parts){
    p.uv = p.uv || {}; p.at = p.at || [0, 0, 0]; p.rz = p.rz || 0; p.scale = p.scale || 1;
    for (const t of modmKindOf(p.kind).textures) if (p.uv[t.id] == null) p.uv[t.id] = 1;
  }
  r.dirt = r.dirt || {height: 60, strength: 0};
  r.steps = r.steps || [];
  return r;
}
function modmStart(id){
  const own = id.startsWith('own:') && MODM.own.find(o => 'own:' + o.label === id);
  MODM.recipe = modmFill(own ? JSON.parse(JSON.stringify(own.recipe)) : {parts: [modmNewPart(id)]});
  MODM.sel = 0; MODM.made = null; MODM.orbit.dist = 0; MODM.rkind = '';
}

function modmCard(){
  let box = $('mmk');
  if (!box){
    // (over the whole page, not only the Render Window: the sliders and the view need the room)
    box = document.createElement('div'); box.id = 'mmk';
    document.body.appendChild(box);
  }
  if (!CARDWIN.mmk) cardWindow(box, 'mmk', 'Model Maker', 'cube', modmClose);
  const R = MODM.recipe, part = modmPart(), k = modmKindOf(part.kind);
  const starts = MODM.kinds.map(x => `<option value="${x.id}">${esc(x.label)}</option>`).join('') +
    (MODM.own.length ? `<optgroup label="Your own">${MODM.own.map(o => `<option value="own:${esc(o.label)}">${esc(o.label)}</option>`).join('')}</optgroup>` : '');
  const again = MODM.recipes.length ? `<label class="gb-row"><span>Made here</span><select data-mm="recipe"><option value="">Open one to change…</option>` +
    MODM.recipes.map((r, i) => `<option value="${i}">${esc(r.name)}</option>`).join('') + `</select></label>` : '';
  const parts = R.parts.map((p, i) => `<div class="mm-part${i === MODM.sel ? ' on' : ''}" data-part="${i}">${i + 1}. ${esc(modmKindOf(p.kind).label)}</div>`).join('');
  const num = (id, v, step, tip) => `<label title="${tip}"><span>${id}</span><input type="number" step="${step}" value="${+(+v).toFixed(2)}" data-at="${id}"></label>`;
  const sliders = k.params.map(p => modmSlider('p', p.id, p.label, p.min, p.max, p.step, part.params[p.id], p.tip)).join('');
  const texs = k.textures.map(t => `<div class="mm-tex" title="${esc(t.tip || '')}"><div class="mm-tex-h"><span>${esc(t.label)}</span>` +
    `<img class="mm-pic" data-pic="${esc(part.textures[t.id])}" alt=""><code title="${esc(part.textures[t.id])}">${esc(modmShort(part.textures[t.id]))}</code>` +
    `<button data-choose="${t.id}" title="Choose a texture the game or your plugin has">Choose…</button></div>` +
    (part.textures[t.id] === 'painted' ? '' : modmSlider('uv', t.id, 'Size', 0.25, 4, 0.05, part.uv[t.id] || 1, 'How big the picture is drawn: 2 = twice as big, fewer repeats')) + `</div>`).join('');
  const tools = MODM_TOOLS.map(([id, l, tip]) => `<button class="${MODM.tool === id ? 'on' : ''}" data-tool="${id}" title="${esc(tip)}">${l}</button>`).join('');
  // (the window and its view are made once; the side is drawn again as things change: the view keeps its drawing
  // context and a drag going on in it)
  if (!box.querySelector('.mm-body')){
    box.innerHTML = `<div class="gb-h">${icon('cube')}<b>Model Maker</b><span class="sp"></span>${cardDockBtn('mmk')}<button class="ib" data-mm="close" title="Close">${icon('x')}</button></div>` +
      `<div class="mm-body"><div class="mm-side"></div><div class="mm-view"><canvas></canvas><div class="mm-info"></div>` +
      `<label class="mm-hull"><input type="checkbox" data-mm="hull"${MODM.hull ? ' checked' : ''}> Collision</label><p class="mm-tip"></p></div></div>`;
    box.querySelector('[data-mm=close]').onclick = modmClose;
    box.querySelector('[data-mm=hull]').onchange = e => { MODM.hull = e.target.checked; modmScene(); };
    modmViewInit(box.querySelector('.mm-view canvas'));
  }
  const side = box.querySelector('.mm-side'), scroll = side.scrollTop;
  if (MODI.info){
    // (a model brought in from elsewhere: its own settings in the side, the same view; modelimport.js)
    box.querySelector('.mm-tip').textContent = 'Drag turns the view · wheel zooms · the figure is 128 · squares 64';
    modiSide(side);
    side.scrollTop = scroll;
    box.classList.add('on');
    return modmScene();
  }
  box.querySelector('.mm-tip').textContent = (MODM_TOOLS.find(t => t[0] === MODM.tool) || [0, 0, ''])[2] +
    ' · right-drag turns · wheel zooms · the figure is 128 · squares 64';
  side.innerHTML =
    `<div class="mm-row"><label class="gb-row" style="flex:1;min-width:0"><span>Start from</span><select data-mm="start"><option value="">A new model of…</option>${starts}</select></label>` +
    `<button data-mm="import" title="A model made elsewhere (.glb or .gltf from an AI tool or Blender, or a .nif): reduced, textured and given collision for the game">Import…</button></div>${again}` +
    `<div class="mm-h">Parts</div><div class="mm-parts">${parts}</div>` +
    `<div class="mm-row"><select data-mm="addkind">${MODM.kinds.map(x => `<option value="${x.id}">${esc(x.label)}</option>`).join('')}</select>` +
    `<button data-mm="add" title="Add a part of this kind beside the others">Add part</button><button data-mm="copy" title="A copy of the chosen part beside it">Copy</button>` +
    `<button data-mm="remove"${R.parts.length > 1 ? '' : ' disabled'} title="Take the chosen part out">Remove</button></div>` +
    `<div class="mm-at">${num('X', part.at[0], 8, 'Units east')}${num('Y', part.at[1], 8, 'Units north')}${num('Z', part.at[2], 4, 'Units up')}` +
    `${num('Turn', part.rz, 5, 'Degrees, anticlockwise seen from above')}${num('Scale', part.scale, 0.05, '1 = as made')}` +
    `<button data-mm="ground" title="Stand the chosen part on the ground (its lowest point at 0)">On the ground</button></div>` +
    `<p class="note">${esc(k.for)}</p>` +
    `<div class="mm-h">Shape</div>${sliders}` +
    `<div class="mm-h">Textures</div>${texs}` +
    `<div class="mm-h">Dirt at its foot</div>${modmSlider('dirt', 'strength', 'Strength', 0, 1, 0.05, R.dirt.strength, 'Dirt and damp shading near the ground (0: none)')}` +
    `${modmSlider('dirt', 'height', 'Up to', 0, 400, 5, R.dirt.height, 'How high it reaches, in units')}` +
    `<div class="mm-h">Sculpt <small>(on the finished shape)</small></div><div class="mm-tools">${tools}</div>` +
    `${modmSlider('brush', 'radius', 'Radius', 0, 300, 1, MODM.brush.radius, 'The brush\'s size in units (Grab: 0 moves one corner)')}` +
    `${modmSlider('brush', 'strength', 'Strength', 0.05, 30, 0.05, MODM.brush.strength, 'Units a dab (Smooth and Flatten: 0-1)')}` +
    `<div class="mm-row"><button data-mm="undostep"${R.steps.length ? '' : ' disabled'} title="Take back the last stroke">Undo stroke</button>` +
    `<button data-mm="clearsteps"${R.steps.length ? '' : ' disabled'}>Clear sculpting (${R.steps.length})</button></div>` +
    `<div class="mf-box">${modfHtml()}</div>` +
    `<div class="mm-h">Keep it</div>` +
    `<label class="gb-row"><span>Name</span><input class="mono" spellcheck="false" data-mm="name" value="${esc(MODM.name)}" placeholder="MarshHut01"></label>` +
    `<div class="mf-rec">${modfRecordHtml()}</div>` +
    `<div class="mm-acts"><button class="primary" data-mm="make" title="Keep the mesh with your plugin (Save copies it beside it): one Undo">Make it</button>` +
    `<button data-mm="place"${MODM.made && MODM.made.key ? '' : ' disabled'} title="Place the model you made in the open place">Place it</button></div>` +
    `<button data-mm="savekind" title="Keep these parts (and their sculpting) to start from again, in any plugin">Save as a kind of your own…</button>` +
    `<p class="note mm-made">${MODM.made ? esc(modmMadeNote(MODM.made)) : ''}</p>`;
  side.scrollTop = scroll;
  const on = (sel, ev, fn) => { const el = side.querySelector(sel); if (el) el[ev] = fn; };
  on('[data-mm=start]', 'onchange', e => { if (e.target.value){ modmStart(e.target.value); modmCard(); modmAsk(true); } });
  on('[data-mm=recipe]', 'onchange', e => { const r = MODM.recipes[+e.target.value]; if (!r) return; if (r.kind === 'import') return modiReopen(r).catch(fail); modmOpenRecipe(r); modmCard(); modmAsk(true); });
  on('[data-mm=import]', 'onclick', () => modiImport().catch(fail));
  for (const el of box.querySelectorAll('[data-part]')) el.onclick = () => { MODM.sel = +el.dataset.part; modmCard(); modmBoxes(); };
  on('[data-mm=add]', 'onclick', () => {
    const p = modmNewPart(box.querySelector('[data-mm=addkind]').value);
    const b = MODM.last && MODM.last.bounds;
    if (b) p.at = [Math.round(b[3] + 60), 0, 0];             // (beside what's there)
    R.parts.push(p); MODM.sel = R.parts.length - 1; MODM.orbit.dist = 0; modmCard(); modmAsk(true);
  });
  on('[data-mm=copy]', 'onclick', () => {
    const p = JSON.parse(JSON.stringify(part)), bx = MODM.last && MODM.last.boxes && MODM.last.boxes[MODM.sel];
    p.at[0] += bx ? Math.round(bx[3] - bx[0] + 30) : 100;
    R.parts.push(p); MODM.sel = R.parts.length - 1; modmCard(); modmAsk(true);
  });
  on('[data-mm=remove]', 'onclick', () => { R.parts.splice(MODM.sel, 1); MODM.sel = Math.max(0, MODM.sel - 1); modmCard(); modmAsk(true); });
  for (const i of box.querySelectorAll('[data-at]')) i.onchange = () => {
    const v = +i.value; if (!isFinite(v)) return;
    const f = i.dataset.at;
    if (f === 'X') part.at[0] = v; else if (f === 'Y') part.at[1] = v; else if (f === 'Z') part.at[2] = v;
    else if (f === 'Turn') part.rz = v; else part.scale = Math.max(0.1, Math.min(10, v));
    modmAsk(true);
  };
  on('[data-mm=ground]', 'onclick', () => {
    const bx = MODM.last && MODM.last.boxes && MODM.last.boxes[MODM.sel];
    if (bx){ part.at[2] = Math.round((part.at[2] - bx[2]) * 10) / 10; modmCard(); modmAsk(true); }
  });
  for (const i of box.querySelectorAll('input[data-s]')) i.oninput = () => {
    const [g, id] = i.dataset.s.split(':'), v = +i.value;
    if (g === 'p') part.params[id] = v; else if (g === 'uv') part.uv[id] = v;
    else if (g === 'dirt') R.dirt[id] = v; else MODM.brush[id] = v;
    i.nextElementSibling.textContent = modmNum(v, +i.step);
    if (g !== 'brush') modmAsk();
  };
  for (const b of box.querySelectorAll('[data-choose]')) b.onclick = async () => {
    const slot = b.dataset.choose, kt = k.textures.find(t => t.id === slot);
    const got = await modmChooseTexture(part.textures[slot], kt.value === 'painted');
    if (got){ part.textures[slot] = got; modmCard(); modmAsk(true); }
  };
  for (const b of box.querySelectorAll('[data-tool]')) b.onclick = () => { MODM.tool = b.dataset.tool; modmCard(); };
  on('[data-mm=undostep]', 'onclick', () => { R.steps.pop(); modmCard(); modmAsk(true); });
  on('[data-mm=clearsteps]', 'onclick', () => { R.steps = []; modmCard(); modmAsk(true); });
  for (const i of box.querySelectorAll('input')) i.addEventListener('keydown', e => e.stopPropagation());
  on('[data-mm=name]', 'oninput', e => { MODM.name = e.target.value.trim(); });
  modfWire(side);
  on('[data-mm=make]', 'onclick', () => modmMake().catch(fail));
  on('[data-mm=place]', 'onclick', () => { if (MODM.made && MODM.made.key) startPlace(MODM.made.key); });
  on('[data-mm=savekind]', 'onclick', () => modmSaveKind().catch(fail));
  for (const img of box.querySelectorAll('img[data-pic]')) modmPic(img, img.dataset.pic);
  box.classList.add('on');
  modmScene();
}

function modmSlider(g, id, label, min, max, step, v, tip){
  return `<label class="gb-row" title="${esc(tip || '')}"><span>${esc(label)}</span><input type="range" min="${min}" max="${max}" step="${step}" value="${v}" data-s="${g}:${id}"><output>${modmNum(v, step)}</output></label>`;
}
function modmNum(v, step){ return step < 1 ? (+v).toFixed(step < 0.1 ? 2 : 1) : String(Math.round(v)); }
function modmShort(p){ return p === 'painted' ? 'painted by Skyforge' : String(p).replace(/^textures\\/i, '').replace(/\.dds$/i, ''); }
function modmMadeNote(m){
  return 'Kept as meshes\\' + m.model + (m.edid ? ', ' + (MODF_KIND_NAME[m.kind] || 'Static') + ' ' + m.edid : '') + (m.again ? ' (made again: what is placed shows the new one)' : '') +
    '. Save copies it beside your plugin.';
}
function modmOpenRecipe(r){
  const src = r.parts ? {parts: r.parts, dirt: r.dirt, steps: r.steps} : {parts: [Object.assign(modmNewPart(r.kind), {params: r.params, textures: r.textures})]};
  if (r.fit) src.fit = r.fit;
  MODM.recipe = modmFill(JSON.parse(JSON.stringify(src)));
  MODM.rkind = ''; MODM.name = r.name; MODM.sel = 0; MODM.orbit.dist = 0;
}

// a texture's small picture (kept once asked)
async function modmPic(img, path){
  if (!path || path === 'painted'){ img.style.display = 'none'; return; }
  if (!(path in MODM.pics)) MODM.pics[path] = get('/api/modelmaker/texpic?path=' + encodeURIComponent(path)).then(d => d.png ? 'data:image/png;base64,' + d.png : '').catch(() => '');
  const url = await MODM.pics[path];
  if (url) img.src = url; else img.style.display = 'none';
}

// Choose…: the game's and the plugin's textures searched by words, with their pictures
function modmChooseTexture(current, painted){
  return new Promise(resolve => {
    const back = document.createElement('div'); back.className = 'dlg-back';
    back.innerHTML = `<div class="dlg mm-tdlg"><div class="dlg-t">Choose a texture</div><div class="dlg-b">` +
      `<div class="filter">${icon('search')}<input class="mm-q" placeholder="Words in its path: thatch, planks, rope, bark…" spellcheck="false"></div>` +
      `<div class="mm-grid"><div class="empty-note">Type to search the textures</div></div>` +
      `<p class="note">The game's textures and your plugin's.${painted ? ' Or the picture Skyforge paints for it.' : ''}</p></div>` +
      `<div class="dlg-f">${painted ? '<button data-x="painted">Painted by Skyforge</button>' : ''}` +
      `<button data-x="pic" title="A .png or .jpg of yours kept as a texture of your plugin's, with a normal map made from it">From a picture…</button>` +
      `<label class="mm-seam" title="Blends the picture's edges so it repeats without a visible join"><input type="checkbox" data-x="seam" checked> Make seamless</label>` +
      `<span class="sp"></span><button data-x="0">Cancel</button></div></div>`;
    document.body.appendChild(back);
    const q = back.querySelector('.mm-q'), grid = back.querySelector('.mm-grid');
    const done = v => { back.remove(); removeEventListener('keydown', key, true); resolve(v); };
    const key = e => { if (e.key === 'Escape'){ e.stopPropagation(); done(null); } };
    addEventListener('keydown', key, true);
    back.querySelector('[data-x="0"]').onclick = () => done(null);
    const pb = back.querySelector('[data-x="painted"]'); if (pb) pb.onclick = () => done('painted');
    back.querySelector('[data-x="pic"]').onclick = async () => { const t = await modiPictureTexture(back.querySelector('[data-x="seam"]').checked); if (t) done(t); };
    let timer = null, seq = 0;
    const search = async () => {
      const words = q.value.trim(), my = ++seq;
      if (!words){ grid.innerHTML = '<div class="empty-note">Type to search the textures</div>'; return; }
      const d = await get('/api/modelmaker/textures?q=' + encodeURIComponent(words)).catch(() => ({textures: []}));
      if (my !== seq) return;
      grid.innerHTML = d.textures.length ? d.textures.map(t => `<div class="mm-ti" data-t="${esc(t)}" title="${esc(t)}"><img alt=""><span>${esc(t.split('\\').pop().replace(/\.dds$/i, ''))}</span><small>${esc(t.split('\\').slice(1, -1).join('\\'))}</small></div>`).join('') +
        (d.textures.length >= 200 ? '<div class="empty-note">The first 200: more words narrow it</div>' : '') : '<div class="empty-note">No texture has all of those words in its path</div>';
      for (const it of grid.querySelectorAll('.mm-ti')) it.onclick = () => done(it.dataset.t);
      // (pictures a few at a time, the first ones first)
      const items = [...grid.querySelectorAll('.mm-ti')];
      for (let i = 0; i < items.length; i += 6){
        if (my !== seq) return;
        await Promise.all(items.slice(i, i + 6).map(it => modmPic(it.querySelector('img'), it.dataset.t)));
      }
    };
    q.oninput = () => { clearTimeout(timer); timer = setTimeout(search, 200); };
    q.addEventListener('keydown', e => e.stopPropagation());
    if (current && current !== 'painted'){ q.value = current.replace(/^textures\\/i, '').split('\\').slice(0, -1).join(' '); search(); }
    setTimeout(() => q.focus(), 0);
  });
}

// (sliders ask once they rest a moment; anything else at once. An older answer arriving late is dropped)
function modmAsk(now){
  clearTimeout(MODM.timer);
  MODM.timer = setTimeout(modmPreview, now ? 0 : 140);
}
async function modmPreview(){
  const seq = ++MODM.seq;
  const info = document.querySelector('#mmk .mm-info');
  if (info) info.classList.add('busy');
  if (MODI.info) return;                  // (an imported model is open: its own preview, modelimport.js)
  const d = await post('/api/modelmaker/preview', MODM.recipe);
  if (seq !== MODM.seq || MODI.info) return;
  if (info) info.classList.remove('busy');
  if (d.error){ if (info) info.innerHTML = `<span class="mm-bad">${esc(d.error)}</span>`; return; }
  MODM.last = d;
  modmScene();
}

// ---------- the view: its own small 3D view (the Render Window's materials, so it looks as it will there) ----------
const MODMV = {ren: null, scene: null, cam: null, model: null, extras: null, boxes: null, cursor: null, cv: null, ray: null};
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
  MODMV.ray = new T.Raycaster();
  MODMV.scene.add(new T.HemisphereLight(0xfff1dd, 0x3a3428, 0.95));
  const sun = new T.DirectionalLight(0xfff4e0, 0.75); sun.position.set(-0.5, -0.8, 1.1); MODMV.scene.add(sun);
  MODMV.cursor = new T.Mesh(new T.RingGeometry(0.92, 1, 40), new T.MeshBasicMaterial({color: 0xffd27a, side: T.DoubleSide, depthTest: false, transparent: true}));
  MODMV.cursor.renderOrder = 10; MODMV.cursor.visible = false;
  MODMV.scene.add(MODMV.cursor);
  let drag = null;
  cv.oncontextmenu = e => e.preventDefault();
  cv.onpointerdown = e => {
    cv.setPointerCapture(e.pointerId);
    const tool = e.button === 2 ? 'orbit' : MODM.tool;
    drag = {tool, x: e.clientX, y: e.clientY, yaw: MODM.orbit.yaw, pitch: MODM.orbit.pitch};
    if (tool === 'move') modmMoveStart(e, drag);
    else if (tool === 'grab') modmGrabStart(e, drag);
    else if (tool !== 'orbit'){ const h = modmHit(e); if (h) drag.points = [h.point.toArray()]; else drag.tool = 'orbit'; }
  };
  cv.onpointermove = e => {
    if (!drag){ modmHover(e); return; }
    if (drag.tool === 'orbit'){
      MODM.orbit.yaw = drag.yaw - (e.clientX - drag.x) * 0.008;
      MODM.orbit.pitch = Math.max(-0.2, Math.min(1.45, drag.pitch + (e.clientY - drag.y) * 0.006));
    } else if (drag.tool === 'move') modmMoveDrag(e, drag);
    else if (drag.tool === 'grab') modmGrabDrag(e, drag);
    else {
      const h = modmHit(e);
      modmHover(e, h);
      if (h){
        const last = drag.points[drag.points.length - 1], p = h.point.toArray();
        if (Math.hypot(p[0] - last[0], p[1] - last[1], p[2] - last[2]) > Math.max(4, MODM.brush.radius / 3) && drag.points.length < 200) drag.points.push(p);
      }
    }
    modmDraw();
  };
  cv.onpointerup = () => {
    const d = drag; drag = null;
    if (!d) return;
    const R = MODM.recipe, r1 = x => Math.round(x * 10) / 10;
    if (d.tool === 'move' && d.moved){ modmCard(); modmAsk(true); }
    else if (d.tool === 'grab' && d.p0 && d.delta && Math.hypot(...d.delta) > 0.5){
      R.steps.push({brush: 'grab', points: [d.p0.map(r1)], radius: MODM.brush.radius, move: d.delta.map(r1)});
      modmCard(); modmAsk(true);
    } else if (d.points && !['orbit', 'move', 'grab'].includes(d.tool)){
      R.steps.push({brush: d.tool, points: d.points.map(p => p.map(r1)), radius: MODM.brush.radius, strength: MODM.brush.strength});
      modmCard(); modmAsk(true);
    }
  };
  cv.onpointerleave = () => { if (MODMV.cursor){ MODMV.cursor.visible = false; modmDraw(); } };
  cv.onwheel = e => { e.preventDefault(); MODM.orbit.dist = Math.max(60, Math.min(20000, MODM.orbit.dist * (e.deltaY > 0 ? 1.12 : 1 / 1.12))); modmDraw(); };
  new ResizeObserver(() => modmDraw()).observe(cv.parentNode);
}

function modmRay(e){
  const r = MODMV.cv.getBoundingClientRect();
  MODMV.ray.setFromCamera({x: (e.clientX - r.left) / r.width * 2 - 1, y: -(e.clientY - r.top) / r.height * 2 + 1}, MODMV.cam);
  return MODMV.ray;
}
function modmHit(e){
  if (!MODMV.model) return null;
  const hits = modmRay(e).intersectObjects(MODMV.model.children.filter(m => !m.userData.hull), false);
  return hits[0] || null;
}
// (the brush's ring on the surface under the pointer)
function modmHover(e, hit){
  const c = MODMV.cursor; if (!c) return;
  const brush = !['orbit', 'move'].includes(MODM.tool);
  const h = brush ? (hit !== undefined ? hit : modmHit(e)) : null;
  c.visible = !!h;
  if (h){
    c.scale.setScalar(Math.max(3, MODM.brush.radius));
    c.position.copy(h.point);
    const n = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : new T.Vector3(0, 0, 1);
    c.lookAt(h.point.clone().add(n));
  }
  if (hit === undefined) modmDraw();
}
// Move part: the part under the pointer is picked; dragged across the ground (Shift: up and down)
function modmPartAt(p){
  const bx = (MODM.last && MODM.last.boxes) || [];
  let best = -1, vol = Infinity;
  bx.forEach((b, i) => {
    if (p.x < b[0] - 2 || p.x > b[3] + 2 || p.y < b[1] - 2 || p.y > b[4] + 2 || p.z < b[2] - 2 || p.z > b[5] + 2) return;
    const v = (b[3] - b[0]) * (b[4] - b[1]) * Math.max(1, b[5] - b[2]);
    if (v < vol){ vol = v; best = i; }
  });
  return best;
}
function modmMoveStart(e, d){
  const h = modmHit(e);
  if (h){ const i = modmPartAt(h.point); if (i >= 0 && i !== MODM.sel){ MODM.sel = i; modmCard(); } }
  const part = modmPart();
  d.at0 = part.at.slice();
  d.plane = new T.Plane(new T.Vector3(0, 0, 1), -(h ? h.point.z : part.at[2]));
  d.start = modmRay(e).ray.intersectPlane(d.plane, new T.Vector3());
  d.y0 = e.clientY;
}
function modmMoveDrag(e, d){
  const part = modmPart();
  if (e.shiftKey){
    part.at[2] = Math.round(d.at0[2] + (d.y0 - e.clientY) * MODM.orbit.dist / 900);
  } else if (d.start){
    const p = modmRay(e).ray.intersectPlane(d.plane, new T.Vector3());
    if (!p) return;
    const snap = v => Math.round(v / 4) * 4;                 // (to 4 units)
    part.at[0] = snap(d.at0[0] + p.x - d.start.x); part.at[1] = snap(d.at0[1] + p.y - d.start.y);
  }
  d.moved = true;
  modmBoxes(d.at0);
}
// Grab: a corner (Radius 0) or a soft patch round it moved in the plane facing the view
function modmGrabStart(e, d){
  const h = modmHit(e);
  if (!h){ d.tool = 'orbit'; return; }
  const pos = h.object.geometry.attributes.position, f = h.face;
  let best = null, bd = Infinity;
  for (const i of [f.a, f.b, f.c]){
    const v = new T.Vector3().fromBufferAttribute(pos, i).applyMatrix4(h.object.matrixWorld);
    const dd = v.distanceTo(h.point);
    if (dd < bd){ bd = dd; best = v; }
  }
  d.p0 = (MODM.brush.radius < 1 ? best : h.point).toArray();
  d.plane = new T.Plane().setFromNormalAndCoplanarPoint(MODMV.cam.getWorldDirection(new T.Vector3()).negate(), new T.Vector3(...d.p0));
  d.start = modmRay(e).ray.intersectPlane(d.plane, new T.Vector3());
  MODMV.cursor.visible = true; MODMV.cursor.position.set(...d.p0); MODMV.cursor.scale.setScalar(Math.max(3, MODM.brush.radius));
}
function modmGrabDrag(e, d){
  if (!d.start) return;
  const p = modmRay(e).ray.intersectPlane(d.plane, new T.Vector3());
  if (!p) return;
  d.delta = [p.x - d.start.x, p.y - d.start.y, p.z - d.start.z];
  MODMV.cursor.position.set(d.p0[0] + d.delta[0], d.p0[1] + d.delta[1], d.p0[2] + d.delta[2]);
}

function modmGeo(s){
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(s.p, 3));
  if (s.uv && s.uv.length === s.p.length / 3 * 2) g.setAttribute('uv', new T.Float32BufferAttribute(s.uv, 2));
  if (s.c && s.c.length === s.p.length) g.setAttribute('color', new T.Float32BufferAttribute(s.c, 3));
  g.setIndex(s.i);
  g.computeVertexNormals();
  g.computeBoundingBox();
  g.computeBoundingSphere();
  return g;
}

// (the chosen part's box when there are several, or while moving; while it's dragged, where it's going)
function modmBoxes(from){
  if (!MODMV.scene) return;
  if (MODMV.boxes){ MODMV.scene.remove(MODMV.boxes); MODMV.boxes = null; }
  const bx = MODM.last && MODM.last.boxes && MODM.last.boxes[MODM.sel];
  if (!bx || MODI.info || MODM.recipe.parts.length < 2 && MODM.tool !== 'move'){ modmDraw(); return; }
  const part = modmPart(), off = from ? [part.at[0] - from[0], part.at[1] - from[1], part.at[2] - from[2]] : [0, 0, 0];
  const b = new T.Box3(new T.Vector3(bx[0] + off[0], bx[1] + off[1], bx[2] + off[2]), new T.Vector3(bx[3] + off[0], bx[4] + off[1], bx[5] + off[2]));
  MODMV.boxes = new T.Box3Helper(b, 0xffd27a);
  MODMV.scene.add(MODMV.boxes);
  modmDraw();
}

function modmScene(){
  if (!MODMV.ren || !MODM.last) return modmDraw();
  const d = MODM.last;
  for (const o of [MODMV.model, MODMV.extras]) if (o){ MODMV.scene.remove(o); o.traverse(x => { if (x.geometry) x.geometry.dispose(); }); }
  MODMV.model = new T.Group();
  const waits = [];
  for (const s of d.shapes){
    const shaded = !!(s.c && s.c.length === s.p.length);
    const m = material(s.tex, s.alpha, s.double, shaded, s.glow);
    if (m.userData && m.userData.ready) waits.push(m.userData.ready);
    MODMV.model.add(new T.Mesh(modmGeo(s), m));
  }
  if (MODM.hull){
    const hm = new T.MeshLambertMaterial({color: 0x7fb0ff, transparent: true, opacity: 0.42, depthWrite: false, side: T.DoubleSide});
    for (const h of d.hulls || []){ const m = new T.Mesh(modmGeo({p: h.p, i: h.i}), hm); m.userData.hull = true; MODMV.model.add(m); }
  }
  MODMV.scene.add(MODMV.model);
  // (the ground or the water, a 64-unit grid on it, and a 128-unit person beside the model)
  const b = d.bounds, cx = (b[0] + b[3]) / 2, cy = (b[1] + b[4]) / 2, span = Math.max(b[3] - b[0], b[4] - b[1], 128);
  const size = Math.ceil((span * 2.2 + 512) / 128) * 128;
  MODMV.extras = new T.Group();
  const water = !MODI.info && MODM.recipe.parts.some(p => p.kind === 'lily_pads');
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
    const w = Math.round(b[3] - b[0]), dd = Math.round(b[4] - b[1]), h = Math.round(b[5] - b[2]), st = MODI.info ? 0 : MODM.recipe.steps.length;
    info.innerHTML = (d.before ? `${d.before.toLocaleString()} → ` : '') + `<b>${d.tris.toLocaleString()}</b> triangles · ${w} × ${dd} × ${h} units · ` +
      (d.solids ? `collision: ${d.solids} solid${d.solids === 1 ? '' : 's'}` : 'no collision (walked through)') +
      (st ? ` · ${st} sculpting stroke${st === 1 ? '' : 's'}` : '') +
      (d.look ? `<div class="mi-look">Look: ${esc(d.look)} · normal map ${esc(d.normal)}</div>` : '') +
      (d.check && d.check.length ? `<div class="mm-bad">${d.check.map(esc).join('<br>')}</div>` : '') +
      (d.missing && d.missing.length ? `<div class="mm-bad">Not in the game or your plugin: ${d.missing.map(esc).join(', ')}</div>` : '');
  }
  modmBoxes();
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
  const d = await busy('Making ' + MODM.name, () => post('/api/modelmaker/make', Object.assign({}, MODM.recipe, {name: MODM.name, record: MODM.record, record_kind: MODM.rkind || null})));
  if (!d || d.error) return fail(d && d.error || 'Not made');
  if (d.edits) showEdits(d.edits);
  MODM.made = d;
  toast('Made ' + MODM.name + ': ' + d.tris.toLocaleString() + ' triangles' + (d.key ? ', ' + (MODF_KIND_NAME[d.kind] || 'record') + ' ' + (d.edid || '') : '') + '. Save copies it beside your plugin.', 'ok');
  const k = await get('/api/modelmaker/kinds').catch(() => null);
  if (k) MODM.recipes = k.recipes;
  modmCard();
}

async function modmSaveKind(){
  const label = ((await askText('Keep as a kind of your own', 'Name', MODM.name || '', 'These parts, to start from again in any plugin')) || '').trim();
  if (!label) return;
  const d = await post('/api/modelmaker/kind/save', {label, recipe: MODM.recipe});
  if (d.error) return fail(d.error);
  MODM.own = d.own;
  toast('Kept "' + label + '": Start from lists it', 'ok');
  modmCard();
}

async function modmOpen(){
  if (!MODM.kinds.length){
    const d = await get('/api/modelmaker/kinds');
    MODM.kinds = d.kinds; MODM.recipes = d.recipes; MODM.own = d.own || []; MODM.brushes = d.brushes || [];
    modmStart(MODM.kinds[0].id);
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
  css.textContent = `#mmk{position:fixed;left:max(10px,min(250px,calc(100vw - 990px)));top:52px;width:min(970px,calc(100vw - 20px));height:min(720px,calc(100vh - 90px));display:none;flex-direction:column;gap:7px;z-index:7;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:var(--shadow);font-size:12.5px}
  #mmk.on{display:flex}#mmk .gb-h{display:flex;align-items:center;gap:7px}#mmk .gb-h .ico{color:var(--accent)}#mmk .sp{flex:1}
  #mmk .mm-body{flex:1;display:flex;gap:10px;min-height:0}
  #mmk .mm-side{width:320px;flex:none;overflow:auto;display:flex;flex-direction:column;gap:6px;padding-right:4px}#mmk .mm-side>*{flex:none}
  #mmk .mm-h{margin-top:8px;font-weight:600;color:var(--text);border-top:1px solid var(--line);padding-top:6px}#mmk .mm-h small{font-weight:400;color:var(--muted)}
  #mmk .gb-row{display:flex;align-items:center;gap:7px;color:var(--muted)}#mmk .gb-row>span{width:78px;flex:none}
  #mmk .gb-row input[type=range]{flex:1;min-width:0}#mmk .gb-row output{width:40px;text-align:right;font-variant-numeric:tabular-nums}
  #mmk .gb-row select,#mmk .gb-row input.mono{flex:1;min-width:0}
  #mmk .mm-row{display:flex;gap:5px;align-items:center}#mmk .mm-row select{flex:1;min-width:0}#mmk .mm-row button{padding:3px 8px}
  #mmk .mm-parts{display:flex;flex-direction:column;gap:2px;max-height:110px;overflow:auto}
  #mmk .mm-part{padding:3px 8px;border-radius:5px;cursor:pointer;color:var(--muted);border:1px solid transparent}
  #mmk .mm-part:hover{background:var(--hover)}#mmk .mm-part.on{border-color:var(--accent);color:var(--text);background:var(--hover)}
  #mmk .mm-at{display:grid;grid-template-columns:repeat(3,1fr);gap:4px}#mmk .mm-at label{display:flex;gap:4px;align-items:center;color:var(--muted)}
  #mmk .mm-at input{width:100%;min-width:0}#mmk .mm-at button{padding:2px 4px;font-size:11.5px}
  #mmk .mm-tex{display:flex;flex-direction:column;gap:3px}#mmk .mm-tex-h{display:flex;align-items:center;gap:6px;color:var(--muted)}
  #mmk .mm-tex-h>span{width:78px;flex:none}#mmk .mm-tex-h code{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px}
  #mmk .mm-pic{width:26px;height:26px;border-radius:3px;object-fit:cover;flex:none;background:#222}#mmk .mm-tex-h button{padding:2px 7px;font-size:11.5px}
  #mmk .mm-tools{display:grid;grid-template-columns:repeat(3,1fr);gap:3px}#mmk .mm-tools button{padding:3px 0;font-size:12px}
  #mmk .mm-tools button.on{border-color:var(--accent);color:var(--accent);background:var(--hover)}
  #mmk .mm-chk span{width:auto}#mmk .note{margin:0}
  #mmk .mm-acts{display:flex;gap:6px}#mmk .mm-acts button{flex:1}
  #mmk .mm-view{flex:1;position:relative;min-width:0;border-radius:6px;overflow:hidden;background:#7d8a86}
  #mmk .mm-view canvas{position:absolute;inset:0;display:block;cursor:crosshair}
  #mmk .mm-info{position:absolute;left:8px;top:8px;right:120px;padding:4px 8px;border-radius:5px;background:rgba(20,18,16,.72);color:#eee;pointer-events:none}
  #mmk .mm-info.busy{opacity:.6}#mmk .mm-bad{color:#ffb38a}
  #mmk .mm-hull{position:absolute;right:8px;top:8px;padding:3px 8px;border-radius:5px;background:rgba(20,18,16,.72);color:#eee}
  #mmk .mm-tip{position:absolute;left:8px;bottom:4px;right:8px;margin:0;color:rgba(255,255,255,.85);text-shadow:0 1px 2px #000;pointer-events:none}
  .mm-tdlg{width:min(760px,94vw)}.mm-tdlg .mm-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(112px,1fr));gap:8px;max-height:52vh;overflow:auto;margin-top:8px}
  .mm-tdlg .mm-ti{display:flex;flex-direction:column;gap:3px;cursor:pointer;padding:4px;border-radius:6px;border:1px solid transparent}
  .mm-tdlg .mm-ti:hover{border-color:var(--accent);background:var(--hover)}.mm-tdlg .mm-ti img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:4px;background:#222}
  .mm-tdlg .mm-ti span,.mm-tdlg .mm-ti small{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.mm-tdlg .mm-ti span{font-size:11.5px}.mm-tdlg .mm-ti small{font-size:10px;color:var(--muted)}
  .mm-tdlg .dlg-f{display:flex;gap:6px;align-items:center}.mm-tdlg .sp{flex:1}.mm-tdlg .mm-seam{display:flex;gap:4px;align-items:center;color:var(--muted)}
  #mmk .mi-look{color:#d8d0c0;font-size:11.5px}`;
  document.head.appendChild(css);
})();
