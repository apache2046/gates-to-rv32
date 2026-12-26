// 带隙基准的两条斜线：拖动 R1、R2 的长度和右边并联的只数，当场按公式算出 ref 随温度的曲线。
// 公式里的常数由 ngspice 量出来（一只 PNP 在 5 µA 下的温度曲线、电阻的温度系数、放大器自己的误差、电流镜的误差）。
// 页面里 id="analog-bandgap-data" 的那段 JSON 是整个电路的仿真结果，尺寸正好相同的时候画成圆点，和公式比一比。
(function () {
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  var KQ = 8.617333e-5, T0 = 298.15;
  // 一只 PNP：V = VG(1-t) + V0 t - eta kT/q ln t + kT/q ln(I / 5 µA)，t = T / 298.15 K
  var VG = 1.1102, V0 = 0.725411, ETA = 5.5895;
  // 电阻：每微米 324.5 Ω，两头相当于多出 1.17 µm；温度系数两项
  var OHM = 324.499, EXTRA = 1.17, TA = 4.891e-4, TB = 1.189e-6;

  function model(p, c) {
    var T = c + 273.15, t = T / T0, d = c - 25, dv = (1.01498 + 4.4e-5 * d) * KQ * T * Math.log(p.n);      // 两只的电压差：比 kT/q ln n 大一两个百分点
    var off = 0.431e-3 + 2.58e-6 * d + 4.9e-9 * d * d, mir = 1 - 0.0051 + 1.3e-5 * d;                     // 放大器的误差（伏）、电流镜的误差
    var r = OHM * (p.r1 + EXTRA) * (1 + TA * d + TB * d * d);
    var i = (dv - off) / r, vbe = VG * (1 - t) + V0 * t - ETA * KQ * T * Math.log(t) + KQ * T * Math.log(i * mir / 5e-6);
    var up = (p.r2 + EXTRA) / (p.r1 + EXTRA) * (dv - off) * mir;
    return { i: i, vbe: vbe, up: up, ref: vbe + up };
  }
  function curve(p) {
    var o = { t: [], vbe: [], up: [], ref: [] }, c, m;
    for (c = -40; c <= 125; c += 5) { m = model(p, c); o.t.push(c); o.vbe.push(m.vbe); o.up.push(m.up); o.ref.push(m.ref); }
    var hi = Math.max.apply(null, o.ref), lo = Math.min.apply(null, o.ref), mean = o.ref.reduce(function (a, b) { return a + b; }, 0) / o.ref.length;
    o.spread = hi - lo; o.ppm = 1e6 * (hi - lo) / mean / 165; o.mid = (hi + lo) / 2; o.i = model(p, 25).i; o.ref25 = model(p, 25).ref;
    return o;
  }

  var W = window.LAB_WIDGETS.analog_bandgap = function (el) {
    var h = LAB.h, sim = JSON.parse(document.getElementById('analog-bandgap-data').textContent), p = { r1: 32, r2: 272, n: 8 };
    var small = 'fill:var(--ink2);font:11px var(--font)', bold = 'fill:var(--ink);font:650 13.5px var(--font)';
    var S = function (s, a, t) { var o = {}, q; for (q in a) o[q] = a[q]; if (t !== undefined) o.text = t; return h(s, o); };
    var out = {}, inp = {}, art = h('div', { style: 'display:flex;flex-wrap:wrap;gap:10px 24px;justify-content:center' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });

    function slider(key, name, lo, hi, step) {
      out[key] = h('b', {});
      inp[key] = h('input', { type: 'range', min: lo, max: hi, step: step, value: p[key], style: 'width:230px', 'aria-label': name, oninput: function () { p[key] = +inp[key].value; draw(); } });
      return h('label', {}, [name, inp[key], out[key]]);
    }
    function set(q) { return function () { var k; for (k in q) { p[k] = q[k]; inp[k].value = q[k]; } draw(); }; }
    el.appendChild(h('div', { class: 'wrow' }, [slider('r2', 'R2 的长度', 160, 440, 2), slider('r1', 'R1 的长度', 16, 64, 1)]));
    el.appendChild(h('div', { class: 'wrow' }, [slider('n', '右边并联几只 PNP', 2, 32, 1),
      h('button', { class: 'b', type: 'button', onclick: set({ r1: 32, r2: 312, n: 8 }) }, ['书里的尺寸']), h('button', { class: 'b', type: 'button', onclick: set({ r1: 32, r2: 312, n: 24 }) }, ['只把 8 只改成 24 只'])]));
    el.appendChild(art); el.appendChild(note);

    function chart(title, lines, y0, y1, ticks, fmt, w, dots) {
      var H = 270, L = 56, TT = 32, pw = w - L - (dots === undefined ? 78 : 16), ph = H - TT - 40;
      var g = h('svg', { viewBox: '0 0 ' + w + ' ' + H, width: w, height: H, role: 'img', 'aria-label': title, style: 'max-width:100%;height:auto' });
      var X = function (c) { return L + pw * (c + 40) / 165; }, Y = function (v) { return TT + ph * (1 - (v - y0) / (y1 - y0)); };
      g.appendChild(S('text', { x: 6, y: 15, style: bold }, title));
      ticks.forEach(function (v) { g.appendChild(S('line', { x1: L, y1: Y(v), x2: L + pw, y2: Y(v), style: 'stroke:var(--c-grid)' })); g.appendChild(S('text', { x: L - 6, y: Y(v) + 4, 'text-anchor': 'end', style: small }, fmt(v))); });
      [-40, 0, 25, 85, 125].forEach(function (c) { g.appendChild(S('text', { x: X(c), y: TT + ph + 17, 'text-anchor': 'middle', style: small }, String(c).replace('-', '−'))); });
      g.appendChild(S('line', { x1: L, y1: TT + ph, x2: L + pw, y2: TT + ph, style: 'stroke:var(--c-axis)' }));
      g.appendChild(S('text', { x: L + pw / 2, y: H - 4, 'text-anchor': 'middle', style: small }, '温度 °C'));
      lines.forEach(function (s) {
        g.appendChild(h('path', { d: 'M' + s.v.map(function (v, k) { return X(s.t[k]).toFixed(1) + ',' + Math.min(Math.max(Y(v), TT - 6), TT + ph + 6).toFixed(1); }).join(' L'), style: 'fill:none;stroke-width:2.3;stroke-linejoin:round;stroke:var(--' + s.c + ')' }));
      });
      // 名字写在线的右端；两条线挨得太近，就把两个名字往两边推开
      var tags = lines.filter(function (s) { return s.name; }).map(function (s) { return { name: s.name, y: Math.min(Math.max(Y(s.v[s.v.length - 1]), TT), TT + ph) }; }).sort(function (a, b) { return a.y - b.y; });
      for (var pass = 0; pass < 20; pass++) for (var k = 1; k < tags.length; k++) {
        var lack = 15 - (tags[k].y - tags[k - 1].y);
        if (lack > 0) { tags[k - 1].y -= lack / 2; tags[k].y += lack / 2; }
      }
      tags.forEach(function (t) { g.appendChild(S('text', { x: L + pw + 7, y: t.y + 4, style: 'fill:var(--ink);font:12px var(--font)' }, t.name)); });
      if (dots) dots.t.forEach(function (c, k) { if (k % 3 === 0 && dots.v[k] > y0 && dots.v[k] < y1) g.appendChild(h('circle', { cx: X(c), cy: Y(dots.v[k]), r: 3.6, style: 'fill:var(--s2);stroke:var(--paper);stroke-width:1.3' })); });
      return g;
    }
    function draw() {
      var q = curve(p), same = p.r1 === 32 && p.n === 8 ? sim.ref[String(p.r2)] : null, up = Math.max(q.up[33], q.ref[33], q.ref[0]) * 1.08, top = Math.max(1.5, Math.ceil(up * 2) / 2), tk = [], v;
      out.r1.textContent = p.r1 + ' µm'; out.r2.textContent = p.r2 + ' µm'; out.n.textContent = p.n + ' 只';
      for (v = 0; v <= top + 1e-9; v += 0.5) tk.push(v);
      art.textContent = '';
      art.appendChild(chart('两条斜线，和它们的和', [{ t: q.t, v: q.vbe, c: 's1', name: 'PNP' }, { t: q.t, v: q.up, c: 's2', name: '差 × 比值' }, { t: q.t, v: q.ref, c: 's3', name: 'ref' }], 0, top, tk, function (x) { return x.toFixed(1) + ' V'; }, 424));
      var half = Math.max(0.03, Math.ceil(q.spread * 0.6 / 0.03) * 0.03), a = q.mid - half, b = q.mid + half, z = [], stp = half <= 0.031 ? 0.02 : half <= 0.061 ? 0.03 : half / 3;
      for (v = Math.ceil(a / stp) * stp; v <= b; v += stp) z.push(v);
      art.appendChild(chart('只看 ref，放大' + (same ? '（圆点是 ngspice）' : ''), [{ t: q.t, v: q.ref, c: 's3' }], a, b, z, function (x) { return x.toFixed(3); }, 370, same ? { t: sim.t, v: same } : null));
      var slope = q.ref[33] - q.ref[0], small_ = q.spread < 0.0065;
      note.textContent = '25 °C 时 ref = ' + q.ref25.toFixed(4) + ' V，每条支路 ' + (1e6 * q.i).toFixed(1) + ' µA。-40 到 125 °C 之间差 ' + (1e3 * q.spread).toFixed(1) + ' mV，平均每度 ' + q.ppm.toFixed(0) + ' ppm。'
        + (small_ ? '两条斜线抵消了，剩下的是中间微微鼓起的弯。' : slope > 0 ? '往上走的那条太强：越热越高。' : '往下走的那条太强：越热越低。');
    }
    draw();
  };
  W.model = { at: model, curve: curve };
})();
