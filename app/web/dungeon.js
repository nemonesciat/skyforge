// ---------- New dungeon (server dungeon_plan / dungeon_make; dunlearn.py + dungeon.py) ----------
// World › New dungeon…, right-click › Tools › New dungeon…, Ctrl+Shift+U. The first time, Skyforge learns the game's
// dungeons as sections (rooms and passages of every style, a few minutes, once a load order, in a process of its own).
// The dialog: name, style, size and the settings on the left; Lay it out makes a layout from the game's own sections,
// every joint walked for gaps, and draws it on the right with its rooms named by kind; Another layout tries the next;
// Make puts the one shown into a new interior as one Undo and opens it at the entrance. The rooms stay with the place:
// Furnish this room inside one knows which room it is.
const DUN = {last: null, set: JSON.parse(localStorage.getItem('skyforge-dungeon') || '{}')};
const DUN_SIZES = [['small', 'Small'], ['medium', 'Medium'], ['large', 'Large'], ['huge', 'Huge']];
const DUN_SLIDERS = [
  ['sprawl', 'Sprawl', 0, 1, 0.5, 'Low: one long way through. High: branching everywhere'],
  ['complexity', 'Complexity', 0, 1, 0.5, 'Low: a few big halls. High: many small rooms and passages'],
  ['climb', 'Climb', 0, 1, 0.3, 'Low: mostly level. High: up and down a lot (stairs, shafts)'],
  ['loot', 'Loot', 0, 2, 1, '0: no containers. 1: as the game has it. 2: more treasure rooms'],
  ['danger', 'Danger', 0, 2, 1, '0: nobody. 1: as the game has it, with a boss chamber at the far end. 2: more traps and people'],
  ['water', 'Water', 0, 2, 0, '0: dry. 1: the deepest parts flooded. 2: most of it']];
const DUN_CONTENTS = [['game', 'As the game had it', 'Each section keeps what stood in it in the game: furniture, containers, people'],
  ['furnish', 'Furnish each room', 'Each room furnished as the kind of place it came from (needs Tools › Learn from the game)'],
  ['empty', 'Empty', 'Walls, doors and lights only']];
const DUN_COLOURS = {entrance: '#e0c060', boss: '#c4503f', treasure: '#9bc25a', burial: '#9a82c8', trap: '#d9813a',
  flooded: '#4a8cc4', shaft: '#4fb3a0', chamber: '#8592a8', passage: '#59606c', 'dead end': '#59606c'};

async function dungeonReady(){
  let st = await get('/api/dungeon');
  if (st.state === 'ready') return st;
  if (st.state !== 'learning'){
    const ok = await ask('New dungeon', 'Skyforge needs to learn the game’s dungeons first: every room and passage of every style. ' +
      'It takes a few minutes, once for this load order, and runs in the background while you work.', 'Learn them', 'Not now');
    if (!ok) return null;
    st = await post('/api/dungeon/learn', {});
    if (st.error){ fail(st.error); return null; }
  }
  return busy('Learning the game’s dungeons', async () => {
    while (st.state === 'learning'){
      const el = $('busy');
      if (el) el.querySelector('span').textContent = 'Learning the game’s dungeons ' +
        (st.total ? Math.min(99, Math.round(100 * st.done / st.total)) + '%' : '') + (st.what ? ' · ' + st.what : '');
      await new Promise(r => setTimeout(r, 800));
      st = await get('/api/dungeon');
    }
    if (st.state !== 'ready') throw new Error('Learning the dungeons stopped: ' + (st.error || st.state));
    return st;
  });
}

function dunSave(){ localStorage.setItem('skyforge-dungeon', JSON.stringify(DUN.set)); }

// (one New dungeon at a time: asked again while it's open or still learning, it says so instead of queueing another)
async function dungeonNew(){
  if (DUN.open){ toast({learning: 'Still learning the game’s dungeons', building: 'Still building the last dungeon'}[DUN.open] || 'New dungeon is open already'); return; }
  DUN.open = 'learning';
  try { await dungeonDialog(); } finally { DUN.open = null; }
}

function dunKitTip(k){
  if (!k.own) return `${k.sections} sections from ${k.cells} of the game’s cells`;
  if (k.error) return k.error;
  return `Your style: twins of ${k.twins} ${k.from} pieces make ${k.sections} of the game’s sections whole` +
    (k.missing && k.missing.length ? ` · names not found: ${k.missing.join(', ')}` : '');
}

