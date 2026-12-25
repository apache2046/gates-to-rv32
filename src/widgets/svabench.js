/* 断言实验台：点出一段波形，选一条性质（或者自己写），看每个周期起头的那次检查是成立、失败、空洞还是没有结论。
   求值器照 IEEE 1800 的定义写，和 labs/sva/svamodel.py 是同一套规则的两份独立代码，互相对照过。 */
window.LAB_WIDGETS.svabench = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.svabench.model, N = 16;
  /* 名字, 性质, 读作, a, b, c */
  var PRE = [
    ['同一个周期', 'a |-> b', '每当 a 为 1，同一个周期 b 也要为 1。', '0100010000100000', '0100000000100000', '0000000000000000'],
    ['下一个周期', 'a |=> b', '每当 a 为 1，下一个周期 b 要为 1。', '0100010000100000', '0010000000010000', '0000000000000000'],
    ['隔两个周期', 'a |-> ##2 b', '每当 a 为 1，再过两个周期 b 要为 1。', '0100010000100000', '0001000100000000', '0000000000000000'],
    ['限期之内', 'a |-> ##[1:3] b', '每当 a 为 1，之后 1 – 3 个周期之内 b 要出现一次。', '0100001000001000', '0010000000100000', '0000000000000000'],
    ['等待期间不许撤', 'a && !b |=> a', 'a 是请求，b 是应答。请求了还没有应答，下一个周期请求必须还在。', '0111001100011100', '0001000000000100', '0000000000000000'],
    ['等待期间不许变', 'a && !b |=> $stable(c)', 'a 是 valid，b 是 ready，c 是数据：没被收下，下一个周期数据不许变。', '0111001110000000', '0001000010000000', '0011111000000000'],
    ['连着几个周期', '$rose(a) |-> a[*3]', 'a 一旦升起，至少连着高 3 个周期。', '0111001100111100', '0000000000000000', '0000000000000000'],
    ['前面是一串', 'a ##1 b |=> c', '先看到 a，紧接着看到 b，再下一个周期 c 要为 1。', '0100010001000000', '0010000000100000', '0001000000000000'],
    ['一直到……为止', 'a |=> b until c', 'a 之后 b 一直为 1，直到 c 出现（c 那个周期 b 可以已经放下）。', '0100000010000000', '0011100001100000', '0000010000000100'],
    ['不许出现', 'not (a ##1 b)', 'a 后面紧跟着 b 的情形，一次都不许出现。', '0100010000100000', '0001000000010000', '0000000000000000'],
    ['空洞的一条', '$rose(a) && $past(a) |-> b', '“刚升起”和“上个周期已经是 1”不可能同时成立，所以它什么也没有查。', '0110011100011000', '0000000000000000', '0000000000000000']
  ];
  var CW = 44, X0 = 62, ROW = 34, tr = { a: [], b: [], c: [] }, cells = { a: [], b: [], c: [] }, res = [], prop = null;

  el.appendChild(h('style', { text:
    '.svb svg{display:block;max-width:100%;height:auto}.svb .cell{cursor:pointer;outline:none}.svb .cell rect.hit{fill:transparent}.svb .cell:hover rect.hit{fill:var(--accent-bg);opacity:.6}' +
    '.svb .cell:focus-visible rect.hit{stroke:var(--accent);stroke-width:2.5}.svb .nm{font:700 14px var(--mono);fill:var(--ink);text-anchor:end;dominant-baseline:central}' +
    '.svb .no{font:11.5px var(--mono);fill:var(--ink3);text-anchor:middle;dominant-baseline:central}.svb .tx{font:12.5px var(--font);fill:var(--ink2);text-anchor:end;dominant-baseline:central}' +
    '.svb .say{font:700 13px var(--font);text-anchor:middle;dominant-baseline:central}.svb .grid{stroke:var(--line2)}' +
    '.svb .legend{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:13.5px;color:var(--ink2)}.svb .legend i{font-style:normal;font-weight:700;margin-right:5px}' }));
  var sel = h('select', { 'aria-label': '现成的性质', onchange: function () { load(+sel.value); } }, PRE.map(function (p, i) { return h('option', { value: i, text: p[0] }); }));
  var inp = h('input', { type: 'text', spellcheck: 'false', autocomplete: 'off', style: 'width:350px', 'aria-label': '性质', oninput: function () { note.textContent = ''; run(); } });
  var note = h('div', { class: 'wnote' }), sum = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'font-weight:650;color:var(--ink)' }), warn = h('div', { class: 'hint' });
  el.appendChild(h('div', { class: 'wrow' }, [h('label', null, ['例子', sel]), h('label', null, ['性质', inp])]));
  el.appendChild(note);
  var stage = h('div', { class: 'svb' });
  el.appendChild(stage);
  el.appendChild(sum);
  el.appendChild(warn);
  el.appendChild(h('div', { class: 'svb' }, [h('div', { class: 'legend' }, [
    h('span', null, [h('i', { style: 'color:var(--mem)', text: '✓' }), '成立']), h('span', null, [h('i', { style: 'color:var(--hot)', text: '✗' }), '失败，仿真器在这个周期报错']),
    h('span', null, [h('i', { style: 'color:var(--gold)', text: '…' }), '波形放完了还没有结论']), h('span', null, [h('i', { style: 'color:var(--ink3)', text: '·' }), '空洞：前件不成立，什么也没查'])])]));
  el.appendChild(h('div', { class: 'wrow' }, [
    h('button', { type: 'button', class: 'b', text: '随机波形', onclick: function () { ['a', 'b', 'c'].forEach(function (s) { for (var i = 1; i < N; i++) tr[s][i] = Math.random() < 0.4 ? 1 : 0; }); note.textContent = ''; run(); } }),
    h('button', { type: 'button', class: 'b', text: '全部清成 0', onclick: function () { ['a', 'b', 'c'].forEach(function (s) { for (var i = 0; i < N; i++) tr[s][i] = 0; }); run(); } }),
    h('span', { class: 'hint', text: '点波形上的格子改 0 和 1（方向键移动，空格翻转）。能写：! && || $rose $fell $stable $past，##n ##[m:n] [*n]，|-> |=> until not or and' })]));

  function load(i) {
    var p = PRE[i];
    ['a', 'b', 'c'].forEach(function (s, k) { tr[s] = p[3 + k].split('').map(Number); });
    sel.value = i; inp.value = p[1]; note.textContent = p[2];
    run();
  }

  function run() {
    try { prop = M.parse(inp.value); inp.style.borderColor = ''; } catch (e) {
      sum.textContent = '看不懂这条性质：' + e.message; warn.textContent = ''; inp.style.borderColor = 'var(--hot)'; prop = null; res = [];
      draw(); return;
    }
    res = M.run(prop, tr, N);
    var n = { pass: 0, fail: 0, vac: 0, pend: 0 }, at = [];
    res.forEach(function (r) { n[r.v]++; if (r.v === 'fail' && at.indexOf(r.t) < 0) at.push(r.t); });
    at.sort(function (a, b) { return a - b; });
    sum.textContent = n.pass + n.fail + n.pend === 0 ? '16 次检查全部是空洞的：这条断言不会报错，可是它也没有查到任何东西。'
      : '成立 ' + n.pass + ' 次，失败 ' + n.fail + ' 次，没有结论 ' + n.pend + ' 次，空洞 ' + n.vac + ' 次。' + (at.length ? '仿真器会在第 ' + at.join('、') + ' 个周期报错。' : '');
    var bad = M.unsafe(prop);
    warn.textContent = bad ? '注意：' + bad + '，Verilator 5.055 收下它，算出来的结果却不对。这里显示的是按语言标准应有的结果。' : '';
    draw();
  }

  function flip(s, i) { tr[s][i] ^= 1; run(); cells[s][i].focus(); }
  function keys(e, s, i) {
    var S = ['a', 'b', 'c'], d = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[e.key];
    if (d) { e.preventDefault(); cells[S[(S.indexOf(s) + d[0] + 3) % 3]][(i + d[1] + N) % N].focus(); }
    else if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); flip(s, i); }
  }

  function draw() {
    /* 起头的周期相互重叠的检查放在不同的行上 */
    var lanes = [], put = [];
    res.forEach(function (r, i) {
      if (r.v === 'vac') return;
      var end = r.t === null ? N - 1 : r.t, k = 0;
      while (lanes[k] !== undefined && lanes[k] >= i) k++;
      lanes[k] = end; put.push([i, end, k, r.v]);
    });
    var top = 30, yb = top + 3 * ROW + 22, H = yb + Math.max(1, lanes.length) * 24 + 10, W = X0 + N * CW + 8;
    var svg = h('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'group', 'aria-label': '波形和每一次检查的结论' });
    for (var i = 0; i < N; i++) {
      svg.appendChild(h('text', { class: 'no', x: X0 + (i + .5) * CW, y: 14, text: i }));
      svg.appendChild(h('line', { class: 'grid', x1: X0 + i * CW, x2: X0 + i * CW, y1: 24, y2: H - 6 }));
    }
    svg.appendChild(h('text', { class: 'tx', x: X0 - 10, y: 14, text: '周期' }));
    ['a', 'b', 'c'].forEach(function (s, r) {
      var y = top + r * ROW, hi = y + 6, lo = y + ROW - 7, d = '';
      svg.appendChild(h('text', { class: 'nm', x: X0 - 10, y: y + ROW / 2, text: s }));
      for (var i = 0; i < N; i++) {
        var x = X0 + i * CW, yy = tr[s][i] ? hi : lo;
        if (tr[s][i]) svg.appendChild(h('rect', { x: x, y: hi, width: CW, height: lo - hi, style: 'fill:var(--data-bg)' }));
        d += (i ? 'V' + yy : 'M' + x + ',' + yy) + 'H' + (x + CW);
      }
      svg.appendChild(h('path', { d: d, style: 'fill:none;stroke:var(--data);stroke-width:2' }));
      for (var k = 0; k < N; k++) (function (i) {
        var c = h('g', { class: 'cell', tabindex: r + i ? '-1' : '0', role: 'button', 'aria-label': '第 ' + i + ' 个周期 ' + s + ' = ' + tr[s][i], onclick: function () { flip(s, i); }, onkeydown: function (e) { keys(e, s, i); } },
          [h('rect', { class: 'hit', x: X0 + i * CW + 1, y: y + 1, width: CW - 2, height: ROW - 2, rx: 4 })]);
        cells[s][i] = c; svg.appendChild(c);
      })(k);
    });
    svg.appendChild(h('text', { class: 'tx', x: X0 - 10, y: yb, text: '检查' }));
    res.forEach(function (r, i) { if (r.v === 'vac') svg.appendChild(h('circle', { cx: X0 + (i + .5) * CW, cy: yb - 14, r: 2, style: 'fill:var(--ink3)' })); });
    put.forEach(function (p) {
      var role = { pass: 'mem', fail: 'hot', pend: 'gold' }[p[3]], y = yb + p[2] * 24, x1 = X0 + (p[0] + .5) * CW, x2 = X0 + (p[1] + .5) * CW;
      var r = res[p[0]], say = '第 ' + p[0] + ' 个周期起头，' + (p[3] === 'pend' ? '到最后还没有结论' : '第 ' + r.t + ' 个周期' + (p[3] === 'pass' ? '成立' : '失败'));
      var g = h('g', { 'data-tip': say }, [h('path', { d: 'M' + x1 + ',' + y + 'H' + Math.max(x2, x1 + .1), style: 'stroke:var(--' + role + ');stroke-width:3;stroke-linecap:round;fill:none' + (p[3] === 'pend' ? ';stroke-dasharray:2 6' : '') }),
        h('circle', { cx: x1, cy: y, r: 4, style: 'fill:var(--' + role + ')' }), h('circle', { cx: x2, cy: y, r: 9.5, style: 'fill:var(--' + role + '-bg);stroke:var(--' + role + ');stroke-width:1.5' }),
        h('text', { class: 'say', x: x2, y: y + .5, style: 'fill:var(--' + role + ')', text: { pass: '✓', fail: '✗', pend: '…' }[p[3]] })]);
      svg.appendChild(g);
    });
    stage.innerHTML = ''; stage.appendChild(svg);
  }
  load(Math.max(0, PRE.map(function (p) { return p[0]; }).indexOf(args.preset || '限期之内')));
};

