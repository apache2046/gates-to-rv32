"""眼图：一串快速的 0 和 1 走过一根有损耗的长线，还分得清吗？

一根线对每个频率各有各的衰减：铜的损耗跟着频率的平方根长（趋肤效应），板材的损耗跟着频率长。
把波形拆成频率（FFT），各自乘上衰减，再合起来，就是线尾的波形。

    python3 eye.py                           8 Gbit/s，线长 50 – 1200 mm，不加和加上预加重
    python3 eye.py --gbps 0.48 --mm 100      换速率，换长度
"""
import cmath
import math
import random
import sys

import field
from show import answer, given, option, plant, table

W, H, T, ER, TAN = 0.35, 0.2104, 0.035, 4.4, 0.02           # 50 Ω 的外层走线；普通板材的损耗角正切
BITS, PER = 256, 32                                         # 256 个比特，每个比特 32 个采样点


def skin(f):
    """铜每米的电阻：电流只走表面一层，厚 δ。把铜的表面都削掉半个 δ，电感变大多少，乘上 ω 就是它
    （Wheeler 1942 年的办法，正好用得上自己的求解器）。"""
    d = math.sqrt(1.68e-8 / (math.pi * f * 4e-7 * math.pi)) * 1e3 / 2             # 半个 δ，mm
    more = field.one(W - 2 * d, H + 2 * d, T - 2 * d, 1.0)[3] - field.one(W, H, T, 1.0)[3]
    return 2 * math.pi * f * more


def loss(z0, ps):
    """返回一个函数：频率 f 的正弦波走一米，变成原来的 exp(−几)。铜和板材分开返回。"""
    r1, slow = skin(1e9), ps * 1e-9 * field.C0                                    # slow：比光慢几倍
    fill = ER / slow ** 2 * (slow ** 2 - 1) / (ER - 1)                            # 场有一部分在空气里

    def alpha(f):
        copper = r1 * math.sqrt(f / 1e9) / (2 * z0)
        return copper, math.pi * f * ps * 1e-9 * TAN * fill
    return alpha


def fft(x, sign=-1):
    """快速傅里叶变换，长度是 2 的幂：分成单双两半，各算各的，再拼起来。"""
    n = len(x)
    if n == 1:
        return x
    a, b = fft(x[::2], sign), fft(x[1::2], sign)
    tw = [cmath.exp(sign * 2j * math.pi * k / n) * v for k, v in enumerate(b)]
    return [p + q for p, q in zip(a, tw)] + [p - q for p, q in zip(a, tw)]


def travel(wave, rate, mm, alpha):
    """波形走过 mm 毫米。整体的延时不管，只留下变形。"""
    n, span = len(wave), len(wave) / PER / rate
    spec = fft([complex(v) for v in wave])
    for k in range(n):
        f = min(k, n - k) / span
        copper, board = alpha(f) if f else (0.0, 0.0)
        g = cmath.exp(-(copper * (1 + 1j) + board) * mm * 1e-3)                   # 趋肤还拖慢一点点
        spec[k] *= g if k <= n / 2 else g.conjugate()
    return [v.real / n for v in fft(spec, 1)]


def send(bits, boost=0.0):
    """比特变成波形，+1 和 −1，边沿占半个比特。boost：和上一个比特一样时，压低一些（预加重）。"""
    level = [(b - boost * bits[k - 1]) / (1 + boost) for k, b in enumerate(bits)]
    half = PER // 2
    return [level[k - 1] + (level[k] - level[k - 1]) * min((i + 0.5) / half, 1.0)
            for k in range(len(bits)) for i in range(PER)]


def opening(wave, bits):
    """在每个比特里找一个最好的时刻去看：所有的 1 里最低的，减去所有的 0 里最高的。小于 0 就分不清了。"""
    best = (-9.0, 0)
    for shift in range(2 * PER):
        seen = [(wave[(k * PER + shift) % len(wave)], b) for k, b in enumerate(bits)]
        best = max(best, (min(v for v, b in seen if b > 0) - max(v for v, b in seen if b < 0), shift))
    return best


def main():
    plant(field, sys.modules[__name__])
    rate, boost = option("--gbps", 8.0) * 1e9, option("--boost", 0.5)
    z0, ps = field.one(W, H, T, ER)[:2]
    alpha, dice = loss(z0, ps), random.Random(1)
    bits = [dice.choice((-1, 1)) for _ in range(BITS)]
    sizes = [option("--mm", 0.0)] if given("--mm") else [50, 300, 600, 1200]
    out = []
    for mm in sizes:
        plain, helped = (travel(send(bits, b), rate, mm, alpha) for b in (0.0, boost))
        db = 8.686 * sum(alpha(rate / 2)) * mm * 1e-3
        out.append((mm, db, opening(plain, bits), opening(helped, bits), plain, helped))
    if answer({"rows": [r[:4] for r in out], "waves": {r[0]: [r[4], r[5]] for r in out}, "per": PER}):
        return
    copper, board = alpha(1e9)
    print(f"{W} mm 宽的外层走线，1 GHz 时每米：铜 {8.686 * copper:.1f} dB，板材 {8.686 * board:.1f} dB")
    print(f"{rate / 1e9:g} Gbit/s，满幅是 2")
    table(("线长 mm", f"{rate / 2e9:g} GHz 衰减", "眼睛张开", f"预加重 {boost:g} 以后"),
          [(f"{mm:g}", f"{db:.1f} dB", f"{a[0]:+.2f}", f"{b[0]:+.2f}") for mm, db, a, b, _, _ in out])


if __name__ == "__main__":
    main()
