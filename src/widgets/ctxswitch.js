/* 换一次人，一条指令一条指令地看：两个任务的栈、一套寄存器、现在踩在谁的栈上。
   数据来自指令集模拟器的真实执行记录（soc/kernel/steps.py，@gen kernel_steps 在构建时放进页面），这里只负责显示。 */
window.LAB_WIDGETS.ctxswitch = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.ctxswitch.model, data = JSON.parse(document.getElementById('kernel-steps').textContent), cur = data[0], k = 0;
  var TITLE = { coop: 'A 自己让出来', preempt: 'A 被定时器打断' };
  var WHO = { A: 'comb', B: 'ctl', K: 'io' };
  data.forEach(function (d) { if (d.kind === args.start) cur = d; });

  el.appendChild(h('style', { text:
    '.csw .g{display:grid;grid-template-columns:minmax(0,1.02fr) minmax(0,1fr) minmax(0,1fr);gap:16px;align-items:start;margin-top:10px}.csw .t{font-size:13px;font-weight:650;color:var(--ink2);margin-bottom:5px}' +
    '.csw .cd{font:12.4px/1.6 var(--mono);border:1px solid var(--line);border-radius:9px;padding:6px 0;background:var(--code-bg);height:348px;overflow-y:auto;overflow-x:hidden;position:relative}' +
    '.csw .cd div{display:grid;grid-template-columns:18px 1fr;white-space:pre;padding:0 7px;color:var(--ink3)}.csw .cd div.fn{color:var(--ink);font-weight:700;padding-top:5px}.csw .cd .now{background:var(--gold-bg);color:var(--ink)}.csw .cd .now span{font-weight:700}' +
    '.csw .cd i{font-style:normal;color:var(--hot)}' +
    '.csw .sk{border:1.5px solid var(--line);border-radius:9px;padding:7px 8px 8px}.csw .sk.on{border-color:var(--hot);box-shadow:0 0 0 1px var(--hot)}.csw .sk .hd{display:flex;justify-content:space-between;font-size:13px;font-weight:700;margin-bottom:5px}.csw .sk .hd em{font-style:normal;color:var(--hot);font-size:12.4px}' +
    '.csw .rw{display:grid;grid-template-columns:34px repeat(4,1fr);gap:2px;margin-top:2px;align-items:center;font:11.4px var(--mono)}.csw .rw small{font-size:10.6px;color:var(--ink3)}' +
    '.csw .rw span{height:21px;border-radius:3px;border:1px solid;display:flex;align-items:center;justify-content:center;font-weight:650;overflow:hidden}.csw .rw span.off{border-style:dashed;border-color:var(--line2);color:var(--ink3);font-weight:400}' +
    '.csw .rw span.hit{outline:2.5px solid var(--accent);outline-offset:0}.csw .rw.sp{border-top:2.5px solid var(--hot);padding-top:2px;margin-top:3px}' +
    '.csw .rg{display:grid;grid-template-columns:repeat(7,1fr);gap:5px;margin-top:12px}.csw .rg span{border:1.2px solid;border-radius:6px;padding:2px 6px 3px;font:11.4px/1.4 var(--mono);display:block}.csw .rg b{display:block;font-size:12.6px}.csw .rg span.ch{outline:2.5px solid var(--accent)}' +
    '.csw .vr{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:9px;font:12.4px var(--mono)}.csw .vr span.ch{background:var(--gold-bg);border-radius:4px;padding:0 5px;font-weight:700}' +
    '.csw .say{min-height:3.7em;margin:10px 0 0;padding:8px 14px;border-radius:9px;background:var(--accent-bg);font-size:14.8px}.csw input[type=range]{width:170px}' +
    '.csw .lg{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12.6px;color:var(--ink2);margin-top:8px}.csw .lg i{width:12px;height:12px;border-radius:3px;display:inline-block;margin-right:5px;vertical-align:-1px;border:1.2px solid}' +
    '@media (max-width:860px){.csw .g{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.csw .g>:first-child{grid-column:1/-1}.csw .cd{height:200px}.csw .rg{grid-template-columns:repeat(4,1fr)}}' }));
  var root = h('div', { class: 'csw', tabindex: '0', 'aria-label': '换人的分步演示，左右方向键前后走' });
  el.appendChild(root);
  function btn(text, fn, cls) { return h('button', { type: 'button', class: 'b' + (cls || ''), text: text, onclick: fn }); }
  var tabs = h('div', { class: 'wrow', role: 'group', 'aria-label': '选一种情形', style: 'gap:6px 7px' });
  var picks = data.map(function (d) { var b = btn(TITLE[d.kind], function () { cur = d; build(); }); tabs.appendChild(b); return b; });
  var back = btn('◀ 上一条', function () { go(k - 1); }), fwd = btn('下一条 ▶', function () { go(k + 1); }, ' primary'), jump = btn('下一段 ⏭', function () { go(M.nextPart(cur, k)); });
  var bar = h('input', { type: 'range', min: '0', 'aria-label': '第几条', oninput: function () { go(+bar.value); } }), count = h('span', { class: 'hint' });
  var code = h('div', { class: 'cd' }), sa = h('div', { class: 'sk' }), sb = h('div', { class: 'sk' }), rg = h('div', { class: 'rg' }), vr = h('div', { class: 'vr' }), say = h('div', { class: 'say', 'aria-live': 'polite' });
  root.appendChild(tabs);
  root.appendChild(h('div', { class: 'wrow' }, [btn('从头', function () { go(0); }), back, fwd, jump, bar, count]));
  root.appendChild(say);
  root.appendChild(h('div', { class: 'g' }, [h('div', null, [h('div', { class: 't', text: '执行过和将要执行的指令' }), code]), sa, sb]));
  root.appendChild(rg);
  root.appendChild(vr);
  var lg = h('div', { class: 'lg' });
  [['comb', 'A 的值'], ['ctl', 'B 的值'], ['io', '内核自己用的'], ['mem', '栈上：switch_to 存的'], ['seq', '栈上：trap_entry 存的']].forEach(function (x) { lg.appendChild(h('span', null, [h('i', { style: 'background:var(--' + x[0] + '-bg);border-color:var(--' + x[0] + ')' }), x[1]])); });
  root.appendChild(lg);
  root.addEventListener('keydown', function (e) {
    if (e.target === bar || e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); go(k + 1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); go(k - 1); }
  });
  function hex(v) { var s = (v >>> 0).toString(16); while (s.length < 8) s = '0' + s; return s; }

  function build() {
    picks.forEach(function (b, i) { var on = data[i] === cur; b.classList.toggle('primary', on); b.setAttribute('aria-pressed', on); });
    code.textContent = '';
    var last = '';
    cur.steps.forEach(function (s, i) {
      if (s.f !== last || (s.f === 'trap_entry' && s.back && !cur.steps[i - 1].back)) code.appendChild(h('div', { class: 'fn', text: s.back ? 'trap_entry 的后半：取现场' : s.f }));
      last = s.f;
      code.appendChild(h('div', { 'data-i': String(i) }, [h('i'), h('span', { text: s.t })]));
    });
    bar.max = cur.steps.length;
    go(+(args.step || 0) && cur.kind === args.start && k === 0 && !build.done ? +args.step : 0);
    build.done = true;
  }

  function stack(box, who, s, step) {
    var on = s.on === who;
    box.className = 'sk' + (on ? ' on' : '');
    box.textContent = '';
    box.appendChild(h('div', { class: 'hd' }, [h('span', { text: '任务 ' + who + ' 的栈', style: 'color:var(--' + WHO[who] + ')' }), h('em', { text: on ? 'sp 在这里' : '' })]));
    var ws = cur.stacks[who], hi = cur.top[who], sp = s.regs.sp;
    for (var a = hi - 16; a >= ws[ws.length - 1][0]; a -= 16) {
      var row = h('div', { class: 'rw' + (on && sp === a + 16 ? ' sp' : '') }, [h('small', { text: (a & 0xfff).toString(16) })]);
      for (var i = 0; i < 4; i++) {
        var w = s.mem[a + 4 * i], live = a + 4 * i >= s.low[who], lab = w && w[1];
        var role = !live || lab === null ? '' : !lab ? WHO[who] : lab === 'C' ? 'io' : a + 4 * i >= s.trap[who][0] && a + 4 * i < s.trap[who][1] ? 'seq' : 'mem';
        row.appendChild(h('span', { class: (role ? '' : 'off') + (step && step.m && step.m[0] === a + 4 * i ? ' hit' : ''), title: w ? (a + 4 * i).toString(16) + '：' + hex(w[0]) : '',
          style: role ? 'background:var(--' + role + '-bg);border-color:var(--' + role + ')' : '', text: live && lab && lab !== 'C' ? lab.replace('mstatus', 'mstat') : '' }));
      }
      box.appendChild(row);
    }
  }

  function go(n) {
    k = Math.max(0, Math.min(cur.steps.length, n));
    var s = M.state(cur, k), step = k ? cur.steps[k - 1] : null;
    bar.value = k; count.textContent = '第 ' + k + ' / ' + cur.steps.length + ' 条';
    back.disabled = k === 0; fwd.disabled = jump.disabled = k === cur.steps.length;
    say.textContent = step ? M.words(cur, k) : cur.kind === 'coop' ? 'A 刚刚调用 switch_to(&sp_a, sp_b)，还一条也没有执行。B 的寄存器在它自己的栈上，上一次换人时存的。' : 'A 正在数数。下一条做完，定时器中断就来了。B 的栈上有两层：上一次被打断时存的，和换人时存的。';
    LAB.$$('div[data-i]', code).forEach(function (d) {
      var now = +d.getAttribute('data-i') === k - 1;
      d.classList.toggle('now', now); d.firstChild.textContent = now ? '▶' : '';
      if (now) code.scrollTop = Math.max(0, d.offsetTop - code.clientHeight / 2);
    });
    if (!k) code.scrollTop = 0;
    stack(sa, 'A', s, step); stack(sb, 'B', s, step);
    rg.textContent = '';
    M.REGS.forEach(function (r) {
      var c = WHO[s.owner[r]];
      rg.appendChild(h('span', { class: step && step.r && step.r[0] === r ? 'ch' : '', style: 'background:var(--' + c + '-bg);border-color:var(--' + c + ')' }, [h('b', { text: r }), hex(s.regs[r])]));
    });
    vr.textContent = '';
    Object.keys(cur.vars).forEach(function (n) { if (n !== 'sp_main' && n !== 'sp[0]') vr.appendChild(h('span', { class: step && step.v === n ? 'ch' : '', text: n + ' = ' + (n === 'current' ? s.vars[n] + '（' + ['main', 'A', 'B'][s.vars[n]] + '）' : hex(s.vars[n])) })); });
  }
  build();
};

