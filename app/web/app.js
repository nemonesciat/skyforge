// ---------- Skyforge's page ----------
// The Creation Kit's layout: File > Data, the Object Window (records by kind), the Cell View (places), the
// Render Window (world.js, from FOLab), and a record panel. This first draft reads and shows; Save comes next.
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const get = path => fetch(path).then(async r => { const d = await r.json(); if (!r.ok) throw new Error(d.error || r.status); return d; });
const post = (path, body) => fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).then(r => r.json());

const S = {state: null, kind: null, cells: [], worldKey: '', openCell: null, loadedAt: 0, data: null, dataSel: null};

// ---------- menus ----------
for (const m of document.querySelectorAll('.menu')){
  m.querySelector(':scope > button').addEventListener('click', e => {
    const was = m.classList.contains('open');
    document.querySelectorAll('.menu.open').forEach(x => x.classList.remove('open'));
    if (!was) m.classList.add('open');
    e.stopPropagation();
  });
}
addEventListener('click', () => document.querySelectorAll('.menu.open').forEach(x => x.classList.remove('open')));
$('m-data').onclick = openData;
$('m-markers').onclick = () => setShow('markers', !W.show.markers);
$('m-light').onclick = () => setGameLight(!W.gameLight);
$('m-about').onclick = () => alert('Skyforge ' + (S.state ? S.state.version : '') + '\nA Skyrim Special Edition editor in the spirit of Morrowind Workshop and FOLab.\nhttps://github.com/nemonesciat/skyforge');

// ---------- state and loading ----------
async function poll(){
  try {
    const s = await get('/api/state');
    S.state = s;
    $('active').innerHTML = 'Active file: <b>' + esc(s.active || 'none') + '</b>';
    $('st-load').className = s.error ? 'err' : s.loading ? 'busy' : '';
    $('st-load').textContent = s.error ? 'Error: ' + s.error : s.progress;
    $('st-forms').textContent = s.forms ? s.loaded.length + ' files loaded · ' + s.forms.toLocaleString() + ' forms' : '';
    if (s.edits) showEdits(s.edits);
    const stamp = s.loaded.join('|') + '#' + s.active;
    if (!s.loading && s.forms && stamp !== S.loadedAt){ S.loadedAt = stamp; afterLoad(); }
  } catch (e) { $('st-load').textContent = 'Skyforge isn\'t answering: is its window still open?'; $('st-load').className = 'err'; }
  setTimeout(poll, S.state && S.state.loading ? 600 : 3000);
}

async function afterLoad(){
  const [tree, worlds] = await Promise.all([get('/api/objects'), get('/api/worlds')]);
  drawTree(tree);
  const sel = $('cell-world');
  sel.innerHTML = '<option value="">Interiors</option>' + worlds.map(w => `<option value="${esc(w.id)}">${esc(w.edid)}${w.name ? ' — ' + esc(w.name) : ''} (${w.cells})</option>`).join('');
  sel.value = worlds.some(w => w.id === S.worldKey) ? S.worldKey : '';
  loadCells();
  if (S.kind) showKind(S.kind);
  if (S.reopenAfterLoad){ const id = S.reopenAfterLoad; S.reopenAfterLoad = null; openCellView(id); }
}

// ---------- Object Window ----------
function drawTree(tree){
  $('obj-tree').innerHTML = tree.map(g => `<div class="grp">${esc(g.group)}</div>` + g.kinds.filter(k => k.count).map(k =>
    `<div class="kind${S.kind === k.type ? ' on' : ''}" data-type="${k.type}" title="${esc(k.label)} (${k.type})">${esc(k.label)} <span class="n">${k.count}</span></div>`).join('')).join('');
  for (const el of $('obj-tree').querySelectorAll('.kind')) el.onclick = () => showKind(el.dataset.type);
}
let objTimer;
$('obj-filter').oninput = () => { clearTimeout(objTimer); objTimer = setTimeout(() => S.kind && showKind(S.kind), 250); };
async function showKind(type){
  S.kind = type;
  for (const el of $('obj-tree').querySelectorAll('.kind')) el.classList.toggle('on', el.dataset.type === type);
  const d = await get('/api/records?type=' + type + '&q=' + encodeURIComponent($('obj-filter').value));
  $('obj-count').textContent = d.total.toLocaleString() + (d.total > d.records.length ? ' (first ' + d.records.length + ')' : '');
  $('obj-list').innerHTML = '<table><tr><th>Editor ID</th><th>Name</th><th>Form ID</th></tr>' + d.records.map(r =>
    `<tr class="row" draggable="true" data-key="${esc(r.key)}"><td>${esc(r.edid)}</td><td>${esc(r.name)}</td><td class="mono" title="${esc(r.plugin)}">${esc(r.key.split(':')[1])}</td></tr>`).join('') + '</table>';
  for (const tr of $('obj-list').querySelectorAll('tr.row')){
    tr.onclick = () => { mark($('obj-list'), tr); showRecord(tr.dataset.key); };
    tr.ondragstart = e => { e.dataTransfer.setData('text/x-folab', tr.dataset.key); e.dataTransfer.effectAllowed = 'copy'; };
  }
}
function mark(list, tr){ for (const x of list.querySelectorAll('tr.on')) x.classList.remove('on'); tr.classList.add('on'); }

