// 两根并排的线：线距、长度、两边驱动的大小、邻居早动还是晚动 → 末端的波形、延迟、毛刺。每动一下就把 22 个节点的电路重算一遍。
// 算法和 asic/pdn/wires.py 一样（后向欧拉，每步 2 ps）；asic/pdn/widget_check.py 拿随机的参数和 Python 对过。
(function () {
  var VDD = 1.8, N = 10, R_UM = 0.893e-3, R_UP = 9.6, R_DOWN = 4.4, C_OUT = 1.8, C_IN = 2.2, WAIT = 12, RAMP = 60, CG = 0.0898, NEAR = 0.32, DT = 2, SPAN = 3200;
  // 第 2 层，来自 asic/pdn/data/wirecap.csv：线距 µm，对一边的邻居、对其余一切 fF/µm
  var TABLE = [[0.14, 0.1045, 0.0084], [0.28, 0.0801, 0.0103], [0.35, 0.0681, 0.0111], [0.42, 0.0625, 0.0117], [0.49, 0.0570, 0.0124], [0.56, 0.0514, 0.0130], [0.63, 0.0462, 0.0137], [0.7, 0.0440, 0.0141], [0.84, 0.0396, 0.0151], [1.12, 0.0311, 0.0171], [1.4, 0.0274, 0.0185], [1.68, 0, 0.0437]];
  function at(g, k) { for (var i = 1; i < TABLE.length; i++) { var a = TABLE[i - 1], b = TABLE[i]; if (g <= b[0]) return a[k] + (b[k] - a[k]) * (Math.max(g, a[0]) - a[0]) / (b[0] - a[0]); } return TABLE[TABLE.length - 1][k]; }
  function perUm(gap) { return [at(gap, 1), CG + at(gap, 2) - at(NEAR, 2)]; }
  function edge(t, s, a, b) { return a + (b - a) * Math.min(1, Math.max(0, (t - s) / RAMP)); }

  // o：{length, gap, kv, ka, v: [从, 到], a: [从, 到], skew}，线上的电平是 0 或 1。返回 {t, v, a}
  function simulate(o) {
    var per = perUm(o.gap), cc = per[0] * o.length / N, cg = per[1] * o.length / N, r = R_UM * o.length / N, n = 2 * (N + 1), g = [], c = [], i, j, k, s;
    for (i = 0; i < n; i++) { g.push(new Float64Array(n)); c.push(new Float64Array(n)); }
    function tie(m, i, j, x) { m[i][i] += x; m[j][j] += x; m[i][j] -= x; m[j][i] -= x; }
    for (k = 0; k < N; k++) { for (s = 0; s < 2; s++) { tie(g, 2 * k + s, 2 * k + 2 + s, 1 / r); c[2 * k + 2 + s][2 * k + 2 + s] += cg; } tie(c, 2 * k + 2, 2 * k + 3, cc); }
    var drive = [[o.kv, o.v], [o.ka, o.a]].map(function (d, s) {
      var pull = d[0] / (d[1][1] ? R_UP : R_DOWN);
      g[s][s] += pull; c[s][s] += C_OUT * d[0]; c[2 * N + s][2 * N + s] += C_IN;
      return [pull, d[1][0] * VDD, d[1][1] * VDD, WAIT - RAMP / 2 + (s ? o.skew : 0)];
    });
    var m = g.map(function (row, i) { return Array.from(row, function (x, j) { return x + c[i][j] / DT; }); });
    for (k = 0; k < n; k++) for (i = k + 1; i < n; i++) if (m[i][k]) { var f = m[i][k] /= m[k][k]; for (j = k + 1; j < n; j++) m[i][j] -= f * m[k][j]; }
    var x = []; for (i = 0; i < n; i++) x.push(VDD * (i % 2 ? o.a[0] : o.v[0]));
    var t0 = Math.min(-100, o.skew - 100), T = [t0], V = [x[2 * N]], A = [x[2 * N + 1]], steps = Math.round((SPAN - t0) / DT), b = new Array(n);
    for (k = 1; k <= steps; k++) {
      var t = t0 + k * DT;
      for (i = 0; i < n; i++) { b[i] = 0; for (j = 0; j < n; j++) if (c[i][j]) b[i] += c[i][j] / DT * x[j]; }
      for (s = 0; s < 2; s++) b[s] += drive[s][0] * edge(t, drive[s][3], drive[s][1], drive[s][2]);
      for (i = 0; i < n; i++) for (j = 0; j < i; j++) b[i] -= m[i][j] * b[j];
      for (i = n - 1; i >= 0; i--) { for (j = i + 1; j < n; j++) b[i] -= m[i][j] * b[j]; b[i] /= m[i][i]; }
      x = b.slice(); T.push(t); V.push(x[2 * N]); A.push(x[2 * N + 1]);
    }
    return { t: T, v: V, a: A };
  }
  function delay(t, v) { for (var k = t.length - 2; k >= 0; k--) if ((v[k] - VDD / 2) * (v[k + 1] - VDD / 2) < 0) return t[k] + (VDD / 2 - v[k]) * (t[k + 1] - t[k]) / (v[k + 1] - v[k]); return null; }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pdn_xtalk = function (el) {
    var h = LAB.h, st = { gap: 0.32, length: 500, kv: 2, ka: 8, skew: 0, mode: 'up', near: 'against' }, ui = {}, art = h('div', {}), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    var MODE = { up: [0, 1], high: [1, 1], low: [0, 0] };
    // 滑块：名字，0 – 100 的位置和数值互相换算，怎么显示
    var SL = [['gap', '线距', function (p) { return 0.14 * Math.pow(10, p / 100); }, function (x) { return 100 * Math.log(x / 0.14) / Math.LN10; }, function (x) { return x.toFixed(2) + ' µm'; }],
      ['length', '长度', function (p) { return Math.round(50 * Math.pow(30, p / 100) / 10) * 10; }, function (x) { return 100 * Math.log(x / 50) / Math.log(30); }, function (x) { return x + ' µm'; }],
      ['kv', 'v 的驱动', function (p) { return Math.round(Math.pow(16, p / 100)); }, function (x) { return 100 * Math.log(x) / Math.log(16); }, function (x) { return '× ' + x; }],
      ['ka', 'a 的驱动', function (p) { return Math.round(Math.pow(16, p / 100)); }, function (x) { return 100 * Math.log(x) / Math.log(16); }, function (x) { return '× ' + x; }],
      ['skew', 'a 比 v 晚', function (p) { return Math.round(-300 + 9 * p); }, function (x) { return (x + 300) / 9; }, function (x) { return (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x) + ' ps'; }]];
    var row = h('div', { class: 'wrow' });
    SL.forEach(function (s) {
      var b = h('b', { style: 'min-width:4.6em' }), i = h('input', { type: 'range', min: 0, max: 100, step: 1, 'aria-label': s[1], oninput: function () { st[s[0]] = s[2](+i.value); draw(); } });
      ui[s[0]] = [i, b]; row.appendChild(h('label', {}, [s[1], i, b]));
    });
    function seg(label, key, list) {
      var box = h('span', { class: 'seg' }), bs = list.map(function (x) { var b = h('button', { type: 'button', onclick: function () { st[key] = x[0]; draw(); } }, [x[1]]); box.appendChild(b); return b; });
      ui[key] = function () { bs.forEach(function (b, i) { b.className = list[i][0] === st[key] ? 'on' : ''; }); };
      return h('label', {}, [label, box]);
    }
    el.appendChild(h('div', { class: 'wrow' }, [seg('v（受害的）', 'mode', [['up', '上升'], ['high', '停在 1.8 V'], ['low', '停在 0 V']]), seg('a（隔壁的）', 'near', [['quiet', '不动'], ['with', '同向'], ['against', '反向']])]));
    el.appendChild(row); el.appendChild(art); el.appendChild(out); el.appendChild(note);

    function draw() {
      var v = MODE[st.mode], rise = st.mode === 'low' ? [0, 1] : [1, 0];                                       // 反向：v 上升或者停在高处，a 就下降
      var a = st.near === 'quiet' ? [0, 0] : st.near === 'against' ? rise : [rise[1], rise[0]];
      var o = { gap: st.gap, length: st.length, kv: st.kv, ka: st.ka, skew: st.skew, v: v, a: a }, r = simulate(o), q = st.near === 'quiet' ? r : simulate(Object.assign({}, o, { a: [0, 0] }));
      SL.forEach(function (s) { ui[s[0]][0].value = Math.round(s[3](st[s[0]])); ui[s[0]][1].textContent = s[4](st[s[0]]); });
      ui.mode(); ui.near();
      var dr = v[0] !== v[1] ? delay(r.t, r.v) : null, dq = v[0] !== v[1] ? delay(q.t, q.v) : null, rest = v[1] * VDD, peak = 0;
      r.v.forEach(function (x) { if (Math.abs(x - rest) > Math.abs(peak)) peak = x - rest; });
      var end = Math.min(SPAN, Math.max(600, 3.2 * (dr || dq || 260), st.skew + 700)), L = 52, T = 34, W = 740, H = 218, lo = -0.45, hi = 2.25;
      var X = function (t) { return L + W * (t + 100) / (end + 100); }, Y = function (x) { return T + H * (hi - x) / (hi - lo); };
      var g = h('svg', { viewBox: '0 0 820 296', width: 820, height: 296, role: 'img', 'aria-label': '两根线末端的波形', style: 'max-width:100%;height:auto;display:block' });
      function text(x, y, t, an, css) { g.appendChild(h('text', { x: x, y: y, 'text-anchor': an || 'middle', style: 'fill:var(--ink2);font:12px var(--font);' + (css || ''), text: t })); }
      function curve(t, y, css) { var d = '', k; for (k = 0; k < t.length; k += 3) if (t[k] >= -100 && t[k] <= end) d += (d ? 'L' : 'M') + X(t[k]).toFixed(1) + ',' + Y(y[k]).toFixed(1); g.appendChild(h('path', { d: d, style: 'fill:none;stroke-width:2.2;stroke-linejoin:round;' + css })); }
      [0, 0.9, 1.8].forEach(function (x) { g.appendChild(h('line', { x1: L, x2: L + W, y1: Y(x), y2: Y(x), style: 'stroke:var(--c-' + (x === 0.9 ? 'axis);stroke-dasharray:6 4' : 'grid)') })); text(L - 8, Y(x) + 4, x.toFixed(1) + ' V', 'end'); });
      var step = end > 2200 ? 500 : end > 1100 ? 200 : 100, k;
      for (k = 0; k <= end; k += step) { g.appendChild(h('line', { x1: X(k), x2: X(k), y1: T + H, y2: T + H + 5, style: 'stroke:var(--c-axis)' })); text(X(k), T + H + 20, k + (k + step > end ? ' ps' : '')); }
      curve(r.t, r.a, 'stroke:var(--s2);stroke-opacity:.85'); if (st.near !== 'quiet') curve(q.t, q.v, 'stroke:var(--s1);stroke-dasharray:6 5;stroke-width:1.7'); curve(r.t, r.v, 'stroke:var(--s1)');
      text(L, 16, '两根线的末端', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      [['s1', 'v', ''], ['s1', 'v，要是邻居不动', '6 5'], ['s2', 'a', '']].forEach(function (q, n) { var x = 170 + [0, 60, 210][n]; if (n === 1 && st.near === 'quiet') return; g.appendChild(h('line', { x1: x, x2: x + 24, y1: 12, y2: 12, style: 'stroke:var(--' + q[0] + ');stroke-width:2.4;stroke-dasharray:' + (q[2] || 'none') })); text(x + 30, 16, q[1], 'start'); });
      if (dr !== null && dq !== null && Math.abs(dr - dq) > 4) {
        var y = Y(0.9), p = X(Math.min(dr, dq)), z = X(Math.max(dr, dq));
        g.appendChild(h('path', { d: 'M' + p + ',' + (y + 14) + 'H' + z + 'M' + p + ',' + (y + 4) + 'v20M' + z + ',' + (y + 4) + 'v20', style: 'stroke:var(--hot);stroke-width:1.8;fill:none' })); text((p + z) / 2, y + 36, (dr > dq ? '+' : '−') + Math.abs(dr - dq).toFixed(0) + ' ps', 'middle', 'fill:var(--hot);font:650 13px var(--font);paint-order:stroke;stroke:var(--paper);stroke-width:5px;stroke-linejoin:round');
      }
      art.textContent = ''; art.appendChild(g); out.textContent = '';
      var per = perUm(st.gap), share = per[0] / (per[0] + per[1]);
      (dr !== null ? [['v 的延迟', dr.toFixed(0) + ' ps'], ['邻居不动时', dq.toFixed(0) + ' ps'], ['变化', (dr >= dq ? '+' : '−') + Math.abs((dr / dq - 1) * 100).toFixed(0) + '%']] : [['v 被推动', Math.abs(peak * 1e3).toFixed(0) + ' mV'], ['占电源的', Math.abs(peak / VDD * 100).toFixed(0) + '%']])
        .concat([['两根线之间', (per[0] * st.length).toFixed(1) + ' fF'], ['占 v 的线电容', (share * 100).toFixed(0) + '%']]).forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = dr === null ? (Math.abs(peak) > 0.9 ? '毛刺越过了 0.9 V：后面的门会跟着翻一下。' : Math.abs(peak) > 0.45 ? '毛刺超过电源的四分之一，后面的门输出已经在动，还没有翻。' : '毛刺不大，后面的门看不见。') :
        st.near === 'quiet' ? '邻居不动，两根线之间的电容就像接在地上。' : Math.abs(dr - dq) < 4 ? 'a 动的时候 v 不在翻转，延迟不受影响：两边的时间错开了。' : dr > dq ? 'a 往反方向动，v 要多搬一份电荷。把“a 比 v 晚”往右拖，看它先变坏，再突然没有影响。' : 'a 和 v 一起动，两根线之间的电压不变，那份电容几乎不用充。';
    }
    draw();
  };
  window.LAB_WIDGETS.pdn_xtalk.model = { simulate: simulate, delay: delay, table: TABLE };
})();
