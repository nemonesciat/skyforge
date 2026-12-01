// ---------- New house (houseserve.py: houselearn.py learns the game's houses as tiles, house.py lays one out) ----------
// Tools › New house…, right-click › Tools, search. The first time, Skyforge learns the game's house interiors (every
// kit's tiles and what stands on them, a few minutes, once a load order, in a process of its own). The dialog: name,
// style (the kit), size, kind and what to do with it on the left; Lay it out makes a layout, checks it for leaks and
// draws it on the right (rooms, doorways, the entrance); Another layout tries the next seed; Make puts the one shown into
// a new interior as one Undo (furnished, made a player home, a navmesh, as ticked) and opens it at the entrance.
const HOUSE = {last: null, open: null, set: JSON.parse(localStorage.getItem('skyforge-house') || '{}')};
const HOUSE_SIZES = [['small', 'Small'], ['medium', 'Medium'], ['large', 'Large'], ['huge', 'Huge']];
const HOUSE_TICKS = [
  ['wings', 'Wings', true, 'Leave out a corner room now and then, as many of the game’s houses are L-shaped'],
  ['furnish', 'Furnish', true, 'Each room furnished as the kind of house (needs Tools › Learn from the game)'],
  ['home', 'Player home', false, 'Made a player home as Breezehome is: no respawn, the bed and the doors the player’s'],
  ['navmesh', 'Navmesh', false, 'A navmesh made for it, so followers and people walk it']];

