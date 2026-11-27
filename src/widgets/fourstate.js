/* 四态运算器：a、b、s 各取 0/1/x/z，查 Icarus Verilog 穷举出来的结果表。 */
window.SVLAB_WIDGETS.fourstate = function (el) {
  var h = window.SVLAB_H;
  var data = JSON.parse(document.getElementById('data-table4').textContent);
  var st = { a: '1', b: 'x', s: '0' };
  var rows = [
    ['a & b', 0, '与：只要有一个 0，结果就是 0；否则只要有一个不确定，结果就是 x'],
    ['a | b', 1, '或：只要有一个 1，结果就是 1；否则只要有一个不确定，结果就是 x'],
    ['a ^ b', 2, '异或：任何一边不确定，结果都不确定'],
    ['~a', 3, '取反：x 和 z 取反都是 x'],
    ['a == b', 4, '相等：两边都确定才能比；否则答案是 x（“不知道”）'],
    ['a === b', 5, '全等：把 x、z 当成普通的值逐位对比，结果永远是 0 或 1'],
    ['s ? a : b', 6, '选择：s 不确定时，两路相同就取那个值，不同就是 x']
  ];
  var cells = [];
  function seg(key) {
    var box = h('span', { class: 'seg' });
    ['0', '1', 'x', 'z'].forEach(function (v) {
      box.appendChild(h('button', { type: 'button', text: v, 'data-v': v, onclick: function () { st[key] = v; paint(); } }));
    });
    box.setAttribute('data-key', key);
    return box;
  }
  var segs = ['a', 'b', 's'].map(seg);
  el.appendChild(h('div', { class: 'wrow' }, [
    h('label', {}, ['a', segs[0]]), h('label', {}, ['b', segs[1]]), h('label', {}, ['s', segs[2]])
  ]));
  var table = h('table', { class: 'wtable' });
  rows.forEach(function (r) {
    var chip = h('span', { class: 'vchip' });
    cells.push(chip);
    table.appendChild(h('tr', {}, [h('td', {}, [h('code', { text: r[0] })]), h('td', {}, [chip]), h('td', { text: r[2] })]));
  });
  el.appendChild(table);
  el.appendChild(h('div', { class: 'hint', text: '结果取自 Icarus Verilog 对 64 种输入组合的穷举仿真（labs/c02_bits/tb_table4.sv）。' }));
  function paint() {
    segs.forEach(function (box) {
      var key = box.getAttribute('data-key');
      Array.prototype.forEach.call(box.children, function (b) { b.className = b.getAttribute('data-v') === st[key] ? 'on' : ''; });
    });
    var out = data[st.a + st.b + st.s];
    rows.forEach(function (r, i) { cells[i].textContent = out[r[1]]; cells[i].className = 'vchip v' + out[r[1]]; });
  }
  paint();
};
