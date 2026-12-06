// ---------- Skyforge's interface kit: icons, toasts, dialogs, busy marks ----------
// (an element of a closed panel isn't in the page (dock.js takes it out) but still exists: found there too, so code
// that fills a closed panel works quietly; "is it in the page" (isConnected) still says whether it's open. The page
// walk, 4 Dec 2026: with the Object Window closed every Escape threw)
const $ = id => document.getElementById(id) || (typeof DOCK !== 'undefined' && DOCK.panels ?
  Object.values(DOCK.panels).reduce((hit, p) => hit || (p.el && !p.el.isConnected && p.el.querySelector('#' + CSS.escape(id))), null) : null);
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
// Line icons drawn in the theme's colour (stroke: currentColor), so every theme recolours them; no emoji.
const ICONS = {
  file: 'M6 3h8l4 4v14H6z M14 3v4h4',
  folder: 'M3 6h6l2 2h10v11H3z',
  save: 'M5 3h12l2 2v16H5z M8 3v5h8V3 M8 21v-7h8v7',
  undo: 'M9 7L4 12l5 5 M4 12h11a5 5 0 0 1 0 10h-3',
  redo: 'M15 7l5 5-5 5 M20 12H9a5 5 0 0 0 0 10h3',
  move: 'M12 3v18 M3 12h18 M12 3l-3 3 M12 3l3 3 M12 21l-3-3 M12 21l3-3 M3 12l3-3 M3 12l3 3 M21 12l-3-3 M21 12l-3 3',
  rotate: 'M20 12a8 8 0 1 1-2.3-5.7 M20 4v5h-5',
  scale: 'M4 20V10h10v10z M10 4h10v10 M14 10l6-6 M16 4h4v4',
  grid: 'M4 4h16v16H4z M4 9.3h16 M4 14.6h16 M9.3 4v16 M14.6 4v16',
  list: 'M9 6h11 M9 12h11 M9 18h11 M4.5 6h.01 M4.5 12h.01 M4.5 18h.01',
  angle: 'M4 20h16 M4 20L16 6 M10 20a6 6 0 0 0-1.8-4.3',
  ground: 'M12 3v10 M8 9l4 4 4-4 M3 17h18 M5 21h14',
  marker: 'M12 21s-6-6-6-11a6 6 0 0 1 12 0c0 5-6 11-6 11z M12 10h.01',
  bulb: 'M9 18h6 M10 21h4 M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z',
  ghost: 'M6 20V10a6 6 0 0 1 12 0v10l-2-2-2 2-2-2-2 2-2-2z M10 10h.01 M14 10h.01',
  full: 'M4 9V4h5 M20 9V4h-5 M4 15v5h5 M20 15v5h-5',
  search: 'M10.5 17a6.5 6.5 0 1 1 0-13 6.5 6.5 0 0 1 0 13z M15.5 15.5L21 21',
  star: 'M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z',
  copy: 'M8 8h12v12H8z M4 16V4h12',
  paste: 'M8 4h8v3H8z M6 5H4v16h16V5h-2 M8 12h8 M8 16h5',
  trash: 'M4 7h16 M9 7V4h6v3 M6 7l1 14h10l1-14 M10 11v6 M14 11v6',
  dup: 'M8 8h12v12H8z M4 4h12v2 M4 4v12h2 M14 11v6 M11 14h6',
  focus: 'M12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8z M12 2v4 M12 18v4 M2 12h4 M18 12h4',
  eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z M12 9a3 3 0 1 1 0 6 3 3 0 0 1 0-6z',
  eyeoff: 'M3 3l18 18 M10.6 5.1A10 10 0 0 1 12 5c6 0 10 7 10 7a17 17 0 0 1-3 3.6 M6.6 6.6A17 17 0 0 0 2 12s4 7 10 7a9.6 9.6 0 0 0 4.4-1',
  record: 'M6 3h12v18H6z M9 8h6 M9 12h6 M9 16h4',
  cube: 'M12 3l8 4.5v9L12 21l-8-4.5v-9z M4 7.5l8 4.5 8-4.5 M12 12v9',
  map: 'M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15',
  door: 'M5 21V3h11v18 M3 21h18 M13 12h.01',
  person: 'M12 11a4 4 0 1 1 0-8 4 4 0 0 1 0 8z M4 21a8 8 0 0 1 16 0',
  chev: 'M9 6l6 6-6 6',
  left: 'M15 6l-6 6 6 6',
  down: 'M6 9l6 6 6-6',
  x: 'M6 6l12 12 M18 6L6 18',
  dots: 'M5 12h.01 M12 12h.01 M19 12h.01',
  gear: 'M12 15a3 3 0 1 1 0-6 3 3 0 0 1 0 6z M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-2.7 1.1V21a2 2 0 1 1-4 0v-.1a1.6 1.6 0 0 0-2.7-1.1l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.6 1.6 0 0 0 3.6 14H3a2 2 0 1 1 0-4h.1a1.6 1.6 0 0 0 1.1-2.7l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.6 1.6 0 0 0 9.7 3.4V3a2 2 0 1 1 4 0v.1a1.6 1.6 0 0 0 2.7 1.1l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0 1.1 2.7H21a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1z',
  play: 'M7 4l13 8-13 8z',
  pin: 'M9 3h6l-1 6 4 4H6l4-4z M12 13v8',
  info: 'M12 22a10 10 0 1 1 0-20 10 10 0 0 1 0 20z M12 11v6 M12 7h.01',
  warn: 'M12 3l10 18H2z M12 10v5 M12 18h.01',
  check: 'M4 12l5 5L20 6',
  layers: 'M12 3l9 5-9 5-9-5z M3 13l9 5 9-5',
  turn: 'M4 12a8 8 0 0 1 14-5.3 M18 3v4h-4 M12 8v4l3 2',
  revert: 'M4 4v6h6 M4 10a8 8 0 1 1 2.3 5.7',
  hash: 'M5 9h14 M5 15h14 M10 3L8 21 M16 3l-2 18',
  plus: 'M12 5v14 M5 12h14',
  brush: 'M14.5 4.5l5 5-7.5 7.5-5-5z M7 12l-2.2 2.2C3.3 15.7 4 18 3.5 20.5c2.5-.5 4.8.2 6.3-1.3L12 17',
  dropper: 'M12.5 7.5l4 4 M15 5a2.1 2.1 0 0 1 3 3l-2 2-3-3z M13.5 8.5L6 16v2h2l7.5-7.5 M4.5 19.5L6 18',
  palette: 'M12 3a9 9 0 1 0 0 18c1.1 0 1.5-.9 1-1.8-.6-1-.3-2.2 1-2.2H17a4 4 0 0 0 4-4c0-5.5-4-10-9-10z M7.5 11h.01 M10 7h.01 M15 7h.01',
  keyboard: 'M3 6h18v12H3z M7 10h.01 M11 10h.01 M15 10h.01 M7 14h10',
  axes: 'M6 18V5 M6 18h13 M6 18l9-6 M3.5 7.5L6 5l2.5 2.5 M16.5 15.5L19 18l-2.5 2.5 M12.5 11.5l2.5.5-.7 2.4',
  group: 'M9 9h11v11H9z M5 15H4V4h11v1',
  havok: 'M12 3a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7z M7 13l-1 2 M12 13v3 M17 13l1 2 M4 20c4-2 12-2 16 0',
  lock: 'M6 11h12v10H6z M8.5 11V8a3.5 3.5 0 0 1 7 0v3',
  grip: 'M9 6h.01 M15 6h.01 M9 12h.01 M15 12h.01 M9 18h.01 M15 18h.01',
  order: 'M4 6h11 M4 12h11 M4 18h11 M19 4v16 M16.5 17.5L19 20l2.5-2.5',
  sun: 'M12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8z M12 2v2 M12 20v2 M4.9 4.9l1.4 1.4 M17.7 17.7l1.4 1.4 M2 12h2 M20 12h2 M4.9 19.1l1.4-1.4 M17.7 6.3l1.4-1.4',
  refresh: 'M20 11a8 8 0 0 0-14.3-4.9 M4 3v4h4 M4 13a8 8 0 0 0 14.3 4.9 M20 21v-4h-4',
  compass: 'M12 22a10 10 0 1 1 0-20 10 10 0 0 1 0 20z M15.5 8.5l-2 5-5 2 2-5z',
  help: 'M12 22a10 10 0 1 1 0-20 10 10 0 0 1 0 20z M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.7v.5 M12 17h.01',
};
function icon(name, cls){
  const d = ICONS[name] || ICONS.dots;
  return `<svg class="ico${cls ? ' ' + cls : ''}" viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`;
}

