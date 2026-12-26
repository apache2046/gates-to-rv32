"""MOS 电容的仿真器：栅极 / 氧化层 / P 型硅。从表面往深处切成几十格，解每一格的电势；
再把它沿着沟道拉长，就是晶体管。

和 PN 结比，这里更简单：氧化层不通电，上下方向没有电流，水位都是平的，只要解电势。
"""
from __future__ import annotations

from math import exp, log

from silicon import EG, EPS_OX, EPS_SI, Q, T0, ni, vt
from solver import brake, grid, halves, tridiag


class Mos:
    """tox：氧化层厚度。na：P 型硅的掺杂，一个数，或者深度的函数。
    vfb：平带电压，栅极加到这么多伏时硅里处处平静。不写就按 N 型多晶硅栅的理想值。"""

    def __init__(self, tox: float, na, vfb=None, temp: float = T0, depth: float = 4e-5):
        self.v, self.ni, self.cox = vt(temp), ni(temp), EPS_OX / tox
        self.x = grid(0, depth, 5e-9, 1.08, 2e-6)
        self.h = [b - a for a, b in zip(self.x, self.x[1:])]
        self.w = halves(self.h)
        self.na = [na(x) if callable(na) else na for x in self.x]
        self.phif = self.v * log(self.na[-1] / self.ni)     # 深处的空穴比纯硅多多少，换算成伏
        self.vfb = -(EG / 2 + self.phif) if vfb is None else vfb
        self.psi = [0.0] * len(self.x)                      # 电势从衬底深处量起

    def solve(self, vg: float, vc: float = 0.0) -> Mos:
        """vg：栅极对衬底的电压。vc：沟道的水位。源极接地时源端是 0，漏端是漏压；
        给得很大，就等于没有电子来。"""
        m, few = len(self.x), self.ni ** 2 / self.na[-1] * exp(-vc / self.v)
        self.vg = vg
        for _ in range(200):
            psi = self.psi
            self.n = [few * exp(s / self.v) for s in psi]
            self.p = [self.na[-1] * exp(-s / self.v) for s in psi]
            a, b, c, d = [0.0] * m, [1.0] * m, [0.0] * m, [0.0] * m
            for i in range(m - 1):
                left, above = EPS_SI / self.h[i - 1], psi[i - 1]
                if i == 0:                                  # 第一个点的上面是氧化层和栅极
                    left, above = self.cox, vg - self.vfb
                right = EPS_SI / self.h[i]
                gap = left * (above - psi[i]) + right * (psi[i + 1] - psi[i])
                gap += Q * (self.p[i] - self.n[i] - self.na[i]) * self.w[i]
                a[i], c[i], d[i] = left, right, -gap
                b[i] = -left - right - Q * (self.n[i] + self.p[i]) / self.v * self.w[i]
            step = tridiag(a, b, c, d)
            self.psi = [s + brake(t, self.v) for s, t in zip(psi, step)]
            if max(map(abs, step)) < 1e-10:
                return self
        raise RuntimeError(f"Vg = {vg} V 没有收敛")

    def sheet(self) -> float:
        """表面那层电子一共有多少电荷，库仑 / 平方厘米。"""
        return Q * sum(n * w for n, w in zip(self.n, self.w))

    def cap(self, slow: bool = True) -> float:
        """小信号电容：栅压抖一下，电荷跟着动多少。
        slow=False：抖得太快，电子来不及增减，只有空穴跟着动。"""
        m = len(self.x)
        a, b, c, d = [0.0] * m, [1.0] * m, [0.0] * m, [0.0] * m
        for i in range(m - 1):
            left = self.cox if i == 0 else EPS_SI / self.h[i - 1]
            right, moving = EPS_SI / self.h[i], self.p[i] + (self.n[i] if slow else 0)
            a[i], c[i] = left, right
            b[i] = -left - right - Q * moving / self.v * self.w[i]
        d[0] = -self.cox                                    # 栅压加 1 伏，表面电势跟着变多少
        return self.cox * (1 - tridiag(a, b, c, d)[0])


def current(mos: Mos, vg: float, vds: float, vsb: float = 0.0, steps: int = 16) -> float:
    """把电容拉成晶体管：沿着沟道一小段一小段地算电子的电荷，再对沟道的水位积分。
    乘上 迁移率 x 宽 / 长 就是漏极电流。vsb：源极比衬底高多少伏。

    取点 V = vds t^2，源端密、漏端疏；1 4 2 4 … 1 是辛普森积分的权重。
    """
    total = 0.0
    for k in range(steps + 1):
        t = k / steps
        weight = 1 if k in (0, steps) else 4 if k % 2 else 2
        total += weight * mos.solve(vg + vsb, vds * t * t + vsb).sheet() * 2 * vds * t
    return total / 3 / steps
