#!/usr/bin/env python3
"""一次没有用的改进：同样的板，老规矩和新规矩各布一遍，只看一块和看十五块，结论不一样。

    control.py                 读 data/stress.csv：四层板 core，挪动过的小零件，每块两种规矩各布一次
    control.py --limit 60      每块最多谈 60 轮：各布得通几块
    control.py --history       记账和不记账

每一行当初都是 pcb/flow 的布线器真跑出来的，加起来跑了一个小时左右，见 data/SOURCE.txt。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from itertools import product
from statistics import median

from parts import FLOW, HERE, wide


def read() -> list[dict]:
    with open(HERE / "data" / "stress.csv", encoding="utf-8", newline="") as f:
        return [{k: v if k in ("板", "规矩") else float(v) for k, v in q.items()} for q in csv.DictReader(f)]


def pairs(rows: list[dict]) -> list[tuple[str, int, int]]:
    """[(哪一块, 老规矩几轮, 新规矩几轮)]：同一块板，只差规矩。"""
    got = {(q["放大"], q["挪法"], q["规矩"]): int(q["用了几轮"]) for q in rows if q["板"] == "core"}
    return [(("原样" if s == 0 else f"挪法 {s:.0f}") + ("" if big == 1 else f"，线和间距放大 {big:g} 倍"), n, got[big, s, "新"])
            for (big, s, rule), n in sorted(got.items()) if rule == "老"]


def by_luck(diff: list[int]) -> float:
    """新旧要是一样好，每一块的差是正是负，就像抛硬币。把所有的正负号组合都试一遍：
    有几成的组合，平均差得和真的一样多，或者更多？"""
    real = abs(sum(diff))
    some = [d for d in diff if d]                      # 差是 0 的，正负号都一样
    far = sum(abs(sum(s * d for s, d in zip(signs, some))) >= real for signs in product((1, -1), repeat=len(some)))
    return far / 2 ** len(some)


def last_two() -> tuple[int, int]:
    """记账的 core：从哪一轮起只剩两根线在抢，哪一轮布通。"""
    log = json.loads((FLOW / "out" / "core" / "routes.json").read_text(encoding="utf-8"))["log"]
    left = [q["fighting"] for q in log if "polish" not in q]
    return next(i + 1 for i in range(len(left)) if set(left[i:-1]) == {2}), len(left)


def frozen(file: str) -> tuple[int, int, int, int, int]:
    """不记账的 core：从哪一轮到哪一轮，抢的东西不再变；这些轮里一共重走几次，换了路的几次；最后还有几根在抢。"""
    with open(HERE / "data" / file, encoding="utf-8", newline="") as f:
        rows = [[int(v) for v in q] for q in list(csv.reader(f))[1:]]
    first = next(i for i in range(len(rows)) if all(q[3:] == rows[-1][3:] for q in rows[i:]))
    late = rows[first + 1:]
    return late[0][0], late[-1][0], sum(q[1] for q in late), sum(q[2] for q in late), late[-1][3]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--history", action="store_true")
    a = ap.parse_args()
    rows = read()
    if a.history:
        print("  板        零件怎么挪     记账          不记账")
        for q in rows:
            if q["规矩"] == "不记账":
                twin = next(p for p in rows if (p["板"], p["挪法"], p["放大"], p["规矩"]) == (q["板"], q["挪法"], 1.0, "老"))
                say = [f"{p['用了几轮']:.0f} 轮布通" if p["布通"] else f"{p['用了几轮']:.0f} 轮了，还有 {p['还在抢']:.0f} 根在抢" for p in (twin, q)]
                print(f"  {q['板']:<10}{wide('原样' if q['挪法'] == 0 else '挪法 %.0f' % q['挪法'], 14)}{wide(say[0], 14)}{say[1]}")
        a, b = last_two()
        print(f"  core 原样，记账：第 {a} – {b - 1} 轮只剩 2 根在抢，第 {b} 轮布通")
        for file, name in (("frozen.csv", "不记账"), ("free.csv", "不记账、不封顶")):
            a, b, again, moved, left = frozen(file)
            print(f"  core 原样，{name}：第 {a} – {b} 轮，拆了重走 {again} 次，换了路的 {moved} 次，还有 {left} 根在抢")
        return 0
    got = pairs(rows)
    if a.limit:
        old, new = (sum(q[k] <= a.limit for q in got) for k in (1, 2))
        print(f"  最多 {a.limit} 轮：{len(got)} 块里，老规矩布通 {old} 块，新规矩 {new} 块")
        return 0
    print("  四层板 core                    老规矩  新规矩     差")
    for name, x, y in got:
        print(f"  {wide(name, 30)}{x:5d}{y:8d}{y - x:+7d}" + ("   ← 当初只看了这一块" if name == "原样" else ""))
    diff = [y - x for _, x, y in got]
    print(f"  {wide('中位数', 30)}{median(q[1] for q in got):5.0f}{median(q[2] for q in got):8.0f}")
    print(f"  新规矩平均多用 {sum(diff) / len(diff):.1f} 轮；全凭运气，差得这么多或更多的有 {100 * by_luck(diff):.0f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
