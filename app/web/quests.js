// ---------- quests in the Record panel (schema.py's QUST): stages and their log entries, objectives and their
// targets, aliases (read only for now). Each change is one Undo, sent as the whole list; what a row doesn't show
// (old script data, a log entry's text left alone) stays as it was on the server.
const STAGE_FLAGS = [[0x2, 'Start-up stage'], [0x4, 'Shut-down stage'], [0x8, 'Keep instance data']];
const LOG_FLAGS = [[0x1, 'Completes the quest'], [0x2, 'Fails the quest']];

function qCopy(v){ return JSON.parse(JSON.stringify(v)); }
function qFlags(list, value, at){
  return list.map(([bit, l]) => `<label><input type="checkbox" ${at} data-bit="${bit}" ${(value & bit) ? 'checked' : ''}>${esc(l)}</label>`).join('');
}

RP_KINDS.stages = (el, f, r, send, redraw) => {
  r._qopen = r._qopen || new Set();
  r._fopen = r._fopen || new Set();
  const rows = f.value;
  const save = (v, label) => send({[f.path]: v}, label);
  el.innerHTML = rows.map((st, si) => `<div class="qs" data-si="${si}">` +
    `<div class="qs-h"><input type="number" class="qs-ix" data-f="index" value="${st.index}" title="Stage number">` +
    `<span class="rp-flags">${qFlags(STAGE_FLAGS, st.flags, 'data-f="sflag"')}</span>` +
    `<button class="ib" data-act="rmstage" title="Take the stage out">${icon('x')}</button></div>` +
    st.logs.map((lg, li) => `<div class="qs-l" data-li="${li}">` +
      `<textarea data-f="text" rows="2" placeholder="Journal text (none: no journal entry)">${esc(lg.text)}</textarea>` +
      `<div class="rp-cl"><span class="rp-flags">${qFlags(LOG_FLAGS, lg.flags, 'data-f="lflag"')}</span>` +
      `<a class="rp-if" data-act="ifs" title="Only when: this entry's conditions">${lg.conds.length ? 'if ' + lg.conds.length : '+ if'}</a>` +
      `<span class="rp-cf" title="Next quest">${lg.next ? `<a data-go="${esc(lg.next[0])}">${esc(lg.next[1] || lg.next[0])}</a><button class="ib" data-act="nonext">${icon('x')}</button>` : ''}` +
      `<button class="ib" data-act="next" title="Next quest: the quest picked in the Object Window">${icon('pin')}</button></span>` +
      `<a class="rp-if${lg.fragment ? ' on' : ''}" data-act="frag" title="Papyrus that runs when this entry's stage is set${lg.fragment ? ' (' + esc(lg.fragment) + ')' : ''}">Papyrus</a>` +
      `<button class="ib" data-act="rmlog" title="Take the log entry out">${icon('x')}</button></div>` +
      (r._qopen.has(si + ':' + li) ? `<div class="rp-conds" data-si="${si}" data-li="${li}"></div>` : '') +
      (r._fopen.has(si + ':' + li) ? `<div class="qf" data-si="${si}" data-li="${li}"><div class="empty-note">Reading the fragment…</div></div>` : '') + `</div>`).join('') +
    `<button class="rp-add" data-act="addlog">${icon('plus')} Log entry</button></div>`).join('') +
    `<button class="rp-add" data-act="addstage">${icon('plus')} Stage</button>`;
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  const at = x => { const s = x.closest('[data-si]'), l = x.closest('[data-li]'); return [s ? +s.dataset.si : -1, l ? +l.dataset.li : -1]; };
  for (const x of el.querySelectorAll('[data-f]')){
    x.onkeydown = e => { if (e.key === 'Enter' && x.tagName === 'INPUT') x.blur(); };
    x.onchange = () => {
      const [si, li] = at(x), v = qCopy(rows), st = v[si], lg = st.logs[li];
      const fd = x.dataset.f;
      if (fd === 'index'){
        const n = parseInt(x.value);
        if (isNaN(n) || n < 0 || n > 65535) { x.value = st.index; return; }
        if (v.some((o, k) => k !== si && o.index === n)) { fail('There\'s a stage ' + n + ' already.'); x.value = st.index; return; }
        st.index = n; return save(v, 'Renumber a stage');
      }
      if (fd === 'sflag'){ st.flags = x.checked ? st.flags | +x.dataset.bit : st.flags & ~+x.dataset.bit; return save(v, 'Stage ' + st.index + ' flags'); }
      if (fd === 'lflag'){ lg.flags = x.checked ? lg.flags | +x.dataset.bit : lg.flags & ~+x.dataset.bit; return save(v, 'Stage ' + st.index + ' log entry'); }
      if (fd === 'text'){ lg.text = x.value; return save(v, 'Stage ' + st.index + ' journal text'); }
    };
  }
  for (const b of el.querySelectorAll('[data-act]')) b.onclick = () => {
    const [si, li] = at(b), v = qCopy(rows), act = b.dataset.act;
    if (act === 'addstage'){
      const n = v.length ? Math.max(...v.map(s => s.index)) + 10 : 0;
      v.push({index: n, flags: 0, unk: 0, logs: [{flags: 0, text: '', conds: [], next: ''}]});
      v.sort((a, b) => a.index - b.index);
      return save(v, 'Add stage ' + n);
    }
    if (act === 'rmstage') return save(v.filter((_x, k) => k !== si), 'Take out stage ' + rows[si].index);
    if (act === 'addlog'){ v[si].logs.push({flags: 0, text: '', conds: [], next: ''}); return save(v, 'Add a log entry'); }
    if (act === 'rmlog'){ v[si].logs.splice(li, 1); return save(v, 'Take out a log entry'); }
    if (act === 'nonext'){ v[si].logs[li].next = ''; return save(v, 'No next quest'); }
    if (act === 'next'){ const p = needPicked(); if (!p) return; v[si].logs[li].next = [p.key, p.name]; return save(v, 'Next quest'); }
    if (act === 'ifs'){ const k = si + ':' + li; r._qopen.has(k) ? r._qopen.delete(k) : r._qopen.add(k); return RP_KINDS.stages(el, f, r, send, redraw); }
    if (act === 'frag'){ const k = si + ':' + li; r._fopen.has(k) ? r._fopen.delete(k) : r._fopen.add(k); return RP_KINDS.stages(el, f, r, send, redraw); }
  };
  for (const box of el.querySelectorAll('.qf')) fragEditor(box, r, rows[+box.dataset.si], +box.dataset.li, redraw);
  for (const c of el.querySelectorAll('.rp-conds')){
    const si = +c.dataset.si, li = +c.dataset.li;
    condEditor(c, rows[si].logs[li].conds, conds => { const v = qCopy(rows); v[si].logs[li].conds = conds; return save(v, 'Stage ' + rows[si].index + ' conditions'); });
  }
};

