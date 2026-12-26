"""每一个读数都假想量一次：分成几堆，量完平均还剩几个嫌疑。挑剩得最少的。

一堆有 s 个，毛病落在这一堆的机会是 s / n，那时还剩 s 个，所以平均还剩 Σ s² / n。用信息量（Σ s·log s 最小）也行，差别很小。
"""


def choose(left, names, piles):
    return min(range(len(names)), key=lambda c: sum(len(p) ** 2 for p in piles(c)))
