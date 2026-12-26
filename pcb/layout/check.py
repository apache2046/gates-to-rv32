#!/usr/bin/env python3
"""这个目录里的程序自己对不对。每一项都拿另一条路算出来的结果去比；放进去的错也要抓得住。"""
from __future__ import annotations

import copy
import json
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

import cut
import hw
import lee
import mini
import planes
import rules
import share
from parts import Desk, drc
from place import NEAR, Layout, anneal, scatter

fails = 0


def check(name: str, good: bool, text: str = "") -> None:
    global fails
    fails += not good
    print(f"  {'ok  ' if good else '不对'}  {name}" + (f"　{text}" if text else ""), flush=True)


def boards() -> None:
    """拆开再拼回去，和原来的一样。"""
    for name in ("count4", "core"):
        desk = Desk(name)
        new = desk.build(desk.hand)
        worst = max(math.dist(p["at"], q["at"]) for p, q in zip(sorted(desk.board["pads"], key=str_key),
                                                               sorted(new["pads"], key=str_key)))
        check(f"{name} 拆成器件再拼回去", worst < 1e-3 and len(new["pads"]) == len(desk.board["pads"]),
              f"{len(new['pads'])} 块焊盘，最多差 {worst:.4f} mm")


def str_key(p):
    return p["ref"], p["pad"], p["side"], round(p["at"][0], 1), round(p["at"][1], 1)


def layout() -> None:
    """退火时一点一点改的总长，和从头算一遍的一样。"""
    desk = Desk("count4")
    lay = Layout(desk, anneal(desk, 3, steps=1500), NEAR)
    rnd = random.Random(1)
    lay2 = Layout(desk, scatter(desk, rnd), NEAR)
    for _ in range(400):
        ref = rnd.choice(list(desk.parts))
        lay2.attempt({ref: (rnd.uniform(2, 40), rnd.uniform(2, 26), 90 * rnd.randrange(4))}, lambda d: d < 5)
    fresh = Layout(desk, lay2.at, NEAR)
    check("增量算的飞线", abs(lay2.total() - fresh.total()) < 1e-6 and lay2.fits(lay2.at),
          f"{lay2.total():.3f} 和 {fresh.total():.3f} mm")
    check("退火比随便摆好", lay.total() < 0.7 * fresh.total() + 60, f"{lay.total():.0f} mm")


def gaps() -> None:
    """两块铜的距离：公式和沿着边一点一点量出来的比。"""
    rnd, worst = random.Random(5), 0.0

    def one():
        x, y, k = rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.randrange(3)
        if k == 0:
            pts = [(x, y)]
        elif k == 1:
            pts = [(x, y), (x + rnd.uniform(-2, 2), y + rnd.uniform(-2, 2))]
        else:
            a, w, h = rnd.uniform(0, 3), rnd.uniform(0.2, 1), rnd.uniform(0.2, 1)
            pts = [(x + i * math.cos(a) - j * math.sin(a), y + i * math.sin(a) + j * math.cos(a))
                   for i, j in ((-w, -h), (w, -h), (w, h), (-w, h))]
        return rules.Copper("n", "F", "x", pts, rnd.uniform(0.05, 0.3))

    n = 0
    for _ in range(400):
        a, b = one(), one()
        d = rules.gap(a, b)
        if d < 0.02:
            continue
        n += 1
        slow = min(math.dist(p, q) for p in dots(a) for q in dots(b)) - a.r - b.r
        worst = max(worst, abs(slow - d))
    check("两块铜的距离", worst < 0.012, f"{n} 对，和一点一点量的最多差 {worst:.4f} mm")


def dots(c, step=0.04):
    out = []
    for p, q in c.edges:
        n = max(1, math.ceil(math.dist(p, q) / step))
        out += [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(n + 1)]
    return out


