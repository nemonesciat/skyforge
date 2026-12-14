// ---------- the quest flow: a quest as steps, each a When and its Thens (flowserve.py makes the records) ----------
// The Flow tab of a quest's sheet (charsheet.js SHEETS.QUST): a fixed list of steps top to bottom (no dragging, no
// arrows); each step: what moves the quest on (When: talk to someone, give them something, pick up, kill, read or use
// a placed thing, or with the game) and what happens then (journal, objective, give / take, gold, make appear or
// disappear, friendship), and whether it ends the quest. People and items come from the search picker; a placed thing
// from what's selected in the Render Window ("Selected"). Every change is sent whole and the quest made again from
// it: one Undo. Tools › New quest… and right-click › Tools › New quest… start one (docs/questflow.md).
const FL = {key: null, flow: null, problems: [], when: {}, then: {}, types: {}, box: null, sending: null};
const FL_ITEMS = ['MISC', 'WEAP', 'ARMO', 'BOOK', 'ALCH', 'INGR', 'KEYM', 'SLGM', 'AMMO', 'SCRL', 'APPA'];
const FL_RANKS = [[4, 'Lover'], [3, 'Ally'], [2, 'Confidant'], [1, 'Friend'], [0, 'Acquaintance'], [-1, 'Rival'], [-2, 'Foe'],
  [-3, 'Enemy'], [-4, 'Archnemesis']];
const FL_WHEN_TIP = {start: 'The quest starts with the game at this step (its first step only)',
  talk: 'The player talks to them: what the player says, and their answer. Said only while this step is next',
  give: 'The player gives them an item (it is taken): said only while the player has it',
  pickup: 'The player picks up this placed thing (select it in the Render Window, then Selected)',
  kill: 'This placed person dies (select them in the Render Window, then Selected)',
  read: 'The player reads this placed book or note', use: 'The player uses this placed thing (a lever, a shrine, a door)'};

SHEETS.QUST = [
  ['flow', 'Flow', 'layers', null],
  ['stages', 'Stages', 'record', ['INDX']],
  ['objectives', 'Objectives', 'pin', ['QOBJ']],
  ['aliases', 'Aliases', 'person', ['ALST']],
  ['events', 'Event topics', 'list', null],
  ['conds', 'Conditions', 'check', ['CTDA', 'NEXT']],
  ['details', 'Details', 'info', ['FULL', 'DNAM.flags', 'DNAM.priority', 'DNAM.type', 'ENAM.event', 'QTGL', 'FLTR']],
];
CS_DRAW.flow = box => flowDraw(box, CS.key);
// The quest window's Misc / Combat / Favors / Detection / Service tabs (CK parity, 3 Dec 2026; views.quest_event_topics):
// the topics the game raises itself (Hello, Goodbye, Attack, Noticed…) that this quest answers; a row opens the topic,
// whose responses the Record panel lists
const EVT = {tab: 'Misc'};
CS_DRAW.events = async box => {
  box.innerHTML = '<div class="empty-note">Reading…</div>';
  const key = CS.key;
  const d = await get('/api/quest/eventtopics?quest=' + encodeURIComponent(key)).catch(e => ({error: String(e.message || e)}));
  if (CS.key !== key) return;
  if (d.error){ box.innerHTML = `<div class="empty-note">${esc(d.error)}</div>`; return; }
  if (!d.tabs.length){ box.innerHTML = '<div class="empty-note">This quest has no event topics: its lines are ones the player picks, or scenes</div>'; return; }
  if (!d.tabs.some(t => t.tab === EVT.tab)) EVT.tab = d.tabs[0].tab;
  const draw = () => {
    const t = d.tabs.find(x => x.tab === EVT.tab);
    box.innerHTML = `<div class="evt"><div class="evt-tabs">${d.tabs.map(x => `<button data-t="${esc(x.tab)}" class="${x.tab === EVT.tab ? 'on' : ''}">${esc(x.tab)} <em>${x.topics.length}</em></button>`).join('')}</div>` +
      `<table class="evt-list"><tr><th>When</th><th>Topic</th><th title="Responses">Lines</th></tr>` +
      t.topics.map(x => `<tr data-k="${esc(x.key)}" title="Open ${esc(x.edid || x.key)}: its responses"><td>${esc(x.kind)}</td><td class="mono">${esc(x.edid || x.key)}${x.new ? ' <span class="evt-tag">new</span>' : x.changed ? ' <span class="evt-tag">changed</span>' : ''}</td><td>${x.responses}</td></tr>`).join('') + `</table></div>`;
    for (const b of box.querySelectorAll('[data-t]')) b.onclick = () => { EVT.tab = b.dataset.t; draw(); };
    for (const tr of box.querySelectorAll('tr[data-k]')) tr.onclick = () => { openPanel('record'); showRecord(tr.dataset.k); };
  };
  draw();
};

