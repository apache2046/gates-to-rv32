#!/usr/bin/env python3
"""电迁移：电流怎样把一根铝线里的原子慢慢搬走。只用标准库。

    python3 em.py stress            一根线里的应力随时间怎样变，和级数解对（make stress）
    python3 em.py black             电流加倍，多久裂开，空洞又长得多快：Black 公式的指数从哪里来（make black）
    python3 em.py blech             多短的线裂不了，线里原来有应力又怎样（make blech）
    python3 em.py twoway            电流来回换方向会怎样（make twoway）
    python3 em.py life              温度、电流相对上限变一点，寿命变成几倍（make life）
    python3 em.py many              一个通孔的寿命，和一万个串在一起的寿命（make many）
    python3 em.py heat              按均方根上限跑，线自己热几度（make heat）

模型（Korhonen 1993）：线的两端是钨通孔，铝原子过不去。电子把原子往电子流动的方向推，上游一端越来越稀（受拉），下游一端越来越挤（受压）；
应力差又把原子往回推。拉应力到了 S_CRIT，就在上游那个通孔旁边裂出一个空洞。
    ds/dt = d/dx [ K (ds/dx + G) ]      G = e Z* rho j / Omega      K = D B Omega / kT
裂开以后，空洞那一头的应力是 0，原子一个个离开，速度是 K G / B = D e Z* rho j / kT：和电流密度成正比。
"""
from __future__ import annotations

import math
import sys

from tech import I_RMS, R_SHEET, THICK

KB, Q = 8.617e-5, 1.602e-19                                # 玻尔兹曼常数 eV/K，电子电荷 C
# 铝铜合金，出处见 data/SOURCE.txt（arXiv 2611.31206）
ZSTAR, B, OMEGA, S_CRIT = 4.0, 50e9, 1e-29, 150e6          # 等效电荷数；弹性模量 Pa；一个原子的体积 m³；临界应力 Pa
D0, EA_GRAIN, CU_SLOWS = 3.69e-10, 0.60, 25.4              # 沿晶界扩散：m²/s，eV；0.5% 的铜让它慢 25.4 倍


def rho(t_c: float) -> float:
    """铝铜线的电阻率，Ω·m。"""
    return 5.0e-8 * (1 + 1.888e-3 * (t_c - 200))


def push(j: float, t_c: float) -> float:
    """电子风折合成的应力梯度 G，Pa/m。j：A/m²。"""
    return Q * ZSTAR * rho(t_c) * j / OMEGA


def spread(t_c: float) -> float:
    """应力在线里扩散的快慢 K，m²/s。"""
    kt = KB * (t_c + 273.15)
    return D0 * math.exp(-EA_GRAIN / kt) / CU_SLOWS * B * OMEGA / (kt * Q)


def drift(j: float, t_c: float) -> float:
    """原子漂移的速度，m/s：裂开以后，空洞就按这个速度变长。"""
    return spread(t_c) * push(j, t_c) / B


def blech(t_c: float, left: float = 0.0) -> float:
    """电流密度 × 长度的界线，A/m：再小，应力就到不了 S_CRIT。left：线做好时就有的拉应力，Pa。"""
    return 2 * (S_CRIT - left) / push(1.0, t_c)


class Line:
    """一根线，切成 n 格。两端不通：原子只进不出，或者只出不进。"""

    def __init__(self, length: float, n: int = 200):
        self.dx, self.s = length / n, [0.0] * n

    def step(self, dt: float, k: float, g: float, free: bool = False) -> float:
        """隐式走一步：三对角方程，追赶法。格子之间的流量是 K (Δs/dx + G)。
        free：上游已经裂开，那一头的应力是 0，原子从这里走掉。返回空洞长了多少米。"""
        n, r = len(self.s), k * dt / self.dx ** 2
        push_ = k * dt * g / self.dx
        rhs = [s + ((0.0 if free else push_) if i == 0 else -push_ if i == n - 1 else 0.0) for i, s in enumerate(self.s)]
        c, d = [0.0] * n, [0.0] * n
        for i in range(n):
            diag = 1 + (3 * r if free and i == 0 else r if i == 0 or i == n - 1 else 2 * r)
            low = -r if i else 0.0
            m = diag - low * (c[i - 1] if i else 0.0)
            c[i] = -r / m if i < n - 1 else 0.0
            d[i] = (rhs[i] - low * (d[i - 1] if i else 0.0)) / m
        for i in reversed(range(n)):
            self.s[i] = d[i] - (c[i] * self.s[i + 1] if i < n - 1 else 0.0)
        return k * dt * (self.s[0] / (self.dx / 2) + g) / B if free else 0.0

    def end(self, g: float) -> float:
        """上游端点的应力（格子中心再往外推半格）。"""
        return self.s[0] + g * self.dx / 2


