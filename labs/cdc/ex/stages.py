"""练习 ★★：要几级同步器才够？

触发器的参数（τ、T_W、时钟到输出、建立时间，单位 ps）由 flop 给出，频率的单位是 MHz。
芯片里有 count 个一样的同步器，要用 years 年。返回最少的级数（不小于 2），
让“这些年里至少出一次错”的可能性不超过 risk（例如 0.01 就是百分之一）。

提示：平均每年出错 r 次的事情，在 n 年里一次也不出的可能性是 e^(−r·n)。
"""
import math


def stages(fc: float, fd: float, flop: dict, count: int, years: float, risk: float) -> int:
    tau, tw, tcq, tsu = flop["tau"], flop["tw"], flop["tcq"], flop["tsu"]
    # TODO
    return 2
