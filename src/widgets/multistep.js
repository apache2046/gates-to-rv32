/* 多周期处理器，一个周期一个周期地走：点亮这个周期用到的线，写出每根线上的数、这一步做什么、沿到来时谁更新。
   图和数都由 @gen multi_steps 在构建时放进页面，数来自 cpu/multi/path/path.s 的真实运行，这里只负责显示。 */
window.LAB_WIDGETS.multistep = function (el, args) {
  var h = LAB.h, data = JSON.parse(document.getElementById('multi-steps').textContent);
  var tpl = document.getElementById('multi-steps-svg'), cur = 0, at = 0;
  el.appendChild(h('style', { text:
    '.mst .art{overflow-x:auto;margin-top:8px}.mst .art svg{max-width:100%;height:auto;display:block;margin:0 auto}' +
    '.mst .dp-v{display:none}.mst .dp-v.on{display:inline}' +
    '.mst .hdr{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;margin-top:12px}.mst .hdr b{font:700 17px var(--mono);min-width:11.5em}' +
    '.mst .track{display:flex;align-items:center;gap:0;flex-wrap:wrap}.mst .track button{font:650 12.8px var(--mono);border-radius:7px;padding:4px 10px;min-height:30px}' +
    '.mst .track i{width:18px;height:2px;background:var(--line)}.mst .nav{margin-left:auto;display:flex;gap:7px}' +
    '.mst table{width:100%;border-collapse:collapse;margin-top:10px;font-size:14.6px}.mst td{padding:6px 10px 6px 0;border-top:1px solid var(--line2);vertical-align:top;height:2.6em}' +
    '.mst td:first-child{white-space:nowrap;font-weight:650;width:8.6em}.mst:focus-visible{outline-offset:6px}' }));
  var root = h('div', { class: 'mst', tabindex: '0', 'aria-label': '多周期处理器演示，左右方向键换一个周期' });
  el.appendChild(root);
  var chips = h('div', { class: 'wrow', role: 'group', 'aria-label': '选一条指令', style: 'gap:6px 7px' });
  var btns = data.map(function (d, i) {
    var b = h('button', { type: 'button', class: 'b', text: d.label, style: 'font-family:var(--mono)', onclick: function () { show(i, 0); } });
    chips.appendChild(b);
    return b;
  });
  var name = h('b'), track = h('div', { class: 'track', role: 'group', 'aria-label': '选一个周期' });
  var back = h('button', { type: 'button', class: 'b', text: '上一个周期', onclick: function () { move(-1); } });
  var next = h('button', { type: 'button', class: 'b', text: '下一个周期', onclick: function () { move(1); } });
  var hdr = h('div', { class: 'hdr' }, [name, track, h('div', { class: 'nav' }, [back, next])]);
  var art = h('div', { class: 'art' }), say = h('td'), edge = h('td');
  var tab = h('table', { 'aria-live': 'polite' }, [h('tr', null, [h('td', { text: '这个周期' }), say]), h('tr', null, [h('td', { text: '沿到来时' }), edge])]);
  [chips, hdr, art, tab].forEach(function (n) { root.appendChild(n); });
  art.appendChild(tpl.content.cloneNode(true));
  var svg = LAB.$('svg', art);
  svg.classList.add('dp-live');
  root.addEventListener('keydown', function (e) {
    if (e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); move(1); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); move(-1); }
  });

  /* 走到这条指令的最后一个周期，再往后就是下一条指令的第一个周期 */
  function move(d) {
    var i = cur, k = at + d;
    if (k >= data[i].steps.length) { if (i + 1 >= data.length) return; i++; k = 0; }
    if (k < 0) { if (i === 0) return; i--; k = data[i].steps.length - 1; }
    show(i, k);
  }
  /* 数值标签：底色块的宽度跟着文字走，免得盖住旁边的线 */
  function label(g, t) {
    var text = LAB.$('text', g), rect = LAB.$('rect', g), a = g.getAttribute('data-a'), x = +text.getAttribute('x'), w = 8;
    for (var i = 0; i < t.length; i++) w += t.charCodeAt(i) > 0x2e80 ? 11.5 : 7;
    text.textContent = t;
    rect.setAttribute('width', w);
    rect.setAttribute('x', a === 'end' ? x - w + 4 : a === 'start' ? x - 4 : x - w / 2);
  }

  function show(i, k) {
    var d = data[i], s = d.steps[k];
    cur = i; at = k;
    btns.forEach(function (b, n) { b.classList.toggle('primary', n === i); b.setAttribute('aria-pressed', n === i); });
    name.textContent = d.asm;
    track.textContent = '';
    d.steps.forEach(function (t, n) {
      if (n) track.appendChild(h('i'));
      track.appendChild(h('button', { type: 'button', class: 'b' + (n === k ? ' primary' : ''), text: t.st, 'aria-pressed': n === k, onclick: function () { show(i, n); } }));
    });
    back.disabled = i === 0 && k === 0;
    next.disabled = i === data.length - 1 && k === d.steps.length - 1;
    function mark(cls, attr, has) { LAB.$$(cls, svg).forEach(function (g) { g.classList.toggle('on', has(g.getAttribute(attr), g)); }); }
    mark('.dp-w', 'data-w', function (n) { return s.wires.indexOf(n) >= 0; });
    mark('.dp-b', 'data-b', function (n) { return s.blocks.indexOf(n) >= 0; });
    mark('.dp-v', 'data-v', function (n, g) { var t = s.vals[n] || ''; label(g, t); return !!t; });
    say.textContent = s.say;
    edge.textContent = s.edge;
  }
  var start = data.map(function (d) { return d.asm.split(' ')[0]; }).indexOf(args.start || 'lw');
  show(start < 0 ? 0 : start, 0);
};
