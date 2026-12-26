"""练习 decap 的参考答案：先找到一个肯定够的，再在“不够”和“够”之间对半分。"""
from pulse import VDD, droop


def need(wave: list[float], pins: int, limit: float) -> float:
    def enough(c: float) -> bool:
        return VDD - min(droop(c, pins, wave)) <= limit

    high = sum(wave) * 20e-12 / limit        # 一个周期的电荷全由电容出：从这里试起
    while not enough(high):
        high *= 2
    low = high / 1024
    while high / low > 1.01:
        mid = (low * high) ** 0.5            # 按比例对半分，几皮法和几纳法一样快
        low, high = (low, mid) if enough(mid) else (mid, high)
    return high
