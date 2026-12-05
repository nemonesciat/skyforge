// ---------- Furnish this room (server furnish_room; furnish.py from what Learn from the game measured) ----------
// Right-click in a room › Furnish this room…, World › Furnish this room… (the room in the middle of the view), or
// Ctrl+Shift+F. A small dialog: which kind of place to furnish it like (the room's own kind first), how full, the
// owner of what the game's places of that kind own (the cell's owner first; Public: none) and Navmesh (made again
// round what's placed: ticked by default); Make places everything, its lights and the navmesh as one Undo. Furnish
// again takes the last one back and makes another (a different pick).
const FURN = {last: null, full: localStorage.getItem('skyforge-furnish-full') || 'normal', kind: null,
  nav: localStorage.getItem('skyforge-furnish-nav') !== '0', owner: undefined};

function furnishOutside(){ return typeof OUT !== 'undefined' && OUT.world; }

async function furnishRoom(point){
  if (!S.openCell){ toast('Open an interior first: double-click it in the Cell View'); return; }
  if (furnishOutside()){ toast('Furnish works inside: open an interior'); return; }
  const at = point || pointUnder();
  if (!at){ toast('Look at the floor of the room to furnish'); return; }
  let st = await get('/api/survey');
  if (st.state !== 'ready'){
    const go = await dialog({title: 'Furnish this room',
      body: `<p>Furnishing follows what Skyforge learns from the game’s own interiors. Learning takes a few minutes, once for your load order, in the background; the page keeps working.</p>` +
        (st.state === 'running' ? '<p>It is learning now: Furnish asks again when it’s done.</p>' : ''),
      buttons: [[st.state === 'running' ? 'Wait for it' : 'Learn now', true, true], ['Cancel', false]]});
    if (!go) return;
    if (!(await busy('Learning from the game', learnReady))){ fail('Learning from the game didn’t finish'); return; }
  }
  const k = await get('/api/furnish/kinds?cell=' + encodeURIComponent(S.openCell) + '&at=' + [at.x, at.y, at.z].map(Math.round).join(','));
  if (!k.ready || !k.kinds.length){ fail('Nothing learnt to furnish with'); return; }
  // (a New dungeon's room: furnished as the place it came from in the game, first)
  // (this place's own kind first when the game has it: the one remembered from last time ("Any" at first) had won, so a
  // house copied from Heimskr's was furnished as "Any (no location)"; the 1.0 walk, 5 Dec 2026)
  const has = kind => kind && k.kinds.some(x => x.kind === kind);
  const first = has(k.suggested) ? k.suggested : has(FURN.kind) ? FURN.kind : k.kinds[0].kind;
  const body = document.createElement('div');
  body.className = 'furn-dlg';
  const opt = x => `<option value="${esc(x.kind)}" ${x.kind === first ? 'selected' : ''}>${esc(x.label)} (${x.cells})</option>`;
  body.innerHTML = (k.room ? `<div class="furn-row"><span>Room</span><b>${esc(k.room.label)}</b></div>` : '') +
    `<label class="furn-row"><span>Like</span><select class="dlg-in" data-f="kind">` +
    (k.suggested ? `<optgroup label="${k.room ? 'Where this room came from' : 'This place'}">${k.kinds.filter(x => x.kind === k.suggested).map(opt).join('')}</optgroup>` : '') +
    `<optgroup label="All kinds">${k.kinds.filter(x => x.kind !== k.suggested).map(opt).join('')}</optgroup></select></label>` +
    `<div class="furn-row"><span>How full</span><div class="furn-seg">${[['sparse', 'Sparse'], ['normal', 'Normal'], ['full', 'Full']].map(([v, l]) =>
      `<button data-full="${v}" class="${v === FURN.full ? 'on' : ''}">${l}</button>`).join('')}</div></div>` +
    `<div class="furn-row"><span>Owner</span><button class="furn-own" data-f="owner" title="Who owns what the game’s places of this kind own (beds, chests, food…): a faction or a person. Public: no owner. The cell’s own owner already owns what’s in it, as in the game, so then only the exceptions get one of their own. In an inn, one bed is the rented bed, as the game’s innkeepers rent theirs"></button>` +
    `<button class="furn-x" data-f="public" title="Public: nothing owned">${icon('x')}</button></div>` +
    `<label class="furn-row" title="Make this cell’s navmesh again round what’s placed, in the same Undo${k.navmesh === 'game' ? ': at Save it replaces the game’s navmesh here' : ''}"><span>Navmesh</span>` +
    `<input type="checkbox" data-f="nav" ${FURN.nav ? 'checked' : ''}><em class="furn-hint">${k.navmesh === 'game' ? 'replaces the game’s' : ''}</em></label>` +
    `<div class="furn-note">The room round the point you chose: furniture where the game puts it in that kind of place, what goes round it and on it, its lights. One Undo.</div>`;
  // (the owner: the last one picked here, else the cell's own; Public is null)
  let owner = FURN.owner !== undefined && FURN.ownerCell === S.openCell ? FURN.owner : (k.owner || null);
  const ownBtn = body.querySelector('[data-f="owner"]');
  const drawOwner = () => { ownBtn.textContent = owner ? (owner.name || owner.key) : 'Public'; ownBtn.classList.toggle('on', !!owner); };
  drawOwner();
  ownBtn.onclick = async () => {
    const key = await pickRecord(ownBtn, ['FACT', 'NPC_'], 'Owner');
    if (!key) return;
    const r = await get('/api/record?key=' + encodeURIComponent(key)).catch(() => null);
    owner = {key, name: (r && (r.name || r.edid)) || key}; drawOwner();
  };
  body.querySelector('[data-f="public"]').onclick = () => { owner = null; drawOwner(); };
  for (const b of body.querySelectorAll('[data-full]')) b.onclick = () => {
    FURN.full = b.dataset.full; localStorage.setItem('skyforge-furnish-full', FURN.full);
    for (const x of body.querySelectorAll('[data-full]')) x.classList.toggle('on', x === b);
  };
  const ok = await dialog({title: 'Furnish this room', body, width: 420, buttons: [['Make', true, true], ['Cancel', false]]});
  if (!ok) return;
  FURN.kind = body.querySelector('[data-f="kind"]').value;
  FURN.nav = body.querySelector('[data-f="nav"]').checked; localStorage.setItem('skyforge-furnish-nav', FURN.nav ? '1' : '0');
  FURN.owner = owner; FURN.ownerCell = S.openCell;
  await furnishMake({cell: S.openCell, point: [at.x, at.y, at.z], kind: FURN.kind, fullness: FURN.full,
    seed: Math.floor(Math.random() * 1e9), owner: owner ? owner.key : null, navmesh: FURN.nav});
}

