/* 先问占多大：一块占整体的几成，它自己能省几成，整体就省多少。几个例子的数取自前几章：译码器和 ALU 是综合后的面积，寄存器堆是布完线的（原来的 RTL，工具做 48,177；锁存器阵列 21,100；整颗 91,663 µm²）。 */
(function () {
  'use strict';
  var EXAMPLES = [
    { name: '译码器', p: 0.9, s: 10, say: '省一成的译码器，放进处理器里看不见。' },
    { name: 'ALU', p: 5.6, s: 35, say: '真的装进去量过：手工的网表省 1.5%，比算出来的还少；同样的主意写成 RTL，省 2.1%。' },
    { name: '寄存器堆', p: 53, s: 56, say: '占一半多的一块省一半多，整体就省三成：这里才值得花力气。' }
  ];
  function whole(p, s) { return p * s / 100; }                                      /* 都是百分数 */
  function widget(el) {
    var h = window.LAB.h, st = { p: 5.6, s: 35, note: EXAMPLES[1].say };
    function slider(key, label, max, step) {
      var out = h('output', { style: 'font-family:var(--mono);min-width:4.2em;display:inline-block;text-align:right' });
      var inp = h('input', { type: 'range', min: 0, max: max, step: step, 'aria-label': label, style: 'width:min(320px,60vw)', oninput: function () { st[key] = +this.value; st.note = ''; paint(); } });
      return { row: h('div', { class: 'wrow' }, [h('label', { style: 'min-width:9em' }, [label]), inp, out]), set: function () { inp.value = st[key]; out.textContent = st[key].toFixed(1) + '%'; } };
    }
    var a = slider('p', '这一块占整体的', 100, 0.1), b = slider('s', '它自己能省', 100, 1);
    var pick = h('div', { class: 'wrow' }, [h('span', { class: 'wnote', text: '前几章的例子：' })].concat(EXAMPLES.map(function (e) { return h('button', { class: 'b', type: 'button', text: e.name, onclick: function () { st.p = e.p; st.s = e.s; st.note = e.say; paint(); } }); })));
    var pic = h('div', { style: 'overflow-x:auto' }), say = h('div', { class: 'wnote', 'aria-live': 'polite' });
    [pick, a.row, b.row, pic, say].forEach(function (x) { el.appendChild(x); });
    function paint() {
      a.set(); b.set();
      var W = 700, X = 58, w = whole(st.p, st.s), part = st.p / 100 * W, rest = W - part, now = part * (1 - st.s / 100), o = [];
      function bar(y, label, first) {
        o.push(h('text', { x: X - 10, y: y + 21, 'text-anchor': 'end', 'font-size': 13.5, fill: 'var(--ink2)', text: label }));
        o.push(h('rect', { x: X, y: y, width: Math.max(0, first), height: 32, fill: 'var(--ctl-bg)', stroke: 'var(--ctl)', 'stroke-width': 1.6 }));
        o.push(h('rect', { x: X + first, y: y, width: rest, height: 32, fill: 'var(--io-bg)', stroke: 'var(--line)', 'stroke-width': 1.2 }));
        if (rest > 120) o.push(h('text', { x: X + first + rest / 2, y: y + 21, 'text-anchor': 'middle', 'font-size': 13, fill: 'var(--ink2)', text: '别的，没有动' }));
      }
      bar(8, '原来', part); bar(56, '现在', now);
      if (part - now > 0.5) {
        o.push(h('rect', { x: X + now + rest, y: 56, width: part - now, height: 32, fill: 'none', stroke: 'var(--mem)', 'stroke-width': 2, 'stroke-dasharray': '5 4' }));
        o.push(h('text', { x: X + W, y: 108, 'text-anchor': 'end', 'font-size': 13.5, 'font-weight': 700, fill: 'var(--mem)', text: '整体省 ' + w.toFixed(1) + '%' }));
      } else o.push(h('text', { x: X + W, y: 108, 'text-anchor': 'end', 'font-size': 13.5, fill: 'var(--ink3)', text: '整体省 ' + w.toFixed(1) + '%' }));
      pic.innerHTML = '';
      pic.appendChild(h('svg', { viewBox: '0 0 780 118', style: 'width:100%;max-width:780px', role: 'img', 'aria-label': '整体省 ' + w.toFixed(1) + '%' }, o));
      say.textContent = '占 ' + st.p.toFixed(1) + '% 的一块省 ' + st.s.toFixed(0) + '%，整体省 ' + st.p.toFixed(1) + '% × ' + st.s.toFixed(0) + '% = ' + w.toFixed(1) + '%。就算它一点面积也不要，整体最多省 ' + st.p.toFixed(1) + '%。' + st.note;
    }
    paint();
  }
  widget.model = { whole: whole, examples: EXAMPLES };
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.llmcraft_share = widget;
})();
