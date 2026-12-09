// ---------- Agent chat's step helper (the owner, 9 Dec 2026: "a step-by-step prompt helper so people don't get lost") ----------
// Starters (Dungeon, House, Town, Character, Quest, Landscape) turn a few choices into a list of steps built on the
// tools that do a whole job in one call; a long request is offered as a checklist of its jobs (chatserve.split_jobs).
// The checklist can be edited, reordered, unticked; Next runs one step as one short request of its own, Run all runs
// them in order and stops at the first that fails, saying why. After a request, a few likely next steps
// (chatserve.next_steps) show as chips under the conversation. Kept in localStorage while the page lives.
const STEPS = Object.assign({list: [], running: -1, all: false, from: 0, card: null, catch: null},
  (() => { try { return {list: JSON.parse(localStorage.getItem('skyforge-chatsteps') || '[]')}; } catch (e) { return {}; } })());
for (const s of STEPS.list) if (s.state === 'running') s.state = 'todo';
const stHelp = document.createElement('div');
stHelp.className = 'ach-help';
achBox.insertBefore(stHelp, achQ('.ach-foot'));
const stStart = document.createElement('div');
stStart.className = 'ach-start';
achQ('.ach-foot').insertBefore(stStart, achQ('.ach-in'));
{
  const st = document.createElement('style');
  st.textContent = `
.ach-start{display:flex;gap:4px;flex-wrap:wrap}
.ach-start button{padding:2px 8px;font-size:12px;flex:none}
.ach-help{flex:none;max-height:46%;overflow:auto;border-top:1px solid var(--line)}
.ach-help:empty{display:none}
.ach-sbox{padding:8px;display:flex;flex-direction:column;gap:6px}
.ach-sbox h4{margin:0;font-size:12.5px;color:var(--accent2);display:flex;align-items:center;gap:6px}
.ach-sbox h4 span{flex:1}
.ach-step{display:flex;align-items:center;gap:5px;font-size:12.5px}
.ach-step input[type=text]{flex:1;min-width:0;padding:2px 6px}
.ach-step .n{width:16px;color:var(--muted);text-align:right;flex:none}
.ach-step .s{width:14px;flex:none;text-align:center}
.ach-step .s.done{color:var(--ok)}.ach-step .s.failed{color:var(--red)}
.ach-step button{padding:0 5px;flex:none}
.ach-step.off input[type=text]{opacity:.5;text-decoration:line-through}
.ach-snote{font-size:11.5px;color:var(--muted);margin-left:40px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ach-snote.bad{color:var(--red)}
.ach-sbtn{display:flex;gap:6px;flex-wrap:wrap}
.ach-form{display:grid;grid-template-columns:88px 1fr;gap:5px 8px;align-items:center;font-size:12.5px}
.ach-form label{color:var(--muted)}
.ach-ticks{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:4px 12px}
.ach-ticks label{color:var(--text);display:flex;align-items:center;gap:4px}
.ach-catch{padding:6px 8px;display:flex;align-items:center;gap:6px;font-size:12.5px;background:var(--hover)}
.ach-catch span{flex:1}
.ach-next{display:flex;flex-wrap:wrap;gap:4px;align-items:center;font-size:12px;color:var(--muted)}
.ach-next button{padding:1px 8px;font-size:12px}`;
  document.head.appendChild(st);
}

function stSave(){ localStorage.setItem('skyforge-chatsteps', JSON.stringify(STEPS.list)); }

// ---- where I'm looking: the point under the middle of the Render Window, and a facing back toward the camera
function stHere(){
  try {
    const [x, y, , h] = playSpot();
    const out = typeof OUT !== 'undefined' && !!OUT.world;
    const face = Math.round(((h * 180 / Math.PI) + 180 + 360) % 360);
    return {x: Math.round(x), y: Math.round(y), face, out, cell: S.openCell, name: S.openName || S.openCell};
  } catch (e) { return null; }
}
function stWhere(h){
  return h && h.cell ? `in ${h.out ? 'the outdoor cell' : 'the place'} ${h.cell} at x ${h.x}, y ${h.y}` : 'where I am looking';
}

