// ---------- a perk's effects in plain fields (schema.py kind 'perkfx'; server perk_entry_points) ----------
// Each effect is an ability it gives, a quest stage it sets, or an entry point: a change to one of the game's own
// calculations (attack damage, buy prices, …), with a function (set, add, multiply…) and its value. Entry points
// are named by the game's perks that use them ("like Armsman, Barbarian"): the game's files don't name them.
// Rank, priority and values change where they stand. "if N" opens the effect's conditions in place, one block a tab
// (the tab names are learned from what the game's own conditions in each tab test: Perk owner, Weapon, Target…);
// an Activate choice's "Papyrus" opens its fragment in the perk's PRKF_ script (compiled; only then does it change).
const PERKS = {points: null, functions: {}};
async function perkPoints(){
  if (!PERKS.points){ const r = await get('/api/perk/entrypoints'); PERKS.points = r.points; PERKS.functions = r.functions; }
  return PERKS.points;
}
const perkPointName = p => p ? `${p.entry} · like ${p.like.slice(0, 3).join(', ')}` : '';

// (an effect's condition tabs: what the entry point has, named; an ability's or quest stage's: the perk's owner)
const perkTabs = (x, p) => {
  const n = Math.max(x.type === 2 ? (x.tabs || 1) : 1, ...(x.conds || []).map(t => t.tab + 1));
  return Array.from({length: n}, (_v, t) => t === 0 ? 'Perk owner' : (p && p.tab_names && p.tab_names[t]) || 'Tab ' + (t + 1));
};
const perkCondCount = x => (x.conds || []).reduce((a, t) => a + t.conds.length, 0);

RP_KINDS.perkfx = async (el, f, r, send1, redraw) => {
  const pts = await perkPoints();
  const byEntry = Object.fromEntries(pts.map(p => [p.entry, p]));
  const key = v => Array.isArray(v) ? v[0] : (v || '');
  const back = rows => rows.map(x => Object.assign({}, x, {quest: key(x.quest), ability: key(x.ability), form: key(x.form)}));
  const rows = f.value.map(x => Object.assign({}, x));
  r._pfOpen = r._pfOpen || new Set(); r._pfFrag = r._pfFrag || new Set();
  const ifLink = (x, j) => { const n = perkCondCount(x);
    return ` <a class="rp-if${r._pfOpen.has(j) ? ' on' : ''}" data-ifj="${j}" title="Only when: this effect's conditions, tab by tab">${n ? 'if ' + n : '+ if'}</a>`; };
  const fragLink = (x, j) => x.type === 2 && x.function === 9 ?
    ` <a class="rp-if${r._pfFrag.has(j) ? ' on' : ''}" data-frj="${j}" title="Papyrus that runs when this choice is picked (the perk's fragment script)">Papyrus</a>` : '';
  const condBox = (x, j) => r._pfOpen.has(j) ? `<div class="pf-c">` + perkTabs(x, byEntry[x.entry]).map((name, t) =>
    `<div class="pf-t"><b>${esc(name)}</b><div class="rp-conds" data-pj="${j}" data-pt="${t}"></div></div>`).join('') + `</div>` : '';
  const fragBox = (x, j) => r._pfFrag.has(j) ? `<div class="qf pf-f" data-fj="${j}"><div class="empty-note">Reading the fragment…</div></div>` : '';
  const save = label => send1({[f.path]: back(rows)}, label);
  const link = (v, n, j, what) => `<a data-go="${esc(key(v))}" title="${esc(key(v))}">${esc((v && v[1]) || key(v) || 'none')}</a>` +
    `<button class="ib" data-pk="${what}" data-j="${j}" title="Choose: search for one">${icon('search')}</button>`;
  const fnSel = (x, j) => `<select data-fn="${j}">${Object.entries(PERKS.functions).map(([k, l]) => `<option value="${k}" ${+k === x.function ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
  el.innerHTML = rows.map((x, j) => {
    const kind = ['Quest stage', 'Ability', 'Entry point'][x.type] || 'Effect';
    let body = '';
    if (x.type === 0) body = `<div class="pf-l">${link(x.quest, 0, j, 'quest')} stage <input type="number" data-v="stage" data-j="${j}" value="${x.stage}">${ifLink(x, j)}</div>`;
    else if (x.type === 1) body = `<div class="pf-l">${link(x.ability, 0, j, 'ability')}${ifLink(x, j)}</div>`;
    else {
      const p = byEntry[x.entry];
      body = `<div class="pf-l"><select data-ep="${j}">${pts.map(q => `<option value="${q.entry}" ${q.entry === x.entry ? 'selected' : ''}>${esc(perkPointName(q))}</option>`).join('')}` +
        (p ? '' : `<option selected value="${x.entry}">${x.entry}</option>`) + `</select></div>` +
        `<div class="pf-l">${fnSel(x, j)}` +
        (x.epft === 1 ? ` <input type="number" step="any" data-v="value" data-j="${j}" value="${+(+x.value).toPrecision(7)}">` : '') +
        (x.epft === 2 ? ` <input type="number" step="any" data-v="value" data-j="${j}" value="${+(+x.value).toPrecision(7)}"> <input type="number" step="any" data-v="value2" data-j="${j}" value="${+(+x.value2).toPrecision(7)}">` : '') +
        (x.epft === 4 || x.epft === 5 ? ' ' + link(x.form, 0, j, 'form') : '') +
        ifLink(x, j) + fragLink(x, j) + `</div>`;
    }
    body += condBox(x, j) + fragBox(x, j);
    return `<div class="pfx-row"><div class="pf-h"><b>${kind}</b><span>rank</span><input type="number" data-v="rank" data-j="${j}" value="${x.rank}">` +
      `<span>priority</span><input type="number" data-v="priority" data-j="${j}" value="${x.priority}">` +
      `<button class="ib" data-rm="${j}" title="Take it out">${icon('x')}</button></div>${body}</div>`;
  }).join('') +
    `<div class="pf-add"><button class="rp-add" data-add="1">${icon('plus')} Ability</button><button class="rp-add" data-add="2">${icon('plus')} Entry point</button>` +
    `<button class="rp-add" data-add="0">${icon('plus')} Quest stage</button></div>`;
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => a.dataset.go && showRecord(a.dataset.go);
  const again = () => RP_KINDS.perkfx(el, f, r, send1, redraw);
  for (const a of el.querySelectorAll('[data-ifj]')) a.onclick = () => { const j = +a.dataset.ifj; r._pfOpen.has(j) ? r._pfOpen.delete(j) : r._pfOpen.add(j); again(); };
  for (const a of el.querySelectorAll('[data-frj]')) a.onclick = () => { const j = +a.dataset.frj; r._pfFrag.has(j) ? r._pfFrag.delete(j) : r._pfFrag.add(j); again(); };
  for (const c of el.querySelectorAll('.rp-conds[data-pj]')){
    const j = +c.dataset.pj, t = +c.dataset.pt, x = rows[j];
    const mine = (x.conds || []).find(q => q.tab === t);
    condEditor(c, mine ? mine.conds : [], conds => {
      // (the tabs in the order they were, a new one where its number puts it; a tab left empty is dropped)
      const tabs = (x.conds || []).map(q => ({tab: q.tab, conds: q.conds}));
      const at = tabs.find(q => q.tab === t);
      if (at) at.conds = conds; else { tabs.push({tab: t, conds}); tabs.sort((a, b) => a.tab - b.tab); }
      x.conds = tabs.filter(q => q.conds.length);
      return save('Change a perk effect\'s conditions');
    });
  }
  for (const b of el.querySelectorAll('.pf-f')) perkFragEditor(b, r, +b.dataset.fj, redraw);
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
    if (type === 1){ const k = await pickRecord(b, ['SPEL'], 'Ability it gives'); if (!k) return; rows.push({type, rank: 0, priority: 0, ability: k, conds: []}); }
    else if (type === 0){ const k = await pickRecord(b, ['QUST'], 'Quest'); if (!k) return; rows.push({type, rank: 0, priority: 0, quest: k, stage: 10, conds: []}); }
    else { const p = pts.find(q => q.epft === 1) || pts[0]; rows.push({type, rank: 0, priority: 0, entry: p.entry, function: 3, tabs: p.tabs, epft: 1, value: 1, conds: []}); }
    save('Add a perk effect');
  };
};

