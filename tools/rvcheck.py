#!/usr/bin/env python3
"""rvcheck —— 拿指令集模拟器 rvsim 的结果，核对 RTL 仿真的结果。

用法：python3 tools/rvcheck.py prog.hex [--trace prog.trace] [--regs prog.regs] [选项]
  --trace 文件   testbench 记下的退休记录，每条指令一行：和模拟器逐条比较，报告第一处不一致
  --regs 文件    testbench 在停机时写出的 32 个寄存器，每行一个十六进制数：和模拟器的最终状态比较
两者可以同时给。全部一致时打印一行 PASS 并返回 0，否则说明哪里不同并返回 1。
  --map small|platform、--isa 名字、--ram 字节数    和 rvsim.py 相同，要和被测的处理器一致
  --name 名字    报告里显示的名字            --show N    不一致时往前多显示几条已经一致的指令（默认 5）
  --max N        最多比较多少条（默认两百万）  --quiet     一致时不打印 PASS

退休记录一行的格式（testbench 照这个打印）：
    pc 机器码 x目的寄存器 写回的值 写的地址 写掩码 写的数据 [T原因] [I编号]
    $fwrite(f, "%08x %08x x%02d %08x %08x %x %08x", pc, insn, rd, rd_data,
            wmask != 0 ? addr : 0, wmask, wdata);
  T8     这条指令引发了异常，mcause = 8（十六进制）；只写 T 就不比较原因
  I7     这条指令是中断 handler 的第一条，中断编号 7；只写 I 当作定时器中断
有三样东西模拟器自己定不了，听处理器的：中断在哪条指令之前进来，从设备读到的数，以及周期数和时间的读数。
其余一切由模拟器独立算出，再和处理器比较。中断在关着的时候进来，也算错。
要跑几百万条指令以上，用 iss/lockstep.h（C++，给 Verilator 的 testbench 用）。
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
    try:
        text = f"{pc}  {insn}  {rvsim.disasm(int(insn, 16), int(pc, 16)):<28}"
    except ValueError:                                    # 处理器的记录里有 x
        text = f"{pc}  {insn}  {'':<28}"
    if rd != "x00":
        text += f" {rvsim.ABI[int(rd[1:])] if rd[1:].isdigit() else rd} = {val}"
    if mask != "0":
        text += f" mem[{addr}] = {wdata}（掩码 {mask}）"
    for f in flags:
        code = f[1:]
        cause = int(code, 16) | (rvsim.INTERRUPT if f[0] == "I" else 0) if code else None
        text += f"  {'异常' if f[0] == 'T' else '中断 handler 的第一条'}" + (
            f"（{rvsim.CAUSE_NAMES.get(cause, code)}）" if cause is not None else "")
    return text


def same(got: str, want: str) -> bool:
    """逐列比较；处理器那边的 T、I 没有写编号时，只看有没有。"""
    g, w = got.lower().split(), want.lower().split()
    return len(g) == len(w) and all(a == b or a in ("t", "i") and b[:1] == a for a, b in zip(g, w))


def follow(sim: rvsim.Sim, got: str, index: int) -> str:
    """让模拟器跟着处理器的这一行执行一条，返回模拟器的记录。index 从 0 起；给人看的编号都从 1 数起。"""
    p = got.split()
    if len(p) < 7:
        raise rvsim.SimError(f"第 {index + 1} 行不是完整的退休记录：{got}")
    irq = next((int(f[1:] or "7", 16) for f in p[7:] if f[0] == "I"), 0)
    if irq:
        enabled = sim.priv != rvsim.MACHINE or sim.csr["mstatus"] & rvsim.MSTATUS_MIE
        if not (sim.traps and enabled and sim.csr["mie"] >> irq & 1):
            raise rvsim.SimError(f"第 {index + 1} 条指令：处理器在中断关着的时候响应了中断 {irq}（pc={p[0]}，"
                                 f"mstatus={sim.csr['mstatus']:08x}，mie={sim.csr['mie']:08x}）")
    try:
        seen = int(p[3], 16)
    except ValueError:                                    # 写回的值里有 x
        seen = 0
    return sim.step(irq=irq, seen=seen).line()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hex")
    ap.add_argument("--regs")
    ap.add_argument("--trace")
    ap.add_argument("--name")
    ap.add_argument("--map", choices=["small", "platform"], default="small")
    ap.add_argument("--isa")
    ap.add_argument("--ram", type=lambda s: int(s, 0))
    ap.add_argument("--max", type=int, default=2_000_000)
    ap.add_argument("--show", type=int, default=5)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    name = a.name or Path(a.hex).stem

    sim = rvsim.Sim(a.map, a.isa, a.ram)
    try:
        sim.load_hex(a.hex)
        if not a.trace:
            sim.run(a.max)
            if not sim.done:
                raise rvsim.SimError(f"模拟器执行了 {sim.count} 条指令还没有停机")
        else:
            got = [t for t in Path(a.trace).read_text().split("\n") if t.strip()]
            recent: list[str] = []
            for i, g in enumerate(got[:a.max]):
                if sim.done:
                    print(f"FAIL  {name}：程序执行完第 {i} 条指令已经停机，处理器却还在执行第 {i + 1} 条：\n"
                          f"      处理器  {describe(g)}")
                    return 1
                w = follow(sim, g, i)
                if not same(g, w):
                    print(f"FAIL  {name}：第 {i + 1} 条指令不一致")
                    for line in recent:
                        print(f"      一致    {line}")
                    print(f"      模拟器  {describe(w)}\n      处理器  {describe(g)}")
                    if describe(w) == describe(g):        # 差别在没有显示的列里：把原始记录也打出来
                        print(f"      模拟器的原始记录  {w}\n      处理器的原始记录  {g}")
                    return 1
                recent = (recent + [describe(w)])[-a.show:]
            if not sim.done and len(got) < a.max:
                print(f"FAIL  {name}：{len(got)} 条指令逐条一致，但处理器的记录到此为止，程序还没有停机")
                return 1
    except rvsim.SimError as e:
        print(f"FAIL  {name}：{e}")
        return 1
    except OSError as e:
        print(f"FAIL  {name}：读不了 {e.filename}")
        return 1

    if a.regs:                                            # 没被程序写过的寄存器在 RTL 里是 x（不确定），不参与比较
        texts = Path(a.regs).read_text().split()
        bad = [i for i in range(1, 32) if i in sim.written
               and (len(texts) <= i or texts[i].lower() != f"{sim.x[i]:08x}")]
        for i in bad[:6]:
            got = texts[i] if len(texts) > i else "（没有写出来）"
            print(f"FAIL  {name}：停机时 {rvsim.ABI[i]} = {got}，模拟器是 {sim.x[i]:08x}")
        if bad:
            return 1
    if not a.quiet:
        how = "逐条一致" if a.trace else "停机时的寄存器全部一致"
        print(f"PASS  {name}：{sim.count} 条指令，与 rvsim {how}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
