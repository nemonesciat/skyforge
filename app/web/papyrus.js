// ---------- Papyrus in colour (a tester, 5 Dec 2026: "script editors having color coded syntax will be nice"; the owner:
// before 1.0) ----------
// Every code box (the Scripts window's .sc-ta, the fragment boxes .qf-ta of quests, responses, perks, packages) keeps
// its own <textarea>: typing, Undo, selection, Tab, Ctrl+S, F7 and the error jumps work as before. Its text is drawn
// see-through and a coloured copy lies over it, letting clicks through (pre.pap-hl, same font, padding, tabs and scroll;
// the box's own background, caret and selection show beneath), redrawn once a frame
// at most while typing. Colours come from the theme (theme.js --syn-*). Boxes are found as they appear (a watcher on the
// page), so the scripts that make them needn't know.
const PAP = {
  KW: new Set(('scriptname extends import property endproperty auto autoreadonly conditional hidden native global function ' +
    'endfunction event endevent state endstate if elseif else endif while endwhile return as new length self parent ' +
    'none true false struct endstruct').split(' ')),
  TYPES: new Set('bool int float string var'.split(' ')),
  // (one pass: block comments {…} and ;/ … /;, line comments, strings, numbers, words)
  RE: /(;\/[\s\S]*?(?:\/;|$))|(\{[\s\S]*?(?:\}|$))|(;[^\n]*)|("(?:[^"\\\n]|\\.)*"?)|(\b0x[0-9a-f]+\b|\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_:]*)/gi,
};

function papHtml(src){
  const enc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  let out = '', at = 0, m, prev = '';
  PAP.RE.lastIndex = 0;
  while ((m = PAP.RE.exec(src))){
    if (m.index > at) out += enc(src.slice(at, m.index));
    const t = m[0];
    let c = '';
    if (m[1] || m[2] || m[3]) c = 'com';
    else if (m[4]) c = 'str';
    else if (m[5]) c = 'num';
    else {
      const low = t.toLowerCase(), after = src.slice(PAP.RE.lastIndex, PAP.RE.lastIndex + 40);
      if (PAP.KW.has(low)) c = 'kw';
      // (a type: the plain ones, after extends / as / new, or a word that declares something: "Actor akTarget",
      // "ObjectReference[] Refs", "Quest Property MyQuest")
      else if (PAP.TYPES.has(low) || /^(extends|as|new)$/.test(prev) ||
               !/^(function|event|state|scriptname|property)$/.test(prev) && /^(\[\])?[ \t]+[A-Za-z_]\w*/.test(after)) c = 'type';
      else if (/^(function|event|state|scriptname|property)$/.test(prev)) c = 'def';
      else if (/^\s*\(/.test(after)) c = 'fn';
      prev = low;
    }
    out += c ? `<span class="syn-${c}">${enc(t)}</span>` : enc(t);
    at = PAP.RE.lastIndex;
    if (!t.length) PAP.RE.lastIndex++;
  }
  return out + enc(src.slice(at)) + '\n';     // (a last empty line still has its height, so the scroll matches)
}

function papAttach(ta){
  if (ta._pap) return;
  ta._pap = true;
  const wrap = document.createElement('div');
  wrap.className = 'pap-wrap' + (ta.classList.contains('sc-ta') ? ' pap-big' : '');
  const hl = document.createElement('pre');
  hl.className = 'pap-hl';
  hl.setAttribute('aria-hidden', 'true');
  ta.parentNode.insertBefore(wrap, ta);
  wrap.appendChild(hl);
  wrap.appendChild(ta);
  ta.classList.add('pap-ta');
  let queued = false;
  // (the box's scrollbars take room from its text area; the copy leaves the same room, so both scroll the same distance)
  const bars = () => {
    const cs = getComputedStyle(ta), bx = parseFloat(cs.borderLeftWidth) + parseFloat(cs.borderRightWidth),
      by = parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth);
    hl.style.right = Math.max(0, ta.offsetWidth - ta.clientWidth - bx) + 'px';
    hl.style.bottom = Math.max(0, ta.offsetHeight - ta.clientHeight - by) + 'px';
  };
  const draw = () => { queued = false; hl.innerHTML = papHtml(ta.value); bars(); hl.scrollTop = ta.scrollTop; hl.scrollLeft = ta.scrollLeft; };
  const soon = () => { if (!queued){ queued = true; requestAnimationFrame(draw); } };
  const fit = () => {                   // (the box's own measures laid on the copy: padding, border widths, font)
    const cs = getComputedStyle(ta);
    for (const k of ['paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'borderTopWidth', 'borderRightWidth',
                     'borderBottomWidth', 'borderLeftWidth', 'fontFamily', 'fontSize', 'lineHeight', 'letterSpacing', 'tabSize'])
      hl.style[k] = cs[k];
  };
  fit();
  ta.addEventListener('input', soon);
  ta.addEventListener('scroll', () => { hl.scrollTop = ta.scrollTop; hl.scrollLeft = ta.scrollLeft; });
  // (text set by code, not typing: .value = … redraws too)
  const d = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value');
  Object.defineProperty(ta, 'value', {configurable: true, get(){ return d.get.call(this); }, set(v){ d.set.call(this, v); soon(); }});
  new ResizeObserver(() => { fit(); soon(); }).observe(ta);
  draw();
}

function papScan(root){
  for (const ta of (root.querySelectorAll ? root.querySelectorAll('textarea.sc-ta, textarea.qf-ta') : [])) papAttach(ta);
}
new MutationObserver(ms => {
  for (const m of ms) for (const n of m.addedNodes) if (n.nodeType === 1){
    if (n.matches && n.matches('textarea.sc-ta, textarea.qf-ta')) papAttach(n); else papScan(n);
  }
}).observe(document.documentElement, {childList: true, subtree: true});
addEventListener('load', () => papScan(document));
