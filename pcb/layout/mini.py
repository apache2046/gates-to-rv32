#!/usr/bin/env python3
"""三块巴掌大的板：几百个格子，四五个网络。先一根一根地布，再让它们谈判。
网页里那个部件用的是同一套板、同一套算法。

    mini.py                         每块板：把布线的次序全部试一遍，再谈判一次
    mini.py --show 2                第 2 块板谈判的结果，用字符画出来
    mini.py --show 1 --order CABD   照这个次序一根一根地布
    mini.py --no-history            谈判的时候不记账
    mini.py --free                  不记账，罚款也不封顶，用两种数各算一遍
    mini.py --turns                 每个网络从哪一头出发都试一遍，数一数谈得拢几种
    mini.py --mine 文件             检查你自己画的线

板子写在 data/mini.txt 里。格子记成 (面, y, x)：面 0 是正面，1 是反面。
一格里只放得下一个网络的一根线；过孔把正反两格一起占住。
"""
from __future__ import annotations

import argparse
import heapq
import json
import sys
from fractions import Fraction
from itertools import permutations
from pathlib import Path

from parts import wide

HERE = Path(__file__).resolve().parent
VIA = 3                                                # 打一个过孔，算多走 3 步


class Mini:
    """一块小板。pads：{网络: [起点, 终点]}；walls：谁也不能走的格子；wires：画在图上的线。"""

    def __init__(self, name: str, rows: list[str]):
        sides = [r.split() for r in rows]
        self.name, self.sides, self.h, self.w = name, len(sides[0]), len(rows), len(sides[0][0])
        self.pads: dict[str, list] = {}
        self.walls, self.wires = set(), {}
        for y, row in enumerate(sides):
            for s, line in enumerate(row):
                for x, c in enumerate(line):
                    if c == "#":
                        self.walls.add((s, y, x))
                    elif c.isupper():
                        self.pads.setdefault(c, []).append((s, y, x))
                    elif c.islower():
                        self.wires[s, y, x] = c.upper()
        self.pads = {n: sorted(q, key=lambda c: c[2]) for n, q in sorted(self.pads.items())}     # 从左边出发
        self.home = {c: n for n, q in self.pads.items() for c in q}                  # 焊盘是谁家的

    def around(self, cell):
        """邻居，和走过去算几步。"""
        s, y, x = cell
        for q in ((s, y - 1, x), (s, y + 1, x), (s, y, x - 1), (s, y, x + 1)):
            if 0 <= q[1] < self.h and 0 <= q[2] < self.w:
                yield q, 1
        if self.sides == 2:
            yield (1 - s, y, x), VIA

    def open(self, cell, net) -> bool:
        return cell not in self.walls and self.home.get(cell, net) == net

    def find(self, net, price=lambda cell, step: step) -> tuple[list, dict]:
        """从起点到终点最省的路。price(格子, 步数) 是走进这一格要付多少，None 是不许走。
        返回 (路, {格子: 到这里一共花多少})；走不到的时候，路是空的。"""
        start, goal = self.pads[net]
        cost, came, done = {start: 0}, {}, set()
        heap, n = [(0, 0, start)], 0                   # n：花费一样时，先放进去的先看
        while heap:
            _, _, cell = heapq.heappop(heap)
            if cell in done:
                continue
            done.add(cell)
            if cell == goal:
                path = [goal]
                while path[-1] in came:
                    path.append(came[path[-1]])
                return path[::-1], {c: cost[c] for c in done}
            for q, step in self.around(cell):
                if q in done or not self.open(q, net):
                    continue
                p = price(q, step)
                if p is not None and cost[cell] + p < cost.get(q, float("inf")):
                    cost[q], came[q] = cost[cell] + p, cell
                    n += 1
                    heapq.heappush(heap, (cost[q], n, q))
        return [], {c: cost[c] for c in done}

    # ---- 一根一根地布：先布的占住地方，后布的绕着走 ------------------------------------------
    def one_by_one(self, order) -> dict:
        """返回 {网络: 路}，布不通的不在里面。"""
        taken, out = set(), {}
        for net in order:
            path, _ = self.find(net, lambda cell, step: None if cell in taken else step)
            if path:
                out[net] = path
                taken |= set(path)
        return out

    # ---- 谈判：都可以走，抢着用就加价 --------------------------------------------------------
    def negotiate(self, learn: float = 0.5, rounds: int = 60, press=0.6, grow=1.4, top=12.0) -> tuple[dict, list]:
        """返回 ({网络: 路}, 每一轮的情况)。全部谈拢以后，最后一条的 fight 是空的。"""
        past: dict = {}                                # 历史：每一格一共抢过多凶
        paths: dict = {}
        fine, todo, log = 0, list(self.pads), []       # 罚款：第一轮不罚，以后越罚越重，到 top 为止
        for _ in range(rounds):
            for net in todo:
                paths.pop(net, None)                   # 拆掉自己的，再看哪条便宜
                use: dict = {}
                for p in paths.values():
                    for c in p:
                        use[c] = use.get(c, 0) + 1
                paths[net], _ = self.find(net, lambda cell, step, u=use: step
                                          * (1 + past.get(cell, 0)) * (1 + fine * u.get(cell, 0)))
            count: dict = {}
            for p in paths.values():
                for c in p:
                    count[c] = count.get(c, 0) + 1
            fight = sorted(c for c, k in count.items() if k > 1)
            log.append({"fight": fight, "nets": sorted(n for n, p in paths.items() if set(p) & set(fight)),
                        "paths": dict(paths)})
            if not fight:
                break
            for c in fight:
                past[c] = past.get(c, 0) + learn
            todo = log[-1]["nets"]                     # 只有在抢的才重新布
            fine = min(fine * grow, top) if fine else press
        return paths, log


