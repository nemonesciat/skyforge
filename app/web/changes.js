// ---------- the Changes panel (after MWWS's "My mod"): every unsaved change by kind, go-to and take back ----------
// A row goes to what it is (opens the record, selects the thing in its cell, opens the place); its × takes that
// change back (one Undo). Refreshed whenever the edits change. "In the plugin" (a tester, 29 Nov 2026: earlier saves
// too) lists what the saved plugin holds, kind by kind, read from the file (server plugin_contents).
const chBox = document.createElement('div');
chBox.className = 'chg-pane';
chBox.innerHTML = `<div class="chg-sw"><button data-v="unsaved" title="What changed since the last Save, each with a way back">Unsaved</button>` +
  `<button data-v="plugin" title="Everything the plugin holds as saved: worldspaces, cells, records by kind">In the plugin</button></div><div class="chg"></div>`;
const chList = chBox.querySelector('.chg');
panel('changes', 'Changes', 'layers', chBox, [['refresh', 'Read again', () => chDraw()]]);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('changes')) && !DOCK.layout.float.changes &&
    !DOCK.layout.closed.includes('changes')) DOCK.layout.right.panels.push('changes');
const CH = {fold: new Set(JSON.parse(localStorage.getItem('skyforge-changes-fold') || '[]')),
            pfold: new Set(JSON.parse(localStorage.getItem('skyforge-contents-fold') || 'null') || ['*']),
            popen: new Set(),         // (cells opened in In the plugin, to their own things)
            view: localStorage.getItem('skyforge-changes-view') === 'plugin' ? 'plugin' : 'unsaved'};