// (a dungeon style of one's own: each twin against its game piece, and how far the twins go)
async function dunStyleCheck(style){
  const r = await get('/api/dungeon/style_check?style=' + encodeURIComponent(style));
  if (r.error){ fail(r.error); return; }
  const row = t => `<div class="dun-chk ${t.ok ? 'ok' : 'bad'}"><b>${t.ok ? '✓' : '✗'} ${esc(t.game_edid || t.game)}</b> → ${esc(t.own_model || t.own)}` +
    (t.problems.length ? `<ul>${t.problems.map(p => `<li>${esc(p)}</li>`).join('')}</ul>` : '') + `</div>`;
  const c = r.coverage;
  const body = document.createElement('div');
  body.className = 'dun-chk-list';
  body.style.cssText = 'max-height:60vh;overflow:auto';
  body.innerHTML =
    `<p>${r.twins.length - r.bad} of ${r.twins.length} twins match their game piece. ` +
    `They make ${r.usable_sections} of ${c.sections} ${esc(r.from)} sections whole` +
    (Object.keys(c.by_kind).length ? ` (${Object.entries(c.by_kind).map(([k, n]) => `${n} ${esc(k)}`).join(', ')})` : '') + `.</p>` +
    (r.missing.length ? `<p>Names not found in the files loaded: ${r.missing.map(esc).join(', ')}</p>` : '') +
    r.twins.filter(t => !t.ok).map(row).join('') + r.twins.filter(t => t.ok).map(row).join('') +
    (c.next.length ? `<p>Twin these next (each makes this many more sections whole on its own):</p><ul>${c.next.map(n =>
      `<li>${esc(n[1] || n[0])}: ${n[2]} more (used ${n[3]} times)</li>`).join('')}</ul>` : '');
  dialog({title: `Check: ${r.label}`, body, width: 640, buttons: [['Close', null, true]]});
}