def steps(path) -> tuple[int, int]:
    """一条路走了几格、打了几个过孔。"""
    holes = sum(a[0] != b[0] for a, b in zip(path, path[1:]))
    return len(path) - 1 - holes, holes


def read(f: Path) -> list[Mini]:
    """`= 名字` 开头，后面是地图：. 能走，# 不能走，大写字母是焊盘，小写字母是线；反面写在正面的右边。"""
    out, name, rows = [], "", []
    for line in [*f.read_text(encoding="utf-8").splitlines(), "="]:
        if line.startswith("="):
            if rows:
                out.append(Mini(name, rows))
            name, rows = line[1:].strip(), []
        elif line.strip() and not line.startswith("%"):
            rows.append(line)
    return out


def boards() -> list[Mini]:
    return read(HERE / "data" / "mini.txt")


def web(m: Mini) -> dict:
    """给网页部件 pcblayout_route 的数据：格子写成一个编号，面·宽·高 + 行·宽 + 列。"""
    def one(c):
        return c[0] * m.w * m.h + c[1] * m.w + c[2]

    return {"name": m.name, "w": m.w, "h": m.h, "sides": m.sides, "walls": sorted(map(one, m.walls)),
            "pads": {n: [one(c) for c in q] for n, q in m.pads.items()}}


def show(m: Mini, paths: dict) -> None:
    """正反两面并排：焊盘写大写字母，线写小写，过孔写 o，墙写 #。"""
    at = {c: n.lower() for n, p in paths.items() for c in p}
    for p in paths.values():
        for a, b in zip(p, p[1:]):
            if a[0] != b[0]:
                at[a] = at[b] = "o"
    at.update({c: n.lower() for c, n in m.wires.items() if c not in at})
    at.update(m.home)
    at.update({c: "#" for c in m.walls})
    for y in range(m.h):
        print("  " + "    ".join("".join(at.get((s, y, x), "·") for x in range(m.w))
                                 for s in range(m.sides)))


def judge(m: Mini) -> tuple[list[str], int, int]:
    """检查画在图上的线。返回 (哪里不对, 几格线, 几个过孔)。同一个位置两面都是同一个字母，就是一个过孔。"""
    bad = []
    mine = {**m.wires, **m.home}
    for net, (start, goal) in m.pads.items():
        cells = {c for c, n in mine.items() if n == net}
        seen, todo = {start}, [start]
        while todo:
            for q, _ in m.around(todo.pop()):
                if q in cells and q not in seen:
                    seen.add(q)
                    todo.append(q)
        if goal not in seen:
            bad.append(f"{net} 没有接通：从第一块焊盘出发，走到 {len(seen)} 格就断了")
        elif cells - seen:
            bad.append(f"{net} 有 {len(cells - seen)} 格线和谁也不连着")
    for c, n in m.wires.items():
        if n not in m.pads:
            bad.append(f"第 {c[1] + 1} 行第 {c[2] + 1} 列写着 {n.lower()}，没有这个网络")
    holes = sum((1, y, x) in m.wires and mine.get((0, y, x)) == m.wires[1, y, x] for _, y, x in
                {(0, c[1], c[2]) for c in m.wires if c[0] == 1})
    return bad, len(m.wires) + len(m.pads) - holes, holes


