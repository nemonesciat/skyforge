// ---------- Model Maker › Import…: a model made elsewhere (.glb / .gltf from an AI tool or Blender, or a .nif) made game-ready ----------
// (10 Dec 2026: sentence -> picture -> 3D -> placed prop. modelimport.py cleans it, stands it up at a size, reduces it
// to a triangle budget, gives it its look (its own pictures, or one painted for it with its carving baked into a normal
// map) and collision, then writes it with nifmake as Model Maker's own are.) The settings take the place of Model
// Maker's side while a model is open; the view, its collision switch and Make work the same.
const MODI = {info: null, opts: null, picName: '', seq: 0, waiting: false, made: null, settings: null};

function modiOptsFor(info, settings){
  const s = Object.assign({}, info.suggest, settings || {});
  if (!('texture' in s)) s.texture = info.own_look ? 'own' : '';
  if (s.seamless == null) s.seamless = true;
  if (s.turn == null) s.turn = 0;
  return s;
}

// (a .glb, .gltf with its .bin and pictures, or .nif, from the PC's file picker)
function modiPick(){
  return new Promise(resolve => {
    const inp = document.createElement('input');
    inp.type = 'file'; inp.multiple = true; inp.accept = '.glb,.gltf,.bin,.png,.jpg,.jpeg,.nif';
    inp.onchange = async () => {
      const files = [...inp.files];
      const main = files.filter(f => /\.(glb|gltf|nif)$/i.test(f.name));
      if (main.length !== 1){ toast(main.length ? 'Choose one model at a time (a .gltf with its .bin and pictures)' : 'Choose a .glb, .gltf or .nif', 'err'); return resolve(null); }
      const b64 = f => new Promise(ok => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(',')[1] || ''); rd.readAsDataURL(f); });
      const side = files.filter(f => f !== main[0]);
      const d = await busy('Reading ' + main[0].name, async () => post('/api/modelimport/open', {name: main[0].name, data: await b64(main[0]),
        files: await Promise.all(side.map(async f => ({name: f.name, data: await b64(f)})))})).catch(e => ({error: e.message}));
      if (!d || d.error){ fail(d && d.error || 'Not read'); return resolve(null); }
      resolve(d);
    };
    inp.click();
  });
}

async function modiImport(){
  if (!MODM.open) await modmOpen();
  const d = await modiPick();
  if (!d) return;
  modiStart(d);
}
function modiStart(d){
  MODI.info = d; MODI.opts = modiOptsFor(d, d.settings); MODI.made = null; MODM.rkind = ''; MODF.tool = '';
  MODI.picName = MODI.opts.picture ? 'its picture' : '';
  MODM.name = d.made || (d.name.replace(/\.[^.]+$/, '').replace(/[^A-Za-z0-9_]/g, '').replace(/^[^A-Za-z]+/, '') || 'Model').slice(0, 40);
  MODM.last = null; MODM.orbit.dist = 0;
  modiClear();
  modmCard();
  modiAsk();
}
// (the model drawn before is taken out of the view while the new one is got ready)
function modiClear(){
  for (const k of ['model', 'extras']) if (MODMV[k]){ MODMV.scene.remove(MODMV[k]); MODMV[k] = null; }
  modmDraw();
}
function modiClose(){ MODI.info = null; MODM.last = null; MODM.orbit.dist = 0; modiClear(); modmCard(); modmAsk(true); }

