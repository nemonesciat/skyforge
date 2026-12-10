// ---------- Coding agents (server: mcpserver.py at /mcp): Edit › Coding agents…, and the window following them ----------
// Off until switched on here. The address carries a key; Connect Claude Code puts it in Claude Code's settings in one
// click; agents that start a command use the stdio line. What an agent does is one Undo a step, marked 🤖 with its
// name; this window goes to the place it works in and selects what it placed or moved, with a line saying what it did.
const AG = {n: null, busy: null};

// The dialog says only what's true (the owner, 4 Dec 2026: it said "Claude Code is connected" on a button while no
// Claude Code session had the tools): whether Claude Code is SET UP to reach this Skyforge, and which agents are
// actually talking to it now with how many of its tools. Address, command and key are behind Other program… (agentsOther).
function agAgo(s){ return s < 5 ? 'just now' : s < 90 ? s + ' s ago' : s < 5400 ? Math.round(s / 60) + ' min ago' : Math.round(s / 3600) + ' h ago'; }

// (calm, the owner, 10 Dec 2026: "i meant this when i said it was getting crowded": one line an agent (dot, name, one
// button), what its state means in the tooltip, a note line only when something is wrong; who's talking only while one
// is; the command, settings lines, address and key behind "Other program…", a small dialog of its own)
const AG_STATE = {yes: ['ok', 'Connected: new sessions in it have Skyforge’s tools.'],
                  old: ['warn', 'Set up for another Skyforge copy or an older one: Connect points it at this one.'],
                  no: ['off', 'Not connected.'], unreadable: ['warn', "Its settings file couldn't be read."]};

