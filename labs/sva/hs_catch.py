"""逐条犯规，看 hs_checker 报的是不是那一条：Icarus、Verilator 各仿真一遍，SymbiYosys 再各找一遍反例。

    python3 -B hs_catch.py        要先有 build/tb_hs.vvp、build/v_hs/sim 和 build/hsrc_*（make hs-catch 会先准备好）
任何一格和预期不同，最后一行就是 FAIL。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 说明, tb_hs 的 +bad=, hs_src 的任务, 应当报的断言
CASES = [("守规矩", "none", "bad0", None), ("等到一半放下 valid", "hold", "bad1", "a_hold"), ("等到一半换了数据", "data", "bad2", "a_stable"),
         ("复位期间举着 valid", "reset", "bad3", "a_reset"), ("接收方一直不收", "wait", "bad4", "a_wait"), ("ready 是 x", "x", None, "a_known")]


def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - width(s))


def sim(cmd: list[str], rx: str) -> tuple[str | None, str]:
    out = subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    m = re.search(rx, out, re.M)
    if not m:
        return None, "没有报错" if "PASS" in out else "没有跑到最后"
    d = m.groupdict()
    return d["name"], f"{d['name']}，{int(d['t']) // 1000} ns"


def formal(task: str) -> tuple[str | None, str]:
    log = (HERE / f"build/hsrc_{task}/logfile.txt").read_text(encoding="utf-8")
    m = re.search(r"failed assertion \S*?(a_\w+) at \S+ step (\d+)", log)
    if m:
        return m.group(1), f"{m.group(1)}，第 {m.group(2)} 步"
    return None, "证明成立" if "successful proof by k-induction" in log else "没有结论"


def main() -> int:
    bad = 0
    print(pad("违反了哪一条", 24) + pad("Icarus", 20) + pad("Verilator", 20) + "SymbiYosys")
    for what, plus, task, want in CASES:
        got = [sim(["vvp", "-n", "build/tb_hs.vvp", f"+bad={plus}"], r"^ERROR: .*\n\s+Time: (?P<t>\d+)\s+Scope: \S+\.(?P<name>a_\w+)"),
               sim(["build/v_hs/sim", "+verilator+coverage+file+build/coverage.dat", f"+bad={plus}"], r"^\[(?P<t>\d+)\] %Error: .* in \S+\.(?P<name>a_\w+):"),
               formal(task) if task else (want, "（不查 x）")]
        if plus == "x":
            got[1] = (want, "（两态，没有 x）")
        bad += any(name != want for name, _ in got)
        print(pad(what, 24) + pad(got[0][1], 20) + pad(got[1][1], 20) + got[2][1])
    print("PASS  hs_checker：每一种犯规都报出了对应的那条断言，守规矩的没有误报" if not bad else f"FAIL  hs_checker：{bad} 行和预期不同")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
