// ---------- Companions: the character sheet's Companion tab (right-click a person › Companion…) ----------
// A follower and someone to marry made as the game makes its own (server companion_get / companion_set): the
// follower factions, the marriage faction, a voice the game's follower and marriage lines take, the player's
// friendship (those lines ask for it), and the game's followers' behaviour. One Undo. Relationships beside it.
{
  const at = SHEETS.NPC_.findIndex(t => t[0] === 'relations');
  SHEETS.NPC_.splice(at >= 0 ? at : SHEETS.NPC_.length, 0, ['companion', 'Companion', 'person', null]);
}

CS_DRAW.companion = async box => {
  const npc = CS.key;
  let c;
  try { c = await get('/api/companion?npc=' + encodeURIComponent(npc)); }
  catch (e){ box.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return; }
  if (c.error){ box.innerHTML = `<div class="empty-note">${esc(c.error)}</div>`; return; }
  const redraw = () => CS.el && CS.key === npc && box.isConnected && CS_DRAW.companion(box);
  // (the voice to offer when theirs isn't one the lines take: even-toned first, as most of the game's are)
  const pickVoice = list => (list.find(v => /EvenToned$/.test(v[1])) || list[0] || [''])[0];
  const row = (id, label, on, tip) => `<label class="cmp-row" title="${esc(tip)}"><input type="checkbox" data-c="${id}" ${on ? 'checked' : ''}><span>${esc(label)}</span></label>`;
  box.innerHTML = `<div class="cmp">` +
    row('follower', 'Follower', c.follower, 'Asked "Follow me. I need your help." they come along, as the game\'s followers: in PotentialFollowerFaction and CurrentFollowerFaction') +
    row('spouse', 'Can marry', c.spouse, 'With the Amulet of Mara on, they can be married, as the game\'s spouses: in PotentialMarriageFaction') +
    row('behave', 'Behave as the game\'s followers', c.behaves, 'Aggressive, brave, no crimes, helps allies (Uthgerd, Faendal, Jenassa…)') +
    `<div class="cmp-voice"></div>` +
    `<div class="cmp-note">${c.friend ? 'The player\'s ' + esc(c.friend.toLowerCase()) + '.' : 'Not the player\'s friend yet: they will be (the game\'s lines ask for it).'}` +
    (c.unique ? '' : ' <b>Not unique:</b> every copy of them would follow; make them Unique on the Details tab.') + `</div>` +
    `<div class="cmp-b"><button class="primary" data-act="apply">Apply</button><button data-act="rel">Relationships</button></div></div>`;
  const val = id => box.querySelector(`[data-c="${id}"]`).checked;
  const vbox = box.querySelector('.cmp-voice');
  let voice = null;
  const drawVoice = () => {
    const f = val('follower'), s = val('spouse');
    const ok = (!f || c.voice_ok.follower) && (!s || c.voice_ok.spouse);
    if (ok){ vbox.innerHTML = c.voice[0] ? `<span class="cmp-l">Voice</span> ${esc(c.voice[1])}` : ''; voice = null; return; }
    // (voices both lines take, when both are asked for)
    const list = f && s ? c.voices.follower.filter(v => c.voices.spouse.some(w => w[0] === v[0])) : f ? c.voices.follower : c.voices.spouse;
    voice = voice && list.some(v => v[0] === voice) ? voice : pickVoice(list);
    vbox.innerHTML = `<span class="cmp-l">Voice</span><select>${list.map(v => `<option value="${esc(v[0])}" ${v[0] === voice ? 'selected' : ''}>${esc(v[1])}</option>`).join('')}</select>` +
      `<div class="cmp-warn">${esc(c.voice[1] || 'No voice')} isn't one the game's ${f && s ? 'follower and marriage' : f ? 'follower' : 'marriage'} lines take. Their own recorded lines stay silent (subtitles only) with another voice.</div>`;
    vbox.querySelector('select').onchange = e => { voice = e.target.value; };
  };
  for (const id of ['follower', 'spouse']) box.querySelector(`[data-c="${id}"]`).onchange = drawVoice;
  drawVoice();
  box.querySelector('[data-act=apply]').onclick = async () => {
    const r = await post('/api/companion', {npc, follower: val('follower'), spouse: val('spouse'), behave: val('behave'), voice});
    if (r.error) return fail(r.error);
    showEdits(r.edits);
    const k = r.companion;
    toast(k.follower || k.spouse ? `${k.name}: ${[k.follower && 'a follower', k.spouse && 'can marry'].filter(Boolean).join(', ')}, the player's friend (one Undo)` : `${k.name} is no longer a companion (one Undo)`, 'ok');
    redraw();
  };
  box.querySelector('[data-act=rel]').onclick = () => { CS.tab.NPC_ = 'relations'; localStorage.setItem('skyforge-cs-tabs', JSON.stringify(CS.tab)); characterSheet(npc, 'same'); };
};

{
  // (right-click a person › Companion…: the sheet on its Companion tab; the Object Window's right-click too)
  const open = key => { CS.tab.NPC_ = 'companion'; characterSheet(key); };
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const one = W.sel.length === 1 ? W.sel[0].userData.thing : null;
    if (one && (one.actor || one.type === 'NPC_')){
      const at = E.findIndex(x => x.label === 'Character sheet');
      E.splice(at >= 0 ? at + 1 : 0, 0, {label: 'Companion…', icon: 'person', run: () => open(one.key)});
    }
    return E;
  };
  const _rec = recordEntries;
  recordEntries = (key, edid) => {
    const E = _rec(key, edid);
    if (S.kind === 'NPC_') E.splice(2, 0, {label: 'Companion…', icon: 'person', run: () => open(key)});
    return E;
  };
}
