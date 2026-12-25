/* 自己当一回处理器：左边是程序，右边一行一行填表（四个寄存器的新值、下一个 PC），每一行当场核对。
   标准答案来自部件 tinycpu 的模型（它和 labs/tinycpu 的电路逐周期对照过），程序来自 @gen tinycpu_data。 */
window.LAB_WIDGETS.tinypaper = function (el, args) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.tinycpu.model, D = JSON.parse(document.getElementById('tinycpu-data').textContent);
  var p = D.progs.filter(function (x) { return x.id === (args.prog || 'sum3'); })[0], rom = M.rom(M.assemble(p.text, D.isa)), size = M.assemble(p.text, D.isa).length;
  var steps = [], s = M.start(), w, k = 0, tries = 0;
  do { w = M.wires(s, rom); steps.push({ s: s, w: w, t: M.edge(s, w) }); s = steps[steps.length - 1].t; } while (s.pc !== steps[steps.length - 1].s.pc && steps.length < 200);
  function show(v) { return v === null ? 'x' : String(v); }
  function same(t, v) { t = t.trim().toLowerCase(); return v === null ? t === 'x' || t === '' : t !== '' && Number(t) === v; }

  el.appendChild(h('style', { text:
    '.tpw{display:grid;grid-template-columns:minmax(190px,.62fr) minmax(0,1.7fr);gap:20px;align-items:start}.tpw .t{font-size:13px;font-weight:650;color:var(--ink2);margin-bottom:5px}' +
    '.tpw .ls{font:13.4px/1.75 var(--mono);border:1px solid var(--line);border-radius:9px;padding:7px 12px;background:var(--code-bg)}.tpw .ls div{display:grid;grid-template-columns:26px 1fr;white-space:pre}.tpw .ls small{font-size:inherit;color:var(--ink3)}' +
    '.tpw table{width:100%;border-collapse:collapse;font-size:13.6px}.tpw th{color:var(--ink3);font-size:12.6px;font-weight:600;text-align:center;padding:2px 4px 5px}.tpw td{border-top:1px solid var(--line2);text-align:center;padding:4px;font-family:var(--mono);height:34px}' +
    '.tpw td.i{text-align:left;padding-left:8px;white-space:nowrap}.tpw th.i{text-align:left;padding-left:8px}.tpw td.ch{font-weight:700;color:var(--seq)}.tpw td.nx{font-weight:700;color:var(--data)}.tpw tr.now td{background:var(--gold-bg)}' +
    '.widget .tpw input{width:48px;text-align:center;padding:2px 3px;font-size:13.4px;background:var(--paper)}.widget .tpw input.bad{border-color:var(--hot);background:var(--hot-bg)}.tpw .wnote{min-height:3.4em}' +
    '@media (max-width:860px){.tpw{grid-template-columns:minmax(0,1fr)}}' }));
  var list = h('div', { class: 'ls' }), tab = h('table'), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), inputs = [];
  rom.slice(0, size).forEach(function (i, n) { list.appendChild(h('div', {}, [h('small', { text: String(n) }), h('span', { text: M.dis(i) })])); });
  var ok = h('button', { type: 'button', class: 'b primary', text: '核对这一行', onclick: check });
  var give = h('button', { type: 'button', class: 'b', text: '替我填这一行', onclick: function () { k++; tries = 0; paint('这一行替你填好了：' + why(steps[k - 1]) + '。'); } });
  var all = h('button', { type: 'button', class: 'b', text: '全部填完', onclick: function () { k = steps.length; paint(); } });
  var redo = h('button', { type: 'button', class: 'b', text: '重来', onclick: function () { k = 1; tries = 0; paint(); } });
  el.appendChild(h('div', { class: 'tpw' }, [
    h('div', {}, [h('div', { class: 't', text: '程序（左边是第几条）' }), list]),
    h('div', {}, [tab, note, h('div', { class: 'wrow' }, [ok, give, all, redo])])]));

  function why(e) {
    var w = e.w, a = M.dis(w.insn), jump = '，下一条是 ' + show(w.next);
    if (w.op === 0) return a + '：r' + w.rd + ' 换成 ' + w.imm + jump;
    if (w.op === 1) return a + '：' + show(w.a) + ' + ' + show(w.b) + ' = ' + show(w.sum) + '，写进 r' + w.rd + jump;
    if (w.op === 2) return a + '：把 r' + w.rb + ' 的 ' + show(w.b) + ' 送出去，寄存器都不变' + jump;
    return a + '：r' + w.rb + ' 是 ' + show(w.b) + '，r0 是 ' + show(w.r0) + (w.ne ? '，不相等，跳到 ' + w.target : '，相等，不跳') + '，寄存器都不变' + (w.next === e.s.pc ? '。跳到的就是自己，停机' : '');
  }
  function check() {
    var e = steps[k], want = e.t.r.concat([e.t.pc]), bad = [];
    inputs.forEach(function (x, n) { var good = same(x.value, want[n]); x.classList.toggle('bad', !good); if (!good) bad.push(n === 4 ? '下一个 PC' : 'r' + n); });
    if (!bad.length) { k++; tries = 0; paint('对。' + why(e) + '。'); return; }
    tries++;
    note.textContent = bad.join('、') + ' 不对。' + (tries === 1 ? 'PC 是 ' + e.s.pc + '，先在左边找到第 ' + e.s.pc + ' 条，它是 ' + M.dis(e.w.insn) + '。没有被它提到的寄存器，照抄上一行。'
      : e.w.op === 3 ? 'jne 比的是 r' + e.w.rb + ' 和 r0：现在是 ' + show(e.w.b) + ' 和 ' + show(e.w.r0) + '。不相等才跳。' : '算的时候用的是上一行的值。只有 jne 会让下一个 PC 不是加 1。');
  }
  function paint(said) {
    tab.textContent = ''; inputs = [];
    tab.appendChild(h('tr', {}, ['第几步', 'PC', '指令', 'r0', 'r1', 'r2', 'r3', '下一个 PC'].map(function (t, n) { return h('th', { text: t, class: n === 2 ? 'i' : '' }); })));
    steps.slice(0, Math.min(k + 1, steps.length)).forEach(function (e, n) {
      var now = n === k, old = e.s.r, tr = h('tr', { class: now ? 'now' : '' }, [h('td', { text: String(n + 1) }), h('td', { text: String(e.s.pc) }), h('td', { class: 'i', text: now ? '？' : M.dis(e.w.insn) })]);
      for (var c = 0; c < 5; c++) {
        if (!now) { tr.appendChild(h('td', { class: c === 4 ? 'nx' : e.w.we === 1 && e.w.rd === c ? 'ch' : '', text: show(c === 4 ? e.t.pc : e.t.r[c]) })); continue; }
        var x = h('input', { type: 'text', autocomplete: 'off', 'aria-label': (c === 4 ? '下一个 PC' : 'r' + c) });
        x.value = c === 4 ? '' : show(old[c]);
        x.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') check(); });
        x.addEventListener('focus', function () { this.select(); });
        inputs.push(x); tr.appendChild(h('td', {}, [x]));
      }
      tab.appendChild(tr);
    });
    var done = k >= steps.length, outs = steps.filter(function (e) { return e.t.valid === 1; }).map(function (e) { return e.t.data; });
    ok.disabled = give.disabled = all.disabled = done;
    note.textContent = done ? '做完了：' + steps.length + ' 步，送出 ' + outs.join(' ') + '。你刚才一步一步做的，就是处理器每个周期做的事。'
      : (said || '第 1 步是做好的例子。黄色的一行轮到你：寄存器里已经抄好了上一行的值，把变了的改掉，再填下一个 PC，按回车核对。');
    if (said && !done) inputs[4].focus();
  }
  k = 1;
  paint();
};
