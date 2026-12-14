// ---------- records in plain fields: items, leveled lists, recipes, containers (schema.py) ----------
// The Record panel shows the record's fields in words, each one changed where it stands: one Undo a change, saved
// into your plugin as an override with Save. A form field (an enchantment, a list's item) takes the record picked
// through a search box (pickRecord: only the kinds the field takes). Revert puts the record back as the game has it.
function pickedRecord(){
  const tr = $('obj-list') && $('obj-list').querySelector('tr.on');
  return tr ? {key: tr.dataset.key, name: (tr.dataset.name !== undefined ? tr.dataset.name : tr.cells[1] && tr.cells[1].textContent) || tr.cells[0].textContent} : null;
}
function needPicked(){
  const p = pickedRecord();
  if (!p) toast('Pick a record in the Object Window first, then use it here');
  return p;
}

// ---------- a record field's search box: type a few letters, pick one (only records of the kinds the field takes) ----------
const ITEM_TYPES = ['WEAP', 'ARMO', 'AMMO', 'MISC', 'ALCH', 'INGR', 'BOOK', 'KEYM', 'SLGM', 'SCRL', 'LIGH', 'LVLI', 'APPA'];
const FIELD_TYPES = {
  '*': {KWDA: ['KYWD'], CNTO: ITEM_TYPES, SPLO: ['SPEL', 'SHOU', 'LVSP'], PRKR: ['PERK'], PKID: ['PACK'], EITM: ['ENCH'],
        ETYP: ['EQUP'], SNAM: ['FACT'], INAM: ['LVLI'], TPLT: ['NPC_', 'LVLN'], CNAM: ['CLAS']},
  MGEF: {ESCE: ['MGEF'], 'DATA.light': ['LIGH'], 'DATA.enchshader': ['EFSH'], 'DATA.hitshader': ['EFSH'], 'DATA.impact': ['IPDS'], 'DATA.dualart': ['DUAL'],
         'DATA.enchart': ['ARTO'], 'DATA.castart': ['ARTO'], 'DATA.hitart': ['ARTO'], 'DATA.hitvisuals': ['RFCT'], 'DATA.enchvisuals': ['RFCT'],
         'DATA.imad': ['IMAD'], 'DATA.projectile': ['PROJ'], 'DATA.explosion': ['EXPL'], 'DATA.ability': ['SPEL'], 'DATA.perk': ['PERK']},
  PROJ: {'DATA.light': ['LIGH'], 'DATA.muzzlelight': ['LIGH'], 'DATA.explosion': ['EXPL'], 'DATA.sound': ['SNDR'], 'DATA.countdown': ['SNDR'],
         'DATA.disable': ['SNDR'], 'DATA.weapon': ['WEAP']},
  EXPL: {'DATA.light': ['LIGH'], 'DATA.sound': ['SNDR'], 'DATA.sound2': ['SNDR'], 'DATA.impact': ['IPDS'], 'DATA.projectile': ['PROJ'], MNAM: ['IMAD']},
  HAZD: {'DATA.spell': ['SPEL', 'ENCH'], 'DATA.light': ['LIGH'], 'DATA.impact': ['IPDS'], 'DATA.sound': ['SNDR'], MNAM: ['IMAD']},
  NPC_: {ANAM: ['ARMO'], CSCR: ['NPC_'], ATKR: ['RACE'], GNAM: ['FLST'], DPLT: ['FLST'], SPOR: ['FLST'], OCOR: ['FLST'], GWOR: ['FLST'], ECOR: ['FLST'],
         RNAM: ['RACE'], CNAM: ['CLAS'], VTCK: ['VTYP'], DOFT: ['OTFT'], SOFT: ['OTFT'], WNAM: ['ARMO'], ZNAM: ['CSTY'],
         CRIF: ['FACT'], INAM: ['LVLI'], HCLF: ['CLFM'], TPLT: ['NPC_', 'LVLN'], SNAM: ['FACT'], ATKR: ['RACE'], PNAM: ['HDPT']},
  OTFT: {INAM: ['ARMO', 'LVLI']}, LVLI: {LVLO: ITEM_TYPES}, LVLN: {LVLO: ['NPC_', 'LVLN']}, LVSP: {LVLO: ['SPEL', 'LVSP']},
  COBJ: {CNAM: ITEM_TYPES, BNAM: ['KYWD'], CNTO: ITEM_TYPES}, CONT: {CNTO: ITEM_TYPES, SNAM: ['SNDR'], QNAM: ['SNDR']}, DOOR: {SNAM: ['SNDR'], ANAM: ['SNDR'], BNAM: ['SNDR'], TNAM: ['CELL', 'WRLD']},
  LIGH: {SNAM: ['SNDR'], LNAM: ['LENS']}, FURN: {KNAM: ['KYWD'], NAM1: ['SPEL']},
  ARMO: {RNAM: ['RACE'], EITM: ['ENCH'], TNAM: ['ARMO'], YNAM: ['SNDR'], ZNAM: ['SNDR']},
  WEAP: {EITM: ['ENCH'], CNAM: ['WEAP'], YNAM: ['SNDR'], ZNAM: ['SNDR'], SNAM: ['SNDR'], XNAM: ['SNDR'], TNAM: ['SNDR'], UNAM: ['SNDR'],
         NAM9: ['SNDR'], NAM8: ['SNDR'], INAM: ['IPDS'], BIDS: ['IPDS'], BAMT: ['MATT'], WNAM: ['STAT'], 'CRDT.critspell': ['SPEL']},
  MISC: {YNAM: ['SNDR'], ZNAM: ['SNDR']}, KEYM: {YNAM: ['SNDR'], ZNAM: ['SNDR']}, SLGM: {YNAM: ['SNDR'], ZNAM: ['SNDR']},
  BOOK: {YNAM: ['SNDR'], ZNAM: ['SNDR'], INAM: ['STAT'], 'DATA.spell': ['SPEL']}, AMMO: {YNAM: ['SNDR'], ZNAM: ['SNDR']}, ALCH: {YNAM: ['SNDR'], ZNAM: ['SNDR']},
  INGR: {YNAM: ['SNDR'], ZNAM: ['SNDR']}, SCRL: {YNAM: ['SNDR'], ZNAM: ['SNDR']}, APPA: {YNAM: ['SNDR'], ZNAM: ['SNDR']},
  PERK: {NNAM: ['PERK']},
  PACK: {QNAM: ['QUST'], PKCU: ['PACK'], CNAM: ['CSTY']},
  RELA: {'DATA.parent': ['NPC_'], 'DATA.child': ['NPC_'], 'DATA.assoc': ['ASTP']},     // (by the whole path where one field holds several forms)
  RACE: {WNAM: ['ARMO'], VTCK: ['VTYP'], HCLF: ['CLFM'], DNAM: ['ARMO'], RNAM: ['RACE'], NAM8: ['RACE'], GNAM: ['BPTD'], NAM4: ['MATT'],
         NAM5: ['IPDS'], NAM7: ['ARTO'], ONAM: ['SNDR'], LNAM: ['SNDR'], UNES: ['EQUP'], WKMV: ['MOVT'], RNMV: ['MOVT'], SWMV: ['MOVT'],
         FLMV: ['MOVT'], SNMV: ['MOVT'], SPMV: ['MOVT']},
  // (world data and sound)
  WTHR: {MNAM: ['SPGD'], NNAM: ['RFCT'], IMSP: ['IMGS'], HNAM: ['VOLI'], SNAM: ['SNDR'], TNAM: ['STAT']},
  CLMT: {WLST: ['WTHR']}, REGN: {WNAM: ['WRLD'], RDWT: ['WTHR'], RDMO: ['MUSC'], RDSA: ['SNDR'], RDOT: ['STAT', 'TREE', 'FLOR', 'MSTT', 'ACTI', 'LIGH', 'FURN'], RDGS: ['GRAS']},
  WATR: {SNAM: ['SNDR'], INAM: ['IMGS'], TNAM: ['MATT']}, MUSC: {TNAM: ['MUST']},
  ASPC: {SNAM: ['SNDR'], RDAT: ['REGN'], BNAM: ['REVB']}, IDLE: {ANAM: ['IDLE', 'AACT']},
  // (the second batch: a member's own path ('DATA.sound') first, then its field's)
  LSCR: {NNAM: ['STAT']}, LTEX: {TNAM: ['TXST'], MNAM: ['MATT'], GNAM: ['GRAS']},
  EFSH: {'DATA.addon': ['DEBR'], 'DATA.sound': ['SNDR']}, TACT: {VNAM: ['VTYP'], SNAM: ['SNDR']}, IDLM: {IDLA: ['IDLE']},
  DUAL: {'DATA.projectile': ['PROJ'], 'DATA.explosion': ['EXPL'], 'DATA.shader': ['EFSH'], 'DATA.art': ['ARTO'], 'DATA.impact': ['IPDS']},
  ADDN: {SNAM: ['SNDR']}, COLL: {CNAM: ['COLL']}, FSTP: {DATA: ['IPDS']},
  IPCT: {DNAM: ['TXST'], ENAM: ['TXST'], SNAM: ['SNDR'], NAM1: ['SNDR'], NAM2: ['HAZD']},
  IPDS: {'PNAM.material': ['MATT'], 'PNAM.impact': ['IPCT']}, CAMS: {MNAM: ['IMAD']}, CPTH: {ANAM: ['CPTH'], SNAM: ['CAMS']},
  RFCT: {'DATA.art': ['ARTO'], 'DATA.shader': ['EFSH']}, MATT: {PNAM: ['MATT'], HNAM: ['IPDS']},
  // (the last six: head parts, dialogue views, footstep sets)
  HDPT: {HNAM: ['HDPT'], TNAM: ['TXST'], CNAM: ['CLFM'], RNAM: ['FLST']}, DLVW: {QNAM: ['QUST'], BNAM: ['DLBR'], TNAM: ['DIAL']},
  FSTS: {DATA: ['FSTP']},
};
function fieldTypes(rtype, path){
  const top = path.split('.')[0], own = FIELD_TYPES[rtype] || {};
  const t = own[path] || own[top] || FIELD_TYPES['*'][top];
  return t && t.length ? t : null;
}
// pickRecord(anchor element, [types] or null, title) -> a record key, or null
function pickRecord(anchor, types, title){
  return new Promise(done => {
    document.querySelectorAll('.pick-pop').forEach(x => x.remove());
    const pop = document.createElement('div');
    pop.className = 'pick-pop';
    const kinds = types ? types.map(t => typeof otLabel === 'function' ? otLabel(t).name : t).join(', ') : '';
    pop.innerHTML = `<div class="pk-t">${esc(title || 'Pick a record')}${kinds && kinds.toLowerCase() !== (title || '').toLowerCase() ? ` <em>${esc(kinds)}</em>` : ''}</div>` +
      `<input class="dlg-in" placeholder="Type a name or editor ID" spellcheck="false"><div class="pk-list"></div>`;
    document.body.appendChild(pop);
    const r = anchor.getBoundingClientRect(), w = 340;
    pop.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left - w + r.width)) + 'px';
    pop.style.top = (r.bottom + 330 < innerHeight ? r.bottom + 4 : Math.max(8, r.top - 334)) + 'px';
    const input = pop.querySelector('input'), list = pop.querySelector('.pk-list');
    let rows = [], at = 0, timer = null, seq = 0;
    const picked = pickedRecord();
    const close = v => { pop.remove(); removeEventListener('pointerdown', outside, true); removeEventListener('keydown', onEsc, true); done(v); };
    const outside = e => { if (!pop.contains(e.target)) close(null); };
    // (Esc closes it wherever the focus went: a window opened meanwhile took it, and the picker stayed; the 1.0 walk)
    const onEsc = e => { if (e.key === 'Escape' && pop.isConnected && !pop.contains(document.activeElement)){ e.preventDefault(); e.stopPropagation(); close(null); } };
    const draw = () => {
      list.innerHTML = rows.length ? rows.map((x, n) => `<div class="pk-r${n === at ? ' on' : ''}" data-n="${n}" data-key="${esc(x.key)}"><b>${esc(x.name || x.edid)}</b>` +
        `<span>${esc(x.name ? x.edid : '')}${!x.type || (types && types.length === 1) ? '' : ' · ' + esc(x.type)}${x.plugin === 'new' ? ' · new' : ''}</span></div>`).join('')
        : `<div class="pk-none">${input.value ? 'Nothing found' : 'Type to search'}</div>`;
      for (const el of list.querySelectorAll('.pk-r')) el.onclick = () => close(rows[+el.dataset.n].key);
      const on = list.querySelector('.pk-r.on'); if (on) on.scrollIntoView({block: 'nearest'});
    };
    const search = async () => {
      const n = ++seq;
      const got = await get('/api/find?q=' + encodeURIComponent(input.value) + (types ? '&types=' + types.join(',') : '') + '&limit=60').catch(() => []);
      if (n !== seq) return;
      rows = got; at = 0;
      // (the one picked in the Object Window first, while nothing's typed)
      if (picked && !input.value && !rows.some(x => x.key === picked.key)) rows.unshift({key: picked.key, name: picked.name, edid: 'picked in the Object Window', type: ''});
      draw();
    };
    input.oninput = () => { clearTimeout(timer); timer = setTimeout(search, 120); };
    input.onkeydown = e => {
      if (e.key === 'Escape'){ e.preventDefault(); e.stopPropagation(); close(null); }
      else if (e.key === 'ArrowDown'){ e.preventDefault(); at = Math.min(rows.length - 1, at + 1); draw(); }
      else if (e.key === 'ArrowUp'){ e.preventDefault(); at = Math.max(0, at - 1); draw(); }
      else if (e.key === 'Enter'){ e.preventDefault(); if (rows[at]) close(rows[at].key); }
    };
    setTimeout(() => { addEventListener('pointerdown', outside, true); addEventListener('keydown', onEsc, true); }, 0);
    input.focus();
    if (types) search(); else draw();
  });
}

