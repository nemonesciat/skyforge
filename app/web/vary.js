// ---------- Tools › Vary…: families of variants of a model (varyserve.py, vary.py) ----------
// (the owner, 6 Dec 2026: "randomly transform plants and trees to make them vary organically", then "when we make the
// human tool make sure Vary makes sense ... find, choose, delete them easily, slide and preview them, change specific
// things about a variant". Built after making a swamp world's families by hand: docs/vary.md says what that taught.)
// A record's model is shown as a grid of tiles, each the model reshaped from its own seed, all from the same camera
// beside a 128-unit person, turning together; sliders set the most of each change (a seed picks how much and which
// way); each tile can be rerolled, locked, opened big with changes of its own, ticked to keep. Keep makes the ticked
// ones (meshes, records, the family's recipe: one Undo). Families lists what was kept: how often each is placed, the
// base changed since (Remake), a sibling taken out (its placements given to another).
const VARY = {open: false, tab: 'make', src: null, amounts: {}, preset: '', tiles: [], count: 6, family: '', big: -1,
              ghost: false, spin: true, yaw: -0.9, seq: 0, timer: null, fams: [], nextSeed: 1, base: null};
const VARY_AMTS = [
  ['bend', 'Bend', 'The top moves sideways (a share of the height): a stem leaning to the light'],
  ['twist', 'Twist', 'Degrees the top turns round the upright (a spiralled, gnarled trunk)'],
  ['wave', 'Sway', 'A sine sway up the model, its foot still (a snaking trunk or stalk)'],
  ['taper', 'Taper', 'The top this much wider (+) or narrower (−) than now'],
  ['lean', 'Lean', 'Degrees the whole model tips over round its foot'],
  ['noise', 'Lumps', 'Smooth lumps in every direction (a share of its size): gnarled, weathered']];
const VARY_KINDS = {tree: 'Tree', plant: 'Plant', grass: 'Grass', tall: 'Tall plant (bamboo, reeds)', rock: 'Rock', piece: 'Building piece (stretch)'};
// (stretch: exact, not picked by the seed; 1 = as it is)
const VARY_STRETCH = [['sx', 'Stretch X', 'Times as long along its own X'], ['sy', 'Stretch Y', 'Times as long along its own Y'], ['sz', 'Stretch Z', 'Times as tall']];

function varyStyle(){
  if ($('vary-css')) return;
  const st = document.createElement('style'); st.id = 'vary-css';
  st.textContent = `#vary{position:fixed;left:max(10px,min(250px,calc(100vw - 1050px)));top:52px;width:min(1030px,calc(100vw - 20px));height:min(720px,calc(100vh - 90px));display:flex;flex-direction:column;gap:6px;z-index:7;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:var(--shadow);font-size:12.5px}
#vary .gb-h{display:flex;align-items:center;gap:7px}#vary .gb-h .ico{color:var(--accent)}#vary .sp{flex:1}
#vary .gb-row{display:flex;align-items:center;gap:7px;color:var(--muted);margin:4px 0}#vary .gb-row>span{width:62px;flex:none}
#vary .gb-row select{flex:1;min-width:0}
#vary .vy-empty{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--muted);text-align:center;padding:20px}
#vary .vy-body{flex:1;display:flex;min-height:0}
#vary .vy-side{width:280px;flex:none;overflow:auto;padding:0 10px 0 0;border-right:1px solid var(--line)}
#vary .vy-main{flex:1;display:flex;flex-direction:column;min-width:0}
#vary .vy-tabs{display:flex;gap:4px;padding:4px 8px}
#vary .vy-tabs button.on{background:var(--acc,#4a6);color:#fff}
#vary .vy-grid{flex:1;position:relative;min-height:0}
#vary .vy-grid canvas{position:absolute;inset:0;width:100%;height:100%}
#vary .vy-tile{position:absolute;box-sizing:border-box;border:1px solid rgba(255,255,255,.08);pointer-events:none}
#vary .vy-tile.off{opacity:.55}
#vary .vy-tile .vy-bar{position:absolute;left:0;right:0;bottom:0;display:flex;gap:4px;align-items:center;padding:3px 5px;background:rgba(0,0,0,.45);font-size:11px;pointer-events:auto}
#vary .vy-tile .vy-bar .sp{flex:1}
#vary .vy-tile .vy-top{position:absolute;left:4px;top:3px;font-size:11px;text-shadow:0 1px 2px #000}
#vary .vy-badge{display:inline-block;padding:0 5px;border-radius:7px;font-size:10px}
#vary .vy-badge.ok{background:#2d5a36}#vary .vy-badge.warn{background:#7a5a1c}#vary .vy-badge.bad{background:#7a2c24}
#vary .vy-foot{display:flex;gap:8px;align-items:center;padding:6px 10px;border-top:1px solid var(--line,#333)}
#vary .vy-foot .sp{flex:1}
#vary label.vy-s{display:grid;grid-template-columns:62px 1fr 48px;gap:6px;align-items:center;margin:3px 0}
#vary label.vy-s input[type=number]{width:48px}
#vary .vy-note{font-size:11px;opacity:.8;margin:6px 0}
#vary .vy-fam{border:1px solid var(--line,#333);border-radius:6px;margin:8px;padding:6px 8px}
#vary .vy-fam table{width:100%;border-collapse:collapse;font-size:12px}
#vary .vy-fam td{padding:2px 6px;border-top:1px solid rgba(255,255,255,.06)}
#vary .vy-fam a{color:var(--accent);text-decoration:none}#vary .vy-fam a:hover{text-decoration:underline}
#vary .vy-list{flex:1;overflow:auto}
#vary .ico.vy-dim{opacity:.35}`;
  document.head.appendChild(st);
}

