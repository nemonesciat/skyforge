// ---------- Weather (World › Weather…; 10 Dec 2026, a tester's ask and the owner's: weathers edited as their own thing,
// with the sky to see them by, not only through the Object Window) ----------
// A window of its own: pick a weather (or make a copy of one), see its sky through the day as a strip (upper sky over
// the horizon, from the weather's own colours: works inside too), show it in the Render Window at any hour (outside:
// the sky, sun, ambient light and fog are the weather's, unsaved changes included, sky.py reads them), and change it
// tab by tab with the Record panel's own field editors (one Undo a change). Used in: the climates and weather regions
// that can bring it, with their chances; a click opens one in the Record panel to add or change its weathers.
const WX = {key: localStorage.getItem('skyforge-weather') || '', rec: null, list: null, tab: 'sky', uses: null};
const WX_TABS = [
  ['sky', 'Sky colours', ['NAM0']],
  ['light', 'Light', ['DALC', 'IMSP', 'HNAM', 'DATA.glare', 'DATA.sundamage']],
  ['fog', 'Fog', ['FNAM']],
  ['weather', 'Wind and rain', ['DATA.flags', 'DATA.wind', 'DATA.winddir', 'DATA.windrange', 'DATA.trans', 'MNAM', 'NNAM',
    'DATA.precipin', 'DATA.precipout', 'DATA.thunderin', 'DATA.thunderout', 'DATA.thunderfreq', 'DATA.lightning',
    'DATA.vfxin', 'DATA.vfxout', 'SNAM']],
  ['clouds', 'Clouds', null],
  ['uses', 'Used in', null],
];
// (NAM0 rows the strip draws: upper sky, horizon, sun)
const WX_ROWS = {upper: 0, sun: 5, horizon: 8};

const wxBox = document.createElement('div');
wxBox.className = 'wx-pane';
panel('weather', 'Weather', 'sun', wxBox);

async function wxList(){
  if (WX.list) return WX.list;
  const d = await get('/api/records?type=WTHR&limit=5000').catch(() => null);
  return WX.list = d ? d.records : [];
}

async function weatherOpen(key){
  openPanel('weather');
  if (key) WX.key = key;
  else if (!WX.key){ const w = typeof skyWeather === 'function' && skyWeather(); if (w) WX.key = w.key; }
  WX.list = null;
  await wxDraw();
}

async function wxLoad(){
  const list = await wxList();
  if (!WX.key || !list.find(r => r.key === WX.key)) WX.key = (list.find(r => r.edid === 'SkyrimClear') || list[0] || {}).key || '';
  localStorage.setItem('skyforge-weather', WX.key);
  WX.rec = WX.key ? await get('/api/record?key=' + encodeURIComponent(WX.key)).catch(() => null) : null;
  WX.uses = null;
}

