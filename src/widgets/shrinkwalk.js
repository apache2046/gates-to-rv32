/* 自动缩短一个失败的程序，一次一次地看：试着删哪一段，删完还失败不失败，剩下多少行。
   每一次尝试都来自 make shrink 的真实记录，由 @gen cpuverif_shrink 在构建时放进页面，这里只照着重放。 */
window.LAB_WIDGETS.shrinkwalk = function (el) {
  var h = LAB.h, D = JSON.parse(document.getElementById('shrink-walk').textContent), N = D.log.length, at = 0, timer = 0;
  el.appendChild(h('style', { text:
    '.shw .cells{display:grid;grid-template-columns:repeat(auto-fill,11px);gap:2px;margin:10px 0 12px}.shw .cells i{height:11px;border-radius:2px;background:var(--comb);opacity:.75}' +
    '.shw .cells i.gone{background:var(--line);opacity:.55}.shw .cells i.try{background:var(--gold);opacity:1}.shw .cells i.left{background:var(--hot);opacity:1}' +
    '.shw .say{min-height:3.3em;margin:6px 0 0}.shw .say b{font-variant-numeric:tabular-nums}.shw .ok{color:var(--mem);font-weight:650}.shw .no{color:var(--ink2);font-weight:650}' +
    '.shw pre{margin:8px 0 0;padding:9px 14px;border:1px solid var(--line);border-radius:8px;background:var(--paper2);font:13.5px/1.55 var(--mono);min-height:6.6em}' +
    '.shw .mark{display:inline-flex;align-items:center;gap:6px;font-size:13.5px;color:var(--ink2)}.shw .mark i{width:11px;height:11px;border-radius:2px;display:inline-block}' }));
  var root = h('div', { class: 'shw' }), cells = h('div', { class: 'cells', 'aria-hidden': 'true' });
  el.appendChild(root);
  var dots = D.lines.map(function (t) { var i = h('i', { title: t.trim() }); cells.appendChild(i); return i; });
  var range = h('input', { type: 'range', min: 0, max: N, value: 0, 'aria-label': '第几次尝试', style: 'flex:1;min-width:240px', oninput: function () { stop(); show(+range.value); } });
  var back = h('button', { type: 'button', class: 'b', text: '上一次', onclick: function () { stop(); show(at - 1); } });
  var next = h('button', { type: 'button', class: 'b', text: '下一次', onclick: function () { stop(); show(at + 1); } });
  var hit = h('button', { type: 'button', class: 'b', text: '下一次删得掉的', onclick: function () { stop(); var k = at + 1; while (k < N && !D.log[k - 1][3]) k++; show(k); } });
  var play = h('button', { type: 'button', class: 'b primary', text: '播放', onclick: function () { if (timer) { stop(); return; } if (at >= N) show(0); play.textContent = '暂停'; timer = setInterval(function () { if (at >= N) stop(); else show(at + 1); }, 110); } });
  var say = h('p', { class: 'say', 'aria-live': 'polite' }), pre = h('pre');
  function key(c, t) { return h('span', { class: 'mark' }, [h('i', { style: 'background:var(--' + c + ')' }), h('span', { text: t })]); }
  root.appendChild(h('div', { class: 'wrow' }, [play, back, next, hit, range]));
  root.appendChild(cells);
  root.appendChild(h('div', { class: 'wrow', style: 'margin:0' }, [key('comb', '还在的行'), key('gold', '这一次试着删的'), key('line', '已经删掉'), key('hot', '最后剩下的')]));
  root.appendChild(say);
  root.appendChild(pre);

  function stop() { if (timer) { clearInterval(timer); timer = 0; } play.textContent = '播放'; }
  /* 重放前 k 次，返回还剩哪些行（用最初的行号）*/
  function replay(k) {
    var a = dots.map(function (_, i) { return i; });
    for (var j = 0; j < k; j++) if (D.log[j][3]) a.splice(D.log[j][1], D.log[j][2]);
    return a;
  }
  function show(k) {
    at = Math.max(0, Math.min(N, k));
    range.value = at;
    back.disabled = at === 0;
    next.disabled = hit.disabled = at === N;
    var before = replay(Math.max(0, at - 1)), now = replay(at), t = at ? D.log[at - 1] : null, tried = t ? before.slice(t[1], t[1] + t[2]) : [];
    dots.forEach(function (d) { d.className = 'gone'; });
    now.forEach(function (i) { dots[i].className = at === N ? 'left' : ''; });
    tried.forEach(function (i) { if (at < N) dots[i].className = 'try'; });
    say.textContent = '';
    if (!t) say.appendChild(document.createTextNode('种子 1 的随机程序，' + D.lines.length + ' 行，会失败。每个小格是一行，鼠标停上去能看到内容。'));
    else {
      say.appendChild(h('b', { text: '第 ' + at + ' 次：' }));
      say.appendChild(document.createTextNode('从剩下的 ' + t[0] + ' 行里删掉第 ' + (t[1] + 1) + (t[2] > 1 ? ' – ' + (t[1] + t[2]) : '') + ' 行，再跑一遍。'));
      say.appendChild(h('span', t[3] ? { class: 'ok', text: '还失败，这几行不要紧，真的删掉。' } : { class: 'no', text: '不再是同样的失败，这里面有要紧的东西，放回去。' }));
      say.appendChild(document.createTextNode('现在还有 ' + now.length + ' 行。' + (at === N ? '每一行都试过了，一行也不能再少。' : '')));
    }
    var text = now.slice(0, 7).map(function (i) { return D.lines[i]; });
    if (now.length > 7) text[6] = '        ……（还有 ' + (now.length - 6) + ' 行）';
    pre.textContent = text.join('\n');
  }
  show(0);
};
