// ---------- The shelf: things to place, with pictures, grouped by what they're for (View › Shelf, I) ----------
// After Morrowind Workshop's shelf. A strip along the bottom of the Render Window (drag its top edge to make it
// taller, × or I to put it away). Tabs:
//   Here: what places like the open one hold, by group (Furniture, Wall, Rugs, Containers, Lights, Food…; outside
//         Trees, Rocks, Plants…), learnt from the load order (shelfserve.py: the cells built from the same pieces,
//         or the cells round about outside), the most used first.
//   Everything: one kind of record at a time, the most placed first, with a search.
//   Prefabs: your prefabs (prefabs.js). Recent: what you placed from the shelf.
// A tile: press it and it's in hand (click where it goes; Stamp in the bar keeps it there), drag it into the view,
// right-click for more; "+N" opens the other records that share its mesh. Pictures are drawn from the real meshes
// here, a few at a time, and kept by the server (cache/thumbs), so the second time they're there at once.
const SHF = (() => {
  let s = {};
  try { s = JSON.parse(localStorage.getItem('sf-shelf') || '{}') || {}; } catch (e) {}
  return {open: !!s.open, mode: ['here', 'build', 'all', 'prefabs', 'recent'].includes(s.mode) ? s.mode : 'here',
          group: s.group || '', kind: s.kind || 'STAT', h: Math.max(130, Math.min(560, +s.h || 250)),
          recent: Array.isArray(s.recent) ? s.recent.slice(0, 40) : [], q: '', kit: s.kit || '', role: s.role || '', build: null, buildFor: null, here: null, hereCell: null, all: null,
          seq: 0, open_: {}, el: null, hover: false};
})();
function shfKeep(){
  try { localStorage.setItem('sf-shelf', JSON.stringify({open: SHF.open, mode: SHF.mode, kit: SHF.kit, role: SHF.role, group: SHF.group, kind: SHF.kind, h: SHF.h, recent: SHF.recent})); } catch (e) {}
}

