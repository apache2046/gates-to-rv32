#!/usr/bin/env python3
"""把六个有错的 FIFO 逐个交给分层 testbench：抓住了没有，第几笔抓住的。

    python3 -B hunt.py [--tests base,corner] [--n 1000] [--seed 1]

正确的 FIFO 也跑一遍：它必须通过，否则“抓住了”没有意义。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

DUTS = [("正确的", "fifo.sv")] + [(f"错误 {no}", f"bugs/fifo_{name}.sv") for no, name in
                               (("A", "lap"), ("B", "full32"), ("C", "push"), ("D", "elseif"), ("E", "zero"), ("F", "timeout"))]


def one(dut: str, tests: list[str], n: int, seed: int) -> list[tuple[bool, str]]:
    out = []
    for t in tests:
        r = subprocess.run(["make", "-s", "class", f"DUT={dut}", f"TEST={t}", f"N={n}", f"SEED={seed}"], cwd=HERE,
                           env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text = r.stdout.decode("utf-8", "replace")
        m = re.search(r"^FAIL  (\d+)：(.*)$", text, re.M)
        out.append((r.returncode == 0 and "PASS" in text, m.group(2) if m else ""))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", default="base,corner")
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    tests = a.tests.split(",")
    with cf.ThreadPoolExecutor(4) as pool:
        res = list(pool.map(lambda d: one(d[1], tests, a.n, a.seed), DUTS))
    bad = 0
    print(f"每个测试 {a.n} 笔，种子 {a.seed}")
    for (label, dut), row in zip(DUTS, res):
        cells = []
        for t, (ok, why) in zip(tests, row):
            cells.append(f"{t}：" + ("通过" if ok else f"抓住了，{why}"))
        good = all(ok for ok, _ in row) if dut == "fifo.sv" else not any(ok for ok, _ in row)
        bad += not good if dut == "fifo.sv" else 0
        print(f"  {label}  {Path(dut).name:<16} " + "；".join(cells))
    caught = sum(1 for (lab, d), row in zip(DUTS, res) if d != "fifo.sv" and any(not ok for ok, _ in row))
    print(f"{'PASS' if not bad and caught == 6 else 'FAIL'}  hunt：抓住 {caught} / 6，正确的 FIFO {'误报' if bad else '通过'}")
    return 0 if not bad and caught == 6 else 1


if __name__ == "__main__":
    sys.exit(main())
