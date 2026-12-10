// ---------- Prefabs (after Morrowind Workshop's prefab tiles): a few things saved as one piece to place again ----------
// The Prefabs panel: your prefabs (pictures taken from the view, ★ favourites first) and Suggested (furniture groups the
// game's own cells keep putting together), search, right-click for Place / Edit / Rename / Favourite / Delete.
// B opens it, Shift+B saves the selection as a prefab; the right-click menu and World menu have both. Placing uses the
// usual placing controls (wheel turns, Ctrl+wheel size, Stamp) and is one Undo. Edit opens the prefab in a workspace
// of its own (an empty interior that is never saved into the plugin), with Save / Save as / Close on a bar.
// Also here: Make a static collection (SCOL, untested in game) and Merge into one mesh, each one Undo.
const PF = {list: [], sugg: null, tab: 'mine', q: '', fav: false, ws: null,
  bld: {list: null, styles: [], style: localStorage.getItem('skyforge-prefab-style') || 'whiterun', door: true, size: '', sel: null,
    mode: localStorage.getItem('skyforge-prefab-bmode') === 'new' ? 'new' : 'game',
    level: localStorage.getItem('skyforge-prefab-level') !== 'off'},
  view: localStorage.getItem('skyforge-prefab-view') === 'list' ? 'list' : 'grid'};   // (Pictures or List, the owner, 2 Dec 2026)
const pfBox = document.createElement('div');
pfBox.className = 'pfb';
panel('prefabs', 'Prefabs', 'cube', pfBox, [['plus', 'Save the selection as a prefab (Shift+B)', () => pfSaveSel().catch(fail)]]);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('prefabs')) && !DOCK.layout.float.prefabs &&
    !DOCK.layout.closed.includes('prefabs')) DOCK.layout.right.panels.push('prefabs');
{
  const st = document.createElement('style');
  st.textContent = `
.pfb{display:flex;flex-direction:column;gap:8px;padding:8px;min-height:0;height:100%;box-sizing:border-box}
.pfb>.pfb-grid,.pfb>.pfb-list{flex:1 1 auto;min-height:0;overflow-y:auto;align-content:start}
.pfb>.pfb-grid{grid-auto-rows:max-content}
.pfb>.pfb-list>.pfb-t{flex:none}
.pfb-top{display:flex;gap:6px;align-items:center}
.pfb-top input{flex:1;min-width:0}
.pfb-tabs{display:flex;gap:4px}
.pfb-tabs button{padding:3px 9px;font-size:12px}
.pfb-tabs button.on{border-color:var(--accent);color:var(--accent)}
.pfb-tabs .sp{flex:1}
.pfb-t .pfb-n{position:absolute;top:3px;left:3px;min-width:18px;height:18px;padding:0 4px;border-radius:4px;background:rgba(0,0,0,.55);color:var(--text);font:600 11px/18px var(--mono);text-align:center}
.pfb-list .pfb-t .pfb-n{position:static;flex:none;background:var(--bg);margin-left:4px}
.pfb-grid .pfb-n0{display:none}
.pfb-list .pfb-n0{visibility:hidden}
.pfb-tabs .ib{padding:3px;width:26px;height:26px;justify-content:center}
.pfb-tabs .ib.on{color:var(--accent);border-color:var(--accent)}
/* List: a row a prefab, a small picture, its name and how many things (the star at the end) */
.pfb-list{display:flex;flex-direction:column;gap:3px}
.pfb-list .pfb-t{flex-direction:row;align-items:center;gap:8px;height:42px;padding-right:30px}
.pfb-list .pfb-t img,.pfb-list .pfb-t svg.pfb-plan{width:52px;height:40px;aspect-ratio:auto;flex:none}
.pfb-list .pfb-t span{flex:1;min-width:0;padding:0;font-size:12.5px}
.pfb-list .pfb-t em{flex:none;padding:0;font-size:11px}
.pfb-list .pfb-t .pfb-star{top:50%;transform:translateY(-50%);right:5px;background:none}
.pfb-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(112px,1fr));gap:6px}
.pfb-t{position:relative;border:1px solid var(--line);border-radius:6px;background:var(--panel2);cursor:pointer;overflow:hidden;display:flex;flex-direction:column}
.pfb-t:hover{border-color:var(--accent)}
.pfb-t img,.pfb-t svg.pfb-plan{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:var(--bg)}
.pfb-t span{font-size:11.5px;padding:3px 6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pfb-t em{font-style:normal;color:var(--muted);font-size:10.5px;padding:0 6px 4px}
.pfb-t .pfb-star{position:absolute;top:3px;right:3px;width:20px;height:20px;padding:2px;border-radius:4px;background:rgba(0,0,0,.45);opacity:.55}
.pfb-t .pfb-star.on{opacity:1;color:var(--gold2, #e2c06b)}
.pfb-t .pfb-star.on svg path{fill:currentColor}
.pfb-acts{display:flex;gap:6px;flex-wrap:wrap}
.pfb-styles{display:flex;flex-wrap:wrap;gap:4px}
.pfb-styles button{padding:2px 7px;font-size:12px}
.pfb-styles button.on{border-color:var(--accent);color:var(--accent)}
.pfb-styles em{font-style:normal;color:var(--muted);font-size:11px}
.pfb-styles select{font-size:12px;padding:2px 6px;max-width:120px}
.pfb-filt{display:flex;gap:6px;align-items:center;font-size:12px}
.pfb-filt label{display:flex;gap:4px;align-items:center}
.pfb-filt select{margin-left:auto;font-size:12px;padding:2px 6px}
.pfb-t.sel{border-color:var(--accent)}
.pfb-t .pfb-img,.pfb-t .pfb-pic,.pfb-t .shf-no{width:100%;aspect-ratio:4/3;object-fit:contain;display:block;background:var(--bg)}
.pfb-t .shf-no{display:flex;align-items:center;justify-content:center;color:var(--muted)}
.pfb-list .pfb-t .pfb-img,.pfb-list .pfb-t .pfb-pic,.pfb-list .pfb-t .shf-no{width:52px;height:40px;aspect-ratio:auto;flex:none}
.pfb-acts button{font-size:12px}
#pfb-ws{position:absolute;left:14px;top:86px;display:none;z-index:6;white-space:nowrap;background:var(--panel2);border:1px solid var(--accent);border-radius:7px;padding:6px 10px;box-shadow:var(--shadow);font-size:12.5px;align-items:center;gap:8px}
#pfb-ws.on{display:flex}
#pfb-ws button{font-size:12px}`;
  document.head.appendChild(st);
  const bar = document.createElement('div');
  bar.id = 'pfb-ws';
  $('placebar').parentElement.appendChild(bar);
}

