// ---------- Dialogue views (views.py dialogue_view): a quest's dialogue as boxes and lines, as the CK draws it ----------
// Branches are dashed boxes, each topic a box with the player's line on top and one row a response under it; a line
// runs from a response to each topic it lets the player say next (TCLT). The CK's saved views (DLVW) are the chips at
// the top, with its own placing where Scripts.zip has it; the rest is laid out by how far a topic is from its
// branch's start. Click a box to open it; Topic adds one (into the picked branch, after the picked response); Link
// makes the picked response lead to a topic you click next. Each change is one Undo. Character › Dialogue views,
// Ctrl+Shift+D, right-click › Tools, and a quest's Record panel.
// (two line icons of its own, drawn like ui.js's)
ICONS.chat = ICONS.chat || 'M4 5h16v11H10l-4 3.5V16H4z';
ICONS.link = ICONS.link || 'M10 14a4 4 0 0 0 5.7 0l3-3A4 4 0 0 0 13 5.3l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1';
const DV = {quest: null, data: null, view: 0, x: 40, y: 40, z: 0.8, pick: null, linking: false, drag: null};
const DV_HEAD = 24, DV_ROW = 20;

const dvBox = document.createElement('div');
dvBox.className = 'dv';
dvBox.innerHTML = `<div class="dv-top"><button class="dv-q" data-act="quest" title="The quest whose dialogue is shown">${icon('record')}<span>Pick a quest…</span></button>` +
  `<select class="dv-v" title="The quest's views: the Creation Kit's saved ones, then the rest"></select><span class="dv-sp"></span>` +
  `<button data-act="topic" title="A new topic: into the picked branch (none: a new branch), after the picked response">${icon('plus')} Topic</button>` +
  `<button data-act="link" title="The picked response leads to the topic you click next">${icon('link')} Link</button>` +
  `<button class="ib" data-act="fit" title="Fit the view">${icon('focus')}</button></div>` +
  `<div class="dv-c"><svg class="dv-lines"></svg><div class="dv-w"></div><div class="dv-empty">Pick a quest to see its dialogue</div></div>` +
  `<div class="dv-st"></div>`;
panel('dlview', 'Dialogue views', 'chat', dvBox, [['refresh', 'Read again', () => dvLoad()]]);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('dlview')) && !DOCK.layout.float.dlview &&
    !DOCK.layout.closed.includes('dlview')) DOCK.layout.closed.push('dlview');

function dialogueViewOpen(quest, focus){
  // (the first time over the Render Window: a picture wants room; after that where it was left)
  const r = document.getElementById('render').getBoundingClientRect();
  openPanel('dlview', {x: r.left + 24, y: r.top + 24, w: Math.max(420, Math.min(1100, r.width - 48)), h: Math.max(320, Math.min(720, r.height - 48))});
  if (quest && (quest !== DV.quest || focus)){
    if (quest !== DV.quest){ DV.quest = quest; DV.view = 0; DV.pick = null; }
    dvLoad(!focus).then(() => focus && dvFocus(focus));
  }
  // (no quest yet: the panel says so and its Quest button picks one. It used to open the picker by itself, which floated
  // over other windows until clicked away: the audit's L6)
  else if (!DV.quest) dvBox.querySelector('.dv-st').textContent = 'Choose a quest (the Quest button) to see its dialogue as a tree';
}

async function dvPickQuest(){
  const k = await pickRecord(dvBox.querySelector('.dv-q'), ['QUST'], 'Quest');
  if (k){ DV.quest = k; DV.view = 0; DV.pick = null; dvLoad(true); }
}

