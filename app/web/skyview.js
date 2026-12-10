// ---------- the Creation Kit's View gaps (3 Dec 2026, CK parity): Top and Isometric views, Sky, time of day, Bright
// light, Refresh ----------
// Sky (K): outside, the sky, sun, ambient light and fog of a weather the game can show there, at the hour chosen in
// Sky and time… (Shift+K). The weathers come from the region of the cell under the camera, else the world's climate,
// as the game picks them (sky.py, GET /api/sky); their colours are the game's own (WTHR NAM0, a colour for dawn, day,
// dusk and night, blended between the climate's sunrise and sunset). Off, the view is lit as it always was.
// Interiors keep their own light (as in the game and the CK). Bright light (J, the CK's A, which flies here): every
// place lit evenly from all round, to see what's dark. Top view (T, as the CK's) looks straight down, north up, on the
// selection or the whole place; Isometric view (Alt+T) from the south-west, 35° down. Refresh (Alt+F5; F5 stays Play
// here) reads every mesh and texture again, for a file changed on disk while Skyforge runs.
const SKYV = Object.assign({on: false, hour: 12, weather: null, bright: false},
  JSON.parse(localStorage.getItem('skyforge-sky') || '{}'), {data: null, asked: null, dome: null, sunDisc: null, first: null});
function skySave(){ const {on, hour, weather, bright} = SKYV; localStorage.setItem('skyforge-sky', JSON.stringify({on, hour, weather, bright})); }
const SKY_OUT_BG = 0xa9b8c6;           // (outside.js's plain sky, when the game's isn't drawn)

