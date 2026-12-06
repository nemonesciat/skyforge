// ---------- Texture report (right-click a thing › Texture report; viewserve.texture_report) ----------
// A tester's rocks and leaves drew black on Linux with a texture mod (6 Dec 2026) and nothing here could see why: the
// cause was in their files and their graphics. One thing's report says, per part, which texture, where it comes from
// (an MO2 mod by its folder, or the archive), its format and size as stored and as sent, the average colour Skyforge
// decodes (black there = decoding; fine there but black on screen = the graphics side), what the page made of it, the
// mesh's shading colours, and the graphics renderer and its limits. Copy puts it on the clipboard to send.
async function textureReport(key){
  const g = W.byKey.get(key);
  if (!g) return fail('Select one thing first');
  const t = g.userData.thing;
  const gl = W.ren.getContext ? W.ren.getContext() : null;
  const dbg = gl && gl.getExtension('WEBGL_debug_renderer_info');
  const env = gl ? {renderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
    maxTexture: gl.getParameter(gl.MAX_TEXTURE_SIZE), s3tc: !!W.ren.extensions.get('WEBGL_compressed_texture_s3tc'),
    decodedBySkyforge: !!W.plainTex, webgl2: !!(W.ren.capabilities && W.ren.capabilities.isWebGL2)} : {renderer: 'no WebGL'};
  const parts = [];
  g.traverse(o => {
    if (!o.isMesh) return;
    const m = o.material || {}, map = m.map, col = o.geometry && o.geometry.getAttribute('color');
    let shade = null;
    if (col){ const a = col.array, n = col.itemSize; let s = [0, 0, 0]; for (let i = 0; i < col.count; i++) for (let k = 0; k < 3; k++) s[k] += a[i * n + k]; shade = s.map(v => +(v / col.count).toFixed(2)); }
    parts.push({tex: (m.userData || {}).tex || '', arrived: !!map, size: map && map.image ? map.image.width + 'x' + map.image.height : null,
      levels: map && map.mipmaps ? map.mipmaps.length : null, format: map ? map.format : null,
      colour: m.color ? m.color.getHexString() : null, shade, alpha: m.alphaTest ? 'test ' + m.alphaTest : m.transparent ? 'blend' : 'opaque',
      vertexAlpha: !!m.vertexAlphas});
  });
  const paths = [...new Set(parts.map(p => p.tex).filter(Boolean))];
  let server = {textures: []};
  try { server = await get('/api/texreport?paths=' + encodeURIComponent(paths.join(';'))); } catch (e) {}
  const by = Object.fromEntries((server.textures || []).map(x => [x.path, x]));
  const lines = [`Skyforge ${S.state && S.state.version || ''} texture report: ${t.base || ''} (${t.key}), model ${t.model || 'none'}`,
    `Graphics: ${env.renderer}; largest texture ${env.maxTexture}; S3TC ${env.s3tc ? 'yes' : 'NO'}${env.decodedBySkyforge ? ' (Skyforge decodes them)' : ''}; WebGL ${env.webgl2 ? 2 : 1}`];
  parts.forEach((p, n) => {
    const s = by[p.tex] || {};
    lines.push(`Part ${n + 1}: ${p.tex || '(no texture)'}`);
    if (s.from) lines.push(`  from: ${s.from}`);
    if (s.stored) lines.push(`  stored: ${s.stored.format} ${s.stored.w}x${s.stored.h}, ${s.stored.mips} levels, ${s.stored.bytes} bytes${s.stored.dx10 ? ', DX10 header' : ''}`);
    if (s.sent) lines.push(`  sent: ${typeof s.sent === 'string' ? s.sent : `${s.sent.format} ${s.sent.w}x${s.sent.h}, ${s.sent.mips} levels`}`);
    if (s.average) lines.push(`  decoded here, average RGBA: ${Array.isArray(s.average) ? s.average.join(', ') : s.average}`);
    if (s.error) lines.push(`  error: ${s.error}`);
    lines.push(`  in the page: ${p.arrived ? 'arrived ' + p.size + ', ' + p.levels + ' levels, format ' + p.format : 'NO texture on it'}; colour #${p.colour}; ${p.alpha}${p.vertexAlpha ? ', corner alpha' : ''}${p.shade ? '; shading colours ' + p.shade.join(', ') : ''}`);
  });
  const text = lines.join('\n');
  const body = document.createElement('div');
  body.innerHTML = `<pre class="texrep">${esc(text)}</pre><p class="note">Copy it and send it with a picture of what you see: it says where the picture comes from and what happens to it on the way to the screen.</p>`;
  const st = document.createElement('style'); st.textContent = '.texrep{white-space:pre-wrap;font-size:11.5px;max-height:55vh;overflow:auto;background:var(--bg);border:1px solid var(--line);border-radius:5px;padding:8px;margin:0}';
  body.appendChild(st);
  if (await dialog({title: 'Texture report', body, width: 640, buttons: [['Copy', true, true], ['Close', false]]})) copyText(text, 'the texture report');
}

// View › Decode textures in Skyforge: every texture sent as a plain picture (Skyforge decodes DXT too), so the graphics
// card never gets a compressed one: some drivers refuse a mod's large or oddly sized compressed texture and draw it solid
// black (a tester on Linux, 6 Dec 2026). Slower to load a place; off by default; remembered.
function setPlainTextures(on){
  localStorage.setItem('skyforge-plaintex', on ? '1' : '0');
  W.plainTex = on || !(W.ren.extensions && W.ren.extensions.get('WEBGL_compressed_texture_s3tc'));
  W.tex = {}; W.mats = {}; W.models = {};
  if (typeof viewRefresh === 'function') viewRefresh();
  else if (S.openCell) openCellView(S.openCell);
  toast(on ? 'Skyforge decodes every texture now (slower; for graphics that draw textures black)' : 'Textures sent as the files have them again');
}
{
  if (localStorage.getItem('skyforge-plaintex') === '1') W.plainTex = true;
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.push({label: 'Decode textures in Skyforge', checked: () => localStorage.getItem('skyforge-plaintex') === '1',
    run: () => setPlainTextures(localStorage.getItem('skyforge-plaintex') !== '1')});
}
{
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const ts = selThingsNow();
    if (ts.length === 1) E.push({label: 'Texture report', icon: 'info', group: 'View', run: () => textureReport(ts[0].key).catch(fail)});
    return E;
  };
}
