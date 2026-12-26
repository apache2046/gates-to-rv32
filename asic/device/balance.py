#!/usr/bin/env python3
"""实验 2：漂移和扩散。一根硅条，左头掺得少，右头掺得多，外面什么也不接。

开始时每处的电子正好和杂质一样多，然后松手，看电流怎样自己停下来。    make balance
"""
from __future__ import annotations

from math import log

from show import table
from silicon import EPS_SI, Q, mobility, vt

H, DT = 1e-6, 1e-15                           # 每格 10 纳米，每步 1 飞秒（千万亿分之一秒）
LOOK = (0, 10, 30, 100, 300, 1000, 3000)      # 在这几步停下来看一眼


def middle(step: int, flow: list, field: list) -> list[str]:
    """正中间那一格的电场和两种电流，还有两头的电势差。"""
    drift, spread = flow[70]
    return [f"{step} fs", f"{field[70]:,.0f}", f"{drift:,.0f}", f"{spread:+,.0f}",
            f"{drift + spread:+,.0f}", f"{abs(sum(field)) * H * 1e3:.1f} mV"]


def main() -> None:
    x = [k * H for k in range(-70, 71)]
    slope = [2 * max(-0.5, min(0.5, t / 1e-4)) for t in x]
    dope = [10 ** (17 + s) for s in slope]    # 中间 1 微米里从 1e16 涨到 1e18
    mu = [mobility(d, "n") for d in dope]
    n, field, rows = dope[:], [0.0] * (len(x) - 1), []
    for step in range(3001):
        flow = []
        for i, e in enumerate(field):
            drift = Q * mu[i] * (n[i] + n[i + 1]) / 2 * e          # 电场推着走
            spread = Q * mu[i] * vt() * (n[i + 1] - n[i]) / H      # 从挤的地方往松的地方散
            flow.append((drift, spread))
        if step in LOOK:
            rows.append(middle(step, flow, field))
        for i, j in enumerate(flow):
            n[i] += sum(j) * DT / Q / H                            # 搬走多少电子，两头就差多少
            n[i + 1] -= sum(j) * DT / Q / H
            field[i] -= sum(j) * DT / EPS_SI                       # 电荷挪了窝，电场跟着变
    table(["松手以后", "电场 V/cm", "漂移 A/cm2", "扩散 A/cm2", "合计", "两头的电势差"], rows)
    print(f"公式 kT/q x ln(100) = {vt() * log(100) * 1e3:.1f} mV")


if __name__ == "__main__":
    main()
