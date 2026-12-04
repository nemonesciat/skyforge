// A record's Model, as the Creation Kit's object windows have it (a tester, 2 Dec 2026: "lack of import data model.nif
// like how it works in the CK"): the path under meshes\, Choose… (every mesh Data and the archives hold, searched,
// with a picture of the one pointed at) and Import… (a .nif from anywhere on the PC, chosen together with the .dds
// textures it names: kept in Skyforge's cache, drawn at once, copied into the plugin's folder at Save; assets.py).
// A new model gets the record's bounds worked out from the mesh, as the CK does (recordserve.record_edit).
RP_KINDS.model = (el, f, r, send1) => {
  const has = !!f.value;
  // (the path on a line of its own, whole, wrapping at its folders; the buttons under it: beside them it was cut to "Weapons\I…")
  el.innerHTML = `<div class="md-path mono" tabindex="0" title="${esc(f.value ? 'meshes\\' + f.value : 'no model')} · click to type a path">${f.value ? '<span class="md-root">meshes\\<wbr></span>' : ''}${esc(f.value || 'none').replace(/\\/g, '\\<wbr>')}</div>` +
    `<div class="md-row"><button class="md-b" data-md="choose" title="Choose a mesh the game or Data already has">${icon('search')}Choose…</button>` +
    `<button class="md-b" data-md="import" title="Import a .nif from your PC, with its .dds textures (choose them together)">${icon('plus')}Import…</button>` +
    (has ? `<button class="ib" data-md="clear" title="No model">${icon('x')}</button>` : '') + `</div>`;
  // (typed by hand, a tester, 3 Dec 2026: an imported mesh moves to the path typed; any other path must be a mesh
  // the game or Data has. Enter or leaving the box keeps it, Esc goes back)
  const pathEl = el.querySelector('.md-path');
  const typePath = () => {
    if (pathEl.querySelector('input')) return;
    pathEl.innerHTML = `<span class="md-root">meshes\\</span><input class="md-in mono" spellcheck="false" value="${esc(f.value || '')}" placeholder="mymod\\folder\\name.nif">`;
    const i = pathEl.querySelector('input');
    i.focus(); i.select();
    let gone = false;
    const done = keep => {
      if (gone) return; gone = true;
      const v = i.value.trim();
      if (keep && v !== (f.value || '')) send1({[f.path]: v}, 'Model path', {typed: true, was: f.value || ''});
      else RP_KINDS.model(el, f, r, send1);
    };
    i.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') done(true); else if (e.key === 'Escape') done(false); };
    i.onblur = () => done(true);
  };
  pathEl.onclick = typePath;
  pathEl.onkeydown = e => { if (e.key === 'Enter' || e.key === 'F2'){ e.preventDefault(); typePath(); } };
  el.querySelector('[data-md="choose"]').onclick = async () => {
    const p = await modelChoose(f.value);
    if (p != null && p !== f.value) send1({[f.path]: p}, 'Model');
  };
  el.querySelector('[data-md="import"]').onclick = async () => {
    const got = await modelImport();
    if (got) send1({[f.path]: got.model}, 'Model');
  };
  const c = el.querySelector('[data-md="clear"]');
  if (c) c.onclick = () => send1({[f.path]: ''}, 'No model');
};

