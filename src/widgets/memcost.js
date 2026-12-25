// 一块 32 位宽的存储器做成多大：触发器、触发器加时钟门控、锁存器、SRAM 硬宏，四个正方形按同一个比例画，旁边是整颗处理器核。
// 256 个字以内的三种单元做法是真的综合出来的；更大的按 256 个字时每一位的面积推算。SRAM 从真实的宏里挑，拼起来面积最小的那一种。
(function () {
  function model(D, pdk, words) {
    var P = D[pdk], best = null, out = P.ways.map(function (w) {
      var last = w.pts[w.pts.length - 1], hit = null;
      w.pts.forEach(function (p) { if (p[0] === words) hit = p[1]; });
      return { name: w.name, area: hit === null ? last[1] * words / last[0] : hit, how: hit === null ? '按每位面积推算' : '综合得到' };
    });
    P.macros.forEach(function (m) {
      var n = (32 / m.width) * Math.ceil(words / m.words), a = n * m.area;
      if (!best || a < best.area) best = { area: a, n: n, m: m };
    });
    out.push({ name: 'SRAM 硬宏', area: best.area, how: best.n + ' 块 ' + best.m.words + ' × ' + best.m.width + ' 位' });
    return out;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.memcost = function (el) {
    var h = LAB.h, NS = 'http://www.w3.org/2000/svg', D = JSON.parse(document.getElementById('memcost-data').textContent), st = { pdk: 'sky130', lw: 8 };
    var ROLE = ['seq', 'data', 'mem', 'gold'];
    function cap(w) { var b = w * 4; return b < 1024 ? b + ' B' : b / 1024 + ' KiB'; }
    function mm2(a) { return a >= 1e5 ? (a / 1e6).toFixed(a >= 1e7 ? 1 : 2) + ' mm²' : Math.round(a).toLocaleString('en-US') + ' µm²'; }
    function node(tag, at, txt) { var e = document.createElementNS(NS, tag); for (var k in at) e.setAttribute(k, at[k]); if (txt !== undefined) e.textContent = txt; return e; }
    var seg = h('div', { class: 'seg', role: 'group', 'aria-label': '工艺' });
    ['sky130', 'ihp'].forEach(function (p) { seg.appendChild(h('button', { type: 'button', 'data-p': p, onclick: function () { st.pdk = p; draw(); } }, [D[p].name])); });
    var show = h('b', {}), r = h('input', { type: 'range', min: 4, max: 14, step: 1, value: st.lw, 'aria-label': '容量', oninput: function () { st.lw = +r.value; draw(); } });
    r.style.width = '260px';
    var lab = 'display:inline-flex;gap:10px;align-items:center;font:600 13.5px var(--font);color:var(--ink2)';
    var ctl = h('div', {}, [h('label', { style: lab }, ['工艺', seg]), h('label', { style: lab }, ['容量', r, show])]);
    ctl.style.cssText = 'display:flex;flex-wrap:wrap;gap:12px 30px';
    var svg = document.createElementNS(NS, 'svg'), note = h('div', { class: 'wnote' });
    svg.setAttribute('viewBox', '0 0 840 290'); svg.setAttribute('width', '840'); svg.setAttribute('height', '290'); svg.setAttribute('role', 'img');
    svg.style.cssText = 'max-width:100%;height:auto;margin-top:12px';
    el.appendChild(ctl); el.appendChild(svg); el.appendChild(note);

    function draw() {
      var words = 1 << st.lw, core = D[st.pdk].core, ws = model(D, st.pdk, words), min = Math.min.apply(null, ws.map(function (w) { return w.area; }));
      var k = 148 / Math.sqrt(Math.max(core, Math.max.apply(null, ws.map(function (w) { return w.area; })))), base = 176;
      show.textContent = words.toLocaleString('en-US') + ' × 32 位 = ' + cap(words);
      [].forEach.call(seg.children, function (b) { var on = b.getAttribute('data-p') === st.pdk; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
      svg.textContent = '';
      svg.setAttribute('aria-label', ws.map(function (w) { return w.name + ' ' + mm2(w.area); }).join('；') + '；处理器核 ' + mm2(core));
      ws.concat([{ name: '处理器核 core_trap', area: core, how: '放在旁边比一比', ref: 1 }]).forEach(function (w, i) {
        var cx = 84 + i * 168, s = Math.max(2, k * Math.sqrt(w.area)), win = !w.ref && w.area === min;
        svg.appendChild(node('rect', { x: cx - s / 2, y: base - s, width: s, height: s, rx: s > 12 ? 3 : 0, class: 'f-' + (w.ref ? 'io' : ROLE[i]), 'stroke-width': win ? 2.6 : 1.3, 'stroke-dasharray': w.ref ? '5 4' : 'none' }));
        svg.appendChild(node('text', { x: cx, y: base + 24, 'text-anchor': 'middle', class: 'f-ink', 'font-size': 13.5, 'font-weight': 700 }, w.name));
        svg.appendChild(node('text', { x: cx, y: base + 46, 'text-anchor': 'middle', class: 'f-ink', 'font-size': 14.5, 'font-weight': win ? 700 : 500 }, mm2(w.area)));
        svg.appendChild(node('text', { x: cx, y: base + 67, 'text-anchor': 'middle', class: 'f-ink2', 'font-size': 12 }, w.ref ? w.how : '每位 ' + (w.area / words / 32).toFixed(1) + ' µm²'));
        if (!w.ref) svg.appendChild(node('text', { x: cx, y: base + 86, 'text-anchor': 'middle', class: 'f-ink2', 'font-size': 12 }, w.how));
        if (win) svg.appendChild(node('text', { x: cx, y: base + 107, 'text-anchor': 'middle', class: 't-mem', 'font-size': 13, 'font-weight': 700 }, '面积最小'));
      });
      var best = ws.filter(function (w) { return w.area === min; })[0], q = ws[0].area / min, c = min / core;
      note.textContent = cap(words) + '：最省的是' + (/^[A-Z]/.test(best.name) ? ' ' : '') + best.name + '，触发器是它的 ' + q.toFixed(1) + ' 倍；它的大小是处理器核的 ' + (c < 0.1 ? c.toFixed(2) : c.toFixed(1)) + ' 倍。五个正方形的比例相同，拖动时整张图会一起缩放。';
    }
    draw();
  };
  window.LAB_WIDGETS.memcost.model = model;
})();