async function varyOpen(key){
  if (!S.state || !(S.state.active || S.state.newName)){ /* (a plugin to keep variants in is checked at Keep) */ }
  varyStyle();
  VARY.open = true;
  varyCard();
  if (key) await varySource(key);
  varyFamilies();
}
function varyClose(){
  VARY.open = false;
  if (VARYV.ren){ VARYV.ren.dispose(); VARYV.ren = null; VARYV.cv = null; }
  const box = $('vary'); if (box) box.remove();
}

async function varySource(key){
  const d = await get('/api/vary/source?key=' + encodeURIComponent(key));
  if (d.error) return fail(d.error);
  VARY.src = d; VARY.preset = d.kind; VARY.amounts = Object.assign({}, d.preset); VARY.big = -1;
  VARY.family = d.family || (d.edid || 'Variant').replace(/\d+$/, '').replace(/^[^A-Za-z]+/, '') || 'Variant';
  VARY.nextSeed = 1;
  if (d.kind === 'piece') VARY.count = 1;      // (a stretch alone gives one shape: one tile)
  VARY.tiles = [];
  for (let i = 0; i < VARY.count; i++) VARY.tiles.push(varyNewTile());
  VARY.base = await model('meshes\\' + d.model).catch(() => []);
  varyCard(); varyAsk(true);
}
function varyNewTile(){ return {seed: VARY.nextSeed++, locked: false, keep: true, over: {}, info: null, parts: null, seq: 0}; }
function varyAmountsOf(t){ return Object.assign({}, VARY.amounts, t.over || {}); }

