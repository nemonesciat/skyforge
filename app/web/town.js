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
const TOWN_STREET = [['middle', 'Round the middle', 'Skyforge lays the street along the flattest line through the middle'],
  ['drawn', 'Draw it', 'Draw the street on the map: the buildings follow it (on the game’s own road too)']];
const TOWN_SIDES = [['both', 'Both', 'Buildings on both sides of the street'], ['left', 'Left', 'Only on the left, going the way it was drawn'],
  ['right', 'Right', 'Only on the right, going the way it was drawn']];
const TOWN_SNAP_PX = 12;    // (a street point clicked this near a game road piece goes onto it)
const TOWN_MAP_R = 3;       // (the dialog's map: this many cells round the middle)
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
  if (st.own_ready) return st;        // (kits of one's own need no learning: townkit.py)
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
  const broken = (st.kits || []).filter(k => k.own && !k.models);
  if (broken.length) toast(broken.map(k => `${k.label}: ${k.error || 'can’t be used'}`).join(' · '));
  st.kits = (st.kits || []).filter(k => k.models);
  if (!st.kits.length){ fail('No kit of buildings in this load order that a town can be built from'); return; }
  const at = point && point.length >= 2 ? [point[0], point[1]] : [W.cam.position.x, W.cam.position.y];
  const V = Object.assign({kit: st.kits[0].id, size: 'village', density: 'normal', clutter: 'normal', fences: 'yards',
    look: 'auto', inside: 'furnished', inn: true, smith: true, roads: true, navmesh: false, street: 'middle', sides: 'both'}, TOWN.set);
  if (!st.kits.some(k => k.id === V.kit)) V.kit = st.kits[0].id;
  const seg = (f, opts) => `<div class="furn-seg">${opts.map(([v, l, tip]) =>
    `<button data-${f}="${v}" class="${v === V[f] ? 'on' : ''}" title="${esc(tip || '')}">${l}</button>`).join('')}</div>`;
  const sel = (f, opts) => `<select class="dlg-in" data-f="${f}">${opts.map(([v, l, tip]) =>
    `<option value="${v}" ${v === V[f] ? 'selected' : ''} title="${esc(tip || '')}">${esc(l)}</option>`).join('')}</select>`;
  const kitOpts = st.kits.map(k => [k.id, k.label, (k.own ? 'A kit of your own (Skyforge\\TownKits)' : 'Like ' + k.towns.join(', ')) +
    ` (${k.models} buildings)` + (k.missing && k.missing.length ? '. Not found: ' + k.missing.slice(0, 4).join(', ') : '')]);
  const snowTip = st.snowy ? 'This place is snow country: the snowy buildings' : 'The plain buildings (no snow here)';
  const body = document.createElement('div');
  body.className = 'dun-dlg';
  body.innerHTML =
    `<div class="dun-side">` +
      `<label class="dun-row"><span>Name</span><input class="dlg-in" data-f="name" placeholder="New Town" value="${esc(V.name || '')}"></label>` +
      `<label class="dun-row"><span>Kit</span>${sel('kit', kitOpts)}</label>` +
      `<label class="dun-row"><span>Look</span>${sel('look', [['auto', 'As the place', snowTip], ['plain', 'Plain'], ['snow', 'Snowy']])}</label>` +
      `<div class="dun-row"><span>Street</span>${seg('street', TOWN_STREET)}</div>` +
      `<div class="dun-row" data-for="middle"><span>Size</span>${seg('size', TOWN_SIZES)}</div>` +
      `<div class="dun-row" data-for="drawn"><span>Sides</span>${seg('sides', TOWN_SIDES)}</div>` +
      `<label class="dun-row" title="How far apart the buildings stand: the game’s towns measured"><span>Spacing</span>${sel('density', TOWN_DENSITY)}</label>` +
      `<label class="dun-row" title="Street things: barrels, hay, carts, woodpiles, as the kit’s towns have them a building"><span>Clutter</span>${sel('clutter', TOWN_CLUTTER)}</label>` +
      `<label class="dun-row"><span>Fences</span>${sel('fences', TOWN_FENCES)}</label>` +
      `<label class="dun-row"><span>Inside</span>${sel('inside', TOWN_INSIDE)}</label>` +
      `<div class="dun-row"><span></span><label class="tw-ck" title="An inn, nearest the middle"><input type="checkbox" data-c="inn" ${V.inn ? 'checked' : ''}>Inn</label>` +
        `<label class="tw-ck" title="A smithy"><input type="checkbox" data-c="smith" ${V.smith ? 'checked' : ''}>Smithy</label></div>` +
      `<div class="dun-row"><span></span><label class="tw-ck" title="Paint the streets with the street ground of the kit’s towns"><input type="checkbox" data-c="roads" ${V.roads ? 'checked' : ''}>Streets</label><label class="tw-ck" title="Generate a navmesh for the town’s cells and its interiors after (a few seconds a cell)"><input type="checkbox" data-c="navmesh" ${V.navmesh ? 'checked' : ''}>Navmesh after</label></div>` +
      `<div class="dun-acts"><button class="primary" data-a="lay">Preview</button><button data-a="again" disabled>Another layout</button>` +
        `<button data-a="clear" data-for="drawn" title="Take away the streets drawn">Clear streets</button></div>` +
      `<div class="furn-note" data-for="middle">Round the map’s marker (click the map to move it). Buildings face the street at the game’s distances; the ground is levelled under each.</div>` +
      `<div class="furn-note" data-for="drawn">Click points on the map; double-click or right-click ends a street. Start one on the game’s own road (brown) to build along it. Click a building in the preview to change it.</div>` +
    `</div>` +
    `<div class="dun-view"><canvas width="520" height="380"></canvas>` +
      `<div class="dun-empty">Reading the land…</div><div class="tw-pop" hidden></div>` +
      `<div class="dun-bar"><i></i></div><div class="dun-st"> </div></div>`;
  const $f = f => body.querySelector(`[data-f="${f}"]`);
  const canvas = body.querySelector('canvas'), stEl = body.querySelector('.dun-st'), bar = body.querySelector('.dun-bar i');
  let plan = null, seed = Math.floor(Math.random() * 1e6), working = false, makeBtn = null;
  let relief = null, streets = (TOWN.streets && TOWN.streets.world === OUT.world) ? TOWN.streets.lines.map(l => l.slice()) : [];
  let draft = null, hover = null, edits = {drop: [], side: {}, other: {}};
  const pop = body.querySelector('.tw-pop');
  // (the whole map round the middle while drawing; zoomed to the town once there's a plan)
  const frame = () => relief ? twFrame(canvas, relief, plan) : null;
  const redraw = () => {
    if (!relief) return;
    townDraw(canvas, plan, frame(), relief, {streets: V.street === 'drawn' ? streets : [], draft, hover, at: V.street === 'drawn' ? null : at, edits});
  };
  const modeShow = () => {
    for (const el of body.querySelectorAll('[data-for]')) el.style.display = el.dataset.for === V.street ? '' : 'none';
  };
  const unplan = () => { plan = null; if (makeBtn){ makeBtn.disabled = true; } body.querySelector('[data-a="again"]').disabled = true; };
  const keepStreets = () => { TOWN.streets = {world: OUT.world, lines: streets.map(l => l.slice())}; };
  const read = () => {
    for (const f of ['kit', 'look', 'density', 'clutter', 'fences', 'inside']) V[f] = $f(f).value;
    for (const c of body.querySelectorAll('[data-c]')) V[c.dataset.c] = c.checked;
    V.name = $f('name').value.trim();
    TOWN.set = Object.assign({}, V);
    townSave();
  };
  for (const f of ['size', 'street', 'sides']) for (const b of body.querySelectorAll(`[data-${f}]`)) b.onclick = () => {
    V[f] = b.dataset[f];
    for (const x of body.querySelectorAll(`[data-${f}]`)) x.classList.toggle('on', x === b);
    if (f !== 'size' || V.street === 'middle'){ unplan(); edits = {drop: [], side: {}, other: {}}; }
    modeShow(); redraw();
  };
  modeShow();
  const setBusy = on => {
    working = on;
    for (const b of body.querySelectorAll('.dun-acts button')) b.disabled = on || (b.dataset.a === 'again' && !plan);
    pop.hidden = true;
    if (makeBtn) makeBtn.disabled = on || !plan;
  };
  const lay = async next => {
    if (working) return;
    read();
    if (next){ seed++; edits = {drop: [], side: {}, other: {}}; }
    if (V.street === 'drawn' && !streets.length){ stEl.textContent = 'Draw the street on the map first: click points, double-click to end'; return; }
    setBusy(true);
    plan = null;
    bar.style.width = '30%';
    stEl.textContent = 'Laying out the streets and buildings';
    try {
      const r = await post('/api/town/plan', townBody(V, at, seed, streets, edits));
      if (r.error) throw new Error(r.error);
      plan = r;
      bar.style.width = '100%';
      const p = r.report, k = p.kinds || {};
      stEl.textContent = `${p.buildings} building${p.buildings === 1 ? "" : "s"} (${Object.entries(k).map(([a, n]) => n + ' ' + (n === 1 ? a : a.replace(/y$/, 'ie') + 's')).join(', ')}), ` +
        `${p.yard + p.street} things, ${p.removed} trees and rocks cleared · nothing floating`;
      stEl.title = `Like ${(p.like || []).join(', ')}: buildings ${p.spacing} apart, doors ${p.setback} from a street ${p.width} wide` +
        (p.buildings < p.asked ? ` · ${p.asked} asked: the rest found no level ground clear of the streets` : '');
      redraw();
    } catch (e) {
      stEl.textContent = e.message;
      stEl.title = e.message;
      bar.style.width = '0%';
    } finally { setBusy(false); }
  };
  body.querySelector('[data-a="lay"]').onclick = () => lay(false);
  body.querySelector('[data-a="again"]').onclick = () => lay(true);
  body.querySelector('[data-a="clear"]').onclick = () => { streets = []; draft = null; keepStreets(); unplan(); redraw(); };
  // (the map: the land round the town, the game's roads and buildings on it)
  (async () => {
    const cx = Math.floor(at[0] / 4096), cy = Math.floor(at[1] / 4096), R = TOWN_MAP_R;
    try {
      relief = await get(`/api/landgen/area?world=${encodeURIComponent(OUT.world)}&x0=${cx - R}&y0=${cy - R}&x1=${cx + R}&y1=${cy + R}`);
      body.querySelector('.dun-empty').style.display = 'none';
      redraw();
    } catch (e) { body.querySelector('.dun-empty').textContent = 'Preview to see the plan'; }
  })();
  const mouse = e => {
    const r = canvas.getBoundingClientRect();
    const px = (e.clientX - r.left) * canvas.width / r.width, py = (e.clientY - r.top) * canvas.height / r.height;
    return {px, py, w: frame() ? frame().inv(px, py) : null, cx: e.clientX - r.left, cy: e.clientY - r.top};
  };
  const endStreet = () => {
    if (!draft) return;
    const pts = draft.filter((p, k) => !k || Math.hypot(p[0] - draft[k - 1][0], p[1] - draft[k - 1][1]) > 64);
    draft = null;
    if (pts.length >= 2){ streets.push(pts); keepStreets(); unplan(); }
    else stEl.textContent = 'A street needs two points or more';
    redraw();
  };
  canvas.onmousemove = e => {
    const m = mouse(e);
    hover = draft && m.w ? m.w : null;
    if (draft) redraw();
    const hit = plan && townHit(canvas, plan, m.px, m.py, frame());
    canvas.title = hit ? `${hit.role}: ${hit.edid} · click to change it` : V.street === 'drawn' ? 'Click to draw the street' : 'Click to move the town’s middle';
    canvas.style.cursor = hit ? 'pointer' : 'crosshair';
  };
  canvas.onpointerdown = e => {
    if (!relief || working) return;
    const m = mouse(e);
    pop.hidden = true;
    if (e.button === 2){ e.preventDefault(); endStreet(); return; }
    const hit = plan && !draft && townHit(canvas, plan, m.px, m.py, frame());
    if (hit){ townEditPop(pop, hit, m.cx, m.cy, edits, () => lay(false)); return; }
    if (!m.w) return;
    if (V.street === 'drawn'){
      draft = draft || [];
      // (a click near one of the game's road pieces goes onto it: the map is coarse, a pixel is ~75 units)
      const F = frame(), reach = TOWN_SNAP_PX / F.k;
      let w = m.w, best = reach;
      for (const [x, y] of relief.roads || []){ const d = Math.hypot(x - m.w[0], y - m.w[1]); if (d < best){ best = d; w = [x, y]; } }
      draft.push([Math.round(w[0]), Math.round(w[1])]);
      unplan();
    } else {
      at[0] = m.w[0]; at[1] = m.w[1];
      unplan();
    }
    redraw();
  };
  canvas.ondblclick = () => endStreet();
  canvas.oncontextmenu = e => e.preventDefault();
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
  await townMake(townBody(V, at, seed, streets, edits));
}