async function houseReady(){
  let st = await get('/api/house');
  if (st.state === 'ready') return st;
  if (st.state !== 'learning'){
    const ok = await ask('New house', 'Skyforge needs to learn the game’s house interiors first: every kit’s tiles and what ' +
      'stands on them. It takes a few minutes, once for this load order, and runs in the background while you work.', 'Learn them', 'Not now');
    if (!ok) return null;
    st = await post('/api/house/learn', {});
    if (st.error){ fail(st.error); return null; }
  }
  return busy('Learning the game’s houses', async () => {
    while (st.state === 'learning'){
      const el = $('busy');
      if (el) el.querySelector('span').textContent = 'Learning the game’s houses ' +
        (st.total ? Math.min(99, Math.round(100 * st.done / st.total)) + '%' : '') + (st.what ? ' · ' + st.what : '');
      await new Promise(r => setTimeout(r, 800));
      st = await get('/api/house');
    }
    if (st.state !== 'ready') throw new Error('Learning the houses stopped: ' + (st.error || st.state));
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
  const r = p.report || {}, c = p.counts || {};
  const sealed = r.leaks ? `${r.leaks} leak${r.leaks === 1 ? '' : 's'}` : 'no leaks';
  const sides = r.wrong_sides ? `, ${r.wrong_sides} side${r.wrong_sides === 1 ? '' : 's'} not as planned` : '';
  return `${p.rooms.length} rooms, ${r.tiles} tiles (${Math.round(100 * (r.share || 0))}% of its box), ${sealed}${sides} · ` +
    `${c.piece || 0} pieces, ${c.light || 0} lights`;
}

async function houseDialog(){
  if (!S.state || S.state.loading || !S.state.forms){ toast('Still reading the game'); return; }
  let st;
  try { st = await houseReady(); } catch (e) { fail(e.message); return; }
  if (!st) return;
  if (!st.kits || !st.kits.length){ fail('No house kit in this load order has tiles Skyforge can lay out yet'); return; }
  const V = Object.assign({kit: st.kits[0].id, size: 'medium', kind: 'home'},
    Object.fromEntries(HOUSE_TICKS.map(t => [t[0], t[2]])), HOUSE.set);
  if (!st.kits.some(k => k.id === V.kit)) V.kit = st.kits[0].id;
  const body = document.createElement('div');
  body.className = 'dun-dlg';
  body.innerHTML =
    `<div class="dun-side">` +
      `<label class="dun-row"><span>Name</span><input class="dlg-in" data-f="name" placeholder="House"></label>` +
      `<label class="dun-row"><span>Style</span><select class="dlg-in" data-f="kit">${st.kits.map(k =>
        `<option value="${esc(k.id)}" ${k.id === V.kit ? 'selected' : ''} title="${k.tiles.toLocaleString()} tiles from ${k.houses} of the game’s houses">${esc(k.label)}</option>`).join('')}</select></label>` +
      `<div class="dun-row"><span>Size</span><div class="furn-seg">${HOUSE_SIZES.map(([v, l]) =>
        `<button data-size="${v}" class="${v === V.size ? 'on' : ''}">${l}</button>`).join('')}</div></div>` +
      `<label class="dun-row"><span>Kind</span><select class="dlg-in" data-f="kind">${st.kinds.map(([v, l]) =>
        `<option value="${v}" ${v === V.kind ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></label>` +
      HOUSE_TICKS.map(([k, l, _d, tip]) =>
        `<label class="dun-row hs-tick" title="${esc(tip)}"><span>${l}</span><input type="checkbox" data-t="${k}" ${V[k] ? 'checked' : ''}></label>`).join('') +
      `<div class="dun-acts"><button class="primary" data-a="lay">Lay it out</button><button data-a="again" disabled>Another layout</button></div>` +
      `<div class="furn-note">Each tile as the game dressed one with the same walls, doorways and neighbours. Walked for leaks.</div>` +
    `</div>` +
    `<div class="dun-view"><canvas width="520" height="380"></canvas>` +
      `<div class="dun-empty">Lay it out to see the rooms</div>` +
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
    stEl.textContent = 'Laying it out';
    try {
      let r = await post('/api/house/plan', {kit: V.kit, size: V.size, kind: V.kind, wings: V.wings, seed});
      if (r.error) throw new Error(r.error);
      while (r.state === 'working'){
        stEl.textContent = r.what || 'Laying it out';
        bar.style.width = (r.total ? Math.round(100 * r.done / r.total) : 5) + '%';
        await new Promise(res => setTimeout(res, 300));
        r = await get('/api/house/plan');
      }
      if (r.state !== 'ready') throw new Error(r.error || 'The layout stopped.');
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
  canvas.onmousemove = e => {
    if (!job) return;
    const r = canvas.getBoundingClientRect(), hit = dunHit(canvas, job.preview, e.clientX - r.left, e.clientY - r.top);
    canvas.title = hit ? `${hit.n}. ${hit.label} (${hit.tiles} tiles)` : '';
  };
  HOUSE.open = 'dialog';
  const ok = await dialog({title: 'New house', body, width: 860, buttons: [['Cancel', false], ['Make', () => !!job && !working, true]],
    onOpen: back => {
      makeBtn = back.querySelector('.dlg-f .primary');
      makeBtn.disabled = true;
      makeBtn.title = 'Lay it out first';
    }});
  if (!ok || !job) return;
  read();
  HOUSE.open = 'building';
  await houseMake({job: job.id, name: $f('name').value.trim(), furnish: V.furnish, home: V.home, navmesh: V.navmesh},
    {kit: V.kit, size: V.size, kind: V.kind, wings: V.wings, seed, furnish: V.furnish, home: V.home, navmesh: V.navmesh,
     name: $f('name').value.trim()});
}

// (the preview: rooms seen from above, the main room gold, doorways as gaps marked white, the entrance a triangle)
function houseDraw(canvas, p){
  dunDraw(canvas, Object.assign({}, p, {joints: [], rooms: p.rooms.map(r => Object.assign({}, r, {kind: r.kind === 'main' ? 'entrance' : 'chamber'}))}));
  const g = canvas.getContext('2d'), F = dunFrame(canvas, p), T = 256;
  // (the walls between rooms and round the house)
  const room = {};
  for (const r of p.rooms) for (const [a, b] of r.rects) room[Math.round((a + T / 2) / T) + ',' + Math.round((b + T / 2) / T)] = r.id;
  const doors = new Set(p.doors.map(([t, s]) => t[0] + ',' + t[1] + ',' + s));
  const css = getComputedStyle(document.body);
  g.strokeStyle = css.getPropertyValue('--text').trim() || '#ddd';
  g.lineWidth = 2;
  for (const [i, j] of p.tiles){
    const me = room[i + ',' + j];
    for (const [s, dx, dy] of [[0, 0, 1], [1, 1, 0]].concat([[2, 0, -1], [3, -1, 0]])){
      const o = room[(i + dx) + ',' + (j + dy)];
      if (o === me) continue;
      if (o !== undefined && s >= 2) continue;              // (an inside wall drawn once, from its south or west tile)
      if (doors.has(i + ',' + j + ',' + s)) continue;
      const cx = i * T, cy = j * T, h = T / 2;
      const [x0, y0, x1, y1] = s === 0 ? [cx - h, cy + h, cx + h, cy + h] : s === 1 ? [cx + h, cy - h, cx + h, cy + h] :
        s === 2 ? [cx - h, cy - h, cx + h, cy - h] : [cx - h, cy - h, cx - h, cy + h];
      g.beginPath(); g.moveTo(F.X(x0), F.Y(y0)); g.lineTo(F.X(x1), F.Y(y1)); g.stroke();
    }
  }
  g.fillStyle = '#c4503f';
  for (const [x, y] of (p.leak_at || [])){ g.beginPath(); g.arc(F.X(x), F.Y(y), 3, 0, 7); g.fill(); }
  if (p.entrance){
    const x = F.X(p.entrance[0]), y = F.Y(p.entrance[1]);
    g.strokeStyle = '#fff'; g.lineWidth = 2;
    g.beginPath(); g.moveTo(x, y - 7); g.lineTo(x + 6, y + 5); g.lineTo(x - 6, y + 5); g.closePath(); g.stroke();
  }
}

async function houseMake(job, settings){
  let r;
  try { r = await busy('Building the house', () => send('/api/house', job)); } catch (e) { return; }
  HOUSE.last = Object.assign({}, settings, {key: r.key});
  await loadCells();
  const [x, y, z] = r.entrance || [0, 0, 0];
  await openCellView(r.key, {view: {p: [x, y, z + 120], yaw: r.look || 0, pitch: -0.08}});
  const c = r.counts || {};
  toast(`Built: ${r.rooms.length} rooms, ${c.piece || 0} pieces, ${c.light || 0} lights` +
    (r.furnished ? `, ${r.furnished} rooms furnished` : '') + (r.home && !r.home.why ? ', a player home' : '') +
    (r.navmesh && typeof r.navmesh === 'object' ? ', a navmesh' : '') + ' (one Undo)', 'ok', 7000);
  if (r.navmesh && typeof r.navmesh === 'string') toast('No navmesh: ' + r.navmesh, 'warn', 7000);
}

// (the last house taken back and laid out again with the next seed, the same settings)
async function houseAgain(){
  const s = HOUSE.last;
  const top = (S.edits && S.edits.undo) || '';
  if (!s || !top.startsWith('New house')){ toast('Something else has changed since: New house makes a new one'); return; }
  const next = Object.assign({}, s, {seed: s.seed + 1});
  await busy('Laying out another house', async () => {
    let r = await post('/api/house/plan', {kit: next.kit, size: next.size, kind: next.kind, wings: next.wings, seed: next.seed});
    if (r.error){ fail(r.error); return; }
    while (r.state === 'working'){
      const el = $('busy');
      if (el) el.querySelector('span').textContent = (r.what || 'Laying it out') + (r.total ? ' ' + Math.round(100 * r.done / r.total) + '%' : '');
      await new Promise(res => setTimeout(res, 300));
      r = await get('/api/house/plan');
    }
    if (r.state !== 'ready'){ fail(r.error || 'The layout stopped.'); return; }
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
