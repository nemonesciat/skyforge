// ---------- Agent chat (the owner, 8 Dec 2026: talk to a model on this PC from inside Skyforge, no outside program) ----------
// The loop runs in the server (chatserve.py): the words go to Ollama with a short brief and a few of the agent tools,
// each tool call runs as a coding agent's does (one Undo a change, never Save or Play). Here: the conversation, each
// tool call as one line (click it for its answer), Send / Stop, the context used, and the settings (Ollama's address,
// model, context length, thinking). Tools › Agent chat, Alt+A.
const ACH = {v: 0, ev: new Map(), busy: false, ctx: {}, set: null, groups: [], all: [], models: [], open: new Set(), timer: null};
const achBox = document.createElement('div');
achBox.className = 'ach';
achBox.innerHTML = `
<div class="ach-set" hidden>
  <label>Ollama <input class="ach-addr" spellcheck="false" title="Where Ollama answers. Leave it empty: Skyforge finds it by itself."></label>
  <label>Model <select class="ach-model" title="The models Ollama has: one that can use tools"></select></label>
  <label>Context <select class="ach-ctx" title="How much the model keeps in mind. Changing it makes Ollama load the model again.">
    <option value="0">As Ollama has it</option><option>32768</option><option>65536</option><option>131072</option><option>262144</option></select></label>
  <label>Thinking <select class="ach-think" title="Whether the model thinks before it answers: slower, often better">
    <option value="off">Off</option><option value="on">On</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></label>
  <div class="ach-groups" title="Tools the model is given besides the basic ones. Words in your request add more by themselves."></div>
</div>
<div class="ach-list"></div>
<div class="ach-foot">
  <textarea class="ach-in" rows="3" placeholder="What should the model do? (Enter sends, Shift+Enter a new line)"></textarea>
  <div class="ach-bar"><span class="ach-ctxt"></span><button class="ach-go">Send</button></div>
</div>`;
panel('agentchat', 'Agent chat', 'person', achBox, [
  ['gear', 'Settings: Ollama, model, context, thinking, tools', () => achSettings()],
  ['plus', 'New chat (the model forgets this one; your changes stay)', () => achNew()],
]);
{
  const st = document.createElement('style');
  st.textContent = `
.ach{display:flex;flex-direction:column;height:100%;min-height:0}
.ach-set{display:grid;grid-template-columns:1fr 1fr;gap:5px 8px;padding:8px;border-bottom:1px solid var(--line)}
.ach-set[hidden]{display:none}
.ach-set label{display:flex;flex-direction:column;gap:2px;color:var(--muted);font-size:12px;min-width:0}
.ach-set input,.ach-set select{min-width:0}
.ach-groups{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:4px}
.ach-chip{padding:1px 8px;border:1px solid var(--line2);border-radius:10px;font-size:12px;cursor:pointer;color:var(--muted)}
.ach-chip.on{border-color:var(--accent);color:var(--text);background:var(--accent-dim)}
.ach-list{flex:1;min-height:0;overflow:auto;padding:6px 8px;display:flex;flex-direction:column;gap:5px}
.ach-u{align-self:flex-end;max-width:88%;background:var(--accent-dim);border-radius:8px;padding:5px 8px;white-space:pre-wrap;overflow-wrap:anywhere}
.ach-m{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.4}
.ach-th{color:var(--muted);font-size:12px;font-style:italic;white-space:pre-wrap;overflow-wrap:anywhere;max-height:4.2em;overflow:hidden}
.ach-meta{color:var(--muted);font-size:11.5px}
.ach-t{display:flex;gap:6px;align-items:baseline;cursor:pointer;font-size:12.5px;padding:2px 4px;border-radius:4px}
.ach-t:hover{background:var(--hover)}
.ach-t .w{color:var(--muted);flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ach-t .ok{color:var(--ok);flex:none;width:12px}.ach-t .x{color:var(--red);flex:none;width:12px}
.ach-t .sp{flex:none;width:9px;height:9px;border:2px solid var(--accent);border-right-color:transparent;border-radius:50%;animation:alspin .8s linear infinite}
.ach-ans{font-size:12px;color:var(--muted);white-space:pre-wrap;overflow-wrap:anywhere;margin:0 4px 2px 22px;max-height:12em;overflow:auto;background:var(--bg);border-radius:4px;padding:4px 6px}
.ach-note{color:var(--muted);font-size:12px;text-align:center}
.ach-err{color:var(--red);white-space:pre-wrap}
.ach-foot{border-top:1px solid var(--line);padding:6px 8px;display:flex;flex-direction:column;gap:5px}
.ach-in{width:100%;box-sizing:border-box;resize:vertical;min-height:44px;max-height:200px}
.ach-bar{display:flex;align-items:center;gap:8px}
.ach-ctxt{flex:1;min-width:0;color:var(--muted);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ach-go{width:70px;flex:none}
.ach-ctxt.ach-looking{color:var(--gold)}
.ach-wait{font-size:12px;color:var(--gold);margin:0 4px 2px 22px}
.ach-card{display:flex;flex-direction:column;gap:7px;padding:10px;border:1px solid var(--line2);border-radius:8px;background:var(--hover);line-height:1.4}
.ach-cbtn{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.ach-cbtn input{flex:1;min-width:120px}
.ach-mlist button{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ach-else summary{cursor:pointer;color:var(--muted);font-size:12px}
.ach-else .ach-cbtn{margin-top:5px}
.ach-pbar{height:6px;border-radius:3px;background:var(--bg);overflow:hidden}
.ach-pbar i{display:block;height:100%;background:var(--accent);transition:width .4s}`;
  document.head.appendChild(st);
}
const achQ = c => achBox.querySelector(c);