(function(){
  const st = document.createElement('style');
  st.textContent = `
#shelf{position:absolute;left:0;right:0;bottom:0;z-index:3;background:var(--panel);border-top:1px solid var(--line2);display:flex;flex-direction:column;box-shadow:0 -4px 14px #0006}
#shelf .shf-grip{height:6px;cursor:ns-resize;flex:none}
#shelf .shf-grip:hover{background:var(--line2)}
#shelf .shf-bar{display:flex;align-items:center;gap:6px;padding:0 8px 6px;flex:none;min-width:0;height:30px}
#shelf .shf-tab{flex:none;white-space:nowrap;background:none;border:1px solid var(--line2);color:var(--muted);border-radius:6px;padding:3px 10px;font:inherit;font-size:12.5px;cursor:pointer}
#shelf .shf-kit{flex:none;max-width:220px;font:inherit;font-size:12px}
#shelf .shf-tab.on{color:var(--text);border-color:var(--accent);background:var(--panel2)}
#shelf .shf-chips{display:flex;gap:2px;flex:1 1 auto;min-width:0;overflow-x:auto;scrollbar-width:thin;scrollbar-color:var(--line2) transparent;white-space:nowrap}
#shelf .shf-chips button{flex:none;background:none;border:0;color:var(--muted);font:inherit;font-size:12px;padding:3px 7px;border-radius:5px;cursor:pointer}
#shelf .shf-chips button.on{color:var(--text);background:var(--panel2)}
#shelf .shf-chips button i{font-style:normal;color:var(--muted);font-size:11px;margin-left:3px}
#shelf .shf-q{flex:none;width:150px;padding:3px 8px}
#shelf .shf-x{flex:none}
#shelf .shf-body{flex:1;overflow-y:auto;padding:0 8px 8px;min-height:0}
#shelf .shf-msg{padding:10px 6px;color:var(--muted)}
#shelf .shf-msg .shf-wait{display:block;width:220px;height:3px;margin-top:8px;border-radius:2px;background:var(--line2);overflow:hidden;position:relative}
#shelf .shf-msg .shf-wait b{position:absolute;inset:0 auto 0 0;width:35%;background:var(--accent);animation:shfwait 1.1s linear infinite}
@keyframes shfwait{from{left:-35%}to{left:100%}}
#shelf .shf-tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:5px}
#shelf .shf-t{position:relative;display:flex;flex-direction:column;align-items:center;gap:2px;padding:4px;border:1px solid transparent;border-radius:6px;cursor:pointer;background:var(--panel2);min-width:0}
#shelf .shf-t:hover{border-color:var(--line2)}
#shelf .shf-t.on{border-color:var(--accent)}
#shelf .shf-t.var{background:transparent;border-style:dashed;border-color:var(--line)}
#shelf .shf-t img,#shelf .shf-t .shf-no{width:100%;aspect-ratio:1;object-fit:contain;border-radius:4px;background:#0003}
#shelf .shf-t .shf-no{display:flex;align-items:center;justify-content:center;color:var(--muted);font-size:26px}
#shelf .shf-t span{font-size:11px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text)}
#shelf .shf-t .shf-v{position:absolute;top:6px;right:6px;font-size:10.5px;padding:0 5px;border-radius:9px;background:var(--panel);border:1px solid var(--line2);color:var(--muted);cursor:pointer;line-height:16px}
#shelf .shf-t .shf-v:hover{color:var(--text);border-color:var(--accent)}
#shelf-card{position:fixed;z-index:65;width:232px;background:var(--panel2);border:1px solid var(--line2);border-radius:8px;box-shadow:var(--shadow);padding:8px;pointer-events:none;display:none}
#shelf-card img,#shelf-card .shf-no{width:100%;aspect-ratio:1;object-fit:contain;border-radius:5px;background:#0004}
#shelf-card b{display:block;margin-top:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#shelf-card div{color:var(--muted);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#render.shelfon #overlay{bottom:calc(var(--shelfh) + 12px)}
#render.shelfon #hint{bottom:calc(var(--shelfh) + 14px)}
#render.shelfon #drawbar{bottom:calc(var(--shelfh) + 52px)}`;
  document.head.appendChild(st);
})();

