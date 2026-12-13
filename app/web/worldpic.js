// ---------- World › New world from a picture… (reliefserve.py: POST /api/world/picture, POST/GET /api/world/frompicture) ----------
// A worldspace of your own from a greyscale height picture (16-bit PNG best), the way the agents' world tool makes one
// (the owner, 6 Dec 2026: "build new world from a picture next ... fold regions and towns into it"). The picture is
// shown with the sea tinted where the slider puts it, the regions' bands of height coloured on the land, the cell grid,
// and the towns pinned by a click. Make: the ground made and painted, the towns' map markers, the world map fitted (one
// Undo), then plants and trees grown by the same bands in the background.
const WPIC = {pic: null, img: null, grey: null, gw: 0, gh: 0, set: JSON.parse(localStorage.getItem('skyforge-worldpic') || '{}')};
const WPIC_COLOURS = ['#6f9a52', '#a3a35a', '#8d7a55', '#b9b9b9', '#5b8f8a', '#9a6f9a'];
const WPIC_TOP_TIP = 'How high the picture\'s highest point stands over the sea, in game units (the Throat of the World is about 36,000 over Skyrim\'s sea; Whiterun\'s hill about 1,800)';

function wpicSave(V){ localStorage.setItem('skyforge-worldpic', JSON.stringify({cells: V.cells, top: V.top, depth: V.depth, sea: V.sea, bands: V.bands, grow: V.grow})); }

