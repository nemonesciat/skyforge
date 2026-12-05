// ---------- New town and Populate (townserve.py: townlearn.py learns, town.py lays out, populate.py casts) ----------
// New town (World › New town…, right-click › Tools, Ctrl+Shift+T): outside, a settlement laid out as the game's own
// (Riverwood, Dragon Bridge, Ivarstead…): a street along the flattest line, buildings of one kit facing it at the
// game's setback and spacing, their yards and street things, the ground levelled under them, streets painted. The
// dialog: settings left, Preview draws the plan on the right, Another layout tries the next; Make lays it on as one
// Undo with an interior behind every building that has one in the game (its look and walls copied, the door linked
// both ways, furnished by Furnish this room), and optionally a navmesh.
// Populate (Character › Populate…, right-click › Tools, Ctrl+Shift+X): a town of your own, a house, an inn or a New dungeon
// gets its people as the game has them: households with jobs, homes and owned beds, a day of sleeping, eating and
// work from the game's own packages, a town and crime faction; a dungeon its style's leveled enemies and a boss.
const TOWN = {last: null, open: null, set: JSON.parse(localStorage.getItem('skyforge-town') || '{}')};
const TOWN_SIZES = [['hamlet', 'Hamlet', '3 buildings, like Shor’s Stone'], ['village', 'Village', '6 buildings, like Riverwood'],
  ['town', 'Town', '10 buildings and a side street, like Dawnstar']];
const TOWN_DENSITY = [['spread', 'Spread'], ['normal', 'As the game'], ['close', 'Close']];
const TOWN_CLUTTER = [['none', 'None'], ['some', 'Some'], ['normal', 'As the game'], ['lots', 'Lots']];
const TOWN_FENCES = [['yards', 'Round the yards', 'Fences where the game’s yards have them'], ['none', 'None', 'No fences'],
  ['walls', 'A wall round it', 'A low stone wall round the town, open where the streets leave it']];
const TOWN_INSIDE = [['furnished', 'Furnished', 'Each building’s interior: the walls and look of one of the game’s behind that building, furnished by Furnish this room'],
  ['shells', 'Walls only', 'The interiors’ walls, doors and lights, nothing in them'], ['none', 'None', 'No interiors: the doors lead nowhere']];
const TOWN_COLOURS = {inn: '#e0c060', smith: '#d9813a', store: '#9bc25a', hall: '#9a82c8', house: '#8592a8'};

async function townReady(title){
  let st = await get('/api/town' + townWhere());
  if (st.state === 'ready') return st;
  if (st.state !== 'running'){
    const ok = await ask(title || 'New town', 'Skyforge needs to learn the game’s towns first: their buildings, yards, streets and people. ' +
      'It takes a little while, once for this load order, and runs in the background while you work.', 'Learn them', 'Not now');
    if (!ok) return null;
    st = await post('/api/town/learn', {});
    if (st.error){ fail(st.error); return null; }
  }
  return busy('Learning the game’s towns', async () => {
    while (st.state === 'running'){
      const el = $('busy');
      if (el) el.querySelector('span').textContent = 'Learning the game’s towns ' +
        (st.total ? Math.min(99, Math.round(100 * st.done / st.total)) + '%' : '') + (st.what ? ' · ' + st.what : '');
      await new Promise(r => setTimeout(r, 800));
      st = await get('/api/town' + townWhere());
    }
    if (st.state !== 'ready') throw new Error('Learning the towns stopped: ' + (st.error || st.state));
    return st;
  });
}

function townWhere(){
  if (!OUT.world || !W.cam) return '';
  return `?world=${encodeURIComponent(OUT.world)}&x=${W.cam.position.x}&y=${W.cam.position.y}`;
}

function townSave(){ localStorage.setItem('skyforge-town', JSON.stringify(TOWN.set)); }

async function townNew(point){
  if (TOWN.open){ toast(TOWN.open === 'building' ? 'Still building the last town' : 'New town is open already'); return; }
  if (!S.state || S.state.loading || !S.state.forms){ toast('Still reading the game'); return; }
  if (!OUT.world){ toast('New town works outside: open an outside cell first'); return; }
  TOWN.open = 'learning';
  try { await townDialog(point); } finally { TOWN.open = null; }
}

