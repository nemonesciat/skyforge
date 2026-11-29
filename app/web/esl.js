// ---------- File › Light plugin (ESL) (server esl_info / esl_compact / esl_light, esl.py) ----------
// Whether the active plugin can be light: how many forms of its own it adds and whether their numbers fit
// (0x800-0xFFF, from header 1.71 0x001-0xFFF), what's risky (new cells, new worldspaces). Then the offer:
// Flag as light when it fits, Compact form IDs (xEdit's "Compact FormIDs for ESL") when only the numbers are in the
// way. Both are a file step (the old plugin kept in backups), not an Undo, and are asked about first.
async function eslDialog(){
  if (!S.state || !S.state.active) return fail('Save your work into a plugin first (File › Save).');
  const c = await get('/api/esl');
  if (c.error) return fail(c.error);
  const hex = n => n.toString(16).toUpperCase().padStart(3, '0');
  const range = `${hex(c.low)}–FFF`;
  const kind = c.esl ? 'light (.esl)' : c.flagged ? 'light (flagged)' : 'full';
  let verdict;
  if (c.fits) verdict = `${icon('check')} Its own form IDs fit a light plugin.`;
  else if (c.can_compact) verdict = `${icon('info')} ${c.out_of_range} of its own form IDs are outside ${range}: compacting moves them into 800–FFF.`;
  else verdict = `${icon('warn')} It can't be light as it is.`;
  const body = document.createElement('div');
  body.className = 'esl';
  body.innerHTML = `<div class="kv"><span>Plugin</span><span><b>${esc(c.name)}</b> · ${kind} · header ${c.version.toFixed(2)}</span>` +
    `<span>Own forms</span><span>${c.own} of ${c.low === 1 ? 4095 : 2048} (${range})</span>` +
    `<span>Out of range</span><span>${c.out_of_range}${c.out_sample.length ? ` <span class="mono note">${c.out_sample.join(' ')}${c.out_of_range > c.out_sample.length ? ' …' : ''}</span>` : ''}</span>` +
    `<span>Masters on it</span><span>${c.mastered_by.length ? c.mastered_by.map(esc).join(', ') : 'none'}</span></div>` +
    `<p class="esl-v">${verdict}</p>` +
    c.reasons.map(r => `<p class="note">${icon('warn')} ${esc(r)}</p>`).join('') +
    c.notes.map(r => `<p class="note">${icon('warn')} ${esc(r)}</p>`).join('') +
    (c.unsaved ? `<p class="note">${icon('warn')} There are unsaved changes: Save first.</p>` : '') +
    (c.can_compact ? `<p class="note">${icon('info')} Compacting changes the plugin's numbers: other plugins made with it as a master and saved games that use it still hold the old ones and would break. Its voice files, FaceGen heads and SEQ file are renamed to match; the old plugin is kept in backups.` +
      (c.archives.length ? ` Its archive (${c.archives.map(esc).join(', ')}) keeps files under the old numbers: pack it again after (File › Get ready to share).` : '') + `</p>` +
      `<label class="esl-also"><input type="checkbox" class="esl-l" checked> Flag as light after</label>` : '');
  const buttons = [['Close', null]];
  if (!c.unsaved && c.flagged && !c.esl) buttons.push(['Make it full', 'full']);
  if (!c.unsaved && c.fits && !c.light) buttons.push(['Flag as light', 'light', true]);
  if (!c.unsaved && c.can_compact) buttons.push(['Compact form IDs…', b => ({compact: true, light: b.querySelector('.esl-l').checked}), true]);
  const got = await dialog({title: 'Light plugin (ESL)', body, width: 560, buttons});
  if (!got) return;
  if (got === 'light' || got === 'full'){
    const on = got === 'light';
    const r = await busy(on ? 'Flagging ' + c.name + ' light' : 'Making ' + c.name + ' full', () => post('/api/esl/light', {on}));
    if (r.error) return fail(r.error);
    toast(`${c.name} is ${on ? 'light' : 'full'} now${r.backup ? '. The previous copy is in backups' : ''}`, 'ok');
    return;
  }
  const sure = await ask('Compact form IDs', `Renumber ${c.out_of_range} of ${c.name}'s own forms into 800–FFF and rewrite every link to them inside it` +
    `${got.light ? ', then flag it light' : ''}? Plugins and saved games that already use ${c.name} would break. The old plugin is kept in backups.`, 'Compact');
  if (!sure) return;
  const r = await busy('Compacting ' + c.name, () => post('/api/esl/compact', {light: got.light}));
  if (r.error) return fail('Not compacted: ' + r.error);
  toast(`Compacted ${c.name}: ${r.moved} form${r.moved === 1 ? '' : 's'} renumbered` + (r.renamed ? `, ${r.renamed} voice or face file${r.renamed === 1 ? '' : 's'} renamed` : '') +
    (r.light ? ', flagged light' : '') + '. The previous copy is in backups', 'ok', 7000);
}
{
  const file = MENUS.find(m => m[0] === 'File')[1];
  const at = file.findIndex(x => x.label === 'Get ready to share…');
  file.splice(at + 1, 0, {label: 'Light plugin (ESL)…', run: eslDialog, off: () => !S.state || !S.state.active});
}
