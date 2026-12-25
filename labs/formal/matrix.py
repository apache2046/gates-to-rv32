"""四个错误版本 × 几种办法：随机测试跑 40 个种子（每个 2000 个周期），有界检查跑一次。

    python3 -B matrix.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
BUGS = ["lap", "full32", "push", "elseif"]
SEEDS = range(1, 41)
WAYS = [("16 深", 16, []), ("16 深 +mix", 16, ["+mix"]), ("4 深", 4, []), ("4 深 +mix", 4, ["+mix"])]


def sh(cmd: list[str]) -> str:
    return subprocess.run(cmd, cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout


def rand(bug: str, depth: int, plus: list[str]) -> str:
    """几个种子发现了，发现时平均（中位数）跑到第几个周期"""
    vvp = BUILD / f"mx_{bug}_{depth}.vvp"
    log = sh(["iverilog", "-g2012", f"-Ptb_random.DEPTH={depth}", "-s", "tb_random", "-o", str(vvp), f"bugs/fifo_{bug}.sv", "tb_random.sv"])
    if not vvp.exists():
        sys.exit(log)
    at = []
    for s in SEEDS:
        m = re.search(r"^FAIL  random：(\d+) ns", sh(["vvp", "-n", str(vvp), f"+seed={s}", *plus]), re.M)
        if m:
            at.append(int(m.group(1)) // 10)
    return f"{len(at)}/{len(SEEDS)}" + (f"，第 {median(at):.0f} 个" if at else "")


def bmc(bug: str) -> str:
    out = sh(["sby", "-f", "-d", f"build/mx_{bug}", "fifo.sby", bug])
    m = re.search(r"failed assertion \S*?(\w+) at .*? step (\d+)", out)
    return f"第 {m.group(2)} 步，{m.group(1)}" if m else "没有找到"


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))


def main() -> int:
    BUILD.mkdir(exist_ok=True)
    print(pad("", 13) + "".join(pad("随机，" + w[0], 20) for w in WAYS) + "有界检查，4 深")
    for bug in BUGS:
        print(pad(f"fifo_{bug}", 13) + "".join(pad(rand(bug, d, p), 20) for _, d, p in WAYS) + bmc(bug), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