async function wpOpen(){
  if (!S.state || S.state.loading || !S.state.forms) return toast('Still reading the game');
  let regions = [];
  try { regions = (await get('/api/landgen/regions')).regions || []; } catch (e){ regions = []; }
  const like = word => (regions.find(r => r.name === word) || regions[0] || {}).key;
  const V = Object.assign({name: '', cells: 48, turn: 0, sea: null, top: 12000, depth: 3000, grow: true, towns: [],
    bands: regions.length ? [{region: like('Marsh'), to: 400}, {region: like('Tundra'), from: 400, to: 4000}, {region: like('Mountains'), from: 4000}] : []},
    WPIC.set, {towns: [], turn: 0});
  // (saved bands only when they name regions there are; else the defaults: a world made before the land was learnt
  // had saved none)
  const have = new Set(regions.map(r => r.key));
  if (regions.length && !(V.bands || []).some(b => have.has(b.region)))
    V.bands = [{region: like('Marsh'), to: 400}, {region: like('Tundra'), from: 400, to: 4000}, {region: like('Mountains'), from: 4000}];
  V.bands = (V.bands || []).filter(b => have.has(b.region));
  const types = typeof MAP_MARKER_TYPES !== 'undefined' ? MAP_MARKER_TYPES.filter(t => t !== 'None') : ['City', 'Town', 'Settlement'];
  const box = document.createElement('div');
  box.className = 'dun-dlg wp-dlg';
  box.innerHTML =
    `<div class="dun-side">` +
      `<div class="dun-row"><span>Picture</span><button class="wp-pick" title="A greyscale height picture: light is high, dark is low. A 16-bit PNG keeps the most detail">Choose…</button><b class="wp-file">none yet</b></div>` +
      `<input type="file" class="wp-input" accept=".png,image/png" hidden>` +
      `<label class="dun-row"><span>Name</span><input class="dlg-in wp-name" placeholder="New Land" value="${esc(V.name || '')}"></label>` +
      `<label class="dun-row" title="How many cells the picture is across, west to east (a cell is 4096 units, about 58 m)"><span>Size</span><input class="dlg-in wp-cells" type="number" min="4" max="128" value="${V.cells}"><b class="wp-size"></b></label>` +
      `<label class="dun-row" title="Turn the land clockwise, as seen from above, to set its north (a few degrees; the world keeps the picture's shape)"><span>Turn</span><input class="wp-turn" type="range" min="-45" max="45" step="0.5" value="0"><b class="wp-turn-v">0°</b></label>` +
      `<label class="dun-row" title="The picture's grey that becomes the sea's edge: darker is under the water"><span>Sea level</span><input class="wp-sea" type="range" min="0" max="1" step="0.001" value="0.2"><b class="wp-sea-v"></b></label>` +
      `<label class="dun-row" title="${esc(WPIC_TOP_TIP)}"><span>Highest</span><input class="dlg-in wp-top" type="number" step="500" value="${V.top}"></label>` +
      `<label class="dun-row" title="How far under the sea its floor goes, at most"><span>Sea floor</span><input class="dlg-in wp-depth" type="number" step="250" value="${V.depth}"></label>` +
      `<div class="wp-h">Regions by height <i title="Each band of height over the sea is painted and grown as that region of Skyrim has it: its ground textures, and its trees, plants and rocks">?</i></div>` +
      (regions.length ? `<div class="wp-bands"></div><div class="wp-row"><button class="wp-band-add">Add band</button>` +
        `<label class="tw-ck" title="Grow the regions' trees, plants and rocks over the land after it's made (in the background: World › Dress the whole world shows how far)"><input type="checkbox" class="wp-grow" ${V.grow ? 'checked' : ''}>Plants and trees</label></div>`
        : `<div class="furn-note">Skyforge hasn't learnt the game's land yet, so the world gets one texture. <button class="wp-learn">Learn it</button> (about 3 minutes, once).</div>`) +
      `<div class="wp-h">Towns <i title="Click the picture to put a town there: it gets a map marker of its name and kind">?</i></div>` +
      `<div class="wp-towns"><div class="furn-note">Click the picture to add one.</div></div>` +
    `</div>` +
    `<div class="dun-view"><canvas class="wp-cv" width="560" height="420"></canvas>` +
      `<div class="dun-empty wp-empty">Choose a height picture</div>` +
      `<div class="dun-bar"><i></i></div><div class="dun-st wp-st"> </div></div>`;
  const $q = s => box.querySelector(s);
  const cv = $q('.wp-cv'), st = $q('.wp-st');
  let makeBtn = null;
  const ready = () => { if (makeBtn) makeBtn.disabled = !WPIC.pic; };

  // ----- the bands and towns lists -----
  const bandRow = (b, i) => `<div class="wp-band" data-i="${i}"><i style="background:${WPIC_COLOURS[i % WPIC_COLOURS.length]}"></i>` +
    `<select class="wp-reg">${regions.map(r => `<option value="${esc(r.key)}" ${r.key === b.region ? 'selected' : ''}>${esc(r.name)}</option>`).join('')}</select>` +
    `<input class="wp-from" placeholder="sea" value="${b.from ?? ''}" title="From this height over the sea (empty: from the shore)">` +
    `<span>to</span><input class="wp-to" placeholder="top" value="${b.to ?? ''}" title="Up to this height (empty: to the top)">` +
    `<button class="ib wp-x" title="Remove this band">${icon('x')}</button></div>`;
  const drawBands = () => { const el = $q('.wp-bands'); if (el) el.innerHTML = V.bands.map(bandRow).join(''); };
  const readBands = () => {
    V.bands = [...box.querySelectorAll('.wp-band')].map(row => {
      const n = v => v.trim() === '' || isNaN(+v) ? undefined : +v;
      return {region: row.querySelector('.wp-reg').value, from: n(row.querySelector('.wp-from').value), to: n(row.querySelector('.wp-to').value)};
    });
  };
  const drawTowns = () => {
    $q('.wp-towns').innerHTML = V.towns.length ? V.towns.map((t, i) => `<div class="wp-town" data-i="${i}"><b>${i + 1}</b>` +
      `<input class="wp-tname" value="${esc(t.name)}" title="The town's name on the map">` +
      `<select class="wp-ttype">${types.map(k => `<option ${k === t.type ? 'selected' : ''}>${esc(k)}</option>`).join('')}</select>` +
      `<button class="ib wp-tx" title="Take this town away">${icon('x')}</button></div>`).join('')
      : `<div class="furn-note">Click the picture to add one.</div>`;
  };
  drawBands();
  box.addEventListener('input', e => {
    if (e.target.closest('.wp-band')) { readBands(); draw(); }
    const tr = e.target.closest('.wp-town');
    if (tr){ const t = V.towns[+tr.dataset.i]; t.name = tr.querySelector('.wp-tname').value; t.type = tr.querySelector('.wp-ttype').value; draw(); }
  });
  box.addEventListener('change', e => { if (e.target.closest('.wp-band')) { readBands(); draw(); } });
  box.addEventListener('click', e => {
    const x = e.target.closest('.wp-x'), tx = e.target.closest('.wp-tx');
    if (x){ readBands(); V.bands.splice(+x.closest('.wp-band').dataset.i, 1); drawBands(); draw(); }
    if (tx){ V.towns.splice(+tx.closest('.wp-town').dataset.i, 1); drawTowns(); draw(); }
  });
  const add = $q('.wp-band-add');
  if (add) add.onclick = () => { readBands(); const last = V.bands[V.bands.length - 1]; V.bands.push({region: regions[0].key, from: last && last.to !== undefined ? last.to : undefined}); drawBands(); draw(); };
  const learn = $q('.wp-learn');
  if (learn) learn.onclick = async () => { const r = await post('/api/landgen/learn', {}); if (r.error) fail(r.error); else toast('Learning the game’s land: a few minutes, in the background. Open this window again after', 'info', 8000); };

  // ----- the picture -----
  $q('.wp-pick').onclick = () => $q('.wp-input').click();
  $q('.wp-input').onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    st.textContent = 'Reading the picture';
    const url = await new Promise(ok => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result)); rd.readAsDataURL(f); });
    let r;
    try { r = await busy('Reading the picture', () => send('/api/world/picture', {name: f.name, data: url.split(',')[1] || ''})); } catch (err){ st.textContent = ''; return; }
    WPIC.pic = r;
    const img = new Image();
    await new Promise(ok => { img.onload = ok; img.onerror = ok; img.src = url; });
    WPIC.img = img;
    // (the picture's greys at the canvas's size, read once: the sea and bands are drawn from them)
    const k = Math.min(cv.width / img.width, cv.height / img.height);
    WPIC.gw = Math.max(1, Math.round(img.width * k)); WPIC.gh = Math.max(1, Math.round(img.height * k));
    const off = document.createElement('canvas'); off.width = WPIC.gw; off.height = WPIC.gh;
    const g = off.getContext('2d'); g.drawImage(img, 0, 0, WPIC.gw, WPIC.gh);
    const d = g.getImageData(0, 0, WPIC.gw, WPIC.gh).data;
    WPIC.grey = new Float32Array(WPIC.gw * WPIC.gh);
    for (let i = 0; i < WPIC.grey.length; i++) WPIC.grey[i] = d[i * 4] / 255;
    $q('.wp-file').textContent = `${r.name} · ${r.w} × ${r.h}`;
    $q('.wp-file').title = r.path;
    const sea = $q('.wp-sea');
    sea.min = r.lo; sea.max = r.hi;
    sea.value = V.sea !== null && V.sea >= r.lo && V.sea <= r.hi ? V.sea : r.lo + (r.hi - r.lo) * 0.2;
    if (!$q('.wp-name').value) $q('.wp-name').value = r.name.replace(/\.png$/i, '');
    $q('.wp-empty').style.display = 'none';
    st.textContent = 'Click the picture to put a town there';
    ready(); size(); draw();
  };
  const size = () => {
    const c = Math.max(1, +$q('.wp-cells').value || 1);
    if (!WPIC.pic){ $q('.wp-size').textContent = ''; return; }
    const rows = Math.max(1, Math.round(WPIC.pic.h / (WPIC.pic.w / c)));
    $q('.wp-size').textContent = `${c} × ${rows} cells`;
    $q('.wp-size').title = `${(c * rows).toLocaleString()} cells. Skyrim's own land is about 119 × 94; the most is 128 each way.` +
      (c > 128 || rows > 128 ? ' Too big: use fewer cells.' : '');
    $q('.wp-size').classList.toggle('wp-bad', c > 128 || rows > 128);
  };
  for (const s of ['.wp-cells']) $q(s).oninput = () => { size(); draw(); };
  $q('.wp-turn').oninput = e => { $q('.wp-turn-v').textContent = (+e.target.value).toFixed(1).replace(/\.0$/, '') + '°'; draw(); };
  $q('.wp-sea').oninput = () => draw();
  $q('.wp-top').oninput = () => draw();

  // ----- drawing: the picture, the sea, the bands, the grid, the towns -----
  const frame = () => {
    const ox = (cv.width - WPIC.gw) / 2, oy = (cv.height - WPIC.gh) / 2;
    const a = (+$q('.wp-turn').value || 0) * Math.PI / 180;
    return {ox, oy, a, cx: cv.width / 2, cy: cv.height / 2, k: WPIC.pic ? WPIC.gw / WPIC.pic.w : 1};
  };
  // (a canvas point to the picture's pixels: the drawing is turned clockwise round the middle)
  const toPic = (mx, my) => {
    const F = frame(), dx = mx - F.cx, dy = my - F.cy;
    const ux = dx * Math.cos(-F.a) - dy * Math.sin(-F.a), uy = dx * Math.sin(-F.a) + dy * Math.cos(-F.a);
    return [(ux + F.cx - F.ox) / F.k, (uy + F.cy - F.oy) / F.k];
  };
  function draw(){
    const g = cv.getContext('2d');
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = '#14181c'; g.fillRect(0, 0, cv.width, cv.height);
    if (!WPIC.grey) return;
    const sea = +$q('.wp-sea').value, hi = WPIC.pic.hi, top = +$q('.wp-top').value || 12000;
    $q('.wp-sea-v').textContent = Math.round(100 * (sea - WPIC.pic.lo) / Math.max(1e-6, hi - WPIC.pic.lo)) + '%';
    const over = v => (v - sea) / Math.max(1e-6, hi - sea) * top;
    const img = g.createImageData(WPIC.gw, WPIC.gh);
    const col = V.bands.map((b, i) => { const c = WPIC_COLOURS[i % WPIC_COLOURS.length]; return [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)]; });
    for (let i = 0; i < WPIC.grey.length; i++){
      const v = WPIC.grey[i], o = i * 4;
      let r, gg, b;
      if (v < sea){ const d = Math.min(1, (sea - v) / Math.max(0.02, sea - WPIC.pic.lo)); r = 40 - 20 * d; gg = 80 - 35 * d; b = 120 - 30 * d; }
      else {
        const h = over(v), shade = 0.55 + 0.45 * v;
        let bi = V.bands.findIndex(bd => (bd.from === undefined || h >= bd.from) && (bd.to === undefined || h < bd.to));
        const c = bi >= 0 ? col[bi] : [140, 140, 140];
        r = c[0] * shade; gg = c[1] * shade; b = c[2] * shade;
      }
      img.data[o] = r; img.data[o + 1] = gg; img.data[o + 2] = b; img.data[o + 3] = 255;
    }
    const F = frame();
    const off = document.createElement('canvas'); off.width = WPIC.gw; off.height = WPIC.gh;
    off.getContext('2d').putImageData(img, 0, 0);
    g.translate(F.cx, F.cy); g.rotate(F.a); g.translate(-F.cx, -F.cy);
    g.drawImage(off, F.ox, F.oy);
    // (the cells: a line every cell across, faint)
    const c = Math.max(1, +$q('.wp-cells').value || 1), step = WPIC.gw / c;
    if (step >= 4){
      g.strokeStyle = 'rgba(0,0,0,.18)'; g.lineWidth = 1;
      for (let x = F.ox; x <= F.ox + WPIC.gw + 0.5; x += step){ g.beginPath(); g.moveTo(x, F.oy); g.lineTo(x, F.oy + WPIC.gh); g.stroke(); }
      for (let y = F.oy; y <= F.oy + WPIC.gh + 0.5; y += step){ g.beginPath(); g.moveTo(F.ox, y); g.lineTo(F.ox + WPIC.gw, y); g.stroke(); }
    }
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.font = '600 11px Inter, system-ui, sans-serif'; g.textBaseline = 'middle';
    V.towns.forEach((t, i) => {
      const px = F.ox + t.at[0] * F.k - F.cx, py = F.oy + t.at[1] * F.k - F.cy;
      const x = F.cx + px * Math.cos(F.a) - py * Math.sin(F.a), y = F.cy + px * Math.sin(F.a) + py * Math.cos(F.a);
      g.fillStyle = '#ffd27a'; g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill();
      g.strokeStyle = '#000'; g.lineWidth = 1; g.stroke();
      const label = `${i + 1} ${t.name}`, w = g.measureText(label).width + 8;
      g.fillStyle = 'rgba(0,0,0,.65)'; g.fillRect(x + 8, y - 8, w, 16);
      g.fillStyle = '#eee'; g.fillText(label, x + 12, y);
    });
    // (north is up)
    g.fillStyle = 'rgba(255,255,255,.7)'; g.font = '600 12px Inter, system-ui, sans-serif'; g.fillText('N ↑', cv.width - 34, 14);
  }
  cv.onclick = e => {
    if (!WPIC.pic) return;
    const r = cv.getBoundingClientRect();
    const [px, py] = toPic((e.clientX - r.left) * cv.width / r.width, (e.clientY - r.top) * cv.height / r.height);
    if (px < 0 || py < 0 || px > WPIC.pic.w || py > WPIC.pic.h) return;
    V.towns.push({name: 'Town ' + (V.towns.length + 1), type: 'Town', at: [Math.round(px), Math.round(py)]});
    drawTowns(); draw();
    const inputs = box.querySelectorAll('.wp-tname'); const last = inputs[inputs.length - 1];
    if (last){ last.focus(); last.select(); }
  };
  cv.style.cursor = 'crosshair';
  cv.title = 'Click to put a town here';

  const go = await dialog({title: 'New world from a picture', width: 980, body: box,
    buttons: [['Cancel', null], ['Make', () => !!WPIC.pic, true]],
    onOpen: back => { makeBtn = back.querySelector('.dlg-f .primary'); makeBtn.title = 'Choose a picture first'; ready(); }});
  if (!go || !WPIC.pic) return;
  readBands();
  Object.assign(V, {name: $q('.wp-name').value.trim() || 'New Land', cells: +$q('.wp-cells').value, turn: +$q('.wp-turn').value,
    sea: +$q('.wp-sea').value, top: +$q('.wp-top').value, depth: +$q('.wp-depth').value, grow: $q('.wp-grow') ? $q('.wp-grow').checked : V.grow});
  WPIC.set = V; wpicSave(V);
  const body = {path: WPIC.pic.path, lo: WPIC.pic.lo, hi: WPIC.pic.hi, name: V.name, cells: V.cells, turn: V.turn, sea: V.sea,
    top: V.top, depth: V.depth, bands: V.bands.filter(b => b.region), grow: V.grow, towns: V.towns};
  if (!await wpNumpy()) return;
  const s = await post('/api/world/frompicture', body);
  if (s.error) return fail(s.error);
  const label = document.querySelector('#busy > span');
  const r = await busy('Making the world', () => new Promise(done => {
    const tick = async () => {
      let p;
      try { p = await get('/api/world/frompicture'); } catch (e){ setTimeout(tick, 1500); return; }
      if (p.state === 'running'){ if (label) label.textContent = p.step + '…'; setTimeout(tick, 800); }
      else done(p);
    };
    tick();
  }));
  if (r.state === 'error') return fail(r.error);
  const res = r.result || {};
  if (typeof showEdits === 'function') showEdits(res.edits);
  toast(`${V.name}: ${res.cells[0]} × ${res.cells[1]} cells, ${res.land_cells} of land, ${res.towns.length} town${res.towns.length === 1 ? '' : 's'} on the map (one Undo)` +
    (res.growing && !res.growing.error ? '. Plants and trees are growing in the background: World › Dress the whole world shows how far' : '') +
    (res.growing && res.growing.error ? '. Plants and trees: ' + res.growing.error : ''), 'ok', 12000);
  const first = res.towns[0];
  try { await openCellView(res.middle_cell, first ? {at: {p: [first.p[0], first.p[1] - 1200, first.p[2] + 900, 0, 0, 0]}} : {}); } catch (e){}
}

