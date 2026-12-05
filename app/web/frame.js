// ---------- the frame: the toolbar docked along the Render Window's top, its overflow, the Object Window's types ----
// (after MWWS: one 36px bar that never wraps; groups that don't fit go into ⋯, last ones first. The Object Window's
// record types are a picker and recent chips above a list as wide as the panel, not a column beside it.)
const TB = {more: null, pop: null};
{
  const bar = $('toolbar');
  const groups = [...bar.querySelectorAll(':scope > .tgrp')];
  const view = groups.find(g => g.querySelector('#t-map'));
  if (view) view.classList.add('right');           // (the view's own: pushed to the right, as MWWS's)
  TB.more = Object.assign(document.createElement('button'), {className: 'tb tb-more', title: 'More tools', innerHTML: icon('dots')});
  bar.insertBefore(TB.more, view || null);
  TB.pop = Object.assign(document.createElement('div'), {className: 'tb-pop'});
  $('render').appendChild(TB.pop);
  TB.more.onclick = e => {
    e.stopPropagation();
    const r = TB.more.getBoundingClientRect(), box = $('render').getBoundingClientRect();
    TB.pop.classList.toggle('on');
    // (under the ⋯ itself, starting at its left edge; kept inside the Render Window)
    const w = TB.pop.offsetWidth;
    TB.pop.style.right = 'auto';
    TB.pop.style.left = Math.max(6, Math.min(r.left - box.left - 4, box.width - w - 6)) + 'px';
  };
  addEventListener('pointerdown', e => { if (!TB.pop.contains(e.target) && e.target !== TB.more && !TB.more.contains(e.target)) TB.pop.classList.remove('on'); });
}
// The view's group and Play (.right, .keep) always stay on the bar at the right; the editing groups before them go
// into ⋯ when there's no room, the last first, and come back in their own order.
function tbFit(){
  const bar = $('toolbar');
  const right = document.querySelector('#toolbar > .tgrp.right, .tb-pop > .tgrp.right');
  for (const g of [...TB.pop.children].sort((a, b) => a.dataset.tbi - b.dataset.tbi)) bar.insertBefore(g, TB.more);
  bar.insertBefore(TB.more, right || null);
  const gs = [...bar.querySelectorAll(':scope > .tgrp')].filter(g => !g.classList.contains('right') && !g.classList.contains('keep'));
  gs.forEach((g, i) => { g.dataset.tbi = i; });
  TB.more.style.display = 'none';
  TB.pop.classList.remove('on');
  const room = () => bar.scrollWidth <= bar.clientWidth + 1;
  if (room()) return;
  TB.more.style.display = '';
  // (in their order, each that still fits stays: a wide group going into ⋯ doesn't take the small ones after it along)
  for (const g of gs.slice(1)) TB.pop.appendChild(g);
  for (const g of gs.slice(1)){
    bar.insertBefore(g, TB.more);
    if (!room()) TB.pop.appendChild(g);
  }
  // (a very narrow Render Window: the view's group goes in too, then the first; Play itself always stays)
  for (const g of [right, gs[0]]) if (g && !room()){ g.dataset.tbi = g === right ? 99 : 0; TB.pop.appendChild(g); }
  for (const g of [...TB.pop.children].sort((a, b) => a.dataset.tbi - b.dataset.tbi)) TB.pop.appendChild(g);
}
new ResizeObserver(() => tbFit()).observe($('render'));
addEventListener('load', () => setTimeout(tbFit, 50));
setTimeout(tbFit, 500);

