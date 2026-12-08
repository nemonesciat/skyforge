// ---------- Find Text and the Dialogue library (CK parity: Edit › Find Text, Character › Filtered Dialogue) ----------
// A tester's idea, 3 Dec 2026: "a centralized Dialogue Library ... search a phrase like 'I'm hungry' ... an NPC filter
// ... the .fuz voice file for each line, play, export or replace". textserve.py reads every text the load order shows
// (names, descriptions, books, lines, prompts, journal, objectives, buttons) once a load; the page searches it.
// Two tabs: All text (any kind) and Dialogue (lines only, by who says them, voice type, quest; each line's voice can be
// heard, exported or replaced). A row opens its record. Edit › Find Text… (Ctrl+Alt+F), Character › Dialogue library….
// Ctrl+F stays the browser's own find, which works in every window (a tester, 5 Dec 2026, after a build had taken it
// for Find Text: "the version before this build was good"). Replace… (Ctrl+H) takes what's typed, and the kind
// chosen (Dialogue lines only replaces lines), to Search and replace's Text tab.
const FT = {player: false, also: true, speakerVt: '', tab: 'all', q: '', kind: '', speaker: null, vt: '', quest: null, rows: [], seq: 0, vts: null, more: false, total: 0, sel: new Set(), last: -1};
const FT_KINDS = [['', 'Every kind'], ['INFO', 'Dialogue lines'], ['DIAL', 'Topics'], ['QUST', 'Quests'], ['BOOK', 'Books'],
  ['MESG', 'Messages'], ['NPC_', 'Characters'], ['WEAP', 'Weapons'], ['ARMO', 'Armour'], ['MISC', 'Misc. items'],
  ['SPEL', 'Spells'], ['MGEF', 'Magic effects'], ['PERK', 'Perks'], ['LCTN', 'Locations'], ['CELL', 'Cells'],
  ['LSCR', 'Load screens'], ['ACTI', 'Activators'], ['CONT', 'Containers'], ['FURN', 'Furniture'], ['ALCH', 'Potions and food']];

const ftBox = document.createElement('div');
ftBox.className = 'ft';
panel('findtext', 'Find Text', 'search', ftBox);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('findtext')) && !DOCK.layout.float.findtext &&
    !DOCK.layout.closed.includes('findtext')) DOCK.layout.closed.push('findtext');
new ResizeObserver(() => { if (ftBox.offsetWidth && !ftBox.childElementCount) ftDraw(); }).observe(ftBox);

function findTextOpen(tab, text){
  if (tab) FT.tab = tab;
  if (text){ FT.q = text; setTimeout(ftSearch); }
  // (the first time over the Render Window: the lines want room; after that where it was left)
  const r = document.getElementById('render').getBoundingClientRect();
  openPanel('findtext', {x: r.left + 40, y: r.top + 40, w: Math.max(360, Math.min(820, innerWidth - r.left - 60)), h: Math.min(620, r.height - 70)});
  ftDraw();
  const q = ftBox.querySelector('.ft-q'); if (q){ q.focus(); q.select(); }
}

