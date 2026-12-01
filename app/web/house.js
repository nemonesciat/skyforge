// ---------- New house (houseserve.py, house.py: one of the game's own houses of a style, kind and size, rebuilt) ----------
// Tools › New house…, right-click › Tools, search. Skyforge lists the game's houses by style (the kit of pieces they're
// built from), kind and size (a few seconds, once a load). The dialog: name, style, size, kind and what to do with it
// on the left; Choose a house picks one of the game's houses of that size (Another house the next) and draws it from
// above on the right, floor by floor; Make rebuilds it as a new interior as one Undo: its walls, floors, stairs and
// upper floors, doors, lights and look, its own furniture and things when ticked (nothing a quest or a person uses),
// a player home and a navmesh as ticked, and opens it at the entrance.
const HOUSE = {last: null, open: null, set: JSON.parse(localStorage.getItem('skyforge-house') || '{}')};
const HOUSE_SIZES = [['small', 'Small'], ['medium', 'Medium'], ['large', 'Large'], ['huge', 'Huge']];
const HOUSE_TICKS = [
  ['furnish', 'Furniture', true, 'The house’s own furniture and things (nothing a quest, a person or a script uses)'],
  ['home', 'Player home', false, 'Made a player home as Breezehome is: no respawn, the bed and the doors the player’s'],
  ['navmesh', 'Navmesh', false, 'A navmesh made for it, so followers and people walk it']];

async function houseReady(){
  let st = await get('/api/house');
  if (st.state === 'error') st = await post('/api/house/learn', {});
  if (st.state === 'ready') return st;
  return busy('Listing the game’s houses', async () => {
    while (st.state === 'learning'){
      await new Promise(r => setTimeout(r, 500));
      st = await get('/api/house');
    }
    if (st.state !== 'ready') throw new Error(st.error || 'Listing the houses stopped.');
    return st;
  });
}

function houseSave(){ localStorage.setItem('skyforge-house', JSON.stringify(HOUSE.set)); }

// (one New house at a time: asked again while it's open or still learning, it says so instead of queueing another)
async function houseNew(){
  if (HOUSE.open){ toast({learning: 'Still learning the game’s houses', building: 'Still building the last house'}[HOUSE.open] || 'New house is open already'); return; }
  HOUSE.open = 'learning';
  try { await houseDialog(); } finally { HOUSE.open = null; }
}

function houseReport(p){
  return `${p.name} (${p.edid}) · ${p.floors} floor${p.floors === 1 ? '' : 's'}, ${p.pieces} pieces · ` +
    `1 of ${p.others} this size`;
}