async function pfLoad(){
  try {
    const r = await get('/api/prefabs');
    PF.list = r.prefabs;
    if (r.workspace && r.workspace.open && !PF.ws){
      PF.ws = {file: r.workspace.file, name: r.workspace.name, cell: r.workspace.cell, back: null};
      pfWsBar();
    }
  } catch (e) { PF.list = []; }
  pfDraw();
}
function pfPlan(items){
  // (a prefab with no picture: where its things stand, seen from above)
  if (!items.length) return '<svg class="pfb-plan" viewBox="0 0 40 30"></svg>';
  const xs = items.map(i => i.p[0]), ys = items.map(i => i.p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const k = 30 / Math.max(1, x1 - x0, (y1 - y0) * 4 / 3);
  const dots = items.map(i => `<circle cx="${(5 + (i.p[0] - x0) * k).toFixed(1)}" cy="${(26 - (i.p[1] - y0) * k * 0.75).toFixed(1)}" r="1.6" fill="currentColor" opacity=".7"/>`).join('');
  return `<svg class="pfb-plan" viewBox="0 0 40 30">${dots}</svg>`;
}
function pfShown(){
  const q = PF.q.toLowerCase();
  if (PF.tab === 'bld') return [];
  const src = PF.tab === 'mine' ? PF.list : (PF.sugg || []);
  const got = src.filter(p => (!PF.fav || p.fav) && (!q || p.name.toLowerCase().includes(q) || p.items.some(i => (i.edid || '').toLowerCase().includes(q))));
  // (favourites first, so the numbers 1-9 (Alt+1…9 places one) go to them: a tester, 2 Dec 2026)
  return got.filter(p => p.fav).concat(got.filter(p => !p.fav));
}
// Alt+1…9: the prefab numbered so in the panel, in hand, wherever the mouse is (plain 1 2 3 are move / turn / scale)
addEventListener('keydown', e => {
  if (!e.altKey || e.ctrlKey || e.metaKey || !/^Digit[1-9]$/.test(e.code) || typing(e) || document.querySelector('.dlg-back')) return;
  const p = pfShown()[+e.code.slice(5) - 1];
  e.preventDefault(); e.stopPropagation();
  if (!p) return toast('No prefab numbered ' + e.code.slice(5) + ' in the Prefabs panel (as it\'s searched now)');
  pfPlace(p);
}, true);
// (the search box and the tabs, the same on every tab so nothing moves when the tab changes)
function pfTop(){
  const on = t => PF.tab === t ? 'on' : '';
  return `<div class="pfb-top"><input id="pfb-q" placeholder="Search prefabs" value="${esc(PF.q)}">` +
    `<button class="ib${PF.fav ? ' on' : ''}" id="pfb-fav" title="Favourites only"${PF.tab === 'bld' ? ' disabled' : ''}>${icon('star')}</button></div>` +
    `<div class="pfb-tabs"><button data-tab="mine" class="${on('mine')}" title="Your own prefabs">Mine</button><button data-tab="sugg" class="${on('sugg')}" title="Furniture groups the game often puts together">Suggested</button>` +
    `<button data-tab="bld" class="${on('bld')}" title="The game's buildings, ready to place">Buildings</button>` +
    `<span class="sp"></span><button class="ib${PF.view === 'grid' ? ' on' : ''}" data-view="grid" title="Pictures">${icon('grid')}</button><button class="ib${PF.view === 'list' ? ' on' : ''}" data-view="list" title="List: a small picture and the name, one a row">${icon('list')}</button></div>`;
}
function pfTopWire(){
  const q = $('pfb-q');
  q.oninput = () => { PF.q = q.value; const at = q.selectionStart; pfDraw(); const nq = $('pfb-q'); nq.focus(); nq.setSelectionRange(at, at); };
  $('pfb-fav').onclick = () => { PF.fav = !PF.fav; pfDraw(); };
  for (const b of pfBox.querySelectorAll('[data-tab]')) b.onclick = () => {
    PF.tab = b.dataset.tab; pfDraw();
    if (PF.tab === 'sugg' && !PF.sugg) pfSuggest();
    if (PF.tab === 'bld' && !PF.bld.list && PF.bld.mode === 'game') pfBldLoad();
  };
  for (const b of pfBox.querySelectorAll('[data-view]')) b.onclick = () => { PF.view = b.dataset.view; localStorage.setItem('skyforge-prefab-view', PF.view); pfDraw(); };
}
function pfDraw(){
  if (PF.tab === 'bld') return pfBldDraw();
  const mine = PF.tab === 'mine';
  const shown = pfShown();
  pfBox.innerHTML = pfTop() +
    (shown.length ? `<div class="${PF.view === 'list' ? 'pfb-list' : 'pfb-grid'}">${shown.map((p, n) => `<div class="pfb-t" data-n="${n}" title="${esc(p.name)}: ${p.items.length} thing${p.items.length === 1 ? '' : 's'}${p.missing ? ', ' + p.missing + ' not in this load order' : ''}${p.cellname ? ' (as in ' + esc(p.cellname) + ')' : ''}">` +
      (p.picture ? `<img src="/api/prefab/picture?file=${encodeURIComponent(p.file)}&v=${encodeURIComponent(p.saved || '')}" alt="">` : pfPlan(p.items)) +
      (mine ? `<button class="ib pfb-star${p.fav ? ' on' : ''}" data-fav="${n}" title="Favourite">${icon('star')}</button>` : '') +
      (n < 9 ? `<b class="pfb-n" title="Alt+${n + 1} places it">${n + 1}</b>` : '<b class="pfb-n pfb-n0"></b>') +
      `<span>${esc(p.name)}</span><em>${p.items.length} thing${p.items.length === 1 ? '' : 's'}${p.seen ? ' · seen ' + p.seen + '×' : ''}</em></div>`).join('')}</div>`
      : `<div class="empty-note">${mine ? (PF.list.length ? 'Nothing matches.' : 'No prefabs yet: select a few things and press Shift+B (or right-click › Save as a prefab).') : PF.sugg ? 'Nothing matches.' : 'Looking through the game\'s cells…'}</div>`) +
    `<div class="pfb-acts"><button id="pfb-save" title="Shift+B">Save selection</button><button id="pfb-scol" title="One SCOL record for the selected statics (untested in game)">Static collection</button>` +
    `<button id="pfb-merge" title="The selected statics baked into one mesh">Merge into one mesh</button></div>`;
  pfTopWire();
  for (const t of pfBox.querySelectorAll('.pfb-t')){
    const p = shown[+t.dataset.n];
    t.onclick = e => { if (!e.target.closest('[data-fav]')) pfPlace(p); };
    t.ondblclick = e => { if (mine && !e.target.closest('[data-fav]')){ stopPlacing(); pfEdit(p).catch(fail); } };
    t.oncontextmenu = e => { e.preventDefault(); cmShow(e, pfEntries(p, mine)); };
  }
  for (const b of pfBox.querySelectorAll('[data-fav]')) b.onclick = e => { e.stopPropagation(); pfFav(shown[+b.dataset.fav]); };
  $('pfb-save').onclick = () => pfSaveSel().catch(fail);
  $('pfb-scol').onclick = () => pfMake('scol').catch(fail);
  $('pfb-merge').onclick = () => pfMake('stat').catch(fail);
}
function pfEntries(p, mine){
  const E = [{label: 'Place', icon: 'plus', quick: true, run: () => pfPlace(p)}];
  if (mine){
    E.push({label: 'Edit', icon: 'cube', quick: true, run: () => pfEdit(p).catch(fail)});
    E.push({label: 'Rename…', icon: 'record', group: 'Prefab', gicon: 'cube', run: () => pfRename(p).catch(fail)});
    E.push({label: 'Favourite', icon: 'star', group: 'Prefab', checked: !!p.fav, run: () => pfFav(p)});
    E.push({label: 'Delete…', icon: 'trash', group: 'Prefab', danger: true, run: () => pfDelete(p).catch(fail)});
  } else {
    E.push({label: 'Save to my prefabs', icon: 'save', quick: true, run: () => pfKeepSuggestion(p).catch(fail)});
  }
  return E;
}
async function pfSuggest(){
  try {
    const r = await busy('Finding furniture groups in the game\'s cells', () => get('/api/prefab/suggest'));
    PF.sugg = r.suggestions.map(s => Object.assign({file: '', missing: 0}, s));
  } catch (e) { PF.sugg = []; fail(e); }
  pfDraw();
}

// ---------- Buildings: the game's own buildings outside, by style (buildingserve.py) ----------
// Click = in hand with what the game built onto it and its door; right-click for the building alone, its inside, or a
// copy in Mine to build on. Listed once a load (a few seconds).
const PF_STYLE_CHIPS = 6;           // (the six town styles as chips; the rest in More)
async function pfBldLoad(){
  try {
    const r = await busy('Listing the game\'s buildings', () => get('/api/buildings?wait=1'));
    if (r.state !== 'ready') throw new Error(r.error || 'The game\'s buildings aren\'t listed yet.');
    PF.bld.list = r.buildings; PF.bld.styles = r.styles;
    if (!r.styles.some(s => s.id === PF.bld.style) && r.styles.length) PF.bld.style = r.styles[0].id;
  } catch (e) { PF.bld.list = []; fail(e); }
  if (PF.tab === 'bld') pfBldDraw();
}
function pfBldShown(){
  const B = PF.bld, q = PF.q.toLowerCase();
  return (B.list || []).filter(b => b.style === B.style && (!B.door || b.door) && (!B.size || b.cls === B.size) &&
    (!q || b.edid.toLowerCase().includes(q) || (b.name || '').toLowerCase().includes(q)));
}
function pfBldDraw(){
  if (PF.bld.mode === 'new') return pfnDraw();
  const B = PF.bld, shown = pfBldShown();
  const n = s => B.door ? s.doors : s.n;
  const vis = B.styles.filter(s => n(s) > 0 || s.id === B.style);       // (styles with no door left out while With a door)
  const chips = vis.slice(0, PF_STYLE_CHIPS), more = vis.slice(PF_STYLE_CHIPS);
  pfBox.innerHTML = pfTop() + pfnMode() +
    `<div class="pfb-styles">${chips.map(s => `<button data-st="${esc(s.id)}" class="${B.style === s.id ? 'on' : ''}" title="${esc(s.label)}: ${n(s)} building${n(s) === 1 ? '' : 's'}">${esc(s.label)} <em>${n(s)}</em></button>`).join('')}` +
    (more.length ? `<select id="pfb-more" title="More styles"><option value="">More…</option>${more.map(s => `<option value="${esc(s.id)}"${B.style === s.id ? ' selected' : ''}>${esc(s.label)} (${n(s)})</option>`).join('')}</select>` : '') + `</div>` +
    `<div class="pfb-filt"><label title="Only buildings with a door"><input type="checkbox" id="pfb-door"${B.door ? ' checked' : ''}> With a door</label>` +
    `<select id="pfb-size" title="Size by the longer side">${[['', 'Any size'], ['small', 'Small'], ['medium', 'Medium'], ['large', 'Large']].map(([v, t]) => `<option value="${v}"${B.size === v ? ' selected' : ''}>${t}</option>`).join('')}</select></div>` +
    (B.list === null ? `<div class="empty-note">Listing the game's buildings…</div>`
      : shown.length ? `<div class="${PF.view === 'list' ? 'pfb-list' : 'pfb-grid'}">${shown.map((b, i) => `<div class="pfb-t${B.sel === b.key ? ' sel' : ''}" data-i="${i}" title="${esc(b.edid)}: ${b.size[0]} × ${b.size[1]} × ${b.size[2]}${b.inside.length ? ' · leads to ' + esc(b.inside.map(x => x.edid).join(', ')) : ''}">` +
        `<i class="pfb-pic"></i><span>${esc(b.edid)}</span><em>${b.size[0]} × ${b.size[1]}${b.door ? ' · door' : ''} · ${b.placed}×</em></div>`).join('')}</div>`
      : `<div class="empty-note">No building of this style matches.</div>`) +
    `<div class="pfb-acts"><button id="pfb-bplace" title="Place the chosen building">Place</button><button id="pfb-binside" title="Place it and make its inside, doors linked">With its inside</button>` +
    `<button id="pfb-bkeep" title="Copy it into Mine to build on">Save to my prefabs</button></div>`;
  pfTopWire(); pfnModeWire();
  for (const b of pfBox.querySelectorAll('[data-st]')) b.onclick = () => pfBldStyle(b.dataset.st);
  if ($('pfb-more')) $('pfb-more').onchange = e => { if (e.target.value) pfBldStyle(e.target.value); };
  $('pfb-door').onchange = e => { B.door = e.target.checked; pfBldDraw(); };
  $('pfb-size').onchange = e => { B.size = e.target.value; pfBldDraw(); };
  for (const t of pfBox.querySelectorAll('.pfb-t')){
    const b = shown[+t.dataset.i];
    const pic = t.querySelector('.pfb-pic');
    if (typeof shfImg === 'function') pic.replaceWith(shfImg({key: b.key, bkey: b.key, type: 'STAT', model: b.model}, 'pfb-img'));
    t.onclick = () => { B.sel = b.key; pfBldPlace(b).catch(fail); };
    t.oncontextmenu = e => { e.preventDefault(); B.sel = b.key; cmShow(e, pfBldEntries(b)); };
  }
  const chosen = () => shown.find(b => b.key === B.sel);
  const need = f => () => { const b = chosen(); if (!b) return toast('Click a building first'); f(b).catch(fail); };
  $('pfb-bplace').onclick = need(b => pfBldPlace(b));
  $('pfb-binside').onclick = need(b => pfBldPlace(b, {inside: true}));
  $('pfb-bkeep').onclick = need(b => pfBldKeep(b));
  for (const id of ['pfb-bplace', 'pfb-binside', 'pfb-bkeep']) $(id).disabled = !chosen();
  if (chosen() && !chosen().inside.length) $('pfb-binside').disabled = true;
}
function pfBldStyle(id){ PF.bld.style = id; PF.bld.sel = null; localStorage.setItem('skyforge-prefab-style', id); pfBldDraw(); }
function pfBldEntries(b){
  const E = [{label: 'Place', icon: 'plus', quick: true, run: () => pfBldPlace(b).catch(fail)},
    {label: 'Place the building alone', icon: 'cube', quick: true, run: () => pfBldPlace(b, {only: true}).catch(fail)}];
  if (b.inside.length) E.push({label: 'With its inside', icon: 'door', group: 'Building', gicon: 'cube', run: () => pfBldPlace(b, {inside: true}).catch(fail)});
  E.push({label: 'Save to my prefabs', icon: 'save', group: 'Building', gicon: 'cube', run: () => pfBldKeep(b).catch(fail)});
  const twin = b.snow || b.plain;
  const other = twin && (PF.bld.list || []).find(x => x.key === twin);
  if (other) E.push({label: b.snow ? 'Snow version' : 'Without snow', icon: 'plus', group: 'Building', gicon: 'cube', run: () => pfBldPlace(other).catch(fail)});
  return E;
}
async function pfBldItems(b, only){
  return await get('/api/building?key=' + encodeURIComponent(b.key) + (only ? '&only=1' : ''));
}
async function pfBldPlace(b, o){
  o = o || {};
  if (!S.openCell){ toast('Open a place first: double-click it in the Cell View'); return; }
  if (o.inside && !OUT.world){ toast('Open an outdoor place for a building with its inside'); return; }
  const r = await pfBldItems(b, o.only);
  pfPlace({name: b.edid, items: r.items}, o.inside && r.door != null ? {door: r.door, building: b.key} : null, PF.bld.level);
  pfBldDraw();
}
async function pfBldKeep(b){
  const r = await pfBldItems(b);
  const name = await askText('Save to my prefabs', 'Name', b.edid);
  if (!name) return;
  const got = await pfSend({name, items: r.items.map(i => ({base: i.base, p: i.p, s: i.s})), from: 'building: ' + b.edid});
  if (got){ toast('Saved the prefab ' + got.name, 'ok'); await pfLoad(); }
}

// ---------- Buildings › New: draw a size on the grid, a building of a learnt style is made and checked (building builder part 3) ----------
// The style's rules are learnt from the game's own buildings (buildlearn.py); every build is checked closed before it's shown
// (builder.py). Drag on the grid for its size (frames across x along), Door side, Snow; Random and Again give others; Variants
// are the next four of the same size. Place puts it in hand (one Undo); Save to my prefabs keeps it in Mine.
const PFN_ROWS = 6, PFN_COLS = 10;            // (the grid: the sizes checked to build, 3-6 rows by 2-10 columns)
const PFN = {styles: null, loading: false, style: localStorage.getItem('skyforge-newbuild-style') || '', r0: 0, c0: 0, r1: 2, c1: 3,
  seed: 0, door: 'front', snow: false, got: null, err: '', seq: 0, pics: {}, drag: false,
  wing: null, wdrag: null, walls: {},
  hs: {hall: true, west: '', north: '', east: '', extras: []}, hsInside: true, hsFurnished: true, hsCellar: true};   // (a homestead's rooms: Hearthfire's, built by its own rules)
const PFN_HS_SIDES = ['west', 'north', 'east'], PFN_HS_KINDS = ['', 'porch', 'longhouse', 'tower'];
const PFN_HS_WORD = {'': 'none', porch: 'porch', longhouse: 'longhouse', tower: 'tower'};
function pfnIsHs(){ const st = pfnStyle(); return !!st && st.kind === 'sections'; }
function pfnHsQ(hs){ hs = hs || PFN.hs; return `&hall=${hs.hall ? 1 : 0}` + PFN_HS_SIDES.map(sd => hs[sd] ? `&${sd}=${hs[sd]}` : '').join('') + ((hs.extras || []).length ? '&extras=' + hs.extras.join(',') : ''); }
function pfnHsExtras(){ const st = pfnStyle(); return (st && st.extras) || []; }
function pfnHsWords(hs){
  const w = PFN_HS_SIDES.filter(sd => hs[sd]).map(sd => `${sd} ${hs[sd]}`);
  const ex = (hs.extras || []).map(id => (pfnHsExtras().find(e => e.id === id) || {}).label).filter(Boolean).map(t => t.toLowerCase());
  return (hs.hall || w.length ? 'main hall' + (w.length ? ', ' + w.join(', ') : '') : 'small house only') + (ex.length ? '; ' + ex.join(', ') : '');
}
function pfnHsRandom(){
  const hs = {hall: Math.random() < 0.9, west: '', north: '', east: '', extras: []};
  if (hs.hall) for (const sd of PFN_HS_SIDES) hs[sd] = PFN_HS_KINDS[Math.floor(Math.random() * 4)];
  hs.extras = pfnHsExtras().filter(() => Math.random() < 0.4).map(e => e.id);
  return hs;
}   // (walls: {panel id: 'plain' | 'window' | 'door'}, chosen on the grid)      // (wing: {at: 'start' | 'end', w: grid columns 1 or 2, h: its length}: an L)
function pfnSize(){ return {rows: Math.abs(PFN.r1 - PFN.r0) + 1, cols: Math.abs(PFN.c1 - PFN.c0) + 1}; }
function pfnStyle(){ return (PFN.styles || []).find(s => s.id === PFN.style) || (PFN.styles || [])[0]; }
function pfnCan(st, rows, cols){ return !!st && (st.can || []).some(([r, c]) => r === Math.min(rows, 3) && c === Math.min(cols, 3)); }
function pfnBox(){ return {r0: Math.min(PFN.r0, PFN.r1), r1: Math.max(PFN.r0, PFN.r1), c0: Math.min(PFN.c0, PFN.c1), c1: Math.max(PFN.c0, PFN.c1)}; }
// (the wing's grid cells: above the main shape's top row, at its left or right end)
function pfnWingCells(){
  const b = pfnBox(), w = PFN.wing;
  if (!w) return null;
  const c0 = w.at === 'end' ? b.c1 - w.w + 1 : b.c0;
  return {c0, c1: c0 + w.w - 1, r0: b.r1 + 1, r1: b.r1 + w.h};
}
// (a wing one column wide is a one-row wing, two columns a three-row one: the corners the game has)
function pfnWingRows(st, w){ const x = ((st && st.wings) || []).find(x => x.width === w); return x ? x.rows : 0; }
// why the drawn shape can't be built, or '' (the same rules as builder.can_l)
function pfnWhy(){
  const st = pfnStyle(), {rows, cols} = pfnSize(), w = PFN.wing;
  if (!st) return 'No style';
  if (st.kind === 'sections') return '';
  if (!pfnCan(st, rows, cols)) return `The game has no closed ${st.label.toLowerCase()} of ${rows} × ${cols} frames to learn that from.`;
  if (!w) return '';
  const wr = pfnWingRows(st, w.w);
  if (!wr) return `The game has no L-shaped ${st.label.toLowerCase()} with a wing ${w.w} column${w.w === 1 ? '' : 's'} wide.`;
  if (pfnBox().r1 + w.h > PFN_ROWS - 1) return 'The wing runs off the grid.';
  if (!pfnCan(st, wr, w.h)) return `The game has no closed ${st.label.toLowerCase()} of ${wr} × ${w.h} frames for the wing.`;
  if (cols < w.w + 1) return 'Make the main part longer than the wing is wide: the corner needs an end wall beside it.';
  return '';
}
async function pfnLoad(){
  if (PFN.loading) return;
  PFN.loading = true;
  try {
    const r = await busy('Learning the building styles from the game', () => get('/api/buildstyles?wait=1'));
    if (r.state !== 'ready') throw new Error(r.error || 'The building styles aren\'t learnt yet.');
    PFN.styles = r.styles;
    if (!pfnStyle() || PFN.style !== pfnStyle().id) PFN.style = r.styles.length ? r.styles[0].id : '';
  } catch (e) { PFN.styles = []; PFN.err = e.message || String(e); }
  PFN.loading = false;
  if (PF.tab === 'bld' && PF.bld.mode === 'new') pfBldDraw();
}
function pfnWingQ(){ const w = PFN.wing; return w ? `&wrows=${pfnWingRows(pfnStyle(), w.w)}&wcols=${w.h}&wat=${w.at}` : ''; }
function pfnWallsQ(){ return Object.keys(PFN.walls).length ? '&walls=' + encodeURIComponent(JSON.stringify(PFN.walls)) : ''; }
function pfnKey(seed, hs){ if (pfnIsHs()) return [PFN.style, pfnHsQ(hs)].join('|'); const {rows, cols} = pfnSize(); return [PFN.style, rows, cols, seed, PFN.door, PFN.snow ? 1 : 0, pfnWingQ(), pfnWallsQ()].join('|'); }
async function pfnAsk(seed, hs){
  if (pfnIsHs()) return await get(`/api/building/new?style=${encodeURIComponent(PFN.style)}${pfnHsQ(hs)}`);
  const {rows, cols} = pfnSize();
  return await get(`/api/building/new?style=${encodeURIComponent(PFN.style)}&rows=${rows}&cols=${cols}&seed=${seed}&door=${PFN.door}&snow=${PFN.snow ? 1 : 0}${pfnWingQ()}${pfnWallsQ()}`);
}
// (made again whenever the size, seed, door or snow changes; an older answer arriving late is dropped)
async function pfnBuild(){
  const seq = ++PFN.seq, st = pfnStyle(), {rows, cols} = pfnSize();
  PFN.got = null; PFN.err = '';
  if (!st){ pfnShow(); return; }
  const why = pfnWhy();
  if (why){ PFN.err = why; pfnShow(); return; }
  pfnShow();
  try {
    const r = await pfnAsk(PFN.seed);
    if (seq !== PFN.seq) return;
    PFN.got = r;
  } catch (e) { if (seq !== PFN.seq) return; PFN.err = e.message || String(e); }
  pfnShow();
  if (PFN.got) pfnVariants(seq);
}
// (Homestead: a plan of the house, small house in front, main hall, a slot on each side; click a slot to change it)
function pfnHsHtml(){
  const hs = PFN.hs, slot = sd => `<button class="pfn-hs-slot${hs[sd] ? ' on' : ''}" data-side="${sd}"${hs.hall ? '' : ' disabled'} title="The ${sd} wing: ${PFN_HS_WORD[hs[sd]]}. Click: ${PFN_HS_WORD[PFN_HS_KINDS[(PFN_HS_KINDS.indexOf(hs[sd]) + 1) % 4]]}">${hs[sd] ? hs[sd][0].toUpperCase() + hs[sd].slice(1) : '+ ' + sd}</button>`;
  return `<div class="pfn-hs" id="pfn-hs"><i></i>${slot('north')}<i></i>${slot('west')}` +
    `<button class="pfn-hs-hall${hs.hall ? ' on' : ''}" id="pfn-hs-hall" title="${hs.hall ? 'The main hall: two floors. Click: the small house alone' : 'Click: build the main hall behind the small house'}">Main hall</button>${slot('east')}` +
    `<i></i><div class="pfn-hs-small" title="The small house: always there; with the hall it becomes the entrance">Small house</div><i></i></div>` +
    `<div class="pfb-styles pfn-hs-ex" title="What the steward or you add outside: click to have it or not">${pfnHsExtras().map(e => `<button data-ex="${esc(e.id)}" class="${(hs.extras || []).includes(e.id) ? 'on' : ''}" title="${esc(e.label)}: ${e.pieces} piece${e.pieces === 1 ? '' : 's'}, set on the ground where they land">${esc(e.label)}</button>`).join('')}</div>` +
    `<div class="pfb-filt"><label title="Also make its inside, as the game has it with these rooms, the doors leading in (outdoors only)"><input type="checkbox" id="pfn-hs-in"${PFN.hsInside ? ' checked' : ''}> With its inside</label>` +
    `<label title="Every room's furniture, as if all of it was made at the room's workbench"><input type="checkbox" id="pfn-hs-fur"${PFN.hsFurnished ? ' checked' : ''}${PFN.hsInside ? '' : ' disabled'}> Furnished</label>` +
    `<label title="The cellar under the main hall, its own interior, a trapdoor in the hall leading down"><input type="checkbox" id="pfn-hs-cel"${PFN.hsCellar ? ' checked' : ''}${PFN.hsInside && hs.hall ? '' : ' disabled'}> Cellar</label></div>`;
}
function pfnHtml(){
  const st = pfnStyle(), {rows, cols} = pfnSize();
  if (PFN.styles === null) return `<div class="empty-note">Learning the building styles…</div>`;
  if (!PFN.styles.length) return `<div class="empty-note">${esc(PFN.err || 'No building style could be learnt from this load order.')}</div>`;
  const cells = [];
  for (let r = PFN_ROWS - 1; r >= 0; r--) for (let c = 0; c < PFN_COLS; c++) cells.push(`<i data-r="${r}" data-c="${c}"></i>`);
  const ok = !pfnWhy();
  const hsMode = st && st.kind === 'sections';
  return `<div class="pfb-styles">${PFN.styles.map(s => `<button data-nst="${esc(s.id)}" class="${s.id === PFN.style ? 'on' : ''}" title="${esc(s.label)}: ${s.kind === 'sections' ? 'Hearthfire\'s homestead, put together by the game\'s own building rules' : `learnt from ${s.buildings} of the game's buildings, ${s.closed} of them closed`}">${esc(s.label)}</button>`).join('')}</div>` +
    (hsMode ? pfnHsHtml() + `<div class="pfn-size" id="pfn-size"></div>` : `<div class="pfn-grid${ok ? '' : ' no'}" id="pfn-grid" title="Drag for the size: frames across (up) by along (right). The front is the bottom edge. Drag up from just above it for a wing (an L). Click a wall's mark: plain, window, doorway.">${cells.join('')}<b class="pfn-door" id="pfn-door"></b></div>` +
    `<div class="pfn-size" id="pfn-size"></div>` +
    `<div class="pfb-filt"><label title="The side the doorway goes on (the front is the grid's bottom edge); a doorway you click on a wall takes its place">Door <select id="pfn-dside">${[['front', 'Front'], ['back', 'Back'], ['left', 'Left'], ['right', 'Right'], ['', 'None']].map(([v, t]) => `<option value="${v}"${PFN.door === v ? ' selected' : ''}>${t}</option>`).join('')}</select></label>` +
    `<label title="Snow-covered pieces, as the game's snowy shacks"><input type="checkbox" id="pfn-snow"${PFN.snow ? ' checked' : ''}> Snow</label></div>`) +
    `<div class="pfn-pic" id="pfn-pic"></div>` +
    `<div class="pfn-vars" id="pfn-vars" title="${hsMode ? 'Other homesteads' : 'Others of the same size'}: click one to take it"></div>`;
}
function pfnActs(){
  return `<div class="pfb-acts"><button id="pfn-random" title="A building of a random size">Random</button><button id="pfn-again" title="Another of the same size">Again</button>` +
    `<button id="pfn-place" class="primary" title="Put it in hand to place: one Undo">Place</button><button id="pfn-keep" title="Copy it into Mine to build on">Save to my prefabs</button></div>`;
}
// (Buildings › Game's | New: the same place on the tab so nothing moves when it changes)
function pfnMode(){
  const on = m => PF.bld.mode === m ? 'on' : '';
  return `<div class="pfn-mode"><button data-bm="game" class="${on('game')}" title="The game's own buildings">Game's</button>` +
    `<button data-bm="new" class="${on('new')}" title="Make a new building in a style learnt from the game">New</button>` +
    `<label class="pfn-level" title="When placed outdoors: the ground levelled under it and trees and rocks inside it taken away, one Undo with it"><input type="checkbox" id="pfn-level"${PF.bld.level ? ' checked' : ''}> Level the ground</label></div>`;
}
function pfnModeWire(){
  if ($('pfn-level')) $('pfn-level').onchange = e => { PF.bld.level = e.target.checked; localStorage.setItem('skyforge-prefab-level', PF.bld.level ? 'on' : 'off'); };
  for (const b of pfBox.querySelectorAll('[data-bm]')) b.onclick = () => {
    PF.bld.mode = b.dataset.bm; localStorage.setItem('skyforge-prefab-bmode', PF.bld.mode); pfBldDraw();
    if (PF.bld.mode === 'game' && !PF.bld.list) pfBldLoad();
  };
}
function pfnDraw(){
  pfBox.innerHTML = pfTop() + pfnMode() + `<div class="pfb-new">${pfnHtml()}</div>` + (PFN.styles && PFN.styles.length ? pfnActs() : '');
  pfTopWire(); pfnModeWire(); pfnWire();
  if (PFN.styles === null) pfnLoad();
  else if (!PFN.got && !PFN.err) pfnBuild();
  else if (PFN.got) pfnVariants(PFN.seq);       // (redrawn: the small pictures again, from what's kept)
}
function pfnWire(){
  for (const b of pfBox.querySelectorAll('[data-nst]')) b.onclick = () => {
    PFN.style = b.dataset.nst; localStorage.setItem('skyforge-newbuild-style', PFN.style); PFN.got = null; pfBldDraw();
  };
  if (!$('pfn-pic')) return;
  $('pfn-pic').oncontextmenu = e => { e.preventDefault(); cmShow(e, pfnEntries()); };
  $('pfn-random').onclick = () => pfnRandom();
  $('pfn-again').onclick = () => { PFN.seed++; pfnBuild(); };
  $('pfn-place').onclick = () => pfnPlace();
  $('pfn-keep').onclick = () => pfnKeep().catch(fail);
  if ($('pfn-hs')){
    // (Homestead: click a side to change its wing, the hall to have it or not)
    for (const b of pfBox.querySelectorAll('.pfn-hs-slot')) b.onclick = () => {
      const sd = b.dataset.side;
      PFN.hs[sd] = PFN_HS_KINDS[(PFN_HS_KINDS.indexOf(PFN.hs[sd]) + 1) % 4];
      pfBldDraw(); pfnBuild();
    };
    $('pfn-hs-hall').onclick = () => {
      PFN.hs.hall = !PFN.hs.hall;
      if (!PFN.hs.hall) for (const sd of PFN_HS_SIDES) PFN.hs[sd] = '';
      pfBldDraw(); pfnBuild();
    };
    $('pfn-hs').oncontextmenu = e => { e.preventDefault(); cmShow(e, pfnEntries()); };
    $('pfn-hs-in').onchange = e => { PFN.hsInside = e.target.checked; $('pfn-hs-fur').disabled = !PFN.hsInside; $('pfn-hs-cel').disabled = !PFN.hsInside || !PFN.hs.hall; };
    $('pfn-hs-cel').onchange = e => { PFN.hsCellar = e.target.checked; };
    for (const b of pfBox.querySelectorAll('[data-ex]')) b.onclick = () => {
      const ex = PFN.hs.extras = (PFN.hs.extras || []).slice(), id = b.dataset.ex, n = ex.indexOf(id);
      if (n >= 0) ex.splice(n, 1); else ex.push(id);
      pfBldDraw(); pfnBuild();
    };
    $('pfn-hs-fur').onchange = e => { PFN.hsFurnished = e.target.checked; };
    $('pfn-again').disabled = true;
    pfnShow();
    return;
  }
  if (!$('pfn-grid')) return;
  const grid = $('pfn-grid');
  const cellAt = e => { const t = document.elementFromPoint(e.clientX, e.clientY); return t && t.parentElement === grid && t.dataset.r != null ? t : null; };
  // (a drag that starts in the row just above the shape, over it, draws a wing; any other drag a new shape)
  const wingTo = (r, c) => {
    const b = pfnBox(), s = PFN.wdrag;
    const w = Math.abs(c - s) >= 1 ? 2 : 1;
    const at = w === 2 ? (Math.min(c, s) - b.c0 <= b.c1 - Math.max(c, s) ? 'start' : 'end') : (s - b.c0 <= b.c1 - s ? 'start' : 'end');
    PFN.wing = {at, w, h: Math.max(1, Math.min(PFN_ROWS - 1 - b.r1, r - b.r1))};
  };
  grid.onpointerdown = e => {
    const t = cellAt(e); if (!t || e.button !== 0) return;
    e.preventDefault(); grid.setPointerCapture(e.pointerId); PFN.drag = true;
    const r = +t.dataset.r, c = +t.dataset.c, b = pfnBox(), st = pfnStyle();
    if (st && (st.wings || []).length && r === b.r1 + 1 && c >= b.c0 && c <= b.c1){ PFN.wdrag = c; wingTo(r, c); }
    else { PFN.wdrag = null; PFN.wing = null; PFN.walls = {}; PFN.r0 = PFN.r1 = r; PFN.c0 = PFN.c1 = c; }
    pfnGrid();
  };
  grid.onpointermove = e => {
    if (!PFN.drag) return;
    const t = cellAt(e); if (!t) return;
    const r = +t.dataset.r, c = +t.dataset.c;
    if (PFN.wdrag != null){ wingTo(r, c); pfnGrid(); return; }
    if (PFN.r1 !== r || PFN.c1 !== c){ PFN.r1 = r; PFN.c1 = c; pfnGrid(); }
  };
  grid.onpointerup = grid.onpointercancel = () => { if (!PFN.drag) return; PFN.drag = false; pfnBuild(); };
  grid.oncontextmenu = e => { e.preventDefault(); cmShow(e, pfnEntries()); };
  $('pfn-dside').onchange = e => { PFN.door = e.target.value; pfnGrid(); pfnBuild(); };
  $('pfn-snow').onchange = e => { PFN.snow = e.target.checked; pfnBuild(); };
  pfnGrid(); pfnShow();
}
function pfnEntries(){
  const hs = pfnIsHs();
  return [{label: 'Place', icon: 'plus', quick: true, run: pfnPlace}]
    .concat(hs ? [] : [{label: 'Again', icon: 'refresh', quick: true, run: () => { PFN.seed++; pfnBuild(); }}])
    .concat([{label: 'Random building', icon: 'refresh', group: 'Building', gicon: 'cube', run: pfnRandom},
      {label: 'Save to my prefabs', icon: 'save', group: 'Building', gicon: 'cube', run: () => pfnKeep().catch(fail)}])
    .concat(!hs && Object.keys(PFN.walls).length ? [{label: 'Walls as they came', icon: 'revert', group: 'Building', gicon: 'cube', run: () => { PFN.walls = {}; pfnBuild(); }}] : [])
    .concat(!hs && PFN.wing ? [{label: 'Take the wing off', icon: 'x', group: 'Building', gicon: 'cube', run: () => { PFN.wing = null; pfnBuild(); }}] : []);
}
// (the drawn rectangle and the door's side, redrawn while dragging without asking the server)
function pfnGrid(){
  const grid = $('pfn-grid'); if (!grid) return;
  const {r0, r1, c0, c1} = pfnBox(), wc = pfnWingCells();
  for (const t of grid.querySelectorAll('i')){
    const r = +t.dataset.r, c = +t.dataset.c;
    t.classList.toggle('in', r >= r0 && r <= r1 && c >= c0 && c <= c1);
    t.classList.toggle('wg', !!wc && r >= wc.r0 && r <= wc.r1 && c >= wc.c0 && c <= wc.c1);
  }
  const {rows, cols} = pfnSize(), ok = !pfnWhy();
  grid.classList.toggle('no', !ok);
  // (the door's mark on the drawn shape's side; in CSS terms of the grid's own size, so it's right even while the
  // panel is hidden behind another tab)
  const d = $('pfn-door');
  const X = k => `calc(4px + ${k} * ((100% - ${8 + 2 * (PFN_COLS - 1)}px) / ${PFN_COLS} + 2px) - ${k > c0 ? 2 : 0}px)`;
  const Y = k => `calc(4px + ${k} * ((100% - ${8 + 2 * (PFN_ROWS - 1)}px) / ${PFN_ROWS} + 2px) - ${k > PFN_ROWS - 1 - r1 ? 2 : 0}px)`;
  const top = PFN_ROWS - 1 - r1, bot = PFN_ROWS - r0;          // (rows are drawn top-down from the last)
  const mx = `calc((${X(c0)} + ${X(c1 + 1)}) / 2)`, my = `calc((${Y(top)} + ${Y(bot)}) / 2)`;
  const at = {front: [mx, `calc(${Y(bot)} + 1px)`, 'h'], back: [mx, `calc(${Y(top)} - 1px)`, 'h'],
    left: [`calc(${X(c0)} - 1px)`, my, 'v'], right: [`calc(${X(c1 + 1)} + 1px)`, my, 'v']}[PFN.door];
  d.style.display = at && !(PFN.got && PFN.got.panels && !PFN.drag) ? '' : 'none';
  if (at){ d.style.left = at[0]; d.style.top = at[1]; d.className = 'pfn-door ' + at[2]; }
  pfnMarks(grid, r0, r1);
  const s = $('pfn-size');
  const wtxt = PFN.wing ? ` + wing ${pfnWingRows(pfnStyle(), PFN.wing.w) || '?'} × ${PFN.wing.h}` : '';
  if (s) s.textContent = `${rows} × ${cols}${wtxt} frames` + (PFN.got && ok && PFN.got.rows === rows && PFN.got.cols === cols
    ? ` · ${PFN.got.size[0].toLocaleString()} × ${PFN.got.size[1].toLocaleString()} · ${PFN.got.items.length} pieces` + (PFN.got.bigger_than_the_game ? ' · bigger than the game\'s' : '') : '');
  if (s) s.title = PFN.got ? `${PFN.got.size[0].toLocaleString()} × ${PFN.got.size[1].toLocaleString()} game units: about ${Math.round(PFN.got.size[0] / 45)} people side by side along it (a person is about 45 across and 128 tall)` : '';
}
// (a mark on each wall panel's side of its grid cell: plain, window, or gold for a doorway; a click changes it)
const PFN_KINDS = ['plain', 'window', 'door'], PFN_KIND_WORD = {plain: 'plain wall', window: 'window', door: 'doorway'};
function pfnMarks(grid, r0, r1){
  for (const m of grid.querySelectorAll('.pfn-wall')) m.remove();
  const g = PFN.got;
  if (!g || !g.panels || PFN.drag || PFN.err) return;
  const c0 = pfnBox().c0;
  const span = (n, k) => `((100% - ${8 + 2 * (n - 1)}px) / ${n})`;
  const L = c => `calc(4px + ${c} * (${span(PFN_COLS)} + 2px))`, R = c => `calc(4px + ${c} * (${span(PFN_COLS)} + 2px) + ${span(PFN_COLS)})`;
  const T = t => `calc(4px + ${t} * (${span(PFN_ROWS)} + 2px))`, B = t => `calc(4px + ${t} * (${span(PFN_ROWS)} + 2px) + ${span(PFN_ROWS)})`;
  for (const pn of g.panels){
    const c = c0 + pn.c, row = r0 + pn.r, t = PFN_ROWS - 1 - row;
    if (c < 0 || c >= PFN_COLS || t < 0 || t >= PFN_ROWS) continue;
    const m = document.createElement('b');
    m.className = 'pfn-wall k-' + pn.kind + (pn.side === 'w' || pn.side === 'e' ? ' v' : ' h');
    m.dataset.id = pn.id;
    const mx = `calc((${L(c)} + ${R(c)}) / 2)`, my = `calc((${T(t)} + ${B(t)}) / 2)`;
    const at = {s: [mx, `calc(${B(t)} + 1px)`], n: [mx, `calc(${T(t)} - 1px)`], w: [`calc(${L(c)} - 1px)`, my], e: [`calc(${R(c)} + 1px)`, my]}[pn.side];
    m.style.left = at[0]; m.style.top = at[1];
    const next = PFN_KINDS[(PFN_KINDS.indexOf(pn.kind) + 1) % 3];
    m.title = `A ${PFN_KIND_WORD[pn.kind]}. Click: ${PFN_KIND_WORD[next]}`;
    m.onpointerdown = e => { e.stopPropagation(); e.preventDefault(); };
    m.onclick = e => { e.stopPropagation(); PFN.walls[pn.id] = next; pfnBuild(); };
    grid.appendChild(m);
  }
}
async function pfnShow(){
  pfnGrid();
  const box = $('pfn-pic'); if (!box) return;
  for (const id of ['pfn-place', 'pfn-keep', 'pfn-again']) if ($(id)) $(id).disabled = !PFN.got || (id === 'pfn-again' && pfnIsHs());
  if (pfnIsHs() && $('pfn-size')) $('pfn-size').textContent = PFN.got ? `${pfnHsWords(PFN.hs)} · ${PFN.got.size[0].toLocaleString()} × ${PFN.got.size[1].toLocaleString()} · ${PFN.got.items.length} pieces` : pfnHsWords(PFN.hs);
  if (PFN.err){ box.innerHTML = `<div class="pfn-msg">${esc(PFN.err)}</div>`; $('pfn-vars').innerHTML = ''; return; }
  if (!PFN.got){ box.innerHTML = `<div class="pfn-msg">Making it…</div>`; return; }
  const key = pfnKey(PFN.got.seed), got = PFN.got;
  if (PFN.pics[key]){ box.innerHTML = `<img src="${PFN.pics[key]}" alt="">`; box.title = pfnTitle(got); return; }
  box.innerHTML = `<div class="pfn-msg">Drawing it…</div>`;
  const url = await pfnPicture(got.items, 360, 200);
  if (url) PFN.pics[key] = url;
  if (PFN.got !== got || !$('pfn-pic')) return;
  $('pfn-pic').innerHTML = url ? `<img src="${url}" alt="">` : `<div class="pfn-msg">${got.items.length} pieces (no picture: the 3D view isn't available)</div>`;
  $('pfn-pic').title = pfnTitle(got);
}
function pfnTitle(g){ if (g.kind === 'sections') return `${g.label}: ${pfnHsWords({hall: g.hall, ...g.wings, extras: g.extras})}, as Hearthfire builds it`; return `${g.label} ${g.rows} × ${g.cols}${g.wing ? ` with a wing ${g.wing.rows} × ${g.wing.cols} (its corner as the game's at ${g.wing.example.cell})` : ''}, number ${g.seed + 1}: checked closed (walls all round, roof over every frame)`; }
async function pfnHsVariants(seq){
  const box = $('pfn-vars'); if (!box) return;
  const seen = new Set([pfnHsQ()]), outs = [];
  for (let n = 0; outs.length < 4 && n < 40; n++){ const h = pfnHsRandom(); if (!seen.has(pfnHsQ(h))){ seen.add(pfnHsQ(h)); outs.push(h); } }
  box.innerHTML = outs.map((h, n) => `<div class="pfn-var" data-n="${n}" title="${esc(pfnHsWords(h))}: click to take it"><span>…</span></div>`).join('');
  for (const t of box.querySelectorAll('.pfn-var')) t.onclick = () => { PFN.hs = Object.assign({}, outs[+t.dataset.n]); pfBldDraw(); pfnBuild(); };
  for (let n = 0; n < outs.length; n++){
    if (seq !== PFN.seq) return;
    const key = pfnKey(0, outs[n]);
    let url = PFN.pics[key];
    if (!url){
      try { const r = await pfnAsk(0, outs[n]); if (seq !== PFN.seq) return; url = await pfnPicture(r.items, 160, 120); if (url) PFN.pics[key] = url; }
      catch (e) { url = null; }
    }
    const t = box.querySelector(`[data-n="${n}"]`);
    if (t && seq === PFN.seq) t.innerHTML = url ? `<img src="${url}" alt="">` : '<span>—</span>';
  }
}
async function pfnVariants(seq){
  if (pfnIsHs()) return pfnHsVariants(seq);
  const box = $('pfn-vars'); if (!box) return;
  const seeds = [1, 2, 3, 4].map(n => PFN.seed + n);
  box.innerHTML = seeds.map(s => `<div class="pfn-var" data-seed="${s}" title="Number ${s + 1}: click to take it"><span>…</span></div>`).join('');
  for (const t of box.querySelectorAll('.pfn-var')) t.onclick = () => { PFN.seed = +t.dataset.seed; pfnBuild(); };
  for (const s of seeds){
    if (seq !== PFN.seq) return;
    const key = pfnKey(s);
    let url = PFN.pics[key];
    if (!url){
      try { const r = await pfnAsk(s); if (seq !== PFN.seq) return; url = await pfnPicture(r.items, 160, 120); if (url) PFN.pics[key] = url; }
      catch (e) { url = null; }
    }
    const t = box.querySelector(`[data-seed="${s}"]`);
    if (t && seq === PFN.seq) t.innerHTML = url ? `<img src="${url}" alt="">` : '<span>—</span>';
  }
}
function pfnRandom(){
  const st = pfnStyle(); if (!st) return;
  if (st.kind === 'sections'){ PFN.hs = pfnHsRandom(); pfBldDraw(); pfnBuild(); return; }
  const ok = [];
  for (let r = 1; r <= Math.min(PFN_ROWS, 5); r++) for (let c = 1; c <= Math.min(PFN_COLS, 7); c++) if (pfnCan(st, r, c)) ok.push([r, c]);
  if (!ok.length) return;
  const [r, c] = ok[Math.floor(Math.random() * ok.length)];
  PFN.r0 = 0; PFN.c0 = 0; PFN.r1 = r - 1; PFN.c1 = c - 1; PFN.seed = Math.floor(Math.random() * 1000);
  PFN.wing = null;
  // (an L now and then, when the style has corners: a wing that fits, at either end)
  if ((st.wings || []).length && Math.random() < 0.4){
    const fits = [];
    for (const w of st.wings) for (let h = 1; h <= PFN_ROWS - 1 - (r - 1); h++) for (const at of ['start', 'end']){
      PFN.wing = {at, w: w.width, h};
      if (!pfnWhy()) fits.push(PFN.wing);
    }
    PFN.wing = fits.length ? fits[Math.floor(Math.random() * fits.length)] : null;
  }
  pfnBuild();
}
function pfnName(){ const g = PFN.got; if (g.kind === 'sections') return `New homestead (${pfnHsWords({hall: g.hall, ...g.wings, extras: g.extras})})`; return `New ${g.label.toLowerCase()} ${g.rows}×${g.cols}${g.wing ? ' L' + g.wing.rows + '×' + g.wing.cols : ''} #${g.seed + 1}`; }
function pfnPlace(){
  if (!PFN.got) return;
  if (pfnIsHs() && PFN.hsInside){
    if (!OUT.world){ toast('Open an outdoor place for a homestead with its inside'); return; }
    const doors = PFN.got.items.map((it, n) => it.door && it.ref ? [n, it.ref] : null).filter(Boolean);
    pfPlace({name: pfnName(), items: PFN.got.items}, {homestead: Object.assign({furnished: PFN.hsFurnished, cellar: PFN.hsCellar && PFN.hs.hall}, PFN.hs), doors}, PF.bld.level);
    return;
  }
  pfPlace({name: pfnName(), items: PFN.got.items}, null, PF.bld.level);
}
async function pfnKeep(){
  if (!PFN.got) return;
  const g = PFN.got, name = await askText('Save to my prefabs', 'Name', pfnName());
  if (!name) return;
  const r = await pfSend({name, items: g.items.map(i => ({base: i.base, p: i.p, s: i.s})), picture: PFN.pics[pfnKey(g.seed)] || '',
    from: `new building: ${g.label} ${g.rows} x ${g.cols}${g.wing ? ` with a wing ${g.wing.rows} x ${g.wing.cols}` : ''}, number ${g.seed + 1}`});
  if (r){ toast('Saved the prefab ' + r.name, 'ok'); await pfLoad(); }
}
// a picture of many things at once (the building's pieces where they stand), from the front a little to the side and
// above, on the shelf's own small renderer (taken in turns with the shelf's pictures)
async function pfnPicture(items, w, h){
  if (typeof shfPicInit !== 'function' || !shfPicInit()) return null;
  while (SHP.busy) await new Promise(r => setTimeout(r, 60));
  SHP.busy = true;
  try {
    const parts = {}, bases = [...new Set(items.map(i => i.base))];
    await Promise.all(bases.map(async b => {
      const it = items.find(i => i.base === b);
      try { parts[b] = await thingParts({key: b, bkey: b, type: it.type || 'STAT', model: it.model}); } catch (e) { parts[b] = null; }
    }));
    const mats = [];
    for (const b of bases) for (const p of (parts[b] && parts[b].parts) || []) if (p[1] && p[1].userData) mats.push(p[1]);
    for (const m of mats) if (m.userData.tex) texture(m.userData.tex, true);
    await Promise.race([Promise.all(mats.map(m => m.userData.ready).filter(Boolean)), new Promise(r => setTimeout(r, 20000))]);
    const g = new T.Group();
    for (const it of items){
      const got = parts[it.base];
      if (!got || !got.parts || !got.parts.length || got.parts[0][0] === STANDIN) continue;
      const o = new T.Group();
      o.position.set(it.p[0], it.p[1], it.p[2]); o.rotation.set(-it.p[3], -it.p[4], -it.p[5], 'XYZ');
      o.scale.setScalar((it.s || 1) * (got.scale || 1));
      for (const [geo, mat] of got.parts) o.add(new T.Mesh(geo, mat));
      g.add(o);
    }
    g.updateMatrixWorld(true);
    const box = new T.Box3().setFromObject(g);
    if (box.isEmpty()) return null;
    const c = box.getCenter(new T.Vector3()), size = box.getSize(new T.Vector3());
    const rad = Math.max(size.length() / 2, 1);
    const dir = new T.Vector3(0.55, -1, 0.6).normalize();      // (the front is -y)
    const fov = T.MathUtils.degToRad(SHP.cam.fov / 2);
    const dist = rad / Math.sin(Math.min(fov, Math.atan(Math.tan(fov) * w / h))) * 1.02;
    SHP.cam.aspect = w / h;
    SHP.cam.position.copy(c).addScaledVector(dir, dist);
    SHP.cam.near = Math.max(0.5, dist - rad * 2); SHP.cam.far = dist + rad * 2;
    SHP.cam.updateProjectionMatrix(); SHP.cam.lookAt(c);
    SHP.scene.add(g);
    SHP.r.setSize(w * 2, h * 2, false);
    const wf = mats.map(m => m.wireframe);
    for (const m of mats) m.wireframe = false;
    SHP.r.render(SHP.scene, SHP.cam);
    mats.forEach((m, i) => { m.wireframe = wf[i]; });
    SHP.scene.remove(g);
    // (cut to what was drawn, a little room round it, then fitted to w x h: the camera frames the building's round
    // bounds, which left a long shack a strip in the middle)
    const src = SHP.r.domElement, cw = src.width, ch = src.height;
    const tmp = document.createElement('canvas'); tmp.width = cw; tmp.height = ch;
    const tc = tmp.getContext('2d'); tc.drawImage(src, 0, 0);
    const px = tc.getImageData(0, 0, cw, ch).data;
    let x0 = cw, y0 = ch, x1 = -1, y1 = -1;
    for (let y = 0; y < ch; y++) for (let x = 0; x < cw; x++) if (px[(y * cw + x) * 4 + 3] > 8){
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
    }
    SHP.r.setSize(160, 160, false); SHP.cam.aspect = 1; SHP.cam.updateProjectionMatrix();
    if (x1 < 0) return null;
    const bw = x1 - x0 + 1, bh = y1 - y0 + 1, k = Math.min(w * 0.94 / bw, h * 0.94 / bh);
    const out = document.createElement('canvas'); out.width = w; out.height = h;
    out.getContext('2d').drawImage(tmp, x0, y0, bw, bh, (w - bw * k) / 2, (h - bh * k) / 2, bw * k, bh * k);
    return out.toDataURL('image/png');
  } catch (e) { return null; } finally { SHP.busy = false; shfPicWork(); }
}
{
  const st = document.createElement('style');
  st.textContent = `
.pfn-mode{display:flex;gap:4px}
.pfn-mode button{padding:2px 9px;font-size:12px}
.pfn-mode button.on{border-color:var(--accent);color:var(--accent)}
.pfn-mode .pfn-level{margin-left:auto;display:flex;gap:4px;align-items:center;font-size:12px;white-space:nowrap}
.pfn-grid{position:relative;display:grid;grid-template-columns:repeat(${PFN_COLS},1fr);gap:2px;padding:4px;border:1px solid var(--line);border-radius:6px;background:var(--bg);user-select:none;touch-action:none;cursor:crosshair;flex:none}
.pfn-grid i{display:block;aspect-ratio:1.9;border-radius:2px;background:var(--panel2)}
.pfn-grid i.in{background:var(--accent);opacity:.75}
.pfn-grid.no i.in{background:var(--err, #c55);opacity:.6}
.pfn-grid i.wg{background:var(--accent);opacity:.45}
.pfn-hs{display:grid;grid-template-columns:1fr 1.3fr 1fr;grid-template-rows:auto auto auto;gap:4px;flex:none}
.pfn-hs button,.pfn-hs-small{font-size:12px;padding:6px 4px;min-height:30px;border-radius:5px;text-align:center}
.pfn-hs-slot{border-style:dashed;color:var(--muted)}
.pfn-hs-slot.on{border-style:solid;color:var(--text);border-color:var(--accent);background:color-mix(in srgb, var(--accent) 18%, transparent)}
.pfn-hs-hall{min-height:46px}
.pfn-hs-hall.on{border-color:var(--accent);color:var(--text);background:color-mix(in srgb, var(--accent) 28%, transparent)}
.pfn-hs-small{border:1px solid var(--accent);background:color-mix(in srgb, var(--accent) 28%, transparent);color:var(--text);display:flex;align-items:center;justify-content:center}
.pfn-wall{position:absolute;transform:translate(-50%,-50%);border-radius:2px;cursor:pointer;z-index:1;box-sizing:border-box}
.pfn-wall.h{width:20px;height:8px}
.pfn-wall.v{width:8px;height:14px}
.pfn-wall.k-plain{background:var(--muted);opacity:.75}
.pfn-wall.k-window{background:var(--bg);border:2px solid #9fd0ff}
.pfn-wall.k-door{background:var(--gold2, #e2c06b)}
.pfn-wall:hover{outline:2px solid var(--text);outline-offset:1px}
.pfn-grid.no i.wg{background:var(--err, #c55);opacity:.45}
.pfn-door{position:absolute;background:var(--gold2, #e2c06b);border-radius:2px;pointer-events:none;transform:translate(-50%,-50%)}
.pfn-door.h{width:14px;height:4px;margin-top:0}
.pfn-door.v{width:4px;height:14px}
.pfn-size{font-size:12px;color:var(--muted);min-height:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:none}
.pfn-pic{flex:1 1 170px;min-height:60px;max-height:220px;border:1px solid var(--line);border-radius:6px;background:var(--bg);display:flex;align-items:center;justify-content:center;overflow:hidden}
.pfn-pic img{width:100%;height:100%;object-fit:contain;display:block}
.pfn-msg{padding:10px;font-size:12px;color:var(--muted);text-align:center}
.pfn-vars{flex:none;display:grid;grid-template-columns:repeat(4,1fr);gap:4px;min-height:20px}
.pfn-var{aspect-ratio:4/3;border:1px solid var(--line);border-radius:5px;background:var(--bg);cursor:pointer;display:flex;align-items:center;justify-content:center;overflow:hidden;color:var(--muted);font-size:11px}
.pfn-var:hover{border-color:var(--accent)}
.pfn-var img{width:100%;height:100%;object-fit:contain}
.pfb-new{display:flex;flex-direction:column;gap:8px;flex:1 1 auto;min-height:0;overflow-y:auto}`;
  document.head.appendChild(st);
}

// ---------- placing ----------
function pfPlace(p, inside, ground){
  if (!S.openCell){ toast('Open a place first: double-click it in the Cell View'); return; }
  if (!p.items.length){ toast('None of its things are in this load order'); return; }
  startPlacing({prefab: p.name, inside: inside || null, ground: !!ground, items: p.items.map(it => ({base: it.base, p: it.p, s: it.s || 1, model: it.model, type: it.type, actor: it.type === 'NPC_', gz: it.gz}))});
  $('placebar').innerHTML = `${icon('plus')}<span>Placing <b>${esc(p.name)}</b> (${p.items.length}): click where it goes · wheel turns · Esc stops</span>` +
    `<label title="Keep it in hand to place many"><input type="checkbox" id="pb-stamp" ${HP.stamp ? 'checked' : ''}> Stamp</label>`;
  $('placebar').classList.add('on');
  $('pb-stamp').onchange = e => { HP.stamp = e.target.checked; hpSave(); };
}
// each thing where the prefab, put down at p (the turn in p[5]) and size s, puts it: as the game writes a place
function pfWorld(items, p, s){
  const parent = new THREE.Object3D();
  parent.position.set(p[0], p[1], p[2]); parent.rotation.set(0, 0, -p[5]); parent.scale.setScalar(s || 1);
  const kids = items.map(it => {
    const c = new THREE.Object3D();
    c.position.set(it.p[0], it.p[1], it.p[2]); c.rotation.set(-it.p[3], -it.p[4], -it.p[5], 'XYZ');
    parent.add(c); return c;
  });
  parent.updateMatrixWorld(true);
  const pos = new THREE.Vector3(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), e = new THREE.Euler();
  return items.map((it, n) => {
    kids[n].matrixWorld.decompose(pos, q, sc); e.setFromQuaternion(q, 'XYZ');
    const r4 = v => Math.round(v * 10000) / 10000;
    return {base: it.base, p: [Math.round(pos.x * 100) / 100, Math.round(pos.y * 100) / 100, Math.round(pos.z * 100) / 100, r4(-e.x), r4(-e.y), r4(-e.z)],
      s: Math.round((it.s || 1) * (s || 1) * 1000) / 1000};
  });
}
async function pfPut(item, items){
  // (a building from the Buildings tab, outdoors: the ground levelled under it to its foot and trees and rocks inside
  // it taken away, one Undo with it, as the agent tools do; the owner saw a shack floating on a slope, 10 Dec 2026)
  const r = item.ground && OUT.world && item.at
    ? await busy('Levelling the ground and placing ' + item.prefab, () => send('/api/building/put', {label: 'Place ' + item.prefab, cell: S.openCell, items,
        x: item.at[0], y: item.at[1], z: item.at[2], level: true, clear: true}))
    : await send('/api/place', {label: 'Place ' + item.prefab, cell: S.openCell, items});
  if (r && r.notes) for (const n of r.notes) toast(n, 'info', 6000);
  if (item.inside && item.inside.homestead && r.keys){
    // (a homestead with its inside: the interior as the game has it with the same rooms, every outside door linked)
    const doors = {};
    for (const [n, ref] of item.inside.doors) if (r.keys[n]) doors[ref] = r.keys[n];
    const got = await busy('Making its inside', () => send('/api/building/inside', {homestead: item.inside.homestead, doors, name: item.prefab, merge: true}));
    if (got && got.key) toast(`Made its inside (${got.pieces} things${got.cellar ? `, the cellar ${got.cellar_pieces}` : ''}); ${got.linked} of ${got.doors} door${got.doors === 1 ? '' : 's'} lead in`, 'ok');
  } else if (item.inside && r.keys && r.keys[item.inside.door]){
    // (a building with its inside: the interior its door leads to in the game, made new and linked; one Undo with the placing)
    const got = await send('/api/building/inside', {door: r.keys[item.inside.door], building: item.inside.building, merge: true});
    if (got && got.key) toast(got.linked ? `Made its inside, ${got.from}: the door leads in` : `Made its inside, ${got.from}; link the doors by hand`, 'ok');
  }
  await refresh(r.keys);
}
{
  const _onPlace = W.onPlace;
  W.onPlace = (item, p, s) => {
    if (!item || !item.items) return _onPlace(item, p, s);
    const items = pfWorld(item.items, p, s);
    if (item.ground) item.items.forEach((it, n) => { if (it.gz != null) items[n].gz = it.gz * (s || 1); });
    item.at = p;
    // (a homestead's extras: each piece laid as high over the ground where it lands as it stood over its own)
    item.items.forEach((it, n) => {
      if (it.gz == null || typeof groundHeight !== 'function') return;
      const g = groundHeight(items[n].p[0], items[n].p[1]);
      if (g != null) items[n].p[2] = Math.round((g + it.gz * (s || 1)) * 100) / 100;
    });
    if (HP.stamp){ pfPut(item, items).catch(fail); return; }
    $('placebar').classList.remove('on'); stopPlacing(); pfPut(item, items).catch(fail);
  };
}

// ---------- saving ----------
function pfItems(groups){
  const box = new THREE.Box3();
  for (const g of groups) box.expandByObject(g);
  const cx = (box.min.x + box.max.x) / 2, cy = (box.min.y + box.max.y) / 2, z0 = box.min.z;
  return groups.map(g => { const t = g.userData.thing; return {base: t.bkey, p: [t.p[0] - cx, t.p[1] - cy, t.p[2] - z0, t.p[3], t.p[4], t.p[5]], s: t.s || 1}; });
}
// a picture of what's selected, from the Render Window as it looks now (selection and handles left out)
function pfPicture(groups){
  const keys = W.sel.map(g => g.userData.thing.key);
  try {
    select([]);
    const giz = W.gizmo ? W.gizmo.visible : false;
    if (W.gizmo) W.gizmo.visible = false;
    W.ren.render(W.scene, W.cam);
    const cv = W.ren.domElement, box = new THREE.Box3();
    for (const g of groups) box.expandByObject(g);
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]){
      const v = new THREE.Vector3(x, y, z).project(W.cam);
      const sx = (v.x + 1) / 2 * cv.width, sy = (1 - v.y) / 2 * cv.height;
      x0 = Math.min(x0, sx); x1 = Math.max(x1, sx); y0 = Math.min(y0, sy); y1 = Math.max(y1, sy);
    }
    const pad = Math.max(x1 - x0, y1 - y0) * 0.12 + 8;
    x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad); x1 = Math.min(cv.width, x1 + pad); y1 = Math.min(cv.height, y1 + pad);
    if (!(x1 - x0 > 8 && y1 - y0 > 8)){ x0 = 0; y0 = 0; x1 = cv.width; y1 = cv.height; }
    // (cut to 4:3 round the middle of what's selected)
    let w = x1 - x0, h = y1 - y0;
    if (w / h > 4 / 3){ const nh = w * 3 / 4; y0 = Math.max(0, (y0 + y1) / 2 - nh / 2); h = Math.min(nh, cv.height - y0); }
    else { const nw = h * 4 / 3; x0 = Math.max(0, (x0 + x1) / 2 - nw / 2); w = Math.min(nw, cv.width - x0); }
    const out = document.createElement('canvas');
    out.width = 240; out.height = 180;
    out.getContext('2d').drawImage(cv, x0, y0, w, h, 0, 0, 240, 180);
    if (W.gizmo) W.gizmo.visible = giz;
    return out.toDataURL('image/png');
  } catch (e) {
    return '';
  } finally {
    select(keys.filter(k => W.byKey.has(k)));
  }
}
async function pfSend(body){
  let r = await post('/api/prefab/save', body);
  if (r.error === 'exists'){
    if (!await ask('Save as a prefab', `There's a prefab called "${body.name}" already. Put this one in its place?`, 'Replace')) return null;
    r = await post('/api/prefab/save', Object.assign({}, body, {overwrite: true}));
  }
  if (r.error){ fail(r.error); return null; }
  return r;
}
async function pfSaveSel(){
  const groups = W.sel.slice();
  if (!groups.length){ toast('Select some things first (Shift+click adds), then Save as a prefab'); return; }
  if (groups.some(g => (g.userData.thing.bkey || '').startsWith('+R'))){ toast('Something selected is a record made since Save: save the plugin first', 'err'); return; }
  const name = await askText('Save as a prefab', 'Name', '', `${groups.length} thing${groups.length === 1 ? '' : 's'}, kept in Skyforge's own library (not in the plugin).`);
  if (!name) return;
  const r = await pfSend({name, items: pfItems(groups), picture: pfPicture(groups), from: S.openName || ''});
  if (!r) return;
  toast(`Saved the prefab ${r.name} (${r.items})`, 'ok');
  PF.tab = 'mine';
  await pfLoad();
}
async function pfKeepSuggestion(p){
  const name = await askText('Save to my prefabs', 'Name', p.name);
  if (!name) return;
  const r = await pfSend({name, items: p.items.map(i => ({base: i.base, p: i.p, s: i.s})), from: 'suggested: ' + (p.cellname || '')});
  if (r){ toast('Saved the prefab ' + r.name, 'ok'); await pfLoad(); }
}
async function pfRename(p){
  const name = await askText('Rename the prefab', 'Name', p.name);
  if (!name || name === p.name) return;
  const r = await post('/api/prefab/rename', {file: p.file, name});
  if (r.error) return fail(r.error);
  await pfLoad();
}
async function pfFav(p){
  const r = await post('/api/prefab/fav', {file: p.file, on: !p.fav});
  if (r.error) return fail(r.error);
  await pfLoad();
}
async function pfDelete(p){
  if (!await ask('Delete the prefab', `Delete "${p.name}" from your prefabs? Things already placed from it stay.`, 'Delete')) return;
  await post('/api/prefab/delete', {file: p.file});
  await pfLoad();
}

