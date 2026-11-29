// ---------- a character's relationships (RELA): the character sheet's Relationships tab ----------
// Everyone related to the person, from either side (parent or child of the relationship), with the rank (lover …
// archnemesis), the association (spouse, sibling…) and Secret. Add = a new relationship record (as the CK makes one);
// × takes one away (a new one is deleted; one of the game's is marked deleted in your plugin). One Undo each.
CS_DRAW.relations = async box => {
  const npc = CS.key;
  let d;
  try { d = await get('/api/relationships?npc=' + encodeURIComponent(npc)); }
  catch (e){ box.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return; }
  const redraw = () => CS.el && CS.key === npc && box.isConnected && CS_DRAW.relations(box);
  const done = got => { if (got.error){ fail(got.error); return false; } if (got.edits) showEdits(got.edits); redraw(); return true; };
  const ranks = d.ranks;
  box.innerHTML = `<div class="rl">` + (d.relationships.length ? d.relationships.map((r, n) =>
    `<div class="rl-row" data-n="${n}"><div class="rl-who"><a data-go="${esc(r.other[0])}" title="${esc(r.other[0])}">${esc(r.other[1] || r.other[0] || '?')}</a>` +
    `<em title="Which side of the relationship record this character is">${r.is === 'parent' ? 'as parent' : 'as child'}${r.new ? ' · new' : ''}</em>` +
    `<button class="ib" data-a="rm" title="Take this relationship away">${icon('x')}</button></div>` +
    `<div class="rl-what"><select data-a="rank" title="Rank">${ranks.map(([v, l]) => `<option value="${v}" ${v === r.rank ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>` +
    `<span class="rl-as">${r.assoc[0] ? `<a data-go="${esc(r.assoc[0])}">${esc(r.assoc[1] || r.assoc[0])}</a>` : '<em>no association</em>'}` +
    `<button class="ib" data-a="assoc" title="Association: search for one">${icon('search')}</button>` +
    (r.assoc[0] ? `<button class="ib" data-a="noassoc" title="Clear">${icon('x')}</button>` : '') + `</span>` +
    `<label class="rl-secret" title="Secret: others don't know"><input type="checkbox" data-a="secret" ${r.secret ? 'checked' : ''}>Secret</label></div></div>`).join('')
    : `<div class="empty-note">No relationships yet</div>`) +
    `<button class="rp-add" data-a="add" title="A new relationship with someone: search for them">${icon('plus')} Add</button></div>`;
  for (const el of box.querySelectorAll('[data-a]')){
    const row = el.closest('.rl-row'), r = row ? d.relationships[+row.dataset.n] : null;
    const set = (s, label) => post('/api/record/edit', {key: r.key, set: s, label}).then(done);
    const a = el.dataset.a;
    if (a === 'rank') el.onchange = () => set({'DATA.rank': +el.value}, 'Relationship rank');
    else if (a === 'secret') el.onchange = () => set({'DATA.flags': el.checked ? 0x80 : 0}, 'Relationship secret');
    else el.onclick = async () => {
      if (a === 'rm') return post('/api/relationship/remove', {key: r.key}).then(done);
      if (a === 'noassoc') return set({'DATA.assoc': ''}, 'Relationship association');
      if (a === 'assoc'){ const k = await pickRecord(el, ['ASTP'], 'Association'); if (k) set({'DATA.assoc': k}, 'Relationship association'); return; }
      if (a === 'add'){
        const k = await pickRecord(el, ['NPC_'], 'Related to');
        if (k) post('/api/relationship/add', {npc, other: k, rank: 3}).then(done);
      }
    };
  }
};