function ftDraw(){
  const dlg = FT.tab === 'dialogue';
  const nm = x => x ? esc(x.name || x.key) : '';
  ftBox.innerHTML = `<div class="ft-tabs"><button data-t="all" class="${dlg ? '' : 'on'}" title="Every text the player sees: names, descriptions, books, lines, journal, objectives">All text</button>` +
    `<button data-t="dialogue" class="${dlg ? 'on' : ''}" title="What people say: by who says it, voice type or quest, with each line's voice">Dialogue</button></div>` +
    `<div class="ft-top"><div class="filter">${icon('search')}<input class="ft-q" placeholder="${dlg ? 'What they say: I\u2019m hungry' : 'Text: a name, a line, a book\u2019s words'}" spellcheck="false" value="${esc(FT.q)}"></div>` +
    (dlg ? '' : `<select class="ft-kind" title="Only this kind">${FT_KINDS.map(([k, l]) => `<option value="${k}" ${k === FT.kind ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>` +
      `<button class="ft-rep" title="Replace this text with other text in names, descriptions, book text, prompts and short names: a list of what would change first, one Undo (Ctrl+H)">${icon('swap')}Replace…</button>`) + `</div>` +
    (dlg ? `<div class="ft-flt"><select class="ft-who-says" title="What people say, or what the player says (the CK's Edit Player Dialogue)">` +
      `<option value="0" ${FT.player ? '' : 'selected'}>They say</option><option value="1" ${FT.player ? 'selected' : ''}>The player says</option></select>` +
      `<button class="ft-pick" data-p="speaker" title="Only lines this person says (or that are kept for them)">${icon('person')}${FT.speaker ? nm(FT.speaker) : 'Anyone'}</button>` +
      (FT.speaker ? `<button class="ib" data-x="speaker" title="Anyone">${icon('x')}</button>` +
        `<select class="ft-also" title="Lines kept for them by name, or everything their voice type says too (most of what a person says)">` +
        `<option value="0" ${FT.also ? '' : 'selected'}>Kept for them</option><option value="1" ${FT.also ? 'selected' : ''}>With their voice${FT.speakerVt ? ' (' + esc(FT.speakerVt) + ')' : ''}</option></select>` : '') +
      `<select class="ft-vt" title="Only lines with this voice type">${['<option value="">Any voice</option>'].concat((FT.vts || []).map(v => `<option ${v === FT.vt ? 'selected' : ''}>${esc(v)}</option>`)).join('')}</select>` +
      `<button class="ft-pick" data-p="quest" title="Only lines of this quest's topics">${icon('file')}${FT.quest ? nm(FT.quest) : 'Any quest'}</button>` +
      (FT.quest ? `<button class="ib" data-x="quest" title="Any quest">${icon('x')}</button>` : '') +
      `<button class="ft-exp" title="Every line these filters find, as the Creation Kit's Export Dialogue writes them for voice actors: a table (voice type, file, quest, topic, what the player said, the line, emotion, notes) that opens in a spreadsheet">${icon('save')}Export</button></div>` : '') +
    `<div class="ft-n"></div><div class="ft-list"></div>`;
  for (const b of ftBox.querySelectorAll('[data-t]')) b.onclick = () => { FT.tab = b.dataset.t; ftDraw(); ftBox.querySelector('.ft-q').focus(); };
  const q = ftBox.querySelector('.ft-q');
  let timer = null;
  q.oninput = () => { clearTimeout(timer); timer = setTimeout(() => { FT.q = q.value; ftSearch(); }, 250); };
  q.onkeydown = e => {
    e.stopPropagation();
    if (e.key === 'Enter'){ clearTimeout(timer); FT.q = q.value; ftSearch(); }
    else if (e.ctrlKey && !e.altKey && !e.shiftKey && (e.key === 'h' || e.key === 'H')){ e.preventDefault(); ftReplace(); }
    else if (e.ctrlKey && !e.altKey && !e.shiftKey && (e.key === 'f' || e.key === 'F')){ e.preventDefault(); q.select(); }
  };
  const rp = ftBox.querySelector('.ft-rep'); if (rp) rp.onclick = ftReplace;
  const k = ftBox.querySelector('.ft-kind'); if (k) k.onchange = () => { FT.kind = k.value; ftSearch(); };
  const v = ftBox.querySelector('.ft-vt'); if (v) v.onchange = () => { FT.vt = v.value; ftSearch(); };
  const ex = ftBox.querySelector('.ft-exp'); if (ex) ex.onclick = () => pressing(ex, ftExportLines);
  const ws = ftBox.querySelector('.ft-who-says'); if (ws) ws.onchange = () => { FT.player = ws.value === '1'; ftSearch(); };
  const al = ftBox.querySelector('.ft-also'); if (al) al.onchange = () => { FT.also = al.value === '1'; ftSearch(); };
  for (const b of ftBox.querySelectorAll('[data-p]')) b.onclick = async () => {
    const key = await pickRecord(b, [b.dataset.p === 'speaker' ? 'NPC_' : 'QUST'], b.dataset.p === 'speaker' ? 'Who says it' : 'Which quest');
    if (!key) return;
    const r = await get('/api/record?key=' + encodeURIComponent(key)).catch(() => null);
    FT[b.dataset.p] = {key, name: (r && (r.name || r.edid)) || key};
    if (b.dataset.p === 'speaker') FT.speakerVt = '';
    ftDraw(); ftSearch();
  };
  for (const b of ftBox.querySelectorAll('[data-x]')) b.onclick = () => { FT[b.dataset.x] = null; ftDraw(); ftSearch(); };
  if (!FT.vts) get('/api/findtext/vts').then(d => { FT.vts = d.vts || []; if (FT.tab === 'dialogue') ftDraw(); }).catch(() => {});
  ftShow();
}

// (Replace…: what's typed, quotes and + parts aside, into Search and replace's Text tab; Find Text looks again after)
async function ftReplace(){
  const q = ftBox.querySelector('.ft-q');
  if (q) FT.q = q.value;
  const find = FT.q.includes('+') || /"/.test(FT.q) ? '' : FT.q.trim();
  // (the kind chosen in Find Text goes along: Dialogue lines replaces only lines; a tester, 5 Dec 2026)
  await searchReplace({text: true, find, types: FT.kind ? [FT.kind] : null,
                       kindName: FT.kind ? (FT_KINDS.find(k => k[0] === FT.kind) || [, FT.kind])[1] : ''});
  if (FT.q) ftSearch();
}

async function ftSearch(){
  const seq = ++FT.seq, dlg = FT.tab === 'dialogue';
  const p = new URLSearchParams({q: FT.q});
  if (dlg){ p.set('dialogue', '1'); if (FT.player) p.set('player', '1'); if (FT.speaker){ p.set('speaker', FT.speaker.key); if (FT.also) p.set('also', '1'); } if (FT.vt) p.set('vt', FT.vt); if (FT.quest) p.set('quest', FT.quest.key); }
  else if (FT.kind) p.set('kinds', FT.kind);
  for (let tries = 0; tries < 200; tries++){
    const d = await get('/api/findtext?' + p).catch(e => ({error: String(e.message || e)}));
    if (seq !== FT.seq) return;
    if (d.error){ FT.rows = []; FT.note = d.error; return ftShow(); }
    if (d.state !== 'ready'){
      FT.rows = []; FT.note = null;
      FT.reading = d.of ? Math.round(100 * d.done / d.of) : 0;
      ftShow();
      await new Promise(r => setTimeout(r, 600));
      continue;
    }
    FT.reading = null;
    FT.rows = d.rows || []; FT.more = d.more; FT.total = d.total || 0; FT.note = d.note || null;
    if (d.speaker_vt !== undefined && d.speaker_vt !== FT.speakerVt){
      FT.speakerVt = d.speaker_vt;
      const o = ftBox.querySelector('.ft-also option[value="1"]'); if (o) o.textContent = 'With their voice' + (FT.speakerVt ? ' (' + FT.speakerVt + ')' : '');
    }
    return ftShow();
  }
}

// (Export: the lines the filters find, all of them, as a tab-separated table for voice actors)
async function ftExportLines(){
  if (FT.player) return toast('Export takes what people say: switch back to They say');
  if (!FT.q && !FT.speaker && !FT.quest && !FT.vt) return toast('Choose who says them, a voice, a quest or words first: the whole game is 40,000 lines');
  const p = new URLSearchParams({q: FT.q});
  if (FT.speaker){ p.set('speaker', FT.speaker.key); if (FT.also) p.set('also', '1'); }
  if (FT.vt) p.set('vt', FT.vt); if (FT.quest) p.set('quest', FT.quest.key);
  const res = await fetch('/api/findtext/export?' + p);
  if (!res.ok){ const j = await res.json().catch(() => null); return fail((j && j.error) || 'It couldn’t be exported'); }
  const name = res.headers.get('X-File-Name') || 'Dialogue.txt';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await res.blob()); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  toast('Saved ' + name + ' (your browser’s downloads): opens in a spreadsheet', 'ok');
}
function ftMark(text){
  // (what was looked for, marked in the text; the rest as it is)
  const parts = [...(FT.q.match(/"([^"]+)"/g) || []).map(x => x.slice(1, -1)), ...FT.q.replace(/"[^"]*"/g, ' ').split('+')]
    .map(x => x.trim().replace(/\s+/g, ' ')).filter(Boolean);
  // (a book's text carries the game's markup (<font face='$HandwrittenBold'>, <p align>, [pagebreak]): shown without
  // it, and a long text from a little before the first match, so the row shows the words looked for; the 1.0 walk)
  let t = text.replace(/<[^>]*>/g, ' ').replace(/\[pagebreak\]/gi, ' ').replace(/\s+/g, ' ').trim();
  const first = parts.length ? t.toLowerCase().indexOf(parts[0].toLowerCase()) : -1;
  if (first > 120){ const at = t.lastIndexOf(' ', first - 60); t = '…' + t.slice(at > 0 ? at + 1 : first - 60); }
  let h = esc(t);
  for (const p of parts){
    const re = new RegExp(esc(p).replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/ /g, '\\s+').replace(/'/g, "['\u2019]"), 'gi');
    h = h.replace(re, m => `<mark>${m}</mark>`);
  }
  return h;
}

function ftRk(r){ return r.key + '|' + (r.n || 1); }
const ftVoiced = r => r.type === 'INFO' && r.field === 'NAM1' && r.vts && r.vts.length;
// (several lines' voice files at once (a tester, 8 Dec 2026): the ticked ones, or every line found, as one zip laid
// out as the game's Sound\Voice folders)
async function ftExportVoices(){
  const ticked = FT.rows.filter(r => FT.sel.has(ftRk(r)));
  let body;
  if (ticked.length) body = {lines: ticked.map(r => ({info: r.key, n: r.n || 1, vt: FT.vt || ''}))};
  else {
    const n = FT.rows.filter(ftVoiced).length;
    if (!n) return toast('No spoken lines here');
    if (!await ask('Export voice files', 'Nothing is ticked: export every line found (' + FT.total.toLocaleString() + ')' + (FT.vt ? ' in ' + FT.vt : ', every voice type each has') + '?', 'Export all')) return;
    const f = {q: FT.q};
    if (FT.speaker){ f.speaker = FT.speaker.key; if (FT.also) f.also = '1'; }
    if (FT.vt) f.vt = FT.vt; if (FT.quest) f.quest = FT.quest.key;
    if (FT.tab !== 'dialogue' && FT.kind) f.kinds = FT.kind;
    body = {find: f, vt: FT.vt || ''};
  }
  const res = await busy('Gathering voice files', () => fetch('/api/voice/files', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}));
  if (!res.ok){ const j = await res.json().catch(() => null); return fail((j && j.error) || 'They couldn’t be exported'); }
  const name = res.headers.get('X-File-Name') || 'Voice files.zip', miss = +res.headers.get('X-Missing') || 0;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await res.blob()); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  toast('Saved ' + name + (miss ? ' (' + miss + ' without a file)' : ''), 'ok');
}

function ftShow(){
  const n = ftBox.querySelector('.ft-n'), list = ftBox.querySelector('.ft-list');
  if (!n || !list) return;
  if (FT.reading != null){
    n.innerHTML = `<div class="ft-wait">Reading the load order's text… ${FT.reading}%<div class="bar"><i style="width:${FT.reading}%"></i></div></div>`;
    list.innerHTML = '';
    return;
  }
  if (FT.note){ n.textContent = ''; list.innerHTML = `<div class="empty-note">${esc(FT.note)}</div>`; return; }
  const dlg = FT.tab === 'dialogue';
  n.textContent = FT.rows.length ? (FT.more ? `The first ${FT.rows.length} of ${FT.total.toLocaleString()}: type more to narrow it` : `${FT.total.toLocaleString()} found`) : '';
  const voiced = FT.rows.filter(ftVoiced);
  for (const k of [...FT.sel]) if (!FT.rows.some(r => ftRk(r) === k)) FT.sel.delete(k);
  if (voiced.length){
    const bar = document.createElement('span'); bar.className = 'ft-vbar';
    bar.innerHTML = `<span>${FT.sel.size ? FT.sel.size + ' ticked' : ''}</span>` +
      `<button class="ft-tickall" title="Tick every spoken line shown">Tick all</button>` +
      (FT.sel.size ? `<button class="ft-clear">Clear</button>` : '') +
      `<button class="ft-vexp" title="The ticked lines' voice files, or every line found, as one zip">${icon('save')}Export voice files</button>`;
    n.appendChild(bar);
    bar.querySelector('.ft-tickall').onclick = () => { for (const r of voiced) FT.sel.add(ftRk(r)); ftShow(); };
    const cl = bar.querySelector('.ft-clear'); if (cl) cl.onclick = () => { FT.sel.clear(); ftShow(); };
    const ex = bar.querySelector('.ft-vexp'); ex.onclick = () => pressing(ex, ftExportVoices);
  }
  if (!FT.rows.length){ list.innerHTML = FT.q || FT.speaker || FT.quest || FT.vt ? '<div class="empty-note">Nothing has that text</div>' : ''; return; }
  list.innerHTML = FT.rows.map((r, i) => {
    const head = `<span class="ft-kd" title="${esc(r.type)} · ${esc(r.key)}">${esc(r.type === 'INFO' ? 'Response' : typeof otLabel === 'function' ? otLabel(r.type).name : r.type)}</span>` +
      `<span class="ft-ed mono" title="${esc(r.edid)}">${esc(r.edid || r.key)}</span><span class="ft-wh">${esc(r.what)}${r.n > 1 ? ' ' + r.n : ''}</span>` +
      (r.new ? '<span class="ft-tag">new</span>' : r.changed ? '<span class="ft-tag">changed</span>' : '');
    const said = r.type === 'INFO' && r.field === 'NAM1';
    const who = !said && FT.tab === 'dialogue' && r.questname ? esc(r.questname) : said ? [r.speakers && r.speakers.length ? r.speakers.map(s => esc(s.name)).join(', ') + (r.nspeakers > r.speakers.length ? ` and ${r.nspeakers - r.speakers.length} more` : '') : '',
      r.prompt ? 'after \u201c' + esc(r.prompt) + '\u201d' : '', r.questname ? esc(r.questname) : ''].filter(Boolean).join(' · ') : '';
    const ck = said && r.vts && r.vts.length ? `<input type="checkbox" class="ft-ck" data-i="${i}" ${FT.sel.has(ftRk(r)) ? 'checked' : ''} title="Tick to export (Ctrl or Shift+click a row too)">` : '';
    const v = said && r.vts && r.vts.length ? `<button class="ib ft-play" data-i="${i}" title="Hear the game's line (${esc(ftVt(r))}${r.vts.length > 1 ? ', one of ' + r.vts.length + ' voice types' : ''})">${icon('play')}</button>` +
      `<button class="ib ft-vm" data-i="${i}" title="Its voice: hear, export the file, give it your own">⋯</button>` : '';
    return `<div class="ft-row${FT.sel.has(ftRk(r)) ? ' ticked' : ''}" data-i="${i}"><div class="ft-h">${ck}${head}<span class="ft-sp"></span>${v}</div>` +
      `<div class="ft-tx" title="${esc(r.text.slice(0, 600))}">${ftMark(r.text)}</div>` + (who ? `<div class="ft-who">${who}</div>` : '') + `</div>`;
  }).join('');
  for (const el of list.querySelectorAll('.ft-row')){
    const r = FT.rows[+el.dataset.i];
    el.onclick = e => {
      if (e.target.closest('button') || e.target.classList.contains('ft-ck')) return;
      const i = +el.dataset.i;
      if ((e.ctrlKey || e.metaKey || e.shiftKey) && ftVoiced(r)){
        const span = e.shiftKey && FT.last >= 0 ? FT.rows.slice(Math.min(FT.last, i), Math.max(FT.last, i) + 1) : [r];
        const on = !FT.sel.has(ftRk(r));
        for (const x of span) if (ftVoiced(x)) on ? FT.sel.add(ftRk(x)) : FT.sel.delete(ftRk(x));
        FT.last = i; return ftShow();
      }
      FT.last = i; mark(list, el); showRecord(r.key);
    };
    el.oncontextmenu = e => { e.preventDefault(); mark(list, el); cmShow(e, ftEntries(r)); };
  }
  for (const c of list.querySelectorAll('.ft-ck')) c.onchange = () => { const r = FT.rows[+c.dataset.i]; c.checked ? FT.sel.add(ftRk(r)) : FT.sel.delete(ftRk(r)); FT.last = +c.dataset.i; ftShow(); };
  for (const b of list.querySelectorAll('.ft-play')) b.onclick = () => ftHear(FT.rows[+b.dataset.i]);
  for (const b of list.querySelectorAll('.ft-vm')) b.onclick = e => ftVoiceMenu(e, FT.rows[+b.dataset.i]);
}

// (which voice type a line is heard in: the one chosen above, else the speaker's if there's one, else the first)
function ftVt(r){
  for (const want of [FT.vt, FT.speaker && FT.speakerVt])
    if (want && r.vts.some(v => v.toLowerCase() === want.toLowerCase())) return ftVtName(want);
  return ftVtName(r.vts[0] || '');
}
// (the archives name voice folders in lower case: shown as the voice type's own editor ID)
function ftVtName(v){
  const l = (v || '').toLowerCase();
  return (FT.vts || []).find(x => x.toLowerCase() === l) || v;
}
function ftHear(r, vt){ hearVoice({info: r.key, n: r.n || 1, vt: vt || ftVt(r)}, true); }
async function ftExport(r, vt){
  vt = vt || ftVt(r);
  const url = '/api/voice/file?info=' + encodeURIComponent(r.key) + '&n=' + (r.n || 1) + '&vt=' + encodeURIComponent(vt);
  const res = await fetch(url);
  if (!res.ok){ const j = await res.json().catch(() => null); return fail((j && j.error) || 'No voice file for that line'); }
  const name = (res.headers.get('X-File-Name') || 'voice.fuz');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await res.blob()); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  toast('Saved ' + name + ' (your browser\u2019s downloads)', 'ok');
}
function ftVoiceMenu(e, r){
  const vt = ftVt(r);
  const types = r.vts.length > 1 ? r.vts.map(v => ({label: ftVtName(v), group: 'Hear it as', gicon: 'play', run: () => ftHear(r, v)})) : [];
  cmShow(e, [
    {label: 'Hear the game\u2019s (' + vt + ')', icon: 'play', quick: true, run: () => ftHear(r, vt)},
    ...types,
    {label: 'Export the file (' + vt + ')', icon: 'save', quick: true, run: () => ftExport(r, vt)},
    {label: 'Give it your own voice\u2026', icon: 'person', quick: true, run: ev => voiceMenu(ev || e, {info: r.key, n: r.n || 1, vt, game: true, fuz: true, on: false, after: ftSearch})},
    {label: 'Voice file names\u2026', icon: 'list', run: () => voiceNames({info: r.key, n: r.n || 1, vt})},
  ].filter(Boolean), {plain: true});
}
function ftEntries(r){
  const E = [{label: 'Open the record', icon: 'file', quick: true, run: () => showRecord(r.key)}];
  if (r.topic) E.push({label: 'Open its topic', icon: 'list', quick: true, run: () => showRecord(r.topic)});
  if (r.quest) E.push({label: 'Open its quest', icon: 'file', run: () => showRecord(r.quest)});
  for (const s of r.speakers || []) E.push({label: s.name, group: 'Who says it', gicon: 'person', run: () => showRecord(s.key)});
  if (r.vts && r.vts.length){
    E.push({label: 'Hear it', icon: 'play', quick: true, run: () => ftHear(r)});
    E.push({label: 'Export its voice file', icon: 'save', run: () => ftExport(r)});
  }
  E.push({label: 'Copy the text', icon: 'copy', run: () => navigator.clipboard.writeText(r.text).then(() => toast('Copied'), () => fail('Couldn\u2019t copy'))});
  return E;
}