async function agentsDialog(){
  let st = await get('/api/mcp');
  const box = document.createElement('div');
  box.className = 'ag';
  let chat = null;
  get('/api/chat/models').then(r => { chat = r; draw(); }).catch(() => {});
  const chatLine = () => {
    if (!chat) return `<div class="ag-line"><span class="ag-dot off"></span><b>Ollama</b><span class="ag-what">looking…</span><button id="ag-chat" class="ag-act">Agent chat</button></div>`;
    const tools = (chat.models || []).filter(m => m.tools), model = (chat.settings || {}).model;
    const [dot, what, tip] = !chat.found ? ['off', 'not running', 'Agent chat talks to a model on this PC through Ollama (free, ollama.com). Start it, then open Agent chat.']
      : !tools.length ? ['warn', 'no model that can use tools', 'Open Agent chat: it downloads one for you.']
      : ['ok', esc(model || tools[0].name), 'Agent chat (Alt+A) talks to it directly: nothing to set up, no other program, and the tick below isn’t needed for it.'];
    return `<div class="ag-line" title="${tip}"><span class="ag-dot ${dot}"></span><b>Ollama</b><span class="ag-what">${what}</span><button id="ag-chat" class="ag-act">Agent chat</button></div>`;
  };
  const agentLine = a => {
    const [dot, tip] = AG_STATE[a.state] || AG_STATE.no;
    const btn = a.state === 'yes' ? `<button class="ag-act" data-ag="${esc(a.id)}" data-do="disconnect" title="Take Skyforge out of ${esc(a.name)}'s settings">Disconnect</button>`
      : a.state === 'unreadable' ? ''
      : `<button class="ag-act primary" data-ag="${esc(a.id)}" data-do="connect" title="${esc(tip)} Its settings are kept and the old file backed up; start a new session in it after.">Connect</button>`;
    const wrong = a.state === 'unreadable' ? `<div class="ag-sub ag-warn">${esc(tip)}</div>` : '';
    return `<div class="ag-line" title="${esc(tip + '\n' + (a.file || ''))}"><span class="ag-dot ${dot}"></span><b>${esc(a.name)}</b><span class="ag-what"></span>${btn}</div>${wrong}`;
  };
  const draw = () => {
    const n = st.tools || 0, found = st.agents || [];
    // (talking now: heard in the last two minutes)
    const live = (st.clients || []).filter(c => c.last < 120);
    box.innerHTML = `<div class="ag-h" style="margin-top:0">A model on this PC</div>${chatLine()}` +
      `<div class="ag-h" title="Connect gives a program Skyforge's ${n} tools: its settings kept, the old file backed up. Start a new session in it after.">Agents on this PC</div>` +
      `<label class="ag-on" title="Off: no agent program can reach Skyforge (Agent chat doesn't need it)"><input type="checkbox" id="ag-on" ${st.on ? 'checked' : ''}> Let agents connect</label>` +
      (!st.on ? '' : (found.length ? found.map(agentLine).join('') : `<div class="ag-sub">None found on this PC.</div>`) +
        (live.length ? `<div class="ag-h">Talking to Skyforge</div>` + live.map(c => `<div class="ag-line" title="${c.calls} calls${c.last_title ? ', last: ' + esc(c.last_title) : ''}"><span class="ag-dot ${c.tools != null && c.tools < n ? 'warn' : 'ok'}"></span><b>${esc(c.name)}</b><span class="ag-what">${c.last < 15 ? 'working' : 'connected'}${c.tools != null && c.tools < n ? ' · older tool list: start a new session' : ''}</span></div>`).join('') : '')) +
      `<div class="ag-foot"><span title="What an agent does is one Undo a step, marked 🤖. It never saves, starts the game or uses your screen.">Agents work in your unsaved edits.</span>` +
      `<span class="ag-links"><a href="#" id="ag-rules" title="${esc(AG_MODES[st.mode || 'all'][1])}${st.notes ? ' Notes: ' + esc(st.notes.slice(0, 120)) : ''}">Rules…</a>` +
      (st.on ? `<a href="#" id="ag-other" title="The command, settings lines and address for a program not in the list">Other program…</a>` : '') + `</span></div>`;
    box.querySelector('#ag-chat').onclick = () => { box.closest('.dlg-back')?.querySelector('.dlg-f button')?.click(); agentChat(); };
    box.querySelector('#ag-on').onchange = async e => { st = await post('/api/mcp', {on: e.target.checked}); draw(); };
    box.querySelector('#ag-rules').onclick = e => { e.preventDefault(); agentsRules(st, r => { st = r; draw(); }); };
    if (!st.on) return;
    box.querySelector('#ag-other').onclick = e => { e.preventDefault(); agentsOther(st, r => { st = r; draw(); }); };
    box.querySelectorAll('[data-ag]').forEach(b => b.onclick = async () => {
      const a = found.find(x => x.id === b.dataset.ag), go = b.dataset.do === 'connect';
      if (!go && !(await ask('Disconnect ' + a.name + '?', 'Skyforge is taken out of its settings (the old file kept in backups). Its sessions lose Skyforge\'s tools.', 'Disconnect'))) return;
      const r = await busy((go ? 'Connecting ' : 'Disconnecting ') + a.name, () => post('/api/mcp/agent', {id: a.id, do: b.dataset.do}));
      if (r.error) return fail(r.error);
      st = r; draw();
      toast(go ? a.name + ' is connected: ' + (a.note || 'start a new session in it to use Skyforge') : a.name + ' no longer has Skyforge', 'ok', 6000);
    });
  };
  draw();
  // (who's talking to Skyforge, kept current while the dialog is open)
  const tick = setInterval(async () => {
    if (!box.isConnected) return clearInterval(tick);
    try { const r = await get('/api/mcp'); if (JSON.stringify(r) !== JSON.stringify(st)){ st = r; draw(); } } catch (e) {}
  }, 3000);
  try { await dialog({title: 'Coding agents', body: box, width: 460, buttons: [['Done', true, true]]}); }
  finally { clearInterval(tick); }
}

// (Rules…: what agents may do and notes every agent is given, Agent chat's model too; the owner's yes, 10 Dec 2026)
const AG_MODES = {look: ['Look only', 'Agents may read, search and look, and change nothing.'],
                  build: ['Build', 'Agents may add and change, but not delete what was there before.'],
                  all: ['Everything', 'Agents may use every tool.']};
async function agentsRules(st, changed){
  const box = document.createElement('div');
  box.className = 'ag';
  box.innerHTML = `<div class="ag-lab">Agents may</div><div class="ag-modes">` +
    Object.entries(AG_MODES).map(([k, [l, tip]]) => `<label title="${esc(tip)}"><input type="radio" name="ag-mode" value="${k}" ${(st.mode || 'all') === k ? 'checked' : ''}> ${l}</label>`).join('') +
    `</div><div class="ag-lab" title="Given to every agent when it connects, Agent chat too">Notes for agents</div>` +
    `<textarea id="ag-notes" rows="6" maxlength="2000" placeholder="Prefix editor IDs with MyMod_. Keep to the Nordic style. Leave Whiterun alone.">${esc(st.notes || '')}</textarea>`;
  const ok = await dialog({title: 'Rules for agents', body: box, width: 440, buttons: [['Cancel', false], ['Save', true, true]]});
  if (!ok) return;
  const mode = box.querySelector('[name=ag-mode]:checked').value, notes = box.querySelector('#ag-notes').value;
  const r = await post('/api/mcp/rules', {mode, notes});
  if (r.error) return fail(r.error);
  changed(r);
  toast('Rules saved: what agents may do holds at once; the notes reach each agent as it starts', 'ok', 6000);
}

