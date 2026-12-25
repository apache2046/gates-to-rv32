#!/usr/bin/env python3
"""cocotb 练习的裁判：tabbypy3 -B judge.py 名字 ex|sol [种子的个数]"""
from __future__ import annotations

import sys

from run import HERE, build, test

FIFO = HERE.parent / "oop/fifo.sv"
# 练习 → 被测模块、参数、种子、（被测电路，应当通过吗）
PLAN = {
    "drive": ("fifo", {"DEPTH": 4}, (1, 2, 3), [(FIFO, True)]),
    "model": ("satacc", {}, (1, 2), [(HERE / "satacc.sv", True)] + [(HERE / f"bugs/satacc_{b}.sv", False) for b in ("edge", "clr", "sticky")]),
    "packet": ("fifo", {"DEPTH": 16}, (1, 2), [(FIFO, True)]),
    "closing": ("fifo", {"DEPTH": 16}, (1, 2, 3, 4, 5), [(FIFO, True)]),
}


def main() -> int:
    ex, src = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "ex"
    sys.path.insert(0, str(HERE / "ex"))                         # 测试文件总是用 ex/ 里的
    sys.path.insert(0, str(HERE / src))                          # 被检查的那一份排在它前面
    top, params, seeds, duts = PLAN[ex]
    if len(sys.argv) > 3:
        seeds = range(1, 1 + int(sys.argv[3]))
    bad = 0
    for dut, want in duts:
        d, _ = build(dut, top, "icarus", params)
        for s in seeds:
            res = test(d, f"test_{ex}", top, "icarus", None, s)
            passed = bool(res) and all(ok for ok, _ in res.values())
            ok = passed == want
            bad += not ok
            print(f"  {dut.stem:<16} 种子 {s}：{'通过' if passed else '报告有错'}" + ("" if ok else "，这不对：" + ("应当通过" if want else "应当抓住它")))
            if not passed and want:
                for name, (o, why) in res.items():
                    if not o:
                        print(f"      {name}：{why}")
                if not res:
                    print("      测试没有跑起来：\n" + "\n".join((d / "run.log").read_text(encoding="utf-8", errors="replace").splitlines()[-8:]))
    print(f"PASS  {ex}" if not bad else f"FAIL  {ex}：{bad} 次运行的结论不对")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
