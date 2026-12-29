#!/usr/bin/env python3
"""触发器 dfxtp_1 的建立时间，自己量一张 3 × 3 的表：时钟的边沿有多缓、数据的边沿有多缓，各取三档。

    python3 ffsetup.py             给出上次量好的表，和工厂的并排（make setup）
    python3 ffsetup.py --measure   重新量一遍（make setup-measure，一两分钟），写进 data/setup.json

量法和“晶体管级仿真”一章相同，用的也是那里的提取网表：让 D 一点点靠近时钟沿，时钟到 Q 的延迟比平时长出 10% 的那一点就是建立时间。
"""
from __future__ import annotations

import json
import math
import re
import sys

from lib import HERE, load

OUT = HERE / "data/setup.json"
SLEWS = [0.01, 0.5, 1.5]            # 和 .lib 里约束表的坐标一样（ns，20% 到 80%）


def scan(ck: float, dk: float, rise: bool, offsets: list[float]) -> list[float]:
    """每个提前量（ps，都从 50% 量起）下时钟到 Q 的延迟；没有存进去就是 nan。"""
    import sim  # noqa: F401              先 import 它：由它把 ngspice 的工作目录换成这里
    from spicelib import LIB, deck, run
    rc, rd = ck / 0.6, dk / 0.6
    first, edge = 0.5 + rc, 3.0 + 2 * rc + 2 * rd        # 第一个上升沿存旧值，第二个才是要看的
    old, new = (0, 1.8) if rise else (1.8, 0)
    mid = (first + edge) / 2
    clock = " ".join(f"{t:.6f}n {v}" for t, v in ((0, 0), (first - rc / 2, 0), (first + rc / 2, 1.8), (mid - rc / 2, 1.8), (mid + rc / 2, 0), (edge - rc / 2, 0), (edge + rc / 2, 1.8)))
    ctl = ["option reltol=1e-4"]
    for ts in offsets:
        t0 = edge - ts / 1000 - rd / 2
        ctl += [f"alter @vd[pulse] = [ {old} {new} {t0:.9f}n {rd}n {rd}n 100n 200n ]", f"tran 2p {edge + 2.5 + rc}n 0 10p", "let d = -1",
                f"meas tran d trig v(clk) val=0.9 rise=2 targ v(q) val=0.9 {'rise' if rise else 'fall'}=last td={mid + rc}n", f"meas tran e find v(q) at={edge + 2.4 + rc}n", 'echo "ROW $&d $&e"', "destroy all"]
    net = deck(f"vclk clk 0 pwl({clock})", f"vd d 0 pulse({old} {new} 50n {rd}n {rd}n 100n 200n)", f"x1 0 vdd clk d vdd q 0 {LIB}dfxtp_1", "cq q 0 0.5f", control=ctl, title="建立时间")
    return [d * 1e12 if (e > 0.9) == rise and d > 0 else math.nan for d, e in run(net, f"setup_{'r' if rise else 'f'}", may_miss=True).rows("ROW")]


def point(ck: float, dk: float, rise: bool) -> float:
    far = 1000 * (ck + dk) + 800
    top = 1.1 * scan(ck, dk, rise, [far])[0]
    lo, hi = -1200 * dk - 300, far
    while hi - lo > 1:
        xs = [lo + (hi - lo) * k / 7 for k in range(1, 7)]
        ok = [d <= top for d in scan(ck, dk, rise, xs)]
        k = next((i for i in range(6) if all(ok[i:])), 6)
        lo, hi = (xs[k - 1] if k else lo), (xs[k] if k < 6 else hi)
    return hi


def library() -> dict:
    arc = next(a for a in load()["dfxtp_1"]["arcs"] if a["to"] == "D" and a["type"].startswith("setup"))
    return {e: arc[f"{e}_constraint"] for e in ("rise", "fall")}


def main(argv: list[str]) -> int:
    if "--measure" in argv:
        t = library()["rise"]
        if t["x"] != SLEWS or t["y"] != SLEWS:
            sys.exit(f"约束表的坐标变了：{t['x']} {t['y']}")
        r = {e: [[round(point(ck, dk, e == "rise"), 1) for dk in SLEWS] for ck in SLEWS] for e in ("rise", "fall")}
        OUT.write_text(json.dumps(r) + "\n", encoding="utf-8")
        print(f"写好了 {OUT.relative_to(HERE)}")
    if not OUT.exists():
        sys.exit("还没有量过：python3 ffsetup.py --measure")
    mine, ref = json.loads(OUT.read_text(encoding="utf-8")), library()
    if "--json" in argv:
        print(json.dumps({"mine": mine, "lib": {e: [[1000 * x for x in r] for r in ref[e]["v"]] for e in ref}, "slews": SLEWS}))
        return 0
    print("dfxtp_1 的建立时间（ps）：自己量的 / 工厂的")
    for e, zh in (("rise", "D 从 0 变 1"), ("fall", "D 从 1 变 0")):
        print(f"\n  {zh}          D 的边沿 →" + "".join(f"{1000 * s:>10.0f} ps     " for s in SLEWS))
        for i, s in enumerate(SLEWS):
            print(f"    时钟的边沿 {1000 * s:>6.0f} ps        " + "".join(f"{mine[e][i][j]:>8.0f} / {1000 * ref[e]['v'][i][j]:<6.0f}" for j in range(3)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
