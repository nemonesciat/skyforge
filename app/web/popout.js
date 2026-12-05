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
  const wins = () => [...new Set(Object.values(POP.wins))].filter(p => p.ready && p.win && !p.win.closed);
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
// A window may hold several panels as tabs (a tester, 4 Dec 2026: "pop out into a window but still merge as 1
// window"): POP.wins[panel id] is the window's record P {gid, win, ids, active, ready}, the same P for each of its
// panels. The layout keeps L.pop[id] {from, x, y, w, h, group} so they come back out together.
function popGroups(){ return [...new Set(Object.values(POP.wins))]; }
function popOut(ids, at, into){
  const L = DOCK.layout;
  ids = [].concat(ids).filter(id => DOCK.panels[id]);
  if (!ids.length) return false;
  if (into){                                          // (into a window that's open already)
    for (const id of ids){
      if (POP.wins[id] === into) continue;
      if (POP.wins[id]) popBack(id, 'quiet');
      const g = L.pop[into.ids[0]] || {};
      L.pop[id] = {from: sideOf(id) || (L.float[id] ? 'float' : 'left'), x: g.x, y: g.y, w: g.w, h: g.h, group: into.gid};
      for (const s of ['left', 'right']) L[s].panels = L[s].panels.filter(x => x !== id);
      delete L.float[id];
      L.closed = L.closed.filter(x => x !== id);
      POP.wins[id] = into; into.ids.push(id); into.active = id;
      if (into.ready) popAdd(into, id);
    }
    dockPlace(); dockSave(); into.win.focus();
    return true;
  }
  if (ids.length === 1 && POP.wins[ids[0]] && !POP.wins[ids[0]].win.closed){ popShow(ids[0]); return true; }
  const r = DOCK.panels[ids[0]].el.getBoundingClientRect();
  const g = at || {x: Math.round(screenX + Math.max(0, r.left) + 60), y: Math.round(screenY + Math.max(0, r.top) + 60),
    w: Math.round(Math.max(320, r.width || 340)), h: Math.round(Math.max(380, Math.min(r.height || 520, 800)))};
  const gid = ids[0];
  const win = window.open('/web/popout.html', 'skyforge-' + gid, `popup,width=${g.w},height=${g.h},left=${g.x},top=${g.y}`);
  if (!win) return false;
  const P = {gid, win, ids: [], active: ids[0], ready: false};
  for (const id of ids){
    if (POP.wins[id]) popBack(id, 'quiet');
    const from = sideOf(id) || (L.float[id] ? 'float' : (L.pop[id] && L.pop[id].from) || 'left');
    POP.wins[id] = P; P.ids.push(id);
    L.pop[id] = {from, x: g.x, y: g.y, w: g.w, h: g.h, group: gid};
    for (const s of ['left', 'right']) L[s].panels = L[s].panels.filter(x => x !== id);
    delete L.float[id];
    L.closed = L.closed.filter(x => x !== id);
  }
  dockPlace();
  return true;
}

// (popout.html calls this once it has loaded; its name is the window's group)
function popReady(gid, win){
  const P = popGroups().find(p => p.gid === gid);
  if (!P || P.win !== win){ try { win.close(); } catch (e) {} return; }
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
  d.body.querySelectorAll('.popwait').forEach(x => x.remove());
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
    if (win.closed) return;
    const now = {x: win.screenX, y: win.screenY, w: win.innerWidth, h: win.innerHeight};
    if (now.w <= 50) return;
    let changed = false;
    for (const id of P.ids){
      const g = DOCK.layout.pop[id];
      if (g && (g.x !== now.x || g.y !== now.y || g.w !== now.w || g.h !== now.h)){ Object.assign(g, now); changed = true; }
    }
    if (changed) dockSave();
  };
  P.keep = setInterval(keep, 500);
  win.addEventListener('pagehide', () => { for (const id of P.ids.slice()) popBack(id, 'closed'); });
  P.ready = true;
  for (const id of P.ids) popAdd(P, id, true);
  popDraw(P);
  if (typeof onLayout === 'function') onLayout();
  popStatus();
}

// a panel into its window (already open and set up)
function popAdd(P, id, quiet){
  const p = DOCK.panels[id], d = P.win.document;
  p.el.classList.remove('floating', 'intab', 'folded');
  p.el.style.cssText = '';
  p.el.classList.add('popped');
  d.body.appendChild(p.el);
  if (!quiet){ popDraw(P); if (typeof onLayout === 'function') onLayout(); }
}

// the window's tab strip (when it holds more than one panel) and which panel shows
function popDraw(P){
  if (!P.ready || P.win.closed) return;
  const d = P.win.document;
  if (!P.ids.includes(P.active)) P.active = P.ids[0];
  let strip = d.getElementById('pop-tabs');
  const many = P.ids.length > 1;
  if (many && !strip){ strip = d.createElement('div'); strip.id = 'pop-tabs'; strip.className = 'dtabs'; d.body.insertBefore(strip, d.body.firstChild); }
  if (!many && strip){ strip.remove(); strip = null; }
  if (strip){
    strip.innerHTML = '';
    for (const id of P.ids){
      const t = d.createElement('div');
      t.className = 'dtab' + (id === P.active ? ' on' : '');
      t.dataset.p = id;
      t.innerHTML = icon(DOCK.panels[id].ico) + '<span></span>';
      t.querySelector('span').textContent = DOCK.panels[id].title;
      t.title = DOCK.panels[id].title + ': right-click for where it goes';
      t.onclick = () => { P.active = id; popDraw(P); };
      t.oncontextmenu = e => { e.preventDefault(); P.active = id; popDraw(P); panelMenu(id, e); };
      strip.appendChild(t);
    }
    if (typeof dtabFit === 'function') try { dtabFit(strip); } catch (e) {}
  }
  for (const id of P.ids){
    const el = DOCK.panels[id].el;
    el.classList.toggle('intab', many);
    el.classList.toggle('pop-hidden', many && id !== P.active);
  }
  d.title = (many ? P.ids.map(id => DOCK.panels[id].title).join(', ') : DOCK.panels[P.active].title) + ' · Skyforge';
}
function popShow(id){
  const P = POP.wins[id];
  if (!P) return;
  P.active = id; popDraw(P);
  P.win.focus();
}

