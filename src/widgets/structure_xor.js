/* 共享异或的小游戏：每一行要把几个输入异或起来。点两根已经有的线，做出它们的异或；凑出某一行要的，那一行就亮。
   题目是真的矩阵：几种 CRC-8 一次吃 4 到 8 位；“程序找到的”的做法来自 asic/hand/structure/crc.py。 */
(function () {
  'use strict';
  /* n 位状态、高位先走、一次 w 位：每个输出位要哪几个 s */
  function rows(n, poly, w) {
    var cols = [], i, k, s, out = [];
    for (k = 0; k < w; k++) {
      s = 1 << (n - w + k);
      for (i = 0; i < w; i++) s = ((s << 1) ^ ((s >> (n - 1)) & 1 ? poly : 0)) & ((1 << n) - 1);
      cols.push(s);
    }
    for (i = 0; i < n; i++) { s = 0; for (k = 0; k < w; k++) s |= ((cols[k] >> i) & 1) << k; out.push(s); }
    return out;
  }
  function ones(v) { var c = 0; for (; v; v &= v - 1) c++; return c; }
  /* 贪心：每次挑“同时出现在最多行里”的一对，合成一根新线 */
  function greedy(want) {
    var left = want.filter(function (v) { return ones(v) > 1; }).map(function (v) { var a = []; for (var i = 0; i < 16; i++) if ((v >> i) & 1) a.push(1 << i); return a; }), gates = [], guard = 0;
    while (left.some(function (a) { return a.length > 1; }) && guard++ < 200) {
      var cnt = {}, best = null, top = 0;
      left.forEach(function (a) { for (var i = 0; i < a.length; i++) for (var j = i + 1; j < a.length; j++) { var k = Math.min(a[i], a[j]) + ',' + Math.max(a[i], a[j]); cnt[k] = (cnt[k] || 0) + 1; if (cnt[k] > top) { top = cnt[k]; best = k; } } });
      var p = best.split(',').map(Number);
      gates.push([p[0], p[1]]);
      left = left.map(function (a) { if (a.indexOf(p[0]) < 0 || a.indexOf(p[1]) < 0) return a; var b = a.filter(function (x) { return x !== p[0] && x !== p[1]; }); b.push(p[0] ^ p[1]); return b; });
    }
    return gates;
  }
  /* best：crc.py 的局部搜索找到的做法，按先后次序列出每个新做出来的异或（写成“由哪几个输入异或成的”） */
  var LEVELS = [
    { name: '多项式 0x1d，一次 4 位', n: 8, poly: 29, w: 4, best: [5, 12, 7, 11, 14] },
    { name: '多项式 0x2f，一次 6 位', n: 8, poly: 47, w: 6, best: [20, 40, 42, 41, 21, 23, 46, 59, 53, 31] },
    { name: '多项式 0x07，一次 8 位', n: 8, poly: 7, w: 8, best: [65, 67, 96, 112, 71, 24, 56, 28, 193, 79, 142, 224] },
    { name: '多项式 0x2f，一次 8 位', n: 8, poly: 47, w: 8, best: [80, 84, 212, 213, 245, 253, 169, 171, 251, 170, 95, 46, 234, 23] }
  ];
  var M = { rows: rows, greedy: greedy, ones: ones, levels: LEVELS };

  function label(v) { var a = []; for (var i = 0; i < 16; i++) if ((v >> i) & 1) a.push('s' + i); return a.join('⊕'); }

  function widget(el) {
    var h = window.LAB.h, st = { lv: 0, made: [], pick: null, say: '' }, want = [];
    var chips = h('div', { class: 'wrow', style: 'gap:6px;flex-wrap:wrap' }), table = h('div', { style: 'overflow-x:auto' }), score = h('div', { class: 'wnote', 'aria-live': 'polite' });
    var sel = h('select', { 'aria-label': '题目', onchange: function () { start(+this.value); } }, LEVELS.map(function (l, i) { return h('option', { value: i, text: 'CRC-8，' + l.name }); }));
    function btn(t, f) { return h('button', { class: 'b', type: 'button', text: t, onclick: f }); }
    var bar = h('div', { class: 'wrow' }, [h('label', {}, ['题目 ', sel]), btn('退一步', function () { st.made.pop(); st.pick = null; st.say = ''; paint(); }), btn('重来', function () { start(st.lv); }), btn('看贪心怎么做', function () { st.made = greedy(want).map(function (g) { return g[0] ^ g[1]; }); st.pick = null; st.say = '贪心每次挑出现得最多的一对。它从来不会让两个相同的输入抵消，所以有时会多用几个。'; paint(); }), btn('看程序找到的', function () { st.made = LEVELS[st.lv].best.slice(); st.pick = null; st.say = '找找看，哪几个是靠抵消做出来的。'; paint(); })]);
    el.appendChild(bar); el.appendChild(chips); el.appendChild(table); el.appendChild(score);
    function start(i) { st.lv = i; st.made = []; st.pick = null; st.say = ''; var l = LEVELS[i]; want = rows(l.n, l.poly, l.w); paint(); }
    function have() { var a = []; for (var i = 0; i < LEVELS[st.lv].w; i++) a.push(1 << i); return a.concat(st.made); }
    function click(v) {
      if (st.pick === null) { st.pick = v; st.say = ''; }
      else if (st.pick === v) { st.pick = null; }
      else {
        var x = st.pick ^ v;
        if (have().indexOf(x) >= 0) st.say = label(x) + ' 已经有了，不用再做一次。';
        else { st.made.push(x); st.say = '新做了 ' + label(x) + '。' + (ones(x) < ones(st.pick) + ones(v) ? '两边都有的输入抵消掉了。' : ''); }
        st.pick = null;
      }
      paint();
    }
    function paint() {
      var l = LEVELS[st.lv], all = have(), need = want.filter(function (v, i) { return ones(v) > 1 && want.indexOf(v) === i; }), done = need.filter(function (v) { return all.indexOf(v) >= 0; }).length;
      sel.value = st.lv;
      chips.innerHTML = '';
      all.forEach(function (v) {
        var on = st.pick === v, hit = want.indexOf(v) >= 0 && ones(v) > 1;
        chips.appendChild(h('button', { class: 'b', type: 'button', text: label(v), 'aria-pressed': on ? 'true' : 'false', style: 'font-family:var(--mono);' + (on ? 'outline:2px solid var(--hot);' : '') + (hit ? 'background:var(--mem-bg);border-color:var(--mem);' : ''), onclick: function () { click(v); } }));
      });
      table.innerHTML = '';
      var W = 46, head = [h('text', { x: 60, y: 15, 'text-anchor': 'end', 'font-size': 12.5, fill: 'var(--ink2)', text: '输出位' })], i, k;
      for (k = l.w - 1; k >= 0; k--) head.push(h('text', { x: 90 + (l.w - 1 - k) * W, y: 15, 'text-anchor': 'middle', 'font-size': 13, 'font-family': 'var(--mono)', fill: 'var(--ink2)', text: 's' + k }));
      for (i = 0; i < l.n; i++) {
        var y = 24 + (l.n - 1 - i) * 24, ok = all.indexOf(want[i]) >= 0;
        head.push(h('rect', { x: 66, y: y, width: l.w * W + 2, height: 21, rx: 5, fill: ok ? 'var(--mem-bg)' : 'var(--io-bg)', stroke: ok ? 'var(--mem)' : 'var(--line)' }));
        head.push(h('text', { x: 54, y: y + 15, 'text-anchor': 'end', 'font-size': 13, 'font-family': 'var(--mono)', fill: 'var(--ink)', text: String(i) }));
        for (k = l.w - 1; k >= 0; k--) if ((want[i] >> k) & 1) head.push(h('circle', { cx: 90 + (l.w - 1 - k) * W, cy: y + 10.5, r: 5.5, fill: ok ? 'var(--mem)' : 'var(--comb)' }));
        head.push(h('text', { x: 80 + l.w * W, y: y + 15, 'font-size': 12.5, fill: ok ? 'var(--mem)' : 'var(--ink3)', text: ok ? '有了' : '还差' }));
      }
      table.appendChild(h('svg', { viewBox: '0 0 ' + (130 + l.w * W) + ' ' + (30 + l.n * 24), style: 'width:100%;max-width:' + (130 + l.w * W) + 'px', role: 'img', 'aria-label': '八个输出位各要异或哪几个输入' }, head));
      var naive = want.reduce(function (a, v) { return a + Math.max(0, ones(v) - 1); }, 0), g = greedy(want).length;
      score.textContent = '你用了 ' + st.made.length + ' 个异或，' + need.length + ' 种结果里有了 ' + done + ' 种。一行一行地写要 ' + naive + ' 个，贪心要 ' + g + ' 个，程序找到的要 ' + l.best.length + ' 个。' + st.say + (done === need.length ? (st.made.length < g ? ' 你赢了贪心。' : ' 都齐了。') : st.pick !== null ? ' 再点一根线，和 ' + label(st.pick) + ' 异或。' : ' 点两根线，做出它们的异或。');
    }
    start(0);
  }
  widget.model = M;
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.structure_xor = widget;
})();