// ---------- Cell View ----------
$('cell-world').onchange = () => { S.worldKey = $('cell-world').value; loadCells(); };
$('cell-filter').oninput = drawCells;
async function loadCells(){
  $('cell-list').innerHTML = '<div class="note">Loading…</div>';
  S.cells = await get('/api/cells' + (S.worldKey ? '?world=' + encodeURIComponent(S.worldKey) : ''));
  drawCells();
}
function drawCells(){
  const q = $('cell-filter').value.toLowerCase();
  const rows = S.cells.filter(c => !q || (c.edid + ' ' + c.name).toLowerCase().includes(q)).slice(0, 4000);
  const ext = !!S.worldKey;
  $('cell-count').textContent = S.cells.length.toLocaleString();
  $('cell-list').innerHTML = '<table><tr><th>Editor ID</th><th>Name</th>' + (ext ? '<th>X</th><th>Y</th>' : '<th>File</th>') + '</tr>' + rows.map(c =>
    `<tr class="row${S.openCell === c.id ? ' on' : ''}" data-id="${esc(c.id)}"><td>${esc(c.edid || '(wilderness)')}</td><td>${esc(c.name)}</td>` +
    (ext ? `<td class="mono">${c.x}</td><td class="mono">${c.y}</td>` : `<td class="mono">${esc(c.plugin)}</td>`) + '</tr>').join('') + '</table>';
  for (const tr of $('cell-list').querySelectorAll('tr.row')){
    tr.onclick = () => { mark($('cell-list'), tr); showRecord(tr.dataset.id); };
    tr.ondblclick = () => openCellView(tr.dataset.id);
  }
}

// ---------- Render Window ----------
worldInit($('view'));
W.onSelect = things => {
  $('st-sel').textContent = things.length ? things.length + ' selected' + (things.length === 1 ? ': ' + (things[0].base || things[0].type) : '') : '';
  if (things.length === 1) showRecord(things[0].key, things[0]);
};
W.onOpen = key => { const g = W.byKey.get(key); if (g) showRecord(g.userData.thing.bkey); };
W.onContext = () => {};

