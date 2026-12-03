// Snap to reference (the Creation Kit's: CK parity, 3 Dec 2026): a chosen placement lays out the grid. Moving with the
// handles, or placing from the Object Window, snaps to a grid starting at it and turned as it is, so new pieces line
// up with something standing at an angle. Needs a grid size (the toolbar's grid). Right-click a thing › Snap to this
// one; the status bar says what it snaps to, × stops; Turn like it gives the selection its turn.
const SNAPREF = {key: null};

function snapRefSet(key){
  const g = key && W.byKey.get(key);
  if (!g){ snapRefOff(); return; }
  SNAPREF.key = key;
  W.gizmo.snapFrame = {origin: g.position.clone(), quaternion: g.quaternion.clone()};
  snapRefDraw();
  toast(W.gridSnap > 0 ? 'Snapping to ' + snapRefName() + ': its grid, turned as it is' : 'Snapping to ' + snapRefName() + ': choose a grid size in the toolbar for it to snap to', 'ok', 5000);
}
function snapRefOff(){
  SNAPREF.key = null;
  if (W.gizmo) W.gizmo.snapFrame = null;
  snapRefDraw();
}
function snapRefName(){
  const g = SNAPREF.key && W.byKey.get(SNAPREF.key);
  return g ? (g.userData.thing.base || SNAPREF.key) : '';
}
function snapRefDraw(){
  let el = $('st-snapref');
  if (!el){
    $('st-sel').insertAdjacentHTML('afterend', '<span id="st-snapref"></span>');
    el = $('st-snapref');
    const css = document.createElement('style');
    css.textContent = '#st-snapref{display:inline-flex;align-items:center;gap:4px;color:var(--gold)} #st-snapref:empty{display:none} #st-snapref button{padding:0 3px;height:16px}';
    document.head.appendChild(css);
  }
  el.innerHTML = SNAPREF.key ? `${icon('grid')}<span title="Moving and placing snap to a grid laid out from it, turned as it is">Snapping to ${esc(snapRefName())}</span><button class="ib" title="Stop snapping to it">${icon('x')}</button>` : '';
  const b = el.querySelector('button'); if (b) b.onclick = snapRefOff;
}
function turnLikeRef(){
  const ref = SNAPREF.key && W.byKey.get(SNAPREF.key);
  if (!ref) return;
  const sel = W.sel.filter(g => g !== ref);
  if (!sel.length) return toast('Select the things to turn first');
  for (const g of sel) g.quaternion.copy(ref.quaternion);
  refreshSel();
  commitSelected('Turn like ' + snapRefName());
}
{
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    if (key && W.byKey.has(key) && key !== SNAPREF.key) E.push({label: 'Snap to this one', icon: 'grid', group: 'Transform', run: () => snapRefSet(key)});
    if (SNAPREF.key){
      E.push({label: 'Stop snapping to ' + snapRefName(), icon: 'x', group: 'Transform', run: snapRefOff});
      if (W.sel.some(g => g.userData.thing.key !== SNAPREF.key)) E.push({label: 'Turn like ' + snapRefName(), icon: 'rotate', group: 'Transform', run: turnLikeRef});
    }
    return E;
  };
  // (its placement no longer drawn (another place opened, flown far away outside, deleted): snapping stops. Not on
  // every cell change: outside, the open cell changes as the camera flies)
  setInterval(() => { if (SNAPREF.key && W.byKey && !W.byKey.has(SNAPREF.key)) snapRefOff(); }, 1500);
}
