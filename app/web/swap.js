// ---------- Swap through similar (a tester, 8 Dec 2026, from a Creation Kit user's stream: a rock's look cycled in the
// Render Window through its kin, no dragging from the Object Window) ----------
// One placed thing selected: ] or Alt+wheel down gives it the next record like it, [ or Alt+wheel up the one before,
// in place, drawn at once (shelfserve.similar: the same kind, its model in the same folder, the same editor ID family,
// else the folder). A run of steps is one Undo; Esc during a run puts the first one back. Edit menu, right-click.
const SW = {key: null, list: null, at: 0, first: null, run: false, idle: null, busy: false, pending: 0,
            src: localStorage.getItem('skyforge-swap-src') === 'palette' ? 'palette' : 'family'};
function swSource(src){
  SW.src = src; SW.list = null;
  localStorage.setItem('skyforge-swap-src', src);
  toast(src === 'palette' ? '[ ] and Alt+wheel swap through the Object Palette’s ticked entries' : '[ ] and Alt+wheel swap through the records like it', 'ok', 2500);
}
const SW_LABEL = 'Swap through similar';

function swSel(){
  const s = W.sel || [];
  if (s.length !== 1) return null;
  const t = s[0].userData && s[0].userData.thing;
  return t && t.key && t.bkey && !t.marker && t.state !== 'removed' ? t : null;
}
async function swStep(dir){
  const t = swSel();
  if (!t) return toast('Select one placed thing first: [ and ] swap it through the records like it');
  if (SW.busy){ SW.pending += dir; return; }
  SW.busy = true;
  try {
    if (SW.key !== t.key || !SW.list){
      if (SW.src === 'palette'){
        // (Starfield's Creation Kit's Change Scroll Source: the Object Palette's ticked entries instead of the family)
        if (typeof palLoad === 'function' && !(PAL.list || []).length) await palLoad();
        const p = typeof palCur === 'function' && palCur();
        const items = p ? p.items.filter(it => it.on !== false && it.key).map(it => ({key: it.key, base: it.edid || it.key})) : [];
        if (items.length < 2) return toast('Tick two or more entries in the Object Palette (Shift+O) to swap through them, or Edit › Swap through: the family');
        const here = items.findIndex(x => x.key === t.bkey);
        // (not one of them: the first step lands on the first entry, or going back, the last)
        SW.list = items; SW.at = here >= 0 ? here : (dir > 0 ? -1 : 0);
      } else {
        const r = await get('/api/similar?key=' + encodeURIComponent(t.bkey));
        SW.list = r.items || []; SW.at = r.at || 0;
      }
      SW.key = t.key; SW.first = t.bkey; SW.run = false;
    } else {
      const i = SW.list.findIndex(x => x.key === t.bkey);
      if (i >= 0) SW.at = i;
    }
    if (SW.list.length < 2) return toast('Nothing like ' + (t.name || t.base || 'it') + ' to swap it with');
    const n = SW.list.length;
    SW.at = ((SW.at + dir) % n + n) % n;              // (dir may be several steps: notches turned while the last was drawn)
    const it = SW.list[SW.at];
    await send('/api/edit', {label: SW_LABEL, changes: [{key: t.key, base: it.key}], merge_into: SW.run ? SW_LABEL : undefined});
    SW.run = true;
    await refresh([t.key]);
    viewHint(esc(it.name || it.base) + ' · ' + (SW.at + 1) + ' of ' + SW.list.length + ' · <kbd>Esc</kbd> puts it back');   // (one line that updates: toasts had stacked up)
  } catch (e){ fail(e); }
  finally {
    SW.busy = false;
    clearTimeout(SW.idle);
    SW.idle = setTimeout(() => { SW.run = false; SW.list = null; }, 2500);     // (a pause ends the run: the next is a new Undo)
    // (every notch turned while a step was being drawn counts: they're taken as one jump, not dropped (a tester,
    // 11 Dec 2026: "feels so clunky"; five quick notches had given two steps))
    if (SW.pending){ const d = SW.pending; SW.pending = 0; swStep(d); }
  }
}
async function swBack(){
  const t = swSel();
  if (!SW.run || !t || t.key !== SW.key || !SW.first || t.bkey === SW.first) return false;
  // (the run is one Undo step: undoing it puts the first one back and leaves no empty step behind)
  if (!(S.edits && S.edits.undo === SW_LABEL)) return false;
  SW.run = false; SW.list = null;
  await undoRedo('undo');
  select([t.key]);
  toast('Put back as it was', 'ok', 1500);
  return true;
}

(() => {
  addEventListener('keydown', e => {
    if (typing(e) || e.ctrlKey || e.altKey || e.metaKey || document.querySelector('.dlg-back')) return;
    if (typeof GB !== 'undefined' && GB.on) return;                     // (the Ground brush's own [ and ]: its size)
    if (typeof DF !== 'undefined' && DF.on) return;
    if (e.key === '[' || e.key === ']'){
      if (!swSel()) return;
      e.preventDefault(); e.stopPropagation();
      swStep(e.key === ']' ? 1 : -1);
    } else if (e.key === 'Escape' && SW.run){
      swBack().then(done => { if (!done) SW.run = false; });
    }
  }, true);
  // (Alt+wheel over the Render Window: the camera stays where it is)
  // (a step a notch: a touchpad or a free-spinning wheel sends many small deltas, each of which had been a step;
  // they're added up and a step taken every SW_NOTCH, a line-mode wheel's every event)
  const SW_NOTCH = 90;
  let acc = 0, accAt = 0;
  addEventListener('wheel', e => {
    if (!e.altKey || !W.ren || e.target !== W.ren.domElement || !swSel()) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    const now = performance.now();
    if (now - accAt > 400 || Math.sign(acc) !== Math.sign(e.deltaY)) acc = 0;
    accAt = now;
    acc += e.deltaMode ? Math.sign(e.deltaY) * SW_NOTCH : e.deltaY;
    const steps = Math.trunc(acc / SW_NOTCH);
    if (!steps) return;
    acc -= steps * SW_NOTCH;
    swStep(steps);
  }, {passive: false, capture: true});
  const edit = (MENUS.find(m => m[0] === 'Edit') || [])[1];
  if (edit) edit.push({label: 'Swap with the next like it', key: ']', run: () => swStep(1)},
    {label: 'Swap with the one before', key: '[', run: () => swStep(-1)},
    {label: 'Swap through the Object Palette', checked: () => SW.src === 'palette', run: () => swSource(SW.src === 'palette' ? 'family' : 'palette')});
  const _ve = viewEntries;
  viewEntries = (key, point) => {
    const E = _ve(key, point);
    if (swSel()) E.push({label: 'Swap with the next like it', icon: 'refresh', group: 'Transform', key: ']', run: () => swStep(1)},
      {label: 'Swap with the one before', icon: 'refresh', group: 'Transform', key: '[', run: () => swStep(-1)});
    return E;
  };
  const ks = KEY_SHEET.find(g => g[0] === 'Editing');
  if (ks) ks[1].push(['[ / ]', 'Swap the selected thing with the record before / after it among those like it (Alt+wheel too)']);
})();
