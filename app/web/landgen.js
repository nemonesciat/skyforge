// ---------- Land: make and shape the ground like a region of the game's (landserve.py, landgen.py, landlearn.py) ----------
// World › Land (Shift+T, right-click › Tools): a card over the Render Window. Pick the cells (round the camera, or a
// point on the world map), a region to be like (learnt from the game's own land, once a load order, in the background),
// and draw shapes on the card's map: hill, mountain, plateau (click, or drag out the size), valley, river, road (click
// along, double-click to end), lake. Preview lays it on the view until Make or Cancel; Make is one Undo. New ground is
// for worldspaces of your own; Fit (the region's roughness and textures over the ground's own shape) and Shapes work
// on the game's too.
ICONS.crosshair = 'M12 2v4 M12 18v4 M2 12h4 M18 12h4 M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z';
const LG = Object.assign({mode: 'new', like: null, n: 5, seed: 1, rough: 1, things: 1, level: '', ground: true, textures: true, scatter: true, scatterShapes: false, keepBuilt: true},
  JSON.parse(localStorage.getItem('skyforge-landgen') || '{}'),
  {on: false, cx: 0, cy: 0, shapes: [], tool: null, draft: null, regions: null, learn: null, area: null, preview: null,
   backup: null, marks: null, outline: null, busy: false, report: null});
const LG_SHAPES = [['hill', 'Hill'], ['mountain', 'Mountain'], ['plateau', 'Plateau'], ['valley', 'Valley'], ['river', 'River'],
                   ['lake', 'Lake'], ['road', 'Road'], ['erode', 'Erode']];
const LG_POINT = ['hill', 'mountain', 'plateau', 'lake', 'erode'];
const LG_FIELDS = {hill: [['height', 'Height', 1000], ['r', 'Radius', 2048]], mountain: [['height', 'Height', 3000], ['r', 'Radius', 3072]],
  plateau: [['height', 'Height', 800], ['r', 'Radius', 2048]], valley: [['depth', 'Depth', 600], ['width', 'Width', 2048]],
  river: [['width', 'Width', 512], ['depth', 'Depth', 180]], lake: [['depth', 'Depth', 400], ['r', 'Radius', 2048]],
  road: [['width', 'Width', 320]], erode: [['rain', 'Strength', 1], ['r', 'Radius', 4096]]};
const LG_MAP = 276;
function lgSave(){ localStorage.setItem('skyforge-landgen', JSON.stringify({mode: LG.mode, like: LG.like, n: LG.n, seed: LG.seed, rough: LG.rough,
  things: LG.things, level: LG.level, ground: LG.ground, textures: LG.textures, scatter: LG.scatter, scatterShapes: LG.scatterShapes, keepBuilt: LG.keepBuilt})); }
const lgOwn = () => !!(OUT.world && OUT.world.startsWith('+C'));
function lgRect(){
  const h = Math.floor((LG.n - 1) / 2);
  let x0 = LG.cx - h, y0 = LG.cy - h;
  const b = OUT.info && OUT.info.bounds;
  if (b){
    // (inside the world: a world of your own has its edge; the cells past it have no ground)
    x0 = Math.max(b[0], Math.min(x0, b[2] - LG.n + 1)); y0 = Math.max(b[1], Math.min(y0, b[3] - LG.n + 1));
  }
  return {x0, y0, x1: x0 + LG.n - 1, y1: y0 + LG.n - 1};
}

// ---------- the card ----------
function landToggle(){ LG.on ? landOff() : landOn(); }
async function landOn(){
  if (!OUT.world){ toast('Land works outside: open an outside cell or a worldspace first'); return; }
  LG.on = true;
  if (!$('lgen')) $('gb').insertAdjacentHTML('afterend', '<div id="lgen"></div>');
  $('lgen').classList.add('on');
  if (!lgOwn() && LG.mode === 'new') LG.mode = 'fit';
  lgHere(false);
  lgDraw();
  await lgRegions();
  await lgArea();
}
function landOff(){
  lgUnpreview();
  LG.on = false; LG.tool = null; LG.draft = null;
  if ($('lgen')) $('lgen').classList.remove('on');
  lgOutline(true);
}
(() => { const _leave = leaveOutside; leaveOutside = () => { if (LG.on) landOff(); _leave(); }; })();

