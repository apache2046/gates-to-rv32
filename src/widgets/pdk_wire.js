// 一根线走哪一层：拖长度、换驱动门，五层金属的电阻、电容、延迟当场算。算法和 asic/pdk/wire.py 的 delay 一样。
// 数据是页面里 id="pdk-wire" 的 JSON，由 asic/pdk/webdata.py wire 生成，数都来自工艺文件。
(function () {
  // q：全部的层；m：哪一层；n：长度 µm；rd：驱动门 Ω；load：fF；real：按实际的宽度算电阻
  function wire(q, m, n, rd, load, real) {
    var names = Object.keys(q), l = q[m], up = 0, k;
    for (k = 1; k <= names.indexOf(m); k++) up += q[names[k]].via;
    var r = l.sq * n / (l.w - (real ? l.less : 0)), c = l.near * n;
    return { r: r, c: c, via: 2 * up, ps: (0.69 * (rd + up) * (c + load) + 0.38 * r * c + 0.69 * (r + up) * load) / 1000 };
  }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pdk_wire = function (el) {
    var h = LAB.h, Q = JSON.parse(document.getElementById('pdk-wire').textContent).layers, names = Object.keys(Q), st = { n: 500, rd: 1000, real: true };
    var bn = h('b', {}), br = h('b', {}), out = h('div', {}), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    var len = h('input', { type: 'range', min: 0, max: 100, step: 1, 'aria-label': '线长', oninput: function () { st.n = Math.round(Math.pow(10, 1 + len.value / 100 * 2.7)); draw(); } });
    var drv = h('input', { type: 'range', min: 0, max: 100, step: 1, 'aria-label': '驱动门的电阻', oninput: function () { st.rd = Math.round(Math.pow(10, 2 + drv.value / 100 * 2) / 10) * 10; draw(); } });
    var real = h('input', { type: 'checkbox', onchange: function () { st.real = real.checked; draw(); } });
    len.value = Math.round((Math.log10(st.n) - 1) / 2.7 * 100); drv.value = Math.round((Math.log10(st.rd) - 2) / 2 * 100);
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['线长', len, bn]), h('label', {}, ['驱动门', drv, br]), h('label', {}, [real, '电阻按实际的宽度算（线比画的窄）'])]));
    el.appendChild(out); el.appendChild(note);
    function draw() {
      var a = names.map(function (m) { return wire(Q, m, st.n, st.rd, 5, st.real); }), top = Math.max.apply(null, a.map(function (x) { return x.ps; })), best = 0;
      a.forEach(function (x, k) { if (x.ps < a[best].ps) best = k; });
      bn.textContent = st.n + ' µm'; br.textContent = st.rd + ' Ω'; real.checked = st.real; out.textContent = '';
      var t = h('table', {}, [h('thead', {}, [h('tr', {}, ['层', '线的电阻', '上下的过孔', '电容', '延迟', '', '一根占的宽度'].map(function (x) { return h('th', {}, [x]); }))])]), b = h('tbody', {});
      names.forEach(function (m, k) {
        var x = a[k], bar = h('div', { style: 'height:14px;border-radius:3px;width:' + Math.max(2, 170 * x.ps / top).toFixed(0) + 'px;background:var(' + (k === best ? '--s3' : '--s1') + ')' });
        b.appendChild(h('tr', {}, [h('td', {}, [m]), h('td', { class: 'r' }, [x.r.toFixed(x.r < 100 ? 1 : 0) + ' Ω']), h('td', { class: 'r' }, [x.via.toFixed(1) + ' Ω']), h('td', { class: 'r' }, [x.c.toFixed(0) + ' fF']), h('td', { class: 'r' }, [x.ps.toFixed(1) + ' ps']), h('td', { style: 'width:180px' }, [bar]), h('td', { class: 'r' }, [Q[m].pitch + ' µm'])]));
      });
      t.appendChild(b); out.appendChild(h('div', { class: 'tbl' }, [t]));
      var one = a[0], share = 0.38 * one.r * one.c / 1000 / one.ps;
      note.textContent = 'met1 的延迟里，线自己的电阻占 ' + Math.round(share * 100) + '%。' + (share < 0.1 ? '线短的时候，时间花在驱动门给电容充电上，换到哪一层都差不多。' : '线越长，这一份涨得越快（和长度的平方成正比），换到厚的层才划算。') +
        '最快的是 ' + names[best] + '，比 met1 快 ' + (one.ps / a[best].ps).toFixed(1) + ' 倍；可是一根 met5 占的宽度够走 ' + Math.round(Q.met5.pitch / Q.met1.pitch) + ' 根 met1。';
    }
    draw();
  };
  window.LAB_WIDGETS.pdk_wire.model = { wire: wire };
})();