// ---------- pictures: drawn from the real meshes on a small canvas of its own, then kept ----------
const SHP = {r: null, scene: null, cam: null, queue: [], busy: false, waiting: {}, done: {}};
function shfPicId(it){
  if (it.actor) return 'a:' + it.bkey + '|' + (W.ver || '') + '|2';
  if (!it.model) return 'n:' + it.type + ':' + (it.light ? it.light.color.join(',') : '') + (it.prim ? JSON.stringify(it.prim) : '') + '|2';
  return 'm:' + it.model.toLowerCase() + '|' + (W.ver || '') + '|2';
}
function shfPicInit(){
  if (SHP.r) return true;
  try {
    SHP.r = new T.WebGLRenderer({alpha: true, antialias: true, preserveDrawingBuffer: true});
  } catch (e) { return false; }
  SHP.r.setSize(160, 160, false);
  SHP.r.setPixelRatio(1);
  SHP.scene = new T.Scene();
  SHP.scene.add(new T.HemisphereLight(0xf2ecdf, 0x4a4438, 1.0));
  const sun = new T.DirectionalLight(0xffffff, 0.75); sun.position.set(0.6, 1.0, 1.4); SHP.scene.add(sun);
  SHP.cam = new T.PerspectiveCamera(28, 1, 1, 100000);
  SHP.cam.up.set(0, 0, 1);
  return true;
}
// an <img> for a tile: the kept picture if the server has it, else drawn here (and then kept)
function shfImg(it, cls){
  const id = shfPicId(it);
  const img = document.createElement('img');
  img.alt = ''; img.className = cls || '';
  img.draggable = false;
  if (SHP.done[id]){ img.src = SHP.done[id]; return img; }
  // (asked quietly: a picture not drawn yet is a 404, which the page's error watcher would report as a broken file)
  fetch('/api/thumb?id=' + encodeURIComponent(id)).then(r => r.ok ? r.blob() : null).then(b => {
    if (b){ const u = URL.createObjectURL(b); SHP.done[id] = u; img.src = u; }
    else shfPicAsk(id, it, img);
  }).catch(() => shfPicAsk(id, it, img));
  return img;
}
function shfPicAsk(id, it, img){
  (SHP.waiting[id] = SHP.waiting[id] || []).push(img);
  if (!SHP.queue.some(q => q.id === id)) SHP.queue.push({id, it});
  shfPicWork();
}
async function shfPicWork(){
  if (SHP.busy || !SHP.queue.length) return;
  if (!shfPicInit()){ SHP.queue.length = 0; return; }
  SHP.busy = true;
  try {
    while (SHP.queue.length){
      // (the ones still on the shelf first; a picture scrolled away waits)
      const next = SHP.queue.findIndex(q => (SHP.waiting[q.id] || []).some(i => i.isConnected));
      const {id, it} = SHP.queue.splice(next >= 0 ? next : 0, 1)[0];
      if (!(SHP.waiting[id] || []).some(i => i.isConnected) && next < 0){ delete SHP.waiting[id]; continue; }
      let url = null;
      try { url = await shfPicDraw(it); } catch (e) { url = null; }
      for (const img of SHP.waiting[id] || []){
        if (url) img.src = url;
        else if (img.isConnected) img.replaceWith(shfNoPic(it, img.className));
      }
      delete SHP.waiting[id];
      if (url){
        SHP.done[id] = url;
        post('/api/thumb', {id, png: url}).catch(() => {});      // (kept for next time; nothing lost if it isn't)
      }
    }
  } finally { SHP.busy = false; }
}
function shfNoPic(it, cls){
  const s = document.createElement('div');
  s.className = 'shf-no ' + (cls || '');
  s.textContent = it.actor ? '👤' : it.type === 'LIGH' ? '✦' : '◇';
  return s;
}
async function shfPicDraw(it, px){        // (px: a bigger picture, for the Choose a model dialog)
  const got = await thingParts(Object.assign({key: it.key, bkey: it.bkey, type: it.type, model: it.model, light: it.light, actor: it.actor, box: it.box}, {}));
  const parts = got.parts || [];
  if (!parts.length || parts[0][0] === STANDIN) return null;
  // (its textures on it first, asked for ahead of the view's own: outside, hundreds wait for the view, and a picture
  // drawn before they came was kept as sand-coloured shapes. One that still has none after 30 s isn't kept)
  const mats = parts.map(p => p[1]).filter(m => m && m.userData);
  for (const m of mats) if (m.userData.tex) texture(m.userData.tex, true);
  const ready = mats.map(m => m.userData.ready).filter(Boolean);
  let all = false;
  await Promise.race([Promise.all(ready).then(() => { all = true; }), new Promise(r => setTimeout(r, 30000))]);
  if (!all) return null;
  const g = new T.Group();
  for (const [geo, mat] of parts){
    if (mat && mat.userData && mat.userData.fx && !/^n:/.test(it.model || '')) { /* (effects drawn too: a mist is a picture of mist) */ }
    g.add(new T.Mesh(geo, mat));
  }
  g.scale.setScalar(got.scale || 1);
  g.updateMatrixWorld(true);
  // (framed on the solid shapes when there are any: an effect's glow or mist can be ten times the thing (the Eye of
  // Magnus's 1,083 across a 140 orb) and left it a speck in the middle)
  const solid = g.children.filter(m => !(m.material && m.material.userData && m.material.userData.fx));
  const box = new T.Box3();
  for (const m of solid.length ? solid : g.children) box.expandByObject(m);
  if (box.isEmpty()) return null;
  const c = box.getCenter(new T.Vector3()), size = box.getSize(new T.Vector3());
  const rad = Math.max(size.length() / 2, 1);
  // (from the front and a little above, a quarter turn round: Skyrim's things face +Y)
  const dir = new T.Vector3(0.62, 1, 0.52).normalize();
  const dist = rad / Math.sin(T.MathUtils.degToRad(SHP.cam.fov / 2)) * 1.02;
  SHP.cam.position.copy(c).addScaledVector(dir, dist);
  SHP.cam.near = Math.max(0.5, dist - rad * 2); SHP.cam.far = dist + rad * 2;
  SHP.cam.updateProjectionMatrix();
  SHP.cam.lookAt(c);
  SHP.scene.add(g);
  if (px) SHP.r.setSize(px, px, false);
  // (the materials are the Render Window's own: View › Wireframe must not end up in a kept picture)
  const wf = mats.map(m => m.wireframe);
  for (const m of mats) m.wireframe = false;
  SHP.r.render(SHP.scene, SHP.cam);
  mats.forEach((m, i) => { m.wireframe = wf[i]; });
  SHP.scene.remove(g);
  const url = SHP.r.domElement.toDataURL('image/png');
  if (px) SHP.r.setSize(160, 160, false);
  return url;
}

