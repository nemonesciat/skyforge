// ---------- Agent activity (the owner, 4 Dec 2026: "is there a way to actually see what claude code is doing?") ----------
// Every call a coding agent makes, newest first, in words: what it's doing now (with its time running), what each step
// changed, why one failed, and the agent's own sentences (its tell_user calls). The server keeps the log
// (mcpserver._log_start / _log_end, GET /api/agents?log=<version>); Edit › Agent activity, or a click on the agent's
// line in the status bar, opens it.
const ALOG = {v: 0, rows: new Map(), timer: null, tick: null};
const alBox = document.createElement('div');
alBox.className = 'alog';
alBox.innerHTML = '<div class="alog-list"></div>';
panel('agentlog', 'Agent activity', 'person', alBox, [['trash', 'Clear the list (the agent carries on)', () => { ALOG.rows.clear(); alDraw(); }]]);

function alAgo(t){
  const s = Math.max(0, Math.round(Date.now() / 1000 - t));
  return s < 60 ? s + ' s ago' : s < 3600 ? Math.round(s / 60) + ' min ago' : new Date(t * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
}
function alDraw(){
  const list = alBox.querySelector('.alog-list');
  const rows = [...ALOG.rows.values()].sort((a, b) => b.n - a.n);
  if (!rows.length){
    list.innerHTML = '<div class="empty-note">Nothing yet. When a coding agent works in Skyforge, each step it takes shows here as it happens.</div>';
    return;
  }
  list.innerHTML = rows.map(e => {
    if (e.state === 'say') return `<div class="al-row al-say"><div class="al-say-t">${esc(e.what)}</div><div class="al-meta">${esc(e.agent)} · ${alAgo(e.t)}</div></div>`;
    const run = e.state === 'running', bad = e.state === 'failed';
    const mark = run ? '<span class="al-spin"></span>' : bad ? '<span class="al-x">✕</span>' : '<span class="al-ok">✓</span>';
    const secs = run ? Math.round(Date.now() / 1000 - e.t) + ' s…' : (e.secs != null ? e.secs + ' s' : '');
    const wait = run && e.wait ? `<div class="al-text al-wait">${esc(e.wait)}</div>` : '';   // (what it's waiting on: Learn from the game…)
    const said = e.text && !run ? `<div class="al-text ${bad ? 'al-bad' : ''}">${esc(e.text)}</div>` : '';
    return `<div class="al-row ${run ? 'al-run' : ''}">${mark}<div class="al-main"><div><b>${esc(e.title)}</b>${e.what ? ' <span class="al-what">' + esc(e.what) + '</span>' : ''}</div>${said}${wait}<div class="al-meta">${esc(e.agent)} · ${run ? 'working ' + secs : secs + ' · ' + alAgo(e.t)}</div></div></div>`;
  }).join('');
}
async function alPoll(){
  try {
    const r = await get('/api/agents?since=1000000000&log=' + ALOG.v);
    if (r.log && r.log.length){ for (const e of r.log) ALOG.rows.set(e.n, e); alDraw(); }
    if (r.log_v != null) ALOG.v = r.log_v;
  } catch (e) {}
}
function alShown(){ return !!(alBox.isConnected && alBox.offsetParent); }
function agentActivity(){ openPanel('agentlog'); alPoll(); }
{
  // (asked every 1.5 s while the panel shows; the running step's seconds count up between answers)
  setInterval(() => { if (alShown()) alPoll(); }, 1500);
  setInterval(() => { if (alShown() && [...ALOG.rows.values()].some(e => e.state === 'running')) alDraw(); }, 1000);
  alPoll();
  const st = $('st-agent');
  if (st){ st.style.cursor = 'pointer'; st.title = 'What the coding agent is doing: click for Agent activity'; st.onclick = agentActivity; }
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  const at = edit.findIndex(x => x.label === 'Coding agents…');
  edit.splice(at + 1, 0, {label: 'Agent activity', run: agentActivity});
}
