// ---------- File › Plugin details, File › Get ready to share (release.py) ----------
// Plugin details: the author and description written into the plugin's header at Save (as the CK's File › Data).
// Get ready to share: what the plugin holds, then Pack it: a zip laid out for mod managers (the plugin, its SEQ,
// voice files and scripts), a readme and Nexus text, in Skyforge's releases folder; nothing goes into Data.
async function pluginDetails(){
  let cur = {author: '', description: ''};
  if (S.state && S.state.active){
    const r = await get('/api/release').catch(() => null);
    if (r && !r.error) cur = r.header || {author: r.author, description: r.description};
  }
  const body = document.createElement('div');
  body.innerHTML = `<label class="fld"><span>Author</span><input class="pd-a" value="${esc(cur.author || '')}" placeholder="Your name"></label>` +
    `<label class="fld"><span>Description</span><textarea class="pd-d" rows="4" placeholder="What it does, in a sentence or two">${esc(cur.description || '')}</textarea></label>` +
    `<p class="note">Written into the plugin's header at Save: mod managers and xEdit show them.</p>`;
  const got = await dialog({title: 'Plugin details', body, width: 460, buttons: [['Cancel', null],
    ['Keep', b => ({author: b.querySelector('.pd-a').value.trim(), description: b.querySelector('.pd-d').value.trim()}), true]]});
  if (!got) return;
  const r = await post('/api/plugin/details', got);
  if (r.error) return fail(r.error);
  showEdits(r.edits);
  toast('Kept: Save writes them into the plugin', 'ok');
}

async function readyToShare(){
  if (!S.state || !S.state.active) return fail('Save your work into a plugin first (File › Save).');
  const info = await get('/api/release');
  if (info.error) return fail(info.error);
  // (kinds in words: what the Object Window calls them, plain names for the ones it doesn't list; the code in a tooltip)
  const PLAIN = {REFR: 'Placed things', ACHR: 'Placed people', CELL: 'Cells', LAND: 'Ground', NAVM: 'Navmeshes', WRLD: 'Worldspaces',
    INFO: 'Responses', DIAL: 'Topics', NPC_: 'Actors', QUST: 'Quests', CONT: 'Containers', SCEN: 'Scenes', PACK: 'AI packages', DLBR: 'Branches'};
  const kind = t => PLAIN[t] || (typeof otLabel === 'function' ? otLabel(t).name : t);
  const words = o => Object.entries(o).sort((a, b) => b[1] - a[1]).map(([t, n]) => `<span title="${esc(t)}">${esc(kind(t))} ${n}</span>`).join(' · ') || 'none';
  const body = document.createElement('div');
  body.className = 'rel';
  body.innerHTML = `<div class="kv"><span>Plugin</span><span><b>${esc(info.name)}</b>${info.light ? ' · light (ESL)' : ''} · header ${info.version}</span>` +
    `<span>Author</span><span>${esc(info.author || '—')}</span><span>Description</span><span>${esc(info.description || '—')}</span>` +
    `<span>Needs</span><span>${info.masters.map(esc).join(', ')}</span>` +
    `<span>Adds</span><span>${words(info.new)}</span><span>Changes</span><span>${words(info.changed)}</span>` +
    `<span>Scripts</span><span>${info.scripts.length ? info.scripts.map(esc).join(', ') : 'none'}</span></div>` +
    (S.edits && S.edits.dirty ? `<p class="note">${icon('warn')} There are unsaved changes: Save first, so the pack has them.</p>` : '') +
    (!info.author ? `<p class="note">${icon('info')} No author yet: File › Plugin details.</p>` : '') +
    `<label class="fld"><span>Version</span><input class="rel-v" value="1.0" style="width:90px"></label>` +
    `<label class="fld"><span>Archive</span><span><input type="checkbox" class="rel-a" checked> Scripts, voices, meshes and textures in ${esc(info.name.replace(/\.es[plm]$/i, ''))}.bsa</span></label>` +
    (info.voices ? `<label class="fld"><span>Voices</span><select class="rel-vo" title="${info.fuz ? 'As the game ships its own: sound and lips in one .fuz (the Creation Kit\'s xWMAEncode). Data keeps its .wav files' : 'A .fuz needs the Creation Kit\'s xWMAEncode (Tools\\Audio)'}">` +
      `<option value="wav">.wav + .lip</option><option value="fuz"${info.fuz ? '' : ' disabled'}>.fuz</option></select></label>` : '') +
    `<p class="note">Pack it makes a zip for mod managers (the plugin, its SEQ, voice files and your scripts), a readme and text for the Nexus page, in Skyforge's releases folder.</p>`;
  const got = await dialog({title: 'Get ready to share', body, width: 520, buttons: [['Close', null],
    ['Plugin details…', 'details'], ['Pack it', b => ({version: b.querySelector('.rel-v').value.trim() || '1.0', archive: b.querySelector('.rel-a').checked,
    voices: b.querySelector('.rel-vo') ? b.querySelector('.rel-vo').value : 'wav'}), true]]});
  if (got === 'details') return pluginDetails();
  if (!got) return;
  const r = await busy('Packing ' + info.name, () => post('/api/release/pack', got));
  if (r.error) return fail(r.error);
  await dialog({title: 'Packed', width: 520, body: `<p>${r.files.length} file${r.files.length === 1 ? '' : 's'} in <span class="mono">${esc(r.zip)}</span></p>` +
    `<ul class="rel-files">${r.files.map(f => `<li class="mono">${esc(f)}</li>`).join('')}</ul>` +
    (r.archived && r.archived.length ? `<p class="note">${icon('cube')} In the archive: ${r.archived.length} file${r.archived.length === 1 ? '' : 's'}${r.archive && !r.archive.compressed ? ' (not compressed: the lz4 package is missing)' : ''}.</p>` : '') +
    (r.fuz ? `<p class="note">${icon('play')} Voices as .fuz: ${r.fuz}.</p>` : '') +
    (r.voice_note ? `<p class="note">${icon('info')} ${esc(r.voice_note)}</p>` : '') +
    (r.missing_scripts.length ? `<p class="note">${icon('info')} Not packed (the game's own, or not compiled here): ${r.missing_scripts.map(esc).join(', ')}</p>` : '') +
    `<p class="note">readme.txt and nexus.txt (paste it into the Nexus description) are beside it.</p>`,
    buttons: [['Copy the folder\'s path', () => copyText(r.folder, 'the folder')], ['OK', true, true]]});
}
{
  const file = MENUS.find(m => m[0] === 'File')[1];
  const at = file.findIndex(x => x.label === 'Show Data folder path');
  file.splice(at, 0, {label: 'Plugin details…', run: pluginDetails}, {label: 'Get ready to share…', run: readyToShare, off: () => !S.state || !S.state.active}, sep);
}
