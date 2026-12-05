// ---------- docks and panels ----------
// Every tool is a panel. A panel sits in the left or right dock, stacked with others (drag the line between two to
// share the height), folds to its title bar, or floats as a window over the Render Window. Drag a panel by its title
// to another dock or out over the view; its ⋯ menu does the same. Docks fold away from the View menu or the tabs at
// the view's edges, and Full view (F11) folds both. The layout is kept in this browser; View > Reset layout.
const DOCK = {panels: {}, layout: null};
const LAYOUT_KEY = 'skyforge-layout';
const DEFAULT_LAYOUT = {
  left: {w: 300, hidden: false, panels: ['objwin', 'cellview']},
  right: {w: 320, hidden: false, panels: ['record', 'changes', 'groups', 'health', 'prefabs'], tabs: true},   // (as a first start lays it out: Reset layout once lost these tabs, the audit's L8)
  float: {}, folded: {}, grow: {}, closed: [], pop: {},     // (pop: panels in windows of their own, popout.js)
  was: {},          // (where a closed panel was: {side, at} or {float: {x, y, w, h}}; opening it puts it back there)
};

function dockLoad(){
  try {
    const l = JSON.parse(localStorage.getItem(LAYOUT_KEY));
    if (l && l.left && l.right){
      // (layout 2: MWWS's dock widths; an old layout still at the old default 340 takes the new ones)
      if (!l.v){ if (l.left.w === 340) l.left.w = 300; if (l.right.w === 340) l.right.w = 320; l.v = 2; }
      if (l.v < 3){ l.right.tabs = true; l.v = 3; }       // (layout 3: the right dock as tabs, as MWWS's)
      // (layout 4, 3 Dec 2026: the panels added that day (Sky and time, Minimap, Animations) had been put in the left
      // dock at start by themselves, squeezing the Object Window to nothing (the audit's M1): closed until opened)
      if (l.v < 4){
        for (const id of ['sky', 'minimap', 'idles']){
          if (l.left.panels.includes(id)){ l.left.panels = l.left.panels.filter(x => x !== id); if (!(l.closed || []).includes(id)) (l.closed = l.closed || []).push(id); }
        }
        l.v = 4;
      }
      return Object.assign({}, JSON.parse(JSON.stringify(DEFAULT_LAYOUT)), {pop: {}, was: {}}, l);
    }
  } catch (e) {}
  return JSON.parse(JSON.stringify(DEFAULT_LAYOUT));
}
function dockSave(){ localStorage.setItem(LAYOUT_KEY, JSON.stringify(DOCK.layout)); }

// register a panel: its content element is moved into a panel frame; acts: extra title-bar buttons [[icon, tip, fn]]
function panel(id, title, ico, content, acts){
  const el = document.createElement('section');
  el.className = 'panel';
  el.dataset.id = id;
  el.innerHTML = `<header class="ph"><span class="ph-i">${icon(ico)}</span><span class="ph-t"></span><span class="ph-x"></span>` +
    `<button class="ib ph-fold" title="Fold">${icon('down')}</button><button class="ib ph-menu" title="Dock, float or close">${icon('dots')}</button></header><div class="pb"></div>`;
  el.querySelector('.ph-t').textContent = title;
  for (const [ic, tip, fn] of acts || []){
    const b = document.createElement('button');
    b.className = 'ib'; b.title = tip; b.innerHTML = icon(ic); b.onclick = e => { e.stopPropagation(); fn(e); };
    el.querySelector('.ph-x').appendChild(b);
  }
  el.querySelector('.pb').appendChild(content);
  el.querySelector('.ph-fold').onclick = e => { e.stopPropagation(); foldPanel(id); };
  el.querySelector('.ph-menu').onclick = e => { e.stopPropagation(); panelMenu(id, e); };
  el.querySelector('.ph').addEventListener('pointerdown', e => panelDrag(id, e));
  el.querySelector('.ph').addEventListener('dblclick', e => { if (!e.target.closest('button')) foldPanel(id); });
  DOCK.panels[id] = {id, title, ico, el};
  if (DOCK.layout) dockArrive(id);
}

