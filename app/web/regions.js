// ---------- Regions (views.py region_data / regions / region_generate): outlines and the Region Editor's objects ----------
// A region (REGN) is a coloured area of a worldspace (RPLD points) with sections: weather, sounds, map name, and the
// objects and grass the Region Editor scatters (RDOT / RDGS, edited in the Record panel). Here: every region's outline
// on the world map (the map's Regions button), the picked one's outline over the ground in the Render Window, and
// Generate objects: the region's objects placed over the ground inside its area (its density a cell, clusters, slopes,
// heights, sink and size), in every cell the area covers or the cells round the camera: one Undo.
// World › Regions, Ctrl+Shift+Y, right-click › Tools, a region's Record panel, right-click on the map.
const REG = {map: false, lists: {}, pick: null, data: null, line: null, lineCells: 0, busy: false};

async function regionsOf(world, again){
  if (!world) return [];
  if (!REG.lists[world] || again) REG.lists[world] = await get('/api/views/regions?world=' + encodeURIComponent(world)).catch(() => []);
  return REG.lists[world];
}

// ---------- the world map: outlines in each region's own colour, the picked one bright and named ----------
async function regionsMapToggle(on){
  REG.map = on === undefined ? !REG.map : on;
  $('wm-regions').classList.toggle('on', REG.map);
  if (REG.map && MAP.world) await regionsOf(MAP.world);
  mapDraw();
}
{
  $('wm-close').insertAdjacentHTML('beforebegin', `<button class="ib" id="wm-regions" title="Regions: every region's area, in its colour">${icon('layers')}</button>`);
  $('wm-regions').onclick = () => regionsMapToggle();
  const _draw = mapDraw;
  mapDraw = function(){
    _draw();
    if (!MAP.on || !MAP.img) return;
    const list = (REG.map && REG.lists[MAP.world]) || [];
    const picked = REG.data && REG.data.world === MAP.world && !list.some(r => r.key === REG.data.key) ? [REG.data] : [];
    if (!list.length && !picked.length) return;
    const g = $('wm-canvas').getContext('2d');
    g.save();
    g.font = '600 11.5px Inter, sans-serif'; g.textBaseline = 'middle';
    for (const r of list.concat(picked)){
      const on = REG.pick === r.key;
      if (!REG.map && !on) continue;
      for (const a of r.areas){
        if (a.points.length < 2) continue;
        g.beginPath();
        a.points.forEach((p, n) => { const [sx, sy] = m2s(p[0], p[1]); n ? g.lineTo(sx, sy) : g.moveTo(sx, sy); });
        g.closePath();
        g.fillStyle = r.colour + (on ? '55' : '22'); g.fill();
        g.strokeStyle = on ? '#ffe2a0' : r.colour; g.lineWidth = on ? 2.5 : 1.2; g.stroke();
      }
      if ((on || MAP.z * CELL > 14) && r.areas.length){
        const pts = r.areas[0].points, cx = pts.reduce((s, p) => s + p[0], 0) / pts.length, cy = pts.reduce((s, p) => s + p[1], 0) / pts.length;
        const [sx, sy] = m2s(cx, cy);
        g.lineWidth = 3; g.strokeStyle = '#000c'; g.strokeText(r.edid, sx - g.measureText(r.edid).width / 2, sy);
        g.fillStyle = on ? '#fff' : '#e8e0cc'; g.fillText(r.edid, sx - g.measureText(r.edid).width / 2, sy);
      }
    }
    g.restore();
  };
  const _world = mapWorld;
  mapWorld = async function(key){ const r = await _world(key); if (REG.map){ await regionsOf(key); mapDraw(); } return r; };
}
function regionsAt(x, y){
  const inside = (pts) => { let hit = false; for (let i = 0, j = pts.length - 1; i < pts.length; j = i++){
    const [xi, yi] = pts[i], [xj, yj] = pts[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / ((yj - yi) || 1e-9) + xi) hit = !hit; } return hit; };
  return ((REG.lists[MAP.world]) || []).filter(r => r.areas.some(a => inside(a.points)));
}
// (right-click on the map: the regions under the mouse)
{
  const _cm = cmShow;
  cmShow = function(e, entries, opts){
    if (e && e.target && e.target.id === 'wm-canvas' && REG.map && MAP.info){
      const r = e.target.getBoundingClientRect(), [x, y] = s2m(e.clientX - r.left, e.clientY - r.top);
      const here = regionsAt(x, y);
      entries = entries.concat(here.slice(0, 6).map(g => ({label: 'Region ' + g.edid, icon: 'layers', group: 'Regions here', gicon: 'layers',
        run: () => { regionPick(g.key); mapDraw(); openPanel('record'); showRecord(g.key); }})));
      entries.push({label: 'Hide the regions', icon: 'eyeoff', group: 'Regions here', gicon: 'layers', run: () => regionsMapToggle(false)});
    }
    return _cm(e, entries, opts);
  };
}

