/* AXI4 burst 计算器：起始地址、拍数、每拍字节数、类型、总线宽度 → 每一拍的地址、用到哪几个字节，合不合规矩。
   计算在 model 里，公式照 IHI 0022 H.c 的 A3.4.1；和一份独立写的 Python 对过几万组。 */
window.LAB_WIDGETS.busburst = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.busburst.model;
  var c = { addr: 0x38, beats: 4, size: 2, type: 2, bus: 4 };
  var EX = [
    ['cache 要的字先来', { addr: 0x38, beats: 4, size: 2, type: 2, bus: 4 }],
    ['跨过 4 KB', { addr: 0xff0, beats: 12, size: 2, type: 1, bus: 4 }],
    ['从半路开始', { addr: 0x103, beats: 3, size: 2, type: 1, bus: 4 }],
    ['窄的走宽的', { addr: 0x204, beats: 5, size: 1, type: 1, bus: 8 }],
    ['往 FIFO 里灌', { addr: 0x40, beats: 8, size: 2, type: 0, bus: 4 }]
  ];
  var addr = h('input', { type: 'text', size: 8, spellcheck: 'false', 'aria-label': '起始地址，十六进制' });
  addr.addEventListener('input', function () { var v = parseInt(addr.value.replace(/_/g, ''), 16); if (!isNaN(v) && v >= 0 && v <= 0xffffffff) { c.addr = v; paint(true); } });
  var beats = h('input', { type: 'number', min: 1, max: 256, 'aria-label': '拍数' });
  beats.addEventListener('input', function () { var v = parseInt(beats.value, 10); if (v >= 1 && v <= 256) { c.beats = v; paint(true); } });
  function seg(key, items) {
    var s = h('span', { class: 'seg' });
    items.forEach(function (it) { s.appendChild(h('button', { type: 'button', text: it[1], 'data-v': it[0], onclick: function () { c[key] = it[0]; paint(); } })); });
    s.key = key;
    return s;
  }
  var segs = [seg('type', [[1, 'INCR'], [2, 'WRAP'], [0, 'FIXED']]), seg('size', [[0, '1'], [1, '2'], [2, '4'], [3, '8']]), seg('bus', [[4, '32 位'], [8, '64 位']])];
  var ex = h('span', { style: 'display:inline-flex;flex-wrap:wrap;gap:6px' });
  EX.forEach(function (e) { ex.appendChild(h('button', { type: 'button', class: 'b', text: e[0], onclick: function () { for (var k in e[1]) c[k] = e[1][k]; paint(); } })); });
  var out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), tbl = h('div', { class: 'tbl' });
  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '试几个：' }), ex]));
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['起始地址 0x', addr]), h('label', {}, ['拍数', beats]), h('label', {}, ['每拍字节', segs[1]])]));
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['类型', segs[0]]), h('label', {}, ['数据总线', segs[2]])]));
  el.appendChild(out);
  el.appendChild(note);
  el.appendChild(tbl);

  function hex(v, n) { var s = v.toString(16); while (s.length < n) s = '0' + s; return s; }
  function paint(typing) {
    if (!typing) { addr.value = hex(c.addr, 4); beats.value = c.beats; }
    segs.forEach(function (s) { Array.prototype.forEach.call(s.children, function (b) { var on = +b.getAttribute('data-v') === c[s.key]; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on ? 'true' : 'false'); }); });
    var r = M.run(c), bad = M.check(c);
    out.textContent = '';
    [['axlen', '拍数 − 1', hex(c.beats - 1, 2)], ['axsize', '每拍 2 的几次方个字节', c.size.toString(2).padStart(3, '0')], ['axburst', '类型', c.type.toString(2).padStart(2, '0')],
      ['搬了几个字节', '', String(r.reduce(function (n, b) { return n + b.hi - b.lo + 1; }, 0))]].forEach(function (x) {
      out.appendChild(h('div', { class: 'readout' }, [h('small', { text: x[0] + (x[1] ? '：' + x[1] : '') }), h('b', { text: x[2] })]));
    });
    note.style.color = bad.length ? 'var(--hot)' : '';
    note.textContent = bad.length ? '不合规矩：' + bad.join('；') + '。' : '合规矩。' + M.explain(c);
    tbl.textContent = '';
    var t = h('table'), hr = h('tr', {}, [h('th', { text: '第几拍' }), h('th', { text: '地址' })]);
    for (var i = c.bus - 1; i >= 0; i--) hr.appendChild(h('th', { class: 'c', text: '字节 ' + i }));
    t.appendChild(h('thead', {}, [hr]));
    var body = h('tbody'), shown = 0;
    r.forEach(function (b, k) {
      if (r.length > 16 && k >= 8 && k < r.length - 4) { if (!shown++) body.appendChild(h('tr', {}, [h('td', { text: '…' }), h('td', { text: '…' })])); return; }
      var cross = Math.floor(b.addr / 4096) !== Math.floor(c.addr / 4096);
      var tr = h('tr', {}, [h('td', { text: String(k + 1) }), h('td', {}, [h('code', { text: '0x' + hex(b.addr, 4), style: cross ? 'background:var(--hot-bg);color:var(--hot)' : '' })])]);
      for (var i = c.bus - 1; i >= 0; i--) {
        var on = i >= b.lo && i <= b.hi;
        tr.appendChild(h('td', { class: 'c', style: on ? 'background:var(--data-bg)' : '' }, [on ? h('code', { text: hex(b.addr - b.addr % c.bus + i, 4) }) : '–']));
      }
      body.appendChild(tr);
    });
    t.appendChild(body);
    tbl.appendChild(t);
  }
  paint();
};
window.LAB_WIDGETS.busburst.model = {
  /* 每一拍：addr 总线上隐含的地址，lo … hi 用到的字节通道 */
  run: function (c) {
    var n = Math.pow(2, c.size), total = n * c.beats, aligned = Math.floor(c.addr / n) * n, low = Math.floor(c.addr / total) * total, out = [], a = c.addr;
    for (var k = 0; k < c.beats; k++) {
      var lane = a % c.bus, top = (k === 0 || c.type === 0 ? aligned + n - 1 : a + n - 1) % c.bus;
      if (n > c.bus) { lane = 0; top = c.bus - 1; }
      out.push({ addr: a, lo: lane, hi: top });
      if (c.type === 1) a = aligned + (k + 1) * n;
      else if (c.type === 2) { a = a + n; if (a === low + total) a = low; }
    }
    return out;
  },
  check: function (c) {
    var n = Math.pow(2, c.size), bad = [], last = Math.floor(c.addr / n) * n + n * c.beats - 1;
    if (n > c.bus) bad.push('每拍 ' + n + ' 个字节，比数据总线还宽');
    if (c.type !== 1 && c.beats > 16) bad.push('只有 INCR 可以超过 16 拍');
    if (c.type === 2 && [2, 4, 8, 16].indexOf(c.beats) < 0) bad.push('WRAP 只能是 2、4、8、16 拍');
    if (c.type === 2 && c.addr % n) bad.push('WRAP 的起始地址要按每拍的字节数对齐');
    if (c.type === 1 && Math.floor(last / 4096) !== Math.floor(c.addr / 4096)) bad.push('跨过了 4 KB 边界，最后一个字节在 0x' + last.toString(16));
    return bad;
  },
  explain: function (c) {
    var n = Math.pow(2, c.size), total = n * c.beats;
    if (c.type === 0) return '每一拍都是同一个地址，适合往 FIFO 的数据口里灌。';
    if (c.type === 2) return '地址在 0x' + (Math.floor(c.addr / total) * total).toString(16) + ' 起的 ' + total + ' 个字节里打转，要的那个字第一个到。';
    if (c.addr % n) return '第一拍从半路开始，只用到后面几个字节；从第二拍起就对齐了。';
    if (n < c.bus) return '每拍比总线窄，用到的字节轮流换位置。';
    return '地址每拍加 ' + n + '。';
  }
};
