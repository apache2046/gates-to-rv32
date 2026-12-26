// 两根走线的截面：线宽、间距、离平面多远 → 阻抗和串扰。每拖一下，当场解一次几十个未知数的方程。
// 算法和 pcb/si/field.py 一样，只是段切得粗一点；pcb/si/widget_check.py 拿随机的截面和 Python 对过。
(function () {
  var C0 = 299792458, E0 = 8.8541878128e-12, T = 0.035, N = 15;

  function solve(m, b) {
    var n = b.length, i, j, k, p, f, t;
    for (i = 0; i < n; i++) {
      for (p = i, j = i + 1; j < n; j++) if (Math.abs(m[j][i]) > Math.abs(m[p][i])) p = j;
      t = m[i]; m[i] = m[p]; m[p] = t; t = b[i]; b[i] = b[p]; b[p] = t;
      for (j = i + 1; j < n; j++) { f = m[j][i] / m[i][i]; if (f) { for (k = i; k < n; k++) m[j][k] -= f * m[i][k]; b[j] -= f * b[i]; } }
    }
    for (i = n - 1; i >= 0; i--) { for (k = i + 1; k < n; k++) b[i] -= m[i][k] * b[k]; b[i] /= m[i][i]; }
    return b;
  }
  function cuts(a, b, n) {
    var out = [], k, p = function (i) { return a + (b - a) * (1 - Math.cos(Math.PI * i / n)) / 2; };
    for (k = 0; k < n; k++) out.push([p(k), p(k + 1)]);
    return out;
  }
  function trace(x0, w) {
    var wall = [];
    cuts(x0, x0 + w, N).forEach(function (c) { wall.push([c[0], 0, c[1], 0]); });
    cuts(x0, x0 + w, N).forEach(function (c) { wall.push([c[0], T, c[1], T]); });
    [x0, x0 + w].forEach(function (x) { cuts(0, T, Math.floor(N / 3)).forEach(function (c) { wall.push([x, c[0], x, c[1]]); }); });
    return wall;
  }
  // 线段上均匀的电荷在 (px, py) 造成的电压，正比于 ln(距离) 沿线段的积分
  function pull(px, py, ax, ay, bx, by) {
    var dx = bx - ax, dy = by - ay, L = Math.sqrt(dx * dx + dy * dy), ux = dx / L, uy = dy / L;
    var s = (ax - px) * ux + (ay - py) * uy, d = Math.abs((ay - py) * ux - (ax - px) * uy);
    function part(q) { var r2 = q * q + d * d, v = r2 ? q * Math.log(r2) / 2 - q : 0; return d ? v + d * Math.atan2(q, d) : v; }
    return part(s + L) - part(s);
  }
  function mirrors(h, er) {
    var k = (er - 1) / (er + 1), out = k ? [[0, -k]] : [], amp = -(1 - k * k), n = 1;
    while (Math.abs(amp) > 1e-7) { out.push([2 * n * h, amp]); amp = -amp * k; n++; }
    return out;
  }
  // 第一根线上的方程，电荷来自 wall；返回矩阵
  function matrix(at, wall, h, er) {
    var seen = mirrors(h, er);
    return at.map(function (e) {
      var x = (e[0] + e[2]) / 2, y = (e[1] + e[3]) / 2;
      return wall.map(function (c) {
        var v = pull(x, y, c[0], c[1], c[2], c[3]);
        seen.forEach(function (m) { v += m[1] * pull(x, y, c[0], -c[1] - m[0], c[2], -c[3] - m[0]); });
        return -v / (2 * Math.PI * E0);
      });
    });
  }
  function charge(m, wall) {
    var q = solve(m, wall.map(function () { return 1; }));
    return q.reduce(function (s, v, i) { var c = wall[i]; return s + v * Math.sqrt(Math.pow(c[2] - c[0], 2) + Math.pow(c[3] - c[1], 2)); }, 0);
  }
  // 一根单独的线，和两根一样的线的偶模、奇模：[阻抗, 每毫米皮秒]
  function section(w, gap, h, er) {
    var a = trace(0, w), b = a.map(function (c) { return [2 * w + gap - c[0], c[1], 2 * w + gap - c[2], c[3]]; });      // b 是 a 的镜像：电荷也是镜像
    var own = [er, 1].map(function (e) { return matrix(a, a, h, e); }), other = [er, 1].map(function (e) { return matrix(a, b, h, e); });
    function mode(sign) {
      var c = own.map(function (m, k) { return charge(m.map(function (r, i) { return r.map(function (v, j) { return v + sign * other[k][i][j]; }); }), a); });
      return [1 / (C0 * Math.sqrt(c[0] * c[1])), Math.sqrt(c[0] / c[1]) / C0 * 1e9];
    }
    return { one: mode(0), even: mode(1), odd: mode(-1) };
  }
  function ipc(w, h, er) { return 87 / Math.sqrt(er + 1.41) * Math.log(5.98 * h / (0.8 * w + T)); }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.si_cross = function (el) {
    var H = LAB.h, st = { w: 0.35, gap: 0.70, h: 0.21, er: 4.4 }, ui = {}, art = H('div', {}), out = H('div', { class: 'readouts' }), note = H('div', { class: 'wnote' });
    var lim = { w: [0.08, 3], gap: [0.08, 4], h: [0.06, 1.6] }, names = { w: '线宽', gap: '边到边', h: '离平面' };
    var row = H('div', { class: 'wrow' });
    ['w', 'gap', 'h'].forEach(function (k) {
      var b = H('b', {}), i = H('input', { type: 'range', min: 0, max: 200, step: 1, 'aria-label': names[k], oninput: function () { st[k] = lim[k][0] * Math.pow(lim[k][1] / lim[k][0], i.value / 200); draw(); } });
      ui[k] = [i, b]; row.appendChild(H('label', {}, [names[k], i, b]));
    });
    var be = H('b', {}), ie = H('input', { type: 'range', min: 3, max: 5, step: 0.05, 'aria-label': '介电常数', oninput: function () { st.er = +ie.value; draw(); } });
    row.appendChild(H('label', {}, ['εr', ie, be]));
    function preset(w, gap, h) { return function () { st.w = w; st.gap = gap; st.h = h; st.er = 4.4; draw(); }; }
    el.appendChild(row);
    el.appendChild(H('div', { class: 'wrow' }, [
      H('button', { class: 'b', type: 'button', onclick: preset(0.35, 0.70, 0.21) }, ['50 Ω，中心距三倍线宽']), H('button', { class: 'b', type: 'button', onclick: preset(0.35, 0.70, 1.5) }, ['同样两根，换两层板']),
      H('button', { class: 'b', type: 'button', onclick: preset(0.30, 0.20, 0.21) }, ['USB 的一对']), H('button', { class: 'b', type: 'button', onclick: preset(1.05, 2.1, 0.21) }, ['很宽的线'])]));
    el.appendChild(art); el.appendChild(out); el.appendChild(note);

    function draw() {
      var r = section(st.w, st.gap, st.h, st.er), near = (r.even[0] - r.odd[0]) / (r.even[0] + r.odd[0]) / 2, f = ipc(st.w, st.h, st.er);
      ['w', 'gap', 'h'].forEach(function (k) { ui[k][0].value = Math.round(200 * Math.log(st[k] / lim[k][0]) / Math.log(lim[k][1] / lim[k][0])); ui[k][1].textContent = st[k].toFixed(2) + ' mm'; });
      ie.value = st.er; be.textContent = st.er.toFixed(2);
      // 截面，按比例
      var W = 820, wide = 2 * st.w + st.gap, s = Math.min(560 / (wide + 2 * st.h), 120 / st.h, 900), top = 64, base = top + st.h * s, x0 = (W - wide * s) / 2, k;
      var g = H('svg', { viewBox: '0 0 820 262', width: W, height: 262, role: 'img', 'aria-label': '两根走线的截面', style: 'max-width:100%;height:auto;display:block' });
      function add(tag, a) { g.appendChild(H(tag, a)); }
      function text(x, y, t, a, css) { add('text', { x: x, y: y, 'text-anchor': a || 'middle', style: 'fill:var(--ink2);font:12px var(--font);' + (css || ''), text: t }); }
      add('rect', { x: 20, y: top, width: W - 40, height: Math.max(1, base - top), style: 'fill:var(--ink);fill-opacity:.06' });
      add('rect', { x: 20, y: base, width: W - 40, height: 5, style: 'fill:var(--s4)' });
      var th = Math.max(3, T * s), xs = [x0, x0 + (st.w + st.gap) * s];
      // 两根线各自的回流：影子
      xs.forEach(function (x, n) {
        var c = x + st.w * s / 2, d = 'M20,' + (base + 78);
        for (k = 20; k <= W - 20; k += 5) { var q = (k - c) / s / st.h; d += ' L' + k + ',' + (base + 78 - 58 / (1 + q * q)).toFixed(1); }
        add('path', { d: d + ' L' + (W - 20) + ',' + (base + 78) + ' Z', style: 'fill:var(--s' + (n + 1) + ');fill-opacity:.22;stroke:var(--s' + (n + 1) + ');stroke-width:1.5' });
        add('rect', { x: x, y: top - th, width: Math.max(2, st.w * s), height: th, rx: 1.5, style: 'fill:var(--s' + (n + 1) + ')' });
      });
      text(24, 16, '截面（按比例），下面是两根线各自的回流', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      var c1 = xs[0] + st.w * s / 2, c2 = x0 + (st.w + st.gap / 2) * s, tight = c2 - c1 < 48;      // 线很细的时候，两个数各往一边让
      text(tight ? c1 + 2 : c1, top - th - 8, st.w.toFixed(2), tight ? 'end' : 'middle'); text(tight ? c2 + 3 : c2, top - 8, '隔 ' + st.gap.toFixed(2), tight ? 'start' : 'middle');
      text(W - 26, (top + base) / 2 + 4, 'h = ' + st.h.toFixed(2) + ' mm', 'end'); text(W - 26, base + 20, '平面', 'end');
      art.textContent = ''; art.appendChild(g);
      out.textContent = '';
      [['单独一根', r.one[0].toFixed(1) + ' Ω'], ['近端串扰', (100 * near).toFixed(near < 0.01 ? 2 : 1) + '%'], ['当成差分对', (2 * r.odd[0]).toFixed(0) + ' Ω'], ['走 1 mm', r.one[1].toFixed(2) + ' ps'],
        ['IPC 公式', f > 0 ? f.toFixed(1) + ' Ω' : '算不出来']]
        .forEach(function (x) { out.appendChild(H('div', { class: 'readout' }, [H('small', {}, [x[0]]), H('b', {}, [x[1]])])); });
      var miss = 100 * (f / r.one[0] - 1), far = st.gap / st.h;
      note.textContent = '间距是离平面距离的 ' + far.toFixed(1) + ' 倍' + (far >= 3 ? '，影子基本分得开。' : '，两个影子叠在一起。') +
        'IPC 公式' + (f > 0 ? '差 ' + (miss > 0 ? '+' : '−') + Math.abs(miss).toFixed(1) + '%' : '在这么宽的线上得出负数') + (st.w / st.h > 2 ? '：线宽超过离平面距离的两倍，它就不准了。' : '。') + '近端串扰按两头都匹配、并排得足够长来算。';
    }
    draw();
  };
  window.LAB_WIDGETS.si_cross.model = { section: section, ipc: ipc, N: N };
})();
