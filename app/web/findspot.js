// ---------- Find a spot near here (right-click outside; spotserve.py over the agents' find_spot; 11 Dec 2026) ----------
// Flat, dry, clear ground round where you clicked, best first: by water, by a road, at a cliff's foot (where a cave or
// tomb entrance goes, facing away from the cliff) or on an islet; cliff and islet keep away from map markers. A row
// flies there and marks it; nothing is changed.
const FSPOT = [['', 'Flat and clear'], ['water', 'By water'], ['road', 'By a road'], ['cliff', 'At a cliff\'s foot'], ['islet', 'On an islet']];
async function findSpot(point){
  if (!(typeof OUT !== 'undefined' && OUT.world)) return toast('Go outside first: this looks for ground in a world');
  const p = point || W.cam.position;
  const box = document.createElement('div');
  box.innerHTML = `<div class="fsp-row"><label>Look for <select class="fsp-k">${FSPOT.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select></label>` +
    `<label>Within <select class="fsp-r">${[[4096, '1 cell'], [8192, '2 cells'], [16384, '4 cells'], [32768, '8 cells']].map(([v, l]) => `<option value="${v}"${v === 8192 ? ' selected' : ''}>${l}</option>`).join('')}</select></label>` +
    `<label>Size <select class="fsp-s">${[[250, 'Small (a hut)'], [500, 'A house'], [900, 'Big (a fort)']].map(([v, l]) => `<option value="${v}"${v === 500 ? ' selected' : ''}>${l}</option>`).join('')}</select></label>` +
    `<button class="primary fsp-go">${icon('search')} Find</button></div>` +
    `<div class="fsp-out note">Choose, then Find.</div>`;
  const out = box.querySelector('.fsp-out');
  const go = async () => {
    out.textContent = 'Looking…';
    const q = new URLSearchParams({world: OUT.world, x: Math.round(p.x), y: Math.round(p.y), near: box.querySelector('.fsp-k').value,
      radius: box.querySelector('.fsp-r').value, size: box.querySelector('.fsp-s').value});
    const d = await busy('Looking for a spot round here', () => get('/api/spot?' + q)).catch(e => ({error: String(e.message || e)}));
    if (!d || d.error){ out.textContent = (d && d.error) || 'The search stopped'; return; }
    if (!d.spots.length){ out.textContent = d.note || 'Nothing that fits here: try further, or another kind'; return; }
    out.innerHTML = d.spots.map((s, i) => `<div class="fsp-r" data-i="${i}">${icon('pin')}<span>${i + 1}. ${[
      s.cliff_height ? 'cliff ' + s.cliff_height + ' high' : '', s.water_round ? Math.round(100 * s.water_round) + '% water round' : '',
      s.to_water != null ? 'water ' + s.to_water : '', s.to_road != null ? 'road ' + s.to_road : '',
      'slope ' + s.level_difference, s.near_place ? 'near ' + esc(s.near_place) : ''].filter(Boolean).join(' · ')}</span></div>`).join('');
    for (const r of out.querySelectorAll('.fsp-r')) r.onclick = () => {
      const s = d.spots[+r.dataset.i], at = s.entrance_at || s;
      const close = [...box.closest('.dlg').querySelectorAll('button')].find(b => b.textContent === 'Close'); if (close) close.click();
      W.pitch = -0.5;
      W.cam.position.set(at.x, at.y, s.z + 600).addScaledVector(dir(), -900);
      viewHint(`${s.entrance_at ? 'The entrance goes here' : 'This spot'}: ${Math.round(at.x)}, ${Math.round(at.y)}${s.facing != null ? ', facing ' + s.facing + '°' : ''}`, 6000);
    };
  };
  const btn = box.querySelector('.fsp-go');
  btn.onclick = () => pressing(btn, go);
  dialog({title: 'Find a spot near here', body: box, width: 600, buttons: [['Close', null, true]]});
}
{
  const css = document.createElement('style');
  css.textContent = `.fsp-row{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:8px}.fsp-row label{display:flex;gap:6px;align-items:center}
  .fsp-out{max-height:40vh;overflow:auto}.fsp-r{display:flex;gap:8px;align-items:center;padding:4px 6px;border-radius:5px;cursor:pointer}.fsp-r:hover{background:var(--hover)}`;
  document.head.appendChild(css);
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    if (typeof OUT !== 'undefined' && OUT.world) E.push({label: 'Find a spot near here…', icon: 'search', group: 'Tools', run: () => findSpot(point)});
    return E;
  };
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Find a spot near here…', run: () => findSpot(), off: () => !(typeof OUT !== 'undefined' && OUT.world)});
}
