#!/usr/bin/env python3
"""封装好的芯片能活多久：受潮、烘烤、寿命试验、静电。

    python3 -B life.py steam                    回流焊的时候，渗进塑封里的水变成多大压力的蒸汽
    python3 -B life.py floor 3 9 20 0 30        MSL 3 的零件，周一到周四各在车间里放了 9、20、0、30 小时，还能不能直接上炉
    python3 -B life.py test 231 1000            231 颗在 125 °C 下跑 1000 小时，一颗没坏，证明了什么
    python3 -B life.py esd                      人体放电的几个级别：电流有多大，多少能量落进芯片
"""
from __future__ import annotations

import json
import math
import sys

import shapes

BOLTZMANN = 8.617e-5                # eV/K


def steam(celsius: float) -> float:
    """水的饱和蒸气压，MPa（Wagner 和 Pruss 1993 的公式）。"""
    t = celsius + 273.15
    x = 1 - t / 647.096
    return 22.064 * math.exp(647.096 / t * (-7.85951783 * x + 1.84408259 * x ** 1.5 - 11.7866497 * x ** 3 + 22.6807411 * x ** 3.5 - 15.9618719 * x ** 4 + 1.80122502 * x ** 7.5))


def speedup(test: float, use: float, ea: float = 0.7) -> float:
    """在 test °C 跑一小时，抵得上在 use °C 用几小时。阿伦尼乌斯公式，激活能 ea（eV）由坏法决定，0.7 是常用的一个。"""
    return math.exp(ea / BOLTZMANN * (1 / (use + 273.15) - 1 / (test + 273.15)))


def proves(parts: int, sure: float) -> float:
    """parts 颗一颗没坏，在 sure 的把握下，坏的比例最多是多少。
    要是真有 p 的比例会坏，一颗没碰上的机会是 (1 − p)^parts；它小到 1 − sure，就不能再用“运气好”来解释。"""
    return 1 - (1 - sure) ** (1 / parts)


def fit(parts: int, hours: float, sure: float, test: float = 125, use: float = 55) -> float:
    """同一次试验，换算成在 use °C 下每十亿个“颗·小时”最多坏几颗（FIT）。"""
    return -math.log(1 - sure) / (parts * hours * speedup(test, use)) * 1e9


def esd(volt: float, pad: float = 10.0) -> dict[str, float]:
    """人体放电：100 pF 充到 volt 伏，经过 1.5 kΩ 打进引脚。
    保护电路把引脚拉在 pad 伏上下（“整颗芯片”那一章算出来，2000 V 时是 9.9 V；级别更高时会高一些）。
    落进芯片的能量 = 流过去的电荷 × 引脚的电压；其余的几乎全烧在 1.5 kΩ 上。"""
    c = 100e-12
    return dict(peak=volt / 1500, stored=0.5e6 * c * volt * volt, chip=1e6 * pad * c * (volt - pad))


def limits() -> dict[str, float]:
    return {r["level"]: float(r["hours"]) if r["hours"] else math.inf for r in shapes.data("msl.csv")}


def main(argv: list[str]) -> int:
    what, a = (argv or [""])[0], [x for x in argv[1:] if x != "--json"]
    if what == "steam":
        rows = [(t, steam(t)) for t in (100, 175, 217, 240, 260)]
        if "--json" in argv:
            print(json.dumps(rows))
            return 0
        for t, p in rows:
            print(f"{t:3d} °C  {p:5.2f} MPa  {p / 0.101325:3.0f} 个大气压")
    elif what == "floor" and len(a) >= 2:
        room, used = limits()[a[0]], 0.0
        for k, h in enumerate(a[1:], 1):
            used += float(h)
            print(f"第 {k} 次开袋 {float(h):4.0f} 小时，累计 {used:4.0f}，还剩 {room - used:4.0f}")
        print(f"MSL {a[0]} 一共 {room:g} 小时：" + ("可以直接上炉" if used <= room else "超了，先烘干再焊"))
    elif what == "test" and len(a) >= 2:
        n, h = int(a[0]), float(a[1])
        for sure in (0.6, 0.9):
            print(f"{100 * sure:.0f}% 的把握：坏的不超过 {100 * proves(n, sure):.2f}%；55 °C 下不超过 {fit(n, h, sure):.0f} FIT")
        print(f"125 °C 的 1 小时抵 55 °C 的 {speedup(125, 55):.0f} 小时：{h:.0f} 小时相当于 {h * speedup(125, 55) / 8766:.1f} 年")
        print(f"要是芯片在 85 °C 下工作，只相当于 {h * speedup(125, 85) / 8766:.1f} 年")
    elif what == "esd":
        for name, v in (("1A", 250), ("1B", 500), ("1C", 1000), ("2", 2000), ("3A", 4000)):
            e = esd(v)
            print(f"{name:<3} 从 {v:4d} V 起　电流的尖峰 {e['peak']:.2f} A　电容里存着 {e['stored']:4.0f} µJ　落进芯片的约 {e['chip']:3.1f} µJ")
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