// ---------- editing: every change goes to the server (one undo step each), then the cell is drawn as it now is ----------
async function send(path, body){
  const r = await post(path, body);
  if (r.error){ alert(r.error); throw new Error(r.error); }
  if (r.edits) showEdits(r.edits);
  return r;
}
async function refresh(selectKeys){
  if (!S.openCell) return;
  const c = await get('/api/cell?id=' + encodeURIComponent(S.openCell));
  syncCell(c.things);
  if (selectKeys) select(selectKeys.filter(k => W.byKey.has(k)));
}
W.onMove = async (moves, label) => {
  const changes = moves.map(([t, p, s]) => s === undefined ? {key: t.key, p} : {key: t.key, p, s});
  try { await send('/api/edit', {label, changes}); } finally { await refresh(moves.map(m => m[0].key)); }
};
async function removeSelected(){
  const keys = W.sel.map(g => g.userData.thing.key);
  if (!keys.length) return;
  await send('/api/edit', {label: 'Delete', changes: keys.map(key => ({key, removed: true}))});
  select([]); await refresh();
}
async function duplicateSelected(){
  const things = W.sel.map(g => g.userData.thing);
  if (!things.length || !S.openCell) return;
  const r = await send('/api/place', {label: 'Duplicate', cell: S.openCell, items: things.map(t => ({base: t.bkey, p: t.p, s: t.s}))});
  await refresh(r.keys);
}
async function placeBase(base, p, s){
  if (!S.openCell){ alert('Open a cell first (double-click it in the Cell View).'); return; }
  const r = await send('/api/place', {label: 'Place', cell: S.openCell, items: [{base, p, s: s || 1}]});
  await refresh(r.keys);
}
W.onPlace = (item, p, s) => { if (!item) return; stopPlacing(); placeBase(item.bkey, p, s); };
W.onDropItem = (key, e) => {
  const h = hitThing(e);
  if (!h){ alert('Drop it onto something in the Render Window: it lands where it touches.'); return; }
  placeBase(key, [h.point.x, h.point.y, h.point.z, 0, 0, 0].map(v => Math.round(v * 100) / 100));
};
async function undoRedo(which){
  const r = await send('/api/' + which, {});
  $('st-sel').textContent = r.did ? (which === 'undo' ? 'Undid: ' : 'Redid: ') + r.did : 'Nothing to ' + which;
  await refresh();
}
function showEdits(e){
  S.edits = e;
  $('m-save').disabled = !e.dirty;
  $('m-undo').disabled = !e.undo; $('m-undo').firstChild.textContent = e.undo ? 'Undo ' + e.undo + ' ' : 'Undo ';
  $('m-redo').disabled = !e.redo; $('m-redo').firstChild.textContent = e.redo ? 'Redo ' + e.redo + ' ' : 'Redo ';
  document.title = (e.dirty ? '* ' : '') + 'Skyforge';
  $('st-forms').textContent = (S.state && S.state.forms ? S.state.loaded.length + ' files loaded · ' + S.state.forms.toLocaleString() + ' forms' : '') +
    (e.dirty ? ' · unsaved: ' + e.changed + ' changed, ' + e.new + ' new' : '');
}
async function save(){
  if (!S.edits || !S.edits.dirty) return;
  let body = {};
  if (!S.state.active){
    const name = prompt('There\'s no active file: name a new plugin to save into (in Data).\nEnd it in .esl for a light plugin.', 'MyMod.esp');
    if (!name) return;
    body = {name};
  }
  $('st-load').textContent = 'Saving…';
  const r = await post('/api/save', body);
  if (r.error){ alert('Not saved: ' + r.error); $('st-load').textContent = 'Not saved'; return; }
  $('st-sel').textContent = 'Saved ' + r.active + ': ' + r.changed + ' changed, ' + r.new + ' new' + (r.backup ? ' (the previous copy is in backups)' : '') + '. Loading it…';
  S.reopenAfterLoad = S.openCell;
}
$('m-save').onclick = save;
$('m-undo').onclick = () => undoRedo('undo');
$('m-redo').onclick = () => undoRedo('redo');
$('m-dup').onclick = duplicateSelected;
$('m-del').onclick = removeSelected;
$('m-removed').onclick = () => setShow('removed', !W.show.removed);
for (const b of document.querySelectorAll('#tools button')) b.onclick = () => tool(b.dataset.mode);
function tool(m){ setMode(m); for (const b of document.querySelectorAll('#tools button')) b.classList.toggle('on', b.dataset.mode === m); }
addEventListener('keydown', e => {
  if (typing(e) || $('data-modal').classList.contains('open')) return;
  const k = e.key.toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
  if (ctrl && k === 's'){ e.preventDefault(); save(); }
  else if (ctrl && k === 'z' && !e.shiftKey){ e.preventDefault(); undoRedo('undo'); }
  else if (ctrl && (k === 'y' || (k === 'z' && e.shiftKey))){ e.preventDefault(); undoRedo('redo'); }
  else if (ctrl && k === 'd'){ e.preventDefault(); duplicateSelected(); }
  else if (e.key === 'Delete'){ e.preventDefault(); removeSelected(); }
  else if (!ctrl && k === 'f'){ focusSel(); }
  else if (!ctrl && ['1', '2', '3'].includes(k)){ tool(['translate', 'rotate', 'scale'][+k - 1]); }
  else if (e.key === 'Escape' && W.placing) stopPlacing();
});
addEventListener('beforeunload', e => { if (S.edits && S.edits.dirty){ e.preventDefault(); e.returnValue = ''; } });

async function openCellView(id){
  S.openCell = id;
  $('empty').style.display = 'none';
  $('ov-t').textContent = 'Opening…'; $('ov-s').textContent = '';
  const c = await get('/api/cell?id=' + encodeURIComponent(id));
  $('ov-t').textContent = (c.name || c.edid || '(wilderness)');
  $('ov-s').textContent = (c.name ? c.edid + ' · ' : '') + id + (c.interior ? '' : ' · with the cells round it');
  await openCell(c, (n, of) => { $('st-load').textContent = n < of ? 'Drawing ' + n + ' of ' + of : c.things.length + ' things drawn'; });
}

