// ---------- a second Object Window (the Creation Kit opens as many as you like: CK parity, 4 Dec 2026) ----------
// Its own kind, filter and sort, so two kinds can stand side by side (drag a record from one into the other's lists,
// compare, place from either). Click opens the record, double-click places it, drag into the view or a list field,
// right-click as the first one's. View › Second Object Window. Kind, filter and sort kept in localStorage.
const OW2 = Object.assign({kind: '', q: '', sort: {col: 'edid', desc: false}}, JSON.parse(localStorage.getItem('skyforge-objwin2') || '{}'));
OW2.data = null; OW2.tree = null;
const ow2Box = document.createElement('div');
ow2Box.className = 'pcontent objwin ow2';
ow2Box.innerHTML = `<div class="filter"><select class="ow2-kind" title="Which kind of record this window lists"></select></div>` +
  `<div class="filter">${icon('search')}<input class="ow2-q" placeholder="Filter by editor ID or name (* = anything)" spellcheck="false"></div>` +
  `<div class="list ow2-list"><div class="empty-note">Choose a kind of record, or type above to search every kind</div></div>`;
const ow2Kind = ow2Box.querySelector('.ow2-kind'), ow2Q = ow2Box.querySelector('.ow2-q'), ow2List = ow2Box.querySelector('.ow2-list');
panel('objwin2', 'Second Object Window', 'cube', ow2Box, [['refresh', 'Read the list again', () => ow2Show().catch(fail)]]);
{
  const st = document.createElement('style');
  st.textContent = `
.ow2{display:flex;flex-direction:column;min-height:0;height:100%}
.ow2 .ow2-kind{flex:1;min-width:0}
.ow2 .ok-t th{cursor:pointer;user-select:none;white-space:nowrap;overflow:hidden;text-overflow:clip}
.ow2 .ok-t th.on{color:var(--accent)}
.ow2 .ok-t td.num{text-align:right;font-variant-numeric:tabular-nums;padding-right:6px}`;
  document.head.appendChild(st);
}
function ow2Keep(){ localStorage.setItem('skyforge-objwin2', JSON.stringify({kind: OW2.kind, q: OW2.q, sort: OW2.sort})); }
async function ow2Kinds(){
  OW2.tree = await get('/api/objects');
  ow2Kind.innerHTML = '<option value="">*All (the filter searches every kind)</option>' + OW2.tree.map(g => {
    const ks = g.kinds.filter(k => k.count);
    return ks.length ? `<optgroup label="${esc(g.group)}">` + ks.map(k => `<option value="${k.type}">${esc(k.label)} (${k.count.toLocaleString()})</option>`).join('') + '</optgroup>' : '';
  }).join('');
  if (OW2.kind && !ow2Kind.querySelector(`option[value="${OW2.kind}"]`)) OW2.kind = '';
  ow2Kind.value = OW2.kind;
}
async function ow2Show(){
  if (!OW2.tree) await ow2Kinds();
  const kind = OW2.kind, q = OW2.q.trim();
  if (!kind){
    if (!q){ OW2.data = null; ow2List.innerHTML = '<div class="empty-note">Choose a kind of record, or type above to search every kind</div>'; return; }
    const d = await get('/api/find?limit=300&q=' + encodeURIComponent(q));
    if (OW2.kind !== kind || OW2.q.trim() !== q) return;
    OW2.data = {all: true, records: d.map(r => ({key: r.key, edid: r.edid, name: r.name, type: r.type})), total: d.length};
  } else {
    const d = await get('/api/records?type=' + kind + '&q=' + encodeURIComponent(OW2.q));
    if (OW2.kind !== kind || OW2.q.trim() !== q) return;
    OW2.data = d;
    // (Count and Users come from indexes made in the background once a load: asked again until they're in)
    clearTimeout(OW2.again);
    if (!d.counts || !d.users){ OW2.tries = (OW2.tries || 0) + 1; if (OW2.tries < 8) OW2.again = setTimeout(() => { if (OW2.kind === kind && OW2.q.trim() === q) ow2Show().catch(() => {}); }, 4000); }
    else OW2.tries = 0;
  }
  ow2Draw();
}
function ow2Draw(){
  const d = OW2.data; if (!d) return;
  const srt = OW2.sort, k = srt.col, dir = srt.desc ? -1 : 1;
  const cols = d.all ? [['edid', 'Editor ID'], ['name', 'Name'], ['type', 'Kind']] :
    OK_COLS.filter(([c]) => c !== 'name' || d.records.some(r => r.name)).map(([c, l, t]) => [c, l, t]);
  if (!cols.some(([c]) => c === k)) srt.col = 'edid';
  const val = r => srt.col === 'id' ? (r.key.split(':')[1] || '') : srt.col === 'count' || srt.col === 'users' ? (r[srt.col] ?? -1) : (r[srt.col] || '').toLowerCase();
  const rows = d.records.slice();
  if (srt.col !== 'edid' || srt.desc) rows.sort((a, b) => (val(a) < val(b) ? -dir : val(a) > val(b) ? dir : 0));
  const num = (r, c) => r[c] === undefined ? '<span class="mutedv" title="Still counting (a few seconds after loading)">…</span>' : r[c] ? r[c].toLocaleString() : '<span class="mutedv">0</span>';
  const cell = (r, c) => c === 'count' || c === 'users' ? `<td class="num">${num(r, c)}</td>` :
    c === 'id' ? `<td class="mono" title="${esc(r.plugin || '')}">${esc(r.key.split(':')[1] || 'new')}</td>` :
    c === 'type' ? `<td title="${esc(r.type)} · ${esc(r.key)}">${esc(otLabel(r.type).name)}</td>` : `<td title="${esc(r[c] || '')}">${esc(r[c] || '')}</td>`;
  const widths = {edid: '', name: '', count: '50px', users: '46px', id: '58px', type: '86px'};
  ow2List.innerHTML = '<table class="ok-t"><colgroup>' + cols.map(([c]) => `<col${widths[c] ? ` style="width:${widths[c]}"` : ''}>`).join('') + '</colgroup><tr>' +
    cols.map(([c, l, t]) => `<th data-ok="${c}" class="${srt.col === c ? 'on' : ''}" title="${esc(t || l)}: click to sort">${l}${srt.col === c ? (srt.desc ? ' ↓' : ' ↑') : ''}</th>`).join('') + '</tr>' +
    rows.map(r => `<tr class="row" draggable="true" data-key="${esc(r.key)}" data-type="${esc(r.type || OW2.kind)}" data-name="${esc(r.name || '')}">` + cols.map(([c]) => cell(r, c)).join('') + '</tr>').join('') + '</table>' +
    (!rows.length ? '<div class="empty-note">Nothing matches</div>' :
      d.total > d.records.length ? `<div class="empty-note">${d.records.length} of ${d.total.toLocaleString()}: filter to find the rest</div>` :
      d.all && rows.length >= 300 ? '<div class="empty-note">The first 300: type more to narrow it</div>' : '');
  for (const th of ow2List.querySelectorAll('th[data-ok]')) th.onclick = () => {
    const c = th.dataset.ok; OW2.sort = {col: c, desc: srt.col === c ? !srt.desc : (c === 'count' || c === 'users')}; ow2Keep(); ow2Draw();
  };
  for (const tr of ow2List.querySelectorAll('tr.row')){
    const stay = () => { if (typeof FR_DOWN !== 'undefined') FR_DOWN = {el: ow2Box, t: performance.now(), pan: 'objwin2'}; };
    tr.onclick = () => { mark(ow2List, tr); stay(); showRecord(tr.dataset.key); };
    tr.ondblclick = () => startPlace(tr.dataset.key);
    tr.ondragstart = e => { e.dataTransfer.setData('text/x-folab', tr.dataset.key); e.dataTransfer.effectAllowed = 'copy'; };
    tr.oncontextmenu = e => {
      e.preventDefault(); mark(ow2List, tr);
      const was = S.kind; S.kind = tr.dataset.type;          // (the right-click offers what this row's kind has)
      try { cmShow(e, recordEntries(tr.dataset.key, tr.cells[0].textContent)); } finally { S.kind = was; }
    };
  }
}
(() => {
  ow2Q.value = OW2.q;
  ow2Kind.onchange = () => { OW2.kind = ow2Kind.value; ow2Keep(); ow2Show().catch(fail); };
  let t;
  ow2Q.oninput = () => { OW2.q = ow2Q.value; ow2Keep(); clearTimeout(t); t = setTimeout(() => ow2Show().catch(fail), 220); };
  if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('objwin2')) && !DOCK.layout.float.objwin2 &&
      !DOCK.layout.closed.includes('objwin2')) DOCK.layout.closed.push('objwin2');
  const open = () => { openPanel('objwin2'); ow2Show().catch(fail); };
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'Second Object Window', run: open});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Second Object Window', icon: 'cube', group: 'View', run: open});
    return E;
  };
  // (a new load: the kinds and the list read again, if it's showing)
  const _after = afterLoad;
  afterLoad = async (...a) => { const r = await _after(...a); OW2.tree = null; if (ow2Box.isConnected && ow2Box.offsetParent) ow2Show().catch(() => {}); return r; };
  // (filled the first time it's shown: docks are laid out after the scripts run, and a tab behind another isn't seen)
  new IntersectionObserver(es => { if (es.some(e => e.isIntersecting) && !OW2.data && S.state && S.state.loaded) ow2Show().catch(() => {}); }).observe(ow2Box);
})();
