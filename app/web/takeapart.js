// ---------- Take apart (after prefabs.js): a placed static collection or merged mesh back into its pieces ----------
// Right-click › Take apart, World › Take apart, the Prefabs panel's button, Ctrl+Shift+B. The one reference is replaced
// by its pieces where they stood (base, place, turn, scale), one Undo, the pieces left selected. A static collection
// keeps its parts in its record (any SCOL, also another tool's); a merged mesh's pieces are kept by Skyforge when it's
// made (takeapart.py), so one merged before that can't be taken apart: said plainly. A record nothing uses any more
// is offered for removal (its own Undo); its mesh file is never deleted.
const TA = {models: new Set(), old: new Set()};
function taNorm(m){ m = (m || '').replace(/\//g, '\\').replace(/^\\+/, '').toLowerCase(); return m.startsWith('meshes\\') ? m : 'meshes\\' + m; }
async function taKnown(){
  try { const r = await get('/api/takeapart/known'); TA.models = new Set(r.models); TA.old = new Set(r.old); } catch (e) { /* (menus just show less) */ }
}
// what the selection holds that Take apart can act on (a merged mesh made before the pieces were kept counts: it says why)
function taSel(){
  return selThingsNow().filter(t => t.type === 'SCOL' || (t.model && (TA.models.has(taNorm(t.model)) || TA.old.has(taNorm(t.model)))));
}
function taInGroups(oldKey, keys){
  // (a thing that was in a group (Ctrl+G): its pieces join that group, and the group keeps it for an Undo)
  try {
    const all = groupsAll();
    let hit = false;
    for (const g of all) if (g.keys.includes(oldKey)){ g.keys = g.keys.concat(keys.filter(k => !g.keys.includes(k))); hit = true; }
    if (hit) localStorage.setItem(groupsKey(), JSON.stringify(all));
  } catch (e) { /* (no groups here) */ }
}
async function taApart(){
  const ts = taSel();
  if (!ts.length){ toast('Select a static collection or a merged mesh first'); return; }
  const r = await busy('Taking apart', () => post('/api/takeapart', {keys: ts.map(t => t.key)}));
  if (r.error) return fail(r.error);
  if (r.edits) showEdits(r.edits);
  for (const d of r.done) taInGroups(d.key, d.pieces);
  await refresh(r.keys);
  selectOnly(r.keys.filter(k => W.byKey.has(k)));      // (the pieces alone, not the rest of a group they joined)
  const n = r.keys.length;
  toast(r.done.length === 1 ? `Took ${r.done[0].edid} apart: ${n} piece${n === 1 ? '' : 's'} back where they stood (one Undo)`
    : `Took ${r.done.length} apart: ${n} pieces back where they stood (one Undo)`, 'ok', 5000);
  for (const s of r.skipped || []) toast(s, 'info', 7000);
  if (typeof objectsChanged === 'function') objectsChanged();
  for (const u of r.unused || []) await taOfferRemove(u);
  taKnown();
}
async function taOfferRemove(u){
  const what = u.kind === 'scol' ? 'static collection' : 'merged mesh';
  const mesh = u.mesh ? (u.saved
    ? `Its mesh stays where it is: <code style="word-break:break-all">${esc(u.mesh)}</code> (Skyforge never deletes a mesh it wrote: something else may use it).`
    : `Its mesh is in Skyforge's cache (<code style="word-break:break-all">${esc(u.mesh)}</code>) and is written beside the plugin at Save only while the record is there.`) : '';
  const ok = await dialog({title: 'Remove the record?', width: 480,
    body: `<p>Nothing placed uses the ${what} <b>${esc(u.edid)}</b> any more. Remove its record from the plugin too? ` +
      (u.saved ? 'It\'s marked deleted at the next Save.' : '') + ' Its own Undo.</p>' + (mesh ? `<p class="note">${mesh}</p>` : ''),
    buttons: [['Keep it', false], ['Remove the record', true, true]]});
  if (!ok) return;
  const r = await post('/api/takeapart/remove', {record: u.record});
  if (r.error) return fail(r.error);
  if (r.edits) showEdits(r.edits);
  toast(`Removed ${u.edid} from the plugin`, 'ok');
  if (typeof objectsChanged === 'function') objectsChanged();
}

// ---------- the ways in: right-click, World menu, the Prefabs panel, Ctrl+Shift+B ----------
{
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    const n = taSel().length;
    if (n) E.push({label: 'Take apart', icon: 'layers', quick: true, group: 'Prefab', key: 'Ctrl+Shift+B',
      hint: 'The static collection or merged mesh replaced by its pieces where they stood (one Undo)', run: () => taApart().catch(fail)});
    return E;
  };
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(it => it && it.label === 'Merge into one mesh');
  world.splice(at >= 0 ? at + 1 : world.length, 0, {label: 'Take apart', key: 'Ctrl+Shift+B', run: () => taApart().catch(fail), off: () => !taSel().length});
  const _draw = pfDraw;
  pfDraw = function(){
    _draw();
    const acts = pfBox.querySelector('.pfb-acts');
    if (!acts) return;
    const b = document.createElement('button');
    b.textContent = 'Take apart';
    b.title = 'The selected static collection or merged mesh back into its pieces (Ctrl+Shift+B)';
    b.onclick = () => taApart().catch(fail);
    acts.appendChild(b);
  };
  // (what can be taken apart changes with the edits: a merge, an Undo, unsaved work brought back, a Save and reload)
  let soon = 0;
  const later = () => { clearTimeout(soon); soon = setTimeout(taKnown, 250); };
  const _show = showEdits;
  showEdits = (...a) => { const r = _show(...a); later(); return r; };
  const _after = afterLoad;
  afterLoad = async (...a) => { const r = await _after(...a); later(); return r; };
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || e.altKey || e.metaKey) return;
    if (!(e.ctrlKey && e.shiftKey) || (e.key || '').toLowerCase() !== 'b' || e.repeat) return;
    e.preventDefault();
    taApart().catch(fail);
  });
  const keys = KEY_SHEET.find(g => g[0] === 'Everything else');
  if (keys) keys[1].splice(keys[1].length - 1, 0, ['Ctrl+Shift+B', 'Take apart a static collection or merged mesh']);
  setTimeout(taKnown, 1200);
}
