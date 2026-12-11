// ---------- Skyforge's page ----------
// Laid out like the Creation Kit: a menu bar, the Object Window and Cell View, the Render Window (world.js, from
// FOLab) and the record panel, each a dockable panel (dock.js). Every change goes to the server as one Undo step and
// the open cell is then redrawn as the server has it.
// (as MWWS's api(): a read is tried again when the connection fails or the answer is cut short, and waits while the game
// (re)loads (503); a change is sent once. Failures come back as sentences, never 'Failed to fetch' or a JSON error.)
const NET = {down: 0};
const _wait = ms => new Promise(r => setTimeout(r, ms));
async function _answer(r, path){
  const text = await r.text();
  try { return text ? JSON.parse(text) : {}; }
  catch (e) { return {error: "Skyforge sent an answer it couldn't read (" + path.split('?')[0] + ', ' + r.status + '): try again.'}; }
}
async function get(path){
  const t0 = Date.now();
  for (let k = 0; ; k++){
    let r;
    try { r = await fetch(path); }
    catch (e) {
      NET.down++;
      if (k < 4){ await _wait(300 * (k + 1)); continue; }
      throw new Error("Skyforge isn't answering: is it still running? (Its tray icon: Open, or start it again.)");
    }
    NET.down = 0;
    const d = await _answer(r, path);
    if (r.status === 503 && Date.now() - t0 < 120000 && !path.startsWith('/api/state')){ await _wait(800); continue; }
    if (d.error && /couldn't read/.test(d.error) && k < 2){ await _wait(300); continue; }
    if (!r.ok || (d.error && r.status >= 400)) throw new Error(d.error || "Skyforge couldn't do that (" + r.status + ').');
    return d;
  }
}
async function post(path, body){
  let r;
  try { r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})}); }
  catch (e) { return {error: "Skyforge isn't answering, so that wasn't done: is it still running?"}; }
  const d = await _answer(r, path);
  if (!r.ok && !d.error) d.error = "Skyforge couldn't do that (" + r.status + ').';
  return d;
}

const S = {state: null, kind: null, cells: [], worldKey: '', openCell: null, openName: '', stamp: null, data: null,
           dataSel: null, edits: null, clip: null, mouse: null, recoveryAsked: false};

// ---------- the menu bar ----------
const sep = {sep: true};
const MENUS = [
  ['File', [
    {label: 'New plugin…', run: () => newPlugin()},       // (no key, on purpose: a stray press mustn't start one)
    {label: 'Data…', key: 'Ctrl+O', run: openData},
    {label: 'Data folders…', run: () => openData('folders')},     // (File › Data on its Data folders tab)
    sep,
    {label: 'Save', key: 'Ctrl+S', run: save, off: () => !S.edits || !S.edits.dirty},
    {label: 'Save As…', key: 'Ctrl+Shift+S', run: saveAs, off: () => !S.state || !S.state.forms},
    sep,
    {label: 'Show Data folder path', run: showDataPath},     // (shown, with Copy: copying alone left nothing when the clipboard refused; the audit's L7)
  ]],
  ['Edit', [
    {label: () => 'Undo' + (S.edits && S.edits.undo ? ' ' + S.edits.undo : ''), key: 'Ctrl+Z', run: () => undoRedo('undo'), off: () => !S.edits || !S.edits.undo},
    {label: () => 'Redo' + (S.edits && S.edits.redo ? ' ' + S.edits.redo : ''), key: 'Ctrl+Y', run: () => undoRedo('redo'), off: () => !S.edits || !S.edits.redo},
    {label: 'Group changes', checked: () => !!(S.edits && S.edits.group), run: groupToggle},
    sep,
    {label: 'Copy', key: 'Ctrl+C', run: copySel, off: () => !W.sel.length},
    {label: 'Cut', key: 'Ctrl+X', run: cutSel, off: () => !W.sel.length},
    {label: 'Paste', key: 'Ctrl+V', run: () => pasteHere(), off: () => !S.clip || !S.openCell},
    {label: 'Paste in place', key: 'Ctrl+Shift+V', run: pasteInPlace, off: () => !S.clip || !S.openCell},
    {label: 'Duplicate', key: 'Ctrl+D', run: duplicateSelected, off: () => !W.sel.length},
    {label: 'Delete', key: 'Del', run: removeSelected, off: () => !W.sel.length},
    {label: 'Revert to the game', run: () => revertSel(), off: () => !W.sel.some(g => g.userData.thing.state)},
    sep,
    {label: 'Select all', key: 'Ctrl+A', run: () => select([...W.byKey.keys()].filter(k => thingVisible(W.byKey.get(k).userData.thing)))},
    {label: 'Select none', key: 'Esc', run: () => select([])},
    sep,
    {label: 'Preferences…', run: preferences},
  ]],
  ['View', [
    {label: 'Panels', sub: () => Object.values(DOCK.panels).map(p => ({label: p.title, checked: () => !DOCK.layout.closed.includes(p.id), run: () => DOCK.layout.closed.includes(p.id) ? openPanel(p.id) : closePanel(p.id)}))},
    {label: 'Left dock', checked: () => !DOCK.layout.left.hidden, run: () => showDock('left', DOCK.layout.left.hidden)},
    {label: 'Right dock', checked: () => !DOCK.layout.right.hidden, run: () => showDock('right', DOCK.layout.right.hidden)},
    {label: 'Full view', key: 'F11', checked: () => DOCK.layout.left.hidden && DOCK.layout.right.hidden, run: () => fullView()},
    {label: 'Reset layout', run: resetLayout},
    sep,
    {label: 'Markers', key: 'M', checked: () => W.show.markers, run: () => toggleShow('markers')},
    {label: 'The game\'s lights', checked: () => W.gameLight, run: toggleLight},
    {label: 'Deleted references', checked: () => !!W.show.removed, run: () => toggleShow('removed')},
    {label: 'Effects (smoke, fire, sparks)', checked: () => !!W.show.fx, run: () => toggleShow('fx')},
    {label: 'Show hidden things', key: 'Shift+H', run: () => { showHidden(); toast('Everything hidden is shown again'); }},
    {label: 'Mouse', sub: () => [['skyforge', 'Skyforge'], ['ck', 'Creation Kit'], ['blender', 'Blender']].map(([k, l]) => ({label: l, checked: () => HP.mouse === k, run: () => { HP.mouse = k; hpSave(); toast('Mouse: ' + l); }}))},
    sep,
    {label: 'Theme', sub: () => Object.entries(THEMES).map(([k, t]) => ({label: t.name, checked: () => (themePrefs().theme || 'frost') === k, run: () => setTheme({theme: k})}))
      .concat([sep, {label: 'Your own…', run: preferences}])},
  ]],
  ['World', [
    {label: 'Cell View', run: () => openPanel('cellview')},
    {label: 'Object Window', run: () => openPanel('objwin')},
    {label: 'Open a place by name…', key: 'Ctrl+K', run: gotoPlace},
    {label: 'World map', key: 'Ctrl+M', run: () => mapToggle()},
    {label: 'Cell borders', checked: () => OUT.borders, run: () => toggleBorders()},
    sep,
    {label: 'Focus on the selection', key: 'F', run: () => focusSel(), off: () => !W.sel.length},
    {label: 'Drop to what\'s below', key: 'End', run: dropSelected, off: () => !W.sel.length},
  ]],
  ['Help', [
    {label: 'Keys and mouse', key: 'F1', run: keysHelp},
    {label: 'Welcome', run: () => showWelcome('user')},
    sep,
    {label: 'About Skyforge', run: about},
  ]],
];
const MB = {open: null};
function menuItems(list, box){
  box.innerHTML = '';
  // (a menu with any on/off entry keeps the tick's room on every entry, so all its names line up)
  const ticks = list.some(it => it && it.checked);
  for (const it of list){
    if (it.sep){ box.appendChild(Object.assign(document.createElement('div'), {className: 'sep'})); continue; }
    const r = document.createElement('div');
    const off = it.off && it.off();
    r.className = 'mi' + (off ? ' off' : '') + (it.sub ? ' subm' : '');
    const ck = it.checked ? `<span class="ck">${it.checked() ? icon('check') : ''}</span>` : ticks ? '<span class="ck"></span>' : '';
    r.innerHTML = `${ck}<span></span>${it.key ? `<span class="k">${esc(it.key)}</span>` : ''}`;
    const lab = typeof it.label === 'function' ? it.label() : it.label;
    r.querySelector('span:not(.ck):not(.k)').textContent = lab;
    // (what it does: its tooltip, and What's this?'s card: menutips.js)
    const tip = typeof menuTip === 'function' ? menuTip(lab, it) : (it.tip || '');
    if (tip) r.title = tip;
    r.dataset.label = lab;
    if (it.key) r.dataset.key = it.key;
    if (it.sub){
      r.onmouseenter = () => {
        if (r.querySelector(':scope > .menu')) return;      // (already open: not made again under the pointer)
        for (const s of box.querySelectorAll(':scope > .mi > .menu')) s.remove();
        const sub = document.createElement('div'); sub.className = 'menu';
        menuItems(it.sub(), sub); r.appendChild(sub);
        // (beside its row, placed in the window's own coordinates so a menu that scrolls can't clip it; raised
        // when it would run off the bottom, to the left when off the right, scrolling if taller than the window)
        const row = r.getBoundingClientRect();
        sub.style.position = 'fixed';
        sub.style.left = (row.right - 2) + 'px'; sub.style.top = (row.top - 6) + 'px';
        let b = sub.getBoundingClientRect();
        if (b.right > innerWidth - 4) sub.style.left = Math.max(4, row.left + 2 - b.width) + 'px';
        if (b.bottom > innerHeight - 4) sub.style.top = Math.max(4, innerHeight - 4 - b.height) + 'px';
        menuFit(sub);
      };
    } else {
      r.onmouseenter = () => { for (const s of box.querySelectorAll(':scope > .mi > .menu')) s.remove(); };
      r.onclick = e => { e.stopPropagation(); if (off) return; menuClose(); try { const p = it.run(); if (p && p.catch) p.catch(fail); } catch (err) { fail(err); } };
    }
    box.appendChild(r);
  }
}
function menuOpen(i){
  menuClose();
  const mb = document.querySelectorAll('.mb')[i];
  const box = document.createElement('div'); box.className = 'menu';
  menuItems(MENUS[i][1], box);
  mb.appendChild(box); mb.classList.add('open'); MB.open = i;
  menuFit(box);
  // (a submenu stays where it opened: scrolling the menu under it closes it)
  box.addEventListener('scroll', () => { for (const s of box.querySelectorAll(':scope > .mi > .menu')) s.remove(); });
}
function menuFit(box){
  // (a menu taller than the room below its top scrolls rather than running off the window: the Tools menu
  // ended 18px below a 1366x768 laptop's window, its last entries out of reach)
  const b = box.getBoundingClientRect();
  if (b.bottom > innerHeight - 4){ box.style.maxHeight = Math.max(120, innerHeight - b.top - 6) + 'px'; box.style.overflowY = 'auto'; }
}
function menuClose(){
  for (const m of document.querySelectorAll('.mb.open')){ m.classList.remove('open'); const x = m.querySelector('.menu'); if (x) x.remove(); }
  MB.open = null;
}
MENUS.forEach(([name], i) => {
  const d = document.createElement('div'); d.className = 'mb';
  const b = document.createElement('button'); b.textContent = name;
  b.onclick = e => { e.stopPropagation(); MB.open === i ? menuClose() : menuOpen(i); };
  b.onmouseenter = () => { if (MB.open !== null && MB.open !== i) menuOpen(i); };
  d.appendChild(b); $('menus').appendChild(d);
});
addEventListener('pointerdown', e => { if (MB.open !== null && !e.target.closest('.mb')) menuClose(); });
$('active').onclick = openData;

// ---------- panels ----------
ICONS.refresh = ICONS.revert;
panel('objwin', 'Object Window', 'cube', $('p-objwin'));
panel('cellview', 'Cell View', 'map', $('p-cellview'), [['refresh', 'Reload the list', () => loadCells()]]);
panel('record', 'Record', 'record', $('p-record'));
dockStart();

// ---------- state, loading, recovery ----------
async function poll(){
  try {
    const s = await get('/api/state');
    S.state = s;
    W.ver = s.version;            // (meshes are asked for by version: a newer Skyforge never draws an older one's cached copy)
    $('active').innerHTML = activeHtml(s);
    // (written only when it changes: every poll once wrote over "Drawing n of m" and the place's own count)
    const el = $('st-load'), msg = s.error ? 'Error: ' + s.error : s.loading ? '' : s.progress;
    if (msg !== S.loadMsg && (s.error || !S.drawing)){ el.className = s.error ? 'err' : ''; el.textContent = msg; S.loadMsg = msg; }
    // (loading the game, then the lists made after it: what's being done, with a bar; a tester, 5 Dec 2026: "user
    // can't say for sure if the program is loading or already done")
    const working = !!s.loading || !!s.after;
    $('busy').classList.toggle('on', working || BUSY.n > 0);
    if (working) $('busy').querySelector('span').textContent = s.loading ? (s.progress || 'Loading the game…') : s.after;
    // (the page's own jobs say how far in words, "… 52%": the bar follows)
    const pct = !working && BUSY.n ? /(\d+)%\s*$/.exec($('busy').querySelector('span').textContent) : null;
    const frac = working && s.total ? Math.max(0, Math.min(1, s.done / s.total)) : pct ? Math.min(1, +pct[1] / 100) : null;
    $('busy').classList.toggle('measured', frac !== null);
    $('busy').querySelector('.busy-bar b').style.width = frac === null ? '' : Math.round(frac * 100) + '%';
    const lb = $('loadbar');
    if (lb){ lb.classList.toggle('on', !!s.loading); lb.classList.toggle('measured', frac !== null);
             lb.firstChild.style.width = s.loading && frac !== null ? Math.round(frac * 100) + '%' : ''; }
    $('st-forms').textContent = s.forms ? s.loaded.length + ' files · ' + s.forms.toLocaleString() + ' forms' : '';
    // (only when they changed: each showEdits sets the Changes panel and Take apart asking the server again; every
    // poll used to, ~3 requests every 2.5 s for nothing: the audit's L10)
    // (the active file's name counts too: File › New plugin changes it with no edit, and the title kept "Skyforge")
    const ek = JSON.stringify(s.edits || null) + '|' + (s.active || '') + '|' + (s.new_name || '');
    if (ek !== S.editsSeen){ S.editsSeen = ek; showEdits(s.edits); }
    const stamp = s.loaded.join('|') + '#' + s.active + '#' + (s.loads || 0);
    if (!s.loading && s.forms && stamp !== S.stamp && !S.afterLoading){
      // (marked done only when it worked: a busy moment or a reload under it is tried again at the next poll)
      S.afterLoading = true;
      afterLoad().then(() => { S.stamp = stamp; }, e => { console.warn('afterLoad', e); })
        .finally(() => { S.afterLoading = false; });
    }
    if (s.recovery && !S.recoveryAsked && !s.loading) offerRecovery(s.recovery);
    const cf = (!s.loading && s.changed_files) || [];
    if (cf.length && cf.join('|') !== S.changedSaid) diskChanged(s, cf);
    if (!s.loading) S.changedSaid = cf.join('|');
    if (s.no_game && !S.gameAsked) askGameFolder(s.no_game);
    if (s.home_moved && !S.homeSaid){
      // (its own folder can't be written: a portable copy in Program Files. Said once a start)
      S.homeSaid = true;
      toast(`Skyforge can't write in its own folder (${s.home_moved}), so it keeps its settings, backups and unsaved work in ${s.home}.`, 'warn', 12000);
    }
  } catch (e) {
    $('st-load').textContent = 'Skyforge isn\'t answering: is its window still open?'; $('st-load').className = 'err';
  }
  setTimeout(poll, S.state && (S.state.loading || S.state.after) ? 500 : 2500);
}
// Skyrim not found by itself (not in a Steam library, nor where the game's own launcher or GOG put it): ask once,
// remembered after (gamedata.remember_data_dir); the game loads as soon as the answer is right
async function askGameFolder(info){
  S.gameAsked = true;
  for (let note = ''; ;){
    const got = await dialog({title: 'Where is Skyrim?', width: 560,
      body: `<p>Skyforge couldn't find Skyrim Special Edition by itself. Paste the game's folder (the one with SkyrimSE.exe in it, ` +
        `or its Data folder).</p><label class="fld"><span>Skyrim's folder</span><input class="dlg-in" placeholder="C:\\Program Files (x86)\\Steam\\steamapps\\common\\Skyrim Special Edition"></label>` +
        (note ? `<p class="note" style="color:var(--red)">${icon('warn')} ${esc(note)}</p>` : '') +
        `<p class="note">In Steam: right-click Skyrim Special Edition › Manage › Browse local files, then copy the address from the window's top.</p>` +
        (info.looked && info.looked.length ? `<details class="note"><summary>Where it looked</summary>${info.looked.map(esc).join('<br>')}</details>` : ''),
      buttons: [['Not now', null], ['Use this folder', b => b.querySelector('.dlg-in').value.trim() || '', true]]});
    if (got === null) return;
    const r = await post('/api/gamefolder', {path: got});
    if (!r.error){ toast('Found Skyrim: reading it now', 'ok'); return; }
    note = r.error;
  }
}
// A loaded plugin rebuilt by another tool while Skyforge runs (a mod's data master: Skyforge reads it into memory and
// lets the file go, so the rebuild can happen): said once, a click loads what's loaded again (unsaved edits asked about
// first, as File > Data does)
function diskChanged(s, names){
  const t = toast(`${names.join(', ')} changed on disk: click to load ${names.length === 1 ? 'it' : 'them'} again`, 'warn', 20000);
  t.title = 'Skyforge still shows the file as it was when loaded. Loading again reads it as it is now (what is open stays open)';
  t.onclick = () => {
    t.classList.add('out'); setTimeout(() => t.remove(), 250);
    fmLoad({plugins: s.loaded, active: s.active, new_name: s.new_name, new_light: s.new_light}, 'Loading again: ' + names.join(', '))
      .then(ok => { if (ok) S.reopenAfterLoad = S.openCell; });
  };
}
async function offerRecovery(r){
  S.recoveryAsked = true;
  const when = r.when ? new Date(r.when * 1000).toLocaleString() : 'last time';
  const keep = await dialog({title: 'Unsaved edits from last time',
    body: `<p>Skyforge closed with edits that weren't saved (${when}): ${recCounts(r)}` +
          `${r.plugin || r.active ? ', for ' + esc(r.plugin || r.active) : ''}.</p><p class="note">Bring them back to carry on, or throw them away ` +
          `(kept in Skyforge's backups all the same). Later: the start card's Unsaved work.</p>`,
    buttons: [['Throw away', false], ['Bring back', true, true]]});
  if (keep === null) return;          // (not now: it stays on the start card's Unsaved work, not asked again)
  // (asked again before answering: while the dialog was open the copy may have been answered elsewhere, another page
  // or File > Data, and recovery.json since then holds the edits in hand: never offered those, 6 Dec 2026)
  const now = await get('/api/state').catch(() => null);
  if (now && !now.recovery){ toast("Those unsaved edits were already answered (the start card's Unsaved work lists every copy kept)"); return; }
  await recoveryTake('recovery.json', keep);
}

