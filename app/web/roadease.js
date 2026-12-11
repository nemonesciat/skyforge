// ---------- World › Ease steep roads here… (roadease.py; 11 Dec 2026, Black Marsh's roads at Archon and Stormhold) ----------
// The roads you laid along a line in this world (kept lines), each looked over: stretches steeper than the limit, where
// a road meets levelled ground, get an even ramp between the good ground either side; cliffs are listed, not forced.
// A preview first; Ease does each road as one Undo. Then re-lay the road over the eased ground.
async function roadEase(){
  if (!(typeof OUT !== 'undefined' && OUT.world)) return toast('Go outside first: this eases the roads of the world you\'re in');
  const world = OUT.world;
  const ls = await get('/api/lines?world=' + encodeURIComponent(world)).catch(() => ({lines: []}));
  const roads = (ls.lines || []).filter(l => l.kind !== 'river');
  if (!roads.length) return toast('No road laid along a line in this world yet (World › Road along a line)');
  const box = document.createElement('div');
  box.innerHTML = `<p class="note">Your roads in this world, looked over for stretches steeper than the limit (where a road meets ground levelled for a town or a fort). Ease lays an even ramp from the good ground before to the good ground after, one Undo a road. Then re-lay the road over it.</p>` +
    `<div class="rde-top"><label>Steepest <select class="rde-d">${[20, 24, 28, 32, 36].map(d => `<option${d === 28 ? ' selected' : ''}>${d}</option>`).join('')}</select>°</label></div><div class="rde"></div>`;
  const list = box.querySelector('.rde');
  const look = async () => {
    list.textContent = 'Looking…';
    const deg = +box.querySelector('.rde-d').value;
    const rows = [];
    for (const l of roads){
      const r = await post('/api/road/ease', {line: l.id, world, max_deg: deg, preview: true}).catch(e => ({error: String(e.message || e)}));
      rows.push({l, r});
    }
    list.innerHTML = rows.map(({l, r}, i) => `<div class="rde-r"><b>${esc(l.label || l.kind)}</b><span>${r.error ? esc(r.error)
      : (r.eased.length ? r.eased.length + ' to ease (worst ' + Math.max(...r.eased.map(e => e.was_deg)) + '°)' : 'nothing too steep') +
        (r.cliffs.length ? ' · ' + r.cliffs.length + ' cliff' + (r.cliffs.length === 1 ? '' : 's') + ' left alone' : '')}</span>` +
      (r.eased && r.eased.length ? `<button data-i="${i}">Ease</button>` : '') + `</div>`).join('');
    for (const b of list.querySelectorAll('button[data-i]')) b.onclick = () => pressing(b, async () => {
      const {l} = rows[+b.dataset.i];
      const r = await post('/api/road/ease', {line: l.id, world, max_deg: deg});
      if (r.error) return fail(r.error);
      if (r.edits && typeof showEdits === 'function') showEdits(r.edits);
      if (typeof refresh === 'function') await refresh();
      b.replaceWith(Object.assign(document.createElement('em'), {textContent: 'eased ' + r.eased.length}));
    });
  };
  box.querySelector('.rde-d').onchange = look;
  dialog({title: 'Ease steep roads', body: box, width: 600, buttons: [['Close', null, true]]});
  look();
}
{
  const css = document.createElement('style');
  css.textContent = `.rde{max-height:46vh;overflow:auto;display:flex;flex-direction:column;gap:3px;margin-top:6px}
  .rde-r{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:8px;align-items:center;padding:4px 6px;border-radius:5px}
  .rde-r:hover{background:var(--hover)}.rde-r b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600}
  .rde-r span{color:var(--muted)}`;
  document.head.appendChild(css);
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Ease steep roads here…', run: roadEase, off: () => !(typeof OUT !== 'undefined' && OUT.world)});
}
