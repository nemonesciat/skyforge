// ---------- the right-click menu ----------
// Search first (type to find any entry), then the quick ones for what was clicked, your favourites (☆ on any entry,
// Shift+F opens them at the mouse), the last few you used, then named groups that open on hover. Arrow keys and Enter
// work; Esc closes. Entries: {label, icon, run, group, quick, key, disabled, danger, checked}.
const CM = {el: null, sub: null, entries: [], opts: {}};
const CM_GROUP_ORDER = ['Edit', 'Transform', 'Select', 'View', 'Place', 'Record', 'Go', 'Copy'];

function cmFavs(){ try { return new Set(JSON.parse(localStorage.getItem('skyforge-favs')) || []); } catch (e) { return new Set(); } }
function cmRecent(){ try { return JSON.parse(localStorage.getItem('skyforge-recent')) || []; } catch (e) { return []; } }
function cmUsed(label){
  const r = cmRecent().filter(x => x !== label); r.unshift(label);
  localStorage.setItem('skyforge-recent', JSON.stringify(r.slice(0, 8)));
}
function cmToggleFav(label){
  const f = cmFavs(); f.has(label) ? f.delete(label) : f.add(label);
  localStorage.setItem('skyforge-favs', JSON.stringify([...f]));
  toast((f.has(label) ? 'Added to' : 'Taken from') + ' favourites: ' + label);
}

function cmClose(){
  if (CM.el){ CM.el.remove(); CM.el = null; }
  if (CM.sub){ CM.sub.remove(); CM.sub = null; }
  removeEventListener('pointerdown', cmOutside, true);
  removeEventListener('keydown', cmKey, true);
}
function cmOutside(e){ if (CM.el && !CM.el.contains(e.target) && !(CM.sub && CM.sub.contains(e.target))) cmClose(); }

function cmRow(en, fav){
  const r = document.createElement('div');
  r.className = 'cm-row' + (en.disabled ? ' off' : '') + (en.danger ? ' danger' : '');
  r.innerHTML = `${icon(en.icon || 'dots')}<span class="cm-l"></span>${en.checked !== undefined ? `<span class="cm-c">${en.checked ? icon('check') : ''}</span>` : ''}` +
    `<span class="cm-k">${esc(en.key || '')}</span>` + (fav ? `<button class="cm-star${cmFavs().has(en.label) ? ' on' : ''}" title="Favourite (Shift+F opens them)">${icon('star')}</button>` : '');
  r.querySelector('.cm-l').textContent = en.label;
  // (what it does, as the menu bar says it: the same entries' descriptions (menutips.js); the audit's L1)
  const tip = en.hint || (typeof menuTip === 'function' ? menuTip(en.label, en) || menuTip(String(en.label).replace(/…$/, '') + '…') : '');
  if (tip) r.title = tip;
  r.dataset.label = en.label; if (en.key) r.dataset.key = en.key;
  r.onclick = e => {
    if (e.target.closest('.cm-star')){ e.stopPropagation(); cmToggleFav(en.label); e.target.closest('.cm-star').classList.toggle('on'); return; }
    if (en.disabled) return;
    if (en.stay){
      // (an on/off entry in a list of them (the Markers list): the menu stays open and is drawn again as it now
      // stands, so several can be ticked in a row. A tester, 30 Nov 2026: "closing the windows ... each time")
      e.stopPropagation(); cmUsed(en.label);
      try { const p = en.run(); if (p && p.catch) p.catch(fail); } catch (err) { fail(err); }
      if (en.reopen) en.reopen();
      return;
    }
    cmClose(); cmUsed(en.label);
    try { const p = en.run(); if (p && p.catch) p.catch(fail); } catch (err) { fail(err); }
  };
  r.onmouseenter = () => { if (CM.sub && !CM.sub.contains(r)){ CM.sub.remove(); CM.sub = null; } cmMark(r); };
  return r;
}
function cmMark(r){
  const box = r.parentElement;
  for (const x of box.querySelectorAll('.cm-row.hi, .cm-grp.hi')) x.classList.remove('hi');
  r.classList.add('hi');
}
function cmSection(box, title){ const h = document.createElement('div'); h.className = 'cm-h'; h.textContent = title; box.appendChild(h); }

function cmPlace(el, x, y){
  document.body.appendChild(el);
  const r = el.getBoundingClientRect();
  el.style.left = Math.max(4, Math.min(x, innerWidth - r.width - 4)) + 'px';
  el.style.top = Math.max(4, Math.min(y, innerHeight - r.height - 4)) + 'px';
}