async function dvLoad(fit){
  if (!DV.quest) return;
  const st = dvBox.querySelector('.dv-st');
  st.textContent = 'Reading the quest\'s dialogue…';
  let d;
  try { d = await get('/api/views/dialogue?quest=' + encodeURIComponent(DV.quest)); }
  catch (e){ st.textContent = ''; return toast('The dialogue couldn\'t be read', 'err'); }
  if (d.error){ st.textContent = ''; return toast(d.error, 'err'); }
  DV.data = d;
  if (DV.pick && !(d.topics[DV.pick.key] || d.branches[DV.pick.key] || (d.topics[DV.pick.topic] || {responses: []}).responses.some(r => r.info === DV.pick.key))) DV.pick = null;
  if (DV.view >= d.views.length) DV.view = 0;
  dvBox.querySelector('.dv-q span').textContent = d.name ? `${d.name} (${d.edid})` : d.edid;
  dvDraw();
  if (fit) dvFit();
}

function dvDraw(){
  const d = DV.data, sel = dvBox.querySelector('.dv-v'), w = dvBox.querySelector('.dv-w');
  dvBox.querySelector('.dv-empty').style.display = d ? 'none' : '';
  if (!d) return;
  sel.innerHTML = d.views.map((v, n) => `<option value="${n}">${esc(v.edid)} (${v.branches.length + v.loose.length})</option>`).join('');
  sel.value = DV.view;
  sel.onchange = () => { DV.view = +sel.value; DV.pick = null; dvDraw(); dvFit(); };
  const v = d.views[DV.view], here = new Set();
  let html = '';
  for (const bk of v.branches){
    const b = d.branches[bk], [x, y, bw, bh] = b.box;
    html += `<div class="dv-br${dvOn('branch', bk) ? ' on' : ''}" style="left:${x}px;top:${y}px;width:${bw}px;height:${bh}px">` +
      `<div class="dv-bt" data-branch="${esc(bk)}" title="Branch ${esc(b.edid)}${b.top ? ' · top level' : ''}">${esc(b.edid)}${b.top ? ' <em>top</em>' : ''}${b.new ? ' <em>new</em>' : ''}</div></div>`;
    for (const t of b.topics) here.add(t);
  }
  for (const t of v.loose) here.add(t);
  for (const tk of here){
    const t = d.topics[tk];
    if (!t || !t.box) continue;
    const [x, y, tw] = t.box, start = v.branches.some(bk => d.branches[bk].start === tk);
    const rows = t.responses.slice(0, 8).map(r => `<div class="dv-r${dvOn('info', r.info) ? ' on' : ''}${r.new ? ' new' : ''}" data-info="${esc(r.info)}" data-topic="${esc(tk)}" ` +
      `title="${esc((r.lines.join('\n') || '(no line)') + (r.conds ? '\nOnly when: ' + r.conds + ' condition' + (r.conds > 1 ? 's' : '') : '') + (r.goodbye ? '\nGoodbye' : ''))}">` +
      `${esc(r.lines[0] || '(no line)')}${r.goodbye ? ` <em>bye</em>` : ''}</div>`).join('') +
      (t.responses.length > 8 ? `<div class="dv-more">and ${t.responses.length - 8} more</div>` : '') +
      (!t.responses.length ? `<div class="dv-more">no responses</div>` : '');
    html += `<div class="dv-t${dvOn('topic', tk) ? ' on' : ''}${start ? ' start' : ''}${t.new ? ' new' : ''}" style="left:${x}px;top:${y}px;width:${tw}px">` +
      `<div class="dv-th" data-topic="${esc(tk)}" title="${esc(t.edid + (t.text ? ': ' + t.text : '') + (start ? '\nWhere the branch starts' : ''))}"><b>${esc(t.text || t.edid)}</b>${t.text ? ` <span>${esc(t.edid)}</span>` : ''}</div>${rows}</div>`;
  }
  w.innerHTML = html;
  dvLines(here);
  dvPlace();
  const tc = here.size, lc = d.links.filter(l => here.has(l[1]) && here.has(l[2])).length;
  dvBox.querySelector('.dv-st').textContent = `${v.branches.length} branch${v.branches.length === 1 ? '' : 'es'} · ${tc} topic${tc === 1 ? '' : 's'} · ${lc} link${lc === 1 ? '' : 's'}` +
    (v.from_ck ? ' · placed as the Creation Kit saved it' : '') + (d.more ? ` · ${d.more} more topics not drawn` : '') +
    (DV.linking ? ' · click the topic it leads to (Esc: stop)' : '');
  dvBox.querySelector('[data-act=link]').classList.toggle('on', DV.linking);
}
function dvOn(kind, key){ return DV.pick && DV.pick.kind === kind && DV.pick.key === key; }