// (field kinds drawn by other files: quests.js's stages, objectives, aliases: fn(el, field, record, send1, redraw))
const RP_KINDS = {};

function recordPlain(box, r){
  const send1 = async (set, label, more) => {     // (more: other fields for the request, as Model's typed path)
    // (a character's face is baked for its race and sex: Save makes it again, as the CK's Export FaceGen does)
    if (r.type === 'NPC_' && ('RNAM' in set || 'PNAM' in set || 'HCLF' in set || 'NAM9' in set || 'FTST' in set || ('ACBS.flags' in set && ((set['ACBS.flags'] ^ (r.plain.find(f => f.path === 'ACBS.flags') || {}).value) & 1))))
      toast('Its face is made again for the game when you Save');
    // (a master's record renamed: the Creation Kit asks whether a new record is meant, or this one renamed in the
    // plugin (other mods that find it by its editor ID won't any more); CK parity, 3 Dec 2026)
    if ('EDID' in set && !r.key.startsWith('+R') && r.plugin && S.state && r.plugin !== S.state.active){
      const how = await dialog({title: 'Rename ' + (r.edid || r.key) + '?', width: 500,
        body: `<p>${esc(r.edid || r.key)} comes from ${esc(r.plugin)}. Make a new record called <b>${esc(set.EDID)}</b> (the game's stays as it is), or rename this one in your plugin?</p>` +
          `<p class="note">Renaming changes only the editor ID; the game itself goes by form ID, but some mods and tools look things up by editor ID.</p>`,
        buttons: [['Cancel', null], ['Rename this one', 'rename'], ['New record', 'new', true]]});
      if (!how) return draw();
      if (how === 'new'){
        const made = await post('/api/record/new', {from: r.key, set: {EDID: set.EDID}});
        if (made.error){ fail(made.error); return draw(); }
        showEdits(made.edits);
        return showRecord(made.key);
      }
    }
    const got = await post('/api/record/edit', Object.assign({key: r.key, set, label}, more || {}));
    if (got.error){ fail(got.error); return draw(); }
    if (got.edits) showEdits(got.edits);
    r.plain = got.plain; r.changed = true;
    if (r.type === 'NPC_' && ('HCLF' in set || 'RNAM' in set) && typeof redrawActors === 'function') redrawActors(r.key);   // (hair tinted anew)
    if (r.type === 'LIGH' && S.openCell) refresh();     // (the lights placed from it drawn as changed, not only after Save)
    draw();
  };
  const draw = () => {
    const rows = r.plain.map((f, n) => {
      // (r.only: just these fields, by path or its first part, as the character sheet's tabs show them)
      if (r.only && !r.only.includes(f.path) && !r.only.includes(f.path.split('.')[0])) return '';
      const id = `data-n="${n}"`;
      if (f.kind === 'text') return `<div class="rp-row${f.long ? ' long' : ''}"><span>${esc(f.label)}</span>` +
        (f.long ? `<textarea ${id} rows="4">${esc(f.value)}</textarea>` : `<input ${id} value="${esc(f.value)}">`) + `</div>`;
      if (f.kind === 'color') return `<div class="rp-row"><span>${esc(f.label)}</span><input ${id} type="color" class="rp-color" value="${esc(f.value)}" title="${esc(f.value)}"></div>`;
      // (a table of colours: a row a colour, a column a time of day, as a weather's sky and ambient light)
      if (f.kind === 'colors') return `<div class="rp-row long"><span>${esc(f.label)}</span><table class="rp-colors">` +
        (f.cols.length > 1 ? `<tr><th></th>${f.cols.map(c => `<th>${esc(c)}</th>`).join('')}</tr>` : '') +
        f.value.map((row, j) => `<tr><td>${esc(f.rows[j])}</td>${row.map((v, c) => `<td><input type="color" class="rp-color" ${id} data-j="${j}" data-c="${c}" value="${esc(v)}" title="${esc(f.rows[j])} · ${esc(f.cols[c])} · ${esc(v)}"></td>`).join('')}</tr>`).join('') +
        `</table></div>`;
      if (f.kind === 'int' || f.kind === 'float') return `<div class="rp-row"><span>${esc(f.label)}</span><input ${id} type="number" step="${f.kind === 'int' ? 1 : 'any'}" value="${f.kind === 'float' ? +(+f.value).toPrecision(7) : f.value}"></div>`;
      if (f.kind === 'enum') return `<div class="rp-row"><span>${esc(f.label)}</span><select ${id}>${f.choices.map(([v, l]) => `<option value="${v}" ${v === f.value ? 'selected' : ''}>${esc(l)}</option>`).join('')}${f.choices.some(([v]) => v === f.value) ? '' : `<option selected value="${f.value}">${f.value}</option>`}</select></div>`;
      if (f.kind === 'flags') return `<div class="rp-row flags"><span>${esc(f.label)}</span><div class="rp-flags">${f.choices.map(([v, l]) => `<label><input type="checkbox" ${id} data-bit="${v}" ${(f.value & v) ? 'checked' : ''}>${esc(l)}</label>`).join('')}</div></div>`;
      if (f.kind === 'fid') return `<div class="rp-row"><span>${esc(f.label)}</span><div class="rp-fid">` +
        (f.value ? `<a data-go="${esc(f.value)}" title="${esc(f.value)}">${esc(f.name || f.value)}</a>` : '<em>none</em>') +
        `<button class="ib" ${id} data-act="pick" title="Choose: search for one">${icon('search')}</button>` +
        (f.value ? `<button class="ib" ${id} data-act="clear" title="Clear">${icon('x')}</button>` : '') + `</div></div>`;
      if (f.kind === 'fids') return `<div class="rp-row long"><span>${esc(f.label)}</span><div class="rp-chips">` +
        f.value.map(([k, nm], j) => `<span class="chip"><a data-go="${esc(k)}">${esc(nm || k)}</a><button class="ib" ${id} data-act="rm" data-j="${j}">${icon('x')}</button></span>`).join('') +
        `<button class="ib" ${id} data-act="add" title="Add one: search for it">${icon('plus')}</button></div></div>`;
      if (RP_KINDS[f.kind]) return `<div class="rp-row long"><span>${esc(f.label)} <em>${Array.isArray(f.value) ? f.value.length || '' : ''}</em></span><div class="rp-x" ${id}></div></div>`;
      if (f.kind === 'conds') return `<div class="rp-row long"><span>${esc(f.label)} <em>${f.value.length || ''}</em></span><div class="rp-conds" ${id}></div></div>`;
      // (a list entry is two lines: what it is, across the card, with its if and ×; then its numbers under short
      // headers, so neither a name nor a number is ever cut in a 300px dock)
      if (f.kind === 'list'){
        const fc = f.columns.filter(c => c[2] === 'fid'), nc = f.columns.filter(c => c[2] !== 'fid'), span = Math.max(1, nc.length);
        // (one number, like an item's count: the name and the number share a line, the column's name in the tooltip)
        if (fc.length && nc.length === 1){
          const [c, l, k] = nc[0];
          return `<div class="rp-row long"><span>${esc(f.label)} <em>${f.value.length}</em></span><table class="rp-list one">` +
            f.value.map((row, j) => `<tr><td>` + fc.map(([fcn]) => `<a data-go="${esc(row[fcn][0])}" title="${esc(row[fcn][1] || '')} · ${esc(row[fcn][0])}">${esc(row[fcn][1] || row[fcn][0])}</a>`).join(' · ') + `</td>` +
              `<td><input type="number" title="${esc(l)}" step="${k === 'float' ? 'any' : 1}" ${id} data-j="${j}" data-c="${c}" value="${k === 'float' ? +(+row[c]).toPrecision(7) : row[c]}"></td>` +
              `<td><button class="ib" ${id} data-act="rmrow" data-j="${j}" title="Take it out">${icon('x')}</button></td></tr>`).join('') +
            `</table><button class="rp-add" ${id} data-act="addrow" title="Add one: search for it">${icon('plus')} Add</button></div>`;
        }
        return `<div class="rp-row long"><span>${esc(f.label)} <em>${f.value.length}</em></span><table class="rp-list${fc.length ? ' two' : ''}">` +
          (nc.length && nc.length <= 5 ? `<tr>${nc.map(c => `<th title="${esc(c[1])}">${esc(c[1])}</th>`).join('')}<th></th></tr>` : '') +
          f.value.map((row, j) => {
            const del = `<button class="ib" ${id} data-act="rmrow" data-j="${j}" title="Take it out">${icon('x')}</button>`;
            const name = fc.length ? `<tr class="rp-name"><td colspan="${span}">` + fc.map(([c]) => `<a data-go="${esc(row[c][0])}" title="${esc(row[c][1] || '')} · ${esc(row[c][0])}">${esc(row[c][1] || row[c][0])}</a>`).join(' · ') +
              (f.path === 'EFID' ? ` <a class="rp-if" ${id} data-j="${j}" title="Only when: this effect's conditions">${row._conds ? 'if ' + row._conds : '+ if'}</a>` : '') + `</td><td>${del}</td></tr>` : '';
            // (many numbers, like a region's objects: a grid of them, each with its name)
            const nums = nc.length > 5 ? `<tr class="rp-nums"><td colspan="${span}"><div class="rp-grid">${nc.map(([c, l, k]) => `<label title="${esc(l)}"><span>${esc(l.split(' (')[0])}</span><input type="number" step="${k === 'float' ? 'any' : 1}" ${id} data-j="${j}" data-c="${c}" value="${k === 'float' ? +(+row[c]).toPrecision(7) : row[c]}"></label>`).join('')}</div></td><td>${fc.length ? '' : del}</td></tr>` :
              nc.length ? `<tr class="rp-nums">${nc.map(([c, l, k]) => `<td><input type="number" title="${esc(l)}" step="${k === 'float' ? 'any' : 1}" ${id} data-j="${j}" data-c="${c}" value="${k === 'float' ? +(+row[c]).toPrecision(7) : row[c]}"></td>`).join('')}<td>${fc.length ? '' : del}</td></tr>` : '';
            return name + nums + (r._open && r._open.has(n + ':' + j) ? `<tr class="rp-sub"><td colspan="${span + 1}"><div class="rp-conds" ${id} data-j="${j}"></div></td></tr>` : '');
          }).join('') +
          `</table><button class="rp-add" ${id} data-act="addrow" title="Add one: search for it">${icon('plus')} Add</button></div>`;
      }
      return '';
    }).join('');
    // (titled by the kind's name as the Object Window and the CK give it, the type code beside it)
    const kindName = r.type === 'DOBJ' ? 'Default objects' : typeof otLabel === 'function' ? otLabel(r.type).name : r.type;
    if (r.bare){ box.innerHTML = `<div class="cb rp">${rows}</div>`; wire(); if (typeof fieldTips === 'function') fieldTips(box, r); return; }
    box.innerHTML = `<div class="card"><h5>${icon('record')}${esc(kindName)}${kindName !== r.type ? ` <em>${esc(r.type)}</em>` : ''}${r.new ? ' · new' : r.deleted ? ' · deleted' : r.changed ? ' · changed' : ''}</h5><div class="cb rp">` +
      (r.deleted ? `<div class="rp-deleted">${icon('trash')}<span>Deleted in your plugin: the game won't have it once this plugin loads</span><button data-act="undel" title="Not deleted any more (its other changes stay)">Undelete</button></div>` : '') + `${rows}` +
      `<div class="rp-acts"><button data-act="dup" title="A new record of your own, a copy of this one (Duplicate)">${icon('copy')} Duplicate</button>` +
      (r.new ? `<button data-act="del" title="Take this new record away">${icon('trash')} Delete</button>` :
        r.changed ? `<button class="rp-revert" data-act="revert">${icon('revert')} Revert to the game</button>` : '') + `</div></div></div>`;
    wire();
    if (typeof fieldTips === 'function') fieldTips(box, r);     // (what each field is: fieldtips.js)
    // (the Default Objects: 369 slots merged over the load order; a filter over them, kept across redraws)
    if (r.type === 'DOBJ'){
      const cb = box.querySelector('.cb.rp');
      cb.insertAdjacentHTML('afterbegin', `<div class="filter rp-dofilter">${icon('search')}<input placeholder="Filter: a slot or what's in it" spellcheck="false" value="${esc(r._flt || '')}"></div>`);
      const inp = cb.querySelector('.rp-dofilter input');
      const apply = () => { const q = inp.value.toLowerCase(); r._flt = inp.value; for (const row of cb.querySelectorAll(':scope > .rp-row')) row.style.display = !q || row.textContent.toLowerCase().includes(q) ? '' : 'none'; };
      inp.oninput = apply; inp.onkeydown = e => e.stopPropagation(); apply();
    }
  };
  // (a list or keyword field as the server wants it back: plain keys)
  // (a row that came from the record keeps its _n, so the server keeps what the columns don't show: conditions)
  const listValue = f => f.value.map(row => Object.assign(Object.fromEntries(f.columns.map(([c, _l, k]) => [c, k === 'fid' ? row[c][0] : row[c]])),
    row._n !== undefined ? {_n: row._n} : {}));
  const wire = () => {
    for (const a of box.querySelectorAll('[data-go]')) a.onclick = () => a.dataset.go && showRecord(a.dataset.go);
    for (const a of box.querySelectorAll('.rp-if')) a.onclick = () => {
      r._open = r._open || new Set(); const k = a.dataset.n + ':' + a.dataset.j;
      r._open.has(k) ? r._open.delete(k) : r._open.add(k); draw();
    };
    for (const el of box.querySelectorAll('.rp-conds')){
      const f = r.plain[+el.dataset.n];
      if (el.dataset.j === undefined) condEditor(el, f.value, v => send1({[f.path]: v}, 'Change ' + f.label.toLowerCase()));
      else {
        const j = +el.dataset.j;
        condEditor(el, f.value[j].conds || [], v => { const rows = listValue(f); rows[j].conds = v; return send1({[f.path]: rows}, 'Change an effect\'s conditions'); });
      }
    }
    for (const el of box.querySelectorAll('input[data-n]:not([type=checkbox]), textarea[data-n], select[data-n]')){
      const f = r.plain[+el.dataset.n];
      el.onkeydown = e => { if (e.key === 'Enter' && el.tagName !== 'TEXTAREA') el.blur(); };
      el.onchange = () => {
        if (f.kind === 'list'){
          const col = f.columns.find(([c]) => c === el.dataset.c);
          const v = listValue(f); v[+el.dataset.j][el.dataset.c] = (col && col[2] === 'float' ? parseFloat(el.value) : parseInt(el.value)) || 0;
          return send1({[f.path]: v}, 'Change ' + f.label.toLowerCase());
        }
        if (f.kind === 'colors'){
          const v = f.value.map(row => row.slice()); v[+el.dataset.j][+el.dataset.c] = el.value;
          return send1({[f.path]: v}, 'Change ' + f.label.toLowerCase());
        }
        const v = f.kind === 'int' || f.kind === 'enum' ? parseInt(el.value) : f.kind === 'float' ? parseFloat(el.value) : el.value;
        if (f.kind !== 'text' && f.kind !== 'color' && isNaN(v)){ el.value = f.value; return; }
        send1({[f.path]: v}, f.label);
      };
    }
    for (const cb of box.querySelectorAll('input[type=checkbox][data-n]')){
      const f = r.plain[+cb.dataset.n];
      cb.onchange = () => send1({[f.path]: cb.checked ? (f.value | +cb.dataset.bit) : (f.value & ~+cb.dataset.bit)}, f.label);
    }
    for (const b of box.querySelectorAll('[data-act]')){
      const f = b.dataset.n !== undefined ? r.plain[+b.dataset.n] : null;
      b.onclick = async () => {
        const act = b.dataset.act;
        if (act === 'dup') return duplicateRecord(r.key);
        if (act === 'del') return deleteRecord(r.key);
        if (act === 'undel') return undeleteRecord(r.key);
        if (act === 'revert'){
          const got = await post('/api/record/revert', {key: r.key});
          if (got.error) return fail(got.error);
          showEdits(got.edits); r.plain = got.plain; r.changed = false; return draw();
        }
        if (act === 'clear') return send1({[f.path]: ''}, 'Clear ' + f.label.toLowerCase());
        if (act === 'pick'){ const k = await pickRecord(b, fieldTypes(r.type, f.path), f.label); if (k) send1({[f.path]: k}, f.label); return; }
        if (act === 'rm') return send1({[f.path]: f.value.filter((_x, j) => j !== +b.dataset.j).map(([k]) => k)}, 'Take out of ' + f.label.toLowerCase());
        if (act === 'add'){ const k = await pickRecord(b, fieldTypes(r.type, f.path), 'Add to ' + f.label.toLowerCase()); if (k) send1({[f.path]: f.value.map(([x]) => x).concat([k])}, 'Add to ' + f.label.toLowerCase()); return; }
        if (act === 'rmrow') return send1({[f.path]: listValue(f).filter((_x, j) => j !== +b.dataset.j)}, 'Take out of ' + f.label.toLowerCase());
        if (act === 'addrow'){
          const fids = f.columns.filter(c => c[2] === 'fid'), rows = listValue(f);
          // (no form in a row, as an image space curve's keys: a copy of the last row, or zeros, without asking)
          if (!fids.length){
            const last = rows[rows.length - 1], row = Object.fromEntries(f.columns.map(([c]) => [c, last ? last[c] : 0]));
            return send1({[f.path]: rows.concat([row])}, 'Add to ' + f.label.toLowerCase());
          }
          // (one search a form column: a material, then its impact)
          const picks = {};
          for (const [c, l] of fids){
            const types = f.path === 'EFID' ? ['MGEF'] : fids.length > 1 ? fieldTypes(r.type, f.path + '.' + c) : fieldTypes(r.type, f.path);
            const pk = await pickRecord(b, types, fids.length > 1 ? 'Add: ' + l.toLowerCase() : 'Add to ' + f.label.toLowerCase()); if (!pk) return;
            picks[c] = pk;
          }
          const row = Object.fromEntries(f.columns.map(([c, _l, k]) => [c, k === 'fid' ? picks[c] : f.path === 'EFID' ? 0 : 1]));
          return send1({[f.path]: rows.concat([row])}, 'Add to ' + f.label.toLowerCase());
        }
      };
    }
    // (a record dragged from the Object Window onto a list adds it, as the CK's drag into an inventory, a leveled
    // list or a faction list: CK parity, 3 Dec 2026. Only kinds the field takes; one Undo)
    for (const row of box.querySelectorAll('.rp-row.long')){
      const el = row.querySelector('[data-n]'), f = el && r.plain[+el.dataset.n];
      const fids = f && f.kind === 'list' ? f.columns.filter(c => c[2] === 'fid') : [];
      if (!f || !(f.kind === 'fids' || fids.length === 1)) continue;
      row.ondragover = e => { if (e.dataTransfer.types.includes('text/x-folab')){ e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; row.classList.add('rp-drop'); } };
      row.ondragleave = e => { if (!row.contains(e.relatedTarget)) row.classList.remove('rp-drop'); };
      row.ondrop = async e => {
        row.classList.remove('rp-drop');
        const k = e.dataTransfer.getData('text/x-folab');
        if (!k) return;
        e.preventDefault(); e.stopPropagation();
        const types = f.path === 'EFID' ? ['MGEF'] : fieldTypes(r.type, f.path);
        if (types){
          const d = await get('/api/record?key=' + encodeURIComponent(k)).catch(() => null);
          if (d && d.type && !types.includes(d.type))
            return fail(`${f.label} takes ${types.map(t => typeof otLabel === 'function' ? otLabel(t).name : t).join(', ')}, not ${typeof otLabel === 'function' ? otLabel(d.type).name : d.type}`);
        }
        if (f.kind === 'fids') return send1({[f.path]: f.value.map(([x]) => x).concat([k])}, 'Add to ' + f.label.toLowerCase());
        const row1 = Object.fromEntries(f.columns.map(([c, _l, kk]) => [c, kk === 'fid' ? k : f.path === 'EFID' ? 0 : 1]));
        return send1({[f.path]: listValue(f).concat([row1])}, 'Add to ' + f.label.toLowerCase());
      };
    }
    // (other files' kinds last, so their own buttons keep their own handlers)
    for (const el of box.querySelectorAll('.rp-x')){ const f = r.plain[+el.dataset.n]; RP_KINDS[f.kind](el, f, r, send1, draw); }
  };
  draw();
}

