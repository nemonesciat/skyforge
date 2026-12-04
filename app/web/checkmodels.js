// ---------- World › Check models… (the Creation Kit's World Testing: test models and textures, update model bounds; CK
// parity, 4 Dec 2026; server checkserve.py): the plugin's records with a model whose mesh or textures are missing, or
// whose bounds aren't the mesh's. A row opens its record; Update bounds sets them from the meshes (one Undo). ----------
async function checkModels(){
  const box = document.createElement('div');
  box.innerHTML = '<div class="empty-note">Reading your plugin\'s models…</div>';
  const draw = async () => {
    let d;
    try { d = await get('/api/check/models'); } catch (e){ box.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return; }
    const fixable = d.rows.filter(r => r.bounds);
    box.innerHTML = `<p class="note">${d.checked.toLocaleString()} record${d.checked === 1 ? '' : 's'} with a model in your plugin and its unsaved changes` +
      (d.rows.length ? `; ${d.rows.length} to look at.` : ': all their meshes, textures and bounds are fine.') + `</p>` +
      (d.rows.length ? `<div class="list cmo-list" style="max-height:340px">` + d.rows.map((r, i) =>
        `<div class="cmo-r" data-i="${i}" title="${esc(r.key)} · ${esc(r.model)}"><b>${esc(r.edid || r.key)}</b> <em>${esc(r.type)}</em>` +
        r.problems.map(p => `<div class="cmo-p">${esc(p)}</div>`).join('') + `</div>`).join('') + `</div>` : '') +
      (fixable.length ? `<p><button class="btn cmo-fix">Update bounds (${fixable.length})</button></p>` : '');
    for (const el of box.querySelectorAll('.cmo-r')) el.onclick = () => showRecord(d.rows[+el.dataset.i].key);
    const fix = box.querySelector('.cmo-fix');
    if (fix) fix.onclick = async () => {
      const r = await post('/api/check/models/bounds', {keys: fixable.map(x => x.key)});
      if (r.error) return fail(r.error);
      showEdits(r.edits);
      toast('Bounds updated on ' + r.updated + ' record' + (r.updated === 1 ? '' : 's') + ' (one Undo)', 'ok');
      draw();
    };
  };
  draw();
  await dialog({title: 'Check models', width: 560, body: box, buttons: [['Close', true, true]]});
}
(() => {
  const st = document.createElement('style');
  st.textContent = `.cmo-r{padding:5px 8px;border-bottom:1px solid var(--line);cursor:pointer}
.cmo-r:hover{background:var(--hover)}
.cmo-r em{color:var(--muted);font-style:normal;font-size:11.5px}
.cmo-p{color:var(--muted);font-size:12px;margin-top:2px;overflow-wrap:anywhere}`;
  document.head.appendChild(st);
  const world = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (world) world.push({label: 'Check models…', run: () => checkModels().catch(fail)});
})();