// (a program not in the list: what to give it, each with Copy; opened from the Coding agents window's foot)
async function agentsOther(st, changed){
  const sn = st.snippets || {};
  const box = document.createElement('div');
  box.className = 'ag';
  let fmt = 'json';
  const draw = () => {
    box.innerHTML = `<div class="ag-lab" title="For a program that starts Skyforge's bridge itself">Command</div>` +
      `<div class="ag-row"><input readonly value="${esc(st.stdio)}"><button id="ag-c1">Copy</button></div>` +
      `<div class="ag-lab">Settings lines <select id="ag-fmt">${[['json', 'JSON'], ['yaml', 'YAML'], ['toml', 'TOML']].map(([k, l]) => `<option value="${k}" ${k === fmt ? 'selected' : ''}>${l}</option>`).join('')}</select></div>` +
      `<div class="ag-row"><textarea readonly rows="5">${esc(sn[fmt] || '')}</textarea><button id="ag-c2">Copy</button></div>` +
      `<div class="ag-lab" title="For a program that connects by address; the key is in it">Address</div>` +
      `<div class="ag-row"><input readonly value="${esc(st.address)}"><button id="ag-c3">Copy</button><button id="ag-key" title="A new key: the old address stops working">New key</button></div>`;
    box.querySelector('#ag-c1').onclick = () => copyText(st.stdio, 'the command');
    box.querySelector('#ag-c2').onclick = () => copyText(sn[fmt] || '', 'the lines');
    box.querySelector('#ag-c3').onclick = () => copyText(st.address, 'the address');
    box.querySelector('#ag-fmt').onchange = e => { fmt = e.target.value; draw(); };
    box.querySelector('#ag-key').onclick = async () => {
      if (!(await ask('A new key?', 'Agents using the old address stop working until they get the new one.', 'New key'))) return;
      st = await post('/api/mcp/newkey', {}); changed(st); draw();
    };
  };
  draw();
  await dialog({title: 'Other program', body: box, width: 520, buttons: [['Done', true, true]]});
}

// the window follows what agents do
async function agentsPoll(){
  try {
    const r = await get('/api/agents?since=' + (AG.n === null ? 1e9 : AG.n));
    if (AG.n === null){ AG.n = r.n; return; }            // (what happened before this page opened isn't replayed)
    AG.n = r.n;
    $('st-agent').textContent = r.busy ? '🤖 ' + r.busy.agent + ': ' + r.busy.title + (r.busy.wait ? ' · ' + r.busy.wait : r.busy.what ? ' · ' + r.busy.what : '') + '…' : '';
    AG.working = !!r.busy;
    for (const a of r.acts){
      if (a.cell && a.cell !== S.openCell && !(typeof OUT !== 'undefined' && OUT.world && a.cell.includes('|')))
        await openCellView(a.cell);
      if (a.changed){
        const s = await get('/api/state'); if (s.edits) showEdits(s.edits);
        await refresh(a.refs && a.refs.length ? a.refs : undefined);
        if (typeof changesRefresh === 'function') changesRefresh();
      } else if (a.refs && a.refs.length) select(a.refs.filter(k => W.byKey.has(k)));
      if (a.kind === 'save'){            // (an agent never saves: it asks, and the user says)
        ask('Save the plugin?', '🤖 ' + a.agent + ': ' + (a.text || 'asks you to save'), 'Save').then(yes => { if (yes) save(); });
        continue;
      }
      if (a.text) toast('🤖 ' + a.agent + ': ' + a.text, 'info', 5000);
    }
  } catch (e) {}
}
{
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  const at = edit.findIndex(x => x.label === 'Preferences…');
  edit.splice(at, 0, {label: 'Coding agents…', run: agentsDialog});
  // (every 2 s while agents were active in the last minute, else every 8 s: the audit's L10)
  let last = 0, lastN = null;
  setInterval(() => {
    const now = Date.now();
    if (AG.n !== lastN){ lastN = AG.n; last = now; }
    if (now - last < 60000 || document.querySelector('.dlg-back') || !AG.t || now - AG.t >= 8000){ AG.t = now; agentsPoll(); }
  }, 2000);
}
