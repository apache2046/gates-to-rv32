"""寿命试验里坏了几颗，还能下什么结论？life.py 里的公式只管一颗都没坏的情形，这里补上坏了几颗的。

检查：make ex-life
"""


def chance(parts, bad, p):
    """每一颗坏的机会都是 p，试 parts 颗，坏的不超过 bad 颗的机会有多大。
    正好坏 k 颗的机会是 C(parts, k) · p^k · (1 − p)^(parts − k)，把 k = 0 … bad 加起来。math.comb 会算 C。"""
    # 在这里写
    return 1.0


def worst(parts, bad, sure):
    """试了 parts 颗，坏了 bad 颗。在 sure（例如 0.9）的把握下，坏的比例最多是多少？
    就是让 chance(parts, bad, p) 正好降到 1 − sure 的那个 p。p 越大，chance 越小，所以可以二分。"""
    # 在这里写
    return 0.0


def needed(p, sure, bad=0):
    """想证明坏的比例不超过 p，允许坏 bad 颗，最少要试几颗？"""
    # 在这里写
    return 0
