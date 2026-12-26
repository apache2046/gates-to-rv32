// 去耦电容的配法：每种几只、接得多近、电流跳多大 → 电源的阻抗曲线和目标。
// 电容的数据是页面里 id="si-caps-data" 的 JSON，来自 pcb/si/data/caps.csv；算法和 pcb/si/decap.py 一样，pcb/si/widget_check.py 对过。
(function () {
  var REG = [0.05, 200e-9];                                            // 稳压器：假设像 50 mΩ 串 200 nH

  // 一只电容连同接线的阻抗 [实部, 虚部]
  function cap(c, link, f) { var w = 2 * Math.PI * f; return [c.esr, w * (c.esl + link) - 1 / (w * c.farad * c.left)]; }
  // caps: 电容表；n: 每种几只；link: 连接电感（亨）
  function network(caps, n, link, f) {
    var w = 2 * Math.PI * f, m = REG[0] * REG[0] + w * w * REG[1] * REG[1], g = REG[0] / m, b = -w * REG[1] / m;
    caps.forEach(function (c, k) { if (n[k]) { var z = cap(c, link, f), q = z[0] * z[0] + z[1] * z[1]; g += n[k] * z[0] / q; b -= n[k] * z[1] / q; } });
    return 1 / Math.sqrt(g * g + b * b);
  }
  function sweep(caps, n, link, lo, hi, count) {
    var out = [], k, f;
    for (k = 0; k <= count; k++) { f = lo * Math.pow(hi / lo, k / count); out.push([f, network(caps, n, link, f)]); }
    return out;
  }
  function top(caps, n, link) { return sweep(caps, n, link, 1e6, 1e8, 600).reduce(function (a, p) { return p[1] > a[1] ? p : a; }); }
  function reach(caps, n, link, target) {
    var s = sweep(caps, n, link, 1e6, 1e9, 600), k;
    for (k = 0; k < s.length; k++) if (s[k][1] > target) return s[k][0];
    return 1e9;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.si_decap = function (el) {
    var h = LAB.h, caps = JSON.parse(document.getElementById('si-caps-data').textContent), st = { n: [0, 0, 4, 0, 1], link: 1.1, amps: 0.27 };
    var art = h('div', {}), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote' }), shown = [], row = h('div', { class: 'wrow' });
    caps.forEach(function (c, k) {
      var b = h('b', { style: 'min-width:1.2em;text-align:center' }); shown.push(b);
      function add(d) { return function () { st.n[k] = Math.max(0, Math.min(12, st.n[k] + d)); draw(); }; }
      row.appendChild(h('span', { style: 'display:inline-flex;align-items:center;gap:6px;margin-right:10px' }, [c.label.replace(/ 0\d+$/, ''), h('button', { class: 'b', type: 'button', 'aria-label': c.label + ' 少一只', onclick: add(-1) }, ['−']), b, h('button', { class: 'b', type: 'button', 'aria-label': c.label + ' 多一只', onclick: add(1) }, ['+'])]));
    });
    var bl = h('b', {}), il = h('input', { type: 'range', min: 0.3, max: 5, step: 0.1, 'aria-label': '连接电感', oninput: function () { st.link = +il.value; draw(); } });
    var ba = h('b', {}), ia = h('input', { type: 'range', min: 0, max: 100, step: 1, 'aria-label': '电流的跳变', oninput: function () { st.amps = 0.05 * Math.pow(60, ia.value / 100); draw(); } });
    function preset(n, link) { return function () { st.n = n.slice(); st.link = link; draw(); }; }
    el.appendChild(row);
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['每只的连接电感', il, bl]), h('label', {}, ['电流一次跳', ia, ba])]));
    el.appendChild(h('div', { class: 'wrow' }, [
      h('button', { class: 'b', type: 'button', onclick: preset([0, 0, 4, 0, 1], 1.1) }, ['1 × 10 µF，4 × 100 nF']), h('button', { class: 'b', type: 'button', onclick: preset([0, 0, 4, 0, 1], 3.2) }, ['同样这些，拉远了接']),
      h('button', { class: 'b', type: 'button', onclick: preset([4, 0, 4, 0, 1], 1.1) }, ['混进 4 只 1 nF']), h('button', { class: 'b', type: 'button', onclick: preset([0, 0, 0, 8, 0], 1.1) }, ['8 只都用 4.7 µF'])]));
    el.appendChild(art); el.appendChild(out); el.appendChild(note);

    function draw() {
      var link = st.link * 1e-9, target = 3.3 * 0.05 / st.amps, all = sweep(caps, st.n, link, 1e5, 1e9, 420), L = 64, T = 30, W = 700, H = 250, k;
      var X = function (f) { return L + W * (Math.log(f) / Math.LN10 - 5) / 4; }, Y = function (z) { return T + H * (1 - Math.log(z) / Math.LN10) / 4; };       // 10 Ω 到 1 mΩ
      var g = h('svg', { viewBox: '0 0 820 326', width: 820, height: 326, role: 'img', 'aria-label': '电源的阻抗随频率变化', style: 'max-width:100%;height:auto;display:block' });
      function add(tag, a) { g.appendChild(h(tag, a)); }
      function text(x, y, t, a, css) { add('text', { x: x, y: y, 'text-anchor': a || 'middle', style: 'fill:var(--ink2);font:11.5px var(--font);' + (css || ''), text: t }); }
      function path(pts, css) { add('path', { d: 'M' + pts.map(function (p) { return X(p[0]).toFixed(1) + ',' + Math.max(T, Math.min(T + H, Y(p[1]))).toFixed(1); }).join(' L'), style: 'fill:none;stroke-linejoin:round;' + css }); }
      text(6, 14, '从芯片往外看，电源的阻抗', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      [10, 1, 0.1, 0.01, 0.001].forEach(function (z) { add('line', { x1: L, y1: Y(z), x2: L + W, y2: Y(z), style: 'stroke:var(--c-grid)' }); text(L - 8, Y(z) + 4, z < 0.1 ? z * 1000 + ' mΩ' : z + ' Ω', 'end'); });
      ['100 kHz', '1 MHz', '10 MHz', '100 MHz', '1 GHz'].forEach(function (t, i) { text(X(Math.pow(10, 5 + i)), T + H + 18, t); });
      // 1 – 100 MHz 里高过目标的地方涂红
      all.forEach(function (p, i) { if (i && p[1] > target && p[0] >= 1e6 && p[0] <= 1.01e8) add('rect', { x: X(all[i - 1][0]), y: T, width: X(p[0]) - X(all[i - 1][0]) + 0.5, height: H, style: 'fill:var(--hot,#c23b22);fill-opacity:.13' }); });
      caps.forEach(function (c, i) {
        if (!st.n[i]) return;
        var pts = []; for (k = 0; k <= 160; k++) { var f = Math.pow(10, 5 + k / 40), z = cap(c, link, f); pts.push([f, Math.sqrt(z[0] * z[0] + z[1] * z[1]) / st.n[i]]); }
        path(pts, 'stroke:var(--ink3);stroke-width:1.2;stroke-dasharray:4 4');
      });
      path([[1e5, target], [1e9, target]], 'stroke:var(--s2);stroke-width:2;stroke-dasharray:7 4');
      text(L + W + 6, Y(target) + 4, '目标', 'start', 'fill:var(--ink)');
      path(all, 'stroke:var(--s1);stroke-width:2.6');
      text(L + W / 2, 320, '灰色虚线是每一种电容单独的贡献');
      art.textContent = ''; art.appendChild(g);
      st.n.forEach(function (n, i) { shown[i].textContent = n; });
      il.value = st.link; bl.textContent = st.link.toFixed(1) + ' nH'; ia.value = Math.round(100 * Math.log(st.amps / 0.05) / Math.log(60)); ba.textContent = st.amps.toFixed(2) + ' A';
      var m = top(caps, st.n, link), far = reach(caps, st.n, link, target), n = st.n.reduce(function (a, b) { return a + b; }, 0);
      out.textContent = '';
      [['目标', target < 0.1 ? (1000 * target).toFixed(0) + ' mΩ' : target.toFixed(2) + ' Ω'], ['1 – 100 MHz 里最高', m[1].toFixed(2) + ' Ω'], ['在', (m[0] / 1e6).toFixed(1) + ' MHz'], ['达标到', far <= 1.0001e6 ? '1 MHz 就不够' : far >= 1e9 ? '1 GHz 以上' : (far / 1e6).toFixed(0) + ' MHz'], ['一共', n + ' 只']]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = (m[1] > target ? '红色的频段里，电流按这个幅度跳，电压会抖出 5% 以外。' : '1 – 100 MHz 处处低于目标。') + ' 稳压器假设像 50 mΩ 串 200 nH；平面自己的电容没有算。';
    }
    draw();
  };
  window.LAB_WIDGETS.si_decap.model = { network: network, top: top, reach: reach };
})();
