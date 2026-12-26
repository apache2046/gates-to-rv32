"""练习 flux 的参考答案。

一格里电场处处一样、流量处处一样，浓度满足 n' - u n / h = 常数，解是一条指数曲线。
让它在两头正好等于两个已知的浓度，就得到 D / h x [n右 B(u) - n左 B(-u)]，B(u) = u / (e^u - 1)。
"""
from __future__ import annotations

from math import expm1


def bern(u: float) -> float:
    if u == 0:
        return 1.0                            # 没有电势差，只剩扩散
    if u > 700:
        return 0.0                            # e^700 已经快到浮点数的上限
    return u / expm1(u)                       # expm1(u) 就是 e^u - 1，u 很小时也不丢精度
