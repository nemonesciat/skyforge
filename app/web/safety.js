// ---------- ways back from what can go wrong by hand (the owner, 29 Nov 2026: "consider all things a human could want
// to do, or accidentally do, that they can't simply script back into being right") ----------
// - Windows (floating panels, the character sheet, the Ground and Land cards) are kept where their title can be grabbed:
//   after the window gets smaller, or a saved place from a bigger screen, they're brought back into view.
// - "Your own" theme can't make the writing unreadable: text that wouldn't show against the background is changed to
//   white or black (said once), so the menus to fix it can always be read.
// - Things hidden (H) are said in the status bar, with Show them.
// - Lost in the view: View › Back to the start (Home) stands you where the place opens.
// - The page can't be zoomed by accident (Ctrl+wheel, Ctrl +/-): Preferences › Text size does that; Ctrl+0 still
//   puts a zoom back.

// ---- windows into view ----
function windowsIntoView(){
  const W_ = innerWidth, H_ = innerHeight;
  const fit = (el, setXY) => {
    // (shown at all: offsetParent is always null for a fixed window, so the box itself is asked)
    if (!el || !el.isConnected || !el.getClientRects().length) return;
    const r = el.getBoundingClientRect();
    let x = r.left, y = r.top;
    if (r.width > W_) el.style.width = (W_ - 20) + 'px';
    if (r.height > H_ - 40) el.style.height = (H_ - 60) + 'px';
    // (the whole window in view where it fits; a bigger one with its title row in view)
    const w = Math.min(r.width, W_ - 20), h = Math.min(r.height, H_ - 60);
    x = Math.min(Math.max(x, 0), Math.max(0, W_ - w));
    y = Math.min(Math.max(y, 34), Math.max(34, H_ - h - 26));
    if (x !== r.left || y !== r.top) setXY(x, y);
  };
  if (typeof DOCK !== 'undefined' && DOCK.layout){
    let moved = false;
    for (const [id, f] of Object.entries(DOCK.layout.float)){
      const p = DOCK.panels[id];
      if (!p) continue;
      fit(p.el, (x, y) => { f.x = x; f.y = y; p.el.style.left = x + 'px'; p.el.style.top = y + 'px'; moved = true; });
    }
    if (moved) dockSave();
  }
  if (typeof CS !== 'undefined' && CS.el && !CS.docked)
    fit(CS.el, (x, y) => { CS.el.style.left = x + 'px'; CS.el.style.top = y + 'px'; if (typeof csSave === 'function') csSave(); });
  if (typeof CP !== 'undefined' && CP.el && !CP.docked)
    fit(CP.el, (x, y) => { CP.el.style.left = x + 'px'; CP.el.style.top = y + 'px'; if (typeof cpSave === 'function') cpSave(); });
  if (typeof CARDWIN !== 'undefined')
    for (const w of Object.values(CARDWIN)){
      if (w.docked) continue;
      const home = w.home.getBoundingClientRect();
      fit(w.el, (x, y) => { w.el.style.left = Math.max(0, x - home.left) + 'px'; w.el.style.top = Math.max(0, y - home.top) + 'px'; w.el.style.right = 'auto'; });
    }
}

// ---- the own theme stays readable ----
function hexRgb(c){
  c = (c || '').trim();
  const m = /^#?([0-9a-f]{6})$/i.exec(c) || /^#?([0-9a-f]{3})$/i.exec(c);
  if (!m) return null;
  const h = m[1].length === 3 ? m[1].split('').map(x => x + x).join('') : m[1];
  return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
}
function luminance(rgb){
  const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]);
}
function contrast(a, b){
  const la = luminance(a), lb = luminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}