// ---------- new records: Duplicate (as the CK's Object Window has it), Delete ----------
let EDITABLE = new Set();      // (the types schema.py knows, as the server says)
get('/api/state').then(s => { EDITABLE = new Set(s.editable || []); });
async function objectsChanged(select){
  const tree = await get('/api/objects'); drawTree(tree);
  if (S.kind) await showKind(S.kind);
  const tr = select && [...$('obj-list').querySelectorAll('tr.row')].find(x => x.dataset.key === select);
  if (tr){ mark($('obj-list'), tr); tr.scrollIntoView({block: 'nearest'}); }
}
async function duplicateRecord(key){
  const got = await post('/api/record/new', {from: key});
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  await objectsChanged(got.key);
  await showRecord(got.key);
  toast('A copy of your own: give it an editor ID and change what you like');
}
async function deleteRecord(key){
  let got = await post('/api/record/delete', {key});
  if (got.error) return fail(got.error);
  // (a record of the load order: marked deleted in the plugin, as the CK does; still placed or used, asked first)
  if (got.ask){
    if (!await ask('Delete ' + (got.edid || key) + '?', got.ask, 'Delete anyway', 'Cancel')) return;
    got = await post('/api/record/delete', {key, sure: true});
    if (got.error) return fail(got.error);
  }
  showEdits(got.edits);
  if (!key.startsWith('+R')){ toast('Deleted in your plugin: Undo, or Undelete in the Record panel, brings it back'); return showRecord(key); }
  await objectsChanged();
  $('rec-body').innerHTML = '<div class="empty-note">Deleted (Undo brings it back).</div>';
  S.recordShown = null;
}
async function undeleteRecord(key){
  const got = await post('/api/record/delete', {key, back: true});
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  return showRecord(key);
}
{
  const before = recordEntries;
  recordEntries = function(key, edid){
    const out = before(key, edid);
    if (key.startsWith('+R')){
      out.push({label: 'Delete', icon: 'trash', quick: true, run: () => deleteRecord(key)});
    } else out.push({label: 'Delete', icon: 'trash', danger: true, key: 'Del', tip: 'Marked deleted in your plugin, as the Creation Kit deletes a record of a master (asks first when it is still placed or used)', run: () => deleteRecord(key)});
    if (EDITABLE.has(S.kind)) out.splice(1, 0, {label: 'Duplicate', icon: 'copy', quick: true, run: () => duplicateRecord(key)});
    const n = newEntry(); if (n) out.splice(1, 0, n);
    return out;
  };
}