/* 纯函数部分：state(场景, k) = 执行完前 k 条之后的样子；words = 刚做完的那条说的是什么。不碰页面，在 node 里也能运行，和模拟器逐步核对过。 */
window.LAB_WIDGETS.ctxswitch.model = (function () {
  var REGS = ['ra', 'sp', 's0', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's9', 's10', 's11'];
  function on(d, sp) { return sp > d.top.A - 1024 && sp <= d.top.A ? 'A' : sp > d.top.B - 1024 && sp <= d.top.B ? 'B' : ''; }
  function state(d, k) {
    var s = { regs: {}, owner: {}, mem: {}, vars: {}, low: {}, trap: { A: [0, 0], B: [0, 0] } }, r;
    for (r in d.regs) { s.regs[r] = d.regs[r]; s.owner[r] = 'A'; }
    for (r in d.vars) s.vars[r] = d.vars[r];
    // A 的 sp 以下是上一次留下的旧内容：这一趟还没有存进去之前，不算数（标签记成 null，画成空的）
    ['A', 'B'].forEach(function (w) { d.stacks[w].forEach(function (x) { s.mem[x[0]] = [x[1], w === 'A' && x[0] < d.regs.sp ? null : x[2]]; }); });
    s.low.A = d.regs.sp; s.low.B = d.kind === 'coop' ? d.vars.sp_b : d.vars['sp[2]'];
    // trap_entry 那一层在哪里：B 的一开始就有，A 的等它存的时候才有
    d.steps.forEach(function (x, i) {
      if (x.f !== 'trap_entry') return;
      if (x.m && i < k) s.trap.A = [s.trap.A[0] ? Math.min(s.trap.A[0], x.m[0]) : x.m[0], Math.max(s.trap.A[1], x.m[0] + 4)];
      if (x.from) s.trap.B = [s.trap.B[0] ? Math.min(s.trap.B[0], x.from) : x.from, Math.max(s.trap.B[1], x.from + 4)];
    });
    for (var i = 0; i < k; i++) {
      var st = d.steps[i];
      if (st.r && st.r[0] in s.regs) { s.regs[st.r[0]] = st.r[1]; s.owner[st.r[0]] = st.o; }
      if (st.m) { s.mem[st.m[0]] = [st.m[1], st.l || (s.mem[st.m[0]] || [0, ''])[1] || '']; if (st.v) s.vars[st.v] = st.m[1]; }
      var w = on(d, s.regs.sp);
      if (w) s.low[w] = s.regs.sp;
    }
    s.on = on(d, s.regs.sp);
    return s;
  }
  function part(s) { return s.f + (s.back ? '后' : ''); }
  function nextPart(d, k) { for (var i = Math.max(k, 1); i < d.steps.length; i++) if (part(d.steps[i]) !== part(d.steps[i - 1])) return i; return d.steps.length; }
  function x8(v) { var s = (v >>> 0).toString(16); while (s.length < 8) s = '0' + s; return '0x' + s; }
  function words(d, k) {
    var s = d.steps[k - 1], op = s.t.split(' ')[0], from = on(d, s.from || 0);
    if (s.f === 'task_a') return 'A 做完这一条，定时器中断来了。硬件把 A 的下一条的地址记进 mepc，关掉中断，跳到 trap_entry。';
    if (s.f === 'task_b') return d.kind === 'coop' ? 'B 从它上一次调用 switch_to 的下一条接着运行。对 B 来说，switch_to 只是一个花了很久才返回的函数。' : 'B 从它上一次被打断的地方接着数，毫不知情。';
    if (s.f === 'switch_to' || s.f === 'trap_entry') {
      if (s.v) return '把栈顶记进变量 ' + s.v + '。A 的现场存完了：以后有这一个地址，就能把整个 A 找回来。';
      if (s.m) return '存进 A 的栈：' + (s.l || '') + ' = ' + x8(s.m[1]) + '。';
      if (s.r && s.r[0] === 'sp' && s.o === 'B' && !/^addi/.test(op)) return '换人就在这一条：sp 换成了 B 的栈顶。可是别的寄存器里，还全是 A 的值。';
      if (s.r && s.r[0] === 'sp') return s.r[1] < state(d, k - 1).regs.sp ? '在 A 的栈上空出一块地方。' : 'B 的这一层取完了，把地方还回去。';
      if (s.from && from) return '从 B 的栈上取回 ' + (state(d, 0).mem[s.from] || [0, ''])[1] + ' = ' + x8(s.r[1]) + (REGS.indexOf(s.r[0]) >= 0 ? '。从现在起，这个寄存器是 B 的。' : '。');
      if (op === 'csrr') return '把 ' + s.t.split(' ')[2] + ' 读出来，准备存到栈上：别的任务的中断会改写它。';
      if (op === 'csrw') return '写回 ' + s.t.split(' ')[1].replace(',', '') + '：换成 B 当初的那一个。';
      if (op === 'mret') return 'mret：回到 mepc，也就是 B 被打断的那一条，同时打开中断。';
      if (op === 'ret') return 'ret：跳到 ra。ra 是刚从 B 的栈上取回来的，所以回到的是 B 上一次调用 switch_to 的地方。';
      return '调用 ' + d.steps[k].f + '。';
    }
    var t = s.v === 'current' ? 'current 改成 ' + s.m[1] + '：下一个轮到 ' + ['main', 'A', 'B'][s.m[1]] + '。' : s.v ? '写 ' + s.v + '。' : '';
    return s.f + '，普通的 C 函数：' + (t || (from === 'B' || on(d, state(d, k - 1).regs.sp) === 'B' ? '这是 B 上一次停在半路的那个 trap_handler，现在才走完。' : '约下一次中断，决定轮到谁。用的是被打断的 A 的栈。'));
  }
  return { REGS: REGS, state: state, nextPart: nextPart, words: words };
})();
