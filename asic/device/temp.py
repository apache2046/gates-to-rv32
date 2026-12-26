#!/usr/bin/env python3
"""实验 11：同一只管子，从 -40 °C 到 125 °C。关着的时候漏多少，开着的时候变快还是变慢。

    make temp             SKY130 的两只管子（inv_1 里的那两种），沟道长 0.15 um，来自 ngspice
    make temp REAL=1      IHP 的真管子，沟道长 0.13 um，公开的测量数据
"""
from __future__ import annotations

import sys

from ng import V, WIDTH, curves
from show import amp, answer, at, columns, crossing, table

KINDS = {"N": "nfet_01v8", "P": "pfet_01v8_hvt"}
TEMPS = [-40, 25, 85, 125]
ASKS = [f"{k} L=0.15 Vd=1.8 T={t}" for k in KINDS.values() for t in TEMPS]


def load(real: bool) -> dict:
    """i[哪种管子, 温度]：漏压等于电源电压时，每微米宽的电流随栅压的曲线。"""
    if real:
        d, temps = columns("ihp_temp.csv"), [-40, 27, 70, 125]
        i = {(k, t): [a / 10 for a in d[f"{k} {t}"]] for k in "NP" for t in temps}
        return dict(volts=d["Vg"], temps=temps, top=1.2, length=0.13, i=i)
    got, i = curves(ASKS), {}
    for n, (k, t) in enumerate((k, t) for k in KINDS for t in TEMPS):
        i[k, t] = [a / WIDTH[KINDS[k]] for a in got[n]]
    return dict(volts=V, temps=TEMPS, top=1.8, length=0.15, i=i)


def main() -> None:
    real = "--real" in sys.argv
    d = load(real)
    v, temps, top, i, crit = d["volts"], d["temps"], d["top"], d["i"], 1e-7 / d["length"]
    shown = {k: {str(t): i[k, t] for t in temps} for k in "NP"}
    if answer(dict(V=v, temps=temps, top=top, **shown)):
        return
    for k in "NP":
        rows = []
        for t in temps:
            vt, low, lower = (crossing(v, i[k, t], crit / x) for x in (1, 10, 100))
            rows.append([f"{t} °C", f"{vt:.3f}", f"{(low - lower) * 1e3:.0f}",
                         f"{at(v, i[k, t], top) * 1e6:.1f}", amp(at(v, i[k, t], 0.0))])
        table([f"{k} 管", "阈值 V", "每小十倍 mV", "导通 uA/um", "关断 /um"], rows)
        a, b = i[k, temps[1]], i[k, temps[-1]]
        print(f"  从 {temps[1]} °C 到 {temps[-1]} °C：漏电 {at(v, b, 0.0) / at(v, a, 0.0):.0f} 倍，"
              f"导通电流 {at(v, b, top) / at(v, a, top) - 1:+.1%}\n")
    print("P 管，换几个栅压再看：越热越快，还是越热越慢（uA/um）")
    rows = []
    for g in ([0.6, 0.8, 0.9, 1.0, 1.2] if real else [1.0, 1.2, 1.4, 1.6, 1.8]):
        on = [at(v, i["P", t], g) for t in temps]
        rows.append([f"{g:.1f}", *(f"{a * 1e6:.1f}" for a in on), f"{on[-1] / on[0] - 1:+.0%}"])
    table(["栅压 V", *(f"{t} °C" for t in temps), f"{temps[0]} → {temps[-1]} °C"], rows)


if __name__ == "__main__":
    main()
