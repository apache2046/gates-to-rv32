// 反相器的传输曲线：拖动 P 管宽度和电源电压。曲线是事先用 ngspice 扫好的 72 条（8 种宽度 × 9 个电压），中间的位置在它们之间插值。
// 数据是页面里 id="spice-vtc-data" 的那段 JSON，由 asic/spice/sizing.py --data 生成。
(function () {
  function seg(xs, x) { var i = 0; while (i < xs.length - 2 && xs[i + 1] <= x) i++; return i; }

  // 宽度按对数、电压按线性做双线性插值。电流跨好几个数量级，存的就是它的对数
  function curve(d, wp, vdd) {
    var i = seg(d.widths, wp), j = seg(d.volts, vdd), n = d.volts.length;
    var u = Math.log(wp / d.widths[i]) / Math.log(d.widths[i + 1] / d.widths[i]), v = (vdd - d.volts[j]) / (d.volts[j + 1] - d.volts[j]);
    function mix(f) {
      var a = f(d.rows[i * n + j]), b = f(d.rows[i * n + j + 1]), c = f(d.rows[(i + 1) * n + j]), e = f(d.rows[(i + 1) * n + j + 1]);
      return (1 - u) * ((1 - v) * a + v * b) + u * ((1 - v) * c + v * e);
    }
    var pts = d.levels.map(function (p, k) {
      return { y: vdd * p / 100, x: mix(function (r) { return r.curve[k]; }) };
    }).reverse();                                                       // 从左到右
    var amps = d.rows[0].amps.map(function (_, k, a) { return [vdd * k / (a.length - 1), Math.pow(10, mix(function (r) { return r.amps[k]; }))]; });
    function m(key) { return mix(function (r) { return r[key]; }); }
    return { pts: pts, amps: amps, vm: m('vm'), nml: m('vil') - m('vol'), nmh: m('voh') - m('vih'), vil: m('vil'), vih: m('vih'), imax: Math.exp(mix(function (r) { return Math.log(r.imax); })) };
  }

  function si(v, unit) {
    var k = Math.floor(Math.log(Math.abs(v)) / Math.LN10 / 3 + 1e-9);
    return Number((v / Math.pow(1000, k)).toPrecision(3)) + ' ' + ('fpnµm '.charAt(k + 5)).trim() + unit;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.spice_vtc = function (el) {
    var h = LAB.h, d = JSON.parse(document.getElementById('spice-vtc-data').textContent);
    var lo = d.widths[0], hi = d.widths[d.widths.length - 1], st = { w: 1.0, v: 1.8 }, ref = curve(d, 1.0, 1.8);
    var rw = h('input', { type: 'range', min: 0, max: 100, step: 1, 'aria-label': 'P 管宽度', oninput: function () { st.w = lo * Math.pow(hi / lo, rw.value / 100); draw(); } });
    var rv = h('input', { type: 'range', min: d.volts[0], max: 1.8, step: 0.05, 'aria-label': '电源电压', oninput: function () { st.v = +rv.value; draw(); } });
    var lw = h('b', {}), lv = h('b', {}), art = h('div', { style: 'display:flex;flex-wrap:wrap;gap:10px 26px;justify-content:center' }), out = h('div', { class: 'readouts' });
    var note = h('div', { class: 'wnote' });
    function preset(w, v) { return function () { st.w = w; st.v = v; sync(); draw(); }; }
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['P 管宽度', rw, lw]), h('label', {}, ['电源电压', rv, lv])]));
    el.appendChild(h('div', { class: 'wrow' }, [
      h('button', { class: 'b', type: 'button', onclick: preset(1.0, 1.8) }, ['库里的 inv_1（1.0 µm）']), h('button', { class: 'b', type: 'button', onclick: preset(2.4, 1.8) }, ['翻转点居中（2.4 µm）']),
      h('button', { class: 'b', type: 'button', onclick: preset(1.0, 0.8) }, ['只给 0.8 V'])]));
    el.appendChild(art); el.appendChild(out); el.appendChild(note);
    function sync() { rw.value = Math.round(100 * Math.log(st.w / lo) / Math.log(hi / lo)); rv.value = st.v; }

    // 一张坐标图：xs、ys 是刻度，fy 把值变成 0…1
    function frame(title, ylab, yt, fy, fmt) {
      var W = 400, H = 300, L = 54, T = 44, pw = W - L - 18, ph = H - T - 38;
      var g = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': title, style: 'max-width:100%;height:auto' });
      var X = function (v) { return L + pw * v / 1.8; }, Y = function (v) { return T + ph * (1 - fy(v)); };
      function line(x1, y1, x2, y2, s) { g.appendChild(h('line', { x1: x1, y1: y1, x2: x2, y2: y2, style: s })); }
      function text(x, y, s, a, extra) { g.appendChild(h('text', { x: x, y: y, 'text-anchor': a || 'middle', style: 'fill:var(--ink2);font:11px var(--font);' + (extra || ''), text: s })); }
      text(6, 15, title, 'start', 'fill:var(--ink);font:650 13.5px var(--font)');
      text(6, 34, ylab, 'start');
      yt.forEach(function (v) { line(L, Y(v), L + pw, Y(v), 'stroke:var(--c-grid)'); text(L - 7, Y(v) + 4, fmt(v), 'end'); });
      line(L, T + ph, L + pw, T + ph, 'stroke:var(--c-axis)');
      [0, 0.5, 1, 1.5].forEach(function (v) { text(X(v), T + ph + 17, String(v)); });
      text(L + pw / 2, H - 4, '输入电压 V');
      return { g: g, X: X, Y: Y, line: line, text: text, top: T, bot: T + ph,
        path: function (pts, s) { g.appendChild(h('path', { d: 'M' + pts.map(function (p) { return X(p[0]).toFixed(1) + ',' + Math.min(Math.max(Y(p[1]), T), T + ph).toFixed(1); }).join(' L'), style: 'fill:none;stroke-width:2;stroke-linejoin:round;' + s })); } };
    }
    function xy(c, v) { return [[0, v]].concat(c.pts.map(function (p) { return [p.x, p.y]; }), [[v, 0]]); }

    function draw() {
      var c = curve(d, st.w, st.v), moved = Math.abs(st.w - 1) > 0.02 || st.v < 1.8;
      lw.textContent = st.w.toFixed(2) + ' µm'; lv.textContent = st.v.toFixed(2) + ' V';
      art.textContent = '';
      var a = frame('输出电压', 'V', [0, 0.5, 1, 1.5], function (v) { return v / 1.86; }, String);
      a.path([[0, 0], [st.v, st.v]], 'stroke:var(--c-axis);stroke-width:1.4');
      if (moved) a.path(xy(ref, 1.8), 'stroke:var(--ink3);stroke-dasharray:5 4;stroke-width:1.5');
      [c.vil, c.vih].forEach(function (v) { a.line(a.X(v), a.top, a.X(v), a.bot, 'stroke:var(--ink2);stroke-width:1.2;stroke-dasharray:6 4'); });
      a.path(xy(c, st.v), 'stroke:var(--s1);stroke-width:2.4');
      a.g.appendChild(h('circle', { cx: a.X(c.vm), cy: a.Y(c.vm), r: 5, style: 'fill:var(--s2);stroke:var(--paper);stroke-width:2' }));
      art.appendChild(a.g);
      var lg = function (v) { return (Math.log(v) / Math.LN10 + 14) / 10; };
      var b = frame('从电源直通到地的电流（纵轴取对数）', '电流', [1e-14, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4], lg, function (v) { return si(v, 'A'); });
      if (moved) b.path(ref.amps, 'stroke:var(--ink3);stroke-dasharray:5 4;stroke-width:1.5');
      b.path(c.amps, 'stroke:var(--s1);stroke-width:2.4');
      art.appendChild(b.g);
      out.textContent = '';
      [['翻转点', c.vm.toFixed(3) + ' V'], ['是电源的', (100 * c.vm / st.v).toFixed(0) + '%'], ['低电平噪声容限', (1000 * c.nml).toFixed(0) + ' mV'], ['高电平噪声容限', (1000 * c.nmh).toFixed(0) + ' mV'], ['直通电流峰值', si(c.imax, 'A')]]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = (moved ? '灰色虚线是 inv_1 在 1.8 V 下的样子，拿来对照。' : '') + '圆点是翻转点，两条竖虚线是 vil 和 vih。曲线由事先仿真好的 ' + d.rows.length + ' 条插值得到，电压误差不到 10 mV。';
    }
    sync(); draw();
  };
  window.LAB_WIDGETS.spice_vtc.model = { curve: curve };
})();
