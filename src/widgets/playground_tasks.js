/* 实验台的练习检查：把每组输入放进 .data 里约定的标号，从头运行一遍，再核对寄存器、存储器、串口输出或周期数。
   每组输入都换数据，所以把答案直接写成常数是通不过的。题目在 src/gens/playground.py，两边（这里和 rvsim.py）的结论由 tools/test_playground.py 核对。
     RV.checkTask(题目, 源代码) → {ok, cases: [{name, ok, say}]}；汇编没通过时是 {ok: false, errors}
     RV.taskImage(一组输入, 汇编结果) → 放好了这组输入的 64 KiB 存储器（界面用它让你单步看出错的那一组）；缺了标号时是一句话 */
(function () {
  'use strict';
  const LAB = window.LAB = window.LAB || {}, RV = LAB.rv = LAB.rv || {};
  const LIMIT = 300000, hex = v => '0x' + (v >>> 0).toString(16), show = v => String(v | 0).replace('-', '−') + (Math.abs(v | 0) < 1000000 ? '' : `（${hex(v)}）`);

  RV.checkTask = function (task, text) {
    const a = RV.assemble(text);
    if (!a.ok) return { ok: false, errors: a.errors };
    const cases = task.cases.map(c => Object.assign({ name: c.name }, one(task, c, a)));
    return { ok: cases.every(c => c.ok), cases };
  };
  const places = a => new Map(a.symbols.map(([n, v]) => [n, Number(BigInt.asUintN(32, v))]));

  RV.taskImage = function (c, a) {
    const ram = new Uint8Array(1 << 16), dv = new DataView(ram.buffer), at = places(a);
    ram.set(a.bytes.subarray(0, ram.length));
    for (const [label, v] of Object.entries(c.set)) {
      if (!at.has(label)) return `找不到标号 ${label}：检查时要往那里放数据，不要删掉它，也不要改名`;
      const base = at.get(label);
      if (typeof v === 'string') { const s = [...new TextEncoder().encode(v), 0]; if (base + s.length <= ram.length) ram.set(s, base); } else {
        v.forEach((w, k) => { const n = typeof w === 'string' ? at.get(w) || 0 : w; if (base + 4 * k + 4 <= ram.length) dv.setUint32(base + 4 * k, n, true); });
      }
    }
    return ram;
  };

  function one(task, c, a) {
    const bad = say => ({ ok: false, say }), ram = RV.taskImage(c, a), at = places(a);
    if (typeof ram === 'string') return bad(ram);
    const sim = new RV.Sim({ map: 'small', isa: task.isa || 'rv32i' });
    sim.load(ram);
    try { while (!sim.done && sim.count < LIMIT) sim.step(); } catch (e) {
      if (!(e instanceof RV.SimError)) throw e;
      const i = RV.decode(sim.r.insn);
      return bad(i && !sim.ext.has(i.needs) ? `用了 ${i.name}：这道题只许用 RV32I 的指令` : `运行中断：${e.message}`);
    }
    if (!sim.done) return bad(`执行了 ${LIMIT} 条指令还没有停，多半是死循环`);
    const w = c.want, wrong = [];
    for (const [r, v] of Object.entries(w.regs || {})) { const got = sim.x[RV.tables().regs.get(r)]; if (got !== v >>> 0) wrong.push(`${r} 是 ${show(got)}，应当是 ${show(v)}`); }
    for (const [label, words] of Object.entries(w.words || {})) {
      const got = words.map((_, k) => sim.dv.getUint32(at.get(label) + 4 * k & 0xFFFC, true));
      if (got.some((g, k) => g !== words[k] >>> 0)) wrong.push(`${label} 是 ${got.map(show).join('、')}，应当是 ${words.map(show).join('、')}`);
    }
    for (const [label, s] of Object.entries(w.strings || {})) {
      const from = at.get(label), end = ram.length, raw = [];
      for (let k = from; k < end && sim.ram[k] && raw.length < 200; k++) raw.push(sim.ram[k]);
      const got = new TextDecoder().decode(new Uint8Array(raw));
      if (got !== s) wrong.push(`${label} 是 "${got}"，应当是 "${s}"`);
    }
    if (w.uart !== undefined) { const got = String.fromCharCode(...sim.dev.tx.slice(0, 200)); if (got !== w.uart) wrong.push(`串口打印了 ${JSON.stringify(got)}，应当是 ${JSON.stringify(w.uart)}`); }
    let cycles = 0;
    if (w.cycles) {
      const p = new RV.Pipe(ram).run(LIMIT);
      cycles = p.t;
      if (cycles > w.cycles) wrong.push(`结果对了，用了 ${cycles} 个周期，要 ${w.cycles} 个以内`);
    }
    return wrong.length ? bad(wrong.join('；')) : { ok: true, say: cycles ? `${cycles} 个周期` : '' };
  }
})();
