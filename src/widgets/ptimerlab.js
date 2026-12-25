/* 会动的规格书：一个正确的 ptimer。摆好输入，过一个时钟沿，看寄存器怎样变，以及这个沿上起作用的是规格书的哪几条。
   行为写在 M.edge 里，和页面无关，可以单独拿去和仿真结果比对。 */
(function () {
  'use strict';
  var NAMES = ['CTRL', 'PRESC', 'PERIOD', 'CMP', 'COUNT', 'CAPT', 'FLAG', '7 号地址'], FL = ['WRAP', 'GOT', 'LOST'];
  function hex(v) { return ('000' + v.toString(16)).slice(-4); }
  var M = {
    reset: function () { return { en: 0, one: 0, ie: 0, presc: 0, period: 65535, cmp: 0, count: 0, capt: 0, flag: 0, uPresc: 0, uPeriod: 65535, uCmp: 0, age: 0, was: 0 }; },
    read: function (s, a) { return [s.ie << 4 | s.one << 1 | s.en, s.presc, s.period, s.cmp, s.count, s.capt, s.flag, 0][a]; },
    pwm: function (s) { return s.en && s.count < s.uCmp ? 1 : 0; },
    irq: function (s) { return s.flag & s.ie ? 1 : 0; },
    /* 过一个时钟沿。x = {rst, we, addr, wdata, cap}；say 收集“这个沿上哪几条起了作用” */
    edge: function (s, x, say) {
      var o = {}, k, tick, wrap, rise, clr, held, d = x.wdata & 65535;
      say = say || [];
      for (k in s) o[k] = s[k];
      if (x.rst) { say.push(['S1', '复位：全部寄存器回到复位值' + (x.we ? '，同时来的写入不算' : '')]); return M.reset(); }
      // 先看：只用沿之前的值
      tick = s.en && s.age === s.uPresc; wrap = tick && s.count >= s.uPeriod; rise = x.cap && !s.was;
      clr = x.we && x.addr === 6 ? d & 7 : 0; held = s.flag & 2 && !(clr & 2);
      // 计数
      if (!s.en) say.push(['S7', 'EN = 0，没有节拍，COUNT 保持 ' + hex(s.count)]);
      else if (!tick) say.push(['S5', '还没到节拍：这一格要 ' + (s.uPresc + 1) + ' 个周期，刚过完第 ' + (s.age + 1) + ' 个']);
      else if (wrap) say.push(['S6', '节拍；COUNT ' + hex(s.count) + ' 不小于 PERIOD 的生效值 ' + hex(s.uPeriod) + '，回零，WRAP 置 1']);
      else say.push(['S6', '节拍；COUNT 从 ' + hex(s.count) + ' 变成 ' + hex(s.count + 1)]);
      o.age = s.en && !tick ? s.age + 1 : 0;
      if (tick) o.count = wrap ? 0 : s.count + 1;
      // 标志：先清后置
      o.flag = s.flag & ~clr | (wrap ? 1 : 0) | (rise ? 2 : 0) | (rise && held ? 4 : 0);
      if (rise && !held) { o.capt = s.count; say.push(['S12', 'cap 的上升沿：CAPT 记下 ' + hex(s.count) + '，GOT 置 1']); }
      if (rise && held) say.push(['S13', 'cap 的上升沿，可是 GOT 还是 1：CAPT 保持 ' + hex(s.capt) + '，LOST 置 1']);
      if (x.we && x.addr === 6) say.push(['S14', '清标志：' + (clr & s.flag ? FL.filter(function (n, i) { return clr & s.flag & 1 << i; }).join('、') + ' 清零' : '写 1 的位本来就是 0，没有变化')]);
      if (clr & 1 && wrap || clr & 2 && rise || clr & 4 && rise && held) say.push(['S15', '又置又清撞在同一个沿上：置 1 优先']);
      o.was = x.cap ? 1 : 0;
      // 单次结束在前，软件写在后
      if (wrap && s.one) {
        if (x.we && x.addr === 0) say.push(['S8', '单次结束，可是软件正好在写 CTRL：以软件写的为准']);
        else { o.en = 0; say.push(['S8', '单次：回零的同时 EN 变成 0']); }
      }
      if (x.we && x.addr !== 6) {
        if (x.addr > 3) say.push(['S3', '写 ' + NAMES[x.addr] + '，没有任何效果']);
        else say.push(['S3', '写 ' + NAMES[x.addr] + ' = ' + hex(d)]);
        if (x.addr === 0) { o.en = d & 1; o.one = d >> 1 & 1; o.ie = d >> 4 & 7; }
        if (x.addr === 1) o.presc = d & 255;
        if (x.addr === 2) o.period = d;
        if (x.addr === 3) o.cmp = d;
      }
      // 生效值
      if (!s.en || wrap) {
        if (wrap && x.we && x.addr >= 1 && x.addr <= 3) say.push(['S10', '写入正好撞上回零：新值从这个周期起就生效']);
        else if (wrap && (s.presc !== s.uPresc || s.period !== s.uPeriod || s.cmp !== s.uCmp)) say.push(['S9', '回零：生效值换成寄存器里的值']);
        o.uPresc = o.presc; o.uPeriod = o.period; o.uCmp = o.cmp;
      } else if (x.we && x.addr >= 1 && x.addr <= 3) say.push(['S9', '定时器在运行：读出来是新值，生效值要到下一次回零才换']);
      return o;
    }
  };

  var DEMOS = {
    pwm: ['周期与 PWM', [[2, 4], [3, 2], [0, 1]], 12],
    once: ['单次', [[1, 1], [2, 2], [3, 1], [0, 3]], 8],
    buffer: ['运行中改 CMP', [[2, 4], [3, 1], [0, 1], null, [3, 3]], 11]
  };
  function ptimerlab(el) {
    var h = window.LAB.h, s, hist, log, N = 20, we = 0, addr = 0, data = 1, cap = 0, rst = 0;
    var CW = 37, RH = 27, R0 = 38, GL = 66, ROWS = ['写', 'cap', 'EN', 'COUNT', 'pwm', 'FLAG', 'irq'];
    function clear() { s = M.reset(); hist = []; log = [['', '刚刚复位。先点一个例子，或者自己写寄存器，再过一个时钟沿。']]; we = cap = rst = 0; }
    function edge() {
      var say = [], x = { rst: rst, we: we, addr: addr, wdata: data, cap: cap };
      s = M.edge(s, x, say);
      hist.push({ w: rst ? ['复位', ''] : we ? [addr < 7 ? NAMES[addr] : '7 号', data.toString(16)] : null, cap: cap, en: s.en, count: s.count, pwm: M.pwm(s), flag: s.flag, irq: M.irq(s) });
      if (hist.length > 400) hist.shift();
      log = say; we = 0; rst = 0;
    }
    function top(k) { return 4 + (k ? R0 + (k - 1) * RH : 0); }          // 第 k 行的上沿。第 0 行要写两行字，高一些
    function demo(k) {
      var d = DEMOS[k];
      clear();
      d[1].forEach(function (w) { if (w) { we = 1; addr = w[0]; data = w[1]; } edge(); });
      for (var i = 0; i < d[2]; i++) edge();
      paint();
    }
    // ── 控件 ──
    var bWe = tog('we', '这个沿上写不写', function () { we ^= 1; }), bCap = tog('cap', '捕获输入', function () { cap ^= 1; }), bRst = tog('rst', '复位', function () { rst ^= 1; });
    function tog(name, tip, fn) {
      var b = h('button', { type: 'button', class: 'bitbtn', style: 'width:38px;height:36px;font-size:16px', title: tip, 'aria-label': name + '：' + tip, onclick: function () { fn(); paint(); } });
      b.box = h('div', { class: 'bitcell' }, [h('small', { text: name }), b]);
      b.set = function (v) { b.textContent = String(v); b.className = 'bitbtn' + (v ? ' on' : ''); b.setAttribute('aria-pressed', v ? 'true' : 'false'); };
      return b;
    }
    var sel = h('select', { 'aria-label': 'addr', onchange: function () { addr = +sel.value; we = 1; paint(); } }, NAMES.map(function (n, i) { return h('option', { value: i, text: i + '  ' + n + (i === 4 || i === 5 ? '（只读）' : '') }); }));
    var inp = h('input', { type: 'text', style: 'width:76px', 'aria-label': 'wdata，十六进制', spellcheck: 'false', oninput: function () { var v = parseInt(inp.value, 16); if (v >= 0 && v < 65536) { data = v; we = 1; bWe.set(1); } }, onkeydown: function (e) { if (e.key === 'Enter') go(1); } });
    function go(n) { for (var i = 0; i < n; i++) edge(); paint(); }
    function btn(text, fn, main) { return h('button', { type: 'button', class: 'b' + (main ? ' primary' : ''), text: text, onclick: fn }); }
    var regs = h('table', { class: 'wtable', style: 'margin:0' }), wave = h('div', { style: 'overflow-x:auto' }), says = h('div', { 'aria-live': 'polite', style: 'min-height:112px;font-size:14px;line-height:1.75' });

    var TD = 'height:29px;padding-top:0;padding-bottom:0;';
    function paint() {
      bWe.set(we); bCap.set(cap); bRst.set(rst);
      sel.value = String(addr);
      if (document.activeElement !== inp) inp.value = hex(data);
      regs.innerHTML = '';
      regs.appendChild(h('tr', {}, ['寄存器', '读出来', '生效值'].map(function (t) { return h('th', { text: t }); })));
      for (var a = 0; a < 7; a++) {
        var u = a === 1 ? s.uPresc : a === 2 ? s.uPeriod : a === 3 ? s.uCmp : null, v = M.read(s, a), more = '';
        if (a === 0) more = (s.en ? '运行' : '停') + (s.one ? '，单次' : '');
        if (a === 6) more = FL.filter(function (n, i) { return s.flag >> i & 1; }).join(' ');
        regs.appendChild(h('tr', {}, [h('td', { style: TD + 'font:600 13px/1 var(--mono)', text: NAMES[a] }), h('td', { style: TD + 'font:700 14px/1 var(--mono)', text: hex(v) }),
          h('td', { style: TD + (u === null ? 'font:400 13px/1 var(--font);color:var(--ink2)' : 'font:600 14px/1 var(--mono);color:' + (u === v ? 'var(--ink3)' : 'var(--hot)')), text: u === null ? more : hex(u) })]));
      }
      says.innerHTML = '';
      log.forEach(function (t) {
        says.appendChild(h('div', { style: 'display:flex;gap:9px;align-items:baseline' }, [t[0] ? h('b', { style: 'flex:none;width:30px;color:var(--copper-ink);font-family:var(--mono);font-size:13px', text: t[0] }) : null, h('span', { text: t[1] })]));
      });
      draw();
    }
    function draw() {
      var from = Math.max(0, hist.length - N), show = hist.slice(from), W = GL + N * CW + 8, end = top(ROWS.length), H = end + 20, g = [], i;
      function add(tag, at) { g.push(h(tag, at)); }
      function txt(x, yy, t, st, anchor) { g.push(h('text', { x: x, y: yy, 'text-anchor': anchor || 'middle', style: 'fill:var(--ink);font:600 11.5px var(--mono);' + (st || ''), text: t })); }
      ROWS.forEach(function (r, k) {
        var hh = top(k + 1) - top(k);
        if (k % 2 === 0) add('rect', { x: 0, y: top(k), width: W, height: hh, style: 'fill:var(--paper2)' });
        txt(GL - 8, top(k) + hh / 2 + 4, r, 'font-size:12px', 'end');
      });
      for (i = 0; i <= N; i++) add('line', { x1: GL + i * CW, x2: GL + i * CW, y1: 4, y2: end, style: 'stroke:var(--wave-clk);stroke-dasharray:3 3;opacity:.35' });
      show.forEach(function (c, k) {
        var x = GL + k * CW, prev = show[k - 1];
        txt(x + CW / 2, end + 15, String(from + k + 1), 'fill:var(--ink3);font-weight:400;font-size:10.5px');
        if (c.w) {
          add('rect', { x: x + 1, y: top(0) + 3, width: CW - 2, height: R0 - 6, rx: 4, style: 'fill:var(--ctl-bg);stroke:var(--ctl)' });
          txt(x + CW / 2, top(0) + (c.w[1] ? 15 : 23), c.w[0], 'font-size:' + (c.w[1] ? 8.6 : 11) + 'px');
          txt(x + CW / 2, top(0) + 29, c.w[1], 'font-size:11.5px;fill:var(--ctl)');
        }
        [['cap', 1], ['en', 2], ['pwm', 4], ['irq', 6]].forEach(function (r) {
          var v = c[r[0]], yy = top(r[1]) + (v ? 6 : RH - 6), pv = prev ? prev[r[0]] : v, y0 = top(r[1]) + (pv ? 6 : RH - 6);
          if (v) add('rect', { x: x, y: yy, width: CW, height: RH - 12, style: 'fill:var(--wave-hi);opacity:.14' });
          add('path', { d: 'M' + x + ',' + y0 + ' V' + yy + ' H' + (x + CW), style: 'fill:none;stroke:var(--wave-hi);stroke-width:1.8' });
        });
        [['count', 3], ['flag', 5]].forEach(function (r) {
          var v = c[r[0]], yy = top(r[1]), same = prev && prev[r[0]] === v;
          add('rect', { x: x + (same ? 0 : 1), y: yy + 5, width: CW - (same ? 0 : 1), height: RH - 10, style: 'fill:var(--wave-bus-bg)' });
          add('path', { d: 'M' + x + ',' + (yy + 5) + ' h' + CW + ' M' + x + ',' + (yy + RH - 5) + ' h' + CW + (same ? '' : ' M' + x + ',' + (yy + 5) + ' v' + (RH - 10)), style: 'stroke:var(--wave-bus);stroke-width:1.3;fill:none' });
          if (!same) txt(x + CW / 2 + 1, yy + 17, r[0] === 'flag' ? ('00' + v.toString(2)).slice(-3) : v.toString(16), v > 4095 ? 'font-size:10px' : '');
        });
      });
      wave.innerHTML = '';
      wave.appendChild(h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': '最近 ' + N + ' 个周期的波形' }, g));
    }

    el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '先看例子：' })].concat(Object.keys(DEMOS).map(function (k) { return btn(DEMOS[k][0], function () { demo(k); }); })).concat([btn('全部复位', function () { clear(); paint(); })])));
    el.appendChild(h('div', { class: 'wrow', style: 'align-items:end;gap:8px 14px' }, [bRst.box, bWe.box, h('div', { class: 'bitcell', style: 'justify-items:start' }, [h('small', { text: 'addr' }), sel]), h('div', { class: 'bitcell', style: 'justify-items:start' }, [h('small', { text: 'wdata（十六进制）' }), inp]), bCap.box,
      btn('过一个时钟沿', function () { go(1); }, true), btn('再过 5 个', function () { go(5); })]));
    el.appendChild(h('div', { style: 'display:grid;grid-template-columns:minmax(250px,2fr) minmax(280px,3fr);gap:10px 26px;margin:12px 0 10px' }, [regs, h('div', {}, [h('small', { style: 'color:var(--ink3);font-weight:600', text: '刚过去的这个沿上，起作用的条目' }), says])]));
    el.appendChild(wave);
    el.appendChild(h('div', { class: 'hint', text: '每一格是一个时钟沿之后的样子，“写”那一行是这个沿上写了什么。生效值和读出来的不一样时标成红色。写完一次，we 自动回到 0。' }));
    demo('pwm');
  }
  ptimerlab.model = M;
  window.LAB_WIDGETS.ptimerlab = ptimerlab;
})();