// the side while a model is open: Size, Triangles, Look, Collision, Keep it
function modiSide(side){
  const I = MODI.info, O = MODI.opts, S = MODI.settings || {budgets: [], materials: ['stone'], most: 20000};
  const slider = (id, label, min, max, step, v, tip, unit) => `<label class="gb-row" title="${esc(tip)}"><span>${esc(label)}</span>` +
    `<input type="range" min="${min}" max="${max}" step="${step}" value="${v}" data-mi="${id}"><output>${esc(String(v))}${unit || ''}</output></label>`;
  const what = `${(+I.tris).toLocaleString()} triangles · ${I.pieces == null ? '' : I.pieces + (I.pieces === 1 ? ' piece · ' : ' pieces · ')}` +
    (I.own_look ? 'its own pictures' : I.uv ? 'no picture of its own' : 'shape only');
  const presets = S.budgets.map(([l, n]) => `<option value="${n}"${+O.budget === n ? ' selected' : ''}>${esc(l)}: ${n.toLocaleString()}</option>`).join('');
  const own = O.texture === 'own';
  const texLabel = own ? 'its own pictures' : O.picture ? (MODI.picName || 'a picture') : O.texture ? modmShort(O.texture) : 'its plain colour';
  side.innerHTML =
    `<div class="mm-row"><b class="mi-name" title="${esc(I.name)}">${esc(I.name)}</b><button data-mi="back" title="Close the model and go back to Model Maker's own kinds">Back</button></div>` +
    `<p class="note">${esc(what)}</p>` +
    `<div class="mm-h">Size</div>` +
    slider('height', 'Height', 8, 1024, 1, Math.round(O.height), 'How tall it stands, in game units: a person is about 128, a door 128 wide', '') +
    `<label class="gb-row" title="Which way it faces: turned anticlockwise seen from above"><span>Turn</span><select data-mi="turn">` +
    [0, 90, 180, 270].map(a => `<option value="${a}"${+O.turn === a ? ' selected' : ''}>${a}°</option>`).join('') + `</select></label>` +
    `<div class="mm-h">Triangles</div>` +
    `<label class="gb-row" title="How many triangles it keeps: fewer draw faster, more keep its shape"><span>Budget</span><select data-mi="preset"><option value="">Your own</option>${presets}</select></label>` +
    slider('budget', 'Triangles', 300, S.most, 100, O.budget, 'How many triangles it keeps (Reduce: the least noticed ones go first)') +
    slider('thin', 'Stray bits', 0, 5, 0.5, O.thin, 'Takes off loose crumbs and parts thinner than this share of its size (an AI model\'s frame or sheet); 0 keeps everything', '%') +
    `<div class="mm-h">Look</div>` +
    `<div class="mm-tex"><div class="mm-tex-h"><span>Texture</span><img class="mm-pic" data-pic="${esc(own || O.picture ? '' : O.texture || '')}" alt="">` +
    `<code title="${esc(texLabel)}">${esc(texLabel)}</code><button data-mi="choose" title="Choose a texture the game or your plugin has, laid on round the model">Choose…</button>` +
    `<button data-mi="picture" title="A .png or .jpg of your own, laid on round the model">Picture…</button></div></div>` +
    (I.own_look ? `<label class="gb-row mm-chk" title="Keep the pictures the model came with"><input type="checkbox" data-mi="own"${own ? ' checked' : ''}><span>Its own pictures</span></label>` : '') +
    (own ? '' : slider('tex_units', 'Repeat', 16, 512, 8, O.tex_units, 'Units one repeat of the texture covers: bigger, fewer repeats', '') +
      (O.picture || O.texture ? slider('tex_strength', 'Strength', 0, 1, 0.1, O.tex_strength == null ? 1 : O.tex_strength,
        'How strongly the texture\'s own pattern shows: lower it when bricks or cobbles hide the carving', '') : '') +
      slider('crevices', 'Crevices', 0, 1, 0.1, O.crevices == null ? 0.8 : O.crevices, 'How much darker grooves and hollows of the carving are painted (0: not at all)', '') +
      (O.picture ? `<label class="gb-row mm-chk" title="Blends the picture's edges so it repeats without a visible join"><input type="checkbox" data-mi="seamless"${O.seamless ? ' checked' : ''}><span>Make seamless</span></label>` : '') +
      `<label class="gb-row" title="Pixels across its own picture (and its normal map, where its carving is kept)"><span>Picture size</span><select data-mi="size">` +
      [512, 1024, 2048].map(n => `<option value="${n}"${+O.size === n ? ' selected' : ''}>${n}</option>`).join('') + `</select></label>`) +
    `<div class="mm-h">Collision</div>` +
    slider('hulls', 'Solids', 0, 6, 1, O.hulls, 'Convex solids round it, along its longest side (0: walked through)') +
    `<label class="gb-row" title="What it sounds like when hit or walked on"><span>Material</span><select data-mi="material">` +
    S.materials.map(m => `<option${m === O.material ? ' selected' : ''}>${esc(m)}</option>`).join('') + `</select></label>` +
    `<div class="mf-box">${modfHtml()}</div>` +
    `<div class="mm-h">Keep it</div>` +
    `<label class="gb-row"><span>Name</span><input class="mono" spellcheck="false" data-mm="name" value="${esc(MODM.name)}" placeholder="MarshTotem01"></label>` +
    `<div class="mf-rec">${modfRecordHtml()}</div>` +
    `<div class="mm-acts"><button class="primary" data-mi="make" title="Keep the mesh and its pictures with your plugin (Save copies them beside it): one Undo">Make it</button>` +
    `<button data-mi="place"${MODI.made && MODI.made.key ? '' : ' disabled'} title="Place the model you made in the open place">Place it</button></div>` +
    `<p class="note mm-made">${MODI.made ? esc(modiMadeNote(MODI.made)) : ''}</p>`;
  const on = (sel, ev, fn) => { const el = side.querySelector(sel); if (el) el[ev] = fn; };
  for (const i of side.querySelectorAll('input[type=range][data-mi]')){
    i.oninput = () => { i.nextElementSibling.textContent = i.value + (i.dataset.mi === 'thin' ? '%' : ''); };
    i.onchange = () => { O[i.dataset.mi] = +i.value; if (i.dataset.mi === 'budget'){ const p = side.querySelector('[data-mi=preset]'); p.value = S.budgets.some(b => b[1] === +i.value) ? i.value : ''; } modiAsk(); };
  }
  on('[data-mi=preset]', 'onchange', e => { if (e.target.value){ O.budget = +e.target.value; modmCard(); modiAsk(); } });
  on('[data-mi=turn]', 'onchange', e => { O.turn = +e.target.value; modiAsk(); });
  on('[data-mi=size]', 'onchange', e => { O.size = +e.target.value; });
  on('[data-mi=material]', 'onchange', e => { O.material = e.target.value; modiAsk(); });
  on('[data-mi=own]', 'onchange', e => { O.texture = e.target.checked ? 'own' : ''; delete O.picture; modmCard(); modiAsk(); });
  on('[data-mi=seamless]', 'onchange', e => { O.seamless = e.target.checked; modiAsk(); });
  on('[data-mi=choose]', 'onclick', async () => {
    const got = await modmChooseTexture(own || O.picture ? '' : O.texture, false);
    if (got){ O.texture = got; delete O.picture; MODI.picName = ''; modmCard(); modiAsk(); }
  });
  on('[data-mi=picture]', 'onclick', async () => {
    const f = await modiFile('.png,.jpg,.jpeg');
    if (!f) return;
    O.picture = f.data; O.texture = ''; MODI.picName = f.name; modmCard(); modiAsk();
  });
  on('[data-mi=back]', 'onclick', modiClose);
  on('[data-mm=name]', 'oninput', e => { MODM.name = e.target.value.trim(); });
  modfWire(side);
  on('[data-mi=make]', 'onclick', () => modiMake().catch(fail));
  on('[data-mi=place]', 'onclick', () => { if (MODI.made && MODI.made.key) startPlace(MODI.made.key); });
  for (const i of side.querySelectorAll('input')) i.addEventListener('keydown', e => e.stopPropagation());
  for (const img of side.querySelectorAll('img[data-pic]')) modmPic(img, img.dataset.pic);
  for (const b of side.querySelectorAll('[data-mi=make],[data-mi=place]')) if (MODI.waiting) b.disabled = true;
}

