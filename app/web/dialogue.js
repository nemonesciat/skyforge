// ---------- a person's Dialogue card (server npc_dialogue / dialogue_add / dialogue_line) ----------
// Right-click someone in the Render Window › Dialogue: the Record panel shows what they say, grouped by what the
// player says to start it, without leaving the view. A line changes where it stands; Add a line makes what the CK
// would (the plugin's dialogue quest once, a branch, the topic, the response only for this person), one Undo.
function isPerson(key, thing){
  return (thing && (thing.actor || thing.type === 'NPC_')) || false;
}

async function dialogueCard(key, focus, into){
  const body = into || $('rec-body');           // (the character sheet's Talk tab draws it in its own box)
  if (!body) return;
  let d;
  try { d = await get('/api/dialogue?key=' + encodeURIComponent(key)); } catch (e) { return; }
  if (!d || d.error) return;
  let card = body.querySelector('.dlg-card');
  if (!card){
    card = document.createElement('div');
    card.className = 'card dlg-card';
    const after = body.querySelector('.sca') || body.querySelector('details.card');
    after ? body.insertBefore(card, after) : body.appendChild(card);
  }
  const who = esc(d.name || 'They');
  card.innerHTML = `<h5>${icon('person')}Dialogue${d.topics.length ? ' <em>' + d.topics.length + '</em>' : ''}</h5><div class="cb">` +
    (d.topics.length ? d.topics.map((t, ti) => `<div class="dl-t" data-ti="${ti}"><div class="dl-p" title="${esc(t.edid)}${t.quest ? ' · ' + esc(t.quest) : ''}">` +
      `<a data-go="${esc(t.topic)}">${t.player ? '“' + esc(t.player) + '”' : '<em>' + esc(t.kind || 'Topic') + '</em>' + (t.edid ? ' · ' + esc(t.edid) : '')}</a></div>` +
      t.lines.map(l => l.text.map((tx, n) => `<div class="dl-l${l.new ? ' new' : ''}"><textarea rows="1" data-info="${esc(l.info)}" data-n="${n}" title="${esc(l.info)}">${esc(tx)}</textarea>` +
        (l.own ? `<button class="ib dl-v${(l.voiced || []).includes(n + 1) ? ' on' : ''}" data-voice="${esc(l.info)}" data-vn="${n + 1}" title="${(l.voiced || []).includes(n + 1) ? 'Voiced: hear it, or change it' : 'Give it a voice: a recording' + (d.speech === '' ? '' : ', or ' + esc(d.speech || 'Windows\' voice') + ' for now')}">${icon('play')}</button>` :
          gameVoiceButton(l, n, d.vt)) +
        (n === 0 ? `<a class="ib" data-go="${esc(l.info)}" title="Everything about this response">${icon('record')}</a>` : '') + `</div>`).join('')).join('') +
      `<button class="rp-add" data-act="more" data-topic="${esc(t.topic)}">${icon('plus')} Another answer</button></div>`).join('') :
      `<div class="empty-note">No lines of their own yet (lines for their voice or faction aren't listed here).</div>`) +
    `<div class="dl-add"><input class="dl-pl" placeholder="The player says…"><textarea class="dl-np" rows="2" placeholder="${who} answers… (Enter adds it)"></textarea>` +
    `<div class="dl-btns"><button data-act="add">${icon('plus')} Add a line</button>` +
    `<button data-act="greet" title="What they say when you talk to them (a Hello line)">${icon('person')} Greeting</button></div></div></div>`;
  for (const a of card.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  // (a line's voice: speech as a stand-in (Windows' voice; eSpeak NG on Linux: d.speech, '' = none), or a recording;
  // Save puts it where the game looks, with its .lip. A line of the game's: its own voice can be heard, and one given
  // here is saved at the game's path for this person's voice type (d.vt), the record untouched)
  for (const b of card.querySelectorAll('[data-voice]')) b.onclick = e => voiceMenu(e, {info: b.dataset.voice, n: +b.dataset.vn,
    vt: b.dataset.vt || '', game: b.dataset.game === '1', on: b.classList.contains('on'), speech: d.speech, female: d.female,
    fuz: d.fuz, after: () => dialogueCard(key, false, into)});
  if (d.lips === false && card.querySelector('[data-voice]') && !card.querySelector('.dl-nolip'))
    card.querySelector('.cb').insertAdjacentHTML('afterbegin', `<p class="note dl-nolip">${icon('info')} Lip files need the Creation Kit's LipGenerator (Tools\\LipGen): voices are saved without them.</p>`);
  const grow = ta => { ta.style.height = 'auto'; ta.style.height = ta.scrollHeight + 'px'; };
  for (const ta of card.querySelectorAll('textarea[data-info]')){
    grow(ta);
    ta.oninput = () => grow(ta);
    ta.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey){ e.preventDefault(); ta.blur(); } };
    ta.onchange = async () => {
      const got = await post('/api/dialogue/line', {info: ta.dataset.info, n: +ta.dataset.n, text: ta.value});
      if (got.error) return fail(got.error);
      showEdits(got.edits);
    };
  }
  const pl = card.querySelector('.dl-pl'), np = card.querySelector('.dl-np'), add = card.querySelector('[data-act=add]');
  const doAdd = async (topic) => {
    const says = topic ? await askText('Another answer', d.name + ' says') : np.value.trim();
    if (!says) return;
    if (!topic && !pl.value.trim()) { pl.focus(); return toast('What does the player say?'); }
    const got = await post('/api/dialogue/add', topic ? {npc: d.npc, topic, says} : {npc: d.npc, player: pl.value.trim(), says});
    if (got.error) return fail(got.error);
    showEdits(got.edits);
    toast('Added: it\'s in your plugin when you Save', 'ok');
    dialogueCard(key, !topic, into);
  };
  add.onclick = () => pressing(add, () => doAdd());
  np.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey){ e.preventDefault(); pressing(add, () => doAdd()); } };
  pl.onkeydown = e => { if (e.key === 'Enter'){ e.preventDefault(); np.focus(); } };
  for (const b of card.querySelectorAll('[data-act=more]')) b.onclick = () => doAdd(b.dataset.topic);
  card.querySelector('[data-act=greet]').onclick = async () => {
    const says = np.value.trim() || await askText('Greeting', d.name + ' says, when you talk to them');
    if (!says) return;
    const got = await post('/api/dialogue/greeting', {npc: d.npc, says});
    if (got.error) return fail(got.error);
    showEdits(got.edits);
    toast('Greeting added: it\'s in your plugin when you Save', 'ok');
    dialogueCard(key, false, into);
  };
  if (focus){ card.scrollIntoView({block: 'nearest'}); pl.focus(); }
}