(function(){
  const st = document.createElement('style');
  st.textContent = `
  .evt-tabs{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:6px}.evt-tabs button.on{border-color:var(--gold);color:var(--text)}
  .evt-tabs em{color:var(--muted);font-style:normal}
  .evt-list{width:100%;border-collapse:collapse}.evt-list th{text-align:left;color:var(--muted);font-weight:normal;padding:3px 6px}
  .evt-list td{padding:4px 6px;border-top:1px solid var(--line2)}.evt-list tr[data-k]{cursor:pointer}.evt-list tr[data-k]:hover{background:var(--hover)}
  .evt-tag{color:var(--gold);font-family:inherit}
  .fl-root{display:flex;flex-direction:column;gap:8px}
  .fl-top{display:flex;align-items:center;gap:8px}
  .fl-top input{flex:1;min-width:0}
  .fl-steps{position:relative;display:flex;flex-direction:column;gap:2px}
  .fl-step{display:grid;grid-template-columns:42px 1fr;padding:6px 4px 6px 0;border-radius:6px;position:relative}
  .fl-step:hover{background:var(--hover)}
  .fl-step.bad{box-shadow:inset 2px 0 0 #c4503f}
  .fl-step::before{content:"";position:absolute;left:16px;top:0;bottom:0;width:2px;background:var(--line2)}
  .fl-step:first-child::before{top:14px}.fl-step:last-child::before{bottom:calc(100% - 14px)}
  .fl-num{position:relative;z-index:1;width:32px;height:22px;border:2px solid var(--accent);border-radius:11px;text-align:center;
    line-height:18px;font-size:11.5px;font-weight:600;background:var(--panel)}
  .fl-step.end .fl-num{background:var(--gold);border-color:var(--gold);color:#1a1408}
  .fl-line{display:flex;align-items:center;gap:6px;min-height:28px;flex-wrap:nowrap;min-width:0}
  .fl-k{width:40px;flex:none;color:var(--muted);font-size:12px}
  .fl-line select,.fl-line input{height:26px;padding:2px 6px;min-width:0}
  .fl-line input.fl-t{flex:1 1 120px;width:0;min-width:80px}
  .fl-line input.fl-n{width:56px;flex:none}
  .fl-pick{height:26px;max-width:190px;flex:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:0 8px;
    border:1px solid var(--line2);border-radius:5px;background:var(--panel2);color:var(--text);cursor:pointer}
  .fl-pick.none{color:var(--muted);font-style:italic}
  .fl-sel{height:26px;flex:none;padding:0 6px;font-size:11.5px}
  .fl-x{flex:none;opacity:.6}.fl-x:hover{opacity:1}
  .fl-acts{display:flex;align-items:center;gap:6px;margin-top:2px;opacity:.75}
  .fl-step:hover .fl-acts{opacity:1}
  .fl-acts .sp{flex:1}
  .fl-foot{border-top:1px solid var(--line);padding-top:8px;display:flex;flex-direction:column;gap:4px}
  .fl-prob{font-size:12px;color:#d98b7e;cursor:pointer}.fl-prob.ok{color:#8fc98a;cursor:default}
  .fl-note{font-size:12px;color:var(--muted)}
  .fl-root{container-type:inline-size}
  .fl-j{display:flex;align-items:center;gap:5px;white-space:nowrap;color:var(--muted)}
  .fl-line.fl-off{opacity:.45}
  .fl-tree{margin-left:14px;border-left:1px solid var(--line);padding-left:10px;display:flex;flex-direction:column;gap:2px;align-items:flex-start}
  .fl-tree > .fl-ch{align-self:stretch;padding-top:4px}
  .fl-ch{position:relative}
  .fl-fold{position:absolute;left:-20px;top:7px;width:19px;height:19px;padding:0;font-size:15px;line-height:17px;background:var(--panel2);border:1px solid var(--line);border-radius:3px;color:var(--text)}
  @container (max-width:540px){.fl-line{flex-wrap:wrap;row-gap:4px}.fl-line .fl-k{width:100%}.fl-line input.fl-t{flex-basis:100%}}`;
  document.head.appendChild(st);
})();

