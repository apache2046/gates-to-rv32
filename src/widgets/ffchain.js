/* 把一个时钟沿拆成几小步：<= 先把所有右边算好记在本子上，再一起写；= 算一句写一句。
   可以换程序（移位、交换、累加），换赋值符号，倒过来写，一小步一小步走，下面记着每个沿之后的值。 */
(function () {
  'use strict';
  // 每个程序：寄存器名、初值、几句赋值（左边，右边是用 + 连起来的几个名字）；input 是外面来的输入
  var PROGS = {
    shift: { name: '移位', regs: ['q1', 'q2', 'q3'], init: [0, 0, 0], input: 'd', lines: [['q1', 'd'], ['q2', 'q1'], ['q3', 'q2']] },
    swap: { name: '交换', regs: ['a', 'b'], init: [3, 8], input: null, lines: [['a', 'b'], ['b', 'a']] },
    fib: { name: '互相累加', regs: ['x', 'y'], init: [0, 1], input: null, lines: [['x', 'y'], ['y', 'x + y']] }
  };
  var M = {
    PROGS: PROGS,
    start: function (prog, op, rev) {
      var p = PROGS[prog], s = { prog: prog, op: op, lines: p.lines.slice(), env: {}, pend: [], pc: 0, edges: 0, hist: [] };
      if (rev) s.lines.reverse();
      p.regs.forEach(function (r, i) { s.env[r] = p.init[i]; });
      if (p.input) s.env[p.input] = 1;
      return s;
    },
    value: function (env, expr) { return expr.split(' + ').reduce(function (t, n) { return (t + env[n]) & 255; }, 0); },
    /* 走一小步。返回这一步的说明；一个沿走完时 edges 加 1，hist 记下沿之后的值 */
    step: function (s) {
      var n = s.lines.length, log, ln, v;
      if (s.pc < n) {
        ln = s.lines[s.pc]; v = M.value(s.env, ln[1]);
        if (s.op === '<=') {
          s.pend.push([ln[0], v]);
          log = '第 ' + (s.pc + 1) + ' 句：右边 ' + show(s.env, ln[1]) + '，记在本子上。' + ln[0] + ' 现在还是 ' + s.env[ln[0]] + '。';
        } else {
          log = '第 ' + (s.pc + 1) + ' 句：右边 ' + show(s.env, ln[1]) + '，' + ln[0] + ' 立刻从 ' + s.env[ln[0]] + ' 变成 ' + v + '。后面的句子读到的就是新值。';
          s.env[ln[0]] = v;
        }
        s.pc++;
        if (s.op === '=' && s.pc === n) { done(s); log += ' 这个沿走完了。'; }
      } else {
        s.pend.forEach(function (p) { s.env[p[0]] = p[1]; });
        log = '本子上的值一起写进寄存器：' + s.pend.map(function (p) { return p[0] + ' = ' + p[1]; }).join('，') + '。这个沿走完了。';
        done(s);
      }
      return log;
    },
    edge: function (s) { var e = s.edges, log; do { log = M.step(s); } while (s.edges === e); return log; }
  };
  function show(env, expr) {
    if (expr.indexOf('+') < 0) return expr + ' = ' + env[expr];
    var parts = expr.split(' + ').map(function (n) { return env[n]; }), sum = parts.reduce(function (a, b) { return a + b; }, 0);
    return expr + ' = ' + parts.join(' + ') + ' = ' + sum + (sum > 255 ? '（寄存器只有 8 位，剩下 ' + (sum & 255) + '）' : '');
  }
  function done(s) {
    var row = {}, k;
    for (k in s.env) row[k] = s.env[k];
    s.hist.push(row); s.edges++; s.pc = 0; s.pend = [];
  }

  function ffchain(el) {
    var h = window.LAB.h, prog = 'shift', op = '<=', rev = false, s, log, COLS = 8;
    function seg(items, get, set) {
      var box = h('span', { class: 'seg' });
      items.forEach(function (it) {
        box.appendChild(h('button', { type: 'button', text: it[1], 'data-v': it[0], onclick: function () { set(it[0]); reset(); } }));
      });
      box.paint = function () { Array.prototype.forEach.call(box.children, function (b) { var on = b.getAttribute('data-v') === String(get()); b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on ? 'true' : 'false'); }); };
      return box;
    }
    var segs = [
      seg([['shift', PROGS.shift.name], ['swap', PROGS.swap.name], ['fib', PROGS.fib.name]], function () { return prog; }, function (v) { prog = v; }),
      seg([['<=', '<='], ['=', '=']], function () { return op; }, function (v) { op = v; }),
      seg([['false', '顺着写'], ['true', '倒过来写']], function () { return rev; }, function (v) { rev = v === 'true'; })
    ];
    var codeBox = h('div', { style: 'flex:1 1 230px;min-width:220px;border:1px solid var(--line);border-radius:9px;background:var(--paper2);padding:10px 14px;font:600 14.5px/1.9 var(--mono)' });
    var regBox = h('div', { style: 'flex:1 1 260px;min-width:240px' });
    var note = h('div', { class: 'wnote', 'aria-live': 'polite' });
    var hist = h('table', { class: 'wtable', style: 'table-layout:fixed' });
    var bStep = h('button', { type: 'button', class: 'b primary', text: '下一小步', onclick: function () { go(M.step); } });
    var bEdge = h('button', { type: 'button', class: 'b', text: '走完这个沿', onclick: function () { go(M.edge); } });
    var bReset = h('button', { type: 'button', class: 'b', text: '重来', onclick: function () { reset(); } });

    function reset() { s = M.start(prog, op, rev); log = '时钟沿刚刚到来，还一句都没有执行。点“下一小步”。'; paint(); }
    function go(fn) {
      var e = s.edges;
      log = fn(s);
      // 移位的例子只送一个周期宽的 1，好看清它怎样往后走
      if (prog === 'shift' && e === 0 && s.edges === 1) { s.env.d = 0; log += ' 现在 d 自动变回 0，接着走，看那个 1 去了哪里。'; }
      paint();
    }
    function chip(name, v, cls) {
      return h('div', { class: 'bitcell' }, [h('small', { text: name }), h('span', { class: 'vchip ' + cls, text: String(v) })]);
    }
    function cls(v) { return v ? 'v1' : 'v0'; }
    function paint() {
      var p = PROGS[prog];
      segs.forEach(function (x) { x.paint(); });
      codeBox.innerHTML = '';
      codeBox.appendChild(h('div', { text: 'always_ff @(posedge clk) begin', style: 'color:var(--ink3);font-weight:500;font-size:13px' }));
      s.lines.forEach(function (ln, i) {
        var cur = i === s.pc, past = i < s.pc;
        codeBox.appendChild(h('div', { style: 'padding:0 8px;border-radius:6px;' + (cur ? 'background:var(--gold-bg);' : '') + (past ? 'color:var(--ink3);' : ''), text: (cur ? '▸ ' : '\u00a0\u00a0') + ln[0] + ' ' + op + ' ' + ln[1] + ';' }));
      });
      codeBox.appendChild(h('div', { style: 'padding:0 8px;border-radius:6px;font-size:13px;font-weight:500;' + (op === '<=' && s.pc === s.lines.length ? 'background:var(--gold-bg);color:var(--ink)' : 'color:var(--ink3)'), text: (op === '<=' && s.pc === s.lines.length ? '▸ ' : '\u00a0\u00a0') + 'end' + (op === '<=' ? '　← 到这里才一起写' : '') }));
      regBox.innerHTML = '';
      var row = h('div', { class: 'wrow', style: 'gap:14px;margin:0 0 10px' });
      if (p.input) {
        row.appendChild(h('div', { class: 'bitcell' }, [h('small', { text: '输入 d（可点）' }), h('button', { type: 'button', class: 'bitbtn' + (s.env.d ? ' on' : ''), text: String(s.env.d), 'aria-label': '翻转输入 d', onclick: function () { if (s.pc === 0) { s.env.d ^= 1; paint(); } } })]));
        row.appendChild(h('span', { text: '→', style: 'color:var(--ink3);font-size:18px;align-self:end;padding-bottom:4px' }));
      }
      p.regs.forEach(function (r) { row.appendChild(chip('寄存器 ' + r, s.env[r], cls(s.env[r]))); });
      regBox.appendChild(row);
      if (op === '<=') {
        regBox.appendChild(h('div', { style: 'border:1.5px dashed var(--gold);border-radius:9px;background:var(--gold-bg);padding:6px 12px;font-size:13.5px;min-height:40px;color:var(--ink)' },
          [h('b', { text: '本子：' }), h('span', { style: 'font-family:var(--mono);font-weight:600', text: s.pend.length ? s.pend.map(function (x) { return x[0] + ' ← ' + x[1]; }).join('　') : '（空）' })]));
      } else {
        regBox.appendChild(h('div', { class: 'hint', text: '= 没有本子：算出来就直接写进寄存器。' }));
      }
      note.textContent = log;
      hist.innerHTML = '';
      var from = Math.max(0, s.hist.length - COLS), head = h('tr', {}, [h('th', { text: '第几个沿之后', style: 'width:130px' })]);
      for (var i = 0; i < COLS; i++) head.appendChild(h('th', { text: String(from + i + 1), style: 'text-align:center;padding-right:0' }));
      hist.appendChild(head);
      p.regs.forEach(function (r) {
        var tr = h('tr', {}, [h('td', { text: r, style: 'font:600 13.5px var(--mono)' })]);
        for (var i = 0; i < COLS; i++) {
          var v = s.hist[from + i];
          tr.appendChild(h('td', { style: 'text-align:center;padding-right:0;font:600 13.5px var(--mono);' + (v && v[r] ? 'color:var(--data)' : 'color:var(--ink3)'), text: v ? String(v[r]) : '·' }));
        }
        hist.appendChild(tr);
      });
    }
    el.appendChild(h('div', { class: 'wrow' }, segs));
    el.appendChild(h('div', { style: 'display:flex;flex-wrap:wrap;gap:14px 20px;margin:12px 0 4px' }, [codeBox, regBox]));
    el.appendChild(note);
    el.appendChild(h('div', { class: 'wrow' }, [bStep, bEdge, bReset]));
    el.appendChild(hist);
    reset();
  }
  ffchain.model = M;
  window.LAB_WIDGETS.ffchain = ffchain;
})();
