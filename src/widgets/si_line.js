// 一根线：驱动器、串联电阻、线、负载、线尾的端接。上图是某一时刻线上各处的电压，下图是两头的波形。
// 算法和 pcb/si/line.py 一样，时间步 1 ps；pcb/si/widget_check.py 拿随机的参数和 Python 对过。
(function () {
  var DT = 1e-12, V = 3.3, PS = 5.70;                                  // 外层走线，1 mm 走 5.70 ps

  // o: rs 驱动器 + 串联电阻，z0，td 秒，tr 秒，c 法，rl 欧（0 是开路），end 秒
  function run(o) {
    var n = Math.max(1, Math.round(o.td / DT)), steps = Math.round(o.end / DT), k, v, sum, g;
    var near = new Float64Array(steps), far = new Float64Array(steps), fwd = new Float64Array(steps), bwd = new Float64Array(steps);
    var gs = 1 / o.rs, gz = 1 / o.z0, gc = 2 * o.c / DT, gl = o.rl ? 1 / o.rl : 0, vc = 0, ic = 0, want;
    for (k = 0; k < steps; k++) {
      var back = k >= n ? bwd[k - n] : 0, come = k >= n ? fwd[k - n] : 0;
      v = (gz * 2 * back + gs * V * Math.min(k * DT / o.tr, 1)) / (gz + gs);
      near[k] = v; fwd[k] = v - back;
      sum = gz * 2 * come; g = gz + gl;
      if (gc) { want = vc + ic / gc; sum += gc * want; g += gc; }
      v = sum / g;
      if (gc) { ic = gc * (v - want); vc = v; }
      far[k] = v; bwd[k] = v - come;
    }
    return { near: near, far: far, fwd: fwd, bwd: bwd, n: n };
  }

  // 第 k 步，离驱动器 p（0…1）处的电压：往右走的波加上往左走的波
  function along(r, k, p) {
    var a = k - Math.round(p * r.n), b = k - Math.round((1 - p) * r.n);
    return (a >= 0 ? r.fwd[a] : 0) + (b >= 0 ? r.bwd[b] : 0);
  }

  function look(r) {
    var top = -9, i20 = -1, i80 = -1, k;
    for (k = 0; k < r.far.length; k++) {
      if (r.far[k] > top) top = r.far[k];
      if (i20 < 0 && r.far[k] >= 0.2 * V) i20 = k;
      if (i80 < 0 && r.far[k] >= 0.8 * V) i80 = k;
    }
    return { top: top, edge: i80 >= 0 ? (i80 - i20) * DT : null };
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.si_line = function (el) {
    var h = LAB.h, st = { r: 20, s: 0, z: 76, mm: 50, tr: 0.32, c: 6, par: 0, t: 0 }, r = null, end = 0, timer = null;
    var top = h('div', {}), wave = h('div', {}), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote' });
    var knobs = [['r', '驱动器', 10, 100, 1, ' Ω'], ['tr', '边沿', 0, 100, 1, ' ns'], ['mm', '线长', 5, 300, 5, ' mm'], ['z', '线的阻抗', 30, 120, 1, ' Ω'], ['s', '串联电阻', 0, 100, 1, ' Ω'], ['c', '负载', 0, 20, 1, ' pF']];
    var ui = {};
    var row = h('div', { class: 'wrow' });
    knobs.forEach(function (k) {
      var b = h('b', {}), i = h('input', { type: 'range', min: k[2], max: k[3], step: k[4], 'aria-label': k[1], oninput: function () { st[k[0]] = k[0] === 'tr' ? 0.1 * Math.pow(50, i.value / 100) : +i.value; work(); } });
      ui[k[0]] = [i, b, k[5]];
      row.appendChild(h('label', {}, [k[1], i, b]));
    });
    var segs = ['开路', '并联到地'].map(function (t, k) { return h('button', { type: 'button', onclick: function () { st.par = k; work(); } }, [t]); });
    function preset(o) { return function () { Object.keys(o).forEach(function (k) { st[k] = o[k]; }); work(); }; }
    var play = h('button', { class: 'b', type: 'button', onclick: function () { if (timer) stop(); else start(); } }, ['▶ 放一遍']);
    var rt = h('input', { type: 'range', min: 0, max: 400, step: 1, 'aria-label': '时刻', oninput: function () { stop(); st.t = +rt.value; draw(); } }), bt = h('b', {});
    el.appendChild(row);
    el.appendChild(h('div', { class: 'wrow' }, [h('span', {}, ['线尾']), h('div', { class: 'seg' }, segs),
      h('button', { class: 'b', type: 'button', onclick: preset({ r: 20, tr: 0.32, mm: 50, z: 76, s: 0, c: 6, par: 0 }) }, ['FPGA，不端接']),
      h('button', { class: 'b', type: 'button', onclick: preset({ r: 20, tr: 0.32, mm: 50, z: 76, s: 39, c: 6, par: 0 }) }, ['串 39 Ω']),
      h('button', { class: 'b', type: 'button', onclick: preset({ r: 53, tr: 0.5, mm: 50, z: 76, s: 39, c: 12, par: 0 }) }, ['自己的芯片也串 39 Ω'])]));
    el.appendChild(top);
    el.appendChild(h('div', { class: 'wrow' }, [play, h('label', {}, ['时刻', rt, bt])]));
    el.appendChild(wave); el.appendChild(out); el.appendChild(note);

    function stop() { if (timer) { clearInterval(timer); timer = null; play.textContent = '▶ 放一遍'; } }
    function start() {
      if (st.t >= 400) st.t = 0;
      play.textContent = '⏸ 停';
      timer = setInterval(function () {
        if (!el.isConnected) return stop();
        st.t = Math.min(400, st.t + 2); draw();
        if (st.t >= 400) stop();
      }, 40);
    }

    function svg(H, label) { return h('svg', { viewBox: '0 0 820 ' + H, width: 820, height: H, role: 'img', 'aria-label': label, style: 'max-width:100%;height:auto;display:block' }); }
    function put(g, tag, a) { g.appendChild(h(tag, a)); }
    function text(g, x, y, s, a, css) { put(g, 'text', { x: x, y: y, 'text-anchor': a || 'middle', style: 'fill:var(--ink2);font:11.5px var(--font);' + (css || ''), text: s }); }
    function path(g, pts, css) { put(g, 'path', { d: 'M' + pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' L'), style: 'fill:none;stroke-width:2.2;stroke-linejoin:round;' + css }); }

    function work() {
      var td = st.mm * PS * 1e-12, tr = st.tr * 1e-9;
      end = Math.max(6e-9, 12 * td + 3 * tr);
      r = run({ rs: st.r + st.s, z0: st.z, td: td, tr: tr, c: st.c * 1e-12, rl: st.par ? st.z : 0, end: end });
      if (!timer) st.t = Math.round(400 * Math.min(0.9, (0.6 * td + 0.5 * tr) / end));
      draw();
    }

    function draw() {
      var k = Math.min(r.far.length - 1, Math.round(st.t / 400 * (r.far.length - 1))), g, i, pts, L = 70, W = 680, Y, X;
      Object.keys(ui).forEach(function (n) {
        ui[n][0].value = n === 'tr' ? Math.round(100 * Math.log(st.tr / 0.1) / Math.log(50)) : st[n];
        ui[n][1].textContent = (n === 'tr' ? st.tr.toFixed(2) : st[n]) + ui[n][2];
      });
      segs.forEach(function (b, n) { b.className = n === st.par ? 'on' : ''; b.setAttribute('aria-pressed', n === st.par); });
      rt.value = st.t; bt.textContent = (k * DT * 1e9).toFixed(2) + ' ns';

      g = svg(196, '这一时刻线上各处的电压'); Y = function (v) { return 142 - 20 * v; };
      text(g, 6, 14, '这一刻，线上各处的电压', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      [0, V].forEach(function (v) { put(g, 'line', { x1: L, y1: Y(v), x2: L + W, y2: Y(v), style: 'stroke:var(--c-axis);' + (v ? 'stroke-dasharray:6 4' : '') }); text(g, L - 8, Y(v) + 4, v ? '3.3 V' : '0', 'end'); });
      pts = []; for (i = 0; i <= 160; i++) pts.push([L + W * i / 160, Y(along(r, k, i / 160))]);
      path(g, pts, 'stroke:var(--s3)');
      put(g, 'line', { x1: L, y1: 172, x2: L + W, y2: 172, style: 'stroke:var(--gold,#8a6400);stroke-width:5' });
      [[0, r.near[k], 1, '驱动器'], [1, r.far[k], 2, '线尾']].forEach(function (e) {
        put(g, 'circle', { cx: L + W * e[0], cy: Y(e[1]), r: 5.5, style: 'fill:var(--s' + e[2] + ');stroke:var(--paper);stroke-width:2' });
        text(g, L + W * e[0], 192, e[3] + '　' + e[1].toFixed(2) + ' V', 'middle', 'fill:var(--ink)');
      });
      text(g, L + W / 2, 192, st.mm + ' mm，走一趟 ' + (st.mm * PS / 1000).toFixed(2) + ' ns');
      top.textContent = ''; top.appendChild(g);

      g = svg(250, '两头的波形'); Y = function (v) { return 190 - 26 * v; }; X = function (t) { return L + W * t / end; };
      text(g, 6, 14, '两头的电压随时间', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      [[1, '驱动器一头'], [2, '线尾']].forEach(function (e, n) {
        put(g, 'line', { x1: 160 + 110 * n, y1: 10, x2: 178 + 110 * n, y2: 10, style: 'stroke:var(--s' + e[0] + ');stroke-width:3' }); text(g, 184 + 110 * n, 14, e[1], 'start');
      });
      [0, 1, 2, 3, 4, 5, 6].forEach(function (v) { put(g, 'line', { x1: L, y1: Y(v), x2: L + W, y2: Y(v), style: 'stroke:var(--c-grid)' }); if (v % 2 === 0) text(g, L - 8, Y(v) + 4, v + ' V', 'end'); });
      put(g, 'line', { x1: L, y1: Y(V), x2: L + W, y2: Y(V), style: 'stroke:var(--ink2);stroke-dasharray:6 4' }); text(g, L + W + 6, Y(V) + 4, '3.3 V', 'start');
      put(g, 'line', { x1: X(k * DT), y1: 26, x2: X(k * DT), y2: 214, style: 'stroke:var(--s3);stroke-width:1.5' });
      var step = end > 20e-9 ? 5 : end > 9e-9 ? 2 : 1;
      for (i = 0; i * step * 1e-9 <= end; i++) text(g, X(i * step * 1e-9), 232, i * step + (i ? '' : ' ns'));
      [[r.near, 1], [r.far, 2]].forEach(function (w) {
        pts = []; for (i = 0; i <= 700; i++) { var j = Math.min(w[0].length - 1, Math.round(i / 700 * (w[0].length - 1))); pts.push([L + W * i / 700, Math.max(22, Y(w[0][j]))]); }
        path(g, pts, 'stroke:var(--s' + w[1] + ')');
      });
      wave.textContent = ''; wave.appendChild(g);

      var m = look(r), over = m.top - V, last = st.par ? V * st.z / (st.z + st.r + st.s) : V, long = st.tr * 1000 / PS;
      out.textContent = '';
      [['线尾冲过头', (over > 0.005 ? '+' + over.toFixed(2) : '0') + ' V'], ['线尾边沿 20 – 80%', m.edge === null ? '到不了 80%' : (m.edge * 1e9).toFixed(2) + ' ns'], ['最后停在', last.toFixed(2) + ' V'],
        ['高电平时的直流', st.par ? (1000 * V / (st.z + st.r + st.s)).toFixed(0) + ' mA' : '0'], ['线长 ÷ 边沿长', (st.mm / long).toFixed(2)]]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      var bad = [];
      if (over > 0.5) bad.push('冲过头超过 0.5 V，PSRAM 的手册不允许');
      if (m.edge === null || m.edge > 1.5e-9) bad.push('边沿慢过 1.5 ns，做它的时钟太慢');
      if (last < V - 0.4) bad.push('高电平不到 2.9 V，它不认');
      note.textContent = bad.length ? bad.join('；') + '。' : '这样接，我们板子上的 PSRAM 三条要求都满足：冲过头不超过 0.5 V，边沿不慢于 1.5 ns，高电平到得了 2.9 V。';
    }
    work();
  };
  window.LAB_WIDGETS.si_line.model = { run: run, along: along, look: look };
})();
