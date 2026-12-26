#!/usr/bin/env python3
"""一根导线每毫米有多少电容？切一刀看截面，解出电场，数一数线上有多少电荷。

截面：中间一根宽 w、厚 t 的线，左右各一根一样的线，隔 s；上下各有一层金属，隔 h。除了中间这根，其余全接地。
中间填的是氧化物，介电常数 4.1（IHP 公开的参数）。

    python3 wirecap.py               同一个形状，三种大小：每毫米的电容一样
"""
from __future__ import annotations

import sys

from common import table

EPS0 = 8.854e-3                                                     # 真空的介电常数，单位 pF/mm


def capacitance(w: float, t: float, s: float, h: float, up: float = 0.0, eps: float = 4.1, cells: int = 20) -> float:
    """每毫米多少 pF。w t s h 用同一个单位就行，起作用的只有比例。up：到上面那层金属的距离，不写就和 h 一样。cells：最小的尺寸切成几格。"""
    a = min(w, t, s, h) / cells
    up = up or h
    nx, ny = round((w / 2 + s + w) / a), round((h + t + up) / a)      # 左右对称，只算右半边：半根线、空隙、整根邻线
    x1, x2 = round(w / 2 / a), round((w / 2 + s) / a)
    y1, y2 = round(h / a), round((h + t) / a)
    v = [[0.0] * (nx + 1) for _ in range(ny + 1)]
    fixed = [[j in (0, ny) or (y1 <= j <= y2 and (i <= x1 or i >= x2)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(y1, y2 + 1):
        for i in range(x1 + 1):
            v[j][i] = 1.0
    om = 2 / (1 + 3.14 / min(nx, ny))                                # 超松弛：每次多修一点，收敛快得多
    for _ in range(4000):
        worst = 0.0
        for j in range(1, ny):
            row, low, high, stay = v[j], v[j - 1], v[j + 1], fixed[j]
            for i in range(nx + 1):
                if stay[i]:
                    continue
                left, right = row[i - 1] if i else row[1], row[i + 1] if i < nx else row[nx - 1]        # 两侧都是对称线
                e = (left + right + low[i] + high[i]) / 4 - row[i]
                row[i] += om * e
                worst = max(worst, abs(e))
        if worst < 1e-6:
            break
    # 电荷：绕着半根线走一圈，数穿出去的电场。空间里每条网格边上的电压差，就是穿过那一格的电场
    q = sum(v[j][x1] - v[j][x1 + 1] for j in range(y1, y2 + 1))
    q += sum((.5 if i == 0 else 1.0) * (v[y1][i] - v[y1 - 1][i] + v[y2][i] - v[y2 + 1][i]) for i in range(x1 + 1))
    return 2 * q * eps * EPS0


def main() -> int:
    out = []
    for name, k in (("中介层上最细的一档", 1), ("放大 5 倍", 5), ("放大 25 倍", 25)):
        w, t = .4 * k, .9 * k
        c, r = capacitance(w, t, w, t), 0.0172 / (w * t) * 1000
        out.append([name, f"{w:g} × {t:g}", f"{c:.3f}", f"{r:.3g}", f"{r * c:.2g}"])
    table(["导线（铜）", "宽 × 厚 µm", "电容 pF/mm", "电阻 Ω/mm", "电阻 × 电容 ps/mm²"], out, "ll")
    return 0


if __name__ == "__main__":
    sys.exit(main())