def turns() -> int:
    """每个网络可以从左边那块焊盘出发，也可以从右边：n 个网络就有 2 的 n 次方种，每种谈一次。"""
    print("  小板                        怎么出发    记账，60 轮以内谈拢    不记账")
    for k, m in enumerate(boards(), 1):
        base, got = m.pads, {0.5: 0, 0.0: 0}
        for bits in range(2 ** len(base)):
            m.pads = {n: q[::-1] if bits >> i & 1 else q for i, (n, q) in enumerate(base.items())}
            for learn in got:
                got[learn] += not m.negotiate(learn)[1][-1]["fight"]
        print(f"  {k} {wide(m.name, 26)}{2 ** len(base):4d} 种{got[0.5]:14d} 种{got[0.0]:18d} 种")
    return 0


def free() -> int:
    """不记账，罚款也不封顶：总有一轮会罚得谁也不敢踩吧？同一道题，用浮点数和用分数各算一遍。"""
    print("  不记账，罚款不封顶，最多 200 轮   用浮点数算                       用分数算")
    for k, m in enumerate(boards(), 1):
        say = []
        for first, grow in ((0.6, 1.4), (Fraction(3, 5), Fraction(7, 5))):
            _, log = m.negotiate(0, 200, first, grow, float("inf"))
            still = max((i + 1 for i in range(1, len(log)) if log[i]["paths"] != log[i - 1]["paths"]), default=1)
            say.append(f"没谈拢，第 {still} 轮以后没有动过" if log[-1]["fight"] else f"第 {len(log)} 轮谈拢")
        print(f"  {k} {wide(m.name, 32)}{wide(say[0], 33)}{say[1]}")
    fine, n = 0.6, 2
    while fine + 1 != fine:
        fine, n = fine * 1.4, n + 1
    print(f"  从第 {n} 轮起，浮点数的罚款是 {fine:.1e}，再加 1 还是它自己：多走一步等于不要钱")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--show", type=int)
    ap.add_argument("--order")
    ap.add_argument("--mine")
    ap.add_argument("--no-history", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--web", action="store_true")
    ap.add_argument("--turns", action="store_true", help="每个网络从左边出发还是从右边出发，全部试一遍")
    ap.add_argument("--free", action="store_true")
    a = ap.parse_args()
    learn = 0.0 if a.no_history else 0.5
    if a.free:
        return free()
    if a.web:
        print(json.dumps([web(m) for m in boards()], ensure_ascii=False))
        return 0
    if a.turns:
        return turns()
    if a.mine:
        m = read(Path(a.mine))[0]
        bad, cells, holes = judge(m)
        print("\n".join(f"  {t}" for t in bad) or f"  全部接通，没有交叉：{cells} 格线，{holes} 个过孔")
        return 1 if bad else 0
    if a.show:
        m = boards()[a.show - 1]
        paths = m.one_by_one(a.order.upper()) if a.order else m.negotiate(learn)[0]
        show(m, paths)
        lost = [n for n in m.pads if n not in paths]
        total = [steps(p) for p in paths.values()]
        print(f"  {sum(k for k, _ in total)} 格线，{sum(v for _, v in total)} 个过孔"
              + (f"；没有布通：{' '.join(lost)}" if lost else ""))
        return 0
    rows = []
    for m in boards():
        good = [len(m.one_by_one(order)) == len(m.pads) for order in permutations(m.pads)]
        paths, log = m.negotiate(learn)
        q = [steps(p) for p in paths.values()]
        rows.append({"name": m.name, "nets": len(m.pads), "orders": len(good), "good": sum(good),
                     "rounds": len(log), "done": not log[-1]["fight"],
                     "cells": sum(k for k, _ in q), "vias": sum(v for _, v in q)})
    if a.json:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    print("  小板                      一根一根布，全部布通的次序    谈判")
    for k, q in enumerate(rows, 1):
        how = (f"第 {q['rounds']} 轮谈拢，{q['cells']} 格线，{q['vias']} 个过孔" if q["done"]
               else f"{q['rounds']} 轮也没有谈拢")
        print(f"  {k} {wide(q['name'], 26)}{q['orders']:4d} 种里有 {q['good']:3d} 种        {how}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