// ---------- the strip ----------
function shfBuild(){
  if (SHF.el) return SHF.el;
  const el = document.createElement('div');
  el.id = 'shelf';
  el.innerHTML = `<div class="shf-grip" title="Drag to make the shelf taller or shorter"></div>
    <div class="shf-bar">
      <button class="shf-tab" data-m="here" title="What places like this one hold, by what it's for: learnt from the game's own places">Here</button>
      <button class="shf-tab" data-m="build" title="Building pieces of one kit, by what they are: floors, walls, corners, ceilings, stairs, doorways. It starts on the kit the open place is built from">Build</button>
      <button class="shf-tab" data-m="all" title="Every kind of thing, the most placed first, with a search">Everything</button>
      <button class="shf-tab" data-m="prefabs" title="Your prefabs, placed whole">Prefabs</button>
      <button class="shf-tab" data-m="recent" title="What you placed from the shelf lately">Recent</button>
      <div class="shf-chips"></div>
      <input class="shf-q" placeholder="Search…" spellcheck="false" autocomplete="off">
      <button class="ib shf-x" title="Put the shelf away (I)">${icon('x')}</button>
    </div>
    <div class="shf-body"></div>`;
  $('render').appendChild(el);
  const card = document.createElement('div'); card.id = 'shelf-card'; document.body.appendChild(card);
  el.querySelectorAll('.shf-tab').forEach(b => b.onclick = () => { SHF.mode = b.dataset.m; SHF.q = ''; shfKeep(); shfDraw(); });
  el.querySelector('.shf-x').onclick = () => shelfToggle(false);
  const q = el.querySelector('.shf-q');
  let qt = 0;
  q.oninput = () => { SHF.q = q.value; clearTimeout(qt); qt = setTimeout(() => { if (SHF.mode === 'all') shfLoadAll(); else if (SHF.mode === 'build') shfLoadBuild(); else shfDraw(); }, 250); };
  q.onkeydown = e => { if (e.key === 'Escape'){ q.value = ''; SHF.q = ''; q.blur(); shfDraw(); } e.stopPropagation(); };
  el.onmouseenter = () => SHF.hover = true;
  el.onmouseleave = () => { SHF.hover = false; shfCard(null); };
  // (taller or shorter by its top edge; at most most of the Render Window)
  el.querySelector('.shf-grip').onpointerdown = e => {
    e.preventDefault();
    const y0 = e.clientY, h0 = SHF.h, max = Math.max(160, $('render').clientHeight - 120);
    const mv = ev => { SHF.h = Math.round(Math.max(130, Math.min(max, h0 + y0 - ev.clientY))); shfSize(); };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); shfKeep(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  };
  return SHF.el = el;
}
function shfSize(){
  if (!SHF.el) return;
  const max = Math.max(160, $('render').clientHeight - 120);
  const h = Math.min(SHF.h, max);
  SHF.el.style.height = h + 'px';
  $('render').style.setProperty('--shelfh', h + 'px');
}
function shelfToggle(on){
  SHF.open = on === undefined ? !SHF.open : !!on;
  shfKeep();
  if (!SHF.open){
    if (SHF.el) SHF.el.style.display = 'none';
    $('render').classList.remove('shelfon'); shfCard(null);
    return;
  }
  shfBuild().style.display = '';
  $('render').classList.add('shelfon');
  shfSize(); shfDraw();
}

