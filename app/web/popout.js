// ---------- Pop-out windows (the owner, 3 Dec 2026: as the Creation Kit's windows, moved off Skyforge's own window
// and onto another screen, still working: drag records onto the 3D view, shortcuts, right-click menus) ----------
// A panel's ⋯ › Pop out moves the panel itself into a window of its own (popout.html), the same page's code still
// running it: nothing is copied, so the Undo, the selection and every other panel see it as before. Loaded first of
// all scripts, because it has to see every listener the page puts on window and document: the keys, pointer drags and
// outside-clicks they hang there are put on each pop-out window and its document too (so Ctrl+Z, WASD, a drag inside
// a panel and a menu closing on an outside click work there). Lookups by id or selector search the pop-outs as well,
// and a menu, dialog, record picker or toast opened from a pop-out opens in it. Closing a pop-out puts its panel back
// where it was; the windows. places are kept, and at the next start one click in the status bar opens them again.
// The Render Window stays in the main window (its drawing can't move between windows).
const POP = {wins: {}, regs: [], docRegs: [], last: null, closingAll: false};

(() => {
  // which listeners are mirrored: what the page hangs on window / document for keys, drags and outside clicks
  const MIRROR = new Set(['keydown', 'keyup', 'pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'mousedown',
    'mousemove', 'mouseup', 'click', 'contextmenu']);
  const cap = o => !!(o === true || (o && o.capture));
  const wins = () => Object.values(POP.wins).filter(p => p.ready && p.win && !p.win.closed);
  const mirror = (target, list, each) => {
    const add = target.addEventListener.bind(target), rem = target.removeEventListener.bind(target);
    target.addEventListener = function(type, fn, opts){
      add(type, fn, opts);
      if (!MIRROR.has(type) || !fn) return;
      list.push([type, fn, opts]);
      for (const p of wins()) each(p).addEventListener(type, fn, opts);
    };
    target.removeEventListener = function(type, fn, opts){
      rem(type, fn, opts);
      if (!MIRROR.has(type)) return;
      const c = cap(opts);
      for (let n = list.length - 1; n >= 0; n--) if (list[n][0] === type && list[n][1] === fn && cap(list[n][2]) === c) list.splice(n, 1);
      for (const p of wins()) each(p).removeEventListener(type, fn, opts);
    };
  };
  mirror(window, POP.regs, p => p.win);
  mirror(document, POP.docRegs, p => p.win.document);

  // lookups: the main page first, then each pop-out
  const gid = document.getElementById.bind(document), qs = document.querySelector.bind(document),
    qsa = document.querySelectorAll.bind(document);
  document.getElementById = id => {
    const hit = gid(id);
    if (hit) return hit;
    for (const p of wins()){ const x = p.win.document.getElementById(id); if (x) return x; }
    return null;
  };
  document.querySelector = sel => {
    const hit = qs(sel);
    if (hit) return hit;
    for (const p of wins()){ const x = p.win.document.querySelector(sel); if (x) return x; }
    return null;
  };
  document.querySelectorAll = sel => {
    const got = qsa(sel), ws = wins();
    if (!ws.length) return got;
    const all = [...got];
    for (const p of ws) all.push(...p.win.document.querySelectorAll(sel));
    return all;
  };

  // where the person is working: the main window, or a pop-out (its last click or key, a few seconds back)
  const here = () => { POP.last = {doc: document, t: Date.now()}; };
  addEventListener('pointerdown', here, true);
  addEventListener('keydown', here, true);
  POP.regs.length = 0; POP.docRegs.length = 0;          // (those two stay the main window's own)
})();

