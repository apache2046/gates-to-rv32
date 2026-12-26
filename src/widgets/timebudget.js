/* 一个周期的账：拖动周期、最慢和最快的逻辑、skew、jitter，看 setup 和 hold 各还剩多少余量。
   触发器的三个数和实验里的 real_ff 一样：t_cq 0.5，t_su 0.5，t_hold 0.2（单位 ns）。 */
(function () {
  'use strict';
  var FF = { cq: 0.5, su: 0.5, hold: 0.2 };
  var M = {
    FF: FF,
    /* p：T 周期，max / min 最慢 / 最快的逻辑，skew 终点时钟晚到多少，jit 时钟沿最多提前多少来 */
    calc: function (p) {
      var need = FF.cq + p.max + FF.su, have = p.T + p.skew - p.jit;
      var early = FF.cq + p.min, keep = p.skew + FF.hold, tmin = need - p.skew + p.jit;
      // 终点的时钟晚到很多时，这条路自己不限制周期，最高频率没有意义
      return { need: need, have: have, setup: r(have - need), early: early, keep: keep, hold: r(early - keep), tmin: r(tmin), fmax: tmin > 0.049 ? 1000 / tmin : null };
    }
  };
  function r(x) { return Math.round(x * 1e6) / 1e6; }
  function f1(x) { var s = Math.abs(x).toFixed(1); return (x < -0.049 ? '−' : '') + s; }

  function timebudget(el) {
    var h = window.LAB.h, W = 840, L = 92, R = 20;
    var p = { T: 10, max: 6, min: 1, skew: 0, jit: 0 };
    var DEF = [['T', '周期 T', 3, 20], ['max', '最慢的逻辑', 0, 14], ['min', '最快的逻辑', 0, 3], ['skew', 'skew（终点晚到）', -1, 2], ['jit', 'jitter', 0, 1]];
    var PRE = [['第一个实验，刚好 7 ns', { T: 7, max: 6, min: 1, skew: 0, jit: 0 }], ['缩到 6 ns', { T: 6, max: 6, min: 1, skew: 0, jit: 0 }],
               ['两只触发器直接相连，时钟晚 0.4 ns', { T: 10, max: 0, min: 0, skew: 0.4, jit: 0 }], ['还是它，周期放到 20 ns', { T: 20, max: 0, min: 0, skew: 0.4, jit: 0 }]];
    var inputs = {}, vals = {}, box = h('div', { style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:6px 22px;margin:4px 0 10px' });
    DEF.forEach(function (d) {
      vals[d[0]] = h('b', { style: 'font-family:var(--mono);color:var(--ink)' });
      inputs[d[0]] = h('input', { type: 'range', min: d[2], max: d[3], step: 0.1, 'aria-label': d[1], style: 'width:100%', oninput: function () {
        p[d[0]] = parseFloat(this.value);
        if (d[0] === 'max' && p.min > p.max) p.min = p.max;                 // 最快的不会比最慢的还慢
        if (d[0] === 'min' && p.min > p.max) p.max = p.min;
        paint();
      } });
      box.appendChild(h('label', { style: 'display:block;font-size:13.5px;color:var(--ink2)' }, [h('span', { style: 'display:flex;justify-content:space-between' }, [h('span', { text: d[1] }), vals[d[0]]]), inputs[d[0]]]));
    });
    var pre = h('div', { class: 'wrow', style: 'flex-wrap:wrap;gap:8px' });
    PRE.forEach(function (x) { pre.appendChild(h('button', { type: 'button', class: 'b', text: x[0], onclick: function () { for (var k in x[1]) p[k] = x[1][k]; paint(); } })); });
    var pic = h('div', { style: 'margin-top:8px' }), say = h('div', { 'aria-live': 'polite', style: 'font-size:14.5px;line-height:1.75;margin-top:4px' });

    function txt(x, y, s, o) { o = o || {}; return h('text', { x: x, y: y, 'font-size': o.size || 12, 'text-anchor': o.anchor || 'middle', fill: 'var(--' + (o.c || 'ink') + ')', 'font-weight': o.w || 500, 'font-family': o.mono ? 'var(--mono)' : 'var(--font)', text: s }); }
    function bar(x0, x1, y, hh, c, s) {
      var w = Math.max(x1 - x0, 0.5), g = [h('rect', { x: x0, y: y, width: w, height: hh, rx: 3, fill: 'var(--' + c + '-bg)', stroke: 'var(--' + c + ')', 'stroke-width': 1.3 })];
      if (s && w > s.length * 7) g.push(txt(x0 + w / 2, y + hh / 2 + 4.5, s, { c: c, w: 650 }));
      return h('g', {}, g);
    }
    function vline(x, y0, y1, c, dash) { return h('line', { x1: x, x2: x, y1: y0, y2: y1, stroke: 'var(--' + c + ')', 'stroke-width': 1.6, 'stroke-dasharray': dash ? '5 4' : null }); }

    function paint() {
      DEF.forEach(function (d) { inputs[d[0]].value = p[d[0]]; vals[d[0]].textContent = (d[0] === 'skew' && p.skew > 0 ? '+' : '') + f1(p[d[0]]) + ' ns'; });
      var c = M.calc(p), okS = c.setup >= -1e-9, okH = c.hold >= -1e-9;
      var end = Math.max(p.T + Math.max(p.skew, 0), c.need) * 1.04 + 0.3, X = function (t) { return L + (W - L - R) * t / end; };
      var kids = [];
      // 上半：setup，从发射沿到下一个捕获沿
      kids.push(txt(8, -4, 'setup：赶得上下一个沿吗', { anchor: 'start', w: 680, size: 13 }));
      for (var t = 0; t <= end; t += end > 12 ? 2 : 1) { kids.push(h('line', { x1: X(t), x2: X(t), y1: 30, y2: 116, stroke: 'var(--fig-grid)', 'stroke-width': 1 })); kids.push(txt(X(t), 131, String(t), { size: 11, c: 'ink3', mono: true })); }
      kids.push(txt(L - 10, 131, 'ns', { size: 11, c: 'ink3', anchor: 'end' }));
      kids.push(txt(L - 10, 56, '路上要花', { anchor: 'end', c: 'ink2' }));
      kids.push(bar(X(0), X(FF.cq), 40, 26, 'seq', ''));
      kids.push(bar(X(FF.cq), X(FF.cq + p.max), 40, 26, 'comb', '最慢的逻辑'));
      kids.push(bar(X(FF.cq + p.max), X(c.need), 40, 26, 'seq', ''));
      kids.push(txt(L - 10, 98, okS ? '还剩' : '还差', { anchor: 'end', c: okS ? 'mem' : 'hot', w: 650 }));
      var a = Math.min(X(c.need), X(c.have)), b = Math.max(X(c.need), X(c.have));
      kids.push(bar(a, b, 82, 24, okS ? 'mem' : 'hot', f1(Math.abs(c.setup)) + ' ns'));
      kids.push(vline(X(0), 28, 116, 'seq')); kids.push(vline(X(c.have), 28, 116, 'seq'));
      kids.push(txt(X(0) + 4, 26, '发射沿', { size: 11.5, c: 'seq', anchor: 'start', w: 650 }));
      var near = X(c.have) - X(0) < 84;      // 两个沿靠得太近，就把字写到外侧
      kids.push(txt(X(c.have) + (near ? 4 : -4), 26, '捕获沿', { size: 11.5, c: 'seq', anchor: near ? 'start' : 'end', w: 650 }));
      // 下半：hold，放大画，只看发射沿之后的头几纳秒
      var span = 4, Z = function (t) { return L + (W - L - R) * (t + 1) / (span + 1); };
      kids.push(txt(8, 162, 'hold：旧值保持得够久吗（放大到 ' + span + ' ns，还是同一个沿）', { anchor: 'start', w: 680, size: 13 }));
      for (t = -1; t <= span; t++) { kids.push(h('line', { x1: Z(t), x2: Z(t), y1: 176, y2: 238, stroke: 'var(--fig-grid)', 'stroke-width': 1 })); kids.push(txt(Z(t), 253, String(t).replace('-', '−'), { size: 11, c: 'ink3', mono: true })); }
      kids.push(txt(L - 10, 196, '旧值还在', { anchor: 'end', c: 'ink2' }));
      kids.push(bar(Z(0), Z(Math.min(c.early, span)), 182, 20, 'comb', ''));
      kids.push(txt(L - 10, 226, '必须保持', { anchor: 'end', c: 'ink2' }));
      kids.push(bar(Math.min(Z(0), Z(c.keep)), Math.max(Z(0), Z(c.keep)), 212, 20, okH ? 'mem' : 'hot', ''));
      kids.push(vline(Z(0), 174, 238, 'seq')); kids.push(vline(Z(p.skew), 174, 238, 'seq', true));
      if (p.skew > 0.45 || p.skew < -0.45) kids.push(txt(Z(p.skew) + 4, 172, '终点的时钟', { size: 11, c: 'seq', anchor: 'start' }));
      pic.innerHTML = '';
      pic.appendChild(h('svg', { viewBox: '0 -18 ' + W + ' 280', width: '100%', role: 'img', 'aria-label': 'setup 余量 ' + f1(c.setup) + ' ns，hold 余量 ' + f1(c.hold) + ' ns' }, kids));
      say.innerHTML = '';
      var sk = p.skew < 0 ? ' − ' + f1(-p.skew) : ' + ' + f1(p.skew);
      say.appendChild(h('div', {}, [h('b', { text: 'setup 余量 ', style: 'color:var(--' + (okS ? 'mem' : 'hot') + ')' }), '= 手里的 (' + f1(p.T) + sk + ' − ' + f1(p.jit) + ') − 路上的 (0.5 + ' + f1(p.max) + ' + 0.5) = ', h('b', { text: f1(c.setup) + ' ns', style: 'font-family:var(--mono)' }),
        okS ? '，来得及。' : '，来不及。', c.fmax ? '按这条路算，周期最短 ' + f1(c.tmin) + ' ns，也就是 ' + c.fmax.toFixed(1) + ' MHz。' : '这条路太短，限制不了频率。']));
      say.appendChild(h('div', {}, [h('b', { text: 'hold 余量 ', style: 'color:var(--' + (okH ? 'mem' : 'hot') + ')' }), '= 旧值保持到 (0.5 + ' + f1(p.min) + ') − 要求到 (' + (p.skew < 0 ? '−' + f1(-p.skew) : f1(p.skew)) + ' + 0.2) = ', h('b', { text: f1(c.hold) + ' ns', style: 'font-family:var(--mono)' }),
        okH ? '，够。' : '，不够：新值来得太快，把还没存稳的旧值冲掉了。', '式子里没有 T，拖动周期，它一点不变。']));
    }
    el.appendChild(box); el.appendChild(pre); el.appendChild(pic); el.appendChild(say);
    paint();
  }
  timebudget.model = M;
  window.LAB_WIDGETS.timebudget = timebudget;
})();