async function townDialog(point){
  let st;
  try { st = await townReady(); } catch (e) { fail(e.message); return; }
  if (!st) return;
  if (!st.kits || !st.kits.length){ fail('No kit of buildings in this load order that a town can be built from'); return; }
  const at = point && point.length >= 2 ? [point[0], point[1]] : [W.cam.position.x, W.cam.position.y];
  const V = Object.assign({kit: st.kits[0].id, size: 'village', density: 'normal', clutter: 'normal', fences: 'yards',
    look: 'auto', inside: 'furnished', inn: true, smith: true, roads: true, navmesh: false}, TOWN.set);
  if (!st.kits.some(k => k.id === V.kit)) V.kit = st.kits[0].id;
  const seg = (f, opts) => `<div class="furn-seg">${opts.map(([v, l, tip]) =>
    `<button data-${f}="${v}" class="${v === V[f] ? 'on' : ''}" title="${esc(tip || '')}">${l}</button>`).join('')}</div>`;
  const sel = (f, opts) => `<select class="dlg-in" data-f="${f}">${opts.map(([v, l, tip]) =>
    `<option value="${v}" ${v === V[f] ? 'selected' : ''} title="${esc(tip || '')}">${esc(l)}</option>`).join('')}</select>`;
  const kitOpts = st.kits.map(k => [k.id, k.label, 'Like ' + k.towns.join(', ') + ` (${k.models} buildings)`]);
  const snowTip = st.snowy ? 'This place is snow country: the snowy buildings' : 'The plain buildings (no snow here)';
  const body = document.createElement('div');
  body.className = 'dun-dlg';
  body.innerHTML =
    `<div class="dun-side">` +
      `<label class="dun-row"><span>Name</span><input class="dlg-in" data-f="name" placeholder="New Town" value="${esc(V.name || '')}"></label>` +
      `<label class="dun-row"><span>Kit</span>${sel('kit', kitOpts)}</label>` +
      `<label class="dun-row"><span>Look</span>${sel('look', [['auto', 'As the place', snowTip], ['plain', 'Plain'], ['snow', 'Snowy']])}</label>` +
      `<div class="dun-row"><span>Size</span>${seg('size', TOWN_SIZES)}</div>` +
      `<label class="dun-row" title="How far apart the buildings stand: the game’s towns measured"><span>Spacing</span>${sel('density', TOWN_DENSITY)}</label>` +
      `<label class="dun-row" title="Street things: barrels, hay, carts, woodpiles, as the kit’s towns have them a building"><span>Clutter</span>${sel('clutter', TOWN_CLUTTER)}</label>` +
      `<label class="dun-row"><span>Fences</span>${sel('fences', TOWN_FENCES)}</label>` +
      `<label class="dun-row"><span>Inside</span>${sel('inside', TOWN_INSIDE)}</label>` +
      `<div class="dun-row"><span></span><label class="tw-ck" title="An inn, nearest the middle"><input type="checkbox" data-c="inn" ${V.inn ? 'checked' : ''}>Inn</label>` +
        `<label class="tw-ck" title="A smithy"><input type="checkbox" data-c="smith" ${V.smith ? 'checked' : ''}>Smithy</label></div>` +
      `<div class="dun-row"><span></span><label class="tw-ck" title="Paint the streets with the street ground of the kit’s towns"><input type="checkbox" data-c="roads" ${V.roads ? 'checked' : ''}>Streets</label><label class="tw-ck" title="Generate a navmesh for the town’s cells and its interiors after (a few seconds a cell)"><input type="checkbox" data-c="navmesh" ${V.navmesh ? 'checked' : ''}>Navmesh after</label></div>` +
      `<div class="dun-acts"><button class="primary" data-a="lay">Preview</button><button data-a="again" disabled>Another layout</button></div>` +
      `<div class="furn-note">Round the view’s middle. Buildings face the street at the game’s distances; the ground is levelled under each.</div>` +
    `</div>` +
    `<div class="dun-view"><canvas width="520" height="380"></canvas>` +
      `<div class="dun-empty">Preview to see the plan</div>` +
      `<div class="dun-bar"><i></i></div><div class="dun-st"> </div></div>`;
  const $f = f => body.querySelector(`[data-f="${f}"]`);
  const canvas = body.querySelector('canvas'), stEl = body.querySelector('.dun-st'), bar = body.querySelector('.dun-bar i');
  let plan = null, seed = Math.floor(Math.random() * 1e6), working = false, makeBtn = null;
  const read = () => {
    for (const f of ['kit', 'look', 'density', 'clutter', 'fences', 'inside']) V[f] = $f(f).value;
    for (const c of body.querySelectorAll('[data-c]')) V[c.dataset.c] = c.checked;
    V.name = $f('name').value.trim();
    TOWN.set = Object.assign({}, V);
    townSave();
  };
  for (const b of body.querySelectorAll('[data-size]')) b.onclick = () => {
    V.size = b.dataset.size;
    for (const x of body.querySelectorAll('[data-size]')) x.classList.toggle('on', x === b);
  };
  const setBusy = on => {
    working = on;
    for (const b of body.querySelectorAll('.dun-acts button')) b.disabled = on || (b.dataset.a === 'again' && !plan);
    if (makeBtn) makeBtn.disabled = on || !plan;
  };
  const lay = async next => {
    if (working) return;
    read();
    if (next) seed++;
    setBusy(true);
    plan = null;
    bar.style.width = '30%';
    stEl.textContent = 'Laying out the streets and buildings';
    try {
      const r = await post('/api/town/plan', Object.assign({}, V, {world: OUT.world, at, seed}));
      if (r.error) throw new Error(r.error);
      plan = r;
      bar.style.width = '100%';
      const p = r.report, k = p.kinds || {};
      stEl.textContent = `${p.buildings} building${p.buildings === 1 ? "" : "s"} (${Object.entries(k).map(([a, n]) => n + ' ' + (n === 1 ? a : a.replace(/y$/, 'ie') + 's')).join(', ')}), ` +
        `${p.yard + p.street} things, ${p.removed} trees and rocks cleared · nothing floating`;
      stEl.title = `Like ${(p.like || []).join(', ')}: buildings ${p.spacing} apart, doors ${p.setback} from a street ${p.width} wide` +
        (p.buildings < p.asked ? ` · ${p.asked} asked: the rest found no level ground clear of the streets` : '');
      townDraw(canvas, r);
      body.querySelector('.dun-empty').style.display = 'none';
    } catch (e) {
      stEl.textContent = e.message;
      stEl.title = e.message;
      bar.style.width = '0%';
    } finally { setBusy(false); }
  };
  body.querySelector('[data-a="lay"]').onclick = () => lay(false);
  body.querySelector('[data-a="again"]').onclick = () => lay(true);
  canvas.onmousemove = e => {
    if (!plan) return;
    const r = canvas.getBoundingClientRect(), hit = townHit(canvas, plan, e.clientX - r.left, e.clientY - r.top);
    canvas.title = hit ? `${hit.role}: ${hit.edid}` : '';
  };
  TOWN.open = 'dialog';
  const ok = await dialog({title: 'New town', body, width: 860, buttons: [['Cancel', false], ['Make', () => !!plan && !working, true]],
    onOpen: back => {
      makeBtn = back.querySelector('.dlg-f .primary');
      makeBtn.disabled = true;
      makeBtn.title = 'Preview it first';
    }});
  if (!ok || !plan) return;
  V.name = $f('name').value.trim();            // (named after the preview: the name doesn't change the layout)
  TOWN.set.name = V.name;
  townSave();
  TOWN.open = 'building';
  await townMake(Object.assign({}, V, {world: OUT.world, at, seed}));
}

