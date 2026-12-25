/* 拼 RAM：给出要多宽多深，算出用某种 FPGA 的块 RAM 要几块、怎么排。
   块 RAM 的几种形状来自 Lattice 的数据手册；算法和 Yosys 的实测结果比对过（见书稿里的表）。 */
window.LAB_WIDGETS.ramtile = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.ramtile.model;
  var dev = 'ice40', w = 32, d = 2048;
  var PRE = [[32, 2048], [32, 256], [8, 4096], [12, 512], [24, 1024], [64, 512], [1, 16384], [32, 16384]];
  function dep(n) { return n >= 1024 && n % 1024 === 0 ? n / 1024 + 'K' : String(n); }

  var seg = h('span', { class: 'seg' });
  Object.keys(M.DEV).forEach(function (k) {
    seg.appendChild(h('button', { type: 'button', text: M.DEV[k].name, 'data-m': k, onclick: function () { dev = k; paint(); } }));
  });
  var wi = h('input', { type: 'number', min: 1, max: 128, style: 'width:86px', 'aria-label': '位宽' });
  var di = h('input', { type: 'number', min: 2, max: 65536, style: 'width:100px', 'aria-label': '深度' });
  function read() { var a = Math.round(+wi.value), b = Math.round(+di.value); if (a >= 1 && a <= 128) w = a; if (b >= 2 && b <= 65536) d = b; paint(true); }
  wi.addEventListener('input', read); di.addEventListener('input', read);
  var pre = h('span', { class: 'wrow', style: 'margin:0;gap:6px' });
  PRE.forEach(function (p) { pre.appendChild(h('button', { type: 'button', class: 'b', text: dep(p[1]) + ' × ' + p[0], onclick: function () { w = p[0]; d = p[1]; paint(); } })); });
  var pic = h('div', { style: 'overflow-x:auto;margin:10px 0' }), sum = h('div', { class: 'readouts' }), tab = h('div', { class: 'tbl' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['目标', seg]), h('label', {}, ['深度', di]), h('label', {}, ['× 位宽', wi])]));
  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '试试：' }), pre]));
  el.appendChild(sum); el.appendChild(pic); el.appendChild(note); el.appendChild(tab);

  function box(k, v) { return h('div', { class: 'readout' }, [h('small', { text: k }), h('b', { text: v })]); }
  function paint(typing) {
    Array.prototype.forEach.call(seg.children, function (b) { b.className = b.getAttribute('data-m') === dev ? 'on' : ''; });
    if (!typing) { wi.value = w; di.value = d; }
    var r = M.plan(dev, w, d), D = M.DEV[dev], b = r.best;
    sum.textContent = '';
    sum.appendChild(box('要几块', b.n + ' 块'));
    sum.appendChild(box('每块当成', dep(b.d) + ' × ' + b.w));
    sum.appendChild(box('用掉的位', Math.round(100 * w * d / (b.n * D.bits)) + ' %'));
    sum.appendChild(box('整片一共有', D.total + ' 块'));
    /* 画排法：一列一列是宽度方向，一行一行是深度方向；太多就只画前面几个 */
    var C = Math.min(b.c, 20), R = Math.min(b.r, 8), cw = Math.max(20, Math.min(64, 640 / C - 4)), ch = Math.max(16, 112 / R - 4);
    var W = C * (cw + 4) + (b.c > C ? 40 : 4), H = R * (ch + 4) + (b.r > R ? 18 : 2);
    var svg = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': b.c + ' 列 ' + b.r + ' 行' });
    for (var y = 0; y < R; y++) for (var x = 0; x < C; x++) svg.appendChild(h('rect', { x: x * (cw + 4) + 2, y: y * (ch + 4) + 1, width: cw, height: ch, rx: 3, 'stroke-width': 1.2, class: 'f-mem' }));
    if (b.c > C) svg.appendChild(h('text', { x: W - 32, y: H / 2, 'font-size': 14, class: 'f-ink2', text: '……' }));
    if (b.r > R) svg.appendChild(h('text', { x: 8, y: H - 4, 'font-size': 12, class: 'f-ink2', text: '还有 ' + (b.r - R) + ' 行' }));
    pic.textContent = ''; pic.appendChild(svg);
    note.textContent = b.c + ' 列拼出 ' + w + ' 位宽，' + b.r + ' 行拼出 ' + d + ' 个单元。' +
      (b.r > 1 ? '深度方向多于一行，外面还要一个译码器和一组 ' + b.r + ' 选 1 的选择器。' : '深度方向只有一行，外面不用再加选择器。') + (b.n > D.total ? '这已经超过整片的块数了。' : '');
    tab.textContent = '';
    var t = h('table'), body = h('tbody');
    t.appendChild(h('thead', {}, [h('tr', {}, ['每块当成', '宽度方向', '深度方向', '一共'].map(function (x, k) { return h('th', { class: k ? 'r' : null, text: x }); }))]));
    r.all.forEach(function (o) {
      body.appendChild(h('tr', o === b ? { style: 'background:var(--mem-bg);font-weight:650' } : {}, [
        h('td', { text: dep(o.d) + ' × ' + o.w }), h('td', { class: 'r', text: '⌈' + w + ' ÷ ' + o.w + '⌉ = ' + o.c }),
        h('td', { class: 'r', text: '⌈' + d + ' ÷ ' + o.d + '⌉ = ' + o.r }), h('td', { class: 'r', text: o.n + ' 块' })]));
    });
    t.appendChild(body); tab.appendChild(t);
  }
  paint();
};
window.LAB_WIDGETS.ramtile.model = {
  DEV: {
    ice40: { name: 'iCE40 HX8K', bits: 4096, total: 32, shapes: [[256, 16], [512, 8], [1024, 4], [2048, 2]] },
    ecp5: { name: 'ECP5-25', bits: 18432, total: 56, shapes: [[512, 36], [1024, 18], [2048, 9], [4096, 4], [8192, 2], [16384, 1]] }
  },
  /* 每种形状算一遍 ⌈宽⌉ × ⌈深⌉，取块数最少的；一样多就取行数少的（少一级选择器） */
  plan: function (dev, w, d) {
    var all = this.DEV[dev].shapes.map(function (s) {
      var c = Math.ceil(w / s[1]), r = Math.ceil(d / s[0]);
      return { d: s[0], w: s[1], c: c, r: r, n: c * r };
    });
    var best = all.reduce(function (a, b) { return b.n < a.n || (b.n === a.n && b.r < a.r) ? b : a; });
    return { all: all, best: best };
  }
};
