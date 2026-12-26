"""练习 cv 的参考答案。

耗尽层是一只平板电容，C = eps x 面积 / 深度，所以深度 = eps x 面积 / C。
电压多加 dV，边缘往里挪 dw，多出来的电荷 q x 掺杂 x 面积 x dw 正好等于 C dV。
把 dw 用 d(1/C) 换掉，得到 掺杂 = 2 / (q x eps x 面积^2 x 斜率)，斜率是 1/C^2 随反向电压变化的快慢。
"""
from __future__ import annotations

from silicon import EPS_SI, Q


def profile(volts: list[float], farads: list[float], area: float) -> list:
    out = []
    for k in range(1, len(volts) - 1):
        depth = EPS_SI * area / farads[k]
        rise = 1 / farads[k + 1] ** 2 - 1 / farads[k - 1] ** 2
        slope = rise / (volts[k - 1] - volts[k + 1])
        out.append((depth, 2 / (Q * EPS_SI * area ** 2 * slope)))
    return out
