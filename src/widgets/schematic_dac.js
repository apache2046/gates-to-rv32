// 几个电阻凑成的数模转换器：给高位、低位各选一个电阻，看四档电压，和屏幕上能出的 64 种颜色。
// 算法和 pcb/sch/dac.py 一样，pcb/sch/widget_check.py 对过。脚的电阻是页面里 id="schematic-data" 的 JSON。
(function () {
  var E24 = [10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91], ALL = [];
  [10, 100].forEach(function (m) { E24.forEach(function (x) { ALL.push(x * m); }); });

  // 汇合点的电压和每只脚的电流：各路 V/R 之和 ÷ 各路 1/R 之和，显示器的 75 Ω 接地也算一路
  function level(ohms, bits, pad, load) {
    var top = 0, bottom = 1 / load, v;
    ohms.forEach(function (x, k) { top += 3.3 * bits[k] / (x + pad); bottom += 1 / (x + pad); });
    v = top / bottom;
    return [v].concat(ohms.map(function (x, k) { return (3.3 * bits[k] - v) / (x + pad); }));
  }
  function levels(ohms, pad, load) { return [0, 1, 2, 3].map(function (k) { return level(ohms, [k >> 1, k & 1], pad, load || 75)[0]; }); }
  function error(ohms, pad) { return Math.max.apply(null, levels(ohms, pad).map(function (v, k) { return Math.abs(v - 0.7 * k / 3); })); }
  function best(pad) {
    var out = [1e9];
    ALL.forEach(function (hi) { ALL.forEach(function (lo) { if (hi < lo) { var e = error([hi, lo], pad); if (e < out[0]) out = [e, hi, lo]; } }); });
    return out;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.schematic_dac = function (el) {
    var h = LAB.h, pads = JSON.parse(document.getElementById('schematic-data').textContent).pads, st = { hi: 470, lo: 470, pad: 0, load: 75 }, art = h('div', {}), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote' });
    function pick(label, key) {
      var b = h('b', { style: 'min-width:4.4em' }), i = h('input', { type: 'range', min: 0, max: ALL.length - 1, step: 1, 'aria-label': label, oninput: function () { st[key] = ALL[+i.value]; draw(); } }), l = h('label', {}, [label, i, b]);
      l.show = function () { i.value = ALL.indexOf(st[key]); b.textContent = st[key] + ' Ω'; };
      return l;
    }
    var a = pick('高位的电阻', 'hi'), b = pick('低位的电阻', 'lo');
    var segs = pads.map(function (p, k) { return h('button', { type: 'button', onclick: function () { st.pad = k; draw(); } }, [p.name.replace('FPGA iCE40UP5K', 'FPGA').replace('自己的芯片，', '自己的，').replace(' 的单元', '')]); });
    var cable = h('button', { class: 'b', type: 'button', 'aria-pressed': 'false', onclick: function () { st.load = st.load === 75 ? 1e6 : 75; draw(); } }, ['拔掉显示器']);
    el.appendChild(h('div', { class: 'wrow' }, [a, b]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['谁在推', h('span', { class: 'seg' }, segs)])]));
    el.appendChild(h('div', { class: 'wrow' }, [h('button', { class: 'b', type: 'button', onclick: function () { var x = best(pads[st.pad].pad); st.hi = x[1]; st.lo = x[2]; draw(); } }, ['让程序试遍每一对']),
      h('button', { class: 'b', type: 'button', onclick: function () { st.hi = 390; st.lo = 820; draw(); } }, ['390 和 820']), cable]));
    el.appendChild(art); el.appendChild(out); el.appendChild(note);

    function draw() {
      a.show(); b.show();
      segs.forEach(function (s, k) { s.className = st.pad === k ? 'on' : ''; });
      cable.setAttribute('aria-pressed', String(st.load !== 75));
      var pad = pads[st.pad].pad, ohms = [st.hi, st.lo], v = levels(ohms, pad, st.load), g = h('svg', { viewBox: '0 0 840 262', width: 840, height: 262, role: 'img', 'aria-label': '四档电压和六十四种颜色', style: 'max-width:100%;height:auto;display:block' });
      function add(tag, at) { g.appendChild(h(tag, at)); }
      function text(x, y, t, anchor, css) { add('text', { x: x, y: y, 'text-anchor': anchor || 'middle', style: 'fill:var(--ink2);font:12px var(--font);' + (css || ''), text: t }); }
      var top = Math.max(0.8, Math.ceil(v[3] * 10.5) / 10), Y = function (x) { return 222 - 180 * x / top; }, shade = function (x) { return Math.round(255 * Math.max(0, Math.min(1, x / 0.7))); };
      text(6, 16, '一种颜色的四档', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      v.forEach(function (x, k) {
        var cx = 78 + 82 * k, want = 0.7 * k / 3;
        add('rect', { x: cx - 25, y: Y(x), width: 50, height: Math.max(1, 222 - Y(x)), rx: 4, style: 'fill:rgb(' + shade(x) + ',0,0);stroke:var(--line2,var(--line));stroke-width:1.2' });
        add('line', { x1: cx - 34, x2: cx + 34, y1: Y(want), y2: Y(want), style: 'stroke:var(--ink);stroke-width:2;stroke-dasharray:5 4' });
        text(cx, Math.min(Y(x), Y(want)) - 7, x.toFixed(3) + ' V', 'middle', 'fill:var(--ink);font:650 12px var(--font)');
        text(cx, 240, (k >> 1) + '' + (k & 1), 'middle', 'font:650 13px var(--mono)');
      });
      text(200, 258, '虚线：0 到 0.7 V 三等分');
      text(440, 16, '三种颜色各四档，凑出 64 种', 'start', 'fill:var(--ink);font:650 13px var(--font)');
      for (var k = 0; k < 64; k++) {
        var R = v[k >> 4], G = v[k >> 2 & 3], B = v[k & 3], x = 440 + (k & 3) * 23 + (k >> 4 & 1) * 100 + (k >> 5) * 200, y = 34 + (k >> 2 & 3) * 23;
        add('rect', { x: x, y: y, width: 21, height: 21, rx: 3, style: 'fill:rgb(' + [R, G, B].map(shade).join() + ');stroke:var(--line);stroke-width:.6' });
      }
      var grey = [0, 1, 2, 3].map(function (i) { return v[i]; });
      grey.forEach(function (x, i) { add('rect', { x: 440 + i * 99, y: 150, width: 95, height: 72, rx: 4, style: 'fill:rgb(' + [x, x, x].map(shade).join() + ');stroke:var(--line)' }); });
      text(636, 240, '黑、两档灰、白：分得匀不匀，看这一排');
      art.textContent = ''; art.appendChild(g);
      var off = Math.max.apply(null, v.map(function (x, i) { return Math.abs(x - 0.7 * i / 3); })), worst = 0, white = level(ohms, [1, 1], pad, st.load);
      [1, 2, 3].forEach(function (i) { level(ohms, [i >> 1, i & 1], pad, st.load).slice(1).forEach(function (x) { worst = Math.max(worst, Math.abs(x)); }); });
      out.textContent = '';
      [['离等分最远', (1000 * off).toFixed(0) + ' mV'], ['白色', v[3].toFixed(2) + ' V'], ['一只脚最多', (1000 * worst).toFixed(1) + ' mA'], ['三种颜色全亮', (3000 * (white[1] + white[2])).toFixed(1) + ' mA']]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = st.load !== 75 ? '没有插显示器，就没有那 75 Ω：汇合点的电压由两个电阻平分，全亮是 3.3 V。所以空着插座去量，量到的不是屏幕上的电压。'
        : v[3] > 0.77 ? '白色太亮：超过 0.7 V 的部分，显示器会削掉，上面两档看上去一样。' : off > 0.03 ? '台阶不匀，或者白色不够亮。高位的那一路，电流大约应当是低位的两倍。' : '台阶是匀的，白色也够亮。';
    }
    draw();
  };
  window.LAB_WIDGETS.schematic_dac.model = { level: level, levels: levels, error: error, best: best };
})();