// (lines from a response's row to the topic it leads to, drawn in the same space as the boxes)
function dvLines(here){
  const d = DV.data, svg = dvBox.querySelector('.dv-lines');
  let s = '<defs><marker id="dv-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="currentColor"/></marker></defs><g class="dv-g">';
  for (const [info, from, to] of d.links){
    if (!here.has(from) || !here.has(to)) continue;
    const a = d.topics[from], b = d.topics[to], n = Math.min(a.responses.findIndex(r => r.info === info), 8);
    const x1 = a.box[0] + a.box[2], y1 = a.box[1] + DV_HEAD + n * DV_ROW + DV_ROW / 2;
    let x2 = b.box[0], y2 = b.box[1] + DV_HEAD / 2;
    if (from === to){ x2 = a.box[0] + a.box[2]; y2 = a.box[1] + DV_HEAD / 2; }
    const back = x2 < x1 + 20, c = Math.max(40, Math.abs(x2 - x1) / 2);
    const path = back ? `M${x1},${y1} C${x1 + 60},${y1} ${x2 - 60},${y2} ${x2},${y2}` : `M${x1},${y1} C${x1 + c},${y1} ${x2 - c},${y2} ${x2},${y2}`;
    s += `<path class="dv-l${dvOn('info', info) || dvOn('topic', from) || dvOn('topic', to) ? ' on' : ''}" d="${path}" marker-end="url(#dv-ah)"/>`;
  }
  svg.innerHTML = s + '</g>';
}

function dvPlace(){
  const t = `translate(${DV.x}px,${DV.y}px) scale(${DV.z})`;
  dvBox.querySelector('.dv-w').style.transform = t;
  const g = dvBox.querySelector('.dv-g'); if (g) g.setAttribute('transform', `translate(${DV.x},${DV.y}) scale(${DV.z})`);
}
function dvFit(){
  const d = DV.data; if (!d) return;
  const v = d.views[DV.view], boxes = v.branches.map(bk => d.branches[bk].box).concat(v.loose.map(t => d.topics[t].box).filter(Boolean));
  const c = dvBox.querySelector('.dv-c');
  if (!boxes.length || !c.clientWidth){ DV.x = 40; DV.y = 40; DV.z = 0.8; return dvPlace(); }
  const x0 = Math.min(...boxes.map(b => b[0])), y0 = Math.min(...boxes.map(b => b[1]));
  const x1 = Math.max(...boxes.map(b => b[0] + b[2])), y1 = Math.max(...boxes.map(b => b[1] + b[3]));
  DV.z = Math.max(0.15, Math.min(1, Math.min((c.clientWidth - 40) / (x1 - x0), (c.clientHeight - 40) / (y1 - y0))));
  DV.x = 20 - x0 * DV.z + Math.max(0, (c.clientWidth - 40 - (x1 - x0) * DV.z) / 2); DV.y = 20 - y0 * DV.z;
  dvPlace();
}

// (opened from a record: the view that holds its topic or branch, that box picked and in the middle)
function dvFocus(f){
  const d = DV.data; if (!d || !f) return;
  const tk = f.kind === 'branch' ? null : (f.topic || f.key);
  const n = d.views.findIndex(v => tk ? v.loose.includes(tk) || v.branches.some(bk => d.branches[bk].topics.includes(tk)) : v.branches.includes(f.key));
  if (n < 0) return toast(tk && d.more ? 'Its topic is past the first ' + Object.keys(d.topics).length + ' drawn' : 'It isn\'t in the quest\'s views');
  DV.view = n;
  const t = tk && d.topics[tk];
  DV.pick = f.kind === 'info' && t && t.responses.slice(0, 8).some(r => r.info === f.key) ? {kind: 'info', key: f.key, topic: tk}
    : tk ? {kind: 'topic', key: tk} : {kind: 'branch', key: f.key};
  dvDraw();
  const box = t ? t.box : d.branches[f.key].box, c = dvBox.querySelector('.dv-c');
  if (!box) return dvFit();
  const go = () => {
    if (!c.clientWidth) return;
    DV.z = Math.max(DV.z, 0.8);
    DV.x = c.clientWidth / 2 - (box[0] + box[2] / 2) * DV.z; DV.y = Math.min(60, c.clientHeight / 6) - box[1] * DV.z;
    DV.fitted = true; dvPlace();
  };
  c.clientWidth ? go() : requestAnimationFrame(go);
}

