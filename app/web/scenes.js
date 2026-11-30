// ---------- scenes in the Record panel (schema.py's SCEN 'scene'): actors, phases with what happens in each (lines,
// packages, timers), conditions. Each change is one Undo, sent as the whole scene; what a row doesn't show (old
// script data, editor widths) stays as it was on the server. Script fragments: the scene's Begin / End and each phase's
// start / end (the CK's SF_ script, packages.js fragBox); a phase's go with it when phases are taken out (each row's _at
// says where it stood: the server renumbers them in the same Undo). Skyrim's scene actions have no fragments.
RP_KINDS.scene = (el, f, r, send, draw) => {
  r._scopen = r._scopen || new Set();
  const sc = f.value, aliases = f.aliases || [];
  const save = (v, label) => send({[f.path]: v}, label);
  const aname = id => { const a = aliases.find(x => x[0] === id); return a ? (a[1] || '#' + id) : (id < 0 ? 'nobody' : '#' + id); };
  const aliasSel = (sel, at, none) => `<select ${at}>${none ? `<option value="-1" ${sel < 0 ? 'selected' : ''}>${esc(none)}</option>` : ''}` +
    sc.actors.map(a => `<option value="${a.alias}" ${a.alias === sel ? 'selected' : ''}>${esc(aname(a.alias))}</option>`).join('') +
    (sel >= 0 && !sc.actors.some(a => a.alias === sel) ? `<option selected value="${sel}">${esc(aname(sel))}</option>` : '') + '</select>';
  const phaseSel = (sel, at) => `<select ${at}>${sc.phases.map((ph, k) => `<option value="${k}" ${k === sel ? 'selected' : ''}>${k + 1}${ph.name ? ' ' + esc(ph.name) : ''}</option>`).join('')}</select>`;
  const KIND = {0: 'says', 1: 'does', 2: 'waits'};
  const fr = f.frags || {begin: false, end: false, phases: sc.phases.map(() => [])};
  const what = a => {
    if (a.type === 0) return a.topic ? `<a data-go="${esc(a.topic[0])}" title="${esc(a.topic[1] || a.topic[0])}">${esc(a.says || a.topic[1] || a.topic[0])}</a>` : '<em>no topic</em>';
    if (a.type === 1) return a.packages.map(p => `<a data-go="${esc(p[0])}">${esc(p[1] || p[0])}</a>`).join(', ') || '<em>no package</em>';
    return `<input type="number" step="0.5" min="0" data-af="seconds" value="${+(+a.seconds).toFixed(2)}" title="Seconds"> s`;
  };
  const actionHtml = (a, ai) => {
    const open = r._scopen.has('a' + ai);
    return `<div class="qs-l sce-a" data-ai="${ai}"><div class="qs-h">` +
      (a.type === 2 ? '' : aliasSel(a.actor, 'data-af="actor"')) + `<em class="sce-k">${KIND[a.type] || '#' + a.type}</em>` +
      (a.type === 2 ? `<span class="sce-w">${what(a)}</span>` : '<span class="sce-sp"></span>') +
      `<button class="ib" data-act="opena" title="${open ? 'Fewer details' : 'More: name, phases, mood, flags'}">${icon(open ? 'down' : 'chev')}</button>` +
      `<button class="ib" data-act="rma" title="Take it out">${icon('x')}</button></div>` +
      (a.type === 2 ? '' : `<div class="sce-say">${what(a)}</div>`) +
      (open ? `<div class="rp-cl"><label><em>Name</em><input data-af="name" value="${esc(a.name)}" size="12"></label>` +
        `<label><em>from phase</em>${phaseSel(a.start, 'data-af="start"')}</label><label><em>to</em>${phaseSel(a.end, 'data-af="end"')}</label></div>` +
        (a.type === 0 ? `<div class="rp-cl"><button class="rp-add" data-act="topic">${icon('search')} Topic</button>` +
          `<label><em>Mood</em><select data-af="emotion">${f.emotions.map((m, k) => `<option value="${k}" ${k === a.emotion ? 'selected' : ''}>${m}</option>`).join('')}</select></label>` +
          `<label><em>how much</em><input type="number" min="0" max="100" data-af="strength" value="${a.strength}" title="How strongly (0-100)"></label>` +
          `<label><em>looks at</em>${aliasSel(a.headtrack, 'data-af="headtrack"', 'no one')}</label></div>` +
          `<div class="rp-cl"><span class="rp-flags">${qFlags(f.action_flags, a.flags, 'data-af="flag"')}</span>` +
          `<label><em>loop</em><input type="number" step="0.5" data-af="loop_min" value="${a.loop_min}" title="Shortest pause when it loops (seconds)"></label>` +
          `<label><em>to</em><input type="number" step="0.5" data-af="loop_max" value="${a.loop_max}" title="Longest pause when it loops (seconds)"></label></div>` : '') +
        (a.type === 1 ? `<div class="rp-cl"><span class="rp-chips">${a.packages.map((p, j) => `<span class="chip"><a data-go="${esc(p[0])}">${esc(p[1] || p[0])}</a><button class="ib" data-act="rmpk" data-j="${j}">${icon('x')}</button></span>`).join('')}` +
          `<button class="ib" data-act="addpk" title="Add a package: search for one">${icon('plus')}</button></span></div>` : '') : '') + `</div>`;
  };
  el.innerHTML =
    (f.quest ? `<div class="rp-cl"><em>Quest</em><a data-go="${esc(f.quest[0])}">${esc(f.quest[1] || f.quest[0])}</a></div>` : '') +
    `<div class="sce-h">Actors</div><div class="rp-cl">` + sc.actors.map((a, k) => `<span class="chip" data-ki="${k}">` +
      `<a data-act="openk" title="Flags and when it pauses or ends">${esc(aname(a.alias))}</a><button class="ib" data-act="rmk" title="Take the actor out">${icon('x')}</button></span>`).join('') +
      (aliases.length ? `<select class="sce-addk" data-act="addk" title="Add an actor: one of the quest's aliases"><option value="">+ Actor</option>${aliases.filter(x => !sc.actors.some(a => a.alias === x[0])).map(x => `<option value="${x[0]}">${esc(x[1] || '#' + x[0])}</option>`).join('')}</select>` : '') + `</div>` +
    sc.actors.map((a, k) => r._scopen.has('k' + k) ? `<div class="qs" data-ki="${k}"><div class="qs-h"><b>${esc(aname(a.alias))}</b></div>` +
      `<div class="rp-flags">${qFlags(f.actor_flags, a.flags || 0, 'data-kf="flags"')}</div>` +
      `<div class="rp-flags">${qFlags(f.behaviour, a.behaviour || 0, 'data-kf="behaviour"')}</div></div>` : '').join('') +
    `<div class="sce-h">Phases</div>` +
    sc.phases.map((ph, pi) => `<div class="qs" data-pi="${pi}"><div class="qs-h"><b>${pi + 1}</b>` +
      `<input class="qs-t" data-pf="name" value="${esc(ph.name)}" placeholder="(no name)" title="The phase's name">` +
      `<a class="rp-if" data-act="ifstart" title="Starts only when these hold">${ph.start.length ? 'if ' + ph.start.length : '+ if'}</a>` +
      `<a class="rp-if" data-act="ifdone" title="Ends when these hold (else when its actions are done)">${ph.done.length ? 'ends ' + ph.done.length : '+ ends'}</a>` +
      `<a class="rp-if" data-act="pfr" title="Papyrus run when the phase starts and when it ends">${(fr.phases[pi] || []).length ? 'Papyrus ' + fr.phases[pi].length : '+ Papyrus'}</a>` +
      `<button class="ib" data-act="rmp" title="Take the phase out, with what starts in it and its fragments">${icon('x')}</button></div>` +
      (r._scopen.has('f' + pi) ? `<div class="sce-fr" data-fp="${pi}"><div class="ifr" data-w="start"></div><div class="ifr" data-w="end"></div></div>` : '') +
      (r._scopen.has('s' + pi) ? `<div class="rp-conds" data-pi="${pi}" data-c="start"></div>` : '') +
      (r._scopen.has('d' + pi) ? `<div class="rp-conds" data-pi="${pi}" data-c="done"></div>` : '') +
      sc.actions.map((a, ai) => a.start === pi ? actionHtml(a, ai) : '').join('') +
      `<div class="rp-cl"><button class="rp-add" data-act="addline" title="Someone says a line: search for its topic">${icon('plus')} Line</button>` +
      `<button class="rp-add" data-act="addpack" title="Someone does something: search for a package">${icon('plus')} Package</button>` +
      `<button class="rp-add" data-act="addtimer" title="A pause">${icon('plus')} Timer</button></div></div>`).join('') +
    `<button class="rp-add" data-act="addp">${icon('plus')} Phase</button>` +
    `<div class="sce-h">Fragments</div><div class="rp-cl"><a class="rp-if" data-act="sfr" title="Papyrus run when the scene begins and when it ends">` +
      `${fr.begin || fr.end ? [fr.begin && 'Begin', fr.end && 'End'].filter(Boolean).join(' · ') : '+ Begin / End'}</a></div>` +
    (r._scopen.has('sf') ? `<div class="sce-fr" data-fp="-1"><div class="ifr" data-w="begin"></div><div class="ifr" data-w="end"></div></div>` : '') +
    `<div class="sce-h">Only when</div><div class="rp-conds" data-c="scene"></div>`;
  const redraw = () => RP_KINDS.scene(el, f, r, send, draw);
  const nextIndex = () => sc.actions.length ? Math.max(...sc.actions.map(a => a.index)) + 1 : 1;
  const firstActor = () => sc.actors.length ? sc.actors[0].alias : -1;
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = e => { e.stopPropagation(); showRecord(a.dataset.go); };
  const pos = x => { const p = x.closest('[data-pi]'), a = x.closest('[data-ai]'), k = x.closest('[data-ki]');
    return {pi: p ? +p.dataset.pi : -1, ai: a ? +a.dataset.ai : -1, ki: k ? +k.dataset.ki : -1}; };
  for (const x of el.querySelectorAll('[data-af], [data-pf], [data-kf]')){
    x.onkeydown = e => { if (e.key === 'Enter' && x.tagName === 'INPUT') x.blur(); };
    x.onchange = () => {
      const {pi, ai, ki} = pos(x), v = qCopy(sc);
      if (x.dataset.pf){ v.phases[pi].name = x.value; return save(v, 'Rename phase ' + (pi + 1)); }
      if (x.dataset.kf){ const a = v.actors[ki], k = x.dataset.kf; a[k] = x.checked ? (a[k] || 0) | +x.dataset.bit : (a[k] || 0) & ~+x.dataset.bit; return save(v, aname(a.alias) + ' in the scene'); }
      const a = v.actions[ai], k = x.dataset.af;
      if (k === 'flag') a.flags = x.checked ? a.flags | +x.dataset.bit : a.flags & ~+x.dataset.bit;
      else if (k === 'name') a.name = x.value;
      else if (k === 'seconds' || k === 'loop_min' || k === 'loop_max'){ const n = parseFloat(x.value); if (isNaN(n) || n < 0){ x.value = sc.actions[ai][k]; return; } a[k] = n; }
      else {
        const n = parseInt(x.value);
        if (isNaN(n)) return;
        a[k] = k === 'strength' ? Math.max(0, Math.min(100, n)) : n;
        if (k === 'start' && a.end < n) a.end = n;
        if (k === 'end' && a.start > n) a.start = n;
      }
      return save(v, 'Scene action ' + (k === 'actor' ? 'actor' : k === 'start' || k === 'end' ? 'phases' : k === 'emotion' || k === 'strength' ? 'mood' : k));
    };
  }
  const add = async (b, pi, type) => {
    const v = qCopy(sc);
    const row = {type, name: '', actor: type === 2 ? -1 : firstActor(), index: nextIndex(), flags: 0, start: pi, end: pi};
    if (type === 0){
      const k = await pickRecord(b, ['DIAL'], 'Topic: what is said'); if (!k) return;
      Object.assign(row, {topic: k, headtrack: -1, loop_max: 10, loop_min: 1, emotion: 0, strength: 0});
    } else if (type === 1){
      const k = await pickRecord(b, ['PACK'], 'Package: what is done'); if (!k) return;
      row.packages = [k];
    } else row.seconds = 1;
    if (type !== 2 && row.actor < 0) toast('Add an actor to the scene, then pick who does it');
    v.actions.push(row);
    return save(v, ['Add a line', 'Add a package', 'Add a timer'][type] + ' to phase ' + (pi + 1));
  };
  for (const b of el.querySelectorAll('[data-act]')){
    const act = b.dataset.act;
    if (act === 'addk'){ b.onchange = () => { if (b.value === '') return; const v = qCopy(sc); v.actors.push({alias: +b.value}); save(v, 'Add ' + aname(+b.value) + ' to the scene'); }; continue; }
    b.onclick = async e => {
      e.stopPropagation();
      const {pi, ai, ki} = pos(b), v = qCopy(sc);
      const flip = k => { r._scopen.has(k) ? r._scopen.delete(k) : r._scopen.add(k); redraw(); };
      if (act === 'opena') return flip('a' + ai);
      if (act === 'openk') return flip('k' + ki);
      if (act === 'ifstart') return flip('s' + pi);
      if (act === 'ifdone') return flip('d' + pi);
      if (act === 'pfr') return flip('f' + pi);
      if (act === 'sfr') return flip('sf');
      if (act === 'rmk'){
        const id = sc.actors[ki].alias;
        if (sc.actions.some(a => a.actor === id)) toast(aname(id) + ' still has actions here: give them to someone else');
        r._scopen.clear(); v.actors.splice(ki, 1); return save(v, 'Take ' + aname(id) + ' out of the scene');
      }
      if (act === 'rma'){ r._scopen.clear(); v.actions.splice(ai, 1); return save(v, 'Take out a scene action'); }
      if (act === 'rmpk'){ v.actions[ai].packages.splice(+b.dataset.j, 1); return save(v, 'Scene action packages'); }
      if (act === 'addpk'){ const k = await pickRecord(b, ['PACK'], 'Package'); if (!k) return; v.actions[ai].packages.push(k); return save(v, 'Scene action packages'); }
      if (act === 'topic'){ const k = await pickRecord(b, ['DIAL'], 'Topic: what is said'); if (!k) return; v.actions[ai].topic = k; return save(v, 'Scene line topic'); }
      if (act === 'addline') return add(b, pi, 0);
      if (act === 'addpack') return add(b, pi, 1);
      if (act === 'addtimer') return add(b, pi, 2);
      if (act === 'addp'){ v.phases.push({name: '', start: [], done: []}); return save(v, 'Add phase ' + v.phases.length); }
      if (act === 'rmp'){
        // (what starts in it goes with it; later phases move up one, and so do the actions in them)
        const gone = v.actions.filter(a => a.start === pi).length, scripts = (fr.phases[pi] || []).length;
        v.actions = v.actions.filter(a => a.start !== pi).map(a => Object.assign(a, {start: a.start > pi ? a.start - 1 : a.start,
          end: Math.max(a.start > pi ? a.start - 1 : a.start, a.end > pi ? a.end - 1 : a.end)}));
        v.phases.splice(pi, 1);
        r._scopen.clear();
        if (gone || scripts) toast([gone && gone + ' action' + (gone === 1 ? '' : 's'), scripts && 'its fragment' + (scripts === 1 ? '' : 's')].filter(Boolean).join(' and ') + ' went with it (Undo brings them back)');
        return save(v, 'Take out phase ' + (pi + 1));
      }
    };
  }
  for (const c of el.querySelectorAll('.rp-conds')){
    const pi = +c.dataset.pi, which = c.dataset.c;
    const list = which === 'scene' ? sc.conds : sc.phases[pi][which];
    condEditor(c, list, conds => {
      const v = qCopy(sc);
      if (which === 'scene') v.conds = conds; else v.phases[pi][which] = conds;
      return save(v, which === 'scene' ? 'Scene conditions' : 'Phase ' + (pi + 1) + (which === 'start' ? ' start' : ' end') + ' conditions');
    });
  }
  if (el.querySelector('.sce-fr')) sceneFrags(el, r, draw || redraw);
};

