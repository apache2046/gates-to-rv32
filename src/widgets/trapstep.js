/* 一步一步走过一次 trap：左边是程序，右边是相关的寄存器，下面说这一步是硬件做的还是软件做的。
   数据由 @gen trap_steps 在构建时放进页面（cpu/trap/steps.py：处理器真实运行的记录，和模拟器逐条核对过），这里只负责显示，不做任何计算。 */
window.LAB_WIDGETS.trapstep = function (el, args) {
  var h = LAB.h, data = JSON.parse(document.getElementById('trap-steps').textContent), scene = 0, at = 0;
  var TITLE = { ecall: 'ecall', illegal: '非法指令', misalign: '没对齐的访存', timer: '定时器中断' };
  var CAUSE = { 0: '跳转目标没对齐', 2: '非法指令', 3: '断点', 4: '取数地址没对齐', 6: '存数地址没对齐', 11: 'M 态的 ecall', 2147483651: '软件中断', 2147483655: '定时器中断', 2147483659: '外部中断' };
  var ROWS = [['pc', '下一条从哪里取'], ['mepc', '从哪里来'], ['mcause', '为什么来'], ['mtval', '附带的信息'], ['mie', 'mstatus.MIE，总开关'], ['mpie', 'mstatus.MPIE，进来之前的开关'], ['mtvec', 'handler 在哪里']];
  var NAME = { mie: 'MIE', mpie: 'MPIE' };
  function hex(v) { return '0x' + v.toString(16); }
  el.appendChild(h('style', { text:
    '.tst{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.12fr);gap:4px 22px;margin-top:10px}.tst .src{font:13.2px/1.75 var(--mono);border:1px solid var(--line);border-radius:9px;background:var(--code-bg);padding:8px 0;overflow-x:auto}' +
    '.tst .src div{padding:0 10px;white-space:pre;display:flex;gap:10px}.tst .src i{font-style:normal;color:var(--ink3);width:2.1em;text-align:right;flex:none}.tst .src b{margin-left:auto;font:700 11.5px var(--mono);color:var(--copper-ink)}' +
    '.tst .src .soft{background:var(--accent-bg);font-weight:700}.tst .src .hard{background:var(--hot-bg);font-weight:700}' +
    '.tst table{width:100%;border-collapse:collapse;font-size:14px}.tst td{padding:4.5px 8px;border-top:1px solid var(--line2)}.tst tr:first-child td{border-top:0}.tst td:first-child{font:700 13.4px var(--mono)}.tst td:nth-child(2){font:600 13.4px var(--mono);white-space:nowrap}.tst td:last-child{color:var(--ink3);font-size:13px}' +
    '.tst tr.new td{background:var(--gold-bg)}.tst-say{margin-top:10px;min-height:5.4em;border:1px solid var(--line);border-left:5px solid var(--accent);border-radius:9px;padding:9px 14px;font-size:15px;line-height:1.75}.tst-say.hard{border-left-color:var(--hot)}.tst-say b{margin-right:8px}' +
    '.tst-n{color:var(--ink3);font-size:13.5px;font-variant-numeric:tabular-nums}@media(max-width:760px){.tst{grid-template-columns:1fr}}' }));
  var tabs = h('div', { class: 'wrow', role: 'group', 'aria-label': '选一种情形', style: 'gap:6px 7px' });
  var btns = data.map(function (d, i) { var b = h('button', { type: 'button', class: 'b', text: TITLE[d.name], onclick: function () { scene = i; at = 0; show(); } }); tabs.appendChild(b); return b; });
  var prev = h('button', { type: 'button', class: 'b', text: '← 上一步', onclick: function () { go(-1); } });
  var next = h('button', { type: 'button', class: 'b', text: '下一步 →', onclick: function () { go(1); } });
  var count = h('span', { class: 'tst-n' });
  var src = h('div', { class: 'src' }), tab = h('table'), say = h('div', { class: 'tst-say', 'aria-live': 'polite' });
  var root = h('div', { tabindex: '0', 'aria-label': '一次 trap 的分步演示，左右方向键换步' });
  root.appendChild(tabs);
  root.appendChild(h('div', { class: 'wrow', style: 'gap:8px 12px' }, [prev, next, count]));
  root.appendChild(h('div', { class: 'tst' }, [src, tab]));
  root.appendChild(say);
  el.appendChild(root);
  root.addEventListener('keydown', function (e) {
    if (e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); go(1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1); }
  });
  function go(k) { at = Math.max(0, Math.min(data[scene].steps.length - 1, at + k)); show(); }

  function words(s) {
    var w = s.insn.split(' ')[0], from = CAUSE[s.mcause] || '';
    if (s.kind === 'exc') return ['硬件', s.insn + ' 走到 MEM 段，引发异常。它自己什么也没有做成。同一个周期里：mepc ← ' + hex(s.at) + '（就是它的地址），mcause ← ' + s.cause + '（' + from + '），mtval ← ' + hex(s.mtval) + '；MPIE 记下 MIE，MIE 清零；pc ← mtvec。'];
    if (s.kind === 'irq') return ['硬件', '请求来了，MEM 段里正好是 ' + s.insn + '：借它的位置进 trap，它这一次不执行。mepc ← ' + hex(s.at) + '，mcause ← ' + hex(s.mcause) + '（' + from + '）；MPIE 记下 MIE = 1，MIE 清零，从现在起不会再被打断；pc ← mtvec。'];
    if (s.kind === 'mret') return ['软件叫硬件做', 'mret 是一条指令，效果只有两样：pc ← mepc，回到 ' + hex(s.pc) + '；MIE ← MPIE，中断开关恢复成进来之前的 ' + s.mie + '（MPIE 随后置 1）。'];
    if (w === 'csrrs') return ['软件', '把 ' + s.insn.split(' ')[2].replace(',', '') + ' 读进 ' + s.rd + '，得到 ' + hex(s.val) + (s.insn.indexOf('mcause') > 0 && from ? '：' + from + '。' : '。')];
    if (w === 'csrrw') return ['软件', '写 mepc：改成 ' + hex(s.mepc) + '，返回时就会跳过引发异常的那条指令。'];
    if (s.mem) return ['软件', '写存储器：地址 0x' + s.mem.replace(/^0+(?=.)/, '') + ' ← 0x' + s.put + (s.mem === '10000000' ? '。这是串口，打印一个点。' : s.mem === '02004000' ? '。mtimecmp 变大了，定时器随即撤掉请求。' : '。')];
    return ['软件', s.rd ? s.insn + '，得到 ' + s.rd + ' = ' + (s.val < 100000 ? s.val : hex(s.val)) + '。' : s.insn + (s.pc !== s.at + 4 ? '：跳到 ' + hex(s.pc) + '。' : '：不跳。')];
  }

  function show() {
    var d = data[scene], s = d.steps[at], hard = s.kind === 'exc' || s.kind === 'irq';
    btns.forEach(function (b, k) { b.classList.toggle('primary', k === scene); b.setAttribute('aria-pressed', k === scene); });
    prev.disabled = at === 0; next.disabled = at === d.steps.length - 1;
    count.textContent = '第 ' + (at + 1) + ' 步，共 ' + d.steps.length + ' 步';
    src.textContent = tab.textContent = say.textContent = '';
    d.lines.forEach(function (l) {
      var tag = l[2] !== null && l[2] === s.mepc && s.mcause ? 'mepc' : '';
      src.appendChild(h('div', { class: l[0] === s.line ? (hard ? 'hard' : 'soft') : '' }, [h('i', { text: l[2] === null ? '' : l[2].toString(16) }), h('span', { text: l[1].replace(/^ {8}/, '') || ' ' }), h('b', { text: tag })]));
    });
    ROWS.forEach(function (r) {
      var v = r[0] === 'mie' || r[0] === 'mpie' ? String(s[r[0]]) : hex(s[r[0]]);
      tab.appendChild(h('tr', { class: s.new.indexOf(r[0]) >= 0 ? 'new' : '' }, [h('td', { text: NAME[r[0]] || r[0] }), h('td', { text: v }), h('td', { text: r[0] === 'mcause' && CAUSE[s.mcause] && at >= first(d) ? CAUSE[s.mcause] : r[1] })]));
    });
    var w = words(s);
    say.classList.toggle('hard', hard);
    say.appendChild(h('b', { text: w[0], style: 'color:var(--' + (hard ? 'hot' : 'accent') + ')' }));
    say.appendChild(document.createTextNode(w[1]));
  }
  function first(d) { for (var i = 0; i < d.steps.length; i++) if (d.steps[i].kind !== 'insn') return i; return 0; }
  scene = Math.max(0, data.map(function (d) { return d.name; }).indexOf(args.start || 'ecall'));
  at = +(args.step || 1) - 1;
  show();
};
