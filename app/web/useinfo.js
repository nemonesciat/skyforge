// ---------- Use info and Search and replace (server useinfo.py over usage.py's index) ----------
// Use info: a card in the Record panel listing everything that points at the record (or the placed reference), in the
// whole load order with the unsaved edits laid over; each row opens the record, or the place with the thing selected.
// Right-click › Use info in the Object Window and the Render Window. The index is gathered once after a load, in the
// background: the status bar says so while it is.
// Search and replace (Edit menu, Ctrl+H; right-click › Replace…): one record for another (placed copies: their base;
// lists, containers, recipes and other records: their fields), or text in names and descriptions. A preview first,
// then one Undo.
ICONS.swap = 'M4 8h13l-3-3 M20 16H7l3 3';
const UI = {open: localStorage.getItem('skyforge-useinfo-open') !== '0', limit: 300, busy: false};

// ---- the index's busy line ----
// (the server starts it after a load's other work; followed from then until it's ready, and again after the next load)
UI.watch = 'wait';
async function useIndexWatch(){
  const st0 = S.state;
  if (!st0 || st0.loading || !st0.forms){ if (st0 && st0.loading) UI.watch = 'wait'; return; }
  if (UI.watch === 'ready') return;
  let st;
  try { st = (await get('/api/usage')).status; } catch (e) { return; }
  if (st.state === 'building'){
    if (!UI.busy){ UI.busy = true; busyStart('Gathering who uses what'); }
    const el = $('busy');
    if (el) el.querySelector('span').textContent = 'Gathering who uses what (Use info) ' +
      Math.min(99, Math.round(100 * st.read / Math.max(1, st.total))) + '%';
  } else if (st.state === 'ready' || st.state === 'error'){
    UI.watch = 'ready';
    if (UI.busy){
      UI.busy = false; busyEnd();
      for (const c of document.querySelectorAll('.uinf-card[open]')) useInfoFill(c);
    }
  }
}
setInterval(useIndexWatch, 1000);

// ---- the Record panel's card ----
async function useInfoFill(card){
  const key = card.dataset.key, box = card.querySelector('.cb');
  let d;
  try { d = await get('/api/usage?key=' + encodeURIComponent(key)); } catch (e) { box.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return; }
  if (!card.isConnected || card.dataset.key !== key) return;
  const head = card.querySelector('h5 em');
  if (d.status.state !== 'ready'){
    head.textContent = '';
    box.innerHTML = d.status.state === 'building'
      ? `<div class="uinf-wait"><i class="spin"></i>Gathering who uses what… ${Math.round(100 * d.status.read / Math.max(1, d.status.total))}%</div>`
      : `<div class="empty-note">${esc(d.status.error || 'Not gathered yet')}</div>`;
    if (d.status.state === 'building') setTimeout(() => card.isConnected && card.open && useInfoFill(card), 1500);
    return;
  }
  head.textContent = d.count ? d.count.toLocaleString() : '';
  if (!d.users.length){ box.innerHTML = '<div class="empty-note">Nothing in the load order or your changes points at it.</div>'; return; }
  const groups = new Map();
  for (const u of d.users){
    const g = u.placed ? 'Placed' : (typeof otLabel === 'function' ? otLabel(u.type).name : u.type) || u.type;
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push(u);
  }
  const shown = UI.limit;
  let n = 0, html = '';
  for (const [g, rows] of groups){
    html += `<div class="uinf-g"><b>${esc(g)}</b><em>${rows.length}</em></div>`;
    for (const u of rows){
      if (n++ >= shown) break;
      const what = u.placed ? (u.name || u.edid || u.key) : (u.edid || u.name || u.key);
      const sub = u.placed ? (u.where || u.cell || '') + (u.how && u.how !== 'placed' ? ' · ' + u.how : '') : (u.edid && u.name ? u.name + ' · ' : '') + u.how;
      html += `<div class="uinf-r" data-key="${esc(u.key)}" title="${esc(u.key)}${u.edit ? ' · ' + esc(u.edit) : ''}">` +
        `<span class="uinf-l">${esc(what)}</span><span class="uinf-s">${esc(sub)}</span>${u.edit ? `<i class="uinf-e">${esc(u.edit)}</i>` : ''}</div>`;
    }
  }
  if (d.count > shown) html += `<div class="empty-note">${shown} of ${d.count.toLocaleString()} shown <button class="sr-lnk uinf-more">Show all</button></div>`;
  box.innerHTML = html;
  const byKey = new Map(d.users.map(u => [u.key, u]));
  for (const r of box.querySelectorAll('.uinf-r')) r.onclick = () => useInfoGo(byKey.get(r.dataset.key));
  const more = box.querySelector('.uinf-more');
  if (more) more.onclick = () => { UI.limit = 100000; useInfoFill(card); };
}
async function useInfoGo(u){
  if (!u) return;
  if (!u.placed){ openPanel('record'); showRecord(u.key); return; }
  if (!u.cell){ toast('It isn\'t in a place Skyforge can open'); return; }
  if (S.openCell === u.cell || W.byKey.has(u.key)){
    if (W.byKey.has(u.key)){ select([u.key]); focusSel(); }
    else toast(u.edit === 'removed' ? 'It\'s removed: View › Deleted references shows it' : 'It isn\'t drawn (a marker, or hidden)');
    return;
  }
  await openCellView(u.cell, {select: u.key});
  setTimeout(() => { if (W.byKey.has(u.key)) focusSel(); }, 600);
}
function useInfoCard(key){
  const body = $('rec-body');
  if (!body || !key || key.startsWith('+C') || body.querySelector('.uinf-card')) return;
  // (a thing placed since Save has no users yet but what the edits give it: shown the same way)
  const card = document.createElement('details');
  card.className = 'card uinf-card';
  card.dataset.key = key;
  card.open = UI.open;
  card.innerHTML = `<summary><h5>${icon('search')}Use info <em></em></h5></summary><div class="cb"></div>`;
  const raw = [...body.querySelectorAll('details.card')].find(x => !x.classList.contains('uinf-card') && /Raw fields|Fields/.test(x.textContent.slice(0, 40)));
  raw ? body.insertBefore(card, raw) : body.appendChild(card);
  card.ontoggle = () => {
    UI.open = card.open; localStorage.setItem('skyforge-useinfo-open', card.open ? '1' : '0');
    if (card.open && !card.dataset.filled){ card.dataset.filled = '1'; useInfoFill(card); }
  };
  if (card.open){ card.dataset.filled = '1'; useInfoFill(card); }
  return card;
}
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    UI.limit = 300;
    if (key) useInfoCard(key);
  };
}
// Use info from a menu: the Record panel with the card open and in view
async function useInfo(key, thing){
  openPanel('record');
  await showRecord(key, thing);
  const card = $('rec-body').querySelector('.uinf-card');
  if (!card) return;
  if (!card.open) card.open = true;
  card.scrollIntoView({block: 'start'});
}

