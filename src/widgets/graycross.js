/* 几位一起过桥：发送端从一个数变到下一个数，每一位到达的时刻不太一样；接收端在某个时刻采样。
   拖动采样时刻，看二进制和格雷码各会采到什么。 */
(function () {
  'use strict';
  var W = 4, LATE = [0.42, 0.10, 0.74, 0.26];                     // 第 0 – 3 位各晚到多少（走线长短不一，单位 ns）
  var M = {
    gray: function (b) { return b ^ (b >> 1); },
    bin: function (g) { var b = 0; for (; g; g >>= 1) b ^= g; return b; },
    /* 采样时刻 t：每一位各自看是新值还是旧值 */
    sample: function (a, b, t) { var v = 0; for (var i = 0; i < W; i++) v |= (((t >= LATE[i] ? b : a) >> i) & 1) << i; return v; },
    late: LATE
  };
  function bits(v) { return ('000' + v.toString(2)).slice(-W); }

  function graycross(el) {
    var h = window.LAB.h, st = { n: 7, t: 0.33 };
    function txt(x, y, s, o) { o = o || {}; return h('text', { x: x, y: y, 'font-size': o.size || 12.5, 'text-anchor': o.anchor || 'middle', fill: 'var(--' + (o.c || 'ink') + ')', 'font-weight': o.w || 500, 'font-family': o.mono ? 'var(--mono)' : 'var(--font)', text: s }); }
    var tin = h('input', { type: 'range', min: 0, max: 1000, 'aria-label': '采样时刻', style: 'width:min(420px,60vw)', oninput: function () { st.t = this.value / 1000; paint(); } });
    var tb = h('b', { style: 'font-family:var(--mono);color:var(--ink)' }), nb = h('b', { style: 'font-family:var(--mono);color:var(--ink);min-width:5.2em;text-align:center' });
    function step(d) { return function () { st.n = (st.n + d + 16) % 16; paint(); }; }
    var row = h('div', { class: 'wrow' }, [h('span', { style: 'display:inline-flex;gap:8px;align-items:center' }, [h('button', { class: 'b', type: 'button', text: '←', 'aria-label': '前一个数', onclick: step(-1) }), nb, h('button', { class: 'b', type: 'button', text: '→', 'aria-label': '后一个数', onclick: step(1) })]),
      h('label', {}, ['采样时刻', tin, tb])]);
    var pic = h('div'), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    var PW = 330, T0 = 58, X = function (x0, t) { return x0 + T0 + (PW - T0 - 26) * (t + 0.25) / 1.5; };

    function panel(x0, title, a, b, kids, conv) {
      var got = M.sample(a, b, st.t), val = conv(got), old = st.n, neu = (st.n + 1) % 16, ok = val === old || val === neu;
      kids.push(txt(x0 + PW / 2, 16, title, { w: 700, size: 14 }));
      kids.push(txt(x0 + PW / 2, 36, bits(a) + ' → ' + bits(b), { mono: true, size: 14, c: 'ink2', w: 650 }));
      for (var i = W - 1; i >= 0; i--) {
        var y = 54 + (W - 1 - i) * 34, o = (a >> i) & 1, n = (b >> i) & 1, yo = o ? y : y + 20, yn = n ? y : y + 20, xc = X(x0, LATE[i]), diff = o !== n;
        kids.push(txt(x0 + T0 - 14, y + 14, '第 ' + i + ' 位', { anchor: 'end', size: 12, c: 'ink2' }));
        kids.push(h('path', { d: 'M' + X(x0, -0.25) + ',' + yo + ' H' + xc + ' V' + yn + ' H' + X(x0, 1.25), fill: 'none', stroke: 'var(--' + (diff ? 'data' : 'ink3') + ')', 'stroke-width': diff ? 2.4 : 1.6 }));
        kids.push(txt(x0 + PW - 10, y + 14.5, String((got >> i) & 1), { mono: true, size: 15, w: 750, c: diff ? (st.t >= LATE[i] ? 'comb' : 'seq') : 'ink3' }));
      }
      kids.push(h('line', { x1: X(x0, st.t), x2: X(x0, st.t), y1: 46, y2: 186, stroke: 'var(--hot)', 'stroke-width': 1.8 }));
      kids.push(txt(X(x0, st.t), 200, '采样', { c: 'hot', w: 700, size: 12 }));
      kids.push(h('rect', { x: x0 + 40, y: 212, width: PW - 60, height: 34, rx: 8, fill: 'var(--' + (ok ? 'mem' : 'hot') + '-bg)', stroke: 'var(--' + (ok ? 'mem' : 'hot') + ')', 'stroke-width': 1.3 }));
      kids.push(txt(x0 + 40 + (PW - 60) / 2, 234, '采到 ' + bits(got) + (conv === M.bin ? '，也就是 ' : ' = ') + val + (ok ? (val === old ? '（旧值）' : '（新值）') : '：从来没有过'), { size: 13.5, w: 700, c: ok ? 'mem' : 'hot' }));
      return ok;
    }

    function paint() {
      var neu = (st.n + 1) % 16, kids = [];
      tin.value = Math.round(st.t * 1000); tb.textContent = st.t.toFixed(2) + ' ns'; nb.textContent = st.n + ' → ' + neu;
      var a = panel(30, '二进制', st.n, neu, kids, function (v) { return v; }), g = panel(440, '格雷码', M.gray(st.n), M.gray(neu), kids, M.bin);
      pic.innerHTML = '';
      pic.appendChild(h('svg', { viewBox: '0 0 800 254', width: '100%', role: 'img', 'aria-label': '二进制采到' + (a ? '对的' : '错的') + '，格雷码采到' + (g ? '对的' : '错的') }, kids));
      var k = bits(st.n ^ neu).replace(/0/g, '').length;
      note.textContent = '从 ' + st.n + ' 到 ' + neu + '，二进制有 ' + k + ' 位要变，格雷码只有 1 位。' + (k > 1 ? '把采样时刻慢慢拖过去：二进制在中间会冒出没有过的数，格雷码只会是旧值或新值。' : '这一步二进制也只变 1 位，所以两边都不会错。');
    }
    el.appendChild(row); el.appendChild(pic); el.appendChild(note);
    paint();
  }
  graycross.model = M;
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.graycross = graycross;
})();
