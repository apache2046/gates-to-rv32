#!/usr/bin/env python3
"""铜有多薄，电阻有多大，能走多大的电流：走线和过孔。

    python3 copper.py                          一张表：几种走线和过孔
    python3 copper.py --track 0.2 30           0.2 mm 宽、30 mm 长的走线
    python3 copper.py --via 0.3 18             0.3 mm 的过孔，孔壁镀了 18 µm
    python3 copper.py --net J1-1 U2-16         小板上从一只脚到另一只脚，沿着真的铜箔算（两层，连过孔）
"""
from __future__ import annotations

import argparse
import math
from collections import deque

import gerber
from files import Files

RHO = 1.72e-5            # 铜的电阻率，Ω·mm（20 °C）
THICK = 0.035            # 外层铜的厚度，mm：1 oz
WALL = 0.018             # 过孔孔壁的铜，mm：嘉立创公布的平均值
BOARD = 1.6              # 板厚，mm
MIL2 = 0.0254 ** 2       # 一平方 mil 有多少 mm²


def track(w: float, length: float, t: float = THICK) -> float:
    """走线的电阻，Ω。"""
    return RHO * length / (w * t)


def tube(d: float, wall: float = WALL) -> float:
    """过孔是一根管子：孔壁铜的截面积，mm²。d 是镀完以后的孔径。"""
    return math.pi * (d + wall) * wall


def via(d: float, wall: float = WALL, length: float = BOARD) -> float:
    return RHO * length / tube(d, wall)


def carry(area: float, rise: float = 10.0) -> float:
    """截面积 area（mm²）的铜，走多大的电流会热 rise 度：IPC-2221 的经验公式，外层。偏保守。"""
    return 0.048 * rise ** 0.44 * (area / MIL2) ** 0.725


# ───────────────────────── 沿着真的铜箔算 ─────────────────────────
def network(art: Files, start: str, end: str) -> tuple[dict, tuple, tuple]:
    """把一个网络的铜箔切成小方格，每个方格是一个点，相邻的点之间接一只电阻。从一只脚出发，走得到的都算进来。"""
    layers = [gerber.paint(art.shapes(f), art.blank()) for f in art.copper()]
    res, g = art.res, THICK / RHO                                     # 一个正方形，不管多大，电阻都是 ρ/t
    pin = {p.part: p for p in art.points}
    graph: dict = {}

    def link(a, b, siemens):
        graph.setdefault(a, {})[b] = graph.setdefault(b, {})[a] = siemens

    def inside(p, c, r):
        """格子在不在这个焊盘里。焊盘下面的铜当作同一个点：上面焊着引脚。"""
        x, y = (c + 0.5) / res, art.h - (r + 0.5) / res
        return abs(x - p.x) <= p.w / 2 and abs(y - p.y) <= p.h / 2
    holes = [(k, *layers[0].pixel(x, y), d) for k, (x, y, d) in enumerate(art.holes)]

    def name(k, c, r):
        for n, hc, hr, d in holes:
            if math.hypot(c - hc, r - hr) <= d / 2 * res + 1:
                return ("孔", n, k)
        for p in (pin[start], pin[end]):
            if ("T" in p.side and k == 0 or "B" in p.side and k == len(layers) - 1) and inside(p, c, r):
                return ("脚", p.part)
        return (k, c, r)
    first = (0 if "T" in pin[start].side else len(layers) - 1, *layers[0].pixel(pin[start].x, pin[start].y))
    seen, queue = {first}, deque([first])
    while queue:
        k, c, r = queue.popleft()
        me = name(k, c, r)
        near = [(k, c + 1, r), (k, c - 1, r), (k, c, r + 1), (k, c, r - 1)]
        if me[0] == "孔":                                              # 从孔壁走到别的层
            _, hc, hr, d = holes[me[1]]
            near += [(q, hc, hr) for q in range(len(layers))]
        for q in near:
            if not layers[q[0]].rows[q[2]] >> (layers[0].W - 1 - q[1]) & 1:
                continue
            you = name(*q)
            if you != me:
                both = me[0] == "孔" and you[0] == "孔" and me[1] == you[1]
                link(me, you, 1 / via(holes[me[1]][3], length=art.thick) if both else g if you[0] not in ("孔", "脚") and me[0] not in ("孔", "脚") else 2 * g)
            if q not in seen:
                seen.add(q)
                queue.append(q)
        if len(seen) > 40000:
            raise SystemExit("这个网络连着一大片铺铜，格子太多。换一个没有铺铜的网络")
    return graph, name(*first), ("脚", end) if not pin[end].hole else name(0, *layers[0].pixel(pin[end].x, pin[end].y))


def between(graph: dict, a: tuple, b: tuple) -> float:
    """一次拿掉一个点，把它的邻居两两连起来（星网变换），别的地方的电压不变。最后只剩 a 和 b。"""
    for n in list(graph):
        if n in (a, b):
            continue
        near = graph.pop(n)
        total = sum(near.values())
        for i in near:
            del graph[i][n]
        items = list(near.items())
        for k, (i, gi) in enumerate(items):
            for j, gj in items[k + 1:]:
                graph[i][j] = graph[j][i] = graph[i].get(j, 0.0) + gi * gj / total
    if b not in graph.get(a, {}):
        raise SystemExit("这两只脚不在同一个网络上")
    return 1 / graph[a][b]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--track", nargs=2, type=float, metavar=("宽", "长"))
    ap.add_argument("--via", nargs=2, type=float, metavar=("孔径", "孔壁µm"))
    ap.add_argument("--net", nargs=2, metavar=("脚", "脚"))
    ap.add_argument("--res", type=int, default=20)
    a = ap.parse_args()
    if a.track:
        w, n = a.track
        print(f"{w:g} mm 宽、{n:g} mm 长：{n / w:.0f} 个方块，{track(w, n) * 1000:.1f} mΩ，热 10 °C 时能走 {carry(w * THICK):.2f} A")
    elif a.via:
        d, um = a.via
        area = tube(d, um / 1000)
        print(f"孔径 {d:g} mm、孔壁 {um:g} µm：铜的截面 {area:.4f} mm²，相当于 {area / THICK:.2f} mm 宽的走线；{via(d, um / 1000) * 1000:.2f} mΩ，热 10 °C 时能走 {carry(area):.2f} A")
    elif a.net:
        graph, x, y = network(Files(res=a.res), *a.net)
        n = len(graph)
        print(f"{a.net[0]} 到 {a.net[1]}：{n:,} 个小方格，电阻 {between(graph, x, y) * 1000:.2f} mΩ")
    else:
        print(f"铜厚 {THICK * 1000:g} µm，一个方块 {RHO / THICK * 1000:.2f} mΩ；过孔的孔壁 {WALL * 1000:g} µm，板厚 {BOARD:g} mm")
        print("　　　　　　　 铜的截面　　　电阻　　　　　热 10 °C 时的电流")
        for w in (0.15, 0.2, 0.4, 1.0):
            print(f"走线宽 {w:<4g} mm  {w * THICK:.4f} mm²　 每厘米 {track(w, 10) * 1000:5.2f} mΩ　{carry(w * THICK):.2f} A")
        for d in (0.2, 0.3, 0.35, 1.0):
            print(f"过孔 {d:<4g} mm    {tube(d):.4f} mm²　 穿过板 {via(d) * 1000:5.2f} mΩ　{carry(tube(d)):.2f} A")


if __name__ == "__main__":
    main()
