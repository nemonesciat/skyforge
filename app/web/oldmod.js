// ---------- File › Update an old mod… (server oldmod_*; updatemod.py, oldmesh.py) ----------
// A mod made for the original Skyrim (2011) made ready for Special Edition: plugins, archives and meshes converted,
// the rest copied, into Skyforge's own updated folder (the mod and the game are only read). The work runs in a
// process of its own: the dialog shows how far it has got, and closing it leaves the busy line at the bottom saying so.
// The result is a card: what was converted, copied and left out, and the report beside the files.
const OLDM = {busy: false, timer: 0, seen: 0, box: null, last: null};

async function oldModDialog(){
  const st = await get('/api/oldmod').catch(() => ({state: 'none'}));
  const body = document.createElement('div');
  body.className = 'omd';
  body.innerHTML =
    `<label class="fld"><span>Mod</span><input class="dlg-in omd-path" placeholder="The old mod's folder or .zip" data-noenter></label>` +
    `<div class="omd-found"></div>` +
    `<div class="omd-look note"></div>` +
    `<label class="omd-zip"><input type="checkbox" class="omd-z" checked> Zip for a mod manager</label>` +
    `<div class="omd-run"><div class="omd-bar"><i></i></div><div class="omd-what note"></div><button class="omd-stop" title="Stop the update: what's made so far stays in the updated folder">Stop</button></div>` +
    `<div class="omd-card"></div>` +
    `<p class="note omd-foot">Read only: the mod and the game's files stay as they are. The result goes to Skyforge's updated folder.</p>`;
  OLDM.box = body;
  const q = s => body.querySelector(s);
  const input = q('.omd-path');
  let lookT = 0, looked = null;
  const showLook = async () => {
    const p = input.value.trim();
    const el = q('.omd-look');
    looked = null;
    setUpdate();
    if (!p){ el.textContent = ''; return; }
    el.textContent = 'Looking at what it holds…';
    let r;
    try { r = await get('/api/oldmod/look?path=' + encodeURIComponent(p)); }
    catch (e) { el.innerHTML = `${icon('warn')} ${esc(e.message)}`; return; }
    if (input.value.trim() !== p) return;
    looked = r;
    el.innerHTML = lookWords(r);
    setUpdate();
  };
  input.oninput = () => { clearTimeout(lookT); lookT = setTimeout(showLook, 350); };
  // (the mods asked for before, to pick again)
  get('/api/oldmod/found').catch(() => ({recent: []})).then(found => {
    const chips = found.recent || [];
    q('.omd-found').innerHTML = chips.length ? `<span class="note">Recent</span>` + chips.map((m, k) =>
      `<button class="omd-chip" data-k="${k}" title="${esc(m.path)}">${esc(m.name)}</button>`).join('') :
      `<span class="note">Paste the folder you unpacked the mod into, or its .zip.</span>`;
    q('.omd-found').querySelectorAll('.omd-chip').forEach(b => b.onclick = () => {
      if (OLDM.busy) return;
      input.value = chips[+b.dataset.k].path; showLook();
    });
  });
  q('.omd-stop').onclick = async () => {
    const r = await post('/api/oldmod/stop', {});
    if (r.error) return fail(r.error);
    oldModWatch();
  };
  let upd;
  const setUpdate = () => {
    if (!upd) return;
    const running = OLDM.busy;
    upd.disabled = running || !looked || !looked.files;
    upd.title = running ? 'An update is running' : !looked ? 'Pick the mod first' :
      !looked.old ? 'Nothing in it is from the old game: it can be updated anyway (it is only copied)' : 'Convert it into Skyforge\'s updated folder';
  };
  const run = async () => {
    const p = input.value.trim();
    if (!p) return;
    const r = await post('/api/oldmod/start', {path: p, zip: q('.omd-z').checked});
    if (r.error) return fail(r.error);
    OLDM.seen = 0;
    oldModWatch();
  };
  const started = dialog({title: 'Update an old mod', body, width: 620, buttons: [['Close', null], ['Update', 'run', true]],
    onOpen: back => {
      upd = back.querySelector('.dlg-f .primary');
      upd.onclick = () => pressing(upd, run);         // (stays open: the progress and the card are drawn here)
      setUpdate();
      oldModDraw(st);
    }});
  if (st.state === 'running' || st.state === 'done') {
    OLDM.last = st;
  }
  oldModWatch();
  await started;
  OLDM.box = null;
}