function achK(n){ return n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1) + 'k' : String(n || 0); }
function achLimit(){
  const s = ACH.set || {};
  if (s.ctx) return s.ctx;
  const m = ACH.models.find(m => m.name === s.model);
  return m && m.loaded_ctx || null;
}
function achDrawBar(){
  const c = ACH.ctx || {}, lim = achLimit();
  const t = c.used ? `Context ${achK(c.used)}${lim ? ' / ' + achK(lim) : ''} · ${c.tools} tools` : ACH.conn && !ACH.conn.found ? 'Ollama not found' : (ACH.set && ACH.set.model ? ACH.set.model : 'No model chosen yet');
  const el = achQ('.ach-ctxt');
  // (only looking for a while: said, so the user knows it hasn't started building yet)
  const look = ACH.busy && ACH.looks >= 4 ? `${ACH.looks} lookups, no change yet · ` : '';
  el.textContent = look + t;
  el.classList.toggle('ach-looking', !!look);
  el.title = c.used ? `What the model had in mind at its last step: ${c.prompt || 0} tokens read, ${c.out || 0} written. Tools offered: ${c.tools}.` : '';
  const go = achQ('.ach-go');
  go.textContent = ACH.busy ? 'Stop' : 'Send';
  go.title = ACH.busy ? 'Stop the model (a step already running finishes first)' : 'Send (Enter)';
}
// ---- connecting, with no typing (the owner, 8 Dec 2026: "make it easy to connect this"): Ollama found by itself, its
// models listed, one chosen by itself when there's only one, a model downloaded through Ollama when there's none.
// Until it's ready the list shows one card saying what to do, in a sentence.
function achCard(){
  const c = ACH.conn;
  if (!c) return '<div class="ach-card"><div class="ach-meta">Looking for Ollama…</div></div>';
  if (!c.found) return `<div class="ach-card"><b>Ollama isn't running on this PC</b>
    <div>The chat uses <a class="link" href="https://ollama.com/download" target="_blank" rel="noopener">Ollama</a>, a free program that runs AI models on your own PC. Install it (or start it), then:</div>
    <div class="ach-cbtn"><button class="primary" data-act="retry">Try again</button></div>
    <details class="ach-else"><summary>Ollama is on another address</summary>
      <div class="ach-cbtn"><input class="ach-addr2" spellcheck="false" placeholder="http://127.0.0.1:11434" value="${esc((c.settings || {}).address || '')}"><button data-act="addr">Use it</button></div>
      <div class="ach-meta">Looked at: ${esc((c.tried || []).join(', '))}</div></details></div>`;
  const usable = (c.models || []).filter(m => m.tools), p = c.pull || {};
  if (!usable.length || p.state === 'running'){
    const pct = p.total ? Math.round(100 * p.done / p.total) : 0;
    const bar = p.state === 'running' ? `<div class="ach-pbar"><i style="width:${pct}%"></i></div><div class="ach-meta">${esc(p.model)}: ${esc(p.status || '')}${p.total ? ` · ${(p.done / 1e9).toFixed(1)} of ${(p.total / 1e9).toFixed(1)} GB` : ''}</div>` : '';
    const err = p.state === 'failed' ? `<div class="ach-err">${esc(p.error || '')}</div>` : '';
    return `<div class="ach-card"><b>${p.state === 'running' ? 'Downloading a model' : 'Ollama needs a model'}</b>
      <div>${p.state === 'running' ? 'Ollama is downloading it; the chat is ready when it ends. You can keep working meanwhile.' : esc(c.say || '')}</div>
      <div class="ach-cbtn"><input class="ach-pname" spellcheck="false" value="${esc(p.model || c.suggest || '')}" title="A model's name from ollama.com/library: one marked 'tools'" ${p.state === 'running' ? 'disabled' : ''}>
        <button class="primary" data-act="pull" ${p.state === 'running' ? 'disabled' : ''}>Download</button></div>${bar}${err}</div>`;
  }
  const st = c.settings || {};
  if (!st.model) return `<div class="ach-card"><b>Choose the model to use</b>
    <div class="ach-cbtn ach-mlist">${usable.map(m => `<button data-act="pick" data-m="${esc(m.name)}" title="${m.size} GB">${esc(m.name)}</button>`).join('')}</div>
    <div class="ach-meta">Bigger models do better and run slower. You can change it in ⚙ Settings.</div></div>`;
  return '';
}
achQ('.ach-list').addEventListener('click', async e => {
  const b = e.target.closest('[data-act]');
  if (!b) return;
  const act = b.dataset.act;
  if (act === 'retry') return achConnect();
  if (act === 'addr'){ await achSet({address: achQ('.ach-addr2').value}); return achConnect(); }
  if (act === 'pick'){ await achSet({model: b.dataset.m}); return achConnect(); }
  if (act === 'pull'){
    const r = await post('/api/chat/pull', {model: achQ('.ach-pname').value.trim()});
    if (r.error) return toast(r.error);
    achConnect();
  }
});
async function achConnect(){
  let r;
  try { r = await get('/api/chat/models'); } catch (e) { return; }
  ACH.conn = r; ACH.models = r.models || []; ACH.set = r.settings;
  achDraw();
  if (achQ('.ach-set').hidden === false) achFillSettings();
  clearTimeout(ACH.pullT);
  if (r.pull && r.pull.state === 'running') ACH.pullT = setTimeout(achConnect, 1000);    // (the download's bar)
}
function achDraw(){
  const list = achQ('.ach-list');
  const near = list.scrollHeight - list.scrollTop - list.clientHeight < 40;
  const rows = [...ACH.ev.values()].sort((a, b) => a.n - b.n);
  const card = achCard();
  if (card || !rows.length){
    list.innerHTML = card || '<div class="empty-note">Ask for something to be made, e.g. "Make a new interior called Test Room and put a chair in it". The model works in the plugin you have open; every change it makes is one Undo, and nothing is saved until you save.</div>';
    achDrawBar();
    return;
  }
  list.innerHTML = rows.map(e => {
    if (e.kind === 'user') return `<div class="ach-u">${esc(e.text)}</div>`;
    if (e.kind === 'note') return `<div class="ach-note">${esc(e.text)}</div>`;
    if (e.kind === 'error') return `<div class="ach-err">${esc(e.text)}</div>`;
    if (e.kind === 'tool'){
      const mark = e.state === 'running' ? '<span class="sp"></span>' : e.state === 'failed' ? '<span class="x">✕</span>' : '<span class="ok">✓</span>';
      const secs = e.secs != null ? ` <span class="ach-meta">${e.secs} s</span>` : '';
      const ans = ACH.open.has(e.n) && e.text ? `<div class="ach-ans">${esc(e.text)}</div>` : '';
      const wait = e.state === 'running' && ACH.wait ? `<div class="ach-wait">${esc(ACH.wait)}</div>` : '';
      return `<div class="ach-t" data-n="${e.n}" title="Click for its answer">${mark}<b>${esc(e.title || e.tool)}</b><span class="w">${esc(e.what || '')}</span>${secs}</div>${wait}${ans}`;
    }
    // (the model's own words; while it thinks, the end of its thinking)
    const run = e.state === 'running';
    const th = run && e.thinking && !e.text ? `<div class="ach-th">${esc(e.thinking)}</div>` : '';
    const txt = e.text ? `<div class="ach-m">${esc(e.text)}</div>` : '';
    const meta = run ? (e.text || e.thinking ? '' : '<div class="ach-meta">Waiting for the model…</div>')
      : (e.text && e.secs != null ? `<div class="ach-meta">${e.secs} s${e.ctx ? ' · context ' + achK(e.ctx.used) : ''}</div>` : '');
    return th + txt + meta;
  }).join('');
  if (near) list.scrollTop = list.scrollHeight;
  achDrawBar();
}
achQ('.ach-list').addEventListener('click', e => {
  const t = e.target.closest('.ach-t');
  if (!t) return;
  const n = +t.dataset.n;
  ACH.open.has(n) ? ACH.open.delete(n) : ACH.open.add(n);
  achDraw();
});

