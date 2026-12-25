"""一片晶圆能切出多少颗芯片，好的有多少，每颗好的合多少钱。"""
import math


def dies(w: float, h: float, diameter=300.0, edge=3.0, street=0.08) -> int:
    r = diameter / 2 - edge
    n = 0
    # 四个象限对称，只数第一象限：第 i 列、第 j 行，离中心最远的是右上角
    for i in range(int(r / (w + street)) + 1):
        x = street / 2 + i * (w + street) + w
        for j in range(int(r / (h + street)) + 1):
            y = street / 2 + j * (h + street) + h
            if x * x + y * y <= r * r:
                n += 1
    return 4 * n


def good(w: float, h: float, defects_per_cm2: float) -> float:
    return math.exp(-(w * h / 100) * defects_per_cm2)      # 1 cm² = 100 mm²


def cost(w: float, h: float, wafer_price: float, defects_per_cm2: float) -> float:
    return wafer_price / (dies(w, h) * good(w, h, defects_per_cm2))