async function lgRegions(){
  try { LG.regions = await get('/api/landgen/regions'); } catch (e){ LG.regions = {state: 'error', regions: []}; }
  if (LG.regions.state === 'running') lgLearnWatch();
  if (LG.regions.regions.length && !LG.regions.regions.some(r => r.key === LG.like)) LG.like = LG.regions.regions[0].key;
  lgDraw();
}
async function lgArea(){
  const r = lgRect();
  try {
    LG.area = await get(`/api/landgen/area?world=${encodeURIComponent(OUT.world)}&x0=${r.x0}&y0=${r.y0}&x1=${r.x1}&y1=${r.y1}`);
  } catch (e){ LG.area = null; toast(e.message, 'err'); }
  lgDraw(); lgOutline();
}
function lgHere(redraw = true){
  const [cx, cy] = camCell(); LG.cx = cx; LG.cy = cy;
  if (redraw){ lgUnpreview(); lgArea(); }
}
function lgPickOnMap(){
  // (the world map's next click picks the middle cell, rather than going there)
  MAP.lgPick = (x, y) => { LG.cx = Math.floor(x / CELL); LG.cy = Math.floor(y / CELL); lgUnpreview(); lgArea(); toast(`Land round cell ${LG.cx}, ${LG.cy}`); };
  mapOpen(OUT.world);
  toast('Click the middle of the land on the map');
}
(() => {
  const _go = mapGo;
  mapGo = function(x, y, marker){
    if (MAP.lgPick){ const f = MAP.lgPick; MAP.lgPick = null; mapClose(); f(x, y); return; }
    return _go(x, y, marker);
  };
})();