function popDoc(){
  const l = POP.last;
  if (!l || l.doc === document || Date.now() - l.t > 8000) return null;
  return Object.values(POP.wins).some(p => p.ready && !p.win.closed && p.win.document === l.doc) ? l.doc : null;
}
const POP_OVERLAY = ['cm', 'dlg-back', 'pick-pop'];
function popIsOverlay(el){ return el && el.classList && POP_OVERLAY.some(c => el.classList.contains(c)); }
// (keep a menu or picker inside the window it opened in)
function popClamp(el){
  const w = el.ownerDocument.defaultView;
  if (!w || !el.isConnected) return;
  const r = el.getBoundingClientRect();
  if (r.right > w.innerWidth - 4) el.style.left = Math.max(4, w.innerWidth - r.width - 4) + 'px';
  if (r.bottom > w.innerHeight - 4) el.style.top = Math.max(4, w.innerHeight - r.height - 4) + 'px';
}

addEventListener('DOMContentLoaded', () => {
  // a menu, dialog or record picker opened while working in a pop-out opens there
  const body = document.body, add = body.appendChild.bind(body);
  body.appendChild = function(el){
    const d = popIsOverlay(el) && popDoc();
    if (!d) return add(el);
    d.body.appendChild(el);
    requestAnimationFrame(() => popClamp(el));
    return el;
  };
});
addEventListener('load', () => {
  if (typeof toast === 'function'){
    const _toast = toast;
    toast = (...a) => {
      const box = document.getElementById('toasts'), d = popDoc() || document;
      if (box && box.ownerDocument !== d) d.body.appendChild(box);
      return _toast(...a);
    };
  }
});

// ---------- opening and closing ----------
function popOut(id, at){
  const L = DOCK.layout, p = DOCK.panels[id];
  if (!p) return false;
  if (POP.wins[id] && !POP.wins[id].win.closed){ POP.wins[id].win.focus(); return true; }
  const r = p.el.getBoundingClientRect();
  const g = at || {x: Math.round(screenX + Math.max(0, r.left) + 60), y: Math.round(screenY + Math.max(0, r.top) + 60),
    w: Math.round(Math.max(320, r.width || 340)), h: Math.round(Math.max(380, Math.min(r.height || 520, 800)))};
  const win = window.open('/web/popout.html', 'skyforge-' + id, `popup,width=${g.w},height=${g.h},left=${g.x},top=${g.y}`);
  if (!win) return false;
  const from = sideOf(id) || (L.float[id] ? 'float' : (L.pop[id] && L.pop[id].from) || 'left');
  POP.wins[id] = {id, win, ready: false};
  L.pop[id] = {from, x: g.x, y: g.y, w: g.w, h: g.h};
  for (const s of ['left', 'right']) L[s].panels = L[s].panels.filter(x => x !== id);
  delete L.float[id];
  L.closed = L.closed.filter(x => x !== id);
  dockPlace();
  return true;
}

// (popout.html calls this once it has loaded)
function popReady(id, win){
  const P = POP.wins[id], p = DOCK.panels[id];
  if (!P || !p || P.win !== win){ try { win.close(); } catch (e) {} return; }
  const d = win.document;
  // the main page's looks: its style sheets, its theme's variables and classes, kept in step
  const copyLooks = () => {
    for (const n of [...d.head.querySelectorAll('[data-pop-copy]')]) n.remove();
    for (const n of document.head.querySelectorAll('link[rel=stylesheet], style')){
      const c = d.importNode(n, true); c.dataset.popCopy = '1'; d.head.appendChild(c);
    }
    d.documentElement.setAttribute('style', document.documentElement.getAttribute('style') || '');
    d.documentElement.className = document.documentElement.className;
    d.body.className = document.body.className.replace(/\bwt-on\b/, '') + ' popwin';
  };
  copyLooks();
  P.looks = new MutationObserver(() => { if (!win.closed) copyLooks(); });
  P.looks.observe(document.head, {childList: true});
  P.looks.observe(document.documentElement, {attributes: true, attributeFilter: ['style', 'class']});
  d.title = p.title + ' · Skyforge';
  // the panel itself
  d.body.querySelectorAll('.popwait').forEach(x => x.remove());
  p.el.classList.remove('floating', 'intab', 'folded');
  p.el.style.cssText = '';
  p.el.classList.add('popped');
  d.body.appendChild(p.el);
  // the page's keys, drags and outside clicks, here too
  for (const [t, fn, o] of POP.regs) win.addEventListener(t, fn, o);
  for (const [t, fn, o] of POP.docRegs) d.addEventListener(t, fn, o);
  const mark = () => { POP.last = {doc: d, t: Date.now()}; };
  win.addEventListener('pointerdown', mark, true);
  win.addEventListener('keydown', mark, true);
  win.addEventListener('contextmenu', mark, true);
  // (the browser's own menu stays away here too, but in text boxes)
  d.addEventListener('contextmenu', e => { if (!(e.target.closest && e.target.closest('input, textarea'))) e.preventDefault(); });
  // where it stands, kept as it moves (there is no event for moving a window: looked at twice a second)
  const keep = () => {
    if (win.closed || !DOCK.layout.pop[id]) return;
    const g = DOCK.layout.pop[id], now = {x: win.screenX, y: win.screenY, w: win.innerWidth, h: win.innerHeight};
    if (now.w > 50 && (g.x !== now.x || g.y !== now.y || g.w !== now.w || g.h !== now.h)){ Object.assign(g, now); dockSave(); }
  };
  P.keep = setInterval(keep, 500);
  win.addEventListener('pagehide', () => popBack(id, 'closed'));
  P.ready = true;
  if (typeof onLayout === 'function') onLayout();
  popStatus();
}