// ---------- the picked region ----------
async function regionPick(key){
  REG.pick = key;
  REG.data = key ? await get('/api/views/region?key=' + encodeURIComponent(key)).catch(() => null) : null;
  regionLine();
  return REG.data;
}

// the outline in the Render Window: a line over the ground (the ground that's loaded; elsewhere at the camera's height)
function regionLine(){
  if (REG.line){ W.scene.remove(REG.line); REG.line.geometry.dispose(); REG.line = null; }
  const r = REG.data;
  if (!r || !r.areas.length || typeof OUT === 'undefined' || OUT.world !== r.world) return;
  const pts = [];
  const z0 = W.cam.position.z - 300;
  for (const a of r.areas){
    const P = a.points;
    for (let i = 0; i < P.length; i++){
      const [ax, ay] = P[i], [bx, by] = P[(i + 1) % P.length], n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / 256));
      for (let k = 0; k < n; k++){
        const t0 = k / n, t1 = (k + 1) / n;
        for (const t of [t0, t1]){
          const x = ax + (bx - ax) * t, y = ay + (by - ay) * t, h = gbHeight(x, y);
          pts.push(x, y, (h === null ? z0 : h) + 24);
        }
      }
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
  REG.line = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({color: new THREE.Color(r.colour).lerp(new THREE.Color(0xffe2a0), 0.5), depthTest: false, transparent: true, opacity: 0.9}));
  REG.line.renderOrder = 9;               // (over mist and cloud: FX_ORDER, world.js)
  W.scene.add(REG.line);
  REG.lineCells = OUT.cells.size;
}
// (as more of the ground comes in, the line settles onto it)
setInterval(() => { if (REG.data && typeof OUT !== 'undefined' && OUT.world === REG.data.world && OUT.cells.size !== REG.lineCells) regionLine(); }, 1500);

// ---------- generating a region's objects ----------
async function regionGenerate(key, scope, btn){
  if (REG.busy) return;
  const r = REG.data && REG.data.key === key ? REG.data : await regionPick(key);
  if (!r) return;
  if (!r.objects.length) return toast('Add objects under Objects first (in this Record panel)');
  let cells = null;
  if (scope === 'here'){
    if (typeof OUT === 'undefined' || OUT.world !== r.world) return toast('Go outside into the region\'s worldspace first');
    const cx = Math.floor(W.cam.position.x / CELL), cy = Math.floor(W.cam.position.y / CELL);
    cells = []; for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) cells.push((cx + dx) + ',' + (cy + dy));
  }
  const seed = Math.floor(Math.random() * 1e9);
  REG.busy = true; if (btn) btn.disabled = true;
  try {
    const pv = await busy('Working out where ' + r.edid + '\'s objects go', () => post('/api/views/region/generate', {region: key, cells, seed, preview: true}));
    if (pv.error) return toast(pv.error, 'err');
    if (!pv.count) return toast('Nothing fitted: no ground there matched the region\'s slopes and heights');
    if (!await ask('Generate objects', `Place ${pv.count} object${pv.count === 1 ? '' : 's'} in ${pv.cells.length} cell${pv.cells.length === 1 ? '' : 's'} of ${r.edid}? One Undo takes them all away.`, 'Place')) return;
    const got = await busy('Placing ' + pv.count + ' objects', () => send('/api/views/region/generate', {region: key, cells, seed}));
    if (typeof refresh === 'function') await refresh();
    toast(`Placed ${got.count} in ${got.cells.length} cell${got.cells.length === 1 ? '' : 's'}`, 'ok');
  } catch (e){ /* (send has said what went wrong) */ }
  finally { REG.busy = false; if (btn) btn.disabled = false; }
}

// (the Region Editor's Obliterate: what this plugin placed of the region inside it taken away, one Undo)
async function regionObliterate(key){
  const r = REG.data && REG.data.key === key ? REG.data : await regionPick(key);
  if (!r) return;
  const pv = await busy('Finding ' + r.edid + '\'s objects', () => post('/api/views/region/obliterate', {region: key, preview: true}));
  if (pv.error) return toast(pv.error, 'warn');
  if (!pv.count) return toast('Nothing of ' + r.edid + ' to take away: none of its objects stand inside it in your plugin');
  if (!await ask('Obliterate', `Take away the ${pv.count} object${pv.count === 1 ? '' : 's'} of ${r.edid} your plugin placed inside it? One Undo brings them back.`, 'Take away')) return;
  const got = await busy('Taking ' + pv.count + ' objects away', () => send('/api/views/region/obliterate', {region: key}));
  if (typeof refresh === 'function') await refresh();
  toast('Took away ' + got.count + ' (one Undo)', 'ok');
}

