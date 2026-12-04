// ---------- The Creation Kit's Character and Gameplay menu entries (3 Dec 2026, CK parity) ----------
// Character: List neutral emotion dialogue, Quest voice asset totals, Export relationship data, Export scene scripts,
// Quest aliases. Gameplay: Compile Papyrus scripts (many at once), Validate forms (the Health check over everything
// loaded), Animations (the idle tree). Lists read the server's ckreports.py; a row opens its record.
const CKM = {scope: localStorage.getItem('skyforge-ck-scope') || 'active'};

function ckmScopeRow(onChange){
  const d = document.createElement('div');
  d.className = 'ckm-scope';
  d.innerHTML = `<label><input type="radio" name="ckm-scope" value="active"${CKM.scope === 'active' ? ' checked' : ''}> My plugin</label>` +
    `<label><input type="radio" name="ckm-scope" value="all"${CKM.scope === 'all' ? ' checked' : ''}> All loaded files</label>`;
  for (const r of d.querySelectorAll('input')) r.onchange = () => { CKM.scope = r.value; localStorage.setItem('skyforge-ck-scope', r.value); onChange(); };
  return d;
}
// (a table that sorts by a click on its head; rows open their record)
function ckmTable(box, cols, rows, open){
  let by = null, rev = false;
  const draw = () => {
    const list = by === null ? rows : rows.slice().sort((a, b) => {
      const x = a[cols[by][0]], y = b[cols[by][0]];
      const r = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y));
      return rev ? -r : r;
    });
    box.innerHTML = `<table class="ckm-t"><thead><tr>${cols.map(([k, h, cls], i) => `<th data-i="${i}" class="${cls || ''}" title="Sort by ${esc(h.toLowerCase())} (again: the other way)">${esc(h)}${by === i ? (rev ? ' ▾' : ' ▴') : ''}</th>`).join('')}</tr></thead>` +
      `<tbody>${list.map((r, n) => `<tr data-n="${rows.indexOf(r)}" title="${open ? 'Open the record' : ''}">${cols.map(([k, , cls]) => `<td class="${cls || ''}">${esc(r[k] === undefined || r[k] === null ? '' : String(r[k]))}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    for (const th of box.querySelectorAll('th')) th.onclick = () => { const i = +th.dataset.i; rev = by === i ? !rev : false; by = i; draw(); };
    if (open) for (const tr of box.querySelectorAll('tbody tr')) tr.onclick = () => open(rows[+tr.dataset.n]);
  };
  draw();
}
function ckmOpenRecord(key){ if (!key) return; openPanel('record'); showRecord(key); }

async function ckmDownload(url, what){
  const res = await fetch(url);
  if (!res.ok){ const j = await res.json().catch(() => null); return fail((j && j.error) || what + ' couldn’t be exported'); }
  const name = res.headers.get('X-File-Name') || what + '.txt';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await res.blob()); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  toast('Saved ' + name + ' (your browser’s downloads)', 'ok');
}

// ---------- Character ----------
async function ckmNeutral(){
  const body = document.createElement('div');
  const list = document.createElement('div'); list.className = 'ckm-list';
  const note = document.createElement('p'); note.className = 'note';
  const load = async () => {
    list.innerHTML = '<div class="empty-note">Reading the dialogue…</div>';
    const d = await busy('Reading the dialogue', () => get('/api/ck/neutral?scope=' + CKM.scope)).catch(e => ({error: e.message}));
    if (d.error){ list.innerHTML = `<div class="empty-note">${esc(d.error)}</div>`; return; }
    note.textContent = d.total ? `${d.total.toLocaleString()} line${d.total === 1 ? '' : 's'} with the Neutral emotion${d.rows.length < d.total ? ' (the first ' + d.rows.length.toLocaleString() + ' shown)' : ''}. A line opens its response, where its emotion is set.` : 'No lines with the Neutral emotion.';
    ckmTable(list, [['quest', 'Quest'], ['topic', 'Topic'], ['n', '#', 'num'], ['text', 'Line', 'wide'], ['value', 'Strength', 'num']], d.rows, r => ckmOpenRecord(r.key));
  };
  body.append(ckmScopeRow(load), note, list);
  dialog({title: 'Neutral emotion dialogue', body, width: 860, buttons: [['Close', null, true]]});
  load();
}
async function ckmVoiceTotals(){
  const body = document.createElement('div');
  const list = document.createElement('div'); list.className = 'ckm-list';
  const note = document.createElement('p'); note.className = 'note';
  const load = async () => {
    list.innerHTML = '<div class="empty-note">Counting…</div>';
    const d = await busy('Counting the voice lines', () => get('/api/ck/voicetotals?scope=' + CKM.scope)).catch(e => ({error: e.message}));
    if (d.error){ list.innerHTML = `<div class="empty-note">${esc(d.error)}</div>`; return; }
    note.textContent = `${d.lines.toLocaleString()} lines in ${d.rows.length.toLocaleString()} quest${d.rows.length === 1 ? '' : 's'}: each line is a voice file for every voice type that can say it. Silent: lines with no text.`;
    ckmTable(list, [['quest', 'Quest'], ['name', 'Name'], ['topics', 'Topics', 'num'], ['infos', 'Responses', 'num'], ['lines', 'Lines', 'num'], ['silent', 'Silent', 'num']], d.rows, r => ckmOpenRecord(r.key));
  };
  body.append(ckmScopeRow(load), note, list);
  dialog({title: 'Quest voice asset totals', body, width: 760, buttons: [['Close', null, true]]});
  load();
}
async function ckmScopeAsk(title, text){
  const body = document.createElement('div');
  body.innerHTML = `<p>${esc(text)}</p>`;
  body.appendChild(ckmScopeRow(() => {}));
  return dialog({title, body, width: 460, buttons: [['Cancel', false], ['Export', true, true]]});
}
async function ckmRelationships(){
  if (!await ckmScopeAsk('Export relationship data', 'Every relationship (who to whom, rank, association) as a table that opens in a spreadsheet.')) return;
  ckmDownload('/api/ck/relationships?scope=' + CKM.scope, 'Relationships');
}
async function ckmSceneScripts(){
  const body = document.createElement('div');
  body.innerHTML = `<p>Each scene as a script to read: its quest, actors and, phase by phase, who says what. One quest's scenes, or every scene in your plugin or the load order.</p>` +
    `<div class="ckm-q"><button data-a="quest">${icon('search')} A quest…</button><span class="ckm-qn">Any quest</span></div>`;
  let quest = null;
  body.querySelector('[data-a=quest]').onclick = async e => {
    const k = await pickRecord(e.currentTarget, ['QUST'], 'Quest');
    if (k){ quest = k; body.querySelector('.ckm-qn').textContent = k; }
  };
  body.appendChild(ckmScopeRow(() => {}));
  if (!await dialog({title: 'Export scene scripts', body, width: 520, buttons: [['Cancel', false], ['Export', true, true]]})) return;
  busy('Writing the scene scripts', () => ckmDownload('/api/ck/scenescripts?scope=' + CKM.scope + (quest ? '&quest=' + encodeURIComponent(quest) : ''), 'Scene scripts'));
}
async function ckmQuestAliases(key){
  if (!key){
    const anchor = document.querySelector('#menus') || document.body;
    key = await pickRecord(anchor, ['QUST'], 'Quest aliases of…');
    if (!key) return;
  }
  const r = await get('/api/record?key=' + encodeURIComponent(key)).catch(e => ({error: e.message}));
  if (r.error) return fail(r.error);
  const al = ((r.plain || []).find(p => p.kind === 'aliases') || {}).value || [];
  const FL = {1: 'Reserves', 2: 'Optional', 4: 'Quest object', 0x40: 'Essential', 0x400: 'Protected', 0x80: 'Allow disabled', 0x10: 'Allow dead'};
  const FILL = {unique: 'Unique actor', forced: 'Forced reference', created: 'Create reference', location_ref: 'Location alias reference',
                near: 'Find matching near alias', event: 'From event', external: 'External alias', location: 'Specific location', conditions: 'Find matching (conditions)'};
  const rows = al.map(a => ({id: a.id, name: a.name, kind: a.location ? 'Location' : 'Reference', fill: FILL[a.fill] || a.fill,
    what: a.f && a.f.what ? a.f.what[1] || a.f.what[0] : '', reserved: a.flags & 1 ? 'yes' : '',
    flags: Object.entries(FL).filter(([b]) => a.flags & b).map(([, n]) => n).join(', ')}));
  const body = document.createElement('div');
  const list = document.createElement('div'); list.className = 'ckm-list';
  body.innerHTML = `<p class="note">${esc(r.edid || key)}: ${rows.length} alias${rows.length === 1 ? '' : 'es'}. Click a column to sort; a row opens the quest at its aliases.</p>`;
  body.appendChild(list);
  ckmTable(list, [['id', 'ID', 'num'], ['name', 'Alias'], ['kind', 'Type'], ['fill', 'Fill type'], ['what', 'Fills with', 'wide'], ['reserved', 'Reserves'], ['flags', 'Flags']], rows,
    () => { document.querySelector('.dlg-back .dlg-f button') && document.querySelector('.dlg-back .dlg-f button').click(); ckmOpenRecord(key); });
  dialog({title: 'Quest aliases', body, width: 900, buttons: [['Close', null, true]]});
}

// ---------- Gameplay ----------
async function ckmCompile(){
  const d = await get('/api/scripts').catch(e => ({error: e.message}));
  if (d.error) return fail(d.error);
  const all = d.scripts.filter(s => !s.zipped);
  const body = document.createElement('div');
  body.innerHTML = `<p class="note">Sources in Data (yours first). Tick the ones to compile with the Creation Kit's compiler; each goes into Data\\Scripts, an old one backed up first.</p>` +
    `<div class="ckm-bar"><input class="dlg-in" placeholder="Filter by name" spellcheck="false"><label><input type="checkbox" data-a="own" checked> Only mine</label>` +
    `<button data-a="all">Tick all shown</button><button data-a="none">None</button><button data-a="go" class="primary">${icon('play')} Compile</button></div>` +
    `<div class="ckm-list ckm-scripts"></div><div class="ckm-out note"></div>`;
  const list = body.querySelector('.ckm-scripts'), filt = body.querySelector('.dlg-in'), own = body.querySelector('[data-a=own]');
  const ticked = new Set(), result = {};
  const shown = () => all.filter(s => (!own.checked || s.from === 'own') && (!filt.value || s.name.toLowerCase().includes(filt.value.toLowerCase())));
  const draw = () => {
    const rows = shown();
    list.innerHTML = rows.length ? rows.slice(0, 800).map(s => {
      const r = result[s.name];
      return `<label class="ckm-sr${r ? (r.ok ? ' ok' : ' bad') : ''}" title="${r && !r.ok ? esc(r.why) : esc(s.from === 'own' ? 'Yours' : s.from === 'mod' ? 'From ' + (s.mod || 'a mod') : s.from === 'skse' ? 'SKSE' : 'The game')}"><input type="checkbox" data-n="${esc(s.name)}"${ticked.has(s.name) ? ' checked' : ''}>` +
        `<span>${esc(s.name)}</span><em>${r ? (r.ok ? 'compiled' : esc(r.why)) : s.compiled ? '.pex there' : 'not compiled'}</em></label>`;
    }).join('') : `<div class="empty-note">${own.checked ? 'No scripts of your own in Data\\Source\\Scripts yet: untick Only mine for every source there.' : 'No sources found.'}</div>`;
    for (const c of list.querySelectorAll('input')) c.onchange = () => { c.checked ? ticked.add(c.dataset.n) : ticked.delete(c.dataset.n); };
  };
  filt.oninput = draw; own.onchange = draw;
  body.querySelector('[data-a=all]').onclick = () => { for (const s of shown()) ticked.add(s.name); draw(); };
  body.querySelector('[data-a=none]').onclick = () => { ticked.clear(); draw(); };
  draw();
  const go = async () => {
    const names = [...ticked];
    if (!names.length){ toast('Tick the scripts to compile first'); return; }
    const btn = body.querySelector('[data-a=go]'); btn.disabled = true;
    let ok = 0;
    for (let i = 0; i < names.length; i++){
      const n = names[i];
      busyStart(`Compiling ${n} (${i + 1} of ${names.length})`);
      try {
        const r = await post('/api/script/compile', {name: n});
        result[n] = r.error ? {ok: false, why: r.error} : r.ok ? {ok: true} : {ok: false, why: (r.errors && r.errors[0] ? `line ${r.errors[0].line}: ${r.errors[0].text}` : 'didn’t compile') + (r.errors && r.errors.length > 1 ? ` (+${r.errors.length - 1} more)` : '')};
      } finally { busyEnd(); }
      if (result[n].ok) ok++;
      draw();
    }
    body.querySelector('.ckm-out').textContent = `${ok} of ${names.length} compiled` + (ok < names.length ? ': the others are marked (hover for the first error; Gameplay › Scripts opens one to fix)' : '.');
    toast(`${ok} of ${names.length} scripts compiled`, ok === names.length ? 'ok' : 'warn', 6000);
    btn.disabled = false;
  };
  body.querySelector('[data-a=go]').onclick = go;          // (in the window, so it stays open with the results)
  dialog({title: 'Compile Papyrus scripts', body, width: 640, buttons: [['Close', null, true]]});
}
function ckmValidate(){ openPanel('health'); if (typeof hltDraw === 'function') hltDraw(); toast('Health check: every loaded plugin checked as the game reads it', 'info'); }

// ---------- the CK's tree windows: Animations (idles under their actions) and Camera Paths ----------
// One maker for both: a tree from parent + previous sibling (ANAM), filtered, folded, a row opens its record, and
// right-click › Move up / Move down / Move under… rewrites the links round the old and new places as one Undo (the
// toolbar's Group), as the CK's Idle Animations and Camera Paths windows let you drag them.
function ckTree(o){
  const T = {data: null, open: new Set(), q: ''};
  const box = document.createElement('div');
  box.className = 'idl-pane';
  box.innerHTML = `<div class="idl-bar"><input class="dlg-in" placeholder="${esc(o.filter)}" spellcheck="false"></div><div class="idl-tree"></div>`;
  panel(o.id, o.title, o.icon, box, [['refresh', 'Read again', () => { T.data = null; draw(); }]]);
  box.querySelector('input').oninput = e => { T.q = e.target.value.toLowerCase(); draw(); };
  const siblings = x => (T.data.kids.get(x._p) || []).filter(y => !y.action);
  async function draw(){
    const tree = box.querySelector('.idl-tree');
    if (!T.data){
      tree.innerHTML = `<div class="empty-note">${esc(o.reading)}</div>`;
      const d = await get(o.url).catch(e => ({error: e.message}));
      if (d.error){ tree.innerHTML = `<div class="empty-note">${esc(d.error)}</div>`; return; }
      // (children in the game's order: each names the one before it (ANAM previous))
      const by = new Map(d.idles.map(x => [x.key, x])), kids = new Map();
      // (the top: the actions (AACT) root idles hang under, by name, then those under none)
      const acts = Object.entries(d.actions || {}).sort((a, b) => a[1].localeCompare(b[1]))
        .map(([key, edid]) => ({key, edid, event: '', action: true, conds: 0, plugin: 'action'}));
      const hasActs = acts.length > 0;
      for (const x of d.idles){
        const p = by.has(x.parent) ? x.parent : x.parent && (d.actions || {})[x.parent] ? x.parent : hasActs ? '~none' : '';
        x._p = p;
        if (!kids.has(p)) kids.set(p, []); kids.get(p).push(x);
      }
      if (hasActs){
        const none = {key: '~none', edid: o.none, event: '', action: true, conds: 0, plugin: ''};
        kids.set('', acts.concat(kids.has('~none') ? [none] : []));
      }
      for (const [p, list] of kids){
        if (p === '' && hasActs) continue;
        const after = new Map(list.map(x => [x.prev, x])), out = [], seen = new Set();
        let cur = list.find(x => !x.prev || !list.some(y => y.key === x.prev));
        while (cur && !seen.has(cur.key)){ out.push(cur); seen.add(cur.key); cur = after.get(cur.key); }
        for (const x of list) if (!seen.has(x.key)) out.push(x);
        kids.set(p, out);
      }
      T.data = {by, kids, n: d.idles.length};
    }
    const {kids} = T.data, q = T.q;
    const hit = x => !q || x.edid.toLowerCase().includes(q) || (x.event || '').toLowerCase().includes(q);
    const under = new Map();
    const any = x => { if (under.has(x.key)) return under.get(x.key); under.set(x.key, false); const v = hit(x) || (kids.get(x.key) || []).some(any); under.set(x.key, v); return v; };
    const row = (x, depth) => {
      const ch = kids.get(x.key) || [], open = T.open.has(x.key) || (q && ch.some(any));
      if (q && !any(x)) return '';
      return `<div class="idl-r${hit(x) && q ? ' hit' : ''}${x.action ? ' act' : ''}" style="padding-left:${6 + depth * 14}px" data-k="${esc(x.key)}" title="${esc(o.tip(x))}">` +
        `${ch.length ? `<button class="ib idl-f" data-f="${esc(x.key)}">${icon(open ? 'down' : 'chev')}</button>` : '<span class="idl-sp"></span>'}` +
        `<span class="idl-n">${esc(x.edid || x.key)}</span><em>${esc(o.note(x))}</em></div>` + (open ? ch.map(c => row(c, depth + 1)).join('') : '');
    };
    tree.innerHTML = (kids.get('') || []).map(x => row(x, 0)).join('') || `<div class="empty-note">${esc(o.empty)}</div>`;
    for (const bt of tree.querySelectorAll('[data-f]')) bt.onclick = e => { e.stopPropagation(); const k = bt.dataset.f; T.open.has(k) ? T.open.delete(k) : T.open.add(k); draw(); };
    for (const r of tree.querySelectorAll('.idl-r')){
      r.onclick = () => r.dataset.k === '~none' ? null : ckmOpenRecord(r.dataset.k);
      r.oncontextmenu = e => {
        const x = T.data.by.get(r.dataset.k); if (!x) return;
        e.preventDefault();
        cmShow(e, [
          {label: 'Open the record', icon: 'record', quick: true, run: () => ckmOpenRecord(x.key)},
          {label: 'Move up', icon: 'chev', group: 'Move', run: () => move(x, -1)},
          {label: 'Move down', icon: 'down', group: 'Move', run: () => move(x, 1)},
          {label: 'Move under…', icon: 'layers', group: 'Move', tip: o.underTip, run: () => moveUnder(x, r)},
          {label: 'To the top level', icon: 'order', group: 'Move', disabled: !x.parent, run: () => moveTo(x, '')},
        ]);
      };
    }
  }
  async function edit(sets, label){
    const mine = !(S.edits && S.edits.group);
    if (mine) await post('/api/group', {on: true, name: label});
    try {
      for (const [key, set] of sets){
        const r = await post('/api/record/edit', {key, set});
        if (r.error) throw new Error(r.error);
      }
    } finally {
      if (mine){ const r = await post('/api/group', {on: false}); if (r.edits) showEdits(r.edits); }
    }
    T.data = null; await draw();
  }
  async function move(x, d){
    const sib = siblings(x), i = sib.findIndex(y => y.key === x.key), j = i + d;
    if (i < 0 || j < 0 || j >= sib.length) return toast(d < 0 ? 'It\'s first already' : 'It\'s last already');
    const order = sib.map(y => y.key);
    [order[i], order[j]] = [order[j], order[i]];
    const sets = [];
    order.forEach((k, n) => { const want = n ? order[n - 1] : ''; const y = T.data.by.get(k); if ((y.prev || '') !== want) sets.push([k, {'ANAM.previous': want}]); });
    await edit(sets, 'Move ' + (x.edid || x.key) + (d < 0 ? ' up' : ' down'));
  }
  async function moveTo(x, to){
    for (let p = to; p; p = (T.data.by.get(p) || {}).parent) if (p === x.key) return fail('Not under one of its own children');
    const after = siblings(x).find(y => y.prev === x.key);
    const there = (T.data.kids.get(to) || []).filter(y => !y.action && y.key !== x.key);
    const sets = [];
    if (after) sets.push([after.key, {'ANAM.previous': x.prev || ''}]);          // (the gap it leaves closed)
    sets.push([x.key, {'ANAM.parent': to, 'ANAM.previous': there.length ? there[there.length - 1].key : ''}]);
    if (to) T.open.add(to);
    await edit(sets, 'Move ' + (x.edid || x.key) + (to ? ' under ' + ((T.data.by.get(to) || {}).edid || to) : ' to the top level'));
  }
  async function moveUnder(x, anchor){
    const to = await pickRecord(anchor, o.parentKinds, 'Move ' + (x.edid || x.key) + ' under');
    if (!to || to === x.key) return;
    return moveTo(x, to);
  }
  return {T, draw, open: () => { openPanel(o.id); draw(); }, siblings, move, moveTo};
}
const IDLT = ckTree({id: 'idles', title: 'Animations', icon: 'person', url: '/api/ck/idles', filter: 'Filter by editor ID or event',
  reading: 'Reading the idles…', empty: 'No idles.', none: 'Under no action', parentKinds: ['IDLE', 'AACT'],
  underTip: 'Another idle, or an action (AACT), becomes its parent: it goes last among that one\'s',
  tip: x => x.edid + (x.event ? ' · event ' + x.event : '') + (x.conds ? ' · ' + x.conds + ' condition' + (x.conds === 1 ? '' : 's') : '') + ' · ' + x.plugin,
  note: x => x.event || ''});
const IDL = IDLT.T, idlDraw = IDLT.draw;
const idlSiblings = IDLT.siblings, idlMove = IDLT.move;
async function idlMoveUnder(x, anchor){ const to = await pickRecord(anchor, ['IDLE', 'AACT'], 'Move ' + (x.edid || x.key) + ' under'); if (to && to !== x.key) return IDLT.moveTo(x, to); }
function idlOpen(){ IDLT.open(); }
const CAMT = ckTree({id: 'camerapaths', title: 'Camera Paths', icon: 'eye', url: '/api/ck/camerapaths', filter: 'Filter by editor ID',
  reading: 'Reading the camera paths…', empty: 'No camera paths.', none: '', parentKinds: ['CPTH'],
  underTip: 'Another camera path becomes its parent: it goes last among that one\'s',
  tip: x => x.edid + ' · ' + x.shots + ' shot' + (x.shots === 1 ? '' : 's') + (x.conds ? ' · ' + x.conds + ' condition' + (x.conds === 1 ? '' : 's') : '') + ' · ' + x.plugin,
  note: x => x.shots ? x.shots + ' shot' + (x.shots === 1 ? '' : 's') : ''});
function camOpen(){ CAMT.open(); }

// (Update NPC Body Tint Colors: every character of the plugin given the body tint its face's skin layer makes, as
// the game's own have it; one Undo. faceserve.body_tints)
async function ckmBodyTints(){
  const r = await busy('Working out body tints', () => post('/api/face/bodytint', {}));
  if (r.error) return fail(r.error);
  showEdits(r.edits);
  toast(r.changed ? `Body tint updated on ${r.changed} of ${r.checked} character${r.checked === 1 ? '' : 's'} (one Undo)`
    : r.checked ? `All ${r.checked} character${r.checked === 1 ? '' : 's'} already match their skin tone` : 'Your plugin has no characters with a skin tone to match', 'ok', 6000);
}

// ---------- menus ----------
{
  const add = (menu, items) => { const m = MENUS.find(x => x[0] === menu); (m ? m[1] : MENUS.find(x => x[0] === 'World')[1]).push(...items); };
  add('World', [
    {label: 'List neutral emotion dialogue…', run: ckmNeutral},
    {label: 'Quest voice asset totals…', run: ckmVoiceTotals},
    {label: 'Export relationship data…', run: ckmRelationships},
    {label: 'Export scene scripts…', run: ckmSceneScripts},
    {label: 'Quest aliases…', run: () => ckmQuestAliases()},
    {label: 'Compile Papyrus scripts…', run: ckmCompile},
    {label: 'Validate forms', run: ckmValidate},
    {label: 'Animations', run: idlOpen},
    {label: 'Camera Paths', run: camOpen},
    {label: 'Update NPC body tint colours', run: ckmBodyTints},
  ]);
  const css = document.createElement('style');
  css.textContent = `.ckm-scope{display:flex;gap:16px;margin:2px 0 8px}.ckm-scope label{display:flex;gap:6px;align-items:center}
  .ckm-list{max-height:56vh;overflow:auto;border:1px solid var(--line);border-radius:5px}
  .ckm-t{width:100%;border-collapse:collapse;font-size:12.5px}.ckm-t th{position:sticky;top:0;background:var(--panel2);text-align:left;padding:5px 8px;cursor:pointer;white-space:nowrap;font-weight:600}
  .ckm-t td{padding:4px 8px;border-top:1px solid var(--line);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:220px}
  .ckm-t td.wide{white-space:normal;max-width:420px}.ckm-t .num{text-align:right}.ckm-t tbody tr{cursor:pointer}.ckm-t tbody tr:hover{background:var(--hover)}
  .ckm-q{display:flex;gap:10px;align-items:center;margin:6px 0 8px}.ckm-qn{color:var(--muted)}
  .ckm-bar{display:flex;gap:8px;align-items:center;margin-bottom:6px}.ckm-bar .dlg-in{flex:1}.ckm-bar label{display:flex;gap:5px;align-items:center;white-space:nowrap}
  .ckm-scripts{padding:4px}.ckm-sr{display:flex;gap:8px;align-items:center;padding:3px 6px;border-radius:4px}.ckm-sr:hover{background:var(--hover)}
  .ckm-sr span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ckm-sr em{color:var(--muted);font-style:normal;font-size:11.5px;max-width:45%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .ckm-sr.ok em{color:var(--ok, #7fc77f)}.ckm-sr.bad em{color:var(--err, #e57b6b)}.ckm-out{margin-top:6px}
  .idl-pane{display:flex;flex-direction:column;min-height:0;flex:1}.idl-bar{padding:6px 8px}.idl-bar .dlg-in{width:100%}
  .idl-tree{flex:1;overflow:auto;padding:2px 4px 8px}.idl-r{display:flex;align-items:center;gap:4px;height:24px;cursor:pointer;border-radius:4px;white-space:nowrap}
  .idl-r:hover{background:var(--hover)}.idl-r.hit .idl-n{color:var(--accent)}.idl-r em{color:var(--muted);font-style:normal;font-size:11.5px;overflow:hidden;text-overflow:ellipsis}
  .idl-n{overflow:hidden;text-overflow:ellipsis}.idl-r.act .idl-n{font-weight:600}.idl-sp{width:22px;flex:none}.idl-f{width:22px;height:22px;flex:none;padding:0}`;
  document.head.appendChild(css);
}
