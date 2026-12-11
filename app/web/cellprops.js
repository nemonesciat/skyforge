// ---------- Cell properties: the Creation Kit's Cell window, as a card over the view (cellprops.py) ----------
// World › Cell properties, the right-click on empty space in the Render Window, or a cell's right-click in the Cell
// View. Tabs as the CK's: Cell (name, editor ID, flags, owner, location, encounter zone, regions), Lighting (the
// lighting template and which parts come from it, colours, fog, distances) and Water and sound (water height and
// type, acoustic space, music, image space). Every change is one Undo, saved as an override of the cell (a place of
// your own keeps it in its own record). With the game's lights on, an interior's lighting tints the Render Window.
const CP = {el: null, key: null, d: null, tab: localStorage.getItem('skyforge-cp-tab') || 'cell'};
const CP_TABS = [['cell', 'Cell', 'map'], ['light', 'Lighting', 'bulb'], ['water', 'Water and sound', 'layers']];
const CP_FLAGS = [['interior', 'Interior', 'Inside: decides where the game keeps the cell, so it can\'t change'],
  ['has_water', 'Has water', ''], ['no_travel', 'Can\'t travel from here', 'No fast travel out of this cell'],
  ['no_lod_water', 'No LOD water', ''], ['public', 'Public area', 'Taking things or walking in here is no crime'],
  ['hand_changed', 'Hand changed', ''], ['show_sky', 'Show sky', ''], ['sky_lighting', 'Use sky lighting', '']];
const CP_LIGHT = [
  ['Colours', [['ambient', 'Ambient', 'c'], ['directional', 'Directional', 'c'], ['fog_near_colour', 'Fog near', 'c'], ['fog_far_colour', 'Fog far', 'c']]],
  ['Fog', [['fog_near', 'Near', 'f'], ['fog_far', 'Far', 'f'], ['fog_power', 'Power', 'f'], ['fog_max', 'Max', 'f'], ['clip', 'Clip distance', 'f']]],
  ['Directional', [['turn_xy', 'Turn XY °', 'i'], ['turn_z', 'Turn Z °', 'i'], ['fade', 'Fade', 'f']]],
  ['Light fade', [['fade_begin', 'Begin', 'f'], ['fade_end', 'End', 'f']]],
  ['Ambient from each side', [['amb_xp', 'X+', 'c'], ['amb_xn', 'X−', 'c'], ['amb_yp', 'Y+', 'c'], ['amb_yn', 'Y−', 'c'], ['amb_zp', 'Z+', 'c'], ['amb_zn', 'Z−', 'c'], ['specular', 'Specular', 'c'], ['fresnel', 'Fresnel power', 'f']]],
];

async function cellProps(key, quiet){                     // quiet: a refresh nobody asked for: its tab isn't brought forward
  key = key || S.openCell;
  if (!key){ toast('Open a place first: double-click it in the Cell View'); return; }
  const d = await get('/api/cell/props?id=' + encodeURIComponent(key)).catch(e => ({error: e.message}));
  if (d.error) return fail(d.error);
  CP.key = key; CP.d = d;
  if (!CP.el){
    CP.el = document.createElement('div');
    CP.el.className = 'csheet cpcard';
    if (CP.docked) cpHold().appendChild(CP.el), CP.el.classList.add('cs-docked');
    else { document.body.appendChild(CP.el); cpPlace(); }
    new ResizeObserver(() => CP.el && CP.el.isConnected && !CP.docked && cpSave()).observe(CP.el);
  }
  if (CP.docked && !quiet) cpShowDocked();
  cpDraw();
}
function cpPlace(){
  const p = JSON.parse(localStorage.getItem('skyforge-cp-at') || 'null');
  const w = Math.min(560, innerWidth - 40), h = Math.min(600, innerHeight - 120);
  const at = p && p.x < innerWidth - 120 && p.y < innerHeight - 80 ? p : {x: Math.round((innerWidth - w) / 2), y: 90, w, h};
  Object.assign(CP.el.style, {left: at.x + 'px', top: at.y + 'px', width: (at.w || w) + 'px', height: (at.h || h) + 'px'});
}
function cpSave(){
  if (CP.docked) return;
  const r = CP.el.getBoundingClientRect();
  localStorage.setItem('skyforge-cp-at', JSON.stringify({x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)}));
}
function cpClose(){
  if (!CP.el) return;
  if (CP.docked) closePanel('cellcard'); else cpSave();
  CP.el.remove(); CP.el = null;
}
// (docked: a panel of the docks, 'Cell', tabbed, floated or closed like any other; undocked: its own window. As the
// character sheet's: the owner, 29 Nov 2026: every window moves, closes, docks and resizes)
CP.docked = localStorage.getItem('skyforge-cp-docked') === '1';
function cpHold(){
  if (!DOCK.panels.cellcard){
    const hold = document.createElement('div');
    hold.className = 'cs-hold';
    panel('cellcard', 'Cell', 'map', hold);
  }
  return DOCK.panels.cellcard.el.querySelector('.cs-hold');
}
function cpShowDocked(){
  openPanel('cellcard', {side: 'right'});                  // (the first time; then where it was closed)
}
function cpDock(on){
  CP.docked = !!on;
  localStorage.setItem('skyforge-cp-docked', on ? '1' : '0');
  if (!CP.el) return;
  if (on){
    const r = CP.el.getBoundingClientRect();
    localStorage.setItem('skyforge-cp-at', JSON.stringify({x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)}));
    CP.el.classList.add('cs-docked'); CP.el.style.cssText = '';
    cpHold().appendChild(CP.el);
    cpShowDocked();
  } else {
    CP.el.classList.remove('cs-docked');
    document.body.appendChild(CP.el);
    cpPlace();
    if (DOCK.panels.cellcard) closePanel('cellcard');
  }
  cpDraw();
}