// (a panel registered after the layout was first laid out at start, as all but the first three are (dockStart runs
// in app.js, before the other scripts): it gets what the first ones got there. Before, a late panel saved in a dock or
// floating wasn't shown at start until something else laid the docks out again, one saved in a pop-out window was
// put back into its dock by its own script with its pop-out still wanted for ever and no "windows · Open", and a
// floating one's new size wasn't kept (the owner, 4 Dec 2026: "skyforge isnt remembering my window choices"))
function dockArrive(id){
  DOCK_RO.observe(DOCK.panels[id].el);
  const L = DOCK.layout;
  if (L.pop[id] && !popped(id) && typeof popWait === 'function') popWait(id);
  if (!DOCK.soon){ DOCK.soon = true; queueMicrotask(() => { DOCK.soon = false; dockPlace(); }); }
}

function dockPlace(){
  const L = DOCK.layout;
  for (const side of ['left', 'right']){
    const d = document.getElementById('dock-' + side);
    d.innerHTML = '';
    const ids = L[side].panels.filter(id => DOCK.panels[id] && !L.closed.includes(id) && !L.float[id] && !popped(id));
    // (true or false, never undefined: classList.toggle(name, undefined) FLIPS the class, so a dock with no 'tabs'
    // setting (the left, by default) hid and showed its panels' title bars on alternate redraws: no title, nothing to
    // drag a panel by (the owner, 2 Dec 2026))
    const tabbed = !!(L[side].tabs && ids.length > 1);
    d.classList.toggle('tabbed', tabbed);
    // (the active tab is kept while it's a panel whose script hasn't registered it yet: at start, before)
    const active = ids.includes(L[side].active) ? L[side].active : ids[0];
    if (tabbed && active !== L[side].active && (DOCK.panels[L[side].active] || !L[side].panels.includes(L[side].active))) L[side].active = active;
    if (tabbed){
      // (tabs: one strip on top, the active panel below it; a tab drags out like a title bar)
      const strip = document.createElement('div');
      strip.className = 'dtabs';
      for (const id of ids){
        const t = document.createElement('div');                // (not a button: a press on it may start a drag)
        t.className = 'dtab' + (id === active ? ' on' : '');
        t.dataset.p = id;
        t.innerHTML = icon(DOCK.panels[id].ico) + '<span></span>';
        t.querySelector('span').textContent = DOCK.panels[id].title;
        t.title = DOCK.panels[id].title;
        t.onclick = () => { L[side].active = id; dockPlace(); };
        t.addEventListener('pointerdown', e => panelDrag(id, e));
        strip.appendChild(t);
      }
      const menu = document.createElement('button');
      menu.className = 'ib dtab-menu'; menu.title = 'Dock, float or close'; menu.innerHTML = icon('dots');
      menu.onclick = e => { e.stopPropagation(); panelMenu(ids.includes(L[side].active) ? L[side].active : ids[0], e); };
      strip.appendChild(menu);
      d.appendChild(strip);
      requestAnimationFrame(() => dtabFit(strip));
    }
    ids.forEach((id, n) => {
      if (n && !tabbed) d.appendChild(hsplit(side, ids[n - 1], id));
      const p = DOCK.panels[id].el;
      p.classList.remove('floating'); p.style.cssText = '';
      p.classList.toggle('folded', !tabbed && !!L.folded[id]);
      p.classList.toggle('intab', tabbed);
      p.style.flexGrow = tabbed ? 1 : L.folded[id] ? 0 : (L.grow[id] || 1);
      if (tabbed && id !== active) p.style.display = 'none';
      d.appendChild(p);
    });
    const empty = !ids.length;
    if (empty) d.innerHTML = '<div class="dock-empty">Drop a panel here</div>';
    d.classList.toggle('empty', empty);
    const shown = !L[side].hidden;
    d.style.display = shown ? '' : 'none';
    document.getElementById('split-' + side).style.display = shown && !empty ? '' : 'none';
    d.style.width = L[side].w + 'px';
    // (a tab halfway down each side of the Render Window, always there while the dock has panels: folds the dock
    // away for more view, and brings it back; the arrow points the way it goes)
    const edge = document.getElementById('edge-' + side);
    edge.classList.toggle('on', !empty);
    edge.classList.toggle('open', shown);
    edge.title = (shown ? 'Fold away the ' : 'Show the ') + side + ' dock';
  }
  const fl = document.getElementById('floats');
  for (const [id, f] of Object.entries(L.float)){
    const p = DOCK.panels[id]; if (!p || L.closed.includes(id) || popped(id)) continue;
    // (a panel floated out of a dock's tabs keeps no trace of it: its title bar (move, dock, float, close) shows again,
    // and a tab that wasn't the active one isn't left hidden; once, it floated with neither and couldn't be handled)
    p.el.style.cssText = '';
    p.el.classList.remove('intab');
    p.el.classList.add('floating'); p.el.classList.toggle('folded', !!L.folded[id]);
    Object.assign(p.el.style, {left: f.x + 'px', top: f.y + 'px', width: f.w + 'px', height: L.folded[id] ? '' : f.h + 'px', flexGrow: ''});
    fl.appendChild(p.el);
  }
  for (const id of L.closed) if (DOCK.panels[id]) DOCK.panels[id].el.remove();
  dockSave();
  if (typeof onLayout === 'function') onLayout();
}