def series(x: float, tau: float, terms: int = 400) -> float:
    """级数解：应力 ÷（G × 长度），x 从 0 到 1，tau = K t / 长度²。"""
    return 0.5 - x - sum(4 / (n * math.pi) ** 2 * math.cos(n * math.pi * x) * math.exp(-(n * math.pi) ** 2 * tau) for n in range(1, terms, 2))


def crack_time(j: float, length: float, t_c: float, n: int = 200, left: float = 0.0) -> float | None:
    """拉应力多久到 S_CRIT，秒；到不了就是 None。left：线做好时就有的拉应力，Pa，处处一样。"""
    g, k, need = push(j, t_c), spread(t_c), S_CRIT - left
    if g * length / 2 <= need:
        return None
    guess = math.pi * need ** 2 / (4 * g * g * k)          # 很长的线的解析解
    line, t, dt, before = Line(min(length, 12 * math.sqrt(k * guess)), n), 0.0, guess / 400, 0.0
    while True:
        line.step(dt, k, g)
        t += dt
        now = line.end(g)
        if now >= need:
            return t - dt * (now - need) / (now - before)
        before = now
        if t > 60 * guess:                                  # 接近极限长度时涨得很慢，步子放大
            dt *= 1.05


MA = 1e10                                                  # 1 MA/cm² = 1e10 A/m²
HOT = 200.0                                                # 加速试验的温度，°C
PAPER = {2.0: 2.27, 5.0: 0.363}                            # 论文自己算的，小时：同样的常数，同样的线，不过让铜原子也跟着走
BROKE = (5.0, 11.0)                                        # 论文拿来对照的实测：3 µm 宽、280 µm 长的线，5 MA/cm²，大约 11 天才断
LEFT = (0.0, 37.5e6, 75e6)                                 # 论文试过的三个原有的拉应力，Pa


def cmd_stress() -> int:
    n, worst = 200, 0.0
    line, t = Line(1.0, n), 0.0
    print("一根两端是通孔的线，应力 ÷（G × 长度）。左端是电子的上游")
    print("   K t / 长度²     左端        1/4 处       中点        右端      和级数解最多差")
    for stop in (0.001, 0.01, 0.05, 0.1, 0.3, 1.0):
        while t < stop - 1e-12:
            dt = min(stop / 200, stop - t)
            line.step(dt, 1.0, 1.0)
            t += dt
        err = max(abs(s - series((i + 0.5) / n, t)) for i, s in enumerate(line.s))
        worst = max(worst, err)
        at = lambda x: (line.s[max(0, round(x * n) - 1)] + line.s[min(n - 1, round(x * n))]) / 2                     # noqa: E731
        print(f"     {stop:5.3f}       {line.end(1.0):+.4f}      {at(0.25):+.4f}      {round(at(0.5), 4) + 0.0:+.4f}      {-line.end(1.0):+.4f}       {err:.4f}")
    print(f"等得够久，左端停在 +0.5：往回推的力和电子风一样大，原子不再走。最大的差 {worst:.4f}")
    return 0