// ---------- a line's voice: hear it, speak it, a recording, take it away (server voice_set, GET /api/voice) ----------
// o: {info, n, vt ('' = every voice type the game says it in), game (a line of the game's: its own voice can be
// heard; one given here goes at the game's own path when you Save), on (voiced here), speech, female, fuz (the CK's
// xWMAEncode is there: the game's .fuz can be played), after}
function voiceUrl(o, game){
  return '/api/voice?info=' + encodeURIComponent(o.info) + '&n=' + o.n + (o.vt ? '&vt=' + encodeURIComponent(o.vt) : '') + (game ? '&game=1' : '') + '&t=' + Date.now();
}
function hearVoice(o, game){
  const url = voiceUrl(o, game);
  new Audio(url).play().catch(async () => {
    const r = await fetch(url).then(x => x.json()).catch(() => null);
    fail((r && r.error) || 'It can\'t be played here');
  });
}
function voiceMenu(e, o){
  const set = async (body, what) => {
    const got = await busy(what, () => post('/api/voice', Object.assign({info: o.info, n: o.n}, o.vt ? {vt: o.vt} : {}, body)));
    if (got.error) return fail(got.error);
    showEdits(got.edits);
    if (!body.remove) hearVoice(o, false);
    if (o.game) toast(body.remove ? 'Save takes your voice away: the game\'s own is heard again' : 'Save puts it at the game\'s own path for ' + (o.vt || 'each voice type'), 'ok');
    if (o.after) o.after();
  };
  const pickWav = () => {
    const f = document.createElement('input');
    f.type = 'file'; f.accept = '.wav,.fuz,.xwm,audio/wav';
    f.onchange = () => {
      const file = f.files[0]; if (!file) return;
      const kind = (/\.(fuz|xwm)$/i.exec(file.name) || [0, 'wav'])[1].toLowerCase();
      const rd = new FileReader();
      rd.onload = () => set({[kind]: String(rd.result).split(',')[1]}, 'Reading ' + file.name);
      rd.readAsDataURL(file);
    };
    f.click();
  };
  const sp = o.speech || (o.speech === '' ? 'no speech here' : 'Windows\' voice');
  cmShow(e, [
    o.game ? {label: 'Hear the game\'s', icon: 'play', quick: true, disabled: !o.fuz, title: o.fuz ? '' : 'Needs the Creation Kit\'s xWMAEncode (Tools\\Audio)', run: () => hearVoice(o, true)} : null,
    {label: o.game ? 'Hear yours' : 'Hear it', icon: 'play', quick: true, disabled: !o.on, run: () => hearVoice(o, false)},
    {label: (o.on ? 'Speak it again (' : 'Speak it (') + sp + ')', icon: 'person', quick: true,
     disabled: o.speech === '', title: o.speech === '' ? 'Install espeak-ng for spoken stand-ins' : '', run: () => set({female: o.female}, 'Speaking the line')},
    {label: 'Use a recording (.wav, .fuz, .xwm)…', icon: 'file', quick: true, run: pickWav,
     title: 'A .fuz keeps its own lip file; a .fuz or .xwm needs the Creation Kit’s xWMAEncode (Tools › Audio)'},
    {label: 'Record with the microphone…', icon: 'play', quick: true, run: () => recordLine(o, set),
     title: 'Record it here, hear it back, then use it (the Creation Kit\'s Record / Preview / Save)'},
    {label: 'Voice file names…', icon: 'list', quick: true, run: () => voiceNames(o)},
    {label: o.game ? 'Take your voice away' : 'Take the voice away', icon: 'x', danger: true, disabled: !o.on, run: () => set({remove: true}, 'Taking the voice away')},
  ].filter(Boolean), {plain: true});
}
// Where the game looks for the line's voice, a path a voice type (a tester, 3 Dec 2026): to find the game's own file,
// or to name one made elsewhere so it replaces it
async function voiceNames(o){
  const d = await get('/api/voice/names?info=' + encodeURIComponent(o.info)).catch(e => ({error: String(e)}));
  if (d.error) return fail(d.error);
  const line = (d.lines || []).find(l => l.n === o.n) || {files: []};
  const files = line.files.filter(f => !o.vt || f.vt.toLowerCase() === o.vt.toLowerCase());
  const box = document.createElement('div');
  box.innerHTML = files.length ? `<p class="note">Under Data. The game plays the .fuz, else .xwm, else .wav with its .lip.</p>` +
    `<div class="vn-list">${files.map((f, i) => `<div class="vn-row"><span class="vn-vt">${esc(f.vt)}</span>` +
      `<code class="mono vn-p" title="${esc(f.path)}.fuz">${esc(f.path)}.fuz</code><button class="ib" data-i="${i}" title="Copy the path">${icon('copy')}</button></div>`).join('')}</div>`
    : `<p class="note">${esc(d.note || 'No file name for this line.')}</p>`;
  for (const b of box.querySelectorAll('[data-i]')) b.onclick = () => {
    navigator.clipboard.writeText(files[+b.dataset.i].path + '.fuz').then(() => toast('Copied'), () => toast('Couldn’t copy: select the path instead', 'err'));
  };
  if (!document.getElementById('vn-css')){
    const css = document.createElement('style'); css.id = 'vn-css';
    css.textContent = `.vn-list{max-height:50vh;overflow:auto}.vn-row{display:flex;align-items:center;gap:8px;padding:3px 0}
      .vn-vt{flex:0 0 150px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
      .vn-p{flex:1;font-size:11.5px;overflow-wrap:anywhere;user-select:all}`;
    document.head.appendChild(css);
  }
  dialog({title: 'Voice file of line ' + o.n, body: box, width: 760, buttons: [['Close', null, true]]});
}
// (a game line's button: l.types {n: [voice types]} from the server; for a person, only their own voice type)
function gameVoiceButton(l, n, vt){
  const types = (l.types || {})[n + 1] || [];
  // (a line no voice type says keeps the button's room, so its text lines up with the others; a tester, 5 Dec 2026)
  if (!types.length) return `<button class="ib dl-v" disabled title="No voice type says this line, so it can't have a voice file">${icon('play')}</button>`;
  const mine = vt ? types.find(t => t.toLowerCase() === vt.toLowerCase()) || '' : '';
  if (vt && !mine) return '';
  const on = (l.voiced || []).includes(n + 1);
  const who = mine || (types.length === 1 ? types[0] : types.length + ' voice types: ' + types.join(', '));
  return `<button class="ib dl-v dl-game${on ? ' on' : ''}" data-voice="${esc(l.info)}" data-vn="${n + 1}" data-vt="${esc(mine)}" data-game="1" ` +
    `title="${on ? 'Your voice for the game\'s line (' + esc(who) + '): hear it, or change it' : 'The game\'s line (' + esc(who) + '): hear it, or give it your own voice'}">${icon('play')}</button>`;
}

