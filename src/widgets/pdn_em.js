// 一根线里的应力：电流密度、长度、温度、原有的拉应力、过了多久 → 沿线的应力，会不会裂。
// 公式和常数同 asic/pdn/em.py（级数解）；asic/pdn/widget_check.py 拿随机的参数和 Python 对过。
(function () {
  var KB = 8.617e-5, Q = 1.602e-19, Z = 4, B = 50e9, OM = 1e-29, CRIT = 150e6, D0 = 3.69e-10, EA = 0.60, CU = 25.4;
  function rho(t) { return 5.0e-8 * (1 + 1.888e-3 * (t - 200)); }
  function push(j, t) { return Q * Z * rho(t) * j * 1e10 / OM; }                                             // j：MA/cm² → Pa/m
  function spread(t) { var kt = KB * (t + 273.15); return D0 * Math.exp(-EA / kt) / CU * B * OM / (kt * Q); }  // m²/s
  function shape(x, tau) { var s = 0.5 - x, n; for (n = 1; n < 400; n += 2) { var e = Math.exp(-n * n * Math.PI * Math.PI * tau); if (e < 1e-14) break; s -= 4 / (n * n * Math.PI * Math.PI) * Math.cos(n * Math.PI * x) * e; } return s; }
  // 上游端点多久到临界应力，秒；到不了是 null。len：µm；left：线做好时就有的拉应力，MPa
  function crack(j, len, t, left) {
    var g = push(j, t), k = spread(t), L = len * 1e-6, want = (CRIT - (left || 0) * 1e6) / (g * L), a = -9, b = 1.5, i;
    if (want >= 0.5) return null;
    for (i = 0; i < 60; i++) { var m = (a + b) / 2; if (shape(0, Math.pow(10, m)) < want) a = m; else b = m; }
    return Math.pow(10, b) * L * L / k;
  }
  function span(s) { var u = [[31557600, '年'], [86400, '天'], [3600, '小时'], [60, '分钟'], [1, '秒']], k; for (k = 0; k < 5; k++) if (s >= u[k][0] || k === 4) { var v = s / u[k][0]; return (v >= 1e4 ? v.toExponential(0).replace('e+', ' × 10^') : v >= 100 ? v.toFixed(0) : v >= 10 ? v.toFixed(1) : v.toFixed(2)) + ' ' + u[k][1]; } }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pdn_em = function (el) {
    var h = LAB.h, st = { j: 2, len: 20, t: 200, left: 0, at: 60 }, ui = {}, art = h('div', {}), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), row = h('div', { class: 'wrow' });
    var SL = [['j', '电流密度', function (p) { return 0.2 * Math.pow(25, p / 100); }, function (x) { return 100 * Math.log(x / 0.2) / Math.log(25); }, function (x) { return x.toFixed(2) + ' MA/cm²'; }],
      ['len', '线长', function (p) { return 2 * Math.pow(50, p / 100); }, function (x) { return 100 * Math.log(x / 2) / Math.log(50); }, function (x) { return x.toFixed(1) + ' µm'; }],
      ['t', '温度', function (p) { return Math.round(90 + 1.6 * p); }, function (x) { return (x - 90) / 1.6; }, function (x) { return x + ' °C'; }],
      ['left', '原有的拉应力', function (p) { return p; }, function (x) { return x; }, function (x) { return x + ' MPa'; }],
      ['at', '过了多久', function (p) { return p; }, function (x) { return x; }, null]];
    SL.forEach(function (s) {
      var b = h('b', { style: 'min-width:6.2em' }), i = h('input', { type: 'range', min: 0, max: 100, step: 1, 'aria-label': s[1], oninput: function () { st[s[0]] = s[2](+i.value); draw(); } });
      ui[s[0]] = [i, b]; row.appendChild(h('label', {}, [s[1], i, b]));
    });
    el.appendChild(row); el.appendChild(art); el.appendChild(out); el.appendChild(note);
    function draw() {
      var g = push(st.j, st.t), k = spread(st.t), L = st.len * 1e-6, left = st.left * 1e6, tc = crack(st.j, st.len, st.t, st.left), settle = L * L / k, limit = 2 * (CRIT - left) / push(1, st.t) * 1e6;      // limit：1 MA/cm² 时的界线长度，µm
      // “过了多久”滑块：0 是千分之一，60 是裂开的时刻（不裂的线：走到终点的一半），100 是十倍
      var ref = tc || settle * 0.1, now = ref * Math.pow(10, (st.at - 60) / 60 * 3 * (st.at < 60 ? 1 : 0.5)), tau = now * k / (L * L), i;
      SL.forEach(function (s) { ui[s[0]][0].value = Math.round(s[3](st[s[0]])); ui[s[0]][1].textContent = s[4] ? s[4](st[s[0]]) : span(now); });
      var P = 60, T = 30, W = 730, H = 196, top = 320e6, X = function (x) { return P + W * x; }, Y = function (s) { return T + H / 2 * (1 - Math.max(-top, Math.min(top, s)) / top); };
      var f = h('svg', { viewBox: '0 0 820 330', width: 820, height: 330, role: 'img', 'aria-label': '沿线的应力', style: 'max-width:100%;height:auto;display:block' });
      function text(x, y, t, an, css) { f.appendChild(h('text', { x: x, y: y, 'text-anchor': an || 'middle', style: 'fill:var(--ink2);font:12px var(--font);' + (css || ''), text: t })); }
      function line(x0, y0, x1, y1, css) { f.appendChild(h('line', { x1: x0, y1: y0, x2: x1, y2: y1, style: css })); }
      function curve(fn, css) { var d = '', n = 160; for (i = 0; i <= n; i++) d += (d ? 'L' : 'M') + X(i / n).toFixed(1) + ',' + Y(fn(i / n)).toFixed(1); f.appendChild(h('path', { d: d, style: 'fill:none;stroke-linejoin:round;' + css })); }
      text(P, 14, '沿线的应力（MPa）：上面受拉，下面受压', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      [-300, -150, 0, 150, 300].forEach(function (m) { line(P, Y(m * 1e6), P + W, Y(m * 1e6), 'stroke:var(--c-' + (m ? 'grid' : 'axis') + ')'); text(P - 8, Y(m * 1e6) + 4, String(m).replace('-', '−'), 'end'); });
      line(P, Y(CRIT), P + W, Y(CRIT), 'stroke:var(--hot);stroke-width:1.6;stroke-dasharray:7 5'); text(P + W, Y(CRIT) - 6, '到这里就裂', 'end', 'fill:var(--hot)');
      curve(function (x) { return left + g * L * (0.5 - x); }, 'stroke:var(--c-axis);stroke-width:1.6;stroke-dasharray:3 4'); text(P + W, Y(left - g * L / 2) + 16, '点线：等到永远', 'end');
      curve(function (x) { return left + g * L * shape(x, tau); }, 'stroke:var(--s1);stroke-width:2.6');
      // 线本身：两端是钨通孔，裂开之后在上游画一个空洞（大小是示意）
      var y0 = 266, open = tc !== null && now >= tc, hole = open ? Math.min(46, 8 + 10 * Math.sqrt(Math.max(0, now / tc - 1))) : 0;
      f.appendChild(h('rect', { x: P, y: y0, width: W, height: 18, rx: 2, style: 'fill:var(--s1);fill-opacity:.38' }));
      [P - 14, P + W].forEach(function (x) { f.appendChild(h('rect', { x: x, y: y0 - 10, width: 14, height: 38, style: 'fill:var(--ink3)' })); });
      if (hole) f.appendChild(h('path', { d: 'M' + P + ',' + (y0 - 0.5) + ' h' + hole + ' q' + (-hole * 0.25) + ',10 ' + (-hole * 0.55) + ',19 h' + (-hole * 0.45) + ' Z', style: 'fill:var(--paper);stroke:var(--hot);stroke-width:1.6' }));
      text(P + W / 2, y0 + 13, '电子往右走　→', 'middle', 'fill:var(--ink)'); text(P - 7, y0 + 46, '通孔'); text(P + W + 7, y0 + 46, '通孔'); if (hole) text(P + 14, y0 + 46, '空洞（大小是示意）', 'start', 'fill:var(--hot)');
      art.textContent = ''; art.appendChild(f); out.textContent = '';
      [['多久裂开', tc === null ? '裂不了' : span(tc)], ['电流密度 × 长度', (st.j * st.len * 100).toFixed(0) + ' A/cm'], ['不裂的界线', (limit * 100).toFixed(0) + ' A/cm'], ['这么大的电流，多短不裂', (limit / st.j).toFixed(1) + ' µm']]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = tc === null ? '线太短：应力走到点线就停了，两端相差的压力正好顶住电子风，原子不再走。' : open ? '上游那个通孔旁边已经裂开，线还没有断：空洞还要长大。长大的时间和电流密度成反比，这里没有算。' : '上游的原子还在变稀。继续往右拖“过了多久”。';
    }
    draw();
  };
  window.LAB_WIDGETS.pdn_em.model = { push: push, spread: spread, shape: shape, crack: crack };
})();
