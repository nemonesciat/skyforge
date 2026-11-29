// ---------- the Story Manager panel (server story_tree, storymanager.py): event nodes, their branches, the quests ----------
// As the CK's Story Manager window has it: each event node (what happened in the game), the branch and quest nodes
// under it in the order the game tries them, the quests each quest node can start. A node opens its record; a quest
// node takes one of your plugin's own quests (+) or gives one back (×), each one Undo. Read again after Undo.
const smBox = document.createElement('div');
smBox.className = 'sm';
panel('storymanager', 'Story Manager', 'layers', smBox, [['refresh', 'Read again', () => smDraw()]]);
const SM = {open: new Set(JSON.parse(localStorage.getItem('skyforge-sm-open') || '[]')), data: null};
const SM_ICON = {SMEN: 'bulb', SMBN: 'layers', SMQN: 'star'};
const SM_KIND = {SMEN: 'Event node', SMBN: 'Branch node', SMQN: 'Quest node'};
const SM_EVENTS = {ADCR: 'Crime gold', ADIA: 'Actor dialogue', AFAV: 'Player activates actor', AHEL: 'Actor hello',
  AIPL: 'Player adds item', ARRT: 'Arrest', ASSU: 'Assault actor', BRIB: 'Bribe', CAST: 'Cast magic',
  CHRR: 'Change relationship rank', CLOC: 'Change location', CLRL: 'Clear location', CRFT: 'Craft item',
  DEAD: 'Dead body', ESJA: 'Escape jail', FLAT: 'Flatter', INTM: 'Intimidate', JAIL: 'Jail', KILL: 'Kill actor',
  LEVL: 'Increase level', LOCK: 'Lock pick', NVPE: 'New voice power', PFIN: 'Pay fine', PRFV: 'Player receives favour',
  REMP: 'Player removes item', SCPT: 'Script event', SKIL: 'Skill increase', STIJ: 'Served time', TRES: 'Trespass'};

function smCount(n){ return (n.type === 'SMQN' ? 1 : 0) + n.children.reduce((a, c) => a + smCount(c), 0); }
function smRows(n, depth, own){
  const name = n.type === 'SMEN' ? (SM_EVENTS[n.event] || n.event) : (n.edid || '(no editor ID)');
  const pad = `style="padding-left:${6 + depth * 14}px"`;
  const ifs = n.conds ? `<em class="sm-if" title="Only when: ${n.conds} condition${n.conds > 1 ? 's' : ''}">if ${n.conds}</em>` : '';
  if (n.type === 'SMEN'){
    const open = SM.open.has(n.key);
    return `<div class="sm-ev${open ? '' : ' folded'}" data-key="${esc(n.key)}"><div class="sm-r sm-h" ${pad}>` +
      `<span class="sm-fold">${icon('down')}</span>${icon(SM_ICON.SMEN)}<a class="sm-n" data-go="${esc(n.key)}" title="${esc(SM_KIND.SMEN)} · ${esc(n.edid || n.event)} · ${esc(n.key)}">${esc(name)}</a>` +
      `<em class="sm-code">${esc(n.event)}</em>${ifs}<em class="sm-c" title="Quest nodes under it">${smCount(n)}</em></div>` +
      (open ? `<div class="sm-kids">${n.children.map(c => smRows(c, depth + 1, own)).join('')}</div>` : '') + `</div>`;
  }
  const head = `<div class="sm-r" ${pad}>${icon(SM_ICON[n.type] || 'record')}<a class="sm-n" data-go="${esc(n.key)}" title="${esc(SM_KIND[n.type] || n.type)} · ${esc(n.key)}">${esc(name)}</a>${ifs}` +
    (n.type === 'SMQN' ? `<button class="ib" data-add="${esc(n.key)}" title="Add one of your plugin's quests to this node">${icon('plus')}</button>` : '') + `</div>`;
  const quests = (n.quests || []).map(([k, nm]) => `<div class="sm-r sm-q" style="padding-left:${6 + (depth + 1) * 14}px">` +
    `${icon('record')}<a data-go="${esc(k)}" title="Quest · ${esc(k)}">${esc(nm || k)}</a>` +
    (own.has(k) ? `<button class="ib" data-rm="${esc(n.key)}" data-q="${esc(k)}" title="Take this quest out of the node">${icon('x')}</button>` : '') + `</div>`).join('');
  return head + quests + n.children.map(c => smRows(c, depth + 1, own)).join('');
}
async function smDraw(){
  if (!smBox.isConnected) return;
  let d;
  try { d = await get('/api/storymanager'); } catch (e) { return; }
  if (d.error){ smBox.innerHTML = `<div class="empty-note">${esc(d.error)}</div>`; return; }
  SM.data = d;
  const own = new Set(d.quests.map(([k]) => k));
  const keep = smBox.scrollTop;
  smBox.innerHTML = d.top.length ? d.top.map(n => smRows(n, 0, own)).join('') :
    '<div class="empty-note">No Story Manager nodes in what\'s loaded.</div>';
  smBox.scrollTop = keep;
  for (const h of smBox.querySelectorAll('.sm-h .sm-fold')) h.onclick = () => {
    const k = h.closest('.sm-ev').dataset.key;
    SM.open.has(k) ? SM.open.delete(k) : SM.open.add(k);
    localStorage.setItem('skyforge-sm-open', JSON.stringify([...SM.open]));
    smDraw();
  };
  for (const a of smBox.querySelectorAll('[data-go]')) a.onclick = () => { openPanel('record'); showRecord(a.dataset.go); };
  for (const b of smBox.querySelectorAll('[data-add]')) b.onclick = e => smAddMenu(e, b.dataset.add);
  for (const b of smBox.querySelectorAll('[data-rm]')) b.onclick = () => smQuests(b.dataset.rm, rows => rows.filter(r => r.quest !== b.dataset.q),
    'Take ' + smName(b.dataset.q) + ' out of ' + smName(b.dataset.rm));
}
function smName(key){
  const d = SM.data, q = d && d.quests.find(([k]) => k === key);
  if (q) return q[1] || key;
  const find = ns => { for (const n of ns){ if (n.key === key) return n.edid || n.event; const f = find(n.children); if (f) return f; } return ''; };
  return (d && find(d.top)) || key;
}
// (a quest node's whole quest list, as the server shows it, changed by fn and sent back: one Undo)
async function smQuests(key, fn, label){
  const r = await get('/api/record?key=' + encodeURIComponent(key));
  if (r.error) return fail(r.error);
  const f = (r.plain || []).find(x => x.path === 'NNAM');
  if (!f) return fail('That node has no quest list.');
  const rows = fn(f.value.map(x => ({quest: x.quest[0], flags: x.flags, hours: x.hours})));
  const got = await post('/api/record/edit', {key, set: {NNAM: rows}, label});
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  if (S.recordShown === key) showRecord(key);
  smDraw();
}
async function smAddMenu(e, key, then){
  const [q, r] = await Promise.all([get('/api/storymanager/quests'), get('/api/record?key=' + encodeURIComponent(key))]);
  const has = new Set(((r.plain || []).find(x => x.path === 'NNAM') || {value: []}).value.map(x => x.quest[0]));
  const free = (q.quests || []).filter(([k]) => !has.has(k));
  if (!free.length) return toast((q.quests || []).length ? 'Every quest of your plugin is in this node already' :
    'Your plugin has no quests of its own yet: Duplicate one in the Object Window (Character › Quest) first');
  cmShow(e, free.map(([k, nm]) => ({label: nm || k, icon: 'record', run: async () => {
    if (then) return then(k);
    smQuests(key, rows => rows.concat([{quest: k, flags: null, hours: null}]), 'Add ' + (nm || k) + ' to ' + smName(key));
  }})), {title: 'Add a quest'});
}