{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const r = $('rec-body') && $('rec-body').querySelector('.rc-head .badge');
    if (key && (isPerson(key, thing) || (r && r.textContent === 'NPC_'))) dialogueCard(key, DLG_FOCUS.on && !(DLG_FOCUS.on = false));
  };
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    const t = W.sel.length === 1 && W.sel[0].userData.thing;
    if (t && isPerson(t.key, t))
      // (a card of its own, wide enough for the lines: the character sheet's Talk tab, not the narrow Record panel;
      // the owner, 29 Nov 2026)
      E.splice(1, 0, {label: 'Dialogue', icon: 'person', quick: true, run: () => {
        if (typeof characterSheet === 'function'){ CS.tab.NPC_ = 'talk'; characterSheet(t.key); }
        else { DLG_FOCUS.on = true; openPanel('record'); showRecord(t.key, t); }
      }});
    return E;
  };
}
const DLG_FOCUS = {on: false};

// ---------- a response's spoken lines in the Record panel (schema 'responses': TRDT + text, notes, edits) ----------
const EMOTION = ['Neutral', 'Anger', 'Disgust', 'Fear', 'Sad', 'Happy', 'Surprise', 'Puzzled'];
RP_KINDS.responses = (el, f, r, send) => {
  const rows = f.value;
  const save = (v, label) => send({[f.path]: v}, label);
  el.innerHTML = rows.map((ln, j) => `<div class="qs" data-j="${j}"><textarea data-f="text" rows="2" placeholder="What they say">${esc(ln.text)}</textarea>` +
    `<div class="rp-cl"><select data-f="emotion" title="Emotion">${EMOTION.map((e, k) => `<option value="${k}" ${k === ln.emotion ? 'selected' : ''}>${e}</option>`).join('')}</select>` +
    `<input type="number" data-f="value" value="${ln.value}" min="0" max="100" title="How strongly (0-100)" style="width:56px">` +
    `<input data-f="notes" value="${esc(ln.notes)}" placeholder="Notes for the voice actor" style="flex:1;min-width:80px">` +
    `<button class="ib" data-act="rm" title="Take the line out">${icon('x')}</button></div>` +
    // (the CK's Speaker / Listener Idle Anim: an animation played with the line)
    `<div class="rp-cl dl-idles">` + [['speaker', 'Speaker idle', 'An animation the speaker plays with this line'], ['listener', 'Listener idle', 'An animation the one spoken to plays']].map(([k, l, t]) =>
      `<span class="rp-cf" title="${t}"><small>${l}</small> ${ln[k] ? `<a data-go="${esc(ln[k][0])}">${esc(ln[k][1] || ln[k][0])}</a><button class="ib" data-act="noidle" data-k="${k}" title="None">${icon('x')}</button>` : '<em>none</em>'}` +
      `<button class="ib" data-act="idle" data-k="${k}" title="Choose an idle animation">${icon('search')}</button></span>`).join('') + `</div></div>`).join('') +
    `<button class="rp-add" data-act="add">${icon('plus')} Line</button>`;
  for (const x of el.querySelectorAll('[data-f]')){
    x.onkeydown = e => { if (e.key === 'Enter' && x.tagName === 'INPUT') x.blur(); };
    x.onchange = () => {
      const j = +x.closest('[data-j]').dataset.j, v = qCopy(rows), fd = x.dataset.f;
      v[j][fd] = fd === 'emotion' || fd === 'value' ? (parseInt(x.value) || 0) : x.value;
      return save(v, 'Line ' + (j + 1));
    };
  }
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  for (const b of el.querySelectorAll('[data-act]')) b.onclick = async () => {
    const v = qCopy(rows);
    if (b.dataset.act === 'idle' || b.dataset.act === 'noidle'){
      const j = +b.closest('[data-j]').dataset.j, k = b.dataset.k;
      const got = b.dataset.act === 'noidle' ? '' : await pickRecord(b, ['IDLE'], k === 'speaker' ? 'Speaker idle' : 'Listener idle');
      if (got === null || got === undefined) return;
      v[j][k] = got ? [got, ''] : '';
      return save(v, (k === 'speaker' ? 'Speaker' : 'Listener') + ' idle, line ' + (j + 1));
    }
    if (b.dataset.act === 'add'){ v.push({emotion: 0, value: 50, number: v.length + 1, flags: 0, text: '', notes: '', edits: '', sound: ''}); return save(v, 'Add a line'); }
    v.splice(+b.closest('[data-j]').dataset.j, 1);
    v.forEach((x, k) => { x.number = k + 1; });
    return save(v, 'Take out a line');
  };
};