const cpName = k => k ? (CP.d.names[k] || k) : 'none';
function cpForm(name, label, tip){
  const v = CP.d.props[name];
  return `<span title="${esc(tip || '')}">${esc(label)}</span><span class="cp-f"><a class="fl" data-pick="${name}" title="${esc(v || 'Pick')}">${esc(cpName(v))}</a>` +
    (v ? `<button class="ib" data-clear="${name}" title="None">${icon('x')}</button>` : '') + '</span>';
}
function cpNum(name, label, v, tip){
  return `<span title="${esc(tip || '')}">${esc(label)}</span><span><input data-num="${name}" value="${v === null || v === undefined ? '' : Math.round(v * 1000) / 1000}"></span>`;
}

function cpDraw(){
  const d = CP.d, p = d.props;
  if (!CP_TABS.some(t => t[0] === CP.tab)) CP.tab = 'cell';
  CP.el.innerHTML = `<div class="cs-h">${icon('map')}<b>${esc(d.name || d.edid || '(wilderness)')}</b><span>Cell · ${esc(d.edid || d.id)}${d.changed.length ? ' · changed' : ''}</span>` +
    `<button class="ib" data-a="dock" title="${CP.docked ? 'Undock: a window of its own over the view' : 'Dock: into the right dock, as a panel'}">${icon(CP.docked ? 'full' : 'layers')}</button>` +
    `<button class="ib" data-a="x" title="Close (Esc)">${icon('x')}</button></div>` +
    `<div class="cs-tabs">${CP_TABS.map(([id, label, ico]) => `<button class="cs-tab${CP.tab === id ? ' on' : ''}" data-t="${id}" title="${label}">${icon(ico)}<span>${label}</span></button>`).join('')}</div>` +
    `<div class="cs-b"></div>`;
  const b = CP.el.querySelector('.cs-b');
  if (CP.tab === 'cell'){
    b.innerHTML = `<div class="kv cp-kv"><span>Name</span><span><input data-text="name" value="${esc(d.name || '')}"></span>` +
      `<span>Editor ID</span><span><input data-text="edid" value="${esc(d.edid || '')}" placeholder="${d.edid ? '' : 'none (wilderness)'}"></span>` +
      cpForm('owner', 'Owner', 'A person or a faction') + (p.owner ? cpNum('rank', 'Faction rank', p.rank, 'For an owning faction: the rank that may use things here') : '') +
      cpForm('location', 'Location') + cpForm('zone', 'Encounter zone') + '</div>' +
      `<div class="cs-sub">Flags</div><div class="cp-flags">` + CP_FLAGS.map(([k, label, tip]) =>
        `<label title="${esc(tip)}"><input type="checkbox" data-flag="${k}"${p[k] ? ' checked' : ''}${k === 'interior' ? ' disabled' : ''}> ${esc(label)}</label>`).join('') + '</div>' +
      `<div class="cs-sub">Regions</div><div class="flist">` + (p.regions.length ? p.regions.map(r =>
        `<div><a class="fl" data-key="${esc(r)}">${esc(cpName(r))}</a><button class="ib" data-unregion="${esc(r)}" title="Take it out">${icon('x')}</button></div>`).join('') : '<span class="mutedv">none</span>') +
      `</div><button class="cp-add" data-a="region">${icon('plus')} Add</button>`;
  } else if (CP.tab === 'light'){
    const L = p.light;
    b.innerHTML = `<div class="kv cp-kv">${cpForm('template', 'Lighting template', 'A lighting template (LGTM) the ticked parts come from')}</div>` +
      (L ? `<div class="cs-sub">From the template</div><div class="cp-flags">` + d.inherit.map(([bit, label]) =>
        `<label><input type="checkbox" data-inherit="${bit}"${L.inherit & bit ? ' checked' : ''}${p.template ? '' : ' disabled'}> ${esc(label)}</label>`).join('') + '</div>' +
        CP_LIGHT.map(([title, rows]) => `<div class="cs-sub">${esc(title)}</div><div class="kv cp-kv">` + rows.filter(([k]) => k in L).map(([k, label, kind]) =>
          kind === 'c' ? `<span>${esc(label)}</span><span><input type="color" data-light="${k}" value="${L[k]}"> <span class="mono mutedv">${L[k]}</span></span>`
            : cpNum('light.' + k, label, L[k])).join('') + '</div>').join('')
        : `<div class="note">${d.interior ? 'This cell has no lighting of its own yet.' : 'Outside, the weather and the time of day light the cell (the Creation Kit shows no lighting for exterior cells either).'}</div>` +
          (d.interior ? `<button class="cp-add" data-a="light">${icon('plus')} Lighting of its own</button>` : ''));
  } else {
    b.innerHTML = `<div class="kv cp-kv">` + cpNum('water', 'Water height', p.water, 'Empty: no water') + cpForm('water_type', 'Water type') +
      cpForm('acoustic', 'Acoustic space') + cpForm('music', 'Music') + cpForm('imagespace', 'Image space') + '</div>' +
      (p.water !== null && !p.has_water ? `<div class="note">${icon('info')} The height is used only with Has water ticked (Cell tab).</div>` : '');
  }
  cpWire(b);
}

