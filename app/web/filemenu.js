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
{
  const file = MENUS.find(m => m[0] === 'File')[1];
  const at = file.findIndex(x => x.label === 'Data…');
  const active = () => S.state && (S.state.active || S.state.new_name);
  file.splice(at + 1, 0,
    {label: 'Open recent', sub: () => FM.recent.length ? FM.recent.map(r => ({label: r.active, run: () => fmLoad({plugins: r.plugins, active: r.active}, 'Opening ' + r.active)}))
      : [{label: 'Nothing yet', run: () => {}, off: () => true}]},
    {label: 'Close', run: fmClose, off: () => !active()},
    // (copies of unsaved work a crash or a close left: listed on the start card, with Get it back / Throw it away)
    {label: 'Unsaved work…', run: () => showWelcome(true), off: () => !(S.state && S.state.recoveries && S.state.recoveries.length)});
  const sa = file.findIndex(x => x.label === 'Save As…');
  file.splice(sa + 1, 0,
    {label: 'Earlier versions…', run: fmVersions, off: () => !S.state || !S.state.active},
    {label: 'Show in folder', run: fmShow, off: () => !S.state || !S.state.active});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (S.state && S.state.recoveries && S.state.recoveries.length)
      E.push({label: 'Unsaved work…', icon: 'warn', group: 'Tools', run: () => showWelcome(true)});
    return E;
  };
  const _after = afterLoad;
  afterLoad = async (...a) => { const r = await _after(...a); fmRecent(); return r; };
  fmRecent();
}
