// 电压、频率、程序、时钟门控四个旋钮，看功率和每条指令的能量。
// 数据是页面里 id="power-data" 的那段 JSON：50 MHz、1.8 V 下实测的功耗，和 SPICE 量到的“电压 → 能量、延迟”。其余由这里按比例推算。
(function () {
  function at(rows, v, k) {                                         // 在实测的电压点之间插值；延迟跨几个数量级，取对数再插
    var i = 0; while (i < rows.length - 2 && rows[i + 1][0] <= v) i++;
    var a = rows[i], b = rows[i + 1], u = (v - a[0]) / (b[0] - a[0]);
    return Math.exp((1 - u) * Math.log(a[k]) + u * Math.log(b[k]));
  }
  function model(d, prog, gated, v, f) {
    var p = d.progs[prog][gated ? 'gated' : 'plain'], s = at(d.volts, v, 1) * f / 50, clk = p.clk * s, comb = p.comb * s;
    return { clk: clk, comb: comb, leak: p.leak, total: clk + comb + p.leak, fmax: d.fmax / at(d.volts, v, 2), epi: (clk + comb + p.leak) / f };
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.power_knobs = function (el) {
    var h = LAB.h, d = JSON.parse(document.getElementById('power-data').textContent), st = { p: 'crc', g: true, v: 1.8, f: 50 };
    var rv = h('input', { type: 'range', min: 0.8, max: 1.95, step: 0.01, 'aria-label': '电源电压', oninput: function () { st.v = +rv.value; draw(); } });
    var rf = h('input', { type: 'range', min: 0, max: 100, step: 0.5, 'aria-label': '时钟频率', oninput: function () { st.f = Math.pow(10, rf.value / 50); draw(); } });
    var lv = h('b', {}), lf = h('b', {}), seg = h('div', { class: 'seg', role: 'group', 'aria-label': '程序' }), gate = h('button', { class: 'b', type: 'button', onclick: function () { st.g = !st.g; draw(); } });
    Object.keys(d.progs).forEach(function (k) { seg.appendChild(h('button', { type: 'button', 'data-k': k, onclick: function () { st.p = k; draw(); } }, [d.progs[k].zh])); });
    var bar = h('div', { style: 'display:flex;gap:2px;height:28px;margin:12px 0 6px' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(h('div', { class: 'wrow' }, [seg, gate]));
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['电源电压', rv, lv]), h('label', {}, ['时钟频率', rf, lf])]));
    el.appendChild(h('div', { class: 'wrow' }, [h('button', { class: 'b', type: 'button', onclick: function () { st.f = model(d, st.p, st.g, st.v, 1).fmax * 0.999; draw(); } }, ['这个电压能跑多快就多快']),
      h('button', { class: 'b', type: 'button', onclick: function () { var v = 0.8; while (v < 1.95 && model(d, st.p, st.g, v, 1).fmax < st.f) v += 0.01; st.v = Math.min(1.95, v); draw(); } }, ['这个频率用最低的电压'])]));
    [bar, out, note].forEach(function (x) { el.appendChild(x); });
    function draw() {
      var m = model(d, st.p, st.g, st.v, st.f), ok = st.f <= m.fmax, full = 5200;
      rv.value = st.v; rf.value = 50 * Math.log(st.f) / Math.LN10;
      lv.textContent = st.v.toFixed(2) + ' V'; lf.textContent = st.f.toFixed(st.f < 10 ? 1 : 0) + ' MHz';
      [].forEach.call(seg.children, function (b) { var on = b.getAttribute('data-k') === st.p; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
      gate.textContent = '时钟门控：' + (st.g ? '开' : '关'); gate.setAttribute('aria-pressed', st.g);
      bar.textContent = '';
      [['时钟', m.clk, 's1'], ['组合逻辑', m.comb, 's2']].forEach(function (s) {
        bar.appendChild(h('div', { title: s[0] + ' ' + s[1].toFixed(0) + ' µW', style: 'background:var(--' + s[2] + ');border-radius:4px;width:' + Math.max(0.3, Math.min(100, 100 * s[1] / full)) + '%' }));
      });
      out.textContent = '';
      [['功率', m.total >= 1000 ? (m.total / 1000).toFixed(2) + ' mW' : m.total.toFixed(1) + ' µW'], ['其中时钟', (100 * m.clk / m.total).toFixed(0) + '%'], ['每条指令', m.epi.toFixed(1) + ' pJ'], ['一百万条指令要', (1000 / st.f).toFixed(1) + ' ms'], ['这个电压最快', m.fmax.toFixed(m.fmax < 10 ? 1 : 0) + ' MHz']]
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', {}, [x[1]])])); });
      note.textContent = ok ? '蓝色是时钟，橙色是组合逻辑。1.8 V、50 MHz 的数是实测，别的电压和频率由实测的两条曲线推算。' : '跑不到：' + st.v.toFixed(2) + ' V 下最快只有 ' + m.fmax.toFixed(1) + ' MHz。升电压，或者降频率。';
      note.style.color = ok ? '' : 'var(--hot)';
    }
    draw();
  };
  window.LAB_WIDGETS.power_knobs.model = model;
})();