function varyCard(){
  let box = $('vary');
  if (!box){ box = document.createElement('div'); box.id = 'vary'; document.body.appendChild(box); }
  if (!CARDWIN.vary) cardWindow(box, 'vary', 'Vary', 'layers', varyClose);
  const s = VARY.src;
  const tabs = `<div class="vy-tabs"><button data-vt="make" class="${VARY.tab === 'make' ? 'on' : ''}">Make variants</button>` +
    `<button data-vt="families" class="${VARY.tab === 'families' ? 'on' : ''}">Families${VARY.fams.length ? ' (' + VARY.fams.length + ')' : ''}</button></div>`;
  const head = `<div class="gb-h">${icon('layers')}<b>Vary</b><span class="note">${s ? esc(s.edid || s.key) : 'families of variants'}</span><span class="sp"></span>${cardDockBtn('vary')}<button class="ib" data-v="close" title="Close">${icon('x')}</button></div>`;
  if (VARY.tab === 'families'){ box.innerHTML = head + tabs + `<div class="vy-list">${varyFamiliesHtml()}</div>`; varyWire(box); return; }
  const badge = c => s && s.kind === 'piece' ? `<span class="vy-badge ok" title="Stretched, its collision is made again as boxes">collision remade</span>` : c === 'bends' ? `<span class="vy-badge ok" title="Its convex solids bend with it">collision bends</span>` :
    c === 'held' ? `<span class="vy-badge warn" title="Havok's compressed mesh: kept as it is, the model's foot held still">collision held</span>` :
    `<span class="vy-badge ok">no collision</span>`;
  const t = VARY.big >= 0 ? VARY.tiles[VARY.big] : null;
  const amts = t ? varyAmountsOf(t) : VARY.amounts;
  const lim = (s && s.limits) || {};
  const slider = ([id, label, tip]) => {
    const [lo, hi] = lim[id] || [0, 1], v = amts[id] ?? (id[0] === 's' && id.length === 2 ? 1 : 0), step = hi > 10 ? 1 : 0.01, own = t && t.over && id in t.over;
    return `<label class="vy-s" title="${esc(tip)}"><span>${label}${own ? ' •' : ''}</span><input type="range" min="${lo}" max="${hi}" step="${step}" value="${v}" data-amt="${id}">` +
      `<input type="number" min="${lo}" max="${hi}" step="${step}" value="${+(+v).toFixed(3)}" data-amtn="${id}"></label>`;
  };
  const side = !s ? `<p class="vy-note">Choose what to vary: a plant, a tree or another model's record.</p>` +
      `<button data-v="pick">${icon('search')}Choose a record…</button> <button data-v="sel" ${selThingsNow().length ? '' : 'disabled'}>${icon('cube')}The selected thing</button>` :
    `<div><b>${esc(s.edid || s.key)}</b> <span class="note">${esc(s.type || '')}</span></div>` +
    `<div class="vy-note mono">${esc(s.model)}</div>` +
    `<div class="vy-note">${s.size.map(v => Math.round(v)).join(' × ')} units · ${s.tris.toLocaleString()} triangles ${badge(s.collision)}</div>` +
    s.notes.map(n => `<p class="vy-note">${icon(s.collision === 'held' ? 'warn' : 'info')} ${esc(n)}</p>`).join('') +
    `<div style="margin:6px 0"><button data-v="pick">${icon('search')}Another…</button></div>` +
    (t ? `<p class="vy-note"><b>Variant ${VARY.big + 1}</b> (seed ${t.seed}): the sliders now change only this one (• marks its own). <button data-v="own-clear">Back to the family's</button></p>`
      : `<label class="gb-row"><span>Preset</span><select data-v="preset">${Object.entries(VARY_KINDS).map(([k, l]) => `<option value="${k}"${k === VARY.preset ? ' selected' : ''}>${l}</option>`).join('')}</select></label>`) +
    VARY_AMTS.map(slider).join('') +
    `<p class="vy-note">Each slider is the most: a seed picks half to all of it, and which way.</p>` +
    VARY_STRETCH.map(slider).join('') +
    `<p class="vy-note">Stretch is exact. Compressed collision is made again as boxes.</p>` +
    (t ? '' : `<label class="gb-row"><span>Tiles</span><select data-v="count">${[4, 6, 8, 12].map(n => `<option${n === VARY.count ? ' selected' : ''}>${n}</option>`).join('')}</select></label>`) +
    `<label class="gb-row"><input type="checkbox" data-v="spin"${VARY.spin ? ' checked' : ''}> Turn them</label>` +
    `<label class="gb-row"><input type="checkbox" data-v="ghost"${VARY.ghost ? ' checked' : ''}> Show the original over each</label>`;
  const kept = VARY.tiles.filter(x => x.keep && x.info);
  const kb = kept.reduce((a, x) => a + (x.info.bytes || 0), 0), tris = kept.reduce((a, x) => a + (x.info.tris || 0), 0);
  const foot = s ? `<div class="vy-foot"><label>Family <input data-v="family" value="${esc(VARY.family)}" size="16" spellcheck="false" title="Its members are named after it: ${esc(VARY.family)}01, 02…"></label>` +
    `<span class="note">${kept.length} ticked · ${(kb / 1048576).toFixed(2)} MB · ${tris.toLocaleString()} triangles · ${kept.length} record${kept.length === 1 ? '' : 's'}</span><span class="sp"></span>` +
    (t ? `<button data-v="back">${icon('grid')}All tiles</button>` : `<button data-v="reroll" title="New seeds for the tiles not locked">${icon('refresh')}Reroll</button>`) +
    `<button class="primary" data-v="keep" ${kept.length ? '' : 'disabled'}>${icon('check')}Keep ${kept.length}</button></div>` : '';
  box.innerHTML = head + tabs + `<div class="vy-body"><div class="vy-side">${side}</div><div class="vy-main"><div class="vy-grid">${s ? '<canvas></canvas><div class="vy-tiles"></div>' : `<div class="vy-empty">Choose a plant, tree or rock on the left:<br>its variants show here, each beside a person for size.</div>`}</div>${foot}</div></div>`;
  varyWire(box);
  const cv = box.querySelector('.vy-grid canvas');
  if (!cv) return;
  varyViewInit(cv);
  varyTilesHtml();
  varyScene(); varyDraw();
}