// ---------- New (a tester, 2 Dec 2026: "how do I add a new record like on the Creation Kit"): the Object Window's
// + New button, right-click on the list (a row or the empty space), Edit › New record. The server starts it from the
// game's most typical record of the kind (recordserve.record_blank), so it's one the game reads; one Undo. ----------
const NEW_ELSEWHERE = {QUST: () => typeof flowNewQuest === 'function' && flowNewQuest()};   // (a quest: New quest…)
const NEW_NOT = ['INFO', 'DIAL', 'DLBR', 'SCEN'];
function newKindOk(type){ return !!type && (NEW_ELSEWHERE[type] || (EDITABLE.has(type) && !NEW_NOT.includes(type))); }
function newEntry(){
  if (!newKindOk(S.kind)) return null;
  const t = S.kind;                       // (kept: a search's row sets the kind only while its menu is made)
  return {label: 'New ' + otLabel(t).name + '…', icon: 'plus', quick: true, run: () => newRecord(t)};
}
async function newRecord(type){
  type = type || S.kind;
  if (!type){
    // (Edit › New record… with no kind chosen in the Object Window: ask which, as the CK's Object Window New does
    // by the tree's selection; it used to stop at "Choose a kind of record first": the 1.0 walk, 5 Dec 2026)
    const kinds = ((S.state && S.state.editable) || []).filter(t => NEW_ELSEWHERE[t] || newKindOk(t))
      .map(t => [t, otLabel(t).name]).sort((a, b) => a[1].localeCompare(b[1]));
    if (!kinds.length) return toast('Choose a kind of record first');
    const box = document.createElement('div');
    box.innerHTML = `<div class="rp-row"><span>Kind</span><select class="nr-kind">${kinds.map(([t, n]) => `<option value="${t}"${t === 'WEAP' ? ' selected' : ''}>${esc(n)} (${t})</option>`).join('')}</select></div>`;
    type = await dialog({title: 'New record', body: box, width: 380, buttons: [['Cancel', null], ['Next', b => b.querySelector('.nr-kind').value, true]]});
    if (!type) return;
  }
  if (NEW_ELSEWHERE[type]) return NEW_ELSEWHERE[type]();
  if (!newKindOk(type)) return toast(type ? 'New isn\'t offered for this kind: Duplicate one of the list instead' : 'Choose a kind of record first');
  const kind = otLabel(type).name;
  const def = 'New' + kind.replace(/[^A-Za-z0-9]/g, '');
  const edid = await askText('New ' + kind, 'Editor ID', def,
    'It starts as a copy of a typical ' + kind.toLowerCase() + ' from the game, named "New ' + kind.toLowerCase() + '": change what you like. Letters, digits and _ only.');
  if (!edid) return;
  const got = await post('/api/record/blank', {type, edid, name: 'New ' + kind.toLowerCase()});
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  if (S.kind !== type && typeof showKind === 'function') await showKind(type);
  await objectsChanged(got.key);
  if (typeof openPanel === 'function') openPanel('record');
  await showRecord(got.key);
  toast('New ' + kind.toLowerCase() + ' ' + edid + ', started from the game\'s ' + got.from_edid);
}
// the + button beside the filter, there for kinds New can make
let newSync = null;
(() => {
  const f = $('obj-filter'); if (!f) return;
  f.insertAdjacentHTML('afterend', `<button id="obj-new" title="New record of this kind">${icon('plus')}<span>New</span></button>`);
  $('obj-new').onclick = () => newRecord(S.kind);
  const sync = newSync = () => {
    const ok = newKindOk(S.kind), b = $('obj-new');
    b.disabled = !ok;
    b.title = ok ? 'New ' + otLabel(S.kind).name + '…' : S.kind ? 'New isn\'t offered for this kind: Duplicate one instead' : 'Choose a kind of record first';
  };
  const _kind = showKind;
  showKind = async function(type){ const r = await _kind.apply(this, arguments); sync(); return r; };
  sync();
  get('/api/state').then(sync).catch(() => {});
  // (right-click below the rows: New there too)
  $('obj-list').addEventListener('contextmenu', e => {
    if (e.target.closest('tr.row') || e.defaultPrevented) return;
    const n = newEntry(); if (!n) return;
    e.preventDefault(); cmShow(e, [n]);
  });
  const edit = MENUS.find(m => m[0] === 'Edit');
  if (edit){
    const at = edit[1].findIndex(x => x.label === 'Duplicate');
    edit[1].splice(at >= 0 ? at + 1 : edit[1].length, 0, {label: 'New record…', run: () => newRecord(S.kind), off: () => !newKindOk(S.kind)});
  }
})();

