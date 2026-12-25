/* 状态机走一走：按一下按钮就过一个时钟周期。上面那张状态图里亮出当前状态和刚走过的箭头，下面像波形一样记下每个周期。
   数据来自仿真：<script id="fsm-NAME">，由 @gen fsm_table 产生；参数 data=fsm-NAME。
   数据的样子：{fig, start, inputs:[[键, 按钮上的字]…], in: 输入的名字, out: "输出1 输出2", next:{状态:{键:下一个}}, bits:{状态:"0 1"}} */
window.LAB_WIDGETS.fsmplay = function (el, args) {
  'use strict';
  var h = LAB.h, D = JSON.parse(document.getElementById(args.data).textContent);
  var svg = document.querySelector('#fig-' + D.fig + ' svg'), names = D.out.split(' ');
  var log = [], cur = D.start, MAX = 13;           // log：每过一个周期记一条 {s: 当时的状态, i: 输入}
  var grid = h('div', { style: 'overflow-x:auto' }), say = h('div', { class: 'wnote', 'aria-live': 'polite' });
  function label(k) { return D.inputs.filter(function (p) { return p[0] === k; })[0][1]; }
  function bit(s, k) { return D.bits[s].split(' ')[k]; }
  function row(name, cells) {
    return h('tr', {}, [h('th', { text: name, style: 'white-space:nowrap;padding-right:14px' })].concat(cells.map(function (c) {
      return h('td', { text: c.t, style: 'text-align:center;padding:4px 7px;font:600 12.5px var(--mono);' + (c.st || '') });
    })));
  }
  function paint() {
    var last = log[log.length - 1], edge = last ? last.s + ':' + last.i : null, now = 'background:var(--accent-bg);';
    if (svg) {
      LAB.$$('.fsm-state', svg).forEach(function (g) { g.classList.toggle('on', g.getAttribute('data-state') === cur); });
      LAB.$$('.fsm-edge', svg).forEach(function (g) {
        var on = g.getAttribute('data-edge') === edge;
        g.classList.toggle('on', on);
        g.querySelector('path').setAttribute('marker-end', on ? 'url(#ah-hot)' : 'url(#ah-ink)');
      });
    }
    // 最后一列是“现在这个周期”，输入还没有给
    var view = log.concat([{ s: cur, i: null }]), skip = Math.max(0, view.length - MAX);
    view = view.slice(skip);
    var rows = [
      row('周期', view.map(function (v, k) { return { t: String(skip + k + 1), st: 'color:var(--ink3);font-weight:500;' }; })),
      row(D['in'], view.map(function (v) { return { t: v.i === null ? '?' : v.i, st: v.i === null ? now + 'color:var(--ink3);' : '' }; })),
      row('状态', view.map(function (v) { return { t: v.s, st: v.i === null ? now + 'color:var(--accent-ink);' : '' }; }))
    ].concat(names.map(function (n, j) {
      return row(n, view.map(function (v) { var b = bit(v.s, j); return { t: b, st: (v.i === null ? now : '') + (b === '1' ? 'color:var(--hot);' : 'color:var(--ink3);') }; }));
    }));
    grid.innerHTML = '';
    grid.appendChild(h('table', { class: 'wtable', style: 'width:auto;margin-top:4px' }, rows));
    say.textContent = last ? '上一个周期站在 ' + last.s + '，' + label(last.i) + '；时钟沿之后走到了 ' + cur + '，'
      + names.map(function (n, j) { return n + ' = ' + bit(cur, j); }).join('，') + '。' : '从 ' + D.start + ' 开始。按一个按钮，过一个时钟周期。';
    undo.disabled = !log.length;
  }
  function feed(k) { log.push({ s: cur, i: k }); cur = D.next[cur][k]; }
  var btns = D.inputs.map(function (p) { return h('button', { type: 'button', class: 'b primary', text: p[1], onclick: function () { feed(p[0]); paint(); } }); });
  var undo = h('button', { type: 'button', class: 'b', text: '退回一个周期', onclick: function () { if (log.length) { cur = log.pop().s; paint(); } } });
  var reset = h('button', { type: 'button', class: 'b', text: '复位', onclick: function () { log = []; cur = D.start; paint(); } });
  el.appendChild(h('div', { class: 'wrow' }, btns.concat([undo, reset])));
  el.appendChild(grid);
  el.appendChild(say);
  (args.seq || '').split(',').forEach(function (k) { if (k) feed(k); });      // seq=：一开始先走几步，页面打开就有东西看
  paint();
};
