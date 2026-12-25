#!/usr/bin/env python3
"""几个测试 × 几份有错的设计：谁抓住了谁。

    python3 -B hunt.py fifo [--n 1000] [--seed 1]       FIFO：六个错误 × 三个测试
    python3 -B hunt.py tmr  [--seed 1] [--nosb]         倒计时器：五个错误 × 六个测试；--nosb 不接参考模型
    加 --why 把每一格的第一条错误也打印出来

程序已经由 make 编译好，这里只是换着 +UVM_TESTNAME= 和 +dut= 反复运行。正确的设计也跑一遍，它必须全部通过。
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

SETS = {
    "fifo": (["base_test", "corner_test", "pressure_test"],
             [("正确的", "fifo"), ("错误 A", "fifo_lap"), ("错误 B", "fifo_full32"), ("错误 C", "fifo_push"), ("错误 D", "fifo_elseif"),
              ("错误 E", "fifo_zero"), ("错误 F", "fifo_timeout")]),
    "tmr": (["reset_test", "bash_test", "isolate_test", "event_test", "race_test", "random_test"],
            [("正确的", "tmr"), ("错误 1", "tmr_reset"), ("错误 2", "tmr_load8"), ("错误 3", "tmr_alias"), ("错误 4", "tmr_w1c"), ("错误 5", "tmr_lost")]),
}


def run(which: str, test: str, dut: str, n: int, seed: int, extra: list[str]) -> tuple[bool, str]:
    """返回（通过了没有，第一条错误）。"""
    cmd = [f"build/{which}/sim", "+verilator+quiet", "+UVM_NO_RELNOTES", f"+verilator+seed+{seed}", f"+n={n}", f"+UVM_TESTNAME={test}", f"+dut={dut}",
           f"+verilator+coverage+file+build/{which}/cov_{test}_{dut}.dat", *extra]
    r = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = r.stdout.decode("utf-8", "replace")
    m = re.search(r"^UVM_(?:ERROR|FATAL) .*?@ (\d+): \S+ \[(.+?)\] (.*)$", text, re.M)
    return r.returncode == 0 and "PASS" in text, f"[{m.group(2)}] {m.group(3)}" if m else ""


def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - width(s))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("which", choices=list(SETS))
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--why", action="store_true")
    ap.add_argument("--nosb", action="store_true")
    a = ap.parse_args()
    tests, duts = SETS[a.which]
    jobs = [(t, d) for _, d in duts for t in tests]
    with cf.ThreadPoolExecutor(4) as pool:
        res = dict(zip(jobs, pool.map(lambda j: run(a.which, j[0], j[1], a.n, a.seed, ["+nosb"] if a.nosb else []), jobs)))
    print(pad("", 24) + "".join(pad(t, 15) for t in tests))
    for label, d in duts:
        good = d == a.which
        cells = [("通过" if ok else "误报") if good else ("没发现" if ok else "抓住") for ok in (res[(t, d)][0] for t in tests)]
        print("  " + pad(label, 8) + pad(d, 14) + "".join(pad(c, 15) for c in cells))
        if a.why:
            for t in tests:
                if not res[(t, d)][0]:
                    print(f"      {t}：{res[(t, d)][1]}")
    clean = all(res[(t, a.which)][0] for t in tests)
    caught = sum(not all(res[(t, d)][0] for t in tests) for _, d in duts[1:])
    ok = clean and caught == len(duts) - 1
    print(f"{'PASS' if ok else 'FAIL'}  {len(duts) - 1} 个错误抓住 {caught} 个，正确的设计{'全部通过' if clean else '有误报'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
