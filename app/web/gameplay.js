// ---------- Gameplay (the Gameplay menu ›): skills and perks, magic, arms and armour ----------
// The owner, 30 Nov 2026: perks, skill trees, spells, shouts, weapons and armour were all editable, but only through
// the Object Window's kind picker: "nobody can find that". Three panels, floated over the Render Window when first
// opened (then moved, docked, closed, resized like any panel), each also on right-click › Tools and in its search:
//  - Skills and perks: the actor values that have a perk tree (gameplay.py learns which from the data), the tree
//    drawn by skilltree.js (add, connect, move, remove); clicking a perk opens its sheet; New perk copies the picked
//    one (or one searched for) into the tree, led to from it.
//  - Magic: spells, lesser powers, powers, abilities, shouts with their words, enchantments, scrolls, by the game's
//    own types (SPIT type, SHOU, ENCH, SCRL), with school, level and cost; cost changes in place (with "Cost set by
//    hand", or the game works it out again).
//  - Arms and armour: weapons, armour and ammunition in one sortable table; damage / armour, weight and value change
//    in place (one Undo each, through /api/record/edit).
// A row's click opens its sheet (SHEETS below) or the Record panel; New copies the picked row (/api/record/new). After
// any change or Undo the lists ask again only for the records that are (or were) edited: ?edited=1&keys=…
if (!ICONS.sword) ICONS.sword = 'M20 4l-9.5 9.5 M20 4h-4.5 M20 4v4.5 M7.5 12.5l4 4 M6 18l3.5-3.5 M4 20l2-2';
if (!ICONS.spark) ICONS.spark = 'M12 3v5 M12 16v5 M3 12h5 M16 12h5 M6.5 6.5l2.5 2.5 M15 15l2.5 2.5 M6.5 17.5L9 15 M15 9l2.5-2.5';

// (sheets for the records these windows open: the same window as a character's)
SHEETS.SPEL = [['details', 'Details', 'spark', ['FULL', 'SPIT', 'ETYP', 'DESC']], ['effects', 'Effects', 'layers', ['EFID']]];
SHEETS.SCRL = [['details', 'Details', 'spark', ['FULL', 'DATA', 'SPIT', 'ETYP', 'DESC']], ['effects', 'Effects', 'layers', ['EFID']],
  ['keywords', 'Keywords', 'record', ['KWDA']]];
SHEETS.ENCH = [['details', 'Details', 'spark', ['FULL', 'ENIT']], ['effects', 'Effects', 'layers', ['EFID']]];
SHEETS.SHOU = [['details', 'Details', 'spark', ['FULL', 'DESC', 'MDOB']], ['words', 'Words', 'layers', ['SNAM']]];
SHEETS.WEAP = [['details', 'Details', 'sword', ['FULL', 'DESC', 'EITM']], ['stats', 'Stats', 'star', ['DATA', 'DNAM', 'CRDT']],
  ['keywords', 'Keywords', 'record', ['KWDA']]];
SHEETS.ARMO = [['details', 'Details', 'cube', ['FULL', 'DESC', 'BOD2', 'MODL', 'EITM']], ['stats', 'Stats', 'star', ['DATA', 'DNAM']],
  ['keywords', 'Keywords', 'record', ['KWDA']]];
SHEETS.AMMO = [['details', 'Details', 'sword', ['FULL', 'DESC', 'DATA']], ['keywords', 'Keywords', 'record', ['KWDA']]];

const GP = {
  sk: {list: null, key: localStorage.getItem('skyforge-gp-skill') || '', ctx: null},
  mg: {rows: null, kind: localStorage.getItem('skyforge-gp-mkind') || 'spell', q: '', school: '', sort: ['name', 1], sel: null, all: false},
  ar: {rows: null, kind: localStorage.getItem('skyforge-gp-akind') || 'all', q: '', sort: ['name', 1], sel: null, all: false},
};
const GP_LEVELS = [[100, 'Master'], [75, 'Expert'], [50, 'Adept'], [25, 'Apprentice'], [0, 'Novice']];
const gpLevel = n => (GP_LEVELS.find(([v]) => n >= v) || GP_LEVELS[4])[1];
const gpNum = v => v === undefined || v === null || v === '' ? '' : (+v).toLocaleString(undefined, {maximumFractionDigits: 2});
const gpShown = el => !!(el && el.isConnected && el.offsetParent !== null);

