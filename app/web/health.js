// ---------- the Health panel (health.py): what's wrong with the load order, read only ----------
// After MWWS's Health check and xEdit / LOOT's reports: Needs fixing (the game crashes or misbehaves), Worth a look,
// Good to know. Each finding names its plugin; its records open with a click. Copy report puts it all as text.
const hBox = document.createElement('div');
hBox.className = 'hlt';
panel('health', 'Health', 'warn', hBox);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('health')) && !DOCK.layout.float.health &&
    !DOCK.layout.closed.includes('health')) DOCK.layout.right.panels.push('health');
const HLT = {last: null};
const HLT_LEVELS = [['fix', 'Needs fixing'], ['look', 'Worth a look'], ['info', 'Good to know']];
function hltDraw(){
  const f = HLT.last;
  hBox.innerHTML = `<div class="hlt-top"><button data-act="check">${icon('warn')} Check the load order</button>` +
    (f ? `<button data-act="copy">${icon('copy')} Copy report</button>` : '') + `</div>` +
    (!f ? `<div class="empty-note">Masters missing or out of order, light plugins out of range, records identical to their master, things deleted outright, slots: checked over every loaded plugin. Nothing is changed.</div>` :
      HLT_LEVELS.map(([lv, title]) => {
        const items = f.filter(x => x.level === lv);
        if (!items.length) return lv === 'fix' ? `<div class="hlt-ok">${icon('check')} Nothing that needs fixing.</div>` : '';
        return `<div class="hlt-g ${lv}"><h4>${title} <em>${items.length}</em></h4>` + items.map(x =>
          `<div class="hlt-i"><b>${esc(x.title)}</b>${x.plugin ? ` <span class="mono">${esc(x.plugin)}</span>` : ''}<div>${esc(x.detail)}</div>` +
          (x.keys.length ? `<div class="hlt-k">${x.keys.map(k => `<a data-go="${esc(k)}">${esc(k.split(':')[1] || k)}</a>`).join(' ')}` +
            (x.count > x.keys.length ? ` <em>and ${x.count - x.keys.length} more</em>` : '') + `</div>` : '') + `</div>`).join('') + `</div>`;
      }).join(''));
  for (const a of hBox.querySelectorAll('[data-go]')) a.onclick = () => { openPanel('record'); showRecord(a.dataset.go); };
  const c = hBox.querySelector('[data-act=check]');
  c.onclick = () => pressing(c, async () => {
    const got = await busy('Checking the load order', () => get('/api/health'));
    if (got.error) return fail(got.error);
    HLT.last = got.findings;
    hltDraw();
    const n = got.findings.filter(x => x.level === 'fix').length;
    toast(n ? n + ' thing' + (n > 1 ? 's' : '') + ' need fixing' : 'Nothing needs fixing', n ? 'err' : 'ok');
  });
  const cp = hBox.querySelector('[data-act=copy]');
  if (cp) cp.onclick = () => copyText(HLT_LEVELS.map(([lv, title]) => {
    const items = f.filter(x => x.level === lv);
    return items.length ? title + '\n' + items.map(x => `- ${x.title}${x.plugin ? ' (' + x.plugin + ')' : ''}: ${x.detail}`).join('\n') : '';
  }).filter(Boolean).join('\n\n'), 'the report');
}
hltDraw();
{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.splice(4, 0, {label: 'Health check', run: () => { openPanel('health'); }});
  dockPlace();
}