// ---------- the record panel ----------
async function showRecord(key, thing){
  const body = $('rec-body');
  try {
    const r = await get('/api/record?key=' + encodeURIComponent(key));
    let html = `<div class="head"><div class="t">${esc(r.edid || r.key)}</div><div class="s">${esc(r.type)} · ${esc(r.key)}${r.name ? ' · ' + esc(r.name) : ''}<br>from ${esc(r.plugin)}</div></div>`;
    if (thing && thing.bkey) html += `<p class="s"><button id="rec-base">Open its base: ${esc(thing.base || thing.bkey)}</button></p>`;
    if (r.placeable) html += `<p class="s"><button id="rec-place">Place in the Render Window</button> <span class="s">or drag it from the Object Window</span></p>`;
    html += '<dl>' + r.fields.map(f => `<dt>${esc(f.tag)}</dt><dd>${esc(f.value)}</dd>`).join('') + '</dl>';
    body.innerHTML = html;
    if (thing && $('rec-base')) $('rec-base').onclick = () => showRecord(thing.bkey);
    if ($('rec-place')) $('rec-place').onclick = () => {
      if (!S.openCell){ alert('Open a cell first (double-click it in the Cell View).'); return; }
      startPlacing({key: r.key, bkey: r.key, model: r.model, type: r.type, actor: r.type === 'NPC_'});
      $('st-sel').textContent = 'Placing ' + (r.edid || r.key) + ': click where it goes (wheel turns it, Esc stops)';
    };
  } catch (e) { body.innerHTML = '<div class="note">' + esc(e.message) + '</div>'; }
}

// ---------- File > Data ----------
async function openData(){
  $('data-modal').classList.add('open');
  $('data-list').innerHTML = '<div class="note">Reading Data…</div>';
  const d = await get('/api/data');
  S.data = d.files;
  S.dataActive = (S.state && S.state.active) || null;
  for (const f of S.data) f.tick = f.official || f.loaded || f.active;
  drawData();
}
function drawData(){
  $('data-list').innerHTML = '<table><tr><th></th><th>Filename</th><th>Status</th></tr>' + S.data.map((f, i) =>
    `<tr class="row${S.dataSel === i ? ' on' : ''}" data-i="${i}"><td><input type="checkbox" ${f.tick ? 'checked' : ''} ${f.official ? 'disabled' : ''}></td>` +
    `<td>${esc(f.name)}${f.master ? '<span class="tag">master</span>' : ''}${f.light ? '<span class="tag">light</span>' : ''}${S.dataActive === f.name ? '<span class="tag act">active</span>' : ''}</td>` +
    `<td class="mono">${f.error ? 'unreadable' : f.official ? 'game' : f.on ? 'on in game' : ''}</td></tr>`).join('') + '</table>';
  for (const tr of $('data-list').querySelectorAll('tr.row')){
    const i = +tr.dataset.i, f = S.data[i];
    tr.onclick = e => { S.dataSel = i; if (e.target.type === 'checkbox'){ f.tick = e.target.checked; } mark($('data-list'), tr); dataSide(f); };
    tr.ondblclick = () => { if (!f.official){ f.tick = !f.tick; drawData(); } };
  }
}
function dataSide(f){
  $('data-side').innerHTML = `<div style="font-size:14px;color:var(--accent2)">${esc(f.name)}</div>` +
    (f.error ? `<p class="err">${esc(f.error)}</p>` :
    `<div class="k">Author</div>${esc(f.author || '—')}<div class="k">Description</div>${esc(f.description || '—')}` +
    `<div class="k">Masters</div>${f.masters.length ? f.masters.map(esc).join('<br>') : '—'}` +
    `<div class="k">Kind</div>${f.master ? 'Master' : 'Plugin'}${f.light ? ', light (ESL)' : ''}${f.localized ? ', localized' : ''}` +
    `<div class="k">Size</div>${(f.size / 1048576).toFixed(1)} MB`);
}
$('data-activate').onclick = () => {
  const f = S.data[S.dataSel];
  if (!f) return;
  if (f.official){ alert(f.name + ' is one of the game\'s own files: it can\'t be the active file.'); return; }
  S.dataActive = f.name; f.tick = true; drawData();
};
$('data-noactive').onclick = () => { S.dataActive = null; drawData(); };
$('data-cancel').onclick = () => $('data-modal').classList.remove('open');
$('data-ok').onclick = async () => {
  const names = S.data.filter(f => f.tick && !f.official).map(f => f.name);
  $('data-modal').classList.remove('open');
  let r = await post('/api/load', {plugins: names, active: S.dataActive});
  if (r.error === 'unsaved'){
    if (!confirm('You have unsaved edits (' + r.edits.changed + ' changed, ' + r.edits.new + ' new). Loading other files throws them away. Go on?')) return;
    r = await post('/api/load', {plugins: names, active: S.dataActive, discard: true});
  }
  if (r.error) alert(r.error);
};

poll();
