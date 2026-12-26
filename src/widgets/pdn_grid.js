// 供电网格：在处理器上放电源入口，换电源条的疏密，拖动一块多取电的地方，当场把整张电阻网解一遍。
// 解法和 asic/pdn/mesh.py 一样（一个一个拿掉节点）；单元按每条轨道 24 格并在一起。asic/pdn/widget_check.py 拿随机的摆法和 Python 对过。
// 数据是页面里 id="pdn-grid-data" 的 JSON：每条轨道的位置、每一格取走多少微安、各层的电阻和上限。
(function () {
  // n 个节点；links：[a, b, 电导]；pull：每个节点取走的电流；pins：接电源的节点。返回每个节点比电源低多少伏
  function mesh(n, links, pull, pins) {
    var g = [], bucket = [], taken = [], v = new Float64Array(n), p = Float64Array.from(pull), k, d = 0;
    for (k = 0; k < n; k++) g.push(new Map());
    links.forEach(function (l) { g[l[0]].set(l[1], (g[l[0]].get(l[1]) || 0) + l[2]); g[l[1]].set(l[0], (g[l[1]].get(l[0]) || 0) + l[2]); });
    function put(a) { var s = g[a].size; (bucket[s] = bucket[s] || []).push(a); if (s < d) d = s; }
    for (k = 0; k < n; k++) if (!pins.has(k) && g[k].size) put(k);
    while (d < bucket.length) {
      if (!bucket[d] || !bucket[d].length) { d++; continue; }
      k = bucket[d].pop();
      if (!g[k] || g[k].size !== d) continue;                        // 已经拿掉了，或者邻居数后来变了
      var row = Array.from(g[k]), sum = 0, i, j, a, ga, x;
      for (i = 0; i < row.length; i++) sum += row[i][1];
      taken.push([k, row, sum]); g[k] = null;
      for (i = 0; i < row.length; i++) { a = row[i][0]; g[a].delete(k); p[a] += p[k] * row[i][1] / sum; }
      for (i = 0; i < row.length; i++) for (j = i + 1; j < row.length; j++) {
        a = row[i][0]; ga = row[j][0]; x = row[i][1] * row[j][1] / sum;
        g[a].set(ga, (g[a].get(ga) || 0) + x); g[ga].set(a, (g[ga].get(a) || 0) + x);
      }
      for (i = 0; i < row.length; i++) if (!pins.has(row[i][0])) put(row[i][0]);
    }
    for (k = taken.length - 1; k >= 0; k--) { var t = taken[k], s = p[t[0]]; for (i = 0; i < t[1].length; i++) s += t[1][i][1] * v[t[1][i][0]]; v[t[0]] = s / t[2]; }
    return v;
  }
  function cuts(D, w) { var n = Math.max(1, Math.floor((w - 2 * D.rim + D.gap) / (D.cut + D.gap) + 1e-9)); return n * n; }
  function spread(from, off, pitch, to, pair, w) { var n = Math.floor((to - from - off - pair - w) / pitch + 1e-6) + 1, out = [], k; for (k = 0; k < n; k++) out.push(from + off + k * pitch); return out; }

  // o：{pads: [[左右, 上下]…]（0 到 1）, pitch: 间距几倍, width: 条宽, hot: [左右, 上下], mA: 那一块多取多少}
  function run(D, o) {
    var W = D.x1 - D.x0, H = D.y1 - D.y0, nb = D.uA[0].length, pair = o.width + D.space, id = new Map(), n = 0, links = [], pull = [], k;
    var m4 = spread(D.x0, D.voff, D.vpitch * o.pitch, D.x1, pair, o.width), m5 = spread(D.y0, D.hoff, D.hpitch * o.pitch, D.y1, pair, o.width);
    function node(s) { if (!id.has(s)) { id.set(s, n++); pull.push(0); } return id.get(s); }
    function chain(tag, at, ohm) { for (var i = 1; i < at.length; i++) links.push([node(tag + at[i - 1]), node(tag + at[i]), 1 / (ohm * (at[i] - at[i - 1]))]); }
    var num = function (a, b) { return a - b; }, uniq = function (a) { return a.sort(num).filter(function (x, i) { return !i || x !== a[i - 1]; }); };
    var mid = []; for (k = 0; k < nb; k++) mid.push(D.x0 + (k + 0.5) * W / nb);
    var hx = D.x0 + o.hot[0] * W, hy = D.y0 + o.hot[1] * H, spots = [];
    D.rails.forEach(function (y, r) {
      chain('a' + r + ',', uniq(mid.concat(m4)), D.rs[0] / D.rail);
      mid.forEach(function (x, b) { pull[node('a' + r + ',' + x)] += D.uA[r][b] * 1e-6; if ((x - hx) * (x - hx) + (y - hy) * (y - hy) <= D.radius * D.radius) spots.push(node('a' + r + ',' + x)); });
      m4.forEach(function (x) { links.push([node('a' + r + ',' + x), node('b' + x + ',' + y), 1 / D.stack]); });
    });
    spots.forEach(function (a) { pull[a] += o.mA * 1e-3 / spots.length; });
    var vias = [], pins = new Set(), use = 0, top = null;
    m4.forEach(function (x) { chain('b' + x + ',', uniq(D.rails.concat(m5)), D.rs[1] / o.width); m5.forEach(function (y) { vias.push([node('b' + x + ',' + y), node('c' + y + ',' + x), x, y]); }); });
    var g4 = cuts(D, o.width) / D.via4;
    vias.forEach(function (q) { links.push([q[0], q[1], g4]); });
    var on = m5.map(function () { return []; });
    var pads = o.pads.map(function (p) {
      var y = D.y0 + p[1] * H, b = 0; m5.forEach(function (q, i) { if (Math.abs(q - y) < Math.abs(m5[b] - y)) b = i; });
      var x = D.x0 + p[0] * W; on[b].push(x); return [x, m5[b], b];
    });
    m5.forEach(function (y, i) { chain('c' + y + ',', uniq([D.x0, D.x1].concat(m4, on[i])), D.rs[2] / o.width); });
    pads.forEach(function (p) { pins.add(node('c' + p[1] + ',' + p[0])); });
    var v = pins.size ? mesh(n, links, pull, pins) : null, drop = [], worst = 0, at = [0, 0];
    if (v) {
      D.rails.forEach(function (y, r) { drop.push(mid.map(function (x) { var d = v[id.get('a' + r + ',' + x)]; if (d > worst) { worst = d; at = [x, y]; } return d; })); });
      vias.forEach(function (q) { var u = Math.abs(v[q[0]] - v[q[1]]) * g4 * 1e3 / (D.viaMax * cuts(D, o.width)); if (u > use) { use = u; top = [q[2], q[3]]; } });
    }
    return { m4: m4, m5: m5, pads: pads, drop: drop, worst: worst, at: at, via: use, viaAt: top, tracks: [blocked(m4, pair, o.width, D.t4), blocked(m5, pair, o.width, D.t5)] };
  }
  // 电源条和旁边的地条挡住了几条走线轨道。t：[第一条在哪里, 间距, 线宽, 线距, 一共几条]
  function blocked(at, pair, w, t) {
    var reach = w / 2 + t[3] + t[2] / 2 - 1e-6, hit = new Set();
    at.concat(at.map(function (x) { return x + pair; })).forEach(function (c) { for (var k = Math.floor((c - reach - t[0]) / t[1]) - 1; k <= (c + reach - t[0]) / t[1] + 1; k++) if (Math.abs(t[0] + k * t[1] - c) < reach) hit.add(k); });
    return hit.size;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pdn_grid = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('pdn-grid-data').textContent), CORNER = [[0, 0.04]];
    var st = { pads: [[0, 0.39], [1, 0.39]], pitch: 1, width: 1.6, hot: [0.78, 0.8], mA: 0 }, S = 1.02, X0 = 14, Y0 = 26, HH = (D.y1 - D.y0) * S, WW = (D.x1 - D.x0) * S;
    var fx = function (x) { return X0 + (x - D.x0) * S; }, fy = function (y) { return Y0 + HH - (y - D.y0) * S; };
    var svg = h('svg', { viewBox: '0 0 820 490', width: 820, height: 490, role: 'img', 'aria-label': '处理器的供电网格，颜色表示电压低了多少', style: 'max-width:100%;height:auto;display:block;touch-action:none;cursor:crosshair' });
    var heat = h('g', {}), bars = h('g', {}), marks = h('g', {}), side = h('g', {}), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), cells = [], R = 27, C = D.uA[0].length, k, r;
    for (r = 0; r < R; r++) for (k = 0; k < C; k++) {
      var c = h('rect', { x: (X0 + k * WW / C).toFixed(2), y: (Y0 + HH - (r + 1) * HH / R).toFixed(2), width: (WW / C + 0.6).toFixed(2), height: (HH / R + 0.6).toFixed(2), style: 'fill:var(--paper2)' });
      cells.push(c); heat.appendChild(c);
    }
    [heat, bars, marks, side].forEach(function (g) { svg.appendChild(g); });
    var bm = h('b', {}), im = h('input', { type: 'range', min: 0, max: 10, step: 0.5, 'aria-label': '那一块多取多少毫安', oninput: function () { st.mA = +im.value; draw(); } });
    function seg(label, list, get, set) {
      var box = h('span', { class: 'seg' }), bs = list.map(function (x) { var b = h('button', { type: 'button', onclick: function () { set(x[1]); draw(); } }, [x[0]]); box.appendChild(b); return b; });
      return { el: h('label', {}, [label, box]), show: function () { bs.forEach(function (b, i) { b.className = list[i][1] === get() ? 'on' : ''; }); } };
    }
    var s1 = seg('电源条隔多远一对', [['307 µm', 2], ['154 µm', 1], ['77 µm', 0.5], ['38 µm', 0.25]], function () { return st.pitch; }, function (x) { st.pitch = x; });
    var s2 = seg('条宽', [['1.6 µm', 1.6], ['3.2 µm', 3.2]], function () { return st.width; }, function (x) { st.width = x; });
    function preset(p) { return function () { st.pads = p.map(function (q) { return q.slice(); }); draw(); }; }
    el.appendChild(h('div', { class: 'wrow' }, [s1.el, s2.el, h('label', {}, ['圈里那一块多取', im, bm])]));
    el.appendChild(h('div', { class: 'wrow' }, ['电源入口：', h('button', { class: 'b', type: 'button', onclick: preset(CORNER) }, ['左下角一个']), h('button', { class: 'b', type: 'button', onclick: preset([[0, 0.39], [1, 0.39]]) }, ['左右各一个']),
      h('button', { class: 'b', type: 'button', onclick: preset([[0, 0.04], [0, 0.74], [1, 0.04], [1, 0.74]]) }, ['左右各两个']), h('button', { class: 'b', type: 'button', onclick: preset([[0.2, 0.39], [0.5, 0.04], [0.5, 0.74], [0.8, 0.39]]) }, ['放在中间，四个']),
      h('span', { class: 'hint' }, ['点图上的横条加一个，点圆点去掉一个，圆点和圈都能拖'])]));
    el.appendChild(svg); el.appendChild(out); el.appendChild(note);

    // 鼠标、手指：按在圆点上拖是挪，不动就松开是去掉；按在圈心上拖是挪那一块；按在别处是加一个
    var drag = null;
    function where(e) { var b = svg.getBoundingClientRect(), s = 820 / b.width; return [((e.clientX - b.left) * s - X0) / WW, (Y0 + HH - (e.clientY - b.top) * s) / HH]; }
    function clamp(p) { return [Math.max(0, Math.min(1, p[0])), Math.max(0, Math.min(1, p[1]))]; }
    svg.addEventListener('pointerdown', function (e) {
      var p = where(e), best = -1, d = 0.035;
      if (!(p[0] >= -0.03 && p[0] <= 1.03 && p[1] >= -0.03 && p[1] <= 1.03)) return;
      shown.pads.forEach(function (q, i) { var u = Math.hypot((q[0] - D.x0) / (D.x1 - D.x0) - p[0], (q[1] - D.y0) / (D.y1 - D.y0) - p[1]); if (u < d) { d = u; best = i; } });
      if (best < 0 && Math.hypot(st.hot[0] - p[0], st.hot[1] - p[1]) < 0.035) drag = { hot: true, moved: true };
      else if (best >= 0) drag = { pad: best, moved: false, from: p };
      else if (st.pads.length < 8) { st.pads.push(clamp(p)); drag = { pad: st.pads.length - 1, moved: true, from: p }; draw(); }
      if (drag && svg.setPointerCapture) { try { svg.setPointerCapture(e.pointerId); } catch (x) { /* 模拟的指针没有编号 */ } }
      e.preventDefault();
    });
    svg.addEventListener('pointermove', function (e) {
      if (!drag) return;
      var p = clamp(where(e));
      if (drag.hot) st.hot = p;
      else { if (!drag.moved && Math.hypot(p[0] - drag.from[0], p[1] - drag.from[1]) < 0.012) return; drag.moved = true; st.pads[drag.pad] = p; }
      draw();
    });
    function drop() { if (drag && !drag.moved) { st.pads.splice(drag.pad, 1); draw(); } drag = null; }
    svg.addEventListener('pointerup', drop); svg.addEventListener('pointercancel', function () { drag = null; });
    function keys(get, set, kill) {
      return function (e) {
        var s = { ArrowLeft: [-0.05, 0], ArrowRight: [0.05, 0], ArrowUp: [0, 0.05], ArrowDown: [0, -0.05] }[e.key], p = get();
        if (s) { set(clamp([p[0] + s[0], p[1] + s[1]])); draw(); e.preventDefault(); } else if (kill && (e.key === 'Delete' || e.key === 'Backspace')) { kill(); draw(); e.preventDefault(); }
      };
    }

    var shown = null, NICE = [1, 2, 3, 5, 8, 12, 20, 30, 50, 80, 120, 200, 400, 1000];
    function text(g, x, y, t, a, css) { g.appendChild(h('text', { x: x, y: y, 'text-anchor': a || 'start', style: 'fill:var(--ink2);font:12.5px var(--font);' + (css || ''), text: t })); }
    function draw() {
      var o = shown = run(D, st), mv = o.worst * 1e3, full = NICE.filter(function (x) { return x >= mv; })[0] || NICE[NICE.length - 1], i;
      s1.show(); s2.show(); im.value = st.mA; bm.textContent = st.mA.toFixed(1) + ' mA';
      cells.forEach(function (c, n) {
        var a = Math.floor(n / C), d = 0, q;
        if (o.drop.length) for (q = Math.floor(a * D.rails.length / R); q < Math.floor((a + 1) * D.rails.length / R); q++) d = Math.max(d, o.drop[q][n % C]);
        c.setAttribute('style', 'fill:var(--q' + (o.drop.length ? Math.min(7, 1 + Math.floor(d * 1e3 / full * 7)) : 1) + ')');
      });
      bars.textContent = ''; marks.textContent = ''; side.textContent = '';
      o.m4.forEach(function (x) { bars.appendChild(h('rect', { x: fx(x) - st.width * S / 2, y: Y0, width: st.width * S, height: HH, style: 'fill:var(--s4)' })); });
      o.m5.forEach(function (y) { bars.appendChild(h('rect', { x: X0, y: fy(y) - st.width * S / 2 - 0.4, width: WW, height: st.width * S + 0.8, style: 'fill:var(--s5)' })); });
      marks.appendChild(h('circle', { cx: X0 + st.hot[0] * WW, cy: Y0 + HH - st.hot[1] * HH, r: D.radius * S, style: 'fill:var(--hot);fill-opacity:' + (st.mA > 0 ? 0.1 : 0) + ';stroke:var(--hot);stroke-width:1.6;stroke-dasharray:5 4' }));
      marks.appendChild(h('circle', { cx: X0 + st.hot[0] * WW, cy: Y0 + HH - st.hot[1] * HH, r: 7, tabindex: 0, 'aria-label': '多取电的那一块，方向键移动', style: 'fill:var(--paper);stroke:var(--hot);stroke-width:2.4;cursor:move' }));
      marks.lastChild.addEventListener('keydown', keys(function () { return st.hot; }, function (p) { st.hot = p; }));
      if (o.via > 1) marks.appendChild(h('rect', { x: fx(o.viaAt[0]) - 8, y: fy(o.viaAt[1]) - 8, width: 16, height: 16, style: 'fill:none;stroke:var(--hot);stroke-width:2.4' }));
      o.pads.forEach(function (p, n) {
        var c = h('circle', { cx: fx(p[0]), cy: fy(p[1]), r: 8.5, tabindex: 0, 'aria-label': '电源入口，方向键移动，Delete 去掉', style: 'fill:var(--s3);stroke:var(--paper);stroke-width:2.2;cursor:pointer' });
        c.addEventListener('keydown', keys(function () { return st.pads[n]; }, function (q) { st.pads[n] = q; }, function () { st.pads.splice(n, 1); })); marks.appendChild(c);
      });
      if (o.drop.length) { var ax = fx(o.at[0]), ay = fy(o.at[1]); marks.appendChild(h('path', { d: 'M' + (ax - 6) + ',' + (ay - 6) + ' l12,12 m0,-12 l-12,12', style: 'stroke:var(--hot);stroke-width:2.6;fill:none' })); }
      text(side, X0, 16, '从上往下看的 core，438 µm 见方。颜色：第 1 层轨道上的电压低了多少', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      for (i = 0; i < 7; i++) side.appendChild(h('rect', { x: 500, y: 60 + (6 - i) * 24, width: 26, height: 24, style: 'fill:var(--q' + (i + 1) + ')' }));
      text(side, 534, 65, full + ' mV'); text(side, 534, 232, '0');
      [['s4', '第 4 层的电源条（竖）'], ['s5', '第 5 层的电源条（横）'], ['s3', '电源入口'], ['hot', '× 最远的单元　□ 超过上限的通孔'], ['hot', '虚线圈：多取电的那一块']].forEach(function (q, n) {
        if (n < 2) side.appendChild(h('rect', { x: 500, y: 262 + n * 24, width: 26, height: 4, style: 'fill:var(--' + q[0] + ')' })); else if (n === 2) side.appendChild(h('circle', { cx: 513, cy: 312, r: 7, style: 'fill:var(--s3)' }));
        text(side, n < 3 ? 534 : 500, 268 + n * 24, q[1]);
      });
      out.textContent = '';
      (o.drop.length ? [['最远的单元低', mv.toFixed(2) + ' mV'], ['最挤的 4 – 5 层通孔', Math.round(o.via * 100) + '%'], ['挡住第 4 层的轨道', (o.tracks[0] / D.t4[4] * 100).toFixed(1) + '%'], ['挡住第 5 层的轨道', (o.tracks[1] / D.t5[4] * 100).toFixed(1) + '%']]
        : [['电源入口', '没有']]).forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = !o.drop.length ? '一个入口也没有，整颗芯片没有电。点一下图上的横条。' :
        (o.via > 1 ? '红框里的那个通孔流过上限的 ' + Math.round(o.via * 100) + '%，按 n = 2 算，寿命只剩正好用到上限时的 ' + Math.round(100 / o.via / o.via) + '%。多放几个入口，或者把条加宽，交叉处就能多打几个通孔。' : '所有的通孔都在上限以内。') +
        '电源网的地也是这样一张，单元实际少的电压大约是这里的两倍。';
    }
    draw();
  };
  window.LAB_WIDGETS.pdn_grid.model = { run: run, mesh: mesh };
})();