function townFrame(canvas, p){
  const [cx0, cy0, cx1, cy1] = p.rect;
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  const add = (x, y) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); };
  for (const r of p.roads) for (const [x, y] of r.pts) add(x, y);
  for (const b of p.buildings) for (const [x, y] of b.box) add(x, y);
  x0 -= 600; y0 -= 600; x1 += 600; y1 += 600;
  const W_ = canvas.width, H = canvas.height, pad = 14;
  const k = Math.min((W_ - 2 * pad) / Math.max(1, x1 - x0), (H - 2 * pad) / Math.max(1, y1 - y0));
  const ox = (W_ - (x1 - x0) * k) / 2, oy = (H - (y1 - y0) * k) / 2;
  return {k, X: x => ox + (x - x0) * k, Y: y => H - (oy + (y - y0) * k), cells: [cx0, cy0, cx1, cy1]};
}

function townDraw(canvas, p){
  const g = canvas.getContext('2d'), F = townFrame(canvas, p);
  const css = getComputedStyle(document.body);
  g.clearRect(0, 0, canvas.width, canvas.height);
  g.fillStyle = css.getPropertyValue('--bg').trim() || '#1b1d22';
  g.fillRect(0, 0, canvas.width, canvas.height);
  // (cell lines, faint: 4096 apart)
  g.strokeStyle = 'rgba(128,128,128,.18)'; g.lineWidth = 1;
  const [a, b, c, d] = F.cells;
  for (let x = a; x <= c + 1; x++){ g.beginPath(); g.moveTo(F.X(x * 4096), 0); g.lineTo(F.X(x * 4096), canvas.height); g.stroke(); }
  for (let y = b; y <= d + 1; y++){ g.beginPath(); g.moveTo(0, F.Y(y * 4096)); g.lineTo(canvas.width, F.Y(y * 4096)); g.stroke(); }
  g.strokeStyle = '#8a7350'; g.lineCap = 'round'; g.lineJoin = 'round';
  for (const r of p.roads){
    g.lineWidth = Math.max(2, 2 * r.hw * F.k);
    g.beginPath();
    r.pts.forEach(([x, y], i) => i ? g.lineTo(F.X(x), F.Y(y)) : g.moveTo(F.X(x), F.Y(y)));
    g.stroke();
  }
  for (const it of p.items){
    g.fillStyle = it.what === 'wall' ? '#b0b0b0' : it.what === 'street' ? '#c9a86a' : '#7c9a6a';
    g.fillRect(F.X(it.p[0]) - 1, F.Y(it.p[1]) - 1, 2, 2);
  }
  for (const bd of p.buildings){
    g.fillStyle = TOWN_COLOURS[bd.role] || '#8592a8';
    g.globalAlpha = 0.85;
    g.beginPath();
    bd.box.forEach(([x, y], i) => i ? g.lineTo(F.X(x), F.Y(y)) : g.moveTo(F.X(x), F.Y(y)));
    g.closePath(); g.fill();
    g.globalAlpha = 1;
    g.fillStyle = '#fff';
    g.beginPath(); g.arc(F.X(bd.door.p[0]), F.Y(bd.door.p[1]), 3, 0, 7); g.fill();
  }
  g.font = '600 11px Inter, system-ui, sans-serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  for (const bd of p.buildings){
    if (bd.role === 'house') continue;
    const x = F.X(bd.p[0]), y = F.Y(bd.p[1]), t = bd.role === 'inn' ? 'Inn' : bd.role === 'smith' ? 'Smithy' : bd.role;
    const w = g.measureText(t).width + 8;
    g.fillStyle = 'rgba(0,0,0,.6)'; g.fillRect(x - w / 2, y - 8, w, 16);
    g.fillStyle = '#eee'; g.fillText(t, x, y);
  }
}