// ---------- stepper: ▲▼ on a number field, as the Creation Kit's (a tester, 2 Dec 2026) ----------
// stepper(input, {step, digits, min, max, live}): the arrows (held: repeats) or ↑/↓ in the field add or take a step;
// Shift ×10, Ctrl ×0.1. live(v) shows each step at once; the field's own 'change' runs once the steps stop, so a run
// of steps is one Undo. Esc before then puts the value back (live gets the old one).
function stepper(inp, o){
  o = o || {};
  const step = o.step || 1, digits = o.digits == null ? 2 : o.digits, f = 10 ** digits;
  const box = document.createElement('span'); box.className = 'nstep';
  inp.parentNode.insertBefore(box, inp); box.appendChild(inp);
  const btns = document.createElement('span'); btns.className = 'nstep-b';
  btns.innerHTML = '<i data-d="1" title="Up (↑; Shift ×10, Ctrl ×0.1)"></i><i data-d="-1" title="Down (↓; Shift ×10, Ctrl ×0.1)"></i>';
  box.appendChild(btns);
  let timer = null, rep = null, was = null;
  const finish = () => { timer = null; was = null; inp.dispatchEvent(new Event('change')); };
  const go = (d, e) => {
    const v0 = parseFloat(inp.value); if (isNaN(v0)) return;
    if (was === null) was = inp.value;
    const k = e && e.shiftKey ? 10 : e && e.ctrlKey ? 0.1 : 1;
    let v = Math.round((v0 + d * step * k) * f) / f;
    if (o.min != null) v = Math.max(o.min, v);
    if (o.max != null) v = Math.min(o.max, v);
    inp.value = v;
    if (o.live) o.live(v);
    clearTimeout(timer); timer = setTimeout(finish, 450);
  };
  const stop = () => { clearTimeout(rep); clearInterval(rep); rep = null; };
  for (const b of btns.children){
    b.onmousedown = e => {
      if (e.button !== 0) return;
      e.preventDefault(); const d = +b.dataset.d; go(d, e);
      stop(); rep = setTimeout(() => { rep = setInterval(() => go(d, e), 60); }, 400);
      const up = () => { stop(); removeEventListener('mouseup', up); };
      addEventListener('mouseup', up);
    };
  }
  inp.addEventListener('keydown', e => {
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown'){ e.preventDefault(); go(e.key === 'ArrowUp' ? 1 : -1, e); }
    else if (e.key === 'Escape' && timer){
      clearTimeout(timer); timer = null; inp.value = was; inp.defaultValue = was; was = null;
      if (o.live) o.live(parseFloat(inp.value));
    }
  }, true);
  // (typing, then a step: the step's commit carries both; the browser's own change on leaving the field carries the
  // steps too, so the waiting one is dropped; a blur with steps still waiting commits them now)
  inp.addEventListener('change', () => { clearTimeout(timer); timer = null; was = null; }, true);
  inp.addEventListener('blur', () => { if (timer){ clearTimeout(timer); finish(); } });
  return box;
}

