// ---------- World properties: the Creation Kit's World Spaces window, as a card over the view (worldprops.py) ----------
// World › World properties, the right-click on empty ground outside, the Cell View's worldspace picker, or a
// worldspace's row in Changes. Tabs: World (name, editor ID, parent and what comes from it, location, encounter
// zone, flags), Climate and water (climate, water, LOD water, default heights, music, interior lighting) and Map
// and LOD (the world map's area and camera, its offset, the bounds, fixed dimensions, LOD). Every change is one Undo,
// saved as an override of the WRLD (a world of your own keeps it in its own record). Uses the Cell card's looks.
const WP = {el: null, key: null, d: null, tab: localStorage.getItem('skyforge-wp-tab') || 'world'};
const WP_TABS = [['world', 'World', 'map'], ['water', 'Climate and water', 'layers'], ['map', 'Map and LOD', 'grid']];
const WP_FLAGS = [['small_world', 'Small world', 'Whiterun, Solitude…: a walled city with no distant map of its own'],
  ['no_fast_travel', 'Can\'t fast travel', 'No fast travel from anywhere in this world'],
  ['no_lod_water', 'No LOD water', 'No water drawn in the distance'], ['no_landscape', 'No landscape', 'No ground at all'],
  ['no_sky', 'No sky', ''], ['fixed_dimensions', 'Fixed dimensions', 'The world stops at its bounds (the fixed middle cell below)'],
  ['no_grass', 'No grass', '']];
const WP_USE = [['use_land', 'Land', 'The parent\'s ground'], ['use_lod', 'LOD', 'The parent\'s distant land and objects'],
  ['use_map', 'Map', 'The parent\'s world map'], ['use_water', 'Water', 'The parent\'s water'],
  ['use_climate', 'Climate', 'The parent\'s climate and weather'], ['use_sky', 'Sky cell', 'The parent\'s sky']];
const WP_MAP = [
  ['World map', [['map_w', 'Usable width', 'The width of the world map picture the map uses, in pixels'], ['map_h', 'Usable height', 'The height of the world map picture the map uses, in pixels'],
    ['nw_x', 'North-west cell X', 'The cell at the map\'s top-left corner: its X'], ['nw_y', 'North-west cell Y', 'The cell at the map\'s top-left corner: its Y'],
    ['se_x', 'South-east cell X', 'The cell at the map\'s bottom-right corner: its X'], ['se_y', 'South-east cell Y', 'The cell at the map\'s bottom-right corner: its Y'],
    ['cam_min', 'Camera lowest', 'How low the world map\'s camera may come (zoomed in)'], ['cam_max', 'Camera highest', 'How high the world map\'s camera may go (zoomed out)'], ['cam_pitch', 'Camera pitch °', 'The world map camera\'s starting tilt, in degrees']]],
  ['World map offset', [['map_scale', 'Scale', 'For a world shown on its parent\'s map (a city on Skyrim\'s): its size there'], ['map_x', 'X', 'Where it sits on the parent\'s map: east-west, in game units'], ['map_y', 'Y', 'Where it sits on the parent\'s map: north-south, in game units'], ['map_z', 'Z', 'Where it sits on the parent\'s map: height, in game units']]],
  ['Bounds', [['min_x', 'South-west X', 'The world\'s south-west corner, east-west, in game units (4096 a cell)'], ['min_y', 'South-west Y', 'The world\'s south-west corner, north-south, in game units'],
    ['max_x', 'North-east X', 'The world\'s north-east corner, east-west, in game units'], ['max_y', 'North-east Y', 'The world\'s north-east corner, north-south, in game units']]],
  ['Fixed dimensions', [['centre_x', 'Middle cell X', 'With Fixed dimensions (World tab): the middle cell, its X'], ['centre_y', 'Middle cell Y', 'With Fixed dimensions (World tab): the middle cell, its Y']]],
  ['LOD', [['lod_multiplier', 'Distant LOD multiplier', 'How far distant land and objects are drawn']]],
];