async function dungeonDialog(){
  if (!S.state || S.state.loading || !S.state.forms){ toast('Still reading the game'); return; }
  let st;
  try { st = await dungeonReady(); } catch (e) { fail(e.message); return; }
  if (!st) return;
  if (!st.kits || !st.kits.length){ fail('No dungeon style in this load order has sections Skyforge can join yet'); return; }
  const V = Object.assign({style: st.kits[0].id, size: 'medium', contents: 'game'},
    Object.fromEntries(DUN_SLIDERS.map(s => [s[0], s[4]])), DUN.set);
  if (!st.kits.some(k => k.id === V.style)) V.style = st.kits[0].id;
  const body = document.createElement('div');
  body.className = 'dun-dlg';
  body.innerHTML =
    `<div class="dun-side">` +
      `<label class="dun-row"><span>Name</span><input class="dlg-in" data-f="name" placeholder="Dungeon"></label>` +
      `<label class="dun-row"><span>Style</span><select class="dlg-in" data-f="style">${st.kits.map(k =>
        `<option value="${esc(k.id)}" ${k.id === V.style ? 'selected' : ''} ${k.own && !k.sections ? 'disabled' : ''} title="${esc(dunKitTip(k))}">${esc(k.label)}${k.own ? ' (yours)' : ''}</option>`).join('')}</select></label>` +
      `<div class="dun-row dun-own" style="display:none"><span></span><button data-a="check" title="Each of your pieces against the game piece it twins: footprint, floor, doorways, collision; and which game pieces to twin next">Check twins</button></div>` +
      `<div class="dun-row"><span>Size</span><div class="furn-seg">${DUN_SIZES.map(([v, l]) =>
        `<button data-size="${v}" class="${v === V.size ? 'on' : ''}">${l}</button>`).join('')}</div></div>` +
      DUN_SLIDERS.map(([k, l, lo, hi, _d, tip]) =>
        `<label class="dun-row" title="${esc(tip)}"><span>${l}</span><input type="range" min="${lo}" max="${hi}" step="0.05" value="${V[k]}" data-s="${k}"><b class="dun-v">${(+V[k]).toFixed(2)}</b></label>`).join('') +
      `<label class="dun-row"><span>Contents</span><select class="dlg-in" data-f="contents">${DUN_CONTENTS.map(([v, l, tip]) =>
        `<option value="${v}" ${v === V.contents ? 'selected' : ''} title="${esc(tip)}">${esc(l)}</option>`).join('')}</select></label>` +
      `<div class="dun-acts"><button class="primary" data-a="lay">Lay it out</button><button data-a="again" disabled>Another layout</button></div>` +
      `<div class="furn-note">From the game’s own rooms and passages, joined only where the game joins them. Every joint is checked for gaps.</div>` +
    `</div>` +
    `<div class="dun-view"><canvas width="520" height="380"></canvas>` +
      `<div class="dun-empty">Lay it out to see the rooms</div>` +
      `<div class="dun-bar"><i></i></div><div class="dun-st"> </div></div>`;
  const $f = f => body.querySelector(`[data-f="${f}"]`);
  const canvas = body.querySelector('canvas'), stEl = body.querySelector('.dun-st'), bar = body.querySelector('.dun-bar i');
  let job = null, seed = Math.floor(Math.random() * 1e6), working = false, makeBtn = null;
  // (before any layout: how far the background check of the learnt joints has got; checked joints need no wait)
  const pv = st.proving || {};
  if (pv.state === 'ready') stEl.textContent = 'Every learnt joint is checked for gaps: layouts come quickly';
  else if (pv.state === 'running') stEl.textContent = pv.total ?
    `Joints checked in the background: ${pv.done.toLocaleString()} of ${pv.total.toLocaleString()}; layouts get quicker as it goes` :
    'Checking the learnt joints in the background; layouts get quicker as it goes';
  const read = () => {
    V.style = $f('style').value; V.contents = $f('contents').value;
    for (const s of body.querySelectorAll('[data-s]')) V[s.dataset.s] = +s.value;
    DUN.set = {style: V.style, size: V.size, contents: V.contents};
    for (const s of DUN_SLIDERS) DUN.set[s[0]] = V[s[0]];
    dunSave();
  };
  for (const s of body.querySelectorAll('[data-s]')) s.oninput = () => { s.nextElementSibling.textContent = (+s.value).toFixed(2); };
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
      let r = await post('/api/dungeon/plan', Object.assign({}, V, {seed}));
      if (r.error) throw new Error(r.error);
      while (r.state === 'working'){
        stEl.textContent = r.what || 'Laying it out';
        bar.style.width = (r.total ? Math.round(100 * r.done / r.total) : 0) + '%';
        await new Promise(res => setTimeout(res, 400));
        r = await get('/api/dungeon/plan');
      }
      if (r.state !== 'ready') throw new Error(r.error || 'The layout stopped.');
      job = r;
      bar.style.width = '100%';
      const p = r.preview, c = p.counts || {};
      stEl.textContent = `${p.rooms_n} rooms, ${p.rooms.length - p.rooms_n} passages, ${p.joints.length} joints, no gaps` +
        (p.checked ? ` (${p.checked} walked now)` : '') + ` · ${c.piece || 0} pieces, ${c.light || 0} lights`;
      dunDraw(canvas, p);
      body.querySelector('.dun-empty').style.display = 'none';
    } catch (e) {
      stEl.textContent = e.message;
      bar.style.width = '0%';
    } finally { setBusy(false); }
  };
  const ownRow = body.querySelector('.dun-own');
  const showOwn = () => { ownRow.style.display = String($f('style').value).startsWith('own:') ? '' : 'none'; };
  $f('style').onchange = showOwn;
  showOwn();
  body.querySelector('[data-a="check"]').onclick = () => dunStyleCheck($f('style').value);
  body.querySelector('[data-a="lay"]').onclick = () => lay(false);
  body.querySelector('[data-a="again"]').onclick = () => lay(true);
  canvas.onmousemove = e => {
    if (!job) return;
    const r = canvas.getBoundingClientRect(), hit = dunHit(canvas, job.preview, e.clientX - r.left, e.clientY - r.top);
    canvas.title = hit ? `${hit.n}. ${hit.label}` + (hit.kinds.length > 1 ? ' (' + hit.kinds.filter(k => k !== hit.kind).join(', ') + ')' : '') : '';
  };
  DUN.open = 'dialog';
  const ok = await dialog({title: 'New dungeon', body, width: 860, buttons: [['Cancel', false], ['Make', () => !!job && !working, true]],
    onOpen: back => {
      makeBtn = back.querySelector('.dlg-f .primary');
      makeBtn.disabled = true;
      // (Enter in the dialog lays it out until there's a layout)
      back.querySelector('.dlg-f .primary').title = 'Lay it out first';
    }});
  if (!ok || !job) return;
  DUN.open = 'building';
  await dungeonMake({job: job.id, name: $f('name').value.trim()}, Object.assign({}, V, {seed}));
}

// (the preview: rooms by kind seen from above, lower levels first, passages faint, the entrance marked)
function dunFrame(canvas, p){
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (const r of p.rooms) for (const [a, b, c, d] of r.rects){ x0 = Math.min(x0, a); y0 = Math.min(y0, b); x1 = Math.max(x1, c); y1 = Math.max(y1, d); }
  const W = canvas.width, H = canvas.height, pad = 18;
  const k = Math.min((W - 2 * pad) / Math.max(1, x1 - x0), (H - 2 * pad) / Math.max(1, y1 - y0));
  const ox = (W - (x1 - x0) * k) / 2, oy = (H - (y1 - y0) * k) / 2;
  return {k, X: x => ox + (x - x0) * k, Y: y => H - (oy + (y - y0) * k)};
}

