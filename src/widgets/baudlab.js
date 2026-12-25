/* 算波特率误差：时钟、波特率、对方的误差 → 分频取几、差多少、每一位的采样点落在哪里。
   算式和 labs/fsm/baud.py 是同一套：每位周期 = 时钟 / 波特率，取整；误差 = 实际速率 / 约定速率 − 1；
   接收方在第 i 位的正中间（i + 0.5）采样，那时发送方走到了第 (i + 0.5) × 约定位长 / 实际位长 位。 */
LAB.baud = function (clk, baud, other) {
  var exact = clk / baud, cpb = Math.floor(exact + 0.5), out = { exact: exact, cpb: cpb };
  if (cpb < 2) return out;
  out.error = exact / cpb - 1;                                  // 发送方：正数是偏快
  out.at = [];
  for (var i = 0; i < 10; i++) out.at.push((i + 0.5) * exact / cpb / (1 + (other || 0)));   // other：接收方的时钟快多少，它就早看多少
  out.shift = out.at[9] - 9.5;
  return out;
};
window.LAB_WIDGETS.baudlab = function (el, args) {
  'use strict';
  var h = LAB.h, clk = h('input', { type: 'number', value: args.clk || '1', min: '0.1', step: 'any', style: 'width:110px', 'aria-label': '时钟频率 MHz' });
  var baud = h('select', { 'aria-label': '波特率' }, ['9600', '115200', '230400', '460800', '921600', '1000000', '3000000'].map(function (b) {
    return h('option', { value: b, text: b, selected: b === (args.baud || '115200') ? '' : null });
  }));
  var other = h('input', { type: 'range', min: '-5', max: '5', step: '0.1', value: '0', style: 'width:150px', 'aria-label': '接收方时钟的误差' }), otxt = h('b');
  var quick = [1, 12, 25, 27, 50, 100].map(function (m) { return h('button', { type: 'button', text: String(m), onclick: function () { clk.value = m; paint(); } }); });
  var read = h('div', { class: 'readouts' }), pic = h('div', { style: 'overflow-x:auto' }), say = h('div', { class: 'wnote', 'aria-live': 'polite' });
  function box(name, val) { return h('div', { class: 'readout' }, [h('small', { text: name }), h('b', { text: val })]); }
  function fix(x, n) { return (x >= 0 ? '+' : '−') + Math.abs(x).toFixed(n); }
  function paint() {
    var f = parseFloat(clk.value) * 1e6, b = parseFloat(baud.value), e = parseFloat(other.value) / 100;
    otxt.textContent = fix(e * 100, 1) + ' %';
    read.innerHTML = ''; pic.innerHTML = '';
    if (!(f > 0)) { say.textContent = '填一个时钟频率。'; return; }
    var r = LAB.baud(f, b, e);
    read.appendChild(box('每一位占多少个周期', r.exact.toFixed(2)));
    read.appendChild(box('CLKS_PER_BIT 取', String(r.cpb)));
    if (!r.at) { say.textContent = '一位还不到两个时钟周期，这个时钟太慢，发不了这么快的串口。'; return; }
    read.appendChild(box('发送方的误差', fix(r.error * 100, 2) + ' %'));
    read.appendChild(box('停止位处的偏移', fix(r.shift, 2) + ' 位'));
    // 图：下面一排是线上真正的各位（发送方的步子），上面的竖线是接收方看的时刻
    var W = 860, x0 = 14, u = 78, names = ['起始', 'b0', 'b1', 'b2', 'b3', 'b4', 'b5', 'b6', 'b7', '停止', '空闲'], k, kids = [], wrong = 0;
    for (k = 0; k < names.length; k++) {
      kids.push(h('rect', { x: x0 + k * u, y: 58, width: u - 1, height: 30, rx: 4, class: k === 0 || k === 9 ? 'f-seq' : k === 10 ? 'f-io' : 'f-data', 'stroke-width': 1.1 }));
      kids.push(h('text', { x: x0 + (k + .5) * u, y: 77, 'text-anchor': 'middle', 'font-size': 12, class: 'f-ink m', text: names[k] }));
    }
    r.at.forEach(function (p, i) {
      var ok = Math.floor(p) === i, x = x0 + p * u;
      if (!ok) wrong++;
      if (x > W - 6) x = W - 6;
      kids.push(h('path', { d: 'M' + x.toFixed(1) + ',26 V54', class: 'f-wire ' + (ok ? 's-mem' : 's-hot'), 'stroke-width': 2, 'marker-end': 'url(#ah-' + (ok ? 'mem' : 'hot') + ')' }));
      kids.push(h('text', { x: x, y: 16, 'text-anchor': 'middle', 'font-size': 11.5, class: (ok ? 't-mem' : 't-hot') + ' m', text: names[i] }));
    });
    pic.appendChild(h('svg', { viewBox: '0 0 ' + (x0 * 2 + 11 * u) + ' 96', width: x0 * 2 + 11 * u, height: 96, role: 'img', style: 'max-width:100%;height:auto', 'aria-label': '每一位的采样点落在哪里' }, kids));
    var a = Math.abs(r.shift);
    say.textContent = wrong ? '有 ' + wrong + ' 个采样点落到了隔壁那一位：这样收不对。'
      : a < 0.2 ? '采样点都在各位的中间附近，放心用。'
        : a < 0.4 ? '还在自己的那一位里，但余量已经用掉不少：对方的误差再大一点就会出错。'
          : '最后的采样点快要碰到边界了，理想情况下勉强能收，实际用起来会时好时坏。';
  }
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['时钟', clk, 'MHz']), h('span', { class: 'seg' }, quick), h('label', {}, ['波特率', baud]), h('label', {}, ['接收方的时钟偏快', other, otxt])]));
  el.appendChild(read); el.appendChild(pic); el.appendChild(say);
  [clk, baud, other].forEach(function (x) { x.addEventListener('input', paint); });
  paint();
};
