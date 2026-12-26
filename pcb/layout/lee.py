#!/usr/bin/env python3
"""Lee 的水波：在格子地图上找一条最短的路。

    wave.py                    走一遍 data/map.txt，把每一格是第几圈印出来
    wave.py --astar            同一张地图，先看离终点近的（A*），数一数少看了几格
    wave.py --board count4     换成真的板：每个网络单独布一次，两种办法各看几格
"""
from __future__ import annotations

import argparse
import heapq
import json
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent


# ---- 地图：free[面][y][x] 是 True 就能走；一格写成 (面, y, x) --------------------------------
def around(cell):
    """一步能到的邻居：上、下、左、右，还有正下方的另一面（打一个过孔）。"""
    s, y, x = cell
    return (s, y - 1, x), (s, y + 1, x), (s, y, x - 1), (s, y, x + 1), (s + 1, y, x), (s - 1, y, x)


def can(free, cell) -> bool:
    s, y, x = cell
    return 0 <= s < len(free) and 0 <= y < len(free[0]) and 0 <= x < len(free[0][0]) and free[s][y][x]


# ---- 水波 ------------------------------------------------------------------------------------
def wave(free, start, goal) -> dict:
    """从 start 一圈一圈往外走，直到碰到 goal。返回 {格子: 第几圈}。"""
    ring, edge = {start: 0}, deque([start])            # edge：到过了，还没有往外看的格子，排着队
    while edge and goal not in ring:
        cell = edge.popleft()
        for q in around(cell):
            if q not in ring and can(free, q):
                ring[q] = ring[cell] + 1
                edge.append(q)
    return ring


def back(ring: dict, goal) -> list:
    """从终点往回走，每一步都去圈数正好小 1 的邻居，一直走到第 0 圈。"""
    path = [goal]
    while ring[path[-1]]:
        path.append(next(q for q in around(path[-1]) if ring.get(q) == ring[path[-1]] - 1))
    return path[::-1]


# ---- A* --------------------------------------------------------------------------------------
def astar(free, start, goal) -> tuple[dict, list]:
    """同样的格子，换一个次序看：已经走的步数，加上到终点至少还要几步，小的先看。
    返回 (看过的格子, 路)；没有路就是 (…, [])。"""
    def ahead(c):
        return abs(c[1] - goal[1]) + abs(c[2] - goal[2]) + (c[0] != goal[0])

    steps, came, seen = {start: 0}, {}, {}
    heap = [(ahead(start), 0, start)]
    while heap:
        _, back_first, cell = heapq.heappop(heap)
        if cell in seen:
            continue
        seen[cell] = steps[cell]
        if cell == goal:
            path = [goal]
            while path[-1] in came:
                path.append(came[path[-1]])
            return seen, path[::-1]
        for q in around(cell):
            if can(free, q) and steps[cell] + 1 < steps.get(q, 1 << 30):
                steps[q], came[q] = steps[cell] + 1, cell
                heapq.heappush(heap, (steps[q] + ahead(q), -steps[q], q))      # 一样远，先看走得深的
    return seen, []


# ---- 文字地图 --------------------------------------------------------------------------------
def read(f: Path):
    """# 是墙，S 起点，T 终点，. 能走。返回 (free, 起点, 终点)。"""
    rows = [t for t in f.read_text(encoding="utf-8").splitlines() if t and not t.startswith("%")]
    spot = {c: (0, y, x) for y, t in enumerate(rows) for x, c in enumerate(t) if c in "ST"}
    return [[[c != "#" for c in t] for t in rows]], spot["S"], spot["T"]


def show(free, ring: dict, path, start, goal) -> None:
    """每一格两个字符：墙是 ██，水波没有到的是 ·，到过的写圈数的后两位，路上的加方括号。"""
    way = set(path)
    for y in range(len(free[0])):
        line = ""
        for x in range(len(free[0][0])):
            c = (0, y, x)
            t = "███" if not free[0][y][x] else "  ·" if c not in ring else f"{ring[c] % 100:3d}"
            if c in way:
                t = " S " if c == start else " T " if c == goal else f"[{ring[c] % 100:<2d}"
            line += t
        print("  " + line)


# ---- 真的板 ----------------------------------------------------------------------------------
def real(name: str, grid: float) -> list[dict]:
    """板上每个只有两三只脚的信号，在只有焊盘、没有线的板上单独布一次。"""
    from parts import Desk, walls
    desk = Desk(name)
    b = desk.b
    w = walls.Walls(desk.board, desk.rules, b.PATTERNS, b.PLANES, b.VIAS, b.WIRES, grid)
    out = []
    for net in desk.board["nets"]:
        pads = [p for p in desk.board["pads"] if p["net"] == net and not p["through"]]
        if net in b.PLANES or w.cls(net) != "Default" or len(pads) < 2:
            continue
        me, own = w.ids[net], w.own[w.kinds.index((w.classes["Default"]["track"],
                                                    w.classes["Default"]["clearance"]))]
        free = [[[own[s * w.N + y * w.W + x] in (walls.FREE, me) for x in range(w.W)]
                 for y in range(w.H)] for s in (0, 1)]
        a, z = max(((p, q) for p in pads for q in pads),
                   key=lambda t: abs(t[0]["at"][0] - t[1]["at"][0]) + abs(t[0]["at"][1] - t[1]["at"][1]))
        start, goal = ((0, round(p["at"][1] / grid), round(p["at"][0] / grid)) for p in (a, z))
        ring = wave(free, start, goal)
        seen, path = astar(free, start, goal)
        if goal not in ring:
            continue
        out.append({"net": net.strip("/"), "steps": ring[goal], "lee": len(ring), "astar": len(seen),
                    "same": len(path) - 1 == ring[goal], "cells": sum(map(sum, free[0])) + sum(map(sum, free[1]))})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--map", default=str(HERE / "data" / "map.txt"))
    ap.add_argument("--astar", action="store_true")
    ap.add_argument("--board")
    ap.add_argument("--grid", type=float, default=0.2)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.board:
        rows = real(a.board, a.grid)
        if a.json:
            print(json.dumps(rows, ensure_ascii=False))
            return 0
        print(f"  {a.board}，格子 {a.grid:g} mm，正反两面一共 {rows[0]['cells']} 格能走")
        print("  网络             最短几步   水波看过   A* 看过")
        for q in sorted(rows, key=lambda q: -q["lee"])[:8]:
            print(f"  {q['net']:<16}{q['steps']:7d}{q['lee']:11d}{q['astar']:10d}")
        lee, star = sum(q["lee"] for q in rows), sum(q["astar"] for q in rows)
        print(f"  {len(rows)} 个网络合计{lee:18d}{star:10d}   A* 少看 {100 - 100 * star / lee:.0f}%")
        good = all(q["same"] for q in rows)
        print(f"{'PASS' if good else 'FAIL'}  两种办法找到的路{'一样长' if good else '不一样长'}")
        return 0 if good else 1
    free, start, goal = read(Path(a.map))
    if a.astar:
        ring, path = astar(free, start, goal)
    else:
        ring = wave(free, start, goal)
        path = back(ring, goal) if goal in ring else []
    show(free, ring, path, start, goal)
    total = sum(map(sum, free[0]))
    print(f"  最短 {len(path) - 1} 步；能走的 {total} 格里看过 {len(ring)} 格" if path
          else f"  走不到：能到的 {len(ring)} 格全看过了")
    return 0


if __name__ == "__main__":
    sys.exit(main())
