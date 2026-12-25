/* 两种 systolic array 的慢动作：一步就是一个时钟周期。
   每个单元每个周期的数来自 soc/accel 里真实的波形（生成器 accel_flow，数据在 #accel-flow），这里只负责画。
   只有还没有进场、排在外面等的那几个数是自己推的，算法在 model 里，和波形对过。 */
window.LAB_WIDGETS.systolic = function (el) {
  'use strict';
  var h = LAB.h, D = JSON.parse(document.getElementById('accel-flow').textContent), M = window.LAB_WIDGETS.systolic.model(D), N = D.n;
  var mode = 'os', t = 6, timer = null, pick = null;        /* 一开始停在偏置和乘加都看得见的地方 */
  var CW = 118, CH = 64, GAP = 16, L = 150, T = 88;

  function num(v) { return v < 0 ? '−' + (-v) : String(v); }
  function par(v) { return v < 0 ? '(' + num(v) + ')' : String(v); }
  function hex(v) { v = v & 255; return '0x' + (v < 16 ? '0' : '') + v.toString(16); }
  function last() { return D[mode].length - 1; }

  var seg = h('span', { class: 'seg' }, [['os', '输出固定（加速器用的）'], ['ws', '权重固定']].map(function (m) {
    return h('button', { type: 'button', text: m[1], 'data-m': m[0], onclick: function () { stop(); mode = m[0]; t = 0; pick = null; paint(); } });
  }));
  var slide = h('input', { type: 'range', min: 0, max: 1, step: 1, value: 0, 'aria-label': '第几个周期', style: 'flex:1;min-width:160px', oninput: function () { stop(); t = Number(slide.value); paint(); } });
  var auto = h('button', { type: 'button', class: 'b', onclick: function () { if (timer) stop(); else play(); paint(); } });
  var pic = h('div', { style: 'overflow-x:auto;margin:6px 0' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), more = h('div', { class: 'wnote' });
  el.appendChild(h('div', { class: 'wrow' }, [seg]));
  el.appendChild(h('div', { class: 'wrow' }, [
    h('button', { type: 'button', class: 'b', text: '上一个周期', onclick: function () { stop(); if (t > 0) t--; paint(); } }),
    h('button', { type: 'button', class: 'b primary', text: '下一个周期', onclick: function () { stop(); if (t < last()) t++; paint(); } }),
    auto, slide]));
  el.appendChild(pic); el.appendChild(note); el.appendChild(more);

  function stop() { if (timer) { clearInterval(timer); timer = null; } }
  function play() {
    if (t >= last()) t = 0;
    timer = setInterval(function () { if (t < last()) { t++; } if (t >= last()) stop(); paint(); }, 900);
  }
  function txt(g, x, y, s, size, cls, extra) {
    var a = { x: x, y: y, 'text-anchor': 'middle', 'font-size': size, class: cls, text: s }, k;
    for (k in extra || {}) a[k] = extra[k];
    g.appendChild(h('text', a));
  }

  /* 一个单元里写什么：[颜色的角色, 第一行, 第二行, 角上的小字] */
  function face(r, c) {
    var d = D[mode][t][N * r + c], s = M.stage(mode, t, r, c);
    if (mode === 'os') {
      if (d[0] === 1) return ['ctl', '装 ' + hex(d[1]), s.k === 3 ? 'acc = ' + num(d[3]) : 'acc = …', '偏置'];
      if (d[0] === 2) return ['comb', par(d[1]) + ' × ' + par(d[2]), 'acc = ' + num(d[3]), 'k = ' + (s.k - 4)];
      if (s.k >= 8) return ['seq', '', 'res = ' + num(d[4]), ''];
      return ['io', '', '等', ''];
    }
    if (d[0]) return ['ctl', '装权重', num(d[5]), ''];
    if (s.j >= 0 && s.j < N) return ['comb', par(d[1]) + ' × ' + par(d[2]), num(d[3]) + ' → ' + num(d[4]), 'j = ' + s.j];
    return ['mem', '权重', num(d[1]), ''];
  }

  function paint() {
    var W = L + N * (CW + GAP) + 6, H = T + N * (CH + GAP) + 34, r, c, s, v, x, y, busy = 0;
    var g = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'group', 'aria-label': '4 × 4 个单元，第 ' + (t + 1) + ' 个周期' });
    LAB.$$('button', seg).forEach(function (b) { b.className = b.getAttribute('data-m') === mode ? 'on' : ''; });
    slide.max = last(); slide.value = t;
    auto.textContent = timer ? '停' : '自动走';
    /* 排在外面等着进场的数。左边：一行一列地排；上面：一列一行地排 */
    for (r = 0; r < N; r++) for (s = 1; s <= 3; s++) {
      v = M.left(mode, t + s, r);
      if (v) txt(g, L - 12 - s * 38 + 10, T + r * (CH + GAP) + CH / 2 + 5, v[1] ? hex(v[0]) : num(v[0]), 14, (v[1] ? 't-ctl' : 't-data') + ' mono', { opacity: 1.12 - 0.22 * s });
      v = M.top(mode, t + s, r);
      if (v) txt(g, L + r * (CW + GAP) + CW / 2, T - 14 - (s - 1) * 22, num(v[0]), 14, (mode === 'ws' ? 't-ctl' : 't-data') + ' mono', { opacity: 1.12 - 0.22 * s });
    }
    for (r = 0; r < N; r++) for (c = 0; c < N; c++) {
      x = L + c * (CW + GAP); y = T + r * (CH + GAP);
      if (r < N - 1) g.appendChild(h('line', { x1: x + CW / 2, y1: y + CH, x2: x + CW / 2, y2: y + CH + GAP, stroke: 'var(--line2)', 'stroke-width': 1.6 }));
      if (c < N - 1) g.appendChild(h('line', { x1: x + CW, y1: y + CH / 2, x2: x + CW + GAP, y2: y + CH / 2, stroke: 'var(--line2)', 'stroke-width': 1.6 }));
      g.appendChild(cell(r, c, x, y));
      if (M.stage(mode, t, r, c).mac) busy++;
    }
    /* 出口 */
    var out = M.out(mode, t);
    out.forEach(function (o) {
      if (mode === 'os') txt(g, L - 62, 24, '出口', 12, 'f-ink2'), txt(g, L - 62, 44, 'sum[' + o[0] + '][' + o[1] + '] = ' + num(o[2]), 14, 't-seq mono', { 'font-weight': 700 });
      else txt(g, L + o[1] * (CW + GAP) + CW / 2, T + N * (CH + GAP) + 6, 'sum[' + o[0] + '][' + o[1] + '] = ' + num(o[2]), 13, 't-seq mono', { 'font-weight': 700 });
    });
    pic.textContent = ''; pic.appendChild(g);
    note.textContent = '第 ' + (t + 1) + ' 个周期，共 ' + (last() + 1) + ' 个。' + story(out) + '　这个周期有 ' + busy + ' 个单元在做乘加，到现在一共做了 ' + M.done(mode, t) + ' / ' + N * N * N + ' 个，出来了 ' + M.outs(mode, t) + ' / ' + N * N + ' 个和。';
    more.textContent = detail();
  }

  function cell(r, c, x, y) {
    var f = face(r, c), on = pick && pick[0] === r && pick[1] === c;
    function choose() { pick = on ? null : [r, c]; paint(); }
    var g = h('g', { tabindex: 0, role: 'button', style: 'cursor:pointer', 'aria-label': '第 ' + r + ' 行第 ' + c + ' 列的单元，' + f[1] + '，' + f[2], onclick: choose,
      onkeydown: function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(); var n = pic.querySelectorAll('g[role=button]')[N * r + c]; if (n) n.focus(); } } });
    g.appendChild(h('rect', { x: x, y: y, width: CW, height: CH, rx: 8, class: 'f-' + f[0], 'stroke-width': on ? 3.2 : 1.3 }));
    if (f[1]) txt(g, x + CW / 2, y + 27, f[1], 14, 'f-ink mono');
    txt(g, x + CW / 2, y + (f[1] ? 49 : 38), f[2], 14, 'f-ink mono', { 'font-weight': 700 });
    if (f[3]) txt(g, x + CW - 5, y + 11, f[3], 11, 'f-ink2', { 'text-anchor': 'end' });
    return g;
  }

  function story(out) {
    if (mode === 'os') {
      if (t < 4) return '偏置从左边进来，低字节在前，4 个周期挤满 32 位的累加器。';
      if (t < 4 + N) return '左边每个周期进来一列权重，上面进来一排输入。它们一个周期走一格，所以 k 相同的单元排成一条斜线。';
      if (t < D.first) return '数已经送完，还在里面的继续往右、往下走。先算完的单元把和抄进 res，累加器就空出来了。';
      return '16 个 res 串成一条链，每个周期从左上角出去一个。';
    }
    if (t < N) return '权重从上面往下挤，最下面一行的先送，4 个周期装满，以后不再动。';
    if (t < 2 * N) return '每个周期送进一个输入，它的 4 个分量错开进场；和从上往下走，每过一格多加一项。';
    return out.length ? '输入送完了，和陆续从底下出来。' : '全部算完。换一组权重，要再用 4 个周期装。';
  }
  /* 选中的那个单元，把算式写全 */
  function detail() {
    if (!pick) return '点一个单元，看它的算式。';
    var r = pick[0], c = pick[1], s = M.stage(mode, t, r, c), k, terms, sum;
    if (mode === 'os') {
      if (s.k < 4) return '第 (' + r + ', ' + c + ') 个单元算的是第 ' + c + ' 个输入和第 ' + r + ' 行权重，偏置是 ' + num(D.bias[r]) + '，还没有开始乘。';
      terms = []; sum = D.bias[r];
      for (k = 0; k <= Math.min(s.k - 4, N - 1); k++) { terms.push(par(D.w[r][k]) + '×' + par(D.x[c][k])); sum += D.w[r][k] * D.x[c][k]; }
      return '第 (' + r + ', ' + c + ') 个单元：' + num(D.bias[r]) + ' + ' + terms.join(' + ') + ' = ' + num(sum) + (s.k >= 4 + N - 1 ? '，这就是 sum[' + c + '][' + r + ']。' : '，还差 ' + (N - terms.length) + ' 项。');
    }
    if (s.j < 0 || s.j >= N) return '第 (' + r + ', ' + c + ') 个单元存着第 ' + c + ' 行权重的第 ' + r + ' 个：' + num(D.w[c][r]) + '。';
    terms = []; sum = D.bias[c];
    for (k = 0; k <= r; k++) { terms.push(par(D.w[c][k]) + '×' + par(D.x[s.j][k])); sum += D.w[c][k] * D.x[s.j][k]; }
    return '第 (' + r + ', ' + c + ') 个单元这时在算第 ' + s.j + ' 个输入，走到这里的和是 ' + num(D.bias[c]) + ' + ' + terms.join(' + ') + ' = ' + num(sum) + '。';
  }
  paint();
};

