/* test_playground.py 的 node 一侧：装入实验台的 JavaScript（不需要浏览器），从标准输入逐行读命令（JSON），逐行回答。
   命令 load 带着指令表和要故意改错的地方（patches），所以“植入错误”时改的只是内存里的副本，不碰源文件。 */
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm'), readline = require('readline');
const DIR = path.join(__dirname, '..', 'src', 'widgets');
const FILES = ['playground_asm.js', 'playground_sim.js', 'playground_pipe.js', 'playground_say.js', 'playground_tasks.js'];
let RV;

const fromHex = s => Uint8Array.from(Buffer.from(s, 'hex')), toHex = b => Buffer.from(b).toString('hex');

const COMMANDS = {
  load({ tables, patches }) {
    const seen = new Set();
    global.window = {};
    for (const name of FILES) {
      const file = path.join(DIR, name);
      if (!fs.existsSync(file)) continue;
      let code = fs.readFileSync(file, 'utf8');
      for (const p of patches || []) {
        if (p.file !== name) continue;
        const n = code.split(p.old).length - 1;
        if (n !== 1) return { error: `${name}：要改的地方出现了 ${n} 次：${p.old}` };
        code = code.replace(p.old, () => p.now);
        seen.add(p);
      }
      vm.runInThisContext(code, { filename: file });
    }
    if (seen.size !== (patches || []).length) return { error: '有的补丁没有用上' };
    RV = global.window.LAB.rv;
    RV.load(tables);
    return { ok: true };
  },
  asm({ text, base, compress }) {
    const a = RV.assemble(text, { base, compress });
    if (!a.ok) return { ok: false, errors: a.errors.map(e => [e.line, e.msg]) };
    return { ok: true, data: toHex(a.bytes), symbols: a.symbols.map(([n, v]) => [n, String(v)]), listing: a.listing.map(r => [r.addr, r.code, r.source]) };
  },
  disasm({ raws, pc }) { return { texts: raws.map(r => RV.disasm(r, pc === null ? undefined : pc)) }; },
  run({ map, isa, ram, data, input, max }) {
    const sim = new RV.Sim({ map, isa: isa || undefined, ram: ram || undefined }), lines = [];
    let error = '';
    sim.load(fromHex(data));
    sim.dev.rx.push(...Buffer.from(input || '', 'latin1'));
    let n = 0;
    try { for (; !sim.done && sim.count < max; n++) lines.push(RV.retireLine(sim.advance())); } catch (e) {
      if (!(e instanceof RV.SimError)) throw e;
      error = e.message;
      if (sim.count > n) lines.push(RV.retireLine(sim.r));              // 死循环、等不到的 wfi：指令已经执行完，然后才报错
    }
    return { lines, error, count: sim.count, regs: [...sim.x], pc: sim.pc, exit: sim.dev.exitCode, uart: toHex(sim.dev.tx), priv: sim.priv, written: sim.written >>> 0,
      csr: sim.csr, ram: require('crypto').createHash('sha256').update(sim.ram).digest('hex') };
  },
  /* 从头走 max 条，记下 jumps 指定的那些时刻的状态；再照 jumps 的次序来回跳，每次和当时记下的比较 */
  travel({ map, isa, data, max, jumps, every, inputs }) {
    const opt = { map, isa: isa || undefined }, bytes = fromHex(data), plan = new Map(inputs || []);
    const digest = b => require('crypto').createHash('sha256').update(new Uint8Array(b.buffer)).digest('hex');
    const snap = m => JSON.stringify([m.sim.save(), [...m.notes]], (k, v) => typeof v === 'bigint' ? String(v) : v instanceof Uint8Array || v instanceof Uint32Array ? digest(v) : v === Infinity ? 'inf' : v);
    const walk = visit => {
      const m = new RV.Machine(opt, bytes);
      m.every = every;
      try {
        for (; ;) {
          if (plan.has(m.sim.count)) m.input([...Buffer.from(plan.get(m.sim.count), 'latin1')]);
          visit(m);
          if (m.sim.count >= max || m.sim.done) break;
          m.step();
        }
      } catch (e) { if (!(e instanceof RV.SimError)) throw e; }
      return m;
    };
    let last = 0;
    walk(m => { last = m.sim.count; });
    const stops = jumps.map(f => Math.floor(f * last)), want = new Set(stops.flatMap(n => [n, n - 1])), states = new Map(), bad = [];
    const m = walk(q => { if (want.has(q.sim.count)) states.set(q.sim.count, snap(q)); });
    for (const n of stops) {
      m.goto(n);
      if (snap(m) !== states.get(n)) bad.push(n);
      if (n > 0) { m.back(); if (snap(m) !== states.get(n - 1)) bad.push(n - 1); m.step(); if (snap(m) !== states.get(n)) bad.push(n); }
    }
    return { steps: last, marks: m.marks.length, bad };
  },
  pipe({ data, opt, max }) {
    const bytes = fromHex(data), p = new RV.Pipe(bytes, opt).run(max), j = RV.judge(p, bytes), hex = RV.hex8, cell = q => q ? hex(q.pc) + ' 1' : '-------- 0', b = v => v ? 1 : 0;
    return {
      wrong: j.regs, first: j.first && [j.first.pc, j.first.verdict],
      end: p.end, cycles: p.t, insns: p.insns, stalls: p.stalls, redirects: p.redirects, regs: [...p.regs], uart: toHex(p.tx),
      log: p.log.map(e => `${e.t} ${[e.f, e.d, e.x, e.m, e.w].map(cell).join(' ')} ${b(e.stall)} ${b(e.kill)} ${b(e.redirect)} ${e.fwd.map(b).join('')}`),
      lines: p.retired.map(q => { const [pc, insn, rd, val, addr, mask, wdata] = RV.pipeRecord(q); return RV.retireLine({ pc, insn, rd, rdVal: val, memAddr: addr, wmask: mask, wdata, trap: -1, intr: -1 }); })
    };
  },
  fields({ raws }) { return { fields: raws.map(r => RV.fields(r)) }; },
  /* 边走边生成讲解；返回每一句和它对应的退休记录 */
  say({ map, isa, data, max }) {
    const sim = new RV.Sim({ map, isa: isa || undefined }), out = [];
    sim.load(fromHex(data));
    try { while (!sim.done && sim.count < max) { const before = RV.peek(sim); sim.advance(); out.push(RV.say(before, sim.r, sim)); } } catch (e) { if (!(e instanceof RV.SimError)) throw e; }
    return { said: out };
  },
  check({ task, text }) { return RV.checkTask(task, text); },
  eval({ code }) { return { value: vm.runInThisContext(code) }; }
};

readline.createInterface({ input: process.stdin, terminal: false }).on('line', line => {
  let answer;
  try { const q = JSON.parse(line); answer = COMMANDS[q.cmd](q); } catch (e) { answer = { crash: String(e.stack || e) }; }
  process.stdout.write(JSON.stringify(answer) + '\n');
});