function themeReadable(){
  const p = typeof themePrefs === 'function' ? themePrefs() : {};
  if (p.theme !== 'own' || !p.own) return;
  const t = Object.assign({}, THEMES.frost, p.own);
  const text = hexRgb(t.text), backs = ['bg', 'panel', 'panel2'].map(k => hexRgb(t[k])).filter(Boolean);
  if (!text || !backs.length) return;
  if (Math.min(...backs.map(b => contrast(text, b))) >= 3) return;
  // (white or black, whichever shows better against the darkest and lightest of the backgrounds)
  const best = ['#ffffff', '#000000'].map(c => [c, Math.min(...backs.map(b => contrast(hexRgb(c), b)))]).sort((a, b) => b[1] - a[1])[0][0];
  const own = Object.assign({}, p.own, {text: best});
  setTheme({theme: 'own', own});
  toast('Your own theme\'s writing couldn\'t be read against its background: it\'s ' + (best === '#ffffff' ? 'white' : 'black') + ' now (Preferences › Your own)', 'warn', 8000);
}

// ---- hidden things said ----
function hiddenNote(){
  const el = document.getElementById('st-hidden');
  if (!el) return;
  const n = W && W.hidden ? W.hidden.size : 0;
  el.style.display = n ? '' : 'none';
  if (n) el.innerHTML = `${icon('ghost')}${n} hidden <a>Show</a>`;
}

// ---- back to the start of the place ----
function backToStart(){
  if (!S.openCell || !W.cell || typeof standAt !== 'function'){ toast('Open a place first'); return; }
  standAt(typeof arrival === 'function' ? arrival(W.cell) : null);
  toast('Back where ' + (S.openName || 'this place') + ' opens');
}

{
  // (status bar: hidden things, beside what's selected)
  const st = document.getElementById('status'), sel = document.getElementById('st-sel');
  if (st && !document.getElementById('st-hidden')){
    const el = document.createElement('span');
    el.id = 'st-hidden';
    el.title = 'Things hidden with H stay hidden until shown again (Shift+H)';
    el.style.display = 'none';
    el.onclick = () => { if (typeof showHidden === 'function') showHidden(); hiddenNote(); };
    st.insertBefore(el, sel ? sel.nextSibling : null);
  }
  setInterval(hiddenNote, 700);
  // (windows into view: now, after the layout's drawn, and whenever the window changes size)
  addEventListener('resize', () => { clearTimeout(windowsIntoView.t); windowsIntoView.t = setTimeout(windowsIntoView, 250); });
  addEventListener('load', () => setTimeout(windowsIntoView, 500));
  setTimeout(windowsIntoView, 1500);
  // (the own theme: checked now and after every change)
  themeReadable();
  if (typeof setTheme === 'function'){
    const _set = setTheme;
    setTheme = (...a) => { const r = _set(...a); if (!setTheme.inside){ setTheme.inside = true; try { themeReadable(); } finally { setTheme.inside = false; } } return r; };
  }
  // (no page zoom by accident: Ctrl+0 still undoes one)
  addEventListener('wheel', e => { if (e.ctrlKey) e.preventDefault(); }, {passive: false, capture: true});
  addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && ['+', '=', '-', '_'].includes(e.key)){
      e.preventDefault();
      toast('The page doesn\'t zoom: Preferences › Text size makes the writing bigger or smaller');
    }
  }, true);
  // (View › Back to the start, Home; right-click › View)
  const view = MENUS.find(m => m[0] === 'View');
  if (view){
    const at = view[1].findIndex(x => x && x.label === 'Reset layout');
    view[1].splice(at >= 0 ? at + 1 : view[1].length, 0, {label: 'Back to the start of this place', key: 'Home', run: backToStart, off: () => !S.openCell});
  }
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Back to the start of this place', icon: 'door', group: 'View', key: 'Home', run: backToStart});
    return E;
  };
  const keys = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Getting around');
  if (keys) keys[1].push(['Home', 'Back to the start of this place']);
  addEventListener('keydown', e => {
    if (e.key !== 'Home' || e.ctrlKey || e.altKey || e.metaKey || typing(e) || document.querySelector('.dlg-back')) return;
    e.preventDefault(); backToStart();
  });
}
