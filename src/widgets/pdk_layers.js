// 把一个标准单元拆成一层一层：开关每一层，点一个位置看那里盖着哪些层、合起来是什么。
// 数据是页面里 id="pdk-cells" 的 JSON，由 asic/pdk/webdata.py cells 生成；晶体管是 recog.py 从图形里认出来的。
(function () {
  var COLOR = { nwell: '#7f9fd6', diff: '#1fa79b', tap: '#5fc2b8', nsdm: '#3aa655', psdm: '#e39223', hvtp: '#b05cc6', poly: '#d8413c', npc: '#c9a227', licon: '#4a5260', li1: '#8f7cf0', mcon: '#2b303b', met1: '#2f86ea' };
  var OPACITY = { nwell: .22, nsdm: .16, psdm: .16, hvtp: .16, npc: .25, li1: .45, met1: .4 };
  // 点在多边形里吗：往右画一条线，数它穿过几条边
  function inside(p, x, y) {
    var c = false, n = p.length, i, j;
    for (i = 0, j = n - 2; i < n; j = i, i += 2) if ((p[i + 1] > y) !== (p[j + 1] > y) && x < (p[j] - p[i]) * (y - p[i + 1]) / (p[j + 1] - p[i + 1]) + p[i]) c = !c;
    return c;
  }
  function at(cell, x, y) { return Object.keys(cell.shapes).filter(function (n) { return cell.shapes[n].some(function (p) { return inside(p, x, y); }); }); }
  function fetAt(cell, x, y) { return cell.fets.filter(function (f) { return x >= f[6] && x <= f[8] && y >= f[7] && y <= f[9]; })[0]; }
  // 这些层叠在一起是什么。on 是层名的数组
  function meaning(on, fet) {
    var has = function (n) { return on.indexOf(n) >= 0; }, well = has('nwell');
    if (has('diff') && has('poly')) return '沟道：有源区和多晶硅重叠。' + (fet ? fet[0] + '，W = ' + fet[1] + '，L = ' + fet[2] + ' µm，栅接 ' + fet[4] + '。' : '') + (well ? '下面是 N 阱，所以是 P 管' + (has('hvtp') ? '；多打了一次 hvtp，所以是高阈值的' : '') + '。' : '下面没有 N 阱，所以是 N 管。');
    if (has('licon') && has('poly')) return '栅极的接触孔：从多晶硅接到局部互连。' + (has('npc') ? '周围有 npc，那里的氮化硅先去掉了。' : '');
    if (has('licon') && has('tap')) return '抽头的接触孔：把脚下的阱接到电源或者地。';
    if (has('licon') && has('diff')) return '源极或漏极的接触孔。';
    if (has('mcon')) return '局部互连和第 1 层金属之间的孔。';
    if (has('diff')) return (well ? 'P 管的源极或漏极：在 N 阱里，盖着 psdm。' : 'N 管的源极或漏极：不在 N 阱里，盖着 nsdm。');
    if (has('tap')) return well ? 'N 阱的抽头：注入和阱是同一种，所以盖着 nsdm。' : 'P 阱的抽头：盖着 psdm。';
    if (has('poly')) return '多晶硅走在隔离区上面，只是一段线。';
    if (has('met1')) return '第 1 层金属。这个单元里它只做电源和地的轨道。';
    if (has('li1')) return '局部互连，单元里面的线。';
    return well ? '隔离区，下面是 N 阱。' : '隔离区，下面是 P 阱。';
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pdk_layers = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('pdk-cells').textContent), names = Object.keys(D.cells);
    var st = { cell: 'nand2_1', off: {}, x: null, y: null }, W = 820, H = 470, S, X0, Y0;
    D.layers.forEach(function (l) { st.off[l[0]] = false; });
    var svg = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', tabindex: 0, 'aria-label': '标准单元的版图，点一个位置看那里有哪些层；方向键移动', style: 'max-width:100%;height:auto;display:block;cursor:crosshair;touch-action:manipulation' });
    var pic = h('g', {}), mark = h('g', {}), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), row = h('div', { class: 'wrow' }), list = h('div', { class: 'wrow' });
    svg.appendChild(pic); svg.appendChild(mark);
    var cellBs = names.map(function (n) { var b = h('button', { type: 'button', onclick: function () { st.cell = n; st.x = null; draw(); } }, [n]); return b; });
    row.appendChild(h('label', {}, ['单元', h('span', { class: 'seg' }, cellBs)]));
    [['全部', function () { return true; }], ['只看晶体管', function (n) { return ['nwell', 'diff', 'poly', 'hvtp', 'nsdm', 'psdm'].indexOf(n) >= 0; }], ['只看连线', function (n) { return ['poly', 'licon', 'li1', 'mcon', 'met1'].indexOf(n) >= 0; }]].forEach(function (p) {
      row.appendChild(h('button', { class: 'b', type: 'button', onclick: function () { D.layers.forEach(function (l) { st.off[l[0]] = !p[1](l[0]); }); draw(); } }, [p[0]]));
    });
    var boxes = D.layers.map(function (l) {
      var c = h('input', { type: 'checkbox', onchange: function () { st.off[l[0]] = !c.checked; draw(); } });
      list.appendChild(h('label', { title: l[2] }, [c, h('span', { style: 'display:inline-block;width:12px;height:12px;border-radius:3px;background:' + COLOR[l[0]] }), l[0] + ' ' + l[1]]));
      return c;
    });
    [row, list, svg, note].forEach(function (x) { el.appendChild(x); });
    function pick(x, y) { var c = D.cells[st.cell]; st.x = Math.max(0, Math.min(c.w, x)); st.y = Math.max(0, Math.min(c.h, y)); draw(); }
    svg.addEventListener('click', function (e) { var b = svg.getBoundingClientRect(), k = W / b.width; pick(((e.clientX - b.left) * k - X0) / S, (Y0 - (e.clientY - b.top) * k) / S); });
    svg.addEventListener('keydown', function (e) {
      var d = { ArrowLeft: [-.05, 0], ArrowRight: [.05, 0], ArrowUp: [0, .05], ArrowDown: [0, -.05] }[e.key], c = D.cells[st.cell];
      if (d) { pick((st.x === null ? c.w / 2 : st.x) + d[0], (st.y === null ? c.h / 2 : st.y) + d[1]); e.preventDefault(); }
    });
    function draw() {
      var c = D.cells[st.cell];
      S = Math.min((W - 40) / (c.w + .5), (H - 30) / (c.h + .6)); X0 = (W - c.w * S) / 2; Y0 = H - 15 - .3 * S;
      cellBs.forEach(function (b, i) { b.className = names[i] === st.cell ? 'on' : ''; });
      boxes.forEach(function (b, i) { b.checked = !st.off[D.layers[i][0]]; });
      pic.textContent = ''; mark.textContent = '';
      D.layers.forEach(function (l) {
        if (st.off[l[0]]) return;
        c.shapes[l[0]].forEach(function (p) {
          var s = '', i; for (i = 0; i < p.length; i += 2) s += (X0 + p[i] * S).toFixed(1) + ',' + (Y0 - p[i + 1] * S).toFixed(1) + ' ';
          pic.appendChild(h('polygon', { points: s, style: 'fill:' + COLOR[l[0]] + ';fill-opacity:' + (OPACITY[l[0]] || .8) + ';stroke:' + COLOR[l[0]] + ';stroke-width:1' }));
        });
      });
      mark.appendChild(h('rect', { x: X0, y: Y0 - c.h * S, width: c.w * S, height: c.h * S, style: 'fill:none;stroke:var(--ink2);stroke-width:1.2;stroke-dasharray:5 4' }));
      if (st.x === null) { note.textContent = '虚线是单元的边界，' + c.w + ' × ' + c.h + ' µm，里面有 ' + c.fets.length + ' 个晶体管。点图上任何一个位置。'; return; }
      var px = X0 + st.x * S, py = Y0 - st.y * S, on = at(c, st.x, st.y);
      mark.appendChild(h('circle', { cx: px, cy: py, r: 7, style: 'fill:none;stroke:var(--paper);stroke-width:5' }));
      mark.appendChild(h('circle', { cx: px, cy: py, r: 7, style: 'fill:none;stroke:var(--ink);stroke-width:2.2' }));
      note.textContent = 'x = ' + st.x.toFixed(2) + '，y = ' + st.y.toFixed(2) + ' µm。这里有 ' + (on.join('、') || '什么都没有画') + '。' + meaning(on, fetAt(c, st.x, st.y));
    }
    draw();
  };
  window.LAB_WIDGETS.pdk_layers.model = { inside: inside, at: at, meaning: meaning, fetAt: fetAt };
})();