function shfMsg(text, wait){
  return `<div class="shf-msg">${esc(text)}${wait ? '<span class="shf-wait"><b></b></span>' : ''}</div>`;
}
function shfDraw(){
  const el = SHF.el; if (!el || !SHF.open) return;
  el.querySelectorAll('.shf-tab').forEach(b => b.classList.toggle('on', b.dataset.m === SHF.mode));
  const chips = el.querySelector('.shf-chips'), body = el.querySelector('.shf-body'), q = el.querySelector('.shf-q');
  if (document.activeElement !== q) q.value = SHF.q;
  q.placeholder = SHF.mode === 'all' ? 'Search ' + ((SHF.all && (SHF.all.kinds || []).find(k => k.type === SHF.kind)) || {label: 'these'}).label.toLowerCase() + '…' : 'Search…';
  chips.innerHTML = '';
  let items = null;
  if (SHF.mode === 'here'){
    if (!S.openCell){ body.innerHTML = shfMsg('Open a place: the shelf shows what places like it hold.'); return; }
    if (SHF.hereCell !== S.openCell || !SHF.here) { shfLoadHere(); if (!SHF.here){ body.innerHTML = shfMsg('Looking at places like this one…', true); return; } }
    const H = SHF.here;
    if (H.building){ body.innerHTML = shfMsg(H.what || 'Learning what stands where…', true); return; }
    if (!H.groups || !H.groups.length){ body.innerHTML = shfMsg('Nothing found in places like this one: try Everything.'); return; }
    const g = H.groups.find(x => x.name === SHF.group) || H.groups[0];
    chips.innerHTML = H.groups.map(x => `<button class="${x === g ? 'on' : ''}" data-g="${esc(x.name)}" title="${esc(x.name)}: ${x.items.length} kinds of thing">${esc(x.name)}<i>${x.items.length}</i></button>`).join('');
    chips.querySelectorAll('button').forEach(b => b.onclick = () => { SHF.group = b.dataset.g; shfKeep(); shfDraw(); });
    items = g.items;
  } else if (SHF.mode === 'all'){
    if (!SHF.all || SHF.all.kind !== SHF.kind || SHF.all.q !== SHF.q){ shfLoadAll(); if (!SHF.all){ body.innerHTML = shfMsg('Looking…', true); return; } }
    const A = SHF.all;
    if (A.building){ body.innerHTML = shfMsg(A.what || 'Learning what stands where…', true); return; }
    chips.innerHTML = (A.kinds || []).map(k => `<button class="${k.type === SHF.kind ? 'on' : ''}" data-k="${k.type}">${esc(k.label)}</button>`).join('');
    chips.querySelectorAll('button').forEach(b => b.onclick = () => { SHF.kind = b.dataset.k; SHF.q = ''; shfKeep(); shfLoadAll(); });
    items = A.items || [];
    if (!items.length){ body.innerHTML = shfMsg(SHF.q ? 'Nothing by that name.' : 'None of these in the load order.'); return; }
  } else if (SHF.mode === 'build'){
    const want = (SHF.kit || '@' + (S.openCell || '')) + '|' + SHF.q;
    if (SHF.buildFor !== want || !SHF.build){ shfLoadBuild(); if (!SHF.build){ body.innerHTML = shfMsg('Sorting the pieces…', true); return; } }
    const B = SHF.build;
    if (B.building){ body.innerHTML = shfMsg(B.what || 'Learning what stands where…', true); return; }
    const groups = B.groups || [];
    const g = groups.find(x => x.name === SHF.role) || groups[0];
    const opts = top => (B.kits || []).filter(k => k.top === top).map(k => `<option value="${esc(k.id)}"${k.id === B.kit ? ' selected' : ''}>${esc(k.label)} (${k.n})</option>`).join('');
    chips.innerHTML = `<select class="shf-kit" title="The kit: the folder of pieces made to fit together. It starts on the one the open place is built from">` +
      `<optgroup label="Dungeons and caves">${opts('dungeons')}</optgroup><optgroup label="Towns and houses">${opts('architecture')}</optgroup></select>` +
      groups.map(x => `<button class="${x === g ? 'on' : ''}" data-g="${esc(x.name)}" title="${esc(x.name)}: ${x.items.length}">${esc(x.name)}<i>${x.items.length}</i></button>`).join('');
    chips.querySelector('.shf-kit').onchange = e => { SHF.kit = e.target.value; SHF.role = ''; SHF.build = null; shfKeep(); shfDraw(); };
    chips.querySelectorAll('button').forEach(b => b.onclick = () => { SHF.role = b.dataset.g; shfKeep(); shfDraw(); });
    items = g ? g.items : [];
    if (!items.length){ body.innerHTML = shfMsg(SHF.q ? 'No piece of this kit by that name.' : 'No pieces in this kit.'); return; }
  } else if (SHF.mode === 'prefabs'){
    return shfDrawPrefabs(body);
  } else {
    items = SHF.recent;
    if (!items.length){ body.innerHTML = shfMsg('What you place from the shelf comes here.'); return; }
  }
  if (SHF.q && SHF.mode !== 'all' && SHF.mode !== 'build'){
    const w = SHF.q.toLowerCase();
    items = items.filter(it => (it.base || '').toLowerCase().includes(w) || (it.name || '').toLowerCase().includes(w));
  }
  const keep = body.scrollTop;
  body.innerHTML = '';
  const grid = document.createElement('div'); grid.className = 'shf-tiles';
  for (const it of items){
    grid.appendChild(shfTile(it, false));
    if (it.variants && SHF.open_[it.key]) for (const v of it.variants) grid.appendChild(shfTile(v, true));
  }
  if (!items.length) body.innerHTML = shfMsg('Nothing by that name here.');
  else body.appendChild(grid);
  if (SHF.mode === 'all' && SHF.all && SHF.all.total > SHF.all.items.length)
    body.insertAdjacentHTML('beforeend', `<div class="shf-msg">The ${SHF.all.items.length} most placed of ${SHF.all.total}: search to find the rest.</div>`);
  body.scrollTop = keep;
}
function shfTile(it, variant){
  const t = document.createElement('div');
  t.className = 'shf-t' + (variant ? ' var' : '') + (W.placing && W.placing.bkey === it.key ? ' on' : '');
  t.draggable = true; t.dataset.k = it.key;
  t.appendChild(shfImg(it));
  const nm = document.createElement('span'); nm.textContent = it.name || it.base; t.appendChild(nm);
  if (it.variants && it.variants.length){
    const v = document.createElement('b'); v.className = 'shf-v';
    v.textContent = (SHF.open_[it.key] ? '−' : '+') + it.variants.length;
    v.title = it.variants.length + ' other record' + (it.variants.length === 1 ? '' : 's') + ' with the same mesh: click to ' + (SHF.open_[it.key] ? 'fold them away' : 'show them');
    v.onclick = e => { e.stopPropagation(); SHF.open_[it.key] = !SHF.open_[it.key]; shfDraw(); };
    t.appendChild(v);
  }
  t.onclick = () => shfPlace(it);
  t.ondragstart = e => { e.dataTransfer.setData('text/x-folab', it.key); e.dataTransfer.effectAllowed = 'copy'; shfCard(null); shfRemember(it); };
  t.oncontextmenu = e => { e.preventDefault(); shfCard(null); cmShow(e, shfEntries(it), {title: it.name || it.base}); };
  t.onmouseenter = () => shfCard(it, t);
  t.onmouseleave = () => shfCard(null);
  return t;
}
function shfEntries(it){
  return [
    {label: 'Place it', icon: 'plus', quick: true, run: () => shfPlace(it)},
    {label: 'Open the record', icon: 'record', quick: true, run: () => { openPanel('record'); showRecord(it.key); }},
    ...(it.variants && it.variants.length ? [{label: SHF.open_[it.key] ? 'Fold the variants away' : 'Show its ' + it.variants.length + ' variants', icon: 'layers',
      run: () => { SHF.open_[it.key] = !SHF.open_[it.key]; shfDraw(); }}] : []),
    {label: 'Copy its editor ID', icon: 'copy', run: () => { navigator.clipboard.writeText(it.base || ''); toast('Copied ' + it.base); }},
    {label: 'Put the shelf away', icon: 'x', key: 'I', run: () => shelfToggle(false)},
  ];
}
function shfPlace(it){
  shfRemember(it);
  startPlace(it.key);
  setTimeout(shfDraw, 50);
}
function shfRemember(it){
  const keep = Object.assign({}, it); delete keep.variants;
  SHF.recent = [keep, ...SHF.recent.filter(x => x.key !== it.key)].slice(0, 40);
  shfKeep();
}
const SHF_KIND_WORDS = {STAT: 'Static', FURN: 'Furniture', CONT: 'Container', LIGH: 'Light', MISC: 'Clutter', MSTT: 'Movable static',
  SCOL: 'Static collection', ACTI: 'Activator', DOOR: 'Door', FLOR: 'Flora', TREE: 'Tree', BOOK: 'Book', ALCH: 'Potion or food',
  INGR: 'Ingredient', WEAP: 'Weapon', ARMO: 'Armour', AMMO: 'Ammunition', SLGM: 'Soul gem', KEYM: 'Key', NPC_: 'Person', TACT: 'Talking activator'};
