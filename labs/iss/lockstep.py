"""逐条对照：两个模拟器执行同一批随机程序，每执行一条指令，就比一次全部寄存器、pc 和存储器。

    python3 lockstep.py                                   ex/ 里你写的模拟器 ↔ rvsim
    python3 lockstep.py --from sol                        参考答案 ↔ rvsim
    python3 lockstep.py --swap bugs/step3_jalr.py         参考答案里换上一个错误的版本
    --count N  程序的个数（默认 20）      --seed N  起始种子

随机程序由 tools/rvgen.py 生成：指令是随机的，但一定会停机。
"""
from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

from check import HERE, Build, SimError, h32, rvsim
import rvgen


def program(seed: int, length: int = 300) -> list[int]:
    k = rvgen.Knobs(length=length, map="small")
    return rvgen.assemble(rvgen.generate(seed, k), k).words


def compare(m, words: list[int]) -> tuple[int, str]:
    """返回（一致地执行了几条，不同之处）；完全一致时第二项是空的。"""
    mine, ref = m.Cpu(words), rvsim.Sim()
    ref.load_words(words)
    recent: deque[tuple] = deque(maxlen=4)                                  # 最近几条：序号、pc、机器码、执行之前的寄存器
    count = 0

    def report(what: str) -> tuple[int, str]:
        lines = []
        for n, pc, insn, x in recent:
            i = rvsim.decode(insn)
            given = "，".join(f"{rvsim.ABI[r]} = {h32(x[r])}" for f, r in (("rs1", i.rs1), ("rs2", i.rs2)) if f in i.operands)
            lines.append(f"{n:6d}  {pc:08x}  {rvsim.disasm(insn, pc):<26} {given}".rstrip())
        return count, "\n".join([*lines, f"        {what}"])
    while not ref.halted:
        x = list(ref.x)
        r = ref.step()
        recent.append((r.order, r.pc, r.insn, x))
        try:
            m.run(mine, 1)
        except SimError as e:
            return report(f"你的模拟器报错：{e}")
        if mine.x != ref.x:
            k = next(k for k in range(32) if mine.x[k] != ref.x[k])
            return report(f"{rvsim.ABI[k]} 应为 {h32(ref.x[k])}，你的是 {h32(mine.x[k])}")
        if mine.pc != ref.pc:
            return report(f"接下来的 pc 应为 {h32(ref.pc)}，你的是 {h32(mine.pc)}")
        if mine.ram != ref.ram:
            a = next(a for a in range(len(ref.ram)) if mine.ram[a] != ref.ram[a])
            return report(f"存储器 0x{a:x} 处的字节应为 0x{ref.ram[a]:02x}，你的是 0x{mine.ram[a]:02x}")
        count += 1
    return count, "" if mine.halted else "rvsim 已经停机，你的模拟器还没有"


def main() -> int:
    args = sys.argv[1:]

    def option(name, default):
        return args[args.index(name) + 1] if name in args else default
    swap = option("--swap", "")
    n = int(Path(swap).name[4]) if swap else 0                              # bugs/step3_jalr.py → 第 3 步
    build = Build(HERE / ("sol" if swap else option("--from", "ex")), swap={n: Path(swap)} if swap else None)
    seed, count, total = int(option("--seed", 1)), int(option("--count", 20)), 0
    for s in range(seed, seed + count):
        done, diff = compare(build.m, program(s))
        total += done
        if diff:
            print(f"第 {s - seed + 1} 个随机程序（种子 {s}）里，前 {done} 条指令都一样，第 {done + 1} 条不一样了：\n{diff}")
            print("FAIL  lockstep")
            return 1
    print(f"PASS  lockstep：{count} 个随机程序，{total} 条指令，每一条之后的状态都相同")
    return 0


if __name__ == "__main__":
    sys.exit(main())
