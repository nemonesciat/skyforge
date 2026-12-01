// ---------- Check my mod (checkmod.py): what would be wrong in the plugin as Save would write it ----------
// On demand (File › Check my mod, right-click › Tools, F7) and before every Save: when it finds things that need
// fixing, Save asks first (Save anyway / Look first; Preferences › Check before Save turns the question off). Graded
// as the Health panel is (Needs fixing / Worth a look / Good to know); each row opens what it's about. Nothing is
// written: the server builds the plugin in memory the way Save does and reads it back.
const cmmBox = document.createElement('div');
cmmBox.className = 'hlt cmm';
panel('checkmod', 'Check my mod', 'check', cmmBox);
const CMM = {last: null, open: new Set(), skip: localStorage.getItem('skyforge-checkmod-skip') === '1'};
const CMM_SHOW = 6;             // (rows a finding shows before "Show all")

// (opened beside the Health panel, in the right dock, unless it was put somewhere else)
function cmmOpen(){
  const L = DOCK.layout;
  if (!['left', 'right'].some(x => L[x].panels.includes('checkmod')) && !L.float.checkmod){
    L.closed = L.closed.filter(x => x !== 'checkmod');
    L.right.panels.push('checkmod');
  }
  openPanel('checkmod');
}
function cmmPlugin(){ return S.state && (S.state.active || S.state.new_name); }
function cmmFixes(got){ return (got && got.findings || []).filter(x => x.level === 'fix'); }
function cmmCount(list){ return list.reduce((n, x) => n + (x.count || 1), 0); }

function cmmDraw(){
  const got = CMM.last;
  const f = got && got.findings;
  const what = got && got.plugin ? `<b>${esc(got.plugin)}</b>${got.saved ? ' as saved' : ' as Save would write it'} · ${(got.records || 0).toLocaleString()} records` : '';
  cmmBox.innerHTML = `<div class="hlt-top"><button data-act="check" title="F7">${icon('check')} Check my mod</button>` +
    (f ? `<button data-act="copy">${icon('copy')} Copy report</button>` : '') + `</div>` +
    (got && got.error ? `<div class="empty-note">${esc(got.error)}</div>` :
    !f ? `<div class="empty-note">What would be wrong in your plugin as Save would write it: links to forms that aren't loaded, scripts and their properties, editor IDs used twice, the light-plugin limit, new things nothing uses, doors with no way back, navmesh doors, quest aliases that can't fill, missing meshes and textures. Nothing is changed.</div>` :
    got.nothing ? `<div class="empty-note">No plugin to check: make one (File › New plugin) or open one (File › Data).</div>` :
    `<div class="cmm-what" title="${got.seconds ? 'Checked in ' + got.seconds + ' s' : ''}">${what}</div>` +
      HLT_LEVELS.map(([lv, title]) => {
        const items = f.filter(x => x.level === lv);
        if (!items.length) return lv === 'fix' ? `<div class="hlt-ok">${icon('check')} Nothing that needs fixing.</div>` : '';
        return `<div class="hlt-g ${lv}"><h4>${title} <em>${items.length}</em></h4>` + items.map(x => {
          const i = f.indexOf(x), all = CMM.open.has(i), rows = all ? x.rows : x.rows.slice(0, CMM_SHOW);
          return `<div class="hlt-i" data-i="${i}"><b>${esc(x.title)}</b>${x.count > 1 ? ` <em class="cmm-n">${x.count.toLocaleString()}</em>` : ''}<div>${esc(x.detail)}</div>` +
            (rows.length ? `<div class="cmm-rows">` + rows.map((r, k) =>
              `<div class="cmm-r" data-k="${k}" title="${esc(r.key)}: ${esc(r.text)}"><span class="cmm-l">${esc(r.label)}</span><span class="cmm-t">${esc(r.text)}</span></div>`).join('') + `</div>` : '') +
            (x.rows.length > rows.length ? `<a class="cmm-more" data-more="${i}">Show all ${x.rows.length.toLocaleString()}</a>` : '') +
            (x.count > x.rows.length && (all || x.rows.length <= CMM_SHOW) ? `<em class="cmm-rest">and ${(x.count - x.rows.length).toLocaleString()} more</em>` : '') + `</div>`;
        }).join('') + `</div>`;
      }).join(''));
  const c = cmmBox.querySelector('[data-act=check]');
  c.onclick = () => pressing(c, () => checkMod());
  const cp = cmmBox.querySelector('[data-act=copy]');
  if (cp) cp.onclick = () => copyText((got.plugin ? 'Check my mod: ' + got.plugin + '\n\n' : '') + HLT_LEVELS.map(([lv, title]) => {
    const items = f.filter(x => x.level === lv);
    return items.length ? title + '\n' + items.map(x => `- ${x.title} (${x.count}): ${x.detail}` +
      x.rows.map(r => `\n    ${r.label}: ${r.text}`).join('')).join('\n') : '';
  }).filter(Boolean).join('\n\n'), 'the report');
  for (const a of cmmBox.querySelectorAll('[data-more]')) a.onclick = () => { CMM.open.add(+a.dataset.more); cmmDraw(); };
  for (const el of cmmBox.querySelectorAll('.cmm-r')) el.onclick = () => {
    const x = f[+el.closest('[data-i]').dataset.i];
    cmmGo(x.rows[+el.dataset.k].go);
  };
}