// ---------- Unsaved work (the start card; after MWWS 3.1.5): any copy Skyforge kept, got back or thrown away ----------
// Get it back opens the plugin the work belonged to first when something else is loaded (a new plugin not saved yet
// too), then puts the work back as one Undo. Throw it away moves the copy into backups, never deletes it.
async function recoveryTake(id, keep){
  let r = await post('/api/recovery/take', {id, keep});
  if (r.error === 'unsaved'){ fail('Save or undo the changes you have now first, then get it back'); return; }
  if (r.answered){ if (S.state) S.state.recoveries = r.recoveries || []; toast("Those unsaved edits were already answered (the start card's Unsaved work lists every copy kept)"); return; }
  if (r.error) return fail(r.error);
  if (r.load){
    const go = await ask('Get it back', `That work belongs to ${r.load.title}. Skyforge opens it first, then puts the work back.`, 'Open it', 'Cancel');
    if (!go) return;
    const l = await post('/api/load', r.load);
    if (l.error) return fail(l.error === 'unsaved' ? 'Save or undo the changes you have now first, then get it back' : l.error);
    await busy('Opening ' + r.load.title, async () => {
      for (let i = 0; i < 900; i++){ await new Promise(res => setTimeout(res, 700)); const s = await get('/api/state'); if (!s.loading) break; }
    });
    r = await post('/api/recovery/take', {id: r.id || id, keep: true, here: true});
    if (r.error) return fail(r.error === 'unsaved' ? 'Something changed while it opened: get it back again from the start card' : r.error);
  }
  if (S.state) S.state.recoveries = r.recoveries || [];
  showEdits(r.edits);
  if (keep) toast('Unsaved work brought back' + (r.lost ? ' (' + r.lost + ' things could not be: their files aren\'t loaded)' : '') + ': one Undo', 'ok');
  else toast('Thrown away (a copy stays in Skyforge\'s backups folder)');
  if (S.openCell) refresh();
  if (!$('welcome').classList.contains('gone')) showWelcome(true);
}

