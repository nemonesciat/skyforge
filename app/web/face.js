// ---------- the Face window (the owner, 30 Nov 2026: "face editing should be doable on right click from menu that
// opens sliders and preview. Maybe even a sculpting tool and an import kit.") ----------
// Right-click a person › Face… (Shift+J; the Object Window's right-click on a character; the character sheet's Looks
// tab). A window over the Render Window (cardwin.js: moves by its title, resizes, docks, comes back where it was):
// the head on the left, drawn as Save will bake it (facegen.preview via /api/face: each part's shape with no sliders,
// what each slider end and thinness move; the page lays them on as the sliders move), the face's tint composed here
// from the race's masks as facegen.tint makes it (skin colour, then each layer over it where its mask shows), and
// the CK's Character Gen choices on the right: Shape (NAM9's 18 sliders under the game's own names, the presets of
// NAMA, weight NAM7), Parts (head parts PNAM, hair colour HCLF, complexion FTST), Skin (QNAM and the tint layers
// TINI/TINC/TINV/TIAS), Sculpt (push, pull, smooth on the face, kept as the character's own and baked at Save),
// Import (another character's face, a face file in or out, a head mesh made elsewhere). Every change is one Undo.
const FC = {key: null, d: null, tab: localStorage.getItem('skyforge-face-tab') || 'shape', tool: 'turn',
            radius: +(localStorage.getItem('skyforge-face-radius') || 1.5), strength: +(localStorage.getItem('skyforge-face-strength') || 0.4),
            mirror: localStorage.getItem('skyforge-face-mirror') !== 'off', yaw: 0, pitch: 0.05, dist: 42, seq: 0, tseq: 0};
const FC_TABS = [['shape', 'Shape', 'person'], ['parts', 'Parts', 'layers'], ['skin', 'Skin', 'palette'], ['sculpt', 'Sculpt', 'move'], ['import', 'Import', 'copy']];
const FC_PART_TYPES = [1, 2, 3, 6, 4, 5, 0];

// ---------- opening ----------
async function faceOpen(key){
  // (a placed person: its character record)
  if (!/^\+R/.test(key)){
    const c = await get('/api/card?key=' + encodeURIComponent(key)).catch(() => null);
    if (c && c.base && (c.type === 'ACHR' || c.type === 'REFR') && c.base.key) key = c.base.key;
  }
  if (FC.key && FC.key !== key && !(await fcLeave())) return;
  let box = $('facewin');
  if (!box){
    $('gb').insertAdjacentHTML('afterend', '<div id="facewin"></div>');
    box = $('facewin');
  }
  if (!CARDWIN.facewin) cardWindow(box, 'facewin', 'Face', 'person', faceClose);
  box.classList.add('on');
  box.classList.add('fw-top');
  requestAnimationFrame(fcKeepIn);
  FC.key = key;
  // (the window is made once and kept: one 3D view for good, whoever's face it shows)
  if (!box.querySelector('.fw-body')){
    box.innerHTML = `<div class="gb-h">${icon('person')}<b>Face</b><span class="fw-who">…</span><span class="sp"></span>${cardDockBtn('facewin')}<button class="ib" data-fw="x" title="Close (Esc)">${icon('x')}</button></div>` +
      `<div class="fw-load">${busyBar('Making the head as Save will bake it…')}</div>`;
    box.querySelector('[data-fw="x"]').onclick = faceClose;
  } else {
    box.querySelector('.fw-note').innerHTML = busyBar('Making the head as Save will bake it…');
    box.querySelector('.fw-pane').innerHTML = '';
  }
  await faceLoad(true);
}
function busyBar(text){ return `<div class="fw-busy"><span>${esc(text)}</span><i><b></b></i></div>`; }

async function faceClose(){
  if (!(await fcLeave())) return;
  const box = $('facewin');
  if (box) box.classList.remove('on');
  FC.key = null; FC.d = null;
  if (FC.raf) cancelAnimationFrame(FC.raf), FC.raf = 0;
}

// (the face as the server has it now; keep: the camera stays where it was)
async function faceLoad(first){
  const key = FC.key, n = ++FC.seq;
  const d = await get('/api/face?key=' + encodeURIComponent(key)).catch(e => ({error: e.message}));
  if (n !== FC.seq || FC.key !== key) return;
  const box = $('facewin');
  if (d.error){
    const at = box.querySelector('.fw-note') || box.querySelector('.fw-load');
    if (at) at.textContent = d.error;
    return;
  }
  FC.d = d;
  if (FC.loc && FC.loc.key === key){
    const mine = !fcSame(FC.loc.cur, FC.loc.applied);    // (strokes of the window's own, not applied yet)
    FC.loc.applied = d.sculpt || null;           // (what the plugin's changes hold now: Undo or Import may have changed it)
    if (mine) d.sculpt = FC.loc.cur;             // (the window's own stay on show)
    else FC.loc.cur = d.sculpt || null;
  }
  FC.v = JSON.parse(JSON.stringify(d.value || {sliders: [], presets: null, skin: '', layers: []}));
  FC.weight = d.weight == null ? 50 : d.weight;
  faceDraw(!!first);
}

// ---------- the window ----------
function faceDraw(first){
  const d = FC.d, box = $('facewin');
  const who = `${d.name}${d.name !== d.edid ? ' · ' + d.edid : ''}`;
  if (!box.querySelector('.fw-body')){
    box.innerHTML = `<div class="gb-h">${icon('person')}<b>Face</b><span class="fw-who"></span><span class="sp"></span>` +
      `<button class="ib" data-fw="sheet" title="Character sheet">${icon('record')}</button>${cardDockBtn('facewin')}<button class="ib" data-fw="x" title="Close (Esc)">${icon('x')}</button></div>` +
      `<div class="fw-body"><div class="fw-view"><canvas></canvas><div class="fw-tools"></div><div class="fw-note"></div></div>` +
      `<div class="fw-side"><div class="fw-tabs">${FC_TABS.map(([k, l, ic]) => `<button class="fw-tab" data-tab="${k}" title="${l}">${icon(ic)}<span>${l}</span></button>`).join('')}</div><div class="fw-pane"></div></div></div>`;
    box.querySelector('[data-fw="x"]').onclick = faceClose;
    box.querySelector('[data-fw="sheet"]').onclick = () => characterSheet(FC.key);
    for (const t of box.querySelectorAll('.fw-tab')) t.onclick = () => { FC.tab = t.dataset.tab; localStorage.setItem('skyforge-face-tab', FC.tab); faceDraw(); };
    fcViewInit(box.querySelector('.fw-view'));
  }
  box.querySelector('.fw-who').textContent = who;
  box.querySelector('.fw-who').title = d.key;
  for (const t of box.querySelectorAll('.fw-tab')) t.classList.toggle('on', t.dataset.tab === FC.tab);
  fcTools();
  const note = box.querySelector('.fw-note');
  note.textContent = d.templated ? 'Its looks come from its template: the game draws that face, not this one' :
    !d.head ? 'No head to show: ' + (d.head_error || 'its parts couldn\'t be read') : '';
  const pane = box.querySelector('.fw-pane');
  const top = pane.scrollTop;
  ({shape: fcShape, parts: fcParts, skin: fcSkin, sculpt: fcSculptTab, import: fcImport}[FC.tab] || fcShape)(pane);
  pane.scrollTop = top;
  if (first !== undefined) fcHead(first);
}

