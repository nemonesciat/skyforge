// ---------- the Ground brush: shape, paint, tint and dress the ground outside, scatter on floors inside ----------
// The toolbar's Ground button (outside) opens the card. Drag on the ground: Raise and Lower (Ctrl: the other way),
// Smooth, Flatten (to where the stroke began), Paint a landscape texture (Shift+click: take the one under the brush),
// Tint the ground's colour (Ctrl: back to plain), Scatter what you picked (rocks, plants…, each turned and sized a
// little differently). Ramp: click where it starts, click where it ends: an even slope between, as wide as the brush.
// [ and ] size the brush. The ground changes as you drag; letting go saves the stroke as one Undo, with the things
// standing on the ground moved with it. Heights are 33 x 33 points a cell, the edge points shared with the cell next
// door: each stroke works out every point first and writes them after, so both copies of an edge always agree.
ICONS.terrain = 'M2 20l6-9 4 5 3-4 7 8z M15 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4z';
const GB = Object.assign({on: false, tool: 'raise', size: 768, strength: 4, follow: true, tex: null, color: '#8a6b4a', density: 4, step: 256,
                          scatter: [], q: '', like: '', rdens: 1, rarea: 'brush'}, {fillEdge: true, fillUnder: true}, JSON.parse(localStorage.getItem('skyforge-ground') || '{}'),
                         {on: false, stroke: null, ring: null, texes: null, ramp: null, regions: null, filling: false, trail: null});
const GB_STAMP = {data: null, n: 0, r: 0, turn: 0, scale: 100};     // (Copy's ground, for Stamp: this session)
const GB_TOOLS = [['raise', 'Raise'], ['lower', 'Lower'], ['smooth', 'Smooth'], ['flatten', 'Flatten'], ['ramp', 'Ramp'],
                  ['erode', 'Erosion'], ['terrace', 'Terrace'], ['noise', 'Noise'], ['smudge', 'Smudge'], ['copy', 'Copy'], ['stamp', 'Stamp'],
                  ['cliffs', 'Cliffs'], ['paint', 'Paint'], ['tint', 'Tint'], ['scatter', 'Scatter']];
const GB_SHAPING = ['raise', 'lower', 'smooth', 'flatten', 'erode', 'terrace', 'noise', 'smudge', 'stamp'];
// (the brush's least radius: the ground tools work on points 128 apart, so 64 is their floor; Scatter places things,
// and a tester wanted a single plant or a tight clump: 8. The card's slider, number box and [ ] keys all follow it)
const GB_SCATTER_MIN = 8;
const gbSizeMin = () => GB.tool === 'scatter' ? GB_SCATTER_MIN : 64;
const gbSizeStep = () => GB.tool === 'scatter' ? 8 : 64;              // (the slider and number box)
const gbKeyStep = () => GB.tool === 'scatter' && GB.size < 128 ? 8 : 64;  // ([ and ]: fine only when small)
function gbSave(){ localStorage.setItem('skyforge-ground', JSON.stringify({tool: GB.back ? GB.back.tool : GB.tool, size: GB.size, strength: GB.strength, follow: GB.follow,
  tex: GB.tex, color: GB.color, density: GB.density, scatter: GB.scatter, step: GB.step, like: GB.back ? GB.back.like : GB.like, rdens: GB.rdens, rarea: GB.rarea,
  meshes: GB.meshes, apart: GB.apart, steep: GB.steep, group: GB.group, level: GB.level, pattern: GB.pattern, erase: GB.erase, fillNot: GB.fillNot || '', fillEdge: GB.fillEdge, fillUnder: GB.fillUnder, smin: GB.smin, smax: GB.smax, sets: gbSets(), set: GB.set || 0})); }
// Scatter presets (a tester, 3 Dec 2026: "save a group of 3 records as Preset 1 and another of 5 as Preset 2" to switch
// between while scattering): GB.sets holds each preset's list, GB.scatter is the one in use (kept in its slot)
function gbSets(){
  const sets = Array.isArray(GB.sets) && GB.sets.length ? GB.sets : [[]];
  GB.set = Math.max(0, Math.min(sets.length - 1, GB.set || 0));
  sets[GB.set] = GB.scatter;
  return (GB.sets = sets);
}
function gbSetUse(n){
  const sets = gbSets();
  if (n >= sets.length){ if (sets.length >= 9) return toast('Nine presets at most'); sets.push([]); n = sets.length - 1; }
  GB.set = n; GB.scatter = sets[n]; gbSave(); gbDraw();
}
function gbSetDrop(n){
  const sets = gbSets();
  if (sets.length < 2){ GB.scatter = sets[0] = []; GB.set = 0; gbSave(); gbDraw(); return; }
  sets.splice(n, 1); GB.set = Math.min(GB.set >= n && GB.set > 0 ? GB.set - 1 : GB.set, sets.length - 1); GB.scatter = sets[GB.set];
  gbSave(); gbDraw(); toast('Preset ' + (n + 1) + ' removed');
}

