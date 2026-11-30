// ---------- File › Localization (localize.py): as xEdit's Localization menu, plus translation tables ----------
// Localize: the plugin's text moves into Strings\<plugin>_<language>.STRINGS / DLSTRINGS / ILSTRINGS and the plugin
// keeps string IDs (header flag 0x80). Delocalize: the text goes back into the plugin. Both write the plugin at once
// (a copy in backups first) and load the game again, so they wait for a Save. Export translation: the texts as
// xTranslator's XML (or CSV) with a column to translate; Import translation: that file back as one language's files.
async function stringsInfo(){
  if (!S.state || !S.state.active){ fail('Save your work into a plugin first (File › Save).'); return null; }
  const r = await get('/api/strings').catch(e => ({error: e.message}));
  if (r.error){ fail(r.error); return null; }
  return r;
}
function langSelect(cls, langs, pick){
  return `<select class="${cls}">${langs.map(([k, n]) => `<option value="${k}"${k === pick ? ' selected' : ''}>${esc(n)} (${k})</option>`).join('')}</select>`;
}
function stringsReload(r, what){
  toast(what, 'ok', 5000);
  S.reopenAfterLoad = S.openCell;
}
async function localizePlugin(undo){
  const info = await stringsInfo();
  if (!info) return;
  if (!undo && info.localized) return toast(`${info.active} is localized already`);
  if (undo && !info.localized) return toast(`${info.active} isn't localized`);
  if (info.unsaved) return fail('Save first: ' + (undo ? 'Delocalize' : 'Localize') + ' writes the plugin as it is on disk.');
  const stem = info.active.replace(/\.es[mpl]$/i, '');
  const body = document.createElement('div');
  body.innerHTML = `<label class="fld"><span>Language</span>${langSelect('lz-lang', info.languages, info.lang)}</label>` +
    `<p class="note" title="${undo ? 'Text from that language\'s strings files (English where there are none); the strings files stay.'
      : 'Into .STRINGS, .DLSTRINGS and .ILSTRINGS; the plugin keeps a number for each text.'} ${esc(info.active)} is written now; the previous copy goes to backups.">${undo
      ? `Text back into ${esc(info.active)}, written now.`
      : `Text into Strings\\${esc(stem)}_&lt;language&gt;.*, written now.`}</p>`;
  const lang = await dialog({title: undo ? 'Delocalize' : 'Localize', body, width: 480, buttons: [['Cancel', null],
    [undo ? 'Delocalize' : 'Localize', b => b.querySelector('.lz-lang').value, true]]});
  if (!lang) return;
  await busy(undo ? 'Delocalizing ' + info.active : 'Localizing ' + info.active, async () => {
    const r = await post('/api/strings/' + (undo ? 'delocalize' : 'localize'), {lang});
    if (r.error === 'unsaved') return fail('Save first: there are unsaved changes.');
    if (r.error) return fail(r.error);
    stringsReload(r, undo ? `Delocalized: ${r.texts} texts back in ${info.active}` + (r.missing ? ` (${r.missing} had no text)` : '')
                          : `Localized: ${r.texts} texts in ${r.written.length} strings files (${r.language})`);
  });
}
function download(name, text, type){
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {type}));
  a.download = name;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}
async function exportTranslation(){
  const info = await stringsInfo();
  if (!info) return;
  if (!info.localized) return fail(`${info.active} isn't localized: File › Plugin tools › Localization › Localize first.`);
  const other = info.have.find(l => l !== info.lang) || (info.lang === 'french' ? 'german' : 'french');
  const body = document.createElement('div');
  body.innerHTML = `<label class="fld"><span>From</span>${langSelect('tr-src', info.languages, info.lang)}</label>` +
    `<label class="fld"><span>Into</span>${langSelect('tr-dst', info.languages, other)}</label>` +
    `<label class="fld"><span>Format</span><span><label><input type="radio" name="tr-f" value="xml" checked> XML (xTranslator)</label> ` +
    `<label><input type="radio" name="tr-f" value="csv"> CSV (spreadsheet)</label></span></label>` +
    `<p class="note">One row a text: translate the Dest / translation column, then Import translation. Rows the other language already has are filled in.</p>`;
  const got = await dialog({title: 'Export translation', body, width: 480, buttons: [['Cancel', null],
    ['Export', b => ({source: b.querySelector('.tr-src').value, lang: b.querySelector('.tr-dst').value, format: b.querySelector('[name=tr-f]:checked').value}), true]]});
  if (!got) return;
  const r = await busy('Exporting the texts', () => post('/api/strings/export', got));
  if (r.error) return fail(r.error);
  download(r.file, r.text, got.format === 'csv' ? 'text/csv' : 'application/xml');
  S.lastExport = {file: r.file, rows: r.rows};
  toast(`${r.file}: ${r.rows} texts` + (r.translated ? `, ${r.translated} translated already` : ''), 'ok', 5000);
}
async function importTranslation(){
  const info = await stringsInfo();
  if (!info) return;
  if (!info.localized) return fail(`${info.active} isn't localized: File › Plugin tools › Localization › Localize first.`);
  const body = document.createElement('div');
  body.innerHTML = `<label class="fld"><span>File</span><input type="file" class="tr-file" accept=".xml,.csv,.txt"></label>` +
    `<label class="fld"><span>Language</span>${langSelect('tr-dst', info.languages, info.have.find(l => l !== info.lang) || 'french')}</label>` +
    `<p class="note" title="Old files go to backups. A text the file leaves out keeps the ${esc(info.lang)} one.">Writes Strings\\${esc(info.active.replace(/\.es[mpl]$/i, ''))}_&lt;language&gt;.*</p>`;
  const got = await dialog({title: 'Import translation', body, width: 480, buttons: [['Cancel', null],
    ['Import', b => ({file: b.querySelector('.tr-file').files[0], lang: b.querySelector('.tr-dst').value}), true]],
    onOpen: back => back.querySelector('.tr-file').addEventListener('change', async e => {
      // (an xTranslator file names its language: picked for you)
      const f = e.target.files[0];
      const m = f && /<Dest>\s*([a-z]+)\s*<\/Dest>/i.exec((await f.slice(0, 2000).text()));
      const sel = back.querySelector('.tr-dst');
      if (m && [...sel.options].some(o => o.value === m[1].toLowerCase())) sel.value = m[1].toLowerCase();
    })});
  if (!got) return;
  if (!got.file) return fail('Pick the translation file.');
  const text = await got.file.text();
  const r = await busy('Importing ' + got.file.name, () => post('/api/strings/import', {text, lang: got.lang}));
  if (r.error) return fail(r.error);
  S.lastImport = r;
  toast(`${got.lang}: ${r.translated} texts from ${got.file.name}` + (r.untranslated ? `, ${r.untranslated} left as ${info.lang}` : '') +
    (r.unknown ? `, ${r.unknown} not in the plugin` : ''), 'ok', 6000);
}
{
  const file = MENUS.find(m => m[0] === 'File')[1];
  const at = file.findIndex(x => x.label === 'Show Data folder path');
  const none = () => !S.state || !S.state.active;
  file.splice(at, 0, {label: 'Localization', sub: () => [
    {label: 'Localize…', run: () => localizePlugin(false), off: none},
    {label: 'Delocalize…', run: () => localizePlugin(true), off: none},
    sep,
    {label: 'Export translation…', run: exportTranslation, off: none},
    {label: 'Import translation…', run: importTranslation, off: none},
  ]}, sep);
}
