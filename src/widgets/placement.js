/* 摸底测验：十二道题按书里的先后排，答完给出从哪一章开始。每题都有“不确定”：不确定就当不会，比猜对有用。
   数据在 #placement-data：[{ch, lb, t, h, q, o:[正确答案在第一个], w}]。选项的次序按题号固定打乱，刷新不变。 */
LAB_WIDGETS.placement = function (el) {
  'use strict';
  var h = LAB.h, Q = JSON.parse(document.getElementById('placement-data').textContent), ans = {}, i = 0;
  var ORDER = [[1, 0, 2], [2, 1, 0], [1, 2, 0], [0, 2, 1], [2, 0, 1], [1, 0, 2], [1, 2, 0], [2, 1, 0], [0, 1, 2], [1, 0, 2], [2, 0, 1], [1, 2, 0]];
  var box = h('div'); el.appendChild(box);
  function link(q) { var t = q.lb + '《' + q.t + '》'; return q.h ? h('a', { href: q.h, text: t }) : h('span', { text: t }); }
  function ask() {
    box.innerHTML = '';
    if (i >= Q.length) return done();
    var q = Q[i], p = h('p', { class: 'qt' });
    p.innerHTML = (i + 1) + ' / ' + Q.length + '　' + q.q;
    var opts = ORDER[i % ORDER.length].filter(function (k) { return k < q.o.length; }).map(function (k) {
      var b = h('button', { class: 'b opt', type: 'button', onclick: function () { pick(k === 0 ? 1 : 0); } }); b.innerHTML = q.o[k]; return b;
    });
    opts.push(h('button', { class: 'b opt dim', type: 'button', text: '不确定', onclick: function () { pick(0); } }));
    box.appendChild(p); box.appendChild(h('div', { class: 'opts' }, opts));
    if (i) box.appendChild(h('p', { class: 'hint' }, [h('button', { class: 'b', type: 'button', text: '← 上一题', onclick: function () { i--; ask(); } })]));
  }
  function pick(ok) { ans[i] = ok; i++; ask(); }
  function done() {
    var miss = Q.filter(function (q, k) { return !ans[k]; }), n = Q.length - miss.length, p = h('p', { class: 'qt' });
    p.appendChild(document.createTextNode('答对 ' + n + ' / ' + Q.length + '。'));
    if (!miss.length) p.appendChild(document.createTextNode('前六篇的主线你都熟。先花一小时做第 1 章把工具装好，再把每一篇末尾的项目做出来：做得出来的篇可以跳过，做不出来的回去补。'));
    else { p.appendChild(document.createTextNode('建议先做第 1 章装好工具，然后从')); p.appendChild(link(miss[0])); p.appendChild(document.createTextNode('开始细读。')); }
    box.appendChild(p);
    var tb = h('tbody');
    Q.forEach(function (q, k) {
      var c = h('td'), w = h('td'); c.innerHTML = q.o[0]; w.innerHTML = q.w;
      tb.appendChild(h('tr', {}, [h('td', { class: ans[k] ? 'yes' : 'no', text: (ans[k] ? '✓ ' : '✗ ') + (k + 1) }), c, w, h('td', {}, [link(q)])]));
    });
    box.appendChild(h('table', { class: 'wtable place' }, [h('thead', {}, [h('tr', {}, [h('th', { text: '题' }), h('th', { text: '答案' }), h('th', { text: '为什么' }), h('th', { text: '在哪讲' })])]), tb]));
    box.appendChild(h('p', {}, [h('button', { class: 'b', type: 'button', text: '重新测一次', onclick: function () { i = 0; ans = {}; ask(); } })]));
  }
  box.appendChild(h('p', { text: '十二道题，按书里的先后从易到难，大约五分钟。拿不准就选“不确定”，猜对了反而会跳过该学的东西。' }));
  box.appendChild(h('button', { class: 'b primary', type: 'button', text: '开始', onclick: ask }));
};
