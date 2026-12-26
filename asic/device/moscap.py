#!/usr/bin/env python3
"""实验 6：MOS 电容。栅压从负到正，P 型硅的表面从“更像 P 型”变到“翻成 N 型”。

    make moscap                   栅氧厚度取 SKY130 的，掺杂先取 4e17
    make moscap TOX=2.65 NA=2e17  换厚度（纳米）和掺杂
    make moscap REAL=1            和一块真的 MOS 电容比（IHP 公开的测量数据）
"""
from __future__ import annotations

import sys
from math import log10

from mos import Mos
from show import answer, columns, option, plant, table
from silicon import Q
from textbook import threshold

TOX, NA = 4.148e-7, 4e17                      # 4.148 纳米：SKY130 的晶体管模型里写的电学厚度


def real() -> None:
    """量的那块电容旁边没有源极和漏极，电子没有地方来。
    真实的掺杂没有公布，取一个能对上的均匀值，平带电压也是这样取的。"""
    d, area = columns("ihp_moscap.csv"), 3 * 160e-4 * 250e-4
    m, rows = Mos(2.65e-7, 2e17, vfb=-0.95, depth=8e-5), []
    for v, c in zip(d["Vg"], d["C"]):
        with_source = m.solve(v).cap()
        nobody = m.solve(v, 9.0).cap()        # 沟道的水位拉到 9 V，等于一个电子也不给
        rows.append([v, *(x * 1e7 for x in (c / area, nobody, with_source))])
    if answer(rows):
        return
    some = [r for r in rows if round(r[0] * 20) % 6 == 0]
    table(["栅压 V", "量到 fF/um2", "算：电子来不了", "算：旁边有源极"],
          [[f"{r[0]:.2f}", *(f"{x:.2f}" for x in r[1:])] for r in some])


def state(m: Mos, v: float) -> str:
    if abs(v - m.vfb) < 1e-9:
        return "平带"
    return "堆积" if v < m.vfb else "反型" if m.n[0] > m.na[0] else "耗尽"


def main() -> None:
    plant()
    if "--real" in sys.argv:
        return real()
    tox, na = option("--tox", TOX * 1e7) * 1e-7, option("--na", NA)
    m, t = Mos(tox, na), threshold(tox, na)
    if "--json" in sys.argv:
        rows = []
        for v in (k / 20 for k in range(-36, 37)):
            m.solve(v)
            rows.append([v, m.psi[0], m.sheet() / Q, m.cap() / m.cox, m.cap(False) / m.cox])
        answer(dict(rows=rows, vfb=m.vfb, **t))
        return
    two, push = 2 * t["phif"], Q * na * t["wd"] / m.cox
    print(f"氧化层 {tox * 1e7:.3g} nm，P 型硅掺 {na:.0e}，N 型多晶硅栅")
    print(f"公式的阈值 = 平带电压 {m.vfb:.3f} + 表面电势 {two:.3f} + 推开空穴 {push:.3f}"
          f" = {t['vth']:.3f} V")
    rows = []
    for v in (-1.8, -1.4, m.vfb, -0.6, -0.2, 0.0, 0.2, 0.4, 0.6, 1.0, 1.4, 1.8):
        m.solve(v)
        each = m.sheet() / Q * 1e-8           # 每平方微米几个电子
        rows.append([f"{v:.2f}", state(m, v), f"{m.psi[0]:.2f}".replace("-0.00", "0.00"),
                     f"{m.p[0]:.0e}", f"{m.n[0]:.0e}",
                     f"{each:,.0f}" if each > 1 else f"{each:.0e}",
                     f"{m.cap() / m.cox:.2f}", f"{m.cap(False) / m.cox:.2f}"])
    table(["栅压 V", "状态", "表面电势 V", "表面空穴 /cm3", "表面电子 /cm3", "电子 个/um2",
           "C/Cox 慢", "快"], rows)
    lo, hi = -1.0, 3.0
    for _ in range(40):                       # 二分：什么时候表面的电子追上掺杂
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if m.solve(mid).n[0] > na else (mid, hi)
    a, b = m.solve(t["vth"] - 0.25).sheet(), m.solve(t["vth"] - 0.15).sheet()
    print(f"表面的电子追上掺杂：{mid:.3f} V（公式 {t['vth']:.3f}）。低于它，"
          f"每降 {100 / log10(b / a):.1f} mV 电子少到十分之一（公式 {t['swing'] * 1e3:.1f}）")
    m.solve(1.8)
    half = 0.0
    for x, n, w in zip(m.x, m.n, m.w):        # 从表面往下数，数到一半为止
        half += Q * n * w
        if half > m.sheet() / 2:
            break
    print(f"栅压 1.8 V：耗尽层深 {t['wd'] * 1e7:.0f} nm，"
          f"电子却有一半挤在表面 {x * 1e7:.2f} nm 以内")


if __name__ == "__main__":
    main()