// (the plan's request: drawn streets and the preview's edits only in Draw it)
function townBody(V, at, seed, streets, edits){
  const b = Object.assign({}, V, {world: OUT.world, at: at.slice(), seed});
  delete b.street;
  if (V.street === 'drawn'){ b.streets = streets; b.edits = edits; } else { delete b.sides; b.edits = edits; }
  return b;
}

// (a building clicked in the preview: take it out, the other side of its street, another building of its kind)
function townEditPop(pop, b, x, y, edits, again){
  const n = b.n;
  pop.innerHTML = `<b>${esc(b.edid)}</b>` +
    `<button data-e="drop">Take it out</button><button data-e="side">Other side of the street</button>` +
    `<button data-e="other">Another ${b.role === 'house' ? 'house' : 'one like it'}</button>` +
    (edits.drop.length || Object.keys(edits.side).length || Object.keys(edits.other).length ? `<button data-e="reset">Undo my changes</button>` : '');
  pop.style.left = Math.max(4, x - 10) + 'px'; pop.style.top = (y + 8) + 'px';
  pop.hidden = false;
  pop.onclick = e => {
    const k = e.target.dataset.e; if (!k) return;
    pop.hidden = true;
    if (k === 'drop') edits.drop.push(n);
    else if (k === 'side') edits.side[n] = {side: -(b.side || 1), at: [b.front[0], b.front[1]]};
    else if (k === 'other') edits.other[n] = (edits.other[n] || 0) + 1;
    else { edits.drop = []; edits.side = {}; edits.other = {}; }
    again();
  };
}