// (the tiles' bars over the 3D view: seed, collision, how far it moved, lock, reroll, open big, keep)
function varyTilesHtml(){
  const box = document.querySelector('#vary .vy-tiles'); if (!box) return;
  const L = varyLayout();
  box.innerHTML = L.map(({i, x, y, w, h}) => {
    const t = VARY.tiles[i], inf = t.info;
    const coll = !inf ? '' : !inf.collision ? '' : /made again/.test(inf.collision) ? `<span class="vy-badge ok" title="${esc(inf.collision)}">solid remade</span>` : /bent/.test(inf.collision) ? `<span class="vy-badge ok" title="${esc(inf.collision)}">solid bent</span>` :
      /no longer matches/.test(inf.collision) ? `<span class="vy-badge bad" title="${esc(inf.collision)}">solid off</span>` : `<span class="vy-badge warn" title="${esc(inf.collision)}">solid held</span>`;
    const share = inf && VARY.src ? Math.round(100 * inf.moved / Math.max(1, Math.max(...VARY.src.size))) : 0;
    const seeded = VARY_AMTS.some(([id]) => +((t.over || {})[id] ?? VARY.amounts[id] ?? 0));
    const much = seeded && share > 30 ? ' <span class="vy-badge bad" title="More than looks natural for most plants">a lot</span>' : '';
    return `<div class="vy-tile${t.keep ? '' : ' off'}" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px">` +
      `<div class="vy-top">${i + 1} · seed ${t.seed}${Object.keys(t.over || {}).length ? ' · own changes' : ''}${t.info ? '' : ' · …'}</div>` +
      `<div class="vy-bar"><label title="Keep this one"><input type="checkbox" data-tk="${i}"${t.keep ? ' checked' : ''}> keep</label>${coll}` +
      (inf ? `<span title="How far its corners moved, against its size">moved ${share}%</span>${much}` : '') + `<span class="sp"></span>` +
      `<button class="ib" data-tl="${i}" title="${t.locked ? 'Locked: Reroll leaves it' : 'Lock it: Reroll leaves it'}">${icon('lock', t.locked ? '' : 'vy-dim')}</button>` +
      `<button class="ib" data-tr="${i}" title="Another seed for this one">${icon('refresh')}</button>` +
      `<button class="ib" data-tb="${i}" title="${VARY.big === i ? 'Back to all' : 'Open it big, to change this one only'}">${icon(VARY.big === i ? 'grid' : 'search')}</button></div></div>`;
  }).join('');
  for (const el of box.querySelectorAll('[data-tk]')) el.onchange = () => { VARY.tiles[+el.dataset.tk].keep = el.checked; varyCard(); };
  for (const el of box.querySelectorAll('[data-tl]')) el.onclick = () => { const t = VARY.tiles[+el.dataset.tl]; t.locked = !t.locked; varyTilesHtml(); };
  for (const el of box.querySelectorAll('[data-tr]')) el.onclick = () => { const t = VARY.tiles[+el.dataset.tr]; t.seed = VARY.nextSeed++; t.info = null; varyAskTile(+el.dataset.tr); varyTilesHtml(); };
  for (const el of box.querySelectorAll('[data-tb]')) el.onclick = () => { const i = +el.dataset.tb; VARY.big = VARY.big === i ? -1 : i; varyCard(); };
}