RP_KINDS.objectives = (el, f, r, send) => {
  r._qopen = r._qopen || new Set();
  const rows = f.value;
  const aliases = (r.plain.find(x => x.kind === 'aliases') || {value: []}).value;
  const aliasOpts = sel => aliases.map(a => `<option value="${a.id}" ${a.id === sel ? 'selected' : ''}>${esc(a.name || '#' + a.id)}</option>`).join('') +
    (aliases.some(a => a.id === sel) ? '' : `<option selected value="${sel}">#${sel}</option>`);
  const save = (v, label) => send({[f.path]: v}, label);
  el.innerHTML = rows.map((ob, oi) => `<div class="qs" data-oi="${oi}">` +
    `<div class="qs-h"><input type="number" class="qs-ix" data-f="index" value="${ob.index}" title="Objective number">` +
    `<input class="qs-t" data-f="text" value="${esc(ob.text)}" placeholder="What the journal shows">` +
    `<button class="ib" data-act="rmobj" title="Take the objective out">${icon('x')}</button></div>` +
    `<div class="rp-cl"><label><input type="checkbox" data-f="flag" ${ob.flags & 1 ? 'checked' : ''}>Or with the one before</label></div>` +
    ob.targets.map((tg, ti) => `<div class="rp-cl" data-ti="${ti}"><em>Marker on</em><select data-f="alias">${aliasOpts(tg.alias)}</select>` +
      `<a class="rp-if" data-act="ift">${tg.conds.length ? 'if ' + tg.conds.length : '+ if'}</a>` +
      `<button class="ib" data-act="rmtarget" title="No marker on it">${icon('x')}</button>` +
      (r._qopen.has('o' + oi + ':' + ti) ? `<div class="rp-conds" data-oi="${oi}" data-ti="${ti}"></div>` : '') + `</div>`).join('') +
    `<button class="rp-add" data-act="addtarget"${aliases.length ? '' : ' disabled title="The quest has no aliases to point a marker at"'}>${icon('plus')} Map marker</button></div>`).join('') +
    `<button class="rp-add" data-act="addobj">${icon('plus')} Objective</button>`;
  const at = x => { const o = x.closest('[data-oi]'), t = x.closest('[data-ti]'); return [o ? +o.dataset.oi : -1, t ? +t.dataset.ti : -1]; };
  for (const x of el.querySelectorAll('[data-f]')){
    x.onkeydown = e => { if (e.key === 'Enter') x.blur(); };
    x.onchange = () => {
      const [oi, ti] = at(x), v = qCopy(rows), ob = v[oi], fd = x.dataset.f;
      if (fd === 'index'){
        const n = parseInt(x.value);
        if (isNaN(n) || n < 0 || n > 65535) { x.value = ob.index; return; }
        if (v.some((o, k) => k !== oi && o.index === n)) { fail('There\'s an objective ' + n + ' already.'); x.value = ob.index; return; }
        ob.index = n; return save(v, 'Renumber an objective');
      }
      if (fd === 'text'){ ob.text = x.value; return save(v, 'Objective ' + ob.index + ' text'); }
      if (fd === 'flag'){ ob.flags = x.checked ? ob.flags | 1 : ob.flags & ~1; return save(v, 'Objective ' + ob.index); }
      if (fd === 'alias'){ ob.targets[ti].alias = +x.value; return save(v, 'Objective ' + ob.index + ' marker'); }
    };
  }
  for (const b of el.querySelectorAll('[data-act]')) b.onclick = () => {
    const [oi, ti] = at(b), v = qCopy(rows), act = b.dataset.act;
    if (act === 'addobj'){ const n = v.length ? Math.max(...v.map(o => o.index)) + 10 : 10; v.push({index: n, flags: 0, text: '', targets: []}); return save(v, 'Add objective ' + n); }
    if (act === 'rmobj') return save(v.filter((_x, k) => k !== oi), 'Take out objective ' + rows[oi].index);
    if (act === 'addtarget'){ v[oi].targets.push({alias: aliases[0].id, flags: 0, conds: []}); return save(v, 'Add a map marker'); }
    if (act === 'rmtarget'){ v[oi].targets.splice(ti, 1); return save(v, 'Take out a map marker'); }
    if (act === 'ift'){ const k = 'o' + oi + ':' + ti; r._qopen.has(k) ? r._qopen.delete(k) : r._qopen.add(k); return RP_KINDS.objectives(el, f, r, send); }
  };
  for (const c of el.querySelectorAll('.rp-conds')){
    const oi = +c.dataset.oi, ti = +c.dataset.ti;
    condEditor(c, rows[oi].targets[ti].conds, conds => { const v = qCopy(rows); v[oi].targets[ti].conds = conds; return save(v, 'Objective ' + rows[oi].index + ' marker conditions'); });
  }
};

