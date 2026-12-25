/* 手算的例子，一个周期一个周期地翻：六条指令各走到哪一步，重命名表、station、访存队列、ROB 里各有什么，这个周期发生了什么。
   数据由 @gen ooo_data 放进页面：cpu/ooo/labdata.py 从真实的仿真里抄出来的。这里只负责显示，不模拟。 */
window.LAB_WIDGETS.oootab = function (el) {
  'use strict';
  var h = LAB.h, D = JSON.parse(document.getElementById('ooo-hand').textContent), N = D.cycles.length, k = 0;
  var ROLE = { disp: 'ctl', exec: 'comb', mem: 'mem', bus: 'gold', commit: 'seq' };
  el.appendChild(h('style', { text:
    '.otab .bar{display:flex;gap:10px 14px;align-items:center;flex-wrap:wrap}.otab .bar h4{margin:0;font:700 16px var(--font);min-width:7.2em}.otab input[type=range]{flex:1 1 220px;accent-color:var(--accent)}' +
    '.otab .ev{margin:12px 0;padding:0;list-style:none;min-height:5.2em}.otab .ev li{padding:3px 11px;margin:4px 0;border-left:4px solid var(--line);font-size:14.6px}.otab .ev code{font-size:13.2px}' +
    '.otab .g{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px 16px}@media(max-width:700px){.otab .g{grid-template-columns:minmax(0,1fr)}}' +
    '.otab .t{border:1px solid var(--line);border-radius:10px;padding:8px 12px 10px;background:var(--paper);overflow-x:auto}.otab .t h5{margin:0 0 5px;font:700 13.6px var(--font);color:var(--ink2)}' +
    '.otab table{border-collapse:collapse;width:100%;font-size:13.4px}.otab td{height:31px;box-sizing:border-box;padding:3px 8px 3px 0;border-top:1px solid var(--line);white-space:nowrap}.otab tr:first-child td{border-top:0}.otab td.m{font:600 12.8px var(--mono)}' +
    '.otab tr.hi td{background:var(--gold-bg)}.otab .w{color:var(--hot);font-weight:600}.otab .none{color:var(--ink3);font-size:13.2px;padding:3px 0}.otab .st{font-size:13px;color:var(--ink2)}' }));
  var root = h('div', { class: 'otab', tabindex: '0', 'aria-label': '手算的例子。左右方向键换一个周期' });
  var title = h('h4'), prev = h('button', { type: 'button', class: 'b', text: '◀', 'aria-label': '前一个周期', onclick: function () { go(k - 1); } });
  var next = h('button', { type: 'button', class: 'b primary', text: '下一个周期 ▶', onclick: function () { go(k + 1); } });
  var range = h('input', { type: 'range', min: '0', max: String(N - 1), value: '0', 'aria-label': '第几个周期', oninput: function () { go(+range.value); } });
  var ev = h('ul', { class: 'ev', 'aria-live': 'polite' }), grid = h('div', { class: 'g' }), when = h('div', { class: 'st', style: 'margin:0 0 7px', text: '上面是这个周期里发生的事，下面几张表是这个周期开始时的样子。' });
  [h('div', { class: 'bar' }, [title, prev, next, range]), ev, when, grid].forEach(function (n) { root.appendChild(n); });
  el.appendChild(root);
  root.addEventListener('keydown', function (e) {
    if (e.target === range || e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); go(k + 1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); go(k - 1); }
  });

  function go(n) { k = Math.max(0, Math.min(N - 1, n)); paint(); }
  function rich(s) { return s.split('`').map(function (t, i) { return i % 2 ? h('code', { text: t }) : document.createTextNode(t); }); }
  function op(o) { return !o ? h('td', { text: '—' }) : o[0] ? h('td', { class: 'm', text: o[1] }) : h('td', { class: 'w', text: '等 #' + o[1] }); }
  function where(x, t) {
    var d = x.t[0], s = x.t[1], c = x.t[2], r = x.t[3];
    if (t < d) return '还没派遣';
    if (t === d) return '派遣';
    if (t < s) return '等操作数';
    if (t < c) return x.m && t >= x.m ? '等存储器回信' : s === t && /^[ls]w/.test(x.text) ? '算地址' : '在算';
    if (t === c) return /^s[bhw] /.test(x.text) ? '地址和值都齐了' : s === c ? '算，结果上总线' : '结果上总线';
    return t < r ? '算完了，等前面的提交' : t === r ? '提交' : '已经提交';
  }
  function box(name, head, rows, empty, hot) {
    var t = h('table');
    if (rows.length && head) t.appendChild(h('tr', {}, head.map(function (x) { return h('td', { class: 'st', text: x }); })));
    rows.forEach(function (r) { t.appendChild(h('tr', { class: hot[r.id] ? 'hi' : '' }, r.cells)); });
    return h('div', { class: 't' }, [h('h5', { text: name }), rows.length ? t : h('div', { class: 'none', text: empty })]);
  }
  function id(n) { return h('td', { class: 'm', text: '#' + n }); }

  function paint() {
    var c = D.cycles[k], hot = {}, text = {};
    D.insns.forEach(function (x) { text[x.no] = x.text; });
    title.textContent = '第 ' + c.t + ' 个周期';
    range.value = String(k); prev.disabled = k === 0; next.disabled = k === N - 1;
    ev.textContent = '';
    c.ev.forEach(function (e) { hot[e[1]] = 1; ev.appendChild(h('li', { style: 'border-color:var(--' + ROLE[e[0]] + ')' }, rich(e[2]))); });
    if (!c.ev.length) ev.appendChild(h('li', { text: '大家都在等，什么也没有发生。' }));
    grid.textContent = '';
    grid.appendChild(box('六条指令各走到哪一步', null, D.insns.map(function (x) { return { id: x.no, cells: [id(x.no), h('td', { class: 'm', text: x.text }), h('td', { class: 'st', text: where(x, c.t) })] }; }), '', hot));
    grid.appendChild(box('ROB：按程序的次序排，从上面往外提交', ['', '写谁', '结果'], c.rob.map(function (r) { return { id: r[0], cells: [id(r[0]), h('td', { class: 'm', text: r[1] || '存储器' }), r[2] ? h('td', { class: 'm', text: r[1] ? r[3] : '准备好了' }) : h('td', { class: 'st', text: '还没有' })] }; }), '空的', hot));
    grid.appendChild(box('重命名表：最新的值去哪里找', null, c.rat.map(function (r) { return { id: 0, cells: [h('td', { class: 'm', text: r[0] }), h('td', { class: 'm', text: '找 #' + r[1] })] }; }), '都在寄存器堆里', hot));
    var wait = c.rs.map(function (r) { return { id: r[0], cells: [id(r[0]), h('td', { class: 'm', text: text[r[0]] }), op(r[1]), op(r[2])] }; });
    grid.appendChild(box('reservation station：等操作数的', ['', '', '第一个', '第二个'], wait, '空的', hot));
    var mem = c.lsq.map(function (r) {
      var st = r[1] ? (r[4][0] ? '要存 ' + r[4][1] : '要存的值等 #' + r[4][1]) : r[6] ? '取到了' : r[5] ? '请求已经发出去' : '';
      return { id: r[0], cells: [id(r[0]), h('td', { class: 'm', text: text[r[0]] }), r[2] ? h('td', { class: 'm', text: '0x' + r[2].replace(/^0+(?=.)/, '') }) : h('td', { class: 'st', text: '地址还没算' }), h('td', { class: 'st', text: st })] };
    });
    grid.appendChild(box('访存队列', null, mem, '空的', hot));
  }
  go(0);
};