// ---------- conditions ("only when"): the game's own functions, read from SkyrimSE.exe by the server ----------
// Each row: function, its parameters, what it runs on, the comparison, the value (or a global), and how it joins the
// next row (AND / OR: the game reads OR as "this or the next"). A form parameter takes the record picked in the
// Object Window; one that's a reference also takes the thing selected in the Render Window.
let CONDS = null;
const condMeta = () => CONDS || (CONDS = get('/api/conditions').then(m => (m.byI = new Map(m.functions.map(f => [f.i, f])), m.formSet = new Set(m.form), m)));
const AV_NAMES = ['Aggression', 'Confidence', 'Energy', 'Morality', 'Mood', 'Assistance', 'One-handed', 'Two-handed', 'Archery',
  'Block', 'Smithing', 'Heavy armor', 'Light armor', 'Pickpocket', 'Lockpicking', 'Sneak', 'Alchemy', 'Speech', 'Alteration',
  'Conjuration', 'Destruction', 'Illusion', 'Restoration', 'Enchanting', 'Health', 'Magicka', 'Stamina', 'Heal rate',
  'Magicka rate', 'Stamina rate', 'Speed', 'Inventory weight', 'Carry weight', 'Critical chance', 'Melee damage',
  'Unarmed damage', 'Mass', 'Voice points', 'Voice rate', 'Damage resist', 'Poison resist', 'Fire resist', 'Shock resist',
  'Frost resist', 'Magic resist', 'Disease resist'];