function varyWire(box){
  const on = (sel, ev, fn) => { for (const el of box.querySelectorAll(sel)) el[ev] = fn.bind(null, el); };
  on('[data-v="close"]', 'onclick', () => { if (CARDWIN.vary && CARDWIN.vary.close) CARDWIN.vary.close(); else varyClose(); });
  on('[data-vt]', 'onclick', el => { VARY.tab = el.dataset.vt; if (VARY.tab === 'families') varyFamilies(); varyCard(); });
  on('[data-v="pick"]', 'onclick', async el => { const k = await pickRecord(el, ['STAT', 'TREE', 'FLOR', 'GRAS', 'MSTT', 'ACTI', 'FURN'], 'Vary which?'); if (k) varySource(k); });
  on('[data-v="sel"]', 'onclick', () => { const th = selThingsNow()[0]; if (th) varySource(th.bkey || th.key); });
  on('[data-v="preset"]', 'onchange', el => { VARY.preset = el.value; VARY.amounts = Object.assign({}, VARY.src.presets[el.value]); varyCard(); varyAsk(true); });
  on('[data-v="count"]', 'onchange', el => {
    VARY.count = +el.value;
    while (VARY.tiles.length < VARY.count) VARY.tiles.push(varyNewTile());
    VARY.tiles.length = VARY.count; varyCard(); varyAsk(false);
  });
  on('[data-v="spin"]', 'onchange', el => { VARY.spin = el.checked; varyDraw(); });
  on('[data-v="ghost"]', 'onchange', el => { VARY.ghost = el.checked; varyScene(); varyDraw(); });
  on('[data-v="family"]', 'oninput', el => { VARY.family = el.value.trim(); });
  on('[data-v="reroll"]', 'onclick', () => { for (const t of VARY.tiles) if (!t.locked){ t.seed = VARY.nextSeed++; t.info = null; } varyCard(); varyAsk(false); });
  on('[data-v="back"]', 'onclick', () => { VARY.big = -1; varyCard(); });
  on('[data-v="own-clear"]', 'onclick', () => { const t = VARY.tiles[VARY.big]; t.over = {}; t.info = null; varyCard(); varyAskTile(VARY.big); });
  on('[data-v="keep"]', 'onclick', () => varyKeep().catch(fail));
  const slide = (id, v) => {
    const t = VARY.big >= 0 ? VARY.tiles[VARY.big] : null;
    if (t) t.over[id] = v; else VARY.amounts[id] = v;
    for (const x of box.querySelectorAll(`[data-amt="${id}"], [data-amtn="${id}"]`)) if (+x.value !== v) x.value = v;
    clearTimeout(VARY.timer);
    VARY.timer = setTimeout(() => t ? varyAskTile(VARY.big) : varyAsk(false), 350);
  };
  on('[data-amt]', 'oninput', el => slide(el.dataset.amt, +el.value));
  on('[data-amtn]', 'onchange', el => slide(el.dataset.amtn, +el.value));
  on('[data-fr]', 'onclick', el => varyRemake(el.dataset.fr).catch(fail));
  on('[data-fd]', 'onclick', el => varyDelete(el.dataset.fd).catch(fail));
  on('[data-fo]', 'onclick', el => { VARY.tab = 'make'; varySource(el.dataset.fo); });
  on('[data-fg]', 'onclick', el => { if (typeof showRecord === 'function') showRecord(el.dataset.fg); });
}

