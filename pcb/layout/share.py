#!/usr/bin/env python3
"""谈判，缩到最小：三个信号，中间三个路口，一个路口只许一个信号走。

    share.py                 两个例子各谈一次
    share.py --no-history    同上，但是不记账：抢过的地方不会从此变贵

两个例子和价钱取自 McMurchie 和 Ebeling 1995 年的论文《PathFinder》，就是那里的图 1 和图 2。
"""
from __future__ import annotations

import sys

# 每个信号可以走哪几个路口，走那里一共多少钱（论文里进、出两段加起来）
ONE = {"1": {"A": 4, "B": 2}, "2": {"A": 6, "B": 2, "C": 8}, "3": {"B": 2, "C": 6}}
TWO = {"1": {"A": 4, "B": 2}, "2": {"B": 4, "C": 2}, "3": {"C": 2}}


def negotiate(wants: dict, learn: float = 0.5, rounds: int = 12) -> list[dict]:
    """一轮一轮地谈，返回每一轮的情况。价钱的算法和 pcb/flow/lib/router.py 一样。"""
    past = {spot: 0.0 for w in wants.values() for spot in w}      # 历史：这里一共抢过多凶
    at: dict[str, str] = {}                                       # 信号 -> 现在走哪个路口
    press, todo, log = 0.0, list(wants), []
    for _ in range(rounds):
        for s in todo:
            at.pop(s, None)                                       # 拆掉自己的，再看哪条便宜
            here = list(at.values())
            price = {spot: base * (1 + past[spot]) * (1 + press * here.count(spot))
                     for spot, base in wants[s].items()}
            at[s] = min(price, key=lambda q: (price[q], q))
        fight = {q for q in at.values() if list(at.values()).count(q) > 1}
        log.append({"at": dict(at), "fight": sorted(fight), "past": dict(past)})
        if not fight:
            break
        for q in fight:
            past[q] += learn
        todo = [s for s in wants if at[s] in fight]               # 只有在抢的才重新走
        press = 0.6 if not press else min(press * 1.4, 12.0)      # 第一轮不罚，以后越罚越重
    return log


def main() -> int:
    learn = 0.0 if "--no-history" in sys.argv else 0.5
    for name, wants in (("例 1：三个信号都看中 B", ONE), ("例 2：2 和 3 都要 C，3 没有别的路", TWO)):
        log = negotiate(wants, learn)
        print(f"  {name}")
        for k, q in enumerate(log, 1):
            if k <= 7 or k == len(log):
                go = "  ".join(f"{s}→{q['at'][s]}" for s in wants)
                past = " ".join(f"{c}{v:g}" for c, v in sorted(q["past"].items()) if v)
                print(f"    第 {k:2} 轮  {go}   " + (f"抢 {'、'.join(q['fight'])}" if q["fight"] else "谁也不挡谁")
                      + (f"   历史 {past}" if past else ""))
            elif k == 8:
                print("    ……")
        if log[-1]["fight"]:
            print(f"    谈了 {len(log)} 轮，没有谈拢")
    return 0


if __name__ == "__main__":
    sys.exit(main())
