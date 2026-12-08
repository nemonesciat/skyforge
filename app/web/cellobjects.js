// The Cell View's list of the open cell's objects, as the Creation Kit's Cell View has it beside its cell list (the CK
// audit, 2 Dec 2026: its main way of finding things in a cell). A filter, columns that sort by a click on their
// header, click selects (Ctrl / Shift add), double-click brings the camera to it, right-click is the Render Window's
// menu for it. Hidden ones show in light blue, deleted ones struck through. Outside: the cell under the camera.
const CO = {sort: 'base', desc: false, q: '', last: null, vis: localStorage.getItem('skyforge-co-vis') === '1', selOnly: localStorage.getItem('skyforge-co-sel') === '1', selSig: ''};
const CO_COLS = [['base', 'Editor ID'], ['name', 'Name'], ['type', 'Kind'], ['id', 'Form ID']];

(() => {
  const host = $('p-cellview');
  host.insertAdjacentHTML('beforeend', `<div class="co-head"><b>In this cell</b><em id="co-n"></em>` +
    `<label class="co-opt" title="Only what the Render Window draws now (not hidden, not markers left out, not deleted), as CKPE's Cell View has it"><input type="checkbox" id="co-vis"> Visible only</label>` +
    `<label class="co-opt" title="Only what's selected in the Render Window"><input type="checkbox" id="co-sel"> Selected only</label>` +
    `<div class="filter co-filter">${icon('search')}<input id="co-q" placeholder="Filter: editor ID, name, kind" spellcheck="false"></div></div>` +
    `<div class="list co-list" id="co-list"><div class="empty-note">Open a cell: its objects are listed here</div></div>`);
  $('co-q').oninput = () => { CO.q = $('co-q').value.toLowerCase(); coDraw(); };
  $('co-vis').checked = CO.vis; $('co-sel').checked = CO.selOnly;
  $('co-vis').onchange = e => { CO.vis = e.target.checked; localStorage.setItem('skyforge-co-vis', CO.vis ? '1' : '0'); coDraw(); };
  $('co-sel').onchange = e => { CO.selOnly = e.target.checked; localStorage.setItem('skyforge-co-sel', CO.selOnly ? '1' : '0'); coDraw(); };
  // (Selected only follows the selection as it changes)
  setInterval(() => {
    if (!CO.selOnly) return;
    const sig = (W.sel || []).map(g => g.userData.thing && g.userData.thing.key).join('|');
    if (sig !== CO.selSig){ CO.selSig = sig; coDraw(); }
  }, 400);
  // (the owner, 2 Dec 2026: "no way to adjust the lists": a divider between the cell list and the objects list, dragged,
  // remembered; a click on "In this cell" folds the objects list away and back)
  const head = host.querySelector('.co-head');
  head.insertAdjacentHTML('beforebegin', '<div class="hsplit co-split" title="Drag: more room for one list or the other"></div>');
  const split = host.querySelector('.co-split'), cells = $('cell-list'), objs = $('co-list');
  const apply = () => {
    const share = Math.max(0.1, Math.min(0.9, +(localStorage.getItem('skyforge-co-share') || 0.5)));
    const folded = localStorage.getItem('skyforge-co-folded') === '1';
    cells.style.flex = folded ? '1 1 0' : `${1 - share} 1 0`;
    objs.style.flex = `${share} 1 0`;
    objs.style.display = folded ? 'none' : '';
    host.querySelector('.co-filter').style.display = folded ? 'none' : '';
    head.classList.toggle('folded', folded);
    split.style.display = folded ? 'none' : '';
  };
  split.addEventListener('pointerdown', e => {
    e.preventDefault();
    const top = cells.getBoundingClientRect().top, bottom = objs.getBoundingClientRect().bottom;
    const mv = ev => localStorage.setItem('skyforge-co-share', String(Math.max(0.1, Math.min(0.9, (bottom - ev.clientY) / Math.max(1, bottom - top))))) || apply();
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  });
  head.querySelector('b').title = 'Fold the objects list away, or back';
  head.querySelector('b').onclick = () => { localStorage.setItem('skyforge-co-folded', localStorage.getItem('skyforge-co-folded') === '1' ? '0' : '1'); apply(); };
  apply();
  const css = document.createElement('style');
  css.textContent = `#p-cellview{display:flex;flex-direction:column}
  .co-head{display:flex;align-items:center;gap:6px;padding:6px 8px 0;flex-wrap:wrap}
  .co-head b{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--gold);cursor:pointer}
  .co-head b::before{content:'▾ ';color:var(--muted)}
  .co-head.folded b::before{content:'▸ '}
  .co-split{flex:none;cursor:ns-resize}
  .co-head em{font-style:normal;color:var(--muted);font-size:11.5px}
  .co-opt{display:inline-flex;gap:4px;align-items:center;font-size:11.5px;color:var(--muted);cursor:pointer;margin-left:auto}
  .co-opt + .co-opt{margin-left:6px}
  .co-filter{flex:1 0 100%;padding:5px 0 6px;border-bottom:0}
  #co-list th{cursor:pointer;user-select:none}
  #co-list th.on{color:var(--accent)}
  #co-list tr.hid td{color:#7fb3e6}
  #co-list tr.off td{opacity:.55}
  #co-list tr.del td{text-decoration:line-through;color:var(--muted)}`;
  document.head.appendChild(css);
})();