for (const b of chBox.querySelectorAll('.chg-sw button')) b.onclick = () => {
  if (CH.view !== b.dataset.v && CH.sel) CH.sel.clear(); CH.view = b.dataset.v; localStorage.setItem('skyforge-changes-view', CH.view); chDraw();
};
// (a group's header folds it, remembered; in the plugin every group starts folded ('*'), its counts saying enough)
function chFold(h, set, store){
  const g = h.parentElement.dataset.g, all = set.has('*');
  const folded = h.parentElement.classList.toggle('folded');
  if (all){ set.delete('*'); for (const x of chList.querySelectorAll('.chg-g')) if (x.dataset.g !== g) set.add(x.dataset.g); }
  if (folded) set.add(g); else set.delete(g);
  localStorage.setItem(store, JSON.stringify([...set]));
}
async function chPlugin(){
  let d;
  try { d = await get('/api/plugin/contents'); } catch (e) { return; }
  if (CH.view !== 'plugin') return;
  if (!d.saved){
    chList.innerHTML = '<div class="empty-note">' + (d.name ? esc(d.name) + ' isn’t saved yet: what it holds shows here after Save.' : 'No plugin open: File › Data picks one.') + '</div>';
    return;
  }
  const folded = g => CH.pfold.has('*') || CH.pfold.has(g);
  chList.innerHTML = `<div class="chg-top" title="${esc(d.name)} as saved (unsaved changes aren't in it yet)">${esc(d.name)} · ${d.total.toLocaleString()} records</div>` +
    (d.groups.length ? '' : '<div class="empty-note">The plugin holds nothing yet.</div>') +
    d.groups.map(g => `<div class="chg-g${folded(g.group) ? ' folded' : ''}" data-g="${esc(g.group)}">` +
    `<div class="chg-h" title="${esc(g.sub)}">${icon('down')}<b>${esc(g.group)}</b><span class="chg-hs">${esc(g.sub)}</span><em>${g.n.toLocaleString()}</em></div><div class="chg-rows">` +
    g.rows.map((r, i) => `<div class="chg-r chg-r2" data-i="${i}"${r.go && r.go.key ? ` data-k="${esc(r.go.key)}"` : ''} title="${esc(r.key)}"><span class="chg-l">${esc(r.label || r.key)}</span>` +
      `<span class="chg-s">${esc(r.sub || '')}</span></div>`).join('') +
    (g.more ? `<div class="chg-more" title="Find the rest by name in the Object Window or the Cell View">… ${g.more.toLocaleString()} more</div>` : '') +
    `</div></div>`).join('');
  for (const h of chList.querySelectorAll('.chg-h')) h.onclick = () => chFold(h, CH.pfold, 'skyforge-contents-fold');
  CH.go = new Map(d.groups.flatMap(g => g.rows.filter(r => r.go && r.go.key).map(r => [r.go.key, r.go])));
  CH.pname = d.name;
  for (const gEl of chList.querySelectorAll('.chg-g')){
    const g = d.groups.find(x => x.group === gEl.dataset.g);
    for (const r of gEl.querySelectorAll('.chg-r')){
      const go = g.rows[+r.dataset.i].go;
      r.onclick = e => {
        if (e.ctrlKey || e.metaKey || e.shiftKey || CH.dragged) return;
        if (go.kind === 'record') showRecord(go.key);         // (shown behind: this list stays in front)
        else if (go.kind === 'place' && go.key) openCellView(go.key);
        else if (go.kind === 'world') worldProps(go.key);
      };
      r.oncontextmenu = e => {
        e.preventDefault();
        if (CH.sel.size > 1 && CH.sel.has(r.dataset.k)) return cmShow(e, chSelEntries());
        const row = g.rows[+r.dataset.i], E = chEntries(row, null);
        // (the CK's File Details › Ignore: any record, a cell or a world with everything in it, a topic with its
        // responses; testers, 6 Dec 2026: topics and cells had no way out of the plugin)
        if ((go.kind === 'record' || go.kind === 'place' || go.kind === 'world') && go.key)
          E.push({label: 'Take out of the plugin…', icon: 'trash', danger: true, run: () => chTakeOut(row, d.name,
            go.kind !== 'record' || ['CELL', 'WRLD', 'DIAL'].includes(g.type) || g.group === 'Worldspaces' || g.group === 'Cells')});
        cmShow(e, E);
      };
      // (a cell: ▸ opens the plugin's own things in it under the row, a tester's ask; each goes to its thing)
      if (go.kind === 'place' && go.key){
        const t = document.createElement('span');
        t.className = 'chg-tw'; t.title = 'What the plugin places or changes here';
        t.innerHTML = icon(CH.popen.has(go.key) ? 'down' : 'chev');
        t.onclick = e => { e.stopPropagation(); CH.popen.has(go.key) ? CH.popen.delete(go.key) : CH.popen.add(go.key); chPlugin(); };
        r.prepend(t);
        if (CH.popen.has(go.key)) chCellThings(r, go.key);
      }
    }
  }
  chPaint();
}
// (one cell's own things, under its row: from the saved plugin, as the rest of In the plugin)
async function chCellThings(row, cell){
  let d;
  try { d = await get('/api/plugin/cell?cell=' + encodeURIComponent(cell)); } catch (e) { return; }
  if (!row.isConnected) return;
  const box = document.createElement('div');
  box.className = 'chg-sub';
  box.innerHTML = (d.rows || []).map((r, i) => `<div class="chg-r chg-r3" data-i="${i}"${r.go && r.go.key ? ` data-k="${esc(r.go.key)}"` : ''} title="${esc(r.key)}"><span class="chg-l">${esc(r.label)}</span><span class="chg-s">${esc(r.sub)}</span></div>`).join('') +
    (d.more ? `<div class="chg-more">… ${d.more.toLocaleString()} more</div>` : '') + (d.rows && d.rows.length ? '' : '<div class="chg-more">Nothing of its own here.</div>');
  row.after(box);
  box.querySelectorAll('.chg-r').forEach(el => {
    const r = d.rows[+el.dataset.i];
    if (r.go && r.go.key) (CH.go = CH.go || new Map()).set(r.go.key, r.go);
    el.onclick = e => { if (!(e.ctrlKey || e.metaKey || e.shiftKey || CH.dragged)) chEntries(r, null)[0].run(); };  // (Go to it)
    el.oncontextmenu = e => {
      e.preventDefault();
      if (CH.sel.size > 1 && CH.sel.has(el.dataset.k)) return cmShow(e, chSelEntries());
      const E = chEntries(r, null);
      E.push({label: 'Take out of the plugin…', icon: 'trash', danger: true, run: () => chTakeOut(r, S.state && S.state.active || 'the plugin')});
      cmShow(e, E);
    };
  });
  chPaint();
}
// several taken out of the plugin at once (the In the plugin view's selection: a tester, 7 Dec 2026, with 133 grass
// clumps placed in one cell)
async function chTakeOutMany(keys){
  const plugin = CH.pname || (S.state && S.state.active) || 'the plugin';
  if (S.edits && S.edits.dirty) return fail('Save or undo your changes first: the plugin is loaded again afterwards');
  const go = await ask('Take ' + keys.length + ' out of ' + plugin, `${keys.length} records leave ${plugin}; a cell or world taken out takes everything the plugin has in it too. The file is written again; the old one goes to Skyforge's backups (File › Earlier versions puts it back).`, 'Take them out', 'Cancel');
  if (!go) return;
  const r = await post('/api/plugin/takeout', {keys});
  if (r.error) return fail(r.error);
  CH.sel.clear();
  await busy('Loading again without ' + keys.length + ' records', async () => {
    for (let i = 0; i < 900; i++){ await new Promise(res => setTimeout(res, 700)); const st = await get('/api/state'); if (!st.loading) break; }
  });
  toast(keys.length + ' taken out of ' + plugin + ' (the old file is in backups)', 'ok');
  if (typeof afterLoad === 'function') afterLoad();
  chDraw();
}
// (a row's right-click: a left click keeps Changes in front, as a tester asked; Open the record brings Record forward)
// Take out of the plugin (CK parity, 3 Dec 2026: File Details › Ignore): the record leaves the saved file, which is
// written again (the old one kept in backups, so File › Earlier versions brings it back), then the game loads again.
async function chTakeOut(row, plugin, holds){
  if (S.edits && S.edits.dirty) return fail('Save or undo your changes first: the plugin is loaded again afterwards');
  const all = holds ? ' Everything the plugin has in it goes too (things placed or changed there, a topic’s responses).' : '';
  const go = await ask('Take out of ' + plugin, `${row.label || row.key} leaves ${plugin} (${row.sub}).${all} The file is written again; the old one goes to Skyforge's backups (File › Earlier versions puts it back).`, 'Take it out', 'Cancel');
  if (!go) return;
  const r = await post('/api/plugin/takeout', {keys: [row.go.key]});
  if (r.error) return fail(r.error);
  await busy('Loading again without ' + (row.label || row.key), async () => {
    for (let i = 0; i < 900; i++){ await new Promise(res => setTimeout(res, 700)); const st = await get('/api/state'); if (!st.loading) break; }
  });
  toast('Taken out of ' + plugin + ' (the old file is in backups)', 'ok');
  if (typeof afterLoad === 'function') afterLoad();
  chDraw();
}
function chEntries(row, drop){
  const go = row.go || {}, E = [];
  if (go.kind === 'thing') E.push({label: 'Go to it', icon: 'focus', quick: true, run: async () => {
    if (go.cell && S.openCell !== go.cell && !(OUT.world && W.byKey.has(go.key))) await openCellView(go.cell);
    if (W.byKey.has(go.key)){ select([go.key]); focusSel(); }
  }});
  if (go.kind === 'place' && go.key) E.push({label: 'Open the place', icon: 'door', quick: true, run: () => openCellView(go.key)});
  if (go.kind === 'world') E.push({label: 'World properties', icon: 'map', quick: true, run: () => worldProps(go.key)});
  if (go.kind === 'thing' || go.kind === 'record')
    E.push({label: 'Open the record', icon: 'record', quick: true, run: () => { openPanel('record'); showRecord(go.key); }});
  if (drop) E.push({label: 'Take this change back', icon: 'x', run: () => drop.click()});
  return E;
}
async function chDraw(){
  if (!chBox.isConnected) return;
  for (const b of chBox.querySelectorAll('.chg-sw button')) b.classList.toggle('on', b.dataset.v === CH.view);
  if (CH.view === 'plugin'){ CH.sig = null; return chPlugin(); }
  let d;
  try { d = await get('/api/changes'); } catch (e) { return; }
  if (CH.view !== 'unsaved') return;
  // (the same list as drawn: left alone, so a press, a drag or a Shift+click under way keeps its rows; the edits'
  // summary comes round every few seconds and had redrawn it each time)
  const sig = JSON.stringify(d.groups) + '|' + [...CH.fold].join(',');
  if (sig === CH.sig && chList.querySelector('.chg-g')) return;
  CH.sig = sig;
  if (!d.groups.length){ chList.innerHTML = '<div class="empty-note">No unsaved changes. Everything since the last Save shows here, each with a way back.</div>'; return; }
  chList.innerHTML = d.groups.map(g => `<div class="chg-g${CH.fold.has(g.group) ? ' folded' : ''}" data-g="${esc(g.group)}">` +
    `<div class="chg-h">${icon('down')}<b>${esc(g.group)}</b><em>${g.rows.length}</em></div><div class="chg-rows">` +
    g.rows.map((r, i) => `<div class="chg-r" data-i="${i}" data-k="${esc(r.key)}" title="${esc(r.key)}"><span class="chg-l">${esc(r.label || r.key)}</span>` +
      `<span class="chg-s">${esc(r.sub || '')}</span><button class="ib" data-drop="${esc(r.key)}" title="Take this change back">${icon('x')}</button></div>`).join('') +
    `</div></div>`).join('');
  for (const h of chList.querySelectorAll('.chg-h')) h.onclick = () => chFold(h, CH.fold, 'skyforge-changes-fold');
  for (const gEl of chList.querySelectorAll('.chg-g')){
    const g = d.groups.find(x => x.group === gEl.dataset.g);
    for (const r of gEl.querySelectorAll('.chg-r')) r.oncontextmenu = e => {
      e.preventDefault();
      if (CH.sel.size > 1 && CH.sel.has(r.dataset.k)) return cmShow(e, chSelEntries());
      cmShow(e, chEntries(g.rows[+r.dataset.i], r.querySelector('[data-drop]')).concat(chSelEntries()));
    };
    for (const r of gEl.querySelectorAll('.chg-r')) r.onclick = async e => {
      if (e.target.closest('[data-drop]') || e.ctrlKey || e.metaKey || e.shiftKey || CH.dragged) return;
      const row = g.rows[+r.dataset.i], go = row.go;
      if (go.kind === 'record') showRecord(go.key);           // (shown behind: Changes stays in front)
      else if (go.kind === 'place') openCellView(go.key);
      else if (go.kind === 'world') worldProps(go.key);
      else if (go.kind === 'header') pluginDetails();
      else if (go.kind === 'flow'){              // (a cell's painted water flow: there, with the Water flow card)
        if (!W.outdoors) return toast('Open the world it is in first');
        const [x, y] = go.cell.split(',').map(Number);
        W.cam.position.set(x * 4096 + 2048, y * 4096 + 2048, W.cam.position.z);
        if (typeof wfOpen === 'function') wfOpen();
      }
      else if (go.kind === 'thing'){
        if (go.cell && S.openCell !== go.cell && !(OUT.world && W.byKey.has(go.key))) await openCellView(go.cell);
        if (W.byKey.has(go.key)){ select([go.key]); focusSel(); }
        else if (row.sub.startsWith('removed')) toast('It\'s removed: View › Deleted references shows it');
      }
    };
  }
  for (const b of chList.querySelectorAll('[data-drop]')) b.onclick = async e => {
    e.stopPropagation();
    // (the × of a selected row takes back the whole selection)
    if (CH.sel.size > 1 && CH.sel.has(b.dataset.drop)) return chTakeBack([...CH.sel]);
    const got = await post('/api/changes/drop', {keys: [b.dataset.drop]});
    if (got.error) return fail(got.error);
    showEdits(got.edits);
    if (S.openCell) refresh();
  };
  CH.go = new Map(d.groups.flatMap(g => g.rows.map(r => [r.key, r.go || {}])));
  const have = new Set(d.groups.flatMap(g => g.rows.map(r => r.key)));
  for (const k of [...CH.sel]) if (!have.has(k)) CH.sel.delete(k);
  chPaint();
}

