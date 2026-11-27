/* 锁存器与触发器：三个门级电路，点输入，看每根线的值。
   仿真方式和第 0 章的实验一样：每个门有一个单位的延迟，一步一步算，直到没有线再变（或者一直停不下来）。 */
window.SVLAB_WIDGETS.latchlab = function (el) {
  var h = window.SVLAB_H, M = window.SVLAB_WIDGETS.latchlab.model;
  var which = 'sr', st = M.reset('sr'), inp = M.inputs('sr'), note = '刚上电：q 是 x，电路还不知道自己该记住 0 还是 1。点一下 s 或 r。';
  var names = [['sr', 'SR 锁存器'], ['dlatch', 'D 锁存器'], ['dff', 'D 触发器（主从）']];
  var seg = h('span', { class: 'seg' });
  names.forEach(function (n) {
    seg.appendChild(h('button', { type: 'button', text: n[1], 'data-c': n[0], onclick: function () { pick(n[0]); } }));
  });
  var btnRow = h('div', { class: 'wrow', style: 'gap:14px;margin:12px 0 4px;align-items:flex-end' });
  var pic = h('div', { style: 'overflow-x:auto' });
  var msg = h('div', { class: 'wnote' });
  el.appendChild(h('div', { class: 'wrow' }, [seg]));
  el.appendChild(btnRow);
  el.appendChild(pic);
  el.appendChild(msg);

  function pick(c) {
    which = c; st = M.reset(c); inp = M.inputs(c);
    note = c === 'sr' ? '刚上电：q 是 x。点一下 s 或 r。'
      : c === 'dlatch' ? '刚上电：q 是 x。把 en 点成 1，q 就会跟着 d 走。'
        : '刚上电：q 是 x。先设好 d，再把 clk 从 0 点成 1：q 只在这一下换成 d。';
    var r = M.settle(which, st, inp); st = r.state;
    build(); paint();
  }
  function change(next, what) {
    var before = st.q;
    inp = next;
    var r = M.settle(which, st, inp);
    st = r.state;
    if (r.oscillates) note = what + '：停不下来。q 和 qn 同时翻、再同时翻回去，仿真里会一直振荡；真实的电路会在一段说不准的时间之后倒向某一边。';
    else if (which === 'sr' && inp.s === 1 && inp.r === 1) note = what + '：s 和 r 同时为 1，q 和 qn 都被压成 0，不再互为反相。这是不该出现的输入。';
    else if (st.q !== before) note = what + '：q 从 ' + before + ' 变成 ' + st.q + '，用了 ' + r.steps + ' 个门延迟才稳定。';
    else note = what + '：q 没有变，还是 ' + st.q + '。' + M.why(which, inp);
    paint();
  }
  function build() {
    btnRow.innerHTML = '';
    Object.keys(inp).forEach(function (k) {
      var b = h('button', { type: 'button', class: 'bitbtn', 'data-in': k, onclick: function () {
        var n = {}; Object.keys(inp).forEach(function (x) { n[x] = inp[x]; }); n[k] ^= 1;
        change(n, k + ' ' + inp[k] + ' → ' + n[k]);
      } });
      btnRow.appendChild(h('div', { class: 'bitcell' }, [h('small', { text: k + '（点击翻转）' }), b]));
    });
    if (which === 'sr') {
      btnRow.appendChild(h('button', { type: 'button', class: 'b', text: 's、r 同时变 1', onclick: function () { change({ s: 1, r: 1 }, 's、r 同时变 1'); } }));
      btnRow.appendChild(h('button', { type: 'button', class: 'b', text: 's、r 同时松开', onclick: function () { change({ s: 0, r: 0 }, 's、r 同时变 0'); } }));
    }
    if (which === 'dff') {
      btnRow.appendChild(h('button', { type: 'button', class: 'b primary', text: '一个完整的时钟周期', onclick: function () {
        var d = inp.d; change({ d: d, clk: 0 }, 'clk → 0'); change({ d: d, clk: 1 }, 'clk 0 → 1（上升沿）');
      } }));
    }
    btnRow.appendChild(h('button', { type: 'button', class: 'b', text: '重新上电', onclick: function () { pick(which); } }));
  }

  // ── 画图 ──
  function col(v) { return v === 1 ? 'var(--accent)' : v === 0 ? 'var(--ink3)' : 'var(--hot)'; }
  function wire(d, v) {
    return '<path d="' + d + '" fill="none" stroke="' + col(v) + '" stroke-width="' + (v === 1 ? 2.8 : 1.8) + '"' +
      (v === 'x' ? ' stroke-dasharray="5 4"' : '') + ' stroke-linejoin="round" stroke-linecap="round"/>';
  }
  function tag(x, y, name, v, anchor) {
    return '<text x="' + x + '" y="' + y + '" text-anchor="' + (anchor || 'start') + '" font-family="var(--mono)" font-size="13" font-weight="700" fill="var(--ink)">' +
      name + ' <tspan fill="' + col(v) + '">' + v + '</tspan></text>';
  }
  function gate(kind, x, y) {
    var w = 54, hh = 40, inv = kind !== 'and', bw = w - (inv ? 9 : 0), d;
    if (kind === 'nand') d = 'M' + x + ',' + y + ' H' + (x + bw - hh / 2) + ' A' + hh / 2 + ',' + hh / 2 + ' 0 0 1 ' + (x + bw - hh / 2) + ',' + (y + hh) + ' H' + x + ' Z';
    else if (kind === 'nor') d = 'M' + x + ',' + y + ' Q' + (x + bw * .55) + ',' + y + ' ' + (x + bw) + ',' + (y + hh / 2) + ' Q' + (x + bw * .55) + ',' + (y + hh) + ' ' + x + ',' + (y + hh) + ' Q' + (x + 10) + ',' + (y + hh / 2) + ' ' + x + ',' + y + ' Z';
    else d = 'M' + x + ',' + (y + 6) + ' L' + (x + bw - 14) + ',' + (y + hh / 2) + ' L' + x + ',' + (y + hh - 6) + ' Z';
    var bub = kind === 'not' ? x + bw - 9 : x + bw + 4.5;
    var s = '<path d="' + d + '" fill="var(--comb-bg)" stroke="var(--comb)" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<circle cx="' + bub + '" cy="' + (y + hh / 2) + '" r="4" fill="var(--comb-bg)" stroke="var(--comb)" stroke-width="1.6"/>';
    var dx = kind === 'nor' ? 5 : 0;
    return { s: s, a: [x + dx, y + hh * .28], b: [x + dx, y + hh * .72], i: [x, y + hh / 2], o: [kind === 'not' ? x + bw - 5 : x + w, y + hh / 2] };
  }
  function P(p) { return p[0] + ',' + p[1]; }
  function svg(w, hgt, body) {
    return '<svg viewBox="0 0 ' + w + ' ' + hgt + '" width="' + w + '" height="' + hgt + '" style="max-width:100%;height:auto;display:block;margin:6px auto" role="img" aria-label="电路图">' + body + '</svg>';
  }
  function drawSR() {
    var g1 = gate('nor', 210, 24), g2 = gate('nor', 210, 126), o = '';
    o += wire('M110,' + g1.a[1] + ' H' + g1.a[0], inp.r) + tag(100, g1.a[1] + 5, 'r', inp.r, 'end');
    o += wire('M110,' + g2.b[1] + ' H' + g2.b[0], inp.s) + tag(100, g2.b[1] + 5, 's', inp.s, 'end');
    o += wire('M' + P(g1.o) + ' H380 M310,' + g1.o[1] + ' V88 H178 V' + g2.a[1] + ' H' + g2.a[0], st.q);
    o += wire('M' + P(g2.o) + ' H380 M326,' + g2.o[1] + ' V102 H192 V' + g1.b[1] + ' H' + g1.b[0], st.qn);
    o += g1.s + g2.s + tag(390, g1.o[1] + 5, 'q', st.q) + tag(390, g2.o[1] + 5, 'qn', st.qn);
    return svg(500, 190, o);
  }
  function drawLatch() {
    var n = gate('not', 150, 150), g1 = gate('nand', 250, 24), g2 = gate('nand', 250, 126), g3 = gate('nand', 410, 34), g4 = gate('nand', 410, 116), o = '';
    o += wire('M70,' + g1.a[1] + ' H' + g1.a[0] + ' M120,' + g1.a[1] + ' V' + n.i[1] + ' H' + n.i[0], inp.d) + tag(60, g1.a[1] + 5, 'd', inp.d, 'end');
    o += wire('M' + P(n.o) + ' H222 V' + g2.b[1] + ' H' + g2.b[0], st.dn);
    o += wire('M70,95 H232 V' + g1.b[1] + ' H' + g1.b[0] + ' M232,95 V' + g2.a[1] + ' H' + g2.a[0], inp.en) + tag(60, 100, 'en', inp.en, 'end');
    o += wire('M' + P(g1.o) + ' H368 V' + g3.a[1] + ' H' + g3.a[0], st.sn) + tag(322, g1.o[1] - 8, 'sn', st.sn);
    o += wire('M' + P(g2.o) + ' H368 V' + g4.b[1] + ' H' + g4.b[0], st.rn) + tag(322, g2.o[1] + 20, 'rn', st.rn);
    o += wire('M' + P(g3.o) + ' H560 M500,' + g3.o[1] + ' V90 H384 V' + g4.a[1] + ' H' + g4.a[0], st.q);
    o += wire('M' + P(g4.o) + ' H560 M516,' + g4.o[1] + ' V102 H396 V' + g3.b[1] + ' H' + g3.b[0], st.qn);
    o += n.s + g1.s + g2.s + g3.s + g4.s + tag(570, g3.o[1] + 5, 'q', st.q) + tag(570, g4.o[1] + 5, 'qn', st.qn);
    return svg(640, 196, o);
  }
  function drawFF() {
    function box(x, name, open) {
      return '<rect x="' + x + '" y="34" width="130" height="70" rx="9" fill="' + (open ? 'var(--accent-bg)' : 'var(--paper2)') + '" stroke="' + (open ? 'var(--accent)' : 'var(--line)') + '" stroke-width="1.8"/>' +
        '<text x="' + (x + 65) + '" y="62" text-anchor="middle" font-size="14" font-weight="650" fill="var(--ink)">' + name + '</text>' +
        '<text x="' + (x + 65) + '" y="84" text-anchor="middle" font-size="12" fill="' + (open ? 'var(--accent-ink)' : 'var(--ink3)') + '">' + (open ? '透明：跟着输入走' : '关着：保持') + '</text>';
    }
    var n = gate('not', 150, 122), o = '';
    o += wire('M70,56 H180', inp.d) + tag(60, 61, 'd', inp.d, 'end');
    o += wire('M310,56 H360', st.m) + tag(322, 46, 'm', st.m);
    o += wire('M490,56 H560', st.q) + tag(570, 61, 'q', st.q);
    o += wire('M70,160 H425 V104 M120,160 V' + n.i[1] + ' H' + n.i[0], inp.clk) + tag(60, 165, 'clk', inp.clk, 'end');
    o += wire('M' + P(n.o) + ' H245 V104', st.clkn);
    o += box(180, '主锁存器', st.clkn === 1) + box(360, '从锁存器', inp.clk === 1) + n.s;
    return svg(640, 184, o);
  }
  function paint() {
    Array.prototype.forEach.call(seg.children, function (b) { b.className = b.getAttribute('data-c') === which ? 'on' : ''; });
    Array.prototype.forEach.call(btnRow.querySelectorAll('[data-in]'), function (b) {
      var k = b.getAttribute('data-in'); b.textContent = inp[k]; b.classList.toggle('on', !!inp[k]);
    });
    pic.innerHTML = which === 'sr' ? drawSR() : which === 'dlatch' ? drawLatch() : drawFF();
    msg.textContent = note;
  }
  build(); paint();
};