// (a panel floated over the Render Window the first time, as Dialogue views)
function gpPanel(id, title, ico, el){
  panel(id, title, ico, el);
  if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes(id)) && !DOCK.layout.float[id] && !DOCK.layout.closed.includes(id))
    DOCK.layout.closed.push(id);
}
function gpOpen(id, w, h){
  // (the first time over the Render Window; after that where it was left)
  const r = document.getElementById('render').getBoundingClientRect();
  openPanel(id, {x: r.left + 24, y: r.top + 24, w: Math.max(560, Math.min(w, r.width - 48)), h: Math.max(360, Math.min(h, r.height - 48))});
}
// (a record opened: its sheet when it has one, else the Record panel)
async function gpOpenRecord(key, type){
  if (type && SHEETS[type]) return characterSheet(key);
  openPanel('record'); showRecord(key);
}
async function gpDuplicate(key, done){
  const made = await post('/api/record/new', {from: key});
  if (made.error) return fail(made.error);
  showEdits(made.edits);
  toast('Made ' + ((made.edits && made.edits.undo) || 'a copy').replace(/^New /, '') + ': it gets a form ID of its own at Save', 'ok');
  if (done) await done(made.key);
  return made.key;
}

// ======================= Skills and perks =======================
const gpSkBox = document.createElement('div');
gpSkBox.className = 'gp gp-sk';
gpSkBox.innerHTML = `<div class="gp-skl"></div><div class="gp-skr"><div class="gp-skh"></div><div class="gp-tree"></div></div>`;
gpPanel('skills', 'Skills and perks', 'star', gpSkBox);

function skillsOpen(){ gpOpen('skills', 980, 640); }         // (openPanel, wrapped below, fills it)
async function gpSkLoad(){
  if (GP.sk.loading) return;
  GP.sk.loading = true;
  try { await gpSkRead(); } finally { GP.sk.loading = false; }
}
async function gpSkRead(){
  const list = gpSkBox.querySelector('.gp-skl');
  if (!GP.sk.list) list.innerHTML = '<div class="empty-note">Reading the skills…</div>';
  let got;
  try { got = await get('/api/gameplay/skills'); }
  catch (e){ list.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return; }
  if (!got || !Array.isArray(got.skills)){
    // (reopened as Skyforge starts, before the game has loaded: wait for it rather than stop on an empty answer)
    list.innerHTML = '<div class="empty-note">Waiting for the game to load…</div>';
    setTimeout(() => { if (gpSkBox.isConnected) gpSkLoad(); }, 2000);
    return;
  }
  GP.sk.list = got.skills;
  if (!GP.sk.list.some(s => s.key === GP.sk.key)) GP.sk.key = GP.sk.list.length ? GP.sk.list[0].key : '';
  gpSkList();
  await gpSkShow(GP.sk.key);
}
function gpSkList(){
  const box = gpSkBox.querySelector('.gp-skl');
  box.innerHTML = GP.sk.list.length ? GP.sk.list.map(s =>
    `<button class="gp-skt${s.key === GP.sk.key ? ' on' : ''}" data-k="${esc(s.key)}" title="${esc(s.desc || s.name)}${s.plugin !== 'Skyrim.esm' ? ' (' + esc(s.plugin) + ')' : ''}">` +
    `<b>${esc(s.name)}</b><span>${s.perks}</span>${s.changed || s.new ? '<i title="Changed since Save">●</i>' : ''}</button>`).join('')
    : '<div class="empty-note">No skill has a perk tree in these plugins</div>';
  for (const b of box.querySelectorAll('.gp-skt')) b.onclick = () => gpSkShow(b.dataset.k);
}
async function gpSkShow(key){
  if (!key) return;
  const changing = key !== GP.sk.key;
  GP.sk.key = key; localStorage.setItem('skyforge-gp-skill', key);
  for (const b of gpSkBox.querySelectorAll('.gp-skt')) b.classList.toggle('on', b.dataset.k === key);
  let rec;
  try { rec = await get('/api/record?key=' + encodeURIComponent(key)); } catch (e){ return fail(e); }
  if (GP.sk.key !== key) return;
  if (changing) ST.sel = null, ST.connect = false;
  const s = (GP.sk.list || []).find(x => x.key === key) || {name: rec.name};   // (the list may have been reset meanwhile: a new load)
  const head = gpSkBox.querySelector('.gp-skh');
  head.innerHTML = `${icon('star')}<b>${esc(s.name || rec.edid)}</b><span title="${esc(s.desc || '')}">${esc(rec.edid)}${s.abbr ? ' · ' + esc(s.abbr) : ''}</span>` +
    `<button data-a="new" title="A new perk: a copy of the picked star's perk (or one you search for), put in this tree led to from the picked star. Its sheet opens to name it">${icon('dup')} New perk</button>` +
    `<button data-a="sheet" title="The skill's own sheet: name, description, how fast it levels">${icon('record')} Sheet</button>`;
  head.querySelector('[data-a=sheet]').onclick = () => characterSheet(key);
  head.querySelector('[data-a=new]').onclick = e => gpNewPerk(e.currentTarget);
  GP.sk.ctx = {key, rec, onPick: n => n.perk && n.perk[0] && characterSheet(n.perk[0])};
  gpSkTree();
}
function gpSkTree(){
  const box = gpSkBox.querySelector('.gp-tree');
  if (GP.sk.ctx) CS_DRAW.tree(box, GP.sk.ctx);
}
async function gpNewPerk(btn){
  const ctx = GP.sk.ctx;
  if (!ctx) return;
  const from = ST.sel !== null ? stNodes(ctx).find(n => n.id === ST.sel) : null;
  let src = from && from.perk && from.perk[0];
  if (!src) src = await pickRecord(btn, ['PERK'], 'New perk: a copy of which?');
  if (!src) return;
  btn.disabled = true;
  try {
    await gpDuplicate(src, async k => {
      const list = stNodes(ctx).map(stPlain);
      ST.sel = stAddTo(list, k, from, ctx.key);
      if (await stSend(list, 'Put the new perk in the tree', ctx)){ gpSkTree(); characterSheet(k); }
    });
  } finally { btn.disabled = false; }
}
// (a link in the tree's info line: the perk's sheet)
gpSkBox.querySelector('.gp-tree').addEventListener('click', e => {
  const a = e.target.closest('[data-go]');
  if (a && a.dataset.go){ e.preventDefault(); characterSheet(a.dataset.go); }
});
addEventListener('keydown', e => {
  if (e.key === 'Escape' && ST.connect && gpShown(gpSkBox) && gpSkBox.contains(document.activeElement || document.body)){
    e.stopPropagation(); ST.connect = false; gpSkTree();
  }
}, true);