function coThings(){
  const cell = S.openCell;
  if (!cell || !W.byKey) return [];
  const out = [];
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (!t || (t.cell && t.cell !== cell)) continue;
    out.push({key: t.key, base: t.base || '', name: t.name || '', type: (typeof otLabel === 'function' && otLabel(t.type).name) || t.type || '',
              id: t.key.startsWith('+') ? 'new' : t.key.split(':')[1] || t.key, hid: W.hidden && W.hidden.has(t.key), del: t.state === 'removed',
              off: !g.visible && !(W.hidden && W.hidden.has(t.key)), marker: !!t.marker});
  }
  return out;
}
function coDraw(){
  const box = $('co-list'); if (!box) return;
  let rows = coThings();
  const total = rows.length;
  if (CO.q) rows = rows.filter(r => (r.base + ' ' + r.name + ' ' + r.type + ' ' + r.id).toLowerCase().includes(CO.q));
  if (CO.vis) rows = rows.filter(r => !r.off && !r.hid && !r.del);
  if (CO.selOnly){ const on = new Set((W.sel || []).map(g => g.userData.thing && g.userData.thing.key)); rows = rows.filter(r => on.has(r.key)); }
  const k = CO.sort, d = CO.desc ? -1 : 1;
  rows.sort((a, b) => (a[k] < b[k] ? -d : a[k] > b[k] ? d : 0) || (a.key < b.key ? -1 : 1));
  $('co-n').textContent = S.openCell ? (CO.q || CO.vis || CO.selOnly ? rows.length + ' of ' + total : total.toLocaleString()) : '';
  if (!S.openCell){ box.innerHTML = '<div class="empty-note">Open a cell: its objects are listed here</div>'; return; }
  const sel = new Set((W.sel || []).map(g => g.userData.thing.key));
  const shown = rows.slice(0, 3000);
  box.innerHTML = '<table><colgroup><col style="width:38%"><col><col style="width:22%"><col style="width:62px"></colgroup><tr>' +
    CO_COLS.map(([c, l]) => `<th data-sort="${c}" class="${CO.sort === c ? 'on' : ''}" title="Sort by ${l.toLowerCase()} (again: the other way)">${l}${CO.sort === c ? (CO.desc ? ' ↓' : ' ↑') : ''}</th>`).join('') + '</tr>' +
    shown.map(r => `<tr class="row${sel.has(r.key) ? ' on' : ''}${r.hid ? ' hid' : ''}${r.del ? ' del' : ''}${r.off ? ' off' : ''}" data-key="${esc(r.key)}"${r.off ? ` title="Not shown in the Render Window: ${r.marker ? 'markers are hidden (M shows them)' : 'View › Show'}"` : ''}>` +
      `<td title="${esc(r.base)}">${esc(r.base)}</td><td title="${esc(r.name)}">${esc(r.name)}</td><td title="${esc(r.type)}">${esc(r.type)}</td><td class="mono" title="${esc(r.key)}">${esc(r.id)}</td></tr>`).join('') + '</table>' +
    (rows.length > shown.length ? `<div class="empty-note">The first ${shown.length.toLocaleString()} of ${rows.length.toLocaleString()}: filter to find the rest</div>` : '') +
    (!rows.length ? '<div class="empty-note">Nothing here matches</div>' : '');
  for (const th of box.querySelectorAll('th[data-sort]')) th.onclick = () => { CO.desc = CO.sort === th.dataset.sort ? !CO.desc : false; CO.sort = th.dataset.sort; coDraw(); };
  for (const tr of box.querySelectorAll('tr.row')){
    const key = tr.dataset.key;
    tr.onclick = e => {
      let keys = [key];
      if (e.ctrlKey || e.metaKey){ const now = new Set(W.sel.map(g => g.userData.thing.key)); now.has(key) ? now.delete(key) : now.add(key); keys = [...now]; }
      else if (e.shiftKey && CO.last){
        const order = [...box.querySelectorAll('tr.row')].map(x => x.dataset.key), a = order.indexOf(CO.last), b = order.indexOf(key);
        if (a >= 0 && b >= 0) keys = order.slice(Math.min(a, b), Math.max(a, b) + 1);
      }
      CO.last = key;
      const g0 = W.byKey.get(key);
      if (keys.length === 1 && g0 && !g0.visible){
        const t0 = g0.userData.thing;
        toast(W.hidden.has(key) ? 'It’s hidden: Shift+H shows hidden things' : t0.marker ? 'It’s a marker: markers are hidden (M shows them)' : 'It isn’t shown in the Render Window (View › Show)');
        if (typeof showRecord === 'function') showRecord(key, t0);
        return;
      }
      if (keys.length === 1 && typeof selectOnly === 'function') selectOnly(keys); else select(keys);
      if (keys.length === 1){ const g = W.byKey.get(key); if (g && typeof showRecord === 'function') showRecord(key, g.userData.thing); }
    };
    tr.ondblclick = () => { if (typeof selectOnly === 'function') selectOnly([key]); else select([key]); focusSel(); };
    tr.oncontextmenu = e => { e.preventDefault(); if (!W.sel.some(g => g.userData.thing.key === key)) select([key]); cmShow(e, viewEntries(key, null)); };
  }
}
// kept in step with the Render Window: a cell opened or redrawn, the selection changed, things hidden or shown
(() => {
  let t = 0;
  const soon = () => { clearTimeout(t); t = setTimeout(coDraw, 120); };
  const wrap = name => {
    const f = window[name]; if (typeof f !== 'function') return;
    window[name] = function(){ const r = f.apply(this, arguments); Promise.resolve(r).then(soon, soon); return r; };
  };
  for (const n of ['openCellView', 'refresh', 'hideKeys', 'showHidden', 'restyle']) wrap(n);
  // (the selection: just the rows' marks, not a whole redraw)
  const _sel = select;
  select = function(keys){
    const r = _sel.apply(this, arguments);
    const box = $('co-list');
    if (box){ const on = new Set((W.sel || []).map(g => g.userData.thing.key)); for (const tr of box.querySelectorAll('tr.row')) tr.classList.toggle('on', on.has(tr.dataset.key)); }
    return r;
  };
  // outside, the cell under the camera changes as you fly, and its things stream in after it's set (the audit's M2:
  // the list stayed at 0 outside because only the cell was watched): drawn again when either changes
  let lastCell = null;
  setInterval(() => {
    const stamp = S.openCell + '|' + (W.byKey ? W.byKey.size : 0);
    if (stamp !== lastCell){ lastCell = stamp; coDraw(); }
  }, 1000);
})();
