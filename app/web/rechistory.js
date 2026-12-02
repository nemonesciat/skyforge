// Record panel: Back and Forward (a tester, 2 Dec 2026: "it would be pretty convenient to edit multiple records").
// Every record or placed thing the panel shows is remembered as a browser does: Back (Alt+←) and Forward (Alt+→),
// buttons at the head of the panel; the keys work while the mouse is over the panel or you're in it (elsewhere Alt+←
// stays "back to the last place"). Showing the same one again (after an edit) isn't a step. Loaded after frame.js, so
// this is the outermost showRecord.
const RECH = {back: [], fwd: [], now: null, nav: false};
(() => {
  const _show = showRecord;
  showRecord = async function(key, thing, ...rest){
    if (!RECH.nav && key && (!RECH.now || RECH.now.key !== key)){
      if (RECH.now){ RECH.back.push(RECH.now); if (RECH.back.length > 50) RECH.back.shift(); }
      RECH.fwd = [];
    }
    if (key) RECH.now = {key, thing};
    const r = await _show.call(this, key, thing, ...rest);
    rhButtons();
    return r;
  };
})();
function rhThing(h){ const g = W.byKey && W.byKey.get(h.key); return g ? g.userData.thing : h.thing; }
async function rhGo(from, to){
  if (!from.length) return;
  const h = from.pop();
  if (RECH.now) to.push(RECH.now);
  RECH.nav = true;
  try {
    if (typeof openPanel === 'function') openPanel('record');
    await showRecord(h.key, rhThing(h));
  } finally { RECH.nav = false; }
}
function rhBack(){ return rhGo(RECH.back, RECH.fwd); }
function rhFwd(){ return rhGo(RECH.fwd, RECH.back); }
function rhButtons(){
  // (no header, say "Not found": at the top of the panel, so there's still a way back)
  const head = document.querySelector('#rec-body .rc-head') || document.getElementById('rec-body');
  if (!head || (!RECH.back.length && !RECH.fwd.length) || head.querySelector('.rh-nav')) return;
  const nav = document.createElement('span'); nav.className = 'rh-nav';
  nav.innerHTML = `<button class="ib" data-rh="back" title="Back (Alt+←)"${RECH.back.length ? '' : ' disabled'}>${icon('left')}</button>` +
    `<button class="ib" data-rh="fwd" title="Forward (Alt+→)"${RECH.fwd.length ? '' : ' disabled'}>${icon('chev')}</button>`;
  nav.onclick = e => { const b = e.target.closest('[data-rh]'); if (b) (b.dataset.rh === 'back' ? rhBack : rhFwd)(); };
  head.prepend(nav);
}
addEventListener('keydown', e => {
  if (!e.altKey || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return;
  const body = document.getElementById('rec-body'); if (!body || !body.offsetParent) return;
  const box = body.parentElement || body;
  if (!(box.matches(':hover') || box.contains(document.activeElement))) return;
  e.preventDefault(); e.stopImmediatePropagation();
  e.key === 'ArrowLeft' ? rhBack() : rhFwd();
}, true);
