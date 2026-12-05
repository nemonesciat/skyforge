// ---------- one quest's dialogue for voice actors (the Creation Kit's quest window: Export Quest Dialogue and Calculate
// Voice Assets; CK parity, 4 Dec 2026). The quest shown in the Record panel, the one right-clicked in the Object Window,
// or one asked for. Export = the Dialogue library's export narrowed to the quest (textserve.export_dialogue: a row a
// line and voice type, with its file name); voice assets = its topics, responses and lines (ckreports.voice_totals). ----------
async function qdQuest(key){
  if (key) return key;
  const shown = S.recordShown;
  if (shown){
    const t = ($('rec-body').querySelector('.rc-head .badge') || {}).textContent;
    if (t === 'QUST') return shown;
  }
  return pickRecord(document.querySelector('.mb') || document.body, ['QUST'], 'Which quest');
}
async function questExportDialogue(key){
  key = await qdQuest(key); if (!key) return;
  // (the load order's text is read in the background after a load: waited for, a few seconds at most)
  const res = await busy('Gathering the quest\'s lines', async () => {
    let r;
    for (let i = 0; i < 20; i++){
      r = await fetch('/api/findtext/export?' + new URLSearchParams({q: '', quest: key}));
      if (r.ok) return r;
      const j = await r.clone().json().catch(() => null);
      if (!(j && /Still reading/.test(j.error || ''))) return r;
      await new Promise(ok => setTimeout(ok, 1500));
    }
    return r;
  });
  if (!res.ok){ const j = await res.json().catch(() => null); return fail((j && j.error) || 'It couldn\'t be exported'); }
  const name = res.headers.get('X-File-Name') || 'Dialogue.txt';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await res.blob()); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  toast('Saved ' + name + ' (your browser\'s downloads): a line a row for each voice type, with its file name', 'ok', 6000);
}
async function questVoiceAssets(key){
  key = await qdQuest(key); if (!key) return;
  const d = await busy('Counting the quest\'s voice lines', () => get('/api/ck/voicetotals?scope=all')).catch(e => ({error: e.message}));
  if (d.error) return fail(d.error);
  const r = d.rows.find(x => x.key === key);
  const body = r ? `<p><b>${esc(r.name || r.quest)}</b> <span class="mono">${esc(r.quest)}</span></p>` +
      `<p>${r.topics.toLocaleString()} topic${r.topics === 1 ? '' : 's'} · ${r.infos.toLocaleString()} response${r.infos === 1 ? '' : 's'} · ` +
      `<b>${r.lines.toLocaleString()} line${r.lines === 1 ? '' : 's'}</b>${r.silent ? ` (${r.silent} without text)` : ''}</p>` +
      `<p class="note">Each line is one voice file for every voice type that can say it. Export quest dialogue lists them with their file names.</p>`
    : '<p>This quest has no dialogue of its own.</p>';
  const go = await dialog({title: 'Quest voice assets', width: 460, body, buttons: [['Close', null], ...(r ? [['Export quest dialogue…', true, true]] : [])]});
  if (go) questExportDialogue(key);
}
(() => {
  // (any menu: menus.js, loaded last, makes the Character menu and moves these into it by label. Asking for
  // 'Character' here found none, so both entries were never in the menus: the 1.0 walk, 5 Dec 2026)
  const ch = (MENUS.find(m => m[0] === 'Character') || MENUS.find(m => m[0] === 'World') || MENUS[0])[1];
  if (ch) ch.push({label: 'Export quest dialogue…', run: () => questExportDialogue().catch(fail)},
    {label: 'Quest voice assets…', run: () => questVoiceAssets().catch(fail)});
  const before = recordEntries;
  recordEntries = function(key, edid){
    const out = before(key, edid);
    if (S.kind === 'QUST') out.push({label: 'Export quest dialogue…', icon: 'copy', group: 'Quest', run: () => questExportDialogue(key).catch(fail)},
      {label: 'Quest voice assets…', icon: 'play', group: 'Quest', run: () => questVoiceAssets(key).catch(fail)});
    return out;
  };
})();