// ---- starters: a few choices -> steps on the one-call tools
const ST_KINDS = {
  dwemer: {label: 'Dwemer ruin', foes: 'LvlDwarvenSphere, LvlDwarvenSpider, LvlDwarvenCenturion', chest: 'TreasDwarvenChestBoss'},
  nordic: {label: 'Nordic tomb', foes: 'LvlDraugrMelee1HMale, LvlDraugrMissileMale, LvlDraugrBossMale', chest: 'TreasDraugrChestBoss'},
  cave: {label: 'Cave', foes: 'LvlBanditMelee1H, LvlBanditMissile, LvlBanditBoss', chest: 'TreasBanditChestBoss'},
  imperial: {label: 'Imperial fort', foes: 'LvlBanditMelee1H, LvlBanditMissile, LvlBanditBoss', chest: 'TreasBanditChestBoss'},
  mine: {label: 'Mine', foes: 'LvlBanditMelee1H, LvlBanditMissile, LvlBanditBoss', chest: 'TreasBanditChestBoss'},
  ice: {label: 'Ice cave', foes: 'LvlFalmerMelee, LvlFalmerMissile, LvlFalmerBoss', chest: 'TreasFalmerChestBoss'},
};
const STARTERS = {
  Dungeon: {fields: [['name', 'Name', 'text', 'My Dungeon'], ['style', 'Style', Object.entries(ST_KINDS).map(([k, v]) => [k, v.label])],
                     ['size', 'Size', [['small', 'Small'], ['medium', 'Medium'], ['large', 'Large']], 'medium']],
            ticks: [['furnish', 'Furnished', 1], ['foes', 'Enemies', 1], ['loot', 'Rich loot', 1], ['outside', 'Entrance here', 1],
                    ['lever', 'Door opened by a lever', 0], ['nav', 'Navmesh', 1], ['marker', 'Map marker', 0]],
            steps: (v, h) => {
              const k = ST_KINDS[v.style];
              return [`Build a ${v.size} ${v.style} dungeon called "${v.name}" with build_dungeon (style "${v.style}", contents "${v.furnish ? 'furnish' : 'empty'}", options loot ${v.loot ? 1 : 0.3}, danger ${v.foes ? 1 : 0}).`,
                v.foes && `Place enemies in its rooms: ${k.foes} (NPC_ records), a few a room and the strongest in the last room.`,
                v.loot && `Put a boss chest (${k.chest}, CONT) in its last room.`,
                v.outside && `Build its entrance outside with build_outside ${stWhere(h)}, facing ${h ? h.face : 180} degrees.`,
                v.lever && 'Lock the entrance door to a lever: place a lever (DweLever01 or NorLever01, ACTI) hidden near the outside door, then set_thing_properties on that door: activate {refs: [{ref: the lever}], parent_only: true}.',
                v.nav && 'Generate the navmesh for the dungeon (generate_navmesh).',
                v.marker && `Place a map marker named "${v.name}" at the entrance (place_map_marker).`];
            }},
  House: {fields: [['name', 'Name', 'text', 'My House'], ['like', 'Like the houses of', [['whiterun', 'Whiterun'], ['windhelm', 'Windhelm'], ['riften', 'Riften'], ['solitude', 'Solitude'], ['markarth', 'Markarth']]],
                   ['size', 'Size', [['small', 'Small'], ['medium', 'Medium'], ['large', 'Large']], 'medium']],
          ticks: [['furnish', 'Furnished', 1], ['home', 'Player home', 0], ['outside', 'Outside here', 1], ['marker', 'Map marker', 0]],
          steps: (v, h) => [`Build a ${v.size} house called "${v.name}" in the style of ${v.like} with build_house (furnish ${v.furnish ? 'true' : 'false'}, home ${v.home ? 'true' : 'false'}).`,
            v.outside && `Build its outside with build_outside ${stWhere(h)}, its door facing ${h ? h.face : 180} degrees.`,
            v.marker && `Place a map marker named "${v.name}" at its door (place_map_marker).`]},
  Town: {fields: [['from', 'Like', [['Riverwood', 'Riverwood'], ['Ivarstead', 'Ivarstead'], ['Dragon Bridge', 'Dragon Bridge'], ['Rorikstead', 'Rorikstead'], ['Karthwasten', 'Karthwasten']]],
                  ['name', 'Name', 'text', 'My Town']],
         ticks: [['marker', 'Map marker', 1], ['nav', 'Navmesh', 1]],
         steps: (v, h) => [`Copy the layout of ${v.from} ${stWhere(h)} with copy_layout (from_place: ${v.from}).`,
           v.marker && `Place a map marker named "${v.name}" in its middle (place_map_marker, travel true).`,
           v.nav && 'Generate the navmesh round it (generate_navmesh, around true).']},
  Character: {fields: [['name', 'Name', 'text', 'Hilda'], ['role', 'Role', [['villager', 'Villager'], ['merchant', 'Merchant'], ['follower', 'Follower'], ['guard', 'Guard']]],
                       ['race', 'Race', [['Nord', 'Nord'], ['Imperial', 'Imperial'], ['Breton', 'Breton'], ['Redguard', 'Redguard'], ['Dark Elf', 'Dark Elf'], ['Wood Elf', 'Wood Elf'], ['High Elf', 'High Elf'], ['Orc', 'Orc'], ['Khajiit', 'Khajiit'], ['Argonian', 'Argonian']]],
                       ['hello', 'Greeting', 'text', 'Welcome, traveller.']],
              ticks: [],
              steps: (v, h) => [`Make a new character "${v.name}" (${v.race}, a ${v.role}) with new_record, copying a game character of that race and role (NPC_).`,
                `Place ${v.name} ${stWhere(h)} with place_objects.`,
                v.role === 'follower' && `Make ${v.name} a follower (the companion route: skyforge_api_routes "companion").`,
                v.role === 'merchant' && `Make ${v.name} a merchant (the merchant route: skyforge_api_routes "merchant").`,
                v.hello && `Give ${v.name} the greeting "${v.hello}" with add_dialogue (greeting true).`]},
  Quest: {fields: [['title', 'Title', 'text', 'A Lost Heirloom'], ['giver', 'Given by', 'text', 'the person selected'],
                   ['goal', 'Goal', [['fetch', 'Bring back an item'], ['kill', 'Kill someone'], ['talk', 'Talk to someone']]],
                   ['gold', 'Reward (gold)', 'text', '100']],
          ticks: [],
          steps: v => [`Make a new quest titled "${v.title}" with quest_flow (new_title).`,
            `Set its steps with set_quest_flow: it starts when the player talks to ${v.giver}; then ${v.goal === 'fetch' ? 'the player picks up the item and gives it to them' : v.goal === 'kill' ? 'the player kills the target' : 'the player talks to the other person'}; the last step gives ${v.gold} gold and ends the quest. Journal lines and objectives for each step.`]},
  Landscape: {fields: [['what', 'Make', [['hill', 'A hill'], ['lake', 'A lake'], ['flat', 'Flat ground'], ['road', 'A road to the next town']]],
                       ['size', 'Size', [['small', 'Small'], ['medium', 'Medium'], ['large', 'Large']], 'medium']],
              ticks: [],
              steps: (v, h) => [v.what === 'flat' ? `Level the ground ${stWhere(h)} (flatten_ground, r ${v.size === 'small' ? 600 : v.size === 'large' ? 2400 : 1200}).`
                : v.what === 'road' ? `Lay a road from ${stWhere(h)} to the nearest town with lay_road.`
                : `Make a ${v.size} ${v.what} ${stWhere(h)} with the Land tools (skyforge_api_routes "land", then /api/landgen/make, shape ${v.what}).`]},
};

