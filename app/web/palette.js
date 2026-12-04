// ---------- Object Palette (the Creation Kit's Object Palette window, 4 Dec 2026; palettes.py keeps the files) ----------
// A named list of records to place by hand with some variety: rocks, plants, clutter. Each entry has its own ± turn,
// ± tilt, scale range, sink range and Lean with the slope; the ticked ones are in use. Ctrl+Alt+click in the Render
// Window places one of the ticked at random under the mouse (the CK's way), one Undo a click; the panel's Place button
// keeps clicks placing until Esc. Entries come from the Object Window (+, drag, or its right-click), several at once.
// Palettes are Skyforge's own files (palettes/<name>.json), not part of any plugin; every change is kept at once.
const PAL = {list: [], cur: null, sel: 0, on: false, info: new Map(), last: null};
const palBox = document.createElement('div');
palBox.className = 'pal';
panel('palette', 'Object Palette', 'palette', palBox, [['plus', 'Add the records marked in the Object Window', () => palAddPicked().catch(fail)]]);
{
  const st = document.createElement('style');
  st.textContent = `
.pal{display:flex;flex-direction:column;gap:7px;padding:8px;min-height:0}
.pal-top{display:flex;gap:5px;align-items:center}
.pal-top select{flex:1;min-width:0}
.pal-list{border:1px solid var(--line);border-radius:5px;min-height:90px;max-height:260px;overflow:auto;background:var(--bg)}
.pal-list.drop{border-color:var(--accent)}
.pal-row{display:flex;align-items:center;gap:6px;padding:3px 6px;cursor:pointer;border-bottom:1px solid var(--line)}
.pal-row:last-child{border-bottom:none}
.pal-row.on{background:var(--sel, rgba(200,160,80,.18))}
.pal-row span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pal-row .pal-miss{color:var(--bad, #d66)}
.pal-row button{padding:0 4px;height:20px}
.pal-empty{padding:10px;color:var(--muted);font-size:12px}
.pal-set{display:grid;grid-template-columns:104px 1fr;gap:5px 8px;align-items:center}
.pal-set label{color:var(--muted)}
.pal-set .pal-two{display:flex;gap:5px;align-items:center}
.pal-set .pal-two input{width:64px}
.pal-set input.pal-one{width:64px}
.pal-acts{display:flex;gap:6px;flex-wrap:wrap}
.pal-acts .on{border-color:var(--accent);color:var(--accent)}
`;
  document.head.appendChild(st);
}

async function palLoad(){
  const r = await get('/api/palettes');
  PAL.list = r.palettes || [];
  const want = localStorage.getItem('skyforge-palette');
  PAL.cur = PAL.list.find(p => p.name === want) || PAL.list[0] || null;
  palDraw();
}
function palCur(){ return PAL.cur; }
async function palKeep(){
  const p = PAL.cur; if (!p) return;
  const r = await send('/api/palette/save', {name: p.name, was: p.name, items: p.items});
  if (r && r.error) toast(r.error, 'warn');
}

