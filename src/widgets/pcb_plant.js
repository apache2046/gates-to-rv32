// 网页里的电路板工厂：对调工序、少做一道、钻偏、多蚀刻一会儿，看板子变成什么样，检查报告怎么说。
// 十二道工序照 pcb/basics/factory.py 逐句改写，pcb/basics/jscheck.py 用 node 比对几十种做法的结果。
(function () {
  'use strict';
  var P = window.PCB, SIDES = ['T', 'B'], FOIL = 17.5, SEED = 8, SIDEWAYS = 1 / 3;
  var ORDER = ['开料', '钻孔', '沉铜', '线路', '图形电镀', '退膜', '蚀刻', '退锡', '阻焊', '字符', '沉金', '锣边'];
  function both(f) { return { T: f('T'), B: f('B') }; }
  function fresh(b) {
    b.body = P.blank(b.S);
    ['cu', 'film', 'tin', 'mask', 'silk', 'gold'].forEach(function (k) { b[k] = both(function () { return P.blank(b.S); }); });
    b.um = { T: 0, B: 0 }; b.holes = [];
  }
  function board(art) {
    var L = art.layers, c = art.copper, b = { S: art.S, art: art, want: { T: L[c[0]], B: L[c[c.length - 1]] }, open: { T: L['SolderMask,Top'], B: L['SolderMask,Bot'] }, words: { T: L['Legend,Top'], B: P.blank(art.S) }, shape: L.Profile };
    fresh(b); return b;
  }
  function all(b) { var o = [b.body]; ['cu', 'film', 'tin', 'mask', 'silk', 'gold'].forEach(function (k) { o.push(b[k].T, b[k].B); }); return o; }
  function mouth(b, q, cover) {
    return SIDES.some(function (s) {
      return [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [.7, .7], [-.7, .7], [.7, -.7], [-.7, -.7]].some(function (u) { return !cover[s][P.pixel(b.S, q.x + u[0] * q.d * .4, q.y + u[1] * q.d * .4)]; });
    });
  }
  var DO = {
    '开料': function (b) { fresh(b); b.body = P.blank(b.S, 1); SIDES.forEach(function (s) { b.cu[s] = P.blank(b.S, 1); b.um[s] = FOIL; }); },
    '钻孔': function (b, o) {
      if (!P.any(b.body)) return;
      b.art.holes.forEach(function (q) { b.holes.push({ x: q[0] + o.dx, y: q[1] + (o.dy || 0), d: q[2], wall: 0 }); });
      all(b).forEach(function (a) { b.holes.forEach(function (q) { P.fill(b.S, a, P.circle(q.x, q.y, q.d), 0); }); });
    },
    '沉铜': function (b) { SIDES.forEach(function (s) { b.cu[s] = P.or(b.cu[s], P.minus(P.minus(b.body, b.film[s]), b.mask[s])); b.um[s] += SEED; }); b.holes.forEach(function (q) { q.wall = q.wall || 1; }); },
    '线路': function (b) { SIDES.forEach(function (s) { b.film[s] = P.minus(b.body, b.want[s]); }); },
    '图形电镀': function (b) { SIDES.forEach(function (s) { b.tin[s] = P.or(b.tin[s], P.minus(P.minus(b.cu[s], b.film[s]), b.mask[s])); }); b.holes.forEach(function (q) { if (q.wall === 1 && mouth(b, q, b.film)) q.wall = 2; }); },
    '退膜': function (b) { b.film = both(function () { return P.blank(b.S); }); },
    '蚀刻': function (b, o) {
      SIDES.forEach(function (s) {
        if (o.um < b.um[s]) { b.um[s] -= o.um; return; }
        b.cu[s] = P.and(b.cu[s], P.shrink(b.S, P.or(P.or(P.or(b.film[s], b.tin[s]), b.mask[s]), P.not(b.body)), o.um * SIDEWAYS / 1000));
      });
      var cover = both(function (s) { return P.or(b.film[s], b.mask[s]); });
      b.holes.forEach(function (q) { if (q.wall === 1 && mouth(b, q, cover)) q.wall = 0; });
    },
    '退锡': function (b) { SIDES.forEach(function (s) { b.tin[s] = P.and(b.tin[s], b.mask[s]); }); },
    '阻焊': function (b) { SIDES.forEach(function (s) { b.mask[s] = P.not(b.open[s]); b.silk[s] = P.minus(b.silk[s], b.mask[s]); }); },
    '字符': function (b) { SIDES.forEach(function (s) { b.silk[s] = P.or(b.silk[s], P.and(b.words[s], b.body)); }); },
    '沉金': function (b) { SIDES.forEach(function (s) { b.gold[s] = P.minus(P.minus(P.minus(P.minus(b.cu[s], b.mask[s]), b.silk[s]), b.tin[s]), b.film[s]); }); },
    '锣边': function (b) { b.body = P.and(b.body, b.shape); ['cu', 'film', 'tin', 'mask', 'silk', 'gold'].forEach(function (k) { b[k] = both(function (s) { return P.and(b[k][s], b.shape); }); }); }
  };
  function make(art, order, o) { var b = board(art); order.forEach(function (n) { DO[n](b, o); }); return b; }
  function test(b) {
    return P.check(b.S, [b.cu.T, b.cu.B], b.holes.filter(function (q) { return q.wall; }).map(function (q) { return [q.x, q.y, q.d]; }), b.art.points, both(function (s) { return P.or(P.or(b.mask[s], b.silk[s]), b.film[s]); }));
  }
  function look(b) {
    var out = [], S = b.S, px = 1.5 / S.res;
    function area(what, text) { var a = P.area(S, what('T')) + P.area(S, what('B')); if (a > 0.05) out.push(text.replace('{}', a.toFixed(1))); }
    area(function (s) { return P.minus(b.cu[s], P.grow(S, b.want[s], px)); }, '铜没有蚀刻干净，多出来 {} mm²');
    area(function (s) { return P.minus(P.and(P.shrink(S, b.want[s], 0.02 + px), b.body), b.cu[s]); }, '铜被啃掉太多，边上缩进去不止 0.02 mm，一共少了 {} mm²');
    var broken = b.holes.filter(function (q) { return SIDES.some(function (s) { return P.around(S, q.x, q.y, q.d).some(function (i) { return !b.cu[s][i]; }); }); }).length;
    if (broken) out.push(b.holes.length + ' 个孔里有 ' + broken + ' 个钻到了焊盘边上，铜环缺了口');
    area(function (s) { return P.and(b.tin[s], b.mask[s]); }, '阻焊下面压着 {} mm² 的锡，以后一焊接就化');
    area(function (s) { return P.minus(P.and(b.words[s], b.body), b.silk[s]); }, '字少了 {} mm²');
    area(function (s) { return P.minus(P.minus(P.and(b.cu[s], b.open[s]), b.gold[s]), b.silk[s]); }, '焊盘上有 {} mm² 没有盖上金');
    area(function (s) { return P.minus(b.gold[s], P.grow(S, b.open[s], px)); }, '金镀到了不该有的地方，{} mm²');
    var rest = P.area(S, P.minus(b.body, b.shape));
    if (rest > 0) out.push('还连着 ' + rest.toFixed(1) + ' mm² 的边角料，没有沿外形铣下来');
    return out;
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pcb_plant = function (el) {
    var h = LAB.h, art = null, order = ORDER.map(function (n) { return { n: n, on: true }; }), o = { dx: 0, um: 30 }, upto = 12, wait = 0;
    var list = h('div', { style: 'display:grid;gap:3px', role: 'list', 'aria-label': '工序，从上往下做' }), cv = h('canvas', { style: 'width:100%;height:auto;display:block;border-radius:8px', role: 'img', 'aria-label': '做到这一步，从正面看板子的样子' }), rep = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:7.5em;line-height:1.7' }), when = h('b', {});
    function slider(label, min, max, step, get, set, fmt) {
      var b = h('b', {}), r = h('input', { type: 'range', min: min, max: max, step: step, 'aria-label': label, oninput: function () { set(+r.value); b.textContent = fmt(get()); later(); } });
      return { el: h('label', {}, [label, r, b]), show: function () { r.value = get(); b.textContent = fmt(get()); } };
    }
    var ctl = [slider('钻孔往右偏', 0, 0.6, 0.05, function () { return o.dx; }, function (v) { o.dx = v; }, function (v) { return v.toFixed(2) + ' mm'; }),
      slider('蚀刻多深', 10, 400, 5, function () { return o.um; }, function (v) { o.um = v; }, function (v) { return v + ' µm'; })];
    var step = h('input', { type: 'range', min: 1, max: 12, step: 1, 'aria-label': '看做到第几道', oninput: function () { upto = +step.value; later(); } });
    var back = h('button', { class: 'b', type: 'button', onclick: function () { order = ORDER.map(function (n) { return { n: n, on: true }; }); o.dx = 0; o.um = 30; upto = 12; rows(); later(); } }, ['恢复正常']);
    el.appendChild(h('div', { style: 'display:grid;grid-template-columns:236px minmax(0,1fr);gap:18px;align-items:start' }, [h('div', {}, [list]), h('div', {}, [cv, h('div', { class: 'wrow' }, [h('label', {}, ['看做到', step, when])]), h('div', { class: 'wrow' }, ctl.map(function (c) { return c.el; }).concat(back)), rep])]));
    function rows() {
      list.textContent = '';
      order.forEach(function (it, k) {
        function swap(d) { return function () { var t = order[k]; order[k] = order[k + d]; order[k + d] = t; rows(); later(); }; }
        var btn = function (s, name, f, off) { var b = h('button', { class: 'b', type: 'button', 'aria-label': it.n + name, onclick: f, style: 'padding:1px 7px' }, [s]); b.disabled = off; return b; };
        var box = h('input', { type: 'checkbox', 'aria-label': it.n + '做不做', onchange: function () { it.on = box.checked; rows(); later(); } }); box.checked = it.on;
        list.appendChild(h('div', { role: 'listitem', style: 'display:grid;grid-template-columns:20px 20px 1fr auto auto;gap:5px;align-items:center;font-size:14.5px;' + (it.on ? '' : 'opacity:.5;text-decoration:line-through') }, [h('small', { class: 'hint' }, [String(k + 1)]), box, h('span', {}, [it.n]), btn('↑', '往前挪', swap(-1), k === 0), btn('↓', '往后挪', swap(1), k === order.length - 1)]));
      });
    }
    function later() { ctl.forEach(function (c) { c.show(); }); step.value = upto; when.textContent = '第 ' + upto + ' 道：' + order[upto - 1].n; clearTimeout(wait); wait = setTimeout(draw, 30); }
    var INK = [[43, 47, 54], [217, 197, 138], [201, 113, 63], [198, 202, 208], [74, 127, 208], [47, 125, 85], [31, 154, 99], [232, 178, 58], [244, 246, 248], [214, 40, 60]];
    function paint(b, r) {
      var S = b.S, c = cv.getContext('2d'), im, i, k, q, bad = {}, L = r.cu.lab[0];
      cv.width = S.W; cv.height = S.H; im = c.createImageData(S.W, S.H);
      r.shorts.forEach(function (s) { bad[s.root] = 1; });
      var full = r.shorts.length && r.shorts[0].nets.length < 9;                          // 全板短路时就不用标了，整块都是
      for (i = 0; i < b.body.length; i++) {
        k = !b.body[i] ? 0 : 1;
        if (b.cu.T[i]) k = 2; if (b.tin.T[i]) k = 3; if (b.film.T[i]) k = 4;
        if (b.mask.T[i]) k = b.cu.T[i] ? 6 : 5;
        if (b.gold.T[i]) k = 7; if (b.silk.T[i]) k = 8;
        if (full && L[i] >= 0 && k !== 8 && bad[r.cu.root(L[i])]) k = 9;
        q = INK[k]; im.data[4 * i] = q[0]; im.data[4 * i + 1] = q[1]; im.data[4 * i + 2] = q[2]; im.data[4 * i + 3] = 255;
      }
      c.putImageData(im, 0, 0);
      if (upto === 12) { c.lineWidth = 5; c.strokeStyle = '#ff3b57'; Object.keys(r.opens).forEach(function (net) { if (Object.keys(r.opens).length > 8) return; b.art.points.forEach(function (p) { if (p[0] === net && !p[8]) { c.beginPath(); c.arc(p[2] * S.res, (S.h - p[3]) * S.res, 34, 0, 7); c.stroke(); } }); }); }
    }
    function draw() {
      if (!art) return;
      var names = order.slice(0, upto).filter(function (it) { return it.on; }).map(function (it) { return it.n; }), b = make(art, names, o), r = test(b);
      paint(b, r);
      rep.textContent = '';
      function say(s, bad) { rep.appendChild(h('div', { style: bad ? 'color:var(--hot)' : 'color:var(--mem)' }, [s])); }
      if (upto < 12) { rep.appendChild(h('div', { class: 'hint' }, ['做完全部十二道才送去检查。把上面的滑块拉到头。'])); return; }
      var seen = look(b), nets = Object.keys(r.opens);
      seen.forEach(function (s) { say('外观　' + s, true); });
      if (!seen.length) say('外观　和图纸一样', false);
      if (nets.length) say('断路　' + nets.length + ' 个网络：' + nets.slice(0, 4).join('、') + (nets.length > 4 ? ' 等' : '') + (nets.length < 9 ? '。圈出来的焊盘本来都该通' : ''), true);
      r.shorts.forEach(function (s) { say('短路　' + (s.nets.length > 8 ? '全部 ' + s.nets.length + ' 个网络连成一片' : s.nets.join('、') + ' 连在一起，标成红色'), true); });
      if (r.blind.length) say('碰不到　' + r.blind.length + ' 个点：探针下面是盖着的东西，不是铜', true);
      if (!nets.length && !r.shorts.length && !r.blind.length) say('电气测试　通过，' + r.points + ' 个探针点', false);
    }
    rows(); later();
    P.load('count4').then(function (d) { art = d; draw(); }, function () { rep.textContent = P.OLD; });
  };
  window.LAB_WIDGETS.pcb_plant.model = { order: ORDER, make: make, test: test, look: look };
})();