// ---------- the card ----------
function groundToggle(){ GB.on ? groundOff() : groundOn(); }
// Inside (5 Dec 2026, a tester: "is it possible to make the ground tools also available on interiors?"): Skyrim's
// interiors have no ground (no LAND record: cave and room floors are meshes), so only Scatter works there, on the floor
// pieces; the other tools stay on the card, switched off, saying why. The outside tool and Like wait in GB.back.
const GB_INSIDE_WHY = 'Interiors have no ground in Skyrim: their floors are meshes. Inside, only Scatter works (on the floor pieces)';
function gbInside(){ return !OUT.world; }
function gbEnterMode(){
  if (gbInside() && !GB.back){ GB.back = {tool: GB.tool, like: GB.like}; GB.tool = 'scatter'; GB.like = ''; gbRampClear(); }
  else if (!gbInside() && GB.back){ GB.tool = GB.back.tool; GB.like = GB.back.like; GB.back = null; }
  GB.mode = gbInside() ? 'in' : 'out';
}
async function groundOn(){
  if (!OUT.world && !S.openCell){ toast('Open a place first: outside, the Ground brush shapes the land; inside, it scatters on the floors'); return; }
  GB.on = true; W.tool = GROUND_TOOL;
  gbEnterMode();
  $('t-ground').classList.add('on');
  $('gb').classList.add('on');
  gbDraw();
  if (!GB.texes && !gbInside()){
    // (the game's own first, then the DLC's and Creation Club's, each by name; one retry if the first ask is dropped)
    const official = k => /^(skyrim|update|dawnguard|hearthfires|dragonborn)\.esm:/i.test(k) ? 0 : 1;
    for (let tries = 0; tries < 2 && !GB.texes; tries++){
      try { GB.texes = (await get('/api/landtex')).sort((a, b) => official(a.key) - official(b.key) || a.edid.localeCompare(b.edid)); }
      catch (e){ if (tries) toast('Couldn\'t read the landscape textures: ' + e.message); }
    }
  }
  gbDraw();
}
function groundOff(){
  GB.on = false; if (W.tool === GROUND_TOOL) W.tool = null;
  $('t-ground').classList.remove('on'); $('gb').classList.remove('on');
  if (GB.ring){ W.scene.remove(GB.ring); GB.ring = null; }
  gbRampClear();
  if (GB.back){ GB.tool = GB.back.tool; GB.like = GB.back.like; GB.back = null; }
}
function gbDraw(){
  const box = $('gb');
  if (GB.tool === 'scatter') gbFeetAsk();
  const tex = (GB.texes || []).find(t => t.key === GB.tex);
  const strengthy = [...GB_SHAPING, 'paint', 'tint'].includes(GB.tool), inside = gbInside();
  const notes = {raise: 'Ctrl: lower instead', lower: 'Ctrl: raise instead', flatten: 'To the height where the stroke began',
    ramp: GB.ramp ? 'Now click where the slope ends' : 'Click where the slope starts, then where it ends',
    tint: 'Ctrl: back to plain · the eyedropper (or Shift+click) takes the ground\'s colour',
    paint: GB.picking === 'paint' ? 'Click the ground: its texture is taken' : 'The eyedropper (or Shift+click) takes the texture under the brush',
    smooth: '', scatter: !GB.like ? (GB.erase ? 'Drag over what to take away: the list’s records' : 'Pick records in the Object Window, then + Add · Ctrl+drag erases') : GB.rarea === 'brush' ? 'Drag over the ground' : 'Click the ground: the cells round it', erode: 'Steep ground slumps, hollows deepen',
    terrace: 'Steps of this height', cliffs: 'Click: rock on the steep ground under the brush',
    noise: 'Rough the ground up; Ctrl: smooth it', smudge: 'Drag: the ground’s shape goes along with the brush',
    copy: 'Click: the ground under the brush is copied (any world, the game’s too)',
    stamp: GB_STAMP.data ? 'Click: the copied ground laid here, blended at its edge' : 'Copy some ground first'};
  if (!CARDWIN.gb) cardWindow(box, 'gb', 'Ground', 'terrain', groundOff);
  box.innerHTML = `<div class="gb-h">${icon('terrain')}<b>Ground</b><span class="sp"></span>${cardDockBtn('gb')}<button class="ib" data-gb="close" title="Close">${icon('x')}</button></div>` +
    `<div class="gb-tools">${GB_TOOLS.map(([k, l]) => `<button class="${GB.tool === k ? 'on' : ''}" data-tool="${k}"${inside && k !== 'scatter' ? ` disabled title="${GB_INSIDE_WHY}"` : ''}>${l}</button>`).join('')}</div>` +
    `<label class="gb-row"><span>Size</span><input type="range" min="${gbSizeMin()}" max="4096" step="${gbSizeStep()}" value="${GB.size}" data-gb="size"><input type="number" min="${gbSizeMin()}" max="8192" step="${gbSizeStep()}" value="${GB.size}" data-gb="sizen" title="Radius in game units (ground points are 128 apart; Scatter goes down to ${GB_SCATTER_MIN} for a single plant)"></label>` +
    (strengthy ? `<label class="gb-row"><span>Strength</span><input type="range" min="1" max="10" value="${GB.strength}" data-gb="strength"><b class="gb-v">${GB.strength}</b></label>` : '') +
    // (the eyedropper, as Morrowind Workshop's 💧 Pick: the next click on the ground takes its texture or colour;
    // Shift+click does it any time. A tester asked for one, 30 Nov 2026: Shift+click alone wasn't found)
    (GB.tool === 'paint' ? `<div class="gb-row"><span>Texture</span><b class="gb-tex" title="${esc(tex ? tex.tex : '')}">${esc(tex ? tex.edid : 'pick one')}</b>` +
      `<button class="ib gb-drop${GB.picking === 'paint' ? ' on' : ''}" data-gb="pick" title="Eyedropper: click the ground to paint with its texture (or Shift+click it any time)">${icon('dropper')}</button></div>` +
      `<div class="filter">${icon('search')}<input data-gb="find" placeholder="Landscape textures…" value="${esc(GB.q)}" spellcheck="false"></div>` +
      `<div class="gb-list">${(GB.texes || []).filter(t => !GB.q || (t.edid + ' ' + t.tex).toLowerCase().includes(GB.q)).slice(0, 250).map(t =>
        `<div class="wm-row${t.key === GB.tex ? ' on' : ''}" data-tex="${esc(t.key)}" title="${esc(t.edid + ' · ' + t.tex)}"><span>${esc(t.edid)}</span></div>`).join('') || '<div class="empty-note">Loading…</div>'}</div>` : '') +
    (GB.tool === 'stamp' ? `<label class="gb-row"><span>Turn °</span><input type="number" min="0" max="359" step="15" value="${GB_STAMP.turn}" data-gb="sturn" title="Turned this much clockwise"></label>` +
      `<label class="gb-row"><span>Height %</span><input type="number" min="-300" max="300" step="10" value="${GB_STAMP.scale}" data-gb="sscale" title="100: as copied; 50: half as tall; -100: upside down"></label>` : '') +
    (GB.tool === 'terrace' ? `<label class="gb-row"><span>Step</span><input type="range" min="32" max="1024" step="16" value="${GB.step}" data-gb="step"><input type="number" value="${GB.step}" data-gb="stepn"></label>` : '') +
    (GB.tool === 'tint' ? `<div class="gb-row"><span>Colour</span><input type="color" value="${GB.color}" data-gb="color">` +
      `<button class="ib gb-drop${GB.picking === 'tint' ? ' on' : ''}" data-gb="pick" title="Eyedropper: click the ground to take its colour (or Shift+click it any time)">${icon('dropper')}</button></div>` : '') +
    (GB.tool === 'scatter' && !inside ? gbLikeRow() : '') +
    (GB.tool === 'scatter' && GB.like ? `<div class="gb-row"><span>Area</span><div class="gb-areas">${GB_AREAS.map(([k, l, t]) =>
        `<button class="${GB.rarea === k ? 'on' : ''}" data-ra="${k}" title="${esc(t)}">${l}</button>`).join('')}</div></div>` +
      `<label class="gb-row" title="1: as thick as the game has the region, slope by slope"><span>How thick</span><input type="range" min="0.25" max="2" step="0.05" value="${GB.rdens}" data-gb="rdens"><b class="gb-v">${GB.rdens}</b></label>` +
      `<div class="gb-row gb-said" id="gb-said">${GB.said ? esc(GB.said) : ''}</div>` : '') +
    (GB.tool === 'scatter' && !GB.like ? `<div class="gb-row"><span>Brush</span><div class="gb-areas"><button class="${GB.erase ? '' : 'on'}" data-se="0" title="Scatter what's in the list">Scatter</button><button class="${GB.erase ? 'on' : ''}" data-se="1" title="Take away what's in the list under the brush (Ctrl+drag does it too)">Erase</button></div></div>` +
      `<label class="gb-row"><span>Pattern</span><select data-gb="pattern">${GB_PATTERNS.map(([k, l, t]) => `<option value="${k}" title="${esc(t)}"${(GB.pattern || 'default') === k ? ' selected' : ''}>${l}</option>`).join('')}</select></label>` +
      `<label class="gb-row" title="Each thing gets a size picked at random between these (1 = as made; 0.5 = half as big). Both empty: the pattern's own sizes"><span>Size</span><input type="number" min="0.1" max="10" step="0.05" placeholder="auto" value="${GB.smin ?? ''}" data-gb="smin"><b class="gb-to">to</b><input type="number" min="0.1" max="10" step="0.05" placeholder="auto" value="${GB.smax ?? ''}" data-gb="smax"></label>` +
      `<label class="gb-row"><span>How thick</span><input type="range" min="1" max="10" value="${GB.density}" data-gb="density"><b class="gb-v">${GB.density}</b></label>` +
      (inside ? '' : `<label class="gb-row" title="On: what you scatter stands on whatever is highest there: the ground, or rocks, cliffs, ground and cave meshes (steep faces skipped). Off: the landscape only"><span>On meshes</span><input type="checkbox" data-gb="meshes" ${GB.meshes !== false ? 'checked' : ''}></label>`) +
      `<label class="gb-row" title="On: only at the height where you click: click the ground and a balcony or roof above stays empty; click the balcony and only the balcony fills. Steps up to ${GB_LEVEL_UP} and down to ${GB_LEVEL_DOWN} count as the same level"><span>Same level</span><input type="checkbox" data-gb="level" ${GB.level ? 'checked' : ''}></label>` +
      `<label class="gb-row" title="On: nothing you scatter lands on another of what's in the list, placed before or in this stroke: the brush fills the gaps instead"><span>Not on each other</span><input type="checkbox" data-gb="apart" ${GB.apart ? 'checked' : ''}></label>` +
      `<label class="gb-row" title="On: steep faces are scattered on too (a roof's slope, a cliff's side), up to near upright walls. Off: nothing steeper than 55°"><span>Steep faces too</span><input type="checkbox" data-gb="steep" ${GB.steep ? 'checked' : ''}></label>` +
      `<label class="gb-row" title="On: what you scatter, every stroke, joins one group in the Groups tab, to select, hide or take out together. Switching it off and on starts a new group"><span>Group what's scattered</span><input type="checkbox" data-gb="group" ${GB.group ? 'checked' : ''}></label>` +
      `<div class="gb-row"><span>Preset</span><div class="gb-areas gb-sets">${gbSets().map((l, n) =>
        `<button class="${n === GB.set ? 'on' : ''}" data-set="${n}" title="Preset ${n + 1}: ${esc(l.map(e => e.edid).join(', ') || 'empty')} · right-click: remove it">${n + 1}</button>`).join('')}` +
        `<button data-set="new" title="A new preset with a list of its own">${icon('plus')}</button></div></div>` +
      `<div class="gb-list">${GB.scatter.map((s, n) => `<div class="wm-row"><span>${esc(s.edid)}</span>${s.w ? `<em class="gb-w">${s.w}</em>` : ''}<button class="ib" data-scdel="${n}">${icon('x')}</button></div>`).join('') || '<div class="empty-note">Nothing to scatter yet</div>'}</div>` +
      `<div class="gb-btns">${inside ? `<button data-gb="scgrow" title="The rubble, stones, bones, mushrooms and scrap that lie on the floors of the game's interiors built of the same pieces as this one, as often as they lie there">What lies here</button>`
        : `<button data-gb="scgrow" title="The trees, plants and rocks placed in the cells round you, as often as they grow there">What grows here</button>`}` +
      `<button data-gb="scadd" title="The record picked in the Object Window">${icon('plus')} Picked record</button>` +
      `<button data-gb="scfill" title="Fill the selected thing (a planter, a ledge, a stone ring) with what's in the list: its whole top, by the Pattern and How thick above, as the brush lays it. One Undo">Fill</button></div>` +
      `<label class="gb-row" title="On: Fill keeps each thing's whole footprint on the top, so nothing hangs over an edge or floats there"><span>Fill: keep off edges</span><input type="checkbox" data-gb="filledge" ${GB.fillEdge !== false ? 'checked' : ''}></label>` +
      (inside ? '' : `<label class="gb-row" title="On: Fill leaves out the parts of the thing that are under the ground"><span>Fill: not under the ground</span><input type="checkbox" data-gb="fillunder" ${GB.fillUnder !== false ? 'checked' : ''}></label>`) +
      `<label class="gb-row" title="Fill leaves out the parts of the thing drawn with a texture whose name has one of these words: slab keeps a road's paving clear and fills the dirt beside it. Several words with spaces between"><span>Fill: not on</span><input type="text" data-gb="fillnot" value="${esc(GB.fillNot || '')}" placeholder="texture words" spellcheck="false"></label>` : '') +
    ([...GB_SHAPING, 'ramp'].includes(GB.tool) ? `<label class="gb-row"><input type="checkbox" data-gb="follow" ${GB.follow ? 'checked' : ''}> Things on the ground move with it</label>` : '') +
    `<div class="gb-row gb-hide" id="gb-hide"></div>` +
    `<div class="note">${inside ? 'Inside: Scatter on the floor pieces · ' : ''}${esc(notes[GB.tool] || '')}${notes[GB.tool] ? ' · ' : ''}[ ] size · each stroke is one Undo</div>`;
  box.querySelector('[data-gb="close"]').onclick = groundOff;
  for (const b of box.querySelectorAll('[data-tool]')) b.onclick = () => { GB.tool = b.dataset.tool; GB.size = Math.max(gbSizeMin(), GB.size); gbRampClear(); gbSave(); gbDraw(); };
  for (const r of box.querySelectorAll('[data-tex]')) r.onclick = () => { GB.tex = r.dataset.tex; gbSave(); gbDraw(); };
  for (const b of box.querySelectorAll('[data-set]')){
    b.onclick = () => gbSetUse(b.dataset.set === 'new' ? 99 : +b.dataset.set);
    if (b.dataset.set !== 'new') b.oncontextmenu = e => { e.preventDefault(); gbSetDrop(+b.dataset.set); };
  }
  for (const b of box.querySelectorAll('[data-scdel]')) b.onclick = () => { GB.scatter.splice(+b.dataset.scdel, 1); gbSave(); gbDraw(); };
  const drop = box.querySelector('[data-gb="pick"]');
  if (drop) drop.onclick = () => { GB.picking = GB.picking === GB.tool ? null : GB.tool; gbDraw(); };
  const grow = box.querySelector('[data-gb="scgrow"]');
  if (grow) grow.onclick = () => inside ? gbWhatLies() : gbWhatGrows();
  const fillb = box.querySelector('[data-gb="scfill"]');
  if (fillb) fillb.onclick = () => gbFill();
  const add = box.querySelector('[data-gb="scadd"]');
  if (add) add.onclick = () => {
    const tr = $('obj-list').querySelector('tr.on');
    if (!tr){ toast('Pick a record in the Object Window first (a rock, a plant, a tree…)'); return; }
    if (GB.scatter.some(s => s.key === tr.dataset.key)) return;
    GB.scatter.push({key: tr.dataset.key, edid: tr.cells[0].textContent}); GB.scatter = GB.scatter.slice(-8); gbSave(); gbDraw();
    // (none of the game's 950,610 placements is a grass record: the game grows grass from the ground's textures, so a
    // placed one may not show in Skyrim; measured 3 Dec 2026, not tried in the game)
    if ((tr.dataset.type || S.kind) === 'GRAS')
      toast('Grass records aren’t placed things in Skyrim: the game grows grass from the ground’s texture. Placed like this it may not show in the game; Paint a grassy texture, or scatter a plant (TREE, STAT) instead.', 'warn', 9000);
  };
  const on = (k, fn) => { const el = box.querySelector(`[data-gb="${k}"]`); if (el) el.oninput = fn; };
  on('size', e => { GB.size = +e.target.value; box.querySelector('[data-gb="sizen"]').value = GB.size; gbSave(); });
  on('sizen', e => { GB.size = Math.max(gbSizeMin(), Math.min(8192, +e.target.value || gbSizeMin())); e.target.value = GB.size; box.querySelector('[data-gb="size"]').value = GB.size; gbSave(); });
  on('strength', e => { GB.strength = +e.target.value; e.target.nextElementSibling.textContent = GB.strength; gbSave(); });
  on('sturn', e => { GB_STAMP.turn = +e.target.value || 0; });
  on('sscale', e => { GB_STAMP.scale = +e.target.value; });
  on('step', e => { GB.step = +e.target.value; box.querySelector('[data-gb="stepn"]').value = GB.step; gbSave(); });
  on('stepn', e => { GB.step = Math.max(16, Math.min(4096, +e.target.value || 16)); box.querySelector('[data-gb="step"]').value = GB.step; gbSave(); });
  on('density', e => { GB.density = +e.target.value; e.target.nextElementSibling.textContent = GB.density; gbSave(); });
  on('rdens', e => { GB.rdens = +e.target.value; e.target.nextElementSibling.textContent = GB.rdens; gbSave(); });
  on('meshes', e => { GB.meshes = e.target.checked; gbSave(); });
  on('apart', e => { GB.apart = e.target.checked; gbSave(); });
  const sizeIn = k => e => { const v = parseFloat(e.target.value); GB[k] = v > 0 ? Math.min(10, v) : null; gbSave(); };
  on('smin', sizeIn('smin')); on('smax', sizeIn('smax'));
  on('filledge', e => { GB.fillEdge = e.target.checked; gbSave(); });
  on('fillnot', e => { GB.fillNot = e.target.value; gbSave(); });
  on('fillunder', e => { GB.fillUnder = e.target.checked; gbSave(); });
  on('steep', e => { GB.steep = e.target.checked; gbSave(); });
  on('group', e => { GB.group = e.target.checked; GB.groupAt = null; gbSave(); });
  on('level', e => { GB.level = e.target.checked; gbSave(); });
  on('pattern', e => { GB.pattern = e.target.value; gbSave(); });
  for (const b of box.querySelectorAll('[data-se]')) b.onclick = () => { GB.erase = b.dataset.se === '1'; gbSave(); gbDraw(); };
  const like = box.querySelector('[data-gb="like"]');
  if (like) like.onchange = () => { GB.like = like.value; GB.said = ''; gbSave(); gbDraw(); };
  const learn = box.querySelector('[data-gb="learn"]');
  if (learn) learn.onclick = async () => { await lgLearn(); GB.regions = null; gbDraw(); };
  for (const b of box.querySelectorAll('[data-ra]')) b.onclick = () => { GB.rarea = b.dataset.ra; gbSave(); gbDraw(); };
  if (GB.tool === 'scatter' && !GB.regions && !inside) gbRegions();
  on('color', e => { GB.color = e.target.value; gbSave(); });
  on('find', e => { GB.q = e.target.value.toLowerCase(); const pos = e.target.selectionStart; gbDraw(); const f = box.querySelector('[data-gb="find"]'); f.focus(); f.setSelectionRange(pos, pos); });
  const fo = box.querySelector('[data-gb="follow"]'); if (fo) fo.onchange = e => { GB.follow = e.target.checked; gbSave(); };
}
addEventListener('keydown', e => {
  if (!GB.on || typing(e)) return;
  if (e.key === '[' || e.key === ']'){
    const st = gbKeyStep(), up = e.key === ']', next = GB.size * (up ? 1.25 : 0.8);
    GB.size = Math.max(gbSizeMin(), Math.min(8192, (up ? Math.ceil(next / st) : Math.floor(next / st)) * st));
    gbSave(); gbDraw();
  }
  if (e.key === 'Escape' && GB.ramp){ gbRampClear(); gbDraw(); }
  // U: show or hide (in game) the quarter of ground under the brush, without reaching for the card
  if ((e.key === 'u' || e.key === 'U') && !e.ctrlKey && !e.altKey && GB.hoverPoint){
    const at = gbQuarterAt(GB.hoverPoint);
    if (at && at.c.data.cell){ e.preventDefault(); gbHideToggle(at.c, at.q); }
  }
});
// (the card follows the place: opening an interior from outside (or back) switches it to that place's tools)
(() => {
  const _open = openCellView;
  openCellView = async function(){
    const r = await _open.apply(this, arguments);
    if (GB.on && GB.mode !== (gbInside() ? 'in' : 'out')){ GB.stroke = null; gbEnterMode(); gbDraw(); }
    return r;
  };
})();