// An Activate choice's fragment: its code in the perk's PRKF_ script, compiled with the CK's compiler; only when it
// compiles does the perk change (one Undo). Empty code and Compile takes the fragment away.
async function perkFragEditor(box, r, j, redraw){
  if (!r._pfFrags) r._pfFrags = get('/api/perk/fragments?key=' + encodeURIComponent(r.key));
  const fr = await r._pfFrags;
  if (fr.error){ box.innerHTML = `<div class="empty-note">${esc(fr.error)}</div>`; return; }
  const mine = fr.effects.find(x => x.n === j) || {};
  const k = 'pfcode:' + j;
  const code = r[k] !== undefined ? r[k] : mine.code || '';
  const title = fr.script + (mine.function ? ' · ' + mine.function : '');
  box.innerHTML = `<div class="qf-h"><span class="mono" title="The perk's fragment script: ${esc(title)}">${esc(title)}</span>` +
    `<button data-act="fcompile" title="Save the script and compile it (F7)">${icon('play')} Compile</button></div>` +
    (fr.missing ? `<div class="sc-note">${icon('info')} ${esc(fr.script)}'s source isn't here: unpack the game's sources (Scripts panel) to change its fragments.</div>` : '') +
    `<textarea class="qf-ta" spellcheck="false" wrap="off" rows="${Math.min(14, Math.max(3, code.split('\n').length + 1))}" placeholder="; Papyrus run when the choice is picked: akActor activated akTargetRef">${esc(code)}</textarea><div class="sc-errs"></div>`;
  const ta = box.querySelector('.qf-ta'), errs = box.querySelector('.sc-errs');
  ta.oninput = () => { r[k] = ta.value; };
  const compile = btn => pressing(btn, async () => {
    const got = await busy('Compiling ' + fr.script, () => post('/api/perk/fragment', {key: r.key, n: j, code: ta.value}));
    if (got.error) return fail(got.error);
    if (!got.ok){
      errs.innerHTML = (got.errors || []).map(e => `<div class="sc-err">${icon('x')}<span class="mono">${e.line}:${e.col}</span> ${esc(e.text)}</div>`).join('') ||
        `<div class="sc-err">${icon('x')} ${esc((got.log || 'The compiler made nothing').trim().split('\n').slice(-2).join(' '))}</div>`;
      return toast('It didn\'t compile: the perk is unchanged');
    }
    delete r[k]; r._pfFrags = null;
    showEdits(got.edits); r.plain = got.plain; r.changed = true;
    toast(ta.value.trim() ? 'Compiled: the choice runs it' : 'The fragment is taken away', 'ok');
    redraw();
  });
  box.querySelector('[data-act=fcompile]').onclick = e => compile(e.currentTarget);
  ta.onkeydown = e => {
    if (e.key === 'F7'){ e.preventDefault(); compile(box.querySelector('[data-act=fcompile]')); }
    else if (e.key === 'Tab'){ e.preventDefault(); ta.setRangeText('\t', ta.selectionStart, ta.selectionEnd, 'end'); ta.oninput(); }
  };
}
