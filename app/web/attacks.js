// The Creation Kit's Attack Data (CK parity, 4 Dec 2026; schema kind 'attacks' at path ATKD, on races and characters):
// the attacks in a list by their animation event, the chosen one's numbers, flags, spell and attack type beside it.
// Add (a new attack from an event name), Copy (the chosen one under another event), × takes one away. Each change is one
// Undo. The chosen row is remembered on the record's panel state (r._atk) so a redraw keeps it.
RP_KINDS.attacks = (el, f, r, send1) => {
  const rows = f.value || [];
  // (what's sent becomes the shown list at once: two changes before the panel redraws would otherwise each start from
  // the list as first drawn, and the second would put the first back)
  const put = (v, label) => { rows.splice(0, rows.length, ...JSON.parse(JSON.stringify(v))); send1({ATKD: v}, label); };
  const clone = () => JSON.parse(JSON.stringify(rows));
  const nm = k => k ? (Array.isArray(k) ? (k[1] || k[0]) : String(k)) : 'none';
  let at = Math.min(r._atk || 0, Math.max(0, rows.length - 1));
  const draw = () => {
    const a = rows[at];
    const parts = f.parts.filter(p => p[2] !== 'flags' && p[2] !== 'fid');
    el.innerHTML = `<div class="atk">` +
      `<div class="atk-list">${rows.length ? rows.map((x, j) => `<div class="atk-row${j === at ? ' on' : ''}" data-j="${j}" title="${esc(x.event || '(no event)')}">` +
        `<span>${esc(x.event || '(no event)')}</span>${x.flags & 4 ? '<em title="Power attack">P</em>' : ''}${x.flags & 2 ? '<em title="Bash attack">B</em>' : ''}</div>`).join('')
        : '<div class="empty-note">No attacks of its own</div>'}</div>` +
      `<div class="atk-one">${a ? `<label class="atk-ev" title="The animation event that starts this attack (attackStart, attackPowerStartForward, bashStart…)">Event <input data-a="event" value="${esc(a.event || '')}"></label>` +
        `<div class="atk-nums">${parts.map(([k, lab]) => `<label>${esc(lab)} <input type="number" step="any" data-a="${k}" value="${a[k]}"></label>`).join('')}</div>` +
        `<div class="atk-flags">${f.flags.map(([b, l]) => `<label><input type="checkbox" data-bit="${b}" ${a.flags & b ? 'checked' : ''}>${esc(l)}</label>`).join('')}</div>` +
        `<div class="atk-picks"><span>Spell</span><button data-p="spell" title="A spell cast with this attack">${esc(nm(a.spell))}</button>` +
        `<span>Attack type</span><button data-p="type" title="The attack's keyword (AttackTypeKeyword…), read by perks and conditions">${esc(nm(a.type))}</button></div>`
        : ''}` +
      `<div class="atk-bar"><button data-d="add" title="A new attack: its animation event asked first">${icon('plus')}Add</button>` +
        `${a ? `<button data-d="copy" title="Copy this attack under another event">${icon('dup')}Copy</button><button class="ib" data-d="out" title="Take this attack away">${icon('x')}</button>` : ''}</div></div></div>`;
    const shown = el.querySelector('.atk-row.on'), list = el.querySelector('.atk-list');
    if (shown && list && (shown.offsetTop < list.scrollTop || shown.offsetTop + shown.offsetHeight > list.scrollTop + list.clientHeight))
      list.scrollTop = shown.offsetTop - list.clientHeight / 2;
    for (const row of el.querySelectorAll('.atk-row')) row.onclick = () => { at = r._atk = +row.dataset.j; draw(); };
    const lab = () => 'Attack ' + ((rows[at] && rows[at].event) || (at + 1));
    for (const i of el.querySelectorAll('[data-a]')) i.onchange = () => {
      const v = clone();
      v[at][i.dataset.a] = i.dataset.a === 'event' ? i.value.trim() : (parseFloat(i.value) || 0);
      put(v, lab());
    };
    for (const c of el.querySelectorAll('[data-bit]')) c.onchange = () => {
      const v = clone(), b = +c.dataset.bit;
      v[at].flags = c.checked ? v[at].flags | b : v[at].flags & ~b;
      put(v, lab());
    };
    for (const b of el.querySelectorAll('[data-p]')) b.onclick = async e => {
      const k = await pickRecord(b, b.dataset.p === 'spell' ? ['SPEL'] : ['KYWD'], b.dataset.p === 'spell' ? 'Spell' : 'Attack type');
      if (!k) return;
      const v = clone(); v[at][b.dataset.p] = k; put(v, lab());
    };
    const ask = async (title, def) => {
      const ev = await askText(title, 'Animation event', def || 'attackStart');
      return ev ? String(ev).trim() : '';
    };
    const on = (sel, fn) => { const e = el.querySelector(sel); if (e) e.onclick = fn; };
    on('[data-d=add]', async () => {
      const ev = await ask('New attack'); if (!ev) return;
      const v = clone();
      v.push({event: ev, damage: 1, chance: 1, spell: '', flags: 0, angle: 35, strike: 35, stagger: 0, type: '', knock: 0, recover: 0, stamina: 1});
      r._atk = v.length - 1; put(v, 'Attack ' + ev);
    });
    on('[data-d=copy]', async () => {
      const ev = await ask('Copy this attack as', rows[at].event); if (!ev) return;
      const v = clone(), c = Object.assign({}, v[at], {event: ev}); delete c._n;
      v.splice(at + 1, 0, c); r._atk = at + 1; put(v, 'Attack ' + ev);
    });
    on('[data-d=out]', () => { const v = clone(); const ev = v[at].event; v.splice(at, 1); r._atk = Math.max(0, at - 1); put(v, 'Attack ' + (ev || at + 1) + ' taken away'); });
  };
  draw();
};
{
  const css = document.createElement('style');
  css.textContent = `.atk{display:grid;grid-template-columns:minmax(120px,40%) 1fr;gap:8px;align-items:start}
  .atk-list{position:relative;max-height:260px;overflow:auto;border:1px solid var(--line);border-radius:6px}
  .atk-row{display:flex;gap:4px;align-items:center;padding:3px 6px;cursor:pointer;white-space:nowrap}
  .atk-row span{overflow:hidden;text-overflow:ellipsis;flex:1}.atk-row em{font-style:normal;font-size:10.5px;opacity:.75;border:1px solid var(--line);border-radius:3px;padding:0 3px}
  .atk-row:hover{background:var(--hover,rgba(255,255,255,.05))}.atk-row.on{background:var(--accent-dim)}
  .atk-one{display:flex;flex-direction:column;gap:6px;min-width:0}.atk-ev{display:flex;gap:6px;align-items:center}.atk-ev input{flex:1;min-width:0}
  .atk-nums{display:grid;grid-template-columns:1fr 1fr;gap:4px 8px}.atk-nums label{display:flex;justify-content:space-between;gap:4px;align-items:center;white-space:nowrap}
  .atk-nums input{width:64px}.atk-flags{display:flex;flex-wrap:wrap;gap:2px 10px}.atk-flags label{display:flex;gap:4px;align-items:center;white-space:nowrap}
  .atk-picks{display:grid;grid-template-columns:auto 1fr;gap:4px 8px;align-items:center}.atk-picks button{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:left}
  .atk-bar{grid-column:1/-1;display:flex;gap:6px}.atk-bar .ib{margin-left:auto}`;
  document.head.appendChild(css);
}