function shfCard(it, tile){
  const c = $('shelf-card'); if (!c) return;
  if (!it){ c.style.display = 'none'; return; }
  c.innerHTML = '';
  c.appendChild(shfImg(it));
  const b = document.createElement('b'); b.textContent = it.name || it.base; c.appendChild(b);
  const lines = [it.base + ' · ' + (SHF_KIND_WORDS[it.type] || it.type),
    it.size ? 'Size ' + it.size.map(v => Math.round(v)).join(' × ') : '',
    it.uses ? 'Placed ' + it.uses.toLocaleString() + ' time' + (it.uses === 1 ? '' : 's') + ' in the game' : ''];
  for (const l of lines.filter(Boolean)){ const d = document.createElement('div'); d.textContent = l; c.appendChild(d); }
  c.style.display = 'block';
  const r = tile.getBoundingClientRect(), w = c.offsetWidth, h = c.offsetHeight;
  c.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.left + r.width / 2 - w / 2)) + 'px';
  c.style.top = Math.max(6, r.top - h - 8) + 'px';
}
function shfDrawPrefabs(body){
  const L = (typeof PF !== 'undefined' && PF.list) || null;
  if (L === null){ body.innerHTML = shfMsg('Reading your prefabs…', true); if (typeof pfLoad === 'function') pfLoad().then(shfDraw); return; }
  if (!L.length){ body.innerHTML = shfMsg('No prefabs yet: select a few things and use Save as a prefab (B).'); return; }
  const w = (SHF.q || '').toLowerCase();
  body.innerHTML = '';
  const grid = document.createElement('div'); grid.className = 'shf-tiles';
  for (const p of L.filter(p => !w || (p.name || '').toLowerCase().includes(w))){
    const t = document.createElement('div'); t.className = 'shf-t';
    t.innerHTML = (p.picture ? `<img src="/api/prefab/picture?file=${encodeURIComponent(p.file)}&v=${encodeURIComponent(p.saved || '')}" alt="">`
      : `<div class="shf-no">${typeof pfPlan === 'function' ? pfPlan(p.items) : '◇'}</div>`) + `<span></span>`;
    t.querySelector('span').textContent = p.name;
    t.title = p.name + ': ' + p.items.length + ' things, placed whole';
    t.onclick = () => pfPlace(p);
    grid.appendChild(t);
  }
  body.appendChild(grid);
}