def cmd_black() -> int:
    print(f"长线（280 µm），{HOT:.0f} °C，铝铜合金：先裂开，再长大（“剩”是和电流小一半的那一行比）")
    print("    电流密度       多久裂开                 空洞再长 1 µm")
    hours: dict[float, float] = {}
    days: dict[float, float] = {}
    for j in (0.5, 1.0, 2.0, 4.0, 5.0):
        h = hours[j] = crack_time(j * MA, 280e-6, HOT) / 3600
        d = days[j] = 1e-6 / drift(j * MA, HOT) / 86400
        less = [f"剩 1/{x[j / 2] / x[j]:.2f}" if j / 2 in x else " " * 9 for x in (hours, days)]
        print(f"   {j:3.1f} MA/cm²     {h:6.2f} h   {less[0]}       {d:5.1f} 天   {less[1]}".rstrip())
    print("裂开的时间，和论文比（它让铜原子也跟着走，会早一点）：")
    for j, h in PAPER.items():
        print(f"   {j:3.1f} MA/cm²     {h:6.2f} h   这里是它的 {hours[j] / h:.2f} 倍")
    j, d = BROKE
    print("断开的时间，和实测比（3 µm 宽的线）：")
    print(f"   {j:3.1f} MA/cm²     {d:4.0f} 天     照上面的速度，空洞已经长到 {drift(j * MA, HOT) * d * 86400 * 1e6:.1f} µm")
    return 0


def cmd_blech() -> int:
    from tech import I_WIRE
    print(f"{HOT:.0f} °C，线里原来没有应力：电流密度 × 长度小于 {blech(HOT) / 100:.0f} A/cm 的线，应力永远到不了 {S_CRIT / 1e6:.0f} MPa")
    print("电流密度 2 MA/cm²：")
    for um in (100, 50, 20, 10, 6, 5, 4):
        t = crack_time(2 * MA, um * 1e-6, HOT)
        print(f"   {um:4d} µm    {'  裂不了' if t is None else f'{t / 3600:7.2f} h'}")
    print("按技术 LEF 的上限用（90 °C），多短的线裂不了。做好时留下的拉应力先用掉一部分门槛：")
    print("   层        上限        留下 " + "      ".join(f"{x / 1e6:4g} MPa" for x in LEFT))
    for ly in ("met1", "met2", "met3", "met4", "met5"):
        j = I_WIRE[ly] / THICK[ly] * 1e9                   # mA/µm ÷ µm → A/m²
        print(f"   {ly}   {j / MA:.2f} MA/cm²  " + "".join(f"{blech(90.0, x) / j * 1e6:9.1f} µm   " for x in LEFT).rstrip())
    return 0


def cmd_twoway() -> int:
    g, k = push(2 * MA, HOT), spread(HOT)
    t0 = crack_time(2 * MA, 100e-6, HOT)
    print(f"2 MA/cm²，{HOT:.0f} °C，一直朝一个方向：{t0 / 3600:.2f} h 裂开")
    for part in (1.0, 0.1, 0.01):
        line, top, half = Line(12 * math.sqrt(k * t0)), 0.0, part * t0
        steps = max(20, round(400 * part))
        for turn in range(max(2, round(10 / part)) if part > 0.05 else 200):
            sign = 1 if turn % 2 == 0 else -1
            for _ in range(steps):
                line.step(half / steps, k, sign * g)
                top = max(top, abs(line.end(sign * g)))
        print(f"   每隔 {half / 3600:7.4f} h 换一次方向：应力最高到临界值的 {top / S_CRIT * 100:5.1f}%")
    return 0


def slower(i_ratio: float, t_c: float, ref_c: float, ea: float = 0.7, n: float = 2.0) -> float:
    """寿命是参考条件（上限电流、参考温度）的几倍。Ea 和 n 取自 GF180 的设计手册，手册写明是按经验假设的。"""
    return i_ratio ** -n * math.exp(ea / KB * (1 / (t_c + 273.15) - 1 / (ref_c + 273.15)))