async function flowDraw(box, key){
  FL.box = box; FL.key = key;
  box.innerHTML = '<div class="empty-note">Reading the quest…</div>';
  const got = await get('/api/flow?key=' + encodeURIComponent(key)).catch(e => ({error: e.message}));
  if (FL.box !== box) return;
  if (got.error){
    box.innerHTML = `<div class="empty-note">${esc(got.error)}</div>`;
    return;
  }
  Object.assign(FL, {flow: got.flow, problems: got.problems, when: got.when, then: got.then, types: got.types});
  flowRender();
}

function flowName(v){ return Array.isArray(v) ? (v[1] || v[0]) : (v || ''); }

function flowRender(){
  const box = FL.box, f = FL.flow;
  if (!box || !f) return;
  const bad = new Set(FL.problems.map(p => p.step));
  const opt = (map, on) => Object.entries(map).map(([k, l]) => `<option value="${k}"${String(k) === String(on) ? ' selected' : ''}>${esc(l)}</option>`).join('');
  const pick = (path, v, what) => `<button class="fl-pick${v ? '' : ' none'}" data-pick="${path}" data-what="${what}" title="${esc(flowName(v) || 'Pick')}">${esc(flowName(v) || {who: 'Who?', item: 'Which item?', thing: 'Which thing?', target: 'Marker on…'}[what.split(':')[0]] || 'Pick')}</button>`;
  const sel = path => `<button class="fl-sel" data-sel="${path}" title="Take the thing selected in the Render Window">Selected</button>`;
  // (what the player says and the answer: a line each under the step, wide enough to read what's typed)
  const sayLines = (w, p) => `<div class="fl-line fl-say"><span class="fl-k">Says</span><input class="fl-t" data-f="${p}.player" value="${esc(w.player || '')}" placeholder="The player says…" title="What the player says (the topic in the dialogue menu)"></div>` +
    `<div class="fl-line fl-say"><span class="fl-k">Answer</span><input class="fl-t" data-f="${p}.says" value="${esc(w.says || '')}" placeholder="They answer…" title="What they answer (voiced with Windows' voice or your own recording on their Dialogue card)"></div>`;
  // (the conversation as a tree, drawn in place (a tester, 2 Dec 2026; the owner's yes, 3 Dec): under an answer, the
  // player's choices, each with its answer, which leads to choices of its own or ends one of three ways)
  const FL_END = {next: 'Moves the quest on', back: 'Back to the choices', stop: 'Ends the talk'};
  const gates = (c, q) => {
    const item = c.requiresItem, flag = c.requiresFlag;
    const button = (a, text) => `<button class="sm" data-gate="${a}" data-path="${q}">${esc(text)}</button>`;
    return `<details class="fl-gates" ${item || flag ? 'open' : ''}><summary>Show only if…</summary>
      <div class="fl-line">${item ? 'Player has ' + pick(q + '.requiresItem', item, 'item') + button('clearItem','Remove') : button('item','+ Player has item')}</div>
      <div class="fl-line">${flag ? esc(flowName(flag.quest) + ' · ' + flag.name) + button('toggle',flag.value ? 'True' : 'False') + button('clearFlag','Remove') : button('flag','+ Quest flag')}</div></details>`;
  };
  const tree = (list, p) => `<div class="fl-tree">${(list || []).map((c, j) => {
      const q = `${p}.choices.${j}`, kids = (c.choices || []).length;
      const folded = kids && FL.folded && FL.folded.has(c.id);
      return `<div class="fl-ch"><div class="fl-line"><span class="fl-k">${kids ? `<button class="ib fl-fold" tabindex="-1" data-c="fold" data-id="${c.id}" title="${folded ? 'Show' : 'Fold away'} what follows">${folded ? '▸' : '▾'}</button>` : ''}Choice</span><input class="fl-t fl-pl" data-f="${q}.player" value="${esc(c.player || '')}" placeholder="The player says…" title="One of the player's choices">` +
        `<button class="ib fl-x" tabindex="-1" data-c="del" data-p="${q}" title="Take this choice away (and what follows it)">${icon('x')}</button></div>` +
        `<div class="fl-line"><span class="fl-k">Answer</span><input class="fl-t" data-f="${q}.says" value="${esc(c.says || '')}" placeholder="They answer…"></div>` +
        gates(c, q) + (folded ? `<div class="fl-line"><span class="fl-k"></span><button class="sm" data-c="fold" data-id="${c.id}" title="Show what follows">▸ ${kids} choice${kids > 1 ? 's' : ''}, folded</button></div>`
          : kids ? tree(c.choices, q) : `<div class="fl-line"><span class="fl-k"></span><select data-f="${q}.end" title="What happens after this answer">${opt(FL_END, c.end || 'next')}</select>` +
          `<button class="sm" data-c="add" data-p="${q}" title="Choices for the player after this answer">+ Choice</button></div>`) + '</div>';
    }).join('')}${(list || []).length ? `<button class="sm" data-c="add" data-p="${p}" title="Another choice here">+ Choice</button>` : ''}</div>`;
  const whenFields = (s, i) => {
    const w = s.when || {}, p = `s${i}.when`;
    switch (w.kind){
      case 'talk': return pick(p + '.who', w.who, 'who:NPC_') + sel(p + '.who:base');
      case 'give': return pick(p + '.item', w.item, 'item') + `<input class="fl-n" type="number" min="1" data-f="${p}.count" value="${w.count || 1}" title="How many">` +
        `<span>to</span>` + pick(p + '.who', w.who, 'who:NPC_') + sel(p + '.who:base');
      case 'kill': return pick(p + '.who', w.who, 'thing') + sel(p + '.who');
      case 'pickup': case 'read': case 'use': return pick(p + '.thing', w.thing, 'thing') + sel(p + '.thing');
      default: return '';
    }
  };
  const thenFields = (t, i, j) => {
    const p = `s${i}.then.${j}`;
    switch (t.kind){
      case 'journal': return `<input class="fl-t" data-f="${p}.text" value="${esc(t.text || '')}" placeholder="What the journal says">`;
      case 'objective': return `<input class="fl-t" data-f="${p}.text" value="${esc(t.text || '')}" placeholder="What the player is to do">` +
        pick(p + '.target', t.target, 'target') + sel(p + '.target');
      case 'give': case 'take': return pick(p + '.item', t.item, 'item') + `<input class="fl-n" type="number" min="1" data-f="${p}.count" value="${t.count || 1}" title="How many">`;
      case 'gold': return `<input class="fl-n" type="number" min="1" data-f="${p}.count" value="${t.count || 100}" title="How much">`;
      case 'enable': case 'disable': return pick(p + '.thing', t.thing, 'thing') + sel(p + '.thing');
      case 'friendship': return pick(p + '.thing', t.thing, 'thing') + sel(p + '.thing') +
        `<select data-f="${p}.rank" title="What they become to the player">${opt(Object.fromEntries(FL_RANKS), t.rank === undefined ? 1 : t.rank)}</select>`;
      default: return '';
    }
  };
  const off = f.journal === false;
  const steps = (f.steps || []).map((s, i) => `<div class="fl-step${s.ends ? ' end' : ''}${bad.has(s.id) ? ' bad' : ''}" data-i="${i}">
      <div class="fl-num" title="Stage ${s.stage}">${s.stage}</div><div>
      <div class="fl-line"><span class="fl-k">When</span><select data-f="s${i}.when.kind" title="${esc(FL_WHEN_TIP[(s.when || {}).kind] || '')}">${opt(FL.when, (s.when || {}).kind)}</select>${whenFields(s, i)}</div>
      ${['talk', 'give'].includes((s.when || {}).kind) ? sayLines(s.when, `s${i}.when`) + ((s.when.choices || []).length ? tree(s.when.choices, `s${i}.when`)
        : `<div class="fl-line"><span class="fl-k"></span><button class="sm" data-c="add" data-p="s${i}.when" title="Choices for the player after this answer: a conversation that branches">+ Choice</button></div>`) : ''}
      ${(s.then || []).map((t, j) => `<div class="fl-line${off && ['journal', 'objective'].includes(t.kind) ? ' fl-off' : ''}"${off && ['journal', 'objective'].includes(t.kind) ? ' title="Not in the quest while it’s off the journal (kept: tick In the journal to bring it back)"' : ''}><span class="fl-k">${j ? '' : 'Then'}</span><select data-f="s${i}.then.${j}.kind">${opt(FL.then, t.kind)}</select>${thenFields(t, i, j)}<button class="ib fl-x" data-a="unthen" data-j="${j}" title="Take this away">${icon('x')}</button></div>`).join('')}
      <div class="fl-acts"><button class="sm" data-a="then" title="Something that happens when this step is reached">+ Then</button>
        <select data-f="s${i}.ends" title="Does this step end the quest?">${opt({'': 'Goes on', done: 'Ends it: done', failed: 'Ends it: failed'}, s.ends || '')}</select>
        <span class="sp"></span>
        <button class="ib" data-a="up" title="Earlier"${i ? '' : ' disabled'}>${icon('up')}</button>
        <button class="ib" data-a="down" title="Later"${i < f.steps.length - 1 ? '' : ' disabled'}>${icon('down')}</button>
        <button class="ib" data-a="unstep" title="Take this step away">${icon('x')}</button></div>
      </div></div>`).join('');
  const probs = FL.problems.length ? FL.problems.map(p => `<div class="fl-prob" data-go="${p.step === null ? '' : p.step}">${esc(p.text)}</div>`).join('')
    : '<div class="fl-prob ok">No problems: Save, then Play to try it in the game.</div>';
  box.innerHTML = `<div class="fl-root">
    <div class="fl-top"><input class="dlg-in" data-f="title" value="${esc(f.title || '')}" placeholder="The quest's name" title="Its name in the journal">
      <select data-f="type" title="Where the journal lists it"${off ? ' disabled' : ''}>${opt(FL.types, f.type || 8)}</select>
      <label class="fl-j" title="Off: the player never sees this quest: no journal entry, no objectives. For a person's own lines, which in Skyrim must belong to a quest"><input type="checkbox" data-f="journal"${off ? '' : ' checked'}> In the journal</label></div>
    <div class="fl-steps">${steps}</div>
    <div><button class="sm" data-a="step">+ Step</button></div>
    <div class="fl-foot">${probs}<div class="fl-note">Each step is said only once the one before it is done. Objectives show when their step is reached and are done when the next one is.</div></div></div>`;
  flowWire(box);
}

