// ---------- Play here, Play, Give it to me ----------
// Play here starts Skyrim where the view looks (or where you right-clicked), facing the way the camera faces: as a
// fresh character or one of your saved ones, with the toggles you chose (invulnerable, unseen, through walls, AI
// off, the whole map, the hour). Give it to me does the same with an item lying at your feet. Play (Shift+F5; was Open in game) starts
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

// Edits not saved yet go with the game in a test copy (Skyforge Play.esp, gone when the game closes): your plugin
// stays as it was saved until you Save.
async function playStart(body, label){
  await busy(label, async () => {
    const r = await post('/api/play', body);
    if (r.error){ fail(r.error); return; }
    toast(label + ': Skyrim is starting through ' + r.via + (r.saved ? '. Load your save from its menu.' :
      '. It goes straight in, past the title screen.') + (r.unsaved ? ' Your unsaved edits come too, as a test copy: Save keeps them.' : '') +
      (r.laid ? ` Your extra data folders are laid into Data for it (${r.laid.files.toLocaleString()} files${r.laid.copied ? ', ' + r.laid.copied.toLocaleString() + ' copied from another drive' : ''}).` : '') +
      ' Skyforge puts things back when it closes.', 'ok', 10000);
    if (r.console && r.console.length) playConsole(r.console, r.saved);
    if (r.warnings && r.warnings.length){ if (((r.overridden && r.overridden.length) || r.gaps) && typeof overrideToast === 'function') overrideToast(r); else toast(r.warnings.join(' '), 'warn', 14000); }
  });
}

// (what the game can't be told before it starts: lines for its console (the ~ key), one to copy; Skyrim runs no
// start-up command (it reads sStartingConsoleCommand only as it closes: docs/exe-research.md))
async function playConsole(lines, saved){
  const body = document.createElement('div');
  body.className = 'pcon';
  const text = lines.join('\n');
  body.innerHTML = `<p>${saved ? 'Once your save has loaded, open' : 'Once you\'re in, open'} the console with <b>~</b> and type:</p>` +
    `<pre class="pcon-l">${esc(text)}</pre>` +
    `<p class="note">One line at a time, Enter after each. ${saved ? 'The first one takes you to the spot.' : ''}</p>`;
  const go = await dialog({title: 'In the game\'s console', body, width: 420, buttons: [['Copy', 'copy'], ['Close', true, true]]});
  if (go === 'copy'){
    try { await navigator.clipboard.writeText(text); toast('Copied: paste it into the console line by line'); }
    catch (e){ toast('Couldn\'t copy: type them as shown'); }
  }
}

async function playHere(point, give){
  if (!S.openCell){ toast('Open a place first: Play here starts where the view looks'); return; }
  const p = playSpot(point);
  const options = Object.assign({}, PLAY);
  await playStart({mode: 'here', cell: S.openCell, p, give, options}, give ? 'Give it to me' : 'Play here');
}
// (Play: the game as usual with what Start with says (an MO2 profile's mods, SKSE…) and your plugin, no starting
// spot; Play here starts at the view)
async function openInGame(){ await playStart({mode: 'open'}, 'Play'); }
function giveItem(key, count){ return playHere(null, {key, count: count || 1}); }

