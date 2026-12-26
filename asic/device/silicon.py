"""硅这种材料：几个常数，和三条查来的公式（本征浓度随温度，迁移率随掺杂，掺杂换成载流子）。

单位全目录一致：厘米、伏、安、秒、开（绝对温度）；浓度是“每立方厘米几个”。
每个数的出处见 data/SOURCE.txt。
"""
from __future__ import annotations

from math import exp, sqrt

Q = 1.602176634e-19                           # 一个电子的电荷，库仑
KB = 1.380649e-23                             # 玻尔兹曼常数，焦 / 开
EPS0 = 8.8541878128e-14                       # 真空的介电常数，法 / 厘米
EPS_SI, EPS_OX = 11.7 * EPS0, 3.9 * EPS0      # 硅、二氧化硅
ATOMS = 5.0e22                                # 每立方厘米有多少个硅原子
EG = 1.12                                     # 禁带宽度，电子伏
T0 = 300.0                                    # 器件书上的“室温”是 300 K，也就是 27 摄氏度


def vt(temp: float = T0) -> float:
    """热电压 kT/q：热运动平均分给每个电子的那一点能量，换算成电压。300 K 时 25.9 毫伏。"""
    return KB * temp / Q


def ni(temp: float = T0) -> float:
    """本征浓度：什么也不掺的硅里，靠热运动挣脱出来的电子有多少。"""
    return 1.0e10 * (temp / 300) ** 2.54 * exp(6726 * (1 / 300 - 1 / temp))


def mobility(doping: float, kind: str, temp: float = T0) -> float:
    """迁移率：每伏 / 厘米的电场能把载流子推到多快。杂质越多，撞得越勤，跑得越慢。

    Masetti 1983 年由测量拟合的两条曲线：kind = n 是掺磷的硅里的电子，p 是掺硼的硅里的空穴。
    """
    doping = max(doping, 1.0)                 # 什么也不掺时公式会除以 0，按每立方厘米掺 1 个算
    if kind == "n":
        top = 1414 * (temp / 300) ** -2.5
        return (68.5 + (top - 68.5) / (1 + (doping / 9.20e16) ** 0.711)
                - 56.1 / (1 + (3.41e20 / doping) ** 1.98))
    top = 470.5 * (temp / 300) ** -2.2
    return (44.9 * exp(-9.23e16 / doping) + top / (1 + (doping / 2.23e17) ** 0.719)
            - 29.0 / (1 + (6.10e20 / doping) ** 2.0))


def carriers(net: float, temp: float = T0) -> tuple[float, float]:
    """净掺杂（施主减受主，N 型为正）→ 电子和空穴的浓度。

    两个条件定出两个数：正负电荷相抵，n - p = net；两种载流子的乘积不变，n p = ni 的平方。
    """
    many = abs(net) / 2 + sqrt(net * net / 4 + ni(temp) ** 2)
    few = ni(temp) ** 2 / many
    return (many, few) if net >= 0 else (few, many)


def resistivity(net: float, temp: float = T0) -> float:
    """电阻率，欧·厘米。两种载流子一起导电。"""
    n, p = carriers(net, temp)
    return 1 / (Q * (n * mobility(abs(net), "n", temp) + p * mobility(abs(net), "p", temp)))
