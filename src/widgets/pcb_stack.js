// 一块板由哪几张片压成：几种公布的叠层，或者自己换一张片，看一共多厚、正面的铜离地有多远。侧面照比例画。
// 前两种的厚度和 pcb/flow 导出的 .gbrjob 一样（pcb/basics/jscheck.py 比对），OSH Park 和 AISLER 抄自它们自己的网页。
(function () {
  'use strict';
  var KIND = ['mask', 'cu', 'pp', 'cu', 'core', 'cu', 'pp', 'cu', 'mask'];
  var STACKS = [
    { name: '两层板', who: '书里的 count4', mm: [0.0152, 0.035, 1.51, 0.035, 0.0152] },
    { name: 'JLC04161H-7628', who: '嘉立创，书里的 core', mm: [0.0152, 0.035, 0.2104, 0.0152, 1.065, 0.0152, 0.2104, 0.035, 0.0152] },
    { name: 'JLC04161H-3313', who: '嘉立创，换一种薄的半固化片', mm: [0.0152, 0.035, 0.0994, 0.0152, 1.265, 0.0152, 0.0994, 0.035, 0.0152] },
    { name: 'OSH Park 四层', who: '半固化片是 FR408HR', mm: [0.0152, 0.0432, 0.1999, 0.0173, 0.9906, 0.0173, 0.1999, 0.0432, 0.0152] },
    { name: 'AISLER 四层', who: '两张 1080 叠在一起；阻焊的厚度没有写，照 0.015 算', mm: [0.0152, 0.035, 0.14, 0.035, 1.2, 0.035, 0.14, 0.035, 0.0152] }
  ];
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.pcb_stack = function (el) {
    var h = LAB.h, st = { k: 1, top: 0, core: 0, low: 0 };
    var seg = h('select', { 'aria-label': '哪一种叠层', style: 'max-width:430px', onchange: function () { take(+seg.value); draw(); } });
    STACKS.forEach(function (s, k) { seg.appendChild(h('option', { value: k }, [s.name + '（' + s.who + '）'])); });
    function slider(label, key, min, max, step) {
      var b = h('b', {}), r = h('input', { type: 'range', min: min, max: max, step: step, 'aria-label': label, oninput: function () { st[key] = +r.value; draw(); } });
      return { el: h('label', { style: 'display:grid;grid-template-columns:9em 190px auto;gap:10px;align-items:center' }, [label, r, b]), show: function (off) { r.disabled = off; r.value = st[key]; b.textContent = off ? '没有这张' : st[key].toFixed(3) + ' mm'; } };
    }
    var a = slider('上面的半固化片', 'top', 0.05, 0.6, 0.0002), b = slider('中间的芯板', 'core', 0.2, 1.7, 0.0002), c = slider('下面的半固化片', 'low', 0.05, 0.6, 0.0002);
    var svg = h('svg', { viewBox: '0 0 340 366', width: 340, height: 366, role: 'img', 'aria-label': '板子的侧面，照比例' }), out = h('div', { class: 'readouts', style: 'grid-template-columns:repeat(3,minmax(0,1fr))' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    el.appendChild(h('div', { class: 'wrow', style: 'align-items:flex-start;gap:10px 26px' }, [svg, h('div', { style: 'flex:1;min-width:0;display:grid;gap:12px' }, [h('label', { style: 'display:grid;gap:5px;justify-items:start' }, ['从哪一种开始', seg]), a.el, b.el, c.el, out, note])]));
    function take(k) { st.k = k; var m = STACKS[k].mm, two = m.length === 5; st.top = two ? 0.2 : m[2]; st.core = m[two ? 2 : 4]; st.low = two ? 0.2 : m[6]; }
    function text(x, y, s, cls, anchor) { return h('text', { x: x, y: y, class: cls || 'f-ink2', 'text-anchor': anchor || 'start', style: 'font:12px var(--font)' }, [s]); }
    function draw() {
      var m = STACKS[st.k].mm.slice(), two = m.length === 5, kind = two ? ['mask', 'cu', 'core', 'cu', 'mask'] : KIND, y = 10, cls = { mask: 'b-mem', cu: 'b-seq', pp: 'f-gold', core: 'f-io' };
      seg.value = st.k; a.show(two); b.show(false); c.show(two);
      if (two) m[2] = st.core; else { m[2] = st.top; m[4] = st.core; m[6] = st.low; }
      var total = m.reduce(function (x, z) { return x + z; }, 0), s = Math.min(210, 346 / total), names = { pp: '半固化片', core: '芯板' }, layer = 0, tags = [];
      svg.textContent = '';
      m.forEach(function (mm, k) {
        var hh = mm * s, mid = y + hh / 2, label = kind[k] === 'cu' ? '第 ' + (++layer) + ' 层铜 ' + (mm * 1000).toFixed(0) + ' µm' : kind[k] === 'mask' ? '' : names[kind[k]] + ' ' + mm.toFixed(3) + ' mm';
        svg.appendChild(h('rect', { x: 4, y: y, width: 160, height: Math.max(1.2, hh), class: cls[kind[k]], 'stroke-width': 0 }));
        if (label) tags.push({ mid: mid, y: Math.max(mid + 4, (tags.length ? tags[tags.length - 1].y : -99) + 15), label: label, cls: kind[k] === 'cu' ? 't-seq' : 'f-ink2' });
        y += hh;
      });
      // 薄片都挤在最下面的时候，字从下往上让，免得出界
      for (var i = tags.length - 1, room = 360; i >= 0; i--, room -= 15) tags[i].y = Math.min(tags[i].y, room);
      tags.forEach(function (t) { svg.appendChild(h('line', { x1: 166, x2: 180, y1: t.mid, y2: t.y - 4, class: 's-dim', 'stroke-width': 1 })); svg.appendChild(text(184, t.y, t.label, t.cls)); });
      var ok = total >= 1.44 && total <= 1.76, gap = m[2], ref = 1.51;
      out.textContent = '';
      [['一共多厚', total.toFixed(3) + ' mm'], ['正面的铜离地', gap.toFixed(3) + ' mm'], ['比两层板近', (ref / gap).toFixed(1) + ' 倍']].forEach(function (r) { out.appendChild(h('div', { class: 'readout' }, [h('small', {}, [r[0]]), h('b', {}, [r[1]])])); });
      var bent = !two && Math.abs(st.top - st.low) > 0.02;
      note.textContent = (ok ? '在 1.6 mm ± 10 % 里面，合格。' : '超出 1.6 mm ± 10 %（1.44 – 1.76），不能当 1.6 mm 的板子卖。') + (bent ? '上下两张不一样厚：压合和焊接时受热，两边胀缩不一样，板子容易翘。公布的叠层都是上下对称的。' : '');
      note.style.color = ok && !bent ? '' : 'var(--hot)';
    }
    take(1); draw();
  };
  window.LAB_WIDGETS.pcb_stack.model = STACKS;
})();
