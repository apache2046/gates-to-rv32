// 一块板进炉子：换加热的办法，换曲线 → 板上每一格现在几度，锡什么时候熔化，合不合格。
// 数据是页面里 id="bringup-oven" 的 JSON（pcb/bringup/webdata.py），算法和 oven.py 一样，widget_check.py 在 node 里比过。
(function () {
  'use strict';
  // ───────── 算 ─────────
  function curve(D, r) {
    var out = [[0, D.room]], t = 0, now = D.room;
    [[r.from, r.up, 0], [r.to, 0, r.soak], [r.peak, r.up, 0], [r.peak, 0, r.hold], [50, r.down, 0]].forEach(function (s) { t += s[1] ? Math.abs(s[0] - now) / s[1] : s[2]; now = s[0]; out.push([t, now]); });
    return out;
  }
  function on(p, t) {
    for (var k = 0; k + 1 < p.length; k++) if (t <= p[k + 1][0]) return p[k + 1][0] > p[k][0] ? p[k][1] + (p[k + 1][1] - p[k][1]) * (t - p[k][0]) / (p[k + 1][0] - p[k][0]) : p[k + 1][1];
    return p[p.length - 1][1];
  }
  function shine(black, a, b) { var x = a + 273.15, y = b + 273.15; return black * 5.67e-8 * (x * x + y * y) * (x + y); }
  // copper：铜平面有平时的几成。返回每秒一行：[秒, 炉子几度, [看着的几处]]，和每秒全板的温度
  function bake(D, r, way, copper) {
    var points = curve(D, r), nx = D.nx, ny = D.ny, n = nx * ny, w = D.ways[way], high = w[0], low = w[1], follow = w[2], thick = D.copper * copper;
    var area = Math.pow(D.cell * 1e-3, 2), cap = (D.bare[0] + thick * 3.45) * D.cell * D.cell * 1e-3, across = thick * 1e-3 * 390 + D.bare[1];
    var T = new Float64Array(n).fill(D.room), P = new Float64Array(D.parts.length).fill(D.room), flow = new Float64Array(n), rows = [], maps = [], seat = {}, end = Math.floor(points[points.length - 1][0] / D.step), s, k, q;
    D.parts.forEach(function (p, i) { seat[p[0]] = i; });
    for (s = 0; s <= end; s++) {
      var t = s * D.step, a = on(points, t), up = follow ? a : D.room;
      if (t % 1 === 0) {
        rows.push([t, a, D.watch.map(function (v) { return v[1] === 'body' ? P[seat[v[0]]] : D.parts[seat[v[0]]][5].reduce(function (sum, c) { return sum + T[c[0]] * c[1]; }, 0); })]);
        maps.push(Float32Array.from(T));
      }
      flow.fill(0);
      for (k = 0; k < n; k++) {
        var x = T[k];
        if (k % nx + 1 < nx) { q = across * (T[k + 1] - x); flow[k] += q; flow[k + 1] -= q; }
        if (k + nx < n) { q = across * (T[k + nx] - x); flow[k] += q; flow[k + nx] -= q; }
        flow[k] += area * ((high + shine(0.9, up, x)) * (up - x) * (1 - D.shade[k]) + ((follow ? low : D.gap) + shine(0.9, a, x)) * (a - x));
      }
      for (k = 0; k < D.parts.length; k++) {
        var p = D.parts[k], heat = p[1], legs = p[3], y = P[k], g = p[2] * (high + shine(p[4], up, y)), sum = 0, c;
        for (c = 0; c < p[5].length; c++) sum += p[5][c][1] * T[p[5][c][0]];
        var goal = (g * up + legs * sum) / (g + legs), far = D.step * (g + legs) / heat, mean = goal + (y - goal) * (1 - Math.exp(-far)) / far;
        for (c = 0; c < p[5].length; c++) flow[p[5][c][0]] -= legs * p[5][c][1] * (T[p[5][c][0]] - mean);
        P[k] = goal + (y - goal) * Math.exp(-far);
      }
      for (k = 0; k < n; k++) T[k] += D.step / cap * flow[k];
    }
    return { rows: rows, maps: maps };
  }
  function judge(D, rows, lead) {
    var q = D.paste[lead], melt = q[0], least = q[1], most = q[2], low = q[3], high = q[4];
    return D.watch.map(function (v, n) {
      var x = rows.map(function (r) { return r[2][n]; }), top = Math.max.apply(null, x), above = x.filter(function (y) { return y > melt; }).length, rise = -1e9, fall = 1e9, k, bad = [];
      for (k = 0; k + 10 < x.length; k++) { rise = Math.max(rise, (x[k + 10] - x[k]) / 10); fall = Math.min(fall, (x[k + 10] - x[k]) / 10); }
      if (v[1] === 'pad') {
        if (top < melt) bad.push('没有熔'); else if (top < low) bad.push('不够热'); else if (top > high) bad.push('锡膏过热');
        if (top > melt && above < least) bad.push('液态只有 ' + above + ' 秒'); else if (above > most) bad.push('液态 ' + above + ' 秒，太久');
      }
      if (top > v[2]) bad.push('超过它的 ' + v[2] + ' °C');
      if (rise > 3) bad.push('升得太快');
      if (-fall > 6) bad.push('降得太快');
      return [v[3], top, above, rise, -fall, bad.join('，')];
    });
  }

  // ───────── 画 ─────────
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.bringup_oven = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('bringup-oven').textContent), st = { way: 'oven', lead: 0, copper: 1, t: null, r: null }, run = null, got = null, shown = [];
    var art = h('div', {}), map = h('div', { style: 'flex:0 1 250px' }), out = h('div', { style: 'flex:1 1 320px;min-width:0' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    function recipe() { var r = D.recipes.filter(function (x) { return x[0] === st.way && x[1] === st.lead; })[0][2], c = {}, k; for (k in r) c[k] = r[k]; return c; }
    function seg(items, get, set) {
      var bs = items.map(function (t) { return h('button', { type: 'button', onclick: function () { set(t[0]); st.r = recipe(); st.t = null; calc(); } }, [t[1]]); }), box = h('span', { class: 'seg' }, bs);
      box.show = function () { bs.forEach(function (b, k) { var on = get() === items[k][0]; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); };
      return box;
    }
    function range(label, key, min, max, step, unit) {
      var b = h('b', { style: 'min-width:4.4em' }), i = h('input', { type: 'range', min: min, max: max, step: step, 'aria-label': label, oninput: function () { if (key === 'copper') st.copper = +i.value / 100; else st.r[key] = +i.value; calc(); } }), l = h('label', {}, [label, i, b]);
      l.show = function () { var v = key === 'copper' ? Math.round(st.copper * 100) : st.r[key]; i.value = v; b.textContent = v + ' ' + unit; };
      return l;
    }
    var ways = seg([['oven', '热风炉'], ['toaster', '小烤箱'], ['plate', '加热台']], function () { return st.way; }, function (v) { st.way = v; }), leads = seg([[0, '无铅 217 °C'], [1, '有铅 183 °C']], function () { return st.lead; }, function (v) { st.lead = v; });
    var ctl = [range('每秒升', 'up', 0.5, 4, 0.1, '°C'), range('中间走', 'soak', 0, 180, 5, '秒'), range('最高', 'peak', 180, 300, 1, '°C'), range('在最高处停', 'hold', 0, 150, 5, '秒'), range('铜平面', 'copper', 0, 100, 10, '%')];
    var time = h('input', { type: 'range', min: 0, max: 100, step: 1, 'aria-label': '看第几秒的板子', oninput: function () { st.t = +time.value; paint(); } }), tick = h('b', { style: 'min-width:4.4em' });
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['怎样加热', ways]), h('label', {}, ['锡膏', leads])]));
    el.appendChild(h('div', { class: 'wrow' }, ctl));
    el.appendChild(art);
    el.appendChild(h('div', { class: 'wrow' }, [h('label', { style: 'flex:1' }, ['第几秒', time, tick])]));
    el.appendChild(h('div', { style: 'display:flex;flex-wrap:wrap;gap:14px 22px;align-items:flex-start' }, [map, out]));
    el.appendChild(note);

    function calc() {
      run = bake(D, st.r, st.way, st.copper); got = judge(D, run.rows, st.lead);
      time.max = run.rows.length - 1;
      var best = 0; run.rows.forEach(function (r, k) { if (r[2][0] > run.rows[best][2][0]) best = k; });
      if (st.t === null || st.t > run.rows.length - 1) st.t = best;
      [ways, leads].concat(ctl).forEach(function (c) { c.show(); });
      paint();
    }
    function svg(w, hh, label) { return h('svg', { viewBox: '0 0 ' + w + ' ' + hh, width: w, height: hh, role: 'img', 'aria-label': label, style: 'max-width:100%;height:auto;display:block' }); }
    function text(g, x, y, t, anchor, css) { g.appendChild(h('text', { x: x, y: y, 'text-anchor': anchor || 'start', style: 'fill:var(--ink2);font:12px var(--font);' + (css || ''), text: t })); }
    function paint() {
      var rows = run.rows, end = rows[rows.length - 1][0], melt = D.paste[st.lead][0], L = 46, W = 640, H = 210, T0 = 22, X = function (t) { return L + W * t / end; }, Y = function (v) { return T0 + H * (1 - v / 310); };
      time.value = st.t; tick.textContent = st.t + ' 秒';
      var g = svg(800, 252, '炉子和板子的温度随时间怎样变');
      [0, 100, 200, 300].forEach(function (v) { g.appendChild(h('line', { x1: L, x2: L + W, y1: Y(v), y2: Y(v), style: 'stroke:var(--c-grid)' })); text(g, L - 6, Y(v) + 4, String(v), 'end'); });
      text(g, L, 12, '°C'); text(g, L + W + 18, T0 + H + 16, '秒');
      var step = end > 400 ? 100 : 50, t; for (t = 0; t <= end; t += step) text(g, X(t), T0 + H + 16, String(t), 'middle');
      [[melt, '锡熔化 ' + melt + ' °C'], [245, '灯的上限 245 °C']].forEach(function (v) { g.appendChild(h('line', { x1: L, x2: L + W, y1: Y(v[0]), y2: Y(v[0]), style: 'stroke:var(--ink3);stroke-dasharray:5 4' })); text(g, L + W + 6, Y(v[0]) + 4, v[1]); });
      var cold = got.map(function (x) { return x[1]; }), lo = cold.indexOf(Math.min.apply(null, cold)), hi = cold.indexOf(Math.max.apply(null, cold));
      [[function (r) { return r[1]; }, 'stroke:var(--ink3);stroke-dasharray:7 5;stroke-width:2'], [function (r) { return r[2][lo]; }, 'stroke:var(--s1);stroke-width:2.4'], [function (r) { return r[2][hi]; }, 'stroke:var(--s2);stroke-width:2.4']].forEach(function (c) {
        g.appendChild(h('path', { d: 'M' + rows.filter(function (r, k) { return k % 2 === 0; }).map(function (r) { return X(r[0]).toFixed(1) + ',' + Y(c[0](r)).toFixed(1); }).join(' L'), style: 'fill:none;' + c[1] }));
      });
      g.appendChild(h('line', { x1: X(st.t), x2: X(st.t), y1: T0, y2: T0 + H, style: 'stroke:var(--ink);stroke-width:1.2' }));
      [['stroke:var(--ink3);stroke-dasharray:7 5', st.way === 'plate' ? '台面' : '空气'], ['stroke:var(--s1)', '板上最凉的一处'], ['stroke:var(--s2)', '最热的一处']].forEach(function (k, i) { var x = L + 40 + i * 150; g.appendChild(h('line', { x1: x, x2: x + 24, y1: 10, y2: 10, style: k[0] + ';stroke-width:2.4' })); text(g, x + 30, 14, k[1], 'start', 'fill:var(--ink)'); });
      art.textContent = ''; art.appendChild(g);
      // 板子：每一格的温度；熔化了的格子换一种颜色
      var c = 13, m = svg(D.nx * c + 2, D.ny * c + 40, '第 ' + st.t + ' 秒板上每一格的温度'), now = run.maps[st.t], a = Math.min.apply(null, now), b = Math.max.apply(null, now), wet = 0;
      now.forEach(function (v, k) {
        var liquid = v > melt; if (liquid) wet++;
        m.appendChild(h('rect', { x: 1 + k % D.nx * c, y: 1 + Math.floor(k / D.nx) * c, width: c - 1, height: c - 1, rx: 2, style: 'fill:' + (liquid ? 'var(--s2)' : 'var(--s1)') + ';fill-opacity:' + (0.18 + 0.82 * (b - a > 0.5 ? (v - a) / (b - a) : 1)).toFixed(2) }));
      });
      D.watch.forEach(function (w) {                                 // 看着的几处在板上哪里
        var p = D.parts.filter(function (q) { return q[0] === w[0]; })[0], x = 0, y = 0; p[5].forEach(function (q) { x += q[1] * (q[0] % D.nx + 0.5); y += q[1] * (Math.floor(q[0] / D.nx) + 0.5); });
        text(m, 1 + x * c, 5 + y * c, w[0], 'middle', 'fill:var(--ink);font-weight:700;font-size:11px;paint-order:stroke;stroke:var(--paper);stroke-width:3px');
      });
      text(m, 1, D.ny * c + 18, '这一秒：板上 ' + a.toFixed(0) + ' – ' + b.toFixed(0) + ' °C', 'start', 'fill:var(--ink)');
      text(m, 1, D.ny * c + 34, wet ? (wet === now.length ? '全部熔化了' : '熔化了 ' + Math.round(100 * wet / now.length) + '%') : '还没有熔化');
      map.textContent = ''; map.appendChild(m);
      out.textContent = '';
      out.appendChild(h('table', { class: 'plain', style: 'width:100%;margin:0' }, [h('thead', {}, [h('tr', {}, ['哪里', '最高', '液态', ''].map(function (x) { return h('th', {}, [x]); }))]),
        h('tbody', {}, got.map(function (x, k) { return h('tr', {}, [h('td', {}, [x[0] + '（' + D.watch[k][0] + '）']), h('td', {}, [x[1].toFixed(0) + ' °C']), h('td', {}, [x[2] + ' 秒']), h('td', { style: x[5] ? 'color:var(--hot,#c23b22);font-weight:650' : '' }, [x[5] || '合格'])]); }))]));
      var bad = got.filter(function (x) { return x[5]; }).length, late = 0; rows.forEach(function (r) { if (r[0] < curve(D, st.r)[1][0]) late = Math.max(late, r[1] - Math.min.apply(null, r[2])); });
      note.textContent = (bad ? bad + ' 处不合格。' : '各处都合格。') + '第一段升温的时候，板子比' + (st.way === 'plate' ? '台面' : '空气') + '落后 ' + late.toFixed(0) + ' °C；最后各处的最高温度差 ' + (cold[hi] - cold[lo]).toFixed(0) + ' °C。';
    }
    st.r = recipe(); calc();
  };
  window.LAB_WIDGETS.bringup_oven.model = { bake: bake, judge: judge, curve: curve };
})();
