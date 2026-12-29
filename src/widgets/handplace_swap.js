// 寄存器堆里的十二个单元，摆进两行：点一个，再点另一个，对调。线长怎样算和 asic/hand/place/small.py 一样（asic/hand/place/widget_check.py 对过）。
// 数据 asic/hand/place/data/pair.json 由 export.py 从真的网表和工艺库的 LEF 里剪出来。
(function () {
  'use strict';
  var SITE = 0.46, ROW = 2.72;
  function Model(D) {
    var M = this, pins = {};
    M.width = {}; M.list = D.cells.map(function (c) { M.width[c[0]] = c[1]; c[2].forEach(function (p) { (pins[p[0]] = pins[p[0]] || []).push([c[0], p[1], p[2], p[3]]); }); return c[0]; });
    M.nets = Object.keys(pins); M.pins = pins; M.of = {};
    D.cells.forEach(function (c) { M.of[c[0]] = c[2].map(function (p) { return String(p[0]); }); });
    M.book = function () {                                     // 书里的摆法：每一行从左到右的次序，和要不要左右翻
      var r = [[], []], flip = {};
      M.list.slice().sort(function (a, b) { return D.book[a][1] - D.book[b][1]; }).forEach(function (c) { r[D.book[c][0]].push(c); flip[c] = D.book[c][2]; });
      return { rows: r, flip: flip };
    };
    M.used = function (s, r) { return s.rows[r].reduce(function (n, c) { return n + M.width[c]; }, 0); };
    M.at = function (s) { var at = {}; s.rows.forEach(function (row, r) { var x = 0; row.forEach(function (c) { at[c] = [r, x]; x += M.width[c]; }); }); return at; };
    M.pin = function (s, at, p) { var a = at[p[0]]; return [a[1] * SITE + (s.flip[p[0]] ? M.width[p[0]] * SITE - p[1] : p[1]), a[0] * ROW + (a[0] % 2 ? ROW - p[2] : p[2])]; };
    M.span = function (s, at, n) {
      var x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      pins[n].forEach(function (p) { var q = M.pin(s, at, p); x0 = Math.min(x0, q[0]); x1 = Math.max(x1, q[0]); y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]); });
      return [x1 - x0, y1 - y0];
    };
    M.length = function (s) { var at = M.at(s), h = 0, v = 0; M.nets.forEach(function (n) { var q = M.span(s, at, n); h += q[0]; v += q[1]; }); return [h + v, h, v]; };
    M.swap = function (s, a, b) {                              // 对调两个单元；哪一行会因此放不下，就不做
      var t = { rows: s.rows.map(function (r) { return r.map(function (c) { return c === a ? b : c === b ? a : c; }); }), flip: Object.assign({}, s.flip) };
      return M.used(t, 0) <= D.sites && M.used(t, 1) <= D.sites ? t : null;
    };
    M.turn = function (s, a) { var f = Object.assign({}, s.flip); f[a] = f[a] ? 0 : 1; return { rows: s.rows, flip: f }; };
    M.any = function (rnd) {
      for (;;) {
        var l = M.list.slice(), i, j, t, s = { rows: [[], []], flip: {} };
        for (i = l.length - 1; i > 0; i--) { j = Math.floor(rnd() * (i + 1)); t = l[i]; l[i] = l[j]; l[j] = t; }
        l.forEach(function (c) { s.rows[M.used(s, 0) + M.width[c] <= D.sites - 2 ? 0 : 1].push(c); s.flip[c] = rnd() < 0.5 ? 1 : 0; });
        if (M.used(s, 1) <= D.sites) return s;
      }
    };
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.handplace_swap = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('handplace-pair').textContent), M = new Model(D);
    var K = 28, H = 104, W = D.sites * K, best = M.length(M.book())[0], low = Infinity, s, pick = '', timer = null, steps = 0, said = '';
    var btn = function (t, f, p) { return h('button', { type: 'button', class: 'b' + (p ? ' primary' : ''), text: t, onclick: f }); };
    var go = btn('让程序试', function () { if (timer) stop(); else start(); }), flip = btn('左右翻选中的', function () { if (pick) { s = M.turn(s, pick); said = ''; paint(); } });
    var svg = h('svg', { viewBox: '-4 -16 ' + (W + 8) + ' ' + (2 * H + 32), style: 'width:100%;height:auto;display:block', role: 'group', 'aria-label': '两行单元，点两个就对调' });
    var out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.4em' });
    el.appendChild(h('div', { class: 'wrow' }, [btn('打乱', function () { stop(); s = M.any(Math.random); pick = ''; low = M.length(s)[0]; said = '点一个单元，再点另一个，它们就对调。目标：线长不超过书里的摆法。'; paint(); }), flip, go, btn('书里的摆法', function () { stop(); s = M.book(); pick = ''; said = '每一位都是“q、n、读口”，两行一模一样。写脉冲（x10、x11 的）只能横着穿过整行，选择线也是；数据线笔直地竖着走。'; paint(); })]));
    el.appendChild(svg); el.appendChild(out); el.appendChild(note);
    function press(c) {
      if (timer) return;
      if (!pick) { pick = c; said = ''; } else if (pick === c) pick = ''; else {
        var t = M.swap(s, pick, c);
        if (t) { var a = M.length(s)[0], b = M.length(t)[0]; s = t; said = (b < a - 0.005 ? '短了 ' + (a - b).toFixed(1) + ' µm。' : b > a + 0.005 ? '长了 ' + (b - a).toFixed(1) + ' µm。不满意就再换回来。' : '一样长。'); pick = ''; } else said = '这样换，有一行就放不下了：一行只有 ' + D.sites + ' 格。';
      }
      paint();
    }
    function start() {
      steps = 0; pick = ''; go.textContent = '停';
      var keep = s, top = M.length(s)[0];
      timer = setInterval(function () {
        for (var i = 0; i < 60; i++, steps++) {
          var T = 4 * Math.pow(0.02 / 4, steps / 6000), a = M.list[Math.floor(Math.random() * M.list.length)], b = M.list[Math.floor(Math.random() * M.list.length)];
          var t = Math.random() < 0.35 ? M.turn(s, a) : a === b ? null : M.swap(s, a, b), d;
          if (t && ((d = M.length(t)[0] - M.length(s)[0]) <= 0 || Math.random() < Math.exp(-d / T))) s = t;
          if (M.length(s)[0] < top) { top = M.length(s)[0]; keep = s; }
        }
        if (steps >= 6000) { s = keep; stop(); said = '试了 6000 次，最短 ' + top.toFixed(1) + ' µm；书里的摆法 ' + best.toFixed(1) + ' µm。' + (top < best - 0.05 ? '它更短，可是两行、两位多半不一样了：选择线和写脉冲不再笔直，这一片也就不能原样重复 256 次。' : ''); }
        paint();
      }, 40);
    }
    function stop() { if (timer) clearInterval(timer); timer = null; go.textContent = '让程序试'; }
    function paint() {
      var at = M.at(s), len = M.length(s), hot = {}, active = document.activeElement && document.activeElement.getAttribute && document.activeElement.getAttribute('data-c');
      low = Math.min(low, len[0]);
      svg.textContent = '';
      var X = function (x) { return x / SITE * K; }, Y = function (y) { return 2 * H - y / ROW * H; };
      [0, 1].forEach(function (r) { svg.appendChild(h('rect', { x: 0, y: (1 - r) * H, width: W, height: H, style: 'fill:var(--paper2);stroke:var(--line)' })); });
      if (pick) M.of[pick].forEach(function (n) { hot[n] = 1; });
      M.list.forEach(function (c) {
        var a = at[c], kind = c[0] === 'r' ? 'ctl' : c[0] === 'q' ? 'seq' : 'comb', p = c.split('_'), bit = p.filter(function (t) { return t[0] === 'b'; })[0].slice(1), w = p.filter(function (t) { return t[0] === 'w'; })[0], port = p.filter(function (t) { return t[0] === 'p'; })[0];
        var name = c[0] === 'r' ? '读口 ' + (+port.slice(1) + 1) : 'x' + w.slice(1) + ' 的 ' + c[0], g = h('g', { tabindex: 0, role: 'button', 'data-c': c, 'aria-pressed': c === pick, 'aria-label': name + '，第 ' + bit + ' 位', style: 'cursor:pointer', onclick: function () { press(c); }, onkeydown: function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); press(c); } } });
        g.appendChild(h('rect', { x: a[1] * K + 1.5, y: (1 - a[0]) * H + 4, width: M.width[c] * K - 3, height: H - 8, rx: 4, style: 'fill:var(--' + kind + '-bg);stroke:var(--' + (c === pick ? 'hot' : kind) + ')', 'stroke-width': c === pick ? 3 : 1.2 }));
        g.appendChild(h('text', { x: (a[1] + M.width[c] / 2) * K, y: (1 - a[0]) * H + (a[0] ? 20 : H - 24), 'text-anchor': 'middle', 'font-size': 13, class: 'f-ink', style: 'pointer-events:none;font-weight:650' }, [name]));
        g.appendChild(h('text', { x: (a[1] + M.width[c] / 2) * K, y: (1 - a[0]) * H + (a[0] ? 35 : H - 9), 'text-anchor': 'middle', 'font-size': 11.5, class: 'f-ink2', style: 'pointer-events:none' }, ['第 ' + bit + ' 位' + (s.flip[c] ? '，翻' : '')]));
        svg.appendChild(g);
        if (active === c && g.focus) g.focus({ preventScroll: true });
      });
      M.nets.slice().sort(function (a, b) { return (hot[a] || 0) - (hot[b] || 0); }).forEach(function (n) {      // 一根线画成一条横的脊梁加几根竖的枝
        var q = M.pins[n].map(function (p) { return M.pin(s, at, p); }), ys = q.map(function (p) { return p[1]; }).sort(function (a, b) { return a - b; }), y = Y(ys[Math.floor(ys.length / 2)]), xs = q.map(function (p) { return X(p[0]); });
        var d = 'M' + Math.min.apply(0, xs).toFixed(1) + ',' + y.toFixed(1) + 'H' + Math.max.apply(0, xs).toFixed(1) + q.map(function (p) { return 'M' + X(p[0]).toFixed(1) + ',' + y.toFixed(1) + 'V' + Y(p[1]).toFixed(1); }).join('');
        svg.appendChild(h('path', { d: d, class: 'b-none ' + (hot[n] ? 's-hot' : 's-data'), 'stroke-width': hot[n] ? 2.4 : 1.3, opacity: hot[n] ? 0.95 : pick ? 0.25 : 0.6, style: 'pointer-events:none' }));
        q.forEach(function (p) { svg.appendChild(h('circle', { cx: X(p[0]).toFixed(1), cy: Y(p[1]).toFixed(1), r: hot[n] ? 3.4 : 2.4, class: hot[n] ? 'b-hot' : 'b-data', style: 'pointer-events:none' })); });
      });
      flip.disabled = !pick || !!timer;
      out.textContent = '';
      [['线长合计', len[0].toFixed(1) + ' µm'], ['横着的', len[1].toFixed(1)], ['竖着的', len[2].toFixed(1)], ['书里的摆法', best.toFixed(1) + ' µm'], ['你最短的一次', low === Infinity ? '—' : low.toFixed(1) + ' µm']].forEach(function (q) { out.appendChild(h('div', { class: 'readout' }, [h('small', { text: q[0] }), h('b', { text: q[1] })])); });
      note.textContent = timer ? '程序在试：变短就留下，变长也偶尔留下……' : pick ? '红线是它接着的 ' + M.of[pick].map(function (n) { return D.names[n]; }).filter(function (t, i, a) { return t && a.indexOf(t) === i; }).join('、') + '。再点一个单元，和它对调。' : said + (len[0] <= best + 0.05 && said.indexOf('短了') === 0 ? '够短了：不比书里的差。' : '');
    }
    var seed = 7; s = M.any(function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }); low = M.length(s)[0]; said = '点一个单元，看它接着哪些线；再点另一个，它们就对调。目标：线长不超过书里的摆法。'; paint();
  };
  window.LAB_WIDGETS.handplace_swap.model = Model;
})();
