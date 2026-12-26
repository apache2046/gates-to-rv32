// PN 结：拧两边的掺杂和电压，看载流子、电场、能带和电流。解法和 asic/device/diode.py 是同一套，在浏览器里现算；
// asic/device/widget_check.py 拿随机的参数和 Python 那一份对过（make widgets）。
(function () {
  var Q = 1.602176634e-19, VT = 1.380649e-23 * 300 / Q, EPS = 11.7 * 8.8541878128e-14, NI = 1e10, EG = 1.12;

  function bern(u) { return Math.abs(u) < 1e-4 ? 1 - u / 2 : u < 700 ? u / Math.expm1(u) : 0; }
  function brake(s) { var a = Math.abs(s); return a <= VT ? s : VT * (1 + Math.log(a / VT)) * (s > 0 ? 1 : -1); }
  function tridiag(a, b, c, d) {
    var n = b.length, cc = new Float64Array(n), x = new Float64Array(n), i, m;
    cc[0] = c[0] / b[0]; x[0] = d[0] / b[0];
    for (i = 1; i < n; i++) { m = b[i] - a[i] * cc[i - 1]; cc[i] = c[i] / m; x[i] = (d[i] - a[i] * x[i - 1]) / m; }
    for (i = n - 2; i >= 0; i--) x[i] -= cc[i] * x[i + 1];
    return x;
  }
  function mobility(N, kind) {
    N = Math.max(N, 1);
    return kind === 'n' ? 68.5 + (1414 - 68.5) / (1 + Math.pow(N / 9.20e16, 0.711)) - 56.1 / (1 + Math.pow(3.41e20 / N, 1.98))
      : 44.9 * Math.exp(-9.23e16 / N) + 470.5 / (1 + Math.pow(N / 2.23e17, 0.719)) - 29.0 / (1 + Math.pow(6.10e20 / N, 2.0));
  }
  function side(length) {
    var xs = [0], h = 3e-8;
    while (xs[xs.length - 1] + 1.3 * h < length) { xs.push(xs[xs.length - 1] + h); h = Math.min(h * 1.06, 5e-6); }
    return xs.concat([length]);
  }

  // 一只二极管：x < 0 掺受主 na，x > 0 掺施主 nd，两边各 2 微米
  function Diode(na, nd) {
    var a = side(2e-4), x = a.slice(1).reverse().map(function (t) { return -t; }).concat(a), m = x.length, i;
    this.x = x; this.na = na; this.nd = nd; this.h = []; this.w = []; this.bias = 0;
    this.net = x.map(function (t) { return t < 0 ? -na : t > 0 ? nd : (nd - na) / 2; });
    for (i = 0; i < m - 1; i++) this.h.push(x[i + 1] - x[i]);
    for (i = 0; i < m; i++) this.w.push(((i ? this.h[i - 1] : 0) + (i < m - 1 ? this.h[i] : 0)) / 2);
    this.dn = []; this.dp = [];
    for (i = 0; i < m - 1; i++) {
      this.dn.push(VT * (mobility(Math.abs(this.net[i]), 'n') + mobility(Math.abs(this.net[i + 1]), 'n')) / 2);
      this.dp.push(VT * (mobility(Math.abs(this.net[i]), 'p') + mobility(Math.abs(this.net[i + 1]), 'p')) / 2);
    }
    this.psi = Float64Array.from(this.net, function (c) { return VT * Math.asinh(c / 2 / NI); });
    this.fn = new Float64Array(m); this.fp = new Float64Array(m); this.n = new Float64Array(m); this.p = new Float64Array(m);
    this.solve(0);
  }
  Diode.prototype.density = function () {
    for (var i = 0; i < this.x.length; i++) {
      this.n[i] = NI * Math.exp((this.psi[i] - this.fn[i]) / VT);
      this.p[i] = NI * Math.exp((this.fp[i] - this.psi[i]) / VT);
    }
  };
  Diode.prototype.poisson = function () {
    var m = this.x.length, k, i, a = new Float64Array(m), b = new Float64Array(m), c = new Float64Array(m), d = new Float64Array(m), s, big, l, r;
    b[0] = b[m - 1] = 1;
    for (k = 0; k < 200; k++) {
      this.density();
      for (i = 1; i < m - 1; i++) {
        l = EPS / this.h[i - 1]; r = EPS / this.h[i];
        a[i] = l; c[i] = r;
        d[i] = -(l * (this.psi[i - 1] - this.psi[i]) + r * (this.psi[i + 1] - this.psi[i]) + Q * (this.p[i] - this.n[i] + this.net[i]) * this.w[i]);
        b[i] = -l - r - Q * (this.n[i] + this.p[i]) / VT * this.w[i];
      }
      s = tridiag(a, b, c, d); big = 0;
      for (i = 0; i < m; i++) { this.psi[i] += brake(s[i]); big = Math.max(big, Math.abs(s[i])); }
      if (big < 1e-10) { this.density(); return; }
    }
    throw new Error('poisson');
  };
  Diode.prototype.continuity = function (kind) {
    var s = kind === 'n' ? 1 : -1, flow = kind === 'n' ? this.dn : this.dp, mine = this[kind], m = this.x.length, i, ul, ur, l, r, x, psi = this.psi;
    var a = new Float64Array(m), b = new Float64Array(m), c = new Float64Array(m), d = new Float64Array(m);
    b[0] = b[m - 1] = 1; d[0] = mine[0]; d[m - 1] = mine[m - 1];
    for (i = 1; i < m - 1; i++) {
      ul = s * (psi[i] - psi[i - 1]) / VT; ur = s * (psi[i + 1] - psi[i]) / VT;
      l = flow[i - 1] / this.h[i - 1]; r = flow[i] / this.h[i];
      a[i] = l * bern(-ul); c[i] = r * bern(ur); b[i] = -l * bern(ul) - r * bern(-ur);
    }
    x = tridiag(a, b, c, d); this[kind] = x;
    for (i = 0; i < m; i++) (kind === 'n' ? this.fn : this.fp)[i] = psi[i] - s * VT * Math.log(x[i] / NI);
  };
  Diode.prototype.solve = function (bias) {
    var more = bias - this.bias, m = this.x.length, i, k, old, big;
    this.bias = bias;
    for (i = 0; i < m; i++) if (this.net[i] < 0) { this.psi[i] += more; this.fp[i] += more; }
    this.fn[0] = this.fp[0] = bias;
    if (bias === 0) { this.fn.fill(0); this.fp.fill(0); this.poisson(); return this; }
    for (k = 0; k < 300; k++) {
      old = this.psi.slice();
      this.poisson(); this.continuity('n'); this.continuity('p');
      for (big = 0, i = 0; i < m; i++) big = Math.max(big, Math.abs(old[i] - this.psi[i]));
      if (big < 1e-9) return this;
    }
    throw new Error('gummel');
  };
  Diode.prototype.current = function () {
    var best = Infinity, j = 0, i, u, dn, dp, plus, minus;
    for (i = 0; i < this.h.length; i++) {
      u = (this.psi[i + 1] - this.psi[i]) / VT; dn = this.dn[i] / this.h[i]; dp = this.dp[i] / this.h[i];
      plus = (dn * this.n[i + 1] + dp * this.p[i]) * bern(u); minus = (dn * this.n[i] + dp * this.p[i + 1]) * bern(-u);
      if (plus + minus < best) { best = plus + minus; j = Q * (plus - minus); }
    }
    return j;
  };
  Diode.prototype.field = function () { var s = this; return this.h.map(function (h, i) { return -(s.psi[i + 1] - s.psi[i]) / h; }); };

  // 教科书的三角形
  function triangle(na, nd, bias) {
    var vbi = VT * Math.log(na * nd / NI / NI), w = Math.sqrt(2 * EPS * Math.max(0, vbi - bias) / Q * (1 / na + 1 / nd));
    return { vbi: vbi, w: w, xp: w * nd / (na + nd), xn: w * na / (na + nd), emax: Q * na * nd / (na + nd) * w / EPS };
  }
  // 反着加多少伏，真的结会击穿：和 asic/device/textbook.py 的 breakdown 是同一条公式
  function limit(na, nd) {
    var n = na * nd / (na + nd), tunnel = EPS * 1e12 / (2 * Q * n) - VT * Math.log(na * nd / NI / NI);
    return Math.max(0, Math.min(15 * Math.pow(1e17 / n, 0.6), tunnel));
  }
  function sweep(na, nd) {
    var up = [0.02, 0.05], v, d = new Diode(na, nd), out = [[0, 0]];
    for (v = 2; v <= 18; v++) up.push(v / 20);
    up.forEach(function (b) { out.push([b, d.solve(b).current()]); });
    d = new Diode(na, nd);
    [-0.02, -0.05, -0.1, -0.3, -1].forEach(function (b) { out.unshift([b, d.solve(b).current()]); });
    return out;
  }

  var SUP = '⁰¹²³⁴⁵⁶⁷⁸⁹';
  function pow(k) { return '10' + (k < 0 ? '⁻' : '') + String(Math.abs(k)).split('').map(function (c) { return SUP.charAt(+c); }).join(''); }
  function sci(v) {
    if (v === 0) return '0';
    var k = Math.floor(Math.log(Math.abs(v)) / Math.LN10 + 1e-9), m = v / Math.pow(10, k);
    return Math.abs(v) >= 0.01 && Math.abs(v) < 1e4 ? String(Number(v.toPrecision(3))) : m.toFixed(1).replace('-', '−') + ' × ' + pow(k);
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.silicon_junction = function (el) {
    var h = LAB.h, st = { a: 17, d: 18, v: 0, full: 1000 }, memo = {}, busy = false;
    function range(lo, hi, step, name, key) {
      var r = h('input', { type: 'range', min: lo, max: hi, step: step, 'aria-label': name, oninput: function () { st[key] = +r.value; ask(); } });
      return r;
    }
    var ra = range(16, 19, 0.1, 'P 区的掺杂', 'a'), rd = range(16, 19, 0.1, 'N 区的掺杂', 'd'), rv = range(-5, 0.9, 0.02, 'P 区加的电压', 'v');
    var la = h('b', {}), ld = h('b', {}), lv = h('b', {});
    function preset(a, d, v) { return function () { st.a = a; st.d = d; st.v = v; draw(); }; }
    function button(text, fn) { return h('button', { class: 'b', type: 'button', onclick: fn }, [text]); }
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['P 区掺杂', ra, la]), h('label', {}, ['N 区掺杂', rd, ld]), h('label', {}, ['P 区加的电压', rv, lv])]));
    el.appendChild(h('div', { class: 'wrow' }, [button('正文里的结，不加电压', preset(17, 18, 0)), button('反着加 1.8 V', preset(17, 18, -1.8)), button('正着加 0.6 V', preset(17, 18, 0.6)), button('两边一样浓', preset(17, 17, 0)), button('一边浓一千倍', preset(16, 19, 0))]));
    var art = h('div', { style: 'display:flex;flex-wrap:wrap;gap:8px 20px;justify-content:center' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    var seg = h('div', { class: 'seg', role: 'group', 'aria-label': '普通刻度那张图的满格' });
    [[1000, '满格 1000 A/cm²'], [1, '1 A/cm²'], [0.001, '0.001 A/cm²']].forEach(function (f) {
      seg.appendChild(h('button', { type: 'button', 'data-k': f[0], onclick: function () { st.full = f[0]; draw(); } }, [f[1]]));
    });
    [art, h('div', { class: 'wrow' }, [h('span', {}, ['普通刻度那张图的纵轴：']), seg]), out, note].forEach(function (x) { el.appendChild(x); });

    function svg(W, H, title) { return h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': title, style: 'max-width:100%;height:auto' }); }
    // 一格坐标：x0…x1 映到 L…L+w，y 由 fy 变成 0…1
    function panel(g, o) {
      var X = function (v) { return o.L + o.w * (v - o.x0) / (o.x1 - o.x0); }, Y = function (v) { return o.T + o.h * (1 - Math.min(1, Math.max(0, o.fy(v)))); };
      function line(a, b, c, d, s) { g.appendChild(h('line', { x1: a, y1: b, x2: c, y2: d, style: s })); }
      function text(x, y, s, a, extra) { g.appendChild(h('text', { x: x, y: y, 'text-anchor': a || 'middle', style: 'fill:var(--ink2);font:11px var(--font);' + (extra || ''), text: s })); }
      text(o.L - 46, o.T - 9, o.title, 'start', 'fill:var(--ink);font:650 12.5px var(--font)');
      o.yt.forEach(function (v) { line(o.L, Y(v), o.L + o.w, Y(v), 'stroke:var(--c-grid)'); text(o.L - 6, Y(v) + 4, o.fmt(v), 'end'); });
      line(o.L, o.T + o.h, o.L + o.w, o.T + o.h, 'stroke:var(--c-axis)');
      (o.xt || []).forEach(function (v) { text(X(v), o.T + o.h + 15, String(v).replace('-', '−')); });
      if (o.xl) text(o.L + o.w / 2, o.T + o.h + 31, o.xl);
      return { X: X, Y: Y, line: line, text: text, path: function (pts, s) {
        g.appendChild(h('path', { d: 'M' + pts.map(function (p) { return X(p[0]).toFixed(1) + ',' + Y(p[1]).toFixed(1); }).join(' L'), style: 'fill:none;stroke-width:2;stroke-linejoin:round;' + s }));
      } };
    }
    function ticks(lo, hi) {
      var raw = (hi - lo) / 5, mag = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10)), step = [1, 2, 5, 10].map(function (s) { return s * mag; }).filter(function (s) { return s >= raw * 0.999; })[0], out = [], k;
      for (k = Math.ceil(lo / step - 1e-9); k * step <= hi + step * 1e-6; k++) out.push(Number((k * step).toPrecision(6)));
      return out;
    }

    function draw() {
      busy = false;
      var na = Math.pow(10, st.a), nd = Math.pow(10, st.d), key = st.a + '/' + st.d;
      if (!memo[key]) memo = {}, memo[key] = { iv: sweep(na, nd), dev: new Diode(na, nd) };
      var d = memo[key].dev, iv = memo[key].iv, v = Math.abs(st.v) < 0.005 ? 0 : st.v;
      if (v !== d.bias) { d.solve(0); d.solve(v); }
      var t = triangle(na, nd, v), j = v ? d.current() : 0, e = d.field(), emax = Math.max.apply(null, e.map(Math.abs)) / 1e3;
      ra.value = st.a; rd.value = st.d; rv.value = st.v;
      la.textContent = sci(na); ld.textContent = sci(nd); lv.textContent = v.toFixed(2).replace('-', '−') + ' V';
      // 横轴跟着耗尽层走，至少左右各 30 纳米
      var lo = -Math.max(30, t.xp * 1.45e7 + 12), hi = Math.max(30, t.xn * 1.45e7 + 12), x = Array.prototype.map.call(d.x, function (a) { return a * 1e7; });
      if (-lo < hi / 6) lo = -hi / 6;
      if (hi < -lo / 6) hi = -lo / 6;
      var a = 0, b = x.length - 1;
      while (x[a + 1] < lo) a++;
      while (x[b - 1] > hi) b--;
      function take(f) { var r = []; for (var i = a; i <= b; i++) r.push([Math.min(hi, Math.max(lo, x[i])), f(i)]); return r; }
      art.textContent = '';
      var g = svg(428, 520, 'PN 结里的载流子、电场和能带'), L = 50, W = 366, xt = ticks(lo, hi), p;
      g.appendChild(h('rect', { x: L + W * (-t.xp * 1e7 - lo) / (hi - lo), y: 24, width: Math.max(0, W * t.w * 1e7 / (hi - lo)), height: 456, style: 'fill:var(--ink);fill-opacity:.055' }));
      p = panel(g, { L: L, w: W, T: 24, h: 126, x0: lo, x1: hi, title: '每立方厘米多少个：电子（蓝）、空穴（橙）', yt: [1e4, 1e8, 1e12, 1e16, 1e20], fmt: function (q) { return pow(Math.round(Math.log(q) / Math.LN10)); }, fy: function (q) { return (Math.log(Math.max(q, 1)) / Math.LN10 - 2) / 18; } });
      p.path([[lo, na], [0, na]], 'stroke:var(--ink3);stroke-dasharray:4 4;stroke-width:1.4'); p.path([[0, nd], [hi, nd]], 'stroke:var(--ink3);stroke-dasharray:4 4;stroke-width:1.4');
      p.path(take(function (i) { return d.p[i]; }), 'stroke:var(--s2)'); p.path(take(function (i) { return d.n[i]; }), 'stroke:var(--s1)');
      
      var top = Math.max(emax, t.emax / 1e3) * 1.08, et = ticks(0, top);
      p = panel(g, { L: L, w: W, T: 184, h: 112, x0: lo, x1: hi, title: '电场的大小 kV/cm（虚线：三角形公式）', yt: et, fmt: String, fy: function (q) { return q / top; } });
      p.path(take(function (i) { var k = Math.min(i, e.length - 1), l = Math.max(0, k - 1); return Math.abs(i === 0 ? e[0] : (e[k] + e[l]) / 2) / 1e3; }), 'stroke:var(--s3);stroke-width:2.4');
      p.path([[-t.xp * 1e7, 0], [0, t.emax / 1e3], [t.xn * 1e7, 0]], 'stroke:var(--ink2);stroke-dasharray:6 4;stroke-width:1.4');
      p.text(L + 6, 200, 'P 区', 'start', 'font-weight:650'); p.text(L + W - 6, 200, 'N 区', 'end', 'font-weight:650');
      // 能带：导带底 = -电势 + 常数，两端的水位标出来
      var ec = function (i) { return -d.psi[i] + EG / 2; }, y0 = Infinity, y1 = -Infinity;
      take(ec).forEach(function (q) { y0 = Math.min(y0, q[1] - EG); y1 = Math.max(y1, q[1]); });
      y0 -= 0.25; y1 += 0.25;
      p = panel(g, { L: L, w: W, T: 330, h: 150, x0: lo, x1: hi, xt: xt, xl: '离结多远，纳米', title: '能带 eV：上层地板、下层天花板；虚线是电子和空穴的水位', yt: ticks(y0, y1), fmt: function (q) { return String(q).replace('-', '−'); }, fy: function (q) { return (q - y0) / (y1 - y0); } });
      p.path(take(ec), 'stroke:var(--s1);stroke-width:2.4'); p.path(take(function (i) { return ec(i) - EG; }), 'stroke:var(--s2);stroke-width:2.4');
      p.path(take(function (i) { return -d.fn[i]; }), 'stroke:var(--s1);stroke-dasharray:3 4;stroke-width:1.6'); p.path(take(function (i) { return -d.fp[i]; }), 'stroke:var(--s2);stroke-dasharray:8 4;stroke-width:1.6');
      art.appendChild(g);
      // 右边两张：同一条电流曲线，对数刻度和普通刻度
      g = svg(368, 520, '电流和电压');
      var vv = Math.max(-1, v), lg = function (q) { return (Math.log(Math.max(Math.abs(q), 1e-14)) / Math.LN10 + 14) / 19; };
      p = panel(g, { L: 56, w: 296, T: 24, h: 196, x0: -1, x1: 0.9, title: '电流的大小 A/cm²，纵轴取对数', yt: [1e-14, 1e-10, 1e-6, 1e-2, 1e2], fmt: function (q) { return pow(Math.round(Math.log(q) / Math.LN10)); }, fy: lg, xt: [-1, -0.5, 0, 0.5], xl: 'P 区加的电压 V' });
      p.path(iv, 'stroke:var(--s1);stroke-width:2.4');
      g.appendChild(h('circle', { cx: p.X(vv), cy: p.Y(j), r: 5.5, style: 'fill:var(--s2);stroke:var(--paper);stroke-width:2' }));
      p = panel(g, { L: 56, w: 296, T: 288, h: 192, x0: -1, x1: 0.9, title: '同一条曲线，普通刻度', yt: [0, st.full / 2, st.full], fmt: function (q) { return String(q); }, fy: function (q) { return q / st.full; }, xt: [-1, -0.5, 0, 0.5], xl: 'P 区加的电压 V' });
      var clip = [], i;                                                 // 冲出满格的地方截断
      for (i = 0; i < iv.length && iv[i][1] < st.full; i++) clip.push(iv[i]);
      if (i < iv.length && i > 0) { var u = Math.log(st.full / Math.max(iv[i - 1][1], 1e-30)) / Math.log(iv[i][1] / Math.max(iv[i - 1][1], 1e-30)); clip.push([iv[i - 1][0] + u * (iv[i][0] - iv[i - 1][0]), st.full]); }
      p.path(clip, 'stroke:var(--s1);stroke-width:2.4');
      if (j <= st.full) g.appendChild(h('circle', { cx: p.X(vv), cy: p.Y(j), r: 5.5, style: 'fill:var(--s2);stroke:var(--paper);stroke-width:2' }));
      art.appendChild(g);
      [].forEach.call(seg.children, function (s) { var on = +s.getAttribute('data-k') === st.full; s.className = on ? 'on' : ''; s.setAttribute('aria-pressed', on); });
      out.textContent = '';
      [['内建电势', t.vbi.toFixed(3) + ' V'], ['耗尽层（公式）', (t.w * 1e7).toFixed(0) + ' nm'], ['其中在 P 区', (100 * t.xp / Math.max(t.w, 1e-30)).toFixed(0) + '%'], ['最大电场', emax.toFixed(0) + ' kV/cm'], ['电流 A/cm²', sci(j)]]
        .forEach(function (r) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [r[0]]), h('b', {}, [r[1].replace(/^-/, '−')])])); });
      var few = Math.min(na, nd), inj = Math.max(d.n[Math.max(0, a)], 0);
      var most = limit(na, nd), where = '−' + most.toFixed(most < 10 ? 1 : 0) + ' V';
      note.textContent = v < 0 && most < 0.5 ? '两边都掺得这么浓，真的结几乎不用加反向电压，电子就直接穿过薄薄的耗尽层（隧穿），关不住；这个仿真器没有算。'
        : -v > most ? '反向电压超过了 ' + where + '。这样掺杂的真结在这一带会击穿，电流猛增；这个仿真器没有算。'
        : v > 0.6 && inj > few / 10 ? '挤进来的电子快和杂质一样多了，两边不再是“一边多、一边少”，电流比理想公式小。'
          : v > 0 ? '两条水位分开了 ' + v.toFixed(2) + ' V：坡变矮，翻得过去的载流子每 60 mV 多十倍。'
            : v < 0 ? '坡更高，几乎谁也翻不过去。剩下的一点电流来自被电场扫过来的少数载流子，电压再大也不多。这样掺杂的真结到 ' + where + ' 上下会击穿，掺得越淡越耐压。' + (v < -1 ? '（两张电流图只画到 −1 V）' : '')
              : '不加电压：两种载流子的水位是同一条水平线，漂移和扩散处处抵消，电流是 0。灰色竖带是公式算出的耗尽层。';
    }
    function ask() { if (busy) return; busy = true; requestAnimationFrame(draw); }
    draw();
  };
  window.LAB_WIDGETS.silicon_junction.model = { Diode: Diode, triangle: triangle, sweep: sweep, limit: limit };
})();
