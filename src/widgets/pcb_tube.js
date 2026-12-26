// 过孔计算器：过孔是一根空心的铜管。公式和 pcb/basics/copper.py 一样，用 pcb/basics/jscheck.py 比对。
(function () {
  'use strict';
  var RHO = 1.72e-5, THICK = 0.035, MIL2 = 0.0254 * 0.0254;
  // 孔径 mm，孔壁 µm，板厚 mm，并联几个：一个过孔的截面，合起来的电阻、电流，相当于多宽的走线
  function model(d, um, length, n) {
    var t = um / 1000, area = Math.PI * (d + t) * t, amp = 0.048 * Math.pow(10, 0.44) * Math.pow(area / MIL2, 0.725);
    return { area: area, ohm: RHO * length / area / n, amp: amp * n, width: n * area / THICK, full: Math.PI * Math.pow(d / 2 + t, 2) };
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pcb_tube = function (el) {
    var h = LAB.h, st = { d: 0.3, um: 18, l: 1.6, n: 1 };
    function slider(label, key, min, max, step, fmt) {
      var b = h('b', {}), r = h('input', { type: 'range', min: min, max: max, step: step, 'aria-label': label, oninput: function () { st[key] = +r.value; draw(); } });
      return { el: h('label', { style: 'display:grid;grid-template-columns:7em 190px auto;gap:10px;align-items:center' }, [label, r, b]), show: function () { r.value = st[key]; b.textContent = fmt(st[key]); } };
    }
    var ctl = [slider('孔径', 'd', 0.1, 1.2, 0.05, function (v) { return v.toFixed(2) + ' mm'; }), slider('孔壁的铜', 'um', 10, 40, 1, function (v) { return v + ' µm'; }), slider('板子多厚', 'l', 0.4, 3.2, 0.2, function (v) { return v.toFixed(1) + ' mm'; }), slider('并排打几个', 'n', 1, 12, 1, function (v) { return v + ' 个'; })];
    var svg = h('svg', { viewBox: '0 0 360 200', width: 360, height: 200, role: 'img', 'aria-label': '过孔的横截面，旁边是一样多铜的走线，同一个比例' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(h('div', { class: 'wrow', style: 'gap:10px 34px' }, [svg, h('div', { style: 'display:grid;gap:10px' }, ctl.map(function (c) { return c.el; }))])); el.appendChild(out); el.appendChild(note);
    function text(x, y, s, cls, anchor) { return h('text', { x: x, y: y, class: cls || 'f-ink2', 'text-anchor': anchor || 'middle', style: 'font:12px var(--font)' }, [s]); }
    function draw() {
      ctl.forEach(function (c) { c.show(); });
      var m = model(st.d, st.um, st.l, st.n), one = m.width / st.n, t = st.um / 1000, s = Math.min(320, 150 / (st.d + 2 * t), 180 / one), r = st.d / 2 * s;
      svg.textContent = '';
      svg.appendChild(h('circle', { cx: 84, cy: 88, r: r + t * s / 2, 'stroke-width': Math.max(1, t * s), class: 'b-none s-seq' }));
      svg.appendChild(text(84, 92, st.d.toFixed(2) + ' mm'));
      svg.appendChild(text(84, 190, '一个过孔的截面'));
      svg.appendChild(h('rect', { x: 270 - one * s / 2, y: 88 - THICK * s / 2, width: one * s, height: Math.max(1, THICK * s), class: 'b-seq' }));
      svg.appendChild(text(270, 72, one.toFixed(2) + ' mm 宽'));
      svg.appendChild(text(270, 190, '铜一样多的走线，厚 35 µm'));
      svg.appendChild(text(180, 92, '='));
      out.textContent = '';
      [['一个过孔的铜', m.area.toFixed(4) + ' mm²'], ['合起来相当于走线宽', m.width.toFixed(2) + ' mm'], ['合起来的电阻', (m.ohm * 1000).toFixed(2) + ' mΩ'], ['热 10 °C 时能走', m.amp.toFixed(2) + ' A']].forEach(function (r) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [r[0]]), h('b', {}, [r[1]])])); });
      note.textContent = '同样粗细的一根实心铜柱，铜是它的 ' + (m.full / m.area).toFixed(1) + ' 倍。电流用 IPC-2221 的经验公式算，偏保守。';
    }
    draw();
  };
  window.LAB_WIDGETS.pcb_tube.model = model;
})();
