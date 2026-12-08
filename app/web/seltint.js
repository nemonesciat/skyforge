// ---------- Selection tint (CKPE's Tint Selected Objects, 8 Dec 2026: the owner, "build those"): what's selected
// glows green over its own look, so it stands out in a crowded room as well as by its outline. As CKPE does it: an
// emissive colour (0, 0.35, 0) added to the shape's own. Each selected shape gets a copy of its material with it,
// put back when it's no longer selected; looked at again as textures arrive (they bring new materials).
// View › Show › Selection tint, remembered (on unless switched off).
const TINT = {on: localStorage.getItem('skyforge-seltint') !== '0', color: new T.Color(0, 0.35, 0), now: new Set()};

function tintMesh(o, on){
  if (!o.isMesh || !o.material) return;
  const mats = Array.isArray(o.material) ? o.material : [o.material];
  if (on){
    if (o.userData.tinted && mats.every(m => m.userData && m.userData.tint)) return;
    o.userData.untinted = o.material;
    const made = mats.map(m => {
      if (!m.emissive) return m;                    // (unlit things: markers, effects)
      const c = m.clone();
      c.userData = Object.assign({}, m.userData, {tint: true});
      c.emissive = m.emissive.clone().add(TINT.color);
      return c;
    });
    o.material = Array.isArray(o.material) ? made : made[0];
    o.userData.tinted = true;
  } else if (o.userData.tinted){
    const now = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of now) if (m.userData && m.userData.tint) m.dispose();
    if (o.userData.untinted) o.material = o.userData.untinted;
    o.userData.tinted = false; o.userData.untinted = null;
  }
}
function tintGroup(g, on){ g.traverse(o => tintMesh(o, on)); }
function tintSync(){
  const want = new Set(TINT.on ? (W.sel || []).filter(g => g && g.userData && g.userData.thing) : []);
  for (const g of TINT.now) if (!want.has(g)) tintGroup(g, false);
  for (const g of want) tintGroup(g, true);         // (again too: a texture that arrived brought a new material)
  TINT.now = want;
}
function tintToggle(){
  TINT.on = !TINT.on;
  localStorage.setItem('skyforge-seltint', TINT.on ? '1' : '0');
  tintSync();
  toast('Selection tint ' + (TINT.on ? 'on' : 'off'), 'ok', 1500);
}

(() => {
  setInterval(tintSync, 250);
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'Selection tint', checked: () => TINT.on, run: tintToggle});
})();
