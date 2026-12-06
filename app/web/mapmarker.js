// ---------- Map markers and the world map of a world of your own (worldmapserve.py) ----------
// Right-click the ground outside › Map marker here…: the game's MapMarker, persistent, named and typed, found by the
// player or shown from the start. The Reference window edits it after (Map marker). World properties › Map and LOD ›
// Fit to the land: the world map's area and camera from the world's own land (one Undo).
const MAP_MARKER_TYPES = ['None', 'City', 'Town', 'Settlement', 'Cave', 'Camp', 'Fort', 'Nordic ruin', 'Dwemer ruin', 'Shipwreck',
  'Grove', 'Landmark', 'Dragon lair', 'Farm', 'Wood mill', 'Mine', 'Imperial camp', 'Stormcloak camp', 'Doomstone', 'Wheat mill',
  'Smelter', 'Stable', 'Imperial tower', 'Clearing', 'Pass', 'Altar', 'Rock', 'Lighthouse', 'Orc stronghold', 'Giant camp', 'Shack',
  'Nordic tower', 'Nordic dwelling', 'Docks', 'Shrine'];

async function mapMarkerHere(point){
  const world = typeof OUT !== 'undefined' && OUT.world;
  if (!world) return toast('Map markers go outside: go out into a worldspace first');
  const at = point || pointUnder();
  if (!at) return toast('Look at the ground where the marker goes');
  const got = await dialog({title: 'Map marker', width: 420, body:
    `<label class="fld"><span>Name</span><input class="dlg-in mm-name" placeholder="What the map shows"></label>` +
    `<label class="fld"><span>Type</span><select class="mm-type">${MAP_MARKER_TYPES.map((t, n) => `<option value="${n}"${n === 11 ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label>` +
    `<label title="Shown on the map from the start, not only once found"><input type="checkbox" class="mm-vis"> Visible from the start</label><br>` +
    `<label title="Fast travel to it from the start"><input type="checkbox" class="mm-trv"> Can travel to from the start</label>` +
    `<p class="note">Unticked, the player finds it by coming near, as most of the game's are.</p>`,
    buttons: [['Cancel', null], ['Place', b => ({name: b.querySelector('.mm-name').value.trim(), type: +b.querySelector('.mm-type').value,
      visible: b.querySelector('.mm-vis').checked, travel: b.querySelector('.mm-trv').checked}), true]]});
  if (!got) return;
  if (!got.name) return toast('A map marker needs a name', 'err');
  const r = await send('/api/mapmarker', Object.assign({world, p: [at.x, at.y, at.z]}, got));
  if (r && r.key){
    if (typeof refresh === 'function') await refresh();
    if (typeof select === 'function') try { select([r.key]); } catch (e){ /* (not drawn yet: markers may be hidden) */ }
    toast('Map marker ' + got.name + ' placed', 'ok');
  }
}

async function mapFit(world){
  world = world || (typeof WP !== 'undefined' && WP.key) || (typeof OUT !== 'undefined' && OUT.world);
  if (!world) return toast('Choose a worldspace first');
  const r = await send('/api/world/mapfit', {id: world});
  if (r && r.map){
    if (typeof WP !== 'undefined' && WP.el && WP.key === world && r.world){ WP.d = r.world; wpDraw(); }
    toast(`World map fitted: cells ${r.map.nw_x}, ${r.map.nw_y} to ${r.map.se_x}, ${r.map.se_y}. The map shows the land once its distant land is made (World › Generate LOD)`, 'ok', 9000);
  }
}

{
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (typeof OUT !== 'undefined' && OUT.world && !key) E.push({label: 'Map marker here…', icon: 'map', group: 'Tools', run: () => mapMarkerHere(point)});
    return E;
  };
}
