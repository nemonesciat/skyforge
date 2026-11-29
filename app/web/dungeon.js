// ---------- New dungeon (server dungeon_make; dungeon.py from the game's own dungeons) ----------
// World › New dungeon…, right-click › Tools › New dungeon…, Ctrl+Shift+U. The first time, Skyforge learns the game's
// dungeon kits (about 10 s, once a load order). A small dialog: name, kit (Nordic tomb, Imperial fort, Ice cave…),
// rooms (small, big or both, where the kit has both) and size; Make builds a new interior with the rooms and halls, the
// entrance door and lights as one Undo and opens it at the entrance. Make another takes it back and makes the next.
const DUN = {last: null, kit: localStorage.getItem('skyforge-dungeon-kit') || 'nordic',
  size: localStorage.getItem('skyforge-dungeon-size') || 'medium', rooms: localStorage.getItem('skyforge-dungeon-rooms') || ''};

async function dungeonReady(){
  let st = await get('/api/dungeon');
  if (st.state === 'ready') return st;
  if (st.state !== 'learning') st = await post('/api/dungeon/learn', {});
  return busy('Learning the game’s dungeons', async () => {
    while (st.state === 'learning'){
      const el = $('busy');
      if (el) el.querySelector('span').textContent = 'Learning the game’s dungeons ' +
        (st.total ? Math.min(99, Math.round(100 * st.done / st.total)) + '%' : '');
      await new Promise(r => setTimeout(r, 600));
      st = await get('/api/dungeon');
    }
    if (st.state !== 'ready') throw new Error('Learning the dungeons stopped: ' + (st.error || st.state));
    return st;
  });
}

async function dungeonNew(){
  if (!S.state || S.state.loading || !S.state.forms){ toast('Still reading the game'); return; }
  let st;
  try { st = await dungeonReady(); } catch (e) { fail(e.message); return; }
  if (!st.kits || !st.kits.length){ fail('No dungeon kit in this load order has rooms and halls Skyforge can join yet'); return; }
  const kit = st.kits.some(k => k.id === DUN.kit) ? DUN.kit : st.kits[0].id;
  const body = document.createElement('div');
  body.className = 'furn-dlg dun-dlg';
  body.innerHTML =
    `<label class="furn-row"><span>Name</span><input class="dlg-in" data-f="name" placeholder="${esc(st.kits.find(k => k.id === kit).label)}"></label>` +
    `<label class="furn-row"><span>Kit</span><select class="dlg-in" data-f="kit">${st.kits.map(k =>
      `<option value="${esc(k.id)}" ${k.id === kit ? 'selected' : ''}>${esc(k.label)} (${k.cells})</option>`).join('')}</select></label>` +
    `<label class="furn-row" data-row="rooms"><span>Rooms</span><select class="dlg-in" data-f="rooms"></select></label>` +
    `<div class="furn-row"><span>Size</span><div class="furn-seg">${[['small', 'Small'], ['medium', 'Medium'], ['large', 'Large']].map(([v, l]) =>
      `<button data-size="${v}" class="${v === DUN.size ? 'on' : ''}">${l}</button>`).join('')}</div></div>` +
    `<div class="furn-note">A new interior: rooms and halls from the kit’s own pieces, put together as the game puts them, an entrance door and lights. One Undo.</div>`;
  const kitSel = body.querySelector('[data-f="kit"]'), roomSel = body.querySelector('[data-f="rooms"]');
  const famName = f => ({smrooms: 'Small rooms', bgrooms: 'Big rooms', smallroom: 'Small rooms'})[f] || f;
  const fillRooms = () => {
    const k = st.kits.find(x => x.id === kitSel.value);
    const opts = k.rooms.length > 1 ? [['', 'All kinds']].concat(k.rooms.map(f => [f, famName(f)])) : [['', famName(k.rooms[0])]];
    roomSel.innerHTML = opts.map(([v, l]) => `<option value="${esc(v)}" ${v === DUN.rooms ? 'selected' : ''}>${esc(l)}</option>`).join('');
    roomSel.disabled = k.rooms.length < 2;
    body.querySelector('[data-f="name"]').placeholder = k.label;
  };
  kitSel.onchange = fillRooms;
  fillRooms();
  for (const b of body.querySelectorAll('[data-size]')) b.onclick = () => {
    DUN.size = b.dataset.size; localStorage.setItem('skyforge-dungeon-size', DUN.size);
    for (const x of body.querySelectorAll('[data-size]')) x.classList.toggle('on', x === b);
  };
  const ok = await dialog({title: 'New dungeon', body, width: 420, buttons: [['Make', true, true], ['Cancel', false]]});
  if (!ok) return;
  DUN.kit = kitSel.value; localStorage.setItem('skyforge-dungeon-kit', DUN.kit);
  DUN.rooms = roomSel.value; localStorage.setItem('skyforge-dungeon-rooms', DUN.rooms);
  await dungeonMake({kit: DUN.kit, size: DUN.size, rooms: DUN.rooms ? [DUN.rooms] : null,
    name: body.querySelector('[data-f="name"]').value.trim(), seed: Math.floor(Math.random() * 1e6)});
}

async function dungeonMake(job){
  let r;
  try { r = await busy('Building the dungeon', () => send('/api/dungeon', job)); } catch (e) { return; }
  DUN.last = Object.assign({}, job, {key: r.key});
  DUN.built = r;
  await loadCells();
  const [x, y, z] = r.entrance;
  // (at the entrance, looking in: the way in runs north from its door)
  await openCellView(r.key, {view: {p: [x, y + 40, z + 120], yaw: Math.PI / 2, pitch: -0.08}});
  const c = r.counts || {};
  toast(`Built: ${r.rooms.length} rooms, ${c.piece || 0} pieces, ${c.light || 0} lights (one Undo; right-click › Make another dungeon for another)`, 'ok', 7000);
}

// (the last dungeon taken back and made again from the next layout)
async function dungeonAgain(){
  const job = DUN.last;
  const top = (S.edits && S.edits.undo) || '';
  if (!job || !top.startsWith('New dungeon')){ toast('Something else has changed since: New dungeon makes a new one'); return; }
  await send('/api/undo', {});
  await dungeonMake(Object.assign({}, job, {seed: job.seed + 1}));
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(x => x.label === 'New interior…');
  world.splice(at >= 0 ? at + 1 : world.length, 0, {label: 'New dungeon…', key: 'Ctrl+Shift+U', run: dungeonNew});
  world.push({label: 'Make another dungeon', run: dungeonAgain,
    off: () => !DUN.last || !((S.edits && S.edits.undo) || '').startsWith('New dungeon')});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && !e.altKey && (e.key || '').toLowerCase() === 'u'){ e.preventDefault(); dungeonNew(); }
  });
  const keys = KEY_SHEET.find(g => g[0] === 'Everything else');
  if (keys) keys[1].splice(keys[1].length - 1, 0, ['Ctrl+Shift+U', 'New dungeon']);
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'New dungeon…', icon: 'plus', group: 'Tools', key: 'Ctrl+Shift+U', run: dungeonNew});
    if (DUN.last && S.openCell === DUN.last.key && ((S.edits && S.edits.undo) || '').startsWith('New dungeon'))
      E.push({label: 'Make another dungeon', icon: 'plus', group: 'Tools', run: dungeonAgain});
    return E;
  };
}