// ---------- a topic's responses (a DIAL in the Record panel) ----------
async function topicCard(key){
  const body = $('rec-body');
  let t;
  try { t = await get('/api/topic?key=' + encodeURIComponent(key)); } catch (e) { return; }
  if (!t || t.error) return;
  let card = body.querySelector('.tpc-card');
  if (!card){
    card = document.createElement('div');
    card.className = 'card tpc-card';
    const after = body.querySelector('.sca') || body.querySelector('details.card');
    after ? body.insertBefore(card, after) : body.appendChild(card);
  }
  card.innerHTML = `<h5>${icon('person')}Responses <em>${t.responses.length}</em></h5><div class="cb">` +
    t.responses.map(rs => `<div class="tpc-r${rs.new ? ' new' : ''}" data-go="${esc(rs.info)}" title="${esc(rs.info)}">` +
      `<div>${rs.lines.length ? rs.lines.map((l, n) => `<div class="tpc-l">` + (rs.own ?
        `<button class="ib dl-v${(rs.voiced || []).includes(n + 1) ? ' on' : ''}" data-voice="${esc(rs.info)}" data-vn="${n + 1}" title="${(rs.voiced || []).includes(n + 1) ? 'Voiced: hear it, or change it' : 'Give it a voice'}">${icon('play')}</button>` :
        gameVoiceButton(rs, n, '')) + `<span>${esc(l || '(no text)')}</span></div>`).join('') : '<em>no lines</em>'}</div>` +
      (rs.conds.length ? `<small>if ${esc(rs.conds.join(', '))}</small>` : '') + `</div>`).join('') +
    `<button class="rp-add" data-act="add">${icon('plus')} Response</button></div>`;
  for (const a of card.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  for (const b of card.querySelectorAll('[data-voice]')) b.onclick = e => {
    e.stopPropagation();
    const rs = t.responses.find(r => r.info === b.dataset.voice) || {};
    const types = (rs.types || {})[b.dataset.vn] || [];
    voiceMenu(e, {info: b.dataset.voice, n: +b.dataset.vn, vt: '', game: b.dataset.game === '1', on: b.classList.contains('on'),
      speech: t.speech, female: types.length > 0 && types.every(x => /^female/i.test(x)), fuz: t.fuz, after: () => topicCard(key)});
  };
  card.querySelector('[data-act=add]').onclick = async () => {
    const says = await askText('New response', 'What is said');
    if (!says) return;
    const got = await post('/api/dialogue/add', {topic: key, says});
    if (got.error) return fail(got.error);
    showEdits(got.edits);
    topicCard(key);
  };
}
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const b = $('rec-body') && $('rec-body').querySelector('.rc-head .badge');
    if (key && b && b.textContent === 'DIAL') topicCard(key);
  };
}