// ---------- colours by the hour ----------
// (keyframes: night until sunrise begins, dawn halfway through sunrise, day from its end to sunset's start, dusk
// halfway through sunset, night from its end: the game blends between them the same way)
function skyKeys(t){
  const [r0, r1, s0, s1] = t;
  return [[r0, 3], [(r0 + r1) / 2, 0], [r1, 1], [s0, 1], [(s0 + s1) / 2, 2], [s1, 3], [r0 + 24, 3]];
}
function skyMix(list, hour, t){
  if (!list) return null;
  const keys = skyKeys(t);
  let h = hour; if (h < keys[0][0]) h += 24;
  for (let i = 0; i < keys.length - 1; i++){
    const [a, ia] = keys[i], [b, ib] = keys[i + 1];
    if (h >= a && h <= b){
      const f = b > a ? (h - a) / (b - a) : 0;
      return new T.Color(list[ia]).lerp(new T.Color(list[ib]), f);
    }
  }
  return new T.Color(list[3]);
}
// (0 at full day, 1 at full night)
function skyNight(hour, t){
  const c = skyMix(['#000000', '#000000', '#000000', '#ffffff'], hour, t);
  return c ? c.r : 0;
}
function skyHour(h){ h = ((h % 24) + 24) % 24; const m = Math.round(h * 60); return String(Math.floor(m / 60) % 24).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0'); }

function skyWeather(){
  const d = SKYV.data;
  if (!d || !d.weathers.length) return null;
  return d.weathers.find(w => w.key === SKYV.weather) || d.weathers[0];
}

// ---------- the sky's dome: a ball round the camera, coloured from the horizon up ----------
function skyDome(){
  if (SKYV.dome) return SKYV.dome;
  const geo = new T.SphereGeometry(1, 48, 24);
  geo.setAttribute('color', new T.Float32BufferAttribute(new Float32Array(geo.attributes.position.count * 3), 3));
  const mat = new T.MeshBasicMaterial({vertexColors: true, side: T.BackSide, depthWrite: false, depthTest: false, fog: false});
  // (View › Wireframe draws every mesh as lines; never the sky)
  Object.defineProperty(mat, 'wireframe', {get: () => false, set: () => {}});
  const dome = new T.Mesh(geo, mat);
  dome.renderOrder = -1000; dome.frustumCulled = false; dome.userData.sky = true;
  dome.onBeforeRender = (r, s, cam) => { dome.position.copy(cam.position); dome.scale.setScalar(cam.far * 0.9); dome.updateMatrixWorld(true); };
  const sun = new T.Mesh(new T.SphereGeometry(0.03, 16, 8), new T.MeshBasicMaterial({color: 0xffffff, fog: false, depthTest: false, depthWrite: false}));
  Object.defineProperty(sun.material, 'wireframe', {get: () => false, set: () => {}});
  sun.renderOrder = -999; sun.frustumCulled = false;
  dome.add(sun);
  SKYV.sunDisc = sun;
  return SKYV.dome = dome;
}
function skyDomeColours(upper, lower, horizon){
  const d = skyDome(), pos = d.geometry.attributes.position, col = d.geometry.attributes.color, c = new T.Color();
  for (let i = 0; i < pos.count; i++){
    const z = pos.getZ(i);
    if (z >= 0) c.copy(horizon).lerp(upper, Math.min(1, Math.pow(z / 0.55, 0.7)));
    else c.copy(horizon).lerp(lower, Math.min(1, -z / 0.12));
    col.setXYZ(i, c.r, c.g, c.b);
  }
  col.needsUpdate = true;
}

// the sun's way across the sky: up in the east (+x) at sunrise, high in the south at noon, down in the west at sunset;
// at night the moons light from the same kind of arc
function skySunDir(hour, t){
  const [r0, , , s1] = t;
  let a;
  if (hour >= r0 && hour <= s1) a = (hour - r0) / (s1 - r0);
  else { const len = 24 - (s1 - r0); a = (((hour - s1) % 24) + 24) % 24 / len; }
  a *= Math.PI;
  return new T.Vector3(Math.cos(a), -0.4 * Math.sin(a), Math.max(0.08, Math.sin(a))).normalize();
}

// ---------- lighting: the original's intensities, then the sky's or Bright light's colours over them ----------
// (the view's light colours are otherwise Cell properties' (cellprops.js cpLook: an interior's own lighting tints
// them; white outside): only the sky and Bright light change them here, and they're given back to cpLook after)
const SKY_DEF = {ground: 0x3a3428};
function skyApply(){
  if (!W.scene || !W.hemi) return;
  const out = W.outdoors && OUT.world;
  const w = out && SKYV.on ? skyWeather() : null;
  const tinted = !!w || SKYV.bright;
  if (SKYV.tinted && !tinted){
    SKYV.tinted = false;
    W.hemi.groundColor.set(SKY_DEF.ground); W.sun.position.set(0.4, -0.6, 1);
    if (typeof cpLook === 'function') cpLook();
    else { W.hemi.color.set(0xffffff); W.sun.color.set(0xffffff); }
  }
  SKYV.tinted = tinted;
  if (!w) { if (W.cellLook && W.gameLight && !W.outdoors) W.sun.position.copy(W.cellLook.dir); else W.sun.position.set(0.4, -0.6, 1); }
  if (SKYV.dome) SKYV.dome.visible = false;
  if (w){
    const t = SKYV.data.times, h = SKYV.hour, C = w.colours;
    const amb = skyMix(C.ambient, h, t), sunl = skyMix(C.sunlight, h, t);
    if (amb){ W.hemi.color.copy(amb); W.hemi.groundColor.copy(amb).multiplyScalar(0.45); }
    if (sunl) W.sun.color.copy(sunl);
    const dir = skySunDir(h, t);
    W.sun.position.copy(dir);
    const night = skyNight(h, t);
    W.hemi.intensity = 0.75 + 0.15 * (1 - night); W.sun.intensity = 0.95 - 0.45 * night;
    const dome = skyDome();
    if (!dome.parent) W.scene.add(dome);
    const up = skyMix(C.upper, h, t), lo = skyMix(C.lower || C.horizon, h, t), hz = skyMix(C.horizon || C.upper, h, t);
    if (up && hz) skyDomeColours(up, lo || hz, hz);
    dome.visible = true;
    const sc = skyMix(C.sun, h, t);
    SKYV.sunDisc.position.copy(dir).multiplyScalar(0.97);
    SKYV.sunDisc.material.color.copy(sc || new T.Color(1, 1, 1)).lerp(new T.Color(1, 1, 0.92), 0.5);
    SKYV.sunDisc.visible = night < 0.5 && dir.z > 0.1;
    // (the fog: the weather's far fog colour; its distances where they're nearer than the view's own reach)
    const fc = skyMix(C.fogfar || C.fognear, h, t);
    const fog = W.scene.fog || (typeof VT !== 'undefined' && VT._fog);
    if (fog && fc){
      fog.color.copy(fc);
      const f = w.fog, near0 = outFogNear(), far0 = outReach();     // (far land: outside.js)
      if (f){
        const fn = f.day[0] + (f.night[0] - f.day[0]) * night, ff = f.day[1] + (f.night[1] - f.day[1]) * night;
        fog.far = ff > 100 ? Math.min(far0, ff) : far0;
        fog.near = Math.max(0, Math.min(fog.far * 0.9, fn > 0 ? fn : near0));
      }
    }
    W.scene.background = fc || new T.Color(SKY_OUT_BG);
    for (const m of W.glowMats || []) m.emissiveIntensity = 0.35 + 0.5 * night;
  } else if (out){
    const fog = W.scene.fog || (typeof VT !== 'undefined' && VT._fog);
    if (fog){ fog.color.set(SKY_OUT_BG); fog.near = outFogNear(); fog.far = outReach(); }
    W.scene.background = new T.Color(SKY_OUT_BG);
    for (const m of W.glowMats || []) m.emissiveIntensity = W.glowLevel || 0.35;
  }
  if (SKYV.bright){
    W.hemi.color.set(0xffffff); W.hemi.groundColor.set(0xd8d8d8); W.hemi.intensity = 1.05;
    W.sun.color.set(0xffffff); W.sun.intensity = 0.3; W.lamp.intensity = 0;
  }
  skyPanelDraw();
}
{
  const _assign = assignLights;
  assignLights = function(){ const r = _assign.apply(this, arguments); skyApply(); return r; };
  // (Cell properties sets the light colours for the place: the sky or Bright light goes back over them)
  if (typeof cpLook === 'function'){
    const _cp = cpLook;
    cpLook = async function(){ const r = await _cp.apply(this, arguments); if (SKYV.tinted){ SKYV.tinted = false; skyApply(); } return r; };
  }
}

// the weathers where the camera is: asked again when it moves into a cell of another region
async function skyFetch(force){
  if (!W.outdoors || !OUT.world || !W.cam) return;
  const [cx, cy] = camCell();
  const k = OUT.world + '|' + cx + ',' + cy + '|' + (SKYV.first || '');
  if (k === SKYV.asked && !force) return;
  SKYV.asked = k;
  let d;
  // (first: the Weather window's weather, shown whether or not it can come up here)
  try { d = await get(`/api/sky?world=${encodeURIComponent(OUT.world)}&x=${cx}&y=${cy}` + (SKYV.first ? '&first=' + encodeURIComponent(SKYV.first) : '')); } catch (e){ return; }
  if (SKYV.asked !== k) return;
  const was = SKYV.data && JSON.stringify(SKYV.data.weathers);
  SKYV.data = d;
  if (was !== JSON.stringify(d.weathers) || force) skyApply();
}
setInterval(() => { if (SKYV.on || DOCK.panels.sky && !DOCK.layout.closed.includes('sky')) skyFetch(); }, 1000);

function skyToggle(on){
  SKYV.on = on === undefined ? !SKYV.on : !!on; skySave();
  if (SKYV.on) skyFetch(true);
  skyApply();
  if (!W.outdoors) toast(SKYV.on ? 'Sky on: it shows outside (inside, the place keeps its own light)' : 'Sky off');
  else toast(SKYV.on ? 'Sky on' : 'Sky off');
}
function brightToggle(){
  SKYV.bright = !SKYV.bright; skySave();
  assignLights();
  toast(SKYV.bright ? 'Bright light: lit evenly all round' : 'Bright light off');
}
function skySetHour(h){ SKYV.hour = Math.max(0, Math.min(24, h)); skySave(); if (!SKYV.on) SKYV.on = true; skyFetch(); skyApply(); }

// ---------- the Sky and time panel ----------
const skyBox = document.createElement('div');
skyBox.className = 'sky-pane';
panel('sky', 'Sky and time', 'sun', skyBox);
function skyPanelDraw(){
  if (!skyBox.isConnected) return;
  const d = SKYV.data, w = skyWeather(), out = W.outdoors && OUT.world;
  const sig = JSON.stringify([SKYV.on, SKYV.bright, out, d && d.weathers.map(x => x.key), w && w.key, d && d.from && d.from.key]);
  if (skyBox.dataset.sig !== sig){
    skyBox.dataset.sig = sig;
    skyBox.innerHTML =
      `<label class="sky-row"><input type="checkbox" data-sky="on"${SKYV.on ? ' checked' : ''}> Sky <span class="kbd">K</span></label>` +
      `<label class="sky-row"><input type="checkbox" data-sky="bright"${SKYV.bright ? ' checked' : ''}> Bright light <span class="kbd">J</span></label>` +
      `<div class="sky-row sky-time"><span class="sky-lab">Time</span><input type="range" min="0" max="24" step="0.25" data-sky="hour">` +
      `<b class="sky-h"></b></div>` +
      `<div class="sky-row"><span class="sky-lab">Weather</span><select data-sky="weather"${d && d.weathers.length ? '' : ' disabled'}>` +
      (d && d.weathers.length ? d.weathers.map(x => `<option value="${esc(x.key)}"${w && x.key === w.key ? ' selected' : ''}>${esc(x.edid)}${x.chance !== null ? ' · ' + x.chance + '%' : ''}${x.kind ? ' · ' + x.kind : ''}</option>`).join('')
        : '<option>' + (out ? 'Reading…' : 'Outside only') + '</option>') + `</select></div>` +
      `<div class="sky-note"></div>` +
      `<button class="sky-wx" title="Change this weather, with its sky shown.">${icon('sun')}Edit this weather…</button>`;
    skyBox.querySelector('[data-sky=on]').onchange = e => skyToggle(e.target.checked);
    skyBox.querySelector('[data-sky=bright]').onchange = () => brightToggle();
    const r = skyBox.querySelector('[data-sky=hour]');
    r.oninput = () => skySetHour(+r.value);
    skyBox.querySelector('.sky-wx').onclick = () => { const x = skyWeather(); if (typeof weatherOpen === 'function') weatherOpen(x ? x.key : null); };
    skyBox.querySelector('[data-sky=weather]').onchange = e => { SKYV.weather = e.target.value; skySave(); if (!SKYV.on) SKYV.on = true; skyApply(); };
  }
  const r = skyBox.querySelector('[data-sky=hour]');
  if (document.activeElement !== r) r.value = SKYV.hour;
  skyBox.querySelector('.sky-h').textContent = skyHour(SKYV.hour);
  const t = d ? d.times : null;
  skyBox.querySelector('.sky-note').textContent = !out ? 'Inside: the place keeps its own light; Bright light works everywhere.'
    : d && d.no_sky ? 'This worldspace is set to have no sky in the game.'
    : d && d.from ? `From ${d.from.kind === 'region' ? 'the region' : 'the climate'} ${d.from.edid}; sunrise ${skyHour(t[0])}–${skyHour(t[1])}, sunset ${skyHour(t[2])}–${skyHour(t[3])}.` : '';
}
function skyOpen(){ openPanel('sky'); skyFetch(true); skyPanelDraw(); }

// ---------- Top and Isometric views ----------
// (what to look at: the selection; else, inside, the whole place; else the spot in the middle of the view)
function viewTarget(){
  const box = new T.Box3();
  if (W.sel.length){ for (const g of W.sel){ g.updateMatrixWorld(true); box.expandByObject(g); } }
  else if (!W.outdoors && W.group){
    for (const g of W.group.children) if (g.visible && !g.userData.thing.marker){ g.updateMatrixWorld(true); box.expandByObject(g); }
  }
  if (!box.isEmpty()){
    const s = box.getBoundingSphere(new T.Sphere());
    return {c: s.center, r: Math.max(300, s.radius)};
  }
  const rect = W.ren.domElement.getBoundingClientRect();
  const h = hitThing({clientX: rect.left + rect.width / 2, clientY: rect.top + rect.height / 2});
  const c = h && h.point.distanceTo(W.cam.position) < 12000 ? h.point : W.cam.position.clone().addScaledVector(dir(), 1200);
  return {c, r: 1500};
}
function viewFrom(yaw, pitch, what){
  if (!W.cam) return;
  const {c, r} = viewTarget();
  W.yaw = yaw; W.pitch = pitch;
  const d = dir();
  const dist = Math.min(W.cam.far * 0.6, r / Math.sin(T.MathUtils.degToRad(W.cam.fov / 2)) * 1.05);
  W.cam.position.copy(c).addScaledVector(d, -dist);
  look();
  toast(what);
}
function viewTop(){ viewFrom(Math.PI / 2, -1.5697, 'Top view: north is up'); }
function viewIso(){ viewFrom(Math.PI / 4, -0.6155, 'Isometric view: from the south-west'); }
function viewFront(){ viewFrom(Math.PI / 2, 0, 'Front view: from the south, looking north'); }
function viewLeft(){ viewFrom(0, 0, 'Left view: from the west, looking east'); }
// (the CK's Cycle camera view: top, front, left, isometric in turn, on the selection or the place)
const VIEW_CYCLE = [viewTop, viewFront, viewLeft, viewIso];
let viewCycleAt = -1;
function viewCycle(){ viewCycleAt = (viewCycleAt + 1) % VIEW_CYCLE.length; VIEW_CYCLE[viewCycleAt](); }

// ---------- Refresh ----------
async function viewRefresh(){
  if (!S.openCell){ toast('Nothing open to refresh'); return; }
  {
    const r = await post('/api/view/refresh', {});
    if (r.error){ fail(r.error); return; }
    W.fresh = Date.now().toString(36);
    W.models = {}; W.tex = {}; W.mats = {}; W.glowMats = [];
    for (const k of Object.keys(ACTOR_Q)) delete ACTOR_Q[k];
    for (const k of Object.keys(TREE_STANDIN)) delete TREE_STANDIN[k];
    for (const k of Object.keys(LAND_MATS)) delete LAND_MATS[k];
    const view = {p: W.cam.position.toArray(), yaw: W.yaw, pitch: W.pitch};
    const keys = W.sel.map(g => g.userData.thing.key);
    await openCellView(S.openCell, {back: false, view, select: keys[0]});
  }
  toast('Read again from the files');
}

// ---------- menus, keys, right-click ----------
{
  const view = MENUS.find(m => m[0] === 'View')[1];
  view.push({label: 'Top view', key: 'T', run: viewTop},
            {label: 'Isometric view', key: 'Alt+T', run: viewIso},
            {label: 'Front view', run: viewFront}, {label: 'Left view', run: viewLeft},
            {label: 'Cycle camera view', key: 'Alt+Shift+T', run: viewCycle},
            {label: 'Sky', key: 'K', checked: () => SKYV.on, run: () => skyToggle()},
            {label: 'Sky and time…', key: 'Shift+K', run: skyOpen},
            {label: 'Bright light', key: 'J', checked: () => SKYV.bright, run: brightToggle},
            {label: 'Refresh', key: 'Alt+F5', run: viewRefresh});
  addEventListener('keydown', e => {
    if (typing(e) || e.ctrlKey || e.metaKey || document.querySelector('.dlg-back') || (typeof CM !== 'undefined' && CM.el)) return;
    if (typeof GRB !== 'undefined' && GRB.on) return;
    // (something in hand or being moved: T is Snapping's "turn to the surface" then (the audit's M5))
    if (W.placing || W.dragging || (typeof snMoving === 'function' && snMoving())) return;
    const k = (e.key || '').toLowerCase();
    if (e.key === 'F5' && e.altKey){ e.preventDefault(); e.stopImmediatePropagation(); viewRefresh(); return; }
    if (k === 't' && e.altKey && !e.shiftKey){ e.preventDefault(); viewIso(); return; }
    if (k === 't' && e.altKey && e.shiftKey){ e.preventDefault(); viewCycle(); return; }
    if (e.altKey) return;
    if (k === 't' && !e.shiftKey){ e.preventDefault(); viewTop(); }
    else if (k === 'k'){ e.preventDefault(); e.shiftKey ? skyOpen() : skyToggle(); }
    else if (k === 'j' && !e.shiftKey){ e.preventDefault(); brightToggle(); }
  }, true);
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Top view', icon: 'map', group: 'View', key: 'T', run: viewTop},
           {label: 'Isometric view', icon: 'cube', group: 'View', key: 'Alt+T', run: viewIso},
           {label: 'Cycle camera view', icon: 'refresh', group: 'View', key: 'Alt+Shift+T', run: viewCycle},
           {label: 'Sky', icon: 'sun', group: 'View', key: 'K', checked: SKYV.on, run: () => skyToggle()},
           {label: 'Sky and time…', icon: 'sun', group: 'View', key: 'Shift+K', run: skyOpen},
           {label: 'Bright light', icon: 'sun', group: 'View', key: 'J', checked: SKYV.bright, run: brightToggle},
           {label: 'Refresh', icon: 'refresh', group: 'View', key: 'Alt+F5', run: viewRefresh});
    return E;
  };
  // (another place: the sky of the new one)
  const _open = openCellView;
  openCellView = async function(){ const r = await _open.apply(this, arguments); SKYV.asked = null; if (SKYV.on) skyFetch(true); skyApply(); return r; };
}
