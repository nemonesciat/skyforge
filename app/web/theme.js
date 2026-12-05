// (classList.toggle(name, force): a force that's undefined or null FLIPS the class instead of setting it, so a setting
// never stored ("tabs" on the left dock) hid the left dock's title bars on every other redraw (2 Dec 2026). Here any
// force given counts as on or off, for every script of the page)
(() => {
  const t = DOMTokenList.prototype.toggle;
  DOMTokenList.prototype.toggle = function(token, force){ return arguments.length > 1 ? t.call(this, token, !!force) : t.call(this, token); };
})();
// ---------- themes: a few looks of the North, High Contrast, and your own ----------
// Each theme is a handful of colours; everything on the page (and the line icons) takes them from CSS variables.
// Chosen in View > Theme or Preferences; kept in this browser. Loaded first, so the page never flashes another look.
const THEMES = {
  frost:     {name: 'Frost', bg: '#0c1116', panel: '#121920', panel2: '#18212a', line: '#243039', line2: '#33424e',
              text: '#dde6ee', muted: '#8597a6', accent: '#8ec0e4', accent2: '#cfe6f7', gold: '#c9a560', view: '#0a0e12'},
  ember:     {name: 'Ember', bg: '#110d0b', panel: '#18120f', panel2: '#201813', line: '#33261d', line2: '#47352a',
              text: '#efe3d6', muted: '#a8927f', accent: '#e8955a', accent2: '#ffd0a8', gold: '#e3b35c', view: '#0d0a08'},
  stone:     {name: 'Nord Stone', bg: '#111312', panel: '#181b19', panel2: '#1f2320', line: '#2c312d', line2: '#3d443e',
              text: '#e1e5df', muted: '#939b91', accent: '#9fbf8f', accent2: '#d6ebc9', gold: '#c4ab6b', view: '#0d0f0e'},
  parchment: {name: 'Parchment', bg: '#e9e1d0', panel: '#f3ecdd', panel2: '#e6dcc7', line: '#d2c5aa', line2: '#bcae91',
              text: '#2b241a', muted: '#6e6250', accent: '#8a4f1c', accent2: '#5b3210', gold: '#9a6e1e', view: '#b9b2a4', light: true},
  contrast:  {name: 'High Contrast', bg: '#000000', panel: '#050505', panel2: '#101010', line: '#5a5a5a', line2: '#9a9a9a',
              text: '#ffffff', muted: '#d0d0d0', accent: '#ffd400', accent2: '#ffffff', gold: '#ffd400', view: '#000000'},
};
const THEME_KEYS = ['bg', 'panel', 'panel2', 'line', 'line2', 'text', 'muted', 'accent', 'accent2', 'gold', 'view'];

function themePrefs(){
  try { return JSON.parse(localStorage.getItem('skyforge-theme')) || {}; } catch (e) { return {}; }
}
function themeOf(p){
  p = p || themePrefs();
  return p.theme === 'own' && p.own ? Object.assign({}, THEMES.frost, p.own, {name: 'Your own'}) : THEMES[p.theme] || THEMES.frost;
}
function mix(a, b, t){
  const h = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16));
  const x = h(a), y = h(b);
  return '#' + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, '0')).join('');
}
function applyTheme(p){
  p = p || themePrefs();
  const t = themeOf(p), r = document.documentElement.style;
  for (const k of THEME_KEYS) r.setProperty('--' + k, t[k]);
  r.setProperty('--sel', mix(t.panel, t.accent, t.light ? 0.22 : 0.26));
  r.setProperty('--hover', mix(t.panel, t.text, t.light ? 0.06 : 0.05));
  r.setProperty('--accent-dim', mix(t.panel, t.accent, 0.45));
  r.setProperty('--fs', (p.size || 13) + 'px');
  // (Papyrus in colour, papyrus.js: the theme's own accent for keywords, gold for types; strings, numbers and function
  // names in hues mixed toward the theme's text so they sit with it, darker on a light theme)
  const L = !!t.light;
  r.setProperty('--syn-kw', t.accent);
  r.setProperty('--syn-type', t.gold);
  r.setProperty('--syn-def', t.accent2);
  r.setProperty('--syn-fn', mix(t.text, L ? '#1f5fa8' : '#8fc7ff', 0.55));
  r.setProperty('--syn-str', mix(t.text, L ? '#2e7d32' : '#a5d6a7', 0.7));
  r.setProperty('--syn-num', mix(t.text, L ? '#ad1457' : '#f4a3c4', 0.65));
  r.setProperty('--syn-com', t.muted);
  document.documentElement.classList.toggle('light', !!t.light);
  document.documentElement.classList.toggle('calm', !!p.calm);
  if (typeof W !== 'undefined' && W.scene) W.scene.background = new THREE.Color(t.view);
}
function setTheme(change){
  const p = Object.assign(themePrefs(), change);
  localStorage.setItem('skyforge-theme', JSON.stringify(p));
  applyTheme(p);
}
// (world.js asks for the 3D view's background with this)
function thView3d(){ return themeOf().view; }
applyTheme();