// Aliases: one line each (ID, name, how it's filled); click it to open everything about it. Each change is one Undo.
const ALIAS_FLAGS = [[0x2, 'Optional'], [0x1, 'Reserves it'], [0x4, 'Quest object'], [0x40, 'Essential'], [0x400, 'Protected'],
  [0x10, 'Allow dead'], [0x80, 'Allow disabled'], [0x200, 'Allow reserved'], [0x8, 'Reuse in the quest'], [0x20, 'In a loaded area'],
  [0x2000, 'Closest'], [0x100, 'Stores text'], [0x4000, 'Uses stored text'], [0x8000, 'Initially disabled'], [0x1000, 'Allow destroyed'],
  [0x10000, 'Allow cleared'], [0x20000, 'Clear name when removed']];
const FILL_REF = [['conditions', 'Matching conditions'], ['unique', 'A unique actor'], ['forced', 'A forced reference'],
  ['created', 'Created'], ['location_ref', 'From a location alias'], ['near', 'Near another alias'], ['event', 'From an event'],
  ['external', 'From another quest']];
const FILL_LOC = [['conditions', 'Matching conditions'], ['location', 'A specific location'], ['location_ref', 'From a location alias'],
  ['event', 'From an event'], ['external', 'From another quest']];
const FILL_LABEL = Object.fromEntries(FILL_REF.concat(FILL_LOC));

// (the Creation Kit's alias keys, on the aliases selected (else the open ones): Ctrl+Shift+R Allow reserved, D Allow
// disabled, O Optional, each toggled on all of them together (off when every one has it), one Undo. From the CK wiki's
// Quest Alias Tab (an older revision of it). Heard while the mouse is over the list.)
// (an alias's override package lists, as the CK's alias window: each a form list of packages used instead of the
// person's own in that situation)
const ALIAS_OVERRIDES = [
  ['spor', 'Spectator packages', 'Packages it runs while watching a fight or a crime instead of its own (SPOR)'],
  ['ocor', 'Observe corpse packages', 'Packages it runs on finding a body instead of its own (OCOR)'],
  ['gwor', 'Guard warn packages', 'Packages it runs when a guard warns it instead of its own (GWOR)'],
  ['ecor', 'Combat packages', 'Packages it runs in combat instead of its own (ECOR; the game sets these on 296 aliases)']];