// ---------- the Object Window: a type picker and recent types above the list ----------
const OT_KEY = 'skyforge-recent-types';
const OT_START = ['NPC_', 'WEAP', 'ARMO', 'MISC', 'CONT', 'STAT', 'DOOR', 'FURN', 'LIGH'];
function otRecent(){
  let r; try { r = JSON.parse(localStorage.getItem(OT_KEY)) || OT_START; } catch (e) { r = OT_START; }
  // (Door is always among them: placing a door is half of making a place; it was hidden from anyone with a list already)
  return r.includes('DOOR') ? r : r.slice(0, 5).concat(['DOOR'], r.slice(5));
}
function otLabel(type){
  const el = $('obj-tree').querySelector(`.kind[data-type="${type}"]`);
  return el ? {name: el.querySelector('span').textContent, n: el.querySelector('.n').textContent} : {name: type, n: ''};
}
function otDraw(){
  const bar = $('ot-bar');
  if (!bar) return;
  const cur = S.kind ? otLabel(S.kind) : null;
  bar.innerHTML = `<button class="ot-pick" id="ot-pick" title="All kinds of record">${icon('cube')}<b>${cur ? esc(cur.name) : 'Choose a kind'}</b>` +
    `${cur && cur.n ? `<em>${esc(cur.n)}</em>` : ''}${icon('down')}</button>` +
    (S.kind ? '<button class="ot-chip" data-all="1" title="Search every kind of record with the filter">All kinds</button>' : '') +
    otRecent().filter(t => t !== S.kind && $('obj-tree').querySelector(`.kind[data-type="${t}"]`)).slice(0, 8)
      .map(t => `<button class="ot-chip" data-type="${t}" title="${esc(otLabel(t).name)} (${t}): a kind you used lately. A click lists every record of it">${esc(otLabel(t).name)}</button>`).join('');
  $('ot-pick').onclick = e => { e.stopPropagation(); otOpen(!$('obj-tree').classList.contains('open')); };
  for (const c of bar.querySelectorAll('.ot-chip')) c.onclick = () => c.dataset.all ? showAllKinds() : showKind(c.dataset.type);
  otTrim();
}
// the picker's groups fold by their header (a tester, 29 Nov 2026: "much cleaner under drop downs"), which ones are
// open remembered; all folded at first. Find a kind looks in every group, folded or not, opening those with a match.
const OT_OPEN = 'skyforge-kind-groups';
function otOpenGroups(){ try { return new Set(JSON.parse(localStorage.getItem(OT_OPEN)) || []); } catch (e) { return new Set(); } }
function otFold(){
  const open = otOpenGroups(), q = $('ot-q').value.trim().toLowerCase();
  for (const g of $('obj-kinds').querySelectorAll('.otg')){
    let hits = 0;
    for (const k of g.querySelectorAll('.kind')){
      const hit = !q || (k.title + ' ' + k.dataset.type).toLowerCase().includes(q);
      k.classList.toggle('gone', !hit); hits += hit;
    }
    g.classList.toggle('gone', !!q && !hits);
    g.classList.toggle('folded', !q && !open.has(g.dataset.g));
  }
  $('obj-kinds').classList.toggle('finding', !!q);
}
function otOpen(on){
  $('obj-tree').classList.toggle('open', on);
  if (on){ $('ot-q').value = ''; otFold(); setTimeout(() => $('ot-q').focus(), 0); }
}
$('obj-kinds').addEventListener('click', e => {
  const h = e.target.closest('.grp'); if (!h || $('ot-q').value.trim()) return;
  const open = otOpenGroups(), g = h.parentElement.dataset.g;
  if (open.has(g)) open.delete(g); else open.add(g);
  localStorage.setItem(OT_OPEN, JSON.stringify([...open]));
  otFold();
});
$('ot-q').oninput = otFold;
$('ot-q').onkeydown = e => {
  if (e.key === 'Enter'){ const k = $('obj-kinds').querySelector('.kind:not(.gone)'); if (k) showKind(k.dataset.type); }
  if (e.key === 'Escape' && $('ot-q').value){ e.stopPropagation(); $('ot-q').value = ''; otFold(); }
};

// at most two rows of chips, whatever the panel's width (the rest are in the picker)
function otTrim(){
  const bar = $('ot-bar');
  if (!bar || !bar.offsetParent) return;
  const chips = [...bar.querySelectorAll('.ot-chip')];
  chips.forEach(c => { c.style.display = ''; });
  const tops = [...new Set([$('ot-pick'), ...chips].map(c => c.offsetTop))].sort((a, b) => a - b);
  if (tops.length > 2) chips.forEach(c => { if (c.offsetTop > tops[1]) c.style.display = 'none'; });
}
{
  const ro = new ResizeObserver(() => otTrim());
  for (const id of ['dock-left', 'dock-right']) ro.observe($(id));
}
{
  const _show = showKind;
  showKind = async type => {
    if ($('obj-tree')) $('obj-tree').classList.remove('open');
    const r = otRecent().filter(t => t !== type);
    r.unshift(type);
    localStorage.setItem(OT_KEY, JSON.stringify(r.slice(0, 12)));
    const got = await _show(type);
    otDraw();
    return got;
  };
  const _tree = drawTree;
  drawTree = tree => { _tree(tree); otFold(); otDraw(); };
  addEventListener('pointerdown', e => {
    const t = $('obj-tree');
    if (t && t.classList.contains('open') && !t.contains(e.target) && !e.target.closest('#ot-pick')) t.classList.remove('open');
  });
  // (the Object Window may be closed: its picker isn't in the page then; Escape threw on every press)
  addEventListener('keydown', e => { if (e.key === 'Escape' && $('obj-tree')) $('obj-tree').classList.remove('open'); });
  otDraw();
}

// ---------- showing a record brings its tab forward (a dock of tabs on Changes or Health would hide it) ----------
// (but not when the click that led to it was in another panel of the dock: picking rows in Changes, Groups or Health
// selected the thing and then took the user away from the list they were working down. A tester, 30 Nov 2026: "left
// click select item the change windows will stay ... right click will move to record window". The record is still
// shown behind; Open the record (right-click) brings it forward)
// (the panel is noted as the click lands: a list that redraws as the selection changes (Groups) has taken the clicked
// row out of the page by the time showRecord asks, and Record jumped forward (a tester, 3 Dec 2026))
let FR_DOWN = {el: null, t: 0, pan: null};
addEventListener('pointerdown', e => { const p = e.target.closest && e.target.closest('section.panel'); FR_DOWN = {el: e.target, t: performance.now(), pan: p ? p.dataset.id : null}; }, true);
function frFromOtherPanel(){
  // (a panel in the same tab strip as Record: switching would hide what was clicked. The Object Window in the other
  // dock still brings the Record tab forward, as it hides nothing)
  const el = FR_DOWN.el;
  if (!el || performance.now() - FR_DOWN.t > 15000 || !el.closest) return false;   // (a row may open its place first)
  const id = FR_DOWN.pan;
  return !!id && id !== 'record' && !!sideOf(id) && sideOf(id) === sideOf('record');
}
{
  const _show = showRecord;
  showRecord = async (key, ...rest) => {
    const s = key && sideOf('record'), L = DOCK.layout;
    if (s && L[s].tabs && L[s].active !== 'record' && !frFromOtherPanel()){ L[s].active = 'record'; dockPlace(); dockSave(); }
    return _show(key, ...rest);
  };
}
