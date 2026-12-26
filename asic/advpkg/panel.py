#!/usr/bin/env python3
"""同样大的封装，在圆的晶圆上和方的面板上各放得下几个？

    python3 panel.py                     100 × 100 mm 的封装
    python3 panel.py size=30             换一个边长
    python3 panel.py --list              几种边长各算一遍
    python3 panel.py --json              每个封装摆在哪里，给页面上的图用
"""
from __future__ import annotations

import json
import math
import sys

from common import inputs, table

PANELS = [("晶圆，直径 300 mm", 300, 0), ("面板 310 × 310 mm", 310, 310), ("面板 510 × 515 mm", 510, 515), ("面板 620 × 750 mm", 620, 750)]


def on_wafer(w: float, h: float, r: float) -> list[tuple[float, float]]:
    """半径 r 的圆里最多放下几个 w × h：一行一行排，每行居中放满；整体再上下错开试几次，取最好的。返回每个的左下角。"""
    best = []
    for shift in range(20):
        at, y = [], -r + shift / 20 * h
        while y + h <= r:
            half = math.sqrt(max(0.0, r * r - max(abs(y), abs(y + h)) ** 2))
            n = int(2 * half / w + 1e-9)
            at += [(-n * w / 2 + i * w, y) for i in range(n)]
            y += h
        best = max(best, at, key=len)
    return best


def fit(size: float, p: dict, a: float, b: float) -> tuple[int, float]:
    """放得下几个，用掉百分之几的面积。b = 0 表示圆的。"""
    step, m = size + p["gap"], p["edge"]
    if not b:
        n, whole = len(on_wafer(step, step, a / 2 - m + p["gap"] / 2)), math.pi * a * a / 4
    else:
        n, whole = int((a - 2 * m + p["gap"]) / step + 1e-9) * int((b - 2 * m + p["gap"]) / step + 1e-9), a * b
    return n, 100 * n * size * size / whole


def main(argv: list[str]) -> int:
    p = inputs("panel", [a for a in argv if not a.startswith("--")])
    if "--json" in argv:
        s, step = p["size"], p["size"] + p["gap"]
        out = [{"name": PANELS[0][0], "a": 300, "b": 0, "at": [(x + 150, y + 150) for x, y in on_wafer(step, step, 147 + p["gap"] / 2)]}]
        for name, a, b in PANELS[1:]:
            nx, ny = (int((v - 2 * p["edge"] + p["gap"]) / step + 1e-9) for v in (a, b))
            out.append({"name": name, "a": a, "b": b, "at": [((a - nx * step + p["gap"]) / 2 + i * step, (b - ny * step + p["gap"]) / 2 + j * step) for j in range(ny) for i in range(nx)]})
        print(json.dumps({"size": s, "panels": out}))
        return 0
    sizes = [5, 15, 30, 55, 80, 100, 120] if "--list" in argv else [p["size"]]
    out = []
    for s in sizes:
        row = [f"{s:g} × {s:g}"]
        for _, a, b in PANELS:
            n, used = fit(s, p, a, b)
            row.append(f"{n} 个，{used:.0f}%")
        out.append(row)
    table(["封装 mm", *(n for n, _, _ in PANELS)], out, "l")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