// ---------- saving: one Undo each, the record's own fields through /api/record/edit ----------
async function fcSend(set, label, reload){
  const got = await post('/api/record/edit', {key: FC.key, set, label});
  if (got.error){ fail(got.error); return faceLoad(); }
  fcAfter(got, reload);
}
async function fcPost(path, body, reload = true){
  const got = await post(path, Object.assign({key: FC.key}, body));
  if (got.error){ fail(got.error); return null; }
  fcAfter(got, reload);
  return got;
}
function fcAfter(got, reload){
  if (got.edits) showEdits(got.edits);
  // (the Record panel and the character sheet send a field's whole value: they read the face again, so neither
  // writes back what it had before)
  clearTimeout(FC.sync);
  const key = FC.key;
  FC.sync = setTimeout(() => {
    if (S.recordShown === key) showRecord(key);
    if (CS.el && CS.key === key) characterSheet(CS.ref || CS.key, 'same');
    if (typeof redrawActors === 'function') redrawActors(key);
  }, 350);
  if (reload) faceLoad();
}
const fcFace = label => fcSend({NAM9: FC.v}, label);

// ---------- Shape: sliders, presets, weight ----------
function fcShape(pane){
  const d = FC.d, v = FC.v, num = x => (+x).toFixed(2);
  const pres = (d.head && d.head.presets) || {};
  let html = `<div class="fw-sub">Presets</div>` + d.presets.map(([name, label]) => {
    const have = pres[name] || [], cur = v.presets ? v.presets[name] : 0;
    return `<label class="fw-row" title="${esc(label)}: the race's chargen shape ${esc({nose: 'NoseType', eyes: 'EyesType', lips: 'LipType'}[name])} n (0: none)"><span>${esc(label)}</span>` +
      `<select data-pre="${name}"><option value="0">None</option>${have.map(n => `<option value="${n}" ${n === cur ? 'selected' : ''}>${n}</option>`).join('')}` +
      `${cur && !have.includes(cur) ? `<option value="${cur}" selected>${cur}</option>` : ''}</select></label>`;
  }).join('');
  html += `<div class="fw-sub">Body</div><div class="fw-sl" title="Weight (NAM7, 0-100): thinner below 100 (the head's neck fits the body). Double-click: back to 50">` +
    `<span>Weight</span><input type="range" min="0" max="100" step="1" value="${FC.weight}" data-w="1"><output>${Math.round(FC.weight)}</output></div>`;
  html += `<div class="fw-sub">Shape <button class="fw-link" data-zero="1" title="Every shape slider back to 0">All to 0</button></div>` + d.sliders.map(([label, gmst, lo, hi], k) =>
    `<div class="fw-sl" title="${esc(label)} (${esc(gmst)}): ${esc(lo)} (−1) to ${esc(hi)} (+1). Double-click: back to 0"><span>${esc(label)}</span>` +
    `<input type="range" min="-1" max="1" step="0.01" value="${v.sliders[k] || 0}" data-sl="${k}"><output>${num(v.sliders[k] || 0)}</output></div>`).join('');
  pane.innerHTML = html;
  for (const s of pane.querySelectorAll('[data-sl]')){
    const k = +s.dataset.sl, out = s.parentNode.querySelector('output'), label = d.sliders[k][0].toLowerCase();
    s.oninput = () => { v.sliders[k] = +s.value; out.textContent = num(s.value); fcMorph(); };
    s.onchange = () => { v.sliders[k] = +s.value; fcFace('Change ' + label); };
    s.ondblclick = () => { if (v.sliders[k]){ v.sliders[k] = 0; s.value = 0; out.textContent = num(0); fcMorph(); fcFace('Change ' + label); } };
  }
  const w = pane.querySelector('[data-w]'), wo = w.parentNode.querySelector('output');
  w.oninput = () => { FC.weight = +w.value; wo.textContent = Math.round(w.value); fcMorph(); };
  w.onchange = () => { FC.weight = +w.value; fcSend({'NAM7.weight': FC.weight}, 'Change weight'); };
  w.ondblclick = () => { FC.weight = 50; w.value = 50; wo.textContent = 50; fcMorph(); fcSend({'NAM7.weight': 50}, 'Change weight'); };
  for (const s of pane.querySelectorAll('[data-pre]')) s.onchange = () => {
    v.presets = Object.assign({nose: 0, eyes: 0, lips: 0}, v.presets || {}, {[s.dataset.pre]: +s.value});
    fcSend({NAM9: v}, 'Change ' + d.presets.find(p => p[0] === s.dataset.pre)[1].toLowerCase(), true);
  };
  pane.querySelector('[data-zero]').onclick = () => {
    if (!v.sliders.some(x => x)) return;
    v.sliders = v.sliders.map(() => 0); fcMorph(); fcShape(pane); fcFace('Shape sliders back to 0');
  };
}

