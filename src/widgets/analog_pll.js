// 锁相环：拖动滤波器的 R、C1、C2，当场把整个环走一遍。算法和 asic/analog/pll.py 的 simulate() 一步一步相同，结果也逐项比过。
// 振荡器的曲线是页面里 id="analog-pll-data" 的那段 JSON（控制电压、频率），由 ngspice 量出来。
(function () {
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  var ICP = 10e-6, N = 10, FREF = 25e6, VDD = 1.8, GOAL = N * FREF;

  function lookup(cv, v) {
    var a = 0, b = cv.v.length, m;
    if (v <= cv.v[0]) return cv.f[0];
    while (a < b) { m = (a + b) >> 1; if (v < cv.v[m]) b = m; else a = m + 1; }                      // 第一个比 v 大的点
    var k = Math.min(a, cv.v.length - 1);
    return cv.f[k - 1] + (cv.f[k] - cv.f[k - 1]) * (v - cv.v[k - 1]) / (cv.v[k] - cv.v[k - 1]);
  }
  // 走 stop 秒。cols：把时间分成几格，每格记下控制电压和频率的最低、最高；err：每个参考沿的相位误差（秒，正的是分频后的时钟来晚了）
  function simulate(cv, r, c1, c2, stop, dt, cols) {
    var total = c1 + c2, tau = r * c1 * c2 / total, share = r * c1 / total, v1 = 0, v2 = 0, t = 0, phase = 0, turns = 0, up = false, dn = false, nref = 1, tup = 0, tdn = 0;
    var bad = -1, peak = 0, first = null, last = [], col = [], err = [], k;
    for (k = 0; k < cols; k++) col.push([1e99, -1e99, 1e99, -1e99]);
    while (t < stop) {
      var f = lookup(cv, v2), toRef = nref / FREF - t, toVco = (1 - phase) / f, hh = Math.min(dt, toRef, toVco);
      var i = (up ? ICP : 0) - (dn ? ICP : 0), mean = (v1 * c1 + v2 * c2 + i * hh) / total, gap = ((v2 - v1) - i * share) * Math.exp(-hh / tau) + i * share;
      v1 = mean - gap * c2 / total; v2 = Math.min(Math.max(mean + gap * c1 / total, 0), VDD);
      t += hh; phase += f * hh;
      if (hh === toRef) { nref++; if (!up) tup = t; up = true; }
      if (hh === toVco) { phase = 0; turns++; if (turns % N === 0) { if (!dn) tdn = t; dn = true; } }
      if (up && dn) { up = dn = false; err.push([t, tdn - tup]); }
      if (Math.abs(f / GOAL - 1) > 0.001) bad = t;
      if (f > peak) peak = f;
      if (first === null && f >= GOAL) first = t;
      if (t > stop - 2.01e-6) last.push([t, f]);
      k = col[Math.min(cols - 1, Math.floor(t / stop * cols))];
      if (v2 < k[0]) k[0] = v2; if (v2 > k[1]) k[1] = v2; if (f < k[2]) k[2] = f; if (f > k[3]) k[3] = f;
    }
    var end = t, lo = 1e99, hi = 0;                    // 最后 2 µs 里还在离开目标，就是没有锁住
    last.forEach(function (x) { if (x[0] > end - 2e-6) { lo = Math.min(lo, x[1]); hi = Math.max(hi, x[1]); } });
    return { lock: bad < 0 ? 0 : bad > end - 2e-6 ? null : bad, peak: peak, first: first, swing: hi - lo, col: col, err: err, v: v2 };
  }

  var W = window.LAB_WIDGETS.analog_pll = function (el) {
    var h = LAB.h, cv = JSON.parse(document.getElementById('analog-pll-data').textContent), stop = 60;
    var small = 'fill:var(--ink2);font:11px var(--font)', bold = 'fill:var(--ink);font:650 13px var(--font)';
    var S = function (s, a, t) { var o = {}, q; for (q in a) o[q] = a[q]; if (t !== undefined) o.text = t; return h(s, o); };
    // 滑块走的是对数：每 20 格差十倍
    var def = { r: ['电阻 R', 100, 100000, 'Ω'], c1: ['电容 C1', 10, 10000, 'pF'], c2: ['电容 C2', 1, 1000, 'pF'] }, inp = {}, out = {}, val = {};
    var round = function (x) { var e = Math.pow(10, Math.floor(Math.log(x) / Math.LN10 + 1e-9) - 1); return Math.round(x / e) * e; };
    var show = function (x, u) { return x >= 1000 ? +(x / 1000).toPrecision(2) + (u === 'Ω' ? ' kΩ' : ' nF') : +x.toPrecision(2) + ' ' + u; };
    var art = h('div', { style: 'display:flex;justify-content:center' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), wins = {};

    function slider(k) {
      var d = def[k], n = Math.round(20 * Math.log(d[2] / d[1]) / Math.LN10);
      out[k] = h('b', {});
      inp[k] = h('input', { type: 'range', min: 0, max: n, step: 1, value: 0, style: 'width:150px', 'aria-label': d[0], oninput: function () { val[k] = round(d[1] * Math.pow(10, inp[k].value / 20)); draw(); } });
      return h('label', {}, [d[0], inp[k], out[k]]);
    }
    function put(r, c1, c2) {
      var q = { r: r, c1: c1, c2: c2 }, k;
      for (k in q) { val[k] = q[k]; inp[k].value = Math.round(20 * Math.log(q[k] / def[k][1]) / Math.LN10); }
    }
    function preset(name, r, c1, c2) { return h('button', { class: 'b', type: 'button', onclick: function () { put(r, c1, c2); draw(); } }, [name]); }
    el.appendChild(h('div', { class: 'wrow' }, [slider('r'), slider('c1'), slider('c2')]));
    el.appendChild(h('div', { class: 'wrow' }, [preset('电阻太小', 300, 150, 10), preset('合适', 4700, 150, 10), preset('电阻太大', 47000, 150, 10), preset('电容大 30 倍', 820, 4700, 330)]));
    el.appendChild(h('div', { class: 'wrow' }, [h('span', {}, ['看多久：'])].concat([60, 300, 1000].map(function (u) {
      wins[u] = h('button', { class: 'b', type: 'button', onclick: function () { stop = u; draw(); } }, [u === 1000 ? '1 ms' : u + ' µs']); return wins[u]; }))));
    el.appendChild(art); el.appendChild(note);

    function panel(g, y, ph, name, y0, y1, ticks, fmt, cols, a, b, color, L, pw) {
      var Y = function (v) { return y + ph * (1 - (Math.min(Math.max(v, y0), y1) - y0) / (y1 - y0)); };
      g.appendChild(S('text', { x: 6, y: y - 8, style: bold }, name));
      ticks.forEach(function (v) { g.appendChild(S('line', { x1: L, y1: Y(v), x2: L + pw, y2: Y(v), style: 'stroke:var(--c-grid)' })); g.appendChild(S('text', { x: L - 7, y: Y(v) + 4, 'text-anchor': 'end', style: small }, fmt(v))); });
      var topd = [], botd = [];
      cols.forEach(function (c, k) { if (c[b] < c[a]) return; var x = L + pw * (k + 0.5) / cols.length; topd.push(x.toFixed(1) + ',' + (Y(c[b]) - 0.9).toFixed(1)); botd.unshift(x.toFixed(1) + ',' + (Y(c[a]) + 0.9).toFixed(1)); });
      if (topd.length) g.appendChild(h('path', { d: 'M' + topd.concat(botd).join(' L') + ' Z', style: 'stroke:none;fill:var(--' + color + ')' }));
      return Y;
    }
    function draw() {
      var q = simulate(cv, val.r, val.c1 * 1e-12, val.c2 * 1e-12, stop * 1e-6, stop > 100 ? 2e-9 : 0.5e-9, 640), k;
      for (k in def) out[k].textContent = show(val[k], def[k][3]);
      for (k in wins) wins[k].className = +k === stop ? 'b on' : 'b';
      var w = 780, L = 60, pw = w - L - 16, H = 428, g = h('svg', { viewBox: '0 0 ' + w + ' ' + H, width: w, height: H, role: 'img', 'aria-label': '相位误差、控制电压和频率随时间的变化', style: 'max-width:100%;height:auto' });
      var ec = []; for (k = 0; k < 640; k++) ec.push([1e99, -1e99]);
      q.err.forEach(function (e) { var c = ec[Math.min(639, Math.floor(e[0] / (stop * 1e-6) * 640))], v = e[1] * 1e9; if (v < c[0]) c[0] = v; if (v > c[1]) c[1] = v; });
      panel(g, 28, 84, '相位误差：分频后的时钟晚了多少 ns', -20, 40, [-20, 0, 20, 40], function (v) { return String(v).replace('-', '−'); }, ec, 0, 1, 's5', L, pw);
      panel(g, 152, 84, '控制电压 V', 0, 1.8, [0, 0.6, 1.2, 1.8], function (v) { return v.toFixed(1); }, q.col, 0, 1, 's2', L, pw);
      var Y = panel(g, 276, 104, '频率 MHz', 0, 400e6, [0, 100e6, 200e6, 300e6, 400e6], function (v) { return String(Math.round(v / 1e6)); }, q.col, 2, 3, 's1', L, pw);
      g.appendChild(S('line', { x1: L, y1: Y(GOAL), x2: L + pw, y2: Y(GOAL), style: 'stroke:var(--ink2);stroke-width:1.2;stroke-dasharray:6 4' }));
      g.appendChild(S('text', { x: L + pw, y: Y(GOAL) - 7, 'text-anchor': 'end', style: small }, '目标 250'));
      for (k = 0; k <= 6; k++) g.appendChild(S('text', { x: L + pw * k / 6, y: 397, 'text-anchor': k === 6 ? 'end' : 'middle', style: small }, String(Math.round(stop * k / 6))));
      g.appendChild(S('text', { x: L + pw / 2, y: 417, 'text-anchor': 'middle', style: small }, '时间 µs'));
      art.textContent = ''; art.appendChild(g);
      note.textContent = (q.lock === null ? stop + ' µs 之内没有锁定' + (q.peak < 0.5 * GOAL ? '：电容太大，10 µA 还没有把控制电压抬到振荡器转得动的地方。多看一会儿再下结论。' : '。') : (1e6 * q.lock).toFixed(1) + ' µs 锁定（以后一直在 ±0.1% 以内）。')
        + (q.first === null ? '' : '第一次碰到 250 MHz 是 ' + (1e6 * q.first).toFixed(1) + ' µs，最高冲到 ' + (q.peak / 1e6).toFixed(0) + ' MHz。');
    }
    put(300, 150, 10);
    draw();
  };
  W.model = { simulate: simulate };
})();
