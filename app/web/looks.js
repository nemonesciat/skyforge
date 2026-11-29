// ---------- a character's face in plain words (schema.py kind 'face', path NAM9), and what they move with ----------
// Face: the 18 shape sliders (NAM9, -1..1, each with its two ends named), the nose / eyes / mouth presets (NAMA), the
// skin colour (QNAM) and the tint layers (TINI TINC TINV TIAS: the race's layer, its colour or one of the race's
// presets for it, how strong). Every change is one Undo; Save makes the FaceGen head again from them (facegen.py).
// Animations (the sheet's tab, characters and races): the race's skeleton and behaviour graph for the sex, the race
// whose attacks it uses, its AI packages' idles, idles whose conditions name it, and its behaviour graph's idle tree
// (server animations, GET /api/animations). The .hkx files themselves aren't read.
const LK = {race: {}};

async function lkRaceTints(r){
  const val = k => (r.plain.find(f => f.path === k) || {}).value;
  const race = val('RNAM'), female = val('ACBS.flags') & 1 ? 1 : 0;
  if (!race) return [];
  const k = race + '|' + female;
  if (!LK.race[k]) LK.race[k] = get(`/api/race/headparts?race=${encodeURIComponent(race)}&female=${female}`).then(h => h.tints || []).catch(() => []);
  return LK.race[k];
}

RP_KINDS.face = async (el, f, r, send1) => {
  const v = JSON.parse(JSON.stringify(f.value));
  const save = label => send1({[f.path]: v}, label);
  const num = x => (+x).toFixed(2);
  const tints = await lkRaceTints(r);
  const layer = i => tints.find(t => t.index === i);
  const lname = i => { const t = layer(i); return t ? t.kind + (tints.filter(x => x.kind === t.kind).length > 1 ? ' ' + i : '') : 'Layer ' + i; };
  const sub = (label, n) => `<div class="lk-sub">${label}${n !== undefined ? ` <em>${n}</em>` : ''}</div>`;
  let html = sub('Shape') + f.sliders.map(([label, lo, hi], k) =>
    `<div class="lk-sl" title="${esc(label)}: ${esc(lo)} (−1) to ${esc(hi)} (+1). Double-click: back to 0"><span>${esc(label)}</span><em>${esc(lo)}</em>` +
    `<input type="range" min="-1" max="1" step="0.01" value="${v.sliders[k]}" data-sl="${k}"><em>${esc(hi)}</em><output>${num(v.sliders[k])}</output></div>`).join('');
  html += sub('Presets') + `<div class="lk-pre">` + f.presets.map(([name, label]) =>
    `<label title="${esc(label)} preset: the race's chargen shape ${esc(label)}Type n">${esc(label)} <input type="number" step="1" min="-1" data-pre="${name}" value="${v.presets ? v.presets[name] : ''}" placeholder="none"></label>`).join('') + `</div>`;
  html += sub('Skin') + `<div class="lk-row"><span>Skin colour</span><input type="color" class="rp-color" data-skin="1" value="${esc(v.skin || '#ffffff')}" title="${esc(v.skin || 'none')}"></div>`;
  html += sub('Tint layers', v.layers.length) + v.layers.map((t, j) => {
    const L = layer(t.index), pres = (L && L.presets) || [];
    return `<div class="lk-tint"><b title="${esc(lname(t.index) + (L && L.mask ? ' · ' + L.mask : ''))}">${esc(lname(t.index))}</b>` +
      `<input type="color" class="rp-color" data-tc="${j}" value="${esc(t.color)}" title="${esc(t.color)}">` +
      `<select data-tp="${j}" title="One of the race's colours for this layer, or a colour of its own"><option value="-1" ${t.preset === -1 ? 'selected' : ''}>Own colour</option>` +
      pres.map(p => `<option value="${p.index}" ${p.index === t.preset ? 'selected' : ''}>${esc(p.name || 'Preset ' + p.index)}</option>`).join('') +
      (t.preset !== -1 && !pres.some(p => p.index === t.preset) ? `<option value="${t.preset}" selected>Preset ${t.preset}</option>` : '') + `</select>` +
      `<input type="number" min="0" max="100" step="1" data-tv="${j}" value="${t.value}" title="How strong (0-100)">` +
      `<button class="ib" data-trm="${j}" title="Take it out">${icon('x')}</button></div>`;
  }).join('');
  const free = tints.filter(t => !v.layers.some(x => x.index === t.index));
  if (free.length) html += `<select class="lk-add" data-tadd="1"><option value="">Add a tint layer…</option>${free.map(t => `<option value="${t.index}">${esc(lname(t.index))}</option>`).join('')}</select>`;
  el.innerHTML = `<div class="lk">${html}</div>`;
  for (const s of el.querySelectorAll('[data-sl]')){
    const k = +s.dataset.sl, out = s.parentNode.querySelector('output');
    s.oninput = () => { out.textContent = num(s.value); };
    s.onchange = () => { v.sliders[k] = +s.value; save('Change ' + f.sliders[k][0].toLowerCase()); };
    s.ondblclick = () => { if (v.sliders[k]){ v.sliders[k] = 0; save('Change ' + f.sliders[k][0].toLowerCase()); } };
  }
  for (const s of el.querySelectorAll('[data-pre]')) s.onchange = () => {
    if (s.value === '' || isNaN(+s.value)) return;
    v.presets = Object.assign({nose: 0, eyes: 0, lips: 0}, v.presets || {}, {[s.dataset.pre]: Math.round(+s.value)});
    save('Change ' + f.presets.find(p => p[0] === s.dataset.pre)[1].toLowerCase() + ' preset');
  };
  el.querySelector('[data-skin]').onchange = e => { v.skin = e.target.value; save('Change skin colour'); };
  for (const s of el.querySelectorAll('[data-tc]')) s.onchange = () => { const t = v.layers[+s.dataset.tc]; t.color = s.value; t.preset = -1; save('Change ' + lname(t.index).toLowerCase()); };
  for (const s of el.querySelectorAll('[data-tp]')) s.onchange = () => {
    const t = v.layers[+s.dataset.tp], p = ((layer(t.index) || {}).presets || []).find(x => x.index === +s.value);
    t.preset = +s.value;
    if (p && p.color) t.color = p.color;          // (a preset's colour is what the game reads: TINC is always it)
    save('Change ' + lname(t.index).toLowerCase());
  };
  for (const s of el.querySelectorAll('[data-tv]')) s.onchange = () => { const t = v.layers[+s.dataset.tv]; t.value = Math.max(0, Math.min(100, Math.round(+s.value) || 0)); save('Change ' + lname(t.index).toLowerCase()); };
  for (const b of el.querySelectorAll('[data-trm]')) b.onclick = () => { const t = v.layers.splice(+b.dataset.trm, 1)[0]; save('Take out ' + lname(t.index).toLowerCase()); };
  const add = el.querySelector('[data-tadd]');
  if (add) add.onchange = () => {
    const L = layer(+add.value);
    if (!L) return;
    const p = L.presets[0];
    v.layers.push({index: L.index, color: (p && p.color) || L.color || '#ffffff', value: 100, preset: p ? p.index : -1});
    save('Add ' + lname(L.index).toLowerCase());
  };
};

