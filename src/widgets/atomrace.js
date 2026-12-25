/* 两个线程往同一个计数器里各加 2 次，由你决定谁走下一步。三种加法：lw / addi / sw，amoadd.w，lr.w / addi / sc.w。
   一颗处理器：换人就是中断，中断会让 lr.w 留下的预约作废（core_sys 和模拟器都是这样）。
   计算在 model 里；全部次序的统计和一份独立写的 Python 逐项对过。 */
window.LAB_WIDGETS.atomrace = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.atomrace.model, mode = 'plain', s, log;
  var tabs = h('div', { class: 'wrow', role: 'group', 'aria-label': '用哪一种加法' }), body = h('div', { class: 'tbl' });
  var row = h('div', { class: 'wrow' }), out = h('div', { class: 'readouts' }), trail = h('div', { class: 'tbl' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  [tabs, body, row, out, trail, note].forEach(function (x) { el.appendChild(x); });
  function btn(text, on, fn, off) { return h('button', { type: 'button', class: 'b' + (on ? ' primary' : ''), text: text, onclick: fn, disabled: off || null, 'aria-pressed': on === undefined ? null : on ? 'true' : 'false' }); }
  function reset(text) { s = M.start(); log = []; paint(text); }
  function step(who) {
    var r = M.step(mode, s, who);
    log.push([who, r.text, s.mem, r.bad]);
    var end = s.left[0] + s.left[1] === 0;
    paint(end ? (s.mem === 4 ? '两个线程都做完了，得到 4，正好。换一种次序再试试。' : '两个线程都做完了：加了 4 次，计数器却只有 ' + s.mem + '。每一步都没有错，错在两个线程的步子插在了一起。')
      : r.note || (s.last !== null && log.length > 1 && log[log.length - 2][0] !== who ? '换人了：每个线程的 t0 都原样留着。' : ''));
  }
  function run(order) { reset(''); order.split('').forEach(function (c) { if (s.left[+c]) step(+c); }); }
  function paint(text) {
    tabs.textContent = ''; row.textContent = ''; out.textContent = ''; body.textContent = ''; trail.textContent = '';
    [['plain', 'lw、addi、sw'], ['amo', 'amoadd.w'], ['lrsc', 'lr.w、addi、sc.w']].forEach(function (m) {
      tabs.appendChild(btn(m[1], mode === m[0], function () { mode = m[0]; reset('从头开始。'); }));
    });
    var tb = h('tbody');
    [0, 1].forEach(function (w) {
      tb.appendChild(h('tr', { style: s.last === w ? 'background:var(--gold-bg)' : '' }, [
        h('td', { text: '线程 ' + 'AB'[w] }), h('td', {}, [h('code', { text: s.left[w] ? M.next(mode, s, w) : '（做完了）' })]),
        h('td', { class: 'c' }, [h('code', { text: s.t0[w] === null ? '—' : String(s.t0[w]) })]), h('td', { class: 'c', text: String(2 - s.left[w]) + ' / 2' })]));
    });
    body.appendChild(h('table', {}, [h('thead', {}, [h('tr', {}, ['', '下一条指令', 't0', '做完几次'].map(function (t, i) { return h('th', { class: i > 1 ? 'c' : '', text: t }); }))]), tb]));
    row.appendChild(btn('A 走一步', undefined, function () { step(0); }, !s.left[0]));
    row.appendChild(btn('B 走一步', undefined, function () { step(1); }, !s.left[1]));
    row.appendChild(btn('重来', undefined, function () { reset('从头开始。'); }));
    if (mode === 'plain') row.appendChild(btn('最糟的次序', undefined, function () { run('011111000001'); }));
    out.appendChild(h('div', { class: 'readout' }, [h('small', { text: '内存里的计数器' }), h('b', { text: String(s.mem) })]));
    if (mode === 'lrsc') out.appendChild(h('div', { class: 'readout' }, [h('small', { text: '预约' }), h('b', { text: s.resv ? '有效' : '没有' })]));
    var all = M.count(mode), total = all[2] + all[3] + all[4];
    out.appendChild(h('div', { class: 'readout' }, [h('small', { text: mode === 'lrsc' ? '任何次序' : '全部 ' + total + ' 种次序' }),
      h('b', { text: mode === 'lrsc' ? '都得到 4' : '得到 2：' + all[2] + '　3：' + all[3] + '　4：' + all[4] })]));
    if (log.length) {
      var head = h('tr', {}, [h('th', { text: '走过的步子' })].concat(log.map(function (x, i) { return h('th', { class: 'c', text: String(i + 1) }); })));
      var rows = [0, 1].map(function (w) {
        return h('tr', {}, [h('td', { text: '线程 ' + 'AB'[w] })].concat(log.map(function (x) {
          return h('td', { class: 'c', style: x[0] === w ? 'background:var(--' + (x[3] ? 'hot' : w ? 'ctl' : 'comb') + '-bg)' : '', text: x[0] === w ? x[1] : '' });
        })));
      });
      rows.push(h('tr', {}, [h('td', { text: '计数器' })].concat(log.map(function (x) { return h('td', { class: 'c', text: String(x[2]) }); }))));
      trail.appendChild(h('table', { style: 'font-size:12px' }, [h('thead', {}, [head]), h('tbody', {}, rows)]));
    }
    trail.style.display = log.length ? '' : 'none';
    note.textContent = text || '';
  }
  reset('先让 A 走一步，再让 B 走完它的六步，最后让 A 走完。计数器会是几？');
};
window.LAB_WIDGETS.atomrace.model = {
  PROG: { plain: ['lw t0', 'addi t0, t0, 1', 'sw t0'], amo: ['amoadd.w'], lrsc: ['lr.w t0', 'addi t0, t0, 1', 'sc.w t0'] },
  start: function () { return { mem: 0, t0: [null, null], at: [0, 0], left: [2, 2], resv: false, last: null }; },
  next: function (mode, s, w) { return this.PROG[mode][s.at[w]]; },
  step: function (mode, s, w) {
    var op = this.PROG[mode][s.at[w]].split(' ')[0], r = { text: op, bad: false, note: '' };
    if (s.last !== w && s.last !== null) s.resv = false;            // 换人就是一次中断，预约作废
    s.last = w;
    if (op === 'lw' || op === 'lr.w') { s.t0[w] = s.mem; s.resv = op === 'lr.w' || s.resv; }
    else if (op === 'addi') s.t0[w] += 1;
    else if (op === 'amoadd.w') s.mem += 1;
    else if (op === 'sw') { r.bad = s.mem !== s.t0[w] - 1; if (r.bad) r.note = '这一次 sw 把计数器从 ' + s.mem + ' 改成了 ' + s.t0[w] + '：别人刚加的被盖掉了。'; s.mem = s.t0[w]; }
    else if (op === 'sc.w') {
      if (!s.resv) { r.bad = true; r.text = 'sc.w 失败'; r.note = '预约已经作废，sc.w 没有写，返回 1；从 lr.w 重新来。'; s.at[w] = 0; return r; }
      s.mem = s.t0[w]; s.resv = false;
    }
    s.at[w]++;
    if (s.at[w] === this.PROG[mode].length) { s.at[w] = 0; s.left[w]--; }
    return r;
  },
  count: function (mode) {                                           // 全部次序里，最后得到 2、3、4 的各有几种
    var res = { 2: 0, 3: 0, 4: 0 }, self = this;
    if (mode === 'lrsc') return res;
    if (this.memo && this.memo[mode]) return this.memo[mode];
    (function go(s) {
      if (s.left[0] + s.left[1] === 0) { res[s.mem]++; return; }
      [0, 1].forEach(function (w) { if (s.left[w]) { var c = JSON.parse(JSON.stringify(s)); self.step(mode, c, w); go(c); } });
    })(this.start());
    this.memo = this.memo || {}; this.memo[mode] = res;
    return res;
  }
};
