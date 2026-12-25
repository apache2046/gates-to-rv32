#!/usr/bin/env python3
"""几个测试 × 几份有错的设计：谁抓住了谁。

    tabbypy3 -B hunt.py fifo [--n 1000] [--seed 1] [--sim verilator]
    tabbypy3 -B hunt.py tmr  [--nosb]                    --nosb 去掉参考模型
    加 --why 把每一格的说明也打印出来
"""
from __future__ import annotations

import argparse
import sys

from run import HERE, build, test

LAB = HERE.parent
SETS = {
    "fifo": ("test_fifo", {"DEPTH": 16}, ["base_test", "corner_test", "pressure_test"],
             [("正确的", "oop/fifo.sv")] + [(f"错误 {no}", f"oop/bugs/fifo_{name}.sv") for no, name in
                                         (("A", "lap"), ("B", "full32"), ("C", "push"), ("D", "elseif"), ("E", "zero"), ("F", "timeout"))]),
    "tmr": ("test_tmr", {}, ["reset_test", "bash_test", "isolate_test", "event_test", "race_test", "random_test"],
            [("正确的", "uvm/tmr.sv")] + [(f"错误 {no}", f"uvm/bugs/tmr_{name}.sv") for no, name in
                                        (("1", "reset"), ("2", "load8"), ("3", "alias"), ("4", "w1c"), ("5", "lost"))]),
}


def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - width(s))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("which", choices=list(SETS))
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--sim", default="icarus")
    ap.add_argument("--why", action="store_true")
    ap.add_argument("--nosb", action="store_true")
    a = ap.parse_args()
    module, params, tests, duts = SETS[a.which]
    env = {"N": str(a.n), **({"NOSB": "1"} if a.nosb else {})}
    print(pad("", 24) + "".join(pad(t, 15) for t in tests))
    clean, caught = True, 0
    for label, path in duts:
        dut = LAB / path
        d, _ = build(dut, a.which, a.sim, params)
        res = test(d, module, a.which, a.sim, None, a.seed, env)                 # 一次仿真跑完全部测试
        good = label == "正确的"
        row = [res.get(t, (False, "没有运行"))[0] for t in tests]
        clean &= all(row) if good else True
        caught += not good and not all(row)
        cells = [("通过" if ok else "误报") if good else ("没发现" if ok else "抓住") for ok in row]
        print("  " + pad(label, 8) + pad(dut.stem, 14) + "".join(pad(c, 15) for c in cells))
        if a.why:
            for t in tests:
                if not res.get(t, (False, ""))[0]:
                    print(f"      {t}：{res.get(t, (False, '没有运行'))[1]}")
    ok = clean and caught == len(duts) - 1
    print(f"{'PASS' if ok else 'FAIL'}  {len(duts) - 1} 个错误抓住 {caught} 个，正确的设计{'全部通过' if clean else '有误报'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
