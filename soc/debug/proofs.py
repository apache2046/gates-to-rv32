#!/usr/bin/env python3
"""跑完 fv/ 里的全部形式验证任务，打印一张表：该证明的都证明了，写错的版本都抓住了（make proofs）。"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

TASKS = [  # 文件，任务，应当的结果，说明
    ("tap", "prove", "PASS", "TAP：从 16 个状态的任何一个出发，5 个 1 一定回到复位"),
    ("tap", "cover", "PASS", "TAP：4 个 1 不够的例子"),
    ("cdc", "prove", "PASS", "过桥：不丢、不重、不错，结果也对"),
    ("cdc", "seen", "PASS", "过桥：tck 停住了，对面照样做完"),
    ("cdc", "nohold", "FAIL", "不另外存一份的版本"),
    ("cdc", "rdata", "FAIL", "先翻 ack 的版本"),
    ("cdc", "nosync", "PASS", "没有同步器的版本：这里看不出错"),
]


def main() -> int:
    ok = True
    for name, task, want, what in TASKS:
        p = subprocess.run(["make", "-s", f"formal-{name}", f"T={task}"], cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        m = re.search(r"DONE \((\w+), rc=", p.stdout)
        got = m[1] if m else "没有结果"
        why = re.search(r"failed assertion \w+\.(\w+) .* step (\d+)", p.stdout)
        extra = f"：第 {why[2]} 步违反 {why[1]}" if why else ""
        if want == "FAIL":
            shown = f"抓住{extra}" if got == "FAIL" else "漏掉"
        else:
            shown = "成立" if got == "PASS" else f"不成立{extra}"
        ok &= got == want
        print(f"formal-{name} T={task:<7} {what}\n    {shown}" + ("" if got == want else "    ← 和预期不同"), flush=True)
    print("CHECK PASS：形式验证" if ok else "FAIL  形式验证")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