function cmBuild(list){
  const box = CM.el.querySelector('.cm-list');
  box.innerHTML = '';
  const q = (CM.el.querySelector('.cm-q') || {}).value;
  const plain = CM.opts.plain;
  if (q){
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const hit = list.filter(en => words.every(w => (en.label + ' ' + (en.group || '')).toLowerCase().includes(w)));
    if (!hit.length){ box.innerHTML = '<div class="cm-none">Nothing called that here</div>'; return; }
    for (const en of hit) box.appendChild(cmRow(en, true));
    cmMark(box.querySelector('.cm-row'));
    return;
  }
  if (plain){ for (const en of list) box.appendChild(cmRow(en, false)); return; }
  const favs = cmFavs(), recent = cmRecent();
  const quick = list.filter(en => en.quick);
  for (const en of quick) box.appendChild(cmRow(en, true));
  const fav = list.filter(en => favs.has(en.label) && !en.quick);
  if (fav.length){ cmSection(box, 'Favourites'); for (const en of fav) box.appendChild(cmRow(en, true)); }
  const rec = recent.map(l => list.find(en => en.label === l && !en.quick && !favs.has(l))).filter(Boolean).slice(0, 3);
  if (rec.length){ cmSection(box, 'Recent'); for (const en of rec) box.appendChild(cmRow(en, true)); }
  const groups = [...new Set(list.filter(en => en.group).map(en => en.group))]
    .sort((a, b) => (CM_GROUP_ORDER.indexOf(a) + 99) % 99 - (CM_GROUP_ORDER.indexOf(b) + 99) % 99);
  if (groups.length && (quick.length || fav.length || rec.length)) box.appendChild(Object.assign(document.createElement('div'), {className: 'cm-sep'}));
  for (const g of groups){
    const items = list.filter(en => en.group === g);
    const r = document.createElement('div');
    r.className = 'cm-grp';
    r.innerHTML = `${icon(items[0].gicon || 'dots')}<span class="cm-l"></span><span class="cm-k">${items.length}</span>${icon('chev', 'cm-chev')}`;
    r.querySelector('.cm-l').textContent = g;
    const open = () => {
      cmMark(r);
      if (CM.sub && CM.sub.dataset.g === g) return;
      if (CM.sub) CM.sub.remove();
      CM.sub = document.createElement('div');
      CM.sub.className = 'cm sub'; CM.sub.dataset.g = g;
      const sl = document.createElement('div'); sl.className = 'cm-list';
      for (const en of items) sl.appendChild(cmRow(en, true));
      CM.sub.appendChild(sl);
      const rr = r.getBoundingClientRect();
      cmPlace(CM.sub, rr.right - 2, rr.top - 5);
      if (CM.sub.getBoundingClientRect().left < rr.right - 10) CM.sub.style.left = Math.max(4, rr.left - CM.sub.offsetWidth + 2) + 'px';
    };
    r.onmouseenter = open; r.onclick = open;
    box.appendChild(r);
  }
  for (const en of list.filter(en => !en.group && !en.quick && !favs.has(en.label) && !rec.includes(en))) box.appendChild(cmRow(en, true));
}

// open a menu at the mouse (or at {clientX, clientY})
function cmShow(e, entries, opts){
  cmClose();
  CM.entries = entries; CM.opts = opts || {};
  CM.el = document.createElement('div');
  CM.el.className = 'cm' + (CM.opts.plain ? ' plain' : '');
  CM.el.innerHTML = (CM.opts.title ? `<div class="cm-title"></div>` : '') +
    (CM.opts.plain ? '' : `<div class="cm-s">${icon('search')}<input class="cm-q" placeholder="Search…" spellcheck="false"></div>`) + '<div class="cm-list"></div>';
  if (CM.opts.title) CM.el.querySelector('.cm-title').textContent = CM.opts.title;
  cmBuild(entries);
  cmPlace(CM.el, e.clientX, e.clientY);
  const q = CM.el.querySelector('.cm-q');
  if (q){ q.oninput = () => { if (CM.sub){ CM.sub.remove(); CM.sub = null; } cmBuild(entries); }; setTimeout(() => q.focus(), 0); }
  addEventListener('pointerdown', cmOutside, true);
  addEventListener('keydown', cmKey, true);
}
function cmKey(e){
  if (!CM.el) return;
  const box = CM.sub && CM.sub.querySelector('.hi') ? CM.sub.querySelector('.cm-list') : CM.el.querySelector('.cm-list');
  const rows = [...box.querySelectorAll('.cm-row:not(.off), .cm-grp')];
  const at = rows.findIndex(r => r.classList.contains('hi'));
  if (e.key === 'Escape'){ e.preventDefault(); e.stopPropagation(); cmClose(); }
  else if (e.key === 'ArrowDown' || e.key === 'ArrowUp'){
    e.preventDefault();
    const n = rows[(at + (e.key === 'ArrowDown' ? 1 : rows.length - 1)) % rows.length];
    if (n){ cmMark(n); n.scrollIntoView({block: 'nearest'}); }
  } else if (e.key === 'ArrowRight' && at >= 0 && rows[at].classList.contains('cm-grp')){
    e.preventDefault(); rows[at].onclick(); const f = CM.sub && CM.sub.querySelector('.cm-row'); if (f) cmMark(f);
  } else if (e.key === 'ArrowLeft' && CM.sub){ e.preventDefault(); CM.sub.remove(); CM.sub = null; }
  else if (e.key === 'Enter' && at >= 0){ e.preventDefault(); rows[at].click(); }
}
// favourites only, for Shift+F (entries for what's under the mouse or selected)
function cmFavourites(e, entries){
  const favs = cmFavs(), list = entries.filter(en => favs.has(en.label));
  if (!list.length){ toast('No favourites here yet: hover an entry in a right-click menu and press its star'); return; }
  cmShow(e, list, {plain: true, title: 'Favourites'});
}

// no browser menu (Back, Reload, Print…) anywhere in Skyforge (as in MWWS). The Render Window opens its menu as the
// button comes up, so the browser's right-click lands on that new menu, not the view. Text boxes and selected text
// keep it, for Copy and Paste.
document.addEventListener('contextmenu', e => {
  const t = e.target;
  if (t.closest && t.closest('input, textarea, select, [contenteditable=""], [contenteditable="true"]')) return;
  const s = getSelection();
  if (s && !s.isCollapsed && String(s).trim()) return;
  e.preventDefault();
});