// ---------- asking the server: one tile after another (each is a mesh reshaped in Python: a tree ~1 s) ----------
async function varyAsk(all){
  const seq = ++VARY.seq;
  const order = VARY.big >= 0 ? [VARY.big] : VARY.tiles.map((_t, i) => i);
  for (const i of order){
    if (seq !== VARY.seq || !VARY.open) return;
    const t = VARY.tiles[i];
    if (!all && t.info && t.done === JSON.stringify([t.seed, varyAmountsOf(t)])) continue;
    await varyAskTile(i, seq);
  }
}
async function varyAskTile(i, seq){
  const t = VARY.tiles[i], s = VARY.src; if (!t || !s) return;
  const want = JSON.stringify([t.seed, varyAmountsOf(t)]);
  const mine = ++t.seq;
  const d = await post('/api/vary/preview', {model: s.model, seed: t.seed, amounts: varyAmountsOf(t)}).catch(e => ({error: String(e)}));
  if (mine !== t.seq || (seq && seq !== VARY.seq) || !VARY.open) return;
  if (d.error){ t.info = {error: d.error, moved: 0, bytes: 0, tris: 0}; toast(d.error, 'err'); return; }
  t.info = d.info; t.done = want;
  t.parts = varyParts(d.shapes);
  varyScene(); varyTilesHtml(); varyDraw();
  const k = document.querySelector('#vary [data-v="keep"]'); if (k) varyCard();
}
function varyParts(shapes){
  const parts = [];
  for (const s of shapes || []){
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(s.p, 3));
    if (s.uv && s.uv.length === s.p.length / 3 * 2) g.setAttribute('uv', new T.Float32BufferAttribute(s.uv, 2));
    const shaded = !!(s.c && s.c.length === s.p.length);
    if (shaded) g.setAttribute('color', new T.Float32BufferAttribute(s.c, 3));
    g.setIndex(s.i); g.computeVertexNormals(); g.computeBoundingBox();
    parts.push([g, material(s.tex, s.alpha, s.double, shaded, s.glow, null, false, s.decal, s.at)]);
  }
  return parts;
}