// ---------- the ground's points, across cells ----------
// (only cells whose ground can be changed: their own LAND, or the parent world's they borrow)
function gbCells(){ return [...OUT.cells.values()].filter(c => c.data && c.data.land && c.data.land_cell); }
function gbCellAt(x, y){ return OUT.cells.get(Math.floor(x / CELL) + ',' + Math.floor(y / CELL)); }
function gbHeight(x, y){
  const c = gbCellAt(x, y); if (!c || !c.data || !c.data.land) return null;
  const h = c.data.land.h, fx = (x - c.x * CELL) / 128, fy = (y - c.y * CELL) / 128;
  const c0 = Math.min(31, Math.floor(fx)), r0 = Math.min(31, Math.floor(fy)), tx = fx - c0, ty = fy - r0;
  const p = (r, k) => h[r * 33 + k];
  return (p(r0, c0) * (1 - tx) + p(r0, c0 + 1) * tx) * (1 - ty) + (p(r0 + 1, c0) * (1 - tx) + p(r0 + 1, c0 + 1) * tx) * ty;
}
function gbPoints(px, py, R){
  const out = [];
  for (const c of gbCells()){
    const x0 = c.x * CELL, y0 = c.y * CELL;
    if (px + R < x0 || px - R > x0 + CELL || py + R < y0 || py - R > y0 + CELL) continue;
    for (let r = 0; r < 33; r++) for (let k = 0; k < 33; k++){
      const x = x0 + k * 128, y = y0 + r * 128, d = Math.hypot(x - px, y - py);
      if (d > R) continue;
      const f = 1 - d / R;
      out.push([c, r * 33 + k, x, y, f * f * (3 - 2 * f)]);
    }
  }
  return out;
}
function gbPointsQuarter(c, q, px, py, R){
  const out = [], x0 = c.x * CELL + (q & 1) * 2048, y0 = c.y * CELL + (q >> 1) * 2048;
  if (px + R < x0 || px - R > x0 + 2048 || py + R < y0 || py - R > y0 + 2048) return out;
  for (let r = 0; r < 17; r++) for (let k = 0; k < 17; k++){
    const x = x0 + k * 128, y = y0 + r * 128, d = Math.hypot(x - px, y - py);
    if (d > R) continue;
    const f = 1 - d / R;
    out.push([c, r * 17 + k, x, y, f * f * (3 - 2 * f)]);
  }
  return out;
}

