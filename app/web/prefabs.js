// ---------- Prefabs (after Morrowind Workshop's prefab tiles): a few things saved as one piece to place again ----------
// The Prefabs panel: your prefabs (pictures taken from the view, ★ favourites first) and Suggested (furniture groups the
// game's own cells keep putting together), search, right-click for Place / Edit / Rename / Favourite / Delete.
// B opens it, Shift+B saves the selection as a prefab; the right-click menu and World menu have both. Placing uses the
// usual placing controls (wheel turns, Ctrl+wheel size, Stamp) and is one Undo. Edit opens the prefab in a workspace
// of its own (an empty interior that is never saved into the plugin), with Save / Save as / Close on a bar.
// Also here: Make a static collection (SCOL, untested in game) and Merge into one mesh, each one Undo.
const PF = {list: [], sugg: null, tab: 'mine', q: '', fav: false, ws: null,
  view: localStorage.getItem('skyforge-prefab-view') === 'list' ? 'list' : 'grid'};   // (Pictures or List, the owner, 2 Dec 2026)
const pfBox = document.createElement('div');
pfBox.className = 'pfb';
panel('prefabs', 'Prefabs', 'cube', pfBox, [['plus', 'Save the selection as a prefab (Shift+B)', () => pfSaveSel().catch(fail)]]);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('prefabs')) && !DOCK.layout.float.prefabs &&
    !DOCK.layout.closed.includes('prefabs')) DOCK.layout.right.panels.push('prefabs');
{
  const st = document.createElement('style');
  st.textContent = `
.pfb{display:flex;flex-direction:column;gap:8px;padding:8px;min-height:0}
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
function pfDraw(){
  const mine = PF.tab === 'mine';
  const shown = pfShown();
  pfBox.innerHTML = `<div class="pfb-top"><input id="pfb-q" placeholder="Search prefabs" value="${esc(PF.q)}">` +
    `<button class="ib${PF.fav ? ' on' : ''}" id="pfb-fav" title="Favourites only">${icon('star')}</button></div>` +
    `<div class="pfb-tabs"><button data-tab="mine" class="${mine ? 'on' : ''}">Mine</button><button data-tab="sugg" class="${mine ? '' : 'on'}" title="Furniture groups the game's own cells keep putting together">Suggested</button>` +
    `<span class="sp"></span><button class="ib${PF.view === 'grid' ? ' on' : ''}" data-view="grid" title="Pictures">${icon('grid')}</button><button class="ib${PF.view === 'list' ? ' on' : ''}" data-view="list" title="List: a small picture, the name and how many things, one a row">${icon('list')}</button></div>` +
    (shown.length ? `<div class="${PF.view === 'list' ? 'pfb-list' : 'pfb-grid'}">${shown.map((p, n) => `<div class="pfb-t" data-n="${n}" title="${esc(p.name)}: ${p.items.length} thing${p.items.length === 1 ? '' : 's'}${p.missing ? ', ' + p.missing + ' not in this load order' : ''}${p.cellname ? ' (as in ' + esc(p.cellname) + ')' : ''}">` +
      (p.picture ? `<img src="/api/prefab/picture?file=${encodeURIComponent(p.file)}&v=${encodeURIComponent(p.saved || '')}" alt="">` : pfPlan(p.items)) +
      (mine ? `<button class="ib pfb-star${p.fav ? ' on' : ''}" data-fav="${n}" title="Favourite">${icon('star')}</button>` : '') +
      (n < 9 ? `<b class="pfb-n" title="Alt+${n + 1} places it">${n + 1}</b>` : '<b class="pfb-n pfb-n0"></b>') +
      `<span>${esc(p.name)}</span><em>${p.items.length} thing${p.items.length === 1 ? '' : 's'}${p.seen ? ' · seen ' + p.seen + '×' : ''}</em></div>`).join('')}</div>`
      : `<div class="empty-note">${mine ? (PF.list.length ? 'Nothing matches.' : 'No prefabs yet: select a few things and press Shift+B (or right-click › Save as a prefab).') : PF.sugg ? 'Nothing matches.' : 'Looking through the game\'s cells…'}</div>`) +
    `<div class="pfb-acts"><button id="pfb-save" title="Shift+B">Save selection</button><button id="pfb-scol" title="One SCOL record for the selected statics (untested in game)">Static collection</button>` +
    `<button id="pfb-merge" title="The selected statics baked into one mesh">Merge into one mesh</button></div>`;
  const q = $('pfb-q');
  q.oninput = () => { PF.q = q.value; const at = q.selectionStart; pfDraw(); const nq = $('pfb-q'); nq.focus(); nq.setSelectionRange(at, at); };
  $('pfb-fav').onclick = () => { PF.fav = !PF.fav; pfDraw(); };
  for (const b of pfBox.querySelectorAll('[data-tab]')) b.onclick = () => { PF.tab = b.dataset.tab; pfDraw(); if (PF.tab === 'sugg' && !PF.sugg) pfSuggest(); };
  for (const b of pfBox.querySelectorAll('[data-view]')) b.onclick = () => { PF.view = b.dataset.view; localStorage.setItem('skyforge-prefab-view', PF.view); pfDraw(); };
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

// ---------- placing ----------
function pfPlace(p){
  if (!S.openCell){ toast('Open a place first: double-click it in the Cell View'); return; }
  if (!p.items.length){ toast('None of its things are in this load order'); return; }
  startPlacing({prefab: p.name, items: p.items.map(it => ({base: it.base, p: it.p, s: it.s || 1, model: it.model, type: it.type, actor: it.type === 'NPC_'}))});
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