// ---------- toasts: short notes that go away by themselves ----------
// (errors used to stay until clicked; a stale one then looked like a live problem: "Not saved: Skyrim has it open" after
// the game had closed and the plugin saved, "There are unsaved changes" after the pack was made: the owner, 5 Dec
// 2026. Now an error stays 12 s, longer while the mouse is on it; a click still closes any toast at once.)
function toast(text, kind, ms){
  let box = document.getElementById('toasts');
  if (!box){ box = document.createElement('div'); box.id = 'toasts'; document.body.appendChild(box); }
  const t = document.createElement('div');
  t.className = 'toast ' + (kind || '');
  t.innerHTML = icon(kind === 'err' ? 'warn' : kind === 'ok' ? 'check' : 'info') + '<span></span>';
  t.querySelector('span').textContent = text;
  const go = () => { t.classList.add('out'); setTimeout(() => t.remove(), 250); };
  t.onclick = go;
  box.appendChild(t);
  const wait = ms || (kind === 'err' ? 12000 : 3800);
  let timer = setTimeout(go, wait);
  t.addEventListener('mouseenter', () => clearTimeout(timer));
  t.addEventListener('mouseleave', () => { timer = setTimeout(go, 4000); });
  return t;
}
function fail(e){ toast(e && e.message ? e.message : String(e), 'err'); }

