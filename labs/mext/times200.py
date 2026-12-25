#!/usr/bin/env python3
"""dhrystone 里唯一的一条乘法：乘以常数 200。没有 mul 的时候，编译器怎样做这件事？

    python3 times200.py        同一个函数 Proc_8 编译成两种指令集，开头几条并排看；再数一数 mul 执行了几次
"""
from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "cpu/bench")]
import build as bench  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

N, START, STOP = 9, "00102013", "00202013"                    # 看前几条；rt_start、rt_stop 的机器码


def head(isa: str) -> list[str]:
    text = subprocess.run(["riscv-none-elf-objdump", "-d", "--no-show-raw-insn", "--disassemble=Proc_8", str(bench.build("dhrystone", isa))], env=tool_env(), stdout=subprocess.PIPE, text=True).stdout
    return [f"{op} {args}" for op, args in re.findall(r"^\s*[0-9a-f]+:\s+(\S+)\s+(\S+)", text, re.M)][:N]


Path("build").mkdir(exist_ok=True)
print(f"{'rv32i':<24}rv32im")
for a, b in zip(head("rv32i"), head("rv32im")):
    print(f"{a:<24}{b}")
lines = Path("build/times200.lines")
subprocess.run([str(ROOT / "iss/build/iss"), "--isa", "rv32im_zicsr_zifencei_zicntr", "--quiet", "--lines", str(lines), str(bench.build("dhrystone", "rv32im"))], check=True, stdout=subprocess.DEVNULL)
count, on = Counter(), False
with open(lines) as f:
    for line in f:
        insn = line[9:17]
        on = insn == START or (on and insn != STOP)
        count[insn] += on
lines.unlink()
used = Counter()
for insn, n in count.items():
    i = rvsim.decode(int(insn, 16))
    if n and i and i.name[:3] in ("mul", "div", "rem"):
        used[i.name] += n
print("rv32im 的 dhrystone 一共执行：" + "，".join(f"{k} {n} 次" for k, n in sorted(used.items(), reverse=True)))
