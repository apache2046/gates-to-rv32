/* 给一个循环换次序，看双发射的处理器每个周期送走哪两条。参数：p=一开始选哪个循环（vadd dot upper list）。
   数周期的部分（LAB.pairs）按 cpu/dual/model.py 的规则写，和 RTL 逐个对照过：几百种随机的合法次序，每圈的周期数全部相同。 */
LAB.pairs = (function () {
  'use strict';
  var LOADS = /^(lw|lh|lhu|lb|lbu)$/, STORES = /^(sw|sh|sb)$/;
  function reg(s) { return s === 'zero' || s === 'x0' ? '' : s; }

  /* 一行汇编 → 配对时要看的几样，和 dual_types.sv 里的 pick_t 一致。空字符串表示没有 */
  function parse(text) {
    var m = /^(\w+)\s+(.*)$/.exec(text), op = m[1], a = m[2].split(/\s*,\s*/), p = { op: op, rd: '', r1: '', r2: '', mem: false, store: false, mul: false, cf: false, late: false }, q;
    if (LOADS.test(op) || STORES.test(op)) {
      q = /^(-?\d+)\((\w+)\)$/.exec(a[1]);
      p.mem = true; p.off = +q[1]; p.r1 = q[2];
      if (STORES.test(op)) { p.store = true; p.r2 = reg(a[0]); } else { p.rd = reg(a[0]); p.late = true; }
    } else if (op === 'bnez') { p.cf = true; p.r1 = reg(a[0]); }
    else {
      p.rd = reg(a[0]); p.r1 = reg(a[1]);
      if (/^-?\d+$/.test(a[2])) { if (op === 'addi' && a[0] === a[1]) p.inc = +a[2]; } else p.r2 = reg(a[2]);
      if (op === 'mul') p.mul = p.late = true;
    }
    p.args = a;
    return p;
  }

  /* 配对规则：b 紧跟在 a 后面，不能一起走就返回原因。次序同 pair_rule.sv */
  function rule(a, b) {
    if (a.rd && (a.rd === b.r1 || a.rd === b.r2)) return 'raw';
    if (a.mem && b.mem) return 'mem';
    if (a.mul && b.mul) return 'muldiv';
    if (a.cf && b.cf) return 'ctrl';
    return '';
  }
  /* 有一个操作数，它最新的生产者还在 EX 段，而且结果来得晚 */
  function waits(p, ex) {
    return [p.r1, p.r2].some(function (r) {
      if (!r) return false;
      for (var k = ex.length - 1; k >= 0; k--) if (ex[k].rd === r) return ex[k].late;
      return false;
    });
  }

  /* 循环体 list 连着转 rounds 圈。entry 是入口在 8 字节块里的位置（0 或 1）；循环末尾的分支每次都猜对。
     返回每个周期：{go: [指令的流水号…], why: 没装满的原因} */
  function run(list, entry, rounds, width) {
    var n = list.length, total = n * rounds, head = 0, tail = 0, ex = [], out = [], go, why, i, p, r, word, end;
    while (head < total) {
      go = []; why = '';
      for (i = head; i < Math.min(tail, head + 2); i++) {
        p = list[i % n];
        r = go.length ? (width === 1 ? 'single' : rule(list[go[0] % n], p)) || (waits(p, ex) ? 'late' : '') : waits(p, ex) ? 'late' : '';
        if (r) { why = r; break; }
        go.push(i);
      }
      if (!why && go.length < 2) why = 'fetch';
      out.push({ go: go, why: why });
      if (tail - head - go.length + 2 <= 4 && tail < total) {            // IF：队列放得下一整块，就取一块
        word = entry + tail % n; end = word - word % 2 + 2;
        do { tail++; word++; } while (word < end && tail % n !== 0);     // 到了循环末尾的分支，这一块后面的不要
      }
      head += go.length;
      ex = go.map(function (k) { return list[k % n]; });
    }
    return out;
  }
  /* 稳定以后每圈几个周期：隔 32 圈量一次，除以 32（可能是 4.5 这样的数） */
  function perRound(list, entry, width) {
    var n = list.length, out = run(list, entry, 56, width), at = [];
    out.forEach(function (c, t) { c.go.forEach(function (k) { if (k % n === n - 1) at[(k - n + 1) / n] = t; }); });
    return (at[52] - at[20]) / 32;
  }

  /* 原来的次序里 i 在 j 前面。能不能把 j 挪到 i 前面？不能就返回原因 */
  function blocked(list, i, j) {
    var a = list[i], b = list[j], ptr = function (x, y) { return x.inc !== undefined && y.mem && y.r1 === x.rd && y.r2 !== x.rd && y.rd !== x.rd; };
    if (b.cf) return '分支得留在最后：它一跳，这一圈就结束了。';
    if (ptr(a, b) || ptr(b, a)) return '';                                 // 指针加了多少，偏移里减回来就行
    if (a.rd && (a.rd === b.r1 || a.rd === b.r2)) return b.op + ' 要用 ' + a.op + ' 算出来的 ' + a.rd + '，不能跑到它前面。';
    if (b.rd && (b.rd === a.r1 || b.rd === a.r2)) return a.op + ' 还要读 ' + b.rd + ' 原来的值，' + b.op + ' 不能提前把它改掉。';
    if (a.rd && a.rd === b.rd) return '两条都写 ' + a.rd + '，换了次序，留下来的就是另一条的结果。';
    if (a.mem && b.mem && (a.store || b.store) && (a.r1 !== b.r1 || a.off === b.off)) return '一条读、一条写，两个指针可能指着同一个地方，不敢换。';
    return '';
  }
  /* 按现在的次序写出汇编。指针提前加过了，访存的偏移就要减回来 */
  function texts(list, order) {
    return order.map(function (k, at) {
      var p = list[k], off;
      if (!p.mem) return p.op + ' ' + p.args.join(', ');
      off = p.off;
      list.forEach(function (q, i) { if (q.inc !== undefined && q.rd === p.r1) off += (i < k ? q.inc : 0) - (order.indexOf(i) < at ? q.inc : 0); });
      return p.op + ' ' + p.args[0] + ', ' + off + '(' + p.r1 + ')';
    });
  }

  /* best：每圈最少几个周期，how：一种做到它的次序。把全部合法的次序都试了一遍得来的（vadd 有 3360 种） */
  var LOOPS = {
    vadd: { name: '两个数组相加', c: 'c[i] = a[i] + b[i]', code: ['lw t0, 0(a1)', 'lw t1, 0(a2)', 'add t2, t0, t1', 'sw t2, 0(a3)', 'addi a1, a1, 4', 'addi a2, a2, 4', 'addi a3, a3, 4', 'addi a0, a0, -1', 'bnez a0, loop'], best: 5, how: [0, 1, 4, 5, 2, 6, 3, 7, 8] },
    dot: { name: '点积', c: 's += a[i] * b[i]', code: ['lw t0, 0(a1)', 'lw t1, 0(a2)', 'mul t2, t0, t1', 'add a4, a4, t2', 'addi a1, a1, 4', 'addi a2, a2, 4', 'addi a0, a0, -1', 'bnez a0, loop'], best: 6, how: [0, 1, 2, 4, 5, 3, 6, 7] },
    upper: { name: '小写改大写', c: "if ('a' <= *p && *p <= 'z') *p -= 32", code: ['lbu t0, 0(a1)', 'addi t1, t0, -97', 'sltiu t1, t1, 26', 'slli t1, t1, 5', 'sub t0, t0, t1', 'sb t0, 0(a1)', 'addi a1, a1, 1', 'addi a0, a0, -1', 'bnez a0, loop'], best: 7, how: [0, 1, 2, 3, 4, 6, 5, 7, 8] },
    list: { name: '链表求和', c: 's += p->value, p = p->next', code: ['lw t0, 4(a1)', 'add a4, a4, t0', 'lw a1, 0(a1)', 'bnez a1, loop'], best: 3, how: [0, 2, 1, 3] }
  };
  return { parse: parse, rule: rule, run: run, perRound: perRound, blocked: blocked, texts: texts, LOOPS: LOOPS };
})();
window.LAB_WIDGETS.pairlab = function (el, args) {
  'use strict';
  var h = LAB.h, P = LAB.pairs, name = P.LOOPS[args.p] ? args.p : 'vadd', order, list;
  var WHY = { late: '要等取数、乘法的结果', raw: '第二条要用第一条的结果', mem: '两条都要访存', muldiv: '两条都要乘除', ctrl: '两条都可能改方向', fetch: '队列里的指令不够' };
  var seg = h('span', { class: 'seg', role: 'group', 'aria-label': '选一个循环' }, Object.keys(P.LOOPS).map(function (k) {
    return h('button', { type: 'button', 'data-k': k, text: P.LOOPS[k].name, style: 'font-family:var(--font)', onclick: function () { name = k; reset(); } });
  }));
  var undo = h('button', { type: 'button', class: 'b', text: '恢复原来的次序', onclick: function () { reset(); } });
  var show = h('button', { type: 'button', class: 'b', text: '看一种最快的排法', onclick: function () { order = P.LOOPS[name].how.slice(); paint('这是把全部合法的次序都试了一遍之后，最快的一种。'); } });
  var code = h('div', { style: 'min-width:300px' }), table = h('div', { style: 'overflow-x:auto;min-width:0' });
  var sum = h('div', { style: 'margin:2px 0 10px;font-size:15px' }), say = h('div', { 'aria-live': 'polite', style: 'padding:8px 14px;border-radius:9px;background:var(--accent-bg);font-size:14.5px;min-height:1.6em;margin-top:12px' });
  function role(p) { return p.cf ? 'ctl' : p.mem ? 'mem' : p.mul ? 'seq' : 'comb'; }
  function cycles() { return P.perRound(now(), 0, 2); }
  function now() { return P.texts(list, order).map(P.parse); }
  function reset() { list = P.LOOPS[name].code.map(P.parse); order = list.map(function (_, i) { return i; }); paint('按 ▲ ▼ 把指令往上、往下挪。不改变结果的才挪得动，挪不动时这里会说为什么。'); }

  function move(at, d) {
    var to = at + d, up = order[Math.min(at, to)], down = order[Math.max(at, to)], why = up < down ? P.blocked(list, up, down) : '', before = cycles(), after;
    if (why) { paint(why, order[at], d); return; }
    order[Math.min(at, to)] = down; order[Math.max(at, to)] = up;
    after = cycles();
    paint(after < before ? '每圈少了 ' + (before - after) + ' 个周期。' : after > before ? '每圈多了 ' + (after - before) + ' 个周期。' : '每圈的周期数没有变。', order[to], d);
  }

  function paint(text, focus, d) {
    var L = P.LOOPS[name], asm = P.texts(list, order), cur = asm.map(P.parse), n = list.length, c = P.perRound(cur, 0, 2), one = P.perRound(cur, 0, 1), out = P.run(cur, 0, 34, 2), rows = [], from, to;
    LAB.$$('button', seg).forEach(function (b) { var on = b.getAttribute('data-k') === name; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
    // 左边：循环体
    code.textContent = '';
    code.appendChild(h('div', { text: L.c, style: 'font:600 13px var(--mono);color:var(--ink2);margin:0 0 7px 2px' }));
    code.appendChild(h('div', { text: 'loop:', style: 'font:600 13.5px var(--mono);color:var(--ink3);margin:0 0 3px 2px' }));
    asm.forEach(function (t, i) {
      function btn(dir, sign, zh) {
        var off = i + dir < 0 || i + dir > n - 1 || cur[i].cf || cur[i + dir].cf;
        return h('button', { type: 'button', class: 'b', 'data-m': order[i] + '/' + dir, text: sign, 'aria-label': '把 ' + t + ' ' + zh, disabled: off ? '' : null, style: 'padding:0 8px;line-height:24px;min-width:0', onclick: function () { move(i, dir); } });
      }
      code.appendChild(h('div', { style: 'display:flex;gap:4px;align-items:center;margin-bottom:4px' }, [btn(-1, '▲', '往上挪'), btn(1, '▼', '往下挪'),
        h('span', { text: t, style: 'font:600 13.5px var(--mono);padding:2px 9px;border-left:4px solid var(--' + role(cur[i]) + ');background:var(--' + role(cur[i]) + '-bg);border-radius:4px;white-space:nowrap' })]));
    });
    // 右边：稳定以后连着两圈的发射表
    out.forEach(function (x, t) { x.go.forEach(function (k) { if (k === 30 * n) from = t; if (k === 32 * n - 1) to = t; }); });
    for (var t = from; t <= to; t++) {
      var g = out[t].go, cells = [0, 1].map(function (s) {
        if (g[s] === undefined) return h('td', { text: s === 0 || g.length ? WHY[out[t].why] : '', style: 'padding:3px 12px;font-size:13px;color:var(--hot)' });
        var r = Math.floor(g[s] / n) - 30, p = cur[g[s] % n];
        return h('td', { style: 'padding:3px 12px;' + (r === 1 ? 'background:var(--accent-bg)' : '') }, [h('span', { text: asm[g[s] % n], style: 'font:600 13px var(--mono);white-space:nowrap;color:var(--' + role(p) + ')' })]);
      });
      rows.push(h('tr', {}, [h('td', { text: String(t - from + 1), style: 'padding:3px 10px 3px 4px;font:600 13px var(--mono);color:var(--ink3);text-align:right' })].concat(cells)));
    }
    table.textContent = '';
    table.appendChild(h('table', { class: 'wtable', style: 'width:auto' }, [h('tr', {}, ['周期', '0 号槽', '1 号槽'].map(function (x) { return h('th', { text: x, style: 'padding:3px 12px 3px 4px' }); }))].concat(rows)));
    sum.textContent = '';
    [h('b', { text: '每圈 ' + c + ' 个周期' }), '，' + n + ' 条指令，IPC = ' + (n / c).toFixed(2) + '。同样的次序，一次一条要 ' + one + ' 个周期。', c === L.best ? h('b', { text: '这是最快的排法。', style: 'color:var(--mem)' }) : '换换次序，最少能到 ' + L.best + ' 个周期。'].forEach(function (x) { sum.appendChild(typeof x === 'string' ? document.createTextNode(x) : x); });
    say.textContent = text;
    if (focus !== undefined) {
      var b = LAB.$('[data-m="' + focus + '/' + d + '"]', code);
      if (b && b.disabled) b = LAB.$('[data-m="' + focus + '/' + -d + '"]', code);
      if (b) b.focus();
    }
  }
  el.appendChild(h('div', { class: 'wrow' }, [seg, undo, show]));
  el.appendChild(sum);
  el.appendChild(h('div', { style: 'display:grid;grid-template-columns:max-content 1fr;gap:28px;align-items:start' }, [code, table]));
  el.appendChild(h('div', { style: 'font-size:12.5px;color:var(--ink3);margin-top:6px', text: '表里是稳定以后连着的两圈，第二圈加了底色。末尾的分支每次都猜对，存储器一个周期就给数据。' }));
  el.appendChild(say);
  reset();
};
