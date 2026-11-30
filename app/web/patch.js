// ---------- File › Make patch… (Ctrl+Shift+K) and File › Merge another plugin in… (patchserve.py, patch.py, mergein.py) ----------
// Make patch: Wrye Bash's bashed patch / Synthesis's list merging over the whole load order: every plugin's additions,
// removals and changed entries of leveled lists, containers, characters, keywords, races, outfits and form lists laid
// together, shown record by record with the plugins each change came from, then laid into the active plugin (or a new
// one) as one Undo. Merge another plugin in: xEdit's merge / zMerge: its records and placed things become the active
// plugin's own at the next Save (new form IDs, links re-pointed, masters added, FaceGen and voices copied); the merged
// plugin is then not loaded again, and never changed.
const MKP = {kinds: null, removals: 'all', into: 'new', name: 'Skyforge Patch'};

function mkpLine(sign, text, from, cls){
  return `<div class="mkp-l ${cls}"><b>${sign}</b><span>${esc(text)}</span><em>${esc(from)}</em></div>`;
}
function mkpRecord(r){
  const lines = r.fields.map(f => `<div class="mkp-f"><div class="mkp-fh">${esc(f.label)} <em>${f.was} → ${f.count}</em></div>` +
    f.added.map(([t, ps]) => mkpLine('+', t, ps.join(', '), 'add')).join('') +
    f.removed.map(([t, ps]) => mkpLine('−', t, ps.join(', '), 'rm')).join('') +
    f.changed.map(([a, b, p]) => mkpLine('~', a + ' → ' + b, p, 'ch')).join('') +
    (f.kept || []).map(([t, ps]) => mkpLine('=', t, 'kept: ' + ps.join(', ') + ' took it out, untagged', 'kp')).join('') + '</div>').join('');
  return `<details class="mkp-r"><summary><span class="mono mkp-t">${esc(r.type)}</span>` +
    `<a class="mkp-go" data-go="${esc(r.key)}" title="${esc(r.key)}">${esc(r.edid || r.key)}</a>` +
    `<span class="mkp-n">${esc(r.name && r.name !== r.edid ? r.name : '')}</span>` +
    `<span class="mkp-from" title="Changed by ${esc(r.from.join(', '))}; the game takes ${esc(r.winner)}'s">${esc(r.from.join(', '))}</span></summary>${lines}</details>`;
}
async function waitLoaded(){
  for (let i = 0; i < 900; i++){
    const s = await get('/api/state').catch(() => null);
    if (s && !s.loading && s.forms){ S.state = s; return s; }
    await new Promise(ok => setTimeout(ok, 500));
  }
  throw new Error('The game took too long to load again.');
}
async function makePatch(){
  if (!S.state || !S.state.forms) return toast('Wait until the game has loaded');
  const st = S.state, have = st.active || st.new_name;
  if (!MKP.kinds) MKP.into = st.new_name ? 'active' : 'new';
  const body = document.createElement('div');
  body.className = 'mkp';
  let plan = null;
  const draw = () => {
    const recs = plan ? plan.records : [];
    const kinds = plan ? plan.kind_labels : [];
    const tagged = plan ? Object.keys(plan.tags).length : 0;
    body.innerHTML = `<div class="kv"><span>Into</span><span class="mkp-into">` +
      (have ? `<label><input type="radio" name="mkp-i" value="active"${MKP.into === 'active' ? ' checked' : ''}> ${esc(have)}${st.new_name && !st.active ? ' <em class="note">new</em>' : ''}</label>` : '') +
      `<label><input type="radio" name="mkp-i" value="new"${MKP.into === 'new' || !have ? ' checked' : ''}> a new plugin <input class="dlg-in mkp-name" value="${esc(MKP.name)}" spellcheck="false" data-noenter></label></span>` +
      `<span>Merge</span><span class="mkp-kinds">${kinds.map(([k, l]) => `<label><input type="checkbox" data-k="${k}"${!MKP.kinds || MKP.kinds.includes(k) ? ' checked' : ''}> ${esc(l)}</label>`).join('')}</span>` +
      `<span>Removals</span><span><select class="mkp-rm"><option value="all"${MKP.removals === 'all' ? ' selected' : ''}>Kept from every plugin</option>` +
      `<option value="tagged"${MKP.removals === 'tagged' ? ' selected' : ''}>Only from plugins tagged for them (Wrye Bash: Delev, Relev…)</option></select></span></div>` +
      (!plan ? '' : `<p class="note mkp-sum">${recs.length ? `${icon('layers')} <b>${recs.length.toLocaleString()}</b> record${recs.length === 1 ? '' : 's'} to merge` : `${icon('check')} Nothing to merge`}` +
        ` of ${plan.looked.toLocaleString()} that more than one file has` + (plan.left.length ? ` · ${plan.left.length} left out` : '') +
        ` · Bash tags for ${tagged} plugin${tagged === 1 ? '' : 's'}${plan.loot.length ? ' (LOOT\'s masterlist read)' : ''}</p>` +
        `<div class="mkp-list">${recs.slice(0, 300).map(mkpRecord).join('')}` +
        (recs.length > 300 ? `<p class="note">and ${recs.length - 300} more</p>` : '') +
        (plan.left.length ? `<details class="mkp-r mkp-left"><summary>${icon('warn')} Left out <em>${plan.left.length}</em></summary>` +
          plan.left.slice(0, 200).map(x => `<div class="mkp-l kp"><b>·</b><span>${esc(x.type)} ${esc(x.edid || x.key)}</span><em>${esc(x.why)}</em></div>`).join('') + '</details>' : '') + `</div>`) +
      (plan && plan.already ? `<p class="note">${icon('warn')} ${plan.already} of them have changes of yours already: a list you changed yourself keeps your change.</p>` : '') +
      `<p class="note">${icon('info')} One Undo. Nothing is written until you Save; a new plugin goes ${esc(saveGoes())} and should load last.</p>`;
    for (const a of body.querySelectorAll('[data-go]')) a.onclick = e => { e.preventDefault(); openPanel('record'); showRecord(a.dataset.go); };
    for (const r of body.querySelectorAll('[name=mkp-i]')) r.onchange = () => { MKP.into = r.value; look(); };
    body.querySelector('.mkp-name').oninput = e => {
      MKP.name = e.target.value;
      if (MKP.into !== 'new'){ MKP.into = 'new'; MKP.refocus = true; look(); }
    };
    const again = () => {
      MKP.kinds = [...body.querySelectorAll('.mkp-kinds input')].filter(x => x.checked).map(x => x.dataset.k);
      MKP.removals = body.querySelector('.mkp-rm').value;
      look();
    };
    for (const c of body.querySelectorAll('.mkp-kinds input')) c.onchange = again;
    if (MKP.refocus){
      const n = body.querySelector('.mkp-name');
      n.focus();
      n.setSelectionRange(n.value.length, n.value.length);
      MKP.refocus = false;
    }
    body.querySelector('.mkp-rm').onchange = again;
  };
  const look = async () => {
    const btn = body.closest('.dlg') && body.closest('.dlg').querySelector('.dlg-f .primary');
    if (btn) btn.disabled = true;
    try {
      plan = await busy('Comparing the load order\'s lists', () => get('/api/patch?removals=' + MKP.removals + (MKP.kinds ? '&kinds=' + MKP.kinds.join(',') : '') +
        (MKP.into === 'new' || !have ? '&into=new' : '')));
    } catch (e){ fail(e); return; }
    draw();
    if (btn) btn.disabled = !plan.records.length;
  };
  draw();
  const shown = dialog({title: 'Make patch', body, width: 720, onOpen: () => look(), buttons: [['Close', null],
    ['Make patch', () => ({into: MKP.into, name: MKP.name.trim()}), true]]});
  const got = await shown;
  if (!got || !plan || !plan.records.length) return;
  if (got.into === 'new' || !have){
    const name = got.name.replace(/\.es[mpl]$/i, '') + '.esp';
    if (!/^[^<>:"/\\|?*]+$/.test(name)) return fail('"' + name + '" isn\'t a file name the game can load.');
    let r = await post('/api/newplugin', {name});
    if (r.error === 'unsaved'){
      const what = await dialog({title: 'Unsaved changes', body: `<p>${esc(st.active || 'Your work')} has unsaved changes. A new plugin starts from what's saved.</p>`,
        buttons: [['Cancel', null], ['Throw them away', 'discard'], ['Save first', 'save', true]]});
      if (!what) return;
      if (what === 'save'){ await save(); return toast('Saved. Choose File › Plugin tools › Make patch again for the patch.'); }
      r = await post('/api/newplugin', {name, discard: true});
    }
    if (r.error) return fail(r.error);
    try { await busy('Starting ' + r.name, waitLoaded); } catch (e){ return fail(e); }
    S.state.new_name = r.name;
    S.state.active = null;
    $('active').innerHTML = activeHtml(S.state);
    MKP.into = 'active';
  }
  const r = await busy('Making the patch', () => post('/api/patch', {kinds: MKP.kinds, removals: MKP.removals}));
  if (r.error) return fail('No patch made: ' + r.error);
  showEdits(r.edits);
  toast(`Patch made in ${r.into}: ${r.records} record${r.records === 1 ? '' : 's'} merged, one Undo` +
    (r.kept.length ? `; ${r.kept.length} list${r.kept.length === 1 ? '' : 's'} you'd changed kept as you had them` : '') +
    `. Save (Ctrl+S) writes it ${saveGoes()}`, 'ok', 8000);
  if (S.recordShown && $('rc-plain')) showRecord(S.recordShown);
}

// ---------- Merge another plugin in ----------
function mrgFiles(m){
  const f = m.files, n = f.facegen.length;
  return [n && `${n} FaceGen file${n === 1 ? '' : 's'}`, f.voices && `${f.voices} voice file${f.voices === 1 ? '' : 's'}`,
    f.seq && 'its SEQ'].filter(Boolean).join(', ') || 'none';
}
async function mergeIn(plugin){
  if (!S.state || !S.state.forms) return toast('Wait until the game has loaded');
  let m;
  try { m = await busy('Reading ' + (plugin || 'the plugins'), () => get('/api/merge' + (plugin ? '?plugin=' + encodeURIComponent(plugin) : ''))); }
  catch (e){ return fail(e); }
  const body = document.createElement('div');
  body.className = 'mrg';
  const refuse = m.refuse || [];
  const types = Object.entries(m.records || {}).sort((a, b) => b[1] - a[1]);
  body.innerHTML = `<div class="kv"><span>Plugin</span><span><select class="mrg-p">${(m.choices || []).map(x => `<option${x === m.plugin ? ' selected' : ''}>${esc(x)}</option>`).join('')}</select></span>` +
    `<span>Into</span><span>${esc(m.into || 'no active file')}</span>` +
    (m.plugin && !refuse.length || types.length ? `<span>Records</span><span>${(m.own || 0).toLocaleString()} new, ${(m.overrides || 0).toLocaleString()} changing other files' <em class="note" title="${esc(types.map(([t, n]) => t + ' ' + n).join(', '))}">${esc(types.slice(0, 6).map(([t, n]) => t + ' ' + n).join(' · '))}${types.length > 6 ? ' …' : ''}</em></span>` +
      `<span>Placed</span><span>${(m.placed || 0).toLocaleString()} in ${m.cells || 0} cell${m.cells === 1 ? '' : 's'}${m.worlds ? `, ${m.worlds} worldspace${m.worlds === 1 ? '' : 's'}` : ''}</span>` +
      `<span>Masters added</span><span>${m.masters_added && m.masters_added.length ? esc(m.masters_added.join(', ')) : 'none'}</span>` +
      `<span>Files renamed</span><span title="Copied beside ${esc(m.into || '')} under its name and the new form IDs; ${esc(m.plugin)}'s own stay as they are">${esc(mrgFiles(m))}</span>` +
      `<span>Scripts</span><span class="mrg-s">${m.scripts && m.scripts.length ? m.scripts.map(s => `<span class="mono${s.names_it ? ' mrg-bad' : ''}" title="${esc(s.where)}${s.names_it ? ': names ' + m.plugin + ' by file' : ''}">${esc(s.name)}</span>`).join(' ') : 'none'}</span>` : '') +
    `</div>` +
    (refuse.length ? `<div class="mrg-no">${refuse.map(x => `<p>${icon('warn')} ${esc(x)}</p>`).join('')}</div>` : '') +
    (m.notes && m.notes.length && !refuse.length ? `<ul class="note mrg-notes">${m.notes.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '') +
    (m.pending && m.pending.length ? `<p class="note">${icon('info')} Waiting to merge at the next Save: ${esc(m.pending.join(', '))}.</p>` : '') +
    (!refuse.length ? `<p class="note">${icon('info')} One Undo. At Save ${esc(m.plugin)}'s forms become ${esc(m.into)}'s own and it is no longer loaded. ` +
      `It is never changed or deleted: turn it off afterwards (with both on, everything it adds is in the game twice).</p>` : '');
  let other = null;
  const sel = body.querySelector('.mrg-p');
  if (sel) sel.onchange = e => { other = e.target.value; body.closest('.dlg-back').querySelector('.dlg-f button').click(); };
  const buttons = [['Close', null]];
  if (!refuse.length && m.plugin) buttons.push(['Merge in', true, true]);
  const got = await dialog({title: 'Merge another plugin in', body, width: 620, buttons});
  if (other && other !== m.plugin) return mergeIn(other);
  if (!got) return;
  const r = await busy('Merging ' + m.plugin + ' in', () => post('/api/merge', {plugin: m.plugin}));
  if (r.error) return fail('Not merged: ' + r.error);
  showEdits(r.edits);
  toast(`${m.plugin} goes into ${r.into} at the next Save (Ctrl+S): one Undo, or its × in the Changes panel`, 'ok', 8000);
}

{
  // (beside the other plugin tools: placed once every script has added its own, whatever order they load in)
  addEventListener('load', () => {
    const file = MENUS.find(x => x[0] === 'File')[1];
    const at = Math.max(file.findIndex(x => x.label === 'Clean plugin…'), file.findIndex(x => x.label === 'Light plugin (ESL)…'),
      file.findIndex(x => x.label === 'Get ready to share…'));
    file.splice(at >= 0 ? at + 1 : file.length, 0,
      {label: 'Make patch…', key: 'Ctrl+Shift+K', run: makePatch, off: () => !S.state || !S.state.forms},
      {label: 'Merge another plugin in…', run: () => mergeIn(), off: () => !S.state || !S.state.forms});
  });
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Make patch…', icon: 'layers', group: 'Tools', key: 'Ctrl+Shift+K', run: makePatch});
    E.push({label: 'Merge another plugin in…', icon: 'plus', group: 'Tools', run: () => mergeIn()});
    return E;
  };
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (e.ctrlKey && e.shiftKey && !e.altKey && (e.key || '').toLowerCase() === 'k'){ e.preventDefault(); makePatch(); }
  });
  // (after a Save that merged plugins in: what happened, and what's left to do)
  const _save = save;
  save = async (...a) => {
    const before = S.lastSave;
    const r = await _save(...a);
    const s = S.lastSave;
    if (s && s !== before && s.merged && s.merged.plugins && s.merged.plugins.length){
      const ps = s.merged.plugins.join(', '), n = (s.merged.report || []).reduce((t, x) => t + x.records, 0);
      dialog({title: 'Merged', width: 560, body: `<p>${icon('check')} ${esc(ps)} ${s.merged.plugins.length === 1 ? 'is' : 'are'} in ${esc(s.active)} now: ` +
        `${n.toLocaleString()} record${n === 1 ? '' : 's'}, ${s.merged.copied} file${s.merged.copied === 1 ? '' : 's'} copied under the new form IDs.</p>` +
        `<p>${esc(ps)} ${s.merged.plugins.length === 1 ? 'isn\'t' : 'aren\'t'} loaded any more and ${s.merged.plugins.length === 1 ? 'hasn\'t' : 'haven\'t'} been changed. ` +
        `Turn ${s.merged.plugins.length === 1 ? 'it' : 'them'} off in File › Load order or your mod manager: with both on, everything ${s.merged.plugins.length === 1 ? 'it adds' : 'they add'} is in the game twice. ` +
        `Scripts and archives of ${s.merged.plugins.length === 1 ? 'its' : 'theirs'} still have to come along.</p>` +
        (s.merged.skipped.length ? `<p class="note">${icon('warn')} Not copied (already there, or unreadable): ${esc(s.merged.skipped.slice(0, 4).join(', '))}${s.merged.skipped.length > 4 ? ' …' : ''}</p>` : '')});
    }
    return r;
  };
}