function twFrame(canvas, R, plan){
  const rx0 = R.x0 * 4096, ry0 = R.y0 * 4096, rx1 = (R.x1 + 1) * 4096, ry1 = (R.y1 + 1) * 4096;
  let x0 = rx0, y0 = ry0, x1 = rx1, y1 = ry1;
  if (plan && plan.buildings.length){
    x0 = 1e9; y0 = 1e9; x1 = -1e9; y1 = -1e9;
    const add = (x, y) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); };
    for (const r of plan.roads) for (const [x, y] of r.pts) add(x, y);
    for (const b of plan.buildings) for (const [x, y] of b.box) add(x, y);
    const m = 1200;
    x0 = Math.max(rx0, x0 - m); y0 = Math.max(ry0, y0 - m); x1 = Math.min(rx1, x1 + m); y1 = Math.min(ry1, y1 + m);
  }
  const W_ = canvas.width, H = canvas.height;
  const k = Math.min(W_ / (x1 - x0), H / (y1 - y0));
  const ox = (W_ - (x1 - x0) * k) / 2, oy = (H - (y1 - y0) * k) / 2;
  return {k, X: x => ox + (x - x0) * k, Y: y => H - (oy + (y - y0) * k),
    inv: (px, py) => {
      const x = x0 + (px - ox) / k, y = y0 + (H - py - oy) / k;
      return x < rx0 || x > rx1 || y < ry0 || y > ry1 ? null : [x, y];
    },
    cells: [R.x0, R.y0, R.x1, R.y1]};
}

