/* 跳一步的圈：5 位的移位寄存器本来走 31 个状态。选一个 N（17 – 30），在恰好一个状态上把下一个状态的某一位取反，圈就缩成 N 个。
   算法和 asic/hand/structure/lfsr.py 相同：抽头固定是 q[4]、q[2]，取反的位从 0 试到 4，挑“认出跳的那个状态”要看的位数最少的。 */
(function () {
  'use strict';
  var n = 5, L = 31, ring = [];
  function next(s) { return ((s << 1) | (((s >> 4) ^ (s >> 2)) & 1)) & 31; }
  (function () { var s = 1; for (var i = 0; i < L; i++) { ring.push(s); s = next(s); } })();
  function bits(v) { return ('0000' + v.toString(2)).slice(-n); }
  function ones(v) { var c = 0; for (; v; v &= v - 1) c++; return c; }
  /* 最少看哪几位，就能在圈上认出 s */
  function look(loop, s) {
    var best = 31;
    for (var m = 1; m < 32; m++) if (ones(m) < ones(best) && loop.every(function (x) { return x === s || ((x ^ s) & m); })) best = m;
    return best;
  }
  function solve(N) {
    var best = null;
    if (N === L) return { N: N, bit: null, from: 0, to: 0, s: ring[0], loop: ring.slice(), mask: look(ring, ring[0]) };
    for (var bit = 0; bit < n; bit++) for (var i = 0; i < L; i++) {
      var j = ring.indexOf(ring[(i + 1) % L] ^ (1 << bit));
      if (j < 0 || ((i - j + L) % L) + 1 !== N) continue;
      var loop = []; for (var k = 0; k < N; k++) loop.push(ring[(j + k) % L]);
      var m = look(loop, ring[i]);
      if (!best || ones(m) < ones(best.mask)) best = { N: N, bit: bit, from: i, to: j, s: ring[i], loop: loop, mask: m };
    }
    return best;
  }
  var M = { next: next, ring: ring, solve: solve };

  function widget(el) {
    var h = window.LAB.h, st = { N: 24, at: 0, t: 0 }, sol;
    var tb = h('b', { style: 'font-family:var(--mono);color:var(--ink);min-width:2em' });
    var rng = h('input', { type: 'range', min: 17, max: 31, 'aria-label': '一圈几个周期', oninput: function () { st.N = +this.value; reset(); } });
    function btn(t, f) { return h('button', { class: 'b', type: 'button', text: t, onclick: f }); }
    function step(k) { return function () { for (var i = 0; i < k; i++) { st.at = (st.at + 1) % sol.N; st.t++; } paint(); }; }
    var pic = h('div'), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['一圈 N = ', rng, tb]), btn('走 1 个周期', step(1)), btn('走 5 个', step(5)), btn('复位', function () { reset(); })]));
    el.appendChild(pic); el.appendChild(note);
    function reset() { sol = solve(st.N); st.at = 0; st.t = 0; paint(); }
    function P(i, r) { var a = -Math.PI / 2 + 2 * Math.PI * i / L; return [230 + r * Math.cos(a), 215 + r * Math.sin(a)]; }
    function paint() {
      rng.value = st.N; tb.textContent = st.N;
      var kids = [], cur = sol.loop[st.at], hit = cur === sol.s, i;
      for (i = 0; i < L; i++) {
        var a = P(i, 168), b = P((i + 1) % L, 168), used = sol.loop.indexOf(ring[i]) >= 0, jump = sol.bit !== null && ring[i] === sol.s;
        if (used && !jump) kids.push(h('line', { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: 'var(--line2,var(--line))', 'stroke-width': 2 }));
      }
      if (sol.bit !== null) {
        var f = P(sol.from, 158), g = P(sol.to, 158);
        kids.push(h('path', { d: 'M' + f[0] + ',' + f[1] + ' Q230,215 ' + g[0] + ',' + g[1], fill: 'none', stroke: 'var(--hot)', 'stroke-width': 2.4, 'stroke-dasharray': '6 4' }));
      }
      for (i = 0; i < L; i++) {
        var p = P(i, 168), q = P(i, 196), s = ring[i], u = sol.loop.indexOf(s) >= 0, c = s === cur;
        kids.push(h('circle', { cx: p[0], cy: p[1], r: c ? 9.5 : 6, fill: c ? 'var(--seq)' : u ? 'var(--comb)' : 'var(--io-bg)', stroke: s === sol.s ? 'var(--hot)' : u ? 'var(--comb)' : 'var(--ink3)', 'stroke-width': s === sol.s ? 3 : 1.2 }));
        kids.push(h('text', { x: q[0], y: q[1] + 4, 'text-anchor': 'middle', 'font-size': 11, 'font-family': 'var(--mono)', fill: u ? 'var(--ink)' : 'var(--ink3)', text: bits(s) }));
      }
      /* 右边：五只触发器 */
      kids.push(h('text', { x: 480, y: 60, 'font-size': 13.5, 'font-weight': 700, fill: 'var(--ink)', text: '现在的 q[4:0]' }));
      for (i = 0; i < n; i++) {
        var on = (cur >> (n - 1 - i)) & 1, seen = (sol.mask >> (n - 1 - i)) & 1;
        kids.push(h('rect', { x: 480 + i * 46, y: 74, width: 38, height: 38, rx: 6, fill: on ? 'var(--seq-bg)' : 'var(--io-bg)', stroke: 'var(--seq)', 'stroke-width': 1.4 }));
        kids.push(h('text', { x: 499 + i * 46, y: 99, 'text-anchor': 'middle', 'font-size': 17, 'font-weight': 700, 'font-family': 'var(--mono)', fill: 'var(--ink)', text: String(on) }));
        kids.push(h('text', { x: 499 + i * 46, y: 130, 'text-anchor': 'middle', 'font-size': 12, fill: seen ? 'var(--hot)' : 'var(--ink3)', 'font-weight': seen ? 700 : 400, text: seen ? '看' : '不看' }));
      }
      kids.push(h('text', { x: 480, y: 168, 'font-size': 13, fill: 'var(--ink2)', text: '新的一位 = q[4] ⊕ q[2] = ' + (((cur >> 4) ^ (cur >> 2)) & 1) }));
      kids.push(h('text', { x: 480, y: 192, 'font-size': 13, fill: 'var(--ink2)', text: '跳的那个状态：' + bits(sol.s) + '，只要看 ' + ones(sol.mask) + ' 位' }));
      kids.push(h('text', { x: 480, y: 216, 'font-size': 13, fill: 'var(--ink2)', text: sol.bit === null ? '31 个状态全走，不用跳' : '在那里把下一个状态的第 ' + sol.bit + ' 位取反' }));
      kids.push(h('rect', { x: 480, y: 236, width: 222, height: 34, rx: 8, fill: hit ? 'var(--mem-bg)' : 'var(--io-bg)', stroke: hit ? 'var(--mem)' : 'var(--line)' }));
      kids.push(h('text', { x: 591, y: 258, 'text-anchor': 'middle', 'font-size': 14, 'font-weight': 700, fill: hit ? 'var(--mem)' : 'var(--ink3)', text: hit ? 'tick = 1' : 'tick = 0' }));
      kids.push(h('text', { x: 480, y: 300, 'font-size': 13, fill: 'var(--ink2)', text: '复位以后走了 ' + st.t + ' 个周期' }));
      pic.innerHTML = '';
      pic.appendChild(h('svg', { viewBox: '0 0 740 430', width: '100%', role: 'img', 'aria-label': '三十一个状态围成一圈，其中 ' + sol.N + ' 个在用' }, kids));
      note.textContent = sol.bit === null ? 'N = 31 正好是一整圈。' : '蓝点是在用的 ' + sol.N + ' 个状态，灰点被跳过了 ' + (L - sol.N) + ' 个。红圈是跳的地方，也是 tick 响的地方。拖动 N，看红圈怎样换位置：每个 N 都找得到一个。';
    }
    reset();
  }
  widget.model = M;
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.structure_ring = widget;
})();
