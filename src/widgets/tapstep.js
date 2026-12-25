/* TAP 状态机：每按一下就是 tck 的一个上升沿。状态转移和寄存器的动作照 soc/rtl/jtag_tap.sv、jtag_dtm.sv 写，
   和仿真里旁听用的那张表（soc/sim/jtag.cpp）逐格对照过，IDCODE、dtmcs、BYPASS 三趟扫描的结果也和 RTL 一样。 */
window.LAB_WIDGETS.tapstep = function (el) {
  var h = LAB.h, M = window.LAB_WIDGETS.tapstep.model;
  var chip = M.fresh(), auto = null, queue = [], tdi = 0, last = null, note = '';
  el.appendChild(h('style', { text:
    '.taps svg{display:block;max-width:100%;height:auto}.taps text{font:600 12.5px var(--mono);fill:var(--ink);text-anchor:middle;dominant-baseline:central}' +
    '.taps .d{font-size:11.5px;fill:var(--ink2)}.taps .e{fill:none;stroke:var(--ink3);stroke-width:1.5;opacity:.75}.taps .regs{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;font-size:13.5px;align-items:baseline}' +
    '.taps .regs b{font-family:var(--mono);overflow-wrap:anywhere;font-weight:650}.taps .regs span{color:var(--ink2);white-space:nowrap}' }));

  function button(text, title, fn) { return h('button', { type: 'button', class: 'b', text: text, title: title, onclick: fn }); }
  var box = h('input', { type: 'checkbox', onchange: function () { tdi = box.checked ? 1 : 0; draw(); } });
  el.appendChild(h('div', { class: 'wrow' }, [
    button('TMS = 0，走一步', '键盘 0', function () { stop(); step(0); }), button('TMS = 1，走一步', '键盘 1', function () { stop(); step(1); }),
    h('label', null, [box, ' TDI = 1']), button('重新上电', '哪个状态说不准', function () { stop(); chip = M.fresh(1 + Math.floor(Math.random() * 15)); last = null; note = '刚上电，在哪个状态说不准。'; draw(); })]));
  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'wnote', text: '自动走：' }),
    button('5 个 1', '回到 Test-Logic-Reset', function () { play([[1, 0], [1, 0], [1, 0], [1, 0], [1, 0]]); }),
    button('读 IDCODE', '复位以后直接扫描 32 位数据', function () { play(M.home().concat(M.scan(0, 32, 0))); }),
    button('选中 dtmcs，再读它', '先扫描指令寄存器', function () { play(M.home().concat(M.scan(1, 5, 0x10), M.scan(0, 32, 0))); })]));
  var stage = h('div', { class: 'taps', tabindex: 0, role: 'group', 'aria-label': 'TAP 状态图，按键盘 0 或 1 走一步',
    onkeydown: function (e) { if (e.key === '0' || e.key === '1') { e.preventDefault(); stop(); step(+e.key); } } });
  var say = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'color:var(--ink);min-height:3em' }), regs = h('div', { class: 'taps' });
  el.appendChild(stage); el.appendChild(say); el.appendChild(regs);

  function stop() { if (auto) clearInterval(auto); auto = null; queue = []; }
  function play(list) {
    stop(); queue = list;
    auto = setInterval(function () {
      if (!queue.length || !document.body.contains(el)) return stop();
      var q = queue.shift(); tdi = q[1]; box.checked = !!tdi; step(q[0]);
    }, queue.length > 12 ? 130 : 420);
  }
  function step(tms) { last = [chip.state, tms]; note = M.step(chip, tms, tdi); draw(); }

  var X = [16, 236, 464], Y = [26, 78, 132, 186, 240, 294, 348, 402], W = 150, H = 30;
  function pos(s) { return s === 0 ? [X[0], Y[0]] : s === 1 ? [X[0], Y[1]] : s < 9 ? [X[1], Y[s - 1]] : [X[2], Y[s - 8]]; }
  function edges() {
    var out = [];
    function add(a, m, d, lx, ly) { out.push([a, m, d, lx, ly]); }
    add(0, 1, 'M' + X[0] + ',34 h-10 v14 h10', X[0] - 4, 62); add(0, 0, 'M60,56 V78', 70, 67);
    add(1, 0, 'M' + X[0] + ',86 h-10 v14 h10', X[0] - 4, 114); add(1, 1, 'M166,93 H236', 200, 84);
    add(2, 1, 'M386,93 H464', 424, 84); add(9, 1, 'M539,78 V41 H166', 340, 32);
    [2, 9].forEach(function (b) {
      var x = pos(b)[0], c = x + 60, r = x + W, l = x;
      add(b, 0, 'M' + c + ',108 V132', c + 10, 120);
      add(b + 1, 0, 'M' + c + ',162 V186', c + 10, 174);
      add(b + 1, 1, 'M' + r + ',147 h14 V255 H' + r, r + 22, 166);
      add(b + 2, 0, 'M' + l + ',194 h-12 v14 h12', l - 18, 201);
      add(b + 2, 1, 'M' + c + ',216 V240', c + 10, 228);
      add(b + 3, 0, 'M' + c + ',270 V294', c + 10, 282);
      add(b + 3, 1, 'M' + r + ',263 h14 V409 H' + r, r + 22, 282);
      add(b + 4, 0, 'M' + l + ',302 h-12 v14 h12', l - 18, 309);
      add(b + 4, 1, 'M' + c + ',324 V348', c + 10, 336);
      add(b + 5, 0, 'M' + l + ',363 h-30 V206 H' + l, l - 38, 340);
      add(b + 5, 1, 'M' + c + ',378 V402', c + 10, 390);
    });
    add(8, 1, 'M270,432 V446 H210 V101 H236', 262, 455); add(8, 0, 'M236,424 H90 V108', 150, 415);
    add(15, 1, 'M498,432 V452 H204 V101 H236', 462, 462); add(15, 0, 'M584,432 V470 H60 V108', 150, 461);
    return out;
  }
  var E = edges();

  function draw() {
    var svg = h('svg', { viewBox: '-6 14 664 466', width: 788, height: 553, role: 'img', 'aria-label': 'TAP 的 16 个状态，现在在 ' + M.names[chip.state] });
    E.forEach(function (e) {
      var hot = last && last[0] === e[0] && last[1] === e[1], next = e[0] === chip.state;
      svg.appendChild(h('path', { class: 'e', d: e[2], style: hot ? 'stroke:var(--hot);stroke-width:3;opacity:1' : next ? 'stroke:var(--ctl);stroke-width:2.2;opacity:1' : '', 'marker-end': 'url(#ah-' + (hot ? 'hot' : next ? 'ctl' : 'ink') + ')' }));
    });
    E.forEach(function (e) { svg.appendChild(h('text', { class: 'd', x: e[3], y: e[4], text: e[1], style: e[0] === chip.state ? 'fill:var(--ctl);font-weight:800' : '' })); });
    M.names.forEach(function (n, s) {
      var p = pos(s), on = s === chip.state, role = on ? 'hot' : s < 2 ? 'io' : s < 9 ? 'data' : 'ctl';
      svg.appendChild(h('rect', { x: p[0], y: p[1], width: W, height: H, rx: 7, style: 'fill:var(--' + role + '-bg);stroke:var(--' + role + ');stroke-width:' + (on ? 3 : 1.4) }));
      svg.appendChild(h('text', { x: p[0] + W / 2, y: p[1] + H / 2 + .5, text: n }));
    });
    stage.textContent = ''; stage.appendChild(svg);
    say.textContent = note || '现在在 ' + M.names[chip.state] + '。按一下就是 tck 的一个上升沿，红线是刚走过的路，紫线是下一步能走的两条。';
    regs.textContent = '';
    var hex = M.hex(chip.out);
    regs.appendChild(h('div', { class: 'regs' }, [
      h('span', { text: '选中的是' }), h('b', { text: M.regName(chip.ir) + '（ir = ' + ('0' + chip.ir.toString(16)).slice(-2) + '）' }),
      h('span', { text: '移位寄存器' }), h('b', { text: (M.isIR(chip.state) ? chip.irsh : chip.dr).slice().reverse().join('') || '空的' }),
      h('span', { text: 'TDO 送出来的' }), h('b', { text: chip.out.length ? chip.out.length + ' 位：0x' + hex : '还没有' })]));
  }
  draw();
};

