// World › Swap ground texture… (groundserve.ground_swap; 10 Dec 2026, Black Marsh: 70% of its ground was painted with
// Skyrim's own dirt and rock textures, which grow no swamp grass; overriding them would have put swamp grass in Skyrim
// too). Every ground of the plugin's own in the open world painted with one landscape texture gets another at Save:
// a copy with its own grass, footsteps or look. One Undo; the Changes panel lists each swap under Ground.
async function groundSwap(){
  if (typeof OUT === 'undefined' || !OUT.world) return toast('Open a place outside first: swaps are made per world.', 'err');
  const world = OUT.world;
  const [all, now] = await Promise.all([get('/api/landtex'), get('/api/land/swaps?world=' + encodeURIComponent(world))]);
  if (!Array.isArray(all)) return toast('Couldn\'t read the landscape textures.', 'err');
  const opts = all.map(t => `<option value="${esc(t.key)}">${esc(t.edid)}</option>`).join('');
  const body = document.createElement('div');
  body.className = 'gsw';
  const list = () => (now.swaps || []).map(s =>
    `<div class="gsw-row"><span class="mono">${esc(s.from_edid)} → ${esc(s.to_edid)}</span>` +
    `<button class="gsw-x" data-from="${esc(s.from)}" title="Take this swap back">${icon('x')}</button></div>`).join('') ||
    '<div class="note">No swaps yet in this world.</div>';
  body.innerHTML = `<label class="gsw-r"><span>Painted with</span><select class="gsw-from">${opts}</select></label>` +
    `<label class="gsw-r"><span>Becomes</span><select class="gsw-to">${opts}</select></label>` +
    `<div class="note">For the plugin's own ground in this world, at Save. Make the new texture first (Duplicate a landscape texture, then give it grasses).</div>` +
    `<div class="gsw-list">${list()}</div>`;
  body.addEventListener('click', async e => {
    const x = e.target.closest('.gsw-x');
    if (!x) return;
    const d = await post('/api/land/swap', {world, from: x.dataset.from, to: null});
    if (d.error) return toast(d.error, 'err');
    Object.assign(now, d);
    body.querySelector('.gsw-list').innerHTML = list();
    if (typeof showEdits === 'function') showEdits(d.edits);
  });
  const ok = await dialog({title: 'Swap ground texture', body, width: 420, buttons: [['Close', null], ['Swap', true, true]]});
  if (!ok) return;
  const d = await post('/api/land/swap', {world, from: body.querySelector('.gsw-from').value, to: body.querySelector('.gsw-to').value});
  if (d.error) return toast(d.error, 'err');
  if (typeof showEdits === 'function') showEdits(d.edits);
  toast('Swapped at Save: ' + d.swaps.map(s => s.from_edid + ' → ' + s.to_edid).join(', '), 'ok');
}
{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Swap ground texture…', run: groundSwap});
}
