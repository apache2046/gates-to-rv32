"""小系统 chain 里依次换进六个错误版本：只靠 scoreboard 看到什么，挂上 hs_checker 又看到什么。

    python3 -B chain_table.py          make chain-table 调用它；第一次要编译七遍，一两分钟
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUGS = [None, "arb_nolock", "fifo_lap", "fifo_push", "fifo_elseif", "skid_drop", "skid_reload"]


def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - width(s))


def out(cmd: list[str]) -> str:
    p = subprocess.run(cmd, cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.stdout.decode("utf-8", "replace")


def main() -> int:
    print(pad("换进去的错误", 20) + pad("只有 scoreboard", 26) + "挂上 hs_checker")
    bad = 0
    for bug in BUGS:
        exe = HERE / f"build/v_chain{'_' + bug if bug else ''}/sim"
        args = [f"DUT=bugs/{bug}.sv"] if bug else []
        first = out(["make", "-s", "chain", *args])
        plain = out([str(exe), "+verilator+quiet", "+verilator+noassert", "+verilator+coverage+file+build/coverage.dat"])
        m = re.search(r"FAIL  chain：(\d+) ns", plain)
        score = f"{m.group(1):>4} ns 次序不对" if m else "全部到齐" if "PASS" in plain else "？"
        a = re.search(r"^\[(\d+)\] %Error: .*?failed in tb_chain\.dut\.(\S+)\.g_\w+\.(a_\w+):", first, re.M)
        chk = f"{int(a.group(1)) // 1000:>4} ns  {a.group(2)} 报 {a.group(3)}" if a else "没有报错"
        bad += (bug is None) != (score == "全部到齐" and a is None)
        print(pad(bug or "（没有错）", 20) + pad(score, 26) + chk)
    print("PASS  chain：正确的系统没有误报，每个错误至少被一种办法抓住" if not bad else f"FAIL  chain：{bad} 行不对")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
