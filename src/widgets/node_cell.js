// 一个二输入与非门占多大：拧栅距、走线间距、几条走线高、单元之间留几条假栅极。左边和 SKY130 的同一个门用同一把尺子，右边放大十倍。
// 面积、密度、片数的算法和 asic/node/cell.py 一样，make widgets 拿随机的参数对过。
(function () {
  var SKY = { wide: 3 * 460, high: 2720 };
  function widths(gap) { return [3 + gap - 1, 19 + gap - 1]; }                       // 与非门、扫描触发器各宽几个栅距
  function density(gate, high, gap, flop) { var w = widths(gap); return (0.6 * 4 / (w[0] * gate * high) + 0.4 * flop / (w[1] * gate * high)) * 1e6; }     // 百万只 / 平方毫米
  function fins(high, pitch) { return Math.max(0, Math.floor((high / pitch - 3) / 2 + 1e-9)); }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.node_cell = function (el) {
    var h = LAB.h, st = { gate: 54, metal: 36, tracks: 7.5, gap: 2, pitch: 27, name: 'ASAP7' };
    var SETS = [['ASAP7', { gate: 54, metal: 36, tracks: 7.5, gap: 2, pitch: 27 }], ['TSMC N6', { gate: 57, metal: 40, tracks: 6, gap: 1, pitch: 34 }], ['SMIC N+3', { gate: 57, metal: 40, tracks: 5.7, gap: 1, pitch: 32 }],
      ['路线图 2025', { gate: 48, metal: 24, tracks: 5, gap: 1, pitch: 0 }], ['路线图 2031', { gate: 44, metal: 18, tracks: 3.5, gap: 1, pitch: 0 }]];
    function set(o, name) { for (var k in o) st[k] = o[k]; if (!name && !st.pitch) st.pitch = 24; st.name = name || ''; draw(); }
    var knobs = [];
    function knob(key, name, lo, hi, step) { var b = h('b', {}), r = h('input', { type: 'range', min: lo, max: hi, step: step, style: 'width:150px', 'aria-label': name, oninput: function () { var o = {}; o[key] = +r.value; set(o, ''); } }); knobs.push([key, r, b]); return h('label', { style: 'display:grid;grid-template-columns:6em 150px auto;gap:10px;align-items:center' }, [name, r, b]); }
    var g1 = h('button', { type: 'button', onclick: function () { set({ gap: 1 }, ''); } }, ['一条']), g2 = h('button', { type: 'button', onclick: function () { set({ gap: 2 }, ''); } }, ['两条']);
    var panel = h('div', { style: 'flex:1;min-width:300px;display:grid;gap:14px;padding-top:26px' }, [knob('gate', '栅距', 40, 60, 1), knob('metal', '走线间距', 16, 44, 0.5), knob('tracks', '几条走线高', 3.5, 9, 0.1), knob('pitch', '鳍距', 22, 44, 1),
      h('label', { style: 'font:600 13.5px var(--font);color:var(--ink2);display:flex;gap:10px;align-items:center' }, ['单元之间的假栅极', h('span', { class: 'seg', role: 'group', 'aria-label': '单元之间留几条假栅极' }, [g1, g2])])]);
    var pic = h('svg', { viewBox: '0 0 452 372', width: 452, height: 372, role: 'img', 'aria-label': '左：同一把尺子，大框是 SKY130 的与非门；右：把红色那一小块放大', style: 'max-width:100%;height:auto' });
    var out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(h('div', { class: 'wrow', style: 'gap:7px' }, SETS.map(function (s) { return h('button', { class: 'b', type: 'button', onclick: function () { set(s[1], s[0]); } }, [s[0]]); })));
    el.appendChild(h('div', { class: 'wrow', style: 'align-items:flex-start' }, [pic, panel])); el.appendChild(out); el.appendChild(note);
    function put(tag, at, kids) { pic.appendChild(h(tag, at, kids || [])); }
    function word(x, y, s, a, c) { put('text', { x: x, y: y, 'text-anchor': a || 'middle', class: c || 'f-ink2', style: 'font:12px var(--font)' }, [s]); }

    function draw() {
      var H = st.metal * st.tracks, n = widths(st.gap)[0], W = n * st.gate, area = W * H, per = density(st.gate, H, st.gap, 32), many = st.pitch ? fins(H, st.pitch) : -1, i, j;
      pic.textContent = '';
      // 左：大框 1,380 × 2,720 nm，十个纳米一个像素
      var S = 0.12, bx = 8, by = 34, bw = SKY.wide * S, bh = SKY.high * S, w = W * S, t = H * S, path = '', cols = Math.floor(bw / w), rows = Math.floor(bh / t);
      for (i = 0; i < cols; i++) for (j = 0; j < rows; j++) if (i || j < rows - 1) path += 'M' + (bx + i * w).toFixed(2) + ',' + (by + bh - (rows - j) * t).toFixed(2) + 'h' + w.toFixed(2) + 'v' + t.toFixed(2) + 'h-' + w.toFixed(2) + 'z';
      put('path', { d: path, class: 'f-data', 'fill-opacity': 0.35, 'stroke-width': 0.7 });
      put('rect', { x: bx, y: (by + bh - t).toFixed(2), width: w.toFixed(2), height: t.toFixed(2), class: 'b-hot' });
      put('rect', { x: bx, y: by, width: bw, height: bh, fill: 'none', style: 'stroke:var(--ink2)', 'stroke-width': 1.6 });
      word(bx + bw / 2, 24, 'SKY130 的与非门', 'middle', 'f-ink');
      // 右：每纳米 0.96 像素，左下角对齐
      var k = 0.96, ox = 212, oy = 352, X = function (v) { return (ox + v * k).toFixed(1); }, Y = function (v) { return (oy - v * k).toFixed(1); };
      word(ox + W * k / 2, 24, '放大八倍', 'middle', 'f-ink');
      put('path', { d: 'M' + (bx + w) + ',' + (by + bh - t) + ' L' + X(0) + ',' + Y(H) + ' M' + (bx + w) + ',' + (by + bh) + ' L' + X(0) + ',' + Y(0), fill: 'none', style: 'stroke:var(--ink3)', 'stroke-dasharray': '4 4' });
      put('rect', { x: X(0), y: Y(H), width: (W * k).toFixed(1), height: (H * k).toFixed(1), class: 'f-paper', 'stroke-width': 1.4 });
      for (i = 0; i < many; i++) [0, 1].forEach(function (top) { var skip = H / st.pitch - 2 * many - 2, y = st.pitch * (skip / 2 + i + 0.5); put('rect', { x: X(0), y: Y((top ? H - y : y) + 3.25), width: (W * k).toFixed(1), height: 6.2, class: top ? 'b-seq' : 'b-data', opacity: 0.75 }); });
      for (i = 0; i <= n; i++) {
        var at = st.gap === 1 ? i * st.gate : (i + 0.5) * st.gate, real = i === 1 || i === 2, half = st.gate * 0.19, a = Math.max(0, at - half), b = Math.min(W, at + half);
        if (b > a) put('rect', { x: X(a), y: Y(H - 4), width: ((b - a) * k).toFixed(1), height: ((H - 8) * k).toFixed(1), class: real ? 'f-ctl' : 'f-io', 'stroke-width': 1.2, 'fill-opacity': 0.8 });
      }
      var lines = Math.max(1, Math.floor(st.tracks - 1 + 1e-9)), first = (H - (lines - 1) * st.metal) / 2;
      for (i = 0; i < lines; i++) put('rect', { x: X(-6), y: Y(first + i * st.metal + st.metal / 4), width: ((W + 12) * k).toFixed(1), height: (st.metal / 2 * k).toFixed(1), class: 'f-data', 'fill-opacity': 0.45, 'stroke-width': 0.9 });
      [0, H].forEach(function (y) { put('rect', { x: X(-6), y: Y(y + st.metal / 2), width: ((W + 12) * k).toFixed(1), height: (st.metal * k).toFixed(1), class: 'f-gold', 'fill-opacity': 0.75, 'stroke-width': 1 }); });

      knobs.forEach(function (q) { q[1].value = st[q[0]] || 24; q[2].textContent = q[0] === 'tracks' ? +st.tracks.toFixed(1) + ' 条' : st[q[0]] ? st[q[0]] + ' nm' : '不用鳍'; });
      g1.className = st.gap === 1 ? 'on' : ''; g2.className = st.gap === 2 ? 'on' : '';
      out.textContent = '';
      [['单元', Math.round(W) + ' × ' + Math.round(H) + ' nm'], ['与非门的面积', (area / 1e6).toFixed(4) + ' µm²'], ['SKY130 的', '1/' + Math.round(SKY.wide * SKY.high / area)], ['每平方毫米', (per / 100).toFixed(2) + ' 亿只管子'], ['每只管子', many < 0 ? '用片，不用鳍' : many ? many + ' 片鳍' : '放不下鳍']]
        .forEach(function (q) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [q[0]]), h('b', { style: 'font-size:17px' }, [q[1]])])); });
      note.textContent = (st.name ? st.name + '。' : '') + (many === 0 ? '一片鳍也放不下，这个单元做不出来，除非换成片。' : many === 1 ? '每只管子只剩一片鳍，电流是 ASAP7 那种单元的三分之一：再想压矮，就得换结构。'
        : st.gap === 2 ? '把假栅极从两条改成一条，与非门窄四分之一，一个尺寸都没有缩。' : '面积 = 几个栅距 × 栅距 × 几条走线 × 走线间距。四个数里动哪一个都行，工艺名字里一个也没有写。');
    }
    draw();
  };
  window.LAB_WIDGETS.node_cell.model = { density: density, fins: fins, widths: widths };
})();
