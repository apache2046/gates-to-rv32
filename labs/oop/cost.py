#!/usr/bin/env python3
"""randomize() 一次要多久：六种写法 × 两个求解器。steps/cost.sv 要先编译好：make cost

结果写进 cost.json，书里的表就取自它。计时的办法：同一个程序跑 1 次和跑 n 次，两个时间相减再除，启动程序的时间就消掉了；每样量三遍取最小的。
量之前和量完各空转一会儿，看有没有别的程序在抢 CPU。
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

SIM = Path(__file__).resolve().parent / "build/s_cost/sim"
KINDS = [("free", "没有约束", 5000000), ("post", "没有约束 + post_randomize 换算", 5000000), ("range", "一条范围约束", 1000),
         ("knob", "范围约束，旋钮每次都变", 300), ("with", "randomize() with { … }", 500), ("dist", "两条 dist", 500)]
SOLVERS = [("z3（默认）", {}), ("yices", {"VERILATOR_SOLVER": "yices-smt2 --incremental"})]


def run(kind: str, n: int, env: dict) -> float:
    t = time.perf_counter()
    r = subprocess.run([SIM, "+verilator+quiet", f"+verilator+coverage+file+{SIM.parent}/cov.dat", f"+kind={kind}", f"+n={n}"],
                       env={**os.environ, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        sys.exit(f"FAIL  {kind}：\n{r.stdout[-600:]}")
    return time.perf_counter() - t


def each(kind: str, n: int, env: dict) -> float:
    return max(1e-9, min(run(kind, n, env) for _ in range(3)) - min(run(kind, 1, env) for _ in range(3))) / (n - 1)


def crowded() -> float:
    """空转 0.3 秒 CPU 时间，实际过了它的几倍。没有人来抢，就是 1。"""
    t, c = time.perf_counter(), time.process_time()
    while time.process_time() - c < 0.3:
        pass
    return (time.perf_counter() - t) / (time.process_time() - c)


def show(s: float) -> str:
    return f"{s * 1e6:.2f} 微秒" if s < 1e-4 else f"{s * 1e3:.2f} 毫秒"


def pad(s: str, n: int) -> str:
    return s + " " * max(1, n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))


def main() -> int:
    got, before = {}, crowded()
    print("  " + pad("randomize() 一次", 34) + "".join(pad(name, 16) for name, _ in SOLVERS))
    for kind, text, n in KINDS:
        got[kind] = [each(kind, n, env) for _, env in SOLVERS]
        print("  " + pad(text, 34) + "".join(pad(show(s), 16) for s in got[kind]), flush=True)
    slow = max(before, crowded())
    (SIM.parents[2] / "cost.json").write_text(json.dumps({"crowded": round(slow, 2), "solvers": [s for s, _ in SOLVERS],
                                                         "rows": [[text, *got[kind]] for kind, text, _ in KINDS]}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if slow > 1.25:
        print("  （别的程序在抢 CPU，这些数字偏大）")
    ratio = got["range"][0] / got["post"][0]
    print(f"{'PASS' if ratio > 100 else 'FAIL'}  cost：写一条约束，贵了 {ratio:.0f} 倍")
    return 0 if ratio > 100 else 1


if __name__ == "__main__":
    sys.exit(main())