/* 哪个周期、哪个单元、轮到哪个数。D 是 #accel-flow 里的数据 */
window.LAB_WIDGETS.systolic.model = function (D) {
  var N = D.n;
  function inside(v, n) { return v >= 0 && v < n; }
  return {
    /* 第 t 个周期从左边进第 r 行的数：[值, 是不是偏置的一个字节]，没有就是 null */
    left: function (mode, t, r) {
      var i = t - r;
      if (mode === 'os') return !inside(i, 4 + N) ? null : i < 4 ? [D.bias[r] >> (8 * i) & 255, true] : [D.w[r][i - 4], false];
      return inside(i - N, N) ? [D.x[i - N][r], false] : null;
    },
    /* 第 t 个周期从上面进第 c 列的数 */
    top: function (mode, t, c) {
      if (mode === 'os') return inside(t - c - 4, N) ? [D.x[c][t - c - 4], false] : null;
      return inside(t, N) ? [D.w[c][N - 1 - t], false] : null;
    },
    /* 单元 (r, c) 走到哪一步：输出固定时 k = 收到第几个数（前 4 个是偏置）；权重固定时 j = 正在算第几个输入。mac = 在做乘加 */
    stage: function (mode, t, r, c) {
      if (mode === 'os') return { k: t - r - c, mac: inside(t - r - c - 4, N) };
      return { j: t - N - r - c, mac: inside(t - N - r - c, N) };
    },
    done: function (mode, t) {
      var n = 0, u, r, c;
      for (u = 0; u <= t; u++) for (r = 0; r < N; r++) for (c = 0; c < N; c++) if (this.stage(mode, u, r, c).mac) n++;
      return n;
    },
    /* 这个周期出来的和：[[第几个输入, 第几行权重, 值]] */
    out: function (mode, t) {
      var o = [], i, j, p = t - D.first;
      if (mode === 'os') { if (inside(p, N * N)) { j = Math.floor(p / N); i = p % N; o.push([j, i, D.os[t - 1][0][4]]); } return o; }
      for (i = 0; i < N; i++) { j = t - N - (N - 1) - i; if (inside(j, N)) o.push([j, i, D.ws[t][N * (N - 1) + i][4]]); }
      return o;
    },
    outs: function (mode, t) { var n = 0, u; for (u = 0; u <= t; u++) n += this.out(mode, u).length; return n; }
  };
};
