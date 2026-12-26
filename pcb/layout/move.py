#!/usr/bin/env python3
"""只挪一个芯片：整台电脑的板上，时钟 QSPI_SCK 要送到 flash（U2）、PSRAM（U3）和 U9。U9 摆在哪里，这根线差多少？

    move.py            现在的位置，和最初的位置（别的器件都不动），两边的飞线和布好的线
    move.py --run      把 U9 挪回最初的位置，重新布一遍整块板（一分钟），存进 data/move.txt
"""
from __future__ import annotations

import argparse
import json
import math
import sys

import planes
import rules
from parts import HERE, Desk, ratsnest

NET, FROM, CHIP = "/QSPI_SCK", "R50.2", "U9.3"         # 从串联电阻出来；U9 的 3 脚接时钟
OLD = {"U9": (30.0, 41.0, 0), "C36": (24.6, 41.0, 90)}                      # 第一版的位置，连同它的电容


def rats(desk: Desk, place: dict) -> float:
    """这个网络的飞线有多长：不看布线器的运气，只看摆在哪里。"""
    return sum(math.dist(a, b) for n, a, b in ratsnest.lines(desk.build(place)) if n == NET)


def branch(desk: Desk, routes: dict) -> tuple[float, float]:
    """(整个网络多长, 只通向 U9 的那一截多长)。"""
    ends = sorted({f"{p['ref']}.{p['pad']}" for p in desk.board["pads"] if p["net"] == NET} - {FROM, CHIP})
    mine = planes.walk(desk, routes, NET, FROM, CHIP)
    others = {q for e in ends if not e.startswith(("TP", "R", "J")) for q in planes.walk(desk, routes, NET, FROM, e)}
    k = max((i for i, q in enumerate(mine) if q in others), default=0)
    whole = sum(math.dist(t["a"], t["b"]) for t in routes["tracks"] if t["net"] == NET)
    return whole, planes.length(mine[k:])


def run() -> None:
    desk = Desk("g1")
    board = desk.build({**desk.hand, **OLD})
    r, ok, res = desk.route(board, say=print)
    bad = desk.judge(board, res)
    if not ok or bad:
        sys.exit(f"没有布通，或者不合规则：{bad[:2]}")
    keep = {k: [q for q in res[k] if q["net"] == NET] for k in ("tracks", "vias")}
    (HERE / "data" / "move.txt").write_text(
        "# 整台电脑的板，只把 U9 和它的电容 C36 挪回第一版的位置，重新布一遍；这里只留下时钟 QSPI_SCK 的线（move.py --run）\n"
        f"# 谈了 {len(r.log)} 轮，全部布通\n" + rules.to_text(keep), encoding="utf-8")


def numbers() -> dict:
    desk = Desk("g1")
    now = json.loads((desk.b.OUT / "routes.json").read_text(encoding="utf-8"))
    old = rules.from_text((HERE / "data" / "move.txt").read_text(encoding="utf-8"))
    place = {**desk.hand, **OLD}
    there = Desk("g1")
    there.board = desk.build(place)
    a, b = branch(there, old), branch(desk, now)
    return {"old": {"rats": rats(desk, place), "mm": a[0], "branch": a[1]},
            "now": {"rats": rats(desk, desk.hand), "mm": b[0], "branch": b[1]}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.run:
        run()
    d = numbers()
    if a.json:
        print(json.dumps({k: {n: round(v, 1) for n, v in q.items()} for k, q in d.items()}))
        return 0
    print("  时钟 QSPI_SCK        飞线    布好的线   只通向 U9 的一截")
    for k, name in (("old", "U9 在最初的位置"), ("now", "U9 在 flash 正下方")):
        q = d[k]
        print(f"  {name:<{18 - sum(ord(c) > 0x2e80 for c in name)}}{q['rats']:6.0f} mm{q['mm']:8.0f} mm{q['branch']:12.0f} mm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