// ---------- Parts: head parts, hair colour, complexion ----------
function fcParts(pane){
  const d = FC.d, ch = d.choices;
  if (!ch){ pane.innerHTML = '<div class="empty-note">It has no race: pick one on its character sheet first.</div>'; return; }
  const own = d.parts || [];
  let html = `<div class="fw-sub">Head parts made for its race (${d.female ? 'female' : 'male'})</div>`;
  html += FC_PART_TYPES.filter(t => (ch.choices[t] || []).length || own.some(k => ch.have[k] === t)).map(t => {
    const mine = own.find(k => ch.have[k] === t), def = ch.defaults.find(x => x.type === t);
    const opts = (ch.choices[t] || []).slice();
    if (mine && !opts.some(o => o.key === mine)) opts.unshift({key: mine, edid: mine, name: ''});
    return `<label class="fw-row"><span>${esc(ch.types[t])}</span><select data-type="${t}" title="${esc(ch.types[t])} (HDPT, its PNAM type ${t}); the race's own when none is picked">` +
      `<option value="">${def ? 'The race\'s: ' + esc(def.name || def.key) : 'None'}</option>` +
      opts.map(o => `<option value="${esc(o.key)}" ${mine === o.key ? 'selected' : ''}>${esc(o.name && o.name !== o.edid ? o.name + ' · ' + o.edid : o.edid)}</option>`).join('') + `</select></label>`;
  }).join('');
  const linkRow = (label, cur, list, path, tip) => {
    const k = Array.isArray(cur) ? cur[0] : cur, opts = (list || []).slice();
    if (k && !opts.some(o => o[0] === k)) opts.unshift([k, (cur && cur[1]) || k]);
    return `<label class="fw-row" title="${esc(tip)}"><span>${esc(label)}</span><select data-link="${path}"><option value="">${path === 'HCLF' ? 'The race\'s' : 'The race\'s default'}</option>` +
      opts.map(([key, name]) => `<option value="${esc(key)}" ${key === k ? 'selected' : ''}>${esc(name || key)}</option>`).join('') + `</select></label>`;
  };
  html += `<div class="fw-sub">Colour and skin</div>` +
    linkRow('Hair colour', d.hair, d.hairs, 'HCLF', 'HCLF: the hair, brows and beard are tinted with it (its colour x 2 in the baked head); the race\'s hair colours are listed') +
    linkRow('Complexion', d.complexion, d.faces, 'FTST', 'FTST: the face\'s texture set (normal, skin, detail maps); the race\'s face sets are listed');
  pane.innerHTML = html;
  for (const s of pane.querySelectorAll('select[data-type]')) s.onchange = () => {
    const t = +s.dataset.type, keep = own.filter(k => ch.have[k] !== t);
    fcSend({PNAM: s.value ? keep.concat([s.value]) : keep}, 'Change ' + ch.types[t].toLowerCase(), true);
  };
  for (const s of pane.querySelectorAll('select[data-link]')) s.onchange = () => {
    fcSend({[s.dataset.link]: s.value}, s.dataset.link === 'HCLF' ? 'Change hair colour' : 'Change complexion', true);
  };
}

// ---------- Skin: skin colour and tint layers ----------
function fcSkin(pane){
  const d = FC.d, v = FC.v, tints = (d.choices && d.choices.tints) || [];
  const layer = i => tints.find(t => t.index === i);
  const lname = i => { const t = layer(i); return t ? t.kind + (tints.filter(x => x.kind === t.kind).length > 1 ? ' ' + i : '') : 'Layer ' + i; };
  let html = `<div class="fw-sub">Skin</div><label class="fw-row" title="QNAM: the face tint starts from it; scars take it too"><span>Skin colour</span><input type="color" data-skin="1" value="${esc(v.skin || '#ffffff')}"></label>`;
  html += `<div class="fw-sub">Tint layers <em>${v.layers.length}</em></div>` + v.layers.map((t, j) => {
    const L = layer(t.index), pres = (L && L.presets) || [];
    return `<div class="fw-tint"><b title="${esc(lname(t.index) + (L && L.mask ? ' · ' + L.mask : ''))}">${esc(lname(t.index))}</b>` +
      `<input type="color" data-tc="${j}" value="${esc(t.color)}" title="Its colour">` +
      `<select data-tp="${j}" title="One of the race's colours for it, or its own"><option value="-1" ${t.preset === -1 ? 'selected' : ''}>Own colour</option>` +
      pres.map(p => `<option value="${p.index}" ${p.index === t.preset ? 'selected' : ''}>${esc(p.name || 'Preset ' + p.index)}</option>`).join('') +
      (t.preset !== -1 && !pres.some(p => p.index === t.preset) ? `<option value="${t.preset}" selected>Preset ${t.preset}</option>` : '') + `</select>` +
      `<input type="range" min="0" max="100" step="1" data-tv="${j}" value="${t.value}" title="How strong: ${t.value}"><output>${t.value}</output>` +
      `<button class="ib" data-trm="${j}" title="Take it out">${icon('x')}</button></div>`;
  }).join('');
  const free = tints.filter(t => !v.layers.some(x => x.index === t.index));
  if (free.length) html += `<select class="fw-add" data-tadd="1"><option value="">Add a tint layer…</option>${free.map(t => `<option value="${t.index}">${esc(lname(t.index))}</option>`).join('')}</select>`;
  pane.innerHTML = html;
  const save = label => fcFace(label);
  const sk = pane.querySelector('[data-skin]');
  sk.oninput = () => { v.skin = sk.value; fcTint(); };
  sk.onchange = () => { v.skin = sk.value; save('Change skin colour'); };
  for (const s of pane.querySelectorAll('[data-tc]')){
    const t = v.layers[+s.dataset.tc];
    s.oninput = () => { t.color = s.value; t.preset = -1; fcTint(); };     // (a colour of its own: no longer the race's preset)
    s.onchange = () => { t.color = s.value; t.preset = -1; save('Change ' + lname(t.index).toLowerCase()); fcSkin(pane); };
  }
  for (const s of pane.querySelectorAll('[data-tp]')) s.onchange = () => {
    const t = v.layers[+s.dataset.tp], p = ((layer(t.index) || {}).presets || []).find(x => x.index === +s.value);
    t.preset = +s.value;
    if (p && p.color) t.color = p.color;          // (a preset's colour is what the game reads: TINC is always it)
    fcTint(); save('Change ' + lname(t.index).toLowerCase()); fcSkin(pane);
  };
  for (const s of pane.querySelectorAll('[data-tv]')){
    const t = v.layers[+s.dataset.tv], out = s.parentNode.querySelector('output');
    s.oninput = () => { t.value = +s.value; out.textContent = s.value; fcTint(); };
    s.onchange = () => { t.value = +s.value; save('Change ' + lname(t.index).toLowerCase()); };
  }
  for (const b of pane.querySelectorAll('[data-trm]')) b.onclick = () => { const t = v.layers.splice(+b.dataset.trm, 1)[0]; fcTint(); save('Take out ' + lname(t.index).toLowerCase()); fcSkin(pane); };
  const add = pane.querySelector('[data-tadd]');
  if (add) add.onchange = () => {
    const L = layer(+add.value);
    if (!L) return;
    const p = L.presets[0];
    v.layers.push({index: L.index, color: (p && p.color) || L.color || '#ffffff', value: 100, preset: p ? p.index : -1});
    fcTint(); save('Add ' + lname(L.index).toLowerCase()); fcSkin(pane);
  };
}

