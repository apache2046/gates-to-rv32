/* 约束圈出来的地盘：flag 一位、gap 四位，一共 32 种组合。勾选约束，看剩下哪些组合、每一种的机会是多少。
   规则照标准：合法的组合机会均等；写了 solve flag before gap，就先让 flag 的每个取值机会均等，再在它里面分 gap。 */
window.LAB_WIDGETS.solvespace = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.solvespace.model, on = { imp: true };
  var row = h('div', { class: 'wrow' });
  M.rules.forEach(function (r) {
    var c = h('input', { type: 'checkbox' });
    c.checked = !!on[r.id];
    c.addEventListener('change', function () { on[r.id] = c.checked; paint(); });
    row.appendChild(h('label', {}, [c, ' ', h('code', { text: r.text })]));
  });
  el.appendChild(row);
  var pic = h('div', { style: 'overflow-x:auto;margin-top:8px' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  el.appendChild(pic); el.appendChild(note);

  function pct(p) { var v = p * 100; return (v >= 9.95 ? v.toFixed(0) : v.toFixed(1)) + '%'; }
  function paint() {
    var W = 780, cw = 42, x0 = 100, s = M.solve(on), g, f, v, best = 0;
    for (f = 0; f < 2; f++) for (v = 0; v < 16; v++) best = Math.max(best, s.p[f][v]);
    g = h('svg', { viewBox: '0 0 ' + W + ' 226', width: W, height: 226, role: 'img', 'aria-label': '合法的组合有 ' + s.n + ' 种，flag 为 1 的机会是 ' + pct(s.flag1) });
    function text(x, y, t, size, cls, anchor, more) {
      var a = { x: x, y: y, 'font-size': size, class: cls, 'text-anchor': anchor || 'middle', text: t }, k;
      for (k in more || {}) a[k] = more[k];
      g.appendChild(h('text', a));
    }
    text(x0 - 12, 18, 'gap', 13, 'f-ink mono', 'end', { 'font-weight': 700 });
    for (v = 0; v < 16; v++) text(x0 + v * cw + cw / 2, 18, String(v), 12, 'f-ink2 mono');
    for (f = 0; f < 2; f++) {
      var y = 28 + f * 48;
      text(x0 - 12, y + 26, 'flag = ' + f, 13, 'f-ink mono', 'end', { 'font-weight': 700 });
      for (v = 0; v < 16; v++) {
        var p = s.p[f][v], q = p ? Math.max(1, Math.ceil(p / best * 7)) : 0;
        g.appendChild(h('rect', { x: x0 + v * cw + 1.5, y: y, width: cw - 3, height: 42, rx: 5, class: p ? 'c-q' + q : 'f-paper', 'stroke-width': p ? 0 : 1, 'stroke-dasharray': p ? '' : '3 3',
          'data-tip': 'flag = ' + f + '，gap = ' + v + '：' + (p ? pct(p) : '不合法') }));
        text(x0 + v * cw + cw / 2, y + 26, p ? pct(p) : '×', p ? 11 : 12, p ? 'c-qt' + (q >= 5 ? ' inv' : '') : 'f-dim', 'middle', { 'pointer-events': 'none' });
      }
    }
    text(x0 - 12, 150, 'gap 的分布', 12, 'f-ink2', 'end');
    var top = 0;
    for (v = 0; v < 16; v++) top = Math.max(top, s.p[0][v] + s.p[1][v]);
    for (v = 0; v < 16; v++) {
      var t = s.p[0][v] + s.p[1][v], bh = top ? 62 * t / top : 0;
      if (t) g.appendChild(h('rect', { x: x0 + v * cw + 10, y: 202 - bh, width: cw - 20, height: Math.max(bh, 1.5), rx: 3, class: 'c-f1' }));
      if (t) text(x0 + v * cw + cw / 2, 218, pct(t), 11, 'f-ink2');
    }
    g.appendChild(h('line', { x1: x0, x2: x0 + 16 * cw, y1: 202.5, y2: 202.5, class: 'c-axis' }));
    pic.textContent = ''; pic.appendChild(g);
    note.textContent = s.n === 0 ? '一种合法的组合都不剩：randomize() 返回 0，变量保持原样。'
      : '合法的组合有 ' + s.n + ' 种，其中 flag 为 1 的有 ' + s.n1 + ' 种。flag = 1 的机会是 ' + pct(s.flag1) + (on.order ? '：先掷 flag，再掷 gap。' : '：每一种组合机会均等。');
  }
  paint();
};

window.LAB_WIDGETS.solvespace.model = {
  rules: [
    { id: 'imp', text: 'flag -> gap == 0', ok: function (f, g) { return !f || g === 0; } },
    { id: 'low', text: 'gap <= 7', ok: function (f, g) { return g <= 7; } },
    { id: 'even', text: 'gap % 2 == 0', ok: function (f, g) { return g % 2 === 0; } },
    { id: 'pos', text: 'gap != 0', ok: function (f, g) { return g !== 0; } },
    { id: 'order', text: 'solve flag before gap', ok: function () { return true; } }
  ],
  solve: function (on) {
    var p = [[], []], cnt = [0, 0], f, g, rules = this.rules;
    function legal(f, g) { return rules.every(function (r) { return !on[r.id] || r.ok(f, g); }); }
    for (f = 0; f < 2; f++) for (g = 0; g < 16; g++) { p[f][g] = legal(f, g) ? 1 : 0; cnt[f] += p[f][g]; }
    var n = cnt[0] + cnt[1], flags = (cnt[0] ? 1 : 0) + (cnt[1] ? 1 : 0);
    for (f = 0; f < 2; f++) for (g = 0; g < 16; g++) if (p[f][g]) p[f][g] = on.order ? 1 / flags / cnt[f] : 1 / n;
    return { p: p, n: n, n1: cnt[1], flag1: p[1].reduce(function (a, b) { return a + b; }, 0) };
  }
};