// the options, before playing (from the toolbar's arrow, or World › Play here options)
async function playOptions(then){
  const saves = await get('/api/saves').catch(() => []);
  const W8 = await get('/api/playwith').catch(() => ({choices: [{id: 'game', title: 'The game as installed', exes: []}], chosen: 'game', exe: null}));
  const box = document.createElement('div');
  const tick = (k, label, tip) => `<label class="pt" title="${esc(tip)}"><input type="checkbox" data-k="${k}" ${PLAY[k] ? 'checked' : ''}> ${label}</label>`;
  box.innerHTML = `<div class="prefs">` +
    // (Start with: an MO2 profile's mods laid over the game, MO2 itself not needed; or the game as installed)
    `<span class="lab">Start with</span><select id="po-with" title="Whose mods the game starts with: a Mod Organizer 2 profile (laid over the game as MO2 does, MO2 not needed), or the game as installed">` +
    W8.choices.map(c => `<option value="${esc(c.id)}">${esc(c.title)}</option>`).join('') + `</select>` +
    `<span class="lab">Program</span><select id="po-exe" title="Which of the profile's programs starts the game: SKSE, the game itself…"></select>` +
    `<span class="lab">Screen</span><select id="po-screen" title="Which screen the game opens on: Skyforge puts its window there once it shows">` +
    `<option value="">The main screen (where Skyrim puts it)</option>` +
    (W8.screens || []).filter(m => !m.primary).map(m => `<option value="${esc(m.name)}">${esc(m.title)}</option>`).join('') + `</select>` +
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
    `</div><p class="note">A new character goes straight in, past the title screen (the game's default prisoner, no quests started). A saved one: load it from Skyrim's menu, then type the line Skyforge shows you in the console (~) to come here. The toggles and the hour are console lines too: Skyrim runs no start-up command. Your Skyrim.ini isn't touched; with an MO2 profile nothing of yours is written at all, otherwise SkyrimCustom.ini and plugins.txt go back as they were when the game closes.</p>`;
  box.querySelector('#po-save').value = PLAY.save || '';
  const pw = box.querySelector('#po-with'), pe = box.querySelector('#po-exe');
  const exesShow = keep => {
    const c = W8.choices.find(x => x.id === pw.value) || W8.choices[0];
    pe.innerHTML = c.exes.length ? c.exes.map(t => `<option>${esc(t)}</option>`).join('') : '<option value="">SKSE if it is there, else the game</option>';
    pe.disabled = !c.exes.length;
    if (keep && c.exes.includes(keep)) pe.value = keep;
    else if (c.exes.length) pe.value = c.exes.find(t => /skse/i.test(t)) || c.exes[0];
  };
  pw.value = W8.chosen; exesShow(W8.exe);
  box.querySelector('#po-screen').value = W8.screen || '';
  pw.onchange = () => exesShow(null);
  const hr = box.querySelector('#po-hour'), hs = box.querySelector('#po-hourset'), hv = box.querySelector('#po-hourv');
  const hourShow = () => { hv.textContent = hs.checked ? Math.floor(hr.value) + ':' + (hr.value % 1 ? '30' : '00') : 'as it is'; hr.disabled = !hs.checked; };
  hr.oninput = hourShow; hs.onchange = hourShow;
  const go = await dialog({title: 'Play here', body: box, width: 560, buttons: [['Cancel', null], ['Keep', 'keep'], ['Play', 'open'], ['Play here', 'play', true]]});
  if (!go) return;
  await post('/api/playwith', {id: pw.value, exe: pe.value || null, screen: box.querySelector('#po-screen').value}).catch(fail);
  PLAY.save = box.querySelector('#po-save').value;
  for (const c of box.querySelectorAll('[data-k]')) PLAY[c.dataset.k] = c.checked;
  PLAY.hour = hs.checked ? +hr.value : '';
  playSave();
  if (go === 'play') (then || playHere)();
  else if (go === 'open') openInGame();
}