function hsplit(side, a, b){
  const s = document.createElement('div');
  s.className = 'hsplit';
  s.addEventListener('pointerdown', e => {
    e.preventDefault();
    const pa = DOCK.panels[a].el, pb = DOCK.panels[b].el, L = DOCK.layout;
    if (L.folded[a] || L.folded[b]) return;
    const ha = pa.getBoundingClientRect().height, hb = pb.getBoundingClientRect().height, y0 = e.clientY;
    const ga = L.grow[a] || 1, gb = L.grow[b] || 1, tot = ga + gb;
    const mv = ev => {
      const dy = Math.max(-ha + 60, Math.min(hb - 60, ev.clientY - y0));
      L.grow[a] = tot * (ha + dy) / (ha + hb); L.grow[b] = tot - L.grow[a];
      pa.style.flexGrow = L.grow[a]; pb.style.flexGrow = L.grow[b];
    };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); dockSave(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  });
  return s;
}

function dockSplitters(){
  for (const side of ['left', 'right']){
    document.getElementById('split-' + side).addEventListener('pointerdown', e => {
      e.preventDefault();
      const L = DOCK.layout, x0 = e.clientX, w0 = L[side].w;
      document.body.classList.add('resizing');
      const mv = ev => {
        const dx = (ev.clientX - x0) * (side === 'left' ? 1 : -1);
        L[side].w = Math.max(220, Math.min(innerWidth * 0.45, w0 + dx));
        document.getElementById('dock-' + side).style.width = L[side].w + 'px';
      };
      const up = () => { document.body.classList.remove('resizing'); removeEventListener('pointermove', mv); removeEventListener('pointerup', up); dockSave(); };
      addEventListener('pointermove', mv); addEventListener('pointerup', up);
    });
    document.getElementById('edge-' + side).onclick = () => showDock(side, DOCK.layout[side].hidden);
  }
}