function palDraw(){
  const p = PAL.cur;
  const names = PAL.list.map(x => `<option${x === p ? ' selected' : ''}>${esc(x.name)}</option>`).join('');
  palBox.innerHTML = `<div class="pal-top"><select class="pal-pick" title="Which palette">${names || '<option>(none yet)</option>'}</select>` +
    `<button class="pal-new" title="A new palette">New</button><button class="pal-more ib" title="Rename, copy or delete this palette">${icon('dots')}</button></div>` +
    '<div class="pal-list"></div><div class="pal-set"></div>' +
    `<div class="pal-acts"><button class="pal-place${PAL.on ? ' on' : ''}" title="Every click in the Render Window places one of the ticked (Esc stops). Ctrl+Alt+click places one any time.">${icon('plus')} Place</button>` +
    '<button class="pal-all" title="Give every entry the settings of the one shown">Same for all</button></div>' +
    '<p class="note">Ctrl+Alt+click in the view places one of the ticked at random.</p>';
  palBox.querySelector('.pal-pick').onchange = e => { PAL.cur = PAL.list.find(x => x.name === e.target.value) || null; PAL.sel = 0; localStorage.setItem('skyforge-palette', PAL.cur ? PAL.cur.name : ''); palDraw(); };
  palBox.querySelector('.pal-new').onclick = () => palNew().catch(fail);
  palBox.querySelector('.pal-more').onclick = e => palMenu(e);
  palBox.querySelector('.pal-place').onclick = () => palPlacing(!PAL.on);
  palBox.querySelector('.pal-all').onclick = () => palSameForAll().catch(fail);
  const list = palBox.querySelector('.pal-list');
  if (!p || !p.items.length){
    list.innerHTML = `<div class="pal-empty">${p ? 'Empty: mark records in the Object Window and click +, or drag them here.' : 'No palette yet: New makes one.'}</div>`;
  } else {
    if (PAL.sel >= p.items.length) PAL.sel = p.items.length - 1;
    p.items.forEach((it, i) => {
      const row = document.createElement('div');
      row.className = 'pal-row' + (i === PAL.sel ? ' on' : '');
      row.innerHTML = `<input type="checkbox"${it.on ? ' checked' : ''} title="In use: Ctrl+Alt+click picks among the ticked">` +
        `<span class="${it.missing ? 'pal-miss' : ''}" title="${esc(it.key)}${it.missing ? ': not in the files loaded now' : ''}">${esc(it.edid || it.key)}</span>` +
        `<button class="ib" title="Take it off the palette">${icon('x')}</button>`;
      row.querySelector('input').onchange = e => { it.on = e.target.checked; palKeep().catch(fail); };
      row.querySelector('button').onclick = e => { e.stopPropagation(); p.items.splice(i, 1); palKeep().catch(fail); palDraw(); };
      row.onclick = e => { if (e.target.tagName === 'INPUT') return; PAL.sel = i; palDraw(); };
      row.oncontextmenu = e => { e.preventDefault(); PAL.sel = i; palDraw(); cmShow(e, [
        {label: 'Place it', icon: 'plus', run: () => startPlace(it.key)},
        {label: 'Open the record', icon: 'file', run: () => showRecord(it.key)},
        {label: 'Only this one', icon: 'check', run: () => { p.items.forEach(x => { x.on = x === it; }); palKeep().catch(fail); palDraw(); }},
        {label: 'Take it off the palette', icon: 'x', run: () => { p.items.splice(i, 1); palKeep().catch(fail); palDraw(); }},
      ], {plain: true}); };
      list.appendChild(row);
    });
  }
  // (records dragged from the Object Window, one or several)
  list.ondragover = e => { if (p && e.dataTransfer.types.includes('text/x-folab')){ e.preventDefault(); list.classList.add('drop'); } };
  list.ondragleave = () => list.classList.remove('drop');
  list.ondrop = e => {
    list.classList.remove('drop');
    const many = e.dataTransfer.getData('text/x-folab-many'), one = e.dataTransfer.getData('text/x-folab');
    const keys = many ? JSON.parse(many) : one ? [one] : [];
    if (keys.length){ e.preventDefault(); palAdd(keys).catch(fail); }
  };
  palSettings();
}

function palSettings(){
  const box = palBox.querySelector('.pal-set'), p = PAL.cur, it = p && p.items[PAL.sel];
  if (!it){ box.innerHTML = ''; return; }
  const n = (k, v, tip) => `<input type="number" data-k="${k}" value="${v}" title="${tip}">`;
  box.innerHTML =
    `<label title="Turned at random round its up axis, up to this many degrees either way (180 = any way)">Turn ±°</label><div>${n('turn', it.turn, 'Degrees either way round the up axis')}</div>` +
    `<label title="Leaned at random, up to this many degrees either way">Tilt ±°</label><div>${n('tilt', it.tilt, 'Degrees either way, sideways and front to back')}</div>` +
    `<label title="Its size, at random between the two (1 = as made)">Scale</label><div class="pal-two">${n('s0', it.scale[0], 'Smallest')} to ${n('s1', it.scale[1], 'Largest')}</div>` +
    `<label title="How far into what it stands on, at random between the two (units; negative raises it)">Sink</label><div class="pal-two">${n('k0', it.sink[0], 'Least')} to ${n('k1', it.sink[1], 'Most')}</div>` +
    `<label title="Stands square to the ground or surface under it (the CK's Conform to slope)">Lean with slope</label><div><input type="checkbox" data-k="slope"${it.slope ? ' checked' : ''}></div>`;
  box.querySelectorAll('input[type=number]').forEach(inp => {
    inp.className = inp.closest('.pal-two') ? '' : 'pal-one';
    if (typeof stepper === 'function') stepper(inp, {step: /^s/.test(inp.dataset.k) ? 0.05 : /^k/.test(inp.dataset.k) ? 1 : 5, digits: 2});
  });
  box.onchange = e => {
    const k = e.target.dataset.k, v = e.target.type === 'checkbox' ? e.target.checked : parseFloat(e.target.value);
    if (k !== 'slope' && !isFinite(v)) return palSettings();
    if (k === 'turn') it.turn = Math.max(0, Math.min(180, v));
    else if (k === 'tilt') it.tilt = Math.max(0, Math.min(90, v));
    else if (k === 's0' || k === 's1') it.scale[k === 's0' ? 0 : 1] = Math.max(0.01, Math.min(10, v));
    else if (k === 'k0' || k === 'k1') it.sink[k === 'k0' ? 0 : 1] = Math.max(-1000, Math.min(1000, v));
    else if (k === 'slope') it.slope = v;
    it.scale.sort((a, b) => a - b); it.sink.sort((a, b) => a - b);
    palKeep().catch(fail);
  };
}

