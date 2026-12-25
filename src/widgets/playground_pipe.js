/* 实验台的五级流水模型：逐个时钟周期地照着 RTL（cpu/pipe/core_pipe.sv）算，寄存器、级间寄存器、转发、停顿、冲刷都和它一一对应。
   开关关掉时它不“知道”自己错了，算出来的错值就是真流水线会算出的错值。tools/test_playground.py 用 Icarus 仿真 RTL，逐周期核对。
     const p = new RV.Pipe(bytes, {forward: true, stall: true, flush: true, bypass: true}); p.run(最多几个周期);
     p.rows 每条取进来的指令一行（在哪个周期处于哪一级、用到的操作数从哪里来），p.log 每个周期一项，p.retired 走完 WB 的指令
   bypass 是寄存器堆的“写穿”：同一个周期里正在写的寄存器，读到的就是新值。RTL 里它跟着 forward 走，这里不给出时也一样。 */
(function () {
  'use strict';
  const LAB = window.LAB = window.LAB || {}, RV = LAB.rv = LAB.rv || {};
  const SIZE = 1 << 16, KEEP = 6000;               // 64 KiB 存储器；详细记录最多保留这么多个周期，之后只记账
  const OP3 = ['add', 'sll', 'slt', 'sltu', 'xor', 'srl', 'or', 'and'], COND = ['beq', 'bne', '', '', 'blt', 'bge', 'bltu', 'bgeu'];
  const sx = (v, n) => v << 32 - n >> 32 - n;

  /* 译码器：规则抄自 cpu/common/decoder.sv，只认得 RV32I（mul、CSR 指令在这里都是非法指令）。
     不认识的指令和 RTL 里一样，只带着 illegal 往后走，别的控制信号全部清零：它不写、不跳，也不让谁停顿 */
  function control(i) {
    const op = i & 0x7F, f3 = i >>> 12 & 7, f7 = i >>> 25;
    const c = { rd: i >>> 7 & 31, rs1: i >>> 15 & 31, rs2: i >>> 20 & 31, f3, we: false, use1: false, use2: false, a: 'rs1', b: 'imm', alu: 'add', link: false, load: false, store: false,
      branch: false, jump: false, jalr: false, halt: false, illegal: false, imm: sx(i >>> 20, 12) };
    const shift = f3 === 1 || f3 === 5, alt = f7 === 0x20 ? { 0: 'sub', 5: 'sra' }[f3] : undefined;
    switch (op) {
      case 0x33: c.we = c.use1 = c.use2 = true; c.b = 'rs2'; c.alu = alt || OP3[f3]; c.illegal = f7 !== 0 && !alt; break;
      case 0x13: c.we = c.use1 = true; c.alu = shift && f3 === 5 && alt || OP3[f3]; c.illegal = shift && f7 !== 0 && !(alt && f3 === 5); break;
      case 0x03: c.we = c.use1 = c.load = true; c.illegal = f3 === 3 || f3 > 5; break;
      case 0x23: c.use1 = c.use2 = c.store = true; c.imm = sx(f7 << 5 | c.rd, 12); c.illegal = f3 > 2; break;
      case 0x63: c.use1 = c.use2 = c.branch = true; c.a = 'pc'; c.imm = sx(i >>> 31 << 12 | (i >>> 7 & 1) << 11 | (i >>> 25 & 63) << 5 | (i >>> 8 & 15) << 1, 13); c.illegal = f3 === 2 || f3 === 3; break;
      case 0x6F: c.we = c.jump = c.link = true; c.a = 'pc'; c.imm = sx(i >>> 31 << 20 | (i >>> 12 & 255) << 12 | (i >>> 20 & 1) << 11 | (i >>> 21 & 1023) << 1, 21); break;
      case 0x67: c.we = c.use1 = c.jump = c.jalr = c.link = true; c.illegal = f3 !== 0; break;
      case 0x37: c.we = true; c.a = 'zero'; c.imm = i & 0xFFFFF000; break;
      case 0x17: c.we = true; c.a = 'pc'; c.imm = i & 0xFFFFF000; break;
      case 0x0F: c.illegal = f3 !== 0; break;
      case 0x73: if (i === 0x00100073) c.halt = true; else c.illegal = true; break;
      default: c.illegal = true;
    }
    return c.illegal ? Object.assign(c, { we: false, use1: false, use2: false, link: false, load: false, store: false, branch: false, jump: false, jalr: false }) : c;
  }

  class Pipe {
    constructor(bytes, opt) {
      Object.assign(this, { forward: true, stall: true, flush: true }, opt);
      if (this.bypass === undefined) this.bypass = this.forward;
      this.mem = new Uint8Array(SIZE);
      this.mem.set(bytes.length > SIZE ? bytes.subarray(0, SIZE) : bytes);
      this.dv = new DataView(this.mem.buffer);
      this.regs = new Uint32Array(32);
      this.pc = 0; this.stopped = false;
      this.f = this.d = this.x = this.m = this.w = this.gone = null;       // 五级里各是哪一行；gone 是上个周期在 WB 的
      this.t = 0; this.rows = []; this.log = []; this.retired = []; this.tx = [];
      this.stalls = 0; this.redirects = 0; this.wrong = 0; this.insns = 0;
      this.cost = new Map();                                               // pc → {n 执行次数, stall, flush}
      this.end = '';                                                       // halt、illegal、exit、limit
      this.msip = 0; this.mtimecmp = (1n << 64n) - 1n; this.timeOff = 0n;
    }
    word(addr) { return this.dv.getUint32(addr & 0xFFFC, true); }
    // ── 设备，和 cpu/tb/machine.sv 一样：串口总是可以发；CLINT 的寄存器可以读写，mtime 每个周期加 1（没有中断）
    get mtime() { return BigInt.asUintN(64, this.timeOff + BigInt(this.t - 1)); }
    device(addr) {
      const half = v => Number(BigInt.asUintN(32, addr & 4 ? v >> 32n : v));
      switch (addr) {
        case 0x10000004: return 0x6000;
        case 0x02000000: return this.msip;
        case 0x02004000: case 0x02004004: return half(this.mtimecmp);
        case 0x0200BFF8: case 0x0200BFFC: return half(this.mtime);
        default: return 0;
      }
    }
    setDevice(addr, word) {
      const put = v => addr & 4 ? v & 0xFFFFFFFFn | BigInt(word) << 32n : v >> 32n << 32n | BigInt(word);
      if (addr === 0x02000000) this.msip = word & 1;
      else if (addr === 0x02004000 || addr === 0x02004004) this.mtimecmp = put(this.mtimecmp);
      else if (addr === 0x0200BFF8 || addr === 0x0200BFFC) this.timeOff = put(BigInt.asUintN(64, this.mtime + 1n)) - BigInt(this.t);      // 没写的那一半照样加 1
    }
    line(pc) { if (!this.cost.has(pc)) this.cost.set(pc, { n: 0, stall: 0, flush: 0 }); return this.cost.get(pc); }

    cycle() {
      const t = ++this.t, { d, x, m, w } = this;
      // ── IF：取指（组合读）。停顿时上个周期那条还留在这里
      let f = null;
      if (!this.stopped) {
        f = this.f || { id: this.nextId = (this.nextId || 0) + 1, pc: this.pc, at: {}, ops: [], killed: 0, shadow: false };
        if (!this.f && t <= KEEP) this.rows.push(f);
        f.insn = this.word(this.pc);
      }

      // ── EX：先决定操作数从哪里来，再算
      let redirect = false, target = 0, stop = false;
      const fwd = [false, false, false, false];
      if (x) {
        const c = x.c, val = [0, x.v1, x.v2];
        for (const k of [1, 2]) {
          const r = k === 1 ? c.rs1 : c.rs2, uses = k === 1 ? c.use1 : c.use2, hit = q => q && q.c.we && q.c.rd !== 0 && q.c.rd === r;
          let from = 'RF';
          if (this.forward && hit(m)) { val[k] = m.result; from = 'MEM'; } else if (this.forward && hit(w)) { val[k] = w.wb; from = 'WB'; }
          if (!uses) continue;
          if (from === 'MEM') fwd[2 * k - 2] = true; else if (from === 'WB') fwd[2 * k - 1] = true;
          // 只为了画图和解释：这个寄存器最近是谁写的，拿到的是不是它的结果
          const maker = hit(m) ? m : hit(w) ? w : hit(this.gone) ? this.gone : null;
          if (maker) {
            if (maker === m && m.c.load) m.loadNow = this.load(m);
            const right = maker === m ? m.c.load ? m.loadNow : m.result : maker.wb;
            if (from === 'RF' && maker === this.gone && this.bypass) from = 'BYP';
            x.ops.push({ k, reg: r, val: val[k], from, maker: maker.id, right, ok: from === 'MEM' ? !m.c.load : from !== 'RF' });
          }
        }
        x.a = val[1]; x.b = val[2];
        const a = c.a === 'pc' ? x.pc : c.a === 'zero' ? 0 : val[1], b = c.b === 'imm' ? c.imm >>> 0 : val[2], y = RV.ALU[c.alu](a, b) >>> 0;
        x.taken = c.jump || c.branch && !!COND[c.f3] && RV.TAKEN[COND[c.f3]](val[1], val[2]);
        redirect = x.taken;
        target = c.jalr ? (y & ~1) >>> 0 : y;
        stop = c.halt || c.illegal;
        x.result = c.link ? x.pc + 4 >>> 0 : y;
        x.next = stop ? x.pc : redirect ? target : x.pc + 4 >>> 0;
      }

      // ── MEM：读存储器（写在周期末尾生效）
      if (m) m.wb = m.c.load ? this.load(m) : m.result;

      // ── ID：译码、读寄存器堆；x0 读出 0；bypass 时读到 WB 正在写的新值
      let hold = false;
      if (d) {
        const read = r => r === 0 ? 0 : this.bypass && w && w.c.we && w.c.rd === r ? w.wb : this.regs[r], c = d.c;
        d.v1 = read(c.rs1); d.v2 = read(c.rs2);
        hold = !!(this.stall && x && x.c.load && x.c.rd !== 0 && (c.use1 && c.rs1 === x.c.rd || c.use2 && c.rs2 === x.c.rd));
      }
      const kill = this.flush && redirect || stop;

      // ── 记录
      const seen = t <= KEEP;
      if (seen) {
        for (const [q, s] of [[f, 'IF'], [d, 'ID'], [x, 'EX'], [m, 'MEM'], [w, 'WB']]) if (q) q.at[t] = s;
        this.log.push({ t, f, d, x, m, w, stall: hold, kill, redirect, fwd });
      }
      if (hold) { this.stalls++; this.line(d.pc).stall++; d.waits = x.id; }
      if (redirect) { this.redirects++; if (this.flush) this.line(x.pc).flush += 2; }
      if (w) {
        w.wrote = w.c.we && w.c.rd !== 0 && !w.c.illegal;
        if (!w.c.illegal) { this.insns++; this.line(w.pc).n++; if (seen) this.retired.push(w); }
        const exit = w.c.store && w.c.f3 === 2 && w.result === 0x00100000 && [0x5555, 0x7777, 0x3333].includes(w.b & 0xFFFF);
        this.end = w.c.illegal ? 'illegal' : w.c.halt ? 'halt' : exit ? 'exit' : '';
      }

      // ── 时钟沿：寄存器堆、存储器、级间寄存器一起更新
      if (w && w.wrote) this.regs[w.c.rd] = w.wb;
      if (m && m.c.store) this.store(m);
      this.gone = w; this.w = m; this.m = x;
      if (kill) { for (const q of [f, d]) if (q) q.killed = t; } else if (redirect) { for (const q of [f, d]) if (q) q.shadow = true; }
      this.x = kill || hold ? null : d;
      if (!hold || kill) {
        this.d = kill || !f ? null : f;
        if (this.d) this.d.c = control(f.insn);
      }
      this.f = hold && !kill ? f : null;
      if (redirect) this.pc = target; else if (!hold && !this.stopped) this.pc = this.pc + 4 >>> 0;
      if (stop) this.stopped = true;
      return !this.end;
    }

    // ── lsu.sv：一次读写一个 32 位的字，再挑出（放进）要的那几个字节。地址不对齐时它不报错，结果和 RTL 一样怪
    load(m) {
      const a = m.result, word = a >>> 16 ? this.device((a & ~3) >>> 0) : this.word(a), v = word >>> 8 * (a & 3);
      switch (m.c.f3) { case 0: return sx(v, 8) >>> 0; case 1: return sx(v, 16) >>> 0; case 4: return v & 255; case 5: return v & 0xFFFF; default: return v >>> 0; }
    }
    store(m) {
      const a = m.result, n = m.c.f3 & 3, lanes = n === 0 ? m.b << 24 | (m.b & 255) << 16 | (m.b & 255) << 8 | m.b & 255 : n === 1 ? m.b << 16 | m.b & 0xFFFF : m.b;
      const mask = [1, 3, 15, 15][n] << (a & 3) & 15;
      if (a >>> 16 === 0) { for (let k = 0; k < 4; k++) if (mask >> k & 1) this.mem[(a & 0xFFFC) + k] = lanes >>> 8 * k; } else if ((a & ~3) >>> 0 === 0x10000000) { if (mask & 1) this.tx.push(lanes & 255); } else if (mask === 15) this.setDevice(a, lanes >>> 0);
    }
    run(max) {
      const last = this.t + (max || 200000);
      while (this.t < last) if (!this.cycle()) return this;
      this.end = 'limit';
      return this;
    }
  }
  RV.Pipe = Pipe;

  /* 一条走完的指令写成退休记录：[pc, 机器码, 目的寄存器, 写回值, 写地址, 写掩码, 写数据] */
  RV.pipeRecord = function (q) {
    const mask = q.c.store ? [1, 3, 15, 15][q.c.f3 & 3] : 0;
    return [q.pc, q.insn, q.wrote ? q.c.rd : 0, q.wrote ? q.wb : 0, mask ? q.result : 0, mask, mask === 15 ? q.b : mask ? q.b & (mask === 1 ? 255 : 0xFFFF) : 0];
  };

  /* 和标准答案（指令集模拟器）比：每一行得到 verdict —— 'extra' 不该执行却执行了，'wrong' 结果不对（want 是应有的记录），'astray' 从这里起走到了别的地方。
     返回 {first 第一处不对的行, astray, regs: [[寄存器, 得到, 应为], …], ref 标准答案执行的指令数, note 标准答案自己为什么没有走到停机}
     从设备读来的数以流水线的为准：mtime 在流水线里数周期，在模拟器里数指令，本来就不一样 */
  RV.judge = function (pipe, bytes) {
    const sim = new RV.Sim({ map: 'small', isa: 'rv32i' }), out = { first: null, astray: null, regs: [], ref: 0, note: '' };
    sim.load(bytes.length > SIZE ? bytes.subarray(0, SIZE) : bytes);
    let live = true;
    for (const q of pipe.retired) {
      q.verdict = ''; q.want = null;
      if (out.astray) continue;
      if (q.shadow) { q.verdict = 'extra'; out.first = out.first || q; continue; }
      let r = null;
      if (live && !sim.done) try { r = sim.step(); } catch (e) { if (!(e instanceof RV.SimError)) throw e; live = false; out.note = e.message; }
      if (!r) break;
      out.ref++;
      const want = [r.pc, r.insn, r.rd, r.rdVal, r.wmask ? r.memAddr : 0, r.wmask, r.wdata], got = RV.pipeRecord(q);
      if (r.rmask && r.memAddr >>> 16 && r.rd && q.insn === r.insn && q.result === r.memAddr) sim.x[r.rd] = want[3] = got[3];
      if (want[0] !== got[0]) { q.verdict = 'astray'; q.want = want; out.astray = q; out.first = out.first || q; } else if (want.some((v, k) => v !== got[k])) { q.verdict = 'wrong'; q.want = want; out.first = out.first || q; }
    }
    if (pipe.end !== 'limit' && live) {
      try { while (!sim.done && sim.count < 200000) sim.step(); } catch (e) { if (!(e instanceof RV.SimError)) throw e; out.note = e.message; }
      if (sim.done) for (let k = 1; k < 32; k++) if (sim.x[k] !== pipe.regs[k]) out.regs.push([k, pipe.regs[k], sim.x[k]]);
    }
    return out;
  };
})();