function townHit(canvas, p, mx, my){
  const F = townFrame(canvas, p);
  const sx = canvas.width / canvas.clientWidth, sy = canvas.height / canvas.clientHeight;
  mx *= sx; my *= sy;
  for (const b of p.buildings){
    const pts = b.box.map(([x, y]) => [F.X(x), F.Y(y)]);
    let inside = false;
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++){
      const [xi, yi] = pts[i], [xj, yj] = pts[j];
      if ((yi > my) !== (yj > my) && mx < (xj - xi) * (my - yi) / (yj - yi) + xi) inside = !inside;
    }
    if (inside) return b;
  }
  return null;
}

async function townMake(body){
  let r;
  try { r = await busy('Building the town (ground, buildings, interiors)', () => send('/api/town', body)); } catch (e) { return; }
  TOWN.last = Object.assign({}, body, {town: r.town});
  await loadCells();
  for (const c of OUT.cells.values()) c.groundTouched = true;
  await outsideResync();
  const p = r.report;
  toast(`${r.label}: ${p.interiors} interiors${p.rooms_furnished ? ', ' + p.rooms_furnished + ' rooms furnished' : ''}, ` +
    `${p.yard + p.street} things, nothing floating` + (p.navmesh ? `, navmesh: ${typeof p.navmesh.outside === 'string' ? p.navmesh.outside : 'made'}` : '') + ' (one Undo)', 'ok', 8000);
}

async function townAgain(){
  const s = TOWN.last;
  const top = (S.edits && S.edits.undo) || '';
  if (!s || !top.startsWith('New town')){ toast('Something else has changed since: New town makes a new one'); return; }
  await send('/api/undo', {});
  await townMake(Object.assign({}, s, {seed: s.seed + 1}));
}

// ---------- Populate ----------
const POP_HOW = [['fewer', 'Fewer'], ['game', 'As the game'], ['more', 'More']];

