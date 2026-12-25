/* 实验台的指令集模拟器：tools/rvsim.py 和 tools/rv_devices.py 的 JavaScript 版，逐条指令得到同样的退休记录。
   译码表从 rvsim.py 导出；两边是否一致由 tools/test_playground.py 核对。这个文件不碰页面，node 里也能运行。
     const s = new RV.Sim({map: 'small', isa: 'rv32im_zicsr'}); s.load(bytes); s.step(); s.r 是这条指令的退休记录（每一步都用同一个对象）
   最后的 RV.Machine 给它加上“退一步”。把机器码切成字段、用一句话讲解，在 playground_say.js 里。 */
(function () {
  'use strict';
  const LAB = window.LAB = window.LAB || {}, RV = LAB.rv = LAB.rv || {};
  let ABI, KINDS, BY_OPCODE, CSR_NAMES, OTHER_CSRS, CAUSES;
  const hex8 = v => (v >>> 0).toString(16).padStart(8, '0');
  RV.hex8 = hex8;

  // ───────────────────────── 译码与反汇编 ─────────────────────────
  RV.loadSim = function (t) {
    ABI = t.abi; KINDS = t.kinds; CSR_NAMES = t.csrNames; OTHER_CSRS = t.otherCsrs; CAUSES = t.causes;
    BY_OPCODE = new Map();
    for (const [name, [kind, match]] of Object.entries(t.insns)) {
      const op = match & 0x7F;
      if (!BY_OPCODE.has(op)) BY_OPCODE.set(op, []);
      BY_OPCODE.get(op).push([KINDS[kind][0], match, name, kind]);
    }
    decoded.clear();
  };
  const sx = (v, n) => v << 32 - n >> 32 - n;
  function immediate(kind, i) {
    switch (kind) {
      case 'S': return sx(i >>> 25 << 5 | i >>> 7 & 31, 12);
      case 'B': return sx(i >>> 31 << 12 | (i >>> 7 & 1) << 11 | (i >>> 25 & 63) << 5 | (i >>> 8 & 15) << 1, 13);
      case 'U': return i & 0xFFFFF000;
      case 'J': return sx(i >>> 31 << 20 | (i >>> 12 & 255) << 12 | (i >>> 20 & 1) << 11 | (i >>> 21 & 1023) << 1, 21);
      case 'SH': return i >>> 20 & 31;
      case 'CSR': case 'CSRI': return i >>> 20;
      default: return sx(i >>> 20, 12);
    }
  }
  const decoded = new Map();
  /* 机器码 → {name, rd, rs1, rs2, imm, size, alias, kind, …}；不认识返回 null。同一个机器码只译一次 */
  function decode(raw) {
    raw >>>= 0;
    if (decoded.has(raw)) return decoded.get(raw);
    let i = null;
    if ((raw & 3) !== 3) {
      const c = RV.expand16(raw & 0xFFFF);
      if (c) i = { name: c.like, rd: c.rd, rs1: c.rs1, rs2: c.rs2, imm: c.imm, size: 2, alias: c.name, operands: c.name === 'c.nop' && !c.imm ? '' : c.operands, kind: 'C' };
    } else {
      for (const [mask, match, name, kind] of BY_OPCODE.get(raw & 0x7F) || []) {
        if ((raw & mask) >>> 0 === match) i = { name, rd: raw >>> 7 & 31, rs1: raw >>> 15 & 31, rs2: raw >>> 20 & 31, imm: immediate(kind, raw), size: 4, alias: '', operands: KINDS[kind][1], kind };
      }
    }
    if (i) { i.raw = raw; i.run = EXEC[i.name]; i.needs = needs(i); }
    if (decoded.size > 200000) decoded.clear();
    decoded.set(raw, i);
    return i;
  }
  RV.decode = decode;
  function needs(i) {
    return i.size === 2 ? 'c' : /^(mul|div|rem)/.test(i.name) ? 'm' : /^(lr|sc|amo)/.test(i.name) ? 'a' : i.name === 'fence.i' ? 'zifencei' :
      /^csr|^mret$|^wfi$/.test(i.name) ? 'zicsr' : '';
  }
  const fenceSet = b => 'iorw'.split('').filter((c, k) => b >> 3 - k & 1).join('') || '0';
  /* 规范写法（不还原伪指令）。给出 pc 时，分支和 jal 的目标写成绝对地址 */
  function disasm(raw, pc) {
    raw >>>= 0;
    const i = decode(raw);
    if (!i) return (raw & 3) === 3 || raw > 0xFFFF ? '.word 0x' + hex8(raw) : '.half 0x' + raw.toString(16).padStart(4, '0');
    if (raw === 0x0100000F) return 'pause';
    const show = w => {
      switch (w) {
        case 'rd': return ABI[i.rd];
        case 'rs1': return ABI[i.rs1];
        case 'rs2': return ABI[i.rs2];
        case 'target': return pc === undefined ? '.' + (i.imm < 0 ? '' : '+') + i.imm : '0x' + (pc + i.imm >>> 0).toString(16);
        case 'imm': return String(i.imm);
        case 'uimm': return String(i.rs1);
        case 'hi20': return '0x' + (i.imm >>> 12).toString(16);
        case 'csr': return CSR_NAMES[i.imm] || OTHER_CSRS[i.imm] || '0x' + (i.imm & 0xFFF).toString(16);
        case 'sets': return fenceSet(raw >>> 24 & 15) + ', ' + fenceSet(raw >>> 20 & 15);
        default: return w;
      }
    };
    const order = (raw & 0x7F) === 0x2F ? ['', '.rl', '.aq', '.aqrl'][raw >>> 25 & 3] : '';
    return ((i.alias || i.name + order) + ' ' + i.operands.replace(/[a-z]+[0-9]*/g, show)).trimEnd();
  }
  RV.disasm = disasm;

  // ───────────────────────── 设备：关机口、CLINT、PLIC、串口 ─────────────────────────
  const FINISHER = 0x00100000, CLINT = 0x02000000, PLIC = 0x0C000000, UART = 0x10000000;
  const RANGES = [[FINISHER, 0x1000], [CLINT, 0x10000], [PLIC, 0x400000], [UART, 0x100]];
  const MSIP = 8, MTIP = 128, MEIP = 2048, UART_SOURCE = 10, M64 = (1n << 64n) - 1n;
  const half = (v, addr) => Number(BigInt.asUintN(32, addr & 4 ? v >> 32n : v));
  const withHalf = (old, addr, word) => addr & 4 ? old & 0xFFFFFFFFn | BigInt(word) << 32n : old & ~0xFFFFFFFFn & M64 | BigInt(word);

  class Devices {
    constructor(sim) {
      this.sim = sim;
      // mtime 每条指令加 1：记成 timeOff + 已执行的指令数，不用每步都加；timerAt 是它追上 mtimecmp 的那一刻
      this.timeOff = 0n; this.mtimecmp = M64; this.timerAt = Infinity;
      this.msip = 0;
      this.priority = new Array(32).fill(0); this.enable = 0; this.claimed = 0; this.threshold = 0;
      this.tx = []; this.rx = []; this.uart = new Array(8).fill(0); this.divisor = [0, 0]; this.txEvent = false;
      this.exitCode = null;
    }
    owns(addr) { return RANGES.some(([base, size]) => addr >= base && addr < base + size); }
    get mtime() { return this.timeOff + BigInt(this.sim.count) & M64; }
    set mtime(v) { this.timeOff = v - BigInt(this.sim.count); this.arm(); }
    arm() { const d = this.mtimecmp - this.timeOff; this.timerAt = d > 0x1FFFFFFFFFFFFFn ? Infinity : Number(d); }
    uartCause() { return this.uart[1] & 1 && this.rx.length ? 4 : this.uart[1] & 2 && this.txEvent ? 2 : 1; }
    uartPending() { return this.uartCause() !== 1 ? 1 << UART_SOURCE & ~this.claimed : 0; }
    bestSource() {
      const pending = this.uartPending() & this.enable;
      let best = 0, level = this.threshold;
      for (let s = 1; s < 32; s++) if (pending >>> s & 1 && this.priority[s] > level) { best = s; level = this.priority[s]; }
      return best;
    }
    get mip() { return (this.msip ? MSIP : 0) | (this.sim.count >= this.timerAt ? MTIP : 0) | (this.bestSource() ? MEIP : 0); }

    read(addr) {
      if (addr >= UART) return addr < UART + 8 ? this.uartRead(addr - UART) : 0;
      return this.readWord(addr - addr % 4) >>> 8 * (addr & 3);
    }
    readWord(addr) {
      if (addr === CLINT) return this.msip;
      if (addr - addr % 8 === CLINT + 0x4000) return half(this.mtimecmp, addr);
      if (addr - addr % 8 === CLINT + 0xBFF8) return half(this.mtime, addr);
      if (addr >= PLIC && addr < PLIC + 128) return this.priority[(addr - PLIC) / 4];
      if (addr === PLIC + 0x1000) return this.uartPending();
      if (addr === PLIC + 0x2000) return this.enable >>> 0;
      if (addr === PLIC + 0x200000) return this.threshold;
      if (addr === PLIC + 0x200004) { const s = this.bestSource(); if (s) this.claimed |= 1 << s; return s; }
      return 0;
    }
    write(addr, size, value) {
      if (addr >= UART) { if (addr < UART + 8) this.uartWrite(addr - UART, value & 255); return; }
      if (size !== 4) return;
      if (addr === FINISHER) {
        const low = value & 0xFFFF;
        if (low === 0x5555 || low === 0x7777) this.exitCode = 0; else if (low === 0x3333) this.exitCode = value >>> 16 || 1;
      } else if (addr === CLINT) this.msip = value & 1;
      else if (addr - addr % 8 === CLINT + 0x4000) { this.mtimecmp = withHalf(this.mtimecmp, addr, value); this.arm(); }
      else if (addr - addr % 8 === CLINT + 0xBFF8) this.mtime = withHalf(this.mtime, addr, value);
      else if (addr > PLIC && addr < PLIC + 128) this.priority[(addr - PLIC) / 4] = value & 7;
      else if (addr === PLIC + 0x2000) this.enable = value & ~1;
      else if (addr === PLIC + 0x200000) this.threshold = value & 7;
      else if (addr === PLIC + 0x200004 && value < 32) this.claimed &= ~(1 << value);
    }
    uartRead(reg) {
      if (this.uart[3] & 0x80 && reg <= 1) return this.divisor[reg];
      if (reg === 0) return this.rx.length ? this.rx.shift() : 0;
      if (reg === 2) { const cause = this.uartCause(); if (cause === 2) this.txEvent = false; return cause | (this.uart[2] & 1 ? 0xC0 : 0); }
      return reg === 5 ? 0x60 | (this.rx.length ? 1 : 0) : reg === 6 ? 0xB0 : this.uart[reg];
    }
    uartWrite(reg, value) {
      if (this.uart[3] & 0x80 && reg <= 1) this.divisor[reg] = value;
      else if (reg === 0) { this.tx.push(value); this.txEvent = true; }
      else { if (reg === 1 && value & 2 && !(this.uart[1] & 2)) this.txEvent = true; this.uart[reg] = value; }
    }
    save() { const d = Object.assign({}, this); delete d.sim; for (const k of ['priority', 'tx', 'rx', 'uart', 'divisor']) d[k] = this[k].slice(); return d; }
    restore(d) { Object.assign(this, d); for (const k of ['priority', 'tx', 'rx', 'uart', 'divisor']) this[k] = d[k].slice(); }
  }

  // ───────────────────────── 每条指令做什么 ─────────────────────────
  class Trap { constructor(cause, tval) { this.cause = cause; this.tval = tval || 0; } }
  class SimError extends Error {}
  RV.SimError = SimError;
  const mulhu = (a, b) => {                       // 无符号 32×32 的高 32 位：拆成四个 16×16
    const al = a & 0xFFFF, ah = a >>> 16, bl = b & 0xFFFF, bh = b >>> 16;
    const t = ah * bl + Math.floor(al * bl / 65536), u = al * bh + t % 65536;
    return (ah * bh + Math.floor(t / 65536) + Math.floor(u / 65536)) >>> 0;
  };
  const ALU = {                                   // a、b 是 0 – 2^32-1 的无符号数；结果只留低 32 位
    add: (a, b) => a + b, sub: (a, b) => a - b, sll: (a, b) => a << (b & 31), srl: (a, b) => a >>> (b & 31), sra: (a, b) => (a | 0) >> (b & 31),
    slt: (a, b) => (a | 0) < (b | 0) ? 1 : 0, sltu: (a, b) => a < b ? 1 : 0, xor: (a, b) => a ^ b, or: (a, b) => a | b, and: (a, b) => a & b,
    mul: Math.imul, mulhu: mulhu, mulh: (a, b) => mulhu(a, b) - (a >>> 31 ? b : 0) - (b >>> 31 ? a : 0), mulhsu: (a, b) => mulhu(a, b) - (a >>> 31 ? b : 0),
    div: (a, b) => b === 0 ? -1 : Math.trunc((a | 0) / (b | 0)), divu: (a, b) => b === 0 ? -1 : Math.floor(a / b),
    rem: (a, b) => b === 0 ? a : (a | 0) % (b | 0), remu: (a, b) => b === 0 ? a : a % b
  };
  const ALU_IMM = { addi: 'add', slti: 'slt', sltiu: 'sltu', xori: 'xor', ori: 'or', andi: 'and', slli: 'sll', srli: 'srl', srai: 'sra' };
  const TAKEN = {
    beq: (a, b) => a === b, bne: (a, b) => a !== b, blt: (a, b) => (a | 0) < (b | 0), bge: (a, b) => (a | 0) >= (b | 0), bltu: (a, b) => a < b, bgeu: (a, b) => a >= b
  };
  const AMO = {
    'amoswap.w': (m, b) => b, 'amoadd.w': (m, b) => m + b >>> 0, 'amoxor.w': (m, b) => (m ^ b) >>> 0, 'amoand.w': (m, b) => (m & b) >>> 0, 'amoor.w': (m, b) => (m | b) >>> 0,
    'amomin.w': (m, b) => (b | 0) < (m | 0) ? b : m, 'amomax.w': (m, b) => (b | 0) > (m | 0) ? b : m, 'amominu.w': (m, b) => Math.min(m, b), 'amomaxu.w': (m, b) => Math.max(m, b)
  };
  RV.ALU = ALU; RV.ALU_IMM = ALU_IMM; RV.TAKEN = TAKEN;
  const EXEC = {
    lui: (s, i, r) => { r.rd = i.rd; r.rdVal = i.imm; },
    auipc: (s, i, r) => { r.rd = i.rd; r.rdVal = r.pc + i.imm; },
    jal: (s, i, r) => { const link = r.nextPc; s.jump(r.pc + i.imm, r); r.rd = i.rd; r.rdVal = link; },
    jalr: (s, i, r) => { const link = r.nextPc; s.jump(s.x[i.rs1] + i.imm & ~1, r); r.rd = i.rd; r.rdVal = link; },
    fence: () => { }, 'fence.i': () => { },
    ecall: s => { throw new Trap(s.priv === 3 ? 11 : 8); },
    ebreak: (s, i, r) => { if (!s.ebreakHalts) throw new Trap(3); r.halt = s.halted = true; r.nextPc = r.pc; },
    mret: (s, i, r) => { if (s.priv !== 3) throw new Trap(2); s.mret(); r.nextPc = s.csr.mepc; },
    wfi: s => { if (s.priv === 0 && s.csr.mstatus & TW) throw new Trap(2); }
  };
  for (const [name, f] of Object.entries(ALU)) EXEC[name] = (s, i, r) => { r.rd = i.rd; r.rdVal = f(s.x[i.rs1], s.x[i.rs2]); };
  for (const [name, base] of Object.entries(ALU_IMM)) { const f = ALU[base]; EXEC[name] = (s, i, r) => { r.rd = i.rd; r.rdVal = f(s.x[i.rs1], i.imm >>> 0); }; }
  for (const [name, f] of Object.entries(TAKEN)) EXEC[name] = (s, i, r) => { if (f(s.x[i.rs1], s.x[i.rs2])) s.jump(r.pc + i.imm, r); };
  for (const [name, size, sign] of [['lb', 1, 24], ['lh', 2, 16], ['lw', 4, 0], ['lbu', 1, 0], ['lhu', 2, 0]]) {
    EXEC[name] = (s, i, r) => {
      const addr = s.x[i.rs1] + i.imm >>> 0, value = s.read(addr, size);
      r.memAddr = addr; r.rmask = (1 << size) - 1; r.rdata = value; r.rd = i.rd; r.rdVal = value << sign >> sign;
    };
  }
  for (const [name, size] of [['sb', 1], ['sh', 2], ['sw', 4]]) {
    EXEC[name] = (s, i, r) => {
      const addr = s.x[i.rs1] + i.imm >>> 0, value = size === 4 ? s.x[i.rs2] : s.x[i.rs2] & (1 << 8 * size) - 1;
      s.write(addr, size, value);
      r.memAddr = addr; r.wmask = (1 << size) - 1; r.wdata = value;
    };
  }
  for (const name of ['csrrw', 'csrrs', 'csrrc', 'csrrwi', 'csrrsi', 'csrrci']) {
    EXEC[name] = (s, i, r) => {
      const kind = name[4], src = name.endsWith('i') ? i.rs1 : s.x[i.rs1], num = i.imm, old = s.csrRead(num);
      if (kind === 'w' || i.rs1 !== 0) {                              // csrrs、csrrc 的 rs1 是 x0 时只读不写
        if (num >> 10 === 3) throw new Trap(2);                       // 编号 0xC00 以上的只读
        s.csrWrite(num, (kind === 'w' ? src : kind === 's' ? old | src : old & ~src) >>> 0);
      }
      r.rd = i.rd; r.rdVal = old;
    };
  }
  for (const name of ['lr.w', 'sc.w', ...Object.keys(AMO)]) {
    EXEC[name] = (s, i, r) => {
      const load = name === 'lr.w', addr = s.x[i.rs1], b = s.x[i.rs2];
      if (addr & 3) throw new Trap(load ? 4 : 6, addr);
      if (!s.inRam(addr, 4)) throw new Trap(load ? 5 : 7, addr);
      const old = s.read(addr, 4);
      let now = null;
      r.rd = i.rd;
      if (name === 'sc.w') { const ok = s.reserved === addr; s.reserved = null; r.rdVal = ok ? 0 : 1; if (ok) now = b; }
      else { r.rdVal = old; r.rmask = 15; r.rdata = old; if (load) s.reserved = addr; else now = AMO[name](old, b); }
      if (now !== null) { s.write(addr, 4, now); r.wmask = 15; r.wdata = now; }
      r.memAddr = r.rmask || r.wmask ? addr : 0;
    };
  }

  // ───────────────────────── 处理器 ─────────────────────────
  const MIE = 1 << 3, MPIE = 1 << 7, MPP = 3 << 11, MPRV = 1 << 17, TW = 1 << 21, INTERRUPT = 0x80000000;
  const hasSaved = n => ['mstatus', 'mie', 'mtvec', 'mscratch', 'mepc', 'mcause', 'mtval', 'mcounteren'].includes(n);

  class Sim {
    constructor(opt) {
      const { map = 'small', isa, ram } = opt || {}, platform = map === 'platform';
      const [letters, ...names] = (isa || (platform ? 'rv32imacu_zicsr_zifencei_zicntr' : 'rv32i')).split('_');
      this.ext = new Set([...letters.slice(5), ...names, '']);
      this.traps = this.ext.has('zicsr'); this.c = this.ext.has('c'); this.u = this.ext.has('u');
      this.ebreakHalts = !platform;
      this.base = platform ? 0x80000000 : 0;
      this.ram = new Uint8Array(ram || (platform ? 1 << 20 : 1 << 16));
      this.dv = new DataView(this.ram.buffer);
      this.cache = new Array(this.ram.length >> 1);
      this.x = new Uint32Array(32);
      this.pc = this.base; this.priv = 3;
      this.csr = { mstatus: MPP, mie: 0, mtvec: 0, mscratch: 0, mepc: 0, mcause: 0, mtval: 0, mcounteren: 0 };
      this.count = 0; this.trapped = 0;                      // 已经执行的指令数；其中引发异常的
      this.cycleOff = 0n; this.instretOff = 0n;              // mcycle = 偏移 + count；minstret = 偏移 + count - trapped
      this.reserved = null; this.halted = false;
      this.written = 1;                                      // 程序写过哪些寄存器（一位一个；没写过的在硬件里是不确定的值）
      this.vectorSet = false;                                // 程序设置过 mtvec 没有（界面用：没设置过就不要跳到 0 去）
      this.dev = new Devices(this);
      this.r = { order: 0, pc: 0, insn: 0, nextPc: 0, rd: 0, rdVal: 0, memAddr: 0, rmask: 0, wmask: 0, rdata: 0, wdata: 0, trap: -1, intr: -1, halt: false };
    }
    load(bytes, addr) { this.ram.set(bytes, addr === undefined ? 0 : addr - this.base); }
    get done() { return this.halted || this.dev.exitCode !== null; }

    // ---- 存储器
    inRam(addr, size) { return addr >= this.base && addr <= this.base + this.ram.length - size; }
    read(addr, size) {
      if (addr % size) throw new Trap(4, addr);
      if (this.inRam(addr, size)) { const at = addr - this.base; return size === 4 ? this.dv.getUint32(at, true) : size === 2 ? this.dv.getUint16(at, true) : this.ram[at]; }
      if (!this.dev.owns(addr)) throw new Trap(5, addr);
      const v = this.dev.read(addr);
      return size === 4 ? v >>> 0 : v & (1 << 8 * size) - 1;
    }
    write(addr, size, value) {
      if (addr % size) throw new Trap(6, addr);
      if (this.inRam(addr, size)) { const at = addr - this.base; if (size === 4) this.dv.setUint32(at, value, true); else if (size === 2) this.dv.setUint16(at, value, true); else this.ram[at] = value; }
      else if (this.dev.owns(addr)) this.dev.write(addr, size, value);
      else throw new Trap(7, addr);
    }

    // ---- CSR
    csrRead(num) {
      const name = CSR_NAMES[num] || '';
      if ((num >> 8 & 3) > this.priv) throw new Trap(2);
      if ((name === 'mcounteren' || name === 'menvcfg') && !this.u) throw new Trap(2);
      if (hasSaved(name)) return this.csr[name];
      if (name === 'misa') return (1 << 30 | [...'imacu'].reduce((s, c) => s | (c === 'i' || this.ext.has(c) ? 1 << c.charCodeAt(0) - 97 : 0), 0)) >>> 0;
      if (name === 'mip') return this.dev.mip;
      if (/^(mcycle|minstret|cycle|time|instret)h?$/.test(name)) {
        if (num >= 0xC00 && (!this.ext.has('zicntr') || this.priv === 0 && !(this.csr.mcounteren >> (num & 3) & 1))) throw new Trap(2);
        const v = [this.mcycle, this.dev.mtime, this.minstret][num & 3];
        return Number(BigInt.asUintN(32, num & 0x80 ? v >> 32n : v));
      }
      if (name || (num & 31) >= 3 && [0xB00, 0xB80, 0x320].includes(num & ~31)) return 0;
      throw new Trap(2);
    }
    csrWrite(num, value) {
      const name = CSR_NAMES[num] || '';
      if (name === 'mstatus') {
        const keep = MIE | MPIE | (this.u ? MPRV | TW : 0), machine = (value & MPP) === MPP || !this.u;
        this.csr.mstatus = (value & keep | (machine ? MPP : 0)) >>> 0;
      } else if (hasSaved(name)) {
        const legal = name === 'mie' ? MSIP | MTIP | MEIP : name === 'mtvec' ? ~2 : name === 'mepc' ? this.c ? ~1 : ~3 : name === 'mcounteren' ? 7 : ~0;
        this.csr[name] = (value & legal) >>> 0;
        if (name === 'mtvec') this.vectorSet = true;
      } else if (/^(mcycle|minstret)h?$/.test(name)) {
        const attr = name.replace(/h$/, ''), old = this[attr];
        this[attr] = name.endsWith('h') ? old & 0xFFFFFFFFn | BigInt(value) << 32n : old & ~0xFFFFFFFFn | BigInt(value);
      }
    }
    get mcycle() { return BigInt.asUintN(64, this.cycleOff + BigInt(this.count)); }
    set mcycle(v) { this.cycleOff = v - BigInt(this.count + 1); }                          // 写过的那条指令不再让它加 1
    get minstret() { return BigInt.asUintN(64, this.instretOff + BigInt(this.count - this.trapped)); }
    set minstret(v) { this.instretOff = v - BigInt(this.count - this.trapped + 1); }

    // ---- trap
    enterTrap(cause, tval) {
      const c = this.csr, st = c.mstatus;
      c.mepc = this.pc; c.mcause = cause >>> 0; c.mtval = tval >>> 0;
      c.mstatus = (st & (MPRV | TW) | (st & MIE ? MPIE : 0) | (this.priv === 3 ? MPP : 0)) >>> 0;
      this.priv = 3; this.reserved = null;
      this.pc = ((c.mtvec & ~3) >>> 0) + (cause >= INTERRUPT && c.mtvec & 1 ? 4 * (cause & 31) : 0) >>> 0;
    }
    mret() {
      const st = this.csr.mstatus;
      this.priv = st & MPP ? 3 : 0;
      this.csr.mstatus = (st & (TW | (this.priv === 3 ? MPRV : 0)) | (st & MPIE ? MIE : 0) | MPIE | (this.u ? 0 : MPP)) >>> 0;
    }
    pendingInterrupt() {
      if (!this.csr.mie || !(this.priv === 0 || this.csr.mstatus & MIE)) return 0;
      const ready = this.dev.mip & this.csr.mie;
      return ready & MEIP ? 11 : ready & MSIP ? 3 : ready & MTIP ? 7 : 0;
    }
    jump(target, r) {
      if (!this.c && target & 2) throw new Trap(0, target >>> 0);
      r.nextPc = target >>> 0;
    }

    // ---- 一条指令
    step() {
      if (this.halted) throw new SimError('已经停机');
      const r = this.r;
      r.order = this.count; r.insn = r.nextPc = r.rd = r.rdVal = r.memAddr = r.rmask = r.wmask = r.rdata = r.wdata = 0; r.trap = r.intr = -1; r.halt = false;
      if (this.traps) { const n = this.pendingInterrupt(); if (n) { r.intr = n; this.enterTrap(INTERRUPT + n, 0); } }
      r.pc = this.pc;
      try {
        const at = r.pc - this.base;                          // 先取低 16 位；最低两位是 11 才是 32 位指令
        if (!this.inRam(r.pc, 2)) throw new Trap(1, r.pc);
        r.insn = this.ram[at] | this.ram[at + 1] << 8;
        if ((r.insn & 3) === 3 || !this.c) {
          if (!this.inRam(r.pc + 2, 2)) throw new Trap(1, r.pc + 2);
          r.insn = this.dv.getUint32(at, true);
        }
        let i = this.cache[at >> 1];
        if (i === undefined || i.raw !== r.insn) { i = decode(r.insn); if (i) this.cache[at >> 1] = i; }
        if (!i || !this.ext.has(i.needs)) throw new Trap(2, r.insn);
        r.nextPc = r.pc + i.size >>> 0;
        i.run(this, i, r);
        r.rdVal = r.rd ? r.rdVal >>> 0 : 0;
        if (r.rd) { this.x[r.rd] = r.rdVal; this.written |= 1 << r.rd; }
        this.pc = r.nextPc;
      } catch (t) {
        if (!(t instanceof Trap)) throw t;
        if (!this.traps) {
          throw new SimError(`pc=0x${hex8(r.pc)}  ${hex8(r.insn)}  ${disasm(r.insn, r.pc)}：${CAUSES[t.cause]}` + ([2, 3, 8, 11].includes(t.cause) ? '' : `（地址 0x${hex8(t.tval)}）`));
        }
        r.rd = r.rdVal = r.memAddr = r.rmask = r.wmask = r.rdata = r.wdata = 0;       // 异常：什么都没有做成
        r.trap = t.cause;
        this.enterTrap(t.cause, t.cause === 2 ? r.insn : t.tval);
        r.nextPc = this.pc;
        this.trapped++;
      }
      this.count++;
      return r;
    }
    /* step() 再加上 rvsim.run() 里的两件事：handler 的第一条就出错时报告死循环；wfi 时把时间拨到下一次定时器 */
    advance() {
      const r = this.step();
      if (r.trap >= 0) {
        if (r.nextPc === r.pc) throw new SimError(`死循环：handler 的第一条指令（pc=0x${hex8(r.pc)}）自己又引发异常：${CAUSES[r.trap]}`);
      } else if (r.insn === 0x10500073 && !(this.dev.mip & this.csr.mie)) {
        if (!(this.csr.mie & MTIP) || this.dev.mtimecmp >> 63n) throw new SimError(`停在 pc=0x${hex8(r.pc)} 的 wfi：没有任何中断会到来`);
        if (this.dev.mtimecmp > this.dev.mtime) this.dev.mtime = this.dev.mtimecmp;
      }
      return r;
    }

    // ---- 存档与恢复（“退一步”用）
    save() {
      return { ram: this.ram.slice(), x: this.x.slice(), csr: Object.assign({}, this.csr), dev: this.dev.save(), r: Object.assign({}, this.r),
        v: [this.pc, this.priv, this.count, this.trapped, this.cycleOff, this.instretOff, this.reserved, this.halted, this.written, this.vectorSet] };
    }
    restore(s) {
      this.ram.set(s.ram); this.x.set(s.x); Object.assign(this.csr, s.csr); Object.assign(this.r, s.r);
      [this.pc, this.priv, this.count, this.trapped, this.cycleOff, this.instretOff, this.reserved, this.halted, this.written, this.vectorSet] = s.v;
      this.dev.restore(s.dev);
    }
  }
  RV.Sim = Sim;

  /* 退休记录写成一行，和 rvsim --lines 相同 */
  RV.retireLine = function (r) {
    return `${hex8(r.pc)} ${hex8(r.insn)} x${String(r.rd).padStart(2, '0')} ${hex8(r.rdVal)} ${hex8(r.wmask ? r.memAddr : 0)} ${r.wmask.toString(16)} ${hex8(r.wdata)}` +
      (r.trap >= 0 ? ' T' + r.trap.toString(16) : '') + (r.intr >= 0 ? r.trap >= 0 ? ' I' : ' I' + r.intr.toString(16) : '');
  };

  // ───────────────────────── 可以往回走的机器：存档 + 重新执行 ─────────────────────────
  /* 模拟器是确定的，所以“退一步”就是回到不晚于那一刻的最近一份存档，再往前执行过去。
     存档超过 40 份时每隔一份删掉一份、间隔加倍，所以跑多久都只占几 MB。串口的输入也记着是第几条指令之后敲进去的，重走时在同一处再给一遍。 */
  class Machine {
    constructor(opt, bytes) {
      this.sim = new Sim(opt);
      this.sim.load(bytes);
      this.every = 1000; this.marks = []; this.inputs = []; this.fed = 0;
      this.notes = new Map();                                // 栈上的格子 → 最近存进去的是哪个寄存器（存储器窗口用来标“存着 ra”）
      this.mark();
    }
    mark() {
      this.marks.push({ at: this.sim.count, fed: this.fed, notes: new Map(this.notes), state: this.sim.save() });
      if (this.marks.length > 40) { this.marks = this.marks.filter((_, k) => k % 2 === 0); this.every *= 2; }
    }
    feed() { while (this.fed < this.inputs.length && this.inputs[this.fed].at === this.sim.count) this.sim.dev.rx.push(...this.inputs[this.fed++].bytes); }
    /* 现在敲进来的字符。以前记下的、还没走到的输入作废 */
    input(bytes) {
      const at = this.sim.count;
      this.inputs.length = this.fed;
      this.marks = this.marks.filter(m => m.at <= at);
      this.inputs.push({ at, bytes });
      this.feed();
    }
    step() {
      if (this.sim.count >= this.marks[this.marks.length - 1].at + this.every) this.mark();
      return this.one();
    }
    one() {
      const r = this.sim.advance();
      if (r.wmask) { const i = RV.decode(r.insn); if (i.name === 'sw' && i.rs1 === 2) this.notes.set(r.memAddr, ABI[i.rs2]); else this.notes.delete((r.memAddr & ~3) >>> 0); }
      this.feed();
      return r;
    }
    /* 回到（或者走到）执行完第 n 条指令的时候 */
    goto(n) {
      let m = this.marks[0];
      for (const k of this.marks) if (k.at <= n) m = k;
      this.sim.restore(m.state);
      this.fed = m.fed;
      this.notes = new Map(m.notes);
      this.feed();
      while (this.sim.count < n) this.one();
    }
    back() { if (this.sim.count > 0) this.goto(this.sim.count - 1); }
  }
  RV.Machine = Machine;
})();
