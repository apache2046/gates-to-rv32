/* 一步一步走存储器测试：八个格子，挑一种毛病、挑坏的格子和它的邻居，看哪一次读抓住它。
   存储器的模型照着 asic/dft/ram_bad.sv 写，四张表照着 march_table.sv 写；抓住的种数和 make sim-march 的表对过。 */
(function () {
  'use strict';
  var N = 8;
  function two(a, b) { return [a, b]; }
  var ALGO = {
    all: { name: '全 0 全 1', els: [['up', ['w0']], ['up', ['r0']], ['up', ['w1']], ['up', ['r1']]] },
    mats: { name: 'MATS+', els: [['up', ['w0']], ['up', two('r0', 'w1')], ['down', two('r1', 'w0')]] },
    march: { name: 'March C-', els: [['up', ['w0']], ['up', two('r0', 'w1')], ['up', two('r1', 'w0')], ['down', two('r0', 'w1')], ['down', two('r1', 'w0')], ['up', ['r0']]] }
  };
  // 编号和 ram_bad.sv 的 kind 一致；第三项：和邻居有没有关系
  var KINDS = [[0, '好的存储器', 0], [1, '固定为 0', 0], [2, '固定为 1', 0], [3, '升不上去：0 写成 1 写不进', 0], [4, '降不下来：1 写成 0 写不进', 0], [13, '译码器：访问它，到的却是邻居', 1], [14, '译码器：写它，邻居也被写了', 1],
    [5, '邻居从 0 变 1 时，它取反', 1], [6, '邻居从 1 变 0 时，它取反', 1], [7, '邻居从 0 变 1 时，它变成 0', 1], [11, '邻居是 1 时，它被按成 0', 1], [12, '邻居是 0 时，它被按成 1', 1]];
  var M = {
    ALGO: ALGO, KINDS: KINDS, N: N,
    /* fill：上电时偶数格是 fill 的第 0 位，奇数格是第 1 位 */
    start: function (algo, kind, v, g, fill) {
      var s = { algo: algo, kind: kind, v: v, g: g, mem: [], el: 0, k: 0, op: 0, done: false, caught: null, ops: 0 };
      for (var i = 0; i < N; i++) s.mem.push(fill >> (i % 2) & 1);
      hold(s);
      return s;
    },
    /* 做一次读或写，返回 {addr, op, got}；第一次读错时记下 caught */
    step: function (s) {
      var els = ALGO[s.algo].els, el = els[s.el], op = el[1][s.op], addr = el[0] === 'down' ? N - 1 - s.k : s.k, r = { addr: addr, op: op, line: s.el, got: null, wrong: false };
      var at = s.kind === 13 && addr === s.v ? s.g : addr, bit = +op[1], was = s.mem[at];
      if (op[0] === 'w') {
        var flips = at === s.g && was !== bit;
        if (s.kind === 3 && at === s.v && !was && bit) s.mem[at] = 0;
        else if (s.kind === 4 && at === s.v && was && !bit) s.mem[at] = 1;
        else s.mem[at] = bit;
        if (s.kind === 14 && addr === s.v) s.mem[s.g] = bit;
        if (flips && bit) { if (s.kind === 5) s.mem[s.v] ^= 1; if (s.kind === 7) s.mem[s.v] = 0; if (s.kind === 8) s.mem[s.v] = 1; }
        if (flips && !bit) { if (s.kind === 6) s.mem[s.v] ^= 1; if (s.kind === 9) s.mem[s.v] = 0; if (s.kind === 10) s.mem[s.v] = 1; }
      }
      hold(s);
      s.ops++;
      if (op[0] === 'r') {
        r.got = s.mem[at];
        r.wrong = r.got !== bit;
        if (r.wrong && !s.caught) s.caught = r;
      }
      if (++s.op === el[1].length) { s.op = 0; if (++s.k === N) { s.k = 0; if (++s.el === els.length) s.done = true; } }
      return r;
    },
    caught: function (algo, kind, v, g, fill) { var s = M.start(algo, kind, v, g, fill); while (!s.done) M.step(s); return !!s.caught; }
  };
  function hold(s) {
    if (s.kind === 1) s.mem[s.v] = 0;
    if (s.kind === 2) s.mem[s.v] = 1;
    if (s.kind === 11 && s.mem[s.g]) s.mem[s.v] = 0;
    if (s.kind === 12 && !s.mem[s.g]) s.mem[s.v] = 1;
    if (s.kind === 15 && s.mem[s.g]) s.mem[s.v] = 1;
    if (s.kind === 16 && !s.mem[s.g]) s.mem[s.v] = 0;
  }

  function marchlab(el) {
    var h = window.LAB.h, algo = 'mats', kind = 6, v = 5, g = 3, s, last;      // MATS+ 会漏掉的一个例子
    var seg = h('span', { class: 'seg', role: 'group', 'aria-label': '用哪一张表' });
    Object.keys(ALGO).forEach(function (k) { seg.appendChild(h('button', { type: 'button', 'data-k': k, text: ALGO[k].name, onclick: function () { algo = k; reset(); } })); });
    var sel = h('select', { 'aria-label': '哪一种毛病', onchange: function () { kind = +sel.value; reset(); } }, KINDS.map(function (k) { return h('option', { value: k[0], text: k[1] }); }));
    function num(label, get, set) { var x = h('select', { 'aria-label': label, onchange: function () { set(+x.value); reset(); } }, [0, 1, 2, 3, 4, 5, 6, 7].map(function (i) { return h('option', { value: i, text: i + ' 号' }); })); x.show = function () { x.value = get(); }; return x; }
    var sv = num('坏的是几号格', function () { return v; }, function (x) { v = x; if (g === v) g = (v + 1) % N; }), sg = num('邻居是几号格', function () { return g; }, function (x) { g = x; if (g === v) v = (g + 1) % N; });
    var gl = h('label', {}, ['邻居', sg]);
    var cells = h('div', { class: 'bitrow', 'aria-label': '八个格子现在存着什么' }), lines = h('div', { class: 'tbl' }), note = h('div', { class: 'wnote', 'aria-live': 'polite', style: 'min-height:2.6em' });
    function btn(t, cls, fn) { return h('button', { type: 'button', class: 'b' + cls, text: t, onclick: fn }); }
    var b1 = btn('做一次读写', ' primary', function () { go(1); }), b2 = btn('走完这一行', '', function () { var l = s.el; do { last = M.step(s); } while (!s.done && s.el === l); paint(); }), b3 = btn('一直走到抓住或走完', '', function () { do { last = M.step(s); } while (!s.done && !last.wrong); paint(); });
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['毛病', sel]), h('label', {}, ['坏的格子', sv]), gl, h('label', {}, ['测试表', seg])]));
    el.appendChild(h('div', { class: 'wrow' }, [cells]));
    el.appendChild(note);
    el.appendChild(h('div', { class: 'wrow' }, [b1, b2, b3, btn('重来', '', function () { reset(); })]));
    el.appendChild(lines);
    function go(n) { while (n-- && !s.done) last = M.step(s); paint(); }
    function reset() { s = M.start(algo, kind, v, g, 1); last = null; paint(); }
    function paint() {
      var near = KINDS.filter(function (k) { return k[0] === kind; })[0][2];
      sel.value = kind; sv.show(); sg.show();
      sv.disabled = kind === 0; gl.style.visibility = near ? 'visible' : 'hidden';
      Array.prototype.forEach.call(seg.children, function (b) { var on = b.getAttribute('data-k') === algo; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
      b1.disabled = b2.disabled = b3.disabled = s.done;
      cells.textContent = '';
      s.mem.forEach(function (x, i) {
        var here = last && last.addr === i, bad = kind !== 0 && i === v, nb = near && i === g;
        cells.appendChild(h('div', { class: 'bitcell' }, [
          h('span', { style: 'display:grid;place-items:center;width:54px;height:46px;border-radius:9px;font:700 19px var(--mono);border:' + (here ? '3px solid ' + (last.wrong ? 'var(--hot)' : 'var(--accent)') : '1.5px solid var(--line)') + ';background:' + (bad ? 'var(--hot-bg)' : nb ? 'var(--gold-bg)' : 'var(--paper2)') + ';color:' + (x ? 'var(--ink)' : 'var(--ink3)'), text: String(x) }),
          h('small', { style: 'font-size:11.5px', text: i + (bad ? ' 坏的' : nb ? ' 邻居' : '') })]));
      });
      lines.textContent = '';
      var body = ALGO[algo].els.map(function (e, i) {
        var on = !s.done && i === s.el;
        return h('tr', { style: on ? 'background:var(--accent-bg)' : '' }, [h('td', { text: '第 ' + (i + 1) + ' 行' }), h('td', { text: e[0] === 'up' ? '从 0 号到 7 号' : '从 7 号到 0 号' }),
          h('td', {}, e[1].map(function (o, k) { return h('code', { style: 'margin-right:10px;' + (on && k === s.op ? 'background:var(--gold-bg);font-weight:700' : ''), text: o }); })),
          h('td', { text: s.caught && s.caught.line === i ? '在这一行抓住：读 ' + s.caught.addr + ' 号，应当是 ' + s.caught.op[1] + '，读到 ' + s.caught.got : i < s.el || s.done ? '走完了' : '' })]);
      });
      lines.appendChild(h('table', {}, [h('thead', {}, [h('tr', {}, ['', '方向', '每个格子上做什么', ''].map(function (t) { return h('th', { text: t }); }))]), h('tbody', {}, body)]));
      if (!last) note.textContent = '上电时里面是什么没人知道，这里假设是 1 和 0 相间。下一步：第 1 行，从 0 号格开始写 0。';
      else {
        var t = last.op[0] === 'w' ? '往 ' + last.addr + ' 号格写 ' + last.op[1] + '。' : '读 ' + last.addr + ' 号格：应当是 ' + last.op[1] + '，读到 ' + last.got + (last.wrong ? '。对不上，抓住了。' : '，对得上。');
        if (s.done) t += s.caught ? '　整张表走完，一共 ' + s.ops + ' 次读写，这块存储器被判成坏的。' : kind === 0 ? '　整张表走完，每一次读都对，放行。' : '　整张表走完，每一次读都对：这块坏的存储器漏过去了。';
        note.textContent = t;
      }
    }
    reset();
  }
  marchlab.model = M;
  window.LAB_WIDGETS.marchlab = marchlab;
})();
