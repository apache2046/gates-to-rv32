/* 处理器、D-cache、内存和 DMA：一步一步地点，看谁手里的是旧的。
   计算在 model 里：cache 只有 A、B 两行，write-back 或 write-through。和一份独立写的 Python 对过几千串随机操作。 */
window.LAB_WIDGETS.cohere = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.cohere.model;
  var s = M.start(true), log = [], timer = null;
  var DEMO = [
    ['① 源还在 cache 里', ['write', 'copy', 'evict', 'readB']],
    ['② cache 里有旧的 B', ['readB', 'write', 'sync', 'readB', 'copy', 'readB']],
    ['③ 目的那一行是脏的', ['write', 'sync', 'writeB', 'copy', 'evict', 'readB']],
    ['正确的做法', ['readB', 'write', 'sync', 'copy', 'readB']]
  ];
  var OPS = [['write', '处理器：A 加 1'], ['writeB', '处理器：B 写成 0'], ['copy', 'DMA：把 A 搬到 B'], ['readB', '处理器：读 B'], ['sync', '写回并作废'], ['evict', '别的数据把 cache 挤满']];
  var mode = h('span', { class: 'seg' });
  [[true, 'write-back'], [false, 'write-through']].forEach(function (m) {
    mode.appendChild(h('button', { type: 'button', text: m[1], 'data-v': m[0] ? '1' : '0', onclick: function () { reset(m[0]); } }));
  });
  var demos = h('span', { style: 'display:inline-flex;flex-wrap:wrap;gap:6px' });
  DEMO.forEach(function (d) { demos.appendChild(h('button', { type: 'button', class: 'b', text: d[0], onclick: function () { play(d[1]); } })); });
  var ops = h('span', { style: 'display:inline-flex;flex-wrap:wrap;gap:6px' });
  OPS.forEach(function (o) { ops.appendChild(h('button', { type: 'button', class: 'b', text: o[1], onclick: function () { stop(); act(o[0]); } })); });
  var tbl = h('div', { class: 'tbl' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), hist = h('ol', { style: 'margin:8px 0 0;padding-left:26px;font-size:14px' });
  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '放一遍：' }), demos]));
  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '自己来：' }), ops]));
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['D-cache', mode]), h('button', { type: 'button', class: 'b', text: '从头来', onclick: function () { reset(s.wb); } })]));
  el.appendChild(tbl);
  el.appendChild(note);
  el.appendChild(hist);

  function stop() { if (timer) { clearInterval(timer); timer = null; } }
  function reset(wb) { stop(); s = M.start(wb); log = []; paint('A 和 B 现在都是 0，cache 是空的。'); }
  function act(op) {
    var r = M.step(s, op);
    log.push(r);
    paint(r.text, r.bad);
  }
  function play(list) {
    var i = 0;
    reset(s.wb);
    act(list[i++]);
    timer = setInterval(function () { if (i >= list.length || !document.body.contains(el)) { stop(); return; } act(list[i++]); }, 1100);
  }
  function cell(c, truth) {
    if (!c) return h('td', { class: 'c', text: '没有' });
    var stale = c.v !== truth;
    return h('td', { class: 'c', style: stale ? 'background:var(--hot-bg)' : c.dirty ? 'background:var(--gold-bg)' : '' }, [h('code', { text: String(c.v) }), (c.dirty ? ' 脏' : '') + (stale ? ' 旧的' : '')]);
  }
  function paint(text, bad) {
    Array.prototype.forEach.call(mode.children, function (b) { var on = (b.getAttribute('data-v') === '1') === s.wb; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    tbl.textContent = '';
    var body = h('tbody');
    ['A', 'B'].forEach(function (n) {
      var stale = s.mem[n] !== s.truth[n];
      body.appendChild(h('tr', {}, [h('td', { text: n === 'A' ? 'A：处理器写，DMA 从这里读' : 'B：DMA 写到这里，处理器读' }), cell(s.cache[n], s.truth[n]),
        h('td', { class: 'c', style: stale ? 'background:var(--hot-bg)' : '' }, [h('code', { text: String(s.mem[n]) }), stale ? ' 旧的' : '']), h('td', { class: 'c' }, [h('code', { text: String(s.truth[n]) })])]));
    });
    tbl.appendChild(h('table', {}, [h('thead', {}, [h('tr', {}, [h('th', { text: '' }), h('th', { class: 'c', text: 'D-cache 里' }), h('th', { class: 'c', text: '内存里' }), h('th', { class: 'c', text: '照程序应当是' })])]), body]));
    note.style.color = bad ? 'var(--hot)' : '';
    note.textContent = text;
    hist.textContent = '';
    log.slice(-8).forEach(function (r) { hist.appendChild(h('li', { text: r.text, style: r.bad ? 'color:var(--hot)' : '' })); });
    hist.setAttribute('start', String(Math.max(1, log.length - 7)));
  }
  reset(true);
};
window.LAB_WIDGETS.cohere.model = {
  start: function (wb) { return { wb: wb, mem: { A: 0, B: 0 }, cache: { A: null, B: null }, truth: { A: 0, B: 0 } }; },
  /* 做一步，返回一句说明；bad = 这一步拿到了旧的数据 */
  step: function (s, op) {
    function put(n, v) {
      s.truth[n] = v;
      if (s.wb) { s.cache[n] = { v: v, dirty: true }; return n + ' = ' + v + '，只写进了 D-cache，内存还不知道。'; }
      s.mem[n] = v;
      if (s.cache[n]) s.cache[n].v = v;
      return n + ' = ' + v + '，马上写到了内存。';
    }
    function flush() {
      var back = [];
      ['A', 'B'].forEach(function (n) { if (s.cache[n] && s.cache[n].dirty) { s.mem[n] = s.cache[n].v; back.push(n + ' = ' + s.cache[n].v); } s.cache[n] = null; });
      return back;
    }
    if (op === 'write') return { text: '处理器写 ' + put('A', s.truth.A + 1), bad: false };
    if (op === 'writeB') return { text: '处理器写 ' + put('B', 0), bad: false };
    if (op === 'copy') {
      var got = s.mem.A, want = s.truth.A;
      s.mem.B = got; s.truth.B = want;
      return { text: 'DMA 从内存读到 A = ' + got + '，写进内存里的 B。' + (got !== want ? '应当是 ' + want + '：新的值还在 cache 里。' : ''), bad: got !== want };
    }
    if (op === 'readB') {
      var hit = !!s.cache.B;
      if (!hit) s.cache.B = { v: s.mem.B, dirty: false };
      var v = s.cache.B.v;
      return { text: '处理器读 B，' + (hit ? '命中' : '没有命中，去内存取') + '，得到 ' + v + '。' + (v !== s.truth.B ? '应当是 ' + s.truth.B + '。' : ''), bad: v !== s.truth.B };
    }
    var was = s.mem.B, back = flush(), hurt = s.mem.B !== s.truth.B && s.mem.B !== was;
    if (op === 'sync') return { text: '写回并作废：' + (back.length ? back.join('，') + ' 写回内存，' : '没有脏的，') + 'cache 清空。' + (hurt ? '可是 B 盖掉了 DMA 写的，应当在 DMA 之前做。' : ''), bad: hurt };
    return { text: '别的数据把这两行挤出去：' + (back.length ? back.join('，') + ' 写回内存。' : '没有脏的，直接扔掉。') + (hurt ? '脏的 B 盖掉了 DMA 写的 ' + was + '。' : ''), bad: hurt };
  }
};