// what's in it, in a line or two
function lookWords(r){
  const n = (k, w) => `${k} ${w}${k === 1 ? '' : 's'}`;
  const parts = [];
  if (r.plugins.length) parts.push(n(r.plugins.length, 'plugin') + (r.plugins.some(p => p.old) ? ` (${r.plugins.filter(p => p.old).length} old)` : ''));
  if (r.archives.length) parts.push(n(r.archives.length, 'archive') + (r.archives.some(a => a.version === 104) ? ` (${r.archives.filter(a => a.version === 104).length} old)` : ''));
  if (r.meshes) parts.push(n(r.meshes, 'mesh').replace('meshs', 'meshes') + (r.old_meshes ? ` (${r.old_meshes}${r.meshes > 4000 ? '+' : ''} old)` : ''));
  parts.push(n(r.files, 'file'));
  let s = `<b>${esc(r.name)}</b>: ${parts.join(' · ')}`;
  const warn = [];
  if (r.old_hkx) warn.push(`${n(r.old_hkx, 'animation')} for the old game (left out)`);
  if (r.dlls) warn.push(`${n(r.dlls, 'SKSE plugin')} for the old game (left out)`);
  if (r.fomod || r.outside) warn.push(`only the files in ${r.root ? '"' + esc(r.root) + '"' : 'its top folder'} are taken${r.fomod ? ' (it has an installer)' : ''}`);
  if (!r.old) warn.push('nothing in it is from the old game');
  if (warn.length) s += `<br>${icon('warn')} ${warn.join(' · ')}`;
  return s;
}

function oldModDraw(st){
  const body = OLDM.box;
  if (!body) return;
  const q = s => body.querySelector(s);
  const running = st.state === 'running';
  body.classList.toggle('running', running);
  const carded = st.state === 'done' || st.state === 'error' || st.state === 'stopped';
  body.classList.toggle('carded', carded);
  const foot = body.closest('.dlg') && body.closest('.dlg').querySelector('.dlg-f .primary');
  if (foot) foot.style.visibility = carded ? 'hidden' : '';     // (the card's own Update another instead)
  q('.omd-path').disabled = running;
  if (running && st.path && !q('.omd-path').value) q('.omd-path').value = st.path;     // (which mod, when opened again)
  const pct = st.total ? Math.min(100, Math.round(100 * st.done / st.total)) : 0;
  q('.omd-bar i').style.width = (running ? Math.max(2, pct) : 0) + '%';
  q('.omd-what').textContent = running ? (st.total ? pct + '% · ' : '') + (st.what || 'Starting') : '';
  const card = q('.omd-card');
  if (st.state === 'done' && st.report) card.innerHTML = oldModCard(st.report);
  else if (st.state === 'error') card.innerHTML = `<p>${icon('warn')} Not updated: ${esc(st.error || 'it stopped')}</p><div class="omd-acts"><button class="omd-again">Back</button></div>`;
  else if (st.state === 'stopped') card.innerHTML = `<p>${icon('info')} Stopped. What was made so far is in Skyforge's updated folder (the next update of it replaces it).</p><div class="omd-acts"><button class="omd-again">Back</button></div>`;
  else card.innerHTML = '';
  card.querySelectorAll('[data-show]').forEach(b => b.onclick = async () => {
    const r = await post('/api/oldmod/show', {path: b.dataset.show});
    if (r.error) fail(r.error);
  });
  const again = card.querySelector('.omd-again');
  if (again) again.onclick = () => {
    body.classList.remove('carded'); card.innerHTML = '';
    if (foot) foot.style.visibility = '';
    q('.omd-path').focus();
  };
  const upd = body.closest('.dlg') && body.closest('.dlg').querySelector('.dlg-f .primary');
  if (upd && running) upd.disabled = true;
}

