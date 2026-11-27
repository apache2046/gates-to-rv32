/* 8 位拨码器：同一串位，同时显示十六进制、无符号值、有符号值；再试试加一、取负和三种移位。 */
window.SVLAB_WIDGETS.bits = function (el) {
  var h = window.SVLAB_H;
  var M = window.SVLAB_WIDGETS.bits.model;
  var v = 0xF0, note = '点任意一位翻转它。最高位（橙色）在有符号读法里是符号位。';
  var btns = [];
  var row = h('div', { class: 'bitrow' });
  for (var i = 7; i >= 0; i--) {
    (function (bit) {
      var b = h('button', { type: 'button', class: 'bitbtn' + (bit === 7 ? ' sign' : ''), onclick: function () { v ^= (1 << bit); note = ''; paint(); } });
      btns.push([bit, b]);
      row.appendChild(h('div', { class: 'bitcell' }, [h('small', { text: 'bit ' + bit }), b, h('small', { text: bit === 7 ? '128 / −128' : String(1 << bit) })]));
    })(i);
  }
  el.appendChild(row);
  var outHex = h('b'), outU = h('b'), outS = h('b'), outBin = h('b');
  el.appendChild(h('div', { class: 'readouts' }, [
    h('div', { class: 'readout' }, [h('small', { text: '二进制  8\'b…' }), outBin]),
    h('div', { class: 'readout' }, [h('small', { text: '十六进制  8\'h…' }), outHex]),
    h('div', { class: 'readout' }, [h('small', { text: '当作无符号数' }), outU]),
    h('div', { class: 'readout' }, [h('small', { text: '当作有符号数（二补码）' }), outS])
  ]));
  var ops = [['+ 1', 'inc'], ['− 1', 'dec'], ['~ 按位取反', 'not'], ['取负  ~x + 1', 'neg'], ['<< 1', 'shl'], ['>> 1 逻辑右移', 'srl'], ['>>> 1 算术右移', 'sra']];
  var bar = h('div', { class: 'wrow' });
  ops.forEach(function (op) {
    bar.appendChild(h('button', { type: 'button', class: 'b', text: op[0], onclick: function () { var r = M[op[1]](v); v = r[0]; note = r[1]; paint(); } }));
  });
  el.appendChild(bar);
  var noteEl = h('div', { class: 'wnote' });
  el.appendChild(noteEl);
  function paint() {
    btns.forEach(function (p) { var on = (v >> p[0]) & 1; p[1].textContent = on; p[1].classList.toggle('on', !!on); });
    outBin.textContent = M.bin(v); outHex.textContent = M.hex(v); outU.textContent = v; outS.textContent = M.signed(v);
    noteEl.textContent = note;
  }
  paint();
};
/* 纯函数部分，单独放出来以便用 node 做对照测试（tools/tests/test_widgets.js）。每个运算返回 [新值, 说明]。 */
window.SVLAB_WIDGETS.bits.model = (function () {
  function signed(v) { return v >= 128 ? v - 256 : v; }
  function bin(v) { var s = (v + 256).toString(2).slice(1); return s.slice(0, 4) + '_' + s.slice(4); }
  function hex(v) { return (v + 256).toString(16).slice(1).toUpperCase(); }
  return {
    signed: signed, bin: bin, hex: hex,
    inc: function (v) {
      var r = (v + 1) & 255;
      var n = v === 255 ? '无符号：255 + 1 回到 0，进位被丢掉。有符号读法里这是 −1 + 1 = 0，完全正常。'
            : v === 127 ? '有符号溢出：127 + 1 变成了 −128。无符号读法里这是 127 + 1 = 128，完全正常。'
            : '加 1：' + signed(v) + ' → ' + signed(r) + '（无符号 ' + v + ' → ' + r + '）。';
      return [r, n];
    },
    dec: function (v) {
      var r = (v + 255) & 255;
      var n = v === 0 ? '无符号：0 − 1 借位后变成 255。有符号读法里这是 0 − 1 = −1，完全正常。'
            : v === 128 ? '有符号溢出：−128 − 1 变成了 127。无符号读法里这是 128 − 1 = 127，完全正常。'
            : '减 1：' + signed(v) + ' → ' + signed(r) + '（无符号 ' + v + ' → ' + r + '）。';
      return [r, n];
    },
    not: function (v) { var r = (~v) & 255; return [r, '每一位翻转。有符号读法下 ~x 等于 −x − 1：' + signed(v) + ' → ' + signed(r) + '。']; },
    neg: function (v) {
      var r = (-v) & 255;
      var n = v === 128 ? '−128 取负还是 −128：8 位有符号数表示不了 +128，这是唯一的例外。'
            : '取反再加 1 就是取负：' + signed(v) + ' → ' + signed(r) + '。';
      return [r, n];
    },
    shl: function (v) { var r = (v << 1) & 255; return [r, '左移一位：低位补 0，最高位 ' + ((v >> 7) & 1) + ' 被移出去丢掉。没有溢出时相当于乘以 2。']; },
    srl: function (v) { var r = v >> 1; return [r, '逻辑右移：高位补 0。无符号读法下是除以 2（' + v + ' → ' + r + '）；对负数，有符号读法会得到错的结果。']; },
    sra: function (v) { var r = (v >> 1) | (v & 128); return [r, '算术右移：高位补符号位。有符号读法下是除以 2 并向下取整（' + signed(v) + ' → ' + signed(r) + '）。']; }
  };
})();
