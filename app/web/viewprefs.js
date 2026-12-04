// ---------- Preferences › Handles: the move / turn / scale handles' size (the Creation Kit's gizmo size; CK parity,
// 4 Dec 2026). Kept with the other handling settings (HP.gizmo). Outdoors, how far the view reaches is Preferences ›
// Outside (the CK's render clipping distance); indoors the whole cell is drawn. ----------
function gizmoSize(v){
  const s = Math.max(0.4, Math.min(2.5, +v || 1));
  if (W.gizmo && W.gizmo.setSize) W.gizmo.setSize(s);
  return s;
}
(() => {
  gizmoSize(HP.gizmo || 1);
  PREF_ROWS.push({
    html: () => `<span class="lab">Handles</span><div class="pf-r" title="How big the move, turn and scale handles are drawn (the Creation Kit's gizmo size)">` +
      `<input type="range" id="pf-gizmo" min="0.4" max="2.5" step="0.1" value="${HP.gizmo || 1}"><output id="pf-gizmo-v">${(HP.gizmo || 1).toFixed(1)}×</output></div>`,
    wire: box => {
      const r = box.querySelector('#pf-gizmo'), out = box.querySelector('#pf-gizmo-v');
      r.oninput = () => { HP.gizmo = gizmoSize(r.value); out.textContent = HP.gizmo.toFixed(1) + '×'; };
      r.onchange = () => hpSave();
    },
  });
})();