// ---------- strokes ----------
// (the brush looks at the ground alone, through whatever stands on it)
function gbHit(e){
  if (gbOnMeshes()){                      // (Scatter on meshes: the brush follows rocks, cliffs, cave floors too)
    const hit = ray(e).intersectObjects(gbSurfaces(), true).find(h => gbSolid(h.object));
    return hit ? {point: hit.point} : null;
  }
  if (!W.lands || !W.lands.size) return null;
  const hit = ray(e).intersectObjects([...W.lands], true)[0];
  return hit ? {point: hit.point} : null;
}
// ---------- Scatter on meshes (a tester, 30 Nov 2026: "can be used on mesh like mesh ground or cliff?") ----------
// With On meshes (Scatter only, on by default), what's scattered stands on whatever is highest at its spot: the
// landscape, or a solid placed thing (rocks, cliffs, ground and cave meshes); steep faces are skipped.
const GB_STEEP = 0.57;                    // (cos 55°: a face steeper than this isn't stood on)
const GB_STEEP_TOO = 0.12;               // (Steep faces too: up to about 83°, roofs and cliff sides; not upright walls)
const gbSteep = () => GB.steep ? GB_STEEP_TOO : GB_STEEP;
function gbOnMeshes(){ return GB.tool === 'scatter' && (!!(GB.stroke && GB.stroke.fill) || gbInside() || (!GB.like && GB.meshes !== false)); }
// (inside: the room's own pieces only (architecture, dungeon and landscape meshes), not a static shelf or table)
const GB_ARCH = /^(meshes[\\/])?(dlc0\d[\\/])?(architecture|dungeons|landscape)[\\/]/i;
function gbSurfaces(){
  // (statics only: rocks, cliffs, ground, street and building meshes. Not trees, shrubs and plants (TREE, FLOR: a
  // fern on a tree's crown, measured in Whiterun), not furniture, containers or things that move)
  const things = (typeof visibleGroups === 'function' ? visibleGroups() : []).filter(g => {
    const t = g.userData.thing;
    if (!t || !['STAT', 'MSTT'].includes(t.type) || t.marker || t.fx || t.state === 'removed') return false;
    return t.type === 'STAT' && !gbInside() || GB_ARCH.test(t.model || '');
  });
  return things.concat(W.lands ? [...W.lands] : []);
}
function gbSolid(o){
  const m = o.material;
  return !(m && (m.transparent || (m.userData && m.userData.fx)));
}
// (the highest solid, not-too-steep surface under (x, y) that is at most GB_REACH above the brush's own point (near):
// rocks, steps and ground meshes the stroke passes over, not a roof towering above it; null when there is none)
const GB_REACH = 400;
// (inside a lower one: from 400 up a cave's ray starts above its ceiling and lands on the rock's top. A floor rising
// more than this within the brush is a slope too steep to scatter on anyway)
const GB_REACH_IN = 150;
function gbTopZ(x, y, near){
  const from = new T.Vector3(x, y, near === undefined ? 100000 : near + (gbInside() ? GB_REACH_IN : GB_REACH));
  const hits = new T.Raycaster(from, new T.Vector3(0, 0, -1), 0, 8000).intersectObjects(GB.surfaces || gbSurfaces(), true);
  for (const h of hits){
    if (!h.face || !gbSolid(h.object)) continue;
    const n = h.face.normal.clone().transformDirection(h.object.matrixWorld);
    if (Math.abs(n.z) < gbSteep()) continue;
    return h.point.z;
  }
  return null;
}
// (the texture of the face gbTopZ would land on there, lower case; '' when it has none)
function gbTopTex(x, y, near){
  const from = new T.Vector3(x, y, near === undefined ? 100000 : near + (gbInside() ? GB_REACH_IN : GB_REACH));
  const hits = new T.Raycaster(from, new T.Vector3(0, 0, -1), 0, 8000).intersectObjects(GB.surfaces || gbSurfaces(), true);
  for (const h of hits){
    if (!h.face || !gbSolid(h.object)) continue;
    const n = h.face.normal.clone().transformDirection(h.object.matrixWorld);
    if (Math.abs(n.z) < gbSteep()) continue;
    const m = Array.isArray(h.object.material) ? h.object.material[h.face.materialIndex || 0] : h.object.material;
    return String((m && m.userData && m.userData.tex) || '').toLowerCase();
  }
  return '';
}
// Same level (a tester, 7 Dec 2026: "so if there is a building with a higher balcony, the scatter won't fill the
// balcony"): the surface clicked is a height over the ground under it; each spot takes the first surface found within
// GB_LEVEL_UP above and GB_LEVEL_DOWN below that same height over its own ground (so it follows a slope), else nothing.
// Inside, where there's no ground, the clicked height itself.
const GB_LEVEL_UP = 64, GB_LEVEL_DOWN = 128;
function gbLevelZ(x, y, at){
  const g0 = gbInside() ? null : gbHeight(at.x, at.y), g = gbInside() ? null : gbHeight(x, y);
  const base = g0 === null || g === null ? at.z : g + (at.z - g0);
  const from = new T.Vector3(x, y, base + GB_LEVEL_UP);
  const hits = new T.Raycaster(from, new T.Vector3(0, 0, -1), 0, GB_LEVEL_UP + GB_LEVEL_DOWN).intersectObjects(GB.surfaces || gbSurfaces(), true);
  for (const h of hits){
    if (!h.face || !gbSolid(h.object)) continue;
    const n = h.face.normal.clone().transformDirection(h.object.matrixWorld);
    if (Math.abs(n.z) < gbSteep()) continue;
    return h.point.z;
  }
  return null;
}
// (Cliffs: the game's cliff pieces on every face under the brush steeper than scree lies, as its mountainsides have
// them; slopeserve.cliffs. One click = one Undo)
async function gbCliffs(p){
  if (!OUT.world) return toast('Cliffs go on the ground outside');
  const r = await busy('Placing cliffs', () => post('/api/ground/cliffs', {world: OUT.world, at: [Math.round(p.x), Math.round(p.y)], r: GB.size}));
  if (r.error) return fail(r.error);
  toast(r.walls + ' cliff pieces (' + r.kit.join(', ') + ')', 'ok');
  await refresh(r.keys);
}
const GROUND_TOOL = {
  down(e){
    if (gbInside() && !S.openCell) return false;          // (no place open: the start card)
    if (GB.mode && GB.mode !== (gbInside() ? 'in' : 'out')){ gbEnterMode(); gbDraw(); }
    const h = gbHit(e); if (!h) return false;
    if ((e.shiftKey || GB.picking === GB.tool) && (GB.tool === 'paint' || GB.tool === 'tint')){ GB.picking = null; gbPick(h.point); return true; }
    if (GB.tool === 'ramp'){ gbRampClick(h.point); return true; }
    if (GB.tool === 'cliffs'){ gbCliffs(h.point); return true; }
    if (GB.tool === 'copy'){ gbCopy(h.point); return true; }
    if (GB.tool === 'stamp' && !GB_STAMP.data){ toast('Copy some ground first: the Copy tool, then click'); return true; }
    if (GB.tool === 'scatter' && GB.like){
      if (GB.filling){ toast('Still scattering the last one'); return true; }
      if (GB.rarea !== 'brush'){ gbRegionFill(gbCellsRound(h.point)); return true; }
      GB.stroke = {region: true, pts: [[Math.round(h.point.x), Math.round(h.point.y)]], last: 0};
      gbTrail();
      return true;
    }
    if (GB.tool === 'scatter' && (GB.erase || e.ctrlKey)){
      if (!GB.scatter.length){ toast('Add what to erase to the list first: pick it in the Object Window, then + Picked record'); return true; }
      GB.stroke = {erase: true, keys: new Set(), last: 0};
      gbErase(h.point);
      return true;
    }
    if (GB.tool === 'scatter'){
      if (!GB.scatter.length){ toast('Add something to scatter first: pick it in the Object Window, then + Add'); return true; }
      GB.stroke = {scatter: true, items: [], last: 0, lastAt: null};
      gbFeetAsk();
      GB.surfaces = gbOnMeshes() ? gbSurfaces() : null;        // (gathered once a stroke)
      gbScatter(h.point);
      return true;
    }
    if (GB.tool === 'paint' && !GB.tex){ toast('Pick a texture first (or Shift+click the ground to take its)'); return true; }
    GB.stroke = {cells: new Map(), level: gbHeight(h.point.x, h.point.y), ctrl: e.ctrlKey, last: 0, before: new Map()};
    gbApply(h.point);
    return true;
  },
  move(e){
    if (!GB.stroke) return;
    const now = performance.now(); if (now - GB.stroke.last < 40) return;
    GB.stroke.last = now;
    const h = gbHit(e); if (!h) return;
    if (GB.stroke.region){
      const s = GB.stroke, l = s.pts[s.pts.length - 1];
      if (Math.hypot(h.point.x - l[0], h.point.y - l[1]) >= GB.size / 3){ s.pts.push([Math.round(h.point.x), Math.round(h.point.y)]); gbTrail(); }
      gbRing(e);
      return;
    }
    if (GB.tool === 'stamp') return;                       // (a stamp is laid once a click)
    GB.stroke.erase ? gbErase(h.point) : GB.stroke.scatter ? gbScatter(h.point) : gbApply(h.point);
  },
  up(){ if (GB.stroke) gbCommit(); },
  hover(e){ gbRing(e); },
};
function gbTouch(c){
  const s = GB.stroke;
  if (!s.cells.has(c)) s.cells.set(c, true);
  c.groundTouched = true;
  if (!s.before.has(c)) s.before.set(c, JSON.parse(JSON.stringify(c.data.land)));
}
function gbApply(at){
  const R = GB.size, s = GB.stroke, k = GB.strength / 10, touched = new Set();
  if (['raise', 'lower', 'smooth', 'flatten'].includes(GB.tool)){
    const pts = gbPoints(at.x, at.y, R);
    const sign = (GB.tool === 'raise') !== s.ctrl ? 1 : -1;
    const next = pts.map(([c, i, x, y, f]) => {
      const h = c.data.land.h[i];
      if (GB.tool === 'raise' || GB.tool === 'lower') return h + sign * f * k * 40;
      if (GB.tool === 'flatten') return h + (s.level - h) * f * k * 0.5;
      const n = [[128, 0], [-128, 0], [0, 128], [0, -128]].map(([dx, dy]) => gbHeight(x + dx, y + dy)).filter(v => v !== null);
      return n.length ? h + (n.reduce((a, b) => a + b, 0) / n.length - h) * f * k : h;
    });
    pts.forEach(([c, i], n) => { if (!touched.has(c)){ touched.add(c); gbTouch(c); } c.data.land.h[i] = Math.round(next[n] * 100) / 100; });
    gbLimitSteps(pts);
  } else if (GB.tool === 'erode' || GB.tool === 'terrace'){
    gbShape(at, R, k, touched);
  } else if (GB.tool === 'noise' || GB.tool === 'smudge' || GB.tool === 'stamp'){
    gbMore(at, R, k, touched, s);
  } else if (GB.tool === 'paint'){
    const tex = GB.texes.find(t => t.key === GB.tex);
    for (const c of gbCells()) for (let q = 0; q < 4; q++){
      for (const [cc, i, , , f] of gbPointsQuarter(c, q, at.x, at.y, R)){
        if (!touched.has(cc)){ touched.add(cc); gbTouch(cc); }
        gbPaintPoint(cc.data.land.q[q], i, tex, f * k * 0.6);
      }
    }
  } else if (GB.tool === 'tint'){
    const want = s.ctrl ? [255, 255, 255] : [1, 3, 5].map(o => parseInt(GB.color.substr(o, 2), 16));
    for (const [c, i, , , f] of gbPoints(at.x, at.y, R)){
      if (!touched.has(c)){ touched.add(c); gbTouch(c); }
      const L = c.data.land;
      if (!L.c) L.c = 'ff'.repeat(33 * 33 * 3);
      let hex = '';
      const cur = [0, 1, 2].map(j => parseInt(L.c.substr((i * 3 + j) * 2, 2), 16));
      for (let j = 0; j < 3; j++) hex += Math.round(cur[j] + (want[j] - cur[j]) * f * k * 0.5).toString(16).padStart(2, '0');
      L.c = L.c.slice(0, i * 6) + hex + L.c.slice(i * 6 + 6);
    }
  }
  for (const c of touched) landRebuild(c);
}
// Noise: smooth value noise in three sizes (512, 256, 128 across) added under the brush (Ctrl: drawn towards the
// neighbours' mean instead). Smudge: each point takes the height from where the brush was a moment ago, so a drag
// carries the ground's shape along. Stamp: copied ground (GB_STAMP, relative to its middle's height) laid round the
// click's own height, turned and scaled as set, blended out over its outer third. Every point is worked out from the
// heights before this dab, then all written; steps kept within what the game saves.
function gbHash(i, j, o){ let h = (i * 374761393 + j * 668265263 + o * 2147483647) | 0; h = (h ^ (h >>> 13)) * 1274126177 | 0; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
function gbNoise(x, y){
  let v = 0;
  for (const [L, a, o] of [[512, 1, 1], [256, 0.5, 2], [128, 0.25, 3]]){
    const fx = x / L, fy = y / L, i = Math.floor(fx), j = Math.floor(fy), tx = fx - i, ty = fy - j;
    const sx = tx * tx * (3 - 2 * tx), sy = ty * ty * (3 - 2 * ty);
    const n = (a0, b0) => gbHash(i + a0, j + b0, o) * 2 - 1;
    v += a * ((n(0, 0) * (1 - sx) + n(1, 0) * sx) * (1 - sy) + (n(0, 1) * (1 - sx) + n(1, 1) * sx) * sy);
  }
  return v / 1.75;
}
function gbMore(at, R, k, touched, s){
  const pts = s && GB.tool === 'stamp' ? gbPoints(at.x, at.y, GB_STAMP.r) : gbPoints(at.x, at.y, R);
  const hs = pts.map(([, , x, y]) => gbHeight(x, y));
  let base = 0;
  if (GB.tool === 'stamp'){ const known = hs.filter(v => v !== null); base = gbHeight(at.x, at.y) ?? (known.reduce((a, b) => a + b, 0) / (known.length || 1)); }
  const prev = s.prevAt || at; s.prevAt = {x: at.x, y: at.y};
  const dx = at.x - prev.x, dy = at.y - prev.y;
  if (GB.tool === 'smudge' && Math.hypot(dx, dy) < 8) return;
  const t = -GB_STAMP.turn * Math.PI / 180, ct = Math.cos(t), st = Math.sin(t), sc = GB_STAMP.scale / 100;
  const next = [];
  pts.forEach(([c, i, x, y, f], n) => {
    const h = hs[n]; if (h === null) return;
    let want = h;
    if (GB.tool === 'noise'){
      if (s.ctrl){
        const nb = [[128, 0], [-128, 0], [0, 128], [0, -128]].map(([a, b]) => gbHeight(x + a, y + b)).filter(v => v !== null);
        if (nb.length) want = h + (nb.reduce((a, b) => a + b, 0) / nb.length - h) * f * k;
      } else want = h + gbNoise(x, y) * 60 * f * k;
    } else if (GB.tool === 'smudge'){
      const from = gbHeight(x - dx, y - dy);
      if (from !== null) want = h + (from - h) * f * Math.min(1, k * 1.5);
    } else {
      // (the stamp's own offset of this point, turned back into the stamp's frame)
      const ox = x - at.x, oy = y - at.y, sxp = ox * ct - oy * st, syp = ox * st + oy * ct;
      const rel = gbStampAt(sxp, syp); if (rel === null) return;
      const d = Math.hypot(ox, oy) / GB_STAMP.r, blend = d < 0.66 ? 1 : Math.max(0, (1 - d) / 0.34);
      want = h + (base + rel * sc - h) * blend * blend * (3 - 2 * blend);
    }
    next.push([c, i, Math.round(want * 100) / 100]);
  });
  for (const [c, i, v] of next){ if (!touched.has(c)){ touched.add(c); gbTouch(c); } c.data.land.h[i] = v; }
  gbLimitSteps(pts);
}
function gbStampAt(x, y){
  const D = GB_STAMP, fx = (x + D.r) / 128, fy = (y + D.r) / 128;
  const i = Math.floor(fx), j = Math.floor(fy);
  if (i < 0 || j < 0 || i + 1 >= D.n || j + 1 >= D.n) return null;
  const tx = fx - i, ty = fy - j, g = (a, b) => D.data[(j + b) * D.n + i + a];
  const v = [g(0, 0), g(1, 0), g(0, 1), g(1, 1)];
  if (v.some(q => q === null)) return null;
  return (v[0] * (1 - tx) + v[1] * tx) * (1 - ty) + (v[2] * (1 - tx) + v[3] * tx) * ty;
}
function gbCopy(p){
  const R = GB.size, n = Math.floor(2 * R / 128) + 1, mid = gbHeight(p.x, p.y);
  if (mid === null) return toast('Click on the ground');
  const data = [];
  let got = 0;
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++){
    const x = p.x - R + i * 128, y = p.y - R + j * 128;
    const h = Math.hypot(x - p.x, y - p.y) <= R + 128 ? gbHeight(x, y) : null;
    data.push(h === null ? null : h - mid); if (h !== null) got++;
  }
  Object.assign(GB_STAMP, {data, n, r: R});
  toast('Copied the ground: ' + Math.round(2 * R) + ' across. Stamp lays it down', 'ok');
  GB.tool = 'stamp'; gbDraw();
}
// Erosion: where the ground is steeper than loose ground lies (about 33°) it slumps, half the excess to its lowest
// neighbour; hollows (lower than the ground round them) are worn a little deeper, as running water would. Terrace:
// the ground is drawn towards flat steps GB.step high, each riser in the top fifth of its step. Every point is worked
// out from the heights as they were before this dab, then all are written (both copies of an edge point agree).
function gbShape(at, R, k, touched){
  const pts = gbPoints(at.x, at.y, R);
  const hs = pts.map(([, , x, y]) => gbHeight(x, y));
  const next = new Map();
  const talus = 128 * Math.tan(33 * Math.PI / 180);
  pts.forEach(([c, i, x, y, f], n) => {
    const h = hs[n]; if (h === null) return;
    let want = h;
    if (GB.tool === 'terrace'){
      const u = h / GB.step, fl = Math.floor(u), fr = u - fl;
      const t = GB.step * (fl + Math.max(0, Math.min(1, (fr - 0.8) / 0.2)) ** 2 * (3 - 2 * Math.max(0, Math.min(1, (fr - 0.8) / 0.2))));
      want = h + (t - h) * f * k * 0.6;
    } else {
      const nb = [[128, 0], [-128, 0], [0, 128], [0, -128]].map(([dx, dy]) => gbHeight(x + dx, y + dy));
      const known = nb.filter(v => v !== null);
      if (!known.length) return;
      const low = Math.min(...known), mean = known.reduce((a, b) => a + b, 0) / known.length;
      let d = 0;
      if (h - low > talus) d -= (h - low - talus) * 0.5;                 // (slumps to the lowest side)
      for (const v of known) if (v - h > talus) d += (v - h - talus) * 0.125;   // (and takes what slumps from above)
      if (mean - h > 4) d -= Math.min(24, (mean - h) * 0.15);              // (hollows wear deeper)
      want = h + d * f * k;
    }
    next.set(c.x + ',' + c.y + ',' + i, [c, i, Math.round(want * 100) / 100]);
  });
  for (const [c, i, v] of next.values()){ if (!touched.has(c)){ touched.add(c); gbTouch(c); } c.data.land.h[i] = v; }
  gbLimitSteps(pts);
}
// The game keeps a cell's heights as steps of at most 127 x 8 from the point before (VHGT): ground steeper than that
// (1,016 in 128) would be saved less steep than the editor shows, and come apart from the cell next door. So a brushed
// point is kept within GB_MAXSTEP of the points round it (a few passes; both copies of an edge point given the same).
const GB_MAXSTEP = 1000;
function gbLimitSteps(pts){
  for (let pass = 0; pass < 3; pass++){
    const want = new Map();
    for (const [c, i, x, y] of pts){
      const h = c.data.land.h[i];
      const nb = [[128, 0], [-128, 0], [0, 128], [0, -128]].map(([dx, dy]) => gbHeight(x + dx, y + dy)).filter(v => v !== null);
      if (!nb.length) continue;
      const lo = Math.max(...nb) - GB_MAXSTEP, hi = Math.min(...nb) + GB_MAXSTEP;
      const v = lo > hi ? (lo + hi) / 2 : Math.max(lo, Math.min(hi, h));
      if (Math.abs(v - h) > 0.01) want.set(x + ',' + y, Math.round(v * 100) / 100);
    }
    if (!want.size) return;
    for (const [c, i, x, y] of pts){ const v = want.get(x + ',' + y); if (v !== undefined) c.data.land.h[i] = v; }
  }
}