async function shfLoadHere(){
  const cell = S.openCell, seq = ++SHF.seq;
  if (SHF.loadingHere === cell) return;
  SHF.loadingHere = cell;
  try {
    const r = await get('/api/shelf?mode=here&cell=' + encodeURIComponent(cell));
    if (seq !== SHF.seq && SHF.hereCell === cell) return;
    SHF.here = r; SHF.hereCell = cell;
    if (r.building) setTimeout(() => { SHF.here = null; SHF.loadingHere = null; shfDraw(); }, 1200);
  } catch (e) {
    SHF.here = {groups: []}; SHF.hereCell = cell;
  } finally { if (SHF.loadingHere === cell) SHF.loadingHere = null; }
  shfDraw();
}
async function shfLoadBuild(){
  const kit = SHF.kit, cell = S.openCell || '', q = SHF.q, want = (kit || '@' + cell) + '|' + q;
  if (SHF.buildLoading === want) return;
  SHF.buildLoading = want;
  try {
    const r = await get('/api/shelf?mode=build&cell=' + encodeURIComponent(cell) + '&kit=' + encodeURIComponent(kit) + '&q=' + encodeURIComponent(q));
    if (((SHF.kit || '@' + (S.openCell || '')) + '|' + SHF.q) !== want) return;
    SHF.build = r; SHF.buildFor = want;
    if (r.building) setTimeout(() => { SHF.build = null; shfDraw(); }, 1200);
  } catch (e) { SHF.build = {groups: [], kits: []}; SHF.buildFor = want; }
  finally { if (SHF.buildLoading === want) SHF.buildLoading = null; }
  shfDraw();
}
async function shfLoadAll(){
  const kind = SHF.kind, q = SHF.q;
  try {
    const r = await get('/api/shelf?mode=all&type=' + encodeURIComponent(kind) + '&q=' + encodeURIComponent(q));
    if (kind !== SHF.kind || q !== SHF.q) return;
    SHF.all = Object.assign(r, {kind, q});
    if (r.building) setTimeout(() => { SHF.all = null; shfDraw(); }, 1200);
  } catch (e) { SHF.all = {kind, q, items: [], kinds: []}; }
  shfDraw();
}