// ---------- the Animations tab ----------
CS_DRAW.anims = async box => {
  box.innerHTML = '<div class="empty-note">Looking up animations…</div>';
  const a = await get('/api/animations?key=' + encodeURIComponent(CS.key)).catch(e => ({error: e.message}));
  if (!box.isConnected) return;
  if (a.error){ box.innerHTML = `<div class="empty-note">${esc(a.error)}</div>`; return; }
  const go = x => x ? `<a data-go="${esc(x.key)}" title="${esc(x.key)}">${esc(x.name || x.edid || x.key)}</a>` : '<em>none</em>';
  const idle = x => `<a data-go="${esc(x.key)}" title="${esc(x.file)} · event ${esc(x.event)}">${esc(x.edid)}</a>`;
  const sub = (ico, label, n) => `<div class="cs-sub">${icon(ico)}${label}${n !== undefined ? ` <em>${n}</em>` : ''}</div>`;
  const file = x => `<div class="lk-row"><span>${a.type === 'RACE' ? (x.sex === 'male' ? 'Male' : 'Female') : 'File'}</span><code title="meshes\\${esc(x.path)}">${esc(x.path)}</code>` +
    `${x.found ? '' : `<em class="lk-miss" title="Not in Data or the archives">missing</em>`}</div>`;
  let html = (a.type === 'NPC_' ? `<div class="lk-row"><span>Race</span>${go(a.race)}</div>` : '') +
    sub('person', 'Skeleton') + (a.skeleton.length ? a.skeleton.map(file).join('') : '<div class="lk-none">None named</div>') +
    sub('layers', 'Behaviour graph') + (a.behaviour.length ? a.behaviour.map(file).join('') : '<div class="lk-none">None named</div>') +
    sub('star', 'Attacks') + `<div class="lk-row"><span>Attack animations</span>${a.own_attacks ? a.own_attacks + ' of its own' : a.attacks + (a.type === 'NPC_' ? ' (its race\'s)' : '')}</div>` +
    (a.attacks_from ? `<div class="lk-row"><span>Attacks from</span>${go(a.attacks_from)}</div>` : '');
  if (a.type === 'NPC_'){
    const withIdles = a.packages.filter(p => p.idles.length);
    html += sub('info', 'Idles its AI packages play', withIdles.reduce((n, p) => n + p.idles.length, 0)) +
      (withIdles.length ? withIdles.map(p => `<div class="lk-pk">${go(p)}<div class="lk-ids">${p.idles.map(idle).join('')}</div></div>`).join('')
        : `<div class="lk-none">None of its ${a.packages.length} packages names idles (sandboxing and furniture pick their own)</div>`) +
      sub('person', 'Idles only they play', a.own.length) +
      (a.own.length ? `<div class="lk-ids">${a.own.map(idle).join('')}</div>` : '<div class="lk-none">No idle\'s conditions name them</div>');
  }
  const g = a.graph;
  html += sub('play', 'Idle tree of its behaviour graph', g.count) +
    (g.count ? `<div class="lk-row"><span>Folder</span><code>${esc(g.folder.join(', '))}</code></div>` +
      `<input class="lk-find" placeholder="Find among the ${g.roots.length} top idles">` +
      `<div class="lk-ids lk-roots">${g.roots.map(idle).join('')}</div>` : '<div class="lk-none">No idles for it</div>') +
    `<p class="note">Animation files (.hkx) aren't read here: these are the records that name them.</p>`;
  box.innerHTML = html;
  const find = box.querySelector('.lk-find');
  if (find) find.oninput = () => {
    const q = find.value.toLowerCase();
    for (const x of box.querySelectorAll('.lk-roots a')) x.style.display = !q || x.textContent.toLowerCase().includes(q) || x.title.toLowerCase().includes(q) ? '' : 'none';
  };
};
