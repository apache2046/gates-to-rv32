#!/usr/bin/env python3
"""UVM 几道练习的裁判：程序已经由 make 编译好，这里换着被测电路和种子运行，核对每一次的结论。

    python3 -B judge.py factory|stall|latency|regs
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

# 练习 → 测试名、笔数、种子、（被测电路，应当通过吗）
PLAN = {
    "factory": ("zero_test", 100, (1, 2, 3), [("fifo", True), ("fifo_zero", False)]),
    "stall": ("stall_test", 60, (1, 2, 3), [("fifo", True), ("fifo_timeout", False)]),
    "latency": ("latency_test", 500, (1, 2), [("fifo", True)]),
    "regs": ("regs_test", 0, (1,), [("pwm", True), ("pwm_duty", False), ("pwm_bit7", False)]),
}


def main() -> int:
    ex = sys.argv[1]
    test, n, seeds, duts = PLAN[ex]
    bad = 0
    for dut, want in duts:
        for s in seeds:
            cmd = [f"build/ex_{ex}/sim", "+verilator+quiet", "+UVM_NO_RELNOTES", f"+verilator+seed+{s}", f"+n={n}", f"+UVM_TESTNAME={test}", f"+dut={dut}",
                   f"+verilator+coverage+file+build/ex_{ex}/cov.dat"]
            r = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            text = r.stdout.decode("utf-8", "replace")
            passed = r.returncode == 0 and re.search(r"^PASS", text, re.M) is not None
            errs = [m.group(1) for m in re.finditer(r"^UVM_(?:ERROR|FATAL) .*?@ \d+: \S+ (\[.+?\] .*)$", text, re.M)]
            info = [m.group(1) for m in re.finditer(r"^UVM_INFO .*?\[EX\] (.*)$", text, re.M)]
            ok = passed == want
            bad += not ok
            said = ("通过" if passed else "报告有错") + ("" if ok else "，这不对：" + ("应当通过" if want else "应当抓住它"))
            print(f"  {dut:<14} 种子 {s}：{said}" + (f"（{info[0]}）" if info and ok else ""))
            for e in errs[:3] if not passed and want else []:
                print("      " + e)
    print(f"PASS  {ex}" if not bad else f"FAIL  {ex}：{bad} 次运行的结论不对")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