function wpWorldNow(){ return (typeof OUT !== 'undefined' && OUT.world) || ($('cell-world') && $('cell-world').value) || null; }

async function worldProps(key, quiet){                    // quiet: a refresh nobody asked for: its tab isn't brought forward
  key = key || wpWorldNow();
  if (!key){ toast('Pick a worldspace first: the Cell View\'s list, or go outside'); return; }
  const d = await get('/api/world/props?id=' + encodeURIComponent(key)).catch(e => ({error: e.message}));
  if (d.error) return fail(d.error);
  WP.key = key; WP.d = d;
  if (!WP.el){
    WP.el = document.createElement('div');
    WP.el.className = 'csheet cpcard wpcard';
    if (WP.docked) wpHold().appendChild(WP.el), WP.el.classList.add('cs-docked');
    else { document.body.appendChild(WP.el); wpPlace(); }
    new ResizeObserver(() => WP.el && WP.el.isConnected && !WP.docked && wpSave()).observe(WP.el);
  }
  if (WP.docked && !quiet) wpShowDocked();
  wpDraw();
}
function wpPlace(){
  const p = JSON.parse(localStorage.getItem('skyforge-wp-at') || 'null');
  const w = Math.min(560, innerWidth - 40), h = Math.min(620, innerHeight - 120);
  const at = p && p.x < innerWidth - 120 && p.y < innerHeight - 80 ? p : {x: Math.round((innerWidth - w) / 2) + 30, y: 100, w, h};
  Object.assign(WP.el.style, {left: at.x + 'px', top: at.y + 'px', width: (at.w || w) + 'px', height: (at.h || h) + 'px'});
}
function wpSave(){
  if (WP.docked || !WP.el) return;
  const r = WP.el.getBoundingClientRect();
  localStorage.setItem('skyforge-wp-at', JSON.stringify({x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)}));
}
function wpClose(){
  if (!WP.el) return;
  if (WP.docked) closePanel('worldcard'); else wpSave();
  WP.el.remove(); WP.el = null;
}
WP.docked = localStorage.getItem('skyforge-wp-docked') === '1';
function wpHold(){
  if (!DOCK.panels.worldcard){
    const hold = document.createElement('div');
    hold.className = 'cs-hold';
    panel('worldcard', 'World', 'map', hold);
  }
  return DOCK.panels.worldcard.el.querySelector('.cs-hold');
}
function wpShowDocked(){
  openPanel('worldcard', {side: 'right'});                 // (the first time; then where it was closed)
}
function wpDock(on){
  WP.docked = !!on;
  localStorage.setItem('skyforge-wp-docked', on ? '1' : '0');
  if (!WP.el) return;
  if (on){
    wpSave();
    WP.el.classList.add('cs-docked'); WP.el.style.cssText = '';
    wpHold().appendChild(WP.el);
    wpShowDocked();
  } else {
    WP.el.classList.remove('cs-docked');
    document.body.appendChild(WP.el);
    wpPlace();
    if (DOCK.panels.worldcard) closePanel('worldcard');
  }
  wpDraw();
}

const wpName = k => k ? (WP.d.names[k] || k) : 'none';
const WP_TIPS = {location: 'The location (LCTN) the whole world belongs to, unless a cell says otherwise', zone: 'The encounter zone: the level range of what is met here, unless a cell says otherwise',
  music: 'The music type that plays outside here', lighting: 'A lighting template (LGTM): the Creation Kit\'s Interior Lighting of the world'};