// (a panel in a window of its own: popout.js)
function popped(id){ return typeof POP !== 'undefined' && !!POP.wins[id]; }
function sideOf(id){ const L = DOCK.layout; return L.left.panels.includes(id) ? 'left' : L.right.panels.includes(id) ? 'right' : null; }
// (placed anew by hand: no longer wanted in a pop-out window at the next start either; docking a panel that waited for
// its window kept that wish for ever)
function unplace(id){
  const L = DOCK.layout;
  for (const s of ['left', 'right']) L[s].panels = L[s].panels.filter(x => x !== id);
  delete L.float[id]; L.closed = L.closed.filter(x => x !== id);
  if (!popped(id) && L.pop[id]){ delete L.pop[id]; if (typeof popStatus === 'function'){ POP.waiting = (POP.waiting || []).filter(x => x !== id); popStatus(); } }
}
function foldPanel(id, on){ const L = DOCK.layout; L.folded[id] = on === undefined ? !L.folded[id] : on; dockPlace(); }
function dockPanel(id, side, at){
  if (popped(id)){ POP.wins[id].win.focus(); return; }     // (asked to show it: it's in its own window)
  const L = DOCK.layout; unplace(id); L[side].hidden = false;
  const list = L[side].panels; list.splice(at === undefined ? list.length : at, 0, id);
  dockPlace();
}
function floatPanel(id, x, y){
  if (popped(id)){ POP.wins[id].win.focus(); return; }
  const L = DOCK.layout, r = document.getElementById('render').getBoundingClientRect(), el = DOCK.panels[id].el.getBoundingClientRect();
  unplace(id);
  L.float[id] = {x: x !== undefined ? x : r.left + 40, y: y !== undefined ? y : r.top + 60, w: Math.max(280, el.width || 340), h: Math.max(240, Math.min(el.height || 420, r.height - 80))};
  L.folded[id] = false;
  dockPlace();
}
// (where it was is kept, so opening it again puts it back there)
function closePanel(id){
  const L = DOCK.layout;
  if (!L.closed.includes(id)){
    const s = sideOf(id), f = L.float[id], g = L.pop[id];
    const was = s ? {side: s, at: L[s].panels.indexOf(id)} : f ? {float: Object.assign({}, f)} : g && g.from ? (g.from === 'float' ? null : {side: g.from}) : null;
    if (was) L.was[id] = was;
  }
  if (popped(id)) popBack(id, 'quiet');
  unplace(id); L.closed.push(id); dockPlace();
}
// first: where a panel goes the first time it's opened ({side} or a floating {x, y, w, h}); after that it goes back
// where it was closed. (Find Text, Scripts, Dialogue views and the Gameplay panels floated whenever they were opened
// from closed, so one docked and closed came back floating; the cards and others went to the right dock)
function openPanel(id, first){
  if (popped(id)){ popShow(id); DOCK.panels[id].el.classList.add('flash'); setTimeout(() => DOCK.panels[id].el.classList.remove('flash'), 600); return; }
  const L = DOCK.layout;
  if (L.closed.includes(id) || (!sideOf(id) && !L.float[id])){
    const was = L.was[id];
    if (was && was.float){
      unplace(id);
      const f = was.float, r = document.getElementById('render').getBoundingClientRect();
      const w = Math.max(280, Math.min(f.w || 340, innerWidth - 20)), h = Math.max(240, Math.min(f.h || 420, innerHeight - 60));
      L.float[id] = {x: Math.min(Math.max(0, f.x), Math.max(0, innerWidth - w)), y: Math.min(Math.max(r.top || 34, f.y), Math.max(34, innerHeight - h - 26)), w, h};
      L.folded[id] = false;
      dockPlace();
    } else if (was && was.side) dockPanel(id, was.side, Math.max(0, Math.min(was.at === undefined ? 1e9 : was.at, L[was.side].panels.length)));
    else if (first && first.x !== undefined){
      floatPanel(id, first.x, first.y);
      if (first.w) L.float[id].w = first.w; if (first.h) L.float[id].h = first.h;
      dockPlace();
    }
    // (a panel not placed yet goes in as a tab of the right dock, which has room: stacked into the left one, a few of
    // them left the Object Window and Cell View no height at all (the audit, 3 Dec 2026))
    else dockPanel(id, (first && first.side) || (L.right.tabs ? 'right' : 'left'));
  }
  const s = sideOf(id); if (s){ L[s].active = id; showDock(s, true); }
  foldPanel(id, false);
  DOCK.panels[id].el.classList.add('flash'); setTimeout(() => DOCK.panels[id].el.classList.remove('flash'), 600);
}
function showDock(side, on){ DOCK.layout[side].hidden = !on; dockPlace(); }
function fullView(on){
  const L = DOCK.layout;
  if (on === undefined) on = !(L.left.hidden && L.right.hidden);
  if (on){ L.before = [L.left.hidden, L.right.hidden]; L.left.hidden = L.right.hidden = true; }
  else { const b = L.before || [false, false]; L.left.hidden = b[0] && b[1] ? false : b[0]; L.right.hidden = b[0] && b[1] ? false : b[1]; }
  dockPlace();
}
function resetLayout(){ DOCK.layout = JSON.parse(JSON.stringify(DEFAULT_LAYOUT)); dockPlace(); toast('Layout reset'); }

