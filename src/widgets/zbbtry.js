/* 填两个数，看 Zbb 的 18 条指令各得到什么。运算在这里另写了一遍，tools/tests/test_models.py 拿它和裁判的语义（cpu/zbb/judge/ref.py）逐条比过。 */
(function () {
  function bits(x, from, step) { var n = 0; for (var i = 0; i < 32 && !(x >>> (from + step * i) & 1); i++) n++; return n; }
  function ones(x) { var n = 0; for (; x; x = (x & (x - 1)) >>> 0) n++; return n; }
  function ror(x, n) { n &= 31; return n ? (x >>> n | x << (32 - n)) >>> 0 : x; }
  function bytes(x, f) { var r = 0; for (var k = 0; k < 4; k++) r |= f(x >>> 8 * k & 255, k); return r >>> 0; }
  // 名字、读几个源、算法、说明。a、b 都是 0 – 2^32-1 的无符号数
  var OPS = [
    ['andn', 2, function (a, b) { return a & ~b; }, 'a 里去掉 b 有的位'],
    ['orn', 2, function (a, b) { return a | ~b; }, 'a 或上取反的 b'],
    ['xnor', 2, function (a, b) { return ~(a ^ b); }, '相同的位得 1'],
    ['min', 2, function (a, b) { return (a | 0) < (b | 0) ? a : b; }, '小的那个，有符号'],
    ['minu', 2, function (a, b) { return a < b ? a : b; }, '小的那个，无符号'],
    ['max', 2, function (a, b) { return (a | 0) < (b | 0) ? b : a; }, '大的那个，有符号'],
    ['maxu', 2, function (a, b) { return a < b ? b : a; }, '大的那个，无符号'],
    ['rol', 2, function (a, b) { return ror(a, 32 - (b & 31)); }, '左转 b 的低 5 位'],
    ['ror', 2, function (a, b) { return ror(a, b & 31); }, '右转 b 的低 5 位'],
    ['rori', 3, function (a, b) { return ror(a, b & 31); }, '移位量写在指令里'],
    ['clz', 1, function (a) { return a ? bits(a, 31, -1) : 32; }, '高位一头有几个 0'],
    ['ctz', 1, function (a) { return a ? bits(a, 0, 1) : 32; }, '低位一头有几个 0'],
    ['cpop', 1, ones, '有几个 1'],
    ['sext.b', 1, function (a) { return a << 24 >> 24; }, '低 8 位，补符号'],
    ['sext.h', 1, function (a) { return a << 16 >> 16; }, '低 16 位，补符号'],
    ['zext.h', 1, function (a) { return a & 0xFFFF; }, '低 16 位，补 0'],
    ['orc.b', 1, function (a) { return bytes(a, function (v, k) { return v ? 255 << 8 * k : 0; }); }, '不是 0 的字节变 FF'],
    ['rev8', 1, function (a) { return bytes(a, function (v, k) { return v << 8 * (3 - k); }); }, '四个字节倒过来']
  ];
  function hex(v) { return '0x' + ('0000000' + (v >>> 0).toString(16).toUpperCase()).slice(-8); }
  function parse(s) {                                   // 0x… 十六进制，其余十进制，可以带负号；不合法返回 null
    s = s.trim().replace(/−/g, '-').replace(/_/g, '');
    if (!/^(-?\d+|0x[0-9a-f]{1,8})$/i.test(s)) return null;
    var v = Number(s);
    return v >= -2147483648 && v <= 4294967295 ? v >>> 0 : null;
  }

  window.LAB_WIDGETS.zbbtry = function (el, args) {
    var h = LAB.h, a = parse(args.a || '0x00F0005C'), b = parse(args.b || '-123');
    el.appendChild(h('style', { text:
      '.zt-in{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center}.zt-in label{font:700 13.5px var(--mono)}.zt-in input{width:9.6em;margin-left:7px;padding:5px 9px;font:600 14px var(--mono);border:1px solid var(--line);border-radius:7px;background:var(--paper);color:var(--ink)}' +
      '.zt-in input.bad{border-color:var(--hot)}.zt-bits{margin:10px 0 4px;font:600 13px var(--mono);color:var(--ink2);overflow-x:auto;white-space:nowrap}.zt-bits b{color:var(--accent)}.zt-bits i{font-style:normal;color:var(--ink3)}' +
      '.zt{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 26px}.zt table{width:100%;border-collapse:collapse;font-size:13.6px}.zt td{padding:4.5px 6px;border-top:1px solid var(--line2);white-space:nowrap}.zt tr:first-child td{border-top:0}' +
      '.zt td:first-child{font:700 13.4px var(--mono)}.zt td:nth-child(2){font:600 13.4px var(--mono)}.zt td:nth-child(2) small{color:var(--ink3);font-size:12px;margin-left:7px}.zt td:last-child{color:var(--ink3);font-size:12.8px;text-align:right}@media(max-width:760px){.zt{grid-template-columns:1fr}}' }));
    function field(name, value, set) {
      var i = h('input', { type: 'text', value: value, spellcheck: 'false', 'aria-label': name + ' 的值，十进制或者 0x 开头的十六进制' });
      i.addEventListener('input', function () { var v = parse(i.value); i.classList.toggle('bad', v === null); if (v !== null) { set(v); show(); } });
      return [h('label', {}, [document.createTextNode(name), i]), i];
    }
    var fa = field('rs1', args.a || '0x00F0005C', function (v) { a = v; }), fb = field('rs2', args.b || '-123', function (v) { b = v; });
    var row = h('div', { class: 'zt-in' }, [fa[0], fb[0]]);
    [['全 0', '0', '1'], ['全 1', '0xFFFFFFFF', '4'], ['边角', '0x80000000', '0x7FFFFFFF']].forEach(function (p) {
      row.appendChild(h('button', { type: 'button', class: 'b', text: p[0], onclick: function () {
        fa[1].value = p[1]; fb[1].value = p[2]; a = parse(p[1]); b = parse(p[2]); fa[1].classList.remove('bad'); fb[1].classList.remove('bad'); show(); } }));
    });
    var line = h('div', { class: 'zt-bits', 'aria-label': 'rs1 的二进制' }), box = h('div', { class: 'zt', 'aria-live': 'polite' });
    el.appendChild(row); el.appendChild(line); el.appendChild(box);

    function show() {
      line.textContent = '';
      line.appendChild(document.createTextNode('rs1 = '));
      for (var i = 31; i >= 0; i--) {
        line.appendChild(h(a >>> i & 1 ? 'b' : 'i', { text: String(a >>> i & 1) }));
        if (i && i % 8 === 0) line.appendChild(document.createTextNode('  '));
      }
      box.textContent = '';
      [OPS.slice(0, 9), OPS.slice(9)].forEach(function (part) {
        var t = h('table');
        part.forEach(function (o) {
          var v = o[2](a, b) >>> 0, small = v | 0, cell = h('td', { text: hex(v) });
          if (small > -100000 && small < 100000) cell.appendChild(h('small', { text: '= ' + String(small).replace('-', '−') }));
          t.appendChild(h('tr', {}, [h('td', { text: o[0] + (o[1] === 3 ? ' ' + (b & 31) : '') }), cell, h('td', { text: o[3] })]));
        });
        box.appendChild(t);
      });
    }
    show();
  };
  window.LAB_WIDGETS.zbbtry.ops = OPS;                  // 给测试用
})();
