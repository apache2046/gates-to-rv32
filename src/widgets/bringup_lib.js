// 测试台的算法：解直流电路，把板子上的器件换成元件，一只万用表，一台限流的电源。
// 和 pcb/bringup 里的 circuit.py、bench.py 一行对一行；数全部来自页面里的数据（webdata.py），用 widget_check.py 在 node 里和 Python 比过。
window.BRINGUP = (function () {
  'use strict';
  var M = null;                                                       // 芯片、二极管、万用表的数
  // ───────── 元件：两头差 v 伏，流过多少安，斜率多大 ─────────
  function Ohm(a, b, ohms) { this.a = a; this.b = b; this.g = 1 / ohms; }
  Ohm.prototype.flow = function (v) { return [this.g * v, this.g]; };
  function Diode(a, b, kind) { var d = M.diodes[kind]; this.a = a; this.b = b; this.isat = d[0]; this.nvt = d[1] * M.vt; this.r = d[2]; this.kind = kind; }
  Diode.prototype.flow = function (v) {
    var nvt = this.nvt, isat = this.isat, i, k, step;
    if (v <= 0) return [isat * (Math.exp(Math.max(v / nvt, -60)) - 1), isat / nvt];
    i = Math.min(v / this.r, isat * Math.exp(Math.min(v / nvt, 80)));
    for (k = 0; k < 60; k++) {
      step = (v - nvt * Math.log(i / isat + 1) - i * this.r) / (nvt / (i + isat) + this.r);
      i = Math.max(i + step, i / 10);
      if (Math.abs(step) <= 1e-13 + 1e-10 * i) break;
    }
    return [i, 1 / (nvt / (i + isat) + this.r)];
  };
  function Supply(a, b, volts, limit, r) { this.a = a; this.b = b; this.volts = volts; this.limit = limit || 1e9; this.g = 1 / (r || 0.02); }
  Supply.prototype.flow = function (v) { var i = (this.volts - v) * this.g; return i > this.limit ? [-this.limit, 0] : [-i, this.g]; };
  function Load(a, b, amps, v0, v1) { this.a = a; this.b = b; this.v0 = v0; this.g = amps / (v1 - v0); }
  Load.prototype.flow = function (v) { return v > this.v0 ? [this.g * (v - this.v0), this.g] : [0, 0]; };
  function Law(law, nodes) { this.law = law; this.nodes = nodes; this.a = nodes[0]; this.b = nodes[1]; }
  function add(row, k, g) { row.set(k, (row.get(k) || 0) + g); }
  Law.prototype.stamp = function (v, out, rows) {
    var at = this.nodes.map(function (k) { return v[k]; }), a = this.a, b = this.b, i = this.law(at), j, was, g;
    out[a] += i; out[b] -= i;
    for (j = 0; j < at.length; j++) {
      was = at[j]; at[j] = was + 1e-8; g = (this.law(at) - i) / 1e-8; at[j] = was;
      if (g) { add(rows[a], this.nodes[j], g); add(rows[b], this.nodes[j], -g); }
    }
  };
  function ramp(v, lo, hi) { var x = Math.min(Math.max((v - lo) / (hi - lo), 0), 1); return x * x * (3 - 2 * x); }
  function above(x) { return (x + Math.sqrt(x * x + 1e-8)) / 2; }
  function fet(d, s, g, k, vth, ohms) {
    if (d < s) return -fet(s, d, g, k, vth, ohms);
    var up = Math.max(g - s - vth, 0), v = d - s, i = v < up ? k * (up * v - v * v / 2) : k * up * up / 2;
    return v > 0 ? i / (1 + i * ohms / v) : 0;
  }
  var LAWS = {
    regulator: function (volts, limit, drop) { return function (n) { return above(Math.min((volts - n[1] + n[2]) * 20, (n[0] - n[1]) / drop, limit)) * ramp(Math.min(n[0], n[3]) - n[2], 1.2, 1.4); }; },
    'switch': function (ohms) { return function (n) { return (n[0] - n[1]) / ohms * ramp(n[2] - n[3], 0.35, 1.0); }; },
    fet: function (k, vth, ohms) { return function (n) { return fet(n[0], n[1], n[2], k, vth, ohms); }; },
    push: function (ohms, low) { return function (n) { return (n[0] - n[1]) / ohms * ramp(n[0] - n[2], low, low + 0.5); }; },
    pull: function (ohms, low) { return function (n) { return (n[0] - n[1]) / ohms * ramp(n[2] - n[1], low, low + 0.5); }; },
    middle: function (ohms, low) { return function (n) { return ((n[0] + n[2]) / 2 - n[1]) / ohms * ramp(n[0] - n[2], low, low + 0.5); }; }
  };
  // ───────── 解方程 ─────────
  function plan(rows) {
    var near = rows.map(function (r, i) { var s = new Set(r.keys()); s.delete(i); return s; }), n = rows.length, gone = new Uint8Array(n), order = [], i, k, t;
    near.forEach(function (s, x) { s.forEach(function (j) { near[j].add(x); }); });
    for (t = 0; t < n; t++) {
      k = -1;
      for (i = 0; i < n; i++) if (!gone[i] && (k < 0 || near[i].size < near[k].size)) k = i;
      gone[k] = 1; order.push(k);
      near[k].forEach(function (x) { near[k].forEach(function (y) { near[x].add(y); }); near[x].delete(x); near[x].delete(k); });
    }
    return order;
  }
  function eliminate(rows, rhs, order) {
    var n = rows.length, cols = rows.map(function () { return new Set(); }), x = new Float64Array(n), t, k;
    rows.forEach(function (r, i) { r.forEach(function (_, j) { cols[j].add(i); }); });
    order.forEach(function (k) {
      var rk = rows[k], p = rk.get(k), rest = [];
      rk.forEach(function (g, j) { if (j !== k) { rest.push([j, g]); cols[j].delete(k); } });
      cols[k].forEach(function (i) {
        if (i === k) return;
        var ri = rows[i], f = ri.get(k) / p, q, j;
        ri.delete(k); rhs[i] -= f * rhs[k];
        for (q = 0; q < rest.length; q++) { j = rest[q][0]; if (ri.has(j)) ri.set(j, ri.get(j) - f * rest[q][1]); else { ri.set(j, -f * rest[q][1]); cols[j].add(i); } }
      });
    });
    for (t = n - 1; t >= 0; t--) { k = order[t]; var s = rhs[k]; rows[k].forEach(function (g, j) { if (j !== k) s -= g * x[j]; }); x[k] = s / rows[k].get(k); }
    return x;
  }
  function balance(n, parts, v, leak) {
    var out = new Float64Array(n), rows = [], i, k, e, q;
    for (i = 0; i < n; i++) { out[i] = leak * v[i]; rows.push(new Map([[i, leak]])); }
    for (k = 0; k < parts.length; k++) {
      e = parts[k];
      if (e instanceof Law) { e.stamp(v, out, rows); continue; }
      if (e.a === e.b) continue;
      q = e.flow(v[e.a] - v[e.b]);
      out[e.a] += q[0]; out[e.b] -= q[0];
      add(rows[e.a], e.a, q[1]); add(rows[e.b], e.b, q[1]); add(rows[e.a], e.b, -q[1]); add(rows[e.b], e.a, -q[1]);
    }
    out[0] = v[0]; rows[0] = new Map([[0, 1]]);
    return [out, rows];
  }
  function biggest(a) { var m = 0, i; for (i = 0; i < a.length; i++) m = Math.max(m, Math.abs(a[i])); return m; }
  function dot(a, b) { var s = 0, i; for (i = 0; i < a.length; i++) s += a[i] * b[i]; return s; }
  function solve(n, parts, start, leak, order) {
    var v = start ? Array.prototype.slice.call(start) : new Array(n).fill(0), q = balance(n, parts, v, leak), out = q[0], rows = q[1], turn, t, ok;
    order = order || plan(rows);
    for (turn = 0; turn < 150; turn++) {
      var size = biggest(out);
      if (size < 1e-10) return v;
      var move = eliminate(rows, out.map(function (x) { return -x; }), order), most = biggest(move), down = dot(out, move);
      if (most < 1e-11) return v;
      var share = Math.min(1, 4 / most), trial, now;
      for (t = 0, ok = false; t < 12; t++) {
        trial = v.map(function (a, i) { return a + share * move[i]; });
        now = balance(n, parts, trial, leak);
        var slope = dot(now[0], move);
        if ((down < 0 && slope <= -0.5 * down) || biggest(now[0]) < size * (1 - 0.1 * share)) { ok = true; break; }
        share *= down < 0 ? Math.min(Math.max(down / (down - slope), 0.1), 0.6) : 0.1;
      }
      if (!ok) break;
      v = trial; out = now[0]; rows = now[1];
    }
    throw new Error('没有收敛');
  }
  // ───────── 板子 ─────────
  function Board(d) {
    var self = this;
    this.name = d.name; this.size = d.size; this.nets = d.nets; this.parts = {}; this.order = []; this.data = d;
    d.parts.forEach(function (p) { self.parts[p[0]] = { ref: p[0], value: p[1], kind: p[2], size: p[3], pins: p[4] }; self.order.push(p[0]); });
  }
  Board.prototype.net = function (pin) { var q = pin.split('.'); return (this.parts[q[0]] && this.parts[q[0]].pins[q[1]]) || ''; };
  function supposed(net) { var m = /^\+(\d+)V(\d*)/.exec(net); return m ? parseFloat(m[1] + '.' + (m[2] || '0')) : 0; }
  function rank(a, b) {
    var x = [a !== 'GND', !supposed(a), supposed(a), a], y = [b !== 'GND', !supposed(b), supposed(b), b], k;
    for (k = 0; k < 4; k++) if (x[k] !== y[k]) return x[k] < y[k] ? -1 : 1;
    return 0;
  }
  function guess(board) {
    var v = {}, t;
    Object.keys(board.nets).forEach(function (n) { v[n] = supposed(n); });
    board.order.forEach(function (r) { var p = board.parts[r], w = M.power[p.value]; if (w && w[0] === 'regulator') v[p.pins[w[2][1]]] = w[1][0]; });
    for (t = 0; t < 2; t++) board.order.forEach(function (r) {
      var p = board.parts[r];
      if (p.kind !== 'R' && p.kind !== 'F' && p.kind !== 'FB') return;
      var e = Object.keys(p.pins).map(function (n) { return p.pins[n]; });
      if (e.indexOf('GND') < 0) v[e[0]] = v[e[1]] = Math.max(v[e[0]], v[e[1]]);
    });
    return v;
  }
  function Bench(board, fault, o) {
    var f = fault || {}, self = this, turn = f.turn || {}, loose = {}, spot = {}, boss = {}, touched = [], feed, plus, minus;
    o = o || {};
    this.board = board; this.fault = f; this.usb = !!o.usb; this.flash = !!o.flash;
    feed = M.feed[board.name + (this.usb ? ' usb' : '')]; plus = feed[0]; minus = feed[1]; this.volts = feed[2]; this.limit = o.limit || feed[3];
    this.parts = {}; this.list = [];
    board.order.forEach(function (r) { if ((f.gone || []).indexOf(r) < 0) { self.parts[r] = board.parts[r]; self.list.push(r); } });
    this.dead = {}; (f.dead || []).forEach(function (r) { self.dead[r] = 1; });
    (f.open || []).forEach(function (q) { loose[q] = 1; });
    (f['short'] || []).forEach(function (p) { p.forEach(function (q) { touched.push(q.split('.')); }); });
    this.list.forEach(function (r) {
      var p = self.parts[r], names = {}, t = turn[r] || {};
      Object.keys(p.pins).concat(Object.keys(t)).concat(touched.filter(function (q) { return q[0] === r; }).map(function (q) { return q[1]; })).forEach(function (n) { names[n] = 1; });
      Object.keys(names).forEach(function (n) { var net = p.pins[t[n] || n] || '', q = r + '.' + n; spot[q] = loose[q] || !net ? q : net; });
    });
    function root(x) { while (boss[x]) x = boss[x]; return x; }
    (f['short'] || []).forEach(function (p) { var e = p.map(function (q) { return root(board.net(q) || q); }).sort(rank); if (e[0] !== e[1]) boss[e[1]] = e[0]; });
    this.at = {}; Object.keys(spot).forEach(function (p) { self.at[p] = root(spot[p]); });
    this.pad = {}; Object.keys(board.nets).forEach(function (n) { self.pad[n] = root(n); });
    this.index = {}; this.count_nodes = 0; this.add(this.at[minus[0]] || minus[0]);
    this.fixed = []; this.order = null; this.v = null; this.wiring(); this.feed = [];
    [plus, minus].forEach(function (legs) {
      var nodes = legs.map(function (q) { return self.add(self.at[q] || q); });
      self.feed.push(nodes[0]);
      nodes.slice(1).forEach(function (k) { if (k !== nodes[0]) self.fixed.push(['电源', new Ohm(k, nodes[0], 0.01)]); });
    });
    Object.keys(this.pad).forEach(function (n) { self.add(self.pad[n]); });
    Object.keys(this.at).forEach(function (p) { self.add(self.at[p]); });
    this.pressed = {}; this.count = 0; this.clock = {}; this.powered = false; this.blocks = [];
    this.list.forEach(function (r) { if (!self.dead[r]) (M.chips[self.parts[r].value] || []).forEach(function (b) { self.blocks.push([r, b]); }); });
    this.level = {}; this.force = {}; this.modes = {}; this.done = false;
  }
  var B = Bench.prototype;
  B.add = function (name) { if (!(name in this.index)) this.index[name] = this.count_nodes++; return this.index[name]; };
  B.leg = function (ref, n) { var q = ref + '.' + n; return this.add(this.at[q] || q); };
  B.node = function (name) {
    if (this.pad[name]) return this.index[this.pad[name]];
    var pad = /p$/.test(name), leg = pad ? name.slice(0, -1) : name, q = leg.split('.'), p = this.board.parts[q[0]];
    if (!pad && this.at[leg]) return this.index[this.at[leg]];
    if (p && p.pins[q[1]]) return this.index[this.pad[p.pins[q[1]]]];
    return undefined;
  };
  B.rail = function (ref, legs) {
    if (legs.length === 1) return this.leg(ref, legs[0]);
    var self = this, inside = ref + '~' + legs[0];
    if (!(inside in this.index)) { this.add(inside); legs.forEach(function (n) { self.fixed.push([ref, new Ohm(self.leg(ref, n), self.index[inside], 0.05)]); }); }
    return this.index[inside];
  };
  B.wiring = function () {
    var self = this, f = this.fault, put = function (r, e) { self.fixed.push([r, e]); };
    this.list.forEach(function (r) {
      var p = self.parts[r], size = f.value && f.value[r] || p.size, w = M.power[p.value];
      if (p.kind === 'R') put(r, new Ohm(self.leg(r, '1'), self.leg(r, '2'), size));
      else if (p.kind === 'F' || p.kind === 'FB') put(r, new Ohm(self.leg(r, '1'), self.leg(r, '2'), p.kind === 'F' ? M.fuse : 0.05));
      else if (p.kind === 'D') (M.lamps[p.value] || [['2', '1', p.value]]).forEach(function (l) { put(r, new Diode(self.leg(r, l[0]), self.leg(r, l[1]), l[2])); });
      (M.chips[p.value] || []).forEach(function (b) {
        var vcc = self.rail(r, b.vcc), gnd = self.rail(r, b.gnd), amps;
        put(r, new Diode(gnd, vcc, 'big'));
        b.both.concat(b.down).forEach(function (n) {
          if (!((r + '.' + n) in self.at)) return;
          put(r, new Diode(gnd, self.leg(r, n), 'si'));
          if (b.both.indexOf(n) >= 0) put(r, new Diode(self.leg(r, n), vcc, 'si'));
        });
        if (self.dead[r]) return;
        b.weak.forEach(function (n) { if ((r + '.' + n) in self.at) put(r, new Ohm(self.leg(r, n), vcc, M.weak)); });
        amps = b.amps + (self.usb ? b.busy : 0);
        if (amps) put(r, new Load(vcc, gnd, amps, b.gate, b.at));
      });
      if (w && !self.dead[r]) put(r, new Law(LAWS[w[0]].apply(null, w[1]), w[2].map(function (n) { return self.leg(r, n); })));
      if (p.value === 'BSS138') put(r, new Diode(self.leg(r, '2'), self.leg(r, '3'), 'body'));
    });
    (f.leak || []).forEach(function (k) { var a = k[0].split('.'), b = k[1].split('.'); put(a[0], new Ohm(self.leg(a[0], a[1]), self.leg(b[0], b[1]), k[2])); });
  };
  B.inside = function (ref, legs) { return legs.length > 1 ? this.index[ref + '~' + legs[0]] : this.leg(ref, legs[0]); };
  B.alive = function (ref, b, v) { var x = v[this.inside(ref, b.vcc)] - v[this.inside(ref, b.gnd)]; return x >= b.low ? x : 0; };
  B.high = function (ref, b, n, v) {
    var g = v[this.inside(ref, b.gnd)], vcc = v[this.inside(ref, b.vcc)], k = ref + '.' + n;
    return this.level[k] = v[this.leg(ref, n)] - g > (this.level[k] ? b.dn : b.up) * (vcc - g);
  };
  B.decide = function (v) {
    var out = {}, self = this, k;
    this.blocks.forEach(function (rb) {
      var ref = rb[0], b = rb[1], volts = self.alive(ref, b, v);
      Object.keys(b.drive).forEach(function (n) {
        var a = b.drive[n], m = '';
        if (!volts || !((ref + '.' + n) in self.at)) return;
        if (a[0] === 'same') m = self.high(ref, b, a[1], v) ? 'up' : 'down';
        else if (a[0] === 'gate') m = self.high(ref, b, a[1], v) ? '' : self.high(ref, b, a[2], v) ? 'up' : 'down';
        else if (a[0] === 'bit') m = self.count >> a[1] & 1 ? 'up' : 'down';
        else if (a[0] === 'carry') m = self.count === 15 && self.high(ref, b, '10', v) ? 'up' : 'down';
        else if (a[0] === 'clock') m = self.high(ref, b, a[1], v) ? 'half' : '';
        else if (a[0] === 'high') m = 'up';
        else m = (/^below/.test(a[1]) ? volts < 2.93 : !self.done) ? 'down' : '';
        out[ref + '.' + n] = m;
      });
    });
    for (k in this.force) out[k] = this.force[k];
    for (k in out) if (!out[k]) delete out[k];
    return out;
  };
  B.outputs = function () {
    var out = [], self = this;
    this.blocks.forEach(function (rb) {
      var ref = rb[0], b = rb[1], g = self.inside(ref, b.gnd), vcc = self.inside(ref, b.vcc), seen = {};
      Object.keys(b.drive).concat(b.both).concat(b.down).forEach(function (n) {
        var m = self.modes[ref + '.' + n], leg;
        if (!m || seen[n]) return;
        seen[n] = 1; leg = self.leg(ref, n);
        out.push([ref, m === 'up' ? new Law(LAWS.push(b.ohms[0], b.low), [vcc, leg, g]) : m === 'down' ? new Law(LAWS.pull(b.ohms[1], b.low), [leg, g, vcc]) : new Law(LAWS.middle(b.ohms[0], b.low), [vcc, leg, g])]);
      });
    });
    return out;
  };
  B.settle = function () {
    var flips = {}, stuck = {}, self = this, now, p, moved;
    this.v = this.v || new Array(this.count_nodes).fill(0);
    now = this.decide(this.v);
    for (;;) {
      this.modes = {}; for (p in now) if (!stuck[p]) this.modes[p] = now[p];
      this.live = this.fixed.concat(this.outputs());
      Object.keys(this.pressed).sort().forEach(function (k) { self.live.push([k, new Ohm(self.leg(k, '1'), self.leg(k, '2'), 0.05)]); });
      this.v = this.supply(this.live.map(function (e) { return e[1]; }), this.v);
      now = this.decide(this.v); moved = {};
      for (p in now) if (!stuck[p] && now[p] !== this.modes[p]) moved[p] = 1;
      for (p in this.modes) if (!stuck[p] && now[p] !== this.modes[p]) moved[p] = 1;
      moved = Object.keys(moved);
      if (!moved.length) return;
      moved.forEach(function (q) { flips[q] = (flips[q] || 0) + 1; if (flips[q] > 6) stuck[q] = 1; });
    }
  };
  B.supply = function (parts, v) {
    var self = this;
    function give(volts, v) {
      var tries = [[v, 1], [null, 1], [null, 20]], t, k, start, source, err;
      for (t = 0; t < 3; t++) {
        try {
          start = tries[t][0];
          for (k = 1; k <= tries[t][1]; k++) { source = new Supply(self.feed[0], self.feed[1], volts * k / tries[t][1]); start = self.solve(parts.concat([source]), start); }
          return [start, -source.flow(start[source.a] - start[source.b])[0]];
        } catch (e) { err = e; }
      }
      throw err;
    }
    var q = give(this.volts, v), was = this.volts, lo = 0, hi = this.volts, low = 0, high, turn, x;
    v = q[0]; this.current = high = q[1];
    for (turn = 0; turn < (high > this.limit * 1.001 ? 60 : 0); turn++) {
      x = lo + (hi - lo) * (turn % 2 === 0 ? (this.limit - low) / (high - low) : 0.5);
      q = give(x, v.map(function (u) { return u * x / was; })); v = q[0]; this.current = q[1]; was = x;
      if (Math.abs(this.current / this.limit - 1) < 1e-3) break;
      if (this.current < this.limit) { lo = x; low = this.current; } else { hi = x; high = this.current; }
    }
    return v;
  };
  B.solve = function (parts, start, leak) {
    if (!this.order) this.order = plan(balance(this.count_nodes, parts, new Array(this.count_nodes).fill(0), 1)[1]);
    return solve(this.count_nodes, parts, start, leak || 1e-7, this.order);
  };
  // ───────── 手 ─────────
  B.on = function () {
    var home = guess(this.board), self = this, k;
    this.powered = true; this.v = new Array(this.count_nodes).fill(0);
    for (k in this.index) this.v[this.index[k]] = k in home ? home[k] : /^[A-Z]+\d+[.~]/.test(k) ? home[this.board.net(k.replace('~', '.'))] || 0 : 0;
    this.settle(); this.clock = {};
    this.list.forEach(function (r) { if (M.counter[self.parts[r].value]) self.clock[r] = self.tick(r); });
    if (this.flash) { this.done = this.boots(); this.settle(); }
    return this;
  };
  B.off = function () { this.powered = false; this.v = null; this.level = {}; this.done = false; return this; };
  B.tick = function (ref) { var val = this.parts[ref].value, b = M.chips[val][0]; return !!this.alive(ref, b, this.v) && this.high(ref, b, M.counter[val].clk, this.v); };
  B.edges = function () {
    var self = this;
    Object.keys(this.clock).forEach(function (ref) {
      var was = self.clock[ref], now = self.clock[ref] = self.tick(ref), b = M.chips[self.parts[ref].value][0], c = M.counter[self.parts[ref].value];
      function see(n) { return self.high(ref, b, n, self.v); }
      if (!now || was || self.dead[ref]) return;
      if (!see(c.clear)) self.count = 0;
      else if (!see(c.load)) self.count = c.data.reduce(function (s, n, k) { return s + (see(n) ? 1 << k : 0); }, 0);
      else if (c.enable.every(see)) self.count = (self.count + 1) % 16;
      self.settle();
    });
  };
  B.press = function (key, down) { if (this.parts[key]) { if (down === false) delete this.pressed[key]; else this.pressed[key] = 1; if (this.powered) { this.settle(); this.edges(); } } return this; };
  // ───────── 表 ─────────
  B.volt = function (red, black) { return this.powered ? this.v[this.node(red)] - this.v[this.node(black || 'GND')] : 0; };
  B.amps = function () { return this.powered ? this.current : 0; };
  B.lit = function (led, which) {
    var l = this.fixed.filter(function (e) { return e[0] === led && e[1] instanceof Diode; })[which || 0], i;
    if (!this.powered || !l) return 0;
    i = l[1].flow(this.v[l[1].a] - this.v[l[1].b])[0];
    return i > 3e-4 ? 2 : i > 2e-5 ? 1 : 0;
  };
  B.probe = function (red, black, volts, limit, start) {
    var a = this.node(red), b = this.node(black), self = this, parts = this.fixed.map(function (e) { return e[1]; }).filter(function (e) { return !(e instanceof Law); }), v;
    Object.keys(this.pressed).forEach(function (k) { parts.push(new Ohm(self.leg(k, '1'), self.leg(k, '2'), 0.05)); });
    parts.push(new Supply(a, b, volts, limit, 1)); v = this.solve(parts, start, 1e-12);
    return [v[a] - v[b], v];
  };
  B.ohm = function (red, black) {
    var v = null, k, q, r;
    for (k = 0; k < M.ranges.length; k++) { q = this.probe(red, black || 'GND', M.open, M.ranges[k][0], v); v = q[1]; r = q[0] / M.ranges[k][0]; if (r < M.ranges[k][1]) return Math.max(r, 0); }
    return null;
  };
  B.diode = function (red, black) { var v = this.probe(red, black || 'GND', 3, 1e-3)[0]; return v < 2.6 ? v : null; };
  // ───────── 会动的信号，和电脑那一头 ─────────
  B.swing = function (pin) {
    var self = this, half = Object.keys(this.modes).filter(function (p) { return self.modes[p] === 'half'; }), out = ['down', 'up'].map(function (m) { self.force = {}; half.forEach(function (p) { self.force[p] = m; }); self.settle(); return self.volt(pin); });
    this.force = {}; this.settle();
    return out;
  };
  B.talk = function (lines, also) {
    var self = this;
    function heard(low) {
      var f = {}, k; for (k in also || {}) f[k] = also[k];
      lines.forEach(function (l) { f[l[0]] = l[0] === low ? 'down' : 'up'; });
      self.force = f; self.settle();
      return lines.map(function (l) {
        var q = l[1].split('.'), rb = self.blocks.filter(function (x) { return x[0] === q[0] && x[1].both.concat(x[1].down).indexOf(q[1]) >= 0; })[0], g = rb ? self.v[self.inside(q[0], rb[1].gnd)] : 0, full = rb ? self.alive(q[0], rb[1], self.v) : 0, x = full ? (self.v[self.leg(q[0], q[1])] - g) / full : 0.5;
        return x > 0.7 ? '1' : x < 0.3 ? '0' : '?';
      }).join('');
    }
    var got = [null].concat(lines.map(function (l) { return l[0]; })).map(heard), n = lines.length;
    this.force = {}; this.settle();
    return got.every(function (g, k) { return g === (k ? '1'.repeat(k - 1) + '0' + '1'.repeat(n - k) : '1'.repeat(n)); });
  };
  B.fed = function (ref) {
    var self = this, mine = this.blocks.filter(function (x) { return x[0] === ref; }), open = this.fault.open || [];
    return mine.length > 0 && mine.every(function (x) { return self.alive(ref, x[1], self.v) && x[1].vcc.concat(x[1].gnd).every(function (n) { return open.indexOf(ref + '.' + n) < 0; }); });
  };
  B.boots = function () { return this.fed('U1') && this.fed('U2') && this.volt('U1.8') > 2 && this.talk([['U1.15', 'U2.6'], ['U1.16', 'U2.1'], ['U1.14', 'U2.5'], ['U2.2', 'U1.17']]); };
  B.seen = function () {
    var self = this, ref = this.fault.value && this.fault.value.R10 || this.board.parts.R10.size;
    function same(a, b) { return (self.at[a] || a) === (self.at[b] || b); }
    return this.usb && this.fed('U4') && this.volt('U4.14') > 2 && !!this.parts.Y2 && !!this.parts.R10 && Math.abs(ref / 12e3 - 1) < 0.05 && same('U4.2', 'Y2.1') && same('U4.3', 'Y2.3') && !same('U4.2', 'U4.3') && this.at['U4.2'] !== 'GND' && this.at['U4.3'] !== 'GND' &&
      same('U4.6', 'R10.1') && same('R10.2', 'J1.A1') && same('U4.8', 'J1.A6') && same('U4.7', 'J1.A7') && !same('U4.7', 'U4.8') && this.pad.USB_DP === 'USB_DP' && this.pad.USB_DM === 'USB_DM';
  };
  B.flash_id = function () { return this.seen() && this.fed('U2') && this.fed('U9') && this.talk([['U4.16', 'U2.6'], ['U4.17', 'U2.5'], ['U4.21', 'U2.1'], ['U2.2', 'U4.18']], { 'U4.24': 'down', 'U4.18': '' }); };

  // 页面里的数据：压缩过的 JSON，第一次用到才解开
  var kept = {};
  function load(name) {
    if (!kept[name]) kept[name] = new Promise(function (done) {       // 旧浏览器没有 DecompressionStream，在这里出错，交给调用的人去说
      var raw = atob(document.getElementById('bringup-' + name).textContent), a = new Uint8Array(raw.length), i;
      for (i = 0; i < raw.length; i++) a[i] = raw.charCodeAt(i);
      done(new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).json());
    });
    return kept[name];
  }
  return { Bench: Bench, Board: Board, use: function (m) { M = m; }, load: load, supposed: supposed,
    OLD: '这个浏览器解不开板子的数据，多半是版本太旧。换一个新一点的 Chrome、Edge、Firefox 或 Safari。' };
})();