async function achPoll(){
  let r;
  try { r = await get('/api/chat?since=' + ACH.v); } catch (e) { return; }
  if (r.v < ACH.v){ ACH.ev.clear(); ACH.v = 0; return achPoll(); }      // (a new chat, or Skyforge started again)
  const was = ACH.busy;
  // (while the model works, what it selects doesn't bring the Record tab over the chat: frame.js frFromOtherPanel)
  if ((was || r.busy) && achShown() && typeof FR_DOWN !== 'undefined') FR_DOWN = {el: achBox, t: performance.now(), pan: 'agentchat'};
  for (const e of r.events) ACH.ev.set(e.n, e);
  ACH.v = r.v; ACH.busy = r.busy; ACH.looks = r.looks || 0; ACH.next = r.next || []; const waitWas = ACH.wait; ACH.wait = r.wait || null; ACH.ctx = r.ctx || {}; ACH.set = r.settings; ACH.groups = r.groups || []; ACH.all = r.all_groups || [];
  if (r.events.length || was !== r.busy || waitWas !== ACH.wait) achDraw(); else achDrawBar();
  if (was && !r.busy && typeof poll === 'function') poll();        // (the Undo list and Changes follow at once)
}
function achShown(){ return !!(achBox.isConnected && achBox.offsetParent); }
function achTick(){
  // (asks the server only while the model works, and once when the panel first shows: idle, it sends nothing)
  clearTimeout(ACH.timer);
  ACH.timer = setTimeout(async () => {
    if (ACH.busy || (achShown() && !ACH.seen)){ ACH.seen = true; await achPoll(); }
    achTick();
  }, ACH.busy ? 400 : 1500);
}