// paint one point of a quarter: the texture shows more there, the layers over it less (six layers at most)
function gbPaintPoint(quarter, i, tex, a){
  if (a <= 0) return;
  if (quarter.bkey === tex.key){
    for (const l of quarter.layers) l.a[i] *= (1 - a);
  } else {
    let at = quarter.layers.findIndex(l => l.key === tex.key);
    if (at < 0){
      quarter.layers = quarter.layers.filter(l => l.a.some(v => v > 0.0005));
      if (quarter.layers.length >= 6){
        const sums = quarter.layers.map(l => l.a.reduce((x, y) => x + y, 0));
        quarter.layers.splice(sums.indexOf(Math.min(...sums)), 1);
      }
      quarter.layers.push({tex: tex.tex, key: tex.key, a: new Array(289).fill(0)});
      at = quarter.layers.length - 1;
    }
    const l = quarter.layers[at];
    l.a[i] = Math.min(1, l.a[i] + a * (1 - l.a[i]));
    for (let j = at + 1; j < quarter.layers.length; j++) quarter.layers[j].a[i] *= (1 - a);
  }
  for (const l of quarter.layers) l.a[i] = Math.round(l.a[i] * 1000) / 1000;
}
function gbPick(at){
  const c = gbCellAt(at.x, at.y); if (!c || !c.data.land) return;
  const lx = at.x - c.x * CELL, ly = at.y - c.y * CELL;
  if (GB.tool === 'tint'){
    const i = Math.round(ly / 128) * 33 + Math.round(lx / 128), L = c.data.land;
    GB.color = L.c ? '#' + L.c.substr(i * 6, 6) : '#ffffff';
    toast('Tinting with ' + GB.color);
  } else {
    const q = (lx >= 2048 ? 1 : 0) + (ly >= 2048 ? 2 : 0), quarter = c.data.land.q[q];
    const i = Math.min(16, Math.round((ly - (q >> 1) * 2048) / 128)) * 17 + Math.min(16, Math.round((lx - (q & 1) * 2048) / 128));
    const top = [...quarter.layers].reverse().find(l => l.a[i] > 0.5);
    GB.tex = top ? top.key : quarter.bkey;
    if (GB.tex && GB.texes && !GB.texes.some(t => t.key === GB.tex)) GB.texes.push({key: GB.tex, edid: GB.tex, tex: top ? top.tex : quarter.base});
    toast('Painting with ' + ((GB.texes || []).find(t => t.key === GB.tex) || {edid: GB.tex}).edid);
  }
  gbSave(); gbDraw();
}

// ---------- the Ramp: an even slope between two clicks, as wide as the brush ----------
function gbRampClear(){ if (GB.ramp && GB.ramp.mark) W.scene.remove(GB.ramp.mark); GB.ramp = null; }
function gbRampClick(p){
  const z = gbHeight(p.x, p.y);
  if (!GB.ramp){
    const mark = new T.Mesh(new T.SphereGeometry(24, 12, 8), new T.MeshBasicMaterial({color: 0xffd27a}));
    mark.position.set(p.x, p.y, z + 24); W.scene.add(mark);
    GB.ramp = {a: [p.x, p.y, z], mark};
    gbDraw();
    return;
  }
  const [ax, ay, az] = GB.ramp.a, bx = p.x, by = p.y, bz = z;
  gbRampClear();
  const dx = bx - ax, dy = by - ay, len2 = dx * dx + dy * dy;
  if (len2 < 1){ gbDraw(); return; }
  const half = GB.size / 2;
  GB.stroke = {cells: new Map(), before: new Map(), ramp: true};
  const touched = new Set();
  for (const c of gbCells()){
    const x0 = c.x * CELL, y0 = c.y * CELL;
    for (let r = 0; r < 33; r++) for (let k = 0; k < 33; k++){
      const x = x0 + k * 128, y = y0 + r * 128;
      const t = ((x - ax) * dx + (y - ay) * dy) / len2;
      if (t < -0.05 || t > 1.05) continue;
      const tc = Math.max(0, Math.min(1, t));
      const d = Math.hypot(x - (ax + dx * tc), y - (ay + dy * tc));
      if (d > half * 1.6) continue;
      // (full on the ramp's width, easing off to the ground either side of it)
      const f = d <= half ? 1 : 1 - (d - half) / (half * 0.6);
      const want = az + (bz - az) * tc, i = r * 33 + k;
      if (!touched.has(c)){ touched.add(c); gbTouch(c); }
      c.data.land.h[i] = Math.round((c.data.land.h[i] + (want - c.data.land.h[i]) * f * f * (3 - 2 * f)) * 100) / 100;
    }
  }
  for (const c of touched) landRebuild(c);
  gbCommit();
  gbDraw();
}

// ---------- Scatter: what's picked, along the stroke ----------
// Not on each other (a tester, 2 Dec 2026: grass filling the brush without landing on grass already there): a thing's
// footprint = a circle 0.4 of its widest side (a little overlap at the edges looks like the game's own); one not drawn
// yet counts 32 across. Checked against what's placed of the list's records round the brush and this stroke's own.
const GB_FOOT = new Map();
const GB_FEET_ASKED = new Set();     // (the server's answer wins over a size measured from a drawn one)
// (the record's own bounds first, asked of the server when the list changes and as a stroke starts: before, a record
// with nothing of it drawn yet counted 16, so Full radius's first click packed them tight and the next ones, measured,
// came out thin; a tester, 3 Dec 2026)
function gbFeetAsk(){
  const want = GB.scatter.map(e => e.key).filter(k => !GB_FEET_ASKED.has(k));
  if (!want.length) return Promise.resolve();
  for (const k of want) GB_FEET_ASKED.add(k);
  return get('/api/scatter/feet?keys=' + encodeURIComponent(want.join(','))).then(r => {
    for (const [k, v] of Object.entries(r || {})) if (v) GB_FOOT.set(k, v);
  }).catch(() => { for (const k of want) GB_FEET_ASKED.delete(k); });
}
function gbFoot(base){
  if (GB_FOOT.has(base)) return GB_FOOT.get(base);
  for (const g of W.byKey.values()){
    const t = g.userData.thing; if (!t || t.bkey !== base) continue;
    const b = new T.Box3().setFromObject(g); if (b.isEmpty()) continue;
    const r = 0.4 * Math.max(b.max.x - b.min.x, b.max.y - b.min.y) / (t.s || 1);
    GB_FOOT.set(base, r); return r;
  }
  return 16;
}
function gbApartNear(at){
  const bases = new Set(GB.scatter.map(e => e.key)), out = [], reach = GB.size + 400;
  for (const g of W.byKey.values()){
    const t = g.userData.thing; if (!t || !bases.has(t.bkey) || !g.visible) continue;
    if (Math.abs(g.position.x - at.x) > reach || Math.abs(g.position.y - at.y) > reach) continue;
    out.push({p: [g.position.x, g.position.y], r: gbFoot(t.bkey) * (t.s || 1)});
  }
  return out;
}
// Patterns (a tester, 2 Dec 2026): Default as it always was; Full radius fills the whole circle evenly out to its edge
// at the How thick spacing, nothing on anything (strokes go on filling the gaps); Random, uneven counts and sizes;
// Natural, a few clumps thick in the middle thinning to the edge, bigger in the middle, as plants grow.
const GB_PATTERNS = [['default', 'Default', 'As always: scattered at random in the brush, as thick as How thick says'],
  ['full', 'Full radius', 'The whole circle covered evenly out to its edge: a click fills a patch, another click only the bare spots'],
  ['random', 'Random', 'Uneven: some steps more, some fewer, sizes more varied'],
  ['natural', 'Natural', 'In clumps: thick in the middle, thinning to the edge, bigger in the middle']];