// ---------- picking, opening, panning ----------
{
  const c = dvBox.querySelector('.dv-c');
  c.addEventListener('pointerdown', e => {
    if (e.button !== 0) return;
    const hit = e.target.closest('[data-info],[data-topic],[data-branch]');
    if (hit) return;
    DV.drag = {x: e.clientX, y: e.clientY, ox: DV.x, oy: DV.y, moved: false};
    c.setPointerCapture(e.pointerId);
  });
  c.addEventListener('pointermove', e => {
    if (!DV.drag) return;
    DV.x = DV.drag.ox + e.clientX - DV.drag.x; DV.y = DV.drag.oy + e.clientY - DV.drag.y;
    DV.drag.moved = true; dvPlace();
  });
  c.addEventListener('pointerup', () => { if (DV.drag && !DV.drag.moved && DV.pick){ DV.pick = null; dvDraw(); } DV.drag = null; });
  c.addEventListener('wheel', e => {
    e.preventDefault();
    const r = c.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    const z = Math.max(0.1, Math.min(2.5, DV.z * Math.exp(-e.deltaY * 0.0015)));
    DV.x = mx - (mx - DV.x) * z / DV.z; DV.y = my - (my - DV.y) * z / DV.z; DV.z = z; dvPlace();
  }, {passive: false});
  c.addEventListener('click', e => {
    const hit = e.target.closest('[data-info],[data-topic],[data-branch]');
    if (!hit) return;
    if (DV.linking && hit.dataset.topic && !hit.dataset.info) return dvLinkTo(hit.dataset.topic);
    if (hit.dataset.info) DV.pick = {kind: 'info', key: hit.dataset.info, topic: hit.dataset.topic};
    else if (hit.dataset.topic) DV.pick = {kind: 'topic', key: hit.dataset.topic};
    else DV.pick = {kind: 'branch', key: hit.dataset.branch};
    dvDraw();
    openPanel('record'); showRecord(DV.pick.key);
  });
  c.addEventListener('contextmenu', e => {
    const hit = e.target.closest('[data-info],[data-topic],[data-branch]');
    e.preventDefault();
    cmShow(e, dvEntries(hit));
  });
  for (const b of dvBox.querySelectorAll('.dv-top [data-act]')) b.onclick = () => ({quest: dvPickQuest, topic: dvAddTopic, link: dvLinkStart, fit: dvFit})[b.dataset.act]();
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && DV.linking){ DV.linking = false; dvDraw(); }
  });
  new ResizeObserver(() => { if (dvBox.offsetWidth && DV.data && !DV.fitted){ DV.fitted = true; dvFit(); } }).observe(dvBox);
}

