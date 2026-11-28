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
  bar.appendChild(TB.more);
  TB.pop = Object.assign(document.createElement('div'), {className: 'tb-pop'});
  $('render').appendChild(TB.pop);
  TB.more.onclick = e => { e.stopPropagation(); TB.pop.classList.toggle('on'); };
  addEventListener('pointerdown', e => { if (!TB.pop.contains(e.target) && e.target !== TB.more && !TB.more.contains(e.target)) TB.pop.classList.remove('on'); });
}
function tbFit(){
  const bar = $('toolbar');
  for (const g of [...TB.pop.children]) bar.insertBefore(g, TB.more);
  // (groups added by other files sit after the more button: keep it last)
  bar.appendChild(TB.more);
  TB.more.style.display = 'none';
  if (bar.scrollWidth <= bar.clientWidth + 1) return;
  TB.more.style.display = '';
  const gs = [...bar.querySelectorAll(':scope > .tgrp')];
  for (let i = gs.length - 1; i >= 2 && bar.scrollWidth > bar.clientWidth + 1; i--) TB.pop.prepend(gs[i]);
}
new ResizeObserver(() => tbFit()).observe($('render'));
addEventListener('load', () => setTimeout(tbFit, 50));
setTimeout(tbFit, 500);

// ---------- the Object Window: a type picker and recent types above the list ----------
const OT_KEY = 'skyforge-recent-types';
const OT_START = ['NPC_', 'WEAP', 'ARMO', 'MISC', 'CONT', 'STAT', 'FURN', 'LIGH'];
function otRecent(){ try { return JSON.parse(localStorage.getItem(OT_KEY)) || OT_START; } catch (e) { return OT_START; } }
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
    otRecent().filter(t => t !== S.kind && $('obj-tree').querySelector(`.kind[data-type="${t}"]`)).slice(0, 8)
      .map(t => `<button class="ot-chip" data-type="${t}">${esc(otLabel(t).name)}</button>`).join('');
  $('ot-pick').onclick = e => { e.stopPropagation(); $('obj-tree').classList.toggle('open'); };
  for (const c of bar.querySelectorAll('.ot-chip')) c.onclick = () => showKind(c.dataset.type);
}
{
  const _show = showKind;
  showKind = async type => {
    $('obj-tree').classList.remove('open');
    const r = otRecent().filter(t => t !== type);
    r.unshift(type);
    localStorage.setItem(OT_KEY, JSON.stringify(r.slice(0, 12)));
    const got = await _show(type);
    otDraw();
    return got;
  };
  const _tree = drawTree;
  drawTree = tree => { _tree(tree); otDraw(); };
  addEventListener('pointerdown', e => {
    const t = $('obj-tree');
    if (t.classList.contains('open') && !t.contains(e.target) && !e.target.closest('#ot-pick')) t.classList.remove('open');
  });
  addEventListener('keydown', e => { if (e.key === 'Escape') $('obj-tree').classList.remove('open'); });
  otDraw();
}