// ======================= lists (Magic, Arms and armour) =======================
// cols: [id, label, value (to sort), html, opts {num, edit: (row, v) => set | null, tip}]
function gpListBox(win){
  const el = document.createElement('div');
  el.className = 'gp gp-list';
  el.innerHTML = `<div class="gp-chips"></div><div class="gp-bar"><input class="gp-q" type="search" placeholder="Search names, editor IDs, effects…" spellcheck="false">` +
    `<span class="gp-opts"></span><label class="gp-all" title=""><input type="checkbox"><span></span></label>` +
    `<button data-a="new" disabled title="Pick a row first: New makes a copy of it">${icon('dup')} New</button></div>` +
    `<div class="gp-tbl"></div><div class="gp-st"></div>`;
  let t;
  el.querySelector('.gp-q').oninput = e => { clearTimeout(t); t = setTimeout(() => { win.st.q = e.target.value; gpDraw(win); }, 160); };
  el.querySelector('.gp-all input').onchange = e => { win.st.all = e.target.checked; gpDraw(win); };
  el.querySelector('[data-a=new]').onclick = e => {
    const r = win.st.rows && win.st.rows.find(x => x.key === win.st.sel);
    if (!r) return;
    e.currentTarget.disabled = true;
    gpDuplicate(r.key, async k => { win.st.sel = k; await gpRefresh(win, [k]); gpOpenRecord(k, r.type); }).finally(() => gpDraw(win));
  };
  return el;
}

