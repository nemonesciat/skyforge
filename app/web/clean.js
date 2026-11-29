// ---------- File › Clean plugin… and the Health panel's Fix (server clean_preview / clean_fix, clean.py) ----------
// xEdit's Quick Auto Clean with a preview first: records identical to their master taken out, references deleted
// outright brought back disabled and sunk, deleted navmeshes put back to the master's only when ticked. A file step
// (the old plugin kept in backups), not an Undo, and asked about before anything is written.
const CLEAN_KINDS = [
  ['itm', 'Identical to master', 'Taken out: they repeat the master unchanged and only undo later mods\' changes to the same records.'],
  ['udr', 'Deleted references', 'Brought back initially disabled and sunk to z −30000, as xEdit does: the same in game, but mods and scripts that touch them no longer crash it.'],
  ['navm', 'Deleted navmeshes', 'Put back as the master has them (the deletion is dropped): the game crashes on a navmesh that\'s gone. If the plugin made its own navmesh there, the two overlap: look at the cell in the Creation Kit after.'],
];
const CLEAN_KEEP_ITM = {
  'unofficial skyrim special edition patch.esp': 'Don\'t clean these: the Unofficial Patch keeps them on purpose (putting a record back as its master has it, over a later official file\'s change), and LOOT says to leave them. Left unticked.',
};
function cleanRows(rows){
  const shown = rows.slice(0, 200);
  return `<div class="cln-list">${shown.map(r => `<div class="cln-r" title="${esc(r.note || '')}"><a class="mono" data-go="${esc(r.key)}">${esc(r.key)}</a>` +
    `<span class="mono note">${esc(r.tag)}</span><span>${esc(r.label || '')}${r.note ? ` <em>· ${esc(r.note)}</em>` : ''}</span></div>`).join('')}` +
    (rows.length > shown.length ? `<div class="note">and ${rows.length - shown.length} more</div>` : '') + `</div>`;
}
async function cleanDialog(plugin, focus){
  let c;
  try { c = await busy('Looking through ' + (plugin || S.state && S.state.active || 'the plugin'), () => get('/api/clean' + (plugin ? '?plugin=' + encodeURIComponent(plugin) : ''))); }
  catch (e){ return fail(e); }
  const body = document.createElement('div');
  body.className = 'cln';
  const n = {itm: c.itm.length, udr: c.udr.length, navm: c.navm.length};
  const nothing = !n.itm && !n.udr && !n.navm;
  // (plugins whose records identical to the master are there on purpose: LOOT says not to clean them; left unticked)
  const keep = CLEAN_KEEP_ITM[c.plugin.toLowerCase()];
  body.innerHTML = `<div class="kv"><span>Plugin</span><span><select class="cln-p">${c.choices.map(x => `<option${x.toLowerCase() === c.plugin.toLowerCase() ? ' selected' : ''}>${esc(x)}</option>`).join('')}</select></span>` +
    `<span>Records</span><span>${c.records.toLocaleString()}</span></div>` +
    (nothing ? `<p class="cln-ok">${icon('check')} Nothing to clean: no records identical to their master, nothing deleted outright.</p>` :
      CLEAN_KINDS.map(([k, title, what]) => !n[k] ? '' :
        `<details class="cln-k"${k === focus || (!focus && k !== 'navm') ? ' open' : ''}><summary><label><input type="checkbox" class="cln-c" data-k="${k}"${(k !== 'navm' || focus === 'navm') && !(k === 'itm' && keep) ? ' checked' : ''}> ${title} <em>${n[k]}</em></label></summary>` +
        (k === 'itm' && keep ? `<p class="note cln-keep">${icon('warn')} ${keep}</p>` : '') +
        `<p class="note">${what}</p>${cleanRows(c[k])}</details>`).join('')) +
    (c.skipped.length ? `<p class="note">${icon('warn')} ${c.skipped.length} deleted reference${c.skipped.length === 1 ? '' : 's'} can't be brought back (no base or place to read): left as they are.</p>` : '') +
    (c.unsaved && !nothing ? `<p class="note">${icon('warn')} There are unsaved changes: Save first (cleaning loads the game again after).</p>` : '') +
    (!nothing ? `<p class="note">${icon('info')} A new copy of ${esc(c.plugin)} is written; the old one goes to backups first.</p>` : '');
  for (const a of body.querySelectorAll('[data-go]')) a.onclick = () => { openPanel('record'); showRecord(a.dataset.go); };
  let other = null;
  body.querySelector('.cln-p').onchange = e => { other = e.target.value; body.closest('.dlg-back').querySelector('.dlg-f button').click(); };
  const buttons = [['Close', null]];
  if (!nothing && !c.unsaved) buttons.push(['Clean…', b => Object.fromEntries([...b.querySelectorAll('.cln-c')].map(x => [x.dataset.k, x.checked])), true]);
  const got = await dialog({title: 'Clean plugin', body, width: 600, buttons});
  if (other && other !== c.plugin) return cleanDialog(other);
  if (!got) return;
  const pick = {itm: !!got.itm, udr: !!got.udr, navm: !!got.navm};
  const parts = [pick.itm && `take out ${n.itm} record${n.itm === 1 ? '' : 's'} identical to the master`,
    pick.udr && `bring back ${n.udr} deleted reference${n.udr === 1 ? '' : 's'} disabled`,
    pick.navm && `put back ${n.navm} deleted navmesh${n.navm === 1 ? '' : 'es'}`].filter(Boolean);
  if (!parts.length) return fail('Nothing ticked: nothing was cleaned.');
  const sure = await ask('Clean plugin', `In ${c.plugin}: ${parts.join(', ')}? The old file is kept in backups.`, 'Clean');
  if (!sure) return;
  const r = await busy('Cleaning ' + c.plugin, () => post('/api/clean', Object.assign({plugin: c.plugin}, pick)));
  if (r.error) return fail('Not cleaned: ' + r.error);
  const recheck = !!HLT.last;
  if (recheck){ HLT.last = null; hltDraw(); }
  toast(`Cleaned ${r.plugin}: ` + [r.itm.length && `${r.itm.length} taken out`, r.udr.length && `${r.udr.length} undeleted and disabled`,
    pick.navm && r.navm.length && `${r.navm.length} navmesh${r.navm.length === 1 ? '' : 'es'} put back`].filter(Boolean).join(', ') +
    '. The previous copy is in backups', 'ok', 7000);
  // (the game loads again with the clean file; then the Health panel, if it had findings, checks again by itself)
  if (recheck) busy('Checking the load order again', async () => {
    for (let t = 0; t < 600; t++){
      const s = await get('/api/state').catch(() => null);
      if (s && !s.loading && s.forms) break;
      await new Promise(ok => setTimeout(ok, 500));
    }
    try { HLT.last = (await get('/api/health')).findings; } catch (e) { return fail(e); }
    hltDraw();
  });
}
{
  // the Health panel: a Fix on each cleaning finding, opening the dialog for that plugin
  const FIXABLE = {'Identical to master': 'itm', 'Deleted references': 'udr', 'Deleted navmeshes': 'navm'};
  const _draw = hltDraw;
  hltDraw = function(){
    _draw();
    const f = HLT.last;
    if (!f) return;
    const order = HLT_LEVELS.flatMap(([lv]) => f.filter(x => x.level === lv));
    hBox.querySelectorAll('.hlt-i').forEach((el, k) => {
      const x = order[k];
      if (!x || !FIXABLE[x.title] || !x.plugin) return;
      const b = document.createElement('button');
      b.className = 'hlt-fix';
      b.textContent = 'Fix';
      b.title = 'Clean ' + x.plugin + '… (a preview first)';
      b.onclick = () => cleanDialog(x.plugin, FIXABLE[x.title]);
      el.insertBefore(b, el.firstChild);
    });
  };
  hltDraw();
  // (beside the other plugin tools: placed once every script has added its own, whatever order they load in)
  addEventListener('load', () => {
    const file = MENUS.find(m => m[0] === 'File')[1];
    const at = Math.max(file.findIndex(x => x.label === 'Light plugin (ESL)…'), file.findIndex(x => x.label === 'Get ready to share…'));
    file.splice(at >= 0 ? at + 1 : file.length, 0, {label: 'Clean plugin…', run: () => cleanDialog(), off: () => !S.state || !S.state.forms});
  });
}