def judges() -> None:
    """我们的裁判和 pcb/flow 的裁判，写法完全不同：随便挪动一段线，两边说的要一样。"""
    for name in ("count4", "core"):
        desk = Desk(name)
        good = json.loads((desk.b.OUT / "routes.json").read_text(encoding="utf-8"))
        rnd, same, dirty = random.Random(9), 0, 0
        n = 60 if name == "count4" else 12
        for _ in range(n):
            r = copy.deepcopy(good)
            t = rnd.choice(r["tracks"])
            dx, dy = rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3)
            for p in (t["a"], t["b"]):
                p[0], p[1] = p[0] + dx, p[1] + dy
            mine = {k for k, _ in rules.judge(desk, r)} & {"间距", "短路", "断路"}
            theirs = desk.judge(desk.board, r)
            same += bool(mine) == bool(theirs)
            dirty += bool(theirs)
        check(f"{name}：和 pcb/flow 的检查对", same == n and 0 < dirty and not rules.judge(desk, good),
              f"挪动 {n} 次，{dirty} 次弄坏了，两边 {same} 次说的一样")


def waves() -> None:
    """圈数自己就是证明：相邻两格最多差 1，所以走到第 n 圈至少要 n 步；而找到的路正好 n 步。"""
    rnd, bad = random.Random(2), 0
    for _ in range(200):
        free = hw.scatter(rnd, rnd.randint(6, 26), rnd.randint(6, 20))
        a, b = hw.pick(rnd, free)
        if not a:
            continue
        ring = lee.wave(free, a, None)
        bad += any(abs(ring[c] - ring.get(q, 99)) > 1 for c in ring for q in lee.around(c) if lee.can(free, q))
        near = lee.wave(free, a, b)
        seen, path = lee.astar(free, a, b)
        if b not in ring:
            bad += b in near or bool(path)
            continue
        way = lee.back(near, b)
        for p in (way, path):
            bad += len(p) - 1 != ring[b] or p[0] != a or p[-1] != b
            bad += any(v not in lee.around(u) or not lee.can(free, v) for u, v in zip(p, p[1:]))
    check("水波、往回走、A*", bad == 0, "两百张随机地图")


def toys() -> None:
    for m in mini.boards():
        paths, log = m.negotiate()
        m.wires = {c: n for n, p in paths.items() for c in p if c not in m.home}
        bad, cells, holes = mini.judge(m)
        want = [mini.steps(p) for p in paths.values()]
        check(f"小板：{m.name}", not bad and (cells, holes) == (sum(k for k, _ in want), sum(v for _, v in want)),
              f"{len(log)} 轮，{cells} 格线，{holes} 个过孔")
        spot = next(c for c in m.wires if m.wires[c] == "A")
        del m.wires[spot]
        check("　擦掉一格就断", bool(mini.judge(m)[0]))
    ends = [share.negotiate(w, k)[-1] for w in (share.ONE, share.TWO) for k in (0.5, 0.0)]
    check("论文里的两个例子", ends[0]["at"] == ends[2]["at"] == {"1": "A", "2": "B", "3": "C"} and not ends[1]["fight"]
          and bool(ends[3]["fight"]), "例 2 不记账就谈不拢")
    stuck = [m.negotiate(0, 40, Fraction(3, 5), Fraction(7, 5), math.inf)[1] for m in mini.boards()[:2]]
    check("不记账，罚款不封顶也没有用", all(q[-1]["fight"] and all(p["paths"] == q[-1]["paths"] for p in q[20:]) for q in stuck),
          "小板 1 和 2，用分数算 40 轮，后 20 轮没有一根线动过")


def loops() -> None:
    square = [(0, 0), (4, 0), (4, 3), (0, 3)]
    eight = [(0, 0), (2, 2), (2, 0), (0, 2)]
    check("围出的面积", abs(planes.enclosed(square) - 12) < 0.05 and abs(planes.enclosed(eight) - 2) < 0.1,
          f"4 x 3 的长方形 {planes.enclosed(square):.2f}，自己交叉的 8 字 {planes.enclosed(eight):.2f}")
    box = [(1, 1), (3, 1), (3, 3), (1, 3)]
    t = [{"net": "a", "side": "B", "a": [0, 2], "b": [4, 2]}, {"net": "b", "side": "B", "a": [1.5, 2], "b": [2.5, 2]},
         {"net": "c", "side": "F", "a": [0, 2], "b": [4, 2]}]
    check("谁跨过了边界", sorted(cut.crossings(t, [box])) == [("a", (1.0, 2.0)), ("a", (3.0, 2.0))])


def main() -> int:
    for f in (boards, layout, gaps, judges, waves, toys, loops):
        f()
    print(f"{'FAIL' if fails else 'PASS'}  check.py：{fails} 项不对" if fails else "PASS  check.py：全部对得上")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
