#!/usr/bin/env python3
"""simspeed —— 同一个程序，在指令集模拟器、Icarus Verilog、Verilator 上各跑一遍，比较用时（make speed 调用）。

用法：python3 tools/simspeed.py prog.hex build/tb_soc.vvp build/simsoc [--json]
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402


def timed(cmd: list[str]) -> tuple[float, str]:
    t = time.time()
    run = subprocess.run(cmd, capture_output=True, text=True, errors="replace", env=tool_env())
    return time.time() - t, run.stdout + run.stderr


def main(argv: list[str]) -> int:
    hexf, vvp, vsim = argv[0], argv[1], argv[2]
    rows = []
    secs, out = timed([sys.executable, "-B", str(ROOT / "tools" / "rvsim.py"), hexf, "--traps", "--max", "50000000"])
    insns = int(re.search(r"共执行 (\d+) 条指令", out).group(1))
    rows.append({"name": "rvsim（Python 写的指令集模拟器）", "what": "指令", "n": insns, "secs": secs})
    secs, out = timed(["vvp", "-n", vvp, f"+hex={hexf}"])
    m = re.search(r"共 (\d+) 个周期", out)
    if not m:
        print(f"Icarus Verilog：没有跑完\n{out[-300:]}")
        return 1
    rows.append({"name": "Icarus Verilog", "what": "周期", "n": int(m.group(1)), "secs": secs})
    # Verilator 太快，跑一遍只要几毫秒，量不准：让它连跑 300 遍，用它自己报的用时（不含进程启动）
    _, out = timed([vsim, f"+hex={hexf}", "+repeat=300"])
    m = re.search(r"一共跑了 (\d+) 遍：(\d+) 个周期，([\d.]+) 秒", out)
    if not m:
        print(f"Verilator：没有跑完\n{out[-300:]}")
        return 1
    rows.append({"name": f"Verilator（连跑 {m.group(1)} 遍）", "what": "周期", "n": int(m.group(2)), "secs": float(m.group(3))})
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for r in rows:
        pad = 34 - sum(2 if ord(ch) > 255 else 1 for ch in r["name"])
        print(f"{r['name']}{' ' * pad}{r['n']:>9} 个{r['what']}  {r['secs']:6.2f} 秒   每秒 {r['n'] / r['secs'] / 1000:8.0f} 千{r['what']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
