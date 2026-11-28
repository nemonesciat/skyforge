// ---------- quests in the Record panel (schema.py's QUST): stages and their log entries, objectives and their
// targets, aliases (read only for now). Each change is one Undo, sent as the whole list; what a row doesn't show
// (old script data, a log entry's text left alone) stays as it was on the server.
const STAGE_FLAGS = [[0x2, 'Start-up stage'], [0x4, 'Shut-down stage'], [0x8, 'Keep instance data']];
const LOG_FLAGS = [[0x1, 'Completes the quest'], [0x2, 'Fails the quest']];

function qCopy(v){ return JSON.parse(JSON.stringify(v)); }
function qFlags(list, value, at){
  return list.map(([bit, l]) => `<label><input type="checkbox" ${at} data-bit="${bit}" ${(value & bit) ? 'checked' : ''}>${esc(l)}</label>`).join('');
}

RP_KINDS.stages = (el, f, r, send) => {
  r._qopen = r._qopen || new Set();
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
      `<button class="ib" data-act="rmlog" title="Take the log entry out">${icon('x')}</button></div>` +
      (r._qopen.has(si + ':' + li) ? `<div class="rp-conds" data-si="${si}" data-li="${li}"></div>` : '') + `</div>`).join('') +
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
    if (act === 'ifs'){ const k = si + ':' + li; r._qopen.has(k) ? r._qopen.delete(k) : r._qopen.add(k); return RP_KINDS.stages(el, f, r, send); }
  };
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

RP_KINDS.aliases = (el, f) => {
  el.innerHTML = f.value.length ? `<table class="qa">${f.value.map(a => `<tr><td class="mono">${a.id}</td><td>${esc(a.name || '')}</td>` +
    `<td>${a.location ? 'location' : 'reference'}</td><td>${esc(a.fill)}${a.what ? `: <a data-go="${esc(a.what[0])}">${esc(a.what[1] || a.what[0])}</a>` : ''}</td></tr>`).join('')}</table>` +
    `<div class="empty-note">Aliases can't be changed here yet.</div>` : '<div class="empty-note">No aliases</div>';
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
};