window.SVLAB_WIDGETS.latchlab.model = (function () {
  function not(a) { return a === 'x' ? 'x' : 1 - a; }
  function nand(a, b) { return a === 0 || b === 0 ? 1 : (a === 1 && b === 1 ? 0 : 'x'); }
  function nor(a, b) { return a === 1 || b === 1 ? 0 : (a === 0 && b === 0 ? 1 : 'x'); }
  // 每个电路：[线名, 门, 输入线…]。输入线可以是外部输入，也可以是别的门的输出。
  var C = {
    sr: { ins: { s: 0, r: 0 }, gates: [['q', nor, 'r', 'qn'], ['qn', nor, 's', 'q']] },
    dlatch: { ins: { d: 0, en: 0 }, gates: [['dn', not, 'd'], ['sn', nand, 'd', 'en'], ['rn', nand, 'dn', 'en'], ['q', nand, 'sn', 'qn'], ['qn', nand, 'rn', 'q']] },
    dff: { ins: { d: 0, clk: 0 }, gates: [['clkn', not, 'clk'],
      ['m_dn', not, 'd'], ['m_sn', nand, 'd', 'clkn'], ['m_rn', nand, 'm_dn', 'clkn'], ['m', nand, 'm_sn', 'mn'], ['mn', nand, 'm_rn', 'm'],
      ['s_dn', not, 'm'], ['s_sn', nand, 'm', 'clk'], ['s_rn', nand, 's_dn', 'clk'], ['q', nand, 's_sn', 'qn'], ['qn', nand, 's_rn', 'q']] }
  };
  function copy(o) { var n = {}; Object.keys(o).forEach(function (k) { n[k] = o[k]; }); return n; }
  function step(name, state, inputs) {            // 所有的门同时按“上一步”的值算一次：这就是一个门延迟
    var next = {}, changed = false;
    C[name].gates.forEach(function (g) {
      var a = g.slice(2).map(function (n) { return n in inputs ? inputs[n] : state[n]; });
      next[g[0]] = g[1].apply(null, a);
      if (next[g[0]] !== state[g[0]]) changed = true;
    });
    return { state: next, changed: changed };
  }
  return {
    inputs: function (name) { return copy(C[name].ins); },
    reset: function (name) { var s = {}; C[name].gates.forEach(function (g) { s[g[0]] = 'x'; }); return s; },
    step: step,
    settle: function (name, state, inputs) {
      var s = state, n = 0, r;
      while (n < 40) { r = step(name, s, inputs); if (!r.changed) return { state: s, steps: n, oscillates: false }; s = r.state; n++; }
      return { state: s, steps: n, oscillates: true };
    },
    why: function (name, inp) {
      if (name === 'sr') return inp.s === 0 && inp.r === 0 ? 's 和 r 都是 0：保持。' : '';
      if (name === 'dlatch') return inp.en === 0 ? 'en 是 0：门关着，d 怎么变都进不来。' : '';
      return inp.clk === 1 ? 'clk 停在 1：主锁存器关着，d 的变化进不来。' : 'clk 是 0：从锁存器关着，q 不动；主锁存器正跟着 d 走，等下一个上升沿。';
    }
  };
})();