async function palNew(){
  const name = await askText('New palette', 'Name', 'Palette ' + (PAL.list.length + 1));
  if (!name) return;
  const r = await send('/api/palette/save', {name, items: []});
  if (r.error === 'exists') return toast('There\'s a palette called that already', 'warn');
  if (r.error) return toast(r.error, 'warn');
  localStorage.setItem('skyforge-palette', r.name);
  await palLoad();
}
function palMenu(e){
  const p = PAL.cur; if (!p) return;
  cmShow(e, [
    {label: 'Rename…', icon: 'record', run: async () => {
      const name = await askText('Rename the palette', 'Name', p.name);
      if (!name || name === p.name) return;
      const r = await send('/api/palette/save', {name, was: p.name, items: p.items});
      if (r.error === 'exists') return toast('There\'s a palette called that already', 'warn');
      if (r.error) return toast(r.error, 'warn');
      localStorage.setItem('skyforge-palette', r.name); await palLoad();
    }},
    {label: 'Copy…', icon: 'copy', run: async () => {
      const name = await askText('Copy the palette', 'Name of the copy', p.name + ' copy');
      if (!name) return;
      const r = await send('/api/palette/save', {name, items: p.items});
      if (r.error === 'exists') return toast('There\'s a palette called that already', 'warn');
      localStorage.setItem('skyforge-palette', r.name); await palLoad();
    }},
    {label: 'Delete…', icon: 'x', run: async () => {
      if (!await ask('Delete the palette "' + p.name + '"?', 'Its file goes to backups/palettes, so it can be brought back.', 'Delete')) return;
      await send('/api/palette/delete', {name: p.name});
      await palLoad();
    }},
  ], {plain: true});
}
async function palSameForAll(){
  const p = PAL.cur, it = p && p.items[PAL.sel];
  if (!it) return;
  for (const x of p.items) Object.assign(x, {turn: it.turn, tilt: it.tilt, scale: it.scale.slice(), sink: it.sink.slice(), slope: it.slope});
  await palKeep();
  toast('Every entry has ' + (it.edid || 'its') + '\'s settings');
}

// what a record needs for placing: its model and how far its lowest point sits under its origin
async function palInfo(key){
  if (PAL.info.has(key)) return PAL.info.get(key);
  const r = await get('/api/record?key=' + encodeURIComponent(key));
  const i = {key: r.key || key, edid: r.edid || key, placeable: !!r.placeable, model: r.model, type: r.type, lift: 0};
  if (i.placeable && i.model){ try { i.lift = await modelLift(i.model, {type: i.type}); } catch (e) { i.lift = 0; } }
  PAL.info.set(key, i);
  return i;
}
async function palAdd(keys){
  let p = PAL.cur;
  if (!p){
    const r = await send('/api/palette/save', {name: 'Palette 1', items: []});
    if (r.error && r.error !== 'exists') return toast(r.error, 'warn');
    localStorage.setItem('skyforge-palette', 'Palette 1'); await palLoad(); p = PAL.cur;
  }
  let added = 0, not = [];
  for (const k of keys){
    const i = await palInfo(k);
    if (!i.placeable){ not.push(i.edid); continue; }
    if (p.items.some(x => x.key === i.key)) continue;
    p.items.push({key: i.key, edid: i.edid, on: true, turn: 180, tilt: 0, scale: [1, 1], sink: [0, 0], slope: false});
    added++;
  }
  if (added){ PAL.sel = p.items.length - 1; await palKeep(); palDraw(); openPanel('palette'); }
  toast((added ? added + ' added to ' + p.name : 'Nothing new to add') + (not.length ? ' (' + not.slice(0, 3).join(', ') + (not.length > 3 ? '…' : '') + ' can\'t stand in the world)' : ''));
}
async function palAddPicked(){
  const on = $('obj-list') ? [...$('obj-list').querySelectorAll('tr.row.on')].map(tr => tr.dataset.key).filter(Boolean) : [];
  if (!on.length) return toast('Mark records in the Object Window first (Ctrl+click for several), then +');
  await palAdd(on);
}