function townDraw(canvas, p, F, R, o){
  const g = canvas.getContext('2d');
  g.clearRect(0, 0, canvas.width, canvas.height);
  g.fillStyle = '#14181c';
  g.fillRect(0, 0, canvas.width, canvas.height);
  // (the land: heights every 512, shaded from the north-west; water blue)
  const hs = R.heights, known = hs.filter(v => v !== null);
  const lo = Math.min(...known), hi = Math.max(...known), span = Math.max(1, hi - lo), cw = 512 * F.k + 1;
  for (let j = 0; j < R.h; j++) for (let i = 0; i < R.w; i++){
    const v = hs[j * R.w + i]; if (v === null) continue;
    const left = i ? hs[j * R.w + i - 1] : v, up = j ? hs[(j - 1) * R.w + i] : v;
    const shade = Math.max(0.55, Math.min(1.4, 1 + ((left ?? v) - v + (up ?? v) - v) / 500));
    let rgb;
    if (R.water !== null && v < R.water){ const d = Math.min(1, (R.water - v) / 1200); rgb = [44 - 20 * d, 78 - 30 * d, 104 - 22 * d]; }
    else { const t = (v - lo) / span; rgb = [70 + 90 * t, 92 + 60 * t, 58 + 70 * t].map(c => c * shade); }
    g.fillStyle = `rgb(${rgb.map(c => Math.max(0, Math.min(255, c | 0))).join(',')})`;
    const x = F.X(R.x0 * 4096 + i * 512), y = F.Y((R.y1 + 1) * 4096 - j * 512);
    g.fillRect(x - cw / 2, y - cw / 2, cw, cw);
  }
  g.strokeStyle = 'rgba(0,0,0,.25)'; g.lineWidth = 1;
  const [a, b, c, d] = F.cells;
  for (let x = a; x <= c + 1; x++){ g.beginPath(); g.moveTo(F.X(x * 4096), F.Y(b * 4096)); g.lineTo(F.X(x * 4096), F.Y((d + 1) * 4096)); g.stroke(); }
  for (let y = b; y <= d + 1; y++){ g.beginPath(); g.moveTo(F.X(a * 4096), F.Y(y * 4096)); g.lineTo(F.X((c + 1) * 4096), F.Y(y * 4096)); g.stroke(); }
  // (the game's own roads and buildings)
  g.fillStyle = '#8a6a44';
  for (const [x, y] of R.roads || []){ g.beginPath(); g.arc(F.X(x), F.Y(y), Math.max(2, 220 * F.k), 0, 7); g.fill(); }
  g.fillStyle = 'rgba(30,30,30,.75)';
  for (const [x, y] of R.built || []) g.fillRect(F.X(x) - 1.5, F.Y(y) - 1.5, 3, 3);
  g.lineCap = 'round'; g.lineJoin = 'round';
  const line = (pts, w, col, dash) => {
    g.strokeStyle = col; g.lineWidth = w; g.setLineDash(dash || []);
    g.beginPath(); pts.forEach(([x, y], i) => i ? g.lineTo(F.X(x), F.Y(y)) : g.moveTo(F.X(x), F.Y(y))); g.stroke();
    g.setLineDash([]);
  };
  if (p){
    for (const r of p.roads) line(r.pts, Math.max(2, 2 * r.hw * F.k), r.game ? 'rgba(232,210,160,.45)' : '#c8a46a');
    for (const it of p.items){
      g.fillStyle = it.what === 'wall' ? '#b0b0b0' : it.what === 'street' ? '#e0c890' : '#a8c890';
      g.fillRect(F.X(it.p[0]) - 1, F.Y(it.p[1]) - 1, 2, 2);
    }
  }
  // (the streets as drawn, and the one being drawn)
  for (const s of o.streets) line(s, 2, '#ffd27a', p ? [5, 4] : []);
  if (o.draft) line(o.draft.concat(o.hover ? [o.hover] : []), 1.5, '#ffd27a', [4, 3]);
  for (const s of o.streets.concat(o.draft ? [o.draft] : [])) for (const [x, y] of s){
    g.fillStyle = '#ffd27a'; g.beginPath(); g.arc(F.X(x), F.Y(y), 2.5, 0, 7); g.fill();
  }
  if (o.at){
    g.strokeStyle = '#ffd27a'; g.lineWidth = 2;
    const x = F.X(o.at[0]), y = F.Y(o.at[1]);
    g.beginPath(); g.moveTo(x - 7, y); g.lineTo(x + 7, y); g.moveTo(x, y - 7); g.lineTo(x, y + 7); g.stroke();
  }
  if (!p) return;
  for (const bd of p.buildings){
    g.fillStyle = TOWN_COLOURS[bd.role] || '#8592a8';
    g.globalAlpha = 0.9;
    g.beginPath();
    bd.box.forEach(([x, y], i) => i ? g.lineTo(F.X(x), F.Y(y)) : g.moveTo(F.X(x), F.Y(y)));
    g.closePath(); g.fill();
    g.globalAlpha = 1;
    if (o.edits && (o.edits.side[bd.n] || o.edits.other[bd.n])){ g.strokeStyle = '#fff'; g.lineWidth = 1.5; g.stroke(); }
    g.fillStyle = '#fff';
    g.beginPath(); g.arc(F.X(bd.door.p[0]), F.Y(bd.door.p[1]), 2.5, 0, 7); g.fill();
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

function townHit(canvas, p, mx, my, F){
  if (!p || !F) return null;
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
  const q = (OUT.world ? townWhere() + '&cell=' : '?cell=' + encodeURIComponent(S.openCell || '')) + '&races=1';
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
  const people = st.kind && st.kind !== 'dungeon';
  const races = st.races || [];
  const outfits = people ? ((await get('/api/records?type=OTFT&limit=5000').catch(() => null)) || {}).records || [] : [];
  const body = document.createElement('div');
  body.className = 'pop-dlg';
  body.innerHTML =
    (what.choices ? `<label class="dun-row"><span>${what.label}</span><select class="dlg-in" data-f="town">${what.choices.map(([v, l]) =>
      `<option value="${esc(v)}">${esc(l)}</option>`).join('')}</select></label>` :
      `<div class="dun-row"><span>${what.label}</span><b class="pop-what">${esc(what.text)}</b></div>`) +
    `<div class="dun-row"><span>People</span><div class="furn-seg">${POP_HOW.map(([v, l]) =>
      `<button data-how="${v}" class="${v === how ? 'on' : ''}">${l}</button>`).join('')}</div></div>` +
    (people ? `<label class="dun-row"><span>Race</span><select class="dlg-in" data-f="race"><option value="">As the game’s villagers</option>` +
      races.map(([k, n]) => `<option value="${esc(n)}">${esc(n)}</option>`).join('') + `<option value="mix">A mix…</option></select></label>` +
      `<label class="dun-row pop-mix" hidden><span>Mix</span><input class="dlg-in" data-f="mix" placeholder="Argonian 85, Dark Elf 10, Imperial 5"></label>` +
      `<label class="dun-row"><span>Outfits</span><input class="dlg-in" data-f="outfits" list="pop-otft" placeholder="guard: ArmorGuardOutfit, *: FarmClothesOutfit01"></label>` +
      `<datalist id="pop-otft">${outfits.map(x => `<option value="${esc(x.edid || '')}">`).join('')}</datalist>` : '') +
    `<div class="furn-note">New people are copies of the game’s villagers with names of their own; their faces are made at Save.` +
    (people ? ` Jobs: ${esc((st.jobs || []).join(', '))}; * is everyone grown.` : '') + `</div>`;
  const raceSel = body.querySelector('[data-f="race"]');
  if (raceSel){
    raceSel.value = set.race || '';
    body.querySelector('[data-f="mix"]').value = set.mix || '';
    body.querySelector('[data-f="outfits"]').value = set.outfits || '';
    const showMix = () => { body.querySelector('.pop-mix').hidden = raceSel.value !== 'mix'; };
    raceSel.onchange = showMix;
    showMix();
  }
  for (const b of body.querySelectorAll('[data-how]')) b.onclick = () => {
    how = b.dataset.how;
    for (const x of body.querySelectorAll('[data-how]')) x.classList.toggle('on', x === b);
  };
  const ok = await dialog({title: 'Populate', body, width: 460, buttons: [['Cancel', false], ['Populate', true, true]]});
  if (!ok) return;
  const req = {how, seed: Math.floor(Math.random() * 1e6)};
  const keep = {how};
  if (raceSel){
    keep.race = raceSel.value;
    keep.mix = body.querySelector('[data-f="mix"]').value.trim();
    keep.outfits = body.querySelector('[data-f="outfits"]').value.trim();
    if (keep.race === 'mix'){
      // ("Argonian 85, Dark Elf 10": a name and its share, by commas)
      req.races = keep.mix.split(',').map(x => x.trim()).filter(Boolean).map(x => {
        const m = x.match(/^(.*?)\s+([\d.]+)%?$/);
        return m ? [m[1], parseFloat(m[2])] : [x, 1];
      });
      if (!req.races.length){ fail('Give the mix as races and shares: Argonian 85, Dark Elf 10'); return; }
    } else if (keep.race) req.races = {[keep.race]: 1};
    if (keep.outfits){
      // ("guard: ArmorGuardOutfit, *: FarmClothesOutfit01"; one outfit alone is everyone's)
      req.outfits = {};
      for (const part of keep.outfits.split(',').map(x => x.trim()).filter(Boolean)){
        const at = part.indexOf(':');
        if (at > 0 && !part.slice(0, at).includes('.')) req.outfits[part.slice(0, at).trim()] = part.slice(at + 1).trim();
        else req.outfits['*'] = part;
      }
    }
  }
  localStorage.setItem('skyforge-populate', JSON.stringify(keep));
  if (st.kind === 'town') req.town = body.querySelector('[data-f="town"]').value;
  else req.cell = st.cell;
  let r;
  try { r = await busy('Placing people', () => send('/api/populate', req)); } catch (e) { return; }
  if (S.openCell && !OUT.world) await refresh(); else if (OUT.world) await outsideResync();
  const p = r.report;
  toast(st.kind === 'dungeon' ? `${r.label}: ${p.placed} enemies${p.boss ? ', a boss' : ''} (one Undo)` :
    `${r.label}: ${Object.entries(p.roles).map(([a, n]) => n + ' ' + a).join(', ')}; ` +
    (p.races ? Object.entries(p.races).map(([a, n]) => n + ' ' + a).join(', ') + '; ' : '') + (p.beds_owned ? `${p.beds_owned} bed${p.beds_owned === 1 ? "" : "s"} owned` : 'no beds there to own yet (Furnish this room)') + ' (one Undo)', 'ok', 8000);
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
