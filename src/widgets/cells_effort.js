// 给一条五级的路径选大小：每一种组合的延迟和面积都事先算好了（asic/cellib/effort.py path --json），这里只负责挑和画。
// 数据是页面里 id="cells-effort-data" 的那段 JSON。
(function () {
  function find(d, pick) { for (var i = 0; i < d.all.length; i++) if (d.all[i].d.join() === pick.join()) return i; return 0; }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.cells_effort = function (el) {
    var h = LAB.h, d = JSON.parse(document.getElementById('cells-effort-data').textContent), pick = d.all[0].d.slice();
    var sels = d.menu.map(function (m, k) {
      return h('select', { 'aria-label': '第 ' + (k + 1) + ' 级的大小', disabled: m.length === 1 ? '' : null, onchange: function () { pick[k] = +sels[k].value; draw(); } }, m.map(function (v) { return h('option', { value: v, text: d.names[k] + '_' + v }); }));
    });
    function jump(p) { return function () { pick = p.slice(); draw(); }; }
    el.appendChild(h('div', { class: 'wrow', style: 'gap:10px 14px' }, sels.map(function (s, k) { return h('label', {}, ['第 ' + (k + 1) + ' 级', s]); })));
    el.appendChild(h('div', { class: 'wrow' }, d.marks.map(function (m) { return h('button', { type: 'button', class: 'b', onclick: jump(m[1]) }, [m[0]]); })));
    var art = h('div', { style: 'display:flex;flex-wrap:wrap;gap:12px 28px;justify-content:center' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(art); el.appendChild(out); el.appendChild(note);

    function draw() {
      var i = find(d, pick), r = d.all[i], o = [];
      sels.forEach(function (s, k) { s.value = pick[k]; });
      // 左图：全部组合，横轴面积，纵轴延迟
      var W = 420, H = 300, L = 52, T = 40, pw = W - L - 14, ph = H - T - 42, x1 = 120, y0 = 400, y1 = 1200;
      var X = function (v) { return L + pw * v / x1; }, Y = function (v) { return T + ph * (y1 - Math.min(v, y1)) / (y1 - y0); };
      function text(x, y, s, a, st) { o.push('<text x="' + x + '" y="' + y + '" text-anchor="' + (a || 'middle') + '" style="fill:var(--ink2);font:11.5px var(--font);' + (st || '') + '">' + s + '</text>'); }
      text(6, 16, d.all.length + ' 种组合', 'start', 'fill:var(--ink);font:650 13.5px var(--font)');
      text(6, 33, '较慢的边沿，ps（超过 1200 的画在顶上）', 'start');
      [400, 600, 800, 1000, 1200].forEach(function (v) { o.push('<path d="M' + L + ',' + Y(v) + 'H' + (L + pw) + '" style="stroke:var(--c-grid)"/>'); text(L - 7, Y(v) + 4, v, 'end'); });
      [0, 40, 80, 120].forEach(function (v) { text(X(v), T + ph + 17, v); });
      text(L + pw / 2, H - 6, '面积，格');
      d.all.forEach(function (q, k) { if (k !== i) o.push('<circle cx="' + X(q.a).toFixed(1) + '" cy="' + Y(q.t).toFixed(1) + '" r="3" style="fill:var(--s1);fill-opacity:.38;cursor:pointer" data-k="' + k + '"/>'); });
      o.push('<circle cx="' + X(r.a).toFixed(1) + '" cy="' + Y(r.t).toFixed(1) + '" r="6.5" style="fill:var(--s2);stroke:var(--paper);stroke-width:2"/>');
      art.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="面积和延迟" style="max-width:100%;height:auto">' + o.join('') + '</svg>';
      // 右图：每一级花了多久
      o = [];
      var W2 = 350, top = 40, step = 46, most = Math.max.apply(null, d.all.map(function (q) { return Math.max.apply(null, q.s); }));
      text(6, 16, '每一级花的时间（两种边沿平均）', 'start', 'fill:var(--ink);font:650 13.5px var(--font)');
      r.s.forEach(function (v, k) {
        var y = top + k * step, w = Math.max(2, (W2 - 150) * Math.min(1, v / Math.min(most, 420)));
        text(6, y + 18, d.names[k] + '_' + pick[k], 'start', 'fill:var(--ink);font:600 12.5px var(--mono)');
        o.push('<rect x="88" y="' + (y + 4) + '" width="' + w.toFixed(1) + '" height="20" rx="4" style="fill:var(--s1)"/>');
        text(94 + w, y + 18, Math.round(v) + ' ps', 'start', 'fill:var(--ink)');
      });
      art.insertAdjacentHTML('beforeend', '<svg viewBox="0 0 ' + W2 + ' ' + (top + 5 * step) + '" width="' + W2 + '" height="' + (top + 5 * step) + '" role="img" aria-label="每一级的延迟" style="max-width:100%;height:auto">' + o.join('') + '</svg>');
      [].forEach.call(art.querySelectorAll('[data-k]'), function (e) { e.addEventListener('click', function () { pick = d.all[+e.getAttribute('data-k')].d.slice(); draw(); }); });
      var better = d.all.filter(function (q) { return q.a <= r.a && q.t <= r.t && (q.a < r.a || q.t < r.t); }).length;
      out.textContent = '';
      [['较慢的边沿', Math.round(r.t) + ' ps'], ['两种边沿平均', Math.round(r.m) + ' ps'], ['面积', r.a + ' 格'], ['又小又快的还有', better + ' 种']].forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = better ? '有 ' + better + ' 种组合面积不比它大、延迟也不比它长，其中至少一样更好。点左图里的任何一点，就换成那种组合。' : '没有哪种组合能同时比它小、又比它快：它在左下的边界上。';
    }
    draw();
  };
  window.LAB_WIDGETS.cells_effort.model = { find: find };
})();
