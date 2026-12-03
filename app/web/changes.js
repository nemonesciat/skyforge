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
  CH.view = b.dataset.v; localStorage.setItem('skyforge-changes-view', CH.view); chDraw();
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
    g.rows.map((r, i) => `<div class="chg-r chg-r2" data-i="${i}" title="${esc(r.key)}"><span class="chg-l">${esc(r.label || r.key)}</span>` +
      `<span class="chg-s">${esc(r.sub || '')}</span></div>`).join('') +
    (g.more ? `<div class="chg-more" title="Find the rest by name in the Object Window or the Cell View">… ${g.more.toLocaleString()} more</div>` : '') +
    `</div></div>`).join('');
  for (const h of chList.querySelectorAll('.chg-h')) h.onclick = () => chFold(h, CH.pfold, 'skyforge-contents-fold');
  for (const gEl of chList.querySelectorAll('.chg-g')){
    const g = d.groups.find(x => x.group === gEl.dataset.g);
    for (const r of gEl.querySelectorAll('.chg-r')){
      const go = g.rows[+r.dataset.i].go;
      r.onclick = () => {
        if (go.kind === 'record') showRecord(go.key);         // (shown behind: this list stays in front)
        else if (go.kind === 'place' && go.key) openCellView(go.key);
        else if (go.kind === 'world') worldProps(go.key);
      };
      r.oncontextmenu = e => {
        e.preventDefault();
        const row = g.rows[+r.dataset.i], E = chEntries(row, null);
        // (a record, not a cell or world: the CK's File Details › Ignore)
        if (go.kind === 'record' && g.group !== 'Worldspaces' && !['CELL', 'WRLD', 'DIAL'].includes(g.type))
          E.push({label: 'Take out of the plugin…', icon: 'trash', danger: true, run: () => chTakeOut(row, d.name)});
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
}
// (one cell's own things, under its row: from the saved plugin, as the rest of In the plugin)
async function chCellThings(row, cell){
  let d;
  try { d = await get('/api/plugin/cell?cell=' + encodeURIComponent(cell)); } catch (e) { return; }
  if (!row.isConnected) return;
  const box = document.createElement('div');
  box.className = 'chg-sub';
  box.innerHTML = (d.rows || []).map((r, i) => `<div class="chg-r chg-r3" data-i="${i}" title="${esc(r.key)}"><span class="chg-l">${esc(r.label)}</span><span class="chg-s">${esc(r.sub)}</span></div>`).join('') +
    (d.more ? `<div class="chg-more">… ${d.more.toLocaleString()} more</div>` : '') + (d.rows && d.rows.length ? '' : '<div class="chg-more">Nothing of its own here.</div>');
  row.after(box);
  box.querySelectorAll('.chg-r').forEach(el => {
    const r = d.rows[+el.dataset.i];
    el.onclick = () => chEntries(r, null)[0].run();          // (Go to it)
    el.oncontextmenu = e => { e.preventDefault(); cmShow(e, chEntries(r, null)); };
  });
}
// (a row's right-click: a left click keeps Changes in front, as a tester asked; Open the record brings Record forward)
// Take out of the plugin (CK parity, 3 Dec 2026: File Details › Ignore): the record leaves the saved file, which is
// written again (the old one kept in backups, so File › Earlier versions brings it back), then the game loads again.
async function chTakeOut(row, plugin){
  if (S.edits && S.edits.dirty) return fail('Save or undo your changes first: the plugin is loaded again afterwards');
  const go = await ask('Take out of ' + plugin, `${row.label || row.key} leaves ${plugin} (${row.sub}). The file is written again; the old one goes to Skyforge's backups (File › Earlier versions puts it back).`, 'Take it out', 'Cancel');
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
  if (CH.view === 'plugin') return chPlugin();
  let d;
  try { d = await get('/api/changes'); } catch (e) { return; }
  if (CH.view !== 'unsaved') return;
  if (!d.groups.length){ chList.innerHTML = '<div class="empty-note">No unsaved changes. Everything since the last Save shows here, each with a way back.</div>'; return; }
  chList.innerHTML = d.groups.map(g => `<div class="chg-g${CH.fold.has(g.group) ? ' folded' : ''}" data-g="${esc(g.group)}">` +
    `<div class="chg-h">${icon('down')}<b>${esc(g.group)}</b><em>${g.rows.length}</em></div><div class="chg-rows">` +
    g.rows.map((r, i) => `<div class="chg-r" data-i="${i}" title="${esc(r.key)}"><span class="chg-l">${esc(r.label || r.key)}</span>` +
      `<span class="chg-s">${esc(r.sub || '')}</span><button class="ib" data-drop="${esc(r.key)}" title="Take this change back">${icon('x')}</button></div>`).join('') +
    `</div></div>`).join('');
  for (const h of chList.querySelectorAll('.chg-h')) h.onclick = () => chFold(h, CH.fold, 'skyforge-changes-fold');
  for (const gEl of chList.querySelectorAll('.chg-g')){
    const g = d.groups.find(x => x.group === gEl.dataset.g);
    for (const r of gEl.querySelectorAll('.chg-r')) r.oncontextmenu = e => {
      e.preventDefault(); cmShow(e, chEntries(g.rows[+r.dataset.i], r.querySelector('[data-drop]')));
    };
    for (const r of gEl.querySelectorAll('.chg-r')) r.onclick = async e => {
      if (e.target.closest('[data-drop]')) return;
      const row = g.rows[+r.dataset.i], go = row.go;
      if (go.kind === 'record') showRecord(go.key);           // (shown behind: Changes stays in front)
      else if (go.kind === 'place') openCellView(go.key);
      else if (go.kind === 'world') worldProps(go.key);
      else if (go.kind === 'thing'){
        if (go.cell && S.openCell !== go.cell && !(OUT.world && W.byKey.has(go.key))) await openCellView(go.cell);
        if (W.byKey.has(go.key)){ select([go.key]); focusSel(); }
        else if (row.sub.startsWith('removed')) toast('It\'s removed: View › Deleted references shows it');
      }
    };
  }
  for (const b of chList.querySelectorAll('[data-drop]')) b.onclick = async e => {
    e.stopPropagation();
    const got = await post('/api/changes/drop', {keys: [b.dataset.drop]});
    if (got.error) return fail(got.error);
    showEdits(got.edits);
    if (S.openCell) refresh();
  };
}
{
  const _edits = showEdits;
  let t;
  showEdits = e => { _edits(e); clearTimeout(t); t = setTimeout(chDraw, 250); };
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.splice(3, 0, {label: 'Changes', run: () => { openPanel('changes'); chDraw(); }});
  dockPlace();
  setTimeout(chDraw, 1500);
}
