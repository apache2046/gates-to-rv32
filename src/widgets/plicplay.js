/* PLIC：四个中断源，自己定优先级和门限，举线、认领、完成。规则和 soc/rtl/plic.sv 一样：
   pending <= (pending | (线 & ~busy)) & ~claimed；挑优先级最大的，一样大时编号小的；认领不看门限。
   计算在 model 里，和一份独立写的 Python 对过几千串随机操作。 */
window.LAB_WIDGETS.plicplay = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.plicplay.model;
  var NAME = { 1: 'GPIO', 2: 'SPI', 6: 'PWM', 10: 'UART' }, s = M.start();
  var tbl = h('div', { class: 'tbl' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  var claim = h('button', { type: 'button', class: 'b', text: '处理器：读 claim', onclick: function () {
    var id = M.claim(s);
    paint(id ? '拿到 ' + id + '（' + NAME[id] + '）。它现在是“处理中”，写回编号之前不会再报。' : '拿到 0：没有人在等。');
  } });
  var done = h('button', { type: 'button', class: 'b', text: '处理器：写回编号（complete）', onclick: function () {
    var id = s.stack[s.stack.length - 1];
    if (!id) { paint('现在没有处理到一半的，写回去也不起作用。'); return; }
    M.complete(s, id);
    paint(NAME[id] + ' 处理完了。' + (s.pending[id] ? '可是它的线还举着，PLIC 马上又记了一次：应当先让外设放下手。' : '它可以再来了。'));
  } });
  function step(get, set, lo, hi, label) {
    function b(t, d) { return h('button', { type: 'button', class: 'b', text: t, 'aria-label': label + (d > 0 ? '加 1' : '减 1'), onclick: function () { var v = get() + d; if (v >= lo && v <= hi) { set(v); M.settle(s); paint(label + '改成 ' + v + '。'); } } }); }
    return h('span', { style: 'display:inline-flex;gap:6px;align-items:center' }, [b('−', -1), h('code', { text: String(get()) }), b('+', 1)]);
  }
  var row = h('div', { class: 'wrow' });
  el.appendChild(tbl);
  el.appendChild(row);
  el.appendChild(out);
  el.appendChild(note);
  function paint(text) {
    tbl.textContent = ''; row.textContent = ''; out.textContent = '';
    var best = M.best(s), body = h('tbody');
    M.IDS.forEach(function (id) {
      var line = h('button', { type: 'button', class: 'b' + (s.line[id] ? ' on' : ''), 'aria-pressed': s.line[id] ? 'true' : 'false', text: s.line[id] ? '1：举着' : '0', onclick: function () {
        s.line[id] = !s.line[id]; M.settle(s);
        paint(NAME[id] + (s.line[id] ? ' 举起了线。' + (s.busy[id] ? '它正在处理中，这一次先不记。' : '') : ' 放下了线。' + (s.pending[id] ? '请求已经记下，不会丢。' : '')));
      } });
      var st = s.busy[id] ? '处理中' : s.pending[id] ? '等着' : '空闲';
      body.appendChild(h('tr', { style: id === best ? 'background:var(--gold-bg)' : '' }, [h('td', { text: id + ' 号 ' + NAME[id] }), h('td', { class: 'c' }, [line]),
        h('td', { class: 'c' }, [step(function () { return s.prio[id]; }, function (v) { s.prio[id] = v; }, 0, 7, NAME[id] + ' 的优先级')]), h('td', { class: 'c', text: st, style: s.busy[id] ? 'color:var(--comb)' : '' })]));
    });
    tbl.appendChild(h('table', {}, [h('thead', {}, [h('tr', {}, ['中断源', '外设的线', '优先级', '状态'].map(function (t, i) { return h('th', { class: i ? 'c' : '', text: t }); }))]), body]));
    row.appendChild(h('label', {}, ['threshold ', step(function () { return s.th; }, function (v) { s.th = v; }, 0, 7, 'threshold ')]));
    row.appendChild(claim); row.appendChild(done);
    [['最急的一个', best ? best + '（' + NAME[best] + '）' : '没有'], ['处理器的外部中断线', M.irq(s) ? '1' : '0'], ['正在处理', s.stack.length ? s.stack.map(function (i) { return NAME[i]; }).join(' → ') : '没有']].forEach(function (x) {
      out.appendChild(h('div', { class: 'readout' }, [h('small', { text: x[0] }), h('b', { text: x[1] })]));
    });
    note.textContent = text;
  }
  M.settle(s);
  paint('UART 和 PWM 都在等。处理器会先拿到哪一个？');
};
window.LAB_WIDGETS.plicplay.model = {
  IDS: [1, 2, 6, 10],
  start: function () { return { prio: { 1: 0, 2: 1, 6: 5, 10: 2 }, line: { 1: false, 2: false, 6: true, 10: true }, pending: {}, busy: {}, th: 0, stack: [] }; },
  settle: function (s) { this.IDS.forEach(function (i) { if (s.line[i] && !s.busy[i]) s.pending[i] = true; }); },
  best: function (s) {
    var b = 0, top = 0;
    this.IDS.forEach(function (i) { if (s.pending[i] && s.prio[i] > top) { b = i; top = s.prio[i]; } });
    return b;
  },
  irq: function (s) { var b = this.best(s); return b !== 0 && s.prio[b] > s.th; },
  claim: function (s) {
    var b = this.best(s);
    if (b) { s.pending[b] = false; s.busy[b] = true; s.stack.push(b); }
    return b;
  },
  complete: function (s, id) {
    s.busy[id] = false;
    s.stack = s.stack.filter(function (i) { return i !== id; });
    this.settle(s);
  }
};