function wpForm(name, label, tip, from){
  tip = tip || WP_TIPS[name] || '';
  const v = WP.d.props[name];
  return `<span title="${esc(tip || '')}">${esc(label)}</span><span class="cp-f"><a class="fl" data-pick="${name}" title="${esc(v || 'Pick')}">${esc(wpName(v))}</a>` +
    (v ? `<button class="ib" data-clear="${name}" title="None">${icon('x')}</button>` : '') +
    (from ? `<span class="mutedv wp-from" title="Ticked under Parent (World tab): the game uses the parent's">from the parent</span>` : '') + '</span>';
}
function wpNum(name, label, tip){
  const v = WP.d.props[name];
  return `<span title="${esc(tip || '')}">${esc(label)}</span><span><input data-num="${name}" value="${v === null || v === undefined ? '' : Math.round(v * 1000) / 1000}" placeholder="${v === null || v === undefined ? 'not set' : ''}"></span>`;
}

function wpDraw(){
  const d = WP.d, p = d.props, par = !!p.parent;
  if (!WP_TABS.some(t => t[0] === WP.tab)) WP.tab = 'world';
  WP.el.innerHTML = `<div class="cs-h">${icon('map')}<b>${esc(d.name || d.edid)}</b><span>Worldspace · ${esc(d.edid || d.id)}${d.own ? ' · yours' : ''}${d.changed.length ? ' · changed' : ''}</span>` +
    `<button class="ib" data-a="dock" title="${WP.docked ? 'Undock: a window of its own over the view' : 'Dock: into the right dock, as a panel'}">${icon(WP.docked ? 'full' : 'layers')}</button>` +
    `<button class="ib" data-a="x" title="Close (Esc)">${icon('x')}</button></div>` +
    `<div class="cs-tabs">${WP_TABS.map(([id, label, ico]) => `<button class="cs-tab${WP.tab === id ? ' on' : ''}" data-t="${id}" title="${label}">${icon(ico)}<span>${label}</span></button>`).join('')}</div>` +
    `<div class="cs-b"></div>`;
  const b = WP.el.querySelector('.cs-b');
  if (WP.tab === 'world'){
    b.innerHTML = `<div class="kv cp-kv"><span>Name</span><span><input data-text="name" value="${esc(d.name || '')}"></span>` +
      `<span>Editor ID</span><span><input data-text="edid" value="${esc(d.edid || '')}"></span>` +
      (d.own ? '' : wpForm('parent', 'Parent', 'A worldspace this one takes the ticked parts from (Whiterun\'s is Tamriel)')) +
      wpForm('location', 'Location') + wpForm('zone', 'Encounter zone') + '</div>' +
      (par ? `<div class="cs-sub">From the parent</div><div class="cp-flags">` + WP_USE.map(([k, label, tip]) =>
        `<label title="${esc(tip)}"><input type="checkbox" data-use="${k}"${p[k] ? ' checked' : ''}> ${esc(label)}</label>`).join('') + '</div>' : '') +
      `<div class="cs-sub">Flags</div><div class="cp-flags">` + WP_FLAGS.map(([k, label, tip]) =>
        `<label title="${esc(tip)}"><input type="checkbox" data-flag="${k}"${p[k] ? ' checked' : ''}> ${esc(label)}</label>`).join('') + '</div>' +
      (d.children.length ? `<div class="cs-sub">Worlds that take from this one</div><div class="flist">` +
        d.children.map(k => `<div><a class="fl" data-world="${esc(k)}" title="Its World properties">${esc(wpName(k))}</a></div>`).join('') + '</div>' : '');
  } else if (WP.tab === 'water'){
    b.innerHTML = `<div class="kv cp-kv">` + wpForm('climate', 'Climate', 'Its weathers and sun', par && p.use_climate) +
      wpForm('water', 'Water', 'The water type of its cells', par && p.use_water) + wpForm('lod_water', 'LOD water', 'Water drawn in the distance', par && p.use_water) +
      wpNum('lod_water_height', 'LOD water height') + wpForm('music', 'Music') + wpForm('lighting', 'Interior lighting', 'A lighting template') + '</div>' +
      `<div class="cs-sub">Defaults</div><div class="kv cp-kv">` + wpNum('land_height', 'Land height', 'Where a cell without ground of its own stands') +
      wpNum('water_height', 'Water height', 'The water height of cells that don\'t set their own') + '</div>';
  } else {
    b.innerHTML = `<div class="cp-flags"><button data-a="mapfit" title="The world map's area and camera worked out from this world's own land (Tamriel's proportions), Small world off: a world of your own only">${icon('map')} Fit to the land</button>` +
      `<button data-a="fly" title="How high the ground and everything solid on it reach: dragons fly by it, and through the mountains of a world without it. Make it again after big changes; a world of your own only">${icon('layers')} ${d.max_heights ? 'Make max height data again' : 'Make max height data'}</button></div>` +
      WP_MAP.map(([title, rows]) => `<div class="cs-sub">${esc(title)}</div><div class="kv cp-kv">` +
      rows.map(([k, label, tip]) => wpNum(k, label, tip)).join('') + '</div>').join('') +
      `<div class="cs-sub">HD LOD textures</div><div class="kv cp-kv">` +
      [['lod_diffuse', 'Diffuse'], ['lod_normal', 'Normal'], ['env_map', 'Water environment map']].map(([k, label]) =>
        `<span>${label}</span><span><input data-txt="${k}" value="${esc(p[k] || '')}" placeholder="none" spellcheck="false"></span>`).join('') + '</div>' +
      (par && p.use_map ? `<div class="note">${icon('info')} Map is ticked under Parent: the game shows the parent's map.</div>` : '');
  }
  wpWire(b);
}

