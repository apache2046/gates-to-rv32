"""练习 dpw：一片晶圆能切出多少颗芯片，好的有多少，每颗好的合多少钱。长度单位都是 mm。"""
import math


def dies(w: float, h: float, diameter: float = 300.0, edge: float = 3.0, street: float = 0.08) -> int:
    """晶圆上完整的芯片有多少颗。

    芯片宽 w、高 h，左右、上下相邻的两颗之间留 street 宽的切割道；晶圆正中心是四条切割道的交叉点。
    最外面一圈 edge 宽的边缘不能用：一颗芯片的四个角都在半径 diameter / 2 - edge 以内，才算完整。
    """
    # 现在只是拿面积相除，把边上那些缺角的也算进去了。改成一颗一颗地数
    return int(math.pi * (diameter / 2) ** 2 / (w * h))


def good(w: float, h: float, defects_per_cm2: float) -> float:
    """一颗芯片上一个致命缺陷都没有的概率（泊松模型）：e 的负 (面积 × 缺陷密度) 次方。注意面积的单位。"""
    return 1.0


def cost(w: float, h: float, wafer_price: float, defects_per_cm2: float) -> float:
    """每颗好芯片分摊的晶圆钱。"""
    return wafer_price / dies(w, h)
