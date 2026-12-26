// 做一颗大裸片，还是拆成 n 颗小的再封在一起：拖动输入，看一个好封装要花多少钱、面积多大以后拆开才划算。
// 公式和 asic/advpkg/cost.py 一模一样，常数抄自 asic/advpkg/data；asic/advpkg/widgets.py 用 node 把两边逐个比对。
(function () {
  var NODE = { 28: [2891, 0.07], 16: [3984, 0.08], 7: [9346, 0.09], 5: [16988, 0.11] }, SI = [1937, 0.06, 6], RETICLE = 858;
  var BASE = { area: 800, node: 5, d0: 0, c: 10, d2d: 0.1, cover: 0.99, sort0: 1, sort1: 0.01, pk0: 20, pk1: 0.1, multi: 1.25, y_die: 0.99, y_pkg: 0.98, on: 0 };
  var seen = {};
  function yieldOf(area, d0, c) { return Math.pow(1 + d0 * area / 100 / c, -c); }
  function dies(area) {                                               // 一片 300 mm 晶圆放得下几颗完整的方裸片
    var key = area.toFixed(6); if (seen[key]) return seen[key];
    var a = Math.sqrt(+key) + 0.1, r = 147, k = Math.floor(r / a) + 2, best = 0;
    [0, 0.5].forEach(function (ox) {
      [0, 0.5].forEach(function (oy) {
        var n = 0, i, j, x, y;
        for (i = -k; i < k; i++) {
          x = Math.max(Math.abs(i + ox), Math.abs(i + ox + 1)) * a;
          for (j = -k; j < k; j++) { y = Math.max(Math.abs(j + oy), Math.abs(j + oy + 1)) * a; if (x * x + y * y <= r * r) n++; }
        }
        best = Math.max(best, n);
      });
    });
    return seen[key] = best;
  }
  function system(p, n) {
    var die = p.area / n * (n > 1 ? 1 + p.d2d : 1); if (die > RETICLE) return null;
    var node = NODE[p.node], y = yieldOf(die, p.d0 || node[1], p.c), raw = node[0] / dies(die) + p.sort0 + p.sort1 * die;
    var passed = y + (1 - y) * (1 - p.cover), good = y / passed, each = raw / passed, pack = (p.pk0 + p.pk1 * die * n) * (n > 1 ? p.multi : 1);
    if (p.on && n > 1) { var size = 1.1 * die * n; pack += SI[0] / dies(size) / yieldOf(size, SI[1], SI[2]); }
    var ok = Math.pow(good, n) * (n > 1 ? Math.pow(p.y_die, n) : 1) * p.y_pkg, total = (n * each + pack) / ok;
    return { die: die, y: y, raw: n * raw, defects: n * (each - raw), pack: pack, waste: total - n * each - pack, ok: ok, total: total };
  }
  function crossover(p, n) {                                          // 从多大面积起，n 颗比 1 颗便宜；到光罩那么大还没有就返回 null
    function wins(area) { var q = {}, k; for (k in p) q[k] = p[k]; q.area = area; var a = system(q, 1), b = system(q, n); return !!(a && b && b.total < a.total); }
    for (var area = 40; area <= RETICLE; area += 4) {
      if (wins(area) && wins(area + 4)) {
        var lo = area - 4, hi = area, i, mid;
        for (i = 0; i < 20; i++) { mid = (lo + hi) / 2; if (wins(mid)) hi = mid; else lo = mid; }
        return hi;
      }
    }
    return null;
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.advpkg_cost = function (el) {
    var h = LAB.h, st = {}, k;
    function fresh() { for (k in BASE) st[k] = BASE[k]; st.d0 = NODE[st.node][1]; st.pack = 1; }
    fresh();
    var PARTS = [['raw', '造裸片', 1], ['defects', '赔给坏裸片', 2], ['pack', '封装', 3], ['waste', '赔给坏封装', 4]];
    var W = 760, H = 300, L = 52, B = 262, T = 30;
    function slider(label, key, min, max, step, fmt) {
      var b = h('b', { style: 'white-space:nowrap' }), r = h('input', { type: 'range', style: 'width:100%;min-width:0', min: min, max: max, step: step, 'aria-label': label, oninput: function () { st[key] = +r.value; draw(); } });
      return { el: h('label', { style: 'display:grid;grid-template-columns:10em minmax(110px,1fr) 5.2em;gap:10px;align-items:center' }, [label, r, b]), show: function () { r.value = st[key]; b.textContent = fmt(st[key]); } };
    }
    function seg(label, key, items) {
      var box = h('div', { class: 'seg', role: 'group', 'aria-label': label });
      items.forEach(function (it) { box.appendChild(h('button', { type: 'button', 'data-v': it[0], onclick: function () { st[key] = it[0]; if (key === 'node') st.d0 = NODE[st.node][1]; draw(); } }, [it[1]])); });
      return { el: h('label', {}, [label, box]), show: function () { [].forEach.call(box.children, function (b) { var on = +b.getAttribute('data-v') === st[key]; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); } };
    }
    var pct = function (v) { return (100 * v).toFixed(0) + '%'; };
    var ctl = [seg('工艺', 'node', [[28, '28 nm'], [16, '16 nm'], [7, '7 nm'], [5, '5 nm']]), seg('小芯片放在', 'on', [[0, '有机基板'], [1, '硅中介层']]),
      slider('一共要多少逻辑', 'area', 60, 1600, 20, function (v) { return v + ' mm²'; }), slider('每平方厘米几个缺陷', 'd0', 0.01, 0.5, 0.01, function (v) { return v.toFixed(2); }),
      slider('接口多占的面积', 'd2d', 0, 0.3, 0.01, pct), slider('每装一颗出错的机会', 'y_die', 0.9, 1, 0.005, function (v) { return (100 * (1 - v)).toFixed(1) + '%'; }),
      slider('封装贵到几倍', 'pack', 0.5, 6, 0.1, function (v) { return v.toFixed(1) + ' 倍'; }), slider('测试找出几成坏裸片', 'cover', 0, 1, 0.01, pct)];
    var back = h('button', { class: 'b', type: 'button', onclick: function () { fresh(); draw(); } }, ['恢复原来的输入']);
    var svg = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: '100%', role: 'img', 'aria-label': '拆成 1 到 8 颗，一个好封装各花多少' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(h('div', { class: 'wrow' }, [ctl[0].el, ctl[1].el, back]));
    el.appendChild(h('div', { style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:6px 28px;margin:8px 0 12px', class: 'wrow' }, ctl.slice(2).map(function (c) { return c.el; })));
    [svg, out, note].forEach(function (x) { el.appendChild(x); });
    function text(x, y, s, cls, anchor, size) { return h('text', { x: x, y: y, class: cls || 'c-tick', 'text-anchor': anchor || 'middle', style: 'font:' + (size || '12px') + ' var(--font)' }, [s]); }
    function draw() {
      ctl.forEach(function (c) { c.show(); });
      var p = {}, all = [], top = 0, best = 0, n, i;
      for (k in BASE) p[k] = st[k];
      p.pk0 = BASE.pk0 * st.pack; p.pk1 = BASE.pk1 * st.pack;
      for (n = 1; n <= 8; n++) { all[n] = system(p, n); if (all[n]) { top = Math.max(top, all[n].total); if (!best || all[n].total < all[best].total) best = n; } }
      var step = Math.pow(10, Math.floor(Math.log(top / 3) / Math.LN10)); step *= top / 3 / step > 5 ? 5 : top / 3 / step > 2 ? 2 : 1;
      var usd = function (v) { return v >= 1e4 ? +(v / 1e4).toPrecision(3) + ' 万' : String(Math.round(v)); };      // 良率低到离谱时，一个好封装要上百万
      var yy = function (v) { return B - (B - T - 14) * v / top; }, bw = 54, gap = (W - L - 20) / 8;
      svg.textContent = '';
      for (var v = 0; v <= top; v += step) { svg.appendChild(h('line', { x1: L, x2: W - 10, y1: yy(v), y2: yy(v), stroke: 'var(--c-grid)' })); svg.appendChild(text(L - 8, yy(v) + 4, usd(v), 'f-dim', 'end', '11.5px')); }
      PARTS.forEach(function (q, j) { svg.appendChild(h('rect', { x: L + 8 + 116 * j, y: 4, width: 12, height: 12, rx: 3, class: 'c-f' + q[2] })); svg.appendChild(text(L + 26 + 116 * j, 14, q[1], 'f-ink2', 'start')); });
      svg.appendChild(text(W - 12, 14, '美元 / 一个好封装', 'f-dim', 'end'));
      for (n = 1; n <= 8; n++) {
        var x = L + gap * (n - 1) + (gap - bw) / 2, base = 0, s = all[n];
        svg.appendChild(text(x + bw / 2, B + 18, n === 1 ? '1 颗，不拆' : n + ' 颗', n === best ? 'f-ink' : 'f-ink2', 'middle', n === best ? '700 13px' : '13px'));
        if (!s) { svg.appendChild(text(x + bw / 2, B - 10, '超过光罩', 't-hot')); continue; }
        PARTS.forEach(function (q) { var a = yy(base), b = yy(base + s[q[0]]); base += s[q[0]]; svg.appendChild(h('rect', { x: x, y: b, width: bw, height: Math.max(0, a - b - 1), class: 'c-f' + q[2] })); });
        svg.appendChild(text(x + bw / 2, yy(s.total) - 5, usd(s.total), 'f-ink', 'middle', n === best ? '700 13px' : '12px'));
        svg.appendChild(text(x + bw / 2, B + 33, '良率 ' + pct(s.y), 'f-dim', 'middle', '11.5px'));
      }
      if (best) svg.appendChild(h('rect', { x: L + gap * (best - 1) + (gap - bw) / 2 - 5, y: yy(all[best].total) - 20, width: bw + 10, height: B + 38 - yy(all[best].total) + 20 - 38 + 4, rx: 6, fill: 'none', stroke: 'var(--mem)', 'stroke-width': 2 }));
      var two = crossover(p, 2), four = crossover(p, 4), say = function (a) { return a === null ? '不会' : a.toFixed(0) + ' mm² 起'; };
      out.textContent = '';
      [['最便宜的拆法', best === 1 ? '不拆' : best + ' 颗'], ['比一颗省', all[1] ? pct(1 - all[best].total / all[1].total) : '一颗做不出来'], ['拆成 2 颗划算', say(two)], ['拆成 4 颗划算', say(four)]]
        .forEach(function (r) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [r[0]]), h('b', {}, [r[1]])])); });
      var some = best; for (i = 1; i <= best; i++) if (all[i] && all[i].total <= 1.05 * all[best].total) { some = i; break; }
      note.textContent = (some < best ? '拆成 ' + some + ' 颗已经只比最便宜的贵 ' + (100 * (all[some].total / all[best].total - 1)).toFixed(1) + '%。' : '') + '晶圆价是 2020 年的估计；封装价、装配出错的机会、测试的本事都是假设，不是报价。设计费和掩膜没有算进来。';
    }
    draw();
  };
  window.LAB_WIDGETS.advpkg_cost.model = { base: BASE, node: NODE, si: SI, dies: dies, system: system, crossover: crossover };
})();