function modiMadeNote(m){
  return `Kept as meshes\\${m.model}${m.edid ? ', ' + (MODF_KIND_NAME[m.kind] || 'Static') + ' ' + m.edid : ''}: ${m.before.toLocaleString()} → ${m.tris.toLocaleString()} triangles` +
    (m.again ? ' (made again: what is placed shows the new one)' : '') + '. Save copies it beside your plugin.';
}

function modiFile(accept){
  return new Promise(resolve => {
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = accept;
    inp.onchange = () => {
      const f = inp.files[0]; if (!f) return resolve(null);
      const rd = new FileReader();
      rd.onload = () => resolve({name: f.name, data: String(rd.result).split(',')[1] || ''});
      rd.readAsDataURL(f);
    };
    inp.click();
  });
}

// (a job on the server: asked, then followed until it ends; the line over the view says what it's doing)
async function modiJob(path, body, label){
  let d = await post(path, body);
  if (d.error) throw new Error(d.error);
  const info = document.querySelector('#mmk .mm-info');
  while (d.state === 'working' || d.queued){
    if (info){
      info.classList.add('busy');
      info.innerHTML = `${esc(d.what || label)}${d.share != null ? ' · ' + Math.round(d.share * 100) + '%' : ''}` +
        `<div class="mi-bar"><i style="width:${d.share != null ? Math.round(d.share * 100) : 8}%"></i></div>`;
    }
    await new Promise(r => setTimeout(r, 300));
    d = await get('/api/modelimport/job');
  }
  if (info) info.classList.remove('busy');
  if (d.state === 'error') throw new Error(d.error);
  return d;
}