{
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  const at = edit.findIndex(x => x && x.label === 'Search and replace…');
  edit.splice(at >= 0 ? at + 1 : edit.length, 0,
    {label: 'Find Text…', key: 'Ctrl+Alt+F', run: () => findTextOpen('all')},
    {label: 'Dialogue library…', run: () => findTextOpen('dialogue')});
  addEventListener('keydown', e => {
    // (Ctrl+Alt+F, the Creation Kit's key; Ctrl+F is left to the browser's find bar. Selected text is looked for at
    // once.)
    if (!(e.ctrlKey && e.altKey && !e.shiftKey && (e.key === 'f' || e.key === 'F' || e.code === 'KeyF'))) return;
    if (document.querySelector('.dlg-back')) return;
    e.preventDefault();
    const sel = String(getSelection() || '').trim();
    findTextOpen('all', sel && sel.length <= 80 && !/[\r\n]/.test(sel) ? sel : '');
  });
  if (typeof KEY_SHEET !== 'undefined'){
    const g = KEY_SHEET.find(x => x[0] === 'Editing');
    if (g) g[1].push(['Ctrl+Alt+F', 'Find Text (Replace… in it, or Ctrl+H)'], ['Ctrl+F', 'Find on the page or in a window (the browser\'s own)']);
  }
  const css = document.createElement('style');
  css.textContent = `.ft{display:flex;flex-direction:column;height:100%;min-height:0}
  .ft-tabs{display:flex;gap:2px;padding:6px 8px 0}.ft-tabs button{border:0;background:none;padding:4px 10px;border-bottom:2px solid transparent;color:var(--muted)}
  .ft-tabs button.on{color:var(--text);border-bottom-color:var(--gold)}
  .ft-top,.ft-flt{display:flex;gap:6px;align-items:center;padding:6px 8px 0;flex-wrap:wrap}.ft-top .filter{flex:1;min-width:160px;margin:0}.ft-vm{font-size:15px;line-height:1}
  .ft-kind,.ft-vt{max-width:200px}.ft-also{max-width:none}.ft-pick{max-width:190px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .ft-n{padding:4px 10px;color:var(--muted);font-size:11.5px;min-height:18px;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
  .ft-vbar{margin-left:auto;display:flex;align-items:center;gap:6px}.ft-vbar button{padding:1px 7px}.ft-ck{margin:0 2px 0 0}.ft-row.ticked{background:color-mix(in srgb,var(--gold) 12%,transparent)}
  .ft-wait .bar{height:4px;background:var(--line);border-radius:2px;margin-top:4px;overflow:hidden}.ft-wait .bar i{display:block;height:100%;background:var(--gold)}
  .ft-list{flex:1;overflow:auto;min-height:0;padding:0 6px 8px}
  .ft-row{padding:5px 6px;border-bottom:1px solid var(--line2);cursor:pointer}.ft-row:hover{background:var(--panel2)}.ft-row.on{background:var(--sel,var(--panel2))}
  .ft-h{display:flex;align-items:center;gap:6px;min-width:0;font-size:11.5px;color:var(--muted)}
  .ft-kd{flex:0 0 auto}.ft-ed{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text)}.ft-wh{flex:0 0 auto}
  .ft-tag{flex:0 0 auto;color:var(--gold)}.ft-sp{flex:1}
  .ft-tx{margin-top:2px;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
  .ft-tx mark{background:color-mix(in srgb,var(--gold) 35%,transparent);color:inherit;border-radius:2px}
  .ft-who{margin-top:2px;font-size:11.5px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}`;
  document.head.appendChild(css);
}
