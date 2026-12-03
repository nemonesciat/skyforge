// The Creation Kit's furniture markers (and, below, a magic effect's sounds) in the Record panel (CK parity, 3 Dec 2026; schema kind 'furnmarkers', xEdit's
// wbFURN): one row a furniture marker of the mesh, in the mesh's order: what it is (sit, lie down, lean), the sides it
// can be entered from, the sides switched off, and a keyword (the marker's own animation set). Which markers are on is
// the Flags field's "Marker N" ticks. Each change is one Undo.
RP_KINDS.furnmarkers = (el, f, r, send1) => {
  const rows = f.value || [];
  const put = (v, label) => send1({[f.path]: v}, label);
  const clone = () => JSON.parse(JSON.stringify(rows));
  const nm = k => k ? (Array.isArray(k) ? k[1] || k[0] : String(k)) : 'none';
  const ticks = (j, what, v) => f.points.map(([b, l]) =>
    `<label title="${what === 'points' ? 'Entered from ' : 'Switched off: '}${esc(l.toLowerCase())}"><input type="checkbox" data-j="${j}" data-w="${what}" data-b="${b}" ${v & b ? 'checked' : ''}>${esc(l)}</label>`).join('');
  el.innerHTML = `<div class="fm">` + (rows.length ? rows.map((m, j) =>
    `<div class="fm-m"><div class="fm-r"><b>Marker ${j}</b>` +
      `<select data-j="${j}" data-w="type" title="What the marker is for">${f.types.map(([b, l]) => `<option value="${b}" ${m.type === b ? 'selected' : ''}>${esc(l)}</option>`).join('')}` +
        (f.types.some(([b]) => b === m.type) ? '' : `<option value="${m.type}" selected>${m.type}</option>`) + `</select>` +
      `<button class="ib fm-out" data-out="${j}" title="Take this marker away (the last one only: markers follow the mesh's order)" ${j === rows.length - 1 ? '' : 'disabled'}>${icon('x')}</button></div>` +
      `<div class="fm-r"><span class="fm-l">Keyword</span><button class="fm-pick" data-j="${j}" title="The marker's keyword (its own animations)">${esc(nm(m.keyword))}</button>` +
      (m.keyword ? `<button class="ib" data-clear="${j}" title="No keyword">${icon('x')}</button>` : '') + `</div>` +
    `<div class="fm-r"><span class="fm-l">Entry</span>${ticks(j, 'points', m.points)}</div>` +
    `<div class="fm-r"><span class="fm-l">Off</span>${ticks(j, 'disabled', m.disabled)}</div></div>`).join('')
    : `<em class="fm-none">No markers</em>`) +
    `<button data-add="1" title="Another marker: the mesh needs a furniture marker for it">${icon('plus')}Marker</button></div>`;
  for (const s of el.querySelectorAll('select[data-w=type]')) s.onchange = () => { const v = clone(); v[+s.dataset.j].type = +s.value; put(v, 'Marker ' + s.dataset.j); };
  for (const c of el.querySelectorAll('input[data-b]')) c.onchange = () => {
    const v = clone(), m = v[+c.dataset.j], w = c.dataset.w, b = +c.dataset.b;
    m[w] = c.checked ? (m[w] | b) : (m[w] & ~b);
    put(v, 'Marker ' + c.dataset.j);
  };
  for (const b of el.querySelectorAll('.fm-pick')) b.onclick = async () => {
    const k = await pickRecord(b, ['KYWD'], 'Marker keyword');
    if (!k) return;
    const v = clone(); v[+b.dataset.j].keyword = k; put(v, 'Marker ' + b.dataset.j);
  };
  for (const b of el.querySelectorAll('[data-clear]')) b.onclick = () => { const v = clone(); v[+b.dataset.clear].keyword = ''; put(v, 'Marker ' + b.dataset.clear); };
  for (const b of el.querySelectorAll('[data-out]')) b.onclick = () => { const v = clone(); v.splice(+b.dataset.out, 1); put(v, 'Marker taken away'); };
  el.querySelector('[data-add]').onclick = () => { const v = clone(); v.push({type: 1, points: 1, disabled: 0, keyword: ''}); put(v, 'A marker'); };
};
{
  const css = document.createElement('style');
  css.textContent = `.fm{display:flex;flex-direction:column;gap:6px}.fm-m{border:1px solid var(--line);border-radius:6px;padding:6px;display:flex;flex-direction:column;gap:4px}
  .fm-r{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px}.fm-r label{display:flex;align-items:center;gap:3px;white-space:nowrap}
  .fm-r b{white-space:nowrap}.fm-r select{min-width:100px}.fm-l{flex:0 0 58px;color:var(--muted)}.fm-pick{max-width:170px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .fm-out{margin-left:auto}.fm-none{color:var(--muted)}`;
  document.head.appendChild(css);
}

// A magic effect's sounds (CK parity, 3 Dec 2026; schema kind 'mgefsounds'): one row a moment (sheathe / draw, charge,
// ready, release, concentration loop, on hit) with the sound played then. One Undo each.
RP_KINDS.mgefsounds = (el, f, r, send1) => {
  const rows = f.value || [];
  const put = (v, label) => send1({[f.path]: v}, label);
  const clone = () => JSON.parse(JSON.stringify(rows));
  const nm = k => k ? (Array.isArray(k) ? k[1] || k[0] : String(k)) : 'none';
  el.innerHTML = `<div class="ms">` + rows.map((m, j) => `<div class="ms-r">` +
    `<select data-j="${j}" title="When it's heard">${f.types.map(([b, l]) => `<option value="${b}" ${m.type === b ? 'selected' : ''}>${esc(l)}</option>`).join('')}` +
      (f.types.some(([b]) => b === m.type) ? '' : `<option value="${m.type}" selected>${m.type}</option>`) + `</select>` +
    `<button class="ms-pick" data-j="${j}" title="${esc(nm(m.sound))}: click to choose another sound">${esc(nm(m.sound))}</button>` +
    `<button class="ib" data-out="${j}" title="Take it out">${icon('x')}</button></div>`).join('') +
    `<button data-add="1" title="Another sound">${icon('plus')}Sound</button></div>`;
  for (const s of el.querySelectorAll('select[data-j]')) s.onchange = () => { const v = clone(); v[+s.dataset.j].type = +s.value; put(v, 'Effect sound'); };
  for (const b of el.querySelectorAll('.ms-pick')) b.onclick = async () => {
    const k = await pickRecord(b, ['SNDR'], 'Sound');
    if (!k) return;
    const v = clone(); v[+b.dataset.j].sound = k; put(v, 'Effect sound');
  };
  for (const b of el.querySelectorAll('[data-out]')) b.onclick = () => { const v = clone(); v.splice(+b.dataset.out, 1); put(v, 'Effect sound taken out'); };
  el.querySelector('[data-add]').onclick = async () => {
    const used = new Set(rows.map(m => m.type));
    const free = f.types.find(([b]) => !used.has(b));
    const k = await pickRecord(el.querySelector('[data-add]'), ['SNDR'], 'Sound');
    if (!k) return;
    const v = clone(); v.push({type: free ? free[0] : 0, sound: k}); put(v, 'Effect sound');
  };
};
{
  const css = document.createElement('style');
  css.textContent = `.ms{display:flex;flex-direction:column;gap:4px}.ms-r{display:flex;align-items:center;gap:6px}
  .ms-r select{flex:0 0 116px;min-width:0}.ms-pick{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:left}`;
  document.head.appendChild(css);
}
