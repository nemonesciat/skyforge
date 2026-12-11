// ---------- Remove with what belongs to it (right-click a building outside; buildremove.py; 11 Dec 2026) ----------
// Black Marsh's towns kept the walkways, stairs, boats and dug ground of houses taken out of them. The building's
// pieces are worked out and selected so you see them first; Remove takes them all (and puts back ground your unsaved
// edits dug there, if you tick it) as one Undo.
async function buildingRemove(key){
  const d = await busy('Finding what belongs to this building', () => get('/api/building/whole?key=' + encodeURIComponent(key) +
    (typeof OUT !== 'undefined' && OUT.world ? '&world=' + encodeURIComponent(OUT.world) : ''))).catch(e => ({error: String(e.message || e)}));
  if (!d || d.error) return fail((d && d.error) || 'Couldn\'t work it out');
  select(d.keys.filter(k => W.byKey.has(k)));
  const box = document.createElement('div');
  box.innerHTML = `<p>${d.keys.length} things: the building and what stands over and round it or joins on to it (porches, stairs, walkways, piers, boats). They're selected in the view: look before you remove them.</p>` +
    `<p class="note">${d.names.map(([n, c]) => esc(n) + (c > 1 ? ' ×' + c : '')).join(', ')}</p>` +
    (d.ground.length ? `<label><input type="checkbox" class="brm-g" checked> Put back the ground your unsaved edits changed there (${d.ground.length} cell${d.ground.length === 1 ? '' : 's'})</label>` : '');
  const ok = await dialog({title: 'Remove with what belongs to it', body: box, width: 520, buttons: [['Cancel', null], ['Remove', true, true]]});
  if (!ok) return;
  const g = box.querySelector('.brm-g');
  const r = await post('/api/building/remove', {key, world: d.world, ground: g ? g.checked : false});
  if (r.error) return fail(r.error);
  if (r.edits && typeof showEdits === 'function') showEdits(r.edits);
  if (typeof refresh === 'function') await refresh();
  select([]);
  toast('Removed ' + r.removed.length + (r.ground.length ? ', ground put back in ' + r.ground.length + ' cell' + (r.ground.length === 1 ? '' : 's') : '') + ' (one Undo)', 'ok');
}
{
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    if (key && typeof OUT !== 'undefined' && OUT.world)
      E.push({label: 'Remove with what belongs to it…', icon: 'trash', group: 'Edit', run: () => buildingRemove(key)});
    return E;
  };
}
