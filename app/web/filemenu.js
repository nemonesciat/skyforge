// ---------- File menu: Open recent, Close, Earlier versions, Show in folder (after MWWS's File menu) ----------
// Open recent loads an active file again with what was loaded beside it; Close leaves no plugin open (the game and
// its DLC, as on a first start; nothing is deleted); Earlier versions puts the plugin back to a copy Skyforge kept in
// backups/ (the file as it is now kept too); Show in folder opens the plugin's folder in File Explorer.
const FM = {recent: []};
async function fmRecent(){ FM.recent = await get('/api/file/recent').catch(() => []); }
async function fmLoad(body, what){
  let r = await post('/api/load', body);
  if (r.error === 'unsaved'){
    const go = await dialog({title: 'Unsaved edits', body: `<p>You have ${r.edits.changed} changed and ${r.edits.new} new things not saved.</p>`, width: 460,
      buttons: [['Cancel', null], ['Throw them away', 'throw'], ['Save first', 'save', true]]});
    if (!go) return false;
    if (go === 'save'){ await save(); if (S.edits && S.edits.dirty) return false; r = await post('/api/load', body); }
    else r = await post('/api/load', Object.assign({}, body, {discard: true}));
  }
  if (r.error){ fail(r.error); return false; }
  toast(what, 'info', 4000);
  return true;
}
function fmClose(){
  S.reopenAfterLoad = null;
  return fmLoad({plugins: [], active: null}, 'Closed: the game and its DLC, no plugin open');
}
async function fmVersions(){
  // (a new plugin, or none: no file yet, so nothing earlier; it used to say "No earlier copies of null")
  if (!S.state.active) return toast(S.state.new_name ? S.state.new_name + ' hasn\'t been saved yet: each Save after the first keeps the copy it writes over'
                                                     : 'No plugin is open: File › Data chooses one');
  const list = await get('/api/file/versions');
  if (!list.length) return toast('No earlier copies of ' + S.state.active + ' yet: Save keeps one each time it writes over the file');
  const box = document.createElement('div');
  box.innerHTML = `<p class="note">Copies Skyforge kept before writing over ${esc(S.state.active)}. Putting one back keeps the file as it is now, too.</p>` +
    `<div class="fm-v">${list.map((v, n) => `<label class="fm-r"><input type="radio" name="fmv" value="${n}" ${n ? '' : 'checked'}><b>${esc(v.when.slice(0, 10))} ${esc(v.when.slice(11, 13))}:${esc(v.when.slice(13, 15))}:${esc(v.when.slice(15))}</b><span>${(v.size / 1024).toFixed(0)} KB</span></label>`).join('')}</div>`;
  const go = await dialog({title: 'Earlier versions', body: box, width: 460, buttons: [['Cancel', null], ['Put it back', b => +b.querySelector('input[name=fmv]:checked').value, true]]});
  if (go === null || go === undefined) return;
  const v = list[go];
  if (!(await ask('Put back ' + v.when + '?', S.state.active + ' goes back to that copy and the game loads again. The file as it is now is kept in backups.', 'Put it back'))) return;
  const r = await post('/api/file/restore', {name: v.name});
  if (r.error) return fail(r.error);
  toast('Put back: ' + S.state.active + ' as it was ' + v.when, 'ok', 6000);
}
async function fmShow(){ const r = await post('/api/file/show', {}); if (r.error) fail(r.error); }
// ---------- Work in progress (server wip_*): unsaved changes kept in a file of your naming, the plugin untouched ----------
async function wipSave(){
  if (!(S.edits && S.edits.dirty)){ toast('No unsaved changes to keep'); return; }
  const plugin = (S.state && (S.state.active || S.state.new_name)) || 'Work';
  const d = new Date(), two = n => String(n).padStart(2, '0');      // (the local time, not UTC)
  const stamp = `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}.${two(d.getMinutes())}`;
  let name = await askText('Save work in progress', 'Name', plugin.replace(/\.es[mpl]$/i, '') + ' ' + stamp,
    'Your unsaved changes go into a file of Skyforge\'s (its work folder); the plugin isn\'t written. File › Work in progress › Open work in progress… brings them back.');
  if (!name) return;
  let r = await post('/api/wip/save', {name});
  if (r.error === 'exists'){
    if (!(await ask('Save work in progress', `There's already work in progress called "${r.name}". Replace it? (The old one goes to Skyforge's backups.)`, 'Replace', 'Cancel'))) return;
    r = await post('/api/wip/save', {name, replace: true});
  }
  if (r.error) return fail(r.error);
  toast(`Kept as "${r.name}": the plugin isn't written until you Save`, 'ok');
}

