// ---------- the Changes panel (after MWWS's "My mod"): every unsaved change by kind, go-to and take back ----------
// A row goes to what it is (opens the record, selects the thing in its cell, opens the place); its × takes that
// change back (one Undo). Refreshed whenever the edits change.
const chBox = document.createElement('div');
chBox.className = 'chg';
panel('changes', 'Changes', 'layers', chBox, [['refresh', 'Read again', () => chDraw()]]);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('changes')) && !DOCK.layout.float.changes &&
    !DOCK.layout.closed.includes('changes')) DOCK.layout.right.panels.push('changes');
const CH = {fold: new Set(JSON.parse(localStorage.getItem('skyforge-changes-fold') || '[]'))};
async function chDraw(){
  if (!chBox.isConnected) return;
  let d;
  try { d = await get('/api/changes'); } catch (e) { return; }
  if (!d.groups.length){ chBox.innerHTML = '<div class="empty-note">No unsaved changes. Everything since the last Save shows here, each with a way back.</div>'; return; }
  chBox.innerHTML = d.groups.map(g => `<div class="chg-g${CH.fold.has(g.group) ? ' folded' : ''}" data-g="${esc(g.group)}">` +
    `<div class="chg-h">${icon('down')}<b>${esc(g.group)}</b><em>${g.rows.length}</em></div><div class="chg-rows">` +
    g.rows.map((r, i) => `<div class="chg-r" data-i="${i}" title="${esc(r.key)}"><span class="chg-l">${esc(r.label || r.key)}</span>` +
      `<span class="chg-s">${esc(r.sub || '')}</span><button class="ib" data-drop="${esc(r.key)}" title="Take this change back">${icon('x')}</button></div>`).join('') +
    `</div></div>`).join('');
  for (const h of chBox.querySelectorAll('.chg-h')) h.onclick = () => {
    const g = h.parentElement.dataset.g; CH.fold.has(g) ? CH.fold.delete(g) : CH.fold.add(g);
    localStorage.setItem('skyforge-changes-fold', JSON.stringify([...CH.fold])); h.parentElement.classList.toggle('folded');
  };
  for (const gEl of chBox.querySelectorAll('.chg-g')){
    const g = d.groups.find(x => x.group === gEl.dataset.g);
    for (const r of gEl.querySelectorAll('.chg-r')) r.onclick = async e => {
      if (e.target.closest('[data-drop]')) return;
      const row = g.rows[+r.dataset.i], go = row.go;
      if (go.kind === 'record'){ openPanel('record'); showRecord(go.key); }
      else if (go.kind === 'place') openCellView(go.key);
      else if (go.kind === 'thing'){
        if (go.cell && S.openCell !== go.cell && !(OUT.world && W.byKey.has(go.key))) await openCellView(go.cell);
        if (W.byKey.has(go.key)){ select([go.key]); focusSel(); }
        else if (row.sub.startsWith('removed')) toast('It\'s removed: View › Deleted references shows it');
      }
    };
  }
  for (const b of chBox.querySelectorAll('[data-drop]')) b.onclick = async e => {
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
