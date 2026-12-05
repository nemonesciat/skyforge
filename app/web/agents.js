// ---------- Coding agents (server: mcpserver.py at /mcp): Edit › Coding agents…, and the window following them ----------
// Off until switched on here. The address carries a key; Connect Claude Code puts it in Claude Code's settings in one
// click; agents that start a command use the stdio line. What an agent does is one Undo a step, marked 🤖 with its
// name; this window goes to the place it works in and selects what it placed or moved, with a line saying what it did.
const AG = {n: null, busy: null};

async function agentsDialog(){
  let st = await get('/api/mcp');
  const box = document.createElement('div');
  box.className = 'ag';
  const draw = () => {
    const cc = st.claude || {};
    box.innerHTML = `<label class="ag-on"><input type="checkbox" id="ag-on" ${st.on ? 'checked' : ''}> Let coding agents connect</label>` +
      (st.on ? `<div class="ag-lab">Address (for agents that connect by address)</div>` +
        `<div class="ag-row"><input readonly id="ag-addr" value="${esc(st.address)}"><button id="ag-copy">Copy</button><button id="ag-key" title="A new key: the old address stops working">New key</button></div>` +
        `<div class="ag-lab">Command (for agents that start a program)</div>` +
        `<div class="ag-row"><input readonly id="ag-cmd" value="${esc(st.stdio)}"><button id="ag-copy2">Copy</button></div>` +
        `<div class="ag-row"><button id="ag-cc" ${cc.here ? '' : 'disabled'}>${cc.connected === 'yes' ? 'Claude Code is connected' : cc.connected === 'old' ? 'Update Claude Code' : 'Connect Claude Code'}</button>` +
        `<span class="ag-seen">${cc.here ? (cc.connected === 'old' ? 'Claude Code has an earlier address' : '') : 'Claude Code isn\'t on this PC'}</span></div>` +
        (st.clients.length ? `<div class="ag-lab">Seen</div>` + st.clients.map(c => `<div class="ag-seen"><b>${esc(c.name)}</b> · ${c.calls} calls · ${c.last}s ago${c.last_tool ? ' · ' + esc(c.last_tool) : ''}</div>`).join('') : '')
        : '') +
      `<p class="note">Agents work in your unsaved edits, each step one Undo marked 🤖; you Save. They never start the game or use your screen.</p>`;
    box.querySelector('#ag-on').onchange = async e => { st = await post('/api/mcp', {on: e.target.checked}); draw(); };
    if (!st.on) return;
    box.querySelector('#ag-copy').onclick = () => copyText(st.address, 'the address');
    box.querySelector('#ag-copy2').onclick = () => copyText(st.stdio, 'the command');
    box.querySelector('#ag-key').onclick = async () => {
      if (!(await ask('A new key?', 'Agents using the old address stop working until they get the new one.', 'New key'))) return;
      st = await post('/api/mcp/newkey', {}); draw();
    };
    box.querySelector('#ag-cc').onclick = async () => {
      const r = await busy('Connecting Claude Code', () => post('/api/mcp/claude', {}));
      if (r.error) return fail(r.error);
      st = r; draw(); toast('Claude Code can use Skyforge now: start a new Claude Code session', 'ok', 6000);
    };
  };
  draw();
  await dialog({title: 'Coding agents', body: box, width: 600, buttons: [['Done', true, true]]});
}

// the window follows what agents do
async function agentsPoll(){
  try {
    const r = await get('/api/agents?since=' + (AG.n === null ? 1e9 : AG.n));
    if (AG.n === null){ AG.n = r.n; return; }            // (what happened before this page opened isn't replayed)
    AG.n = r.n;
    $('st-agent').textContent = r.busy ? '🤖 ' + r.busy.agent + ': ' + r.busy.title + '…' : '';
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
