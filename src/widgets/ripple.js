/* 进位链：8 位行波进位加法器里，每个进位要过几级全加器才定得下来。
   规则：a[i] 和 b[i] 相同时，这一位送出的进位与进来的无关，1 级就定；不同时要等进来的进位，在它之后再过 1 级。 */
window.LAB_WIDGETS.ripple = function (el) {
  var h = LAB.h, settle = window.LAB_WIDGETS.ripple.model;
  var a = 0x2D, b = 0x59, t = 99;                                    // t：已经过了几级；99 表示直接看结果
  var grid = h('div', { style: 'display:grid;grid-template-columns:92px repeat(8,minmax(0,1fr));gap:6px 6px;align-items:center;max-width:700px;margin:6px 0 10px' });
  var mono = 'font:600 12px var(--mono);color:var(--ink3);text-align:center';
  function label(s) { return h('div', { style: 'font:600 13px var(--font);color:var(--ink2);text-align:right;padding-right:8px', text: s }); }
  function row(name, make) { var cells = []; grid.appendChild(label(name)); for (var i = 7; i >= 0; i--) { cells[i] = make(i); grid.appendChild(h('div', { style: 'text-align:center' }, [cells[i]])); } return cells; }
  row('第几位', function (i) { return h('div', { style: mono, text: String(i) }); });
  function flip(name, get, set) {
    return row(name, function (i) {
      return h('button', { type: 'button', class: 'bitbtn', style: 'width:40px;height:34px;font-size:16px', 'aria-label': name + ' 第 ' + i + ' 位', onclick: function () { set(get() ^ (1 << i)); t = 99; paint(); } });
    });
  }
  var A = flip('a', function () { return a; }, function (v) { a = v; }), B = flip('b', function () { return b; }, function (v) { b = v; });
  var chip = function () { return h('span', { class: 'vchip', style: 'min-width:40px' }); };
  var mood = row('这一位', function () { return h('span', { style: 'font:650 12.5px var(--font)' }); });
  var C = row('进来的进位', chip), S = row('和', chip);
  var btn = function (text, f, main) { return h('button', { type: 'button', class: 'b' + (main ? ' primary' : ''), text: text, onclick: function () { f(); paint(); } }); };
  var bar = h('div', { class: 'wrow' }, [
    btn('从头开始', function () { t = 0; }, true), btn('再过一级 →', function () { t = t > 90 ? 1 : t + 1; }),
    btn('最坏情况：1111_1111 + 1', function () { a = 255; b = 1; t = 0; }), btn('随机', function () { a = Math.floor(Math.random() * 256); b = Math.floor(Math.random() * 256); t = 0; }),
    btn('直接看结果', function () { t = 99; })]);
  var note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  el.appendChild(grid); el.appendChild(bar); el.appendChild(note);
  function show(c, known, v, tip) { c.textContent = known ? v : '?'; c.className = 'vchip ' + (known ? (v ? 'v1' : 'v0') : 'vx'); c.title = tip; }
  function paint() {
    var r = settle(a, b, 0);
    for (var i = 0; i < 8; i++) {
      [[A, a], [B, b]].forEach(function (p) { var on = (p[1] >> i) & 1; p[0][i].textContent = on; p[0][i].classList.toggle('on', !!on); p[0][i].setAttribute('aria-pressed', on ? 'true' : 'false'); });
      mood[i].textContent = { G: '产生', P: '传播', K: '消灭' }[r.mood[i]];
      mood[i].style.color = 'var(--' + { G: 'gold', P: 'data', K: 'ink3' }[r.mood[i]] + ')';
      show(C[i], r.ready[i] <= t, r.c[i], '第 ' + r.ready[i] + ' 级之后定下来');
      show(S[i], r.ready[i] + 1 <= t, (r.sum >> i) & 1, '第 ' + (r.ready[i] + 1) + ' 级之后定下来');
    }
    var eq = a + ' + ' + b + ' = ' + (a + b);
    if (t > 90) note.textContent = eq + '。这组输入要过 ' + r.done + ' 级才全部定下来；最长的一段“传播”有 ' + r.run + ' 位。';
    else if (t >= r.done) note.textContent = '过了 ' + t + ' 级：全部定下来了，' + eq + '。这组输入正好需要 ' + r.done + ' 级。';
    else note.textContent = '过了 ' + t + ' 级：问号还没有定下来，它们在等右边的进位。';
  }
  paint();
};
/* c[i] 是进入第 i 位的进位，ready[i] 是它在第几级之后确定；done 是所有的和与最后的进位都确定需要的级数 */
window.LAB_WIDGETS.ripple.model = function (a, b, cin) {
  var c = [cin], ready = [0], mood = [], run = 0, longest = 0, done = 0, sum = 0;
  for (var i = 0; i < 8; i++) {
    var x = (a >> i) & 1, y = (b >> i) & 1;
    mood.push(x & y ? 'G' : x | y ? 'P' : 'K');
    sum |= (x ^ y ^ c[i]) << i;
    done = Math.max(done, ready[i] + 1);
    c.push(x === y ? x : c[i]);
    ready.push(x === y ? 1 : ready[i] + 1);
    run = x === y ? 0 : run + 1;
    longest = Math.max(longest, run);
  }
  return { c: c, ready: ready, mood: mood, sum: sum, done: Math.max(done, ready[8]), run: longest };
};