// Choose…: a dialog with a search box over every mesh, a list and a picture of the one under the mouse
async function modelChoose(current){
  return new Promise(resolve => {
    const back = document.createElement('div'); back.className = 'dlg-back';
    back.innerHTML = `<div class="dlg md-dlg"><div class="dlg-t">Choose a model</div><div class="dlg-b">` +
      `<div class="filter">${icon('search')}<input class="md-q" placeholder="Words in its path: barrel, nordic chair…" spellcheck="false" value=""></div>` +
      `<div class="md-wrap"><div class="md-list"><div class="empty-note">Type to search the meshes</div></div><canvas class="md-pic" width="220" height="220" title="The mesh under the mouse"></canvas></div>` +
      `<p class="note">The game's own meshes and any under Data\\Meshes. A model of your own: Import… instead.</p></div>` +
      `<div class="dlg-f"><button data-x="0">Cancel</button><button data-x="1" class="primary" disabled>Use it</button></div></div>`;
    document.body.appendChild(back);
    let pick = null, timer = null;
    const q = back.querySelector('.md-q'), list = back.querySelector('.md-list'), ok = back.querySelector('[data-x="1"]');
    const done = v => { back.remove(); removeEventListener('keydown', key, true); resolve(v); };
    const key = e => { if (e.key === 'Escape'){ e.stopPropagation(); done(null); } else if (e.key === 'Enter' && pick){ e.stopPropagation(); done(pick); } };
    addEventListener('keydown', key, true);
    back.querySelector('[data-x="0"]').onclick = () => done(null);
    ok.onclick = () => done(pick);
    const search = async () => {
      const words = q.value.trim();
      if (!words){ list.innerHTML = '<div class="empty-note">Type to search the meshes</div>'; return; }
      const d = await get('/api/meshes?q=' + encodeURIComponent(words)).catch(() => ({meshes: []}));
      if (q.value.trim() !== words) return;
      list.innerHTML = d.meshes.length ? d.meshes.map(m => `<div class="md-it" data-m="${esc(m)}" title="${esc(m)}">${esc(m)}</div>`).join('') +
        (d.meshes.length >= 300 ? '<div class="empty-note">The first 300: more words narrow it</div>' : '') : '<div class="empty-note">No mesh has all of those words in its path</div>';
      for (const it of list.querySelectorAll('.md-it')){
        it.onclick = () => { for (const x of list.querySelectorAll('.md-it.on')) x.classList.remove('on'); it.classList.add('on'); pick = it.dataset.m; ok.disabled = false; modelPicture(back.querySelector('.md-pic'), pick); };
        it.ondblclick = () => done(it.dataset.m);
        it.onmouseenter = () => modelPicture(back.querySelector('.md-pic'), it.dataset.m);
      }
    };
    q.oninput = () => { clearTimeout(timer); timer = setTimeout(search, 200); };
    if (current){ q.value = current.split('\\').slice(0, -1).join(' ') || current; search(); }
    setTimeout(() => q.focus(), 0);
  });
}

// a small picture of a mesh: its triangles, flat-shaded, from the front quarter (no textures: quick)
const MD_PIC = {seq: 0};
async function modelPicture(cv, path){
  const seq = ++MD_PIC.seq;
  const d = await get('/api/mesh?path=' + encodeURIComponent('meshes\\' + path) + '&f=2').catch(() => null);
  if (seq !== MD_PIC.seq || !d) return;
  const ctx = cv.getContext('2d'), W2 = cv.width, H2 = cv.height;
  ctx.clearRect(0, 0, W2, H2);
  const tris = [];
  let lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const sh of d.shapes || []){ const p = sh.p; for (let i = 0; i < p.length; i += 3) for (let k = 0; k < 3; k++){ lo[k] = Math.min(lo[k], p[i + k]); hi[k] = Math.max(hi[k], p[i + k]); } }
  if (!isFinite(lo[0])){ ctx.fillStyle = '#888'; ctx.fillText('nothing to draw', 10, 20); return; }
  const c = lo.map((v, k) => (v + hi[k]) / 2), size = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) || 1;
  const a = -0.6, b = 0.45, ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b);
  const P = (x, y, z) => { x -= c[0]; y -= c[1]; z -= c[2]; const x1 = x * ca - y * sa, y1 = x * sa + y * ca; const y2 = y1 * cb - z * sb, z2 = y1 * sb + z * cb; return [W2 / 2 + x1 / size * W2 * 0.8, H2 / 2 - z2 / size * H2 * 0.8, y2]; };
  for (const sh of d.shapes || []){
    const p = sh.p, ix = sh.i;
    for (let i = 0; i + 2 < ix.length; i += 3){
      const A = P(p[ix[i] * 3], p[ix[i] * 3 + 1], p[ix[i] * 3 + 2]), B = P(p[ix[i + 1] * 3], p[ix[i + 1] * 3 + 1], p[ix[i + 1] * 3 + 2]), C = P(p[ix[i + 2] * 3], p[ix[i + 2] * 3 + 1], p[ix[i + 2] * 3 + 2]);
      const nz = (B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0]);
      tris.push([A, B, C, (A[2] + B[2] + C[2]) / 3, Math.abs(nz)]);
      if (tris.length > 60000) break;
    }
  }
  tris.sort((t1, t2) => t2[3] - t1[3]);
  for (const [A, B, C2, _z, n] of tris){
    const l = Math.round(90 + 120 * Math.min(1, n / 400));
    ctx.fillStyle = `rgb(${l},${Math.round(l * 0.93)},${Math.round(l * 0.82)})`;
    ctx.beginPath(); ctx.moveTo(A[0], A[1]); ctx.lineTo(B[0], B[1]); ctx.lineTo(C2[0], C2[1]); ctx.closePath(); ctx.fill();
  }
  // (then with its textures, drawn as the shelf draws its pictures, once they've come: the plain shape above shows
  // at once, the textured one replaces it (a tester, 3 Dec 2026: the preview was a flat beige shape))
  if (typeof shfPicDraw !== 'function' || typeof shfPicInit !== 'function' || !shfPicInit()) return;
  const url = await shfPicDraw({key: 'md:' + path, type: 'STAT', model: 'meshes\\' + path}, Math.max(W2, H2)).catch(() => null);
  if (seq !== MD_PIC.seq || !url) return;
  const img = new Image();
  img.onload = () => { if (seq !== MD_PIC.seq) return; const s2 = Math.min(W2, H2); ctx.clearRect(0, 0, W2, H2); ctx.drawImage(img, (W2 - s2) / 2, (H2 - s2) / 2, s2, s2); };
  img.src = url;
}

