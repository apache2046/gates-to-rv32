#!/usr/bin/env python3
"""rvgen —— 随机指令流生成器：产生一定能停机、不会访问非法地址的随机 RV32I 程序。

用法：
  python3 tools/rvgen.py --seed 7 --len 300 -o prog.s          生成一个程序（汇编文本）
  python3 tools/rvgen.py --run --vvp cpu/build/tb_rv32_single.vvp --out cpu/build/random
                         [--count 20] [--len 300] [--seed 1]    生成一批，逐个在 RTL 上仿真并与 rvsim 逐条对照

程序的样子：先给全部寄存器装上随机初值，然后是一长串随机指令，最后 ebreak，后面跟一小块随机数据。
为了“随机但安全”，生成时守几条规矩：
  * s0 是数据区的基址，s1 是循环计数器：这两个寄存器不会被随机指令改写；
  * 取数、存数都以 s0 为基址，偏移在数据区之内，并且按宽度对齐；
  * 分支和 jal 只往前跳几条指令；往回跳只出现在次数固定的小循环里，所以程序一定会结束；
  * jalr 的目标由紧挨着它的 auipc 算出，同样只往前跳；一部分 jalr 故意让目标的最低位是 1。
旋钮：--x0 P 让目的寄存器以概率 P 是 x0（第 13 章用它补上一个盲区）。
      --irq N 程序开头打开定时器中断，末尾放一个只有 mret 的处理程序，随机指令里掺进读写 CSR 的；
              运行时测试台每隔 N 拍请求一次中断（第 14 章）。
"""
from __future__ import annotations

import argparse
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "book"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402

ALL = rvsim.ABI
FREE = [r for r in ALL if r not in ("zero", "s0", "s1")]          # 可以当目的寄存器的
R_OPS = "add sub sll slt sltu xor srl sra or and".split()
I_OPS = "addi slti sltiu xori ori andi".split()
SH_OPS = "slli srli srai".split()
BRANCHES = "beq bne blt bge bltu bgeu".split()
DATA_WORDS = 64


def generate(seed: int, length: int = 300, x0: float | None = None, irq: bool = False) -> str:
    rng = random.Random(seed)
    lines = [f"# 随机指令流：种子 {seed}，约 {length} 条指令（由 tools/rvgen.py 生成）",
             "        la    s0, data", f"        addi  s0, s0, {DATA_WORDS * 2}       # s0 指向数据区的正中间"]
    if irq:                                          # 打开定时器中断；处理程序只有一条 mret，不碰任何寄存器
        lines += ["        la    t0, handler", "        csrw  mtvec, t0", "        li    t0, 0x80", "        csrw  mie, t0",
                  "        csrsi mstatus, 8"]
    for r in ALL[1:]:
        if r == "s1":
            lines.append("        li    s1, 0")
        elif r != "s0":
            lines.append(f"        li    {r}, {rng.choice([0, 1, -1, 0x7FFFFFFF, -0x80000000, rng.getrandbits(32) - (1 << 31)])}")

    def reg(pool=ALL):
        return rng.choice(pool)

    def dest():
        if x0 is not None:                # 旋钮：目的寄存器以这个概率是 x0
            return "zero" if rng.random() < x0 else rng.choice(FREE)
        # 默认：有 8% 的机会把 x0 也放进候选，算下来写 x0 的指令大约只占千分之三
        return rng.choice(FREE + ["zero"]) if rng.random() < 0.08 else rng.choice(FREE)

    def offset(size: int) -> int:
        return rng.randrange(-DATA_WORDS * 2, DATA_WORDS * 2, size)

    def straight() -> str:
        """One instruction without control flow."""
        if irq and rng.random() < 0.04:               # 带中断时：不时读一下 CSR，让两边的状态有机会对一对
            if rng.random() < 0.25:
                return f"csrw  mscratch, {reg()}"
            return f"csrr  {dest()}, {rng.choice(['mstatus', 'mepc', 'mcause', 'mie', 'mtvec', 'mscratch', 'mtval'])}"
        k = rng.random()
        if k < 0.34:
            return f"{rng.choice(R_OPS):<5} {dest()}, {reg()}, {reg()}"
        if k < 0.56:
            return f"{rng.choice(I_OPS):<5} {dest()}, {reg()}, {rng.choice([0, 1, -1, 2047, -2048, rng.randrange(-2048, 2048)])}"
        if k < 0.68:
            return f"{rng.choice(SH_OPS):<5} {dest()}, {reg()}, {rng.choice([0, 1, 31, rng.randrange(32)])}"
        if k < 0.80:
            op = rng.choice(["lb", "lbu", "lh", "lhu", "lw"])
            return f"{op:<5} {dest()}, {offset({'lb': 1, 'lbu': 1, 'lh': 2, 'lhu': 2, 'lw': 4}[op])}(s0)"
        if k < 0.92:
            op = rng.choice(["sb", "sh", "sw"])
            return f"{op:<5} {reg()}, {offset({'sb': 1, 'sh': 2, 'sw': 4}[op])}(s0)"
        if k < 0.96:
            return f"lui   {dest()}, {rng.getrandbits(20):#x}"
        return f"auipc {dest()}, {rng.getrandbits(20):#x}"

    # 程序由“块”组成，只有块的第一条指令可以当跳转目标：这样没有谁能跳进 auipc + jalr 或循环体的中间
    blocks: list[list[str]] = []

    def ahead() -> str:
        return f"B{len(blocks) + rng.randrange(1, 5)}"

    n = 0
    while n < length:
        k = rng.random()
        if k < 0.74:
            blk = [straight()]
        elif k < 0.88:                                # 往前的条件分支
            blk = [f"{rng.choice(BRANCHES):<5} {reg()}, {reg()}, {ahead()}"]
        elif k < 0.92:                                # 往前的 jal
            blk = [f"jal   {dest()}, {ahead()}"]
        elif k < 0.96:                                # auipc + jalr：目标是本块里后面的某一条；有时故意让最低位是 1
            base = rng.choice(FREE)
            off = 8 + 4 * rng.randrange(0, 3) + (1 if rng.random() < 0.4 else 0)
            blk = [f"auipc {base}, 0", f"jalr  {dest()}, {off}({base})", straight(), straight(), straight()]
        else:                                         # 次数固定的小循环：全程序唯一往回跳的地方
            blk = [f"li    s1, {rng.randrange(2, 5)}"] + [("1: " if t == 0 else "") + straight() for t in range(rng.randrange(2, 6))]
            blk += ["addi  s1, s1, -1", "bgtz  s1, 1b"]
        blocks.append(blk)
        n += len(blk)
    for j, blk in enumerate(blocks):
        for t, text in enumerate(blk):
            label = f"B{j}:" if t == 0 else ""
            if text.startswith("1: "):
                label, text = "1:", text[3:]
            lines.append(f"{label:<8}{text}")
    for k in range(len(blocks), len(blocks) + 5):     # 跳过头的目标落在这几条 nop 上
        lines.append(f"{'B' + str(k) + ':':<8}nop")
    lines.append("        ebreak")
    if irq:
        lines.append("handler: mret")
    lines.append("        .data")
    lines.append("data:")
    for _ in range(DATA_WORDS):
        lines.append(f"        .word {rng.getrandbits(32):#010x}")
    return "\n".join(lines) + "\n"