const ALIAS_KEYS = {r: [0x200, 'Allow reserved'], d: [0x80, 'Allow disabled'], o: [0x2, 'Optional']};
RP_KINDS.aliases = (el, f, r, send) => {
  if (!el._akeys){
    el._akeys = true;
    addEventListener('keydown', e => {
      if (!(e.ctrlKey || e.metaKey) || !e.shiftKey || e.altKey || !el.isConnected || !el.matches(':hover') || typing(e)) return;
      const k = ALIAS_KEYS[(e.key || '').toLowerCase()]; if (!k) return;
      e.preventDefault(); e.stopPropagation();
      const cur = el._akey; if (!cur) return;
      const {rows, r: rr, save} = cur;
      const ids = rr._asel && rr._asel.size ? [...rr._asel] : [...rr._aopen].map(i => rows[i] && rows[i].id).filter(x => x !== undefined);
      if (!ids.length) return toast('Select aliases first: Ctrl+click their names');
      const v = qCopy(rows), pick = v.filter(a => ids.includes(a.id)), [bit, name] = k;
      const on = !pick.every(a => a.flags & bit);
      for (const a of pick) a.flags = on ? a.flags | bit : a.flags & ~bit;
      save(v, name + (on ? ' on' : ' off') + ' (' + pick.length + ' alias' + (pick.length === 1 ? '' : 'es') + ')');
      toast(name + (on ? ' on' : ' off') + ' for ' + pick.length + ' alias' + (pick.length === 1 ? '' : 'es'), 'ok', 2500);
    }, true);
  }
  r._aopen = r._aopen || new Set();
  r._qopen = r._qopen || new Set();
  const rows = f.value;
  const save = (v, label) => send({[f.path]: v}, label);
  el._akey = {rows, r, save};
  const aliasSel = (sel, at, loc) => `<select ${at}>${rows.filter(a => loc === undefined || a.location === loc).map(a => `<option value="${a.id}" ${a.id === sel ? 'selected' : ''}>${esc(a.name || '#' + a.id)}</option>`).join('')}` +
    (rows.some(a => a.id === sel) ? '' : `<option selected value="${sel}">#${sel}</option>`) + '</select>';
  const link = (v, act, refOk, clear) => `<span class="rp-cf">${v ? `<a data-go="${esc(v[0])}" title="${esc(v[0])}">${esc(v[1] || v[0])}</a>` : '<em>none</em>'}` +
    `<button class="ib" data-act="${act}" data-ref="${refOk ? 1 : ''}" title="Use the record picked in the Object Window${refOk ? ' (or the thing selected in the Render Window)' : ''}">${icon('pin')}</button>` +
    (v && clear ? `<button class="ib" data-act="${clear}" title="Clear">${icon('x')}</button>` : '') + '</span>';
  const chips = (list, what) => `<span class="rp-chips">${list.map((k, j) => `<span class="chip"><a data-go="${esc(k[0])}">${esc(k[1] || k[0])}</a><button class="ib" data-act="rm-${what}" data-j="${j}">${icon('x')}</button></span>`).join('')}` +
    `<button class="ib" data-act="add-${what}" title="Add the record picked in the Object Window">${icon('plus')}</button></span>`;
  const fillHtml = a => {
    const F = a.f || {};
    if (a.fill === 'unique' || a.fill === 'forced' || a.fill === 'location') return link(F.what, 'what', a.fill === 'forced');
    if (a.fill === 'created') return `${link(F.what, 'what')} <label><em>at</em>${aliasSel(F.at, 'data-ff="at"')}</label>` +
      `<label><input type="checkbox" data-ff="inside" ${F.inside ? 'checked' : ''}>inside it</label>` +
      `<label><em>level</em><select data-ff="level">${[[0, 'Easy'], [1, 'Medium'], [2, 'Hard'], [3, 'Very hard'], [4, 'None']].map(([v, l]) => `<option value="${v}" ${v === F.level ? 'selected' : ''}>${l}</option>`).join('')}</select></label>`;
    if (a.fill === 'location_ref') return `<label><em>location</em>${aliasSel(F.alias, 'data-ff="alias"', true)}</label> <em>ref type</em>${link(F.reftype, 'reftype')} <em>keyword</em>${link(F.keyword, 'keyword', false, 'nokeyword')}`;
    if (a.fill === 'near') return `<label><em>near</em>${aliasSel(F.alias, 'data-ff="alias"', false)}</label><label><em>type</em><input type="number" data-ff="type" value="${F.type || 0}"></label>`;
    if (a.fill === 'event') return `<label><em>event</em><input data-ff="event" value="${esc(F.event || '')}" maxlength="4" size="5"></label><label><em>data</em><input data-ff="data" value="${esc(F.data || '')}" maxlength="4" size="5"></label>`;
    if (a.fill === 'external') return `<em>quest</em>${link(F.quest, 'quest')}<label><em>alias</em><input type="number" data-ff="alias" value="${F.alias || 0}"></label>`;
    return '<em>the conditions below pick it</em>';
  };
  el.innerHTML = rows.map((a, ai) => {
    const open = r._aopen.has(ai);
    const sum = a.fill === 'conditions' ? FILL_LABEL.conditions : FILL_LABEL[a.fill] + (a.f && a.f.what ? ': ' + (a.f.what[1] || a.f.what[0]) : '');
    return `<div class="qs qa-a${r._asel && r._asel.has(a.id) ? ' qa-sel' : ''}" data-ai="${ai}"><div class="qs-h qa-row" data-act="toggle" title="${open ? 'Fold' : 'Open'}; Ctrl+click or Shift+click selects several (then Ctrl+Shift+R / D / O: Allow reserved / Allow disabled / Optional)">` +
      `<span class="mono">${a.id}</span><b>${esc(a.name || '(no name)')}</b><em>${a.location ? 'location' : 'reference'} · ${esc(sum)}</em>` +
      `<span class="qa-sp"></span>${a.location || typeof blocksOpen !== 'function' ? '' : `<button class="ib" data-act="blocks" title="Blocks: what happens when this alias's thing or person dies, is used, is picked up…">${icon('list')}</button>`}` +
      `<button class="ib" data-act="rmalias" title="Take the alias out">${icon('x')}</button></div>` +
      (open ? `<div class="rp-cl"><label><em>Name</em><input data-af="name" value="${esc(a.name)}"></label></div>` +
        `<div class="rp-flags">${qFlags(ALIAS_FLAGS.filter(([b]) => !a.location || [0x1, 0x2, 0x8, 0x200, 0x20000].includes(b)), a.flags, 'data-af="flag"')}</div>` +
        `<div class="rp-cl"><em>Filled with</em><select data-af="fill">${(a.location ? FILL_LOC : FILL_REF).map(([k, l]) => `<option value="${k}" ${k === a.fill ? 'selected' : ''}>${l}</option>`).join('')}</select></div>` +
        `<div class="rp-cl">${fillHtml(a)}</div>` +
        `<div class="rp-cl"><a class="rp-if" data-act="ifa">${a.conds.length ? 'if ' + a.conds.length : '+ if'}</a></div>` +
        (r._qopen.has('a' + ai) ? `<div class="rp-conds" data-ai="${ai}"></div>` : '') +
        (a.location ? '' :
          `<div class="rp-cl"><em>Keywords</em>${chips(a.keywords, 'keywords')}</div>` +
          `<div class="rp-cl"><em>Spells</em>${chips(a.spells, 'spells')}</div>` +
          `<div class="rp-cl"><em>Factions</em>${chips(a.factions, 'factions')}</div>` +
          `<div class="rp-cl"><em>Packages</em>${chips(a.packages, 'packages')}</div>` +
          `<div class="rp-cl"><em>Inventory</em><span class="rp-chips">${a.items.map((it, j) => `<span class="chip"><a data-go="${esc(it.item[0])}">${esc(it.item[1] || it.item[0])}</a>` +
            `<input type="number" data-af="count" data-j="${j}" value="${it.count}" title="How many"><button class="ib" data-act="rm-items" data-j="${j}">${icon('x')}</button></span>`).join('')}` +
            `<button class="ib" data-act="add-items" title="Add the record picked in the Object Window">${icon('plus')}</button></span></div>` +
          `<div class="rp-cl"><em>Display name</em>${link(a.display, 'display', false, 'nodisplay')}</div>` +
          `<div class="rp-cl" title="Voice types it must have (a form list or one voice type): the CK's Voice Types on the alias"><em>Voice types</em>${link(a.voice, 'ov-voice', false, 'noov-voice')}</div>` +
          ALIAS_OVERRIDES.map(([k, l, tip]) => `<div class="rp-cl" title="${esc(tip)}"><em>${esc(l)}</em>${link(a[k], 'ov-' + k, false, 'noov-' + k)}</div>`).join('')) : '') + '</div>';
  }).join('') + `<div class="rp-cl"><button class="rp-add" data-act="addref">${icon('plus')} Reference alias</button><button class="rp-add" data-act="addloc">${icon('plus')} Location alias</button></div>`;
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = e => { e.stopPropagation(); showRecord(a.dataset.go); };
  const idx = x => { const a = x.closest('[data-ai]'); return a ? +a.dataset.ai : -1; };
  const nextId = () => rows.length ? Math.max(...rows.map(a => a.id)) + 1 : 0;
  for (const x of el.querySelectorAll('[data-af], [data-ff]')){
    x.onclick = e => e.stopPropagation();
    x.onkeydown = e => { if (e.key === 'Enter' && x.tagName === 'INPUT') x.blur(); };
    x.onchange = () => {
      const ai = idx(x), v = qCopy(rows), a = v[ai];
      a.f = a.f || {};
      if (x.dataset.ff){
        const k = x.dataset.ff;
        a.f[k] = x.type === 'checkbox' ? x.checked : (k === 'event' || k === 'data') ? x.value : parseInt(x.value) || 0;
        return save(v, (a.name || 'Alias') + ': fill');
      }
      const k = x.dataset.af;
      if (k === 'name'){
        if (!x.value.trim()) { x.value = a.name; return; }
        a.name = x.value; return save(v, 'Rename an alias');
      }
      if (k === 'flag'){ a.flags = x.checked ? a.flags | +x.dataset.bit : a.flags & ~+x.dataset.bit; return save(v, (a.name || 'Alias') + ' flags'); }
      if (k === 'fill'){ a.fill = x.value; a.f = {}; return save(v, (a.name || 'Alias') + ': filled with'); }
      if (k === 'count'){ a.items[+x.dataset.j].count = parseInt(x.value) || 1; return save(v, (a.name || 'Alias') + ' inventory'); }
    };
  }
  for (const b of el.querySelectorAll('[data-act]')) b.onclick = e => {
    e.stopPropagation();
    const ai = idx(b), act = b.dataset.act, v = qCopy(rows), a = v[ai];
    if (act === 'blocks') return blocksOpen(r.key + '#' + a.id);
    if (act === 'toggle'){
      // (Ctrl+click: one more or one fewer selected; Shift+click: a run from the last one; a plain click folds/opens)
      r._asel = r._asel || new Set();
      if (e.ctrlKey || e.metaKey){ r._asel.has(a.id) ? r._asel.delete(a.id) : r._asel.add(a.id); r._alast = ai; return RP_KINDS.aliases(el, f, r, send); }
      if (e.shiftKey && r._alast !== undefined){
        for (let k = Math.min(r._alast, ai); k <= Math.max(r._alast, ai); k++) r._asel.add(rows[k].id);
        return RP_KINDS.aliases(el, f, r, send);
      }
      r._alast = ai;
      r._aopen.has(ai) ? r._aopen.delete(ai) : r._aopen.add(ai); return RP_KINDS.aliases(el, f, r, send);
    }
    if (act === 'ifa'){ const k = 'a' + ai; r._qopen.has(k) ? r._qopen.delete(k) : r._qopen.add(k); return RP_KINDS.aliases(el, f, r, send); }
    if (act === 'addref' || act === 'addloc'){
      const loc = act === 'addloc', id = nextId();
      v.push({id, location: loc, name: (loc ? 'Location' : 'Alias') + id, flags: 0, fill: 'conditions', f: {}, conds: [], keywords: [], items: [],
        spells: [], factions: [], packages: [], display: ''});
      r._aopen.add(v.length - 1);
      return save(v, 'Add an alias');
    }
    if (act === 'rmalias'){
      const used = (r.plain.find(x => x.kind === 'objectives') || {value: []}).value.some(o => o.targets.some(t => t.alias === a.id));
      if (used) toast('Objective markers still point at ' + (a.name || a.id) + ': change them too');
      r._aopen.clear();
      return save(v.filter((_x, k) => k !== ai), 'Take out alias ' + (a.name || a.id));
    }
    const refOk = !!b.dataset.ref;
    const pickInto = (fn, label) => { const p = pickForm(refOk); if (!p) return; fn([p.key, p.name]); return save(v, (a.name || 'Alias') + ': ' + label); };
    if (act === 'what') return pickInto(x => { a.f = a.f || {}; a.f.what = x; }, 'fill');
    if (act === 'reftype') return pickInto(x => { a.f.reftype = x; }, 'ref type');
    if (act === 'keyword') return pickInto(x => { a.f.keyword = x; }, 'keyword');
    if (act === 'nokeyword'){ a.f.keyword = ''; return save(v, (a.name || 'Alias') + ': keyword'); }
    if (act === 'quest') return pickInto(x => { a.f.quest = x; }, 'quest');
    if (act === 'display') return pickInto(x => { a.display = x; }, 'display name');
    if (act === 'nodisplay'){ a.display = ''; return save(v, (a.name || 'Alias') + ': display name'); }
    if (act.startsWith('ov-')){ const k = act.slice(3); return pickInto(x => { a[k] = x; }, k === 'voice' ? 'voice types' : 'override packages'); }
    if (act.startsWith('noov-')){ a[act.slice(5)] = ''; return save(v, (a.name || 'Alias') + ': ' + (act === 'noov-voice' ? 'voice types' : 'override packages')); }
    const m = act.match(/^(add|rm)-(\w+)$/);
    if (m){
      const list = m[2];
      if (m[1] === 'rm'){ a[list].splice(+b.dataset.j, 1); return save(v, (a.name || 'Alias') + ' ' + list); }
      return pickInto(x => { list === 'items' ? a.items.push({item: x, count: 1}) : a[list].push(x); }, list);
    }
  };
  for (const c of el.querySelectorAll('.rp-conds')){
    const ai = +c.dataset.ai;
    condEditor(c, rows[ai].conds, conds => { const v = qCopy(rows); v[ai].conds = conds; return save(v, (rows[ai].name || 'Alias') + ' conditions'); });
  }
};