async function wpSet(props, label, extra){
  WP.selfAt = Date.now();
  const r = await send('/api/world/props', Object.assign({id: WP.key, props, label}, extra || {}));
  if (!WP.el) return;
  WP.d = r.world; wpDraw();
  if (extra && (extra.name !== undefined || extra.edid)){
    if (typeof loadWorlds === 'function') loadWorlds().catch(() => {});
    else for (const o of document.querySelectorAll(`#cell-world option[value="${CSS.escape(WP.key)}"]`)) o.textContent = r.world.name || r.world.edid;
  }
}

function wpWire(b){
  const types = WP.d.types;
  WP.el.querySelector('.cs-h').onpointerdown = e => {
    if (e.target.closest('button') || WP.docked) return;
    const r0 = WP.el.getBoundingClientRect(), x0 = e.clientX, y0 = e.clientY;
    const mv = ev => { WP.el.style.left = Math.max(0, Math.min(innerWidth - 80, r0.left + ev.clientX - x0)) + 'px'; WP.el.style.top = Math.max(0, Math.min(innerHeight - 40, r0.top + ev.clientY - y0)) + 'px'; };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); wpSave(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  };
  WP.el.querySelector('[data-a="x"]').onclick = wpClose;
  WP.el.querySelector('[data-a="dock"]').onclick = () => wpDock(!WP.docked);
  for (const t of WP.el.querySelectorAll('.cs-tab')) t.onclick = () => { WP.tab = t.dataset.t; localStorage.setItem('skyforge-wp-tab', WP.tab); wpDraw(); };
  const keys = inp => { inp.onkeydown = e => { if (e.key === 'Enter') inp.blur(); if (e.key === 'Escape'){ inp.value = inp.defaultValue; inp.blur(); } }; };
  for (const inp of b.querySelectorAll('[data-text]')){
    keys(inp);
    inp.onchange = () => {
      const k = inp.dataset.text, v = inp.value.trim();
      if (k === 'edid' && !v){ inp.value = inp.defaultValue; return; }
      wpSet({}, k === 'edid' ? 'Editor ID' : 'Rename', {[k]: v}).catch(() => { inp.value = inp.defaultValue; });
    };
  }
  for (const inp of b.querySelectorAll('[data-num]')){
    keys(inp);
    inp.onchange = () => {
      const k = inp.dataset.num, v = parseFloat(inp.value.trim());
      if (isNaN(v)){ inp.value = inp.defaultValue; return; }
      wpSet({[k]: v}, (WP_MAP.find(([, rows]) => rows.some(r => r[0] === k)) || ['World'])[0]).catch(() => { inp.value = inp.defaultValue; });
    };
  }
  for (const inp of b.querySelectorAll('[data-txt]')){
    keys(inp);
    inp.onchange = () => wpSet({[inp.dataset.txt]: inp.value.trim()}, 'HD LOD textures').catch(() => { inp.value = inp.defaultValue; });
  }
  for (const c of b.querySelectorAll('[data-flag]')) c.onchange = () => wpSet({[c.dataset.flag]: c.checked}, 'World flags').catch(() => {});
  for (const c of b.querySelectorAll('[data-use]')) c.onchange = () => wpSet({[c.dataset.use]: c.checked}, 'From the parent').catch(() => {});
  for (const a of b.querySelectorAll('[data-pick]')) a.onclick = async e => {
    e.preventDefault();
    const k = a.dataset.pick, label = a.closest('.cp-f').previousElementSibling.textContent;
    const got = await pickRecord(a, types[k], label);
    if (got) wpSet({[k]: got}, label).catch(() => {});
  };
  for (const x of b.querySelectorAll('[data-clear]')) x.onclick = () => wpSet({[x.dataset.clear]: null}, 'No ' + x.closest('.cp-f').previousElementSibling.textContent.toLowerCase()).catch(() => {});
  for (const a of b.querySelectorAll('a.fl[data-world]')) a.onclick = () => worldProps(a.dataset.world);
  const fit = b.querySelector('[data-a="mapfit"]');
  if (fit) fit.onclick = () => mapFit(WP.key).catch(() => {});
  const fly = b.querySelector('[data-a="fly"]');
  if (fly) fly.onclick = async () => {
    fly.disabled = true;
    toast('Working out how high everything reaches: up to a few minutes in a big world');
    try {
      const r = await send('/api/world/flyheight', {id: WP.key});
      if (WP.el && r.world){ WP.d = r.world; wpDraw(); }
      toast(`Max height data made from ${r.things.toLocaleString()} solid things: dragons now fly over them`, 'ok', 8000);
    } catch (e){ /* (said already) */ }
    fly.disabled = false;
  };
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(it => it.label === 'Cell properties');
  world.splice(at >= 0 ? at + 1 : world.length, 0, {label: 'World properties', run: () => worldProps(), off: () => !wpWorldNow()});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (OUT.world) E.push({label: 'World properties', icon: 'map', quick: !W.sel.length, group: W.sel.length ? 'Record' : undefined, run: () => worldProps(OUT.world)});
    return E;
  };
  // (the Cell View's worldspace picker: its right-click)
  const sel = $('cell-world');
  if (sel) sel.addEventListener('contextmenu', e => {
    if (!sel.value) return;
    e.preventDefault();
    cmShow(e, [{label: 'World properties', icon: 'map', quick: true, run: () => worldProps(sel.value)}]);
  });
  // (undo, redo, a change anywhere else: the card follows; going outside into another world takes the card along)
  const _edits = showEdits;
  let t = null;
  showEdits = e => { _edits(e); clearTimeout(t); t = setTimeout(() => { if (WP.el && WP.key && Date.now() - (WP.selfAt || 0) > 1000) worldProps(WP.key, true).catch(() => {}); }, 200); };
  const _open = openCellView;
  openCellView = async (...a) => { const r = await _open(...a); if (WP.el && OUT.world && OUT.world !== WP.key) worldProps(OUT.world, true).catch(() => {}); return r; };
  addEventListener('keydown', e => { if (e.key === 'Escape' && WP.el && WP.el.contains(document.activeElement) && !typing(e) && !document.querySelector('.dlg-back, .pick-pop')) wpClose(); });
}

document.head.appendChild(Object.assign(document.createElement('style'), {textContent: `
.wpcard .wp-from{font-size:11px;white-space:nowrap;margin-left:4px}
.wpcard input[data-txt]{max-width:100%!important;font-family:var(--mono)}
`}));
