// ---------- a perk's effects in plain fields (schema.py kind 'perkfx'; server perk_entry_points) ----------
// Each effect is an ability it gives, a quest stage it sets, or an entry point: a change to one of the game's own
// calculations (attack damage, buy prices, …), with a function (set, add, multiply…) and its value. Entry points
// are named by the game's perks that use them ("like Armsman, Barbarian"): the game's files don't name them.
// Rank, priority and values change where they stand; an effect's conditions and button texts are kept as they were.
const PERKS = {points: null, functions: {}};
async function perkPoints(){
  if (!PERKS.points){ const r = await get('/api/perk/entrypoints'); PERKS.points = r.points; PERKS.functions = r.functions; }
  return PERKS.points;
}
const perkPointName = p => p ? `${p.entry} · like ${p.like.slice(0, 3).join(', ')}` : '';

RP_KINDS.perkfx = async (el, f, r, send1) => {
  const pts = await perkPoints();
  const byEntry = Object.fromEntries(pts.map(p => [p.entry, p]));
  const key = v => Array.isArray(v) ? v[0] : (v || '');
  const back = rows => rows.map(x => Object.assign({}, x, {quest: key(x.quest), ability: key(x.ability), form: key(x.form)}));
  const rows = f.value.map(x => Object.assign({}, x));
  const save = label => send1({[f.path]: back(rows)}, label);
  const link = (v, n, j, what) => `<a data-go="${esc(key(v))}" title="${esc(key(v))}">${esc((v && v[1]) || key(v) || 'none')}</a>` +
    `<button class="ib" data-pk="${what}" data-j="${j}" title="Choose: search for one">${icon('search')}</button>`;
  const fnSel = (x, j) => `<select data-fn="${j}">${Object.entries(PERKS.functions).map(([k, l]) => `<option value="${k}" ${+k === x.function ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
  el.innerHTML = rows.map((x, j) => {
    const kind = ['Quest stage', 'Ability', 'Entry point'][x.type] || 'Effect';
    let body = '';
    if (x.type === 0) body = `<div class="pf-l">${link(x.quest, 0, j, 'quest')} stage <input type="number" data-v="stage" data-j="${j}" value="${x.stage}"></div>`;
    else if (x.type === 1) body = `<div class="pf-l">${link(x.ability, 0, j, 'ability')}</div>`;
    else {
      const p = byEntry[x.entry];
      body = `<div class="pf-l"><select data-ep="${j}">${pts.map(q => `<option value="${q.entry}" ${q.entry === x.entry ? 'selected' : ''}>${esc(perkPointName(q))}</option>`).join('')}` +
        (p ? '' : `<option selected value="${x.entry}">${x.entry}</option>`) + `</select></div>` +
        `<div class="pf-l">${fnSel(x, j)}` +
        (x.epft === 1 ? ` <input type="number" step="any" data-v="value" data-j="${j}" value="${+(+x.value).toPrecision(7)}">` : '') +
        (x.epft === 2 ? ` <input type="number" step="any" data-v="value" data-j="${j}" value="${+(+x.value).toPrecision(7)}"> <input type="number" step="any" data-v="value2" data-j="${j}" value="${+(+x.value2).toPrecision(7)}">` : '') +
        (x.epft === 4 || x.epft === 5 ? ' ' + link(x.form, 0, j, 'form') : '') +
        (x.conds ? ` <em title="Its conditions are kept as they are">if ${x.conds}</em>` : '') + `</div>`;
    }
    return `<div class="pf-r"><div class="pf-h"><b>${kind}</b><span>rank</span><input type="number" data-v="rank" data-j="${j}" value="${x.rank}">` +
      `<span>priority</span><input type="number" data-v="priority" data-j="${j}" value="${x.priority}">` +
      `<button class="ib" data-rm="${j}" title="Take it out">${icon('x')}</button></div>${body}</div>`;
  }).join('') +
    `<div class="pf-add"><button class="rp-add" data-add="1">${icon('plus')} Ability</button><button class="rp-add" data-add="2">${icon('plus')} Entry point</button>` +
    `<button class="rp-add" data-add="0">${icon('plus')} Quest stage</button></div>`;
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => a.dataset.go && showRecord(a.dataset.go);
  for (const i of el.querySelectorAll('input[data-v]')) i.onchange = () => {
    const v = parseFloat(i.value); if (isNaN(v)) return;
    rows[+i.dataset.j][i.dataset.v] = i.dataset.v === 'value' || i.dataset.v === 'value2' ? v : Math.round(v);
    save('Change a perk effect');
  };
  for (const s of el.querySelectorAll('select[data-fn]')) s.onchange = () => { rows[+s.dataset.fn].function = +s.value; save('Change a perk effect'); };
  for (const s of el.querySelectorAll('select[data-ep]')) s.onchange = () => {
    const x = rows[+s.dataset.ep], p = byEntry[+s.value];
    x.entry = +s.value; if (p) x.tabs = p.tabs;
    save('Change a perk effect');
  };
  for (const b of el.querySelectorAll('[data-rm]')) b.onclick = () => { rows.splice(+b.dataset.rm, 1); save('Take out a perk effect'); };
  for (const b of el.querySelectorAll('[data-pk]')) b.onclick = async () => {
    const x = rows[+b.dataset.j], what = b.dataset.pk;
    const types = what === 'quest' ? ['QUST'] : what === 'ability' ? ['SPEL'] : x.epft === 4 ? ['LVLI'] : ['SPEL'];
    const k = await pickRecord(b, types, what === 'quest' ? 'Quest' : what === 'ability' ? 'Ability' : 'Its form');
    if (!k) return;
    x[what] = k; save('Change a perk effect');
  };
  for (const b of el.querySelectorAll('[data-add]')) b.onclick = async () => {
    const type = +b.dataset.add;
    if (type === 1){ const k = await pickRecord(b, ['SPEL'], 'Ability it gives'); if (!k) return; rows.push({type, rank: 0, priority: 0, ability: k}); }
    else if (type === 0){ const k = await pickRecord(b, ['QUST'], 'Quest'); if (!k) return; rows.push({type, rank: 0, priority: 0, quest: k, stage: 10}); }
    else { const p = pts.find(q => q.epft === 1) || pts[0]; rows.push({type, rank: 0, priority: 0, entry: p.entry, function: 3, tabs: p.tabs, epft: 1, value: 1}); }
    save('Add a perk effect');
  };
};