async function cpSet(props, label, extra){
  CP.selfAt = Date.now();
  const r = await send('/api/cell/props', Object.assign({id: CP.key, props, label}, extra || {}));
  if (!CP.el) return;
  CP.d = r.cell; cpDraw(); cpLook();
  if (extra && (extra.name !== undefined || extra.edid) && typeof loadCells === 'function'){ loadCells(); if (S.openCell === CP.key && r.cell.name) $('ov-t').textContent = S.openName = r.cell.name; }
}

function cpWire(b){
  const types = CP.d.types;
  CP.el.querySelector('.cs-h').onpointerdown = e => {
    if (e.target.closest('button') || CP.docked) return;
    const r0 = CP.el.getBoundingClientRect(), x0 = e.clientX, y0 = e.clientY;
    const mv = ev => { CP.el.style.left = Math.max(0, Math.min(innerWidth - 80, r0.left + ev.clientX - x0)) + 'px'; CP.el.style.top = Math.max(0, Math.min(innerHeight - 40, r0.top + ev.clientY - y0)) + 'px'; };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); cpSave(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  };
  CP.el.querySelector('[data-a="x"]').onclick = cpClose;
  CP.el.querySelector('[data-a="dock"]').onclick = () => cpDock(!CP.docked);
  for (const t of CP.el.querySelectorAll('.cs-tab')) t.onclick = () => { CP.tab = t.dataset.t; localStorage.setItem('skyforge-cp-tab', CP.tab); cpDraw(); };
  const keys = inp => { inp.onkeydown = e => { if (e.key === 'Enter') inp.blur(); if (e.key === 'Escape'){ inp.value = inp.defaultValue; inp.blur(); } }; };
  for (const inp of b.querySelectorAll('[data-text]')){
    keys(inp);
    inp.onchange = () => {
      const k = inp.dataset.text, v = inp.value.trim();
      if (k === 'edid' && !v){ inp.value = inp.defaultValue; return; }
      cpSet({}, k === 'edid' ? 'Editor ID' : 'Rename', {[k]: v}).catch(() => { inp.value = inp.defaultValue; });
    };
  }
  for (const inp of b.querySelectorAll('[data-num]')){
    keys(inp);
    inp.onchange = () => {
      const k = inp.dataset.num, s = inp.value.trim(), v = parseFloat(s);
      if (s === '' && (k === 'water' || k === 'rank')) return cpSet({[k]: null}, k === 'water' ? 'No water' : 'Owner rank').catch(() => {});
      if (isNaN(v)){ inp.value = inp.defaultValue; return; }
      cpSet({[k]: k === 'rank' || /turn_/.test(k) ? Math.round(v) : v}, k.startsWith('light.') ? 'Lighting' : k === 'water' ? 'Water height' : 'Owner rank').catch(() => {});
    };
  }
  for (const inp of b.querySelectorAll('[data-light]')) inp.onchange = () => cpSet({['light.' + inp.dataset.light]: inp.value}, 'Lighting').catch(() => {});
  for (const c of b.querySelectorAll('[data-flag]')) c.onchange = () => cpSet({[c.dataset.flag]: c.checked}, 'Cell flags').catch(() => {});
  for (const c of b.querySelectorAll('[data-inherit]')) c.onchange = () => {
    const bit = +c.dataset.inherit, now = CP.d.props.light.inherit;
    cpSet({'light.inherit': c.checked ? now | bit : now & ~bit}, 'Lighting template parts').catch(() => {});
  };
  for (const a of b.querySelectorAll('[data-pick]')) a.onclick = async e => {
    e.preventDefault();
    const k = a.dataset.pick, got = await pickRecord(a, types[k], a.closest('.cp-f').previousElementSibling.textContent);
    if (got) cpSet({[k]: got}, a.closest('.cp-f').previousElementSibling.textContent).catch(() => {});
  };
  for (const x of b.querySelectorAll('[data-clear]')) x.onclick = () => cpSet({[x.dataset.clear]: null}, 'No ' + x.closest('.cp-f').previousElementSibling.textContent.toLowerCase()).catch(() => {});
  for (const x of b.querySelectorAll('[data-unregion]')) x.onclick = () => cpSet({regions: CP.d.props.regions.filter(r => r !== x.dataset.unregion)}, 'Regions').catch(() => {});
  for (const a of b.querySelectorAll('a.fl[data-key]')) a.onclick = () => { openPanel('record'); showRecord(a.dataset.key); };
  const add = b.querySelector('[data-a="region"]');
  if (add) add.onclick = async () => { const k = await pickRecord(add, types.regions, 'Region'); if (k && !CP.d.props.regions.includes(k)) cpSet({regions: CP.d.props.regions.concat([k])}, 'Regions').catch(() => {}); };
  const own = b.querySelector('[data-a="light"]');
  if (own) own.onclick = () => cpSet({'light.ambient': '#404040', 'light.directional': '#808080', 'light.fog_near': 0, 'light.fog_far': 8000, 'light.clip': 20000,
    'light.fog_power': 1, 'light.fog_max': 1, 'light.fade_begin': 0, 'light.fade_end': 0, 'light.inherit': 0}, 'Lighting').catch(() => {});
}