async function gpLoad(win){
  if (win.loading) return;
  win.loading = true;
  try { await gpRead(win); } finally { win.loading = false; }
}
async function gpRead(win){
  const tbl = win.el.querySelector('.gp-tbl');
  if (!win.st.rows) tbl.innerHTML = `<div class="empty-note">${icon('info')} Reading ${esc(win.reading)}…</div>`;
  try { win.st.rows = (await get(win.route)).rows; }
  catch (e){ tbl.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return; }
  gpDraw(win);
}
// (after a change or Undo: only the rows that are or were edited, and new ones; those asked for but not answered are gone)
async function gpRefresh(win, also){
  if (!win.st.rows) return;
  const keys = new Set(win.st.rows.filter(r => r.changed || r.new).map(r => r.key).concat(also || []));
  let got;
  try { got = (await get(win.route + '?edited=1&keys=' + encodeURIComponent([...keys].join(',')))).rows; }
  catch (e){ return; }
  const byKey = new Map(got.map(r => [r.key, r]));
  const rows = [];
  for (const r of win.st.rows){
    if (byKey.has(r.key)){ rows.push(byKey.get(r.key)); byKey.delete(r.key); }
    else if (!keys.has(r.key)) rows.push(r);
  }
  win.st.rows = [...byKey.values()].concat(rows);         // (new ones first, as the Object Window lists them)
  if (win.st.sel && !win.st.rows.some(r => r.key === win.st.sel)) win.st.sel = null;
  gpDraw(win);
}

