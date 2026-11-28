// ---------- Play here, Open in game, Give it to me ----------
// Play here starts Skyrim where the view looks (or where you right-clicked), facing the way the camera faces: as a
// fresh character or one of your saved ones, with the toggles you chose (invulnerable, unseen, through walls, AI
// off, the whole map, the hour). Give it to me does the same with an item lying at your feet. Open in game starts
// Skyrim with your plugin switched on, to load your own save. Skyforge puts Skyrim.ini and plugins.txt back as they
// were when the game closes. Unsaved edits are saved first (the game plays what's in Data).
const PLAY = Object.assign({save: '', god: false, unseen: false, noclip: false, noai: false, map: false, hour: ''},
                           JSON.parse(localStorage.getItem('skyforge-play') || '{}'));
const GIVEABLE = new Set(['WEAP', 'ARMO', 'ALCH', 'BOOK', 'MISC', 'INGR', 'KEYM', 'AMMO', 'SCRL', 'SLGM']);
function playSave(){ localStorage.setItem('skyforge-play', JSON.stringify(PLAY)); }

// where to arrive: a point (a right-click's), else what the middle of the view looks at; facing as the camera does
function playSpot(point){
  const at = point || pointUnder({clientX: W.box.getBoundingClientRect().left + W.box.clientWidth / 2,
                                  clientY: W.box.getBoundingClientRect().top + W.box.clientHeight / 2});
  return [Math.round(at.x * 10) / 10, Math.round(at.y * 10) / 10, Math.round((at.z + 8) * 10) / 10,
          Math.round((Math.PI / 2 - W.yaw) * 1000) / 1000];
}

// unsaved edits go into Data first: the game plays what's saved
async function savedFirst(){
  if (!S.edits || !S.edits.dirty) return true;
  const go = await ask('Save first?', 'The game plays what\'s saved in Data: your ' + S.edits.changed + ' changed and ' + S.edits.new + ' new things aren\'t yet.', 'Save and play');
  if (!go) return false;
  await save();
  for (let k = 0; k < 120; k++){            // (Save loads the game's files again: wait for that)
    await new Promise(r => setTimeout(r, 500));
    const s = await get('/api/state');
    if (!s.loading && !s.edits.dirty) return true;
  }
  return false;
}

async function playStart(body, label){
  if (!(await savedFirst())) return;
  await busy(label, async () => {
    const r = await post('/api/play', body);
    if (r.error){ fail(r.error); return; }
    toast(label + ': Skyrim is starting through ' + r.via + (r.saved ? '. Load your save from its menu: you go to the spot then.' :
      '. It goes straight in, past the title screen.') + ' Skyforge puts things back when it closes.', 'ok', 9000);
  });
}

async function playHere(point, give){
  if (!S.openCell){ toast('Open a place first: Play here starts where the view looks'); return; }
  const p = playSpot(point);
  const options = Object.assign({}, PLAY);
  await playStart({mode: 'here', cell: S.openCell, p, give, options}, give ? 'Give it to me' : 'Play here');
}
async function openInGame(){ await playStart({mode: 'open'}, 'Open in game'); }
function giveItem(key, count){ return playHere(null, {key, count: count || 1}); }

