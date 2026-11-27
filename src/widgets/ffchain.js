/* 三级移位寄存器：每点一次“时钟上升沿”，按 <= 或 = 的规则更新，并把这一拍的过程写出来。 */
window.SVLAB_WIDGETS.ffchain = function (el) {
  var h = window.SVLAB_H, M = window.SVLAB_WIDGETS.ffchain.model;
  var d = 1, q = [0, 0, 0], mode = 'nb', log = '先把 d 设成想要的值，再点“时钟上升沿”。';
  var seg = h('span', { class: 'seg' });
  [['nb', 'q1 <= d;  q2 <= q1;  q3 <= q2;'], ['b', 'q1 = d;  q2 = q1;  q3 = q2;']].forEach(function (m) {
    seg.appendChild(h('button', { type: 'button', text: m[1], 'data-m': m[0], onclick: function () { mode = m[0]; q = [0, 0, 0]; log = '已切换写法，寄存器清零。'; paint(); } }));
  });
  var dBtn = h('button', { type: 'button', class: 'bitbtn', onclick: function () { d ^= 1; paint(); } });
  var cells = [h('span', { class: 'vchip' }), h('span', { class: 'vchip' }), h('span', { class: 'vchip' })];
  function arrow() { return h('span', { text: '→', style: 'color:var(--ink3);font-size:18px' }); }
  var row = h('div', { class: 'wrow', style: 'gap:12px;margin:14px 0' }, [
    h('div', { class: 'bitcell' }, [h('small', { text: 'd（点击翻转）' }), dBtn]), arrow(),
    h('div', { class: 'bitcell' }, [h('small', { text: 'q1' }), cells[0]]), arrow(),
    h('div', { class: 'bitcell' }, [h('small', { text: 'q2' }), cells[1]]), arrow(),
    h('div', { class: 'bitcell' }, [h('small', { text: 'q3' }), cells[2]])
  ]);
  var note = h('div', { class: 'wnote' });
  el.appendChild(h('div', { class: 'wrow' }, [seg]));
  el.appendChild(row);
  el.appendChild(h('div', { class: 'wrow' }, [
    h('button', { type: 'button', class: 'b primary', text: '时钟上升沿 ↑', onclick: function () { var r = M.edge(mode, d, q); q = r.q; log = r.log; paint(); } }),
    h('button', { type: 'button', class: 'b', text: '清零', onclick: function () { q = [0, 0, 0]; log = '寄存器清零。'; paint(); } })
  ]));
  el.appendChild(note);
  function paint() {
    Array.prototype.forEach.call(seg.children, function (b) { b.className = b.getAttribute('data-m') === mode ? 'on' : ''; });
    dBtn.textContent = d; dBtn.classList.toggle('on', !!d);
    cells.forEach(function (c, i) { c.textContent = q[i]; c.className = 'vchip v' + q[i]; });
    note.textContent = log;
  }
  paint();
};
window.SVLAB_WIDGETS.ffchain.model = {
  edge: function (mode, d, q) {
    if (mode === 'nb') {
      // 非阻塞：右边全部按沿之前的旧值算好，再一起写入
      return { q: [d, q[0], q[1]], log: '<=：三个右边都读沿之前的旧值（d=' + d + '，q1=' + q[0] + '，q2=' + q[1] + '），然后一起写入。数据往后挪了一级。' };
    }
    // 阻塞：一句一句执行，后一句读到的是前一句刚写的新值
    return { q: [d, d, d], log: '=：q1 先变成 ' + d + '，q2 读到的已经是新的 q1，q3 读到的是新的 q2。三个寄存器在同一拍都得到 d。' };
  }
};