// ---------- several rows at once (a tester, 4 Dec 2026: "multiple select on Changes Window and ... mouse click to
// block it"): Ctrl+click adds or takes away a row, Shift+click a run from the last one clicked, a press dragged over
// rows selects them as a block (Ctrl keeps what was selected). The bar on top, a selected row's ×, Delete or
// right-click take them all back as one Undo; Esc or None clears; Ctrl+A selects every shown row. ----------
CH.sel = new Set(); CH.anchor = null; CH.drag = null; CH.dragged = false;
function chShown(){ return [...chList.querySelectorAll('.chg-r[data-k]')].filter(r => r.offsetParent !== null); }
function chPaint(){
  for (const r of chList.querySelectorAll('.chg-r[data-k]')) r.classList.toggle('sel', CH.sel.has(r.dataset.k));
  // (the bar stays while there are changes, its buttons off below two, so the list never moves as rows are picked)
  let bar = chList.querySelector('.chg-bar');
  if (!chList.querySelector('.chg-r[data-k]')){ if (bar) bar.remove(); return; }
  if (bar && bar.dataset.v !== CH.view){ bar.remove(); bar = null; }
  if (!bar && CH.view === 'plugin'){
    bar = document.createElement('div'); bar.className = 'chg-bar'; bar.dataset.v = 'plugin';
    bar.innerHTML = '<span></span><button class="btn" data-a="out" title="Take every selected record out of the saved plugin (Delete)">Take out</button>' +
      '<button class="btn" data-a="none" title="Select none (Esc)">None</button>';
    bar.querySelector('[data-a=out]').onclick = () => chTakeOutMany([...CH.sel]);
    bar.querySelector('[data-a=none]').onclick = () => { CH.sel.clear(); chPaint(); };
    const top = chList.querySelector('.chg-top');
    top ? top.after(bar) : chList.prepend(bar);
  }
  if (!bar){
    bar = document.createElement('div'); bar.className = 'chg-bar'; bar.dataset.v = 'unsaved';
    bar.innerHTML = '<span></span><button class="btn" data-a="back" title="Take every selected change back: one Undo (Delete)">Take back</button>' +
      '<button class="btn" data-a="none" title="Select none (Esc)">None</button>';
    bar.querySelector('[data-a=back]').onclick = () => chTakeBack([...CH.sel]);
    bar.querySelector('[data-a=none]').onclick = () => { CH.sel.clear(); chPaint(); };
    chList.prepend(bar);
  }
  const many = CH.sel.size > 1;
  bar.querySelector('span').textContent = many ? CH.sel.size + ' selected' : 'Drag, Ctrl or Shift+click: several';
  bar.querySelector('span').title = 'Drag over rows to select a block; Ctrl+click adds or takes away one, Shift+click a run, Ctrl+A all';
  bar.classList.toggle('few', !many);
  for (const b of bar.querySelectorAll('button')) b.disabled = !many;
}
// (several rows picked: the things among them that are in the view get selected there too, so they can be moved,
// turned, put on the ground or changed together, a tester's ask, 4 Dec 2026: "can only remove, can't move them")
function chSyncView(){
  if (!CH.go || CH.sel.size < 2) return;
  const keys = [...CH.sel].map(k => CH.go.get(k)).filter(go => go && go.kind === 'thing' && W.byKey.has(go.key)).map(go => go.key);
  if (!keys.length) return;
  if (typeof FR_DOWN !== 'undefined') FR_DOWN = {el: chBox, t: performance.now(), pan: 'changes'};
  select(keys);
  const away = [...CH.sel].filter(k => { const go = CH.go.get(k); return go && go.kind === 'thing' && !W.byKey.has(go.key); }).length;
  const bar = chList.querySelector('.chg-bar span');
  if (bar) bar.textContent = CH.sel.size + ' selected · ' + keys.length + ' in the view' + (away ? ' (' + away + ' elsewhere)' : '');
}
// (rows by their keys, so a redraw in between doesn't lose them)
function chRange(a, b, keep){
  const rows = chShown(), at = x => rows.findIndex(r => r.dataset.k === (typeof x === 'string' ? x : x && x.dataset.k));
  const i = at(a), j = at(b);
  if (i < 0 || j < 0) return;
  const s = new Set(keep || []);
  for (let k = Math.min(i, j); k <= Math.max(i, j); k++) s.add(rows[k].dataset.k);
  CH.sel = s;
}
function chSelEntries(){
  const E = [];
  if (CH.sel.size > 1 && CH.view === 'plugin') E.push({label: 'Take ' + CH.sel.size + ' out of the plugin…', icon: 'trash', danger: true, run: () => chTakeOutMany([...CH.sel])},
    {label: 'Select none', icon: 'x', run: () => { CH.sel.clear(); chPaint(); }});
  else if (CH.sel.size > 1) E.push({label: 'Take back ' + CH.sel.size + ' changes', icon: 'x', quick: true, run: () => chTakeBack([...CH.sel])},
    {label: 'Select none', icon: 'x', run: () => { CH.sel.clear(); chPaint(); }});
  E.push({label: 'Select all', icon: 'check', run: () => { CH.sel = new Set(chShown().map(r => r.dataset.k)); chPaint(); chSyncView(); }});
  return E;
}
// (new records and new places go through their own delete, one at a time: the rest together)
async function chTakeBack(keys){
  const own = keys.filter(k => k.startsWith('%+R') || k.startsWith('+C')), plain = keys.filter(k => !own.includes(k));
  const one = plain.length ? plain : own.length === 1 ? own : [];
  if (!one.length) return toast('New records and new places are taken back one at a time: each one\'s own ×', 'warn');
  const got = await post('/api/changes/drop', {keys: one});
  if (got.error) return fail(got.error);
  CH.sel.clear();
  showEdits(got.edits);
  if (S.openCell) refresh();
  if (plain.length && own.length) toast(own.length + ' new record' + (own.length > 1 ? 's or places are' : ' or place is') + ' left: take each back with its own ×', 'warn', 6000);
}
chList.tabIndex = 0;
chList.addEventListener('pointerdown', e => {
  const r = e.target.closest('.chg-r[data-k]');
  if (e.button !== 0 || !r || e.target.closest('[data-drop]') || e.target.closest('.chg-tw')) return;
  CH.dragged = false;
  if (e.shiftKey && CH.anchor) chRange(CH.anchor, r, (e.ctrlKey || e.metaKey) ? CH.sel : null);
  else if (e.ctrlKey || e.metaKey){ CH.sel.has(r.dataset.k) ? CH.sel.delete(r.dataset.k) : CH.sel.add(r.dataset.k); CH.anchor = r.dataset.k; }
  else { CH.sel = new Set([r.dataset.k]); CH.anchor = r.dataset.k; }
  if (!e.shiftKey) CH.drag = {from: r.dataset.k, keep: (e.ctrlKey || e.metaKey) ? new Set(CH.sel) : null};
  chPaint();
  if (e.ctrlKey || e.metaKey || e.shiftKey) chSyncView();
});
chList.addEventListener('pointerover', e => {
  const d = CH.drag; if (!d || !(e.buttons & 1)) return;
  const r = e.target.closest('.chg-r[data-k]');
  if (!r || r.dataset.k === d.from && !CH.dragged) return;
  CH.dragged = true; chList.classList.add('dragging');
  chRange(d.from, r, d.keep); chPaint();
});
addEventListener('pointerup', () => {
  if (!CH.drag) return;
  CH.drag = null; chList.classList.remove('dragging');
  if (CH.dragged) chSyncView();
  setTimeout(() => { CH.dragged = false; }, 0);       // (after this press's click, which a drag doesn't follow)
});
chList.addEventListener('keydown', e => {
  if (e.key === 'Delete' && CH.sel.size){ e.preventDefault(); e.stopPropagation(); CH.view === 'plugin' ? chTakeOutMany([...CH.sel]) : chTakeBack([...CH.sel]); }
  else if (e.key === 'Escape' && CH.sel.size){ e.preventDefault(); e.stopPropagation(); CH.sel.clear(); chPaint(); }
  else if ((e.ctrlKey || e.metaKey) && (e.key || '').toLowerCase() === 'a'){ e.preventDefault(); e.stopPropagation(); CH.sel = new Set(chShown().map(r => r.dataset.k)); chPaint(); chSyncView(); }
});
{
  const _edits = showEdits;
  let t;
  showEdits = e => { _edits(e); clearTimeout(t); t = setTimeout(chDraw, 250); };
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.splice(3, 0, {label: 'Changes', run: () => { openPanel('changes'); chDraw(); }});
  dockPlace();
  setTimeout(chDraw, 1500);
}
