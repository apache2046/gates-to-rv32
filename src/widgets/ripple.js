/* 进位链：8 位行波进位加法器里，每个进位要等多少级才能定下来。
   规则：a[i] 和 b[i] 相同时，这一位的进位输出不依赖进位输入，1 级就定；
         不同时要等进位输入，在它之后再过 1 级。 */
window.SVLAB_WIDGETS.ripple = function (el) {
  var h = window.SVLAB_H, M = window.SVLAB_WIDGETS.ripple.model;
  var a = 0x5A, b = 0x33, t = 99;
  function bitRow(label, get, set) {
    var row = h('div', { class: 'wrow', style: 'gap:6px;margin:4px 0' }, [h('code', { text: label, style: 'width:20px' })]);
    var btns = [];
    for (var i = 7; i >= 0; i--) (function (bit) {
      var btn = h('button', { type: 'button', class: 'bitbtn', style: 'width:38px;height:34px;font-size:16px', onclick: function () { set(get() ^ (1 << bit)); t = 99; paint(); } });
      btns.push([bit, btn]); row.appendChild(btn);
    })(i);
    row.paintBits = function () { btns.forEach(function (p) { var on = (get() >> p[0]) & 1; p[1].textContent = on; p[1].classList.toggle('on', !!on); }); };
    return row;
  }
  var rowA = bitRow('a', function () { return a; }, function (v) { a = v; });
  var rowB = bitRow('b', function () { return b; }, function (v) { b = v; });
  var carryRow = h('div', { class: 'wrow', style: 'gap:6px;margin:4px 0' }, [h('code', { text: 'c', style: 'width:20px' })]);
  var sumRow = h('div', { class: 'wrow', style: 'gap:6px;margin:4px 0' }, [h('code', { text: 's', style: 'width:20px' })]);
  var cCells = [], sCells = [];
  for (var i = 7; i >= 0; i--) {
    var c = h('span', { class: 'vchip', style: 'width:38px' }), s = h('span', { class: 'vchip', style: 'width:38px' });
    cCells.push([i, c]); sCells.push([i, s]); carryRow.appendChild(c); sumRow.appendChild(s);
  }
  var note = h('div', { class: 'wnote' });
  var bar = h('div', { class: 'wrow' }, [
    h('button', { type: 'button', class: 'b primary', text: '从头一级一级走', onclick: function () { t = 0; paint(); } }),
    h('button', { type: 'button', class: 'b', text: '再过一级 →', onclick: function () { if (t > 90) t = 0; else t++; paint(); } }),
    h('button', { type: 'button', class: 'b', text: '最坏情况：1111_1111 + 1', onclick: function () { a = 255; b = 1; t = 0; paint(); } }),
    h('button', { type: 'button', class: 'b', text: '随机', onclick: function () { a = Math.floor(Math.random() * 256); b = Math.floor(Math.random() * 256); t = 0; paint(); } })
  ]);
  el.appendChild(rowA); el.appendChild(rowB);
  el.appendChild(h('div', { class: 'hint', text: '进入每一位的进位 c，和每一位的和 s（“?” 表示还没定下来）：' }));
  el.appendChild(carryRow); el.appendChild(sumRow); el.appendChild(bar); el.appendChild(note);
  function paint() {
    rowA.paintBits(); rowB.paintBits();
    var r = M.settle(a, b);
    cCells.forEach(function (p) {
      var known = r.cReady[p[0]] <= t;
      p[1].textContent = known ? r.c[p[0]] : '?'; p[1].className = 'vchip ' + (known ? (r.c[p[0]] ? 'v1' : 'v0') : 'vx');
      p[1].title = 'c' + p[0] + ' 在第 ' + r.cReady[p[0]] + ' 级之后定下来';
    });
    sCells.forEach(function (p) {
      var known = r.cReady[p[0]] + 1 <= t;
      var bit = (r.sum >> p[0]) & 1;
      p[1].textContent = known ? bit : '?'; p[1].className = 'vchip ' + (known ? (bit ? 'v1' : 'v0') : 'vx');
    });
    var total = r.done;
    if (t > 90) note.textContent = a + ' + ' + b + ' = ' + (a + b) + '。这组输入要 ' + total + ' 级才全部稳定；最长的一段连续进位传递有 ' + r.chain + ' 位。';
    else if (t >= total) note.textContent = '第 ' + t + ' 级：全部稳定，' + a + ' + ' + b + ' = ' + (a + b) + '。这组输入需要 ' + total + ' 级。';
    else note.textContent = '第 ' + t + ' 级：还有进位在路上。';
  }
  paint();
};
window.SVLAB_WIDGETS.ripple.model = {
  /* cReady[i]：进入第 i 位的进位在第几级之后确定（c0 = cin，从一开始就确定）。done：所有和都稳定需要的级数。 */
  settle: function (a, b) {
    var c = [0], ready = [0], chain = 0, run = 0;
    for (var i = 0; i < 8; i++) {
      var ai = (a >> i) & 1, bi = (b >> i) & 1;
      c.push((ai & bi) | (ai & c[i]) | (bi & c[i]));
      if (ai === bi) { ready.push(1); run = 0; }
      else { ready.push(ready[i] + 1); run++; chain = Math.max(chain, run); }
    }
    var done = 0;
    for (var j = 0; j < 8; j++) done = Math.max(done, ready[j] + 1);
    return { c: c, cReady: ready, sum: (a + b) & 255, done: done, chain: chain };
  }
};
