"""检查这几个工具自己：该看出差别的时候看得出来，不该有差别的时候不乱说。"""
import random

import ab
import path as critical


def want(ok: bool, what: str) -> None:
    if not ok:
        raise SystemExit(f"FAIL  {what}")


same = [100.0, 101.0, 99.0, 102.0, 98.0]
want(ab.permutation(same, same) == 1.0, "一组数和它自己比，p 应当是 1")
want(ab.permutation([1.0, 2, 3, 4, 5], [11.0, 12, 13, 14, 15]) == 2 / 252, "完全分开的两组五个数，p 应当是 2 ÷ 252")
want(ab.compare([100.0 + i % 3 for i in range(12)], [90.0 + i % 3 for i in range(12)])["verdict"] == "真的慢了", "慢了一成，应当看得出来")
# 两组数出自同一个来源：误报的机会应当在 5% 上下
rng, alarms = random.Random(7), 0
for _ in range(400):
    x = [rng.gauss(100, 5) for _ in range(12)]
    alarms += ab.permutation(x[:6], x[6:]) < 0.05
want(8 <= alarms <= 36, f"没有差别的时候，400 次里误报了 {alarms} 次")
steps = [{"kind": "clk-to-q", "ns": 0.5, "net": "a[3]", "loc": [1, 1]}, {"kind": "routing", "ns": 1.0, "net": "a[3]", "loc": [2, 1]}, {"kind": "logic", "ns": 0.2, "net": "b", "loc": [2, 1]}]
rows = critical.summary({"steps": steps})
want(len(rows) == 2 and abs(rows[0]["ns"] - 1.5) < 1e-9 and abs(rows[0]["wire"] - 1.0) < 1e-9, "同一根线的几段应当合成一行")
print(f"PASS  selftest：统计工具该响的时候响，不该响的时候 400 次里误报 {alarms} 次")
