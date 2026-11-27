#!/usr/bin/env python3
"""rvtests —— 在 RTL 仿真上运行 cpu/riscv-tests/hex 里的官方 rv32ui 指令测试。

用法：python3 tools/rvtests.py --vvp cpu/build/tb_rv32_single.vvp --out cpu/build/rvtests [名字 …] [-v]
每个测试自己判对错：停机时 gp == 1 是通过，否则 gp >> 1 是出错的那一小项的编号。
另外把处理器的退休记录和模拟器 rvsim 逐条对照，这样即使测试“通过”，中间多走或少走了指令也会被发现。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "book"))
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--vvp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--self-check", action="store_true", help="只看测试程序自己的结论（gp），不和模拟器逐条对照")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted((ROOT / "cpu" / "riscv-tests" / "hex").glob("*.hex"))
    if a.names:
        files = [f for f in files if f.stem in a.names]
    failed, insns, cycles = [], 0, 0
    for f in files:
        regs, trace = out / f"{f.stem}.regs", out / f"{f.stem}.trace"
        for p in (regs, trace):
            p.unlink(missing_ok=True)
        run = subprocess.run(["vvp", "-n", a.vvp, f"+hex={f}", f"+regs={regs}", f"+trace={trace}"], capture_output=True, text=True, env=tool_env())
        why = ""
        if not regs.exists():
            why = (run.stdout.strip().split("\n") or ["没有输出"])[0]
        else:
            gp = regs.read_text().split()[3]
            if gp != "00000001":
                why = f"第 {int(gp, 16) >> 1} 小项不对（gp = {gp}）" if "x" not in gp else "gp 是 x"
        if not why and a.self_check:
            insns += sum(1 for _ in trace.open())
        elif not why:                                  # the program says PASS: now compare every step with the ISS
            sim = rvsim.Sim()
            sim.load_hex(f)
            golden: list[str] = []
            sim.run(500_000, lambda r: golden.append(r.line()))
            got = [t for t in trace.read_text().split("\n") if t]
            diff = next((i for i, (g, w) in enumerate(zip(got, golden)) if g != w), None)
            if diff is not None:
                why = f"第 {diff} 条指令与模拟器不一致：pc={golden[diff].split()[0]} {rvsim.disasm(int(golden[diff].split()[1], 16))}"
            elif len(got) != len(golden):
                why = f"执行了 {len(got)} 条指令，模拟器是 {len(golden)} 条"
            insns += len(golden)
        for line in run.stdout.split("\n"):
            m = re.search(r"共 (\d+) 个周期", line)       # 停机那一行；跑飞了的测试没有这一行，也可能写成别的样子
            if m:
                cycles += int(m.group(1))
        if why:
            failed.append(f.stem)
            print(f"FAIL  {f.stem:<7} {why}")
        elif a.verbose:
            print(f"PASS  {f.stem}")
    if failed:
        print(f"FAIL  riscv-tests：{len(files) - len(failed)} / {len(files)} 通过，失败的是 {' '.join(failed)}")
        return 1
    how = "测试程序全部自判通过" if a.self_check else "逐条与 rvsim 一致"
    print(f"PASS  riscv-tests：{len(files)} / {len(files)} 通过，共 {insns} 条指令（{cycles} 个周期），{how}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