// Import…: the PC's file picker for a .nif (and its textures, chosen with it); sent to the server, kept until Save
function modelImport(){
  return new Promise(resolve => {
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = '.nif,.dds'; inp.multiple = true;
    inp.onchange = async () => {
      const files = [...inp.files];
      const nifs = files.filter(f => /\.nif$/i.test(f.name)), dds = files.filter(f => /\.dds$/i.test(f.name));
      if (nifs.length !== 1){ toast(nifs.length ? 'Choose one .nif at a time (with its .dds textures)' : 'Choose a .nif (and its .dds textures with it: Ctrl+click them)', 'err'); return resolve(null); }
      const b64 = f => new Promise(ok => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(',')[1] || ''); rd.readAsDataURL(f); });
      const got = await busy('Importing ' + nifs[0].name, async () => post('/api/model/import', {name: nifs[0].name, data: await b64(nifs[0]),
        textures: await Promise.all(dds.map(async f => ({name: f.name, data: await b64(f)})))}));
      if (!got || got.error){ fail(got && got.error || 'Not imported'); return resolve(null); }
      if (got.edits) showEdits(got.edits);
      toast('Imported ' + got.model + (got.kept.length > 1 ? ' and ' + (got.kept.length - 1) + (got.kept.length === 2 ? ' texture' : ' textures') : '') +
        ': copied into your plugin\'s folder at Save', 'ok');
      if (got.missing && got.missing.length)
        toast('It names textures that aren\'t here: ' + got.missing.slice(0, 4).join(', ') + (got.missing.length > 4 ? ' and ' + (got.missing.length - 4) + ' more' : '') +
          '. Import it again with those .dds chosen too, or it shows purple in the game.', 'err');
      resolve(got);
    };
    inp.click();
  });
}

(() => {
  const css = document.createElement('style');
  css.textContent = `.md-row{display:flex;align-items:center;gap:6px;min-width:0}
  .md-in{flex:1;min-width:0;font-size:11.5px}.md-path:has(.md-in){display:flex;align-items:center;gap:2px}
  .md-path{cursor:text;font-size:11.5px;color:var(--text);overflow-wrap:anywhere;margin:0 0 5px;line-height:1.35}
  .md-root{color:var(--muted)}
  .md-b{flex:none;display:inline-flex;align-items:center;gap:4px;height:26px;padding:0 8px;font-size:12px}
  .md-b .ico{width:13px;height:13px}
  .md-dlg{width:min(760px,calc(100vw - 40px))}
  .md-wrap{display:flex;gap:10px;margin-top:8px;min-height:0}
  .md-list{flex:1;min-width:0;height:300px;overflow:auto;border:1px solid var(--line);border-radius:6px}
  .md-it{padding:4px 8px;font:11.5px var(--mono);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer}
  .md-it:hover{background:var(--hover)} .md-it.on{background:var(--sel)}
  .md-pic{flex:none;width:220px;height:220px;border:1px solid var(--line);border-radius:6px;background:var(--bg)}`;
  document.head.appendChild(css);
})();