// ---------- Sculpt ----------
function fcSculptTab(pane){
  const sc = FC.d.sculpt, face = fcFaceShape();
  const moved = sc ? sc.i.length : 0;
  const stale = sc && face && (sc.part !== face.name || sc.nv !== face.base.length / 3);
  pane.innerHTML = `<div class="fw-sub">Sculpt</div>` +
    `<p class="note">Pick Push, Pull or Smooth above the head and brush the face. Strokes stay in this window (its own Undo and Redo) until you Apply them; Save bakes them into the head. Brows, hairline, hair and beard follow the skin under them; the eyes don't.</p>` +
    `<div class="fw-row"><span>Moved</span><b>${moved ? moved + ' of ' + (face ? face.base.length / 3 : '?') + ' points' : 'Nothing yet'}</b></div>` +
    (stale ? `<p class="note fw-warn">${icon('warn')}It was sculpted on ${esc(sc.part)}; its face is now ${esc(face.name)}: the sculpting is left out at Save. Clear it or put the old face part back.</p>` : '') +
    `<div class="fw-btns">` +
    `<button data-sc="undo" ${fcLoc().past.length ? '' : 'disabled'} title="Take back the last stroke (Ctrl+Z with the mouse over the Face window)">${icon('undo')}Undo</button>` +
    `<button data-sc="redo" ${fcLoc().future.length ? '' : 'disabled'} title="Put back the stroke last undone (Ctrl+Y or Ctrl+Shift+Z with the mouse over the Face window)">${icon('redo')}Redo</button>` +
    `<button data-sc="clear" ${moved ? '' : 'disabled'} title="Take every sculpted point back (Undo brings it back)">${icon('revert')}Clear</button></div>` +
    `<div class="fw-btns"><button data-sc="apply" class="${fcPending() ? 'on' : ''}" ${fcPending() ? '' : 'disabled'} title="Put this sculpting into the plugin's changes (one Undo of Skyforge's); Save bakes it into the head">${icon('check')}Apply</button></div>` +
    (fcPending() ? `<p class="note fw-warn">${icon('info')}Not applied yet: only this window has it. Apply puts it in the plugin's changes; closing the window asks.</p>` : '') +
    `<div class="fw-sub">Keys</div><p class="note">Drag: brush · Ctrl+drag: the other way · Shift+drag: smooth · Right-drag: turn the head · Wheel: nearer, further · [ and ]: brush size · Ctrl+Z / Ctrl+Y: the sculpting's own Undo and Redo</p>`;
  pane.querySelector('[data-sc="undo"]').onclick = () => fcSculptStep(true);
  pane.querySelector('[data-sc="redo"]').onclick = () => fcSculptStep(false);
  pane.querySelector('[data-sc="clear"]').onclick = () => fcSculptLocal(null);
  pane.querySelector('[data-sc="apply"]').onclick = () => fcApply();
}

// ---------- Import ----------
function fcImport(pane){
  pane.innerHTML = `<div class="fw-sub">Copy a face</div>` +
    `<p class="note">Another character's face (any of the load order): shape, presets, skin, tint layers, head parts, hair colour, complexion, weight and sculpting.</p>` +
    `<label class="fw-check" title="Their face fits their race and sex: take those too. Off: only what fits any race (shape, presets, skin, weight; tint layers and head parts this race has)"><input type="checkbox" data-race="1" checked> Their race and sex too</label>` +
    `<div class="fw-btns"><button data-im="copy">${icon('search')}Copy from…</button></div>` +
    `<div class="fw-sub">Face file</div><p class="note">The face as a file of its own (JSON: its values, its parts and colours by editor ID), to keep or give to another character.</p>` +
    `<div class="fw-btns"><button data-im="out">${icon('save')}Save face file…</button><button data-im="in">${icon('folder')}Open face file…</button></div>` +
    `<div class="fw-sub">Head mesh</div><p class="note">A FaceGen head (.nif) made elsewhere for this race and sex: its face shape is fitted as sculpting (it must have as many points as this face part).</p>` +
    `<div class="fw-btns"><button data-im="nif">${icon('cube')}Fit a head mesh…</button></div>` +
    `<p class="note">RaceMenu and ECE presets (.jslot) aren't read: their format wasn't at hand to learn.</p>`;
  const race = () => pane.querySelector('[data-race]').checked;
  pane.querySelector('[data-im="copy"]').onclick = async e => {
    const from = await pickRecord(e.currentTarget, ['NPC_'], 'Copy the face of');
    if (!from) return;
    const got = await fcPost('/api/face/copy', {from, race: race()});
    if (got) toast('Face copied' + (got.left && got.left.length ? ': left out ' + got.left.join(', ') : ''));
  };
  pane.querySelector('[data-im="out"]').onclick = async () => {
    const p = await get('/api/face/preset?key=' + encodeURIComponent(FC.key)).catch(e => ({error: e.message}));
    if (p.error) return fail(p.error);
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(p, null, 1)], {type: 'application/json'}));
    a.download = (FC.d.edid || 'face').replace(/[^A-Za-z0-9_ -]/g, '_') + '.face.json';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  };
  const pickFile = accept => new Promise(done => {
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = accept;
    inp.onchange = () => done(inp.files[0] || null);
    inp.click();
  });
  pane.querySelector('[data-im="in"]').onclick = async () => {
    const f = await pickFile('.json,application/json');
    if (!f) return;
    let preset;
    try { preset = JSON.parse(await f.text()); } catch (e){ return fail('That file isn\'t a face file: ' + e.message); }
    const got = await fcPost('/api/face/preset', {preset, race: race()});
    if (got) toast('Face from ' + f.name + (got.left && got.left.length ? ': left out ' + got.left.join(', ') : ''));
  };
  pane.querySelector('[data-im="nif"]').onclick = async () => {
    const f = await pickFile('.nif');
    if (!f) return;
    const buf = new Uint8Array(await f.arrayBuffer());
    let bin = '';
    for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
    const got = await fcPost('/api/face/nif', {data: btoa(bin), name: f.name});
    if (got) toast(got.moved ? `Fitted ${f.name}: ${got.moved} points moved` : `${f.name} is this face as it stands: nothing to move`);
  };
}

