// 光刻能印多细：选光、镜头、光源的形状和线宽，看镜头收到哪几级衍射光，晶圆上还剩多少明暗，胶留下来多宽。
// 算法和 asic/fab/litho1d.py 一一对应（标量、部分相干、一刀切的门槛），两边比对过：dev/fab_widgets.py。
(function () {
  var SRC = { point: { n: 81, inside: function (x, y) { return x * x + y * y <= 0.05 * 0.05; } }, circle: { n: 41, inside: function (x, y) { return x * x + y * y <= 0.5 * 0.5; } }, wide: { n: 41, inside: function (x, y) { return x * x + y * y <= 0.8 * 0.8; } },
    ring: { n: 41, inside: function (x, y) { var r = x * x + y * y; return 0.6 * 0.6 <= r && r <= 0.9 * 0.9; } }, dipole: { n: 61, inside: function (x, y) { return Math.pow(Math.abs(x) - 0.8, 2) + y * y <= 0.15 * 0.15; } } };
  var made = {};
  function source(kind) {
    if (made[kind]) return made[kind];
    var s = SRC[kind], pts = [], i, j;
    for (i = 0; i < s.n; i++) for (j = 0; j < s.n; j++) { var x = 2 * (i + 0.5) / s.n - 1, y = 2 * (j + 0.5) / s.n - 1; if (s.inside(x, y)) pts.push([x, y]); }
    return (made[kind] = pts);
  }
  // 掩膜的第 m 级衍射光有多强（振幅）：不透光的线，宽 line，周期 pitch
  function order(line, pitch, m) { var d = line / pitch; return m ? -Math.sin(Math.PI * m * d) / (Math.PI * m) : 1 - d; }
  function image(xs, line, pitch, o, src) {
    var step = o.lam / pitch / o.na, reach = Math.floor(2 / step) + 1, group = {}, out = xs.map(function () { return 0; }), m, amp = {}, index = o.index || 1, z = o.defocus || 0;
    for (m = -reach; m <= reach; m++) amp[m] = Math.abs(m) < 200 ? order(line, pitch, m) : 0;
    src.forEach(function (p) {
      var got = [], y = Math.abs(p[1]);
      for (m = -reach; m <= reach; m++) if (Math.abs(amp[m]) > 1e-12 && Math.pow(p[0] + m * step, 2) + p[1] * p[1] <= 1 + 1e-9) got.push(m);
      var key = got.join() + (z ? '|' + p[0].toFixed(9) + '|' + y.toFixed(9) : '');
      if (group[key]) group[key].w += 1 / src.length; else group[key] = { w: 1 / src.length, got: got, x: p[0], y: y };
    });
    Object.keys(group).forEach(function (key) {
      var g = group[key], c = g.got.map(function (m) {
        if (!z) return [amp[m], 0];
        var r2 = Math.min(Math.pow(g.x + m * step, 2) + g.y * g.y, 1), f = 2 * Math.PI * z / o.lam * (Math.sqrt(index * index - o.na * o.na * r2) - index);
        return [amp[m] * Math.cos(f), amp[m] * Math.sin(f)];
      });
      xs.forEach(function (x, i) {
        var re = 0, im = 0;
        g.got.forEach(function (m, j) { var a = 2 * Math.PI * m * x / pitch, cs = Math.cos(a), sn = Math.sin(a); re += c[j][0] * cs - c[j][1] * sn; im += c[j][0] * sn + c[j][1] * cs; });
        out[i] += g.w * (re * re + im * im);
      });
    });
    return out;
  }
  function contrast(line, pitch, o, src) {
    var xs = [], i; for (i = 0; i <= 30; i++) xs.push(pitch * i / 60);
    var v = image(xs, line, pitch, o, src), a = Math.max.apply(null, v), b = Math.min.apply(null, v);
    return (a - b) / (a + b);
  }
  function level(target, pitch, o, src) { return image([target / 2], target, pitch, o, src)[0]; }
  function printed(line, pitch, o, src, lev) {
    var xs = [], i, a, b, j; for (i = 0; i <= 64; i++) xs.push(pitch / 2 * i / 64);
    var v = image(xs, line, pitch, o, src);
    if (v[0] >= lev) return 0;
    for (i = 1; i <= 64; i++) if (v[i] >= lev) {
      a = xs[i - 1]; b = xs[i];
      for (j = 0; j < 20; j++) { var mid = (a + b) / 2; if (image([mid], line, pitch, o, src)[0] < lev) a = mid; else b = mid; }
      return a + b;
    }
    return pitch;
  }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.fab_k1 = function (el) {
    var h = LAB.h, NS = 'http://www.w3.org/2000/svg', timer = 0;
    // 名字、波长、介质的折射率、NA 的范围和起点、线宽的范围和起点
    var LIGHT = [['i 线 365', 365, 1, 0.4, 0.65, 0.65, 120, 900, 400], ['KrF 248', 248, 1, 0.4, 0.93, 0.7, 60, 500, 150], ['ArF 193', 193, 1, 0.5, 0.93, 0.93, 40, 300, 80], ['ArF 加水', 193, 1.44, 0.9, 1.35, 1.35, 28, 150, 45], ['EUV 13.5', 13.5, 1, 0.25, 0.55, 0.33, 5, 50, 16]];
    var SHAPE = [['几乎一个点', 'point'], ['圆 0.5', 'circle'], ['圆 0.8', 'wide'], ['环', 'ring'], ['双极', 'dipole']];
    var st = { light: 1, shape: 'circle', na: 0.7, line: 150, gap: 1, z: 0 };
    function node(tag, at, kids) { var e = document.createElementNS(NS, tag); for (var a in at) e.setAttribute(a, at[a]); (kids || []).forEach(function (c) { e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); }); return e; }
    function seg(items, pick, label) { var s = h('div', { class: 'seg', role: 'group', 'aria-label': label, style: 'flex-wrap:wrap' }); items.forEach(function (t, i) { s.appendChild(h('button', { type: 'button', style: 'font-family:var(--font)', onclick: function () { pick(i); draw(); } }, [t[0]])); }); return s; }
    function range(label, key) {
      var b = h('b', {}), r = h('input', { type: 'range', style: 'width:180px', 'aria-label': label, oninput: function () { st[key] = +r.value; b.textContent = r.show(st[key]); clearTimeout(timer); timer = setTimeout(draw, 30); } });
      return { el: h('label', { style: 'display:grid;grid-template-columns:8.2em 180px 6em;gap:10px;align-items:center' }, [label, r, b]), r: r, b: b };
    }
    var lights = seg(LIGHT, function (i) { st.light = i; st.na = LIGHT[i][5]; st.line = LIGHT[i][8]; st.z = 0; }, '光的波长'), shapes = seg(SHAPE, function (i) { st.shape = SHAPE[i][1]; }, '光源的形状');
    var rs = { na: range('镜头的 NA', 'na'), line: range('掩膜上的线宽', 'line'), gap: range('线之间的空隙', 'gap'), z: range('晶圆离开焦面', 'z') };
    var svg = node('svg', { viewBox: '0 0 800 300', width: '100%', role: 'img', 'aria-label': '左边是镜头收到的衍射光，右边是晶圆上的亮度' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote' });
    svg.style.cssText = 'max-width:800px;height:auto;display:block;margin:6px auto';
    var grid = h('div', { style: 'display:flex;flex-wrap:wrap;gap:6px 26px' }, [rs.line.el, rs.na.el, rs.gap.el, rs.z.el]);
    [h('div', { class: 'wrow' }, [h('label', {}, ['光', lights]), h('label', {}, ['光源', shapes])]), h('div', { class: 'wrow' }, [grid]), svg, out, note].forEach(function (e) { el.appendChild(e); });
    function set(k, lo, hi, step, show) { var r = rs[k].r; r.min = lo; r.max = hi; r.step = step; st[k] = Math.min(Math.max(st[k], lo), hi); r.value = st[k]; r.show = show; rs[k].b.textContent = show(st[k]); }
    function text(x, y, s, cls, anchor, size) { return node('text', { x: x, y: y, class: cls || 'f-ink2', 'text-anchor': anchor || 'middle', 'font-size': size || 12.5 }, [s]); }
    function blob(cx, cy, R, cls, extra) {                             // 光源的像
      var a = { class: cls }, g = node('g', extra || {}), add = function (x, r) { g.appendChild(node('circle', { cx: cx + x * R, cy: cy, r: r * R, class: cls })); };
      if (st.shape === 'point') add(0, 0.06); else if (st.shape === 'circle') add(0, 0.5); else if (st.shape === 'wide') add(0, 0.8);
      else if (st.shape === 'dipole') { add(-0.8, 0.15); add(0.8, 0.15); }
      else { a.d = ring(cx, cy, 0.9 * R) + ring(cx, cy, 0.6 * R); a['fill-rule'] = 'evenodd'; g.appendChild(node('path', a)); }
      return g;
    }
    function ring(x, y, r) { return 'M' + (x - r) + ',' + y + 'a' + r + ',' + r + ' 0 1 0 ' + 2 * r + ',0a' + r + ',' + r + ' 0 1 0 ' + -2 * r + ',0z'; }
    function draw() {
      var L = LIGHT[st.light], nmMax = Math.round(L[1] / L[3] / L[3]);
      set('na', L[3], L[4], 0.01, function (v) { return v.toFixed(2); }); set('line', L[6], L[7], L[7] > 100 ? 2 : 0.5, function (v) { return v + ' nm'; });
      set('gap', 1, 5, 0.25, function (v) { return v + ' 倍线宽'; }); set('z', 0, nmMax, nmMax > 200 ? 10 : 1, function (v) { return v + ' nm'; });
      [].forEach.call(lights.children, function (b, i) { b.className = i === st.light ? 'on' : ''; b.setAttribute('aria-pressed', i === st.light); });
      [].forEach.call(shapes.children, function (b, i) { b.className = SHAPE[i][1] === st.shape ? 'on' : ''; b.setAttribute('aria-pressed', SHAPE[i][1] === st.shape); });
      var o = { lam: L[1], na: st.na, index: L[2], defocus: st.z }, src = source(st.shape), pitch = st.line * (1 + st.gap), step = o.lam / pitch / o.na, k1 = st.line * o.na / o.lam;
      var con = contrast(st.line, pitch, o, src), flat = con < 1e-6, sharp = { lam: o.lam, na: o.na, index: o.index, defocus: 0 }, dense = contrast(st.line, 2 * st.line, sharp, src) < 1e-6;
      var lev = level(st.line, 2 * st.line, sharp, src), w = flat || dense ? 0 : printed(st.line, pitch, o, src, lev);
      svg.textContent = '';
      // 左：镜头
      var cx = 172, cy = 148, R = 74, clip = 'fab-k1-lens';
      svg.appendChild(node('defs', {}, [node('clipPath', { id: clip }, [node('circle', { cx: cx, cy: cy, r: R })]), node('clipPath', { id: clip + '2' }, [node('rect', { x: 4, y: 30, width: 336, height: 232 })])]));
      var far = node('g', { 'clip-path': 'url(#' + clip + '2)', opacity: 0.45 }), near = node('g', { 'clip-path': 'url(#' + clip + ')' });
      [0, 1, -1, 2, -2].forEach(function (m) { if (m && Math.abs(order(st.line, pitch, m)) < 1e-9) return; far.appendChild(blob(cx + m * step * R, cy, R, 'f-io')); near.appendChild(blob(cx + m * step * R, cy, R, m ? 'f-data' : 'f-seq', { opacity: 0.8 })); });
      svg.appendChild(far); svg.appendChild(near);
      svg.appendChild(node('circle', { cx: cx, cy: cy, r: R, class: 'b-none s-ink', 'stroke-width': 2 }));
      // 几级挤在一起的时候，±1 的字往上挪，±2 的往下挪，各朝外写，免得叠住
      var tight = step * R < 26;
      [0, 1, -1, 2, -2].forEach(function (m) {
        var x = cx + m * step * R, up = tight && m;
        if (x < 14 || x > 330 || (m && Math.abs(order(st.line, pitch, m)) <= 1e-9)) return;
        svg.appendChild(text(x + (up ? (m > 0 ? -4 : 4) : 0), cy + 5 + (up ? (Math.abs(m) === 1 ? -17 : 17) : 0), m > 0 ? '+' + m : String(m), 'f-ink', up ? (m > 0 ? 'start' : 'end') : 'middle', 13));
      });
      svg.appendChild(text(cx, 18, '镜头里：每一级衍射光落在哪里', 'f-ink', 'middle', 13)); svg.appendChild(text(cx, 290, '圆圈是镜头。彩色的收得到，灰的跑掉了'));
      // 右：亮度
      var x0 = 392, W = 390, top = 60, H = 150, span = 3 * pitch, X = function (x) { return x0 + (x + span / 2) / span * W; }, xs = [], i, max = 1.35;
      for (i = 0; i <= 180; i++) xs.push(-span / 2 + span * i / 180);
      var v = image(xs, st.line, pitch, o, src), Y = function (a) { return top + H - H * Math.min(a, max) / max; };
      for (i = -1; i <= 1; i++) {
        svg.appendChild(node('rect', { x: X(i * pitch - st.line / 2), y: 32, width: st.line / span * W, height: 12, class: 'b-ink' }));
        if (w > 0 && w < pitch) svg.appendChild(node('rect', { x: X(i * pitch - w / 2), y: 232, width: w / span * W, height: 24, class: 'f-gold', 'stroke-width': 1.2 }));
      }
      if (w >= pitch) svg.appendChild(node('rect', { x: x0, y: 232, width: W, height: 24, class: 'f-gold', 'stroke-width': 1.2 }));
      [0, 0.5, 1].forEach(function (a) { svg.appendChild(node('line', { x1: x0, x2: x0 + W, y1: Y(a), y2: Y(a), class: 's-line' })); svg.appendChild(text(x0 - 6, Y(a) + 4, String(a), 'f-dim', 'end', 11)); });
      svg.appendChild(node('polyline', { points: xs.map(function (x, j) { return X(x).toFixed(1) + ',' + Y(v[j]).toFixed(1); }).join(' '), class: 'b-none s-data', 'stroke-width': 2.4 }));
      if (!flat && !dense) { svg.appendChild(node('line', { x1: x0, x2: x0 + W, y1: Y(lev), y2: Y(lev), class: 's-hot', 'stroke-dasharray': '5 4', 'stroke-width': 1.4 })); }
      svg.appendChild(node('line', { x1: x0, x2: x0 + W, y1: 256, y2: 256, class: 's-ink', 'stroke-width': 1.4 }));
      svg.appendChild(text(x0 + W / 2, 18, '上：掩膜；中：晶圆上的亮度；下：留下来的胶', 'f-ink', 'middle', 13));
      svg.appendChild(text(x0 + W / 2, 290, w ? '虚线是门槛：比它暗的地方，胶留下来' : '没有东西印出来'));
      out.textContent = '';
      [['k1 = 线宽 × NA ÷ 波长', k1.toFixed(2)], ['对比度', (100 * con).toFixed(0) + '%'], ['印出来的线宽', w ? (w >= pitch ? '连成一片' : w.toFixed(st.line < 60 ? 1 : 0) + ' nm') : '没有'], ['焦深约 波长 ÷ NA²', Math.round(o.lam / o.na / o.na) + ' nm']].forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = flat ? '第 1 级一点也没有收到：晶圆上只有一片均匀的灰。' + (step > 2 ? '第 0 级和第 1 级隔得比镜头还宽，换什么光源都没有用。' : '换一种光源，让光斜着进来试试。')
        : dense ? '曝光量按等宽的线来定，可是等宽的线已经印不出来了。' : con < 0.35 ? '有明暗，但是很淡：曝光量稍有变化，线宽就变得很厉害。'
        : Math.abs(w - st.line) > 0.06 * st.line ? '掩膜上画 ' + st.line + ' nm，印出来 ' + w.toFixed(0) + ' nm：旁边的线离得远近不同，或者离了焦，印出来就不一样宽。' : '印得出来，宽度也对。';
    }
    draw();
  };
  window.LAB_WIDGETS.fab_k1.model = { source: source, image: image, contrast: contrast, level: level, printed: printed };
})();
