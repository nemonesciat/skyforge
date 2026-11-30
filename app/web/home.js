// ---------- Player home: right-click in an interior › Make it a player home… (Tools menu too) ----------
// As the game's houses are (server home_info / home_make): never resets (what's left there stays), a location of its
// own marked a player house (spouses move there), Public, the player's bed and the doors out owned by the player's
// factions, a housecarl's bed if asked. One Undo.
function homeInside(){ return S.openCell && !(typeof OUT !== 'undefined' && OUT.world); }

let HOME_OPEN = false;      // (one dialog at a time)
async function playerHome(){
  if (!homeInside()) return toast('A player home is an interior: open one');
  if (HOME_OPEN) return;
  HOME_OPEN = true;
  try { await playerHomeAsk(); } finally { HOME_OPEN = false; }
}

async function playerHomeAsk(){
  const ck = S.openCell;
  let h;
  try { h = await get('/api/home?cell=' + encodeURIComponent(ck)); } catch (e) { return fail(e.message); }
  if (h.error) return fail(h.error);
  const body = document.createElement('div');
  body.className = 'home-d';
  const bed = h.beds[0];
  body.innerHTML =
    `<label class="home-r"><span>Name</span><input class="dlg-in" data-f="name" value="${esc(h.name || '')}" spellcheck="false"></label>` +
    (h.beds.length > 1 ? `<label class="home-c" title="The second bed is owned by PlayerHousecarlFaction, as the game's houses keep one for a housecarl"><input type="checkbox" data-f="housecarl"> A bed for a housecarl (${esc(h.beds[1][1])})</label>` : '') +
    `<ul class="home-l">` +
    `<li>Never resets: what the player leaves here stays (the game's NoResetZone)</li>` +
    `<li>${h.location && h.home ? 'Its location ' + esc(h.location[1]) + ' is a player house' : 'A location of its own, marked a player house' + (h.location ? ', inside ' + esc(h.location[1]) : '')}: spouses can move here</li>` +
    `<li>Public, no owner: nothing here is stolen</li>` +
    `<li>${bed ? 'The player\'s bed: ' + esc(bed[1]) : '<b>No bed yet</b>: place one and run this again for the player\'s bed'}</li>` +
    `<li>${h.doors ? h.doors + ' door' + (h.doors === 1 ? '' : 's') + ' out, owned by the player (their locks are the player\'s)' : 'No door out yet (World › Door to…)'}</li>` +
    `</ul>` + (h.home ? `<div class="home-n">It's a player home already: this sets it all again.</div>` : '');
  const ok = await dialog({title: 'Make it a player home', body, width: 460, buttons: [['Make it a home', true, true], ['Cancel', false]]});
  if (!ok) return;
  const name = body.querySelector('[data-f=name]').value.trim();
  const hc = body.querySelector('[data-f=housecarl]');
  const r = await post('/api/home', {cell: ck, name, housecarl: !!(hc && hc.checked)});
  if (r.error) return fail(r.error);
  showEdits(r.edits);
  if (S.openCell === ck) refresh();
  toast(`${name || 'It'} is a player home (one Undo)` + (r.bed ? '' : ': place a bed and run it again for the player\'s bed'), 'ok', 6000);
}

{
  MENUS.find(m => m[0] === 'World')[1].push({label: 'Make it a player home…', run: playerHome, off: () => !homeInside()});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    if (homeInside()) E.push({label: 'Make it a player home…', icon: 'door', group: 'Tools', run: playerHome});
    return E;
  };
}