// ---------- the head ----------
function fcViewInit(el){
  const cv = el.querySelector('canvas');
  try {
    FC.ren = new T.WebGLRenderer({canvas: cv, antialias: true, alpha: true});
  } catch (e){ el.querySelector('.fw-note').textContent = 'This browser can\'t draw 3D here'; return; }
  FC.ren.setPixelRatio(Math.min(2, devicePixelRatio || 1));
  FC.ren.setClearColor(0x000000, 0);
  FC.scene = new T.Scene();
  FC.scene.add(new T.AmbientLight(0xffffff, 0.55));
  FC.sun = new T.DirectionalLight(0xffffff, 0.75);
  FC.scene.add(FC.sun);
  FC.cam = new T.PerspectiveCamera(30, 1, 1, 1000);
  FC.cam.up.set(0, 0, 1);
  FC.group = new T.Group();
  FC.scene.add(FC.group);
  FC.ring = new T.Mesh(new T.RingGeometry(0.92, 1, 40), new T.MeshBasicMaterial({color: 0xe0b050, transparent: true, opacity: 0.8, depthTest: false, side: T.DoubleSide}));
  FC.ring.renderOrder = 10; FC.ring.visible = false;
  FC.scene.add(FC.ring);
  new ResizeObserver(() => fcSize()).observe(el);
  fcControls(cv);
}
function fcSize(){
  const el = FC.ren && FC.ren.domElement.parentNode;
  if (!el) return;
  const w = Math.max(50, el.clientWidth), h = Math.max(50, el.clientHeight);
  FC.ren.setSize(w, h, false);
  FC.ren.domElement.style.width = w + 'px'; FC.ren.domElement.style.height = h + 'px';
  FC.cam.aspect = w / h; FC.cam.updateProjectionMatrix();
  fcRender();
}
function fcCamera(){
  const c = FC.centre || new T.Vector3(0, 0, 0);
  const d = new T.Vector3(Math.sin(FC.yaw) * Math.cos(FC.pitch), Math.cos(FC.yaw) * Math.cos(FC.pitch), Math.sin(FC.pitch));   // (people face +y)
  FC.cam.position.copy(c).addScaledVector(d, FC.dist);
  FC.cam.lookAt(c);
  FC.sun.position.copy(FC.cam.position).add(new T.Vector3(8, -4, 14));
}
function fcRender(){
  if (!FC.ren || FC.raf) return;
  FC.raf = requestAnimationFrame(() => { FC.raf = 0; if (!FC.d) return; fcCamera(); FC.ren.render(FC.scene, FC.cam); });
}

// (the shapes made anew: on opening, and whenever the parts, presets or hair colour changed)
function fcHead(first){
  for (const m of FC.group.children.slice()){ FC.group.remove(m); m.geometry.dispose(); }
  FC.shapes = [];
  const h = FC.d.head;
  if (!h){ fcRender(); return; }
  for (const s of h.shapes){
    const g = new T.BufferGeometry();
    const nv = s.base.length / 3;
    g.setAttribute('position', new T.Float32BufferAttribute(new Float32Array(s.base), 3));
    if (s.uv && s.uv.length === nv * 2) g.setAttribute('uv', new T.Float32BufferAttribute(s.uv, 2));
    g.setIndex(s.i);
    let mat;
    if (s.face) mat = fcFaceMaterial(s.tex);
    else mat = material(s.tex, s.alpha, s.double, false, null, s.hair || null);
    const m = new T.Mesh(g, mat);
    m.matrixAutoUpdate = false;
    m.matrix.fromArray(s.m);
    m.matrixWorldNeedsUpdate = true;
    m.renderOrder = s.alpha === 'blend' ? 2 : 0;
    m.userData.s = s;
    FC.group.add(m);
    FC.shapes.push(m);
  }
  // (a follower's offsets are the face's, carried from the face's bone to its own)
  const fm = FC.shapes.find(m => m.userData.s.face);
  for (const m of FC.shapes){
    const s = m.userData.s;
    if (!fm || !s.follow) continue;
    const a = new T.Matrix3().setFromMatrix4(m.matrix), b = new T.Matrix3().setFromMatrix4(fm.matrix);
    s.carry = a.invert().multiply(b);
  }
  FC.group.updateMatrixWorld(true);
  FC.sc = fcSculptArray();
  fcMorph();
  if (first){
    const box = new T.Box3().setFromObject(fm || FC.group);
    FC.centre = box.getCenter(new T.Vector3());
    FC.dist = Math.max(20, box.getSize(new T.Vector3()).length() * 1.6);
  }
  fcTint();
}
function fcFaceShape(){ return FC.d && FC.d.head ? FC.d.head.shapes.find(s => s.face) : null; }
function fcFaceMesh(){ return (FC.shapes || []).find(m => m.userData.s.face); }

// (the sculpt as offsets of every face point, in the face shape's own coordinates; none when it was made on
// another face part)
function fcSculptArray(){
  const s = fcFaceShape();
  if (!s) return null;
  const nv = s.base.length / 3, a = new Float32Array(nv * 3), sc = FC.d.sculpt;
  if (sc && sc.part === s.name && sc.nv === nv) for (let n = 0; n < sc.i.length; n++) for (let c = 0; c < 3; c++) a[3 * sc.i[n] + c] = sc.d[3 * n + c];
  return a;
}

// every shape's positions: base + sliders + thinness (+ the sculpt on the face, and under what follows it)
function fcMorph(){
  if (!FC.shapes) return;
  const sl = FC.v.sliders || [], skinny = 1 - Math.max(0, Math.min(100, FC.weight)) / 100;
  const sc = FC.sc;
  for (const m of FC.shapes){
    const s = m.userData.s, p = m.geometry.attributes.position.array;
    p.set(s.base);
    const add = (mo, w) => {
      if (!mo || !w) return;
      const ix = mo.i, d = mo.d;
      for (let n = 0; n < ix.length; n++){ const v = 3 * ix[n]; p[v] += d[3 * n] * w; p[v + 1] += d[3 * n + 1] * w; p[v + 2] += d[3 * n + 2] * w; }
    };
    for (let k = 0; k < sl.length; k++){ const x = sl[k]; if (x > 0) add(s.morphs[k + '+'], x); else if (x < 0) add(s.morphs[k + '-'], -x); }
    add(s.morphs.skinny, skinny);
    if (sc && s.face) for (let i = 0; i < p.length; i++) p[i] += sc[i];
    else if (sc && s.follow && s.carry){
      const e = s.carry.elements, f = s.follow;
      for (let k = 0; k < f.length; k++){
        const v = f[k]; if (v < 0) continue;
        const x = sc[3 * v], y = sc[3 * v + 1], z = sc[3 * v + 2];
        if (!x && !y && !z) continue;
        p[3 * k] += e[0] * x + e[3] * y + e[6] * z; p[3 * k + 1] += e[1] * x + e[4] * y + e[7] * z; p[3 * k + 2] += e[2] * x + e[5] * y + e[8] * z;
      }
    }
    m.geometry.attributes.position.needsUpdate = true;
    m.geometry.computeVertexNormals();
    m.geometry.computeBoundingSphere();
  }
  fcRender();
}

