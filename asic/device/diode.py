"""PN 结的仿真器：把一根硅条切成几百格，每个点记三个数：电势 psi、电子 n、空穴 p。

三条规则，每条都是一笔账：
    电势    左边进来的电场线 - 右边出去的 + 格子里的电荷 = 0         （泊松方程）
    电子    流进来的 - 流出去的 - 和空穴碰面消失的 = 0                （连续性方程）
    空穴    同上
三条互相牵连：电势决定电子往哪走，电子又改变电势。办法是轮流解：先当载流子的水位不动，
解电势；再当电势不动，解载流子。来回几次，直到谁也不再变（Gummel 1964）。
"""
from __future__ import annotations

from math import asinh, exp, log

from silicon import EPS_SI, Q, T0, mobility, ni, vt
from solver import bern, brake, grid, halves, tridiag

SIGN = {"n": 1, "p": -1}                      # 空穴带正电，同样的电势，它看到的坡是反的


class Diode:
    """x：每个点的位置。net：每个点的净掺杂（施主减受主，N 型为正），左端是 P 区。
    两端各接一个金属接触。life：载流子的寿命（秒），None 表示电子和空穴碰面也不消失。"""

    def __init__(self, x: list[float], net: list[float], temp: float = T0, life=None):
        self.x, self.net, self.life, self.bias = x, net, life, 0.0
        self.v, self.ni = vt(temp), ni(temp)
        self.h = [b - a for a, b in zip(x, x[1:])]                 # 每格多宽，比点少一个
        self.w = halves(self.h)
        self.diff = {}                                             # 每格的扩散系数：迁移率 x kT/q
        for k in "np":
            mu = [mobility(abs(c), k, temp) for c in net]
            self.diff[k] = [self.v * (a + b) / 2 for a, b in zip(mu, mu[1:])]
        self.psi = [self.v * asinh(c / 2 / self.ni) for c in net]  # 初值：处处正负相抵
        self.level = {"n": [0.0] * len(x), "p": [0.0] * len(x)}    # 两种载流子的水位，单位伏
        self.rounds = self.solve(0.0)

    def density(self, kind: str) -> list[float]:
        """由电势和水位算浓度：n = ni exp((psi - 水位) / v)，空穴反过来。"""
        s = SIGN[kind] / self.v
        return [self.ni * exp(s * (a - b)) for a, b in zip(self.psi, self.level[kind])]

    def poisson(self) -> None:
        """水位不动，解电势。n、p 随电势按指数变，方程不是线性的，用牛顿法一步步逼近。"""
        m, h, w = len(self.x), self.h, self.w
        for _ in range(200):
            n, p, psi = self.density("n"), self.density("p"), self.psi
            a, b, c, d = [0.0] * m, [1.0] * m, [0.0] * m, [0.0] * m       # 两端由接触定死
            for i in range(1, m - 1):
                left, right = EPS_SI / h[i - 1], EPS_SI / h[i]
                gap = left * (psi[i - 1] - psi[i]) + right * (psi[i + 1] - psi[i])
                gap += Q * (p[i] - n[i] + self.net[i]) * w[i]             # 账面上还差多少
                a[i], c[i], d[i] = left, right, -gap                      # 修正量要把它抹平
                b[i] = -left - right - Q * (n[i] + p[i]) / self.v * w[i]
            step = tridiag(a, b, c, d)
            self.psi = [s + brake(t, self.v) for s, t in zip(psi, step)]
            if max(map(abs, step)) < 1e-10:
                self.n, self.p = self.density("n"), self.density("p")
                return
        raise RuntimeError(f"{self.bias} V：电势没有收敛")

    def continuity(self, kind: str) -> None:
        """电势不动，解一种载流子。u 是一格两头的电势差除以 kT/q，一格里的净流量是
        D / h x [右边的浓度 x B(u) - 左边的浓度 x B(-u)]。"""
        s, flow, m, psi = SIGN[kind], self.diff[kind], len(self.x), self.psi
        mine, other = (self.n, self.p) if kind == "n" else (self.p, self.n)
        a, b, c, d = [0.0] * m, [1.0] * m, [0.0] * m, [0.0] * m
        d[0], d[-1] = mine[0], mine[-1]                                   # 接触处的浓度不变
        for i in range(1, m - 1):
            ul, ur = (s * (psi[k + 1] - psi[k]) / self.v for k in (i - 1, i))
            left, right = flow[i - 1] / self.h[i - 1], flow[i] / self.h[i]
            a[i], c[i] = left * bern(-ul), right * bern(ur)
            b[i] = -left * bern(ul) - right * bern(-ur)
            if self.life:                                                 # 复合：越多，碰面越勤
                rate = 1 / (self.life * (self.n[i] + self.p[i] + 2 * self.ni))
                b[i] -= other[i] * rate * self.w[i]
                d[i] = -self.ni ** 2 * rate * self.w[i]
        new = tridiag(a, b, c, d)
        if min(new) <= 0:
            k = new.index(min(new))
            raise ArithmeticError(f"{self.bias} V：x = {self.x[k] * 1e7:.1f} nm 处的"
                                  f"{'电子' if kind == 'n' else '空穴'}浓度算成了 {new[k]:.2e}")
        setattr(self, kind, new)
        self.level[kind] = [q - s * self.v * log(y / self.ni) for q, y in zip(psi, new)]

    def solve(self, bias: float) -> int:
        """左端（P 区）加电压 bias，右端接地。返回轮流解了几轮。"""
        more, self.bias = bias - self.bias, bias
        for i, c in enumerate(self.net):                    # 初值：多加的电压全部落在结上
            if c < 0:
                self.psi[i] += more
                self.level["p"][i] += more
        self.level["n"][0] = self.level["p"][0] = bias
        if bias == 0:                                       # 没有电流，水位处处是 0，只解电势
            self.level = {k: [0.0] * len(self.x) for k in "np"}
            self.poisson()
            return 1
        for k in range(1, 300):
            old = self.psi
            self.poisson()
            self.continuity("n")
            self.continuity("p")
            if max(abs(a - b) for a, b in zip(old, self.psi)) < 1e-9:
                return k
        raise RuntimeError(f"{bias} V 没有收敛")

    def current(self) -> float:
        """总电流密度，安 / 平方厘米，向右为正。

        稳定以后处处相等。它是往右、往左两股流的差，所以取两股流最小、减得最准的那一格。
        """
        best = None
        for i, h in enumerate(self.h):
            u = (self.psi[i + 1] - self.psi[i]) / self.v
            dn, dp = self.diff["n"][i] / h, self.diff["p"][i] / h
            plus = (dn * self.n[i + 1] + dp * self.p[i]) * bern(u)
            minus = (dn * self.n[i] + dp * self.p[i + 1]) * bern(-u)
            if best is None or plus + minus < best[0]:
                best = (plus + minus, Q * (plus - minus))
        return best[1]

    def field(self) -> list[float]:
        """每一格的电场，伏 / 厘米。"""
        return [-(b - a) / h for a, b, h in zip(self.psi, self.psi[1:], self.h)]


def junction(na: float, nd: float, lp=2e-4, ln=2e-4, finest=3e-8, **kw) -> Diode:
    """最简单的结：x < 0 掺受主 na，x > 0 掺施主 nd，中间突然换。lp、ln 是两边的长度。"""
    x = grid(lp, ln, finest)
    return Diode(x, [-na if t < 0 else nd if t > 0 else (nd - na) / 2 for t in x], **kw)