const lgNum = v => Math.round(v).toLocaleString('en-GB');
function lgRegionOf(){ return ((LG.regions && LG.regions.regions) || []).find(r => r.key === LG.like); }
function lgDraw(){
  const box = $('lgen'); if (!box || !LG.on) return;
  const own = lgOwn(), regs = (LG.regions && LG.regions.regions) || [], rr = lgRect();
  const st = LG.regions ? LG.regions.state : 'loading';
  const reg = lgRegionOf();
  const learnRow = st === 'ready' ? '' : st === 'running'
    ? `<div class="lg-row"><span>Like</span><b class="lg-learn">${esc(LG.learn ? LG.learn.text : 'Learning the game’s land…')}</b></div>`
    : `<div class="lg-row"><span>Like</span><button data-lg="learn" title="Measure the game's own land, region by region: heights, slopes, roughness, textures, what grows there (a few minutes, in the background, once a load order)">Learn the game’s land</button></div>`;
  const modes = [['new', 'New ground', own ? 'New ground like the region, blended into the land round it' : 'New ground is for worldspaces of your own'],
                 ['fit', 'Fit', 'The ground keeps its big shape and takes the region\'s roughness, textures and things'],
                 ['shapes', 'Shapes', 'Only the shapes drawn on the map (and the roads\' texture)']];
  const fieldsOf = (s, n) => LG_FIELDS[s.kind].map(([k, lab]) =>
    `<label title="${esc(lab)}"><em>${esc(lab)}</em><input type="number" step="16" value="${Math.round(s[k])}" data-sf="${n}:${k}"></label>`).join('');
  const rep = LG.report;
  const said = rep ? lgSaid(rep, !!LG.preview) : '';
  if (!CARDWIN.lgen) cardWindow(box, 'lgen', 'Land', 'terrain', landOff);
  box.innerHTML = `<div class="gb-h">${icon('terrain')}<b>Land</b><span class="sp"></span><button class="ib" data-lg="help" title="How to use it, step by step (the guide)">${icon('help')}</button>${cardDockBtn('lgen')}<button class="ib" data-lg="close" title="Close (Shift+T)">${icon('x')}</button></div>` +
    `<div class="lg-modes">${modes.map(([k, l, t]) => `<button class="${LG.mode === k ? 'on' : ''}" data-mode="${k}" title="${esc(t)}" ${k === 'new' && !own ? 'disabled' : ''}>${l}</button>`).join('')}</div>` +
    (st === 'ready' ? `<label class="lg-row"><span>Like</span><select data-lg="like">${regs.map(r => `<option value="${esc(r.key)}" ${r.key === LG.like ? 'selected' : ''} title="${esc(r.edid)}">${esc(r.name)}</option>`).join('')}</select></label>` +
      (reg ? `<div class="lg-note" title="${esc(reg.edid + ' · ' + reg.cells + ' cells learnt · textures: ' + reg.tex.join(', '))}">${lgNum(reg.trees)} trees, ${lgNum(reg.rocks)} rocks, ${lgNum(reg.plants)} plants a cell</div>` : '') : learnRow) +
    `<div class="lg-row"><span>Area</span><select data-lg="n" title="Cells a side">${[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map(n => `<option value="${n}" ${n === LG.n ? 'selected' : ''}>${n} × ${n}</option>`).join('')}</select>` +
      `<b class="lg-at" title="The cells, south-west to north-east: ${rr.x0}, ${rr.y0} to ${rr.x1}, ${rr.y1}">${Math.round((rr.x0 + rr.x1) / 2)}, ${Math.round((rr.y0 + rr.y1) / 2)}</b>` +
      `<button class="ib" data-lg="here" title="Round the camera">${icon('crosshair')}</button><button class="ib" data-lg="map" title="On the world map">${icon('map')}</button></div>` +
    (LG.area && LG.area.parent ? `<div class="lg-note lg-warn" title="A walled city's worldspace only shows inside its walls in the game; outside them you're in ${esc(LG.area.parent)}. Save copies ground and water changed here to ${esc(LG.area.parent)}'s cells that this city borrows, but not to cells the city has ground of its own in, and distant land needs World › Generate LOD.">In a city’s own worldspace: outside its walls the game shows ${esc(LG.area.parent)}. Shape it from ${esc(LG.area.parent)}.</div>` : '') +
    `<canvas id="lg-map" width="${LG_MAP}" height="${LG_MAP}" title="Draw the shapes here: pick one below"></canvas>` +
    `<div class="lg-tools">${LG_SHAPES.map(([k, l]) => `<button class="${LG.tool === k ? 'on' : ''}" data-tool="${k}" title="${LG_POINT.includes(k) ? 'Click its middle; drag for its size' : 'Click along it; double-click to end'}">${l}</button>`).join('')}</div>` +
    (LG.shapes.length ? `<div class="lg-shapes">${LG.shapes.map((s, n) => `<div class="lg-shape"><b>${esc(LG_SHAPES.find(x => x[0] === s.kind)[1])}</b>${fieldsOf(s, n)}<button class="ib" data-sdel="${n}" title="Take it away">${icon('x')}</button></div>`).join('')}</div>` : '') +
    (LG.mode !== 'shapes' ? `<label class="lg-row"><span>Roughness</span><input type="range" min="0.25" max="2" step="0.05" value="${LG.rough}" data-lg="rough"><b class="gb-v">${LG.rough}</b></label>` : '') +
    (LG.mode !== 'shapes' || LG.scatterShapes ? `<label class="lg-row" title="1: as thick as the game has the region, slope by slope"><span>Things</span><input type="range" min="0" max="2" step="0.1" value="${LG.things}" data-lg="things"><b class="gb-v">${LG.things}</b></label>` : '') +
    (LG.mode === 'new' ? `<label class="lg-row"><span>Level</span><input type="number" step="64" value="${esc(String(LG.level))}" placeholder="${LG.area ? lgNum(LG.area.mean) : ''}" data-lg="level" title="The height the new ground lies round (empty: as it is now)">` +
      (reg && LG.area && LG.area.water !== null ? `<button data-lg="reglevel" title="The region's middle height over its water: ${lgNum(reg.over_water)}">Region’s</button>` : '') + `</label>` : '') +
    `<div class="lg-row"><span>Seed</span><input type="number" value="${LG.seed}" data-lg="seed"><button class="ib" data-lg="dice" title="Another seed">${icon('refresh')}</button></div>` +
      (LG.mode !== 'shapes' ? `<div class="lg-row"><span>Make</span><label title="Heights"><input type="checkbox" data-lg="ground" ${LG.ground ? 'checked' : ''}>Ground</label>` +
        `<label title="Landscape textures by slope, as the region paints them"><input type="checkbox" data-lg="textures" ${LG.textures ? 'checked' : ''}>Textures</label>` +
        `<label title="The region's trees, rocks and plants"><input type="checkbox" data-lg="scatter" ${LG.scatter ? 'checked' : ''}>Things</label></div>` :
        `<div class="lg-row"><span>Make</span><label title="The region's trees, rocks and plants on the ground the shapes change, as thick as the region has them"><input type="checkbox" data-lg="scatterShapes" ${LG.scatterShapes ? 'checked' : ''}>Things</label></div>`) +
    `<div class="lg-row"><span>Keep</span><label title="Buildings, walls, streets, roads and ruins keep the ground they stand on; the new land is blended in round them (they don't move with the ground, so without this a town sinks or is buried)"><input type="checkbox" data-lg="keepBuilt" ${LG.keepBuilt ? 'checked' : ''}>Ground under buildings and roads</label></div>` +
    `<div class="lg-count" id="lg-count">${LG.area ? `${LG.area.cells.length} cells · ${lgNum(LG.area.things)} things now` : 'Reading the ground…'}${said ? '<br>' + said : ''}</div>` +
    (rep && rep.beyond_border && !LG.preview ? `<div class="lg-row lg-border"><span title="Past the world's border region the game stops the player: “You cannot go that way”">Border</span>` +
      `<em>${lgNum(rep.beyond_border)} cells out of bounds</em><button data-lg="border" title="A border region of the plugin's own round these cells, as Dawnguard did for Castle Volkihar (one Undo)">Let the player go there</button></div>` : '') +
    `<div class="gb-btns">${LG.preview ? `<button data-lg="unpreview">Cancel</button>` : `<button data-lg="preview" title="Lay it on the view to look at first">Preview</button>`}` +
      `<button class="primary" data-lg="make" title="One Undo">Make</button></div>`;
  const q = s => box.querySelector(`[data-lg="${s}"]`);
  const on = (k, ev, fn) => { const el = q(k); if (el) el[ev] = fn; };
  on('close', 'onclick', landOff);
  on('help', 'onclick', () => guides('shaping-the-land', 'Your first land'));
  on('learn', 'onclick', lgLearn);
  on('here', 'onclick', () => lgHere());
  on('map', 'onclick', lgPickOnMap);
  on('like', 'onchange', e => { LG.like = e.target.value; lgSave(); lgUnpreview(); lgDraw(); });
  on('n', 'onchange', e => { LG.n = +e.target.value; lgSave(); lgUnpreview(); lgArea(); });
  on('rough', 'oninput', e => { LG.rough = +e.target.value; e.target.nextElementSibling.textContent = LG.rough; lgSave(); });
  on('things', 'oninput', e => { LG.things = +e.target.value; e.target.nextElementSibling.textContent = LG.things; lgSave(); });
  on('level', 'onchange', e => { LG.level = e.target.value === '' ? '' : +e.target.value; lgSave(); });
  on('reglevel', 'onclick', () => { LG.level = Math.round(LG.area.water + reg.over_water); lgSave(); lgDraw(); });
  on('seed', 'onchange', e => { LG.seed = Math.max(0, Math.round(+e.target.value || 0)); lgSave(); });
  on('dice', 'onclick', () => { LG.seed = Math.floor(Math.random() * 99999); lgSave(); lgDraw(); if (LG.preview) lgRun(true); });
  for (const k of ['ground', 'textures', 'scatter', 'keepBuilt']) on(k, 'onchange', e => { LG[k] = e.target.checked; lgSave(); });
  on('scatterShapes', 'onchange', e => { LG.scatterShapes = e.target.checked; lgSave(); lgUnpreview(); lgDraw(); });
  on('preview', 'onclick', e => lgRun(true, e.currentTarget));
  on('unpreview', 'onclick', () => { lgUnpreview(); lgDraw(); });
  on('make', 'onclick', e => lgRun(false, e.currentTarget));
  on('border', 'onclick', async e => {
    e.currentTarget.disabled = true;
    try {
      const r = await send('/api/border/open', Object.assign({world: OUT.world}, lgRect()));
      if (r.done) toast(`The player may go there now: ${r.edid} (${r.cells_listed} cells list it; one Undo)`, 'ok', 6000);
      else toast(r.why || 'Nothing to do');
      if (LG.report) LG.report.beyond_border = 0;
    } catch (err){ /* (send has said why) */ }
    lgDraw();
  });
  for (const b of box.querySelectorAll('[data-mode]')) b.onclick = () => { LG.mode = b.dataset.mode; lgSave(); lgUnpreview(); lgDraw(); };
  for (const b of box.querySelectorAll('[data-tool]')) b.onclick = () => { LG.tool = LG.tool === b.dataset.tool ? null : b.dataset.tool; LG.draft = null; lgDraw(); };
  for (const b of box.querySelectorAll('[data-sdel]')) b.onclick = () => { LG.shapes.splice(+b.dataset.sdel, 1); lgDraw(); };
  for (const i of box.querySelectorAll('[data-sf]')) i.onchange = () => { const [n, k] = i.dataset.sf.split(':'); LG.shapes[+n][k] = +i.value; lgMapDraw(); };
  if (LG.busy) for (const b of box.querySelectorAll('[data-lg="preview"],[data-lg="make"],[data-lg="unpreview"]')) b.disabled = true;
  lgMapWire();
  lgMapDraw();
}
function lgSaid(r, preview){
  const fam = Object.entries(r.families || {}).map(([f, n]) => `${lgNum(n)} ${f}${n === 1 ? '' : 's'}`).join(', ');
  const shapes = (r.shapes || []).map(s => `${s.kind} ${lgNum(s.asked)} → ${lgNum(s.made)}`).join(' · ');
  return `<b>${preview ? 'Preview' : 'Made'}:</b> ${r.cells} cells, ${lgNum(r.after)} things after${r.scattered ? ` (${lgNum(r.scattered)} new: ${fam})` : ''}` +
    `${r.moved ? ` · ${lgNum(r.moved)} moved with the ground` : ''}${r.lifted ? ` · ${Math.round(r.lifted * 100)}% lifted over the water` : ''}${r.kept_built ? ` · ground kept under buildings and roads` : ''} · feet: ${r.floating} floating, ${r.buried} buried` + (shapes ? `<br>${esc(shapes)}` : '');
}