function gpDraw(win){
  const st = win.st, el = win.el;
  if (!st.rows) return;
  const kinds = win.kinds, inKind = (r, k) => win.inKind(r, k);
  const visible = st.rows.filter(r => st.all || !r.hide);
  // (the kinds, with how many each has)
  el.querySelector('.gp-chips').innerHTML = kinds.map(([k, label]) => {
    const n = visible.filter(r => inKind(r, k)).length;
    return `<button class="gp-chip${st.kind === k ? ' on' : ''}" data-k="${k}">${esc(label)}<span>${n.toLocaleString()}</span></button>`;
  }).join('');
  for (const b of el.querySelectorAll('.gp-chip')) b.onclick = () => {
    st.kind = b.dataset.k; localStorage.setItem(win.kindKey, st.kind);
    const was = st.rows.find(r => r.key === st.sel);
    if (was && !inKind(was, st.kind)) st.sel = null;          // (New copies only a row you can see)
    if (win.cols(st.kind).every(c => c[0] !== st.sort[0])) st.sort = ['name', 1];
    gpDraw(win);
  };
  const all = el.querySelector('.gp-all');
  all.title = win.allTip; all.querySelector('span').textContent = win.allLabel; all.querySelector('input').checked = st.all;
  if (win.opts) win.opts(el.querySelector('.gp-opts'), visible.filter(r => inKind(r, st.kind)));
  const words = (st.q || '').toLowerCase().split(/\s+/).filter(Boolean);
  const cols = win.cols(st.kind);
  let rows = visible.filter(r => inKind(r, st.kind) && (!win.extra || win.extra(r)) &&
    (!words.length || words.every(w => win.text(r).includes(w))));
  const [sk, dir] = st.sort, col = cols.find(c => c[0] === sk) || cols[0];
  rows.sort((a, b) => {
    const x = col[2](a), y = col[2](b);
    const c = typeof x === 'number' && typeof y === 'number' ? x - y : String(x ?? '').localeCompare(String(y ?? ''), undefined, {sensitivity: 'base'});
    return (c || String(a.name || a.edid).localeCompare(String(b.name || b.edid))) * dir;
  });
  const total = rows.length, MAX = 1500;
  rows = rows.slice(0, MAX);
  const tbl = el.querySelector('.gp-tbl'), top = tbl.scrollTop;
  tbl.innerHTML = `<table><thead><tr>${cols.map(c => `<th data-c="${c[0]}" class="${c[4] && c[4].num ? 'n' : ''}${c[0] === sk ? ' s' : ''}" title="${esc((c[4] && c[4].tip) || 'Sort by ' + c[1].toLowerCase())}">` +
      `${esc(c[1])}${c[0] === sk ? (dir > 0 ? ' ▴' : ' ▾') : ''}</th>`).join('')}</tr></thead><tbody>` +
    rows.map(r => `<tr class="row${r.key === st.sel ? ' on' : ''}${r.hide ? ' hid' : ''}" data-k="${esc(r.key)}">` + cols.map(c => {
      const o = c[4] || {}, ed = o.edit && o.edit(r, 0) !== null;
      return `<td class="${o.num ? 'n' : ''}${ed ? ' ed' : ''}"${ed ? ` data-ed="${c[0]}" title="Click to change"` : ''}>${c[3](r)}</td>`;
    }).join('') + '</tr>').join('') + '</tbody></table>' +
    (!total ? `<div class="empty-note">${st.rows.length ? 'Nothing here matches' : 'None in these plugins'}</div>` : '');
  tbl.scrollTop = top;
  const st1 = el.querySelector('.gp-st');
  st1.textContent = `${total.toLocaleString()} of ${st.rows.length.toLocaleString()}${total > MAX ? ' · ' + MAX.toLocaleString() + ' shown: search for the rest' : ''} · click to open`;
  st1.title = 'Click a row to open it; click a number with a dotted line under it to change it (Enter keeps it, Esc cancels; one Undo)';
  const sel = st.rows.find(r => r.key === st.sel);
  const nb = el.querySelector('[data-a=new]');
  nb.disabled = !sel; nb.title = sel ? 'A copy of ' + (sel.name || sel.edid) + ': it gets a form ID of its own at Save' : 'Pick a row first: New makes a copy of it';
  for (const th of tbl.querySelectorAll('th')) th.onclick = () => {
    st.sort = st.sort[0] === th.dataset.c ? [th.dataset.c, -st.sort[1]] : [th.dataset.c, (cols.find(c => c[0] === th.dataset.c)[4] || {}).num ? -1 : 1];
    gpDraw(win);
  };
  for (const tr of tbl.querySelectorAll('tr.row')){
    const r = st.rows.find(x => x.key === tr.dataset.k);
    tr.onclick = e => {
      const go = e.target.closest('[data-go]');
      if (go){ e.stopPropagation(); return gpOpenRecord(go.dataset.go, go.dataset.t); }
      const cell = e.target.closest('td[data-ed]');
      gpPick(win, tr);
      if (cell) return gpEdit(win, r, cell, cols.find(c => c[0] === cell.dataset.ed));
      gpOpenRecord(r.key, r.type);
    };
    tr.oncontextmenu = e => {
      e.preventDefault(); gpPick(win, tr);
      const E = [
        {label: SHEETS[r.type] ? 'Open its sheet' : 'Open the record', icon: 'record', quick: true, run: () => gpOpenRecord(r.key, r.type)},
        {label: 'Open in the Record panel', icon: 'record', run: () => { openPanel('record'); showRecord(r.key); }},
        {label: 'New: a copy of it', icon: 'dup', quick: true, run: () => el.querySelector('[data-a=new]').click()},
      ];
      if (win.place && S.openCell) E.push({label: 'Place in the Render Window', icon: 'plus', run: () => startPlace(r.key)});
      E.push({label: 'Copy editor ID', icon: 'copy', group: 'Copy', gicon: 'copy', run: () => copyText(r.edid, r.edid)},
             {label: 'Copy form ID', icon: 'hash', group: 'Copy', run: () => copyText(r.key.split(':')[1] || r.key, 'the form ID')});
      cmShow(e, E);
    };
  }
}
function gpPick(win, tr){
  win.st.sel = tr.dataset.k;
  for (const x of win.el.querySelectorAll('tr.on')) x.classList.remove('on');
  tr.classList.add('on');
  const r = win.st.rows.find(x => x.key === win.st.sel), nb = win.el.querySelector('[data-a=new]');
  nb.disabled = !r; if (r) nb.title = 'A copy of ' + (r.name || r.edid) + ': it gets a form ID of its own at Save';
}
// (a number changed where it stands: Enter or leaving the box keeps it (one Undo), Esc doesn't)
function gpEdit(win, r, td, col){
  if (td.querySelector('input')) return;
  const was = col[2](r);
  td.innerHTML = `<input type="number" step="any" value="${was ?? ''}">`;
  const inp = td.querySelector('input');
  inp.focus(); inp.select();
  let done = false;
  const finish = async keep => {
    if (done) return; done = true;
    const v = inp.value.trim() === '' ? NaN : +inp.value;
    if (!keep || isNaN(v) || v === was){ td.innerHTML = col[3](r); return; }
    const set = col[4].edit(r, v);
    td.innerHTML = col[3](Object.assign({}, r, {[col[0]]: v}));
    const got = await post('/api/record/edit', {key: r.key, set, label: `${r.name || r.edid}: ${col[1].toLowerCase()} ${gpNum(v)}`});
    if (got.error){ fail(got.error); td.innerHTML = col[3](r); return; }
    showEdits(got.edits);
    await gpRefresh(win, [r.key]);
  };
  inp.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') finish(true); if (e.key === 'Escape') finish(false); };
  inp.onblur = () => finish(true);
  inp.onclick = e => e.stopPropagation();
}
const gpLink = (p, type) => p ? `<a data-go="${esc(p[0])}" data-t="${type || ''}" title="${esc(p[0])}">${esc(p[1] || p[0])}</a>` : '';
const gpNameCell = r => `<span class="gp-nm" title="${esc(r.edid)}${r.plugin === 'new' ? ' (new, not saved yet)' : ''}">${esc(r.name || r.edid)}${r.name ? '' : ' <em>no name</em>'}</span>` +
  (r.new ? ' <i class="gp-dot" title="New, not saved yet">new</i>' : r.changed ? ' <i class="gp-dot" title="Changed since Save">●</i>' : '');
