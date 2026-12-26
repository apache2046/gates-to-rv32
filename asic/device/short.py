#!/usr/bin/env python3
"""实验 8：沟道越来越短，管子变成什么样。每种长度从曲线上读几个数。

    make short            SKY130 的 nfet_01v8，宽 0.65 um（和 inv_1 里的 N 管一样），来自 ngspice
    make short REAL=1     IHP 的十只真的 N 管，宽 10 um，公开的测量数据
"""
from __future__ import annotations

import sys
from math import log

from ng import V, WIDTH, curves
from show import amp, answer, at, columns, crossing, table

LENGTHS = [0.15, 0.18, 0.25, 0.5, 1, 2, 4, 8, 20]
ASKS = [f"nfet_01v8 L={ln:g} Vd={vd}" for ln in LENGTHS for vd in (0.05, 1.8)]


def tangent(volts: list[float], i: list[float], vds: float) -> float:
    """阈值的另一种约定：在曲线最陡的地方作切线，看它碰到零电流时栅压是多少，再减去漏压的一半。"""
    best, x = 0.0, 0.0
    for k in range(1, len(volts) - 1):
        slope = (i[k + 1] - i[k - 1]) / (volts[k + 1] - volts[k - 1])
        if slope > best:
            best, x = slope, volts[k] - i[k] / slope
    return x - vds / 2


def numbers(volts, low, high, width: float, length: float, vdd: float, less: float) -> dict:
    """low、high：漏压 0.05 V 和 vdd 时的电流。less：量指数时用的那个较低的栅压。"""
    crit = 1e-7 * width / length              # 阈值的约定：100 nA x 宽 / 长
    vt, vt_high = crossing(volts, low, crit), crossing(volts, high, crit)
    ten = crossing(volts, low, crit / 10) - crossing(volts, low, crit / 1000)
    on, edge = at(volts, high, vdd), tangent(volts, low, 0.05)
    power = log(on / at(volts, high, less)) / log((vdd - edge) / (less - edge))
    return dict(length=length, vt=vt, vt_high=vt_high, swing=ten / 2, power=power,
                dibl=(vt - vt_high) / (vdd - 0.05), on=on / width, off=at(volts, high, 0.0) / width)


def measure(real: bool) -> list[dict]:
    if real:
        d, out = columns("ihp_nmos.csv"), []
        for ln in (0.12, 0.13, 0.14, 0.15, 0.18, 0.5, 1.2, 2, 5, 10):
            low, high = d[f"L{ln:g} Vd0.05"], d[f"L{ln:g} Vd1.2"]
            out.append(numbers(d["Vg"], low, high, 10, ln, 1.2, 0.8))
        return out
    got, w = curves(ASKS), WIDTH["nfet_01v8"]
    return [numbers(V, got[2 * k], got[2 * k + 1], w, ln, 1.8, 1.2) for k, ln in enumerate(LENGTHS)]


def main() -> None:
    real = "--real" in sys.argv
    rows = measure(real)
    if "--json" in sys.argv:
        answer(dict(rows=rows, V=V, curves={} if real else dict(zip(ASKS, curves(ASKS)))))
        return
    print("IHP SG13G2，量到的，宽 10 um，27 °C，电源 1.2 V" if real else
          "SKY130 nfet_01v8，ngspice，宽 0.65 um，25 °C，电源 1.8 V")
    table(["长 um", "阈值 V", "每小十倍 mV", "漏压掉 mV", "导通 uA/um", "x 长 uA", "指数", "关断 /um"],
          [[f"{r['length']:g}", f"{r['vt']:.3f}", f"{r['swing'] * 1e3:.1f}",
            f"{r['dibl'] * 1e3:.0f}", f"{r['on'] * 1e6:.1f}", f"{r['on'] * 1e6 * r['length']:.0f}",
            f"{r['power']:.2f}", amp(r["off"])] for r in rows])


if __name__ == "__main__":
    main()