function gbSpots(at, n0, taken){
  const r = GB.size, pat = GB.pattern || 'default', out = [];
  const inCircle = R => { const a = Math.random() * Math.PI * 2, d = Math.sqrt(Math.random()) * R; return [at.x + Math.cos(a) * d, at.y + Math.sin(a) * d]; };
  if (pat === 'default'){
    for (let k = 0; k < n0; k++){ const [x, y] = inCircle(r); out.push({x, y, sc: 0.8 + Math.random() * 0.45, again: true}); }
    return out;
  }
  // (the new patterns fill by the plants' own size: at How thick 10 their footprints touch, at 1 three times as far
  // apart; "How thick" alone, made for strokes, put 3 ferns in a circle 1,000 across)
  const foot = GB.scatter.reduce((a, e) => a + gbFoot(e.key), 0) / Math.max(1, GB.scatter.length);
  const m = 2 * foot * (1 + (10 - GB.density) * 0.22);
  const fill = (R, keep) => {             // (dart throwing until the circle is full: 60 misses in a row)
    for (let miss = 0, guard = 0; miss < 60 && guard < 20000; guard++){
      const [x, y] = inCircle(R);
      if (keep && !keep(x, y)){ miss++; continue; }
      // (what's already there counts too, so a second click fills the gaps instead of throwing a new pattern that
      // mostly lands on the first one's plants and is turned away)
      if (out.every(o => Math.hypot(o.x - x, o.y - y) >= m) && !(taken && taken.some(o => Math.hypot(o.p[0] - x, o.p[1] - y) < m))){ out.push({x, y, sc: 0.85 + Math.random() * 0.3}); miss = 0; } else miss++;
    }
  };
  if (pat === 'full'){
    // (a tester, 3 Dec 2026, after sizes came from the records: dart throwing at a footprint apart covers about half
    // the circle, so Full radius showed gaps. Now an even honeycomb, jittered, close enough that neighbours overlap a
    // little at any How thick (0.45 of a plant's width at 10, 0.77 at 1). The grid is the world's, not the click's, so
    // a second click or a drag lands on the same points and only fills the empty ones)
    const w = foot / 0.4, sp = w * (0.45 + (10 - GB.density) * 0.035), dy = sp * 0.866;
    for (let j = Math.floor((at.y - r) / dy); j <= Math.ceil((at.y + r) / dy); j++){
      const shift = (j & 1) ? sp / 2 : 0;
      for (let i = Math.floor((at.x - r - shift) / sp); i <= Math.ceil((at.x + r - shift) / sp); i++){
        const gx = i * sp + shift, gy = j * dy;
        if (Math.hypot(gx - at.x, gy - at.y) > r) continue;
        if (taken && taken.some(o => Math.hypot(o.p[0] - gx, o.p[1] - gy) < sp * 0.5)) continue;
        out.push({x: gx + (Math.random() - 0.5) * sp * 0.4, y: gy + (Math.random() - 0.5) * sp * 0.4,
                  sc: 0.85 + Math.random() * 0.3, grid: true});
      }
    }
  }
  else if (pat === 'random'){
    fill(r);
    const keep = 0.2 + Math.random() * 0.6;                 // (some strokes thick, some thin)
    for (let k = out.length - 1; k >= 0; k--){ if (Math.random() > keep) out.splice(k, 1); else out[k].sc = 0.6 + Math.random() * 0.8; }
  } else if (pat === 'natural'){
    // (clumps: thick round a few middles, thinning out with distance, bigger in the middle)
    const cs = Array.from({length: 1 + Math.floor(Math.random() * 3)}, () => inCircle(r * 0.55));
    const R0 = r * 0.6;
    const near = (x, y) => Math.min(...cs.map(c => Math.hypot(x - c[0], y - c[1]))) / R0;
    fill(r, (x, y) => Math.random() < Math.exp(-1.6 * near(x, y) * near(x, y)));
    for (const o of out) o.sc = 1.2 - 0.45 * Math.min(1, near(o.x, o.y)) + Math.random() * 0.12;
  }
  return out;
}
// Size from-to (a tester, 12 Dec 2026: "put the slide 0.5-1.0 it will scatter the objects with scale 0.5-1.0 randomly"):
// one box filled = that size for all; both = random between; none = the pattern's own spread.
function gbSize(own){
  const a = GB.smin, b = GB.smax;
  if (a == null && b == null) return own;
  const lo = Math.min(a ?? b, b ?? a), hi = Math.max(a ?? b, b ?? a);
  return lo + Math.random() * (hi - lo);
}
function gbScatter(at){
  const s = GB.stroke;
  if (s.lastAt && Math.hypot(at.x - s.lastAt.x, at.y - s.lastAt.y) < GB.size / 3) return;
  s.lastAt = {x: at.x, y: at.y};
  const n = Math.max(1, Math.round(GB.density * GB.size * GB.size / (1024 * 1024)));
  const apart = GB.apart || GB.pattern === 'full', pat = GB.pattern || 'default';
  const near = apart || pat !== 'default' ? gbApartNear(at) : null;
  for (const spot of gbSpots(at, n, pat === 'default' ? null : near.concat(s.items))){
    // (Not on each other: a Default spot touching one already there is tried again elsewhere, a few times, then left)
    for (let tries = apart && spot.again ? 8 : 1; tries > 0; tries--){
      let x = spot.x, y = spot.y;
      if (tries < 8 && spot.again){ const a = Math.random() * Math.PI * 2, d = Math.sqrt(Math.random()) * GB.size; x = at.x + Math.cos(a) * d; y = at.y + Math.sin(a) * d; }
      const pick = gbScatterPick(), sc = Math.round(gbSize(spot.sc) * 100) / 100;
      const r = apart ? gbFoot(pick.key) * sc : 0;
      if (apart && !spot.grid && near.concat(s.items).some(o => Math.hypot(o.p[0] - x, o.p[1] - y) < r + (o.r || 0))) continue;
      const z = gbOnMeshes() ? (GB.level ? gbLevelZ(x, y, at) : gbTopZ(x, y, at.z)) : gbHeight(x, y);
      if (z === null) continue;
      s.items.push({base: pick.key, p: [x, y, z - 4, 0, 0, Math.random() * Math.PI * 2].map(v => Math.round(v * 100) / 100), s: sc});
      if (apart) Object.defineProperty(s.items[s.items.length - 1], 'r', {value: r, enumerable: false});
      break;
    }
  }
  gbRing({clientX: W.mouse ? W.mouse.clientX : 0, clientY: W.mouse ? W.mouse.clientY : 0});
}

// Fill selected (a tester, 11 Dec 2026: "fill the selected mesh with the scatter preset… on the same logic as the scatter
// brush"): one stroke of the brush laid over the selected things, as wide as they are, landing only on their own faces
// (steep ones skipped as the brush skips them), with the Pattern, How thick and Not on each other as set. One Undo.
async function gbFill(){
  if (!GB.scatter.length){ toast('Add something to scatter first: pick it in the Object Window, then + Picked record'); return; }
  const sel = (W.sel || []).filter(g => g.userData && g.userData.thing && g.visible);
  if (!sel.length){ toast('Select the thing to fill first: click it in the Render Window'); return; }
  const box = new T.Box3();
  for (const g of sel) box.union(new T.Box3().setFromObject(g));
  if (box.isEmpty()){ toast('Nothing drawn to fill there yet'); return; }
  const c = box.getCenter(new T.Vector3()), R = Math.hypot(box.max.x - box.min.x, box.max.y - box.min.y) / 2;
  if (R < 8){ toast('That is too small to fill'); return; }
  await gbFeetAsk();                                       // (the plants' own sizes, before spots are spaced by them)
  const size = GB.size, level = GB.level;
  GB.stroke = {scatter: true, fill: true, items: [], last: 0, lastAt: null};
  GB.surfaces = sel;                                       // (only the selected things' own faces)
  GB.size = R; GB.level = false;
  try {
    // (gbTopZ looks down from GB_REACH above 'near': from just over the thing's top)
    const near = box.max.z - (gbInside() ? GB_REACH_IN : GB_REACH) + 4;
    gbScatter({x: c.x, y: c.y, z: near});
    // (a tester, 11 Dec 2026: "not fill the edges … so the scatter objects [are] not floating", and not where the thing
    // is "below the landscape ground"): each landed thing's base must rest on the top all round (8 points at half its
    // footprint's radius, each on a face within half that radius, at least 12, of its own height), and outside
    // its foot must be above the ground there)
    const under = !gbInside() && GB.fillUnder !== false, edge = GB.fillEdge !== false;
    // (a tester, 13 Dec 2026: a road piece is one model with a dirt texture and a slab texture; "if we type slab the
    // fill tool will not scatter on to that said texture": the face each thing landed on, by its texture's name)
    const notOn = (GB.fillNot || '').toLowerCase().split(/[\s,;]+/).filter(Boolean);
    let off = 0, low = 0, tex = 0;
    GB.stroke.items = GB.stroke.items.filter(it => {
      const [x, y] = it.p, z = it.p[2] + 4;
      if (notOn.length){
        const name = gbTopTex(x, y, z + 40 - (gbInside() ? GB_REACH_IN : GB_REACH));
        if (name && notOn.some(w => name.includes(w))){ tex++; return false; }
      }
      if (under){ const g = gbHeight(x, y); if (g !== null && z < g + 2){ low++; return false; } }
      if (edge){
        // (half the footprint: a plant's base, not its leaves, must rest on the top; the full spread of a flower is
        // ~100 across and threw out most of a flat walkway)
        const r = 0.5 * gbFoot(it.base) * (it.s || 1), tol = Math.max(12, r * 0.5);
        for (let k = 0; k < 8; k++){
          // (looked for from just over the thing's own height, so an arch or a roof above it isn't taken for its floor)
          const a = k * Math.PI / 4, zz = gbTopZ(x + Math.cos(a) * r, y + Math.sin(a) * r, z + 40 - (gbInside() ? GB_REACH_IN : GB_REACH));
          if (zz === null || Math.abs(zz - z) > tol){ off++; return false; }
        }
      }
      return true;
    });
    GB.fillLeft = {off, low, tex};
  } finally { GB.size = size; GB.level = level; }
  const why = [GB.fillLeft.off ? GB.fillLeft.off + ' would hang over an edge' : '', GB.fillLeft.low ? GB.fillLeft.low + ' would be under the ground' : '', GB.fillLeft.tex ? GB.fillLeft.tex + ' on a texture you left out' : ''].filter(Boolean).join(', ');
  if (!GB.stroke.items.length){ GB.stroke = null; GB.surfaces = null; toast('Nothing landed: ' + (why ? why + ' (the Fill ticks)' : 'its top may be too steep (Steep faces too) or too small for what\'s in the list')); return; }
  if (why) toast('Left out: ' + why);
  await gbCommit();
}

// Erase (a tester, 2 Dec 2026): the Scatter card's Erase, or Ctrl+drag as every brush's "the other way": what's in
// the list under the brush goes, one Undo a stroke. A game's own placement is deleted the plugin's way (the CK's).
function gbErase(at){
  const s = GB.stroke, bases = new Set(GB.scatter.map(e => e.key));
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (!t || !g.visible || !bases.has(t.bkey) || s.keys.has(t.key)) continue;
    if (Math.hypot(g.position.x - at.x, g.position.y - at.y) > GB.size) continue;
    s.keys.add(t.key); g.visible = false;            // (gone at once; the server's answer follows at the stroke's end)
  }
  gbRing({clientX: W.mouse ? W.mouse.clientX : 0, clientY: W.mouse ? W.mouse.clientY : 0});
}

