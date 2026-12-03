// The Creation Kit's Destructible window in the Record panel (CK parity, 3 Dec 2026; schema kind 'dest', xEdit's
// wbDEST): health, VATS targetable, and the stages a thing goes through as it's damaged (health %, the model's damage
// stage, cap damage / disable / destroy / ignore external damage, self damage a second, explosion, debris, a damaged
// model). Each change is one Undo.
RP_KINDS.dest = (el, f, r, send1) => {
  const v = f.value;
  const put = (val, label) => send1({DEST: val}, label);
  if (!v){
    el.innerHTML = `<div class="dst-none"><em>Not destructible</em><button data-d="make" title="It can be damaged and destroyed: one stage, destroyed at 0% health">${icon('plus')}Make it destructible</button></div>`;
    el.querySelector('[data-d=make]').onclick = () => put({health: 100, vats: false, stages: [
      {health: 0, index: 0, stage: 1, flags: 4, selfdamage: 0, explosion: '', debris: '', debriscount: 0, model: ''}]}, 'Make it destructible');
    return;
  }
  const S2 = v.stages || [];
  const nm = k => k ? (Array.isArray(k) ? k[1] : String(k).split(':').pop()) : 'none';
  el.innerHTML = `<div class="dst">` +
    `<div class="dst-head"><label>Health <input type="number" data-d="health" value="${v.health}" step="1"></label>` +
    `<label title="Left over from Fallout's engine: Skyrim has no VATS and ignores it"><input type="checkbox" data-d="vats" ${v.vats ? 'checked' : ''}>VATS targetable (unused in Skyrim)</label>` +
    `<button class="ib" data-d="drop" title="Not destructible any more">${icon('x')}</button></div>` +
    S2.map((s, j) => `<div class="dst-st" data-j="${j}"><div class="dst-r"><b>Stage ${j + 1}</b>` +
      `<label title="This stage comes when its health falls to this">At <input type="number" data-s="health" value="${s.health}" min="0" max="100">%</label>` +
      `<label title="Which damage stage of the model it shows">Model stage <input type="number" data-s="stage" value="${s.stage}" min="0" max="255"></label>` +
      `<button class="ib" data-s="out" title="Take this stage away">${icon('x')}</button></div>` +
      `<div class="dst-r">${f.flagnames.map(([b, l]) => `<label><input type="checkbox" data-bit="${b}" ${s.flags & b ? 'checked' : ''}>${esc(l)}</label>`).join('')}</div>` +
      `<div class="dst-r"><label title="Damage it does to itself every second in this stage">Self damage/s <input type="number" data-s="selfdamage" value="${s.selfdamage}"></label>` +
      `<span>Explosion</span><button class="dst-pick" data-p="explosion" title="Choose an explosion">${esc(nm(s.explosion))}</button>` +
      `<span>Debris</span><button class="dst-pick" data-p="debris" title="Choose debris">${esc(nm(s.debris))}</button>` +
      `<label>× <input type="number" data-s="debriscount" value="${s.debriscount}" min="0"></label></div>` +
      `<div class="dst-r"><span>Damaged model</span><input class="dst-m" data-s="model" value="${esc(s.model || '')}" placeholder="none: a path under meshes"></div></div>`).join('') +
    `<button data-d="add">${icon('plus')}Stage</button></div>`;
  const clone = () => JSON.parse(JSON.stringify(v));
  const on = (sel, fn) => { const e = el.querySelector(sel); if (e) fn(e); };
  on('[data-d=health]', e => e.onchange = () => { const n = clone(); n.health = +e.value || 0; put(n, 'Destruction health'); });
  on('[data-d=vats]', e => e.onchange = () => { const n = clone(); n.vats = e.checked; put(n, 'VATS targetable'); });
  on('[data-d=drop]', e => e.onclick = () => put(null, 'Not destructible'));
  on('[data-d=add]', e => e.onclick = () => { const n = clone(); n.stages.push({health: 0, index: n.stages.length, stage: n.stages.length + 1, flags: 0, selfdamage: 0, explosion: '', debris: '', debriscount: 0, model: ''}); put(n, 'A destruction stage'); });
  for (const st of el.querySelectorAll('.dst-st')){
    const j = +st.dataset.j;
    for (const i of st.querySelectorAll('[data-s]')){
      if (i.dataset.s === 'out'){ i.onclick = () => { const n = clone(); n.stages.splice(j, 1); n.stages.forEach((x, k) => x.index = k); put(n, 'Destruction stage taken away'); }; continue; }
      i.onchange = () => { const n = clone(); n.stages[j][i.dataset.s] = i.dataset.s === 'model' ? i.value.trim().replace(/^meshes[\\/]/i, '') : (+i.value || 0); put(n, 'Destruction stage ' + (j + 1)); };
    }
    for (const c of st.querySelectorAll('[data-bit]')) c.onchange = () => { const n = clone(), b = +c.dataset.bit; n.stages[j].flags = c.checked ? n.stages[j].flags | b : n.stages[j].flags & ~b; put(n, 'Destruction stage ' + (j + 1)); };
    for (const b of st.querySelectorAll('[data-p]')) b.onclick = async () => {
      const k = await pickRecord(b, [b.dataset.p === 'explosion' ? 'EXPL' : 'DEBR'], b.dataset.p === 'explosion' ? 'Explosion' : 'Debris');
      if (!k) return;
      const n = clone(); n.stages[j][b.dataset.p] = k; put(n, 'Destruction stage ' + (j + 1));
    };
  }
};
{
  const css = document.createElement('style');
  css.textContent = `.dst{display:flex;flex-direction:column;gap:6px}.dst-head,.dst-r{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px}
  .dst-head input[type=number]{width:70px}.dst-st{border:1px solid var(--line);border-radius:6px;padding:6px;display:flex;flex-direction:column;gap:4px}
  .dst-r input[type=number]{width:56px}.dst-r label{display:flex;align-items:center;gap:4px;white-space:nowrap}.dst-r .ib{margin-left:auto}
  .dst-pick{max-width:140px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.dst-m{flex:1;min-width:120px}
  .dst-none{display:flex;align-items:center;gap:10px}`;
  document.head.appendChild(css);
}