// ---------- the face's tint, composed as facegen.tint makes it: the skin colour, then each layer over it where the
// race's mask for it shows (mask x strength / 100), in the character's order ----------
function fcTintInit(){
  if (FC.rt) return;
  FC.rt = new T.WebGLRenderTarget(512, 512, {depthBuffer: false});
  FC.tScene = new T.Scene();
  FC.tCam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 2);
  FC.tCam.position.z = 1;
  FC.tGeo = new T.PlaneGeometry(2, 2);
}
async function fcTint(){
  if (!FC.ren || !FC.d) return;
  fcTintInit();
  const v = FC.v, masks = (FC.d.head && FC.d.head.masks) || {}, n = ++FC.tseq;
  const want = v.layers.filter(t => masks[t.index] && t.value > 0);
  const tex = await Promise.all(want.map(t => texture(masks[t.index]).catch(() => null)));
  if (n !== FC.tseq) return;
  for (const m of FC.tScene.children.slice()){ FC.tScene.remove(m); m.material.dispose(); }
  want.forEach((t, j) => {
    if (!tex[j]) return;
    const mat = new T.ShaderMaterial({transparent: true, depthTest: false, depthWrite: false,
      uniforms: {mask: {value: tex[j]}, color: {value: new T.Color(t.color)}, k: {value: Math.min(100, t.value) / 100}},
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: 'uniform sampler2D mask; uniform vec3 color; uniform float k; varying vec2 vUv; void main(){ gl_FragColor = vec4(color, texture2D(mask, vUv).r * k); }'});
    const q = new T.Mesh(FC.tGeo, mat);
    q.renderOrder = j;
    FC.tScene.add(q);
  });
  FC.tScene.background = new T.Color(v.skin || '#808080');
  FC.ren.setRenderTarget(FC.rt);
  FC.ren.render(FC.tScene, FC.tCam);
  FC.ren.setRenderTarget(null);
  fcRender();
}
// (the face: its diffuse texture, the tint over it as the game's FaceGen skin shader blends them: a soft light,
// base² + 2·tint·base·(1 − base); the detail map isn't used, so this is near the game, not the same)
function fcFaceMaterial(tex){
  fcTintInit();
  const m = new T.MeshLambertMaterial({color: 0xffffff});
  m.onBeforeCompile = sh => {
    sh.uniforms.tintMap = {value: FC.rt.texture};
    sh.fragmentShader = 'uniform sampler2D tintMap;\n' + sh.fragmentShader.replace('#include <map_fragment>',
      '#include <map_fragment>\n#ifdef USE_MAP\n vec3 fcT = texture2D(tintMap, vUv).rgb; vec3 fcB = diffuseColor.rgb;\n diffuseColor.rgb = fcB * fcB + 2.0 * fcT * fcB * (1.0 - fcB);\n#endif');
  };
  m.customProgramCacheKey = () => 'skyforge-face';
  if (tex) texture(tex).then(t => { if (t){ m.map = t; m.needsUpdate = true; fcRender(); } });
  return m;
}