function modiAsk(){
  clearTimeout(MODI.timer);
  MODI.timer = setTimeout(modiPreview, 60);
}
async function modiPreview(){
  if (!MODI.info) return;
  const seq = ++MODI.seq;
  MODI.waiting = true;
  try {
    const d = await modiJob('/api/modelimport/preview', Object.assign({token: MODI.info.token}, MODI.opts), 'Getting it ready');
    if (seq !== MODI.seq || !MODI.info) return;
    if (d.kind !== 'preview') return;
    MODM.last = d.got;
    modmScene();
  } catch (e){
    const info = document.querySelector('#mmk .mm-info');
    if (info && seq === MODI.seq) info.innerHTML = `<span class="mm-bad">${esc(e.message)}</span>`;
  } finally {
    if (seq === MODI.seq){ MODI.waiting = false; const s = document.querySelector('#mmk .mm-side'); if (s) for (const b of s.querySelectorAll('[data-mi=make]')) b.disabled = false; }
  }
}

async function modiMake(){
  if (!MODM.name || !/^[A-Za-z][A-Za-z0-9_]{0,59}$/.test(MODM.name)) return toast('Name it first: letters and digits, starting with a letter (MarshTotem01)', 'err');
  const btn = document.querySelector('#mmk [data-mi=make]');
  await pressing(btn, async () => {
    const d = await busy('Making ' + MODM.name, () => modiJob('/api/modelimport/make',
      Object.assign({token: MODI.info.token, name: MODM.name, record: MODM.record, record_kind: MODM.rkind || null}, MODI.opts), 'Making it'));
    const m = d.got;
    if (m.edits) showEdits(m.edits);
    MODI.made = m;
    toast(`Made ${MODM.name}: ${m.tris.toLocaleString()} triangles${m.key ? ', ' + (MODF_KIND_NAME[m.kind] || 'Static') + ' ' + (m.edid || '') : ''}. Save copies it beside your plugin.`, 'ok');
    const k = await get('/api/modelmaker/kinds').catch(() => null);
    if (k) MODM.recipes = k.recipes;
  }).catch(e => fail(e.message));
  modmCard();
}

// (Made here: an imported one opens here again, from the file kept beside its recipe)
async function modiReopen(r){
  const d = await busy('Opening ' + r.name, () => post('/api/modelimport/reopen', {name: r.name}));
  if (!d || d.error) return fail(d && d.error || 'Not opened');
  modiStart(d);
}

// The texture chooser's "From a picture…": a .png or .jpg kept as a texture of the plugin's (made seamless if asked)
// with a normal map made from it (its brightness as height)
async function modiPictureTexture(seamless){
  const f = await modiFile('.png,.jpg,.jpeg');
  if (!f) return null;
  const name = f.name.replace(/\.[^.]+$/, '');
  try {
    const d = await busy('Importing ' + f.name, () => modiJob('/api/modelimport/texture', {name, data: f.data, seamless, normal: true}, 'Making its textures'));
    if (d.got.edits) showEdits(d.got.edits);
    toast(`Kept ${d.got.texture}${d.got.normal ? ' and its normal map' : ''}`, 'ok');
    return d.got.texture;
  } catch (e){ fail(e.message); return null; }
}

(() => {
  const tools = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (tools) tools.push({label: 'Import a model…', run: () => modiImport().catch(fail)});
  get('/api/modelimport/settings').then(s => { MODI.settings = s; }).catch(() => {});
  const css = document.createElement('style');
  css.textContent = `#mmk .mi-name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #mmk .mi-bar{height:3px;margin-top:4px;background:rgba(255,255,255,.18);border-radius:2px;overflow:hidden}#mmk .mi-bar i{display:block;height:100%;background:var(--accent)}
  #mmk .gb-row select{min-width:0}`;
  document.head.appendChild(css);
})();
