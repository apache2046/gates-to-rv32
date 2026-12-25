/* Sv32：一个虚拟地址怎样查两级页表变成物理地址。页表是写死的一小张，规则和特权架构规范一致（A、D 为 0 时报缺页，也就是 Svade）。
   计算在 model 里，和练习 sv32 的参考答案（Python）对过几万个随机地址。地址有 34 位，所以只用乘除，不用移位。 */
window.LAB_WIDGETS.sv32walk = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.sv32walk.model, va = 0x00011234, access = 'r', user = true;
  var X = function (n, w) { var t = n.toString(16); while (t.length < w) t = '0' + t; return '0x' + t; };
  var top = h('div', { class: 'wrow' }), more = h('div', { class: 'wrow' }), fields = h('div', { class: 'tbl' }), steps = h('div', { class: 'tbl' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  var input = h('input', { type: 'text', value: X(va, 8), size: '12', spellcheck: 'false', 'aria-label': '虚拟地址', oninput: function () {
    var v = parseInt(input.value.replace(/_/g, ''), 16);
    if (v >= 0 && v <= 0xffffffff) { va = v; paint(); } else note.textContent = '要一个 32 位的十六进制数。';
  } });
  M.SHOW.forEach(function (x) { more.appendChild(h('button', { type: 'button', class: 'b', text: x[1], onclick: function () { va = x[0]; input.value = X(va, 8); paint(); } })); });
  el.appendChild(top); el.appendChild(more); el.appendChild(fields); el.appendChild(steps); el.appendChild(note);
  function pick(list, get, set) {
    return list.map(function (x) {
      return h('button', { type: 'button', class: 'b' + (get() === x[0] ? ' primary' : ''), 'aria-pressed': get() === x[0] ? 'true' : 'false', text: x[1], onclick: function () { set(x[0]); paint(); } });
    });
  }
  function paint() {
    top.textContent = ''; fields.textContent = ''; steps.textContent = '';
    top.appendChild(h('label', {}, ['虚拟地址 ', input]));
    pick([['r', '读'], ['w', '写'], ['x', '取指']], function () { return access; }, function (v) { access = v; }).forEach(function (b) { top.appendChild(b); });
    pick([[true, 'U 模式'], [false, 'S 模式']], function () { return user; }, function (v) { user = v; }).forEach(function (b) { top.appendChild(b); });
    var r = M.walk(va, access, user), f = [Math.floor(va / 4194304), Math.floor(va / 4096) % 1024, va % 4096];
    fields.appendChild(h('table', {}, [h('thead', {}, [h('tr', {}, ['VPN[1]：第 31 – 22 位', 'VPN[0]：第 21 – 12 位', '页内偏移：第 11 – 0 位'].map(function (t) { return h('th', { class: 'c', text: t }); }))]),
      h('tbody', {}, [h('tr', {}, f.map(function (v, i) {
        return h('td', { class: 'c', style: 'background:var(--' + ['ctl', 'seq', 'data'][i] + '-bg)' }, [h('code', { text: X(v, 3) + '（' + v + '）' })]);
      }))])]));
    var tb = h('tbody');
    r.steps.forEach(function (p, i) {
      var N = 'white-space:nowrap';
      tb.appendChild(h('tr', {}, [h('td', { style: N, text: i ? '第二级' : '第一级' }), h('td', {}, [h('code', { style: N, text: X(p.table, 9) + ' + 4 × ' + p.index })]),
        h('td', {}, [h('code', { style: N, text: X(p.pte, 8) })]), h('td', {}, [h('code', { style: N, text: M.flags(p.pte) })]), h('td', { text: p.what })]));
    });
    steps.appendChild(h('table', {}, [h('thead', {}, [h('tr', {}, ['', '去哪里读', '读到的页表项', '标志', '意思'].map(function (t) { return h('th', { text: t }); }))]), tb]));
    note.textContent = r.pa === null ? '缺页异常（page fault）：' + r.why + '。处理器带着 mcause 或 scause 进内核，由内核决定是补上这一页，还是结束这个进程。'
      : '物理地址 ' + X(r.pa, 9) + '：页号 ' + X(Math.floor(r.pa / 4096), 6) + ' 来自页表，页内偏移原样照抄。' + (r.steps.length === 1 ? '第一级就是叶子，这是一个 4 MiB 的大页，低 22 位都算页内偏移。' : '');
  }
  paint();
};
window.LAB_WIDGETS.sv32walk.model = (function () {
  var V = 1, R = 2, W = 4, X = 8, U = 16, A = 64, D = 128, ROOT = 0x80123, mem = {}, tables = {}, n = 0;
  function small(va, ppn, f) {
    var i = Math.floor(va / 4194304);
    if (!(i in tables)) { tables[i] = 0x90000 + n++; mem[ROOT * 4096 + 4 * i] = tables[i] * 1024 + V; }
    mem[tables[i] * 4096 + 4 * (Math.floor(va / 4096) % 1024)] = ppn * 1024 + f;
  }
  small(0x00010000, 0x80200, V | R | X | U | A);
  small(0x00011000, 0x80377, V | R | W | U | A | D);
  small(0x00013000, 0x80400, V | R | W | U | A);
  small(0xc0000000, 0x80000, V | R | W | X | A | D);
  mem[ROOT * 4096 + 4 * 256] = 0x80400 * 1024 + (V | R | W | X | U | A | D);
  return {
    ROOT: ROOT, mem: mem,
    SHOW: [[0x00010abc, '代码页'], [0x00011234, '数据页'], [0x00013000, '还没写过的页'], [0x40123454, '4 MiB 大页'], [0xc0000120, '内核的页'], [0x00020000, '没有映射']],
    flags: function (p) { return 'DAGUXWRV'.split('').map(function (c, i) { return Math.floor(p / (1 << (7 - i))) % 2 ? c : '-'; }).join(''); },
    walk: function (va, access, user) {
      var table = ROOT * 4096, steps = [], size = 4194304;
      for (var level = 1; level >= 0; level--, size = 4096) {
        var index = Math.floor(va / size) % 1024, at = table + 4 * index, pte = mem[at] || 0, f = pte % 1024, ppn = Math.floor(pte / 1024), step = { table: table, index: index, at: at, pte: pte, what: '' };
        steps.push(step);
        if (!(f & V) || ((f & W) && !(f & R))) { step.what = '无效'; return { pa: null, why: '页表项的 V 位是 0，这个地址没有映射', steps: steps }; }
        if (f & (R | X)) {
          step.what = '叶子：物理页 ' + '0x' + ppn.toString(16);
          var bad = !(f & U) === user ? (user ? '用户态不能碰内核的页（U = 0）' : 'S 模式不能碰用户的页（U = 1，而 SUM = 0）')
            : !(f & { r: R, w: W, x: X }[access]) ? '这一页不许' + { r: '读', w: '写', x: '执行' }[access]
            : level === 1 && ppn % 1024 ? '大页的物理页号没有对齐到 4 MiB'
            : !(f & A) ? 'A = 0，还没有用过' : access === 'w' && !(f & D) ? 'D = 0，第一次写这一页，要由内核记一笔' : '';
          return bad ? { pa: null, why: bad, steps: steps } : { pa: ppn * 4096 + va % size, why: '', steps: steps };
        }
        step.what = '指向第二级页表，在物理页 0x' + ppn.toString(16);
        table = ppn * 4096;
      }
      return { pa: null, why: '第二级还不是叶子', steps: steps };
    }
  };
})();
