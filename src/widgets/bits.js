/* 拨码器：同一串位，同时用无符号和有符号两种读法看；两个数相加、相减，看进位、看溢出，在数轮上看它绕了多远。
   计算都在 .model 里，4 位的全部输入、8 位的全部输入都和 Icarus 对照过。 */
window.LAB_WIDGETS.bits = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.bits.model;
  var w = +(args.width || 4), A = 12, X = 7, op = 'add', note = '';

  el.appendChild(h('style', { text:
    '.bt-main{display:grid;grid-template-columns:minmax(0,1fr) 250px;gap:6px 26px;align-items:center}' +
    '.bt-tab{border-collapse:collapse;font:600 14px var(--mono)}.bt-tab td,.bt-tab th{padding:3px 7px;text-align:center;white-space:nowrap}' +
    '.bt-tab th{font:600 12px var(--font);color:var(--ink3)}.bt-tab .nm{text-align:right;font-weight:700;padding-right:10px}.bt-tab .c{font-size:12px;color:var(--seq);height:20px}' +
    '.bt-tab .r td{border-top:2px solid var(--ink2)}.bt-tab .res{display:inline-grid;place-items:center;width:32px;height:32px;border-radius:6px;font-size:16px;font-weight:700}' +
    '.bt-tab.w8 td,.bt-tab.w8 th{padding:3px}.bt-tab.w8 .num{padding:3px 5px}.bt-tab.w8 .bitbtn,.bt-tab.w8 .res{width:27px;font-size:15px}' +
    '.bt-tab .res.on{background:var(--data-bg);color:var(--data)}.bt-tab .res.off{background:var(--paper2);color:var(--ink3)}.bt-tab .bitbtn{width:32px;height:34px;font-size:16px;border-radius:7px}' +
    '.bt-say{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:12px 0 4px}.bt-say div{border:1px solid var(--line);border-left-width:4px;border-radius:8px;padding:7px 12px;font-size:14px;line-height:1.6}' +
    '.bt-say .ok{border-left-color:var(--mem)}.bt-say .no{border-left-color:var(--hot)}.bt-say b{display:block;font-size:12.5px;color:var(--ink2)}.bt-wheel text{font-family:var(--mono);dominant-baseline:central}' +
    '@media (max-width:760px){.bt-main,.bt-say{grid-template-columns:minmax(0,1fr)}}' }));
  function seg(list, get, set, label) {
    var s = h('span', { class: 'seg', role: 'group', 'aria-label': label });
    list.forEach(function (o) { s.appendChild(h('button', { type: 'button', 'data-v': o[0], text: o[1], style: 'font-family:var(--font)', onclick: function () { set(o[0]); note = ''; paint(); } })); });
    s.paint = function () { LAB.$$('button', s).forEach(function (b) { var on = b.getAttribute('data-v') === String(get()); b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); }); };
    return s;
  }
  var ws = seg([[4, '4 位'], [8, '8 位']], function () { return w; }, function (v) { w = v; A &= M.mask(w); X &= M.mask(w); }, '位宽');
  var os = seg([['add', 'A + B'], ['sub', 'A − B']], function () { return op; }, function (v) { op = v; }, '加还是减');
  var left = h('div', { style: 'overflow-x:auto' }), wheel = h('div', { class: 'bt-wheel' }), say = h('div', { class: 'bt-say', 'aria-live': 'polite' }), msg = h('div', { class: 'wnote', 'aria-live': 'polite' });
  el.appendChild(h('div', { class: 'wrow' }, [ws, os, h('span', { class: 'hint', text: '点 A、B 的任意一位翻转它' })]));
  el.appendChild(h('div', { class: 'bt-main' }, [left, wheel]));
  el.appendChild(say);
  var bar = h('div', { class: 'wrow', style: 'gap:8px;margin-top:12px' }, [h('span', { style: 'font:600 13.5px var(--font);color:var(--ink2)', text: '只对 A 做：' })]);
  [['inc', '+ 1'], ['dec', '− 1'], ['not', '~ 取反'], ['neg', '取负'], ['shl', '<< 1'], ['srl', '>> 1'], ['sra', '>>> 1']].forEach(function (o) {
    bar.appendChild(h('button', { type: 'button', class: 'b', text: o[1], 'data-u': o[0], onclick: function () { var r = M.unary(w, o[0], A); A = r.r; note = r.say; paint(); } }));
  });
  el.appendChild(bar);
  el.appendChild(msg);

  function m(v) { return String(v).replace('-', '−'); }
  function grid(r) {
    var t = h('table', { class: 'bt-tab w' + w }), k, tr;
    tr = h('tr', null, [h('th')]);
    for (k = w - 1; k >= 0; k--) tr.appendChild(h('th', { text: k === w - 1 ? '±' + (1 << k) : String(1 << k) }));
    ['十六进制', '无符号', '有符号'].forEach(function (s) { tr.appendChild(h('th', { class: 'num', text: s })); });
    t.appendChild(tr);
    tr = h('tr', { class: 'c' }, [h('td', { class: 'nm', style: 'font:600 12px var(--font)', text: '进位' })]);
    for (k = w - 1; k >= 0; k--) tr.appendChild(h('td', { text: r.carry[k] ? '1' : '' }));
    tr.appendChild(h('td', { colspan: 3 })); t.appendChild(tr);
    function row(name, v, edit, cls) {
      var q = h('tr', cls ? { class: cls } : null, [h('td', { class: 'nm', text: name })]);
      for (var i = w - 1; i >= 0; i--) (function (i) {
        var on = v >> i & 1;
        q.appendChild(h('td', null, [edit ? h('button', { type: 'button', class: 'bitbtn' + (i === w - 1 ? ' sign' : '') + (on ? ' on' : ''), text: String(on), 'aria-label': name + ' 的第 ' + i + ' 位', onclick: function () { edit(1 << i); note = ''; paint(); } })
          : h('span', { class: 'res ' + (on ? 'on' : 'off'), text: String(on) })]));
      })(i);
      [M.hex(w, v), String(v), m(M.signed(w, v))].forEach(function (s) { q.appendChild(h('td', { class: 'num', text: s })); });
      return q;
    }
    t.appendChild(row('A', A, function (b) { A ^= b; }));
    t.appendChild(row('B', X, function (b) { X ^= b; }));
    if (op === 'sub') t.appendChild(row('~B', r.b2, null));
    t.appendChild(row(op === 'add' ? 'A + B' : 'A + ~B + 1', r.r, null, 'r'));
    left.innerHTML = ''; left.appendChild(t);
  }
  /* 数轮：正上方是 0，顺时针变大。外圈无符号，内圈有符号；弧线是从 A 走到结果的路 */
  function drawWheel(r) {
    var n = 1 << w, R = 84, cx = 125, cy = 125, o = '', k, step = w === 4 ? 1 : 16;
    function at(v, rad) { var t = v / n * 2 * Math.PI; return [cx + rad * Math.sin(t), cy - rad * Math.cos(t)]; }
    function P(p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }
    var half = at(n / 2 - .5, R + 9), top = at(-.5, R + 9);
    o += '<path d="M' + cx + ',' + cy + ' L' + P(half) + ' A' + (R + 9) + ',' + (R + 9) + ' 0 0 1 ' + P(top) + ' Z" fill="var(--seq-bg)" opacity=".55"/>';
    o += '<circle cx="' + cx + '" cy="' + cy + '" r="' + R + '" fill="none" stroke="var(--line)" stroke-width="2"/>';
    for (k = 0; k < n; k += step) {
      var p = at(k, R), q = at(k, R + 20), s = at(k, R - 17), hit = k === A ? 'a' : k === r.r ? 'r' : '';
      o += '<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="2.6" fill="var(--ink3)"/>';
      o += '<text x="' + q[0].toFixed(1) + '" y="' + q[1].toFixed(1) + '" text-anchor="middle" font-size="' + (w === 4 ? 12 : 11) + '" font-weight="650" fill="' + (hit ? 'var(--ink)' : 'var(--ink2)') + '">' + k + '</text>';
      if (w === 4 || k % 32 === 0) o += '<text x="' + s[0].toFixed(1) + '" y="' + s[1].toFixed(1) + '" text-anchor="middle" font-size="10.5" fill="' + (k >= n / 2 ? 'var(--seq)' : 'var(--ink3)') + '">' + m(M.signed(w, k)) + '</text>';
    }
    if (X) {
      var turn = op === 'add' ? X : -X, big = Math.abs(turn) > n / 2 ? 1 : 0, ra = R - 34, e = at(A + turn, ra), b0 = at(A, ra);
      o += '<path d="M' + P(b0) + ' A' + ra + ',' + ra + ' 0 ' + big + ' ' + (turn > 0 ? 1 : 0) + ' ' + P(e) + '" fill="none" stroke="var(--accent)" stroke-width="3" stroke-linecap="round"/>';
      var dir = turn > 0 ? 1 : -1, tip = at(A + turn - dir * n * .028, ra), nx = (e[0] - cx) / ra, ny = (e[1] - cy) / ra;
      o += '<path d="M' + P([tip[0] + nx * 6, tip[1] + ny * 6]) + ' L' + P(e) + ' L' + P([tip[0] - nx * 6, tip[1] - ny * 6]) + '" fill="none" stroke="var(--accent)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>';
    }
    (r.r === A ? [[A, 'var(--data)', 'A=']] : [[A, 'var(--comb)', 'A'], [r.r, r.ovf ? 'var(--hot)' : 'var(--data)', '=']]).forEach(function (d) {      // 结果就是 A 时只画一个点
      var step = (r.r - A + n) % n > n / 2 ? -1 : 1, gap = (step * (r.r - A) + n) % n / n * 2 * Math.PI * R;      // 顺着圆周，A 和结果隔多少像素
      var push = d[2] !== 'A=' && gap < 17 ? (17 - gap) / 2 / R / 2 / Math.PI * n : 0, c = at(d[0] + (d[2] === 'A' ? -step : step) * push, R);      // 挨得太近，往两边各让一点
      o += '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + (d[2].length > 1 ? 9 : 7.5) + '" fill="' + d[1] + '"/><text x="' + c[0].toFixed(1) + '" y="' + c[1].toFixed(1) + '" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--paper)">' + d[2] + '</text>'; });
    wheel.innerHTML = '<svg viewBox="0 0 250 250" width="250" height="250" style="max-width:100%;height:auto;display:block;margin:0 auto" role="img" aria-label="数轮：外圈是无符号读法，内圈是有符号读法">' + o + '</svg>';
  }
  function paint() {
    ws.paint(); os.paint();
    var r = M.calc(w, op, A, X), sy = op === 'add' ? ' + ' : ' − ', sa = M.signed(w, A), sb = M.signed(w, X), pb = sb < 0 ? '（' + m(sb) + '）' : m(sb);
    grid(r); drawWheel(r);
    say.innerHTML = '';
    say.appendChild(h('div', { class: r.wrap ? 'no' : 'ok' }, [h('b', { text: '当无符号数读' }), A + sy + X + ' = ' + m(r.uTrue) + (r.wrap ? '，' + (op === 'add' ? w + ' 位装不下，剩下 ' + r.r + '。最高位进出去一个 1。' : '不够减，绕回来是 ' + r.r + '。最高位没有进位。') : '，装得下。' + (op === 'sub' ? '最高位有进位，就是够减。' : ''))]));
    say.appendChild(h('div', { class: r.ovf ? 'no' : 'ok' }, [h('b', { text: '当有符号数读' }), m(sa) + sy + pb + ' = ' + m(r.sTrue) + (r.ovf ? '，超出了 ' + m(-(1 << w - 1)) + ' – ' + ((1 << w - 1) - 1) + '，变成 ' + m(M.signed(w, r.r)) + '。这叫溢出。' : '，装得下，没有溢出。')]));
    msg.textContent = note || '同一次加法，同样的门，结果的每一位都一样；对不对，要看你按哪种读法。';
  }
  paint();
};

window.LAB_WIDGETS.bits.model = (function () {
  function mask(w) { return Math.pow(2, w) - 1; }
  function signed(w, v) { return v >= Math.pow(2, w - 1) ? v - Math.pow(2, w) : v; }
  function hex(w, v) { return (v + Math.pow(2, w)).toString(16).slice(1).toUpperCase(); }
  function mi(v) { return String(v).replace('-', '−'); }
  return {
    mask: mask, signed: signed, hex: hex,
    /* 加、减都用同一个加法器一位一位地算：减法是加上 ~B 再加 1。carry[k] 是进到第 k 位的进位 */
    calc: function (w, op, a, b) {
      var b2 = op === 'sub' ? ~b & mask(w) : b, c = op === 'sub' ? 1 : 0, r = 0, carry = [], k;
      for (k = 0; k < w; k++) { carry.push(c); var s = (a >> k & 1) + (b2 >> k & 1) + c; r |= (s & 1) << k; c = s >> 1; }
      var u = op === 'sub' ? a - b : a + b, t = op === 'sub' ? signed(w, a) - signed(w, b) : signed(w, a) + signed(w, b);
      return { r: r, b2: b2, carry: carry, cout: c, ovf: c !== carry[w - 1], wrap: op === 'sub' ? !c : !!c, uTrue: u, sTrue: t };
    },
    unary: function (w, op, v) {
      var m = mask(w), top = Math.pow(2, w - 1), r, say, s = signed(w, v);
      if (op === 'inc') { r = v + 1 & m; say = v === m ? '加 1：无符号读是 ' + m + ' + 1 绕回 0；有符号读是 −1 + 1 = 0，很正常。' : v === top - 1 ? '加 1：有符号读溢出了，' + (top - 1) + ' + 1 变成 ' + mi(-top) + '；无符号读是 ' + v + ' + 1 = ' + r + '，很正常。' : '加 1。'; }
      else if (op === 'dec') { r = v + m & m; say = v === 0 ? '减 1：无符号读是 0 − 1 绕到 ' + m + '；有符号读是 0 − 1 = −1，很正常。' : v === top ? '减 1：有符号读溢出了，' + mi(-top) + ' − 1 变成 ' + (top - 1) + '；无符号读是 ' + v + ' − 1 = ' + r + '，很正常。' : '减 1。'; }
      else if (op === 'not') { r = ~v & m; say = '每一位都翻过来。有符号读，~A 就是 −A − 1：' + mi(s) + ' 变成 ' + mi(signed(w, r)) + '。'; }
      else if (op === 'neg') { r = -v & m; say = v === top ? '取负：' + mi(-top) + ' 的相反数是 ' + top + '，' + w + ' 位有符号数装不下，结果还是它自己。这是唯一的例外。' : '取负就是取反再加 1：' + mi(s) + ' 变成 ' + mi(signed(w, r)) + '。'; }
      else if (op === 'shl') { r = v << 1 & m; var uOk = !(v & top), sOk = !!(v & top) === !!(v << 1 & top); say = '左移一位，右边补 0' + (uOk && sOk ? '，相当于乘 2。'
        : uOk ? '。无符号读是乘 2：' + v + ' 变成 ' + r + '；有符号读溢出了，' + mi(s) + ' 变成了 ' + mi(signed(w, r)) + '。'
        : sOk ? '。有符号读是乘 2：' + mi(s) + ' 变成 ' + mi(signed(w, r)) + '；无符号读，最高位的 1 被移出去丢了，' + v + ' 变成了 ' + r + '。'
        : '，最高位的 1 被移出去丢了，两种读法都不再是乘 2。'); }
      else if (op === 'srl') { r = v >> 1; say = '右移一位，左边补 0。无符号读是除以 2：' + v + ' 变成 ' + r + (s < 0 ? '；有符号读就错了，' + mi(s) + ' 变成了 ' + mi(signed(w, r)) + '。' : '。'); }
      else { r = v >> 1 | v & top; say = '算术右移，左边补符号位。有符号读是除以 2、往小的方向取整：' + mi(s) + ' 变成 ' + mi(signed(w, r)) + '。'; }
      return { r: r, say: say };
    }
  };
})();