// ---------- placing ----------
const palRnd = (a, b) => a + Math.random() * (b - a);
async function palPlaceAt(e){
  const p = PAL.cur, use = p ? p.items.filter(x => x.on && !x.missing) : [];
  if (!S.openCell){ toast('Open a place first: double-click it in the Cell View'); return; }
  if (!use.length) return toast(p ? 'Tick something on the Object Palette first' : 'Make a palette first: View › Object Palette (Shift+O)');
  const h = hitThing(e);
  if (!h) return toast('Click on something: the ground, a floor, a rock');
  const it = use[Math.floor(Math.random() * use.length)], info = await palInfo(it.key);
  if (!info.placeable) return toast((info.edid || it.key) + ' can\'t stand in the world');
  const s = Math.round(palRnd(it.scale[0], it.scale[1]) * 100) / 100;
  // turn: its own heading, then any tilt, then (Lean with slope) stood square to the face it's on
  const q = new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 0, 1), palRnd(-it.turn, it.turn) * Math.PI / 180);
  if (it.tilt){
    const t = new T.Euler(palRnd(-it.tilt, it.tilt) * Math.PI / 180, palRnd(-it.tilt, it.tilt) * Math.PI / 180, 0, 'XYZ');
    q.premultiply(new T.Quaternion().setFromEuler(t));
  }
  let n = h.normal ? h.normal.clone() : new T.Vector3(0, 0, 1);
  if (n.z < 0) n.negate();
  if (it.slope && n.z > 0.2) q.premultiply(new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 0, 1), n.normalize()));
  const eul = new T.Euler().setFromQuaternion(q, 'XYZ');
  // (its lowest point on the surface, as placing from the Object Window does, then sunk along its up)
  const up = new T.Vector3(0, 0, 1).applyQuaternion(q);
  const d = info.lift * s - palRnd(it.sink[0], it.sink[1]);
  const at = h.point.clone().addScaledVector(up, d);
  const pos = [at.x, at.y, at.z, -eul.x, -eul.y, -eul.z].map(v => Math.round(v * 10000) / 10000);
  const r = await send('/api/place', {label: 'Place ' + (info.edid || it.key), cell: S.openCell, items: [{base: info.key, p: pos, s}]});
  // (the new one is selected; the palette stays in front if it shares Record's tab strip, as if clicked there: frame.js)
  if (typeof FR_DOWN !== 'undefined') FR_DOWN = {el: palBox, t: performance.now(), pan: 'palette'};
  await refresh(r.keys);
}
function palPlacing(on){
  PAL.on = !!on;
  const b = palBox.querySelector('.pal-place'); if (b) b.classList.toggle('on', PAL.on);
  if (PAL.on) toast('Clicks in the view place from the Object Palette: Esc stops');
}

(() => {
  if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('palette')) && !DOCK.layout.float.palette &&
      !DOCK.layout.closed.includes('palette')) DOCK.layout.closed.push('palette');
  const openPal = () => { openPanel('palette'); if (!PAL.list.length) palLoad().catch(fail); };
  addEventListener('load', () => palLoad().catch(() => {}));
  // Ctrl+Alt+click in the Render Window (the CK's), or any click while Place is on: before world.js's own handling
  addEventListener('pointerdown', e => {
    if (e.button !== 0 || !W.ren || e.target !== W.ren.domElement) return;
    const ctrl = e.ctrlKey || e.metaKey;
    if (!(ctrl && e.altKey && !e.shiftKey) && !(PAL.on && !ctrl && !e.altKey && !e.shiftKey && !W.placing)) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    palPlaceAt(e).catch(fail);
  }, true);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.key === 'Escape' && PAL.on){ palPlacing(false); return; }
    if (e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey && (e.key || '').toLowerCase() === 'o'){ e.preventDefault(); e.stopPropagation(); openPal(); }
  }, true);
  const menu = name => (MENUS.find(m => m[0] === name) || [])[1];
  const view = menu('View');
  if (view) view.push({label: 'Object Palette', key: 'Shift+O', run: openPal});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Object Palette', icon: 'palette', group: 'View', key: 'Shift+O', run: openPal});
    return E;
  };
  // (the Object Window's right-click: the marked records, or this one)
  if (typeof recordEntries === 'function'){
    const _rec = recordEntries;
    recordEntries = function(key, edid){
      const out = _rec(key, edid);
      out.push({label: 'Add to Object Palette', icon: 'palette', run: () => {
        const on = $('obj-list') ? [...$('obj-list').querySelectorAll('tr.row.on')].map(tr => tr.dataset.key) : [];
        return palAdd(on.includes(key) ? on : [key]);
      }});
      return out;
    };
  }
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Selecting and moving');
  if (sheet) sheet[1].push(['Shift+O', 'Object Palette'], ['Ctrl+Alt+click', 'Place one of the palette\'s ticked, at random']);
})();
