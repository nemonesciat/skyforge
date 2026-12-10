// ---------- Coding agents (server: mcpserver.py at /mcp): Edit › Coding agents…, and the window following them ----------
// Off until switched on here. The address carries a key; Connect Claude Code puts it in Claude Code's settings in one
// click; agents that start a command use the stdio line. What an agent does is one Undo a step, marked 🤖 with its
// name; this window goes to the place it works in and selects what it placed or moved, with a line saying what it did.
const AG = {n: null, busy: null};

// The dialog says only what's true (the owner, 4 Dec 2026: it said "Claude Code is connected" on a button while no
// Claude Code session had the tools): whether Claude Code is SET UP to reach this Skyforge, and which agents are
// actually talking to it now with how many of its tools. Address, command and key are folded away under Other agents.
function agAgo(s){ return s < 5 ? 'just now' : s < 90 ? s + ' s ago' : s < 5400 ? Math.round(s / 60) + ' min ago' : Math.round(s / 3600) + ' h ago'; }

async function agentsDialog(){
  let st = await get('/api/mcp');
  const box = document.createElement('div');
  box.className = 'ag';
  let open = false;                                   // (Other agents unfolded: kept across redraws)
  // (a model on this PC first: Agent chat needs no switch here (the owner, 9 Dec 2026: "it should be obvious how to
  // connect it"); its state asked once, in the background)
  let chat = null;
  get('/api/chat/models').then(r => { chat = r; draw(); }).catch(() => {});
  const chatRow = () => {
    if (!chat) return `<div class="ag-state"><span class="ag-dot off"></span><div><b>Looking for Ollama…</b></div><button id="ag-chat" class="ag-act">Open Agent chat</button></div>`;
    const tools = (chat.models || []).filter(m => m.tools), model = (chat.settings || {}).model;
    const [dot, head, sub] = !chat.found ? ['off', "Ollama isn't running", 'Agent chat talks to a model on this PC through Ollama (free, ollama.com). Start it, then open Agent chat.']
      : !tools.length ? ['warn', 'Ollama has no model that can use tools', 'Open Agent chat: it downloads one for you.']
      : ['ok', 'Ready: ' + esc(model || tools[0].name), 'Agent chat (Alt+A) talks to it directly: nothing to set up, no other program. The tick below isn’t needed for it.'];
    return `<div class="ag-state"><span class="ag-dot ${dot}"></span><div><b>${head}</b><div class="ag-sub">${sub}</div></div><button id="ag-chat" class="ag-act ${chat.found && tools.length ? 'primary' : ''}">Open Agent chat</button></div>`;
  };
  // (one list of the agent programs found on this PC, each one button (the owner, 10 Dec 2026: "maybe there should be
  // a universal solution to connecting agents with a click?"): agentlinks.py's table says where each keeps its servers)
  const AG_STATE = {yes: ['ok', 'Connected'], old: ['warn', 'Set up for another Skyforge copy or an older one'],
                    no: ['off', 'Not connected'], unreadable: ['warn', "Its settings file couldn't be read"]};
  const agentRow = a => {
    const [dot, word] = AG_STATE[a.state] || AG_STATE.no;
    const btn = a.state === 'yes' ? `<button class="ag-act" data-ag="${esc(a.id)}" data-do="disconnect">Disconnect</button>`
      : a.state === 'unreadable' ? ''
      : `<button class="ag-act primary" data-ag="${esc(a.id)}" data-do="connect">${a.state === 'old' ? 'Connect again' : 'Connect'}</button>`;
    return `<div class="ag-state" title="${esc(a.file || '')}"><span class="ag-dot ${dot}"></span><div><b>${esc(a.name)}</b><div class="ag-sub">${word}</div></div>${btn}</div>`;
  };
  let snip = 'json';
  const draw = () => {
    const n = st.tools || 0;
    const found = st.agents || [];
    const agents = found.length ? found.map(agentRow).join('')
      : `<div class="ag-sub">No agent program found on this PC. One not listed: Other agent, below.</div>`;
    const sn = st.snippets || {};
    const rows = (st.clients || []).map(c => {
      const tools = c.tools == null ? `<span class="ag-warn">its tool list is from before Skyforge started: if a tool is missing, start a new session</span>`
        : c.tools < n ? `<span class="ag-warn">has an older list (${c.tools} of ${n} tools): start a new session</span>`
        : `<span class="ag-good">all ${n} tools</span>`;
      const did = c.last_title ? esc(c.last_title) + ', ' : '';
      return `<div class="ag-agent"><span class="ag-dot ${c.tools != null && c.tools >= n ? 'ok' : 'warn'}"></span><div><b>${esc(c.name)}</b> · ${tools}<div class="ag-sub">${c.calls ? did + c.calls + (c.calls === 1 ? ' call' : ' calls') + ' · ' : ''}last heard ${agAgo(c.last)}</div></div></div>`;
    }).join('');
    box.innerHTML = `<div class="ag-h" style="margin-top:0">A model on this PC (Ollama)</div>${chatRow()}` +
      `<div class="ag-h">Coding agents (other programs)</div>` +
      `<label class="ag-on"><input type="checkbox" id="ag-on" ${st.on ? 'checked' : ''}> Let coding agents connect</label>` +
      (!st.on ? `<div class="ag-sub">Off: no agent can reach Skyforge.</div>` :
        `<div class="ag-h">Agents on this PC</div>${agents}` +
        `<div class="ag-sub">Connect gives a program Skyforge's ${n} tools (its settings kept, the old file backed up); start a new session in it after.</div>` +
        `<div class="ag-h">Agents talking to Skyforge</div>` +
        (rows || `<div class="ag-sub">None since Skyforge started. An agent shows here the moment it connects.</div>`) +
        `<details class="ag-more" ${open ? 'open' : ''}><summary>Other agent</summary>` +
        `<div class="ag-lab">Command (agents that start a program)</div>` +
        `<div class="ag-row"><input readonly id="ag-cmd" value="${esc(st.stdio)}"><button id="ag-copy2">Copy</button></div>` +
        `<div class="ag-lab">Settings lines <select id="ag-fmt">${[['json', 'JSON (mcpServers)'], ['yaml', 'YAML'], ['toml', 'TOML']].map(([k, l]) => `<option value="${k}" ${k === snip ? 'selected' : ''}>${l}</option>`).join('')}</select></div>` +
        `<div class="ag-row"><textarea readonly id="ag-snip" rows="5">${esc(sn[snip] || '')}</textarea><button id="ag-copy3">Copy</button></div>` +
        `<div class="ag-lab">Address (agents that connect by address)</div>` +
        `<div class="ag-row"><input readonly id="ag-addr" value="${esc(st.address)}"><button id="ag-copy">Copy</button><button id="ag-key" title="A new key: the old address stops working">New key</button></div></details>`) +
      `<p class="note">Agents work in your unsaved edits, one Undo a step, marked 🤖. They never save, start the game or use your screen.</p>`;
    box.querySelector('#ag-chat').onclick = () => { box.closest('.dlg-back')?.querySelector('.dlg-f button')?.click(); agentChat(); };
    box.querySelector('#ag-on').onchange = async e => { st = await post('/api/mcp', {on: e.target.checked}); draw(); };
    if (!st.on) return;
    const more = box.querySelector('.ag-more');
    more.ontoggle = () => { open = more.open; };
    box.querySelector('#ag-copy').onclick = () => copyText(st.address, 'the address');
    box.querySelector('#ag-copy2').onclick = () => copyText(st.stdio, 'the command');
    box.querySelector('#ag-key').onclick = async () => {
      if (!(await ask('A new key?', 'Agents using the old address stop working until they get the new one.', 'New key'))) return;
      st = await post('/api/mcp/newkey', {}); draw();
    };
    box.querySelector('#ag-copy3').onclick = () => copyText(sn[snip] || '', 'the lines');
    box.querySelector('#ag-fmt').onchange = e => { snip = e.target.value; draw(); };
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
    if (box.contains(document.activeElement) && /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName) && document.activeElement.type !== 'checkbox') return;
    try { const r = await get('/api/mcp'); if (JSON.stringify(r) !== JSON.stringify(st)){ st = r; draw(); } } catch (e) {}
  }, 3000);
  try { await dialog({title: 'Coding agents', body: box, width: 600, buttons: [['Done', true, true]]}); }
  finally { clearInterval(tick); }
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