const gpPlugin = ['plugin', 'Plugin', r => r.plugin, r => `<span class="gp-pl">${esc(r.plugin)}</span>`, {}];
const gpName = ['name', 'Name', r => (r.name || r.edid).trim(), gpNameCell, {}];

// ======================= Magic =======================
const MG_KINDS = [['spell', 'Spells'], ['lesser', 'Lesser powers'], ['power', 'Powers'], ['ability', 'Abilities'],
  ['shout', 'Shouts'], ['enchantment', 'Enchantments'], ['scroll', 'Scrolls'], ['other', 'Other']];
const MG_OTHER = {disease: 'Disease', poison: 'Poison', addiction: 'Addiction', voice: 'Shout word', other: 'Other'};
const mgCost = r => {
  if (r.type === 'SHOU') return null;
  const tag = r.type === 'ENCH' ? 'ENIT' : 'SPIT';
  return {[tag + '.cost']: Math.max(0, Math.round(+r._v || 0)), [tag + '.flags']: (r.flags || 0) | 1};
};
const MG_COL = {
  school: ['school', 'School', r => r.school || '', r => esc(r.school || ''), {}],
  level: ['level', 'Level', r => r.school ? r.level : -1, r => r.school ? `${gpLevel(r.level)} <small>${r.level}</small>` : '', {num: true, tip: 'The lowest skill level its magic effect asks (sort)'}],
  cost: ['cost', 'Cost', r => r.cost, r => gpNum(r.cost), {num: true, edit: (r, v) => mgCost(Object.assign({}, r, {_v: v})),
    tip: 'Magicka (charge for enchantments). Changing it ticks "Cost set by hand": the game works it out otherwise'}],
  cast: ['cast', 'Cast', r => r.cast, r => esc(r.cast || ''), {}],
  delivery: ['delivery', 'Delivery', r => r.delivery, r => esc(r.delivery || ''), {}],
  effects: ['effects', 'Effects', r => (r.effects || []).join(', '), r => `<span class="gp-fx" title="${esc((r.effects || []).join('\n'))}">${esc((r.effects || []).join(', '))}</span>`, {}],
  kind: ['kind', 'Type', r => MG_OTHER[r.kind] || (r.kind === 'staff' ? 'Staff' : 'Item'), r => esc(MG_OTHER[r.kind] || (r.kind === 'staff' ? 'Staff' : r.kind === 'enchantment' ? 'Item' : '')), {}],
  words: ['words', 'Words', r => (r.words || []).length, r => (r.words || []).map(w => gpLink(w.word, 'WOOP')).join(' · '), {tip: 'Its words, in order (sort by how many)'}],
  recovery: ['recovery', 'Recovery', r => ((r.words || [])[0] || {}).recovery || 0, r => (r.words || []).map(w => gpNum(w.recovery)).join(' / ') + ((r.words || []).length ? ' s' : ''), {num: true, tip: 'Seconds before the next shout, word by word'}],
  charge: ['charge', 'Charge', r => r.charge, r => gpNum(r.charge), {num: true}],
  value: ['value', 'Value', r => r.value, r => gpNum(r.value), {num: true, edit: (r, v) => ({'DATA.value': Math.max(0, Math.round(v))})}],
  weight: ['weight', 'Weight', r => r.weight, r => gpNum(r.weight), {num: true, edit: (r, v) => ({'DATA.weight': Math.max(0, v)})}],
};
const MG = {
  id: 'magic', route: '/api/gameplay/magic', reading: 'the spells, shouts and enchantments', st: GP.mg, kindKey: 'skyforge-gp-mkind',
  kinds: MG_KINDS, allLabel: 'Unnamed', allTip: 'Show the ones with no name too (the game\'s hidden abilities, test spells…)',
  inKind: (r, k) => k === 'other' ? r.kind in MG_OTHER : k === 'enchantment' ? r.type === 'ENCH' : r.kind === k,
  text: r => `${r.name} ${r.edid} ${r.school || ''} ${(r.effects || []).join(' ')} ${(r.words || []).map(w => (w.word || [])[1]).join(' ')} ${r.plugin}`.toLowerCase(),
  extra: r => !GP.mg.school || r.school === GP.mg.school,
  cols: k => {
    const C = MG_COL;
    if (k === 'shout') return [gpName, C.words, C.recovery, gpPlugin];
    if (k === 'enchantment') return [gpName, C.kind, C.school, C.cost, C.charge, C.effects, gpPlugin];
    if (k === 'scroll') return [gpName, C.school, C.level, C.cost, C.value, C.weight, gpPlugin];
    if (k === 'other') return [gpName, C.kind, C.school, C.cost, C.effects, gpPlugin];
    return [gpName, C.school, C.level, C.cost, C.cast, C.delivery, C.effects, gpPlugin];
  },
  opts: (box, rows) => {
    const schools = [...new Set(rows.map(r => r.school).filter(Boolean))].sort();
    if (GP.mg.school && !schools.includes(GP.mg.school)) GP.mg.school = '';
    box.innerHTML = schools.length ? `<select title="School">${['', ...schools].map(s => `<option value="${esc(s)}" ${s === GP.mg.school ? 'selected' : ''}>${s ? esc(s) : 'Every school'}</option>`).join('')}</select>` : '';
    const sel = box.querySelector('select');
    if (sel) sel.onchange = () => { GP.mg.school = sel.value; gpDraw(MG); };
  },
};
MG.el = gpListBox(MG);
MG.el.classList.add('gp-mg');
gpPanel('magic', 'Magic', 'spark', MG.el);
function magicOpen(){ gpOpen('magic', 1000, 620); }