function stDraw(){
  stStart.innerHTML = Object.keys(STARTERS).map(k => `<button data-k="${k}" title="${k}: a few choices, then a list of steps to run">${k}</button>`).join('');
  if (STEPS.card) return stCard(STEPS.card);
  if (STEPS.catch) return void (stHelp.innerHTML = `<div class="ach-catch"><span>That's ${STEPS.catch.jobs.length} jobs. Split into steps?</span>` +
    `<button class="primary" data-a="split">Split into steps</button><button data-a="asis">Send as is</button></div>`);
  if (!STEPS.list.length){ stHelp.innerHTML = ''; return; }
  const run = STEPS.running >= 0, n = STEPS.list.length;
  const left = STEPS.list.filter(s => s.on && s.state !== 'done').length;
  stHelp.innerHTML = `<div class="ach-sbox"><h4><span>Steps · ${n - left} of ${n} done</span><button data-a="clear" title="Take the list away (what was made stays)" ${run ? 'disabled' : ''}>Clear</button></h4>` +
    STEPS.list.map((s, i) => {
      const mark = s.state === 'running' ? '<span class="s"><span class="sp" style="display:inline-block;width:9px;height:9px;border:2px solid var(--accent);border-right-color:transparent;border-radius:50%;animation:alspin .8s linear infinite"></span></span>'
        : s.state === 'done' ? '<span class="s done">✓</span>' : s.state === 'failed' ? '<span class="s failed">✕</span>' : '<span class="s"></span>';
      return `<div class="ach-step ${s.on ? '' : 'off'}" data-i="${i}"><input type="checkbox" ${s.on ? 'checked' : ''} ${run ? 'disabled' : ''} title="Run this step">` +
        `<span class="n">${i + 1}.</span><input type="text" value="${esc(s.text)}" title="${esc(s.text)}" ${run ? 'disabled' : ''}>${mark}` +
        `<button data-a="up" title="Move up" ${run || !i ? 'disabled' : ''}>↑</button><button data-a="down" title="Move down" ${run || i === n - 1 ? 'disabled' : ''}>↓</button>` +
        `<button data-a="del" title="Remove this step" ${run ? 'disabled' : ''}>×</button></div>` +
        (s.note ? `<div class="ach-snote ${s.state === 'failed' ? 'bad' : ''}" title="${esc(s.note)}">${esc(s.note)}</div>` : '');
    }).join('') +
    `<div class="ach-sbtn"><button data-a="add" ${run ? 'disabled' : ''}>+ Step</button><span style="flex:1"></span>` +
    `<button data-a="next" ${run || !left ? 'disabled' : ''} title="Run the next ticked step that isn't done">Next</button>` +
    `<button class="primary" data-a="all" ${run || !left ? 'disabled' : ''} title="Run the ticked steps in order; stops at the first that fails">Run all</button></div></div>`;
}

