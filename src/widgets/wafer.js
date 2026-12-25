// 晶圆、良率、成本：选芯片大小、晶圆直径、缺陷密度和晶圆价格，看能切出几颗、好的几颗、每颗合多少钱。
// 颗数是一格一格数出来的（中心在切割道的交叉点，边缘 3 mm 不能用，切割道 0.08 mm），良率用泊松模型 e^(−面积 × 缺陷密度)。
(function () {
  var EDGE = 3, STREET = 0.08;
  function sites(w, h, dia) {
    var r = dia / 2 - EDGE, out = [], pw = w + STREET, ph = h + STREET, a = Math.ceil(dia / pw), b = Math.ceil(dia / ph);
    for (var i = -a; i < a; i++) for (var j = -b; j < b; j++) {
      var x = i * pw + STREET / 2, y = j * ph + STREET / 2, fx = Math.max(Math.abs(x), Math.abs(x + w)), fy = Math.max(Math.abs(y), Math.abs(y + h));
      if (fx * fx + fy * fy <= r * r) out.push([x, y]);
    }
    return out;
  }
  function model(w, h, dia, d0, price, fixed, volume) {
    var n = sites(w, h, dia).length, y = Math.exp(-w * h / 100 * d0), good = n * y;
    return { dies: n, yield: y, good: good, wafer: price / good, total: price / good + fixed / volume };
  }
  // 固定种子的随机数：同样的设置，每次画出来的缺陷都在同一个位置
  function rng(s) { return function () { s = (s + 0x6D2B79F5) | 0; var t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.wafer = function (el) {
    var h = LAB.h, NS = 'http://www.w3.org/2000/svg', st = { side: 6, dia: 300, d0: 0.2, price: 3000, fixed: 3, vol: 5 };
    var VOL = [100, 1000, 1e4, 1e5, 2e5, 1e6, 1e7], FIX = [0, 1e5, 1e6, 3e6, 1e7, 3e7];
    function wan(v) { return v >= 1e8 ? v / 1e8 + ' 亿' : v >= 1e4 ? v / 1e4 + ' 万' : String(v); }
    function range(label, key, min, max, step, fmt) {
      var b = h('b', {}), r = h('input', { type: 'range', min: min, max: max, step: step, value: st[key], 'aria-label': label, oninput: function () { st[key] = +r.value; draw(); } });
      return { el: h('label', {}, [label, r, b]), show: function () { b.textContent = fmt(st[key]); } };
    }
    var rs = [range('芯片边长', 'side', 1, 25, 0.5, function (v) { return v + ' mm（' + (v * v).toFixed(v < 3 ? 2 : 0) + ' mm²）'; }), range('每平方厘米几个缺陷', 'd0', 0, 1, 0.05, function (v) { return v.toFixed(2); }),
      range('一片晶圆多少钱', 'price', 500, 15000, 500, function (v) { return v + ' 元'; }), range('一次性投入', 'fixed', 0, FIX.length - 1, 1, function (v) { return wan(FIX[v]) + ' 元'; }),
      range('一共做多少颗', 'vol', 0, VOL.length - 1, 1, function (v) { return wan(VOL[v]) + ' 颗'; })];
    var dia = h('div', { class: 'seg', role: 'group', 'aria-label': '晶圆直径' });
    [200, 300].forEach(function (d) { dia.appendChild(h('button', { type: 'button', 'data-d': d, onclick: function () { st.dia = d; draw(); } }, [d + ' mm'])); });
    var svg = document.createElementNS(NS, 'svg'), side = h('div', {}), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote' });
    svg.setAttribute('viewBox', '-155 -155 310 310'); svg.setAttribute('width', '330'); svg.setAttribute('height', '330'); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', '晶圆图：绿的好，红的坏');
    side.style.cssText = 'flex:1;min-width:340px';
    var ctl = h('div', {}); ctl.style.cssText = 'display:grid;gap:8px;justify-items:start';
    ctl.appendChild(h('label', { style: 'display:inline-flex;gap:8px;align-items:center;font:600 13.5px var(--font);color:var(--ink2)' }, ['晶圆直径', dia]));
    rs.forEach(function (r) { r.el.style.cssText = 'display:grid;grid-template-columns:9.5em 190px auto;gap:10px;align-items:center;font:600 13.5px var(--font);color:var(--ink2)'; ctl.appendChild(r.el); });
    side.appendChild(ctl);
    el.appendChild(h('div', { class: 'wrow' }, [svg, side])); el.appendChild(out); el.appendChild(note);

    function node(tag, at) { var e = document.createElementNS(NS, tag); for (var k in at) e.setAttribute(k, at[k]); return e; }
    function draw() {
      var w = st.side, m = model(w, w, st.dia, st.d0, st.price, FIX[st.fixed], VOL[st.vol]), all = sites(w, w, st.dia), rnd = rng(7), hit = {}, dots = [], R = st.dia / 2;
      rs.forEach(function (r) { r.show(); });
      [].forEach.call(dia.children, function (b) { var on = +b.getAttribute('data-d') === st.dia; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
      // 整片晶圆上撒多少个缺陷：缺陷密度 × 面积。落在哪颗芯片上，哪颗就坏
      var n = Math.round(st.d0 * Math.PI * R * R / 100);
      for (var k = 0; k < n; k++) { var a = 2 * Math.PI * rnd(), q = R * Math.sqrt(rnd()); dots.push([q * Math.cos(a), q * Math.sin(a)]); }
      dots.forEach(function (d) { all.forEach(function (s, i) { if (d[0] >= s[0] && d[0] <= s[0] + w && d[1] >= s[1] && d[1] <= s[1] + w) hit[i] = 1; }); });
      svg.textContent = '';
      svg.appendChild(node('circle', { cx: 0, cy: 0, r: R, class: 'f-io', 'stroke-width': 1 }));
      var bad = 0, good = [], dead = [];
      all.forEach(function (s, i) { var p = 'M' + s[0].toFixed(2) + ',' + s[1].toFixed(2) + 'h' + w + 'v' + w + 'h' + (-w) + 'z'; if (hit[i]) { bad++; dead.push(p); } else good.push(p); });
      svg.appendChild(node('path', { d: good.join(''), class: 'b-mem', opacity: .8 })); svg.appendChild(node('path', { d: dead.join(''), class: 'b-hot', opacity: .85 }));
      if (n <= 400) dots.forEach(function (d) { svg.appendChild(node('circle', { cx: d[0].toFixed(1), cy: d[1].toFixed(1), r: 1.3, class: 'b-ink' })); });
      out.textContent = '';
      [['一片能切出', m.dies + ' 颗'], ['良率（模型）', (100 * m.yield).toFixed(1) + '%'], ['每片好的', Math.round(m.good) + ' 颗'], ['每颗分摊的晶圆钱', m.wafer.toFixed(2) + ' 元'], ['再加上一次性投入', m.total.toFixed(2) + ' 元']]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = '图上随机撒了 ' + n + ' 个缺陷，坏了 ' + bad + ' 颗，好的占 ' + (all.length ? (100 * (1 - bad / all.length)).toFixed(1) : '0') + '%。一次抽样和模型的平均值差一点是正常的。价格和投入是可以拖动的假设，不是报价。';
    }
    draw();
  };
  window.LAB_WIDGETS.wafer.model = { sites: sites, model: model };
})();