// A log entry's fragment: its code in the quest's QF_ script, compiled with the CK's compiler; only when it compiles
// does the quest change (one Undo). Empty code and Compile takes the fragment away.
async function fragEditor(box, r, st, li, redraw){
  if (!r._frags) r._frags = get('/api/quest/fragments?key=' + encodeURIComponent(r.key));
  const fr = await r._frags;
  if (fr.error){ box.innerHTML = `<div class="empty-note">${esc(fr.error)}</div>`; return; }
  const mine = fr.fragments.find(x => x.stage === st.index && x.log === li);
  const k = 'code:' + st.index + ':' + li;
  const code = r[k] !== undefined ? r[k] : mine ? mine.code : '';
  box.innerHTML = `<div class="qf-h"><span class="mono" title="The quest's fragment script: ${esc(fr.script)}${mine ? ' · ' + esc(mine.function) : ''}">${esc(fr.script)}${mine ? ' · ' + esc(mine.function) : ''}</span>` +
    `<button data-act="fcompile" title="Save the script and compile it (F7)">${icon('play')} Compile</button></div>` +
    (fr.fragments.length && !fr.source ? `<div class="sc-note">${icon('info')} ${esc(fr.script)}'s source isn't here: unpack the game's sources (Scripts panel) to change its fragments.</div>` : '') +
    `<textarea class="qf-ta" spellcheck="false" wrap="off" rows="${Math.min(14, Math.max(3, code.split('\n').length + 1))}" placeholder="; Papyrus run when stage ${st.index} is set, e.g.&#10;SetObjectiveDisplayed(10)">${esc(code)}</textarea><div class="sc-errs"></div>`;
  const ta = box.querySelector('.qf-ta'), errs = box.querySelector('.sc-errs');
  ta.oninput = () => { r[k] = ta.value; };
  const compile = btn => pressing(btn, async () => {
    const got = await busy('Compiling ' + fr.script, () => post('/api/quest/fragment', {key: r.key, stage: st.index, log: li, code: ta.value}));
    if (got.error) return fail(got.error);
    if (!got.ok){
      errs.innerHTML = (got.errors || []).map(e => `<div class="sc-err">${icon('x')}<span class="mono">${e.line}:${e.col}</span> ${esc(e.text)}</div>`).join('') ||
        `<div class="sc-err">${icon('x')} ${esc((got.log || 'The compiler made nothing').trim().split('\n').slice(-2).join(' '))}</div>`;
      return toast('It didn\'t compile: the quest is unchanged');
    }
    delete r[k]; r._frags = null;
    showEdits(got.edits); r.plain = got.plain; r.changed = true;
    toast(ta.value.trim() ? 'Compiled: stage ' + st.index + ' runs it' : 'The fragment is taken away', 'ok');
    redraw();
  });
  box.querySelector('[data-act=fcompile]').onclick = e => compile(e.currentTarget);
  ta.onkeydown = e => {
    if (e.key === 'F7'){ e.preventDefault(); compile(box.querySelector('[data-act=fcompile]')); }
    else if (e.key === 'Tab'){ e.preventDefault(); ta.setRangeText('\t', ta.selectionStart, ta.selectionEnd, 'end'); ta.oninput(); }
  };
}

