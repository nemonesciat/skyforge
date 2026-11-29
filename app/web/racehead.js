// ---------- a race's head data in plain fields (schema.py kind 'racehead'), and a character's head parts by its race ----------
// The race sheet's Head tab: for the male or female head, the head parts it starts with, its race presets (the
// faces chargen offers), hair colours, face texture sets and the default one, and its tint layers (mask, kind,
// default colour, colour presets with their amounts). Morph presets are kept as they are. Each change is one Undo.
// The character sheet's Looks tab: a choice for each kind of head part from the parts made for its race and sex
// (as the Creation Kit lists them: server race_head_parts); the race's own stands where the character has none.
const RH = {sex: 'male'};
const rhKeys = v => Array.isArray(v) && v.length === 2 && v.every(x => typeof x === 'string') ? v[0]
  : Array.isArray(v) ? v.map(rhKeys) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, rhKeys(x)])) : v;

RP_KINDS.racehead = (el, f, r, send1) => {
  const head = JSON.parse(JSON.stringify(f.value));
  const kinds = Object.fromEntries(f.tint_kinds);
  const sex = RH.sex, h = head[sex];
  const save = label => send1({[f.path]: rhKeys(head)}, label);
  const link = (v, what, extra = '') => `<a data-go="${esc((v && v[0]) || '')}" title="${esc((v && v[0]) || '')}">${esc((v && (v[1] || v[0])) || 'none')}</a>` +
    `<button class="ib" data-pk="${what}" ${extra} title="Choose: search for one">${icon('search')}</button>`;
  // (names that repeat, as the race presets' "Prisoner", are told apart by their form IDs)
  const twice = list => { const n = {}; for (const v of list) n[v[1]] = (n[v[1]] || 0) + 1; return v => n[v[1]] > 1 ? ' · ' + String(v[0]).split(':').pop() : ''; };
  const chips = (list, what, more = twice(list)) => `<div class="rp-chips">` + list.map((v, j) => `<span class="chip"><a data-go="${esc(v[0])}" title="${esc(v[0])}">${esc((v[1] || v[0] || 'none') + more(v))}</a>` +
    `<button class="ib" data-rm="${what}" data-j="${j}" title="Take it out">${icon('x')}</button></span>`).join('') +
    `<button class="ib" data-add="${what}" title="Add one: search for it">${icon('plus')}</button></div>`;
  const sub = (label, n) => `<div class="rh-sub">${label}${n !== undefined ? ` <em>${n}</em>` : ''}</div>`;
  let html = `<div class="rh-sex">${['male', 'female'].map(s => `<button class="cs-tab${s === sex ? ' on' : ''}" data-sex="${s}">${s === 'male' ? 'Male' : 'Female'}${head[s] ? '' : ' <em>none</em>'}</button>`).join('')}</div>`;
  if (!h){
    const other = head[sex === 'male' ? 'female' : 'male'];
    html += `<div class="empty-note">This race has no ${sex} head data.</div>` +
      `<button class="rp-add" data-make="1">${icon('plus')} ${other ? 'Make it, starting from the ' + (sex === 'male' ? 'female' : 'male') + ' one' : 'Make it'}</button>`;
  } else {
    html += sub('Head parts it starts with', h.parts.length) +
      h.parts.map((p, j) => `<div class="pf-l rh-part"><span class="rh-i">${p.index}</span>${link(p.part, 'part', `data-j="${j}"`)}` +
        `<button class="ib" data-rm="parts" data-j="${j}" title="Take it out">${icon('x')}</button></div>`).join('') +
      `<button class="rp-add" data-add="parts">${icon('plus')} Head part</button>` +
      sub('Race presets (the faces character making offers)', h.presets.length) + chips(h.presets, 'presets') +
      sub('Hair colours', h.hairs.length) + chips(h.hairs, 'hairs') +
      sub('Face texture sets', h.faces.length) + chips(h.faces, 'faces') +
      `<div class="pf-l">Default face: ${link(h.face, 'face')}${h.face && h.face[0] ? `<button class="ib" data-clear="face" title="Clear">${icon('x')}</button>` : ''}</div>` +
      sub('Tint layers', h.tints.length) +
      h.tints.map((t, j) => `<div class="pfx-row"><div class="pf-h"><b>Layer ${t.index}</b>` +
        `<select data-kind="${j}">${t.kind === null ? '<option value="" selected>(no kind)</option>' : ''}${Object.entries(kinds).map(([k, l]) => `<option value="${k}" ${+k === t.kind ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>` +
        `<button class="ib" data-rmt="${j}" title="Take the layer out">${icon('x')}</button></div>` +
        `<div class="pf-l">Mask <input class="rh-mask" data-mask="${j}" value="${esc(t.mask)}" spellcheck="false"></div>` +
        `<div class="pf-l">Default colour ${link(t.color, 'tcolor', `data-j="${j}"`)}</div>` +
        (t.presets.length ? `<div class="rh-pre">${t.presets.map((p, k) => `<div class="pf-l">${link(p.color, 'pcolor', `data-j="${j}" data-k="${k}"`)}` +
          `<span>amount</span><input type="number" step="0.01" min="0" max="1" data-amt="${j}" data-k="${k}" value="${p.value === null ? '' : +(+p.value).toPrecision(7)}">` +
          `<button class="ib" data-rmp="${j}" data-k="${k}" title="Take the preset out">${icon('x')}</button></div>`).join('')}</div>` : '') +
        `<button class="rp-add" data-addp="${j}">${icon('plus')} Colour preset</button></div>`).join('') +
      `<button class="rp-add" data-addt="1">${icon('plus')} Tint layer</button>` +
      (h.morphs ? `<p class="note">${h.morphs} morph preset${h.morphs === 1 ? '' : 's'} (nose, eyes, lips…) kept as they are.</p>` : '');
  }
  el.innerHTML = html;
  const q = s => el.querySelectorAll(s);
  for (const a of q('[data-go]')) a.onclick = () => a.dataset.go && showRecord(a.dataset.go);
  for (const b of q('[data-sex]')) b.onclick = () => { RH.sex = b.dataset.sex; RP_KINDS.racehead(el, f, r, send1); };
  for (const b of q('[data-make]')) b.onclick = () => {
    const other = head[sex === 'male' ? 'female' : 'male'];
    head[sex] = other ? Object.assign(JSON.parse(JSON.stringify(other)), {morphs: 0}) : {parts: [], presets: [], hairs: [], faces: [], face: null, tints: [], morphs: 0};
    for (const p of head[sex].parts) delete p._n;
    save('Make the race\'s ' + sex + ' head');
  };
  if (!h) return;
  const TYPES = {part: ['HDPT'], presets: ['NPC_'], hairs: ['CLFM'], faces: ['TXST'], face: ['TXST'], tcolor: ['CLFM'], pcolor: ['CLFM'], parts: ['HDPT']};
  const NAMES = {parts: 'Head part', presets: 'Race preset', hairs: 'Hair colour', faces: 'Face texture set'};
  for (const b of q('[data-pk]')) b.onclick = async () => {
    const what = b.dataset.pk, j = +b.dataset.j, k = +b.dataset.k;
    const key = await pickRecord(b, TYPES[what], what === 'part' ? 'Head part' : what === 'face' ? 'Default face' : 'Colour');
    if (!key) return;
    if (what === 'part') h.parts[j].part = key;
    else if (what === 'face') h.face = key;
    else if (what === 'tcolor') h.tints[j].color = key;
    else h.tints[j].presets[k].color = key;
    save('Change the race\'s head');
  };
  for (const b of q('[data-add]')) b.onclick = async () => {
    const what = b.dataset.add, key = await pickRecord(b, TYPES[what], NAMES[what]);
    if (!key) return;
    if (what === 'parts') h.parts.push({part: key, index: null}); else h[what].push(key);
    save('Add a ' + NAMES[what].toLowerCase() + ' to the race');
  };
  for (const b of q('[data-rm]')) b.onclick = () => { h[b.dataset.rm].splice(+b.dataset.j, 1); save('Take a ' + (NAMES[b.dataset.rm] || 'part').toLowerCase() + ' out of the race'); };
  for (const b of q('[data-clear]')) b.onclick = () => { h.face = null; save('Clear the race\'s default face'); };
  for (const s of q('[data-kind]')) s.onchange = () => { h.tints[+s.dataset.kind].kind = s.value === '' ? null : +s.value; save('Change a tint layer'); };
  for (const i of q('[data-mask]')) i.onchange = () => { h.tints[+i.dataset.mask].mask = i.value.trim(); save('Change a tint layer\'s mask'); };
  for (const i of q('[data-amt]')) i.onchange = () => {
    const v = parseFloat(i.value); if (isNaN(v)) return;
    h.tints[+i.dataset.amt].presets[+i.dataset.k].value = Math.max(0, Math.min(1, v));
    save('Change a tint preset');
  };
  for (const b of q('[data-rmt]')) b.onclick = () => { h.tints.splice(+b.dataset.rmt, 1); save('Take a tint layer out of the race'); };
  for (const b of q('[data-rmp]')) b.onclick = () => { h.tints[+b.dataset.rmp].presets.splice(+b.dataset.k, 1); save('Take a tint preset out'); };
  for (const b of q('[data-addp]')) b.onclick = async () => {
    const key = await pickRecord(b, ['CLFM'], 'Colour');
    if (!key) return;
    h.tints[+b.dataset.addp].presets.push({color: key, value: 1, index: null});
    save('Add a tint preset');
  };
  for (const b of q('[data-addt]')) b.onclick = () => {
    h.tints.push({index: null, mask: 'Actors\\Character\\Character Assets\\TintMasks\\', kind: 7, color: null, presets: []});
    save('Add a tint layer to the race');
  };
};

// the character sheet's Looks tab: a choice for each kind of head part, from those made for its race and sex
async function csHeadParts(box){
  const val = k => (CS.rec.plain.find(f => f.path === k) || {}).value;
  const race = val('RNAM'), own = val('PNAM') || [];
  if (!race) return;
  const female = val('ACBS.flags') & 1 ? 1 : 0;
  const h = await get(`/api/race/headparts?race=${encodeURIComponent(race)}&female=${female}&have=${encodeURIComponent(own.map(x => x[0]).join(','))}`).catch(() => null);
  if (!h || !box.isConnected) return;
  const div = document.createElement('div');
  div.innerHTML = `<div class="cs-sub">${icon('eye')}Head parts made for its race (${female ? 'female' : 'male'})</div>` +
    [1, 2, 3, 6, 4, 5].filter(t => (h.choices[t] || []).length).map(t => {
      const mine = own.find(x => h.have[x[0]] === t), def = h.defaults.find(d => d.type === t);
      const opts = h.choices[t].slice();
      if (mine && !opts.some(o => o.key === mine[0])) opts.unshift({key: mine[0], edid: mine[1] || mine[0], name: ''});
      return `<div class="rp-row"><span>${esc(h.types[t])}</span><select data-type="${t}">` +
        `<option value="">${def ? 'The race\'s: ' + esc(def.name || def.key) : 'None'}</option>` +
        opts.map(o => `<option value="${esc(o.key)}" ${mine && mine[0] === o.key ? 'selected' : ''}>${esc(o.name && o.name !== o.edid ? o.name + ' · ' + o.edid : o.edid)}</option>`).join('') + `</select></div>`;
    }).join('');
  box.appendChild(div);
  for (const s of div.querySelectorAll('select[data-type]')) s.onchange = async () => {
    const t = +s.dataset.type;
    const keep = own.filter(x => h.have[x[0]] !== t).map(x => x[0]);
    const got = await post('/api/record/edit', {key: CS.rec.key, set: {PNAM: s.value ? keep.concat([s.value]) : keep}, label: 'Change ' + h.types[t].toLowerCase()});
    if (got.error) return fail(got.error);
    if (got.edits) showEdits(got.edits);
    toast('Its face is made again for the game when you Save');
    characterSheet(CS.ref || CS.key, 'same');
  };
}