// (what the model is told about the window: the place open and the spot the view looks at, so "here" means there)
function achWhere(){
  let spot = null;
  try { if (S.openCell && typeof playSpot === 'function'){ const p = playSpot(); if (p.every(Number.isFinite)) spot = p.slice(0, 3); } } catch (e) {}
  return {place: S.openCell || null, placeName: S.openName || '', spot};
}
async function achSend(){
  if (ACH.busy){ await post('/api/chat/stop'); return achPoll(); }
  const inp = achQ('.ach-in'), text = inp.value.trim();
  if (!text) return inp.focus();
  if (!ACH.set || !ACH.set.model || !ACH.conn || !ACH.conn.found){ await achConnect(); if (achCard()) return; }
  const r = await post('/api/chat/send', Object.assign({text}, achWhere()));
  if (r.error) return toast(r.error);
  inp.value = '';
  ACH.busy = true;
  achDrawBar();
  await achPoll();
  achTick();
}
achQ('.ach-go').onclick = () => achSend().catch(fail);
achQ('.ach-in').addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.altKey){ e.preventDefault(); achSend().catch(fail); }
  e.stopPropagation();          // (typing here never moves the camera or runs a key)
});

async function achNew(){
  if (ACH.busy) return toast('Stop the model first');
  const r = await post('/api/chat/new');
  if (r.error) return toast(r.error);
  ACH.ev.clear(); ACH.open.clear(); ACH.v = 0; ACH.ctx = {};
  await achPoll();
  achDraw();
}

