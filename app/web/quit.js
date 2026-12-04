// ---------- File › Quit Skyforge (Ctrl+Q; 4 Dec 2026, a Linux tester: under Wine the tray's Quit did nothing, and
// "there seems to be no way to terminate the program" short of logging out). The page asks the server itself, as the
// tray does (POST /api/quit, X-Skyforge-Quit): unsaved edits saved first, or kept in the recovery copy, or thrown away
// as chosen. Asked every time, so a stray Ctrl+Q never closes it. Then "Skyforge has closed" (closed.js). ----------
async function quitSkyforge(){
  let discard = false;
  if (S.edits && S.edits.dirty){
    const r = await dialog({title: 'Quit Skyforge', width: 440,
      body: '<p>Your plugin has unsaved changes. Save them before quitting?</p>' +
        '<p class="note">Don\'t save keeps nothing; Cancel stays in Skyforge.</p>',
      buttons: [['Cancel', null], ['Don\'t save', 'drop'], ['Save', 'save', true]]});
    if (!r) return;
    if (r === 'save'){
      await save();
      if (S.edits && S.edits.dirty) return;            // (the Save didn't happen: stay)
    } else discard = true;
  } else if (!await ask('Quit Skyforge', 'Close Skyforge? Its window or tab can be closed after.', 'Quit', 'Cancel')) return;
  const headers = {'X-Skyforge-Quit': '1'};
  if (discard) headers['X-Skyforge-Discard'] = '1';
  try { await fetch('/api/quit', {method: 'POST', headers}); } catch (e) {}
  if (typeof closedShow === 'function') closedShow(true);
}
(() => {
  const file = (MENUS.find(m => m[0] === 'File') || [])[1];
  if (file) file.push({label: 'Quit Skyforge', key: 'Ctrl+Q', run: () => quitSkyforge().catch(fail)});
  addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey) || e.shiftKey || e.altKey || (e.key || '').toLowerCase() !== 'q' || document.querySelector('.dlg-back')) return;
    e.preventDefault(); e.stopPropagation();
    quitSkyforge().catch(fail);
  }, true);
})();