// the open interior's lighting in the Render Window (with the game's lights on), as the game lights it: its directional
// ambient colours (above, below and the four sides) as the light everywhere, its directional light's colour, fade and
// turn, and its near fog; every part its lighting template gives taken from there (the server's look: cellprops.py).
// world.js assignLights lays W.cellLook on the view's lights; off (View › The game's lights) the flat editor light.
// (CP_AMB, CP_SUN: how much brighter than its bare numbers, standing in for the game's eye adapting to a dark room:
// a cave's ambient is about a fifth of white and the game shows it brighter than that)
const CP_AMB = 1.9, CP_SUN = 1.1;
function cpCellLook(L){
  const C = hex => new THREE.Color(hex || '#000000');
  const sides = ['amb_xp', 'amb_xn', 'amb_yp', 'amb_yn'].map(k => C(L[k]));
  const dal = sides.concat([C(L.amb_zp), C(L.amb_zn)]);
  const has = dal.some(c => c.r + c.g + c.b > 0.02);
  const side = new THREE.Color(0, 0, 0);
  for (const c of sides) side.add(c.clone().multiplyScalar(0.25));
  // (no directional ambient colours of its own: the plain ambient colour all round)
  const sky = has ? C(L.amb_zp).lerp(side, 0.5) : C(L.ambient), ground = has ? C(L.amb_zn).lerp(side, 0.5) : C(L.ambient);
  const a = (L.turn_xy || 0) * Math.PI / 180, e = (L.turn_z || 0) * Math.PI / 180;
  const dir = new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.cos(a) * Math.cos(e), Math.sin(e));
  if (dir.lengthSq() < 1e-6) dir.set(0.4, -0.6, 1);
  return {sky, ground, amb: CP_AMB, sun: C(L.directional), sunI: CP_SUN * Math.max(0, Math.min(3, L.fade === undefined ? 1 : L.fade)),
          dir: dir.normalize(), template: !!L.from_template};
}
async function cpLook(){
  if (!W.hemi || !W.sun) return;
  let L = null;
  if (S.openCell && !W.outdoors && !(typeof OUT !== 'undefined' && OUT.world)){   // (only interiors have these)
    const d = CP.d && CP.key === S.openCell ? CP.d : await get('/api/cell/props?id=' + encodeURIComponent(S.openCell)).catch(() => null);
    if (d && d.interior) L = d.look || (d.props && d.props.light) || null;
  }
  W.cellLook = L ? cpCellLook(L) : null;
  if (!W.outdoors)                                        // (outside.js keeps its own sky fog)
    W.scene.fog = L && W.gameLight && L.fog_far > Math.max(500, L.fog_near || 0) ? new THREE.Fog(new THREE.Color(L.fog_near_colour), Math.max(0, L.fog_near), L.fog_far) : null;
  W.cpLit = !!(L && W.gameLight);
  if (typeof assignLights === 'function') assignLights();
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.splice(world.findIndex(it => it.label === 'Open a place by name…') + 1, 0, {label: 'Cell properties', run: () => cellProps(), off: () => !S.openCell});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (S.openCell && !W.sel.length) E.push({label: 'Cell properties', icon: 'map', quick: true, run: () => cellProps()});
    else if (S.openCell) E.push({label: 'Cell properties', icon: 'map', group: 'Record', run: () => cellProps()});
    return E;
  };
  // (the Cell View's right-click: its menu is made in drawCells; the row's menu gains the entry)
  const _cm = cmShow;
  cmShow = (e, entries) => {
    const tr = e && e.target && e.target.closest && e.target.closest('#cell-list tr.row');
    if (tr && !entries.some(x => x.label === 'Cell properties'))
      entries.splice(2, 0, {label: 'Cell properties', icon: 'map', quick: true, run: () => cellProps(tr.dataset.id)});
    return _cm(e, entries);
  };
  // (undo, redo, a change anywhere else: the card follows)
  const _edits = showEdits;
  let t = null;
  showEdits = e => { _edits(e); clearTimeout(t); t = setTimeout(() => { if (CP.el && CP.key && Date.now() - (CP.selfAt || 0) > 1000) cellProps(CP.key, true).catch(() => {}); cpLook(); }, 200); };
  const _open = openCellView;
  openCellView = async (...a) => { const r = await _open(...a); if (CP.el && S.openCell !== CP.key) cellProps(S.openCell, true).catch(() => {}); cpLook(); return r; };
  const _light = setGameLight;
  setGameLight = on => { _light(on); cpLook(); };
  addEventListener('keydown', e => { if (e.key === 'Escape' && CP.el && CP.el.contains(document.activeElement) && !typing(e) && !document.querySelector('.dlg-back, .pick-pop')) cpClose(); });
}

