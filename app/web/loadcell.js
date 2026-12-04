// Load the selection's cell (Ctrl+L; CK parity, 4 Dec 2026: the CK's hotkey LoadCellForSelectedObject). The placed thing
// selected, else the one the Record panel shows (from the Object Window, Use info, Changes, a link): its cell is opened
// (outdoors: the world streamed round it), the thing selected and the view centred on it. One already drawn is just
// centred. GET /api/ref/cell says where a thing is.
const LCELL = {last: null};

async function loadSelCell(){
  const sel = (W.sel || []).map(g => g.userData.thing && g.userData.thing.key).filter(Boolean);
  const key = sel[0] || LCELL.last;
  if (!key) return toast('Select a placed thing first, or show one in the Record panel');
  if (W.byKey.has(key)){ select([key]); focusSel(); return; }
  let r;
  try { r = await get('/api/ref/cell?key=' + encodeURIComponent(key)); } catch (e) { return; }
  if (!r || !r.cell) return;
  await openCellView(r.cell, {select: key});
  for (let i = 0; i < 40 && !W.byKey.has(key); i++) await new Promise(res => setTimeout(res, 250));
  if (W.byKey.has(key)){ select([key]); focusSel(); }
  else toast('Its cell is open, but it isn\'t drawn (a marker, hidden, or removed)');
}

(() => {
  // (what the Record panel shows: a placed thing's key is remembered for Ctrl+L)
  const _show = showRecord;
  showRecord = async (key, thing) => {
    const r = await _show(key, thing);
    const body = $('rec-body');
    if (key && (thing || (body && /\b(REFR|ACHR)\b/.test((body.querySelector('.badge') || {}).textContent || '')))) LCELL.last = key;
    return r;
  };
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'Load the selection\'s cell', key: 'Ctrl+L', run: loadSelCell});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (key) E.push({label: 'Load the selection\'s cell', icon: 'focus', group: 'View', key: 'Ctrl+L', run: loadSelCell});
    return E;
  };
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Showing');
  if (sheet) sheet[1].push(['Ctrl+L', 'Load the selection\'s cell (or the placed thing the Record panel shows)']);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back') || CM.el || W.placing) return;
    if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && (e.key || '').toLowerCase() === 'l'){
      e.preventDefault(); e.stopPropagation(); loadSelCell();
    }
  }, true);
})();
