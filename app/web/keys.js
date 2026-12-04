// ---------- Edit › Keys… (the Creation Kit's editable Render Window hotkeys; CK parity, 4 Dec 2026) ----------
// Any menu command can be given a key of one's own: the menus and the F1 sheet show it, and pressing it runs the
// command (its own key still works too). A key another command or the F1 sheet already uses is refused, so one press
// never does two things. Kept in localStorage ('skyforge-keys': {label: key}); × puts a command's own key back.
const KEYS = {map: {}, own: new Map()};
try { KEYS.map = JSON.parse(localStorage.getItem('skyforge-keys') || '{}') || {}; } catch (e){ KEYS.map = {}; }

function keysWalk(fn){
  const walk = list => { for (const e of list || []){ if (!e || typeof e !== 'object') continue; if (typeof e.label === 'string' && e.run) fn(e); walk(e.items); if (Array.isArray(e.sub)) walk(e.sub); } };
  for (const [, list] of MENUS) walk(list);
}
function keyOf(e){
  const k = e.key || '';
  if (['Control', 'Shift', 'Alt', 'Meta', 'AltGraph', 'CapsLock', 'Tab'].includes(k)) return null;
  let name = k.length === 1 ? k.toUpperCase() : k;
  if (/^Digit\d$/.test(e.code) && (e.shiftKey || e.altKey)) name = e.code.slice(5);
  if (/^Key[A-Z]$/.test(e.code)) name = e.code.slice(3);
  if (name === ' ') name = 'Space';
  if (name.startsWith('Arrow')) name = name.slice(5) === 'Left' ? '←' : name.slice(5) === 'Right' ? '→' : name.slice(5) === 'Up' ? '↑' : '↓';
  return (e.ctrlKey || e.metaKey ? 'Ctrl+' : '') + (e.altKey ? 'Alt+' : '') + (e.shiftKey ? 'Shift+' : '') + name;
}
// (the keys in use: every menu entry's, and the F1 sheet's own lines)
function keysTaken(){
  const used = new Map();
  keysWalk(e => { if (e.key) used.set(String(e.key).toUpperCase(), e.label); });
  if (typeof KEY_SHEET !== 'undefined') for (const [, rows] of KEY_SHEET) for (const [k, what] of rows)
    for (const one of String(k).split(/\s*\/\s*|,\s*/)) if (one && !used.has(one.toUpperCase())) used.set(one.toUpperCase(), what);
  return used;
}
function keysApply(){
  keysWalk(e => {
    if (!KEYS.own.has(e)) KEYS.own.set(e, e.key || '');
    e.key = KEYS.map[e.label] || KEYS.own.get(e) || undefined;
  });
}
function keysSave(){ localStorage.setItem('skyforge-keys', JSON.stringify(KEYS.map)); }

async function keysDialog(){
  keysApply();
  const rows = [];
  keysWalk(e => { if (!rows.some(r => r.label === e.label)) rows.push(e); });
  rows.sort((a, b) => a.label.localeCompare(b.label));
  const box = document.createElement('div');
  box.innerHTML = `<div class="filter">${icon('search')}<input class="dlg-in ky-q" placeholder="Find a command" spellcheck="false"></div>` +
    `<div class="list ky-list" style="max-height:52vh"></div><p class="note ky-note">Click a command, then press its new key (Esc: never mind).</p>`;
  const list = box.querySelector('.ky-list'), note = box.querySelector('.ky-note'), q = box.querySelector('.ky-q');
  let waiting = null;
  const draw = () => {
    const f = q.value.toLowerCase();
    list.innerHTML = rows.filter(e => !f || e.label.toLowerCase().includes(f)).map(e => {
      const mine = KEYS.map[e.label], own = KEYS.own.get(e);
      return `<div class="ky-r${waiting === e ? ' on' : ''}" data-l="${esc(e.label)}"><span>${esc(e.label)}</span>` +
        `<kbd title="${mine ? 'Yours' + (own ? ' (its own: ' + esc(own) + ')' : '') : 'Its own'}">${esc(waiting === e ? 'Press a key…' : (mine || own || '·'))}</kbd>` +
        (mine ? `<button class="ib ky-x" title="Back to its own key${own ? ' (' + esc(own) + ')' : ''}">${icon('x')}</button>` : '<span></span>') + `</div>`;
    }).join('');
  };
  list.onclick = ev => {
    const r = ev.target.closest('.ky-r'); if (!r) return;
    const e = rows.find(x => x.label === r.dataset.l);
    if (ev.target.closest('.ky-x')){ delete KEYS.map[e.label]; keysSave(); keysApply(); note.textContent = e.label + ': its own key again'; return draw(); }
    waiting = e; note.textContent = 'Press the new key for ' + e.label + ' (Esc: never mind)'; draw();
  };
  const grab = ev => {
    if (!waiting) return;
    ev.preventDefault(); ev.stopPropagation(); ev.stopImmediatePropagation();
    if (ev.key === 'Escape'){ waiting = null; note.textContent = 'Click a command, then press its new key (Esc: never mind).'; return draw(); }
    const k = keyOf(ev); if (!k) return;
    const taken = keysTaken().get(k.toUpperCase());
    if (taken && taken !== waiting.label){ note.textContent = k + ' is already ' + taken + ': choose another'; return; }
    KEYS.map[waiting.label] = k; keysSave(); keysApply();
    note.textContent = waiting.label + ': ' + k; waiting = null; draw();
  };
  addEventListener('keydown', grab, true);
  q.oninput = draw;
  draw();
  try { await dialog({title: 'Keys', width: 520, body: box, buttons: [['Close', true, true]]}); }
  finally { removeEventListener('keydown', grab, true); }
}

(() => {
  const st = document.createElement('style');
  st.textContent = `.ky-r{display:grid;grid-template-columns:1fr auto 24px;gap:8px;align-items:center;padding:3px 8px;border-bottom:1px solid var(--line);cursor:pointer}
.ky-r:hover{background:var(--hover)}.ky-r.on{background:var(--accent-dim)}.ky-r kbd{min-width:40px;text-align:center}`;
  document.head.appendChild(st);
  const edit = (MENUS.find(m => m[0] === 'Edit') || [])[1];
  if (edit) edit.push({label: 'Keys…', run: () => keysDialog().catch(fail)});
  // (menus are laid out again on load: the keys of one's own laid over after)
  addEventListener('load', () => setTimeout(keysApply, 0));
  keysApply();
  addEventListener('keydown', ev => {
    if (!Object.keys(KEYS.map).length || typing(ev) || document.querySelector('.dlg-back') || (typeof CM !== 'undefined' && CM.el)) return;
    const k = keyOf(ev); if (!k) return;
    const label = Object.keys(KEYS.map).find(l => KEYS.map[l].toUpperCase() === k.toUpperCase());
    if (!label) return;
    let hit = null; keysWalk(e => { if (!hit && e.label === label) hit = e; });
    if (!hit || (hit.off && hit.off())) return;
    ev.preventDefault(); ev.stopPropagation();
    try { const p = hit.run(); if (p && p.catch) p.catch(fail); } catch (err){ fail(err); }
  }, true);
})();
