#!/usr/bin/env python3
"""电源从哪里进，核心里最远的地方就掉多少电压？把整层电源金属当成一张均匀的薄片来算。

    python3 drop.py                      我们的键合线、四条边、整面焊点，各掉多少
    python3 drop.py amps=0.002           换一个电流（我们的 hello 芯片核心只用 2 mA）
    python3 drop.py --map                每一格掉多少，给页面上的图用（JSON）

薄片划成 N × N 个格子，相邻两格之间是一个等于方块电阻的电阻，每格吸走同样大的电流。
解这张电阻网，用的是共轭梯度法：每一步都算“现在的电压让每个格子还差多少电流”，再往差得最多的方向修。
真的电源网是一根根条子，不是薄片，见“电源网络”一章；这里只比较供电的方式。
"""
from __future__ import annotations

import json
import math
import sys

from common import inputs, rows, table

GRID = 40                                                            # 表和页面上的图用同一张格子，数才对得上


def solve(n: int, load: float, g: float, feed: dict) -> list[list[float]]:
    """n × n 个格子，每格吸 load 安培，邻格之间电导 g；feed[(i, j)] = 这一格接到理想电源的电导。返回每格掉的电压。"""
    size, idx = n * n, lambda i, j: j * n + i
    near = [[] for _ in range(size)]
    for j in range(n):
        for i in range(n):
            near[idx(i, j)] = [idx(a, b) for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if 0 <= a < n and 0 <= b < n]
    tie = [0.0] * size
    for (i, j), v in feed.items():
        tie[idx(i, j)] += v
    diag = [g * len(near[k]) + tie[k] for k in range(size)]

    def flow(v):                                                    # 电压 v 之下，每格流走多少电流
        return [diag[k] * v[k] - g * sum(v[m] for m in near[k]) for k in range(size)]

    v, r = [0.0] * size, [load] * size
    z = [a / d for a, d in zip(r, diag)]
    p, rz = z[:], sum(a * b for a, b in zip(r, z))
    stop = 1e-9 * load * n
    for _ in range(20 * n):
        q = flow(p)
        a = rz / sum(x * y for x, y in zip(p, q))
        v = [x + a * y for x, y in zip(v, p)]
        r = [x - a * y for x, y in zip(r, q)]
        if math.sqrt(sum(x * x for x in r)) < stop:
            break
        z = [x / d for x, d in zip(r, diag)]
        new = sum(x * y for x, y in zip(r, z))
        p, rz = [x + new / rz * y for x, y in zip(z, p)], new
    return [v[j * n:(j + 1) * n] for j in range(n)]


def spot(n: int, side: float, x: float, y: float, d: float, total: float) -> dict:
    """直径 d（毫米）的一个接触点盖住哪些格子，电导 total 平分给它们；太小就只占一格。"""
    a = side / n
    cells = [(i, j) for j in range(n) for i in range(n) if math.hypot((i + .5) * a - x, (j + .5) * a - y) <= d / 2 + 1e-9]
    cells = cells or [(min(n - 1, max(0, int(x / a))), min(n - 1, max(0, int(y / a))))]
    return {c: total / len(cells) for c in cells}


def merge(parts: list[dict]) -> dict:
    out: dict = {}
    for p in parts:
        for c, v in p.items():
            out[c] = out.get(c, 0.0) + v
    return out


def feeds() -> list[tuple[int, float, float]]:
    """核心的电从哪几只脚进来：[(脚号, 横, 竖)]。位置按核心边长的比例，0 是左边和下边，1 是右边和上边。只取 data/die.csv 里标着 vdd 的焊盘。"""
    pads = rows("die")
    core = next(r for r in pads if r["kind"] == "core")
    at = lambda v, start: min(1.0, max(0.0, (v - start) / core["open"]))                              # noqa: E731
    return [(r["pin"], at(r["x"], core["x"]), at(r["y"], core["y"])) for r in pads if r["kind"] == "vdd"]


def wires(p: dict, n: int) -> list[list[float]]:
    """我们的芯片：每只供电的脚一根键合线。"""
    s = p["side"]
    feed = merge([spot(n, s, x * s, y * s, .08, 1 / p["rwire"]) for _, x, y in feeds()])
    return solve(n, p["amps"] / n / n, p["fill"] / p["sheet"], feed)


def edges(p: dict, n: int, amps: float) -> list[list[float]]:
    """四条边整圈都接在理想电源上，外面一圈格子到边只有半格。和边长无关：薄片的电阻只看有几个方块。"""
    g = p["fill"] / p["sheet"]
    feed = merge([{c: 2 * g} for k in range(n) for c in ((k, 0), (k, n - 1), (0, k), (n - 1, k))])
    return solve(n, amps / n / n, g, feed)


def area(p: dict, side: float, amps: float, pitch: float, n: int = 24) -> tuple[int, float]:
    """整面焊点，中心距 pitch（毫米），一半接这一路电源。隔着对称线没有电流，所以只算一个焊点管的那一块。返回（电源焊点数，最多掉多少伏）。"""
    count = max(1, int(side / pitch) ** 2 // 2)
    cell = side / math.sqrt(count)
    v = solve(n, amps / count / n / n, p["fill"] / p["sheet"], spot(n, cell, cell / 2, cell / 2, p["contact"] / 1000, 1 / p["rbump"]))
    return count, max(map(max, v))


def main(argv: list[str]) -> int:
    p = inputs("drop", [a for a in argv if not a.startswith("--")], quiet="--map" in argv)
    if "--map" in argv:
        n = GRID
        print(json.dumps({"feeds": [[x, y] for _, x, y in feeds()], "wires": [[1000 * v for v in r] for r in wires(p, n)], "edges": [[1000 * v for v in r] for r in edges(p, n, p["amps"])]}))
        return 0
    rho = p["sheet"] / p["fill"]
    print(f"薄片：{p['sheet']:g} Ω/□ 的金属，{100 * p['fill']:.0f}% 分给这一路电源，等效 {rho:.4g} Ω/□")
    small, large = p["amps"], p["big"]
    mv = lambda v: f"{v:.2f} V" if v >= .1 else f"{1000 * v:.2g} mV"                                 # noqa: E731
    w = max(map(max, wires(p, GRID)))
    e = max(map(max, edges(p, 41, 1.0)))
    pins = [str(k) for k, _, _ in feeds()]
    out = [[f"键合线，{'、'.join(pins)} 号脚", len(pins), mv(w), "-"], ["四条边整圈供电", "整圈", mv(e * small), mv(e * large)]]
    for name, pitch in (("焊球，间距 130 µm", .13), ("铜柱，间距 80 µm", .08)):
        a, b = area(p, p["side"], small, pitch), area(p, p["bigside"], large, pitch)
        out.append([name, f"{a[0]} / {b[0]:,}", mv(a[1]), mv(b[1])])
    table(["供电的方式", "电源接点", f"小芯片，{p['side']:g} mm 见方，{small:g} A", f"大芯片，{p['bigside']:g} mm 见方，{large:g} A"], out, "l")
    print(f"四条边供电：最多掉 {e / rho:.4f} × 方块电阻 × 总电流，和边长无关")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
