// ---------- card windows: every card over the Render Window moves, resizes, closes and docks (the owner, 29 Nov 2026:
// "windows should be moveable, closeable, dockable, and resizeable") ----------
// cardWindow(el, id, title, icon): the card drags by its title row (.gb-h), resizes from its corner, and remembers both
// (localStorage 'skyforge-win-<id>'); a button with data-win="dock" in its title row docks it into the right dock as a
// panel (tabbed, floated or closed like any other) and back. The card's own close still closes it (docked: the panel
// goes too); opened again, it comes back where it was, docked or not.
const CARDWIN = {};

function cardWindow(el, id, title, ico, close){
  const key = 'skyforge-win-' + id;
  const w = CARDWIN[id] = {el, id, title, ico, home: el.parentNode, docked: false, side: 'right', close};
  let st = {};
  try { st = JSON.parse(localStorage.getItem(key) || '{}'); } catch (e) {}
  // (a size is kept only when the user gave it: the corner grip sets the card's own width and height. One the page
  // forced on it (a narrow window squeezing a card that is min(970px, 100vw - 20px)) is never kept: kept, it came
  // back that small at every size after, Model Maker's view a strip (10 Dec 2026))
  const px = v => (/^\d+(\.\d+)?px$/.test(v || '') ? Math.round(parseFloat(v)) : 0);
  const save = () => {
    if (w.docked) return;
    const sw = px(el.style.width), sh = px(el.style.height);
    localStorage.setItem(key, JSON.stringify(Object.assign({x: el.offsetLeft, y: el.offsetTop, docked: false,
                                                            moved: !!w.moved, v: 2}, sw ? {w: sw} : {}, sh ? {h: sh} : {})));
  };
  el.classList.add('cardwin');
  if (st.moved){
    w.moved = true;
    Object.assign(el.style, {left: st.x + 'px', top: st.y + 'px', right: 'auto'});
  }
  if (st.v === 2){
    if (st.w) el.style.width = st.w + 'px';
    if (st.h) el.style.height = st.h + 'px';
  } else if (st.w || st.h){
    // (kept before sizes were told apart: it may be a squeezed one. Used only where it's no smaller than the card's
    // own size, measured the first time the card shows)
    w.oldSize = {w: st.w || 0, h: st.h || 0};
  }
  // (dragged by its title row, kept inside the Render Window)
  el.addEventListener('pointerdown', e => {
    const h = e.target.closest('.gb-h');
    if (!h || w.docked || e.target.closest('button, input, select, textarea, a')) return;
    e.preventDefault();
    const box = w.home.getBoundingClientRect(), r = el.getBoundingClientRect(), x0 = e.clientX, y0 = e.clientY;
    const mv = ev => {
      const x = Math.max(0, Math.min(box.width - 60, r.left - box.left + ev.clientX - x0));
      const y = Math.max(0, Math.min(box.height - 30, r.top - box.top + ev.clientY - y0));
      Object.assign(el.style, {left: x + 'px', top: y + 'px', right: 'auto'});
    };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); w.moved = true; save(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  });
  el.addEventListener('click', e => {
    const b = e.target.closest('[data-win="dock"]');
    if (b){ e.stopPropagation(); cardDock(id, !w.docked); }
  });
  new ResizeObserver(() => {
    if (!el.classList.contains('on') || !el.offsetWidth) return;
    if (w.oldSize){
      const o = w.oldSize;
      w.oldSize = null;
      if (o.w && o.w >= el.offsetWidth) el.style.width = o.w + 'px';
      if (o.h && o.h >= el.offsetHeight) el.style.height = o.h + 'px';
    }
    save();
  }).observe(el);
  // (docked: the panel shows while the card is on, and goes when the card's own close turns it off. A hidden card
  // waits at home, never out of the page: its own code finds it by its id; once, a closed panel took it away and the
  // toolbar button couldn't show it again)
  new MutationObserver(() => {
    if (!w.docked) return;
    const on = el.classList.contains('on');
    if (on && el.parentNode === w.home) cardShowDocked(w);
    if (!on && el.parentNode !== w.home){
      w.side = sideOf(id) || w.side;
      w.home.appendChild(el);
      if (DOCK.panels[id] && !DOCK.layout.closed.includes(id)) closePanel(id);
    }
  }).observe(el, {attributes: true, attributeFilter: ['class']});
  if (st.docked || localStorage.getItem(key + '-docked') === '1') cardDock(id, true, true);
}

function cardShowDocked(w){
  DOCK.panels[w.id].el.querySelector('.cw-hold').appendChild(w.el);
  openPanel(w.id, {side: w.side || 'right'});              // (the first time; then where it was closed)
}

// (the panel closed from its own menu: the card closes as its own close button would)
{
  const _close = closePanel;
  closePanel = id => {
    const w = CARDWIN[id];
    if (w && w.docked && w.el.parentNode !== w.home){
      w.side = sideOf(id) || w.side;
      w.home.appendChild(w.el);
      _close(id);
      if (w.el.classList.contains('on') && w.close) w.close();
      return;
    }
    _close(id);
  };
}

function cardDock(id, on, quiet){
  const w = CARDWIN[id];
  if (!w) return;
  localStorage.setItem('skyforge-win-' + id + '-docked', on ? '1' : '0');
  w.docked = !!on;
  if (on){
    if (!DOCK.panels[id]){
      const hold = document.createElement('div');
      hold.className = 'cw-hold';
      panel(id, w.title, w.ico, hold);
    }
    w.el.classList.add('cw-docked');
    if (w.el.classList.contains('on')) cardShowDocked(w);
    else if (!DOCK.layout.closed.includes(id)) closePanel(id);
  } else {
    w.el.classList.remove('cw-docked');
    if (w.el.parentNode !== w.home){
      w.side = sideOf(id) || w.side;
      w.home.appendChild(w.el);
      if (DOCK.panels[id]) DOCK.layout.closed.includes(id) || closePanel(id);
    }
  }
  for (const b of w.el.querySelectorAll('[data-win="dock"]')) b.title = cardDockTip(id);
  if (!quiet) toast(on ? w.title + ' docked: its tab is in the right dock' : w.title + ' is a window over the view again');
}

function cardDockTip(id){ return CARDWIN[id] && CARDWIN[id].docked ? 'Undock: a window over the view' : 'Dock: into the right dock, as a panel'; }
function cardDockBtn(id){ return `<button class="ib" data-win="dock" title="${cardDockTip(id)}">${icon('layers')}</button>`; }