// ---------- a response's fragments (Begin, End): the CK's TIF__ script, compiled; only then does it change ----------
async function infoFragCard(key){
  const body = $('rec-body');
  let fr;
  try { fr = await get('/api/info/fragments?key=' + encodeURIComponent(key)); } catch (e) { return; }
  if (!fr || fr.error) return;
  let card = body.querySelector('.ifr-card');
  if (!card){
    card = document.createElement('div');
    card.className = 'card ifr-card';
    const after = body.querySelector('.sca') || body.querySelector('details.card');
    after ? body.insertBefore(card, after) : body.appendChild(card);
  }
  card.innerHTML = `<h5>${icon('file')}Papyrus <em class="mono">${esc(fr.script)}</em></h5><div class="cb">` +
    (fr.missing ? `<div class="sc-note">${icon('info')} ${esc(fr.script)}'s source isn't here: unpack the game's sources (Scripts panel) to change it.</div>` : '') +
    ['begin', 'end'].map(w => `<div class="ifr" data-w="${w}"><div class="qf-h"><span>${w === 'begin' ? 'When the line starts' : 'When the line ends'}` +
      `${fr[w] ? ' · ' + esc(fr[w].function) : ''}</span><button data-act="compile">${icon('play')} Compile</button></div>` +
      `<textarea class="qf-ta" spellcheck="false" wrap="off" rows="${Math.min(10, Math.max(2, ((fr[w] && fr[w].code) || '').split('\n').length + 1))}" ` +
      `placeholder="; akSpeaker is who says it, e.g. akSpeaker.SetRelationshipRank(Game.GetPlayer(), 1)">${esc((fr[w] && fr[w].code) || '')}</textarea><div class="sc-errs"></div></div>`).join('') + `</div>`;
  for (const box of card.querySelectorAll('.ifr')){
    const ta = box.querySelector('textarea'), errs = box.querySelector('.sc-errs'), btn = box.querySelector('[data-act=compile]');
    const run = () => pressing(btn, async () => {
      const got = await busy('Compiling ' + fr.script, () => post('/api/info/fragment', {key, which: box.dataset.w, code: ta.value}));
      if (got.error) return fail(got.error);
      if (!got.ok){
        errs.innerHTML = (got.errors || []).map(e => `<div class="sc-err">${icon('x')}<span class="mono">${e.line}:${e.col}</span> ${esc(e.text)}</div>`).join('') ||
          `<div class="sc-err">${icon('x')} ${esc((got.log || 'The compiler made nothing').trim().split('\n').slice(-2).join(' '))}</div>`;
        return toast('It didn\'t compile: the response is unchanged');
      }
      showEdits(got.edits);
      toast(ta.value.trim() ? 'Compiled: it runs when the line ' + (box.dataset.w === 'begin' ? 'starts' : 'ends') : 'The fragment is taken away', 'ok');
      infoFragCard(key);
    });
    btn.onclick = run;
    ta.onkeydown = e => {
      if (e.key === 'F7'){ e.preventDefault(); run(); }
      else if (e.key === 'Tab'){ e.preventDefault(); ta.setRangeText('\t', ta.selectionStart, ta.selectionEnd, 'end'); }
    };
  }
}
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const b = $('rec-body') && $('rec-body').querySelector('.rc-head .badge');
    if (key && b && b.textContent === 'INFO') infoFragCard(key);
  };
}