function dunDraw(canvas, p){
  const g = canvas.getContext('2d'), F = dunFrame(canvas, p);
  const css = getComputedStyle(document.body);
  g.clearRect(0, 0, canvas.width, canvas.height);
  g.fillStyle = css.getPropertyValue('--bg').trim() || '#1b1d22';
  g.fillRect(0, 0, canvas.width, canvas.height);
  const order = p.rooms.map((r, i) => [r, i]).sort((a, b) => a[0].z - b[0].z);
  let n = 0;
  for (const r of p.rooms) r.n = r.passage ? null : ++n;
  for (const [r] of order){
    g.fillStyle = DUN_COLOURS[r.kind] || '#7d8fa6';
    g.globalAlpha = r.passage ? 0.35 : 0.6;
    for (const [a, b, c, d] of r.rects) g.fillRect(F.X(a), F.Y(d), (c - a) * F.k, (d - b) * F.k);
  }
  g.globalAlpha = 1;
  g.font = '600 11px Inter, system-ui, sans-serif';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  // (a label that would cover another shows its number only; its name is in the tooltip)
  const taken = [];
  const free = (x, y, w) => !taken.some(([a, b, c]) => Math.abs(a - x) < (c + w) / 2 + 2 && Math.abs(b - y) < 17);
  for (const r of p.rooms){
    if (r.passage) continue;
    const x = F.X(r.mid[0]), y = F.Y(r.mid[1]);
    let t = `${r.n} ${r.label}`, w = g.measureText(t).width + 8;
    if (!free(x, y, w)){ t = String(r.n); w = g.measureText(t).width + 8; }
    taken.push([x, y, w]);
    g.fillStyle = 'rgba(0,0,0,.6)';
    g.fillRect(x - w / 2, y - 8, w, 16);
    g.fillStyle = '#eee';
    g.fillText(t, x, y);
  }
  g.fillStyle = '#e6c463';
  for (const [x, y] of p.joints){ g.beginPath(); g.arc(F.X(x), F.Y(y), 2, 0, 7); g.fill(); }
  if (p.entrance){
    const x = F.X(p.entrance[0]), y = F.Y(p.entrance[1]);
    g.strokeStyle = '#fff'; g.lineWidth = 2;
    g.beginPath(); g.moveTo(x, y - 7); g.lineTo(x + 6, y + 5); g.lineTo(x - 6, y + 5); g.closePath(); g.stroke();
  }
}

function dunHit(canvas, p, mx, my){
  const F = dunFrame(canvas, p);
  const sx = canvas.width / canvas.clientWidth, sy = canvas.height / canvas.clientHeight;
  mx *= sx; my *= sy;
  let best = null;
  for (const r of p.rooms){
    if (r.passage) continue;
    for (const [a, b, c, d] of r.rects)
      if (mx >= F.X(a) && mx <= F.X(c) && my >= F.Y(d) && my <= F.Y(b) && (!best || r.z > best.z)) best = r;
  }
  return best;
}

async function dungeonMake(job, settings){
  let r;
  try { r = await busy('Building the dungeon', () => send('/api/dungeon', job)); } catch (e) { return; }
  DUN.last = Object.assign({}, settings, {key: r.key});
  await loadCells();
  const [x, y, z] = r.entrance;
  // (a step in from the door, looking into its room)
  await openCellView(r.key, {view: {p: [x, y, z + 120], yaw: r.look || 0, pitch: -0.08}});
  const c = r.counts || {};
  toast(`Built: ${r.rooms.filter(m => !m.passage).length} rooms, ${c.piece || 0} pieces, ${c.light || 0} lights` +
    (r.furnished ? `, ${r.furnished} rooms furnished` : '') + ' (one Undo)', 'ok', 7000);
}

// (the last dungeon taken back and laid out again with the next seed, the same settings)
async function dungeonAgain(){
  const s = DUN.last;
  const top = (S.edits && S.edits.undo) || '';
  if (!s || !top.startsWith('New dungeon')){ toast('Something else has changed since: New dungeon makes a new one'); return; }
  const next = Object.assign({}, s, {seed: s.seed + 1});
  await busy('Laying out another dungeon', async () => {
    let r = await post('/api/dungeon/plan', next);
    if (r.error){ fail(r.error); return; }
    while (r.state === 'working'){
      const el = $('busy');
      if (el) el.querySelector('span').textContent = (r.what || 'Laying it out') + (r.total ? ' ' + Math.round(100 * r.done / r.total) + '%' : '');
      await new Promise(res => setTimeout(res, 400));
      r = await get('/api/dungeon/plan');
    }
    if (r.state !== 'ready'){ fail(r.error || 'The layout stopped.'); return; }
    await send('/api/undo', {});
    await dungeonMake({job: r.id}, next);
  });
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