function dvEntries(hit){
  const d = DV.data, E = [];
  if (hit && hit.dataset.info){
    const info = hit.dataset.info, topic = hit.dataset.topic;
    DV.pick = {kind: 'info', key: info, topic}; dvDraw();
    E.push({label: 'Open the response', icon: 'record', quick: true, run: () => { openPanel('record'); showRecord(info); }});
    E.push({label: 'New topic after it…', icon: 'plus', quick: true, run: dvAddTopic});
    E.push({label: 'Leads to… (click a topic)', icon: 'link', quick: true, run: dvLinkStart});
    E.push({label: 'Leads to… (search)', icon: 'search', run: async () => { const k = await pickRecord(hit, ['DIAL'], 'Topic it leads to'); if (k) dvLinkTo(k); }});
    const r = d.topics[topic].responses.find(x => x.info === info);
    for (const to of (r ? r.links : [])) E.push({label: 'Doesn\'t lead to ' + ((d.topics[to] && (d.topics[to].text || d.topics[to].edid)) || to), icon: 'x', group: 'Links', run: () => dvUnlink(info, to)});
  } else if (hit && hit.dataset.topic){
    const tk = hit.dataset.topic;
    DV.pick = {kind: 'topic', key: tk}; dvDraw();
    E.push({label: 'Open the topic', icon: 'record', quick: true, run: () => { openPanel('record'); showRecord(tk); }});
    E.push({label: 'New response…', icon: 'plus', quick: true, run: () => dvAddResponse(tk)});
    E.push({label: 'New topic in its branch…', icon: 'plus', run: dvAddTopic});
  } else if (hit && hit.dataset.branch){
    const bk = hit.dataset.branch;
    DV.pick = {kind: 'branch', key: bk}; dvDraw();
    E.push({label: 'Open the branch', icon: 'record', quick: true, run: () => { openPanel('record'); showRecord(bk); }});
    E.push({label: 'New topic in it…', icon: 'plus', quick: true, run: dvAddTopic});
  } else {
    E.push({label: 'New topic (a new branch)…', icon: 'plus', quick: true, run: () => { DV.pick = null; dvAddTopic(); }});
    E.push({label: 'Fit the view', icon: 'focus', quick: true, run: dvFit});
    E.push({label: 'Another quest…', icon: 'record', run: dvPickQuest});
  }
  if (DV.quest) E.push({label: 'Open the quest', icon: 'record', run: () => { openPanel('record'); showRecord(DV.quest); }});
  return E;
}

// ---------- changes: each one Undo, through the server's dialogue functions ----------
function dvBranchOfPick(){
  const d = DV.data, p = DV.pick;
  if (!p) return null;
  if (p.kind === 'branch') return p.key;
  const t = d.topics[p.kind === 'topic' ? p.key : p.topic];
  return t && t.branch && d.branches[t.branch] ? t.branch : null;
}
async function dvAddTopic(){
  if (!DV.data) return dvPickQuest();
  const branch = dvBranchOfPick(), from = DV.pick && DV.pick.kind === 'info' ? DV.pick.key : null;
  const where = branch ? 'In ' + DV.data.branches[branch].edid : 'A new top-level branch';
  const got = await dialog({title: 'New topic', width: 460, body: `<label class="fld"><span>Player says</span><input class="dlg-in dv-pl"></label>` +
    `<label class="fld"><span>They answer</span><textarea class="dv-sa" rows="3"></textarea></label><p class="note">${esc(where)}${from ? ' · after the picked response' : ''}</p>`,
    buttons: [['Cancel', null], ['Add', back => ({player: back.querySelector('.dv-pl').value.trim(), says: back.querySelector('.dv-sa').value.trim()}), true]]});
  if (!got) return;
  if (!got.player || !got.says) return toast('Both lines are needed', 'err');
  const r = await send('/api/views/topic', {quest: DV.quest, branch, link_from: from, player: got.player, says: got.says});
  DV.pick = {kind: 'topic', key: r.topic};
  await dvLoad();
  toast('Topic added', 'ok');
}
async function dvAddResponse(topic){
  const says = await askText('New response', 'They answer');
  if (!says) return;
  const r = await send('/api/dialogue/add', {topic, says});
  DV.pick = {kind: 'info', key: r.info, topic};
  await dvLoad();
}
function dvLinkStart(){
  if (!DV.pick || DV.pick.kind !== 'info') return toast('Pick a response first (a row under a topic)');
  DV.linking = true; dvDraw();
}
async function dvLinkTo(topic){
  DV.linking = false;
  const info = DV.pick && DV.pick.kind === 'info' ? DV.pick.key : null;
  if (!info) return dvDraw();
  const p = await get('/api/record?key=' + encodeURIComponent(info));
  const now = ((p.plain || []).find(x => x.path === 'TCLT') || {value: []}).value.map(v => v[0]).filter(Boolean);
  if (now.includes(topic)){ dvDraw(); return toast('It already leads there'); }
  await send('/api/record/edit', {key: info, set: {TCLT: now.concat([topic])}, label: 'Link a response to a topic'});
  await dvLoad();
  toast('Linked', 'ok');
}
async function dvUnlink(info, topic){
  const p = await get('/api/record?key=' + encodeURIComponent(info));
  const now = ((p.plain || []).find(x => x.path === 'TCLT') || {value: []}).value.map(v => v[0]).filter(Boolean);
  await send('/api/record/edit', {key: info, set: {TCLT: now.filter(k => k !== topic)}, label: 'Take a link away'});
  await dvLoad();
}
// (after Undo / Redo the picture is read again: only when the edits changed. The page's 2-second poll calls
// showEdits too, and the view used to read itself again every time)
{
  const _show = showEdits;
  let was = null;
  showEdits = (...a) => {
    const r = _show(...a);
    const e = a[0], now = e ? [e.undo, e.redo, e.changed, e.new, e.dirty].join('|') : was;
    if (now === was) return r;
    const first = was === null;
    was = now;
    if (!first && DV.data && dvBox.offsetWidth && !DV.reading){ DV.reading = true; setTimeout(() => { DV.reading = false; dvLoad(); }, 50); }
    return r;
  };
}

