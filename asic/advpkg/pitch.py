#!/usr/bin/env python3
"""一颗裸片能接出多少根线？只看两件事：连接的间距，和能排在边上还是能排满整个面。

    python3 pitch.py                 我们自己的裸片，2.4 mm 见方
    python3 pitch.py side=10         换一个边长
    python3 pitch.py --json          边长从 1 到 33 mm 各接几根，给页面上的图用
"""
from __future__ import annotations

import json
import sys

from common import inputs, rows, table


def count(way: dict, side: float, corner: float = 640.0) -> int:
    """side 毫米见方的裸片，用这种办法最多接出几根。corner：焊盘环两头让给角的长度，µm。"""
    um = 1000 * side
    if way["shape"] == "edge":
        return 4 * max(0, int((um - corner) / way["pitch"] + 1e-9))
    return int(um / way["pitch"] + 1e-9) ** 2


def big(n: float) -> str:
    """大数写成好读的样子：12 345 → 12,345；1 234 567 → 123.5 万；2.5e9 → 25.0 亿。"""
    return f"{n / 1e8:.1f} 亿" if n >= 1e8 else f"{n / 1e4:.1f} 万" if n >= 1e5 else f"{n:,.0f}"


def main(argv: list[str]) -> int:
    p, ways = inputs("pitch", [a for a in argv if a != "--json"]), rows("ways")
    if "--json" in argv:
        sides = sorted({1, p["side"], 3, 5, 8, 12, 18, 26, 33})
        print(json.dumps({"own": p["side"], "sides": sides, "n": {w["id"]: [count(w, s, p["corner"]) for s in sides] for w in ways}}))
        return 0
    s = p["side"]
    ring = count(ways[0], s, p["corner"])
    print(f"裸片 {s:g} × {s:g} mm")
    out = []
    for w in ways:
        n, twice = count(w, s, p["corner"]), count(w, 2 * s, p["corner"])
        more = n / ring if ring else 0
        out.append([w["name"], f"{w['pitch']:g}", big(1e6 / w["pitch"] ** 2) if w["shape"] == "area" else "只在边上", big(n), f"{more:.1f}" if more < 10 else big(more), f"{twice / n:.1f}" if n else "-"])
    table(["办法", "间距 µm", "每平方毫米", "这颗裸片", "是一圈焊盘的几倍", "边长加倍以后是几倍"], out, "l")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