async function gbCommit(){
  const s = GB.stroke; GB.stroke = null; GB.surfaces = null;
  if (!s) return;
  if (s.region){ gbRegionFill({kind: 'brush', pts: s.pts, r: GB.size}); return; }
  if (s.erase){
    if (!s.keys.size){ toast('Nothing of the list under the brush'); return; }
    await send('/api/edit', {label: 'Erase ' + s.keys.size, changes: [...s.keys].map(key => ({key, removed: true}))});
    await refresh();
    toast('Erased ' + s.keys.size);
    return;
  }
  if (s.scatter){
    if (!s.items.length) return;
    const r = await send('/api/place', {label: 'Scatter ' + s.items.length, cell: S.openCell, items: s.items});
    await refresh();
    if (GB.group && r.keys && r.keys.length) gbGroupAdd(r.keys);
    toast('Scattered ' + r.keys.length + (GB.group ? ' (in the group ' + (GB.groupName || '') + ')' : ''));
    return;
  }
  const cells = [...s.cells.keys()];
  if (!cells.length) return;
  gbCityOwnWarn(cells);
  const moves = [];
  if (GB.follow && (s.ramp || GB_SHAPING.includes(GB.tool))){
    const before = (c, x, y) => {
      const h = s.before.get(c) && s.before.get(c).h; if (!h) return null;
      const fx = (x - c.x * CELL) / 128, fy = (y - c.y * CELL) / 128, c0 = Math.min(31, Math.floor(fx)), r0 = Math.min(31, Math.floor(fy)), tx = fx - c0, ty = fy - r0;
      const p = (r, k) => h[r * 33 + k];
      return (p(r0, c0) * (1 - tx) + p(r0, c0 + 1) * tx) * (1 - ty) + (p(r0 + 1, c0) * (1 - tx) + p(r0 + 1, c0 + 1) * tx) * ty;
    };
    for (const c of cells) for (const t of (c.data.things || [])){
      if (t.state === 'removed' || t.fx) continue;
      const tc = gbCellAt(t.p[0], t.p[1]); if (!tc || !s.before.has(tc)) continue;
      const was = before(tc, t.p[0], t.p[1]), now = gbHeight(t.p[0], t.p[1]);
      // (only what stands on the ground: not a bird in the sky or a lantern on a pole far above it)
      if (was === null || now === null || Math.abs(now - was) < 0.5 || Math.abs(t.p[2] - was) > 200) continue;
      const p = t.p.slice(); p[2] = Math.round((p[2] + now - was) * 100) / 100;
      moves.push({key: t.key, p, dz: now - was});
    }
    gbGroupsTogether(moves);
  }
  const label = s.ramp ? 'Ramp' : {raise: 'Raise the ground', lower: 'Lower the ground', smooth: 'Smooth the ground', flatten: 'Flatten the ground',
                 paint: 'Paint the ground', tint: 'Tint the ground', erode: 'Erode the ground', terrace: 'Terrace the ground', noise: 'Roughen the ground', smudge: 'Smudge the ground', stamp: 'Stamp ground'}[s.ctrl && GB.tool === 'raise' ? 'lower' : s.ctrl && GB.tool === 'lower' ? 'raise' : GB.tool];
  try {
    await send('/api/land', {label, cells: cells.map(c => ({cell: c.data.cell, land: c.data.land})), moves, follow: !!(GB.follow && (s.ramp || GB_SHAPING.includes(GB.tool)))});
  } catch (e){
    // (refused: the ground goes back to how the server has it, so the view never shows what wasn't kept)
    for (const c of cells){ c.data.land = s.before.get(c); landRebuild(c); }
    return;
  }
  if (moves.length) await refresh();
}

// the brush's reach, drawn on the ground
function gbRing(e){
  if (!GB.on) return;
  const h = gbHit(e);
  if (!GB.ring){
    GB.ring = new T.LineLoop(new T.BufferGeometry(), new T.LineBasicMaterial({color: 0xffd27a, depthTest: false, transparent: true, opacity: 0.9}));
    GB.ring.renderOrder = 10; W.scene.add(GB.ring);
  }
  if (!h){ GB.ring.visible = false; return; }
  // (the card's row follows the brush only once it rests, so crossing other ground on the way to the button
  // doesn't change which quarter it means)
  GB.hoverPoint = h.point.clone();
  clearTimeout(GB.rowTimer);
  GB.rowTimer = setTimeout(() => gbHideRow(GB.hoverPoint), 350);
  const pts = [], R = GB.tool === 'ramp' ? GB.size / 2 : GB.size;
  for (let i = 0; i < 64; i++){
    const a = i / 64 * Math.PI * 2, x = h.point.x + Math.cos(a) * R, y = h.point.y + Math.sin(a) * R;
    pts.push(x, y, (gbOnMeshes() ? h.point.z : (gbHeight(x, y) ?? h.point.z)) + 8);   // (on meshes: flat, at the mouse)
  }
  GB.ring.geometry.setAttribute('position', new T.Float32BufferAttribute(pts, 3));
  GB.ring.geometry.computeBoundingSphere();
  GB.ring.visible = true;
}

// ---------- the toolbar ----------
(() => {
  $('t-map').insertAdjacentHTML('beforebegin', `<button class="tb" id="t-ground" title="Ground (F6): shape, paint and dress the land outside; inside, scatter on the floors">${icon('terrain')}</button>`);
  $('t-ground').onclick = groundToggle;
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(x => x.label === 'Cell borders');
  world.splice(at + 1, 0, {label: 'Ground brush', key: 'F6', checked: () => GB.on, run: groundToggle});
  // (a key of its own: a tester, 8 Dec 2026)
  addEventListener('keydown', e => {
    if (e.key !== 'F6' || e.ctrlKey || e.altKey || e.shiftKey || typing(e) || document.querySelector('.dlg-back')) return;
    e.preventDefault(); groundToggle();
  });
  const ks = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Editing');
  if (ks) ks[1].push(['F6', 'Ground: shape, paint and scatter (inside: scatter on the floors)']);
})();

// ---------- ground the game hides ----------
// The walled cities switch their ground off where street and floor meshes stand in for it (a quarter of a cell at a
// time: Whiterun's 5,-2 hides all four). It's drawn faint here, and the game doesn't draw it at all, but you still
// walk on it. The row under the brush says which it is, and switches it (one Undo).
function gbQuarterAt(p){
  const c = gbCellAt(p.x, p.y);
  if (!c || !c.data || !c.data.land) return null;
  const lx = p.x - c.x * CELL, ly = p.y - c.y * CELL;
  return {c, q: (lx >= 2048 ? 1 : 0) + (ly >= 2048 ? 2 : 0)};
}
function gbHideRow(p){
  const row = $('gb-hide'); if (!row) return;
  const at = gbQuarterAt(p);
  const key = at ? at.c.x + ',' + at.c.y + ',' + at.q + ',' + (at.c.data.land.hide || 0) : '';
  if (row.dataset.at === key) return;
  row.dataset.at = key;
  if (!at || !at.c.data.cell){ row.innerHTML = ''; return; }
  const hidden = (at.c.data.land.hide >> at.q) & 1;
  row.title = 'U: switch it without the card · right-click the ground: the same';
  row.innerHTML = `<span>In game</span><b title="${hidden ? 'The game leaves this quarter of the cell undrawn (street meshes of the city stand in for it); you still walk on it' : 'The game draws the ground here'}">${hidden ? 'hidden' : 'shown'}</b>` +
    `<button data-hide>${hidden ? 'Show it' : 'Hide it'}</button>`;
  row.querySelector('[data-hide]').onclick = () => gbHideToggle(at.c, at.q);
}
async function gbHideToggle(c, q){
  const L = c.data.land, was = L.hide || 0, now = was ^ (1 << q);
  L.hide = now; c.groundTouched = true;
  landRebuild(c);
  if ($('gb-hide')){ $('gb-hide').dataset.at = ''; if (GB.hoverPoint) gbHideRow(GB.hoverPoint); }
  try {
    await send('/api/land', {label: (now & (1 << q)) ? 'Hide the ground' : 'Show the ground', cells: [{cell: c.data.cell, land: L}], moves: []});
    toast((now & (1 << q)) ? 'The game will not draw the ground in this quarter of the cell' : 'The game will draw the ground in this quarter of the cell: the street meshes may sit on or under it', 'ok');
  } catch (e){ L.hide = was; landRebuild(c); }
}

// right-click on the ground, outside: show or hide it there in game (the Ground card needn't be open)
(() => {
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    // (a thing right-clicked with Scatter's list ready: fill its top, the card's Fill selected)
    if (key && GB.on && GB.tool === 'scatter' && !GB.like && GB.scatter.length)
      E.push({label: 'Fill it with the scatter list', icon: 'plus', group: 'Ground', gicon: 'terrain', run: async () => {
        if (!(W.sel || []).some(g => g.userData.thing && g.userData.thing.key === key)) select([key]);
        await gbFill();
      }});
    if (OUT.world && point && !key){
      const at = gbQuarterAt(point);
      if (at && at.c.data.cell){
        const hidden = ((at.c.data.land.hide || 0) >> at.q) & 1;
        E.push({label: hidden ? 'Show the ground here in game' : 'Hide the ground here in game', icon: hidden ? 'eye' : 'ghost',
                group: 'Ground', gicon: 'terrain', key: GB.on ? 'U' : undefined, quick: hidden ? true : undefined,
                run: () => gbHideToggle(at.c, at.q)});
      }
      if (GB.on && (GB.tool === 'paint' || GB.tool === 'tint'))
        E.unshift({label: GB.tool === 'paint' ? 'Take the texture here' : 'Take the colour here', icon: 'dropper', quick: true,
                   group: 'Ground', gicon: 'terrain', run: () => gbPick(point)});
      E.push({label: 'Export height map', icon: 'download', group: 'Ground', gicon: 'terrain', run: () => heightmapExport()});
      E.push({label: 'Import height map…', icon: 'upload', group: 'Ground', run: () => heightmapImport()});
    }
    return E;
  };
})();