async function wxDraw(){
  if (!wxBox.isConnected) return;
  wxBox.innerHTML = '<div class="empty-note">Reading the weathers…</div>';
  await wxLoad();
  const list = WX.list || [];
  const r = WX.rec;
  const name = r ? (r.edid || r.key) : '';
  wxBox.innerHTML =
    `<div class="wx-top"><input class="wx-pick" list="wx-names" value="${esc(name)}" placeholder="Weather…" title="Type to find a weather; Enter opens it.">` +
    `<datalist id="wx-names">${list.map(x => `<option value="${esc(x.edid)}">`).join('')}</datalist>` +
    `<button class="wx-new" title="Make a copy of this weather to change as your own.">${icon('plus')}Copy</button></div>` +
    `<canvas class="wx-strip" height="44" title="The sky through the day: upper sky above the horizon. Click to set the hour."></canvas>` +
    `<div class="wx-row"><label title="Show this weather's sky, light and fog in the Render Window (outside)."><input type="checkbox" class="wx-show"${SKYV.on && SKYV.first === WX.key ? ' checked' : ''}> Show it</label>` +
    `<input type="range" class="wx-hour" min="0" max="24" step="0.25" value="${SKYV.hour}" title="Time of day"><b class="wx-h">${skyHour(SKYV.hour)}</b></div>` +
    `<div class="wx-note"></div>` +
    `<div class="wx-tabs">${WX_TABS.map(t => `<button data-t="${t[0]}"${t[0] === WX.tab ? ' class="on"' : ''}>${t[1]}</button>`).join('')}</div>` +
    `<div class="wx-body"></div>`;
  const pick = wxBox.querySelector('.wx-pick');
  const go = () => {
    const v = pick.value.trim().toLowerCase();
    const hit = list.find(x => x.edid.toLowerCase() === v) || list.find(x => x.edid.toLowerCase().includes(v));
    if (hit && hit.key !== WX.key){ WX.key = hit.key; if (SKYV.first) SKYV.first = hit.key; wxDraw(); wxPreview(); }
  };
  pick.onchange = go;
  pick.onkeydown = e => { if (e.key === 'Enter'){ e.preventDefault(); go(); } };
  wxBox.querySelector('.wx-new').onclick = wxCopy;
  wxBox.querySelector('.wx-show').onchange = e => wxShow(e.target.checked);
  const hr = wxBox.querySelector('.wx-hour');
  hr.oninput = () => { SKYV.hour = +hr.value; skySave(); wxBox.querySelector('.wx-h').textContent = skyHour(SKYV.hour); wxStrip(); if (SKYV.on) skyApply(); };
  wxBox.querySelector('.wx-strip').onclick = e => {
    const c = e.currentTarget, rect = c.getBoundingClientRect();
    SKYV.hour = Math.round((e.clientX - rect.left) / rect.width * 96) / 4; skySave();
    hr.value = SKYV.hour; wxBox.querySelector('.wx-h').textContent = skyHour(SKYV.hour);
    wxStrip(); if (SKYV.on) skyApply();
  };
  for (const b of wxBox.querySelectorAll('.wx-tabs button')) b.onclick = () => { WX.tab = b.dataset.t; wxDraw(); };
  wxNote();
  wxStrip();
  wxTab();
}

function wxNote(){
  const n = wxBox.querySelector('.wx-note');
  if (!n) return;
  n.textContent = !(W.outdoors && OUT.world) ? 'Open a place outside to see it in the Render Window.'
    : SKYV.on && SKYV.first === WX.key ? 'Shown in the Render Window, with your unsaved changes.' : '';
}

function wxTab(){
  const box = wxBox.querySelector('.wx-body'), r = WX.rec;
  if (!box) return;
  box.innerHTML = '';
  if (!r || !r.plain){ box.innerHTML = '<div class="empty-note">No weather to show.</div>'; return; }
  const tab = WX_TABS.find(t => t[0] === WX.tab) || WX_TABS[0];
  if (tab[0] === 'uses') return wxUses(box);
  const only = tab[0] === 'clouds' ? r.plain.filter(f => /^[0-9:;<=>?@A-O]0TX$/.test(f.path) || ['MODL', 'TNAM'].includes(f.path)).map(f => f.path) : tab[2];
  const part = document.createElement('div');
  box.appendChild(part);
  recordPlain(part, Object.assign(r, {only, bare: true}));
  if (tab[0] === 'clouds') box.insertAdjacentHTML('beforeend', '<p class="note">Cloud layers are texture paths; the Render Window draws the sky\'s colours, not its clouds.</p>');
  if (tab[0] === 'weather') box.insertAdjacentHTML('beforeend', '<p class="note">Rain, snow and wind show in the game; the Render Window shows the sky, light and fog.</p>');
}

async function wxUses(box){
  box.innerHTML = '<div class="empty-note">Looking…</div>';
  const d = await get('/api/weather/uses?key=' + encodeURIComponent(WX.key)).catch(e => ({error: String(e)}));
  if (d.error){ box.innerHTML = `<div class="empty-note">${esc(d.error)}</div>`; return; }
  const u = d.uses || [];
  box.innerHTML = (u.length ? u.map(x => `<div class="wx-use" data-k="${esc(x.key)}" title="Open it in the Record panel to change its weathers.">` +
      `${icon(x.kind === 'region' ? 'map' : 'sun')}<span>${esc(x.edid)}</span><i>${x.kind === 'region' ? 'region' : 'climate'} · ${x.chance}%</i></div>`).join('')
    : '<div class="empty-note">No climate or region brings this weather yet.</div>') +
    '<p class="note">To use a weather, add it to a climate\'s Weathers (or a region\'s) with a chance.</p>';
  for (const el of box.querySelectorAll('.wx-use')) el.onclick = () => { openPanel('record'); showRecord(el.dataset.k); };
}

