/* 漏网的坏片和测试时间：拖动面积、缺陷密度、覆盖率、链的条数……看每百万颗放行的里有几颗坏的，测一颗要多久、合多少钱。
   公式和 asic/dft/py/cost.py 一样：良率 e^(−面积 × 缺陷密度)，漏网率 1 − 良率^(1 − 覆盖率)。 */
(function () {
  'use strict';
  var M = {
    yield: function (area, d0) { return Math.exp(-area / 100 * d0); },                       // 面积 mm²，缺陷密度 个/cm²
    ppm: function (y, cover) { return 1e6 * (1 - Math.pow(y, 1 - cover)); },
    cycles: function (ffs, chains, vectors) { var l = Math.ceil(ffs / chains); return vectors * (l + 1) + l; }
  };
  var COVER = [0, 0.5, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.998, 0.999, 0.9999], FFS = [100, 1000, 1056, 5000, 20000, 100000, 500000, 2000000], CHAINS = [1, 4, 16, 64, 256, 1024], VEC = [50, 100, 200, 500, 1000, 2000, 5000, 10000];

  function escapes(el) {
    var h = window.LAB.h, st = { area: 50, d0: 0.4, cover: 6, ffs: 2, chains: 0, vec: 3, mhz: 50, price: 600 };
    function comma(x) { return Math.round(x).toString().replace(/\B(?=(\d{3})+$)/g, ','); }
    function pct(t) { return +(100 * t).toFixed(2) + '%'; }
    var rows = [];
    function range(label, key, min, max, step, fmt) {
      var b = h('b', { style: 'font:700 13.5px var(--mono);color:var(--ink)' }), r = h('input', { type: 'range', min: min, max: max, step: step, value: st[key], style: 'width:166px', 'aria-label': label, oninput: function () { st[key] = +r.value; paint(); } });
      rows.push(function () { var t = fmt(st[key]); b.textContent = t; r.setAttribute('aria-valuetext', t); });
      return h('label', { style: 'display:grid;grid-template-columns:9.8em 170px auto;gap:10px;align-items:center;font:600 13.5px var(--font);color:var(--ink2)' }, [label, r, b]);
    }
    function box(title, kids) { return h('div', { style: 'flex:1 1 380px;min-width:340px;display:grid;gap:8px;align-content:start' }, [h('div', { style: 'font-weight:680;color:var(--ink)', text: title })].concat(kids)); }
    var out1 = h('div', { class: 'readouts' }), out2 = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(h('div', { class: 'wrow', style: 'align-items:flex-start;gap:18px 34px' }, [
      box('放行的里面有几颗坏的', [
        range('芯片面积', 'area', 1, 400, 1, function (v) { return v + ' mm²'; }),
        range('每平方厘米几个缺陷', 'd0', 0.05, 1, 0.05, function (v) { return v.toFixed(2); }),
        range('测试的覆盖率', 'cover', 0, COVER.length - 1, 1, function (v) { return pct(COVER[v]); }), out1]),
      box('测一颗要多久', [
        range('触发器个数', 'ffs', 0, FFS.length - 1, 1, function (v) { return comma(FFS[v]); }),
        range('分成几条链', 'chains', 0, CHAINS.length - 1, 1, function (v) { return CHAINS[v] + ' 条'; }),
        range('几组向量', 'vec', 0, VEC.length - 1, 1, function (v) { return comma(VEC[v]) + ' 组'; }),
        range('移位频率', 'mhz', 10, 200, 10, function (v) { return v + ' MHz'; }),
        range('测试机每小时', 'price', 100, 3000, 100, function (v) { return v + ' 元'; }), out2])
    ]));
    el.appendChild(note);
    function fill(out, items) { out.textContent = ''; items.forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', { text: x[0] }), h('b', { text: x[1] })])); }); }
    function paint() {
      rows.forEach(function (f) { f(); });
      var y = M.yield(st.area, st.d0), t = COVER[st.cover], bad = M.ppm(y, t), cyc = M.cycles(FFS[st.ffs], CHAINS[st.chains], VEC[st.vec]), sec = cyc / (st.mhz * 1e6), fen = 100 * sec * st.price / 3600;
      fill(out1, [['良率', pct(y)], ['每百万颗放行的里，坏的有', comma(bad) + ' 颗']]);
      fill(out2, [['周期数', comma(cyc)], ['时间', sec >= 1 ? sec.toFixed(2) + ' s' : (1e3 * sec).toFixed(sec < 0.001 ? 4 : 2) + ' ms'], ['测试费', fen >= 100 ? (fen / 100).toFixed(2) + ' 元' : fen.toFixed(fen < 0.1 ? 4 : 2) + ' 分']]);
      note.textContent = '良率 ' + pct(y) + '，说的是测试之前有多少颗是好的；覆盖率改变不了它，只改变坏的那些有多少混了过去。测试机的价钱是可以拖动的假设，不是报价；换片、上电、测模拟电路的时间都没有算进来。';
    }
    paint();
  }
  escapes.model = M;
  window.LAB_WIDGETS.escapes = escapes;
})();