// ---------- dialogs over the page (never the browser's own prompt or confirm) ----------
function dialog({title, body, buttons, width, onOpen}){
  return new Promise(done => {
    const back = document.createElement('div');
    back.className = 'dlg-back';
    back.innerHTML = `<div class="dlg" style="${width ? 'width:' + width + 'px' : ''}"><div class="dlg-t"></div><div class="dlg-b"></div><div class="dlg-f"></div></div>`;
    back.querySelector('.dlg-t').textContent = title || '';
    const b = back.querySelector('.dlg-b');
    if (typeof body === 'string') b.innerHTML = body; else if (body) b.appendChild(body);
    const close = v => { back.remove(); removeEventListener('keydown', key, true); done(v); };
    const foot = back.querySelector('.dlg-f');
    for (const [label, value, primary] of buttons || [['OK', true, true]]){
      const btn = document.createElement('button');
      btn.textContent = label;
      if (primary) btn.className = 'primary';
      btn.onclick = () => close(typeof value === 'function' ? value(back) : value);
      foot.appendChild(btn);
    }
    const key = e => {
      if (e.key === 'Escape'){ e.preventDefault(); e.stopPropagation(); close(null); }
      else if (e.key === 'Enter' && !(e.target.tagName === 'TEXTAREA' || (e.target.dataset && 'noenter' in e.target.dataset))){ const p = foot.querySelector('.primary'); if (p){ e.preventDefault(); p.click(); } }
    };
    addEventListener('keydown', key, true);
    document.body.appendChild(back);
    const first = back.querySelector('input,select,textarea') || foot.querySelector('.primary');
    if (first) setTimeout(() => { first.focus(); if (first.select) first.select(); }, 0);
    if (onOpen) onOpen(back);
  });
}
function ask(title, text, yes, no){
  return dialog({title, body: `<p>${esc(text)}</p>`, buttons: [[no || 'Cancel', false], [yes || 'OK', true, true]]});
}
function askText(title, label, value, note){
  return dialog({title, body: `<label class="fld"><span>${esc(label)}</span><input class="dlg-in" value="${esc(value || '')}"></label>` +
    (note ? `<p class="note">${esc(note)}</p>` : ''),
    buttons: [['Cancel', null], ['OK', back => back.querySelector('.dlg-in').value.trim() || null, true]]});
}

// ---------- busy: one long job at a time is shown in the status bar with what it's doing ----------
const BUSY = {n: 0};
function busyStart(what){
  BUSY.n++;
  const el = document.getElementById('busy');
  if (el){ el.classList.add('on'); el.querySelector('span').textContent = what; }
}
function busyEnd(){
  BUSY.n = Math.max(0, BUSY.n - 1);
  if (!BUSY.n){ const el = document.getElementById('busy'); if (el) el.classList.remove('on'); }
}
async function busy(what, fn){
  busyStart(what);
  try { return await fn(); } finally { busyEnd(); }
}

// the button pressed stays pressed (and can't be pressed again) until its job is done
async function pressing(btn, fn){
  if (btn.classList.contains('working')) return;
  btn.classList.add('working'); btn.disabled = true;
  try { return await fn(); } finally { btn.classList.remove('working'); btn.disabled = false; }
}

function copyText(text, what){
  navigator.clipboard.writeText(text).then(() => toast('Copied ' + (what || text)), () => toast('Couldn\'t copy', 'err'));
}

// ---------- the page's own errors: said in a toast once, and written to Skyforge's log (as MWWS) ----------
{
  const seen = new Set();
  const report = (text) => {
    text = String(text || 'unknown').slice(0, 1500);
    // (the browser's own notice when a layout change resizes much at once (View › Render Window off): harmless, not ours)
    if (/ResizeObserver loop/.test(text)) return;
    if (seen.has(text)) return;
    seen.add(text);
    try { fetch('/api/clienterror', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({text})}); } catch (e) {}
    if (seen.size <= 3) toast('Something went wrong in the page: ' + text.split(String.fromCharCode(10))[0].slice(0, 160) + ' (written to the log)', 'err');
  };
  addEventListener('error', e => {
    if (e.target && e.target !== window && (e.target.src || e.target.href)){
      report('a file did not load: ' + (e.target.src || e.target.href));
      return;
    }
    report((e.message || 'error') + (e.filename ? ' at ' + e.filename.split('/').pop() + ':' + e.lineno : '') +
      (e.error && e.error.stack ? String.fromCharCode(10) + e.error.stack : ''));
  }, true);
  addEventListener('unhandledrejection', e => {
    const r = e.reason;
    // (a refused request already said so in its own toast)
    if (r && (r.shown || /isn't answering|couldn't do that|Still loading/.test(r.message || ''))) return;
    report('unhandled: ' + (r && (r.stack || r.message) || r));
  });
}