window.LAB_WIDGETS.svabench.model = (function () {
  var INF = 1e9, WORDS = { or: 1, and: 1, not: 1, until: 1, until_with: 1, throughout: 1, intersect: 1, first_match: 1 };

  /* ── 序列。每个节点有一个 key，后续集合用 key 去重 ── */
  function S(k, a, b, lo, hi) { return { k: k, a: a, b: b, lo: lo || 0, hi: hi || 0, key: k + '[' + (a ? a.key || JSON.stringify(a) : '-') + '|' + (b ? b.key : '-') + '|' + (lo || 0) + ',' + (hi || 0) + ']' }; }
  function add(m, s) { m[s.key] = s; }
  function all(m) { return Object.keys(m).map(function (k) { return m[k]; }); }
  /* 返回 [这个周期匹配完了吗, 从下一个周期接着匹配的后续集合] */
  function step(s, ev, t) {
    var rest = {}, done = false, A, B;
    if (s.k === 'bool') return [ev(s.a, t), rest];
    if (s.k === 'wait') {
      if (s.lo === 0) { A = step(s.a, ev, t); done = A[0]; all(A[1]).forEach(function (x) { add(rest, x); }); }
      if (s.hi > 0) add(rest, S('wait', s.a, null, Math.max(0, s.lo - 1), s.hi >= INF ? s.hi : s.hi - 1));
      return [done, rest];
    }
    if (s.k === 'cat') {
      A = step(s.a, ev, t);
      all(A[1]).forEach(function (r) { add(rest, S('cat', r, s.b, s.lo, s.hi)); });
      if (A[0]) {
        if (s.lo === 0) { B = step(s.b, ev, t); done = B[0]; all(B[1]).forEach(function (x) { add(rest, x); }); }
        if (s.hi > 0) add(rest, S('wait', s.b, null, Math.max(1, s.lo) - 1, s.hi >= INF ? s.hi : s.hi - 1));
      }
      return [done, rest];
    }
    if (s.k === 'or') {
      A = step(s.a, ev, t); B = step(s.b, ev, t);
      all(A[1]).concat(all(B[1])).forEach(function (x) { add(rest, x); });
      return [A[0] || B[0], rest];
    }
    if (s.k === 'and') {                              /* 一边先匹配完，就用 null 记着，等另一边 */
      A = s.a ? step(s.a, ev, t) : [true, {}]; B = s.b ? step(s.b, ev, t) : [true, {}];
      all(A[1]).forEach(function (x) { all(B[1]).forEach(function (y) { add(rest, S('and', x, y)); }); });
      if (A[0]) all(B[1]).forEach(function (y) { add(rest, S('and', null, y)); });
      if (B[0]) all(A[1]).forEach(function (x) { add(rest, S('and', x, null)); });
      return [A[0] && B[0], rest];
    }
    if (s.k === 'intersect') {
      A = step(s.a, ev, t); B = step(s.b, ev, t);
      all(A[1]).forEach(function (x) { all(B[1]).forEach(function (y) { add(rest, S('intersect', x, y)); }); });
      return [A[0] && B[0], rest];
    }
    if (s.k === 'rep') {                              /* a[*lo:$]，lo ≥ 1 */
      A = step(s.a, ev, t);
      var nxt = S('rep', s.a, null, Math.max(1, s.lo - 1));
      all(A[1]).forEach(function (x) { add(rest, S('cat', x, nxt, 1, 1)); if (s.lo <= 1) add(rest, x); });
      if (A[0]) add(rest, nxt);
      return [A[0] && s.lo <= 1, rest];
    }
    /* first：匹配一次就停 */
    var any = false;
    s.a.list.forEach(function (x) { var r = step(x, ev, t); any = any || r[0]; all(r[1]).forEach(function (y) { add(rest, y); }); });
    if (any) return [true, {}];
    var left = all(rest), out = {};
    if (left.length) add(out, first(left));
    return [false, out];
  }
  function first(list) { return S('first', { list: list, key: '{' + list.map(function (x) { return x.key; }).sort().join() + '}' }); }
  function repeat(s, lo, hi) {
    if (hi >= INF) return S('rep', s, null, lo);
    var out = null;
    for (var n = lo; n <= hi; n++) { var one = s; for (var i = 1; i < n; i++) one = S('cat', one, s, 1, 1); out = out ? S('or', out, one) : one; }
    return out;
  }
  function goto_(b, n) {
    var yes = S('bool', b), one = S('or', yes, S('cat', S('rep', S('bool', ['!', b]), null, 1), yes, 1, 1)), out = one;
    for (var i = 1; i < n; i++) out = S('cat', out, one, 1, 1);
    return out;
  }

  /* ── 解析 ── */
  function parse(text) {
    var re = /\s*(\$rose|\$fell|\$stable|\$changed|\$past|\|->|\|=>|##|&&|\|\||\[\*|\[->|\d+'b[01]+|\d+|[A-Za-z_]\w*|[!()\[\],:$]|\S)/g, T = [], m, i = 0;
    while ((m = re.exec(text))) T.push(m[1]);
    if (!T.length) throw new Error('还什么都没有写');
    function fail(s) { throw new Error(s); }
    function eat(x) { var v = T[i]; if (x && v !== x) fail(v === undefined ? '写到一半就没有了，这里应当是 ' + x : '这里应当是 ' + x + '，却是 ' + v); i++; return v; }
    function num() { var v = eat(); if (!/^\d+$/.test(v || '')) fail('这里应当是一个数，却是 ' + (v || '（没有了）')); if (+v > 15) fail('这里只有 16 个周期，' + v + ' 太大了'); return +v; }
    function range() {                                /* 已经吃掉左括号 */
      var lo = num(), hi = lo;
      if (T[i] === ':') { i++; if (T[i] === '$') { i++; hi = INF; } else hi = num(); }
      eat(']');
      if (hi < lo) fail('范围写反了：[' + lo + ':' + hi + ']');
      return [lo, hi];
    }
    function propty() {
      if (T[i] === 'not') { i++; return ['not', propty()]; }
      var s = seq(), op = T[i];
      if (op === '|->' || op === '|=>') { i++; return ['imp', s, op === '|->' ? 0 : 1, propty()]; }
      if (op === 'until' || op === 'until_with') { i++; return [op, s, seq()]; }
      return ['seq', s];
    }
    function level(op, next) { return function () { var s = next(); while (T[i] === op) { i++; s = S(op, s, next()); } return s; }; }
    function thr() {
      var s = cat();
      if (T[i] === 'throughout') { i++; var r = thr(); if (s.k !== 'bool') fail('throughout 左边只能是一个条件'); return S('intersect', S('rep', s, null, 1), r); }
      return s;
    }
    var inter = level('intersect', thr), and = level('and', inter), seq = level('or', and);
    function delay() { eat('##'); if (T[i] === '[') { i++; return range(); } var n = num(); return [n, n]; }
    function cat() {
      var s, d;
      if (T[i] === '##') { d = delay(); s = S('wait', rep(), null, d[0], d[1]); } else s = rep();
      while (T[i] === '##') { d = delay(); s = S('cat', s, rep(), d[0], d[1]); }
      return s;
    }
    function rep() {
      var s, save = i;
      if (T[i] === 'first_match') { i++; eat('('); s = seq(); eat(')'); s = first([s]); }
      else {
        try { s = S('bool', orr()); if (T[i] === ')' && depth(save, i) < 0) { /* 多出来的右括号留给外层 */ } } catch (e) {
          if (T[save] !== '(') throw e;
          i = save; eat('('); s = seq(); eat(')');
        }
      }
      while (T[i] === '[*' || T[i] === '[->') {
        var op = eat(), r = range();
        if (op === '[*') { if (!r[0]) fail('这里的重复次数至少是 1'); s = repeat(s, r[0], r[1]); } else { if (s.k !== 'bool') fail('[->n] 左边只能是一个条件'); s = goto_(s.a, r[0]); }
      }
      return s;
    }
    function depth(a, b) { var d = 0; for (var k = a; k < b; k++) d += T[k] === '(' ? 1 : T[k] === ')' ? -1 : 0; return d; }
    function orr() { var x = andd(); while (T[i] === '||') { i++; x = ['||', x, andd()]; } return x; }
    function andd() { var x = nott(); while (T[i] === '&&') { i++; x = ['&&', x, nott()]; } return x; }
    function nott() {
      var v = T[i];
      if (v === '!') { i++; return ['!', nott()]; }
      if (v === '(') { i++; var x = orr(); eat(')'); return x; }
      if (/^\$(rose|fell|stable|changed|past)$/.test(v || '')) {
        i++; eat('('); var e = orr(), n = 1;
        if (v === '$past' && T[i] === ',') { i++; n = num(); }
        eat(')'); return [v, e, n];
      }
      if (v === '1' || v === "1'b1" || v === '0' || v === "1'b0") { i++; return ['const', v === '1' || v === "1'b1"]; }
      if (/^[abc]$/.test(v || '')) { i++; return ['sig', v]; }
      if (v === undefined) fail('写到一半就没有了');
      if (WORDS[v] || !/^[A-Za-z_]/.test(v)) fail('“' + v + '”不该出现在这里');
      fail('这里只有 a、b、c 三根信号，没有 ' + v);
    }
    var p = propty();
    if (i < T.length) fail('“' + T[i] + '”之前就该结束了');
    return p;
  }

  /* ── 求值。波形开始之前都当作 0 ── */
  function run(p, tr, n) {
    function ev(e, t) {
      switch (e[0]) {
        case 'sig': return t >= 0 && !!tr[e[1]][t];
        case 'const': return e[1];
        case '!': return !ev(e[1], t);
        case '&&': return ev(e[1], t) && ev(e[2], t);
        case '||': return ev(e[1], t) || ev(e[2], t);
      }
      var now = ev(e[1], t), was = t - e[2] >= 0 ? ev(e[1], t - e[2]) : false;
      return { $rose: now && !was, $fell: was && !now, $stable: now === was, $changed: now !== was, $past: was }[e[0]];
    }
    function ends(s, t0) {                            /* [所有匹配完的周期, 没有后续可走的那个周期（走到头还有就是 null）] */
      var cur = [s], out = [];
      for (var t = t0; t < n; t++) {
        var nxt = {}, hit = false;
        cur.forEach(function (x) { var r = step(x, ev, t); hit = hit || r[0]; all(r[1]).forEach(function (y) { add(nxt, y); }); });
        if (hit) out.push(t);
        cur = all(nxt);
        if (!cur.length) return [out, t];
      }
      return [out, null];
    }
    function check(q, t0) {
      var r, t;
      if (t0 >= n) return { v: 'pend', t: null };
      if (q[0] === 'seq') { r = ends(q[1], t0); return r[0].length ? { v: 'pass', t: r[0][0] } : r[1] !== null ? { v: 'fail', t: r[1] } : { v: 'pend', t: null }; }
      if (q[0] === 'not') { r = check(q[1], t0); return { v: { pass: 'fail', vac: 'fail', fail: 'pass', pend: 'pend' }[r.v], t: r.t }; }
      if (q[0] === 'imp') {
        r = ends(q[1], t0);
        if (!r[0].length) return r[1] !== null ? { v: 'vac', t: r[1] } : { v: 'pend', t: null };
        var rs = r[0].map(function (e) { return check(q[3], e + q[2]); }), bad = rs.filter(function (x) { return x.v === 'fail'; });
        if (bad.length) return { v: 'fail', t: Math.min.apply(null, bad.map(function (x) { return x.t; })) };
        if (r[1] === null || rs.some(function (x) { return x.v === 'pend'; })) return { v: 'pend', t: null };
        return { v: 'pass', t: Math.max.apply(null, rs.map(function (x) { return x.t; })) };
      }
      for (t = t0; t < n; t++) {                      /* until、until_with */
        var a = step(q[1], ev, t)[0], b = step(q[2], ev, t)[0];
        if (q[0] === 'until' && b) return { v: 'pass', t: t };
        if (!a) return { v: 'fail', t: t };
        if (b) return { v: 'pass', t: t };
      }
      return { v: 'pend', t: null };
    }
    var out = [];
    for (var t = 0; t < n; t++) out.push(check(p, t));
    return out;
  }

  /* ── Verilator 会算错的几类写法（labs/sva 的 make audit 实测），返回一句说明或空串 ── */
  function unsafe(p) {
    function has(s, f) { return !!s && typeof s === 'object' && !(s instanceof Array) && (f(s) || has(s.a, f) || has(s.b, f) || (s.a && s.a.list || []).some(function (x) { return has(x, f); })); }
    function isGoto(s) { return s.k === 'rep' && s.a.k === 'bool' && s.a.a[0] === '!' && s.lo === 1; }
    function ranged(s) { return (s.k === 'cat' || s.k === 'wait') && s.hi !== s.lo; }
    function steps(s) { return s.k === 'cat' ? steps(s.a) + steps(s.b) : 1; }
    function longer(s) { return has(s, function (x) { return x.k === 'cat' || x.k === 'wait'; }); }
    function look(q, ante, inner) {                   /* not 只有写在最外层、后面有三步以上时才算错；放在 |=> 后面是对的 */
      if (q[0] === 'imp') return look(['seq', q[1]], true, true) || look(q[3], false, true);
      if (q[0] === 'not') return q[1][0] === 'seq' && steps(q[1][1]) > 2 && !isRep(q[1][1]) && !inner ?'整条就是 not，而且后面的序列有三步以上' : look(q[1], false, true);
      if (q[0] !== 'seq') return '';
      if (has(q[1], isGoto)) return '用到了 [->n]';
      if (ante) return has(q[1], ranged) ? '前件里有范围' : '';
      if (has(q[1], function (s) { return (s.k === 'or' || s.k === 'and') && (longer(s.a) || longer(s.b)) && !s.rep; })) return '后件里用 or / and 连接两段序列，或者 [*m:n] 后面还接着别的';
      return '';
    }
    var u = look(p, false);
    /* a[*m:n] 单独放在最后是对的：它在内部也是一个 or，这里放过 */
    if (/^后件/.test(u) && p[0] === 'imp' && p[3][0] === 'seq' && isRep(p[3][1])) return '';
    return u;
  }
  function isRep(s) { return s.k === 'or' ? isRep(s.a) && isRep(s.b) : s.k === 'cat' ? s.lo === 1 && s.hi === 1 && isRep(s.a) && isRep(s.b) && last(s).key === firstOf(s).key : s.k === 'bool'; }
  function last(s) { return s.k === 'cat' ? last(s.b) : s; }
  function firstOf(s) { return s.k === 'cat' ? firstOf(s.a) : s; }
  return { parse: parse, run: run, unsafe: unsafe };
})();
