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
    `<tr class="row" data-key="${esc(r.key)}"><td>${esc(r.edid)}</td><td>${esc(r.name)}</td><td class="mono" title="${esc(r.plugin)}">${esc(r.key.split(':')[1])}</td></tr>`).join('') + '</table>';
  for (const tr of $('obj-list').querySelectorAll('tr.row')) tr.onclick = () => { mark($('obj-list'), tr); showRecord(tr.dataset.key); };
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
W.onMove = () => { $('st-sel').textContent = 'Moved in the view only: saving changes comes in the next step.'; };
W.onContext = () => {};
W.onPlace = () => {};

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
    html += '<dl>' + r.fields.map(f => `<dt>${esc(f.tag)}</dt><dd>${esc(f.value)}</dd>`).join('') + '</dl>';
    body.innerHTML = html;
    if (thing && $('rec-base')) $('rec-base').onclick = () => showRecord(thing.bkey);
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
  const r = await post('/api/load', {plugins: names, active: S.dataActive});
  if (r.error) alert(r.error);
};

poll();
