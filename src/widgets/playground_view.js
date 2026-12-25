/* 实验台的“五级流水”那一栏：时空图、四个开关、算错的寄存器、周期花在哪里。
   数都来自 RV.Pipe 和 RV.judge（playground_pipe.js），这里只画图、写字。
     const v = LAB.pipeView(容器, {goLine});  v.show(程序的字节, 地址 → 行号, 地址 → 标号, 地址 → {code, text});  v.mark(模拟器已经执行了几条); */
(function () {
  'use strict';
  const LAB = window.LAB = window.LAB || {};
  const LIMIT = 40000, ROWS = 13, RH = 25, CW = 44, LEFT = 292, TOP = 34;         // 最多算多少个周期；一屏几行；行高、列宽、左边留给指令的宽度
  const ROLE = { IF: 'io', ID: 'ctl', EX: 'comb', MEM: 'mem', WB: 'seq' }, DOES = { IF: '取指', ID: '译码、读寄存器', EX: '计算', MEM: '访存', WB: '写回' };
  const SWITCHES = [['forward', 'forwarding', '还没写回寄存器堆的新值，直接从后面的级间寄存器接过来'], ['bypass', '寄存器堆先写后读', '同一个周期里正在写的寄存器，读到的就是新值。拨 forwarding 时它跟着一起拨，也可以单独拨'],
    ['stall', 'load-use stall', '取数指令的下一条马上要用这个数时，让它等一个周期'], ['flush', 'flush', '跳转成立时，作废已经取进来的后两条指令']];

  LAB.pipeView = function (card, hooks) {
    const h = LAB.h, RV = LAB.rv, btn = (text, title, fn, cls) => h('button', { type: 'button', class: 'btn' + (cls ? ' ' + cls : ''), text, title, onclick: fn });
    const V = { bytes: null, lineOf: null, label: () => '', source: new Map(), p: null, j: null, sw: { forward: true, bypass: true, stall: true, flush: true }, r0: 0, sel: null, count: 0, events: [], sig: '' };

    // ═════════════════════════ 骨架 ═════════════════════════
    const switches = {}, bar = h('div', { class: 'h' }, [h('b', { text: '五级流水' })]);
    for (const [k, name, tip] of SWITCHES) bar.appendChild(switches[k] = h('button', { type: 'button', class: 'pg-sw', title: tip, 'aria-pressed': 'true', text: name, onclick: () => flip(k) }));
    const allOn = btn('全部打开', '四个开关都打开，恢复成完整的处理器', () => { V.sw = { forward: true, bypass: true, stall: true, flush: true }; compute(true); }, 'ghost');
    const from = h('input', { type: 'range', min: 0, max: 0, step: 1, value: 0, 'aria-label': '时空图从第几条指令画起', oninput: () => { V.r0 = +from.value; draw(); } }), place = h('span', { class: 'dim' });
    const bNext = btn('下一处 ▶', '跳到下一个 stall、flush 或者用错的值', () => jump(1)), bPrev = btn('◀ 上一处', '跳到上一个 stall、flush 或者用错的值', () => jump(-1));
    [allOn, h('span', { class: 'gap' }), h('label', { title: '拖动，看程序后面的部分' }, [place, ' ', from]), bPrev, bNext].forEach(x => bar.appendChild(x));
    const warn = h('div'), grid = h('div', { class: 'pg-grid', tabindex: '0', role: 'group', 'aria-label': '时空图。方向键选一格，下面说明这条指令在这个周期做什么', onkeydown: key });
    const legend = h('div', { class: 'pg-key' }), told = h('div', { role: 'status', 'aria-live': 'polite' }), result = h('div'), bill = h('div'), under = h('div', { class: 'pg-under' }, [told, result, bill]);
    [bar, warn, grid, legend, under].forEach(x => card.appendChild(x));
    const sample = kids => h('svg', { width: 26, height: 14, viewBox: '0 0 26 14', 'aria-hidden': 'true' }, kids);
    [...Object.keys(ROLE).map(s => [sample([h('rect', { x: 1, y: 1, width: 24, height: 12, rx: 3, fill: `var(--${ROLE[s]}-bg)`, stroke: `var(--${ROLE[s]})` })]), `${s} ${DOES[s]}`]),
      [sample([h('path', { class: 'pv-f', d: 'M13 1V10', stroke: 'var(--mem)' }), head(13, 13, 'var(--mem)')]), 'forwarding：从哪一级接来就是哪种颜色'],
      [sample([h('path', { class: 'pv-f', d: 'M13 1V10', stroke: 'var(--seq)', 'stroke-dasharray': '3 2' }), head(13, 13, 'var(--seq)')]), '寄存器堆先写后读'],
      [sample([h('rect', { x: 1, y: 1, width: 24, height: 12, rx: 3, fill: 'none', stroke: 'var(--gold)', 'stroke-dasharray': '3 2', 'stroke-width': 1.6 })]), 'stall，原地再等一个周期'],
      [sample([h('text', { class: 'pv-x', x: 13, y: 12, text: '✕' })]), '作废'],
      [sample([h('rect', { x: 2, y: 2, width: 22, height: 10, rx: 3, fill: 'none', stroke: 'var(--hot)', 'stroke-width': 2.4 })]), '用错了值'],
      [sample([h('path', { class: 'pv-f', d: 'M13 1V10', stroke: 'var(--hot)', 'stroke-dasharray': '2 2.5' }), head(13, 13, 'var(--hot)')]), '应当接过来、却没有接的新值']
    ].forEach(([pic, text]) => legend.appendChild(h('span', null, [pic, text])));
    function head(x, y, fill) { return h('polygon', { points: `${x},${y} ${x - 4},${y - 6} ${x + 4},${y - 6}`, fill }); }

    // ═════════════════════════ 计算 ═════════════════════════
    function flip(k) { V.sw[k] = !V.sw[k]; if (k === 'forward') V.sw.bypass = V.sw.forward; compute(true); }
    function show(bytes, lineOf, label, source) {
      const words = source ? [...source.values()].map(x => x.text).join('\n') : '', sig = bytes ? bytes.length + ':' + bytes.join() + words : lineOf ? 'platform' : 'error';
      V.lineOf = lineOf || new Map(); V.label = label || (() => ''); V.source = source || new Map();
      if (sig === V.sig) return;                                                      // 程序没有变，不用重算（复位、再运行一次都会走到这里）
      if (sig === 'error' && V.p) { V.sig = sig; card.classList.add('old'); warn.innerHTML = ''; warn.appendChild(h('div', { class: 'pg-warn plain', text: '程序改过了，里面还有错误。下面是改动之前的样子。' })); return; }      // 正在打字：图先留着，页面不会跳来跳去
      card.classList.remove('old');
      V.sig = sig; V.bytes = bytes;
      compute(false);
    }
    function compute(stay) {
      const old = V.sel;
      V.p = V.j = V.sel = null; V.events = [];
      for (const [k] of SWITCHES) switches[k].setAttribute('aria-pressed', V.sw[k]);
      allOn.style.display = SWITCHES.every(([k]) => V.sw[k]) ? 'none' : '';
      if (V.bytes) {
        const p = V.p = new RV.Pipe(V.bytes, V.sw).run(LIMIT);
        V.j = RV.judge(p, V.bytes);
        V.order = new Map(p.retired.map((q, k) => [q.id, k]));                      // 哪一行是第几条走完的
        for (const e of p.log) {
          if (e.stall) V.events.push([e.d.id, e.t]);
          if (e.x && e.x.ops.some(o => !o.ok)) V.events.push([e.x.id, e.t]); else if (e.redirect) V.events.push([e.x.id, e.t]);
        }
        const bad = p.log.find(e => e.x && (e.x.verdict === 'extra' || e.x.ops.some(o => !o.ok))), first = p.rows.find(q => q.ops.length);
        if (stay && old && p.rows[old[0] - 1] && p.rows[old[0] - 1].at[old[1]] && !bad) V.sel = old;
        else if (bad) V.sel = [bad.x.id, bad.t]; else if (V.events.length) V.sel = V.events[0]; else if (first) V.sel = [first.id, when(first, 'EX')]; else V.sel = [1, 1];
        if (!stay) V.r0 = 0;
      }
      from.max = V.p ? Math.max(0, V.p.rows.length - ROWS) : 0;
      V.r0 = Math.min(V.r0, +from.max);
      follow(); draw(); explain(); verdict(); account();
    }
    const row = id => V.p.rows[id - 1];
    function when(q, stage) { for (const t in q.at) if (q.at[t] === stage) return +t; return 0; }
    const cycles = q => Object.keys(q.at).map(Number);

    // ═════════════════════════ 写指令的样子 ═════════════════════════
    function text(q) {                                     // 和编辑器里那一行写得一样；一行展开成几条的、运行中被改写的，写反汇编，跳转目标尽量写标号
      const own = V.source.get(q.pc);
      if (own && own.code === q.insn && own.text) return own.text;
      const t = RV.disasm(q.insn, q.pc), i = RV.decode(q.insn);
      if (!i || i.size === 2) return '.word 0x' + RV.hex8(q.insn);                // 这条流水线每次取 32 位，不认识压缩指令
      if (!/^(b|jal$)/.test(i.name)) return t;
      const name = V.label(q.pc + i.imm >>> 0);
      return name ? t.replace(/0x[0-9a-f]+$/, name) : t;
    }
    const line = q => V.lineOf.get(q.pc), name = q => (line(q) ? `第 ${line(q)} 行 ` : `${RV.addr(q.pc)} 处的 `) + text(q), short = q => line(q) ? `第 ${line(q)} 行` : RV.addr(q.pc);
    const reg = n => RV.tables().abi[n], val = (n, v) => n === 1 || n === 2 ? RV.addr(v) : RV.num(v);

    // ═════════════════════════ 时空图 ═════════════════════════
    function follow() { if (V.sel && (V.sel[0] - 1 < V.r0 || V.sel[0] - 1 > V.r0 + ROWS - 3)) V.r0 = Math.max(0, Math.min(+from.max, V.sel[0] - 5)); }
    function draw() {
      grid.innerHTML = '';
      place.textContent = V.p && +from.max ? `从第 ${V.r0 + 1} 条画起` : '';
      from.value = V.r0; from.style.display = +from.max ? '' : 'none';
      bNext.disabled = bPrev.disabled = !V.events.length;
      if (!V.p) return;
      const p = V.p, rows = p.rows.slice(V.r0, V.r0 + ROWS), cols = Math.max(12, Math.min(30, Math.floor(((grid.clientWidth || 1366) - 18 - LEFT) / CW))), c0 = cycles(rows[0])[0];
      const X = t => LEFT + (t - c0) * CW, Y = k => TOP + k * RH, inside = t => t >= c0 && t < c0 + cols, H = TOP + Math.max(rows.length, 6) * RH + 6, W = LEFT + cols * CW + 4;
      const svg = h('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': '时空图：一行一条指令，一列一个周期' }), under = h('g'), cells = h('g'), arrows = h('g');
      if (V.sel && inside(V.sel[1])) under.appendChild(h('rect', { class: 'pv-now', x: X(V.sel[1]), y: 2, width: CW, height: H - 6, rx: 5 }));
      under.appendChild(h('text', { class: 'pv-t', x: LEFT - 8, y: TOP - 8, style: 'text-anchor:end', text: '周期' }));
      for (let t = c0; t < c0 + cols && t <= p.t; t++) {
        const e = p.log[t - 1], tag = e && e.stall ? ['st', 'stall'] : e && e.redirect ? [V.sw.flush ? 'fl' : '', V.sw.flush ? 'flush' : '跳转'] : null;
        under.appendChild(h('text', { class: 'pv-t', x: X(t) + CW / 2, y: TOP - 8, text: String(t) }));
        if (tag) under.appendChild(h('text', { class: 'pv-t ' + tag[0], x: X(t) + CW / 2, y: TOP - 21, text: tag[1] }));
      }
      const next = p.retired[V.count];
      rows.forEach((q, k) => {
        const y = Y(k), bad = q.verdict === 'wrong' || q.verdict === 'extra' || q.verdict === 'astray', dead = q.killed && !V.order.has(q.id);
        if (k % 2) under.insertBefore(h('rect', { class: 'pv-band', x: 0, y, width: W, height: RH }), under.firstChild);
        if (next === q) under.appendChild(h('path', { d: `M4 ${y + 6}l8 6.5l-8 6.5z`, fill: 'var(--gold)' }, []));
        under.appendChild(h('text', { class: 'pv-a', x: 40, y: y + 17, style: 'text-anchor:end', text: line(q) ? String(line(q)) : RV.addr(q.pc).slice(2) }));
        const t = text(q), label = h('text', { class: 'pv-l' + (dead ? ' dead' : bad ? ' bad' : ''), x: 50, y: y + 17, text: (bad ? '✗ ' : '') + (t.length > 32 ? t.slice(0, 31) + '…' : t) });
        under.appendChild(label);
        for (const c of cycles(q)) {
          if (!inside(c)) continue;
          const s = q.at[c], e = p.log[c - 1], wait = e.stall && (e.d === q || e.f === q), err = s === 'EX' && q.ops.some(o => !o.ok), on = V.sel && V.sel[0] === q.id && V.sel[1] === c;
          const cell = h('g', { class: 'pv-c' + (err ? ' err' : '') + (on ? ' sel' : ''), onclick: () => pick(q.id, c) }, [
            h('rect', Object.assign({ x: X(c) + 2, y: y + 3, width: CW - 4, height: RH - 6, rx: 4, fill: `var(--${ROLE[s]}-bg)`, stroke: wait ? 'var(--gold)' : `var(--${ROLE[s]})`, 'stroke-width': wait ? 1.8 : 1.3 }, wait ? { 'stroke-dasharray': '4 2.5' } : {})),
            h('text', { x: X(c) + CW / 2, y: y + 16.5, fill: 'var(--ink)', text: s })]);
          cells.appendChild(cell);
        }
        if (q.killed && inside(q.killed + 1)) cells.appendChild(h('text', { class: 'pv-x', x: X(q.killed + 1) + CW / 2, y: y + 17.5, text: '✕' }));
        const te = when(q, 'EX');
        for (const o of te ? q.ops : []) {
          const m = o.maker - 1 - V.r0, ex = o.from === 'BYP' || !o.ok && !row(o.maker).at[te], t2 = ex ? te - 1 : te;       // 先写后读发生在它的 ID 那个周期
          if (m < 0 || !inside(t2)) continue;
          const x = X(t2) + CW / 2 + (o.k === 1 ? -15 : 15), y1 = Y(m) + RH - 8, y2 = y + 10, colour = !o.ok ? 'var(--hot)' : o.from === 'MEM' ? 'var(--mem)' : 'var(--seq)';
          const dash = o.from === 'BYP' ? { 'stroke-dasharray': '3 2' } : !o.ok && o.from === 'RF' ? { 'stroke-dasharray': '2 2.5' } : {};
          arrows.appendChild(h('circle', { cx: x, cy: y1, r: 2.3, fill: colour, style: 'pointer-events:none' }));
          arrows.appendChild(h('path', Object.assign({ class: 'pv-f', d: `M${x} ${y1}V${y2 - 5}`, stroke: colour }, dash)));
          arrows.appendChild(head(x, y2, colour));
        }
      });
      [under, cells, arrows].forEach(g => svg.appendChild(g));
      grid.appendChild(svg);
    }
    function pick(id, t) { V.sel = [id, t]; follow(); draw(); explain(); }
    function jump(d) {
      const [id, t] = V.sel || [0, 0], after = V.events.filter(([a, b]) => d > 0 ? b > t || b === t && a > id : b < t || b === t && a < id), e = after.length ? after[d > 0 ? 0 : after.length - 1] : V.events[d > 0 ? 0 : V.events.length - 1];
      if (e) pick(e[0], e[1]);
    }
    function key(e) {
      if (!V.p || !V.sel || !/^(Arrow|Home$|End$)/.test(e.key)) return;
      e.preventDefault();
      const [id, t] = V.sel, q = row(id), last = V.p.rows.length;
      if (e.key === 'Home') return pick(1, 1);
      if (e.key === 'End') { const z = row(last), c = cycles(z); return pick(last, c[c.length - 1]); }
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        const u = t + (e.key === 'ArrowRight' ? 1 : -1), log = V.p.log[u - 1];
        if (q.at[u]) return pick(id, u);
        const other = log && (log.x || log.d || log.m || log.w || log.f);               // 它已经不在流水线里了：换到那个周期里的另一条
        return other ? pick(other.id, u) : undefined;
      }
      const z = id + (e.key === 'ArrowDown' ? 1 : -1);
      if (z < 1 || z > last) return undefined;
      const c = cycles(row(z)), u = c.includes(t) ? t : t < c[0] ? c[0] : c[c.length - 1];
      return pick(z, u);
    }

    // ═════════════════════════ 说明选中的一格 ═════════════════════════
    function source(o, q) {                                // 操作数从哪里来，对不对
      const m = row(o.maker), r = reg(o.reg), te = when(q, 'EX'), at = m.at[te], got = val(o.reg, o.val), want = val(o.reg, o.right), same = o.val === o.right ? '不过两个值碰巧一样，这次没有算错。' : '';
      if (o.ok && o.from === 'BYP') return `${r} = ${got}：它在 ID 读寄存器的时候，${short(m)}正好在写这个寄存器；寄存器堆先写后读，读到的就是新值。`;
      if (o.ok) return `${r} = ${got}：由${short(m)}算出，还没写进寄存器堆，从它所在的 ${at} 级直接接过来（forwarding）。`;
      if (o.from === 'MEM') return `${r} 用错了。${short(m)}是取数指令，这个周期才在 MEM 读出 ${want}；没有 stall，接过来的 ${got} 只是它算出的地址。${same}`;
      if (at) return `${r} 用了旧值 ${got}。新值 ${want} 在${short(m)}手里，它这时在 ${at} 级，没有接过来。${same}`;
      return `${r} 用了旧值 ${got}。它在 ID 读寄存器的那个周期，${short(m)}正在写新值 ${want}，寄存器堆读出的还是写之前的。${same}`;
    }
    function lines(q, t) {
      const c = q.c, s = q.at[t], e = V.p.log[t - 1], out = [], i = RV.decode(q.insn), op = c && !c.illegal && i ? i.name : '';
      if (s === 'IF') out.push(`取指：按 pc = ${RV.addr(q.pc)} 从存储器读出机器码 0x${RV.hex8(q.insn)}。`);
      else if (c.illegal) out.push(s === 'WB' ? '不认识的指令走到了最后，处理器在这里停机。' : s === 'ID' ? '译码器不认识它：别的控制信号全部清零，只带着“非法”这个记号往后走。' : '它不做任何事，只是往后走。');
      else if (s === 'ID') {
        const uses = [c.use1 && c.rs1 && `${reg(c.rs1)} = ${val(c.rs1, q.v1)}`, c.use2 && c.rs2 && `${reg(c.rs2)} = ${val(c.rs2, q.v2)}`].filter(Boolean), late = q.ops.filter(o => o.from !== 'BYP' && o.right !== [0, q.v1, q.v2][o.k]);
        out.push('译码' + (uses.length ? `，同时从寄存器堆读出 ${uses.join('、')}。` : '。它不用读寄存器。'));
        if (!e.stall && late.length) out.push(late.map(o => reg(o.reg)).join('、') + ' 读到的是旧值：新值还在前面的指令手里。');
      } else if (s === 'EX') {
        if (c.halt) out.push('ebreak：让后面取进来的两条作废，不再取新的指令；等它走到 WB 就停机。');
        else if (c.branch) out.push(`比较 ${val(c.rs1, q.a)} 和 ${val(c.rs2, q.b)}：${q.taken ? `成立，把 pc 改成 ${RV.addr(q.next)}` : '不成立，接着往下取'}。`);
        else if (c.jump) out.push(`把 pc 改成 ${RV.addr(q.next)}${c.rd ? `，返回地址 ${RV.addr(q.result)} 带着往后走` : ''}。`);
        else if (c.load || c.store) out.push(`算出地址 ${reg(c.rs1)} ${c.imm < 0 ? '−' : '+'} ${Math.abs(c.imm)} = ${RV.addr(q.result)}。`);
        else out.push(op === 'fence' ? '这条指令在这里没有事做。' : `ALU 算出 ${c.rd ? val(c.rd, q.result) : RV.num(q.result)}。`);
        q.ops.forEach(o => out.push(source(o, q)));
        if (e.redirect && !e.x.shadow) out.push(V.sw.flush ? '后面两条已经顺着原来的方向取进来了，作废：白费 2 个周期。' : 'flush 关着，后面两条已经取进来的指令会照常执行下去。');
      } else if (s === 'MEM') out.push(c.load ? `从 ${RV.addr(q.result)} 读出 ${val(c.rd, q.wb)}，周期末尾才拿到。` : c.store ? `把 ${val(c.rs2, c.f3 === 2 ? q.b : q.b & (c.f3 ? 65535 : 255))} 写进 ${RV.addr(q.result)}。` : '不访问存储器，结果往后传。');
      else out.push(q.wrote ? `把 ${val(c.rd, q.wb)} 写进 ${reg(c.rd)}。` : c.halt ? '走完了，停机。' : '没有寄存器要写。');
      if (e.stall && e.d === q) out.push(`stall：它要用 ${reg(e.x.c.rd)}，前面${short(e.x)}的取数指令要到下个周期才读得到。留在 ID 再等一个周期，往 EX 送一个 bubble。`);
      if (e.stall && e.f === q) out.push('前面一条在 ID 停住了，它也只能留在 IF 等着。');
      if (q.killed === t) out.push(`${name(e.x)} 正在 EX${e.x.c.halt ? '，它是 ebreak' : '，决定跳走'}：这条是多取的，作废。`);
      if (q.shadow && V.order.has(q.id)) out.push('它本来不该执行：前面的跳转已经成立了。');
      if (s === 'WB' && q.verdict === 'wrong') out.push(q.want[2] && q.want[3] !== q.wb ? `写错了：应当是 ${val(q.want[2], q.want[3])}。` : '写进存储器的地址或者数据不对。');
      return out;
    }
    function explain() {
      told.innerHTML = '';
      if (!V.p || !V.sel) return;
      const [id, t] = V.sel, q = row(id), e = V.p.log[t - 1];
      told.appendChild(h('h4', { text: `第 ${t} 个周期，${q.at[t]} 级：${name(q)}` }));
      lines(q, t).forEach(s => told.appendChild(h('p', { text: s })));
      const body = [['IF', e.f], ['ID', e.d], ['EX', e.x], ['MEM', e.m], ['WB', e.w]].map(([s, z]) => h('tr', { style: z === q ? 'font-weight:700' : null }, [h('td', { style: 'width:62px;white-space:nowrap' }, [h('span', { class: 'k', style: `background:var(--${ROLE[s]})` }), s]), h('td', { class: 'src', style: 'max-width:340px', title: z ? '点它，看它在做什么' : null, onclick: z ? () => pick(z.id, t) : () => { }, text: z ? text(z) : '（bubble）' })]));
      told.appendChild(h('table', { style: 'margin-top:6px' }, [h('tbody', null, body)]));
    }

    // ═════════════════════════ 结果对不对、周期花在哪里 ═════════════════════════
    function verdict() {
      warn.innerHTML = ''; result.innerHTML = '';
      grid.style.display = legend.style.display = under.style.display = V.p ? '' : 'none';
      const note = (cls, t) => warn.appendChild(h('div', { class: 'pg-warn ' + cls, text: t }));
      if (!V.p) { note('plain', V.sig === 'platform' ? '流水线这一栏只配了小机器的存储器地图：在上面把机器换成“小机器”，这里就有内容。' : '程序里还有错误，改好之后这里才有内容。'); return; }
      const p = V.p, j = V.j, off = SWITCHES.filter(([k]) => !V.sw[k]).map(s => s[1]), end = p.log.length && p.log[p.log.length - 1].w;
      if (p.end === 'illegal') { const i = end && RV.decode(end.insn); note('plain', `这条流水线只实现了 RV32I，走到${end ? ` ${name(end)} ` : '一条不认识的指令'}就停机了${i && /^(mul|div|rem)/.test(i.name) ? '：乘除法不在 RV32I 里' : i && /^(csr|ecall|mret|wfi)/.test(i.name) ? '：它还不会处理 CSR 和 trap' : ''}。上面的模拟器认得更多。`); }
      if (p.end === 'limit') note('plain', `跑了 ${LIMIT} 个周期还没有停机，只算到这里。${V.sw.flush && V.sw.forward && V.sw.stall ? '程序可能在等输入，也可能是死循环。' : '关掉开关之后，循环的条件也可能算错，于是永远出不来。'}`);
      result.appendChild(h('h4', { text: off.length ? `关着 ${off.join('、')}，结果还对吗？` : '结果对不对' }));
      if (!j.first && !j.regs.length) {
        result.appendChild(h('p', { text: off.length ? '还是对的：这个程序正好用不到关掉的那一样。' : j.note ? `逐条执行时这个程序自己就停在半路：${j.note}` : '每一条指令的结果都和逐条执行时相同。' }));
        if (!off.length) result.appendChild(h('p', { class: 'dim', text: '试着关掉上面的一个开关，看哪一条开始算错。' }));
        return;
      }
      const f = j.first;
      if (f) {
        const say = f.verdict === 'extra' ? `${name(f)} 本来不该执行。` : f.verdict === 'astray' ? `从 ${name(f)} 开始走错了路。` : `${name(f)} 的结果不对${f.want[2] && f.want[3] !== f.wb ? `：得到 ${val(f.want[2], f.wb)}，应当是 ${val(f.want[2], f.want[3])}` : ''}。`;
        result.appendChild(h('p', null, ['第一处错：', say, ' ', btn('去看它', '在时空图里选中它', () => pick(f.id, when(f, 'EX')))]));
      }
      if (j.regs.length) {
        const some = j.regs.slice(0, 9);
        result.appendChild(h('table', null, [h('thead', null, [h('tr', null, [h('th', { text: '停机时' }), h('th', { class: 'r', text: '得到' }), h('th', { class: 'r', text: '应当是' })])]),
          h('tbody', null, some.map(([n, got, want]) => h('tr', null, [h('td', { class: 'mono', text: reg(n) }), h('td', { class: 'r', style: 'color:var(--hot);font-weight:700', text: val(n, got) }), h('td', { class: 'r', text: val(n, want) })])))]));
        if (j.regs.length > some.length) result.appendChild(h('p', { class: 'dim', text: `还有 ${j.regs.length - some.length} 个寄存器也不对。` }));
      } else if (p.end !== 'limit') result.appendChild(h('p', { text: '停机时的寄存器倒是都对：错的只是中间的几步，或者写进存储器的内容。' }));
    }
    function account() {
      bill.innerHTML = '';
      if (!V.p) return;
      const p = V.p, flush = V.sw.flush ? 2 * p.redirects : 0, rest = p.t - p.insns - p.stalls - flush;
      bill.appendChild(h('h4', { text: '周期花在哪里' }));
      if (!p.insns) { bill.appendChild(h('p', { text: '一条指令都没有执行完。' })); return; }
      bill.appendChild(h('div', { class: 'pg-cpi' }, [`CPI ${(p.t / p.insns).toFixed(2)}`, h('small', { text: `${p.t} 个周期，${p.insns} 条指令` })]));
      const parts = [['执行指令，每条 1 个', p.insns, 'comb'], ['load-use stall，每次 1 个', p.stalls, 'gold'], ['flush，每次 2 个', flush, 'hot'], [p.end === 'halt' ? '开头，第一条走到 WB 之前' : '开头和没走完的', rest, 'line']];
      bill.appendChild(h('div', { class: 'pg-bar1', 'aria-hidden': 'true' }, parts.filter(x => x[1]).map(([, n, c]) => h('i', { style: `width:${100 * n / p.t}%;background:var(--${c})` }))));
      bill.appendChild(h('table', null, [h('tbody', null, parts.map(([t, n, c]) => h('tr', null, [h('td', null, [h('span', { class: 'k', style: `background:var(--${c})` }), t]), h('td', { class: 'r', text: String(n) })])))]));
      const per = new Map();
      for (const [pc, k] of p.cost) if (k.stall || k.flush) { const n = V.lineOf.get(pc), id = n || 'pc' + pc, o = per.get(id) || { n, pc, stall: 0, flush: 0 }; o.stall += k.stall; o.flush += k.flush; per.set(id, o); }
      const top = [...per.values()].sort((a, b) => b.stall + b.flush - a.stall - a.flush || a.pc - b.pc);
      if (!top.length) return;
      bill.appendChild(h('h4', { style: 'margin-top:9px', text: '白费周期的行' }));
      bill.appendChild(h('table', null, [h('tbody', null, top.slice(0, 6).map(o => {
        const insn = p.dv.getUint32(o.pc & 0xFFFC, true);
        return h('tr', null, [h('td', { class: 'src', title: o.n ? '点它，到编辑器里看这一行' : null, onclick: () => o.n && hooks.goLine(o.n), text: (o.n ? `${o.n}　` : '') + text({ insn, pc: o.pc }) }),
          h('td', { class: 'r', text: [o.stall && `stall ${o.stall}`, o.flush && `flush ${o.flush}`].filter(Boolean).join('，') })]);
      }))]));
      if (top.length > 6) bill.appendChild(h('p', { class: 'dim', text: `还有 ${top.length - 6} 行。` }));
    }

    let wait = 0;
    addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(draw, 150); });
    return {
      show, state: V, pick, jump, flip, refresh: draw,
      /* 模拟器执行到第几条了：在图上给下一条做个记号，选中它的 EX，走出画面时跟过去 */
      mark(count) {
        if (count === V.count) return;
        V.count = count;
        const q = V.p && V.p.retired[count];
        if (q) V.sel = [q.id, when(q, 'EX')];
        follow(); draw(); explain();
      }
    };
  };
})();
