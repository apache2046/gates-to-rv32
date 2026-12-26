#!/usr/bin/env python3
"""实验 10：沿着沟道看过去的那道坝。沟道一短，漏极也来帮着拆坝。    make barrier

把沟道底下的耗尽层切成一条条竖着的薄片，每片还是同一笔账：
    左右邻居来的电场线 + 栅极来的电场线 = 这一片里杂质的电荷
只比 PN 结多了“栅极”这一项，所以还用原来的三对角解法。杂质可以全沟道一样多，也可以在两头多加一点。
"""
from __future__ import annotations

import sys
from math import exp, log, sqrt

from show import answer, table
from silicon import EG, EPS_OX, EPS_SI, Q, ni, vt
from solver import tridiag

TEMP = 298.15
TOX, NA, VFB = 4.148e-7, 4.4e17, -0.892       # SKY130 的长管子上量出来的三个数（make mosfet）
TIP = 1e-6                                    # 源极、漏极各伸进栅极底下 0.01 微米（SkyWater 文档）
PLAIN = (0.0, 6e-6)
HALO = (9e17, 6e-6)                           # 两头多掺多少，往里多远少到 1/e：照着阈值调出来的


def dam(length: float, vg: float, vd: float, halo=PLAIN) -> tuple[list[float], list[float]]:
    """沟道表面的电势，从源极到漏极。length：栅极多长，厘米。返回每个点的位置和电势。"""
    span, n = length - 2 * TIP, 240
    h, cox = span / n, EPS_OX / TOX
    x = [k * h for k in range(n + 1)]
    na = [NA + halo[0] * (exp(-t / halo[1]) + exp(-(span - t) / halo[1])) for t in x]
    end = EG / 2 + vt(TEMP) * log(NA / ni(TEMP))                 # N 型源极比 P 型衬底高多少
    psi = [end + vd * t / span for t in x]
    for _ in range(200):
        a, b, c, d = [0.0] * (n + 1), [1.0] * (n + 1), [0.0] * (n + 1), [0.0] * (n + 1)
        deep = [sqrt(2 * EPS_SI * max(p, 0.05) / Q / m) for p, m in zip(psi, na)]
        for i in range(1, n):                                    # deep：这一片的耗尽层有多深
            left, right = (EPS_SI * (deep[i] + deep[k]) / 2 / h for k in (i - 1, i + 1))
            gap = left * (psi[i - 1] - psi[i]) + right * (psi[i + 1] - psi[i])
            gap += (cox * (vg - VFB - psi[i]) - Q * na[i] * deep[i]) * h
            a[i], c[i], d[i] = left, right, -gap
            b[i] = -left - right - (cox + EPS_SI / deep[i]) * h
        step = tridiag(a, b, c, d)
        psi = [p + s for p, s in zip(psi, step)]
        if max(map(abs, step)) < 1e-9:
            return x, psi
    raise RuntimeError("没有收敛")


def flow(length: float, vg: float, vd: float, halo=PLAIN) -> float:
    """低于阈值时的电流，差一个常数。电势越低的地方电子越稀，稀的地方串在一起决定电流。
    已经乘上长度，长短不同的管子可以直接比。"""
    v, (x, psi) = vt(TEMP), dam(length, vg, vd, halo)
    low = min(psi)
    thin = sum(exp((low - p) / v) for p in psi) * (x[1] - x[0])
    return length * exp(low / v) * (1 - exp(-vd / v)) / thin


def threshold(length: float, vd: float, halo, mark: float) -> float:
    """电流达到 mark 时的栅压。"""
    lo, hi = -0.5, 1.6
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if flow(length, mid, vd, halo) > mark else (mid, hi)
    return mid


def main() -> None:
    from short import measure
    rows = [[r["length"], r["vt"], r["dibl"]] for r in measure(False)]
    longest, its_vt, _ = rows[-1]
    for halo in (PLAIN, HALO):                # 最长的那只定下电流的门槛，别的长度就全是预测
        mark = flow(longest * 1e-4, its_vt, 0.05, halo)
        for r in rows:
            low, high = (threshold(r[0] * 1e-4, vd, halo, mark) for vd in (0.05, 1.8))
            r += [low, (low - high) / 1.75]
    if "--json" in sys.argv:
        dams = {}
        for ln, vg, vd in ((1, 0, 0.05), (1, 0, 1.8), (0.15, 0, 0.05), (0.15, 0, 1.8)):
            x, psi = dam(ln * 1e-4, vg, vd)
            dams[f"{ln} {vg} {vd}"] = [[t * 1e7 for t in x], psi]
        answer(dict(rows=rows, dams=dams))
        return
    print("每组两个数：阈值（V），和漏压每加 1 V 阈值掉多少（mV）")
    table(["沟道长 um", "ngspice", "掉", "掺得一样多", "掉", "两头掺浓", "掉"],
          [[f"{r[0]:g}"] + [f"{v:.3f}" if k % 2 == 0 else f"{v * 1e3:.0f}"
                            for k, v in enumerate(r[1:])] for r in rows])


if __name__ == "__main__":
    main()
