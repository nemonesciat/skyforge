// ---------- Export text / Import text (File menu): the Creation Kit's localization round trip, which CKPE brings out of
// hiding (its Import: Dialogue, Quest Stages, Quest Objectives, Names, Descriptions). A tab-separated table a kind;
// Import reads a table back (Skyforge's columns or the CK's), shows what would change, and changes it all as one Undo.
const TI_KINDS = [['dialogue', 'Dialogue'], ['names', 'Names'], ['descriptions', 'Descriptions'], ['stages', 'Quest stages'], ['objectives', 'Quest objectives']];

async function textExport(){
  const v = await dialog({title: 'Export text', width: 420,
    body: `<label class="fld"><span>What</span><select class="ti-kind">${TI_KINDS.map(([k, l]) => `<option value="${k}">${l}</option>`).join('')}</select></label>` +
      `<p class="note">The records ${esc((S.state && (S.state.active || S.state.new_name)) || 'your plugin')} makes or changes, as a tab-separated table that opens in a spreadsheet. Change the text, keep the Form ID column, and File › Import text puts it back.</p>`,
    buttons: [['Cancel', null], ['Export', b => ({kind: b.querySelector('.ti-kind').value}), true]]});
  if (!v) return;
  const res = await busy('Writing the ' + TI_KINDS.find(k => k[0] === v.kind)[1].toLowerCase() + ' table', () => fetch('/api/text/export?kind=' + v.kind));
  if (!res.ok){ const j = await res.json().catch(() => null); return fail((j && j.error) || 'It couldn’t be exported'); }
  const name = res.headers.get('X-File-Name') || 'Text.txt';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await res.blob()); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  toast('Saved ' + name + ' (your browser’s downloads)', 'ok');
}

async function textImport(){
  const inp = document.createElement('input');
  inp.type = 'file'; inp.accept = '.txt,.tsv,.csv,text/plain,text/tab-separated-values';
  inp.onchange = async () => {
    const f = inp.files && inp.files[0];
    if (!f) return;
    const text = await f.text();
    const p = await busy('Reading ' + f.name, () => post('/api/text/import/plan', {text}));
    if (p.error) return fail(p.error);
    const n = p.changes.length;
    const rows = p.changes.slice(0, 40).map(c => `<tr><td class="mono">${esc(c.key.split(':').pop())}</td><td>${esc(c.what)}</td>` +
      `<td class="ti-old">${esc(c.old)}</td><td>${esc(c.new)}</td></tr>`).join('');
    const extra = [p.same ? p.same + ' already the same' : '', p.missing.length ? p.missing.length + ' rows name a record that isn’t loaded' : '',
      p.refused.length ? p.refused.length + ' rows can’t be used (' + esc(p.refused[0]) + (p.refused.length > 1 ? '…' : '') + ')' : ''].filter(Boolean).join(' · ');
    const go = await dialog({title: 'Import ' + p.label.toLowerCase(), width: 760,
      body: `<p><b>${n}</b> change${n === 1 ? '' : 's'} from ${esc(f.name)}${extra ? ' · ' + extra : ''}.</p>` +
        (n ? `<div class="ti-list"><table class="ti-t"><tr><th>Form ID</th><th>What</th><th>Now</th><th>From the table</th></tr>${rows}</table></div>` +
          (n > 40 ? `<p class="note">and ${n - 40} more</p>` : '') : '<p class="note">Nothing to change.</p>'),
      buttons: n ? [['Cancel', null], ['Import ' + n, true, true]] : [['Close', null, true]]});
    if (!go) return;
    const r = await busy('Changing ' + n + ' texts', () => post('/api/text/import', {text}));
    if (r.error) return fail(r.error);
    if (r.edits) showEdits(r.edits);
    toast(r.done + ' record' + (r.done === 1 ? '' : 's') + ' changed (one Undo)' + (r.errors && r.errors.length ? ' · ' + r.errors.length + ' refused: ' + r.errors[0] : ''), r.errors && r.errors.length ? 'warn' : 'ok', 6000);
  };
  inp.click();
}

(() => {
  const file = (MENUS.find(m => m[0] === 'File') || [])[1];
  if (file) file.push({label: 'Export text…', run: () => textExport().catch(fail)}, {label: 'Import text…', run: () => textImport().catch(fail)});
  const st = document.createElement('style');
  st.textContent = '.ti-list{max-height:52vh;overflow:auto;border:1px solid var(--line2);border-radius:6px}' +
    '.ti-t{width:100%;border-collapse:collapse;font-size:12px}.ti-t th{position:sticky;top:0;background:var(--panel2);text-align:left;padding:4px 6px}' +
    '.ti-t td{padding:3px 6px;border-top:1px solid var(--line);vertical-align:top}.ti-t .ti-old{color:var(--muted);text-decoration:line-through}';
  document.head.appendChild(st);
})();
