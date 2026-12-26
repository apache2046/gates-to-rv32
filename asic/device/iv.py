#!/usr/bin/env python3
"""实验 4：二极管的电流电压曲线，和理想公式 J = J0 (exp(V / v) - 1) 比。

    make iv                       正向 0.1 – 0.9 V，再反过来加
    make iv BUG=flux_plain        通量换成“看上去天经地义”的写法
    make iv LIFE=1e-9             让电子和空穴碰面就消失，寿命 1 纳秒
"""
from __future__ import annotations

import sys
from math import exp

from diode import junction
from show import answer, option, plant, table
from silicon import vt
from textbook import saturation

NA, ND, LONG = 1e17, 1e18, 2e-4
FORWARD, REVERSE = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9], [-0.5, -1.0]


def ideal(bias: float) -> float:
    return saturation(NA, ND, LONG, LONG, bias) * (exp(bias / vt()) - 1)


def sweep(biases: list[float], life=None):
    """依次给出 (电压, 仿真器的电流, 公式的电流)，安 / 平方厘米。电压从 0 出发一步步加上去。"""
    d = junction(NA, ND, LONG, LONG, life=life)
    for v in biases:
        d.solve(v)
        yield v, d.current(), ideal(v)


def main() -> int:
    bug, life = plant(), option("--life", 0) or None
    if "--json" in sys.argv:
        up, down = [k / 50 for k in range(1, 46)], [-k / 10 for k in range(1, 11)]
        answer(dict(plain=list(sweep(up)), life=list(sweep(up, 1e-9)), back=list(sweep(down))))
        return 0
    rows, broken = [], ""
    try:
        for part in (FORWARD, REVERSE):
            last = None
            for v, j, want in sweep(part, life):
                per60 = f"{(j / last[1]) ** (0.06 / (v - last[0])):.2f}" if last and v > 0 else ""
                rows.append([f"{v:+.1f}", f"{j:.3e}", f"{want:.3e}", f"{j / want:.3f}", per60])
                last = (v, j)
    except ArithmeticError as e:
        broken = f"FAIL  {bug or '算不下去'}：{e}，而浓度不可能小于 0"
    table(["电压 V", "仿真器 A/cm2", "理想公式", "比值", "每 60 mV 涨几倍"], rows)
    if broken:
        print(broken)
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
