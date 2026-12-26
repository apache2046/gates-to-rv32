// 芯片要多大：多少个焊盘、电路要多大的地方 → 边长、谁说了算。把焊盘拖到别处，看它的线和谁交叉。
// 尺寸的算法与 asic/chip/size.py 对应（widget_check.py 拿随机的参数对过）；一圈焊盘的次序取自 asic/chip/gen/ring.csv。
(function () {
  var CORNER = 180, EDGE = 140, INNER = 45, EURO = 2800, BORDER = EDGE + CORNER + INNER;
  function forPads(n, w) { return (w || 80) * Math.ceil(n / 4) + 2 * CORNER + 2 * EDGE; }
  function forCore(mm2) { return Math.sqrt(mm2) * 1000 + 2 * BORDER; }
  function die(n, mm2, w) {
    var a = forPads(n, w), b = forCore(mm2), side = Math.max(a, b), room = Math.pow(side - 2 * BORDER, 2) / 1e6, area = side * side / 1e6;
    return { side: side, pads: a, core: b, by: a >= b ? '焊盘' : '电路', area: area, room: room, share: 1 - room / area };
  }
  function place(k, n, half) {                                      // 第 k 个：从左上角开始，逆时针。返回方框上的位置和哪条边
    var m = n / 4, s = Math.floor(k / m), a = half * (1 - 2 * (k % m + 0.5) / m);
    return [[-1, a, 0], [-a, -1, 1], [1, -a, 2], [a, 1, 3]][s];
  }
  // 画出来的线，从焊盘中心（离芯片边 105 µm）到封装的脚。order[k] 是第 k 个位置上放的是几号焊盘
  function lines(order, side) {
    var n = order.length, S = 330 / Math.max(2600, side), out = side / 2 * S, mid = (side / 2 - 105) * S, span = (side - 2 * EDGE - 2 * CORNER) / side;
    return order.map(function (foot, k) { var p = place(k, n, span), q = place(foot, n, 0.93), v = p[2] % 2 === 0; return [p[0] * (v ? mid : out), p[1] * (v ? out : mid), 212 * q[0], 212 * q[1]]; });
  }
  function turn(o, p, q) { return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0]); }
  function crossings(order, side) {
    var L = lines(order, side), out = [], i, j;
    for (i = 0; i < L.length; i++) for (j = i + 1; j < L.length; j++) {
      var a = L[i].slice(0, 2), b = L[i].slice(2), c = L[j].slice(0, 2), d = L[j].slice(2);
      if (turn(a, b, c) * turn(a, b, d) < 0 && turn(c, d, a) * turn(c, d, b) < 0) out.push([i, j]);
    }
    return out;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.padring_size = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('padring-ring').textContent), st = { n: 56, mm2: 0.014, w: 80 }, ui = {}, order = null, held = -1;
    var row = h('div', { class: 'wrow' }), row2 = h('div', { class: 'wrow' }), art = h('div', { style: 'max-width:600px;margin:4px auto;touch-action:none' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    var SL = [['n', '焊盘', 0, 100, function (p) { return 16 + 4 * Math.round(p * 0.36); }, function (x) { return (x - 16) / 4 / 0.36; }, function (x) { return x + ' 个'; }],
      ['mm2', '电路要', 0, 100, function (p) { return +(0.01 * Math.pow(1000, p / 100)).toPrecision(2); }, function (x) { return 100 * Math.log(x / 0.01) / Math.log(1000); }, function (x) { return x + ' mm²'; }],
      ['w', 'IO 单元宽', 40, 120, function (p) { return p; }, function (x) { return x; }, function (x) { return x + ' µm'; }]];
    SL.forEach(function (s) {
      var b = h('b', { style: 'min-width:4.6em' }), i = h('input', { type: 'range', min: s[2], max: s[3], step: 1, 'aria-label': s[1], oninput: function () { st[s[0]] = s[4](+i.value); if (s[0] === 'n') order = null; draw(); } });
      ui[s[0]] = [i, b]; row.appendChild(h('label', {}, [s[1], i, b]));
    });
    [['第一颗芯片', { n: 56, mm2: 0.014, w: 80 }], ['小电脑', { n: 56, mm2: 2.79, w: 80 }], ['引脚很多的芯片', { n: 144, mm2: 1, w: 80 }], ['窄一点的 IO 单元', { n: 144, mm2: 1, w: 50 }]].forEach(function (x) {
      row2.appendChild(h('button', { class: 'b', type: 'button', onclick: function () { Object.keys(x[1]).forEach(function (k) { st[k] = x[1][k]; }); order = null; draw(); } }, [x[0]]));
    });
    var back = h('button', { class: 'b', type: 'button', onclick: function () { order = null; draw(); } }, ['次序复原']); row2.appendChild(back);
    [row, row2, art, out, note].forEach(function (x) { el.appendChild(x); });

    function draw() {
      if (!order) { order = []; for (var q = 0; q < st.n; q++) order.push(q); }
      SL.forEach(function (s) { ui[s[0]][0].value = Math.round(s[5](st[s[0]])); ui[s[0]][1].textContent = s[6](st[s[0]]); });
      var r = die(st.n, st.mm2, st.w), top = Math.max(2600, r.side), S = 330 / top, C = 270, t = [], real = st.n === 56, cross = crossings(order, r.side), wires = lines(order, r.side), bad = {};
      cross.forEach(function (c) { bad[c[0]] = bad[c[1]] = true; });
      function sq(half, css) { t.push('<rect x="' + (C - half).toFixed(1) + '" y="' + (C - half).toFixed(1) + '" width="' + (2 * half).toFixed(1) + '" height="' + (2 * half).toFixed(1) + '" style="' + css + '"/>'); }
      var die2 = r.side / 2 * S, ring = (r.side / 2 - EDGE) * S, inner = (r.side / 2 - EDGE - CORNER) * S, core = Math.sqrt(st.mm2) * 500 * S;
      sq(die2, 'fill:var(--io-bg);stroke:var(--io);stroke-width:1.4'); sq(inner, 'fill:var(--paper);stroke:var(--line)'); sq(core, 'fill:var(--comb-bg);stroke:var(--comb);stroke-width:1.4');
      // 封装的脚画在外面一圈，位置固定；线从焊盘拉到和它号码相同的脚
      var spots = [], span = (r.side - 2 * EDGE - 2 * CORNER) / r.side, k;
      for (k = 0; k < st.n; k++) spots.push(place(k, st.n, span));
      [false, true].forEach(function (hot) {
        for (k = 0; k < st.n; k++) {
          if (!!bad[k] !== hot) continue;
          var u = wires[k];
          t.push('<line x1="' + (C + u[0]).toFixed(1) + '" y1="' + (C - u[1]).toFixed(1) + '" x2="' + (C + u[2]).toFixed(1) + '" y2="' + (C - u[3]).toFixed(1) + '" style="stroke:var(--' + (hot ? 'hot' : 'ink3') + ');stroke-width:' + (hot ? 1.8 : 1) + '"/>');
        }
      });
      wires.forEach(function (u) { t.push('<circle cx="' + (C + u[2]).toFixed(1) + '" cy="' + (C - u[3]).toFixed(1) + '" r="3" style="fill:var(--copper-line)"/>'); });
      var wide = Math.max(2.5, 0.82 * st.w * S), COL = { s: 'data', g: 'mem', p: 'gold', c: 'ctl' }, ZH = { s: '信号', g: '地', p: '3.3 V', c: '1.2 V' };
      for (k = 0; k < st.n; k++) {
        var w = spots[k], x = C + w[0] * die2, y = C - w[1] * die2, v = w[2] % 2 === 0, deep = CORNER * S, off = EDGE * S, d = real ? D[order[k]] : null, col = COL[d ? d[0] : 's'];
        var bx = v ? (w[0] < 0 ? x + off : x - off - deep) : x - wide / 2, by = v ? y - wide / 2 : (w[1] < 0 ? y - off - deep : y + off);
        t.push('<rect data-k="' + k + '" x="' + bx.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + (v ? deep : wide).toFixed(1) + '" height="' + (v ? wide : deep).toFixed(1) + '" rx="1" style="cursor:grab;fill:var(--' + col + (held === k ? ')' : '-bg)') + ';stroke:var(--' + (bad[k] ? 'hot' : col) + ');stroke-width:1.2" data-tip="' + (d ? '第 ' + (order[k] + 1) + ' 个：' + d[1] + '（' + ZH[d[0]] + '）' : '第 ' + (order[k] + 1) + ' 个焊盘') + '"/>');
      }
      t.push('<text x="' + C + '" y="' + (C + 4) + '" text-anchor="middle" style="font:650 12.5px var(--font);fill:var(--comb)">' + (core > 26 ? '电路' : '') + '</text>');
      t.push('<text x="' + C + '" y="533" text-anchor="middle" style="font:12.5px var(--font);fill:var(--ink2)">裸片边长 ' + r.side.toFixed(0) + ' µm　外圈的点是封装的脚</text>');
      art.innerHTML = '<svg viewBox="0 0 540 542" width="100%" role="img" aria-label="芯片俯视：焊盘环和中间的电路">' + t.join('') + '</svg>';
      out.textContent = '';
      [['芯片', r.area.toFixed(2) + ' mm²'], ['谁说了算', r.by], ['环里面用掉', (100 * st.mm2 / r.room).toFixed(0) + ' %'], ['环和空地占', (100 * r.share).toFixed(0) + ' %'], ['照 2800 €/mm²', Math.round(r.area * EURO / 100) / 10 + ' k€']]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      back.disabled = order.every(function (v, i) { return v === i; });
      note.style.color = cross.length ? 'var(--hot)' : '';
      note.textContent = cross.length ? '次序乱了：有 ' + cross.length + ' 对焊线交叉。把它拖回去，或者点“次序复原”。'
        : r.by === '焊盘' ? '焊盘说了算（pad-limited）：电路再小，芯片也不会变小。每边再加一个引脚，边长就多 ' + st.w + ' µm。' : '电路说了算（core-limited）：焊盘排得下还有富余，它们之间会空出来。多加几个引脚不花钱。';
    }
    function hit(e) { var r = e.target.closest ? e.target.closest('rect[data-k]') : null; return r ? +r.getAttribute('data-k') : -1; }
    function near(e) {                                              // 指针离哪个焊盘的位置最近
      var s = art.querySelector('svg'), b = s.getBoundingClientRect(), x = (e.clientX - b.left) / b.width * 540 - 270, y = 270 - (e.clientY - b.top) / b.height * 542, r = die(st.n, st.mm2, st.w), span = (r.side - 2 * EDGE - 2 * CORNER) / r.side, best = 0, lo = 1e9, m = Math.max(Math.abs(x), Math.abs(y)) || 1;
      for (var k = 0; k < st.n; k++) { var p = place(k, st.n, span), d = Math.hypot(p[0] - x / m, p[1] - y / m); if (d < lo) { lo = d; best = k; } }
      return best;
    }
    art.addEventListener('pointerdown', function (e) { held = hit(e); if (held >= 0) { e.preventDefault(); try { art.setPointerCapture(e.pointerId); } catch (x) { } draw(); } });
    art.addEventListener('pointermove', function (e) { if (held < 0) return; var k = near(e); if (k === held) return;
      var n = st.n, way = ((k - held) % n + n) % n <= n / 2 ? 1 : n - 1;                        // 沿着圈一步一步换过去，走近的那一边
      while (held !== k) { var next = (held + way) % n, v = order[held]; order[held] = order[next]; order[next] = v; held = next; }
      draw(); });
    ['pointerup', 'pointercancel'].forEach(function (n) { art.addEventListener(n, function () { if (held >= 0) { held = -1; draw(); } }); });
    draw();
  };
  window.LAB_WIDGETS.padring_size.model = { die: die, lines: lines, crossings: crossings };
})();
