/* RV32 实验台的界面：编辑器、运行控制、寄存器、存储器、串口、练习。
   计算都在别的文件里（playground_asm 汇编、_sim 模拟、_pipe 流水线、_say 讲解、_tasks 判分），流水线那一栏的画法在 _view。
   指令表、示例、练习由 src/gens/playground.py 嵌在页面的 #playground-data 里。页面下半部分的“打开”按钮调用 LAB.play.open(名字)。 */
window.LAB_WIDGETS.playground = function (el) {
  'use strict';
  const h = LAB.h, RV = LAB.rv, D = JSON.parse(document.getElementById('playground-data').textContent);
  RV.load(D.tables);
  const ABI = D.tables.abi, store = LAB.store, keep = (k, v) => store.set('play.' + k, v), kept = (k, d) => store.get('play.' + k, d);
  const btn = (text, title, fn, cls) => h('button', { type: 'button', class: 'btn' + (cls ? ' ' + cls : ''), text, title, onclick: fn });
  const BLANK = '# 在这里写你自己的程序\n        li    a0, 1\n\n        ebreak\n';
  const SPEEDS = [1, 2, 5, 10, 30, 100, 0];                          // 每秒几条；0 是全速
  const S = {
    id: '', text: '', map: kept('map', 'small'), asm: null, m: null, stale: false,       // stale：改过程序，机器里还是旧的
    breaks: new Set(), last: null, stop: null, running: false, timer: 0, speed: +kept('speed', '4'),
    case: null, fmt: 'hex', pick: 10, before: null, mem: { at: 0, follow: '', unit: 'word', fmt: 'hex' }, passed: new Set(kept('pass', '').split(',').filter(Boolean)), drew: -1
  };
  let timer = 0;                                                     // 编辑之后等着汇编的计时器，见 settleEdit()

  // ═════════════════════════ 骨架 ═════════════════════════
  const programs = h('select', { 'aria-label': '选择程序', onchange: () => open(programs.value) });
  const groups = [['示例程序', D.examples.map(x => [x.id, x.title])], ['练习', D.tasks.map((t, k) => ['task-' + t.id, `${k + 1}　${t.title}`])], ['自己的', [['mine', '我的程序']]]];
  groups.forEach(([name, list]) => programs.appendChild(h('optgroup', { label: name }, list.map(([v, t]) => h('option', { value: v, text: t })))));
  const bRun = btn('▶ 运行', '从当前位置运行，遇到断点或 ebreak 停下（Ctrl + Enter，或 R）', toggle, 'go');
  const bStep = btn('单步', '执行一条指令（Shift + Enter，或 S）', () => { pause(); step(); }), bOver = btn('步过', '如果是函数调用，一口气做完整个调用（O）', over);
  const bBack = btn('退一步', '回到上一条指令之前（B）', back), bReset = btn('复位', '重新装载程序，从头开始（0）', () => { pause(); load(); paint(); });
  const speed = h('input', { type: 'range', min: 0, max: SPEEDS.length - 1, step: 1, value: S.speed, 'aria-label': '运行速度', oninput: () => { S.speed = +speed.value; keep('speed', speed.value); speedText(); } }), speedOut = h('span', { style: 'min-width:5.2em' });
  const machine = h('select', { 'aria-label': '机器', title: '两种存储器地图', onchange: () => { S.map = machine.value; keep('map', S.map); pause(); assemble(); load(); paint(); } },
    [h('option', { value: 'small', text: '小机器：RAM 从 0 开始' }), h('option', { value: 'platform', text: '平台：RAM 从 0x8000_0000 开始' })]);
  const sayTag = h('b'), sayText = h('span'), say = h('div', { class: 'pg-say', role: 'status', 'aria-live': 'polite' }, [sayTag, sayText]);
  const bar = h('div', { class: 'pg-bar', role: 'toolbar', 'aria-label': '运行控制' }, [programs, h('span', { class: 'sep' }), bRun, bStep, bOver, bBack, bReset,
    h('span', { class: 'sep' }), h('label', { title: '运行时每秒执行几条指令' }, ['速度', speed, speedOut]), h('span', { class: 'gap' }), machine, say]);
  const note = h('div', { class: 'pg-note' });

  // ---- 编辑器
  const gut = h('div'), hl = h('pre', { class: 'pg-hl', 'aria-hidden': 'true' });
  const ta = h('textarea', { class: 'pg-ta', spellcheck: 'false', wrap: 'off', autocapitalize: 'off', autocomplete: 'off', 'aria-label': '汇编源代码。按 Esc 再按 Tab 离开编辑区' });
  const edit = h('div', { class: 'pg-edit' }, [h('div', { class: 'pg-gut', title: '点这里设断点或取消断点' }, [gut]), h('div', { class: 'pg-code' }, [hl, ta])]);
  const listing = h('div', { class: 'pg-list', tabindex: '0', 'aria-label': '汇编结果' }), errs = h('div', { class: 'pg-errs' });
  const tabs = h('span', { class: 'seg', role: 'group', 'aria-label': '编辑器显示什么' });
  [['src', '源代码'], ['lst', '汇编结果']].forEach(([k, t]) => tabs.appendChild(h('button', { type: 'button', 'data-k': k, text: t, onclick: () => showTab(k) })));
  const bBreak = btn('断点', '在光标所在的行设断点或取消（也可以点行号）', () => flip(caretLine()), 'ghost'), bCopy = btn('复制程序', '把源代码复制到剪贴板', () => copy(S.text, bCopy), 'ghost');
  const bLink = btn('复制链接', '把程序装进网址里，发给别人打开就是这一份', () => copy(location.href.split('#')[0] + '#code=' + pack(S.text), bLink), 'ghost');
  const bOrig = btn('恢复原样', '丢掉改动，恢复成最初的程序', () => { const p = find(S.id); if (p && window.confirm('丢掉你的改动，恢复成最初的样子？')) { if (S.id.startsWith('task-')) keep(S.id, ''); setText(p.text); } }, 'ghost');
  const editor = h('section', { class: 'pg-card', 'aria-label': '程序' }, [h('div', { class: 'h' }, [tabs, h('span', { class: 'gap' }), bBreak, bOrig, bCopy, bLink]), edit, listing, errs]);

  // ---- 寄存器和下一条指令
  const fmts = h('span', { class: 'seg', role: 'group', 'aria-label': '寄存器的显示格式' });
  [['hex', '十六进制'], ['dec', '有符号'], ['uns', '无符号'], ['bin', '二进制'], ['chr', '字符']].forEach(([k, t]) => fmts.appendChild(h('button', { type: 'button', 'data-k': k, text: t, onclick: () => { S.fmt = k; paint(); } })));
  const pcBox = h('div', { class: 'pg-pc' }), regBox = h('div', { class: 'pg-regs', role: 'group', 'aria-label': '32 个寄存器，方向键移动' }), oneBox = h('div', { class: 'pg-one' }), nextBox = h('div', { class: 'pg-next' });
  const cells = ABI.map((name, n) => {
    const v = h('span'), b = h('button', { type: 'button', tabindex: n === S.pick ? '0' : '-1', onclick: () => { S.pick = n; paint(); }, onkeydown: e => regKey(e, n) }, [h('i', { text: 'x' + n }), h('b', { text: name }), v]);
    regBox.appendChild(b);
    return { b, v };
  });
  const regs = h('section', { class: 'pg-card', 'aria-label': '寄存器' }, [h('div', { class: 'h' }, [h('b', { text: '寄存器' }), h('span', { class: 'gap' }), fmts]), pcBox, regBox, oneBox]);
  const next = h('section', { class: 'pg-card', style: 'flex:1', 'aria-label': '下一条指令' }, [h('div', { class: 'h' }, [h('b', { text: '下一条要执行的指令' })]), nextBox]);

  // ---- 存储器、串口、CSR
  const memBox = h('div', { class: 'pg-mem', tabindex: '0', role: 'group', 'aria-label': '存储器内容，上下方向键和翻页键移动', onkeydown: memKey });
  const goto = h('input', { type: 'text', placeholder: '地址或标号', 'aria-label': '要看的地址，可以写 0x100、标号、sp + 8', spellcheck: 'false', onkeydown: e => { if (e.key === 'Enter') { e.preventDefault(); look(goto.value); } } });
  const units = h('span', { class: 'seg', role: 'group', 'aria-label': '按字还是按字节' });
  [['word', '字'], ['byte', '字节']].forEach(([k, t]) => units.appendChild(h('button', { type: 'button', 'data-k': k, text: t, onclick: () => { S.mem.unit = k; paint(); } })));
  const memFmt = h('select', { 'aria-label': '存储器的显示格式', style: 'height:27px', onchange: () => { S.mem.fmt = memFmt.value; paint(); } }, [['hex', '十六进制'], ['dec', '有符号'], ['chr', '字符']].map(([v, t]) => h('option', { value: v, text: t })));
  const bSp = btn('跟着 sp', '窗口一直对着栈顶', () => { S.mem.follow = S.mem.follow === 'sp' ? '' : 'sp'; paint(); });
  const memory = h('section', { class: 'pg-card', 'aria-label': '存储器' }, [h('div', { class: 'h' }, [h('b', { text: '存储器' }), h('span', { class: 'gap' }), memFmt, units]),
    h('div', { class: 'pg-memtool' }, [goto, btn('看', '跳到这个地址', () => look(goto.value)), bSp, btn('▲', '往低地址翻', () => roll(-10)), btn('▼', '往高地址翻', () => roll(10))]), memBox]);
  const con = h('pre', { class: 'pg-con', tabindex: '0', 'aria-label': '串口输出' }), typed = h('input', { type: 'text', placeholder: '敲几个字符，按回车发给程序', 'aria-label': '串口输入', onkeydown: e => { if (e.key === 'Enter') { e.preventDefault(); send(); } } });
  const csrBody = h('tbody'), csrBox = h('details', { class: 'pg-csr' }, [h('summary', { text: 'CSR（控制状态寄存器）' }), h('table', null, [csrBody])]);
  csrBox.addEventListener('toggle', () => paint());
  const serial = h('section', { class: 'pg-card', style: 'flex:1', 'aria-label': '串口' }, [h('div', { class: 'h' }, [h('b', { text: '串口' }), h('span', { class: 'dim', text: '0x1000_0000' })]), con, h('div', { class: 'pg-in' }, [typed, btn('发送', '发给程序', send)]), csrBox]);

  const pipeCard = h('section', { class: 'pg-card pg-pipe', 'aria-label': '五级流水' });
  el.appendChild(h('div', { class: 'pg' }, [bar, note, h('div', { class: 'pg-main' }, [editor, h('div', { class: 'pg-col' }, [regs, next]), h('div', { class: 'pg-col' }, [memory, serial])]), pipeCard]));
  const view = LAB.pipeView(pipeCard, { goLine: n => { showTab('src'); select(n); editor.scrollIntoView({ block: 'center' }); } });

  // ═════════════════════════ 程序：打开、保存 ═════════════════════════
  function find(id) {
    if (id === 'mine') return { id, title: '我的程序', text: BLANK };
    if (id.startsWith('task-')) { const t = D.tasks.find(x => 'task-' + x.id === id); return t && Object.assign({ task: t }, t, { id }); }
    return D.examples.find(x => x.id === id);
  }
  function open(id, text) {
    const p = find(id);
    if (!p) return false;
    pause(); settleEdit();
    S.case = null; S.id = id; programs.value = id; S.breaks = new Set();
    S.fmt = p.fmt || 'hex'; if (p.mem === undefined || p.mem === 'sp') S.mem.follow = p.mem || ''; S.mem.unit = p.unit || 'word'; S.mem.fmt = p.mfmt || 'hex'; S.mem.at = 0;
    csrBox.open = !!p.csr;
    if (S.map !== 'small' && id !== 'mine') { S.map = 'small'; machine.value = 'small'; keep('map', 'small'); }
    drawNote(p);
    setText(text !== undefined ? text : id === 'mine' ? kept('mine', '') || BLANK : p.task ? kept(id, '') || p.text : p.text);
    if (p.mem && p.mem !== 'sp') look(p.mem, true);
    ta.scrollTop = ta.scrollLeft = 0;
    paint();
    return true;
  }
  function setText(t) { ta.value = S.text = t.replace(/\r\n?/g, '\n'); save(); assemble(); load(); paint(); }
  function save() {
    keep('cur', S.id); keep('text', S.text);
    if (S.id === 'mine') keep('mine', S.text); else if (S.id.startsWith('task-')) keep(S.id, S.text);
  }
  const pack = t => btoa(String.fromCharCode(...new TextEncoder().encode(t))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const unpack = s => new TextDecoder().decode(Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0)));
  function copy(text, b) {
    const old = b.textContent, done = () => { b.textContent = '已复制'; setTimeout(() => { b.textContent = old; }, 1200); };
    const slow = () => { const t = h('textarea'); t.value = text; document.body.appendChild(t); t.select(); try { document.execCommand('copy'); } catch (e) { /* 浏览器不许 */ } t.remove(); done(); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, slow); else slow();
  }

  // ═════════════════════════ 汇编、装载 ═════════════════════════
  function assemble() {
    const a = S.asm = RV.assemble(S.text, { base: S.map === 'platform' ? 0x80000000 : 0 });
    S.lineOf = new Map(); S.addrOf = new Map(); S.names = new Map(); S.where = new Map(); S.textOf = new Map();
    if (a.ok) {
      const labels = new Set(a.labels), many = new Map();
      for (const r of a.listing) if (r.kind === 'insn') many.set(r.line, (many.get(r.line) || 0) + 1);
      for (const r of a.listing) {
        if (!S.addrOf.has(r.line)) S.addrOf.set(r.line, r.addr);
        if (r.kind !== 'insn') continue;
        S.lineOf.set(r.addr, r.line);
        S.textOf.set(r.addr, { code: r.code, text: many.get(r.line) > 1 ? '' : r.source.replace(/\s*(#|\/\/).*$/, '').replace(/^([\w.$]+\s*:\s*)+/, '').replace(/\s+/g, ' ') });       // 一行只有一条指令时，流水线那一栏照抄源代码
      }
      for (const [n, v] of a.symbols) { const at = Number(BigInt.asUintN(32, v)); S.where.set(n, at); if (labels.has(n) && !S.names.has(at)) S.names.set(at, n); }
    }
    drawText(); drawListing(); drawErrors();
    return a.ok;
  }
  const label = a => S.names.get(a) || '';
  function load() {
    S.last = null; S.stop = null; S.stale = false; S.before = null; S.drew = -1;
    if (!S.asm.ok) { S.m = null; view.show(null); return; }
    const a = S.asm, need = a.listing.filter(r => r.kind === 'insn'), small = S.map === 'small';
    if (a.bytes.length > (small ? 1 << 16 : 1 << 20)) { S.m = null; S.stop = ['bad', '装不下', `程序有 ${a.bytes.length} 字节，RAM 只有 ${small ? '64 KiB' : '1 MiB'}`]; view.show(null); return; }
    const put = S.case && RV.taskImage(S.case, a), bytes = put instanceof Uint8Array ? put : a.bytes;          // 练习里正在看某一组检查用的数据
    const isa = small ? `rv32ima${need.some(r => r.size === 2) ? 'c' : ''}_zicsr_zicntr_zifencei` : undefined;
    S.m = new RV.Machine({ map: S.map, isa }, bytes);
    view.show(small ? bytes : null, S.lineOf, label, S.textOf);
  }
  function fresh() { settleEdit(); if (S.stale || !S.m) { if (!assemble()) return false; load(); } return !!S.m; }

  // ═════════════════════════ 执行 ═════════════════════════
  /* 执行一条。返回 false 表示停下来了，原因在 S.stop */
  function one() {
    const m = S.m, sim = m.sim, n = sim.count;
    if (S.stop && S.stop[3]) return false;
    const r = sim.r;
    let error = '';
    try { m.step(); } catch (e) { if (!(e instanceof RV.SimError)) throw e; error = e.message; }
    if (sim.count > n && r.trap >= 0 && !sim.vectorSet) {                             // 没有 handler 可去：退回到出事的那条指令，说清楚
      const cause = r.trap, line = S.lineOf.get(r.pc), i = RV.decode(r.insn);
      const who = `${line ? `第 ${line} 行 ` : ''}${RV.disasm(r.insn, r.pc)}`, extra = { 1: 'pc 跑到了 RAM 外面，多半是忘了写 ebreak，或者返回地址被改掉了', 2: !line || !i ? '这里放的不是指令，多半是忘了写 ebreak，一路走进了数据' : '', 8: '', 11: '这台机器上没有操作系统来接它；先设置 mtvec' }[cause] || '';
      m.goto(n);
      S.stop = ['bad', `异常 ${cause}`, `${who}：${RV.causeWhy(cause)}${[4, 5, 6, 7].includes(cause) ? `（地址 ${RV.addr(tval(sim))}）` : ''}。程序没有设置 mtvec，没有 handler 可去${extra ? '。' + extra : ''}`, true];
      return false;
    }
    if (error) { S.stop = ['bad', '停在这里', error, true]; return false; }
    if (sim.done) { S.stop = finish(sim); return false; }
    return true;
  }
  function tval(sim) { const p = RV.peek(sim); return p.i ? p.a + p.i.imm >>> 0 : sim.pc; }
  function finish(sim) {
    const code = sim.dev.exitCode, n = `共执行 ${sim.count} 条指令`;
    return code ? ['bad', '停机', `程序报告出错，代码 ${code}。${n}`, true] : ['stop', '停机', `${n}，a0 = ${RV.num(sim.x[10])}`, true];
  }
  /* 执行一条，并留下讲解要用的东西 */
  function stepSaying() {
    const sim = S.m.sim, before = RV.peek(sim), old = sim.x.slice(), n = sim.count, ok = one();
    if (sim.count > n) S.last = { before, r: Object.assign({}, sim.r), said: RV.say(before, sim.r, sim, label), fresh: diff(old, sim.x), was: new Set() };
    return ok;
  }
  const diff = (a, b) => { const s = new Set(); for (let k = 1; k < 32; k++) if (a[k] !== b[k]) s.add(k); return s; };
  const goOn = () => { if (S.stop && !S.stop[3]) S.stop = null; };      // 从断点往下走：不再显示“停在第几行之前”，改说刚做了什么
  function step() { if (!fresh()) return paint(); goOn(); stepSaying(); paint(true); }
  function back() {
    pause();
    if (!S.m || !S.m.sim.count) return;
    const n = S.m.sim.count - 1;
    S.stop = null; S.last = null;
    if (n === 0) S.m.goto(0); else { S.m.goto(n - 1); stepSaying(); }
    paint(true);
  }
  /* 一直走到 stop() 说停；最后一条重走一遍，好留下讲解 */
  function dash(until, budget) {
    const sim = S.m.sim, old = S.runFrom || (S.runFrom = sim.x.slice());
    let ok = true, k = 0;
    for (; k < budget && ok; k++) { ok = one(); if (ok && until(sim)) return settle(old, 'hit'); }
    return ok ? 'more' : settle(old, 'end');
  }
  function settle(old, why) {
    const m = S.m, n = m.sim.count, stop = S.stop;
    if (n > 0) { S.stop = null; m.goto(n - 1); stepSaying(); S.stop = stop; if (S.last) { S.last.was = diff(old, m.sim.x); } }
    S.runFrom = null;
    return why;
  }
  const atBreak = sim => { const l = S.lineOf.get(sim.pc); return l !== undefined && S.breaks.has(l) && S.addrOf.get(l) === sim.pc; };
  function over() {
    pause();
    if (!fresh()) return paint();
    goOn();
    const sim = S.m.sim, p = RV.peek(sim);
    let k = p;
    if (p.i && p.i.name === 'auipc' && p.i.rd === 1) k = { i: { name: 'jalr', rd: 1, size: 8 }, pc: p.pc };       // call 展开成两条
    if (!k.i || !/^jalr?$/.test(k.i.name) || k.i.rd !== 1) { stepSaying(); return paint(true); }
    const home = k.pc + k.i.size, sp = sim.x[2];
    S.runFrom = null;
    if (dash(q => q.pc === home && q.x[2] === sp || atBreak(q), 3000000) === 'more') { settle(sim.x.slice(), ''); S.stop = ['bad', '还没回来', '这个调用执行了 300 万条指令还没有返回']; }
    paint(true);
  }
  function toggle() { if (S.running) { pause(); paint(true); } else run(); }
  function run() {
    if (!fresh() || S.stop && S.stop[3]) { if (S.m) { load(); } else return paint(); }                  // 已经停机：从头再来
    S.running = true; S.runFrom = S.m.sim.x.slice(); S.stop = null;
    bRun.textContent = '⏸ 暂停';
    const slow = () => {
      if (!S.running) return;
      const v = SPEEDS[S.speed];
      if (!v) { S.frame = requestAnimationFrame(quick); return; }
      const ok = stepSaying();
      if (!ok || atBreak(S.m.sim)) { if (ok) S.stop = ['stop', '断点', `停在第 ${S.lineOf.get(S.m.sim.pc)} 行之前`]; pause(); paint(true); return; }
      paint(true);
      S.timer = setTimeout(slow, 1000 / v);
    };
    const quick = () => {
      if (!S.running) return;
      if (SPEEDS[S.speed]) { slow(); return; }
      const end = performance.now() + 14;
      let why = 'more';
      for (let k = 0; k < 60 && why === 'more' && performance.now() < end; k++) why = dash(atBreak, 3000);      // 每一帧最多做这么多，死循环也不会让页面卡住
      if (why !== 'more') { if (why === 'hit') S.stop = ['stop', '断点', `停在第 ${S.lineOf.get(S.m.sim.pc)} 行之前`]; pause(); paint(true); return; }
      S.last = null; paint();
      S.frame = requestAnimationFrame(quick);
    };
    slow();
  }
  function pause() {
    if (!S.running) return;
    S.running = false; clearTimeout(S.timer); cancelAnimationFrame(S.frame);
    bRun.textContent = '▶ 运行';
    if (S.m && !S.last && S.m.sim.count) settle(S.runFrom || S.m.sim.x.slice(), '');
  }
  function send() {
    if (!S.m || !typed.value) return;
    S.m.input([...new TextEncoder().encode(typed.value)]);
    typed.value = '';
    if (!S.running) { S.stop = S.stop && S.stop[3] ? S.stop : ['stop', '已发送', '字符在串口里等着，继续运行，程序就会读到']; paint(); }
  }

  // ═════════════════════════ 画：编辑器 ═════════════════════════
  const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'), tk = (c, s) => `<span class="tk-${c}">${esc(s)}</span>`;
  const WORD = /(#.*|\/\/.*)|("(?:\\.|[^"\\])*"?|'(?:\\.|[^\\])'?)|(%[A-Za-z_]\w*)|([A-Za-z_.$][\w.$]*)|(\d[\w]*)|([^#/"'%A-Za-z_.$\d]+|.)/gu;
  function colour(line) {
    let out = '', rest = line, m;
    while ((m = /^(\s*)((?:[A-Za-z_.$][\p{L}\p{N}_.$]*|\d+)\s*:)/u.exec(rest))) { out += m[1] + tk('p', m[2]); rest = rest.slice(m[0].length); }
    if ((m = /^(\s*)(\.?[A-Za-z][\w.]*)/.exec(rest))) { out += m[1] + tk(m[2][0] === '.' ? 'p' : 'k', m[2]); rest = rest.slice(m[0].length); }
    for (const t of rest.matchAll(WORD)) out += t[1] ? tk('c', t[1]) : t[2] ? tk('s', t[2]) : t[3] ? tk('p', t[3]) : t[4] ? RV.tables().regs.has(t[4]) ? tk('t', t[4]) : S.names.size && S.where.has(t[4]) ? tk('f', t[4]) : esc(t[4]) : t[5] ? tk('n', t[5]) : esc(t[6]);
    return out;
  }
  function drawText() {
    const bad = new Map(), lines = S.text.split('\n');
    if (!S.asm.ok) for (const e of S.asm.errors) if (!bad.has(e.line)) bad.set(e.line, e.msg);
    hl.innerHTML = lines.map((t, k) => `<div${bad.has(k + 1) ? ' class="er"' : ''}>${colour(t) || ' '}${bad.has(k + 1) ? `<span class="msg">← ${esc(bad.get(k + 1))}</span>` : ''}</div>`).join('');
    const wide = S.map === 'platform' ? 8 : 4;
    gut.innerHTML = lines.map((t, k) => { const a = S.addrOf.get(k + 1); return `<div class="g${S.breaks.has(k + 1) ? ' bp' : ''}${bad.has(k + 1) ? ' er' : ''}" data-l="${k + 1}"><i>●</i><u>${k + 1}</u><em>${a === undefined ? '' : RV.hex(a, wide)}</em></div>`; }).join('');
    S.pcLine = 0;
    sync();
  }
  function drawListing() {
    if (!S.asm.ok) { listing.innerHTML = '<table><tr><td></td><td></td><td>改好报错的地方，这里才有内容</td></tr></table>'; return; }
    listing.innerHTML = '<table>' + S.asm.listing.map(r => {
      const code = r.kind === 'insn' ? RV.hex(r.code, 2 * r.size) : RV.hex(r.code, Math.min(8, 2 * r.size)), own = r.text && r.source !== r.text ? '' : ' class="more"';
      const src = r.kind === 'insn' ? `<td>${esc(RV.disasm(r.code, r.addr))}</td><td class="dim">${r.source === r.text && r.text ? '' : esc(r.source.replace(/\s*(#|\/\/).*$/, ''))}</td>` : `<td class="dim">${esc(r.source.replace(/\s*#.*$/, ''))}</td><td></td>`;
      return `<tr data-a="${r.addr}"${own}><td>${RV.hex(r.addr, S.map === 'platform' ? 8 : 4)}</td><td>${code.padStart(8)}</td>${src}</tr>`;
    }).join('') + '</table>';
  }
  function drawErrors() {
    const a = S.asm, lines = S.text.split('\n');
    errs.innerHTML = '';
    if (a.ok) {
      const n = a.listing.filter(r => r.kind === 'insn').length;
      errs.className = 'pg-errs ok';
      errs.textContent = `${n} 条指令，共 ${a.bytes.length} 字节。点行号设断点。`;
      return;
    }
    errs.className = 'pg-errs';
    a.errors.forEach(e => {
      const tip = e.line ? RV.advice(lines[e.line - 1] || '', e.msg) : '';
      errs.appendChild(h('button', { type: 'button', onclick: () => { showTab('src'); select(e.line); } }, [`第 ${e.line || 1} 行：${e.msg}`, tip ? h('small', { text: `　（${tip}）` }) : null]));
    });
  }
  function sync() { hl.style.transform = `translate(${-ta.scrollLeft}px, ${-ta.scrollTop}px)`; gut.style.transform = `translateY(${-ta.scrollTop}px)`; }
  function caretLine() { return ta.value.slice(0, ta.selectionStart).split('\n').length; }
  function select(n) {
    const lines = ta.value.split('\n'), from = lines.slice(0, n - 1).reduce((s, t) => s + t.length + 1, 0);
    ta.focus(); ta.setSelectionRange(from, from + (lines[n - 1] || '').length); reveal(n);
  }
  function reveal(n) { const y = (n - 1) * 20, view = ta.clientHeight; if (y < ta.scrollTop + 20 || y > ta.scrollTop + view - 60) ta.scrollTop = Math.max(0, y - view / 3); sync(); }
  function showTab(k) {
    const src = k === 'src';
    edit.style.display = src ? '' : 'none'; listing.style.display = src ? 'none' : '';
    LAB.$$('button', tabs).forEach(b => { const on = b.getAttribute('data-k') === k; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
    if (!src) S.pcRow = null;
    paint(true);
  }
  /* 点在注释、空行、只有标号的行上：断点落到往下第一条指令，不然它永远碰不到 */
  function flip(n) {
    const code = new Set(S.lineOf.values()), most = S.text.split('\n').length, at = n;
    if (code.size && !S.breaks.has(n)) { while (n <= most && !code.has(n)) n++; if (n > most) return; }
    if (n === at && S.breaks.has(n)) S.breaks.delete(n); else S.breaks.add(n);
    const g = gut.children[n - 1];
    if (g) g.classList.toggle('bp', S.breaks.has(n));
  }
  gut.addEventListener('click', e => { const g = e.target.closest('.g'); if (g) flip(+g.getAttribute('data-l')); });
  ta.addEventListener('scroll', sync);

  ta.addEventListener('input', () => {
    const old = S.text.split('\n'), now = ta.value.split('\n'), d = now.length - old.length;
    if (d) { let k = 0; while (k < old.length && old[k] === now[k]) k++; S.breaks = new Set([...S.breaks].map(b => b > k + 1 ? b + d : b)); }       // 上面增删了行，断点跟着走
    S.text = ta.value; S.stale = true; pause();
    drawText();                                                      // 文字马上跟上，汇编稍等
    clearTimeout(timer);
    timer = setTimeout(() => { settleEdit(); paint(); }, 260);
  });
  /* 把刚才的改动存好、汇编好。运行、换程序、离开页面之前先做这一步：不然改动会丢，或者程序跑到一半被重新装载 */
  function settleEdit() {
    if (!timer) return;
    clearTimeout(timer); timer = 0;
    save(); assemble();
    if (S.asm.ok) load(); else view.show(null);
    if (location.hash.startsWith('#code=')) history.replaceState(null, '', location.pathname + location.search);
  }
  addEventListener('pagehide', settleEdit);
  let leave = false;
  ta.addEventListener('keydown', e => {
    const type = t => { if (!document.execCommand(t ? 'insertText' : 'delete', false, t)) { ta.setRangeText(t, ta.selectionStart, ta.selectionEnd, 'end'); ta.dispatchEvent(new Event('input')); } };       // 用 execCommand，浏览器的撤销才管用
    if (e.key === 'Escape') { leave = true; return; }
    if (e.key === 'Tab' && !leave && !e.ctrlKey && !e.altKey && !e.metaKey) {
      e.preventDefault();
      const from = ta.value.lastIndexOf('\n', ta.selectionStart - 1) + 1, col = ta.selectionStart - from;
      if (!e.shiftKey) type(' '.repeat(col < 8 ? 8 - col : col < 14 ? 14 - col : 2));
      else { const lead = /^ {1,8}/.exec(ta.value.slice(from)); if (lead) { const p = Math.max(from, ta.selectionStart - lead[0].length); ta.setSelectionRange(from, from + lead[0].length); type(''); ta.setSelectionRange(p, p); } }
    } else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); toggle(); } else if (e.key === 'Enter' && e.shiftKey) { e.preventDefault(); pause(); step(); } else if (e.key === 'Enter' && !e.altKey && !e.isComposing) {
      const from = ta.value.lastIndexOf('\n', ta.selectionStart - 1) + 1, line = ta.value.slice(from, ta.selectionStart);
      e.preventDefault();
      type('\n' + (/^\s*(#.*)?$/.test(line) ? /^\s*/.exec(line)[0] : '        '));
    }
    if (e.key !== 'Escape') leave = false;
  });

  // ═════════════════════════ 画：寄存器、下一条指令 ═════════════════════════
  const printable = c => c >= 32 && c < 127 ? String.fromCharCode(c) : '·';
  const bin = v => (v >>> 0).toString(2).padStart(32, '0').replace(/(.{8})(?=.)/g, '$1 ');
  const FMT = { hex: v => RV.hex(v >>> 0, 8), dec: v => String(v | 0).replace('-', '−'), uns: v => String(v >>> 0), bin, chr: v => [0, 8, 16, 24].map(s => printable(v >>> s & 255)).join('') };
  const ROLE = n => n === 0 ? '恒为 0，写进去也没用' : n === 1 ? '返回地址' : n === 2 ? '栈指针' : n === 3 ? '全局指针' : n === 4 ? '线程指针' : /^t/.test(ABI[n]) ? '临时值：调用函数之后可能被改掉' : /^s/.test(ABI[n]) ? '保存值：函数要保证它不变' :
    n < 12 ? `函数的第 ${n - 9} 个参数，也放返回值` : `函数的第 ${n - 9} 个参数`;
  function regKey(e, n) {
    const d = { ArrowUp: -1, ArrowDown: 1, ArrowLeft: S.fmt === 'bin' ? 0 : -16, ArrowRight: S.fmt === 'bin' ? 0 : 16 }[e.key];
    if (d === undefined) return;
    e.preventDefault();
    S.pick = Math.min(31, Math.max(0, n + d)); paint(); cells[S.pick].b.focus();
  }
  function paintRegs(sim) {
    const L = S.last, f = FMT[S.fmt], p = sim ? RV.peek(sim) : null, src = new Set(p && p.i ? [p.i.size === 2 || /\brs1\b/.test(p.i.operands) ? p.i.rs1 : 0, p.i.size === 2 || /\brs2\b/.test(p.i.operands) ? p.i.rs2 : 0].filter(Boolean) : []);        // 下一条指令要读的寄存器
    regBox.className = 'pg-regs' + (S.fmt === 'bin' ? ' one' : '');
    cells.forEach((c, n) => {
      const v = sim ? sim.x[n] : 0, never = !sim || !(sim.written >>> n & 1), t = f(v);
      if (c.v.textContent !== t) c.v.textContent = t;
      c.b.className = (L && (L.fresh.has(n) || L.r.rd === n && n) ? 'new' : L && L.was.has(n) ? 'was' : '') + (never && n ? ' never' : '') + (src.has(n) ? ' src' : '') + (n === S.pick ? ' pick' : '');
      c.b.setAttribute('tabindex', n === S.pick ? '0' : '-1');
    });
    LAB.$$('button', fmts).forEach(b => { const on = b.getAttribute('data-k') === S.fmt; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
    const v = sim ? sim.x[S.pick] : 0, never = sim && S.pick && !(sim.written >>> S.pick & 1), one = (k, t) => h('span', null, [h('small', { text: k }), t]);
    oneBox.innerHTML = '';
    oneBox.appendChild(h('div', null, [h('b', { class: 'mono', text: `x${S.pick} ${ABI[S.pick]}　` }), h('span', { class: 'dim', text: ROLE(S.pick) + (never ? '。程序还没写过它：真实的硬件里这时是不确定的值，这里从 0 开始' : '') })]));
    oneBox.appendChild(h('div', null, [one('十六进制', '0x' + FMT.hex(v)), one('有符号', FMT.dec(v)), one('无符号', FMT.uns(v)), one('二进制', FMT.bin(v)), one('字符', FMT.chr(v).replace(/^·+(?=.)/, '') || '·')]));
    pcBox.innerHTML = '';
    if (sim) {
      const name = label(sim.pc);
      [h('b', { text: 'pc' }), h('span', { text: '0x' + RV.hex8(sim.pc) }), h('span', { class: 'dim', text: name }), h('span', { text: `已执行 ${sim.count} 条${sim.priv === 0 ? '，U 态' : ''}` })].forEach(x => pcBox.appendChild(x));
    } else pcBox.appendChild(h('span', { class: 'dim', text: '程序有错，还没有装载' }));
  }
  function paintNext(sim) {
    nextBox.innerHTML = '';
    if (!sim) return;
    if (S.stop && S.stop[3] && sim.done) { nextBox.appendChild(h('div', { class: 'dim', text: '已经停机。点“复位”从头开始，点“退一步”往回看。' })); return; }
    const p = RV.peek(sim);
    if (!p.ok) { nextBox.appendChild(h('div', { class: 'dim', text: `${RV.addr(p.pc)} 不在 RAM 里` })); return; }
    const f = RV.fields(p.raw);
    nextBox.appendChild(h('div', { class: 'a' }, [h('b', { text: RV.disasm(p.raw, p.pc) }), h('span', { text: '0x' + RV.hex(p.raw, p.i && p.i.size === 2 ? 4 : 8) }), h('span', { text: f.format }), p.i ? h('a', { href: `${D.ref}#i-${RV.disasm(p.raw, p.pc).split(' ')[0].replace(/\.(aq|rl|aqrl|tso)$|^pause$/, m => (m === 'pause' ? 'fence' : '')).replace('.', '-')}`, target: '_blank', title: '在《RV32 指令卡》里看这一条', text: '指令卡' }) : null]));
    nextBox.appendChild(h('div', { class: 'pg-bits' }, f.groups.map(g => h('div', { class: 'r-' + g.role, style: `flex-grow:${g.bits.length}` }, [h('small', { text: g.name, title: g.hi === g.lo ? `位 ${g.hi}` : `位 ${g.hi} – ${g.lo}` }), h('b', { text: g.bits }), h('em', { text: g.says.replace(/^x(\d+) = (\w+)$/, 'x$1 $2').replace(/^imm = /, '= ') })]))));
  }

  // ═════════════════════════ 画：存储器、串口、CSR ═════════════════════════
  const ROWS = 13;
  const span = () => S.mem.unit === 'word' ? 4 : 8;
  function look(text, quiet) {
    const t = text.trim();
    if (!t) return;
    S.mem.follow = '';
    try {
      const v = RV.evaluate(t, name => { if (S.where.has(name)) return BigInt(S.where.get(name)); if (RV.tables().regs.has(name) && S.m) return BigInt(S.m.sim.x[RV.tables().regs.get(name)]); if (name === 'pc' && S.m) return BigInt(S.m.sim.pc); throw new Error(); });
      S.mem.at = Number(BigInt.asUintN(32, v)) & ~(span() - 1); S.mem.at >>>= 0;
      goto.style.borderColor = '';
    } catch (e) { if (!quiet) goto.style.borderColor = 'var(--hot)'; }
    if (!quiet) paint();
  }
  function roll(rows) { S.mem.follow = ''; S.mem.at = Math.max(0, S.mem.at + rows * span()); paint(); }
  function memKey(e) { const d = { ArrowUp: -1, ArrowDown: 1, PageUp: -ROWS, PageDown: ROWS }[e.key]; if (d) { e.preventDefault(); roll(d); } }
  function paintMem(sim) {
    const M = S.mem, w = span();
    LAB.$$('button', units).forEach(b => { const on = b.getAttribute('data-k') === M.unit; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
    memFmt.value = M.fmt; memFmt.disabled = M.unit === 'byte'; bSp.classList.toggle('on', M.follow === 'sp');
    memBox.innerHTML = '';
    if (!sim) return;
    const sp = sim.x[2], end = sim.base + sim.ram.length, r = S.last && S.last.r, wide = S.map === 'platform' ? 8 : 4;
    if (M.follow === 'sp') { const top = sp > sim.base && sp <= end ? sp : end; M.at = Math.max(sim.base, Math.min(top - 3 * w, end + w - ROWS * w)) & ~(w - 1); M.at >>>= 0; }
    const hit = (a, n) => r && r.wmask && r.memAddr < a + n && r.memAddr + { 1: 1, 3: 2, 15: 4 }[r.wmask] > a ? ' wr' : r && r.rmask && r.memAddr < a + n && r.memAddr + { 1: 1, 3: 2, 15: 4 }[r.rmask] > a ? ' rd' : '';
    for (let k = 0; k < ROWS; k++) {
      const a = M.at + k * w, ok = sim.inRam(a, w), here = sp === a && sim.written & 4, names = [];
      for (let b = a; b < a + w; b++) if (S.names.has(b)) names.push(S.names.get(b) + (b > a ? `（+${b - a}）` : ''));
      const row = h('div', { class: 'm' + (w === 4 ? hit(a, 4) : '') + (here ? ' sp' : '') + (ok ? '' : ' none') }, [h('i', { text: '0x' + RV.hex(a, wide) })]);
      if (!ok) row.appendChild(h('span', { text: a >= end ? '（RAM 到这里为止）' : RV.region(a, sim) }));
      else if (w === 4) row.appendChild(h('span', { text: FMT[M.fmt](sim.dv.getUint32(a - sim.base, true)) }));
      else {
        const cell = h('span', { style: 'min-width:0' });
        for (let b = a; b < a + 8; b++) cell.appendChild(h('span', { class: 'by' + hit(b, 1), text: RV.hex(sim.ram[b - sim.base], 2) }));
        row.appendChild(cell); row.appendChild(h('span', { class: 'dim', style: 'min-width:0;padding-left:8px', text: Array.from(sim.ram.subarray(a - sim.base, a - sim.base + 8), printable).join('') }));
      }
      const who = S.m.notes.get(a), said = h('em');
      if (here) said.appendChild(h('b', { text: '← sp　' }));
      if (who && a >= sp && w === 4) said.appendChild(document.createTextNode(`存着 ${who}　`));
      if (names.length) said.appendChild(h('u', { text: names.join('、') }));
      row.appendChild(said);
      memBox.appendChild(row);
    }
  }
  function paintSerial(sim) {
    const tx = sim ? sim.dev.tx : [];
    if (S.drew === tx.length) return;
    S.drew = tx.length;
    con.innerHTML = '';
    if (tx.length) con.appendChild(document.createTextNode(new TextDecoder().decode(new Uint8Array(tx.slice(-20000))))); else con.appendChild(h('span', { class: 'dim', text: '程序往串口写的字符会出现在这里' }));
    con.scrollTop = con.scrollHeight;
  }
  const flags = (v, names) => names.filter(([b]) => v >>> b & 1).map(([, n]) => n).join('、') || '全 0';
  const IRQ = [[3, '软件'], [7, '定时器'], [11, '外部']];
  function paintCsr(sim) {
    if (!csrBox.open || !sim) return;
    const c = sim.csr, cause = c.mcause, x = v => '0x' + RV.hex8(v), old = S.csrs || {}, now = {};
    const rows = [['mstatus', c.mstatus, `${flags(c.mstatus, [[3, 'MIE 中断开'], [7, 'MPIE']])}；MPP = ${c.mstatus >>> 11 & 3 ? 'M' : 'U'}`], ['mtvec', c.mtvec, sim.vectorSet ? `handler ${label(c.mtvec & ~3) || ''}` : '还没有设置'], ['mepc', c.mepc, '从哪里来的'],
      ['mcause', cause, cause || c.mepc ? cause >>> 31 ? `中断 ${cause & 31}` : `异常 ${cause}：${RV.causeWhy(cause)}` : ''], ['mtval', c.mtval, ''], ['mscratch', c.mscratch, ''], ['mie', c.mie, `允许：${flags(c.mie, IRQ)}`], ['mip', sim.dev.mip, `等着：${flags(sim.dev.mip, IRQ)}`],
      ['minstret', Number(sim.minstret & 0xFFFFFFFFn), '执行完的指令数']];
    csrBody.innerHTML = '';
    rows.forEach(([n, v, t]) => { now[n] = v; csrBody.appendChild(h('tr', { class: n in old && old[n] !== v && n !== 'minstret' ? 'new' : '' }, [h('td', { text: n }), h('td', { text: x(v) }), h('td', { text: t })])); });
    S.csrs = now;
  }

  // ═════════════════════════ 画：全部 ═════════════════════════
  function paint(follow) {
    const sim = S.m && S.m.sim, line = sim && !sim.done ? S.lineOf.get(sim.pc) : 0;
    if (S.pcLine && hl.children[S.pcLine - 1]) { hl.children[S.pcLine - 1].classList.remove('pc'); gut.children[S.pcLine - 1].classList.remove('pc'); }
    S.pcLine = S.stale ? 0 : line || 0;
    if (S.pcLine && hl.children[S.pcLine - 1]) { hl.children[S.pcLine - 1].classList.add('pc'); gut.children[S.pcLine - 1].classList.add('pc'); if (follow && !(document.activeElement === ta && !S.running && !S.last)) reveal(S.pcLine); }
    if (listing.style.display !== 'none') {
      LAB.$$('tr.pc', listing).forEach(t => t.classList.remove('pc'));
      const row = sim && LAB.$(`tr[data-a="${sim.pc}"]`, listing);
      if (row) { row.classList.add('pc'); if (follow) { const y = row.offsetTop; if (y < listing.scrollTop || y > listing.scrollTop + listing.clientHeight - 40) listing.scrollTop = Math.max(0, y - 120); } }
    }
    paintRegs(sim); paintNext(sim); paintMem(sim); paintSerial(sim); paintCsr(sim);
    const st = S.stop, ended = !!(st && st[3]);
    say.className = 'pg-say' + (st ? ' ' + st[0] : !S.asm.ok ? ' bad' : '');
    sayTag.textContent = !S.asm.ok ? '有错' : st ? st[1] : S.stale ? '已改动' : S.last ? '刚执行' : S.running ? '运行中' : '准备好了';
    sayText.textContent = !S.asm.ok ? `第 ${S.asm.errors[0].line || 1} 行：${S.asm.errors[0].msg}` : st ? st[2] : S.stale ? '程序改过了，运行时会从头开始' : S.last ? `${S.lineOf.get(S.last.r.pc) ? `第 ${S.lineOf.get(S.last.r.pc)} 行　` : ''}${S.last.said}` : S.running ? `已执行 ${sim.count} 条` : '高亮的一行是下一条要执行的指令。点“单步”执行它，点“运行”一直做到停机。';
    const no = !S.asm.ok || !sim;
    bRun.disabled = no; bStep.disabled = bOver.disabled = no || ended || S.running; bBack.disabled = no || !sim.count; bReset.disabled = no || !sim.count && !st;
    view.mark(sim ? sim.count : 0);
  }
  function speedText() { const v = SPEEDS[S.speed]; speedOut.textContent = v ? `每秒 ${v} 条` : '全速'; }

  // ═════════════════════════ 说明、练习 ═════════════════════════
  function drawNote(p) {
    note.innerHTML = ''; note.className = 'pg-note' + (p.task ? ' task' : ''); note.style.display = p.id === 'mine' ? 'none' : '';
    if (p.id === 'mine') return;
    if (!p.task) {
      note.appendChild(h('div', { class: 't' }, [p.title, h('small', { text: '看什么' })]));
      const ul = h('ul'); ul.innerHTML = p.looks.map(t => `<li>${t}</li>`).join(''); note.appendChild(ul);
      return;
    }
    const t = p.task, text = h('p'), out = h('div'), now = h('div'), hints = h('div'), k = D.tasks.indexOf(t);
    text.innerHTML = t.html;
    note.appendChild(h('div', { class: 't' }, [`练习 ${k + 1}　${t.title}`, h('span', { class: 'stars', text: '★'.repeat(t.stars) }), h('small', { class: 'pass', text: S.passed.has(t.id) ? '✓ 已通过' : '' })]));
    note.appendChild(text);
    let shown = 0;
    const more = btn(`提示（${t.hints.length}）`, '一次给一条', () => { if (shown < t.hints.length) { const d = h('div', { class: 'pg-hint' }); d.innerHTML = t.hints[shown++]; hints.appendChild(d); } more.disabled = shown >= t.hints.length; more.textContent = shown < t.hints.length ? `再给一条提示（还有 ${t.hints.length - shown}）` : '提示都在下面'; });
    const answer = btn('参考答案', '先自己做。装进编辑器会盖掉你现在写的', () => { if (window.confirm('把参考答案装进编辑器？你现在写的会被盖掉。')) setText(t.sol); }, 'ghost');
    note.appendChild(h('div', { class: 'acts' }, [btn('检查', '换几组数据，从头各运行一遍', () => judge(t, out, now, k), 'go'), more, answer]));
    [out, now, hints].forEach(x => note.appendChild(x));
  }
  /* 把检查用的某一组数据装进机器，好单步看它错在哪里；c 是 null 时换回程序里写的数据 */
  function tryCase(c, now) {
    pause(); settleEdit();
    S.case = c; load(); paint(true);
    now.innerHTML = '';
    if (c) now.appendChild(h('div', { class: 'pg-hint' }, [`机器里现在装的是“${c.name}”这组数据，单步走一遍，看哪一步和你想的不一样。`, btn('换回程序里写的数据', '', () => tryCase(null, now), 'ghost')]));
  }
  function judge(t, out, now, k) {
    pause(); settleEdit(); tryCase(null, now);
    const r = RV.checkTask(t, S.text), rows = [];
    out.innerHTML = '';
    if (r.errors) { out.appendChild(h('div', { class: 'pg-warn', text: `还没有通过汇编：第 ${r.errors[0].line || 1} 行，${r.errors[0].msg}` })); return; }
    r.cases.forEach((c, n) => rows.push(h('tr', null, [h('td', { class: c.ok ? 'ok' : 'no', text: c.ok ? '✓' : '✗' }), h('td', { text: c.name }), h('td', null, [c.say, c.ok ? null : btn('用这组数据单步', '把这组数据装进机器，从头开始', () => tryCase(t.cases[n], now), 'ghost')])])));
    out.appendChild(h('table', { class: 'pg-res' }, rows));
    if (r.ok) {
      S.passed.add(t.id); keep('pass', [...S.passed].join(','));
      LAB.$('.pass', note).textContent = '✓ 已通过';
      const nx = D.tasks[k + 1];
      out.appendChild(h('div', { class: 'acts' }, [h('b', { class: 'ok', text: '全部通过。' }), nx ? btn(`下一题：${nx.title}`, '', () => open('task-' + nx.id)) : h('span', { text: '十道题的最后一道也做完了。' })]));
      document.dispatchEvent(new Event('play-pass'));
    }
  }

  // ═════════════════════════ 键盘、开张 ═════════════════════════
  document.addEventListener('keydown', e => {
    if (e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || document.querySelector('.finder.on')) return;
    const f = { s: () => { if (!bStep.disabled) { pause(); step(); } }, b: () => { if (!bBack.disabled) back(); }, r: () => { if (!bRun.disabled) toggle(); }, o: () => { if (!bOver.disabled) over(); }, 0: () => { if (!bReset.disabled) { pause(); load(); paint(); } } }[e.key.toLowerCase()];
    if (f) { e.preventDefault(); f(); }
  });
  /* 页面下半部分的两张表：点“打开”装进来，通过的练习打勾 */
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-play]'); if (b) LAB.play.open(b.getAttribute('data-play')); });
  const ticks = () => LAB.$$('[data-pass]').forEach(x => { x.textContent = S.passed.has(x.getAttribute('data-pass')) ? '✓ 已通过　' : ''; });
  document.addEventListener('play-pass', ticks);
  ticks();
  LAB.play = { open: (id, text) => { const ok = open(id, text); bar.scrollIntoView({ block: 'start' }); return ok; }, passed: () => S.passed, state: S, step, run: () => run(), back, over, paint, judge: () => { const b = LAB.$('.acts .go', note); if (b) b.click(); }, view, tab: showTab, flip, edit: t => { ta.value = t; ta.dispatchEvent(new Event('input')); } };
  machine.value = S.map; speedText(); edit.style.display = ''; listing.style.display = 'none';
  LAB.$$('button', tabs).forEach(b => { const on = b.getAttribute('data-k') === 'src'; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
  function start() {
    const m = /^#(code|ex|task)=(.+)$/.exec(location.hash);
    try {
      if (m && m[1] === 'code') return open('mine', unpack(m[2]));
      if (m && open(m[1] === 'ex' ? m[2] : 'task-' + m[2])) return true;
    } catch (e) { /* 网址里的程序坏了：当没有 */ }
    const id = kept('cur', D.examples[0].id), p = find(id);
    return open(p ? id : D.examples[0].id, p && !p.task && id !== 'mine' ? kept('text', '') || undefined : undefined);
  }
  start();
  addEventListener('hashchange', start);
};