// ---------- a quest on the world map: its aliases' places as pins (server quest_map) ----------
async function questMapCard(key){
  const body = $('rec-body');
  let m;
  try { m = await get('/api/quest/map?key=' + encodeURIComponent(key)); } catch (e) { return; }
  if (!m || m.error) return;
  let card = body.querySelector('.qmap-card');
  if (!card){
    card = document.createElement('div');
    card.className = 'card qmap-card';
    const first = body.querySelector('#rc-plain');
    first ? body.insertBefore(card, first) : body.appendChild(card);
  }
  const out = m.pins.filter(p => p.world), inside = m.pins.filter(p => p.inside);
  card.innerHTML = `<h5>${icon('map')}Where it happens <em>${m.pins.length}</em></h5><div class="cb">` +
    (out.length ? `<button data-act="map">${icon('map')} Show on the world map</button>` : '') +
    m.pins.map((p, i) => `<div class="qm-row" data-i="${i}" title="${esc([p.alias, p.label, p.inside && 'inside ' + p.inside, ...p.objectives].filter(Boolean).join('\n'))}">` +
      `<div><b>${esc(p.alias)}</b>${p.inside ? ` <em>inside ${esc(p.inside)}</em>` : ''}</div>` +
      (p.label || p.objectives.length ? `<div><span>${esc(p.label || '')}</span>${p.objectives.length ? ` <em class="qm-o">${esc(p.objectives.join(' · '))}</em>` : ''}</div>` : '') + `</div>`).join('') +
    (m.none.length ? `<div class="empty-note">Not placed ahead of time: ${esc(m.none.map(n => n.alias).join(', '))}</div>` : '') + `</div>`;
  const map = card.querySelector('[data-act=map]');
  if (map) map.onclick = async () => {
    MAP.pins = out;
    await mapOpen(out[0].world);
    MAP.cx = out[0].p[0]; MAP.cy = out[0].p[1]; mapDraw();
  };
  for (const r of card.querySelectorAll('.qm-row')) r.onclick = async () => {
    const p = m.pins[+r.dataset.i];
    if (p.inside) return openCellView(p.cell);
    MAP.pins = out; await mapOpen(p.world); MAP.cx = p.p[0]; MAP.cy = p.p[1]; MAP.z = Math.max(MAP.z, 0.08); mapDraw();
  };
}
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const b = $('rec-body') && $('rec-body').querySelector('.rc-head .badge');
    if (key && b && b.textContent === 'QUST') questMapCard(key);
  };
}

