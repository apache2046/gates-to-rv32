"""解方程用的五样小工具：网格、每个点管多宽、三对角方程、伯努利函数、刹车。

它们和半导体没有关系，换个题目也能用。
"""
from __future__ import annotations

from math import expm1, log


def grid(left: float, right: float, finest: float, grow=1.06, widest=5e-6) -> list[float]:
    """一维网格，从 -left 到 right。x = 0 处最密，每格 finest；往两边每格放大 grow 倍。

    结附近的电势在几纳米里就变了，格子要跟着细；远处什么也不发生，细了白费力气。
    """
    def side(length: float) -> list[float]:
        xs, h = [0.0], finest
        while xs[-1] + 1.3 * h < length:
            xs.append(xs[-1] + h)
            h = min(h * grow, widest)
        return xs + [length]
    a = side(left) if left > 0 else [0.0]
    return [-x for x in a[:0:-1]] + side(right)


def halves(h: list[float]) -> list[float]:
    """每个点管多宽：左边半格加右边半格。h 是每格的宽度，比点少一个。"""
    return [h[0] / 2] + [(a + b) / 2 for a, b in zip(h, h[1:])] + [h[-1] / 2]


def tridiag(a: list[float], b: list[float], c: list[float], d: list[float]) -> list[float]:
    """解 a[i] x[i-1] + b[i] x[i] + c[i] x[i+1] = d[i]。

    每个未知数只和左右两个邻居有关，所以从左往右消一遍，再从右往左代一遍就行。
    """
    n = len(b)
    cc, x = [0.0] * n, [0.0] * n
    cc[0], x[0] = c[0] / b[0], d[0] / b[0]
    for i in range(1, n):
        m = b[i] - a[i] * cc[i - 1]
        cc[i] = c[i] / m
        x[i] = (d[i] - a[i] * x[i - 1]) / m
    for i in range(n - 2, -1, -1):
        x[i] -= cc[i] * x[i + 1]
    return x


def bern(u: float) -> float:
    """伯努利函数 u / (e^u - 1)。u = 0 时是 1，u 越大越接近 0，但永远不会是负数。"""
    if abs(u) < 1e-4:
        return 1 - u / 2                      # 照原式算是 0 / 0
    return u / expm1(u) if u < 700 else 0.0


def brake(step: float, unit: float) -> float:
    """牛顿法的刹车：一步跨过 unit 的部分改成按对数走。指数里多跨半伏，下一步就是 e 的 20 次方。"""
    if abs(step) <= unit:
        return step
    return unit * (1 + log(abs(step) / unit)) * (1 if step > 0 else -1)