// ---------- Edit a prefab: its own workspace, never saved into the plugin ----------
async function pfEdit(p){
  if (PF.ws){ toast(`"${PF.ws.name}" is open: close it first`); return; }
  const back = S.openCell ? {id: S.openCell, view: {p: W.cam.position.toArray(), yaw: W.yaw, pitch: W.pitch}} : null;
  const r = await send('/api/prefab/workspace/open', {file: p.file});
  PF.ws = {file: r.file, name: r.name, cell: r.cell, back};
  pfWsBar();
  await openCellView(r.cell, {back: false});
  setTimeout(() => { const ks = [...W.byKey.keys()]; if (ks.length){ select(ks); focusSel(); select([]); } }, 400);
  toast('Editing the prefab in a workspace of its own: nothing here goes into the plugin', 'info', 5000);
}
function pfWsBar(){
  const bar = $('pfb-ws');
  if (!PF.ws){ bar.classList.remove('on'); return; }
  bar.innerHTML = `${icon('cube')}<span>Prefab <b>${esc(PF.ws.name)}</b> · not part of the plugin</span>` +
    `<button class="primary" id="pfb-ws-save">Save</button><button id="pfb-ws-as">Save as…</button><button id="pfb-ws-close">Close</button>`;
  bar.classList.add('on');
  $('pfb-ws-save').onclick = () => pfWsSave(false).catch(fail);
  $('pfb-ws-as').onclick = () => pfWsSave(true).catch(fail);
  $('pfb-ws-close').onclick = () => pfWsClose().catch(fail);
}
async function pfWsSave(as){
  if (!PF.ws) return;
  const groups = [...W.byKey.values()].filter(g => g.userData.thing.state !== 'removed');
  if (!groups.length){ toast('The workspace is empty: a prefab needs something in it'); return; }
  let name = PF.ws.name;
  if (as){ name = await askText('Save the prefab as', 'Name', PF.ws.name + ' copy'); if (!name) return; }
  const r = await pfSend({name, items: pfItems(groups), picture: pfPicture(groups), from: 'workspace',
    replace: as ? '' : PF.ws.file, overwrite: !as});
  if (!r) return;
  if (!as) PF.ws.name = r.name, PF.ws.file = r.file;
  PF.ws.saved = S.edits && S.edits.undo;
  $('pfb-ws').querySelector('b').textContent = PF.ws.name;      // (the bar's buttons stay: a click mid-save still lands)
  toast('Saved the prefab ' + r.name, 'ok');
  await pfLoad();
}
async function pfWsClose(){
  if (!PF.ws) return;
  const changed = S.edits && S.edits.undo && S.edits.undo !== PF.ws.saved;
  if (changed && !await ask('Close the prefab', `Close "${PF.ws.name}" without saving what changed?`, 'Close')) return;
  const back = PF.ws.back;
  const r = await post('/api/prefab/workspace/close', {});
  if (r.edits) showEdits(r.edits);
  PF.ws = null;
  pfWsBar();
  if (back) await openCellView(back.id, {back: false, view: back.view});
  else { S.openCell = null; showWelcome(true); }
}