// ---------- reaching it: Character › Dialogue views, Ctrl+Shift+D, right-click › Tools, a quest's Record panel ----------
{
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Dialogue views', icon: 'chat', group: 'Tools', gicon: 'file', key: 'Ctrl+Shift+D', run: () => dialogueViewOpen()});
    return E;
  };
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.splice(3, 0, {label: 'Dialogue views', key: 'Ctrl+Shift+D', run: () => dialogueViewOpen()});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'd'){ e.preventDefault(); dialogueViewOpen(); }
  });
  const keys = KEY_SHEET.find(g => g[0] === 'Everything else');
  if (keys) keys[1].splice(keys[1].length - 1, 0, ['Ctrl+Shift+D', 'Dialogue views']);
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const body = $('rec-body'), b = body && body.querySelector('.rc-head .badge');
    if (!key || !b || !['QUST', 'DIAL', 'DLBR', 'INFO'].includes(b.textContent) || body.querySelector('.dv-card')) return;
    const kind = b.textContent;
    const card = document.createElement('div');
    card.className = 'card dv-card';
    card.innerHTML = `<h5>${icon('chat')}${kind === 'QUST' ? 'Dialogue view' : 'Where it sits'}</h5><div class="cb"><div class="dvw"></div>` +
      `<button data-act="dv">${icon('chat')} Open the dialogue view</button></div>`;
    const first = body.querySelector('#rc-plain');
    first ? body.insertBefore(card, first) : body.appendChild(card);
    let w = null;
    card.querySelector('[data-act=dv]').onclick = async () => {
      if (kind === 'QUST') return dialogueViewOpen(key);
      if (!w) w = await get('/api/dialogue/where?key=' + encodeURIComponent(key));
      if (!w || w.error || !w.quest) return toast(w && w.error || 'It belongs to no quest');
      // (opens on the topic, or the branch; a response's row is picked when its topic box draws it, the first 8)
      dialogueViewOpen(w.quest.key, w.topic ? {kind: w.info ? 'info' : 'topic', key: w.info ? w.info.key : w.topic.key, topic: w.topic.key}
        : w.branch ? {kind: 'branch', key: w.branch.key} : null);
    };
    if (kind === 'QUST') return card.querySelector('.dvw').remove();
    w = await get('/api/dialogue/where?key=' + encodeURIComponent(key));
    if (!w || w.error || !card.isConnected) return;
    if (w.info && w.topic) DV_MARK.topic = w.topic.key, DV_MARK.info = w.info.key;
    dvWhere(card.querySelector('.dvw'), w, key);
  };
}

