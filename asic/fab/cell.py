#!/usr/bin/env python3
"""真实的反相器 inv_1：它的掩膜，和我们从哪里把它剖开。

    python3 -B cell.py            沿着剖面走一遍，每块掩膜在哪几段有图形
    python3 -B cell.py check      和工艺库里的版图逐个多边形比（装了完整的 PDK 才比得了，没装就跳过）

剖面不是一条直线。沿着 PATH 这条折线走：地线 → N 管 → 输出那条连线 → P 管 → 电源线。
这样切，两只晶体管、两根电源线和输出都落在同一张剖面上，像把一张地图沿着一条路裁开再拉直。
"""
from __future__ import annotations

import sys
from pathlib import Path

PATH = [(0.10, 0.0), (0.465, 0.0), (0.465, 0.40), (1.00, 0.40), (1.00, 1.66), (0.465, 1.66), (0.465, 2.72), (0.10, 2.72)]      # 微米


def polygons() -> dict[str, list[list[tuple[float, float]]]]:
    """{掩膜名: [多边形, …]}，读自 data/inv_1.txt。"""
    out: dict[str, list] = {}
    for line in (Path(__file__).resolve().parent / "data/inv_1.txt").read_text(encoding="utf-8").split("\n"):
        t = line.split()
        if t and not t[0].startswith("#"):
            out.setdefault(t[0], []).append([tuple(map(float, p.split(","))) for p in t[2:]])
    return out


def walk(d: float) -> list[tuple[float, float]]:
    """沿折线每隔 d 微米取一个点。"""
    out = []
    for (x0, y0), (x1, y1) in zip(PATH, PATH[1:]):
        n = round((abs(x1 - x0) + abs(y1 - y0)) / d)
        out += [(x0 + (x1 - x0) * (k + 0.5) / n, y0 + (y1 - y0) * (k + 0.5) / n) for k in range(n)]
    return out


def inside(poly, x: float, y: float) -> bool:
    """从这一点往右画一条线，穿过边界奇数次就在里面。"""
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def cut(polys, points, dx: float = 0.0, dy: float = 0.0) -> list[bool]:
    """剖面上的每一点，掩膜上有没有图形。dx、dy：整块掩膜放歪了多少微米。"""
    return [any(inside(p, x - dx, y - dy) for p in polys) for x, y in points]


def show() -> None:
    points = walk(0.005)
    print(f"剖面展开以后长 {len(points) * 0.005:.2f} µm。每块掩膜有图形的地方（从左边算起，nm）：")
    for name, polys in polygons().items():
        flags = cut(polys, points) + [False]
        edges = [5 * i for i in range(len(flags)) if flags[i] != (i > 0 and flags[i - 1])]
        print(f"{name:<6} " + "  ".join(f"{a}-{b}" for a, b in zip(edges[::2], edges[1::2])))


def check() -> int:
    root = Path(__file__).resolve().parents[2]
    files = sorted(root.glob(".tools/librelane/pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/gds/sky130_fd_sc_hd.gds"))
    if not files:
        print("跳过  没有装完整的 PDK，掩膜没有和原件核对（要核对：在课程根目录运行 python3 tools/setup.py --gds）")
        return 0
    sys.path.insert(0, str(root / "tools"))
    from gds_read import flatten, read_gds
    g, drawn = read_gds(files[-1]), {}
    for layer, kind, pts, _ in flatten(g, "sky130_fd_sc_hd__inv_1"):
        drawn.setdefault(f"{layer}/{kind}", []).append(sorted((round(x * g.dbu, 3), round(y * g.dbu, 3)) for x, y in pts))
    ours: dict[str, list] = {}
    for line in (Path(__file__).resolve().parent / "data/inv_1.txt").read_text(encoding="utf-8").split("\n"):
        w = line.split()
        if w and not w[0].startswith("#"):
            ours.setdefault(w[1], []).append(sorted(tuple(map(float, p.split(","))) for p in w[2:]))
    bad = [k for k, v in ours.items() if sorted(v) != sorted(drawn.get(k, []))]
    print(f"FAIL  和工艺库对不上的层：{' '.join(bad)}" if bad else f"PASS  {len(ours)} 块掩膜、{sum(map(len, ours.values()))} 个多边形，和工艺库里的版图一模一样")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(check() if sys.argv[1:] == ["check"] else show())