// (another place opened: its shelf. Outside the open cell changes as you fly: the shelf follows, but not while
// the pointer is on it, so nothing moves under the mouse)
setInterval(() => {
  if (!SHF.open || SHF.mode !== 'here' || SHF.hover) return;
  if (S.openCell && S.openCell !== SHF.hereCell && SHF.loadingHere !== S.openCell){ SHF.here = null; shfDraw(); }
}, 1000);
addEventListener('resize', () => { if (SHF.open) shfSize(); });
// (after Save the load order is read again: what's learnt is asked again)
const _shfAfterLoad = typeof afterLoad === 'function' ? afterLoad : null;
if (_shfAfterLoad){
  afterLoad = async (...a) => { const r = await _shfAfterLoad(...a); SHF.here = null; SHF.hereCell = null; SHF.all = null; SHF.build = null; if (SHF.open) shfDraw(); return r; };
}

// ---------- three ways in: View › Shelf, I, right-click › View ----------
(function(){
  const view = MENUS.find(m => m[0] === 'View');
  if (view) view[1].splice(1, 0, {label: 'Shelf', key: 'I', checked: () => SHF.open, run: () => shelfToggle()});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Shelf: things to place', icon: 'palette', group: 'View', key: 'I', checked: SHF.open, run: () => shelfToggle()});
    return E;
  };
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Showing');
  if (sheet) sheet[1].push(['I', 'Shelf: things to place, with pictures']);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
    if ((e.key || '').toLowerCase() === 'i'){ e.preventDefault(); shelfToggle(); }
  });
  if (SHF.open) setTimeout(() => shelfToggle(true), 0);
})();