// (a quest node's quests in the Record panel: each a link, the hours before it can start again, ×; Add = one of
// your plugin's quests)
RP_KINDS.smquests = (el, f, r, send) => {
  const rows = () => f.value.map(x => ({quest: x.quest[0], flags: x.flags, hours: x.hours}));
  el.innerHTML = `<table class="rp-list one">` + f.value.map((x, j) => `<tr><td><a data-go="${esc(x.quest[0])}" title="${esc(x.quest[0])}">${esc(x.quest[1] || x.quest[0])}</a></td>` +
    `<td><input type="number" step="any" min="0" data-j="${j}" value="${x.hours ? +(+x.hours).toPrecision(7) : ''}" placeholder="0" title="Hours before it can start again (empty: none)"></td>` +
    `<td><button class="ib" data-rm="${j}" title="Take it out">${icon('x')}</button></td></tr>`).join('') +
    `</table><button class="rp-add" data-act="smadd" title="Add one of your plugin's own quests">${icon('plus')} Add</button>`;
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  for (const inp of el.querySelectorAll('input[data-j]')){
    inp.onkeydown = e => { if (e.key === 'Enter') inp.blur(); };
    inp.onchange = () => { const v = rows(); v[+inp.dataset.j].hours = parseFloat(inp.value) || null; send({[f.path]: v}, 'Change quest hours'); };
  }
  for (const b of el.querySelectorAll('[data-rm]')) b.onclick = () => send({[f.path]: rows().filter((_x, j) => j !== +b.dataset.rm)}, 'Take out of quests');
  el.querySelector('[data-act=smadd]').onclick = e => smAddMenu(e, r.key, k => send({[f.path]: rows().concat([{quest: k, flags: null, hours: null}])}, 'Add to quests'));
};

function smOpen(){
  // (first time: a tab in the right dock beside Record, Changes and Health; after that wherever it was put)
  if (!sideOf('storymanager') && !DOCK.layout.float.storymanager) dockPanel('storymanager', 'right');
  openPanel('storymanager'); smDraw();
}
{
  const _edits = showEdits;
  let t;
  // (redrawn after every change while it's showing; changed while hidden: redrawn when it shows again)
  showEdits = e => { _edits(e); clearTimeout(t); t = setTimeout(() => { if (!SM.data) return; if (smBox.offsetParent) smDraw(); else SM.stale = true; }, 300); };
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.splice(3, 0, {label: 'Story Manager', key: 'Ctrl+Shift+E', run: smOpen});
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Story Manager', icon: 'layers', group: 'Tools', gicon: 'file', key: 'Ctrl+Shift+E', run: smOpen});
    return E;
  };
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'e'){ e.preventDefault(); smOpen(); }
  });
  const keys = KEY_SHEET.find(g => g[0] === 'Everything else');
  if (keys) keys[1].splice(keys[1].length - 1, 0, ['Ctrl+Shift+E', 'Story Manager']);
  dockPlace();
  // (filled when it's first shown, a dock tab or a fold opened, and again if something changed meanwhile)
  new IntersectionObserver(es => { if (es.some(x => x.isIntersecting) && (!SM.data || SM.stale)){ SM.stale = false; smDraw(); } }).observe(smBox);
}
