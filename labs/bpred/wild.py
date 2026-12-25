#!/usr/bin/env python3
"""把预测器换成 wild.sv，它随机地乱猜：程序的结果一个字都不许变，只许变慢。

    python3 wild.py        先跑三个真实的程序，再跑 300 个随机程序（带随机的 latency 和中断），全部逐条和 ISS 对照
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rtl  # noqa: E402
import sysview  # noqa: E402

B = Path("build")
SWAP = ("bpred", Path("wild.sv").resolve())

B.mkdir(exist_ok=True)
print("            猜错几次：原来     乱猜        周期：原来        乱猜")
for name in ("coremark", "sort", "fib"):
    a, b = rtl.run(name, rtl.config(3)), rtl.run(name, rtl.config(3), SWAP)
    print(f"{name:<12}{rtl.wrong(a):>14,}{rtl.wrong(b):>9,}{a['cycles']:>18,}{b['cycles']:>12,}")
sim = sysview.build("full,BPRED=3", B, monitor=False, swap=SWAP)              # 有 C 扩展、有 cache、有中断的那一种
p = subprocess.run([str(sim), "--random", "300"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
if p.returncode:
    print(p.stdout[-2500:])
    sys.exit(1)
print("PASS  三个程序和 300 个随机程序，结果都和 ISS 逐条一致")