// ---------- the view: one renderer, each tile its own corner of it; the same camera for all ----------
const VARYV = {ren: null, cv: null, scenes: [], raf: 0, last: 0};
function varyViewInit(cv){
  if (VARYV.cv === cv && VARYV.ren) return;
  if (VARYV.ren){ VARYV.ren.dispose(); VARYV.ren = null; }
  VARYV.cv = cv;
  try { VARYV.ren = new T.WebGLRenderer({canvas: cv, antialias: true}); } catch (e){ VARYV.ren = null; return; }
  VARYV.ren.setPixelRatio(window.devicePixelRatio);
  VARYV.ren.setScissorTest(true);
  VARYV.cam = new T.PerspectiveCamera(32, 1, 2, 60000); VARYV.cam.up.set(0, 0, 1);
  let drag = null;
  cv.style.pointerEvents = 'auto';
  cv.onpointerdown = e => { cv.setPointerCapture(e.pointerId); drag = {x: e.clientX, yaw: VARY.yaw}; };
  cv.onpointermove = e => { if (!drag) return; VARY.yaw = drag.yaw - (e.clientX - drag.x) * 0.01; varyDraw(); };
  cv.onpointerup = () => { drag = null; };
  new ResizeObserver(() => { varyTilesHtml(); varyDraw(); }).observe(cv.parentNode);
  const tick = now => {
    if (!VARY.open || !VARYV.ren) return;
    if (VARY.spin && now - VARYV.last > 33){ VARY.yaw += 0.006; VARYV.last = now; varyDraw(); }
    VARYV.raf = requestAnimationFrame(tick);
  };
  cancelAnimationFrame(VARYV.raf); VARYV.raf = requestAnimationFrame(tick);
}
function varyLayout(){
  const box = document.querySelector('#vary .vy-grid'); if (!box) return [];
  const W2 = box.clientWidth, H2 = box.clientHeight;
  const ids = VARY.big >= 0 ? [VARY.big] : VARY.tiles.map((_t, i) => i);
  const n = ids.length, cols = n === 1 ? 1 : Math.min(n, Math.ceil(Math.sqrt(n * W2 / Math.max(1, H2)))), rows = Math.ceil(n / cols);
  const w = Math.floor(W2 / cols), h = Math.floor(H2 / rows);
  return ids.map((i, k) => ({i, x: (k % cols) * w, y: Math.floor(k / cols) * h, w, h}));
}
// (a tile's scene: the variant (or the original while it comes), the original's outline over it when asked, the
// ground, and a 128-unit person beside it)
function varyScene(){
  if (!VARY.src) return;
  const b = VARY.base || [];
  const box = new T.Box3();
  for (const [g] of b) box.union(g.boundingBox);
  if (box.isEmpty()) box.set(new T.Vector3(-64, -64, 0), new T.Vector3(64, 64, 128));
  VARYV.box = box;
  const size = box.getSize(new T.Vector3()), span = Math.max(size.x, size.y, 128);
  const ghost = new T.MeshBasicMaterial({color: 0x8fd0ff, wireframe: true, transparent: true, opacity: 0.18, depthWrite: false});
  const clay = new T.MeshLambertMaterial({color: 0xc99a74});
  VARYV.scenes = VARY.tiles.map(t => {
    const sc = new T.Scene();
    sc.background = new T.Color(0x5d6866);
    sc.add(new T.HemisphereLight(0xfff1dd, 0x3a3428, 0.95));
    const sun = new T.DirectionalLight(0xfff4e0, 0.75); sun.position.set(-0.5, -0.8, 1.1); sc.add(sun);
    for (const [g, m] of (t.parts || b)) sc.add(new T.Mesh(g, m));
    if (VARY.ghost && t.parts) for (const [g] of b) sc.add(new T.Mesh(g, ghost));
    const ground = new T.Mesh(new T.CircleGeometry(span * 1.1, 40), new T.MeshLambertMaterial({color: 0x4a4134}));
    ground.position.set((box.min.x + box.max.x) / 2, (box.min.y + box.max.y) / 2, -0.6); sc.add(ground);
    const px = box.max.x + 60, py = (box.min.y + box.max.y) / 2;
    const add = (geo, x, y, z) => { const m = new T.Mesh(geo, clay); m.position.set(x, y, z); sc.add(m); };
    add(new T.CylinderGeometry(9, 9, 58, 8).rotateX(Math.PI / 2), px, py, 29);
    add(new T.CylinderGeometry(15, 15, 50, 10).rotateX(Math.PI / 2), px, py, 82);
    add(new T.SphereGeometry(11, 12, 8), px, py, 117);
    return sc;
  });
}
function varyDraw(){
  if (!VARYV.ren || !VARYV.cv || !VARYV.box) return;
  const grid = VARYV.cv.parentNode, W2 = Math.max(10, grid.clientWidth), H2 = Math.max(10, grid.clientHeight);
  if (VARYV.cv.width !== Math.round(W2 * devicePixelRatio) || VARYV.cv.height !== Math.round(H2 * devicePixelRatio)) VARYV.ren.setSize(W2, H2, false);
  const box = VARYV.box, c = box.getCenter(new T.Vector3()), size = box.getSize(new T.Vector3());
  VARYV.ren.setViewport(0, 0, W2, H2); VARYV.ren.setScissor(0, 0, W2, H2);
  VARYV.ren.setClearColor(0x30373a); VARYV.ren.clear();
  const rad = Math.max(size.length() / 2, 80);
  for (const {i, x, y, w, h} of varyLayout()){
    const sc = VARYV.scenes[i]; if (!sc) continue;
    VARYV.ren.setViewport(x, H2 - y - h, w, h); VARYV.ren.setScissor(x, H2 - y - h, w, h);
    const cam = VARYV.cam; cam.aspect = w / Math.max(1, h);
    const dist = rad / Math.sin(T.MathUtils.degToRad(cam.fov / 2)) / Math.min(1, cam.aspect) * 0.78;
    cam.near = Math.max(1, dist / 100); cam.far = dist * 10;
    cam.updateProjectionMatrix();
    cam.position.set(c.x + dist * Math.cos(0.22) * Math.cos(VARY.yaw), c.y + dist * Math.cos(0.22) * Math.sin(VARY.yaw), c.z + dist * Math.sin(0.22));
    cam.lookAt(c);
    VARYV.ren.render(sc, cam);
  }
}

// ---------- keep ----------
async function varyKeep(){
  const s = VARY.src;
  if (!/^[A-Za-z][A-Za-z0-9_]{0,55}$/.test(VARY.family || '')) return toast('Name the family first: letters and digits, starting with a letter (SwampCypress)', 'err');
  const keep = VARY.tiles.filter(t => t.keep && t.info && !t.info.error);
  if (!keep.length) return;
  const d = await busy(`Keeping ${keep.length} of ${s.edid || s.key}`, () => post('/api/vary/keep',
    {key: s.key, family: VARY.family, members: keep.map(t => ({seed: t.seed, amounts: varyAmountsOf(t)}))}));
  if (!d || d.error) return fail(d && d.error || 'Not kept');
  if (d.edits) showEdits(d.edits);
  toast(`Kept ${d.made.length}: ${d.made.map(m => m.edid).join(', ')}. One Undo takes them all back; Save copies their meshes beside your plugin.`, 'ok', 7000);
  for (const t of keep){ t.keep = false; }
  varyFamilies(); varyCard();
}

