// 把一个反相器沿着栅极切开看：平面、鳍、片、上下叠，都用同一把尺子画。栅宽、片数的算法和 asic/node/width.py、cell.py 一样，
// 衰减长度和 field.py 的 by_hand 一样；make widgets 拿随机的参数对过。各代的尺寸取自页面里 id="node-data" 的数据（data/ 里的两张表）。
// 最短沟道：鳍、片、线是衰减长度的五倍；平面管有杂质离子帮忙，倍数随深浅变，直接查 field.py 解出来的表（short）。
(function () {
  var SI = 11.7, OX = 3.9, SIDE = 68, STACK = 44;           // 片并排、上下叠时，单元高里至少要空出来多少纳米：路线图里最紧的两代
  function fin(high, thick, n) { return n * (2 * high + thick); }
  function sheet(wide, thick, n) { return n * 2 * (wide + thick); }
  function fins(cell, pitch) { return Math.max(0, Math.floor((cell / pitch - 3) / 2 + 1e-9)); }
  function decay(plane, body, tox) {                        // 漏极的影响每走多少纳米剩下 1/e
    var f = plane ? function (x) { return -SI * Math.tan(tox / x) - OX * Math.tan(body / x); } : function (x) { return OX - SI * Math.tan(tox / x) * Math.tan(body / 2 / x); };
    var lo = body / Math.PI * 1.0001, hi = plane ? 2 * body / Math.PI * 0.9999 : 100, mid, k;
    for (k = 0; k < 80; k++) { mid = (lo + hi) / 2; if (f(mid) < 0) lo = mid; else hi = mid; }
    return lo;
  }

  function look(table, x) {                                // 在一张 [[x, y], …] 的表里按直线插值
    for (var k = 1; k < table.length - 1 && table[k][0] < x; k++);
    var a = table[k - 1], b = table[k];
    return a[1] + (x - a[0]) * (b[1] - a[1]) / (b[0] - a[0]);
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.node_morph = function (el) {
    var h = LAB.h, K = 2.2, X0 = 12, Y0 = 318, VIEW = 290, data = document.getElementById('node-data'), d = data ? JSON.parse(data.textContent) : { nodes: [], irds: [], short: { plane: [[8, 17], [40, 50]], sky130: 100 } };
    var LOOK = { plane: '平面', fin: '鳍', sheet: '片', stack: '上下叠' }, KIND = { '鳍': 'fin', '片': 'sheet', '叠': 'stack' };
    var st = { kind: 'fin', cell: 270, high: 32, thick: 6.5, pitch: 27, layers: 3, wide: 15, flat: 6, deep: 25, tox: 1, gate: 21, name: 'ASAP7' };
    // 真实的几代
    var GEN = [['SKY130', { kind: 'plane', cell: 2720, deep: 50, tox: 4.1, gate: 150 }]];
    d.nodes.forEach(function (r) { if (r.cell_high && r.fin_high && r.gate_len) GEN.push([r.process, { kind: 'fin', cell: r.cell_high, high: r.fin_high, thick: r.fin_wide, pitch: r.fin_pitch, gate: r.gate_len }]); });
    d.irds.forEach(function (r) {
      var k = KIND[r.device], o = { kind: k, cell: r.cell_high, gate: r.gate_len, layers: r.count };
      if (k === 'fin') { o.high = r.high; o.thick = r.wide; o.pitch = r.fin_pitch; } else { o.wide = r.wide; o.flat = r.high; }
      GEN.push(['路线图 ' + r.year, o]);
    });
    function set(o, name) { for (var k in o) st[k] = o[k]; if (st.kind !== 'plane' || name !== 'SKY130') { st.tox = 1; if (st.cell > VIEW) st.cell = 270; if (st.deep > 40) st.deep = 25; } st.name = name || ''; draw(); }

    var gens = h('div', { class: 'wrow', style: 'gap:7px' }), told = false;
    GEN.forEach(function (g) {
      var plan = g[0].indexOf('路线图 ') === 0;
      if (plan && !told) { gens.appendChild(h('span', { class: 'hint', style: 'margin-left:10px' }, ['路线图：'])); told = true; }
      gens.appendChild(h('button', { class: 'b', type: 'button', onclick: function () { set(g[1], g[0]); } }, [plan ? g[0].slice(4) : g[0]]));
    });
    var seg = {}, segs = h('span', { class: 'seg', role: 'group', 'aria-label': '哪一种结构' }, Object.keys(LOOK).map(function (k) { return seg[k] = h('button', { type: 'button', onclick: function () { set({ kind: k, layers: Math.min(st.layers, k === 'stack' ? 3 : 5), flat: Math.min(st.flat, k === 'stack' ? 6 : 10) }, ''); } }, [LOOK[k]]); }));
    var knobs = [];
    function knob(key, name, lo, hi, step, kinds) {
      var b = h('b', {}), r = h('input', { type: 'range', min: lo, max: hi, step: step, 'aria-label': name, oninput: function () { var o = {}; o[key] = +r.value; if (st.cell > VIEW) o.cell = 270; set(o, ''); } });
      var box = h('label', { style: 'font:600 13.5px var(--font);color:var(--ink2);display:grid;grid-template-columns:5em 190px auto;gap:10px;align-items:center' }, [name, r, b]);
      knobs.push({ key: key, r: r, b: b, box: box, kinds: kinds, hi: hi });
      return box;
    }
    var rows = h('div', { style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(350px,1fr));gap:8px 24px;margin:10px 0' }, [knob('cell', '单元高', 56, 290, 1, 'plane fin sheet stack'), knob('deep', '耗尽层深', 8, 40, 1, 'plane'), knob('high', '鳍高', 20, 60, 1, 'fin'), knob('thick', '鳍厚', 4, 14, 0.5, 'fin'), knob('pitch', '鳍距', 22, 60, 1, 'fin'),
      knob('layers', '层数', 1, 5, 1, 'sheet stack'), knob('wide', '片宽', 5, 100, 1, 'sheet stack'), knob('flat', '片厚', 3, 10, 0.5, 'sheet stack')]);
    var pic = h('svg', { viewBox: '0 0 818 362', width: 818, height: 362, role: 'img', 'aria-label': '一个反相器沿着栅极切开的截面', style: 'max-width:100%;height:auto;display:block' });
    var out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    [gens, h('div', { class: 'wrow' }, [segs]), pic, rows, out, note].forEach(function (x) { el.appendChild(x); });

    function put(tag, at, kids) { pic.appendChild(h(tag, at, kids || [])); }
    function box(a, b, lo, hi, cls, more) { var o = { x: (X0 + a * K).toFixed(1), y: (Y0 - hi * K).toFixed(1), width: Math.max(0, (b - a) * K).toFixed(1), height: Math.max(0, (hi - lo) * K).toFixed(1), class: cls }; for (var k in more || {}) o[k] = more[k]; put('rect', o); }
    function word(x, y, s, anchor, cls, size) { put('text', { x: x, y: y, 'text-anchor': anchor || 'start', class: cls || 'f-ink2', style: 'font:' + (size || '12px') + ' var(--font)' }, [s]); }

    function draw() {
      var kind = st.kind, H = st.cell, far = st.name === 'SKY130', span = Math.min(H, VIEW), n = 0, one = 0, both = 0, w = st.wide, body = 0, tall = 0, i, j;
      pic.textContent = ''; Y0 = kind === 'plane' ? 250 : 318;                                    // 平面管要留地方画耗尽层
      Object.keys(LOOK).forEach(function (k) { seg[k].className = k === kind ? 'on' : ''; });
      box(0, span, kind === 'plane' ? -47 : -16, -6, 'f-io', { 'stroke-width': 1 });                // 硅片
      box(0, span, -6, 0, 'f-paper', { 'stroke-width': 1 });                                    // 隔离沟，鳍从里面穿上来
      var silicon = [];                                                                          // [左, 右, 底, 顶, 是不是 N]
      if (kind === 'plane') {
        w = far ? 0 : Math.max(0, (H - 108) / 2);                                                // 和 ASAP7 的单元一样，让出四个鳍的地方
        silicon = far ? [[0, span, -6, 0, true]] : [[27, 27 + w, -6, 0, true], [H - 27 - w, H - 27, -6, 0, false]];
        one = far ? 650 : w; both = far ? 1650 : 2 * w; body = st.deep; tall = 62;
        silicon.forEach(function (s) { box(s[0], s[1], -Math.min(st.deep, 47), -6, 'f-hot', { 'stroke-width': 1, 'stroke-dasharray': '4 3', 'fill-opacity': 0.55 }); });
        if (both) word(X0 + (far ? span / 2 : 27 + w / 2) * K, Y0 + (Math.min(st.deep, 47) / 2 + 4) * K + 3, '耗尽层：离栅极远的硅', 'middle', 'f-ink2');
      } else if (kind === 'fin') {
        n = fins(H, st.pitch); one = fin(st.high, st.thick, n); both = 2 * one; body = st.thick; tall = st.high + 20;
        for (i = 0; i < 2 * n; i++) {                                                            // 中间空两个鳍距，剩下的空地上下两边平分
          var c = st.pitch * ((H / st.pitch - 2 * n - 2) / 2 + (i % n) + 0.5), mine = i < n;
          if (!mine) c = H - c;
          silicon.push([c - st.thick / 2, c + st.thick / 2, -6, st.high, mine]);
        }
      } else {
        var up = kind === 'stack', gap = up ? 10 : 12, room = up ? H - STACK : (H - SIDE) / 2;
        w = Math.max(0, Math.min(st.wide, room)); n = w >= 5 ? st.layers : 0; body = st.flat;
        one = n ? sheet(w, st.flat, n) : 0; both = 2 * one;
        for (j = 0; j < (n ? 2 : 0); j++) {
          var mid = up ? H / 2 : j ? H * 3 / 4 : H / 4, base = up && j === 0 ? 10 + n * (st.flat + gap) + 20 : gap;       // 上下叠：先画上面的 N，再画下面的 P
          for (i = 0; i < n; i++) silicon.push([mid - w / 2, mid + w / 2, base + i * (st.flat + gap), base + i * (st.flat + gap) + st.flat, j === 0]);
        }
        tall = n ? gap + (up ? 2 * n * (st.flat + gap) + 20 : n * (st.flat + gap)) + 3 : 60;
        if (n) [up ? H / 2 : H / 4].concat(up ? [] : [H * 3 / 4]).forEach(function (m) { box(m - w / 2, m + w / 2, -6, 0, 'f-io', { 'stroke-width': 0 }); });
      }
      box(far ? 0 : 6, far ? span : span - 6, 0, tall, 'f-ctl', { 'stroke-width': 1.3, rx: 3 });
      silicon.forEach(function (s) {
        var flat = kind === 'plane';
        box(s[0], s[1], s[2], s[3], s[4] ? 'f-data' : 'f-seq', { 'stroke-width': 1 });
        if (flat) { box(s[0], s[1], 0, 1.4, 'b-gold'); box(s[0], s[1], -6, 0, s[4] ? 'b-data' : 'b-seq', { opacity: 0.55 }); } else {
          var lo = Math.max(0, s[2]), wrap = kind === 'fin' ? 'M' + (X0 + (s[0] - 0.9) * K) + ',' + Y0 + ' V' + (Y0 - (s[3] + 0.9) * K) + ' H' + (X0 + (s[1] + 0.9) * K) + ' V' + Y0 : 'M' + (X0 + (s[0] - 0.9) * K) + ',' + (Y0 - (lo - 0.9) * K) + ' V' + (Y0 - (s[3] + 0.9) * K) + ' H' + (X0 + (s[1] + 0.9) * K) + ' V' + (Y0 - (lo - 0.9) * K) + 'Z';
          put('path', { d: wrap, fill: 'none', style: 'stroke:var(--gold)', 'stroke-width': 2.2 });
        }
      });
      if (!both) word(X0 + span * K / 2, Y0 - 30 * K, kind === 'fin' ? '一片鳍也放不下了' : kind === 'sheet' ? 'N 和 P 并排放不下了' : '放不下了', 'middle', 't-hot', '700 15px');
      if (far) { word(X0 + 12, Y0 - 34 * K, '左右都没有到头：N 管宽 650 nm，单元高 2,720 nm', 'start', 'f-ink', '600 13px'); word(X0 + 12, Y0 - 24 * K, '上面也没有到头：栅极高 180 nm'); }
      else { put('path', { d: 'M' + X0 + ',14 V354 M' + (X0 + H * K) + ',14 V354', class: 'f-dash', fill: 'none', style: 'stroke:var(--ink3)', 'stroke-dasharray': '5 4' });
        put('path', { d: 'M' + (X0 + 2) + ',24 l7,-4 v8z M' + (X0 + H * K - 2) + ',24 l-7,-4 v8z M' + (X0 + 8) + ',24 H' + (X0 + H * K - 8), style: 'fill:var(--ink2);stroke:var(--ink2)', 'stroke-width': 1.2 });
        word(X0 + H * K / 2, 15, '单元高 ' + H + ' nm', 'middle', 'f-ink', '700 13px'); if (H * K > 220) { word(X0 + 7, 44, '地线这一头'); word(X0 + H * K - 7, 44, '电源线这一头', 'end'); }
        if (H < 262) { put('path', { d: 'M' + (X0 + H * K + 6) + ',24 H' + (X0 + 270 * K) + ' M' + (X0 + 270 * K) + ',16 v16', fill: 'none', style: 'stroke:var(--ink3)', 'stroke-dasharray': '2 4' }); word(X0 + 270 * K - 6, 15, 'ASAP7 到这里：270 nm', 'end'); } }
      // 右边：图例和 50 nm 的尺子
      [['f-data', 'N 管的沟道'], ['f-seq', 'P 管的沟道'], ['f-ctl', '栅极'], ['b-gold', '栅介质'], ['f-io', '硅片']].forEach(function (q, k) { put('rect', { x: 674, y: 60 + k * 26, width: 16, height: q[0] === 'b-gold' ? 4 : 14, class: q[0], 'stroke-width': 1.2 }); word(698, 71 + k * 26, q[1]); });
      put('path', { d: 'M674,214 v8 M674,218 h110 M784,214 v8', class: 'f-wire', fill: 'none', style: 'stroke:var(--ink2)', 'stroke-width': 1.5 }); word(729, 240, '50 nm', 'middle');

      knobs.forEach(function (k) { k.box.style.display = k.kinds.indexOf(kind) < 0 ? 'none' : 'grid'; k.r.max = kind === 'stack' && k.key === 'layers' ? 3 : kind === 'stack' && k.key === 'flat' ? 6 : k.hi; k.r.value = st[k.key]; k.b.textContent = k.key === 'layers' ? st[k.key] + ' 层' : (k.key === 'wide' && both ? +w.toFixed(1) : k.key === 'cell' ? H.toLocaleString('en-US') : st[k.key]) + ' nm'; });
      var near = decay(kind === 'plane', body, st.tox), per = 100 * both / H, least = kind !== 'plane' ? 5 * near : far ? d.short.sky130 : look(d.short.plane, body);
      out.textContent = '';
      [['一只管子的栅宽', one ? +one.toFixed(1) + ' nm' : '没有'], ['每 100 nm 高，N + P', Math.round(per) + ' nm'], ['硅离栅极最远', (kind === 'plane' ? body : +(body / 2).toFixed(2)) + ' nm'], ['漏极影响的衰减长度', near.toFixed(1) + ' nm'], ['沟道大约能短到', Math.round(least) + ' nm']]
        .forEach(function (q) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [q[0]]), h('b', {}, [q[1]])])); });
      var say = st.name ? st.name + '：栅长 ' + st.gate + ' nm。' : '';
      if (!both) say += kind === 'fin' ? '鳍只能一片一片地数，差一点也不行。换成片试试。' : kind === 'sheet' ? '两只管子之间、单元上下两边，一共至少要空出 68 nm。换成上下叠试试。' : '单元再矮就没有地方了。';
      else if (kind === 'plane') say += far ? '电流只从最上面薄薄一层走，每 100 nm 单元高只有 ' + Math.round(per) + ' nm 栅宽。' : '栅宽就是它占的地面。想把沟道做短，只能让耗尽层变浅，也就是多掺杂质。';
      else if (kind === 'fin') say += '每只管子 ' + n + ' 片鳍，鳍高是厚的 ' + (st.high / st.thick).toFixed(1) + ' 倍' + (st.high / st.thick > 9.5 ? '，比拆开手机量到的最瘦的鳍（9.5 倍）还瘦。' : '。') + '鳍越薄，沟道越能做短；鳍越高，栅极越宽。';
      else say += (w < st.wide ? '单元太矮，片只能有 ' + +w.toFixed(1) + ' nm 宽。' : '') + '厚度由长出来的膜决定，宽度由画版图的人决定。' + (kind === 'stack' ? 'N 和 P 不再并排，省下来的地方让单元矮了一截。' : '');
      note.textContent = say;
    }
    draw();
  };
  window.LAB_WIDGETS.node_morph.model = { fin: fin, sheet: sheet, fins: fins, decay: decay };
})();