// the panel back into Skyforge's window: where it came from, or `where` ('left', 'right', 'float')
function popBack(id, why, where){
  const P = POP.wins[id], p = DOCK.panels[id], L = DOCK.layout;
  if (!P) return;
  delete POP.wins[id];
  clearInterval(P.keep);
  if (P.looks) P.looks.disconnect();
  if (p){ p.el.classList.remove('popped'); document.getElementById('floats').appendChild(p.el); }
  const was = L.pop[id] || {};
  if (!POP.closingAll) delete L.pop[id];
  if (why !== 'quiet'){
    const to = where || was.from || 'left';
    if (to === 'float') floatPanel(id); else dockPanel(id, to === 'right' ? 'right' : 'left');
  }
  if (why !== 'closed' && !P.win.closed) P.win.close();
  popStatus();
}

// (Skyforge closing: the pop-outs close with it, remembered to open again)
addEventListener('pagehide', () => {
  POP.closingAll = true;
  for (const id of Object.keys(POP.wins)) popBack(id, 'quiet');
  dockSave();
});

// at start: the panels that were in windows wait in their docks; the status bar opens them again where they were
function popRestore(){
  const L = DOCK.layout, want = Object.keys(L.pop || {}).filter(id => DOCK.panels[id]);
  POP.waiting = [];
  for (const id of want){
    const g = L.pop[id];
    // (not opened by itself: browsers let a page open windows only on a click, and a window of the last session
    // still closing under the same name hung the page when reused at start; the status bar asks for that click)
    {
      POP.waiting.push(id);
      const from = g.from || 'left';
      if (from === 'float') floatPanel(id); else dockPanel(id, from === 'right' ? 'right' : 'left');
      L.pop[id] = g;                    // (still wanted out)
      dockSave();
    }
  }
  popStatus();
}
function popStatus(){
  let el = document.getElementById('st-pop');
  const n = (POP.waiting || []).filter(id => !POP.wins[id]).length;
  if (!n){ if (el) el.remove(); return; }
  if (!el){
    el = document.createElement('a');
    el.id = 'st-pop'; el.className = 'fl';
    const bar = document.getElementById('st-edits');
    if (bar) bar.parentElement.insertBefore(el, bar);
    el.onclick = () => { const ids = POP.waiting.slice(); POP.waiting = []; for (const id of ids) popOut(id, DOCK.layout.pop[id]); popStatus(); };
  }
  el.textContent = n + ' window' + (n === 1 ? '' : 's') + ' · Open';
  el.title = 'Panels you had in windows of their own: a click puts them back out where they were';
}
