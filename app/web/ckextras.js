// The last of the Creation Kit's Render Window hotkeys (CK parity, 4 Dec 2026; the CK's list is CreationKit.exe's
// HKFunc_ names): Show only the selection (ToggleSelectionCulling: everything else hidden until it's off; Alt+I), Texture
// use (OpenTextureUseDialog: the textures the open place draws, how many things and triangles each, a row selects its
// users; Alt+U), Scene graph (ShowSceneGraph: the selected thing's model block by block, GET /api/model/graph) and the
// navmesh's flood fills (DropVerticesOrFloodFill / InverseFloodFill: the triangles joined to the picked ones, or all the
// rest, selected).
const SOLO = {keys: null};

function soloToggle(){
  if (SOLO.keys){ SOLO.keys = null; restyle(); return toast('Everything shown again', 'ok', 1500); }
  const keys = (W.sel || []).map(g => g.userData.thing && g.userData.thing.key).filter(Boolean);
  if (!keys.length) return toast('Select what to keep in view first');
  SOLO.keys = new Set(keys);
  SOLO.at = soloPlace();
  restyle();
  toast('Only the selection shown (Alt+I again shows everything)', 'ok', 2500);
}
{
  const _visible = thingVisible;
  // (another place: everything shown again; kept on, the next place came up empty, its things not in the set. Outside
  // the place is the worldspace: the open cell changes as the camera moves)
  thingVisible = function(t){
    if (SOLO.keys && SOLO.at !== soloPlace()) SOLO.keys = null;
    return _visible(t) && (!SOLO.keys || SOLO.keys.has(t.key));
  };
}
function soloPlace(){ return (typeof OUT !== 'undefined' && OUT.world) || S.openCell || null; }

// ---------- Texture use ----------
function textureUse(){
  const by = new Map();
  for (const [key, g] of W.byKey){
    if (!g.visible) continue;
    g.traverse(o => {
      if (!o.isMesh || !o.material) return;
      for (const m of [].concat(o.material)){
        const tex = m.userData && m.userData.tex;
        if (!tex) continue;
        if (!by.has(tex)) by.set(tex, {tex, keys: new Set(), tris: 0, w: 0, h: 0});
        const e = by.get(tex);
        e.keys.add(key);
        const idx = o.geometry && o.geometry.index;
        e.tris += idx ? idx.count / 3 : 0;
        const img = m.map && m.map.image;
        if (img && img.width) { e.w = img.width; e.h = img.height; }
      }
    });
  }
  const rows = [...by.values()].sort((a, b) => b.keys.size - a.keys.size || b.tris - a.tris);
  if (!rows.length) return toast('Open a place first');
  const box = document.createElement('div');
  box.innerHTML = `<p class="note">${rows.length} textures drawn here. Click one to select the things that use it. ` +
    `Sizes are as drawn here (Skyforge shows big textures at most 512 across).</p>` +
    `<div class="list tu-list"><table><tr><th>Texture</th><th>Things</th><th>Triangles</th><th>Size</th></tr>` +
    rows.map((e, i) => `<tr class="row" data-i="${i}" title="${esc(e.tex)}"><td class="mono">${esc(e.tex.replace(/^textures[\\/]/i, ''))}</td>` +
      `<td>${e.keys.size}</td><td>${Math.round(e.tris).toLocaleString()}</td><td>${e.w ? e.w + '×' + e.h : ''}</td></tr>`).join('') + '</table></div>';
  for (const tr of box.querySelectorAll('tr.row')) tr.onclick = () => {
    select([...rows[+tr.dataset.i].keys]);
    box.querySelectorAll('tr.row').forEach(x => x.classList.toggle('on', x === tr));
  };
  dialog({title: 'Texture use', body: box, width: 640, buttons: [['Close', null, true]]});
}

// ---------- Scene graph ----------
async function sceneGraph(key){
  const g = key ? W.byKey.get(key) : (W.sel || [])[0];
  const t = g && g.userData.thing;
  if (!t) return toast('Select a thing first');
  if (!t.model) return toast('It has no model of its own');
  let r;
  try { r = await get('/api/model/graph?path=' + encodeURIComponent(t.model)); } catch (e) { return; }
  const lines = [];
  const walk = (n, d) => {
    lines.push(`<div class="sg-r${n.hidden ? ' sg-h' : ''}" style="padding-left:${d * 14}px" title="Block ${n.i}${n.hidden ? ' (hidden)' : ''}">` +
      `<b>${esc(n.type)}</b>${n.name ? ' <span class="mono">' + esc(n.name) + '</span>' : ''}${n.note ? ' <em>' + esc(n.note) + '</em>' : ''}</div>`);
    for (const k of n.kids || []) walk(k, d + 1);
  };
  if (r.root) walk(r.root, 0);
  const box = document.createElement('div');
  box.innerHTML = `<p class="note mono">${esc(r.path)} · ${r.blocks} blocks</p><div class="list sg-list">${lines.join('')}</div>`;
  dialog({title: 'Scene graph', body: box, width: 640, buttons: [['Close', null, true]]});
}

