// World › Generate LOD (lodserve.py): the distant land of the world you're in, beside the plugin. A world of your own
// gets all of it; one of the game's only the tiles over ground you changed, the distant-tree tiles (treelod.py) over
// trees you added, moved or removed, and the object tiles (objlod.py) over things with a far-off model you added,
// moved or removed. Asks first, saying what and where.
async function lodGenerate(){
  const world = typeof OUT !== 'undefined' && OUT.world;
  if (!world) return toast('Go outside into a worldspace first: distant land is made for the world you\'re in');
  const s = await post('/api/lod/generate', {world, check: true});
  if (s.error) return fail(s.error);
  if (!s.cells && !s.trees && !s.objects){
    const why = (s.notes || []).join(' ');
    return toast('You haven\'t changed any ground, trees or far-off buildings in ' + s.edid + ': its distant land is the game\'s own' + (why ? '. ' + why : ''), 'info', 9000);
  }
  const where = s.folder ? esc(s.folder) : '<i>' + esc(s.why) + '</i>';
  const n = (k, word) => k + ' ' + word + (k === 1 ? '' : 's');
  const lv = (s.levels.length === 1 ? 'level ' : 'levels ') + s.levels.join(', ');
  const land = !s.cells ? '' : s.own ? `All of ${esc(s.name)}: ${n(s.cells, 'cell')}, ${n(s.tiles, 'tile')} at ${lv}.`
    : `${n(s.tiles, 'tile')} of ${esc(s.name)} over the ${n(s.cells, 'cell')} whose ground you changed (${lv}).`;
  const trees = !s.trees ? '' : s.own ? `${n(s.tree_tiles, 'distant-tree tile')} for its ${n(s.trees, 'tree')}.` :
    `${n(s.tree_tiles, 'distant-tree tile')} for the ${n(s.trees, 'tree')} you added, moved or removed.`;
  const objects = !s.objects ? '' : s.own ? `${n(s.object_tiles, 'object tile')} for its ${n(s.objects, 'building or rock')} with a far-off model.` :
    `${n(s.object_tiles, 'object tile')} for the ${n(s.objects, 'building or rock')} with a far-off model you added, moved or removed.`;
  const what = [land, trees, objects].filter(Boolean).join(' ');
  // (a world of your own: far versions only for things at least so big at each level, as the game does: its own
  // rocks and boulders have none. Black Marsh, 10 Dec 2026: every small rock's far version made 9.2 GB of tiles)
  let mins = {}, treeMin = 300;
  if (s.own){ const m = await get('/api/lod/minsize?world=' + encodeURIComponent(world)); mins = (m && m.sizes) || {}; treeMin = (m && m.trees) || 300; }
  const minRow = !s.own ? '' : `<p class="lod-min" title="As placed (its bounds times its scale). Smaller things fade near you as the game's own rocks do; 0 = everything">` +
    `Far versions only for things at least ` + [4, 8, 16].map(l => `<label>level ${l} <input type="number" min="0" step="500" data-lv="${l}" value="${mins[l] || 0}"></label>`).join(' ') + ` units across.</p>` +
    `<p class="lod-min" title="As placed (its model's height times its scale). Shorter trees and bushes have no far picture; fewer pictures draw faster">` +
    `Distant tree pictures only for trees at least <input type="number" min="0" step="100" data-trees="1" value="${treeMin}"> units tall.</p>`;
  // (the ground's tiles are the slow part: Black Marsh's 1,055 take two hours on one core, its objects and trees five
  // minutes. Untick to make only the object and distant-tree tiles again, the ground's left as they are)
  const groundRow = !s.cells || !(s.trees || s.objects) ? '' :
    `<p class="lod-ground" title="Untick to make only the object and distant-tree tiles again (the ground takes the longest)">` +
    `<label><input type="checkbox" data-ground="1" checked> Ground too</label></p>`;
  const ok = await dialog({title: 'Distant land', width: 460, body:
    `<p>${what}</p>${groundRow}${minRow}<p class="note">Terrain meshes and textures, written as loose files beside the plugin in ${where}. ` +
    `Files Skyforge didn't make are never written over; its own earlier ones are backed up first.</p>` +
    ((s.notes || []).length ? `<p class="note">${s.notes.map(esc).join(' ')}</p>` : ''),
    buttons: [['Cancel', false], ['Generate', back => {
      const sizes = {};
      back.querySelectorAll('.lod-min input[data-lv]').forEach(i => { sizes[i.dataset.lv] = +i.value || 0; });
      const t = back.querySelector('.lod-min input[data-trees]');
      const g = back.querySelector('.lod-ground input[data-ground]');
      return {sizes, trees: t ? +t.value || 0 : undefined, land: g ? g.checked : true};
    }, true]]});
  if (!ok) return;
  if (s.own && ok.sizes){ const m = await post('/api/lod/minsize', {world, sizes: ok.sizes, trees: ok.trees}); if (m.error) return fail(m.error); }
  if (!s.folder) return fail(s.why);
  const label = document.querySelector('#busy > span');
  const timer = setInterval(async () => {
    try {
      const p = await get('/api/lod/progress');
      if (p.busy && p.total && label) label.textContent = `Making distant land: ${p.what ? p.what.split(' ')[0] + ' ' : ''}${Math.min(p.done + 1, p.total)} of ${p.total} · ${p.left_said || 'working out how long'}`;
    } catch (e){ /* (the next tick tries again) */ }
  }, 700);
  let r;
  try { r = await busy('Making distant land', () => post('/api/lod/generate', ok.land === false ? {world, land: false} : {world})); }
  finally { clearInterval(timer); }
  if (r.error) return fail(r.error);
  const parts = [];
  if (r.tiles) parts.push(`${r.tiles} land tile${r.tiles === 1 ? '' : 's'}`);
  if (r.tree_tiles) parts.push(`${r.tree_tiles} tree tile${r.tree_tiles === 1 ? '' : 's'}`);
  if (r.object_tiles) parts.push(`${r.object_tiles} object tile${r.object_tiles === 1 ? '' : 's'}`);
  const oi = r.object_info || {};
  if (oi.alpha) parts.push(`${oi.alpha} see-through part${oi.alpha === 1 ? '' : 's'} left out (the game's distant tiles have none)`);
  toast(`Distant land made: ${parts.join(', ')}, ${r.written} files in ${r.seconds} s` + (r.backup ? ' (the old ones backed up)' : ''), 'ok', 8000);
}
{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Generate LOD', run: lodGenerate});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (typeof OUT !== 'undefined' && OUT.world) E.push({label: 'Generate LOD', icon: 'layers', group: 'Tools', run: lodGenerate});
    return E;
  };
}
