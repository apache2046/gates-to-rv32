// 电路板的几个部件共用：解开压缩的黑白图，胖一圈，找连在一起的铜，电气测试。
// 算法和 pcb/basics 里的 bitmap.py、etest.py 相同，用 pcb/basics/jscheck.py 在 node 里逐项比对。
window.PCB = (function () {
  'use strict';
  // 一张图是 Uint8Array，一个像素一个数，0 或 1，从左上角往右、往下排。S = {W, H, res, w, h}
  function shape(w, h, res) { return { w: w, h: h, res: res, W: Math.round(w * res), H: Math.round(h * res) }; }
  function blank(S, v) { var a = new Uint8Array(S.W * S.H); if (v) a.fill(1); return a; }
  function unpack(S, s) {                                             // webdata.py 的 pack 反过来
    var a = blank(S), row = new Uint8Array(S.W), rows = s.split(','), r, i, t, x, k;
    for (r = 0; r < S.H; r++) {
      if (rows[r]) { t = rows[r].split(' '); for (i = 0, x = 0; i < t.length; i += 2) { x += parseInt(t[i], 36); for (k = x + parseInt(t[i + 1], 36); x < k; x++) row[x] ^= 1; } }
      a.set(row, r * S.W);
    }
    return a;
  }
  function op(f) { return function (a, b) { var n = a.length, o = new Uint8Array(n), i; for (i = 0; i < n; i++) o[i] = f(a[i], b[i]); return o; }; }
  var and = op(function (x, y) { return x & y; }), or = op(function (x, y) { return x | y; }), minus = op(function (x, y) { return x & (y ^ 1); });
  function not(a) { var n = a.length, o = new Uint8Array(n), i; for (i = 0; i < n; i++) o[i] = a[i] ^ 1; return o; }
  function area(S, a) { var n = 0, i; for (i = 0; i < a.length; i++) n += a[i]; return n / S.res / S.res; }
  function any(a) { return a.indexOf(1) >= 0; }
  function fill(S, a, pts, v) {                                       // 涂满一个多边形：像素的中心在里面才算
    var cross = {}, n = pts.length, i, r, k, W = S.W;
    for (i = 0; i < n; i++) {
      var p = pts[(i + n - 1) % n], q = pts[i], u0 = p[0] * S.res, v0 = (S.h - p[1]) * S.res, u1 = q[0] * S.res, v1 = (S.h - q[1]) * S.res, t;
      if (v0 > v1) { t = u0; u0 = u1; u1 = t; t = v0; v0 = v1; v1 = t; }
      var slope = v1 > v0 ? (u1 - u0) / (v1 - v0) : 0;
      for (r = Math.max(0, Math.ceil(v0 - 0.5)); r < Math.min(S.H, Math.ceil(v1 - 0.5)); r++) (cross[r] = cross[r] || []).push(u0 + (r + 0.5 - v0) * slope);
    }
    for (r in cross) {
      var us = cross[r].sort(function (x, y) { return x - y; });
      for (k = 0; k + 1 < us.length; k += 2) { var x0 = Math.max(0, Math.ceil(us[k] - 0.5)), x1 = Math.min(W, Math.ceil(us[k + 1] - 0.5)); if (x1 > x0) a.fill(v, r * W + x0, r * W + x1); }
    }
  }
  function circle(x, y, d) { var o = [], k; for (k = 0; k < 48; k++) o.push([x + d / 2 * Math.cos(2 * Math.PI * k / 48), y + d / 2 * Math.sin(2 * Math.PI * k / 48)]); return o; }
  function grow(S, a, r) {                                            // 每个 1 变成一个半径 r 毫米的圆
    var R = r * S.res + 1e-6, o = blank(S), W = S.W, H = S.H, m = Math.floor(R), dy, i, x, b, e;
    for (dy = -m; dy <= m; dy++) {
      var dx = Math.floor(Math.sqrt(R * R - dy * dy));
      for (i = Math.max(0, -dy); i < Math.min(H, H - dy); i++) {
        b = i * W; e = b + W;
        for (x = a.indexOf(1, b); x >= 0 && x < e;) {
          var z = a.indexOf(0, x); if (z < 0 || z > e) z = e;
          o.fill(1, (i + dy) * W + Math.max(0, x - b - dx), (i + dy) * W + Math.min(W, z - b + dx));
          if (z >= e) break;
          x = a.indexOf(1, z);
        }
      }
    }
    return o;
  }
  function shrink(S, a, r) { return not(grow(S, not(a), r)); }
  function pixel(S, x, y) { return Math.min(S.H - 1, Math.max(0, Math.trunc((S.h - y) * S.res))) * S.W + Math.min(S.W - 1, Math.max(0, Math.trunc(x * S.res))); }
  function around(S, x, y, d) { var r = d / 2 + 1.5 / S.res, o = [], t; for (t = 0; t < 32; t++) o.push(pixel(S, x + r * Math.cos(t * Math.PI / 16), y + r * Math.sin(t * Math.PI / 16))); return o; }
  // 几层铜加上孔壁，哪些地方连成一块：每一段连着的像素先自成一家，挨着的并成一家
  function join(S, layers, barrels) {
    var boss = [], lab = layers.map(function () { return new Int32Array(S.W * S.H).fill(-1); });
    function root(i) { while (boss[i] !== i) { boss[i] = boss[boss[i]]; i = boss[i]; } return i; }
    layers.forEach(function (a, k) {
      var L = lab[k], W = S.W, r, x, i, on, up;
      for (r = 0; r < S.H; r++) for (x = 0, on = -1; x < W; x++) {
        i = r * W + x;
        if (!a[i]) { on = -1; continue; }
        if (on < 0) { on = boss.length; boss.push(on); }
        L[i] = on;
        up = r ? L[i - W] : -1;
        if (up >= 0 && root(up) !== root(on)) boss[root(up)] = root(on);
      }
    });
    barrels.forEach(function (h) {
      var first = -1;
      lab.forEach(function (L) { around(S, h[0], h[1], h[2]).forEach(function (i) { if (L[i] >= 0) { if (first < 0) first = L[i]; else boss[root(L[i])] = root(first); } }); });
    });
    return { lab: lab, root: root };
  }
  // 电气测试。points 的每一项：[网络, 引脚, x, y, 哪面, 孔径, 宽, 高, 盖着]；cover 是 {T: 图, B: 图}
  function check(S, layers, barrels, points, cover) {
    var cu = join(S, layers, barrels), found = {}, order = [], blind = [], owner = {}, opens = {}, shorts = [], n = 0;
    points.forEach(function (p) {
      if (p[8]) return;
      p[4].split('').forEach(function (side) {
        n++;
        var spots = p[5] ? around(S, p[2], p[3], p[5]) : [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]].map(function (q) { return pixel(S, p[2] + q[0] * p[6] / 4, p[3] + q[1] * p[7] / 4); });
        if (cover && spots.every(function (i) { return cover[side][i]; })) { blind.push(p[1]); return; }
        var L = cu.lab[side === 'T' ? 0 : layers.length - 1], hit = spots.filter(function (i) { return L[i] >= 0; });
        var piece = hit.length ? cu.root(L[hit[0]]) : p[1] + ' 那里没有铜';
        if (!found[p[0]]) { found[p[0]] = {}; order.push(p[0]); }
        (found[p[0]][piece] = found[p[0]][piece] || []).push(p[1]);
      });
    });
    order.forEach(function (net) {
      var ks = Object.keys(found[net]);
      if (ks.length > 1 || isNaN(+ks[0])) opens[net] = ks.map(function (k) { return found[net][k]; });
      ks.forEach(function (k) { (owner[k] = owner[k] || {})[net] = 1; });
    });
    Object.keys(owner).forEach(function (k) { var v = Object.keys(owner[k]).sort(); if (v.length > 1) shorts.push({ nets: v, root: +k }); });
    var nets = {}; points.forEach(function (p) { nets[p[0]] = 1; });
    return { nets: Object.keys(nets).length, points: n, opens: opens, shorts: shorts, blind: blind, cu: cu, order: order };
  }
  // 页面里的数据：压缩过的 JSON，第一次用到才解开
  var kept = {};
  function load(name) {
    if (!kept[name]) {
      kept[name] = new Promise(function (done) {                      // 旧浏览器没有 DecompressionStream，在这里出错，交给调用的人去说
        var raw = atob(document.getElementById('pcb-' + name).textContent), a = new Uint8Array(raw.length), i;
        for (i = 0; i < raw.length; i++) a[i] = raw.charCodeAt(i);
        done(new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).json().then(open));
      });
    }
    return kept[name];
  }
  function open(d) { var S = shape(d.w, d.h, d.res), f; d.S = S; for (f in d.layers) d.layers[f] = unpack(S, d.layers[f]); return d; }
  function drilled(S, a, holes) { var o = a.slice(); holes.forEach(function (q) { fill(S, o, circle(q[0], q[1], q[2]), 0); }); return o; }
  return { shape: shape, blank: blank, unpack: unpack, and: and, or: or, minus: minus, not: not, area: area, any: any, fill: fill, circle: circle, grow: grow, shrink: shrink,
    pixel: pixel, around: around, join: join, check: check, load: load, open: open, drilled: drilled,
    OLD: '这个浏览器解不开板子的数据，多半是版本太旧。换一个新一点的 Chrome、Edge、Firefox 或 Safari。' };
})();
