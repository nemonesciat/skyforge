// ---------- Furnish this room (server furnish_room; furnish.py from what Learn from the game measured) ----------
// Right-click in a room › Furnish this room…, World › Furnish this room… (the room in the middle of the view), or
// Ctrl+Shift+F. A small dialog: which kind of place to furnish it like (the room's own kind first) and how full; Make
// places everything as one Undo. Furnish again takes the last one back and makes another (a different pick).
const FURN = {last: null, full: localStorage.getItem('skyforge-furnish-full') || 'normal', kind: null};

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
  const k = await get('/api/furnish/kinds?cell=' + encodeURIComponent(S.openCell));
  if (!k.ready || !k.kinds.length){ fail('Nothing learnt to furnish with'); return; }
  const first = FURN.kind && k.kinds.some(x => x.kind === FURN.kind) ? FURN.kind : (k.suggested || k.kinds[0].kind);
  const body = document.createElement('div');
  body.className = 'furn-dlg';
  const opt = x => `<option value="${esc(x.kind)}" ${x.kind === first ? 'selected' : ''}>${esc(x.label)} (${x.cells})</option>`;
  body.innerHTML = `<label class="furn-row"><span>Like</span><select class="dlg-in" data-f="kind">` +
    (k.suggested ? `<optgroup label="This place">${k.kinds.filter(x => x.kind === k.suggested).map(opt).join('')}</optgroup>` : '') +
    `<optgroup label="All kinds">${k.kinds.filter(x => x.kind !== k.suggested).map(opt).join('')}</optgroup></select></label>` +
    `<div class="furn-row"><span>How full</span><div class="furn-seg">${[['sparse', 'Sparse'], ['normal', 'Normal'], ['full', 'Full']].map(([v, l]) =>
      `<button data-full="${v}" class="${v === FURN.full ? 'on' : ''}">${l}</button>`).join('')}</div></div>` +
    `<div class="furn-note">The room round the point you chose: furniture where the game puts it in that kind of place, what goes round it and on it. One Undo.</div>`;
  for (const b of body.querySelectorAll('[data-full]')) b.onclick = () => {
    FURN.full = b.dataset.full; localStorage.setItem('skyforge-furnish-full', FURN.full);
    for (const x of body.querySelectorAll('[data-full]')) x.classList.toggle('on', x === b);
  };
  const ok = await dialog({title: 'Furnish this room', body, width: 420, buttons: [['Make', true, true], ['Cancel', false]]});
  if (!ok) return;
  FURN.kind = body.querySelector('[data-f="kind"]').value;
  await furnishMake({cell: S.openCell, point: [at.x, at.y, at.z], kind: FURN.kind, fullness: FURN.full,
    seed: Math.floor(Math.random() * 1e9)});
}

async function furnishMake(job){
  let r;
  try { r = await busy('Furnishing', () => send('/api/furnish', job)); } catch (e) { return; }
  FURN.last = job;
  await refresh(r.keys);
  const c = r.counts || {};
  const parts = [['furniture', 'furniture'], ['round furniture', 'round it'], ['on surfaces', 'on surfaces'], ['hung', 'hung']]
    .filter(([k]) => c[k]).map(([k, l]) => c[k] + ' ' + l);
  toast('Furnished: ' + parts.join(', ') + ' (one Undo; right-click › Furnish again for another)', 'ok', 7000);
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
