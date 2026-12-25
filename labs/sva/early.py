"""断言和 scoreboard 谁先发现？四个错误版本各跑 40 个种子，记下两边第一次报错的时刻。

    python3 -B early.py            打印汇总
    python3 -B early.py --all      连每个种子的两个时刻一起打印
需要 make early 先编译好 build/early_*.vvp。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUGS = ["lap", "full32", "push", "elseif"]
SEEDS = range(1, 41)


def first(out: str) -> tuple[int | None, int | None]:
    """（第一条断言报错的周期，scoreboard 第一次报错的周期），从时间 0 数起，一个周期 10 ns"""
    a = re.search(r"^ERROR: .*\n\s+Time: (\d+)", out, re.M)
    s = re.search(r"^FAIL  (\d+) ns", out, re.M)
    return (int(a.group(1)) // 10000 if a else None, int(s.group(1)) // 10 if s else None)


def main() -> int:
    print("错误版本        断言先  同时  scoreboard 先  只有断言  只有 scoreboard  都没发现   断言平均早几个周期")
    for bug in BUGS:
        n = dict(a=0, eq=0, s=0, only_a=0, only_s=0, none=0)
        lead = []
        for seed in SEEDS:
            out = subprocess.run(["vvp", "-n", f"build/early_{bug}.vvp", f"+seed={seed}", "+mix", "+go"], cwd=HERE,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
            a, s = first(out)
            if a is None or s is None:
                n["none" if a is s else "only_s" if a is None else "only_a"] += 1
            else:
                lead.append(s - a)
                n["a" if a < s else "eq" if a == s else "s"] += 1
            if "--all" in sys.argv:
                print(f"    fifo_{bug} 种子 {seed}：断言 {a}，scoreboard {s}")
        avg = sum(lead) / len(lead) if lead else 0
        print(f"fifo_{bug:<8} {n['a']:>8} {n['eq']:>5} {n['s']:>10} {n['only_a']:>12} {n['only_s']:>12} {n['none']:>12} {avg:>16.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