// a row clicked: its record, the thing in its place (selected and looked at), or the place
async function cmmGo(go){
  if (!go) return;
  // (the record shown; its tab brought forward only when that hides no list being worked down: frame.js)
  if (go.kind === 'record'){ if (!sideOf('record')) openPanel('record'); return showRecord(go.key); }
  if (go.kind === 'place') return openCellView(go.key);
  if (go.kind === 'thing'){
    if (go.cell && S.openCell !== go.cell && !(typeof OUT !== 'undefined' && OUT.world && W.byKey.has(go.key))) await openCellView(go.cell);
    if (W.byKey.has(go.key)){ select([go.key]); focusSel(); }
    else { if (!sideOf('record')) openPanel('record'); showRecord(go.key); }
  }
}

async function cmmRun(what){
  let got;
  try { got = await busy(what, () => get('/api/checkmod')); }
  catch (e) { got = {error: e.message}; }
  CMM.last = got;
  CMM.open.clear();
  cmmDraw();
  return got;
}

async function checkMod(){
  if (!S.state || !S.state.forms) return toast('Wait until the game has loaded');
  cmmOpen();
  const got = await cmmRun('Checking ' + (cmmPlugin() || 'your plugin'));
  if (got.error) return fail(got.error);
  if (got.nothing) return toast('No plugin to check yet');
  const n = cmmCount(cmmFixes(got));
  toast(n ? `Check my mod found ${n.toLocaleString()} thing${n === 1 ? '' : 's'} to fix` : 'Nothing needs fixing', n ? 'err' : 'ok');
}

// before Save (and Save As): checked first; things to fix are said, with Save anyway / Look first. Auto-save, and a
// Save from inside this question, go straight on.
async function cmmBeforeSave(){
  if (CMM.skip || CMM.saving || (typeof AS !== 'undefined' && AS.busy)) return true;
  if (!(S.edits && S.edits.dirty) && !(S.state && S.state.new_name)) return true;
  const got = await cmmRun('Checking ' + (cmmPlugin() || 'your plugin') + ' before Save');
  if (got.error){ toast(got.error + ' Saving anyway.', 'warn', 6000); return true; }
  const fix = cmmFixes(got);
  if (!fix.length) return true;
  const n = cmmCount(fix);
  const go = await dialog({title: 'Check my mod', width: 480, body:
    `<p>Check my mod found <b>${n.toLocaleString()} thing${n === 1 ? '' : 's'} to fix</b> in ${esc(got.plugin || 'your plugin')}:</p>` +
    `<ul class="cmm-list">${fix.slice(0, 5).map(x => `<li>${esc(x.title)}${x.count > 1 ? ' <em>' + x.count.toLocaleString() + '</em>' : ''}</li>`).join('')}${fix.length > 5 ? '<li>…</li>' : ''}</ul>` +
    `<p class="note">Each is listed in the Check my mod panel with a way to it. Preferences › Check before Save turns this question off.</p>`,
    buttons: [['Save anyway', 'save'], ['Look first', 'look', true]]});
  if (go === 'save') return true;
  cmmOpen();
  return false;
}

{
  const _save = save, _saveAs = saveAs;
  save = async (...a) => { if (!(await cmmBeforeSave())) return; CMM.saving = true; try { return await _save(...a); } finally { CMM.saving = false; } };
  saveAs = async (...a) => { if (!(await cmmBeforeSave())) return; CMM.saving = true; try { return await _saveAs(...a); } finally { CMM.saving = false; } };
  const file = MENUS.find(m => m[0] === 'File')[1];
  // (the menu's Save and Save As went to the first save(), before anything wrapped it: now to whatever save is)
  for (const it of file){
    if (it.label === 'Save') it.run = () => save();
    if (it.label === 'Save As…') it.run = () => saveAs();
  }
  file.splice(file.findIndex(x => x.label === 'Save'), 0,
    {label: 'Check my mod', key: 'F7', run: () => checkMod(), off: () => !S.state || !S.state.forms});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Check my mod', icon: 'check', group: 'Tools', key: 'F7', run: () => checkMod()});
    return E;
  };
  addEventListener('keydown', e => {
    if (e.key !== 'F7' || e.ctrlKey || e.altKey || e.metaKey || typing(e) || document.querySelector('.dlg-back')) return;
    e.preventDefault();
    checkMod().catch(fail);
  });
  // Preferences › Check before Save
  PREF_ROWS.push({
    html: () => `<span class="lab">Check before Save</span><label title="Check my mod runs before each Save; when it finds things that need fixing, Save asks first"><input type="checkbox" id="pf-cmm" ${CMM.skip ? '' : 'checked'}> Ask when Check my mod finds things to fix</label>`,
    wire: box => { box.querySelector('#pf-cmm').onchange = e => { CMM.skip = !e.target.checked; localStorage.setItem('skyforge-checkmod-skip', CMM.skip ? '1' : '0'); }; },
  });
  // (the load order's editor IDs gathered in the background after each load, so the first check is quick)
  const _after = afterLoad;
  afterLoad = async (...a) => { const r = await _after(...a); CMM.last = null; cmmDraw(); get('/api/checkmod/warm').catch(() => {}); return r; };
  cmmDraw();
}
