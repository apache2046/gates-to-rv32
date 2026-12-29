/* 各方的成绩放在一张图上：选一种电路，拖动“最多允许多慢”，看每一方最小能做到多大。
   数据是 asic/hand/gate/data/*.json，由页面里 id=handgate_fronts 的数据块给出：{电路: {name, sides: [名字…], t: [目标 ps…], area: [[每个目标的面积或 null]…]}} */
window.LAB_WIDGETS.handgate_front = function (el, args) {
  var h = LAB.h, NS = 'http://www.w3.org/2000/svg', M = window.LAB_WIDGETS.handgate_front.model;
  var src = document.getElementById('handgate_fronts');
  if (!src) { el.appendChild(h('div', { class: 'wnote', text: '没有找到数据。' })); return; }
  var D = JSON.parse(src.textContent), keys = Object.keys(D), cur = (args || {}).b in D ? args.b : keys[0], at = {};
  keys.forEach(function (k) { at[k] = Math.floor(D[k].t.length / 2); });
  var bar = h('div', { class: 'wrow' }), seg = h('div', { class: 'seg' }), bt = {};
  keys.forEach(function (k) { bt[k] = h('button', { type: 'button', text: D[k].name, onclick: function () { cur = k; draw(); } }); seg.appendChild(bt[k]); });
  bar.appendChild(seg);
  var row = h('div', { class: 'wrow' }), lab = h('label', { text: '最多允许多慢 ' }), sl = h('input', { type: 'range', min: 0, max: 1, step: 1, 'aria-label': '最多允许多慢' }), out = h('b', {});
  sl.addEventListener('input', function () { at[cur] = +sl.value; draw(); });
  lab.appendChild(sl); row.appendChild(lab); row.appendChild(out);
  var art = h('div', { class: 'chart', style: 'margin:6px 0 2px;max-width:760px' }), list = h('div', { class: 'wnote', style: 'color:var(--ink)' }), say = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'color:var(--ink);font-weight:600' });
  [bar, row, art, list, say].forEach(function (x) { el.appendChild(x); });
  function s(tag, a, p, text) { var x = document.createElementNS(NS, tag); for (var k in a) x.setAttribute(k, a[k]); if (text != null) x.textContent = text; p.appendChild(x); return x; }

  function draw() {
    var d = D[cur], i = at[cur], W = 760, H = 330, L = 62, R = 26, T = 26, B = 44;
    keys.forEach(function (k) { bt[k].classList.toggle('on', k === cur); });
    sl.max = d.t.length - 1; sl.value = i; out.textContent = d.t[i].toLocaleString('en-US') + ' ps';
    var all = [].concat.apply([], d.area).filter(function (v) { return v != null; }), top = M.nice(Math.max.apply(null, all)), lo = Math.log(d.t[0]), hi = Math.log(d.t[d.t.length - 1]);
    var X = function (t) { return L + (W - L - R) * (hi > lo ? (Math.log(t) - lo) / (hi - lo) : 0.5); }, Y = function (v) { return T + (H - T - B) * (1 - v / top); };
    art.innerHTML = '';
    var g = s('svg', { viewBox: '0 0 ' + W + ' ' + H, width: '100%', role: 'img', 'aria-label': d.name + '：每一方在不同延迟下的最小面积' }, art);
    for (var q = 0; q <= 4; q++) {
      s('line', { class: q ? 'c-grid' : 'c-axis', x1: L, x2: W - R, y1: Y(top * q / 4), y2: Y(top * q / 4) }, g);
      s('text', { class: 'c-tick', x: L - 8, y: Y(top * q / 4) + 4, 'text-anchor': 'end' }, g, Math.round(top * q / 4).toLocaleString('en-US'));
    }
    s('text', { class: 'c-tick', x: 4, y: 11 }, g, '面积 µm²');
    s('line', { class: 'c-ref', x1: X(d.t[i]), x2: X(d.t[i]), y1: T, y2: H - B }, g);
    var last = -99;
    d.t.forEach(function (t) { if (X(t) - last > 46) { last = X(t); s('text', { class: 'c-tick', x: X(t), y: H - B + 17, 'text-anchor': 'middle' }, g, t.toLocaleString('en-US')); } });
    s('text', { class: 'c-tick', x: (L + W - R) / 2, y: H - 6, 'text-anchor': 'middle' }, g, '最多允许多慢，ps（对数刻度）');
    d.sides.forEach(function (name, k) {
      var pts = d.t.map(function (t, j) { return [t, d.area[k][j]]; }).filter(function (p) { return p[1] != null; });
      s('polyline', { class: 'c-line c-s' + (k + 1), points: pts.map(function (p) { return X(p[0]).toFixed(1) + ',' + Y(p[1]).toFixed(1); }).join(' ') }, g);
      pts.forEach(function (p) { s('circle', { class: 'c-dot c-f' + (k + 1), cx: X(p[0]), cy: Y(p[1]), r: p[0] === d.t[i] ? 6 : 3.5 }, g); });
    });
    list.innerHTML = '';
    d.sides.forEach(function (name, k) {
      var v = d.area[k][i], line = h('div', { style: 'display:flex;gap:8px;align-items:center;margin:2px 0' }), dot = document.createElementNS(NS, 'svg');
      dot.setAttribute('width', 14); dot.setAttribute('height', 14); s('circle', { class: 'c-f' + (k + 1), cx: 7, cy: 7, r: 5.5 }, dot);
      line.appendChild(dot); line.appendChild(h('span', { text: name + '：' + (v == null ? '做不到这么快' : Math.round(v).toLocaleString('en-US') + ' µm²') })); list.appendChild(line);
    });
    say.textContent = M.verdict(d, i);
  }
  draw();
};
window.LAB_WIDGETS.handgate_front.model = {
  nice: function (v) { var m = Math.pow(10, Math.floor(Math.log10(v))); return [1, 1.2, 1.6, 2, 2.4, 3, 4, 5, 6, 8, 10].map(function (x) { return x * m; }).filter(function (x) { return x >= v; })[0]; },
  /* 最后一方是手工，其余都是工具。差不到 1% 算打平。 */
  verdict: function (d, i) {
    var n = d.sides.length - 1, hand = d.area[n][i], tool = Math.min.apply(null, d.area.slice(0, n).map(function (a) { return a[i] == null ? Infinity : a[i]; }));
    if (hand == null) return tool === Infinity ? '这么快，谁也做不到。' : '这么快，只有工具做得到。';
    if (tool === Infinity) return '这么快，只有手工的做得到。';
    var p = 100 * (hand / tool - 1);
    return Math.abs(p) < 1 ? '打平：差不到 1%。' : p < 0 ? '手工的比工具最好的一份小 ' + (-p).toFixed(0) + '%。' : '手工的比工具最好的一份大 ' + p.toFixed(0) + '%。';
  }
};