// (the open fragment boxes filled from the scene's SF_ script: GET /api/scene/fragments)
async function sceneFrags(el, r, draw){
  const fr = await get('/api/scene/fragments?key=' + encodeURIComponent(r.key)).catch(e => ({error: e.message}));
  for (const box of el.querySelectorAll('.sce-fr')){
    if (!fr || fr.error){ box.innerHTML = `<div class="empty-note">${esc((fr && fr.error) || '')}</div>`; continue; }
    const pi = +box.dataset.fp;
    if (fr.missing && !box.querySelector('.sc-note'))
      box.insertAdjacentHTML('afterbegin', `<div class="sc-note">${icon('info')} ${esc(fr.script)}'s source isn't here: unpack the game's sources (Scripts panel) to change it.</div>`);
    for (const b of box.querySelectorAll('.ifr')){
      const w = b.dataset.w, ph = pi >= 0 ? fr.phases[pi] : null;
      if (pi >= 0 && !ph) continue;
      const when = pi < 0 ? (w === 'begin' ? 'when the scene begins' : 'when the scene ends') : (w === 'start' ? 'when phase ' + (pi + 1) + ' starts' : 'when phase ' + (pi + 1) + ' ends');
      fragBox(b, {id: r.key + ':' + (pi < 0 ? w : pi + ':' + w), script: fr.script, what: 'scene', when,
        title: pi < 0 ? (w === 'begin' ? 'Begin' : 'End') : (w === 'start' ? 'Phase start' : 'Phase end'), tip: 'Papyrus run ' + when,
        frag: pi < 0 ? fr[w] : ph[w], placeholder: '; Papyrus run ' + when + ', e.g. GetOwningQuest().SetStage(20)',
        url: '/api/scene/fragment', body: pi < 0 ? {key: r.key, which: w} : {key: r.key, which: w, phase: pi},
        done: got => { r.plain = got.plain; r.changed = true; draw(); }});
    }
  }
}