// (a path like 's2.then.0.text' into the flow: the step's object and the last name)
function flowAt(path){
  const parts = path.split('.');
  let o = FL.flow;
  const first = parts.shift();
  if (first[0] === 's' && /^s\d+$/.test(first)) o = FL.flow.steps[+first.slice(1)];
  else return [FL.flow, first];
  while (parts.length > 1){ const k = parts.shift(); o = o[/^\d+$/.test(k) ? +k : k] = o[/^\d+$/.test(k) ? +k : k] || {}; }
  return [o, parts[0]];
}

function flowWire(box){
  for (const el of box.querySelectorAll('[data-f]')) el.onchange = () => {
    const [o, k] = flowAt(el.dataset.f);
    o[k] = el.type === 'checkbox' ? el.checked : el.type === 'number' ? Math.max(1, parseInt(el.value, 10) || 1) : el.dataset.f.endsWith('.rank') ? +el.value
      : el.dataset.f === 'type' ? +el.value : el.value;
    const structural = k === 'kind' || k === 'ends' || k === 'journal';
    flowSend(structural ? 'Quest: ' + (k === 'kind' ? 'what happens' : k === 'journal' ? (el.checked ? 'in the journal' : 'off the journal') : 'how it ends') : 'Quest: words', structural);
  };
  for (const el of box.querySelectorAll('[data-pick]')) el.onclick = async () => {
    const [what, type] = el.dataset.what.split(':');
    const types = type ? [type] : what === 'item' ? FL_ITEMS : null;
    if (!types){ toast('Select it in the Render Window, then press Selected'); return; }
    const k = await pickRecord(el, types, what === 'who' ? 'Who' : 'Which item');
    if (!k) return;
    const rec = await get('/api/record?key=' + encodeURIComponent(k)).catch(() => null);
    const [o, f] = flowAt(el.dataset.pick);
    o[f] = [k, rec ? (rec.name || rec.edid) : k];
    flowSend('Quest: ' + (what === 'who' ? 'who' : 'which item'), true);
  };
  for (const el of box.querySelectorAll('[data-sel]')) el.onclick = () => {
    const t = W.sel.length === 1 ? W.sel[0].userData.thing : null;
    if (!t){ toast('Select one thing in the Render Window first'); return; }
    const [path, base] = el.dataset.sel.split(':');
    const [o, f] = flowAt(path);
    if (base){
      if (t.type !== 'NPC_'){ toast('That isn\'t a person'); return; }
      o[f] = [t.bkey, t.name || t.base];
    } else o[f] = [t.key, t.name || t.base || t.key];
    flowSend('Quest: picked in the view', true);
  };
  for (const el of box.querySelectorAll('[data-a]')) el.onclick = () => {
    const a = el.dataset.a, stepEl = el.closest('.fl-step'), i = stepEl ? +stepEl.dataset.i : -1, steps = FL.flow.steps;
    if (a === 'step'){
      const stage = Math.max(0, ...steps.map(s => +s.stage || 0)) + 10;
      steps.push({id: null, stage, name: '', when: {kind: 'talk'}, then: [], ends: ''});
      return flowSend('Quest: a step', true);
    }
    if (a === 'unstep'){ steps.splice(i, 1); return flowSend('Quest: a step taken away', true); }
    if (a === 'up' || a === 'down'){
      const j = a === 'up' ? i - 1 : i + 1;
      [steps[i], steps[j]] = [steps[j], steps[i]];
      return flowSend('Quest: a step moved', true);
    }
    if (a === 'then'){ (steps[i].then = steps[i].then || []).push({kind: 'journal', text: ''}); return flowSend('Quest: something happens', true); }
    if (a === 'unthen'){ steps[i].then.splice(+el.dataset.j, 1); return flowSend('Quest: taken away', true); }
  };
  for (const el of box.querySelectorAll('[data-gate]')) el.onclick = async () => {
    const action = el.dataset.gate;
    // A text edit can finish saving while the picker is open. Resolve the current branch again.
    const questKey = FL.key;
    const current = () => {
      if (!el.isConnected || FL.key !== questKey) return null;
      const [parent, index] = flowAt(el.dataset.path);
      return parent[index];
    };
    let choice = current();
    if (!choice) return;
    if (action === 'toggle') choice.requiresFlag.value = !choice.requiresFlag.value;
    else if (action === 'clearFlag') delete choice.requiresFlag;
    else if (action === 'clearItem') delete choice.requiresItem;
    else {
      const isFlag = action === 'flag';
      const key = await pickRecord(el, isFlag ? ['QUST'] : FL_ITEMS, isFlag ? 'Which quest?' : 'Which item?');
      if (!key || !current()) return;
      const record = await get('/api/record?key=' + encodeURIComponent(key)).catch(() => null);
      const target = [key, record?.edid || record?.name || key];
      if (!(choice = current())) return;
      if (isFlag) {
        const result = await get('/api/quest/variables?key=' + encodeURIComponent(key)).catch(() => null);
        if (!(choice = current())) return;
        const vars = (result?.variables || []).filter(v => v.type === 'bool');
        if (!vars.length) return toast(result?.error || 'No Boolean flags found. Check the attached script source and Conditional declarations.');
        const list = document.createElement('select');
        list.add(new Option('Choose a Boolean flag…',''));
        vars.forEach((v,i) => list.add(new Option(v.name + ' · ' + v.script, String(i))));
        list.onchange = () => {
          if (!list.value || !(choice = current())) return;
          const v = vars[Number(list.value)];
          choice.requiresFlag = {quest:target, name:v.name, vm:v.vm, value:true};
          flowSend('Quest: show choice by flag',true);
        };
        el.parentElement.querySelector('select')?.remove();
        el.after(list);list.focus();return;
      }
      choice.requiresItem = target;
    }
    flowSend('Quest: change choice requirements',true);
  };
  for (const el of box.querySelectorAll('[data-c]')) el.onclick = () => {
    if (el.dataset.c === 'fold'){
      FL.folded = FL.folded || new Set();
      const id = +el.dataset.id;
      FL.folded.has(id) ? FL.folded.delete(id) : FL.folded.add(id);
      return flowRender();
    }
    if (el.dataset.c === 'add'){
      const [o, f] = flowAt(el.dataset.p + '.choices');
      (o[f] = o[f] || []).push({player: '', says: '', end: 'next'});
      flowSend('Quest: a choice', true).then(() => { const inp = [...FL.box.querySelectorAll('.fl-pl')].find(x => !x.value); if (inp){ inp.focus(); inp.scrollIntoView({block: 'nearest'}); } });
    } else {
      const [o, f] = flowAt(el.dataset.p);
      o.splice(+f, 1);
      flowSend('Quest: a choice taken away', true);
    }
  };
  for (const el of box.querySelectorAll('.fl-prob[data-go]')) el.onclick = () => {
    const at = FL.flow.steps.findIndex(s => String(s.id) === el.dataset.go);
    const s = at >= 0 && box.querySelector(`.fl-step[data-i="${at}"]`);
    if (s){ s.scrollIntoView({block: 'nearest'}); const inp = s.querySelector('input,button.fl-pick.none'); if (inp) inp.focus(); }
  };
}