// ---------- the card's map: the cells' relief, the shapes on it ----------
function lgScale(){
  const r = lgRect(), span = LG.n * CELL;
  return {r, k: LG_MAP / span, ox: r.x0 * CELL, oy: r.y0 * CELL};
}
const lgToPx = (x, y) => { const s = lgScale(); return [(x - s.ox) * s.k, LG_MAP - (y - s.oy) * s.k]; };
const lgToWorld = (px, py) => { const s = lgScale(); return [s.ox + px / s.k, s.oy + (LG_MAP - py) / s.k]; };
function lgMapDraw(){
  const cv = $('lg-map'); if (!cv) return;
  const g = cv.getContext('2d');
  g.fillStyle = '#14181c'; g.fillRect(0, 0, LG_MAP, LG_MAP);
  const a = LG.area;
  const hs = LG.preview ? LG.preview.relief : a ? {w: a.w, h: a.h, v: a.heights} : null;
  if (hs){
    const known = hs.v.filter(v => v !== null), lo = Math.min(...known), hi = Math.max(...known), span = Math.max(1, hi - lo);
    const wl = a ? a.water : null, cw = LG_MAP / (hs.w - 1), ch = LG_MAP / (hs.h - 1);
    for (let j = 0; j < hs.h; j++) for (let i = 0; i < hs.w; i++){
      const v = hs.v[j * hs.w + i]; if (v === null) continue;
      const left = i ? hs.v[j * hs.w + i - 1] : v, up = j ? hs.v[(j - 1) * hs.w + i] : v;
      const shade = Math.max(0.55, Math.min(1.4, 1 + ((left ?? v) - v + (up ?? v) - v) / 500));
      let rgb;
      if (wl !== null && v < wl){ const d = Math.min(1, (wl - v) / 1200); rgb = [44 - 20 * d, 78 - 30 * d, 104 - 22 * d]; }
      else { const t = (v - lo) / span; rgb = [70 + 90 * t, 92 + 60 * t, 58 + 70 * t].map(c => c * shade); }
      g.fillStyle = `rgb(${rgb.map(c => Math.max(0, Math.min(255, c | 0))).join(',')})`;
      g.fillRect(i * cw - cw / 2, j * ch - ch / 2, cw + 1, ch + 1);
    }
  }
  // cell lines
  g.strokeStyle = 'rgba(0,0,0,.25)'; g.lineWidth = 1;
  for (let k = 1; k < LG.n; k++){ const p = k * LG_MAP / LG.n; g.beginPath(); g.moveTo(p, 0); g.lineTo(p, LG_MAP); g.moveTo(0, p); g.lineTo(LG_MAP, p); g.stroke(); }
  if (LG.preview && LG.preview.items){
    const col = {tree: '#2f5d33', rock: '#9a9a90', plant: '#7aa55a'};
    for (const it of LG.preview.items){ const [x, y] = lgToPx(it.p[0], it.p[1]); g.fillStyle = '#1f3d22'; g.fillRect(x - 1, y - 1, 2, 2); }
  }
  const s = lgScale();
  const all = LG.shapes.concat(LG.draft ? [LG.draft] : []);
  for (const sh of all){
    g.strokeStyle = {river: '#7fc4ff', lake: '#7fc4ff', road: '#e8d2a0', valley: '#b58bd6'}[sh.kind] || '#ffd27a';
    g.lineWidth = sh === LG.draft ? 1.5 : 2;
    g.setLineDash(sh === LG.draft ? [4, 3] : []);
    g.beginPath();
    if (LG_POINT.includes(sh.kind)){
      const [x, y] = lgToPx(sh.at[0], sh.at[1]);
      g.arc(x, y, Math.max(3, sh.r * s.k), 0, Math.PI * 2);
      g.stroke();
      g.fillStyle = g.strokeStyle; g.beginPath(); g.arc(x, y, 2.5, 0, Math.PI * 2); g.fill();
    } else {
      sh.pts.forEach((p, k) => { const [x, y] = lgToPx(p[0], p[1]); k ? g.lineTo(x, y) : g.moveTo(x, y); });
      if (sh === LG.draft && LG.hover) g.lineTo(...LG.hover);
      g.stroke();
    }
  }
  g.setLineDash([]);
}
function lgMapWire(){
  const cv = $('lg-map'); if (!cv) return;
  const at = e => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) * LG_MAP / r.width, (e.clientY - r.top) * LG_MAP / r.height]; };
  cv.style.cursor = LG.tool ? 'crosshair' : 'default';
  cv.onpointerdown = e => {
    if (!LG.tool) { toast('Pick a shape below the map first'); return; }
    const [px, py] = at(e), [x, y] = lgToWorld(px, py);
    if (e.button === 2){ lgLineEnd(); return; }
    if (LG_POINT.includes(LG.tool)){
      const f = Object.fromEntries(LG_FIELDS[LG.tool].map(([k, , v]) => [k, v]));
      LG.draft = Object.assign({kind: LG.tool, at: [Math.round(x), Math.round(y)]}, f, {down: [px, py]});
      cv.setPointerCapture(e.pointerId);
    } else {
      if (!LG.draft) LG.draft = Object.assign({kind: LG.tool, pts: []}, Object.fromEntries(LG_FIELDS[LG.tool].map(([k, , v]) => [k, v])));
      LG.draft.pts.push([Math.round(x), Math.round(y)]);
    }
    lgMapDraw();
  };
  cv.onpointermove = e => {
    const [px, py] = at(e);
    LG.hover = [px, py];
    if (LG.draft && LG.draft.down){
      const d = Math.hypot(px - LG.draft.down[0], py - LG.draft.down[1]);
      if (d > 4) LG.draft.r = Math.round(Math.max(256, d / lgScale().k) / 64) * 64;
    }
    if (LG.draft) lgMapDraw();
  };
  cv.onpointerup = () => {
    if (LG.draft && LG.draft.down){ const s = LG.draft; delete s.down; LG.shapes.push(s); LG.draft = null; lgDraw(); }
  };
  cv.ondblclick = () => lgLineEnd();
  cv.oncontextmenu = e => { e.preventDefault(); lgLineEnd(); };
}
function lgLineEnd(){
  const d = LG.draft;
  if (!d || !d.pts) return;
  // (a double-click adds its point twice)
  d.pts = d.pts.filter((p, k) => !k || Math.hypot(p[0] - d.pts[k - 1][0], p[1] - d.pts[k - 1][1]) > 32);
  LG.draft = null;
  if (d.pts.length >= 2) LG.shapes.push(d);
  else toast('A ' + d.kind + ' needs two points or more');
  lgDraw();
}
addEventListener('keydown', e => {
  if (typing(e) || document.querySelector('.dlg-back')) return;
  if (e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey && (e.key === 'T' || e.key === 't')){ e.preventDefault(); landToggle(); return; }
  if (!LG.on) return;
  if (e.key === 'Escape' && LG.draft){ LG.draft = null; lgMapDraw(); }
  if (e.key === 'Enter' && LG.draft) lgLineEnd();
});