def cmd_life() -> int:
    print("Black 公式，Ea = 0.7 eV，n = 2（GF180 设计手册假设的数）。寿命是“上限电流、90 °C”时的几倍")
    print("   温度               电流用到上限的 50%      100%       130%")
    for t, n in ((70, 2), (90, 2), (110, 2), (125, 2), (90, 1)):
        print(f"   {t:3d} °C{'，n 换成 1' if n == 1 else '          '}        {slower(0.5, t, 90, n=n):8.2f}         {slower(1.0, t, 90, n=n):6.2f}      {slower(1.3, t, 90, n=n):6.2f}")
    print("同一个寿命，温度变了，上限跟着变（GF180 手册的表：85 °C 2.09，110 °C 1，125 °C 0.67 mA/µm）：")
    for t, table in ((85, 2.09), (110, 1.0), (125, 0.67)):
        print(f"   {t:3d} °C      按公式 {math.exp(0.7 / KB * (1 / (t + 273.15) - 1 / 383.15)) ** 0.5:.3f}      手册 {table}")
    return 0


def phi(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2))


def z_of(p: float) -> float:
    """phi 倒过来：概率 p 在中位数旁边几个 σ 的地方。"""
    a, b = -40.0, 10.0
    for _ in range(200):
        z = (a + b) / 2
        a, b = (z, b) if phi(z) < p else (a, z)
    return z


def one_of(links: float, share: float) -> float:
    """links 个串在一起坏掉 share 的时候，单个坏掉的概率。"""
    return -math.expm1(math.log1p(-share) / links)


def first_fail(sigma: float, links: float, share: float) -> float:
    """links 个一样的通孔串在一起，坏掉 share 的时刻 ÷ 单个通孔的中位寿命。单个的寿命按对数正态分布算。"""
    return math.exp(sigma * z_of(one_of(links, share)))


def first_fail_weibull(sigma: float, links: float, share: float) -> float:
    """同上，单个的寿命换成 Weibull 分布：坏掉的比例 = 1 − 2^(−t^b)。中位数还是 1，b 选得让 1% 的那一点也不变。"""
    b = math.log(-math.log1p(-0.01) / math.log(2)) / (sigma * z_of(0.01))
    return (-math.log1p(-share) / links / math.log(2)) ** (1 / b)


def cmd_many() -> int:
    many = (1, 100, 1e4, 1e6)
    print("单个通孔的寿命按对数正态分布算，中位数算 1。一颗芯片里有许多个，坏一个就算坏：坏掉 0.1% 的芯片时是几点几")
    print("   分散程度 σ              1 个       100 个     10,000 个    1,000,000 个")
    for s in (0.3, 0.5, 0.8):
        print(f"      {s:.1f}                " + "      ".join(f"{first_fail(s, n, 0.001):6.4f}" for n in many))
    print("      0.5，换成 Weibull  " + "      ".join(f"{first_fail_weibull(0.5, n, 0.001):6.4f}" for n in many))
    print("   推到几个 σ 以外       " + "      ".join(f"{-z_of(one_of(n, 0.001)):6.1f}" for n in many))
    print("换成 Weibull 分布时，中位数和 1% 的那一点都没有变")
    return 0


def cmd_heat() -> int:
    """热从线往下流过氧化层，和电荷走的是同一个方程：导热能力 = 热导率 × 电容 ÷ 介电常数。"""
    from cap2d import EPS0, Section
    import cap2d
    keep, cap2d.LAYERS = cap2d.LAYERS, [(99.0, 1.0)]
    print("线按技术 LEF 的均方根上限跑，氧化层的热导率取 0.94 W/(m·K)")
    print("   层      线宽       电流      线比衬底热")
    z = {"met1": (1.3761, 1.7361), "met2": (2.0061, 2.3661), "met4": (4.0211, 4.8661), "met5": (5.3711, 6.6311)}
    for ly, w in (("met1", 0.14), ("met1", 0.48), ("met2", 0.14), ("met4", 1.6), ("met5", 1.6), ("met5", 10.0)):
        shape = Section({"w": (0.0, z[ly][0], w, z[ly][1])}, fine=0.03, side=30.0, top=20.0).solve("w")[0]["w"] / EPS0
        amps = I_RMS[ly] * w * 1e-3
        watt = amps ** 2 * R_SHEET[ly] / w                 # 每微米发热，瓦
        print(f"   {ly}   {w:5.2f} µm   {amps * 1e3:6.2f} mA      {watt / (0.94e-6 * shape):5.1f} °C")
    cap2d.LAYERS = keep
    return 0


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "stress"
    sys.exit(globals()[f"cmd_{what}"]())
