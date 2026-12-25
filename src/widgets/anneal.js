/* 自己当一回布局工具：把串口那 94 个单元摆进方格，让线尽量短。网表是真的（fpga/pnr/anneal.py 读的那一份），
   算法也和 anneal.py 一样：随便挑两格对调，变短就留下，变长看温度。 */
window.LAB_WIDGETS.anneal = function (el) {
  'use strict';
  var h = LAB.h, D = JSON.parse(document.getElementById('closure-anneal').textContent), n = D.n, S = D.side, px = 26;
  var grid, pos, of = [], cost, best, temp, timer = null, hist, moves;
  for (var c = 0; c < n; c++) of.push([]);
  D.nets.forEach(function (net, k) { net.forEach(function (c) { of[c].push(k); }); });
  function wire(k) {
    var x0 = 99, x1 = -1, y0 = 99, y1 = -1;
    D.nets[k].forEach(function (c) { var x = pos[c] % S, y = Math.floor(pos[c] / S); x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); });
    return x1 - x0 + y1 - y0;
  }
  function total() { return D.nets.reduce(function (s, _, k) { return s + wire(k); }, 0); }
  function shuffle() {
    stop(); grid = []; pos = [];
    for (var i = 0; i < S * S; i++) grid.push(i < n ? i : -1);
    for (i = grid.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)), t = grid[i]; grid[i] = grid[j]; grid[j] = t; }
    grid.forEach(function (c, g) { if (c >= 0) pos[c] = g; });
    cost = best = total(); temp = 8; moves = 0; hist = [cost]; paint();
  }
  /* 对调两格；force = 手工对调，不问温度 */
  function swap(a, b, force) {
    var ca = grid[a], cb = grid[b], set = {}, old = 0, now = 0;
    if (a === b || (ca < 0 && cb < 0)) return 0;
    if (ca >= 0) of[ca].forEach(function (k) { set[k] = 1; });
    if (cb >= 0) of[cb].forEach(function (k) { set[k] = 1; });
    var ks = Object.keys(set).map(Number);
    ks.forEach(function (k) { old += wire(k); });
    if (ca >= 0) pos[ca] = b;
    if (cb >= 0) pos[cb] = a;
    ks.forEach(function (k) { now += wire(k); });
    var d = now - old;
    if (force || d <= 0 || (temp > 0 && Math.random() < Math.exp(-d / temp))) { grid[a] = cb; grid[b] = ca; cost += d; best = Math.min(best, cost); return d; }
    if (ca >= 0) pos[ca] = a;
    if (cb >= 0) pos[cb] = b;
    return 0;
  }
  function stop() { if (timer) { clearInterval(timer); timer = null; } if (go) go.textContent = '退火'; if (cold) cold.textContent = '只许变好'; }
  function start(hot) {
    if (timer) { stop(); return; }
    if (hot && temp < 0.05) temp = 8;
    if (!hot) temp = 0;
    (hot ? go : cold).textContent = '停';
    var quiet = 0;
    timer = setInterval(function () {
      var before = cost;
      for (var i = 0; i < 6 * n; i++) { swap(Math.floor(Math.random() * S * S), Math.floor(Math.random() * S * S)); moves++; }
      if (temp > 0) temp *= 0.95;
      hist.push(cost); if (hist.length > 160) hist.shift();
      quiet = cost === before ? quiet + 1 : 0;
      if ((temp > 0 && temp < 0.05) || quiet > 25) { if (temp > 0) temp = 0.04; stop(); }
      paint();
    }, 60);
  }
  var go = h('button', { type: 'button', class: 'b', text: '退火', onclick: function () { start(true); } });
  var cold = h('button', { type: 'button', class: 'b', text: '只许变好', onclick: function () { start(false); } });
  var mix = h('button', { type: 'button', class: 'b', text: '重新打乱', onclick: shuffle });
  var W = S * px, svg = h('svg', { viewBox: '0 0 ' + (W + 4) + ' ' + (W + 4), width: W + 4, height: W + 4, role: 'img', 'aria-label': '单元在方格里的位置和连线' });
  var side = h('div', { class: 'readouts' }), curve = h('svg', { viewBox: '0 0 320 120', width: 320, height: 120, role: 'img', 'aria-label': '线长随时间的变化' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), picked = -1;
  el.appendChild(h('div', { class: 'wrow' }, [go, cold, mix, h('span', { class: 'hint', text: '也可以自己来：点一格，再点另一格，对调' })]));
  el.appendChild(h('div', { style: 'display:flex;flex-wrap:wrap;gap:18px;align-items:flex-start' }, [svg, h('div', { style: 'flex:1;min-width:300px' }, [side, curve, note])]));
  function box(k, v) { return h('div', { class: 'readout' }, [h('small', { text: k }), h('b', { text: v })]); }
  function paint() {
    var d = '', at = function (g) { return [2 + (g % S) * px + px / 2, 2 + Math.floor(g / S) * px + px / 2]; };
    svg.textContent = '';
    D.nets.forEach(function (net) { var a = at(pos[net[0]]); net.slice(1).forEach(function (c) { var b = at(pos[c]); d += 'M' + a + 'L' + b; }); });
    svg.appendChild(h('path', { d: d, class: 'b-none s-data', 'stroke-width': 0.9, opacity: 0.5 }));
    grid.forEach(function (c, g) {
      var p = at(g);
      svg.appendChild(h('rect', { x: p[0] - px / 2 + 3, y: p[1] - px / 2 + 3, width: px - 6, height: px - 6, rx: 4, class: g === picked ? 'b-hot' : c >= 0 ? 'b-comb' : 'f-paper', 'stroke-width': c >= 0 ? 0 : 0.8, style: 'cursor:pointer',
        onclick: function () { if (timer) return; if (picked < 0) picked = g; else { var x = swap(picked, g, true); picked = -1; hist.push(cost); note.textContent = x < 0 ? '短了 ' + -x + ' 格。' : x > 0 ? '长了 ' + x + ' 格。' : '没有变化。'; } paint(); } }));
    });
    side.textContent = '';
    side.appendChild(box('总线长', String(cost))); side.appendChild(box('最短到过', String(best))); side.appendChild(box('温度', temp > 0.05 ? temp.toFixed(2) : '0')); side.appendChild(box('试了几次', moves.toLocaleString('en-US').replace(/,/g, ' ')));
    curve.textContent = '';
    var top = Math.max.apply(null, hist), pts = hist.map(function (v, i) { return (4 + i * 312 / Math.max(1, hist.length - 1)).toFixed(1) + ',' + (112 - 104 * v / top).toFixed(1); });
    curve.appendChild(h('path', { d: 'M4,112H316', class: 'b-none s-line', 'stroke-width': 1 }));
    curve.appendChild(h('path', { d: 'M' + pts.join('L'), class: 'b-none s-comb', 'stroke-width': 2 }));
    if (!timer && moves && picked < 0 && !/格。|变化/.test(note.textContent)) note.textContent = '停在 ' + cost + '。再打乱一次，结果又会不一样：这就是种子。';
    if (timer) note.textContent = temp > 0 ? '烫的时候乱跳，凉下来以后只收小的改进。' : '只收变短的对调，很快就卡住了。';
  }
  shuffle();
};