// ---------- one record for many statics ----------
async function pfMake(kind){
  const ts = selThingsNow();
  if (ts.length < 2){ toast('Select two or more statics first'); return; }
  const not = ts.filter(t => t.type !== 'STAT');
  if (not.length){ toast(`${not[0].base || not[0].key} is a ${not[0].type}: only statics (STAT) can go in`, 'err'); return; }
  if (kind === 'scol'){
    const ok = await dialog({title: 'Make a static collection', width: 460,
      body: `<p>The ${ts.length} selected statics become one static collection (SCOL) record and one placed reference where they stand. One Undo.</p>` +
        `<p class="note">${icon('warn')} Untested in game: Skyrim's own files have no static collections and the Creation Kit doesn't make them. ` +
        `Its model is a merged mesh of the same pieces, written beside the plugin at Save. Check it in game before relying on it.</p>`,
      buttons: [['Cancel', false], ['Make it', true, true]]});
    if (!ok) return;
  }
  const r = await busy(kind === 'scol' ? 'Making a static collection' : 'Merging into one mesh',
    () => post(kind === 'scol' ? '/api/scol/make' : '/api/merge/make', {keys: ts.map(t => t.key)}));
  if (r.error) return fail(r.error);
  if (r.edits) showEdits(r.edits);
  await refresh(r.keys);
  toast(`${r.edid}: ${r.pieces} pieces in one (${r.info.shapes} shape${r.info.shapes === 1 ? '' : 's'}, ${r.info.collisions} with collision); the mesh is written at Save`, 'ok', 6000);
  for (const w of (r.info.warnings || []).slice(0, 3)) toast(w, 'info', 7000);
  if (typeof objectsChanged === 'function') objectsChanged();
}

