#!/usr/bin/env python3
"""杂质随深度怎样分布。

    python3 -B implant.py                 做完的反相器，两只管子的漏极正中，从硅面往下走
    python3 -B implant.py "改法"           改一处配方再看，写法见 recipe.py 开头
    python3 -B implant.py fine            同上，每 10 nm 一行，书里的图用
    python3 -B implant.py range           三种离子、几种能量，停在多深、散开多宽
"""
from __future__ import annotations

import sys

import faults
import probe
import recipe
from wafer import diffusion_length, ranges


def show_range() -> None:
    print("离子停在多深 ± 散开多宽，nm（在硅里）")
    print("能量 keV      硼 B           磷 P           砷 As")
    for kev in (10, 20, 50, 100, 200):
        print(f"{kev:6d}   " + "   ".join("{:5.0f} ±{:4.0f}".format(*ranges(e, kev)) for e in ("B", "P", "As")))
    print("\n退火时杂质走开多远，nm")
    for c, s in ((700, 10), (1000, 10), (1050, 20), (1000, 1800), (1050, 1800)):
        print(f"{c:6d} °C {s:5d} s  {diffusion_length(c, s):7.1f}")


def show_profile(edit: str, steps) -> None:
    r = recipe.load(faults.BASE, edit)
    w = r.run()
    at = probe.Places(r)
    print("从硅面往下，净的杂质浓度，个 / cm³（N 是施主多，P 是受主多）")
    print("深 nm    N 管的漏极      P 管的漏极")
    for depth in steps:
        z = w.z0 - 2 - w.k(depth)                                     # 顶上一两格被氧化吃掉了，从下一格算起
        print(f"{depth:5d}" + "".join(f"     {'N' if v > 0 else 'P'} {abs(v):8.1e}" for v in (w.doped[at.sd_n][z], w.doped[at.sd_p][z])))


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "range":
        show_range()
    elif arg == "fine":
        show_profile("", range(0, 1301, 10))
    else:
        try:
            show_profile(arg, [0, 25, 50, 75, 100, 125, 150, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1100, 1200])
        except recipe.RecipeError as e:
            sys.exit(f"配方有错：{e}")
