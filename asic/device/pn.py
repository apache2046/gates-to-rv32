#!/usr/bin/env python3
"""实验 3：PN 结里的电荷、电场和电势，和教科书上的三角形比。

    make pn                     平衡态，外加两个反向电压
    make pn NA=1e16 ND=1e18     换掺杂
    make pn BUG=mesh_even       换上 bugs/ 里弄坏的零件
"""
from __future__ import annotations

from diode import Diode, junction
from show import answer, option, plant, table
from textbook import breakdown, depletion

BIASES = [0.0, -1.8, -5.0]


def charge(d: Diode) -> list[float]:
    """每个点的净电荷，以一个电子的电荷为单位。"""
    return [p - n + c for p, n, c in zip(d.p, d.n, d.net)]


def edges(d: Diode) -> tuple[float, float]:
    """耗尽层两边到哪里为止。真实的边缘是渐变的，这里约定：净电荷降到掺杂的一半。"""
    inside = [x for x, r, c in zip(d.x, charge(d), d.net) if abs(r) > abs(c) / 2]
    return max(0.0, -min(inside, default=0.0)), max(0.0, max(inside, default=0.0))


def snapshot(d: Diode, bias: float) -> dict:
    """画图用：这个电压下每个点的电荷、电场、电势，和公式给的宽度（纳米）。"""
    d.solve(bias)
    t = depletion(-d.net[0], d.net[-1], bias, soft=False)
    return dict(bias=bias, x=[x * 1e7 for x in d.x], rho=charge(d), e=d.field(), psi=d.psi,
                n=d.n, p=d.p, xp=t["xp"] * 1e7, xn=t["xn"] * 1e7, emax=t["emax"], vbi=t["vbi"])


def main() -> None:
    plant()
    na, nd = option("--na", 1e17), option("--nd", 1e18)
    d = junction(na, nd)
    if answer([snapshot(d, b) for b in BIASES]):
        return
    print(f"P 区受主 {na:.0e}，N 区施主 {nd:.0e}；{len(d.x)} 个点，结处每格 {min(d.h) * 1e7:.1f} nm")
    d.solve(0)
    a, b, (left, right) = depletion(na, nd, soft=False), depletion(na, nd), edges(d)
    rows = [["两边的电势差 V"] + [f"{v:.4f}" for v in (d.psi[-1] - d.psi[0], a["vbi"], b["vbi"])],
            ["最大电场 kV/cm"] + [f"{e / 1e3:.1f}" for e in (-min(d.field()), a["emax"], b["emax"])],
            ["P 区一侧多宽 nm"] + [f"{w * 1e7:.1f}" for w in (left, a["xp"], b["xp"])],
            ["N 区一侧多宽 nm"] + [f"{w * 1e7:.1f}" for w in (right, a["xn"], b["xn"])]]
    table(["平衡时", "仿真器", "三角形公式", "公式扣掉 2kT/q"], rows)
    print()
    rows = []
    for v in BIASES:
        d.solve(v)
        t = depletion(na, nd, v)
        rows.append([f"{v:g} V", f"{sum(edges(d)) * 1e7:.0f}", f"{t['w'] * 1e7:.0f}",
                     f"{-min(d.field()) / 1e3:.0f}", f"{t['emax'] / 1e3:.0f}"])
    table(["P 区加", "耗尽层 nm", "公式", "最大电场 kV/cm", "公式"], rows)
    print(f"这样掺杂的真结，反着加到 {breakdown(na, nd):.0f} V 上下就会击穿；仿真器没有算这件事")


if __name__ == "__main__":
    main()