// ---------- three ways in: B / Shift+B, the right-click menu, the World menu ----------
function pfOpen(){ openPanel('prefabs'); pfLoad(); }
function pfnOpen(){ PF.tab = 'bld'; PF.bld.mode = 'new'; localStorage.setItem('skyforge-prefab-bmode', 'new'); openPanel('prefabs'); pfDraw(); }
{
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    const ts = selThingsNow(), statics = ts.length > 1 && ts.every(t => t.type === 'STAT');
    if (ts.length) E.push({label: 'Save as a prefab', icon: 'cube', group: 'Prefab', gicon: 'cube', key: 'Shift+B', run: () => pfSaveSel().catch(fail)});
    E.push({label: 'Prefabs', icon: 'cube', group: 'Prefab', gicon: 'cube', key: 'B', run: pfOpen});
    if (ts.length > 1){
      E.push({label: 'Make a static collection', icon: 'layers', group: 'Prefab', disabled: !statics, run: () => pfMake('scol').catch(fail)});
      E.push({label: 'Merge into one mesh', icon: 'layers', group: 'Prefab', disabled: !statics, run: () => pfMake('stat').catch(fail)});
    }
    if (PF.ws) E.push({label: 'Save the prefab', icon: 'save', group: 'Prefab', run: () => pfWsSave(false).catch(fail)});
    return E;
  };
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Prefabs', key: 'B', run: pfOpen},
    {label: 'Save as a prefab…', key: 'Shift+B', run: () => pfSaveSel().catch(fail), off: () => !W.sel.length},
    {label: 'Make a static collection', run: () => pfMake('scol').catch(fail), off: () => W.sel.length < 2},
    {label: 'Merge into one mesh', run: () => pfMake('stat').catch(fail), off: () => W.sel.length < 2},
    {label: 'New building…', run: pfnOpen});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key.toLowerCase() !== 'b' || e.repeat) return;
    e.preventDefault();
    if (e.shiftKey) pfSaveSel().catch(fail); else pfOpen();
  });
  const keys = KEY_SHEET.find(g => g[0] === 'Everything else');
  if (keys) keys[1].splice(keys[1].length - 1, 0, ['B / Shift+B', 'Prefabs / save the selection as a prefab']);
  dockPlace();
  setTimeout(pfLoad, 1200);
}
