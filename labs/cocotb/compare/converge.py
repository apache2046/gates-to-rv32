#!/usr/bin/env python3
"""覆盖率收敛得多快：四种激励，各十个种子，记下第几笔的时候碰齐 40 个仓（blocked+idle 不可能出现，不算）。

    tabbypy3 -B compare/converge.py          写 compare/converge.json，打印一张表
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from run import build, test  # noqa: E402

sys.path.insert(0, str(HERE.parent / "sol"))
KINDS = {"base": "均匀随机", "corner": "数据专挑 00 和 FF", "pressure": "两侧配合，一快一慢", "closing": "边跑边看覆盖率"}
N, SEEDS = 2000, range(1, 11)
GRID = [10, 20, 40, 60, 80, 100, 150, 200, 300, 500, 1000, 2000]


def main() -> int:
    d, _ = build(HERE.parents[1] / "oop/fifo.sv", "fifo", "icarus", {"DEPTH": 16})
    out = {}
    for how in KINDS:
        full, curves = [], []
        for seed in SEEDS:
            f = d / f"converge_{how}_{seed}.json"
            f.unlink(missing_ok=True)
            res = test(d, "test_converge", "fifo", "icarus", None, seed, {"HOW": how, "N": str(N), "OUT": str(f)})
            if not all(ok for ok, _ in res.values()) or not f.exists():
                sys.exit(f"FAIL  {how} 种子 {seed}：{res}")
            points = json.loads(f.read_text(encoding="utf-8"))
            full.append(next((k for k, c in points if c >= 40), None))
            curves.append([max((c for k, c in points if k <= g), default=0) for g in GRID])
        out[how] = {"full": full, "median": [statistics.median(c[i] for c in curves) for i in range(len(GRID))]}
    (HERE / "converge.json").write_text(json.dumps({"n": N, "grid": GRID, "kinds": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"十个种子，每个 {N} 笔。碰齐 40 个仓用了几笔；以及跑到第几笔时碰到了几个仓（中位数）")
    print("  " + " " * 24 + "碰齐用了几笔（中位数，最少到最多）" + "   " + " ".join(f"{g:>5}" for g in GRID))
    for how, name in KINDS.items():
        got = sorted(k for k in out[how]["full"] if k is not None)
        text = f"{statistics.median(got):.0f}（{got[0]} 到 {got[-1]}）" + (f"，{len(out[how]['full']) - len(got)} 个种子没碰齐" if len(got) < len(SEEDS) else "") if got else "都没碰齐"
        w = sum(2 if ord(c) > 0x2E7F else 1 for c in name)
        w2 = sum(2 if ord(c) > 0x2E7F else 1 for c in text)
        print("  " + name + " " * (24 - w) + text + " " * max(1, 37 - w2) + " ".join(f"{m:>5.0f}" for m in out[how]["median"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
