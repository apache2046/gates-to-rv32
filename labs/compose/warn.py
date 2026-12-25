#!/usr/bin/env python3
"""把 lint/warn.sv 里的模块逐个交给 Verilator，打印它报了什么。模块名就是应当报的警告：w_latch 应当报 LATCH。"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = HERE / "lint/warn.sv"
names = re.findall(r"^module w_(\w+)", src.read_text(encoding="utf-8"), re.M)
bad = 0
for name in names:
    r = subprocess.run(["verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "-Wno-MULTITOP", "--quiet", "--top-module", f"w_{name}", str(src)],
                       cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("utf-8", "replace")
    hits = re.findall(r"^%(?:Warning|Error)-(\w+): \S+: (.*)$", out, re.M)
    want = [m for c, m in hits if c == name.upper()]
    if not want:
        bad += 1
        print(f"FAIL  {name.upper():<13} 没有报，报的是 {sorted({c for c, _ in hits})}")
        continue
    print(f"{name.upper():<13} {want[0]}")
print(f"FAIL  {bad} 种警告没有触发" if bad else f"PASS  {len(names)} 种警告都触发了")
sys.exit(1 if bad else 0)