const REF_KINDS = new Set([0x04, 0x06]);
function pickForm(refOk){
  if (refOk && W.sel && W.sel.length === 1){
    const t = W.sel[0].userData.thing;
    if (t.key.includes(':')) return {key: t.key, name: t.name || t.base};
    toast('Save first: a thing placed since the last Save has no form ID yet'); return null;
  }
  return needPicked();
}
async function condEditor(el, conds, save){
  const m = await condMeta();
  const fnOpts = sel => m.functions.map(f => `<option value="${f.i}" ${f.i === sel ? 'selected' : ''} title="${esc(f.help || '')}">${esc(f.name)}</option>`).join('');
  const opt = (pairs, v) => pairs.map(([k, l]) => `<option value="${k}" ${k === v ? 'selected' : ''}>${esc(l)}</option>`).join('');
  const formCell = (v, at, refOk) => {
    const k = Array.isArray(v) ? v[0] : '', nm = Array.isArray(v) ? (v[1] || v[0]) : (v ? '#' + v : '');
    return `<span class="rp-cf">${k ? `<a data-go="${esc(k)}" title="${esc(k)}">${esc(nm)}</a>` : nm ? esc(nm) : '<em>none</em>'}` +
      `<button class="ib" data-pick="${at}" data-ref="${refOk ? 1 : ''}" title="Use the record picked in the Object Window${refOk ? ' (or the thing selected in the Render Window)' : ''}">${icon('pin')}</button></span>`;
  };
  const param = (d, k) => {
    const kind = d.kinds[k], at = 'p' + (k + 1), v = d[at];
    if (kind === undefined) return '';
    if (m.formSet.has(kind)) return formCell(v, at, REF_KINDS.has(kind));
    if (kind === 0x05) return `<select data-f="${at}">${opt(AV_NAMES.map((n, i) => [i, n]), v)}${v >= AV_NAMES.length ? `<option selected value="${v}">#${v}</option>` : ''}</select>`;
    if (kind === 0x12) return `<select data-f="${at}">${opt([[0, 'Male'], [1, 'Female']], v)}</select>`;
    if (kind === 0x08) return `<select data-f="${at}">${opt([[88, 'X'], [89, 'Y'], [90, 'Z']], v)}</select>`;
    if (kind === 76) return `<span class="rp-vm"><input data-s="cis${k + 1}" value="${esc(d['cis' + (k + 1)] || '')}" placeholder="VM variable name" title="Exact script variable name, or ::PropertyName_var for an Auto property"></span>`;
    if (kind === 0x00) return `<input data-s="cis${k + 1}" value="${esc(d['cis' + (k + 1)] || '')}" placeholder="text">`;
    return `<input type="number" data-f="${at}" value="${Array.isArray(v) ? 0 : v}">`;
  };
  // (one condition a block that wraps: the function on its own line, then what it's given, then the comparison)
  const pname = (d, k) => esc(((m.byI.get(d.fn) || {}).pnames || [])[k] || '');
  const rowHtml = (d, j) => `<div class="rp-cond" data-j="${j}">` +
    `<div class="rp-cl"><select data-f="fn" class="rp-fn" title="${esc((m.byI.get(d.fn) || {}).help || 'Function')}">${m.byI.has(d.fn) ? '' : `<option selected value="${d.fn}">${esc(d.name)}</option>`}${fnOpts(d.fn)}</select>` +
    `<button class="ib" data-act="rm" title="Take it out">${icon('x')}</button></div>` +
    (d.kinds.length ? `<div class="rp-cl">${[0, 1].filter(k => d.kinds[k] !== undefined).map(k => `<label title="${pname(d, k)}"><em>${pname(d, k)}</em>${param(d, k)}</label>`).join('')}</div>` : '') +
    `<div class="rp-cl"><label title="What it's asked of"><em>on</em><select data-f="run">${opt(m.run.map((n, i) => [i, n]), d.run)}</select></label>${d.run === 2 ? formCell(d.ref, 'ref', true) : ''}` +
    `<select data-f="op" title="Comparison">${opt(m.ops.map((n, i) => [i, n]), d.op)}</select>` +
    (d.glob !== undefined ? `<span class="rp-cf">${formCell(d.glob, 'glob', false)}<button class="ib" data-act="num" title="A number instead">${icon('x')}</button></span>` :
      `<span class="rp-cf"><input type="number" step="any" data-f="value" value="${+(+d.value).toPrecision(7)}" title="Value"><button class="ib" data-pick="glob" title="Compare with the global picked in the Object Window">G</button></span>`) +
    `<select data-f="or" title="How it joins the next one (OR: this or the next)">${opt([[0, 'and'], [1, 'or']], d.or ? 1 : 0)}</select></div></div>`;
  el.innerHTML = conds.map(rowHtml).join('') + `<button class="rp-add" data-act="add">${icon('plus')} Add a condition</button>`;
  const copy = () => JSON.parse(JSON.stringify(conds));
  const change = (j, fn) => { const c = copy(); fn(c[j]); save(c); };
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  const byQuest = new Map();
  for (const tr of el.querySelectorAll('.rp-cond')){
    const j = +tr.dataset.j;
    const row = conds[j], vm = tr.querySelector('.rp-vm');
    if (row.fn === 629 && vm) {
      const quest = Array.isArray(row.p1) && row.p1[0];
      const tip = document.createElement('small');
      vm.append(tip);
      tip.textContent = quest ? 'Reading quest scripts…' : 'Pick a quest first.';
      if (quest) {
        if (!byQuest.has(quest)) byQuest.set(quest, get('/api/quest/variables?key=' + encodeURIComponent(quest)));
        byQuest.get(quest).then(result => {
          if (!el.contains(tr)) return;
          const options = result.variables || [], input = vm.querySelector('input');
          tip.textContent = result.error || (result.missing?.length ? 'Source unavailable for ' + result.missing.join(', ') :
            options.length ? '' : 'No conditional variables found. Check the attached script and declaration.');
          if (!options.length) return;
          const select = document.createElement('select');
          select.add(new Option('Enter VM name manually…', ''));
          for (const v of options) select.add(new Option(v.name + ' · ' + v.type + ' · ' + v.script, v.vm));
          const current = options.find(v => v.vm.toLowerCase() === input.value.toLowerCase());
          select.value = current?.vm || '';
          vm.prepend(select);
          input.hidden = !!current;
          select.onchange = () => {
            if (!select.value) { input.hidden = false; input.focus(); return; }
            change(j, d => { d.cis2 = select.value; });
          };
          const value = tr.querySelector('input[data-f="value"]');
          if (current?.type === 'bool' && value && [0, 1].includes(row.value)) {
            const bool = document.createElement('select');
            bool.add(new Option('False', '0')); bool.add(new Option('True', '1'));
            bool.value = String(row.value);
            bool.onchange = () => change(j, d => { d.value = Number(bool.value); });
            value.replaceWith(bool);
          }
        }).catch(() => { tip.textContent = 'Could not read the quest scripts. Enter the VM name manually.'; });
      }
    }
    for (const x of tr.querySelectorAll('[data-f]')) x.onchange = () => change(j, d => {
      const f = x.dataset.f, v = x.value;
      if (f === 'fn'){
        const fn = m.byI.get(+v); d.fn = +v; d.name = fn.name; d.kinds = fn.params;
        for (const k of [0, 1]){ const kd = fn.params[k]; d['p' + (k + 1)] = kd !== undefined && m.formSet.has(kd) ? ['', ''] : 0; delete d['cis' + (k + 1)]; if (kd === 0) d['cis' + (k + 1)] = ''; }
      } else if (f === 'or') d.or = v === '1';
      else if (f === 'value') d.value = parseFloat(v) || 0;
      else if (f === 'run'){ d.run = +v; d.ref = +v === 2 ? ['', ''] : 0; }
      else d[f] = parseInt(v) || 0;
    });
    for (const x of tr.querySelectorAll('[data-s]')) x.onchange = () => change(j, d => { d[x.dataset.s] = x.value; });
    for (const b of tr.querySelectorAll('[data-pick]')) b.onclick = () => {
      const p = pickForm(!!b.dataset.ref); if (!p) return;
      change(j, d => {
        const at = b.dataset.pick;
        if (d.fn === 629 && at === 'p1' && d.p1?.[0] !== p.key) { delete d.cis2; d.p2 = 0; }
        d[at] = [p.key, p.name]; if (at === 'glob') delete d.value;
      });
    };
    for (const b of tr.querySelectorAll('[data-act]')) b.onclick = () => {
      if (b.dataset.act === 'rm') return save(copy().filter((_x, i) => i !== j));
      if (b.dataset.act === 'num') change(j, d => { delete d.glob; d.value = 0; });
    };
  }
  el.querySelector('[data-act=add]').onclick = () => {
    const fn = m.byI.get(72) || m.functions[0];          // (GetIsID: the commonest start)
    save(copy().concat([{fn: fn.i, name: fn.name, kinds: fn.params, op: 0, value: 1, run: 0, p1: ['', ''], p2: 0, ref: 0, p3: -1, or: false, flags: 0}]));
  };
}