function unsavedWorkHtml(){
  const all = (S.state && S.state.recoveries) || [];
  const list = all.filter(r => !r.thrown), thrown = all.filter(r => r.thrown);
  if (!all.length) return '';
  const when = t => new Date(t * 1000).toLocaleString([], {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'});
  const row = r => `<div class="wun-row${r.thrown ? ' wun-thrown' : ''}" data-rid="${esc(r.id)}"><span class="wun-what">${icon(r.thrown ? 'trash' : 'warn')}<span><b>${esc(r.plugin || 'No plugin yet')}</b>` +
    `<small>${recCounts(r)} · ${when(r.when)}${r.last ? ' · when Skyforge last closed' : r.thrown ? ' · thrown away' : ''}</small></span></span>` +
    `<button class="${r.thrown ? '' : 'primary'}" data-take="1" title="Open what it belongs to and put the work back (one Undo)">Get it back</button>` +
    (r.thrown ? `<button data-forget="1" title="Take it off this list (the file stays in Skyforge's backups folder)">${icon('x')}</button>`
      : `<button data-take="0" title="Throw it away (it can still be got back here for ${14} days)">${icon('x')}</button>`) + `</div>`;
  return (list.length ? `<h4>Unsaved work</h4><div class="wun-list">` + list.slice(0, 4).map(row).join('') +
    (list.length > 4 ? `<small class="wun-more">${list.length - 4} older copies too: the newest first</small>` : '') + `</div>` : '') +
    (thrown.length ? `<details class="wun-gone"><summary>Thrown away lately (${thrown.length})</summary><div class="wun-list">` +
      thrown.slice(0, 6).map(row).join('') + (thrown.length > 6 ? `<small class="wun-more">${thrown.length - 6} more</small>` : '') +
      `<button class="wun-clear" data-forget="*" title="Take every thrown-away copy off this list (the files stay in Skyforge's backups folder)">${icon('x')}Clear the list</button></div></details>` : '');
}
async function afterLoad(){
  objFromFill();
  const [tree, worlds] = await Promise.all([get('/api/objects'), get('/api/worlds')]);
  drawTree(tree);
  const sel = $('cell-world');
  sel.innerHTML = '<option value="">Interiors</option>' + worlds.map(w => `<option value="${esc(w.id)}">${esc(w.name || w.edid)} (${w.cells})</option>`).join('');
  sel.value = worlds.some(w => w.id === S.worldKey) ? S.worldKey : '';
  S.worldKey = sel.value;
  loadCells();
  if (S.kind) showKind(S.kind);
  if (S.reopenAfterLoad){ const id = S.reopenAfterLoad; S.reopenAfterLoad = null; Promise.resolve(openCellView(id)).then(redrawSavedFaces, redrawSavedFaces); }
  else { S.facesSaved = null; showWelcome(); }
}

// ---------- Object Window ----------
// (each group a header that folds, frame.js otFold; the picker's search finds a kind in any group)
function drawTree(tree){
  $('obj-kinds').innerHTML = tree.map(g => { const ks = g.kinds.filter(k => k.count); return !ks.length ? '' :
    `<div class="otg" data-g="${esc(g.group)}"><div class="grp" title="Show or fold ${esc(g.group)}">${icon('down')}<span>${esc(g.group)}</span><em>${ks.length}</em></div><div class="otk">` + ks.map(k =>
    `<div class="kind${S.kind === k.type ? ' on' : ''}" data-type="${k.type}" title="${esc(k.label)} (${k.type})"><span>${esc(k.label)}</span><span class="n">${k.count}</span></div>`).join('') + '</div></div>'; }).join('');
  for (const el of $('obj-tree').querySelectorAll('.kind')) el.onclick = () => showKind(el.dataset.type);
  // (*All first, as the Creation Kit's Object Window has it: the filter then searches every kind)
  $('obj-kinds').insertAdjacentHTML('afterbegin', `<div class="kind kind-all${S.kind ? '' : ' on'}" title="Every kind: the filter searches them all"><span>*All</span><span class="n"></span></div>`);
  $('obj-kinds').querySelector('.kind-all').onclick = () => showAllKinds();
}
let objTimer;
// (From: which file made the records listed; a tester, 7 Dec 2026: "show all items and only items added by a mod".
// The loaded plugins that aren't the game's are offered one by one too; kept in localStorage)
function objFrom(){ const el = $('obj-from'); return el ? el.value : ''; }
function objFromFill(){
  const el = $('obj-from'); if (!el) return;
  const want = localStorage.getItem('skyforge-objfrom') || '';
  const game = new Set(['skyrim.esm', 'update.esm', 'dawnguard.esm', 'hearthfires.esm', 'dragonborn.esm']);
  const mods = ((S.state && S.state.loaded) || []).filter(n => !game.has(n.toLowerCase()) && !/^cc[a-z]{6}\d{3}-/i.test(n));
  el.innerHTML = '<option value="">Any file</option><option value="game">The game</option><option value="mods">Mods</option>' +
    (mods.length ? '<optgroup label="Made by">' + mods.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join('') + '</optgroup>' : '');
  el.value = [...el.options].some(o => o.value === want) ? want : '';
  el.classList.toggle('on', !!el.value);
}
$('obj-from').onchange = () => { localStorage.setItem('skyforge-objfrom', objFrom()); $('obj-from').classList.toggle('on', !!objFrom()); S.kind ? showKind(S.kind) : searchAll(); };
$('obj-filter').oninput = () => { clearTimeout(objTimer); objTimer = setTimeout(() => S.kind ? showKind(S.kind) : searchAll(), 220); };
// No kind chosen: the filter searches every kind (the owner, 2 Dec 2026: "if i search something, i dont want to HAVE to
// choose a type first"). Each row keeps its own kind, so its right-click offers what that kind has.
async function searchAll(){
  const q = $('obj-filter').value.trim() || (objFrom() ? '*' : '');     // (From chosen alone: everything that file made)
  if (!q){ $('obj-list').innerHTML = '<div class="empty-note">Choose a kind of record, or type above to search every kind</div>'; return; }
  const d = await get('/api/find?limit=300&q=' + encodeURIComponent(q) + '&from=' + encodeURIComponent(objFrom()));
  if (S.kind || ($('obj-filter').value.trim() || (objFrom() ? '*' : '')) !== q) return;         // (a kind was chosen, or more was typed, meanwhile)
  S.saData = d; S.saQ = q;
  saDraw();
}
// a search over every kind: Editor ID, Name, Kind, sorted by a header's click and resized by its right edge, as a kind's
// list is (a tester, 7 Dec 2026: "if I search for an item ... resize column and sort column features don't work")
function saDraw(){
  const d = S.saData, q = S.saQ; if (!d) return;
  if (!d.length){
    $('obj-list').innerHTML = '<div class="empty-note">' + (objFrom() ? 'Nothing made by ' + esc({mods: 'mods', game: 'the game'}[objFrom()] || objFrom()) + (q === '*' ? '' : ' matches "' + esc(q) + '"') : 'No editor ID matches "' + esc(q) + '"') + '</div>';
    return;
  }
  const srt = S.saSort || {col: 'edid', desc: false}, k = srt.col, dir = srt.desc ? -1 : 1;
  const val = r => k === 'type' ? otLabel(r.type).name.toLowerCase() : (r[k] || '').toLowerCase();
  const rows = d.slice();
  if (k !== 'edid' || srt.desc) rows.sort((a, b) => (val(a) < val(b) ? -dir : val(a) > val(b) ? dir : 0));
  const cols = [['edid', 'Editor ID', 'The record’s editor ID'], ['name', 'Name', 'Its name in the game'], ['type', 'Kind', 'What kind of record it is']];
  const OKW = JSON.parse(localStorage.getItem('skyforge-okcols-w') || '{}'), wk = c => c === 'type' ? 'kind' : c;
  const width = c => OKW[wk(c)] ? OKW[wk(c)] + 'px' : c === 'edid' ? '42%' : c === 'type' ? '86px' : '';
  const minW = cols.reduce((a, [c]) => a + (OKW[wk(c)] || (c === 'edid' ? 130 : c === 'name' ? 110 : 86)), 0);
  $('obj-list').innerHTML = `<table class="ok-t" style="min-width:${minW}px"><colgroup>` + cols.map(([c]) => `<col${width(c) ? ` style="width:${width(c)}"` : ''}>`).join('') + '</colgroup><tr>' +
    cols.map(([c, l, t]) => `<th data-sa="${c}" class="${k === c ? 'on' : ''}" title="${esc(t)}: click to sort, drag its right edge to resize">${l}${k === c ? (srt.desc ? ' ↓' : ' ↑') : ''}<span class="col-grip" title="Drag to resize; double-click for the usual width"></span></th>`).join('') + '</tr>' +
    rows.map(r => `<tr class="row" draggable="true" data-key="${esc(r.key)}" data-type="${esc(r.type)}" data-name="${esc(r.name || '')}"><td title="${esc(r.edid)}">${esc(r.edid)}</td><td title="${esc(r.name)}">${esc(r.name)}</td><td title="${esc(r.type)} · ${esc(r.key)}">${esc(otLabel(r.type).name)}</td></tr>`).join('') + '</table>' +
    (d.length >= 300 ? '<div class="empty-note">The first 300: type more to narrow it</div>' : '');
  const colEls = [...$('obj-list').querySelectorAll('col')];
  $('obj-list').querySelectorAll('th[data-sa]').forEach((th, n) => {
    const grip = th.querySelector('.col-grip'), c = wk(th.dataset.sa);
    grip.onclick = e => e.stopPropagation();
    grip.ondblclick = e => { e.stopPropagation(); delete OKW[c]; localStorage.setItem('skyforge-okcols-w', JSON.stringify(OKW)); saDraw(); };
    grip.onpointerdown = e => {
      e.preventDefault(); e.stopPropagation();
      const x0 = e.clientX, w0 = th.getBoundingClientRect().width, tbl = th.closest('table'), t0 = tbl.getBoundingClientRect().width;
      const move = ev => {
        const w = Math.max(30, Math.round(w0 + ev.clientX - x0));
        colEls[n].style.width = w + 'px'; tbl.style.minWidth = Math.max(0, t0 + w - w0) + 'px'; OKW[c] = w;
      };
      const up = () => { removeEventListener('pointermove', move); removeEventListener('pointerup', up); localStorage.setItem('skyforge-okcols-w', JSON.stringify(OKW)); };
      addEventListener('pointermove', move); addEventListener('pointerup', up);
    };
    th.onclick = () => { const col = th.dataset.sa; S.saSort = {col, desc: srt.col === col ? !srt.desc : false}; saDraw(); };
  });
  for (const tr of $('obj-list').querySelectorAll('tr.row')){
    tr.onclick = () => { mark($('obj-list'), tr); showRecord(tr.dataset.key); };
    tr.ondblclick = () => startPlace(tr.dataset.key);
    tr.ondragstart = e => { e.dataTransfer.setData('text/x-folab', tr.dataset.key); e.dataTransfer.effectAllowed = 'copy'; };
    tr.oncontextmenu = e => {
      e.preventDefault(); mark($('obj-list'), tr);
      const was = S.kind; S.kind = tr.dataset.type;
      try { cmShow(e, recordEntries(tr.dataset.key, tr.cells[0].textContent)); } finally { S.kind = was; }
    };
  }
}
// back to every kind (the picker's All kinds)
function showAllKinds(){
  S.kind = null;
  for (const el of $('obj-tree').querySelectorAll('.kind')) el.classList.toggle('on', el.classList.contains('kind-all'));
  $('obj-tree').classList.remove('open');
  if (typeof otDraw === 'function') otDraw();
  if (typeof newSync === 'function') newSync();
  return searchAll();
}
async function showKind(type){
  S.kind = type;
  for (const el of $('obj-tree').querySelectorAll('.kind')) el.classList.toggle('on', el.dataset.type === type);
  const q = $('obj-filter').value;
  const d = await get('/api/records?type=' + type + '&q=' + encodeURIComponent(q) + '&from=' + encodeURIComponent(objFrom()));
  if (S.kind !== type) return;
  S.okData = d;
  okDraw();
  // (Count and Users come from indexes made in the background once a load: asked again until they're in)
  clearTimeout(S.okAgain);
  if (!d.counts || !d.users){ S.okTries = (S.okTries || 0) + 1; if (S.okTries < 8) S.okAgain = setTimeout(() => { if (S.kind === type && $('obj-filter').value === q) showKind(type); }, 4000); }
  else S.okTries = 0;
}
// the CK's columns: Editor ID, Name, Count (placed), Users (records naming it), Form ID; a click on a header sorts
// by it, again the other way (the CK audit, 2 Dec 2026)
const OK_COLS = [['edid', 'Editor ID', 'The record’s editor ID'], ['name', 'Name', 'Its name in the game'],
  ['count', 'Count', 'How many are placed in the load order'], ['users', 'Users', 'How many records use it (lists, outfits, recipes…)'],
  ['id', 'Form ID', 'Its form ID (the plugin: hover the row’s)']];
// (the kind's own columns too, as the CK's: value, weight, damage…, from /api/records 'columns'; right-click the header
// row to choose which show, kept in localStorage; speed, reach and health start hidden so a docked list keeps room)
const OK_HIDE = new Set(JSON.parse(localStorage.getItem('skyforge-okcols-hide') || 'null') || ['DNAM.speed', 'DNAM.reach', 'ACBS.health']);
function okDraw(){
  const d = S.okData; if (!d) return;
  const srt = S.okSort || {col: 'edid', desc: false}, k = srt.col, dir = srt.desc ? -1 : 1;
  const kindCols = (d.columns || []).map(([p, l]) => [p, l, l + ' (the record\'s own)', 'x']);
  const val = r => k === 'id' ? (r.key.split(':')[1] || '') : k === 'count' || k === 'users' ? (r[k] ?? -1)
    : k.includes('.') ? ((r.x || {})[k] ?? -Infinity) : (r[k] || '').toLowerCase();
  const rows = d.records.slice();
  if (k !== 'edid' || srt.desc) rows.sort((a, b) => (val(a) < val(b) ? -dir : val(a) > val(b) ? dir : 0));
  // (no record of this kind has a name (statics, keywords…): no Name column, so the editor IDs have the room)
  const named = rows.some(r => r.name);
  const all = [OK_COLS[0]].concat(named ? [OK_COLS[1]] : [], kindCols, OK_COLS.slice(2));
  const cols = all.filter(([c]) => c === 'edid' || !OK_HIDE.has(c));
  const num = (r, c) => r[c] === undefined ? '<span class="mutedv" title="Still counting (a few seconds after loading)">…</span>' : r[c] ? r[c].toLocaleString() : '<span class="mutedv">0</span>';
  const xnum = (r, c) => { const v = (r.x || {})[c]; return v === undefined ? '' : (+v).toLocaleString(undefined, {maximumFractionDigits: 2}); };
  // (a column dragged wider or narrower by the grip at its header's right edge keeps that width: a tester, 6 Dec 2026)
  const OKW = JSON.parse(localStorage.getItem('skyforge-okcols-w') || '{}');
  const width = c => OKW[c] ? OKW[c] + 'px' : c === 'edid' ? (named && !kindCols.length ? '38%' : '') : c === 'name' ? '' : c === 'id' ? '58px' : c === 'users' ? '46px' : '50px';
  const cell = (r, c) => c === 'edid' ? `<td title="${esc(r.edid)}">${esc(r.edid)}</td>` : c === 'name' ? `<td title="${esc(r.name)}">${esc(r.name)}</td>`
    : c === 'count' || c === 'users' ? `<td class="num">${num(r, c)}</td>` : c === 'id' ? `<td class="mono" title="${esc(r.plugin)}">${esc(r.key.split(':')[1] || 'new')}</td>`
    : `<td class="num">${xnum(r, c)}</td>`;
  // (the editor ID and name keep room for a name; past that the list scrolls sideways, as the CK's does)
  const minW = cols.reduce((a, [c]) => a + (OKW[c] || (c === 'edid' ? 130 : c === 'name' ? 110 : parseInt(width(c)) || 50)), 0);
  $('obj-list').innerHTML = `<table class="ok-t" style="min-width:${minW}px"><colgroup>` + cols.map(([c]) => `<col${width(c) ? ` style="width:${width(c)}"` : ''}>`).join('') + '</colgroup><tr>' +
    cols.map(([c, l, t]) => `<th data-ok="${c}" class="${k === c ? 'on' : ''}" title="${esc(t)}: click to sort, right-click to choose the columns, drag its right edge to resize">${l}${k === c ? (srt.desc ? ' ↓' : ' ↑') : ''}<span class="col-grip" title="Drag to resize; double-click: back to its own width"></span></th>`).join('') + '</tr>' + rows.map(r =>
    `<tr class="row" draggable="true" data-key="${esc(r.key)}" data-name="${esc(r.name || '')}">` + cols.map(([c]) => cell(r, c)).join('') + '</tr>').join('') + '</table>' +
    (d.total > d.records.length ? `<div class="empty-note">${d.records.length} of ${d.total.toLocaleString()}: filter to find the rest (* matches anything: NorRmSm*Ex)</div>` : '');
  const colEls = [...$('obj-list').querySelectorAll('col')];
  $('obj-list').querySelectorAll('th[data-ok]').forEach((th, n) => {
    const grip = th.querySelector('.col-grip'), c = th.dataset.ok;
    grip.onclick = e => e.stopPropagation();
    grip.ondblclick = e => { e.stopPropagation(); delete OKW[c]; localStorage.setItem('skyforge-okcols-w', JSON.stringify(OKW)); okDraw(); };
    grip.onpointerdown = e => {
      e.preventDefault(); e.stopPropagation();
      const x0 = e.clientX, w0 = th.getBoundingClientRect().width, tbl = th.closest('table'), t0 = tbl.getBoundingClientRect().width;
      const move = ev => {
        const w = Math.max(30, Math.round(w0 + ev.clientX - x0));
        colEls[n].style.width = w + 'px'; tbl.style.minWidth = Math.max(0, t0 + w - w0) + 'px'; OKW[c] = w;
      };
      const up = () => { removeEventListener('pointermove', move); removeEventListener('pointerup', up); localStorage.setItem('skyforge-okcols-w', JSON.stringify(OKW)); };
      addEventListener('pointermove', move); addEventListener('pointerup', up);
    };
  });
  for (const th of $('obj-list').querySelectorAll('th[data-ok]')){
    th.onclick = () => {
      const c = th.dataset.ok; S.okSort = {col: c, desc: srt.col === c ? !srt.desc : (c === 'count' || c === 'users' || c.includes('.'))}; okDraw();
    };
    th.oncontextmenu = e => {
      e.preventDefault();
      const at = {clientX: e.clientX, clientY: e.clientY, preventDefault(){}, stopPropagation(){}};
      const menu = () => cmShow(at, all.filter(([c]) => c !== 'edid').map(([c, l]) => ({label: l, checked: !OK_HIDE.has(c), stay: true, reopen: menu, run: () => {
        OK_HIDE.has(c) ? OK_HIDE.delete(c) : OK_HIDE.add(c);
        localStorage.setItem('skyforge-okcols-hide', JSON.stringify([...OK_HIDE]));
        okDraw();
      }})));
      menu();
    };
  }
  for (const tr of $('obj-list').querySelectorAll('tr.row')){
    tr.onclick = () => { mark($('obj-list'), tr); showRecord(tr.dataset.key); };
    tr.ondblclick = () => startPlace(tr.dataset.key);
    tr.ondragstart = e => { e.dataTransfer.setData('text/x-folab', tr.dataset.key); e.dataTransfer.effectAllowed = 'copy'; };
    tr.oncontextmenu = e => { e.preventDefault(); mark($('obj-list'), tr); cmShow(e, recordEntries(tr.dataset.key, tr.cells[0].textContent)); };
  }
}
function mark(list, tr){ for (const x of list.querySelectorAll('tr.on')) x.classList.remove('on'); tr.classList.add('on'); }
function recordEntries(key, edid){
  return [
    {label: 'Place in the Render Window', icon: 'plus', quick: true, run: () => startPlace(key), key: 'Dbl-click'},
    {label: 'Open the record', icon: 'record', quick: true, run: () => showRecord(key)},
    {label: 'Copy form ID', icon: 'hash', group: 'Copy', gicon: 'copy', run: () => copyText(key.split(':')[1], 'the form ID')},
    {label: 'Copy editor ID', icon: 'copy', group: 'Copy', run: () => copyText(edid, edid)},
    {label: 'Copy key (file:ID)', icon: 'copy', group: 'Copy', run: () => copyText(key, key)},
  ];
}

// ---------- Cell View ----------
$('cell-world').onchange = () => { S.worldKey = $('cell-world').value; loadCells(); };
$('cell-filter').oninput = drawCells;
async function loadCells(){
  $('cell-list').innerHTML = '<div class="empty-note">Loading…</div>';
  S.cells = await get('/api/cells' + (S.worldKey ? '?world=' + encodeURIComponent(S.worldKey) : ''));
  drawCells();
  if (!$('welcome').classList.contains('gone')) showWelcome(true);    // (its recent places name their editor IDs now)
}
function drawCells(){
  const q = $('cell-filter').value.toLowerCase();
  const rows = S.cells.filter(c => !q || (c.edid + ' ' + c.name + ' ' + (c.x !== undefined ? c.x + ',' + c.y : '')).toLowerCase().includes(q));
  // (a column's header sorts by it, again the other way: CK parity, 3 Dec 2026)
  const cs = S.cellSort;
  if (cs){
    const val = c => cs.c === 'x' || cs.c === 'y' ? (+c[cs.c] || 0) : String(c[cs.c] || '').toLowerCase();
    rows.sort((a, b) => { const x = val(a), y = val(b); if (x === '' || y === '') return (x === '') - (y === ''); return (x < y ? -1 : x > y ? 1 : 0) * cs.d; });
  }
  // (the CK's "Loaded at top": outside, the cells drawn round the camera first, the open one first of all)
  if (localStorage.getItem('skyforge-cells-loaded') === '1' && typeof OUT !== 'undefined' && OUT.world === S.worldKey && OUT.cells){
    const loaded = new Set([...OUT.cells.values()].map(c => c.data && c.data.cell).filter(Boolean));
    const rank = c => c.id === S.openCell ? 0 : loaded.has(c.id) ? 1 : 2;
    rows.sort((a, b) => rank(a) - rank(b));
  }
  rows.splice(4000);
  const ext = !!S.worldKey;
  const th = (c, l) => `<th data-sort="${c}" title="Sort by ${l.toLowerCase()}${cs && cs.c === c ? ' (click again: the other way)' : ''}" class="srt">${l}${cs && cs.c === c ? (cs.d > 0 ? ' ▴' : ' ▾') : ''}</th>`;
  $('cell-list').innerHTML = '<table>' + (ext ? '<colgroup><col style="width:44%"><col><col style="width:44px"><col style="width:44px"></colgroup>' : '<colgroup><col style="width:52%"><col></colgroup>') +
    '<tr>' + th('edid', 'Editor ID') + th('name', 'Name') + (ext ? th('x', 'X') + th('y', 'Y') : '') + '</tr>' + rows.map(c =>
    `<tr class="row${S.openCell === c.id ? ' on' : ''}" data-id="${esc(c.id)}"><td title="${esc(c.edid)}">${esc(c.edid || '(wilderness)')}</td><td title="${esc(c.name)}">${esc(c.name)}</td>` +
    (ext ? `<td class="mono">${c.x}</td><td class="mono">${c.y}</td>` : '') + '</tr>').join('') + '</table>' +
    (!rows.length ? '<div class="empty-note">No cell matches</div>' : '');
  for (const h of $('cell-list').querySelectorAll('th[data-sort]')) h.onclick = () => {
    S.cellSort = S.cellSort && S.cellSort.c === h.dataset.sort ? {c: h.dataset.sort, d: -S.cellSort.d} : {c: h.dataset.sort, d: 1};
    drawCells();
  };
  for (const tr of $('cell-list').querySelectorAll('tr.row')){
    tr.onclick = () => { mark($('cell-list'), tr); showRecord(tr.dataset.id); };
    tr.ondblclick = () => openCellView(tr.dataset.id);
    tr.oncontextmenu = e => {
      e.preventDefault(); mark($('cell-list'), tr);
      const id = tr.dataset.id, edid = tr.cells[0].textContent;
      cmShow(e, [
        {label: 'Open in the Render Window', icon: 'map', quick: true, key: 'Dbl-click', run: () => openCellView(id)},
        {label: 'Open the record', icon: 'record', quick: true, run: () => showRecord(id)},
        {label: 'Copy editor ID', icon: 'copy', group: 'Copy', gicon: 'copy', run: () => copyText(edid, edid)},
        {label: 'Copy the console line (coc)', icon: 'copy', group: 'Copy', run: () => copyText('coc ' + edid, 'coc ' + edid), disabled: edid.startsWith('(')},
        {label: 'Loaded at top', icon: 'order', group: 'View', checked: localStorage.getItem('skyforge-cells-loaded') === '1',
          tip: 'Outside, the cells drawn round the camera first in the list (the Creation Kit\'s Loaded at top)',
          run: () => { localStorage.setItem('skyforge-cells-loaded', localStorage.getItem('skyforge-cells-loaded') === '1' ? '0' : '1'); drawCells(); }},
      ]);
    };
  }
}

// ---------- Render Window ----------
worldInit($('view'));
W.onNote = text => toast(text);
W.onSelect = things => {
  // (the first thing's name and "+N more", as the Creation Kit's status bar)
  const nm = t => t.name || t.base || t.type, st = $('st-sel');
  st.textContent = things.length ? nm(things[0]) + (things.length > 1 ? ' +' + (things.length - 1) + ' more' : '') : '';
  st.title = things.length ? things.length + ' selected' + (things[0].ep ? ' · enable parent ' + things[0].ep + (things[0].epo ? ' (opposite)' : '') : '') : '';
  if (things.length === 1) showRecord(things[0].key, things[0]);
};
W.onOpen = key => { const g = W.byKey.get(key); if (g){ openPanel('record'); showRecord(key, g.userData.thing); } };
W.onContext = (e, key, point) => { S.ctxPoint = point; cmShow(e, viewEntries(key, point)); };
$('view').addEventListener('pointermove', e => { S.mouse = {clientX: e.clientX, clientY: e.clientY}; S.mouseIn = true; });
$('view').addEventListener('pointerleave', () => { S.mouseIn = false; });

// what the Render Window is still drawing, over the view ("Drawing 1,556 of 2,362" and a bar) and in the status bar;
// placing, moving and undoing go on meanwhile (world.js: meshes a few at a time, what was just placed first)
function drawTick(){
  const d = W.drawing || {n: 0, of: 0}, out = typeof OUT !== 'undefined' && OUT.world;
  const things = d.of > d.n, ground = !!(out && OUT.busy > 0), on = things || ground;
  if (on){
    const text = things ? 'Drawing ' + d.n.toLocaleString() + ' of ' + d.of.toLocaleString() : 'Drawing the ground';
    $('drawbar-t').textContent = text;
    $('drawbar-b').style.width = (things ? Math.round(100 * d.n / d.of) : 50) + '%';
    $('st-load').className = ''; $('st-load').textContent = text;
  } else if (S.drawing){
    if (d.of) W.drawing = {n: 0, of: 0};          // (all in: whatever is asked next counts from nothing)
    $('st-load').textContent = out ? OUT.cells.size + ' cells round you' : W.byKey.size.toLocaleString() + ' things';
  }
  $('drawbar').classList.toggle('on', on);
  S.drawing = on;
}
setInterval(drawTick, 150);

function recent(id, name){
  let r = []; try { r = JSON.parse(localStorage.getItem('skyforge-places')) || []; } catch (e) {}
  r = [{id, name}].concat(r.filter(x => x.id !== id)).slice(0, 6);
  localStorage.setItem('skyforge-places', JSON.stringify(r));
}
// opts: {at: {p, facing} where to stand (a door's arrival point), select: a key to select once it's drawn,
// back: false not to keep where the view was for Back (Alt+←)}
async function openCellView(id, opts){
  opts = opts || {};
  // (still reading the game: say so, and open it the moment the game is read, instead of doing nothing)
  if (!S.state || S.state.loading || !S.state.forms){
    S.reopenAfterLoad = id;
    toast('Still reading the game: it opens as soon as that\'s done', 'info', 5000);
    return;
  }
  S.reopenAfterLoad = null;     // (a place opened now wins over a reopen after loading: see outside.js's openCellView)
  if (S.openCell && opts.back !== false && W.cam){
    (S.history = S.history || []).push({id: S.openCell, p: W.cam.position.toArray(), yaw: W.yaw, pitch: W.pitch});
    if (S.history.length > 30) S.history.shift();
  }
  S.openCell = id;
  showWelcome(false);
  $('ov-t').textContent = 'Opening…'; $('ov-s').textContent = '';
  await busy('Opening the place', async () => {
    const c = await get('/api/cell?id=' + encodeURIComponent(id));
    S.openName = c.name || c.edid || '(wilderness)';
    $('ov-t').textContent = S.openName;
    $('ov-s').textContent = (c.name ? c.edid + ' · ' : '') + id + (c.interior ? '' : ' · with the cells round it');
    recent(id, S.openName);
    drawCells();
    const drawn = openCell(c, null, opts.at);      // (drawTick says how far it is)
    if (opts.select) setTimeout(() => { if (W.byKey.has(opts.select)) select([opts.select]); }, 300);
    await drawn;
    if (opts.view){ W.cam.position.fromArray(opts.view.p); W.yaw = opts.view.yaw; W.pitch = opts.view.pitch; }
  });
}
// back to where the view was before the last place was opened (through a door, say)
async function goBack(){
  const h = (S.history || []).pop();
  if (!h){ toast('Nowhere to go back to'); return; }
  await openCellView(h.id, {back: false, view: h});
}

// ---------- editing: each change is one Undo step on the server, then the place is redrawn as it is ----------
async function send(path, body){
  const r = await post(path, body);
  if (r.error){ fail(r.error); const e = new Error(r.error); e.shown = true; throw e; }
  if (r.edits) showEdits(r.edits);
  // (a change can change where a door leads: the cards are read again)
  if (typeof cardsForget === 'function'){ cardsForget(); for (const k of Object.keys(CARD_NOW)) delete CARD_NOW[k]; }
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
function selThingsNow(){ return W.sel.map(g => g.userData.thing); }
async function editSel(label, fn){
  const ts = selThingsNow(); if (!ts.length) return;
  const keys = ts.map(t => t.key);
  await send('/api/edit', {label, changes: ts.map(t => Object.assign({key: t.key}, fn(t)))});
  await refresh(keys);
}
async function removeSelected(){
  const keys = W.sel.map(g => g.userData.thing.key); if (!keys.length) return;
  await send('/api/edit', {label: keys.length > 1 ? 'Delete ' + keys.length : 'Delete', changes: keys.map(key => ({key, removed: true}))});
  select([]); await refresh();
}
async function revertSel(keys){
  keys = keys || W.sel.map(g => g.userData.thing.key);
  const r = await send('/api/revert', {keys}); await refresh(keys.filter(k => !k.startsWith('+')));
  toast(r.reverted ? 'Back as the game has it' : 'Nothing to revert');
}
// Duplicate: in place, or (Preferences › Create refs at drop target, the Creation Kit's option; 4 Dec 2026) on the
// surface under the mouse, laid out as they were, their underside on it
async function duplicateSelected(){
  const ts = selThingsNow(); if (!ts.length || !S.openCell) return;
  let items = ts.map(t => ({base: t.bkey, p: t.p, s: t.s}));
  if (HP.dropTarget && S.mouse && S.mouseIn){
    const at = pointUnder(S.mouse);
    items = clipOf().map(c => ({base: c.base, p: [at.x + c.d[0], at.y + c.d[1], at.z + c.d[2]].concat(c.r).map(v => Math.round(v * 100) / 100), s: c.s}));
  }
  const r = await send('/api/place', {label: 'Duplicate', cell: S.openCell, items});
  await refresh(r.keys);
}
// (the selection as copies keep it: each one's offset from the middle, height over the selection's underside: its drawn
// bottom, not the lowest origin, so a pasted thing whose origin is at its middle doesn't sink into the floor)
function clipOf(){
  const ts = selThingsNow();
  const c = [0, 1, 2].map(i => ts.reduce((a, t) => a + t.p[i], 0) / ts.length);
  let lowZ = Infinity;
  for (const g of W.sel){
    const b = new T.Box3().setFromObject(g);
    lowZ = Math.min(lowZ, b.isEmpty() ? g.userData.thing.p[2] : b.min.z);
  }
  if (!isFinite(lowZ)) lowZ = Math.min(...ts.map(t => t.p[2]));
  return ts.map(t => ({base: t.bkey, d: [t.p[0] - c[0], t.p[1] - c[1], t.p[2] - lowZ], r: t.p.slice(3), s: t.s, at: t.p.slice()}));
}
function copySel(){
  const ts = selThingsNow(); if (!ts.length) return;
  S.clip = clipOf();
  toast('Copied ' + ts.length + (ts.length > 1 ? ' things' : ' thing'));
}
// Cut (Ctrl+X) and Paste in Place (Ctrl+Shift+V), as the Creation Kit's Edit menu has them (the CK audit, 2 Dec 2026):
// Cut copies and deletes (one Undo); Paste in Place puts the copies exactly where the originals stood, in the open
// cell (from another interior: the same spot in this one)
async function cutSel(){
  if (!W.sel.length) return;
  copySel();
  const n = W.sel.length;
  await removeSelected();
  toast('Cut ' + n + (n > 1 ? ' things' : ' thing') + ': Ctrl+V pastes at the mouse, Ctrl+Shift+V where they were');
}
async function pasteInPlace(){
  if (!S.clip || !S.openCell) return;
  const items = S.clip.map(c => ({base: c.base, p: (c.at || [0, 0, 0].concat(c.r)).map(v => Math.round(v * 100) / 100), s: c.s}));
  const r = await send('/api/place', {label: 'Paste in place', cell: S.openCell, items});
  await refresh(r.keys);
}
async function pasteHere(e){
  if (!S.clip || !S.openCell) return;
  const at = pointUnder(e || S.mouse);
  const items = S.clip.map(c => ({base: c.base, p: [at.x + c.d[0], at.y + c.d[1], at.z + c.d[2]].concat(c.r).map(v => Math.round(v * 100) / 100), s: c.s}));
  const r = await send('/api/place', {label: 'Paste', cell: S.openCell, items});
  await refresh(r.keys);
}
async function dropSelected(){
  if (!W.sel.length) return;
  landSelected(); commitSelected('Drop');
}
async function placeBase(base, p, s){
  if (!S.openCell){ toast('Open a place first: double-click it in the Cell View'); return; }
  const r = await send('/api/place', {label: 'Place', cell: S.openCell, items: [{base, p, s: s || 1}]});
  await refresh(r.keys);
  if (r.keys && r.keys.length === 1) await placeLineUp(r.keys[0]);
}
// (a building piece placed or dropped lines up with the pieces round it as a drag does, in the same Undo step: dropped
// where the mouse touched, a floor tile landed on the edge of the one beside it, a step up with a gap (a tester's
// floor, 7 Dec 2026). Kit pieces only (a STAT at least a kit step across): clutter stays where it was put)
async function placeLineUp(key){
  const g = W.byKey.get(key);
  if (!W.snapPieces || !g || g.userData.thing.type !== 'STAT') return;
  const box = new T.Box3().setFromObject(g), size = box.getSize(new T.Vector3());
  if (box.isEmpty() || Math.max(size.x, size.y) < KIT_STEP) return;
  const keepSel = W.sel, keepMode = W.mode;
  W.sel = [g]; W.mode = 'translate';
  let o;
  try { snapPrepare(); o = W.snapBoxes && W.snapBoxes.length ? snapOffset(box) : null; }
  finally { W.sel = keepSel; W.mode = keepMode; W.snapBoxes = null; W.snapKin = null; }
  if (!o || (o.x === null && o.y === null && o.z === null)) return;
  const t = g.userData.thing, p = t.p.slice();
  p[0] += o.x || 0; p[1] += o.y || 0; p[2] += o.z || 0;
  await send('/api/edit', {label: 'Place', changes: [{key, p: p.map(v => Math.round(v * 100) / 100)}], merge_into: 'Place'});
  await refresh([key]);
}
// placing from the Object Window: the thing follows the mouse until clicked down (wheel turns it, Esc stops)
async function startPlace(key){
  if (!S.openCell){ toast('Open a place first: double-click it in the Cell View'); return; }
  const r = await get('/api/record?key=' + encodeURIComponent(key));
  if (!r.placeable){ toast((r.edid || key) + ' isn\'t something that stands in the world'); return; }
  startPlacing({key: r.key, bkey: r.key, model: r.model, type: r.type, actor: r.type === 'NPC_'});
  $('placebar').innerHTML = `${icon('plus')}<span>Placing <b>${esc(r.edid || key)}</b>: click where it goes · wheel turns · Esc stops</span>` +
    `<label title="Keep it in hand to place many"><input type="checkbox" id="pb-stamp" ${HP.stamp ? 'checked' : ''}> Stamp</label>` +
    `<label title="Each one turned a new way"><input type="checkbox" id="pb-turn" ${HP.stampTurn ? 'checked' : ''}> Random turn</label>`;
  $('placebar').classList.add('on');
  $('pb-stamp').onchange = e => { HP.stamp = e.target.checked; hpSave(); };
  $('pb-turn').onchange = e => { HP.stampTurn = e.target.checked; hpSave(); };
}
W.onPlace = (item, p, s) => {
  if (!item){ $('placebar').classList.remove('on'); return; }
  // (stamping: it stays in hand, turned a new way each time when Random turn is on, until Esc)
  if (typeof HP !== 'undefined' && HP.stamp){
    placeBase(item.bkey, p, s);
    if (HP.stampTurn){ W.place.yaw = Math.random() * Math.PI * 2; placeShape(); }
    return;
  }
  $('placebar').classList.remove('on'); stopPlacing(); placeBase(item.bkey, p, s);
};
W.onDropItem = (key, e) => {
  const h = hitThing(e);
  if (!h){ toast('Drop it onto something in the view: it lands where it touches'); return; }
  placeBase(key, [h.point.x, h.point.y, h.point.z, 0, 0, 0].map(v => Math.round(v * 100) / 100));
};
async function undoRedo(which){
  const r = await send('/api/' + which, {});
  toast(r.did ? (which === 'undo' ? 'Undid: ' : 'Redid: ') + r.did : 'Nothing to ' + which);
  const keep = W.sel.map(g => g.userData.thing.key);
  await refresh(keep);
  // (a character's record changed: its face and hair drawn as they now are)
  if (typeof redrawActors === 'function') for (const k of r.records || []) redrawActors(k);
  // (what was selected is gone (a placing undone): the Record panel no longer shows it, so nothing can be edited
  // there that isn't there (the audit's M3))
  const gone = keep.filter(k => !W.byKey.has(k));
  if (gone.length && !W.sel.length){
    if (!S.recordShown || gone.includes(S.recordShown)){
      S.recordShown = null;
      $('rec-body').innerHTML = '<div class="empty-note">Select something in the Render Window, or a record in the Object Window</div>';
    }
  }
  if (W.sel.length === 1) showRecord(W.sel[0].userData.thing.key, W.sel[0].userData.thing);
  // (a record shown in plain fields, not a selected thing: shown again as it now is)
  else if (S.recordShown && $('rc-plain')) showRecord(S.recordShown);
  // (a new record made or deleted: the Object Window shows it, or no longer does)
  if (/^(New|Delete) /.test(r.did || '') && typeof objectsChanged === 'function') objectsChanged();
}
function showEdits(e){
  if (!e) return;
  S.edits = e;
  // ("<plugin> · Skyforge", * while unsaved: the launcher finds its window by the ending, packaging/appwindow.cs)
  const act = S.state && (S.state.active || S.state.new_name);
  document.title = act || e.dirty ? (e.dirty ? '* ' : '') + (act || 'New plugin') + ' · Skyforge' : 'Skyforge';
  $('unsaved').classList.toggle('on', !!e.dirty);
  $('unsaved').textContent = e.dirty ? '● unsaved' : '';
  $('st-edits').textContent = e.dirty ? e.changed + ' changed · ' + e.new + ' new' : '';
  $('t-undo').disabled = !e.undo; $('t-undo').title = e.undo ? 'Undo ' + e.undo + ' (Ctrl+Z)' : 'Nothing to undo';
  $('t-redo').disabled = !e.redo; $('t-redo').title = e.redo ? 'Redo ' + e.redo + ' (Ctrl+Y)' : 'Nothing to redo';
  const g = e.group;
  $('t-group').classList.toggle('on', !!g);
  $('t-group').title = g ? 'Group on since ' + g.since + ': ' + g.n + (g.n === 1 ? ' change' : ' changes') + ' so far. Click to end it: they become one Undo'
    : 'Group: every change from now until it’s switched off becomes one Undo';
}

// ---------- Group (as Morrowind Workshop's, the owner, 2 Dec 2026): a run of changes made one Undo ----------
// While it's on, each change is still its own step (Undo works inside it); switched off, what was done meanwhile is one.
async function groupToggle(){
  const on = !(S.edits && S.edits.group);
  const r = await post('/api/group', {on});
  if (r.error) return fail(r.error);
  showEdits(r.edits);
  if (on) toast('Group on: what you do now becomes one Undo when you switch it off');
  else toast(r.did ? 'Grouped: ' + r.did : 'Group off: nothing was changed meanwhile');
}

// ---------- the right-click menu in the Render Window ----------
function viewEntries(key, point){
  const E = [];
  const g = key && W.byKey.get(key);
  if (g && !W.sel.includes(g)) select([key]);
  const ts = selThingsNow(), one = ts.length === 1 ? ts[0] : null, any = ts.length > 0;
  if (any){
    E.push({label: 'Open the record', icon: 'record', quick: true, run: () => { openPanel('record'); showRecord(one ? one.key : ts[0].key, one || ts[0]); }, disabled: !one});
    E.push({label: 'Focus', icon: 'focus', quick: true, key: 'F', run: () => focusSel()});
    E.push({label: 'Duplicate', icon: 'dup', group: 'Edit', gicon: 'dup', key: 'Ctrl+D', run: duplicateSelected});
    E.push({label: 'Delete', icon: 'trash', group: 'Edit', key: 'Del', danger: true, run: removeSelected});
    E.push({label: 'Copy', icon: 'copy', group: 'Edit', key: 'Ctrl+C', run: copySel});
    E.push({label: 'Revert to the game', icon: 'revert', group: 'Edit', run: () => revertSel(), disabled: !ts.some(t => t.state)});
    E.push({label: 'Drop to what\'s below', icon: 'ground', group: 'Transform', gicon: 'move', key: 'End', run: dropSelected});
    E.push({label: 'Turn 90°', icon: 'turn', group: 'Transform', run: () => editSel('Turn 90°', t => ({p: t.p.slice(0, 5).concat([t.p[5] + Math.PI / 2])}))});
    E.push({label: 'Turn a random amount', icon: 'turn', group: 'Transform', run: () => editSel('Random turn', t => ({p: t.p.slice(0, 5).concat([Math.random() * Math.PI * 2])}))});
    E.push({label: 'Stand upright', icon: 'rotate', group: 'Transform', run: () => editSel('Upright', t => ({p: t.p.slice(0, 3).concat([0, 0, t.p[5]])}))});
    E.push({label: 'Reset scale', icon: 'scale', group: 'Transform', run: () => editSel('Reset scale', () => ({s: 1}))});
    E.push({label: 'Select all like this', icon: 'cube', group: 'Select', gicon: 'cube', run: () => {
      const b = new Set(ts.map(t => t.bkey)); select([...W.byKey.values()].filter(x => b.has(x.userData.thing.bkey) && thingVisible(x.userData.thing)).map(x => x.userData.thing.key));
    }});
    E.push({label: 'Select none', icon: 'x', group: 'Select', key: 'Esc', run: () => select([])});
    E.push({label: 'Hide', icon: 'eyeoff', group: 'View', gicon: 'eye', key: 'H', run: () => { hideKeys(ts.map(t => t.key)); select([]); }});
    E.push({label: 'Hide all like this', icon: 'eyeoff', group: 'View', run: () => {
      const b = new Set(ts.map(t => t.bkey)); hideKeys([...W.byKey.values()].filter(x => b.has(x.userData.thing.bkey)).map(x => x.userData.thing.key)); select([]);
    }});
    if (one){
      E.push({label: 'Open its base', icon: 'cube', group: 'Record', gicon: 'record', run: () => { openPanel('record'); showRecord(one.bkey); }});
      E.push({label: 'Place another like it', icon: 'plus', group: 'Place', gicon: 'plus', run: () => startPlace(one.bkey)});
      E.push({label: 'Copy base editor ID', icon: 'copy', group: 'Copy', gicon: 'copy', run: () => copyText(one.base, one.base)});
      E.push({label: 'Copy reference form ID', icon: 'hash', group: 'Copy', run: () => copyText(one.key.split(':')[1] || one.key, 'the form ID')});
    }
  }
  if (S.clip) E.push({label: 'Paste here', icon: 'paste', quick: !any, group: any ? 'Edit' : undefined, key: 'Ctrl+V', run: () => pasteHere(S.mouse)});
  if (S.clip) E.push({label: 'Paste in place', icon: 'paste', group: 'Edit', key: 'Ctrl+Shift+V', run: pasteInPlace,
    hint: 'Where the copied things stood, exactly'});
  if (any) E.push({label: 'Cut', icon: 'copy', group: 'Edit', key: 'Ctrl+X', run: cutSel});
  if (S.edits && S.edits.undo) E.push({label: 'Undo ' + S.edits.undo, icon: 'undo', group: 'Edit', gicon: 'undo', key: 'Ctrl+Z', run: () => undoRedo('undo')});
  if (S.edits && S.edits.redo) E.push({label: 'Redo ' + S.edits.redo, icon: 'redo', group: 'Edit', key: 'Ctrl+Y', run: () => undoRedo('redo')});
  E.push({label: 'Group changes', icon: 'group', group: 'Edit', checked: !!(S.edits && S.edits.group), run: groupToggle,
    hint: 'Every change from now until it’s switched off becomes one Undo'});
  E.push({label: 'Show hidden things', icon: 'eye', group: 'View', gicon: 'eye', key: 'Shift+H', run: showHidden});
  E.push({label: 'Markers', icon: 'marker', group: 'View', checked: W.show.markers, run: () => toggleShow('markers')});
  E.push({label: 'Deleted references', icon: 'ghost', group: 'View', checked: !!W.show.removed, run: () => toggleShow('removed')});
  E.push({label: 'Full view', icon: 'full', group: 'View', key: 'F11', run: () => fullView()});
  return E;
}

// ---------- toolbar ----------
for (const b of document.querySelectorAll('#toolbar [data-mode]')) b.onclick = () => tool(b.dataset.mode);
function tool(m){ setMode(m); for (const b of document.querySelectorAll('#toolbar [data-mode]')) b.classList.toggle('on', b.dataset.mode === m); }
const SNAPS = Object.assign({grid: false, angle: false, gstep: 64, astep: 45, pieces: true, scale: false, sstep: 0.1}, JSON.parse(localStorage.getItem('skyforge-snap') || '{}'));
function SNAPS_TURN(){ return SNAPS.angle ? SNAPS.astep : 15; }
function snapToggles(){
  setSnap(SNAPS.grid ? SNAPS.gstep : 0, SNAPS.angle ? SNAPS.astep : 0);
  $('t-grid').classList.toggle('on', SNAPS.grid); $('t-angle').classList.toggle('on', SNAPS.angle);
  W.snapPieces = SNAPS.pieces; $('t-pieces').classList.toggle('on', SNAPS.pieces);
  snapStepList('t-grid-step', [8, 16, 32, 64, 128, 256], SNAPS.gmine, SNAPS.grid ? SNAPS.gstep : 'off');
  snapStepList('t-angle-step', [5, 15, 45, 90], SNAPS.amine, SNAPS.angle ? SNAPS.astep : 'off');
  localStorage.setItem('skyforge-snap', JSON.stringify(SNAPS));
}
// (a step list: None (snapping off), the usual steps, your own (Other…, remembered), Other…: a tester, 30 Nov 2026,
// "is it possible to make it customizable instead?", and the owner: "there should be a None there at least")
function snapStepList(id, usual, mine, value){
  const sel = $(id);
  const steps = [...new Set([...usual, ...(mine || [])].map(Number))].sort((a, b) => a - b);
  sel.innerHTML = '<option value="off">None</option>' + steps.map(v => `<option value="${v}">${v}</option>`).join('') + '<option value="other">Other…</option>';
  sel.value = String(value);
}
async function snapStepOther(which){
  const grid = which === 'grid';
  const v = await askText(grid ? 'Grid step' : 'Turn step', grid ? 'Units (1 to 4096)' : 'Degrees (0.1 to 180)', String(grid ? SNAPS.gstep : SNAPS.astep));
  const n = Math.round(parseFloat(String(v || '').replace(',', '.')) * 10) / 10;
  if (!v || !(n >= (grid ? 1 : 0.1) && n <= (grid ? 4096 : 180))){ if (v) toast(grid ? 'A grid step is 1 to 4096 units' : 'A turn step is 0.1 to 180 degrees'); snapToggles(); return; }
  const key = grid ? 'gmine' : 'amine';
  SNAPS[key] = [...new Set([...(SNAPS[key] || []), n])].slice(-6);
  if (grid){ SNAPS.gstep = n; SNAPS.grid = true; } else { SNAPS.astep = n; SNAPS.angle = true; }
  snapToggles();
}
$('t-grid').onclick = () => { SNAPS.grid = !SNAPS.grid; snapToggles(); };
$('t-pieces').onclick = () => { SNAPS.pieces = !SNAPS.pieces; snapToggles(); toast(SNAPS.pieces ? 'Building pieces line up with their neighbours' : 'Pieces move freely'); };
$('t-angle').onclick = () => { SNAPS.angle = !SNAPS.angle; snapToggles(); };
$('t-grid-step').onchange = () => {
  const v = $('t-grid-step').value;
  if (v === 'other') return snapStepOther('grid');
  if (v === 'off') SNAPS.grid = false; else { SNAPS.gstep = +v; SNAPS.grid = true; }
  snapToggles();
};
$('t-angle-step').onchange = () => {
  const v = $('t-angle-step').value;
  if (v === 'other') return snapStepOther('angle');
  if (v === 'off') SNAPS.angle = false; else { SNAPS.astep = +v; SNAPS.angle = true; }
  snapToggles();
};
snapToggles();
$('t-drop').onclick = dropSelected;
$('t-undo').onclick = () => undoRedo('undo');
$('t-redo').onclick = () => undoRedo('redo');
$('t-group').onclick = groupToggle;
$('t-dup').onclick = duplicateSelected;
$('t-del').onclick = removeSelected;
function toggleShow(what){ setShow(what, !W.show[what]); syncToggles(); }
function toggleLight(){ setGameLight(!W.gameLight); syncToggles(); }
function syncToggles(){
  $('t-markers').classList.toggle('on', !!W.show.markers);
  $('t-removed').classList.toggle('on', !!W.show.removed);
  $('t-light').classList.toggle('on', !!W.gameLight);
  $('t-full').classList.toggle('on', DOCK.layout.left.hidden && DOCK.layout.right.hidden);
}
$('t-markers').onclick = () => toggleShow('markers');
$('t-removed').onclick = () => toggleShow('removed');
$('t-light').onclick = toggleLight;
$('t-full').onclick = () => fullView();
function onLayout(){ syncToggles(); }

// ---------- keys ----------
addEventListener('keydown', e => {
  if (typing(e) || $('data-modal').classList.contains('open') || document.querySelector('.dlg-back') || CM.el) return;
  const k = e.key.toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
  // (Ctrl+Alt is never one of these: Ctrl+Alt+S is Save work in progress, and once also ran Save, writing the plugin;
  // AltGr on many keyboards is Ctrl+Alt too)
  if (ctrl && e.altKey) return;
  const run = fn => { e.preventDefault(); const p = fn(); if (p && p.catch) p.catch(fail); };
  if (ctrl && e.shiftKey && k === 's') run(saveAs);
  else if (ctrl && k === 's') run(save);
  else if (ctrl && !e.shiftKey && k === 'o') run(openData);
  else if (ctrl && !e.shiftKey && k === 'k') run(gotoPlace);
  else if (ctrl && k === 'z' && !e.shiftKey) run(() => undoRedo('undo'));
  else if (ctrl && (k === 'y' || (k === 'z' && e.shiftKey))) run(() => undoRedo('redo'));
  else if (ctrl && !e.shiftKey && k === 'd') run(duplicateSelected);
  else if (ctrl && !e.shiftKey && k === 'c') run(copySel);
  else if (ctrl && k === 'v' && e.shiftKey) run(pasteInPlace);
  else if (ctrl && k === 'v') run(() => pasteHere(S.mouse));
  else if (ctrl && !e.shiftKey && k === 'x') run(cutSel);
  else if (ctrl && !e.shiftKey && k === 'a') run(() => select([...W.byKey.keys()].filter(x => thingVisible(W.byKey.get(x).userData.thing))));
  else if (e.key === 'Delete') run(removeSelected);
  else if (e.key === 'End') run(dropSelected);
  else if (e.key === 'F11') run(() => fullView());
  else if (e.key === 'F1') run(keysHelp);
  else if (e.shiftKey && k === 'f'){ e.preventDefault(); cmFavourites(S.mouse || {clientX: innerWidth / 2, clientY: innerHeight / 2}, viewEntries(null, null)); }
  else if (!ctrl && k === 'f') focusSel();
  else if (!ctrl && k === 'h'){ if (e.shiftKey) showHidden(); else if (W.sel.length){ hideKeys(W.sel.map(g => g.userData.thing.key)); select([]); } }
  else if (!ctrl && k === 'm' && !moveKey(e)) toggleShow('markers');
  else if (!ctrl && ['1', '2', '3'].includes(k)) tool(['translate', 'rotate', 'scale'][+k - 1]);
  else if (e.key === 'Escape'){ if (W.placing){ stopPlacing(); $('placebar').classList.remove('on'); } else select([]); }
});
addEventListener('beforeunload', e => { if (S.edits && S.edits.dirty){ e.preventDefault(); e.returnValue = ''; } });

// ---------- camera readout ----------
setInterval(() => {
  if (!W.cam || !S.openCell) return;
  const p = W.cam.position;
  $('st-cam').textContent = `${Math.round(p.x)}, ${Math.round(p.y)}, ${Math.round(p.z)}` + (S.worldKey || p.x > 4096 || p.x < -4096 ? `  ·  cell ${Math.floor(p.x / 4096)}, ${Math.floor(p.y / 4096)}` : '');
}, 300);

// ---------- the record panel ----------
const deg = r => Math.round(r * 180 / Math.PI * 100) / 100;
async function showRecord(key, thing){
  const body = $('rec-body');
  if (key.startsWith('+C')){
    const c = (S.cells || []).find(x => x.id === key) || {};
    body.innerHTML = `<div class="rc-head"><span class="badge">CELL</span><div><div class="rc-t">${esc(c.name || c.edid || key)}</div>` +
      `<div class="rc-s">${esc(c.edid || '')} · yours, not saved yet</div></div></div><p class="note">A place of your own: Save writes it into your plugin. Right-click it in the Cell View to rename or delete it.</p>`;
    return;
  }
  // (a placed thing's '+' key; a new record's is '+R…' and is a record like any other)
  const placedNew = key.startsWith('+') && !key.startsWith('+R');
  if (placedNew && !thing){ const g = W.byKey.get(key); thing = g && g.userData.thing; }
  try {
    // (a thing placed since the last Save has no record of its own yet: its base, with its place)
    const r = await get('/api/record?key=' + encodeURIComponent(placedNew && thing ? thing.bkey : key));
    if (placedNew){ r.key = key; r.type = (r.type === 'NPC_' ? 'ACHR' : 'REFR'); r.plugin = 'new, not saved yet'; }
    const name = r.name ? esc(r.name) : '';
    let html = `<div class="rc-head"><span class="badge">${esc(r.type)}</span><div><div class="rc-t">${esc(r.edid || name || r.key)}</div>` +
      `<div class="rc-s">${name && r.edid ? name + ' · ' : ''}<span class="mono" data-copy="${esc(r.key)}" title="Copy">${esc(r.key)}</span> · ${esc(r.plugin)}</div></div></div>`;
    html += '<div class="rc-acts">';
    if (thing && thing.bkey && thing.bkey !== key) html += `<button id="rc-base">${icon('cube')}Base: ${esc(thing.base || thing.bkey)}</button>`;
    if (r.placeable) html += `<button id="rc-place">${icon('plus')}Place</button>`;
    if (thing && thing.state) html += `<button id="rc-revert">${icon('revert')}Revert</button>`;
    html += '</div>';
    if (thing && thing.p){
      const t = thing;
      // (rows X, Y, Z with Place and Turn side by side: three columns of fields left ~60 px for a coordinate, and
      // outside they run to -18888.07 (the audit's M4: cut off))
      html += `<div class="card"><h5>${icon('move')}Position${t.state ? ' · ' + esc(t.state) : ''}</h5><div class="cb xform">` +
        `<span></span><span>Place</span><span>Turn °</span>` +
        [0, 1, 2].map(i => `<span>${'XYZ'[i]}</span><input data-i="${i}" value="${Math.round(t.p[i] * 100) / 100}" title="Where it stands along ${'XYZ'[i]} (${['east', 'north', 'up'][i]}), in game units. Type a number, or the arrows / ↑↓ (Shift ×10, Ctrl ×0.1). The CK's Reference window, Position.">` +
          `<input data-i="${i + 3}" value="${deg(t.p[i + 3])}" title="How far it's turned about ${'XYZ'[i]}, in degrees (${['tilt forward / back', 'tilt sideways', 'which way it faces'][i]}). The CK's Reference window, Rotation.">`).join('') +
        `<span>Scale</span><input data-i="s" value="${Math.round((t.s || 1) * 1000) / 1000}" title="Its size: 1 as made, 0.01 to 10. The CK's Reference window, Scale."><span></span></div></div>`;
    }
    if (r.plain && !placedNew) html += '<div id="rc-plain"></div>';
    html += `<details class="card"${r.plain ? '' : ' open'}><summary><h5>${r.plain ? 'Raw fields' : 'Fields'}</h5></summary><div class="cb"><dl class="fields">` +
      r.fields.map(f => `<dt>${esc(f.tag)}</dt><dd class="selectable">${esc(f.value)}</dd>`).join('') + '</dl></div></details>';
    body.innerHTML = html;
    S.recordShown = r.plain && !thing ? key : null;
    if (r.plain && $('rc-plain') && typeof recordPlain === 'function') recordPlain($('rc-plain'), r);
    for (const el of body.querySelectorAll('[data-copy]')) el.onclick = () => copyText(el.dataset.copy, el.dataset.copy);
    if ($('rc-base')) $('rc-base').onclick = () => showRecord(thing.bkey);
    if ($('rc-place')) $('rc-place').onclick = () => startPlace(r.key);
    if ($('rc-revert')) $('rc-revert').onclick = () => revertSel([thing.key]);
    for (const inp of body.querySelectorAll('.xform input')){
      inp.onkeydown = e => { if (e.key === 'Enter') inp.blur(); if (e.key === 'Escape'){ inp.value = inp.defaultValue; inp.blur(); } };
      inp.onchange = async () => {
        const v = parseFloat(inp.value); if (isNaN(v)) { inp.value = inp.defaultValue; return; }
        const i = inp.dataset.i;
        // (the whole card's values: steps on another field still waiting go in with this one, never undone by it)
        const {p, s} = xformValues(inp.closest('.xform'));
        if (i === 's'){ await send('/api/edit', {label: 'Scale', changes: [{key: thing.key, s: Math.max(0.01, Math.min(10, s)), p}]}); }
        else await send('/api/edit', {label: +i >= 3 ? 'Turn' : 'Move', changes: [{key: thing.key, p, s: thing.s || 1}]});
        await refresh([thing.key]);
      };
      // (▲▼ and ↑/↓: Place 1 unit, Turn 1°, Scale 0.01; each step shown at once, the run sent as one Undo)
      const i = inp.dataset.i;
      stepper(inp, i === 's' ? {step: 0.01, digits: 3, min: 0.01, max: 10, live: xformLive} : {step: 1, digits: 2, live: xformLive});
    }
    function xformValues(card){
      const p = thing.p.slice(); let s = thing.s || 1;
      for (const el of card.querySelectorAll('input')){
        // (only fields changed from what was shown: the rest keep their exact values, not the rounded ones)
        const v = parseFloat(el.value); if (isNaN(v) || el.value === el.defaultValue) continue;
        if (el.dataset.i === 's') s = v; else p[+el.dataset.i] = +el.dataset.i >= 3 ? v * Math.PI / 180 : v;
      }
      return {p, s};
    }
    function xformLive(){
      const g = W.byKey.get(thing.key), card = body.querySelector('.xform'); if (!g || !card) return;
      setTransform(g, xformValues(card));
      if (typeof refreshSel === 'function') refreshSel();
    }
  } catch (e) { body.innerHTML = '<div class="empty-note">' + esc(e.message) + '</div>'; }
}

// ---------- Save, Save As ----------
// where a new plugin goes at its first Save: Skyrim's Data folder, or through MO2 a mod folder of its own (server
// _save_dir), switched on in the profile
function viaMO2(){ return !!(S.state && S.state.mo2); }
// (with extra data folders, File › Data › Data folders: where new plugins go, Data unless a folder is marked)
function viaFolders(){ return S.state && S.state.folders; }
function newGoes(){
  const f = viaFolders();
  if (f) return 'into ' + (!f.write || f.write === 'Data folder' ? 'Skyrim\'s Data folder' : 'the folder ' + f.write + ' (one of your extra data folders)');
  return viaMO2() ? 'into a mod of its own in MO2, switched on in ' + S.state.mo2 : 'into Skyrim\'s Data folder';
}
function saveGoes(){
  const f = viaFolders();
  if (f) return !f.write || f.write === 'Data folder' ? 'into Data' : 'into ' + f.write;
  return viaMO2() ? 'as a mod of its own in MO2' : 'into Data';
}
async function save(){
  // (a new plugin can be saved empty: it's then in Data, or its MO2 mod, ready to tick, as MWWS's new mod is)
  if ((!S.edits || !S.edits.dirty) && !(S.state && S.state.new_name)){ toast('Nothing to save'); return; }
  let body = {};
  if (!S.state.active && !S.state.new_name){
    const name = await askText('Save into a new plugin', viaFolders() ? 'Name (saved ' + saveGoes() + ')' : viaMO2() ? 'Name (a mod of its own in MO2)' : 'Name (in the game\'s Data folder)', 'MyMod.esp',
      'End it in .esl for a light plugin. ' + (viaFolders() ? 'Play here brings your extra folders into the game with it.' : viaMO2() ? 'MO2\'s profile ' + S.state.mo2 + ' gets it switched on.' : 'Tick it in your mod manager to play with it.'));
    if (!name) return;
    body = {name};
  }
  await busy('Saving', async () => {
    const was = S.state && S.state.active;
    const r = await post('/api/save', body);
    if (r.error){ fail('Not saved: ' + r.error); return; }
    S.lastSave = r;
    if (typeof groupsRemap === 'function') groupsRemap(was, r.active, r.things || {});
    if (S.recordShown && r.things && r.things[S.recordShown]) S.recordShown = r.things[S.recordShown];   // (a thing placed before Save has its saved key now)
    forgetFaces(r.faces);
    toast('Saved ' + r.active + ': ' + r.changed + ' changed, ' + r.new + ' new' + (r.facegen ? ', ' + r.facegen + (r.facegen === 1 ? ' face' : ' faces') + ' made' : '') +
      (r.backup ? '. The previous copy is in backups' : '') +
      (r.mo2 ? `. In MO2 it's the mod "${r.mo2.mod}", switched on in ${r.mo2.profile}` : ''), 'ok', r.mo2 ? 9000 : 4000);
    if (r.warnings && r.warnings.length){ if (((r.overridden && r.overridden.length) || r.gaps) && typeof overrideToast === 'function') overrideToast(r); else toast(r.warnings.join(' '), 'warn', 9000); }
    S.reopenAfterLoad = S.openCell;
  });
}
// ---------- File › New plugin (as MWWS's "Start a mod") ----------
// Named first; whatever's loaded stays loaded (the old active file too, to build on); the first Save writes it into
// Data under that name. Unsaved edits are asked about first.
// the name and kind of a new plugin: {name: 'MyMod.esp', light} or null
async function askNewPlugin(builds){
  const box = document.createElement('div');
  box.innerHTML = `<label class="fld"><span>Name</span><input class="dlg-in np-name" value="MyMod" spellcheck="false"></label>` +
    `<div class="np-kind"><label><input type="radio" name="np-k" value="esp" checked> <b>Regular</b> <span class="note">(.esp) any size</span></label>` +
    `<label><input type="radio" name="np-k" value="esl"> <b>Light</b> <span class="note">(.esl) doesn't use up one of the 254 plugin slots; up to about 4,000 new records</span></label>` +
    // (a tester, 7 Dec 2026: "add .esp tagged as esl (ESP-FE)": light, but an .esp, so it stays where the load order
    // puts it instead of loading with the masters, as most light mods are shipped)
    `<label><input type="radio" name="np-k" value="espfe"> <b>Light .esp</b> <span class="note">(ESP-FE) light like an .esl, but loads in the plugin order like an .esp</span></label></div>` +
    `<p class="note">${builds ? esc(builds) + ' ' : ''}Nothing is written until you Save (Ctrl+S): then it goes ${esc(newGoes())}.</p>`;
  // (the name chosen as the box opens, so typing replaces it: a tester typed "Mod" after the "MyMod" already there and
  // got MyModMod.esp, then wondered at meshes\MyModMod\ in an imported model's path, 3 Dec 2026)
  setTimeout(() => { const i = box.querySelector('.np-name'); if (i && i.isConnected){ i.focus(); i.select(); } }, 30);
  const got = await dialog({title: 'New plugin', body: box, width: 520, buttons: [['Cancel', null],
    ['Make it', b => ({name: b.querySelector('.np-name').value.trim(), kind: b.querySelector('[name=np-k]:checked').value}), true]]});
  if (!got || !got.name) return null;
  got.light = got.kind !== 'esp';
  got.name = got.name.replace(/\.es[mpl]$/i, '') + (got.kind === 'esl' ? '.esl' : '.esp');
  delete got.kind;
  return got;
}
async function newPlugin(){
  if (!S.state || !S.state.forms) return toast('Wait until the game has loaded');
  const got = await askNewPlugin(S.state.active ? `It builds on what's loaded now, ${S.state.active} included (File › Data chooses other masters).`
                                                : 'Its masters are what\'s loaded now (File › Data chooses others).');
  if (!got) return;
  let r = await post('/api/newplugin', got);
  if (r.error === 'unsaved'){
    const what = await dialog({title: 'Unsaved changes', body: `<p>${esc(S.state.active || 'Your work')} has unsaved changes.</p>`,
      buttons: [['Cancel', null], ['Throw them away', 'discard'], ['Save first', 'save', true]]});
    if (!what) return;
    if (what === 'save'){ await save(); return toast('Saved. Choose File › New plugin again to start the new one'); }
    r = await post('/api/newplugin', Object.assign(got, {discard: true}));
  }
  if (r.error) return fail(r.error);
  S.state.new_name = r.name;
  S.state.active = null;
  $('active').innerHTML = activeHtml(S.state);
  toast(`New plugin ${r.name}: Save (Ctrl+S) writes it ${saveGoes()}`, 'ok', 6000);
}
function activeHtml(s){
  return s.active ? 'Active file: <b>' + esc(s.active) + '</b>'
    : s.new_name ? 'Active file: <b>' + esc(s.new_name) + '</b> <em class="act-new" title="' +
      (s.folders ? 'Not saved yet: Save writes it ' + saveGoes() : s.mo2 ? 'Not saved yet: Save makes it a mod of its own in MO2' : 'Not in Data yet: Save writes it there') + '">new</em>'
    : 'Active file: <b>none</b>';
}
// (Save made these characters' heads anew: their FaceGen files keep the same paths, so the Render Window drew the old
// heads it had in memory until a Refresh: the owner, 5 Dec 2026, "it clearly didn't save his face". Forgotten here,
// with a new token on mesh and texture requests, so they're drawn from the new files when the place opens again.)
function forgetFaces(keys){
  if (!keys || !keys.length || typeof W === 'undefined') return;
  W.fresh = Date.now().toString(36);
  for (const k of Object.keys(W.models || {})) if (/facegendata/i.test(k)) delete W.models[k];
  for (const k of Object.keys(W.tex || {})) if (/facegendata/i.test(k)) delete W.tex[k];
  // (the place reopens after the load keeping what's drawn, so those characters are drawn anew once it has: afterLoad)
  S.facesSaved = keys.slice();
}
function redrawSavedFaces(){
  const keys = S.facesSaved; S.facesSaved = null;
  if (keys && typeof redrawActors === 'function') for (const k of keys) redrawActors(k);
}
async function saveAs(){
  const base = (S.state.active || 'MyMod.esp').replace(/(\.es[pl])$/i, ' copy$1');
  const name = await askText('Save As', 'New plugin name', base, S.state.active ? S.state.active + ' stays as it was; the new file has it and your edits, and becomes the active file.' : 'End it in .esl for a light plugin.');
  if (!name) return;
  await busy('Saving', async () => {
    const was = S.state && S.state.active;
    const r = await post('/api/save', {as: true, name});
    if (r.error){ fail('Not saved: ' + r.error); return; }
    S.lastSave = r;
    if (typeof groupsRemap === 'function') groupsRemap(was, r.active, r.things || {});
    if (S.recordShown && r.things && r.things[S.recordShown]) S.recordShown = r.things[S.recordShown];   // (a thing placed before Save has its saved key now)
    forgetFaces(r.faces);
    const n = (r.scripts_copied || []).length;
    toast('Saved as ' + r.active + (n ? ` (${n} script file${n === 1 ? '' : 's'} copied beside it)` : '') +
      (r.mo2 ? `. In MO2 it's the mod "${r.mo2.mod}", switched on in ${r.mo2.profile}` : ''), 'ok', r.mo2 ? 9000 : 4000);
    if (r.warnings && r.warnings.length) toast(r.warnings.join(' '), 'warn', 9000);
    if (S.openCell && S.openCell.startsWith('+C') && r.places && r.places[S.openCell]){ S.reopenAfterLoad = r.places[S.openCell]; return; }
    S.reopenAfterLoad = S.openCell;
  });
}

// ---------- open a place by name (Ctrl+K) ----------
async function gotoPlace(){
  // (the dialog opens at once, its box taking what's typed; the list fills in when the places arrive: the audit's L3,
  // "Breezehome" typed straight after Ctrl+K came out as an empty box while the list loaded)
  let all = S.cells && S.cells.length ? S.cells : null;
  const box = document.createElement('div');
  box.innerHTML = `<input class="dlg-in" placeholder="Type a place's name or editor ID" style="width:100%"><div class="list" style="max-height:320px;margin-top:8px"></div>`;
  const inp = box.querySelector('input'), list = box.querySelector('.list');
  let hits = [], outs = [], asked = '', timer = 0;
  // (worlds and a mod world's map markers: an outdoor world of one's own has no named cells, so typing its name or a
  // town's found nothing; the owner, 6 Dec 2026, a world made from a height map)
  const askOuts = () => {
    const q = inp.value.trim();
    if (q.length < 2 && !/\d/.test(q)){ outs = []; return; }
    if (q === asked) return;
    asked = q;
    get('/api/places/find?q=' + encodeURIComponent(q)).then(r => { if (inp.value.trim() === q){ outs = r || []; draw(); } }).catch(() => {});
  };
  const draw = () => {
    if (!all){ list.innerHTML = '<div class="empty-note">Loading places…</div>'; return; }
    const q = inp.value.toLowerCase();
    hits = outs.map(o => ({out: o})).concat(all.filter(c => !q || (c.edid + ' ' + c.name).toLowerCase().includes(q)).slice(0, 60));
    list.innerHTML = '<table>' + hits.map((h, i) => h.out
      ? `<tr class="row${i ? '' : ' on'}" data-out="${i}"><td>${esc(h.out.name)}</td><td class="mono">${h.out.kind === 'world' ? 'World' : h.out.kind === 'cell' ? 'Outside' : 'Map marker · ' + esc(h.out.edid)}</td></tr>`
      : `<tr class="row${i ? '' : ' on'}" data-id="${esc(h.id)}"><td>${esc(h.name || h.edid || '(wilderness)')}</td><td class="mono">${esc(h.edid)}</td></tr>`).join('') + '</table>';
    for (const tr of list.querySelectorAll('tr.row')) tr.onclick = () => {
      document.querySelector('.dlg-back .primary').click();
      if (tr.dataset.out !== undefined) placeGo(hits[+tr.dataset.out].out); else openCellView(tr.dataset.id);
    };
  };
  inp.oninput = () => { draw(); clearTimeout(timer); timer = setTimeout(askOuts, 250); };
  if (!all) get('/api/cells').then(c => { all = c; if (box.isConnected) draw(); }).catch(fail);
  const go = await dialog({title: 'Open a place', body: box, width: 520, buttons: [['Cancel', null], ['Open', () => hits[0] || null, true]],
    onOpen: () => { draw(); inp.focus(); }});
  if (go && go.out) placeGo(go.out);
  else if (go && go.id) openCellView(go.id);
}

// (a world or a map marker from Open a place: there as the world map's click goes, a few steps back from a marker)
function placeGo(o){
  MAP.world = o.world;
  const p = o.p;
  mapGo(p[0], p[1], o.kind === 'marker' ? {p: [p[0], p[1], p[2], p[3] || 0]} : null);
}

// ---------- the welcome card ----------
// (a kept copy's size: its counts, or for a big copy not yet counted, how big it is)
function recCounts(r){
  return r.changed < 0 ? 'a big copy (' + Math.round((r.size || 0) / 1048576) + ' MB)' : r.changed + ' changed, ' + r.new + ' new';
}
function showWelcome(force){
  const w = $('welcome');
  // (closed by the user (×, Esc, a click beside it): it stays closed until they ask for it ('user': the logo, View ›
  // Welcome, Unsaved work…); the owner, 8 Dec 2026, wanted to work with no plugin or place open)
  if (force === 'user') S.welcomeShut = false;
  else if (S.welcomeShut && force !== false) return;
  if (force === false || (S.openCell && !force)){ w.classList.add('gone'); return; }
  let places = []; try { places = JSON.parse(localStorage.getItem('skyforge-places')) || []; } catch (e) {}
  // (an unsaved new place from an earlier session is gone: only the ones that still exist; under each its editor ID)
  const cells = new Map((S.cells || []).map(c => [c.id, c]));
  if (!(S.edits && S.edits.dirty)) places = places.filter(p => !p.id.startsWith('+'));
  const sub = p => (cells.get(p.id) || {}).edid || (p.id.startsWith('+') ? 'new, not saved yet' : p.id);
  const picks = places.length ? places : [{id: 'Skyrim.esm:01605E', name: 'The Bannered Mare'}];
  const act = S.state && S.state.active, n = S.edits ? (S.edits.changed || 0) + (S.edits.new || 0) : 0;
  w.innerHTML = `<div class="wcard"><div class="wt"><img src="/web/mark.svg" alt=""><div><h1>SKYFORGE</h1>` +
    `<p class="wsub">${act ? 'Working on <b>' + esc(act) + '</b>' : S.state && S.state.new_name ? 'Working on <b>' + esc(S.state.new_name) + '</b> (new: Save writes it)' : 'No active file yet'} · ${n} change${n === 1 ? '' : 's'}</p></div><button class="ib wclose" id="w-close" title="Close (the logo brings it back)">${icon('x')}</button></div>` +
    `<button class="wopen" id="w-goto">${icon('search')}Open a place: Whiterun, Riverwood, 4, -2… (Ctrl+K)</button>` +
    `<div class="wrow"><button id="w-new">${icon('plus')}New plugin</button><button id="w-data">${icon('folder')}Choose files</button><button id="w-map">${icon('map')}World map</button></div>` +
    unsavedWorkHtml() +
    `<h4>${places.length ? 'Recent places' : 'Try'}</h4><div class="wgrid">` +
    picks.slice(0, 6).map(p => `<button class="wbtn" data-id="${esc(p.id)}">${icon('map')}<span>${esc(p.name)}<small class="mono">${esc(sub(p))}</small></span></button>`).join('') +
    `</div>` +
    (typeof GUIDES !== 'undefined' ? `<h4>Guides</h4><div class="wchips">` +
      GUIDES.map(([k, t]) => `<button data-guide="${k}">${esc(t)}</button>`).join('') + `</div>` : '') +
    `<h4>Keys <a class="wmore" id="w-keys">all of them (F1)</a></h4><div class="keys">` +
    [['Right-drag', 'look'], ['W A S D', 'fly'], ['Click', 'select'], ['1 2 3', 'move, turn, scale'], ['Ctrl+D', 'duplicate'], ['Del', 'delete'], ['End', 'drop down'], ['Ctrl+Z', 'undo']]
      .map(([k, v]) => `<kbd>${k}</kbd><span>${v}</span>`).join('') + `</div>` +
    (typeof TIPS !== 'undefined' ? `<p class="wtip">${icon('info')}<span>${esc(TIPS[Math.floor(Date.now() / 86400000) % TIPS.length])}</span></p>` : '') +
    `</div>`;
  w.classList.remove('gone');
  for (const b of w.querySelectorAll('[data-guide]')) b.onclick = () => guides(b.dataset.guide);
  $('w-keys').onclick = keysHelp;
  $('w-close').onclick = () => { S.welcomeShut = true; showWelcome(false); };
  $('w-data').onclick = openData;
  $('w-new').onclick = () => newPlugin();
  $('w-goto').onclick = gotoPlace;
  $('w-map').onclick = () => mapOpen();
  for (const b of w.querySelectorAll('[data-id]')) b.onclick = () => openCellView(b.dataset.id);
  for (const b of w.querySelectorAll('[data-take]')) b.onclick = () => pressing(b, () => recoveryTake(b.closest('[data-rid]').dataset.rid, b.dataset.take === '1'));
  for (const b of w.querySelectorAll('[data-forget]')) b.onclick = () => pressing(b, () => recoveryForget(b.dataset.forget === '*' ? '*' : b.closest('[data-rid]').dataset.rid));
}
// (a thrown-away copy off the list: renamed in backups, never deleted; '*' all of them)
async function recoveryForget(id){
  const r = await post('/api/recovery/take', {id, forget: true});
  if (r.error) return fail(r.error);
  if (S.state) S.state.recoveries = r.recoveries || [];
  toast(id === '*' ? 'The list is clear (the copies stay in Skyforge’s backups folder)' : 'Off the list (the copy stays in Skyforge’s backups folder)');
  const open = document.querySelector('.wun-gone[open]') ? true : false;
  showWelcome(true);
  const d = document.querySelector('.wun-gone'); if (d && open) d.open = true;
}

// ---------- Reset all settings (Preferences; a tester, 1 Dec 2026: deleting the folder left the window's settings) ----------
// The window's settings live in this browser's storage for Skyforge's address, Skyforge's own in skyforge_settings.json:
// both set back (the file moved into backups, not deleted). Named groups are work, not settings: kept.
async function resetAllSettings(){
  const go = await ask('Reset all settings',
    'This window\'s layout, theme, text size, snapping and recent lists, and Skyforge\'s own settings (the game folder, ' +
    'Mod Organizer 2 profile, Play options and what was loaded last) go back to how they were the first time. ' +
    'Your plugins, backups, work in progress, groups and what was learnt from the game are kept; the old settings file ' +
    'is kept in backups. The page starts again.', 'Reset them', 'Keep them');
  if (!go) return;
  const r = await post('/api/settings/reset', {});
  if (r.error){ fail(r.error); return; }
  for (const k of Object.keys(localStorage)) if (!k.startsWith('skyforge-groups:')) localStorage.removeItem(k);
  location.reload();
}

// ---------- Preferences ----------
// (rows other scripts add: {html: () => '<span class="lab">…</span>…', wire: box => {}}, drawn after the rest)
const PREF_ROWS = [];
async function preferences(){
  const p = themePrefs(), cur = p.theme || 'frost';
  const own = Object.assign({}, THEMES.frost, p.own || {});
  const box = document.createElement('div');
  const sw = (k, t) => `<button class="sw${cur === k ? ' on' : ''}" data-t="${k}"><i>${['bg', 'panel2', 'accent', 'gold', 'text'].map(c => `<b style="background:${t[c]}"></b>`).join('')}</i>${esc(t.name)}</button>`;
  box.innerHTML = `<div class="prefs">` +
    `<span class="lab">Theme</span><div class="swatches">${Object.entries(THEMES).map(([k, t]) => sw(k, t)).join('')}${sw('own', Object.assign({}, own, {name: 'Your own'}))}</div>` +
    `<span class="lab">Your own</span><div class="owncolors">${['bg', 'panel', 'panel2', 'line', 'text', 'muted', 'accent', 'gold'].map(c => `<label><input type="color" data-c="${c}" value="${own[c]}">${c}</label>`).join('')}</div>` +
    `<span class="lab">Text size</span><div class="pf-r"><input type="range" id="pf-size" min="11" max="17" value="${p.size || 13}"><output id="pf-size-v">${p.size || 13} px</output></div>` +
    `<span class="lab">Mouse</span><select id="pf-mouse"><option value="skyforge">Skyforge: right-drag looks, drag draws a box</option>` +
    `<option value="ck">Creation Kit: drag a thing to slide it, Z+drag raises, right-drag turns</option>` +
    `<option value="blender">Blender: middle-drag circles, G and R grab and turn</option></select>` +
    `<span class="lab">Camera speed</span><div class="pf-r"><input type="range" id="pf-speed" min="0.05" max="8" step="0.05" value="${HP.speed || 1}"><output id="pf-speed-v">${HP.speed || 1}×</output></div>` +
    `<span class="lab">Right + wheel</span><select id="pf-rwheel" title="What the wheel does while the right button is held"><option value="speed" ${HP.rwheel !== 'move' ? 'selected' : ''}>Sets the camera speed</option><option value="move" ${HP.rwheel === 'move' ? 'selected' : ''}>Moves the camera, as the wheel always does</option></select>` +
    `<span class="lab">Look speed</span><div class="pf-r" title="How fast right-drag turns the view"><input type="range" id="pf-look" min="0.25" max="3" step="0.25" value="${HP.look || 1}"><output id="pf-look-v">${HP.look || 1}×</output></div>` +
    `<span class="lab">Looking</span><label title="Drag up to look down, as some games do"><input type="checkbox" id="pf-invert" ${HP.invertY ? 'checked' : ''}> Up and down the other way</label>` +
    `<span class="lab">Cell View</span><label title="As you fly outside or open a place, the Cell View scrolls to its row (the Creation Kit's option; the list always shows the world you're in)"><input type="checkbox" id="pf-follow" ${HP.cellFollow ? 'checked' : ''}> Follows the Render Window</label>` +
    `<span class="lab">Duplicate</span><label title="Duplicate (Ctrl+D) puts the copies on the surface under the mouse, laid out as they were, rather than where the originals stand (the Creation Kit's Create Refs At Drop Target). Paste (Ctrl+V) always goes under the mouse"><input type="checkbox" id="pf-drop" ${HP.dropTarget ? 'checked' : ''}> Create refs at drop target</label>` +
    `<span class="lab">Outside</span><div class="pf-r" title="How far round the camera the ground is drawn outdoors (the Creation Kit's grids to load); more is further but slower"><select id="pf-land">${[[3, '3 cells round you'], [4, '4 cells round you'], [5, '5 cells round you'], [6, '6 cells round you']].map(([v, l]) => `<option value="${v}" ${(HP.landR || 4) === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>` +
    `<span class="lab">Calm motion</span><label><input type="checkbox" id="pf-calm" ${p.calm ? 'checked' : ''}> No animations</label>` +
    (typeof AS !== 'undefined' ? `<span class="lab">Auto-save</span><div class="pf-r" title="Unsaved changes are always kept in a recovery copy as you work. This also saves the plugin itself, as File › Save does (the previous copy kept in backups), once you've left it alone for a moment"><label><input type="checkbox" id="pf-auto" ${AS.on ? 'checked' : ''}> Save the plugin every</label>` +
      `<select id="pf-auto-every" ${AS.on ? '' : 'disabled'}>${[5, 10, 15, 30].map(m => `<option value="${m}" ${AS.every === m ? 'selected' : ''}>${m} minutes</option>`).join('')}</select></div>` : '') +
    PREF_ROWS.map(r => r.html()).join('') +
    `<span class="lab">Start afresh</span><div class="pf-r"><button id="pf-reset" title="Everything Skyforge remembers set back to how it was the first time: this window's layout, theme, text size, snapping and recents, and Skyforge's own settings (game folder, Mod Organizer 2 profile, Play options, what was loaded last). Your plugins, backups, work in progress, groups and what was learnt from the game are kept">Reset all settings…</button></div>` +
    `</div>`;
  for (const r of PREF_ROWS) r.wire(box);
  for (const b of box.querySelectorAll('.sw')) b.onclick = () => {
    setTheme({theme: b.dataset.t}); for (const x of box.querySelectorAll('.sw')) x.classList.toggle('on', x === b);
  };
  for (const c of box.querySelectorAll('[data-c]')) c.oninput = () => {
    const o = Object.assign({}, themePrefs().own || {}); o[c.dataset.c] = c.value;
    setTheme({theme: 'own', own: o}); for (const x of box.querySelectorAll('.sw')) x.classList.toggle('on', x.dataset.t === 'own');
  };
  box.querySelector('#pf-size').oninput = e => { setTheme({size: +e.target.value}); box.querySelector('#pf-size-v').textContent = e.target.value + ' px'; };
  box.querySelector('#pf-calm').onchange = e => setTheme({calm: e.target.checked});
  if (box.querySelector('#pf-auto')){
    box.querySelector('#pf-auto').onchange = e => { autosaveSet(e.target.checked); box.querySelector('#pf-auto-every').disabled = !e.target.checked; };
    box.querySelector('#pf-auto-every').onchange = e => autosaveSet(undefined, e.target.value);
  }
  box.querySelector('#pf-reset').onclick = resetAllSettings;
  box.querySelector('#pf-mouse').value = HP.mouse;
  box.querySelector('#pf-mouse').onchange = e => { HP.mouse = e.target.value; hpSave(); };
  box.querySelector('#pf-rwheel').onchange = e => { HP.rwheel = e.target.value; hpSave(); };
  box.querySelector('#pf-speed').oninput = e => { HP.speed = W.speed = +e.target.value; hpSave(); box.querySelector('#pf-speed-v').textContent = e.target.value + '×'; };
  box.querySelector('#pf-look').oninput = e => { HP.look = W.look = +e.target.value; hpSave(); box.querySelector('#pf-look-v').textContent = e.target.value + '×'; };
  box.querySelector('#pf-invert').onchange = e => { HP.invertY = W.invertY = e.target.checked; hpSave(); };
  box.querySelector('#pf-follow').onchange = e => { HP.cellFollow = e.target.checked; hpSave(); CV_SEEN = null; };
  box.querySelector('#pf-drop').onchange = e => { HP.dropTarget = e.target.checked; hpSave(); };
  box.querySelector('#pf-land').onchange = e => { HP.landR = +e.target.value; hpSave(); prefLandApply(); };
  await dialog({title: 'Preferences', body: box, width: 600, buttons: [['Done', true, true]]});
}

// The Cell View marks the open cell's row as it changes (outside, the cell under the camera); with Preferences › Cell
// View follows (the CK's option, off by default: the list doesn't move on its own unless asked) it also shows that
// cell's world and scrolls to the row.
// Its world always follows the one you're in (the owner, 6 Dec 2026): going into another worldspace, or indoors, the
// list shows that world (or Interiors); a world picked by hand stays until you go into another one.
let CV_SEEN = null, CV_WORLD = undefined;
setInterval(() => {
  const list = $('cell-list'), sel = $('cell-world');
  if (list && sel && S.openCell){
    const here = (typeof OUT !== 'undefined' && OUT.world) || '';
    if (here !== CV_WORLD && !list.matches(':hover') && !sel.matches(':focus')){
      CV_WORLD = here;
      if (S.worldKey !== here && [...sel.options].some(o => o.value === here)){
        S.worldKey = here; sel.value = here;
        loadCells().then(() => { CV_SEEN = null; });
        return;                         // (drawn again with the row marked)
      }
    }
  }
  if (S.openCell === CV_SEEN) return;
  CV_SEEN = S.openCell;
  if (!list || !S.openCell) return;
  let row = null;
  for (const tr of list.querySelectorAll('tr.row')){ const on = tr.dataset.id === S.openCell; tr.classList.toggle('on', on); if (on) row = tr; }
  if (row && HP.cellFollow && !list.matches(':hover')) row.scrollIntoView({block: 'nearest'});
}, 700);

// (the view's own preferences, kept with the handling ones: look speed, up and down the other way, how far round the
// camera the ground is drawn outdoors; CK parity, 3 Dec 2026)
function prefLandApply(){
  if (typeof LAND_R === 'undefined') return;
  LAND_R = HP.landR || 4;
  if (typeof outsideResync === 'function' && typeof OUT !== 'undefined' && OUT.world){ farReachApply(); outsideResync(); }
}
addEventListener('load', () => { W.look = HP.look || 1; W.invertY = !!HP.invertY; prefLandApply(); });

const KEY_SHEET = [
  ['Getting around', [['Right-drag', 'Look round'], ['Alt+drag', 'Circle round the selection (nothing selected: the spot under the mouse)'], ['W A S D, Q E', 'Fly; double-tap and hold to sprint'], ['Wheel', 'Forward and back'], ['Right button + wheel', 'Camera speed (also Preferences › Camera speed)'],
    ['F', 'Focus on the selection'], ['Alt+←', 'Back to the last place'], ['Ctrl+K', 'Open a place by name'], ['Ctrl+M', 'World map'], ['Alt+M', 'Minimap (click to go there)'], ['T / Alt+T', 'Top view / isometric view'], ['F8', 'Terrain view: a plan of the ground with overlays'],
    ['F11', 'Full view']]],
  ['Selecting and moving', [['Click / Shift / Ctrl', 'Select, add, take away'], ['Drag', 'Box select'], ['1 2 3', 'Move, rotate, scale handles'], ['L', 'Local axes: the handles follow the thing\'s own turn'],
    ['G / R', 'Grab: move or turn with the mouse (X Y Z axis, type a number)'], ['Arrows, PgUp, PgDn', 'Nudge (Shift ×16)'],
    ['Ctrl+← / Ctrl+→', 'Nudge-turn'], ['End', 'Drop to what\'s below'], ['Ctrl+G / Ctrl+Shift+G', 'Group / ungroup']]],
  ['Editing', [['Ctrl+C / Ctrl+V', 'Copy / paste at the mouse'], ['Ctrl+D', 'Duplicate'], ['-', 'Batch: change all the selected at once (Reference card)'], ['Del', 'Delete'], ['Ctrl+Z / Ctrl+Y', 'Undo / redo'],
    ['Ctrl+S / Ctrl+Shift+S', 'Save / Save As'], ['F7', 'Check my mod'], ['Ctrl+O', 'File › Data'], ['Dbl-click a record', 'Place it in the Render Window']]],
  ['The Ground card', [['Drag', 'Brush the ground'], ['Ctrl+drag', 'The other way (lower, untint)'], ['Shift+click', 'Take the texture or colour under the brush'],
    ['[ ]', 'Brush size'], ['U', 'Show / hide the ground here in game'], ['Esc', 'Drop a half-made ramp']]],
  ['Showing', [['H / Shift+H', 'Hide / show hidden things'], ['M', 'Markers (all; by kind: View › Show › Markers, or right-click the button)'],
    ['F4', 'Collision geometry (light radius, wireframe, fog, land, water, trees, grass: View › Show)'], ['K / Shift+K', 'Sky / Sky and time (the hour, the weather)'], ['J', 'Bright light'], ['Alt+F5', 'Refresh: meshes and textures read again']]],
  ['Everything else', [['Right-click', 'Everything for what\'s under the mouse'], ['Shift+F', 'Your favourite right-click entries'],
    ['F5', 'Play here'], ['Shift+F5', 'Play: the game as usual, with your plugin'], ['F1', 'This sheet'], ['Shift+F1', "What's this? (long tips on everything)"], ['Alt+H', 'Run Havok Sim: loose things settle (Esc puts back, Alt+H keeps)']]],
];
function keysHelp(){
  dialog({title: 'Keys and mouse', width: innerWidth >= 1240 ? 1120 : 760, body: '<div class="keysheet">' + KEY_SHEET.map(([g, rows]) =>
    `<div class="ks-g"><h4>${esc(g)}</h4><div class="keys" style="grid-template-columns:auto 1fr">` +
    rows.map(([k, v]) => `<kbd>${esc(k)}</kbd><span>${esc(v)}</span>`).join('') + '</div></div>').join('') + '</div>'});
}
function about(){
  // (after MWWS's: who made it, where it lives, and everything it's built with and their licences)
  const st = S.state || {};
  const lic = f => `/web/vendor/licenses/${f}`;
  const built = [
    ['Python', st.python || '', 'Python Software Foundation', 'PSF License', '', 'https://www.python.org/'],
    ['three.js', 'r128', 'three.js authors', 'MIT', lic('three.js-LICENSE.txt'), 'https://threejs.org/'],
    ['Rapier (physics)', '', 'Dimforge', 'Apache License 2.0', lic('rapier3d-compat-LICENSE.txt'), 'https://rapier.rs/'],
    ['Cinzel (font)', '', 'The Cinzel Project Authors', 'SIL Open Font License 1.1', lic('Cinzel-OFL.txt'), 'https://github.com/NDISCOVER/Cinzel'],
    ['Inter (font)', '', 'The Inter Project Authors', 'SIL Open Font License 1.1', lic('Inter-OFL.txt'), 'https://rsms.me/inter/'],
  ];
  const a = (href, t) => `<a href="${href}" target="_blank" rel="noopener">${t}</a>`;
  const body = `<div class="ab">` +
    `<div class="ab-top"><div><h2>Skyforge</h2>` +
    `<p class="ab-ver">Version <b>${esc(st.version || '')}</b>${st.python ? ' · Python ' + esc(st.python) : ''}</p>` +
    `<p class="note">An editor for Skyrim Special Edition that works the way the Creation Kit does, with the 3D view, cards and tools beyond it.</p></div>` +
    `<img src="/web/mark.svg" alt="" class="ab-logo"></div>` +
    `<table class="ab-kv"><tr><td>Made by</td><td><b>Nemo</b>, with Claude, an AI model by Anthropic</td></tr>` +
    (st.licensed ? `<tr><td>Licence</td><td>© 2026 Nemo · ${a('https://creativecommons.org/licenses/by-nc/4.0/', 'Creative Commons Attribution-NonCommercial 4.0 (CC BY-NC 4.0)')}: ` +
      `share and change it, with credit, but not for commercial purposes. Mods you make with it are yours.</td></tr>` : '') +
    `<tr><td>Source</td><td>${a('https://github.com/nemonesciat/skyforge', 'github.com/nemonesciat/skyforge')}</td></tr></table>` +
    `<p class="note ab-legal">Not made by or affiliated with Bethesda Softworks. Skyrim is a trademark of Bethesda Softworks / ZeniMax Media; ` +
    `Skyforge includes none of its files, it reads the ones you own, and never changes them.</p>` +
    `<h4 class="ab-h">Built with</h4><table class="ab-built">` +
    built.map(([n, v, who, l, read, site]) => `<tr><td><b>${esc(n)}</b>${v ? ' ' + esc(v) : ''}<div class="note">${esc(who)}</div></td>` +
      `<td>${esc(l)}${read ? ' · ' + a(read, 'read') : ''}</td><td>${a(site, 'website')}</td></tr>`).join('') + `</table>` +
    `<p class="note">The full notices are in LICENSE in Skyforge's folder, the other licences in app\\web\\vendor\\licenses.</p></div>`;
  dialog({title: 'About Skyforge', body, width: 640, buttons: [['Close', true, true]]});
}
// the logo: a click goes to the start card (as MWWS's does), a right-click offers About
{
  const brand = document.querySelector('.brand');
  if (brand){
    brand.title = 'Start (right-click: About Skyforge)';
    brand.style.cursor = 'pointer';
    brand.onclick = () => showWelcome('user');
    brand.oncontextmenu = e => { e.preventDefault(); cmShow(e, [{label: 'About Skyforge…', icon: 'info', run: about}], {plain: true}); };
  }
  // (over an open place the card closes again with a click beside it or Esc; the place is never unloaded for it)
  $('welcome').addEventListener('click', e => { if (e.target === $('welcome')){ S.welcomeShut = true; showWelcome(false); } });
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && !$('welcome').classList.contains('gone') && !document.querySelector('.dlg-back') && !CM.el){ S.welcomeShut = true; showWelcome(false); }
  });
}

// ---------- File > Data ----------
// Two tabs, as OpenMW's launcher's Data Files: Plugins (tick what loads, pick the active file) and Data folders (the
// folders laid over Skyrim's Data folder, in order, a later one winning). A change on Data folders applies at once
// (/api/source: the one way the choice is written) and the Plugins tab is read again; OK loads, as before.
async function openData(tab){
  $('data-modal').classList.add('open');
  dataTab(tab === 'folders' ? 'folders' : 'plugins');
  dataPlace();
  $('data-list').innerHTML = '<div class="empty-note">Reading Data…</div>';
  const d = await get('/api/data');
  S.data = d.files;
  S.dataActive = (S.state && S.state.active) || null;
  for (const f of S.data) f.tick = f.official || f.loaded || f.active;
  drawSource(d.source);
  drawData();
}
function openDataFolders(){ return openData('folders'); }
{                                                   // (right-click › Tools, which the right-click search finds too)
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Data folders…', icon: 'folder', group: 'Tools', gicon: 'file', run: openDataFolders});
    return E;
  };
}
function dataTab(t){
  S.dataTab = t;
  for (const b of document.querySelectorAll('.data-tabs [data-t]')) b.classList.toggle('on', b.dataset.t === t);
  $('data-p-plugins').classList.toggle('on', t === 'plugins');
  $('data-p-folders').classList.toggle('on', t === 'folders');
  $('data-modal').classList.toggle('t-folders', t === 'folders');      // (the Plugins tab's own buttons kept in place, hidden)
  if (t === 'folders' && S.source) drawFolders();
  else $('data-foot-note').textContent = 'Tick the files to load. Edits go into the active file.';
}
for (const b of document.querySelectorAll('.data-tabs [data-t]')) b.onclick = () => dataTab(b.dataset.t);
// (the window moves by its title, and always comes back where its title can be reached; a double-click centres it)
function dataPlace(){
  const dl = $('data-modal').querySelector('.dialog'), p = S.dataPos || {x: 0, y: 0};
  dl.style.transform = '';
  const r = dl.getBoundingClientRect();
  p.x = Math.max(-r.left, Math.min(innerWidth - r.right, p.x));
  p.y = Math.max(-r.top, Math.min(innerHeight - r.top - 40, p.y));
  S.dataPos = p;
  dl.style.transform = p.x || p.y ? `translate(${p.x}px,${p.y}px)` : '';
}
{
  const h = $('data-modal').querySelector('h3');
  h.onpointerdown = e => {
    if (e.button) return;
    e.preventDefault();
    const p = S.dataPos || {x: 0, y: 0}, x0 = e.clientX - p.x, y0 = e.clientY - p.y;
    const mv = ev => { S.dataPos = {x: ev.clientX - x0, y: ev.clientY - y0}; dataPlace(); };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  };
  h.ondblclick = () => { S.dataPos = {x: 0, y: 0}; dataPlace(); };
  addEventListener('resize', () => { if ($('data-modal').classList.contains('open')) dataPlace(); });
}
// "Load from": Skyrim's Data folder (with the folders on the Data folders tab over it, when there are any), or a
// Mod Organizer 2 profile (mo2.py): its mods laid over Data as MO2 does
function drawSource(src){
  S.source = src;
  const sel = $('data-src'), note = $('data-src-note');
  const ch = src.chosen;
  const key = c => c.folder + '|' + c.profile;
  const nf = src.folders ? src.folders.folders.length : 0;     // (the Data folders tab's folders go with Data: say so)
  sel.innerHTML = `<option value="">Skyrim's Data folder${nf ? ` and ${nf} folder${nf === 1 ? '' : 's'}` : ''}</option>` +
    src.choices.map(c => `<option value="${esc(key(c))}">MO2: ${esc(c.title)}${c.selected ? ' (MO2\'s current profile)' : ''}</option>`).join('');
  const now = () => ch && !ch.folders ? key(ch) : '';
  sel.value = now();
  sel.disabled = src.under_mo2 || !src.choices.length;
  const fo = src.folders;
  note.textContent = src.under_mo2 ? 'Started from Mod Organizer 2: Data shows its mods already.'
    : src.mo2 ? `${src.mo2.mods_on} of ${src.mo2.mods} mods on · ${src.mo2.plugins_on} plugins on. Load order and Play here are MO2's.`
    : fo ? foldersNote(fo) : '';
  note.title = fo ? 'Skyrim sees only its Data folder: Play here lays your folders into it for that game and takes them away when it closes.' : '';
  sel.title = 'Where plugins come from. Skyrim\'s Data folder, with the folders on the Data folders tab laid over it (a later one winning, as OpenMW\'s data= lines): ' +
    'a plugin is saved in the folder it came from, a new one in Data unless you mark a folder for new plugins. ' +
    'Through MO2, a new plugin is saved in a mod folder of its own, switched on in the profile.' + (src.choices.length ? '' : ' ' + (src.note || 'No Mod Organizer 2 setup for Skyrim found.'));
  sel.onchange = async () => {
    const c = src.choices.find(x => key(x) === sel.value);
    const saved = src.saved_folders || {list: [], write: null};
    // (back to Data: with the folders listed before, if any)
    const body = c ? {mo2: {folder: c.folder, profile: c.profile}} : saved.list.length ? {folders: saved} : {mo2: null};
    sel.disabled = true;
    const r = await post('/api/source', body);
    sel.disabled = false;
    if (r.error){ fail(r.error); sel.value = now(); return; }
    sourceChanged(r);
    $('data-src-note').textContent = (r.source.folders ? foldersNote(r.source.folders) + ' ' : c ? 'Now from MO2. ' : "Now from Skyrim's Data folder. ") + 'OK loads it.';     // (in the dialog: a toast would cover its OK)
  };
  if (S.dataTab === 'folders') drawFolders();
}
// keep: a change of folders keeps what was ticked and the active file; another source starts from what it has on
function sourceChanged(r, keep){
  const was = {};
  if (keep) for (const f of S.data || []) was[f.name.toLowerCase()] = f.tick;
  S.data = r.files;
  for (const f of S.data){
    const low = f.name.toLowerCase();
    f.tick = f.official || (keep && low in was ? was[low] : (f.on && !f.cc));
  }
  if (!keep || !S.data.some(f => f.name === S.dataActive)) S.dataActive = null;
  S.dataSel = null;
  drawSource(r.source);
  drawData();
}
function foldersNote(fo){
  const gone = fo.folders.filter(f => f.missing).length;
  return `${fo.folders.length} folder${fo.folders.length === 1 ? '' : 's'} over Data · new plugins: ${fo.write_label || 'Data folder'}` +
    (gone ? ` · ${gone} not found` : '') + '.';
}
// File › Data › Data folders (OpenMW's Data Directories): Data first, then the folders in order, a later one winning;
// one row selected, the buttons beside the list act on it; drag a row by its grip to move it. Append… and Insert
// above… open the system's own folder dialog (a path can be pasted too); each folder is checked (laid out as Data,
// else the folder inside it that is, offered). A folder whose plugins aren't all ticked on the Plugins tab is
// highlighted, as OpenMW highlights directories with content files not in the content list. Only the folders chosen
// here are read.
const DFO = {sel: -1, busy: false, at: null};
function dfoRows(){
  const src = S.source || {};
  if (src.folders) return src.folders.folders.map(f => ({path: f.path, label: f.label, missing: f.missing}));
  return ((src.saved_folders || {}).list || []).map(p => ({path: p, label: p.split(/[\\/]/).filter(Boolean).pop()}));
}
function dfoLocked(){
  const src = S.source || {};
  return src.under_mo2 ? 'Started from Mod Organizer 2: its mods are the folders here, laid out by MO2.'
    : src.mo2 ? 'Through Mod Organizer 2 its mods are the folders. These are used with Skyrim\'s Data folder: choose it in Load from.' : '';
}
function drawFolders(){
  const box = $('data-p-folders'), list = box.querySelector('.dfo-list');
  const src = S.source || {}, rows = dfoRows(), data = src.data || '';
  const fo = src.folders, write = fo && fo.write;
  const same = (a, b) => (a || '').toLowerCase() === (b || '').toLowerCase();
  const locked = dfoLocked();
  if (!DFO.busy) DFO.sel = Math.max(-1, Math.min(rows.length - 1, DFO.sel));      // (while busy: the row the change will make)
  // (each folder's plugins on the Plugins tab, and how many of them aren't ticked)
  const files = S.data || [];
  const count = (label, isData) => {
    const mine = files.filter(f => fo ? f.mod === (isData ? 'Data folder' : label) || (isData && !f.mod) : isData);
    return {n: mine.length, off: mine.filter(f => !f.tick).length};
  };
  let lit = 0;
  const row = (i, name, path, missing) => {
    const c = missing ? {n: 0, off: 0} : count(name, i < 0);
    const off = i >= 0 && !locked && c.off > 0;
    if (off) lit++;
    const plug = missing ? '' : !c.n ? 'no plugins' : off ? `${c.off} of ${c.n} not ticked` : `${c.n} plugin${c.n === 1 ? '' : 's'}`;
    return `<div class="dfo-row${DFO.sel === i ? ' sel' : ''}${missing ? ' gone' : ''}${off ? ' off' : ''}" data-i="${i}" title="${esc(path)}${off ? ' · some of its plugins aren\'t ticked on the Plugins tab, so they won\'t load' : ''}">` +
      `<span class="dfo-g">${i >= 0 && !locked ? icon('grip') : ''}</span><span class="dfo-n">${i + 2}</span><span class="dfo-name">${esc(name)}</span>` +
      `<span class="dfo-path">${missing ? 'not found: ' : ''}${esc(path)}</span>` +
      `<span class="dfo-c">${plug}</span>` +
      `<span class="dfo-w">${(i < 0 ? !write : same(write, path)) && !locked ? 'New plugins' : ''}</span></div>`;
  };
  list.classList.toggle('locked', !!locked);
  list.innerHTML = `<div class="dfo-row head"><span></span><span>#</span><span>Folder</span><span>Path</span><span>Plugins</span><span></span></div>` +
    row(-1, 'Data', data, false) + rows.map((r, i) => row(i, r.label || r.path, r.path, r.missing)).join('');
  for (const el of list.querySelectorAll('.dfo-row[data-i]')) el.onmousedown = e => {
    if (e.target.closest('.dfo-g') && !locked) return;          // (the grip drags)
    DFO.sel = +el.dataset.i; drawFolders(); list.focus();
  };
  const btn = c => box.querySelector(c);
  const no = !!locked || DFO.busy;
  btn('.dfo-addb').disabled = no;
  btn('.dfo-ins').disabled = no || DFO.sel < 0;
  btn('.dfo-up').disabled = no || DFO.sel < 1;
  btn('.dfo-dn').disabled = no || DFO.sel < 0 || DFO.sel >= rows.length - 1;
  btn('.dfo-x').disabled = no || DFO.sel < 0;
  const selPath = DFO.sel < 0 ? data : rows[DFO.sel] && rows[DFO.sel].path;
  btn('.dfo-mark').disabled = no || !selPath || (DFO.sel < 0 ? !write : same(write, selPath)) || (DFO.sel >= 0 && rows[DFO.sel].missing);
  box.querySelector('.dfo-paste input').disabled = no;
  if (locked) dfoSay(esc(locked));
  else if (DFO.locked) dfoSay('');
  DFO.locked = !!locked;
  if (S.dataTab === 'folders')
    $('data-foot-note').textContent = lit ? `Highlighted: ${lit === 1 ? 'a folder' : lit + ' folders'} with plugins not ticked on the Plugins tab.`
      : 'Data first, then each folder: a later one wins. Changes apply now; OK loads.';
}
function dfoSay(t, bad){
  const msg = $('data-p-folders').querySelector('.dfo-msg');
  msg.innerHTML = t; msg.classList.toggle('bad', !!bad);
}
// the list as it should be now: written through /api/source, then both tabs drawn from what came back
async function dfoApply(list, write, said){
  DFO.busy = true; drawFolders();
  const r = await post('/api/source', {folders: {list, write: write || null}});
  DFO.busy = false;
  if (r.error){ drawFolders(); dfoSay(icon('warn') + ' ' + esc(r.error), true); return false; }
  sourceChanged(r, true);
  dfoSay(said || '');
  return true;
}
const dfoWrite = () => (S.source && S.source.folders && S.source.folders.write) || null;
function dfoMove(d){
  const rows = dfoRows().map(r => r.path), i = DFO.sel;
  if (i < 0 || i + d < 0 || i + d >= rows.length) return;
  [rows[i + d], rows[i]] = [rows[i], rows[i + d]];
  DFO.sel = i + d;
  dfoApply(rows, dfoWrite());
}
async function dfoAdd(path, at){
  const r = await post('/api/folders/check', {path, others: dfoRows().map(x => x.path)});
  dfoTook(r, at);
}
function dfoTook(r, at){
  if (r.error) return dfoSay(esc(r.error), true);
  if (r.cancelled) return dfoSay('');
  if (!r.ok && r.mo2){
    // (an MO2 folder: its profile is what puts the mods together; loading it is the Load from choice, remembered)
    const m = r.mo2;
    const pick = m.profiles.length > 1
      ? ` <select class="dfo-prof">${m.profiles.map(p => `<option${p === m.profile ? ' selected' : ''}>${esc(p)}</option>`).join('')}</select>` : '';
    dfoSay(icon('warn') + ' ' + esc(r.why) + pick + ` <button class="dfo-mo2">Load ${m.profiles.length > 1 ? 'that profile' : esc(m.profile)}</button>`, true);
    const box = $('data-p-folders'), btn = box.querySelector('.dfo-mo2');
    btn.onclick = async () => {
      const sel = box.querySelector('.dfo-prof');
      btn.disabled = true;
      const r2 = await post('/api/source', {mo2: {folder: m.folder, profile: sel ? sel.value : m.profile}});
      btn.disabled = false;
      if (r2.error) return dfoSay(icon('warn') + ' ' + esc(r2.error), true);
      box.querySelector('.dfo-paste input').value = '';
      sourceChanged(r2);
      dfoSay(`Loading from MO2: ${esc(m.folder.split(/[\\/]/).filter(Boolean).pop())} › ${esc(sel ? sel.value : m.profile)}. Tick plugins on the Plugins tab, then OK.`);
    };
    return;
  }
  if (!r.ok){
    dfoSay(icon('warn') + ' ' + esc(r.why) + (r.inside ? ` <button class="dfo-use">Use that one</button>` : ''), true);
    const use = $('data-p-folders').querySelector('.dfo-use');
    if (use) use.onclick = () => dfoAdd(r.inside, at);
    return;
  }
  DFO.at = null;
  const rows = dfoRows().map(x => x.path);
  const k = at == null || at > rows.length ? rows.length : at;
  rows.splice(k, 0, r.path);
  DFO.sel = k;
  $('data-p-folders').querySelector('.dfo-paste input').value = '';
  dfoApply(rows, dfoWrite(), r.empty ? 'Added. It\'s empty: press New plugins here to save new ones in it instead of Data.'
    : k === rows.length - 1 ? 'Added last, so its files win over the others.' : 'Added above the folder that was selected, which wins over it.');
}
async function dfoPick(at){
  const rows = dfoRows();
  const ref = rows[DFO.sel] || rows[rows.length - 1];
  const start = ref ? ref.path.replace(/[\\/][^\\/]*$/, '') : '';
  dfoSay('Choose the folder in the window that opened…');
  DFO.busy = true; drawFolders();
  const r = await post('/api/folders/pick', {start, others: rows.map(x => x.path)});
  DFO.busy = false; drawFolders();
  if (r.none){
    DFO.at = at;                    // (no folder dialog here: the path typed next goes where this one would have)
    dfoSay('Paste the folder\'s path below and press Enter.');
    $('data-p-folders').querySelector('.dfo-paste input').focus();
    return;
  }
  dfoTook(r, at);
}
{
  const box = $('data-p-folders'), list = box.querySelector('.dfo-list'), inp = box.querySelector('.dfo-paste input');
  const btn = c => box.querySelector(c);
  btn('.dfo-addb').onclick = () => dfoPick(null);
  btn('.dfo-ins').onclick = () => DFO.sel >= 0 && dfoPick(DFO.sel);
  btn('.dfo-up').onclick = () => dfoMove(-1);
  btn('.dfo-dn').onclick = () => dfoMove(1);
  btn('.dfo-x').onclick = () => {
    const rows = dfoRows(), i = DFO.sel;
    if (i < 0 || !rows[i]) return;
    const w = dfoWrite(), gone = rows.splice(i, 1)[0];
    DFO.sel = Math.min(i, rows.length - 1);
    dfoApply(rows.map(r => r.path), w && w.toLowerCase() === gone.path.toLowerCase() ? null : w,
      `Took out ${esc(gone.label || gone.path)}: nothing on disk was touched.`);
  };
  btn('.dfo-mark').onclick = () => {
    const rows = dfoRows(), r = rows[DFO.sel];
    dfoApply(rows.map(x => x.path), DFO.sel < 0 ? null : r && r.path,
      'New plugins are saved in ' + esc(DFO.sel < 0 ? 'Data' : r.label || r.path) + '.');
  };
  list.onkeydown = e => {
    if (dfoLocked() || DFO.busy) return;
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown'){
      e.preventDefault();
      const d = e.key === 'ArrowUp' ? -1 : 1;
      if (e.altKey) return dfoMove(d);
      DFO.sel = Math.max(-1, Math.min(dfoRows().length - 1, DFO.sel + d)); drawFolders();
    } else if (e.key === 'Delete'){ e.preventDefault(); btn('.dfo-x').click(); }
  };
  inp.onkeydown = e => {
    if (e.key !== 'Enter') return;
    e.preventDefault(); e.stopPropagation();
    if (inp.value.trim() && !DFO.busy) dfoAdd(inp.value.trim(), DFO.at);      // (Insert above… with no folder dialog: there)
  };
  // drag a folder by its grip: a line shows where it goes (Data stays first)
  list.addEventListener('pointerdown', e => {
    const g = e.target.closest('.dfo-g');
    if (!g || dfoLocked() || DFO.busy) return;
    const from = +g.closest('.dfo-row').dataset.i;
    if (!(from >= 0)) return;
    e.preventDefault();
    const line = document.createElement('div');
    line.className = 'lo-line';
    list.appendChild(line);
    let to = from;
    const at = ev => {
      const rs = [...list.querySelectorAll('.dfo-row[data-i]')].filter(r => +r.dataset.i >= 0);
      const lr = list.getBoundingClientRect();
      if (ev.clientY < lr.top + 20) list.scrollTop -= 12;
      if (ev.clientY > lr.bottom - 20) list.scrollTop += 12;
      let k = rs.findIndex(r => { const b = r.getBoundingClientRect(); return ev.clientY < b.top + b.height / 2; });
      if (k < 0) k = rs.length;
      const ref = rs[k] || rs[rs.length - 1], b = ref.getBoundingClientRect();
      line.style.top = (rs[k] ? b.top : b.bottom) - lr.top + list.scrollTop - 1 + 'px';
      to = k > from ? k - 1 : k;
    };
    const up = () => {
      removeEventListener('pointermove', at); removeEventListener('pointerup', up); line.remove();
      if (to === from) return;
      const rows = dfoRows().map(r => r.path);
      rows.splice(to, 0, rows.splice(from, 1)[0]);
      DFO.sel = to;
      dfoApply(rows, dfoWrite());
    };
    addEventListener('pointermove', at); addEventListener('pointerup', up);
    at(e);
  });
}
// (with extra folders, the folder a plugin comes from, as the Load order window shows it; Data's own plugins have none)
function dataFrom(f){
  if (!(S.source && S.source.folders) || !f.mod || f.mod === 'Data folder') return '';
  return `<b class="lo-tag dfo-tag" title="In the data folder ${esc(f.mod)} (File › Data › Data folders)">${esc(f.mod)}</b>`;
}
// (a filter and sortable columns: a tester with 645 mods, 6 Dec 2026: "name and other sort filters". The list keeps the
// load order until a column is clicked; clicking again turns the order round; a third time goes back to load order)
function dataStatus(f){ return f.error ? 'unreadable' : f.official ? 'game' : f.cc ? 'Creation Club' : f.on ? (S.source && S.source.mo2 ? 'on in profile' : 'on in game') : ''; }
function drawData(){
  const V = S.dataView = S.dataView || {q: '', sort: '', dir: 1};
  const list = $('data-list');
  if (!$('data-filter')){
    const bar = document.createElement('div');
    bar.className = 'data-filter';
    bar.innerHTML = `<input id="data-filter" placeholder="Filter: name, master, light, ticked, active, on…" title="Words in a plugin's name, or: ticked, unticked, master, light, active, on, off, cc">` +
      '<span id="data-count" class="note"></span>' +
      // (a tester with 350 plugins on in an MO2 profile, 7 Dec 2026: "I have to do 350 deselect")
      '<button class="btn" id="data-tick-all" title="Tick every file the filter shows (and their masters)">Tick shown</button>' +
      '<button class="btn" id="data-tick-none" title="Untick every file the filter shows; the game\'s own and the active file stay">Untick shown</button>';
    // (the box and the list share the list's column of the two-column pane: wrapped together where the list stood)
    const col = document.createElement('div');
    col.className = 'data-listcol';
    list.parentNode.insertBefore(col, list);
    col.appendChild(bar); col.appendChild(list);
    $('data-filter').oninput = e => { V.q = e.target.value; drawData(); };
    $('data-tick-all').onclick = () => { for (const f of S.dataShown || []) if (!f.official && !f.error && !f.tick){ f.tick = true; dataTickMasters(f); } drawData(); };
    $('data-tick-none').onclick = () => { for (const f of S.dataShown || []) if (!f.official && S.dataActive !== f.name) f.tick = false; drawData(); };
    const st = document.createElement('style');
    st.textContent = '.data-listcol{display:flex;flex-direction:column;min-height:0;min-width:0}.data-listcol>.list{flex:1;min-height:0}.data-filter{display:flex;gap:8px;align-items:center;margin:0 0 6px}.data-filter input{flex:1}#data-list th.sortable{cursor:pointer;user-select:none}#data-list th.sortable:hover{color:var(--text)}#data-list th .dsort{color:var(--accent);margin-left:4px}';
    document.head.appendChild(st);
  }
  const words = V.q.toLowerCase().split(/\s+/).filter(Boolean);
  const keep = f => words.every(w => w === 'ticked' ? f.tick : w === 'unticked' ? !f.tick : w === 'master' ? f.master : w === 'light' ? f.light :
    w === 'active' ? S.dataActive === f.name : w === 'on' ? f.on || f.official : w === 'off' ? !(f.on || f.official) : w === 'cc' ? f.cc :
    f.name.toLowerCase().includes(w) || (f.mod || '').toLowerCase().includes(w));
  let rows = S.data.map((f, i) => [f, i]).filter(([f]) => keep(f));
  const by = {name: ([f]) => f.name.toLowerCase(), status: ([f]) => dataStatus(f) || '~', tick: ([f]) => f.tick ? 0 : 1};
  if (V.sort && by[V.sort]) rows.sort((a, b) => { const x = by[V.sort](a), y = by[V.sort](b); return (x < y ? -1 : x > y ? 1 : a[1] - b[1]) * V.dir; });
  S.dataShown = rows.map(([f]) => f);
  const arrow = k => V.sort === k ? `<span class="dsort">${V.dir > 0 ? '▲' : '▼'}</span>` : '';
  list.innerHTML = '<table><colgroup><col style="width:34px"><col><col style="width:110px"></colgroup>' +
    `<tr><th class="sortable" data-s="tick" title="Ticked first (again: the other way; a third time: load order)">${arrow('tick') || '✓'}</th>` +
    `<th class="sortable" data-s="name" title="Sort by name (again: the other way; a third time: load order)">Filename${arrow('name')}</th>` +
    `<th class="sortable" data-s="status" title="Sort by status (again: the other way; a third time: load order)">Status${arrow('status')}</th></tr>` + rows.map(([f, i]) =>
    `<tr class="row${S.dataSel === i ? ' on' : ''}" data-i="${i}"><td><input type="checkbox" ${f.tick ? 'checked' : ''} ${f.official ? 'disabled' : ''}></td>` +
    `<td>${esc(f.name)}${dataFrom(f)}${f.master ? '<span class="tag">master</span>' : ''}${f.light ? '<span class="tag">light</span>' : ''}${S.dataActive === f.name ? '<span class="tag act">active</span>' : ''}</td>` +
    `<td class="mono">${dataStatus(f)}</td></tr>`).join('') + '</table>';
  $('data-count').textContent = rows.length === S.data.length ? S.data.length + ' files' : rows.length + ' of ' + S.data.length;
  for (const th of list.querySelectorAll('th.sortable')) th.onclick = () => {
    const k = th.dataset.s;
    if (V.sort !== k){ V.sort = k; V.dir = 1; } else if (V.dir > 0) V.dir = -1; else { V.sort = ''; V.dir = 1; }
    drawData();
  };
  for (const tr of $('data-list').querySelectorAll('tr.row')){
    const i = +tr.dataset.i, f = S.data[i];
    tr.onclick = e => {
      S.dataSel = i;
      if (e.target.type === 'checkbox'){ f.tick = e.target.checked; if (f.tick && dataTickMasters(f)){ drawData(); dataSide(f); return; } }
      mark($('data-list'), tr); dataSide(f);
    };
    tr.ondblclick = () => { if (!f.official){ f.tick = !f.tick; if (f.tick) dataTickMasters(f); drawData(); } };
  }
}
// (ticking a plugin ticks its masters too, theirs as well, as the CK does; a tester, 5 Dec 2026: "the masters for the
// plugin have to be selected manually". Unticking leaves them: they may be wanted for themselves.) Returns how many.
function dataTickMasters(f){
  const by = new Map(S.data.map(d => [d.name.toLowerCase(), d])), added = [], missing = [], seen = new Set();
  const walk = p => {
    for (const m of p.masters || []){
      const low = m.toLowerCase();
      if (seen.has(low)) continue;
      seen.add(low);
      const d = by.get(low);
      if (!d){ missing.push(m); continue; }
      if (!d.tick && !d.official){ d.tick = true; added.push(d.name); }
      walk(d);
    }
  };
  walk(f);
  if (added.length) toast('Ticked its master' + (added.length === 1 ? '' : 's') + ' too: ' + added.join(', '), 'ok');
  if (missing.length) toast(f.name + ' needs ' + missing.join(', ') + ", which isn't in the list: it won't load without " + (missing.length === 1 ? 'it' : 'them'), 'err');
  return added.length;
}
function dataSide(f){
  $('data-side').innerHTML = `<div style="font-size:14px;color:var(--accent2)">${esc(f.name)}</div>` +
    (f.error ? `<p class="err">${esc(f.error)}</p>` :
    `<div class="k">Author</div>${esc(f.author || '—')}<div class="k">Description</div>${esc(f.description || '—')}` +
    `<div class="k">Masters</div>${f.masters.length ? f.masters.map(esc).join('<br>') : '—'}` +
    `<div class="k">Kind</div>${f.master ? 'Master' : 'Plugin'}${f.light ? ', light (ESL)' : ''}${f.localized ? ', localized' : ''}` +
    (f.mod ? `<div class="k">From</div>${f.mod === 'Data folder' ? 'Skyrim\'s Data folder' : (S.source && S.source.folders ? 'the folder ' : 'the mod ') + esc(f.mod)}` : '') +
    `<div class="k">Size</div>${(f.size / 1048576).toFixed(1)} MB`);
}
$('data-activate').onclick = () => {
  const f = S.data[S.dataSel]; if (!f) return;
  if (f.official || f.cc){ toast(f.name + ' is one of the game\'s own files: it can\'t be the active file'); return; }
  S.dataActive = f.name; f.tick = true; dataTickMasters(f); drawData();
};
$('data-noactive').onclick = () => { S.dataActive = null; drawData(); };
// New Plugin: the ticked files load, with a new blank plugin as the active file, ready to edit (Save writes it)
$('data-new').onclick = async () => {
  const names = S.data.filter(f => f.tick && !f.official).map(f => f.name);
  const got = await askNewPlugin(names.length ? 'Its masters: the game and ' + names.length + ' ticked file' + (names.length === 1 ? '' : 's') + '.' : 'Its masters: the game and its DLC.');
  if (!got) return;
  $('data-modal').classList.remove('open');
  const body = {plugins: names, active: null, new_name: got.name, new_light: got.light};
  let r = await post('/api/load', body);
  if (r.error === 'unsaved'){
    const go = await ask('Unsaved edits', 'You have ' + r.edits.changed + ' changed and ' + r.edits.new + ' new things not saved. Starting a new plugin throws them away.', 'Throw them away');
    if (!go) return;
    r = await post('/api/load', Object.assign(body, {discard: true}));
  }
  if (r.error) return fail(r.error);
  toast(`New plugin ${got.name}: loading, then ready to edit. Save (Ctrl+S) writes it ${S.source && S.source.folders ? ('into ' + (S.source.folders.write_label || 'Data folder')) : (S.source && S.source.mo2) || viaMO2() ? 'as a mod of its own in MO2' : 'into Data'}`, 'ok', 7000);
};
$('data-cancel').onclick = () => $('data-modal').classList.remove('open');
addEventListener('keydown', e => {                 // (Esc closes it like every other dialog; Enter is OK)
  if (!$('data-modal').classList.contains('open') || document.querySelector('.dlg-back')) return;
  if (e.key === 'Escape'){ e.preventDefault(); $('data-cancel').click(); }
});
$('data-ok').onclick = async () => {
  const names = S.data.filter(f => f.tick && !f.official).map(f => f.name);
  $('data-modal').classList.remove('open');
  let r = await post('/api/load', {plugins: names, active: S.dataActive});
  if (r.error === 'unsaved'){
    const go = await ask('Unsaved edits', 'You have ' + r.edits.changed + ' changed and ' + r.edits.new + ' new things not saved. Loading other files throws them away.', 'Throw them away and load');
    if (!go) return;
    r = await post('/api/load', {plugins: names, active: S.dataActive, discard: true});
  }
  if (r.error) fail(r.error);
  S.reopenAfterLoad = S.openCell;
};

showWelcome(true);
poll();

// File › Show Data folder path: the path where it can be read, with Copy and Show in folder
function showDataPath(){
  const path = S.state && S.state.data;
  if (!path) return toast('No Data folder found yet: File › Data chooses one');
  const body = document.createElement('div');
  body.innerHTML = `<p class="note">The Data folder Skyforge reads the game from, and saves your plugin into.</p><input class="dlg-in selectable" readonly spellcheck="false">`;
  body.querySelector('input').value = path;
  dialog({title: 'Data folder', body, width: 560, buttons: [['Close', null], ['Copy', () => { copyText(path, 'the Data folder path'); return null; }, true]],
          onOpen: back => { const i = back.querySelector('.dlg-in'); i.focus(); i.select(); }});
}
