// 闩锁：抽头离源极多远、往焊盘里灌多少、灌多久、电源几伏 → 灌完以后，电流是停下来，还是自己维持下去。
// 电路和解法与 asic/chip/latch.py 逐句对应（五个节点、三只晶体管，隐式欧拉加牛顿法）；asic/chip/widget_check.py 拿随机的参数和 Python 对过。
(function () {
  var VT = 1.380649e-23 * 300.15 / 1.602176634e-19, GMIN = 1e-12, WELL = 950, SUB = 3000, WIDE = 20, AREA = 10, CJ = 0.2e-12;
  var PNP = { is: 1.66e-19, br: 0.1, tf: 0.5e-9 }, NPN = { is: 4.56e-18, br: 0.1, tf: 0.5e-9 };
  var BJT = [[1, 3, 0, -2], [1, 3, 0, 4], [-1, 1, 2, -1]];          // [1 是 PNP、−1 是 NPN，集电极，基极，发射极]；节点 −2 是电源，−1 是地

  function grow(v) { var e; if (v < 1) { e = Math.exp(v / VT); return [e - 1, e / VT]; } e = Math.exp(1 / VT); return [e * (1 + (v - 1) / VT) - 1, e / VT]; }
  function solve(a, b) {
    var n = b.length, k, r, c, p, t, f;
    for (k = 0; k < n; k++) {
      for (p = k, r = k + 1; r < n; r++) if (Math.abs(a[r][k]) > Math.abs(a[p][k])) p = r;
      t = a[k]; a[k] = a[p]; a[p] = t; t = b[k]; b[k] = b[p]; b[p] = t;
      for (r = k + 1; r < n; r++) { f = a[r][k] / a[k][k]; if (f) { for (c = k; c < n; c++) a[r][c] -= f * a[k][c]; b[r] -= f * b[k]; } }
    }
    for (k = n - 1; k >= 0; k--) { for (c = k + 1; c < n; c++) b[k] -= a[k][c] * b[c]; b[k] /= a[k][k]; }
    return b;
  }

  function Thyristor(dist, vio, bn) {
    this.vio = vio; this.beta = [1.1, 1.1, bn];
    this.res = [[-2, 0, WELL * dist / WIDE], [0, 1, WELL / WIDE], [2, -1, SUB * dist / WIDE], [2, 3, SUB / WIDE]];
    this.x = [vio, vio, 0, 0, vio]; this.q = this.charges(this.x);
  }
  Thyristor.prototype.volt = function (x, n) { return n === -2 ? this.vio : n === -1 ? 0 : x[n]; };
  Thyristor.prototype.charges = function (x) {
    var me = this, out = BJT.map(function (t) { var m = t[0] > 0 ? PNP : NPN; return m.tf * m.is * AREA * grow((me.volt(x, t[3]) - me.volt(x, t[2])) * t[0])[0]; });
    out.push(CJ * (x[1] - x[3]));
    return out;
  };
  Thyristor.prototype.junctions = function (x) {
    var me = this, out = [];
    BJT.forEach(function (t) { [t[3], t[1]].forEach(function (n) { out.push((me.volt(x, n) - me.volt(x, t[2])) * t[0]); }); });
    return out;
  };
  Thyristor.prototype.step = function (inj, dt) {                    // 往前走 dt 秒；Infinity 是等它停稳
    var me = this, x = this.x.slice(), turn, q, f, j;
    function put(n, s, i, vn, dv, vm, dm) {                         // 电流 i 流进节点 n（s = 1）或者流出（s = −1），它对两个电压的斜率是 dv、dm
      if (n < 0) return;
      f[n] += s * i;
      if (vn >= 0) j[n][vn] -= s * dv;
      if (vm >= 0) j[n][vm] -= s * dm;
    }
    function flow(a, b, i, g) { put(a, -1, i, a, g, b, -g); put(b, 1, i, a, g, b, -g); }
    for (turn = 0; turn < 400; turn++) {
      f = [0, 0, 0, 0, 0]; j = [0, 1, 2, 3, 4].map(function () { return [0, 0, 0, 0, 0]; });
      this.res.forEach(function (r) { flow(r[0], r[1], (me.volt(x, r[0]) - me.volt(x, r[1])) / r[2], 1 / r[2]); });
      q = this.charges(x);
      BJT.forEach(function (t, k) {
        var s = t[0], c = t[1], b = t[2], e = t[3], m = s > 0 ? PNP : NPN, bf = me.beta[k], i0 = m.is * AREA, vb = me.volt(x, b), vbe = s * (me.volt(x, e) - vb), vbc = s * (me.volt(x, c) - vb);
        var g = grow(vbe), on = g[0] * i0, don = g[1] * i0; g = grow(vbc); var off = g[0] * i0, doff = g[1] * i0;
        var ibe = on / bf + (on * m.tf - me.q[k]) / dt + GMIN * vbe, dbe = don / bf + don * m.tf / dt + GMIN, ibc = off / m.br + GMIN * vbc, dbc = doff / m.br + GMIN;
        [[e, c, on, don, e], [e, b, ibe, dbe, e], [c, e, off, doff, c], [c, b, ibc, dbc, c]].forEach(function (w) {
          [[w[0], -1], [w[1], 1]].forEach(function (z) {
            if (z[0] < 0) return;
            f[z[0]] += z[1] * s * w[2];
            if (w[4] >= 0) j[z[0]][w[4]] -= z[1] * w[3];
            if (b >= 0) j[z[0]][b] += z[1] * w[3];
          });
        });
      });
      flow(1, 3, (q[3] - this.q[3]) / dt, CJ / dt);
      f[4] += inj;
      var d = solve(j, f), next = x.map(function (v, i) { return v + d[i]; }), was = this.junctions(x), will = this.junctions(next), k = 1, i, big = 0;
      for (i = 0; i < 6; i++) if (will[i] > 0.6 && will[i] - was[i] > 0.1) k = Math.min(k, Math.max(0.1, 0.6 - was[i]) / (will[i] - was[i]));
      for (i = 0; i < 5; i++) { x[i] += k * d[i]; big = Math.max(big, Math.abs(d[i])); }
      if (k === 1 && big < 1e-9) break;
    }
    this.x = x; this.q = this.charges(x);
    return turn < 400;
  };
  Thyristor.prototype.supply = function () {
    var i0 = PNP.is * AREA, on = grow(this.vio - this.x[0])[0] * i0, off = grow(this.x[3] - this.x[0])[0] * i0;
    return (this.vio - this.x[0]) / this.res[0][2] + on * (1 + 1 / this.beta[0]) - off;
  };
  function pulse(t, inj, long) { return inj * Math.max(0, Math.min(1, (t - 100e-9) / 1e-9, (102e-9 + long - t) / 1e-9)); }
  // o = {dist µm, inj A, vio V, long s, bn}；返回每 0.5 ns 一个点：电源电流（A）、衬底抬高、阱压低（V）
  function run(o) {
    var c = new Thyristor(o.dist, o.vio, o.bn || 5), out = { i: [], sub: [], well: [] }, k, dt = 0.5e-9;
    for (k = 0; k <= 1200; k++) { c.step(pulse(k * dt, o.inj, o.long), dt); out.i.push(c.supply()); out.sub.push(c.x[2]); out.well.push(o.vio - c.x[0]); }
    return out;
  }
  // 点着以后把电源慢慢往下降：灭掉之前最低到多少伏。点不着就是 null
  function holding(dist, vio, bn) {
    var c = new Thyristor(dist, vio, bn || 5), k, last = null;
    for (k = 0; k < 400; k++) c.step(k < 100 ? 0.2 : 0, 0.5e-9);
    while (c.supply() > 1e-6) { last = c.vio; c.vio -= 0.005; if (!c.step(0, Infinity)) break; }
    return last;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.padring_latch = function (el) {
    var h = LAB.h, st = { dist: 20, inj: 1, long: 100, vio: 3.3, at: 400 }, ui = {}, sup = {}, got, hold, key = '';
    var row = h('div', { class: 'wrow' }), row2 = h('div', { class: 'wrow' }), art = h('div', {}), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    function log(lo, hi) { return [function (p) { return +(lo * Math.pow(hi / lo, p / 100)).toPrecision(2); }, function (x) { return 100 * Math.log(x / lo) / Math.log(hi / lo); }]; }
    var A = log(0.5, 60), B = log(0.1, 50), C = log(1, 100);
    var SL = [['dist', '抽头离源极', A[0], A[1], function (x) { return x + ' µm'; }], ['inj', '往焊盘里灌', B[0], B[1], function (x) { return x + ' mA'; }], ['long', '灌多久', C[0], C[1], function (x) { return x + ' ns'; }],
      ['at', '看哪一刻', function (p) { return 6 * p; }, function (x) { return x / 6; }, function (x) { return x + ' ns'; }]];
    SL.forEach(function (s) {
      var b = h('b', { style: 'min-width:4.4em' }), i = h('input', { type: 'range', min: 0, max: 100, step: 1, 'aria-label': s[1], oninput: function () { st[s[0]] = s[2](+i.value); draw(); } });
      ui[s[0]] = [i, b]; row.appendChild(h('label', {}, [s[1], i, b]));
    });
    var seg = h('div', { class: 'seg', role: 'group', 'aria-label': '电源' });
    [1.2, 1.8, 3.3, 5].forEach(function (v) { sup[v] = h('button', { type: 'button', onclick: function () { st.vio = v; draw(); } }, [v + ' V']); seg.appendChild(sup[v]); });
    row2.appendChild(h('label', {}, ['电源', seg]));
    [['抽头挪近到 5 µm', { dist: 5, inj: 1, long: 100, vio: 3.3 }], ['灌得更狠', { dist: 5, inj: 5, long: 100, vio: 3.3 }], ['换成 1.2 V', { dist: 5, inj: 5, long: 100, vio: 1.2 }], ['只有 2 ns', { dist: 20, inj: 1, long: 2, vio: 3.3 }]].forEach(function (x) {
      row2.appendChild(h('button', { class: 'b', type: 'button', onclick: function () { Object.keys(x[1]).forEach(function (k) { st[k] = x[1][k]; }); draw(); } }, [x[0]]));
    });
    [row, row2, art, out, note].forEach(function (x) { el.appendChild(x); });

    function draw() {
      SL.forEach(function (s) { ui[s[0]][0].value = Math.round(s[3](st[s[0]])); ui[s[0]][1].textContent = s[4](st[s[0]]); });
      Object.keys(sup).forEach(function (v) { var on = +v === st.vio; sup[v].className = on ? 'on' : ''; sup[v].setAttribute('aria-pressed', on); });
      var now = [st.dist, st.inj, st.long, st.vio].join();
      if (now !== key) { got = run({ dist: st.dist, inj: st.inj * 1e-3, vio: st.vio, long: st.long * 1e-9 }); hold = holding(st.dist, st.vio); key = now; }
      var k = Math.round(st.at * 2), i = got.i[k], sub = got.sub[k], well = got.well[k], end = got.i[1190], locked = end > 1e-5, busy = st.at >= 100 && st.at <= 102 + st.long, t = [];
      function rect(x, y, w, hh, css, rx) { t.push('<rect x="' + x.toFixed(1) + '" y="' + y + '" width="' + w.toFixed(1) + '" height="' + hh + '" rx="' + (rx || 0) + '" style="' + css + '"/>'); }
      function text(x, y, s, an, css) { t.push('<text x="' + x.toFixed(1) + '" y="' + y + '" text-anchor="' + (an || 'middle') + '" style="font:12.5px var(--font);fill:var(--ink);' + (css || '') + '">' + s + '</text>'); }
      function path(d, css) { t.push('<path d="' + d + '" style="fill:none;' + css + '"/>'); }
      var far = Math.log(st.dist / 0.5) / Math.log(120), tapL = 262 - 214 * far, tapR = 640 + 86 * far, N = 'fill:var(--data)', P = 'fill:var(--seq)', M = 'stroke:var(--ctl);stroke-width:3';
      // 剖面：衬底、N 阱、四块扩散区和两个抽头。横向的距离按对数画，不是真的比例
      rect(20, 62, 780, 170, 'fill:var(--io-bg);stroke:var(--io);stroke-width:1.2', 3);
      rect(430, 62, 356, 112, 'fill:var(--comb-bg);stroke:var(--comb);stroke-width:1.2');
      var hotS = Math.max(0, Math.min(1, sub / 0.9)), hotW = Math.max(0, Math.min(1, well / 0.97));
      t.push('<ellipse cx="352" cy="104" rx="74" ry="34" style="fill:var(--hot);opacity:' + (0.55 * hotS).toFixed(2) + '"/><ellipse cx="505" cy="100" rx="66" ry="28" style="fill:var(--hot);opacity:' + (0.55 * hotW).toFixed(2) + '"/>');
      rect(tapL, 62, 40, 20, P, 2); rect(330, 62, 46, 20, N, 2); rect(480, 62, 46, 20, P, 2); rect(560, 62, 46, 20, P, 2); rect(tapR, 62, 40, 20, N, 2);
      path('M' + (tapL + 20) + ',62 V34 H353 V62', M); path('M503,62 V34 H' + (tapR + 20) + ' V62', M);
      path('M583,62 V48', M); path('M583,12 V44', 'stroke:var(--' + (busy ? 'hot' : 'ink3') + ');stroke-width:' + (busy ? 4 : 2) + (busy ? '' : ';stroke-dasharray:3 4'));
      text((tapL + 20 + 353) / 2, 27, '地'); text(tapR + 28, 27, st.vio + ' V', 'middle'); text(592, 15, '焊盘', 'start', busy ? 'fill:var(--hot);font-weight:650' : '');
      var css = 'fill:var(--paper);font:650 11.5px var(--font)';
      text(tapL + 20, 76, '抽头', 'middle', css); text(353, 76, 'N+ 源', 'middle', css); text(503, 76, 'P+ 源', 'middle', css); text(583, 76, 'P+ 漏', 'middle', css); text(tapR + 20, 76, '抽头', 'middle', css);
      text(772, 166, 'N 阱', 'end', 'fill:var(--comb);font-weight:650'); text(786, 222, 'P 型衬底', 'end', 'fill:var(--ink2);font-weight:650');
      // 两股电流：空穴从 P+ 出来，穿过阱，到衬底的抽头；电子从 N+ 出来，到阱的抽头。粗细按电流的对数
      function thick(a) { return a > 1e-6 ? 1.2 + 1.5 * Math.log10(a / 1e-6) : 0; }
      var inHole = busy ? st.inj * 0.5e-3 : 0, hole = sub / (SUB * st.dist / WIDE), elec = Math.max(0, well) / (WELL * st.dist / WIDE), w1 = thick(Math.max(hole, inHole)), w2 = thick(elec);
      if (w1) { path('M' + (busy && !(locked && i > 1e-3) ? 583 : 503) + ',84 V196 H' + (tapL + 20) + ' V88', 'stroke:var(--seq);stroke-width:' + w1.toFixed(1) + ';stroke-linejoin:round;opacity:.75'); t.push('<path d="M' + (tapL + 12) + ',96 l8,-12 l8,12 z" style="fill:var(--seq)"/>'); text((tapL + 520) / 2 - 20, 216, '空穴', 'middle', 'fill:var(--seq);font-weight:650'); }
      if (w2) { path('M353,84 V146 H' + (tapR + 20) + ' V88', 'stroke:var(--data);stroke-width:' + w2.toFixed(1) + ';stroke-linejoin:round;opacity:.75'); t.push('<path d="M' + (tapR + 12) + ',96 l8,-12 l8,12 z" style="fill:var(--data)"/>'); text(660, 140, '电子', 'middle', 'fill:var(--data);font-weight:650'); }
      text(268, 128, '抬高 ' + Math.max(0, sub).toFixed(2) + ' V', 'end', hotS > 0.7 ? 'fill:var(--hot);font-weight:650' : 'fill:var(--ink2)'); text(543, 122, '压低 ' + Math.max(0, well).toFixed(2) + ' V', 'middle', hotW > 0.7 ? 'font-weight:650' : 'fill:var(--ink2)');
      // 两张随时间的图，共用一根横轴
      var L = 64, W = 726, X = function (ns) { return L + W * ns / 600; };
      function panel(y0, hh, top, ticks, title, series) {
        var Y = function (v) { return y0 + hh * (1 - Math.max(0, Math.min(top, v)) / top); };
        rect(X(100), y0, W * Math.min(500, st.long + 2) / 600, hh, 'fill:var(--gold-bg)');
        ticks.forEach(function (v) { path('M' + L + ',' + Y(v) + ' H' + (L + W), 'stroke:var(--c-' + (v ? 'grid' : 'axis') + ')'); text(L - 8, Y(v) + 4, String(v), 'end', 'fill:var(--ink2);font-size:12px'); });
        text(L, y0 - 9, title, 'start', 'font:650 13px var(--font)');
        series.forEach(function (s) { var d = '', n; for (n = 0; n <= 1200; n += n > 198 && n < 460 ? 1 : 6) d += (d ? 'L' : 'M') + X(n / 2).toFixed(1) + ',' + Y(s[0][n] * s[2]).toFixed(1); path(d, 'stroke:var(--' + s[1] + ');stroke-width:2.4;stroke-linejoin:round'); });
        path('M' + X(st.at) + ',' + y0 + ' V' + (y0 + hh), 'stroke:var(--ink2);stroke-width:1.4;stroke-dasharray:5 4');
        return Y;
      }
      var top = Math.max(1, Math.ceil(Math.max.apply(null, got.i) * 1e3 / 10) * 10);
      if (top < 11) top = 10;
      var Y1 = panel(272, 96, 1.2, [0, 0.4, 0.8, 1.2], '衬底抬高、阱压低多少（V）', [[got.sub, 's2', 1], [got.well, 's1', 1]]);
      path('M' + L + ',' + Y1(0.7) + ' H' + (L + W), 'stroke:var(--hot);stroke-width:1.4;stroke-dasharray:7 5'); text(L + 4, Y1(0.7) - 6, '0.7 V：结开始导通', 'start', 'fill:var(--hot);font-size:12px');
      panel(404, 84, top, [0, top / 2, top], '电源电流（mA）', [[got.i, 's6', 1e3]]);
      [0, 100, 200, 300, 400, 500, 600].forEach(function (v) { text(X(v), 506, String(v), 'middle', 'fill:var(--ink2);font-size:12px'); });
      text(L + W, 524, '时间（ns）', 'end', 'fill:var(--ink2);font-size:12px');
      t.push('<path d="M' + (L + 210) + ',259 h18" style="stroke:var(--s2);stroke-width:2.6"/><path d="M' + (L + 280) + ',259 h18" style="stroke:var(--s1);stroke-width:2.6"/>'); text(L + 232, 263, '衬底', 'start', 'font-size:12px'); text(L + 302, 263, 'N 阱', 'start', 'font-size:12px');
      art.innerHTML = '<svg viewBox="0 0 820 532" width="820" height="532" role="img" aria-label="CMOS 的剖面和闩锁的电流" style="max-width:100%;height:auto;display:block;margin:4px auto">' + t.join('') + '</svg>';
      out.textContent = '';
      [['衬底到抽头', (SUB * st.dist / WIDE).toFixed(0) + ' Ω'], ['衬底最多抬高', Math.max.apply(null, got.sub).toFixed(2) + ' V'], ['灌完以后还在流', (locked ? end * 1e3 : 0).toFixed(1) + ' mA'], ['点着了要降到', hold === null ? '点不着' : hold.toFixed(2) + ' V']]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.style.color = locked ? 'var(--hot)' : '';
      note.textContent = locked ? '锁住了：外面早就不灌了，两股电流还在互相供着。只有把电源降到 ' + hold.toFixed(2) + ' V 以下，它才会灭。'
        : hold === null ? '这么近的抽头、这么低的电源，灌多少都锁不住：抽头把电流都分走了，两只管子谁也供不住谁。'
          : Math.max.apply(null, got.sub) < 0.6 ? '衬底没有抬到 0.7 V，N+ 源极的结没有导通，灌完就恢复了。再灌大一点，或者把抽头挪远。' : '衬底抬到过 0.7 V，NPN 导通了一阵，可是还不够让 PNP 接上力，灌完就恢复了。';
    }
    draw();
  };
  window.LAB_WIDGETS.padring_latch.model = { run: run, holding: holding };
})();
