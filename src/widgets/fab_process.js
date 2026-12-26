// 在网页里把反相器做出来：选工序，去掉、挪动，看剖面怎样变，最后通电。
// 模拟的部分和 asic/fab/wafer.py、recipe.py、probe.py 一一对应：同样的 5 nm 格子、同样的配方和掩膜（由 @gen fab_data 嵌在页面里）。
// 两边逐格比对过：dev/fab_widgets.py。
(function () {
  var AIR = 0, SI = 1, OX = 2, NIT = 3, POLY = 4, RESIST = 11, METAL = { 4: 1, 6: 1, 7: 1, 8: 1, 9: 1, 10: 1 }, D = 5;
  var MAT = { Si: 1, SiO2: 2, Si3N4: 3, poly: 4, PSG: 5, W: 6, TiN: 7, Al: 8, Cu: 9, Ta: 10 }, SIGN = { P: 1, As: 1, B: -1 };
  var NAME = ['空气', '硅', '氧化硅', '氮化硅', '多晶硅', '磷硅玻璃', '钨', '氮化钛', '铝', '铜', '钽', '光刻胶'];
  function round(v) { var f = Math.floor(v), r = v - f; return r > 0.5 || (r === 0.5 && f % 2) ? f + 1 : f; }      // 和 Python 的 round 一样：正好一半时取偶数
  function k(nm) { return round(nm / D); }
  function erf(x) {
    var a = Math.abs(x), s, t, n;
    if (a > 6) return x > 0 ? 1 : -1;
    if (a < 2.5) { s = t = a; for (n = 1; Math.abs(t) > 1e-17 * s; n++) { t *= -a * a / n; s += t / (2 * n + 1); } s *= 2 / Math.sqrt(Math.PI); }
    else { t = 0; for (n = 60; n > 0; n--) t = n / 2 / (a + t); s = 1 - Math.exp(-a * a) / Math.sqrt(Math.PI) / (a + t); }
    return x < 0 ? -s : s;
  }

  // ───────── 晶圆 ─────────
  function Wafer(nx, depth, height) {
    this.nx = nx; this.z0 = k(depth); this.nz = this.z0 + k(height); this.cols = []; this.doped = []; this.fresh = [];
    for (var x = 0; x < nx; x++) {
      this.cols.push(new Uint8Array(this.nz).fill(SI, 0, this.z0)); this.doped.push(new Float64Array(this.z0).fill(-8e14)); this.fresh.push(new Float64Array(this.z0));
    }
  }
  var P = Wafer.prototype;
  P.top = function (x) { var c = this.cols[x], z = c.length; while (z && !c[z - 1]) z--; return z; };
  function runs(c, solid) {                                            // 固体（或空地方）在哪几段：[从, 到, 从, 到, …]
    var out = [], z = 0, n = c.length;
    while (z < n) { if ((c[z] !== 0) === solid) { out.push(z); while (z < n && (c[z] !== 0) === solid) z++; out.push(z); } else z++; }
    return out;
  }
  function same(a, b) { if (a.length !== b.length) return false; for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) return false; return true; }
  P.near = function (solid, r) {                                       // 每一列里离固体（或空地方）不超过 r 格的范围
    var blocks = [], out = [], nz = this.nz, x, i, last, q;
    for (x = 0; x < this.nx; x++) { q = runs(this.cols[x], solid); last = blocks[blocks.length - 1]; if (last && same(last.q, q)) last.b = x; else blocks.push({ a: x, b: x, q: q }); }
    for (x = 0; x < this.nx; x++) {
      var sp = [];
      for (i = 0; i < blocks.length; i++) {
        var b = blocks[i], dx = Math.max(b.a - x, x - b.b, 0);
        if (dx > r) continue;
        var e = Math.floor(Math.sqrt(r * r - dx * dx));
        for (var j = 0; j < b.q.length; j += 2) sp.push(Math.max(b.q[j] - e, 0), Math.min(b.q[j + 1] + e, nz));
      }
      out.push(sp);
    }
    return out;
  };
  P.paint = function (spans, from, to) {
    for (var x = 0; x < this.nx; x++) for (var c = this.cols[x], s = spans[x], i = 0; i < s.length; i += 2) for (var z = s[i]; z < s[i + 1]; z++) if (c[z] === from) c[z] = to;
  };
  P.deposit = function (m, nm) { this.paint(this.near(true, k(nm)), AIR, m); };
  P.grow = function (nm) {
    var total = Math.max(1, k(nm)), eaten = round(0.44 * total);
    for (var x = 0; x < this.nx; x++) { var t = this.top(x); if (t && this.cols[x][t - 1] === SI) this.cols[x].fill(OX, t - eaten, t - eaten + total); }
  };
  P.resist = function (keep, nm) {
    var z = 0, x, i;
    for (x = 0; x < this.nx; x++) z = Math.max(z, this.top(x));
    z = Math.min(z + k(nm), this.nz);
    for (x = 0; x < this.nx; x++) if (keep[x]) for (i = 0; i < z; i++) if (!this.cols[x][i]) this.cols[x][i] = RESIST;
  };
  P.strip = function () { this.cols.forEach(function (c) { for (var z = 0; z < c.length; z++) if (c[z] === RESIST) c[z] = AIR; }); };
  P.etch = function (nm, rates) {
    for (var x = 0; x < this.nx; x++) {
      var c = this.cols[x], left = nm / D, t = this.top(x);
      while (left > 0.5 && t > 0) {
        var m = c[t - 1];
        if (m === AIR) { while (t && !c[t - 1]) t--; continue; }
        if (!rates[m]) break;
        var low = t; while (low && c[low - 1] === m) low--;
        var take = Math.min(t - low, Math.floor(left * rates[m] + 0.5));
        c.fill(AIR, t - take, t); left -= take / rates[m];
        if (take < t - low) break;
        t -= take;
      }
    }
  };
  P.wet = function (nm, mats) { for (var left = k(nm); left > 0; left -= 3) { var s = this.near(false, Math.min(3, left)); for (var i = 0; i < mats.length; i++) this.paint(s, mats[i], AIR); } };
  P.polishTo = function (nm) { var z = this.z0 + k(nm); this.cols.forEach(function (c) { c.fill(AIR, z); }); };
  P.polishStop = function (m) {
    var z = 0; this.cols.forEach(function (c) { z = Math.max(z, c.lastIndexOf(m) + 1); });
    if (z) this.polishTo((z - this.z0) * D);
    return z > 0;
  };
  P.implant = function (el, kev, dose, table) {
    var col = { B: 1, P: 3, As: 5 }[el], i = Math.min(Math.floor(kev / 20), table.length - 2), u = (kev - table[i][0]) / (table[i + 1][0] - table[i][0]), x, z;
    var rp = table[i][col] + u * (table[i + 1][col] - table[i][col]), dr = table[i][col + 1] + u * (table[i + 1][col + 1] - table[i][col + 1]);
    var peak = SIGN[el] * dose / (Math.sqrt(2 * Math.PI) * dr * 1e-7), far = k(rp + 5 * dr) + 2, prof = [], blocks = [], last;
    for (i = 0; i < far; i++) prof.push(peak * Math.exp(-Math.pow((i + 0.5) * D - rp, 2) / (2 * dr * dr)));
    for (x = 0; x < this.nx; x++) {
      var t = this.top(x); last = blocks[blocks.length - 1];
      if (last && last.t === t) { last.b = x; continue; }
      var deep = new Float64Array(this.z0), lo = Math.max(0, t - far), hi = Math.min(this.z0, t);
      for (z = lo; z < hi; z++) deep[z] = prof[t - 1 - z];
      blocks.push({ a: x, b: x, t: t, deep: deep, lo: lo, hi: hi });
    }
    var s = 0.7 * dr / D * Math.SQRT2;
    blocks[0].a = -1e6; blocks[blocks.length - 1].b = 1e6;
    for (x = 0; x < this.nx; x++) {
      var f = this.fresh[x], c = this.cols[x];
      blocks.forEach(function (b) {
        if (!(b.a - x < 5 * s && x - b.b < 5 * s) || b.hi <= b.lo) return;
        var w = (erf((b.b + 0.5 - x) / s) - erf((b.a - 0.5 - x) / s)) / 2;
        for (z = b.lo; z < b.hi; z++) if (c[z] === SI) f[z] += w * b.deep[z];
      });
      for (z = 0; z < this.z0; z++) if (c[z] !== SI) f[z] = 0;
    }
  };
  function mirror(v, r) { var n = v.length, out = new Float64Array(n + 2 * r); for (var i = -r; i < n + r; i++) { var j = ((i % (2 * n)) + 2 * n) % (2 * n); out[i + r] = v[j < n ? j : 2 * n - 1 - j]; } return out; }
  function blur(v, s) {
    var n = v.length, r, i, j, out, ext;
    if (s < 2.5) {
      r = Math.floor(4 * s) + 1; var w = [], total = 0;
      for (i = -r; i <= r; i++) { w.push(Math.exp(-i * i / 2 / s / s)); total += w[w.length - 1]; }
      ext = mirror(v, r); out = new Float64Array(n);
      for (i = 0; i < n; i++) { var a = 0; for (j = 0; j < w.length; j++) a += w[j] / total * ext[i + j]; out[i] = a; }
      return out;
    }
    r = round((Math.sqrt(4 * s * s + 1) - 1) / 2);
    for (j = 0; j < 3; j++) {
      ext = mirror(v, r); var acc = new Float64Array(ext.length + 1); out = new Float64Array(n);
      for (i = 0; i < ext.length; i++) acc[i + 1] = acc[i] + ext[i];
      for (i = 0; i < n; i++) out[i] = (acc[i + 2 * r + 1] - acc[i]) / (2 * r + 1);
      v = out;
    }
    return v;
  }
  P.spread = function (f, s) {                                         // 先竖着、再横着散开；每一段连着的硅单独算
    var nx = this.nx, z0 = this.z0, cols = this.cols, x, z, a;
    for (x = 0; x < nx; x++) for (z = 0; z < z0; z++) if (cols[x][z] === SI) { a = z; while (z < z0 && cols[x][z] === SI) z++; f[x].set(blur(f[x].slice(a, z), s), a); }
    for (z = 0; z < z0; z++) for (x = 0; x < nx; x++) if (cols[x][z] === SI) {
      a = x; while (x < nx && cols[x][z] === SI) x++;
      var row = new Float64Array(x - a), i; for (i = a; i < x; i++) row[i - a] = f[i][z];
      row = blur(row, s); for (i = a; i < x; i++) f[i][z] = row[i - a];
    }
    for (x = 0; x < nx; x++) for (z = 0; z < z0; z++) if (cols[x][z] !== SI) f[x][z] = 0;
  };
  P.anneal = function (celsius, seconds) {
    if (celsius > 660) this.cols.forEach(function (c) { for (var i = 0; i < c.length; i++) if (c[i] === 8) c[i] = AIR; });      // 铝化掉了
    var x, z, s = 1e7 * Math.sqrt(2 * 0.76 * Math.exp(-3.46 / (8.617e-5 * (celsius + 273.15))) * seconds) / D;
    if (celsius >= 900) for (x = 0; x < this.nx; x++) { for (z = 0; z < this.z0; z++) this.doped[x][z] += this.fresh[x][z]; this.fresh[x].fill(0); }
    if (s < 0.2) return;
    if (celsius < 900) this.spread(this.fresh, s);
    this.spread(this.doped, s);
  };

  // ───────── 配方 ─────────
  function parse(text) {
    var steps = [];
    text.split('\n').forEach(function (line) {
      var w = line.split('#')[0].trim().split(/\s+/);
      if (!w[0]) return;
      if (w[0] === '==') steps.push({ id: w[1], title: w.slice(2).join(' '), acts: [] }); else if (steps.length) steps[steps.length - 1].acts.push(w);
    });
    return steps;
  }
  function at(steps, id) { for (var i = 0; i < steps.length; i++) if (steps[i].id === id) return i; throw new Error('没有工序 ' + id); }
  function edit(steps, text) {                                         // 写法和 recipe.py 的 --edit 一样
    text.split(';').forEach(function (t) {
      var w = t.trim().split(/\s+/);
      if (w[0] === 'drop') w[1].split(',').forEach(function (id) { steps.splice(at(steps, id), 1); });
      else if (w[0] === 'move') { var moved = w[1].split(',').map(function (id) { return steps.splice(at(steps, id), 1)[0]; }); steps.splice.apply(steps, [w[2] === 'end' ? steps.length : at(steps, w[2]), 0].concat(moved)); }
      else if (w[0] === 'set') steps[at(steps, w[1])].acts[+w[2] - 1] = w.slice(3);
    });
    return steps;
  }
  function walk(path) {
    var out = [];
    for (var i = 0; i + 1 < path.length; i++) {
      var a = path[i], b = path[i + 1], n = round((Math.abs(b[0] - a[0]) + Math.abs(b[1] - a[1])) / 0.005);
      for (var j = 0; j < n; j++) out.push([a[0] + (b[0] - a[0]) * (j + 0.5) / n, a[1] + (b[1] - a[1]) * (j + 0.5) / n]);
    }
    return out;
  }
  function inside(p, x, y) {
    var hit = false;
    for (var i = 0; i < p.length; i++) { var a = p[i], b = p[(i + 1) % p.length]; if ((a[1] > y) !== (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]) hit = !hit; }
    return hit;
  }
  function cut(polys, pts, dx, dy) { return pts.map(function (q) { return polys.some(function (p) { return inside(p, q[0] - dx, q[1] - dy); }); }); }
  function act(w, a, data, pts) {
    var op = a[0], rates = {};
    if (op === 'grow') w.grow(+a[2]);
    else if (op === 'deposit') w.deposit(MAT[a[1]], +a[2]);
    else if (op === 'resist') {
      var i = a.indexOf('shift'), dx = i < 0 ? 0 : +a[i + 1] / 1000, dy = i < 0 ? 0 : +a[i + 2] / 1000, b = i < 0 ? a : a.slice(0, i), keep = a[1] === 'keep';
      w.resist(cut(data.polys[a[2]], pts, dx, dy).map(function (v) { return v === keep; }), b.length > 3 ? +b[3] : 300);
    } else if (op === 'etch') { a.slice(2).forEach(function (t) { var q = t.split('/'); rates[MAT[q[0]]] = q[1] ? 1 / +q[1] : 1; }); w.etch(+a[1], rates); }
    else if (op === 'wet') w.wet(+a[1], a.slice(2).map(function (t) { return MAT[t]; }));
    else if (op === 'implant') w.implant(a[1], +a[2], +a[3], data.ranges);
    else if (op === 'anneal') w.anneal(+a[1], +a[2]);
    else if (op === 'polish') { if (a[1] === 'to') w.polishTo(+a[2]); else w.polishStop(MAT[a[2]]); }
    else if (op === 'strip') w.strip();
  }
  function make(data, steps, shot) {
    var pts = walk(data.path), w = new Wafer(pts.length, 1450, 1750);
    steps.forEach(function (s) { s.acts.forEach(function (a) { act(w, a, data, pts); }); if (shot) shot(w, s); });
    return w;
  }

  // ───────── 通电 ─────────
  function spans(flags) { var out = []; flags.forEach(function (v, x) { if (!v) return; var l = out[out.length - 1]; if (l && l[1] === x - 1) l[1] = x; else out.push([x, x]); }); return out; }
  function places(data) {
    var pts = walk(data.path), g = spans(cut(data.polys.P1M, pts, 0, 0)), f = spans(cut(data.polys.FOM, pts, 0, 0)), n = pts.length;
    return { gn: g[0], gp: g[g.length - 1], an: f[0], ap: f[f.length - 1], gnd: 3, vdd: n - 4, y: Math.floor((f[0][1] + f[f.length - 1][0]) / 2) };
  }
  function Nets(w) {
    var self = this, all = [], first = [], x, i, j, z; this.w = w; this.runs = all; this.first = first;
    for (x = 0; x < w.nx; x++) {
      first.push(all.length); var c = w.cols[x], d = w.doped[x], kind = 0, a = 0;
      for (z = 0; z <= w.nz; z++) { var q = z === w.nz ? 0 : c[z] === SI && z < w.z0 ? (d[z] > 0 ? 2 : 3) : METAL[c[z]] ? 1 : 0; if (q !== kind) { if (kind) all.push([x, a, z, kind]); kind = q; a = z; } }
    }
    first.push(all.length); this.up = all.map(function (_, n) { return n; });
    function dense(cx, lo, hi) { for (var t = lo; t < hi; t++) if (Math.abs(w.doped[cx][t]) >= 1e19) return true; return false; }
    for (x = 0; x < w.nx; x++) for (i = first[x]; i < first[x + 1]; i++) {
      var r = all[i], n = all[i + 1];
      if (i + 1 < first[x + 1] && r[2] === n[1] && (r[3] === 1 || n[3] === 1) && dense(x, n[3] === 1 ? r[2] - 1 : n[1], n[3] === 1 ? r[2] : n[1] + 1)) self.join(i, i + 1);
      if (x + 1 < w.nx) for (j = first[x + 1]; j < first[x + 2]; j++) {
        var s = all[j], lo = Math.max(r[1], s[1]), hi = Math.min(r[2], s[2]);
        if (lo < hi && (r[3] === s[3] || ((r[3] === 1 || s[3] === 1) && dense(r[3] !== 1 ? x : x + 1, lo, hi)))) self.join(i, j);
      }
    }
  }
  Nets.prototype = {
    find: function (i) { while (this.up[i] !== i) i = this.up[i] = this.up[this.up[i]]; return i; },
    join: function (i, j) { this.up[this.find(i)] = this.find(j); },
    at: function (x, z) { for (var i = this.first[x]; i < this.first[x + 1]; i++) if (this.runs[i][1] <= z && z < this.runs[i][2]) return i; return -1; },
    highest: function (x, metal) { for (var i = this.first[x + 1] - 1; i >= this.first[x]; i--) if ((this.runs[i][3] === 1) === metal) return i; return -1; },
    tied: function (i, j) { return i >= 0 && j >= 0 && this.find(i) === this.find(j); }
  };
  function channel(w, g, sign) {
    var best = g[1] - g[0] + 1;
    for (var z = w.z0 - 12; z < w.z0; z++) { var any = false, n = 0; for (var x = g[0]; x <= g[1]; x++) if (w.cols[x][z] === SI) { any = true; if (w.doped[x][z] * sign > 0) n++; } if (any) best = Math.min(best, n); }
    return best;
  }
  function truth(w, data) {
    var at = places(data), out = [], why = [];
    [0, 1].forEach(function (a) {
      var n = new Nets(w), gnd = n.highest(at.gnd, true), vdd = n.highest(at.vdd, true), y = n.highest(at.y, true), stuck = {};
      function metal(i) { var c = i < 0 ? 0 : w.cols[n.runs[i][0]][n.runs[i][2] - 1]; return c === 8 || c === 9; }      // 电从第 1 层金属进来
      var dark = [['地线', gnd], ['电源线', vdd]].filter(function (q) { return !metal(q[1]); }).map(function (q) { return q[0]; });
      if (!metal(gnd)) gnd = -1;
      if (!metal(vdd)) vdd = -1;
      var ends = [['地', gnd], ['电源', vdd], ['输出', y]];
      var gates = [['N 管', at.gn], ['P 管', at.gp]].map(function (g) { return { name: g[0], g: g[1], i: n.at(Math.floor((g[1][0] + g[1][1]) / 2), w.z0 + 20) }; });
      function poly(i) { return i >= 0 && w.cols[n.runs[i][0]][w.z0 + 20] === POLY; }
      gates.forEach(function (g) { ends.forEach(function (e) { if (n.tied(g.i, e[1])) stuck[e[0]] = 1; }); });
      var fight = stuck['输出'] || stuck[a ? '地' : '电源'];
      if (!a) {
        if (dark.length) why.push(dark.join('和') + '没有第 1 层金属，电接不进来');
        gates.forEach(function (g) { if (!poly(g.i)) why.push(g.name + '没有栅极'); });
        gates.forEach(function (g) { ends.forEach(function (e) { if (n.tied(g.i, e[1])) why.push(g.name + '的栅极和' + e[0] + '碰在一起'); }); });
        if (n.tied(gnd, vdd)) why.push('电源和地在加电之前就连着');
        [['N 管', at.an, 2], ['P 管', at.ap, 3]].forEach(function (q) {
          var hit = [[q[1][0] + 2, q[1][0] - 12], [q[1][1] - 2, q[1][1] + 12]].some(function (p) { var i = n.highest(p[0], false), j = n.highest(p[1], false); return i >= 0 && j >= 0 && n.runs[i][3] === q[2] && n.runs[j][3] === q[2] && n.tied(i, j); });
          if (hit) why.push(q[0] + '的源漏漫出了有源区，会和隔壁的管子连成一片');
        });
      }
      var body = n.at(0, 0), well = n.at(Math.floor((at.gp[0] + at.gp[1]) / 2), w.z0 - 100);
      if (gnd >= 0 && n.runs[body][3] === 3) n.join(gnd, body);
      if (vdd >= 0 && well >= 0 && n.runs[well][3] === 2) n.join(vdd, well);
      gates.forEach(function (g) {
        if (!poly(g.i)) return;
        var face = n.runs[n.highest(Math.floor((g.g[0] + g.g[1]) / 2), false)][2], near = -1;
        for (var x = Math.max(g.g[0] - 1, 0); x < Math.min(g.g[1] + 2, w.nx); x++) { var j = n.highest(x, false); if (j >= 0 && n.runs[j][3] === (a ? 2 : 3) && n.runs[j][2] >= face - 3) { if (near < 0) near = j; else n.join(near, j); } }
      });
      var hi = n.tied(vdd, y), lo = n.tied(gnd, y);
      out.push(fight ? 'x' : hi ? (lo ? 'x' : '1') : lo ? '0' : 'z');
    });
    if (!channel(w, at.gn, -1)) why.push('N 管的栅极下面没有 P 型的沟道，源极和漏极一直连着，关不断');
    if (!channel(w, at.gp, 1)) why.push('P 管的栅极下面没有 N 型的沟道，源极和漏极一直连着，关不断');
    return { y: out, why: why, channel: channel(w, at.gn, -1) * D };
  }
  function shade(v) { var q = Math.floor(Math.min(Math.max((Math.log10(Math.abs(v) + 1) - 14) / 6, 0), 0.9999) * 24); return 16 + (v > 0 ? q : 24 + q); }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.fab_process = function (el) {
    var h = LAB.h, src = document.getElementById('fab-data');
    if (!src) { el.appendChild(h('p', { class: 'hint' }, ['缺少数据。'])); return; }
    var data = JSON.parse(src.textContent), base = parse(data.recipe), LOW = -900, HIGH = 1450, z0 = k(1450), rows = k(HIGH - LOW);
    var PRESET = [['照配方', ''], ['源漏先做', 'move tip,sd poly'], ['不做侧墙', 'drop spacer'], ['不做隔离', 'drop trench,fill,clean'], ['烤半小时', 'set anneal 1 anneal 1050 1800'], ['孔没刻到底', 'set contact 2 etch 500 PSG SiO2']];
    var order, off, tweak, shift, sel, cache = {}, keys = [], timer = 0, playing = 0;
    var cv = h('canvas', { width: 904, height: rows, role: 'img' }), tip = h('div', { class: 'wnote' }), presets = h('div', { class: 'seg', role: 'group', 'aria-label': '几种现成的做法' }), chips = h('div', {}), tools = h('div', { class: 'wrow' });
    var state = h('div', { class: 'wrow' }), why = h('div', { class: 'wnote' }), legend = h('div', {});
    cv.style.cssText = 'width:100%;height:auto;display:block;border:1px solid var(--line);border-radius:8px;background:var(--paper2);image-rendering:auto;cursor:crosshair';
    presets.style.cssText = 'flex-wrap:wrap'; chips.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 4px';
    legend.style.cssText = 'display:flex;flex-wrap:wrap;gap:4px 14px;margin:8px 0 0;font:12.5px var(--font);color:var(--ink2)';
    PRESET.forEach(function (p) { presets.appendChild(h('button', { type: 'button', style: 'font-family:var(--font)', onclick: function () { load(p[1]); draw(); } }, [p[0]])); });
    [['P 型硅', 40 + 13], ['N 型硅', 16 + 14], ['N 型源漏', 16 + 23], ['P 型源漏', 40 + 23], ['氧化硅', 2], ['氮化硅', 3], ['多晶硅', 4], ['磷硅玻璃', 5], ['钨', 6], ['氮化钛', 7], ['铝', 8]].forEach(function (m) {
      legend.appendChild(h('span', { style: 'display:inline-flex;align-items:center;gap:5px' }, [h('i', { style: 'width:13px;height:13px;border-radius:3px;border:1px solid var(--line);background:rgb(' + data.palette[m[1]].join(',') + ')' }), m[0]]));
    });
    var slideText = h('b', {}), slide = h('input', { type: 'range', min: -80, max: 80, step: 10, value: 0, 'aria-label': '接触孔的掩膜放歪多少纳米', oninput: function () { stop(); shift = +slide.value; slideText.textContent = shift + ' nm'; timer = setTimeout(draw, 120); } });
    function load(text) {
      var s = edit(parse(data.recipe), text.indexOf('move') === 0 ? text : ''), gone = /^drop (\S+)/.exec(text);
      order = s.map(function (q) { return q.id; }); off = {}; tweak = text.indexOf('set') === 0 ? text : ''; shift = 0; sel = order.length - 1;
      if (gone) gone[1].split(',').forEach(function (id) { off[id] = 1; });
    }
    function steps() {
      var all = parse(data.recipe); if (tweak) edit(all, tweak);
      if (shift) all[at(all, 'contact')].acts[0] = ['resist', 'open', 'LICM1', '300', 'shift', String(shift), '0'];
      return order.filter(function (id) { return !off[id]; }).map(function (id) { return all[at(all, id)]; });
    }
    function run() {
      var key = order.join() + '|' + Object.keys(off).filter(function (q) { return off[q]; }).sort().join() + '|' + tweak + '|' + shift;
      if (cache[key]) return cache[key];
      var frames = {}, w = make(data, steps(), function (w, s) {
        var f = new Uint8Array(w.nx * rows), a = z0 + k(LOW);
        for (var x = 0; x < w.nx; x++) for (var z = 0; z < rows; z++) { var zz = a + z, m = w.cols[x][zz]; f[(rows - 1 - z) * w.nx + x] = m === SI && zz < z0 ? shade(w.doped[x][zz] + w.fresh[x][zz]) : m; }
        frames[s.id] = f;
      });
      keys.push(key); if (keys.length > 8) delete cache[keys.shift()];
      return (cache[key] = { frames: frames, test: truth(w, data) });
    }
    function shown() { for (var i = sel; i >= 0; i--) if (!off[order[i]]) return order[i]; return null; }
    function paint(res) {
      var g = cv.getContext && cv.getContext('2d'), id = shown(), f = id && res.frames[id]; if (!g) return;
      var img = g.createImageData(904, rows);
      for (var i = 0; f && i < f.length; i++) if (f[i]) { var c = data.palette[f[i]]; img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2]; img.data[4 * i + 3] = 255; }
      g.putImageData(img, 0, 0);
      cv.setAttribute('aria-label', '做完“' + (id ? base[at(base, id)].title : '什么也没做') + '”以后的剖面');
    }
    function btn(text, fn, dis) { var b = h('button', { type: 'button', class: 'b', onclick: fn }, [text]); if (dis) b.disabled = true; return b; }
    function draw() {
      var res = run(), id = order[sel], t = res.test, ok = t.y[0] === '1' && t.y[1] === '0' && !t.why.length, late = !off.anneal && !off.contact && order.indexOf('anneal') > order.indexOf('contact');
      var held = chips.contains(document.activeElement);
      chips.textContent = '';
      order.forEach(function (q, i) {
        var b = h('button', { type: 'button', class: 'b' + (i === sel ? ' primary' : ''), 'aria-pressed': i === sel, onclick: function () { stop(); sel = i; draw(); } }, [(i + 1) + ' ' + base[at(base, q)].title]);
        b.style.cssText = 'font-size:12.5px;padding:3px 9px' + (off[q] ? ';text-decoration:line-through;opacity:.5' : ''); chips.appendChild(b);
      });
      if (held) chips.children[sel].focus({ preventScroll: true });
      tools.textContent = '';
      tools.appendChild(btn(playing ? '停' : '从头放一遍', function () { if (playing) { stop(); draw(); } else { sel = 0; playing = 1; tick(); } }));
      tools.appendChild(btn(off[id] ? '把这一步放回来' : '去掉这一步', function () { stop(); off[id] = off[id] ? 0 : 1; draw(); }));
      tools.appendChild(btn('提前', function () { stop(); order.splice(sel - 1, 0, order.splice(sel, 1)[0]); sel--; draw(); }, sel === 0));
      tools.appendChild(btn('推后', function () { stop(); order.splice(sel + 1, 0, order.splice(sel, 1)[0]); sel++; draw(); }, sel === order.length - 1));
      slide.value = shift; slideText.textContent = shift + ' nm';
      function chip(v) { return h('span', { class: 'vchip v' + v }, [v]); }
      state.textContent = '';
      [h('span', {}, ['全部做完以后通电：A = 0 时 Y =']), chip(t.y[0]), h('span', {}, ['A = 1 时 Y =']), chip(t.y[1]), h('span', {}, ['N 管的沟道长 ' + t.channel + ' nm（公开的数是 126）'])].forEach(function (e) { state.appendChild(e); });
      why.textContent = ok ? (Math.abs(t.channel - 126) > 16 ? '逻辑是对的，可是沟道长度不对，这种管子漏电大。光通电查不出来。' : late ? '能用，是因为模拟器只知道铝怕热。真的工厂里，孔里填了钨就不能再烤到 1000 °C。' : '是一个能用的反相器。') : (t.why.length ? t.why.join('；') + '。' : '有一段没有接通。') + (t.y.indexOf('x') >= 0 ? ' x 是电源和地短路，' : '') + (t.y.indexOf('z') >= 0 ? ' z 是输出哪边也没连着。' : t.y.indexOf('x') >= 0 ? '两边一起拉。' : '');
      var on = off, now = PRESET.map(function (p) { var o = edit(parse(data.recipe), p[1].indexOf('move') === 0 ? p[1] : '').map(function (q) { return q.id; }).join(), g = (/^drop (\S+)/.exec(p[1]) || ['', ''])[1], d = order.filter(function (q) { return on[q]; }).sort().join(); return !shift && o === order.join() && g.split(',').sort().join() === d && tweak === (p[1].indexOf('set') === 0 ? p[1] : ''); });
      [].forEach.call(presets.children, function (b, i) { b.className = now[i] ? 'on' : ''; b.setAttribute('aria-pressed', now[i]); });
      paint(res);
    }
    function stop() { playing = 0; clearTimeout(timer); }
    function tick() { draw(); if (sel < order.length - 1) timer = setTimeout(function () { if (playing) { sel++; tick(); } }, 900); else { playing = 0; draw(); } }
    cv.addEventListener('mousemove', function (e) {
      var b = cv.getBoundingClientRect(), x = Math.floor((e.clientX - b.left) / b.width * 904), y = Math.floor((e.clientY - b.top) / b.height * rows), f = run().frames[shown()], v = f && f[y * 904 + x];
      if (v === undefined) return;
      var nm = (rows - y) * D + LOW, what = v >= 16 ? (v < 40 ? 'N 型硅' : 'P 型硅') + '，每立方厘米约 10 的 ' + (14 + ((v - 16) % 24 + 0.5) / 4).toFixed(1) + ' 次方个杂质' : NAME[v];
      tip.textContent = '指着的地方：' + what + '，' + (nm >= 0 ? '硅面以上 ' + nm : '硅面以下 ' + -nm) + ' nm';
    });
    tip.textContent = '把鼠标移到图上，看那里是什么。';
    [h('div', { class: 'wrow' }, [presets]), cv, legend, tip, chips, h('div', { class: 'wrow' }, [tools, h('label', {}, ['接触孔的掩膜放歪', slide, slideText])]), state, why].forEach(function (e) { el.appendChild(e); });
    load(''); draw();
  };
  window.LAB_WIDGETS.fab_process.model = { parse: parse, edit: edit, make: make, truth: truth, shade: shade, erf: erf };
})();