// ---------- learning the game's land (once a load order, its own process) ----------
async function lgLearn(){
  const r = await post('/api/landgen/learn', {});
  if (r.error){ fail(r.error); return; }
  if (LG.regions) LG.regions.state = 'running';
  LG.learn = {text: 'Learning… starting'};
  lgDraw();
  toast('Learning the game’s land: a few minutes, in the background');
  lgLearnWatch();
}
function lgLearnWatch(){
  if (LG.learnTimer) return;
  busyStart('Learning the game’s land');
  LG.learnTimer = setInterval(async () => {
    let st;
    try { st = await get('/api/landgen/learn'); } catch (e){ return; }
    if (st.state === 'running'){
      const pc = st.total ? Math.min(99, Math.round(100 * st.done / st.total)) : 0;
      LG.learn = {text: `Learning… ${pc}%${st.what ? ' · ' + st.what : ''}`};
      const el = $('busy'); if (el) el.querySelector('span').textContent = 'Learning the game’s land ' + pc + '%' + (st.what ? ' · ' + st.what : '');
      const b = document.querySelector('#lgen .lg-learn'); if (b) b.textContent = LG.learn.text;
      return;
    }
    clearInterval(LG.learnTimer); LG.learnTimer = null; busyEnd();
    if (st.state === 'ready'){ toast('Learnt the game’s land: Land can be like its regions now', 'ok'); await lgRegions(); }
    else if (st.state === 'error') fail('Learning the land stopped: ' + (st.error || 'unknown'));
  }, 1500);
}

