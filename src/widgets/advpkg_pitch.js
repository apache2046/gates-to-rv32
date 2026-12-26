// 间距放大镜：把相邻两个连接的中心距从 130 µm 拖到 1 µm，看同一小块裸片上排得下多少个。圆点的大小和间距照比例画。
// 数法和 asic/advpkg/pitch.py 一样，asic/advpkg/widgets.py 用 node 比对。
(function () {
  var NS = 'http://www.w3.org/2000/svg', VIEW = 260, CORNER = 640, RING = 80;
  function area(side, pitch) { var k = Math.floor(1000 * side / pitch + 1e-9); return k * k; }
  function ring(side) { return 4 * Math.max(0, Math.floor((1000 * side - CORNER) / RING + 1e-9)); }
  function who(p) { return p > 105 ? '倒装焊球（C4）' : p > 60 ? '铜柱' : p > 12 ? '微凸点' : p > 5.5 ? '混合键合，量产' : p >= 3 ? '混合键合，规划' : '混合键合，实验'; }
  function big(n) { return n >= 1e8 ? (n / 1e8).toFixed(1) + ' 亿' : n >= 1e5 ? (n / 1e4).toFixed(1) + ' 万' : String(n).replace(/\B(?=(\d{3})+$)/g, ','); }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.advpkg_pitch = function (el) {
    var h = LAB.h, st = { pitch: 130, side: 2.4 }, id = 'advpkg-dots-' + Math.random().toString(36).slice(2, 8);
    function slider(label, min, max, step, put) { var b = h('b', {}), r = h('input', { type: 'range', min: min, max: max, step: step, 'aria-label': label, oninput: function () { put(+r.value); draw(); } }); return { r: r, b: b, el: h('label', { style: 'display:grid;grid-template-columns:8em 190px auto;gap:10px;align-items:center' }, [label, r, b]) }; }
    var sp = slider('中心距', 0, 100, 0.5, function (v) { st.pitch = Math.max(1, Math.round(10 * Math.pow(130, 1 - v / 100)) / 10); }), ss = slider('裸片边长', 1, 33, 0.01, function (v) { st.side = v; });
    var jump = h('div', { class: 'wrow' }, [[130, '130 焊球'], [80, '80 铜柱'], [40, '40 微凸点'], [20, '20'], [9, '9 混合键合'], [3, '3'], [1, '1']].map(function (j) { return h('button', { class: 'b', type: 'button', onclick: function () { st.pitch = j[0]; draw(); } }, [j[1]]); }));
    var svg = h('svg', { viewBox: '-6 -6 316 292', width: 316, height: 292, role: 'img', 'aria-label': '260 微米见方的一小块裸片，圆点是连接' });
    var defs = document.createElementNS(NS, 'defs'), pat = document.createElementNS(NS, 'pattern'), dot = h('circle', { class: 'b-gold' });
    pat.setAttribute('id', id); pat.setAttribute('patternUnits', 'userSpaceOnUse'); pat.appendChild(dot); defs.appendChild(pat); svg.appendChild(defs);
    svg.appendChild(h('rect', { x: 0, y: 0, width: VIEW, height: VIEW, class: 'f-io' }));
    svg.appendChild(h('rect', { x: 0, y: 0, width: VIEW, height: VIEW, fill: 'url(#' + id + ')' }));
    svg.appendChild(h('circle', { cx: 212, cy: 212, r: 35, class: 'f-hot', 'fill-opacity': 0.82 }));
    svg.appendChild(h('text', { x: 212, y: 209, class: 'f-ink', 'text-anchor': 'middle', style: 'font:600 12px var(--font)' }, ['头发丝']));
    svg.appendChild(h('text', { x: 212, y: 224, class: 'f-ink', 'text-anchor': 'middle', style: 'font:12px var(--font)' }, ['约 70 µm']));
    svg.appendChild(h('path', { d: 'M0,268v6M0,271h260M260,268v6', class: 'f-wire' }));
    svg.appendChild(h('text', { x: 130, y: 285, class: 'f-ink2', 'text-anchor': 'middle', style: 'font:12px var(--font)' }, ['260 µm']));
    var out = h('div', { class: 'readouts', style: 'flex:1 0 100%' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(h('div', { class: 'wrow' }, [svg, h('div', { style: 'flex:1;min-width:340px;display:grid;gap:12px' }, [sp.el, jump, ss.el])])); el.appendChild(out); el.appendChild(note);
    function draw() {
      var p = st.pitch, n = area(st.side, p), r = ring(st.side);
      sp.r.value = 100 * (1 - Math.log(p) / Math.log(130)); sp.b.textContent = p + ' µm'; ss.r.value = st.side; ss.b.textContent = st.side.toFixed(2) + ' mm';
      pat.setAttribute('width', p); pat.setAttribute('height', p); dot.setAttribute('cx', p / 2); dot.setAttribute('cy', p / 2); dot.setAttribute('r', 0.3 * p);
      out.textContent = '';
      [['这是', who(p)], ['每平方毫米', big(Math.round(1e6 / p / p)) + ' 个'], ['整颗裸片', big(n) + ' 个'], ['只在边上排一圈焊盘', r + ' 个'], ['多出', r ? big(Math.round(n / r)) + ' 倍' : '排不下一圈']]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', { style: 'font-size:16.5px' }, [x[1]])])); });
      note.textContent = '间距缩到一半，同一块面积上的连接变成 4 倍。圆点直径按间距的六成画，不同办法的真实比例会有出入。';
    }
    draw();
  };
  window.LAB_WIDGETS.advpkg_pitch.model = { area: area, ring: ring };
})();
