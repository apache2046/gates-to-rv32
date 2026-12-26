"""从一条电流曲线里量出几个数。平面管（short.py）和鳍（fin.py）用同一把尺子，才能放在一起比。
约定和“半导体与晶体管”一章一样，那里量过的管子在这里读出来是同样的数。

    vt     阈值电压：电流达到 100 nA × 宽 / 长 时的栅压（漏压很低）；vt_high 是漏压等于电源时的
    slope  亚阈值斜率：栅压降多少毫伏，电流小十倍；漏压很低，在 0.1 – 10 nA × 宽 / 长 之间量
    dibl   漏压每高 1 V，阈值降多少毫伏
"""
from __future__ import annotations

from math import log


def at(xs: list[float], ys: list[float], y: float) -> float:
    """曲线第一次升到 y 时的横坐标，两点之间按对数插值。"""
    for a, b, c, d in zip(xs, xs[1:], ys, ys[1:]):
        if 0 < c < y <= d:
            return a + (b - a) * (log(y) - log(c)) / (log(d) - log(c))
    return float("nan")


def numbers(vg: list[float], low: list[float], high: list[float], vlow: float, vhigh: float,
            w_l: float) -> dict[str, float]:
    """low、high：漏压是 vlow 和 vhigh 时的电流，安。w_l：宽 / 长。"""
    line = 1e-7 * w_l
    vt, vt_high = at(vg, low, line), at(vg, high, line)
    return {"vt": vt, "vt_high": vt_high,
            "slope": 1000 * (at(vg, low, line / 10) - at(vg, low, line / 1000)) / 2,
            "dibl": 1000 * (vt - vt_high) / (vhigh - vlow), "ion": high[-1], "ioff": high[0]}