// ======================= Arms and armour =======================
const AR_KINDS = [['all', 'All'], ['one', 'One-handed'], ['two', 'Two-handed'], ['bow', 'Bows'], ['staff', 'Staves'],
  ['ammo', 'Ammunition'], ['light', 'Light armour'], ['heavy', 'Heavy armour'], ['shield', 'Shields'], ['cloth', 'Clothing'], ['jewel', 'Jewellery']];
const arStat = r => r.type === 'ARMO' ? r.rating : r.damage;
const AR_COL = {
  sub: ['sub', 'Type', r => (r.type === 'ARMO' ? r.armour + ' ' : '') + r.sub, r => esc(r.type === 'ARMO' && r.kind !== 'jewel' && r.kind !== 'cloth' ? `${r.sub} · ${r.armour.toLowerCase()}` : r.sub), {}],
  stat: k => ['stat', ['one', 'two', 'bow', 'staff', 'ammo'].includes(k) ? 'Damage' : k === 'all' ? 'Damage / armour' : 'Armour', arStat,
    r => gpNum(arStat(r)), {num: true, tip: 'Weapons and ammunition: base damage; armour: its armour rating',
      edit: (r, v) => r.type === 'ARMO' ? {'DNAM.rating': Math.round(v * 100)} : r.type === 'WEAP' ? {'DATA.damage': Math.max(0, Math.min(65535, Math.round(v)))} : {'DATA.damage': v}}],
  weight: ['weight', 'Weight', r => r.weight, r => gpNum(r.weight), {num: true, edit: (r, v) => ({'DATA.weight': Math.max(0, v)})}],
  value: ['value', 'Value', r => r.value, r => gpNum(r.value), {num: true, edit: (r, v) => ({'DATA.value': Math.max(0, Math.round(v))})}],
  ench: ['ench', 'Enchantment', r => r.ench ? r.ench[1] : '', r => gpLink(r.ench, 'ENCH'), {}],
};
const AR = {
  id: 'arms', route: '/api/gameplay/arms', reading: 'the weapons, armour and ammunition', st: GP.ar, kindKey: 'skyforge-gp-akind',
  kinds: AR_KINDS, place: true, allLabel: 'Unplayable', allTip: 'Show what the player can\'t have too: no name, or marked not playable (creatures\' weapons, skins…)',
  inKind: (r, k) => k === 'all' || r.kind === k || (k === 'ammo' && (r.kind === 'arrow' || r.kind === 'bolt')),
  text: r => `${r.name} ${r.edid} ${r.sub} ${r.armour || ''} ${r.ench ? r.ench[1] : ''} ${r.plugin}`.toLowerCase(),
  cols: k => [gpName, AR_COL.sub, AR_COL.stat(k), AR_COL.weight, AR_COL.value, AR_COL.ench, gpPlugin],
};
AR.el = gpListBox(AR);
AR.el.classList.add('gp-ar');
gpPanel('arms', 'Arms and armour', 'sword', AR.el);
function armsOpen(){ gpOpen('arms', 1000, 620); }