// ---------- alternate textures (schema 'alttex': MODS, MO2S…; the CK's Model Data window): a texture set laid on a
// named shape of the model instead of its own textures; the index is the shape's texture slot (0 for most) ----------
const AT_MODEL = {MODS: 'MODL', MO2S: 'MOD2', MO3S: 'MOD3', MO4S: 'MOD4', MO5S: 'MOD5'};
const AT_SHAPES = new Map();          // (a mesh's shape names, asked once: /api/model/shapes)
async function atShapes(r, tag){
  const m = (r.plain || []).find(x => x.path === AT_MODEL[tag]);
  const path = m && m.value ? 'meshes\\' + String(m.value).replace(/^meshes[\\/]/i, '') : '';
  if (!path) return [];
  if (!AT_SHAPES.has(path)){
    try { AT_SHAPES.set(path, (await get('/api/model/shapes?path=' + encodeURIComponent(path))).shapes || []); }
    catch (e) { AT_SHAPES.set(path, []); }
  }
  return AT_SHAPES.get(path);
}
RP_KINDS.alttex = async (el, f, r, send) => {
  const rows = f.value, shapes = await atShapes(r, f.path);
  const copy = () => JSON.parse(JSON.stringify(rows));
  const save = (v, label) => send({[f.path]: v}, label);
  const pick = (cur, j) => shapes.length ?
    `<select data-f="shape" title="The shape of the mesh it goes on">${shapes.map((nm, k) => `<option value="${k}" ${nm === cur ? 'selected' : ''}>${esc(nm || '(no name) ' + k)}</option>`).join('')}` +
      (cur && !shapes.includes(cur) ? `<option selected value="-1">${esc(cur)} (not in this mesh)</option>` : '') + `</select>` :
    `<input data-f="shape" value="${esc(cur)}" placeholder="Shape name" title="The shape in the mesh, by its name as NifSkope shows it">`;
  el.innerHTML = rows.map((x, j) => `<div class="rp-cl at-row" data-j="${j}">` + pick(x.shape, j) +
    `<span class="rp-cf" title="The texture set used on it">${x.set ? `<a data-go="${esc(x.set[0])}">${esc(x.set[1] || x.set[0])}</a>` : '<em>none</em>'}` +
    `<button class="ib" data-act="set" title="Choose a texture set">${icon('search')}</button></span>` +
    `<button class="ib" data-act="rm" title="Take it out">${icon('x')}</button></div>`).join('') +
    `<button class="rp-add" data-act="add" title="Give a shape of this model another texture set">${icon('plus')} Alternate texture</button>`;
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  for (const x of el.querySelectorAll('[data-f=shape]')){
    x.onkeydown = e => { if (e.key === 'Enter') x.blur(); };
    x.onchange = () => {
      const v = copy(), j = +x.closest('[data-j]').dataset.j;
      if (x.tagName === 'SELECT'){
        const k = +x.value; if (k < 0) return;
        v[j].shape = shapes[k]; v[j].index = k;        // (the index is the shape's place among the mesh's shapes)
      } else {
        if (!x.value.trim()) return fail('A shape name, as the mesh has it');
        v[j].shape = x.value.trim();
      }
      save(v, 'Alternate texture');
    };
  }
  for (const b of el.querySelectorAll('[data-act]')) b.onclick = async () => {
    const v = copy(), row = b.closest('[data-j]'), j = row ? +row.dataset.j : -1;
    if (b.dataset.act === 'rm'){ v.splice(j, 1); return save(v, 'Take out an alternate texture'); }
    const k = await pickRecord(b, ['TXST'], 'Texture set');
    if (!k) return;
    if (b.dataset.act === 'set'){ v[j].set = [k, '']; return save(v, 'Alternate texture set'); }
    // (a new one goes on the first shape that has none yet; the row's picker changes it)
    const used = new Set(rows.map(x => x.shape));
    let at = shapes.findIndex(nm => !used.has(nm));
    if (!shapes.length){
      const nm = await askText('Alternate texture', 'Which shape of the mesh (its name, as NifSkope shows it)', '');
      if (!nm) return;
      v.push({shape: nm.trim(), set: [k, ''], index: 0});
    } else {
      if (at < 0) at = 0;
      v.push({shape: shapes[at], set: [k, ''], index: at});
    }
    return save(v, 'Add an alternate texture');
  };
};