async function wipOpen(){
  const list = await get('/api/wip');
  if (!list.length){ toast('No work in progress kept yet (File › Work in progress › Save work in progress…)'); return; }
  const when = t => new Date(t * 1000).toLocaleString([], {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'});
  const body = document.createElement('div');
  const draw = items => {
    body.innerHTML = items.length ? `<div class="wun-list wip-list">` + items.map(w =>
      `<div class="wun-row" data-n="${esc(w.name)}"><span class="wun-what">${icon('file')}<span><b>${esc(w.name)}</b>` +
      `<small>${esc(w.plugin || 'No plugin yet')} · ${w.changed} changed, ${w.new} new · ${when(w.when)}</small></span></span>` +
      `<button class="primary" data-open title="Open the plugin it belongs to and put the work back (one Undo)">Open</button>` +
      `<button data-drop title="Take it away (into Skyforge's backups)">${icon('x')}</button></div>`).join('') + `</div>` :
      `<p class="note">No work in progress kept.</p>`;
    for (const b of body.querySelectorAll('[data-drop]')) b.onclick = async () => draw((await post('/api/wip/drop', {name: b.closest('[data-n]').dataset.n})).list || []);
    for (const b of body.querySelectorAll('[data-open]')) b.onclick = () => { body.dataset.pick = b.closest('[data-n]').dataset.n; body.closest('.dlg').querySelector('.dlg-f button').click(); };
  };
  draw(list);
  await dialog({title: 'Open work in progress', body, width: 560, buttons: [['Close', null]]});
  const name = body.dataset.pick;
  if (!name) return;
  let r = await post('/api/wip/open', {name});
  if (r.error === 'unsaved'){ fail('Save or undo the changes you have now first, then open it'); return; }
  if (r.error) return fail(r.error);
  if (r.load){
    const go = await ask('Open work in progress', `"${name}" belongs to ${r.load.title}. Skyforge opens it first, then puts the work back.`, 'Open it', 'Cancel');
    if (!go) return;
    const l = await post('/api/load', r.load);
    if (l.error) return fail(l.error);
    await busy('Opening ' + r.load.title, async () => {
      for (let i = 0; i < 900; i++){ await new Promise(res => setTimeout(res, 700)); if (!(await get('/api/state')).loading) break; }
    });
    r = await post('/api/wip/open', {name, here: true});
    if (r.error) return fail(r.error === 'unsaved' ? 'Something changed while it opened: open it again' : r.error);
  }
  showEdits(r.edits);
  toast(`Opened "${name}"` + (r.lost ? ` (${r.lost} things couldn't be: their files aren't loaded)` : '') + ': one Undo, not saved yet', 'ok');
  if (S.openCell) refresh();
}

{
  const file = MENUS.find(m => m[0] === 'File')[1];
  const at = file.findIndex(x => x.label === 'Data…');
  const active = () => S.state && (S.state.active || S.state.new_name);
  file.splice(at + 1, 0,
    {label: 'Open recent', sub: () => FM.recent.length ? FM.recent.map(r => ({label: r.active, run: () => fmLoad({plugins: r.plugins, active: r.active}, 'Opening ' + r.active)}))
      : [{label: 'Nothing yet', run: () => {}, off: () => true}]},
    {label: 'Close', run: fmClose, off: () => !active()},
    // (copies of unsaved work a crash or a close left: listed on the start card, with Get it back / Throw it away)
    {label: 'Unsaved work…', run: () => showWelcome('user'), off: () => !(S.state && S.state.recoveries && S.state.recoveries.length)});
  const sa = file.findIndex(x => x.label === 'Save As…');
  file.splice(sa + 1, 0,
    {label: 'Save work in progress…', key: 'Ctrl+Alt+S', run: wipSave, off: () => !(S.edits && S.edits.dirty)},
    {label: 'Open work in progress…', run: wipOpen},
    {label: 'Earlier versions…', run: fmVersions, off: () => !S.state || !S.state.active},
    {label: 'Show in folder', run: fmShow, off: () => !S.state || !S.state.active},
    {label: 'Show backups folder', run: async () => { const r = await post('/api/backups/show', {}); if (r.error) fail(r.error); }});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (S.state && S.state.recoveries && S.state.recoveries.length)
      E.push({label: 'Unsaved work…', icon: 'warn', group: 'Tools', run: () => showWelcome('user')});
    if (S.edits && S.edits.dirty) E.push({label: 'Save work in progress…', icon: 'save', group: 'Tools', key: 'Ctrl+Alt+S', run: wipSave});
    E.push({label: 'Open work in progress…', icon: 'folder', group: 'Tools', run: wipOpen});
    return E;
  };
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.ctrlKey && e.altKey && !e.shiftKey && (e.key || '').toLowerCase() === 's'){ e.preventDefault(); if (S.edits && S.edits.dirty) wipSave(); }
  });
  const _after = afterLoad;
  afterLoad = async (...a) => { const r = await _after(...a); fmRecent(); return r; };
  fmRecent();
}
