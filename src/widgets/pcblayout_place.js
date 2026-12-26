// 摆放：拖着 count4 的器件走，飞线跟着变。器件、网表、四种现成的摆法来自 pcb/layout/place.py；
// 飞线、交叉、重叠、退火的算法和它一样（pcb/layout/widget_check.py 拿两边算出来的数对过）。
(function () {
  'use strict';
  function turn(x, y, deg) {                                   // 逆时针，y 朝下
    var a = deg * Math.PI / 180, c = Math.round(Math.cos(a)), s = Math.round(Math.sin(a));
    return [x * c + y * s, -x * s + y * c];
  }
  function tree(pts) {                                         // 最小生成树，和 pcb/flow/lib/ratsnest.py 一样
    var seen = {}, left = [], out = [], near = [], i, k, b, d;
    pts.forEach(function (p) { var key = p.join(); if (!seen[key]) { seen[key] = 1; left.push(p); } });
    for (i = 1; i < left.length; i++) near.push([left[i], Math.hypot(left[i][0] - left[0][0], left[i][1] - left[0][1]), left[0]]);
    while (near.length) {
      for (b = 0, i = 1; i < near.length; i++) if (near[i][1] < near[b][1]) b = i;
      k = near.splice(b, 1)[0]; out.push([k[2], k[0], k[1]]);
      near.forEach(function (q) { d = Math.hypot(q[0][0] - k[0][0], q[0][1] - k[0][1]); if (d < q[1]) { q[1] = d; q[2] = k[0]; } });
    }
    return out;
  }
  function Model(D) {
    var pins = {}, of = {}, M = this;
    D.parts.forEach(function (p) {
      of[p.ref] = [];
      p.pads.forEach(function (q) { if (q[4]) { (pins[q[4]] = pins[q[4]] || []).push([p.ref, q[0], q[1]]); if (of[p.ref].indexOf(q[4]) < 0) of[p.ref].push(q[4]); } });
    });
    M.nets = Object.keys(pins); M.of = of; M.box = {};
    D.parts.forEach(function (p) { M.box[p.ref] = p.box; });
    M.where = function (at, ref, x, y) { var t = at[ref], q = turn(x, y, t[2]); return [Math.round((t[0] + q[0]) * 1e4) / 1e4, Math.round((t[1] + q[1]) * 1e4) / 1e4]; };
    M.lines = function (at, n) { return tree(pins[n].map(function (p) { return M.where(at, p[0], p[1], p[2]); })); };
    M.net = function (at, n) { return M.lines(at, n).reduce(function (s, q) { return s + q[2]; }, 0); };
    M.total = function (at) { return M.nets.reduce(function (s, n) { return s + M.net(at, n); }, 0); };
    M.each = function (at) { return D.near.map(function (q) { var a = M.where(at, q[0], q[1], q[2]), b = M.where(at, q[3], q[4], q[5]); return Math.hypot(a[0] - b[0], a[1] - b[1]); }); };
    M.far = function (at) { return M.each(at).reduce(function (s, d) { return s + d; }, 0); };
    M.frame = function (at, ref) {
      var b = M.box[ref], t = at[ref], p = turn(b[0], b[1], t[2]), q = turn(b[2], b[3], t[2]);
      return [t[0] + Math.min(p[0], q[0]), t[1] + Math.min(p[1], q[1]), t[0] + Math.max(p[0], q[0]), t[1] + Math.max(p[1], q[1])];
    };
    M.clash = function (at, ref) {                             // 它出界，或者压着谁
      var f = M.frame(at, ref);
      if (f[0] < 0.5 || f[1] < 0.5 || f[2] > D.w - 0.5 || f[3] > D.h - 0.5) return true;
      return D.parts.some(function (p) { if (p.ref === ref) return false; var g = M.frame(at, p.ref); return f[0] < g[2] && g[0] < f[2] && f[1] < g[3] && g[1] < f[3]; });
    };
    M.crossings = function (at) {
      var all = [], n = 0, i, k, a, b, side = function (p, q, r) { return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]); };
      M.nets.forEach(function (m) { M.lines(at, m).forEach(function (q) { all.push([m, q[0], q[1]]); }); });
      for (i = 0; i < all.length; i++) for (k = i + 1; k < all.length; k++) {
        a = all[i]; b = all[k];
        if (a[0] !== b[0] && side(a[1], a[2], b[1]) * side(a[1], a[2], b[2]) < 0 && side(b[1], b[2], a[1]) * side(b[1], b[2], a[2]) < 0) n++;
      }
      return n;
    };
    // 只有人知道的四件事，一件一件查
    M.human = function (at) {
      var j = M.frame(at, 'J1'), d = ['D1', 'D2', 'D3', 'D4'].map(function (r) { return at[r]; }), line = function (u, v) { return [1, 2, 3].every(function (k) { return Math.abs(d[k][u] - d[0][u]) < 1 && d[k][v] - d[k - 1][v] > 1; }); };
      return [['插座靠着板边，插头进得来', Math.min(j[0], j[1], D.w - j[2], D.h - j[3]) < 3], ['四个灯排成一列，次序对', line(0, 1) || line(1, 0)],
        ['两个按键在下面，拇指够得到', at.SW1[1] > D.h - 10 && at.SW2[1] > D.h - 10], ['三个电容离各自守着的脚都不到 6 mm', M.each(at).every(function (d) { return d < 6; })]];
    };
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pcblayout_place = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('pcblayout-place').textContent), M = new Model(D), Z = 20;
    var at = {}, pick = '', drag = null, timer = null, temp = 0, steps = 0, now = 'hand', keep = false;
    var names = { hand: '逐个摆的', random: '随便摆', anneal: '退火', rules: '退火，加规矩' };
    function load(k) { stop(); now = k; pick = ''; D.parts.forEach(function (p) { at[p.ref] = D.at[k][p.ref].slice(); }); paint(); }
    var seg = h('div', { class: 'seg', role: 'group', 'aria-label': '现成的摆法' });
    Object.keys(names).forEach(function (k) { seg.appendChild(h('button', { type: 'button', 'data-k': k, text: names[k], onclick: function () { load(k); } })); });
    var go = h('button', { type: 'button', class: 'b primary', text: '从这里开始退火', onclick: function () { if (timer) stop(); else start(); } });
    var rot = h('button', { type: 'button', class: 'b', text: '转 90°', onclick: function () { spin(pick); } });
    var box = h('input', { type: 'checkbox', onchange: function () { keep = box.checked; } });
    var svg = h('svg', { viewBox: '-6 -6 ' + (D.w * Z + 12) + ' ' + (D.h * Z + 12), style: 'width:100%;height:auto;display:block;touch-action:none', role: 'group', 'aria-label': '电路板，可以拖动器件' });
    var out = h('div', { class: 'readouts' }), list = h('div', { class: 'wrow', style: 'gap:4px 22px;font-size:13.5px' }), note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:3.4em' });
    el.appendChild(h('div', { class: 'wrow' }, [seg])); el.appendChild(h('div', { class: 'wrow' }, [go, h('label', {}, [box, '守规矩：插座、按键、灯不动，电容要挨着脚']), rot]));
    el.appendChild(svg); el.appendChild(out); el.appendChild(list); el.appendChild(note);
    function spin(ref) { if (!ref || timer) return; at[ref][2] = (at[ref][2] + 90) % 360; now = ''; paint(); }
    function cost() { return M.total(at) + (keep ? 5 * M.far(at) : 0); }
    function start() {                                         // 和 place.py 的 anneal() 同样的走法
      if (D.parts.some(function (p) { return M.clash(at, p.ref); })) { note.textContent = '先把压在一起的（红色）分开，再退火。'; return; }
      if (keep) D.fixed.forEach(function (r) { at[r] = D.at.hand[r].slice(); });
      if (keep && D.parts.some(function (p) { return M.clash(at, p.ref); })) { note.textContent = '插座、按键和灯回到了原位，压住了别的器件。先点“逐个摆的”，再退火。'; paint(); return; }
      var free = D.parts.map(function (p) { return p.ref; }).filter(function (r) { return !keep || D.fixed.indexOf(r) < 0; }), rnd = Math.random, g = function () { return Math.sqrt(-2 * Math.log(1 - rnd())) * Math.cos(2 * Math.PI * rnd()); }, any = function () { return free[Math.floor(rnd() * free.length)]; };
      temp = 15; steps = 0; now = ''; pick = ''; go.textContent = '停';
      timer = setInterval(function () {
        for (var i = 0; i < 260 && steps < 30000; i++, steps++) {
          temp = 15 * Math.pow(0.05 / 15, steps / 30000);
          var a = any(), t = at[a], fresh = {}, k = rnd(), b, far = 0.3 + 12 * Math.sqrt(temp / 15), old = {}, nets = {}, was, d;
          if (k < 0.15) { b = any(); fresh[a] = [at[b][0], at[b][1], t[2]]; fresh[b] = [t[0], t[1], at[b][2]]; } else if (k < 0.35) fresh[a] = [t[0], t[1], (t[2] + 90 * (1 + Math.floor(rnd() * 3))) % 360]; else fresh[a] = [Math.round((t[0] + g() * far) * 10) / 10, Math.round((t[1] + g() * far) * 10) / 10, t[2]];
          Object.keys(fresh).forEach(function (r) { M.of[r].forEach(function (n) { nets[n] = 1; }); });
          var part = function () { return Object.keys(nets).reduce(function (s, n) { return s + M.net(at, n); }, 0) + (keep ? 5 * M.far(at) : 0); };
          was = part(); Object.keys(fresh).forEach(function (r) { old[r] = at[r]; at[r] = fresh[r]; });
          if (Object.keys(fresh).some(function (r) { return M.clash(at, r); }) || ((d = part() - was) > 0 && rnd() >= Math.exp(-d / temp))) Object.keys(old).forEach(function (r) { at[r] = old[r]; });
        }
        if (steps >= 30000) { stop(); note.textContent = '退火完了：飞线 ' + M.total(at).toFixed(0) + ' mm，逐个摆的是 ' + M.total(D.at.hand).toFixed(0) + '。再看看下面那四条。'; }
        paint();
      }, 40);
    }
    function stop() { if (timer) clearInterval(timer); timer = null; go.textContent = '从这里开始退火'; }
    function mm(e) { var b = svg.getBoundingClientRect(), k = (D.w * Z + 12) / (b.width || 1); return [((e.clientX - b.left) * k - 6) / Z, ((e.clientY - b.top) * k - 6) / Z]; }
    function move(ref, x, y) { if (!isFinite(x) || !isFinite(y)) return; at[ref][0] = Math.round(Math.max(1, Math.min(D.w - 1, x)) * 10) / 10; at[ref][1] = Math.round(Math.max(1, Math.min(D.h - 1, y)) * 10) / 10; now = ''; paint(); }
    svg.addEventListener('pointermove', function (e) { if (!drag) return; var p = mm(e); move(drag[0], p[0] + drag[1], p[1] + drag[2]); });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (t) { svg.addEventListener(t, function () { drag = null; }); });
    function key(e, ref) {
      var d = { ArrowLeft: [-0.5, 0], ArrowRight: [0.5, 0], ArrowUp: [0, -0.5], ArrowDown: [0, 0.5] }[e.key];
      if (timer) return;
      if (d) { e.preventDefault(); pick = ref; move(ref, at[ref][0] + d[0], at[ref][1] + d[1]); } else if (e.key === 'r' || e.key === 'R') { pick = ref; spin(ref); }
    }
    function text(x, y, t, size, cls, more) { return h('text', Object.assign({ x: x, y: y, class: cls, 'text-anchor': 'middle', 'font-size': size }, more || {}), [t]); }
    function paint() {
      var active = document.activeElement && document.activeElement.getAttribute && document.activeElement.getAttribute('data-ref');
      svg.textContent = '';
      svg.appendChild(h('rect', { x: 0, y: 0, width: D.w * Z, height: D.h * Z, rx: 2 * Z, style: 'fill:var(--paper2);stroke:var(--fig-wire)', 'stroke-width': 2 }));
      var bad = {}, mine = pick ? M.of[pick] : [];
      D.parts.forEach(function (p) { bad[p.ref] = M.clash(at, p.ref); });
      D.parts.forEach(function (p) {
        var f = M.frame(at, p.ref), g = h('g', { tabindex: 0, 'data-ref': p.ref, role: 'button', 'aria-label': p.ref + '，方向键挪动，R 转 90 度', style: 'cursor:grab', onkeydown: function (e) { key(e, p.ref); } });
        g.addEventListener('pointerdown', function (e) { if (timer) return; var q = mm(e); pick = p.ref; if (isFinite(q[0]) && isFinite(q[1])) drag = [p.ref, at[p.ref][0] - q[0], at[p.ref][1] - q[1]]; paint(); });
        g.appendChild(h('rect', { x: f[0] * Z, y: f[1] * Z, width: (f[2] - f[0]) * Z, height: (f[3] - f[1]) * Z, rx: 3, style: 'fill:var(--' + (bad[p.ref] ? 'hot' : p.ref === pick ? 'comb' : 'io') + '-bg);stroke:var(--' + (bad[p.ref] ? 'hot' : p.ref === pick ? 'comb' : 'io') + ')', 'stroke-width': p.ref === pick || bad[p.ref] ? 2.4 : 1.1 }));
        p.pads.forEach(function (q) { var c = M.where(at, p.ref, q[0], q[1]), flip = at[p.ref][2] % 180 !== 0, w = (flip ? q[3] : q[2]) * Z, t = (flip ? q[2] : q[3]) * Z; g.appendChild(h('rect', { x: c[0] * Z - w / 2, y: c[1] * Z - t / 2, width: w, height: t, rx: q[5] ? Math.min(w, t) / 2 : 2, style: 'fill:var(--copper);opacity:' + (q[4] ? 0.85 : 0.3) })); });
        g.appendChild(text((f[0] + f[2]) / 2 * Z, (f[1] + f[3]) / 2 * Z + 5, p.ref, 13, 'f-ink m', { style: 'pointer-events:none;font-weight:700;paint-order:stroke;stroke:var(--paper);stroke-width:4px' }));
        svg.appendChild(g);
        if (active === p.ref && g.focus) g.focus({ preventScroll: true });
      });
      M.nets.forEach(function (n) {
        var hot = mine.indexOf(n) >= 0, big = n === 'GND' || n === '+3V3';
        svg.appendChild(h('path', { d: M.lines(at, n).map(function (q) { return 'M' + q[0][0] * Z + ',' + q[0][1] * Z + 'L' + q[1][0] * Z + ',' + q[1][1] * Z; }).join(''), class: 'b-none ' + (hot ? 's-hot' : big ? 's-io' : 's-data'), 'stroke-width': hot ? 2.6 : big ? 1.3 : 1.9, opacity: hot ? 0.95 : big ? 0.55 : 0.9, style: 'pointer-events:none' }));
      });
      [].forEach.call(seg.children, function (b) { var on = b.getAttribute('data-k') === now; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
      rot.disabled = !pick || !!timer;
      out.textContent = '';
      var n = D.parts.filter(function (p) { return bad[p.ref]; }).length;
      [['飞线', M.total(at).toFixed(1) + ' mm'], ['交叉', M.crossings(at) + ' 次'], ['电容离它们的脚', M.far(at).toFixed(1) + ' mm'], timer ? ['温度', temp.toFixed(2)] : ['压着别人、出界', n + ' 个']].forEach(function (q) { out.appendChild(h('div', { class: 'readout' }, [h('small', { text: q[0] }), h('b', { text: q[1] })])); });
      list.textContent = '';
      M.human(at).forEach(function (q) { list.appendChild(h('span', { class: q[1] ? 't-mem' : 't-hot', style: 'color:var(--' + (q[1] ? 'mem' : 'hot') + ')' }, [(q[1] ? '✓ ' : '✗ ') + q[0]])); });
      if (!timer && now && D.said[now]) note.textContent = D.said[now];
      else if (!timer && pick) note.textContent = '正在看 ' + pick + '：红线是它的飞线。拖着走，或者按方向键，R 转 90 度。';
    }
    load('hand');
  };
  window.LAB_WIDGETS.pcblayout_place.model = Model;
})();
