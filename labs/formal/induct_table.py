"""归纳深度 k 从 1 加到 8，看小计数器的哪几种写法证得出“q 永远到不了 15”。

    python3 -B induct_table.py
每一格真的运行一次 sby（mode prove，depth k）。✓ 证明成立   ？ 没有结论（递推那一步失败）
"""
from __future__ import annotations

import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "build" / "induct"
KS = range(1, 9)
ROWS = [("每个周期都数", {}, False), ("多一个使能 en", {"HOLD": 1}, False), ("多一个使能，加上不变式 q <= 9", {"HOLD": 1}, True), ("多一个使能，回零条件写成 q >= 9", {"HOLD": 1, "SAFE": 1}, False)]


def one(job) -> str:
    row, k = job
    _, params, inv = ROWS[row]
    d = WORK / f"r{row}_k{k}"
    d.mkdir(parents=True, exist_ok=True)
    chparam = "\n".join(f"chparam -set {p} {v} cnt" for p, v in params.items())
    (d / "x.sby").write_text(f"""[options]
mode prove
depth {k}
[engines]
smtbmc yices
[script]
read_verilog -formal -sv {'-DINVARIANT ' if inv else ''}cnt.sv
{chparam}
prep -top cnt
[files]
{HERE / 'cnt.sv'}
""")
    out = subprocess.run(["sby", "-f", "-j", "1", "x.sby"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    m = re.search(r"DONE \((\w+)", out)
    return {"PASS": "✓", "UNKNOWN": "？", "FAIL": "✗"}.get(m.group(1) if m else "", "错误")


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))


def main() -> int:
    jobs = [(r, k) for r in range(len(ROWS)) for k in KS]
    with ThreadPoolExecutor(2) as ex:
        res = dict(zip(jobs, ex.map(one, jobs)))
    print(pad("归纳深度 k", 36) + "".join(pad(str(k), 5) for k in KS).rstrip())
    for r, (name, _, _) in enumerate(ROWS):
        print(pad(name, 36) + "".join(pad(res[r, k], 5) for k in KS).rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