// ---------- height maps: the ground round you out as a 16-bit greyscale PNG, and an image back in ----------
// Export: the 9 x 9 cells round the camera, north at the top, 32 pixels a cell (World Machine, Gaea and image editors
// read it). Import: one Skyforge made goes back where it came from with its heights; another tool's covers the
// 9 x 9 cells round the camera between the lowest and highest heights you give. One Undo either way.
function hmArea(){
  const [cx, cy] = camCell();
  return {x0: cx - 4, y0: cy - 4, n: 9};
}
async function heightmapExport(){
  if (!OUT.world){ toast('Height maps are of the ground outside: open an outside cell first'); return; }
  const a = hmArea();
  await busy('Making the height map', async () => {
    const r = await fetch(`/api/heightmap?world=${encodeURIComponent(OUT.world)}&x0=${a.x0}&y0=${a.y0}&n=${a.n}`);
    if (!r.ok || !(r.headers.get('Content-Type') || '').includes('png')){ const j = await r.json().catch(() => ({})); fail(j.error || 'No height map: ' + r.status); return; }
    const name = ((r.headers.get('Content-Disposition') || '').match(/filename="([^"]+)"/) || [])[1] || 'heightmap.png';
    const url = URL.createObjectURL(await r.blob());
    const link = Object.assign(document.createElement('a'), {href: url, download: name});
    document.body.appendChild(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    toast('Height map of the 9 x 9 cells round you saved to your downloads: ' + name, 'ok', 7000);
  });
}
function heightmapImport(){
  if (!OUT.world){ toast('Height maps are of the ground outside: open an outside cell first'); return; }
  const pick = Object.assign(document.createElement('input'), {type: 'file', accept: 'image/png'});
  pick.onchange = async () => {
    const f = pick.files[0]; if (!f) return;
    const b64 = await new Promise(done => { const fr = new FileReader(); fr.onload = () => done(fr.result.split(',')[1]); fr.readAsDataURL(f); });
    const a = hmArea();
    const body = {world: OUT.world, png: b64, x0: a.x0, y0: a.y0, n: a.n};
    let r = await post('/api/heightmap/import', body);
    if (r.error && /lowest and highest/.test(r.error)){
      // (another tool's image: it says nothing of the heights it stands for)
      const got = await dialog({title: 'Import height map', width: 380,
        body: `<p class="note">Black and white in the image stand for these heights. It covers the 9 x 9 cells round you.</p>` +
          `<label class="fld"><span>Lowest</span><input class="hm-lo" type="number" value="-2000"></label>` +
          `<label class="fld"><span>Highest</span><input class="hm-hi" type="number" value="6000"></label>`,
        buttons: [['Cancel', null], ['Import', back => ({min: +back.querySelector('.hm-lo').value, max: +back.querySelector('.hm-hi').value}), true]]});
      if (!got) return;
      r = await post('/api/heightmap/import', Object.assign(body, got, {here: true}));
    }
    if (r.error){ fail(r.error); return; }
    if (r.edits) showEdits(r.edits);
    for (const c of OUT.cells.values()) c.groundTouched = true;
    await refresh();
    toast('Height map laid on ' + r.cells + ' cells (one Undo)', 'ok');
  };
  pick.click();
}
(() => {
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(x => x.label === 'Ground brush');
  world.splice(at + 1, 0, {label: 'Export height map', run: heightmapExport}, {label: 'Import height map…', run: heightmapImport});
})();

// ---------- Scatter: what grows here ----------
// The trees, flora and landscape pieces (rocks, shrubs, plants: meshes from the game's landscape folder; not cliffs,
// mountains or roads) placed in the cells round the brush, kept as often as they occur, so a stroke matches its
// surroundings: tundra rocks and grass by Whiterun, pines and ferns in the Rift.
function gbWhatGrows(){
  const at = GB.hoverPoint || W.cam.position;
  const count = new Map();
  for (const c of OUT.cells.values()){
    if (!c.data || !c.data.things || Math.max(Math.abs(c.x * CELL + CELL / 2 - at.x), Math.abs(c.y * CELL + CELL / 2 - at.y)) > CELL * 1.6) continue;
    for (const t of c.data.things){
      if (t.state === 'removed' || t.marker || t.fx || t.actor) continue;
      const m = (t.model || '').toLowerCase();
      const grows = t.type === 'TREE' || t.type === 'FLOR' ||
        (/(^|[\\/])landscape[\\/]/.test(m) && !/mountain|cliff|road|bridge|wall|dirtcliff|rockcliff|snowcliff/.test(m));
      if (!grows || !t.bkey) continue;
      const e = count.get(t.bkey) || {key: t.bkey, edid: t.base || t.bkey, w: 0};
      e.w++; count.set(t.bkey, e);
    }
  }
  const top = [...count.values()].sort((a, b) => b.w - a.w).slice(0, 8);
  if (!top.length){ toast('Nothing grows in the cells round here to copy: pick records in the Object Window instead'); return; }
  GB.scatter = top; gbSave(); gbDraw();
  toast('Scattering what grows here: ' + top.slice(0, 3).map(e => e.edid).join(', ') + (top.length > 3 ? ' and ' + (top.length - 3) + ' more' : ''), 'ok');
}
// Inside: what lies on the floors of the game's interiors built of the same pieces as this one (server
// groundserve.scatter_inside, from the shelf's index): rubble and rock piles in caves, bones and rubble in Nordic
// ruins, scrap in Dwemer ones, hay in houses; at most three from one mesh folder, weighted as often as they lie there.
async function gbWhatLies(tries = 0){
  if (tries === 0 && GB.lying) return;                     // (already waiting for the index: one wait, one toast)
  GB.lying = true;
  let r;
  try { r = await get('/api/scatter/inside?cell=' + encodeURIComponent(S.openCell || '')); }
  catch (e){ GB.lying = false; toast('Couldn\'t work out what lies here: ' + e.message); return; }
  if (r.building){
    if (tries === 0) toast(r.what || 'Learning what stands where in the game…');
    setTimeout(() => { if (tries < 40 && GB.on && gbInside()) gbWhatLies(tries + 1); else GB.lying = false; }, 1500);
    return;
  }
  GB.lying = false;
  if (!r.items.length){ toast('Nothing to copy from places like this: pick records in the Object Window instead'); return; }
  GB.scatter = r.items; gbSave(); gbDraw();
  toast('Scattering what lies ' + (r.kind ? 'in a ' + r.kind + ' like this' : 'in places like this') + ': ' +
        r.items.slice(0, 3).map(e => e.edid).join(', ') + (r.items.length > 3 ? ' and ' + (r.items.length - 3) + ' more' : ''), 'ok');
}
// (picked as often as each grows; things added by hand count once)
function gbScatterPick(){
  const total = GB.scatter.reduce((a, s) => a + (s.w || 1), 0);
  let r = Math.random() * total;
  for (const s of GB.scatter){ r -= s.w || 1; if (r <= 0) return s; }
  return GB.scatter[GB.scatter.length - 1];
}

// ---------- Scatter like a region: the game's trees, rocks and plants of a region, as thick as it has them ----------
// Like: Picked (the list above) or a region learnt from the game's own land (landlearn.py; This region = the one the
// ground is in). Each of the region's things comes as often a cell as the region has it on ground of that slope,
// sized, spaced and gathered in groves as there, seated by its foot; never under water, on roads or in what stands
// there, and what of it already grows there counts. Brush: drag; Cell, 3 x 3, 5 x 5: click. One Undo each.
const GB_AREAS = [['brush', 'Brush', 'Drag over the ground: the brush\'s reach along the stroke'],
                  ['1', 'Cell', 'Click: the cell'], ['3', '3 × 3', 'Click: the cells round it'], ['5', '5 × 5', 'Click: the cells round it']];
async function gbRegions(){
  if (GB.regionsAsked) return;
  GB.regionsAsked = true;
  try { GB.regions = await get('/api/landgen/regions'); } catch (e){ GB.regions = {state: 'error', regions: []}; }
  GB.regionsAsked = false;
  // (while the land is being learnt: asked again until its regions come)
  if (GB.regions.state === 'running') setTimeout(() => { if (GB.on && GB.tool === 'scatter') gbRegions(); }, 4000);
  if (GB.like && GB.like !== 'here' && !GB.regions.regions.some(r => r.key === GB.like)) GB.like = '';
  if (GB.on && GB.tool === 'scatter') gbDraw();
}
function gbLikeRow(){
  const st = GB.regions ? GB.regions.state : 'loading', regs = (GB.regions && GB.regions.regions) || [];
  const opts = `<option value="" ${!GB.like ? 'selected' : ''}>Picked</option>` + (regs.length ? `<option value="here" ${GB.like === 'here' ? 'selected' : ''} title="The region the ground you scatter on is in">This region</option>` +
    regs.map(r => `<option value="${esc(r.key)}" ${GB.like === r.key ? 'selected' : ''} title="${esc(r.edid)}: ${Math.round(r.trees)} trees, ${Math.round(r.rocks)} rocks, ${Math.round(r.plants)} plants a cell">${esc(r.name)}</option>`).join('') : '');
  const learn = st === 'none' ? `<button data-gb="learn" title="Measure the game's own land, region by region (a few minutes, in the background, once a load order): then Scatter can be like its regions">Learn</button>`
    : st === 'running' ? `<b class="gb-learning" title="Learning the game's land: regions come when it's done">learning…</b>` : '';
  return `<label class="gb-row"><span>Like</span><select data-gb="like">${opts}</select>${learn}</label>`;
}
function gbLikeName(){
  if (GB.like === 'here') return 'this region';
  const r = ((GB.regions && GB.regions.regions) || []).find(r => r.key === GB.like);
  return r ? r.name : 'the region';
}
function gbCellsRound(p){
  const n = +GB.rarea, cx = Math.floor(p.x / CELL), cy = Math.floor(p.y / CELL), h = Math.floor((n - 1) / 2);
  return {kind: 'cells', x0: cx - h, y0: cy - h, x1: cx - h + n - 1, y1: cy - h + n - 1};
}
// (the stroke so far, drawn on the ground until it's scattered)
function gbTrail(){
  gbTrailClear();
  const s = GB.stroke; if (!s || !s.pts) return;
  const pts = [];
  for (const [x, y] of s.pts) for (let i = 0; i <= 24; i++){
    const a = i / 24 * Math.PI * 2, px = x + Math.cos(a) * GB.size, py = y + Math.sin(a) * GB.size;
    pts.push(px, py, (gbHeight(px, py) ?? 0) + 10);
  }
  const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pts, 3));
  GB.trail = new T.Points(geo, new T.PointsMaterial({color: 0x8fd18a, size: 3, sizeAttenuation: false, depthTest: false}));
  GB.trail.renderOrder = 10; W.scene.add(GB.trail);
}
function gbTrailClear(){ if (GB.trail){ W.scene.remove(GB.trail); GB.trail.geometry.dispose(); GB.trail = null; } }
async function gbRegionFill(area){
  if (GB.filling) return;
  GB.filling = true;
  const name = gbLikeName();
  try {
    await busy('Scattering ' + name, async () => {
      const r = await send('/api/landgen/scatter', Object.assign({world: OUT.world, like: GB.like, density: GB.rdens,
        seed: Math.floor(Math.random() * 1e6)}, area));
      const rep = r.report;
      if (!rep.scattered){
        GB.said = rep.points ? 'Nothing more: it grows as thick as the region already' : 'No free ground there: water, roads or what stands there';
        toast(GB.said);
      } else {
        const fam = Object.entries(rep.families).map(([f, n]) => `${n} ${f}${n === 1 ? '' : 's'}`).join(', ');
        GB.said = `${rep.name}: ${fam}${rep.there ? ` · ${rep.there} were there` : ''}`;
        await refresh(r.keys);
        toast(`${r.label}: ${rep.floating} floating, ${rep.buried} buried (one Undo)`, 'ok', 6000);
      }
      const said = $('gb-said'); if (said) said.textContent = GB.said;
    });
  } catch (e){ /* (send has said why) */ }
  finally { GB.filling = false; gbTrailClear(); }
}


// A walled city's cell with ground of its own (Whiterun's along its wall: 4,-3 5,-3 6,-3 6,-2 6,-1 7,-2 4,-1): the game
// shows that ground only inside the walls; outside them it draws the parent world's (Tamriel's), which a stroke here
// doesn't change. Said once a cell a session, on the first stroke (a tester shaped it here and saw nothing in the game).
const GB_CITY_SAID = new Set();
function gbCityOwnWarn(cells){
  const own = cells.filter(c => c.data && c.data.city_own && !GB_CITY_SAID.has(c.data.cell));
  if (!own.length) return;
  own.forEach(c => GB_CITY_SAID.add(c.data.cell));
  const d = own[0].data, parent = d.city_own;
  toast(`This ground only shows inside the walls. To change it outside, shape it in ${parent} (Open a place).`, 'warn', 12000);
}


// A named or Ctrl+G group rides the ground as one piece (a tester: a house's pieces each moved by the ground under
// their own spot and the house came apart): every member, on the ground or not (a roof, a sign), moves by the same
// amount, the average of what its members standing on the ground would have moved.
function gbGroupsTogether(moves){
  if (typeof groupsAll !== 'function' || !moves.length) return;
  const all = groupsAll();
  if (!all.length) return;
  const byKey = new Map(moves.map(m => [m.key, m]));
  const things = new Map();
  for (const c of OUT.cells.values()) for (const t of ((c.data && c.data.things) || [])) things.set(t.key, t);
  for (const g of all){
    const on = g.keys.filter(k => byKey.has(k));
    if (!on.length) continue;
    const dz = on.reduce((a, k) => a + byKey.get(k).dz, 0) / on.length;
    for (const k of g.keys){
      const t = things.get(k);
      if (!t || t.state === 'removed') continue;
      const p = t.p.slice(); p[2] = Math.round((p[2] + dz) * 100) / 100;
      if (byKey.has(k)) byKey.get(k).p = p;
      else { const m = {key: k, p, dz}; moves.push(m); byKey.set(k, m); }
    }
  }
}

// (Group what's scattered: every stroke's things join one group of handling.js's, named for when it began, until the
// option is switched off and on again; a tester, 8 Dec 2026: "so we could see the scatter objects we placed")
function gbGroupAdd(keys){
  const all = groupsAll();
  let g = GB.groupAt != null && all.find(x => x.made === GB.groupAt);
  if (!g){
    GB.groupAt = Date.now();
    GB.groupName = 'Scattered ' + new Date(GB.groupAt).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
    g = {keys: [], name: GB.groupName, made: GB.groupAt};
    all.push(g);
  }
  for (const k of keys) if (!g.keys.includes(k)) g.keys.push(k);
  localStorage.setItem(groupsKey(), JSON.stringify(all));
  if (typeof grDraw === 'function') grDraw();
}
