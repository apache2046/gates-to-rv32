"""去耦电容：从芯片的电源脚往外看，各个频率上阻抗多大？

一只真的电容 = 电容、自己的电阻（ESR）、自己的电感（ESL），再加上把它接到平面上的那一圈的电感。

    python3 decap.py                 几种配法，和目标阻抗比
    python3 decap.py --real          五只电容本身：谐振在哪里，加上 3.3 V 还剩多少
    python3 decap.py --ng            其中一种配法，和 ngspice 的交流分析比
"""
import math
import sys

import ng
from show import answer, plant, rows, table

CAPS = {r["name"]: r for r in rows("caps.csv")}
NEAR, FAR = 1.1e-9, 3.2e-9                        # 连接电感：过孔紧挨焊盘、平面很浅；拉一段走线、平面很深
REG = (0.05, 200e-9)                              # 稳压器：假设像 50 mΩ 串 200 nH，几百千赫以上就管不动了
TARGET = 3.3 * 0.05 / (8 * 0.034)                 # 允许抖 5 %，八根线同时翻，每根 34 mA：0.61 Ω
SETS = (("只有 10 µF", [(1, "10u", NEAR)]),
        ("再加 4 只 100 nF，紧挨着", [(1, "10u", NEAR), (4, "100n", NEAR)]),
        ("同样 4 只，拉远了接", [(1, "10u", NEAR), (4, "100n", FAR)]),
        ("8 只 100 nF，紧挨着", [(1, "10u", NEAR), (8, "100n", NEAR)]),
        ("4 只 100 nF 加 4 只 1 nF", [(1, "10u", NEAR), (4, "100n", NEAR), (4, "1n", NEAR)]))


def capacitor(name, link, f):
    """一只电容连同它的接线，在频率 f 上的阻抗（复数）。"""
    c, w = CAPS[name], 2j * math.pi * f
    return c["esr"] + w * (c["esl"] + link) + 1 / (w * c["farad"] * c["left"])


def network(parts, f):
    """稳压器和所有电容并联：导纳（阻抗的倒数）相加。"""
    y = 1 / (REG[0] + 2j * math.pi * f * REG[1])
    for count, name, link in parts:
        y += count / capacitor(name, link, f)
    return 1 / y


def sweep(parts, lo=1e5, hi=1e9, n=600):
    fs = [lo * (hi / lo) ** (k / n) for k in range(n + 1)]
    return fs, [abs(network(parts, f)) for f in fs]


def top(parts):
    """1 MHz 到 100 MHz 之间，阻抗最高的地方：多少欧，在哪个频率。"""
    fs, zs = sweep(parts, 1e6, 1e8)
    return max(zip(zs, fs))


def reach(parts):
    """从 1 MHz 往上，到哪个频率为止都低于目标。"""
    fs, zs = sweep(parts, 1e6)
    return next((f for f, z in zip(fs, zs) if z > TARGET), fs[-1])


def spice(parts):
    deck = ["I1 0 v AC 1", f"Rr v r1 {REG[0]}", f"Lr r1 0 {REG[1]}"]
    for k, (count, name, link) in enumerate(parts):
        c = CAPS[name]
        deck += [f"Rc{k} v a{k} {c['esr'] / count}", f"Lc{k} a{k} b{k} {(c['esl'] + link) / count}",
                 f"Cc{k} b{k} 0 {c['farad'] * c['left'] * count}"]
    return ng.run(deck, "ac dec 60 100k 1g", ["vr(v)", "vi(v)"])


def main():
    plant(sys.modules[__name__])
    if "--ng" in sys.argv:
        got = spice(SETS[1][1])
        if got is None:
            return print(ng.MISSING)
        worst = max(abs(complex(a, b) / network(SETS[1][1], f) - 1) for f, a, b in got)
        return print(f"{len(got)} 个频率，和 ngspice 最多差 {100 * worst:.3f} %")
    if "--real" in sys.argv:
        out = []
        for c in CAPS.values():
            f0 = [1 / (2 * math.pi * math.sqrt(c["farad"] * c["left"] * (c["esl"] + x))) for x in (0, NEAR)]
            at = capacitor(c["name"], NEAR, 1e8)             # 虚部是负的：还是电容；正的：已经是电感
            out.append((c["label"], f"{100 * c['left']:.0f} %", f"{c['esr'] * 1e3:.0f}", f"{c['esl'] * 1e9:.2f}",
                        f"{f0[0] / 1e6:.1f}", f"{f0[1] / 1e6:.1f}",
                        f"{abs(at):.2f}", "电容" if at.imag < 0 else "电感"))
        return table(("", "3.3 V 下还剩", "ESR mΩ", "ESL nH", "谐振 MHz", "装上以后 MHz", "100 MHz 时 Ω", "那时是"), out)
    if answer({"sets": {n: sweep(p) for n, p in SETS}, "target": TARGET}):
        return
    print(f"目标：3.3 V 允许抖 5 %，八根线同时翻，每根 34 mA：低于 {TARGET:.2f} Ω")
    table(("配法", "1 MHz", "10 MHz", "100 MHz", "1 – 100 MHz 里最高", "达标到 MHz"),
          [(n, *(f"{abs(network(p, f)):.3f}" for f in (1e6, 1e7, 1e8)),
            "{:.2f}，在 {:.0f} MHz".format(top(p)[0], top(p)[1] / 1e6), f"{reach(p) / 1e6:.0f}")
           for n, p in SETS])


if __name__ == "__main__":
    main()
