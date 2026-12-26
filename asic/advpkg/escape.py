#!/usr/bin/env python3
"""焊点排得再密，里面几排的线也得从外面几排的缝里穿出去。两个焊盘之间穿得过几根？带出全部信号要几层布线？

    python3 escape.py                    三种布线，四种间距
    python3 escape.py rows=20            要带出去的信号多几排
    python3 escape.py --json             给页面上的图用

最外面一排直接往外走，不占缝；第二排起，每一排用掉缝里的一根线。所以一层布线能带出“穿得过的根数 + 1”排。
"""
from __future__ import annotations

import json
import math
import sys

from common import inputs, table

KIND = (("org", "有机基板"), ("rdl", "塑料加铜的布线层"), ("si", "硅"))
PITCH = (130, 80, 40, 20)


def through(p: dict, pitch: float, line: float) -> int:
    """两个相邻焊盘之间穿得过几根线。线宽 line，线和线之间、线和焊盘之间都空 line。"""
    gap = pitch * (1 - p["pad"])
    return max(0, math.floor((gap - line) / (2 * line) + 1e-9))


def layers(p: dict, pitch: float, line: float) -> int:
    """把最靠边的 rows 排信号全带出去要几层。"""
    return math.ceil(p["rows"] / (through(p, pitch, line) + 1))


def main(argv: list[str]) -> int:
    flags = {a for a in argv if a.startswith("--")}
    p = inputs("escape", [a for a in argv if a not in flags])
    if "--json" in flags:
        print(json.dumps({"pad": p["pad"], "line": {k: p[k] for k, _ in KIND}, "through": {k: {str(q): through(p, q, p[k]) for q in PITCH} for k, _ in KIND}}))
        return 0
    print(f"从一条边带出 {p['rows']} 排信号；焊盘的直径是间距的 {100 * p['pad']:g}%")
    body = [[q, f"{q * (1 - p['pad']):g}", *(f"{through(p, q, p[k])} 根，{layers(p, q, p[k])} 层" for k, _ in KIND)] for q in PITCH]
    table(["间距 µm", "缝 µm", *(f"{name}，线宽 {p[k]:g} µm" for k, name in KIND)], body)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