function panelMenu(id, e){
  const L = DOCK.layout, s = sideOf(id);
  if (popped(id)) return cmShow(e, [
    {label: 'Back into Skyforge: left dock', icon: 'layers', run: () => popBack(id, 'menu', 'left')},
    {label: 'Back into Skyforge: right dock', icon: 'layers', run: () => popBack(id, 'menu', 'right')},
    {label: 'Back into Skyforge: float over the view', icon: 'full', run: () => popBack(id, 'menu', 'float')},
    ...(typeof popEntries === 'function' ? popEntries(id) : []),
    {label: 'Close', icon: 'x', run: () => closePanel(id)},
  ], {plain: true});
  cmShow(e, [
    {label: 'Pop out into a window of its own', icon: 'full', run: () => { if (!popOut(id)) toast('The window didn\'t open: the browser stopped it. Allow pop-ups for Skyforge and try again', 'warn', 8000); }},
    ...(typeof popEntries === 'function' ? popEntries(id) : []),
    {label: 'Dock left', icon: 'layers', run: () => dockPanel(id, 'left'), disabled: s === 'left'},
    {label: 'Dock right', icon: 'layers', run: () => dockPanel(id, 'right'), disabled: s === 'right'},
    {label: 'Float over the view', icon: 'full', run: () => floatPanel(id), disabled: !!L.float[id]},
    {label: L.folded[id] ? 'Unfold' : 'Fold', icon: 'down', run: () => foldPanel(id), disabled: !!(s && L[s].tabs)},
    {label: 'Tabs in this dock', icon: 'layers', checked: !!(s && L[s].tabs), disabled: !s, run: () => { L[s].tabs = !L[s].tabs; L[s].active = id; dockPlace(); }},
    {label: 'Close', icon: 'x', run: () => closePanel(id)},
  ], {plain: true});
}

