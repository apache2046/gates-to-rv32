/* 全书地图：每一篇一行，每一章一个圆点。悬停或用键盘选中一章：要先学的变成铜色，学完它就能开始的描蓝边；已学完的是绿色。
   数据在 #course-data：{parts:[{id,no,t}], ch:[{id,no,lb,t,p,k,m,h,n:[先修]}]}。 */
LAB_WIDGETS.skillmap = function (el) {
  'use strict';
  var h = LAB.h, D = JSON.parse(document.getElementById('course-data').textContent), by = {}, next = {};
  D.ch.forEach(function (c) { by[c.id] = c; next[c.id] = []; });
  D.ch.forEach(function (c) { c.n.forEach(function (x) { next[x].push(c.id); }); });
  var W = 860, L = 108, STEP = 76, ROW = 92, R = 15, rows = D.parts.map(function (p) { return D.ch.filter(function (c) { return c.p === p.id; }); });
  var svg = h('svg', { viewBox: '0 0 ' + W + ' ' + (rows.length * ROW + 6), width: '100%', role: 'group', 'aria-label': '全书地图' });
  rows.forEach(function (r, i) { r.forEach(function (c, k) { c.x = L + 26 + k * STEP; c.y = 30 + i * ROW; c.row = i; c.col = k; }); });

  var edges = [], nodes = {};
  var gE = h('g'), gN = h('g');
  D.ch.forEach(function (c) {
    c.n.forEach(function (x) {
      var a = by[x], dx = c.x - a.x, d;
      if (a.row === c.row && c.col === a.col + 1) d = 'M' + (a.x + R) + ' ' + a.y + 'H' + (c.x - R);
      else if (a.row === c.row) d = 'M' + a.x + ' ' + (a.y - R) + 'C' + (a.x + dx * 0.2) + ' ' + (a.y - 34) + ' ' + (c.x - dx * 0.2) + ' ' + (c.y - 34) + ' ' + c.x + ' ' + (c.y - R);
      else d = 'M' + a.x + ' ' + (a.y + R) + 'C' + a.x + ' ' + (a.y + 60) + ' ' + c.x + ' ' + (c.y - 60) + ' ' + c.x + ' ' + (c.y - R);
      var p = h('path', { d: d, class: 'sm-e' + (a.row === c.row && c.col === a.col + 1 ? ' near' : '') });
      gE.appendChild(p); edges.push({ a: x, b: c.id, el: p });
    });
  });
  D.parts.forEach(function (p, i) {
    gN.appendChild(h('text', { x: 0, y: 26 + i * ROW, class: 'sm-no', text: '第' + p.no + '篇' }));
    var two = p.t.length > 8 && p.t.match(/^(.{2,6}?) ?((?:与|到).+)$/);                 // 太长的篇名分两行，不要碰到第一个圆点
    (two ? [two[1], two[2]] : [p.t]).forEach(function (t, k) { gN.appendChild(h('text', { x: 0, y: 44 + i * ROW + k * 17, class: 'sm-part', text: t })); });
  });
  D.ch.forEach(function (c) {
    var g = h(c.h ? 'a' : 'g', {}), box = h('g', { class: 'sm-n' + (c.k === 'project' ? ' proj' : '') + (c.h ? '' : ' off'), tabindex: c.h ? '0' : null, role: c.h ? 'link' : null, 'aria-label': c.lb + ' ' + c.t });
    if (c.k === 'project') box.appendChild(h('rect', { x: c.x - R, y: c.y - R, width: 2 * R, height: 2 * R, rx: 7 })); else box.appendChild(h('circle', { cx: c.x, cy: c.y, r: R }));
    box.appendChild(h('text', { x: c.x, y: c.y + 4.5, class: 'sm-id', text: c.no }));
    c.s.forEach(function (t, k) { box.appendChild(h('text', { x: c.x, y: c.y + R + 15 + k * 14, class: 'sm-t', text: t })); });
    function on() { show(c.id); }
    box.addEventListener('mouseenter', on); box.addEventListener('focus', on);
    box.addEventListener('mouseleave', off); box.addEventListener('blur', off);
    if (c.h) { box.addEventListener('click', function () { location.href = c.h; }); box.addEventListener('keydown', function (e) { if (e.key === 'Enter') location.href = c.h; }); }
    nodes[c.id] = box; gN.appendChild(box);
  });
  function above(id) { var seen = {}, todo = [id]; while (todo.length) by[todo.pop()].n.forEach(function (x) { if (!seen[x]) { seen[x] = 1; todo.push(x); } }); return seen; }
  function hours(m) { return m >= 600 ? String(Math.round(m / 60)) : (m / 60).toFixed(1).replace('.0', ''); }
  function show(id) {
    var up = above(id), ids = Object.keys(up), left = ids.filter(function (x) { return !LAB.done[x]; }), m = 0;
    left.forEach(function (x) { m += by[x].m; });
    svg.classList.add('pick');
    Object.keys(nodes).forEach(function (k) { nodes[k].classList.toggle('me', k === id); nodes[k].classList.toggle('up', !!up[k]); nodes[k].classList.toggle('dn', next[id].indexOf(k) >= 0); });
    edges.forEach(function (e) { e.el.classList.toggle('up', !!up[e.a] && (!!up[e.b] || e.b === id)); e.el.classList.toggle('dn', e.a === id); });
    var c = by[id];
    info.innerHTML = '';
    info.appendChild(h('b', { text: c.lb + '　' + c.t }));
    info.appendChild(document.createTextNode('　约 ' + hours(c.m) + ' 小时。' + (!ids.length ? '不需要任何基础。' :
      left.length ? '直接先修：' + c.n.map(function (x) { return by[x].t; }).join('、') + '。从现在算起，前面还有 ' + left.length + ' 章，约 ' + hours(m) + ' 小时。' : '要先学的都学完了，可以开始。')));
  }
  function off() {
    svg.classList.remove('pick');
    Object.keys(nodes).forEach(function (k) { nodes[k].classList.remove('me', 'up', 'dn'); }); edges.forEach(function (e) { e.el.classList.remove('up', 'dn'); });
    idle();
  }
  function idle() {
    var n = D.ch.filter(function (c) { return LAB.done[c.id]; }).length, m = 0, left = 0;
    D.ch.forEach(function (c) { m += c.m; if (!LAB.done[c.id]) left += c.m; });
    var ready = D.ch.filter(function (c) { return !LAB.done[c.id] && c.h && c.n.every(function (x) { return LAB.done[x]; }); }).slice(0, 4);
    info.textContent = (n ? '已学完 ' + n + ' / ' + D.ch.length + '，还剩约 ' + hours(left) + ' 小时。' : '共 ' + D.ch.length + ' 站，读加做实验约 ' + hours(m) + ' 小时。') +
      (n && ready.length ? '现在可以学：' + ready.map(function (c) { return c.t; }).join('、') + '。' : '把鼠标放在一章上，看它需要先学什么。');
  }
  function paint() { D.ch.forEach(function (c) { nodes[c.id].classList.toggle('done', !!LAB.done[c.id]); }); idle(); }
  svg.appendChild(gE); svg.appendChild(gN);
  var info = h('div', { class: 'wnote sm-info', 'aria-live': 'polite' });
  el.appendChild(info); el.appendChild(svg);
  el.appendChild(h('div', { class: 'sm-key hint' }, [h('span', { class: 'k0' }), '一章', h('span', { class: 'k1' }), '项目', h('span', { class: 'k2' }), '要先学的', h('span', { class: 'k3' }), '学完它就能开始的', h('span', { class: 'k4' }), '已学完']));
  document.addEventListener('lab-progress', paint); paint();
};
