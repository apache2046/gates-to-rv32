// 把 D 的下降沿推近时钟沿：滑块的每一格都是一次真的仿真（不插值），画出主锁存器和 Q 的波形，以及“提前量 → 时钟到 Q”那条曲线。
// 数据是页面里 id="spice-edge-data" 的那段 JSON，由 asic/spice/ff.py --data 生成；电压是 1.8 V 的百分数。
(function () {
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.spice_edge = function (el) {
    var h = LAB.h, d = JSON.parse(document.getElementById('spice-edge-data').textContent), n = d.x.length, k = 0;
    var last = d.d.reduce(function (a, v, i) { return v === null ? a : i; }, 0);                       // 还能存对的最后一格
    var r = h('input', { type: 'range', min: 0, max: n - 1, step: 1, value: 0, style: 'width:320px', 'aria-label': 'D 比时钟早多少', oninput: function () { k = +r.value; draw(); } });
    var lab = h('b', {}), art = h('div', { style: 'display:flex;flex-wrap:wrap;gap:10px 26px;justify-content:center' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    function go(i) { return function () { k = i; r.value = i; draw(); }; }
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['D 比时钟沿早', r, lab])]));
    el.appendChild(h('div', { class: 'wrow' }, [h('button', { class: 'b', type: 'button', onclick: go(0) }, ['早早到了']), h('button', { class: 'b', type: 'button', onclick: go(last) }, ['刚好赶上']),
      h('button', { class: 'b', type: 'button', onclick: go(last + 1) }, ['刚好没赶上']), h('button', { class: 'b', type: 'button', onclick: go(n - 1) }, ['时钟之后才到'])]));
    el.appendChild(art); el.appendChild(note);
    var S = function (s, a, t) { var o = {}, q; for (q in a) o[q] = a[q]; if (t !== undefined) o.text = t; return h(s, o); };
    var small = 'fill:var(--ink2);font:11px var(--font)', bold = 'fill:var(--ink);font:650 13.5px var(--font)';

    function waves() {
      var W = 470, H = 312, L = 62, pw = W - L - 12, t1 = d.t0 + d.step * (d.wave[k][0].length - 1), row = 58, amp = 40;
      var g = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': '四根线的波形', style: 'max-width:100%;height:auto' });
      var X = function (t) { return L + pw * (t - d.t0) / (t1 - d.t0); }, ramp = 10 / 0.6 / 2;
      g.appendChild(S('text', { x: 6, y: 15, style: bold }, '波形（时钟沿在 0 ps）'));
      g.appendChild(S('line', { x1: X(0), y1: 26, x2: X(0), y2: 272, style: 'stroke:var(--ink2);stroke-width:1.2;stroke-dasharray:6 4' }));
      var step = function (t, up) { return [[d.t0, up ? 0 : 100], [t - ramp, up ? 0 : 100], [t + ramp, up ? 100 : 0], [t1, up ? 100 : 0]]; };
      var series = function (v) { return v.map(function (y, i) { return [d.t0 + i * d.step, y]; }); };
      [['clk', step(0, true), 'var(--ink2)'], ['d', step(-d.x[k], false), 'var(--s3)'], ['主锁存器', series(d.wave[k][1]), 'var(--s2)'], ['q', series(d.wave[k][0]), 'var(--s1)']].forEach(function (s, i) {
        var y0 = 30 + i * (row + 2) + amp;
        [0, 100].forEach(function (v) { g.appendChild(S('line', { x1: L, y1: y0 - amp * v / 100, x2: L + pw, y2: y0 - amp * v / 100, style: 'stroke:var(--c-grid)' })); });
        g.appendChild(S('text', { x: L - 8, y: y0 - amp / 2 + 4, 'text-anchor': 'end', style: 'fill:var(--ink);font:600 12px var(--font)' }, s[0]));
        g.appendChild(h('path', { d: 'M' + s[1].map(function (p) { return X(Math.max(p[0], d.t0)).toFixed(1) + ',' + (y0 - amp * p[1] / 100).toFixed(1); }).join(' L'), style: 'fill:none;stroke-width:2.2;stroke-linejoin:round;stroke:' + s[2] }));
      });
      for (var t = -200; t <= t1; t += 200) g.appendChild(S('text', { x: X(t), y: 290, 'text-anchor': 'middle', style: small }, String(t)));
      g.appendChild(S('text', { x: L + pw / 2, y: 308, 'text-anchor': 'middle', style: small }, '时间 ps'));
      return g;
    }
    function plot() {
      var W = 330, H = 312, L = 46, T = 44, pw = W - L - 14, ph = H - T - 40, x0 = -50, x1 = 260, y0 = 240, y1 = 600;
      var g = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': '提前量和时钟到 Q 的延迟', style: 'max-width:100%;height:auto' });
      var X = function (v) { return L + pw * (v - x0) / (x1 - x0); }, Y = function (v) { return T + ph * (1 - (v - y0) / (y1 - y0)); };
      g.appendChild(S('text', { x: 6, y: 15, style: bold }, '时钟到 Q 的延迟')); g.appendChild(S('text', { x: 6, y: 34, style: small }, 'ps'));
      [300, 400, 500, 600].forEach(function (v) { g.appendChild(S('line', { x1: L, y1: Y(v), x2: L + pw, y2: Y(v), style: 'stroke:var(--c-grid)' })); g.appendChild(S('text', { x: L - 6, y: Y(v) + 4, 'text-anchor': 'end', style: small }, String(v))); });
      g.appendChild(S('rect', { x: X(x0), y: T, width: X(d.x[last]) - X(x0), height: ph, style: 'fill:var(--hot);opacity:.09' }));
      g.appendChild(S('text', { x: (X(x0) + X(d.x[last])) / 2, y: T + 18, 'text-anchor': 'middle', style: 'fill:var(--ink2);font:12px var(--font)' }, '存错'));
      [0, 50, 100, 150, 200, 250].forEach(function (v) { g.appendChild(S('text', { x: X(v), y: T + ph + 17, 'text-anchor': 'middle', style: small }, String(v))); });
      g.appendChild(S('line', { x1: L, y1: T + ph, x2: L + pw, y2: T + ph, style: 'stroke:var(--c-axis)' }));
      g.appendChild(S('text', { x: L + pw / 2, y: H - 4, 'text-anchor': 'middle', style: small }, 'D 比时钟沿早多少 ps'));
      var pts = d.x.map(function (x, i) { return [x, d.d[i]]; }).filter(function (p) { return p[1] !== null; });
      g.appendChild(h('path', { d: 'M' + pts.map(function (p) { return X(p[0]).toFixed(1) + ',' + Y(p[1]).toFixed(1); }).join(' L'), style: 'fill:none;stroke:var(--s1);stroke-width:2;stroke-linejoin:round' }));
      var ok = d.d[k] !== null;
      g.appendChild(h('circle', { cx: X(d.x[k]), cy: ok ? Y(d.d[k]) : T + ph - 8, r: 6, style: 'stroke:var(--paper);stroke-width:2;fill:var(--' + (ok ? 's1' : 'hot') + ')' }));
      return g;
    }
    function draw() {
      var x = d.x[k], v = d.d[k], late = v !== null && v > 1.1 * d.d[0];
      lab.textContent = (x < 0 ? '−' + -x + ' ps（在时钟之后）' : x + ' ps');
      art.textContent = ''; art.appendChild(waves()); art.appendChild(plot());
      note.textContent = v === null
        ? (x > 80 ? 'Q 没有变：主锁存器在半空停了一会儿，最后倒回了 1。新值丢了。' : 'Q 没有变：时钟沿到来时，新值还没有走进主锁存器。这一个周期存下的是旧值 1。')
        : '存对了，时钟到 Q 是 ' + v.toFixed(1) + ' ps' + (late ? '，比平时多 ' + (100 * (v / d.d[0] - 1)).toFixed(0) + '%。主锁存器停在半空的时间越长，Q 就越晚。' : '，和平时一样。');
    }
    draw();
  };
})();