// dragging a panel by its title: over a dock it goes in where the line shows; anywhere else it floats there
function panelDrag(id, e){
  if (e.button !== 0 || e.target.closest('button') || popped(id)) return;
  const L = DOCK.layout, p = DOCK.panels[id].el, start = {x: e.clientX, y: e.clientY};
  const pr = p.getBoundingClientRect(), off = {x: e.clientX - pr.left, y: e.clientY - pr.top};
  let moving = false, ghost = null, line = null, target = null;
  const floating = !!L.float[id];
  const mv = ev => {
    if (!moving && Math.hypot(ev.clientX - start.x, ev.clientY - start.y) < 6) return;
    if (!moving){
      moving = true;
      document.body.classList.add('dragging-panel');
      if (!floating){ ghost = document.createElement('div'); ghost.className = 'panel-ghost'; ghost.textContent = DOCK.panels[id].title; document.body.appendChild(ghost); }
      line = document.createElement('div'); line.className = 'drop-line'; document.body.appendChild(line);
    }
    target = null; line.style.display = 'none';
    for (const side of ['left', 'right']){
      const d = document.getElementById('dock-' + side);
      if (L[side].hidden) continue;
      const r = d.getBoundingClientRect();
      if (ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom){
        const kids = [...d.querySelectorAll(':scope > .panel')].filter(k => k !== p);
        let at = kids.length, y = r.bottom - 2;
        for (let n = 0; n < kids.length; n++){ const kr = kids[n].getBoundingClientRect(); if (ev.clientY < kr.top + kr.height / 2){ at = n; y = kr.top - 2; break; } }
        target = {side, at: L[side].panels.indexOf(kids[at] ? kids[at].dataset.id : null)};
        if (target.at < 0) target.at = undefined;
        Object.assign(line.style, {display: 'block', left: r.left + 'px', width: r.width + 'px', top: y + 'px'});
      }
    }
    if (floating && !target){ L.float[id].x = ev.clientX - off.x; L.float[id].y = Math.max(32, ev.clientY - off.y); p.style.left = L.float[id].x + 'px'; p.style.top = L.float[id].y + 'px'; }
    if (ghost) Object.assign(ghost.style, {left: ev.clientX + 12 + 'px', top: ev.clientY + 8 + 'px'});
  };
  const up = ev => {
    removeEventListener('pointermove', mv); removeEventListener('pointerup', up);
    document.body.classList.remove('dragging-panel');
    if (ghost) ghost.remove(); if (line) line.remove();
    try { hold.releasePointerCapture(e.pointerId); } catch (err) {}
    if (!moving) return;
    // dropped outside Skyforge's window: a window of its own there, as the Creation Kit's panels come out (the owner,
    // 3 Dec 2026: dragged off the view it "merely disappeared completely": it had floated off-screen)
    const outside = ev.clientX < 0 || ev.clientY < 0 || ev.clientX >= innerWidth || ev.clientY >= innerHeight;
    if (outside && !target && typeof popOut === 'function'){
      const w = Math.round(Math.max(320, pr.width || 340)), h = Math.round(Math.max(380, Math.min(pr.height || 520, 800)));
      if (popOut(id, {x: Math.round(ev.screenX - Math.min(Math.max(off.x, 0), 60)), y: Math.round(ev.screenY - Math.min(Math.max(off.y, 0), 20)), w, h})) return;
      toast('The window didn\'t open: the browser stopped it. Allow pop-ups for Skyforge, or use the panel\'s ⋯ › Pop out', 'warn', 8000);
    }
    // (never left where it can't be seen or grabbed)
    const keep = (x, y) => [Math.min(Math.max(0, x), Math.max(0, innerWidth - 160)), Math.min(Math.max(32, y), Math.max(32, innerHeight - 60))];
    if (target) dockPanel(id, target.side, target.at);
    else if (!floating){ const [x, y] = keep(ev.clientX - 40, ev.clientY - 14); floatPanel(id, x, y); }
    else {
      const f = L.float[id], [x, y] = keep(f.x, f.y);
      f.x = x; f.y = y; p.style.left = x + 'px'; p.style.top = y + 'px';
      dockSave();
    }
  };
  // (the pointer held by the title while dragging: the release is heard even outside Skyforge's window)
  const hold = e.currentTarget || e.target;
  try { hold.setPointerCapture(e.pointerId); } catch (err) {}
  addEventListener('pointermove', mv); addEventListener('pointerup', up);
}

// tabs that don't fit lose their icons (the others' first), then padding, then the others shrink: never a cut word
// on the tab that's showing
function dtabFit(strip){
  if (!strip || !strip.isConnected) return;
  const over = () => strip.scrollWidth > strip.clientWidth + 1;
  strip.classList.remove('tight', 'tighter', 'tightest');
  for (const c of ['tight', 'tighter', 'tightest']){
    if (!over()) return;
    strip.classList.add(c);
  }
}
new ResizeObserver(() => document.querySelectorAll('.dtabs').forEach(dtabFit)).observe(document.body);
for (const side of ['dock-left', 'dock-right']){
  const d = document.getElementById(side);
  if (d) new ResizeObserver(() => d.querySelectorAll('.dtabs').forEach(dtabFit)).observe(d);
}

// a floating panel keeps the size it's given by its corner
const DOCK_RO = new ResizeObserver(entries => {
  for (const en of entries){
    const id = en.target.dataset.id, f = DOCK.layout && DOCK.layout.float[id];
    if (f && !DOCK.layout.folded[id] && en.target.classList.contains('floating')){ f.w = en.target.offsetWidth; f.h = en.target.offsetHeight; dockSave(); }
  }
});
function dockStart(){
  DOCK.layout = dockLoad();
  for (const id of Object.keys(DOCK.panels)){
    DOCK_RO.observe(DOCK.panels[id].el);
    // (a panel the layout doesn't know yet waits closed until it's opened: none is pushed into a dock by itself)
    if (!sideOf(id) && !DOCK.layout.float[id] && !DOCK.layout.closed.includes(id) && !DOCK.layout.pop[id]) DOCK.layout.closed.push(id);
  }
  dockSplitters();
  dockPlace();
  if (typeof popRestore === 'function') popRestore();      // (the windows panels were in, open again)
}