// ---------- a message's buttons (schema 'buttons': ITXT and its conditions; CK parity, 4 Dec 2026): the text the
// player picks, shown only when its conditions hold; moved up, taken out or added, each one Undo ----------
RP_KINDS.buttons = (el, f, r, send) => {
  r._bopen = r._bopen || new Set();
  const rows = f.value;
  const save = (v, label) => send({[f.path]: v}, label);
  el.innerHTML = (rows.length ? '' : '<div class="empty-note">No buttons: the message just shows its text (a message box gets an OK)</div>') +
    rows.map((b, i) => `<div class="qs-l mb-row" data-i="${i}"><div class="rp-cl">` +
      `<input data-f="text" value="${esc(b.text)}" placeholder="Button text" title="What the button says" style="flex:1;min-width:0">` +
      `<a class="rp-if" data-act="ifs" title="Only when: the button shows only while these hold">${b.conds.length ? 'if ' + b.conds.length : '+ if'}</a>` +
      (i ? `<button class="ib" data-act="up" title="Move up (the button's number, which a script reads, changes with it)">↑</button>` : '') +
      `<button class="ib" data-act="rm" title="Take the button out">${icon('x')}</button></div>` +
      (r._bopen.has(i) ? `<div class="rp-conds" data-i="${i}"></div>` : '') + `</div>`).join('') +
    `<button class="rp-add" data-act="add" title="A button at the end (a script's ShowMessage returns its number, from 0)">${icon('plus')} Button</button>`;
  const at = x => { const d = x.closest('[data-i]'); return d ? +d.dataset.i : -1; };
  for (const x of el.querySelectorAll('[data-f=text]')){
    x.onkeydown = e => { if (e.key === 'Enter') x.blur(); };
    x.onchange = () => { const v = qCopy(rows); v[at(x)].text = x.value; save(v, 'Button text'); };
  }
  for (const b of el.querySelectorAll('[data-act]')) b.onclick = () => {
    const i = at(b), v = qCopy(rows), act = b.dataset.act;
    if (act === 'add'){ v.push({text: 'Button ' + (v.length + 1), conds: []}); return save(v, 'Add a button'); }
    if (act === 'rm'){ v.splice(i, 1); r._bopen.clear(); return save(v, 'Take out a button'); }
    if (act === 'up'){ [v[i - 1], v[i]] = [v[i], v[i - 1]]; r._bopen.clear(); return save(v, 'Move a button up'); }
    if (act === 'ifs'){ r._bopen.has(i) ? r._bopen.delete(i) : r._bopen.add(i); return RP_KINDS.buttons(el, f, r, send); }
  };
  for (const c of el.querySelectorAll('.rp-conds')){
    const i = +c.dataset.i;
    condEditor(c, rows[i].conds, conds => { const v = qCopy(rows); v[i].conds = conds; return save(v, 'Button conditions'); });
  }
};
{
  const sheet = typeof KEY_SHEET !== 'undefined' && KEY_SHEET.find(g => g[0] === 'Everything else');
  if (sheet) sheet[1].push(['Ctrl+Shift+R / D / O', 'Quest aliases (selected with Ctrl+click): Allow reserved / Allow disabled / Optional']);
}