// ---------- turning the head, and the brush ----------
function fcTools(){
  const box = $('facewin'), el = box && box.querySelector('.fw-tools');
  if (!el) return;
  const t = (k, ic, label, tip) => `<button class="${FC.tool === k ? 'on' : ''}" data-tool="${k}" title="${esc(tip)}">${icon(ic)}${label}</button>`;
  el.innerHTML = t('turn', 'turn', 'Turn', 'Drag turns the head, the wheel brings it nearer') + t('push', 'plus', 'Push', 'Brush the face outwards (Ctrl: inwards)') +
    t('pull', 'down', 'Pull', 'Brush the face inwards (Ctrl: outwards)') + t('smooth', 'layers', 'Smooth', 'Even out the brushed surface') +
    `<span class="fw-brush" ${FC.tool === 'turn' ? 'hidden' : ''}><label title="Brush size (units; [ and ])">Size <input type="range" min="0.3" max="6" step="0.1" value="${FC.radius}" data-br="radius"></label>` +
    `<label title="How much each stroke moves">Strength <input type="range" min="0.05" max="1" step="0.05" value="${FC.strength}" data-br="strength"></label>` +
    `<label title="Both sides of the face at once"><input type="checkbox" data-br="mirror" ${FC.mirror ? 'checked' : ''}>Mirror</label></span>`;
  for (const b of el.querySelectorAll('[data-tool]')) b.onclick = () => { FC.tool = b.dataset.tool; fcTools(); FC.ring.visible = false; fcRender(); };
  for (const s of el.querySelectorAll('[data-br]')) s.oninput = () => {
    const k = s.dataset.br;
    if (k === 'mirror') FC.mirror = s.checked, localStorage.setItem('skyforge-face-mirror', s.checked ? 'on' : 'off');
    else FC[k] = +s.value, localStorage.setItem('skyforge-face-' + k, s.value);
  };
}
function fcHit(e){
  const fm = fcFaceMesh();
  if (!fm) return null;
  const r = FC.ren.domElement.getBoundingClientRect();
  const ray = new T.Raycaster();
  ray.setFromCamera(new T.Vector2((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1), FC.cam);
  const hit = ray.intersectObject(fm, false)[0];
  return hit || null;
}
function fcRing(hit){
  if (!hit || FC.tool === 'turn'){ FC.ring.visible = false; return fcRender(); }
  const n = hit.face ? hit.face.normal.clone().transformDirection(hit.object.matrixWorld) : new T.Vector3(0, -1, 0);
  FC.ring.position.copy(hit.point).addScaledVector(n, 0.05);
  FC.ring.lookAt(hit.point.clone().add(n));
  FC.ring.scale.setScalar(FC.radius);
  FC.ring.visible = true;
  fcRender();
}
// one dab of the brush where the ray met the face (local: in the face shape's own coordinates)
function fcDab(hit, how){
  const fm = fcFaceMesh(), s = fm.userData.s, sc = FC.sc;
  const inv = new T.Matrix4().copy(fm.matrix).invert();
  const at = hit.point.clone().applyMatrix4(inv);
  const pos = fm.geometry.attributes.position.array, nor = fm.geometry.attributes.normal.array;
  const r = FC.radius, r2 = r * r, k = FC.strength;
  const centres = [at];
  if (FC.mirror && Math.abs(at.x) > r * 0.25) centres.push(new T.Vector3(-at.x, at.y, at.z));
  FC.adj = FC.adj || fcNeighbours(s);
  const nv = pos.length / 3, moved = FC.stroke;
  for (const c of centres){
    for (let v = 0; v < nv; v++){
      const dx = pos[3 * v] - c.x, dy = pos[3 * v + 1] - c.y, dz = pos[3 * v + 2] - c.z, d2 = dx * dx + dy * dy + dz * dz;
      if (d2 > r2) continue;
      const f = Math.pow(1 - d2 / r2, 2) * k;
      if (how === 'smooth'){
        const nb = FC.adj[v]; if (!nb.length) continue;
        let ax = 0, ay = 0, az = 0;
        for (const u of nb){ ax += pos[3 * u]; ay += pos[3 * u + 1]; az += pos[3 * u + 2]; }
        ax /= nb.length; ay /= nb.length; az /= nb.length;
        sc[3 * v] += (ax - pos[3 * v]) * f * 0.5; sc[3 * v + 1] += (ay - pos[3 * v + 1]) * f * 0.5; sc[3 * v + 2] += (az - pos[3 * v + 2]) * f * 0.5;
      } else {
        const sgn = how === 'push' ? 1 : -1, step = 0.12 * sgn * f;
        sc[3 * v] += nor[3 * v] * step; sc[3 * v + 1] += nor[3 * v + 1] * step; sc[3 * v + 2] += nor[3 * v + 2] * step;
      }
      moved.add(v);
    }
  }
  // (points the same place on a seam move together: the face's UV seams split them)
  for (const grp of FC.adj.same) {
    let any = false; for (const v of grp) if (moved.has(v)) { any = true; break; }
    if (!any) continue;
    let x = 0, y = 0, z = 0; for (const v of grp){ x += sc[3 * v]; y += sc[3 * v + 1]; z += sc[3 * v + 2]; }
    x /= grp.length; y /= grp.length; z /= grp.length;
    for (const v of grp){ sc[3 * v] = x; sc[3 * v + 1] = y; sc[3 * v + 2] = z; }
  }
  fcMorph();
}
// (each face point's neighbours along the triangles; points at the same place (seams) count as one)
function fcNeighbours(s){
  const nv = s.base.length / 3, key = v => s.base.slice(3 * v, 3 * v + 3).map(x => Math.round(x * 1000)).join(',');
  const byPlace = new Map();
  for (let v = 0; v < nv; v++){ const k = key(v); if (!byPlace.has(k)) byPlace.set(k, []); byPlace.get(k).push(v); }
  const rep = new Int32Array(nv);
  const same = [];
  for (const grp of byPlace.values()){ for (const v of grp) rep[v] = grp[0]; if (grp.length > 1) same.push(grp); }
  const sets = Array.from({length: nv}, () => new Set());
  for (let t = 0; t < s.i.length; t += 3){
    const a = s.i[t], b = s.i[t + 1], c = s.i[t + 2];
    for (const [x, y] of [[a, b], [b, c], [c, a]]){
      for (const u of byPlace.get(key(x))) sets[u].add(rep[y]);
      for (const u of byPlace.get(key(y))) sets[u].add(rep[x]);
    }
  }
  const adj = sets.map(x => [...x]);
  adj.same = same;
  return adj;
}
async function fcStrokeEnd(how){
  const s = fcFaceShape(), sc = FC.sc;
  if (!s || !FC.stroke || !FC.stroke.size) return;
  FC.stroke = null;
  const i = [], d = [];
  for (let v = 0; v < sc.length / 3; v++){
    const x = sc[3 * v], y = sc[3 * v + 1], z = sc[3 * v + 2];
    if (Math.abs(x) > 1e-5 || Math.abs(y) > 1e-5 || Math.abs(z) > 1e-5){ i.push(v); d.push(+x.toFixed(5), +y.toFixed(5), +z.toFixed(5)); }
  }
  const sculpt = i.length ? {part: s.name, nv: s.base.length / 3, i, d} : null;
  fcSculptLocal(sculpt);
}

// ---------- sculpting on its own until it's applied (the owner, 5 Dec 2026) ----------
// "This should work on its own till you commit it, and have its own undo buffer that clears when the window closes."
// Strokes change only the Face window: its own Undo and Redo step through them (buttons; Ctrl+Z / Ctrl+Y with the mouse
// over the window), Apply puts the sculpting into the plugin's changes as one step of Skyforge's Undo. Closing the
// window with sculpting not applied asks Apply or Throw away; Save applies it first. FC.loc: {key, applied, cur, past,
// future}, made when a face opens, gone when the window closes.
function fcLoc(){
  if (!FC.loc || FC.loc.key !== FC.key) FC.loc = {key: FC.key, applied: FC.d ? FC.d.sculpt || null : null, cur: FC.d ? FC.d.sculpt || null : null, past: [], future: []};
  return FC.loc;
}
const fcSame = (a, b) => JSON.stringify(a || null) === JSON.stringify(b || null);
function fcPending(){ return !!(FC.loc && FC.loc.key === FC.key && !fcSame(FC.loc.cur, FC.loc.applied)); }
function fcShowSculpt(){
  FC.d.sculpt = FC.loc.cur;
  FC.sc = fcSculptArray();
  fcMorph();
  if (FC.tab === 'sculpt') faceDraw();
}
function fcSculptLocal(sculpt){
  const L = fcLoc();
  L.past.push(L.cur);
  if (L.past.length > 300) L.past.shift();
  L.future = [];
  L.cur = sculpt;
  fcShowSculpt();
}
function fcSculptStep(back){
  const L = fcLoc(), from = back ? L.past : L.future, to = back ? L.future : L.past;
  if (!from.length){ toast(back ? 'Nothing to undo in the sculpting' : 'Nothing to redo in the sculpting'); return; }
  to.push(L.cur);
  L.cur = from.pop();
  fcShowSculpt();
}
async function fcApply(){
  const L = fcLoc();
  if (!fcPending()) return true;
  const got = await fcPost('/api/face/sculpt', {sculpt: L.cur, label: L.cur ? 'Sculpt the face' : 'Clear the sculpting'}, false);
  if (!got) return false;
  L.applied = L.cur;
  if (FC.tab === 'sculpt') faceDraw();
  if (typeof redrawActors === 'function') redrawActors(FC.key);    // (the Render Window shows the applied face at once)
  return true;
}
// (closing, or opening another face: unapplied sculpting asked about first; false = stay)
async function fcLeave(){
  if (!fcPending()) { FC.loc = null; return true; }
  const box = document.createElement('div');
  box.innerHTML = '<p>The sculpting on this face isn\'t applied yet. Apply it to the plugin\'s changes, or throw it away?</p>';
  const got = await dialog({title: 'Sculpting not applied', body: box, buttons: [['Cancel', null], ['Throw away', () => 'throw'], ['Apply', () => 'apply', true]]});
  if (!got) return false;
  if (got === 'apply' && !(await fcApply())) return false;
  FC.loc = null;
  return true;
}
function fcControls(cv){
  let drag = null;
  cv.addEventListener('contextmenu', e => e.preventDefault());
  cv.addEventListener('pointerdown', e => {
    if (!FC.d) return;
    cv.setPointerCapture(e.pointerId);
    const brush = FC.tool !== 'turn' && e.button === 0;
    if (brush){
      const hit = fcHit(e);
      if (!hit) { drag = {turn: true, x: e.clientX, y: e.clientY}; return; }
      const how = e.shiftKey || FC.tool === 'smooth' ? 'smooth' : (FC.tool === 'push') !== e.ctrlKey ? 'push' : 'pull';
      drag = {brush: how};
      FC.stroke = new Set();
      fcDab(hit, how);
      fcRing(hit);
    } else drag = {turn: true, x: e.clientX, y: e.clientY};
  });
  cv.addEventListener('pointermove', e => {
    if (!FC.d) return;
    if (drag && drag.turn){
      FC.yaw -= (e.clientX - drag.x) * 0.01;
      FC.pitch = Math.max(-1.4, Math.min(1.4, FC.pitch + (e.clientY - drag.y) * 0.01));
      drag.x = e.clientX; drag.y = e.clientY;
      return fcRender();
    }
    if (FC.tool === 'turn') return;
    const hit = fcHit(e);
    fcRing(hit);
    if (drag && drag.brush && hit) fcDab(hit, drag.brush);
  });
  const up = e => {
    if (!drag) return;
    const how = drag.brush;
    drag = null;
    if (how) fcStrokeEnd(how);
  };
  cv.addEventListener('pointerup', up);
  cv.addEventListener('pointercancel', up);
  cv.addEventListener('pointerleave', () => { if (!drag){ FC.ring.visible = false; fcRender(); } });
  cv.addEventListener('wheel', e => { e.preventDefault(); FC.dist = Math.max(8, Math.min(200, FC.dist * (e.deltaY > 0 ? 1.1 : 0.9))); fcRender(); }, {passive: false});
}

// ---------- the ways in: right-click a person, the Object Window, the character sheet, the menu, Shift+J ----------
function faceTarget(){
  const one = W.sel.length === 1 ? W.sel[0].userData.thing : null;
  return one && (one.actor || one.type === 'NPC_') ? one.key : null;
}
{
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const k = faceTarget();
    if (k){
      const at = E.findIndex(x => x.label === 'Character sheet');
      E.splice(at >= 0 ? at + 1 : 0, 0, {label: 'Face…', icon: 'person', quick: true, key: 'Shift+J', run: () => faceOpen(k)});
    }
    return E;
  };
  const _rec = recordEntries;
  recordEntries = (key, edid) => {
    const E = _rec(key, edid);
    if (S.kind === 'NPC_') E.splice(2, 0, {label: 'Face…', icon: 'person', quick: true, run: () => faceOpen(key)});
    return E;
  };
  // (the sculpting's own Undo and Redo, before Skyforge's: with the mouse over the Face window on its Sculpt tab)
  addEventListener('keydown', e => {
    const box = $('facewin');
    if (!FC.key || !box || !box.classList.contains('on') || !box.matches(':hover') || FC.tab !== 'sculpt') return;
    if (typing(e) || document.querySelector('.dlg-back') || !(e.ctrlKey || e.metaKey) || e.altKey) return;
    const k = (e.key || '').toLowerCase();
    if (k !== 'z' && k !== 'y') return;
    e.preventDefault(); e.stopImmediatePropagation();
    fcSculptStep(k === 'z' && !e.shiftKey);
  }, true);
  // (Save and Save As apply sculpting the window hasn't applied yet, so it isn't left out of the file)
  for (const name of ['save', 'saveAs']){
    if (typeof window[name] !== 'function') continue;
    const was = window[name];
    window[name] = async (...a) => { if (fcPending() && !(await fcApply())) return; return was(...a); };
  }
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    const box = $('facewin');
    if (e.key === 'Escape' && box && box.classList.contains('on') && box.contains(document.activeElement)){ faceClose(); return; }
    if (FC.key && box && box.matches(':hover') && (e.key === '[' || e.key === ']')){
      FC.radius = Math.max(0.3, Math.min(6, FC.radius * (e.key === ']' ? 1.15 : 1 / 1.15)));
      localStorage.setItem('skyforge-face-radius', FC.radius); fcTools(); return;
    }
    if (e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey && (e.key || '').toLowerCase() === 'j'){
      const k = faceTarget() || (CS.el && CS.rec && CS.rec.type === 'NPC_' ? CS.key : null);
      if (!k) return toast('Pick a person first: then Shift+J opens their face');
      e.preventDefault(); faceOpen(k);
    }
  });
  // (after Undo or Redo the face is read again)
  const _undo = undoRedo;
  undoRedo = async which => {
    await _undo(which);
    if (FC.key && $('facewin') && $('facewin').classList.contains('on')) faceLoad();
  };
  const world = MENUS.find(m => m[0] === 'World');
  if (world) world[1].push({label: 'Face…', key: 'Shift+J', run: () => { const k = faceTarget(); if (k) faceOpen(k); else toast('Pick a person first: then Face… opens their face'); }});
  // (menus.js puts it in the Character menu: MENU_PLAN)
}