// (its own few styles, beside the character sheet's it borrows)
document.head.appendChild(Object.assign(document.createElement('style'), {textContent: `
.cpcard .cp-kv{grid-template-columns:minmax(110px,max-content) minmax(0,1fr);align-items:center;margin:2px 0 6px}
.cpcard .cp-kv input:not([type]){width:100%;max-width:220px;font-size:12px;padding:3px 6px}
.cpcard .cp-kv input[data-num]{font-family:var(--mono);text-align:right;max-width:120px}
.cpcard input[type=color]{width:34px;height:20px;padding:0;border:1px solid var(--line2);border-radius:4px;background:none;vertical-align:middle}
.cpcard .cp-f{display:flex;align-items:center;gap:4px;min-width:0}
.cpcard .cp-f a.fl{cursor:pointer;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cpcard .cp-flags{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:3px 10px;font-size:12px;margin:2px 0 6px}
.cpcard .cp-flags label{display:flex;align-items:center;gap:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cpcard .cp-add{margin-top:6px}
.cpcard .flist .ib,.rm-card .flist .ib{width:20px;height:20px;padding:0}
.rm-card .xform{margin-bottom:6px}
.rm-card .rm-sub{font-size:12px;color:var(--muted);margin:6px 0 3px}
.rm-card select{max-width:100%;font-size:12px;margin:4px 0}
.rm-card .kv{align-items:center;margin-top:4px}
.rm-card .rm-v{display:flex;align-items:center;gap:4px;min-width:0}
.rm-card .rm-v a{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rm-card .rm-v .ib{width:20px;height:20px;padding:0;flex:none}
`}));