window.LAB_WIDGETS.tapstep.model = {
  names: ['Test-Logic-Reset', 'Run-Test/Idle', 'Select-DR-Scan', 'Capture-DR', 'Shift-DR', 'Exit1-DR', 'Pause-DR', 'Exit2-DR', 'Update-DR',
    'Select-IR-Scan', 'Capture-IR', 'Shift-IR', 'Exit1-IR', 'Pause-IR', 'Exit2-IR', 'Update-IR'],
  next: [[1, 0], [1, 2], [3, 9], [4, 5], [4, 5], [6, 8], [6, 7], [4, 8], [1, 2], [10, 0], [11, 12], [11, 12], [13, 15], [13, 14], [11, 15], [1, 2]],
  regs: { 1: ['IDCODE', 32, 0x10032001], 16: ['dtmcs', 32, 0x2071] },
  fresh: function (s) { return { state: s || 0, ir: 1, irsh: [0, 0, 0, 0, 0], dr: [], out: [] }; },
  isIR: function (s) { return s > 8; },
  regName: function (ir) { var r = this.regs[ir]; return r ? r[0] : ir === 17 ? 'dmi' : 'BYPASS'; },
  hex: function (bits) { var s = ''; for (var i = 0; i < bits.length; i += 4) { var v = 0; for (var k = 0; k < 4; k++) if (bits[i + k]) v |= 1 << k; s = v.toString(16) + s; } return s || '0'; },
  step: function (c, tms, tdi) {                 /* 一个上升沿：先做这个状态该做的事，再走到下一个状态 */
    var s = c.state, r = this.regs[c.ir], said = this.names[s] + '，TMS = ' + tms + '。', i;
    if (s === 0) { c.ir = 1; said += '指令寄存器回到 01，选中 IDCODE。'; }
    if (s === 3) { c.dr = []; var n = r ? r[1] : c.ir === 17 ? 41 : 1; for (i = 0; i < n; i++) c.dr.push(r ? Math.floor(r[2] / Math.pow(2, i)) % 2 : 0); c.out = []; said += '把 ' + this.regName(c.ir) + ' 的 ' + n + ' 位装进移位寄存器。'; }
    if (s === 10) { c.irsh = [1, 0, 0, 0, 0]; c.out = []; said += '把 00001 装进移位寄存器。'; }
    if (s === 4 || s === 11) { var q = s === 4 ? c.dr : c.irsh; c.out.push(q[0]); q.push(tdi); said += '移一位：送出 ' + q.shift() + '，收进 ' + tdi + '。'; }
    if (s === 15) { c.ir = 0; for (i = 0; i < 5; i++) c.ir += c.irsh[i] << i; said += '收下指令 ' + ('0' + c.ir.toString(16)).slice(-2) + '，从现在起选中 ' + this.regName(c.ir) + '。'; }
    if (s === 8) said += this.regName(c.ir) === 'dmi' ? '收下这一趟，开始一次 DMI 读写。' : '收下这一趟（只读的寄存器，送进来的不管）。';
    c.state = this.next[s][tms];
    return said + '现在在 ' + this.names[c.state] + '。';
  },
  home: function () { return [[1, 0], [1, 0], [1, 0], [1, 0], [1, 0], [0, 0]]; },
  scan: function (ir, n, v) {
    var a = ir ? [[1, 0], [1, 0], [0, 0], [0, 0]] : [[1, 0], [0, 0], [0, 0]];
    for (var i = 0; i < n; i++) a.push([i === n - 1 ? 1 : 0, Math.floor(v / Math.pow(2, i)) % 2]);
    return a.concat([[1, 0], [0, 0]]);
  }
};