// ======================= kept up to date =======================
{
  // (after any change or Undo: the shown windows ask again, a little later, once. showEdits also runs on app.js's
  // poll every 2 s: only a different Undo / Redo / count is a change)
  let t = null, was = null;
  const _show = showEdits;
  showEdits = (...a) => {
    const r = _show(...a), e = a[0];
    const now = e ? [e.undo, e.redo, e.changed, e.new, e.dirty].join('|') : was;
    if (now === was) return r;
    const first = was === null;
    was = now;
    if (first) return r;
    clearTimeout(t);
    t = setTimeout(() => {
      if (gpShown(gpSkBox) && GP.sk.list) gpSkLoad();
      for (const w of [MG, AR]) if (gpShown(w.el) && w.st.rows && !w.loading) gpRefresh(w);
    }, 250);
    return r;
  };
  // (another load order: everything read again when next shown)
  if (typeof afterLoad === 'function'){
    const _after = afterLoad;
    afterLoad = async (...a) => {
      const r = await _after(...a);
      GP.sk.list = null; GP.mg.rows = null; GP.ar.rows = null;
      if (gpShown(gpSkBox)) gpSkLoad();
      for (const w of [MG, AR]) if (gpShown(w.el)) gpLoad(w);
      return r;
    };
  }
  // (open when the page was last closed: put back where it was (these panels come after the layout's first
  // placing) and filled)
  addEventListener('load', () => {
    const L = DOCK.layout, open = ['skills', 'magic', 'arms'].filter(id => !L.closed.includes(id) && (L.float[id] || sideOf(id)));
    if (!open.length) return;
    dockPlace();
    if (open.includes('skills')) gpSkLoad();
    if (open.includes('magic')) gpLoad(MG);
    if (open.includes('arms')) gpLoad(AR);
  });
  // (a panel opened from its ⋯ or the View menu's Panels: filled when it first shows)
  const _open = openPanel;
  openPanel = (id, ...more) => {
    _open(id, ...more);    // (where it goes the first time: Scripts and Blocks float over the view)
    if (id === 'skills' && !GP.sk.list) gpSkLoad();
    if (id === 'magic' && !GP.mg.rows) gpLoad(MG);
    if (id === 'arms' && !GP.ar.rows) gpLoad(AR);
  };
}

// ======================= reaching them: the Gameplay menu ›, right-click › Tools (and its search) =======================
const GP_MENU = [
  {label: 'Skills and perks…', run: () => skillsOpen()},
  {label: 'Magic…', run: () => magicOpen()},
  {label: 'Arms and armour…', run: () => armsOpen()},
];
{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Gameplay', sub: () => GP_MENU});        // (menus.js lays its entries into Character and Gameplay: MENU_PLAN)
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Skills and perks…', icon: 'star', group: 'Tools', run: () => skillsOpen()},
           {label: 'Magic…', icon: 'spark', group: 'Tools', run: () => magicOpen()},
           {label: 'Arms and armour…', icon: 'sword', group: 'Tools', run: () => armsOpen()});
    return E;
  };
}