async function populateNew(){
  if (!S.state || S.state.loading || !S.state.forms){ toast('Still reading the game'); return; }
  const q = OUT.world ? townWhere() + '&cell=' : '?cell=' + encodeURIComponent(S.openCell || '');
  let st = await get('/api/populate' + q);
  if (st.error){ fail(st.error); return; }
  if (!st.ready){
    try { st = await townReady('Populate'); } catch (e) { fail(e.message); return; }
    if (!st) return;
    st = await get('/api/populate' + q);
  }
  let what = null;
  if (st.kind === 'town') what = {label: 'Town', choices: st.towns.map(t => [t.id, `${t.name} (${t.places.length} buildings)`])};
  else if (st.kind === 'dungeon'){
    if (!st.known){ fail('Skyforge hasn’t seen who lives in the game’s dungeons of this style'); return; }
    what = {label: 'Dungeon', text: 'Its style’s leveled enemies, as many as the game’s hold, a boss in the boss chamber'};
  } else if (st.kind) what = {label: st.kind === 'inn' ? 'Inn' : 'House', text: st.kind === 'inn' ?
    'An innkeeper, a bard as often as the game’s inns have one, patrons' : 'A household: jobs, a home, beds of their own'};
  if (!what){ toast('Populate works on a town made with New town (outside, near it), a house, an inn or a New dungeon'); return; }
  const set = JSON.parse(localStorage.getItem('skyforge-populate') || '{}');
  let how = set.how || 'game';
  const body = document.createElement('div');
  body.className = 'pop-dlg';
  body.innerHTML =
    (what.choices ? `<label class="dun-row"><span>${what.label}</span><select class="dlg-in" data-f="town">${what.choices.map(([v, l]) =>
      `<option value="${esc(v)}">${esc(l)}</option>`).join('')}</select></label>` :
      `<div class="dun-row"><span>${what.label}</span><b class="pop-what">${esc(what.text)}</b></div>`) +
    `<div class="dun-row"><span>People</span><div class="furn-seg">${POP_HOW.map(([v, l]) =>
      `<button data-how="${v}" class="${v === how ? 'on' : ''}">${l}</button>`).join('')}</div></div>` +
    `<div class="furn-note">New people are copies of the game’s villagers with names of their own; their faces are made at Save.</div>`;
  for (const b of body.querySelectorAll('[data-how]')) b.onclick = () => {
    how = b.dataset.how;
    for (const x of body.querySelectorAll('[data-how]')) x.classList.toggle('on', x === b);
  };
  const ok = await dialog({title: 'Populate', body, width: 460, buttons: [['Cancel', false], ['Populate', true, true]]});
  if (!ok) return;
  localStorage.setItem('skyforge-populate', JSON.stringify({how}));
  const req = {how, seed: Math.floor(Math.random() * 1e6)};
  if (st.kind === 'town') req.town = body.querySelector('[data-f="town"]').value;
  else req.cell = st.cell;
  let r;
  try { r = await busy('Placing people', () => send('/api/populate', req)); } catch (e) { return; }
  if (S.openCell && !OUT.world) await refresh(); else if (OUT.world) await outsideResync();
  const p = r.report;
  toast(st.kind === 'dungeon' ? `${r.label}: ${p.placed} enemies${p.boss ? ', a boss' : ''} (one Undo)` :
    `${r.label}: ${Object.entries(p.roles).map(([a, n]) => n + ' ' + a).join(', ')}; ` + (p.beds_owned ? `${p.beds_owned} bed${p.beds_owned === 1 ? "" : "s"} owned` : 'no beds there to own yet (Furnish this room)') + ' (one Undo)', 'ok', 8000);
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(x => x.label === 'New dungeon…');
  world.splice(at >= 0 ? at + 1 : world.length, 0, {label: 'New town…', key: 'Ctrl+Shift+T', run: () => townNew()},
    {label: 'Populate…', key: 'Ctrl+Shift+X', run: populateNew});
  world.push({label: 'Make another town', run: townAgain,
    off: () => !TOWN.last || !((S.edits && S.edits.undo) || '').startsWith('New town')});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && !e.altKey){
      const k = (e.key || '').toLowerCase();
      if (k === 't'){ e.preventDefault(); townNew(); }
      else if (k === 'x'){ e.preventDefault(); populateNew(); }   // (Ctrl+Shift+H is Ghost, the CK's: picking.js)
    }
  });
  const keys = KEY_SHEET.find(g => g[0] === 'Everything else');
  if (keys) keys[1].splice(keys[1].length - 1, 0, ['Ctrl+Shift+T', 'New town'], ['Ctrl+Shift+X', 'Populate']);
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (OUT.world) E.push({label: 'New town…', icon: 'plus', group: 'Tools', key: 'Ctrl+Shift+T', run: () => townNew(point)});
    E.push({label: 'Populate…', icon: 'plus', group: 'Tools', key: 'Ctrl+Shift+X', run: populateNew});
    return E;
  };
}
