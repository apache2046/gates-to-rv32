/* 学习计划：选目标和每周能花的时间，把要学的章（含全部先修，去掉已学完的）按周排开。数据同 skillmap 的 #course-data。 */
LAB_WIDGETS.planner = function (el) {
  'use strict';
  var h = LAB.h, D = JSON.parse(document.getElementById('course-data').textContent), by = {};
  D.ch.forEach(function (c) { by[c.id] = c; });
  var GOALS = [
    ['write', '能写能验：独立写出并验证一个模块', ['uartcalc', 'bughunt']],
    ['cpu', '做出自己的 RV32I 处理器', ['uartcalc', 'newinsn']],
    ['sys', '让自己的片上系统运行 C 程序，放进 FPGA', ['newinsn', 'game', 'board']],
    ['linux', '让自己的处理器启动 Linux', ['newinsn', 'perf', 'linux']],
    ['chip', '把处理器做成一张可以流片的版图', ['newinsn', 'tinychip']],
    ['device', '弄懂半导体、工艺和封装', ['node', 'analog', 'advpkg']],
    ['board', '设计电路板，做一台自己的小电脑', ['newinsn', 'computer']],
    ['all', '全书', D.ch.map(function (c) { return c.id; })]
  ];
  var st = { goal: LAB.store.get('plan.goal', 'write'), hours: +LAB.store.get('plan.hours', '6') || 6, ex: LAB.store.get('plan.x', '1'), from: LAB.store.get('plan.from', '') };
  function iso(d) { return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); }
  if (!/^\d{4}-\d\d-\d\d$/.test(st.from)) st.from = iso(new Date());
  function closure(ids) { var s = {}, todo = ids.slice(); while (todo.length) { var x = todo.pop(); if (!s[x]) { s[x] = 1; todo = todo.concat(by[x].n); } } return s; }
  function select(value, opts, fn) { var s = h('select', { onchange: function () { fn(s.value); draw(); } }, opts.map(function (o) { var x = h('option', { value: o[0], text: o[1] }); if (o[0] === value) x.selected = true; return x; })); return s; }
  var hrs = h('input', { type: 'range', min: '2', max: '30', step: '1', value: String(st.hours), 'aria-label': '每周小时数' }), hv = h('b', { class: 'mono' });
  hrs.addEventListener('input', function () { st.hours = +hrs.value; LAB.store.set('plan.hours', hrs.value); draw(); });
  var from = h('input', { type: 'date', value: st.from, onchange: function () { if (from.value) { st.from = from.value; LAB.store.set('plan.from', from.value); draw(); } } });
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['目标', select(st.goal, GOALS, function (v) { st.goal = v; LAB.store.set('plan.goal', v); })])]));
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['每周', hrs, hv]), h('label', {}, ['从哪天开始', from]),
    h('label', {}, ['练习', select(st.ex, [['1', '每道都做'], ['0.5', '做一半'], ['0', '只做正文里的实验']], function (v) { st.ex = v; LAB.store.set('plan.x', v); })])]));
  var sum = h('div', { class: 'wnote' }), box = h('div', { class: 'plan' });
  el.appendChild(sum); el.appendChild(box);
  function day(d) { return (d.getMonth() + 1) + ' 月 ' + d.getDate() + ' 日'; }
  function draw() {
    hv.textContent = st.hours + ' 小时';
    var need = closure(GOALS.filter(function (g) { return g[0] === st.goal; })[0][2]);
    var list = D.ch.filter(function (c) { return need[c.id] && !LAB.done[c.id]; }), cap = st.hours * 60, weeks = [], cur = { items: [], used: 0 }, total = 0;
    list.forEach(function (c) {
      var need1 = c.m + c.x * +st.ex, left = need1; total += left;
      while (left > 0.5) {
        var room = cap - cur.used;
        if (room < 10) { weeks.push(cur); cur = { items: [], used: 0 }; continue; }
        var take = Math.min(room, left), whole = take === left;
        cur.items.push({ c: c, more: left < need1 - 0.5, part: !whole, m: take }); cur.used += take; left -= take;
      }
    });
    if (cur.items.length) weeks.push(cur);
    box.innerHTML = '';
    if (!list.length) { sum.textContent = '这条路线上的章都标记为已学完了。换一个目标吧。'; return; }
    var start = new Date(st.from + 'T12:00:00'), end = new Date(start); end.setDate(end.getDate() + weeks.length * 7 - 1);
    sum.innerHTML = '要学 <b>' + list.length + '</b> 章，约 <b>' + Math.round(total / 60) + '</b> 小时，<b>' + weeks.length + '</b> 周，' + end.getFullYear() + ' 年 ' + day(end) + '前后学完。已学完的章不再计入。';
    var tb = h('tbody'), t = h('table', { class: 'wtable' }, [h('thead', {}, [h('tr', {}, [h('th', { text: '周' }), h('th', { text: '起始' }), h('th', { text: '学什么' }), h('th', { text: '小时' })])]), tb]);
    weeks.forEach(function (w, i) {
      var d = new Date(start); d.setDate(d.getDate() + i * 7);
      var cell = h('td');
      w.items.forEach(function (it, k) {
        if (k) cell.appendChild(document.createTextNode('；'));
        var label = it.c.lb + ' ' + it.c.t;
        cell.appendChild(it.c.h ? h('a', { href: it.c.h, text: label }) : h('span', { text: label }));
        if (it.more && !it.part) cell.appendChild(document.createTextNode('（学完）')); else if (it.part) cell.appendChild(document.createTextNode(it.more ? '（继续）' : '（开始）'));
      });
      tb.appendChild(h('tr', {}, [h('td', { class: 'mono', text: String(i + 1) }), h('td', { text: day(d) }), cell, h('td', { class: 'mono', text: (w.used / 60).toFixed(1) })]));
    });
    box.appendChild(t);
  }
  document.addEventListener('lab-progress', draw); draw();
};