async function houseDialog(){
  if (!S.state || S.state.loading || !S.state.forms){ toast('Still reading the game'); return; }
  let st;
  try { st = await houseReady(); } catch (e) { fail(e.message); return; }
  if (!st) return;
  if (!st.kits || !st.kits.length){ fail('No house in this load order is built from a style Skyforge knows'); return; }
  const V = Object.assign({kit: st.kits[0].id, size: 'medium', kind: 'home'},
    Object.fromEntries(HOUSE_TICKS.map(t => [t[0], t[2]])), HOUSE.set);
  if (!st.kits.some(k => k.id === V.kit)) V.kit = st.kits[0].id;
  const body = document.createElement('div');
  body.className = 'dun-dlg';
  body.innerHTML =
    `<div class="dun-side">` +
      `<label class="dun-row"><span>Name</span><input class="dlg-in" data-f="name" placeholder="House"></label>` +
      `<label class="dun-row"><span>Style</span><select class="dlg-in" data-f="kit">${st.kits.map(k =>
        `<option value="${esc(k.id)}" ${k.id === V.kit ? 'selected' : ''} title="${k.houses} of the game’s houses">${esc(k.label)}</option>`).join('')}</select></label>` +
      `<div class="dun-row"><span>Size</span><div class="furn-seg">${HOUSE_SIZES.map(([v, l]) =>
        `<button data-size="${v}" class="${v === V.size ? 'on' : ''}">${l}</button>`).join('')}</div></div>` +
      `<label class="dun-row"><span>Kind</span><select class="dlg-in" data-f="kind">${st.kinds.map(([v, l]) =>
        `<option value="${v}" ${v === V.kind ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></label>` +
      HOUSE_TICKS.map(([k, l, _d, tip]) =>
        `<label class="dun-row hs-tick" title="${esc(tip)}"><span>${l}</span><input type="checkbox" data-t="${k}" ${V[k] ? 'checked' : ''}></label>`).join('') +
      `<div class="dun-acts"><button class="primary" data-a="lay">Choose a house</button><button data-a="again" disabled>Another house</button></div>` +
      `<div class="furn-note">One of the game’s own houses, stairs and upper floors included, rebuilt as a new place.</div>` +
    `</div>` +
    `<div class="dun-view"><canvas width="520" height="380"></canvas>` +
      `<div class="dun-empty">Choose a house to see it</div>` +
      `<div class="dun-bar"><i></i></div><div class="dun-st"> </div></div>`;
  const $f = f => body.querySelector(`[data-f="${f}"]`);
  const canvas = body.querySelector('canvas'), stEl = body.querySelector('.dun-st'), bar = body.querySelector('.dun-bar i');
  let job = null, seed = Math.floor(Math.random() * 1e6), working = false, makeBtn = null;
  const read = () => {
    V.kit = $f('kit').value; V.kind = $f('kind').value;
    for (const t of body.querySelectorAll('[data-t]')) V[t.dataset.t] = t.checked;
    HOUSE.set = {kit: V.kit, size: V.size, kind: V.kind};
    for (const t of HOUSE_TICKS) HOUSE.set[t[0]] = V[t[0]];
    houseSave();
  };
  for (const b of body.querySelectorAll('[data-size]')) b.onclick = () => {
    V.size = b.dataset.size;
    for (const x of body.querySelectorAll('[data-size]')) x.classList.toggle('on', x === b);
  };
  const setBusy = on => {
    working = on;
    for (const b of body.querySelectorAll('.dun-acts button')) b.disabled = on || (b.dataset.a === 'again' && !job);
    if (makeBtn) makeBtn.disabled = on || !job;
  };
  const lay = async next => {
    if (working) return;
    read();
    if (next) seed++;
    setBusy(true);
    job = null;
    bar.style.width = '0%';
    stEl.textContent = 'Choosing a house';
    try {
      let r = await post('/api/house/plan', {kit: V.kit, size: V.size, kind: V.kind, seed});
      if (r.error) throw new Error(r.error);
      while (r.state === 'working'){
        stEl.textContent = r.what || 'Choosing a house';
        bar.style.width = (r.total ? Math.round(100 * r.done / r.total) : 5) + '%';
        await new Promise(res => setTimeout(res, 300));
        r = await get('/api/house/plan');
      }
      if (r.state !== 'ready') throw new Error(r.error || 'No house was chosen.');
      job = r;
      bar.style.width = '100%';
      stEl.textContent = houseReport(r.preview);
      stEl.title = stEl.textContent;
      houseDraw(canvas, r.preview);
      body.querySelector('.dun-empty').style.display = 'none';
    } catch (e) {
      stEl.textContent = e.message;
      bar.style.width = '0%';
    } finally { setBusy(false); }
  };
  body.querySelector('[data-a="lay"]').onclick = () => lay(false);
  body.querySelector('[data-a="again"]').onclick = () => lay(true);
  HOUSE.open = 'dialog';
  const ok = await dialog({title: 'New house', body, width: 860, buttons: [['Cancel', false], ['Make', () => !!job && !working, true]],
    onOpen: back => {
      makeBtn = back.querySelector('.dlg-f .primary');
      makeBtn.disabled = true;
      makeBtn.title = 'Choose a house first';
    }});
  if (!ok || !job) return;
  read();
  HOUSE.open = 'building';
  await houseMake({job: job.id, name: $f('name').value.trim(), furnish: V.furnish, home: V.home, navmesh: V.navmesh},
    {kit: V.kit, size: V.size, kind: V.kind, seed, furnish: V.furnish, home: V.home, navmesh: V.navmesh,
     name: $f('name').value.trim()});
}

// (the preview: the house's pieces seen from above, each floor its own colour, the upper ones drawn over the lower;
// the entrance a triangle)
const HOUSE_FLOORS = ['#7d8fa6', '#c9a227', '#6fae7b', '#b0729c'];
function houseDraw(canvas, p){
  const g = canvas.getContext('2d'), css = getComputedStyle(document.body);
  const W = canvas.width, H = canvas.height, pad = 22;
  g.clearRect(0, 0, W, H);
  g.fillStyle = css.getPropertyValue('--bg').trim() || '#1b1d22';
  g.fillRect(0, 0, W, H);
  const pts = p.outline || [];
  if (!pts.length) return;
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (const [x, y] of pts){ x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  const T = 256;                                  // (a piece of the house kits is about one 256 tile across)
  x0 -= T / 2; y0 -= T / 2; x1 += T / 2; y1 += T / 2;
  const k = Math.min((W - 2 * pad) / (x1 - x0), (H - 2 * pad - 16) / (y1 - y0));
  const ox = (W - (x1 - x0) * k) / 2, oy = (H - 16 - (y1 - y0) * k) / 2;
  const X = x => ox + (x - x0) * k, Y = y => H - 16 - (oy + (y - y0) * k);
  const floors = Math.max(...pts.map(q => q[2])) + 1;
  for (let f = 0; f < floors; f++){
    g.fillStyle = HOUSE_FLOORS[f % HOUSE_FLOORS.length];
    g.globalAlpha = f ? 0.55 : 0.4;
    for (const [x, y, ff] of pts) if (ff === f) g.fillRect(X(x - T * 0.45), Y(y + T * 0.45), T * 0.9 * k, T * 0.9 * k);
  }
  g.globalAlpha = 1;
  g.font = '11px Inter, system-ui, sans-serif';
  g.textAlign = 'left';
  let lx = 10;
  for (let f = 0; f < floors; f++){
    g.fillStyle = HOUSE_FLOORS[f % HOUSE_FLOORS.length];
    g.fillRect(lx, H - 13, 10, 10);
    g.fillStyle = css.getPropertyValue('--text').trim() || '#ddd';
    const label = f ? `Floor ${f + 1}` : 'Ground floor';
    g.fillText(label, lx + 14, H - 4);
    lx += 22 + g.measureText(label).width;
  }
  if (p.entrance){
    const x = X(p.entrance[0]), y = Y(p.entrance[1]);
    g.strokeStyle = '#fff'; g.lineWidth = 2;
    g.beginPath(); g.moveTo(x, y - 7); g.lineTo(x + 6, y + 5); g.lineTo(x - 6, y + 5); g.closePath(); g.stroke();
  }
}

async function houseMake(job, settings){
  let r;
  try { r = await busy('Building the house', () => send('/api/house', job)); } catch (e) { return; }
  HOUSE.last = Object.assign({}, settings, {key: r.key});
  await loadCells();
  await openCellView(r.key, {view: {p: r.entrance || [0, 0, 120], yaw: r.look || 0, pitch: -0.08}});
  toast(`Built from ${r.from}: ${r.placed} things` + (r.home && !r.home.why ? ', a player home' : '') +
    (r.navmesh && typeof r.navmesh === 'object' ? ', a navmesh' : '') + ' (one Undo)', 'ok', 7000);
  if (r.navmesh && typeof r.navmesh === 'string') toast('No navmesh: ' + r.navmesh, 'warn', 7000);
}

// (the last house taken back and laid out again with the next seed, the same settings)
async function houseAgain(){
  const s = HOUSE.last;
  const top = (S.edits && S.edits.undo) || '';
  if (!s || !top.startsWith('New house')){ toast('Something else has changed since: New house makes a new one'); return; }
  const next = Object.assign({}, s, {seed: s.seed + 1});
  await busy('Choosing another house', async () => {
    let r = await post('/api/house/plan', {kit: next.kit, size: next.size, kind: next.kind, seed: next.seed});
    if (r.error){ fail(r.error); return; }
    while (r.state === 'working'){
      const el = $('busy');
      if (el) el.querySelector('span').textContent = (r.what || 'Choosing a house') + (r.total ? ' ' + Math.round(100 * r.done / r.total) + '%' : '');
      await new Promise(res => setTimeout(res, 300));
      r = await get('/api/house/plan');
    }
    if (r.state !== 'ready'){ fail(r.error || 'No house was chosen.'); return; }
    await send('/api/undo', {});
    await houseMake({job: r.id, name: next.name, furnish: next.furnish, home: next.home, navmesh: next.navmesh}, next);
  });
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(x => x.label === 'New dungeon…');
  world.splice(at >= 0 ? at + 1 : world.length, 0, {label: 'New house…', run: houseNew});
  world.push({label: 'Make another house', run: houseAgain,
    off: () => !HOUSE.last || !((S.edits && S.edits.undo) || '').startsWith('New house')});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'New house…', icon: 'plus', group: 'Tools', run: houseNew});
    if (HOUSE.last && S.openCell === HOUSE.last.key && ((S.edits && S.edits.undo) || '').startsWith('New house'))
      E.push({label: 'Make another house', icon: 'plus', group: 'Tools', run: houseAgain});
    return E;
  };
}