// the panel back into Skyforge's window: where it came from, or `where` ('left', 'right', 'float')
function popBack(id, why, where){
  const P = POP.wins[id], p = DOCK.panels[id], L = DOCK.layout;
  if (!P) return;
  delete POP.wins[id];
  P.ids = P.ids.filter(x => x !== id);
  if (p){ p.el.classList.remove('popped', 'pop-hidden', 'intab'); document.getElementById('floats').appendChild(p.el); }
  const was = L.pop[id] || {};
  if (!POP.closingAll) delete L.pop[id];
  if (why !== 'quiet'){
    const to = where || was.from || 'left';
    if (to === 'float') floatPanel(id); else dockPanel(id, to === 'right' ? 'right' : 'left');
  }
  if (P.ids.length){ popDraw(P); popStatus(); return; }   // (the window stays for the panels still in it)
  clearInterval(P.keep);
  if (P.looks) P.looks.disconnect();
  if (why !== 'closed' && !P.win.closed) P.win.close();
  popStatus();
}

// the panel menu's window entries (dock.js panelMenu): the whole dock out as one window, into a window that's open
function popEntries(id){
  const L = DOCK.layout, s = sideOf(id), E = [], P = POP.wins[id];
  const fail = () => toast('The window didn\'t open: the browser stopped it. Allow pop-ups for Skyforge and try again', 'warn', 8000);
  if (!P && s){
    const all = L[s].panels.filter(x => DOCK.panels[x] && !L.closed.includes(x) && !L.float[x] && !popped(x));
    if (all.length > 1) E.push({label: 'Pop out this dock\'s panels as one window', icon: 'full',
      tip: all.map(x => DOCK.panels[x].title).join(', ') + ': one window, a tab each', run: () => { if (!popOut(all)) fail(); }});
  }
  if (P && P.ids.length > 1) E.push({label: 'Into a window of its own', icon: 'full', run: () => { popBack(id, 'quiet'); if (!popOut(id)) { fail(); dockPanel(id, 'right'); } }});
  for (const G of popGroups()){
    if (G === P || G.win.closed) continue;
    const names = G.ids.map(x => DOCK.panels[x].title);
    E.push({label: 'Into the window with ' + (names.length > 2 ? names.slice(0, 2).join(', ') + '…' : names.join(' and ')), icon: 'layers', run: () => popOut(id, null, G)});
  }
  return E;
}

// (Skyforge closing: the pop-outs close with it, remembered to open again)
addEventListener('pagehide', () => {
  POP.closingAll = true;
  for (const id of Object.keys(POP.wins)) popBack(id, 'quiet');
  dockSave();
});

// at start: the panels that were in windows wait in their docks; the status bar opens them again where they were.
// (not opened by themselves: browsers let a page open windows only on a click, and a window of the last session
// still closing under the same name hung the page when reused at start; the status bar asks for that click)
function popRestore(){
  POP.waiting = POP.waiting || [];
  for (const id of Object.keys(DOCK.layout.pop || {})) if (DOCK.panels[id] && !POP.wins[id]) popWait(id);
  popStatus();
}
// (one panel: at start, or when its script registers it later, dock.js dockArrive)
function popWait(id){
  const L = DOCK.layout, g = L.pop[id];
  if (!g || POP.wins[id]) return;
  const from = g.from || 'left';
  if (from === 'float') floatPanel(id); else dockPanel(id, from === 'right' ? 'right' : 'left');
  L.pop[id] = g;                    // (still wanted out: placing it by hand forgets that, dock.js unplace)
  POP.waiting = (POP.waiting || []).filter(x => x !== id).concat([id]);
  dockSave();
  popStatus();
}
function popStatus(){
  let el = document.getElementById('st-pop');
  const left = (POP.waiting || []).filter(id => !POP.wins[id]);
  const n = new Set(left.map(id => (DOCK.layout.pop[id] || {}).group || id)).size;
  if (!n){ if (el) el.remove(); return; }
  if (!el){
    el = document.createElement('a');
    el.id = 'st-pop'; el.className = 'fl';
    const bar = document.getElementById('st-edits');
    if (bar) bar.parentElement.insertBefore(el, bar);
    el.onclick = () => {
      // (panels that shared a window come out in one again)
      const ids = POP.waiting.slice(), groups = new Map(); POP.waiting = [];
      for (const id of ids){ const g = (DOCK.layout.pop[id] || {}).group || id; if (!groups.has(g)) groups.set(g, []); groups.get(g).push(id); }
      for (const gs of groups.values()) popOut(gs, DOCK.layout.pop[gs[0]]);
      popStatus();
    };
  }
  el.textContent = n + ' window' + (n === 1 ? '' : 's') + ' · Open';
  el.title = 'Panels you had in windows of their own: a click puts them back out where they were';
}
