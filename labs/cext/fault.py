#!/usr/bin/env python3
"""prog/fault.s 先在 core_sys 上跑（逐条和 ISS 对照），再把 handler 记下的三个数从 ISS 的存储器里取出来。

    python3 fault.py [--bug fetch__faulthi]
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "labs/mext"))
import sysview  # noqa: E402
from env import iss_bin  # noqa: E402

B = Path("build")
bug = sys.argv[2] if sys.argv[1:2] == ["--bug"] else ""
B.mkdir(exist_ok=True)
hexfile, symbols = sysview.assemble(Path("prog/fault.s"), B)
sim = sysview.build("off_fastmul,C_EXT=1", B, monitor=False, bug=bug)
p = subprocess.run([str(sim), "--quiet", "--ram", "1M", str(hexfile)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
if p.returncode:
    print(p.stdout.replace(str(ROOT) + "/", ""))
    sys.exit(1)
out = subprocess.run([str(iss_bin()), "--quiet", "--ram", "1M", "--mem", f"{symbols['result']:#x}:3", str(hexfile)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
for name, value in zip(("mcause", "mepc  ", "mtval "), re.findall(r"^mem\[[0-9a-f]+\] = ([0-9a-f]{8})", out, re.M)):
    print(f"{name} = {value}")
print("PASS  处理器和 ISS 逐条一致")
