"""练习 flux：把通量修好。

仿真器把一格里的净流量写成
    D / h x [右边的浓度 x bern(u) - 左边的浓度 x bern(-u)]
u 是这一格两头的电势差除以 kT/q。下面的 bern 是“浓度取两头平均”的写法，
电势差一大，它就会让浓度算成负数。

换成从格子里的精确解推出来的那个函数，并且保证 u 等于 0、非常小、非常大时都算得对。
"""
from __future__ import annotations


def bern(u: float) -> float:
    return 1 - u / 2                          # 改这里
