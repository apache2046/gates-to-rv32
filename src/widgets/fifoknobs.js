/* 拧旋钮：在浏览器里跑 labs/testbench/tb_random.sv 的同一套激励（同一个 xorshift、同样的次序），看队列的占用分布和功能覆盖。
   同一组旋钮，这里的数和 make random 打印出来的一样；下面给出对应的命令。 */
window.LAB_WIDGETS.fifoknobs = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.fifoknobs.model;
  var o = { push: +(args.push || 50), pop: +(args.pop || 75), seed: 1, n: 2000, mix: false, flags: false, reset: false, dut: 'good' };

  el.appendChild(h('style', { text:
    '.fk-hist{display:grid;grid-template-columns:repeat(17,minmax(0,1fr));gap:4px;height:150px;align-items:end;border-bottom:1.5px solid var(--line);margin:14px 0 0}' +
    '.fk-hist i{display:block;background:var(--comb);border-radius:4px 4px 0 0;min-height:0;font-style:normal}.fk-hist i.zero{height:3px!important;background:var(--hot);border-radius:2px}' +
    '.fk-ax{display:grid;grid-template-columns:repeat(17,minmax(0,1fr));gap:4px;font:500 11.5px/1.7 var(--mono);color:var(--ink3);text-align:center}' +
    '.fk-bins{display:grid;grid-template-columns:repeat(auto-fill,minmax(196px,1fr));gap:4px 12px;margin:8px 0 0;font-size:13.2px;line-height:1.6}.fk-bins span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
    '.fk-bins .no{color:var(--hot);font-weight:650}.fk-bins b{display:inline-block;width:1.3em;font-weight:700}' +
    '.fk-out{margin:12px 0 0;padding:8px 12px;border-radius:8px;border:1.4px solid var(--mem);background:var(--mem-bg);font:600 13px/1.65 var(--mono);overflow-wrap:anywhere}.fk-out.bad{border-color:var(--hot);background:var(--hot-bg)}' +
    '.fk-cmd{font:500 12.6px/1.6 var(--mono);color:var(--ink2);margin:6px 0 0;overflow-wrap:anywhere}.fk-row{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;margin-top:8px}' +
    '.fk-row label{display:inline-flex;gap:7px;align-items:center;font-size:14px}.fk-row input[type=range]{width:140px}.fk-row output{font:650 13.5px/1 var(--mono);min-width:3.4em}' }));

  function slider(key, text) {
    var out = h('output', { text: o[key] + ' %' }), inp = h('input', { type: 'range', min: 0, max: 100, step: 5, value: o[key], 'aria-label': text });
    inp.addEventListener('input', function () { o[key] = +inp.value; out.textContent = o[key] + ' %'; draw(); });
    var lab = h('label', null, [text, inp, out]);
    lab.inp = inp;
    return lab;
  }
  function check(key, text) {
    var inp = h('input', { type: 'checkbox' });
    inp.addEventListener('change', function () { o[key] = inp.checked; draw(); });
    return h('label', null, [inp, text]);
  }
  function pick(key, text, list) {
    var sel = h('select', { 'aria-label': text }, list.map(function (v) { return h('option', { value: v[0], text: v[1] }); }));
    sel.value = o[key];
    sel.addEventListener('change', function () { o[key] = isNaN(+sel.value) ? sel.value : +sel.value; draw(); });
    return h('label', null, [text, sel]);
  }
  var a = slider('push', '写'), b = slider('pop', '读');
  el.appendChild(h('div', { class: 'fk-row' }, [a, b, check('mix', '+mix：概率也随机'), check('reset', '+reset：中途复位')]));
  el.appendChild(h('div', { class: 'fk-row' }, [
    pick('dut', '被测的 FIFO', [['good', '正确的'], ['lap', '错误 A'], ['full32', '错误 B'], ['push', '错误 C'], ['elseif', '错误 D']]),
    check('flags', '+flags：连标志一起核对'),
    pick('seed', '种子', [1, 2, 3, 4, 5, 6, 7, 8].map(function (s) { return [s, String(s)]; })),
    pick('n', '周期数', [[200, '200'], [2000, '2000'], [20000, '20000']])]));
  var hist = h('div', { class: 'fk-hist', role: 'img' }), ax = h('div', { class: 'fk-ax' }), cap = h('div', { class: 'hint', style: 'text-align:center' });
  for (var k = 0; k <= 16; k++) ax.appendChild(h('span', { text: String(k) }));
  var title = h('h5', { style: 'margin:14px 0 0;font-size:13.5px' }), bins = h('div', { class: 'fk-bins' }), out = h('div', { class: 'fk-out', 'aria-live': 'polite' }), cmd = h('div', { class: 'fk-cmd' });
  [hist, ax, cap, title, bins, out, cmd].forEach(function (x) { el.appendChild(x); });

  function draw() {
    a.inp.disabled = b.inp.disabled = o.mix;
    var r = M.run(o), top = Math.max.apply(null, r.hist);
    hist.innerHTML = '';
    r.hist.forEach(function (n, i) { hist.appendChild(h('i', { class: n ? '' : 'zero', style: 'height:' + Math.max(n ? 2 : 0, 100 * n / top) + '%', title: i + ' 个：' + n + ' 个周期' })); });
    hist.setAttribute('aria-label', '队列占用分布：' + r.hist.map(function (n, i) { return i + ' 个 ' + n + ' 个周期'; }).join('，'));
    cap.textContent = '横轴：队列里有几个数据；柱高：停在那里的周期数。最高的一根是 ' + top + ' 个周期，红线表示从来没有到过';
    title.textContent = '功能覆盖 ' + r.covered + ' / 20';
    bins.innerHTML = '';
    M.names.forEach(function (name, i) { bins.appendChild(h('span', { class: r.hits[i] ? '' : 'no', title: name + '：' + r.hits[i] + ' 次' }, [h('b', { text: r.hits[i] ? '✓' : '✗' }), name])); });
    out.className = 'fk-out' + (r.fail ? ' bad' : '');
    out.textContent = r.line;
    cmd.textContent = '对应的命令：' + M.command(o);
  }
  draw();
};

