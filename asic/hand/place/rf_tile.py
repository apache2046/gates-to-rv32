#!/usr/bin/env python3
"""先在一小块上试：从摆好的寄存器堆里剪一扇窗，单独布线，几分钟就知道这种排法布不布得通、挤在哪里。

    python3 rf_tile.py 名字 [--cell qnr] [--flip 101] [--spare 0] [--iters 12] [--window array|edge|mid|low]

窗：array  八个字 × 八位的存储阵列          edge  左边的译码器加旁边四位，从上到下整条
    mid    正中间十二行、最左边八位：读口的最后一级在这里      low  最下面八行：数据线的驱动
被剪断的线接到窗的边上，朝它在外面的那些脚的方向。
打印布线器每一轮以后还剩多少处冲突。头三轮（第 0 – 2 轮）布线器对冲突很宽容，数字不说明什么；第 3 轮起要一轮比一轮少。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import floor  # noqa: E402
import pnr  # noqa: E402
import rf  # noqa: E402
import rf_place as R  # noqa: E402
from pnr import ROW, SITE, widths  # noqa: E402

TURN = {(0, 0): "R0", (0, 1): "MY", (1, 0): "MX", (1, 1): "R180"}


def window(a: R.Array, r0: int, r1: int, x0: int, x1: int) -> tuple[dict, dict]:
    """剪出第 r0 – r1 行、第 x0 – x1 格。返回（网表，pnr 的 case）。r0 要是偶数，行的上下才不会颠倒。"""
    assert r0 % 2 == 0
    m = a.m
    inside = lambda at: r0 <= at[0] < r1 and x0 <= at[1] < x1
    keep = [i for i, at in a.at.items() if inside(at) and at[1] + a.width(i) <= x1]
    cells = {i: {"type": m["cells"][i]["type"], "connections": dict(m["cells"][i]["connections"])} for i in keep}
    out = {c["connections"][q["name"]][0] for c in cells.values() for q in rf.C.INFO[c["type"]]["pins"] if q["direction"] == "output"}
    here, there = {}, {}
    for i, c in m["cells"].items():
        for q, (b,) in c["connections"].items():
            (here if i in cells else there).setdefault(b, []).append(a.pin(i, q))
    outer = {}
    for n, (x, y, _) in pnr.pin_xy(a.side, a.sites * SITE, a.rows * ROW).items():
        k, _, i = n.partition("[")
        outer[m["ports"][k]["bits"][int(i[:-1]) if i else 0]] = (x - pnr.EX, y - pnr.EDGE)
    ports, wish = {}, {s: {} for s in ("left", "right", "bottom", "top")}
    X0, X1, Y0, Y1 = x0 * SITE, x1 * SITE, r0 * ROW, r1 * ROW
    for k, b in enumerate(sorted(b for b in here if isinstance(b, int))):
        away = there.get(b, []) + ([outer[b]] if b in outer else [])
        if not away and b in out:
            continue
        ax, ay = (sum(v) / len(v) for v in zip(*(away or here[b])))
        mx, my = (sum(v) / len(v) for v in zip(*here[b]))
        ways = {"left": X0 - ax, "right": ax - X1, "bottom": Y0 - ay, "top": ay - Y1}
        side = max(ways, key=ways.get)
        name = f"t{k}"
        ports[name] = {"direction": "output" if b in out else "input", "bits": [b]}
        wish[side][name] = 4 * (my - Y0) / ROW if side in ("left", "right") else (mx - X0) / SITE
    n = {"attributes": {"top": "1"}, "top": "tile", "ports": ports, "cells": cells, "netnames": {k: {"bits": p["bits"], "hide_name": 0} for k, p in ports.items()}}
    place = {i: (a.at[i][1] - x0, a.at[i][0] - r0, TURN[(a.at[i][0] % 2, a.at[i][2])]) for i in keep}
    pins = {s: floor.slots(4 * (r1 - r0) if s in ("left", "right") else x1 - x0, w) for s, w in wish.items() if w}
    return n, {"net": n, "rows": r1 - r0, "sites": x1 - x0, "place": place, "taps": [(r - r0, s - x0) for r, s in a.taps if r0 <= r < r1 and x0 <= s < x1], "pins": pins, "period": 4000, "sdc": R.LOOPS}


def rounds(name: str) -> list[int]:
    return [int(x) for x in re.findall(r"Completing 100% with (\d+) violations", (pnr.OUT / name / "run.log").read_text(encoding="utf-8"))]


WHERE = {"array": lambda a, side, seg: (26, 34, side, side + 2 * seg + 1), "mid": lambda a, side, seg: (12, 24, side, side + 2 * seg + 1), "edge": lambda a, side, seg: (0, a.rows, 0, side + seg + 1), "low": lambda a, side, seg: (0, 8, side, side + 2 * seg + 1)}


def try_one(name: str, cell: str = "qnr", flip: str = "101", spare: int = 0, iters: int = 12, where: str = "array", side: int = 31, **more) -> dict:
    m, _ = rf.build("aoi", "oai", "low")
    a, wish = R.word_rows(m, cell, flip, spare, side)
    if where == "array":
        a.at = {**{i: (int(r), max(0, int(s)), f) for i, (r, s, f) in wish.items()}, **a.fixed}         # 窗外的单元只要知道在哪个方向
    else:
        R.finish(a, wish)
    n, case = window(a, *WHERE[where](a, side, (a.sites - side) // 8))
    r = pnr.run({"name": name, **case, "iters": iters, **more})
    pins = sum(len(c["connections"]) for c in n["cells"].values())
    return r | {"rounds": rounds(name), "pins": pins / sum(widths()[c["type"]] for c in n["cells"].values())}


def say(r: dict) -> str:
    if "error" in r:
        return pnr.line(r)
    return f"{r['name'].replace('handplace_tile_', '')}：{r['cells']} 个单元，填充 {100 * r['util']:.0f}%，每格 {r['pins']:.2f} 只脚；每一轮以后的冲突 {' '.join(map(str, r['rounds']))}；剩 {r['drc']} 处；线长 {r['wire']:.0f} µm"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--cell", default="qnr")
    ap.add_argument("--flip", default="101")
    ap.add_argument("--spare", type=int, default=0)
    ap.add_argument("--iters", type=int, default=12)
    ap.add_argument("--side", type=int, default=31)
    ap.add_argument("--window", default="array", choices=sorted(WHERE))
    o = ap.parse_args()
    print(say(try_one("handplace_tile_" + o.name, o.cell, o.flip, o.spare, o.iters, o.window, o.side)))
