#!/usr/bin/env python3
"""要在两颗裸片之间搬 2 TB/s，每一种接法要占多长的边、多大的面积、花多少瓦？

    python3 budget.py                    2 TB/s（两个方向加起来）
    python3 budget.py tb=8 edge=33       换带宽、换能用的边长

瓦数 = 每秒多少位 × 每位多少焦耳。边长 = 带宽 ÷ 每毫米边长的带宽。每一行的数从哪里来，写在 data/links.csv 开头。
"""
from __future__ import annotations

import sys

from common import inputs, rows, table


def per_mm(link: dict) -> float | None:
    """每毫米边长每秒多少 GB，两个方向加起来。3D 没有边长的说法。"""
    if link["edge"] != "":
        return link["edge"]
    return 2 * link["lanes"] * link["rate"] / 8 / link["width"] if link["lanes"] != "" else None


def need(link: dict, tb: float) -> dict:
    """要 tb TB/s 时占的边长（mm）或者面积（mm²），和功率（W）。"""
    gb, e = 1000 * tb, per_mm(link)
    return {"edge": gb / e if e else None, "area": gb / link["area"] if link["area"] != "" else None, "watt": gb * 8e9 * link["pj"] * 1e-12}


def main(argv: list[str]) -> int:
    p = inputs("budget", argv)
    print(f"要 {p['tb']:g} TB/s，一条边最多能用 {p['edge']:g} mm")
    pick = [r for r in rows("links") if r["kind"] in ("hb", "mem") or r["rate"] in (4, 16, 32, 64)]
    out = []
    for r in pick:
        n = need(r, p["tb"])
        room = f"{n['edge']:.1f} mm 的边" if n["edge"] else f"{n['area']:.2f} mm² 的面"
        fits = "够" if n["edge"] is None or n["edge"] <= p["edge"] else f"要 {n['edge'] / p['edge']:.1f} 条边"
        out.append([r["name"], f"{r['rate']:g}", f"{r['pj']:g}" if r["kind"] != "hb" else f"<{r['pj']:g}", room, fits, f"{n['watt']:.1f}" if r["kind"] != "hb" else f"<{n['watt']:.1f}"])
    table(["接法", "每根线 Gbit/s", "pJ / 位", "占多少地方", "一条边够不够", "瓦"], out, "lrrrll")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
