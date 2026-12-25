/* 实验台的“讲解员”：用一句话说出一条指令刚刚做了什么；把机器码切成字段；给常见的笔误补一句提示。只处理文字，不碰页面。
     const before = RV.peek(sim); sim.advance(); RV.say(before, sim.r, sim, 地址 → 标号)     句子里的数都取自执行前后的真实状态 */
(function () {
  'use strict';
  const LAB = window.LAB = window.LAB || {}, RV = LAB.rv = LAB.rv || {};
  const abi = n => RV.tables().abi[n], hex = v => '0x' + (v >>> 0).toString(16);
  /* 小的数写十进制（有符号），大的写十六进制 */
  const num = v => Math.abs(v | 0) < 100000 ? String(v | 0).replace('-', '−') : hex(v);
  const uns = v => v >>> 0 < 100000 ? String(v >>> 0) : hex(v);
  const addr = v => '0x' + (v >>> 0).toString(16).padStart(v >>> 0 > 0xFFFF ? 8 : 4, '0');
  const neg = s => s.startsWith('−') ? `(${s})` : s;
  RV.num = num; RV.addr = addr;

  RV.peek = function (sim) {
    const pc = sim.pc, ok = sim.inRam(pc, 2), at = pc - sim.base;
    let raw = ok ? sim.ram[at] | sim.ram[at + 1] << 8 : 0;
    if (ok && ((raw & 3) === 3 || !sim.c) && sim.inRam(pc + 2, 2)) raw = sim.dv.getUint32(at, true);
    const i = ok ? RV.decode(raw) : null;
    return { pc, raw, ok, i, a: i ? sim.x[i.rs1] : 0, b: i ? sim.x[i.rs2] : 0, priv: sim.priv, mstatus: sim.csr.mstatus, tx: sim.dev.tx.length };
  };

  /* 一个地址是谁的 */
  RV.region = function (a, sim) {
    if (sim && sim.inRam(a, 1)) return '';
    const at = [[0x10000000, 0x100, '串口'], [0x02000000, 0x10000, '定时器 CLINT'], [0x0C000000, 0x400000, '中断控制器 PLIC'], [0x00100000, 0x1000, '关机口']].find(r => a >= r[0] && a < r[0] + r[1]);
    return at ? at[2] : '什么都没有的地方';
  };

  const COMPARE = { beq: ['等于', '='], bne: ['不等于', '≠'], blt: ['小于', '<'], bge: ['大于等于', '≥'], bltu: ['小于', '<'], bgeu: ['大于等于', '≥'] };
  const OPS = { add: '+', sub: '−', and: '&', or: '|', xor: '^', sll: '<<', srl: '>>', sra: '>>>', mul: '×' };
  const CAUSE_WHY = {
    0: '跳转目标不是 4 的倍数', 1: '取指的地址不在存储器里', 2: '处理器不认识这个机器码', 3: 'ebreak 断点', 4: '读的地址不是访问宽度的整数倍', 5: '读的地址上什么都没有',
    6: '写的地址不是访问宽度的整数倍', 7: '写的地址上什么都没有', 8: 'U 态执行了 ecall', 11: 'M 态执行了 ecall'
  };
  RV.causeWhy = n => CAUSE_WHY[n] || '';
  const char = v => v > 32 && v < 127 ? `（字符 ${String.fromCharCode(v)}）` : v === 10 ? '（换行符）' : v === 32 ? '（空格）' : '';

  function alu(name, rd, left, right, a, b, v) {
    const bitwise = ['and', 'or', 'xor'].includes(name), f = bitwise ? hex : num, shift = /^s[lr][la]$/.test(name), n = b & 31;
    switch (name) {
      case 'slt': case 'sltu': {
        const g = name === 'slt' ? num : uns;
        return `${left} 小于 ${right} 吗（按${name === 'slt' ? '有' : '无'}符号数比）？${g(a)} < ${g(b)} ${v ? '成立' : '不成立'}，${rd} = ${v}`;
      }
      case 'mulh': case 'mulhu': case 'mulhsu':
        return `${left} × ${right} 的 64 位乘积只取高 32 位（${{ mulh: '两个都当有符号数', mulhu: '两个都当无符号数', mulhsu: '前一个有符号、后一个无符号' }[name]}）：${rd} = ${num(v)}`;
      case 'div': case 'divu': {
        const g = name === 'div' ? num : uns;
        if (b === 0) return `除以 0：RISC-V 不报错，规定商是全 1，${rd} = ${num(v)}`;
        if (name === 'div' && a === 0x80000000 && b === 0xFFFFFFFF) return `−2147483648 ÷ −1 放不下，规定得回被除数：${rd} = ${num(v)}`;
        return `${rd} = ${left} ÷ ${right} = ${g(a)} ÷ ${neg(g(b))} = ${g(v)}（向零取整）`;
      }
      case 'rem': case 'remu': {
        const g = name === 'rem' ? num : uns;
        return b === 0 ? `除以 0：规定余数就是被除数，${rd} = ${g(v)}` : `${rd} = ${g(a)} 除以 ${neg(g(b))} 的余数 = ${g(v)}`;
      }
    }
    if (shift) return `${left} = ${name === 'sra' ? num(a) : hex(a)}，${name === 'sll' ? `左移 ${n} 位` : name === 'srl' ? `逻辑右移 ${n} 位（高位补 0）` : `算术右移 ${n} 位（高位补符号位）`}：${rd} = ${name === 'sra' ? num(v) : hex(v)}`;
    return `${rd} = ${left} ${OPS[name]} ${right} = ${f(a)} ${OPS[name]} ${bitwise ? f(b) : neg(f(b))} = ${f(v)}`;
  }

  RV.say = function (before, r, sim, label) {
    const name = label || (() => ''), place = a => { const n = name(a); return n ? `${n}（${addr(a)}）` : addr(a); };
    if (r.intr >= 0) {
      const which = { 3: '软件中断', 7: '定时器中断', 11: '外部中断' }[r.intr];
      return `${which}来了：原来要执行的 ${place(before.pc)} 记进 mepc，处理器转去 handler，刚执行完它的第一条指令（${addr(r.pc)}）`;
    }
    const i = before.i;
    if (r.trap >= 0) {
      const why = r.trap === 2 && i ? i.name.startsWith('csr') ? `没有 ${RV.disasm(r.insn).split(/[ ,]+/)[2]} 这个 CSR，或者不许这样访问它` : `这台机器没有 ${i.name} 这条指令，或者现在不许用` : CAUSE_WHY[r.trap];
      return `异常 ${r.trap}：${why}。这条指令没有生效；它的地址 ${addr(r.pc)} 记进 mepc，编号 ${r.trap} 记进 mcause，跳到 mtvec 指的 ${place(r.nextPc)}`;
    }
    const n = i.name, rd = abi(i.rd), rs1 = abi(i.rs1), rs2 = abi(i.rs2), { a, b } = before, v = r.rdVal;
    const dropped = t => i.rd === 0 ? t + '；不过目的寄存器是 zero，结果被丢掉' : t;
    const val = (k, x) => k === 1 || k === 2 ? addr(x) : num(x);                 // ra、sp 里放的是地址，写成十六进制
    const f = RV.ALU[RV.ALU_IMM[n] || n], real = f ? f(a, RV.ALU_IMM[n] ? i.imm >>> 0 : b) >>> 0 : v;      // 写 zero 时记录里是 0，这里要的是算出来的数
    if (n === 'addi') {
      if (i.rd === 0 && i.rs1 === 0 && i.imm === 0) return '空操作：什么都不改，只有 pc 往下走';
      if (i.rs1 === 0) return dropped(`把常数 ${num(i.imm)} 装进 ${rd}`);
      if (i.imm === 0) return dropped(`把 ${rs1} 的值 ${val(i.rs1, a)} 复制到 ${rd}`);
      if (i.rd === 2 && i.rs1 === 2) return `栈指针 sp ${i.imm < 0 ? `往下挪 ${-i.imm} 个字节，借出一块栈空间` : `往上挪 ${i.imm} 个字节，还回栈空间`}：${addr(a)} → ${addr(v)}`;
    }
    if (n === 'sltiu' && i.imm === 1) return dropped(`${rs1} 等于 0 吗？它是 ${num(a)}，${real ? '是' : '不是'}，${rd} = ${real}`);
    if (n === 'sltu' && i.rs1 === 0) return dropped(`${rs2} 不等于 0 吗？它是 ${uns(b)}，${real ? '不等于' : '就是 0'}，${rd} = ${real}`);
    if (n === 'xori' && i.imm === -1) return dropped(`把 ${rs1} 的每一位取反：${hex(a)} → ${hex(real)}，写进 ${rd}`);
    if (n === 'addi' && i.imm < 0) return dropped(`${rd} = ${rs1} − ${-i.imm} = ${num(a)} − ${-i.imm} = ${num(real)}`);
    if (RV.ALU_IMM[n]) return dropped(alu(RV.ALU_IMM[n], rd, rs1, /^(and|or|xor)i$/.test(n) ? hex(i.imm) : n === 'sltiu' ? uns(i.imm) : num(i.imm), a, i.imm >>> 0, real));
    if (n === 'add' && i.rs1 === 0) return dropped(`把 ${rs2} 的值 ${val(i.rs2, b)} 复制到 ${rd}`);
    if (n === 'sub' && i.rs1 === 0) return dropped(`${rd} = −${rs2} = ${num(real)}`);
    if (RV.ALU[n]) return dropped(alu(n, rd, rs1, rs2, a, b, real));
    if (n === 'lui') return dropped(`把 ${hex(i.imm >>> 12)} 放进 ${rd} 的高 20 位，低 12 位补 0：${rd} = ${hex(i.imm)}`);
    if (n === 'auipc') return dropped(`${rd} = 这条指令的地址 ${addr(r.pc)} + ${hex(i.imm)} = ${hex(r.pc + i.imm)}`);
    if (RV.TAKEN[n]) {
      const [word, sign] = COMPARE[n], g = n.endsWith('u') ? uns : num, yes = RV.TAKEN[n](a, b), l = i.rs1 ? rs1 : '0', q = i.rs2 ? rs2 : '0';
      return `${l} ${word} ${q} 吗${n.endsWith('u') ? '（当无符号数比）' : ''}？${g(a)} ${sign} ${g(b)} ${yes ? `成立，跳到 ${place(r.nextPc)}` : '不成立，不跳，接着执行下一条'}`;
    }
    if (n === 'jal') return i.rd === 0 ? `跳到 ${place(r.nextPc)}，不留返回地址` : `调用 ${place(r.nextPc)}：先把返回地址 ${addr(v)} 存进 ${rd}，再跳过去`;
    if (n === 'jalr') {
      if (i.rd === 0 && i.rs1 === 1 && i.imm === 0) return `函数返回：跳回 ra 里存的地址 ${place(r.nextPc)}`;
      const to = `${rs1}${i.imm ? ` ${i.imm < 0 ? '−' : '+'} ${Math.abs(i.imm)}` : ''} = ${place(r.nextPc)}`;
      return i.rd === 0 ? `跳到 ${to}` : `把返回地址 ${addr(v)} 存进 ${rd}，跳到 ${to}`;
    }
    const where = `${rs1}${i.imm ? ` ${i.imm < 0 ? '−' : '+'} ${Math.abs(i.imm)}` : ''} = ${place(r.memAddr)}`, who = RV.region(r.memAddr, sim);
    const size = { 1: 1, 3: 2, 15: 4 }[r.rmask || r.wmask];
    if (/^l(b|h|w|bu|hu)$/.test(n)) {
      const got = n === 'lb' ? r.rdata << 24 >> 24 : n === 'lh' ? r.rdata << 16 >> 16 : r.rdata;
      const wide = n === 'lw' ? val(i.rd, got) : `${hex(r.rdata)}，${n.endsWith('u') ? '高位补 0' : '按符号位扩展'}，得 ${num(got)}${n === 'lbu' ? char(got) : ''}`;
      return dropped(`从 ${where}${who ? `（${who}）` : ''} 读 ${size} 个字节：${wide}，写进 ${rd}`);
    }
    if (/^s[bhw]$/.test(n)) {
      const data = n === 'sw' ? `${rs2} 的值 ${val(i.rs2, b)}` : `${rs2} 的低 ${8 * size} 位 ${hex(r.wdata)}${n === 'sb' ? char(r.wdata) : ''}`;
      if (sim.dev.tx.length > before.tx) return `把 ${data}写到串口 ${addr(r.memAddr)}：控制台上多了一个字符`;
      return `把 ${data} 写到 ${where}${who ? `（${who}）` : `，占 ${size} 个字节`}`;
    }
    if (n.startsWith('csr')) {
      const csr = RV.disasm(r.insn).split(/[ ,]+/)[2], src = n.endsWith('i') ? i.rs1 : a;
      if (n[4] !== 'w' && i.rs1 === 0) return i.rd ? `把 ${csr} 的值 ${hex(v)} 读进 ${rd}` : `读了一下 ${csr}，没有留下结果`;
      const does = { w: `写成 ${hex(src)}`, s: `中 ${hex(src)} 里为 1 的那几位置 1`, c: `中 ${hex(src)} 里为 1 的那几位清 0` }[n[4]];
      return `${i.rd ? `把 ${csr} 原来的值 ${hex(v)} 读进 ${rd}，再` : ''}把 ${csr} ${does}`;
    }
    if (n === 'ebreak') return '停机：这台机器约定，执行到 ebreak 就停下来';
    if (n === 'mret') return `从 handler 返回：跳回 mepc 里的 ${place(r.nextPc)}，中断开关恢复成进 handler 之前的样子${sim.priv === 0 ? '，回到 U 态' : ''}`;
    if (n === 'wfi') return '等中断：没有别的事可做，把时间拨到下一次定时器到点';
    if (n === 'lr.w') return `从 ${place(r.memAddr)} 读出 ${num(v)} 到 ${rd}，并且“预约”这个地址`;
    if (n === 'sc.w') return v === 0 ? `预约还在：把 ${rs2} 的值 ${num(b)} 写到 ${place(r.memAddr)}，${rd} = 0 表示成功` : `预约已经不在了：什么都没写，${rd} = 1 表示失败`;
    if (n.startsWith('amo')) return `一口气做完读、算、写：${place(r.memAddr)} 原来是 ${num(r.rdata)}${i.rd ? `（交给 ${rd}）` : ''}，现在改成 ${num(r.wdata)}`;
    if (n === 'fence' || n === 'fence.i') return `${n}：规定前后访存的次序。这台机器一条一条地执行，本来就有次序，没有事要做`;
    return RV.disasm(r.insn, r.pc);
  };

  // ───────────────────────── 机器码的字段 ─────────────────────────
  const bin = (raw, hi, lo) => ((raw >>> lo & 2 ** (hi - lo + 1) - 1) >>> 0).toString(2).padStart(hi - lo + 1, '0');
  const FORMAT = { R: 'R 型', I: 'I 型', SH: 'I 型（移位）', L: 'I 型', S: 'S 型', B: 'B 型', U: 'U 型', J: 'J 型', CSR: 'I 型（CSR）', CSRI: 'I 型（CSR）', AMO: 'R 型（原子）', LR: 'R 型（原子）', FENCE: 'I 型（fence）', SYS: '系统指令', FENCEI: 'I 型' };
  /* [{hi, lo, name, role, bits, says}, …]，从高位到低位；role 是页面配色里的角色 */
  RV.fields = function (raw) {
    raw >>>= 0;
    const i = RV.decode(raw), out = [], add = (hi, lo, name, role, says) => out.push({ hi, lo, name, role, bits: bin(raw, hi, lo), says: says || '' });
    if (!i) {
      if ((raw & 3) === 3) { add(31, 7, '？', 'io'); add(6, 0, 'opcode', 'io', '认不出'); } else add(15, 0, '？', 'io', '认不出');
      return { format: '不是合法的指令', groups: out };
    }
    const reg = n => `x${n} = ${abi(n)}`;
    if (i.size === 2) {
      const row = RV.rvcRow(i.alias);
      for (const [hi, lo, piece] of row.pieces) {
        if (/^[01]+$/.test(piece)) add(hi, lo, lo === 0 ? 'op' : hi === 15 ? 'funct3' : '固定', lo === 0 ? 'io' : 'ctl');
        else if (piece.includes('[')) add(hi, lo, piece.replace('uimm', 'imm'), 'gold', `imm = ${i.imm}`);
        else { const k = piece.replace(/'/g, '').split('/')[0]; add(hi, lo, piece, k === 'rd' ? 'seq' : k === 'rs1' ? 'comb' : 'data', reg(i[k])); }
      }
      return { format: `压缩指令，等于 ${i.name}`, groups: out };
    }
    const k = i.kind, imm = `imm = ${i.imm}`, op = () => add(6, 0, 'opcode', 'io', '大类'), rd = () => add(11, 7, 'rd', 'seq', reg(i.rd)), f3 = () => add(14, 12, 'funct3', 'ctl', '细分'),
      rs1 = () => add(19, 15, 'rs1', 'comb', reg(i.rs1)), rs2 = () => add(24, 20, 'rs2', 'data', reg(i.rs2));
    if (k === 'R') { add(31, 25, 'funct7', 'ctl', '细分'); rs2(); rs1(); f3(); rd(); }
    else if (k === 'S') { add(31, 25, 'imm[11:5]', 'gold', imm); rs2(); rs1(); f3(); add(11, 7, 'imm[4:0]', 'gold'); }
    else if (k === 'B') { add(31, 31, 'imm[12]', 'gold'); add(30, 25, 'imm[10:5]', 'gold', imm); rs2(); rs1(); f3(); add(11, 8, 'imm[4:1]', 'gold'); add(7, 7, 'imm[11]', 'gold'); }
    else if (k === 'U') { add(31, 12, 'imm[31:12]', 'gold', hex(i.imm >>> 12)); rd(); }
    else if (k === 'J') { add(31, 31, 'imm[20]', 'gold'); add(30, 21, 'imm[10:1]', 'gold', imm); add(20, 20, 'imm[11]', 'gold'); add(19, 12, 'imm[19:12]', 'gold'); rd(); }
    else if (k === 'SH') { add(31, 25, 'funct7', 'ctl', '细分'); add(24, 20, 'shamt', 'gold', `移 ${i.imm} 位`); rs1(); f3(); rd(); }
    else if (k === 'AMO' || k === 'LR') { add(31, 27, 'funct5', 'ctl', '细分'); add(26, 26, 'aq', 'ctl'); add(25, 25, 'rl', 'ctl'); if (k === 'LR') add(24, 20, '全 0', 'io'); else rs2(); rs1(); f3(); rd(); }
    else if (k === 'CSR' || k === 'CSRI') { add(31, 20, 'csr', 'gold', RV.disasm(raw).split(/[ ,]+/)[2]); if (k === 'CSR') rs1(); else add(19, 15, 'uimm', 'comb', `数 ${i.rs1}`); f3(); rd(); }
    else if (k === 'SYS') { add(31, 20, 'funct12', 'ctl', '细分'); add(19, 7, '全 0', 'io'); }
    else if (k === 'FENCE') { add(31, 28, 'fm', 'ctl'); add(27, 24, 'pred', 'gold'); add(23, 20, 'succ', 'gold'); rs1(); f3(); rd(); }
    else { add(31, 20, 'imm[11:0]', 'gold', imm); rs1(); f3(); rd(); }
    op();
    return { format: FORMAT[k], groups: out };
  };

  // ───────────────────────── 报错之外再提醒一句 ─────────────────────────
  const WIDE = { '，': ',', '：': ':', '（': '(', '）': ')', '；': ';', '。': '.', '＃': '#', '“': '"', '”': '"', '‘': "'", '’': "'", '、': ',', '－': '-', '＋': '+', '　': ' ' };
  RV.advice = function (line, msg) {
    const code = line.replace(/"(?:\\.|[^"\\])*"/g, '').replace(/(#|\/\/).*$/, ''), wide = Array.from(code).find(c => WIDE[c]);
    if (wide) return wide === '　' ? '这一行里有全角空格，换成普通空格' : `这一行里有全角的“${wide}”，汇编里要用半角的 ${WIDE[wide]}`;
    if (/;/.test(code) && /未知的指令|操作数/.test(msg)) return '一行只能写一条指令，行末也不用分号';
    if (/^\s*(\w+)\s+\S+\s+\S+/.test(code) && !code.includes(',') && /操作数/.test(msg)) return '操作数之间要用逗号隔开';
    if (/^\s*subi\b/.test(code)) return '没有 subi：减一个常数就写 addi 加它的相反数';
    if (/^\s*[A-Za-z_]\w*\s*$/.test(code) && /未知的指令/.test(msg)) return '如果这是一个标号，后面要加冒号';
    if (/^\s*\w+\s*=/.test(code)) return '给常数起名字用 .equ 名字, 值';
    if (/^\s*(push|pop)\b/.test(code)) return 'RV32 没有 push / pop：先 addi sp, sp, -16，再用 sw 存';
    if (/^\s*(mov|move|ldr|str|cmp|bl|b)\b/.test(code) && /未知的指令/.test(msg)) return '这是别的处理器的写法。RISC-V 里复制用 mv，读写内存用 lw / sw，比较和跳转合在一条 beq / blt 里，调用用 call';
    if (/立即数 -?\d+ 超出范围 \[-2048, 2047\]/.test(msg)) return '12 位立即数只能放 −2048 到 2047；更大的数先用 li 装进一个寄存器';
    return '';
  };
})();