// the sky through the day, from the weather's own colours (as the view blends them)
function wxStrip(){
  const c = wxBox.querySelector('.wx-strip'), r = WX.rec;
  if (!c || !r || !r.plain) return;
  const nam0 = (r.plain.find(f => f.path === 'NAM0') || {}).value;
  const w = c.width = Math.max(200, Math.round(c.getBoundingClientRect().width || 280)), h = c.height;
  const g = c.getContext('2d');
  g.clearRect(0, 0, w, h);
  if (!Array.isArray(nam0)) return;
  const t = (SKYV.data && SKYV.data.times) || [5.5, 10, 16, 20.5];
  const row = k => nam0[WX_ROWS[k]];
  for (let x = 0; x < w; x++){
    const hour = x / w * 24;
    const up = skyMix(row('upper'), hour, t), hz = skyMix(row('horizon') || row('upper'), hour, t);
    const grad = g.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, '#' + up.getHexString()); grad.addColorStop(1, '#' + hz.getHexString());
    g.fillStyle = grad; g.fillRect(x, 0, 1, h);
  }
  g.fillStyle = 'rgba(255,255,255,0.55)';
  for (const k of [6, 12, 18]) g.fillRect(Math.round(k / 24 * w), h - 6, 1, 6);
  const at = Math.round(SKYV.hour / 24 * w);
  g.fillStyle = '#ffdc78'; g.fillRect(at - 1, 0, 2, h);
}

async function wxCopy(){
  const r = WX.rec;
  if (!r) return;
  const edid = await askText('Copy ' + (r.edid || r.key), 'Editor ID of the new weather', (r.edid || 'Weather') + 'Copy');
  if (!edid) return;
  if (!/^[A-Za-z0-9_]{1,200}$/.test(edid)) return fail('An editor ID is letters, digits and _ only.');
  const made = await post('/api/record/new', {from: r.key, set: {EDID: edid}});
  if (made.error) return fail(made.error);
  showEdits(made.edits);
  WX.key = made.key; WX.list = null;
  if (SKYV.first) SKYV.first = made.key;
  await wxDraw();
  wxPreview();
  toast('Copied: add it to a climate or region to use it');
}

function wxShow(on){
  SKYV.first = on ? WX.key : null;
  if (on){ SKYV.weather = WX.key; SKYV.on = true; skySave(); }
  wxPreview();
  wxNote();
}
// (the sky asked again: this weather first, with the latest changes)
function wxPreview(){ if (SKYV.on && typeof skyFetch === 'function'){ if (SKYV.first) SKYV.weather = SKYV.first; skyFetch(true); } }

{
  // (a change in the window: the strip and the view's sky follow it)
  const _show = showEdits;
  showEdits = function(){
    const r = _show.apply(this, arguments);
    if (wxBox.isConnected && WX.rec){ wxStrip(); wxPreview(); }
    return r;
  };
  // (Undo / Redo: the record read again)
  if (typeof undoRedo === 'function'){
    const _ur = undoRedo;
    undoRedo = async function(){
      const r = await _ur.apply(this, arguments);
      if (wxBox.isConnected && WX.key){ WX.rec = await get('/api/record?key=' + encodeURIComponent(WX.key)).catch(() => null); WX.list = null; wxStrip(); wxTab(); wxPreview(); }
      return r;
    };
  }
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Weather…', run: () => weatherOpen()});
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Weather…', icon: 'sun', group: 'View', run: () => weatherOpen()});
    return E;
  };
  // (the Record panel on a weather: a way into this window)
  const _sr = showRecord;
  showRecord = async function(key){
    const r = await _sr.apply(this, arguments);
    const body = $('rec-body'), badge = body && body.querySelector('.rc-head .badge');
    if (badge && badge.textContent === 'WTHR' && !body.querySelector('.wx-open')){
      const b = document.createElement('button');
      b.className = 'wx-open'; b.innerHTML = icon('sun') + 'Open in the Weather window';
      b.title = 'Edit this weather with its sky shown.';
      b.onclick = () => weatherOpen(key);
      body.querySelector('.rc-head').after(b);
    }
    return r;
  };
}
