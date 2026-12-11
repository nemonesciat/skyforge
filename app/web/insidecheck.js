// ---------- World › Check this interior (insidecheck.py; 11 Dec 2026, from Black Marsh's interiors) ----------
// One look at what an interior's visitors would find wrong: floor the navmesh doesn't reach from the doors (people
// stand still there), doors that can't be walked to from the way in or put you nowhere, floor under the cell's water,
// openings into the void. A row goes there. Read only: nothing changes. Right-click inside › Tools too.
async function insideCheck(){
  const cell = S.openCell;
  if (!cell || (typeof OUT !== 'undefined' && OUT.world)) return toast('Open an interior first: this checks the one you\'re in');
  const d = await busy('Checking this interior: walking its floor, its navmesh, doors, water and walls',
    () => get('/api/inside/check?cell=' + encodeURIComponent(cell))).catch(e => ({error: String(e.message || e)}));
  if (!d || d.error) return fail((d && d.error) || 'The check stopped');
  if (!d.findings.length)
    return toast(`Interior checked: ${d.walked.toLocaleString()} spots of floor walked, navmesh ${Math.round(100 * (d.navmesh_share || 0))}% of it, nothing wrong`, 'ok');
  const box = document.createElement('div');
  const ICON = {navmesh: 'grid', door: 'door', water: 'layers', void: 'warn'};
  box.innerHTML = `<p class="note">${esc(d.summary)}. ${d.walked.toLocaleString()} spots of floor walked from the doors; the navmesh reaches ${Math.round(100 * (d.navmesh_share || 0))}% of them. A click goes there.</p>` +
    `<div class="ick">${d.findings.map((f, i) => `<div class="ick-r ${f.level}" data-i="${i}" title="${f.at ? 'Go there' : ''}">${icon(ICON[f.kind] || 'warn')}<span><b>${f.level === 'fix' ? 'Fix' : 'Look'}</b> ${esc(f.text)}</span></div>`).join('')}</div>`;
  for (const r of box.querySelectorAll('.ick-r')) r.onclick = () => {
    const f = d.findings[+r.dataset.i];
    if (!f.at) return;
    const close = [...box.closest('.dlg').querySelectorAll('button')].find(b => b.textContent === 'Close'); if (close) close.click();
    W.pitch = -0.6;
    W.cam.position.copy(new THREE.Vector3(...f.at)).add(new THREE.Vector3(0, 0, 90)).addScaledVector(dir(), -260);
    if (f.keys && f.keys.length) select(f.keys.filter(k => W.byKey.has(k)));
  };
  dialog({title: 'Check this interior', body: box, width: 600, buttons: [['Close', null, true]]});
}
{
  const css = document.createElement('style');
  css.textContent = `.ick{max-height:50vh;overflow:auto;display:flex;flex-direction:column;gap:2px}
  .ick-r{display:flex;gap:8px;align-items:flex-start;padding:5px 6px;border-radius:5px;cursor:pointer}.ick-r:hover{background:var(--hover)}
  .ick-r svg{flex:0 0 auto;margin-top:2px}.ick-r.fix svg{color:var(--bad, #d66)}.ick-r.look svg{color:var(--gold)}`;
  document.head.appendChild(css);
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Check this interior', run: insideCheck, off: () => !S.openCell || (typeof OUT !== 'undefined' && !!OUT.world)});
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    if (S.openCell && !(typeof OUT !== 'undefined' && OUT.world))
      E.push({label: 'Check this interior', icon: 'check', group: 'Tools', run: insideCheck});
    return E;
  };
}
