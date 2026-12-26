"""练习 acterm：给仿真器添一种零件，一只电阻串一只电容，接到地。

它接在时钟线的线尾，边沿来的时候像一只端接电阻，平时一点直流也不费（交流端接）。
照 line.py 里的 Cap 写：g 是这条支路的电导，offer(t) 说它想把节点拉到多少伏，settle(v) 收尾。
提示：在一个时间步里，电容像一个电压源串着 DT / 2C 的电阻；现在前面又多串了 r。
"""
from line import DT


class AcTerm:
    def __init__(self, r, c):
        self.r, self.c = r, c
        self.g = 1 / r            # 在这里改：这样写，它只是一只接到地的电阻

    def offer(self, t):
        return 0.0

    def settle(self, v):
        pass