// ---------- a scene, read as it plays (server scene_outline): phases, who says what ----------
async function sceneCard(key){
  const body = $('rec-body');
  let sc;
  try { sc = await get('/api/scene?key=' + encodeURIComponent(key)); } catch (e) { return; }
  if (!sc || sc.error) return;
  let card = body.querySelector('.scn-card');
  if (!card){
    card = document.createElement('div');
    card.className = 'card scn-card';
    const first = body.querySelector('#rc-plain');
    first ? body.insertBefore(card, first) : body.appendChild(card);
  }
  const byPhase = {};
  for (const a of sc.actions) (byPhase[a.start || 0] = byPhase[a.start || 0] || []).push(a);
  card.innerHTML = `<h5>${icon('play')}Scene <em>${sc.phases} phase${sc.phases === 1 ? '' : 's'}</em></h5><div class="cb">` +
    (sc.quest ? `<div class="scn-q">In <a data-go="${esc(sc.quest)}">${esc(sc.quest_name || sc.quest)}</a>` +
      (sc.actors.length ? ` · with ${esc(sc.actors.join(', '))}` : '') + `</div>` : '') +
    Object.keys(byPhase).sort((a, b) => a - b).map(ph => `<div class="scn-p"><b>Phase ${+ph + 1}</b>` +
      byPhase[ph].map(a => `<div class="scn-a"><em>${esc(a.actor || '')}</em> ${a.kind === 'says' ? 'says' : esc(a.kind)}` +
        (a.what ? ` <a ${a.topic ? `data-go="${esc(a.topic)}"` : a.package ? `data-go="${esc(a.package)}"` : ''}>${esc(a.what)}</a>` : '') + `</div>`).join('') + `</div>`).join('') +
    `<div class="empty-note">Change it in the Scene field below.</div></div>`;
  for (const a of card.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
}
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const b = $('rec-body') && $('rec-body').querySelector('.rc-head .badge');
    if (key && b && b.textContent === 'SCEN') sceneCard(key);
  };
}