// (the whole flow sent, the quest made again: one Undo; the page keeps what it shows, only redrawn for new parts)
async function flowSend(label, redraw){
  const key = FL.key;
  // (the flow as it is now goes with this send, and only the newest send's answer replaces what's shown: a field
  // left by clicking + Choice sent the old flow, and its answer came back over the choice just added (3 Dec 2026))
  const seq = FL.seq = (FL.seq || 0) + 1, flow = JSON.parse(JSON.stringify(FL.flow));
  const job = FL.sending = (FL.sending || Promise.resolve()).then(async () => {
    const got = await post('/api/flow', {key, flow, label});
    if (got.error){ fail(got.error); return flowDraw(FL.box, key); }
    if (got.edits) showEdits(got.edits);
    if (FL.key !== key || seq !== FL.seq) return;
    FL.flow = got.flow; FL.problems = got.problems;
    if (typeof CS !== 'undefined' && CS.key === key && CS.el){ const hb = CS.el.querySelector('.cs-h b'); if (hb) hb.textContent = got.flow.title || ''; }
    if (redraw) flowRender();
    else {
      const foot = FL.box.querySelector('.fl-foot');
      const bad = new Set(FL.problems.map(p => p.step));
      FL.box.querySelectorAll('.fl-step').forEach((el, i) => el.classList.toggle('bad', bad.has(FL.flow.steps[i] && FL.flow.steps[i].id)));
      if (foot){ const tmp = document.createElement('div'); flowRenderProblems(tmp); foot.querySelectorAll('.fl-prob').forEach(x => x.remove()); foot.prepend(...tmp.children); flowWire(FL.box); }
    }
  });
  return job;
}
function flowRenderProblems(into){
  into.innerHTML = FL.problems.length ? FL.problems.map(p => `<div class="fl-prob" data-go="${p.step === null ? '' : p.step}">${esc(p.text)}</div>`).join('')
    : '<div class="fl-prob ok">No problems: Save, then Play to try it in the game.</div>';
}

async function flowNewQuest(){
  if (!S.state || !S.state.forms){ toast('Still reading the game'); return; }
  const title = await askText('New quest', 'Its name in the journal', '');
  if (!title || !title.trim()) return;
  const got = await post('/api/flow/new', {title: title.trim()});
  if (got.error){ fail(got.error); return; }
  if (got.edits) showEdits(got.edits);
  CS.tab.QUST = 'flow';
  await characterSheet(got.key);
  toast('A new quest: say what moves it on, step by step (one Undo each change)', 'ok', 6000);
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'New quest…', run: flowNewQuest});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'New quest…', icon: 'plus', group: 'Tools', run: flowNewQuest});
    return E;
  };
}