function stCard(k){
  const c = STARTERS[k], h = stHere();
  stHelp.innerHTML = `<div class="ach-sbox"><h4><span>${k}</span></h4><div class="ach-form">` +
    c.fields.map(([id, lab, kind, dflt]) => `<label>${lab}</label>` + (kind === 'text'
      ? `<input data-f="${id}" value="${esc(dflt || '')}">`
      : `<select data-f="${id}">${kind.map(([v, t]) => `<option value="${esc(v)}" ${v === dflt ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select>`)).join('') +
    (c.ticks.length ? `<div class="ach-ticks">${c.ticks.map(([id, lab, on]) => `<label><input type="checkbox" data-f="${id}" ${on ? 'checked' : ''}>${lab}</label>`).join('')}</div>` : '') +
    `</div><div class="ach-snote" style="margin:0">Where: ${h && h.cell ? esc('where the Render Window looks, in ' + (h.name || h.cell)) : 'open a place first: steps say "where I am looking"'}.</div>` +
    `<div class="ach-sbtn"><span style="flex:1"></span><button data-a="cancel">Cancel</button><button class="primary" data-a="make">Make the steps</button></div></div>`;
}

function stValues(){
  const v = {};
  for (const el of stHelp.querySelectorAll('[data-f]')) v[el.dataset.f] = el.type === 'checkbox' ? el.checked : el.value.trim();
  return v;
}
function stSet(texts){
  STEPS.list = texts.filter(Boolean).map(t => ({text: t, on: true, state: 'todo', note: ''}));
  stSave(); stDraw();
}

stStart.onclick = e => {
  const b = e.target.closest('button[data-k]');
  if (!b) return;
  if (STEPS.running >= 0) return toast('A step is running: wait, or Stop it');
  STEPS.card = b.dataset.k; STEPS.catch = null; stDraw();
};
stHelp.addEventListener('change', e => {
  const row = e.target.closest('.ach-step');
  if (!row) return;
  const s = STEPS.list[+row.dataset.i];
  if (e.target.type === 'checkbox') s.on = e.target.checked;
  else { s.text = e.target.value.trim() || s.text; s.state = s.state === 'done' ? 'done' : 'todo'; }
  stSave(); stDraw();
});
stHelp.addEventListener('keydown', e => e.stopPropagation());       // (typing in a step never runs a key)
stHelp.addEventListener('click', async e => {
  const b = e.target.closest('button[data-a]');
  if (!b) return;
  const a = b.dataset.a, row = b.closest('.ach-step'), i = row ? +row.dataset.i : -1, L = STEPS.list;
  if (a === 'up' || a === 'down'){ const j = a === 'up' ? i - 1 : i + 1; [L[i], L[j]] = [L[j], L[i]]; }
  else if (a === 'del') L.splice(i, 1);
  else if (a === 'add') L.push({text: 'A new step: say what to do', on: true, state: 'todo', note: ''});
  else if (a === 'clear') L.length = 0;
  else if (a === 'cancel') STEPS.card = null;
  else if (a === 'make'){ const k = STEPS.card; STEPS.card = null; return stSet(STARTERS[k].steps(stValues(), stHere())); }
  else if (a === 'split'){ const jobs = STEPS.catch.jobs; STEPS.catch = null; achQ('.ach-in').value = ''; return stSet(jobs); }
  else if (a === 'asis'){ STEPS.catch = null; stDraw(); return stSendRaw(); }
  else if (a === 'next' || a === 'all'){ STEPS.all = a === 'all'; return stNext(); }
  stSave(); stDraw();
});

// ---- running: one step = one short request; its outcome read from the events it made
async function stNext(){
  const i = STEPS.list.findIndex(s => s.on && s.state !== 'done');
  if (i < 0){ STEPS.all = false; stDraw(); achDraw(); return; }
  const s = STEPS.list[i], n = STEPS.list.length;
  const plan = STEPS.list.map((x, j) => (j + 1) + '. ' + x.text).join('\n');
  const first = !STEPS.list.some(x => x.state === 'done' || x.state === 'failed');
  const text = `Step ${i + 1} of ${n}: ${s.text}\nDo only this step, with as few lookups as you can; the others come after.` +
    (first ? '\nThe whole plan:\n' + plan : '');
  STEPS.from = Math.max(0, ...[...ACH.ev.keys()]);
  STEPS.running = i; s.state = 'running'; s.note = '';
  stDraw();
  const r = await post('/api/chat/send', Object.assign({text}, achWhere()));
  if (r.error){ s.state = 'failed'; s.note = r.error; STEPS.running = -1; STEPS.all = false; stSave(); return stDraw(); }
  ACH.busy = true; achDrawBar();
  await achPoll(); achTick();
}
function stFinished(){
  const i = STEPS.running, s = STEPS.list[i];
  STEPS.running = -1;
  if (!s) return;
  const evs = [...ACH.ev.values()].filter(e => e.n > STEPS.from);
  const bad = evs.find(e => e.kind === 'error' || (e.kind === 'note' && /^Stopped/.test(e.text)));
  const made = evs.filter(e => e.kind === 'tool' && e.changed).length;
  const said = [...evs].reverse().find(e => e.kind === 'model' && e.text);
  if (bad){ s.state = 'failed'; s.note = bad.text; STEPS.all = false; }
  else { s.state = 'done'; s.note = made ? made + (made === 1 ? ' change' : ' changes') + (said ? ' · ' + said.text.split('\n')[0].slice(0, 140) : '') : (said ? said.text.split('\n')[0].slice(0, 160) : 'No change'); }
  stSave(); stDraw();
  if (STEPS.all && s.state === 'done') stNext();
  else achDraw();               // (the what-next chips under the conversation)
}

// ---- the catch: a long request offered as steps before it's sent
async function stSendRaw(){ STEPS.raw = true; try { await achSend(); } finally { STEPS.raw = false; } }
{
  const _send = achSend;
  achSend = async function(){
    if (ACH.busy || STEPS.raw || STEPS.running >= 0) return _send();
    const text = achQ('.ach-in').value.trim();
    if (text){
      let jobs = [];
      try { jobs = (await get('/api/chat/split?text=' + encodeURIComponent(text))).jobs || []; } catch (e) {}
      if (jobs.length >= 3){ STEPS.catch = {jobs}; STEPS.card = null; stDraw(); return; }
    }
    return _send();
  };
  achQ('.ach-go').onclick = () => achSend().catch(fail);
  const _poll = achPoll;
  achPoll = async function(){
    await _poll();
    // (finished only once the server has this step's own message and isn't busy: a poll already on its way as the
    // step was sent answered "not busy" and ticked it done at once)
    if (STEPS.running >= 0 && !ACH.busy && [...ACH.ev.values()].some(e => e.kind === 'user' && e.n > STEPS.from)) stFinished();
  };
  // (what's next: chips under the conversation once a request is done)
  const _draw = achDraw;
  achDraw = function(){
    _draw();
    const next = !ACH.busy && STEPS.running < 0 && ACH.next && ACH.next.length ? ACH.next : null;
    if (!next || !ACH.ev.size) return;
    const list = achQ('.ach-list');
    list.insertAdjacentHTML('beforeend', `<div class="ach-next">Next: ${next.map((x, i) => `<button data-nx="${i}" title="${esc(x.say)}">${esc(x.label)}</button>`).join('')}</div>`);
  };
  achQ('.ach-list').addEventListener('click', e => {
    const b = e.target.closest('button[data-nx]');
    if (!b || ACH.busy) return;
    const x = ACH.next[+b.dataset.nx];
    achQ('.ach-in').value = x.say;
    stSendRaw().catch(fail);
  });
  stDraw();
}