async function regionShowMap(key){
  const r = await regionPick(key);
  if (!r || !r.world) return toast('That region has no worldspace');
  await mapOpen(r.world);
  if (r.areas.length){
    const all = r.areas.flatMap(a => a.points), xs = all.map(p => p[0]), ys = all.map(p => p[1]), cv = $('wm-canvas');
    MAP.cx = (Math.min(...xs) + Math.max(...xs)) / 2; MAP.cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    MAP.z = Math.max(0.004, Math.min(0.5, 0.7 * Math.min(cv.clientWidth / (Math.max(...xs) - Math.min(...xs) + 1), cv.clientHeight / (Math.max(...ys) - Math.min(...ys) + 1))));
  }
  mapDraw();
}
async function regionShowView(key){
  const r = await regionPick(key);
  if (!r || !r.areas.length) return toast('That region has no area');
  if (typeof OUT === 'undefined' || OUT.world !== r.world){
    const pts = r.areas[0].points, x = pts.reduce((s, p) => s + p[0], 0) / pts.length, y = pts.reduce((s, p) => s + p[1], 0) / pts.length;
    MAP.world = null; await mapOpen(r.world); await mapGo(x, y);
    setTimeout(regionLine, 2500);
  } else regionLine();
}

// a region's card in the Record panel: where it is, and Generate
async function regionCard(key){
  const body = $('rec-body');
  const r = await regionPick(key);
  if (!r || body.querySelector('.rg-card')) return;
  const card = document.createElement('div');
  card.className = 'card rg-card';
  const pts = r.areas.reduce((s, a) => s + a.points.length, 0);
  card.innerHTML = `<h5>${icon('layers')}Region <em>${r.areas.length} area${r.areas.length === 1 ? '' : 's'}</em></h5><div class="cb">` +
    `<div class="rg-row"><span class="rg-sw" style="background:${esc(r.colour)}"></span><span>${r.areas.length ? `${pts} points` : 'No area'} · ${r.objects.length} object${r.objects.length === 1 ? '' : 's'} · ${r.grass.length} grass</span></div>` +
    `<div class="rg-acts"><button data-act="map" ${r.areas.length ? '' : 'disabled'}>${icon('map')} World map</button>` +
    `<button data-act="view" ${r.areas.length ? '' : 'disabled'}>${icon('eye')} Render Window</button></div>` +
    `<div class="rg-acts"><button data-act="gen" ${r.objects.length && r.areas.length ? '' : 'disabled'} title="Every cell the area covers">${icon('plus')} Generate objects</button>` +
    `<button data-act="here" ${r.objects.length && r.areas.length ? '' : 'disabled'} title="Only the 3 x 3 cells round the camera">Round the camera</button>` +
    `<button data-act="oblit" ${r.objects.length && r.areas.length ? '' : 'disabled'} title="Take away the region's objects that your plugin placed inside it (the game's are never touched): the Creation Kit's Obliterate, one Undo">${icon('x')} Obliterate</button></div>` +
    (r.objects.length ? '' : `<div class="empty-note">Add objects under Objects to generate them</div>`) + `</div>`;
  const first = body.querySelector('#rc-plain');
  first ? body.insertBefore(card, first) : body.appendChild(card);
  card.querySelector('[data-act=map]').onclick = () => regionShowMap(key);
  card.querySelector('[data-act=view]').onclick = () => regionShowView(key);
  card.querySelector('[data-act=gen]').onclick = e => regionGenerate(key, 'all', e.currentTarget);
  card.querySelector('[data-act=here]').onclick = e => regionGenerate(key, 'here', e.currentTarget);
  card.querySelector('[data-act=oblit]').onclick = () => regionObliterate(key).catch(fail);
}

// ---------- reaching it ----------
function regionsOpen(){
  regionsMapToggle(true);
  if (!MAP.on) mapOpen();
}
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const b = $('rec-body') && $('rec-body').querySelector('.rc-head .badge');
    if (key && b && b.textContent === 'REGN') regionCard(key);
  };
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Regions', icon: 'layers', group: 'Tools', gicon: 'file', key: 'Ctrl+Shift+Y', run: regionsOpen});
    if (REG.line) E.push({label: 'Hide the region outline', icon: 'eyeoff', group: 'View', run: () => { REG.data = null; REG.pick = null; regionLine(); }});
    return E;
  };
  const world = MENUS.find(m => m[0] === 'World')[1];
  const at = world.findIndex(x => x.label === 'World map');
  world.splice(at + 1, 0, {label: 'Regions', key: 'Ctrl+Shift+Y', run: regionsOpen});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'y'){ e.preventDefault(); regionsOpen(); }
  });
  const keys = KEY_SHEET.find(g => g[0] === 'Everything else');
  if (keys) keys[1].splice(keys[1].length - 1, 0, ['Ctrl+Shift+Y', 'Regions']);
  // (a region's changes, or Undo, read the outline again)
  const _edits = showEdits;
  showEdits = (...a) => { const r = _edits(...a); REG.lists = {}; if (REG.map && MAP.on) regionsOf(MAP.world, true).then(mapDraw); if (REG.pick) setTimeout(() => regionPick(REG.pick).then(() => { if (MAP.on) mapDraw(); }), 60); return r; };
}
