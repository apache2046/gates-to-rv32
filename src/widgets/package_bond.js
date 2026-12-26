// 打线图：封装、裸片大小、焊盘间距、线径、粘偏，五个旋钮；线当场重排，规则当场重查（线是程序排的，网络不会接错，所以只查另外五条）。
// 排法和规则与 asic/package/bond.py 逐句对应（make widget 拿两边的结果比对）；那里有注释和出处。长度单位 mm。
(function () {
  var PKG = { 'QFN-32': { body: 5, leads: 32, pitch: 0.5, pad: 3.5, w: 0.23, l: 0.4 }, 'QFN-48': { body: 7, leads: 48, pitch: 0.5, pad: 5.35, w: 0.225, l: 0.4 }, 'QFN-72': { body: 10, leads: 72, pitch: 0.5, pad: 6.2, w: 0.25, l: 0.4 } };
  var FRAME = 0.203, TOP = 0.203 + 0.02 + 0.254, LOOP = 0.15, BALL = 2.25, OPEN = 0.0658, EDGE = 0.105;
  var GAP = 2, NEAR = 0.127, NEAR_GAP = 0.0254, AIM = 0.0025, LONGEST = 6, CLEAR = 0.5, RIM = 0.15, DOWN = 0.55;
  var RULES = ['网络', '交叉', '间距', '球', '长度', '落点'], OUT = { W: [-1, 0], E: [1, 0], S: [0, -1], N: [0, 1] };

  function lead(p, n) {                                             // 第 n 脚的落点
    var m = p.leads / 4, s = Math.floor((n - 1) / m), k = (n - 1) % m, a = ((m - 1) / 2 - k) * p.pitch, r = p.body / 2 - p.l + 0.12;
    return [[-r, a], [-a, -r], [r, -a], [a, r]][s].concat('WSEN'[s]);
  }
  function wireLen(w) {
    var f = Math.hypot(w.tx - w.x, w.ty - w.y);
    return LOOP + f / 8 + Math.hypot(f * 7 / 8, TOP + LOOP - FRAME);
  }
  function pointLine(px, py, a) {
    var ux = a[2] - a[0], uy = a[3] - a[1], t = Math.max(0, Math.min(1, ((px - a[0]) * ux + (py - a[1]) * uy) / (ux * ux + uy * uy)));
    return Math.hypot(px - a[0] - t * ux, py - a[1] - t * uy);
  }
  function turn(ox, oy, px, py, qx, qy) { return (px - ox) * (qy - oy) - (py - oy) * (qx - ox); }
  function crossing(a, b) {
    return turn(a[0], a[1], a[2], a[3], b[0], b[1]) * turn(a[0], a[1], a[2], a[3], b[2], b[3]) < 0 && turn(b[0], b[1], b[2], b[3], a[0], a[1]) * turn(b[0], b[1], b[2], b[3], a[2], a[3]) < 0;
  }
  function apart(a, b) { return Math.min(pointLine(a[0], a[1], b), pointLine(a[2], a[3], b), pointLine(b[0], b[1], a), pointLine(b[2], b[3], a)); }
  function full(w) { return [w.x, w.y, w.tx, w.ty]; }
  function beyond(w, ball) {
    var t = Math.min((ball / 2 + NEAR) / Math.hypot(w.tx - w.x, w.ty - w.y), 0.4);
    return [w.x + t * (w.tx - w.x), w.y + t * (w.ty - w.y), w.tx, w.ty];
  }

  function plan(o) {                                                // o = {pkg, die, pitch, d, dx, dy}
    var p = PKG[o.pkg], n = p.leads / 4, half = o.die / 2, wires = [], s, k;
    for (s = 0; s < 4; s++) {
      var pins = [];
      for (k = 0; k < n; k++) if (!(o.pkg === 'QFN-48' && s * n + k + 1 === 24)) pins.push(s * n + k + 1);
      [Math.floor(n / 4), Math.floor(3 * n / 4) + 1].forEach(function (g) { pins.splice(g, 0, 0); });
      pins.forEach(function (pin, i) {
        var a = ((pins.length - 1) / 2 - i) * o.pitch, m = half - EDGE, at = [[-m, a], [-a, -m], [m, -a], [a, m]][s], w = { pin: pin, side: 'WSEN'[s], x: at[0], y: at[1] };
        if (pin) { var q = lead(p, pin); w.tx = q[0]; w.ty = q[1]; }
        wires.push(w);
      });
    }
    var ball = BALL * o.d;
    wires.forEach(function (w) {                                    // 打到底下的线：试 101 个方向，留下离别的线最远的
      if (w.pin) return;
      var nx = OUT[w.side][0], ny = OUT[w.side][1], far = half + DOWN - Math.abs(nx ? w.x : w.y), best = -1, keep = null;
      var others = wires.filter(function (v) { return v !== w && v.tx !== undefined; }).map(function (v) { return beyond(v, ball); });
      for (var step = 0; step <= 100; step++) {
        var t = Math.tan(Math.floor((step + 1) / 2) * (step % 2 ? 1 : -1) * Math.PI / 180), c = { x: w.x, y: w.y, tx: w.x + far * (nx - ny * t), ty: w.y + far * (ny + nx * t) }, me = beyond(c, ball), room = 9;
        for (var j = 0; j < others.length; j++) room = Math.min(room, crossing(me, others[j]) ? 0 : apart(me, others[j]));
        if (room > best + 1e-9) { best = room; keep = c; }
      }
      w.tx = keep.tx; w.ty = keep.ty;
    });
    wires.forEach(function (w) { w.x += o.dx; w.y += o.dy; if (!w.pin) { w.tx += o.dx; w.ty += o.dy; } });          // 粘偏：焊盘跟着走，脚不动
    return wires;
  }

  function check(o, wires) {
    var p = PKG[o.pkg], ball = BALL * o.d, n = RULES.map(function () { return 0; }), gap = 9, balls = 9, half = o.die / 2;
    function hit(rule, list) { n[RULES.indexOf(rule)]++; list.forEach(function (w) { w.bad = true; }); }
    wires.forEach(function (w) { w.bad = false; w.len = wireLen(w); var f = Math.hypot(w.tx - w.x, w.ty - w.y), v = OUT[w.side]; w.angle = Math.acos(Math.max(-1, Math.min(1, ((w.tx - w.x) * v[0] + (w.ty - w.y) * v[1]) / f))) * 180 / Math.PI; });
    for (var i = 0; i < wires.length; i++) for (var j = i + 1; j < wires.length; j++) {
      var a = wires[i], b = wires[j], near = Math.hypot(a.x - b.x, a.y - b.y) - ball;
      balls = Math.min(balls, near);
      if (near < NEAR_GAP) hit('球', [a, b]);
      if (!a.pin && !b.pin) continue;
      if (crossing(full(a), full(b))) { hit('交叉', [a, b]); continue; }
      var far = apart(beyond(a, ball), beyond(b, ball)) - o.d, side = Math.min(pointLine(a.x, a.y, full(b)), pointLine(b.x, b.y, full(a))) - ball / 2 - o.d / 2;
      gap = Math.min(gap, far);
      if (far < GAP * o.d || side < NEAR_GAP) hit('间距', [a, b]);
    }
    wires.forEach(function (w) {
      if (ball + 2 * AIM > OPEN + 1e-9) hit('球', [w]);
      if (w.len > LONGEST) hit('长度', [w]);
      if (!w.pin) {
        if (Math.max(Math.abs(w.tx - o.dx) - half, Math.abs(w.ty - o.dy) - half) < CLEAR - 1e-9) hit('落点', [w]);
        if (Math.max(Math.abs(w.tx), Math.abs(w.ty)) > p.pad / 2 - RIM) hit('落点', [w]);
      }
    });
    var leads = wires.filter(function (w) { return w.pin; }), pick = function (f, g) { return f.apply(null, leads.map(g)); };
    return { faults: n, gap: 1000 * gap, ball_gap: 1000 * balls, lo: pick(Math.min, function (w) { return w.len; }), hi: pick(Math.max, function (w) { return w.len; }), steep: pick(Math.max, function (w) { return w.angle; }), total: wires.reduce(function (s, w) { return s + w.len; }, 0) };
  }
  // 一圈焊盘要多大的裸片才排得下：每边一排，四个角上让开
  function least(o) { return 2 * ((PKG[o.pkg].leads / 4 + 1) / 2 * o.pitch + OPEN + 0.02 + EDGE); }
  function model(o) { var w = plan(o); return check(o, w); }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.package_bond = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('package-data').textContent), st;
    var us = { pkg: 'QFN-48', die: D.die, pitch: D.pitch, d: D.d, dx: 0, dy: 0, off: 0 };
    function reset() { st = JSON.parse(JSON.stringify(us)); }
    reset();
    function range(label, min, max, step, key, show) {
      var i = h('input', { type: 'range', min: min, max: max, step: step, 'aria-label': label, oninput: function () { st[key] = +i.value; draw(); } }), b = h('b', {});
      return { row: h('label', {}, [label, i, b]), put: function () { i.value = st[key]; b.textContent = show(st[key]); } };
    }
    function seg(name, items, key) {
      var box = h('div', { class: 'seg', role: 'group', 'aria-label': name });
      items.forEach(function (x) { box.appendChild(h('button', { type: 'button', onclick: function () { st[key] = x[0]; draw(); } }, [x[1]])); });
      return { row: h('label', {}, [name, box]), put: function () { [].forEach.call(box.children, function (b, i) { var on = items[i][0] === st[key]; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); } };
    }
    var ctl = [seg('封装', [['QFN-32', '32 脚'], ['QFN-48', '48 脚'], ['QFN-72', '72 脚']], 'pkg'), range('裸片边长', 0.8, 5, 0.02, 'die', function (v) { return v.toFixed(2) + ' mm'; }), range('焊盘间距', 0.04, 0.15, 0.002, 'pitch', function (v) { return (1000 * v).toFixed(0) + ' µm'; }),
      seg('线径', [[0.018, '18'], [0.0203, '20'], [0.025, '25'], [0.033, '33 µm']], 'd'), range('粘偏', 0, 0.8, 0.02, 'off', function (v) { return v.toFixed(2) + ' mm'; })];
    el.appendChild(h('div', { class: 'wrow' }, ctl.map(function (c) { return c.row; })));
    el.appendChild(h('div', { class: 'wrow' }, [['我们的芯片', {}], ['焊盘挤到 80 µm', { die: 1.76, pitch: 0.08 }], ['再缩小到 1 mm', { die: 1, pitch: 0.05 }], ['放进 72 脚的封装', { pkg: 'QFN-72' }], ['粘偏了', { off: 0.6 }], ['线太粗', { d: 0.033 }]].map(function (x) {
      return h('button', { class: 'b', type: 'button', onclick: function () { reset(); Object.keys(x[1]).forEach(function (k) { st[k] = x[1][k]; }); draw(); } }, [x[0]]);
    })));
    var pic = h('div', { style: 'max-width:560px;margin:6px auto' }), marks = h('div', { class: 'wrow', style: 'justify-content:center' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    [marks, pic, out, note].forEach(function (x) { el.appendChild(x); });

    function draw() {
      ctl.forEach(function (c) { c.put(); });
      var o = { pkg: st.pkg, die: st.die, pitch: st.pitch, d: st.d, dx: -st.off * Math.SQRT1_2, dy: st.off * Math.SQRT1_2 }, wires = plan(o), r = check(o, wires), p = PKG[o.pkg], bad = r.faults.reduce(function (a, b) { return a + b; }, 0), need = least(o);
      var S = 560 / (p.body + 0.9), X = function (v) { return (280 + v * S).toFixed(1); }, Y = function (v) { return (280 - v * S).toFixed(1); }, t = [], copper = 'fill:var(--copper-bg);stroke:var(--copper-line)';
      function rect(cx, cy, a, b, s) { t.push('<rect x="' + X(cx - a / 2) + '" y="' + Y(cy + b / 2) + '" width="' + (a * S).toFixed(1) + '" height="' + (b * S).toFixed(1) + '" style="' + s + '"/>'); }
      rect(0, 0, p.body, p.body, 'fill:var(--paper);stroke:var(--fig-ink2);stroke-width:1.4');
      rect(0, 0, p.pad, p.pad, copper);
      for (var n = 1; n <= p.leads; n++) {
        var q = lead(p, n), side = OUT[q[2]], c = p.body / 2 - p.l / 2, e = p.body / 2 + 0.2;
        rect(side[0] ? side[0] * c : q[0], side[1] ? side[1] * c : q[1], side[0] ? p.l : p.w, side[0] ? p.w : p.l, copper);
        if (n === 1 || n % 6 === 0) t.push('<text x="' + X(side[0] ? side[0] * e : q[0]) + '" y="' + Y(side[1] ? side[1] * e : q[1]) + '" dy=".35em" text-anchor="middle" font-size="11.5" class="f-ink2">' + n + '</text>');
      }
      rect(o.dx, o.dy, o.die, o.die, 'fill:var(--io-bg);stroke:var(--io);stroke-width:1.4');
      wires.forEach(function (w) { rect(w.x, w.y, OPEN, OPEN, 'fill:var(--gold-bg);stroke:var(--gold);stroke-width:.6'); });
      [false, true].forEach(function (hot) {
        wires.forEach(function (w) {
          if (w.bad !== hot) return;
          var col = hot ? 'hot' : w.pin ? 'data' : 'mem', at = 'x1="' + X(w.x) + '" y1="' + Y(w.y) + '" x2="' + X(w.tx) + '" y2="' + Y(w.ty) + '"', tip = (w.pin ? '第 ' + w.pin + ' 脚' : '地，打到底部焊盘') + '　' + w.len.toFixed(2) + ' mm，斜 ' + w.angle.toFixed(0) + ' 度';
          t.push('<line ' + at + ' style="stroke:var(--' + col + ');stroke-width:' + (hot ? 2 : 1.4) + '"/><line ' + at + ' style="stroke:transparent;stroke-width:8" data-tip="' + tip + '"/><circle cx="' + X(w.x) + '" cy="' + Y(w.y) + '" r="' + Math.max(1, BALL * o.d / 2 * S).toFixed(1) + '" style="fill:var(--' + col + ')"/>');
        });
      });
      pic.innerHTML = '<svg viewBox="0 0 560 560" width="100%" role="img" aria-label="打线图，俯视">' + t.join('') + '</svg>';
      marks.textContent = '';
      RULES.forEach(function (k, i) { if (i) marks.appendChild(h('span', { style: 'font:650 13.5px var(--font);color:var(--' + (r.faults[i] ? 'hot' : 'mem') + ')' }, [k + (r.faults[i] ? '　' + r.faults[i] + ' 处不对' : '　合格')])); });
      out.textContent = '';
      [['最长的线', r.hi.toFixed(2) + ' mm'], ['它的电感，约', (0.2 * r.hi * (Math.log(4 * r.hi / o.d) - 1)).toFixed(1) + ' nH'], ['最斜', r.steep.toFixed(0) + ' 度'], ['最窄的空隙', Math.max(0, r.gap).toFixed(0) + ' µm'], ['空隙至少要', (1000 * GAP * o.d).toFixed(0) + ' µm']]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      var ours = D.gap && JSON.stringify(st) === JSON.stringify(us);
      note.textContent = o.die < need - 1e-9 ? '这一圈焊盘排不进这么小的裸片：间距 ' + (1000 * o.pitch).toFixed(0) + ' µm、每边 ' + (p.leads / 4 + 2) + ' 个，裸片至少要 ' + need.toFixed(2) + ' mm。这时候决定芯片大小的不是电路，是焊盘。'
        : bad ? '红色的线不合规则。先看是哪一条：线太密，要么加大裸片、加大间距，要么换细一点的线。' : ours ? '五条规则都过。这里每边均匀地插两个地；真的芯片次序不一样，最窄处是 ' + D.gap + ' µm，见前面的打线图。鼠标停在线上看它的长度。' : '五条规则都过（线是程序排的，网络不会接错）。绿色的线打到底部焊盘上，是地；其余每只脚一根。鼠标停在线上看它的长度。';
      note.style.color = bad || o.die < need - 1e-9 ? 'var(--hot)' : '';
    }
    draw();
  };
  window.LAB_WIDGETS.package_bond.model = model;
})();