// ---------- families ----------
async function varyFamilies(){
  const d = await get('/api/vary/families').catch(() => ({families: []}));
  VARY.fams = d.families || [];
  if (VARY.open && VARY.tab === 'families') varyCard();
}
function varyFamiliesHtml(){
  if (!VARY.fams.length) return `<p class="vy-note" style="margin:12px">No families yet: Make variants, then Keep.</p>`;
  return VARY.fams.map(f => `<div class="vy-fam"><div><b>${esc(f.family)}</b> <span class="note">of ${esc(f.base.edid || f.base.key)} · ${f.members.length} sibling${f.members.length === 1 ? '' : 's'}</span>` +
    (f.stale ? ` <span class="vy-badge warn" title="The original's mesh changed since these were made">original changed</span> <button data-fr="${esc(f.family)}">${icon('refresh')}Remake from it</button>`
      : ` <button data-fr="${esc(f.family)}" title="Make the siblings again from their recipe">${icon('refresh')}Remake</button>`) +
    ` <button data-fo="${esc(f.base.key)}" title="Make more of this family">${icon('plus')}More…</button></div>` +
    `<table><tr><td class="note">Record</td><td class="note">Seed</td><td class="note">Changes</td><td class="note">Placed</td><td></td></tr>` +
    f.members.map(m => `<tr${m.there ? '' : ' style="opacity:.5"'}><td><a data-fg="${esc(m.key)}" href="#">${esc(m.edid)}</a></td><td>${m.seed}</td>` +
      `<td class="note">${Object.entries(m.amounts || {}).filter(([, v]) => v).map(([k, v]) => k + ' ' + (+v).toFixed(2).replace(/\.?0+$/, '')).join(', ')}</td>` +
      `<td>${m.placed || 0}</td><td>${m.there ? `<button class="ib" data-fd="${esc(m.key)}" title="Take it out of the family (its placements go to a sibling)">${icon('x')}</button>` : 'gone'}</td></tr>`).join('') +
    `</table></div>`).join('');
}
async function varyRemake(family){
  const d = await busy('Remaking ' + family, () => post('/api/vary/remake', {family}));
  if (!d || d.error) return fail(d && d.error || 'Not remade');
  if (d.edits) showEdits(d.edits);
  toast(`Remade ${d.remade} of ${family} from its recipe: one Undo.`, 'ok');
  varyFamilies();
}
async function varyDelete(key){
  let d = await post('/api/vary/delete', {key});
  if (d.ask){
    const fam = VARY.fams.find(f => f.members.some(m => m.key === key));
    const others = fam ? fam.members.filter(m => m.key !== key && m.there) : [];
    if (!others.length) return fail(d.ask + ' There is no other sibling to give them to.');
    const body = document.createElement('div');
    body.innerHTML = `<p>${esc(d.ask)}</p><select class="vy-to">${others.map(m => `<option value="${esc(m.key)}">${esc(m.edid)}</option>`).join('')}</select>`;
    const got = await dialog({title: 'Take a sibling out', body, width: 420, buttons: [['Cancel', null], ['Move them and take it out', b => b.querySelector('.vy-to').value, true]]});
    if (!got) return;
    d = await post('/api/vary/delete', {key, to: got});
  }
  if (!d || d.error) return fail(d && d.error || 'Not taken out');
  if (d.edits) showEdits(d.edits);
  toast('Taken out' + (d.moved ? `; ${d.moved} placement${d.moved === 1 ? '' : 's'} moved to the sibling` : '') + '. One Undo brings it back.', 'ok');
  varyFamilies();
}

// ---------- ways in: Tools › Vary…, right-click a thing › Vary… ----------
{
  // (put in World as the other makers are; menus.js's plan lays it out under Tools, after Take apart)
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Vary…', run: () => varyOpen(selThingsNow()[0] ? (selThingsNow()[0].bkey || selThingsNow()[0].key) : null)});
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    const th = selThingsNow()[0];
    if (th && th.bkey) E.push({label: 'Vary…', icon: 'layers', group: 'Tools', run: () => varyOpen(th.bkey)});
    return E;
  };
}