// the options, before playing (from the toolbar's arrow, or World › Play here options)
async function playOptions(then){
  const saves = await get('/api/saves').catch(() => []);
  const box = document.createElement('div');
  const tick = (k, label, tip) => `<label class="pt" title="${esc(tip)}"><input type="checkbox" data-k="${k}" ${PLAY[k] ? 'checked' : ''}> ${label}</label>`;
  box.innerHTML = `<div class="prefs">` +
    `<span class="lab">Character</span><select id="po-save"><option value="">A new one (the game's default)</option>` +
    saves.map(s => `<option value="${esc(s.file)}">${esc(s.name)}, level ${s.level} · ${esc(s.place)} · ${new Date(s.when * 1000).toLocaleDateString()}</option>`).join('') + `</select>` +
    `<span class="lab">While testing</span><div class="ptoggles">` +
    tick('god', 'Invulnerable', 'tgm: no harm, no running out of magicka or stamina') +
    tick('unseen', 'Unseen', 'tdetect: no one notices you') +
    tick('noclip', 'Through walls', 'tcl: fly through walls and floors') +
    tick('noai', 'AI off', 'tai: people and creatures stand still') +
    tick('map', 'Whole map', 'tmm 1: every map marker shown') + `</div>` +
    `<span class="lab">Hour</span><div class="hourrow"><input type="range" id="po-hour" min="0" max="24" step="0.5" value="${PLAY.hour === '' ? 12 : PLAY.hour}" ${PLAY.hour === '' ? 'disabled' : ''}>` +
    `<label><input type="checkbox" id="po-hourset" ${PLAY.hour !== '' ? 'checked' : ''}> set</label><span id="po-hourv" class="mono">${PLAY.hour === '' ? 'as it is' : PLAY.hour + ':00'}</span></div>` +
    `</div><p class="note">A new character goes straight in, past the title screen (the game's default prisoner, no quests started). A saved one: load it from Skyrim's menu and you're taken here. Skyrim.ini and plugins.txt go back as they were when the game closes.</p>`;
  box.querySelector('#po-save').value = PLAY.save || '';
  const hr = box.querySelector('#po-hour'), hs = box.querySelector('#po-hourset'), hv = box.querySelector('#po-hourv');
  const hourShow = () => { hv.textContent = hs.checked ? Math.floor(hr.value) + ':' + (hr.value % 1 ? '30' : '00') : 'as it is'; hr.disabled = !hs.checked; };
  hr.oninput = hourShow; hs.onchange = hourShow;
  const go = await dialog({title: 'Play here', body: box, width: 560, buttons: [['Cancel', null], ['Keep', 'keep'], ['Play here', 'play', true]]});
  if (!go) return;
  PLAY.save = box.querySelector('#po-save').value;
  for (const c of box.querySelectorAll('[data-k]')) PLAY[c.dataset.k] = c.checked;
  PLAY.hour = hs.checked ? +hr.value : '';
  playSave();
  if (go === 'play') (then || playHere)();
}

// ---------- the toolbar, the menus, the right-click menu, the record panel ----------
(() => {
  const grp = document.createElement('div');
  grp.className = 'tgrp';
  grp.innerHTML = `<button class="tb tplay" id="t-play" title="Play here: start Skyrim where the view looks">${icon('play')}<span>Play</span></button>` +
    `<button class="tb" id="t-playopt" title="Play here options: character, invulnerable, unseen…">${icon('down')}</button>`;
  $('toolbar').appendChild(grp);
  $('t-play').onclick = () => playHere();
  $('t-playopt').onclick = () => playOptions();
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push(sep,
    {label: 'Play here', key: 'F5', run: () => playHere()},
    {label: 'Play here options…', run: () => playOptions()},
    {label: 'Open in game', run: openInGame});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.key === 'F5'){ e.preventDefault(); playHere(); }
  });
})();
(() => {
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Play here', icon: 'play', group: 'Go', gicon: 'door', key: 'F5', run: () => playHere(point || S.ctxPoint)});
    if (W.sel.length === 1){
      const t = W.sel[0].userData.thing;
      if (GIVEABLE.has(t.type)) E.push({label: 'Give it to me', icon: 'plus', group: 'Go', run: () => giveItem(t.bkey)});
    }
    return E;
  };
  const _rec = recordEntries;
  recordEntries = (key, edid) => {
    const E = _rec(key, edid);
    if (GIVEABLE.has(S.kind)) E.splice(2, 0, {label: 'Give it to me', icon: 'play', quick: true, run: () => giveItem(key)});
    return E;
  };
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const acts = $('rec-body').querySelector('.rc-acts');
    const type = (thing && thing.type) || ($('rec-body').querySelector('.badge') || {}).textContent;
    if (acts && GIVEABLE.has(type)){
      const b = document.createElement('button');
      b.innerHTML = icon('play') + 'Give it to me';
      b.onclick = () => giveItem(thing ? thing.bkey : key);
      acts.appendChild(b);
    }
  };
})();

// ---------- while the game runs ----------
(() => {
  const _poll = showEdits;
  showEdits = e => {
    _poll(e);
    const p = S.state && S.state.play;
    const el = $('st-play');
    if (el){ el.classList.toggle('on', !!(p && p.running)); el.textContent = p && p.running ? (p.phase === 'running' ? '▶ Skyrim running' : '▶ Skyrim starting') : ''; }
  };
})();