async function furnishMake(job){
  let r;
  try { r = await busy('Furnishing', () => send('/api/furnish', job)); } catch (e) { return; }
  FURN.last = job;
  await refresh(r.keys);
  const c = r.counts || {};
  const parts = [['furniture', 'furniture'], ['round furniture', 'round it'], ['on surfaces', 'on surfaces'], ['hung', 'hung'], ['light', 'lights']]
    .filter(([k]) => c[k]).map(([k, l]) => c[k] + ' ' + l);
  if (r.by_cell) parts.push('owned by the cell' + (r.rented ? ', a rented bed' : ''));
  else if (r.owned) parts.push(r.owned + ' owned' + (r.rented ? ', a rented bed' : ''));
  const nav = r.navmesh;
  if (nav && nav.triangles){
    parts.push('navmesh ' + nav.triangles + ' triangles');
    if (typeof navReload === 'function') navReload();
  }
  if (r.edits) showEdits(r.edits);
  toast('Furnished: ' + parts.join(', ') + ' (one Undo; right-click › Furnish again for another)' +
    (nav && nav.why ? '. No navmesh: ' + nav.why : ''), nav && nav.why ? 'info' : 'ok', 8000);
}

// (the last furnish taken back and made again with another pick)
async function furnishAgain(){
  const job = FURN.last;
  if (!job || job.cell !== S.openCell){ toast('Furnish a room first'); return; }
  const top = (S.edits && S.edits.undo) || '';
  if (!top.startsWith('Furnish')){ toast('Something else has changed since: Furnish this room makes a new one'); return; }
  await send('/api/undo', {});
  await furnishMake(Object.assign({}, job, {seed: job.seed + 1}));
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Furnish this room…', key: 'Ctrl+Shift+F', run: () => furnishRoom(), off: () => !S.openCell || furnishOutside()});
  world.push({label: 'Furnish again', run: furnishAgain, off: () => !FURN.last || FURN.last.cell !== S.openCell});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.ctrlKey && e.shiftKey && !e.altKey && (e.key || '').toLowerCase() === 'f'){ e.preventDefault(); furnishRoom(); }
  });
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (S.openCell && !furnishOutside()){
      E.push({label: 'Furnish this room…', icon: 'layers', group: 'Tools', key: 'Ctrl+Shift+F', run: () => furnishRoom(point)});
      if (FURN.last && FURN.last.cell === S.openCell) E.push({label: 'Furnish again', icon: 'layers', group: 'Tools', run: furnishAgain});
    }
    return E;
  };
}
