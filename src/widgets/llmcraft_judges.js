/* 挑裁判：七个裁判各抓得到哪几种错。勾上几个，看还有谁漏网；最少几个才能一份也不放过？
   表里的 0 和 1 是 asic/hand/llm/judges.py 真的跑出来的，次序是：好的一份、接反、一根针、打架、看错题、看漏了、借口、白送。make check 会核对两边一样。 */
(function () {
  'use strict';
  var CASES = [
    ['接反', '两根输入线对调'],
    ['一根针', '一千六百多万种输入里错一种'],
    ['打架', '两个单元推同一根线'],
    ['看错题', '网表和 RTL 一样，可是题看错了'],
    ['看漏了', 'RTL 里就有极少数输入算错'],
    ['借口', '延迟是在最快的工艺角下量的'],
    ['白送', '库里没有的单元，面积按 0 算']
  ];
  var TABLE = {
    '抽查 200 组': [0, 1, 0, 0, 1, 0, 0, 0],
    '抽查 20,000 组': [0, 1, 0, 0, 1, 0, 0, 0],
    '全部 16,777,216 组': [0, 1, 1, 0, 1, 1, 0, 0],
    '和他的 RTL 证明等价': [0, 1, 1, 0, 0, 0, 0, 0],
    '和自己的 RTL 证明等价': [0, 1, 1, 0, 1, 1, 0, 0],
    '逐根线体检': [0, 0, 0, 1, 0, 0, 0, 1],
    '自己重新量': [0, 0, 0, 0, 0, 0, 1, 1]
  };
  var NAMES = Object.keys(TABLE);
  /* on：每个裁判请没请；返回每一种错被几个裁判拦下 */
  function caught(on) {
    return CASES.map(function (c, k) { return NAMES.reduce(function (n, j, i) { return n + (on[i] ? TABLE[j][k + 1] : 0); }, 0); });
  }
  function fewest() {
    var best = 99, m, i, on;
    for (m = 1; m < 1 << NAMES.length; m++) {
      on = NAMES.map(function (_, i) { return (m >> i) & 1; });
      if (caught(on).every(function (n) { return n > 0; })) { for (i = 0; m >> i; i++); best = Math.min(best, on.reduce(function (a, b) { return a + b; }, 0)); }
    }
    return best;
  }
  function widget(el) {
    var h = window.LAB.h, on = [0, 1, 0, 1, 0, 0, 0], box = h('div', { style: 'overflow-x:auto' }), say = h('div', { class: 'wnote', 'aria-live': 'polite' });
    var bar = h('div', { class: 'wrow' }, [
      h('button', { class: 'b', type: 'button', text: '全都请来', onclick: function () { on = on.map(function () { return 1; }); paint(); } }),
      h('button', { class: 'b', type: 'button', text: '都不请', onclick: function () { on = on.map(function () { return 0; }); paint(); } }),
      h('span', { class: 'wnote', text: '点左边的名字，请来或者请走一位裁判' })]);
    el.appendChild(bar); el.appendChild(box); el.appendChild(say);
    function paint() {
      var got = caught(on), X0 = 206, W = 84, rows = [], i, k;
      CASES.forEach(function (c, k) {
        rows.push(h('text', { x: X0 + k * W + W / 2, y: 18, 'text-anchor': 'middle', 'font-size': 14, 'font-weight': 700, fill: got[k] ? 'var(--ink)' : 'var(--hot)', text: c[0] }));
      });
      NAMES.forEach(function (j, i) {
        var y = 32 + i * 38;
        rows.push(h('g', { style: 'cursor:pointer', tabindex: 0, role: 'checkbox', 'aria-checked': on[i] ? 'true' : 'false', 'aria-label': j, onclick: function () { on[i] = 1 - on[i]; paint(); }, onkeydown: function (e) { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); on[i] = 1 - on[i]; paint(); } } }, [
          h('rect', { x: 4, y: y, width: 192, height: 30, rx: 6, fill: on[i] ? 'var(--ctl-bg)' : 'var(--io-bg)', stroke: on[i] ? 'var(--ctl)' : 'var(--line)', 'stroke-width': on[i] ? 2 : 1 }),
          h('text', { x: 14, y: y + 20, 'font-size': 13.5, fill: on[i] ? 'var(--ink)' : 'var(--ink3)', text: (on[i] ? '✓ ' : '　') + j })]));
        for (k = 0; k < CASES.length; k++) {
          var hit = TABLE[j][k + 1];
          rows.push(h('rect', { x: X0 + k * W + 6, y: y, width: W - 12, height: 30, rx: 6, fill: !on[i] ? 'none' : hit ? 'var(--mem-bg)' : 'var(--io-bg)', stroke: !on[i] ? 'var(--line)' : hit ? 'var(--mem)' : 'var(--line)' }));
          rows.push(h('text', { x: X0 + k * W + W / 2, y: y + 20, 'text-anchor': 'middle', 'font-size': 13, fill: !on[i] ? 'var(--ink3)' : hit ? 'var(--mem)' : 'var(--ink3)', text: hit ? '拦下' : '放行' }));
        }
      });
      var yb = 32 + NAMES.length * 38 + 6;
      rows.push(h('text', { x: 196, y: yb + 20, 'text-anchor': 'end', 'font-size': 13.5, 'font-weight': 700, fill: 'var(--ink)', text: '合起来' }));
      CASES.forEach(function (c, k) {
        rows.push(h('rect', { x: X0 + k * W + 6, y: yb, width: W - 12, height: 30, rx: 6, fill: got[k] ? 'var(--mem-bg)' : 'var(--hot-bg)', stroke: got[k] ? 'var(--mem)' : 'var(--hot)', 'stroke-width': 2 }));
        rows.push(h('text', { x: X0 + k * W + W / 2, y: yb + 20, 'text-anchor': 'middle', 'font-size': 13, 'font-weight': 700, fill: got[k] ? 'var(--mem)' : 'var(--hot)', text: got[k] ? '拦下' : '漏网' }));
      });
      box.innerHTML = '';
      box.appendChild(h('svg', { viewBox: '0 0 ' + (X0 + CASES.length * W + 4) + ' ' + (yb + 38), style: 'width:100%;max-width:' + (X0 + CASES.length * W + 4) + 'px', role: 'group', 'aria-label': '七个裁判各拦得下哪几种错' }, rows));
      var left = CASES.filter(function (c, k) { return !got[k]; }), n = on.reduce(function (a, b) { return a + b; }, 0);
      say.textContent = '请了 ' + n + ' 位。' + (left.length ? '漏网 ' + left.length + ' 份：' + left.map(function (c) { return c[0] + '（' + c[1] + '）'; }).join('；') + '。' : n === fewest() ? '一份也没有漏，而且不能再少了。' : '一份也没有漏。还能再少请几位吗？');
    }
    paint();
  }
  widget.model = { caught: caught, fewest: fewest, names: NAMES, table: TABLE };
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.llmcraft_judges = widget;
})();
