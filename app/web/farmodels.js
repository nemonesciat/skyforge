// Make far versions (farserve.py, farmodel.py; 10 Dec 2026, the owner on Black Marsh's rocks: far versions should
// "match the general features of their close counterparts so their version switching doesn't jump out"): a static's
// distant models made from its own model, its outline, ledges, texture and shading kept. On the Distant models card
// (under level 4) with a detail picker, and on the Object Window's right-click for the marked statics. One Undo each;
// Save writes the files beside the plugin; World › Generate LOD then draws them.
const FAR_DETAIL = [['light', 'Light'], ['normal', 'Normal'], ['high', 'High']];

async function farMake(keys, detail){
  keys = [].concat(keys);
  if (!(await numpyAsk('Far versions are worked out with numpy, a free maths library'))) return;
  let done = 0, last = null;
  for (const k of keys){
    const d = await busy('Making far versions (' + (done + 1) + ' of ' + keys.length + ')', () => post('/api/model/far', {key: k, detail}));
    if (d.error){ toast(d.error, 'err'); break; }
    done++; last = d;
  }
  if (!done) return;
  if (typeof showEdits === 'function') showEdits(last.edits);
  const t = last.made.map(m => m.triangles).join(' / ');
  toast(done === 1 ? 'Far versions made: ' + t + ' triangles at levels 4 / 8 / 16. World › Generate LOD draws them.'
                   : done + ' statics got far versions. World › Generate LOD draws them.');
  if (keys.length === 1 && typeof showRecord === 'function') showRecord(keys[0]);
}

(function(){
  const _model = RP_KINDS.model;
  RP_KINDS.model = (el, f, r, send1) => {
    _model(el, f, r, send1);
    if (!r || r.type !== 'STAT' || f.path !== 'MNAM.4') return;
    const row = document.createElement('div');
    row.className = 'md-row';
    const pick = localStorage.getItem('skyforge-fardetail') || 'normal';
    row.innerHTML = `<button class="md-b" title="Make all three far versions from this static's own model: its outline, ledges, texture and shading kept, so the switch from near to far doesn't show">${icon('layers')}Make from the model</button>` +
      `<select class="md-sel" title="How much shape the far versions keep: High looks most like the model up close, Light draws fastest">` +
      FAR_DETAIL.map(([v, l]) => `<option value="${v}"${v === pick ? ' selected' : ''}>${l}</option>`).join('') + `</select>`;
    const btn = row.querySelector('button'), sel = row.querySelector('select');
    sel.onchange = () => localStorage.setItem('skyforge-fardetail', sel.value);
    btn.onclick = () => pressing(btn, () => farMake(r.key, sel.value));
    el.appendChild(row);
  };
  if (typeof recordEntries === 'function'){
    const _rec = recordEntries;
    recordEntries = function(key, edid){
      const out = _rec(key, edid);
      out.push({label: 'Make far versions', icon: 'layers', run: () => {
        const on = $('obj-list') ? [...$('obj-list').querySelectorAll('tr.row.on')].map(tr => tr.dataset.key) : [];
        return farMake(on.includes(key) ? on : [key], localStorage.getItem('skyforge-fardetail') || 'normal');
      }});
      return out;
    };
  }
})();

// World › Far versions for my models… (farserve.far_missing; 11 Dec 2026, Black Marsh: temples had no far versions and
// vanished at a distance; cliff entrances copied from a Nordic platform showed far off as one): the plugin's own
// statics big enough to be seen from afar with none of their own, or another model's; tick, Make: one Undo each.
async function farMissing(){
  const d = await busy('Finding your statics with no far versions of their own', () => get('/api/model/far/missing')).catch(e => ({error: String(e.message || e)}));
  if (!d || d.error) return fail((d && d.error) || 'Couldn\'t list them');
  if (!d.rows.length) return toast('Every static of your plugin big enough to be seen from afar has far versions of its own', 'ok');
  const box = document.createElement('div');
  const pick = localStorage.getItem('skyforge-fardetail') || 'normal';
  box.innerHTML = `<p class="note">${d.rows.length} of your statics: <b>none</b> = no far versions (they vanish at a distance), <b>borrowed</b> = another model's (they show far off as that). Make builds them from each one's own model; World › Generate LOD then draws them.</p>` +
    `<div class="fmm-top"><label><input type="checkbox" class="fmm-all" checked> All</label><span class="sp"></span><select class="md-sel fmm-d">${FAR_DETAIL.map(([v, l]) => `<option value="${v}"${v === pick ? ' selected' : ''}>${l}</option>`).join('')}</select></div>` +
    `<div class="fmm">${d.rows.map((r, i) => `<label class="fmm-r" title="${esc(r.model)}${r.far ? ' · far now: ' + esc(r.far) : ''}"><input type="checkbox" data-i="${i}" checked><span>${esc(r.edid)}</span><em>${r.why}</em><small>${r.size ? r.size.toLocaleString() : '?'}</small></label>`).join('')}</div>`;
  box.querySelector('.fmm-all').onchange = e => { for (const c of box.querySelectorAll('.fmm input')) c.checked = e.target.checked; };
  const ok = await dialog({title: 'Far versions for my models', body: box, width: 560, buttons: [['Cancel', null], ['Make', true, true]]});
  if (!ok) return;
  const keys = [...box.querySelectorAll('.fmm input:checked')].map(c => d.rows[+c.dataset.i].key);
  const detail = box.querySelector('.fmm-d').value;
  localStorage.setItem('skyforge-fardetail', detail);
  if (keys.length) await farMake(keys, detail);
}
{
  const css = document.createElement('style');
  css.textContent = `.fmm{max-height:46vh;overflow:auto;display:flex;flex-direction:column;gap:1px;margin-top:6px}
  .fmm-r{display:grid;grid-template-columns:18px 1fr 70px 60px;gap:6px;align-items:center;padding:3px 4px;border-radius:4px}
  .fmm-r:hover{background:var(--hover)}.fmm-r span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .fmm-r em{color:var(--muted);font-style:normal}.fmm-r small{text-align:right;color:var(--muted)}
  .fmm-top{display:flex;align-items:center;gap:8px}.fmm-top .sp{flex:1}`;
  document.head.appendChild(css);
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Far versions for my models…', run: farMissing});
}