async function achSettings(open){
  const box = achQ('.ach-set');
  box.hidden = open === true ? false : !box.hidden;
  if (box.hidden) return;
  await achConnect();
}
function achFillSettings(){
  const s = ACH.set || {}, c = ACH.conn || {};
  const addr = achQ('.ach-addr');
  addr.value = s.address || '';
  addr.placeholder = c.found ? 'Found: ' + c.address : 'Not found';
  achQ('.ach-ctx').value = String(s.ctx || 0);
  achQ('.ach-think').value = s.think || 'off';
  achGroups();
  achModels();
}
function achModels(){
  const sel = achQ('.ach-model'), s = ACH.set || {};
  if (!ACH.conn || !ACH.conn.found){ sel.innerHTML = '<option value="">Ollama isn\'t running</option>'; return; }
  sel.title = 'The models Ollama has: one that can use tools';
  sel.innerHTML = (s.model ? '' : '<option value="">Choose…</option>') + ACH.models.map(m =>
    `<option value="${esc(m.name)}" ${m.tools ? '' : 'disabled'}>${esc(m.name)} · ${m.size} GB${m.tools ? '' : ' (no tools)'}</option>`).join('');
  if (s.model && !ACH.models.some(m => m.name === s.model)) sel.insertAdjacentHTML('afterbegin', `<option value="${esc(s.model)}">${esc(s.model)} (not in Ollama)</option>`);
  sel.value = s.model || '';
  achDrawBar();
}
function achGroups(){
  const s = ACH.set || {}, mine = new Set(s.groups || []), now = new Set(ACH.groups);
  const tip = {records: 'New and changed records', building: 'Interiors, houses, dungeons, furnishing, doors, navmesh', outside: 'Ground, roads, map markers, whole worlds',
    quests: 'Quests, dialogue, voices', scripts: 'Papyrus and placed things\' properties', assets: 'Models, textures, sounds', advanced: 'Every route of Skyforge\'s window, Check the plugin'};
  achQ('.ach-groups').innerHTML = ACH.all.map(g => `<span class="ach-chip ${mine.has(g) ? 'on' : ''}" data-g="${g}" title="${esc(tip[g] || '')}${now.has(g) && !mine.has(g) ? ' (in use in this chat)' : ''}">${g}${now.has(g) && !mine.has(g) ? ' ·' : ''}</span>`).join('');
}
async function achSet(body){
  const r = await post('/api/chat/settings', body);
  if (r.error) return toast(r.error);
  ACH.set = r.settings;
  achDrawBar();
}
achQ('.ach-addr').onchange = e => achSet({address: e.target.value}).then(achConnect).catch(fail);
achQ('.ach-model').onchange = e => achSet({model: e.target.value}).catch(fail);
achQ('.ach-ctx').onchange = e => achSet({ctx: +e.target.value}).catch(fail);
achQ('.ach-think').onchange = e => achSet({think: e.target.value}).catch(fail);
achQ('.ach-groups').onclick = e => {
  const c = e.target.closest('.ach-chip');
  if (!c) return;
  const g = new Set((ACH.set || {}).groups || []);
  g.has(c.dataset.g) ? g.delete(c.dataset.g) : g.add(c.dataset.g);
  achSet({groups: [...g]}).then(achGroups).catch(fail);
};

function agentChat(){
  openPanel('agentchat');
  achPoll().then(achConnect).then(() => achQ('.ach-in').focus()).catch(fail);
  achTick();
}
{
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.altKey && !e.ctrlKey && !e.shiftKey && !e.metaKey && (e.key || '').toLowerCase() === 'a'){ e.preventDefault(); e.stopPropagation(); agentChat(); }
  }, true);
  // (menus.js puts it in Tools by its label in MENU_PLAN)
  MENUS.find(m => m[0] === 'Edit')[1].push({label: 'Agent chat', key: 'Alt+A', run: agentChat});
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Everything else');
  if (sheet) sheet[1].push(['Alt+A', 'Agent chat: a model on this PC works in Skyforge']);
  achTick();
}
