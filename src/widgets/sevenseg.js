/* sevenseg：四位数码管计算器。它按需求表做成，读者拿它查“这一组输入应当显示什么”。
   计算和图案放在 LAB.calcDisplay、LAB.calcSeg 里，和画图分开，方便用 node 拿它和参考设计的全部 262144 组输出对照。 */
(function () {
  /* 返回四个字符、真正的结果、用到哪一条需求 */
  LAB.calcDisplay = function (a, b, op) {
    var v = [a + b, a - b, a * b, b ? Math.floor(a / b) : null][op], req = [1, v < 0 ? 3 : 2, v > 9999 ? 5 : 4, b ? 6 : 7][op];
    var text = req === 7 ? ' Err' : req === 5 ? '----' : ('    ' + v).slice(-4);
    return { value: v, req: req, text: text };
  };
  /* 每个字符点亮哪几段，{g, f, e, d, c, b, a} */
  LAB.calcSeg = { ' ': 0x00, '0': 0x3F, '1': 0x06, '2': 0x5B, '3': 0x4F, '4': 0x66, '5': 0x6D, '6': 0x7D, '7': 0x07, '8': 0x7F, '9': 0x6F, '-': 0x40, 'E': 0x79, 'r': 0x50 };

  window.LAB_WIDGETS.sevenseg = function (el) {
    var h = LAB.h, st = { a: 3, b: 5, op: 1 };
    var OPS = [['+', '00'], ['−', '01'], ['×', '10'], ['÷', '11']];
    var RULE = {
      1: 'R1：加法，结果靠右，前面多余的 0 不显示',
      2: 'R2：减法，够减。结果是 0 时显示一个 0',
      3: 'R3：减法，不够减。负号紧挨着最左边的数字',
      4: 'R4：乘法，积不超过 9999',
      5: 'R5：乘法，积超过 9999，四位装不下，显示四个负号',
      6: 'R6：除法，只要商，向 0 取整',
      7: 'R7：除以 0，显示 Err，最左边空一位'
    };
    var TRY = [[3, 5, 1], [7, 7, 1], [0, 255, 1], [9, 255, 0], [99, 101, 2], [100, 100, 2], [7, 9, 3], [5, 0, 3]];
    var SHAPE = {
      a: '24,10 30,4 78,4 84,10 78,16 30,16', b: '86,12 92,18 92,62 86,68 80,62 80,18', c: '86,72 92,78 92,122 86,128 80,122 80,78',
      d: '24,130 30,124 78,124 84,130 78,136 30,136', e: '22,72 28,78 28,122 22,128 16,122 16,78', f: '22,12 28,18 28,62 22,68 16,62 16,18',
      g: '24,70 30,64 78,64 84,70 78,76 30,76'
    };

    function field(k, name) {
      var i = h('input', { type: 'number', min: 0, max: 255, step: 1, 'aria-label': name, style: 'width:88px', oninput: function () {
        var v = parseInt(i.value, 10);
        st[k] = v >= 0 ? Math.min(255, v) : 0;
        draw(i);
      }, onblur: function () { draw(); } });
      return i;
    }
    var ia = field('a', 'a，0 到 255'), ib = field('b', 'b，0 到 255');
    var seg = h('div', { class: 'seg', role: 'group', 'aria-label': '运算' }), tries = h('div', { class: 'wrow', style: 'gap:6px' });
    OPS.forEach(function (o, k) { seg.appendChild(h('button', { type: 'button', text: o[0], 'aria-label': '运算 ' + o[0], onclick: function () { st.op = k; draw(); } })); });
    TRY.forEach(function (t) {
      tries.appendChild(h('button', { type: 'button', class: 'b', text: t[0] + ' ' + OPS[t[2]][0] + ' ' + t[1], onclick: function () { st.a = t[0]; st.b = t[1]; st.op = t[2]; draw(); } }));
    });
    var polys = [], svg = h('svg', { viewBox: '0 0 432 140', width: 432, height: 140, style: 'max-width:100%;height:auto', role: 'img' });
    for (var d = 0; d < 4; d++) {
      var g = h('g', { transform: 'translate(' + d * 108 + ' 0)' }), p = {};
      for (var k in SHAPE) { p[k] = h('polygon', { points: SHAPE[k] }); g.appendChild(p[k]); }
      polys.push(p); svg.appendChild(g);
    }
    var sum = h('div', { style: 'font-size:22px;font-weight:700' }), opv = h('div', { class: 'wnote' }), rule = h('div', { style: 'margin-top:10px' }), out = h('div', { class: 'readouts' });
    el.appendChild(h('div', { class: 'wrow' }, [ia, seg, ib]));
    el.appendChild(tries);
    el.appendChild(h('div', { class: 'wrow', style: 'gap:28px;align-items:center;padding:14px 0 6px' }, [svg, h('div', { style: 'flex:1 1 240px;min-width:220px' }, [sum, opv, rule])]));
    el.appendChild(out);

    function bin7(v) { var s = ('000000' + v.toString(2)).slice(-7); return "7'b" + s.slice(0, 3) + '_' + s.slice(3); }
    /* typing：正在输入的那个框，先不要改写它里面的字 */
    function draw(typing) {
      var r = LAB.calcDisplay(st.a, st.b, st.op);
      if (typing !== ia) ia.value = st.a;
      if (typing !== ib) ib.value = st.b;
      LAB.$$('button', seg).forEach(function (b, k) { b.classList.toggle('on', k === st.op); b.setAttribute('aria-pressed', k === st.op ? 'true' : 'false'); });
      r.text.split('').forEach(function (c, i) {
        var bits = LAB.calcSeg[c];
        'abcdefg'.split('').forEach(function (s, k) { polys[i][s].setAttribute('style', 'fill:var(' + (bits >> k & 1 ? '--hot' : '--line2') + ')'); });
      });
      svg.setAttribute('aria-label', '显示：' + (r.text.replace(/ /g, '') || '空'));
      sum.textContent = st.a + ' ' + OPS[st.op][0] + ' ' + st.b + (r.value === null ? '：没有定义' : ' = ' + String(r.value).replace('-', '−') + (st.op === 3 && st.a % st.b ? ' 余 ' + st.a % st.b : ''));
      opv.textContent = "op = 2'b" + OPS[st.op][1];
      rule.textContent = RULE[r.req];
      out.innerHTML = '';
      var rows = [];
      for (var i = 0; i < 4; i++) rows.push(['seg[' + (3 - i) + ']', bin7(LAB.calcSeg[r.text[i]])]);
      rows.forEach(function (x) { out.appendChild(h('div', { class: 'readout' }, [h('small', { text: x[0] }), h('b', { style: 'font-size:14px', text: x[1] })])); });
    }
    draw();
  };
})();
