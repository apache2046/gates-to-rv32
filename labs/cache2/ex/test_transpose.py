#!/usr/bin/env python3
"""编译转置程序，在指令集模拟器上跑一遍（程序自己检查答案），再用上一章的 cachesim.py 数 miss。"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "cpu/bench"), str(ROOT / "labs/cache1"), str(ROOT / "tools")]
import build as bench                           # noqa: E402
from cachesim import load, misses               # noqa: E402
from env import riscv_prefix, tool_env          # noqa: E402

MOST = 2400
src, trace_tool = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
elf = trace_tool.with_name("ex_transpose.elf")
prefix = riscv_prefix()
if not prefix:
    sys.exit("没有找到 RISC-V 编译器；运行 python3 tools/setup_riscv.py 安装")
cc = [prefix + "gcc", f"-march={bench.march('rv32imac')}", *bench.COMMON, "-std=gnu17", "-Wall", *bench.LINK, "runtime/crt0.S", "runtime/rt.c", str(src), "-o", str(elf), "-lc", "-lgcc"]
for cmd, what in ((cc, "编译失败"), ([str(trace_tool), str(elf), "-o", str(elf.with_suffix(".trace"))], "跑出来的答案不对")):
    p = subprocess.run(cmd, cwd=ROOT / "cpu/bench", env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        print(f"FAIL  transpose：{what}\n{p.stdout[-1500:]}")
        sys.exit(1)
trace, n = load(elf.with_suffix(".trace"), "d")
got = misses(trace, 1024, 16, 1)
print(f"{'PASS' if got <= MOST else 'FAIL'}  transpose：答案对，{n} 条指令，读写 {len(trace)} 次，miss {got} 次（要求不超过 {MOST}）")
sys.exit(got > MOST)