// (F1's sheet: the Face window's keys, after the Ground card's)
{
  const at = KEY_SHEET.findIndex(g => g[0] === 'The Ground card');
  KEY_SHEET.splice(at >= 0 ? at + 1 : KEY_SHEET.length, 0, ['The Face window', [['Shift+J', 'The picked person: their face'],
    ['Drag', 'Turn the head; with Push, Pull, Smooth: brush the face'], ['Ctrl+drag', 'The other way (pull, push)'],
    ['Shift+drag', 'Smooth'], ['Right-drag', 'Turn the head'], ['[ ]', 'Brush size'], ['Dbl-click a slider', 'Back to 0']]]);
}

// (kept inside the Render Window when it gets smaller: docks opened, the window made smaller)
function fcKeepIn(){
  const box = $('facewin');
  if (!box || !box.classList.contains('on') || (CARDWIN.facewin && CARDWIN.facewin.docked)) return;
  const home = box.parentNode.getBoundingClientRect(), r = box.getBoundingClientRect();
  const x = Math.max(0, Math.min(r.left - home.left, home.width - r.width - 8));
  const y = Math.max(0, Math.min(r.top - home.top, home.height - r.height - 8));
  if (Math.abs(x - (r.left - home.left)) > 1 || Math.abs(y - (r.top - home.top)) > 1) Object.assign(box.style, {left: x + 'px', top: y + 'px', right: 'auto'});
}
new ResizeObserver(fcKeepIn).observe($('render'));

// (the Face window and the character sheet over each other: the one used last is on top)
addEventListener('pointerdown', e => {
  const box = $('facewin');
  if (!box || !e.target.closest) return;
  if (box.contains(e.target)) box.classList.add('fw-top');
  else if (e.target.closest('.csheet')) box.classList.remove('fw-top');
}, true);

// the character sheet's Looks tab: a button to the Face window
{
  const _tab = csTab;
  csTab = async box => {
    await _tab(box);
    const tabs = SHEETS[CS.rec.type], tab = tabs.find(t => t[0] === CS.tab[CS.rec.type]) || tabs[0];
    if (tab[0] === 'looks' && CS.rec.type === 'NPC_' && box.isConnected && !box.querySelector('.fw-open')){
      const b = document.createElement('div');
      b.className = 'fw-open';
      b.innerHTML = `<button title="Sliders, presets, tint, sculpting and a live head (Shift+J)">${icon('person')}Face…</button>`;
      b.querySelector('button').onclick = () => faceOpen(CS.key);
      box.insertBefore(b, box.firstChild);
    }
  };
}
