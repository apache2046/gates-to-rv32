#!/usr/bin/env python3
"""同样大的一块地面，能摆下多宽的栅极？电流和栅宽成正比，所以这就是在问：一平方微米能给多少力气。

    make width        平面管、鳍、片、上下叠起来的管子，各在一个反相器的高度里数一数

栅宽按被栅极贴住的硅的周长算：
    平面管  就是画出来的宽
    鳍      左右两面加顶面：2 × 高 + 厚
    片      四面都算：2 ×（宽 + 厚），有几层乘几
"""
from __future__ import annotations

import json
import sys

from nodes import load
from tab import table


def fin(high: float, wide: float, count: int = 1) -> float:
    return count * (2 * high + wide)


def sheet(wide: float, high: float, count: int = 1) -> float:
    return count * 2 * (wide + high)


def inverters() -> list[tuple[str, str, float, float, float]]:
    """(名字, 一只管子的样子, 一只管子的栅宽, N 和 P 一共的栅宽, 单元高)，单位 nm。"""
    out = [("SKY130", "N 宽 650，P 宽 1000", 650, 650 + 1000, 2720),
           ("Intel 10 nm", "2 片鳍，高 46 厚 7", fin(46, 7, 2), 2 * fin(46, 7, 2), 272),
           ("ASAP7（预测）", "3 片鳍，高 32 厚 6.5", fin(32, 6.5, 3), 2 * fin(32, 6.5, 3), 270)]
    for r in load("irds"):
        n = int(r["count"])
        if r["device"] == "鳍":
            w, look = fin(r["high"], r["wide"], n), f"{n} 片鳍，高 {r['high']:g} 厚 {r['wide']:g}"
        else:
            w, look = sheet(r["wide"], r["high"], n), f"{n} 层片，宽 {r['wide']:g} 厚 {r['high']:g}" + ("，N 和 P 上下叠" if r["device"] == "叠" else "")
        if abs(w - r["device_wide"]) > 0.5:
            sys.exit(f"{r['label']}：按周长算出 {w:g} nm，路线图写的是 {r['device_wide']:g} nm，对不上")
        out.append((f"路线图 {r['year']:g}（{r['label']}）", look, w, 2 * w, r["cell_high"]))
    return out


def main() -> int:
    if sys.argv[1:] == ["json"]:                                         # 给网页上的图和部件用
        print(json.dumps({"width": inverters(), "nodes": load(), "irds": load("irds")}))
        return 0
    rows = [[name, look, f"{one:g}", f"{both:g}", f"{high:g}", f"{both / high:.2f}"] for name, look, one, both, high in inverters()]
    print("一个反相器：N 管和 P 管各一只，长度单位 nm")
    print(table(["工艺", "一只管子", "它的栅宽", "N 加 P", "单元高", "栅宽 / 单元高"], rows, left=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