// ---------- Preview and Make ----------
function lgBody(preview){
  const r = lgRect();
  const shapes = LG.shapes.map(s => Object.assign({}, s));
  return Object.assign({world: OUT.world, mode: LG.mode, like: LG.like, seed: LG.seed, rough: LG.rough, things: LG.things,
    level: LG.mode === 'new' ? LG.level : '', ground: LG.ground, textures: LG.textures,
    scatter: LG.mode === 'shapes' ? LG.scatterShapes : LG.scatter, keep_built: LG.keepBuilt !== false, shapes, preview}, r);
}
async function lgRun(preview, btn){
  if (LG.busy) return;
  if (LG.mode !== 'shapes' && !LG.like){ toast(LG.regions && LG.regions.state === 'ready' ? 'Pick a region to be like' : 'Learn the game’s land first (the Like row)'); return; }
  if (LG.mode === 'shapes' && !LG.shapes.length){ toast('Draw a shape on the map first'); return; }
  if (LG.mode === 'shapes' && LG.scatterShapes && !LG.like){ toast('Learn the game’s land first (the Like row): Things are the region’s'); return; }
  LG.busy = true; lgDraw();
  try {
    await busy(preview ? 'Working out the land' : 'Making the land', async () => {
      if (preview){
        const r = await post('/api/landgen/make', lgBody(true));
        if (r.error){ fail(r.error); return; }
        lgUnpreview();
        lgShowPreview(r);
        LG.report = r.report;
        return;
      }
      const r = await send('/api/landgen/make', lgBody(false));
      lgUnpreview();
      LG.report = r.report;
      const rr = lgRect();
      for (const c of OUT.cells.values()) if (c.x >= rr.x0 && c.x <= rr.x1 && c.y >= rr.y0 && c.y <= rr.y1) c.groundTouched = true;
      await outsideResync();
      await lgArea();
      toast(`${r.label}: ${r.report.floating} floating, ${r.report.buried} buried (one Undo)`, 'ok', 6000);
      if (r.report.roads_moved) toast(r.report.warnings[0], 'err', 10000);     // (a road lifted with a hill)
    });
  } catch (e){ /* (send has said why) */ }
  finally { LG.busy = false; lgDraw(); }
}
function lgShowPreview(r){
  const back = new Map();
  for (const pc of r.cells){
    const c = OUT.cells.get(pc.x + ',' + pc.y);
    if (!c || !c.data || !c.data.land) continue;
    back.set(c, c.data.land);
    c.data.land = pc.land; landRebuild(c);
  }
  // (the things it would add: a dot each, on the new ground)
  const pos = [];
  for (const it of r.items) pos.push(it.p[0], it.p[1], it.p[2] + 40);
  const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  const marks = new T.Points(geo, new T.PointsMaterial({color: 0x8fd18a, size: 6, sizeAttenuation: false, depthTest: true}));
  W.scene.add(marks);
  // (the map shows the new relief too)
  const rr = lgRect(), n = 8, w = LG.n * n + 1, v = new Array(w * w).fill(null);
  for (const pc of r.cells){
    const h = pc.land.h;
    for (let row = 0; row <= 32; row += 4) for (let k = 0; k <= 32; k += 4){
      const gx = (pc.x - rr.x0) * n + k / 4, gy = (pc.y - rr.y0) * n + row / 4;
      v[(w - 1 - gy) * w + gx] = Math.round(h[row * 33 + k]);
    }
  }
  LG.preview = {back, marks, items: r.items, relief: {w, h: w, v}};
  lgOutline();
}
function lgUnpreview(){
  const p = LG.preview; if (!p) return;
  for (const [c, land] of p.back){ c.data.land = land; landRebuild(c); }
  if (p.marks){ W.scene.remove(p.marks); p.marks.geometry.dispose(); }
  LG.preview = null; LG.report = null;
}
// (the rectangle's edge, drawn on the ground in the view)
function lgOutline(off){
  if (LG.outline){ W.scene.remove(LG.outline); LG.outline.geometry.dispose(); LG.outline = null; }
  if (off || !LG.on) return;
  const r = lgRect(), x0 = r.x0 * CELL, y0 = r.y0 * CELL, x1 = (r.x1 + 1) * CELL, y1 = (r.y1 + 1) * CELL, pts = [];
  const add = (x, y) => pts.push(x, y, (groundHeight(x, y) ?? 0) + 24);
  for (let x = x0; x < x1; x += 256) add(x, y0);
  for (let y = y0; y < y1; y += 256) add(x1, y);
  for (let x = x1; x > x0; x -= 256) add(x, y1);
  for (let y = y1; y > y0; y -= 256) add(x0, y);
  const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pts, 3));
  LG.outline = new T.LineLoop(geo, new T.LineBasicMaterial({color: 0xffd27a, transparent: true, opacity: 0.85}));
  W.scene.add(LG.outline);
}

// ---------- reaching it: World menu, right-click › Tools, Shift+T ----------
(() => {
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(x => x.label === 'Ground brush');
  world.splice(at + 1, 0, {label: 'Land…', key: 'Shift+T', checked: () => LG.on, run: landToggle});
  world.push({label: 'Learn the game’s land', checked: () => LG.regions && LG.regions.state === 'ready', run: lgLearn});
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    if (OUT.world) E.push({label: 'Land', icon: 'terrain', group: 'Tools', gicon: 'file', key: 'Shift+T', run: landToggle});
    return E;
  };
  const keys = KEY_SHEET.find(g => g[0] === 'The Ground card');
  if (keys) keys[1].push(['Shift+T', 'Land: make and shape it like a region']);
  // (Undo and Redo bring the card's counts up to date)
  const _edits = showEdits;
  showEdits = (...a) => { const r = _edits(...a); if (LG.on && !LG.busy && !LG.preview) setTimeout(lgArea, 80); return r; };
})();
