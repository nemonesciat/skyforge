// ---------- Prefabs (after Morrowind Workshop's prefab tiles): a few things saved as one piece to place again ----------
// The Prefabs panel: your prefabs (pictures taken from the view, ★ favourites first) and Suggested (furniture groups the
// game's own cells keep putting together), search, right-click for Place / Edit / Rename / Favourite / Delete.
// B opens it, Shift+B saves the selection as a prefab; the right-click menu and World menu have both. Placing uses the
// usual placing controls (wheel turns, Ctrl+wheel size, Stamp) and is one Undo. Edit opens the prefab in a workspace
// of its own (an empty interior that is never saved into the plugin), with Save / Save as / Close on a bar.
// Also here: Make a static collection (SCOL, untested in game) and Merge into one mesh, each one Undo.
const PF = {list: [], sugg: null, tab: 'mine', q: '', fav: false, ws: null,
  bld: {list: null, styles: [], style: localStorage.getItem('skyforge-prefab-style') || 'whiterun', door: true, size: '', sel: null},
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
    if (PF.tab === 'bld' && !PF.bld.list) pfBldLoad();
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
  const B = PF.bld, shown = pfBldShown();
  const n = s => B.door ? s.doors : s.n;
  const vis = B.styles.filter(s => n(s) > 0 || s.id === B.style);       // (styles with no door left out while With a door)
  const chips = vis.slice(0, PF_STYLE_CHIPS), more = vis.slice(PF_STYLE_CHIPS);
  pfBox.innerHTML = pfTop() +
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
  pfTopWire();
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
  pfPlace({name: b.edid, items: r.items}, o.inside && r.door != null ? {door: r.door, building: b.key} : null);
  pfBldDraw();
}
async function pfBldKeep(b){
  const r = await pfBldItems(b);
  const name = await askText('Save to my prefabs', 'Name', b.edid);
  if (!name) return;
  const got = await pfSend({name, items: r.items.map(i => ({base: i.base, p: i.p, s: i.s})), from: 'building: ' + b.edid});
  if (got){ toast('Saved the prefab ' + got.name, 'ok'); await pfLoad(); }
}

// ---------- placing ----------
function pfPlace(p, inside){
  if (!S.openCell){ toast('Open a place first: double-click it in the Cell View'); return; }
  if (!p.items.length){ toast('None of its things are in this load order'); return; }
  startPlacing({prefab: p.name, inside: inside || null, items: p.items.map(it => ({base: it.base, p: it.p, s: it.s || 1, model: it.model, type: it.type, actor: it.type === 'NPC_'}))});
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
  const r = await send('/api/place', {label: 'Place ' + item.prefab, cell: S.openCell, items});
  if (item.inside && r.keys && r.keys[item.inside.door]){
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
    {label: 'Merge into one mesh', run: () => pfMake('stat').catch(fail), off: () => W.sel.length < 2});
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
