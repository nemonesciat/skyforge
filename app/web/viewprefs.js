// ---------- Preferences › Handles, Wheel speed, At start (the Creation Kit's gizmo size, zoom speed and "don't load
// the active file at start"; CK parity, 4 Dec 2026). Handles: the move / turn / scale handles' size. Kept with the other handling settings (HP.gizmo). Outdoors, how far the view reaches is Preferences ›
// Outside (the CK's render clipping distance); indoors the whole cell is drawn. ----------
function gizmoSize(v){
  const s = Math.max(0.4, Math.min(2.5, +v || 1));
  if (W.gizmo && W.gizmo.setSize) W.gizmo.setSize(s);
  return s;
}
(() => {
  gizmoSize(HP.gizmo || 1);
  W.zoom = HP.zoom || 1;
  // (the mouse wheel's step, the CK's zoom speed; camera and look speeds are rows of their own)
  PREF_ROWS.push({
    html: () => `<span class="lab">Wheel speed</span><div class="pf-r" title="How far one turn of the mouse wheel moves the camera (the Creation Kit's zoom speed)">` +
      `<input type="range" id="pf-zoom" min="0.25" max="4" step="0.25" value="${HP.zoom || 1}"><output id="pf-zoom-v">${HP.zoom || 1}×</output></div>`,
    wire: box => {
      const r = box.querySelector('#pf-zoom'), out = box.querySelector('#pf-zoom-v');
      r.oninput = () => { HP.zoom = W.zoom = +r.value; out.textContent = r.value + '×'; };
      r.onchange = () => hpSave();
    },
  });
  // (what Skyforge opens with: the CK's "don't load the active file at start")
  PREF_ROWS.push({
    html: () => `<span class="lab">At start</span><select id="pf-start" title="What Skyforge loads when it starts">` +
      `<option value="last" ${(S.state && S.state.start) !== 'game' ? 'selected' : ''}>Load what was open last time</option>` +
      `<option value="game" ${(S.state && S.state.start) === 'game' ? 'selected' : ''}>Load the game and DLC only</option></select>`,
    wire: box => {
      box.querySelector('#pf-start').onchange = async e => {
        const r = await post('/api/startpref', {start: e.target.value});
        if (r.error) return fail(r.error);
        if (S.state) S.state.start = r.start;
      };
    },
  });
  // (how many earlier copies of each plugin Save keeps in backups/: a big mod's had filled a drive, the owner, 6 Dec 2026)
  PREF_ROWS.push({
    html: () => `<span class="lab">Backups kept</span><select id="pf-keep" title="How many earlier copies of each plugin Save keeps in Skyforge's backups folder (File › Earlier versions); older ones are deleted. Copies made before cleaning or under other names are kept">` +
      [3, 5, 10, 20, 50].map(n => `<option value="${n}" ${((S.state && S.state.backups_keep) || 10) === n ? 'selected' : ''}>${n} a plugin</option>`).join('') + `</select>`,
    wire: box => {
      box.querySelector('#pf-keep').onchange = async e => {
        const r = await post('/api/startpref', {backups_keep: +e.target.value});
        if (r.error) return fail(r.error);
        if (S.state) S.state.backups_keep = r.backups_keep;
      };
    },
  });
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
