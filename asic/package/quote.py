#!/usr/bin/env python3
"""封装十颗芯片要多少钱？照公开的价目表（data/prices.csv，2026 年 12 月）估一遍。

    python3 -B quote.py             自己那颗芯片，10、20、40 颗
    python3 -B quote.py pitch=80    把焊盘挤到 80 µm 的间距，裸片跟着缩小，再估一遍
    python3 -B quote.py others      另外两条路，一颗摊多少钱
"""
from __future__ import annotations

import json
import sys

import bond
import shapes


def price() -> dict[str, float]:
    return {r["key"]: float(r["value"]) for r in shapes.data("prices.csv")}


def quote(n: int, die: tuple[float, float], pitch: float, open_: float) -> dict:
    """n 颗：硅按面积，封装按颗，另有两笔只付一次的。pitch、open_ 是焊盘间距和开口，µm。"""
    p, warn = price(), []
    count = max(n, int(p["least"]))
    small = 0.0 if open_ >= p["open_full"] else p["open_61"] if open_ >= 61 else p["open_51"] if open_ >= 51 else p["open_40"]
    if pitch < p["pitch"]:
        warn.append(f"焊盘间距 {pitch:.0f} µm，价目表只管 {p['pitch']:.0f} µm 以上的：上面这些是估计，真要做得单独询价")
    if n < count:
        warn.append(f"至少封装 {count} 颗，按 {count} 颗收")
    silicon, once, each = p["silicon"] * die[0] * die[1], p["setup"] + small, p["qfn48"] * count
    return dict(n=n, silicon=silicon, once=once, parts=each, total=silicon + once + each, each=(silicon + once + each) / n, pack=(once + each) / n, warn=warn)


def finest(dia: bond.Diagram) -> float:
    """相邻两个焊盘最近隔多远，µm。"""
    return 1000 * min(((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5 for a, b in zip(dia.wires, dia.wires[1:]))


def main(argv: list[str]) -> int:
    what = next((a for a in argv if a != "--json"), "")
    if what == "others":
        p = price()
        print(f"ChipFoundry：{p['cf_total']:,.0f} 美元，{p['cf_parts']:.0f} 颗封装好的，一颗 {p['cf_total'] / p['cf_parts']:.0f} 美元，硅和封装都在里面")
        print(f"wafer.space：{p['ws_die']:,.0f} + {p['ws_cob']:,.0f} 美元，{p['ws_parts']:,.0f} 片打在小电路板上，一片 {(p['ws_die'] + p['ws_cob']) / p['ws_parts']:.2f} 美元")
        return 0
    dia = bond.plan(bond.squeeze(bond.our_pads()[0], float(what[6:]))) if what.startswith("pitch=") else bond.ours()
    out = [quote(n, dia.die, finest(dia), 1000 * min(w.open for w in dia.wires)) for n in (10, 20, 40)]
    if "--json" in argv:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    print(f"裸片 {dia.die[0]:.2f} × {dia.die[1]:.2f} mm，封在 QFN-48 里（欧元）")
    for q in out:
        print(f"{q['n']:3d} 颗　硅 {q['silicon']:7,.0f}　只付一次的 {q['once']:4,.0f}　封装 {q['parts']:6,.0f}　一共 {q['total']:7,.0f}　摊到一颗 {q['each']:6,.0f}，其中封装 {q['pack']:4,.0f}")
    for w in out[0]["warn"]:
        print("注意：" + w)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
