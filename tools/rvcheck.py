#!/usr/bin/env python3
"""rvcheck —— 拿指令集模拟器 rvsim 的结果，核对 RTL 仿真的结果。

用法：python3 tools/rvcheck.py prog.hex [--regs build/prog.regs] [--trace build/prog.trace]
                                        [--name 名字] [--max N] [--show N] [--traps]
  --regs   测试台在停机时写出的 32 个寄存器（每行一个十六进制数）：与模拟器的最终状态比较
  --trace  测试台记下的退休记录（每条指令一行）：与模拟器逐条比较，报告第一处不一致
两者可以同时给。全部一致时打印一行 PASS 并返回 0，否则说明哪里不同并返回 1。
  --traps  模拟器打开 CSR 与陷入（第 14 章）。这时有两样东西模拟器自己定不了，要听处理器的：
           中断在哪条指令之前进来（记录里带 I 的那一行），以及读定时器读到的数（两边的时间走得不一样快）。
           其余的一切照旧由模拟器独立算出，再和处理器比较。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rvsim  # noqa: E402


def describe(line: str) -> str:
    """把一行退休记录翻译成人话。"""
    pc, insn, rd, val, addr, mask, wdata, *flags = line.split()
    text = f"pc={pc}  {insn}  {rvsim.disasm(int(insn, 16), int(pc, 16)):<26}"
    if rd != "x00":
        text += f"  {rvsim.ABI[int(rd[1:])]} = {val}"
    if mask != "0":
        text += f"  mem[{addr}] = {wdata}（掩码 {mask}）"
    if "T" in flags:
        text += "  （引发例外）"
    if "I" in flags:
        text += "  （中断处理程序的第一条）"
    return text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="用 rvsim 核对 RTL 的运行结果")
    ap.add_argument("hex")
    ap.add_argument("--regs")
    ap.add_argument("--trace")
    ap.add_argument("--name")
    ap.add_argument("--max", type=int, default=2_000_000)
    ap.add_argument("--show", type=int, default=3, help="不一致时往前多显示几条已经一致的指令")
    ap.add_argument("--quiet", action="store_true", help="一致时不打印 PASS")
    ap.add_argument("--traps", action="store_true", help="模拟器打开 CSR 与陷入")
    a = ap.parse_args(argv)
    name = a.name or Path(a.hex).stem

    sim = rvsim.Sim(traps=a.traps)
    sim.load_hex(a.hex)
    golden: list[str] = []
    got = [g for g in Path(a.trace).read_text().split("\n") if g.strip()] if a.trace else []
    try:
        if a.traps and a.trace:
            # 跟着处理器的记录一条一条走：中断的时刻、定时器的读数取自记录，其余由模拟器自己算
            for g in got:
                if sim.halted:
                    break
                p = g.split()
                irq = "I" in p[7:]
                if irq and not (sim.csr["mstatus"] & rvsim.MSTATUS_MIE and sim.csr["mie"] & (1 << rvsim.MTI)):
                    print(f"FAIL  {name}：第 {len(golden)} 条指令：处理器在中断关着的时候响应了中断（pc={p[0]}）")
                    return 1
                seen = int(p[3], 16) if "x" not in p[3].lower() else 0          # 处理器这条指令写进 rd 的值
                # 读外设（串口状态、定时器）读到的数取决于时间，以处理器读到的为准
                sim.mmio_read = lambda addr, value=seen: value if addr >= rvsim.UART_TX else None
                golden.append(sim.step(irq=irq).line())
        else:
            sim.run(a.max, lambda r: golden.append(r.line()))
    except rvsim.SimError as e:
        print(f"FAIL  {name}：模拟器自己停下了：{e}")
        return 1
    if not sim.halted and not (a.traps and a.trace):
        print(f"FAIL  {name}：模拟器跑了 {sim.count} 条指令还没有停机")
        return 1

    problems = 0
    if a.trace:
        for i, (g, w) in enumerate(zip(got, golden)):
            if g != w:
                print(f"FAIL  {name}：第 {i} 条指令不一致")
                for j in range(max(0, i - a.show), i):
                    print(f"        一致  {describe(golden[j])}")
                print(f"      模拟器  {describe(w)}")
                print(f"      处理器  {describe(g)}")
                if describe(w) == describe(g):            # 差别在不显示的字段里：把原始记录也打出来
                    print(f"      模拟器的原始记录  {w}")
                    print(f"      处理器的原始记录  {g}")
                problems += 1
                break
        else:
            if len(got) != len(golden):
                print(f"FAIL  {name}：处理器执行了 {len(got)} 条指令，模拟器执行了 {len(golden)} 条")
                problems += 1
            elif not sim.halted:
                print(f"FAIL  {name}：{len(got)} 条指令逐条一致，但程序没有停机")
                problems += 1
    if a.regs:
        # 没被程序写过的寄存器在 RTL 里是 x（不确定），不参与比较
        texts = Path(a.regs).read_text().split()
        bad = [i for i in range(32) if i in sim.written and texts[i] != f"{sim.x[i]:08x}"]
        for i in bad[:6]:
            print(f"FAIL  {name}：停机时 {rvsim.ABI[i]} = {texts[i]}，模拟器是 {sim.x[i]:08x}")
        problems += len(bad)
    if problems:
        return 1
    how = "逐条一致" if a.trace else "停机时的寄存器全部一致"
    if not a.quiet:
        print(f"PASS  {name}：{sim.count} 条指令，与 rvsim {how}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