// ---------- conflicts: who changes a record, and every version side by side (server record_versions) ----------
async function versionsCard(key, r){
  const body = $('rec-body');
  if (!r || !r.versions || r.versions.length < 2) return;
  const head = body.querySelector('.rc-s');
  // (one line of files, replaced on a redraw: it sits after .rc-s, so looking inside it never found it and every redraw
  // after a Save added another; a tester, 5 Dec 2026)
  for (const old of body.querySelectorAll('.rc-vers')) old.remove();
  if (head){
    const s = document.createElement('div');
    s.className = 'rc-vers';
    // (which file wins and which lose, and which is yours: the active file)
    const act = (S.state && S.state.active || '').toLowerCase(), n = r.versions.length;
    s.innerHTML = `${icon('layers')} ${r.versions.map((p, i) => `<span class="${i === n - 1 ? 'rv-win' : 'rv-lose'}${p.toLowerCase() === act ? ' rv-mine' : ''}" ` +
      `title="${i === n - 1 ? 'Wins: the game uses this version' : 'Loses: a later file changes it again'}${p.toLowerCase() === act ? ' (your active file)' : ''}">${esc(p)}` +
      `${i === n - 1 ? '<span class="rv-tag">wins</span>' : ''}${p.toLowerCase() === act && i < n - 1 ? '<span class="rv-tag">yours</span>' : ''}</span>`).join(' → ')}`;
    head.after(s);
  }
  let card = body.querySelector('.ver-card');
  if (!card){
    card = document.createElement('details');
    card.className = 'card ver-card';
    const raw = body.querySelector('details.card:not(.ver-card)');
    raw ? body.insertBefore(card, raw) : body.appendChild(card);
    card.ontoggle = () => { if (card.open && !card.dataset.done) fill(); };
  }
  card.innerHTML = `<summary><h5>${icon('layers')}Versions <em>${r.versions.length} files</em></h5></summary><div class="cb">Reading…</div>`;
  const fill = async () => {
    const v = await get('/api/record/versions?key=' + encodeURIComponent(key));
    if (v.error) return;
    card.dataset.done = '1';
    const only = localStorage.getItem('skyforge-ver-only') !== '0';
    const rows = v.rows.filter(x => !only || x.differs);
    card.querySelector('.cb').innerHTML = `<label class="ver-only"><input type="checkbox" ${only ? 'checked' : ''}> Only what differs</label>` +
      `<div class="ver-wrap"><table class="ver"><tr><th></th>${v.plugins.map((p, i) => `<th class="${i === v.plugins.length - 1 ? 'win' : ''}" title="${esc(p)}">${esc(p)}</th>`).join('')}</tr>` +
      rows.map(x => `<tr class="${x.differs ? 'diff' : ''}"><td class="lab" title="${esc(x.label)}">${esc(x.label)}</td>` +
        x.values.map((val, i) => `<td class="${i && val !== x.values[i - 1] ? 'chg' : ''}${i === x.values.length - 1 ? ' win' : ''}" title="${esc(val)}">${esc(val)}</td>`).join('') + `</tr>`).join('') +
      (rows.length ? '' : `<tr><td colspan="${v.plugins.length + 1}" class="empty-note">Every file has it the same.</td></tr>`) + `</table></div>`;
    card.querySelector('.ver-only input').onchange = e => { localStorage.setItem('skyforge-ver-only', e.target.checked ? '1' : '0'); card.dataset.done = ''; fill(); };
  };
}
let VC_SHOWN = 0;
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    if (!key || key.startsWith('+')) return;
    const k = thing && thing.bkey && thing.bkey !== key && !key.includes(':') ? thing.bkey : key;
    const n = ++VC_SHOWN;
    let r;
    try { r = await get('/api/record?key=' + encodeURIComponent(k)); } catch (e) { return; }
    if (n === VC_SHOWN) versionsCard(k, r);       // (only for the record still shown: a slower answer for the one before
  };                                              // had put its files under the next record's name)
}

