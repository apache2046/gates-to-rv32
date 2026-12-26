// 一组线，两片存储器：选读哪一片、几个字、时钟多快，看片选一次低多久，离 PSRAM 的 8 微秒还有多远。
// 每一种长度的周期数是 computer/page/tb_bus.sv 在真的控制器上量的（页面里 id="computer-bus" 的 JSON）；“不切开”是算的：控制器没有这么做过。
(function () {
  // 只发一条命令的话，PSRAM 的片选要低几个周期：8 个时钟的命令和地址，读还要空 6 个，一个字 8 个，最后再加 1
  function whole(kind, n) { return (kind === 'pr' ? 15 : 9) + 8 * n; }
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.computer_bus = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('computer-bus').textContent), st = { kind: 'pr', n: 16, mhz: 12.5, cut: true };
    var KIND = [['pr', '读 PSRAM'], ['pw', '写 PSRAM'], ['fr', '读 flash']], art = h('div', { class: 'wscroll' }), out = h('div', { class: 'readouts' }), note = h('div', { class: 'wnote' });
    function seg(items, get, set) {
      var bs = items.map(function (t, k) { return h('button', { type: 'button', onclick: function () { set(k); draw(); } }, [t]); }), box = h('span', { class: 'seg' }, bs);
      box.show = function () { bs.forEach(function (b, k) { b.className = get() === k ? 'on' : ''; }); };
      return box;
    }
    var many = h('b', { style: 'min-width:3.4em' }), slide = h('input', { type: 'range', min: 1, max: 64, step: 1, 'aria-label': '一次几个字', oninput: function () { st.n = +slide.value; draw(); } });
    var ctl = [seg(KIND.map(function (k) { return k[1]; }), function () { return KIND.map(function (k) { return k[0]; }).indexOf(st.kind); }, function (k) { st.kind = KIND[k][0]; }),
      seg(['FPGA，12.5 MHz', '自己的芯片，25 MHz'], function () { return st.mhz === 25 ? 1 : 0; }, function (k) { st.mhz = k ? 25 : 12.5; }),
      seg(['每 8 个字放开一次', '一口气读完'], function () { return st.cut ? 0 : 1; }, function (k) { st.cut = !k; })];
    el.appendChild(h('div', { class: 'wrow' }, [ctl[0], h('label', {}, ['一次', slide, many])]));
    el.appendChild(h('div', { class: 'wrow' }, [ctl[1], ctl[2]]));
    el.appendChild(art); el.appendChild(out); el.appendChild(note);

    // 每一次片选低着的那段：[从第几个周期开始, 命令和地址, 空, 数据, 几个字]
    function pieces() {
      var head = st.kind === 'fr' ? 16 : 8, idle = st.kind === 'fr' ? 4 : st.kind === 'pr' ? 6 : 0, size = st.cut && st.kind !== 'fr' ? 8 : 64, row = D[st.kind][st.n - 1], list = [], n = st.n, sum = 0;
      for (; n > 0; n -= size) { var k = Math.min(n, size); list.push([0, head, idle, 8 * k, k]); sum += head + idle + 8 * k; }
      var total = st.cut || st.kind === 'fr' ? row[0] : whole(st.kind, st.n) + 1, gap = list.length > 1 ? (total - sum) / list.length : 0, at = 0;
      list.forEach(function (p) { p[0] = at; at += p[1] + p[2] + p[3] + gap; });
      return { list: list, total: total, low: st.kind === 'fr' ? 0 : st.cut ? row[2] : whole(st.kind, st.n) };
    }
    function draw() {
      ctl.forEach(function (c) { c.show(); });
      slide.value = st.n; many.textContent = st.n + ' 个字';
      var p = pieces(), us = p.total / st.mhz, low = p.low / st.mhz, span = Math.max(9, us * 1.06), X = function (v) { return 70 + 730 * v / span; }, bad = low > 8;
      var g = h('svg', { viewBox: '0 0 820 196', width: 820, height: 196, role: 'img', 'aria-label': '时间轴：片选低多久' });
      function add(tag, at) { g.appendChild(h(tag, at)); }
      function text(x, y, t, css, anchor) { add('text', { x: x, y: y, 'text-anchor': anchor || 'middle', style: 'fill:var(--ink2);font:12px var(--font);' + (css || ''), text: t }); }
      var tick = span < 12 ? 1 : span < 25 ? 2 : span < 50 ? 5 : 10;
      for (var v = 0; v <= span; v += tick) { add('line', { x1: X(v), x2: X(v), y1: 24, y2: 152, style: 'stroke:var(--c-grid)' }); text(X(v), 168, String(v)); }
      text(800, 186, '微秒', '', 'end'); text(62, 62, '片选', 'fill:var(--ink)', 'end'); text(62, 113, '四根线', 'fill:var(--ink)', 'end');
      var line = 'M70,48';
      p.list.forEach(function (q) {
        var a = X(q[0] / st.mhz), b = X((q[0] + q[1] + q[2] + q[3] + 1) / st.mhz), x = a;
        line += ' H' + a.toFixed(1) + ' V72 H' + b.toFixed(1) + ' V48';
        [[q[1], 'var(--s1)', '命令、地址'], [q[2], 'var(--c-grid)', '等'], [q[3], 'var(--s3)', q[4] + ' 个字']].forEach(function (s) {
          var w = 730 * s[0] / st.mhz / span;
          if (s[0]) add('rect', { x: x, y: 94, width: Math.max(w - 0.6, 0.5), height: 32, style: 'fill:' + s[1] });
          if (w > 62) text(x + w / 2, 115, s[2], s[1] === 'var(--c-grid)' ? '' : 'fill:#fff;font-weight:600');
          x += w;
        });
      });
      add('path', { d: line + ' H' + X(span), style: 'fill:none;stroke-width:2.4;stroke:' + (bad ? 'var(--hot,#c23b22)' : 'var(--ink)') });
      if (st.kind !== 'fr') { add('line', { x1: X(8), x2: X(8), y1: 18, y2: 152, style: 'stroke:var(--hot,#c23b22);stroke-width:2;stroke-dasharray:5 4' }); text(X(8) + (span < 12 ? -6 : 6), 16, '从 0 起低到这里就是 8 微秒', 'fill:var(--hot,#c23b22)', span < 12 ? 'end' : 'start'); }
      art.textContent = ''; art.appendChild(g);
      out.textContent = '';
      [['一共', p.total + ' 个周期', true], ['合', us.toFixed(2) + ' 微秒', true], ['命令', p.list.length + ' 条', true], ['每秒能搬', (4 * st.n / us).toFixed(1) + ' MB', true]].concat(st.kind === 'fr' ? [] : [['片选一次最长低', low.toFixed(2) + ' 微秒', !bad]])
        .forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [x[0]]), h('b', { style: x[2] ? '' : 'color:var(--hot,#c23b22)' }, [x[1]])])); });
      note.textContent = st.kind === 'fr' ? 'flash 不用刷新，片选爱低多久低多久：读完也不放开，接着读下一个字只要 10 个周期。'
        : bad ? '超过 8 微秒：PSRAM 腾不出手刷新，别的行里的数据开始漏掉。这种错安静得很，读到坏数据的不是这一次，是以后。'
          : !st.cut ? '没有超过，可是主设备一慢，或者一次再多要几个字，就过去了。控制器不能指望别人。' : p.list.length > 1 ? '每 8 个字放开一次，多花 ' + (p.total - whole(st.kind, st.n) - 1) + ' 个周期，换来的是不管一次要多少，片选都不会太久。' : '不到 8 个字，一条命令就做完了。';
    }
    draw();
  };
  window.LAB_WIDGETS.computer_bus.model = { whole: whole };
})();