// numpy isn't in the download (it doubled it): asked for and fetched the first time a world is made (packages.py).
// false = the user cancelled; true = go on, with numpy or without.
function wpNumpy(){
  return numpyAsk('Skyforge makes and paints a big world in seconds with numpy, a free maths library',
    'Without it a big world can take many minutes, and its ground gets one texture.', 'numpy is ready: worlds from pictures are fast now');
}
// Any tool that needs numpy asks here first (roads of stones, far versions). why: one sentence; without: what happens
// without it (given = the tool can go on without, and 'Without it' is offered); a tool that can't gets false back.
async function numpyAsk(why, without, ready){
  let st;
  try { st = await get('/api/packages'); } catch (e){ return true; }
  if (st.numpy) return true;
  if (!st.can_fetch){ if (!without) toast('This needs numpy, and Skyforge fetches it only on 64-bit Windows: pip install numpy', 'err', 9000); return !!without; }
  const go = await dialog({title: 'Fetch numpy?', width: 440,
    body: `<p>${esc(why)}: about ${st.size} MB from pypi.org, fetched once.</p>` + (without ? `<p class="note">${esc(without)}</p>` : ''),
    buttons: [['Cancel', null], ...(without ? [['Without it', 'without']] : []), ['Fetch it', 'fetch', true]]});
  if (!go) return false;
  if (go === 'without') return true;
  const s = await post('/api/packages/fetch', {name: 'numpy'});
  if (s.error){ toast(s.error, 'err'); return false; }
  const label = document.querySelector('#busy > span');
  const r = await busy('Fetching numpy', () => new Promise(done => {
    const tick = async () => {
      let p;
      try { p = await get('/api/packages'); } catch (e){ setTimeout(tick, 1000); return; }
      const j = p.job || {};
      if (j.state === 'running'){
        if (label) label.textContent = j.total ? `Fetching numpy: ${(j.done / 1e6).toFixed(1)} of ${(j.total / 1e6).toFixed(1)} MB ${Math.round(100 * j.done / j.total)}%` : 'Fetching numpy…';
        setTimeout(tick, 400);
      } else done(p);
    };
    tick();
  }));
  if (r.numpy){ toast(ready || 'numpy is ready', 'ok'); return true; }
  if (!without){ toast('numpy wasn\'t fetched: ' + ((r.job || {}).error || 'something stopped it.'), 'err', 9000); return false; }
  return await ask('numpy wasn\'t fetched', ((r.job || {}).error || 'Something stopped it.') + ' Go on without it?', 'Go on without', 'Cancel');
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'New world from a picture…', run: wpOpen});
}
