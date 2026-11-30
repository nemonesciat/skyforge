// ---------- sounds and music from your own files (server sound_import / sound_hear, sound.py) ----------
// New sound from a file… / New music track from a file…: a .wav (or an .xwm as it is) becomes a sound descriptor (and
// a sound marker to place it) or a music track, its file kept in Skyforge until Save copies it into the plugin's own
// folder (Sound\FX\<plugin>, Music\<plugin>), made .xwm with the Creation Kit's xwmaencode when it's installed.
// A sound record's Sound card plays it in the page (Hear it / Stop).
const SND = {audio: null, key: null};
function soundStop(){
  if (SND.audio){ SND.audio.pause(); SND.audio = null; }
  SND.key = null;
  for (const b of document.querySelectorAll('.snd-hear')) b.innerHTML = `${icon('play')}Hear it`;
}
function soundHear(key, btn){
  if (SND.key === key) return soundStop();
  soundStop();
  const a = new Audio('/api/sound?key=' + encodeURIComponent(key) + '&t=' + Date.now());
  SND.audio = a; SND.key = key;
  if (btn) btn.innerHTML = `${icon('x')}Stop`;
  a.onended = soundStop;
  a.play().catch(() => { soundStop(); fail('Nothing to hear here: the file isn\'t a .wav the page can play (an .xwm needs the Creation Kit\'s tools)'); });
}
function soundPick(kind){
  if (!S.state || !(S.state.active || S.state.new_name)) return fail('Start a plugin first (File › New plugin…): its sounds go in a folder named after it.');
  const f = document.createElement('input');
  f.type = 'file'; f.accept = '.wav,.xwm,audio/wav';
  f.onchange = () => {
    const file = f.files[0];
    if (!file) return;
    const rd = new FileReader();
    rd.onload = () => soundAsk(kind, file.name, String(rd.result).split(',')[1]);
    rd.readAsDataURL(file);
  };
  f.click();
}
async function soundAsk(kind, name, data){
  const music = kind === 'music';
  const stem = name.replace(/\.[^.]*$/, '').replace(/[^A-Za-z0-9_]+/g, '_').replace(/^_+|_+$/g, '') || 'Sound';
  const body = document.createElement('div');
  body.className = 'snd-new';
  body.innerHTML = `<div class="rp-row"><span>Editor ID</span><input class="snd-edid" value="${esc(stem)}"></div>` +
    (music ? '' : `<label class="snd-ck"><input type="checkbox" class="snd-marker" checked> Sound marker too, to place it</label>` +
      `<label class="snd-ck"><input type="checkbox" class="snd-loop"> Loops</label>`) +
    `<p class="note">${icon('info')} ${esc(name)} is kept in Skyforge until Save copies it into ${music ? 'Music' : 'Sound\\FX'}\\${esc((S.state.active || S.state.new_name).replace(/\.[^.]*$/, ''))}.</p>`;
  const got = await dialog({title: music ? 'New music track' : 'New sound', body, width: 440, buttons: [['Cancel', null],
    ['Bring in', b => ({edid: b.querySelector('.snd-edid').value.trim(), marker: !!(b.querySelector('.snd-marker') || {}).checked,
                        loop: !!(b.querySelector('.snd-loop') || {}).checked}), true]]});
  if (!got) return;
  const r = await busy('Bringing in ' + name, () => post('/api/sound/import', {kind, name, data, ...got}));
  if (r.error) return fail(r.error);
  showEdits(r.edits);
  await objectsChanged(r.key);
  await showRecord(r.key);
  toast((music ? 'Music track' : 'Sound') + ' made' + (r.keys.length > 1 ? ' with its marker' : '') + ': Save copies it to ' + (S.state && S.state.mo2 ? 'the plugin\'s folder in MO2, ' : S.state && S.state.folders ? 'the plugin\'s folder, ' : 'Data\\') + r.file +
    (r.note ? '. ' + r.note : r.xwm ? ' (made .xwm)' : ''), r.note ? '' : 'ok', 7000);
}
async function soundCard(key){
  const body = $('rec-body');
  let card = body.querySelector('.snd-card');
  if (!card){
    card = document.createElement('div');
    card.className = 'card snd-card';
    const first = body.querySelector('#rc-plain');
    first ? body.insertBefore(card, first) : body.appendChild(card);
  }
  card.innerHTML = `<h5>${icon('play')}Sound</h5><div class="cb"><button class="snd-hear">${icon('play')}Hear it</button></div>`;
  card.querySelector('.snd-hear').onclick = e => soundHear(key, e.currentTarget);
}
{
  const SOUND_KINDS = new Set(['SNDR', 'MUST', 'SOUN']);
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const b = $('rec-body') && $('rec-body').querySelector('.rc-head .badge');
    if (key && b && SOUND_KINDS.has(b.textContent) && !thing) soundCard(key);
  };
  const items = [{label: 'New sound from a file…', icon: 'plus', run: () => soundPick('sound')},
                 {label: 'New music track from a file…', icon: 'plus', run: () => soundPick('music')}];
  const _rec = recordEntries;
  recordEntries = (key, edid) => {
    const E = _rec(key, edid);
    if (SOUND_KINDS.has(S.kind)) E.splice(2, 0, {label: 'Hear it', icon: 'play', quick: true, run: () => soundHear(key)},
      ...items.map(i => ({...i, group: 'New', gicon: 'plus'})));
    return E;
  };
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push(...items.map(i => ({...i, group: 'Tools', gicon: 'file'})));
    return E;
  };
  const file = MENUS.find(m => m[0] === 'File')[1];
  const at = file.findIndex(x => x.label === 'Data…');
  file.splice(at + 1, 0, ...items.map(i => ({label: i.label, run: i.run, off: () => !S.state || !(S.state.active || S.state.new_name)})));
}