// ---- right-click: the Object Window and the Render Window ----
{
  const before = recordEntries;
  recordEntries = function(key, edid){
    const out = before(key, edid);
    out.push({label: 'Use info', icon: 'search', group: 'Record', gicon: 'record', run: () => useInfo(key)});
    out.push({label: 'Replace…', icon: 'swap', group: 'Record', run: () => searchReplace({old: key})});
    return out;
  };
}
{
  const before = viewEntries;
  viewEntries = function(key, point){
    const E = before(key, point);
    const ts = selThingsNow(), one = ts.length === 1 ? ts[0] : null;
    if (one){
      E.push({label: 'Use info', icon: 'search', group: 'Record', gicon: 'record', run: () => useInfo(one.bkey)});
      if (!one.key.startsWith('+')) E.push({label: 'Use info: this reference', icon: 'search', group: 'Record', run: () => useInfo(one.key, one)});
      E.push({label: 'Replace…', icon: 'swap', group: 'Record', run: () => searchReplace({old: one.bkey, refs: 'cell'})});
    }
    return E;
  };
}

// ---- Search and replace ----
async function srName(key){
  if (!key) return '';
  try { const r = await get('/api/record?key=' + encodeURIComponent(key)); return (r.edid || r.name || key) + (r.edid && r.name ? ' · ' + r.name : '') + ' (' + r.type + ')'; }
  catch (e) { return key; }
}
async function searchReplace(opts){
  opts = opts || {};
  const st = {tab: opts.text ? 'text' : 'rec', old: opts.old || '', new: '', rows: null, kind: null};
  const el = document.createElement('div');
  el.className = 'sr';
  el.innerHTML =
    `<div class="sr-tabs"><button data-tab="rec">${icon('cube')}Records</button><button data-tab="text">${icon('record')}Text</button></div>` +
    `<div class="sr-pane" data-pane="rec">` +
      `<div class="sr-row"><span>Find</span><button class="sr-pick" data-which="old"></button></div>` +
      `<div class="sr-row"><span>Replace with</span><button class="sr-pick" data-which="new"></button></div>` +
      `<div class="sr-row"><span>Placed copies</span><select class="sr-refs"><option value="">Leave them</option>` +
        `<option value="cell">In the open place</option><option value="all">Everywhere</option></select></div>` +
      `<label class="sr-chk"><input type="checkbox" class="sr-recs" checked> Lists, containers, recipes and other records</label>` +
    `</div>` +
    `<div class="sr-pane" data-pane="text">` +
      `<div class="sr-row"><span>Find</span><input class="sr-find" spellcheck="false"></div>` +
      `<div class="sr-row"><span>Replace with</span><input class="sr-with" spellcheck="false"></div>` +
      `<div class="sr-opts"><label class="sr-chk"><input type="checkbox" class="sr-case"> Match case</label>` +
      `<label class="sr-chk"><input type="checkbox" class="sr-word"> Whole words</label>` +
      `<label class="sr-chk"><input type="checkbox" class="sr-full" checked> Names</label>` +
      `<label class="sr-chk"><input type="checkbox" class="sr-desc" checked title="Descriptions, a book's text, a magic effect's description"> Descriptions</label>` +
      `<label class="sr-chk" title="What people say in dialogue: each response's lines"><input type="checkbox" class="sr-lines" checked> Dialogue lines</label>` +
      `<label class="sr-chk" title="Activate prompts and what the player says, short names, words of power, map names (journal text isn't replaced here; a book's text is its description)"><input type="checkbox" class="sr-other" checked> Other text</label></div>` +
      `<div class="sr-only" style="display:none"></div>` +
    `</div>` +
    `<div class="sr-bar"><button class="sr-go">${icon('search')}Preview</button><span class="sr-sum"></span><span class="grow"></span>` +
      `<button class="sr-lnk sr-all">All</button><button class="sr-lnk sr-none">None</button></div>` +
    `<div class="sr-list"><div class="empty-note">Preview lists what would change; untick what should stay.</div></div>`;
  const q = s => el.querySelector(s);
  q('.sr-refs').value = opts.refs || '';
  if (opts.find) q('.sr-find').value = opts.find;      // (from Find Text: what it was looking for)
  if (opts.case) q('.sr-case').checked = true;
  // (from Find Text with a kind chosen: only that kind, said and undoable with ×)
  st.types = opts.types && opts.types.length ? opts.types : null;
  const only = q('.sr-only');
  const drawOnly = () => {
    only.style.display = st.types ? '' : 'none';
    only.innerHTML = st.types ? `Only ${esc(opts.kindName || st.types.join(', '))} <button class="ib" title="Every kind">${icon('x')}</button>` : '';
    const x = only.querySelector('button'); if (x) x.onclick = () => { st.types = null; drawOnly(); stale(); };
  };
  q('.sr-recs').checked = opts.records !== undefined ? opts.records : !opts.refs;    // (from the Render Window: the place's copies only)
  const pickLabel = async which => { const b = q(`.sr-pick[data-which="${which}"]`); b.textContent = st[which] ? await srName(st[which]) : 'Pick a record…'; };
  const stale = () => { st.rows = null; q('.sr-list').innerHTML = '<div class="empty-note">Preview lists what would change; untick what should stay.</div>'; q('.sr-sum').textContent = ''; canApply(); };
  drawOnly();
  for (const b of el.querySelectorAll('.sr-pick')) b.onclick = async () => {
    const got = await pickRecord(b, null, b.dataset.which === 'old' ? 'Find' : 'Replace with');
    if (!got) return;
    st[b.dataset.which] = got; await pickLabel(b.dataset.which); stale();
  };
  const tab = t => {
    st.tab = t;
    for (const b of el.querySelectorAll('.sr-tabs button')) b.classList.toggle('on', b.dataset.tab === t);
    for (const p of el.querySelectorAll('.sr-pane')) p.style.display = p.dataset.pane === t ? '' : 'none';
    stale();
  };
  for (const b of el.querySelectorAll('.sr-tabs button')) b.onclick = () => tab(b.dataset.tab);
  for (const i of el.querySelectorAll('input,select')) i.addEventListener('change', stale);
  for (const i of el.querySelectorAll('.sr-find,.sr-with')) i.addEventListener('input', stale);
  const body = () => st.tab === 'rec'
    ? {old: st.old, new: st.new, refs: q('.sr-refs').value, cell: S.openCell || '', records: q('.sr-recs').checked}
    : {find: q('.sr-find').value, replace: q('.sr-with').value, case: q('.sr-case').checked, word: q('.sr-word').checked,
       fields: [...(q('.sr-full').checked ? ['FULL'] : []), ...(q('.sr-desc').checked ? ['DESC', 'CNAM', 'DNAM'] : []),
         ...(q('.sr-other').checked ? ['RNAM', 'SHRT', 'TNAM', 'RDMP'] : []), ...(q('.sr-lines').checked ? ['NAM1'] : [])],
       types: st.types};
  let applyBtn = null;
  const chosen = () => [...el.querySelectorAll('.sr-list input[data-id]:checked')].map(i => i.dataset.id);
  const canApply = () => {
    if (!applyBtn) return;
    const n = st.rows ? chosen().length : 0;
    applyBtn.disabled = !n; applyBtn.textContent = n ? 'Replace (' + n.toLocaleString() + ')' : 'Replace';
  };
  const preview = async () => {
    const b = body();
    if (st.tab === 'rec' && (!b.old || !b.new)) return toast('Pick what to find and what to put in its place');
    if (st.tab === 'rec' && !b.refs && !b.records) return toast('Choose placed copies, records, or both');
    if (st.tab === 'text' && !b.find) return toast('Type the text to look for');
    if (st.tab === 'text' && !b.fields.length) return toast('Tick names, descriptions, dialogue lines or other text');
    q('.sr-list').innerHTML = '<div class="uinf-wait"><i class="spin"></i>Looking…</div>';
    const got = await post(st.tab === 'rec' ? '/api/replace/preview' : '/api/replace/textpreview', b);
    if (got.error){ q('.sr-list').innerHTML = `<div class="empty-note">${esc(got.error)}</div>`; return; }
    st.rows = got.rows; st.kind = st.tab; st.body = b;
    if (!got.rows.length){ q('.sr-list').innerHTML = '<div class="empty-note">Nothing to change.</div>'; q('.sr-sum').textContent = ''; canApply(); return; }
    if (st.tab === 'rec'){
      const ok = got.rows.filter(r => r.ok).length;
      q('.sr-sum').textContent = `${ok.toLocaleString()} can change` + (got.rows.length > ok ? `, ${(got.rows.length - ok).toLocaleString()} can't` : '');
      q('.sr-list').innerHTML = got.rows.map(r => `<label class="sr-r${r.ok ? '' : ' off'}" title="${esc(r.ok ? r.key : r.why)}">` +
        `<input type="checkbox" data-id="${esc(r.id)}"${r.ok ? ' checked' : ' disabled'}><span class="sr-l">${esc(r.label)}</span>` +
        `<span class="sr-s">${esc(r.kind === 'ref' ? 'placed · ' + r.sub : r.sub)}${r.ok ? '' : ' · ' + esc(r.why)}</span></label>`).join('');
    } else {
      q('.sr-sum').textContent = got.rows.length.toLocaleString() + (got.cut ? ' (the first)' : '') + ' to change';
      q('.sr-list').innerHTML = got.rows.map(r => `<label class="sr-r" title="${esc(r.key)}">` +
        `<input type="checkbox" data-id="${esc(r.id)}" checked><span class="sr-l">${esc(r.edid || r.key)}</span>` +
        `<span class="sr-s">${esc(r.what || (r.field === 'FULL' ? 'name' : 'description'))} · ${esc(r.type)}</span>` +
        `<span class="sr-t"><s>${esc(r.before)}</s><b>${esc(r.after)}</b></span></label>`).join('');
    }
    for (const i of el.querySelectorAll('.sr-list input')) i.onchange = canApply;
    canApply();
  };
  q('.sr-go').onclick = () => pressing(q('.sr-go'), preview);
  q('.sr-all').onclick = () => { for (const i of el.querySelectorAll('.sr-list input:not(:disabled)')) i.checked = true; canApply(); };
  q('.sr-none').onclick = () => { for (const i of el.querySelectorAll('.sr-list input')) i.checked = false; canApply(); };
  tab(st.tab);
  await pickLabel('old'); await pickLabel('new');
  const go = await dialog({title: 'Search and replace', width: 640, body: el,
    buttons: [['Cancel', null], ['Replace', () => st.rows ? {kind: st.kind, body: st.body, only: chosen()} : null, true]],
    onOpen: back => { applyBtn = back.querySelector('.dlg-f .primary'); canApply(); }});
  if (!go || !go.only.length) return;
  const got = await busy('Replacing', () => post(go.kind === 'rec' ? '/api/replace' : '/api/replace/text', Object.assign({}, go.body, {only: go.only})));
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  toast('Changed ' + got.changed.toLocaleString() + ' (one Undo)', 'ok');
  if (S.openCell) refresh(W.sel.map(g => g.userData.thing.key));     // (selected again: its new mesh takes the gizmo)
  if (typeof objectsChanged === 'function' && go.kind === 'text') objectsChanged();
  const card = $('rec-body') && $('rec-body').querySelector('.uinf-card[open]');
  if (card) useInfoFill(card);
}
{
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  const at = edit.findIndex(x => x.label === 'Select all');
  edit.splice(at > 0 ? at - 1 : edit.length, 0, {label: 'Search and replace…', key: 'Ctrl+H', run: () => searchReplace({})});
  addEventListener('keydown', e => {
    if (e.ctrlKey && !e.shiftKey && !e.altKey && (e.key === 'h' || e.key === 'H') && !/INPUT|TEXTAREA|SELECT/.test(e.target.tagName) &&
        !document.querySelector('.dlg-back')){ e.preventDefault(); searchReplace({}); }
  });
}
if (typeof KEY_SHEET !== 'undefined'){
  const g = KEY_SHEET.find(x => x[0] === 'Editing');
  if (g) g[1].push(['Ctrl+H', 'Search and replace']);
}
