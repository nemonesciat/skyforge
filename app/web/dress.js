// Dress it (dressserve.py): a table, shelf, counter or dresser dressed the way the game dresses that same model, a
// whole real dressing from one of the game's own placements of it (the owner, 6 Dec 2026, after MWWS's Dress this).
// Right-click a thing › Dress it / Dress again, Alt+D, Tools › Dress it. One Undo; Dress again takes Dress it's earlier
// things off in the same step.
const DR = {last: {}};                      // (piece key -> the game cell its dressing came from: Dress again picks another)

function dressPiece(key){
  key = key || (selThingsNow().length === 1 ? selThingsNow()[0].key : null);
  if (!key){ toast('Select one table, shelf or counter to dress'); return; }
  if (!S.openCell){ toast('Open the place it stands in first'); return; }
  return (async () => {
    let r;
    try {
      r = await busy('Dressing it the game’s way', () => send('/api/dress', {cell: S.openCell, key, seed: Math.floor(Math.random() * 1e9), was: DR.last[key] || null}));
    } catch (e){ return; }
    if (!r) return;
    DR.last[key] = r.example;
    await refresh(r.keys);
    if (r.edits) showEdits(r.edits);
    const settled = await dressSettle(r.keys, r.label);
    toast((r.removed ? 'Dressed again: ' : 'Dressed: ') + r.count + ' thing' + (r.count === 1 ? '' : 's') +
      ' as the game has it in ' + r.example + ' (one of ' + r.examples + '; one Undo, Dress again for another). ' +
      (settled === null ? 'Not checked with Havok (the sim couldn’t start).'
        : settled.moved ? 'Havok check: ' + settled.moved + ' settled a little (most ' + settled.most + ' units), kept in the same Undo.'
        : 'Havok check: everything rests where it lies (most ' + settled.most + ' units), nothing springs.'), 'ok', 9000);
    select([key]);
  })();
}

// Havok, less forgiving than Morrowind's placement (the owner, 6 Dec 2026: "need to make sure all sorted items dont
// rubberband"): what Dress it laid is run through the Havok sim on the game's own collision until it rests; anything
// that moved more than DR_SPRING units is kept where it settled, inside the dressing's Undo. Measured on a two-bench
// table dressed from the Bannered Mare's: every thing moved under 0.4 units (the game's own placements: median 0.3).
const DR_SPRING = 1.0;
async function dressSettle(keys, label){
  if (typeof hvStart !== 'function' || HV.on) return null;
  const quiet = toast;
  toast = () => {};
  try {
    select(keys);
    await hvStart();
    if (!HV.on) return null;
    const t0 = performance.now();
    await new Promise(res => {
      const tick = () => {
        let moving = 0; for (const b of HV.bodies.values()) if (!b.body.isSleeping() && !b.calm) moving++;
        if ((!moving && performance.now() - t0 > 2600) || performance.now() - t0 > 8000) res(); else setTimeout(tick, 200);
      };
      setTimeout(tick, 400);
    });
    let most = 0, moved = 0;
    for (const b of HV.bodies.values()){
      const d = b.g.position.distanceTo(b.start.p);
      most = Math.max(most, d);
      if (d > DR_SPRING || b.g.quaternion.angleTo(b.start.q) > 0.1) moved++;
    }
    HV.mergeInto = label;
    await hvStop(moved > 0);
    return {moved, most: most.toFixed(1)};
  } catch (e){ return null; }
  finally { HV.mergeInto = null; toast = quiet; }
}

function dressedBy(key){
  for (const g of W.byKey.values()) if (g.userData.thing && g.userData.thing.dress === key) return true;
  return false;
}

{
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const ts = selThingsNow();
    const one = ts.length === 1 ? ts[0] : null;
    // (items are picked up, not dressed; Hearthfire's build-menu pieces are items too, kept so the answer can say
    // which placed piece they stand for)
    const item = ['MISC', 'BOOK', 'WEAP', 'ARMO', 'ALCH', 'INGR', 'KEYM', 'SLGM', 'AMMO', 'SCRL', 'APPA'].includes(one && one.type)
      && !/byohinterface/i.test(one.model || '');
    if (one && !item && !one.actor && !one.marker && !one.door && !['DOOR', 'NPC_', 'LIGH'].includes(one.type)){
      const again = dressedBy(one.key);
      E.push({label: again ? 'Dress again' : 'Dress it', icon: 'layers', group: 'Tools', quick: true, key: 'Alt+D',
              run: () => dressPiece(one.key)});
    }
    return E;
  };
  const tools = MENUS.find(m => m[0] === 'World')[1];
  tools.push({label: 'Dress it', key: 'Alt+D', run: () => dressPiece(), off: () => selThingsNow().length !== 1});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.altKey && !e.ctrlKey && !e.shiftKey && (e.key || '').toLowerCase() === 'd'){ e.preventDefault(); dressPiece(); }
  });
  const ks = KEY_SHEET.find(g => g[0] === 'Editing');
  if (ks) ks[1].push(['Alt+D', 'Dress the selected table, shelf or counter as the game does']);
}
