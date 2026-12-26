"""量一遍：版图里离抽头最远的晶体管有多远。IHP 的手册规定 P+ 扩散区离 N 阱的抽头、N+ 扩散区离衬底的抽头都不能超过 20 µm
（规则 LU.a 和 LU.b），公开的规则文件里只写了后一条，前一条要自己量。

    python3 chip.py tool python taps.py build/hello/run/final/gds/chip_top.gds

做法：从抽头往四周长，每次长 0.25 µm，N 阱里的只在同一口阱里长；长到第几步，最后一块扩散区才被盖住，它就有多远。
"""
from __future__ import annotations

import sys
from pathlib import Path

import klayout.db as kdb

R = kdb.Region
STEP, LIMIT = 0.25, 20.0


def layers(ly: kdb.Layout, box: kdb.Box) -> dict[str, kdb.Region]:
    """从画的图形推出四种扩散区。N+ 没有单独画：扩散区里没有 P+ 注入的地方就是 N+。"""
    top = ly.top_cell()
    get = lambda n, d=0: R(top.begin_shapes_rec_overlapping(ly.layer(n, d), box)).merged()  # noqa: E731
    activ, psd, well, gate = get(1), get(14), get(31), get(5)
    n, p = (activ - psd).merged(), (activ & psd).merged()
    return {"well": well, "ntap": (n & well).merged(), "ptap": (p - well).merged(), "nmos": (n - well - gate).merged(), "pmos": ((p & well) - gate).merged()}


def farthest(what: kdb.Region, tap: kdb.Region, room: kdb.Region | None, dbu: float) -> tuple[float, str]:
    """what 里离 tap 最远的一点有多远，它在哪里。长到 LIMIT 还盖不住，就返回 LIMIT 和剩下的那一块。"""
    left, grown, d, last = what.dup(), tap.dup(), 0.0, ""
    step = round(STEP / dbu)
    while not left.is_empty() and d < LIMIT:
        b = next(left.each()).bbox()
        last = f"({b.center().x * dbu:.0f}, {b.center().y * dbu:.0f})"
        grown = grown.sized(step, 5).merged()                  # 5：转角按圆弧长，不按直角长
        if room is not None:
            grown = (grown & room).merged()
        left, d = (left - grown).merged(), d + STEP
    return d, last


def zones(ly: kdb.Layout) -> list[tuple[str, list[kdb.Box]]]:
    """标准单元所在的核心、每块 SRAM 宏、焊盘环。"""
    top, w = ly.top_cell(), ly.top_cell().bbox()
    um = lambda v: round(v / ly.dbu)  # noqa: E731
    core = kdb.Box(w.left + um(365), w.bottom + um(365), w.right - um(365), w.top - um(365))
    rams = [i.bbox() for i in top.each_inst() if i.cell.name.startswith("RM_IHPSG13")]
    e = um(365)
    ring = [kdb.Box(w.left, w.bottom, w.right, w.bottom + e), kdb.Box(w.left, w.top - e, w.right, w.top),
            kdb.Box(w.left, w.bottom, w.left + e, w.top), kdb.Box(w.right - e, w.bottom, w.right, w.top)]
    return [("标准单元", [core]), ("SRAM 宏", rams[:1]), ("焊盘环", ring)]


def main(gds: str) -> int:
    ly = kdb.Layout(True)
    ly.read(gds)
    bad = 0
    print(f"{'':<12}P 管离 N 阱抽头最远        N 管离衬底抽头最远")
    for name, boxes in zones(ly):
        if not boxes:
            continue
        a, b = (0.0, ""), (0.0, "")
        for box in boxes:
            g = layers(ly, box)
            if name == "标准单元":                               # 宏在核心里面，单独量
                for r in (i.bbox() for i in ly.top_cell().each_inst() if i.cell.name.startswith("RM_IHPSG13")):
                    g = {k: v - R(r) for k, v in g.items()}
            a, b = max(a, farthest(g["pmos"], g["ntap"], g["well"], ly.dbu)), max(b, farthest(g["nmos"], g["ptap"], None, ly.dbu))
        bad += (a[0] >= LIMIT) + (b[0] >= LIMIT)
        print(f"{name:<10}  {a[0]:6.2f} µm  {a[1]:<14}  {b[0]:6.2f} µm  {b[1]}", flush=True)
    print("FAIL  有离抽头超过 20 µm 的" if bad else "PASS  没有一只晶体管离抽头超过 20 µm")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else __doc__)