// ---------- where a line sits: quest › branch › topic › response (views.dialogue_where), each a link ----------
// (a tester, 4 Dec 2026: a Find Text row dropped them into a topic of 291 lines with no branch, "i can't track the
// branch of the dialogue of this dialogue". The response shown last is marked in its topic's Responses list.)
const DV_MARK = {topic: null, info: null};
function dvWhere(el, w, key){
  const t = w.topic, br = w.branch, q = w.quest;
  const a = (k, text, tip) => `<a class="fl" data-go="${esc(k)}" title="${esc(tip || k)}">${esc(text)}</a>`;
  const tname = t ? (t.name ? '“' + t.name + '”' : (t.shared ? t.subtype_name : t.edid || t.key)) : '';
  const parts = [q ? 'Quest ' + a(q.key, q.name || q.edid, (q.edid || '') + ' · ' + q.key) : '<em>in no quest</em>'];
  if (br && br.missing) parts.push(`<span class="dvw-nb" title="The topic names branch ${esc(br.key)}, which isn't in the loaded plugins: a plugin that has it isn't loaded (File › Data), or it was deleted">branch ${esc(br.key)} not loaded</span>`);
  else if (br) parts.push('Branch ' + a(br.key, br.edid || br.key, (br.top ? 'A top-level branch: the player can start it' : 'A branch the player reaches from another') + ' · ' + br.key));
  else if (t) parts.push(`<span class="dvw-nb">not in a branch</span>`);
  if (t) parts.push('Topic ' + a(t.key, tname, `${t.edid || '(no editor ID)'} · ${t.category_name}${t.subtype !== 'CUST' ? ' › ' + t.subtype_name : ''} · ${t.key}`) +
    (t.shared ? ` <small>(${esc(t.category_name)})</small>` : ''));
  const info = w.info || (t && DV_MARK.topic === t.key && DV_MARK.info ? {key: DV_MARK.info} : null);
  if (info && t) parts.push(info.key === key ? `<b>response ${t.at || '?'} of ${t.responses}</b>`
    : a(info.key, 'the response you came from', info.line || info.key));
  else if (t) parts.push(`${t.responses} response${t.responses === 1 ? '' : 's'}`);
  const why = !t ? '' : t.shared ? `One of the game's shared topics (${t.category_name} › ${t.subtype_name}): it has no branch and no player line. ` +
      `When the moment comes, the game picks one of its ${t.responses} responses whose conditions fit (who speaks, where, quest stage).`
    : t.category === 2 ? 'A scene\'s topic: the scene says it, not the player.'
    : br && br.missing ? 'Its branch isn\'t in the loaded plugins: load the plugin that has it (File › Data) to see the branch.'
    : !br ? 'Not in a branch: the player reaches it only from a response that lists it under Then the player can choose, if any.'
    : br.start === t.key ? 'Where the branch starts: the player can pick it when the branch is offered.'
    : 'The player reaches it from a response in the branch that leads here.';
  el.innerHTML = `<div class="dvw-c">${parts.join(' <span class="dvw-s">›</span> ')}</div>` + (why ? `<div class="dvw-n">${esc(why)}</div>` : '');
  for (const x of el.querySelectorAll('[data-go]')) x.onclick = () => showRecord(x.dataset.go);
}
// (a topic opened after one of its responses: that response marked and scrolled to in the Responses list)
{
  const _tc = topicCard;
  topicCard = async key => {
    await _tc(key);
    const card = $('rec-body') && $('rec-body').querySelector('.tpc-card');
    if (!card || DV_MARK.topic !== key) return;
    const row = [...card.querySelectorAll('.tpc-r')].find(r => r.dataset.go === DV_MARK.info);
    if (!row) return;
    row.classList.add('on');
    row.title = 'The response you came from · ' + DV_MARK.info;
    row.scrollIntoView({block: 'center'});
  };
}
