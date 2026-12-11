// Make far versions (farserve.py, farmodel.py; 10 Dec 2026, the owner on Black Marsh's rocks: far versions should
// "match the general features of their close counterparts so their version switching doesn't jump out"): a static's
// distant models made from its own model, its outline, ledges, texture and shading kept. On the Distant models card
// (under level 4) with a detail picker, and on the Object Window's right-click for the marked statics. One Undo each;
// Save writes the files beside the plugin; World › Generate LOD then draws them.
const FAR_DETAIL = [['light', 'Light'], ['normal', 'Normal'], ['high', 'High']];

async function farMake(keys, detail){
  keys = [].concat(keys);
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
