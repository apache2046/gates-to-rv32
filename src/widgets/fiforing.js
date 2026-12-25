/* FIFO 的两个指针：写一个、取一个，看指针怎样绕圈，多出来的那一位怎样分清空和满。
   计算都在 model 里，和 labs/stream/fifo.sv 逐周期对过。 */
window.LAB_WIDGETS.fiforing = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.fiforing.model;
  var s, next, extra = true, say;
  function reset() { s = M.init(); next = 0xA1; say = '写几个进去，再取几个出来。注意指针走过 3 之后，低两位回到 0，最高位翻了一次。'; }
  function hex(v) { return (v < 16 ? '0' : '') + v.toString(16).toUpperCase(); }
  function bin(v) { return ('000' + v.toString(2)).slice(-3); }

  var pic = h('div', { style: 'overflow-x:auto;margin:8px 0' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  var chk = h('input', { type: 'checkbox', checked: 'checked' });
  chk.addEventListener('change', function () { extra = chk.checked; paint(); });
  el.appendChild(h('div', { class: 'wrow' }, [
    h('button', { type: 'button', class: 'b primary', text: '写一个', onclick: function () { go(1, 0); } }),
    h('button', { type: 'button', class: 'b primary', text: '取一个', onclick: function () { go(0, 1); } }),
    h('button', { type: 'button', class: 'b', text: '同一个沿又写又取', onclick: function () { go(1, 1); } }),
    h('button', { type: 'button', class: 'b', text: '重来', onclick: function () { reset(); paint(); } }),
    h('label', {}, [chk, ' 指针多带一位'])]));
  el.appendChild(pic); el.appendChild(note);

  function go(w, r) {
    var f = M.flags(s), push = w && !f.full, pop = r && !f.empty, d = next, out = f.empty ? null : s.mem[s.rd & 3], t = [];
    s = M.edge(s, w, d, r);
    if (push) { t.push(hex(d) + ' 写进第 ' + ((s.wr + 7) & 3) + ' 格'); next = next === 0xFF ? 1 : next + 1; }
    if (w && !push) t.push('满了，in_ready 是 0，' + hex(d) + ' 没有写进去，还要继续举着');
    if (pop) t.push('取走了 ' + hex(out));
    if (r && !pop) t.push('空的，out_valid 是 0，没有东西可取');
    say = t.join('；') + '。';
    paint();
  }

  function paint() {
    var f = M.flags(s), W = 760, g = h('svg', { viewBox: '0 0 ' + W + ' 176', width: W, height: 176, role: 'img', 'aria-label': '四格的 FIFO，写指针 ' + bin(s.wr) + '，读指针 ' + bin(s.rd) });
    function text(x, y, t, size, cls, extraA) {
      var a = { x: x, y: y, 'text-anchor': 'middle', 'font-size': size, class: cls, text: t };
      for (var k in extraA || {}) a[k] = extraA[k];
      g.appendChild(h('text', a));
    }
    for (var i = 0; i < 4; i++) {
      var x = 20 + i * 88, k = (i - (s.rd & 3) + 4) & 3, used = k < f.n;
      g.appendChild(h('rect', { x: x, y: 62, width: 84, height: 44, rx: 6, class: used ? 'f-mem' : 'f-io', 'stroke-width': 1.4 }));
      if (used) text(x + 42, 90, hex(s.mem[i]), 17, 'f-ink mono', { 'font-weight': 700 });
      text(x + 10, 101, String(i), 10.5, 'f-dim mono');
    }
    function arrow(p, up, name, cls, col) {
      var x = 20 + (p & 3) * 88 + 42, y1 = up ? 36 : 134, y2 = up ? 59 : 109;
      g.appendChild(h('line', { x1: x, y1: y1, x2: x, y2: y2, stroke: col, 'stroke-width': 2.2 }));
      g.appendChild(h('path', { d: up ? 'M' + x + ',61 l-5,-8 h10 z' : 'M' + x + ',107 l-5,8 h10 z', fill: col }));
      text(x, up ? 28 : 150, name, 13, cls + ' mono', { 'font-weight': 700 });
    }
    arrow(s.rd, true, 'rd_ptr', 't-ctl', 'var(--ctl)');
    arrow(s.wr, false, 'wr_ptr', 't-data', 'var(--data)');
    function ptr(y, name, v, cls) {
      text(424, y, name + ' =', 14, cls + ' mono', { 'font-weight': 700, 'text-anchor': 'start' });
      if (extra) text(508, y, bin(v)[0], 17, 't-hot mono', { 'font-weight': 700, 'text-anchor': 'start' });
      text(521, y, bin(v).slice(1), 17, 'f-ink mono', { 'font-weight': 700, 'text-anchor': 'start' });
    }
    ptr(46, 'rd_ptr', s.rd, 't-ctl'); ptr(74, 'wr_ptr', s.wr, 't-data');
    var same = (s.wr & 3) === (s.rd & 3), msg, cls = 'f-ink';
    if (!extra) { msg = same ? '低两位相同：空？还是满？分不清' : '低两位不同：不空也不满'; cls = same ? 't-hot' : 'f-ink'; }
    else if (f.empty) msg = '三位都相同：空';
    else if (f.full) msg = '低两位相同、最高位不同：满';
    else msg = '里面有 ' + bin(s.wr) + ' − ' + bin(s.rd) + ' = ' + f.n + ' 个';
    text(424, 108, msg, 14.5, cls, { 'font-weight': 700, 'text-anchor': 'start' });
    text(424, 134, 'in_ready = ' + (f.full ? 0 : 1) + '   out_valid = ' + (f.empty ? 0 : 1), 13, 'f-ink2 mono', { 'text-anchor': 'start' });
    pic.textContent = ''; pic.appendChild(g);
    note.textContent = say;
  }
  reset(); paint();
};
window.LAB_WIDGETS.fiforing.model = {
  init: function () { return { wr: 0, rd: 0, mem: [0, 0, 0, 0] }; },
  flags: function (s) { return { empty: s.wr === s.rd, full: (s.wr & 3) === (s.rd & 3) && s.wr >> 2 !== s.rd >> 2, n: (s.wr - s.rd + 8) & 7 }; },
  edge: function (s, w, d, r) {
    var f = this.flags(s), mem = s.mem.slice(), wr = s.wr, rd = s.rd;
    if (w && !f.full) { mem[wr & 3] = d; wr = (wr + 1) & 7; }
    if (r && !f.empty) rd = (rd + 1) & 7;
    return { wr: wr, rd: rd, mem: mem };
  }
};
