/* 把优先编码器的 for 循环摊开：每一圈是一段电路，8 段首尾相接。
   点 req 的某一位，看每一段输出什么；还可以把循环反过来写，看结果怎样变。 */
window.LAB_WIDGETS.unroll = function (el) {
  var h = LAB.h, run = window.LAB_WIDGETS.unroll.model, req = 0x2C, up = true;
  var bar = h('div', { class: 'wrow' }), seg = h('div', { class: 'seg' });
  var bUp = h('button', { type: 'button', text: 'for i = 0 … 7', onclick: function () { up = true; paint(); } });
  var bDn = h('button', { type: 'button', text: 'for i = 7 … 0', onclick: function () { up = false; paint(); } });
  seg.appendChild(bUp); seg.appendChild(bDn);
  bar.appendChild(seg);
  [['只有第 0 位', 0x01], ['全 1', 0xFF], ['全 0', 0x00]].forEach(function (p) {
    bar.appendChild(h('button', { type: 'button', class: 'b', text: p[0], onclick: function () { req = p[1]; paint(); } }));
  });
  bar.appendChild(h('button', { type: 'button', class: 'b', text: '随机', onclick: function () { req = Math.floor(Math.random() * 256); paint(); } }));
  var bits = h('div', { class: 'bitrow', style: 'margin:10px 0 6px' }), btn = [];
  for (var b = 7; b >= 0; b--) (function (i) {
    btn[i] = h('button', { type: 'button', class: 'bitbtn', 'aria-label': 'req 第 ' + i + ' 位', onclick: function () { req ^= 1 << i; paint(); } });
    bits.appendChild(h('div', { class: 'bitcell' }, [h('small', { text: 'req[' + i + ']' }), btn[i]]));
  })(b);
  var chain = h('div', { style: 'display:grid;grid-template-columns:repeat(9,minmax(0,1fr));gap:0;margin:14px 0 4px;align-items:stretch' });
  var note = h('div', { class: 'wnote' });
  el.appendChild(bar); el.appendChild(bits); el.appendChild(chain); el.appendChild(note);
  function cell(top, mid, low, role, arrow) {
    var css = 'border:1.4px solid var(--' + role + ');background:var(--' + role + '-bg);border-radius:8px;padding:6px 2px;margin-right:' + (arrow ? '14px' : '0') + ';text-align:center;position:relative';
    var c = h('div', { style: css }, [
      h('div', { style: 'font:600 11.5px var(--mono);color:var(--ink2)', text: top }),
      h('div', { style: 'font:700 12.5px var(--font);color:var(--' + role + ');margin:3px 0', text: mid }),
      h('div', { style: 'font:700 15px var(--mono);color:var(--ink)', text: low })]);
    if (arrow) c.appendChild(h('span', { style: 'position:absolute;right:-13px;top:50%;transform:translateY(-50%);color:var(--ink3);font:700 13px var(--font)', text: '→' }));
    return c;
  }
  function paint() {
    var r = run(req, up);
    bUp.classList.toggle('on', up); bDn.classList.toggle('on', !up);
    btn.forEach(function (x, i) { var on = (req >> i) & 1; x.textContent = on; x.classList.toggle('on', !!on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    chain.innerHTML = '';
    chain.appendChild(cell('默认', 'idx = 0', '0', 'mem', true));
    r.steps.forEach(function (s, k) { chain.appendChild(cell('i = ' + s.i, s.take ? '改成 ' + s.i : '原样通过', String(s.out), s.take ? (k === r.last ? 'seq' : 'data') : 'io', k < 7)); });
    note.textContent = r.last < 0 ? '没有一位是 1，每一段都原样通过，出来的还是默认值 0，valid 是 0。'
      : '最后一个动手的是 i = ' + r.steps[r.last].i + ' 那一段（橙色），所以 idx = ' + r.idx + '：留下的是编号最' + (up ? '大' : '小') + '的那个 1。八段电路同时存在，信号从左穿到右，不花时钟周期。';
  }
  paint();
};
/* 模型单独放，方便用 node 测：返回每一段的动作和输出 */
window.LAB_WIDGETS.unroll.model = function (req, up) {
  var idx = 0, last = -1, steps = [];
  for (var k = 0; k < 8; k++) {
    var i = up ? k : 7 - k, take = !!((req >> i) & 1);
    if (take) { idx = i; last = k; }
    steps.push({ i: i, take: take, out: idx });
  }
  return { steps: steps, idx: idx, last: last, valid: last >= 0 };
};