def run_batch(a) -> int:
    from env import tool_env
    import rvcheck
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    total = nirq = 0
    for i in range(a.count):
        seed = a.seed + i
        src, hexf = out / f"r{seed}.s", out / f"r{seed}.hex"
        text = generate(seed, a.len, a.x0, bool(a.irq))
        src.write_text(text, encoding="utf-8")
        img = rvasm.assemble(text, filename=str(src))
        hexf.write_text("".join(f"{w:08x}\n" for w in img.words))
        trace, regs = out / f"r{seed}.trace", out / f"r{seed}.regs"
        for p in (trace, regs):
            p.unlink(missing_ok=True)
        run = subprocess.run(["vvp", "-n", a.vvp, f"+hex={hexf}", f"+trace={trace}", f"+regs={regs}"] + ([f"+irq={a.irq}"] if a.irq else []),
                             capture_output=True, text=True, env=tool_env())
        if not trace.exists():
            print(f"FAIL  种子 {seed}：仿真没有产生记录\n{run.stdout[-300:]}")
            return 1
        nirq += sum(1 for t in trace.open() if t.rstrip().endswith("I"))
        if rvcheck.main([str(hexf), "--trace", str(trace), "--regs", str(regs), "--name", f"种子 {seed}", "--quiet"] + (["--traps"] if a.irq else [])):
            print(f"      重现：python3 tools/rvgen.py --seed {seed} --len {a.len}" + (f" --x0 {a.x0}" if a.x0 is not None else "")
                  + (f" --irq {a.irq}" if a.irq else "") + " -o x.s")
            return 1
        total += sum(1 for _ in trace.open())
    print(f"PASS  随机指令流：{a.count} 个程序（种子 {a.seed} – {a.seed + a.count - 1}），共 {total} 条指令"
          + (f"、{nirq} 次中断" if a.irq else "") + "，逐条与 rvsim 一致")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="随机 RV32I 指令流")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--len", type=int, default=300)
    ap.add_argument("-o", "--output")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--vvp")
    ap.add_argument("--out", default="build/random")
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--x0", type=float, help="目的寄存器是 x0 的概率（默认约 0.003）")
    ap.add_argument("--irq", type=int, default=0, metavar="N", help="程序打开定时器中断；运行时测试台每隔 N 拍请求一次")
    ap.add_argument("--emit", metavar="目录", help="只生成并汇编 --count 个程序（r种子.s / r种子.hex），不运行")
    a = ap.parse_args(argv)
    if a.emit:
        out = Path(a.emit)
        out.mkdir(parents=True, exist_ok=True)
        for seed in range(a.seed, a.seed + a.count):
            text = generate(seed, a.len, a.x0, bool(a.irq))
            (out / f"r{seed}.s").write_text(text, encoding="utf-8")
            (out / f"r{seed}.hex").write_text("".join(f"{w:08x}\n" for w in rvasm.assemble(text).words))
        return 0
    if a.run:
        return run_batch(a)
    text = generate(a.seed, a.len, a.x0, bool(a.irq))
    if a.output:
        Path(a.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
