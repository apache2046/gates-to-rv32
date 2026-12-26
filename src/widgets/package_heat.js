// 一颗 QFN 焊在板子上：过孔、焊锡、平面、裸片大小、功率、风，每改一次，浏览器当场解八千个格子的导热方程。
// 几何照 asic/package/qfn.py，解法照 heat.py（那里有注释；make widget 拿两边的结果比对）。长度 mm，导热系数 W/mK。
(function () {
  var CU = 390, FR = 260, SI = 120, TIN = 58, MOLD = 0.9, FXY = 0.87, FZ = 0.31, AIR = 0.026, HALF = 38.1, PLANE = 37.1, FRAME = 0.203;

  function grid(lines, end) {
    var pts = [0, end].concat(lines.filter(function (v) { return v > 0 && v < end; }).map(function (v) { return Math.round(v * 1e6) / 1e6; })).sort(function (a, b) { return a - b; });
    pts = pts.filter(function (v, i) { return !i || v !== pts[i - 1]; });
    var keep = pts.filter(function (v, i) { return !i || v - pts[i - 1] > 1e-4; }), out = [keep[0]];
    for (var i = 1; i < keep.length; i++) {
      var at = keep[i - 1], b = keep[i];
      while (b - at > 1e-6) { var n = Math.max(1, Math.ceil((b - at) / (0.4 + 0.5 * Math.max(0, at - 4)) - 1e-9)); at = n === 1 ? b : at + (b - at) / n; out.push(at); }
    }
    return out;
  }
  function air(rise, up) {
    var dT = Math.max(rise, 0.05), room = 298.15, L = 0.0229, mid = room + dT / 2, k = 0.0263 * Math.pow(mid / 300, 0.85), nu = 15.89e-6 * Math.pow(mid / 300, 1.76), ra = 9.81 / mid * dT * L * L * L / (nu * nu) * 0.707, hot = room + dT;
    return (up ? 0.54 : 0.27) * k / L * Math.pow(ra, 0.25) + 0.9 * 5.67e-8 * (hot * hot + room * room) * (hot + room);
  }
  function wind(v) { var room = 298.15, hot = room + 9; return 0.664 * Math.sqrt(v * 0.0762 / 15.9e-6) * Math.pow(0.707, 1 / 3) * 0.0263 / 0.0762 + 0.9 * 5.67e-8 * (hot * hot + room * room) * (hot + room); }

  // o = {die: [长, 宽], vias: 每边几个, via: 间距, solder, planes, glue: 导热系数, glueT: 厚, watt, speed}
  function build(o) {
    var b = 3.5, p = 2.675, dx = o.die[0] / 2, dy = o.die[1] / 2, L = 0.4, zl = 0.35, zu = 1.6 - 0.07 - 0.35 - 0.035, zc = 1.53, zt = 1.6, zs = 1.65, zp = zs + FRAME, zg = zp + o.glueT, zd = zg + 0.254, zm = zs + 0.85, row = 3, f = 0.45;
    var mix = function (a, c) { return f * a + (1 - f) * c; }, ser = function (a, c) { return 1 / (f / a + (1 - f) / c); }, a = 0.3 * Math.sqrt(Math.PI) / 2, ring = Math.PI * (0.15 * 0.15 - 0.125 * 0.125), kv = (ring * CU + (a * a - ring) * FZ) / (a * a), holes = [], i, j;
    if (o.planes) for (i = 0; i < o.vias; i++) for (j = 0; j < o.vias; j++) {
      var x = (i - (o.vias - 1) / 2) * o.via, y = (j - (o.vias - 1) / 2) * o.via;
      if (x > -1e-9 && y > -1e-9) holes.push([Math.max(0, x - a / 2), x + a / 2, Math.max(0, y - a / 2), y + a / 2]);
    }
    var X = grid([dx, p, b - L, b, row, b + 25, PLANE].concat([].concat.apply([], holes.map(function (q) { return [q[0], q[1]]; }))), HALF), Y = grid([dy, p, b - L, b, row, b + 25, PLANE].concat([].concat.apply([], holes.map(function (q) { return [q[2], q[3]]; }))), HALF), Z = [0];
    [zl, zl + 0.035, zu, zu + 0.035, zc, zt, zs, zp, zg, zd - 0.02, zd, zm].forEach(function (z) { var last = Z[Z.length - 1], n = Math.max(1, Math.round((z - last) / 0.2)); for (var q = 1; q <= n; q++) Z.push(n > 1 ? last + (z - last) * q / n : z); });
    var B = [], box = function (x0, x1, y0, y1, z0, z1, kx, ky, kz, name, w) { B.push({ b: [x0, x1, y0, y1, z0, z1], k: [kx, ky, kz], name: name, w: w || 0 }); }, same = function (x0, x1, y0, y1, z0, z1, k, name, w) { box(x0, x1, y0, y1, z0, z1, k, k, k, name, w); };
    box(0, HALF, 0, HALF, 0, zt, FXY, FXY, FZ, '板');
    if (o.planes > 1) same(0, PLANE, 0, PLANE, zl, zl + 0.035, CU, '平面');
    if (o.planes > 0) same(0, PLANE, 0, PLANE, zu, zu + 0.035, CU, '平面');
    same(0, p, 0, p, zc, zt, CU, '板上的焊盘');
    box(b - L, b + 25, 0, row, zc, zt, mix(CU, FXY), ser(CU, FXY), mix(CU, FZ), '走线');
    box(0, row, b - L, b + 25, zc, zt, ser(CU, FXY), mix(CU, FXY), mix(CU, FZ), '走线');
    same(0, b, 0, b, zs, zm, MOLD, '塑封');
    same(b - L, b, 0, row, zt, zs, mix(TIN, AIR), '脚下的焊锡'); box(b - L, b, 0, row, zs, zp, mix(FR, MOLD), ser(FR, MOLD), mix(FR, MOLD), '脚');
    same(0, row, b - L, b, zt, zs, mix(TIN, AIR), '脚下的焊锡'); box(0, row, b - L, b, zs, zp, ser(FR, MOLD), mix(FR, MOLD), mix(FR, MOLD), '脚');
    same(0, p, 0, p, zt, zs, o.solder ? TIN : AIR, '底部的焊锡');
    same(0, p, 0, p, zs, zp, FR, '底部焊盘');
    same(0, dx, 0, dy, zp, zg, o.glue, '胶');
    same(0, dx, 0, dy, zg, zd - 0.02, SI, '裸片');
    same(0, dx, 0, dy, zd - 0.02, zd, SI, '结', o.watt / 4);
    holes.forEach(function (q) { box(q[0], q[1], q[2], q[3], zl, zc, kv / 2, kv / 2, kv, '过孔'); });
    return { X: X, Y: Y, Z: Z, B: B };
  }

  function solve(o) {
    var M = build(o), A = [M.X, M.Y, M.Z], size = A.map(function (v) { return v.slice(1).map(function (b, i) { return (b - v[i]) * 1e-3; }); }), mid = A.map(function (v) { return v.slice(1).map(function (b, i) { return (b + v[i]) / 2; }); });
    var nx = size[0].length, ny = size[1].length, nz = size[2].length, own = new Int16Array(nx * ny * nz).fill(-1), i, j, k, a, n;
    M.B.forEach(function (b, m) { for (k = 0; k < nz; k++) if (mid[2][k] > b.b[4] && mid[2][k] < b.b[5]) for (j = 0; j < ny; j++) if (mid[1][j] > b.b[2] && mid[1][j] < b.b[3]) for (i = 0; i < nx; i++) if (mid[0][i] > b.b[0] && mid[0][i] < b.b[1]) own[i + nx * (j + ny * k)] = m; });
    var at = new Int32Array(own.length).fill(-1), cell = [], stepOf = [1, nx, nx * ny];
    for (n = 0; n < own.length; n++) if (own[n] >= 0) { at[n] = cell.length; cell.push(n); }
    var N = cell.length, hi = [0, 1, 2].map(function () { return new Int32Array(N).fill(-1); }), lo = [0, 1, 2].map(function () { return new Int32Array(N).fill(-1); }), G = [0, 1, 2].map(function () { return new Float64Array(N); }), g0 = [0, 1, 2].map(function () { return new Float64Array(N); });
    var diag = new Float64Array(N), q = new Float64Array(N), vol = M.B.map(function () { return 0; }), faces = [], d = [0, 0, 0], ix = [0, 0, 0];
    function where(c) { ix[0] = c % nx; ix[1] = Math.floor(c / nx) % ny; ix[2] = Math.floor(c / nx / ny); d[0] = size[0][ix[0]]; d[1] = size[1][ix[1]]; d[2] = size[2][ix[2]]; }
    cell.forEach(function (c) { where(c); vol[own[c]] += d[0] * d[1] * d[2]; });
    cell.forEach(function (c, n) {
      where(c); var b = M.B[own[c]]; q[n] = b.w * d[0] * d[1] * d[2] / vol[own[c]];
      for (a = 0; a < 3; a++) {
        if (ix[a] + 1 >= size[a].length) continue;
        var m = at[c + stepOf[a]]; if (m < 0) continue;
        var g = d[(a + 1) % 3] * d[(a + 2) % 3] / (d[a] / 2 / b.k[a] + size[a][ix[a] + 1] / 2 / M.B[own[c + stepOf[a]]].k[a]);
        hi[a][n] = m; G[a][n] = g; lo[a][m] = n; g0[a][m] = g; diag[n] += g; diag[m] += g;
      }
      var area = d[0] * d[1], half = d[2] / 2 / b.k[2], covered = false;
      if (ix[2] === 0) faces.push([n, area, half, false]);
      for (k = ix[2] + 1; k < nz; k++) if (own[ix[0] + nx * (ix[1] + ny * k)] >= 0) covered = true;
      if (!covered) faces.push([n, area, half, true]);
    });
    var T = new Float64Array(N), D = new Float64Array(N), fixed = o.speed ? wind(o.speed) : 0, last = null, out = [], r = new Float64Array(N), z = new Float64Array(N), P = new Float64Array(N), Q = new Float64Array(N), round, s;
    function times(u, v) { for (n = 0; n < N; n++) v[n] = D[n] * u[n]; for (a = 0; a < 3; a++) for (n = 0; n < N; n++) { var m = hi[a][n]; if (m >= 0) { v[n] -= G[a][n] * u[m]; v[m] -= G[a][n] * u[n]; } } }
    function improve(u, v) {
      for (n = 0; n < N; n++) { s = u[n]; for (a = 0; a < 3; a++) if (lo[a][n] >= 0) s += g0[a][n] * v[lo[a][n]]; v[n] = s / D[n]; }
      for (n = N - 1; n >= 0; n--) { s = 0; for (a = 0; a < 3; a++) if (hi[a][n] >= 0) s += G[a][n] * v[hi[a][n]]; v[n] += s / D[n]; }
    }
    function dot(u, v) { var t = 0; for (n = 0; n < N; n++) t += u[n] * v[n]; return t; }
    for (round = 0; round < 40; round++) {
      D.set(diag); out = faces.map(function (f) { var g = f[1] / (1 / (fixed || air(T[f[0]], f[3])) + f[2]); D[f[0]] += g; return g; });
      times(T, Q); for (n = 0; n < N; n++) r[n] = q[n] - Q[n];
      improve(r, z); P.set(z); var rz = dot(r, z), goal = 1e-14 * dot(q, q), it = 0;
      while (dot(r, r) > goal && it++ < 3000) {
        times(P, Q); var al = rz / dot(P, Q); for (n = 0; n < N; n++) { T[n] += al * P[n]; r[n] -= al * Q[n]; }
        improve(r, z); var old = rz; rz = dot(r, z); for (n = 0; n < N; n++) P[n] = z[n] + rz / old * P[n];
      }
      var top = 0; for (n = 0; n < N; n++) top = Math.max(top, T[n]);
      if (fixed || (last !== null && Math.abs(top - last) < 5e-4 * top)) break;
      last = top;
    }
    var hot = {}, lost = 0, all = 0;
    for (n = 0; n < N; n++) { var nm = M.B[own[cell[n]]].name; hot[nm] = Math.max(hot[nm] || 0, T[n]); }
    faces.forEach(function (f, i) { var w = out[i] * T[f[0]] * 4; all += w; if (M.B[own[cell[f[0]]]].name === '塑封') lost += w; });
    return { theta: hot['结'] / o.watt, top: lost / o.watt, balance: all / o.watt, pad: hot['底部焊盘'], land: hot['板上的焊盘'], junction: hot['结'], cells: N, rounds: round + 1, M: M, own: own, at: at, T: T, nx: nx, ny: ny, nz: nz };
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.package_heat = function (el) {
    var h = LAB.h, st = { solder: true, planes: 2, vias: 4, die: 2.29, glue: 'film', watt: 1, speed: 0 }, wait = 0;
    function seg(name, items, key) {
      var box = h('div', { class: 'seg', role: 'group', 'aria-label': name });
      items.forEach(function (x) { box.appendChild(h('button', { type: 'button', onclick: function () { st[key] = x[0]; later(); } }, [x[1]])); });
      return { row: h('label', {}, [name, box]), put: function () { [].forEach.call(box.children, function (b, i) { var on = items[i][0] === st[key]; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); } };
    }
    function range(label, min, max, step, key, show) {
      var i = h('input', { type: 'range', min: min, max: max, step: step, 'aria-label': label, oninput: function () { st[key] = +i.value; later(); } }), b = h('b', {});
      return { row: h('label', {}, [label, i, b]), put: function () { i.value = st[key]; b.textContent = show(st[key]); } };
    }
    var ctl = [seg('底部焊盘', [[true, '焊上了'], [false, '没有焊上']], 'solder'), seg('板子里的铜平面', [[2, '两层'], [0, '没有']], 'planes'), range('过孔', 0, 6, 1, 'vias', function (v) { return v * v + ' 个'; }), range('裸片边长', 1, 5, 0.01, 'die', function (v) { return v.toFixed(2) + ' mm'; }),
      seg('粘片', [['film', '胶膜'], ['silver', '银胶']], 'glue'), range('功率', 0.05, 3, 0.05, 'watt', function (v) { return v.toFixed(2) + ' W'; }), seg('空气', [[0, '静止'], [1, '1 m/s'], [2.5, '2.5 m/s']], 'speed')];
    el.appendChild(h('div', { class: 'wrow' }, ctl.map(function (c) { return c.row; })));
    var pic = h('div', { style: 'margin:8px 0' }), out = h('div', { class: 'readouts' }), bar = h('div', { style: 'display:flex;gap:2px;margin:10px 0 4px' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    var ruler = h('div', { style: 'display:flex;align-items:center;justify-content:center;gap:2px;margin:0 0 10px;font-size:13px;color:var(--ink2)' });
    [pic, ruler, out, bar, note].forEach(function (x) { el.appendChild(x); });
    function later() { ctl.forEach(function (c) { c.put(); }); if (!wait) wait = setTimeout(function () { wait = 0; draw(); }, 30); }

    // 剖面：y = 0 那一刀，左右对称。竖直方向每一层给的高度不按比例，不然几十微米的一层看不见
    function section(r) {
      var M = r.M, zmax = M.Z.length - 1, H = [], y = 0, k, i, W = 760, lim = 6, sx = W / 2 / lim, t = [];
      for (k = 0; k < zmax; k++) { var th = M.Z[k + 1] - M.Z[k]; H.push(th < 0.03 ? 7 : th < 0.06 ? 9 : th < 0.1 ? 11 : 6 + 62 * th); }
      var tall = H.reduce(function (a, b) { return a + b; }, 0) + 8, yy = [];
      for (k = 0, y = tall - 4; k < zmax; k++) { y -= H[k]; yy.push(y); }
      for (k = 0; k < zmax; k++) for (i = 0; i < r.nx && M.X[i] < lim; i++) {
        var c = i + r.nx * r.ny * k; if (r.own[c] < 0) continue;
        var v = r.T[r.at[c]] / r.junction, lev = 1 + Math.min(6, Math.floor(7 * v)), x0 = M.X[i] * sx, x1 = Math.min(M.X[i + 1], lim) * sx, nm = M.B[r.own[c]].name, tip = nm + '　' + (25 + r.T[r.at[c]]).toFixed(1) + ' °C';
        [W / 2 + x0, W / 2 - x1].forEach(function (x) { t.push('<rect x="' + x.toFixed(1) + '" y="' + yy[k].toFixed(1) + '" width="' + (x1 - x0 + 0.4).toFixed(1) + '" height="' + (H[k] + 0.4).toFixed(1) + '" style="fill:var(--q' + lev + ')" data-tip="' + tip + '"/>'); });
      }
      var edge = function (z0, z1, w, name) {                                 // 几样东西的轮廓
        var a = M.Z.findIndex(function (z) { return Math.abs(z - z0) < 1e-6; }), b = M.Z.findIndex(function (z) { return Math.abs(z - z1) < 1e-6; });
        t.push('<rect x="' + (W / 2 - w * sx).toFixed(1) + '" y="' + yy[b - 1].toFixed(1) + '" width="' + (2 * w * sx).toFixed(1) + '" height="' + (yy[a] + H[a] - yy[b - 1]).toFixed(1) + '" style="fill:none;stroke:var(--fig-ink);stroke-width:1;pointer-events:none"/>');
      }, z = M.Z, zs = 1.65, zp = zs + FRAME, zg = zp + (st.glue === 'film' ? 0.02 : 0.025), zd = zg + 0.254;
      edge(0, 1.6, lim); edge(zs, zs + 0.85, 3.5); edge(zs, zp, 2.675); edge(zg, zd, st.die / 2);
      return '<svg viewBox="0 0 ' + W + ' ' + tall.toFixed(0) + '" width="100%" role="img" aria-label="剖面上的温度">' + t.join('') + '</svg>';
    }
    function draw() {
      var o = { die: [st.die, st.die], vias: st.planes ? st.vias : 0, via: Math.min(1.2, 4.6 / Math.max(1, st.vias - 1)), solder: st.solder, planes: st.planes, glue: st.glue === 'film' ? 0.25 : 2, glueT: st.glue === 'film' ? 0.02 : 0.025, watt: st.watt, speed: st.speed }, r = solve(o), hotT = 25 + r.junction;
      pic.innerHTML = section(r);
      ruler.textContent = '';                                                 // 颜色对着的温度：浅色、深色两种页面里深浅的方向相反，所以画一把尺子
      ruler.appendChild(h('span', { style: 'margin-right:6px' }, ['25 °C']));
      for (var q = 1; q <= 7; q++) ruler.appendChild(h('span', { style: 'width:26px;height:12px;background:var(--q' + q + ')' }));
      ruler.appendChild(h('span', { style: 'margin-left:6px' }, [hotT.toFixed(0) + ' °C']));
      out.textContent = '';
      [['结温', hotT.toFixed(0) + ' °C'], ['θJA', r.theta.toFixed(1) + ' K/W'], ['从塑封体顶上走的', (100 * r.top).toFixed(1) + '%'], ['格子', String(r.cells)]].forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      bar.textContent = '';
      [['芯片到底部焊盘', r.junction - r.pad, 's1'], ['焊锡', r.pad - r.land, 's2'], ['板子和空气', r.land, 's3']].forEach(function (s) {
        bar.appendChild(h('div', { style: 'width:' + Math.max(0.5, 100 * s[1] / r.junction) + '%;min-width:3px' }, [h('div', { style: 'height:22px;border-radius:4px;background:var(--' + s[2] + ')', 'data-tip': s[0] + '　' + s[1].toFixed(1) + ' K' }), h('small', { style: 'white-space:nowrap;color:var(--ink2)' }, [s[1] > 0.13 * r.junction ? s[0] + ' ' + s[1].toFixed(1) + ' K' : ''])]));
      });
      note.textContent = (hotT > 125 ? '超过 125 °C 了，多数芯片不允许。' : '') + '周围 25 °C。上面是从正中切开的剖面，颜色对着的温度看下面那把尺子；竖直方向不按比例。横条是这些温升各花在哪一段路上。';
      note.style.color = hotT > 125 ? 'var(--hot)' : '';
    }
    ctl.forEach(function (c) { c.put(); });
    draw();
  };
  window.LAB_WIDGETS.package_heat.model = function (o) { var r = solve(o); return { theta: r.theta, top: r.top, balance: r.balance, pad: r.pad / o.watt, cells: r.cells }; };
})();