// ---------- the toolbar, the menus, the right-click menu, the record panel ----------
(() => {
  const grp = document.createElement('div');
  grp.className = 'tgrp keep tgrp-play';
  // (two buttons, the owner, 10 Dec 2026: Play here starts in the place on screen; Play starts at the game's main menu)
  grp.innerHTML = `<button class="tb tplay" id="t-play" title="Play here: start Skyrim where the view looks">${icon('play')}<span>Play here</span></button>` +
    `<button class="tb tplay tplay2" id="t-playgame" title="Play: start Skyrim at its main menu, to load a save or begin a new game, with your plugin as it is now (Shift+F5)"><span>Play</span></button>` +
    `<button class="tb" id="t-playopt" title="Play here options: start with (an MO2 profile, SKSE…), character, invulnerable, unseen…">${icon('down')}</button>`;
  $('toolbar').appendChild(grp);
  $('t-play').onclick = () => playHere();
  $('t-playgame').onclick = () => openInGame();
  // (the tooltip says how it will start: through SKSE or not and why, and that MO2's mods need MO2 to start it)
  const PLAY_TIP = 'Play here: start Skyrim where the view looks';
  const howTip = () => get('/api/playhow').then(r => { $('t-play').title = PLAY_TIP + (r && r.say ? '. ' + r.say : ''); }).catch(() => {});
  $('t-play').addEventListener('mouseenter', howTip);
  howTip();
  $('t-playopt').onclick = () => playOptions();
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push(sep,
    {label: 'Play here', key: 'F5', run: () => playHere()},
    {label: 'Play', key: 'Shift+F5', run: openInGame},
    {label: 'Play here options…', run: () => playOptions()});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.key === 'F5'){ e.preventDefault(); e.shiftKey ? openInGame() : playHere(); }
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

// ---------- after the game: what happened (crashserve.py, crashlog.py) ----------
// Every game Play starts is watched (playtest.watch_run): when it closes, Play's state carries the run. A crash (a
// crash log written) or a likely one (no logger, closed within a minute or so) opens a window saying why in plain
// words; a game closed by hand says nothing. World › Play history… lists the last runs. (The owner, 7 Dec 2026, after a
// night of crashes nobody could name: "I want to know why my mod crashes".)
const PH = {seen: +(localStorage.getItem('skyforge-play-seen') || 0)};
setInterval(async () => {
  const last = S.state && S.state.play && S.state.play.last;
  if (!last || last.id <= PH.seen) return;
  PH.seen = last.id; localStorage.setItem('skyforge-play-seen', String(last.id));
  if (last.verdict === 'closed' || Date.now() - last.ended * 1000 > 15 * 60 * 1000) return;
  let r;
  try { r = await get('/api/play/report?id=' + last.id); } catch (e){ return; }
  playReport(r);
}, 2000);

function playDur(s){ s = +s || 0; return s < 120 ? s + ' s' : s < 7200 ? Math.round(s / 60) + ' min' : (s / 3600).toFixed(1) + ' h'; }
function playWhen(run){
  const d = new Date(run.started * 1000);
  return d.toLocaleDateString() + ' ' + d.toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
}
async function playReport(r){
  const run = r.run || {};
  const body = document.createElement('div');
  body.className = 'prep';
  body.innerHTML = `<p class="prep-h">${esc(r.headline || '')}</p>` +
    (r.said || []).map(s => `<p>${esc(s)}</p>`).join('') +
    `<p class="note">${esc(playWhen(run))} · ran ${playDur(run.seconds)}${run.active ? ' · ' + esc(run.active) : ''}${run.how ? ' · started through ' + esc(run.how) : ''}` +
    `${run.log ? '<br>' + esc(run.log) : ''}</p>`;
  const buttons = [];
  if (r.log) buttons.push(['The whole log', 'log']);
  if (r.get_logger) buttons.push(['Get Crash Logger', 'get']);
  if (run.verdict !== 'closed') buttons.push(['Find what crashes', 'find']);
  buttons.push(['Close', null, true]);
  const go = await dialog({title: run.verdict === 'crash' ? 'Skyrim crashed' : 'Skyrim closed early', body, width: 560, buttons});
  if (go === 'get') window.open(r.get_logger, '_blank');
  if (go === 'find') return findCrash();
  if (go === 'log'){
    const t = await get('/api/play/log?id=' + run.id).catch(e => ({text: e.message}));
    const box = document.createElement('div');
    box.innerHTML = `<p class="note">${esc(t.path || '')}</p><pre class="prep-log">${esc(t.text || '')}</pre>`;
    const g2 = await dialog({title: 'Crash log', body: box, width: 860, buttons: [['Copy', 'copy'], ['Close', null, true]]});
    if (g2 === 'copy') copyText(t.text || '', 'the crash log');
  }
}
async function playHistory(){
  const h = await get('/api/play/history').catch(e => ({runs: [], error: e.message}));
  const box = document.createElement('div');
  const word = {crash: 'Crashed', likely: 'Likely crashed', closed: 'Closed'};
  box.innerHTML = h.runs.length ? `<table class="prep-t"><tr><th>Started</th><th>Ran</th><th>How it ended</th><th>Plugin</th></tr>` +
    h.runs.map(x => `<tr data-id="${x.id}" class="${x.verdict === 'closed' ? '' : 'bad'}"><td>${esc(playWhen(x))}</td><td>${playDur(x.seconds)}</td>` +
      `<td>${esc(word[x.verdict] || x.verdict)}${x.verdict !== 'closed' ? ' ›' : ''}</td><td>${esc(x.active || '')}</td></tr>`).join('') + `</table>` +
    `<p class="note">The last ${h.runs.length} games started from Skyforge. A crashed one: click it for what happened.</p>`
    : `<p>No game has been started from Skyforge yet.</p>`;
  box.onclick = async e => {
    const tr = e.target.closest('tr[data-id]'); if (!tr || !tr.classList.contains('bad')) return;
    const r = await get('/api/play/report?id=' + tr.dataset.id).catch(err => ({headline: err.message, run: {}}));
    playReport(r);
  };
  await dialog({title: 'Play history', body: box, width: 600, buttons: [['Close', null, true]]});
}
{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Play history…', run: playHistory});
  const st = document.createElement('style');
  st.textContent = '.prep p{margin:0 0 8px}.prep .prep-h{font-weight:600;font-size:14px;word-break:break-word}' +
    '.prep-log{max-height:60vh;overflow:auto;font-size:11.5px;white-space:pre;background:var(--bg2,#111);padding:8px}' +
    '.prep-t{width:100%;border-collapse:collapse;font-size:12.5px}.prep-t td,.prep-t th{padding:4px 6px;text-align:left;border-bottom:1px solid var(--line)}' +
    '.prep-t tr.bad td{cursor:pointer}.prep-t tr.bad td:nth-child(3){color:var(--warn,#d9a441)}';
  document.head.appendChild(st);
}

// ---------- Find what crashes (findcrash.py, findcrashserve.py) ----------
// Rounds of Play here at the view, each from a test copy with only some kinds of the unsaved changes: alive after
// 90 s = it loads (Skyforge closes it), gone sooner = a crash. Halves until one kind is left, then loads it once more.
// Asked first, with how many times the game will start; Stop ends it between rounds.
async function findCrash(){
  if (!S.openCell){ toast('Open the place where it crashes first: each round starts the game where the view looks'); return; }
  if (S.state && S.state.play && S.state.play.running){ toast('Skyrim is running: close it first'); return; }
  const kinds = (S.state && S.state.edits) || {};
  const body = document.createElement('div');
  body.className = 'prep';
  body.innerHTML = `<p>Skyforge starts Skyrim here several times, each time with only some kinds of your unsaved placed things, ground and navmesh in a test copy, until one kind is left that makes it crash.</p>` +
    `<p>A round that's still running after 90 seconds counts as loading, and Skyforge closes the game. A crash log, when Crash Logger is installed, points the way and saves rounds.</p>` +
    `<p class="note">About 6 to 12 starts, each 2 to 3 minutes. Don't play meanwhile: leave the game alone. Your plugin and your unsaved changes aren't touched.</p>`;
  const go = await dialog({title: 'Find what crashes', body, width: 520, buttons: [['Cancel', null], ['Start', true, true]]});
  if (!go) return;
  const r = await post('/api/findcrash', {cell: S.openCell, p: playSpot(), options: Object.assign({}, PLAY)});
  if (r.error) return fail(r.error);
  findCrashWatch();
}
async function findCrashWatch(){
  const box = document.createElement('div');
  box.className = 'prep';
  let open = true, stopBtn = null;
  const draw = j => {
    const n = Object.keys(j.kinds || {}).length;
    const word = {crash: 'crashed', loads: 'loaded'};
    box.innerHTML = `<p class="prep-h">${esc(j.step || '')}</p>` +
      `<p class="note">${n} kinds · ${(j.steps || []).length} rounds so far · ${Math.round((j.seconds || 0) / 60)} min</p>` +
      `<table class="prep-t"><tr><th>#</th><th>Kinds in</th><th>Result</th></tr>` +
      (j.steps || []).map((s, i) => `<tr class="${s.got === 'crash' ? 'bad' : ''}"><td>${i + 1}</td><td>${esc(s.present.length > 4 ? s.present.length + ' kinds' : (s.present.join(', ') || 'none'))}</td><td>${word[s.got] || s.got} (${s.seconds} s)</td></tr>`).join('') + `</table>`;
  };
  const tick = async () => {
    let j;
    try { j = await get('/api/findcrash'); } catch (e){ setTimeout(tick, 3000); return; }
    if (open) draw(j);
    if (j.state === 'running'){ setTimeout(tick, 2000); return; }
    if (open) document.querySelectorAll('.dlg-back').forEach(b => { if (b.contains(box)) b.querySelector('.dlg-f button').click(); });
    findCrashDone(j);
  };
  setTimeout(tick, 500);
  const got = await dialog({title: 'Find what crashes', body: box, width: 560, buttons: [['Stop', 'stop'], ['Hide', null, true]]});
  open = false;
  if (got === 'stop'){ await post('/api/findcrash/stop', {}); toast('Stopping after this round; the game is closed'); }
}
async function findCrashDone(j){
  if (j.state === 'stopped') return toast('Find what crashes stopped');
  if (j.state === 'error') return fail(j.error || 'Find what crashes stopped');
  const r = j.result || {};
  const body = document.createElement('div');
  body.className = 'prep';
  body.innerHTML = `<p class="prep-h">${esc(r.found ? r.found + ' makes it crash' : 'No single kind found')}</p><p>${esc(r.why || '')}</p>` +
    (r.together && r.together.length ? `<p>Kinds that crash only together: ${esc(r.together.join(', '))}.</p>` : '') +
    `<p class="note">${(j.steps || []).length} rounds, ${Math.round((j.seconds || 0) / 60)} minutes. Nothing was changed: take that kind out (Changes panel), or fix its mesh, then Play again.</p>`;
  await dialog({title: 'Find what crashes', body, width: 520, buttons: [['Close', null, true]]});
}
{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Find what crashes…', run: findCrash});
}