function oldModCard(r){
  const n = (k, w) => `${k} ${w}${k === 1 ? '' : 's'}`;
  const pl = r.plugins, ar = r.archives, m = r.meshes;
  const conv = pl.filter(p => p.state === 'converted'), plFail = pl.filter(p => p.state === 'failed');
  const arConv = ar.filter(a => a.state === 'converted'), arFail = ar.filter(a => a.state === 'failed');
  const plugWords = pl.length ? [conv.length ? `${conv.length} converted` : '', pl.length - conv.length - plFail.length ? `${pl.length - conv.length - plFail.length} already for SE` : '',
    plFail.length ? `${plFail.length} not converted` : ''].filter(Boolean).join(', ') : 'none';
  const arWords = ar.length ? [arConv.length ? `${arConv.length} converted (104 → 105)` : '', ar.length - arConv.length - arFail.length ? `${ar.length - arConv.length - arFail.length} already for SE` : '',
    arFail.length ? `${arFail.length} not converted` : ''].filter(Boolean).join(', ') : 'none';
  const meshWords = (m.converted || m.already) ? [m.converted ? `${m.converted} converted` + (m.skinned ? ` (${m.skinned} skinned)` : '') : '',
    m.already ? `${m.already} already for SE` : '', m.failed.length ? `${m.failed.length} not converted` : ''].filter(Boolean).join(', ') : (m.failed.length ? `${m.failed.length} not converted` : 'none');
  const copied = Object.entries(r.copied).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${esc(k)} ${v}`).join(' · ') || 'nothing else';
  const lo = r.left_out, out = lo.animations.length + lo.dlls.length;
  const list = (title, rows) => rows.length ? `<details class="omd-list"><summary>${title} (${rows.length})</summary>${rows.slice(0, 200).map(x =>
    `<div><span class="mono">${esc(Array.isArray(x) ? x[0] : x)}</span>${Array.isArray(x) ? ' <span class="note">' + esc(x[1]) + '</span>' : ''}</div>`).join('')}${rows.length > 200 ? '<div class="note">… the rest in the report</div>' : ''}</details>` : '';
  const head = conv.map(p => `${esc(p.file)}: header ${p.header[0].toFixed(2)}${p.header[0] !== p.header[1] ? ' → ' + p.header[1].toFixed(2) : ''}, ${p.bumped} of ${p.records} records to form 44`).join('<br>');
  const report = r.out + (r.out.includes('/') && !r.out.includes('\\') ? '/' : '\\') + 'Update report.txt';
  return `<div class="omd-res"><div class="omd-rt">${icon('check')} <b>${esc(r.name)}</b> updated in ${r.seconds} s</div>` +
    `<div class="kv"><span>Plugins</span><span>${plugWords}${head ? `<br><span class="note">${head}</span>` : ''}</span>` +
    `<span>Archives</span><span>${arWords}</span><span>Meshes</span><span>${meshWords}</span>` +
    `<span>Copied</span><span>${copied}</span>` +
    `<span>Left out</span><span title="${out ? 'SE can’t read animations made for the old game (32-bit Havok), and old SKSE plugins don’t run under SKSE64: they need converting with other tools, or the author’s SE versions' : ''}">${out ? [lo.animations.length ? n(lo.animations.length, 'animation') + ' (32-bit)' : '', lo.dlls.length ? n(lo.dlls.length, 'SKSE plugin') : ''].filter(Boolean).join(', ') : 'nothing'}</span>` +
    (r.needs.length ? `<span>Needs</span><span>${r.needs.map(esc).join(', ')} <span class="note">(their SE versions)</span></span>` : '') + `</div>` +
    list('Not converted, copied as they were', [...plFail.map(p => [p.file, p.error]), ...arFail.map(a => [a.file, a.error]), ...m.failed, ...m.odd]) +
    list('Shapes left as they were', m.kept) +
    list('Left out', [...lo.animations.map(x => [x, 'animation made for the old game']), ...lo.dlls.map(x => [x, 'SKSE plugin for the old game'])]) +
    list('Textures to look at', r.textures) +
    `<ul class="omd-notes">${(r.card || r.notes).map(x => `<li>${esc(x)}</li>`).join('')}</ul>` +
    `<div class="omd-acts"><button data-show="${esc(r.zip || report)}">${icon('folder')} Show in folder</button>` +
    `<button data-show="${esc(report)}">${icon('file')} Report</button><button class="omd-again">Update another</button></div></div>`;
}

// how far it has got: the dialog if it's open, else the busy line at the bottom; a toast when it ends
async function oldModWatch(){
  clearTimeout(OLDM.timer);
  let st;
  try { st = await get('/api/oldmod'); } catch (e) { return; }
  oldModDraw(st);
  if (st.state === 'running'){
    if (!OLDM.busy){ OLDM.busy = true; busyStart('Updating an old mod'); }
    const el = $('busy');
    if (el) el.querySelector('span').textContent = 'Updating an old mod ' + (st.total ? Math.min(99, Math.round(100 * st.done / st.total)) + '%' : '') +
      (st.what ? ' · ' + st.what : '');
    OLDM.timer = setTimeout(oldModWatch, 600);
    return;
  }
  if (OLDM.busy){
    OLDM.busy = false; busyEnd();
    if (st.state === 'done') toast(`Updated ${st.report.name}` + (OLDM.box ? '' : ': File › Plugin tools › Update an old mod… shows what was done'), 'ok', 6000);
    else if (st.state === 'error') fail('The update stopped: ' + (st.error || 'unknown'));
    const upd = OLDM.box && OLDM.box.closest('.dlg') && OLDM.box.closest('.dlg').querySelector('.dlg-f .primary');
    if (upd) upd.disabled = false;
  }
}

// ---------- reaching it: File menu, right-click › Tools (search finds both) ----------
{
  addEventListener('load', () => {
    const file = MENUS.find(m => m[0] === 'File')[1];
    const at = Math.max(file.findIndex(x => x.label === 'Clean plugin…'), file.findIndex(x => x.label === 'Light plugin (ESL)…'),
      file.findIndex(x => x.label === 'Get ready to share…'));
    file.splice(at >= 0 ? at + 1 : file.length, 0, {label: 'Update an old mod…', run: oldModDialog});
  });
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Update an old mod…', icon: 'file', group: 'Tools', gicon: 'file', run: oldModDialog});
    return E;
  };
  oldModWatch();
}
