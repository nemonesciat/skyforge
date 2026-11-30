// ---------- Auto-save (Preferences; the owner, 29 Nov 2026: "auto save should just go to protected copy … unless
// maybe this could be a toggle in options … but not default") ----------
// Unsaved work always goes to the recovery copy as it's made (server keep_recovery): that's the automatic part. This
// option, off unless chosen, also saves the plugin itself every so often, as File › Save does (the previous copy kept
// in backups each time). Only when: there are unsaved changes, the plugin has a name (an active file or a new
// plugin's), the chosen time has passed since the last save, and nothing's been touched for IDLE seconds: never mid-
// drag, with a dialog open, while something's busy or the game is loading.
const AS = Object.assign({on: false, every: 10}, JSON.parse(localStorage.getItem('skyforge-autosave') || '{}'));
const AS_IDLE = 20;                         // (seconds with no key, click or wheel before it saves)
AS.saved = Date.now();
AS.touched = Date.now();

function autosaveSet(on, every){
  if (on !== undefined) AS.on = !!on;
  if (every !== undefined) AS.every = +every;
  localStorage.setItem('skyforge-autosave', JSON.stringify({on: AS.on, every: AS.every}));
  AS.saved = Date.now();
}

async function autosaveTick(){
  if (!AS.on || AS.busy) return;
  const st = S.state;
  if (!st || st.loading || !(S.edits && S.edits.dirty) || !(st.active || st.new_name)) return;
  const now = Date.now();
  if (now - AS.saved < AS.every * 60000 || now - AS.touched < AS_IDLE * 1000) return;
  if (document.querySelector('.dlg-back') || (typeof BUSY !== 'undefined' && BUSY.n) || (W && W.dragging)) return;
  AS.busy = true;
  try {
    toast('Saving by itself (Preferences › Auto-save)');
    await save();
  } finally { AS.busy = false; AS.saved = Date.now(); }
}

{
  for (const ev of ['keydown', 'mousedown', 'wheel', 'pointermove'])
    addEventListener(ev, () => { AS.touched = Date.now(); }, {capture: true, passive: true});
  const _save = save;
  save = async (...a) => { const r = await _save(...a); AS.saved = Date.now(); return r; };
  setInterval(autosaveTick, 15000);
}
