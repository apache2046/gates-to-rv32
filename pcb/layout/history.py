#!/usr/bin/env python3
"""把谈判的“账本”拍成一张张照片：四层板 core 上，哪里一共被抢过多凶。书里那座山就是它。

    history.py -o build/history.json      重新布一遍 core（一两分钟），隔几轮拍一张
    history.py --frozen                   不记账，布到第 150 轮（五到八分钟）：每一轮有几根线换了路，写进 build/frozen.csv

布线器记账的那张表（router.py 里的 hist）有正反两面、每 0.1 mm 一格，一个格点被抢过一轮就加 0.5。
这里把 1 mm 见方以内的加在一起，正反两面也加在一起。
"""
from __future__ import annotations

import argparse
import json
import sys

from parts import HERE, Desk, router, walls

SHOTS = (1, 3, 6, 12, 25, 45)                          # 拍第几轮；布通的那一轮也拍


class Watched(router.Router):
    """和原来的布线器一模一样，只是每一轮结束的时候多做一件事。"""

    def _tell(self, nets, bad, seconds: float) -> None:
        super()._tell(nets, bad, seconds)
        k = self.log[-1]["round"]
        if k in SHOTS or not bad:
            w, coarse = self.w, {}
            step = round(1 / w.g)
            for i, v in enumerate(self.hist):
                if v:
                    c = w.Y[i] // step * 1000 + w.X[i] // step
                    coarse[c] = coarse.get(c, 0) + v
            self.shots.append({"round": k, "fighting": len(bad), "points": self.log[-1]["points"],
                               "cells": [[c // 1000, c % 1000, v] for c, v in sorted(coarse.items())]})


class Frozen(router.Router):
    """也是原来的布线器，每一轮多记一行：重走了几个网络，其中几个和上一轮走得不一样。"""

    def _tell(self, nets, bad, seconds: float) -> None:
        super()._tell(nets, bad, seconds)
        now = {n.name: [list(p) for p in n.paths] for n in nets}
        q = self.log[-1]
        moved = sum(now[n] != self.old.get(n) for n in now)
        self.rows.append([q["round"], q["routed"], moved, q["fighting"], q["points"]])
        self.old = now


def frozen(desk: Desk, out) -> int:
    b = desk.b
    r = Frozen(walls.Walls(desk.board, desk.rules, b.PATTERNS, b.PLANES, b.VIAS, b.WIRES, b.GRID), b.HURRY)
    r.learn, r.rows, r.old = 0.0, [], {}
    r.run()
    out.write_text("轮,重走的网络,换了路的,还在抢的,格点\n" + "".join(",".join(map(str, q)) + "\n" for q in r.rows), encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", default="build/history.json")
    ap.add_argument("--frozen", action="store_true")
    a = ap.parse_args()
    desk = Desk("core")
    if a.frozen:
        (HERE / "build").mkdir(exist_ok=True)
        return frozen(desk, HERE / "build" / "frozen.csv")
    b = desk.b
    r = Watched(walls.Walls(desk.board, desk.rules, b.PATTERNS, b.PLANES, b.VIAS, b.WIRES, b.GRID), b.HURRY)
    r.shots = []
    ok = r.run()
    (HERE / a.o).parent.mkdir(exist_ok=True)
    (HERE / a.o).write_text(json.dumps({"size": desk.board["size"], "shots": r.shots}, separators=(",", ":")), encoding="utf-8")
    for q in r.shots:
        top = max(q["cells"], key=lambda c: c[2])
        print(f"  第 {q['round']:3} 轮：记过账的有 {len(q['cells']):4} 平方毫米，一共 {sum(c[2] for c in q['cells']):6.1f}，"
              f"最高的在 ({top[1]}, {top[0]}) mm 一带，{top[2]:g}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
