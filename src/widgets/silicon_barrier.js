// 沿着沟道的那道坝：拧沟道长度、栅压、漏压，和两头多掺的杂质。解法和 asic/device/barrier.py 是同一套，在浏览器里现算；
// asic/device/widget_check.py 拿随机的参数和 Python 那一份对过（make widgets）。绿点是页面里 id="silicon-short-data" 的 ngspice 数据。
(function () {
  var Q = 1.602176634e-19, VT = 1.380649e-23 * 298.15 / Q, EPS0 = 8.8541878128e-14, ESI = 11.7 * EPS0, COX = 3.9 * EPS0 / 4.148e-7, NA = 4.4e17, VFB = -0.892, TIP = 1e-6;
  var END = 0.56 + VT * Math.log(NA / (1e10 * Math.pow(298.15 / 300, 2.54) * Math.exp(6726 * (1 / 300 - 1 / 298.15))));

  // 沟道表面的电势，从源极到漏极。length、reach 用厘米
  function dam(length, vg, vd, extra, reach) {
    var span = length - 2 * TIP, n = 240, h = span / n, i, k, m, l, r, big, x = [], na = [], psi = [], deep = [];
    var a = new Float64Array(n + 1), b = new Float64Array(n + 1), c = new Float64Array(n + 1), d = new Float64Array(n + 1), cc = new Float64Array(n + 1), s = new Float64Array(n + 1);
    for (i = 0; i <= n; i++) { x.push(i * h); na.push(NA + extra * (Math.exp(-x[i] / reach) + Math.exp(-(span - x[i]) / reach))); psi.push(END + vd * x[i] / span); }
    for (k = 0; k < 200; k++) {
      for (i = 0; i <= n; i++) deep[i] = Math.sqrt(2 * ESI * Math.max(psi[i], 0.05) / Q / na[i]);
      cc[0] = s[0] = 0;
      for (i = 1; i < n; i++) {
        l = ESI * (deep[i] + deep[i - 1]) / 2 / h; r = ESI * (deep[i] + deep[i + 1]) / 2 / h;
        a[i] = l; c[i] = r; b[i] = -l - r - (COX + ESI / deep[i]) * h;
        d[i] = -(l * (psi[i - 1] - psi[i]) + r * (psi[i + 1] - psi[i]) + (COX * (vg - VFB - psi[i]) - Q * na[i] * deep[i]) * h);
        m = b[i] - a[i] * cc[i - 1]; cc[i] = c[i] / m; s[i] = (d[i] - a[i] * s[i - 1]) / m;
      }
      s[n] = 0; big = 0;
      for (i = n - 1; i > 0; i--) { s[i] -= cc[i] * s[i + 1]; psi[i] += s[i]; big = Math.max(big, Math.abs(s[i])); }
      if (big < 1e-9) return { x: x, psi: psi };
    }
    throw new Error('dam');
  }
  function flow(length, vg, vd, extra, reach) {
    var r = dam(length, vg, vd, extra, reach), low = Math.min.apply(null, r.psi), thin = 0;
    r.psi.forEach(function (p) { thin += Math.exp((low - p) / VT); });
    return length * Math.exp(low / VT) * (1 - Math.exp(-vd / VT)) / (thin * r.x[1]);
  }
  function threshold(length, vd, extra, reach, mark) {
    var lo = -0.5, hi = 1.6, mid, k;
    for (k = 0; k < 24; k++) { mid = (lo + hi) / 2; if (flow(length, mid, vd, extra, reach) > mark) hi = mid; else lo = mid; }
    return mid;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.silicon_barrier = function (el) {
    var h = LAB.h, REACH = 6e-6, LONG = 20e-4, LENS = [0.06, 0.08, 0.1, 0.12, 0.15, 0.18, 0.25, 0.4, 0.7, 1.5, 4, 20], memo = {}, busy = false;
    var data = document.getElementById('silicon-short-data'), real = data ? JSON.parse(data.textContent) : [], base = 0.495;
    var st = { l: 0.15, g: 0, d: 1.8, e: 0 };
    function range(lo, hi, step, name, fn) { var r = h('input', { type: 'range', min: lo, max: hi, step: step, 'aria-label': name, oninput: function () { fn(+r.value); ask(); } }); return r; }
    var rl = range(0, 100, 1, '沟道长度', function (v) { st.l = 0.06 * Math.pow(1 / 0.06, v / 100); }), rg = range(-0.3, 1.2, 0.02, '栅压', function (v) { st.g = v; });
    var rd = range(0.05, 1.8, 0.05, '漏压', function (v) { st.d = v; }), re = range(0, 15, 0.5, '两头多掺', function (v) { st.e = v * 1e17; });
    var ll = h('b', {}), lg = h('b', {}), ld = h('b', {}), le = h('b', {});
    function preset(o) { return function () { for (var k in o) st[k] = o[k]; draw(); }; }
    function button(text, o) { return h('button', { class: 'b', type: 'button', onclick: preset(o) }, [text]); }
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['沟道长', rl, ll]), h('label', {}, ['栅压', rg, lg]), h('label', {}, ['漏压', rd, ld]), h('label', {}, ['两头多掺', re, le])]));
    el.appendChild(h('div', { class: 'wrow' }, [button('长沟道，漏压 1.8 V', { l: 1, g: 0, d: 1.8 }), button('0.15 µm，漏压 0.05 V', { l: 0.15, g: 0, d: 0.05 }), button('0.15 µm，漏压 1.8 V', { l: 0.15, g: 0, d: 1.8 }), button('0.06 µm：管不住了', { l: 0.06, g: 0, d: 1.8, e: 0 }), button('两头掺浓 9 × 10¹⁷', { e: 9e17 })]));
    var art = h('div', { style: 'display:flex;flex-wrap:wrap;gap:8px 20px;justify-content:center' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    [art, out, note].forEach(function (x) { el.appendChild(x); });
    function times(v) {
      if (v < 1e5) return v >= 1000 ? Math.round(v).toLocaleString('en-US') : v.toFixed(v < 10 ? 1 : 0);
      var e = Math.floor(Math.log(v) / Math.LN10);
      return (v / Math.pow(10, e)).toFixed(1) + ' × 10' + String(e).split('').map(function (c) { return '⁰¹²³⁴⁵⁶⁷⁸⁹'[+c]; }).join('');
    }
    function put(g, tag, at) { g.appendChild(h(tag, at)); }
    function word(g, x, y, s, a, extra) { put(g, 'text', { x: x, y: y, 'text-anchor': a || 'middle', style: 'fill:var(--ink2);font:11px var(--font);' + (extra || ''), text: s }); }
    function svg(W, H, title) { var g = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': title, style: 'max-width:100%;height:auto' }); word(g, 6, 15, title, 'start', 'fill:var(--ink);font:650 12.5px var(--font)'); return g; }

    // 阈值随长度的那条曲线：只和两头掺多少有关，算一次记住
    function family(e) {
      if (!memo[e]) {
        var mark = flow(LONG, base, 0.05, e, REACH);
        memo[e] = { mark: mark, low: LENS.map(function (l) { return threshold(l * 1e-4, 0.05, e, REACH, mark); }) };
      }
      return memo[e];
    }
    function draw() {
      busy = false;
      var len = st.l * 1e-4, fam = family(st.e), r = dam(len, st.g, st.d, st.e, REACH), far = dam(1e-4, st.g, st.d, st.e, REACH);
      rl.value = 100 * Math.log(st.l / 0.06) / Math.log(1 / 0.06); rg.value = st.g; rd.value = st.d; re.value = st.e / 1e17;
      ll.textContent = st.l.toFixed(st.l < 0.2 ? 3 : 2) + ' µm'; lg.textContent = st.g.toFixed(2).replace('-', '−') + ' V'; ld.textContent = st.d.toFixed(2) + ' V'; le.textContent = (st.e / 1e17).toFixed(1) + ' × 10¹⁷';
      var top = END - Math.min.apply(null, r.psi), ref = END - Math.min.apply(null, far.psi.slice(100, 141));       // 坝顶；参照：1 微米长的管子中段
      var a = threshold(len, 0.05, st.e, REACH, fam.mark), b = threshold(len, 1.8, st.e, REACH, fam.mark), leak = flow(len, 0, st.d, st.e, REACH) / flow(LONG, 0, st.d, st.e, REACH) * LONG / len;
      art.textContent = '';
      var W = 460, g = svg(W, 330, '电子从源极往漏极看：地面有多高（eV）'), x0 = 90, x1 = 372, y = function (e) { return 44 + 246 * (1 - e) / 3; }, n = r.x.length - 1, i;
      var pts = r.psi.map(function (p, k) { return [x0 + (x1 - x0) * k / n, y(END - p)]; });
      [0.5, 0, -0.5, -1, -1.5].forEach(function (v) { put(g, 'line', { x1: 40, y1: y(v), x2: W - 10, y2: y(v), style: 'stroke:var(--c-grid)' }); word(g, 34, y(v) + 4, String(v).replace('-', '−'), 'end'); });
      put(g, 'rect', { x: 40, y: y(0), width: x0 - 40, height: 290 - y(0), style: 'fill:var(--s1);fill-opacity:.45' });
      put(g, 'rect', { x: x1, y: y(-st.d), width: W - 10 - x1, height: 290 - y(-st.d), style: 'fill:var(--s1);fill-opacity:.45' });
      put(g, 'path', { d: 'M' + x0 + ',290 L' + pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' L') + ' L' + x1 + ',290Z', style: 'fill:var(--ink);fill-opacity:.13;stroke:var(--ink);stroke-width:2' });
      put(g, 'line', { x1: x0, y1: y(ref), x2: x1, y2: y(ref), style: 'stroke:var(--s2);stroke-dasharray:6 4;stroke-width:1.6' });
      // 越往高处电子越稀：每高 kT 少到 1/e，用固定的一把随机点画出来
      for (i = 0; i < 90; i++) {
        var u = (i * 0.618034) % 1, up = -Math.log(1 - (i + 0.5) / 90) * VT * 1.6;
        put(g, 'circle', { cx: 44 + u * (x0 - 50), cy: Math.max(30, y(up) - 3), r: 2, style: 'fill:var(--s1)' });
      }
      word(g, (40 + x0) / 2, y(0) + 22, '源极', 'middle', 'fill:var(--ink)'); word(g, (x1 + W - 10) / 2, Math.min(282, y(-st.d) + 22), '漏极', 'middle', 'fill:var(--ink)');
      word(g, (x0 + x1) / 2, y(Math.max(ref, top)) - 8, '虚线：1 µm 长的管子坝有多高', 'middle'); word(g, (x0 + x1) / 2, 306, '沟道 ' + (st.l * 1000).toFixed(0) + ' nm（横向不按比例）');
      art.appendChild(g);
      g = svg(336, 330, '阈值随沟道长度（漏压 0.05 V）');
      var X = function (l) { return 44 + 276 * Math.log(l / 0.06) / Math.log(20 / 0.06); }, Y = function (v) { return 40 + 236 * (0.9 - Math.max(-0.05, Math.min(0.95, v))) / 0.95; };
      [0, 0.2, 0.4, 0.6, 0.8].forEach(function (v) { put(g, 'line', { x1: 44, y1: Y(v), x2: 320, y2: Y(v), style: 'stroke:var(--c-grid)' }); word(g, 38, Y(v) + 4, String(v), 'end'); });
      [0.1, 0.2, 0.5, 1, 2, 5, 20].forEach(function (l) { word(g, X(l), 306, String(l)); });
      word(g, 182, 322, '沟道长，微米（取对数）');
      put(g, 'path', { d: 'M' + LENS.map(function (l, k) { return X(l).toFixed(1) + ',' + Y(fam.low[k]).toFixed(1); }).join(' L'), style: 'fill:none;stroke:var(--s1);stroke-width:2.4;stroke-linejoin:round' });
      real.forEach(function (q) { put(g, 'circle', { cx: X(q[0]), cy: Y(q[1]), r: 3.6, style: 'fill:var(--s3)' }); });
      put(g, 'circle', { cx: X(st.l), cy: Y(a), r: 6, style: 'fill:var(--s2);stroke:var(--paper);stroke-width:2' });
      if (real.length) word(g, 320, 290, '绿点：ngspice 里的 SKY130', 'end');
      art.appendChild(g);
      out.textContent = '';
      [['坝高', top.toFixed(3) + ' eV'], ['比长沟道' + (top - ref > 5e-4 ? '高' : '矮'), Math.abs((ref - top) * 1e3).toFixed(0) + ' meV'], ['阈值', a.toFixed(3) + ' V'], ['漏压加 1 V，阈值掉', ((a - b) / 1.75 * 1e3).toFixed(0) + ' mV'], ['栅压 0 V 的漏电，是同宽 20 µm 管子的几倍', times(leak)]]
        .forEach(function (q) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [q[0]]), h('b', {}, [q[1].replace(/^-/, '−')])])); });
      note.textContent = ref - top > 0.15 ? '坝被两头一起拆低了，栅极说了不算：这只管子关不住。要么把两头掺浓，要么换一种栅极能包住沟道的结构。'
        : ref - top > 0.02 ? '源极和漏极的电场从两边伸进来，坝顶比长沟道的低 ' + ((ref - top) * 1e3).toFixed(0) + ' meV。坝每矮 60 meV，翻过去的电子多十倍。'
          : top - ref > 0.02 ? '两头多掺的杂质把坝垫高了，比长沟道的还高 ' + ((top - ref) * 1e3).toFixed(0) + ' meV，所以短管子的阈值反而更高。'
          : '坝顶是平的，高度只听栅极的。漏极再低，水也不会更快地翻过来。';
    }
    function ask() { if (busy) return; busy = true; requestAnimationFrame(draw); }
    draw();
  };
  window.LAB_WIDGETS.silicon_barrier.model = { dam: dam, flow: flow, threshold: threshold };
})();
