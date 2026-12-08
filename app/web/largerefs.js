// ---------- large references (largerefserve.py): big things kept in full detail out to 11 x 11 cells ----------
// World › Large references… marks the plugin's own things by their size as placed (with what that costs a cell before
// anything changes); a placed thing's right-click marks or unmarks it alone. Save writes the world's list (RNAM), as
// the Creation Kit does. Guide: web/docs/large-references.md.
const LREF = {min: +(localStorage.getItem('skyforge-largeref-min') || 1500), cap: +(localStorage.getItem('skyforge-largeref-cap') || 10)};

async function largeRefsOpen(){
  const world = (typeof OUT !== 'undefined' && OUT.world) || null;
  if (!world) return fail('Open a place outside first: large references belong to a world.');
  const body = document.createElement('div');
  body.className = 'lrf';
  body.innerHTML = `<p class="note">The game draws things in full detail only in the 5 × 5 cells round you; past that, their far-off
    (LOD) model. Large references stay in full detail out to 11 × 11 cells: cliffs, big rocks, giant trees, towers. Each costs
    drawing time, so mark the big ones only.</p>
    <label class="fld"><span>At least, units across</span><input type="number" class="lrf-min" min="200" step="100" value="${LREF.min}"
      title="Units across as placed (the largest side of its bounds × its scale). Skyrim marked about three quarters of its things 1,500 or more across."></label>
    <label class="fld"><span>At most, a cell (the biggest)</span><input type="number" class="lrf-cap" min="0" step="1" value="${LREF.cap}"
      title="The biggest this many in each cell (0: no limit). Each large reference is drawn in full across 121 cells: a dense mountain of them costs frame rate."></label>
    <div class="lrf-out note">Counting…</div>`;
  const out = body.querySelector('.lrf-out'), inp = body.querySelector('.lrf-min'), capIn = body.querySelector('.lrf-cap');
  let timer = 0;
  const count = async () => {
    LREF.min = Math.max(200, +inp.value || 1500);
    LREF.cap = Math.max(0, Math.round(+capIn.value || 0));
    localStorage.setItem('skyforge-largeref-min', LREF.min);
    localStorage.setItem('skyforge-largeref-cap', LREF.cap);
    out.textContent = 'Counting…';
    const r = await get('/api/largerefs?world=' + encodeURIComponent(world) + '&min=' + LREF.min + '&cap=' + LREF.cap);
    if (r.error){ out.textContent = r.error; return; }
    out.innerHTML = `Marked now: <b>${r.marked.toLocaleString()}</b> (${r.marked_per_cell} a cell, every file's list together).<br>
      Your plugin's things at least ${LREF.min.toLocaleString()} across${LREF.cap ? ', at most ' + LREF.cap + ' a cell' : ''}: <b>${r.would.toLocaleString()}</b>, ${r.per_cell} a cell on average,
      at most ${r.per_cell_max} in one cell. <span title="Measured over Skyrim.esm's Tamriel">Skyrim itself: about 3 a cell.</span>`;
  };
  for (const el of [inp, capIn]) el.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(count, 400); });
  const r = await dialog({title: 'Large references', body, width: 520, onOpen: () => count(),
    buttons: [['Cancel', null], ['None of mine', 'clear'], ['Only these', 'exact'], ['Mark these', 'add', true]]});
  if (!r) return;
  await busy('Marking large references', () => send('/api/largerefs', {world, min: LREF.min, cap: LREF.cap, mode: r}));
  toast(r === 'clear' ? 'Your plugin\'s things are no longer large references' : 'Marked: Save writes the list into the world');
}

async function largeRefToggle(keys, on){
  await send('/api/largerefs/mark', {keys, on});
  toast(on ? (keys.length > 1 ? keys.length + ' things are' : 'It\'s') + ' a large reference: drawn in full detail out to 11 × 11 cells'
           : 'No longer a large reference');
}

(() => {
  const world = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (world) world.push({label: 'Large references…', run: largeRefsOpen});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (!key || typeof OUT === 'undefined' || !OUT.world) return E;
    const keys = (W.sel || []).map(g => g.userData && g.userData.thing && g.userData.thing.key).filter(Boolean);
    const ks = keys.includes(key) ? keys : [key];
    E.push({label: 'Large reference', icon: 'eye', group: 'Transform', stay: false,
      tip: 'Drawn in full detail out to 11 × 11 cells instead of turning into its far-off model past the 5 × 5 round you (big cliffs, rocks, giant trees). Each costs drawing time.',
      run: async () => {
        const st = await get('/api/largerefs/ref?key=' + encodeURIComponent(key));
        if (!st.world) return fail('Only things outside, in a world, can be large references.');
        await largeRefToggle(ks, !st.large);
      }});
    return E;
  };
})();
