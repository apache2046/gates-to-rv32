#!/usr/bin/env python3
"""实验 5：真的硅片上量到的二极管（IHP 公开的测量数据），四个温度，和公式比。    make realdiode"""
from __future__ import annotations

from math import exp, log

from show import answer, columns, crossing, table
from silicon import vt
from textbook import saturation

AREA = 37500e-8                               # 37500 平方微米，换成平方厘米
TEMPS = [-40, 27, 70, 125]


def shape(celsius: float) -> float:
    """公式里的 J0。这只管子掺了多少没有公布，随便取一组：下面只用它随温度变化的倍数。"""
    return saturation(1.5e17, 1e20, 1e-4, 1e-4, temp=celsius + 273.15)


def main() -> None:
    d = columns("ihp_diode.csv")
    if answer(dict(V=d["V"], **{str(t): [i / AREA for i in d[str(t)]] for t in TEMPS})):
        return
    start = {}
    for t in TEMPS:                           # 在 1 微安那一点上，倒推 J0
        v = crossing(d["V"], d[str(t)], 1e-6)
        start[t] = 1e-6 / AREA / (exp(v / vt(t + 273.15)) - 1)
    rows = []
    for t in TEMPS:                           # 从 0.1 微安到 10 微安，正好一百倍
        ten = (crossing(d["V"], d[str(t)], 1e-5) - crossing(d["V"], d[str(t)], 1e-7)) / 2
        rows.append([f"{t} °C", f"{ten * 1e3:.2f} mV", f"{vt(t + 273.15) * log(10) * 1e3:.2f} mV",
                     f"{start[t]:.2e}",
                     f"{start[t] / start[27]:.3g}", f"{shape(t) / shape(27):.3g}"])
    table(["温度", "量到：大十倍要", "公式", "量到的 J0", "是 27 °C 的几倍", "公式"], rows)


if __name__ == "__main__":
    main()
