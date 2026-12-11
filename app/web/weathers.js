// Weathers of one's own (weatherserve.py; 10 Dec 2026, the owner on Black Marsh: the white haze "should give way to
// something a little more foreboding"): a weather's Record panel and its Object Window right-click get Make a
// variant…: a name, a tint colour and how much of it, darker or lighter, fog nearer or further, then a new weather
// with its sky, fog, light, clouds and water colours turned that way at every time of day (one Undo). Sky and time
// (Shift+K) shows any weather to compare.
async function weatherVariant(key, edid){
  const body = document.createElement('div');
  body.className = 'wv';
  const base = (edid || 'Weather').replace(/(Copy\d*)+$/, '');
  body.innerHTML = `<label class="wv-r"><span>Name</span><input class="wv-name mono" spellcheck="false" value="${esc(base + 'Variant')}"></label>` +
    `<label class="wv-r" title="The colour every sky, fog, light and cloud colour turns toward, each keeping its own brightness"><span>Tint</span><input class="wv-tint" type="color" value="#6f7a4a"></label>` +
    `<label class="wv-r" title="How far the colours turn toward the tint"><span>Amount</span><input class="wv-amount" type="range" min="0" max="100" value="45"><em></em></label>` +
    `<label class="wv-r" title="Darker below 100, lighter above"><span>Brightness</span><input class="wv-dark" type="range" min="30" max="150" value="85"><em></em></label>` +
    `<label class="wv-r" title="Fog distances: below 100 the fog comes nearer and thicker"><span>Fog distance</span><input class="wv-fog" type="range" min="20" max="200" value="70"><em></em></label>` +
    `<div class="note">The sun, stars and glare keep theirs; rain, clouds and sounds come with the copy.</div>`;
  const show = () => body.querySelectorAll('input[type=range]').forEach(i => { i.nextElementSibling.textContent = i.value + '%'; });
  body.addEventListener('input', show);
  show();
  const ok = await dialog({title: 'Make a variant of ' + (edid || 'this weather'), body, width: 380,
                           buttons: [['Cancel', null], ['Make it', true, true]]});
  if (!ok) return;
  const v = c => +body.querySelector(c).value;
  const d = await busy('Making a weather', () => post('/api/weather/variant', {
    from: key, edid: body.querySelector('.wv-name').value.trim(), tint: body.querySelector('.wv-tint').value,
    amount: v('.wv-amount') / 100, dark: v('.wv-dark') / 100, fog: v('.wv-fog') / 100}));
  if (d.error) return toast(d.error, 'err');
  if (typeof showEdits === 'function') showEdits(d.edits);
  toast('Made a new weather: give it to a world through World properties › Climate, or a region.');
  if (typeof showRecord === 'function') showRecord(d.key);
}

(function(){
  const _plain = recordPlain;
  recordPlain = function(box, r){
    const out = _plain(box, r);
    if (r && r.type === 'WTHR' && !r.bare){
      const acts = box.querySelector('.rp-acts');
      if (acts && !acts.querySelector('[data-act="wvar"]')){
        const b = document.createElement('button');
        b.dataset.act = 'wvar';
        b.title = 'A new weather of your own: this one with its colours turned toward a tint, darker or lighter, its fog nearer or further';
        b.innerHTML = icon('sun') + ' Make a variant…';
        b.onclick = e => { e.stopPropagation(); const ed = (r.plain.find(f => f.path === 'EDID') || {}).value; weatherVariant(r.key, ed); };
        acts.insertBefore(b, acts.children[1] || null);
      }
    }
    return out;
  };
  if (typeof recordEntries === 'function'){
    const _rec = recordEntries;
    recordEntries = function(key, edid){
      const out = _rec(key, edid);
      if (S.kind === 'WTHR') out.push({label: 'Make a weather variant…', icon: 'sun', run: () => weatherVariant(key, edid)});
      return out;
    };
  }
})();
