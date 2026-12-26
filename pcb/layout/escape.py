#!/usr/bin/env python3
"""从芯片里逃出来：脚和脚只隔 0.5 mm，过孔却有 0.6 mm 宽，孔要排成几行？

    escape.py                          按 core 的规则，四种过孔各算一次
    escape.py --pitch 0.4              换一种脚距；还有 --track 线宽、--gap 间距
    escape.py --real core              数一数真的板上，芯片的每只脚是怎么出去的
"""
from __future__ import annotations

import argparse
import json
import math
import sys

from parts import Desk

VIAS = [(0.6, 0.3), (0.5, 0.25), (0.45, 0.2), (0.35, 0.15)]                 # (直径, 孔径)，毫米


def rows(d: float, pitch: float, track: float, gap: float) -> int:
    """每只脚都要一个过孔，孔排成 n 行，第 1、2、…、n 只脚轮流用。同一行里相邻两个孔隔着 n 个脚距，
    中间要挤过去 n - 1 根线，每根线、每个孔之间都要留间距：d + (n-1)·线宽 + n·间距 ≤ n·脚距。"""
    if pitch <= track + gap:
        return 0                                       # 连线自己都排不下
    return max(1, math.ceil((d - track) / (pitch - track - gap) - 1e-9))


def depth(d: float, n: int, pitch: float, gap: float) -> float:
    """这几行孔一共往外占多深：相邻两行的孔斜着量也要隔够。"""
    return d + (n - 1) * math.sqrt(max(0.0, (d + gap) ** 2 - pitch ** 2))


def real(name: str) -> None:
    desk = Desk(name)
    res = json.loads((desk.b.OUT / "routes.json").read_text(encoding="utf-8"))
    chip = "U1"                                        # 两块板上都是那颗 0.5 mm 脚距的 QFN48
    x0, y0, _ = desk.hand[chip]
    pads = [p for p in desk.board["pads"] if p["ref"] == chip]
    pins = [p for p in pads if min(p["size"]) < 1] if "size" in pads[0] else pads
    kinds = {"正面走到头，不换层": 0, "往外走一段，打孔": 0, "没有接线": 0}
    away = []
    nets = {t["net"] for t in res["tracks"]}
    for p in pins:
        if p["net"] not in nets:
            kinds["没有接线"] += 1
            continue
        d = [math.dist(p["at"], v["at"]) for v in res["vias"] if v["net"] == p["net"]]
        if d and min(d) < 4:
            kinds["往外走一段，打孔"] += 1
            away.append(min(d))
        else:
            kinds["正面走到头，不换层"] += 1
    w = min(min(p["size"]) for p in pins if "size" in p)
    print(f"  {name} 的 {chip}：{len(pins)} 只脚，焊盘宽 {w:g} mm")
    for k, v in kinds.items():
        print(f"  {v:4d} 只　{k}")
    print(f"  过孔离它那只脚的中心 {min(away):.1f} – {max(away):.1f} mm，"
          f"在芯片范围以内的过孔有 {sum(max(abs(v['at'][0] - x0), abs(v['at'][1] - y0)) < 3.0 for v in res['vias'])} 个")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pitch", type=float, default=0.5)
    ap.add_argument("--track", type=float, default=0.15)
    ap.add_argument("--gap", type=float, default=0.13)
    ap.add_argument("--real")
    a = ap.parse_args()
    if a.real:
        real(a.real)
        return 0
    print(f"  脚距 {a.pitch:g}，线宽 {a.track:g}，间距 {a.gap:g} mm")
    print("  过孔    孔     邻居的线过得去吗        排成几行   往外占多深")
    for d, drill in VIAS:
        need = d / 2 + a.gap + a.track / 2             # 孔的中心到邻居那根线的中心
        n = rows(d, a.pitch, a.track, a.gap)
        ok = "过得去" if need <= a.pitch + 1e-9 else "过不去"
        print(f"  {d:<8g}{drill:<7g}要 {need:.3f}：{ok}" + " " * 11
              + (f"{n:2d} 行     {depth(d, n, a.pitch, a.gap):5.2f} mm" if n else "线都排不下"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
