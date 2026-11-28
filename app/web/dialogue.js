// ---------- a person's Dialogue card (server npc_dialogue / dialogue_add / dialogue_line) ----------
// Right-click someone in the Render Window › Dialogue: the Record panel shows what they say, grouped by what the
// player says to start it, without leaving the view. A line changes where it stands; Add a line makes what the CK
// would (the plugin's dialogue quest once, a branch, the topic, the response only for this person), one Undo.
function isPerson(key, thing){
  return (thing && (thing.actor || thing.type === 'NPC_')) || false;
}

async function dialogueCard(key, focus){
  const body = $('rec-body');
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
    (d.topics.length ? d.topics.map((t, ti) => `<div class="dlg-t" data-ti="${ti}"><div class="dlg-p" title="${esc(t.edid)}${t.quest ? ' · ' + esc(t.quest) : ''}">` +
      `<a data-go="${esc(t.topic)}">${t.player ? '“' + esc(t.player) + '”' : '<em>' + esc(t.kind || 'Topic') + '</em>' + (t.edid ? ' · ' + esc(t.edid) : '')}</a></div>` +
      t.lines.map(l => l.text.map((tx, n) => `<div class="dlg-l${l.new ? ' new' : ''}"><textarea rows="1" data-info="${esc(l.info)}" data-n="${n}" title="${esc(l.info)}">${esc(tx)}</textarea>` +
        (n === 0 ? `<a class="ib" data-go="${esc(l.info)}" title="Everything about this response">${icon('record')}</a>` : '') + `</div>`).join('')).join('') +
      `<button class="rp-add" data-act="more" data-topic="${esc(t.topic)}">${icon('plus')} Another answer</button></div>`).join('') :
      `<div class="empty-note">No lines of their own yet (lines for their voice or faction aren't listed here).</div>`) +
    `<div class="dlg-add"><input class="dlg-pl" placeholder="The player says…"><textarea class="dlg-np" rows="2" placeholder="${who} answers… (Enter adds it)"></textarea>` +
    `<button data-act="add">${icon('plus')} Add a line</button></div></div>`;
  for (const a of card.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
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
  const pl = card.querySelector('.dlg-pl'), np = card.querySelector('.dlg-np'), add = card.querySelector('[data-act=add]');
  const doAdd = async (topic) => {
    const says = topic ? await askText('Another answer', d.name + ' says') : np.value.trim();
    if (!says) return;
    if (!topic && !pl.value.trim()) { pl.focus(); return toast('What does the player say?'); }
    const got = await post('/api/dialogue/add', topic ? {npc: d.npc, topic, says} : {npc: d.npc, player: pl.value.trim(), says});
    if (got.error) return fail(got.error);
    showEdits(got.edits);
    toast('Added: it\'s in your plugin when you Save', 'ok');
    dialogueCard(key, !topic);
  };
  add.onclick = () => pressing(add, () => doAdd());
  np.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey){ e.preventDefault(); pressing(add, () => doAdd()); } };
  pl.onkeydown = e => { if (e.key === 'Enter'){ e.preventDefault(); np.focus(); } };
  for (const b of card.querySelectorAll('[data-act=more]')) b.onclick = () => doAdd(b.dataset.topic);
  if (focus){ card.scrollIntoView({block: 'nearest'}); pl.focus(); }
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
      E.splice(1, 0, {label: 'Dialogue', icon: 'person', quick: true, run: () => { DLG_FOCUS.on = true; openPanel('record'); showRecord(t.key, t); }});
    return E;
  };
}
const DLG_FOCUS = {on: false};