/* tb_random.sv 加 fifo_cov.sv 的逐周期翻版，和仿真逐项对过（tools/tests/test_models.py） */
window.LAB_WIDGETS.fifoknobs.model = (function () {
  var DEPTH = 16, NAMES = ['占用：空', '占用：只剩 1 个', '占用：中间', '占用：差 1 个满', '占用：满', '动作：只写', '动作：只读', '动作：又写又读', '动作：都不动',
    '被挡：满了还想写', '被挡：空了还想读', '角落：满，读走一个', '角落：空，写入一个', '角落：只剩 1 个，又写又读', '角落：差 1 个满，又写又读',
    '绕圈：满，读指针在偶数圈', '绕圈：满，读指针在奇数圈', '绕圈：空，读指针在偶数圈', '绕圈：空，读指针在奇数圈', '复位：队列里还有数据'];
  function hex(v) { return ('0' + v.toString(16)).slice(-2); }
  function run(o) {
    var rng = Math.imul(0x9E3779B9, o.seed + 1) >>> 0;
    function rnd() { rng = (rng ^ (rng << 13)) >>> 0; rng = (rng ^ (rng >>> 17)) >>> 0; rng = (rng ^ (rng << 5)) >>> 0; return rng; }
    var pPush = o.push, pPop = o.pop, inV = false, inD = 0, outR = false, rst = false;                       // 激励
    var wr = 0, rd = 0, mem = new Array(DEPTH).fill(null);                                                   // 被测的 FIFO
    var model = [], pushes = 0, pops = 0, fail = null, t = 25;                                               // scoreboard；t 是上升沿的时刻
    var hits = new Array(20).fill(0), first = new Array(20).fill(0), hist = new Array(DEPTH + 1).fill(0), cyc = 0, level = 0, gone = 0;    // 功能覆盖
    function bad(why) { if (!fail) fail = { t: t, why: why }; }
    function see(i, yes) { if (yes) { if (!hits[i]) first[i] = cyc; hits[i]++; } }
    function edge() {
      var wa = wr & 15, ra = rd & 15, empty = wr === rd;
      var full = o.dut === 'lap' ? wa === ra && wr > 15 && rd < 16 : o.dut === 'full32' ? wr === rd + DEPTH : wa === ra && (wr >> 4) !== (rd >> 4);
      var inR = !full, outV = !empty, outD = mem[ra], took = inV && inR, gave = outV && outR;
      see(19, rst && level > 0);
      if (rst) { level = 0; gone = 0; model = []; } else {
        var odd = Math.floor(gone / DEPTH) % 2 === 1;
        cyc++;
        if (level <= DEPTH) hist[level]++;
        [level === 0, level === 1, level > 1 && level < DEPTH - 1, level === DEPTH - 1, level === DEPTH, took && !gave, gave && !took, took && gave, !took && !gave,
          inV && !inR, outR && !outV, level === DEPTH && gave, level === 0 && took, level === 1 && took && gave, level === DEPTH - 1 && took && gave,
          level === DEPTH && !odd, level === DEPTH && odd, level === 0 && !odd, level === 0 && odd].forEach(function (yes, i) { see(i, yes); });
        level += (took ? 1 : 0) - (gave ? 1 : 0);
        gone += gave ? 1 : 0;
        if (o.flags && inR !== model.length < DEPTH) bad('in_ready 是 ' + (inR ? 1 : 0) + '，可是队列里有 ' + model.length + ' 个');
        if (o.flags && outV !== model.length > 0) bad('out_valid 是 ' + (outV ? 1 : 0) + '，可是队列里有 ' + model.length + ' 个');
        if (gave) {
          pops++;
          if (!model.length) bad('第 ' + pops + ' 次读出 ' + (outD === null ? 'xx' : hex(outD)) + '，可是队列应当是空的');
          else { var want = model.shift(); if (outD !== want) bad('第 ' + pops + ' 次读出 ' + (outD === null ? 'xx' : hex(outD)) + '，应当是 ' + hex(want)); }
        }
        if (took) { pushes++; model.push(inD); }
      }
      var push = o.dut === 'push' ? inV : took, pop = gave;                                                   // 时钟沿：FIFO 更新自己
      if (push) mem[wa] = inD;
      if (rst) { wr = 0; rd = 0; } else {
        if (push) wr = (wr + 1) & 31;
        if (pop && !(o.dut === 'elseif' && push)) rd = (rd + 1) & 31;
      }
      t += 10;
    }
    function drive(i) {
      if (o.mix && i % 50 === 0) { pPush = 10 + 40 * (rnd() % 3); pPop = 10 + 40 * (rnd() % 3); }
      inV = rnd() % 100 < pPush;
      inD = rnd() & 255;
      outR = rnd() % 100 < pPop;
      rst = !!o.reset && rnd() % 300 === 0;
    }
    edge();                                                                                                   // 复位撤掉之后，先空走一个周期
    for (var c = 0; c < o.n && !fail; c++) { if (c) edge(); drive(c); }
    edge();
    var covered = hits.filter(function (x) { return x; }).length;
    return { hist: hist, hits: hits, first: first, covered: covered, fail: fail,
      line: fail ? 'FAIL  random：' + fail.t + ' ns，' + fail.why
        : 'PASS  random：种子 ' + o.seed + '，' + c + ' 个周期，写入 ' + pushes + ' 个，读出 ' + pops + ' 个；功能覆盖 ' + covered + ' / 20' };
  }
  function command(o) {
    var plus = [];
    if (o.mix) plus.push('+mix'); else { if (o.push !== 50) plus.push('+push=' + o.push); if (o.pop !== 75) plus.push('+pop=' + o.pop); }
    if (o.flags) plus.push('+flags');
    if (o.reset) plus.push('+reset');
    if (o.seed !== 1) plus.push('+seed=' + o.seed);
    if (o.n !== 2000) plus.push('+n=' + o.n);
    return 'make random' + (o.dut === 'good' ? '' : ' DUT=bugs/fifo_' + o.dut + '.sv') + (plus.length ? ' PLUS="' + plus.join(' ') + '"' : '');
  }
  return { run: run, command: command, names: NAMES };
})();