// ---------- Create multibound reference ----------
// (the CK's CreateMultiboundReference. In Skyrim a multibound is a room bound (RoomMarker 00001F with XMBO, as all 3,561
// of Skyrim.esm's rooms carry) that things point at with XMBR: 137 of the game's XMBR targets, every one a room. So:
// a room bound placed round the selection's drawn box (a little room to spare) and the selection pointed at it, as
// one Undo)
async function makeMultibound(){
  const gs = (W.sel || []).filter(g => g.userData.thing && !g.userData.thing.prim);
  if (!gs.length) return toast('Select the things to put in a multibound first');
  if (!S.openCell) return toast('Open a place first');
  const box = new T.Box3();
  for (const g of gs) box.expandByObject(g);
  if (box.isEmpty()) return toast('The selection has nothing drawn to measure');
  const c = box.getCenter(new T.Vector3()), size = box.getSize(new T.Vector3());
  const halves = [size.x, size.y, size.z].map(v => Math.max(16, v / 2 + 16));
  const keys = gs.map(g => g.userData.thing.key);
  const label = 'Multibound round ' + keys.length + ' thing' + (keys.length === 1 ? '' : 's');
  await post('/api/group', {on: true, name: label});
  let made = null;
  try {
    const r = await send('/api/place', {label: 'Place room bounds', cell: S.openCell, items: [{base: ROOMS.bases.room, p: [c.x, c.y, c.z, 0, 0, 0], s: 1}]});
    made = r && r.keys && r.keys[0];
    if (made){
      await send('/api/room', {label: 'Room bounds size', changes: [{key: made, b: halves}]});
      await send('/api/refprops', {keys, set: {multibound: made}});
    }
  } finally {
    const g = await post('/api/group', {on: false});
    if (g && g.edits) showEdits(g.edits);
  }
  if (!made) return;
  if (!W.show.rooms && typeof roomsToggle === 'function') roomsToggle();
  await refresh([made]);
  select([made]); focusSel();
  toast(label + ' (one Undo): the room bound is selected', 'ok', 3000);
}

// ---------- navmesh flood fills ----------
function navFlood(inverse){
  const cell = NAV.selCell;
  if (!cell || !NAV.sel.size) return toast('Pick navmesh triangles first (Edit navmesh, T, click)');
  const reached = new Set();
  for (const nm of NAV.views.get(cell) || []){
    const byEdge = new Map(), adj = nm.tris.map(() => []);
    nm.tris.forEach((t, ti) => {
      for (let k = 0; k < 3; k++){
        const a = t[k], b = t[(k + 1) % 3], key = a < b ? a + ',' + b : b + ',' + a;
        if (byEdge.has(key)){ const o = byEdge.get(key); adj[ti].push(o); adj[o].push(ti); } else byEdge.set(key, ti);
      }
    });
    const stack = [...NAV.sel].filter(ti => ti >= nm.toff && ti < nm.toff + nm.tris.length).map(ti => ti - nm.toff);
    const seen = new Set(stack);
    while (stack.length){ const ti = stack.pop(); for (const o of adj[ti]) if (!seen.has(o)){ seen.add(o); stack.push(o); } }
    nm.tris.forEach((_t, ti) => { if (seen.has(ti) !== !!inverse) reached.add(ti + nm.toff); });
  }
  navSelect([...reached], cell);
  toast((inverse ? 'The rest: ' : 'Joined to them: ') + reached.size + ' triangle' + (reached.size === 1 ? '' : 's') + ' selected', 'ok', 2000);
}

(() => {
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'Show only the selection', key: 'Alt+I', checked: () => !!SOLO.keys, run: soloToggle},
    {label: 'Texture use…', key: 'Alt+U', run: textureUse},
    {label: 'Scene graph…', run: () => sceneGraph()});
  const edit = (MENUS.find(m => m[0] === 'Edit') || [])[1];
  if (edit) edit.push({label: 'Make a multibound round these', run: makeMultibound});
  const nav = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (nav) nav.push({label: 'Select joined triangles', run: () => navFlood(false)},
    {label: 'Select the other triangles', run: () => navFlood(true)});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (key) E.push({label: 'Scene graph…', icon: 'layers', group: 'View', run: () => sceneGraph(key)});
    if (key && W.sel && W.sel.length) E.push({label: 'Make a multibound round these', icon: 'cube', group: 'Edit', run: makeMultibound});
    E.push({label: 'Show only the selection', icon: 'eye', group: 'View', key: 'Alt+I', checked: !!SOLO.keys, run: soloToggle},
      {label: 'Texture use…', icon: 'grid', group: 'View', key: 'Alt+U', run: textureUse});
    if (typeof NAV !== 'undefined' && NAV.on && NAV.sel && NAV.sel.size)
      E.push({label: 'Select joined triangles', icon: 'layers', group: 'Tools', run: () => navFlood(false)},
        {label: 'Select the other triangles', icon: 'layers', group: 'Tools', run: () => navFlood(true)});
    return E;
  };
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Showing');
  if (sheet) sheet[1].push(['Alt+I', 'Show only the selection (again: everything)'], ['Alt+U', 'Texture use: the textures drawn here']);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || W.placing) return;
    if (!e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const k = (e.key || '').toLowerCase();
    if (k === 'i'){ e.preventDefault(); e.stopPropagation(); soloToggle(); }
    else if (k === 'u'){ e.preventDefault(); e.stopPropagation(); textureUse(); }
  }, true);
  const css = document.createElement('style');
  css.textContent = `.tu-list,.sg-list{max-height:60vh;overflow:auto}.tu-list table{width:100%}.tu-list td,.tu-list th{padding:2px 6px;text-align:left;white-space:nowrap}
  .tu-list td.mono{max-width:360px;overflow:hidden;text-overflow:ellipsis}.tu-list tr.row{cursor:pointer}.tu-list tr.on{background:var(--accent-dim)}
  .sg-r{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.6}.sg-r em{opacity:.7}.sg-h{opacity:.55}`;
  document.head.appendChild(css);
})();
