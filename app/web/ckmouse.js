// ---------- More of the Creation Kit's Render Window mouse, in its own mouse style (Preferences › Mouse › Creation Kit)
// (8 Dec 2026: the CK's mouse controls listed from Bethesda's Skyrim CK wiki, Render Window and Cheat Sheet pages, and
// checked one by one against Skyforge; these were missing):
//   Shift + mouse move   circles round the selection (nothing selected: the camera turns where it stands)
//   Space + mouse move   slides the camera, as the middle button does
//   Shift+Q, then a click  that thing becomes the snap reference; a click on nothing clears it (any mouse style)
// The CK's S + drag (scale) isn't copied: S flies the camera here (W A S D), so holding it would move the view before
// the click; the scale handles (3) do it. Nor is C + drag for Y: C is the free camera here, so Y + drag does it.
const CKMOUSE = {space: false, shift: false, last: null, armed: false};

function ckmOn(){ return typeof HP !== 'undefined' && HP.mouse === 'ck'; }
function ckmFree(){ return !W.dragging && !W.placing && !(typeof GRB !== 'undefined' && GRB.on) && !(typeof DF !== 'undefined' && DF.on); }

(() => {
  const el = () => W.ren && W.ren.domElement;
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.key === ' ' && ckmOn() && GRB.over){ CKMOUSE.space = true; e.preventDefault(); }
    if (e.key === 'Shift') CKMOUSE.shift = true;
    // (Shift+Q: the CK's Set Snap Reference: the next click picks it; stopped here so Q doesn't fly the camera down)
    if (e.shiftKey && !e.ctrlKey && !e.altKey && (e.code === 'KeyQ' || (e.key || '').toLowerCase() === 'q') && GRB.over){
      e.preventDefault(); e.stopImmediatePropagation();
      CKMOUSE.armed = true;
      toast('Click a thing to snap to it, or empty space to stop snapping to one (Esc: neither)', 'ok', 3000);
    }
    if (e.key === 'Escape' && CKMOUSE.armed) CKMOUSE.armed = false;
  }, true);
  addEventListener('keyup', e => {
    if (e.key === ' ') CKMOUSE.space = false;
    if (e.key === 'Shift') CKMOUSE.shift = false;
  }, true);
  addEventListener('blur', () => { CKMOUSE.space = CKMOUSE.shift = false; CKMOUSE.last = null; });
  addEventListener('pointerdown', e => {
    if (!CKMOUSE.armed || e.button !== 0 || !el() || e.target !== el()) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    CKMOUSE.armed = false;
    const h = hitThing(e), key = h && h.group && h.group.userData.thing && h.group.userData.thing.key;
    if (key && typeof snapRefSet === 'function') snapRefSet(key);
    else if (typeof snapRefOff === 'function'){ snapRefOff(); toast('Not snapping to a thing any more', 'ok', 1500); }
  }, true);
  addEventListener('pointermove', e => {
    if (!el() || e.target !== el() || !ckmOn() || e.buttons || !ckmFree()){ CKMOUSE.last = null; return; }
    const shift = e.shiftKey && CKMOUSE.shift, space = CKMOUSE.space;
    if (!shift && !space){ CKMOUSE.last = null; return; }
    const last = CKMOUSE.last; CKMOUSE.last = {x: e.clientX, y: e.clientY};
    if (!last) return;
    const dx = e.clientX - last.x, dy = e.clientY - last.y;
    if (space){                                                         // (slide, as the middle button)
      const s = 2, r = new T.Vector3(Math.sin(W.yaw), -Math.cos(W.yaw), 0), u = new T.Vector3().crossVectors(r, dir());
      W.cam.position.addScaledVector(r, -dx * s).addScaledVector(u, dy * s);
      look();
      return;
    }
    // (circle round the selection; with nothing selected, turn where it stands)
    const pivot = W.sel && W.sel.length ? selCenter() : null, dist = pivot ? W.cam.position.distanceTo(pivot) : 0;
    W.yaw -= dx * 0.005 * (W.look || 1);
    W.pitch = Math.max(-1.5, Math.min(1.5, W.pitch - dy * 0.005 * (W.look || 1) * (W.invertY ? -1 : 1)));
    if (pivot) W.cam.position.copy(pivot).addScaledVector(dir(), -dist);
    look();
  }, true);
  const ks = KEY_SHEET.find(g => g[0] === 'Editing');
  if (ks) ks[1].push(['Shift+Q, click', 'Snap to that thing (a click on nothing stops); the Creation Kit\'s Set Snap Reference'],
    ['Shift / Space + move', 'Creation Kit mouse: circle round the selection / slide the camera; Y+drag moves along Y']);
})();
