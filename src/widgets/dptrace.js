/* 一条指令走过哪些路：在完整的数据通路图上点亮一条指令用到的线，并写出每根线上的数。
   图和数都由 @gen single_path 在构建时放进页面，数来自 cpu/single/path/path.s 的真实运行，这里只负责显示。 */
window.LAB_WIDGETS.dptrace = function (el, args) {
  var h = LAB.h, data = JSON.parse(document.getElementById('single-path').textContent);
  var tpl = document.getElementById('single-path-svg'), cur = -1;
  el.appendChild(h('style', { text:
    '.dpt .art{overflow-x:auto;margin-top:6px}.dpt .art svg{max-width:100%;height:auto;display:block;margin:0 auto}' +
    '.dpt .dp-v{display:none}.dpt .dp-v.on{display:inline}.dpt .dp-c{transition:opacity .18s}.dpt .dp-live .dp-c{opacity:.3}.dpt .dp-live .dp-c.on{opacity:1}' +
    '.dpt .hdr{display:flex;flex-wrap:wrap;gap:4px 18px;align-items:baseline;margin-top:10px}.dpt .hdr b{font:700 17px var(--mono)}.dpt .hdr small{color:var(--ink3);font-size:13px}' +
    '.dpt .ctl{display:flex;flex-wrap:wrap;gap:5px 7px;margin-top:7px}.dpt .ctl span{font:650 12.4px var(--mono);color:var(--ctl);background:var(--ctl-bg);border:1px solid var(--ctl);border-radius:20px;padding:1px 9px}' +
    '.dpt table{width:100%;border-collapse:collapse;margin-top:10px;font-size:14.4px}.dpt td{padding:5px 10px 5px 0;border-top:1px solid var(--line2);vertical-align:top}.dpt td:first-child{white-space:nowrap;font-weight:650;width:10.5em}' +
    '.dpt:focus-visible{outline-offset:6px}' }));
  var root = h('div', { class: 'dpt', tabindex: '0', 'aria-label': '数据通路演示，左右方向键换一条指令' });
  el.appendChild(root);
  var chips = h('div', { class: 'wrow', role: 'group', 'aria-label': '选一条指令', style: 'gap:6px 7px' });
  var btns = data.map(function (d, i) {
    var b = h('button', { type: 'button', class: 'b', text: d.label, style: 'font-family:var(--mono)', onclick: function () { show(i); } });
    chips.appendChild(b);
    return b;
  });
  var all = h('button', { type: 'button', class: 'b', text: '整张图', onclick: function () { show(-1); } });
  chips.appendChild(all);
  var hdr = h('div', { class: 'hdr' }), ctl = h('div', { class: 'ctl' }), art = h('div', { class: 'art' }), steps = h('table', { 'aria-live': 'polite' });
  [chips, hdr, ctl, art, steps].forEach(function (n) { root.appendChild(n); });
  art.appendChild(tpl.content.cloneNode(true));
  var svg = LAB.$('svg', art);
  root.addEventListener('keydown', function (e) {
    if (e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); show(Math.min(data.length - 1, cur + 1)); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); show(Math.max(0, cur - 1)); }
  });

  /* 数值标签：底色块的宽度跟着文字走，免得盖住旁边的线 */
  function label(g, t) {
    var text = LAB.$('text', g), rect = LAB.$('rect', g), a = g.getAttribute('data-a'), x = +text.getAttribute('x'), w = 8;
    for (var i = 0; i < t.length; i++) w += t.charCodeAt(i) > 0x2e80 ? 11.5 : 7;
    text.textContent = t;
    rect.setAttribute('width', w);
    rect.setAttribute('x', a === 'end' ? x - w + 4 : a === 'start' ? x - 4 : x - w / 2);
  }

  function show(i) {
    var d = data[i];
    cur = i;
    btns.forEach(function (b, k) { b.classList.toggle('primary', k === i); b.setAttribute('aria-pressed', k === i); });
    all.classList.toggle('primary', i < 0);
    hdr.textContent = ctl.textContent = steps.textContent = '';
    svg.classList.toggle('dp-live', i >= 0);
    function mark(cls, attr, has) { LAB.$$(cls, svg).forEach(function (g) { g.classList.toggle('on', has(g.getAttribute(attr), g)); }); }
    mark('.dp-w', 'data-w', function (n) { return !!d && d.wires.indexOf(n) >= 0; });
    mark('.dp-b', 'data-b', function (n) { return !!d && d.blocks.indexOf(n) >= 0; });
    mark('.dp-c', 'data-c', function (n) { return !d || d.ctl.some(function (c) { return c[0] === n; }); });
    mark('.dp-v', 'data-v', function (n, g) { var t = d ? d.vals[n] || '' : ''; label(g, t); return !!t; });
    if (!d) { hdr.appendChild(h('small', { text: '完整的数据通路。选一条指令，只留下它用到的线。' })); return; }
    hdr.appendChild(h('b', { text: d.asm }));
    hdr.appendChild(h('small', { text: '机器码 ' + d.word + '，译码器给出：' }));
    d.ctl.forEach(function (c) { ctl.appendChild(h('span', { text: c[0] + ' = ' + c[1] })); });
    d.steps.forEach(function (s) { steps.appendChild(h('tr', null, [h('td', { text: s[0] }), h('td', { text: s[1] })])); });
  }
  var start = data.map(function (d) { return d.asm.split(' ')[0]; }).indexOf(args.start || 'add');
  show(start < 0 ? 0 : start);
};