// the CK's keys over the Object Window's list (the CK audit, 2 Dec 2026): Insert = New, Delete = delete (a record of
// your own goes; one of the load order is marked deleted in the plugin, 4 Dec 2026), F1 = Use Info of the record marked in the list, F2 = rename it
addEventListener('keydown', e => {
  const list = $('obj-list');
  if (!list || !list.matches(':hover') || typing(e) || document.querySelector('.dlg-back') || e.ctrlKey || e.altKey || e.metaKey) return;
  const tr = list.querySelector('tr.row.on'), key = tr && tr.dataset.key;
  if (e.key === 'Insert'){ e.preventDefault(); e.stopPropagation(); newRecord(S.kind); }
  else if (e.key === 'Delete' && key){
    e.preventDefault(); e.stopPropagation();
    deleteRecord(key).catch(fail);
  } else if (e.key === 'F1' && key && typeof useInfo === 'function'){ e.preventDefault(); e.stopPropagation(); useInfo(key); }
  else if (e.key === 'F2' && tr){ e.preventDefault(); e.stopPropagation(); renameInList(tr); }
}, true);

// Rename in place (CK parity: the Object Window's editor ID edited in the list, F2 or right-click › Rename): Enter
// keeps it, Esc goes back. A record from another file asks first, as the Record panel does: rename it in your plugin
// (an override) or make a new record with that name.
function renameInList(tr){
  const td = tr.cells[0], key = tr.dataset.key, was = td.textContent;
  if (td.querySelector('input')) return;
  td.innerHTML = `<input class="ow-ren mono" spellcheck="false" value="${esc(was)}">`;
  const i = td.querySelector('input');
  i.focus(); i.select();
  let gone = false;
  const done = async keep => {
    if (gone) return; gone = true;
    const v = i.value.trim();
    td.textContent = was;
    if (keep && v && v !== was) await renameRecord(key, v, was, tr);
  };
  i.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') done(true); else if (e.key === 'Escape') done(false); };
  i.onclick = e => e.stopPropagation();
  i.onblur = () => done(true);
}
async function renameRecord(key, edid, was, tr){
  if (!/^[A-Za-z0-9_]{1,200}$/.test(edid)) return fail('An editor ID is letters, digits and _ only.');
  const r = key.startsWith('+R') ? null : await get('/api/record?key=' + encodeURIComponent(key)).catch(() => null);
  if (r && r.plugin && S.state && r.plugin !== S.state.active){
    const how = await dialog({title: 'Rename ' + (was || key) + '?', width: 500,
      body: `<p>${esc(was || key)} comes from ${esc(r.plugin)}. Make a new record called <b>${esc(edid)}</b> (the game's stays as it is), or rename this one in your plugin?</p>` +
        `<p class="note">Renaming changes only the editor ID; the game itself goes by form ID, but some mods and tools look things up by editor ID.</p>`,
      buttons: [['Cancel', null], ['Rename this one', 'rename'], ['New record', 'new', true]]});
    if (!how) return;
    if (how === 'new'){
      const made = await post('/api/record/new', {from: key, set: {EDID: edid}});
      if (made.error) return fail(made.error);
      showEdits(made.edits);
      if (S.kind) await showKind(S.kind);
      return showRecord(made.key);
    }
  }
  const got = await post('/api/record/edit', {key, set: {EDID: edid}, label: 'Rename ' + (was || key)});
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  if (tr && tr.isConnected) tr.cells[0].textContent = edid, tr.cells[0].title = edid;
  if (typeof RECH !== 'undefined' && RECH.now && RECH.now.key === key) showRecord(key);
  toast('Renamed ' + (was || key) + ' to ' + edid + ': one Undo', 'ok');
}
{
  const _rec = recordEntries;
  recordEntries = (key, edid) => {
    const E = _rec(key, edid);
    const tr = [...$('obj-list').querySelectorAll('tr.row')].find(t => t.dataset.key === key);
    if (tr) E.splice(2, 0, {label: 'Rename', icon: 'record', key: 'F2', run: () => renameInList(tr)});
    return E;
  };
}

// the record header's flags (CK parity, 3 Dec 2026): the ones the kind has (schema.BASE_FLAGS, xEdit's lists), each a
// tick, one Undo each
RP_KINDS.rflags = (el, f, r, send1) => {
  el.innerHTML = `<div class="rp-flags">${f.list.map(([b, l, t]) => `<label title="${esc(t || l)}"><input type="checkbox" data-bit="${b}" ${f.value & (2 ** b) ? 'checked' : ''}>${esc(l)}</label>`).join('')}</div>`;
  for (const c of el.querySelectorAll('input[data-bit]')) c.onchange = () => {
    const bit = 2 ** +c.dataset.bit;
    const v = c.checked ? (f.value | bit) >>> 0 : (f.value & ~bit) >>> 0;
    send1({_rflags: v}, (c.parentNode.textContent.trim()) + (c.checked ? ' on' : ' off'));
  };
};

// Gameplay › Default objects… (the Creation Kit's Gameplay › Default Objects): the game's default object slots, merged over
// the load order as the game merges them, in the Record panel
async function defaultObjectsOpen(){
  const d = await get('/api/find?q=&types=DOBJ&limit=5').catch(() => []);
  const k = (d || [])[0] && d[0].key || 'Skyrim.esm:000031';
  openPanel('record'); showRecord(k);
}
{
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  const at = edit.findIndex(x => x && x.label === 'Preferences…');
  edit.splice(at >= 0 ? at : edit.length, 0, {label: 'Default objects…', run: defaultObjectsOpen});
}

// Several records at once (CK parity, 3 Dec 2026): Ctrl+click adds or takes a row, Shift+click the rows between;
// dragging one of the marked rows into the Render Window places them all where it's dropped, side by side across
// the view, as one Undo.
const OWM = {anchor: null};
$('obj-list').addEventListener('click', e => {
  const tr = e.target.closest('tr.row');
  if (!tr) return;
  if (!(e.ctrlKey || e.shiftKey)){ OWM.anchor = tr; return; }
  e.stopPropagation(); e.preventDefault();
  const rows = [...$('obj-list').querySelectorAll('tr.row')];
  if (e.shiftKey && OWM.anchor && OWM.anchor.isConnected){
    const a = rows.indexOf(OWM.anchor), b = rows.indexOf(tr);
    if (!e.ctrlKey) for (const r of rows) r.classList.remove('on');
    for (let k = Math.min(a, b); k <= Math.max(a, b); k++) rows[k].classList.add('on');
  } else {
    tr.classList.toggle('on');
    OWM.anchor = tr;
  }
  const n = $('obj-list').querySelectorAll('tr.row.on').length;
  if (n > 1) toast(n + ' marked: drag one of them into the view to place them all');
}, true);
$('obj-list').addEventListener('dragstart', e => {
  const tr = e.target.closest && e.target.closest('tr.row');
  const on = [...$('obj-list').querySelectorAll('tr.row.on')];
  if (tr && on.length > 1 && on.includes(tr)) e.dataTransfer.setData('text/x-folab-many', JSON.stringify(on.map(r => r.dataset.key)));
}, true);
{
  const _drop = W.onDropItem;
  W.onDropItem = async (key, e) => {
    const many = e && e.dataTransfer ? e.dataTransfer.getData('text/x-folab-many') : '';
    const keys = many ? JSON.parse(many) : null;
    if (!keys || keys.length < 2) return _drop(key, e);
    if (!S.openCell){ toast('Open a place first: double-click it in the Cell View'); return; }
    const h = hitThing(e);
    if (!h){ toast('Drop them onto something in the view: they land where it touches'); return; }
    // (side by side across the view, 128 apart, the middle one where the mouse let go)
    const right = new T.Vector3(Math.sin(W.yaw), -Math.cos(W.yaw), 0);
    const items = keys.map((k, i) => {
      const at = h.point.clone().addScaledVector(right, (i - (keys.length - 1) / 2) * 128);
      return {base: k, p: [at.x, at.y, at.z, 0, 0, 0].map(v => Math.round(v * 100) / 100), s: 1};
    });
    const r = await send('/api/place', {label: 'Place ' + keys.length, cell: S.openCell, items});
    await refresh(r.keys);
    toast('Placed ' + (r.keys || []).length + ': one Undo', 'ok');
  };
}
