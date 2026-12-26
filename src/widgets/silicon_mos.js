// 一只长沟道 N 管：拧栅压、漏压、掺杂和氧化层，看能带、沟道和电流。解法和 asic/device/mos.py 是同一套，在浏览器里现算；
// asic/device/widget_check.py 拿随机的参数和 Python 那一份对过（make widgets）。
(function () {
  var Q = 1.602176634e-19, VT = 1.380649e-23 * 300 / Q, EPS0 = 8.8541878128e-14, ESI = 11.7 * EPS0, EOX = 3.9 * EPS0, NI = 1e10, EG = 1.12, MU = 307;

  function brake(s) { var a = Math.abs(s); return a <= VT ? s : VT * (1 + Math.log(a / VT)) * (s > 0 ? 1 : -1); }
  function tridiag(a, b, c, d) {
    var n = b.length, cc = new Float64Array(n), x = new Float64Array(n), i, m;
    cc[0] = c[0] / b[0]; x[0] = d[0] / b[0];
    for (i = 1; i < n; i++) { m = b[i] - a[i] * cc[i - 1]; cc[i] = c[i] / m; x[i] = (d[i] - a[i] * x[i - 1]) / m; }
    for (i = n - 2; i >= 0; i--) x[i] -= cc[i] * x[i + 1];
    return x;
  }

  // 栅极 / 氧化层 / P 型硅，从表面往深处 0.4 微米
  function Mos(tox, na) {
    var x = [0], h = 5e-9, i, m;
    while (x[x.length - 1] + 1.3 * h < 4e-5) { x.push(x[x.length - 1] + h); h = Math.min(h * 1.08, 2e-6); }
    x.push(4e-5); m = x.length;
    this.x = x; this.h = []; this.w = []; this.cox = EOX / tox; this.na = na;
    for (i = 0; i < m - 1; i++) this.h.push(x[i + 1] - x[i]);
    for (i = 0; i < m; i++) this.w.push(((i ? this.h[i - 1] : 0) + (i < m - 1 ? this.h[i] : 0)) / 2);
    this.phif = VT * Math.log(na / NI); this.vfb = -(EG / 2 + this.phif);
    this.wd = Math.sqrt(2 * ESI * 2 * this.phif / Q / na);
    this.vth = this.vfb + 2 * this.phif + Q * na * this.wd / this.cox;
    this.swing = VT * Math.LN10 * (1 + ESI / this.wd / this.cox);
    this.psi = new Float64Array(m); this.n = new Float64Array(m); this.p = new Float64Array(m);
  }
  Mos.prototype.solve = function (vg, vc) {
    var m = this.x.length, few = NI * NI / this.na * Math.exp(-(vc || 0) / VT), k, i, l, r, up, s, big, psi = this.psi;
    var a = new Float64Array(m), b = new Float64Array(m), c = new Float64Array(m), d = new Float64Array(m);
    b[m - 1] = 1;
    for (k = 0; k < 200; k++) {
      for (i = 0; i < m; i++) { this.n[i] = few * Math.exp(psi[i] / VT); this.p[i] = this.na * Math.exp(-psi[i] / VT); }
      for (i = 0; i < m - 1; i++) {
        l = i ? ESI / this.h[i - 1] : this.cox; up = i ? psi[i - 1] : vg - this.vfb; r = ESI / this.h[i];
        a[i] = l; c[i] = r;
        d[i] = -(l * (up - psi[i]) + r * (psi[i + 1] - psi[i]) + Q * (this.p[i] - this.n[i] - this.na) * this.w[i]);
        b[i] = -l - r - Q * (this.n[i] + this.p[i]) / VT * this.w[i];
      }
      s = tridiag(a, b, c, d); big = 0;
      for (i = 0; i < m; i++) { psi[i] += brake(s[i]); big = Math.max(big, Math.abs(s[i])); }
      if (big < 1e-10) return this;
    }
    throw new Error('poisson');
  };
  Mos.prototype.sheet = function () { var t = 0, i; for (i = 0; i < this.x.length; i++) t += this.n[i] * this.w[i]; return Q * t; };
  // 沟道的水位从源端的 0 走到漏端的 vd，一小段一小段地积分（辛普森）。乘上 迁移率 x 宽 / 长 就是电流
  Mos.prototype.current = function (vg, vd, steps) {
    var t, k, sum = 0; steps = steps || 16;
    for (k = 0; k <= steps; k++) { t = k / steps; sum += (k === 0 || k === steps ? 1 : k % 2 ? 4 : 2) * this.solve(vg, vd * t * t).sheet() * 2 * vd * t; }
    return sum / 3 / steps;
  };
  // 沿着沟道每个位置有多少电子、耗尽层多深：位置由“每一段的电流都一样大”反推出来
  Mos.prototype.along = function (vg, vd) {
    var n = 40, k, q = [], v = [], s = [0], deep = [];
    for (k = 0; k <= n; k++) {
      v.push(vd * k / n); q.push(this.solve(vg, v[k]).sheet());
      deep.push(Math.sqrt(2 * ESI * Math.max(0, this.psi[0]) / Q / this.na));
      if (k) s.push(s[k - 1] + (q[k] + q[k - 1]) / 2 * Math.max(vd / n, 1e-12));
    }
    return q.map(function (c, i) { return { at: vd > 0 && s[n] > 0 ? s[i] / s[n] : i / n, q: c, deep: deep[i] }; });
  };

  var SUP = '⁰¹²³⁴⁵⁶⁷⁸⁹';
  function pow(k) { return '10' + (k < 0 ? '⁻' : '') + String(Math.abs(k)).split('').map(function (c) { return SUP.charAt(+c); }).join(''); }
  function minus(s) { return String(s).replace('-', '−'); }
  function amp(v) {
    if (!(v > 1e-24)) return '几乎 0';
    var k = Math.max(-8, Math.floor(Math.log(v) / Math.LN10 / 3 + 1e-9));
    return Number((v / Math.pow(1000, k)).toPrecision(3)) + ' ' + ['yA', 'zA', 'aA', 'fA', 'pA', 'nA', 'µA', 'mA', 'A'][k + 8];
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.silicon_mos = function (el) {
    var h = LAB.h, st = { g: 0.2, d: 0.05, a: Math.log(4.4e17) / Math.LN10, t: 4.148 }, busy = false;
    function range(lo, hi, step, name, key) {
      var r = h('input', { type: 'range', min: lo, max: hi, step: step, 'aria-label': name, oninput: function () { st[key] = +r.value; ask(); } });
      return r;
    }
    var rg = range(-1.8, 1.8, 0.02, '栅压', 'g'), rd = range(0, 1.8, 0.05, '漏压', 'd'), ra = range(16.7, 18.5, 0.05, '沟道的掺杂', 'a'), rt = range(1.5, 10, 0.05, '氧化层厚度', 't');
    var lg = h('b', {}), ld = h('b', {}), la = h('b', {}), lt = h('b', {});
    function preset(g, d) { return function () { st.g = g; st.d = d; draw(); }; }
    function button(text, fn) { return h('button', { class: 'b', type: 'button', onclick: fn }, [text]); }
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['栅压', rg, lg]), h('label', {}, ['漏压', rd, ld])]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['沟道掺杂', ra, la]), h('label', {}, ['氧化层（电学厚度）', rt, lt])]));
    el.appendChild(h('div', { class: 'wrow' }, [button('堆积', preset(-1.6, 0)), button('关断', preset(0, 1.8)), button('刚过阈值', preset(0.5, 0.05)), button('全开，漏压很小', preset(1.8, 0.05)), button('全开，漏压 1.8 V', preset(1.8, 1.8)), button('掺杂和氧化层恢复成 SKY130 的', function () { st.a = Math.log(4.4e17) / Math.LN10; st.t = 4.148; draw(); })]));
    var art = h('div', { style: 'display:flex;flex-wrap:wrap;gap:8px 20px;justify-content:center' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    [art, out, note].forEach(function (x) { el.appendChild(x); });

    function svg(W, H, title) { return h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': title, style: 'max-width:100%;height:auto' }); }
    function put(g, tag, at) { g.appendChild(h(tag, at)); }
    function word(g, x, y, s, a, extra) { put(g, 'text', { x: x, y: y, 'text-anchor': a || 'middle', style: 'fill:var(--ink2);font:11px var(--font);' + (extra || ''), text: s }); }
    function panel(g, o) {
      var X = function (v) { return o.L + o.w * (v - o.x0) / (o.x1 - o.x0); }, Y = function (v) { return o.T + o.h * (1 - Math.min(1, Math.max(0, o.fy(v)))); };
      function line(a, b, c, d, s) { put(g, 'line', { x1: a, y1: b, x2: c, y2: d, style: s }); }
      word(g, o.L - 46, o.T - 9, o.title, 'start', 'fill:var(--ink);font:650 12.5px var(--font)');
      o.yt.forEach(function (v) { line(o.L, Y(v), o.L + o.w, Y(v), 'stroke:var(--c-grid)'); word(g, o.L - 6, Y(v) + 4, o.fmt(v), 'end'); });
      line(o.L, o.T + o.h, o.L + o.w, o.T + o.h, 'stroke:var(--c-axis)');
      (o.xt || []).forEach(function (v) { word(g, X(v), o.T + o.h + 15, minus(v)); });
      if (o.xl) word(g, o.L + o.w / 2, o.T + o.h + 31, o.xl);
      return { X: X, Y: Y, line: line, path: function (pts, s) {
        put(g, 'path', { d: 'M' + pts.map(function (p) { return X(p[0]).toFixed(1) + ',' + Y(p[1]).toFixed(1); }).join(' L'), style: 'fill:none;stroke-width:2;stroke-linejoin:round;' + s });
      }, dot: function (x, y) { put(g, 'circle', { cx: X(x), cy: Y(y), r: 5.5, style: 'fill:var(--s2);stroke:var(--paper);stroke-width:2' }); } };
    }
    function log10(v) { return Math.log(v) / Math.LN10; }

    function draw() {
      busy = false;
      var na = Math.pow(10, st.a), m = new Mos(st.t * 1e-7, na), vg = st.g, vd = st.d, i;
      rg.value = vg; rd.value = vd; ra.value = st.a; rt.value = st.t;
      lg.textContent = minus(vg.toFixed(2)) + ' V'; ld.textContent = vd.toFixed(2) + ' V'; la.textContent = (na / Math.pow(10, Math.floor(st.a))).toFixed(1) + ' × ' + pow(Math.floor(st.a)); lt.textContent = st.t.toFixed(1) + ' nm';
      var line = m.along(vg, vd), id = vd > 0 ? MU * m.current(vg, vd) : 0;
      m.solve(vg, 0);
      var ns = m.n[0], each = m.sheet() / Q * 1e-8, name = Math.abs(vg - m.vfb) < 0.03 ? '平带' : vg < m.vfb ? '堆积' : ns > na ? '反型' : '耗尽';
      var far = Math.max(40, Math.ceil(m.wd * 1.35e7 / 10) * 10), x = m.x.map(function (v) { return v * 1e7; }), top = 1.5 + m.phif, low = -1.9;
      function take(f) { var r = []; for (i = 0; i < x.length; i++) { r.push([Math.min(far, x[i]), f(i)]); if (x[i] >= far) break; } return r; }
      art.textContent = '';
      // 左：源端那一处，从栅极往硅的深处看
      var g = svg(428, 520, '从栅极往深处看：能带和载流子'), L = 118, W = 298, p, xt = [], step = far > 120 ? 50 : far > 60 ? 20 : 10;
      for (i = 0; i <= far; i += step) xt.push(i);
      put(g, 'rect', { x: 50, y: 24, width: 46, height: 236, style: 'fill:var(--s4);fill-opacity:.16' }); put(g, 'rect', { x: 96, y: 24, width: 22, height: 236, style: 'fill:var(--ink);fill-opacity:.1' });
      p = panel(g, { L: L, w: W, T: 24, h: 236, x0: 0, x1: far, title: '', yt: [], fmt: String, fy: function (v) { return (v - low) / (top - low); } });
      word(g, 6, 15, '能带 eV：靠近源极的那一处', 'start', 'fill:var(--ink);font:650 12.5px var(--font)');
      [-1, 0, 1].forEach(function (v) { put(g, 'line', { x1: 50, y1: p.Y(v), x2: L + W, y2: p.Y(v), style: 'stroke:var(--c-grid)' }); word(g, 44, p.Y(v) + 4, minus(v), 'end'); });
      var ec = function (k) { return EG / 2 + m.phif - m.psi[k]; };
      p.path(take(ec), 'stroke:var(--s1);stroke-width:2.4'); p.path(take(function (k) { return ec(k) - EG; }), 'stroke:var(--s2);stroke-width:2.4');
      p.path(take(function (k) { return ec(k) - EG / 2; }), 'stroke:var(--ink3);stroke-width:1.2');
      p.path([[0, 0], [far, 0]], 'stroke:var(--ink2);stroke-dasharray:6 4;stroke-width:1.5');
      put(g, 'line', { x1: 50, y1: p.Y(-vg), x2: 96, y2: p.Y(-vg), style: 'stroke:var(--s4);stroke-width:3' });
      word(g, 73, 40, '栅极'); word(g, 107, 54, '氧'); word(g, 107, 68, '化'); word(g, 107, 82, '层');
      word(g, L + W - 4, p.Y(ec(x.length - 1)) - 7, '导带底', 'end'); word(g, L + W - 4, p.Y(ec(x.length - 1) - EG) + 15, '价带顶', 'end'); word(g, L + W - 4, p.Y(0) - 5, '水位', 'end');
      p = panel(g, { L: 50, w: 366, T: 296, h: 174, x0: -68 / W * far, x1: far, title: '每立方厘米多少个：电子（蓝）、空穴（橙）', yt: [1e4, 1e8, 1e12, 1e16, 1e20], fmt: function (v) { return pow(Math.round(log10(v))); }, fy: function (v) { return (log10(Math.max(v, 1)) - 2) / 18.5; }, xt: xt, xl: '离硅表面多深，纳米' });
      p.path([[0, na], [far, na]], 'stroke:var(--ink3);stroke-dasharray:4 4;stroke-width:1.4');
      p.path(take(function (k) { return m.p[k]; }), 'stroke:var(--s2)'); p.path(take(function (k) { return m.n[k]; }), 'stroke:var(--s1);stroke-width:2.4');
      art.appendChild(g);

      // 右上：沿着沟道的剖面。沟道画多厚，按电子的多少；厚度放大了很多
      g = svg(368, 520, '晶体管的剖面和电流');
      word(g, 6, 15, '剖面：蓝色越厚，那里的电子越多', 'start', 'fill:var(--ink);font:650 12.5px var(--font)');
      var x0 = 84, x1 = 284, y0 = 72, full = m.cox * (1.8 - m.vth) || 1, deep = function (a) { return Math.min(70, a * 1e7 / Math.max(m.wd * 1e7 * 1.75, 1) * 60); };
      put(g, 'rect', { x: 14, y: y0, width: 340, height: 88, style: 'fill:var(--s2);fill-opacity:.13' });
      put(g, 'path', { d: 'M' + x0 + ',' + y0 + ' ' + line.map(function (o) { return 'L' + (x0 + (x1 - x0) * o.at).toFixed(1) + ',' + (y0 + deep(o.deep)).toFixed(1); }).join(' ') + ' L' + x1 + ',' + y0 + 'Z', style: 'fill:var(--paper);stroke:var(--ink3);stroke-dasharray:4 3' });
      [[14, x0 - 14, '源极 N+'], [x1, 354 - x1, '漏极 N+']].forEach(function (b) { put(g, 'rect', { x: b[0], y: y0, width: b[1], height: 50, rx: 5, style: 'fill:var(--s1);fill-opacity:.42' }); word(g, b[0] + b[1] / 2, y0 + 30, b[2], 'middle', 'fill:var(--ink)'); });
      put(g, 'path', { d: 'M' + x0 + ',' + y0 + ' ' + line.map(function (o) { return 'L' + (x0 + (x1 - x0) * o.at).toFixed(1) + ',' + (y0 + Math.min(34, 24 * Math.max(0, o.q / full))).toFixed(1); }).join(' ') + ' L' + x1 + ',' + y0 + 'Z', style: 'fill:var(--s1)' });
      put(g, 'rect', { x: x0, y: y0 - 9, width: x1 - x0, height: 9, style: 'fill:var(--ink);fill-opacity:.12' });
      put(g, 'rect', { x: x0, y: y0 - 37, width: x1 - x0, height: 28, style: 'fill:var(--s4);fill-opacity:.5' });
      word(g, (x0 + x1) / 2, y0 - 19, '栅极 ' + minus(vg.toFixed(2)) + ' V', 'middle', 'fill:var(--ink)'); word(g, 320, y0 - 19, '漏压 ' + vd.toFixed(2) + ' V'); word(g, 184, y0 + 80, 'P 型硅；虚线以内是耗尽层');

      // 右下两张：电流随栅压（对数）、随漏压（普通刻度）
      var a = [], b = [], v, vx = vd > 0 ? vd : 0.05, big = 0;
      for (v = -6; v <= 18; v++) a.push([v / 10, MU * m.current(v / 10, vx)]);
      [0, 0.02, 0.05, 0.1, 0.15, 0.22, 0.3, 0.4, 0.5, 0.65, 0.8, 1, 1.2, 1.5, 1.8].forEach(function (u) { b.push([u, u ? MU * m.current(vg, u) : 0]); big = Math.max(big, b[b.length - 1][1]); });
      p = panel(g, { L: 56, w: 300, T: 196, h: 126, x0: -0.6, x1: 1.8, title: '电流随栅压，纵轴取对数（宽 = 长，漏压 ' + vx.toFixed(2) + ' V）', yt: [1e-15, 1e-12, 1e-9, 1e-6, 1e-3], fmt: amp, fy: function (q) { return (log10(Math.max(q, 1e-18)) + 16) / 13.5; }, xt: [-0.5, 0, 0.5, 1, 1.5], xl: '栅压 V' });
      if (m.vth <= 1.8) { p.line(p.X(m.vth), 196, p.X(m.vth), 322, 'stroke:var(--ink2);stroke-dasharray:6 4;stroke-width:1.2'); word(g, p.X(m.vth) + (m.vth > 1.5 ? -4 : 4), 316, '阈值', m.vth > 1.5 ? 'end' : 'start'); }
      else word(g, 352, 316, '阈值在右边外面 →', 'end');
      p.path(a, 'stroke:var(--s1);stroke-width:2.4'); if (vg >= -0.6) p.dot(vg, vd > 0 ? id : a[0][1]);
      var unit = big > 0 ? Math.pow(1000, Math.floor(log10(big) / 3 + 1e-9)) : 1, tops = big > 0 ? big * 1.08 : 1;
      p = panel(g, { L: 56, w: 300, T: 388, h: 92, x0: 0, x1: 1.8, title: '电流随漏压，普通刻度（栅压 ' + minus(vg.toFixed(2)) + ' V）', yt: [0, big / 2, big].filter(function (q, k) { return !k || big > 0; }), fmt: function (q) { return q ? amp(q) : '0'; }, fy: function (q) { return q / tops; }, xt: [0, 0.5, 1, 1.5], xl: '漏压 V' });
      p.path(b, 'stroke:var(--s1);stroke-width:2.4'); p.dot(vd, id);
      art.appendChild(g);

      out.textContent = '';
      [['表面的状态', name], ['阈值（公式）', m.vth.toFixed(2) + ' V'], ['源端的电子，个/µm²', (each >= 100 ? Math.round(each).toLocaleString('en-US') : each >= 0.01 ? Number(each.toPrecision(2)) : '不到 0.01') + ''], ['电流', vd > 0 ? amp(id) : '0（没有漏压）'], ['每小十倍要降', (m.swing * 1e3).toFixed(0) + ' mV']]
        .forEach(function (r) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [r[0]]), h('b', {}, [r[1].replace(/^-/, '−')])])); });
      var end = line[line.length - 1].q;
      note.textContent = vg < m.vfb ? '栅极把空穴吸到表面，那里比原来更像 P 型。源极和漏极之间隔着两个背对背的结，电流小到量不出来。'
        : vg < m.vth ? '空穴被推走，剩下不能动的杂质离子。表面的坡已经矮了一截，电子极少，但不是零：栅压每降 ' + (m.swing * 1e3).toFixed(0) + ' mV，电流小十倍。'
          : vd > 0.3 && end < 0.02 * line[0].q ? '漏极那一头的沟道快没有了（夹断）。再加漏压，多出来的电压都落在那一小段上，电流几乎不再涨。'
            : '表面翻成了 N 型，源极和漏极被一层电子接通。这里用的是长沟道的公式，迁移率取 ' + MU + '；0.15 µm 的短管子还有别的麻烦，见下一节。';
    }
    function ask() { if (busy) return; busy = true; requestAnimationFrame(draw); }
    draw();
  };
  window.LAB_WIDGETS.silicon_mos.model = { Mos: Mos, MU: MU };
})();
