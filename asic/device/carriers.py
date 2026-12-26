#!/usr/bin/env python3
"""实验 1：一块硅里有多少能动的电子。掺杂、温度各管多少，再从工艺文件里的电阻倒推掺杂。

    make carriers
"""
from __future__ import annotations

from show import answer, table
from silicon import ATOMS, Q, carriers, mobility, ni, resistivity


def doping_from_sheet(ohms: float, depth: float, kind: str) -> float:
    """每方块 ohms 欧、深 depth 厘米的一层，平均掺了多少。掺得越多电阻越小，二分就能找到。"""
    lo, hi = 1e15, 1e21
    for _ in range(60):
        mid = (lo * hi) ** 0.5
        got = 1 / (Q * mid * mobility(mid, kind) * depth)
        lo, hi = (mid, hi) if got > ohms else (lo, mid)
    return mid


def main() -> None:
    levels = [0, 1e13, 1e15, 1e17, 1e19]
    many, warm = [10 ** (13 + k / 10) for k in range(71)], list(range(-40, 126, 5))
    if answer(dict(doping=many, rho_n=[resistivity(d) for d in many],
                   rho_p=[resistivity(-d) for d in many], celsius=warm,
                   pure=[ni(c + 273.15) for c in warm],
                   doped=[carriers(1e17, c + 273.15)[0] for c in warm])):
        return
    print("一、掺磷的硅，27 °C")
    rows = []
    for d in levels:
        name, (n, p), rho = "纯硅", carriers(d), resistivity(d)
        if d:
            name = f"每 {ATOMS / d:,.0f} 个原子换掉 1 个"
        rows.append([name, f"{d:.0e}" if d else "0", f"{n:.1e}", f"{p:.1e}",
                     f"{rho:,.0f}" if rho > 1e4 else f"{rho:.3g}"])
    table(["", "掺杂 /cm3", "电子 /cm3", "空穴 /cm3", "电阻率 ohm cm"], rows)

    print("\n二、温度")
    rows = []
    for c in (-40, 27, 85, 125):
        n, p = carriers(1e17, c + 273.15)
        rows.append([f"{c} °C", f"{ni(c + 273.15):.1e}", f"{n:.2e}", f"{p:.1e}"])
    table(["", "纯硅里的电子", "掺 1e17：电子", "空穴"], rows)
    t = 300.0
    while ni(t) < 2 * ni(300):
        t += 0.1
    print(f"  27 °C 附近，每升高 {t - 300:.1f} 度，纯硅里的电子多一倍")

    print("\n三、倒过来用：SKY130 的工艺文件写着源漏区每方块多少欧，结深 0.10 um")
    for name, ohms, kind in (("N 型源漏", 120, "n"), ("P 型源漏", 197, "p")):
        d = doping_from_sheet(ohms, 0.10e-4, kind)
        print(f"  {name} {ohms} 欧 → 平均掺杂 {d:.1e} /cm3，每 {ATOMS / d:,.0f} 个原子里有 1 个杂质")


if __name__ == "__main__":
    main()
